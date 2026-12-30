from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from gumloop import Gumloop
from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.content import RULE_CLEARABLE
from gumloop.agent_folder.content import RULE_FIELDS
from gumloop.agent_folder.content import TRIGGER_CLEARABLE
from gumloop.agent_folder.content import TRIGGER_FIELDS
from gumloop.agent_folder.content import apply_changes
from gumloop.agent_folder.content import hash_files
from gumloop.agent_folder.draft import MOVED
from gumloop.agent_folder.draft import ensure_draft
from gumloop.agent_folder.draft import stop_if_moved
from gumloop.agent_folder.errors import FolderConflictError
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.plan import ItemChange
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.state import FolderState
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
from gumloop.errors import describe_error
from gumloop.types import AgentVersionDeployResponse

Deploy = Callable[[Gumloop, list[str] | None], AgentVersionDeployResponse]
Review = Callable[[Deploy], AgentVersionDeployResponse]


@dataclass
class PushResult:
    version: int | None
    live: list[str] = field(default_factory=list)
    not_live: dict[str, str] = field(default_factory=dict)


def _record_draft(root: Path, state: FolderState, plan: Plan, version: int | None) -> None:
    state.version = version
    if plan.prompt is not None:
        state.prompt = plan.prompt
    state.agent = apply_changes(state.agent, plan.agent)
    for change in plan.skills:
        state.skills[change.skill_id].files = hash_files(change.files)
        state.skill_drafts.pop(change.skill_id, None)
    state.draft = None
    state.tested = None
    state.save(root)


def _deploy_draft(
    call: Caller, root: Path, state: FolderState, plan: Plan, live: LiveAgent, review: Review
) -> int | None:
    stop_if_moved(plan)
    draft_id = ensure_draft(call, root, state, plan, live)
    try:
        response = review(
            lambda client, codes: client.agents.deploy_version(
                state.agent_id, draft_id, version=state.version, confirmed_warnings=codes
            )
        )
    except APIStatusError as error:
        if error.code in ("agent_version_conflict", "version_outdated"):
            raise FolderConflictError(MOVED) from error
        raise
    except httpx.HTTPError as error:
        raise GumloopError(
            f"No reply arrived when making draft {draft_id} live ({type(error).__name__}), so it may or may not be"
            " live. Triggers and rules were not pushed. Push again: it checks what is live first."
        ) from error
    return response.agent.version


def _find_blocker(change: ItemChange, fields: tuple[str, ...], clearable: frozenset[str]) -> str | None:
    if change.live is None:
        return "it was deleted on the live agent"
    if change.moved:
        return "someone changed it on the live agent since you pulled"
    if fixed := sorted(change.changes.keys() - set(fields)):
        return f"{', '.join(fixed)} cannot be changed from a folder"
    if emptied := sorted(name for name, value in change.changes.items() if value is None and name not in clearable):
        return f"{', '.join(emptied)} cannot be cleared"
    return None


def _push_items(
    changes: list[ItemChange],
    known: dict[str, dict[str, Any]],
    result: PushResult,
    *,
    fields: tuple[str, ...],
    clearable: frozenset[str],
    update: Callable[[ItemChange], object],
    save: Callable[[], None],
) -> None:
    for change in changes:
        if change.is_live:
            result.live.append(change.label)
            continue
        if blocker := _find_blocker(change, fields, clearable):
            result.not_live[change.label] = blocker
            continue
        try:
            update(change)
        except (GumloopError, ValidationError) as error:
            result.not_live[change.label] = describe_error(error)
        except httpx.HTTPError as error:
            result.not_live[change.label] = f"no reply arrived ({type(error).__name__}), so push again to check it"
        else:
            known[change.item_id] = apply_changes(change.base, change.changes)
            save()
            result.live.append(change.label)


def push(call: Caller, root: Path, state: FolderState, plan: Plan, live: LiveAgent, *, review: Review) -> PushResult:
    result = PushResult(version=live.source.version)
    if plan.has_draft:
        if not plan.is_live:
            result.version = _deploy_draft(call, root, state, plan, live, review)
            _record_draft(root, state, plan, result.version)
        result.live.extend(plan.list_draft_changes())

    def update_trigger(change: ItemChange) -> object:
        return call(lambda client: client.agents.update_trigger(state.agent_id, change.item_id, change.changes))

    def update_rule(change: ItemChange) -> object:
        return call(lambda client: client.agents.update_app_rule(state.agent_id, change.item_id, change.changes))

    def save() -> None:
        state.save(root)

    if state.triggers is not None:
        _push_items(
            plan.triggers,
            state.triggers,
            result,
            fields=TRIGGER_FIELDS,
            clearable=TRIGGER_CLEARABLE,
            update=update_trigger,
            save=save,
        )
    if state.rules is not None:
        _push_items(
            plan.rules,
            state.rules,
            result,
            fields=RULE_FIELDS,
            clearable=RULE_CLEARABLE,
            update=update_rule,
            save=save,
        )
    return result
