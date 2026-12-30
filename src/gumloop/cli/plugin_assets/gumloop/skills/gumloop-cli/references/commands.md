# Gumloop CLI command reference

Notes on the common commands. [all-commands.md](all-commands.md) lists every one. `gumloop <command> --help` is always authoritative. Global flags on every command: `--team-id` (`GUMLOOP_TEAM_ID`), `--base-url` (`GUMLOOP_BASE_URL`), `--version`/`-V`, `--help`/`-h`.

## Authentication

```bash
gumloop login                          # interactive: pick OAuth (browser) or API key
gumloop login --method oauth           # OAuth; add --no-browser to print the URL instead
gumloop login --api-key gum_xxx --user-id user_abc
echo "$GUMLOOP_API_KEY" | gumloop login --api-key - --user-id user_abc   # keep key out of history
gumloop logout                         # clears keychain entries, revokes OAuth refresh token, unlinks this computer
```

Environment variables (override stored credentials for one invocation; ideal for CI):

| Variable | Purpose |
| --- | --- |
| `GUMLOOP_ACCESS_TOKEN` | OAuth access token; wins over everything else |
| `GUMLOOP_API_KEY` | Personal API key; used when no access token is set |
| `GUMLOOP_USER_ID` | Required alongside `GUMLOOP_API_KEY` |
| `GUMLOOP_TEAM_ID` | Default team scope |
| `GUMLOOP_BASE_URL` | API base URL override (staging/self-hosted) |

## Agents

```bash
gumloop agents list [--search q] [--limit n] [--cursor c] [--json]
gumloop agents get <agent_id> [--json]
gumloop agents versions <agent_id> [--state live|draft] [--limit n] [--cursor c] [--json]
gumloop agents export <agent_id> <version_id> [-o file.json]
gumloop agents create --name NAME --model MODEL [--description d]
    [--system-prompt s | --system-prompt-file f]
    [--tools-json '[...]' | --tools-file f] [--incognito] [--json]
gumloop agents update <agent_id> [same flags as create] [--is-active | --inactive] [--incognito | --no-incognito]
    [--folder-id id | --no-folder] [--yes]
gumloop agents delete <agent_id> [--yes] [--json]
gumloop agents draft <agent_id> [--name n] [--model m] [--description d] [--system-prompt s | --system-prompt-file f]
    [--args-json '{...}' | --args-file f | --args -] [--version n] [--json]
gumloop agents deploy <agent_id> <version_id> [--version n] [--yes] [--json]
gumloop agents clone <agent_id> [--destination-team-id id] [--json]
gumloop agents move <agent_id> (--destination-team-id id | --personal) [--yes] [--json]
gumloop agents archive|unarchive <agent_id> [--yes] [--json]
gumloop agents bulk-archive|bulk-unarchive <agent_id>... [--yes] [--json]
gumloop agents performance <agent_id> [--from date] [--to date] [--by triggers,models,...]
    [--interval 15m|hour|day|week|month] [--json]
gumloop agents activity <agent_id> [--server id] [--tool name] [--from date] [--to date] [--limit n] [--cursor c] [--json]
gumloop agents access <agent_id> [--json]
gumloop agents set-access <agent_id> [same flags as sessions set-access] [--yes] [--json]
gumloop agents credits get|remove-limit <agent_id> [--json]
gumloop agents credits set-limit <agent_id> <credits> [--json]
gumloop agents credits set-source <agent_id> user|organization [--json]
gumloop agents reflections list <agent_id> [--status pending,...] [--limit n] [--cursor c] [--json]
gumloop agents reflections get|reject <agent_id> <reflection_id> [--json]
gumloop agents reflections approve <agent_id> <reflection_id> [--delegate] [--yes] [--json]
gumloop agents app-rules <agent_id> [--json]
gumloop agents create-app-rule <agent_id> --args-json '{...}' [--json]
gumloop agents update-app-rule <agent_id> <rule_id> --args-json '{...}' [--json]
gumloop agents delete-app-rule <agent_id> <rule_id> [--yes] [--json]
gumloop agents channels list <agent_id> [--limit n] [--cursor c] [--json]
gumloop agents channels set-email|set-hosting <agent_id> [--alias a] [--yes] [--json]
gumloop agents channels set-imessage|remove-email|remove-hosting|remove-imessage <agent_id> [--yes] [--json]
gumloop agents channels add-slack <agent_id> <channel_id> [--account-id id] [--account-team-id id] [--yes] [--json]
gumloop agents channels add-teams <agent_id> <channel_id> [--json]
gumloop agents channels remove-slack|remove-teams <agent_id> <channel_id> [--yes] [--json]
gumloop agents triggers shared <agent_id> [--limit n] [--cursor c] [--json]
gumloop agents triggers subscribe <agent_id> <trigger_id> [--args-json '{...}'] [--json]
gumloop agents triggers invites <agent_id> <trigger_id> [--limit n] [--cursor c] [--json]
gumloop agents triggers invite <agent_id> <trigger_id> <email>... [--note text] [--yes] [--json]
gumloop agents triggers withdraw-invite|resend-invite <agent_id> <trigger_id> <invite_id> [--json]
```

