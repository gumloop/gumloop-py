from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
import respx

from gumloop import AsyncGumloop
from gumloop import Gumloop
from gumloop.errors import GumloopError
from gumloop.types import DatabaseValue
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import request_json

QUERY_URL = f"{API_BASE}/databases/db_1/query"
ROWS_URL = f"{API_BASE}/databases/db_1/tables/leads/rows"
CHUNKS_URL = f"{API_BASE}/databases/db_1/files/chunks"
FILES_URL = f"{API_BASE}/databases/db_1/files"
LOOKUP_URL = f"{API_BASE}/databases/db_1/files/lookup"
FILE_JSON = {
    "file_id": "file_1",
    "name": "contract.pdf",
    "content_type": "application/pdf",
    "size_bytes": 4,
    "url": "https://storage.googleapis.com/signed/contract.pdf",
}
TEN_MB = 10 * 1024 * 1024


@respx.mock
def test_query_sends_sql_and_params_and_keeps_value_types(client: Gumloop) -> None:
    route = respx.post(QUERY_URL).respond(
        200,
        json={"columns": ["name", "won", "score"], "rows": [["Acme", True, 1], [None, False, 2.5]], "truncated": True},
    )

    result = client.databases.query("db_1", "SELECT * FROM leads WHERE stage = :stage", params={"stage": "won"})

    assert request_json(route.calls[0].request) == {
        "sql": "SELECT * FROM leads WHERE stage = :stage",
        "params": {"stage": "won"},
    }
    assert result.columns == ["name", "won", "score"]
    assert result.rows == [["Acme", True, 1], [None, False, 2.5]]
    assert result.rows[0][1] is True
    assert result.truncated is True


@respx.mock
def test_insert_sends_columns_once_and_rows_as_lists(client: Gumloop) -> None:
    route = respx.post(ROWS_URL).respond(200, json={"rows_inserted": 2})

    result = client.databases.insert("db_1", "leads", ("name", "stage"), [("Acme", "won"), ("Globex", None)])

    assert request_json(route.calls[0].request) == {
        "columns": ["name", "stage"],
        "rows": [["Acme", "won"], ["Globex", None]],
    }
    assert result.rows_inserted == 2


@respx.mock
def test_database_calls_ignore_the_client_team() -> None:
    route = respx.post(QUERY_URL).respond(200, json={"columns": [], "rows": [], "truncated": False})

    Gumloop(access_token="token", team_id="team_1").databases.query("db_1", "SELECT 1")

    assert "team_id" not in route.calls[0].request.url.params
    assert request_json(route.calls[0].request)["params"] == {}


@respx.mock
def test_ids_and_table_names_cannot_change_the_path(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/databases/a%2F..%2Fb/tables/x%3Fy/rows").respond(200, json={"rows_inserted": 1})

    client.databases.insert("a/../b", "x?y", ["name"], [["Acme"]])

    assert route.called


@respx.mock
def test_async_client_queries_and_inserts(async_client: AsyncGumloop) -> None:
    query_route = respx.post(QUERY_URL).respond(200, json={"columns": ["n"], "rows": [[3]], "truncated": False})
    rows_route = respx.post(ROWS_URL).respond(200, json={"rows_inserted": 1})

    async def run() -> tuple[DatabaseValue, int]:
        queried = await async_client.databases.query("db_1", "SELECT count(*) AS n FROM leads")
        inserted = await async_client.databases.insert("db_1", "leads", ["name"], [["Acme"]])
        return queried.rows[0][0], inserted.rows_inserted

    assert asyncio.run(run()) == (3, 1)
    assert request_json(query_route.calls[0].request) == {"sql": "SELECT count(*) AS n FROM leads", "params": {}}
    assert request_json(rows_route.calls[0].request) == {"columns": ["name"], "rows": [["Acme"]]}


@respx.mock
def test_upload_file_sends_pieces_in_order_then_finishes_with_the_file_name(client: Gumloop, tmp_path: Path) -> None:
    path = tmp_path / "contract.pdf"
    path.write_bytes(b"a" * TEN_MB + b"end")
    chunks_route = respx.post(url__startswith=CHUNKS_URL).respond(200, json={"upload_id": "up_1"})
    finish_route = respx.post(FILES_URL).respond(200, json=FILE_JSON)

    result = client.databases.upload_file("db_1", path)

    sent = [(dict(call.request.url.params), len(call.request.content)) for call in chunks_route.calls]
    assert sent == [({"index": "0"}, TEN_MB), ({"index": "1", "upload_id": "up_1"}, 3)]
    assert request_json(finish_route.calls[0].request) == {
        "upload_id": "up_1",
        "total_chunks": 2,
        "name": "contract.pdf",
    }
    assert result.file_id == "file_1"


@respx.mock
def test_upload_file_takes_bytes_under_the_given_name(client: Gumloop) -> None:
    chunks_route = respx.post(url__startswith=CHUNKS_URL).respond(200, json={"upload_id": "up_1"})
    finish_route = respx.post(FILES_URL).respond(200, json=FILE_JSON)

    client.databases.upload_file("db_1", b"%PDF", name="contract.pdf")

    assert [call.request.content for call in chunks_route.calls] == [b"%PDF"]
    assert request_json(finish_route.calls[0].request) == {
        "upload_id": "up_1",
        "total_chunks": 1,
        "name": "contract.pdf",
    }


@respx.mock
def test_upload_file_refuses_unnamed_bytes_and_files_over_100_mb_before_sending(
    client: Gumloop, tmp_path: Path
) -> None:
    chunks_route = respx.post(url__startswith=CHUNKS_URL).respond(200, json={"upload_id": "up_1"})
    too_large = tmp_path / "huge.bin"
    with too_large.open("wb") as file:
        file.truncate(10 * TEN_MB + 1)

    with pytest.raises(GumloopError):
        client.databases.upload_file("db_1", b"%PDF")  # type: ignore[call-overload]
    with pytest.raises(GumloopError):
        client.databases.upload_file("db_1", too_large)

    assert not chunks_route.called


@respx.mock
def test_files_posts_the_ids_and_ignores_the_client_team() -> None:
    route = respx.post(LOOKUP_URL).respond(200, json={"files": [FILE_JSON]})

    result = Gumloop(access_token="token", team_id="team_1").databases.files("db_1", ("file_1", "file_gone"))

    assert request_json(route.calls[0].request) == {"file_ids": ["file_1", "file_gone"]}
    assert "team_id" not in route.calls[0].request.url.params
    assert [file.url for file in result.files] == [FILE_JSON["url"]]


@respx.mock
def test_async_client_uploads_and_looks_up_files(async_client: AsyncGumloop) -> None:
    respx.post(url__startswith=CHUNKS_URL).respond(200, json={"upload_id": "up_1"})
    finish_route = respx.post(FILES_URL).respond(200, json=FILE_JSON)
    lookup_route = respx.post(LOOKUP_URL).respond(200, json={"files": [FILE_JSON]})

    async def run() -> tuple[str, str]:
        uploaded = await async_client.databases.upload_file("db_1", b"%PDF", name="contract.pdf")
        looked_up = await async_client.databases.files("db_1", [uploaded.file_id])
        return uploaded.file_id, looked_up.files[0].name

    assert asyncio.run(run()) == ("file_1", "contract.pdf")
    assert request_json(finish_route.calls[0].request)["total_chunks"] == 1
    assert request_json(lookup_route.calls[0].request) == {"file_ids": ["file_1"]}
