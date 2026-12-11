from __future__ import annotations

import asyncio
import json

import pytest
import respx
from pydantic import ValidationError

from gumloop import APIStatusError
from gumloop import AsyncGumloop
from gumloop import Gumloop

DEFAULT_STREAM_BASE = "https://ws.gumloop.com/api/v1"
STREAM_BASE = "https://staging.ws.gumloop.com/api/v1"
STARTED = {
    "voice_session_id": "voice-1",
    "session_id": "chat-1",
    "answer_sdp": "v=0\r\nanswer",
    "expires_at": 1900000000,
    "model": "gpt-live-1",
    "voice": "marin",
    "transport": "webrtc",
    "transcript_settle_ms": 1500,
    "user_segment_gap_ms": 700,
    "assistant_segment_gap_ms": 800,
    "idle_timeout_ms": 120000,
}
STARTED_MINIMAL = {
    "voice_session_id": "voice-2",
    "session_id": "chat-created",
    "answer_sdp": "v=0\r\nanswer",
    "expires_at": 1900000000,
    "model": "gpt-live-1",
    "voice": "marin",
    "transport": "webrtc",
}
VOICE_SESSION_ACTIVE = {
    "voice_session_id": "voice-1",
    "session_id": "chat-1",
    "status": "active",
    "end_reason": None,
}
VOICE_SESSION_ENDED = {
    "voice_session_id": "voice-1",
    "session_id": "chat-1",
    "status": "ended",
    "end_reason": "close_requested",
}


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_voice_uses_public_stream_routes_and_typed_lifecycle(asynchronous, monkeypatch):
    monkeypatch.delenv("GUMLOOP_USER_ID", raising=False)
    start = respx.post(f"{STREAM_BASE}/agents/agent%3F1/voice/sessions").respond(201, json=STARTED)
    retrieve = respx.get(f"{STREAM_BASE}/agents/agent%3F1/voice/sessions/voice%3F1").respond(
        200, json=VOICE_SESSION_ENDED
    )
    end = respx.post(f"{STREAM_BASE}/agents/agent%3F1/voice/sessions/voice%3F1/end").respond(
        202, json={"status": "ending"}
    )

    async def run():
        async with AsyncGumloop(access_token="oauth-token", stream_base_url=STREAM_BASE) as client:
            started = await client.voice.start("agent?1", session_id="chat-1", offer_sdp="v=0\r\noffer", incognito=True)
            ended = await client.voice.end("agent?1", "voice?1")
            retrieved = await client.voice.retrieve("agent?1", "voice?1")
            return started, ended, retrieved

    if asynchronous:
        started, ended, retrieved = asyncio.run(run())
    else:
        with Gumloop(access_token="oauth-token", stream_base_url=STREAM_BASE) as client:
            started = client.voice.start("agent?1", session_id="chat-1", offer_sdp="v=0\r\noffer", incognito=True)
            ended = client.voice.end("agent?1", "voice?1")
            retrieved = client.voice.retrieve("agent?1", "voice?1")

    assert started.model_dump() == STARTED
    assert started.session_id == "chat-1"
    assert started.transport == "webrtc"
    assert ended.status == "ending"
    assert retrieved.model_dump() == VOICE_SESSION_ENDED
    assert retrieved.status == "ended"
    assert retrieved.end_reason == "close_requested"
    assert json.loads(start.calls[0].request.content) == {
        "session_id": "chat-1",
        "offer_sdp": "v=0\r\noffer",
        "incognito": True,
    }
    for route in (start, retrieve, end):
        assert route.calls[0].request.headers["Authorization"] == "Bearer oauth-token"
        assert "x-auth-key" not in route.calls[0].request.headers
    assert retrieve.calls[0].request.url.raw_path == b"/api/v1/agents/agent%3F1/voice/sessions/voice%3F1"
    assert end.calls[0].request.url.raw_path == b"/api/v1/agents/agent%3F1/voice/sessions/voice%3F1/end"


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_voice_start_without_session_id_and_optional_timings(asynchronous, monkeypatch):
    monkeypatch.delenv("GUMLOOP_BASE_URL", raising=False)
    monkeypatch.delenv("GUMLOOP_STREAM_BASE_URL", raising=False)
    route = respx.post(f"{DEFAULT_STREAM_BASE}/agents/gumball/voice/sessions").respond(201, json=STARTED_MINIMAL)

    async def run():
        async with AsyncGumloop(access_token="oauth-token") as client:
            return await client.voice.start("gumball", offer_sdp="v=0\r\n")

    if asynchronous:
        started = asyncio.run(run())
    else:
        with Gumloop(access_token="oauth-token") as client:
            started = client.voice.start("gumball", offer_sdp="v=0\r\n")

    assert json.loads(route.calls[0].request.content) == {
        "offer_sdp": "v=0\r\n",
        "incognito": False,
    }
    assert started.voice_session_id == "voice-2"
    assert started.session_id == "chat-created"
    assert started.transport == "webrtc"
    assert started.transcript_settle_ms is None
    assert started.user_segment_gap_ms is None
    assert started.assistant_segment_gap_ms is None
    assert started.idle_timeout_ms is None


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_voice_personal_api_key_sends_auth_and_user_headers(asynchronous):
    start = respx.post(f"{STREAM_BASE}/agents/gumball/voice/sessions").respond(201, json=STARTED)
    retrieve = respx.get(f"{STREAM_BASE}/agents/gumball/voice/sessions/voice-1").respond(200, json=VOICE_SESSION_ACTIVE)
    end = respx.post(f"{STREAM_BASE}/agents/gumball/voice/sessions/voice-1/end").respond(202, json={"status": "ending"})

    async def run():
        async with AsyncGumloop(api_key="personal-key", user_id="user-1", stream_base_url=STREAM_BASE) as client:
            await client.voice.start("gumball", offer_sdp="v=0\r\n")
            session = await client.voice.retrieve("gumball", "voice-1")
            await client.voice.end("gumball", "voice-1")
            return session

    if asynchronous:
        session = asyncio.run(run())
    else:
        with Gumloop(api_key="personal-key", user_id="user-1", stream_base_url=STREAM_BASE) as client:
            client.voice.start("gumball", offer_sdp="v=0\r\n")
            session = client.voice.retrieve("gumball", "voice-1")
            client.voice.end("gumball", "voice-1")

    assert session.status == "active"
    assert session.end_reason is None
    for route in (start, retrieve, end):
        assert route.calls[0].request.headers["Authorization"] == "Bearer personal-key"
        assert route.calls[0].request.headers["x-auth-key"] == "user-1"


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    ("session_id", "offer"),
    [
        ("", "v=0"),
        ("  ", "v=0"),
        ("chat", "  "),
        (None, "  "),
        ("chat", "x" * (1024 * 1024 + 1)),
        ("chat", "é" * 524289),
    ],
    ids=["empty-session", "blank-session", "blank-offer", "no-session-blank-offer", "oversize-ascii", "oversize-utf8"],
)
@respx.mock
def test_voice_rejects_invalid_request_before_http(asynchronous, session_id, offer):
    async def run():
        async with AsyncGumloop(access_token="oauth-token") as client:
            return await client.voice.start("agent", session_id=session_id, offer_sdp=offer)

    with pytest.raises(ValidationError):
        if asynchronous:
            asyncio.run(run())
        else:
            with Gumloop(access_token="oauth-token") as client:
                client.voice.start("agent", session_id=session_id, offer_sdp=offer)
    assert not respx.calls


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_voice_preserves_public_error_envelope(asynchronous):
    respx.post(f"{STREAM_BASE}/agents/agent/voice/sessions").respond(
        403,
        json={
            "error": {
                "code": "gummie_voice_disabled_for_agent",
                "message": "Voice is turned off.",
                "type": "permission_error",
                "param": None,
                "details": {"agent_id": "agent"},
            }
        },
    )
    respx.get(f"{STREAM_BASE}/agents/agent/voice/sessions/missing").respond(
        404,
        json={
            "error": {
                "code": "gummie_voice_session_not_found",
                "message": "Voice session not found.",
                "type": "not_found_error",
                "param": "voice_session_id",
                "details": {},
            }
        },
    )

    async def run():
        async with AsyncGumloop(access_token="oauth-token", stream_base_url=STREAM_BASE) as client:
            with pytest.raises(APIStatusError) as start_err:
                await client.voice.start("agent", offer_sdp="v=0")
            with pytest.raises(APIStatusError) as retrieve_err:
                await client.voice.retrieve("agent", "missing")
            return start_err.value, retrieve_err.value

    if asynchronous:
        start_err, retrieve_err = asyncio.run(run())
    else:
        with Gumloop(access_token="oauth-token", stream_base_url=STREAM_BASE) as client:
            with pytest.raises(APIStatusError) as raised_start:
                client.voice.start("agent", offer_sdp="v=0")
            with pytest.raises(APIStatusError) as raised_retrieve:
                client.voice.retrieve("agent", "missing")
            start_err, retrieve_err = raised_start.value, raised_retrieve.value

    assert start_err.status_code == 403
    assert start_err.code == "gummie_voice_disabled_for_agent"
    assert start_err.type == "permission_error"
    assert start_err.details == {"agent_id": "agent"}
    assert retrieve_err.status_code == 404
    assert retrieve_err.code == "gummie_voice_session_not_found"
    assert retrieve_err.type == "not_found_error"
    assert retrieve_err.param == "voice_session_id"


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_voice_uses_configured_stream_base_url_path(asynchronous):
    mounted = "http://192.0.2.1/bound/gumloop-ws/api/v1"
    route = respx.post(f"{mounted}/agents/agent/voice/sessions").respond(201, json=STARTED)

    async def run():
        async with AsyncGumloop(access_token="oauth", stream_base_url=mounted) as client:
            await client.voice.start("agent", session_id="chat", offer_sdp="v=0\r\n")

    if asynchronous:
        asyncio.run(run())
    else:
        with Gumloop(access_token="oauth", stream_base_url=mounted) as client:
            client.voice.start("agent", session_id="chat", offer_sdp="v=0\r\n")
    assert route.called


