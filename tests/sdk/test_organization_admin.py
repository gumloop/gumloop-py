from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
import respx

from gumloop.types import OrganizationInsightsView
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import call_client
from tests.sdk.helpers import request_json

ORG = f"{API_BASE}/organizations/org_1"
PAGE: dict[str, Any] = {"data": [], "page_size": 20, "next_cursor": None, "has_more": False}
DEFAULTS = {"agent_id": "agent_1", "model_setup": None}
RESOURCES: dict[str, Any] = {"items": []}
REGISTRY = {"platform": None, "registry_ref": None, "mode": "off", "configured": False}
TEAMS = {"organization_id": "org_1", "teams": [{"id": "team_1", "name": "Sales", "role": "viewer"}]}
REPORT = {"report_type": "organization_impact", "enabled": True, "cadence": "weekly"}
REPORT_CHANGE = {"cadence": "weekly", "enabled": True, "destinations": []}
USAGE = {
    "timezone": "UTC",
    "range_days": 30,
    "period_start_at": "2026-12-01",
    "period_end_at": "2026-12-30",
    "total_runs": 3,
    "previous_total_runs": 1,
}
CHANNEL_ACCESS = {"channel": "slack", "status": "ready", "service_account_configured": True}
WINDOW = {"start_date": "2026-12-01", "end_date": "2026-12-30"}

Case = tuple[Callable[[Any], Any], str, str, Any, dict, Any]

