from __future__ import annotations

from typing import Annotated

import typer

from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.cli.commands.agent_reach import ChannelId
from gumloop.cli.commands.agent_reach import channels_app
from gumloop.cli.commands.agent_reach import show_channel

slack_bots_app = typer.Typer(help="Give an agent its own Slack bot.", no_args_is_help=True)

BotId = Annotated[str, typer.Argument(help="Slack bot id.")]
AccountId = Annotated[
    str | None, typer.Option("--account-id", help="Connected Slack account to use. Defaults to your default one.")
]
AccountTeamId = Annotated[
    str | None, typer.Option("--account-team-id", help="Use this team's connected Slack account instead of your own.")
]
Limit = Annotated[int | None, typer.Option("--limit", min=1, max=1000, help="Maximum number of rows to return.")]

show_membership = show_fields("status", "is_private")
show_install = show_fields("id", "status", "install_url")


@channels_app.command("release-imessage")
def release_imessage(ctx: typer.Context, agent_id: AgentId, yes: Yes = False, json_output: JsonOutput = False) -> None:
    """Give up an agent's iMessage number for good."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.release_imessage_number(agent_id),
        warning=f"This gives up the iMessage number of agent {agent_id}. You may not get the same number back.",
        yes=yes,
        json_output=json_output,
        show=show_channel,
    )


@channels_app.command("create-slack")
def create_slack_channel(
    ctx: typer.Context,
    agent_id: AgentId,
    name: Annotated[str, typer.Argument(help="Name for the new channel.")],
    private: Annotated[bool, typer.Option("--private", help="Make it a private channel.")] = False,
    account_id: AccountId = None,
    account_team_id: AccountTeamId = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Create a Slack channel with an agent in it."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.create_slack_channel(
            agent_id, name, is_private=private, account_id=account_id, team_id=account_team_id
        ),
        warning=f"This creates Slack channel {name} and lets everyone in it reach agent {agent_id}.",
        yes=yes,
        json_output=json_output,
        show=show_channel,
    )


@channels_app.command("available-slack")
def list_available_slack_channels(
    ctx: typer.Context,
    agent_id: AgentId,
    account_id: AccountId = None,
    account_team_id: AccountTeamId = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List Slack channels an agent can be added to."""
    run_command(
        ctx,
        lambda client: client.agents.list_available_slack_channels(
            agent_id, account_id=account_id, team_id=account_team_id, page_size=limit, cursor=cursor
        ),
        json_output,
        show_items("id", "name", "is_private", empty="No Slack channels found."),
    )


@channels_app.command("slack-membership")
def get_slack_membership(
    ctx: typer.Context,
    agent_id: AgentId,
    channel_id: ChannelId,
    account_id: AccountId = None,
    account_team_id: AccountTeamId = None,
    json_output: JsonOutput = False,
) -> None:
    """Check whether the Gumloop bot is in a Slack channel."""
    run_command(
        ctx,
        lambda client: client.agents.get_slack_bot_membership(
            agent_id, channel_id, account_id=account_id, team_id=account_team_id
        ),
        json_output,
        show_membership,
    )


@channels_app.command("join-slack")
def join_slack_channel(
    ctx: typer.Context,
    agent_id: AgentId,
    channel_id: ChannelId,
    account_id: AccountId = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Invite the Gumloop bot to a Slack channel."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.add_slack_bot_to_channel(agent_id, channel_id, account_id=account_id),
        warning=f"This invites the Gumloop bot to Slack channel {channel_id}.",
        yes=yes,
        json_output=json_output,
        show=show_membership,
    )


@channels_app.command("consent-teams")
def consent_to_teams_channel(
    ctx: typer.Context, agent_id: AgentId, channel_id: ChannelId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Let an agent use your accounts for everyone in a Microsoft Teams channel."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.consent_to_teams_channel(agent_id, channel_id),
        warning=f"This lets agent {agent_id} act with your accounts for everyone in Teams channel {channel_id}.",
        yes=yes,
        json_output=json_output,
        show=show_channel,
    )


