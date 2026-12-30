from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from typing import Any

import pytest
import respx

from gumloop import APIStatusError
from gumloop import AsyncGumloop
from gumloop import Gumloop
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import request_json

SOURCES_URL = f"{API_BASE}/skill-sources"
SOURCE = {"id": "source_1", "repository": "acme/skills", "branch": "main", "root_path": "", "skill_count": 2}
DETAIL = {"skill_source": {**SOURCE, "organization_id": "org_1", "access": "restricted", "health": "healthy"}}
TEAMS = {"source_id": "source_1", "teams": [{"id": "team_1", "name": "Sales", "role": "viewer"}]}
REPOSITORY = {
    "id": "repo_1",
    "provider_repository_id": 42,
    "repository": "acme/skills",
    "name": "skills",
    "owner": "acme",
    "state": "connected",
    "default_branch": "main",
}
IMPORT = {"import_run": {"id": "import_1", "source_id": "source_1", "trigger": "manual", "status": "queued"}}
CREATED = {
    "dry_run": True,
    "source_id": None,
    "repository_id": "repo_1",
    "repository": "acme/skills",
    "branch": "main",
    "root_path": "",
    "commit_sha": "a" * 40,
    "preview": {"can_connect": True, "skill_count": 0},
}
USAGE = {
    "source_id": "source_1",
    "timezone": "UTC",
    "range_days": 30,
    "period_start_at": "2026-12-01",
    "period_end_at": "2026-12-30",
    "total_runs": 3,
    "previous_total_runs": 1,
}
EDIT = {
    "skill_id": "skill_1",
    "source_id": "source_1",
    "branch": "main",
    "root_path": "",
    "path": "triage",
    "commit_sha": "a" * 40,
    "content_hash": "h1",
    "version_id": "version_1",
    "version_content_hash": "h1",
    "direct_save": {"status": "available", "reason": None},
}
PAGE: dict[str, Any] = {"data": [], "page_size": 20, "next_cursor": None, "has_more": False}
ACCESS = {"access": "restricted", "teams": [{"team_id": "team_1"}]}


