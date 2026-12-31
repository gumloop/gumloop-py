from __future__ import annotations

import json
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from typing import Annotated
from typing import Any

import typer

from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._table import format_number
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import print_rows
from gumloop.cli.commands._table import show_fields
from gumloop.cli.errors import exit_with_error
from gumloop.types import AgentActivityListResponse
from gumloop.types import AgentPerformance
from gumloop.types import AgentReflection
from gumloop.types import AgentReflectionApproval
from gumloop.types import AgentReflectionListResponse
from gumloop.types import PerformanceChange
from gumloop.types import PerformanceChangeCost
from gumloop.types import PerformanceRow

agent_insights_app = typer.Typer()
reflections_app = typer.Typer(help="Read and answer an agent's Reflections.", no_args_is_help=True)
agent_insights_app.add_typer(reflections_app, name="reflections")

DEFAULT_DAYS = 30
ReflectionId = Annotated[str, typer.Argument(help="Reflection id.")]
From = Annotated[str | None, typer.Option("--from", help="First day, such as 2026-12-01.")]
To = Annotated[str | None, typer.Option("--to", help="Last day, included. Defaults to today (UTC).")]

_ROW_COLUMNS = {
    "tasks": "TASKS",
    "uses": "USES",
    "failed": "FAILED",
    "credits": "CREDITS",
    "polling_credits": "POLLING CREDITS",
    "needs_reconnect": "NEEDS RECONNECT",
}


def _resolve_end(start: str | None, end: str | None, json_output: bool) -> str:
    if end is not None and start is None:
        exit_with_error(GumloopError("Pass --from with --to."), json_output=json_output)
    return end or datetime.now(timezone.utc).date().isoformat()


def _format_cell(value: float | bool | None) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    return format_number(value)


def _print_breakdown(name: str, rows: list[PerformanceRow]) -> None:
    title = name.replace("_", " ").capitalize()
    if not rows:
        print_line(f"\n{title}: none in this period")
        return
    print_line(f"\n{title}")
    shown = [field for field in _ROW_COLUMNS if any(getattr(row, field) is not None for row in rows)]
    print_rows(
        ["ID", "NAME", *(_ROW_COLUMNS[field] for field in shown)],
        [[row.id, row.name, *(_format_cell(getattr(row, field)) for field in shown)] for row in rows],
    )


def _format_cost(cost: PerformanceChangeCost | None) -> str:
    return "" if cost is None else f"{format_number(cost.credits)} credits, {cost.tasks} tasks"


def _format_items(change: PerformanceChange) -> str:
    return ", ".join(
        " ".join(part for part in (item.action, item.kind, item.name or item.id) if part) for item in change.items
    )


def _print_changes(changes: list[PerformanceChange]) -> None:
    if not changes:
        print_line("\nChanges: none in this period")
        return
    print_line("\nChanges")
    print_rows(
        ["CHANGED", "BY", "WHAT", "BEFORE", "AFTER"],
        [
            [
                change.changed_at,
                change.changed_by,
                _format_items(change),
                _format_cost(change.before),
                _format_cost(change.after),
            ]
            for change in changes
        ],
    )


def _show_performance(performance: AgentPerformance) -> None:
    now, before = performance.totals, performance.previous_totals
    print_rows(
        ["", "THIS PERIOD", "PERIOD BEFORE"],
        [
            ["Tasks", format_number(now.tasks), format_number(before.tasks)],
            ["People", format_number(now.people), format_number(before.people)],
            ["Credits", format_number(now.credits), format_number(before.credits)],
            ["Credits per task", format_number(now.credits_per_task), format_number(before.credits_per_task)],
        ],
    )
    if performance.chart:
        print_line("")
        print_rows(
            ["DATE", "TASKS", "CREDITS"],
            [[point.date, str(point.tasks), format_number(point.credits)] for point in performance.chart],
        )
    for name, rows in performance.by.items():
        _print_breakdown(name, rows)
    if performance.changes is not None:
        _print_changes(performance.changes)
    for name in performance.hidden:
        print_line(f"\n{name.replace('_', ' ').capitalize()}: hidden. You do not have access to this part.")
    if performance.available_from:
        print_line(
            f"\nConnector and Brain numbers start at {performance.available_from}. The plan keeps no earlier history."
        )


