from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from typing import Literal

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.resources._wire import path_id
from gumloop.resources._wire import without_none
from gumloop.types import SkillSourceBranchListResponse
from gumloop.types import SkillSourceCreateRequest
from gumloop.types import SkillSourceCreateResponse
from gumloop.types import SkillSourceDeleteResponse
from gumloop.types import SkillSourceImportListResponse
from gumloop.types import SkillSourceImportResponse
from gumloop.types import SkillSourceRepositoryListResponse
from gumloop.types import SkillSourceRepositoryResponse
from gumloop.types import SkillSourceResponse
from gumloop.types import SkillSourceShareTargetsResponse
from gumloop.types import SkillSourceSkillListResponse
from gumloop.types import SkillSourcesResponse
from gumloop.types import SkillSourceTeamsResponse
from gumloop.types import SkillSourceUsageResponse


class SkillSources:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(self, *, team_id: str | None = None) -> SkillSourcesResponse:
        return SkillSourcesResponse.model_validate(self._client.get("skill-sources", params={"team_id": team_id}))

    def create(
        self,
        request: SkillSourceCreateRequest | Mapping[str, Any] | None = None,
        *,
        team_id: str | None = None,
        **kwargs: Any,
    ) -> SkillSourceCreateResponse:
        return SkillSourceCreateResponse.model_validate(
            self._client.post(
                "skill-sources", json=SkillSourceCreateRequest.build(request, **kwargs), params={"team_id": team_id}
            )
        )

    def retrieve(self, source_id: str, *, include_write_access: bool | None = None) -> SkillSourceResponse:
        return SkillSourceResponse.model_validate(
            self._client.get(
                f"skill-sources/{path_id(source_id)}", params={"include_write_access": include_write_access}
            )
        )

    def delete(self, source_id: str, *, skills: Literal["keep", "remove"]) -> SkillSourceDeleteResponse:
        return SkillSourceDeleteResponse.model_validate(
            self._client.delete(f"skill-sources/{path_id(source_id)}", params={"skills": skills})
        )

    def list_skills(
        self,
        source_id: str,
        *,
        search: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillSourceSkillListResponse:
        return SkillSourceSkillListResponse.model_validate(
            self._client.get(
                f"skill-sources/{path_id(source_id)}/skills",
                params={"search": search, "page_size": page_size, "cursor": cursor},
            )
        )

    def get_usage(self, source_id: str) -> SkillSourceUsageResponse:
        return SkillSourceUsageResponse.model_validate(self._client.get(f"skill-sources/{path_id(source_id)}/usage"))

    def list_repositories(
        self,
        *,
        team_id: str | None = None,
        search: str | None = None,
        owner: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillSourceRepositoryListResponse:
        return SkillSourceRepositoryListResponse.model_validate(
            self._client.get(
                "skill-sources/repositories",
                params={
                    "team_id": team_id,
                    "search": search,
                    "owner": owner,
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    def connect_repository(
        self, provider_repository_id: int, repository: str, *, team_id: str | None = None
    ) -> SkillSourceRepositoryResponse:
        return SkillSourceRepositoryResponse.model_validate(
            self._client.post(
                "skill-sources/repositories",
                json={"provider_repository_id": provider_repository_id, "repository": repository},
                params={"team_id": team_id},
            )
        )

    def list_branches(
        self,
        repository_id: str,
        *,
        team_id: str | None = None,
        search: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillSourceBranchListResponse:
        return SkillSourceBranchListResponse.model_validate(
            self._client.get(
                f"skill-sources/repositories/{path_id(repository_id)}/branches",
                params={"team_id": team_id, "search": search, "page_size": page_size, "cursor": cursor},
            )
        )

    def list_imports(
        self, source_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SkillSourceImportListResponse:
        return SkillSourceImportListResponse.model_validate(
            self._client.get(
                f"skill-sources/{path_id(source_id)}/imports", params={"page_size": page_size, "cursor": cursor}
            )
        )

    def get_import(self, source_id: str, import_id: str) -> SkillSourceImportResponse:
        return SkillSourceImportResponse.model_validate(
            self._client.get(f"skill-sources/{path_id(source_id)}/imports/{path_id(import_id)}")
        )

    def start_import(self, source_id: str) -> SkillSourceImportResponse:
        return SkillSourceImportResponse.model_validate(
            self._client.post(f"skill-sources/{path_id(source_id)}/imports", json={})
        )

    def update_general_access(self, source_id: str, access: str, *, role: str | None = None) -> SkillSourceResponse:
        return SkillSourceResponse.model_validate(
            self._client.put(
                f"skill-sources/{path_id(source_id)}/general-access",
                json=without_none({"access": access, "role": role}),
            )
        )

    def list_teams(self, source_id: str) -> SkillSourceTeamsResponse:
        return SkillSourceTeamsResponse.model_validate(self._client.get(f"skill-sources/{path_id(source_id)}/teams"))

    def set_team(self, source_id: str, team_id: str, role: str) -> SkillSourceTeamsResponse:
        return SkillSourceTeamsResponse.model_validate(
            self._client.put(f"skill-sources/{path_id(source_id)}/teams/{path_id(team_id)}", json={"role": role})
        )

    def remove_team(self, source_id: str, team_id: str) -> SkillSourceTeamsResponse:
        return SkillSourceTeamsResponse.model_validate(
            self._client.delete(f"skill-sources/{path_id(source_id)}/teams/{path_id(team_id)}")
        )

    def list_share_targets(self, source_id: str) -> SkillSourceShareTargetsResponse:
        return SkillSourceShareTargetsResponse.model_validate(
            self._client.get(f"skill-sources/{path_id(source_id)}/share-targets")
        )


class AsyncSkillSources:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(self, *, team_id: str | None = None) -> SkillSourcesResponse:
        return SkillSourcesResponse.model_validate(await self._client.get("skill-sources", params={"team_id": team_id}))

    async def create(
        self,
        request: SkillSourceCreateRequest | Mapping[str, Any] | None = None,
        *,
        team_id: str | None = None,
        **kwargs: Any,
    ) -> SkillSourceCreateResponse:
        return SkillSourceCreateResponse.model_validate(
            await self._client.post(
                "skill-sources", json=SkillSourceCreateRequest.build(request, **kwargs), params={"team_id": team_id}
            )
        )

    async def retrieve(self, source_id: str, *, include_write_access: bool | None = None) -> SkillSourceResponse:
        return SkillSourceResponse.model_validate(
            await self._client.get(
                f"skill-sources/{path_id(source_id)}", params={"include_write_access": include_write_access}
            )
        )

    async def delete(self, source_id: str, *, skills: Literal["keep", "remove"]) -> SkillSourceDeleteResponse:
        return SkillSourceDeleteResponse.model_validate(
            await self._client.delete(f"skill-sources/{path_id(source_id)}", params={"skills": skills})
        )

    async def list_skills(
        self,
        source_id: str,
        *,
        search: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillSourceSkillListResponse:
        return SkillSourceSkillListResponse.model_validate(
            await self._client.get(
                f"skill-sources/{path_id(source_id)}/skills",
                params={"search": search, "page_size": page_size, "cursor": cursor},
            )
        )

    async def get_usage(self, source_id: str) -> SkillSourceUsageResponse:
        return SkillSourceUsageResponse.model_validate(
            await self._client.get(f"skill-sources/{path_id(source_id)}/usage")
        )

    async def list_repositories(
        self,
        *,
        team_id: str | None = None,
        search: str | None = None,
        owner: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillSourceRepositoryListResponse:
        return SkillSourceRepositoryListResponse.model_validate(
            await self._client.get(
                "skill-sources/repositories",
                params={
                    "team_id": team_id,
                    "search": search,
                    "owner": owner,
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    async def connect_repository(
        self, provider_repository_id: int, repository: str, *, team_id: str | None = None
    ) -> SkillSourceRepositoryResponse:
        return SkillSourceRepositoryResponse.model_validate(
            await self._client.post(
                "skill-sources/repositories",
                json={"provider_repository_id": provider_repository_id, "repository": repository},
                params={"team_id": team_id},
            )
        )

    async def list_branches(
        self,
        repository_id: str,
        *,
        team_id: str | None = None,
        search: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillSourceBranchListResponse:
        return SkillSourceBranchListResponse.model_validate(
            await self._client.get(
                f"skill-sources/repositories/{path_id(repository_id)}/branches",
                params={"team_id": team_id, "search": search, "page_size": page_size, "cursor": cursor},
            )
        )

    async def list_imports(
        self, source_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SkillSourceImportListResponse:
        return SkillSourceImportListResponse.model_validate(
            await self._client.get(
                f"skill-sources/{path_id(source_id)}/imports", params={"page_size": page_size, "cursor": cursor}
            )
        )

    async def get_import(self, source_id: str, import_id: str) -> SkillSourceImportResponse:
        return SkillSourceImportResponse.model_validate(
            await self._client.get(f"skill-sources/{path_id(source_id)}/imports/{path_id(import_id)}")
        )

    async def start_import(self, source_id: str) -> SkillSourceImportResponse:
        return SkillSourceImportResponse.model_validate(
            await self._client.post(f"skill-sources/{path_id(source_id)}/imports", json={})
        )

    async def update_general_access(
        self, source_id: str, access: str, *, role: str | None = None
    ) -> SkillSourceResponse:
        return SkillSourceResponse.model_validate(
            await self._client.put(
                f"skill-sources/{path_id(source_id)}/general-access",
                json=without_none({"access": access, "role": role}),
            )
        )

    async def list_teams(self, source_id: str) -> SkillSourceTeamsResponse:
        return SkillSourceTeamsResponse.model_validate(
            await self._client.get(f"skill-sources/{path_id(source_id)}/teams")
        )

    async def set_team(self, source_id: str, team_id: str, role: str) -> SkillSourceTeamsResponse:
        return SkillSourceTeamsResponse.model_validate(
            await self._client.put(f"skill-sources/{path_id(source_id)}/teams/{path_id(team_id)}", json={"role": role})
        )

    async def remove_team(self, source_id: str, team_id: str) -> SkillSourceTeamsResponse:
        return SkillSourceTeamsResponse.model_validate(
            await self._client.delete(f"skill-sources/{path_id(source_id)}/teams/{path_id(team_id)}")
        )

    async def list_share_targets(self, source_id: str) -> SkillSourceShareTargetsResponse:
        return SkillSourceShareTargetsResponse.model_validate(
            await self._client.get(f"skill-sources/{path_id(source_id)}/share-targets")
        )
