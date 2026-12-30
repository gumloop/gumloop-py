from __future__ import annotations

import shutil
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path
from typing import Any

from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.content import AGENT
from gumloop.agent_folder.content import PROMPT
from gumloop.agent_folder.content import RULES
from gumloop.agent_folder.content import SKILLS
from gumloop.agent_folder.content import TESTS
from gumloop.agent_folder.content import TRIGGERS
from gumloop.agent_folder.content import apply_changes
from gumloop.agent_folder.content import dump_json
from gumloop.agent_folder.content import dump_prompt
from gumloop.agent_folder.content import find_changes
from gumloop.agent_folder.content import fingerprint
from gumloop.agent_folder.content import hash_bytes
from gumloop.agent_folder.content import hash_files
from gumloop.agent_folder.content import have_overlap
from gumloop.agent_folder.content import list_leaves
from gumloop.agent_folder.content import list_missing
from gumloop.agent_folder.errors import FolderConflictError
from gumloop.agent_folder.folder import LocalFiles
from gumloop.agent_folder.folder import read_local
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.live import load_live
from gumloop.agent_folder.paths import STATE_DIRECTORY
from gumloop.agent_folder.paths import choose_directory
from gumloop.agent_folder.paths import resolve_inside
from gumloop.agent_folder.paths import set_writable
from gumloop.agent_folder.paths import write_atomically
from gumloop.agent_folder.state import FolderState
from gumloop.agent_folder.state import SkillState
from gumloop.agent_folder.state import load_state
from gumloop.agent_folder.testing import STARTER_TESTS
from gumloop.errors import GumloopError

LIVE_COPIES = f"{STATE_DIRECTORY}/live"

Items = dict[str, dict[str, Any]]


@dataclass
class PullResult:
    agent_id: str
    name: str
    version: int | None
    written: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    deleted_live: list[str] = field(default_factory=list)
    read_only: dict[str, str] = field(default_factory=dict)
    hidden: list[str] = field(default_factory=list)


@dataclass
class _Merge:
    keep_local: bool
    take_live: bool
    files: dict[str, bytes] = field(default_factory=dict)
    removed: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    deleted_live: list[str] = field(default_factory=list)
    conflicts: dict[str, bytes] = field(default_factory=dict)

    def write(self, path: str, content: bytes, *, is_edited: bool) -> None:
        self.files[path] = content
        if is_edited and self.take_live:
            self.dropped.append(path)

    def settle(self, path: str, *, local: bytes | None, base: str | None, live: bytes | None) -> None:
        if local == live:
            return
        is_edited = local is not None and hash_bytes(local) != base
        if self.take_live or not is_edited:
            if live is not None:
                self.write(path, live, is_edited=is_edited)
                return
            self.removed.append(path)
            if is_edited:
                self.dropped.append(path)
        elif base != (None if live is None else hash_bytes(live)) and not self.keep_local:
            self.conflicts[path] = live or b""

    def merge_fields(
        self, *, local: dict[str, Any] | None, base: dict[str, Any] | None, live: dict[str, Any]
    ) -> tuple[dict[str, Any], bool]:
        if self.take_live or local is None:
            return live, False
        ours = find_changes(local, base or {})
        theirs = {**dict.fromkeys(list_missing(live, base or {})), **list_leaves(find_changes(live, base or {}))}
        has_conflict = (
            not self.keep_local and bool(find_changes(ours, live)) and have_overlap(list_leaves(ours), theirs)
        )
        return apply_changes(live, ours), has_conflict

    def merge_items(self, path: str, *, local: list[dict[str, Any]] | None, base: Items | None, live: Items) -> None:
        local_by_id = {item["id"]: item for item in local or [] if item.get("id")}
        known = base or {}
        merged, has_conflict = [], False
        for item_id, item in live.items():
            result, conflicted = self.merge_fields(local=local_by_id.get(item_id), base=known.get(item_id), live=item)
            merged.append(result)
            has_conflict = has_conflict or conflicted
        for item in local or []:
            item_id = item.get("id")
            if item_id in live:
                continue
            if item_id not in known:
                merged.append(item)
            elif self.keep_local and find_changes(item, known[item_id]):
                merged.append(item)
                self.deleted_live.append(f"{path}: {item.get('name') or item_id}")
            elif not self.take_live and find_changes(item, known[item_id]):
                has_conflict = True
        if has_conflict:
            self.conflicts[path] = dump_json(list(live.values()))
        elif merged != local:
            self.write(path, dump_json(merged), is_edited=local is not None and local != list(known.values()))


