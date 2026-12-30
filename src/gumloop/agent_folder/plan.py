from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from dataclasses import field
from typing import Any

from gumloop.agent_folder.content import AGENT
from gumloop.agent_folder.content import PROMPT
from gumloop.agent_folder.content import RULES
from gumloop.agent_folder.content import SKILLS
from gumloop.agent_folder.content import TRIGGERS
from gumloop.agent_folder.content import find_changes
from gumloop.agent_folder.content import hash_files
from gumloop.agent_folder.content import list_leaves
from gumloop.agent_folder.content import list_missing
from gumloop.agent_folder.content import merge_knowledge_sources
from gumloop.agent_folder.folder import LocalFiles
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.state import FolderState
from gumloop.agent_folder.state import SkillState


@dataclass(frozen=True)
class ItemChange:
    kind: str
    item_id: str
    name: str
    changes: dict[str, Any]
    base: dict[str, Any]
    live: dict[str, Any] | None

    @property
    def label(self) -> str:
        return f"{self.kind} {self.name} ({self.item_id})"

    @property
    def is_live(self) -> bool:
        return self.live is not None and not find_changes(self.changes, self.live)

    @property
    def moved(self) -> bool:
        return not self.is_live and self.live != self.base


@dataclass(frozen=True)
class SkillChange:
    skill_id: str
    directory: str
    files: dict[str, bytes]
    changed: list[str]
    version: int
    is_live: bool
    moved: bool

    @property
    def paths(self) -> list[str]:
        return [f"{SKILLS}/{self.directory}/{path}" for path in self.changed]


@dataclass(frozen=True)
class Plan:
    version: int | None
    prompt: str | None = None
    agent: dict[str, Any] = field(default_factory=dict)
    skills: list[SkillChange] = field(default_factory=list)
    triggers: list[ItemChange] = field(default_factory=list)
    rules: list[ItemChange] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    not_pushed: list[str] = field(default_factory=list)
    changed_live: list[str] = field(default_factory=list)
    live_moved: bool = False
    agent_is_live: bool = False

    @property
    def fields(self) -> dict[str, Any]:
        return {name: value for name, value in self.agent.items() if name != "knowledge_sources"}

    @property
    def items(self) -> list[ItemChange]:
        return [*self.triggers, *self.rules]

    @property
    def is_empty(self) -> bool:
        return self.prompt is None and not self.agent and not self.skills and not self.items

    @property
    def conflicts(self) -> bool:
        changes_agent = (self.prompt is not None or bool(self.agent)) and not self.agent_is_live
        skills = [skill for skill in self.skills if not skill.is_live]
        return (self.live_moved and (changes_agent or bool(skills))) or any(skill.moved for skill in skills)

    def list_agent_changes(self) -> list[str]:
        return [
            *([PROMPT] if self.prompt is not None else []),
            *(f"{AGENT}: {name}" for name in sorted(list_leaves(self.fields))),
        ]

    def list_source_changes(self) -> list[str]:
        return [f"{AGENT}: knowledge source {source['connector_id']}" for source in self.sources]

    def list_changed_here(self) -> list[str]:
        skills = (path for skill in self.skills for path in skill.paths)
        items = (f"{change.label}: {', '.join(sorted(change.changes))}" for change in self.items)
        return [*self.list_agent_changes(), *self.list_source_changes(), *skills, *items]

    def list_not_live(self) -> list[str]:
        agent = [] if self.agent_is_live else [*self.list_agent_changes(), *self.list_source_changes()]
        skills = (path for skill in self.skills if not skill.is_live for path in skill.paths)
        items = (change.label for change in self.items if not change.is_live)
        return [*agent, *skills, *items, *(reason.rstrip(".") for reason in self.not_pushed)]


def _plan_skill(skill_id: str, state: SkillState, local: dict[str, bytes], live: LiveAgent) -> SkillChange | None:
    hashes = hash_files(local)
    changed = sorted(path for path, digest in hashes.items() if state.files.get(path) != digest)
    if not changed:
        return None
    current = live.skills.get(skill_id)
    live_files = current.files if current else {}
    files = {**live_files, **local}
    return SkillChange(
        skill_id=skill_id,
        directory=state.directory,
        files=files,
        changed=changed,
        version=current.version if current else 0,
        is_live=files == live_files,
        moved=hash_files(live_files) != state.files,
    )


def plan_items(
    kind: str,
    local: list[dict[str, Any]],
    base: dict[str, dict[str, Any]],
    live: dict[str, dict[str, Any]] | None,
) -> list[ItemChange]:
    return [
        ItemChange(
            kind=kind,
            item_id=item["id"],
            name=str(item.get("name") or base[item["id"]].get("name") or "without a name"),
            changes=changes,
            base=base[item["id"]],
            live=(live or {}).get(item["id"]),
        )
        for item in local
        if item.get("id") in base and (changes := find_changes(item, base[item["id"]]))
    ]


