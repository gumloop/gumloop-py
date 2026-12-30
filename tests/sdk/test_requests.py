from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
import respx

from gumloop import Gumloop
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import call_client
from tests.sdk.helpers import request_json

REQUEST = {"id": "request_1", "type": "session_access", "status": "pending"}
PAGE: dict[str, Any] = {"data": [], "page_size": 20, "next_cursor": None, "has_more": False}
DECISION = {"request_id": "request_1", "status": "accepted", "outcome": "accept"}
CREATED = {"request_id": "request_1", "type": "session_access"}
OPTIONS = {"voice": {}, "image_models": {}}
REFLECTION_STATS = {"pending": 1, "applied": 2, "problem_returned": 0, "rejected": 3}
HISTOGRAM = {"starts_at": "2026-12-01", "ends_at": "2026-12-30", "days": []}
STATS = {
    "window": {"days": 28, "start_date": "2026-12-02", "end_date": "2026-12-30", "timezone": "UTC"},
    "completed": 4,
    "completed_per_week": 1.0,
    "recurring_triggers": 2,
}
DESTINATIONS = {"item_type": "agent", "item_id": "agent_1", "settings": {}}
UUID = "5f3d3c0e-9d59-4c5e-8a43-2f3b7a1f0c11"


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "operation,method,path,answer,query,body",
    [
        (
            lambda c: c.requests.list(status="all", agent_id="agent_1"),
            "GET",
            "/requests",
            PAGE,
            {"status": "all", "agent_id": "agent_1"},
            None,
        ),
        (
            lambda c: c.requests.list_pending("session_access", target_id="session_1"),
            "GET",
            "/requests/pending",
            {"requests": [REQUEST]},
            {"type": "session_access", "target_id": "session_1"},
            None,
        ),
        (
            lambda c: c.requests.list_recipients("agent_access", target_id="agent_1", requested_role="viewer"),
            "GET",
            "/requests/recipients",
            {"type": "agent_access", "lookup": {}},
            {"type": "agent_access", "target_id": "agent_1", "requested_role": "viewer"},
            None,
        ),
        (lambda c: c.requests.retrieve("request_1"), "GET", "/requests/request_1", {"request": REQUEST}, {}, None),
        (
            lambda c: c.requests.create("session_access", {"target_id": "session_1", "requested_role": "viewer"}),
            "POST",
            "/requests",
            CREATED,
            {},
            {"type": "session_access", "payload": {"target_id": "session_1", "requested_role": "viewer"}},
        ),
        (
            lambda c: c.requests.dismiss_all(),
            "POST",
            "/requests/dismiss-all",
            {"dismissed_count": 2, "pending_count": 0},
            {},
            {},
        ),
        (
            lambda c: c.requests.resend("request_1", attempt_id=UUID),
            "POST",
            "/requests/request_1/resend",
            {"request_id": "request_1", "attempt_id": UUID},
            {},
            {"attempt_id": UUID},
        ),
        (lambda c: c.requests.decide("request_1", "accept"), "POST", "/requests/request_1/accept", DECISION, {}, None),
        (
            lambda c: c.requests.decide("request_1", "accept", {"values": {"city": "Lima"}}),
            "POST",
            "/requests/request_1/accept",
            DECISION,
            {},
            {"values": {"city": "Lima"}},
        ),
        (
            lambda c: c.notifications.get_destinations("agent", "agent_1", group="reflection_report"),
            "GET",
            "/notifications/destinations",
            DESTINATIONS,
            {"item_type": "agent", "item_id": "agent_1", "group": "reflection_report"},
            None,
        ),
        (
            lambda c: c.notifications.list_subscriptions(group="impact_report", page_size=5),
            "GET",
            "/notifications/subscriptions",
            PAGE,
            {"group": "impact_report", "page_size": "5"},
            None,
        ),
        (
            lambda c: c.notifications.unsubscribe("agent", "agent_1", "impact_report"),
            "DELETE",
            "/notifications/subscriptions/agent/agent_1/impact_report",
            None,
            {},
            None,
        ),
        (
            lambda c: c.archived_items.list("agents", search="bot", archived_from="2026-12-01T00:00:00+00:00"),
            "GET",
            "/archived-items/agents",
            {**PAGE, "item_type": "agents"},
            {"search": "bot", "archived_from": "2026-12-01T00:00:00+00:00"},
            None,
        ),
        (
            lambda c: c.agents.get_setting_options(agent_id="agent_1"),
            "GET",
            "/agent-setting-options",
            OPTIONS,
            {"agent_id": "agent_1"},
            None,
        ),
        (
            lambda c: c.agents.get_reflection_stats("agent_1"),
            "GET",
            "/agents/agent_1/reflections/stats",
            REFLECTION_STATS,
            {},
            None,
        ),
        (
            lambda c: c.agents.pulse.get_brief("brief_1"),
            "GET",
            "/agents/gumball/pulse/briefs/brief_1",
            {"brief": {"id": "brief_1"}},
            {},
            None,
        ),
        (
            lambda c: c.sessions.get_histogram("agent_1", days=7, timezone="America/Lima"),
            "GET",
            "/agents/agent_1/sessions/histogram",
            HISTOGRAM,
            {"days": "7", "timezone": "America/Lima"},
            None,
        ),
        (
            lambda c: c.sessions.get_stats(team_id="team_1"),
            "GET",
            "/sessions/stats",
            STATS,
            {"team_id": "team_1"},
            None,
        ),
        (
            lambda c: c.skills.list_share_targets("skill_1"),
            "GET",
            "/skills/skill_1/share-targets",
            {"skill_id": "skill_1", "teams": []},
            {},
            None,
        ),
        (
            lambda c: c.agents.list_slack_bots("agent_1", page_size=5),
            "GET",
            "/agents/agent_1/slack-bots",
            PAGE,
            {"page_size": "5"},
            None,
        ),
    ],
    ids=[
        "list",
        "pending",
        "recipients",
        "retrieve",
        "create",
        "dismiss-all",
        "resend",
        "decide",
        "decide-with-answer",
        "destinations",
        "subscriptions",
        "unsubscribe",
        "archived",
        "setting-options",
        "reflection-stats",
        "brief",
        "histogram",
        "session-stats",
        "share-targets",
        "slack-bots",
    ],
)
@respx.mock
def test_each_new_method_sends_the_route_its_query_and_body(
    operation: Callable[[Any], Any],
    method: str,
    path: str,
    answer: dict | None,
    query: dict,
    body: dict | None,
    asynchronous: bool,
) -> None:
    route = respx.request(method, f"{API_BASE}{path}")
    route.respond(204) if answer is None else route.respond(200, json=answer)

    call_client(operation, asynchronous=asynchronous)

    request = route.calls[0].request
    assert dict(request.url.params) == query
    assert (request_json(request) if request.content else None) == body


@respx.mock
def test_a_request_lookup_leaves_the_clients_team_out_of_the_lookup_fields() -> None:
    route = respx.get(f"{API_BASE}/requests/pending").respond(200, json={"requests": []})

    Gumloop(access_token="token", team_id="team_1").requests.list_pending("session_access", target_id="session_1")

    assert dict(route.calls[0].request.url.params) == {"type": "session_access", "target_id": "session_1"}


@respx.mock
def test_a_resend_names_its_attempt_when_the_caller_does_not() -> None:
    route = respx.post(f"{API_BASE}/requests/request_1/resend").respond(
        202, json={"request_id": "request_1", "attempt_id": UUID}
    )
    client = Gumloop(access_token="token")

    client.requests.resend("request_1")
    client.requests.resend("request_1")

    first, second = (request_json(call.request)["attempt_id"] for call in route.calls)
    assert first and second and first != second
