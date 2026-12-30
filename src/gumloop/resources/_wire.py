from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Sequence
from datetime import date
from typing import Any
from urllib.parse import quote


def path_id(value: str) -> str:
    return quote(value, safe="")


def id_list(values: str | Sequence[str]) -> list[str]:
    return [values] if isinstance(values, str) else list(values)


def without_none(fields: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in fields.items() if value is not None}


def comma_separated(values: str | Sequence[str] | None) -> str | None:
    if values is None or isinstance(values, str):
        return values
    return ",".join(values) or None


def iso_date(value: str | date | None) -> str | None:
    return value.isoformat() if isinstance(value, date) else value


def query_values(filters: Mapping[str, Any]) -> dict[str, Any]:
    return {
        name: comma_separated(value) if isinstance(value, (list, tuple)) else iso_date(value)
        for name, value in filters.items()
    }


def confirmation_headers(confirmed_warnings: str | Sequence[str] | None) -> dict[str, str] | None:
    codes = comma_separated(confirmed_warnings)
    return {"Gumloop-Confirmed-Warnings": codes} if codes else None
