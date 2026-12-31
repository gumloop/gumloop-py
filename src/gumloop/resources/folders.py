from __future__ import annotations

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.types import FoldersResponse


class Folders:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(self, *, type: str | None = None, team_id: str | None = None) -> FoldersResponse:
        return FoldersResponse.model_validate(self._client.get("folders", params={"type": type, "team_id": team_id}))


class AsyncFolders:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(self, *, type: str | None = None, team_id: str | None = None) -> FoldersResponse:
        return FoldersResponse.model_validate(
            await self._client.get("folders", params={"type": type, "team_id": team_id})
        )
