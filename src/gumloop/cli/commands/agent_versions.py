from __future__ import annotations

from typing import Annotated
from typing import Literal

import typer

from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_reviewed_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.errors import exit_with_error
from gumloop.types import AgentMoveResponse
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


@agent_versions_app.command(
    "move",
    epilog=(
        "Examples:\n  gumloop agents move agent_abc --destination-team-id team_1\n"
        "  gumloop agents move agent_abc --personal --skills share"
    ),
)
def move(
    ctx: typer.Context,
    agent_id: AgentId,
    destination_team_id: Annotated[
        str | None, typer.Option("--destination-team-id", help="Team to move the agent to.")
    ] = None,
    personal: Annotated[bool, typer.Option("--personal", help="Move the agent to your personal workspace.")] = False,
    skills: Annotated[
        Literal["copy", "move", "share"] | None,
        typer.Option("--skills", help="What happens to the agent's skills. Defaults to copy."),
    ] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Move an agent to another team or to your personal workspace."""
    if personal == (destination_team_id is not None):
        exit_with_error(
            GumloopError("Pass exactly one of --destination-team-id or --personal."), json_output=json_output
        )
    destination = _workspace(destination_team_id)
    confirm_or_exit(
        warning=(
            f"This moves agent {agent_id} to {destination}. People in its current workspace can lose access, and"
            " accounts and triggers that belong to that workspace are removed."
        ),
        question=f"Move agent {agent_id} to {destination}?",
        yes=yes,
        json_output=json_output,
    )

    def show(response: AgentMoveResponse) -> None:
        print_line(f"Moved {agent_id} to {destination}.")
        if response.deleted_trigger_count:
            print_line(
                f"  Triggers deleted, because they belonged to the old workspace: {response.deleted_trigger_count}"
            )
        if response.unshared_skill_ids:
            print_line(f"  Skills the agent lost: {', '.join(response.unshared_skill_ids)}")

    run_reviewed_command(
        ctx,
        lambda client, codes: client.agents.move(
            agent_id, destination_team_id, skills=skills, confirmed_warnings=codes
        ),
        question=f"Move agent {agent_id} to {destination}?",
        yes=yes,
        json_output=json_output,
        show=show,
    )
