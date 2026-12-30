from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop._http import UploadFile
from gumloop._http import multipart_files
from gumloop.resources._wire import comma_separated
from gumloop.resources._wire import iso_date
from gumloop.resources._wire import path_id
from gumloop.resources._wire import query_values
from gumloop.resources._wire import without_none
from gumloop.types import AgentScheduledReport
from gumloop.types import AgentScheduledReportTestResponse
from gumloop.types import AgentScheduledReportUpdateRequest
from gumloop.types import ArchivedItemListResponse
from gumloop.types import OrganizationAgentCreditUsageListResponse
from gumloop.types import OrganizationAgentDefaultModelRequest
from gumloop.types import OrganizationAgentDefaultSettings
from gumloop.types import OrganizationAgentRegistry
from gumloop.types import OrganizationAgentRegistryOptionsResponse
from gumloop.types import OrganizationAgentResourcesResponse
from gumloop.types import OrganizationAgentsResponse
from gumloop.types import OrganizationChannelAccess
from gumloop.types import OrganizationEvaluationBuilderSessionListResponse
from gumloop.types import OrganizationEvaluationTargetAgentsResponse
from gumloop.types import OrganizationEvaluationTargetMembersResponse
from gumloop.types import OrganizationGumballDisplayName
from gumloop.types import OrganizationInsightsResponse
from gumloop.types import OrganizationInsightsView
from gumloop.types import OrganizationProviderTenantsResponse
from gumloop.types import OrganizationSessionPrivacy
from gumloop.types import OrganizationSkillCreated
from gumloop.types import OrganizationSkillDefaultTeamsResponse
from gumloop.types import OrganizationSkillListResponse
from gumloop.types import OrganizationSkillsUsage
from gumloop.types import OrganizationsResponse


