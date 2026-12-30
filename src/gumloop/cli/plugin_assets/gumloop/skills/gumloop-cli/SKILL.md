---
name: gumloop-cli
description: "Use when the user mentions Gumloop or a task involves running or inspecting a Gumloop agent, starting or continuing an agent session, calling an integration tool (Gmail, Slack, Linear, etc.) through Gumloop MCP, searching Company Brain knowledge, managing Gumloop skills or artifacts, or sending chat completions through Gumloop. Covers setup, authentication, and the full gumloop CLI command surface."
---

# Gumloop CLI

`gumloop` is the command line for Gumloop. Every subcommand supports `--help` (`-h`) and almost all support `--json` for machine-readable output.

## Setup

1. Check whether the CLI is installed:

```bash
gumloop --version
```

2. If missing, install it (macOS, Linux, or WSL only — never native Windows):

```bash
curl -fsSL https://gumloop.com/cli/install.sh | sh
```

The installer is self-contained under `~/.gumloop`, ships its own Python, and needs no sudo.

3. Verify authentication by running any read command:

```bash
gumloop agents list
```

If it fails with an authentication error:

- **Interactive machine**: ask the user to run `gumloop login` (OAuth browser flow, stores tokens in the OS keychain).
- **Headless/CI**: set both `GUMLOOP_API_KEY` and `GUMLOOP_USER_ID` environment variables. The user generates the API key at https://www.gumloop.com/personal/connectors (Pro plan or above) and finds their user ID at https://www.gumloop.com/settings/profile/general. Never print or log the API key.

## Rules

- Always pass `--json` when you parse output; the default human tables are not stable.
- Discover instead of guessing: list live data (`gumloop agents list`, `gumloop mcp list`) rather than assuming IDs or tool names exist.
- Run `gumloop <command> --help` before using an unfamiliar command; do not invent flags.
- Scope to a workspace with `--team-id` (or `GUMLOOP_TEAM_ID`) when the user works in a team.

## Commands

| Command | What it does |
| --- | --- |
| `gumloop login` / `logout` | Manage stored credentials |
| `gumloop agents list\|get\|versions\|export\|create\|update\|delete` | Manage agents and export agent versions. `delete` and `update --inactive` remove the agent: see Gotchas |
| `gumloop agents deploy\|clone\|move\|archive\|unarchive` | Go back to an earlier version, copy, move or archive an agent |
| `gumloop agents pull\|diff\|push\|test\|restore` | Keep an agent in a folder: edit its files, make them live, test them, go back |
| `gumloop agents performance\|activity\|reflections\|credits` | See how an agent is doing, what it cost, its tool calls and suggested fixes |
| `gumloop agents access\|set-access\|channels\|create-app-rule` | See and change who and what can reach an agent |
| `gumloop agents triggers shared\|subscribe\|invites\|invite` | Use a trigger someone shares, or invite people to one |
| `gumloop agents triggers run\|share\|unshare\|copies` | Run a trigger now, or share your own |
| `gumloop agents connections\|env\|registry\|reports\|service-account\|session-visibility\|user-settings` | See and change how an agent is set up |
| `gumloop agents slack-bots` | Create and install an agent's own Slack bot; connect it with `agents channels set <agent_id> slack_bot <bot_id>` |
| `gumloop agents pulse` | Gumball's brief, updates and suggested actions |
| `gumloop agents wiki query\|delete-fact` | Read or delete what an agent has learned |
| `gumloop models list\|route` | List available models; ask Gumloop Chew which of your models should run a task |
| `gumloop decisions create` | Ask structured decision questions using model, state, and questions JSON |
| `gumloop sessions create\|get\|list\|messages\|send\|cancel\|archive` | Run conversations with an agent, and see what each cost |
| `gumloop sessions subagents\|artifacts\|evaluation\|tag\|delete` | See what a session started, made and scored, or delete it |
| `gumloop chat completions create` | Chat completion against any supported model |
| `gumloop mcp list\|get\|tools\|call` | Explore connected MCP servers and execute their tools |
| `gumloop brain search` | Hybrid search across the org's indexed knowledge (Pro+) |
| `gumloop skills list\|create\|update\|delete\|download\|versions\|deploy\|archive` | Manage agent skill files and their versions |
| `gumloop skills get\|file\|used-by\|move\|promote\|general-access\|teams` | Read a skill, move it, or change which teams and organization can use it |
| `gumloop skills sources` / `skills repository-edit\|repository-file` | Connect, import, share and disconnect the GitHub sources skills are synced from |
| `gumloop folders list`, `gumloop organizations agents` | Find folders, and every agent in an organization |
| `gumloop organizations insights\|credit-usage\|agent-defaults\|agent-resources\|agent-registry\|skills\|session-privacy\|reports` | Read an organization's numbers and manage its settings |
| `gumloop requests list\|get\|create\|decide\|resend` | Read, send and answer requests, such as asks for access |
| `gumloop notifications subscriptions\|unsubscribe`, `gumloop archived-items list` | See the reports sent to you, and what was archived |
| `gumloop artifacts list\|download` | Fetch files produced by agents |
| `gumloop sync` | Install the org's managed skills onto this machine |
| `gumloop update` | Update the CLI itself |

