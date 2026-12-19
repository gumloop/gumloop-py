from __future__ import annotations

from datetime import datetime
from datetime import timezone
from pathlib import Path

import httpx
import keyring
import keyring.backends.fail
import keyring.errors
import pytest
import respx
from typer.testing import CliRunner

from gumloop import GumloopError
from gumloop import __version__
from gumloop.cli import credentials as credentials_module
from gumloop.cli import custom_proxy_service
from gumloop.cli.credentials import KEYRING_SERVICE
from gumloop.cli.credentials import Credentials
from gumloop.cli.credentials import clear_credentials
from gumloop.cli.credentials import load_credentials
from gumloop.cli.credentials import save_credentials
from gumloop.cli.custom_proxy_key import CustomProxyConnectionStatus
from gumloop.cli.custom_proxy_key import CustomProxyRegistration
from gumloop.cli.custom_proxy_key import backend_host
from gumloop.cli.custom_proxy_key import load_registration
from gumloop.cli.custom_proxy_key import save_connection_status
from gumloop.cli.custom_proxy_key import save_registration
from gumloop.cli.custom_proxy_lock import custom_proxy_lock
from gumloop.cli.custom_proxy_service import CustomProxyServiceDetails
from gumloop.cli.main import app
from tests.sdk.helpers import API_BASE


def test_bearer_token_prefers_access_token_over_api_key() -> None:
    assert Credentials(access_token="tok", api_key="key").bearer_token == "tok"
    assert Credentials(api_key="key").bearer_token == "key"
    assert Credentials().bearer_token is None
    assert not Credentials().has_any
    assert Credentials(api_key="key").has_any


def test_auth_method_is_derived_from_cred_presence() -> None:
    assert Credentials(access_token="tok").auth_method == "oauth"
    assert Credentials(api_key="key").auth_method == "api_key"
    assert Credentials(access_token="tok", api_key="key").auth_method == "oauth"
    assert Credentials().auth_method is None


def test_keyring_round_trip_persists_every_field() -> None:
    save_credentials(
        Credentials(
            access_token="tok",
            refresh_token="ref",
            api_key="key",
            user_id="user_abc",
            base_url="https://example.com/api/v1",
        )
    )

    loaded = load_credentials()
    assert loaded.access_token == "tok"
    assert loaded.refresh_token == "ref"
    assert loaded.api_key == "key"
    assert loaded.user_id == "user_abc"
    assert loaded.base_url == "https://example.com/api/v1"


def test_keyring_save_clears_fields_set_to_none() -> None:
    save_credentials(Credentials(access_token="tok", refresh_token="ref"))
    save_credentials(Credentials(access_token="tok2", refresh_token=None))

    loaded = load_credentials()
    assert loaded.access_token == "tok2"
    assert loaded.refresh_token is None


def test_profiles_are_isolated_in_keyring() -> None:
    save_credentials(Credentials(access_token="alice"), profile="alice")
    save_credentials(Credentials(access_token="bob"), profile="bob")

    assert load_credentials(profile="alice").access_token == "alice"
    assert load_credentials(profile="bob").access_token == "bob"
    assert load_credentials(profile="default").access_token is None


def test_clear_credentials_wipes_every_field() -> None:
    save_credentials(
        Credentials(
            access_token="tok",
            refresh_token="ref",
            api_key="key",
            user_id="u",
            base_url="https://x/api/v1",
        )
    )
    clear_credentials()

    loaded = load_credentials()
    assert loaded.access_token is None
    assert loaded.refresh_token is None
    assert loaded.api_key is None
    assert loaded.user_id is None
    assert loaded.base_url is None


def test_save_raises_when_no_keychain_backend_available() -> None:
    """No file fallback: refusing to persist secrets is the whole point."""
    previous = keyring.get_keyring()
    keyring.set_keyring(keyring.backends.fail.Keyring())
    try:
        with pytest.raises(GumloopError, match="No OS keychain"):
            save_credentials(Credentials(access_token="tok"))
    finally:
        keyring.set_keyring(previous)


def test_load_returns_empty_credentials_when_no_keychain() -> None:
    """`gumloop --help` and env-only paths must still work on bare boxes."""
    previous = keyring.get_keyring()
    keyring.set_keyring(keyring.backends.fail.Keyring())
    try:
        loaded = load_credentials()
        assert not loaded.has_any
    finally:
        keyring.set_keyring(previous)


