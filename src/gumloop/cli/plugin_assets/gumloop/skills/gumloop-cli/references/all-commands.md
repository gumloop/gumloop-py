# Every Gumloop CLI command

Generated from the CLI by `scripts/generate_cli_reference.py`. An argument in brackets is optional, an option without brackets is required, and `...` means it can be repeated. Run a command with `--help` for what each option means.

## login

- `gumloop login [--method method] [--api-key api_key] [--user-id user_id] [--access-token access_token] [--callback-port callback_port] [--no-browser] [--json]`
  Sign in to Gumloop.

## logout

- `gumloop logout [--json]`
  Clear stored Gumloop credentials, and unlink this computer.

## update

- `gumloop update`
  Update the Gumloop CLI to the latest version.

## mcp

- `gumloop mcp list [--json]`
  List MCP servers available to the authenticated Gumloop user.
- `gumloop mcp get <server> [--json]`
  Show one MCP server's details.
- `gumloop mcp accounts <server> [--json]`
  List connected accounts available for a tool call.
- `gumloop mcp tools <server> [--json]`
  List the tools a connected MCP server exposes.
- `gumloop mcp call <server> <tool> [--args-json args_json] [--args-file args_file] [--args args_stdin] [--account account] [--ref ref] [--json]`
  Execute an MCP tool on a server.
- `gumloop mcp resources <server> [--cursor cursor] [--json]`
  List the resources a connected MCP server exposes.
- `gumloop mcp resource <server> <uri> [--json]`
  Read a single MCP resource by URI.
- `gumloop mcp prompts <server> [--json]`
  List the prompts a connected MCP server exposes.
- `gumloop mcp prompt <server> <name> [--args-json args_json] [--args-file args_file] [--args args_stdin] [--json]`
  Get (render) an MCP prompt with arguments.

## agents

- `gumloop agents list [--search search] [--limit limit] [--cursor cursor] [--summary] [--json]`
  List agents the authenticated user can see.
- `gumloop agents get <agent_id> [--json]`
  Show one agent's full configuration.
- `gumloop agents versions <agent_id> [--limit limit] [--cursor cursor] [--json]`
  List immutable versions of an agent.
- `gumloop agents export <agent_id> <version_id> [-o output]`
  Export one immutable agent version as JSON.
- `gumloop agents create [--name name] [--args-json args_json] [--args-file args_file] [--args args] [--model model] [--description description] [--system-prompt system_prompt] [--system-prompt-file system_prompt_file] [--tools-json tools_json] [--tools-file tools_file] [--skill-ids skill_ids] [--incognito] [--json]`
  Create a new agent.
- `gumloop agents update <agent_id> [--args-json args_json] [--args-file args_file] [--args args] [--name name] [--model model] [--description description] [--system-prompt system_prompt] [--system-prompt-file system_prompt_file] [--tools-json tools_json] [--tools-file tools_file] [--is-active|--inactive] [--folder-id folder_id] [--no-folder] [--incognito|--no-incognito] [--yes] [--json]`
  Update fields on an existing agent. Only flags you pass get changed.
- `gumloop agents attach-skills <agent_id> <skill_ids>... [--json]`
  Attach one or more skills to an agent (idempotent).
- `gumloop agents detach-skills <agent_id> <skill_ids>... [--json]`
  Detach one or more skills from an agent (idempotent).
- `gumloop agents attach-mcp-server <agent_id> <server_id> [--args-json args_json] [--args-file args_file] [--args args] [--approval-mode approval_mode] [--json]`
  Attach an MCP server to an agent, or update its config (idempotent upsert).
- `gumloop agents detach-mcp-server <agent_id> <server_id> [--json]`
  Detach an MCP server from an agent (idempotent).
- `gumloop agents eval-options [--json]`
  Show the available agent evaluation settings.
- `gumloop agents eval-metrics <agent_id> [--days days] [--json]`
  Show an agent's evaluation grade and tag counts.
- `gumloop agents eval-run <agent_id> [--session-id session_ids]... [--dry-run] [--json]`
  Queue evaluations for one or more agent sessions.
- `gumloop agents archive <item_id> [--yes] [--json]`
  Archive one agent. Undo it with unarchive.
- `gumloop agents unarchive <item_id> [--yes] [--json]`
  Bring one archived agent back.
- `gumloop agents bulk-archive <item_ids>... [--yes] [--json]`
  Archive several agents and report each one.
- `gumloop agents bulk-unarchive <item_ids>... [--yes] [--json]`
  Bring several archived agents back and report each one.
- `gumloop agents delete <agent_id> [--yes] [--json]`
  Delete a custom agent. You cannot undo it; only Gumloop support can restore it.
- `gumloop agents set-abilities <agent_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Update native abilities and their settings; omitted abilities are unchanged.
- `gumloop agents app-rules <agent_id> [--json]`
  List the agent's connector rules.
- `gumloop agents eval-config <agent_id> [--json]`
  Read agent evaluation configuration.
- `gumloop agents set-eval-config <agent_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Update evaluation configuration; supplied lists replace existing lists.
- `gumloop agents eval-results <agent_id> [--grade grade] [--status status] [--created-after created_after] [--created-before created_before] [--session-id session_id] [--organization-evaluation-id organization_evaluation_id] [--limit limit] [--cursor cursor] [--json]`
  List evaluation results with filters and cursor pagination.
- `gumloop agents eval-result <agent_id> <evaluation_id> [--json]`
  Read one agent evaluation result.
