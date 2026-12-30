from __future__ import annotations

import io
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.content import AGENT
from gumloop.agent_folder.content import RULE_CLEARABLE
from gumloop.agent_folder.content import RULE_FIELDS
from gumloop.agent_folder.content import TRIGGER_CLEARABLE
from gumloop.agent_folder.content import TRIGGER_FIELDS
from gumloop.agent_folder.content import apply_changes
from gumloop.agent_folder.content import find_changes
from gumloop.agent_folder.content import hash_files
from gumloop.agent_folder.content import merge_knowledge_sources
from gumloop.agent_folder.content import without_secrets
from gumloop.agent_folder.errors import FolderConflictError
from gumloop.agent_folder.errors import describe_error
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.plan import ItemChange
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.plan import SkillChange
from gumloop.agent_folder.state import FolderState
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
from gumloop.types import AgentTool
from gumloop.types import AgentUpdateRequest

MOVED = "The live agent changed since you pulled, so nothing went live. Pull to bring the changes in, then try again."
SAVED_BY_SOMEONE = (
    "someone saved it after you pulled, so it was refused. Pull to bring their change in, then push again"
)
NOT_SENT = "not sent, because the change before it did not go live"
VERSION_CONFLICTS = frozenset({"agent_version_conflict", "skill_version_conflict"})


@dataclass
class PushResult:
    version: int | None
    live: list[str] = field(default_factory=list)
    not_live: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Step:
    labels: list[str]
    send: Callable[[], None] | None


def stop_if_moved(plan: Plan) -> None:
    if plan.conflicts:
        raise FolderConflictError(
            f"{MOVED} Changed live: {', '.join(plan.changed_live) or 'settings outside the folder'}."
        )


def _has_hidden_parts(tool: AgentTool) -> bool:
    sent = tool.model_dump(mode="json", exclude_unset=True)
    selectors = (sent.pop("credentials_to_use", None) or {}).values()
    hidden = {name: item for name, item in find_changes(sent, without_secrets(sent)).items() if item}
    return (
        bool(hidden)
        or any(selector.get("is_default") is not True for selector in selectors)
        or (tool.type == "mcp_server" and not tool.server_id)
        or "password_manager" in (tool.metadata or {})
    )


def _identify_tool(tool: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(tool.get(name) for name in ("type", "server_id", "saved_item_id"))


def _restore_default_accounts(tools: list[dict[str, Any]], live: LiveAgent) -> list[dict[str, Any]]:
    chosen = sorted(
        {tool.name or tool.server_id or str(tool.type) for tool in live.source.tools if _has_hidden_parts(tool)}
    )
    if chosen:
        raise GumloopError(
            f"The tools list in {AGENT} cannot be pushed: the folder does not hold the chosen account or"
            f" address of {', '.join(chosen)}, so pushing the list would disconnect it. Put the list back as"
            " it was pulled, and change tools with `gumloop agents attach-mcp-server` or in the app."
        )
    accounts = {}
    for tool in live.source.tools:
        sent = tool.model_dump(mode="json", exclude_unset=True)
        if sent.get("credentials_to_use"):
            accounts[_identify_tool(without_secrets(sent))] = sent["credentials_to_use"]
    return [
        {**tool, "credentials_to_use": accounts[_identify_tool(tool)]} if _identify_tool(tool) in accounts else tool
        for tool in tools
    ]


def _build_request(plan: Plan, live: LiveAgent) -> dict[str, Any]:
    request = plan.fields
    if plan.prompt is not None:
        request["system_prompt"] = plan.prompt
    if request.get("description", "") is None:
        request["description"] = ""
    if "tools" in request:
        request["tools"] = _restore_default_accounts(request["tools"] or [], live)
    return AgentUpdateRequest.build(request, version=plan.version) if request else {}


def _zip_files(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in sorted(files.items()):
            archive.writestr(path, content)
    return buffer.getvalue()


def _describe_refusal(error: Exception) -> str:
    if isinstance(error, APIStatusError) and error.code in VERSION_CONFLICTS:
        return SAVED_BY_SOMEONE
    if isinstance(error, httpx.HTTPError):
        return f"no reply arrived ({type(error).__name__}), so it may or may not be live. Push again to check it"
    return describe_error(error)


def _plan_skill_step(call: Caller, root: Path, state: FolderState, change: SkillChange) -> Step:
    if change.is_live:
        return Step(change.paths, None)
    archive = _zip_files(change.files)

    def send() -> None:
        response = call(
            lambda client: client.skills.update(
                change.skill_id, [(f"{change.directory}.zip", archive, "application/zip")], version=change.version
            )
        )
        known = state.skills[change.skill_id]
        known.files, known.version = hash_files(change.files), response.skill.major_version
        state.save(root)

    return Step(change.paths, send)


def _plan_agent_step(call: Caller, root: Path, state: FolderState, plan: Plan, live: LiveAgent) -> Step:
    labels = plan.list_agent_changes()
    if (plan.prompt is None or plan.prompt == live.prompt) and not find_changes(plan.fields, live.fields):
        return Step(labels, None)
    request = _build_request(plan, live)

    def send() -> None:
        response = call(lambda client: client.agents.update(state.agent_id, request))
        state.version = response.agent.version
        state.prompt = state.prompt if plan.prompt is None else plan.prompt
        state.agent = apply_changes(state.agent, plan.fields)
        state.save(root)

    return Step(labels, send)


def _plan_source_step(call: Caller, root: Path, state: FolderState, source: dict[str, Any], live: LiveAgent) -> Step:
    labels = [f"{AGENT}: knowledge source {source['connector_id']}"]
    if source in (live.fields.get("knowledge_sources") or []):
        return Step(labels, None)

    def send() -> None:
        call(
            lambda client: client.agents.attach_knowledge_source(
                state.agent_id, source["connector_id"], config=source.get("config")
            )
        )
        attached = state.agent.get("knowledge_sources") or []
        state.agent = {**state.agent, "knowledge_sources": merge_knowledge_sources([source], attached)}
        state.save(root)

    return Step(labels, send)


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


def plan_steps(call: Caller, root: Path, state: FolderState, plan: Plan, live: LiveAgent) -> list[Step]:
    stop_if_moved(plan)
    return [
        *(_plan_skill_step(call, root, state, change) for change in plan.skills),
        *([_plan_agent_step(call, root, state, plan, live)] if plan.prompt is not None or plan.fields else []),
        *(_plan_source_step(call, root, state, source, live) for source in plan.sources),
    ]


def _run_steps(steps: list[Step], result: PushResult) -> bool:
    refused = False
    for step in steps:
        if refused:
            result.not_live.update(dict.fromkeys(step.labels, NOT_SENT))
            continue
        try:
            if step.send is not None:
                step.send()
        except (GumloopError, ValidationError, httpx.HTTPError) as error:
            refused = True
            result.not_live.update(dict.fromkeys(step.labels, _describe_refusal(error)))
        else:
            result.live.extend(step.labels)
    return not refused


def push(call: Caller, root: Path, state: FolderState, plan: Plan, steps: list[Step]) -> PushResult:
    result = PushResult(version=state.version)
    if not _run_steps(steps, result):
        result.not_live.update(dict.fromkeys((change.label for change in plan.items), NOT_SENT))
        return result
    result.version = state.version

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
