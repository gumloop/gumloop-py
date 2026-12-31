from __future__ import annotations

from datetime import datetime
from typing import Annotated

import typer

from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import AgentId
from gumloop.cli.commands._run import Args
from gumloop.cli.commands._run import ArgsFile
from gumloop.cli.commands._run import ArgsJson
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import read_request
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import print_rows
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.types import AgentTriggerInviteListResponse
from gumloop.types import AgentTriggerInviteResult
from gumloop.types import SharedAgentTriggerListResponse

configuration_app = typer.Typer()
triggers_app = typer.Typer(help="Manage agent schedules, webhooks and integration triggers.", no_args_is_help=True)
knowledge_app = typer.Typer(help="Attach and scope agent Brain sources.", no_args_is_help=True)
subagents_app = typer.Typer(help="Manage which subagents an agent can call.", no_args_is_help=True)
configuration_app.add_typer(triggers_app, name="triggers")
configuration_app.add_typer(knowledge_app, name="knowledge-sources")
configuration_app.add_typer(subagents_app, name="subagents")
TriggerId = Annotated[str, typer.Argument(help="Trigger id.")]
InviteId = Annotated[str, typer.Argument(help="Invite id.")]


@configuration_app.command("delete")
def delete_agent(ctx: typer.Context, agent_id: AgentId, yes: Yes = False, json_output: JsonOutput = False) -> None:
    """Delete a custom agent. You cannot undo it; only Gumloop support can restore it.

    Asks for confirmation first. With --json or without a terminal, the command
    is refused unless you pass --yes. The server refuses platform agents.
    """
    confirm_or_exit(
        warning=(
            f"This deletes agent {agent_id}. You cannot undo it; only Gumloop support can restore a deleted agent."
        ),
        question=f"Delete agent {agent_id}?",
        yes=yes,
        json_output=json_output,
    )
    run_command(ctx, lambda client: client.agents.delete(agent_id), json_output)