- `gumloop agents triggers list <agent_id> [--limit limit] [--cursor cursor] [--json]`
  List triggers; webhook secrets are retrieved separately.
- `gumloop agents triggers create <agent_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Create a schedule, webhook or integration from the SDK request shape.
- `gumloop agents triggers update <agent_id> <trigger_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Edit or enable/disable a trigger; send enabled=false to pause it.
- `gumloop agents triggers delete <agent_id> <trigger_id> [--yes] [--json]`
  Delete an agent trigger. You cannot undo it; to pause a trigger, update it with enabled=false.
- `gumloop agents triggers webhook-url <agent_id> <trigger_id> [--json]`
  Retrieve the webhook URL including its secret, on demand.
- `gumloop agents triggers catalog <agent_id> [--json]`
  Discover supported operators, parameter schemas and required account types.
- `gumloop agents triggers get <agent_id> <trigger_id> [--json]`
  Read current trigger status and public configuration.
- `gumloop agents triggers runs <agent_id> <trigger_id> [--limit limit] [--cursor cursor] [--state state]... [--json]`
  List trigger runs and credit metadata with cursor pagination.
- `gumloop agents triggers stats <agent_id> <trigger_id> [--poll-days poll_days] [--timezone timezone] [--json]`
  Read run counts and existing run/poll credit totals.
- `gumloop agents triggers run <agent_id> <trigger_id> [--event-id event_id] [--yes] [--json]`
  Run a trigger now.
- `gumloop agents triggers sharing <agent_id> <trigger_id> [--json]`
  Show whether a trigger is shared with people who use the agent.
- `gumloop agents triggers share <agent_id> <trigger_id> [--yes] [--json]`
  Let people who use the agent make their own copy of a trigger.
- `gumloop agents triggers unshare <agent_id> <trigger_id> [--yes] [--json]`
  Stop sharing a trigger.
- `gumloop agents triggers copies <agent_id> <trigger_id> [--limit limit] [--cursor cursor] [--json]`
  List the copies people made of a shared trigger.
- `gumloop agents triggers shared <agent_id> [--limit limit] [--cursor cursor] [--json]`
  List triggers other people share on this agent, and what each needs from you.
- `gumloop agents triggers subscribe <agent_id> <trigger_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Make your own copy of a shared trigger. JSON takes credentials_to_use, parameters and timezone.
- `gumloop agents triggers invites <agent_id> <trigger_id> [--limit limit] [--cursor cursor] [--json]`
  List invites to a shared trigger.
- `gumloop agents triggers invite <agent_id> <trigger_id> <emails>... [--note note] [--yes] [--json]`
  Invite people to a shared trigger.
- `gumloop agents triggers withdraw-invite <agent_id> <trigger_id> <invite_id> [--json]`
  Withdraw an invite nobody has answered.
- `gumloop agents triggers resend-invite <agent_id> <trigger_id> <invite_id> [--json]`
  Send an invite again.
- `gumloop agents knowledge-sources list <agent_id> [--json]`
  List Brain sources attached to the agent.
- `gumloop agents knowledge-sources attach <agent_id> <connector_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Attach a Brain source. Optional JSON is the SDK KnowledgeSourceScope object.
- `gumloop agents knowledge-sources detach <agent_id> <connector_id> [--json]`
  Detach a Brain source without deleting it.
- `gumloop agents subagents attach <agent_id> <subagent_id> [--json]`
  Allow delegation to an existing agent in the same workspace.
- `gumloop agents subagents detach <agent_id> <subagent_id> [--json]`
  Remove an allowed subagent.
- `gumloop agents deploy <agent_id> <version_id> [--version version] [--yes] [--json]`
  Go back to an earlier version, with the text its skills had then where the version recorded it.
- `gumloop agents clone <agent_id> [--destination-team-id destination_team_id] [--json]`
  Copy an agent's live version into a new agent.
- `gumloop agents move <agent_id> [--destination-team-id destination_team_id] [--personal] [--skills skills] [--yes] [--json]`
  Move an agent to another team or to your personal workspace.
- `gumloop agents pull [<agent_id>] [<directory>] [--merged] [--force] [--json]`
  Write an agent to a folder you can edit, or refresh that folder.
- `gumloop agents diff [<directory>] [--json]`
  Compare the folder, the version it was pulled from and the live agent.
- `gumloop agents test [<directory>] [--timeout timeout] [--fresh] [--yes] [--json]`
  Run tests.json on the live agent. Refused while the folder has changes that are not pushed.
- `gumloop agents push [<directory>] [--yes] [--json]`
  Save the folder to the live agent. Refused if someone saved the agent or a skill since you pulled.
- `gumloop agents restore <version_id> [<directory>] [--force] [--yes] [--json]`
  Make an earlier version live again, with the text its skills had then. Triggers and rules stay as they are.
- `gumloop agents performance <agent_id> [--from start] [--to end] [--by by]... [--interval interval] [--json]`
  Show tasks, people and credits over a period. Defaults to the last 30 days.
- `gumloop agents activity <agent_id> [--server server_id] [--tool tool_name] [--from start] [--to end] [--limit limit] [--cursor cursor] [--json]`
  List the tool calls an agent made, newest first.
- `gumloop agents reflections list <agent_id> [--status status]... [--limit limit] [--cursor cursor] [--json]`
  List an agent's Reflections.
- `gumloop agents reflections stats <agent_id> [--json]`
  Count an agent's Reflections by what happened to them, and show when it is reviewed next.
