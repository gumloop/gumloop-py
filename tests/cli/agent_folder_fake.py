from __future__ import annotations

import io
import json
import re
import zipfile
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from dataclasses import field
from typing import Any
from urllib.parse import urlsplit

import httpx

SECRET = "secret_account_9f3"
FILES_BASE = "https://files.test"
OWNED, SYNCED = "skill_owned", "skill_synced"
OTHER_AGENT = "Support bot"
SHARED_SKILL_WARNING = "agent_version_changes_shared_skill"
VERSIONED_FIELDS = ("name", "description", "model_name", "system_prompt", "metadata", "tools", "skill_ids")
CREATED_AT = "2026-12-29T00:00:00Z"
OK = 200


def zip_files(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, content in files.items():
            archive.writestr(path, content)
    return buffer.getvalue()


def _unzip(content: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _error(status: int, code: str, message: str = "Refused.", **details: Any) -> tuple[int, Any]:
    return status, {"error": {"code": code, "message": message, "details": details}}


def _skill(name: str, body: str, **files: bytes) -> dict[str, bytes]:
    return {"SKILL.md": f"---\nname: {name}\ndescription: d\n---\n{body}\n".encode(), **files}


def _make_agent() -> dict[str, Any]:
    return {
        "id": "agent_1",
        "name": "Ekko",
        "description": "Helps",
        "model_name": "auto",
        "is_active": True,
        "system_prompt": "Use the built-in reminder.",
        "metadata": {"web": {"enabled": True}},
        "tools": [
            {
                "type": "gumcp_server",
                "server_id": "gmail",
                "secret_id": SECRET,
                "credentials_to_use": {"gmail": {"secret_id": SECRET, "is_default": False}},
            }
        ],
        "resources": [],
        "knowledge_sources": [],
        "skill_ids": [OWNED, SYNCED],
        "triggers": [
            {
                "id": "trigger_daily",
                "agent_id": "agent_1",
                "type": "schedule",
                "name": "daily",
                "prompt": "Go",
                "cron_expression": "0 9 * * *",
                "enabled": True,
                "webhook_url": f"https://hooks.test/{SECRET}",
            }
        ],
    }


def _make_rule() -> dict[str, Any]:
    return {
        "id": "rule_1",
        "name": "No deletes",
        "status": "active",
        "server_id": "gmail",
        "config": {},
        "priority": 1,
    }


@dataclass
class Version:
    id: str
    number: int
    content: dict[str, Any]
    base_id: str | None = None
    skill_version_ids: dict[str, str] = field(default_factory=dict)


@dataclass
class FakeGumloop:
    files_base: str = FILES_BASE
    lose_session_reply: bool = False
    calls: list[tuple[str, str]] = field(default_factory=list)
    sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    agent: dict[str, Any] = field(default_factory=_make_agent)
    rules: list[dict[str, Any]] = field(default_factory=lambda: [_make_rule()])
    versions: list[Version] = field(default_factory=list)
    skill_versions: dict[str, list[Version]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._record_agent()
        self.edit_skill(OWNED, _skill("triage", "Sort mail.", **{"scripts/run.py": b"print(1)\n"}))
        self.edit_skill(SYNCED, _skill("policy", "Company rules."))

    @property
    def live(self) -> Version:
        return next(version for version in reversed(self.versions) if version.base_id is None)

    def live_skill(self, skill_id: str) -> Version:
        return next(version for version in reversed(self.skill_versions[skill_id]) if version.base_id is None)

    def edit_live(self, **fields: Any) -> None:
        self.agent.update(deepcopy(fields))
        self._record_agent()

    def edit_skill(self, skill_id: str, files: dict[str, bytes]) -> None:
        versions = self.skill_versions.setdefault(skill_id, [])
        if not versions or self.live_skill(skill_id).content != files:
            versions.append(Version(f"{skill_id}_v{len(versions) + 1}", len(versions) + 1, files))

    def _record_agent(self) -> None:
        content = deepcopy({name: self.agent[name] for name in VERSIONED_FIELDS})
        if not self.versions or self.live.content != content:
            number = len(self.versions) + 1
            self.versions.append(Version(f"version_{number}", number, content))

    def count(self, method: str, pattern: str) -> int:
        return sum(called == method and re.search(pattern, path) is not None for called, path in self.calls)

    def handle(self, request: httpx.Request) -> httpx.Response:
        answer = self.answer(request.method, str(request.url), request.content, request.headers)
        if isinstance(answer, Exception):
            raise answer
        status, body = answer
        return httpx.Response(status, content=body) if isinstance(body, bytes) else httpx.Response(status, json=body)

    def answer(self, method: str, url: str, content: bytes, headers: Mapping[str, str]) -> tuple[int, Any] | Exception:
        path = urlsplit(url).path.removeprefix("/api/v1")
        self.calls.append((method, path))
        if match := re.fullmatch("/agents/agent_1/versions/([^/]+)/deploy", path):
            return self._deploy(json.loads(content), match[1], headers.get("Gumloop-Confirmed-Warnings") or "")
        for expected, pattern, handler in self._routes():
            if expected == method and (match := re.fullmatch(pattern, path)):
                body = json.loads(content) if content[:1] == b"{" else content
                return handler(body, *match.groups())
        return _error(404, "not_found", f"No route {method} {path}")

    def _routes(self) -> list[tuple[str, str, Any]]:
        return [
            ("GET", "/files/(.+)", lambda _, skill_id: (OK, zip_files(self.live_skill(skill_id).content))),
            ("GET", "/agents/agent_1", lambda _: (OK, {"agent": self._describe_agent()})),
            ("GET", "/agents/agent_1/app-rules", lambda _: (OK, {"agent_id": "agent_1", "app_rules": self.rules})),
            ("PATCH", "/agents/agent_1/triggers/(.+)", self._edit_trigger),
            ("POST", "/agents/agent_1/versions", self._save_draft),
            ("GET", "/agents/agent_1/versions/([^/]+)", self._read_version),
            ("GET", "/skills/(.+)/download", self._download),
            ("GET", "/skills/(.+)/general-access", self._read_general_access),
            ("GET", "/skills/(.+)/access", self._read_access),
            ("POST", "/skills/([^/]+)/versions", self._save_skill_draft),
            ("POST", "/skills/([^/]+)/versions/([^/]+)/deploy", self._deploy_skill),
            ("POST", "/agents/agent_1/sessions", self._start_session),
            ("GET", "/sessions/([^/]+)", self._read_session),
            ("POST", "/decisions", self._judge),
        ]

    def _describe_agent(self) -> dict[str, Any]:
        return {**self.agent, "version": self.live.number}

    def _describe_version(self, version: Version) -> dict[str, Any]:
        composition = {
            **version.content,
            "complete": True,
            "skill_version_ids": version.skill_version_ids,
            "resources": [],
        }
        return {
            "id": version.id,
            "agent_id": "agent_1",
            "major_version": version.number,
            "name": version.content["name"],
            "is_deployed": version is self.live,
            "base_version_id": version.base_id,
            "created_at": CREATED_AT,
            "composition": composition,
        }

    def _find_version(self, version_id: str) -> Version | None:
        return next((version for version in self.versions if version.id == version_id), None)

    def _find_skill_version(self, skill_id: str, version_id: str) -> Version:
        return next(version for version in self.skill_versions[skill_id] if version.id == version_id)

    def _edit_trigger(self, body: dict[str, Any], trigger_id: str) -> tuple[int, Any]:
        trigger = next(trigger for trigger in self.agent["triggers"] if trigger["id"] == trigger_id)
        trigger.update(body)
        return OK, {"trigger": trigger}

    def _read_version(self, _: Any, version_id: str) -> tuple[int, Any]:
        version = self._find_version(version_id)
        if version is None:
            return _error(404, "version_not_found", "Version not found.")
        return OK, {"version": self._describe_version(version), "changes": None}

    def _save_draft(self, body: dict[str, Any]) -> tuple[int, Any]:
        if body.get("version") not in (None, self.live.number):
            return _error(409, "agent_version_conflict")
        content = deepcopy(self.live.content)
        settings = {**content["metadata"], **(body.get("metadata") or {})}
        content.update({name: item for name, item in body.items() if name in content})
        number = len(self.versions) + 1
        draft = Version(
            id=f"version_{number}",
            number=number,
            content={**content, "metadata": settings},
            base_id=self.live.id,
            skill_version_ids={
                skill["skill_id"]: skill["version_id"] for skill in body.get("skills") or [] if "version_id" in skill
            },
        )
        self.versions.append(draft)
        return OK, {"version": self._describe_version(draft), "changes": None}

    def _deploy(self, body: dict[str, Any], version_id: str, confirmed: str) -> tuple[int, Any]:
        if body.get("version") not in (None, self.live.number):
            return _error(409, "agent_version_conflict")
        version = self._find_version(version_id)
        if version is None:
            return _error(404, "version_not_found", "Version not found.")
        if version.base_id not in (None, self.live.id) and version.content != self.live.content:
            return _error(409, "version_outdated")
        changed = [
            skill_id
            for skill_id, skill_version_id in version.skill_version_ids.items()
            if self._find_skill_version(skill_id, skill_version_id).content != self.live_skill(skill_id).content
        ]
        if changed and SHARED_SKILL_WARNING not in confirmed:
            issues = [
                {
                    "code": SHARED_SKILL_WARNING,
                    "item_id": skill_id,
                    "details": {"skill_name": skill_id, "agent_names": [OTHER_AGENT], "hidden_agent_count": 0},
                }
                for skill_id in changed
            ]
            review = {"action": "deploy", "issues": issues, "required_acknowledgements": [SHARED_SKILL_WARNING]}
            return _error(409, "confirmation_required", review=review)
        for skill_id, skill_version_id in version.skill_version_ids.items():
            status, answer = self._deploy_skill(None, skill_id, skill_version_id)
            if status != OK:
                return status, answer
        self.edit_live(**version.content)
        return OK, {"agent": self._describe_agent(), "disconnected_tools": []}

    def _deploy_skill(self, _: Any, skill_id: str, version_id: str) -> tuple[int, Any]:
        version, live = self._find_skill_version(skill_id, version_id), self.live_skill(skill_id)
        if version.base_id not in (None, live.id) and version.content != live.content:
            return _error(409, "version_outdated")
        self.edit_skill(skill_id, version.content)
        return OK, {"skill": {"id": skill_id, "name": skill_id, "description": "d", "team_id": "user_1"}}

    def _download(self, _: Any, skill_id: str) -> tuple[int, Any]:
        live = self.live_skill(skill_id)
        name = re.search(rb"name: (\S+)", live.content["SKILL.md"])
        return OK, {
            "id": skill_id,
            "download_url": f"{self.files_base}/files/{skill_id}",
            "filename": f"{name[1].decode() if name else skill_id}.skill",
            "media_type": "application/zip",
            "version_id": live.id,
        }

    def _read_general_access(self, _: Any, skill_id: str) -> tuple[int, Any]:
        return _error(403, "permission_denied") if skill_id == SYNCED else _error(404, "not_found")

    def _read_access(self, _: Any, skill_id: str) -> tuple[int, Any]:
        return OK, {"access": {"grants_visibility": "full", "link": "none", "password_protected": False}}

    def _save_skill_draft(self, body: bytes, skill_id: str) -> tuple[int, Any]:
        files = _unzip(body[body.index(b"PK\x03\x04") : body.rindex(b"\r\n--")])
        versions, live = self.skill_versions[skill_id], self.live_skill(skill_id)
        number = len(versions) + 1
        draft = Version(f"{skill_id}_v{number}", number, files, base_id=live.id)
        versions.append(draft)
        return OK, {
            "version": {
                "id": draft.id,
                "skill_id": skill_id,
                "major_version": number,
                "is_deployed": False,
                "base_version_id": live.id,
                "created_at": CREATED_AT,
            }
        }

    def _start_session(self, body: dict[str, Any]) -> tuple[int, Any] | Exception:
        session_id = body["session_id"]
        if session_id in self.sessions:
            return _error(409, "session_already_exists")
        version = self._find_version(body.get("agent_version_id") or self.live.id) or self.live
        self.sessions[session_id] = {
            "id": session_id,
            "agent_id": "agent_1",
            "state": "completed",
            "agent_version_id": body.get("agent_version_id"),
            "usage": {"credit_cost": 120},
            "messages": [
                {"id": "m1", "role": "user", "content": body["input"]},
                {"id": "m2", "role": "assistant", "content": version.content["system_prompt"]},
            ],
        }
        if self.lose_session_reply:
            self.lose_session_reply = False
            return httpx.ReadTimeout("no reply")
        return OK, {"session": self.sessions[session_id]}

    def _read_session(self, _: Any, session_id: str) -> tuple[int, Any]:
        if session_id not in self.sessions:
            return _error(404, "not_found")
        return OK, {"session": self.sessions[session_id]}

    def _judge(self, body: dict[str, Any]) -> tuple[int, Any]:
        score = 0.9 if "built-in reminder" in body["state"]["messages"][-1]["content"] else 0.1
        return OK, {
            "answers": {"passed": {"type": "noul", "noul": score}},
            "model": body["model"],
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
