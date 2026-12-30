from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.markup import escape as escape_markup

from gumloop import GumloopError
from gumloop.cli.commands._archive import add_archive_commands
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._confirmation import confirm_or_exit
from gumloop.cli.commands._downloads import download_response
from gumloop.cli.commands._item_access import apply_item_access
from gumloop.cli.commands._item_access import json_option
from gumloop.cli.commands._item_access import link_option
from gumloop.cli.commands._item_access import link_role_option
from gumloop.cli.commands._item_access import organization_option
from gumloop.cli.commands._item_access import remove_option
from gumloop.cli.commands._item_access import remove_team_option
from gumloop.cli.commands._item_access import share_option
from gumloop.cli.commands._item_access import share_team_option
from gumloop.cli.commands._item_access import show_item_access
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import VersionState
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import print_rows
from gumloop.cli.commands.skill_details import SkillId
from gumloop.cli.commands.skill_details import skill_details_app
from gumloop.cli.console import console
from gumloop.cli.console import print_json
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error
from gumloop.resources.skills import SkillFile
from gumloop.types import SkillVersionListResponse
from gumloop.types import SkillVersionResponse

skills_app = typer.Typer(help="Manage and share Gumloop skills.", no_args_is_help=True, rich_markup_mode="rich")
skills_app.add_typer(skill_details_app)


def _read_skill_files(files: list[Path]) -> list[SkillFile]:
    payload_files: list[SkillFile] = []
    for path in files:
        resolved = path.expanduser()
        if not resolved.exists():
            raise GumloopError(f"File not found: {path}")
        if not resolved.is_file():
            raise GumloopError(f"Not a regular file: {path}")
        try:
            payload_files.append((resolved.name, resolved.read_bytes()))
        except OSError as error:
            raise GumloopError(f"Could not read {path}: {error.strerror or error}") from error
    return payload_files


