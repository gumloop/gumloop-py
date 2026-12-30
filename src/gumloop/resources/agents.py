from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Sequence
from datetime import date
from datetime import datetime
from typing import Any
from typing import Literal
from urllib.parse import quote

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.errors import GumloopError
from gumloop.resources._item_access import item_access_body
from gumloop.resources._wire import comma_separated
from gumloop.resources._wire import confirmation_headers
from gumloop.resources._wire import id_list
from gumloop.resources._wire import iso_date
from gumloop.resources._wire import path_id
from gumloop.types import AgentAbilitiesResponse
from gumloop.types import AgentAbilitiesUpdateRequest
from gumloop.types import AgentActivityListResponse
from gumloop.types import AgentAppRuleCreateRequest
from gumloop.types import AgentAppRuleDeleteResponse
from gumloop.types import AgentAppRuleResponse
from gumloop.types import AgentAppRulesResponse
from gumloop.types import AgentAppRuleUpdateRequest
from gumloop.types import AgentChannel
from gumloop.types import AgentChannelListResponse
from gumloop.types import AgentCreateRequest
from gumloop.types import AgentCredits
from gumloop.types import AgentCreditSource
from gumloop.types import AgentDeleteResponse
from gumloop.types import AgentEvaluationMetricsResponse
from gumloop.types import AgentEvaluationOptionsResponse
from gumloop.types import AgentKnowledgeSourceDetachResponse
from gumloop.types import AgentKnowledgeSourceResponse
from gumloop.types import AgentKnowledgeSourcesResponse
from gumloop.types import AgentListResponse
from gumloop.types import AgentMcpServerDetachResponse
from gumloop.types import AgentMcpServerResponse
from gumloop.types import AgentMcpServersResponse
from gumloop.types import AgentPerformance
from gumloop.types import AgentReflection
from gumloop.types import AgentReflectionApproval
from gumloop.types import AgentReflectionListResponse
from gumloop.types import AgentResponse
from gumloop.types import AgentSkillsResponse
from gumloop.types import AgentSubagentsResponse
from gumloop.types import AgentTriggerCreateRequest
from gumloop.types import AgentTriggerDeleteResponse
from gumloop.types import AgentTriggerInvite
from gumloop.types import AgentTriggerInviteListResponse
from gumloop.types import AgentTriggerInviteResult
from gumloop.types import AgentTriggerInvitesResponse
from gumloop.types import AgentTriggerResponse
from gumloop.types import AgentTriggerRunsResponse
from gumloop.types import AgentTriggersResponse
from gumloop.types import AgentTriggerStatsResponse
from gumloop.types import AgentTriggerUpdateRequest
from gumloop.types import AgentTriggerWebhookUrlResponse
from gumloop.types import AgentUpdateRequest
from gumloop.types import AgentVersionCreateRequest
from gumloop.types import AgentVersionDeployResponse
from gumloop.types import AgentVersionResponse
from gumloop.types import AgentVersionsResponse
from gumloop.types import ArchiveResponse
from gumloop.types import BulkArchiveResponse
from gumloop.types import EvaluationConfigResponse
from gumloop.types import EvaluationConfigUpdateRequest
from gumloop.types import EvaluationResultListResponse
from gumloop.types import EvaluationResultResponse
from gumloop.types import EvaluationRunRequest
from gumloop.types import EvaluationRunResponse
from gumloop.types import ItemAccessChangeResponse
from gumloop.types import ItemAccessResponse
from gumloop.types import KnowledgeSourceScope
from gumloop.types import ModelListResponse
from gumloop.types import ModelRouteRequest
from gumloop.types import ModelRouteResponse
from gumloop.types import SharedAgentTriggerListResponse
from gumloop.types import SharedAgentTriggerSubscribeRequest
from gumloop.types import SkillListResponse
from gumloop.types import TriggerOperatorsResponse


def _knowledge_scope_body(config: KnowledgeSourceScope | Mapping[str, Any] | None) -> dict[str, Any]:
    # The key is always sent: null means the whole source.
    if config is None:
        return {"config": None}
    scope = config if isinstance(config, KnowledgeSourceScope) else KnowledgeSourceScope.model_validate(config)
    return {"config": scope.model_dump(exclude_unset=True)}


def _versions_in_state(response: AgentVersionsResponse, state: str | None) -> AgentVersionsResponse:
    if state == "draft" and any(version.base_version_id is None for version in response.versions):
        raise GumloopError("This Gumloop server cannot list drafts yet. It returned live versions instead.")
    return response


