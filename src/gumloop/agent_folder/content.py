from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from typing import Any

from gumloop.errors import GumloopError
from gumloop.types import Agent
from gumloop.types import AgentAppRule
from gumloop.types import AgentTrigger

PROMPT = "prompt.md"
AGENT = "agent.json"
TRIGGERS = "triggers.json"
RULES = "rules.json"
TESTS = "tests.json"
SKILLS = "skills"

AGENT_FIELDS = ("name", "description", "model_name", "metadata", "tools", "resources", "knowledge_sources")
TRIGGER_FIELDS = (
    "name",
    "prompt",
    "cron_expression",
    "run_at",
    "timezone",
    "pass_raw_data",
    "enabled",
    "max_failures",
    "model_name",
    "reasoning_effort",
)
TRIGGER_CLEARABLE = frozenset({"model_name", "reasoning_effort"})
RULE_FIELDS = ("name", "description", "status", "server_id", "config", "priority")
RULE_CLEARABLE = frozenset({"description", "server_id"})

_SECRET_KEYS = frozenset(
    {"secret_id", "credentials_to_use", "additional_credentials_to_use", "mcp_server_url", "webhook_url"}
)
_SETTINGS_OUTSIDE_VERSIONS = frozenset({"self_improvement", "tool_discovery", "messaging"})
_SETTINGS_REPLACED_WHOLE = frozenset({"avatar", "model_settings"})


def without_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: without_secrets(item)
            for key, item in value.items()
            if key not in _SECRET_KEYS and not (key == "server_id" and isinstance(item, str) and "://" in item)
        }
    if isinstance(value, list):
        return [without_secrets(item) for item in value]
    return value


def describe_agent(agent: Agent) -> dict[str, Any]:
    sent = agent.model_dump(mode="json", exclude_unset=True)
    settings = {
        key: item for key, item in (sent.get("metadata") or {}).items() if key not in _SETTINGS_OUTSIDE_VERSIONS
    }
    fields = {**sent, "metadata": settings}
    return without_secrets({name: fields[name] for name in AGENT_FIELDS if fields.get(name) is not None})


def describe_trigger(trigger: AgentTrigger) -> dict[str, Any]:
    sent = trigger.model_dump(mode="json")
    integration = {"integration": sent["integration"]} if sent["integration"] else {}
    fields = {name: sent[name] for name in ("id", "type", *TRIGGER_FIELDS)}
    return without_secrets({**{name: item for name, item in fields.items() if item is not None}, **integration})


def describe_rule(rule: AgentAppRule) -> dict[str, Any]:
    sent = rule.model_dump(mode="json")
    return without_secrets({name: sent[name] for name in ("id", *RULE_FIELDS) if sent[name] is not None})


def dump_json(value: Any) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def dump_prompt(prompt: str) -> bytes:
    return f"{prompt}\n".encode()


def parse_prompt(content: bytes) -> str:
    try:
        return content.decode("utf-8").removesuffix("\n")
    except UnicodeDecodeError as error:
        raise GumloopError(f"{PROMPT} is not UTF-8 text.") from error


def hash_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def hash_files(files: dict[str, bytes]) -> dict[str, str]:
    return {path: hash_bytes(content) for path, content in files.items()}


def fingerprint(value: Any) -> str:
    return hash_bytes(json.dumps(value, sort_keys=True).encode("utf-8"))


def _is_same(new: Any, old: Any) -> bool:
    return new == old or (new in (None, "") and old in (None, ""))


def find_changes(new: dict[str, Any], old: dict[str, Any]) -> dict[str, Any]:
    changes = {}
    for key, item in new.items():
        if _is_same(item, old.get(key)):
            continue
        if isinstance(item, dict) and isinstance(old.get(key), dict) and key not in _SETTINGS_REPLACED_WHOLE:
            if nested := find_changes(item, old[key]):
                changes[key] = nested
        else:
            changes[key] = item
    return changes


def apply_changes(old: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    result = dict(old)
    for key, item in changes.items():
        if isinstance(item, dict) and isinstance(result.get(key), dict) and key not in _SETTINGS_REPLACED_WHOLE:
            result[key] = apply_changes(result[key], item)
        else:
            result[key] = item
    return result


def list_missing(new: dict[str, Any], old: dict[str, Any], prefix: str = "") -> list[str]:
    missing = []
    for key, item in old.items():
        if key not in new:
            missing.append(f"{prefix}{key}")
        elif isinstance(item, dict) and isinstance(new[key], dict) and key not in _SETTINGS_REPLACED_WHOLE:
            missing.extend(list_missing(new[key], item, f"{prefix}{key}."))
    return missing


def list_leaves(changes: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    leaves = {}
    for key, item in changes.items():
        if isinstance(item, dict) and item and key not in _SETTINGS_REPLACED_WHOLE:
            leaves.update(list_leaves(item, f"{prefix}{key}."))
        else:
            leaves[f"{prefix}{key}"] = item
    return leaves


def have_overlap(ours: dict[str, Any], theirs: dict[str, Any]) -> bool:
    return any(
        (one == other and ours[one] != theirs[other]) or one.startswith(f"{other}.") or other.startswith(f"{one}.")
        for one in ours
        for other in theirs
    )


def merge_knowledge_sources(local: list[dict[str, Any]], live: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ours = {source["connector_id"]: source for source in local}
    known = {source["connector_id"] for source in live}
    kept = [ours.get(source["connector_id"], source) for source in live]
    return [*kept, *(source for source in local if source["connector_id"] not in known)]


def index_by_id(items: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in items}
