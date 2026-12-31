from __future__ import annotations

from collections.abc import Callable
from typing import Annotated
from typing import Protocol

import typer

from gumloop import Gumloop
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import run_reviewed_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_rows
from gumloop.types import ArchiveResponse
from gumloop.types import BulkArchiveResponse

ItemId = Annotated[str, typer.Argument(metavar="ID")]
ItemIds = Annotated[list[str], typer.Argument(metavar="ID...")]


class _Archivable(Protocol):
    def archive(self, item_id: str, /, *, confirmed_warnings: list[str] | None) -> ArchiveResponse: ...
    def unarchive(self, item_id: str, /, *, confirmed_warnings: list[str] | None) -> ArchiveResponse: ...
    def bulk_archive(self, item_ids: list[str], /, *, confirmed_warnings: list[str] | None) -> BulkArchiveResponse: ...
    def bulk_unarchive(
        self, item_ids: list[str], /, *, confirmed_warnings: list[str] | None
    ) -> BulkArchiveResponse: ...


def _show_bulk(response: BulkArchiveResponse) -> None:
    print_rows(
        ["ID", "OUTCOME", "REASON"],
        [
            [item.id, item.outcome, (item.error.message or item.error.code) if item.error else ""]
            for item in response.items
        ],
    )


def add_archive_commands(app: typer.Typer, item: str, resource: Callable[[Gumloop], _Archivable]) -> None:
    def show(item_id: str, state: str) -> Callable[[ArchiveResponse], None]:
        return lambda response: print_line(
            f"{item.capitalize()} {item_id} is {'now' if response.changed else 'already'} {state}."
        )

    @app.command("archive", help=f"Archive one {item}. Undo it with unarchive.")
    def archive(ctx: typer.Context, item_id: ItemId, yes: Yes = False, json_output: JsonOutput = False) -> None:
        run_reviewed_command(
            ctx,
            lambda client, codes: resource(client).archive(item_id, confirmed_warnings=codes),
            question=f"Archive {item} {item_id}?",
            yes=yes,
            json_output=json_output,
            show=show(item_id, "archived"),
        )

    @app.command("unarchive", help=f"Bring one archived {item} back.")
    def unarchive(ctx: typer.Context, item_id: ItemId, yes: Yes = False, json_output: JsonOutput = False) -> None:
        run_reviewed_command(
            ctx,
            lambda client, codes: resource(client).unarchive(item_id, confirmed_warnings=codes),
            question=f"Unarchive {item} {item_id}?",
            yes=yes,
            json_output=json_output,
            show=show(item_id, "unarchived"),
        )

    @app.command("bulk-archive", help=f"Archive several {item}s and report each one.")
    def bulk_archive(ctx: typer.Context, item_ids: ItemIds, yes: Yes = False, json_output: JsonOutput = False) -> None:
        run_reviewed_command(
            ctx,
            lambda client, codes: resource(client).bulk_archive(item_ids, confirmed_warnings=codes),
            question=f"Archive these {item}s?",
            yes=yes,
            json_output=json_output,
            show=_show_bulk,
        )

    @app.command("bulk-unarchive", help=f"Bring several archived {item}s back and report each one.")
    def bulk_unarchive(
        ctx: typer.Context, item_ids: ItemIds, yes: Yes = False, json_output: JsonOutput = False
    ) -> None:
        run_reviewed_command(
            ctx,
            lambda client, codes: resource(client).bulk_unarchive(item_ids, confirmed_warnings=codes),
            question=f"Unarchive these {item}s?",
            yes=yes,
            json_output=json_output,
            show=_show_bulk,
        )
