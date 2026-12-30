from __future__ import annotations

from typing import Annotated
from typing import Any
from typing import Literal

import typer

from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import Cursor
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import Limit
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import print_items
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import print_next_cursor
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.cli.context import CliContext
from gumloop.types import SkillSourceBranchListResponse
from gumloop.types import SkillSourceCreateResponse
from gumloop.types import SkillSourceDeleteResponse
from gumloop.types import SkillSourceImportResponse
from gumloop.types import SkillSourceRepositoryListResponse
from gumloop.types import SkillSourceRepositoryResponse
from gumloop.types import SkillSourceResponse
from gumloop.types import SkillSourceUsageResponse

skill_sources_app = typer.Typer(help="Manage the GitHub sources skills are synced from.", no_args_is_help=True)

SourceId = Annotated[str, typer.Argument(help="Skill source id.")]
TeamId = Annotated[str, typer.Argument(help="Team id.")]
SourceRole = Literal["viewer", "use_only"]
Search = Annotated[str | None, typer.Option("--search", help="Only rows that match this text.")]

show_teams = show_items("id", "name", "role", empty="Not shared with a team.", items=lambda response: response.teams)
show_repository_fields = show_fields("id", "provider_repository_id", "repository", "state", "default_branch")
show_import_fields = show_fields(
    "id", "status", "trigger", "commit_sha", "error_code", "error", "created_at", "validation"
)


def _show_source(response: SkillSourceResponse) -> None:
    source = response.skill_source
    show_fields(
        "id",
        "repository",
        "branch",
        "root_path",
        "skill_count",
        "access",
        "role",
        "team_id",
        "organization_id",
        "health",
    )(source)
    for team in source.teams:
        print_line(f"team: {team.name} ({team.role})")
    if source.latest_import is not None:
        latest = source.latest_import
        print_line(
            f"latest import: {latest.id} {latest.status}{f' ({latest.error_code})' if latest.error_code else ''}"
        )
    if source.write_access is not None:
        access = source.write_access
        print_line(f"write access: {access.status}{f' ({access.reason})' if access.reason else ''}")


def _show_created(response: SkillSourceCreateResponse) -> None:
    preview = response.preview
    if preview is None:
        print_line(f"Connected {response.repository} as skill source {response.source_id}.")
        if response.initial_import is not None:
            first = response.initial_import
            print_line(f"First import {first.id}: {first.status}{f' ({first.error_code})' if first.error_code else ''}")
        return
    print_line(f"Nothing changed. The source {'can' if preview.can_connect else 'cannot'} be connected.")
    print_line(f"commit_sha: {response.commit_sha}")
    print_items(preview.skills, ["path", "name"], empty="No skills found there.")
    for title, issues in (("blocker", preview.blockers), ("warning", preview.warnings)):
        for issue in issues:
            where = ", ".join(value for value in (issue.path, issue.name, issue.source_id) if value)
            print_line(f"{title}: {issue.code}{f' ({where})' if where else ''}")


def _show_deleted(response: SkillSourceDeleteResponse) -> None:
    outcome = "kept" if response.skills == "keep" else "removed"
    print_line(f"Disconnected skill source {response.source_id}. Skills {outcome}: {response.affected_skill_count}.")


def _show_usage(response: SkillSourceUsageResponse) -> None:
    show_fields("total_runs", "previous_total_runs", "change_ratio", "period_start_at", "period_end_at", "timezone")(
        response
    )
    print_items(response.daily, ["date", "runs"], empty="No runs in this period.")


def _show_repositories(response: SkillSourceRepositoryListResponse) -> None:
    print_items(
        response.data,
        ["id", "provider_repository_id", "repository", "state", "default_branch"],
        empty="No repositories found.",
    )
    if response.github_discovery:
        print_line(f"github discovery: {response.github_discovery}")
    print_next_cursor(response.next_cursor)


def _show_repository(response: SkillSourceRepositoryResponse) -> None:
    show_repository_fields(response.repository)


def _show_branches(response: SkillSourceBranchListResponse) -> None:
    print_items(response.data, ["name", "protected"], empty="No branches found.")
    if response.default_branch:
        print_line(f"default branch: {response.default_branch}")
    print_next_cursor(response.next_cursor)


def _show_import(response: SkillSourceImportResponse) -> None:
    show_import_fields(response.import_run)


def _read_team_grant(value: str) -> dict[str, str]:
    team_id, _, role = value.partition(":")
    return {"team_id": team_id, "role": role} if role else {"team_id": team_id}


@skill_sources_app.command("list")
def list_sources(ctx: typer.Context, json_output: JsonOutput = False) -> None:
    """List the GitHub sources skills are synced from. Use the global --team-id for a team's."""
    cli: CliContext = ctx.obj
    run_command(
        ctx,
        lambda client: client.skills.sources.list(team_id=cli.effective_team_id),
        json_output,
        show_items(
            "id",
            "repository",
            "branch",
            "root_path",
            "skill_count",
            empty="No skill sources found.",
            items=lambda response: response.skill_sources,
        ),
    )


