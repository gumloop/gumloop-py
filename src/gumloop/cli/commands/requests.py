from __future__ import annotations

from typing import Annotated
from typing import Literal

import typer

from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import Args
from gumloop.cli.commands._run import ArgsFile
from gumloop.cli.commands._run import ArgsJson
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import read_request
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._table import print_items
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.types import RequestListResponse
from gumloop.types import RequestResponse

requests_app = typer.Typer(help="Read, send and answer requests, such as asks for access.", no_args_is_help=True)

RequestId = Annotated[str, typer.Argument(help="Request id.")]
RequestType = Annotated[str, typer.Argument(help="Request type, such as session_access.")]
Limit = Annotated[int | None, typer.Option("--limit", min=1, max=50, help="Maximum number of rows to return.")]

REQUEST_COLUMNS = ["id", "type", "status", "created_at", "url"]


def _show_requests(response: RequestListResponse) -> None:
    print_items(response.data, REQUEST_COLUMNS, empty="No requests found.")
    if response.pending_count is not None:
        print_line(f"pending: {response.pending_count}")
    print_next_cursor(response.next_cursor)


def _show_request(response: RequestResponse) -> None:
    request = response.request
    show_fields(
        "id", "type", "status", "created_at", "resolved_at", "expires_at", "can_decide", "available_actions", "url"
    )(request)
    if request.requester is not None:
        print_line(f"requester: {request.requester.email or request.requester.user_id}")
    show_fields("details")(request)


@requests_app.command("list", epilog="Example:\n  gumloop requests list --status all")
def list_requests(
    ctx: typer.Context,
    status: Annotated[
        Literal["pending", "resolved", "all"] | None, typer.Option("--status", help="Defaults to pending.")
    ] = None,
    agent_id: Annotated[str | None, typer.Option("--agent-id", help="Only requests about this agent.")] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the requests waiting on you, or the ones already answered."""
    run_command(
        ctx,
        lambda client: client.requests.list(status=status, agent_id=agent_id, page_size=limit, cursor=cursor),
        json_output,
        _show_requests,
    )


@requests_app.command(
    "pending", epilog='Example:\n  gumloop requests pending session_access --args-json \'{"target_id":"session_abc"}\''
)
def list_pending(
    ctx: typer.Context,
    request_type: RequestType,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """List the requests you sent for one item that are still waiting. The JSON holds the type's lookup fields."""
    lookup = read_request(args_json, args_file, args, json_output) if args_json or args_file or args else {}
    run_command(
        ctx,
        lambda client: client.requests.list_pending(request_type, **lookup),
        json_output,
        show_items(*REQUEST_COLUMNS, empty="No requests found.", items=lambda response: response.requests),
    )


@requests_app.command(
    "recipients",
    epilog=(
        "Example:\n  gumloop requests recipients agent_access"
        ' --args-json \'{"target_id":"agent_abc","requested_role":"viewer"}\''
    ),
)
def list_recipients(
    ctx: typer.Context,
    request_type: RequestType,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Show who can answer a request before you send it. The JSON holds the type's lookup fields."""
    lookup = read_request(args_json, args_file, args, json_output) if args_json or args_file or args else {}
    run_command(ctx, lambda client: client.requests.list_recipients(request_type, **lookup), json_output)


@requests_app.command("get")
def get_request(ctx: typer.Context, request_id: RequestId, json_output: JsonOutput = False) -> None:
    """Show one request and what you can do with it."""
    run_command(ctx, lambda client: client.requests.retrieve(request_id), json_output, _show_request)


@requests_app.command(
    "create",
    epilog=(
        "Example:\n  gumloop requests create agent_access"
        ' --args-json \'{"target_id":"agent_abc","requested_role":"viewer","recipient_user_id":"user_1"}\''
    ),
)
def create_request(
    ctx: typer.Context,
    request_type: RequestType,
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    json_output: JsonOutput = False,
) -> None:
    """Send a request. The JSON holds the type's own fields."""
    payload = read_request(args_json, args_file, args, json_output)
    run_command(
        ctx,
        lambda client: client.requests.create(request_type, payload),
        json_output,
        show_fields("request_id", "type", "recipient_email", "email_sent", "reused_pending", "url", "manage_url"),
    )


@requests_app.command("dismiss-all")
def dismiss_all(ctx: typer.Context, yes: Yes = False, json_output: JsonOutput = False) -> None:
    """Dismiss every request waiting on you."""
    confirm_or_exit(
        warning="This dismisses every request waiting on you.",
        question="Dismiss them all?",
        yes=yes,
        json_output=json_output,
    )
    run_command(
        ctx, lambda client: client.requests.dismiss_all(), json_output, show_fields("dismissed_count", "pending_count")
    )


@requests_app.command("resend")
def resend_request(
    ctx: typer.Context,
    request_id: RequestId,
    attempt_id: Annotated[
        str | None, typer.Option("--attempt-id", help="A UUID for this resend. Reuse it to try again safely.")
    ] = None,
    json_output: JsonOutput = False,
) -> None:
    """Send a request you made again."""
    run_command(
        ctx,
        lambda client: client.requests.resend(request_id, attempt_id=attempt_id),
        json_output,
        show_fields("request_id", "attempt_id"),
    )


@requests_app.command(
    "decide",
    epilog=(
        "Examples:\n  gumloop requests decide request_abc accept\n"
        '  gumloop requests decide request_abc accept --args-json \'{"values":{"question":"answer"}}\''
    ),
)
def decide_request(
    ctx: typer.Context,
    request_id: RequestId,
    action: Annotated[Literal["accept", "reject", "dismiss", "withdraw"], typer.Argument(help="What to do with it.")],
    args_json: ArgsJson = None,
    args_file: ArgsFile = None,
    args: Args = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Accept, reject, dismiss or withdraw a request. The JSON holds the answer, for the types that take one."""
    answer = read_request(args_json, args_file, args, json_output) if args_json or args_file or args else None
    if action == "accept":
        confirm_or_exit(
            warning=f"This accepts request {request_id} and gives what it asks for.",
            question=f"Accept request {request_id}?",
            yes=yes,
            json_output=json_output,
        )
    run_command(
        ctx,
        lambda client: client.requests.decide(request_id, action, answer),
        json_output,
        show_fields("request_id", "status", "outcome"),
    )
