from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated
from typing import Any

import typer
from pydantic import ValidationError
from rich.markup import escape as escape_markup

from gumloop import GumloopError
from gumloop.cli.commands._archive import add_archive_commands
from gumloop.cli.commands._args_input import resolve_json_args
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import VersionState
from gumloop.cli.commands._text_input import resolve_system_prompt
from gumloop.cli.commands.agent_configuration import configuration_app
from gumloop.cli.commands.agent_folder import agent_folder_app
from gumloop.cli.commands.agent_insights import agent_insights_app
from gumloop.cli.commands.agent_pulse import pulse_app
from gumloop.cli.commands.agent_reach import agent_reach_app
from gumloop.cli.commands.agent_setup import agent_setup_app
from gumloop.cli.commands.agent_slack import slack_bots_app
from gumloop.cli.commands.agent_versions import agent_versions_app
from gumloop.cli.console import console
from gumloop.cli.console import print_json
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error
from gumloop.types import AgentUpdateRequest

agents_app = typer.Typer(help="Manage Gumloop agents.", no_args_is_help=True, rich_markup_mode="rich")
agents_app.add_typer(configuration_app)
agents_app.add_typer(agent_versions_app)
agents_app.add_typer(agent_folder_app)
agents_app.add_typer(agent_insights_app)
agents_app.add_typer(agent_reach_app)
agents_app.add_typer(agent_setup_app)
agents_app.add_typer(slack_bots_app, name="slack-bots")
agents_app.add_typer(pulse_app, name="pulse")