@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_stream_host_post_preserves_chat_base_path(asynchronous):
    chat = respx.post(f"{STREAM_BASE}/chat/completions").respond(
        200,
        json={
            "id": "chat",
            "object": "chat.completion",
            "created": 1,
            "model": "m",
            "choices": [],
            "system_fingerprint": None,
        },
    )

    async def run():
        async with AsyncGumloop(access_token="oauth", stream_base_url=STREAM_BASE) as client:
            await client.chat.completions.create(model="m", messages=[{"role": "user", "content": "hello"}])

    if asynchronous:
        asyncio.run(run())
    else:
        with Gumloop(access_token="oauth", stream_base_url=STREAM_BASE) as client:
            client.chat.completions.create(model="m", messages=[{"role": "user", "content": "hello"}])
    assert chat.called


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("operation", ["start", "retrieve", "end"])
@respx.mock
def test_voice_delegates_agent_alias_policy_to_server(asynchronous, operation):
    if operation == "start":
        expected_code = "gummie_voice_disabled_for_agent"
        route = respx.post(f"{STREAM_BASE}/agents/analytics/voice/sessions").respond(
            403, json={"error": {"code": expected_code, "message": "Voice is turned off."}}
        )
    elif operation == "retrieve":
        expected_code = "gummie_voice_session_not_found"
        route = respx.get(f"{STREAM_BASE}/agents/analytics/voice/sessions/voice").respond(
            404, json={"error": {"code": expected_code, "message": "Voice session not found."}}
        )
    else:
        expected_code = "gummie_voice_session_not_found"
        route = respx.post(f"{STREAM_BASE}/agents/analytics/voice/sessions/voice/end").respond(
            404, json={"error": {"code": expected_code, "message": "Voice session not found."}}
        )

    async def run():
        async with AsyncGumloop(access_token="oauth", stream_base_url=STREAM_BASE) as client:
            if operation == "start":
                await client.voice.start("analytics", offer_sdp="v=0")
            elif operation == "retrieve":
                await client.voice.retrieve("analytics", "voice")
            else:
                await client.voice.end("analytics", "voice")

    with pytest.raises(APIStatusError) as raised:
        if asynchronous:
            asyncio.run(run())
        else:
            with Gumloop(access_token="oauth", stream_base_url=STREAM_BASE) as client:
                if operation == "start":
                    client.voice.start("analytics", offer_sdp="v=0")
                elif operation == "retrieve":
                    client.voice.retrieve("analytics", "voice")
                else:
                    client.voice.end("analytics", "voice")
    assert raised.value.code == expected_code
    assert route.call_count == 1
