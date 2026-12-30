from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field

import httpx
from pydantic import ValidationError

from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.content import SKILLS
from gumloop.agent_folder.errors import FolderConflictError
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.live import LiveSkill
from gumloop.agent_folder.live import find_read_only_reason
from gumloop.agent_folder.live import load_skill
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.push import Review
from gumloop.agent_folder.state import FolderState
from gumloop.agent_folder.state import SkillRecord
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
from gumloop.errors import describe_error

MOVED = "The live agent changed since you pulled, so nothing was restored. Pull to see the change, then try again."


@dataclass(frozen=True)
class SkillRestore:
    skill_id: str
    label: str
    version_id: str


@dataclass(frozen=True)
class RestorePlan:
    version_id: str
    skills: list[SkillRestore] = field(default_factory=list)
    not_restored: dict[str, str] = field(default_factory=dict)


@dataclass
class RestoreResult:
    version_id: str
    version: int | None
    skills: list[str] = field(default_factory=list)
    not_restored: dict[str, str] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)
    disconnected_tools: list[str] = field(default_factory=list)


def stop_if_unpushed(plan: Plan) -> None:
    unpushed = [*plan.list_changed_here(), *plan.not_pushed]
    if unpushed:
        raise GumloopError(
            f"This folder has changes that are not live: {'; '.join(unpushed)}. Restoring would drop them, so nothing"
            " was done. Push them first, or restore with --force to drop them."
        )


def _load_detached_skill(call: Caller, skill_id: str) -> LiveSkill | None:
    try:
        return load_skill(call, skill_id)
    except APIStatusError as error:
        if error.status_code == 404 or (error.status_code == 403 and error.code != "api_key_action_required"):
            return None
        raise


def _find_blocker(
    call: Caller, state: FolderState, skill_id: str, current: LiveSkill | None, record: SkillRecord | None
) -> str | None:
    if current is None:
        return "you cannot open this skill"
    if record is None:
        return "this folder has no record of the text it had then, so it keeps the text it has now"
    known = state.skills.get(skill_id)
    reason = known.read_only if known else find_read_only_reason(call, skill_id)
    if not reason:
        return None
    return (
        f"it is read-only here, because {reason}. If you may edit it, run"
        f" `gumloop skills deploy {skill_id} {record.version_id}`"
    )


def plan_restore(call: Caller, state: FolderState, live: LiveAgent, version_id: str) -> RestorePlan:
    version = call(lambda client: client.agents.get_version(state.agent_id, version_id)).version
    if version.base_version_id is not None:
        raise GumloopError(f"Version {version_id} is a draft that was never live, so there is nothing to go back to.")
    records = state.find_skill_records(version.major_version)
    attached = version.composition.skill_ids
    plan = RestorePlan(version_id=version_id)
    for skill_id in live.skills if attached is None else attached:
        known, record = state.skills.get(skill_id), records.get(skill_id)
        current = live.skills.get(skill_id) or _load_detached_skill(call, skill_id)
        if current is not None and record is not None and current.fingerprint == record.fingerprint:
            continue
        if known is not None and current is not None and current.fingerprint != known.fingerprint:
            raise FolderConflictError(MOVED)
        label = f"{SKILLS}/{known.directory if known else current.name if current else skill_id}"
        if blocker := _find_blocker(call, state, skill_id, current, record):
            plan.not_restored[label] = blocker
        elif record is not None:
            plan.skills.append(SkillRestore(skill_id=skill_id, label=label, version_id=record.version_id))
    return plan


def _restore_skill(call: Caller, skill: SkillRestore) -> str | None:
    try:
        call(lambda client: client.skills.deploy_version(skill.skill_id, skill.version_id))
    except GumloopError as error:
        return describe_error(error)
    except (ValidationError, httpx.HTTPError) as error:
        return f"no usable reply arrived ({type(error).__name__}), so it may or may not be back"
    return None


def restore(call: Caller, state: FolderState, plan: RestorePlan, *, review: Review) -> RestoreResult:
    try:
        response = review(
            lambda client, codes: client.agents.deploy_version(
                state.agent_id, plan.version_id, version=state.version, confirmed_warnings=codes
            )
        )
    except APIStatusError as error:
        if error.code in ("agent_version_conflict", "version_outdated"):
            raise FolderConflictError(MOVED) from error
        raise
    except httpx.HTTPError as error:
        raise GumloopError(
            f"No reply arrived when restoring version {plan.version_id} ({type(error).__name__}), so it may or may not"
            " be live. No skill was changed. Pull to see what is live, then restore again."
        ) from error
    result = RestoreResult(
        version_id=plan.version_id,
        version=response.agent.version,
        not_restored=plan.not_restored,
        disconnected_tools=response.disconnected_tools,
    )
    for skill in plan.skills:
        if problem := _restore_skill(call, skill):
            result.failed[skill.label] = problem
        else:
            result.skills.append(skill.label)
    return result
