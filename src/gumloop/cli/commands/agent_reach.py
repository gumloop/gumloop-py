from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import typer

from gumloop import Gumloop
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._item_access import ParsedItemAccess
from gumloop.cli.commands._item_access import apply_item_access
from gumloop.cli.commands._item_access import json_option
from gumloop.cli.commands._item_access import link_option
from gumloop.cli.commands._item_access import link_role_option
from gumloop.cli.commands._item_access import organization_option
from gumloop.cli.commands._item_access import remove_option
from gumloop.cli.commands._item_access import remove_team_option
from gumloop.cli.commands._item_access import share_option
from gumloop.cli.commands._item_access import share_team_option
from gumloop.cli.commands._item_access import show_item_access
from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import Args
from gumloop.cli.commands._run import ArgsFile
from gumloop.cli.commands._run import ArgsJson
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import read_request
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import print_rows
from gumloop.types import AgentAppRuleResponse
from gumloop.types import AgentChannel
from gumloop.types import AgentChannelKind
from gumloop.types import AgentChannelListResponse
from gumloop.types import AgentCredits

agent_reach_app = typer.Typer()
credits_app = typer.Typer(help="Read and change whose credits an agent uses, and its limit.", no_args_is_help=True)
channels_app = typer.Typer(help="Manage where people can reach an agent.", no_args_is_help=True)
agent_reach_app.add_typer(credits_app, name="credits")
agent_reach_app.add_typer(channels_app, name="channels")

RuleId = Annotated[str, typer.Argument(help="App rule id.")]
ChannelId = Annotated[str, typer.Argument(help="Channel id.")]
Kind = Annotated[AgentChannelKind, typer.Argument(help="Kind of channel.")]
ChannelOfKind = Annotated[
    str | None, typer.Argument(help="Channel or bot id, for the kinds an agent can have several of.")
]
Alias = Annotated[
    str | None,
    typer.Option("--alias", help="For email and hosting: the part of the address you choose."),
]
AccountId = Annotated[
    str | None, typer.Option("--account-id", help="Connected Slack account to use. Defaults to your default one.")
]
AccountTeamId = Annotated[
    str | None, typer.Option("--account-team-id", help="Use this team's connected Slack account instead of your own.")
]


@agent_reach_app.command("access", epilog="Example:\n  gumloop agents access agent_abc --json")
def agent_access(ctx: typer.Context, agent_id: AgentId, json_output: Annotated[bool, json_option()] = False) -> None:
    """Show who can use an agent."""
    show_item_access(ctx, json_output=json_output, read=lambda client: client.agents.get_access(agent_id))


@agent_reach_app.command(
    "set-access",
    epilog="Example:\n  gumloop agents set-access agent_abc --share ada@example.com:editor --organization viewer",
)
def set_agent_access(
    ctx: typer.Context,
    agent_id: AgentId,
    share: Annotated[list[str] | None, share_option()] = None,
    remove: Annotated[list[str] | None, remove_option()] = None,
    share_team: Annotated[list[str] | None, share_team_option()] = None,
    remove_team: Annotated[list[str] | None, remove_team_option()] = None,
    organization: Annotated[str | None, organization_option()] = None,
    link: Annotated[str | None, link_option()] = None,
    link_role: Annotated[str | None, link_role_option()] = None,
    yes: Yes = False,
    json_output: Annotated[bool, json_option()] = False,
) -> None:
    """Change who can use an agent. Grants you do not name are kept."""

    def confirm(parsed: ParsedItemAccess) -> None:
        confirm_or_exit(
            warning=f"This changes who can use agent {agent_id}: {parsed.describe()}.",
            question=f"Change access to agent {agent_id}?",
            yes=yes,
            json_output=json_output,
        )

    apply_item_access(
        ctx,
        share=share,
        remove=remove,
        share_team=share_team,
        remove_team=remove_team,
        organization=organization,
        link=link,
        link_role=link_role,
        json_output=json_output,
        update=lambda client, parsed: client.agents.update_access(
            agent_id, share=parsed.share, remove=parsed.remove, link=parsed.link
        ),
        confirm=confirm,
    )


def _show_credits(response: AgentCredits) -> None:
    print_line(f"Credits come from: {response.source}")
    limit = response.monthly_credit_limit
    print_line(f"Monthly credit limit: {'none' if limit is None else limit}")
    if response.used is not None:
        print_line(f"Used this month: {response.used}")
    if response.resets_at:
        print_line(f"Resets: {response.resets_at}")


