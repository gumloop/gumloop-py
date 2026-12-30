from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest
import respx
from typer.testing import CliRunner
from typer.testing import Result

from gumloop.cli.credentials import Credentials
from gumloop.cli.credentials import save_credentials
from gumloop.cli.main import app
from tests.cli.agent_folder_fake import FILES_BASE
from tests.cli.agent_folder_fake import OTHER_AGENT
from tests.cli.agent_folder_fake import OWNED
from tests.cli.agent_folder_fake import SECRET
from tests.cli.agent_folder_fake import FakeGumloop
from tests.sdk.helpers import API_BASE

REMINDER_TEST = {
    "name": "Uses the built-in reminder",
    "input": "Remind me tomorrow",
    "expect": "It sets the built-in reminder.",
    "credits_under": 300,
    "runs": 2,
}

Run = Callable[..., Result]


@pytest.fixture
def server(respx_mock: respx.MockRouter) -> FakeGumloop:
    save_credentials(Credentials(api_key="key"))
    fake = FakeGumloop()
    respx_mock.route(url__startswith=API_BASE).mock(side_effect=fake.handle)
    respx_mock.route(url__startswith=FILES_BASE).mock(side_effect=fake.handle)
    return fake


@pytest.fixture
def run(cli_runner: CliRunner) -> Run:
    return lambda *args: cli_runner.invoke(app, ["agents", *map(str, args)])


@pytest.fixture
def folder(tmp_path: Path, server: FakeGumloop, run: Run) -> Path:
    root = tmp_path / "ekko"
    result = run("pull", "agent_1", root)
    assert result.exit_code == 0, result.output
    (root / "tests.json").write_text(json.dumps({"judge_model": "judge", "pass_score": 0.5, "tests": [REMINDER_TEST]}))
    return root


def _text(result: Result) -> str:
    return " ".join(result.output.split())


def test_an_agent_can_be_changed_tested_pushed_and_taken_back_from_a_folder(
    folder: Path, server: FakeGumloop, run: Run
) -> None:
    prompt, skill = folder / "prompt.md", folder / "skills/triage/SKILL.md"
    before = (server.agent["system_prompt"], server.live_skill(OWNED).content)

    prompt.write_text("Make a trigger.\n")
    assert run("test", folder, "--yes").exit_code == 1

    prompt.write_text("Always use the built-in reminder.\n")
    skill.write_text(skill.read_text().replace("Sort mail", "Sort all mail"))
    tested = run("test", folder, "--yes")
    assert tested.exit_code == 0, tested.output
    assert (server.agent["system_prompt"], server.live_skill(OWNED).content) == before
    drafts = server.count("POST", "/agents/agent_1/versions$")

    pushed = run("push", folder, "--yes")

    assert pushed.exit_code == 0, pushed.output
    assert OTHER_AGENT in pushed.output
    assert server.count("POST", "/agents/agent_1/versions$") == drafts
    assert server.agent["system_prompt"] == "Always use the built-in reminder."
    assert b"Sort all mail." in server.live_skill(OWNED).content["SKILL.md"]

    asked = run("restore", "version_1", folder)
    assert asked.exit_code == 1
    assert "skills/triage, and other agents that use it change too" in _text(asked)
    assert (server.agent["system_prompt"], server.live_skill(OWNED).content) != before

    restored = run("restore", "version_1", folder, "--yes")

    assert restored.exit_code == 0, restored.output
    assert (server.agent["system_prompt"], server.live_skill(OWNED).content) == before
    assert (prompt.read_text(), skill.read_bytes()) == (f"{before[0]}\n", before[1]["SKILL.md"])


def test_a_push_never_replaces_what_someone_else_saved(
    folder: Path, server: FakeGumloop, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "prompt.md").write_text("Mine\n")
    save_draft = server._save_draft

    def save_then_someone_else_saves(body: dict) -> tuple:
        answer = save_draft(body)
        server.edit_live(system_prompt="Theirs")
        return answer

    monkeypatch.setattr(server, "_save_draft", save_then_someone_else_saves)

    assert run("push", folder, "--yes").exit_code == 1
    assert run("push", folder, "--yes").exit_code == 1
    assert run("pull", "agent_1", folder).exit_code == 1

    assert server.agent["system_prompt"] == "Theirs"
    assert (folder / "prompt.md").read_text() == "Mine\n"
    assert any(version.content["system_prompt"] == "Mine" for version in server.versions)


def test_no_secret_reaches_the_folder_or_the_output(folder: Path, server: FakeGumloop, run: Run) -> None:
    path = folder / "agent.json"
    fields = json.loads(path.read_text())
    path.write_text(json.dumps({**fields, "tools": [*fields["tools"], {"type": "web_search"}]}))

    results = [run("diff", folder, "--json"), run("push", folder, "--yes"), run("pull", "agent_1", folder, "--force")]

    assert [result.exit_code for result in results] == [0, 1, 0]
    assert not any(SECRET in result.output for result in results)
    assert not any(SECRET.encode() in file.read_bytes() for file in folder.rglob("*") if file.is_file())
    assert server.agent["tools"][0]["secret_id"] == SECRET


def test_a_lost_reply_never_starts_a_second_session(folder: Path, server: FakeGumloop, run: Run) -> None:
    server.lose_session_reply = True
    assert run("test", folder, "--yes").exit_code == 1

    second = run("test", folder, "--yes")
    third = run("test", folder)

    assert second.exit_code == third.exit_code == 0, second.output + third.output
    assert len(server.sessions) == server.count("POST", "/sessions$") == REMINDER_TEST["runs"]


@pytest.mark.parametrize("name", ["../../escaped.md", "/tmp/escaped.md", "a/../../b.md", ".gumloop/state.json"])
def test_a_skill_file_cannot_be_written_outside_its_folder(
    tmp_path: Path, server: FakeGumloop, run: Run, name: str
) -> None:
    server.edit_skill(OWNED, {**server.live_skill(OWNED).content, name: b"escaped"})

    result = run("pull", "agent_1", tmp_path / "work" / "ekko")

    assert result.exit_code == 1
    assert not [path for path in tmp_path.rglob("*") if path.is_file() and path.read_bytes() == b"escaped"]
