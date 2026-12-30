from __future__ import annotations

from datetime import datetime

from gumloop._http import AsyncHttpClient
from gumloop._http import HttpClient
from gumloop.resources._wire import iso_date
from gumloop.resources._wire import path_id
from gumloop.types import ArchivedItemListResponse


class ArchivedItems:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    def list(
        self,
        item_type: str,
        *,
        search: str | None = None,
        location_id: str | None = None,
        archived_from: str | datetime | None = None,
        archived_before: str | datetime | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> ArchivedItemListResponse:
        return ArchivedItemListResponse.model_validate(
            self._client.get(
                f"archived-items/{path_id(item_type)}",
                params={
                    "search": search,
                    "location_id": location_id,
                    "archived_from": iso_date(archived_from),
                    "archived_before": iso_date(archived_before),
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )


class AsyncArchivedItems:
    def __init__(self, client: AsyncHttpClient) -> None:
        self._client = client

    async def list(
        self,
        item_type: str,
        *,
        search: str | None = None,
        location_id: str | None = None,
        archived_from: str | datetime | None = None,
        archived_before: str | datetime | None = None,
        page_size: int | None = None,
        cursor: str | None = None,
    ) -> ArchivedItemListResponse:
        return ArchivedItemListResponse.model_validate(
            await self._client.get(
                f"archived-items/{path_id(item_type)}",
                params={
                    "search": search,
                    "location_id": location_id,
                    "archived_from": iso_date(archived_from),
                    "archived_before": iso_date(archived_before),
                    "page_size": page_size,
                    "cursor": cursor,
                },
            )
        )
