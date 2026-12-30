from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Annotated
from typing import Literal

import httpx
import typer

from gumloop import Gumloop
from gumloop import GumloopError
from gumloop.cli.commands._confirmation import Yes
from gumloop.cli.commands._run import JsonOutput
from gumloop.cli.commands._run import run_command
from gumloop.cli.commands._run import run_confirmed_command
from gumloop.cli.commands._table import print_items
from gumloop.cli.commands._table import print_line
from gumloop.cli.commands._table import show_fields
from gumloop.cli.commands._table import show_items
from gumloop.cli.context import CliContext
from gumloop.cli.errors import exit_with_error
from gumloop.types import SkillDetailResponse
from gumloop.types import SkillMoveResponse
from gumloop.types import SkillPromoteResponse
from gumloop.types import SkillRepositoryEditResponse
from gumloop.types import SkillUsedByResponse

skill_details_app = typer.Typer()

SkillId = Annotated[str, typer.Argument(help="Skill id.")]
TeamId = Annotated[str, typer.Argument(help="Team id.")]
SkillRole = Literal["viewer", "use_only"]
DryRun = Annotated[bool, typer.Option("--dry-run", help="Say what would change without changing it.")]

show_general_access = show_fields("access", "role", "home_team_id", "organization_id")
show_teams = show_items("id", "name", "role", empty="Not shared with a team.", items=lambda response: response.teams)


def _write_file(ctx: typer.Context, read: Callable[[Gumloop], bytes], output: Path | None) -> None:
    cli: CliContext = ctx.obj
    try:
        content = cli.call_with_refresh(read)
        if output is not None:
            output.expanduser().write_bytes(content)
    except (GumloopError, httpx.HTTPError, OSError) as error:
        exit_with_error(error)
    if output is None:
        sys.stdout.buffer.write(content)
        sys.stdout.buffer.flush()
    else:
        print_line(f"Saved {output}")


def _show_skill(response: SkillDetailResponse) -> None:
    show_fields(
        "id", "name", "description", "team_id", "version_id", "major_version", "updated_at", "read_only_reason"
    )(response.skill)
    print_line("files:")
    for file in response.skill.files:
        print_line(f"  {file}")


@skill_details_app.command("get")
def get_skill(
    ctx: typer.Context,
    skill_id: SkillId,
    version_id: Annotated[str | None, typer.Option("--version-id", help="Read this version instead.")] = None,
    json_output: JsonOutput = False,
) -> None:
    """Show a skill and the files in it."""
    run_command(ctx, lambda client: client.skills.retrieve(skill_id, version_id=version_id), json_output, _show_skill)


@skill_details_app.command("file", epilog="Example:\n  gumloop skills file skill_abc SKILL.md")
def get_skill_file(
    ctx: typer.Context,
    skill_id: SkillId,
    filename: Annotated[str, typer.Argument(help="Path of the file inside the skill.")],
    version_id: Annotated[str | None, typer.Option("--version-id", help="Read this version instead.")] = None,
    output: Annotated[Path | None, typer.Option("-o", "--output", help="File to write. Omit for stdout.")] = None,
) -> None:
    """Read one file of a skill."""
    _write_file(ctx, lambda client: client.skills.get_file(skill_id, filename, version_id=version_id), output)


def _show_used_by(response: SkillUsedByResponse) -> None:
    print_items(response.agents, ["id", "name", "uses"], empty="No agent used this skill.")
    print_line("")
    print_items(response.people, ["id", "first_name", "last_name", "email", "uses"], empty="Nobody used this skill.")


@skill_details_app.command("used-by")
def used_by(ctx: typer.Context, skill_id: SkillId, json_output: JsonOutput = False) -> None:
    """Show which agents and people used a skill."""
    run_command(ctx, lambda client: client.skills.get_used_by(skill_id), json_output, _show_used_by)


