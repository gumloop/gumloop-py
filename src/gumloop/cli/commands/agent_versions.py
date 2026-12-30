from __future__ import annotations

from typing import Annotated

import typer

from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import Args
from gumloop.cli.commands._run import ArgsFile
from gumloop.cli.commands._run import ArgsJson
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import read_request
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_reviewed_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._text_input import resolve_system_prompt
from gumloop.cli.errors import exit_with_error
from gumloop.types import AgentMoveResponse
from gumloop.types import AgentResponse
from gumloop.types import AgentVersionDeployResponse
from gumloop.types import AgentVersionResponse

agent_versions_app = typer.Typer()

ExpectedVersion = Annotated[
    int | None,
    typer.Option("--version", help="The agent's version you last read. Refused if the agent changed since."),
]


def _workspace(team_id: str | None) -> str:
    return f"team {team_id}" if team_id else "your personal workspace"


@agent_versions_app.command(
    "draft",
    epilog=(
        "Examples:\n"
        "  gumloop agents draft agent_abc --system-prompt-file prompt.md\n"
        "  gumloop agents draft agent_abc --args-json"
        ' \'{"skills":[{"skill_id":"skill_1","operation":"attach","version_id":"version_9"}]}\''
    ),
)
def save_draft(
    ctx: typer.Context,
    agent_id: AgentId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    name: Annotated[str | None, typer.Option("--name")] = None,
    model: Annotated[str | None, typer.Option("--model")] = None,
    description: Annotated[str | None, typer.Option("--description")] = None,
    system_prompt: Annotated[str | None, typer.Option("--system-prompt", help="Inline system prompt text.")] = None,
    system_prompt_file: Annotated[
        str | None, typer.Option("--system-prompt-file", help="Path to a file containing the system prompt.")
    ] = None,
    version: ExpectedVersion = None,
    json_output: JsonOutput = False,
) -> None:
    """Save changes as a draft version. The live agent stays as it is."""
    request = read_request(args_json, args_file, args, json_output)
    try:
        resolved_prompt = resolve_system_prompt(system_prompt, system_prompt_file)
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    def show(response: AgentVersionResponse) -> None:
        version_id = response.version.id
        print_line(f"Saved draft {version_id}. The live agent did not change.")
        print_line(f"  Try it: gumloop sessions create {agent_id} --version-id {version_id} --input 'Hello'")
        print_line(f"  Make it live: gumloop agents deploy {agent_id} {version_id}")

    run_command(
        ctx,
        lambda client: client.agents.save_draft_version(
            agent_id,
            request,
            name=name,
            model_name=model,
            description=description,
            system_prompt=resolved_prompt,
            version=version,
        ),
        json_output,
        show,
    )


@agent_versions_app.command("deploy", epilog="Example:\n  gumloop agents deploy agent_abc version_123")
def deploy(
    ctx: typer.Context,
    agent_id: AgentId,
    version_id: Annotated[str, typer.Argument(help="Draft to make live, or earlier version to go back to.")],
    version: ExpectedVersion = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Make a draft live, or go back to an earlier version."""
    confirm_or_exit(
        warning=f"This makes version {version_id} live for everyone who uses agent {agent_id}.",
        question=f"Make version {version_id} live?",
        yes=yes,
        json_output=json_output,
    )

    def show(response: AgentVersionDeployResponse) -> None:
        print_line(f"Version {version_id} is live. The agent is now at version {response.agent.version}.")
        if response.disconnected_tools:
            print_line(
                "  These tools came back without their account, because the agent can no longer use it: "
                + ", ".join(response.disconnected_tools)
            )

    run_reviewed_command(
        ctx,
        lambda client, codes: client.agents.deploy_version(
            agent_id, version_id, version=version, confirmed_warnings=codes
        ),
        question=f"Make version {version_id} live?",
        yes=yes,
        json_output=json_output,
        show=show,
    )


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


@agent_versions_app.command("move", epilog="Example:\n  gumloop agents move agent_abc --destination-team-id team_1")
def move(
    ctx: typer.Context,
    agent_id: AgentId,
    destination_team_id: Annotated[
        str | None, typer.Option("--destination-team-id", help="Team to move the agent to.")
    ] = None,
    personal: Annotated[bool, typer.Option("--personal", help="Move the agent to your personal workspace.")] = False,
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
        lambda client, codes: client.agents.move(agent_id, destination_team_id, confirmed_warnings=codes),
        question=f"Move agent {agent_id} to {destination}?",
        yes=yes,
        json_output=json_output,
        show=show,
    )
