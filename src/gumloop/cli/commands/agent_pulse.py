from __future__ import annotations

from typing import Annotated
from typing import Literal

import typer

from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import Args
from gumloop.cli.commands._run import ArgsFile
from gumloop.cli.commands._run import ArgsJson
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import read_request
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import show_fields
from gumloop.types import GumballBriefResponse
from gumloop.types import PulseFeedResponse
from gumloop.types import PulseUpdate
from gumloop.types import PulseUpdateListResponse

pulse_app = typer.Typer(help="Read and answer what Gumball noticed for you.", no_args_is_help=True)

UpdateId = Annotated[str, typer.Argument(help="Pulse update id.")]
ActionId = Annotated[str, typer.Argument(help="Suggested action id.")]

show_accepted = show_fields("id", "status", "session_id", "queue_position")
show_status = show_fields("id", "status")
show_settings = show_fields("enabled", "meeting_prep", "delivery", "model_name")


def _print_update(update: PulseUpdate) -> None:
    print_line(f"{update.title}{' (urgent)' if update.urgent else ''}")
    print_line(f"  {update.id}\t{update.type}\t{update.status}")
    print_line(f"  {update.summary}")
    for action in update.actions:
        print_line(f"  action {action.id}\t{action.status}\t{action.title}")


def _show_feed(feed: PulseFeedResponse) -> None:
    updates = [*([feed.morning_brief] if feed.morning_brief else []), *feed.meeting_preps, *feed.updates]
    for update in updates:
        _print_update(update)
    if not updates:
        print_line("Nothing new.")


def _show_updates(response: PulseUpdateListResponse) -> None:
    for update in response.data:
        _print_update(update)
    if not response.data:
        print_line("No updates found.")
    print_next_cursor(response.next_cursor)


@pulse_app.command("get")
def get_pulse(ctx: typer.Context, json_output: JsonOutput = False) -> None:
    """Show today's brief, meeting prep and open updates."""
    run_command(ctx, lambda client: client.agents.pulse.get(), json_output, _show_feed)


def _show_brief(response: GumballBriefResponse) -> None:
    brief = response.brief
    show_fields("id", "type", "title", "summary", "session_id", "window_start", "window_end", "created_at")(brief)
    if brief.document:
        print_line("")
        print_line(brief.document)


@pulse_app.command("brief")
def get_brief(
    ctx: typer.Context,
    brief_id: Annotated[str, typer.Argument(help="Brief id.")],
    json_output: JsonOutput = False,
) -> None:
    """Read one of Gumball's briefs in full."""
    run_command(ctx, lambda client: client.agents.pulse.get_brief(brief_id), json_output, _show_brief)


@pulse_app.command("updates")
def list_updates(
    ctx: typer.Context,
    status: Annotated[
        list[str] | None, typer.Option("--status", help="open, held or closed. Comma-separated or repeated.")
    ] = None,
    update_type: Annotated[
        str | None, typer.Option("--type", help="update, morning_brief, meeting_prep or weekly_review.")
    ] = None,
    session_id: Annotated[str | None, typer.Option("--session-id", help="Only updates from this session.")] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List updates, open ones by default."""
    run_command(
        ctx,
        lambda client: client.agents.pulse.list_updates(
            status=status, type=update_type, session_id=session_id, page_size=limit, cursor=cursor
        ),
        json_output,
        _show_updates,
    )


@pulse_app.command("change-update")
def change_update(
    ctx: typer.Context,
    update_id: UpdateId,
    status: Annotated[Literal["open", "closed"], typer.Argument(help="New status.")],
    closed_reason: Annotated[
        Literal["resolved", "dismissed", "acted"] | None,
        typer.Option("--reason", help="Why it is closed. Needed with closed."),
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """Close an update, or open it again."""
    run_command(
        ctx,
        lambda client: client.agents.pulse.change_update(update_id, status, closed_reason=closed_reason),
        json_output,
        show_fields("id", "status", "closed_reason"),
    )


@pulse_app.command("accept-update")
def accept_update(ctx: typer.Context, update_id: UpdateId, yes: Yes = False, json_output: JsonOutput = False) -> None:
    """Let Gumball do an update's next step."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.pulse.accept_update(update_id),
        warning=f"This lets Gumball act on update {update_id}, which uses credits.",
        yes=yes,
        json_output=json_output,
        show=show_accepted,
    )


@pulse_app.command("open-session")
def open_session(ctx: typer.Context, update_id: UpdateId, json_output: JsonOutput = False) -> None:
    """Open a session about an update."""
    run_command(
        ctx,
        lambda client: client.agents.pulse.open_update_session(update_id),
        json_output,
        show_fields("session_id"),
    )


@pulse_app.command("edit-action")
def edit_action(
    ctx: typer.Context,
    action_id: ActionId,
    message: Annotated[str, typer.Option("--message", help="What to tell Gumball.")],
    json_output: JsonOutput = False,
) -> None:
    """Change what a suggested action tells Gumball."""
    run_command(
        ctx,
        lambda client: client.agents.pulse.edit_action(action_id, message),
        json_output,
        show_fields("id", "status", "title", "message"),
    )


@pulse_app.command("accept-action")
def accept_action(
    ctx: typer.Context,
    action_id: ActionId,
    text: Annotated[str | None, typer.Option("--text", help="Your version of the text it sends.")] = None,
    message: Annotated[
        str | None, typer.Option("--message", help="What to tell Gumball when it opens a session.")
    ] = None,
    open_chat: Annotated[
        bool, typer.Option("--open-session", help="Talk about it in a session instead of doing it.")
    ] = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Do a suggested action, such as sending the message it drafted."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.pulse.accept_action(
            action_id, text=text, message=message, open_session=open_chat or None
        ),
        warning=f"This does suggested action {action_id}. If it sends a message, the message is sent.",
        yes=yes or open_chat,
        json_output=json_output,
        show=show_accepted,
    )


@pulse_app.command("dismiss-action")
def dismiss_action(
    ctx: typer.Context,
    action_id: ActionId,
    never_again: Annotated[bool, typer.Option("--never-again", help="Stop suggesting ones like it.")] = False,
    json_output: JsonOutput = False,
) -> None:
    """Dismiss a suggested action."""
    run_command(
        ctx,
        lambda client: client.agents.pulse.dismiss_action(action_id, never_again=never_again or None),
        json_output,
        show_status,
    )


@pulse_app.command("restore-action")
def restore_action(ctx: typer.Context, action_id: ActionId, json_output: JsonOutput = False) -> None:
    """Bring a dismissed action back."""
    run_command(ctx, lambda client: client.agents.pulse.restore_action(action_id), json_output, show_status)


@pulse_app.command("settings")
def get_settings(ctx: typer.Context, json_output: JsonOutput = False) -> None:
    """Show Pulse settings."""
    run_command(ctx, lambda client: client.agents.pulse.get_settings(), json_output, show_settings)


@pulse_app.command(
    "set-settings", epilog="Example:\n  gumloop agents pulse set-settings --args-json '{\"enabled\":false}'"
)
def update_settings(
    ctx: typer.Context,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Change Pulse settings. JSON takes enabled, meeting_prep, delivery and model_name."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(ctx, lambda client: client.agents.pulse.update_settings(request), json_output, show_settings)
