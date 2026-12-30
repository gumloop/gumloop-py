from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol
from typing import TypeVar

from gumloop import APIStatusError
from gumloop import Gumloop

T = TypeVar("T")


class Caller(Protocol):
    def __call__(self, fn: Callable[[Gumloop], T], /) -> T: ...


RATE_LIMIT_WAIT_SECONDS = 10
RATE_LIMIT_ATTEMPTS = 13


def wait_out_rate_limits(call: Caller, *, sleep: Callable[[float], None] = time.sleep) -> Caller:
    def patient(fn: Callable[[Gumloop], T], /) -> T:
        for _ in range(RATE_LIMIT_ATTEMPTS - 1):
            try:
                return call(fn)
            except APIStatusError as error:
                if error.status_code != 429:
                    raise
            sleep(RATE_LIMIT_WAIT_SECONDS)
        return call(fn)

    return patient
