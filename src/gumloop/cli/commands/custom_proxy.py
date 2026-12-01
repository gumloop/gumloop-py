from __future__ import annotations

import asyncio
import base64
import json
import os
import socket
import sys
import time
from datetime import datetime
from datetime import timezone
from typing import Annotated

import httpx
import keyring.errors
import typer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import ValidationError
from rich.markup import escape as escape_markup

from gumloop import APIStatusError
from gumloop import GumloopError
from gumloop._client import DEFAULT_BASE_URL
from gumloop._version import __version__
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.console import console
from gumloop.cli.console import error_console
from gumloop.cli.console import print_json
from gumloop.cli.context import CliContext
from gumloop.cli.credentials import Credentials
from gumloop.cli.credentials import load_credentials
from gumloop.cli.custom_proxy_key import CustomProxyConnectionStatus
from gumloop.cli.custom_proxy_key import CustomProxyRegistration
from gumloop.cli.custom_proxy_key import backend_host
from gumloop.cli.custom_proxy_key import forget
from gumloop.cli.custom_proxy_key import forget_connection_status
from gumloop.cli.custom_proxy_key import forget_registration
from gumloop.cli.custom_proxy_key import load_connection_status
from gumloop.cli.custom_proxy_key import load_key
from gumloop.cli.custom_proxy_key import load_or_create_key
from gumloop.cli.custom_proxy_key import load_registration
from gumloop.cli.custom_proxy_key import save_connection_status
from gumloop.cli.custom_proxy_key import save_registration
from gumloop.cli.custom_proxy_lock import custom_proxy_lock
from gumloop.cli.custom_proxy_lock import is_running
from gumloop.cli.custom_proxy_service import CustomProxyService
from gumloop.cli.custom_proxy_service import CustomProxyServiceDetails
from gumloop.cli.custom_proxy_service import NoBackgroundService
from gumloop.cli.custom_proxy_service import executable_version
from gumloop.cli.custom_proxy_service import gumloop_executable
from gumloop.cli.custom_proxy_service import service_for_current_platform
from gumloop.cli.errors import exit_with_error
from gumloop.linked_proxy.connection import GatewayConnection
from gumloop.linked_proxy.connection import GatewayTokenUnavailable
from gumloop.linked_proxy.connection import SignedOut
from gumloop.linked_proxy.connection import SignInRefused
from gumloop.linked_proxy.connection import UpgradeRequired
from gumloop.linked_proxy.destinations import Target
from gumloop.linked_proxy.sign_in import public_key_text
from gumloop.linked_proxy.tls_check import TlsInspected
from gumloop.linked_proxy.tls_check import check_tls_not_inspected
from gumloop.types import CustomProxyGatewayToken

