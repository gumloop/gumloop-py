from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Sequence
from typing import Any

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.resources._wire import comma_separated
from gumloop.resources._wire import path_id
from gumloop.resources._wire import without_none
from gumloop.types import GumballBriefResponse
from gumloop.types import PulseAcceptResponse
from gumloop.types import PulseAction
from gumloop.types import PulseActionStatusResponse
from gumloop.types import PulseFeedResponse
from gumloop.types import PulseSessionResponse
from gumloop.types import PulseSettingsResponse
from gumloop.types import PulseSettingsUpdateRequest
from gumloop.types import PulseUpdateListResponse
from gumloop.types import PulseUpdateStatusResponse


class Pulse:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def get(self) -> PulseFeedResponse:
        return PulseFeedResponse.model_validate(self._client.get("agents/gumball/pulse"))

    def list_updates(
        self,
        *,
        status: str | Sequence[str] | None = None,
        type: str | None = None,
        session_id: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> PulseUpdateListResponse:
        return PulseUpdateListResponse.model_validate(
            self._client.get(
                "agents/gumball/pulse/updates",
                params={
                    "status": comma_separated(status),
                    "type": type,
                    "session_id": session_id,
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    def change_update(
        self, update_id: str, status: str, *, closed_reason: str | None = None
    ) -> PulseUpdateStatusResponse:
        return PulseUpdateStatusResponse.model_validate(
            self._client.patch(
                f"agents/gumball/pulse/updates/{path_id(update_id)}",
                json=without_none({"status": status, "closed_reason": closed_reason}),
            )
        )

    def accept_update(self, update_id: str) -> PulseAcceptResponse:
        return PulseAcceptResponse.model_validate(
            self._client.post(f"agents/gumball/pulse/updates/{path_id(update_id)}/accept", json={})
        )

    def open_update_session(self, update_id: str) -> PulseSessionResponse:
        return PulseSessionResponse.model_validate(
            self._client.post(f"agents/gumball/pulse/updates/{path_id(update_id)}/session", json={})
        )

    def edit_action(self, action_id: str, message: str) -> PulseAction:
        return PulseAction.model_validate(
            self._client.patch(f"agents/gumball/pulse/actions/{path_id(action_id)}", json={"message": message})
        )

    def accept_action(
        self,
        action_id: str,
        *,
        text: str | None = None,
        message: str | None = None,
        open_session: bool | None = None,
    ) -> PulseAcceptResponse:
        return PulseAcceptResponse.model_validate(
            self._client.post(
                f"agents/gumball/pulse/actions/{path_id(action_id)}/accept",
                json=without_none({"text": text, "message": message, "open_session": open_session}),
            )
        )

    def dismiss_action(self, action_id: str, *, never_again: bool | None = None) -> PulseActionStatusResponse:
        return PulseActionStatusResponse.model_validate(
            self._client.post(
                f"agents/gumball/pulse/actions/{path_id(action_id)}/dismiss",
                json=without_none({"never_again": never_again}),
            )
        )

    def restore_action(self, action_id: str) -> PulseActionStatusResponse:
        return PulseActionStatusResponse.model_validate(
            self._client.post(f"agents/gumball/pulse/actions/{path_id(action_id)}/restore", json={})
        )

    def get_brief(self, brief_id: str) -> GumballBriefResponse:
        return GumballBriefResponse.model_validate(self._client.get(f"agents/gumball/pulse/briefs/{path_id(brief_id)}"))

    def get_settings(self) -> PulseSettingsResponse:
        return PulseSettingsResponse.model_validate(self._client.get("agents/gumball/pulse/settings"))

    def update_settings(
        self, request: PulseSettingsUpdateRequest | Mapping[str, Any] | None = None, **kwargs: Any
    ) -> PulseSettingsResponse:
        return PulseSettingsResponse.model_validate(
            self._client.patch(
                "agents/gumball/pulse/settings", json=PulseSettingsUpdateRequest.build(request, **kwargs)
            )
        )


class AsyncPulse:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def get(self) -> PulseFeedResponse:
        return PulseFeedResponse.model_validate(await self._client.get("agents/gumball/pulse"))

    async def list_updates(
        self,
        *,
        status: str | Sequence[str] | None = None,
        type: str | None = None,
        session_id: str | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> PulseUpdateListResponse:
        return PulseUpdateListResponse.model_validate(
            await self._client.get(
                "agents/gumball/pulse/updates",
                params={
                    "status": comma_separated(status),
                    "type": type,
                    "session_id": session_id,
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )

    async def change_update(
        self, update_id: str, status: str, *, closed_reason: str | None = None
    ) -> PulseUpdateStatusResponse:
        return PulseUpdateStatusResponse.model_validate(
            await self._client.patch(
                f"agents/gumball/pulse/updates/{path_id(update_id)}",
                json=without_none({"status": status, "closed_reason": closed_reason}),
            )
        )

    async def accept_update(self, update_id: str) -> PulseAcceptResponse:
        return PulseAcceptResponse.model_validate(
            await self._client.post(f"agents/gumball/pulse/updates/{path_id(update_id)}/accept", json={})
        )

    async def open_update_session(self, update_id: str) -> PulseSessionResponse:
        return PulseSessionResponse.model_validate(
            await self._client.post(f"agents/gumball/pulse/updates/{path_id(update_id)}/session", json={})
        )

    async def edit_action(self, action_id: str, message: str) -> PulseAction:
        return PulseAction.model_validate(
            await self._client.patch(f"agents/gumball/pulse/actions/{path_id(action_id)}", json={"message": message})
        )

    async def accept_action(
        self,
        action_id: str,
        *,
        text: str | None = None,
        message: str | None = None,
        open_session: bool | None = None,
    ) -> PulseAcceptResponse:
        return PulseAcceptResponse.model_validate(
            await self._client.post(
                f"agents/gumball/pulse/actions/{path_id(action_id)}/accept",
                json=without_none({"text": text, "message": message, "open_session": open_session}),
            )
        )

    async def dismiss_action(self, action_id: str, *, never_again: bool | None = None) -> PulseActionStatusResponse:
        return PulseActionStatusResponse.model_validate(
            await self._client.post(
                f"agents/gumball/pulse/actions/{path_id(action_id)}/dismiss",
                json=without_none({"never_again": never_again}),
            )
        )

    async def restore_action(self, action_id: str) -> PulseActionStatusResponse:
        return PulseActionStatusResponse.model_validate(
            await self._client.post(f"agents/gumball/pulse/actions/{path_id(action_id)}/restore", json={})
        )

    async def get_brief(self, brief_id: str) -> GumballBriefResponse:
        return GumballBriefResponse.model_validate(
            await self._client.get(f"agents/gumball/pulse/briefs/{path_id(brief_id)}")
        )

    async def get_settings(self) -> PulseSettingsResponse:
        return PulseSettingsResponse.model_validate(await self._client.get("agents/gumball/pulse/settings"))

    async def update_settings(
        self, request: PulseSettingsUpdateRequest | Mapping[str, Any] | None = None, **kwargs: Any
    ) -> PulseSettingsResponse:
        return PulseSettingsResponse.model_validate(
            await self._client.patch(
                "agents/gumball/pulse/settings", json=PulseSettingsUpdateRequest.build(request, **kwargs)
            )
        )