def _merge_all(
    merge: _Merge, state: FolderState, local: LocalFiles, live: LiveAgent, skills: dict[str, SkillState]
) -> None:
    merge.settle(
        PROMPT,
        local=None if local.prompt is None else dump_prompt(local.prompt),
        base=None if state.prompt is None else hash_bytes(dump_prompt(state.prompt)),
        live=dump_prompt(live.prompt),
    )
    fields, has_conflict = merge.merge_fields(local=local.agent, base=state.agent, live=live.fields)
    if has_conflict:
        merge.conflicts[AGENT] = dump_json(live.fields)
    elif fields != local.agent:
        merge.write(AGENT, dump_json(fields), is_edited=local.agent is not None and local.agent != state.agent)
    if live.triggers is not None:
        merge.merge_items(TRIGGERS, local=local.triggers, base=state.triggers, live=live.triggers)
    if live.rules is not None:
        merge.merge_items(RULES, local=local.rules, base=state.rules, live=live.rules)
    for skill_id in state.skills.keys() | live.skills.keys():
        skill = skills.get(skill_id) or state.skills[skill_id]
        known = state.skills[skill_id].files if skill_id in state.skills else {}
        ours = local.skills.get(skill_id, {})
        theirs = live.skills[skill_id].files if skill_id in live.skills else {}
        for path in sorted(ours.keys() | theirs.keys()):
            merge.settle(
                f"{SKILLS}/{skill.directory}/{path}", local=ours.get(path), base=known.get(path), live=theirs.get(path)
            )


def _describe_skills(state: FolderState, live: LiveAgent) -> dict[str, SkillState]:
    taken = {skill.directory.casefold() for skill in state.skills.values()}
    skills = {}
    for skill_id, skill in live.skills.items():
        known = state.skills.get(skill_id)
        skills[skill_id] = SkillState(
            directory=known.directory if known else choose_directory(skill.name, skill_id, taken),
            version=skill.version,
            files=hash_files(skill.files),
        )
    return skills


def _identify_versions(version: int | None, skills: dict[str, SkillState]) -> list[Any]:
    return [version, {skill_id: skill.version for skill_id, skill in skills.items()}]


def _identify_live(live: LiveAgent) -> str:
    skills = {skill_id: hash_files(skill.files) for skill_id, skill in live.skills.items()}
    return fingerprint([live.prompt, live.fields, skills, live.triggers, live.rules])


def _stop_on_conflict(root: Path, state: FolderState, live: LiveAgent, conflicts: dict[str, bytes]) -> None:
    copies = resolve_inside(root, LIVE_COPIES)
    shutil.rmtree(copies, ignore_errors=True)
    for path, content in conflicts.items():
        write_atomically(resolve_inside(root, f"{LIVE_COPIES}/{path}"), content)
    state.merging = _identify_live(live)
    state.save(root)
    raise FolderConflictError(
        f"Changed both here and on the live agent: {', '.join(sorted(conflicts))}. Your files were not touched."
        f" The live ones are in {copies}. Put their changes into your files, then pull with --merged."
        " Or pull with --force to drop your changes."
    )


def _remove_file(root: Path, path: str) -> None:
    target = resolve_inside(root, path)
    target.unlink(missing_ok=True)
    skills = root / SKILLS
    for parent in target.parents:
        if parent in (skills, root) or any(parent.iterdir()):
            return
        parent.rmdir()


def pull(call: Caller, root: Path, agent_id: str, *, merged: bool = False, force: bool = False) -> PullResult:
    state = load_state(root)
    if state is not None and state.agent_id != agent_id:
        raise GumloopError(f"{root} holds agent {state.agent_id}. Pull {agent_id} into another folder.")
    live = load_live(call, agent_id)
    state = state or FolderState(agent_id=agent_id)
    if merged and state.merging != _identify_live(live):
        raise FolderConflictError("The live agent changed since you merged. Pull again to see what is new.")

    skills = _describe_skills(state, live)
    merge = _Merge(keep_local=merged, take_live=force)
    _merge_all(merge, state, read_local(root, state, skills), live, skills)
    if merge.conflicts:
        _stop_on_conflict(root, state, live, merge.conflicts)
    for path in [*merge.files, *merge.removed]:
        resolve_inside(root, path)
    if not resolve_inside(root, TESTS).exists():
        merge.files[TESTS] = STARTER_TESTS

    for path, content in sorted(merge.files.items()):
        write_atomically(resolve_inside(root, path), content)
    for path in merge.removed:
        _remove_file(root, path)
    read_only = {skill_id: skill.read_only for skill_id, skill in live.skills.items() if skill.read_only}
    for skill_id, skill in skills.items():
        for path in skill.files:
            set_writable(resolve_inside(root, f"{SKILLS}/{skill.directory}/{path}"), skill_id not in read_only)

    if _identify_versions(state.version, state.skills) != _identify_versions(live.source.version, skills):
        state.test_sessions = {}
    state.version = live.source.version
    state.prompt = live.prompt
    state.agent = live.fields
    state.skills = skills
    state.triggers = live.triggers
    state.rules = live.rules
    state.merging = None
    state.save(root)
    shutil.rmtree(resolve_inside(root, LIVE_COPIES), ignore_errors=True)
    return PullResult(
        agent_id=agent_id,
        name=live.source.name,
        version=live.source.version,
        written=sorted(merge.files),
        removed=merge.removed,
        dropped=sorted(merge.dropped),
        deleted_live=merge.deleted_live,
        read_only={f"{SKILLS}/{skills[skill_id].directory}": reason for skill_id, reason in read_only.items()},
        hidden=[name for name, items in (("triggers", live.triggers), ("rules", live.rules)) if items is None],
    )
