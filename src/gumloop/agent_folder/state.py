from __future__ import annotations

from pathlib import Path
from typing import Any
from typing import Literal

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pydantic import ValidationError

from gumloop.agent_folder.content import fingerprint
from gumloop.agent_folder.paths import STATE_DIRECTORY
from gumloop.agent_folder.paths import resolve_inside
from gumloop.agent_folder.paths import write_atomically
from gumloop.errors import GumloopError

STATE_PATH = f"{STATE_DIRECTORY}/state.json"


class SkillState(BaseModel):
    directory: str
    version_id: str | None = None
    read_only: str | None = None
    files: dict[str, str] = Field(default_factory=dict)

    @property
    def fingerprint(self) -> str:
        return fingerprint(self.files)


class SkillRecord(BaseModel):
    version_id: str
    fingerprint: str


class VersionRecord(BaseModel):
    version: int
    skills: dict[str, SkillRecord] = Field(default_factory=dict)


class SkillDraft(BaseModel):
    fingerprint: str
    version_id: str


class DraftState(BaseModel):
    fingerprint: str
    version_id: str


class TestedState(BaseModel):
    fingerprint: str
    passed: int = 0
    failed: int = 0
    not_judged: int = 0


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
    skill_drafts: dict[str, SkillDraft] = Field(default_factory=dict)
    draft: DraftState | None = None
    tested: TestedState | None = None
    test_sessions: dict[str, str] = Field(default_factory=dict)
    merging: str | None = None
    history: list[VersionRecord] = Field(default_factory=list)

    def record_skills(self) -> None:
        if self.version is None:
            return
        record = VersionRecord(
            version=self.version,
            skills={
                skill_id: SkillRecord(version_id=skill.version_id, fingerprint=skill.fingerprint)
                for skill_id, skill in self.skills.items()
                if skill.version_id is not None
            },
        )
        if not self.history or self.history[-1] != record:
            self.history.append(record)

    def find_skill_records(self, version: int) -> dict[str, SkillRecord]:
        records = [record.skills for record in self.history if record.version == version]
        if not records:
            return {}
        return records[0] if version == self.version else records[-1]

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
