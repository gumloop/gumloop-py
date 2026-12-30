from __future__ import annotations

from typing import Annotated
from typing import Literal

import typer

from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_done_command
from gumloop.cli.commands._table import show_items

notifications_app = typer.Typer(help="See and stop the reports and alerts sent to you.", no_args_is_help=True)
archived_items_app = typer.Typer(help="Find what was archived.", no_args_is_help=True)

ItemType = Annotated[
    Literal["agent", "organization", "evaluation", "trigger", "source"], typer.Argument(help="Kind of item.")
]
ItemId = Annotated[str, typer.Argument(help="Item id.")]
Limit = Annotated[int | None, typer.Option("--limit", min=1, max=50, help="Maximum number of rows to return.")]
ArchivedLimit = Annotated[int | None, typer.Option("--limit", min=1, max=100, help="Maximum number of rows to return.")]
ArchivedType = Annotated[
    Literal["agents", "skills", "artifacts", "sessions", "user_databases"], typer.Argument(help="Kind of item.")
]
Search = Annotated[str | None, typer.Option("--search", help="Only rows that match this text.")]
LocationId = Annotated[str | None, typer.Option("--location-id", help="Only items filed here.")]
ArchivedFrom = Annotated[str | None, typer.Option("--from", help="Archived at or after this time, ISO with offset.")]
ArchivedBefore = Annotated[str | None, typer.Option("--before", help="Archived before this time, ISO with offset.")]

show_archived = show_items("id", "name", "owner_id", "archived_at", "agent_id", empty="Nothing archived found.")


@notifications_app.command("destinations", epilog="Example:\n  gumloop notifications destinations agent agent_abc")
def get_destinations(
    ctx: typer.Context,
    item_type: ItemType,
    item_id: ItemId,
    group: Annotated[
        Literal["reflection_report"] | None, typer.Option("--group", help="Read this report's delivery settings.")
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """Show where an item's notifications are sent."""
    run_command(ctx, lambda client: client.notifications.get_destinations(item_type, item_id, group=group), json_output)


@notifications_app.command("subscriptions")
def list_subscriptions(
    ctx: typer.Context,
    group: Annotated[
        Literal["impact_report", "evaluation_alert", "reflection_report"] | None,
        typer.Option("--group", help="Only this kind of report."),
    ] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List everything that sends you a report."""
    run_command(
        ctx,
        lambda client: client.notifications.list_subscriptions(group=group, page_size=limit, cursor=cursor),
        json_output,
        show_items("item_type", "item_id", "item_name", "group", "type", empty="Nothing sends you a report."),
    )


@notifications_app.command(
    "unsubscribe", epilog="Example:\n  gumloop notifications unsubscribe agent agent_abc impact_report"
)
def unsubscribe(
    ctx: typer.Context,
    item_type: ItemType,
    item_id: ItemId,
    group: Annotated[str, typer.Argument(help="Kind of report, from subscriptions.")],
    json_output: JsonOutput = False,
) -> None:
    """Stop a report from being sent to you."""
    run_done_command(
        ctx,
        lambda client: client.notifications.unsubscribe(item_type, item_id, group),
        json_output,
        done=f"You no longer get {group} for {item_type} {item_id}.",
        result={"unsubscribed": True, "item_type": item_type, "item_id": item_id, "group": group},
    )


@archived_items_app.command("list", epilog="Example:\n  gumloop archived-items list agents --search support")
def list_archived_items(
    ctx: typer.Context,
    item_type: ArchivedType,
    search: Search = None,
    location_id: LocationId = None,
    archived_from: ArchivedFrom = None,
    archived_before: ArchivedBefore = None,
    limit: ArchivedLimit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the items you archived or may bring back."""
    run_command(
        ctx,
        lambda client: client.archived_items.list(
            item_type,
            search=search,
            location_id=location_id,
            archived_from=archived_from,
            archived_before=archived_before,
            page_size=limit,
            cursor=cursor,
        ),
        json_output,
        show_archived,
    )
