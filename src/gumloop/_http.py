from __future__ import annotations

import logging
import os
import platform
from collections.abc import AsyncIterator
from collections.abc import Iterator
from collections.abc import Mapping
from typing import Any
from typing import TypeVar

import httpx
from httpx_sse import EventSource
from httpx_sse import ServerSentEvent
from pydantic import BaseModel
from pydantic import ValidationError

from gumloop._auth import auth_headers
from gumloop._version import __version__
from gumloop.errors import to_api_error
from gumloop.types import StreamEvent

logger = logging.getLogger(__name__)

CLIENT_PRODUCT = "gumloop-python"


def user_agent() -> str:
    return f"{CLIENT_PRODUCT}/{__version__} Python/{platform.python_version()} {platform.system()}"


def _inject_trace_context(request: httpx.Request) -> None:
    """Request event hook: attach W3C trace context when the host sets TRACEPARENT.

    Read per request: sandbox runtimes rotate env between calls. setdefault so
    an explicitly provided header wins.
    """
    traceparent = os.environ.get("TRACEPARENT")
    if not traceparent:
        return
    request.headers.setdefault("traceparent", traceparent)
    tracestate = os.environ.get("TRACESTATE")
    if tracestate:
        request.headers.setdefault("tracestate", tracestate)


async def _inject_trace_context_async(request: httpx.Request) -> None:
    _inject_trace_context(request)


_TRACE_EVENT_HOOKS = {"request": [_inject_trace_context]}
_ASYNC_TRACE_EVENT_HOOKS = {"request": [_inject_trace_context_async]}

_DONE_SENTINEL = "[DONE]"
_T = TypeVar("_T", bound=BaseModel)


class ResponseSizeExceededError(Exception):
    """Raised when a streamed response body exceeds the caller's byte limit."""


UploadFile = tuple[str, bytes | str] | tuple[str, bytes | str, str]


def multipart_files(files: Mapping[str, bytes | str] | list[UploadFile]) -> list[tuple[str, Any]]:
    """``(filename, content[, media_type])`` items or a ``{filename: content}`` map as the ``files`` multipart field."""
    items = files.items() if isinstance(files, Mapping) else files
    multipart = []
    for item in items:
        filename, content, *rest = item
        media_type = rest[0] if rest else "application/octet-stream"
        multipart.append(("files", (filename, content, media_type)))
    return multipart


def _omit_none_params(params: Mapping[str, Any] | None) -> dict[str, Any] | None:
    # Backend treats absent ``?foo`` and ``?foo=`` as different signals
    # ("not provided" vs "empty string"); drop None values so the wire URL
    # matches the caller's intent.
    if params is None:
        return None
    return {k: v for k, v in params.items() if v is not None}


def _decode_sse(event: ServerSentEvent) -> StreamEvent:
    try:
        decoded: Any = event.json() if event.data else {}
    except ValueError:
        decoded = {"data": event.data}
    if not isinstance(decoded, dict):
        decoded = {"data": decoded}
    # Per the SSE spec ``event:`` defaults to "message", which carries no
    # signal — only surface non-default names, and never clobber a "type"
    # the JSON payload already set.
    if event.event and event.event != "message" and "type" not in decoded:
        decoded["type"] = event.event
    return StreamEvent.model_validate(decoded)


