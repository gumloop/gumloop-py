# Client capabilities

`Gumloop` and `AsyncGumloop` expose service resources with equivalent request fields. Await async methods and use `async for` on streams. Managed skill sync is the exception: `client.sync` exists only on `Gumloop`.

The CLI uses these same resources. Run `gumloop <group> <command> --help` for the command's accepted fields, and use `--json` when consuming its output from a script.

The feature parity audit adds client adapters over existing APIs and selected backend additions. New backend-dependent methods require the corresponding server deployment; installing the client alone does not make them available. Team administration, membership controls, custom roles, credit caps for roles and usage tiers, and organization exports remain main-platform features. Team and organization discovery, organization numbers and the organization settings listed below are available.

| Capability | Python resource | CLI entry point |
| --- | --- | --- |
| Agent configuration, attachments, subagents, abilities, evaluations | `client.agents` | `gumloop agents` |
| Agent versions: list them, go back to one | `client.agents.list_versions`, `get_version`, `deploy_version` | `gumloop agents versions`, `deploy` |
| Keep an agent in a folder: pull, compare, push, test, go back | Built on the client methods | `gumloop agents pull`, `diff`, `test`, `push`, `restore` |
| Copy, move, file and archive agents | `client.agents.clone`, `move`, `update(folder_id=...)`, `archive`, `unarchive`, `bulk_archive`, `bulk_unarchive` | `gumloop agents clone`, `move`, `update --folder-id`, `archive`, `unarchive`, `bulk-archive`, `bulk-unarchive` |
| Agent performance and tool activity | `client.agents.get_performance`, `list_activity` | `gumloop agents performance`, `activity` |
| Who can use an agent | `client.agents.get_access`, `update_access` | `gumloop agents access`, `set-access` |
| Agent credit source and monthly limit | `client.agents.get_credits`, `set_credit_limit`, `remove_credit_limit`, `set_credit_source` | `gumloop agents credits` |
| Agent Reflections | `client.agents` reflection methods | `gumloop agents reflections` |
| Agent app rules | `client.agents.list_app_rules`, `create_app_rule`, `update_app_rule`, `delete_app_rule` | `gumloop agents app-rules`, `create-app-rule`, `update-app-rule`, `delete-app-rule` |
| Agent channels: email, hosted page, iMessage, Slack, Slack bot, Teams | `client.agents.list_channels`, `set_channel`, `remove_channel` with an `AgentChannelKind`, and the Slack and Teams channel methods | `gumloop agents channels list`, `set`, `remove` |
| Shared triggers and their invites | `client.agents.list_shared_triggers`, `subscribe_to_trigger` and trigger invite methods | `gumloop agents triggers shared`, `subscribe`, `invites`, `invite`, `withdraw-invite`, `resend-invite` |
| Run a trigger now, share it, see its copies | `client.agents.run_trigger`, `get_trigger_sharing`, `share_trigger`, `unshare_trigger`, `list_trigger_copies` | `gumloop agents triggers run`, `sharing`, `share`, `unshare`, `copies` |
| Agent setup: connections, environment variables, registry, scheduled reports, service accounts, who sees sessions, ownership, personal settings | `client.agents` setup methods | `gumloop agents connections`, `env`, `registry`, `reports`, `service-account`, `session-visibility`, `claim-ownership`, `user-settings` |
| Create and install an agent's own Slack bots | `client.agents` Slack bot methods | `gumloop agents slack-bots` |
| What an agent has learned | `client.agents.query_wiki`, `delete_wiki_fact` | `gumloop agents wiki` |
| Gumball Pulse and its briefs | `client.agents.pulse` | `gumloop agents pulse` |
| The values an agent's settings can take | `client.agents.get_setting_options` | `gumloop agents setting-options` |
| Reflection and session counts | `client.agents.get_reflection_stats`, `client.sessions.get_histogram`, `get_stats` | `gumloop agents reflections stats`, `gumloop sessions histogram`, `stats` |
| Requests: the ones waiting on you, the ones you sent, sending and answering | `client.requests` | `gumloop requests` |
| Reports sent to you, and stopping one | `client.notifications` | `gumloop notifications` |
| Archived agents, skills, files, sessions and databases | `client.archived_items.list`, `client.organizations.list_archived_items` | `gumloop archived-items list`, `gumloop organizations archived-items` |
| Skill versions and archive | `client.skills` version and archive methods | `gumloop skills versions`, `version`, `deploy`, `archive`, `unarchive` |
| Skill details, files, use, moves, promotion and organization access | `client.skills` detail and organization methods | `gumloop skills get`, `file`, `used-by`, `move`, `promote`, `general-access`, `teams`, `share-targets` |
| Skills synced from GitHub: sources, repositories, imports, sharing, and a synced skill's files in the repository | `client.skills.sources`, `client.skills.get_repository_edit`, `get_repository_edit_file` | `gumloop skills sources`, `gumloop skills repository-edit`, `repository-file` |
| Session archive and paged messages | `client.sessions` archive methods, `client.sessions.list_messages` | `gumloop sessions archive`, `unarchive`, `messages` |
| Session subagents, artifacts, evaluation, tags and delete | `client.sessions.list_subagents`, `list_artifacts`, `get_evaluation`, `update_evaluation_tags`, `delete` | `gumloop sessions subagents`, `artifacts`, `evaluation`, `tag`, `delete` |
| Agent conversations and resumable event streams | `client.sessions` | `gumloop sessions` |
| Session-file inputs | `client.sessions.upload_file` and message attachments | `gumloop sessions upload`, `send --file` |
| Pending tool approvals and human input | `client.sessions.resolve_approvals` | `gumloop sessions approvals` |
| Busy-session message queue | `client.sessions` queue methods | `gumloop sessions queue` |
| Independent text and image inference | `client.chat.completions` | `gumloop chat completions create` |
| Structured decisions | `client.decisions.create` | `gumloop decisions create` |
| Model discovery and task routing | `client.models` | `gumloop models` |
| Connector tools, resources, prompts, and account discovery | `client.mcp` | `gumloop mcp` |
| Personal wiki cards | `client.wiki.query` | `gumloop wiki query` |
| Company Brain search and uploaded-file sources | `client.brain` | `gumloop brain` |
| Generated file metadata, downloads, rename, delete, versions, and sharing | `client.artifacts` | `gumloop artifacts` |
| Personal browser profile CRUD and existing listing/cookie import | `client.browser_profiles` | `gumloop browser` |
| Linking this computer for agents' browser traffic | `client.custom_proxies` (list, register, set default and delete) | `gumloop browser proxy` |
| Connected Brain source inspection, sync history, issues, indexed children, and sync requests | `client.brain` | `gumloop brain sources` |
| Integration trigger catalog, account selection/configuration, and run history | `client.agents` trigger methods | `gumloop agents triggers` |
| Organization numbers: one method reads any insights view, named by `OrganizationInsightsView` | `client.organizations.get_insights`, `list_agent_credit_usage` | `gumloop organizations insights`, `credit-usage` |
| Organization settings: agent defaults, resources every agent gets, agent registry, Slack and Microsoft access, organization skills, session privacy, scheduled reports, evaluation targets | `client.organizations` | `gumloop organizations agent-defaults`, `agent-resources`, `agent-registry`, `provider-tenants`, `channel-access`, `skills`, `session-privacy`, `reports`, `evaluation-members`, `evaluation-agents`, `evaluation-builder-sessions`, `set-gumball-name` |
| Team, organization and folder discovery | `client.teams.list`, `client.organizations.list`, `client.organizations.list_agents`, `client.folders.list` | `gumloop teams list`, `gumloop organizations list`, `gumloop organizations agents`, `gumloop folders list` |
| WebRTC voice sessions | `client.voice.start`, `client.voice.retrieve`, `client.voice.end` | Python SDK only |
| Database queries, bulk inserts, file uploads and file links | `client.databases.query`, `client.databases.insert`, `client.databases.upload_file`, `client.databases.files` | Python SDK only |
| An artifact's saved queries and file links, from that artifact's scripts | `client.saved_queries.query`, `client.saved_queries.write`, `client.saved_queries.files` | Python SDK only |
| Managed coding-agent skills | `client.sync` (synchronous only) | `gumloop sync` |
| Bundled coding-agent instructions | Local CLI installation | `gumloop plugin install` |

