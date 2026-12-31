from __future__ import annotations

from collections.abc import Callable
from typing import Protocol
from typing import TypeVar

from gumloop import Gumloop

T = TypeVar("T")


class Caller(Protocol):
    def __call__(self, fn: Callable[[Gumloop], T], /) -> T: ...