class Organizations:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(self) -> OrganizationsResponse:
        return OrganizationsResponse.model_validate(self._client.get("organizations"))

    def list_agents(
        self,
        organization_id: str,
        *,
        team_ids: str | Sequence[str] | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> OrganizationAgentsResponse:
        return OrganizationAgentsResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/agents",
                params={"team_ids": comma_separated(team_ids), "page_size": page_size, "cursor": cursor},
            )
        )

    def get_insights(
        self,
        organization_id: str,
        view: OrganizationInsightsView | str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
        **filters: Any,
    ) -> OrganizationInsightsResponse:
        return OrganizationInsightsResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/insights/{path_id(view)}",
                params={**query_values(filters), "page_size": page_size, "cursor": cursor},
            )
        )

    def list_agent_credit_usage(
        self,
        organization_id: str,
        *,
        search: str | None = None,
        team_ids: str | Sequence[str] | None = None,
        source: str | None = None,
        budget: str | None = None,
        group: str | None = None,
        sort: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> OrganizationAgentCreditUsageListResponse:
        return OrganizationAgentCreditUsageListResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/agents/credit-usage",
                params={
                    "search": search,
                    "team_ids": comma_separated(team_ids),
                    "source": source,
                    "budget": budget,
                    "group": group,
                    "sort": sort,
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    def list_evaluation_target_members(self, organization_id: str) -> OrganizationEvaluationTargetMembersResponse:
        return OrganizationEvaluationTargetMembersResponse.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/evaluation-targets/members")
        )

    def list_evaluation_target_agents(
        self, organization_id: str, owner_id: str
    ) -> OrganizationEvaluationTargetAgentsResponse:
        return OrganizationEvaluationTargetAgentsResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/evaluation-targets/agents", params={"owner_id": owner_id}
            )
        )

    def list_evaluation_builder_sessions(
        self, organization_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> OrganizationEvaluationBuilderSessionListResponse:
        return OrganizationEvaluationBuilderSessionListResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/evaluations/builder-sessions",
                params={"page_size": page_size, "cursor": cursor},
            )
        )

    def get_agent_default_settings(self, organization_id: str) -> OrganizationAgentDefaultSettings:
        return OrganizationAgentDefaultSettings.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/agent-default-settings")
        )

    def set_up_agent_default_settings(self, organization_id: str) -> OrganizationAgentDefaultSettings:
        return OrganizationAgentDefaultSettings.model_validate(
            self._client.put(f"organizations/{path_id(organization_id)}/agent-default-settings")
        )

    def delete_agent_default_settings(self, organization_id: str) -> None:
        self._client.delete(f"organizations/{path_id(organization_id)}/agent-default-settings")

    def set_agent_default_model(
        self,
        organization_id: str,
        request: OrganizationAgentDefaultModelRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> OrganizationAgentDefaultSettings:
        return OrganizationAgentDefaultSettings.model_validate(
            self._client.put(
                f"organizations/{path_id(organization_id)}/agent-default-settings/model",
                json=OrganizationAgentDefaultModelRequest.build(request, **kwargs),
            )
        )

    def set_gumball_display_name(
        self, organization_id: str, display_name: str | None
    ) -> OrganizationGumballDisplayName:
        return OrganizationGumballDisplayName.model_validate(
            self._client.put(
                f"organizations/{path_id(organization_id)}/gumball/display-name", json={"display_name": display_name}
            )
        )

    def list_agent_resources(self, organization_id: str) -> OrganizationAgentResourcesResponse:
        return OrganizationAgentResourcesResponse.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/agent-resources")
        )

    def add_agent_resource(
        self,
        organization_id: str,
        resource_type: str,
        resource_id: str,
        mode: str,
        *,
        config: Mapping[str, Any] | None = None,
    ) -> OrganizationAgentResourcesResponse:
        return OrganizationAgentResourcesResponse.model_validate(
            self._client.post(
                f"organizations/{path_id(organization_id)}/agent-resources",
                json={
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "mode": mode,
                    **without_none({"config": config}),
                },
            )
        )

    def update_agent_resource(
        self,
        organization_id: str,
        resource_type: str,
        resource_id: str,
        mode: str,
        config: Mapping[str, Any] | None,
    ) -> OrganizationAgentResourcesResponse:
        return OrganizationAgentResourcesResponse.model_validate(
            self._client.patch(
                f"organizations/{path_id(organization_id)}/agent-resources/{path_id(resource_type)}"
                f"/{path_id(resource_id)}",
                json={"mode": mode, "config": config},
            )
        )

    def remove_agent_resource(self, organization_id: str, resource_type: str, resource_id: str) -> None:
        self._client.delete(
            f"organizations/{path_id(organization_id)}/agent-resources/{path_id(resource_type)}/{path_id(resource_id)}"
        )

    def get_agent_registry(self, organization_id: str) -> OrganizationAgentRegistry:
        return OrganizationAgentRegistry.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/agent-registry")
        )

    def set_agent_registry(
        self, organization_id: str, platform: str | None, registry_ref: str | None
    ) -> OrganizationAgentRegistry:
        return OrganizationAgentRegistry.model_validate(
            self._client.put(
                f"organizations/{path_id(organization_id)}/agent-registry",
                json={"platform": platform, "registry_ref": registry_ref},
            )
        )

    def list_agent_registries(
        self, organization_id: str, *, platform: str | None = None
    ) -> OrganizationAgentRegistryOptionsResponse:
        return OrganizationAgentRegistryOptionsResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/agent-registry/registries", params={"platform": platform}
            )
        )

    def revoke_agent_directory_key(self, organization_id: str) -> None:
        self._client.delete(f"organizations/{path_id(organization_id)}/agent-registry/directory-key")

    def get_channel_access(self, organization_id: str, channel: str) -> OrganizationChannelAccess:
        return OrganizationChannelAccess.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/channel-access/{path_id(channel)}")
        )

    def list_provider_tenants(self, organization_id: str) -> OrganizationProviderTenantsResponse:
        return OrganizationProviderTenantsResponse.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/provider-tenants")
        )

    def add_microsoft_agent_access(self, organization_id: str) -> None:
        self._client.post(f"organizations/{path_id(organization_id)}/provider-tenants/microsoft/agent-access")

    def remove_provider_agent_access(self, organization_id: str, provider: str, provider_tenant_id: str) -> None:
        self._client.delete(
            f"organizations/{path_id(organization_id)}/provider-tenants/{path_id(provider)}"
            f"/{path_id(provider_tenant_id)}/agent-access"
        )

    def list_skills(
        self,
        organization_id: str,
        *,
        search: str | None = None,
        sort_order: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> OrganizationSkillListResponse:
        return OrganizationSkillListResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/skills",
                params={"search": search, "sort_order": sort_order, "page_size": page_size, "cursor": cursor},
            )
        )

    def create_skill(
        self, organization_id: str, files: Mapping[str, bytes | str] | list[UploadFile]
    ) -> OrganizationSkillCreated:
        return OrganizationSkillCreated.model_validate(
            self._client.post(f"organizations/{path_id(organization_id)}/skills", files=multipart_files(files))
        )

    def get_skills_usage(
        self, organization_id: str, *, scope: str | None = None, chart_timezone: str | None = None
    ) -> OrganizationSkillsUsage:
        return OrganizationSkillsUsage.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/skills/usage",
                params={"scope": scope, "chart_timezone": chart_timezone},
            )
        )

    def list_skill_default_teams(self, organization_id: str) -> OrganizationSkillDefaultTeamsResponse:
        return OrganizationSkillDefaultTeamsResponse.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/skills/defaults/teams")
        )

    def set_skill_default_general_access(self, organization_id: str, access: str, *, role: str | None = None) -> None:
        self._client.put(
            f"organizations/{path_id(organization_id)}/skills/defaults/general-access",
            json=without_none({"access": access, "role": role}),
        )

    def set_skill_default_team(
        self, organization_id: str, team_id: str, role: str
    ) -> OrganizationSkillDefaultTeamsResponse:
        return OrganizationSkillDefaultTeamsResponse.model_validate(
            self._client.put(
                f"organizations/{path_id(organization_id)}/skills/defaults/teams/{path_id(team_id)}",
                json={"role": role},
            )
        )

    def remove_skill_default_team(self, organization_id: str, team_id: str) -> OrganizationSkillDefaultTeamsResponse:
        return OrganizationSkillDefaultTeamsResponse.model_validate(
            self._client.delete(f"organizations/{path_id(organization_id)}/skills/defaults/teams/{path_id(team_id)}")
        )

    def get_session_privacy(self, organization_id: str) -> OrganizationSessionPrivacy:
        return OrganizationSessionPrivacy.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/session-privacy")
        )

    def set_session_privacy(self, organization_id: str, mode: str) -> OrganizationSessionPrivacy:
        return OrganizationSessionPrivacy.model_validate(
            self._client.put(f"organizations/{path_id(organization_id)}/session-privacy", json={"mode": mode})
        )

    def get_scheduled_report(self, organization_id: str, report_type: str) -> AgentScheduledReport:
        return AgentScheduledReport.model_validate(
            self._client.get(f"organizations/{path_id(organization_id)}/scheduled-reports/{path_id(report_type)}")
        )

    def update_scheduled_report(
        self,
        organization_id: str,
        report_type: str,
        request: AgentScheduledReportUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentScheduledReport:
        return AgentScheduledReport.model_validate(
            self._client.put(
                f"organizations/{path_id(organization_id)}/scheduled-reports/{path_id(report_type)}",
                json=AgentScheduledReportUpdateRequest.build(request, **kwargs),
            )
        )

    def send_test_scheduled_report(
        self, organization_id: str, report_type: str, *, cadence: str | None = None
    ) -> AgentScheduledReportTestResponse:
        return AgentScheduledReportTestResponse.model_validate(
            self._client.post(
                f"organizations/{path_id(organization_id)}/scheduled-reports/{path_id(report_type)}/send-test",
                json=without_none({"cadence": cadence}),
            )
        )

    def list_archived_items(
        self,
        organization_id: str,
        item_type: str,
        *,
        search: str | None = None,
        location_id: str | None = None,
        owner_id: str | None = None,
        archived_from: str | datetime | None = None,
        archived_before: str | datetime | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> ArchivedItemListResponse:
        return ArchivedItemListResponse.model_validate(
            self._client.get(
                f"organizations/{path_id(organization_id)}/archived-items/{path_id(item_type)}",
                params={
                    "search": search,
                    "location_id": location_id,
                    "owner_id": owner_id,
                    "archived_from": iso_date(archived_from),
                    "archived_before": iso_date(archived_before),
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )


class AsyncOrganizations:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(self) -> OrganizationsResponse:
        return OrganizationsResponse.model_validate(await self._client.get("organizations"))

    async def list_agents(
        self,
        organization_id: str,
        *,
        team_ids: str | Sequence[str] | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> OrganizationAgentsResponse:
        return OrganizationAgentsResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/agents",
                params={"team_ids": comma_separated(team_ids), "page_size": page_size, "cursor": cursor},
            )
        )

    async def get_insights(
        self,
        organization_id: str,
        view: OrganizationInsightsView | str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
        **filters: Any,
    ) -> OrganizationInsightsResponse:
        return OrganizationInsightsResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/insights/{path_id(view)}",
                params={**query_values(filters), "page_size": page_size, "cursor": cursor},
            )
        )

    async def list_agent_credit_usage(
        self,
        organization_id: str,
        *,
        search: str | None = None,
        team_ids: str | Sequence[str] | None = None,
        source: str | None = None,
        budget: str | None = None,
        group: str | None = None,
        sort: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> OrganizationAgentCreditUsageListResponse:
        return OrganizationAgentCreditUsageListResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/agents/credit-usage",
                params={
                    "search": search,
                    "team_ids": comma_separated(team_ids),
                    "source": source,
                    "budget": budget,
                    "group": group,
                    "sort": sort,
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    async def list_evaluation_target_members(self, organization_id: str) -> OrganizationEvaluationTargetMembersResponse:
        return OrganizationEvaluationTargetMembersResponse.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/evaluation-targets/members")
        )

    async def list_evaluation_target_agents(
        self, organization_id: str, owner_id: str
    ) -> OrganizationEvaluationTargetAgentsResponse:
        return OrganizationEvaluationTargetAgentsResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/evaluation-targets/agents", params={"owner_id": owner_id}
            )
        )

    async def list_evaluation_builder_sessions(
        self, organization_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> OrganizationEvaluationBuilderSessionListResponse:
        return OrganizationEvaluationBuilderSessionListResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/evaluations/builder-sessions",
                params={"page_size": page_size, "cursor": cursor},
            )
        )

    async def get_agent_default_settings(self, organization_id: str) -> OrganizationAgentDefaultSettings:
        return OrganizationAgentDefaultSettings.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/agent-default-settings")
        )

    async def set_up_agent_default_settings(self, organization_id: str) -> OrganizationAgentDefaultSettings:
        return OrganizationAgentDefaultSettings.model_validate(
            await self._client.put(f"organizations/{path_id(organization_id)}/agent-default-settings")
        )

    async def delete_agent_default_settings(self, organization_id: str) -> None:
        await self._client.delete(f"organizations/{path_id(organization_id)}/agent-default-settings")

    async def set_agent_default_model(
        self,
        organization_id: str,
        request: OrganizationAgentDefaultModelRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> OrganizationAgentDefaultSettings:
        return OrganizationAgentDefaultSettings.model_validate(
            await self._client.put(
                f"organizations/{path_id(organization_id)}/agent-default-settings/model",
                json=OrganizationAgentDefaultModelRequest.build(request, **kwargs),
            )
        )

    async def set_gumball_display_name(
        self, organization_id: str, display_name: str | None
    ) -> OrganizationGumballDisplayName:
        return OrganizationGumballDisplayName.model_validate(
            await self._client.put(
                f"organizations/{path_id(organization_id)}/gumball/display-name", json={"display_name": display_name}
            )
        )

    async def list_agent_resources(self, organization_id: str) -> OrganizationAgentResourcesResponse:
        return OrganizationAgentResourcesResponse.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/agent-resources")
        )

    async def add_agent_resource(
        self,
        organization_id: str,
        resource_type: str,
        resource_id: str,
        mode: str,
        *,
        config: Mapping[str, Any] | None = None,
    ) -> OrganizationAgentResourcesResponse:
        return OrganizationAgentResourcesResponse.model_validate(
            await self._client.post(
                f"organizations/{path_id(organization_id)}/agent-resources",
                json={
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "mode": mode,
                    **without_none({"config": config}),
                },
            )
        )

    async def update_agent_resource(
        self,
        organization_id: str,
        resource_type: str,
        resource_id: str,
        mode: str,
        config: Mapping[str, Any] | None,
    ) -> OrganizationAgentResourcesResponse:
        return OrganizationAgentResourcesResponse.model_validate(
            await self._client.patch(
                f"organizations/{path_id(organization_id)}/agent-resources/{path_id(resource_type)}"
                f"/{path_id(resource_id)}",
                json={"mode": mode, "config": config},
            )
        )

    async def remove_agent_resource(self, organization_id: str, resource_type: str, resource_id: str) -> None:
        await self._client.delete(
            f"organizations/{path_id(organization_id)}/agent-resources/{path_id(resource_type)}/{path_id(resource_id)}"
        )

    async def get_agent_registry(self, organization_id: str) -> OrganizationAgentRegistry:
        return OrganizationAgentRegistry.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/agent-registry")
        )

    async def set_agent_registry(
        self, organization_id: str, platform: str | None, registry_ref: str | None
    ) -> OrganizationAgentRegistry:
        return OrganizationAgentRegistry.model_validate(
            await self._client.put(
                f"organizations/{path_id(organization_id)}/agent-registry",
                json={"platform": platform, "registry_ref": registry_ref},
            )
        )

    async def list_agent_registries(
        self, organization_id: str, *, platform: str | None = None
    ) -> OrganizationAgentRegistryOptionsResponse:
        return OrganizationAgentRegistryOptionsResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/agent-registry/registries", params={"platform": platform}
            )
        )

    async def revoke_agent_directory_key(self, organization_id: str) -> None:
        await self._client.delete(f"organizations/{path_id(organization_id)}/agent-registry/directory-key")

    async def get_channel_access(self, organization_id: str, channel: str) -> OrganizationChannelAccess:
        return OrganizationChannelAccess.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/channel-access/{path_id(channel)}")
        )

    async def list_provider_tenants(self, organization_id: str) -> OrganizationProviderTenantsResponse:
        return OrganizationProviderTenantsResponse.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/provider-tenants")
        )

    async def add_microsoft_agent_access(self, organization_id: str) -> None:
        await self._client.post(f"organizations/{path_id(organization_id)}/provider-tenants/microsoft/agent-access")

    async def remove_provider_agent_access(self, organization_id: str, provider: str, provider_tenant_id: str) -> None:
        await self._client.delete(
            f"organizations/{path_id(organization_id)}/provider-tenants/{path_id(provider)}"
            f"/{path_id(provider_tenant_id)}/agent-access"
        )

    async def list_skills(
        self,
        organization_id: str,
        *,
        search: str | None = None,
        sort_order: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> OrganizationSkillListResponse:
        return OrganizationSkillListResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/skills",
                params={"search": search, "sort_order": sort_order, "page_size": page_size, "cursor": cursor},
            )
        )

    async def create_skill(
        self, organization_id: str, files: Mapping[str, bytes | str] | list[UploadFile]
    ) -> OrganizationSkillCreated:
        return OrganizationSkillCreated.model_validate(
            await self._client.post(f"organizations/{path_id(organization_id)}/skills", files=multipart_files(files))
        )

    async def get_skills_usage(
        self, organization_id: str, *, scope: str | None = None, chart_timezone: str | None = None
    ) -> OrganizationSkillsUsage:
        return OrganizationSkillsUsage.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/skills/usage",
                params={"scope": scope, "chart_timezone": chart_timezone},
            )
        )

    async def list_skill_default_teams(self, organization_id: str) -> OrganizationSkillDefaultTeamsResponse:
        return OrganizationSkillDefaultTeamsResponse.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/skills/defaults/teams")
        )

    async def set_skill_default_general_access(
        self, organization_id: str, access: str, *, role: str | None = None
    ) -> None:
        await self._client.put(
            f"organizations/{path_id(organization_id)}/skills/defaults/general-access",
            json=without_none({"access": access, "role": role}),
        )

    async def set_skill_default_team(
        self, organization_id: str, team_id: str, role: str
    ) -> OrganizationSkillDefaultTeamsResponse:
        return OrganizationSkillDefaultTeamsResponse.model_validate(
            await self._client.put(
                f"organizations/{path_id(organization_id)}/skills/defaults/teams/{path_id(team_id)}",
                json={"role": role},
            )
        )

    async def remove_skill_default_team(
        self, organization_id: str, team_id: str
    ) -> OrganizationSkillDefaultTeamsResponse:
        return OrganizationSkillDefaultTeamsResponse.model_validate(
            await self._client.delete(
                f"organizations/{path_id(organization_id)}/skills/defaults/teams/{path_id(team_id)}"
            )
        )

    async def get_session_privacy(self, organization_id: str) -> OrganizationSessionPrivacy:
        return OrganizationSessionPrivacy.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/session-privacy")
        )

    async def set_session_privacy(self, organization_id: str, mode: str) -> OrganizationSessionPrivacy:
        return OrganizationSessionPrivacy.model_validate(
            await self._client.put(f"organizations/{path_id(organization_id)}/session-privacy", json={"mode": mode})
        )

    async def get_scheduled_report(self, organization_id: str, report_type: str) -> AgentScheduledReport:
        return AgentScheduledReport.model_validate(
            await self._client.get(f"organizations/{path_id(organization_id)}/scheduled-reports/{path_id(report_type)}")
        )

    async def update_scheduled_report(
        self,
        organization_id: str,
        report_type: str,
        request: AgentScheduledReportUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AgentScheduledReport:
        return AgentScheduledReport.model_validate(
            await self._client.put(
                f"organizations/{path_id(organization_id)}/scheduled-reports/{path_id(report_type)}",
                json=AgentScheduledReportUpdateRequest.build(request, **kwargs),
            )
        )

    async def send_test_scheduled_report(
        self, organization_id: str, report_type: str, *, cadence: str | None = None
    ) -> AgentScheduledReportTestResponse:
        return AgentScheduledReportTestResponse.model_validate(
            await self._client.post(
                f"organizations/{path_id(organization_id)}/scheduled-reports/{path_id(report_type)}/send-test",
                json=without_none({"cadence": cadence}),
            )
        )

    async def list_archived_items(
        self,
        organization_id: str,
        item_type: str,
        *,
        search: str | None = None,
        location_id: str | None = None,
        owner_id: str | None = None,
        archived_from: str | datetime | None = None,
        archived_before: str | datetime | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> ArchivedItemListResponse:
        return ArchivedItemListResponse.model_validate(
            await self._client.get(
                f"organizations/{path_id(organization_id)}/archived-items/{path_id(item_type)}",
                params={
                    "search": search,
                    "location_id": location_id,
                    "owner_id": owner_id,
                    "archived_from": iso_date(archived_from),
                    "archived_before": iso_date(archived_before),
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )
