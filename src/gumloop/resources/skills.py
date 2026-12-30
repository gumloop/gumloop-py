from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Sequence
from typing import Any
from urllib.parse import quote

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop._http import UploadFile
from gumloop._http import multipart_files
from gumloop.resources._item_access import item_access_body
from gumloop.resources._wire import confirmation_headers
from gumloop.resources._wire import id_list
from gumloop.resources._wire import path_id
from gumloop.resources._wire import without_none
from gumloop.resources.skill_sources import AsyncSkillSources
from gumloop.resources.skill_sources import SkillSources
from gumloop.types import ArchiveResponse
from gumloop.types import BulkArchiveResponse
from gumloop.types import ItemAccessChangeResponse
from gumloop.types import ItemAccessResponse
from gumloop.types import SkillDeleteResponse
from gumloop.types import SkillDetailResponse
from gumloop.types import SkillDownloadResponse
from gumloop.types import SkillGeneralAccessResponse
from gumloop.types import SkillListResponse
from gumloop.types import SkillMoveResponse
from gumloop.types import SkillPromoteResponse
from gumloop.types import SkillRepositoryEditResponse
from gumloop.types import SkillResponse
from gumloop.types import SkillShareTargetsResponse
from gumloop.types import SkillTeamsResponse
from gumloop.types import SkillUsedByResponse
from gumloop.types import SkillVersionListResponse
from gumloop.types import SkillVersionResponse

SkillFile = UploadFile


def _skill_delete_response(data: Any) -> SkillDeleteResponse:
    if data is None:
        return SkillDeleteResponse(deleted=True)
    return SkillDeleteResponse.model_validate(data)


class Skills:
    def __init__(self, client: HttpClient) -> None:
        self._client = client
        self.sources = SkillSources(client)

    def list(
        self,
        *,
        team_id: str | None = None,
        search_query: str | None = None,
        sort_order: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        creator_user_id: str | None = None,
        related_server_id: str | None = None,
        agent_id: str | None = None,
        **kwargs: Any,
    ) -> SkillListResponse:
        return SkillListResponse.model_validate(
            self._client.get(
                "skills",
                params={
                    "team_id": team_id,
                    "search_query": search_query,
                    "sort_order": sort_order,
                    "page_size": page_size,
                    "cursor": cursor,
                    "creator_user_id": creator_user_id,
                    "related_server_id": related_server_id,
                    "agent_id": agent_id,
                    **kwargs,
                },
            )
        )

    def create(
        self,
        files: Mapping[str, bytes | str] | list[SkillFile],
        *,
        team_id: str | None = None,
        **kwargs: Any,
    ) -> SkillResponse:
        # The create workspace is read from the form body, not the query.
        team_id = team_id if team_id is not None else self._client.team_id
        return SkillResponse.model_validate(
            self._client.post(
                "skills",
                data={"team_id": team_id, **kwargs},
                files=multipart_files(files),
            )
        )

    def update(
        self,
        skill_id: str,
        files: Mapping[str, bytes | str] | list[SkillFile],
        *,
        version: int | None = None,
    ) -> SkillResponse:
        return SkillResponse.model_validate(
            self._client.patch(f"skills/{skill_id}", data={"version": version}, files=multipart_files(files))
        )

    def download(self, skill_id: str, *, version_id: str | None = None, **kwargs: Any) -> SkillDownloadResponse:
        return SkillDownloadResponse.model_validate(
            self._client.get(f"skills/{skill_id}/download", params={"version_id": version_id, **kwargs})
        )

    def delete(self, skill_id: str) -> SkillDeleteResponse:
        return _skill_delete_response(self._client.delete(f"skills/{skill_id}"))

    def get_access(self, skill_id: str) -> ItemAccessResponse:
        return ItemAccessResponse.model_validate(self._client.get(f"skills/{skill_id}/access"))

    def update_access(
        self,
        skill_id: str,
        *,
        share: Sequence[Mapping[str, Any]] | None = None,
        remove: Sequence[Mapping[str, Any]] | None = None,
        link: Mapping[str, Any] | None = None,
    ) -> ItemAccessChangeResponse:
        return ItemAccessChangeResponse.model_validate(
            self._client.put(
                f"skills/{skill_id}/access",
                json=item_access_body(share=share, remove=remove, link=link),
            )
        )

    def list_versions(
        self,
        skill_id: str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillVersionListResponse:
        return SkillVersionListResponse.model_validate(
            self._client.get(
                f"skills/{path_id(skill_id)}/versions",
                params={"page_size": page_size, "cursor": cursor},
            )
        )

    def get_version(self, skill_id: str, version_id: str) -> SkillVersionResponse:
        return SkillVersionResponse.model_validate(
            self._client.get(f"skills/{path_id(skill_id)}/versions/{path_id(version_id)}")
        )

    def deploy_version(self, skill_id: str, version_id: str) -> SkillResponse:
        return SkillResponse.model_validate(
            self._client.post(f"skills/{path_id(skill_id)}/versions/{path_id(version_id)}/deploy", json={})
        )

    def archive(self, skill_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            self._client.post(
                f"skills/{path_id(skill_id)}/archive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    def unarchive(self, skill_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            self._client.post(
                f"skills/{path_id(skill_id)}/unarchive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    def bulk_archive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            self._client.post(
                "skills/bulk-archive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def bulk_unarchive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            self._client.post(
                "skills/bulk-unarchive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def retrieve(self, skill_id: str, *, version_id: str | None = None) -> SkillDetailResponse:
        return SkillDetailResponse.model_validate(
            self._client.get(f"skills/{path_id(skill_id)}", params={"version_id": version_id})
        )

    def get_file(self, skill_id: str, filename: str, *, version_id: str | None = None) -> bytes:
        return self._client.get_bytes(
            f"skills/{path_id(skill_id)}/files/{quote(filename)}", params={"version_id": version_id}
        )

    def get_used_by(self, skill_id: str) -> SkillUsedByResponse:
        return SkillUsedByResponse.model_validate(self._client.get(f"skills/{path_id(skill_id)}/used-by"))

    def move(
        self,
        skill_id: str,
        destination_team_id: str | None,
        *,
        detach_agents: bool | None = None,
        dry_run: bool | None = None,
    ) -> SkillMoveResponse:
        return SkillMoveResponse.model_validate(
            self._client.post(
                f"skills/{path_id(skill_id)}/move",
                json={
                    "destination_team_id": destination_team_id,
                    **without_none({"detach_agents": detach_agents, "dry_run": dry_run}),
                },
            )
        )

    def promote(
        self,
        skill_id: str,
        source_id: str,
        destination_path: str,
        *,
        dry_run: bool | None = None,
        review_id: str | None = None,
    ) -> SkillPromoteResponse:
        return SkillPromoteResponse.model_validate(
            self._client.post(
                f"skills/{path_id(skill_id)}/promote",
                json=without_none(
                    {
                        "source_id": source_id,
                        "destination_path": destination_path,
                        "dry_run": dry_run,
                        "review_id": review_id,
                    }
                ),
            )
        )

    def get_general_access(self, skill_id: str) -> SkillGeneralAccessResponse:
        return SkillGeneralAccessResponse.model_validate(self._client.get(f"skills/{path_id(skill_id)}/general-access"))

    def update_general_access(
        self, skill_id: str, access: str, *, role: str | None = None
    ) -> SkillGeneralAccessResponse:
        return SkillGeneralAccessResponse.model_validate(
            self._client.put(
                f"skills/{path_id(skill_id)}/general-access", json=without_none({"access": access, "role": role})
            )
        )

    def list_teams(self, skill_id: str) -> SkillTeamsResponse:
        return SkillTeamsResponse.model_validate(self._client.get(f"skills/{path_id(skill_id)}/teams"))

    def set_team(self, skill_id: str, team_id: str, role: str) -> SkillTeamsResponse:
        return SkillTeamsResponse.model_validate(
            self._client.put(f"skills/{path_id(skill_id)}/teams/{path_id(team_id)}", json={"role": role})
        )

    def remove_team(self, skill_id: str, team_id: str) -> SkillTeamsResponse:
        return SkillTeamsResponse.model_validate(
            self._client.delete(f"skills/{path_id(skill_id)}/teams/{path_id(team_id)}")
        )

    def list_share_targets(self, skill_id: str) -> SkillShareTargetsResponse:
        return SkillShareTargetsResponse.model_validate(self._client.get(f"skills/{path_id(skill_id)}/share-targets"))

    def get_repository_edit(self, skill_id: str) -> SkillRepositoryEditResponse:
        return SkillRepositoryEditResponse.model_validate(
            self._client.get(f"skills/{path_id(skill_id)}/repository-edit")
        )

    def get_repository_edit_file(self, skill_id: str, filename: str, *, commit_sha: str) -> bytes:
        return self._client.get_bytes(
            f"skills/{path_id(skill_id)}/repository-edit/files/{quote(filename)}", params={"commit_sha": commit_sha}
        )


class AsyncSkills:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client
        self.sources = AsyncSkillSources(client)

    async def list(
        self,
        *,
        team_id: str | None = None,
        search_query: str | None = None,
        sort_order: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        creator_user_id: str | None = None,
        related_server_id: str | None = None,
        agent_id: str | None = None,
        **kwargs: Any,
    ) -> SkillListResponse:
        data = await self._client.get(
            "skills",
            params={
                "team_id": team_id,
                "search_query": search_query,
                "sort_order": sort_order,
                "page_size": page_size,
                "cursor": cursor,
                "creator_user_id": creator_user_id,
                "related_server_id": related_server_id,
                "agent_id": agent_id,
                **kwargs,
            },
        )
        return SkillListResponse.model_validate(data)

    async def create(
        self,
        files: Mapping[str, bytes | str] | list[SkillFile],
        *,
        team_id: str | None = None,
        **kwargs: Any,
    ) -> SkillResponse:
        # The create workspace is read from the form body, not the query.
        team_id = team_id if team_id is not None else self._client.team_id
        data = await self._client.post(
            "skills",
            data={"team_id": team_id, **kwargs},
            files=multipart_files(files),
        )
        return SkillResponse.model_validate(data)

    async def update(
        self,
        skill_id: str,
        files: Mapping[str, bytes | str] | list[SkillFile],
        *,
        version: int | None = None,
    ) -> SkillResponse:
        data = await self._client.patch(f"skills/{skill_id}", data={"version": version}, files=multipart_files(files))
        return SkillResponse.model_validate(data)

    async def download(self, skill_id: str, *, version_id: str | None = None, **kwargs: Any) -> SkillDownloadResponse:
        data = await self._client.get(f"skills/{skill_id}/download", params={"version_id": version_id, **kwargs})
        return SkillDownloadResponse.model_validate(data)

    async def delete(self, skill_id: str) -> SkillDeleteResponse:
        data = await self._client.delete(f"skills/{skill_id}")
        return _skill_delete_response(data)

    async def get_access(self, skill_id: str) -> ItemAccessResponse:
        return ItemAccessResponse.model_validate(await self._client.get(f"skills/{skill_id}/access"))

    async def update_access(
        self,
        skill_id: str,
        *,
        share: Sequence[Mapping[str, Any]] | None = None,
        remove: Sequence[Mapping[str, Any]] | None = None,
        link: Mapping[str, Any] | None = None,
    ) -> ItemAccessChangeResponse:
        data = await self._client.put(
            f"skills/{skill_id}/access",
            json=item_access_body(share=share, remove=remove, link=link),
        )
        return ItemAccessChangeResponse.model_validate(data)

    async def list_versions(
        self,
        skill_id: str,
        *,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> SkillVersionListResponse:
        return SkillVersionListResponse.model_validate(
            await self._client.get(
                f"skills/{path_id(skill_id)}/versions",
                params={"page_size": page_size, "cursor": cursor},
            )
        )

    async def get_version(self, skill_id: str, version_id: str) -> SkillVersionResponse:
        return SkillVersionResponse.model_validate(
            await self._client.get(f"skills/{path_id(skill_id)}/versions/{path_id(version_id)}")
        )

    async def deploy_version(self, skill_id: str, version_id: str) -> SkillResponse:
        return SkillResponse.model_validate(
            await self._client.post(f"skills/{path_id(skill_id)}/versions/{path_id(version_id)}/deploy", json={})
        )

    async def archive(self, skill_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            await self._client.post(
                f"skills/{path_id(skill_id)}/archive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    async def unarchive(
        self, skill_id: str, *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            await self._client.post(
                f"skills/{path_id(skill_id)}/unarchive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    async def bulk_archive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            await self._client.post(
                "skills/bulk-archive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def bulk_unarchive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            await self._client.post(
                "skills/bulk-unarchive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def retrieve(self, skill_id: str, *, version_id: str | None = None) -> SkillDetailResponse:
        return SkillDetailResponse.model_validate(
            await self._client.get(f"skills/{path_id(skill_id)}", params={"version_id": version_id})
        )

    async def get_file(self, skill_id: str, filename: str, *, version_id: str | None = None) -> bytes:
        return await self._client.get_bytes(
            f"skills/{path_id(skill_id)}/files/{quote(filename)}", params={"version_id": version_id}
        )

    async def get_used_by(self, skill_id: str) -> SkillUsedByResponse:
        return SkillUsedByResponse.model_validate(await self._client.get(f"skills/{path_id(skill_id)}/used-by"))

    async def move(
        self,
        skill_id: str,
        destination_team_id: str | None,
        *,
        detach_agents: bool | None = None,
        dry_run: bool | None = None,
    ) -> SkillMoveResponse:
        return SkillMoveResponse.model_validate(
            await self._client.post(
                f"skills/{path_id(skill_id)}/move",
                json={
                    "destination_team_id": destination_team_id,
                    **without_none({"detach_agents": detach_agents, "dry_run": dry_run}),
                },
            )
        )

    async def promote(
        self,
        skill_id: str,
        source_id: str,
        destination_path: str,
        *,
        dry_run: bool | None = None,
        review_id: str | None = None,
    ) -> SkillPromoteResponse:
        return SkillPromoteResponse.model_validate(
            await self._client.post(
                f"skills/{path_id(skill_id)}/promote",
                json=without_none(
                    {
                        "source_id": source_id,
                        "destination_path": destination_path,
                        "dry_run": dry_run,
                        "review_id": review_id,
                    }
                ),
            )
        )

    async def get_general_access(self, skill_id: str) -> SkillGeneralAccessResponse:
        return SkillGeneralAccessResponse.model_validate(
            await self._client.get(f"skills/{path_id(skill_id)}/general-access")
        )

    async def update_general_access(
        self, skill_id: str, access: str, *, role: str | None = None
    ) -> SkillGeneralAccessResponse:
        return SkillGeneralAccessResponse.model_validate(
            await self._client.put(
                f"skills/{path_id(skill_id)}/general-access", json=without_none({"access": access, "role": role})
            )
        )

    async def list_teams(self, skill_id: str) -> SkillTeamsResponse:
        return SkillTeamsResponse.model_validate(await self._client.get(f"skills/{path_id(skill_id)}/teams"))

    async def set_team(self, skill_id: str, team_id: str, role: str) -> SkillTeamsResponse:
        return SkillTeamsResponse.model_validate(
            await self._client.put(f"skills/{path_id(skill_id)}/teams/{path_id(team_id)}", json={"role": role})
        )

    async def remove_team(self, skill_id: str, team_id: str) -> SkillTeamsResponse:
        return SkillTeamsResponse.model_validate(
            await self._client.delete(f"skills/{path_id(skill_id)}/teams/{path_id(team_id)}")
        )

    async def list_share_targets(self, skill_id: str) -> SkillShareTargetsResponse:
        return SkillShareTargetsResponse.model_validate(
            await self._client.get(f"skills/{path_id(skill_id)}/share-targets")
        )

    async def get_repository_edit(self, skill_id: str) -> SkillRepositoryEditResponse:
        return SkillRepositoryEditResponse.model_validate(
            await self._client.get(f"skills/{path_id(skill_id)}/repository-edit")
        )

    async def get_repository_edit_file(self, skill_id: str, filename: str, *, commit_sha: str) -> bytes:
        return await self._client.get_bytes(
            f"skills/{path_id(skill_id)}/repository-edit/files/{quote(filename)}", params={"commit_sha": commit_sha}
        )