proxy_app = typer.Typer(
    help="Let your agents' browser go out to the internet through this computer.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

_NAME_MAX_LENGTH = 100
_CREDENTIAL_OVERRIDES = ("GUMLOOP_ACCESS_TOKEN", "GUMLOOP_API_KEY", "GUMLOOP_USER_ID")
_ROLE_DENIED = "Your organization's roles don't allow you to use personal proxies. Ask an admin to turn them on."
# Why this member can't use personal proxies right now, keyed by Gumloop API error code.
_UNAVAILABLE_REASONS = {
    "policy_denied": _ROLE_DENIED,
    "organization_permission_required": _ROLE_DENIED,
    "insufficient_permissions": _ROLE_DENIED,
    "tier_required_enterprise": "Personal proxies need an Enterprise plan.",
    "route_not_found": "Personal proxies aren't available for your organization yet.",
    "feature_restricted": "Your organization is in read-only mode, so personal proxies are paused.",
}
# The only refusal that forgets the registration.
_REMOVED = "personal_custom_proxy_not_found"
# Also what the API answers when the rollout flag can't be read, so connect retries it.
_NOT_RELEASED = "route_not_found"
# The org is in read-only mode, which lasts until an admin turns it off.
_READ_ONLY = "feature_restricted"
_RETRIED_CODES = frozenset({_NOT_RELEASED, _READ_ONLY})
_RETRIED_STATUSES = frozenset({408, 409, 429})
# Gumloop answered 401 to a login that can't be refreshed, such as a revoked API key.
_LOGIN_REJECTED = "login_rejected"
_CONNECT_WAIT_SECONDS = 10.0
_STOP_WAIT_SECONDS = 5.0
_POLL_SECONDS = 0.25


@proxy_app.command(
    "link",
    epilog=(
        "Examples:\n  gumloop browser proxy link\n  gumloop browser proxy link --name 'Office desktop'\n"
        "  gumloop browser proxy link --foreground"
    ),
)
def link(
    ctx: typer.Context,
    name: Annotated[
        str | None,
        typer.Option(
            "--name", help="Name for this computer in Gumloop when it is first linked. Default: its hostname."
        ),
    ] = None,
    foreground: Annotated[
        bool,
        typer.Option(
            "--foreground",
            help="Run in the foreground instead of as a background service.",
        ),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="With --foreground, show each site agents open."),
    ] = False,
    yes: Yes = False,
) -> None:
    """Link this computer and keep it connected in the background, or in this terminal with --foreground."""
    cli: CliContext = ctx.obj
    host = backend_host(cli.effective_base_url)
    started = datetime.now(timezone.utc)
    try:
        if not _signed_in(host):
            raise GumloopError(f"Run `gumloop login` first. Linking this computer needs a stored login for {host}.")
        # The background service runs as the stored login, so it couldn't connect a computer added as anyone else.
        overrides = [variable for variable in _CREDENTIAL_OVERRIDES if os.environ.get(variable)]
        if overrides:
            raise GumloopError(
                f"Linking this computer can't use {', '.join(overrides)}. "
                "Save the login with `gumloop login`, then retry."
            )
        try:
            service: CustomProxyService | None = service_for_current_platform()
        except NoBackgroundService:
            service = None
        service_installed = service is not None and service.is_installed()
        if (foreground or service is not None) and not service_installed and is_running(host):
            raise GumloopError(
                "This computer is already connected from a terminal. Stop it there with Ctrl-C, then run this again."
            )
        if foreground and service_installed:
            confirm_or_exit(
                warning="This computer is already connected from a background service.",
                question="Stop it and connect from here instead?",
                yes=yes,
                json_output=False,
            )
        executable = gumloop_executable() if service is not None and not foreground else None
        check_tls_not_inspected()
        key = load_or_create_key(host)
        registration = load_registration(host)
        if registration is not None and _is_someone_else(registration, _stored_credentials()):
            raise GumloopError(
                "This computer is linked to another Gumloop user. Run `gumloop browser proxy unlink`, then link again."
            )
        _register(cli, host, key, name, registration)
        if foreground and service is not None and service_installed:
            service.remove()
        elif service is not None and executable is not None:
            service.install(executable)
    except TlsInspected as error:
        exit_with_error(_tls_inspected_error(error))
    except (GumloopError, ValidationError, httpx.HTTPError) as error:
        exit_with_error(_explained(error))

    if foreground:
        _wait_until_stopped(host)
        _connect(host, verbose=verbose)
        return
    if service is None or executable is None:
        console.print(
            "It can't stay connected in the background: this computer has no systemd user session. "
            "Run `gumloop browser proxy link --foreground` and keep it open, for example in tmux."
        )
        return
    _print_first_connection(_wait_for_connection(host, started))
    if sys.platform.startswith("linux"):
        console.print("[dim]It connects when you log in, once your keyring is unlocked.[/dim]")
    service_version = executable_version(executable)
    if service_version != __version__:
        console.print(
            f"[yellow]Note:[/yellow] the background service runs `{escape_markup(str(executable))}`, "
            f"which is Gumloop CLI {escape_markup(service_version or 'of an unknown version')}, not {__version__}. "
            "Run `gumloop update`, then `gumloop browser proxy link` again."
        )