`agents draft` takes skills and Brain sources through JSON: `{"skills":[{"skill_id":"skill_1","operation":"attach","version_id":"version_9"}]}`. Leave out `version_id` to use the skill's live version. `--version` is the agent's version you last read, from `agents get --json`; the call is refused if the agent changed since.

### An agent in a folder

```bash
gumloop agents pull [agent_id] [folder] [--merged | --force] [--json]
gumloop agents diff [folder] [--json]
gumloop agents test [folder] [--timeout seconds] [--fresh] [--yes] [--json]
gumloop agents push [folder] [--yes] [--json]
gumloop agents restore <version_id> [folder] [--force] [--yes] [--json]
```

- `pull` writes `prompt.md`, `agent.json`, `triggers.json`, `rules.json`, `tests.json` and `skills/<name>/`. Run it again in the folder to refresh it. If a file changed both here and live, nothing is written and the live copy goes to `.gumloop/live`: merge it into your file and pull with `--merged`, or drop your changes with `--force`.
- Accounts, secrets and webhook addresses are never written to the folder. When a tool uses a chosen account, the `tools` list cannot be pushed from the folder; use `agents attach-mcp-server`.
- `test` starts real sessions. If a reply is lost, run it again: it reads the session it started and never starts a second one. `--fresh` starts new ones. It exits 1 unless every run passes.
- `push` makes the tested draft live, then updates triggers and rules. It is refused if someone changed the live agent since the pull. A trigger, rule or file missing from the folder is reported and stays live. New triggers, rules and skills are reported, not created.
- `restore` brings back a version's prompt, settings, tools and list of skills. It also puts back the text each skill had when this folder last saw that version live, and that changes the skill for every agent that uses it. A skill the folder has no record of keeps its text, and the command says so. Triggers and rules stay as they are.

`agents performance` splits with `--by`: `triggers`, `models`, `members`, `sources`, `slack_channels`, `use_cases`, `outcomes`, `connectors`, `skills`, `knowledge_sources`, `subagents`, `artifacts`, `changes`. Dates are UTC days and default to the last 30. Parts you may not see are listed under `hidden`.

`agents triggers create|update` JSON also takes `model_name` and `reasoning_effort`; on update, `null` goes back to the agent's own. `{"account":"account_id"}` changes the account a trigger uses, alone or with `enabled`.

`--model` accepts `auto` or a slug like `anthropic/claude-sonnet-4`. To learn the tool-config shape, run `gumloop agents get <id> --json` on an existing agent and copy its `tools` array.

