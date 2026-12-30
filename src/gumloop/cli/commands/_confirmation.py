"""Ask before a command does something the user cannot undo."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Annotated
from typing import TypeVar

import questionary
import typer

from gumloop import APIStatusError
from gumloop import Gumloop
from gumloop import GumloopError
from gumloop.cli.commands._review import describe_review
from gumloop.cli.console import console
from gumloop.cli.console import error_console
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error

T = TypeVar("T")

Yes = Annotated[
    bool,
    typer.Option("--yes", "-y", help="Do not ask for confirmation. Required with --json or without a terminal."),
]


def can_ask() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def confirm_or_exit(*, warning: str, question: str, yes: bool, json_output: bool) -> None:
    """Return once --yes or a yes answer confirms the action; refuse it when nobody can answer."""
    if yes:
        return

    if json_output or not can_ask():
        exit_with_error(
            GumloopError(f"{warning} Nothing was sent. Pass --yes to confirm."),
            json_output=json_output,
        )

    console.print(warning, markup=False, highlight=False)
    if not questionary.confirm(question, default=False).ask():
        console.print("Cancelled; nothing was sent.")
        raise typer.Exit(1)


def call_with_review(
    cli: CliContext,
    operation: Callable[[Gumloop, list[str] | None], T],
    *,
    question: str,
    yes: bool,
    json_output: bool,
) -> T:
    try:
        return cli.call_with_refresh(lambda client: operation(client, None))
    except APIStatusError as error:
        review = error.details.get("review") or {}
        codes = review.get("required_acknowledgements")
        if error.code != "confirmation_required" or not codes or (json_output and not yes):
            raise
        warning = describe_review(review)

    if yes:
        error_console.print(warning, markup=False, highlight=False)
    elif not can_ask():
        exit_with_error(GumloopError(f"{warning} Nothing changed. Pass --yes to confirm."))
    else:
        console.print(warning, markup=False, highlight=False)
        if not questionary.confirm(question, default=False).ask():
            console.print("Cancelled; nothing changed.")
            raise typer.Exit(1)
    return cli.call_with_refresh(lambda client: operation(client, codes))