@proxy_app.command("status")
def status(
    ctx: typer.Context,
    json_output: Annotated[bool, typer.Option("--json", help="Print the status as JSON.")] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show more detail."),
    ] = False,
) -> None:
    """Show whether this computer is linked and whether it is connected."""
    cli: CliContext = ctx.obj
    host = backend_host(cli.effective_base_url)
    registration = load_registration(host)
    service = _service_or_none()
    service_installed = service is not None and service.is_installed()
    service_details = service.describe() if service is not None and service_installed else None
    running = registration is not None and is_running(host)
    connection = load_connection_status(host) if running else None
    if registration is None:
        state = None
    elif not running:
        state = "not_running"
    else:
        state = "connected" if connection and connection.connected else "connecting"
    if json_output:
        print_json(
            {
                "backend": host,
                "custom_proxy_id": registration.custom_proxy_id if registration else None,
                "name": registration.name if registration else None,
                "user_id": registration.user_id if registration else None,
                "service_installed": service_installed,
                "service_kind": service_details.kind if service_details else None,
                "service_path": str(service_details.path) if service_details else None,
                "service_executable": (
                    str(service_details.executable_path)
                    if service_details and service_details.executable_path
                    else None
                ),
                "service_log": service_details.log if service_details else None,
                "state": state,
                "since": connection.since.isoformat() if connection else None,
                "last_error": connection.last_error if connection else None,
                "running_since": _iso(connection.running_since) if connection else None,
                "pid": connection.pid if connection else None,
                "cli_version": connection.cli_version if connection else None,
                "reconnects": connection.reconnects if connection else None,
                "last_disconnect_at": _iso(connection.last_disconnect_at) if connection else None,
                "last_disconnect_reason": connection.last_disconnect_reason if connection else None,
            }
        )
        return

    if registration is None:
        console.print("This computer is not linked. Run `gumloop browser proxy link`.")
        return
    prefix = f'"{escape_markup(registration.name)}"'
    if not running:
        start = "link" if service is not None else "link --foreground"
        console.print(f"{prefix}: not running. Run `gumloop browser proxy {start}` to start.")
    elif connection and connection.connected:
        restarted = (
            f", running since {_clock_time(connection.running_since)}"
            if connection.running_since and connection.reconnects
            else ""
        )
        console.print(
            f"{prefix}: connected for {_duration(connection.since)} (since {_clock_time(connection.since)}){restarted}."
        )
    elif connection and connection.last_error:
        console.print(f"{prefix}: connecting. Last attempt failed: {escape_markup(connection.last_error)}.")
    else:
        console.print(f"{prefix}: connecting.")
    if verbose:
        _print_details(host, registration, connection, service, service_details)


@proxy_app.command("unlink")
def unlink(ctx: typer.Context, yes: Yes = False) -> None:
    """Unlink this computer from Gumloop, and delete its key from this computer."""
    cli: CliContext = ctx.obj
    host = backend_host(cli.effective_base_url)
    if load_registration(host) is not None:
        confirm_or_exit(
            warning=(
                "This deletes this computer's personal proxy from Gumloop and its key from this computer. "
                "Agents set to use it can no longer browse through it."
            ),
            question="Unlink this computer?",
            yes=yes,
            json_output=False,
        )
    try:
        removed = remove_custom_proxy(cli, host)
    except (GumloopError, httpx.HTTPError) as error:
        exit_with_error(_explained(error))
    if removed:
        console.print("Unlinked this computer and deleted its key.")
    else:
        console.print("This computer is not linked.")


def remove_custom_proxy(cli: CliContext, host: str) -> bool:
    """Returns whether there was a personal proxy to unlink. When Gumloop can't
    delete it, the key and registration stay so the removal can be retried."""
    login_host = _login_host(_stored_credentials())
    service_still_needed = login_host != host and load_registration(login_host) is not None
    service = None if service_still_needed else _service_or_none()
    registration = load_registration(host)
    service_installed = service is not None and service.is_installed()
    if service is not None and service_installed:
        service.remove()
    if registration is not None:
        _delete_custom_proxy(cli, registration.custom_proxy_id)
    forget(host)
    return service_installed or registration is not None


def remove_stored_login_custom_proxy() -> bool:
    """Unlinks the stored login's personal proxy, whatever overrides the current command has."""
    credentials = _stored_credentials()
    return remove_custom_proxy(CliContext(credentials=credentials), _login_host(credentials))


@proxy_app.command("connect", hidden=True)
def connect(
    ctx: typer.Context,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show more detail while connected."),
    ] = False,
) -> None:
    """Run the personal proxy for the background service."""
    cli: CliContext = ctx.obj
    _connect(backend_host(cli.effective_base_url), verbose=verbose)


