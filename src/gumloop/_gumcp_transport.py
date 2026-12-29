"""Direct guMCP transport for sandbox ``mcp.execute`` calls.

When ``GUMCP_ACCESS_TOKEN`` and ``GUMCP_BASE_URL`` are set (artifact / agent
sandboxes), tool calls go through a long-lived ``gumcp_client`` session instead
of ``POST /mcp/tools/call``. That amortizes connect+initialize across many
``execute`` calls on the same :class:`Gumloop` instance.

External SDK users without those env vars keep the Flask HTTP path.
``gumcp_client`` is an optional import — sandboxes already install it.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shlex
import threading
from collections.abc import Sequence
from concurrent.futures import TimeoutError as FutureTimeoutError
from pathlib import Path
from typing import Any

from gumloop.errors import GumloopError
from gumloop.types import McpExecuteResponse
from gumloop.types import McpToolCallRequest
from gumloop.types import McpToolCallResult

logger = logging.getLogger(__name__)

_MAX_BATCH = 5
_HTTP_STATUS_RE = re.compile(r"HTTP\s+(\d{3})")
_LIVENESS_POLL_SECONDS = 1.0
_APPROVAL_POLL_SECONDS = 3.0
_APPROVAL_MAX_FAILURES = 40
_APPROVAL_PENDING = "approval_pending"


def gumcp_env_ready() -> bool:
    """True when sandbox direct-mode credentials are present."""
    return bool(os.environ.get("GUMCP_ACCESS_TOKEN") and os.environ.get("GUMCP_BASE_URL"))


def _import_async_client() -> Any:
    try:
        from gumcp_client import AsyncClient  # type: ignore[import-not-found]
    except ImportError as exc:
        raise GumloopError(
            "GUMCP_ACCESS_TOKEN is set but gumcp_client is not installed. "
            "Install gumcp-client in the sandbox, or unset GUMCP_* to use the HTTP API."
        ) from exc
    return AsyncClient


def _load_config() -> dict[str, Any]:
    raw = os.environ.get("GUMCP_CONFIG")
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {}
    if not isinstance(parsed, dict):
        return {}
    routes_file = parsed.get("server_routes_file")
    if routes_file and not parsed.get("server_routes"):
        try:
            parsed["server_routes"] = json.loads(Path(routes_file).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            logger.warning("unreadable server_routes_file %s; routed servers unavailable", routes_file)
    if parsed.get("credentials_file"):
        parsed["can_wait"] = True
    return parsed


def _reload_credentials() -> None:
    try:
        credentials_file = json.loads(os.environ.get("GUMCP_CONFIG") or "{}").get("credentials_file")
        tokens = shlex.split(Path(credentials_file).read_text(encoding="utf-8")) if credentials_file else []
    except (OSError, ValueError, AttributeError):
        return
    for token in tokens:
        name, separator, value = token.partition("=")
        if separator and name.startswith(("GUMCP_", "GUMLOOP_")):
            os.environ[name] = value


def _is_approval_pending(exc: BaseException) -> bool:
    if type(exc).__name__ != "ToolResultError":
        return False
    try:
        details = json.loads(str(exc))
    except ValueError:
        return False
    return isinstance(details, dict) and details.get("error") == _APPROVAL_PENDING


def _routes_file_mtime() -> float:
    """mtime of the routes file referenced by GUMCP_CONFIG, 0.0 when absent."""
    raw = os.environ.get("GUMCP_CONFIG") or ""
    if not raw.startswith("{"):
        return 0.0
    try:
        routes_file = json.loads(raw).get("server_routes_file")
    except (json.JSONDecodeError, TypeError):
        return 0.0
    if not routes_file:
        return 0.0
    try:
        return Path(routes_file).stat().st_mtime
    except OSError:
        return 0.0


def _normalize_calls(
    calls: Sequence[McpToolCallRequest | dict[str, Any]],
) -> list[McpToolCallRequest]:
    if not calls:
        raise ValueError("calls cannot be empty")
    if len(calls) > _MAX_BATCH:
        raise ValueError("calls cannot exceed 5 items per request.")
    out: list[McpToolCallRequest] = []
    for call in calls:
        if isinstance(call, McpToolCallRequest):
            out.append(call)
        else:
            out.append(McpToolCallRequest.model_validate(call))
    return out


def _api_error_type(http_status: int) -> str:
    if http_status == 401:
        return "authentication_error"
    if http_status == 403:
        return "permission_error"
    if http_status == 404:
        return "not_found_error"
    if http_status == 429:
        return "rate_limit_error"
    if 400 <= http_status < 500:
        return "invalid_request_error"
    return "api_error"


def _error_result(
    *,
    ref: str,
    server_id: str,
    tool_name: str,
    status: str,
    code: str,
    message: str,
    error_type: str,
    details: dict[str, Any] | None = None,
    param: str | None = None,
) -> McpToolCallResult:
    error: dict[str, Any] = {
        "code": code,
        "message": message,
        "type": error_type,
    }
    if param is not None:
        error["param"] = param
    if details:
        error["details"] = details
    return McpToolCallResult(
        ref=ref,
        server_id=server_id,
        tool_name=tool_name,
        status=status,
        error=error,
    )


def _map_exception(exc: BaseException, *, ref: str, server_id: str, tool_name: str) -> McpToolCallResult:
    message = str(exc)
    lower = message.lower()
    exc_name = type(exc).__name__

    if _is_approval_pending(exc):
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="error",
            code=_APPROVAL_PENDING,
            message=f"{tool_name} on {server_id} is waiting for a person's approval.",
            error_type="permission_error",
            details={"server_id": server_id, "tool_name": tool_name},
        )

    if "credentials_not_found" in message or "authentication required" in lower:
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="unauthenticated",
            code="auth_required",
            message=f"Connect {server_id} before using this tool.",
            error_type="permission_error",
            param="tool_name",
            details={"server_id": server_id, "tool_name": tool_name},
        )

    if exc_name == "ToolResultError":
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="error",
            code="mcp_tool_error",
            message=message,
            error_type="api_error",
            details={"server_id": server_id, "tool_name": tool_name},
        )

    if exc_name == "UnsupportedToolResultError":
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="error",
            code="mcp_result_unsupported",
            message=(
                f"{tool_name} on {server_id} returned a result type that isn't supported yet. Retrying will not help."
            ),
            error_type="api_error",
            details={"server_id": server_id, "tool_name": tool_name},
        )

    if (
        "not permitted" in lower
        or "not allowed" in lower
        or "tool_not_allowed" in lower
        or "scoped_allowed_tools" in lower
    ):
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="error",
            code="tool_not_allowed",
            message=(
                "This tool isn't in this run's allowed set. If you believe this "
                "tool should be allowed, ensure you are passing literal server and "
                "tool names to client.mcp.execute('server', 'tool', {...}), running "
                "scripts with `python <script.py>`, and pulling in other files with a "
                "direct `import` (not runpy, subprocess, or exec)."
            ),
            error_type="permission_error",
            details={"server_id": server_id, "tool_name": tool_name},
        )

    if "cancel scope" in lower or isinstance(exc, asyncio.CancelledError):
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="error",
            code="mcp_server_connection_failed",
            message=("MCP server connection failed. Check the MCP server URL, authentication, and credentials."),
            error_type="api_error",
            details={"server_id": server_id},
        )

    http_matches = _HTTP_STATUS_RE.findall(message)
    if http_matches:
        http_status = int(http_matches[-1])
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="error",
            code="mcp_server_http_error",
            message=(
                f"MCP server returned HTTP {http_status}. Check the MCP server URL, authentication, and credentials."
            ),
            error_type=_api_error_type(http_status),
            details={"server_id": server_id, "status_code": http_status},
        )

    # Connection-class failures from gumcp_client.
    if exc_name in {"ConnectionError", "SessionError"} or "failed to connect" in lower:
        return _error_result(
            ref=ref,
            server_id=server_id,
            tool_name=tool_name,
            status="error",
            code="mcp_server_connection_failed",
            message=("MCP server connection failed. Check the MCP server URL, authentication, and credentials."),
            error_type="api_error",
            details={"server_id": server_id},
        )

    return _error_result(
        ref=ref,
        server_id=server_id,
        tool_name=tool_name,
        status="error",
        code="tool_execution_failed",
        message="Tool execution failed.",
        error_type="api_error",
        details={"server_id": server_id},
    )


class GumcpTransport:
    """Owns one multi-server ``AsyncClient`` keyed by the current GUMCP env fingerprint."""

    def __init__(self) -> None:
        self._client: Any | None = None
        self._fingerprint: tuple[str, str, str, float] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._loop_thread: threading.Thread | None = None
        self._loop_lock = threading.Lock()
        self._session_lock = asyncio.Lock()

    def _current_fingerprint(self) -> tuple[str, str, str, float]:
        token = os.environ.get("GUMCP_ACCESS_TOKEN") or ""
        base_url = (os.environ.get("GUMCP_BASE_URL") or "").rstrip("/")
        config_raw = os.environ.get("GUMCP_CONFIG") or ""
        return (token, base_url, config_raw, _routes_file_mtime())

    async def _close_client_unlocked(self) -> None:
        client = self._client
        self._client = None
        self._fingerprint = None
        if client is None:
            return
        try:
            await client.close()
        except Exception:
            pass

    async def _close_client(self) -> None:
        async with self._session_lock:
            await self._close_client_unlocked()

    async def _ensure_client(self) -> Any:
        fingerprint = self._current_fingerprint()
        token, base_url, _config_raw, _routes_mtime = fingerprint
        if not token or not base_url:
            raise GumloopError("GUMCP_ACCESS_TOKEN and GUMCP_BASE_URL are required for direct MCP transport")

        # Serialize build/rebuild: concurrent callers must never double-build
        # (the loser's client would leak unclosed).
        async with self._session_lock:
            if self._client is not None and self._fingerprint == fingerprint:
                return self._client

            await self._close_client_unlocked()

            AsyncClient = _import_async_client()
            user_id = os.environ.get("GUMCP_USER_ID")
            self._client = AsyncClient(
                server_id=None,
                user_id=user_id,
                access_token=token,
                base_url=base_url,
                config=_load_config(),
                auto_connect=False,
                client_name="gumloop",
            )
            self._fingerprint = fingerprint
            return self._client

    async def call_one(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        ref: str | None = None,
        fallback_ref: str = "0",
    ) -> McpToolCallResult:
        unanswered: tuple[str, str, str, float] | None = None
        failures = 0
        while True:
            sent_with = self._current_fingerprint()
            result = await self._send_one(server_id, tool_name, arguments, ref=ref, fallback_ref=fallback_ref)
            if (result.error or {}).get("code") == _APPROVAL_PENDING:
                unanswered, failures = sent_with, 0
            elif result.status != "success" and sent_with == unanswered and failures < _APPROVAL_MAX_FAILURES:
                failures += 1
            else:
                return result
            await asyncio.sleep(_APPROVAL_POLL_SECONDS)
            _reload_credentials()

    async def _send_one(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        ref: str | None = None,
        fallback_ref: str = "0",
        _retried: bool = False,
    ) -> McpToolCallResult:
        result_ref = ref or fallback_ref
        try:
            client = await self._ensure_client()
            content = await client.call_tool(
                f"{server_id}__{tool_name}",
                arguments or {},
            )
            return McpToolCallResult(
                ref=result_ref,
                server_id=server_id,
                tool_name=tool_name,
                status="success",
                content=content if isinstance(content, list) else [content],
            )
        except GumloopError:
            raise
        except asyncio.CancelledError as exc:
            # Real cancellation propagates; only the anyio cancel-scope failure maps.
            if "cancel scope" not in str(exc):
                raise
            return _map_exception(exc, ref=result_ref, server_id=server_id, tool_name=tool_name)
        except Exception as exc:
            result = _map_exception(exc, ref=result_ref, server_id=server_id, tool_name=tool_name)
            if not _retried and result.status == "unauthenticated" and self._current_fingerprint() != self._fingerprint:
                # Env token rotated mid-flight: rebuild once and retry.
                await self._close_client()
                return await self._send_one(
                    server_id,
                    tool_name,
                    arguments,
                    ref=ref,
                    fallback_ref=fallback_ref,
                    _retried=True,
                )
            return result

    async def execute_many_async(
        self,
        calls: Sequence[McpToolCallRequest | dict[str, Any]],
    ) -> McpExecuteResponse:
        normalized = _normalize_calls(calls)
        results = await asyncio.gather(
            *(
                self.call_one(
                    call.server_id,
                    call.tool_name,
                    call.arguments,
                    ref=call.ref,
                    fallback_ref=str(index),
                )
                for index, call in enumerate(normalized)
            )
        )
        return McpExecuteResponse(results=list(results))

    async def execute_async(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        ref: str | None = None,
    ) -> McpExecuteResponse:
        result = await self.call_one(server_id, tool_name, arguments, ref=ref, fallback_ref="0")
        return McpExecuteResponse(results=[result])

    @staticmethod
    def _run_loop(loop: asyncio.AbstractEventLoop) -> None:
        try:
            loop.run_forever()
        finally:
            loop.close()

    def _get_loop(self) -> tuple[asyncio.AbstractEventLoop, threading.Thread]:
        with self._loop_lock:
            if (
                self._loop is None
                or self._loop.is_closed()
                or self._loop_thread is None
                or not self._loop_thread.is_alive()
            ):
                loop = asyncio.new_event_loop()
                thread = threading.Thread(
                    target=self._run_loop, args=(loop,), name="gumloop-mcp-transport", daemon=True
                )
                thread.start()
                self._loop = loop
                self._loop_thread = thread
            return self._loop, self._loop_thread

    def _run(self, coro: Any) -> Any:
        # One background loop thread serves all sync callers: threads share the
        # session safely, and a call from inside a running loop (Jupyter) just
        # blocks its own thread while the transport thread does the work.
        loop, thread = self._get_loop()
        try:
            future = asyncio.run_coroutine_threadsafe(coro, loop)
        except BaseException:
            coro.close()
            raise
        # If the loop thread dies mid-flight the future never resolves — poll
        # liveness instead of blocking forever.
        while True:
            try:
                return future.result(timeout=_LIVENESS_POLL_SECONDS)
            except FutureTimeoutError:
                if not thread.is_alive():
                    raise RuntimeError("MCP transport loop thread died while awaiting result") from None

    def _stop_loop(self) -> None:
        with self._loop_lock:
            loop, thread = self._loop, self._loop_thread
            self._loop = None
            self._loop_thread = None
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(loop.stop)  # the thread's finally closes it
        if thread is not None:
            thread.join(timeout=5)

    def execute(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        ref: str | None = None,
    ) -> McpExecuteResponse:
        return self._run(self.execute_async(server_id, tool_name, arguments, ref=ref))

    def execute_many(
        self,
        calls: Sequence[McpToolCallRequest | dict[str, Any]],
    ) -> McpExecuteResponse:
        return self._run(self.execute_many_async(calls))

    def close(self) -> None:
        if self._client is None and self._loop is None:
            return
        try:
            self._run(self._close_client())
        except Exception:
            pass
        self._stop_loop()

    async def aclose(self) -> None:
        if self._client is None and self._loop is None:
            return
        await self._close_client()
        self._stop_loop()
