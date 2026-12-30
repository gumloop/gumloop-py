from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path
from typing import Any

from gumloop.agent_folder.content import AGENT
from gumloop.agent_folder.content import AGENT_FIELDS
from gumloop.agent_folder.content import PROMPT
from gumloop.agent_folder.content import RULES
from gumloop.agent_folder.content import SKILLS
from gumloop.agent_folder.content import TRIGGERS
from gumloop.agent_folder.content import parse_prompt
from gumloop.agent_folder.paths import check_relative_path
from gumloop.agent_folder.paths import resolve_inside
from gumloop.agent_folder.state import FolderState
from gumloop.agent_folder.state import SkillState
from gumloop.errors import GumloopError


@dataclass(frozen=True)
class LocalFiles:
    prompt: str | None = None
    agent: dict[str, Any] | None = None
    skills: dict[str, dict[str, bytes]] = field(default_factory=dict)
    triggers: list[dict[str, Any]] | None = None
    rules: list[dict[str, Any]] | None = None
    unknown_skills: list[str] = field(default_factory=list)


def _read_file(root: Path, path: str) -> bytes | None:
    target = resolve_inside(root, path)
    try:
        return target.read_bytes() if target.exists() else None
    except OSError as error:
        raise GumloopError(f"Could not read {target}: {error.strerror or error}") from error


def _read_json(root: Path, path: str) -> Any:
    content = _read_file(root, path)
    if content is None:
        return None
    try:
        return json.loads(content)
    except ValueError as error:
        raise GumloopError(f"{path} is not valid JSON: {error}") from error


def _read_items(root: Path, path: str) -> list[dict[str, Any]] | None:
    items = _read_json(root, path)
    if items is None:
        return None
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise GumloopError(f"{path} must be a list of objects.")
    ids = [item["id"] for item in items if item.get("id")]
    if len(ids) != len(set(ids)):
        raise GumloopError(f"{path} has the same id twice.")
    return items


def _read_agent(root: Path) -> dict[str, Any] | None:
    fields = _read_json(root, AGENT)
    if fields is None:
        return None
    if not isinstance(fields, dict):
        raise GumloopError(f"{AGENT} must be an object.")
    if unknown := sorted(fields.keys() - set(AGENT_FIELDS)):
        raise GumloopError(f"{AGENT} has fields that cannot be pushed: {', '.join(unknown)}.")
    if cleared := sorted(name for name, item in fields.items() if item is None and name != "description"):
        raise GumloopError(f"{AGENT} cannot clear {', '.join(cleared)}. Leave the field out to keep it as it is live.")
    sources = fields.get("knowledge_sources", [])
    if not isinstance(sources, list) or not all(
        isinstance(item, dict) and item.get("connector_id") for item in sources
    ):
        raise GumloopError(f"{AGENT}: knowledge_sources must be a list of objects with a connector_id.")
    return fields


def _read_skill(root: Path, directory: str) -> dict[str, bytes]:
    base = resolve_inside(root, f"{SKILLS}/{check_relative_path(directory)}")
    files = {}
    for target in sorted(base.rglob("*")) if base.is_dir() else []:
        path = target.relative_to(base).as_posix()
        if any(part.startswith(".") for part in path.split("/")):
            continue
        resolve_inside(base, path)
        if target.is_file():
            files[check_relative_path(path)] = target.read_bytes()
    return files


def _list_unknown_skills(root: Path, state: FolderState) -> list[str]:
    base = resolve_inside(root, SKILLS)
    known = {skill.directory for skill in state.skills.values()}
    found = [target.name for target in base.iterdir() if target.is_dir()] if base.is_dir() else []
    return sorted(name for name in found if name not in known and not name.startswith("."))


def read_local(root: Path, state: FolderState, arriving: Mapping[str, SkillState] | None = None) -> LocalFiles:
    prompt = _read_file(root, PROMPT)
    skills = {**(arriving or {}), **state.skills}
    return LocalFiles(
        prompt=None if prompt is None else parse_prompt(prompt),
        agent=_read_agent(root),
        skills={skill_id: _read_skill(root, skill.directory) for skill_id, skill in skills.items()},
        triggers=_read_items(root, TRIGGERS),
        rules=_read_items(root, RULES),
        unknown_skills=_list_unknown_skills(root, state),
    )
