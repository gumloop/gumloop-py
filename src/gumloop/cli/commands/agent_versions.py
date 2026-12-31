from __future__ import annotations

from typing import Annotated

import typer

from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._table import print_line
from gumloop.types import AgentResponse

agent_versions_app = typer.Typer()


def _workspace(team_id: str | None) -> str:
    return f"team {team_id}" if team_id else "your personal workspace"


@agent_versions_app.command("clone", epilog="Example:\n  gumloop agents clone agent_abc --destination-team-id team_1")
def clone(
    ctx: typer.Context,
    agent_id: AgentId,
    destination_team_id: Annotated[
        str | None,
        typer.Option("--destination-team-id", help="Team to put the copy in. Defaults to your personal workspace."),
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """Copy an agent's live version into a new agent."""

    def show(response: AgentResponse) -> None:
        print_line(f"Cloned {agent_id} to {response.agent.id} in {_workspace(destination_team_id)}.")

    run_command(
        ctx, lambda client: client.agents.clone(agent_id, destination_team_id=destination_team_id), json_output, show
    )
