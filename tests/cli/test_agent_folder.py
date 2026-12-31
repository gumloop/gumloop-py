from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import httpx
import pytest
import respx
from typer.testing import CliRunner
from typer.testing import Result

from gumloop.cli.credentials import Credentials
from gumloop.cli.credentials import save_credentials
from gumloop.cli.main import app
from tests.cli.agent_folder_fake import FILES_BASE
from tests.cli.agent_folder_fake import OWNED
from tests.cli.agent_folder_fake import SECRET
from tests.cli.agent_folder_fake import FakeGumloop
from tests.cli.agent_folder_fake import Version
from tests.cli.agent_folder_fake import make_skill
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


def test_an_agent_can_be_changed_pushed_and_tested_from_a_folder(folder: Path, server: FakeGumloop, run: Run) -> None:
    prompt, skill = folder / "prompt.md", folder / "skills/triage/SKILL.md"
    before = server.live_skill(OWNED).content
    prompt.write_text("Always use the built-in reminder.\n")
    skill.write_text(skill.read_text().replace("Sort mail", "Sort all mail"))

    assert run("test", folder, "--yes").exit_code == 1
    assert not server.sessions

    pushed = run("push", folder, "--yes")
    assert pushed.exit_code == 0, pushed.output
    after = (server.agent["system_prompt"], server.live_skill(OWNED).content)
    assert after == ("Always use the built-in reminder.", {**before, "SKILL.md": skill.read_bytes()})

    tested = run("test", folder, "--yes")
    assert tested.exit_code == 0, tested.output
    assert {session["messages"][-1]["content"] for session in server.sessions.values()} == {after[0]}


@pytest.mark.parametrize(
    ("path", "route", "edit", "read"),
    [
        (
            "prompt.md",
            "_save_agent",
            lambda server: server.edit_live(system_prompt="Theirs"),
            lambda server: server.agent["system_prompt"],
        ),
        (
            "skills/triage/SKILL.md",
            "_save_skill",
            lambda server: server.edit_skill(OWNED, make_skill("triage", "Theirs")),
            lambda server: server.live_skill(OWNED).content["SKILL.md"].decode(),
        ),
    ],
)
def test_a_push_never_replaces_what_someone_else_saved(
    folder: Path,
    server: FakeGumloop,
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    route: str,
    edit: Callable[[FakeGumloop], None],
    read: Callable[[FakeGumloop], str],
) -> None:
    mine, save = f"{(folder / path).read_text()}Mine\n", getattr(server, route)
    (folder / path).write_text(mine)

    def save_after_someone_else_saved(*args: Any) -> tuple:
        edit(server)
        return save(*args)

    monkeypatch.setattr(server, route, save_after_someone_else_saved)

    assert run("push", folder, "--yes").exit_code == 1
    assert run("push", folder, "--yes").exit_code == 1
    assert run("pull", "agent_1", folder).exit_code == 1

    assert "Theirs" in read(server)
    assert "Mine" not in read(server)
    assert (folder / path).read_text() == mine


def test_a_skill_is_not_pushed_over_an_agent_someone_else_saved(folder: Path, server: FakeGumloop, run: Run) -> None:
    before = server.live_skill(OWNED).content
    skill = folder / "skills/triage/SKILL.md"
    skill.write_text(f"{skill.read_text()}Mine\n")
    server.edit_live(system_prompt="Theirs")

    assert run("push", folder, "--yes").exit_code == 1
    assert server.live_skill(OWNED).content == before


def test_a_push_sends_the_skill_version_the_server_reports(folder: Path, server: FakeGumloop, run: Run) -> None:
    live = server.live_skill(OWNED)
    server.skill_versions[OWNED].append(Version(f"{OWNED}_v{live.number + 1}", live.number + 1, live.content))
    skill = folder / "skills/triage/SKILL.md"
    skill.write_text(f"{skill.read_text()}Mine\n")

    pushed = run("push", folder, "--yes")

    assert pushed.exit_code == 0, pushed.output
    assert server.live_skill(OWNED).content["SKILL.md"] == skill.read_bytes()


