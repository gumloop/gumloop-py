from __future__ import annotations

from pathlib import Path
from typing import Annotated
from typing import Literal

import typer

from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import Args
from gumloop.cli.commands._run import ArgsFile
from gumloop.cli.commands._run import ArgsJson
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import read_request
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._run import run_done_command
from gumloop.cli.commands._table import print_items
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.cli.commands.discovery import organizations_app
from gumloop.cli.commands.notifications import ArchivedBefore
from gumloop.cli.commands.notifications import ArchivedFrom
from gumloop.cli.commands.notifications import ArchivedLimit
from gumloop.cli.commands.notifications import ArchivedType
from gumloop.cli.commands.notifications import LocationId
from gumloop.cli.commands.notifications import Search
from gumloop.cli.commands.notifications import show_archived
from gumloop.cli.commands.skills import read_skill_files
from gumloop.cli.errors import exit_with_error
from gumloop.types import OrganizationAgentCreditUsageListResponse
from gumloop.types import OrganizationInsightsView
from gumloop.types import OrganizationSkillsUsage

agent_defaults_app = typer.Typer(help="Manage the settings new agents start with.", no_args_is_help=True)
agent_resources_app = typer.Typer(help="Manage the skills and sources every agent gets.", no_args_is_help=True)
agent_registry_app = typer.Typer(help="Manage the organization's agent registry.", no_args_is_help=True)
provider_tenants_app = typer.Typer(
    help="Manage the Slack workspaces and Microsoft tenants agents may be used from.", no_args_is_help=True
)
organization_skills_app = typer.Typer(help="Manage the skills the organization keeps in Gumloop.", no_args_is_help=True)
session_privacy_app = typer.Typer(help="Choose who sees sessions in the organization.", no_args_is_help=True)
organization_reports_app = typer.Typer(help="Manage the organization's scheduled reports.", no_args_is_help=True)
organizations_app.add_typer(agent_defaults_app, name="agent-defaults")
organizations_app.add_typer(agent_resources_app, name="agent-resources")
organizations_app.add_typer(agent_registry_app, name="agent-registry")
organizations_app.add_typer(provider_tenants_app, name="provider-tenants")
organizations_app.add_typer(organization_skills_app, name="skills")
organizations_app.add_typer(session_privacy_app, name="session-privacy")
organizations_app.add_typer(organization_reports_app, name="reports")

OrganizationId = Annotated[str, typer.Argument(help="Organization id.")]
TeamId = Annotated[str, typer.Argument(help="Team id.")]
ResourceType = Annotated[Literal["skill", "knowledge_source"], typer.Argument(help="Kind of resource.")]
ResourceId = Annotated[str, typer.Argument(help="Skill id or knowledge source id.")]
ResourceMode = Annotated[Literal["enforced", "default"], typer.Argument(help="Always attached, or attached to start.")]
ReportType = Annotated[str, typer.Argument(help="Report type, such as organization_impact.")]
SkillRole = Literal["viewer", "use_only"]

show_defaults = show_fields("agent_id", "model_setup")
show_resources = show_items(
    "resource_type", "resource_id", "name", "mode", empty="No resources set.", items=lambda response: response.items
)
show_registry = show_fields("platform", "registry_ref", "mode", "configured", "has_management_api_token")
show_default_teams = show_items(
    "id", "name", "role", empty="Not shared with a team.", items=lambda response: response.teams
)
show_report = show_fields("report_type", "enabled", "cadence")


def _show_credit_usage(response: OrganizationAgentCreditUsageListResponse) -> None:
    columns = ["id", "name", "team_id", "source", "monthly_credit_limit", "used", "at_limit", "credits_last_30_days"]
    if response.at_limit is not None and response.at_limit.items:
        print_line("At their limit:")
        print_items(response.at_limit.items, columns, empty="")
        print_line("")
    print_items(response.data, columns, empty="No agents found.")
    print_line(f"agents: {response.total_count}, at their limit: {response.at_limit_count}")
    print_next_cursor(response.next_cursor)


