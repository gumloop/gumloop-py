from __future__ import annotations

from gumloop.errors import GumloopError


class FolderConflictError(GumloopError):
    pass


def describe_error(error: Exception) -> str:
    return str(error) or type(error).__name__
