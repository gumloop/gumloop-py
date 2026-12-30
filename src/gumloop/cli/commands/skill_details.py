from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import httpx
import typer

from gumloop import Gumloop
from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import print_items
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import show_fields
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error
from gumloop.types import SkillDetailResponse
from gumloop.types import SkillMoveResponse
from gumloop.types import SkillUsedByResponse

skill_details_app = typer.Typer()

SkillId = Annotated[str, typer.Argument(help="Skill id.")]
DryRun = Annotated[bool, typer.Option("--dry-run", help="Say what would change without changing it.")]


def _write_file(ctx: typer.Context, read: Callable[[Gumloop], bytes], output: Path | None) -> None:
    cli: CliContext = ctx.obj
    try:
        content = cli.call_with_refresh(read)
        if output is not None:
            output.expanduser().write_bytes(content)
    except (GumloopError, httpx.HTTPError, OSError) as error:
        exit_with_error(error)
    if output is None:
        sys.stdout.buffer.write(content)
        sys.stdout.buffer.flush()
    else:
        print_line(f"Saved {output}")


def _show_skill(response: SkillDetailResponse) -> None:
    show_fields(
        "id", "name", "description", "team_id", "version_id", "major_version", "updated_at", "read_only_reason"
    )(response.skill)
    print_line("files:")
    for file in response.skill.files:
        print_line(f"  {file}")


@skill_details_app.command("get")
def get_skill(
    ctx: typer.Context,
    skill_id: SkillId,
    version_id: Annotated[str | None, typer.Option("--version-id", help="Read this version instead.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Show a skill and the files in it."""
    run_command(ctx, lambda client: client.skills.retrieve(skill_id, version_id=version_id), json_output, _show_skill)


@skill_details_app.command("file", epilog="Example:\n  gumloop skills file skill_abc SKILL.md")
def get_skill_file(
    ctx: typer.Context,
    skill_id: SkillId,
    filename: Annotated[str, typer.Argument(help="Path of the file inside the skill.")],
    version_id: Annotated[str | None, typer.Option("--version-id", help="Read this version instead.")] = None,
    output: Annotated[Path | None, typer.Option("-o", "--output", help="File to write. Omit for stdout.")] = None,
) -> None:
    """Read one file of a skill."""
    _write_file(ctx, lambda client: client.skills.get_file(skill_id, filename, version_id=version_id), output)


def _show_used_by(response: SkillUsedByResponse) -> None:
    print_items(response.agents, ["id", "name", "uses"], empty="No agent used this skill.")
    print_line("")
    print_items(response.people, ["id", "first_name", "last_name", "email", "uses"], empty="Nobody used this skill.")


@skill_details_app.command("used-by")
def used_by(ctx: typer.Context, skill_id: SkillId, json_output: JsonOutput = False) -> None:
    """Show which agents and people used a skill."""
    run_command(ctx, lambda client: client.skills.get_used_by(skill_id), json_output, _show_used_by)


def _show_move(response: SkillMoveResponse) -> None:
    preview = response.preview
    if preview is None:
        print_line(f"Moved skill {response.skill_id}. It is now called {response.name}.")
        return
    print_line(f"Nothing changed. The move {'can' if preview.can_move else 'cannot'} go ahead.")
    show_fields(
        "new_name",
        "hidden_agents_to_detach",
        "hidden_agents_kept",
        "agents_you_cannot_edit",
        "shares_removed",
        "connectors_removed",
    )(preview)
    for title, agents in (("Would lose it", preview.agents_to_detach), ("Would keep it", preview.agents_kept)):
        if agents:
            print_line(f"{title}: {', '.join(agent.name or agent.id for agent in agents)}")


@skill_details_app.command("move")
def move_skill(
    ctx: typer.Context,
    skill_id: SkillId,
    destination_team_id: Annotated[
        str | None, typer.Option("--destination-team-id", help="Team to move the skill to.")
    ] = None,
    personal: Annotated[bool, typer.Option("--personal", help="Move the skill to your personal workspace.")] = False,
    detach_agents: Annotated[
        bool, typer.Option("--detach-agents", help="Remove the skill from agents outside the destination.")
    ] = False,
    dry_run: DryRun = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Move a skill to another team or to your personal workspace."""
    if personal == (destination_team_id is not None):
        exit_with_error(
            GumloopError("Pass exactly one of --destination-team-id or --personal."), json_output=json_output
        )
    destination = f"team {destination_team_id}" if destination_team_id else "your personal workspace"
    run_confirmed_command(
        ctx,
        lambda client: client.skills.move(
            skill_id, destination_team_id, detach_agents=detach_agents or None, dry_run=dry_run or None
        ),
        warning=f"This moves skill {skill_id} to {destination}. Agents and people outside it can lose the skill.",
        yes=yes or dry_run,
        json_output=json_output,
        show=_show_move,
    )
