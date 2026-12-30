from __future__ import annotations

import asyncio
import base64
from typing import Any

import httpx
import pytest
import respx

from gumloop import AsyncGumloop
from gumloop import Gumloop
from gumloop.types import SessionAttachment
from gumloop.types import SessionContinueRequest
from gumloop.types import SessionMessageReceipt
from tests.sdk.helpers import API_BASE
from tests.sdk.helpers import request_json

STREAM_BASE = "https://ws.gumloop.com/api/v1"


@respx.mock
def test_upload_file_preserves_bytes_and_attaches_stored_reference(client: Gumloop) -> None:
    upload = respx.post(f"{API_BASE}/sessions/session_123/files").mock(
        return_value=httpx.Response(
            200, json={"file_name": "input/report.bin", "media_type": "application/octet-stream", "size": 3}
        )
    )
    send = respx.post(f"{API_BASE}/sessions/session_123/messages").mock(
        return_value=httpx.Response(200, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )
    uploaded = client.sessions.upload_file(
        "session_123", "report.bin", b"\x00\xff\x01", media_type="application/octet-stream"
    )
    assert uploaded.size == 3
    assert base64.b64decode(request_json(upload.calls[0].request)["file_content"]) == b"\x00\xff\x01"
    assert request_json(upload.calls[0].request)["file_name"] == "report.bin"
    client.sessions.send(
        "session_123", input="Read this", attachments=[SessionAttachment(file_name=uploaded.file_name)]
    )
    assert request_json(send.calls[0].request) == {
        "input": "Read this",
        "attachments": [{"file_name": "input/report.bin"}],
    }


@respx.mock
def test_async_upload_file_without_media_type() -> None:
    route = respx.post(f"{API_BASE}/sessions/session_123/files").mock(
        return_value=httpx.Response(200, json={"file_name": "input/note.txt", "size": 5})
    )

    async def run() -> None:
        async with AsyncGumloop(access_token="token") as client:
            uploaded = await client.sessions.upload_file("session_123", "note.txt", b"hello")
            assert uploaded.file_name == "input/note.txt"
            assert uploaded.media_type is None

    asyncio.run(run())
    assert request_json(route.calls[0].request) == {"file_name": "note.txt", "file_content": "aGVsbG8="}


@respx.mock
def test_sessions_create_without_input_returns_session(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(201, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )

    result = client.sessions.create("agent_123", session_id="session_123", metadata={"source": "test"})

    assert result.session.id == "session_123"
    assert request_json(route.calls[0].request) == {
        "session_id": "session_123",
        "metadata": {"source": "test"},
    }


@respx.mock
def test_sessions_create_with_input(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(
            200, json={"session": {"id": "session_123", "agent_id": "agent_123"}, "queue_position": 1}
        )
    )

    result = client.sessions.create("agent_123", input="Hello")

    assert result.session.id == "session_123"
    assert result.queue_position == 1
    body = request_json(route.calls[0].request)
    assert body.pop("session_id")
    assert body == {"input": "Hello"}


@respx.mock
def test_sessions_create_request_object_can_be_overridden_by_kwargs(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(201, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )

    # When both ``request`` and kwargs supply fields, kwargs win on overlap;
    # non-overlapping fields from both are sent through as-is. Backend
    # decides which of ``input`` / ``message`` to honor.
    client.sessions.create("agent_123", {"input": "Old"}, message="New")

    body = request_json(route.calls[0].request)
    assert body.pop("session_id")
    assert body == {"input": "Old", "message": "New"}


@respx.mock
def test_sessions_retrieve_send_and_cancel_routes(client: Gumloop) -> None:
    retrieve_route = respx.get(f"{API_BASE}/sessions/session_123").mock(
        return_value=httpx.Response(200, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )
    send_route = respx.post(f"{API_BASE}/sessions/session_123/messages").mock(
        return_value=httpx.Response(
            200, json={"session": {"id": "session_123", "agent_id": "agent_123"}, "queue_position": 0}
        )
    )
    cancel_route = respx.post(f"{API_BASE}/sessions/session_123/cancel").mock(
        return_value=httpx.Response(
            200, json={"session": {"id": "session_123", "agent_id": "agent_123", "state": "cancelled"}}
        )
    )

    assert client.sessions.retrieve("session_123").session.id == "session_123"
    assert client.sessions.send("session_123", message="Continue").session.id == "session_123"
    assert client.sessions.cancel("session_123").session.id == "session_123"
    assert retrieve_route.call_count == 1
    assert request_json(send_route.calls[0].request) == {"message": "Continue"}
    assert request_json(cancel_route.calls[0].request) == {}


@respx.mock
def test_sessions_list_forwards_filters_and_returns_envelope(client: Gumloop) -> None:
    route = respx.get(f"{API_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(
            200,
            json={
                "sessions": [
                    {"id": "session_123", "agent_id": "agent_123", "name": "Run", "type": "api", "state": "completed"}
                ],
                "next_cursor": "next",
            },
        )
    )

    result = client.sessions.list(
        "agent_123",
        search="invoice",
        state="completed",
        type="api",
        sort_order="oldest",
        page_size=10,
        cursor="prev",
    )

    assert [s.id for s in result.sessions] == ["session_123"]
    assert result.sessions[0].type == "api"
    assert result.next_cursor == "next"
    params = route.calls[0].request.url.params
    assert params["search"] == "invoice"
    assert params["state"] == "completed"
    assert params["type"] == "api"
    assert params["sort_order"] == "oldest"
    assert params["page_size"] == "10"
    assert params["cursor"] == "prev"
    assert "creator_user_id" not in params
    assert "trigger_id" not in params


@respx.mock
def test_sessions_update_patches_name(client: Gumloop) -> None:
    route = respx.patch(f"{API_BASE}/sessions/session_123").mock(
        return_value=httpx.Response(
            200, json={"session": {"id": "session_123", "agent_id": "agent_123", "name": "Q3 planning"}}
        )
    )

    result = client.sessions.update("session_123", name="Q3 planning")

    assert result.session.name == "Q3 planning"
    assert request_json(route.calls[0].request) == {"name": "Q3 planning"}


def test_sessions_update_requires_name() -> None:
    client = Gumloop(access_token="token")

    with pytest.raises(ValueError):
        client.sessions.update("session_123")


def test_sessions_send_requires_input_or_message() -> None:
    client = Gumloop(access_token="token")

    with pytest.raises(ValueError, match="required"):
        client.sessions.send("session_123")


@respx.mock
def test_sessions_create_sends_extra_headers_outside_the_body(client: Gumloop) -> None:
    route = respx.post(f"{API_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(201, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )

    client.sessions.create("agent_123", input="Hello", extra_headers={"X-Gumloop-MCP-Token": "jwt"})

    request = route.calls[0].request
    assert request.headers["X-Gumloop-MCP-Token"] == "jwt"
    assert request.headers["Authorization"] == "Bearer token"
    body = request_json(request)
    assert body.pop("session_id")
    assert body == {"input": "Hello"}


@respx.mock
def test_sessions_create_with_stream_true_uses_stream_host(client: Gumloop) -> None:
    route = respx.post(f"{STREAM_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(
            200,
            text='event: message\ndata: {"type": "message", "stream_cursor": "sid:1"}\n\n'
            'event: finish\ndata: {"type": "finish", "final": true}\n\n',
            headers={"content-type": "text/event-stream"},
        )
    )

    events = [e.model_dump(exclude_unset=True) for e in client.sessions.create("agent_123", input="Hello", stream=True)]

    assert events == [
        {"type": "message", "stream_cursor": "sid:1"},
        {"type": "finish", "final": True},
    ]
    body = request_json(route.calls[0].request)
    assert body.pop("session_id")
    assert body == {"input": "Hello", "stream": True}


@respx.mock
def test_sessions_send_with_stream_true_uses_stream_host(client: Gumloop) -> None:
    route = respx.post(f"{STREAM_BASE}/sessions/session_123/messages").mock(
        return_value=httpx.Response(
            200,
            text='event: finish\ndata: {"type": "finish", "final": true}\n\n',
            headers={"content-type": "text/event-stream"},
        )
    )

    events = [
        e.model_dump(exclude_unset=True) for e in client.sessions.send("session_123", input="Continue", stream=True)
    ]

    assert events == [{"type": "finish", "final": True}]
    assert request_json(route.calls[0].request) == {"input": "Continue", "stream": True}


@respx.mock
def test_sessions_resume_stream_uses_last_cursor(client: Gumloop) -> None:
    route = respx.get(f"{STREAM_BASE}/sessions/session_123").mock(
        return_value=httpx.Response(
            200,
            text='event: finish\ndata: {"type": "finish", "finishReason": "not_resumable", "final": true}\n\n',
            headers={"content-type": "text/event-stream"},
        )
    )

    events = list(client.sessions.resume_stream("session_123", "sid:1"))

    assert len(events) == 1
    assert events[0].type == "finish"
    assert events[0].finish_reason == "not_resumable"
    assert events[0].final is True
    assert route.calls[0].request.url.params["stream"] == "true"
    assert route.calls[0].request.url.params["last_cursor"] == "sid:1"


@respx.mock
def test_async_sessions_methods() -> None:
    respx.post(f"{API_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(201, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )
    respx.get(f"{API_BASE}/sessions/session_123").mock(
        return_value=httpx.Response(200, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )
    respx.post(f"{API_BASE}/sessions/session_123/messages").mock(
        return_value=httpx.Response(200, json={"session": {"id": "session_123", "agent_id": "agent_123"}})
    )
    respx.post(f"{API_BASE}/sessions/session_123/cancel").mock(
        return_value=httpx.Response(
            200, json={"session": {"id": "session_123", "agent_id": "agent_123", "state": "cancelled"}}
        )
    )
    respx.get(f"{API_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(200, json={"sessions": [{"id": "session_123", "agent_id": "agent_123"}]})
    )
    update_route = respx.patch(f"{API_BASE}/sessions/session_123").mock(
        return_value=httpx.Response(
            200, json={"session": {"id": "session_123", "agent_id": "agent_123", "name": "Renamed"}}
        )
    )

    async def run() -> None:
        async with AsyncGumloop(access_token="token") as client:
            assert (await client.sessions.create("agent_123")).session.id == "session_123"
            assert (await client.sessions.retrieve("session_123")).session.id == "session_123"
            assert (await client.sessions.send("session_123", input="Hello")).session.id == "session_123"
            assert (await client.sessions.cancel("session_123")).session.id == "session_123"
            listed = await client.sessions.list("agent_123", state="completed")
            assert [s.id for s in listed.sessions] == ["session_123"]
            assert (await client.sessions.update("session_123", name="Renamed")).session.name == "Renamed"
            assert request_json(update_route.calls[0].request) == {"name": "Renamed"}

    asyncio.run(run())


@respx.mock
def test_async_sessions_stream_methods() -> None:
    create_route = respx.post(f"{STREAM_BASE}/agents/agent_123/sessions").mock(
        return_value=httpx.Response(
            200,
            text='event: message\ndata: {"type": "message", "stream_cursor": "sid:1"}\n\n'
            'event: finish\ndata: {"type": "finish", "final": true}\n\n',
            headers={"content-type": "text/event-stream"},
        )
    )

    async def run() -> None:
        async with AsyncGumloop(access_token="token", team_id="team_1") as client:
            stream = await client.sessions.create(
                "agent_123", input="Hello", stream=True, extra_headers={"X-Gumloop-MCP-Token": "jwt"}
            )
            events = [event.model_dump(exclude_unset=True) async for event in stream]

        assert events == [
            {"type": "message", "stream_cursor": "sid:1"},
            {"type": "finish", "final": True},
        ]
        request = create_route.calls[0].request
        assert "team_id" not in request.url.params
        body = request_json(request)
        assert body.pop("session_id")
        assert body == {"input": "Hello", "stream": True}
        assert request.headers["X-Gumloop-MCP-Token"] == "jwt"

    asyncio.run(run())


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("key", [None, "report_1"])
@respx.mock
def test_queued_send_returns_receipt_without_polling(asynchronous: bool, key: str | None) -> None:
    route = respx.post(f"{API_BASE}/sessions/session_123/messages").mock(
        return_value=httpx.Response(202, json={"message_id": "stored_message_1", "status": "accepted"})
    )
    kwargs: dict[str, Any] = {"message": "Report complete", "delivery": "queued"}
    if key is not None:
        kwargs["idempotency_key"] = key

    if asynchronous:

        async def send():
            async with AsyncGumloop(access_token="token") as client:
                return await client.sessions.send("session_123", **kwargs)

        result = asyncio.run(send())
    else:
        with Gumloop(access_token="token") as client:
            result = client.sessions.send("session_123", **kwargs)

    assert isinstance(result, SessionMessageReceipt)
    assert result.model_dump() == {"message_id": "stored_message_1", "status": "accepted"}
    assert len(respx.calls) == 1
    assert request_json(route.calls[0].request) == {"message": "Report complete", "delivery": "queued"}
    assert route.calls[0].request.headers["Idempotency-Key"]
    if key is not None:
        assert route.calls[0].request.headers["Idempotency-Key"] == key


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "extra",
    [{"stream": True}, {"attachments": [{"file_name": "file.txt"}]}, {"idempotency_key": "report\n"}],
)
@respx.mock
def test_queued_send_validates_delivery_before_http(asynchronous: bool, extra: dict[str, Any]) -> None:
    kwargs: dict[str, Any] = {"message": "Report complete", "delivery": "queued", **extra}

    with pytest.raises(ValueError, match="queued delivery|idempotency_key"):
        if asynchronous:

            async def send():
                async with AsyncGumloop(access_token="token") as client:
                    return await client.sessions.send("session_123", **kwargs)

            asyncio.run(send())
        else:
            with Gumloop(access_token="token") as client:
                client.sessions.send("session_123", **kwargs)

    assert len(respx.calls) == 0


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("content_field", ["input", "message"])
@pytest.mark.parametrize(
    "content",
    [
        [{"type": "file", "file_path": "report.txt"}],
        [{"type": "text", "text": "Report"}, {"type": "image", "url": "https://example.com/image.png"}],
        [{"type": "text", "text": 1}],
        ["   "],
    ],
)
@respx.mock
def test_queued_send_rejects_nontext_parts_before_http(asynchronous: bool, content_field: str, content: list) -> None:
    kwargs: dict[str, Any] = {content_field: content, "delivery": "queued"}

    with pytest.raises(ValueError, match="queued delivery"):
        if asynchronous:

            async def send():
                async with AsyncGumloop(access_token="token") as client:
                    return await client.sessions.send("session_123", **kwargs)

            asyncio.run(send())
        else:
            with Gumloop(access_token="token") as client:
                client.sessions.send("session_123", **kwargs)

    assert len(respx.calls) == 0


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("request_model", [False, True])
@respx.mock
def test_queued_request_object_returns_receipt(asynchronous: bool, request_model: bool) -> None:
    route = respx.post(f"{API_BASE}/sessions/session_123/messages").mock(
        return_value=httpx.Response(202, json={"message_id": "stored_message_1", "status": "accepted"})
    )
    payload = {
        "message": [{"type": "text", "text": "First"}, {"type": "input_text", "text": "Second"}],
        "delivery": "queued",
    }
    request = SessionContinueRequest.model_validate(payload) if request_model else payload

    if asynchronous:

        async def send():
            async with AsyncGumloop(access_token="token") as client:
                return await client.sessions.send("session_123", request)

        result = asyncio.run(send())
    else:
        with Gumloop(access_token="token") as client:
            result = client.sessions.send("session_123", request)

    assert isinstance(result, SessionMessageReceipt)
    assert result.model_dump() == {"message_id": "stored_message_1", "status": "accepted"}
    assert request_json(route.calls[0].request) == {
        "message": "First\nSecond",
        "delivery": "queued",
    }
    assert len(respx.calls) == 1


def test_structured_stream_errors_preserve_string_attribute_and_wire_shape() -> None:
    from gumloop.types import StreamEvent

    payload = {"type": "error", "error": {"message": "Run failed", "code": "failed"}}
    event = StreamEvent.model_validate(payload)
    assert event.error == "Run failed"
    assert event.error_details == payload["error"]
    assert event.model_dump(exclude_unset=True) == payload
    assert StreamEvent(error="Legacy failure").error == "Legacy failure"