def test_credentials_use_one_keychain_entry_and_one_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    save_credentials(
        Credentials(
            access_token="tok",
            refresh_token="ref",
            base_url="https://example.com/api/v1",
        )
    )

    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is not None
    for legacy_field in ("access_token", "refresh_token", "api_key", "user_id", "base_url"):
        assert keyring.get_password(KEYRING_SERVICE, f"default:{legacy_field}") is None

    reads: list[tuple[str, str]] = []
    original_get = keyring.get_password

    def counting_get(service: str, username: str) -> str | None:
        reads.append((service, username))
        return original_get(service, username)

    monkeypatch.setattr(keyring, "get_password", counting_get)
    loaded = load_credentials()

    assert reads == [(KEYRING_SERVICE, "default:credentials")]
    assert loaded == Credentials(
        access_token="tok",
        refresh_token="ref",
        base_url="https://example.com/api/v1",
    )


def test_saving_empty_credentials_deletes_stored_entry() -> None:
    save_credentials(Credentials(access_token="tok"))
    save_credentials(Credentials())

    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None
    assert load_credentials() == Credentials()


def test_load_migrates_legacy_per_field_entries_into_single_item(monkeypatch: pytest.MonkeyPatch) -> None:
    keyring.set_password(KEYRING_SERVICE, "default:access_token", "legacy_tok")
    keyring.set_password(KEYRING_SERVICE, "default:refresh_token", "legacy_ref")
    keyring.set_password(KEYRING_SERVICE, "default:base_url", "https://example.com/api/v1")

    loaded = load_credentials()
    assert loaded == Credentials(
        access_token="legacy_tok",
        refresh_token="legacy_ref",
        base_url="https://example.com/api/v1",
    )
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is not None
    for legacy_field in ("access_token", "refresh_token", "api_key", "user_id", "base_url"):
        assert keyring.get_password(KEYRING_SERVICE, f"default:{legacy_field}") is None

    reads: list[tuple[str, str]] = []
    original_get = keyring.get_password

    def counting_get(service: str, username: str) -> str | None:
        reads.append((service, username))
        return original_get(service, username)

    monkeypatch.setattr(keyring, "get_password", counting_get)
    assert load_credentials() == loaded
    assert reads == [(KEYRING_SERVICE, "default:credentials")]


def test_legacy_migration_keeps_old_entries_when_write_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    keyring.set_password(KEYRING_SERVICE, "default:access_token", "legacy_tok")

    def failing_set(_account: str, _value: str) -> None:
        raise keyring.errors.KeyringLocked("locked")

    monkeypatch.setattr(credentials_module, "_set_entry", failing_set)

    loaded = load_credentials()
    assert loaded.access_token == "legacy_tok"
    assert keyring.get_password(KEYRING_SERVICE, "default:access_token") == "legacy_tok"
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None


def test_save_and_clear_remove_legacy_per_field_entries() -> None:
    keyring.set_password(KEYRING_SERVICE, "default:access_token", "old_tok")
    keyring.set_password(KEYRING_SERVICE, "default:refresh_token", "old_ref")

    save_credentials(Credentials(api_key="new_key", user_id="user_1"))
    assert keyring.get_password(KEYRING_SERVICE, "default:access_token") is None
    assert keyring.get_password(KEYRING_SERVICE, "default:refresh_token") is None
    assert load_credentials() == Credentials(api_key="new_key", user_id="user_1")

    keyring.set_password(KEYRING_SERVICE, "default:api_key", "stale_key")
    clear_credentials()
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None
    assert keyring.get_password(KEYRING_SERVICE, "default:api_key") is None


@pytest.mark.parametrize("corrupt_payload", ["not json", "[]", '"string"'])
def test_load_returns_empty_credentials_on_corrupt_bundle(corrupt_payload: str) -> None:
    keyring.set_password(KEYRING_SERVICE, "default:credentials", corrupt_payload)

    assert load_credentials() == Credentials()


def test_macos_save_updates_existing_item_in_place_before_falling_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(credentials_module, "_is_macos_keyring", lambda _backend: True)

    updated: list[tuple[str, str, str]] = []
    created: list[tuple[str, str, str]] = []

    def fake_update(service: str, account: str, value: str) -> bool:
        updated.append((service, account, value))
        return len(updated) > 1

    original_set = keyring.set_password

    def spy_set(service: str, account: str, value: str) -> None:
        created.append((service, account, value))
        original_set(service, account, value)

    monkeypatch.setattr(credentials_module, "_update_macos_keychain_item", fake_update)
    monkeypatch.setattr(keyring, "set_password", spy_set)

    save_credentials(Credentials(access_token="first"))
    assert len(updated) == 1
    assert len(created) == 1

    save_credentials(Credentials(access_token="second"))
    assert len(updated) == 2
    assert len(created) == 1