CASES: dict[str, Case] = {
    "insights": (
        lambda c: c.organizations.get_insights(
            "org_1", OrganizationInsightsView.AGENT_COMPARE, agent_ids=["agent_1", "agent_2"], **WINDOW
        ),
        "GET",
        "/insights/agent-compare",
        {"view": "agent-compare", "data": {}},
        {**WINDOW, "agent_ids": "agent_1,agent_2"},
        None,
    ),
    "paged-insights": (
        lambda c: c.organizations.get_insights("org_1", "triggers", page_size=5, cursor="next", **WINDOW),
        "GET",
        "/insights/triggers",
        {**PAGE, "view": "triggers"},
        {**WINDOW, "page_size": "5", "cursor": "next"},
        None,
    ),
    "credit-usage": (
        lambda c: c.organizations.list_agent_credit_usage("org_1", team_ids=["team_1", "team_2"], group="at_limit"),
        "GET",
        "/agents/credit-usage",
        {**PAGE, "total_count": 0, "at_limit_count": 0, "at_limit": None},
        {"team_ids": "team_1,team_2", "group": "at_limit"},
        None,
    ),
    "evaluation-members": (
        lambda c: c.organizations.list_evaluation_target_members("org_1"),
        "GET",
        "/evaluation-targets/members",
        {"members": []},
        {},
        None,
    ),
    "evaluation-agents": (
        lambda c: c.organizations.list_evaluation_target_agents("org_1", "team_1"),
        "GET",
        "/evaluation-targets/agents",
        {"agents": []},
        {"owner_id": "team_1"},
        None,
    ),
    "builder-sessions": (
        lambda c: c.organizations.list_evaluation_builder_sessions("org_1", page_size=5),
        "GET",
        "/evaluations/builder-sessions",
        PAGE,
        {"page_size": "5"},
        None,
    ),
    "get-defaults": (
        lambda c: c.organizations.get_agent_default_settings("org_1"),
        "GET",
        "/agent-default-settings",
        DEFAULTS,
        {},
        None,
    ),
    "set-up-defaults": (
        lambda c: c.organizations.set_up_agent_default_settings("org_1"),
        "PUT",
        "/agent-default-settings",
        DEFAULTS,
        {},
        None,
    ),
    "delete-defaults": (
        lambda c: c.organizations.delete_agent_default_settings("org_1"),
        "DELETE",
        "/agent-default-settings",
        None,
        {},
        None,
    ),
    "default-model": (
        lambda c: c.organizations.set_agent_default_model("org_1", presets={"default": "auto"}),
        "PUT",
        "/agent-default-settings/model",
        DEFAULTS,
        {},
        {"presets": {"default": "auto"}},
    ),
    "gumball-name": (
        lambda c: c.organizations.set_gumball_display_name("org_1", None),
        "PUT",
        "/gumball/display-name",
        {"display_name": None},
        {},
        {"display_name": None},
    ),
    "list-resources": (
        lambda c: c.organizations.list_agent_resources("org_1"),
        "GET",
        "/agent-resources",
        RESOURCES,
        {},
        None,
    ),
    "add-resource": (
        lambda c: c.organizations.add_agent_resource("org_1", "skill", "skill_1", "enforced"),
        "POST",
        "/agent-resources",
        RESOURCES,
        {},
        {"resource_type": "skill", "resource_id": "skill_1", "mode": "enforced"},
    ),
    "update-resource": (
        lambda c: c.organizations.update_agent_resource("org_1", "skill", "skill_1", "default", None),
        "PATCH",
        "/agent-resources/skill/skill_1",
        RESOURCES,
        {},
        {"mode": "default", "config": None},
    ),
    "remove-resource": (
        lambda c: c.organizations.remove_agent_resource("org_1", "skill", "skill_1"),
        "DELETE",
        "/agent-resources/skill/skill_1",
        None,
        {},
        None,
    ),
    "get-registry": (
        lambda c: c.organizations.get_agent_registry("org_1"),
        "GET",
        "/agent-registry",
        REGISTRY,
        {},
        None,
    ),
    "set-registry": (
        lambda c: c.organizations.set_agent_registry("org_1", None, None),
        "PUT",
        "/agent-registry",
        REGISTRY,
        {},
        {"platform": None, "registry_ref": None},
    ),
    "registries": (
        lambda c: c.organizations.list_agent_registries("org_1", platform="aws"),
        "GET",
        "/agent-registry/registries",
        {"registries": []},
        {"platform": "aws"},
        None,
    ),
    "revoke-directory-key": (
        lambda c: c.organizations.revoke_agent_directory_key("org_1"),
        "DELETE",
        "/agent-registry/directory-key",
        None,
        {},
        None,
    ),
    "channel-access": (
        lambda c: c.organizations.get_channel_access("org_1", "slack"),
        "GET",
        "/channel-access/slack",
        CHANNEL_ACCESS,
        {},
        None,
    ),
    "provider-tenants": (
        lambda c: c.organizations.list_provider_tenants("org_1"),
        "GET",
        "/provider-tenants",
        {"provider_tenants": []},
        {},
        None,
    ),
    "add-microsoft": (
        lambda c: c.organizations.add_microsoft_agent_access("org_1"),
        "POST",
        "/provider-tenants/microsoft/agent-access",
        None,
        {},
        None,
    ),
    "remove-tenant": (
        lambda c: c.organizations.remove_provider_agent_access("org_1", "slack", "T1"),
        "DELETE",
        "/provider-tenants/slack/T1/agent-access",
        None,
        {},
        None,
    ),
    "list-skills": (
        lambda c: c.organizations.list_skills("org_1", search="mail"),
        "GET",
        "/skills",
        PAGE,
        {"search": "mail"},
        None,
    ),
    "skills-usage": (
        lambda c: c.organizations.get_skills_usage("org_1", scope="hosted"),
        "GET",
        "/skills/usage",
        USAGE,
        {"scope": "hosted"},
        None,
    ),
    "default-teams": (
        lambda c: c.organizations.list_skill_default_teams("org_1"),
        "GET",
        "/skills/defaults/teams",
        TEAMS,
        {},
        None,
    ),
    "default-general-access": (
        lambda c: c.organizations.set_skill_default_general_access("org_1", "organization", role="viewer"),
        "PUT",
        "/skills/defaults/general-access",
        None,
        {},
        {"access": "organization", "role": "viewer"},
    ),
    "set-default-team": (
        lambda c: c.organizations.set_skill_default_team("org_1", "team_1", "viewer"),
        "PUT",
        "/skills/defaults/teams/team_1",
        TEAMS,
        {},
        {"role": "viewer"},
    ),
    "remove-default-team": (
        lambda c: c.organizations.remove_skill_default_team("org_1", "team_1"),
        "DELETE",
        "/skills/defaults/teams/team_1",
        TEAMS,
        {},
        None,
    ),
    "get-privacy": (
        lambda c: c.organizations.get_session_privacy("org_1"),
        "GET",
        "/session-privacy",
        {"mode": "current"},
        {},
        None,
    ),
    "set-privacy": (
        lambda c: c.organizations.set_session_privacy("org_1", "own_session"),
        "PUT",
        "/session-privacy",
        {"mode": "own_session"},
        {},
        {"mode": "own_session"},
    ),
    "get-report": (
        lambda c: c.organizations.get_scheduled_report("org_1", "organization_impact"),
        "GET",
        "/scheduled-reports/organization_impact",
        REPORT,
        {},
        None,
    ),
    "set-report": (
        lambda c: c.organizations.update_scheduled_report("org_1", "organization_impact", REPORT_CHANGE),
        "PUT",
        "/scheduled-reports/organization_impact",
        REPORT,
        {},
        REPORT_CHANGE,
    ),
    "test-report": (
        lambda c: c.organizations.send_test_scheduled_report("org_1", "organization_impact", cadence="weekly"),
        "POST",
        "/scheduled-reports/organization_impact/send-test",
        {"queued": True, "channels": ["email"]},
        {},
        {"cadence": "weekly"},
    ),
    "archived": (
        lambda c: c.organizations.list_archived_items("org_1", "skills", owner_id="user_1"),
        "GET",
        "/archived-items/skills",
        {**PAGE, "item_type": "skills"},
        {"owner_id": "user_1"},
        None,
    ),
}


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
@respx.mock
def test_each_organization_method_sends_the_route_its_query_and_body(case: Case, asynchronous: bool) -> None:
    operation, method, path, answer, query, body = case
    route = respx.request(method, f"{ORG}{path}")
    route.respond(204) if answer is None else route.respond(200, json=answer)

    call_client(operation, asynchronous=asynchronous)

    request = route.calls[0].request
    assert dict(request.url.params) == query
    assert (request_json(request) if request.content else None) == body


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_an_organization_skill_is_created_from_uploaded_files(asynchronous: bool) -> None:
    created = {"id": "skill_1", "name": "triage", "version_id": "version_1", "version": 1}
    route = respx.post(f"{ORG}/skills").respond(201, json=created)

    skill = call_client(
        lambda c: c.organizations.create_skill("org_1", {"SKILL.md": b"# triage"}), asynchronous=asynchronous
    )

    assert skill.version == 1
    assert b'filename="SKILL.md"' in route.calls[0].request.content
    assert b"# triage" in route.calls[0].request.content
