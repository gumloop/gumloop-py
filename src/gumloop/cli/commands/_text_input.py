from __future__ import annotations

import sys
from pathlib import Path

from gumloop import GumloopError


def resolve_text_input(
    text: str | None,
    stdin_marker: str | None,
    *,
    text_option: str = "--input",
    stdin_option: str = "--input-stdin",
) -> str | None:
    """Resolve a CLI text source; each command owns whether text is required."""
    if text is not None and stdin_marker is not None:
        raise GumloopError(f"Pass at most one of {text_option} or {stdin_option}.")
    if stdin_marker is not None and stdin_marker != "-":
        raise GumloopError(f"{stdin_option} only accepts '-' (reads from stdin).")
    return sys.stdin.read() if stdin_marker == "-" else text


def resolve_system_prompt(system_prompt: str | None, system_prompt_file: str | None) -> str | None:
    if system_prompt is not None and system_prompt_file is not None:
        raise GumloopError("Pass at most one of --system-prompt or --system-prompt-file.")
    if system_prompt_file is None:
        return system_prompt
    try:
        return Path(system_prompt_file).expanduser().read_text(encoding="utf-8")
    except OSError as error:
        raise GumloopError(f"Could not read {system_prompt_file}: {error.strerror or error}") from error
