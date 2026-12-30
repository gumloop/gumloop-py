from __future__ import annotations

from typing import Annotated

import typer

from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.cli.commands.session_queue import queue_app
from gumloop.cli.errors import exit_with_error
from gumloop.types import SessionEvaluationResponse

session_details_app = typer.Typer()
SessionId = Annotated[str, typer.Argument(help="Session id.")]


@session_details_app.command("delete")
def delete_session(
    ctx: typer.Context, session_id: SessionId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Delete an incognito session. Archive any other session instead."""
    run_confirmed_command(
        ctx,
        lambda client: client.sessions.delete(session_id),
        warning=f"This deletes incognito session {session_id}. You cannot undo it.",
        yes=yes,
        json_output=json_output,
        show=lambda _: print_line(f"Deleted session {session_id}."),
    )


@session_details_app.command("subagents")
def list_subagents(
    ctx: typer.Context,
    session_id: SessionId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the subagent sessions a session started."""
    run_command(
        ctx,
        lambda client: client.sessions.list_subagents(session_id, page_size=limit, cursor=cursor),
        json_output,
        show_items("session_id", "state", "agent_name", "name", "error_message", empty="No subagents found."),
    )


@session_details_app.command("artifacts")
def list_artifacts(
    ctx: typer.Context,
    session_id: SessionId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the files a session made."""
    run_command(
        ctx,
        lambda client: client.sessions.list_artifacts(session_id, page_size=limit, cursor=cursor),
        json_output,
        show_items("id", "filename", "created_at", empty="No artifacts found."),
    )


def _show_evaluation(response: SessionEvaluationResponse) -> None:
    results = [
        *([("Agent evaluation", response.evaluation)] if response.evaluation else []),
        *((result.name or "Organization evaluation", result) for result in response.organization_evaluations),
    ]
    if not results:
        print_line("This session has no evaluation yet.")
    for name, result in results:
        print_line(name)
        show_fields("status", "grade", "summary", "applied_tags")(result)


@session_details_app.command("evaluation")
def get_evaluation(ctx: typer.Context, session_id: SessionId, json_output: JsonOutput = False) -> None:
    """Show how a session was graded."""
    run_command(ctx, lambda client: client.sessions.get_evaluation(session_id), json_output, _show_evaluation)


@session_details_app.command("tag", epilog="Example:\n  gumloop sessions tag session_abc --add refund --remove spam")
def update_tags(
    ctx: typer.Context,
    session_id: SessionId,
    attach: Annotated[list[str] | None, typer.Option("--add", help="Tag to add. Repeatable.")] = None,
    detach: Annotated[list[str] | None, typer.Option("--remove", help="Tag to remove. Repeatable.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Add or remove evaluation tags on a session."""
    if not attach and not detach:
        exit_with_error(GumloopError("Pass at least one --add or --remove."), json_output=json_output)
    run_command(
        ctx,
        lambda client: client.sessions.update_evaluation_tags(session_id, attach=attach or None, detach=detach or None),
        json_output,
        show_fields("session_id", "applied_tags"),
    )


@queue_app.command("reorder", epilog="Example:\n  gumloop sessions queue reorder session_abc message_2 message_1")
def reorder_queue(
    ctx: typer.Context,
    session_id: SessionId,
    message_ids: Annotated[
        list[str], typer.Argument(help="Every queued message id in the new order, or one id to move.")
    ],
    before: Annotated[
        str | None, typer.Option("--before", help="With one id: put it in front of this message. Omit to put it last.")
    ] = None,
    move: Annotated[bool, typer.Option("--move", help="Move the one id given and keep the rest in order.")] = False,
    json_output: JsonOutput = False,
) -> None:
    """Reorder queued messages, or move one of them."""
    moves_one = move or before is not None
    if moves_one and len(message_ids) != 1:
        exit_with_error(GumloopError("Pass one message id with --move or --before."), json_output=json_output)
    run_command(
        ctx,
        lambda client: (
            client.sessions.reorder_queue(session_id, queued_message_id=message_ids[0], before_queued_message_id=before)
            if moves_one
            else client.sessions.reorder_queue(session_id, queued_message_ids=message_ids)
        ),
        json_output,
        show_items("id", "state", "position", "input", empty="No queued messages.", items=lambda r: r.queue),
    )
