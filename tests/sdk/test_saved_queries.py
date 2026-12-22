from __future__ import annotations

import asyncio

import pytest
import respx

from gumloop import APIStatusError
from gumloop import AsyncGumloop
from gumloop import Gumloop
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import request_json


@respx.mock
def test_query_runs_the_saved_read_with_its_params(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/find_lead/query").respond(
        200, json={"columns": ["name"], "rows": [["Acme"]], "truncated": False}
    )

    result = client.saved_queries.query("find_lead", {"stage": "won"})

    assert request_json(route.calls[0].request) == {"params": {"stage": "won"}}
    assert (result.columns, result.rows) == (["name"], [["Acme"]])


@respx.mock
def test_write_ignores_the_client_team_and_reports_changed_rows() -> None:
    route = respx.post(f"{API_BASE}/saved_queries/close_lead/write").respond(200, json={"rows_changed": 2})

    result = Gumloop(access_token="token", team_id="team_1").saved_queries.write("close_lead", {"lead_id": 7})

    assert "team_id" not in route.calls[0].request.url.params
    assert (result.rows_changed, result.rows_inserted) == (2, None)


@respx.mock
def test_a_name_cannot_change_the_path(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/a%2F..%2Fb/query").respond(
        200, json={"columns": [], "rows": [], "truncated": False}
    )

    client.saved_queries.query("a/../b")

    assert route.called


@respx.mock
def test_query_returns_the_result_id_its_files_are_looked_up_with(client: Gumloop) -> None:
    respx.post(f"{API_BASE}/saved_queries/find_contracts/query").respond(
        200, json={"columns": ["signed_copy"], "rows": [["file_1"]], "truncated": False, "result_id": "result_1"}
    )

    result = client.saved_queries.query("find_contracts")

    assert result.result_id == "result_1"


@respx.mock
def test_files_looks_up_ids_with_the_result_id_of_the_read(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/find_lead/files").respond(
        200,
        json={
            "files": [
                {
                    "file_id": "file_1",
                    "name": "contract.pdf",
                    "content_type": None,
                    "size_bytes": 4,
                    "url": "https://storage.googleapis.com/signed/contract.pdf",
                }
            ]
        },
    )

    result = client.saved_queries.files("find_lead", "result_1", ["file_1", "file_gone"])

    assert request_json(route.calls[0].request) == {"result_id": "result_1", "file_ids": ["file_1", "file_gone"]}
    assert [(file.file_id, file.content_type) for file in result.files] == [("file_1", None)]


@respx.mock
def test_async_client_writes(async_client: AsyncGumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/add_lead/write").respond(200, json={"rows_inserted": 1})

    result = asyncio.run(async_client.saved_queries.write("add_lead", {"name": "Acme"}))

    assert (request_json(route.calls[0].request), result.rows_inserted) == ({"params": {"name": "Acme"}}, 1)


@respx.mock
def test_write_sends_a_list_as_one_call(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/add_lead/write").respond(200, json={"rows_inserted": 2})

    result = client.saved_queries.write("add_lead", [{"name": "Acme"}, {"name": "Globex"}])

    assert request_json(route.calls[0].request) == {"params": [{"name": "Acme"}, {"name": "Globex"}]}
    assert result.rows_inserted == 2


@respx.mock
def test_an_empty_list_is_not_sent_as_a_row_without_params(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/add_lead/write").respond(400, json={})

    with pytest.raises(APIStatusError):
        client.saved_queries.write("add_lead", [])

    assert request_json(route.calls[0].request) == {"params": []}


@respx.mock
def test_async_client_writes_a_list(async_client: AsyncGumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/add_lead/write").respond(200, json={"rows_inserted": 2})

    asyncio.run(async_client.saved_queries.write("add_lead", [{"name": "Acme"}, {"name": "Globex"}]))

    assert request_json(route.calls[0].request) == {"params": [{"name": "Acme"}, {"name": "Globex"}]}


@respx.mock
def test_async_client_looks_up_files_with_the_result_id(async_client: AsyncGumloop) -> None:
    route = respx.post(f"{API_BASE}/saved_queries/find_lead/files").respond(200, json={"files": []})

    asyncio.run(async_client.saved_queries.files("find_lead", "result_1", ["file_1"]))

    assert request_json(route.calls[0].request) == {"result_id": "result_1", "file_ids": ["file_1"]}