def _connect(host: str, *, verbose: bool) -> None:
    """A clean exit means the background service should stay down."""
    custom_proxy_id: str | None = None
    try:
        with custom_proxy_lock(host):
            registration = load_registration(host)
            if registration is None:
                error_console.print("This computer is not linked. Run `gumloop browser proxy link`.")
                return
            custom_proxy_id = registration.custom_proxy_id
            # The registration stays, so `link` can replace its personal proxy in Gumloop.
            key = load_key(host)
            if key is None or registration.public_key != public_key_text(key):
                error_console.print(
                    "This computer's personal proxy key is gone from the OS keychain. "
                    "Run `gumloop browser proxy link` to link it again."
                )
                return
            check_tls_not_inspected()
            recorder = _ConnectionRecorder(host)

            def on_connected() -> None:
                if recorder.connected():
                    console.print(
                        "[green]Connected.[/green] Agents can now send browser traffic through this computer. "
                        "Press Ctrl-C to stop."
                    )

            connection = GatewayConnection(
                gateway_url=registration.gateway_url,
                linked_proxy_id=registration.custom_proxy_id,
                key=key,
                signed_in=lambda: _owner_login(host, registration) is not None,
                gateway_token=lambda: _gateway_token(host, registration),
                on_open=_print_destination if verbose else None,
                on_connected=on_connected,
                on_failed=recorder.failed,
            )
            try:
                asyncio.run(connection.run())
            finally:
                forget_connection_status(host)
    except TlsInspected as error:
        exit_with_error(_tls_inspected_error(error))
    except SignInRefused as refusal:
        if refusal.reason == _REMOVED:
            # `link` doesn't take the lock, so it may have saved a new registration meanwhile.
            current = load_registration(host)
            if current is not None and current.custom_proxy_id == custom_proxy_id:
                forget_registration(host)
            error_console.print(
                "This computer was unlinked from Gumloop. Run `gumloop browser proxy link` to link it again."
            )
        elif refusal.reason == _LOGIN_REJECTED:
            error_console.print(
                "Gumloop no longer accepts your login, so this computer disconnected. "
                "Run `gumloop login`, then `gumloop browser proxy link`."
            )
        else:
            reason = _UNAVAILABLE_REASONS.get(refusal.reason, "You can't use personal proxies right now.")
            error_console.print(
                f"{reason} This computer disconnected. Run `gumloop browser proxy link` once that changes."
            )
    except SignedOut:
        if _signed_in(host):
            error_console.print(
                "You logged in to Gumloop as someone else, so this computer disconnected. "
                "Log back in as the person who linked it, or run `gumloop browser proxy unlink` and link it again."
            )
        else:
            error_console.print("You logged out of Gumloop, so this computer disconnected.")
    except UpgradeRequired:
        error_console.print(
            "This version of the Gumloop CLI is too old to connect this computer. "
            "Run `gumloop update`, then `gumloop browser proxy link`."
        )
    except KeyboardInterrupt:
        console.print("Stopped.")
        if _service_or_none() is not None:
            console.print("Run `gumloop browser proxy link` to keep this computer connected in the background.")
    except GumloopError as error:
        exit_with_error(error)


def _signed_in(host: str) -> bool:
    """A stored login for this backend. Logging out, or in to another backend, stops the personal proxy."""
    credentials = _stored_credentials()
    return credentials.has_any and _login_host(credentials) == host


def _stored_credentials() -> Credentials:
    try:
        return load_credentials()
    except keyring.errors.KeyringError as error:
        raise GumloopError(f"Could not read your Gumloop login from the OS keychain: {error}") from error


def _login_host(credentials: Credentials) -> str:
    """The backend the background service serves, whatever overrides the current command has."""
    return backend_host(credentials.base_url or DEFAULT_BASE_URL)


def _owner_login(host: str, registration: CustomProxyRegistration) -> Credentials | None:
    """The stored login, while it is for this backend and not someone other than who linked this computer."""
    credentials = _stored_credentials()
    if not credentials.has_any or _login_host(credentials) != host or _is_someone_else(registration, credentials):
        return None
    return credentials


def _is_someone_else(registration: CustomProxyRegistration, credentials: Credentials) -> bool:
    """Only when both users are known: another user's gateway token request answers personal_custom_proxy_not_found."""
    login_user_id = _login_user_id(credentials)
    return None not in (registration.user_id, login_user_id) and login_user_id != registration.user_id


def _login_user_id(credentials: Credentials) -> str | None:
    """Read from the access token without verifying it, which only tells logins apart."""
    if credentials.auth_method == "api_key":
        return credentials.user_id
    if not credentials.access_token:
        return None
    try:
        payload = credentials.access_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError):
        return None
    subject = claims.get("sub") if isinstance(claims, dict) else None
    return subject if isinstance(subject, str) else None


