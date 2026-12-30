from __future__ import annotations

import json

import respx
from typer.testing import CliRunner

from gumloop.cli.credentials import Credentials
from gumloop.cli.credentials import save_credentials
from gumloop.cli.main import app
from tests.sdk.helpers import API_BASE

ORG = f"{API_BASE}/organizations/org_1"


@respx.mock
def test_insights_sends_the_views_filters_and_prints_what_the_server_answers(cli_runner: CliRunner) -> None:
    answer = {"view": "agent-compare", "data": {"agents": [{"agent_id": "agent_1", "credits": 12}]}}
    route = respx.get(f"{ORG}/insights/agent-compare").respond(200, json=answer)
    save_credentials(Credentials(api_key="key"))
    filters = {"start_date": "2026-12-01", "end_date": "2026-12-30", "agent_ids": ["agent_1", "agent_2"]}

    result = cli_runner.invoke(
        app, ["organizations", "insights", "org_1", "agent-compare", "--args-json", json.dumps(filters), "--json"]
    )

    assert result.exit_code == 0, result.output
    assert dict(route.calls[0].request.url.params) == {**filters, "agent_ids": "agent_1,agent_2"}
    assert json.loads(result.stdout)["data"] == answer["data"]


@respx.mock
def test_a_change_with_no_answer_body_says_it_is_done(cli_runner: CliRunner) -> None:
    route = respx.delete(f"{ORG}/agent-resources/skill/skill_1").respond(204)
    save_credentials(Credentials(api_key="key"))

    result = cli_runner.invoke(
        app, ["organizations", "agent-resources", "remove", "org_1", "skill", "skill_1", "--yes"]
    )
    scripted = cli_runner.invoke(
        app, ["organizations", "agent-resources", "remove", "org_1", "skill", "skill_1", "--yes", "--json"]
    )

    assert (result.exit_code, scripted.exit_code, route.call_count) == (0, 0, 2)
    assert "Removed skill skill_1." in result.output
    assert json.loads(scripted.stdout) == {"deleted": True, "resource_type": "skill", "resource_id": "skill_1"}
