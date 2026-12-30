from __future__ import annotations

from collections.abc import Callable
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated

import httpx
import typer
from pydantic import ValidationError

from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.diff import FolderDiff
from gumloop.agent_folder.diff import make_diff
from gumloop.agent_folder.errors import describe_error
from gumloop.agent_folder.folder import read_local
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.live import load_live
from gumloop.agent_folder.paths import folder_lock
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.plan import make_plan
from gumloop.agent_folder.pull import PullResult
from gumloop.agent_folder.pull import pull
from gumloop.agent_folder.push import PushResult
from gumloop.agent_folder.push import plan_steps
from gumloop.agent_folder.push import push
from gumloop.agent_folder.restore import RestoreResult
from gumloop.agent_folder.restore import check_restore
from gumloop.agent_folder.restore import restore
from gumloop.agent_folder.state import FolderState
from gumloop.agent_folder.state import load_state
from gumloop.agent_folder.state import require_state
from gumloop.agent_folder.testing import RunResult
from gumloop.agent_folder.testing import check_tested_files_are_live
from gumloop.agent_folder.testing import forget_sessions
from gumloop.agent_folder.testing import list_new_runs
from gumloop.agent_folder.testing import list_runs
from gumloop.agent_folder.testing import load_tests
from gumloop.agent_folder.testing import run_tests
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import call_with_review
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._table import format_number
from gumloop.cli.commands._table import print_line
from gumloop.cli.console import print_json
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error
from gumloop.errors import GumloopError

agent_folder_app = typer.Typer()

Folder = Annotated[Path, typer.Argument(help="Agent folder. Defaults to the current one.")]

OUTCOMES = {"pass": "PASS", "fail": "FAIL", "could_not_judge": "COULD NOT JUDGE"}


@contextmanager
def _open_folder(root: Path, json_output: bool, *, is_new: bool = False) -> Iterator[None]:
    try:
        if not is_new:
            require_state(root)
        with folder_lock(root):
            yield
    except (GumloopError, ValidationError, httpx.HTTPError, OSError) as error:
        exit_with_error(error, json_output=json_output)


def _load_plan(call: Caller, root: Path) -> tuple[FolderState, LiveAgent, Plan]:
    state = require_state(root)
    local = read_local(root, state)
    live = load_live(call, state.agent_id)
    return state, live, make_plan(state, local, live)


def _print_list(title: str, items: list[str]) -> None:
    if items:
        print_line(title)
        for item in items:
            print_line(f"  {item}")


def _print_left_out(plan: Plan | FolderDiff) -> None:
    _print_list("Missing here, and kept on the live agent:", plan.kept)
    _print_list("Will not be pushed:", plan.not_pushed)


def _print_pull(root: Path, result: PullResult) -> None:
    print_line(f"{result.name} ({result.agent_id}) is in {root}, at version {result.version}.")
    _print_list("Updated:", result.written)
    _print_list("Removed:", result.removed)
    _print_list("Your changes to these were dropped:", result.dropped)
    _print_list(
        "Deleted on the live agent. Your edited rows were kept here, and are not on the live agent:",
        result.deleted_live,
    )
    _print_list("Read-only:", [f"{path}, because {reason}" for path, reason in result.read_only.items()])
    _print_list("You cannot see these, so they were left out:", result.hidden)


def _choose_folder(agent_id: str | None, directory: Path | None) -> tuple[str, Path]:
    root = (directory or Path()).absolute()
    state = load_state(root)
    if agent_id is None:
        return require_state(root).agent_id, root
    if directory is None and (state is None or state.agent_id != agent_id):
        root = root / agent_id
    return agent_id, root


@agent_folder_app.command(
    "pull",
    epilog=(
        "Examples:\n  gumloop agents pull agent_abc ekko\n  cd ekko && gumloop agents pull\n"
        "  gumloop agents pull --merged"
    ),
)
def pull_agent(
    ctx: typer.Context,
    agent_id: Annotated[str | None, typer.Argument(help="Agent id. Leave it out to refresh this folder.")] = None,
    directory: Annotated[
        Path | None, typer.Argument(help="Folder to write. Defaults to a new one named after the agent id.")
    ] = None,
    merged: Annotated[
        bool, typer.Option("--merged", help="Your files already hold the live changes from the last conflict.")
    ] = False,
    force: Annotated[bool, typer.Option("--force", help="Drop your changes and take the live files.")] = False,
    json_output: JsonOutput = False,
) -> None:
    """Write an agent to a folder you can edit, or refresh that folder."""
    try:
        if merged and force:
            raise GumloopError("Use --merged or --force, not both.")
        chosen_id, root = _choose_folder(agent_id, directory)
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)
    with _open_folder(root, json_output, is_new=True):
        result = pull(ctx.obj.call_with_refresh, root, chosen_id, merged=merged, force=force)
    if json_output:
        print_json({**asdict(result), "directory": str(root)})
    else:
        _print_pull(root, result)


