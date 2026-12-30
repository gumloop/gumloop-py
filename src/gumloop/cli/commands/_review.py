from __future__ import annotations

import json
from collections.abc import Callable
from collections.abc import Mapping
from typing import Any

from gumloop.agent_folder.live import READ_ONLY_REASONS


def _list_agents(names: list[str], hidden_count: int) -> str:
    hidden = f"{hidden_count} more you cannot see" if names else f"{hidden_count} you cannot see"
    return ", ".join([*names, hidden] if hidden_count else names)


def _describe_shared_skill(details: Mapping[str, Any]) -> str:
    agents = _list_agents(details["agent_names"], details["hidden_agent_count"])
    return f"Skill {details['skill_name']} is also used by these agents, and its text goes back for them too: {agents}."


def _describe_restored_skill(details: Mapping[str, Any]) -> str:
    return f"Skill {details['skill_name']} goes back to the text it had then."


def _describe_unrestored_skill(details: Mapping[str, Any]) -> str:
    reason = READ_ONLY_REASONS.get(details["reason"], details["reason"])
    return f"Skill {details['name'] or details['skill_id']} stays as it is now, because {reason}."


def _describe_subagent_access(details: Mapping[str, Any]) -> str:
    agents = _list_agents(details["parent_names"], details["hidden_parent_count"])
    return f"These agents can call {details['agent_name']} today and can lose that: {agents}."


def _describe_agent_archive(details: Mapping[str, Any]) -> str:
    return (
        f"Agent {details['agent_name']} has {details['enabled_trigger_count']} active trigger(s) and"
        f" {details['integration_count']} connected channel(s), and {details['parent_agent_count']} agent(s) can"
        " call it."
        f"{' It is shared with other people.' if details['has_shared_access'] else ''}"
    )


def _describe_skill_archive(details: Mapping[str, Any]) -> str:
    attachments = details["attachments"]
    agents = _list_agents([agent["name"] for agent in attachments["agents"]], attachments["hidden_agent_count"])
    return f"Skill {details['skill_name']} is used by these agents: {agents}."


def _describe_session_archive(details: Mapping[str, Any]) -> str:
    return (
        f"This session has {details['active_run_count']} active run(s), {details['queued_message_count']} queued"
        f" message(s) and {details['pending_approval_count']} pending approval(s)."
    )


_DESCRIPTIONS: dict[str, Callable[[Mapping[str, Any]], str]] = {
    "agent_version_changes_shared_skill": _describe_shared_skill,
    "agent_version_restores_skill": _describe_restored_skill,
    "agent_version_leaves_skill_unrestored": _describe_unrestored_skill,
    "agent_move_subagent_access": _describe_subagent_access,
    "agent_archive_impact": _describe_agent_archive,
    "skill_archive_impact": _describe_skill_archive,
    "task_archive_impact": _describe_session_archive,
}


def _describe_issue(issue: Mapping[str, Any]) -> str:
    code, details = issue.get("code", "warning"), issue.get("details") or {}
    try:
        return _DESCRIPTIONS[code](details)
    except (KeyError, TypeError):
        return f"{code}: {json.dumps(details, sort_keys=True)}"


def describe_review(review: Mapping[str, Any]) -> str:
    issues = review.get("issues") or []
    if len(issues) == 1:
        return _describe_issue(issues[0])
    return "\n".join(f"{issue.get('item_id') or '-'}: {_describe_issue(issue)}" for issue in issues)