class Agents:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(
        self,
        *,
        search: str | None = None,
        team_id: str | None = None,
        **kwargs: Any,
    ) -> AgentListResponse:
        return AgentListResponse.model_validate(
            self._client.get("agents", params={"search": search, "team_id": team_id, **kwargs})
        )

    def create(
        self,
        request: AgentCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentResponse:
        body = AgentCreateRequest.build(request, **kwargs)
        # The create workspace is read from the body, not the query.
        if self._client.team_id is not None:
            body.setdefault("team_id", self._client.team_id)
        return AgentResponse.model_validate(self._client.post("agents", json=body))

    def retrieve(self, agent_id: str) -> AgentResponse:
        return AgentResponse.model_validate(self._client.get(f"agents/{agent_id}"))

    def list_versions(
        self,
        agent_id: str,
        *,
        state: Literal["live", "draft"] | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        team_id: str | None = None,
    ) -> AgentVersionsResponse:
        data = self._client.get(
            f"agents/{agent_id}/versions",
            params={"state": state, "page_size": page_size, "cursor": cursor, "team_id": team_id},
        )
        return _versions_in_state(AgentVersionsResponse.model_validate(data), state)

    def get_version(
        self,
        agent_id: str,
        version_id: str,
        *,
        team_id: str | None = None,
    ) -> AgentVersionResponse:
        return AgentVersionResponse.model_validate(
            self._client.get(
                f"agents/{agent_id}/versions/{version_id}",
                params={"team_id": team_id},
            )
        )

    def update(
        self,
        agent_id: str,
        request: AgentUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentResponse:
        """Settings live under ``metadata`` and merge section by section. Pass ``version``
        from a previous read to refuse the update if the agent changed since
        (``agent_version_conflict``). ``tools`` replaces the whole list when provided;
        prefer update_abilities, attach_mcp_server/detach_mcp_server and
        attach_skills/detach_skills."""
        return AgentResponse.model_validate(
            self._client.patch(f"agents/{agent_id}", json=AgentUpdateRequest.build(request, **kwargs))
        )

    def attach_skills(self, agent_id: str, skill_ids: str | Sequence[str]) -> AgentSkillsResponse:
        """Attach skills to an agent. Idempotent: safe to retry, already-attached ids are reported."""
        return AgentSkillsResponse.model_validate(
            self._client.patch(f"agents/{agent_id}/skills", json={"attach": id_list(skill_ids)})
        )

    def detach_skills(self, agent_id: str, skill_ids: str | Sequence[str]) -> AgentSkillsResponse:
        """Detach skills from an agent. Idempotent: safe to retry, already-detached ids are reported."""
        return AgentSkillsResponse.model_validate(
            self._client.patch(f"agents/{agent_id}/skills", json={"detach": id_list(skill_ids)})
        )

    def list_skills(self, agent_id: str, **kwargs: Any) -> SkillListResponse:
        return SkillListResponse.model_validate(self._client.get("skills", params={"agent_id": agent_id, **kwargs}))

    def attach_mcp_server(self, agent_id: str, server_id: str, **config: Any) -> AgentMcpServerResponse:
        """Attach an MCP server, or update its config if already attached (idempotent upsert)."""
        return AgentMcpServerResponse.model_validate(
            self._client.put(
                f"agents/{agent_id}/mcp-servers/{server_id}",
                json={k: v for k, v in config.items() if v is not None},
            )
        )

    def detach_mcp_server(self, agent_id: str, server_id: str) -> AgentMcpServerDetachResponse:
        """Detach an MCP server from an agent. Idempotent: safe to retry."""
        return AgentMcpServerDetachResponse.model_validate(
            self._client.delete(f"agents/{agent_id}/mcp-servers/{server_id}")
        )

    def list_mcp_servers(self, agent_id: str) -> AgentMcpServersResponse:
        return AgentMcpServersResponse.model_validate(self._client.get(f"agents/{agent_id}/mcp-servers"))

    def delete(self, agent_id: str) -> AgentDeleteResponse:
        """Delete a custom agent. Platform agents (``gumball``, ``analytics``) are refused."""
        return AgentDeleteResponse.model_validate(self._client.delete(f"agents/{agent_id}"))

    def update_abilities(
        self,
        agent_id: str,
        request: AgentAbilitiesUpdateRequest | Mapping[str, Any] | None = None,
        **abilities: Any,
    ) -> AgentAbilitiesResponse:
        """Turn native abilities on or off and set their options, e.g.
        ``update_abilities(agent_id, web_search={"enabled": True, "provider": "exa"},
        ask_question={"enabled": False})``. Only the abilities you send change."""
        return AgentAbilitiesResponse.model_validate(
            self._client.patch(
                f"agents/{agent_id}/abilities",
                json=AgentAbilitiesUpdateRequest.build(request, **abilities),
            )
        )

    def set_incognito(self, agent_id: str, enforced: bool) -> AgentResponse:
        """Make every session on the agent incognito (nothing is saved), or stop doing so.
        Needs the Incognito agents role permission (``organization_permission_required`` otherwise)."""
        return AgentResponse.model_validate(
            self._client.patch(f"agents/{agent_id}/incognito", json={"enforced": enforced})
        )

    def list_knowledge_sources(self, agent_id: str) -> AgentKnowledgeSourcesResponse:
        return AgentKnowledgeSourcesResponse.model_validate(self._client.get(f"agents/{agent_id}/knowledge-sources"))

    def attach_knowledge_source(
        self,
        agent_id: str,
        connector_id: str,
        *,
        config: KnowledgeSourceScope | Mapping[str, Any] | None = None,
    ) -> AgentKnowledgeSourceResponse:
        """Attach a Brain source, or change its scope if already attached (idempotent upsert).
        ``config=None`` attaches the whole source."""
        return AgentKnowledgeSourceResponse.model_validate(
            self._client.put(
                f"agents/{agent_id}/knowledge-sources/{connector_id}",
                json=_knowledge_scope_body(config),
            )
        )

    def detach_knowledge_source(self, agent_id: str, connector_id: str) -> AgentKnowledgeSourceDetachResponse:
        """Detach a Brain source. Idempotent: safe to retry."""
        return AgentKnowledgeSourceDetachResponse.model_validate(
            self._client.delete(f"agents/{agent_id}/knowledge-sources/{connector_id}")
        )

    def attach_subagent(self, agent_id: str, subagent_id: str) -> AgentSubagentsResponse:
        """Allow the agent to delegate to ``subagent_id``. Idempotent; the subagent must live in the same workspace."""
        return AgentSubagentsResponse.model_validate(self._client.put(f"agents/{agent_id}/subagents/{subagent_id}"))

    def detach_subagent(self, agent_id: str, subagent_id: str) -> AgentSubagentsResponse:
        return AgentSubagentsResponse.model_validate(self._client.delete(f"agents/{agent_id}/subagents/{subagent_id}"))

    def list_triggers(
        self,
        agent_id: str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> AgentTriggersResponse:
        return AgentTriggersResponse.model_validate(
            self._client.get(f"agents/{agent_id}/triggers", params={"page_size": page_size, "cursor": cursor})
        )

    def create_trigger(
        self,
        agent_id: str,
        request: AgentTriggerCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentTriggerResponse:
        """Integration triggers default to disabled; pass enabled=True explicitly to activate.
        A webhook's URL is returned here and from ``get_trigger_webhook_url``, never in lists."""
        return AgentTriggerResponse.model_validate(
            self._client.post(f"agents/{agent_id}/triggers", json=AgentTriggerCreateRequest.build(request, **kwargs))
        )

    def update_trigger(
        self,
        agent_id: str,
        trigger_id: str,
        request: AgentTriggerUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentTriggerResponse:
        """Edit, enable or disable a schedule or webhook trigger. Only the fields you send change."""
        return AgentTriggerResponse.model_validate(
            self._client.patch(
                f"agents/{agent_id}/triggers/{trigger_id}",
                json=AgentTriggerUpdateRequest.build(request, **kwargs),
            )
        )

    def delete_trigger(self, agent_id: str, trigger_id: str) -> AgentTriggerDeleteResponse:
        return AgentTriggerDeleteResponse.model_validate(
            self._client.delete(f"agents/{agent_id}/triggers/{trigger_id}")
        )

    def get_trigger_webhook_url(self, agent_id: str, trigger_id: str) -> AgentTriggerWebhookUrlResponse:
        """The webhook URL embeds its secret; fetch it on demand rather than storing it."""
        return AgentTriggerWebhookUrlResponse.model_validate(
            self._client.get(f"agents/{agent_id}/triggers/{trigger_id}/webhook-url")
        )

    def list_trigger_operators(self, agent_id: str) -> TriggerOperatorsResponse:
        return TriggerOperatorsResponse.model_validate(
            self._client.get(f"agents/{quote(agent_id, safe='')}/trigger-operators")
        )

    def get_trigger(self, agent_id: str, trigger_id: str) -> AgentTriggerResponse:
        return AgentTriggerResponse.model_validate(
            self._client.get(f"agents/{quote(agent_id, safe='')}/triggers/{quote(trigger_id, safe='')}")
        )

    def list_trigger_runs(
        self,
        agent_id: str,
        trigger_id: str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
        states: Sequence[str] | None = None,
    ) -> AgentTriggerRunsResponse:
        return AgentTriggerRunsResponse.model_validate(
            self._client.get(
                f"agents/{quote(agent_id, safe='')}/triggers/{quote(trigger_id, safe='')}/runs",
                params={"page_size": page_size, "cursor": cursor, "state": ",".join(states) if states else None},
            )
        )

    def get_trigger_stats(self, agent_id: str, trigger_id: str) -> AgentTriggerStatsResponse:
        return AgentTriggerStatsResponse.model_validate(
            self._client.get(f"agents/{quote(agent_id, safe='')}/triggers/{quote(trigger_id, safe='')}/stats")
        )

    def list_app_rules(self, agent_id: str) -> AgentAppRulesResponse:
        """Rules the agent has authored for its connectors. Read only."""
        return AgentAppRulesResponse.model_validate(self._client.get(f"agents/{agent_id}/app-rules"))

    def get_evaluation_options(self) -> AgentEvaluationOptionsResponse:
        return AgentEvaluationOptionsResponse.model_validate(self._client.get("agents/evaluation-options"))

    def get_evaluation_config(self, agent_id: str) -> EvaluationConfigResponse:
        return EvaluationConfigResponse.model_validate(self._client.get(f"agents/{agent_id}/evaluation-config"))

    def update_evaluation_config(
        self,
        agent_id: str,
        request: EvaluationConfigUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> EvaluationConfigResponse:
        """Partially update the evaluation config. Only the fields you send are changed;
        omitted fields keep their current value. A provided list (criteria/tags/
        data_points) replaces that list wholesale."""
        return EvaluationConfigResponse.model_validate(
            self._client.patch(
                f"agents/{agent_id}/evaluation-config",
                json=EvaluationConfigUpdateRequest.build(request, **kwargs),
            )
        )

    def list_evaluations(
        self,
        agent_id: str,
        *,
        grade: str | None = None,
        status: str | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        session_id: str | None = None,
        organization_evaluation_id: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        **kwargs: Any,
    ) -> EvaluationResultListResponse:
        """Results from the agent's own evaluation by default; ``organization_evaluation_id`` selects the
        results one organization evaluation produced for this agent instead."""
        return EvaluationResultListResponse.model_validate(
            self._client.get(
                f"agents/{agent_id}/evaluations",
                params={
                    "grade": grade,
                    "status": status,
                    "created_after": created_after.isoformat() if created_after is not None else None,
                    "created_before": created_before.isoformat() if created_before is not None else None,
                    "session_id": session_id,
                    "organization_evaluation_id": organization_evaluation_id,
                    "page_size": page_size,
                    "cursor": cursor,
                    **kwargs,
                },
            )
        )

    def get_evaluation_metrics(self, agent_id: str, days: int = 30) -> AgentEvaluationMetricsResponse:
        return AgentEvaluationMetricsResponse.model_validate(
            self._client.get(f"agents/{agent_id}/evaluations/metrics", params={"days": days})
        )

    def run_evaluations(
        self,
        agent_id: str,
        request: EvaluationRunRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> EvaluationRunResponse:
        return EvaluationRunResponse.model_validate(
            self._client.post(f"agents/{agent_id}/evaluations/run", json=EvaluationRunRequest.build(request, **kwargs))
        )

    def get_evaluation(self, agent_id: str, evaluation_id: str) -> EvaluationResultResponse:
        return EvaluationResultResponse.model_validate(
            self._client.get(f"agents/{agent_id}/evaluations/{evaluation_id}")
        )

    def save_draft_version(
        self,
        agent_id: str,
        request: AgentVersionCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentVersionResponse:
        return AgentVersionResponse.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/versions", json=AgentVersionCreateRequest.build(request, **kwargs)
            )
        )

    def deploy_version(
        self,
        agent_id: str,
        version_id: str,
        *,
        version: int | None = None,
        confirmed_warnings: str | Sequence[str] | None = None,
    ) -> AgentVersionDeployResponse:
        return AgentVersionDeployResponse.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/versions/{path_id(version_id)}/deploy",
                json={} if version is None else {"version": version},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def clone(self, agent_id: str, *, destination_team_id: str | None = None) -> AgentResponse:
        return AgentResponse.model_validate(
            self._client.post(f"agents/{path_id(agent_id)}/clone", json={"destination_team_id": destination_team_id})
        )

    def move(
        self,
        agent_id: str,
        destination_team_id: str | None,
        *,
        confirmed_warnings: str | Sequence[str] | None = None,
    ) -> AgentResponse:
        return AgentResponse.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/move",
                json={"destination_team_id": destination_team_id},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def archive(self, agent_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/archive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    def unarchive(self, agent_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/unarchive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    def bulk_archive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            self._client.post(
                "agents/bulk-archive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def bulk_unarchive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            self._client.post(
                "agents/bulk-unarchive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def get_performance(
        self,
        agent_id: str,
        *,
        start_date: str | date,
        end_date: str | date,
        by: str | Sequence[str] | None = None,
        interval: str | None = None,
    ) -> AgentPerformance:
        return AgentPerformance.model_validate(
            self._client.get(
                f"agents/{path_id(agent_id)}/performance",
                params={
                    "by": comma_separated(by),
                    "start_date": iso_date(start_date),
                    "end_date": iso_date(end_date),
                    "interval": interval,
                },
            )
        )

    def list_activity(
        self,
        agent_id: str,
        *,
        server_id: str | None = None,
        tool_name: str | None = None,
        start_date: str | date | None = None,
        end_date: str | date | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> AgentActivityListResponse:
        return AgentActivityListResponse.model_validate(
            self._client.get(
                f"agents/{path_id(agent_id)}/activity",
                params={
                    "server_id": server_id,
                    "tool_name": tool_name,
                    "start_date": iso_date(start_date),
                    "end_date": iso_date(end_date),
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    def get_access(self, agent_id: str) -> ItemAccessResponse:
        return ItemAccessResponse.model_validate(self._client.get(f"agents/{path_id(agent_id)}/access"))

    def update_access(
        self,
        agent_id: str,
        *,
        share: Sequence[Mapping[str, Any]] | None = None,
        remove: Sequence[Mapping[str, Any]] | None = None,
        link: Mapping[str, Any] | None = None,
    ) -> ItemAccessChangeResponse:
        return ItemAccessChangeResponse.model_validate(
            self._client.put(
                f"agents/{path_id(agent_id)}/access",
                json=item_access_body(share=share, remove=remove, link=link),
            )
        )

    def get_credits(self, agent_id: str) -> AgentCredits:
        return AgentCredits.model_validate(self._client.get(f"agents/{path_id(agent_id)}/credits"))

    def set_credit_limit(self, agent_id: str, monthly_credit_limit: int | None) -> AgentCredits:
        return AgentCredits.model_validate(
            self._client.put(
                f"agents/{path_id(agent_id)}/credits/limit", json={"monthly_credit_limit": monthly_credit_limit}
            )
        )

    def remove_credit_limit(self, agent_id: str) -> AgentCredits:
        return AgentCredits.model_validate(self._client.delete(f"agents/{path_id(agent_id)}/credits/limit"))

    def set_credit_source(self, agent_id: str, source: str | None) -> AgentCreditSource:
        return AgentCreditSource.model_validate(
            self._client.put(f"agents/{path_id(agent_id)}/credits/source", json={"source": source})
        )

    def list_reflections(
        self,
        agent_id: str,
        *,
        status: str | Sequence[str] | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> AgentReflectionListResponse:
        return AgentReflectionListResponse.model_validate(
            self._client.get(
                f"agents/{path_id(agent_id)}/reflections",
                params={"status": comma_separated(status), "page_size": page_size, "cursor": cursor},
            )
        )

    def get_reflection(self, agent_id: str, reflection_id: str) -> AgentReflection:
        return AgentReflection.model_validate(
            self._client.get(f"agents/{path_id(agent_id)}/reflections/{path_id(reflection_id)}")
        )

    def approve_reflection(
        self, agent_id: str, reflection_id: str, *, mode: Literal["delegate"] | None = None
    ) -> AgentReflectionApproval:
        return AgentReflectionApproval.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/reflections/{path_id(reflection_id)}/approve",
                json={} if mode is None else {"mode": mode},
            )
        )

    def reject_reflection(self, agent_id: str, reflection_id: str) -> AgentReflection:
        return AgentReflection.model_validate(
            self._client.post(f"agents/{path_id(agent_id)}/reflections/{path_id(reflection_id)}/reject", json={})
        )

    def create_app_rule(
        self,
        agent_id: str,
        request: AgentAppRuleCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentAppRuleResponse:
        return AgentAppRuleResponse.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/app-rules", json=AgentAppRuleCreateRequest.build(request, **kwargs)
            )
        )

    def update_app_rule(
        self,
        agent_id: str,
        rule_id: str,
        request: AgentAppRuleUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentAppRuleResponse:
        return AgentAppRuleResponse.model_validate(
            self._client.patch(
                f"agents/{path_id(agent_id)}/app-rules/{path_id(rule_id)}",
                json=AgentAppRuleUpdateRequest.build(request, **kwargs),
            )
        )

    def delete_app_rule(self, agent_id: str, rule_id: str) -> AgentAppRuleDeleteResponse:
        return AgentAppRuleDeleteResponse.model_validate(
            self._client.delete(f"agents/{path_id(agent_id)}/app-rules/{path_id(rule_id)}")
        )

    def list_channels(
        self, agent_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> AgentChannelListResponse:
        return AgentChannelListResponse.model_validate(
            self._client.get(f"agents/{path_id(agent_id)}/channels", params={"page_size": page_size, "cursor": cursor})
        )

    def set_email_channel(self, agent_id: str, *, alias: str | None = None) -> AgentChannel:
        return AgentChannel.model_validate(
            self._client.put(
                f"agents/{path_id(agent_id)}/channels/email", json={} if alias is None else {"alias": alias}
            )
        )

    def remove_email_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(self._client.delete(f"agents/{path_id(agent_id)}/channels/email"))

    def set_hosting_channel(self, agent_id: str, *, alias: str | None = None) -> AgentChannel:
        return AgentChannel.model_validate(
            self._client.put(
                f"agents/{path_id(agent_id)}/channels/hosting", json={} if alias is None else {"alias": alias}
            )
        )

    def remove_hosting_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(self._client.delete(f"agents/{path_id(agent_id)}/channels/hosting"))

    def set_imessage_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(self._client.put(f"agents/{path_id(agent_id)}/channels/imessage"))

    def remove_imessage_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(self._client.delete(f"agents/{path_id(agent_id)}/channels/imessage"))

    def add_slack_channel(
        self, agent_id: str, channel_id: str, *, account_id: str | None = None, team_id: str | None = None
    ) -> AgentChannel:
        fields = {"account_id": account_id, "team_id": team_id}
        return AgentChannel.model_validate(
            self._client.put(
                f"agents/{path_id(agent_id)}/channels/slack/{path_id(channel_id)}",
                json={name: value for name, value in fields.items() if value is not None},
            )
        )

    def remove_slack_channel(self, agent_id: str, channel_id: str) -> AgentChannel:
        return AgentChannel.model_validate(
            self._client.delete(f"agents/{path_id(agent_id)}/channels/slack/{path_id(channel_id)}")
        )

    def add_teams_channel(self, agent_id: str, channel_id: str) -> AgentChannel:
        return AgentChannel.model_validate(
            self._client.put(f"agents/{path_id(agent_id)}/channels/teams/{path_id(channel_id)}")
        )

    def remove_teams_channel(self, agent_id: str, channel_id: str) -> AgentChannel:
        return AgentChannel.model_validate(
            self._client.delete(f"agents/{path_id(agent_id)}/channels/teams/{path_id(channel_id)}")
        )

    def list_shared_triggers(
        self, agent_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SharedAgentTriggerListResponse:
        return SharedAgentTriggerListResponse.model_validate(
            self._client.get(
                f"agents/{path_id(agent_id)}/triggers/shared", params={"page_size": page_size, "cursor": cursor}
            )
        )

    def subscribe_to_trigger(
        self,
        agent_id: str,
        trigger_id: str,
        request: SharedAgentTriggerSubscribeRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentTriggerResponse:
        return AgentTriggerResponse.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/subscribe",
                json=SharedAgentTriggerSubscribeRequest.build(request, **kwargs),
            )
        )

    def list_trigger_invites(
        self, agent_id: str, trigger_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> AgentTriggerInviteListResponse:
        return AgentTriggerInviteListResponse.model_validate(
            self._client.get(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites",
                params={"page_size": page_size, "cursor": cursor},
            )
        )

    def invite_to_trigger(
        self, agent_id: str, trigger_id: str, emails: str | Sequence[str], *, note: str | None = None
    ) -> AgentTriggerInvitesResponse:
        body: dict[str, Any] = {"emails": id_list(emails)}
        if note is not None:
            body["note"] = note
        return AgentTriggerInvitesResponse.model_validate(
            self._client.post(f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites", json=body)
        )

    def withdraw_trigger_invite(self, agent_id: str, trigger_id: str, invite_id: str) -> AgentTriggerInvite:
        return AgentTriggerInvite.model_validate(
            self._client.delete(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites/{path_id(invite_id)}"
            )
        )

    def resend_trigger_invite(self, agent_id: str, trigger_id: str, invite_id: str) -> AgentTriggerInviteResult:
        return AgentTriggerInviteResult.model_validate(
            self._client.post(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites/{path_id(invite_id)}/resend",
                json={},
            )
        )


class Models:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(self, **kwargs: Any) -> ModelListResponse:
        return ModelListResponse.model_validate(self._client.get("models", params=kwargs))

    def route(
        self,
        request: ModelRouteRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> ModelRouteResponse:
        body = ModelRouteRequest.build(request, **kwargs)
        if body.get("input") is None and body.get("message") is None:
            raise ValueError("input or message is required")
        return ModelRouteResponse.model_validate(self._client.post("models/route", json=body))


class AsyncAgents:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(
        self,
        *,
        search: str | None = None,
        team_id: str | None = None,
        **kwargs: Any,
    ) -> AgentListResponse:
        data = await self._client.get("agents", params={"search": search, "team_id": team_id, **kwargs})
        return AgentListResponse.model_validate(data)

    async def create(
        self,
        request: AgentCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentResponse:
        body = AgentCreateRequest.build(request, **kwargs)
        # The create workspace is read from the body, not the query.
        if self._client.team_id is not None:
            body.setdefault("team_id", self._client.team_id)
        data = await self._client.post("agents", json=body)
        return AgentResponse.model_validate(data)

    async def retrieve(self, agent_id: str) -> AgentResponse:
        return AgentResponse.model_validate(await self._client.get(f"agents/{agent_id}"))

    async def list_versions(
        self,
        agent_id: str,
        *,
        state: Literal["live", "draft"] | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        team_id: str | None = None,
    ) -> AgentVersionsResponse:
        data = await self._client.get(
            f"agents/{agent_id}/versions",
            params={"state": state, "page_size": page_size, "cursor": cursor, "team_id": team_id},
        )
        return _versions_in_state(AgentVersionsResponse.model_validate(data), state)

    async def get_version(
        self,
        agent_id: str,
        version_id: str,
        *,
        team_id: str | None = None,
    ) -> AgentVersionResponse:
        data = await self._client.get(
            f"agents/{agent_id}/versions/{version_id}",
            params={"team_id": team_id},
        )
        return AgentVersionResponse.model_validate(data)

    async def update(
        self,
        agent_id: str,
        request: AgentUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentResponse:
        """Settings live under ``metadata`` and merge section by section. Pass ``version``
        from a previous read to refuse the update if the agent changed since
        (``agent_version_conflict``). ``tools`` replaces the whole list when provided;
        prefer update_abilities, attach_mcp_server/detach_mcp_server and
        attach_skills/detach_skills."""
        data = await self._client.patch(f"agents/{agent_id}", json=AgentUpdateRequest.build(request, **kwargs))
        return AgentResponse.model_validate(data)

    async def attach_skills(self, agent_id: str, skill_ids: str | Sequence[str]) -> AgentSkillsResponse:
        """Attach skills to an agent. Idempotent: safe to retry, already-attached ids are reported."""
        data = await self._client.patch(f"agents/{agent_id}/skills", json={"attach": id_list(skill_ids)})
        return AgentSkillsResponse.model_validate(data)

    async def detach_skills(self, agent_id: str, skill_ids: str | Sequence[str]) -> AgentSkillsResponse:
        """Detach skills from an agent. Idempotent: safe to retry, already-detached ids are reported."""
        data = await self._client.patch(f"agents/{agent_id}/skills", json={"detach": id_list(skill_ids)})
        return AgentSkillsResponse.model_validate(data)

    async def list_skills(self, agent_id: str, **kwargs: Any) -> SkillListResponse:
        data = await self._client.get("skills", params={"agent_id": agent_id, **kwargs})
        return SkillListResponse.model_validate(data)

    async def attach_mcp_server(self, agent_id: str, server_id: str, **config: Any) -> AgentMcpServerResponse:
        """Attach an MCP server, or update its config if already attached (idempotent upsert)."""
        data = await self._client.put(
            f"agents/{agent_id}/mcp-servers/{server_id}",
            json={k: v for k, v in config.items() if v is not None},
        )
        return AgentMcpServerResponse.model_validate(data)

    async def detach_mcp_server(self, agent_id: str, server_id: str) -> AgentMcpServerDetachResponse:
        """Detach an MCP server from an agent. Idempotent: safe to retry."""
        data = await self._client.delete(f"agents/{agent_id}/mcp-servers/{server_id}")
        return AgentMcpServerDetachResponse.model_validate(data)

    async def list_mcp_servers(self, agent_id: str) -> AgentMcpServersResponse:
        data = await self._client.get(f"agents/{agent_id}/mcp-servers")
        return AgentMcpServersResponse.model_validate(data)

    async def delete(self, agent_id: str) -> AgentDeleteResponse:
        """Delete a custom agent. Platform agents (``gumball``, ``analytics``) are refused."""
        return AgentDeleteResponse.model_validate(await self._client.delete(f"agents/{agent_id}"))

    async def update_abilities(
        self,
        agent_id: str,
        request: AgentAbilitiesUpdateRequest | Mapping[str, Any] | None = None,
        **abilities: Any,
    ) -> AgentAbilitiesResponse:
        """Turn native abilities on or off and set their options. Only the abilities you send change."""
        data = await self._client.patch(
            f"agents/{agent_id}/abilities", json=AgentAbilitiesUpdateRequest.build(request, **abilities)
        )
        return AgentAbilitiesResponse.model_validate(data)

    async def set_incognito(self, agent_id: str, enforced: bool) -> AgentResponse:
        """Make every session on the agent incognito (nothing is saved), or stop doing so.
        Needs the Incognito agents role permission (``organization_permission_required`` otherwise)."""
        data = await self._client.patch(f"agents/{agent_id}/incognito", json={"enforced": enforced})
        return AgentResponse.model_validate(data)

    async def list_knowledge_sources(self, agent_id: str) -> AgentKnowledgeSourcesResponse:
        data = await self._client.get(f"agents/{agent_id}/knowledge-sources")
        return AgentKnowledgeSourcesResponse.model_validate(data)

    async def attach_knowledge_source(
        self,
        agent_id: str,
        connector_id: str,
        *,
        config: KnowledgeSourceScope | Mapping[str, Any] | None = None,
    ) -> AgentKnowledgeSourceResponse:
        """Attach a Brain source, or change its scope if already attached (idempotent upsert).
        ``config=None`` attaches the whole source."""
        data = await self._client.put(
            f"agents/{agent_id}/knowledge-sources/{connector_id}", json=_knowledge_scope_body(config)
        )
        return AgentKnowledgeSourceResponse.model_validate(data)

    async def detach_knowledge_source(self, agent_id: str, connector_id: str) -> AgentKnowledgeSourceDetachResponse:
        data = await self._client.delete(f"agents/{agent_id}/knowledge-sources/{connector_id}")
        return AgentKnowledgeSourceDetachResponse.model_validate(data)

    async def attach_subagent(self, agent_id: str, subagent_id: str) -> AgentSubagentsResponse:
        data = await self._client.put(f"agents/{agent_id}/subagents/{subagent_id}")
        return AgentSubagentsResponse.model_validate(data)

    async def detach_subagent(self, agent_id: str, subagent_id: str) -> AgentSubagentsResponse:
        data = await self._client.delete(f"agents/{agent_id}/subagents/{subagent_id}")
        return AgentSubagentsResponse.model_validate(data)

    async def list_triggers(
        self,
        agent_id: str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> AgentTriggersResponse:
        data = await self._client.get(f"agents/{agent_id}/triggers", params={"page_size": page_size, "cursor": cursor})
        return AgentTriggersResponse.model_validate(data)

    async def create_trigger(
        self,
        agent_id: str,
        request: AgentTriggerCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentTriggerResponse:
        """Integration triggers default to disabled; pass enabled=True explicitly to activate.
        A webhook's URL is returned here and from ``get_trigger_webhook_url``, never in lists."""
        data = await self._client.post(
            f"agents/{agent_id}/triggers", json=AgentTriggerCreateRequest.build(request, **kwargs)
        )
        return AgentTriggerResponse.model_validate(data)

    async def update_trigger(
        self,
        agent_id: str,
        trigger_id: str,
        request: AgentTriggerUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentTriggerResponse:
        data = await self._client.patch(
            f"agents/{agent_id}/triggers/{trigger_id}", json=AgentTriggerUpdateRequest.build(request, **kwargs)
        )
        return AgentTriggerResponse.model_validate(data)

    async def delete_trigger(self, agent_id: str, trigger_id: str) -> AgentTriggerDeleteResponse:
        data = await self._client.delete(f"agents/{agent_id}/triggers/{trigger_id}")
        return AgentTriggerDeleteResponse.model_validate(data)

    async def get_trigger_webhook_url(self, agent_id: str, trigger_id: str) -> AgentTriggerWebhookUrlResponse:
        data = await self._client.get(f"agents/{agent_id}/triggers/{trigger_id}/webhook-url")
        return AgentTriggerWebhookUrlResponse.model_validate(data)

    async def list_trigger_operators(self, agent_id: str) -> TriggerOperatorsResponse:
        return TriggerOperatorsResponse.model_validate(
            await self._client.get(f"agents/{quote(agent_id, safe='')}/trigger-operators")
        )

    async def get_trigger(self, agent_id: str, trigger_id: str) -> AgentTriggerResponse:
        return AgentTriggerResponse.model_validate(
            await self._client.get(f"agents/{quote(agent_id, safe='')}/triggers/{quote(trigger_id, safe='')}")
        )

    async def list_trigger_runs(
        self,
        agent_id: str,
        trigger_id: str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
        states: Sequence[str] | None = None,
    ) -> AgentTriggerRunsResponse:
        return AgentTriggerRunsResponse.model_validate(
            await self._client.get(
                f"agents/{quote(agent_id, safe='')}/triggers/{quote(trigger_id, safe='')}/runs",
                params={"page_size": page_size, "cursor": cursor, "state": ",".join(states) if states else None},
            )
        )

    async def get_trigger_stats(self, agent_id: str, trigger_id: str) -> AgentTriggerStatsResponse:
        return AgentTriggerStatsResponse.model_validate(
            await self._client.get(f"agents/{quote(agent_id, safe='')}/triggers/{quote(trigger_id, safe='')}/stats")
        )

    async def list_app_rules(self, agent_id: str) -> AgentAppRulesResponse:
        data = await self._client.get(f"agents/{agent_id}/app-rules")
        return AgentAppRulesResponse.model_validate(data)

    async def get_evaluation_options(self) -> AgentEvaluationOptionsResponse:
        data = await self._client.get("agents/evaluation-options")
        return AgentEvaluationOptionsResponse.model_validate(data)

    async def get_evaluation_config(self, agent_id: str) -> EvaluationConfigResponse:
        data = await self._client.get(f"agents/{agent_id}/evaluation-config")
        return EvaluationConfigResponse.model_validate(data)

    async def update_evaluation_config(
        self,
        agent_id: str,
        request: EvaluationConfigUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> EvaluationConfigResponse:
        """Partially update the evaluation config. Only the fields you send are changed;
        omitted fields keep their current value. A provided list (criteria/tags/
        data_points) replaces that list wholesale."""
        data = await self._client.patch(
            f"agents/{agent_id}/evaluation-config",
            json=EvaluationConfigUpdateRequest.build(request, **kwargs),
        )
        return EvaluationConfigResponse.model_validate(data)

    async def list_evaluations(
        self,
        agent_id: str,
        *,
        grade: str | None = None,
        status: str | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        session_id: str | None = None,
        organization_evaluation_id: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        **kwargs: Any,
    ) -> EvaluationResultListResponse:
        """Results from the agent's own evaluation by default; ``organization_evaluation_id`` selects the
        results one organization evaluation produced for this agent instead."""
        data = await self._client.get(
            f"agents/{agent_id}/evaluations",
            params={
                "grade": grade,
                "status": status,
                "created_after": created_after.isoformat() if created_after is not None else None,
                "created_before": created_before.isoformat() if created_before is not None else None,
                "session_id": session_id,
                "organization_evaluation_id": organization_evaluation_id,
                "page_size": page_size,
                "cursor": cursor,
                **kwargs,
            },
        )
        return EvaluationResultListResponse.model_validate(data)

    async def get_evaluation_metrics(self, agent_id: str, days: int = 30) -> AgentEvaluationMetricsResponse:
        data = await self._client.get(f"agents/{agent_id}/evaluations/metrics", params={"days": days})
        return AgentEvaluationMetricsResponse.model_validate(data)

    async def run_evaluations(
        self,
        agent_id: str,
        request: EvaluationRunRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> EvaluationRunResponse:
        data = await self._client.post(
            f"agents/{agent_id}/evaluations/run", json=EvaluationRunRequest.build(request, **kwargs)
        )
        return EvaluationRunResponse.model_validate(data)

    async def get_evaluation(self, agent_id: str, evaluation_id: str) -> EvaluationResultResponse:
        data = await self._client.get(f"agents/{agent_id}/evaluations/{evaluation_id}")
        return EvaluationResultResponse.model_validate(data)

    async def save_draft_version(
        self,
        agent_id: str,
        request: AgentVersionCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentVersionResponse:
        return AgentVersionResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/versions", json=AgentVersionCreateRequest.build(request, **kwargs)
            )
        )

    async def deploy_version(
        self,
        agent_id: str,
        version_id: str,
        *,
        version: int | None = None,
        confirmed_warnings: str | Sequence[str] | None = None,
    ) -> AgentVersionDeployResponse:
        return AgentVersionDeployResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/versions/{path_id(version_id)}/deploy",
                json={} if version is None else {"version": version},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def clone(self, agent_id: str, *, destination_team_id: str | None = None) -> AgentResponse:
        return AgentResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/clone", json={"destination_team_id": destination_team_id}
            )
        )

    async def move(
        self,
        agent_id: str,
        destination_team_id: str | None,
        *,
        confirmed_warnings: str | Sequence[str] | None = None,
    ) -> AgentResponse:
        return AgentResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/move",
                json={"destination_team_id": destination_team_id},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def archive(self, agent_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/archive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    async def unarchive(
        self, agent_id: str, *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/unarchive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    async def bulk_archive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            await self._client.post(
                "agents/bulk-archive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def bulk_unarchive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            await self._client.post(
                "agents/bulk-unarchive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def get_performance(
        self,
        agent_id: str,
        *,
        start_date: str | date,
        end_date: str | date,
        by: str | Sequence[str] | None = None,
        interval: str | None = None,
    ) -> AgentPerformance:
        return AgentPerformance.model_validate(
            await self._client.get(
                f"agents/{path_id(agent_id)}/performance",
                params={
                    "by": comma_separated(by),
                    "start_date": iso_date(start_date),
                    "end_date": iso_date(end_date),
                    "interval": interval,
                },
            )
        )

    async def list_activity(
        self,
        agent_id: str,
        *,
        server_id: str | None = None,
        tool_name: str | None = None,
        start_date: str | date | None = None,
        end_date: str | date | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> AgentActivityListResponse:
        return AgentActivityListResponse.model_validate(
            await self._client.get(
                f"agents/{path_id(agent_id)}/activity",
                params={
                    "server_id": server_id,
                    "tool_name": tool_name,
                    "start_date": iso_date(start_date),
                    "end_date": iso_date(end_date),
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    async def get_access(self, agent_id: str) -> ItemAccessResponse:
        return ItemAccessResponse.model_validate(await self._client.get(f"agents/{path_id(agent_id)}/access"))

    async def update_access(
        self,
        agent_id: str,
        *,
        share: Sequence[Mapping[str, Any]] | None = None,
        remove: Sequence[Mapping[str, Any]] | None = None,
        link: Mapping[str, Any] | None = None,
    ) -> ItemAccessChangeResponse:
        return ItemAccessChangeResponse.model_validate(
            await self._client.put(
                f"agents/{path_id(agent_id)}/access",
                json=item_access_body(share=share, remove=remove, link=link),
            )
        )

    async def get_credits(self, agent_id: str) -> AgentCredits:
        return AgentCredits.model_validate(await self._client.get(f"agents/{path_id(agent_id)}/credits"))

    async def set_credit_limit(self, agent_id: str, monthly_credit_limit: int | None) -> AgentCredits:
        return AgentCredits.model_validate(
            await self._client.put(
                f"agents/{path_id(agent_id)}/credits/limit", json={"monthly_credit_limit": monthly_credit_limit}
            )
        )

    async def remove_credit_limit(self, agent_id: str) -> AgentCredits:
        return AgentCredits.model_validate(await self._client.delete(f"agents/{path_id(agent_id)}/credits/limit"))

    async def set_credit_source(self, agent_id: str, source: str | None) -> AgentCreditSource:
        return AgentCreditSource.model_validate(
            await self._client.put(f"agents/{path_id(agent_id)}/credits/source", json={"source": source})
        )

    async def list_reflections(
        self,
        agent_id: str,
        *,
        status: str | Sequence[str] | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> AgentReflectionListResponse:
        return AgentReflectionListResponse.model_validate(
            await self._client.get(
                f"agents/{path_id(agent_id)}/reflections",
                params={"status": comma_separated(status), "page_size": page_size, "cursor": cursor},
            )
        )

    async def get_reflection(self, agent_id: str, reflection_id: str) -> AgentReflection:
        return AgentReflection.model_validate(
            await self._client.get(f"agents/{path_id(agent_id)}/reflections/{path_id(reflection_id)}")
        )

    async def approve_reflection(
        self, agent_id: str, reflection_id: str, *, mode: Literal["delegate"] | None = None
    ) -> AgentReflectionApproval:
        return AgentReflectionApproval.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/reflections/{path_id(reflection_id)}/approve",
                json={} if mode is None else {"mode": mode},
            )
        )

    async def reject_reflection(self, agent_id: str, reflection_id: str) -> AgentReflection:
        return AgentReflection.model_validate(
            await self._client.post(f"agents/{path_id(agent_id)}/reflections/{path_id(reflection_id)}/reject", json={})
        )

    async def create_app_rule(
        self,
        agent_id: str,
        request: AgentAppRuleCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentAppRuleResponse:
        return AgentAppRuleResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/app-rules", json=AgentAppRuleCreateRequest.build(request, **kwargs)
            )
        )

    async def update_app_rule(
        self,
        agent_id: str,
        rule_id: str,
        request: AgentAppRuleUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentAppRuleResponse:
        return AgentAppRuleResponse.model_validate(
            await self._client.patch(
                f"agents/{path_id(agent_id)}/app-rules/{path_id(rule_id)}",
                json=AgentAppRuleUpdateRequest.build(request, **kwargs),
            )
        )

    async def delete_app_rule(self, agent_id: str, rule_id: str) -> AgentAppRuleDeleteResponse:
        return AgentAppRuleDeleteResponse.model_validate(
            await self._client.delete(f"agents/{path_id(agent_id)}/app-rules/{path_id(rule_id)}")
        )

    async def list_channels(
        self, agent_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> AgentChannelListResponse:
        return AgentChannelListResponse.model_validate(
            await self._client.get(
                f"agents/{path_id(agent_id)}/channels", params={"page_size": page_size, "cursor": cursor}
            )
        )

    async def set_email_channel(self, agent_id: str, *, alias: str | None = None) -> AgentChannel:
        return AgentChannel.model_validate(
            await self._client.put(
                f"agents/{path_id(agent_id)}/channels/email", json={} if alias is None else {"alias": alias}
            )
        )

    async def remove_email_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(await self._client.delete(f"agents/{path_id(agent_id)}/channels/email"))

    async def set_hosting_channel(self, agent_id: str, *, alias: str | None = None) -> AgentChannel:
        return AgentChannel.model_validate(
            await self._client.put(
                f"agents/{path_id(agent_id)}/channels/hosting", json={} if alias is None else {"alias": alias}
            )
        )

    async def remove_hosting_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(await self._client.delete(f"agents/{path_id(agent_id)}/channels/hosting"))

    async def set_imessage_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(await self._client.put(f"agents/{path_id(agent_id)}/channels/imessage"))

    async def remove_imessage_channel(self, agent_id: str) -> AgentChannel:
        return AgentChannel.model_validate(await self._client.delete(f"agents/{path_id(agent_id)}/channels/imessage"))

    async def add_slack_channel(
        self, agent_id: str, channel_id: str, *, account_id: str | None = None, team_id: str | None = None
    ) -> AgentChannel:
        fields = {"account_id": account_id, "team_id": team_id}
        return AgentChannel.model_validate(
            await self._client.put(
                f"agents/{path_id(agent_id)}/channels/slack/{path_id(channel_id)}",
                json={name: value for name, value in fields.items() if value is not None},
            )
        )

    async def remove_slack_channel(self, agent_id: str, channel_id: str) -> AgentChannel:
        return AgentChannel.model_validate(
            await self._client.delete(f"agents/{path_id(agent_id)}/channels/slack/{path_id(channel_id)}")
        )

    async def add_teams_channel(self, agent_id: str, channel_id: str) -> AgentChannel:
        return AgentChannel.model_validate(
            await self._client.put(f"agents/{path_id(agent_id)}/channels/teams/{path_id(channel_id)}")
        )

    async def remove_teams_channel(self, agent_id: str, channel_id: str) -> AgentChannel:
        return AgentChannel.model_validate(
            await self._client.delete(f"agents/{path_id(agent_id)}/channels/teams/{path_id(channel_id)}")
        )

    async def list_shared_triggers(
        self, agent_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SharedAgentTriggerListResponse:
        return SharedAgentTriggerListResponse.model_validate(
            await self._client.get(
                f"agents/{path_id(agent_id)}/triggers/shared", params={"page_size": page_size, "cursor": cursor}
            )
        )

    async def subscribe_to_trigger(
        self,
        agent_id: str,
        trigger_id: str,
        request: SharedAgentTriggerSubscribeRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentTriggerResponse:
        return AgentTriggerResponse.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/subscribe",
                json=SharedAgentTriggerSubscribeRequest.build(request, **kwargs),
            )
        )

    async def list_trigger_invites(
        self, agent_id: str, trigger_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> AgentTriggerInviteListResponse:
        return AgentTriggerInviteListResponse.model_validate(
            await self._client.get(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites",
                params={"page_size": page_size, "cursor": cursor},
            )
        )

    async def invite_to_trigger(
        self, agent_id: str, trigger_id: str, emails: str | Sequence[str], *, note: str | None = None
    ) -> AgentTriggerInvitesResponse:
        body: dict[str, Any] = {"emails": id_list(emails)}
        if note is not None:
            body["note"] = note
        return AgentTriggerInvitesResponse.model_validate(
            await self._client.post(f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites", json=body)
        )

    async def withdraw_trigger_invite(self, agent_id: str, trigger_id: str, invite_id: str) -> AgentTriggerInvite:
        return AgentTriggerInvite.model_validate(
            await self._client.delete(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites/{path_id(invite_id)}"
            )
        )

    async def resend_trigger_invite(self, agent_id: str, trigger_id: str, invite_id: str) -> AgentTriggerInviteResult:
        return AgentTriggerInviteResult.model_validate(
            await self._client.post(
                f"agents/{path_id(agent_id)}/triggers/{path_id(trigger_id)}/invites/{path_id(invite_id)}/resend",
                json={},
            )
        )


class AsyncModels:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(self, **kwargs: Any) -> ModelListResponse:
        return ModelListResponse.model_validate(await self._client.get("models", params=kwargs))

    async def route(
        self,
        request: ModelRouteRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> ModelRouteResponse:
        body = ModelRouteRequest.build(request, **kwargs)
        if body.get("input") is None and body.get("message") is None:
            raise ValueError("input or message is required")
        data = await self._client.post("models/route", json=body)
        return ModelRouteResponse.model_validate(data)
