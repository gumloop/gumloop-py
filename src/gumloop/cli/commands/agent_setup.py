from __future__ import annotations

from typing import Annotated
from typing import Literal

import typer

from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import Args
from gumloop.cli.commands._run import ArgsFile
from gumloop.cli.commands._run import ArgsJson
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import read_request
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.cli.errors import exit_with_error
from gumloop.types import AgentRegistryResponse
from gumloop.types import WikiCardType

agent_setup_app = typer.Typer()
env_app = typer.Typer(help="Choose which saved secret an agent's environment variables use.", no_args_is_help=True)
registry_app = typer.Typer(help="Publish an agent to your organization's agent registry.", no_args_is_help=True)
reports_app = typer.Typer(help="Manage an agent's scheduled reports.", no_args_is_help=True)
service_account_app = typer.Typer(
    help="Let an agent run without a linked person in Slack or Teams.", no_args_is_help=True
)
wiki_app = typer.Typer(help="Read an agent's wiki.", no_args_is_help=True)
agent_setup_app.add_typer(env_app, name="env")
agent_setup_app.add_typer(registry_app, name="registry")
agent_setup_app.add_typer(reports_app, name="reports")
agent_setup_app.add_typer(service_account_app, name="service-account")
agent_setup_app.add_typer(wiki_app, name="wiki")

Scope = Annotated[
    Literal["personal", "team", "agent"] | None,
    typer.Option("--scope", help="Who the variable is for. Defaults to personal."),
]
VariableName = Annotated[str, typer.Argument(help="Environment variable name.")]
ReportType = Annotated[str, typer.Argument(help="Report type, such as agent_impact.")]
RunChannel = Annotated[Literal["slack", "teams"], typer.Argument(help="Where the agent is reached.")]

show_variables = show_items(
    "name", "secret_name", "secret_id", "type", empty="No variables set.", items=lambda r: r.environment_variables
)
show_report = show_fields("report_type", "enabled", "cadence")
show_visibility = show_fields("session_visibility", "is_set_by_organization")
show_user_settings = show_items(
    "id", "value", "options", "needs_trigger_choice", empty="No settings found.", items=lambda r: r.settings
)


