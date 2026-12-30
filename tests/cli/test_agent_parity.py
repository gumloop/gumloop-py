from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest
import respx
from typer.testing import CliRunner

from gumloop.cli.credentials import Credentials
from gumloop.cli.credentials import save_credentials
from gumloop.cli.main import app
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import OAUTH_BASE

AGENT_URL = f"{API_BASE}/agents/agent_1"
DEPLOY = ["agents", "deploy", "agent_1", "version_9"]
WARNING_CODES = ["agent_version_changes_shared_skill", "agent_version_leaves_skill_unrestored"]
SHARED_SKILL_WARNING = {
    "error": {
        "code": "confirmation_required",
        "message": "Review this action before continuing.",
        "details": {
            "review": {
                "action": "deploy",
                "issues": [
                    {
                        "code": "agent_version_changes_shared_skill",
                        "item_id": "skill_crm",
                        "details": {"skill_name": "CRM", "agent_names": ["Nova"], "hidden_agent_count": 2},
                    },
                    {
                        "code": "agent_version_restores_skill",
                        "item_id": "skill_notes",
                        "details": {"skill_name": "Notes", "agent_names": [], "hidden_agent_count": 0},
                    },
                    {
                        "code": "agent_version_leaves_skill_unrestored",
                        "item_id": "skill_policy",
                        "details": {"skill_id": "skill_policy", "name": "Policy", "reason": "synced_from_github"},
                    },
                ],
                "required_acknowledgements": WARNING_CODES,
            }
        },
    }
}
DEPLOYED = {
    "agent": {"id": "agent_1", "name": "Bot", "version": 9},
    "restored_skill_ids": ["skill_crm", "skill_notes"],
    "unrestored_skills": [{"skill_id": "skill_policy", "name": "Policy", "reason": "synced_from_github"}],
}


def _text(output: str) -> str:
    return " ".join(output.split())


@pytest.fixture
def deploy_route(respx_mock: respx.MockRouter) -> respx.Route:
    save_credentials(Credentials(api_key="key"))

    def answer(request: httpx.Request) -> httpx.Response:
        if "Gumloop-Confirmed-Warnings" not in request.headers:
            return httpx.Response(409, json=SHARED_SKILL_WARNING)
        return httpx.Response(200, json=DEPLOYED)

    return respx_mock.post(f"{AGENT_URL}/versions/version_9/deploy").mock(side_effect=answer)


