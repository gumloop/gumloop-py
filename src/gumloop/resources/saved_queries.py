from __future__ import annotations

from collections.abc import Mapping, Sequence
from urllib.parse import quote

from gumloop._http import AsyncHttpClient, HttpClient
from gumloop.types import DatabaseQueryResponse, DatabaseValue, SavedQueryWriteResponse

_WriteParams = Mapping[str, DatabaseValue] | Sequence[Mapping[str, DatabaseValue]]


def _path(kind: str, name: str) -> str:
    return f"saved_queries/{quote(name, safe='')}/{kind}"


def _body(params: Mapping[str, DatabaseValue] | None) -> dict[str, object]:
    return {"params": dict(params or {})}


def _write_body(params: _WriteParams | None) -> dict[str, object]:
    if params is None or isinstance(params, Mapping):
        return _body(params)
    return {"params": [dict(row) for row in params]}


class SavedQueries:
    """The saved queries of the artifact whose script is running. Only an artifact's own scripts can call them."""

    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def query(
        self, name: str, params: Mapping[str, DatabaseValue] | None = None
    ) -> DatabaseQueryResponse:
        """Run the artifact's saved read ``name``. ``params`` fill its ``:name`` placeholders."""
        return DatabaseQueryResponse.model_validate(
            self._client.post(_path("query", name), json=_body(params), scoped=False)
        )

    def write(
        self, name: str, params: _WriteParams | None = None
    ) -> SavedQueryWriteResponse:
        """Run the artifact's saved insert, update or delete ``name``. ``params`` fill its ``:name`` placeholders.
        For an insert, a list of ``params`` adds a row for each, up to 1,000 a call, and adds all of them or none."""
        return SavedQueryWriteResponse.model_validate(
            self._client.post(
                _path("write", name), json=_write_body(params), scoped=False
            )
        )


class AsyncSavedQueries:
    """The saved queries of the artifact whose script is running. Only an artifact's own scripts can call them."""

    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def query(
        self, name: str, params: Mapping[str, DatabaseValue] | None = None
    ) -> DatabaseQueryResponse:
        """Run the artifact's saved read ``name``. ``params`` fill its ``:name`` placeholders."""
        return DatabaseQueryResponse.model_validate(
            await self._client.post(
                _path("query", name), json=_body(params), scoped=False
            )
        )

    async def write(
        self, name: str, params: _WriteParams | None = None
    ) -> SavedQueryWriteResponse:
        """Run the artifact's saved insert, update or delete ``name``. ``params`` fill its ``:name`` placeholders.
        For an insert, a list of ``params`` adds a row for each, up to 1,000 a call, and adds all of them or none."""
        return SavedQueryWriteResponse.model_validate(
            await self._client.post(
                _path("write", name), json=_write_body(params), scoped=False
            )
        )
