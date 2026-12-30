from __future__ import annotations

from collections.abc import Callable
from typing import Annotated
from typing import Any
from typing import TypeVar

import httpx
import typer
from pydantic import BaseModel
from pydantic import ValidationError

from gumloop import Gumloop
from gumloop import GumloopError
from gumloop.cli.commands._args_input import resolve_json_args
from gumloop.cli.commands._confirmation import call_with_review
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.console import console
from gumloop.cli.console import print_json
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error

AgentId = Annotated[str, typer.Argument(help="Agent id.")]
ArgsJson = Annotated[str | None, typer.Option("--args-json", help="Request as a JSON object.")]
ArgsFile = Annotated[str | None, typer.Option("--args-file", help="File containing request JSON.")]
Args = Annotated[str | None, typer.Option("--args", help="Use '-' to read request JSON from stdin.")]
JsonOutput = Annotated[bool, typer.Option("--json", help="Print compact JSON for scripting.")]
Limit = Annotated[int | None, typer.Option("--limit", min=1, max=100, help="Maximum number of rows to return.")]
Cursor = Annotated[str | None, typer.Option("--cursor", help="Pagination cursor from a previous call.")]

T = TypeVar("T", bound=BaseModel)


def read_request(inline: str | None, path: str | None, stdin: str | None, json_output: bool) -> dict[str, Any]:
    try:
        return resolve_json_args(inline=inline, file_path=path, stdin_marker=stdin)
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)


def run_command(
    ctx: typer.Context,
    operation: Callable[[Gumloop], T],
    json_output: bool,
    show: Callable[[T], None] | None = None,
) -> None:
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(operation)
    except (GumloopError, ValidationError, httpx.HTTPError) as error:
        exit_with_error(error, json_output=json_output)
    _print_response(response, json_output, show)


def run_confirmed_command(
    ctx: typer.Context,
    operation: Callable[[Gumloop], T],
    *,
    warning: str,
    yes: bool,
    json_output: bool,
    show: Callable[[T], None],
) -> None:
    confirm_or_exit(warning=warning, question="Go ahead?", yes=yes, json_output=json_output)
    run_command(ctx, operation, json_output, show)


def run_reviewed_command(
    ctx: typer.Context,
    operation: Callable[[Gumloop, list[str] | None], T],
    *,
    question: str,
    yes: bool,
    json_output: bool,
    show: Callable[[T], None],
) -> None:
    try:
        response = call_with_review(ctx.obj, operation, question=question, yes=yes, json_output=json_output)
    except (GumloopError, ValidationError, httpx.HTTPError) as error:
        exit_with_error(error, json_output=json_output)
    _print_response(response, json_output, show)


def run_done_command(
    ctx: typer.Context, operation: Callable[[Gumloop], None], json_output: bool, *, done: str, result: dict[str, Any]
) -> None:
    cli: CliContext = ctx.obj
    try:
        cli.call_with_refresh(operation)
    except (GumloopError, ValidationError, httpx.HTTPError) as error:
        exit_with_error(error, json_output=json_output)
    if json_output:
        print_json(result)
    else:
        console.print(done, markup=False, highlight=False)


def _print_response(response: T, json_output: bool, show: Callable[[T], None] | None) -> None:
    if json_output:
        print_json(response)
    elif show is not None:
        show(response)
    else:
        console.print_json(data=response.model_dump(mode="json"))
