from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from typer.core import TyperArgument
from typer.core import TyperGroup
from typer.core import TyperOption
from typer.main import get_command

from gumloop.cli.main import app

REFERENCE = (
    Path(__file__).resolve().parent.parent
    / "src/gumloop/cli/plugin_assets/gumloop/skills/gumloop-cli/references/all-commands.md"
)
INTRODUCTION = (
    "# Every Gumloop CLI command\n\n"
    "Generated from the CLI by `scripts/generate_cli_reference.py`. An argument in brackets is optional, an option"
    " without brackets is required, and `...` means it can be repeated. Run a command with `--help` for what each"
    " option means.\n"
)


def list_commands(command: Any, path: tuple[str, ...]) -> Iterator[tuple[tuple[str, ...], Any]]:
    if not isinstance(command, TyperGroup):
        yield path, command
        return
    for name, child in command.commands.items():
        if not child.hidden:
            yield from list_commands(child, (*path, name))


def describe_argument(argument: TyperArgument) -> str:
    text = f"<{argument.name}>{'...' if argument.nargs == -1 else ''}"
    return text if argument.required else f"[{text}]"


def describe_option(option: TyperOption) -> str:
    text = "|".join([option.opts[0], *option.secondary_opts[:1]])
    if not option.is_flag:
        text += f" {option.name}"
    return f"{text if option.required else f'[{text}]'}{'...' if option.multiple else ''}"


def describe_command(path: tuple[str, ...], command: Any) -> str:
    arguments = [describe_argument(item) for item in command.params if isinstance(item, TyperArgument)]
    options = [describe_option(item) for item in command.params if isinstance(item, TyperOption) and not item.hidden]
    summary = " ".join((command.help or "").split("\n\n")[0].split())
    return f"- `{' '.join(['gumloop', *path, *arguments, *options])}`\n  {summary}"


def make_reference() -> str:
    sections: dict[str, list[str]] = {}
    for path, command in list_commands(get_command(app), ()):
        sections.setdefault(path[0], []).append(describe_command(path, command))
    body = (f"## {name}\n\n" + "\n".join(commands) + "\n" for name, commands in sections.items())
    return "\n".join([INTRODUCTION, *body])


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the list of every CLI command in the bundled guide.")
    parser.add_argument("--check", action="store_true", help="Fail when the list is out of date.")
    reference = make_reference()
    if not parser.parse_args().check:
        REFERENCE.write_text(reference, encoding="utf-8")
        return 0
    if REFERENCE.exists() and REFERENCE.read_text(encoding="utf-8") == reference:
        return 0
    print("The bundled guide is out of date. Run `python scripts/generate_cli_reference.py`.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