def _gateway_token(host: str, registration: CustomProxyRegistration) -> CustomProxyGatewayToken:
    """A refusal stops the personal proxy, except the ones that can pass on their own: a timeout,
    a conflict, rate limiting, ``route_not_found`` and read-only mode."""
    # The service outlives logins, so each request uses the login stored now, not the one it started with.
    credentials = _owner_login(host, registration)
    if credentials is None:
        raise SignedOut()
    try:
        response = CliContext(credentials=credentials).call_with_refresh(
            lambda client: client.custom_proxies.create_gateway_token(registration.custom_proxy_id)
        )
    except APIStatusError as error:
        code = error.code if isinstance(error.code, str) else None
        if error.status_code == 401:
            raise SignInRefused(_LOGIN_REJECTED) from error
        if 400 <= error.status_code < 500 and error.status_code not in _RETRIED_STATUSES and code not in _RETRIED_CODES:
            raise SignInRefused(code or f"http_{error.status_code}") from error
        raise GatewayTokenUnavailable(f"Gumloop didn't give a gateway token (HTTP {error.status_code})") from error
    except (GumloopError, httpx.HTTPError) as error:
        raise GatewayTokenUnavailable(f"Gumloop didn't give a gateway token ({error})") from error
    return response


def _register(
    cli: CliContext, host: str, key: Ed25519PrivateKey, name: str | None, previous: CustomProxyRegistration | None
) -> None:
    """Registering this key again gets its personal proxy, or a new one if it was unlinked in Gumloop. A previous
    registration of a key the keychain lost is unusable, so its personal proxy is replaced."""
    if previous is not None and previous.public_key != public_key_text(key):
        # Gumloop allows one personal proxy, so the lost key's goes before this key registers.
        _delete_custom_proxy(cli, previous.custom_proxy_id)
        forget_registration(host)
    machine_name = socket.gethostname()
    response = cli.call_with_refresh(
        lambda client: client.custom_proxies.register_cli(
            name=name or machine_name[:_NAME_MAX_LENGTH],
            public_key=public_key_text(key),
            machine_name=machine_name,
            cli_version=__version__,
        )
    )
    registration = CustomProxyRegistration(
        custom_proxy_id=response.custom_proxy.id,
        name=response.custom_proxy.name,
        gateway_url=response.gateway_url,
        public_key=public_key_text(key),
        user_id=_login_user_id(_stored_credentials()),
    )
    save_registration(host, registration)
    added_name = escape_markup(response.custom_proxy.name)
    console.print(f"[green]Linked[/green] this computer to Gumloop as '{added_name}'.")


def _delete_custom_proxy(cli: CliContext, custom_proxy_id: str) -> None:
    """One Gumloop no longer has counts as deleted."""
    try:
        cli.call_with_refresh(lambda client: client.custom_proxies.delete(custom_proxy_id))
    except APIStatusError as error:
        if error.code != _REMOVED:
            raise


def _service_or_none() -> CustomProxyService | None:
    try:
        return service_for_current_platform()
    except GumloopError:
        return None


def _explained(error: Exception) -> Exception:
    """Personal proxies being off for this member, in words. Any other error stays as it is."""
    if isinstance(error, APIStatusError) and error.code in _UNAVAILABLE_REASONS:
        return GumloopError(_UNAVAILABLE_REASONS[error.code])
    return error


def _tls_inspected_error(error: TlsInspected) -> GumloopError:
    return GumloopError(
        f"This network inspects TLS traffic ({error}), so sites would show your agents' browser "
        "certificate errors. Use this computer on a network without TLS inspection."
    )


class _ConnectionRecorder:
    """Keeps this process's connection status file current, and logs disconnects and
    reconnects to stderr, which the background service keeps."""

    def __init__(self, host: str) -> None:
        self._host = host
        now = datetime.now(timezone.utc)
        self._status = CustomProxyConnectionStatus(
            connected=False, since=now, running_since=now, pid=os.getpid(), cli_version=__version__
        )
        self._has_connected = False
        self._logged_failure: str | None = None
        save_connection_status(host, self._status)

    def connected(self) -> bool:
        """Returns whether this is the process's first connect."""
        first = not self._has_connected
        self._has_connected = True
        self._logged_failure = None
        self._save(connected=True, last_error=None, reconnects=self._status.reconnects + (0 if first else 1))
        if not first:
            _log("Reconnected.")
        return first

    def failed(self, reason: str) -> None:
        if self._status.connected:
            self._save(
                connected=False,
                last_error=reason,
                last_disconnect_at=datetime.now(timezone.utc),
                last_disconnect_reason=reason,
            )
            _log(f"Disconnected: {reason}.")
        else:
            self._save(connected=False, last_error=reason)
            if reason != self._logged_failure:
                _log(f"Couldn't connect: {reason}.")
        self._logged_failure = reason

    def _save(self, **changes: object) -> None:
        self._status = self._status.model_copy(update={"since": datetime.now(timezone.utc), **changes})
        save_connection_status(self._host, self._status)


