from __future__ import annotations

import base64
from collections.abc import AsyncIterator
from collections.abc import Iterator
from collections.abc import Mapping
from collections.abc import Sequence
from typing import Any
from typing import Literal
from typing import overload
from uuid import uuid4

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.resources._item_access import item_access_body
from gumloop.resources._validation import request_validation
from gumloop.resources._wire import confirmation_headers
from gumloop.resources._wire import id_list
from gumloop.resources._wire import path_id
from gumloop.resources._wire import without_none
from gumloop.types import AgentSessionHistogram
from gumloop.types import ArchiveResponse
from gumloop.types import BulkArchiveResponse
from gumloop.types import ItemAccessChangeResponse
from gumloop.types import ItemAccessResponse
from gumloop.types import SessionApprovalsRequest
from gumloop.types import SessionApprovalsResponse
from gumloop.types import SessionArtifactListResponse
from gumloop.types import SessionContinueRequest
from gumloop.types import SessionCreateRequest
from gumloop.types import SessionDeleteResponse
from gumloop.types import SessionEvaluationResponse
from gumloop.types import SessionEvaluationTagsResponse
from gumloop.types import SessionFileResponse
from gumloop.types import SessionListResponse
from gumloop.types import SessionMessageListResponse
from gumloop.types import SessionMessageReceipt
from gumloop.types import SessionQueuedMessageResponse
from gumloop.types import SessionQueueResponse
from gumloop.types import SessionResponse
from gumloop.types import SessionStats
from gumloop.types import SessionSubagentListResponse
from gumloop.types import SessionUpdateRequest
from gumloop.types import StreamEvent


def _create_body(request: SessionCreateRequest | Mapping[str, Any] | None, **kwargs: Any) -> dict[str, Any]:
    body = SessionCreateRequest.build(request, **kwargs)
    if not body.get("session_id"):
        body["session_id"] = str(uuid4())
    return body


