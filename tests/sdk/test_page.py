from __future__ import annotations

import asyncio

import respx

from gumloop import AsyncGumloop
from gumloop import Gumloop
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import request_json


@respx.mock
def test_query_runs_the_saved_read_with_its_params(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/page/query/find_lead").respond(
        200, json={"columns": ["name"], "rows": [["Acme"]], "truncated": False}
    )

    result = client.page.query("find_lead", {"stage": "won"})

    assert request_json(route.calls[0].request) == {"params": {"stage": "won"}}
    assert (result.columns, result.rows) == (["name"], [["Acme"]])


@respx.mock
def test_write_ignores_the_client_team_and_reports_changed_rows() -> None:
    route = respx.post(f"{API_BASE}/page/write/close_lead").respond(200, json={"rows_changed": 2})

    result = Gumloop(access_token="token", team_id="team_1").page.write("close_lead", {"lead_id": 7})

    assert "team_id" not in route.calls[0].request.url.params
    assert (result.rows_changed, result.rows_inserted) == (2, None)


@respx.mock
def test_a_name_cannot_change_the_path(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/page/query/a%2F..%2Fb").respond(
        200, json={"columns": [], "rows": [], "truncated": False}
    )

    client.page.query("a/../b")

    assert route.called


@respx.mock
def test_async_client_writes(async_client: AsyncGumloop) -> None:
    route = respx.post(f"{API_BASE}/page/write/add_lead").respond(200, json={"rows_inserted": 1})

    result = asyncio.run(async_client.page.write("add_lead", {"name": "Acme"}))

    assert (request_json(route.calls[0].request), result.rows_inserted) == ({"params": {"name": "Acme"}}, 1)
