from __future__ import annotations

import json
from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Sequence
from enum import Enum
from typing import Any

from rich.markup import escape as escape_markup

from gumloop.cli.console import console


def format_number(value: float | None) -> str:
    return "" if value is None else f"{value:.2f}".rstrip("0").rstrip(".")


def format_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return format_number(value)
    if isinstance(value, Enum):
        return str(value.value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return ", ".join(map(format_cell, value))
    return str(value)


def print_line(text: str) -> None:
    console.print(text, markup=False, highlight=False, soft_wrap=True)


def print_rows(columns: Sequence[str], rows: Iterable[Sequence[str | None]]) -> None:
    for row in (columns, *rows):
        print_line("\t".join(value or "" for value in row))


def print_next_cursor(cursor: str | None) -> None:
    if cursor:
        console.print(f"\n[dim]Next cursor:[/dim] {escape_markup(cursor)}")


def print_items(items: Sequence[Any], fields: Sequence[str], *, empty: str) -> None:
    if not items:
        print_line(empty)
        return
    print_rows(
        [field.replace("_", " ").upper() for field in fields],
        [[format_cell(getattr(item, field)) for field in fields] for item in items],
    )


def show_items(
    *fields: str, empty: str, items: Callable[[Any], Sequence[Any]] = lambda response: response.data
) -> Callable[[Any], None]:
    def show(response: Any) -> None:
        print_items(items(response), fields, empty=empty)
        print_next_cursor(getattr(response, "next_cursor", None))

    return show


def show_fields(*fields: str) -> Callable[[Any], None]:
    def show(response: Any) -> None:
        for field in fields:
            value = format_cell(getattr(response, field))
            if value:
                print_line(f"{field.replace('_', ' ')}: {value}")

    return show
