from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Annotated
from typing import NoReturn
from typing import cast
from uuid import uuid4

import httpx
import typer
from pydantic import ValidationError
from rich.markup import escape as escape_markup

from gumloop import GumloopError
from gumloop.cli.commands._archive import add_archive_commands
from gumloop.cli.commands._args_input import resolve_json_args
from gumloop.cli.commands._item_access import apply_item_access
from gumloop.cli.commands._item_access import json_option
from gumloop.cli.commands._item_access import link_option
from gumloop.cli.commands._item_access import link_role_option
from gumloop.cli.commands._item_access import organization_option
from gumloop.cli.commands._item_access import remove_option
from gumloop.cli.commands._item_access import remove_team_option
from gumloop.cli.commands._item_access import share_option
from gumloop.cli.commands._item_access import share_team_option
from gumloop.cli.commands._item_access import show_item_access
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._session_credits import print_session_credits
from gumloop.cli.commands._session_files import read_file
from gumloop.cli.commands._session_files import validate_file
from gumloop.cli.commands._session_stream import print_session_stream
from gumloop.cli.commands._table import format_number
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._text_input import resolve_text_input
from gumloop.cli.commands.session_details import session_details_app
from gumloop.cli.commands.session_queue import queue_app
from gumloop.cli.console import console
from gumloop.cli.console import print_json
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error
from gumloop.types import Session
from gumloop.types import SessionAttachment
from gumloop.types import SessionMessageListResponse
from gumloop.types import SessionResponse

