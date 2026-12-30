from __future__ import annotations

import io
import stat
import zipfile
from dataclasses import dataclass
from dataclasses import field
from typing import Any

import httpx

from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.content import describe_agent
from gumloop.agent_folder.content import describe_rule
from gumloop.agent_folder.content import describe_trigger
from gumloop.agent_folder.content import fingerprint
from gumloop.agent_folder.content import hash_files
from gumloop.agent_folder.content import index_by_id
from gumloop.agent_folder.paths import check_relative_path
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
from gumloop.types import Agent

MAX_SKILL_BYTES = 200 * 1024 * 1024
ORGANIZATION_SKILL = "it belongs to the organization and may be synced from GitHub"
SHARED_SKILL = "it is shared with you to use, not to edit"


@dataclass(frozen=True)
class LiveSkill:
    skill_id: str
    name: str
    version_id: str | None
    files: dict[str, bytes]

    @property
    def fingerprint(self) -> str:
        return fingerprint(hash_files(self.files))


@dataclass(frozen=True)
class LiveAgent:
    source: Agent
    fields: dict[str, Any]
    skills: dict[str, LiveSkill] = field(default_factory=dict)
    triggers: dict[str, dict[str, Any]] | None = None
    rules: dict[str, dict[str, Any]] | None = None

    @property
    def prompt(self) -> str:
        return self.source.system_prompt or ""


def read_archive(content: bytes, *, skill_id: str) -> dict[str, bytes]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = [entry for entry in archive.infolist() if not entry.is_dir()]
            if sum(entry.file_size for entry in entries) > MAX_SKILL_BYTES:
                raise GumloopError(f"Skill {skill_id} is too large to pull.")
            if any(stat.S_ISLNK(entry.external_attr >> 16) for entry in entries):
                raise GumloopError(f"Skill {skill_id} contains a link, so nothing was written.")
            files = {check_relative_path(entry.filename): archive.read(entry) for entry in entries}
    except zipfile.BadZipFile as error:
        raise GumloopError(f"The download of skill {skill_id} is damaged. Try again.") from error
    if len({path.casefold() for path in files}) != len(entries):
        raise GumloopError(f"Skill {skill_id} has two files with the same name, so nothing was written.")
    return files


def load_skill(call: Caller, skill_id: str) -> LiveSkill:
    download = call(lambda client: client.skills.download(skill_id))
    try:
        response = httpx.get(download.download_url, follow_redirects=True, timeout=120)
    except httpx.HTTPError as error:
        raise GumloopError(f"Could not download skill {skill_id}: {type(error).__name__}") from None
    if response.status_code >= 400:
        raise GumloopError(f"Could not download skill {skill_id}: HTTP {response.status_code}")
    return LiveSkill(
        skill_id=skill_id,
        name=download.filename.removesuffix(".skill"),
        version_id=download.version_id,
        files=read_archive(response.content, skill_id=skill_id),
    )


def find_read_only_reason(call: Caller, skill_id: str) -> str | None:
    try:
        call(lambda client: client.skills.get_general_access(skill_id))
        return ORGANIZATION_SKILL
    except APIStatusError as error:
        if error.status_code == 403 and error.code != "api_key_action_required":
            return ORGANIZATION_SKILL
        if error.status_code != 404:
            raise
    try:
        access = call(lambda client: client.skills.get_access(skill_id)).access
    except APIStatusError as error:
        if error.status_code == 403 and error.code != "api_key_action_required":
            return SHARED_SKILL
        raise
    return SHARED_SKILL if access.grants_visibility == "limited" else None


def _load_rules(call: Caller, agent_id: str) -> dict[str, dict[str, Any]] | None:
    try:
        response = call(lambda client: client.agents.list_app_rules(agent_id))
    except APIStatusError as error:
        if error.status_code == 403 and error.code != "api_key_action_required":
            return None
        raise
    return index_by_id(describe_rule(rule) for rule in response.app_rules)


def load_live(call: Caller, agent_id: str) -> LiveAgent:
    agent = call(lambda client: client.agents.retrieve(agent_id)).agent
    if agent.version is None or agent.skill_ids is None:
        raise GumloopError(f"You cannot see how agent {agent_id} is set up, so it cannot be kept in a folder.")
    return LiveAgent(
        source=agent,
        fields=describe_agent(agent),
        skills={skill_id: load_skill(call, skill_id) for skill_id in agent.skill_ids},
        triggers=None if agent.triggers is None else index_by_id(map(describe_trigger, agent.triggers)),
        rules=_load_rules(call, agent_id),
    )