def _show_skills_usage(response: OrganizationSkillsUsage) -> None:
    show_fields("total_runs", "previous_total_runs", "change_ratio", "period_start_at", "period_end_at", "timezone")(response)
    print_items(response.daily, ["date", "runs"], empty="No runs in this period.")


@organizations_app.command(
    "insights",
    epilog=(
        "Example:\n  gumloop organizations insights org_abc agents"
        ' --args-json \'{"start_date":"2026-12-01","end_date":"2026-12-30"}\''
    ),
)
def get_insights(
    ctx: typer.Context,
    organization_id: OrganizationId,
    view: Annotated[OrganizationInsightsView, typer.Argument(help="Which numbers to read.")],
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """Read one view of the organization's numbers. The JSON holds the view's filters."""
    filters = read_request(args_json, args_file, args, json_output) if args_json or args_file or args else {}
    run_command(
        ctx,
        lambda client: client.organizations.get_insights(
            organization_id, view, page_size=limit, cursor=cursor, **filters
        ),
        json_output,
    )


@organizations_app.command(
    "credit-usage", epilog="Example:\n  gumloop organizations credit-usage org_abc --group at_limit"
)
def list_credit_usage(
    ctx: typer.Context,
    organization_id: OrganizationId,
    search: Search = None,
    teams: Annotated[list[str] | None, typer.Option("--team", help="Only agents in this team. Repeatable.")] = None,
    source: Annotated[
        Literal["user", "organization"] | None, typer.Option("--source", help="Whose credits the agent uses.")
    ] = None,
    budget: Annotated[
        Literal["capped", "uncapped"] | None, typer.Option("--budget", help="With or without a monthly limit.")
    ] = None,
    group: Annotated[
        Literal["at_limit", "other"] | None, typer.Option("--group", help="Only agents at their limit, or the rest.")
    ] = None,
    sort: Annotated[Literal["credits_desc", "credits_asc"] | None, typer.Option("--sort")] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List every agent's credits, its monthly limit and who owns it."""
    run_command(
        ctx,
        lambda client: client.organizations.list_agent_credit_usage(
            organization_id,
            search=search,
            team_ids=teams,
            source=source,
            budget=budget,
            group=group,
            sort=sort,
            page_size=limit,
            cursor=cursor,
        ),
        json_output,
        _show_credit_usage,
    )


@organizations_app.command("evaluation-members")
def list_evaluation_members(
    ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False
) -> None:
    """List the members an organization evaluation can cover."""
    run_command(
        ctx,
        lambda client: client.organizations.list_evaluation_target_members(organization_id),
        json_output,
        show_items("id", "email", "agent_count", empty="No members found.", items=lambda response: response.members),
    )


@organizations_app.command("evaluation-agents")
def list_evaluation_agents(
    ctx: typer.Context,
    organization_id: OrganizationId,
    owner_id: Annotated[str, typer.Option("--owner-id", help="A team id or a member's user id.")],
    json_output: JsonOutput = False,
) -> None:
    """List the agents of one team or member an organization evaluation can cover."""
    run_command(
        ctx,
        lambda client: client.organizations.list_evaluation_target_agents(organization_id, owner_id),
        json_output,
        show_items("id", "name", "owner_id", empty="No agents found.", items=lambda response: response.agents),
    )


@organizations_app.command("evaluation-builder-sessions")
def list_evaluation_builder_sessions(
    ctx: typer.Context,
    organization_id: OrganizationId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List your sessions with the evaluation builder."""
    run_command(
        ctx,
        lambda client: client.organizations.list_evaluation_builder_sessions(
            organization_id, page_size=limit, cursor=cursor
        ),
        json_output,
        show_items("session_id", "evaluation_id", "name", empty="No builder sessions found."),
    )


@organizations_app.command(
    "set-gumball-name", epilog="Example:\n  gumloop organizations set-gumball-name org_abc Atlas"
)
def set_gumball_name(
    ctx: typer.Context,
    organization_id: OrganizationId,
    display_name: Annotated[str | None, typer.Argument(help="New name. Omit to go back to the default name.")] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Rename Gumball for everyone in the organization."""
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.set_gumball_display_name(organization_id, display_name),
        warning=f"This changes what Gumball is called for everyone in organization {organization_id}.",
        yes=yes,
        json_output=json_output,
        show=show_fields("display_name"),
    )


@organizations_app.command("channel-access")
def get_channel_access(
    ctx: typer.Context,
    organization_id: OrganizationId,
    channel: Annotated[Literal["slack", "teams"], typer.Argument(help="Where agents are reached.")],
    json_output: JsonOutput = False,
) -> None:
    """Show whether agents can be used from Slack or Teams without a linked person."""
    run_command(
        ctx,
        lambda client: client.organizations.get_channel_access(organization_id, channel),
        json_output,
        show_fields(
            "channel", "status", "service_account_configured", "slack_workspace_configured", "teams_tenant_configured"
        ),
    )


@organizations_app.command("archived-items", epilog="Example:\n  gumloop organizations archived-items org_abc agents")
def list_archived_items(
    ctx: typer.Context,
    organization_id: OrganizationId,
    item_type: ArchivedType,
    search: Search = None,
    location_id: LocationId = None,
    owner_id: Annotated[str | None, typer.Option("--owner-id", help="Only items this person owns.")] = None,
    archived_from: ArchivedFrom = None,
    archived_before: ArchivedBefore = None,
    limit: ArchivedLimit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List everything archived in the organization."""
    run_command(
        ctx,
        lambda client: client.organizations.list_archived_items(
            organization_id,
            item_type,
            search=search,
            location_id=location_id,
            owner_id=owner_id,
            archived_from=archived_from,
            archived_before=archived_before,
            page_size=limit,
            cursor=cursor,
        ),
        json_output,
        show_archived,
    )


@agent_defaults_app.command("get")
def get_agent_defaults(ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False) -> None:
    """Show the agent that holds the defaults, and the model setup. Read the defaults with agents get."""
    run_command(
        ctx, lambda client: client.organizations.get_agent_default_settings(organization_id), json_output, show_defaults
    )


@agent_defaults_app.command("set-up")
def set_up_agent_defaults(ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False) -> None:
    """Create the agent that holds the defaults. Edit the defaults with agents update."""
    run_command(
        ctx,
        lambda client: client.organizations.set_up_agent_default_settings(organization_id),
        json_output,
        show_defaults,
    )


@agent_defaults_app.command("delete")
def delete_agent_defaults(
    ctx: typer.Context, organization_id: OrganizationId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Remove the organization's agent defaults."""
    confirm_or_exit(
        warning=f"This removes the settings new agents start with in organization {organization_id}.",
        question="Remove the defaults?",
        yes=yes,
        json_output=json_output,
    )
    run_done_command(
        ctx,
        lambda client: client.organizations.delete_agent_default_settings(organization_id),
        json_output,
        done="Removed the agent defaults.",
        result={"deleted": True, "organization_id": organization_id},
    )


@agent_defaults_app.command(
    "set-model",
    epilog=(
        "Example:\n  gumloop organizations agent-defaults set-model org_abc"
        ' --args-json \'{"presets":{"default":"anthropic/claude-sonnet-4"}}\''
    ),
)
def set_agent_default_model(
    ctx: typer.Context,
    organization_id: OrganizationId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Set the model new agents start on, and what each model preset means."""
    request = read_request(args_json, args_file, args, json_output)
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.set_agent_default_model(organization_id, request),
        warning=f"This changes the model setup for agents in organization {organization_id} that use the defaults.",
        yes=yes,
        json_output=json_output,
        show=show_defaults,
    )


@agent_resources_app.command("list")
def list_agent_resources(ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False) -> None:
    """List the skills and sources every agent gets."""
    run_command(
        ctx, lambda client: client.organizations.list_agent_resources(organization_id), json_output, show_resources
    )


@agent_resources_app.command(
    "add", epilog="Example:\n  gumloop organizations agent-resources add org_abc skill skill_abc enforced"
)
def add_agent_resource(
    ctx: typer.Context,
    organization_id: OrganizationId,
    resource_type: ResourceType,
    resource_id: ResourceId,
    mode: ResourceMode,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Give every agent a skill or a source. The JSON holds the resource's config, when it takes one."""
    config = read_request(args_json, args_file, args, json_output) if args_json or args_file or args else None
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.add_agent_resource(
            organization_id, resource_type, resource_id, mode, config=config
        ),
        warning=f"This gives every agent in organization {organization_id} {resource_type} {resource_id}.",
        yes=yes,
        json_output=json_output,
        show=show_resources,
    )


@agent_resources_app.command("update")
def update_agent_resource(
    ctx: typer.Context,
    organization_id: OrganizationId,
    resource_type: ResourceType,
    resource_id: ResourceId,
    mode: ResourceMode,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Change how every agent gets a skill or a source. Without JSON the config is cleared."""
    config = read_request(args_json, args_file, args, json_output) if args_json or args_file or args else None
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.update_agent_resource(
            organization_id, resource_type, resource_id, mode, config
        ),
        warning=f"This changes {resource_type} {resource_id} for every agent in organization {organization_id}.",
        yes=yes,
        json_output=json_output,
        show=show_resources,
    )


@agent_resources_app.command("remove")
def remove_agent_resource(
    ctx: typer.Context,
    organization_id: OrganizationId,
    resource_type: ResourceType,
    resource_id: ResourceId,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Stop giving every agent a skill or a source."""
    confirm_or_exit(
        warning=f"Agents in organization {organization_id} no longer get {resource_type} {resource_id} from it.",
        question="Remove it?",
        yes=yes,
        json_output=json_output,
    )
    run_done_command(
        ctx,
        lambda client: client.organizations.remove_agent_resource(organization_id, resource_type, resource_id),
        json_output,
        done=f"Removed {resource_type} {resource_id}.",
        result={"deleted": True, "resource_type": resource_type, "resource_id": resource_id},
    )


@agent_registry_app.command("get")
def get_agent_registry(ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False) -> None:
    """Show which registry the organization's agents are published to."""
    run_command(
        ctx, lambda client: client.organizations.get_agent_registry(organization_id), json_output, show_registry
    )


@agent_registry_app.command("set", epilog="Example:\n  gumloop organizations agent-registry set org_abc --clear")
def set_agent_registry(
    ctx: typer.Context,
    organization_id: OrganizationId,
    platform: Annotated[str | None, typer.Option("--platform", help="Where the registry runs.")] = None,
    registry_ref: Annotated[str | None, typer.Option("--registry-ref", help="The registry, from registries.")] = None,
    clear: Annotated[bool, typer.Option("--clear", help="Stop publishing to a registry.")] = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Choose the registry the organization's agents are published to, or clear it."""
    if clear == (platform is not None or registry_ref is not None):
        exit_with_error(GumloopError("Pass --platform and --registry-ref, or --clear."), json_output=json_output)
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.set_agent_registry(organization_id, platform, registry_ref),
        warning=f"This changes where organization {organization_id} publishes its agents.",
        yes=yes,
        json_output=json_output,
        show=show_registry,
    )


@agent_registry_app.command("registries")
def list_agent_registries(
    ctx: typer.Context,
    organization_id: OrganizationId,
    platform: Annotated[str | None, typer.Option("--platform", help="Only registries on this platform.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """List the registries the organization can publish to."""
    run_command(
        ctx,
        lambda client: client.organizations.list_agent_registries(organization_id, platform=platform),
        json_output,
        show_items("ref", "name", "region", empty="No registries found.", items=lambda response: response.registries),
    )


@agent_registry_app.command("revoke-directory-key")
def revoke_directory_key(
    ctx: typer.Context, organization_id: OrganizationId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Revoke the key that reads the organization's agent directory."""
    confirm_or_exit(
        warning=f"Whatever reads the agent directory of organization {organization_id} with this key stops working.",
        question="Revoke the key?",
        yes=yes,
        json_output=json_output,
    )
    run_done_command(
        ctx,
        lambda client: client.organizations.revoke_agent_directory_key(organization_id),
        json_output,
        done="Revoked the agent directory key.",
        result={"revoked": True, "organization_id": organization_id},
    )


@provider_tenants_app.command("list")
def list_provider_tenants(ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False) -> None:
    """List the Slack workspaces and Microsoft tenants agents may be used from."""
    run_command(
        ctx,
        lambda client: client.organizations.list_provider_tenants(organization_id),
        json_output,
        show_items(
            "provider",
            "id",
            "name",
            "added_at",
            "added_by_email",
            empty="None added.",
            items=lambda response: response.provider_tenants,
        ),
    )


@provider_tenants_app.command("add-microsoft")
def add_microsoft_tenant(
    ctx: typer.Context, organization_id: OrganizationId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Let agents be used from the Microsoft tenant your connected Microsoft account belongs to."""
    confirm_or_exit(
        warning=f"This lets people in your Microsoft tenant reach the agents of organization {organization_id}.",
        question="Add the tenant?",
        yes=yes,
        json_output=json_output,
    )
    run_done_command(
        ctx,
        lambda client: client.organizations.add_microsoft_agent_access(organization_id),
        json_output,
        done="Added your Microsoft tenant.",
        result={"added": True, "organization_id": organization_id},
    )


@provider_tenants_app.command(
    "remove", epilog="Example:\n  gumloop organizations provider-tenants remove org_abc slack T0123"
)
def remove_provider_tenant(
    ctx: typer.Context,
    organization_id: OrganizationId,
    provider: Annotated[Literal["slack", "microsoft"], typer.Argument(help="Which provider.")],
    provider_tenant_id: Annotated[str, typer.Argument(help="Workspace or tenant id, from list.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Stop agents from being used from a Slack workspace or a Microsoft tenant."""
    confirm_or_exit(
        warning=f"People in {provider} {provider_tenant_id} can no longer reach the agents of {organization_id}.",
        question="Remove it?",
        yes=yes,
        json_output=json_output,
    )
    run_done_command(
        ctx,
        lambda client: client.organizations.remove_provider_agent_access(organization_id, provider, provider_tenant_id),
        json_output,
        done=f"Removed {provider} {provider_tenant_id}.",
        result={"deleted": True, "provider": provider, "provider_tenant_id": provider_tenant_id},
    )


@organization_skills_app.command("list")
def list_organization_skills(
    ctx: typer.Context,
    organization_id: OrganizationId,
    search: Search = None,
    sort_order: Annotated[str | None, typer.Option("--sort-order", help="How to order the skills.")] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the skills the organization keeps in Gumloop."""
    run_command(
        ctx,
        lambda client: client.organizations.list_skills(
            organization_id, search=search, sort_order=sort_order, page_size=limit, cursor=cursor
        ),
        json_output,
        show_items("id", "name", "access", "role", "description", empty="No organization skills found."),
    )


@organization_skills_app.command("create", epilog="Example:\n  gumloop organizations skills create org_abc ./SKILL.md")
def create_organization_skill(
    ctx: typer.Context,
    organization_id: OrganizationId,
    files: Annotated[list[Path], typer.Argument(help="A SKILL.md, loose files, or one .zip or .skill archive.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Upload files as a new organization skill. It starts with the default access."""
    try:
        payload_files = read_skill_files(files)
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.create_skill(organization_id, payload_files),
        warning=f"This adds a skill to organization {organization_id} and shares it as the defaults say.",
        yes=yes,
        json_output=json_output,
        show=show_fields("id", "name", "version_id", "version"),
    )


@organization_skills_app.command("usage")
def organization_skills_usage(
    ctx: typer.Context,
    organization_id: OrganizationId,
    scope: Annotated[
        Literal["all", "hosted"] | None, typer.Option("--scope", help="All organization skills, or those kept here.")
    ] = None,
    chart_timezone: Annotated[str | None, typer.Option("--timezone", help="IANA timezone for the days.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Show how often the organization's skills ran."""
    run_command(
        ctx,
        lambda client: client.organizations.get_skills_usage(
            organization_id, scope=scope, chart_timezone=chart_timezone
        ),
        json_output,
        _show_skills_usage,
    )


@organization_skills_app.command("default-teams")
def list_default_teams(ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False) -> None:
    """List the teams a new organization skill is shared with."""
    run_command(
        ctx,
        lambda client: client.organizations.list_skill_default_teams(organization_id),
        json_output,
        show_default_teams,
    )


@organization_skills_app.command("set-default-general-access")
def set_default_general_access(
    ctx: typer.Context,
    organization_id: OrganizationId,
    access: Annotated[Literal["restricted", "organization"], typer.Argument(help="Who can use a new skill.")],
    role: Annotated[SkillRole | None, typer.Option("--role", help="Role for the organization.")] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Choose whether a new organization skill is open to everyone in the organization."""
    audience = "everyone in the organization" if access == "organization" else "only the default teams"
    confirm_or_exit(
        warning=f"New skills of organization {organization_id} will be available to {audience}.",
        question="Change the default?",
        yes=yes,
        json_output=json_output,
    )
    run_done_command(
        ctx,
        lambda client: client.organizations.set_skill_default_general_access(organization_id, access, role=role),
        json_output,
        done=f"New organization skills are now available to {audience}.",
        result={"organization_id": organization_id, "access": access, "role": role},
    )


@organization_skills_app.command("set-default-team")
def set_default_team(
    ctx: typer.Context,
    organization_id: OrganizationId,
    team_id: TeamId,
    role: Annotated[SkillRole, typer.Argument(help="Role for the team.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Share new organization skills with a team, or change the team's role."""
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.set_skill_default_team(organization_id, team_id, role),
        warning=f"New skills of organization {organization_id} will give team {team_id} the {role} role.",
        yes=yes,
        json_output=json_output,
        show=show_default_teams,
    )


@organization_skills_app.command("remove-default-team")
def remove_default_team(
    ctx: typer.Context,
    organization_id: OrganizationId,
    team_id: TeamId,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Stop sharing new organization skills with a team."""
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.remove_skill_default_team(organization_id, team_id),
        warning=f"New skills of organization {organization_id} will no longer be shared with team {team_id}.",
        yes=yes,
        json_output=json_output,
        show=show_default_teams,
    )


@session_privacy_app.command("get")
def get_session_privacy(ctx: typer.Context, organization_id: OrganizationId, json_output: JsonOutput = False) -> None:
    """Show whether members see only their own sessions."""
    run_command(
        ctx, lambda client: client.organizations.get_session_privacy(organization_id), json_output, show_fields("mode")
    )


@session_privacy_app.command("set", epilog="Example:\n  gumloop organizations session-privacy set org_abc own_session")
def set_session_privacy(
    ctx: typer.Context,
    organization_id: OrganizationId,
    mode: Annotated[str, typer.Argument(help="current: each agent's own sharing. own_session: only your own.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Choose who sees sessions in the organization."""
    run_confirmed_command(
        ctx,
        lambda client: client.organizations.set_session_privacy(organization_id, mode),
        warning=f"This changes who can see sessions for everyone in organization {organization_id}.",
        yes=yes,
        json_output=json_output,
        show=show_fields("mode"),
    )


@organization_reports_app.command("get")
def get_report(
    ctx: typer.Context, organization_id: OrganizationId, report_type: ReportType, json_output: JsonOutput = False
) -> None:
    """Show whether a report is on, how often it is sent and to whom."""
    run_command(
        ctx,
        lambda client: client.organizations.get_scheduled_report(organization_id, report_type),
        json_output,
        show_report,
    )


@organization_reports_app.command(
    "set",
    epilog=(
        "Example:\n  gumloop organizations reports set org_abc organization_impact"
        ' --args-json \'{"cadence":"weekly","enabled":true,'
        '"destinations":[{"destination_type":"email_address","destination_id":"ada@example.com"}]}\''
    ),
)
def update_report(
    ctx: typer.Context,
    organization_id: OrganizationId,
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
        lambda client: client.organizations.update_scheduled_report(organization_id, report_type, request),
        json_output,
        show_report,
    )


@organization_reports_app.command("send-test")
def send_test_report(
    ctx: typer.Context,
    organization_id: OrganizationId,
    report_type: ReportType,
    cadence: Annotated[str | None, typer.Option("--cadence", help="weekly or monthly.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Send yourself a test of a report."""
    run_command(
        ctx,
        lambda client: client.organizations.send_test_scheduled_report(organization_id, report_type, cadence=cadence),
        json_output,
        show_fields("queued", "channels"),
    )
