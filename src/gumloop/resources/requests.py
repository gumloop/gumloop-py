from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from typing import Literal
from uuid import uuid4

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.resources._wire import path_id
from gumloop.types import PendingRequestsResponse
from gumloop.types import RequestCreated
from gumloop.types import RequestDecision
from gumloop.types import RequestListResponse
from gumloop.types import RequestRecipientsResponse
from gumloop.types import RequestResend
from gumloop.types import RequestResponse
from gumloop.types import RequestsDismissed


class Requests:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(
        self,
        *,
        status: str | None = None,
        agent_id: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> RequestListResponse:
        return RequestListResponse.model_validate(
            self._client.get(
                "requests",
                params={"status": status, "agent_id": agent_id, "page_size": page_size, "cursor": cursor},
            )
        )

    def list_pending(self, type: str, **lookup: Any) -> PendingRequestsResponse:
        return PendingRequestsResponse.model_validate(
            self._client.get("requests/pending", params={"type": type, **lookup}, scoped=False)
        )

    def list_recipients(self, type: str, **lookup: Any) -> RequestRecipientsResponse:
        return RequestRecipientsResponse.model_validate(
            self._client.get("requests/recipients", params={"type": type, **lookup}, scoped=False)
        )

    def retrieve(self, request_id: str) -> RequestResponse:
        return RequestResponse.model_validate(self._client.get(f"requests/{path_id(request_id)}"))

    def create(self, type: str, payload: Mapping[str, Any]) -> RequestCreated:
        return RequestCreated.model_validate(
            self._client.post("requests", json={"type": type, "payload": dict(payload)})
        )

    def dismiss_all(self) -> RequestsDismissed:
        return RequestsDismissed.model_validate(self._client.post("requests/dismiss-all", json={}))

    def resend(self, request_id: str, *, attempt_id: str | None = None) -> RequestResend:
        return RequestResend.model_validate(
            self._client.post(
                f"requests/{path_id(request_id)}/resend",
                json={"attempt_id": attempt_id or str(uuid4())},
            )
        )

    def decide(
        self,
        request_id: str,
        action: Literal["accept", "reject", "dismiss", "withdraw"],
        response: Mapping[str, Any] | None = None,
    ) -> RequestDecision:
        return RequestDecision.model_validate(
            self._client.post(
                f"requests/{path_id(request_id)}/{path_id(action)}",
                json=None if response is None else dict(response),
            )
        )


class AsyncRequests:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(
        self,
        *,
        status: str | None = None,
        agent_id: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> RequestListResponse:
        return RequestListResponse.model_validate(
            await self._client.get(
                "requests",
                params={"status": status, "agent_id": agent_id, "page_size": page_size, "cursor": cursor},
            )
        )

    async def list_pending(self, type: str, **lookup: Any) -> PendingRequestsResponse:
        return PendingRequestsResponse.model_validate(
            await self._client.get("requests/pending", params={"type": type, **lookup}, scoped=False)
        )

    async def list_recipients(self, type: str, **lookup: Any) -> RequestRecipientsResponse:
        return RequestRecipientsResponse.model_validate(
            await self._client.get("requests/recipients", params={"type": type, **lookup}, scoped=False)
        )

    async def retrieve(self, request_id: str) -> RequestResponse:
        return RequestResponse.model_validate(await self._client.get(f"requests/{path_id(request_id)}"))

    async def create(self, type: str, payload: Mapping[str, Any]) -> RequestCreated:
        return RequestCreated.model_validate(
            await self._client.post("requests", json={"type": type, "payload": dict(payload)})
        )

    async def dismiss_all(self) -> RequestsDismissed:
        return RequestsDismissed.model_validate(await self._client.post("requests/dismiss-all", json={}))

    async def resend(self, request_id: str, *, attempt_id: str | None = None) -> RequestResend:
        return RequestResend.model_validate(
            await self._client.post(
                f"requests/{path_id(request_id)}/resend",
                json={"attempt_id": attempt_id or str(uuid4())},
            )
        )

    async def decide(
        self,
        request_id: str,
        action: Literal["accept", "reject", "dismiss", "withdraw"],
        response: Mapping[str, Any] | None = None,
    ) -> RequestDecision:
        return RequestDecision.model_validate(
            await self._client.post(
                f"requests/{path_id(request_id)}/{path_id(action)}",
                json=None if response is None else dict(response),
            )
        )