def _wait_for_connection(host: str, started: datetime) -> CustomProxyConnectionStatus | None:
    """Ignores a status file left by a process started before ``started``."""
    deadline = time.monotonic() + _CONNECT_WAIT_SECONDS
    while True:
        status = load_connection_status(host)
        # A process running an older CLI writes no running_since.
        if status is not None and (status.running_since or status.since) < started:
            status = None
        if (status is not None and status.connected) or time.monotonic() >= deadline:
            return status
        time.sleep(_POLL_SECONDS)


def _print_first_connection(status: CustomProxyConnectionStatus | None) -> None:
    if status is not None and status.connected:
        console.print("[green]Connected.[/green] Agents can now send browser traffic through this computer.")
    elif status is not None and status.last_error:
        console.print(
            f"Still connecting. Last attempt failed: {escape_markup(status.last_error)}. "
            "Check again with `gumloop browser proxy status`."
        )
    else:
        console.print("Still connecting. Check again with `gumloop browser proxy status`.")


def _wait_until_stopped(host: str) -> None:
    """A stopped background service can take a moment to let go of the lock."""
    deadline = time.monotonic() + _STOP_WAIT_SECONDS
    while is_running(host) and time.monotonic() < deadline:
        time.sleep(_POLL_SECONDS)


def _print_details(
    host: str,
    registration: CustomProxyRegistration,
    connection: CustomProxyConnectionStatus | None,
    service: CustomProxyService | None,
    service_details: CustomProxyServiceDetails | None,
) -> None:
    rows = [
        ("Backend", host),
        ("Personal proxy ID", registration.custom_proxy_id),
        ("User ID", registration.user_id or "unknown"),
    ]
    if connection is not None:
        process = [
            f"PID {connection.pid}" if connection.pid else None,
            f"Gumloop CLI {connection.cli_version}" if connection.cli_version else None,
            f"running since {_clock_time(connection.running_since)}" if connection.running_since else None,
        ]
        rows.append(("Process", ", ".join(part for part in process if part) or "unknown"))
        reconnects = str(connection.reconnects)
        if connection.last_disconnect_at:
            reconnects += f", last disconnected at {_clock_time(connection.last_disconnect_at)}"
            if connection.last_disconnect_reason:
                reconnects += f": {connection.last_disconnect_reason}"
        rows.append(("Reconnects", reconnects))
    if service is None:
        rows.append(("Background service", "not available on this computer"))
    elif service_details is None:
        rows.append(("Background service", "not installed"))
    else:
        rows.append(("Background service", f"{service_details.kind} at {service_details.path}"))
        rows.append(("Service runs", str(service_details.executable_path or "unknown")))
        rows.append(("Log", service_details.log))
    for label, value in rows:
        console.print(f"  [dim]{label}:[/dim] {escape_markup(value)}", highlight=False, soft_wrap=True)
    if connection is not None and connection.cli_version and connection.cli_version != __version__:
        restart = (
            "Run `gumloop browser proxy link` to restart it."
            if service_details is not None
            else "Stop it with Ctrl-C and run `gumloop browser proxy link --foreground` to restart it."
        )
        console.print(
            f"[yellow]Note:[/yellow] the running personal proxy is Gumloop CLI "
            f"{escape_markup(connection.cli_version)}, not {__version__}. {restart}"
        )


def _log(message: str) -> None:
    error_console.print(f"[dim]{_timestamp()}[/dim]  {escape_markup(message)}", highlight=False, soft_wrap=True)


def _timestamp() -> str:
    return datetime.now().astimezone().strftime("%b %-d, %-I:%M:%S %p")


def _iso(moment: datetime | None) -> str | None:
    return moment.isoformat() if moment else None


def _duration(since: datetime) -> str:
    minutes = int((datetime.now(timezone.utc) - since).total_seconds() // 60)
    if minutes < 1:
        return "less than a minute"
    days, minutes = divmod(minutes, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    parts = [
        f"{days} day{'s' if days != 1 else ''}" if days else None,
        f"{hours} h" if hours else None,
        f"{minutes} min" if minutes and not days else None,
    ]
    return " ".join(part for part in parts if part)


def _clock_time(moment: datetime) -> str:
    local = moment.astimezone()
    if local.date() == datetime.now().astimezone().date():
        return local.strftime("%-I:%M %p")
    return local.strftime("%b %-d, %-I:%M %p")


def _print_destination(target: Target) -> None:
    console.print(f"[dim]{_timestamp()}  {escape_markup(target.host)}[/dim]", highlight=False)