def _list_new_items(kind: str, path: str, local: list[dict[str, Any]], base: dict[str, Any], command: str) -> list[str]:
    return [
        f"{path}: {kind} {item.get('name') or item.get('id') or 'without a name'} is not on the live agent."
        f" Create it with `{command}`, then pull."
        for item in local
        if item.get("id") not in base
    ]


def _list_missing_items(kind: str, local: list[dict[str, Any]], base: dict[str, dict[str, Any]]) -> Iterable[str]:
    ids = {item.get("id") for item in local}
    return (f"{kind} {item.get('name') or ''} ({item_id})" for item_id, item in base.items() if item_id not in ids)


def _list_changed_live(state: FolderState, live: LiveAgent) -> list[str]:
    skill_ids = sorted(state.skills.keys() | live.skills.keys())
    return [
        *([PROMPT] if live.prompt != state.prompt else []),
        *([AGENT] if live.fields != state.agent else []),
        *(
            f"{SKILLS}/{state.skills[skill_id].directory if skill_id in state.skills else live.skills[skill_id].name}"
            for skill_id in skill_ids
            if skill_id not in state.skills
            or skill_id not in live.skills
            or hash_files(live.skills[skill_id].files) != state.skills[skill_id].files
        ),
        *([TRIGGERS] if live.triggers != state.triggers else []),
        *([RULES] if live.rules != state.rules else []),
    ]


def _plan_agent(state: FolderState, local: dict[str, Any]) -> dict[str, Any]:
    changes = find_changes(local, state.agent)
    if "knowledge_sources" in changes:
        attached = state.agent.get("knowledge_sources") or []
        sources = merge_knowledge_sources(changes.pop("knowledge_sources"), attached)
        if sources != attached:
            changes["knowledge_sources"] = sources
    return changes


def _list_missing_sources(state: FolderState, local: dict[str, Any]) -> list[str]:
    kept = {
        source["connector_id"] for source in local.get("knowledge_sources", state.agent.get("knowledge_sources")) or []
    }
    attached = state.agent.get("knowledge_sources") or []
    return [
        f"{AGENT}: knowledge source {source['connector_id']}"
        for source in attached
        if source["connector_id"] not in kept
    ]


def make_plan(state: FolderState, local: LocalFiles, live: LiveAgent) -> Plan:
    prompt = local.prompt if local.prompt is not None and local.prompt != state.prompt else None
    agent = _plan_agent(state, local.agent) if local.agent is not None else {}
    triggers, rules = local.triggers or [], local.rules or []
    attached = state.agent.get("knowledge_sources") or []
    skills, kept, not_pushed = [], [], []
    for skill_id, skill in state.skills.items():
        change = _plan_skill(skill_id, skill, local.skills.get(skill_id, {}), live)
        read_only = live.skills[skill_id].read_only if skill_id in live.skills else None
        if change is not None and read_only:
            not_pushed.append(f"{SKILLS}/{skill.directory} is read-only for you, because {read_only}.")
        elif change is not None:
            skills.append(change)
        missing = sorted(skill.files.keys() - local.skills.get(skill_id, {}).keys())
        kept.extend(f"{SKILLS}/{skill.directory}/{path}" for path in missing)
    if local.prompt is None:
        kept.append(PROMPT)
    kept.extend(
        [AGENT] if local.agent is None else [f"{AGENT}: {name}" for name in list_missing(local.agent, state.agent)]
    )
    kept.extend(_list_missing_sources(state, local.agent or {}))
    kept.extend(_list_missing_items("trigger", triggers, state.triggers or {}))
    kept.extend(_list_missing_items("rule", rules, state.rules or {}))
    not_pushed.extend(
        f"{SKILLS}/{name} is not a skill of this agent. Create it with `gumloop skills create`, attach it, then pull."
        for name in local.unknown_skills
    )
    not_pushed.extend(
        _list_new_items("trigger", TRIGGERS, triggers, state.triggers or {}, "gumloop agents triggers create")
    )
    not_pushed.extend(_list_new_items("rule", RULES, rules, state.rules or {}, "gumloop agents create-app-rule"))
    return Plan(
        version=state.version,
        prompt=prompt,
        agent=agent,
        skills=skills,
        triggers=plan_items("trigger", triggers, state.triggers or {}, live.triggers),
        rules=plan_items("rule", rules, state.rules or {}, live.rules),
        sources=[source for source in agent.get("knowledge_sources") or [] if source not in attached],
        kept=kept,
        not_pushed=not_pushed,
        changed_live=_list_changed_live(state, live),
        live_moved=live.source.version != state.version,
        agent_is_live=(prompt is None or prompt == live.prompt) and not find_changes(agent, live.fields),
    )