@agent_insights_app.command(
    "performance",
    epilog=(
        "Examples:\n"
        "  gumloop agents performance agent_abc --from 2026-12-01 --to 2026-12-29\n"
        "  gumloop agents performance agent_abc --by triggers,models,members --json"
    ),
)
def performance(
    ctx: typer.Context,
    agent_id: AgentId,
    start: From = None,
    end: To = None,
    by: Annotated[
        list[str] | None,
        typer.Option(
            "--by",
            help=(
                "Split the totals, comma-separated or repeated: triggers, models, members, sources, slack_channels,"
                " use_cases, outcomes, connectors, skills, knowledge_sources, subagents, artifacts, changes."
            ),
        ),
    ] = None,
    interval: Annotated[
        str | None, typer.Option("--interval", help="Size of each point: 15m, hour, day, week or month.")
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """Show tasks, people and credits over a period. Defaults to the last 30 days."""
    end_date = _resolve_end(start, end, json_output)
    start_date = start or (datetime.now(timezone.utc).date() - timedelta(days=DEFAULT_DAYS - 1)).isoformat()
    run_command(
        ctx,
        lambda client: client.agents.get_performance(
            agent_id, start_date=start_date, end_date=end_date, by=by, interval=interval
        ),
        json_output,
        _show_performance,
    )


def _show_activity(response: AgentActivityListResponse) -> None:
    if not response.data:
        print_line("No activity found.")
    else:
        print_rows(
            ["CREATED", "STATUS", "SERVER", "TOOL", "MS", "SESSION", "MESSAGE"],
            [
                [
                    item.created_at,
                    item.status,
                    item.server_id,
                    item.tool_name,
                    "" if item.duration_ms is None else str(item.duration_ms),
                    item.session_id or "not shown",
                    item.message,
                ]
                for item in response.data
            ],
        )
        if any(item.session_id is None for item in response.data):
            print_line("\nA session is not shown when you cannot open it, or when the call was made outside one.")
    if response.available_from:
        print_line(f"\nActivity starts at {response.available_from}. The plan keeps no earlier history.")
    print_next_cursor(response.next_cursor)


@agent_insights_app.command(
    "activity", epilog="Example:\n  gumloop agents activity agent_abc --server gmail --status failed,blocked"
)
def activity(
    ctx: typer.Context,
    agent_id: AgentId,
    server_id: Annotated[str | None, typer.Option("--server", help="Only calls to this connector.")] = None,
    tool_name: Annotated[str | None, typer.Option("--tool", help="Only calls to this tool.")] = None,
    status: Annotated[
        list[str] | None,
        typer.Option("--status", help="running, succeeded, failed or blocked. Comma-separated or repeated."),
    ] = None,
    start: From = None,
    end: To = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the tool calls an agent made, newest first."""
    end_date = _resolve_end(start, end, json_output) if start or end else None
    run_command(
        ctx,
        lambda client: client.agents.list_activity(
            agent_id,
            server_id=server_id,
            tool_name=tool_name,
            status=status,
            start_date=start,
            end_date=end_date,
            page_size=limit,
            cursor=cursor,
        ),
        json_output,
        _show_activity,
    )


def _show_reflections(response: AgentReflectionListResponse) -> None:
    if not response.data:
        print_line("No reflections found.")
    else:
        print_rows(
            ["ID", "STATUS", "CHANGE", "WASTED CREDITS", "TITLE", "CREATED"],
            [
                [
                    item.id,
                    item.status,
                    item.change_type,
                    format_number(item.wasted_credits),
                    item.title,
                    item.created_at,
                ]
                for item in response.data
            ],
        )
    print_next_cursor(response.next_cursor)


def _print_change_side(title: str, value: str | dict[str, Any] | None) -> None:
    if value is not None:
        text = value if isinstance(value, str) else json.dumps(value, indent=2, sort_keys=True)
        print_line(f"\n{title}\n{text}")


def _show_reflection(reflection: AgentReflection) -> None:
    print_line(f"{reflection.title or reflection.id}")
    for label, value in (
        ("id", reflection.id),
        ("status", reflection.status),
        ("change", reflection.change_type),
        ("wasted credits", format_number(reflection.wasted_credits)),
        ("why", reflection.rationale),
        ("expected impact", reflection.expected_impact),
    ):
        if value:
            print_line(f"  {label}: {value}")
    hidden = reflection.session_count - len(reflection.session_ids)
    print_line(f"  sessions: {reflection.session_count}{f' ({hidden} hidden from you)' if hidden > 0 else ''}")
    for session_id in reflection.session_ids:
        print_line(f"    {session_id}")
    if reflection.change:
        if reflection.change.target:
            print_line(f"\nChanges {reflection.change.target}")
        _print_change_side("Before", reflection.change.before)
        _print_change_side("After", reflection.change.after)
    if reflection.result:
        returned = reflection.result.problem_returned
        print_line(f"\nProblem came back: {'not known yet' if returned is None else 'yes' if returned else 'no'}")


@reflections_app.command("list")
def list_reflections(
    ctx: typer.Context,
    agent_id: AgentId,
    status: Annotated[
        list[str] | None,
        typer.Option(
            "--status", help="pending, applying, applied, rejected, failed or closed. Comma-separated or repeated."
        ),
    ] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List an agent's Reflections."""
    run_command(
        ctx,
        lambda client: client.agents.list_reflections(agent_id, status=status, page_size=limit, cursor=cursor),
        json_output,
        _show_reflections,
    )


@reflections_app.command("stats")
def reflection_stats(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Count an agent's Reflections by what happened to them, and show when it is reviewed next."""
    run_command(
        ctx,
        lambda client: client.agents.get_reflection_stats(agent_id),
        json_output,
        show_fields("pending", "applied", "problem_returned", "rejected", "last_review_at", "next_review_at"),
    )


@reflections_app.command("get")
def get_reflection(
    ctx: typer.Context, agent_id: AgentId, reflection_id: ReflectionId, json_output: JsonOutput = False
) -> None:
    """Show what a Reflection would change, and why."""
    run_command(
        ctx, lambda client: client.agents.get_reflection(agent_id, reflection_id), json_output, _show_reflection
    )


@reflections_app.command("approve")
def approve_reflection(
    ctx: typer.Context,
    agent_id: AgentId,
    reflection_id: ReflectionId,
    delegate: Annotated[
        bool, typer.Option("--delegate", help="Let the agent make the change. Use it when the reflection is outdated.")
    ] = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Apply a Reflection to the live agent."""
    confirm_or_exit(
        warning=(
            f"This applies reflection {reflection_id} to agent {agent_id}. The change goes live, or the agent starts a"
            " session to make it, which uses credits."
        ),
        question=f"Approve reflection {reflection_id}?",
        yes=yes,
        json_output=json_output,
    )

    def show(response: AgentReflectionApproval) -> None:
        print_line(f"Reflection {reflection_id}: {response.outcome}")
        if response.session_id:
            print_line(f"  Session making the change: {response.session_id}")

    run_command(
        ctx,
        lambda client: client.agents.approve_reflection(agent_id, reflection_id, mode="delegate" if delegate else None),
        json_output,
        show,
    )


@reflections_app.command("reject")
def reject_reflection(
    ctx: typer.Context, agent_id: AgentId, reflection_id: ReflectionId, json_output: JsonOutput = False
) -> None:
    """Reject a Reflection. The agent stays as it is."""
    run_command(
        ctx,
        lambda client: client.agents.reject_reflection(agent_id, reflection_id),
        json_output,
        lambda response: print_line(f"Reflection {reflection_id}: {response.status}"),
    )