def test_server_warning_is_shown_then_confirmed_with_its_code(cli_runner: CliRunner, deploy_route: respx.Route) -> None:
    result = cli_runner.invoke(app, [*DEPLOY, "--yes", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["agent"]["version"] == 9
    assert "Skill CRM is also used by these agents" in _text(result.stderr)
    assert "Nova, 2 more you cannot see" in _text(result.stderr)
    assert "Skill Notes goes back to the text it had then." in _text(result.stderr)
    assert "Skill Policy stays as it is now, because it is synced from GitHub." in _text(result.stderr)
    assert [call.request.headers.get("Gumloop-Confirmed-Warnings") for call in deploy_route.calls] == [
        None,
        ",".join(WARNING_CODES),
    ]


def test_going_back_says_which_skills_came_back_and_which_were_left(
    cli_runner: CliRunner, deploy_route: respx.Route
) -> None:
    result = cli_runner.invoke(app, [*DEPLOY, "--yes"])

    assert result.exit_code == 0, result.output
    assert "Skills whose earlier text came back: skill_crm, skill_notes" in _text(result.output)
    assert "Skill Policy was left as it is, because it is synced from GitHub." in _text(result.output)


def test_answering_no_to_a_server_warning_changes_nothing(
    cli_runner: CliRunner, respx_mock: respx.MockRouter, answer_in_terminal: Callable[[bool | None], list]
) -> None:
    save_credentials(Credentials(api_key="key"))
    route = respx_mock.post(f"{AGENT_URL}/archive").respond(409, json=SHARED_SKILL_WARNING)
    asked = answer_in_terminal(False)

    result = cli_runner.invoke(app, ["agents", "archive", "agent_1"])

    assert result.exit_code == 1
    assert asked == [("Archive agent agent_1?", False)]
    assert "nothing changed" in result.output
    assert route.call_count == 1


@pytest.mark.parametrize(
    "command",
    [
        DEPLOY,
        ["agents", "move", "agent_1", "--personal"],
        ["agents", "set-access", "agent_1", "--share", "ada@example.com:editor"],
        ["agents", "reflections", "approve", "agent_1", "reflection_1"],
        ["agents", "channels", "set", "agent_1", "hosting"],
        ["agents", "triggers", "invite", "agent_1", "trigger_1", "ada@example.com"],
        ["agents", "delete-app-rule", "agent_1", "rule_1"],
        ["skills", "deploy", "skill_1", "version_9"],
        ["requests", "decide", "request_1", "accept"],
        ["organizations", "session-privacy", "set", "org_1", "own_session"],
        ["organizations", "agent-registry", "revoke-directory-key", "org_1"],
    ],
)
def test_changes_that_widen_reach_are_refused_without_a_yes(
    cli_runner: CliRunner, respx_mock: respx.MockRouter, command: list[str]
) -> None:
    save_credentials(Credentials(api_key="key"))

    result = cli_runner.invoke(app, [*command, "--json"])

    assert result.exit_code == 1
    assert "Pass --yes to confirm." in json.loads(result.stderr)["error"]["message"]
    assert not respx_mock.calls


@respx.mock
def test_resending_a_create_after_a_refreshed_sign_in_keeps_the_same_session_id(cli_runner: CliRunner) -> None:
    respx.post(f"{OAUTH_BASE}/oauth/token").respond(200, json={"access_token": "fresh"})
    route = respx.post(f"{AGENT_URL}/sessions").mock(
        side_effect=[
            httpx.Response(401, json={"error": {"message": "expired"}}),
            httpx.Response(201, json={"session": {"id": "session_1", "agent_id": "agent_1"}}),
        ]
    )
    save_credentials(Credentials(access_token="stale", refresh_token="refresh"))

    result = cli_runner.invoke(app, ["sessions", "create", "agent_1", "--input", "Hi", "--json"])

    assert result.exit_code == 0, result.output
    first, second = (json.loads(call.request.content)["session_id"] for call in route.calls)
    assert first == second


@pytest.mark.parametrize("stream", [False, True])
@respx.mock
def test_lost_reply_names_the_session_that_may_have_started(cli_runner: CliRunner, stream: bool) -> None:
    route = respx.post(url__regex=r".*/agents/agent_1/sessions").mock(side_effect=httpx.ReadTimeout("timed out"))
    save_credentials(Credentials(api_key="key"))

    result = cli_runner.invoke(
        app, ["sessions", "create", "agent_1", "--input", "Hi", "--json", *(["--stream"] if stream else [])]
    )

    assert result.exit_code == 1
    assert route.call_count == 1
    session_id = json.loads(route.calls[0].request.content)["session_id"]
    assert f"--session-id {session_id}" in json.loads(result.stderr)["error"]["message"]


@respx.mock
def test_session_get_splits_the_credits_and_names_no_hidden_subagent(cli_runner: CliRunner) -> None:
    hidden = {"session_id": None, "agent_id": None, "name": None, "credits": 4, "by_kind": {"chat": 4}, "tools": []}
    helper = {**hidden, "session_id": "session_2", "name": "Research helper", "credits": 20}
    breakdown = {
        "session_id": "session_1",
        "credits": 142,
        "by_kind": {"compute": 9, "chat": 61, "tool": 48.5},
        "tools": [{"name": "salesforce", "server_id": "salesforce", "credits": 40}, {"name": "web", "credits": 8}],
        "subagents": [helper, hidden],
        "waived_credits": 5,
    }
    session = {"id": "session_1", "agent_id": "agent_1", "usage": {"credit_cost": 142, "breakdown": breakdown}}
    respx.get(f"{API_BASE}/sessions/session_1").respond(200, json={"session": session})
    save_credentials(Credentials(api_key="key"))

    result = cli_runner.invoke(app, ["sessions", "get", "session_1"])

    assert result.exit_code == 0, result.output
    assert result.output.split("\n\n")[-1].splitlines() == [
        "Credits: 142",
        "  Chat and reasoning     61",
        "  Tool calls           48.5   (salesforce 40, web 8, other 0.5)",
        "  Compute                 9",
        "  Subagents              24",
        "    Research helper      20",
        "    Hidden from you       4",
        "  Waived                  5   (not charged)",
    ]


@respx.mock
def test_performance_says_a_part_is_hidden_and_never_that_there_is_none(cli_runner: CliRunner) -> None:
    totals = {"tasks": 2, "people": 1, "credits": 10, "credits_per_task": 5}
    respx.get(f"{AGENT_URL}/performance").respond(
        200, json={"totals": totals, "previous_totals": totals, "by": {"skills": []}, "hidden": ["triggers"]}
    )
    save_credentials(Credentials(api_key="key"))

    result = cli_runner.invoke(app, ["agents", "performance", "agent_1", "--by", "triggers,skills"])

    assert result.exit_code == 0, result.output
    assert "Triggers: hidden" in result.output
    assert "Triggers: none" not in result.output
    assert "Skills: none in this period" in result.output
