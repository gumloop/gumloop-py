from __future__ import annotations

import plistlib
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest
from typer.testing import CliRunner

from gumloop import GumloopError
from gumloop.cli import custom_proxy_service
from gumloop.cli.commands import update as update_module
from gumloop.cli.custom_proxy_key import CustomProxyRegistration
from gumloop.cli.custom_proxy_key import load_registration
from gumloop.cli.custom_proxy_key import save_registration
from gumloop.cli.custom_proxy_lock import custom_proxy_lock
from gumloop.cli.custom_proxy_service import CustomProxyServiceDetails
from gumloop.cli.custom_proxy_service import LaunchAgentService
from gumloop.cli.custom_proxy_service import SystemdUserService
from gumloop.cli.main import app

EXECUTABLE = Path("/opt/gumloop bin/gumloop")
CLEARED_ENVIRONMENT = [
    "GUMLOOP_ACCESS_TOKEN",
    "GUMLOOP_API_KEY",
    "GUMLOOP_BASE_URL",
    "GUMLOOP_TEAM_ID",
    "GUMLOOP_USER_ID",
]


class RecordingRunner:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, args: Sequence[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        return subprocess.CompletedProcess(list(args), 0, stdout="", stderr="")


def test_launch_agent_runs_the_custom_proxy_at_login_and_after_failures(tmp_path):
    runner = RecordingRunner()
    service = LaunchAgentService(home=tmp_path, run_command=runner, get_uid=lambda: 501)

    service.install(EXECUTABLE)

    assert plistlib.loads(service.plist_path.read_bytes()) == {
        "EnvironmentVariables": {
            **dict.fromkeys(CLEARED_ENVIRONMENT, ""),
            "HOME": str(tmp_path),
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        },
        "KeepAlive": {"SuccessfulExit": False},
        "Label": "com.gumloop.custom-proxy",
        "ProgramArguments": [str(EXECUTABLE), "browser", "proxy", "connect"],
        "RunAtLoad": True,
        "StandardErrorPath": str(tmp_path / ".gumloop" / "custom-proxy" / "service.log"),
        "ThrottleInterval": 30,
    }
    assert runner.calls == [
        ["launchctl", "bootout", "gui/501/com.gumloop.custom-proxy"],
        ["launchctl", "bootstrap", "gui/501", str(service.plist_path)],
    ]


def test_systemd_unit_runs_the_custom_proxy_as_written_at_login_and_after_failures(tmp_path):
    runner = RecordingRunner()
    service = SystemdUserService(config_home=tmp_path, run_command=runner)

    service.install(Path('/home/a$b/100%/"q"\\gumloop'))

    assert service.unit_path.read_text() == (
        "[Unit]\n"
        "Description=Gumloop personal proxy\n"
        "After=network-online.target\n"
        "\n"
        "[Service]\n"
        'ExecStart="/home/a$$b/100%%/\\"q\\"\\\\gumloop" "browser" "proxy" "connect"\n'
        f"UnsetEnvironment={' '.join(CLEARED_ENVIRONMENT)}\n"
        "Restart=on-failure\n"
        "RestartSec=30\n"
        "\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )
    assert runner.calls == [
        ["systemctl", "--user", "daemon-reload"],
        ["systemctl", "--user", "enable", "gumloop-custom-proxy.service"],
        ["systemctl", "--user", "restart", "gumloop-custom-proxy.service"],
    ]


class _FakeService:
    def __init__(self, *, installed: bool, executable_path: Path | None, fail_install: bool = False) -> None:
        self._installed = installed
        self._executable_path = executable_path
        self._fail_install = fail_install
        self.installed_with: list[Path] = []

    def install(self, executable_path: Path) -> None:
        if self._fail_install:
            raise GumloopError("launchctl failed")
        self.installed_with.append(executable_path)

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


def _setup_managed_update(temporary_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    install_dir = temporary_home / ".gumloop"
    (install_dir / "bin").mkdir(parents=True, exist_ok=True)
    (install_dir / "venv" / "bin").mkdir(parents=True, exist_ok=True)
    (install_dir / "bin" / "uv").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (install_dir / "venv" / "bin" / "python").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    monkeypatch.setenv("GUMLOOP_INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(update_module, "fetch_latest_version", lambda: "99.0.0")
    monkeypatch.setattr(update_module, "is_managed_install", lambda: True)
    monkeypatch.setattr(
        update_module.subprocess,
        "run",
        lambda args, **_kwargs: subprocess.CompletedProcess(list(args), 0, stdout="", stderr=""),
    )


def test_managed_update_restarts_running_proxy_and_preserves_registration(
    cli_runner: CliRunner,
    temporary_home: Path,
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_managed_update(temporary_home, monkeypatch)
    registration = CustomProxyRegistration(
        custom_proxy_id="proxy_123",
        name="Work laptop",
        gateway_url="wss://gateway.example.com",
        public_key="pk_test",
        user_id="user_1",
    )
    save_registration("api.gumloop.com", registration)
    executable = fake_executable_path / "gumloop"
    service = _FakeService(installed=True, executable_path=executable)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: "99.0.0")

    with custom_proxy_lock("api.gumloop.com"):
        result = cli_runner.invoke(app, ["update"])

    assert result.exit_code == 0
    assert service.installed_with == [executable]
    assert load_registration("api.gumloop.com") == registration


def test_managed_update_skips_restart_when_service_uses_separate_older_install(
    cli_runner: CliRunner,
    temporary_home: Path,
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_managed_update(temporary_home, monkeypatch)
    executable = fake_executable_path / "gumloop"
    service = _FakeService(installed=True, executable_path=executable)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: "0.5.19")

    with custom_proxy_lock("api.gumloop.com"):
        result = cli_runner.invoke(app, ["update"])

    assert result.exit_code == 0
    assert service.installed_with == []
    unwrapped = result.output.replace("\n", "")
    assert str(executable) in unwrapped
    assert "not restarted" in unwrapped


def test_managed_update_does_not_start_stopped_proxy_service(
    cli_runner: CliRunner,
    temporary_home: Path,
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_managed_update(temporary_home, monkeypatch)
    executable = fake_executable_path / "gumloop"
    service = _FakeService(installed=True, executable_path=executable)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: "99.0.0")

    result = cli_runner.invoke(app, ["update"])

    assert result.exit_code == 0
    assert service.installed_with == []


def test_managed_update_warns_when_proxy_restart_fails(
    cli_runner: CliRunner,
    temporary_home: Path,
    fake_executable_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_managed_update(temporary_home, monkeypatch)
    executable = fake_executable_path / "gumloop"
    service = _FakeService(installed=True, executable_path=executable, fail_install=True)
    monkeypatch.setattr(custom_proxy_service, "service_for_current_platform", lambda home=None: service)
    monkeypatch.setattr(custom_proxy_service, "executable_version", lambda _path: "99.0.0")

    with custom_proxy_lock("api.gumloop.com"):
        result = cli_runner.invoke(app, ["update"])

    assert result.exit_code == 0
    assert "could not restart the background browser proxy service" in result.output