@pytest.mark.parametrize(
    ("failure", "reported"),
    [
        ((500, {"error": {"code": "internal_error", "message": "Try later."}}), "NOT live: prompt.md: Try later."),
        (httpx.ReadTimeout("no reply"), "May or may not be live: prompt.md: no reply arrived"),
    ],
    ids=["refused", "no-reply"],
)
def test_a_push_that_stops_halfway_says_what_is_live_and_the_next_one_finishes_it(
    folder: Path,
    server: FakeGumloop,
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    failure: tuple[int, Any] | Exception,
    reported: str,
) -> None:
    prompt, skill = folder / "prompt.md", folder / "skills/triage/SKILL.md"
    prompt.write_text("Mine\n")
    skill.write_text(f"{skill.read_text()}Mine\n")

    with monkeypatch.context() as patch:
        patch.setattr(server, "_save_agent", lambda _: failure)
        stopped = run("push", folder, "--yes")

    output = " ".join(stopped.output.split())
    assert stopped.exit_code == 1
    assert "Live, at version 1: skills/triage/SKILL.md" in output
    assert reported in output
    assert server.live_skill(OWNED).content["SKILL.md"] == skill.read_bytes()

    finished = run("push", folder, "--yes")

    assert finished.exit_code == 0, finished.output
    assert server.agent["system_prompt"] == "Mine"
    assert server.count("PATCH", "/skills/") == 1


def test_a_push_saves_the_agent_and_a_new_source_in_one_guarded_write(
    folder: Path, server: FakeGumloop, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = {"connector_id": "drive_1", "config": None}
    path, saved, save = folder / "agent.json", [], server._save_agent
    path.write_text(json.dumps({**json.loads(path.read_text()), "name": "Ekko 2", "knowledge_sources": [source]}))
    monkeypatch.setattr(server, "_save_agent", lambda body: saved.append(body) or save(body))

    pushed = run("push", folder, "--yes")

    assert pushed.exit_code == 0, pushed.output
    assert saved == [{"name": "Ekko 2", "attach_knowledge_sources": [source], "version": 1}]
    assert (server.agent["name"], server.agent["knowledge_sources"]) == ("Ekko 2", [source])
    assert server.count("PUT", "/knowledge-sources/") == 0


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


def test_a_fresh_run_that_cannot_start_keeps_the_sessions_it_had(
    folder: Path, server: FakeGumloop, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run("test", folder, "--yes").exit_code == 0

    with monkeypatch.context() as broken:
        broken.setattr("gumloop.agent_folder.testing.load_live", Mock(side_effect=httpx.ReadTimeout("slow")))
        assert run("test", folder, "--fresh", "--yes").exit_code == 1

    assert run("test", folder).exit_code == 0
    assert len(server.sessions) == REMINDER_TEST["runs"]


def test_an_agent_saved_while_its_tests_start_is_not_scored(
    folder: Path, server: FakeGumloop, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    start = server._start_session

    def start_after_someone_else_saved(*args: Any) -> tuple[int, Any] | Exception:
        server.edit_live(system_prompt="Theirs")
        return start(*args)

    monkeypatch.setattr(server, "_start_session", start_after_someone_else_saved)

    tested = run("test", folder, "--yes")

    assert tested.exit_code == 1
    assert "not scored" in tested.output


@pytest.mark.parametrize("name", ["../../escaped.md", "/tmp/escaped.md", "a/../../b.md", ".gumloop/state.json"])
def test_a_skill_file_cannot_be_written_outside_its_folder(
    tmp_path: Path, server: FakeGumloop, run: Run, name: str
) -> None:
    server.edit_skill(OWNED, {**server.live_skill(OWNED).content, name: b"escaped"})

    result = run("pull", "agent_1", tmp_path / "work" / "ekko")

    assert result.exit_code == 1
    assert not [path for path in tmp_path.rglob("*") if path.is_file() and path.read_bytes() == b"escaped"]


def test_a_pull_never_overwrites_a_file_it_did_not_write(folder: Path, server: FakeGumloop, run: Run) -> None:
    mine = folder / "skills/notes/SKILL.md"
    mine.parent.mkdir()
    mine.write_text("Mine\n")
    server.edit_skill("skill_notes", make_skill("notes", "Theirs"))
    server.edit_live(skill_ids=[*server.agent["skill_ids"], "skill_notes"])

    result = run("pull", "agent_1", folder)

    assert result.exit_code == 1
    assert mine.read_text() == "Mine\n"