## Credentials and scope

An available client method does not mean every credential type can call it. Endpoint permissions, sharing grants, account policy, plan, and model availability are enforced by the backend.

Session execution, voice sessions, session-file uploads, queues, approvals, decisions, personal wiki, and browser endpoints use OAuth or a personal API key. Team keys are supported only by endpoints that explicitly accept them, and a team key acts as the team: a member's user ID sent with it is a label only and authorizes none of that member's access or personal connector accounts.

Requests, notifications, Gumball Pulse and the organization routes take OAuth or a personal API key; scoped keys and team keys are refused. The organization routes also need the matching organization permission, and answer 403 `organization_permission_required` without it.

Voice sessions accept developer OAuth tokens (`gumloop_api.sessions` or `gumloop_api`) and personal API keys (plain with `user_id`, or scoped with `agents.run`); team API keys and sandbox tokens are not supported. Personal browser CRUD explicitly uses personal scope independently of the client-wide team selection. Existing browser listing and cookie import retain their own team-selection options.

Personal API keys use `api_key` plus `user_id`. OAuth uses `access_token`. SDK environment fallback reads `GUMLOOP_ACCESS_TOKEN`, `GUMLOOP_USER_ID`, and `GUMLOOP_TEAM_ID`; `GUMLOOP_API_KEY` is a CLI variable. For an alternate backend, set both `base_url` and `stream_base_url` explicitly rather than assuming they share a host.

Connector discovery lists available tools and account selectors. Creating or reconnecting an account can still require interactive consent. Tool execution rechecks account access and can incur charges or external effects.

## Response timing and structured requests

