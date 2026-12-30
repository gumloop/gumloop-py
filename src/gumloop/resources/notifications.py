from __future__ import annotations

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.resources._wire import path_id
from gumloop.types import NotificationDestinations
from gumloop.types import NotificationSubscriptionListResponse


class Notifications:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def get_destinations(self, item_type: str, item_id: str, *, group: str | None = None) -> NotificationDestinations:
        return NotificationDestinations.model_validate(
            self._client.get(
                "notifications/destinations", params={"item_type": item_type, "item_id": item_id, "group": group}
            )
        )

    def list_subscriptions(
        self, *, group: str | None = None, page_size: int | None = None, cursor: str | None = None
    ) -> NotificationSubscriptionListResponse:
        return NotificationSubscriptionListResponse.model_validate(
            self._client.get(
                "notifications/subscriptions", params={"group": group, "page_size": page_size, "cursor": cursor}
            )
        )

    def unsubscribe(self, item_type: str, item_id: str, group: str) -> None:
        self._client.delete(f"notifications/subscriptions/{path_id(item_type)}/{path_id(item_id)}/{path_id(group)}")


class AsyncNotifications:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def get_destinations(
        self, item_type: str, item_id: str, *, group: str | None = None
    ) -> NotificationDestinations:
        return NotificationDestinations.model_validate(
            await self._client.get(
                "notifications/destinations", params={"item_type": item_type, "item_id": item_id, "group": group}
            )
        )

    async def list_subscriptions(
        self, *, group: str | None = None, page_size: int | None = None, cursor: str | None = None
    ) -> NotificationSubscriptionListResponse:
        return NotificationSubscriptionListResponse.model_validate(
            await self._client.get(
                "notifications/subscriptions", params={"group": group, "page_size": page_size, "cursor": cursor}
            )
        )

    async def unsubscribe(self, item_type: str, item_id: str, group: str) -> None:
        await self._client.delete(
            f"notifications/subscriptions/{path_id(item_type)}/{path_id(item_id)}/{path_id(group)}"
        )