@agent_folder_app.command("diff", epilog="Example:\n  gumloop agents diff ekko")
def diff_agent(ctx: typer.Context, directory: Folder = Path(), json_output: JsonOutput = False) -> None:
    """Compare the folder, the version it was pulled from and the live agent."""
    root = directory.absolute()
    with _open_folder(root, json_output):
        _, live, plan = _load_plan(ctx.obj.call_with_refresh, root)
        diff = make_diff(plan, live)
    if json_output:
        print_json(asdict(diff))
        return
    if diff.pulled_version != diff.live_version:
        print_line(f"Live moved on: you pulled version {diff.pulled_version}, and version {diff.live_version} is live.")
    elif diff.changed_live:
        print_line("Live moved on since you pulled.")
    _print_list("Changed here:", diff.changed_here)
    _print_list("Changed live:", diff.changed_live)
    _print_list("Changed in both. Pull before you push:", diff.changed_in_both)
    _print_left_out(diff)
    if diff.text:
        print_line(f"\n{diff.text}")
    if not (diff.changed_here or diff.changed_live or diff.not_pushed):
        print_line("The folder and the live agent are the same.")


def _print_result(result: RunResult) -> None:
    score = "none" if result.score is None else f"{result.score:.2f}"
    credits = "unknown" if result.credits is None else format_number(result.credits)
    limit = "" if result.credits_under is None else f" (under {format_number(result.credits_under)})"
    print_line(f"{OUTCOMES[result.outcome]}  {result.test}, run {result.run}")
    print_line(
        f"  score {score}, passing score {format_number(result.pass_score)}, credits {credits}{limit},"
        f" session {result.session_id}"
    )
    if result.reason:
        print_line(f"  {result.reason}")