def _call(operation: Callable[[Any], Any], *, asynchronous: bool) -> Any:
    if not asynchronous:
        return operation(Gumloop(access_token="token"))

    async def run() -> Any:
        async with AsyncGumloop(access_token="token") as client:
            result = operation(client)
            return await result if inspect.isawaitable(result) else result

    return asyncio.run(run())


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "operation,method,url,answer,query,body",
    [
        (lambda c: c.skills.sources.list(team_id="team_1"), "GET", SOURCES_URL, {}, {"team_id": "team_1"}, None),
        (
            lambda c: c.skills.sources.create(
                repository_id="repo_1", branch="main", access=ACCESS, dry_run=True, team_id="team_1"
            ),
            "POST",
            SOURCES_URL,
            CREATED,
            {"team_id": "team_1"},
            {"repository_id": "repo_1", "branch": "main", "access": ACCESS, "dry_run": True},
        ),
        (
            lambda c: c.skills.sources.retrieve("source_1", include_write_access=True),
            "GET",
            f"{SOURCES_URL}/source_1",
            DETAIL,
            {"include_write_access": "true"},
            None,
        ),
        (
            lambda c: c.skills.sources.delete("source_1", skills="keep"),
            "DELETE",
            f"{SOURCES_URL}/source_1",
            {"source_id": "source_1", "skills": "keep", "affected_skill_count": 2},
            {"skills": "keep"},
            None,
        ),
        (
            lambda c: c.skills.sources.list_skills("source_1", search="mail", page_size=5),
            "GET",
            f"{SOURCES_URL}/source_1/skills",
            PAGE,
            {"search": "mail", "page_size": "5"},
            None,
        ),
        (lambda c: c.skills.sources.get_usage("source_1"), "GET", f"{SOURCES_URL}/source_1/usage", USAGE, {}, None),
        (
            lambda c: c.skills.sources.list_repositories(owner="acme", cursor="next"),
            "GET",
            f"{SOURCES_URL}/repositories",
            {**PAGE, "github_discovery": "available"},
            {"owner": "acme", "cursor": "next"},
            None,
        ),
        (
            lambda c: c.skills.sources.connect_repository(42, "acme/skills"),
            "POST",
            f"{SOURCES_URL}/repositories",
            {"repository": REPOSITORY},
            {},
            {"provider_repository_id": 42, "repository": "acme/skills"},
        ),
        (
            lambda c: c.skills.sources.list_branches("repo_1", search="ma"),
            "GET",
            f"{SOURCES_URL}/repositories/repo_1/branches",
            {**PAGE, "default_branch": "main"},
            {"search": "ma"},
            None,
        ),
        (
            lambda c: c.skills.sources.list_imports("source_1", page_size=5),
            "GET",
            f"{SOURCES_URL}/source_1/imports",
            PAGE,
            {"page_size": "5"},
            None,
        ),
        (
            lambda c: c.skills.sources.get_import("source_1", "import_1"),
            "GET",
            f"{SOURCES_URL}/source_1/imports/import_1",
            IMPORT,
            {},
            None,
        ),
        (
            lambda c: c.skills.sources.start_import("source_1"),
            "POST",
            f"{SOURCES_URL}/source_1/imports",
            IMPORT,
            {},
            {},
        ),
        (
            lambda c: c.skills.sources.update_general_access("source_1", "organization", role="use_only"),
            "PUT",
            f"{SOURCES_URL}/source_1/general-access",
            DETAIL,
            {},
            {"access": "organization", "role": "use_only"},
        ),
        (lambda c: c.skills.sources.list_teams("source_1"), "GET", f"{SOURCES_URL}/source_1/teams", TEAMS, {}, None),
        (
            lambda c: c.skills.sources.set_team("source_1", "team_1", "viewer"),
            "PUT",
            f"{SOURCES_URL}/source_1/teams/team_1",
            TEAMS,
            {},
            {"role": "viewer"},
        ),
        (
            lambda c: c.skills.sources.remove_team("source_1", "team_1"),
            "DELETE",
            f"{SOURCES_URL}/source_1/teams/team_1",
            TEAMS,
            {},
            None,
        ),
        (
            lambda c: c.skills.sources.list_share_targets("source_1"),
            "GET",
            f"{SOURCES_URL}/source_1/share-targets",
            {"source_id": "source_1", "teams": []},
            {},
            None,
        ),
        (
            lambda c: c.skills.get_repository_edit("skill_1"),
            "GET",
            f"{API_BASE}/skills/skill_1/repository-edit",
            EDIT,
            {},
            None,
        ),
    ],
    ids=[
        "list",
        "create",
        "retrieve",
        "delete",
        "list-skills",
        "usage",
        "list-repositories",
        "connect-repository",
        "list-branches",
        "list-imports",
        "get-import",
        "start-import",
        "general-access",
        "list-teams",
        "set-team",
        "remove-team",
        "share-targets",
        "repository-edit",
    ],
)
@respx.mock
def test_each_skill_source_method_sends_the_route_its_query_and_body(
    operation: Callable[[Any], Any],
    method: str,
    url: str,
    answer: dict,
    query: dict,
    body: dict | None,
    asynchronous: bool,
) -> None:
    route = respx.request(method, url).respond(200, json=answer)

    _call(operation, asynchronous=asynchronous)

    request = route.calls[0].request
    assert dict(request.url.params) == query
    assert (request_json(request) if request.content else None) == body


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_a_repository_file_is_read_as_bytes_at_its_commit(asynchronous: bool) -> None:
    route = respx.get(f"{API_BASE}/skills/skill_1/repository-edit/files/docs/a%20b.md").respond(200, content=b"text")

    content = _call(
        lambda c: c.skills.get_repository_edit_file("skill_1", "docs/a b.md", commit_sha="a" * 40),
        asynchronous=asynchronous,
    )

    assert content == b"text"
    assert dict(route.calls[0].request.url.params) == {"commit_sha": "a" * 40}


@respx.mock
def test_a_refused_skill_source_call_keeps_the_servers_code_and_status() -> None:
    stale = {"error": {"code": "managed_skill_source_preview_stale", "message": "Run the preview again."}}
    respx.post(SOURCES_URL).respond(409, json=stale)

    with pytest.raises(APIStatusError) as refused:
        Gumloop(access_token="token").skills.sources.create(
            repository_id="repo_1", branch="main", access=ACCESS, commit_sha="a" * 40
        )

    assert (refused.value.status_code, refused.value.code) == (409, "managed_skill_source_preview_stale")
    assert str(refused.value) == "Run the preview again."
