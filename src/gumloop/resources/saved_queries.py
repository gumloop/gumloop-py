from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Sequence
from urllib.parse import quote

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.types import DatabaseFilesResponse
from gumloop.types import DatabaseValue
from gumloop.types import SavedQueryResponse
from gumloop.types import SavedQueryWriteResponse

_WriteParams = Mapping[str, DatabaseValue] | Sequence[Mapping[str, DatabaseValue]]


def _path(kind: str, name: str) -> str:
    return f"saved_queries/{quote(name, safe='')}/{kind}"


def _body(params: Mapping[str, DatabaseValue] | None) -> dict[str, object]:
    return {"params": dict(params or {})}


def _write_body(params: _WriteParams | None) -> dict[str, object]:
    if params is None or isinstance(params, Mapping):
        return _body(params)
    return {"params": [dict(row) for row in params]}


def _files_body(result_id: str, file_ids: Sequence[str]) -> dict[str, object]:
    return {"result_id": result_id, "file_ids": list(file_ids)}


class SavedQueries:
    """The saved queries of the artifact whose script is running. Only an artifact's own scripts can call them."""

    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def query(self, name: str, params: Mapping[str, DatabaseValue] | None = None) -> SavedQueryResponse:
        """Run the artifact's saved read ``name``. ``params`` fill its ``:name`` placeholders."""
        return SavedQueryResponse.model_validate(
            self._client.post(_path("query", name), json=_body(params), scoped=False)
        )

    def write(self, name: str, params: _WriteParams | None = None) -> SavedQueryWriteResponse:
        """Run the artifact's saved insert, update or delete ``name``. ``params`` fill its ``:name`` placeholders.
        For an insert, a list of ``params`` adds a row for each, up to 1,000 a call, and adds all of them or none."""
        return SavedQueryWriteResponse.model_validate(
            self._client.post(_path("write", name), json=_write_body(params), scoped=False)
        )

    def files(self, name: str, result_id: str, file_ids: Sequence[str]) -> DatabaseFilesResponse:
        """Links to files ``file_ids``, up to 500 a call, that the saved read ``name`` returned with ``result_id``.
        An ID that read didn't return is left out."""
        return DatabaseFilesResponse.model_validate(
            self._client.post(_path("files", name), json=_files_body(result_id, file_ids), scoped=False)
        )


class AsyncSavedQueries:
    """The saved queries of the artifact whose script is running. Only an artifact's own scripts can call them."""

    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def query(self, name: str, params: Mapping[str, DatabaseValue] | None = None) -> SavedQueryResponse:
        """Run the artifact's saved read ``name``. ``params`` fill its ``:name`` placeholders."""
        return SavedQueryResponse.model_validate(
            await self._client.post(_path("query", name), json=_body(params), scoped=False)
        )

    async def write(self, name: str, params: _WriteParams | None = None) -> SavedQueryWriteResponse:
        """Run the artifact's saved insert, update or delete ``name``. ``params`` fill its ``:name`` placeholders.
        For an insert, a list of ``params`` adds a row for each, up to 1,000 a call, and adds all of them or none."""
        return SavedQueryWriteResponse.model_validate(
            await self._client.post(_path("write", name), json=_write_body(params), scoped=False)
        )

    async def files(self, name: str, result_id: str, file_ids: Sequence[str]) -> DatabaseFilesResponse:
        """Links to files ``file_ids``, up to 500 a call, that the saved read ``name`` returned with ``result_id``.
        An ID that read didn't return is left out."""
        return DatabaseFilesResponse.model_validate(
            await self._client.post(_path("files", name), json=_files_body(result_id, file_ids), scoped=False)
        )
