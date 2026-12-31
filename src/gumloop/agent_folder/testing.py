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
from gumloop.agent_folder.errors import FolderConflictError
from gumloop.agent_folder.errors import describe_error
from gumloop.agent_folder.live import LiveAgent
from gumloop.agent_folder.live import load_live
from gumloop.agent_folder.paths import resolve_inside
from gumloop.agent_folder.plan import Plan
from gumloop.agent_folder.state import FolderState
from gumloop.errors import APIStatusError
from gumloop.errors import GumloopError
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


def check_tested_files_are_live(plan: Plan) -> None:
    if plan.changed_live:
        raise FolderConflictError(
            f"The live agent changed since you pulled: {', '.join(plan.changed_live)}. Tests run on the live agent,"
            " so they would not test these files, and nothing was started. Pull first, then test."
        )
    not_live = plan.list_not_live()
    if not_live:
        raise GumloopError(
            f"This folder has changes that are not live: {'; '.join(not_live)}. Tests run on the live agent, so they"
            " would not test these files, and nothing was started. Push first, or pull with --force to drop the"
            " changes, then test."
        )


def forget_sessions(root: Path, state: FolderState, runs: list[TestRun]) -> None:
    for run in runs:
        state.test_sessions.pop(run.key, None)
    state.save(root)


def _list_versions(live: LiveAgent) -> list[Any]:
    return [live.source.version, {skill_id: skill.version for skill_id, skill in live.skills.items()}]


def check_same_version(call: Caller, live: LiveAgent, *, outcome: str) -> None:
    current = load_live(call, live.source.id)
    if _list_versions(current) != _list_versions(live):
        raise FolderConflictError(f"The live agent changed before the tests started. {outcome} Pull, then test again.")


def list_runs(tests: TestFile, live: LiveAgent) -> list[TestRun]:
    versions = _list_versions(live)
    return [
        TestRun(test=test, number=number, key=f"{fingerprint([versions, test.name, test.input])}:{number}")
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


def _start(call: Caller, root: Path, state: FolderState, run: TestRun) -> None:
    session_id = state.test_sessions.setdefault(run.key, str(uuid4()))
    state.save(root)
    try:
        call(
            lambda client: client.sessions.create(
                state.agent_id,
                input=run.test.input,
                session_id=session_id,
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


def _find_unfinished_reason(session: Session) -> str | None:
    if session.state in RUNNING_STATES:
        return "the session is still running, so run the tests again later"
    if session.state == "approval_required":
        return "the session is waiting for a person to answer it"
    if session.state not in ("completed", "failed"):
        return f"the session is {session.state or 'in an unknown state'}"
    return None


def _score(call: Caller, tests: TestFile, run: TestRun, session: Session, team_id: str | None) -> RunResult:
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
    if reason := _find_unfinished_reason(session):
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
    runs: list[TestRun],
    *,
    live: LiveAgent,
    new_runs: list[TestRun],
    fresh: bool = False,
    timeout: float,
    team_id: str | None = None,
    report: Callable[[RunResult], None] = lambda _: None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[RunResult]:
    if new_runs:
        check_same_version(call, live, outcome="Nothing was started.")
    if fresh:
        forget_sessions(root, state, new_runs)
    for run in new_runs:
        _start(call, root, state, run)
    if new_runs:
        try:
            check_same_version(call, live, outcome="The sessions that started are not scored.")
        except FolderConflictError:
            forget_sessions(root, state, new_runs)
            raise
    deadline = time.monotonic() + timeout
    results = []
    for run in runs:
        session = _wait(call, state.test_sessions[run.key], deadline=deadline, sleep=sleep)
        result = _score(call, tests, run, session, team_id)
        report(result)
        results.append(result)
    return results
