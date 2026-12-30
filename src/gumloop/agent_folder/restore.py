from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field

import httpx

from gumloop import Gumloop
from gumloop.agent_folder.content import SKILLS
from gumloop.agent_folder.errors import FolderConflictError
from gumloop.agent_folder.live import READ_ONLY_REASONS
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.state import FolderState
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
from gumloop.types import AgentVersionDeployResponse

MOVED = "The live agent changed since you pulled, so nothing was restored. Pull to see the change, then try again."

Deploy = Callable[[Gumloop, list[str] | None], AgentVersionDeployResponse]
Review = Callable[[Deploy], AgentVersionDeployResponse]


@dataclass
class RestoreResult:
    version_id: str
    version: int | None
    skills: list[str] = field(default_factory=list)
    left: list[str] = field(default_factory=list)
    disconnected_tools: list[str] = field(default_factory=list)


def _name_skill(state: FolderState, skill_id: str, name: str | None) -> str:
    return f"{SKILLS}/{state.skills[skill_id].directory}" if skill_id in state.skills else name or skill_id


def check_restore(plan: Plan, *, force: bool) -> None:
    not_live = plan.list_not_live()
    if not_live and not force:
        raise GumloopError(
            f"This folder has changes that are not live: {'; '.join(not_live)}. Restoring would drop them, so nothing"
            " was done. Push them first, or restore with --force to drop them."
        )
    if plan.live_moved:
        raise FolderConflictError(MOVED)


def restore(state: FolderState, version_id: str, *, review: Review) -> RestoreResult:
    try:
        response = review(
            lambda client, codes: client.agents.deploy_version(
                state.agent_id, version_id, version=state.version, confirmed_warnings=codes
            )
        )
    except APIStatusError as error:
        if error.code == "agent_version_conflict":
            raise FolderConflictError(MOVED) from error
        raise
    except httpx.HTTPError as error:
        raise GumloopError(
            f"No reply arrived when restoring version {version_id} ({type(error).__name__}), so it may or may not"
            " be live. Pull to see what is live, then restore again if it is not."
        ) from error
    return RestoreResult(
        version_id=version_id,
        version=response.agent.version,
        skills=[_name_skill(state, skill_id, None) for skill_id in response.restored_skill_ids],
        left=[
            f"{_name_skill(state, skill.skill_id, skill.name)}: {READ_ONLY_REASONS.get(skill.reason, skill.reason)}"
            for skill in response.unrestored_skills
        ],
        disconnected_tools=response.disconnected_tools,
    )
