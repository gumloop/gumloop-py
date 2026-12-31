from __future__ import annotations

import fcntl
import os
import re
import stat
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from pathlib import PureWindowsPath

from gumloop.errors import GumloopError

STATE_DIRECTORY = ".gumloop"
_PLAIN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,99}")


def check_relative_path(path: str) -> str:
    parts = path.split("/")
    is_unsafe = (
        "\\" in path
        or PureWindowsPath(path).drive != ""
        or any(ord(character) < 32 or ord(character) == 127 for character in path)
        or any(part == "" or part.startswith(".") for part in parts)
    )
    if is_unsafe:
        raise GumloopError(f"This file name is not safe to use, so nothing was written: {path!r}")
    return path


def choose_directory(name: str, item_id: str, taken: set[str]) -> str:
    plain = name if _PLAIN_NAME.fullmatch(name) else re.sub(r"[^A-Za-z0-9_-]", "-", item_id).strip("-") or "skill"
    directory = plain if plain.casefold() not in taken else f"{plain}-{re.sub(r'[^A-Za-z0-9_-]', '-', item_id)}"
    if directory.casefold() in taken:
        raise GumloopError(f"Two skills would use the same folder name: {directory!r}")
    taken.add(directory.casefold())
    return directory


def resolve_inside(root: Path, path: str) -> Path:
    target = root
    for part in path.split("/"):
        target = target / part
        if target.is_symlink():
            raise GumloopError(f"{target} is a link to another place. Replace it with a real file or folder.")
    return target


def _read_umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


def set_writable(target: Path, writable: bool) -> None:
    mode = stat.S_IMODE(target.stat().st_mode)
    target.chmod(mode | (0o222 & ~_read_umask()) if writable else mode & ~0o222)


def write_atomically(target: Path, content: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o666 & ~_read_umask()
    descriptor, temporary = tempfile.mkstemp(dir=target.parent, prefix=".gumloop-")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
        Path(temporary).chmod(mode)
        Path(temporary).replace(target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


@contextmanager
def folder_lock(root: Path) -> Iterator[None]:
    path = resolve_inside(root, f"{STATE_DIRECTORY}/lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise GumloopError(f"Another gumloop command is working in {root}. Try again when it is done.") from error
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
