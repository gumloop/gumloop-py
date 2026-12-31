from __future__ import annotations

import asyncio
import inspect
import json
from collections.abc import Callable
from typing import Any

import httpx

from gumloop import AsyncGumloop
from gumloop import Gumloop

API_BASE = "https://api.gumloop.com/api/v1"
OAUTH_BASE = "https://api.gumloop.com"


def auth_header(request: httpx.Request) -> str:
    return request.headers["Authorization"]


def request_json(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content)


def call_client(operation: Callable[[Any], Any], *, asynchronous: bool) -> Any:
    if not asynchronous:
        return operation(Gumloop(access_token="token"))

    async def run() -> Any:
        async with AsyncGumloop(access_token="token") as client:
            result = operation(client)
            return await result if inspect.isawaitable(result) else result

    return asyncio.run(run())