@configuration_app.command("set-abilities")
def set_abilities(
    ctx: typer.Context,
    agent_id: AgentId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Update native abilities and their settings; omitted abilities are unchanged."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(ctx, lambda client: client.agents.update_abilities(agent_id, request), json_output)


@configuration_app.command("app-rules")
def list_app_rules(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """List the agent's connector rules."""
    run_command(ctx, lambda client: client.agents.list_app_rules(agent_id), json_output)


@knowledge_app.command("list")
def list_sources(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """List Brain sources attached to the agent."""
    run_command(ctx, lambda client: client.agents.list_knowledge_sources(agent_id), json_output)


@knowledge_app.command("attach")
def attach_source(
    ctx: typer.Context,
    agent_id: AgentId,
    connector_id: Annotated[str, typer.Argument(help="Brain source id.")],
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Attach a Brain source. Optional JSON is the SDK KnowledgeSourceScope object."""
    config = (
        read_request(args_json, args_file, args, json_output)
        if any(value is not None for value in (args_json, args_file, args))
        else None
    )
    run_command(
        ctx, lambda client: client.agents.attach_knowledge_source(agent_id, connector_id, config=config), json_output
    )


@knowledge_app.command("detach")
def detach_source(
    ctx: typer.Context,
    agent_id: AgentId,
    connector_id: Annotated[str, typer.Argument(help="Brain source id.")],
    json_output: JsonOutput = False,
) -> None:
    """Detach a Brain source without deleting it."""
    run_command(ctx, lambda client: client.agents.detach_knowledge_source(agent_id, connector_id), json_output)


@subagents_app.command("attach")
def attach_subagent(
    ctx: typer.Context,
    agent_id: AgentId,
    subagent_id: Annotated[str, typer.Argument(help="Agent to allow as a subagent.")],
    json_output: JsonOutput = False,
) -> None:
    """Allow delegation to an existing agent in the same workspace."""
    run_command(ctx, lambda client: client.agents.attach_subagent(agent_id, subagent_id), json_output)


@subagents_app.command("detach")
def detach_subagent(
    ctx: typer.Context,
    agent_id: AgentId,
    subagent_id: Annotated[str, typer.Argument(help="Subagent to detach.")],
    json_output: JsonOutput = False,
) -> None:
    """Remove an allowed subagent."""
    run_command(ctx, lambda client: client.agents.detach_subagent(agent_id, subagent_id), json_output)


@triggers_app.command("list")
def list_triggers(
    ctx: typer.Context,
    agent_id: AgentId,
    limit: Annotated[int | None, typer.Option("--limit")] = None,
    cursor: Annotated[str | None, typer.Option("--cursor")] = None,
    json_output: JsonOutput = False,
) -> None:
    """List triggers; webhook secrets are retrieved separately."""
    run_command(ctx, lambda client: client.agents.list_triggers(agent_id, page_size=limit, cursor=cursor), json_output)


@triggers_app.command("create")
def create_trigger(
    ctx: typer.Context,
    agent_id: AgentId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Create a schedule, webhook or integration from the SDK request shape."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(ctx, lambda client: client.agents.create_trigger(agent_id, request), json_output)


@triggers_app.command("update")
def update_trigger(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Edit or enable/disable a trigger; send enabled=false to pause it."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(ctx, lambda client: client.agents.update_trigger(agent_id, trigger_id, request), json_output)


@triggers_app.command("delete")
def delete_trigger(
    ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Delete an agent trigger. You cannot undo it; to pause a trigger, update it with enabled=false."""
    confirm_or_exit(
        warning=f"This deletes trigger {trigger_id} from agent {agent_id}. You cannot undo it.",
        question=f"Delete trigger {trigger_id}?",
        yes=yes,
        json_output=json_output,
    )
    run_command(ctx, lambda client: client.agents.delete_trigger(agent_id, trigger_id), json_output)


@triggers_app.command("webhook-url")
def webhook_url(ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, json_output: JsonOutput = False) -> None:
    """Retrieve the webhook URL including its secret, on demand."""
    run_command(ctx, lambda client: client.agents.get_trigger_webhook_url(agent_id, trigger_id), json_output)


@triggers_app.command("catalog")
def trigger_catalog(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Discover supported operators, parameter schemas and required account types."""
    run_command(ctx, lambda client: client.agents.list_trigger_operators(agent_id), json_output)


@triggers_app.command("get")
def get_trigger(ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, json_output: JsonOutput = False) -> None:
    """Read current trigger status and public configuration."""
    run_command(ctx, lambda client: client.agents.get_trigger(agent_id, trigger_id), json_output)


@triggers_app.command("runs")
def trigger_runs(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    limit: Annotated[int | None, typer.Option("--limit", min=1, max=100)] = None,
    cursor: Annotated[str | None, typer.Option("--cursor")] = None,
    state: Annotated[
        list[str] | None, typer.Option("--state", help="Filter by state; repeat to include more than one.")
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """List trigger runs and credit metadata with cursor pagination."""
    run_command(
        ctx,
        lambda client: client.agents.list_trigger_runs(
            agent_id, trigger_id, page_size=limit, cursor=cursor, states=state
        ),
        json_output,
    )


@triggers_app.command("stats")
def trigger_stats(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    poll_days: Annotated[
        int | None, typer.Option("--poll-days", min=1, max=90, help="Also show what checking for new work cost by day.")
    ] = None,
    timezone: Annotated[str | None, typer.Option("--timezone", help="Timezone for --poll-days.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Read run counts and existing run/poll credit totals."""
    run_command(
        ctx,
        lambda client: client.agents.get_trigger_stats(agent_id, trigger_id, poll_days=poll_days, timezone=timezone),
        json_output,
    )


@triggers_app.command("run")
def run_trigger(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    event_id: Annotated[
        str | None, typer.Option("--event-id", help="Calendar event to prepare for. Meeting prep triggers only.")
    ] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Run a trigger now."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.run_trigger(agent_id, trigger_id, event_id=event_id),
        warning=f"This runs trigger {trigger_id} for real, and uses credits.",
        yes=yes,
        json_output=json_output,
        show=show_fields("session_id"),
    )


@triggers_app.command("sharing")
def get_trigger_sharing(
    ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, json_output: JsonOutput = False
) -> None:
    """Show whether a trigger is shared with people who use the agent."""
    run_command(
        ctx,
        lambda client: client.agents.get_trigger_sharing(agent_id, trigger_id),
        json_output,
        show_fields("trigger_id", "is_shared"),
    )


@triggers_app.command("share")
def share_trigger(
    ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Let people who use the agent make their own copy of a trigger."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.share_trigger(agent_id, trigger_id),
        warning=f"Everyone who uses agent {agent_id} can make their own copy of trigger {trigger_id}.",
        yes=yes,
        json_output=json_output,
        show=show_fields("trigger_id", "is_shared"),
    )


@triggers_app.command("unshare")
def unshare_trigger(
    ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Stop sharing a trigger."""
    run_confirmed_command(
        ctx,
        lambda client: client.agents.unshare_trigger(agent_id, trigger_id),
        warning=f"People can no longer make their own copy of trigger {trigger_id}.",
        yes=yes,
        json_output=json_output,
        show=show_fields("trigger_id", "is_shared"),
    )


@triggers_app.command("copies")
def list_trigger_copies(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the copies people made of a shared trigger."""
    run_command(
        ctx,
        lambda client: client.agents.list_trigger_copies(agent_id, trigger_id, page_size=limit, cursor=cursor),
        json_output,
        show_items("id", "enabled", "status", "created_at", empty="No copies found."),
    )


def _show_shared_triggers(response: SharedAgentTriggerListResponse) -> None:
    if not response.data:
        print_line("No shared triggers found.")
    else:
        print_rows(
            ["ID", "TYPE", "NAME", "YOUR COPY", "ACCOUNTS NEEDED", "PARAMETERS NEEDED", "TIMEZONE NEEDED"],
            [
                [
                    trigger.id,
                    trigger.type,
                    trigger.name,
                    trigger.my_trigger_id,
                    ", ".join(trigger.accounts_needed),
                    ", ".join(trigger.parameters_needed),
                    "yes" if trigger.timezone_needed else "no",
                ]
                for trigger in response.data
            ],
        )
    print_next_cursor(response.next_cursor)


@triggers_app.command("shared")
def list_shared_triggers(
    ctx: typer.Context,
    agent_id: AgentId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List triggers other people share on this agent, and what each needs from you."""
    run_command(
        ctx,
        lambda client: client.agents.list_shared_triggers(agent_id, page_size=limit, cursor=cursor),
        json_output,
        _show_shared_triggers,
    )


@triggers_app.command("subscribe")
def subscribe_to_trigger(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Make your own copy of a shared trigger. JSON takes credentials_to_use, parameters and timezone."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(
        ctx,
        lambda client: client.agents.subscribe_to_trigger(agent_id, trigger_id, request),
        json_output,
        lambda response: print_line(
            f"Your copy is trigger {response.trigger.id}, turned {'on' if response.trigger.enabled else 'off'}."
        ),
    )


def _show_invites(response: AgentTriggerInviteListResponse) -> None:
    if not response.data:
        print_line("No invites found.")
    else:
        print_rows(
            ["ID", "EMAIL", "STATUS", "CREATED"],
            [[invite.id, invite.email, invite.status, invite.created_at] for invite in response.data],
        )
    print_next_cursor(response.next_cursor)


def _print_invite_results(results: list[AgentTriggerInviteResult]) -> None:
    print_rows(
        ["EMAIL", "OUTCOME", "INVITE", "GIVEN AGENT ACCESS"],
        [
            [result.email, result.outcome, result.invite_id, "yes" if result.granted_agent_access else "no"]
            for result in results
        ],
    )


@triggers_app.command("invites")
def list_trigger_invites(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List invites to a shared trigger."""
    run_command(
        ctx,
        lambda client: client.agents.list_trigger_invites(agent_id, trigger_id, page_size=limit, cursor=cursor),
        json_output,
        _show_invites,
    )


@triggers_app.command("invite")
def invite_to_trigger(
    ctx: typer.Context,
    agent_id: AgentId,
    trigger_id: TriggerId,
    emails: Annotated[list[str], typer.Argument(help="One or more email addresses.")],
    note: Annotated[str | None, typer.Option("--note", help="Message to send with the invite.")] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Invite people to a shared trigger."""
    confirm_or_exit(
        warning=(
            f"This invites {', '.join(emails)} to trigger {trigger_id}, and gives them access to agent {agent_id} if"
            " they have none."
        ),
        question="Send these invites?",
        yes=yes,
        json_output=json_output,
    )
    run_command(
        ctx,
        lambda client: client.agents.invite_to_trigger(agent_id, trigger_id, emails, note=note),
        json_output,
        lambda response: _print_invite_results(response.results),
    )


@triggers_app.command("withdraw-invite")
def withdraw_trigger_invite(
    ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, invite_id: InviteId, json_output: JsonOutput = False
) -> None:
    """Withdraw an invite nobody has answered."""
    run_command(
        ctx,
        lambda client: client.agents.withdraw_trigger_invite(agent_id, trigger_id, invite_id),
        json_output,
        lambda invite: print_line(f"Invite {invite.id}: {invite.status}"),
    )


@triggers_app.command("resend-invite")
def resend_trigger_invite(
    ctx: typer.Context, agent_id: AgentId, trigger_id: TriggerId, invite_id: InviteId, json_output: JsonOutput = False
) -> None:
    """Send an invite again."""
    run_command(
        ctx,
        lambda client: client.agents.resend_trigger_invite(agent_id, trigger_id, invite_id),
        json_output,
        lambda result: _print_invite_results([result]),
    )


@configuration_app.command("eval-config")
def get_eval_config(ctx: typer.Context, agent_id: AgentId, json_output: JsonOutput = False) -> None:
    """Read agent evaluation configuration."""
    run_command(ctx, lambda client: client.agents.get_evaluation_config(agent_id), json_output)


@configuration_app.command("set-eval-config")
def set_eval_config(
    ctx: typer.Context,
    agent_id: AgentId,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Update evaluation configuration; supplied lists replace existing lists."""
    request = read_request(args_json, args_file, args, json_output)
    run_command(ctx, lambda client: client.agents.update_evaluation_config(agent_id, request), json_output)


@configuration_app.command("eval-results")
def list_eval_results(
    ctx: typer.Context,
    agent_id: AgentId,
    grade: Annotated[str | None, typer.Option("--grade")] = None,
    status: Annotated[str | None, typer.Option("--status")] = None,
    created_after: Annotated[datetime | None, typer.Option("--created-after")] = None,
    created_before: Annotated[datetime | None, typer.Option("--created-before")] = None,
    session_id: Annotated[str | None, typer.Option("--session-id")] = None,
    organization_evaluation_id: Annotated[str | None, typer.Option("--organization-evaluation-id")] = None,
    limit: Annotated[int | None, typer.Option("--limit")] = None,
    cursor: Annotated[str | None, typer.Option("--cursor")] = None,
    json_output: JsonOutput = False,
) -> None:
    """List evaluation results with filters and cursor pagination."""
    run_command(
        ctx,
        lambda client: client.agents.list_evaluations(
            agent_id,
            grade=grade,
            status=status,
            created_after=created_after,
            created_before=created_before,
            session_id=session_id,
            organization_evaluation_id=organization_evaluation_id,
            page_size=limit,
            cursor=cursor,
        ),
        json_output,
    )


@configuration_app.command("eval-result")
def get_eval_result(
    ctx: typer.Context,
    agent_id: AgentId,
    evaluation_id: Annotated[str, typer.Argument(help="Evaluation result id.")],
    json_output: JsonOutput = False,
) -> None:
    """Read one agent evaluation result."""
    run_command(ctx, lambda client: client.agents.get_evaluation(agent_id, evaluation_id), json_output)