@agent_folder_app.command(
    "test", epilog="Examples:\n  gumloop agents test ekko\n  gumloop agents test ekko --yes --json"
)
def test_agent(
    ctx: typer.Context,
    directory: Folder = Path(),
    timeout: Annotated[int, typer.Option("--timeout", min=1, help="Seconds to wait for the sessions.")] = 1800,
    fresh: Annotated[
        bool, typer.Option("--fresh", help="Start new sessions, even for runs that already have one.")
    ] = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Run tests.json on the live agent. Refused while the folder has changes that are not pushed."""
    root = directory.absolute()
    cli: CliContext = ctx.obj
    call = cli.call_with_refresh
    with _open_folder(root, json_output):
        tests = load_tests(root)
        if not tests.tests:
            raise GumloopError(f"tests.json in {root} has no tests. Add one with a name, an input and what to expect.")
        state, live, plan = _load_plan(call, root)
        check_tested_files_are_live(plan)
        runs = list_runs(tests, live)
        new_runs = runs if fresh else list_new_runs(call, state, runs)
        target = f"the live agent {live.source.name}, at version {live.source.version}"
        if new_runs:
            confirm_or_exit(
                warning=(
                    f"These tests run on {target}: there is nothing else to run them on. This starts"
                    f" {len(new_runs)} real session(s). They use credits, and anything the agent sends or changes in"
                    " them is real."
                ),
                question="Start them?",
                yes=yes,
                json_output=json_output,
            )
        if fresh:
            forget_sessions(root, state, runs)
        if not json_output:
            print_line(f"Testing {target}.")
        results = run_tests(
            call,
            root,
            state,
            tests,
            runs,
            live=live,
            new_runs=new_runs,
            timeout=timeout,
            team_id=cli.effective_team_id,
            report=(lambda _: None) if json_output else _print_result,
        )
    passed = sum(result.outcome == "pass" for result in results)
    if json_output:
        print_json({"version": live.source.version, "results": [result.model_dump(mode="json") for result in results]})
    else:
        failed = sum(result.outcome == "fail" for result in results)
        print_line(f"{passed} passed, {failed} failed, {len(results) - passed - failed} could not be judged.")
    if passed != len(results):
        raise typer.Exit(1)


def _refresh(refresh: Callable[[], PullResult]) -> tuple[PullResult | None, str | None]:
    try:
        return refresh(), None
    except (GumloopError, ValidationError, httpx.HTTPError, OSError) as error:
        return None, describe_error(error)


def _print_refresh_problem(problem: str | None) -> None:
    if problem:
        print_line(f"The folder was not refreshed: {problem}")


def _print_push(result: PushResult, problem: str | None) -> None:
    _print_list(f"Live, at version {result.version}:", result.live)
    _print_list("NOT live:", [f"{label}: {reason}" for label, reason in result.not_live.items()])
    if result.not_live:
        print_line("Fix these, then push again. What is already live is not sent twice.")
    _print_refresh_problem(problem)


@agent_folder_app.command("push", epilog="Examples:\n  gumloop agents push ekko\n  gumloop agents push ekko --yes")
def push_agent(
    ctx: typer.Context, directory: Folder = Path(), yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Save the folder to the live agent. Refused if someone saved the agent or a skill since you pulled."""
    root = directory.absolute()
    call = ctx.obj.call_with_refresh
    with _open_folder(root, json_output):
        state, live, plan = _load_plan(call, root)
        steps = plan_steps(call, root, state, plan, live)
        if not json_output:
            _print_list("Changes:", plan.list_changed_here())
            _print_left_out(plan)
        if plan.is_empty:
            result = PushResult(version=live.source.version)
        else:
            confirm_or_exit(
                warning=(
                    f"This changes agent {live.source.name} at once, for everyone who uses it. Nothing tests it"
                    " first: `gumloop agents test` runs on the live agent. A changed skill changes for every agent"
                    " that uses it."
                ),
                question="Make these changes live?",
                yes=yes,
                json_output=json_output,
            )
            result = push(call, root, state, plan, steps)
        pulled, problem = (None, None) if plan.is_empty else _refresh(lambda: pull(call, root, state.agent_id))
        result.version = pulled.version if pulled else result.version
    if json_output:
        print_json({**asdict(result), "not_pushed": plan.not_pushed, "refresh_problem": problem})
    elif plan.is_empty:
        print_line("There is nothing to push.")
    else:
        _print_push(result, problem)
    if result.not_live or problem:
        raise typer.Exit(1)


def _print_restore(result: RestoreResult) -> None:
    print_line(f"Version {result.version_id} is live again, as version {result.version}.")
    _print_list("Skills whose earlier text came back, for every agent that uses them:", result.skills)
    _print_list("Skills left as they are:", result.left)
    _print_list("Tools that came back without their account. Connect them again:", result.disconnected_tools)


@agent_folder_app.command("restore", epilog="Example:\n  gumloop agents restore version_123 ekko")
def restore_agent(
    ctx: typer.Context,
    version_id: Annotated[str, typer.Argument(help="Earlier version, from `gumloop agents versions`.")],
    directory: Folder = Path(),
    force: Annotated[bool, typer.Option("--force", help="Drop changes in the folder that are not live.")] = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Make an earlier version live again, with the text its skills had then. Triggers and rules stay as they are."""
    root = directory.absolute()
    call = ctx.obj.call_with_refresh
    with _open_folder(root, json_output):
        state, live, plan = _load_plan(call, root)
        check_restore(plan, force=force)
        question = f"Make version {version_id} live?"
        confirm_or_exit(
            warning=(
                f"This makes version {version_id} of {live.source.name} live for everyone who uses it. Where that"
                " version recorded the text of its skills, the text comes back too, for every agent that uses them."
            ),
            question=question,
            yes=yes,
            json_output=json_output,
        )
        result = restore(
            state,
            version_id,
            review=lambda deploy: call_with_review(
                ctx.obj, deploy, question=question, yes=yes, json_output=json_output
            ),
        )
        pulled, problem = _refresh(lambda: pull(call, root, state.agent_id, force=True))
    if json_output:
        print_json({**asdict(result), "folder": pulled and asdict(pulled), "refresh_problem": problem})
    else:
        _print_restore(result)
        if pulled:
            _print_pull(root, pulled)
        _print_refresh_problem(problem)
    if problem:
        raise typer.Exit(1)