class _FakeProxyService:
    def __init__(self, *, installed: bool, executable_path: Path | None, fail_install: bool = False) -> None:
        self._installed = installed
        self._executable_path = executable_path
        self._fail_install = fail_install
        self.installed_with: list[Path] = []
        self.state_during_install: list[tuple[str | None, str | None]] = []

    def install(self, executable_path: Path) -> None:
        self.installed_with.append(executable_path)
        self.state_during_install.append(
            (
                keyring.get_password(KEYRING_SERVICE, "default:credentials"),
                keyring.get_password(KEYRING_SERVICE, "default:access_token"),
            )
        )
        if self._fail_install:
            raise GumloopError("service restart failed")

    def remove(self) -> None:
        self._installed = False

    def is_installed(self) -> bool:
        return self._installed

    def describe(self) -> CustomProxyServiceDetails:
        return CustomProxyServiceDetails(
            kind="fake",
            path=Path("/tmp/fake-proxy-service"),
            executable_path=self._executable_path,
            log="/tmp/fake-proxy-service.log",
        )


def _seed_linked_proxy(host: str, *, running_version: str = "0.5.19") -> CustomProxyRegistration:
    registration = CustomProxyRegistration(
        custom_proxy_id="proxy_123",
        name="Work laptop",
        gateway_url="wss://gateway.example.com",
        public_key="pk_test",
        user_id="user_1",
    )
    save_registration(host, registration)
    save_connection_status(
        host,
        CustomProxyConnectionStatus(
            connected=True,
            since=datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
            pid=999999,
            cli_version=running_version,
        ),
    )
    return registration


@respx.mock
def test_upgrade_migration_hands_off_running_proxy_before_removing_legacy_entries(
    cli_runner: CliRunner,
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = backend_host(API_BASE)
    registration = _seed_linked_proxy(host)
    executable = fake_executable_path / "gumloop"
    service = _FakeProxyService(installed=True, executable_path=executable)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: __version__)

    keyring.set_password(KEYRING_SERVICE, "default:access_token", "legacy_tok")
    keyring.set_password(KEYRING_SERVICE, "default:refresh_token", "legacy_ref")
    keyring.set_password(KEYRING_SERVICE, "default:base_url", API_BASE)
    respx.get(f"{API_BASE}/models").mock(return_value=httpx.Response(200, json={"models": []}))

    with custom_proxy_lock(host):
        result = cli_runner.invoke(app, ["models", "list", "--json"])

    assert result.exit_code == 0
    assert service.installed_with == [executable]
    # Bundle existed before restart, and legacy entries stayed until after handoff.
    assert service.state_during_install[0][0] is not None
    assert service.state_during_install[0][1] == "legacy_tok"
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is not None
    assert keyring.get_password(KEYRING_SERVICE, "default:access_token") is None
    assert keyring.get_password(KEYRING_SERVICE, "default:refresh_token") is None
    assert load_registration(host) == registration


def test_upgrade_migration_keeps_legacy_entries_when_foreground_proxy_is_running(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = backend_host(API_BASE)
    _seed_linked_proxy(host)
    service = _FakeProxyService(installed=False, executable_path=None)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)

    keyring.set_password(KEYRING_SERVICE, "default:access_token", "legacy_tok")
    keyring.set_password(KEYRING_SERVICE, "default:base_url", API_BASE)

    with custom_proxy_lock(host):
        loaded = load_credentials()

    assert loaded == Credentials(access_token="legacy_tok", base_url=API_BASE)
    assert service.installed_with == []
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None
    assert keyring.get_password(KEYRING_SERVICE, "default:access_token") == "legacy_tok"