@agent_setup_app.command("setting-options", epilog="Example:\n  gumloop agents setting-options --agent-id agent_abc")
def setting_options(
    ctx: typer.Context,
    agent_id: Annotated[
        str | None, typer.Option("--agent-id", help="Read the options as they apply to this agent.")
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """Show the values an agent's settings can take: voices, image models, browser proxies and more."""
    run_command(ctx, lambda client: client.agents.get_setting_options(agent_id=agent_id), json_output)


@agent_setup_app.command("connections", epilog="Example:\n  gumloop agents connections agent_abc")
def connections(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Show which connectors are ready, with a sign-in link for those that are not."""
    run_command(
        ctx,
        lambda client: client.agents.list_connections(agent_id),
        json_output,
        show_items(
            "server_id",
            "status",
            "account",
            "message",
            "gumloop_auth_url",
            empty="No connectors found.",
            items=lambda response: response.connections,
        ),
    )


@env_app.command("list")
def list_variables(ctx: typer.Context, agent_id: AgentId, scope: Scope = None, json_output: JsonOutput = False) -> None:
    """List an agent's environment variables and the secret each uses. Values are never shown."""
    run_command(
        ctx, lambda client: client.agents.list_environment_variables(agent_id, scope=scope), json_output, show_variables
    )


@env_app.command("set", epilog="Example:\n  gumloop agents env set agent_abc STRIPE_KEY --secret-name 'Stripe key'")
def set_variable(
    ctx: typer.Context,
    agent_id: AgentId,
    name: VariableName,
    secret_name: Annotated[str | None, typer.Option("--secret-name", help="Name of the saved secret to use.")] = None,
    secret_id: Annotated[str | None, typer.Option("--secret-id", help="Id of the saved secret to use.")] = None,
    scope: Scope = None,
    json_output: JsonOutput = False,
) -> None:
    """Point an environment variable at a secret already saved in Gumloop."""
    if (secret_name is None) == (secret_id is None):
        exit_with_error(GumloopError("Pass exactly one of --secret-name or --secret-id."), json_output=json_output)
    run_command(
        ctx,
        lambda client: client.agents.set_environment_variable(
            agent_id, name, secret_name=secret_name, secret_id=secret_id, scope=scope
        ),
        json_output,
        show_variables,
    )


@env_app.command("remove")
def remove_variable(
    ctx: typer.Context, agent_id: AgentId, name: VariableName, scope: Scope = None, json_output: JsonOutput = False
) -> None:
    """Remove an environment variable from an agent. The saved secret is kept."""
    run_command(
        ctx,
        lambda client: client.agents.remove_environment_variable(agent_id, name, scope=scope),
        json_output,
        show_variables,
    )


def _show_listing(response: AgentRegistryResponse) -> None:
    if response.listing is None:
        print_line("This agent is not in the registry.")
        return
    show_fields("platform", "status", "status_reason", "published_version_id", "has_unpublished_changes", "updated_at")(
        response.listing
    )


@registry_app.command("get")
def get_registry_listing(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Show an agent's registry listing."""
    run_command(ctx, lambda client: client.agents.get_registry_listing(agent_id), json_output, _show_listing)


@registry_app.command("publish")
def publish_to_registry(
    ctx: typer.Context, agent_id: AgentId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Publish an agent to the registry, or publish its latest changes."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.publish_to_registry(agent_id),
        warning=f"This publishes agent {agent_id} to your organization's agent registry.",
        yes=yes,
        json_output=json_output,
        show=_show_listing,
    )


@registry_app.command("unpublish")
def unpublish_from_registry(
    ctx: typer.Context, agent_id: AgentId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Take an agent out of the registry."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.unpublish_from_registry(agent_id),
        warning=f"This takes agent {agent_id} out of your organization's agent registry.",
        yes=yes,
        json_output=json_output,
        show=_show_listing,
    )


@reports_app.command("get")
def get_report(ctx: typer.Context, agent_id: AgentId, report_type: ReportType, json_output: JsonOutput = False) -> None:
    """Show whether a report is on, how often it is sent and to whom."""
    run_command(ctx, lambda client: client.agents.get_scheduled_report(agent_id, report_type), json_output, show_report)


@reports_app.command(
    "set",
    epilog=(
        "Example:\n  gumloop agents reports set agent_abc agent_impact"
        ' --args-json \'{"cadence":"weekly","enabled":true,'
        '"destinations":[{"destination_type":"email_address","destination_id":"ada@example.com"}]}\''
    ),
)
def update_report(
    ctx: typer.Context,
    agent_id: AgentId,
    report_type: ReportType,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Replace a report's cadence, on or off state and destinations."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(
        ctx,
        lambda client: client.agents.update_scheduled_report(agent_id, report_type, request),
        json_output,
        show_report,
    )


@reports_app.command("send-test")
def send_test_report(
    ctx: typer.Context,
    agent_id: AgentId,
    report_type: ReportType,
    cadence: Annotated[str | None, typer.Option("--cadence", help="weekly or monthly.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Send yourself a test of a report."""
    run_command(
        ctx,
        lambda client: client.agents.send_test_scheduled_report(agent_id, report_type, cadence=cadence),
        json_output,
        show_fields("queued", "channels"),
    )


@service_account_app.command("get")
def get_service_account(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Show where an agent runs without a linked person."""
    run_command(
        ctx,
        lambda client: client.agents.get_service_account_execution(agent_id),
        json_output,
        show_fields("slack", "teams"),
    )


@service_account_app.command("set")
def set_service_account(
    ctx: typer.Context,
    agent_id: AgentId,
    channel: RunChannel,
    enabled: Annotated[bool, typer.Option("--on/--off", help="Turn it on or off.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Turn running without a linked person on or off."""
    state = "can now" if enabled else "can no longer"
    run_confirmed_command(
        ctx,
        lambda client: client.agents.set_service_account_execution(agent_id, channel, enabled),
        warning=(
            f"People who have not linked a Gumloop account {state} run agent {agent_id} from {channel.capitalize()}."
        ),
        yes=yes,
        json_output=json_output,
        show=show_fields("slack", "teams"),
    )


@agent_setup_app.command("session-visibility")
def session_visibility(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Show who sees an agent's sessions."""
    run_command(ctx, lambda client: client.agents.get_session_visibility(agent_id), json_output, show_visibility)


@agent_setup_app.command("set-session-visibility")
def set_session_visibility(
    ctx: typer.Context,
    agent_id: AgentId,
    visibility: Annotated[
        Literal["personal", "team"], typer.Argument(help="personal: each person sees their own. team: everyone's.")
    ],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Choose who sees an agent's sessions."""
    audience = "the whole team" if visibility == "team" else "only the person who started them"
    run_confirmed_command(
        ctx,
        lambda client: client.agents.set_session_visibility(agent_id, visibility),
        warning=f"This makes the sessions of agent {agent_id} visible to {audience}.",
        yes=yes,
        json_output=json_output,
        show=show_visibility,
    )


@agent_setup_app.command("claim-ownership")
def claim_ownership(ctx: typer.Context, agent_id: AgentId, yes: Yes = False, json_output: JsonOutput = False) -> None:
    """Become the owner of an agent that has none."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.claim_ownership(agent_id),
        warning=f"This makes you the owner of agent {agent_id}.",
        yes=yes,
        json_output=json_output,
        show=show_fields("owner_user_id", "changed"),
    )


@agent_setup_app.command("user-settings")
def user_settings(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Show what people who use an agent may do with it."""
    run_command(ctx, lambda client: client.agents.list_user_settings(agent_id), json_output, show_user_settings)


@agent_setup_app.command("set-user-setting")
def set_user_setting(
    ctx: typer.Context,
    agent_id: AgentId,
    setting_id: Annotated[str, typer.Argument(help="Setting id from user-settings.")],
    value: Annotated[str, typer.Argument(help="One of the setting's options.")],
    existing_triggers: Annotated[
        Literal["keep_running", "disable_affected"] | None,
        typer.Option("--existing-triggers", help="What happens to triggers people already made."),
    ] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Change what people who use an agent may do with it."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.set_user_setting(agent_id, setting_id, value, existing_triggers=existing_triggers),
        warning=f"This sets {setting_id} to {value} for everyone who uses agent {agent_id}.",
        yes=yes,
        json_output=json_output,
        show=show_user_settings,
    )


@wiki_app.command("query")
def query_agent_wiki(
    ctx: typer.Context,
    agent_id: AgentId,
    card_type: Annotated[WikiCardType | None, typer.Option("--type", help="Filter by card type.")] = None,
    entity_key: Annotated[str | None, typer.Option("--entity-key", help="Read one entity's card.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Read the cards in an agent's wiki."""
    if entity_key is not None and card_type is None:
        exit_with_error(GumloopError("Pass --type with --entity-key."), json_output=json_output)
    run_command(
        ctx,
        lambda client: client.agents.query_wiki(agent_id, type=card_type, entity_key=entity_key),
        json_output,
        show_items("type", "entity_key", "name", "summary", empty="No wiki cards found.", items=lambda r: r.cards),
    )


@wiki_app.command("delete-fact")
def delete_wiki_fact(
    ctx: typer.Context,
    agent_id: AgentId,
    fact_id: Annotated[str, typer.Argument(help="Fact id.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Delete one fact from an agent's wiki."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.delete_wiki_fact(agent_id, fact_id),
        warning=f"This deletes fact {fact_id} from the wiki of agent {agent_id}. You cannot undo it.",
        yes=yes,
        json_output=json_output,
        show=lambda _: print_line(f"Deleted fact {fact_id}."),
    )
