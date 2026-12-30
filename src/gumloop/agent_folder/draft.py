from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.content import AGENT
from gumloop.agent_folder.content import find_changes
from gumloop.agent_folder.content import without_secrets
from gumloop.agent_folder.errors import FolderConflictError
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.plan import SkillChange
from gumloop.agent_folder.state import DraftState
from gumloop.agent_folder.state import FolderState
from gumloop.agent_folder.state import SkillDraft
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
from gumloop.types import AgentTool

MOVED = "The live agent changed since you pulled, so nothing went live. Pull to bring the changes in, then try again."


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
    request = {name: value for name, value in plan.agent.items() if name != "knowledge_sources"}
    if plan.prompt is not None:
        request["system_prompt"] = plan.prompt
    if request.get("description", "") is None:
        request["description"] = ""
    if "tools" in request:
        request["tools"] = _restore_default_accounts(request["tools"] or [], live)
    if "knowledge_sources" in plan.agent:
        attached = live.fields.get("knowledge_sources") or []
        request["knowledge_sources"] = [
            {"connector_id": source["connector_id"], "operation": "upsert", "config": source.get("config")}
            for source in plan.agent["knowledge_sources"] or []
            if source not in attached
        ]
    return request


def _zip_files(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in sorted(files.items()):
            archive.writestr(path, content)
    return buffer.getvalue()


def _save_skill_draft(call: Caller, root: Path, state: FolderState, change: SkillChange) -> str:
    saved = state.skill_drafts.get(change.skill_id)
    if saved is not None and saved.fingerprint == change.fingerprint:
        return saved.version_id
    archive = _zip_files(change.files)
    try:
        response = call(
            lambda client: client.skills.save_draft_version(
                change.skill_id, [(f"{change.directory}.zip", archive, "application/zip")]
            )
        )
    except APIStatusError as error:
        if error.status_code != 403 or error.code == "api_key_action_required":
            raise
        state.skills[change.skill_id].read_only = "you may use it but not edit it"
        state.save(root)
        raise GumloopError(
            f"You cannot edit skill {change.directory}, so nothing was saved. Your change to it will be left out from"
            " now on. Run the command again to go on without it."
        ) from error
    state.skill_drafts[change.skill_id] = SkillDraft(fingerprint=change.fingerprint, version_id=response.version.id)
    state.save(root)
    return response.version.id


def has_saved_draft(state: FolderState, plan: Plan) -> bool:
    return state.draft is not None and state.draft.fingerprint == plan.fingerprint


def ensure_draft(call: Caller, root: Path, state: FolderState, plan: Plan, live: LiveAgent) -> str:
    if state.draft is not None and has_saved_draft(state, plan):
        return state.draft.version_id
    request = _build_request(plan, live)
    skills = [
        {
            "skill_id": change.skill_id,
            "operation": "attach",
            "version_id": _save_skill_draft(call, root, state, change),
        }
        for change in plan.skills
    ]
    try:
        response = call(
            lambda client: client.agents.save_draft_version(
                state.agent_id, {**request, **({"skills": skills} if skills else {})}, version=state.version
            )
        )
    except APIStatusError as error:
        if error.code == "agent_version_conflict":
            raise FolderConflictError(MOVED) from error
        raise
    state.draft = DraftState(fingerprint=plan.fingerprint, version_id=response.version.id)
    state.save(root)
    return response.version.id