@agents_app.command(
    "list",
    epilog=(
        "Examples:\n  gumloop agents list\n  gumloop agents list --search support --json\n"
        "  gumloop agents list --summary --limit 100 --json"
    ),
)
def list_agents(
    ctx: typer.Context,
    search: Annotated[
        str | None,
        typer.Option("--search", help="Filter agents by name/description."),
    ] = None,
    limit: Annotated[
        int | None,
        typer.Option("--limit", help="Maximum number of agents to return."),
    ] = None,
    cursor: Annotated[
        str | None,
        typer.Option("--cursor", help="Pagination cursor from a previous list call."),
    ] = None,
    summary: Annotated[
        bool,
        typer.Option("--summary", help="Return only identity, model, creator and activity fields per agent."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """List agents the authenticated user can see."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(
            lambda client: client.agents.list(
                search=search,
                team_id=cli.effective_team_id,
                page_size=limit,
                cursor=cursor,
                summary=summary or None,
            )
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        # exclude_unset: the Agent model's tools/metadata defaults are not on a summary row's wire body.
        print_json(response.model_dump(mode="json", exclude_unset=True) if summary else response)
        return

    if not response.agents:
        console.print("No agents found.")
    else:
        console.print("ID", "NAME", "MODEL", "TEAM", "ACTIVE", sep="\t", soft_wrap=True)
        for agent in response.agents:
            console.print(
                agent.id,
                agent.name,
                agent.model_name or "",
                agent.team_id or "",
                "yes" if agent.is_active else "no",
                sep="\t",
                soft_wrap=True,
            )

    if response.next_cursor:
        console.print(f"\n[dim]Next cursor:[/dim] {escape_markup(response.next_cursor)}")


@agents_app.command("get", epilog="Example:\n  gumloop agents get agent_abc --json")
def get_agent(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent to retrieve.")],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Show one agent's full configuration."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.agents.retrieve(agent_id))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    # Header line uses markup=True framing -> escape the server-supplied title.
    # Data rows use markup=False end-to-end.
    agent = response.agent
    title = agent.name or agent.id
    console.print(f"[bold]{escape_markup(title)}[/bold]")
    for field in (
        "id",
        "model_name",
        "team_id",
        "is_active",
        "folder_id",
        "description",
        "created_at",
    ):
        value = getattr(agent, field, None)
        if value not in (None, ""):
            console.print(f"  {field}: {value}", markup=False, highlight=False)
    if agent.incognito.enforced:
        console.print("  incognito: on (nothing is saved)", markup=False, highlight=False)
    if agent.system_prompt:
        console.print("  system_prompt:", markup=False, highlight=False)
        console.print(f"    {agent.system_prompt}", markup=False, highlight=False)


@agents_app.command(
    "versions",
    epilog=(
        "Examples:\n"
        "  gumloop agents versions agent_abc\n"
        "  gumloop agents versions agent_abc --state draft\n"
        "  gumloop agents versions agent_abc --limit 50 --json"
    ),
)
def list_agent_versions(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent whose versions should be listed.")],
    state: VersionState = None,
    limit: Annotated[
        int | None,
        typer.Option("--limit", help="Maximum number of versions to return."),
    ] = None,
    cursor: Annotated[
        str | None,
        typer.Option("--cursor", help="Pagination cursor from a previous versions call."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """List immutable versions of an agent."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(
            lambda client: client.agents.list_versions(
                agent_id,
                state=state,
                page_size=limit,
                cursor=cursor,
                team_id=cli.effective_team_id,
            )
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    if not response.versions:
        console.print("No agent versions found.")
    else:
        console.print("ID", "VERSION", "NAME", "DEPLOYED", "CREATED", "MADE FROM", sep="\t", soft_wrap=True)
        for version in response.versions:
            console.print(
                version.id,
                str(version.major_version),
                version.name,
                "yes" if version.is_deployed else "no",
                version.created_at or "",
                version.base_version_id or "",
                sep="\t",
                soft_wrap=True,
            )

    if response.next_cursor:
        console.print(f"\n[dim]Next cursor:[/dim] {escape_markup(response.next_cursor)}")


@agents_app.command(
    "export",
    epilog=(
        "Examples:\n"
        "  gumloop agents export agent_abc version_123\n"
        "  gumloop agents export agent_abc version_123 --output agent-version.json"
    ),
)
def export_agent_version(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent to export.")],
    version_id: Annotated[str, typer.Argument(help="ID of the immutable version to export.")],
    output: Annotated[
        str | None,
        typer.Option("-o", "--output", help="File to write. Omit or use '-' for stdout."),
    ] = None,
) -> None:
    """Export one immutable agent version as JSON."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(
            lambda client: client.agents.get_version(
                agent_id,
                version_id,
                team_id=cli.effective_team_id,
            )
        )
        if output in (None, "-"):
            print_json(response)
            return

        destination = Path(output).expanduser()
        payload = json.dumps(response.model_dump(mode="json"), sort_keys=True)
        destination.write_text(f"{payload}\n", encoding="utf-8")
    except GumloopError as error:
        exit_with_error(error, json_output=True)
    except OSError as error:
        exit_with_error(
            GumloopError(f"Could not write {output}: {error.strerror or error}"),
            json_output=True,
        )

    console.print(f"[green]Saved[/green] {destination}")


@agents_app.command(
    "create",
    epilog=(
        "Examples:\n"
        "  gumloop agents create --name 'Support bot' --model auto\n"
        "  gumloop agents create --name X --model auto --system-prompt-file prompt.md\n"
        '  gumloop agents create --name X --model auto --tools-json \'[{"type":"gumcp_server","server":"gmail"}]\''
    ),
)
def create_agent(
    ctx: typer.Context,
    name: Annotated[str | None, typer.Option("--name", help="Display name for the new agent.")] = None,
    args_json: Annotated[
        str | None, typer.Option("--args-json", help="Full agent request as JSON; explicit flags override it.")
    ] = None,
    args_file: Annotated[
        str | None, typer.Option("--args-file", help="File containing the full agent request JSON.")
    ] = None,
    args: Annotated[str | None, typer.Option("--args", help="Use '-' to read request JSON from stdin.")] = None,
    model: Annotated[
        str | None,
        typer.Option("--model", help="Model name (for example 'auto'). Defaults to Gumloop's Auto router."),
    ] = None,
    description: Annotated[
        str | None,
        typer.Option("--description", help="Optional short description."),
    ] = None,
    system_prompt: Annotated[
        str | None,
        typer.Option("--system-prompt", help="Inline system prompt text."),
    ] = None,
    system_prompt_file: Annotated[
        str | None,
        typer.Option("--system-prompt-file", help="Path to a file containing the system prompt."),
    ] = None,
    tools_json: Annotated[
        str | None,
        typer.Option("--tools-json", help="Inline JSON array of tool config objects."),
    ] = None,
    tools_file: Annotated[
        str | None,
        typer.Option("--tools-file", help="Path to a JSON file containing the tools array."),
    ] = None,
    skill_ids: Annotated[
        str | None,
        typer.Option("--skill-ids", help="Comma-separated ids of existing skills to attach."),
    ] = None,
    incognito: Annotated[
        bool,
        typer.Option(
            "--incognito",
            help="Every session on the agent runs incognito (nothing is saved). Needs a role that allows it.",
        ),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Create a new agent."""
    cli: CliContext = ctx.obj

    try:
        request = resolve_json_args(inline=args_json, file_path=args_file, stdin_marker=args)
        # Resolve --system-prompt vs --system-prompt-file (at most one).
        resolved_prompt = resolve_system_prompt(system_prompt, system_prompt_file)

        # Resolve --tools-json vs --tools-file (at most one), parse as a top-level array.
        tools: list[dict[str, Any]] | None = None
        if tools_json is not None and tools_file is not None:
            raise GumloopError("Pass at most one of --tools-json or --tools-file.")
        if tools_json is not None or tools_file is not None:
            if tools_file is not None:
                try:
                    raw = Path(tools_file).expanduser().read_text(encoding="utf-8")
                except OSError as error:
                    raise GumloopError(f"Could not read {tools_file}: {error.strerror or error}") from error
            else:
                raw = tools_json or ""
            if not raw.strip():
                tools = []
            else:
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as error:
                    raise GumloopError(f"Could not parse tools JSON: {error.msg} at line {error.lineno}.") from error
                if not isinstance(parsed, list):
                    raise GumloopError("Tools JSON must be an array at the top level.")
                tools = parsed

        parsed_skill_ids = (
            [skill_id.strip() for skill_id in skill_ids.split(",") if skill_id.strip()]
            if skill_ids is not None
            else None
        )

        response = cli.call_with_refresh(
            lambda client: client.agents.create(
                request,
                name=name,
                model_name=model,
                description=description,
                system_prompt=resolved_prompt,
                tools=tools,
                skill_ids=parsed_skill_ids,
                team_id=cli.effective_team_id,
                incognito=True if incognito else None,
            )
        )
    except (GumloopError, ValidationError) as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    agent = response.agent
    console.print(f"[green]Created agent[/green] {escape_markup(agent.id)}")
    if agent.name:
        console.print(f"  Name: {agent.name}", markup=False, highlight=False)
    if agent.incognito.enforced:
        console.print("  Incognito: on (nothing is saved)", markup=False, highlight=False)


@agents_app.command(
    "update",
    epilog=(
        "Examples:\n"
        "  gumloop agents update agent_abc --name 'Better bot'\n"
        "  gumloop agents update agent_abc --system-prompt-file new-prompt.md"
    ),
)
def update_agent(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent to update.")],
    args_json: Annotated[
        str | None, typer.Option("--args-json", help="Full update request as JSON; explicit flags override it.")
    ] = None,
    args_file: Annotated[str | None, typer.Option("--args-file", help="File containing the agent update JSON.")] = None,
    args: Annotated[str | None, typer.Option("--args", help="Use '-' to read request JSON from stdin.")] = None,
    name: Annotated[str | None, typer.Option("--name")] = None,
    model: Annotated[str | None, typer.Option("--model")] = None,
    description: Annotated[str | None, typer.Option("--description")] = None,
    system_prompt: Annotated[
        str | None,
        typer.Option("--system-prompt", help="Inline system prompt text."),
    ] = None,
    system_prompt_file: Annotated[
        str | None,
        typer.Option("--system-prompt-file", help="Path to a file containing the system prompt."),
    ] = None,
    tools_json: Annotated[
        str | None,
        typer.Option(
            "--tools-json",
            help=(
                "Inline JSON array of tool config objects."
                " (legacy: replaces the entire tools list; prefer attach-mcp-server/detach-mcp-server)"
            ),
        ),
    ] = None,
    tools_file: Annotated[
        str | None,
        typer.Option(
            "--tools-file",
            help=(
                "Path to a JSON file containing the tools array."
                " (legacy: replaces the entire tools list; prefer attach-mcp-server/detach-mcp-server)"
            ),
        ),
    ] = None,
    is_active: Annotated[
        bool | None,
        typer.Option(
            "--is-active/--inactive",
            help=(
                "--inactive removes the agent, after asking for confirmation. It is not a pause, and"
                " --is-active cannot bring the agent back. To pause an agent, turn off its triggers."
            ),
        ),
    ] = None,
    folder_id: Annotated[str | None, typer.Option("--folder-id", help="Folder to file the agent in.")] = None,
    no_folder: Annotated[bool, typer.Option("--no-folder", help="Move the agent out of its folder.")] = False,
    incognito: Annotated[
        bool | None,
        typer.Option(
            "--incognito/--no-incognito",
            help="Run every session on the agent incognito (nothing is saved), or stop. Needs a role that allows it.",
        ),
    ] = None,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help=(
                "Do not ask for confirmation before --inactive, or is_active false in request JSON, removes an agent."
                " Required for that with --json or without a terminal."
            ),
        ),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Update fields on an existing agent. Only flags you pass get changed."""
    cli: CliContext = ctx.obj

    try:
        request = resolve_json_args(inline=args_json, file_path=args_file, stdin_marker=args)
        if incognito is not None and "version" in request:
            raise GumloopError(
                "Change incognito in a separate command, then read the current agent version before a versioned update."
            )
        resolved_prompt = resolve_system_prompt(system_prompt, system_prompt_file)

        tools: list[dict[str, Any]] | None = None
        if tools_json is not None and tools_file is not None:
            raise GumloopError("Pass at most one of --tools-json or --tools-file.")
        if tools_json is not None or tools_file is not None:
            if tools_file is not None:
                try:
                    raw = Path(tools_file).expanduser().read_text(encoding="utf-8")
                except OSError as error:
                    raise GumloopError(f"Could not read {tools_file}: {error.strerror or error}") from error
            else:
                raw = tools_json or ""
            if not raw.strip():
                tools = []
            else:
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as error:
                    raise GumloopError(f"Could not parse tools JSON: {error.msg} at line {error.lineno}.") from error
                if not isinstance(parsed, list):
                    raise GumloopError("Tools JSON must be an array at the top level.")
                tools = parsed

        fields = {
            "name": name,
            "model_name": model,
            "description": description,
            "system_prompt": resolved_prompt,
            "tools": tools,
            "is_active": is_active,
        }
        if no_folder and folder_id is not None:
            raise GumloopError("Pass at most one of --folder-id or --no-folder.")
        folder = {"folder_id": folder_id} if no_folder or folder_id is not None else {}
        has_field_update = bool(request or folder) or any(value is not None for value in fields.values())
        if incognito is None and not has_field_update:
            raise GumloopError("Pass at least one field to update, using flags or request JSON.")
        update_kwargs = {**fields, **folder, "team_id": cli.effective_team_id}
        # Read is_active off the built wire body, so a JSON value the SDK coerces to false is caught too.
        if has_field_update and AgentUpdateRequest.build(request, **update_kwargs).get("is_active") is False:
            confirm_or_exit(
                warning=(
                    f"Marking agent {agent_id} inactive removes it, and only Gumloop support can restore it."
                    " This is not a pause: to pause the agent, turn off its triggers with"
                    f" `gumloop agents triggers update {agent_id} <trigger_id> --args-json '{{\"enabled\":false}}'`."
                ),
                question=f"Remove agent {agent_id}?",
                yes=yes,
                json_output=json_output,
            )
        response = None
        if incognito is not None:
            response = cli.call_with_refresh(lambda client: client.agents.set_incognito(agent_id, incognito))
        if has_field_update:
            response = cli.call_with_refresh(lambda client: client.agents.update(agent_id, request, **update_kwargs))
    except (GumloopError, ValidationError) as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Updated agent[/green] {agent_id}")
    if incognito is not None:
        console.print(f"  Incognito: {'on (nothing is saved)' if incognito else 'off'}", markup=False, highlight=False)


@agents_app.command(
    "attach-skills",
    epilog="Example:\n  gumloop agents attach-skills agent_abc skill_1 skill_2",
)
def attach_skills(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent to attach skills to.")],
    skill_ids: Annotated[list[str], typer.Argument(help="One or more skill ids to attach.")],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Attach one or more skills to an agent (idempotent)."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.agents.attach_skills(agent_id, skill_ids))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Attached[/green] {len(response.attached)} skill(s) to {agent_id}")
    if response.already_attached:
        console.print(f"  Already attached: {', '.join(response.already_attached)}", markup=False, highlight=False)


@agents_app.command(
    "detach-skills",
    epilog="Example:\n  gumloop agents detach-skills agent_abc skill_1 skill_2",
)
def detach_skills(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent to detach skills from.")],
    skill_ids: Annotated[list[str], typer.Argument(help="One or more skill ids to detach.")],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Detach one or more skills from an agent (idempotent)."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.agents.detach_skills(agent_id, skill_ids))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Detached[/green] {len(response.detached)} skill(s) from {agent_id}")
    if response.already_detached:
        console.print(f"  Already detached: {', '.join(response.already_detached)}", markup=False, highlight=False)


@agents_app.command(
    "attach-mcp-server",
    epilog="Example:\n  gumloop agents attach-mcp-server agent_abc gmail --approval-mode off",
)
def attach_mcp_server(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent to attach the MCP server to.")],
    server_id: Annotated[str, typer.Argument(help="ID of the MCP server to attach.")],
    args_json: Annotated[
        str | None,
        typer.Option("--args-json", help="Connector account, credential, approval and restriction config as JSON."),
    ] = None,
    args_file: Annotated[str | None, typer.Option("--args-file", help="File containing connector config JSON.")] = None,
    args: Annotated[str | None, typer.Option("--args", help="Use '-' to read config JSON from stdin.")] = None,
    approval_mode: Annotated[
        str | None,
        typer.Option("--approval-mode", help="Tool-call approval mode for this server."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Attach an MCP server to an agent, or update its config (idempotent upsert)."""
    cli: CliContext = ctx.obj
    try:
        config = resolve_json_args(inline=args_json, file_path=args_file, stdin_marker=args)
        if approval_mode is not None:
            config["approval_mode"] = approval_mode
        response = cli.call_with_refresh(lambda client: client.agents.attach_mcp_server(agent_id, server_id, **config))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    verb = "Attached" if response.created else "Updated"
    console.print(f"[green]{verb}[/green] MCP server {escape_markup(server_id)} on {agent_id}")
    if response.auth_status:
        console.print(f"  Auth status: {response.auth_status}", markup=False, highlight=False)


@agents_app.command(
    "detach-mcp-server",
    epilog="Example:\n  gumloop agents detach-mcp-server agent_abc gmail",
)
def detach_mcp_server(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent to detach the MCP server from.")],
    server_id: Annotated[str, typer.Argument(help="ID of the MCP server to detach.")],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Detach an MCP server from an agent (idempotent)."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.agents.detach_mcp_server(agent_id, server_id))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Detached[/green] MCP server {escape_markup(server_id)} from {agent_id}")
    console.print(f"  detached: {'true' if response.detached else 'false'}", markup=False, highlight=False)


@agents_app.command("eval-options", epilog="Example:\n  gumloop agents eval-options --json")
def get_evaluation_options(
    ctx: typer.Context,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Show the available agent evaluation settings."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.agents.get_evaluation_options())
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    for field in (
        "interaction_types",
        "criterion_types",
        "criterion_priorities",
        "data_point_types",
        "frequencies",
        "default_interaction_types",
    ):
        console.print(f"{field}: {', '.join(getattr(response, field))}", markup=False, highlight=False)
    for name, value in response.limits.model_dump().items():
        console.print(f"limits.{name}: {value}", markup=False, highlight=False)


@agents_app.command(
    "eval-metrics",
    epilog="Example:\n  gumloop agents eval-metrics agent_abc --days 30 --json",
)
def get_evaluation_metrics(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent whose evaluation metrics should be shown.")],
    days: Annotated[
        int,
        typer.Option("--days", help="Number of days to include."),
    ] = 30,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Show an agent's evaluation grade and tag counts."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.agents.get_evaluation_metrics(agent_id, days=days))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print("GRADE", "COUNT", sep="\t", soft_wrap=True)
    for grade, count in response.grades.items():
        console.print(grade, str(count), sep="\t", soft_wrap=True)
    console.print("TAG", "COUNT", sep="\t", soft_wrap=True)
    for tag, count in response.tags.items():
        console.print(tag, str(count), sep="\t", soft_wrap=True)


@agents_app.command(
    "eval-run",
    epilog=(
        "Examples:\n"
        "  gumloop agents eval-run agent_abc --session-id session_1\n"
        "  gumloop agents eval-run agent_abc --session-id session_1 --session-id session_2 --dry-run"
    ),
)
def run_evaluations(
    ctx: typer.Context,
    agent_id: Annotated[str, typer.Argument(help="ID of the agent that owns the sessions.")],
    session_ids: Annotated[
        list[str] | None,
        typer.Option("--session-id", help="Session ID to evaluate. Repeat for multiple sessions."),
    ] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Report the credit cost and skipped sessions without queuing.")
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Queue evaluations for one or more agent sessions."""
    cli: CliContext = ctx.obj
    try:
        if not session_ids:
            raise GumloopError("Pass at least one --session-id.")
        response = cli.call_with_refresh(
            lambda client: client.agents.run_evaluations(agent_id, session_ids=session_ids, dry_run=dry_run)
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    verb = "Would queue" if response.dry_run else "Queued"
    console.print(f"[green]{verb}[/green] {len(response.results)} session(s) for {response.credit_cost} credit(s)")
    for result in response.results:
        console.print(f"  {result.session_id}\t{result.status}\t{result.id or ''}", markup=False, highlight=False)
    for skipped in response.skipped:
        console.print(f"  {skipped.session_id}\tskipped: {skipped.reason}", markup=False, highlight=False)


add_archive_commands(agents_app, "agent", lambda client: client.agents)
