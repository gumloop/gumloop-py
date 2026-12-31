from __future__ import annotations

from pathlib import Path
from typing import Any
from typing import Literal

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pydantic import ValidationError

from gumloop.agent_folder.paths import STATE_DIRECTORY
from gumloop.agent_folder.paths import resolve_inside
from gumloop.agent_folder.paths import write_atomically
from gumloop.errors import GumloopError

STATE_PATH = f"{STATE_DIRECTORY}/state.json"


class SkillState(BaseModel):
    directory: str
    version: int | None = None
    files: dict[str, str] = Field(default_factory=dict)


class FolderState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: Literal[1] = 1
    agent_id: str = Field(min_length=1)
    version: int | None = None
    prompt: str | None = None
    agent: dict[str, Any] = Field(default_factory=dict)
    skills: dict[str, SkillState] = Field(default_factory=dict)
    triggers: dict[str, dict[str, Any]] | None = None
    rules: dict[str, dict[str, Any]] | None = None
    test_sessions: dict[str, str] = Field(default_factory=dict)
    merging: str | None = None

    def save(self, root: Path) -> None:
        content = self.model_dump_json(indent=2) + "\n"
        write_atomically(resolve_inside(root, STATE_PATH), content.encode("utf-8"))


def load_state(root: Path) -> FolderState | None:
    path = resolve_inside(root, STATE_PATH)
    if not path.exists():
        return None
    try:
        return FolderState.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as error:
        raise GumloopError(f"Could not read {path}. Pull the agent into a new folder. ({error})") from error


def require_state(root: Path) -> FolderState:
    state = load_state(root)
    if state is None or state.version is None:
        raise GumloopError(f"{root} is not an agent folder. Start with `gumloop agents pull <agent_id> <folder>`.")
    return state