class Sessions:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(
        self,
        agent_id: str,
        *,
        search: str | None = None,
        state: str | None = None,
        type: str | None = None,
        creator_user_id: str | None = None,
        trigger_id: str | None = None,
        parent_session_id: str | None = None,
        sort_order: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        **kwargs: Any,
    ) -> SessionListResponse:
        return SessionListResponse.model_validate(
            self._client.get(
                f"agents/{agent_id}/sessions",
                params={
                    "search": search,
                    "state": state,
                    "type": type,
                    "creator_user_id": creator_user_id,
                    "trigger_id": trigger_id,
                    "parent_session_id": parent_session_id,
                    "sort_order": sort_order,
                    "page_size": page_size,
                    "cursor": cursor,
                    **kwargs,
                },
            )
        )

    @overload
    def create(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        *,
        stream: Literal[True],
        extra_headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> Iterator[StreamEvent]: ...
    @overload
    def create(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        *,
        stream: Literal[False] | None = None,
        extra_headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> SessionResponse: ...
    def create(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        *,
        extra_headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> SessionResponse | Iterator[StreamEvent]:
        body = _create_body(request, **kwargs)
        if body.get("stream") is True:
            return self._client.stream("POST", f"agents/{agent_id}/sessions", json=body, extra_headers=extra_headers)
        return SessionResponse.model_validate(
            self._client.post(f"agents/{agent_id}/sessions", json=body, extra_headers=extra_headers)
        )

    def stream(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> Iterator[StreamEvent]:
        body = _create_body(request, **kwargs, stream=True)
        return self._client.stream("POST", f"agents/{agent_id}/sessions", json=body)

    def retrieve(self, session_id: str) -> SessionResponse:
        return SessionResponse.model_validate(self._client.get(f"sessions/{session_id}"))

    @overload
    def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        *,
        delivery: Literal["queued"],
        stream: Literal[False] | None = None,
        **kwargs: Any,
    ) -> SessionMessageReceipt: ...
    @overload
    def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        *,
        stream: Literal[True],
        delivery: Literal["immediate"] = "immediate",
        **kwargs: Any,
    ) -> Iterator[StreamEvent]: ...
    @overload
    def send(
        self,
        session_id: str,
        request: None = None,
        *,
        delivery: Literal["immediate"] = "immediate",
        stream: Literal[False] | None = None,
        **kwargs: Any,
    ) -> SessionResponse: ...
    @overload
    def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any],
        *,
        delivery: Literal["immediate", "queued"] | None = None,
        stream: bool | None = None,
        **kwargs: Any,
    ) -> SessionResponse | SessionMessageReceipt | Iterator[StreamEvent]: ...
    def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> SessionResponse | SessionMessageReceipt | Iterator[StreamEvent]:
        body = SessionContinueRequest.build(request, **kwargs)
        if (
            body.get("input") is None
            and body.get("message") is None
            and not (body.get("stream") is True and body.get("approval_responses"))
        ):
            raise ValueError("input or message is required")
        if body.get("stream") is True:
            return self._client.stream("POST", f"sessions/{session_id}/messages", json=body)
        headers = None
        if body.get("delivery") == "queued":
            headers = {"Idempotency-Key": body.pop("idempotency_key", None) or str(uuid4())}
        data = self._client.post(f"sessions/{session_id}/messages", json=body, extra_headers=headers)
        if body.get("delivery") == "queued":
            return SessionMessageReceipt.model_validate(data)
        return SessionResponse.model_validate(data)

    def stream_message(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> Iterator[StreamEvent]:
        body = SessionContinueRequest.build(request, **kwargs, stream=True)
        if body.get("input") is None and body.get("message") is None and not body.get("approval_responses"):
            raise ValueError("input or message is required")
        return self._client.stream("POST", f"sessions/{session_id}/messages", json=body)

    def resume_stream(self, session_id: str, last_cursor: str, **kwargs: Any) -> Iterator[StreamEvent]:
        return self._client.stream(
            "GET",
            f"sessions/{session_id}",
            params={"stream": "true", "last_cursor": last_cursor, **kwargs},
        )

    def upload_file(
        self, session_id: str, file_name: str, file_content: bytes, *, media_type: str | None = None
    ) -> SessionFileResponse:
        """Upload bytes; attach the returned file_name to a follow-up message."""
        body = {"file_name": file_name, "file_content": base64.b64encode(file_content).decode("ascii")}
        if media_type is not None:
            body["media_type"] = media_type
        return SessionFileResponse.model_validate(self._client.post(f"sessions/{session_id}/files", json=body))

    def resolve_approvals(
        self,
        session_id: str,
        request: SessionApprovalsRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> SessionApprovalsResponse:
        with request_validation("SessionApprovalsRequest"):
            body = SessionApprovalsRequest.build(request, **kwargs)
        return SessionApprovalsResponse.model_validate(self._client.post(f"sessions/{session_id}/approvals", json=body))

    def list_queue(self, session_id: str) -> SessionQueueResponse:
        return SessionQueueResponse.model_validate(self._client.get(f"sessions/{session_id}/queue"))

    def queue_message(self, session_id: str, input: str) -> SessionQueuedMessageResponse:
        return SessionQueuedMessageResponse.model_validate(
            self._client.post(f"sessions/{session_id}/queue", json={"input": input})
        )

    def edit_queued_message(self, session_id: str, queued_message_id: str, input: str) -> SessionQueuedMessageResponse:
        return SessionQueuedMessageResponse.model_validate(
            self._client.patch(f"sessions/{session_id}/queue/{queued_message_id}", json={"input": input})
        )

    def delete_queued_message(self, session_id: str, queued_message_id: str) -> SessionQueueResponse:
        return SessionQueueResponse.model_validate(
            self._client.delete(f"sessions/{session_id}/queue/{queued_message_id}")
        )

    def send_queued_message(self, session_id: str, queued_message_id: str) -> SessionResponse:
        """Send a queued message now, interrupting any active run."""
        return SessionResponse.model_validate(
            self._client.post(f"sessions/{session_id}/queue/{queued_message_id}/send", json={})
        )

    def cancel(self, session_id: str) -> SessionResponse:
        return SessionResponse.model_validate(self._client.post(f"sessions/{session_id}/cancel", json={}))

    def update(
        self,
        session_id: str,
        request: SessionUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> SessionResponse:
        return SessionResponse.model_validate(
            self._client.patch(f"sessions/{session_id}", json=SessionUpdateRequest.build(request, **kwargs))
        )

    def get_access(self, session_id: str) -> ItemAccessResponse:
        return ItemAccessResponse.model_validate(self._client.get(f"sessions/{session_id}/access"))

    def update_access(
        self,
        session_id: str,
        *,
        share: Sequence[Mapping[str, Any]] | None = None,
        remove: Sequence[Mapping[str, Any]] | None = None,
        link: Mapping[str, Any] | None = None,
    ) -> ItemAccessChangeResponse:
        return ItemAccessChangeResponse.model_validate(
            self._client.put(
                f"sessions/{session_id}/access",
                json=item_access_body(share=share, remove=remove, link=link),
            )
        )

    def list_messages(
        self, session_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SessionMessageListResponse:
        return SessionMessageListResponse.model_validate(
            self._client.get(
                f"sessions/{path_id(session_id)}/messages", params={"page_size": page_size, "cursor": cursor}
            )
        )

    def archive(self, session_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            self._client.post(
                f"sessions/{path_id(session_id)}/archive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    def unarchive(self, session_id: str, *, confirmed_warnings: str | Sequence[str] | None = None) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            self._client.post(
                f"sessions/{path_id(session_id)}/unarchive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    def bulk_archive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            self._client.post(
                "sessions/bulk-archive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def bulk_unarchive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            self._client.post(
                "sessions/bulk-unarchive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    def delete(self, session_id: str) -> SessionDeleteResponse:
        return SessionDeleteResponse.model_validate(self._client.delete(f"sessions/{path_id(session_id)}"))

    def get_histogram(
        self, agent_id: str, *, days: int | None = None, timezone: str | None = None
    ) -> AgentSessionHistogram:
        return AgentSessionHistogram.model_validate(
            self._client.get(
                f"agents/{path_id(agent_id)}/sessions/histogram", params={"days": days, "timezone": timezone}
            )
        )

    def get_stats(self, *, team_id: str | None = None, timezone: str | None = None) -> SessionStats:
        return SessionStats.model_validate(
            self._client.get("sessions/stats", params={"team_id": team_id, "timezone": timezone})
        )

    def list_subagents(
        self, session_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SessionSubagentListResponse:
        return SessionSubagentListResponse.model_validate(
            self._client.get(
                f"sessions/{path_id(session_id)}/subagents", params={"page_size": page_size, "cursor": cursor}
            )
        )

    def list_artifacts(
        self, session_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SessionArtifactListResponse:
        return SessionArtifactListResponse.model_validate(
            self._client.get(
                f"sessions/{path_id(session_id)}/artifacts", params={"page_size": page_size, "cursor": cursor}
            )
        )

    def get_evaluation(self, session_id: str) -> SessionEvaluationResponse:
        return SessionEvaluationResponse.model_validate(self._client.get(f"sessions/{path_id(session_id)}/evaluation"))

    def update_evaluation_tags(
        self,
        session_id: str,
        *,
        attach: str | Sequence[str] | None = None,
        detach: str | Sequence[str] | None = None,
    ) -> SessionEvaluationTagsResponse:
        fields = {"attach": attach, "detach": detach}
        return SessionEvaluationTagsResponse.model_validate(
            self._client.patch(
                f"sessions/{path_id(session_id)}/evaluation/tags",
                json={name: id_list(tags) for name, tags in fields.items() if tags is not None},
            )
        )

    def reorder_queue(
        self,
        session_id: str,
        *,
        queued_message_ids: Sequence[str] | None = None,
        queued_message_id: str | None = None,
        before_queued_message_id: str | None = None,
    ) -> SessionQueueResponse:
        return SessionQueueResponse.model_validate(
            self._client.patch(
                f"sessions/{path_id(session_id)}/queue/order",
                json=without_none(
                    {
                        "queued_message_ids": None if queued_message_ids is None else id_list(queued_message_ids),
                        "queued_message_id": queued_message_id,
                        "before_queued_message_id": before_queued_message_id,
                    }
                ),
            )
        )


class AsyncSessions:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(
        self,
        agent_id: str,
        *,
        search: str | None = None,
        state: str | None = None,
        type: str | None = None,
        creator_user_id: str | None = None,
        trigger_id: str | None = None,
        parent_session_id: str | None = None,
        sort_order: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
        **kwargs: Any,
    ) -> SessionListResponse:
        data = await self._client.get(
            f"agents/{agent_id}/sessions",
            params={
                "search": search,
                "state": state,
                "type": type,
                "creator_user_id": creator_user_id,
                "trigger_id": trigger_id,
                "parent_session_id": parent_session_id,
                "sort_order": sort_order,
                "page_size": page_size,
                "cursor": cursor,
                **kwargs,
            },
        )
        return SessionListResponse.model_validate(data)

    @overload
    async def create(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        *,
        stream: Literal[True],
        extra_headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamEvent]: ...
    @overload
    async def create(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        *,
        stream: Literal[False] | None = None,
        extra_headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> SessionResponse: ...
    async def create(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        *,
        extra_headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> SessionResponse | AsyncIterator[StreamEvent]:
        body = _create_body(request, **kwargs)
        if body.get("stream") is True:
            return self._client.stream("POST", f"agents/{agent_id}/sessions", json=body, extra_headers=extra_headers)
        data = await self._client.post(f"agents/{agent_id}/sessions", json=body, extra_headers=extra_headers)
        return SessionResponse.model_validate(data)

    def stream(
        self,
        agent_id: str,
        request: SessionCreateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamEvent]:
        body = _create_body(request, **kwargs, stream=True)
        return self._client.stream("POST", f"agents/{agent_id}/sessions", json=body)

    async def retrieve(self, session_id: str) -> SessionResponse:
        return SessionResponse.model_validate(await self._client.get(f"sessions/{session_id}"))

    @overload
    async def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        *,
        delivery: Literal["queued"],
        stream: Literal[False] | None = None,
        **kwargs: Any,
    ) -> SessionMessageReceipt: ...
    @overload
    async def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        *,
        stream: Literal[True],
        delivery: Literal["immediate"] = "immediate",
        **kwargs: Any,
    ) -> AsyncIterator[StreamEvent]: ...
    @overload
    async def send(
        self,
        session_id: str,
        request: None = None,
        *,
        delivery: Literal["immediate"] = "immediate",
        stream: Literal[False] | None = None,
        **kwargs: Any,
    ) -> SessionResponse: ...
    @overload
    async def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any],
        *,
        delivery: Literal["immediate", "queued"] | None = None,
        stream: bool | None = None,
        **kwargs: Any,
    ) -> SessionResponse | SessionMessageReceipt | AsyncIterator[StreamEvent]: ...
    async def send(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> SessionResponse | SessionMessageReceipt | AsyncIterator[StreamEvent]:
        body = SessionContinueRequest.build(request, **kwargs)
        if (
            body.get("input") is None
            and body.get("message") is None
            and not (body.get("stream") is True and body.get("approval_responses"))
        ):
            raise ValueError("input or message is required")
        if body.get("stream") is True:
            return self._client.stream("POST", f"sessions/{session_id}/messages", json=body)
        headers = None
        if body.get("delivery") == "queued":
            headers = {"Idempotency-Key": body.pop("idempotency_key", None) or str(uuid4())}
        data = await self._client.post(f"sessions/{session_id}/messages", json=body, extra_headers=headers)
        if body.get("delivery") == "queued":
            return SessionMessageReceipt.model_validate(data)
        return SessionResponse.model_validate(data)

    def stream_message(
        self,
        session_id: str,
        request: SessionContinueRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamEvent]:
        body = SessionContinueRequest.build(request, **kwargs, stream=True)
        if body.get("input") is None and body.get("message") is None and not body.get("approval_responses"):
            raise ValueError("input or message is required")
        return self._client.stream("POST", f"sessions/{session_id}/messages", json=body)

    def resume_stream(self, session_id: str, last_cursor: str, **kwargs: Any) -> AsyncIterator[StreamEvent]:
        return self._client.stream(
            "GET",
            f"sessions/{session_id}",
            params={"stream": "true", "last_cursor": last_cursor, **kwargs},
        )

    async def upload_file(
        self, session_id: str, file_name: str, file_content: bytes, *, media_type: str | None = None
    ) -> SessionFileResponse:
        """Upload bytes; attach the returned file_name to a follow-up message."""
        body = {"file_name": file_name, "file_content": base64.b64encode(file_content).decode("ascii")}
        if media_type is not None:
            body["media_type"] = media_type
        data = await self._client.post(f"sessions/{session_id}/files", json=body)
        return SessionFileResponse.model_validate(data)

    async def resolve_approvals(
        self,
        session_id: str,
        request: SessionApprovalsRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> SessionApprovalsResponse:
        with request_validation("SessionApprovalsRequest"):
            body = SessionApprovalsRequest.build(request, **kwargs)
        data = await self._client.post(f"sessions/{session_id}/approvals", json=body)
        return SessionApprovalsResponse.model_validate(data)

    async def list_queue(self, session_id: str) -> SessionQueueResponse:
        return SessionQueueResponse.model_validate(await self._client.get(f"sessions/{session_id}/queue"))

    async def queue_message(self, session_id: str, input: str) -> SessionQueuedMessageResponse:
        data = await self._client.post(f"sessions/{session_id}/queue", json={"input": input})
        return SessionQueuedMessageResponse.model_validate(data)

    async def edit_queued_message(
        self, session_id: str, queued_message_id: str, input: str
    ) -> SessionQueuedMessageResponse:
        data = await self._client.patch(f"sessions/{session_id}/queue/{queued_message_id}", json={"input": input})
        return SessionQueuedMessageResponse.model_validate(data)

    async def delete_queued_message(self, session_id: str, queued_message_id: str) -> SessionQueueResponse:
        data = await self._client.delete(f"sessions/{session_id}/queue/{queued_message_id}")
        return SessionQueueResponse.model_validate(data)

    async def send_queued_message(self, session_id: str, queued_message_id: str) -> SessionResponse:
        """Send a queued message now, interrupting any active run."""
        data = await self._client.post(f"sessions/{session_id}/queue/{queued_message_id}/send", json={})
        return SessionResponse.model_validate(data)

    async def cancel(self, session_id: str) -> SessionResponse:
        data = await self._client.post(f"sessions/{session_id}/cancel", json={})
        return SessionResponse.model_validate(data)

    async def update(
        self,
        session_id: str,
        request: SessionUpdateRequest | Mapping[str, Any] | None = None,
        **kwargs: Any,
    ) -> SessionResponse:
        data = await self._client.patch(f"sessions/{session_id}", json=SessionUpdateRequest.build(request, **kwargs))
        return SessionResponse.model_validate(data)

    async def get_access(self, session_id: str) -> ItemAccessResponse:
        return ItemAccessResponse.model_validate(await self._client.get(f"sessions/{session_id}/access"))

    async def update_access(
        self,
        session_id: str,
        *,
        share: Sequence[Mapping[str, Any]] | None = None,
        remove: Sequence[Mapping[str, Any]] | None = None,
        link: Mapping[str, Any] | None = None,
    ) -> ItemAccessChangeResponse:
        data = await self._client.put(
            f"sessions/{session_id}/access",
            json=item_access_body(share=share, remove=remove, link=link),
        )
        return ItemAccessChangeResponse.model_validate(data)

    async def list_messages(
        self, session_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SessionMessageListResponse:
        return SessionMessageListResponse.model_validate(
            await self._client.get(
                f"sessions/{path_id(session_id)}/messages", params={"page_size": page_size, "cursor": cursor}
            )
        )

    async def archive(
        self, session_id: str, *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            await self._client.post(
                f"sessions/{path_id(session_id)}/archive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    async def unarchive(
        self, session_id: str, *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> ArchiveResponse:
        return ArchiveResponse.model_validate(
            await self._client.post(
                f"sessions/{path_id(session_id)}/unarchive", extra_headers=confirmation_headers(confirmed_warnings)
            )
        )

    async def bulk_archive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            await self._client.post(
                "sessions/bulk-archive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def bulk_unarchive(
        self, item_ids: str | Sequence[str], *, confirmed_warnings: str | Sequence[str] | None = None
    ) -> BulkArchiveResponse:
        return BulkArchiveResponse.model_validate(
            await self._client.post(
                "sessions/bulk-unarchive",
                json={"item_ids": id_list(item_ids)},
                extra_headers=confirmation_headers(confirmed_warnings),
            )
        )

    async def delete(self, session_id: str) -> SessionDeleteResponse:
        return SessionDeleteResponse.model_validate(await self._client.delete(f"sessions/{path_id(session_id)}"))

    async def get_histogram(
        self, agent_id: str, *, days: int | None = None, timezone: str | None = None
    ) -> AgentSessionHistogram:
        return AgentSessionHistogram.model_validate(
            await self._client.get(
                f"agents/{path_id(agent_id)}/sessions/histogram", params={"days": days, "timezone": timezone}
            )
        )

    async def get_stats(self, *, team_id: str | None = None, timezone: str | None = None) -> SessionStats:
        return SessionStats.model_validate(
            await self._client.get("sessions/stats", params={"team_id": team_id, "timezone": timezone})
        )

    async def list_subagents(
        self, session_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SessionSubagentListResponse:
        return SessionSubagentListResponse.model_validate(
            await self._client.get(
                f"sessions/{path_id(session_id)}/subagents", params={"page_size": page_size, "cursor": cursor}
            )
        )

    async def list_artifacts(
        self, session_id: str, *, page_size: int | None = None, cursor: str | None = None
    ) -> SessionArtifactListResponse:
        return SessionArtifactListResponse.model_validate(
            await self._client.get(
                f"sessions/{path_id(session_id)}/artifacts", params={"page_size": page_size, "cursor": cursor}
            )
        )

    async def get_evaluation(self, session_id: str) -> SessionEvaluationResponse:
        return SessionEvaluationResponse.model_validate(
            await self._client.get(f"sessions/{path_id(session_id)}/evaluation")
        )

    async def update_evaluation_tags(
        self,
        session_id: str,
        *,
        attach: str | Sequence[str] | None = None,
        detach: str | Sequence[str] | None = None,
    ) -> SessionEvaluationTagsResponse:
        fields = {"attach": attach, "detach": detach}
        return SessionEvaluationTagsResponse.model_validate(
            await self._client.patch(
                f"sessions/{path_id(session_id)}/evaluation/tags",
                json={name: id_list(tags) for name, tags in fields.items() if tags is not None},
            )
        )

    async def reorder_queue(
        self,
        session_id: str,
        *,
        queued_message_ids: Sequence[str] | None = None,
        queued_message_id: str | None = None,
        before_queued_message_id: str | None = None,
    ) -> SessionQueueResponse:
        return SessionQueueResponse.model_validate(
            await self._client.patch(
                f"sessions/{path_id(session_id)}/queue/order",
                json=without_none(
                    {
                        "queued_message_ids": None if queued_message_ids is None else id_list(queued_message_ids),
                        "queued_message_id": queued_message_id,
                        "before_queued_message_id": before_queued_message_id,
                    }
                ),
            )
        )
