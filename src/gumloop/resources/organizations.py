from __future__ import annotations

from collections.abc import Sequence

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.resources._wire import comma_separated
from gumloop.resources._wire import path_id
from gumloop.types import OrganizationAgentsResponse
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