def test_upgrade_migration_keeps_legacy_entries_when_service_binary_is_older(
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = backend_host(API_BASE)
    _seed_linked_proxy(host)
    executable = fake_executable_path / "gumloop"
    service = _FakeProxyService(installed=True, executable_path=executable)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: "0.5.19")

    keyring.set_password(KEYRING_SERVICE, "default:access_token", "legacy_tok")
    keyring.set_password(KEYRING_SERVICE, "default:base_url", API_BASE)

    with custom_proxy_lock(host):
        loaded = load_credentials()

    assert loaded == Credentials(access_token="legacy_tok", base_url=API_BASE)
    assert service.installed_with == []
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None
    assert keyring.get_password(KEYRING_SERVICE, "default:access_token") == "legacy_tok"


def test_upgrade_migration_rolls_back_bundle_when_service_restart_fails(
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = backend_host(API_BASE)
    _seed_linked_proxy(host)
    executable = fake_executable_path / "gumloop"
    service = _FakeProxyService(installed=True, executable_path=executable, fail_install=True)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: __version__)

    keyring.set_password(KEYRING_SERVICE, "default:access_token", "legacy_tok")
    keyring.set_password(KEYRING_SERVICE, "default:base_url", API_BASE)

    with custom_proxy_lock(host):
        loaded = load_credentials()

    assert loaded == Credentials(access_token="legacy_tok", base_url=API_BASE)
    assert service.installed_with == [executable]
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None
    assert keyring.get_password(KEYRING_SERVICE, "default:access_token") == "legacy_tok"


@respx.mock
def test_deferred_migration_survives_oauth_rotation_by_older_foreground_proxy(
    cli_runner: CliRunner,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = backend_host(API_BASE)
    _seed_linked_proxy(host)
    service = _FakeProxyService(installed=False, executable_path=None)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)

    keyring.set_password(KEYRING_SERVICE, "default:access_token", "expired_a1")
    keyring.set_password(KEYRING_SERVICE, "default:refresh_token", "R1")
    keyring.set_password(KEYRING_SERVICE, "default:base_url", API_BASE)

    seen_refresh_tokens: list[str] = []

    def token_response(request: httpx.Request) -> httpx.Response:
        from urllib.parse import parse_qs

        refresh_token = parse_qs(request.content.decode())["refresh_token"][0]
        seen_refresh_tokens.append(refresh_token)
        if refresh_token != "R2":
            return httpx.Response(400, json={"error": "invalid_grant"})
        return httpx.Response(200, json={"access_token": "fresh_a3", "refresh_token": "R3"})

    respx.post("https://api.gumloop.com/oauth/token").mock(side_effect=token_response)
    respx.get(f"{API_BASE}/models").mock(
        side_effect=[
            httpx.Response(401, json={"error": {"message": "expired"}}),
            httpx.Response(200, json={"models": []}),
        ]
    )

    with custom_proxy_lock(host):
        # First read defers migration while the older foreground proxy is running.
        assert load_credentials().refresh_token == "R1"
        assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None

        # Older foreground proxy rotates OAuth tokens in the legacy per-field entries.
        keyring.set_password(KEYRING_SERVICE, "default:access_token", "expired_a2")
        keyring.set_password(KEYRING_SERVICE, "default:refresh_token", "R2")

        result = cli_runner.invoke(app, ["models", "list", "--json"])
        assert result.exit_code == 0
        assert seen_refresh_tokens == ["R2"]
        assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is None
        assert keyring.get_password(KEYRING_SERVICE, "default:access_token") == "fresh_a3"
        assert keyring.get_password(KEYRING_SERVICE, "default:refresh_token") == "R3"

    # Once the older foreground proxy exits, the next read completes migration cleanly.
    migrated = load_credentials()
    assert migrated == Credentials(access_token="fresh_a3", refresh_token="R3", base_url=API_BASE)
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is not None
    assert keyring.get_password(KEYRING_SERVICE, "default:refresh_token") is None


def test_upgrade_migration_does_not_start_stopped_proxy_service(
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = backend_host(API_BASE)
    _seed_linked_proxy(host)
    executable = fake_executable_path / "gumloop"
    service = _FakeProxyService(installed=True, executable_path=executable)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: __version__)

    keyring.set_password(KEYRING_SERVICE, "default:access_token", "legacy_tok")
    keyring.set_password(KEYRING_SERVICE, "default:base_url", API_BASE)

    loaded = load_credentials()

    assert loaded == Credentials(access_token="legacy_tok", base_url=API_BASE)
    assert service.installed_with == []
    assert keyring.get_password(KEYRING_SERVICE, "default:credentials") is not None
    assert keyring.get_password(KEYRING_SERVICE, "default:access_token") is None