@slack_bots_app.command("list")
def list_bots(
    ctx: typer.Context, agent_id: AgentId, limit: Limit = None, cursor: Cursor = None, json_output: JsonOutput = False
) -> None:
    """List an agent's own Slack bots."""
    run_command(
        ctx,
        lambda client: client.agents.list_slack_bots(agent_id, page_size=limit, cursor=cursor),
        json_output,
        show_items("id", "name", "workspace_name", "is_default", "tasks", "last_used_at", empty="No Slack bots found."),
    )


@slack_bots_app.command("available")
def list_available_bots(
    ctx: typer.Context, agent_id: AgentId, limit: Limit = None, cursor: Cursor = None, json_output: JsonOutput = False
) -> None:
    """List Slack bots you could add to an agent."""
    run_command(
        ctx,
        lambda client: client.agents.list_available_slack_bots(agent_id, page_size=limit, cursor=cursor),
        json_output,
        show_items(
            "id",
            "name",
            "workspace_name",
            "unavailable_reason",
            "connected_agent_name",
            empty="No Slack bots found.",
        ),
    )


@slack_bots_app.command("accounts")
def list_bot_accounts(
    ctx: typer.Context, agent_id: AgentId, limit: Limit = None, cursor: Cursor = None, json_output: JsonOutput = False
) -> None:
    """List your Slack accounts and whether each may create bots."""
    run_command(
        ctx,
        lambda client: client.agents.list_slack_bot_accounts(agent_id, page_size=limit, cursor=cursor),
        json_output,
        show_items("id", "workspace_name", "can_create_bots", empty="No Slack accounts found."),
    )


@slack_bots_app.command("create")
def create_bot(
    ctx: typer.Context,
    agent_id: AgentId,
    name: Annotated[str, typer.Option("--name", help="The bot's name in Slack.")],
    handle: Annotated[str, typer.Option("--handle", help="The bot's @ handle.")],
    account_id: Annotated[str, typer.Option("--account-id", help="Your Slack account that may create bots.")],
    description: Annotated[str | None, typer.Option("--description")] = None,
    bot_id: Annotated[
        str | None, typer.Option("--bot-id", help="Id for the new bot, a UUID. Reuse it to try again safely.")
    ] = None,
    account_team_id: AccountTeamId = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Create a Slack bot for an agent. Slack may still ask you to install it."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.create_slack_bot(
            agent_id,
            id=bot_id,
            name=name,
            handle=handle,
            account_id=account_id,
            description=description,
            team_id=account_team_id,
        ),
        warning=f"This creates Slack bot {name} for agent {agent_id}.",
        yes=yes,
        json_output=json_output,
        show=show_install,
    )


@slack_bots_app.command("install")
def install_bot(
    ctx: typer.Context,
    agent_id: AgentId,
    bot_id: BotId,
    account_team_id: AccountTeamId = None,
    json_output: JsonOutput = False,
) -> None:
    """Pick up an unfinished install and get its link."""
    run_command(
        ctx,
        lambda client: client.agents.install_slack_bot(agent_id, bot_id, team_id=account_team_id),
        json_output,
        show_install,
    )


@slack_bots_app.command("add")
def add_bot(
    ctx: typer.Context,
    agent_id: AgentId,
    bot_id: BotId,
    default: Annotated[
        bool | None, typer.Option("--default/--not-default", help="Use this bot when the agent posts.")
    ] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Connect a Slack bot to an agent."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.add_slack_bot(agent_id, bot_id, is_default=default),
        warning=f"This lets people reach agent {agent_id} through Slack bot {bot_id}.",
        yes=yes,
        json_output=json_output,
        show=show_channel,
    )


@slack_bots_app.command("remove")
def remove_bot(
    ctx: typer.Context, agent_id: AgentId, bot_id: BotId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Disconnect a Slack bot from an agent."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.remove_slack_bot(agent_id, bot_id),
        warning=f"People can no longer reach agent {agent_id} through Slack bot {bot_id}.",
        yes=yes,
        json_output=json_output,
        show=show_channel,
    )