`sessions.create()` and `sessions.send()` return the immediate session response. The agent may continue running after that response. Use `sessions.stream()` or CLI `--stream` to follow events. CLI `--stream --json` emits NDJSON; save the last `stream_cursor` and pass it to `sessions resume` after a disconnect. Resume follows the existing session without resubmitting the user message, provided its stream is still resumable. A saved cursor does not guarantee resume: a completed stream or a session the backend no longer considers resumable returns `finish_reason: "not_resumable"`. Retrieve the session to inspect its current state; do not resend the message automatically.

A pending approval or human-input request is a separate operation from sending text. Read its current request ID and response schema, then call `resolve_approvals`. The server rejects stale requests and callers without the required authority. Browser handoffs use their authenticated UI links rather than generic approval resolution.

The SDK gives every new session an ID before it sends the request, so a request that is sent twice never starts a second session. To try again after a lost reply, pass your own `session_id`: the server answers `session_already_exists` if the first try worked, and `sessions.retrieve(session_id)` reads it. The CLI prints the ID to use when a reply is lost.

Some changes need a second yes. The server answers 409 `confirmation_required` and lists what else would change in `error.details["review"]`. Send the same call again with `confirmed_warnings=error.details["review"]["required_acknowledgements"]`. Going back to an earlier agent version can ask about two things at once: a skill other agents use (`agent_version_changes_shared_skill`) and a skill that will be left as it is (`agent_version_leaves_skill_unrestored`). The answer lists `restored_skill_ids` and `unrestored_skills` with the reason. The CLI shows the warning, asks, and sends it back.

Commands that accept `--args-file`, `--args-json`, or `--args -` use the SDK request shape. Choose one JSON source. Explicit flags override corresponding JSON fields. Nested settings and lists follow their endpoint's replacement or merge rules; inspect the current resource before updating them. An agent update's `version` is an optimistic-concurrency check, not a historical version to restore.

## Direct calls and agent tools

Chat completions are independent model calls. Agent sessions can use configured tools, maintain conversation state, request approvals, and delegate work. Support for a tool inside an agent does not imply that the SDK exposes that tool's internal runtime directly.

Text-to-image generation uses an image-capable chat model and image modalities. Use JSON output to retain generated images; human CLI output prints text. Image configuration is supplied in the structured request's `image_config`. Vision inputs to ordinary chat are supported. Reference-image editing additionally requires the backend image-input adapter and a supported image-generation model: supply inline base64 `image_url` content with image output modalities. Remote URLs and storage paths are refused by that adapter; MIME, decoded size, and model limits apply. The backend discovery update includes registered image models and callable decision-model IDs, while retaining availability and policy flags.

Personal browser CRUD manages stored profiles. Shared administration, site removal, and browser control stay in the platform UI.

`voice.start(agent_id, offer_sdp=..., session_id=None, incognito=False)`, `voice.retrieve(agent_id, voice_session_id)`, and `voice.end(agent_id, voice_session_id)` call the public `/api/v1` voice endpoints on the configured streaming host (`https://ws.gumloop.com/api/v1` by default). Supply a concrete agent ID or the `gumball` alias. Omit `session_id` to start a new chat session, or pass an existing one you have update access to. `voice.end` requests shutdown (`status: "ending"`); call `voice.retrieve` to read the session's `status` (`"active"`, `"ended"`, or `"failed"`) and `end_reason`. The caller owns its WebRTC peer, audio tracks, offer/answer exchange, and cleanup; audio and `oai-events` data-channel messages travel directly with the voice provider. Voice is SDK-only with no CLI command, and calls consume credits.

Session attachments, Brain source uploads, and generated files are separate storage namespaces. An ID or filename from one does not automatically become a valid input to another. The existing artifact `download` method accepts a version ID and returns filename, media type, size, and a signed download URL. `gumloop artifacts get` prints that metadata without downloading bytes; `gumloop artifacts download` saves the bytes or writes them to stdout with `-o -`. Rename changes a legacy generated file's display name; VFS files cannot be renamed through this API. Delete soft-deletes a legacy generated file and does not delete VFS handles. Version restoration, hosting, and script execution are outside this client surface.

Integration-trigger creation defaults to disabled on the server when `enabled` is omitted; the SDK preserves that omission. Schedule and webhook defaults retain their existing behavior. Account selection follows the trigger engine's permitted native defaults when a selector is omitted. Pin an authorized personal account explicitly for predictable selection; an invalid explicit selection is refused rather than replaced with a default. Replacing an active integration configuration requires an explicit enabled choice. Catalog, configuration inspection, run history, and statistics expose the existing trigger engine; permissions, billing, execution, and retries remain its responsibility.

Connected Brain operations inspect source status, sync history, issues, and indexed children. `sync_source` queues a sync for an existing ready, active connected source and returns a sync-run ID; it does not wait for indexing. Current access checks and document redaction still apply, and indexing can consume credits. Connected-source creation, configuration, provider browsing, activation, pause, and resume stay on the main platform. Existing uploaded-file source creation retains its behavior.
