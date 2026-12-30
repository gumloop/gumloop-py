from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated
from typing import Any
from typing import Literal
from uuid import uuid4

import httpx
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pydantic import ValidationError
from pydantic import model_validator

from gumloop.agent_folder.caller import Caller
from gumloop.agent_folder.content import TESTS
from gumloop.agent_folder.content import dump_json
from gumloop.agent_folder.content import fingerprint
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.paths import resolve_inside
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.state import FolderState
from gumloop.agent_folder.state import TestedState
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
from gumloop.errors import describe_error
from gumloop.spec import DecisionsNoulAnswer
from gumloop.types import Session

STARTER_TESTS = dump_json({"judge_model": "typesafe/jev-1.14", "pass_score": 0.5, "tests": []})
RUNNING_STATES = frozenset({"queued", "processing"})
POLL_SECONDS = 5.0

Outcome = Literal["pass", "fail", "could_not_judge"]


class AgentTest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    input: str = Field(min_length=1)
    expect: str | None = Field(default=None, min_length=1)
    credits_under: float | None = Field(default=None, gt=0)
    runs: int = Field(default=1, ge=1, le=50)

    @model_validator(mode="after")
    def _checks_something(self) -> AgentTest:
        if self.expect is None and self.credits_under is None:
            raise ValueError("a test needs expect, credits_under or both")
        return self


class TestFile(BaseModel):
    __test__ = False
    model_config = ConfigDict(extra="forbid")

    judge_model: str = Field(min_length=1)
    pass_score: Annotated[float, Field(ge=0, le=1)]
    tests: list[AgentTest]

    @model_validator(mode="after")
    def _names_are_unique(self) -> TestFile:
        names = [test.name for test in self.tests]
        if len(names) != len(set(names)):
            raise ValueError("two tests have the same name")
        return self


class RunResult(BaseModel):
    test: str
    run: int
    outcome: Outcome
    reason: str | None = None
    score: float | None = None
    pass_score: float
    credits: float | None = None
    credits_under: float | None = None
    session_id: str


@dataclass(frozen=True)
class TestRun:
    __test__ = False

    test: AgentTest
    number: int
    key: str


@dataclass(frozen=True)
class Target:
    agent_id: str
    version_id: str | None
    key: str


def load_tests(root: Path) -> TestFile:
    path = resolve_inside(root, TESTS)
    try:
        return TestFile.model_validate_json(path.read_bytes())
    except FileNotFoundError as error:
        raise GumloopError(f"There is no {TESTS} in {root}.") from error
    except OSError as error:
        raise GumloopError(f"Could not read {path}: {error.strerror or error}") from error
    except ValidationError as error:
        problems = [
            ": ".join(filter(None, (".".join(map(str, problem["loc"])), problem["msg"])))
            for problem in error.errors(include_url=False)
        ]
        raise GumloopError(f"{TESTS} cannot be used. {'; '.join(problems)}") from error


def make_target(state: FolderState, plan: Plan, live: LiveAgent) -> Target:
    skills = {skill_id: skill.version_id for skill_id, skill in live.skills.items()}
    if not plan.has_draft or plan.is_live:
        return Target(state.agent_id, None, fingerprint(["live", live.source.version, skills]))
    if state.draft is None or state.draft.fingerprint != plan.fingerprint:
        raise GumloopError("This folder has no saved draft for its current files.")
    return Target(state.agent_id, state.draft.version_id, fingerprint(["draft", state.draft.version_id, skills]))


def _identify_test_round(target: Target, tests: TestFile) -> str:
    return fingerprint([target.key, tests.model_dump(mode="json")])


def record_results(root: Path, state: FolderState, target: Target, tests: TestFile, results: list[RunResult]) -> None:
    outcomes = [result.outcome for result in results]
    state.tested = TestedState(
        fingerprint=_identify_test_round(target, tests),
        passed=outcomes.count("pass"),
        failed=outcomes.count("fail"),
        not_judged=outcomes.count("could_not_judge"),
    )
    state.save(root)


def describe_tested(root: Path, state: FolderState, plan: Plan, live: LiveAgent) -> str:
    if not plan.has_draft:
        return "Tests do not cover triggers and rules."
    if plan.is_live:
        return "The prompt, settings and skills are already live."
    untested = "UNTESTED: `gumloop agents test` has not run on these files."
    if state.tested is None or state.draft is None or state.draft.fingerprint != plan.fingerprint:
        return untested
    try:
        tests = load_tests(root)
    except GumloopError:
        return untested
    if state.tested.fingerprint != _identify_test_round(make_target(state, plan, live), tests):
        return untested
    return (
        f"Tested: {state.tested.passed} passed, {state.tested.failed} failed,"
        f" {state.tested.not_judged} could not be judged."
    )


def forget_sessions(root: Path, state: FolderState, runs: list[TestRun]) -> None:
    for run in runs:
        state.test_sessions.pop(run.key, None)
    state.save(root)


def list_runs(tests: TestFile, target: Target) -> list[TestRun]:
    return [
        TestRun(test=test, number=number, key=f"{fingerprint([target.key, test.name, test.input])}:{number}")
        for test in tests.tests
        for number in range(1, test.runs + 1)
    ]


