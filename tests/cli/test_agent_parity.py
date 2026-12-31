from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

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
MOVE = ["agents", "move", "agent_1", "--personal"]
WARNING_CODES = ["agent_move_subagent_access", "agent_move_deletes_triggers"]


def _refuse(action: str, issues: list[dict[str, Any]]) -> dict[str, Any]:
    codes = [issue["code"] for issue in issues]
    review = {"action": action, "issues": issues, "required_acknowledgements": codes}
    message = "Review this action before continuing."
    return {"error": {"code": "confirmation_required", "message": message, "details": {"review": review}}}


MOVE_WARNING = _refuse(
    "move",
    [
        {
            "code": "agent_move_subagent_access",
            "item_id": "agent_1",
            "details": {"agent_name": "Bot", "parent_names": ["Nova"], "hidden_parent_count": 2},
        },
        {
            "code": "agent_move_deletes_triggers",
            "item_id": "agent_1",
            "details": {"trigger_count": 3, "trigger_names": ["Daily digest", "New lead"]},
        },
    ],
)
ARCHIVE_WARNING = _refuse(
    "archive",
    [
        {
            "code": "agent_archive_impact",
            "item_id": "agent_1",
            "details": {
                "agent_name": "Bot",
                "enabled_trigger_count": 1,
                "integration_count": 0,
                "parent_agent_count": 0,
                "has_shared_access": False,
            },
        }
    ],
)
MOVED = {"agent": {"id": "agent_1", "name": "Bot"}, "deleted_trigger_count": 3}


def _text(output: str) -> str:
    return " ".join(output.split())


def test_server_warnings_are_shown_then_confirmed_with_their_codes(
    cli_runner: CliRunner, respx_mock: respx.MockRouter
) -> None:
    save_credentials(Credentials(api_key="key"))
    route = respx_mock.post(f"{AGENT_URL}/move").mock(
        side_effect=[httpx.Response(409, json=MOVE_WARNING), httpx.Response(200, json=MOVED)]
    )

    result = cli_runner.invoke(app, [*MOVE, "--yes", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["deleted_trigger_count"] == 3
    assert "These agents can call Bot today and can lose that: Nova, 2 more you cannot see." in _text(result.stderr)
    assert "Moving the agent deletes 3 trigger(s): Daily digest, New lead, 1 more you cannot see." in _text(
        result.stderr
    )
    assert [call.request.headers.get("Gumloop-Confirmed-Warnings") for call in route.calls] == [
        None,
        ",".join(WARNING_CODES),
    ]


def test_answering_no_to_a_server_warning_changes_nothing(
    cli_runner: CliRunner, respx_mock: respx.MockRouter, answer_in_terminal: Callable[[bool | None], list]
) -> None:
    save_credentials(Credentials(api_key="key"))
    route = respx_mock.post(f"{AGENT_URL}/archive").respond(409, json=ARCHIVE_WARNING)
    asked = answer_in_terminal(False)

    result = cli_runner.invoke(app, ["agents", "archive", "agent_1"])

    assert result.exit_code == 1
    assert asked == [("Archive agent agent_1?", False)]
    assert "nothing changed" in result.output
    assert route.call_count == 1


@pytest.mark.parametrize(
    "command",
    [
        MOVE,
        ["agents", "set-access", "agent_1", "--share", "ada@example.com:editor"],
        ["agents", "reflections", "approve", "agent_1", "reflection_1"],
        ["agents", "channels", "set", "agent_1", "hosting"],
        ["agents", "triggers", "invite", "agent_1", "trigger_1", "ada@example.com"],
        ["agents", "delete-app-rule", "agent_1", "rule_1"],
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