def _show_move(response: SkillMoveResponse) -> None:
    preview = response.preview
    if preview is None:
        print_line(f"Moved skill {response.skill_id}. It is now called {response.name}.")
        return
    print_line(f"Nothing changed. The move {'can' if preview.can_move else 'cannot'} go ahead.")
    show_fields(
        "new_name",
        "hidden_agents_to_detach",
        "hidden_agents_kept",
        "agents_you_cannot_edit",
        "shares_removed",
        "connectors_removed",
    )(preview)
    for title, agents in (("Would lose it", preview.agents_to_detach), ("Would keep it", preview.agents_kept)):
        if agents:
            print_line(f"{title}: {', '.join(agent.name or agent.id for agent in agents)}")


@skill_details_app.command("move")
def move_skill(
    ctx: typer.Context,
    skill_id: SkillId,
    destination_team_id: Annotated[
        str | None, typer.Option("--destination-team-id", help="Team to move the skill to.")
    ] = None,
    personal: Annotated[bool, typer.Option("--personal", help="Move the skill to your personal workspace.")] = False,
    detach_agents: Annotated[
        bool, typer.Option("--detach-agents", help="Remove the skill from agents outside the destination.")
    ] = False,
    dry_run: DryRun = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Move a skill to another team or to your personal workspace."""
    if personal == (destination_team_id is not None):
        exit_with_error(
            GumloopError("Pass exactly one of --destination-team-id or --personal."), json_output=json_output
        )
    destination = f"team {destination_team_id}" if destination_team_id else "your personal workspace"
    run_confirmed_command(
        ctx,
        lambda client: client.skills.move(
            skill_id, destination_team_id, detach_agents=detach_agents or None, dry_run=dry_run or None
        ),
        warning=f"This moves skill {skill_id} to {destination}. Agents and people outside it can lose the skill.",
        yes=yes or dry_run,
        json_output=json_output,
        show=_show_move,
    )


def _show_promotion(response: SkillPromoteResponse) -> None:
    review = response.review
    if review is None:
        print_line(f"Moved skill {response.skill_id} to GitHub in commit {response.commit_sha}.")
        return
    print_line(f"Nothing changed. The skill {'can' if review.can_promote else 'cannot'} be moved to GitHub.")
    show_fields("repository", "branch", "name_conflict", "organization_role", "agents_losing_access", "review_id")(
        review
    )
    for team in review.teams:
        print_line(f"team: {team.name} ({team.role})")


@skill_details_app.command("promote")
def promote_skill(
    ctx: typer.Context,
    skill_id: SkillId,
    source_id: Annotated[str, typer.Option("--source-id", help="GitHub source, from skills sources.")],
    destination_path: Annotated[str, typer.Option("--path", help="Folder in the repository.")],
    review_id: Annotated[
        str | None, typer.Option("--review-id", help="Id from a dry run. Refused if anything changed since.")
    ] = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Move a skill into a GitHub source. Run it with --dry-run first."""
    if dry_run == (review_id is not None):
        exit_with_error(
            GumloopError("Run with --dry-run first, then pass the --review-id it prints."), json_output=json_output
        )
    run_confirmed_command(
        ctx,
        lambda client: client.skills.promote(
            skill_id, source_id, destination_path, dry_run=dry_run or None, review_id=review_id
        ),
        warning=f"This commits skill {skill_id} to GitHub. From then on it is edited there.",
        yes=yes or dry_run,
        json_output=json_output,
        show=_show_promotion,
    )


@skill_details_app.command("general-access")
def general_access(ctx: typer.Context, skill_id: SkillId, json_output: JsonOutput = False) -> None:
    """Show whether everyone in the organization can use an organization skill."""
    run_command(ctx, lambda client: client.skills.get_general_access(skill_id), json_output, show_general_access)


@skill_details_app.command("set-general-access")
def set_general_access(
    ctx: typer.Context,
    skill_id: SkillId,
    access: Annotated[Literal["restricted", "organization"], typer.Argument(help="Who can use it.")],
    role: Annotated[SkillRole | None, typer.Option("--role", help="Role for the organization.")] = None,
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Open an organization skill to everyone in the organization, or restrict it."""
    audience = "everyone in the organization" if access == "organization" else "only the people and teams it names"
    run_confirmed_command(
        ctx,
        lambda client: client.skills.update_general_access(skill_id, access, role=role),
        warning=f"This makes skill {skill_id} available to {audience}.",
        yes=yes,
        json_output=json_output,
        show=show_general_access,
    )


@skill_details_app.command("teams")
def list_teams(ctx: typer.Context, skill_id: SkillId, json_output: JsonOutput = False) -> None:
    """List the teams an organization skill is shared with."""
    run_command(ctx, lambda client: client.skills.list_teams(skill_id), json_output, show_teams)


@skill_details_app.command("set-team")
def set_team(
    ctx: typer.Context,
    skill_id: SkillId,
    team_id: TeamId,
    role: Annotated[SkillRole, typer.Argument(help="Role for the team.")],
    yes: Yes = False,
    json_output: JsonOutput = False,
) -> None:
    """Share an organization skill with a team, or change the team's role."""
    run_confirmed_command(
        ctx,
        lambda client: client.skills.set_team(skill_id, team_id, role),
        warning=f"This gives team {team_id} the {role} role on skill {skill_id}.",
        yes=yes,
        json_output=json_output,
        show=show_teams,
    )


@skill_details_app.command("remove-team")
def remove_team(
    ctx: typer.Context, skill_id: SkillId, team_id: TeamId, yes: Yes = False, json_output: JsonOutput = False
) -> None:
    """Stop sharing an organization skill with a team."""
    run_confirmed_command(
        ctx,
        lambda client: client.skills.remove_team(skill_id, team_id),
        warning=f"Team {team_id} can no longer use skill {skill_id}.",
        yes=yes,
        json_output=json_output,
        show=show_teams,
    )


@skill_details_app.command("share-targets")
def list_share_targets(ctx: typer.Context, skill_id: SkillId, json_output: JsonOutput = False) -> None:
    """List the teams an organization skill can be shared with."""
    run_command(
        ctx,
        lambda client: client.skills.list_share_targets(skill_id),
        json_output,
        show_items("id", "name", empty="No teams found.", items=lambda response: response.teams),
    )


def _show_repository_edit(response: SkillRepositoryEditResponse) -> None:
    show_fields("skill_id", "source_id", "branch", "root_path", "path", "commit_sha", "content_hash", "version_id")(
        response
    )
    save = response.direct_save
    print_line(f"direct save: {save.status}{f' ({save.reason})' if save.reason else ''}")
    print_items(response.files, ["path", "blob_sha", "editable", "shared_target"], empty="No files found.")


@skill_details_app.command("repository-edit")
def repository_edit(ctx: typer.Context, skill_id: SkillId, json_output: JsonOutput = False) -> None:
    """Show where a synced skill lives in GitHub, its files there and whether Gumloop can save to it."""
    run_command(ctx, lambda client: client.skills.get_repository_edit(skill_id), json_output, _show_repository_edit)


@skill_details_app.command(
    "repository-file", epilog="Example:\n  gumloop skills repository-file skill_abc SKILL.md --commit-sha SHA"
)
def repository_file(
    ctx: typer.Context,
    skill_id: SkillId,
    filename: Annotated[str, typer.Argument(help="Path of the file inside the skill.")],
    commit_sha: Annotated[str, typer.Option("--commit-sha", help="Commit to read, from repository-edit.")],
    output: Annotated[Path | None, typer.Option("-o", "--output", help="File to write. Omit for stdout.")] = None,
) -> None:
    """Read one file of a synced skill as it is in GitHub at a commit."""
    _write_file(
        ctx, lambda client: client.skills.get_repository_edit_file(skill_id, filename, commit_sha=commit_sha), output
    )
