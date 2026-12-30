from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
import respx

from gumloop.types import AgentChannelKind
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import call_client
from tests.sdk.helpers import request_json

AGENT_URL = f"{API_BASE}/agents/agent_1"
AGENT = {"agent": {"id": "agent_1", "name": "Bot"}}
CREDITS = {"source": "user"}
CHANNEL = {"type": "slack_bot", "id": "bot_1", "enabled": True}
TRIGGER = {"trigger": {"id": "trigger_1", "agent_id": "agent_1", "type": "webhook", "enabled": True}}
SESSION = {"session": {"id": "session_1", "agent_id": "agent_1"}}
PAGE: dict[str, Any] = {"data": [], "page_size": 20, "next_cursor": None, "has_more": False}
OPTIONS = {"voice": {}, "image_models": {}}
REFLECTION_STATS = {"pending": 1, "applied": 2, "problem_returned": 0, "rejected": 3}
HISTOGRAM = {"starts_at": "2026-12-01", "ends_at": "2026-12-30", "days": []}
STATS = {
    "window": {"days": 28, "start_date": "2026-12-02", "end_date": "2026-12-30", "timezone": "UTC"},
    "completed": 4,
    "completed_per_week": 1.0,
    "recurring_triggers": 2,
}


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "operation,method,path,answer,body",
    [
        (lambda c: c.agents.update("agent_1", folder_id=None), "PATCH", "", AGENT, {"folder_id": None}),
        (lambda c: c.agents.update("agent_1", name="Bot", description=None), "PATCH", "", AGENT, {"name": "Bot"}),
        (
            lambda c: c.agents.update_trigger("agent_1", "trigger_1", model_name=None),
            "PATCH",
            "/triggers/trigger_1",
            TRIGGER,
            {"model_name": None},
        ),
        (
            lambda c: c.agents.update_trigger("agent_1", "trigger_1", enabled=False),
            "PATCH",
            "/triggers/trigger_1",
            TRIGGER,
            {"enabled": False},
        ),
        (lambda c: c.agents.move("agent_1", None), "POST", "/move", AGENT, {"destination_team_id": None}),
        (
            lambda c: c.agents.move("agent_1", "team_1", skills="share"),
            "POST",
            "/move",
            AGENT,
            {"destination_team_id": "team_1", "skills": "share"},
        ),
        (
            lambda c: c.agents.set_credit_limit("agent_1", None),
            "PUT",
            "/credits/limit",
            CREDITS,
            {"monthly_credit_limit": None},
        ),
    ],
    ids=[
        "clear-folder",
        "omit-others",
        "clear-trigger-model",
        "omit-trigger-model",
        "move-personal",
        "move-with-skills",
        "null-limit",
    ],
)
@respx.mock
def test_null_clears_and_left_out_changes_nothing(
    operation: Callable[[Any], Any], method: str, path: str, answer: dict, body: dict, asynchronous: bool
) -> None:
    route = respx.request(method, f"{AGENT_URL}{path}").respond(200, json=answer)

    call_client(operation, asynchronous=asynchronous)

    assert request_json(route.calls[0].request) == body


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_confirmed_warnings_travel_in_the_header_only_when_given(asynchronous: bool) -> None:
    route = respx.post(f"{AGENT_URL}/versions/version_9/deploy").respond(200, json=AGENT)

    call_client(lambda c: c.agents.deploy_version("agent_1", "version_9"), asynchronous=asynchronous)
    call_client(
        lambda c: c.agents.deploy_version("agent_1", "version_9", version=8, confirmed_warnings=["first", "second"]),
        asynchronous=asynchronous,
    )

    plain, confirmed = (call.request for call in route.calls)
    assert "Gumloop-Confirmed-Warnings" not in plain.headers
    assert request_json(plain) == {}
    assert confirmed.headers["Gumloop-Confirmed-Warnings"] == "first,second"
    assert request_json(confirmed) == {"version": 8}


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_session_create_always_names_the_session_and_keeps_the_callers_id(asynchronous: bool) -> None:
    route = respx.post(f"{AGENT_URL}/sessions").respond(201, json=SESSION)

    for session_id in (None, None, "mine"):
        call_client(
            lambda c, session_id=session_id: c.sessions.create("agent_1", input="Hi", session_id=session_id),
            asynchronous=asynchronous,
        )

    first, second, chosen = (request_json(call.request)["session_id"] for call in route.calls)
    assert first and second and first != second
    assert chosen == "mine"


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_a_channel_is_set_and_removed_at_the_kind_the_list_answers(asynchronous: bool) -> None:
    single = respx.put(f"{AGENT_URL}/channels/email").respond(200, json=CHANNEL)
    listed = respx.put(f"{AGENT_URL}/channels/slack_bot/bot_1").respond(200, json=CHANNEL)
    removed_single = respx.delete(f"{AGENT_URL}/channels/hosting").respond(200, json=CHANNEL)
    removed_listed = respx.delete(f"{AGENT_URL}/channels/slack_bot/bot_1").respond(200, json=CHANNEL)
    respx.get(f"{AGENT_URL}/channels").respond(200, json={"data": [CHANNEL]})

    call_client(
        lambda c: c.agents.set_channel("agent_1", AgentChannelKind.EMAIL, alias="help"), asynchronous=asynchronous
    )
    call_client(
        lambda c: c.agents.set_channel("agent_1", AgentChannelKind.SLACK_BOT, "bot_1", is_default=True),
        asynchronous=asynchronous,
    )
    call_client(lambda c: c.agents.remove_channel("agent_1", AgentChannelKind.HOSTING), asynchronous=asynchronous)
    channel = call_client(lambda c: c.agents.list_channels("agent_1"), asynchronous=asynchronous).data[0]
    call_client(lambda c: c.agents.remove_channel("agent_1", channel.type, channel.id), asynchronous=asynchronous)

    assert request_json(single.calls[0].request) == {"alias": "help"}
    assert request_json(listed.calls[0].request) == {"is_default": True}
    assert removed_single.call_count == removed_listed.call_count == 1


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "operation,path,answer,query",
    [
        (
            lambda c: c.agents.get_setting_options(agent_id="agent_1"),
            "/agent-setting-options",
            OPTIONS,
            {"agent_id": "agent_1"},
        ),
        (lambda c: c.agents.get_reflection_stats("agent_1"), "/agents/agent_1/reflections/stats", REFLECTION_STATS, {}),
        (
            lambda c: c.sessions.get_histogram("agent_1", days=7, timezone="America/Lima"),
            "/agents/agent_1/sessions/histogram",
            HISTOGRAM,
            {"days": "7", "timezone": "America/Lima"},
        ),
        (lambda c: c.sessions.get_stats(team_id="team_1"), "/sessions/stats", STATS, {"team_id": "team_1"}),
        (
            lambda c: c.agents.list_slack_bots("agent_1", page_size=5),
            "/agents/agent_1/slack-bots",
            PAGE,
            {"page_size": "5"},
        ),
    ],
    ids=["setting-options", "reflection-stats", "histogram", "session-stats", "slack-bots"],
)
@respx.mock
def test_each_read_sends_the_route_and_its_query(
    operation: Callable[[Any], Any], path: str, answer: dict, query: dict, asynchronous: bool
) -> None:
    route = respx.get(f"{API_BASE}{path}").respond(200, json=answer)

    call_client(operation, asynchronous=asynchronous)

    request = route.calls[0].request
    assert dict(request.url.params) == query
    assert not request.content
