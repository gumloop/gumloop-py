from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Sequence
from urllib.parse import quote

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.types import DatabaseInsertResponse
from gumloop.types import DatabaseQueryResponse
from gumloop.types import DatabaseValue


def _query_path(database_id: str) -> str:
    return f"databases/{quote(database_id, safe='')}/query"


def _rows_path(database_id: str, table: str) -> str:
    return f"databases/{quote(database_id, safe='')}/tables/{quote(table, safe='')}/rows"


def _query_body(sql: str, params: Mapping[str, DatabaseValue] | None) -> dict[str, object]:
    return {"sql": sql, "params": dict(params or {})}


def _insert_body(columns: Sequence[str], rows: Sequence[Sequence[DatabaseValue]]) -> dict[str, object]:
    return {"columns": list(columns), "rows": [list(row) for row in rows]}


class Databases:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def query(
        self, database_id: str, sql: str, params: Mapping[str, DatabaseValue] | None = None
    ) -> DatabaseQueryResponse:
        """Run one SQL statement. ``params`` fill the ``:name`` placeholders in ``sql``."""
        return DatabaseQueryResponse.model_validate(
            self._client.post(_query_path(database_id), json=_query_body(sql, params), scoped=False)
        )

    def insert(
        self,
        database_id: str,
        table: str,
        columns: Sequence[str],
        rows: Sequence[Sequence[DatabaseValue]],
    ) -> DatabaseInsertResponse:
        """Insert ``rows``, each listing its values in the order of ``columns``.
        Every row lands or none does."""
        return DatabaseInsertResponse.model_validate(
            self._client.post(_rows_path(database_id, table), json=_insert_body(columns, rows), scoped=False)
        )


class AsyncDatabases:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def query(
        self, database_id: str, sql: str, params: Mapping[str, DatabaseValue] | None = None
    ) -> DatabaseQueryResponse:
        """Run one SQL statement. ``params`` fill the ``:name`` placeholders in ``sql``."""
        return DatabaseQueryResponse.model_validate(
            await self._client.post(_query_path(database_id), json=_query_body(sql, params), scoped=False)
        )

    async def insert(
        self,
        database_id: str,
        table: str,
        columns: Sequence[str],
        rows: Sequence[Sequence[DatabaseValue]],
    ) -> DatabaseInsertResponse:
        """Insert ``rows``, each listing its values in the order of ``columns``.
        Every row lands or none does."""
        return DatabaseInsertResponse.model_validate(
            await self._client.post(_rows_path(database_id, table), json=_insert_body(columns, rows), scoped=False)
        )