- `gumloop agents reflections get <agent_id> <reflection_id> [--json]`
  Show what a Reflection would change, and why.
- `gumloop agents reflections approve <agent_id> <reflection_id> [--delegate] [--yes] [--json]`
  Apply a Reflection to the live agent.
- `gumloop agents reflections reject <agent_id> <reflection_id> [--json]`
  Reject a Reflection. The agent stays as it is.
- `gumloop agents access <agent_id> [--json]`
  Show who can use an agent.
- `gumloop agents set-access <agent_id> [--share share]... [--remove remove]... [--share-team share_team]... [--remove-team remove_team]... [--organization organization] [--link link] [--link-role link_role] [--yes] [--json]`
  Change who can use an agent. Grants you do not name are kept.
- `gumloop agents create-app-rule <agent_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Add a connector rule. The JSON has the shape app-rules prints.
- `gumloop agents update-app-rule <agent_id> <rule_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Change a connector rule. Fields you leave out are unchanged.
- `gumloop agents delete-app-rule <agent_id> <rule_id> [--yes] [--json]`
  Delete a connector rule.
- `gumloop agents credits get <agent_id> [--json]`
  Show whose credits an agent uses, its monthly limit and what is used.
- `gumloop agents credits set-limit <agent_id> <monthly_credit_limit> [--json]`
  Set an agent's monthly credit limit. Work already running can go past it.
- `gumloop agents credits remove-limit <agent_id> [--json]`
  Remove an agent's monthly credit limit.
- `gumloop agents credits set-source <agent_id> <source> [--json]`
  Choose whose credits an agent uses.
- `gumloop agents channels list <agent_id> [--limit limit] [--cursor cursor] [--json]`
  List the channels where people can reach an agent.
- `gumloop agents channels set <agent_id> <kind> [<channel_id>] [--alias alias] [--account-id account_id] [--account-team-id account_team_id] [--default|--not-default] [--yes] [--json]`
  Turn on a way to reach an agent, or change it.
- `gumloop agents channels remove <agent_id> <kind> [<channel_id>] [--yes] [--json]`
  Turn off a way to reach an agent.
- `gumloop agents channels release-imessage <agent_id> [--yes] [--json]`
  Give up an agent's iMessage number for good.
- `gumloop agents channels create-slack <agent_id> <name> [--private] [--account-id account_id] [--account-team-id account_team_id] [--yes] [--json]`
  Create a Slack channel with an agent in it.
- `gumloop agents channels available-slack <agent_id> [--account-id account_id] [--account-team-id account_team_id] [--limit limit] [--cursor cursor] [--json]`
  List Slack channels an agent can be added to.
- `gumloop agents channels slack-membership <agent_id> <channel_id> [--account-id account_id] [--account-team-id account_team_id] [--json]`
  Check whether the Gumloop bot is in a Slack channel.
- `gumloop agents channels join-slack <agent_id> <channel_id> [--account-id account_id] [--yes] [--json]`
  Invite the Gumloop bot to a Slack channel.
- `gumloop agents channels consent-teams <agent_id> <channel_id> [--yes] [--json]`
  Let an agent use your accounts for everyone in a Microsoft Teams channel.
- `gumloop agents setting-options [--agent-id agent_id] [--json]`
  Show the values an agent's settings can take: voices, image models, browser proxies and more.
- `gumloop agents connections <agent_id> [--json]`
  Show which connectors are ready, with a sign-in link for those that are not.
- `gumloop agents session-visibility <agent_id> [--json]`
  Show who sees an agent's sessions.
- `gumloop agents set-session-visibility <agent_id> <visibility> [--yes] [--json]`
  Choose who sees an agent's sessions.
- `gumloop agents claim-ownership <agent_id> [--yes] [--json]`
  Become the owner of an agent that has none.
- `gumloop agents user-settings <agent_id> [--json]`
  Show what people who use an agent may do with it.
- `gumloop agents set-user-setting <agent_id> <setting_id> <value> [--existing-triggers existing_triggers] [--yes] [--json]`
  Change what people who use an agent may do with it.
- `gumloop agents env list <agent_id> [--scope scope] [--json]`
  List an agent's environment variables and the secret each uses. Values are never shown.
- `gumloop agents env set <agent_id> <name> [--secret-name secret_name] [--secret-id secret_id] [--scope scope] [--json]`
  Point an environment variable at a secret already saved in Gumloop.
- `gumloop agents env remove <agent_id> <name> [--scope scope] [--json]`
  Remove an environment variable from an agent. The saved secret is kept.
- `gumloop agents registry get <agent_id> [--json]`
  Show an agent's registry listing.
- `gumloop agents registry publish <agent_id> [--yes] [--json]`
  Publish an agent to the registry, or publish its latest changes.
- `gumloop agents registry unpublish <agent_id> [--yes] [--json]`
  Take an agent out of the registry.
- `gumloop agents reports get <agent_id> <report_type> [--json]`
  Show whether a report is on, how often it is sent and to whom.