class HttpClient:
    """Sync transport for the Gumloop API. Owns the ``httpx.Client``
    lifecycle, auth header injection, URL composition, error mapping, and
    SSE parsing. Resources call through this — they never touch httpx
    directly."""

    def __init__(
        self,
        *,
        base_url: str,
        stream_base_url: str,
        access_token: str | None,
        user_id: str | None,
        team_id: str | None = None,
        timeout: float,
        stream_timeout: float | None,
        default_headers: Mapping[str, str] | None = None,
    ) -> None:
        self.access_token = access_token
        self.user_id = user_id
        self.team_id = team_id
        self._stream_base_url = stream_base_url.rstrip("/")
        self._stream_timeout = stream_timeout
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            event_hooks=_TRACE_EVENT_HOOKS,
            headers={"User-Agent": user_agent(), **(default_headers or {})},
        )

    def _scoped_params(self, params: dict[str, Any] | None) -> dict[str, Any] | None:
        # Team keys are validated against ``team_id``, so it rides on every request.
        if not self.team_id:
            return params
        merged = dict(params or {})
        merged.setdefault("team_id", self.team_id)
        return merged

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def get(self, path: str, *, params: Mapping[str, Any] | None = None, scoped: bool = True) -> Any:
        return self._request("GET", path, params=_omit_none_params(params), scoped=scoped)

    def get_bytes(self, path: str, *, params: Mapping[str, Any] | None = None) -> bytes:
        response = self._client.get(
            path,
            headers=auth_headers(self.access_token, self.user_id),
            params=self._scoped_params(_omit_none_params(params)),
        )
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.content

    def post(
        self,
        path: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        scoped: bool = True,
        data: Mapping[str, Any] | None = None,
        files: list[tuple[str, Any]] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> Any:
        return self._request(
            "POST",
            path,
            json=json,
            params=_omit_none_params(params),
            scoped=scoped,
            data=_omit_none_params(data),
            files=files,
            extra_headers=extra_headers,
        )

    def post_content(
        self, path: str, *, content: bytes, params: Mapping[str, Any] | None = None, scoped: bool = True
    ) -> Any:
        return self._request(
            "POST",
            path,
            content=content,
            params=_omit_none_params(params),
            scoped=scoped,
            extra_headers={"Content-Type": "application/octet-stream"},
        )

    def patch(
        self,
        path: str,
        *,
        json: Any = None,
        scoped: bool = True,
        data: Mapping[str, Any] | None = None,
        files: list[tuple[str, Any]] | None = None,
    ) -> Any:
        return self._request("PATCH", path, json=json, data=_omit_none_params(data), files=files, scoped=scoped)

    def put(self, path: str, *, json: Any = None, params: Mapping[str, Any] | None = None) -> Any:
        return self._request("PUT", path, json=json, params=_omit_none_params(params))

    def delete(self, path: str, *, params: Mapping[str, Any] | None = None, scoped: bool = True) -> Any:
        return self._request("DELETE", path, params=_omit_none_params(params), scoped=scoped)

    def post_bytes(
        self,
        path: str,
        *,
        json: Any = None,
        extra_headers: Mapping[str, str] | None = None,
        max_bytes: int,
    ) -> tuple[bytes, httpx.Headers]:
        headers = auth_headers(self.access_token, self.user_id)
        headers["Content-Type"] = "application/json"
        if extra_headers:
            headers.update(extra_headers)
        with self._client.stream("POST", path, headers=headers, json=json) as response:
            if response.status_code >= 400:
                response.read()
                raise to_api_error(response)
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > max_bytes:
                    raise ResponseSizeExceededError(f"response body exceeds {max_bytes} bytes")
                chunks.append(chunk)
            return b"".join(chunks), response.headers

    def get_from_stream_host(self, path: str, *, params: Mapping[str, Any] | None = None) -> Any:
        headers = auth_headers(self.access_token, self.user_id)
        response = self._client.get(
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            params=_omit_none_params(params),
        )
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.json() if response.content else None

    def post_to_stream_host(self, path: str, *, json: Any = None) -> Any:
        # Endpoints whose streaming variant lives on the stream host (e.g. chat
        # completions) must accept their unary counterparts at the same host —
        # the api host has no handler for them.
        headers = auth_headers(self.access_token, self.user_id)
        headers["Content-Type"] = "application/json"
        response = self._client.post(
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            timeout=self._stream_timeout,
            json=json,
        )
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.json() if response.content else None

    def stream(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> Iterator[StreamEvent]:
        headers = {**auth_headers(self.access_token, self.user_id), "Accept": "text/event-stream"}
        if extra_headers:
            headers.update(extra_headers)
        with self._client.stream(
            method,
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            timeout=self._stream_timeout,
            json=json,
            params=_omit_none_params(params),
        ) as response:
            if response.status_code >= 400:
                response.read()
                raise to_api_error(response)
            for event in EventSource(response).iter_sse():
                yield _decode_sse(event)

    def stream_typed(
        self,
        method: str,
        path: str,
        response_model: type[_T],
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
    ) -> Iterator[_T]:
        # Skips the StreamEvent envelope and honors OpenRouter's `data: [DONE]`
        # terminator. Unparseable events (keep-alives, comments) are skipped.
        headers = {**auth_headers(self.access_token, self.user_id), "Accept": "text/event-stream"}
        with self._client.stream(
            method,
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            timeout=self._stream_timeout,
            json=json,
            params=_omit_none_params(params),
        ) as response:
            if response.status_code >= 400:
                response.read()
                raise to_api_error(response)
            for event in EventSource(response).iter_sse():
                if event.data == _DONE_SENTINEL:
                    return
                if not event.data:
                    continue
                try:
                    yield response_model.model_validate_json(event.data)
                except ValidationError:
                    # Server-side mid-stream error frames or schema-drift events
                    # land here.
                    logger.debug("dropped non-%s SSE: %s", response_model.__name__, event.data)
                    continue

    def _request(
        self,
        method: str,
        path: str,
        *,
        extra_headers: Mapping[str, str] | None = None,
        scoped: bool = True,
        **kwargs: Any,
    ) -> Any:
        # Headers are rebuilt per request so ``access_token`` / ``user_id``
        # can be rotated on a live client without reconstructing it.
        headers = auth_headers(self.access_token, self.user_id)
        if not kwargs.get("files"):
            headers["Content-Type"] = "application/json"
        if extra_headers:
            headers.update(extra_headers)
        kwargs["params"] = self._scoped_params(kwargs.get("params")) if scoped else kwargs.get("params")
        response = self._client.request(method, path, headers=headers, **kwargs)
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.json() if response.content else None


class AsyncHttpClient:
    """Async mirror of :class:`HttpClient`."""

    def __init__(
        self,
        *,
        base_url: str,
        stream_base_url: str,
        access_token: str | None,
        user_id: str | None,
        team_id: str | None = None,
        timeout: float,
        stream_timeout: float | None,
        default_headers: Mapping[str, str] | None = None,
    ) -> None:
        self.access_token = access_token
        self.user_id = user_id
        self.team_id = team_id
        self._stream_base_url = stream_base_url.rstrip("/")
        self._stream_timeout = stream_timeout
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            event_hooks=_ASYNC_TRACE_EVENT_HOOKS,
            headers={"User-Agent": user_agent(), **(default_headers or {})},
        )

    def _scoped_params(self, params: dict[str, Any] | None) -> dict[str, Any] | None:
        # Team keys are validated against ``team_id``, so it rides on every request.
        if not self.team_id:
            return params
        merged = dict(params or {})
        merged.setdefault("team_id", self.team_id)
        return merged

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> AsyncHttpClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    async def get(self, path: str, *, params: Mapping[str, Any] | None = None, scoped: bool = True) -> Any:
        return await self._request("GET", path, params=_omit_none_params(params), scoped=scoped)

    async def get_bytes(self, path: str, *, params: Mapping[str, Any] | None = None) -> bytes:
        response = await self._client.get(
            path,
            headers=auth_headers(self.access_token, self.user_id),
            params=self._scoped_params(_omit_none_params(params)),
        )
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.content

    async def post(
        self,
        path: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        scoped: bool = True,
        data: Mapping[str, Any] | None = None,
        files: list[tuple[str, Any]] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> Any:
        return await self._request(
            "POST",
            path,
            json=json,
            params=_omit_none_params(params),
            scoped=scoped,
            data=_omit_none_params(data),
            files=files,
            extra_headers=extra_headers,
        )

    async def post_content(
        self, path: str, *, content: bytes, params: Mapping[str, Any] | None = None, scoped: bool = True
    ) -> Any:
        return await self._request(
            "POST",
            path,
            content=content,
            params=_omit_none_params(params),
            scoped=scoped,
            extra_headers={"Content-Type": "application/octet-stream"},
        )

    async def patch(
        self,
        path: str,
        *,
        json: Any = None,
        scoped: bool = True,
        data: Mapping[str, Any] | None = None,
        files: list[tuple[str, Any]] | None = None,
    ) -> Any:
        return await self._request("PATCH", path, json=json, data=_omit_none_params(data), files=files, scoped=scoped)

    async def put(self, path: str, *, json: Any = None, params: Mapping[str, Any] | None = None) -> Any:
        return await self._request("PUT", path, json=json, params=_omit_none_params(params))

    async def delete(self, path: str, *, params: Mapping[str, Any] | None = None, scoped: bool = True) -> Any:
        return await self._request("DELETE", path, params=_omit_none_params(params), scoped=scoped)

    async def get_from_stream_host(self, path: str, *, params: Mapping[str, Any] | None = None) -> Any:
        headers = auth_headers(self.access_token, self.user_id)
        response = await self._client.get(
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            params=_omit_none_params(params),
        )
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.json() if response.content else None

    async def post_to_stream_host(self, path: str, *, json: Any = None) -> Any:
        headers = auth_headers(self.access_token, self.user_id)
        headers["Content-Type"] = "application/json"
        response = await self._client.post(
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            timeout=self._stream_timeout,
            json=json,
        )
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.json() if response.content else None

    async def stream(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> AsyncIterator[StreamEvent]:
        headers = {**auth_headers(self.access_token, self.user_id), "Accept": "text/event-stream"}
        if extra_headers:
            headers.update(extra_headers)
        async with self._client.stream(
            method,
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            timeout=self._stream_timeout,
            json=json,
            params=_omit_none_params(params),
        ) as response:
            if response.status_code >= 400:
                await response.aread()
                raise to_api_error(response)
            async for event in EventSource(response).aiter_sse():
                yield _decode_sse(event)

    async def stream_typed(
        self,
        method: str,
        path: str,
        response_model: type[_T],
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
    ) -> AsyncIterator[_T]:
        headers = {**auth_headers(self.access_token, self.user_id), "Accept": "text/event-stream"}
        async with self._client.stream(
            method,
            f"{self._stream_base_url}/{path.lstrip('/')}",
            headers=headers,
            timeout=self._stream_timeout,
            json=json,
            params=_omit_none_params(params),
        ) as response:
            if response.status_code >= 400:
                await response.aread()
                raise to_api_error(response)
            async for event in EventSource(response).aiter_sse():
                if event.data == _DONE_SENTINEL:
                    return
                if not event.data:
                    continue
                try:
                    yield response_model.model_validate_json(event.data)
                except ValidationError:
                    # Server-side mid-stream error frames or schema-drift events
                    # land here.
                    logger.debug("dropped non-%s SSE: %s", response_model.__name__, event.data)
                    continue

    async def _request(
        self,
        method: str,
        path: str,
        *,
        extra_headers: Mapping[str, str] | None = None,
        scoped: bool = True,
        **kwargs: Any,
    ) -> Any:
        headers = auth_headers(self.access_token, self.user_id)
        if not kwargs.get("files"):
            headers["Content-Type"] = "application/json"
        if extra_headers:
            headers.update(extra_headers)
        kwargs["params"] = self._scoped_params(kwargs.get("params")) if scoped else kwargs.get("params")
        response = await self._client.request(method, path, headers=headers, **kwargs)
        if response.status_code >= 400:
            raise to_api_error(response)
        return response.json() if response.content else None
