from __future__ import annotations

import asyncio

import respx

from gumloop import AsyncGumloop
from gumloop import Gumloop
from gumloop.types import DatabaseValue
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import request_json

QUERY_URL = f"{API_BASE}/databases/db_1/query"
ROWS_URL = f"{API_BASE}/databases/db_1/tables/leads/rows"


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