- `gumloop agents reports set <agent_id> <report_type> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Replace a report's cadence, on or off state and destinations.
- `gumloop agents reports send-test <agent_id> <report_type> [--cadence cadence] [--json]`
  Send yourself a test of a report.
- `gumloop agents service-account get <agent_id> [--json]`
  Show where an agent runs without a linked person.
- `gumloop agents service-account set <agent_id> <channel> --on|--off [--yes] [--json]`
  Turn running without a linked person on or off.
- `gumloop agents wiki query <agent_id> [--type card_type] [--entity-key entity_key] [--json]`
  Read the cards in an agent's wiki.
- `gumloop agents wiki delete-fact <agent_id> <fact_id> [--yes] [--json]`
  Delete one fact from an agent's wiki.
- `gumloop agents slack-bots list <agent_id> [--limit limit] [--cursor cursor] [--json]`
  List an agent's own Slack bots.
- `gumloop agents slack-bots available <agent_id> [--limit limit] [--cursor cursor] [--json]`
  List Slack bots you could add to an agent.
- `gumloop agents slack-bots accounts <agent_id> [--limit limit] [--cursor cursor] [--json]`
  List your Slack accounts and whether each may create bots.
- `gumloop agents slack-bots create <agent_id> --name name --handle handle --account-id account_id [--description description] [--bot-id bot_id] [--account-team-id account_team_id] [--yes] [--json]`
  Create a Slack bot for an agent. Slack may still ask you to install it.
- `gumloop agents slack-bots install <agent_id> <bot_id> [--account-team-id account_team_id] [--json]`
  Pick up an unfinished install and get its link.
- `gumloop agents pulse get [--json]`
  Show today's brief, meeting prep and open updates.
- `gumloop agents pulse brief <brief_id> [--json]`
  Read one of Gumball's briefs in full.
- `gumloop agents pulse updates [--status status]... [--type update_type] [--session-id session_id] [--limit limit] [--cursor cursor] [--json]`
  List updates, open ones by default.
- `gumloop agents pulse change-update <update_id> <status> [--reason closed_reason] [--json]`
  Close an update, or open it again.
- `gumloop agents pulse accept-update <update_id> [--yes] [--json]`
  Let Gumball do an update's next step.
- `gumloop agents pulse open-session <update_id> [--json]`
  Open a session about an update.
- `gumloop agents pulse edit-action <action_id> --message message [--json]`
  Change what a suggested action tells Gumball.
- `gumloop agents pulse accept-action <action_id> [--text text] [--message message] [--open-session] [--yes] [--json]`
  Do a suggested action, such as sending the message it drafted.
- `gumloop agents pulse dismiss-action <action_id> [--never-again] [--json]`
  Dismiss a suggested action.
- `gumloop agents pulse restore-action <action_id> [--json]`
  Bring a dismissed action back.
- `gumloop agents pulse settings [--json]`
  Show Pulse settings.
- `gumloop agents pulse set-settings [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Change Pulse settings. JSON takes enabled, meeting_prep, delivery and model_name.

## models

- `gumloop models list [--json]`
  List the models available to your agents, grouped by provider.
- `gumloop models route [<input_text>] [--input-stdin input_stdin] [--model models]... [--agent-name agent_name] [--agent-description agent_description] [--system-prompt system_prompt] [--system-prompt-file system_prompt_file] [--json]`
  Ask Gumloop Chew which of your models should run a task. Decision only; nothing is executed.

## sessions

- `gumloop sessions create <agent_id> [--input input_text] [--input-stdin input_stdin] [--session-id session_id] [--name name] [--incognito] [--version-id version_id] [--model model] [--effort effort] [--fallback-model fallback_models]... [--metadata-json metadata_json] [--stream] [--json]`
  Start a new agent session, optionally with an initial message.
- `gumloop sessions list <agent_id> [--search search] [--state state] [--type type_filter] [--creator creator] [--trigger-id trigger_id] [--parent parent_session_id] [--sort sort_order] [--limit limit] [--cursor cursor] [--json]`
  List an agent's sessions with search, filters, and sort.
- `gumloop sessions get <session_id> [--json]`
  Show one session's state and recent messages.
- `gumloop sessions messages <session_id> [--limit limit] [--cursor cursor] [--json]`
  Page through a long session's messages.
- `gumloop sessions send <session_id> [--input input_text] [--input-stdin input_stdin] [--file files]... [--stream] [--json]`
  Send a follow-up message to an existing session.
- `gumloop sessions resume <session_id> --cursor cursor [--json]`
  Resume an event stream after a disconnect without sending another message.
- `gumloop sessions approvals <session_id> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Accept/reject pending requests or submit human-input form values.
- `gumloop sessions upload <session_id> <path> [--media-type media_type] [--json]`
  Upload a file without sending a message.
- `gumloop sessions rename <session_id> <name> [--json]`
  Rename a session.
- `gumloop sessions cancel <session_id> [--json]`
  Cancel an in-flight session.
- `gumloop sessions access <session_id> [--json]`
  Show who can access a session.
- `gumloop sessions set-access <session_id> [--share share]... [--remove remove]... [--share-team share_team]... [--remove-team remove_team]... [--organization organization] [--link link] [--link-role link_role] [--json]`
  Change who can access a session.
- `gumloop sessions archive <item_id> [--yes] [--json]`
  Archive one session. Undo it with unarchive.
- `gumloop sessions unarchive <item_id> [--yes] [--json]`
  Bring one archived session back.
- `gumloop sessions bulk-archive <item_ids>... [--yes] [--json]`
  Archive several sessions and report each one.
- `gumloop sessions bulk-unarchive <item_ids>... [--yes] [--json]`
  Bring several archived sessions back and report each one.
- `gumloop sessions queue list <session_id> [--json]`
  Show a session's current message queue.
- `gumloop sessions queue add <session_id> [--input input_text] [--input-stdin input_stdin] [--json]`
  Queue a message for a later turn.
- `gumloop sessions queue edit <session_id> <queued_message_id> [--input input_text] [--input-stdin input_stdin] [--json]`
  Replace a queued message's text.
- `gumloop sessions queue delete <session_id> <queued_message_id> [--yes] [--json]`
  Remove a queued message.
- `gumloop sessions queue send <session_id> <queued_message_id> [--json]`
  Send a queued message now, interrupting any active run.
- `gumloop sessions queue reorder <session_id> <message_ids>... [--before before] [--move] [--json]`
  Reorder queued messages, or move one of them.
- `gumloop sessions delete <session_id> [--yes] [--json]`
  Delete an incognito session. Archive any other session instead.
- `gumloop sessions histogram <agent_id> [--days days] [--timezone timezone] [--json]`
  Count an agent's sessions per day, by type.
- `gumloop sessions stats [--timezone timezone] [--json]`
  Count the sessions completed in the last 28 days. Use the global --team-id for a team's.
- `gumloop sessions subagents <session_id> [--limit limit] [--cursor cursor] [--json]`
  List the subagent sessions a session started.
- `gumloop sessions artifacts <session_id> [--limit limit] [--cursor cursor] [--json]`
  List the files a session made.
- `gumloop sessions evaluation <session_id> [--json]`
  Show how a session was graded.
- `gumloop sessions tag <session_id> [--add attach]... [--remove detach]... [--json]`
  Add or remove evaluation tags on a session.

## evaluations

- `gumloop evaluations list [--organization organization_id] [--limit limit] [--cursor cursor] [--json]`
  List an organization's evaluations.
- `gumloop evaluations get <evaluation_id> [--json]`
  Show one evaluation: rubric size, targets, coverage, and results so far.
- `gumloop evaluations create --name name [--description description] [--organization organization_id] [--config-json config_json] [--config-file config_file] [--json]`
  Create an organization evaluation.
- `gumloop evaluations update <evaluation_id> [--name name] [--description description] [--enable|--disable] [--config-json config_json] [--config-file config_file] [--json]`
  Change an evaluation's name, description, rubric, or on/off state.
- `gumloop evaluations delete <evaluation_id> [--yes] [--json]`
  Delete an evaluation. Past results stay attached to their sessions.
- `gumloop evaluations targets <evaluation_id> [--whole-organization] [--team-ids team_ids] [--user-ids user_ids] [--agent-ids agent_ids] [--json]`
  Choose which agents the evaluation grades.
- `gumloop evaluations run <evaluation_id> <session_ids>... [--dry-run] [--json]`
  Grade past sessions with this evaluation. Runs are queued; poll results with 'evaluations results'.
- `gumloop evaluations results <evaluation_id> [--agent agent_id] [--session session_id] [--grade grade] [--status status] [--since since] [--until until] [--limit limit] [--cursor cursor] [--json]`
  List graded sessions for an evaluation.
- `gumloop evaluations options`
  Print the allowed values for rubric fields and result filters, plus size limits, as JSON.
- `gumloop evaluations metrics <evaluation_id> [--days days] [--json]`
  Grade counts for an evaluation over a time window.

## skills

- `gumloop skills list [--search search] [--server server] [--limit limit] [--cursor cursor] [--json]`
  List skills the authenticated user can see.
- `gumloop skills create <files>... [--json]`
  Upload one or more files as a new skill.
- `gumloop skills update <skill_id> <files>... [--version version] [--json]`
  Replace the files attached to an existing skill.
- `gumloop skills delete <skill_id> [--yes] [--json]`
  Delete an existing skill.
- `gumloop skills download <skill_id> [-o output] [--version-id version_id] [--json]`
  Download a skill's files via the SDK's signed download URL.
- `gumloop skills access <skill_id> [--json]`
  Show who can access a skill.
- `gumloop skills set-access <skill_id> [--share share]... [--remove remove]... [--share-team share_team]... [--remove-team remove_team]... [--organization organization] [--link link] [--link-role link_role] [--json]`
  Change who can access a skill.
- `gumloop skills versions <skill_id> [--limit limit] [--cursor cursor] [--json]`
  List a skill's versions.
- `gumloop skills version <skill_id> <version_id> [--json]`
  Show one version of a skill and which files changed.
- `gumloop skills deploy <skill_id> <version_id> [--yes] [--json]`
  Go back to an earlier version of a skill.
- `gumloop skills archive <item_id> [--yes] [--json]`
  Archive one skill. Undo it with unarchive.
- `gumloop skills unarchive <item_id> [--yes] [--json]`
  Bring one archived skill back.
- `gumloop skills bulk-archive <item_ids>... [--yes] [--json]`
  Archive several skills and report each one.
- `gumloop skills bulk-unarchive <item_ids>... [--yes] [--json]`
  Bring several archived skills back and report each one.
- `gumloop skills get <skill_id> [--version-id version_id] [--json]`
  Show a skill and the files in it.
- `gumloop skills file <skill_id> <filename> [--version-id version_id] [-o output]`
  Read one file of a skill.
- `gumloop skills used-by <skill_id> [--json]`
  Show which agents and people used a skill.
- `gumloop skills move <skill_id> [--destination-team-id destination_team_id] [--personal] [--detach-agents] [--dry-run] [--yes] [--json]`
  Move a skill to another team or to your personal workspace.
- `gumloop skills promote <skill_id> --source-id source_id --path destination_path [--review-id review_id] [--dry-run] [--yes] [--json]`
  Move a skill into a GitHub source. Run it with --dry-run first.
- `gumloop skills general-access <skill_id> [--json]`
  Show whether everyone in the organization can use an organization skill.
- `gumloop skills set-general-access <skill_id> <access> [--role role] [--yes] [--json]`
  Open an organization skill to everyone in the organization, or restrict it.
- `gumloop skills teams <skill_id> [--json]`
  List the teams an organization skill is shared with.
- `gumloop skills set-team <skill_id> <team_id> <role> [--yes] [--json]`
  Share an organization skill with a team, or change the team's role.
- `gumloop skills remove-team <skill_id> <team_id> [--yes] [--json]`
  Stop sharing an organization skill with a team.
- `gumloop skills share-targets <skill_id> [--json]`
  List the teams an organization skill can be shared with.
- `gumloop skills repository-edit <skill_id> [--json]`
  Show where a synced skill lives in GitHub, its files there and whether Gumloop can save to it.
- `gumloop skills repository-file <skill_id> <filename> --commit-sha commit_sha [-o output]`
  Read one file of a synced skill as it is in GitHub at a commit.
- `gumloop skills sources list [--json]`
  List the GitHub sources skills are synced from. Use the global --team-id for a team's.
- `gumloop skills sources get <source_id> [--write-access] [--json]`
  Show a skill source, who it is shared with and its latest import.
- `gumloop skills sources create --repository-id repository_id --branch branch --access access [--root-path root_path] [--role role] [--team team]... [--commit-sha commit_sha] [--dry-run] [--yes] [--json]`
  Connect a folder of a GitHub repository as a skill source. Run it with --dry-run first.
- `gumloop skills sources delete <source_id> --skills skills [--yes] [--json]`
  Disconnect a skill source, keeping or removing the skills it synced.
- `gumloop skills sources skills <source_id> [--search search] [--limit limit] [--cursor cursor] [--json]`
  List the skills a source syncs.
- `gumloop skills sources usage <source_id> [--json]`
  Show how often a source's skills ran.
- `gumloop skills sources repositories [--search search] [--owner owner] [--limit limit] [--cursor cursor] [--json]`
  List GitHub repositories that are connected or can be. Use the global --team-id for a team's.
- `gumloop skills sources connect-repository <provider_repository_id> <repository> [--json]`
  Connect a GitHub repository so a skill source can use it.
- `gumloop skills sources branches <repository_id> [--search search] [--limit limit] [--cursor cursor] [--json]`
  List the branches of a connected repository.
- `gumloop skills sources imports <source_id> [--limit limit] [--cursor cursor] [--json]`
  List a source's imports, newest first.
- `gumloop skills sources import <source_id> <import_id> [--json]`
  Show one import and its status.
- `gumloop skills sources start-import <source_id> [--yes] [--json]`
  Import a source's skills from GitHub now.
- `gumloop skills sources set-general-access <source_id> <access> [--role role] [--yes] [--json]`
  Open a source's skills to everyone in the organization, or restrict them.
- `gumloop skills sources teams <source_id> [--json]`
  List the teams a source is shared with.
- `gumloop skills sources set-team <source_id> <team_id> <role> [--yes] [--json]`
  Share a source with a team, or change the team's role.
- `gumloop skills sources remove-team <source_id> <team_id> [--yes] [--json]`
  Stop sharing a source with a team.
- `gumloop skills sources share-targets <source_id> [--json]`
  List the teams a source can be shared with.

## artifacts

- `gumloop artifacts list <agent_id> [--session session] [--limit limit] [--cursor cursor] [--json]`
  List artifacts produced by an agent.
- `gumloop artifacts download <artifact_id> [-o output] [--version-id version_id] [--json]`
  Download an artifact via the SDK's signed download URL.
- `gumloop artifacts access <artifact_id> [--json]`
  Show who can access an artifact.
- `gumloop artifacts set-access <artifact_id> [--share share]... [--remove remove]... [--share-team share_team]... [--remove-team remove_team]... [--organization organization] [--link link] [--link-role link_role] [--password-stdin] [--json]`
  Change who can access an artifact.
- `gumloop artifacts get <artifact_id> [--version-id version_id] [--json]`
  Get existing download metadata and its signed URL without downloading bytes.
- `gumloop artifacts rename <artifact_id> [--name name] [--reset|--no-reset] [--json]`
  Set --name or --reset the display name; the stored filename stays the same.
- `gumloop artifacts delete <artifact_id> [--yes] [--json]`
  Delete a legacy generated file; VFS handles cannot be deleted here.
- `gumloop artifacts versions <artifact_id> [--json]`
  Discover available versions, newest first.

## chat

- `gumloop chat completions create [<prompt>] [--model model] [--system system]... [--message-stdin message_stdin] [--args-json args_json] [--args-file args_file] [--args args] [--max-completion-tokens max_completion_tokens] [--temperature temperature] [--modality modality]... [--schema-file schema_file] [--schema-name schema_name] [--stream] [--no-stream] [--json]`
  Create a chat completion.

## decisions

- `gumloop decisions create [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Create a decision using the same request shape as the SDK.

## brain

- `gumloop brain search <query> [--limit limit] [--source source]... [--json]`
  Search indexed Company Brain sources.
- `gumloop brain sync <directory> [--source source_id] [--create create] [--scope scope] [--require-approval] [--prune] [--approve] [--dry-run] [--json]`
  Mirror a local directory into a file-upload source. Unchanged files (same name and sha256) are skipped.
- `gumloop brain sources list [--scope scope] [--source-type source_type] [--limit limit] [--cursor cursor] [--json]`
  List Brain sources you can see.
- `gumloop brain sources create <name> [--scope scope] [--require-approval] [--json]`
  Create a file-upload Brain source.
- `gumloop brain sources get <source_id> [--json]`
  Show one Brain source.
- `gumloop brain sources delete <source_id> [--yes] [--json]`
  Delete a Brain source and every file in it.
- `gumloop brain sources estimate <source_id> [--json]`
  Show the credit estimate for a draft source.
- `gumloop brain sources approve <source_id> [--json]`
  Approve a draft source so its files are indexed and billed.
- `gumloop brain sources sync <source_id> [--json]`
  Request sync for an existing ready, active connected source.
- `gumloop brain sources history <source_id> [--page-size page_size] [--cursor cursor] [--json]`
  List paginated sync history and credit estimates.
- `gumloop brain sources issues <source_id> [--page-size page_size] [--cursor cursor] [--json]`
  List paginated source issues; hidden document details remain redacted.
- `gumloop brain sources children <source_id> [--parent-id parent_id] [--query query] [--page-size page_size] [--cursor cursor] [--json]`
  Browse the source's indexed documents using current source permissions.
- `gumloop brain files list <source_id> [--limit limit] [--cursor cursor] [--json]`
  List files in a source.
- `gumloop brain files upload <source_id> <paths>... [--json]`
  Upload files to a source. Indexing starts on its own.
- `gumloop brain files delete <source_id> <file_id> [--yes] [--json]`
  Remove a file from a source and from search.

## browser

- `gumloop browser import-logins [--url url] [--include-domain include_domain]... [--exclude-domain exclude_domain]... [--into into] [--team team] [--browser browser] [--browser-profile browser_profile] [--yes] [--json]`
  Copy this machine's browser cookies into a Gumloop browser profile.
- `gumloop browser profiles list [--team team] [--json]`
  List browser profiles and the sites they hold.
- `gumloop browser profiles create <name> [--json]`
  
- `gumloop browser profiles get <profile_id> [--json]`
  
- `gumloop browser profiles update <profile_id> [--name name] [--default] [--json]`
  
- `gumloop browser profiles delete <profile_id> [--yes] [--json]`
  
- `gumloop browser proxy link [--name name] [--foreground] [--verbose] [--yes]`
  Link this computer and keep it connected in the background, or in this terminal with --foreground.
- `gumloop browser proxy status [--json] [--verbose]`
  Show whether this computer is linked and whether it is connected.
- `gumloop browser proxy unlink [--yes]`
  Unlink this computer from Gumloop, and delete its key from this computer.

## plugin

- `gumloop plugin install <name> [--dir directory] [--force] [--json]`
  Install an official Gumloop plugin's skills for coding agents (Claude Code, Cursor, Codex).

## wiki

- `gumloop wiki query [--type card_type] [--entity-key entity_key] [--json]`
  Read all cards, cards of one type, or one card by its type and key.

## folders

- `gumloop folders list [--type folder_type] [--json]`
  List folders and the folder each sits in. Use the global --team-id for a team's.

## teams

- `gumloop teams list [--json]`
  List accessible teams and their IDs for use with --team-id.

## organizations

- `gumloop organizations list [--json]`
  List organizations (personal API key or OAuth; team keys are unsupported).
- `gumloop organizations agents <organization_id> [--team teams]... [--limit limit] [--cursor cursor] [--json]`
  List every agent in an organization.
- `gumloop organizations insights <organization_id> <view> [--args-json args_json] [--args-file args_file] [--args args] [--limit limit] [--cursor cursor] [--json]`
  Read one view of the organization's numbers. The JSON holds the view's filters.
- `gumloop organizations credit-usage <organization_id> [--search search] [--team teams]... [--source source] [--budget budget] [--group group] [--sort sort] [--limit limit] [--cursor cursor] [--json]`
  List every agent's credits, its monthly limit and who owns it.
- `gumloop organizations evaluation-members <organization_id> [--json]`
  List the members an organization evaluation can cover.
- `gumloop organizations evaluation-agents <organization_id> --owner-id owner_id [--json]`
  List the agents of one team or member an organization evaluation can cover.
- `gumloop organizations evaluation-builder-sessions <organization_id> [--limit limit] [--cursor cursor] [--json]`
  List your sessions with the evaluation builder.
- `gumloop organizations set-gumball-name <organization_id> [<display_name>] [--yes] [--json]`
  Rename Gumball for everyone in the organization.
- `gumloop organizations channel-access <organization_id> <channel> [--json]`
  Show whether agents can be used from Slack or Teams without a linked person.
- `gumloop organizations archived-items <organization_id> <item_type> [--search search] [--location-id location_id] [--owner-id owner_id] [--from archived_from] [--before archived_before] [--limit limit] [--cursor cursor] [--json]`
  List everything archived in the organization.
- `gumloop organizations agent-defaults get <organization_id> [--json]`
  Show the agent that holds the defaults, and the model setup. Read the defaults with agents get.
- `gumloop organizations agent-defaults set-up <organization_id> [--json]`
  Create the agent that holds the defaults. Edit the defaults with agents update.
- `gumloop organizations agent-defaults delete <organization_id> [--yes] [--json]`
  Remove the organization's agent defaults.
- `gumloop organizations agent-defaults set-model <organization_id> [--args-json args_json] [--args-file args_file] [--args args] [--yes] [--json]`
  Set the model new agents start on, and what each model preset means.
- `gumloop organizations agent-resources list <organization_id> [--json]`
  List the skills and sources every agent gets.
- `gumloop organizations agent-resources add <organization_id> <resource_type> <resource_id> <mode> [--args-json args_json] [--args-file args_file] [--args args] [--yes] [--json]`
  Give every agent a skill or a source. The JSON holds the resource's config, when it takes one.
- `gumloop organizations agent-resources update <organization_id> <resource_type> <resource_id> <mode> [--args-json args_json] [--args-file args_file] [--args args] [--yes] [--json]`
  Change how every agent gets a skill or a source. Without JSON the config is cleared.
- `gumloop organizations agent-resources remove <organization_id> <resource_type> <resource_id> [--yes] [--json]`
  Stop giving every agent a skill or a source.
- `gumloop organizations agent-registry get <organization_id> [--json]`
  Show which registry the organization's agents are published to.
- `gumloop organizations agent-registry set <organization_id> [--platform platform] [--registry-ref registry_ref] [--clear] [--yes] [--json]`
  Choose the registry the organization's agents are published to, or clear it.
- `gumloop organizations agent-registry registries <organization_id> [--platform platform] [--json]`
  List the registries the organization can publish to.
- `gumloop organizations agent-registry revoke-directory-key <organization_id> [--yes] [--json]`
  Revoke the key that reads the organization's agent directory.
- `gumloop organizations provider-tenants list <organization_id> [--json]`
  List the Slack workspaces and Microsoft tenants agents may be used from.
- `gumloop organizations provider-tenants add-microsoft <organization_id> [--yes] [--json]`
  Let agents be used from the Microsoft tenant your connected Microsoft account belongs to.
- `gumloop organizations provider-tenants remove <organization_id> <provider> <provider_tenant_id> [--yes] [--json]`
  Stop agents from being used from a Slack workspace or a Microsoft tenant.
- `gumloop organizations skills list <organization_id> [--search search] [--sort-order sort_order] [--limit limit] [--cursor cursor] [--json]`
  List the skills the organization keeps in Gumloop.
- `gumloop organizations skills create <organization_id> <files>... [--yes] [--json]`
  Upload files as a new organization skill. It starts with the default access.
- `gumloop organizations skills usage <organization_id> [--scope scope] [--timezone chart_timezone] [--json]`
  Show how often the organization's skills ran.
- `gumloop organizations skills default-teams <organization_id> [--json]`
  List the teams a new organization skill is shared with.
- `gumloop organizations skills set-default-general-access <organization_id> <access> [--role role] [--yes] [--json]`
  Choose whether a new organization skill is open to everyone in the organization.
- `gumloop organizations skills set-default-team <organization_id> <team_id> <role> [--yes] [--json]`
  Share new organization skills with a team, or change the team's role.
- `gumloop organizations skills remove-default-team <organization_id> <team_id> [--yes] [--json]`
  Stop sharing new organization skills with a team.
- `gumloop organizations session-privacy get <organization_id> [--json]`
  Show whether members see only their own sessions.
- `gumloop organizations session-privacy set <organization_id> <mode> [--yes] [--json]`
  Choose who sees sessions in the organization.
- `gumloop organizations reports get <organization_id> <report_type> [--json]`
  Show whether a report is on, how often it is sent and to whom.
- `gumloop organizations reports set <organization_id> <report_type> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Replace a report's cadence, on or off state and destinations.
- `gumloop organizations reports send-test <organization_id> <report_type> [--cadence cadence] [--json]`
  Send yourself a test of a report.

## requests

- `gumloop requests list [--status status] [--agent-id agent_id] [--limit limit] [--cursor cursor] [--json]`
  List the requests waiting on you, or the ones already answered.
- `gumloop requests pending <request_type> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  List the requests you sent for one item that are still waiting. The JSON holds the type's lookup fields.
- `gumloop requests recipients <request_type> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Show who can answer a request before you send it. The JSON holds the type's lookup fields.
- `gumloop requests get <request_id> [--json]`
  Show one request and what you can do with it.
- `gumloop requests create <request_type> [--args-json args_json] [--args-file args_file] [--args args] [--json]`
  Send a request. The JSON holds the type's own fields.
- `gumloop requests dismiss-all [--yes] [--json]`
  Dismiss every request waiting on you.
- `gumloop requests resend <request_id> [--attempt-id attempt_id] [--json]`
  Send a request you made again.
- `gumloop requests decide <request_id> <action> [--args-json args_json] [--args-file args_file] [--args args] [--yes] [--json]`
  Accept, reject, dismiss or withdraw a request. The JSON holds the answer, for the types that take one.

## notifications

- `gumloop notifications destinations <item_type> <item_id> [--group group] [--json]`
  Show where an item's notifications are sent.
- `gumloop notifications subscriptions [--group group] [--limit limit] [--cursor cursor] [--json]`
  List everything that sends you a report.
- `gumloop notifications unsubscribe <item_type> <item_id> <group> [--json]`
  Stop a report from being sent to you.

## archived-items

- `gumloop archived-items list <item_type> [--search search] [--location-id location_id] [--from archived_from] [--before archived_before] [--limit limit] [--cursor cursor] [--json]`
  List the items you archived or may bring back.