@skill_sources_app.command("get")
def get_source(
    ctx: typer.Context,
    source_id: SourceId,
    write_access: Annotated[
        bool, typer.Option("--write-access", help="Also ask GitHub whether Gumloop can save to the branch.")
    ] = False,
    json_output: JsonOutput = False,
) -> None:
    """Show a skill source, who it is shared with and its latest import."""
    run_command(
        ctx,
        lambda client: client.skills.sources.retrieve(source_id, include_write_access=write_access or None),
        json_output,
        _show_source,
    )


@skill_sources_app.command(
    "create",
    epilog=(
        "Examples:\n"
        "  gumloop skills sources create --repository-id REPO --branch main --access organization --dry-run\n"
        "  gumloop skills sources create --repository-id REPO --branch main --access organization --commit-sha SHA"
    ),
)
def create_source(
    ctx: typer.Context,
    repository_id: Annotated[str, typer.Option("--repository-id", help="Connected repository, from repositories.")],
    branch: Annotated[str, typer.Option("--branch", help="Branch to sync from.")],
    access: Annotated[Literal["restricted", "organization"], typer.Option("--access", help="Who can use the skills.")],
    root_path: Annotated[
        str | None, typer.Option("--root-path", help="Folder that holds the skills. Omit for the repository root.")
    ] = None,
    role: Annotated[SourceRole | None, typer.Option("--role", help="Role for the organization.")] = None,
    team: Annotated[
        list[str] | None, typer.Option("--team", help="Team to share with, as team_id or team_id:role. Repeatable.")
    ] = None,
    commit_sha: Annotated[
        str | None, typer.Option("--commit-sha", help="Commit from a dry run. Refused if the branch moved since.")
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Check the location without connecting it.")] = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Connect a folder of a GitHub repository as a skill source. Run it with --dry-run first."""
    cli: CliContext = ctx.obj
    source_access: dict[str, Any] = {"access": access}
    if role is not None:
        source_access["role"] = role
    if team:
        source_access["teams"] = [_read_team_grant(value) for value in team]
    run_confirmed_command(
        ctx,
        lambda client: client.skills.sources.create(
            repository_id=repository_id,
            branch=branch,
            root_path=root_path,
            access=source_access,
            dry_run=dry_run or None,
            commit_sha=commit_sha,
            team_id=cli.effective_team_id,
        ),
        warning=f"This syncs the skills in {branch} of repository {repository_id} and shares them as chosen.",
        yes=yes or dry_run,
        json_output=json_output,
        show=_show_created,
    )


@skill_sources_app.command("delete", epilog="Example:\n  gumloop skills sources delete source_abc --skills keep")
def delete_source(
    ctx: typer.Context,
    source_id: SourceId,
    skills: Annotated[
        Literal["keep", "remove"], typer.Option("--skills", help="What happens to the skills this source synced.")
    ],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Disconnect a skill source, keeping or removing the skills it synced."""
    run_confirmed_command(
        ctx,
        lambda client: client.skills.sources.delete(source_id, skills=skills),
        warning=f"This disconnects skill source {source_id}. Its skills stop syncing and you chose to {skills} them.",
        yes=yes,
        json_output=json_output,
        show=_show_deleted,
    )


@skill_sources_app.command("skills")
def list_source_skills(
    ctx: typer.Context,
    source_id: SourceId,
    search: Search = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the skills a source syncs."""
    run_command(
        ctx,
        lambda client: client.skills.sources.list_skills(source_id, search=search, page_size=limit, cursor=cursor),
        json_output,
        show_items("id", "name", "path", "version_id", "access", "role", empty="No skills found."),
    )


@skill_sources_app.command("usage")
def source_usage(ctx: typer.Context, source_id: SourceId, json_output: JsonOutput = False) -> None:
    """Show how often a source's skills ran."""
    run_command(ctx, lambda client: client.skills.sources.get_usage(source_id), json_output, _show_usage)


@skill_sources_app.command("repositories")
def list_repositories(
    ctx: typer.Context,
    search: Search = None,
    owner: Annotated[str | None, typer.Option("--owner", help="Only repositories under this GitHub owner.")] = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List GitHub repositories that are connected or can be. Use the global --team-id for a team's."""
    cli: CliContext = ctx.obj
    run_command(
        ctx,
        lambda client: client.skills.sources.list_repositories(
            team_id=cli.effective_team_id, search=search, owner=owner, page_size=limit, cursor=cursor
        ),
        json_output,
        _show_repositories,
    )


@skill_sources_app.command(
    "connect-repository", epilog="Example:\n  gumloop skills sources connect-repository 123456 acme/skills"
)
def connect_repository(
    ctx: typer.Context,
    provider_repository_id: Annotated[int, typer.Argument(help="GitHub's numeric id, from repositories.")],
    repository: Annotated[str, typer.Argument(help="The repository as owner/name.")],
    json_output: JsonOutput = False,
) -> None:
    """Connect a GitHub repository so a skill source can use it."""
    cli: CliContext = ctx.obj
    run_command(
        ctx,
        lambda client: client.skills.sources.connect_repository(
            provider_repository_id, repository, team_id=cli.effective_team_id
        ),
        json_output,
        _show_repository,
    )


@skill_sources_app.command("branches")
def list_branches(
    ctx: typer.Context,
    repository_id: Annotated[str, typer.Argument(help="Connected repository id, from repositories.")],
    search: Search = None,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List the branches of a connected repository."""
    cli: CliContext = ctx.obj
    run_command(
        ctx,
        lambda client: client.skills.sources.list_branches(
            repository_id, team_id=cli.effective_team_id, search=search, page_size=limit, cursor=cursor
        ),
        json_output,
        _show_branches,
    )


@skill_sources_app.command("imports")
def list_imports(
    ctx: typer.Context,
    source_id: SourceId,
    limit: Limit = None,
    cursor: Cursor = None,
    json_output: JsonOutput = False,
) -> None:
    """List a source's imports, newest first."""
    run_command(
        ctx,
        lambda client: client.skills.sources.list_imports(source_id, page_size=limit, cursor=cursor),
        json_output,
        show_items("id", "status", "trigger", "commit_sha", "error_code", "created_at", empty="No imports found."),
    )


@skill_sources_app.command("import")
def get_import(
    ctx: typer.Context,
    source_id: SourceId,
    import_id: Annotated[str, typer.Argument(help="Import id.")],
    json_output: JsonOutput = False,
) -> None:
    """Show one import and its status."""
    run_command(ctx, lambda client: client.skills.sources.get_import(source_id, import_id), json_output, _show_import)


@skill_sources_app.command("start-import")
def start_import(ctx: typer.Context, source_id: SourceId, yes: Yes = False, json_output: JsonOutput = False) -> None:
    """Import a source's skills from GitHub now."""
    run_confirmed_command(
        ctx,
        lambda client: client.skills.sources.start_import(source_id),
        warning=f"This brings the skills of source {source_id} up to date with GitHub for everyone who uses them.",
        yes=yes,
        json_output=json_output,
        show=_show_import,
    )


@skill_sources_app.command("set-general-access")
def set_general_access(
    ctx: typer.Context,
    source_id: SourceId,
    access: Annotated[Literal["restricted", "organization"], typer.Argument(help="Who can use its skills.")],
    role: Annotated[SourceRole | None, typer.Option("--role", help="Role for the organization.")] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Open a source's skills to everyone in the organization, or restrict them."""
    audience = "everyone in the organization" if access == "organization" else "only the teams it names"
    run_confirmed_command(
        ctx,
        lambda client: client.skills.sources.update_general_access(source_id, access, role=role),
        warning=f"This makes the skills of source {source_id} available to {audience}.",
        yes=yes,
        json_output=json_output,
        show=_show_source,
    )


@skill_sources_app.command("teams")
def list_teams(ctx: typer.Context, source_id: SourceId, json_output: JsonOutput = False) -> None:
    """List the teams a source is shared with."""
    run_command(ctx, lambda client: client.skills.sources.list_teams(source_id), json_output, show_teams)


@skill_sources_app.command("set-team")
def set_team(
    ctx: typer.Context,
    source_id: SourceId,
    team_id: TeamId,
    role: Annotated[SourceRole, typer.Argument(help="Role for the team.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Share a source with a team, or change the team's role."""
    run_confirmed_command(
        ctx,
        lambda client: client.skills.sources.set_team(source_id, team_id, role),
        warning=f"This gives team {team_id} the {role} role on the skills of source {source_id}.",
        yes=yes,
        json_output=json_output,
        show=show_teams,
    )


@skill_sources_app.command("remove-team")
def remove_team(
    ctx: typer.Context, source_id: SourceId, team_id: TeamId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Stop sharing a source with a team."""
    run_confirmed_command(
        ctx,
        lambda client: client.skills.sources.remove_team(source_id, team_id),
        warning=f"Team {team_id} can no longer use the skills of source {source_id}.",
        yes=yes,
        json_output=json_output,
        show=show_teams,
    )


@skill_sources_app.command("share-targets")
def list_share_targets(ctx: typer.Context, source_id: SourceId, json_output: JsonOutput = False) -> None:
    """List the teams a source can be shared with."""
    run_command(
        ctx,
        lambda client: client.skills.sources.list_share_targets(source_id),
        json_output,
        show_items("id", "name", empty="No teams found.", items=lambda response: response.teams),
    )