`agents delete` and `agents update --inactive` (or `is_active: false` in `--args-json`, `--args-file` or `--args -`) both remove the agent. Neither can be undone from the CLI; only Gumloop support can restore the agent. `--inactive` is not a pause, and `--is-active` cannot bring the agent back; to pause an agent, turn off its triggers with `gumloop agents triggers update <agent_id> <trigger_id> --args-json '{"enabled":false}'`. In a terminal both commands ask a yes/no question whose default answer is no, and answering no sends nothing. With `--json` or without a terminal (a script, CI, piped input or output) they exit 1 and send nothing unless `--yes` (`-y`) is passed. Pass `--yes` only after the person has confirmed they want that agent removed.

`--incognito` makes every session on the agent incognito (nothing is saved); it needs the Incognito agents role permission (separate from Incognito tasks), and on `create` a refusal leaves no agent behind. Read the reply from `session.response` and `session.response_files`.

## Models

```bash
gumloop models list [--json]
gumloop models route "task text" [--model id]... [--agent-name n] [--agent-description d]
    [--system-prompt s | --system-prompt-file f] [--json]
cat task.txt | gumloop models route --input-stdin - --model gpt-5.6-luna --model claude-opus-5
```

`models route` asks Gumloop Chew which of your candidate models should run a task and returns the pick, its lane, ACL-filtered fallbacks, and every candidate's status. It is decision-only: nothing runs. Omit `--model` to route across the full Chew catalog. Each call bills one small classifier completion.

## Decisions

```bash
gumloop decisions create (--args-json '{...}' | --args-file decision.json | --args -) [--json]
cat decision.json | gumloop decisions create --args - --json
```

The JSON object uses the SDK decision request shape: `model`, `state`, and `questions`. For example, `{"model":"typesafe/jev-1.14","state":{"message":"The screen is blank"},"questions":{"is_bug":{"type":"noul","instructions":"Is this a software defect?"}}}`. Use the decision endpoint's supported model ID; model discovery can report a different identifier. Human output includes the model and each named answer; `--json` includes the complete response and usage. With OAuth or a personal API key, select workspace policy and billing with the global `--team-id` flag or `GUMLOOP_TEAM_ID`.

## Sessions

```bash
gumloop sessions create <agent_id> [--input text | --input-stdin -] [--session-id id] [--name name] [--incognito]
    [--version-id id] [--model m] [--effort e] [--fallback-model m]... [--stream] [--json]
gumloop sessions list <agent_id> [--search text] [--state s] [--type t] [--sort order] [--limit n] [--json]
gumloop sessions get <session_id> [--json]          # --json returns the full transcript; prints the credit split
gumloop sessions messages <session_id> [--limit n] [--cursor c] [--json]   # pages a long session
gumloop sessions archive|unarchive <session_id> [--yes] [--json]
gumloop sessions bulk-archive|bulk-unarchive <session_id>... [--yes] [--json]
gumloop sessions send <session_id> [--input text | --input-stdin -] [--json]
gumloop sessions rename <session_id> <name>
gumloop sessions cancel <session_id>
gumloop sessions access <session_id> [--json]
gumloop sessions set-access <session_id>
    [--share email:role]... [--remove email]...
    [--share-team team_id:role]... [--remove-team team_id]...
    [--organization role|none] [--link none|anyone|password] [--link-role role] [--json]
```

`--name` sets the name shown in the sidebar; without it the session keeps the agent's name until renamed. `list --search` matches session names (and message content), so named sessions are findable by name.

## Chat completions

```bash
gumloop chat completions create "prompt" -m MODEL
    [-s "system msg"]... [--message-stdin -]
    [--max-completion-tokens n] [--temperature t]
    [--modality image --modality text]
    [--schema-file f.json] [--schema-name name]
    [--stream | --no-stream] [--json]
```

Streams to TTYs by default, buffers when piped. `--stream --json` emits ndjson (one chunk per line).

## MCP servers