Every command and its flags: read [references/all-commands.md](references/all-commands.md). Notes on the common ones: read [references/commands.md](references/commands.md).

## Common workflows

### Run an agent

```bash
gumloop agents list --json                                   # find the agent id
gumloop sessions create agent_abc --input "..." --json       # start; note the session id
gumloop sessions send session_abc --input "follow-up" --json
```

Long prompts: pipe them in with `--input-stdin -` instead of escaping.

### Change an agent from a folder

```bash
gumloop agents pull agent_abc ekko     # prompt.md, agent.json, triggers.json, rules.json, tests.json, skills/
gumloop agents diff ekko               # what changed here, and what changed live
gumloop agents push ekko               # saves the files to the live agent right away
gumloop agents test ekko               # runs tests.json on the live agent; sessions are real
gumloop agents restore VERSION_ID ekko # goes back, skills included
```

A test in `tests.json` looks like `{"name":"Uses the reminder","input":"Remind me at 9","expect":"It sets the built-in reminder.","credits_under":300,"runs":3}`. "Could not judge" is not a pass. `test` runs on the live agent and is refused until the folder is pushed. If `push` is refused because the live agent or a skill changed, `pull` first. Never edit `.gumloop/`.

### Call an integration tool (Gmail, Slack, Linear, ...)

```bash
gumloop mcp list --json                        # servers connected to this account
gumloop mcp tools gmail --json                 # tool names + schemas for one server
gumloop mcp call gmail list_emails --args-json '{"max_results": 5}' --json
```

Pass the tool's `name` (not `tool_call_id`) to `mcp call`. If a server's status is not `connected`, give the user its `auth_url` to finish connecting — you cannot complete that step yourself.

### Search company knowledge

```bash
gumloop brain search "onboarding process" --limit 5 --json
```

### One-off model call

```bash
gumloop chat completions create "prompt" -m claude-sonnet-4-5 --json
```

Structured output: `--schema-file schema.json`. Stdin input: `--message-stdin -`.

## Gotchas

- `gumloop agents delete` and `gumloop agents update --inactive` (or `is_active: false` in request JSON) both **remove** the agent (later `get`/`update` return 404). Neither can be undone from the CLI; only Gumloop support can restore the agent. `--inactive` is not a pause, and `--is-active` cannot bring the agent back. To stop autonomous runs, turn off the agent's triggers instead: `gumloop agents triggers update <agent_id> <trigger_id> --args-json '{"enabled":false}'`, or in the app.
- Both commands ask a yes/no question in a terminal. With `--json` or without a terminal they are refused unless `--yes` is passed. Pass `--yes` only after the person has confirmed, for that specific agent, that they want it removed. Never add `--yes` on your own to get past the refusal: show the person which agent will be removed and ask first.
- Every other command that deletes something is refused the same way and follows the same rule for `--yes`: `agents triggers delete`, `agents delete-app-rule`, `artifacts delete`, `brain sources delete`, `brain files delete`, `browser profiles delete`, `evaluations delete`, `sessions queue delete`, `skills delete` and, when this computer is linked, `browser proxy unlink`.
- Commands that make something live, share it or move it follow the same rule for `--yes`: `agents deploy`, `agents move`, `agents set-access`, `agents reflections approve`, `agents triggers invite`, `skills deploy`, `agents test`, `agents push`, `agents restore`, the `agents channels` commands that change a channel, and every other command listed with `[--yes]` in all-commands.md. `--yes` also accepts a server warning about what else changes, and prints it to stderr. Archive commands ask only when the server warns; with `--json` and no `--yes` they exit 1 with code `confirmation_required` and the warning in `details.review`.
- `agents update`, `skills update` and `agents push` change what is live right away, for everyone. To try a change first, copy the agent with `agents clone` and test the copy. To undo one, go back with `agents deploy <agent_id> <version_id>`. `sessions create --version-id` runs one session on an earlier version.
- When `sessions create` loses the reply, it prints a session ID. Check that session before trying again, and pass the same `--session-id` if you do.
- `agents performance` lists parts you may not see under `hidden`. Say they are hidden, never that there are none.
- `gumloop skills update` is a full replace, not a merge — pass every file the skill should keep.
- `sessions create`/`send` return right away and the agent can keep running. Add `--stream` to follow the reply; with `--json` it prints one event per line.
- Company Brain requires the Pro plan and consumes credits per search.
- On headless Linux without a keychain, `gumloop login` refuses to run; use the environment variables above.


## Connected account selection

Use `gumloop mcp accounts <server> --json` to list available account IDs, then `gumloop mcp call <server> <tool> --account <id> --args-json '{...}'` to select one. IDs are stable credential IDs; labels are display-only. Account choice requires backend authorization and, for sandbox tokens, an account grant for that tool. Python supports `client.mcp.list_accounts(server_id)` and `client.mcp.execute(server_id, tool_name, arguments, account="id")`, including async clients and per-item `account` in `execute_many`. Account-selected calls use the backend HTTP API and require `GUMLOOP_ACCESS_TOKEN`; calls without an account retain direct guMCP transport when configured. Computer code must pass account IDs as literal strings so approval can bind them.