def _find_session(call: Caller, session_id: str) -> Session | None:
    try:
        return call(lambda client: client.sessions.retrieve(session_id)).session
    except APIStatusError as error:
        if error.status_code == 404:
            return None
        raise


def list_new_runs(call: Caller, state: FolderState, runs: list[TestRun]) -> list[TestRun]:
    return [
        run
        for run in runs
        if run.key not in state.test_sessions or _find_session(call, state.test_sessions[run.key]) is None
    ]


def _start(call: Caller, root: Path, state: FolderState, target: Target, run: TestRun) -> None:
    session_id = state.test_sessions.setdefault(run.key, str(uuid4()))
    state.save(root)
    try:
        call(
            lambda client: client.sessions.create(
                target.agent_id,
                input=run.test.input,
                session_id=session_id,
                agent_version_id=target.version_id,
                name=f"Test: {run.test.name}"[:256],
            )
        )
    except APIStatusError as error:
        if error.code != "session_already_exists":
            raise
    except httpx.HTTPError as error:
        raise GumloopError(
            f"No reply arrived when starting test {run.test.name!r} ({type(error).__name__}). Run the tests again: it"
            f" reads session {session_id} if it started, and never starts a second one."
        ) from error


def _wait(call: Caller, session_id: str, *, deadline: float, sleep: Callable[[float], None]) -> Session:
    while True:
        session = call(lambda client: client.sessions.retrieve(session_id)).session
        if session.state not in RUNNING_STATES or time.monotonic() >= deadline:
            return session
        sleep(POLL_SECONDS)


def _read_messages(call: Caller, session: Session) -> list[dict[str, Any]]:
    older, cursor = [], session.messages_next_cursor
    while cursor:
        page = call(
            lambda client, cursor=cursor: client.sessions.list_messages(session.id, page_size=100, cursor=cursor)
        )
        older.extend(page.data)
        cursor = page.next_cursor
    return [message.model_dump(mode="json") for message in [*reversed(older), *session.messages]]


def _judge(call: Caller, tests: TestFile, expect: str, messages: list[dict[str, Any]], team_id: str | None) -> float:
    response = call(
        lambda client: client.decisions.create(
            model=tests.judge_model,
            state={"messages": messages},
            questions={"passed": {"type": "noul", "instructions": f"Did the agent do this? {expect}"}},
            team_id=team_id,
        )
    )
    answer = response.answers.get("passed")
    if not isinstance(answer, DecisionsNoulAnswer):
        raise GumloopError("the judge gave no score")
    return answer.noul


def _find_unfinished_reason(session: Session, target: Target) -> str | None:
    if session.state in RUNNING_STATES:
        return "the session is still running, so run the tests again later"
    if session.state == "approval_required":
        return "the session is waiting for a person to answer it"
    if session.agent_version_id != target.version_id:
        return "the session did not run on this version"
    if session.state not in ("completed", "failed"):
        return f"the session is {session.state or 'in an unknown state'}"
    return None


def _score(
    call: Caller, tests: TestFile, target: Target, run: TestRun, session: Session, team_id: str | None
) -> RunResult:
    test = run.test
    result = RunResult(
        test=test.name,
        run=run.number,
        outcome="could_not_judge",
        pass_score=tests.pass_score,
        credits=session.usage.credit_cost if session.usage else None,
        credits_under=test.credits_under,
        session_id=session.id,
    )
    if reason := _find_unfinished_reason(session, target):
        return result.model_copy(update={"reason": reason})
    if session.state == "failed":
        return result.model_copy(update={"outcome": "fail", "reason": "the session failed"})
    if test.expect is not None:
        try:
            result.score = _judge(call, tests, test.expect, _read_messages(call, session), team_id)
        except (GumloopError, ValidationError, httpx.HTTPError) as error:
            return result.model_copy(update={"reason": describe_error(error)})
        if result.score < tests.pass_score:
            return result.model_copy(update={"outcome": "fail", "reason": "the score is too low"})
    if test.credits_under is not None and result.credits is None:
        return result.model_copy(update={"reason": "the session shows no credits"})
    if test.credits_under is not None and result.credits is not None and result.credits >= test.credits_under:
        return result.model_copy(update={"outcome": "fail", "reason": "it used too many credits"})
    return result.model_copy(update={"outcome": "pass"})


def run_tests(
    call: Caller,
    root: Path,
    state: FolderState,
    tests: TestFile,
    target: Target,
    *,
    new_runs: list[TestRun],
    timeout: float,
    team_id: str | None = None,
    report: Callable[[RunResult], None] = lambda _: None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[RunResult]:
    runs = list_runs(tests, target)
    for run in new_runs:
        _start(call, root, state, target, run)
    deadline = time.monotonic() + timeout
    results = []
    for run in runs:
        session = _wait(call, state.test_sessions[run.key], deadline=deadline, sleep=sleep)
        result = _score(call, tests, target, run, session, team_id)
        report(result)
        results.append(result)
    return results