sessions_app = typer.Typer(
    help="Create, inspect, continue, and share Gumloop agent sessions.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
sessions_app.add_typer(queue_app, name="queue")
sessions_app.add_typer(session_details_app)


def _print_reply(session: Session) -> None:
    if session.messages:
        console.print(f"  messages: {len(session.messages)}")
    if session.response:
        console.print("  response:", markup=False, highlight=False)
        console.print(f"    {session.response}", markup=False, highlight=False)
    for file in session.response_files:
        name = file.get("display_filename") or file.get("filename") or ""
        console.print(f"  file: {name}", markup=False, highlight=False)


def _exit_without_reply(session_id: str, error: httpx.HTTPError, *, json_output: bool) -> NoReturn:
    reason = str(error).rstrip(".") or type(error).__name__
    exit_with_error(
        GumloopError(
            f"No full reply arrived ({reason}). The session may have started. Check it with"
            f" `gumloop sessions get {session_id}`. To try again, pass --session-id {session_id} so a second one never"
            " starts."
        ),
        json_output=json_output,
    )


@sessions_app.command(
    "create",
    epilog=(
        "Examples:\n"
        "  gumloop sessions create agent_abc --input 'Hello!'\n"
        "  gumloop sessions create agent_abc --name 'Invoice 4471' --input 'Reconcile invoice 4471'\n"
        "  echo 'Hi from a file' | gumloop sessions create agent_abc --input-stdin -\n"
        "  gumloop sessions create agent_abc --version-id version_123 --model auto --input 'Try this draft' --stream"
    ),
)
def create_session(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="Agent id to start a session with.")],
    input_text: Annotated[
        str | None,
        typer.Option("--input", help="Initial user message."),
    ] = None,
    input_stdin: Annotated[
        str | None,
        typer.Option("--input-stdin", help="Use '-' to read the initial message from stdin.", metavar="-"),
    ] = None,
    session_id: Annotated[
        str | None,
        typer.Option("--session-id", help="Id for the new session. Reuse it to try again without starting a second."),
    ] = None,
    name: Annotated[
        str | None,
        typer.Option("--name", help="Session name shown in the sidebar (1-256 characters)."),
    ] = None,
    incognito: Annotated[
        bool,
        typer.Option("--incognito", help="Run the session incognito: nothing is saved."),
    ] = False,
    version_id: Annotated[
        str | None, typer.Option("--version-id", help="Run a draft or an earlier version of the agent.")
    ] = None,
    model: Annotated[str | None, typer.Option("--model", help="Run this session on another model.")] = None,
    effort: Annotated[
        str | None, typer.Option("--effort", help="How hard the model thinks, such as low, medium or high.")
    ] = None,
    fallback_models: Annotated[
        list[str] | None, typer.Option("--fallback-model", help="Model to try if --model fails. Repeatable.")
    ] = None,
    metadata_json: Annotated[
        str | None, typer.Option("--metadata-json", help="Session metadata as a JSON object.")
    ] = None,
    stream: Annotated[
        bool, typer.Option("--stream", help="Stream events; --json emits NDJSON with resume cursors.")
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Start a new agent session, optionally with an initial message."""
    cli: CliContext = ctx.obj
    session_id = session_id or str(uuid4())

    try:
        if name is not None and not name.strip():
            raise GumloopError("Pass a non-empty --name.")
        message = resolve_text_input(input_text, input_stdin)
        metadata = (
            resolve_json_args(inline=metadata_json, file_path=None, stdin_marker=None)
            if metadata_json is not None
            else None
        )
        run_options = {
            "agent_version_id": version_id,
            "model_name": model,
            "reasoning_effort": effort,
            "fallback_models": fallback_models or None,
        }
        if stream:
            if not message:
                raise GumloopError("Pass --input or --input-stdin with text to start a stream.")
            print_session_stream(
                cli,
                lambda client: client.sessions.stream(
                    agent_id,
                    input=message,
                    session_id=session_id,
                    name=name,
                    metadata=metadata,
                    incognito=True if incognito else None,
                    **run_options,
                ),
                json_output=json_output,
            )
            return

        # cast narrows SessionResponse | Iterator to the non-streaming branch
        # (we never pass stream=True).
        response = cast(
            SessionResponse,
            cli.call_with_refresh(
                lambda client: client.sessions.create(
                    agent_id,
                    input=message,
                    session_id=session_id,
                    name=name,
                    incognito=True if incognito else None,
                    metadata=metadata,
                    **run_options,
                )
            ),
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)
    except httpx.HTTPError as error:
        _exit_without_reply(session_id, error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    # Header line uses markup=True; escape the server-supplied id.
    # Data rows use markup=False. Table cells default to markup=True so
    # message bodies go through rich.text.Text.
    session = response.session
    console.print(f"[bold]Session {escape_markup(session.id)}[/bold]", markup=True, highlight=False)
    for field in ("name", "agent_id", "agent_name", "state", "created_at"):
        value = getattr(session, field, None)
        if value not in (None, ""):
            console.print(f"  {field}: {value}", markup=False, highlight=False)
    if session.incognito:
        console.print("  incognito: on (nothing is saved)", markup=False, highlight=False)
    _print_reply(session)


@sessions_app.command(
    "list",
    epilog=(
        "Examples:\n"
        "  gumloop sessions list agent_abc --state completed --limit 50 --json\n"
        "  gumloop sessions list agent_abc --search 'invoice' --sort oldest\n"
        "  gumloop sessions list agent_abc --type api --creator user_123\n"
        "  gumloop sessions list agent_abc --parent session_abc"
    ),
)
def list_sessions(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="Agent id whose sessions should be listed.")],
    search: Annotated[
        str | None,
        typer.Option("--search", help="Search session name and content."),
    ] = None,
    state: Annotated[
        str | None,
        typer.Option("--state", help="Filter by state (e.g. completed, failed, processing, idle)."),
    ] = None,
    type_filter: Annotated[
        str | None,
        typer.Option("--type", help="Filter by session type (e.g. api, chat, slack)."),
    ] = None,
    creator: Annotated[
        str | None,
        typer.Option("--creator", help="Filter by creator user id."),
    ] = None,
    trigger_id: Annotated[
        str | None,
        typer.Option("--trigger-id", help="Filter by originating trigger id."),
    ] = None,
    parent_session_id: Annotated[
        str | None,
        typer.Option("--parent", help="List the subagent sessions this session spawned."),
    ] = None,
    sort_order: Annotated[
        str | None,
        typer.Option("--sort", help="Sort order (e.g. newest, oldest, credits_desc, name_asc)."),
    ] = None,
    limit: Annotated[
        int | None,
        typer.Option("--limit", help="Maximum number of sessions to return."),
    ] = None,
    cursor: Annotated[
        str | None,
        typer.Option("--cursor", help="Pagination cursor from a previous list call."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """List an agent's sessions with search, filters, and sort."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(
            lambda client: client.sessions.list(
                agent_id,
                search=search,
                state=state,
                type=type_filter,
                creator_user_id=creator,
                trigger_id=trigger_id,
                parent_session_id=parent_session_id,
                sort_order=sort_order,
                page_size=limit,
                cursor=cursor,
            )
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    if not response.sessions:
        console.print("No sessions found.")
    else:
        console.print("ID", "STATE", "TYPE", "CREDITS", "NAME", "CREATED", sep="\t", soft_wrap=True)
        for session in response.sessions:
            console.print(
                session.id,
                session.state or "",
                session.type or "",
                format_number(session.usage.credit_cost) if session.usage else "",
                session.name or "",
                session.created_at or "",
                sep="\t",
                soft_wrap=True,
                markup=False,
                highlight=False,
            )

    if response.next_cursor:
        console.print(f"\n[dim]Next cursor:[/dim] {escape_markup(response.next_cursor)}")


@sessions_app.command("get", epilog="Example:\n  gumloop sessions get session_abc --json")
def get_session(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session id to retrieve.")],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Show one session's state and recent messages."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.sessions.retrieve(session_id))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    session = response.session
    console.print(f"[bold]Session {escape_markup(session.id)}[/bold]", markup=True, highlight=False)
    for field in ("name", "agent_id", "agent_name", "agent_version_id", "state", "created_at", "parent_session_id"):
        value = getattr(session, field, None)
        if value not in (None, ""):
            console.print(f"  {field}: {value}", markup=False, highlight=False)
    if session.incognito:
        console.print("  incognito: on (nothing is saved)", markup=False, highlight=False)
    if session.models_used:
        print_line(f"  models_used: {', '.join(session.models_used)}")
    if session.model_refusal:
        print_line(f"  The model picked for this session could not be used: {session.model_refusal.replace('_', ' ')}")
    _print_reply(session)
    parts = [part for m in session.messages for part in (m.parts or []) if part.get("child_session_id")]
    launches = [part for part in parts if part.get("type") == "subagent_invocation"]
    delivered = {
        part["child_session_id"]: ((part.get("result") or {}).get("result") or {}).get("status")
        for part in parts
        if part.get("toolName") == "subagent_result"
    }
    if launches:
        console.print(f"  subagents: {len(launches)} (gumloop sessions get <id> for its current state)")
        for part in launches:
            result = part.get("result") or {}
            args = result.get("args") or {}
            child_id = part["child_session_id"]
            if args.get("is_background"):
                status = delivered.get(child_id) or "background"
            else:
                status = (result.get("result") or {}).get("status") or part.get("toolCallState") or ""
            console.print(f"  - {child_id}\t{status}\t{args.get('name') or ''}", markup=False, highlight=False)
    print_session_credits(session.usage)


def _show_messages(response: SessionMessageListResponse) -> None:
    if not response.data:
        print_line("No messages found.")
    for message in response.data:
        print_line(f"[{message.role or 'unknown'}] {message.created_at or ''}")
        if message.text:
            print_line(message.text)
        for file in message.files:
            print_line(f"  file: {file.get('display_filename') or file.get('filename') or ''}")
    print_next_cursor(response.next_cursor)


@sessions_app.command("messages", epilog="Example:\n  gumloop sessions messages session_abc --limit 50")
def list_session_messages(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session id to read.")],
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """Page through a long session's messages."""
    run_command(
        ctx,
        lambda client: client.sessions.list_messages(session_id, page_size=limit, cursor=cursor),
        json_output,
        _show_messages,
    )


@sessions_app.command(
    "send",
    epilog=(
        "Examples:\n"
        "  gumloop sessions send session_abc --input 'follow-up question'\n"
        "  cat next-turn.txt | gumloop sessions send session_abc --input-stdin -"
    ),
)
def send_session(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session id to send a message to.")],
    input_text: Annotated[
        str | None,
        typer.Option("--input", help="Message text to send."),
    ] = None,
    input_stdin: Annotated[
        str | None,
        typer.Option("--input-stdin", help="Use '-' to read the message from stdin.", metavar="-"),
    ] = None,
    files: Annotated[
        list[Path] | None, typer.Option("--file", help="Upload and attach a local file. Repeatable.")
    ] = None,
    stream: Annotated[
        bool, typer.Option("--stream", help="Stream events; --json emits NDJSON with resume cursors.")
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Send a follow-up message to an existing session."""
    cli: CliContext = ctx.obj

    try:
        message = resolve_text_input(input_text, input_stdin)
        if not message:
            raise GumloopError("Pass --input or --input-stdin with text to send.")

        uploads = [validate_file(path) for path in files or []]
        if len({path.name for path in uploads}) != len(uploads):
            raise GumloopError("Attached files must have different names; rename duplicate filenames before sending.")
        attachments = []
        for path in uploads:
            content = read_file(path)
            uploaded = cli.call_with_refresh(
                lambda client, path=path, content=content: client.sessions.upload_file(
                    session_id, path.name, content, media_type=mimetypes.guess_type(path.name)[0]
                )
            )
            del content
            attachments.append(SessionAttachment(file_name=uploaded.file_name, media_type=uploaded.media_type))

        if stream:
            print_session_stream(
                cli,
                lambda client: client.sessions.stream_message(
                    session_id,
                    input=message,
                    attachments=attachments or None,
                ),
                json_output=json_output,
            )
            return

        response = cast(
            SessionResponse,
            cli.call_with_refresh(
                lambda client: client.sessions.send(session_id, input=message, attachments=attachments or None)
            ),
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    session = response.session
    if not session:
        console.print("[green]Message sent.[/green]")
        return

    console.print(f"[bold]Session {escape_markup(session.id)}[/bold]", markup=True, highlight=False)
    for field in ("name", "agent_id", "agent_name", "state", "created_at"):
        value = getattr(session, field, None)
        if value not in (None, ""):
            console.print(f"  {field}: {value}", markup=False, highlight=False)
    if session.incognito:
        console.print("  incognito: on (nothing is saved)", markup=False, highlight=False)
    _print_reply(session)


@sessions_app.command(
    "resume", epilog="Example:\n  gumloop sessions resume session_abc --cursor 'cursor_from_stream' --json"
)
def resume_session(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session to reconnect to.")],
    cursor: Annotated[str, typer.Option("--cursor", help="Last stream_cursor received; replay starts after it.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit session events as NDJSON.")] = False,
) -> None:
    """Resume an event stream after a disconnect without sending another message."""
    cli: CliContext = ctx.obj
    try:
        if not cursor.strip():
            raise GumloopError("Pass a non-empty --cursor.")
        print_session_stream(
            cli, lambda client: client.sessions.resume_stream(session_id, cursor), json_output=json_output
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)


@sessions_app.command(
    "approvals", epilog="Example:\n  gumloop sessions approvals session_abc --args-file responses.json --json"
)
def resolve_session_approvals(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session with pending approvals or human input.")],
    args_json: Annotated[str | None, typer.Option("--args-json", help="JSON object with approval_responses.")] = None,
    args_file: Annotated[str | None, typer.Option("--args-file", help="File containing the request JSON.")] = None,
    args: Annotated[str | None, typer.Option("--args", help="Use '-' to read request JSON from stdin.")] = None,
    json_output: Annotated[
        bool, typer.Option("--json", help="Print the session and resolution results as JSON.")
    ] = False,
) -> None:
    """Accept/reject pending requests or submit human-input form values."""
    cli: CliContext = ctx.obj
    try:
        request = resolve_json_args(inline=args_json, file_path=args_file, stdin_marker=args)
        response = cli.call_with_refresh(lambda client: client.sessions.resolve_approvals(session_id, request))
    except (GumloopError, ValidationError) as error:
        exit_with_error(error, json_output=json_output)
    if json_output:
        print_json(response)
    else:
        for result in response.results:
            console.print(
                result.action_request_id, result.action, result.outcome, sep="\t", markup=False, highlight=False
            )


@sessions_app.command("upload", epilog="Example:\n  gumloop sessions upload session_abc report.pdf --json")
def upload_session_file(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session to upload into.")],
    path: Annotated[Path, typer.Argument(help="Local file to upload.")],
    media_type: Annotated[str | None, typer.Option("--media-type", help="Override the file's media type.")] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print the stored file reference as JSON.")] = False,
) -> None:
    """Upload a file without sending a message."""
    cli: CliContext = ctx.obj
    try:
        path = validate_file(path)
        content = read_file(path)
        response = cli.call_with_refresh(
            lambda client: client.sessions.upload_file(
                session_id, path.name, content, media_type=media_type or mimetypes.guess_type(path.name)[0]
            )
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)
    if json_output:
        print_json(response)
    else:
        console.print(response.file_name, markup=False, highlight=False)


@sessions_app.command("rename", epilog="Example:\n  gumloop sessions rename session_abc 'Q3 planning'")
def rename_session(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session id to rename.")],
    name: Annotated[str, typer.Argument(help="New session name (1-256 characters).")],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Rename a session."""
    cli: CliContext = ctx.obj
    try:
        if not name.strip():
            raise GumloopError("Pass a non-empty name.")
        response = cli.call_with_refresh(lambda client: client.sessions.update(session_id, name=name))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Renamed[/green] session {escape_markup(session_id)} to ", markup=True, end="")
    console.print(response.session.name or name, markup=False, highlight=False)


@sessions_app.command("cancel", epilog="Example:\n  gumloop sessions cancel session_abc")
def cancel_session(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session id to cancel.")],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Cancel an in-flight session."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.sessions.cancel(session_id))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Cancelled[/green] session {session_id}")


@sessions_app.command("access", epilog="Example:\n  gumloop sessions access session_abc --json")
def session_access(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session id.")],
    json_output: Annotated[bool, json_option()] = False,
) -> None:
    """Show who can access a session."""
    show_item_access(
        ctx,
        json_output=json_output,
        read=lambda client: client.sessions.get_access(session_id),
    )


@sessions_app.command(
    "set-access",
    epilog="Example:\n  gumloop sessions set-access session_abc --share ada@example.com:viewer --link anyone",
)
def set_session_access(
    ctx: typer.Context,
    session_id: Annotated[str, typer.Argument(help="Session id.")],
    share: Annotated[list[str] | None, share_option()] = None,
    remove: Annotated[list[str] | None, remove_option()] = None,
    share_team: Annotated[list[str] | None, share_team_option()] = None,
    remove_team: Annotated[list[str] | None, remove_team_option()] = None,
    organization: Annotated[str | None, organization_option()] = None,
    link: Annotated[str | None, link_option()] = None,
    link_role: Annotated[str | None, link_role_option()] = None,
    json_output: Annotated[bool, json_option()] = False,
) -> None:
    """Change who can access a session."""
    apply_item_access(
        ctx,
        share=share,
        remove=remove,
        share_team=share_team,
        remove_team=remove_team,
        organization=organization,
        link=link,
        link_role=link_role,
        json_output=json_output,
        update=lambda client, parsed: client.sessions.update_access(
            session_id,
            share=parsed.share,
            remove=parsed.remove,
            link=parsed.link,
        ),
    )


add_archive_commands(sessions_app, "session", lambda client: client.sessions)
