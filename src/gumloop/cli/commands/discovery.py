from __future__ import annotations

from typing import Annotated
from typing import Literal

import typer

from gumloop import GumloopError
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._table import show_items
from gumloop.cli.console import console
from gumloop.cli.console import print_json
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error

teams_app = typer.Typer(help="Find the teams you can access.", no_args_is_help=True)
organizations_app = typer.Typer(
    help="Find your organizations, read their numbers and manage their settings.", no_args_is_help=True
)
folders_app = typer.Typer(help="Find the folders agents and artifacts are filed in.", no_args_is_help=True)


@teams_app.command("list", epilog="Example:\n  gumloop teams list --json")
def list_teams(
    ctx: typer.Context,
    json_output: Annotated[bool, typer.Option("--json", help="Print team IDs and names as JSON.")] = False,
) -> None:
    """List accessible teams and their IDs for use with --team-id."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.teams.list(team_id=cli.effective_team_id))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    if not response.teams:
        console.print("No teams found.")
    for team in response.teams:
        console.print(f"{team.id}\t{team.name}", markup=False, highlight=False)


@organizations_app.command("list", epilog="Example:\n  gumloop organizations list --json")
def list_organizations(
    ctx: typer.Context,
    json_output: Annotated[bool, typer.Option("--json", help="Print organization IDs and names as JSON.")] = False,
) -> None:
    """List organizations (personal API key or OAuth; team keys are unsupported)."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.organizations.list())
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    if not response.organizations:
        console.print("No organizations found.")
    for organization in response.organizations:
        console.print(f"{organization.id}\t{organization.name or ''}", markup=False, highlight=False)


@organizations_app.command("agents", epilog="Example:\n  gumloop organizations agents org_abc --team team_1")
def list_organization_agents(
    ctx: typer.Context,
    organization_id: Annotated[str, typer.Argument(help="Organization id.")],
    teams: Annotated[list[str] | None, typer.Option("--team", help="Only agents in this team. Repeatable.")] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List every agent in an organization."""
    run_command(
        ctx,
        lambda client: client.organizations.list_agents(
            organization_id, team_ids=teams, page_size=limit, cursor=cursor
        ),
        json_output,
        show_items(
            "id", "name", "status", "owner_email", "updated_at", empty="No agents found.", items=lambda r: r.items
        ),
    )


@folders_app.command("list", epilog="Example:\n  gumloop folders list --type artifact")
def list_folders(
    ctx: typer.Context,
    folder_type: Annotated[
        Literal["agent", "artifact"] | None, typer.Option("--type", help="What is filed in them. Defaults to agent.")
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """List folders and the folder each sits in. Use the global --team-id for a team's."""
    cli: CliContext = ctx.obj
    run_command(
        ctx,
        lambda client: client.folders.list(type=folder_type, team_id=cli.effective_team_id),
        json_output,
        show_items("id", "name", "parent_folder_id", empty="No folders found.", items=lambda r: r.folders),
    )