```bash
gumloop mcp list [--json]                       # SERVER_ID, STATUS, TOOLS, AUTH_URL
gumloop mcp get <server_id> [--json]
gumloop mcp tools <server_id> [--json]          # includes input schemas with --json
gumloop mcp call <server_id> <tool_name>
    (--args-json '{...}' | --args-file f.json | --args -)
    [--ref tag] [--json]
gumloop mcp resources <server_id> [--json]
gumloop mcp resource <server_id> --uri URI [--json]
gumloop mcp prompts <server_id> [--json]
gumloop mcp prompt <server_id> <prompt_name> [--json]
```

## Company Brain

```bash
gumloop brain search "query" [--limit 1-50] [--source notion]... [--json]
```

Sources: `notion`, `google_drive`, `slack`, `github`, `confluence`, `direct_file_uploads`, `gumloop_artifacts`.

## Skills

```bash
gumloop skills list [--search q] [--server id] [--limit n] [--cursor c] [--json]
gumloop skills create <file>... [--json]
gumloop skills update <skill_id> <file>... [--json]        # full replace of all files
gumloop skills delete <skill_id> [--yes] [--json]          # refused with --json or without a terminal unless --yes
gumloop skills versions <skill_id> [--state live|draft] [--limit n] [--cursor c] [--json]
gumloop skills version <skill_id> <version_id> [--json]
gumloop skills draft <skill_id> <file>... [--json]         # every file the draft should have
gumloop skills deploy <skill_id> <version_id> [--yes] [--json]
gumloop skills archive|unarchive <skill_id> [--yes] [--json]
gumloop skills bulk-archive|bulk-unarchive <skill_id>... [--yes] [--json]
gumloop skills download <skill_id> [-o path|-] [--version-id v] [--json]
gumloop skills access <skill_id> [--json]
gumloop skills set-access <skill_id>
    [--share email:role]... [--remove email]...
    [--share-team team_id:role]... [--remove-team team_id]...
    [--organization role|none] [--link none|anyone|password] [--link-role role] [--json]
```

## Artifacts

```bash
gumloop artifacts list <agent_id> [--session id] [--limit n] [--cursor c] [--json]
gumloop artifacts download <artifact_id> [-o path|-] [--version-id v] [--json]
gumloop artifacts access <artifact_id> [--json]
gumloop artifacts set-access <artifact_id>
    [--share email:role]... [--remove email]...
    [--share-team team_id:role]... [--remove-team team_id]...
    [--organization role|none] [--link none|anyone|password] [--link-role role]
    [--password-stdin] [--json]
```

`artifacts set-access --password-stdin` reads the link password from stdin and sets it before the access change. `--link password` only works after a password is stored.

## Skill sync

```bash
gumloop sync                          # enroll persistent sync (macOS) of org-managed skills
gumloop sync --once --non-interactive # one-shot sync; requires GUMLOOP_API_KEY + GUMLOOP_USER_ID
```

## Personal proxy

```bash
gumloop browser proxy link          # automatically runs in the background on startup
gumloop browser proxy link --foreground  # stays connected from this terminal until Ctrl-C
gumloop browser proxy status [-v] [--json]
gumloop browser proxy unlink [--yes]
```

macOS and Linux only. Needs a stored `gumloop login`; logging out unlinks this computer.

## Maintenance

```bash
gumloop update                        # update the CLI in place
gumloop plugin install gumloop        # install this skill into detected agent skill directories
```


## Connected account selection

Use `gumloop mcp accounts <server> --json` to list available account IDs, then `gumloop mcp call <server> <tool> --account <id> --args-json '{...}'` to select one. IDs are stable credential IDs; labels are display-only. Account choice requires backend authorization and, for sandbox tokens, an account grant for that tool. Python supports `client.mcp.list_accounts(server_id)` and `client.mcp.execute(server_id, tool_name, arguments, account="id")`, including async clients and per-item `account` in `execute_many`. Account-selected calls use the backend HTTP API and require `GUMLOOP_ACCESS_TOKEN`; calls without an account retain direct guMCP transport when configured. Computer code must pass account IDs as literal strings so approval can bind them.
