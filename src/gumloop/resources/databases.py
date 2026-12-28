from __future__ import annotations

import os
from collections.abc import Iterator
from collections.abc import Mapping
from collections.abc import Sequence
from pathlib import Path
from typing import overload
from urllib.parse import quote

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.errors import GumloopError
from gumloop.types import DatabaseFile
from gumloop.types import DatabaseFilesResponse
from gumloop.types import DatabaseInsertResponse
from gumloop.types import DatabaseQueryResponse
from gumloop.types import DatabaseValue

# The backend takes a file in at most 10 pieces of at most 10 MB.
_FILE_PIECE_BYTES = 10 * 1024 * 1024
_MAX_FILE_PIECES = 10
_MAX_FILE_BYTES = _FILE_PIECE_BYTES * _MAX_FILE_PIECES


def _query_path(database_id: str) -> str:
    return f"databases/{quote(database_id, safe='')}/query"


def _rows_path(database_id: str, table: str) -> str:
    return f"databases/{quote(database_id, safe='')}/tables/{quote(table, safe='')}/rows"


def _files_path(database_id: str, action: str | None = None) -> str:
    path = f"databases/{quote(database_id, safe='')}/files"
    return f"{path}/{action}" if action else path


def _query_body(sql: str, params: Mapping[str, DatabaseValue] | None) -> dict[str, object]:
    return {"sql": sql, "params": dict(params or {})}


def _insert_body(columns: Sequence[str], rows: Sequence[Sequence[DatabaseValue]]) -> dict[str, object]:
    return {"columns": list(columns), "rows": [list(row) for row in rows]}


def _lookup_body(file_ids: Sequence[str]) -> dict[str, object]:
    return {"file_ids": list(file_ids)}


def _upload_name(file: str | os.PathLike[str] | bytes, name: str | None) -> str:
    if name:
        return name
    if isinstance(file, bytes):
        raise GumloopError("Pass name when uploading bytes.")
    return Path(file).name


def _read_file_pieces(file: str | os.PathLike[str] | bytes) -> Iterator[bytes]:
    """Always yields at least one piece, so an empty file uploads as one empty piece."""
    size = len(file) if isinstance(file, bytes) else Path(file).stat().st_size
    if size > _MAX_FILE_BYTES:
        raise GumloopError(f"A database file can be up to {_MAX_FILE_BYTES // (1024 * 1024)} MB.")
    if isinstance(file, bytes):
        for start in range(0, max(size, 1), _FILE_PIECE_BYTES):
            yield file[start : start + _FILE_PIECE_BYTES]
        return
    with Path(file).open("rb") as opened:
        piece = opened.read(_FILE_PIECE_BYTES)
        while True:
            yield piece
            piece = opened.read(_FILE_PIECE_BYTES)
            if not piece:
                return


def _finish_upload_body(upload_id: str, total_chunks: int, name: str) -> dict[str, object]:
    return {"upload_id": upload_id, "total_chunks": total_chunks, "name": name}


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

    @overload
    def upload_file(
        self, database_id: str, file: str | os.PathLike[str], *, name: str | None = None
    ) -> DatabaseFile: ...

    @overload
    def upload_file(self, database_id: str, file: bytes, *, name: str) -> DatabaseFile: ...

    def upload_file(
        self, database_id: str, file: str | os.PathLike[str] | bytes, *, name: str | None = None
    ) -> DatabaseFile:
        """Upload a file of up to 100 MB from a path or bytes. A file column takes its ``file_id``.
        ``name`` defaults to the path's file name and is required for bytes."""
        file_name = _upload_name(file, name)
        upload_id = ""
        total_chunks = 0
        for index, piece in enumerate(_read_file_pieces(file)):
            response = self._client.post_content(
                _files_path(database_id, "chunks"),
                content=piece,
                params={"index": index, "upload_id": upload_id or None},
                scoped=False,
            )
            upload_id = response["upload_id"]
            total_chunks = index + 1
        body = _finish_upload_body(upload_id, total_chunks, file_name)
        return DatabaseFile.model_validate(self._client.post(_files_path(database_id), json=body, scoped=False))

    def files(self, database_id: str, file_ids: Sequence[str]) -> DatabaseFilesResponse:
        """Links to the database's files ``file_ids``, up to 500 a call."""
        return DatabaseFilesResponse.model_validate(
            self._client.post(_files_path(database_id, "lookup"), json=_lookup_body(file_ids), scoped=False)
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

    @overload
    async def upload_file(
        self, database_id: str, file: str | os.PathLike[str], *, name: str | None = None
    ) -> DatabaseFile: ...

    @overload
    async def upload_file(self, database_id: str, file: bytes, *, name: str) -> DatabaseFile: ...

    async def upload_file(
        self, database_id: str, file: str | os.PathLike[str] | bytes, *, name: str | None = None
    ) -> DatabaseFile:
        """Upload a file of up to 100 MB from a path or bytes. A file column takes its ``file_id``.
        ``name`` defaults to the path's file name and is required for bytes."""
        file_name = _upload_name(file, name)
        upload_id = ""
        total_chunks = 0
        for index, piece in enumerate(_read_file_pieces(file)):
            response = await self._client.post_content(
                _files_path(database_id, "chunks"),
                content=piece,
                params={"index": index, "upload_id": upload_id or None},
                scoped=False,
            )
            upload_id = response["upload_id"]
            total_chunks = index + 1
        body = _finish_upload_body(upload_id, total_chunks, file_name)
        return DatabaseFile.model_validate(await self._client.post(_files_path(database_id), json=body, scoped=False))

    async def files(self, database_id: str, file_ids: Sequence[str]) -> DatabaseFilesResponse:
        """Links to the database's files ``file_ids``, up to 500 a call."""
        return DatabaseFilesResponse.model_validate(
            await self._client.post(_files_path(database_id, "lookup"), json=_lookup_body(file_ids), scoped=False)
        )
