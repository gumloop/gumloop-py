from __future__ import annotations

import difflib
from dataclasses import dataclass
from dataclasses import field
from typing import Any

from gumloop.agent_folder.content import AGENT
from gumloop.agent_folder.content import PROMPT
from gumloop.agent_folder.content import RULES
from gumloop.agent_folder.content import SKILLS
from gumloop.agent_folder.content import TRIGGERS
from gumloop.agent_folder.content import apply_changes
from gumloop.agent_folder.content import dump_json
from gumloop.agent_folder.content import dump_prompt
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.plan import ItemChange
from gumloop.agent_folder.plan import Plan


@dataclass(frozen=True)
class FolderDiff:
    pulled_version: int | None
    live_version: int | None
    changed_here: list[str] = field(default_factory=list)
    changed_live: list[str] = field(default_factory=list)
    changed_in_both: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    not_pushed: list[str] = field(default_factory=list)
    text: str = ""


def _compare(path: str, live: bytes, local: bytes) -> list[str]:
    if live == local:
        return []
    try:
        before, after = live.decode("utf-8").splitlines(), local.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return [f"{path}: the file changed and is not text"]
    return list(difflib.unified_diff(before, after, f"live/{path}", f"folder/{path}", lineterm=""))


def _compare_items(path: str, changes: list[ItemChange], live: dict[str, dict[str, Any]] | None) -> list[str]:
    current = live or {}
    after = {change.item_id: apply_changes(change.live or change.base, change.changes) for change in changes}
    return _compare(path, dump_json(list(current.values())), dump_json(list({**current, **after}.values())))


def _list_changed_files(plan: Plan) -> list[str]:
    return [
        *([PROMPT] if plan.prompt is not None else []),
        *([AGENT] if plan.agent else []),
        *(f"{SKILLS}/{skill.directory}" for skill in plan.skills),
        *([TRIGGERS] if plan.triggers else []),
        *([RULES] if plan.rules else []),
    ]


def make_diff(plan: Plan, live: LiveAgent) -> FolderDiff:
    lines = _compare(PROMPT, dump_prompt(live.prompt), dump_prompt(live.prompt if plan.prompt is None else plan.prompt))
    lines += _compare(AGENT, dump_json(live.fields), dump_json(apply_changes(live.fields, plan.agent)))
    for change in plan.skills:
        current = live.skills[change.skill_id].files if change.skill_id in live.skills else {}
        for path in change.changed:
            lines += _compare(f"{SKILLS}/{change.directory}/{path}", current.get(path, b""), change.files[path])
    lines += _compare_items(TRIGGERS, plan.triggers, live.triggers)
    lines += _compare_items(RULES, plan.rules, live.rules)
    return FolderDiff(
        pulled_version=plan.version,
        live_version=live.source.version,
        changed_here=plan.list_changed_here(),
        changed_live=plan.changed_live,
        changed_in_both=[path for path in _list_changed_files(plan) if path in plan.changed_live],
        kept=plan.kept,
        not_pushed=plan.not_pushed,
        text="\n".join(lines),
    )