@credits_app.command("get")
def get_credits(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Show whose credits an agent uses, its monthly limit and what is used."""
    run_command(ctx, lambda client: client.agents.get_credits(agent_id), json_output, _show_credits)


@credits_app.command("set-limit")
def set_credit_limit(
    ctx: typer.Context,
    agent_id: AgentId,
    monthly_credit_limit: Annotated[int, typer.Argument(min=0, help="Credits the agent may use each month.")],
    json_output: JsonOutput = False,
) -> None:
    """Set an agent's monthly credit limit. Work already running can go past it."""
    run_command(
        ctx, lambda client: client.agents.set_credit_limit(agent_id, monthly_credit_limit), json_output, _show_credits
    )


@credits_app.command("remove-limit")
def remove_credit_limit(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Remove an agent's monthly credit limit."""
    run_command(ctx, lambda client: client.agents.remove_credit_limit(agent_id), json_output, _show_credits)


@credits_app.command("set-source")
def set_credit_source(
    ctx: typer.Context,
    agent_id: AgentId,
    source: Annotated[str, typer.Argument(help="Whose credits to use: user or organization.")],
    json_output: JsonOutput = False,
) -> None:
    """Choose whose credits an agent uses."""
    run_command(
        ctx,
        lambda client: client.agents.set_credit_source(agent_id, source),
        json_output,
        lambda response: print_line(f"Credits come from: {response.source}"),
    )


def _show_rule(response: AgentAppRuleResponse) -> None:
    rule = response.app_rule
    print_rows(["ID", "STATUS", "SERVER", "NAME"], [[rule.id, rule.status, rule.server_id, rule.name]])


@agent_reach_app.command(
    "create-app-rule",
    epilog=(
        "Example:\n"
        "  gumloop agents create-app-rule agent_abc"
        ' --args-json \'{"name":"No deletes","server_id":"gmail",'
        '"config":{"tool_names":["delete_email"],"check_type":"before","action":"block"}}\''
    ),
)
def create_app_rule(
    ctx: typer.Context,
    agent_id: AgentId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Add a connector rule. The JSON has the shape app-rules prints."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(ctx, lambda client: client.agents.create_app_rule(agent_id, request), json_output, _show_rule)


@agent_reach_app.command("update-app-rule")
def update_app_rule(
    ctx: typer.Context,
    agent_id: AgentId,
    rule_id: RuleId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Change a connector rule. Fields you leave out are unchanged."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(ctx, lambda client: client.agents.update_app_rule(agent_id, rule_id, request), json_output, _show_rule)


@agent_reach_app.command("delete-app-rule")
def delete_app_rule(
    ctx: typer.Context, agent_id: AgentId, rule_id: RuleId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Delete a connector rule."""
    confirm_or_exit(
        warning=f"This deletes app rule {rule_id} from agent {agent_id}. You cannot undo it.",
        question=f"Delete app rule {rule_id}?",
        yes=yes,
        json_output=json_output,
    )
    run_command(
        ctx,
        lambda client: client.agents.delete_app_rule(agent_id, rule_id),
        json_output,
        lambda _: print_line(f"Deleted app rule {rule_id}."),
    )


def _print_channels(channels: list[AgentChannel]) -> None:
    print_rows(
        ["TYPE", "ID", "NAME", "ADDRESS", "ENABLED"],
        [
            [channel.type, channel.id, channel.name, channel.address, "yes" if channel.enabled else "no"]
            for channel in channels
        ],
    )


def show_channel(channel: AgentChannel) -> None:
    _print_channels([channel])


def _show_channels(response: AgentChannelListResponse) -> None:
    if response.data:
        _print_channels(response.data)
    else:
        print_line("No channels found.")
    print_next_cursor(response.next_cursor)


def _describe_channel(kind: AgentChannelKind, channel_id: str | None) -> str:
    return f"{kind.value} {channel_id}" if channel_id else kind.value


def _change_channel(
    ctx: typer.Context,
    operation: Callable[[Gumloop], AgentChannel],
    *,
    warning: str,
    yes: bool,
    json_output: bool,
) -> None:
    confirm_or_exit(warning=warning, question="Change this channel?", yes=yes, json_output=json_output)
    run_command(ctx, operation, json_output, show_channel)


@channels_app.command("list")
def list_channels(
    ctx: typer.Context,
    agent_id: AgentId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the channels where people can reach an agent."""
    run_command(
        ctx,
        lambda client: client.agents.list_channels(agent_id, page_size=limit, cursor=cursor),
        json_output,
        _show_channels,
    )


@channels_app.command(
    "set",
    epilog=(
        "Examples:\n  gumloop agents channels set agent_abc email --alias support\n"
        "  gumloop agents channels set agent_abc slack C0123456789\n"
        "  gumloop agents channels set agent_abc slack_bot bot_123 --default"
    ),
)
def set_channel(
    ctx: typer.Context,
    agent_id: AgentId,
    kind: Kind,
    channel_id: ChannelOfKind = None,
    alias: Alias = None,
    account_id: AccountId = None,
    account_team_id: AccountTeamId = None,
    default: Annotated[
        bool | None, typer.Option("--default/--not-default", help="For slack_bot: use this bot when the agent posts.")
    ] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Turn on a way to reach an agent, or change it."""
    _change_channel(
        ctx,
        lambda client: client.agents.set_channel(
            agent_id,
            kind,
            channel_id,
            alias=alias,
            account_id=account_id,
            team_id=account_team_id,
            is_default=default,
        ),
        warning=f"This lets people reach agent {agent_id} through {_describe_channel(kind, channel_id)}.",
        yes=yes,
        json_output=json_output,
    )


@channels_app.command("remove", epilog="Example:\n  gumloop agents channels remove agent_abc slack C0123456789")
def remove_channel(
    ctx: typer.Context,
    agent_id: AgentId,
    kind: Kind,
    channel_id: ChannelOfKind = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Turn off a way to reach an agent."""
    _change_channel(
        ctx,
        lambda client: client.agents.remove_channel(agent_id, kind, channel_id),
        warning=f"People can no longer reach agent {agent_id} through {_describe_channel(kind, channel_id)}.",
        yes=yes,
        json_output=json_output,
    )