@skills_app.command(
    "list",
    epilog=("Examples:\n  gumloop skills list\n  gumloop skills list --search retrieval --limit 50 --json"),
)
def list_skills(
    ctx: typer.Context,
    search: Annotated[
        str | None,
        typer.Option("--search", help="Filter skills by query string."),
    ] = None,
    server: Annotated[
        str | None,
        typer.Option("--server", help="Filter skills related to a specific MCP server id."),
    ] = None,
    limit: Annotated[
        int | None,
        typer.Option("--limit", help="Maximum number of skills to return."),
    ] = None,
    cursor: Annotated[
        str | None,
        typer.Option("--cursor", help="Pagination cursor returned by a previous list call."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """List skills the authenticated user can see."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(
            lambda client: client.skills.list(
                team_id=cli.effective_team_id,
                search_query=search,
                related_server_id=server,
                page_size=limit,
                cursor=cursor,
            )
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    if not response.skills:
        console.print("No skills found.")
    else:
        console.print("ID", "NAME", "TEAM", "USAGE", "UPDATED", sep="\t", soft_wrap=True)
        for skill in response.skills:
            console.print(
                skill.id,
                skill.name,
                skill.team_id,
                "" if skill.usage_count is None else str(skill.usage_count),
                skill.updated_at or "",
                sep="\t",
                soft_wrap=True,
            )

    if response.next_cursor:
        console.print(f"\n[dim]Next cursor:[/dim] {escape_markup(response.next_cursor)}")


@skills_app.command(
    "create",
    epilog=("Examples:\n  gumloop skills create ./my-skill.md\n  gumloop skills create skills/*.md --json"),
)
def create_skill(
    ctx: typer.Context,
    files: Annotated[
        list[Path],
        typer.Argument(
            help="One or more skill files to upload.",
            exists=True,
            dir_okay=False,
            readable=True,
        ),
    ],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Upload one or more files as a new skill."""
    cli: CliContext = ctx.obj
    try:
        payload_files = _read_skill_files(files)

        response = cli.call_with_refresh(
            lambda client: client.skills.create(
                files=payload_files,
                team_id=cli.effective_team_id,
            )
        )
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    skill = response.skill
    console.print(f"[green]Created skill[/green] {escape_markup(skill.id)}")
    if skill.name:
        console.print(f"  Name: {skill.name}", markup=False, highlight=False)


@skills_app.command(
    "update",
    epilog="Example:\n  gumloop skills update skill_abc ./new-version.md",
)
def update_skill(
    ctx: typer.Context,
    skill_id: Annotated[str, typer.Argument(help="ID of the skill to update.")],
    files: Annotated[
        list[Path],
        typer.Argument(
            help="One or more replacement files for the skill.",
            exists=True,
            dir_okay=False,
            readable=True,
        ),
    ],
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Replace the files attached to an existing skill."""
    cli: CliContext = ctx.obj
    try:
        payload_files = _read_skill_files(files)

        response = cli.call_with_refresh(lambda client: client.skills.update(skill_id, files=payload_files))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Updated skill[/green] {skill_id}")


@skills_app.command("delete", epilog="Example:\n  gumloop skills delete skill_abc")
def delete_skill(
    ctx: typer.Context,
    skill_id: Annotated[str, typer.Argument(help="ID of the skill to delete.")],
    yes: Yes = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the raw SDK response as JSON."),
    ] = False,
) -> None:
    """Delete an existing skill."""
    cli: CliContext = ctx.obj
    confirm_or_exit(
        warning=f"This deletes skill {skill_id}. You cannot undo it.",
        question=f"Delete skill {skill_id}?",
        yes=yes,
        json_output=json_output,
    )
    try:
        response = cli.call_with_refresh(lambda client: client.skills.delete(skill_id))
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(response)
        return

    console.print(f"[green]Deleted skill[/green] {escape_markup(skill_id)}")


@skills_app.command(
    "download",
    epilog=(
        "Examples:\n"
        "  gumloop skills download skill_abc\n"
        "  gumloop skills download skill_abc -o ./local-name.md\n"
        "  gumloop skills download skill_abc -o -"
    ),
)
def download_skill(
    ctx: typer.Context,
    skill_id: Annotated[str, typer.Argument(help="ID of the skill to download.")],
    output: Annotated[
        str | None,
        typer.Option("-o", "--output", help="File or directory to write to. Use '-' for stdout."),
    ] = None,
    version_id: Annotated[
        str | None,
        typer.Option("--version-id", help="Specific skill version to download."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the local download metadata as JSON."),
    ] = False,
) -> None:
    """Download a skill's files via the SDK's signed download URL."""
    cli: CliContext = ctx.obj
    try:
        response = cli.call_with_refresh(lambda client: client.skills.download(skill_id, version_id=version_id))
        result = download_response(response, output=output, fallback_name=f"{skill_id}.bin")
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    if json_output:
        print_json(result)
        return

    if result["path"] is None:
        return
    console.print(f"[green]Saved[/green] {result['path']} ({result['bytes']} bytes)")


@skills_app.command("access", epilog="Example:\n  gumloop skills access skill_abc --json")
def skill_access(
    ctx: typer.Context,
    skill_id: Annotated[str, typer.Argument(help="Skill id.")],
    json_output: Annotated[bool, json_option()] = False,
) -> None:
    """Show who can access a skill."""
    show_item_access(
        ctx,
        json_output=json_output,
        read=lambda client: client.skills.get_access(skill_id),
    )


@skills_app.command(
    "set-access",
    epilog="Example:\n  gumloop skills set-access skill_abc --share ada@example.com:editor --organization viewer",
)
def set_skill_access(
    ctx: typer.Context,
    skill_id: Annotated[str, typer.Argument(help="Skill id.")],
    share: Annotated[list[str] | None, share_option()] = None,
    remove: Annotated[list[str] | None, remove_option()] = None,
    share_team: Annotated[list[str] | None, share_team_option()] = None,
    remove_team: Annotated[list[str] | None, remove_team_option()] = None,
    organization: Annotated[str | None, organization_option()] = None,
    link: Annotated[str | None, link_option()] = None,
    link_role: Annotated[str | None, link_role_option()] = None,
    json_output: Annotated[bool, json_option()] = False,
) -> None:
    """Change who can access a skill."""
    apply_item_access(
        ctx,
        share=share,
        remove=remove,
        share_team=share_team,
        remove_team=remove_team,
        organization=organization,
        link=link,
        link_role=link_role,
        json_output=json_output,
        update=lambda client, parsed: client.skills.update_access(
            skill_id,
            share=parsed.share,
            remove=parsed.remove,
            link=parsed.link,
        ),
    )


def _show_versions(response: SkillVersionListResponse) -> None:
    if not response.data:
        print_line("No skill versions found.")
    else:
        print_rows(
            ["ID", "VERSION", "DEPLOYED", "CREATED", "MADE FROM"],
            [
                [
                    version.id,
                    str(version.major_version),
                    "yes" if version.is_deployed else "no",
                    version.created_at,
                    version.base_version_id,
                ]
                for version in response.data
            ],
        )
    print_next_cursor(response.next_cursor)


def _show_version(response: SkillVersionResponse) -> None:
    version = response.version
    print_line(f"Version {version.id} of skill {version.skill_id}")
    print_line(f"  deployed: {'yes' if version.is_deployed else 'no'}")
    if version.base_version_id:
        print_line(f"  draft made from: {version.base_version_id}")
    if version.created_at:
        print_line(f"  created_at: {version.created_at}")
    if response.changes:
        print_line(f"  changes since {response.changes.base_version_id}:")
        for file in response.changes.files:
            print_line(f"    {file.status}\t{file.filename}")


@skills_app.command("versions", epilog="Example:\n  gumloop skills versions skill_abc --state draft")
def list_skill_versions(
    ctx: typer.Context,
    skill_id: SkillId,
    state: VersionState = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List a skill's versions. Drafts are listed only with --state draft."""
    run_command(
        ctx,
        lambda client: client.skills.list_versions(skill_id, state=state, page_size=limit, cursor=cursor),
        json_output,
        _show_versions,
    )


@skills_app.command("version", epilog="Example:\n  gumloop skills version skill_abc version_123")
def get_skill_version(
    ctx: typer.Context,
    skill_id: SkillId,
    version_id: Annotated[str, typer.Argument(help="Version id.")],
    json_output: JsonOutput = False,
) -> None:
    """Show one version of a skill and which files changed."""
    run_command(ctx, lambda client: client.skills.get_version(skill_id, version_id), json_output, _show_version)


@skills_app.command("draft", epilog="Example:\n  gumloop skills draft skill_abc ./SKILL.md")
def save_skill_draft(
    ctx: typer.Context,
    skill_id: SkillId,
    files: Annotated[
        list[Path],
        typer.Argument(help="Every file the draft should have.", exists=True, dir_okay=False, readable=True),
    ],
    json_output: JsonOutput = False,
) -> None:
    """Save files as a draft version. The live skill stays as it is."""
    try:
        payload_files = _read_skill_files(files)
    except GumloopError as error:
        exit_with_error(error, json_output=json_output)

    def show(response: SkillVersionResponse) -> None:
        print_line(f"Saved draft {response.version.id}. The live skill did not change.")
        print_line(f"  Make it live: gumloop skills deploy {skill_id} {response.version.id}")

    run_command(ctx, lambda client: client.skills.save_draft_version(skill_id, payload_files), json_output, show)


@skills_app.command("deploy", epilog="Example:\n  gumloop skills deploy skill_abc version_123")
def deploy_skill_version(
    ctx: typer.Context,
    skill_id: SkillId,
    version_id: Annotated[str, typer.Argument(help="Draft to make live, or earlier version to go back to.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Make a draft live, or go back to an earlier version."""
    confirm_or_exit(
        warning=f"This makes version {version_id} live for every agent that uses skill {skill_id}.",
        question=f"Make version {version_id} live?",
        yes=yes,
        json_output=json_output,
    )
    run_command(
        ctx,
        lambda client: client.skills.deploy_version(skill_id, version_id),
        json_output,
        lambda _: print_line(f"Version {version_id} of skill {skill_id} is live."),
    )


add_archive_commands(skills_app, "skill", lambda client: client.skills)
