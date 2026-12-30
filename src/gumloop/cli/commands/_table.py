from __future__ import annotations

from collections.abc import Iterable
from collections.abc import Sequence

from rich.markup import escape as escape_markup

from gumloop.cli.console import console


def format_number(value: float | None) -> str:
    return "" if value is None else f"{value:.2f}".rstrip("0").rstrip(".")


def print_line(text: str) -> None:
    console.print(text, markup=False, highlight=False, soft_wrap=True)


def print_rows(columns: Sequence[str], rows: Iterable[Sequence[str | None]]) -> None:
    for row in (columns, *rows):
        print_line("\t".join(value or "" for value in row))


def print_next_cursor(cursor: str | None) -> None:
    if cursor:
        console.print(f"\n[dim]Next cursor:[/dim] {escape_markup(cursor)}")
