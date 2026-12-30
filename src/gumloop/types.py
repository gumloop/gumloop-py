from __future__ import annotations

import json
from enum import Enum
from typing import Any
from typing import ClassVar
from typing import Literal

from pydantic import AliasChoices
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pydantic import SerializerFunctionWrapHandler
from pydantic import field_validator
from pydantic import model_serializer
from pydantic import model_validator


class _Model(BaseModel):
    """Base for all SDK models. ``extra="allow"`` lets the SDK transparently
    pass through fields the backend adds in future versions without an SDK
    bump — both on parsed responses and on user-supplied request kwargs."""

    model_config = ConfigDict(extra="allow", populate_by_name=True, defer_build=True)

    _CLEARED_BY_NONE: ClassVar[frozenset[str]] = frozenset()

    @classmethod
    def build(cls, request: Any = None, /, **kwargs: Any) -> dict[str, Any]:
        """Merge a (model | dict | None) request with caller kwargs and return
        a JSON-ready dict. ``exclude_unset`` is used so unspecified fields
        keep their backend-side defaults instead of being overwritten by the
        SDK's local default values."""
        base = request.model_dump(exclude_unset=True) if isinstance(request, cls) else dict(request or {})
        base.update({k: v for k, v in kwargs.items() if v is not None or k in cls._CLEARED_BY_NONE})
        return cls.model_validate(base).model_dump(exclude_unset=True)


# ---------------------------------------------------------------------------
# Shared payload types
# ---------------------------------------------------------------------------


class CreatorPayload(_Model):
    id: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    profile_picture: str | None = None


class _CursorPage(_Model):
    page_size: int | None = None
    next_cursor: str | None = None
    has_more: bool = False


class ArchiveResponse(_Model):
    archived_at: str | None = None
    changed: bool = False
    follow_up_codes: list[str] = Field(default_factory=list)


class BulkArchiveError(_Model):
    code: str
    message: str | None = None


class BulkArchiveItem(_Model):
    id: str
    outcome: str
    data: ArchiveResponse | None = None
    error: BulkArchiveError | None = None


class BulkArchiveResponse(_Model):
    outcome: str
    summary: dict[str, int] = Field(default_factory=dict)
    items: list[BulkArchiveItem] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Agent types
# ---------------------------------------------------------------------------


class AgentTool(_Model):
    """One entry of an agent's ``tools`` list. ``type`` picks which fields apply:
    connectors (``gumcp_server``, ``gumstack_server``) use ``server_id`` and the
    approval/credential fields; a custom MCP server (``mcp_server``) is keyed by its
    secret; native abilities (``web_search``, ``web_fetch``, ``image_generator``,
    ``interaction_search``, ``human_input``, ``browser``, ``manage_evals``) carry
    their settings in ``metadata``. Any other ``type`` is a remembered "don't ask
    again" decision for a native tool family (for example ``trigger_creation``) and
    carries only ``approval_mode`` and ``tool_approval_modes``. Prefer
    ``update_abilities`` and ``attach_mcp_server`` over editing this list directly."""

    type: str | None = None
    name: str | None = None
    server_id: str | None = None
    secret_id: str | None = None
    saved_item_id: str | None = None
    credentials_to_use: dict[str, dict[str, Any]] | None = None
    credential_mode: Literal["end_user", "agent_owned"] | None = None
    approval_mode: Literal["inherit", "off", "all", "write", "custom"] | None = None
    tool_approval_modes: dict[str, str] | None = None
    restricted_tools: list[str] | None = None
    is_incognito: bool | None = None
    is_disabled: bool | None = None
    metadata: dict[str, Any] | None = None


class AgentEnabledSetting(_Model):
    enabled: bool | None = None


class AgentCreationSetting(_Model):
    creation_enabled: bool | None = None


TOOL_DISCOVERY_DEPRECATION = (
    "tool_discovery is deprecated and ignored: every agent reaches its connectors through "
    "search and tool_call. The field is removed in the next release."
)


class FieldDeprecation(_Model):
    """A retired field the request sent; the write succeeded with that field ignored."""

    field: str
    message: str


class AgentToolDiscoverySetting(_Model):
    mode: Literal["auto", "enabled"] | None = None


class AgentToolApprovalSetting(_Model):
    default_mode: Literal["inherit", "off", "all", "write", "custom"] | None = None
    reason: str | None = None
    approver_user_id: str | None = None


class AgentSubagentSetting(_Model):
    allow_self_clone: bool | None = None
    allowed_gummie_ids: list[str] | None = None


class AgentArtifactSetting(_Model):
    default_access: Literal["default", "organization", "anyone"] | None = None


class AgentVoiceSetting(_Model):
    enabled: bool | None = None
    model: str | None = None
    voice: str | None = None
    speaking_style: str | None = None
    speech_eagerness: str | None = None


class AgentAvatar(_Model):
    shape: str
    color: str
    variant: str
    face: str
    icon: str | None = None


class AgentSlackSetting(_Model):
    channel_response_trigger: str | None = None
    reply_to_other_agents: bool | None = None
    thread_response_trigger: str | None = None
    attribution_stamp_enabled: bool | None = None
    show_detailed_steps: bool | None = None


class AgentEmailSetting(_Model):
    attribution_stamp_enabled: bool | None = None


class AgentTeamsSetting(_Model):
    thread_response_trigger: str | None = None
    attribution_stamp_enabled: bool | None = None
    show_detailed_steps: bool | None = None


class AgentCompactionSetting(_Model):
    override_auto_compaction: bool | None = None
    summary_model: str | None = None
    context_limit: int | None = None
    output_reserve_tokens: int | None = None
    prune_protect_tokens: int | None = None
    summary_max_tokens: int | None = None
    proactive_trigger_percent: int | None = None


class AgentFallbackSetting(_Model):
    enabled: bool | None = None
    override_auto_fallback: bool | None = None
    fallback_models: list[str] | None = None


class AgentImageGenerationSetting(_Model):
    model: str | None = None


class AgentSuggestedPromptServer(_Model):
    server_id: str
    server_type: str


class AgentSuggestedPrompt(_Model):
    title: str
    message: str
    icon: str | None = None
    servers: list[AgentSuggestedPromptServer] | None = None


class AgentSelfImprovementSetting(_Model):
    enabled: bool | None = None
    cron_expression: str | None = None
    timezone: str | None = None


class AgentGuardrailSetting(_Model):
    guardrail_id: str | None = None
    version: str | None = None


class AgentMemorySetting(_Model):
    platform: str | None = None
    memory_id: str | None = None
    region: str | None = None
    namespace_path: str | None = None


class AgentMetadata(_Model):
    """Agent settings. On update the backend merges objects and replaces arrays and
    scalars, so send only the sections you want to change."""

    icon_url: str | None = None
    avatar: AgentAvatar | None = None
    hide_smart_suggestions: bool | None = None
    suggested_prompts: list[AgentSuggestedPrompt] | None = None
    max_steps: int | float | None = None
    model_settings: dict[str, Any] | None = None
    compaction: AgentCompactionSetting | None = None
    fallback: AgentFallbackSetting | None = None
    image_generation: AgentImageGenerationSetting | None = None
    guardrail: AgentGuardrailSetting | None = None
    memory: AgentMemorySetting | None = None
    skills: AgentCreationSetting | None = None
    triggers: AgentCreationSetting | None = None
    app_rules: AgentCreationSetting | None = None
    app_discovery: AgentEnabledSetting | None = None
    tool_discovery: AgentToolDiscoverySetting | None = Field(default=None, deprecated=TOOL_DISCOVERY_DEPRECATION)
    tool_approval: AgentToolApprovalSetting | None = None
    self_modification: AgentEnabledSetting | None = None
    self_improvement: AgentSelfImprovementSetting | None = None
    subagent: AgentSubagentSetting | None = None
    artifacts: AgentArtifactSetting | None = None
    voice: AgentVoiceSetting | None = None
    slack: AgentSlackSetting | None = None
    email: AgentEmailSetting | None = None
    teams: AgentTeamsSetting | None = None


class AbilityToggle(_Model):
    enabled: bool


class ProviderAbility(AbilityToggle):
    provider: str | None = None


class ImageGenerationAbility(AbilityToggle):
    model: str | None = None


class ToolDiscoveryAbility(_Model):
    mode: Literal["auto", "enabled"]


class BrowserAbility(AbilityToggle):
    """Pinning ``profile_id`` switches the browser to agent-owned credentials; ``None`` clears both."""

    proxy_country: str | None = None
    profile_id: str | None = None


class AgentAbilities(_Model):
    web_search: ProviderAbility | None = None
    web_fetch: ProviderAbility | None = None
    image_generation: ImageGenerationAbility | None = None
    search_past_conversations: AbilityToggle | None = None
    ask_question: AbilityToggle | None = None
    tool_discovery: ToolDiscoveryAbility | None = Field(default=None, deprecated=TOOL_DISCOVERY_DEPRECATION)
    manage_evaluations: AbilityToggle | None = None
    chat_widgets: AbilityToggle | None = None
    rules_creation: AbilityToggle | None = None
    user_databases: AbilityToggle | None = None
    browser: BrowserAbility | None = None


class AgentAbilitiesUpdateRequest(AgentAbilities):
    version: int | None = None


class AgentAbilitiesResponse(_Model):
    agent_id: str
    abilities: AgentAbilities
    version: int | None = None
    deprecations: list[FieldDeprecation] = Field(default_factory=list)


class AgentIncognito(_Model):
    """``enforced`` makes every session on the agent incognito: nothing is saved.
    Needs the Incognito agents role permission."""

    enforced: bool = False


class KnowledgeScopeRule(_Model):
    type: Literal["container", "document"]
    id: str
    name: str | None = None


class KnowledgeSourceScope(_Model):
    """``None`` means the whole source. ``include_only`` keeps only ``inclusions``;
    the default denylist keeps everything except ``exclusions``."""

    mode: Literal["denylist", "include_only"] | None = None
    inclusions: list[KnowledgeScopeRule] | None = None
    exclusions: list[KnowledgeScopeRule] | None = None


class AgentKnowledgeSourceAttachment(_Model):
    connector_id: str
    config: KnowledgeSourceScope | None = None


class AgentKnowledgeSource(_Model):
    connector_id: str
    config: KnowledgeSourceScope | None = None


class AgentKnowledgeSourceResponse(_Model):
    agent_id: str
    knowledge_source: AgentKnowledgeSource
    outcome: str


class AgentKnowledgeSourceDetachResponse(_Model):
    agent_id: str
    connector_id: str
    detached: bool = False


class AgentKnowledgeSourcesResponse(_Model):
    agent_id: str
    knowledge_sources: list[AgentKnowledgeSource] = Field(default_factory=list)


class AgentSubagentsResponse(_Model):
    agent_id: str
    subagent_ids: list[str] = Field(default_factory=list)
    changed: bool = False


class AgentDeleteResponse(_Model):
    agent_id: str
    deleted: bool = False


class TriggerCredentialSelector(_Model):
    model_config = ConfigDict(extra="forbid")
    secret_id: str = Field(min_length=1)
    is_personal_credential: bool = True


class IntegrationTriggerConfig(_Model):
    model_config = ConfigDict(extra="forbid")
    operator_name: str = Field(min_length=1)
    parameters: dict[str, Any] = Field(default_factory=dict)
    credentials_to_use: dict[str, TriggerCredentialSelector] = Field(default_factory=dict)


class TriggerOperatorParameter(_Model):
    name: str
    data_type: str = "string"
    description: str = ""
    required: bool = False
    default_value: Any = None
    is_dynamic: bool = False
    is_hidden: bool = False


class TriggerOperator(_Model):
    name: str
    display_name: str
    version: str
    description: str = ""
    category: str = ""
    credential_types: list[str] = Field(default_factory=list)
    parameters: list[TriggerOperatorParameter] = Field(default_factory=list)


class TriggerOperatorsResponse(_Model):
    operators: list[TriggerOperator] = Field(default_factory=list)


class IntegrationTriggerPayload(_Model):
    operator_name: str
    operator_version: str
    parameters: dict[str, Any] = Field(default_factory=dict)


class AgentTriggerCreateRequest(_Model):
    """``schedule`` takes exactly one of ``cron_expression`` or ``run_at`` (ISO 8601);
    ``webhook`` takes only ``prompt`` and returns ``webhook_url`` once, on create."""

    type: Literal["schedule", "webhook", "integration"]
    prompt: str
    name: str | None = None
    cron_expression: str | None = None
    run_at: str | None = None
    timezone: str | None = None
    pass_raw_data: bool | None = None
    enabled: bool | None = None
    max_failures: int | None = None
    model_name: str | None = None
    reasoning_effort: str | None = None
    integration: IntegrationTriggerConfig | None = None

    @model_validator(mode="after")
    def _integration_matches_type(self) -> AgentTriggerCreateRequest:
        if (self.type == "integration") != (self.integration is not None):
            raise ValueError("integration configuration is required only for integration triggers")
        if self.integration is not None and any(
            value is not None for value in (self.cron_expression, self.run_at, self.timezone)
        ):
            raise ValueError("integration triggers do not take schedule fields")
        return self


class AgentTriggerUpdateRequest(_Model):
    """``name``, ``prompt``, ``enabled`` and ``max_failures`` apply to any trigger; the
    schedule fields only to ``schedule`` triggers. Replacing an active integration configuration
    requires an explicit ``enabled`` choice; the server checks its current activation state."""

    _CLEARED_BY_NONE = frozenset({"model_name", "reasoning_effort"})

    prompt: str | None = None
    name: str | None = None
    cron_expression: str | None = None
    run_at: str | None = None
    timezone: str | None = None
    pass_raw_data: bool | None = None
    enabled: bool | None = None
    max_failures: int | None = None
    model_name: str | None = None
    reasoning_effort: str | None = None
    account: str | None = None
    integration: IntegrationTriggerConfig | None = None


class AgentTrigger(_Model):
    id: str
    agent_id: str
    type: str
    name: str | None = None
    prompt: str | None = None
    cron_expression: str | None = None
    run_at: str | None = None
    timezone: str | None = None
    pass_raw_data: bool | None = None
    enabled: bool = False
    status: str | None = None
    max_failures: int | None = None
    model_name: str | None = None
    reasoning_effort: str | None = None
    webhook_url: str | None = None
    created_at: str | None = None
    last_run_at: str | None = None
    integration: IntegrationTriggerPayload | None = None


class TriggerBackgroundTask(_Model):
    type: str | None = None
    window_start: str | None = None
    window_end: str | None = None
    source_outcomes: list[dict[str, Any]] | None = None
    external_delivery_outcomes: dict[str, dict[str, Any]] | None = None
    suggested_action_ids: list[str] | None = None
    skip_reason: str | None = None
    meeting_reference: dict[str, Any] | None = None


class AgentTriggerRun(_Model):
    gummie_trigger_run_id: str
    interaction_id: str | None = None
    state: str
    name: str | None = None
    message_id: str | None = None
    continuation_mode: str | None = None
    created_ts: str | None = None
    finished_ts: str | None = None
    duration_ms: int | None = None
    credit_cost: float | None = None
    delivery_refusal: str | None = None
    background_task: TriggerBackgroundTask | None = None


class AgentTriggerRunsResponse(_Model):
    items: list[AgentTriggerRun] = Field(default_factory=list)
    next_cursor: str | None = None


class TriggerPollDay(_Model):
    date: str
    checks: int
    poll_credits: float
    poll_mcp_credits: float


class AgentTriggerStatsResponse(_Model):
    run_count: int
    last_run_ts: str | None = None
    run_credits: float
    poll_credits: float
    poll_mcp_credits: float | None = None
    total_credits: float
    poll_days: list[TriggerPollDay] | None = None


class AgentTriggerResponse(_Model):
    trigger: AgentTrigger


class AgentTriggersResponse(_Model):
    agent_id: str
    triggers: list[AgentTrigger] = Field(default_factory=list)
    next_cursor: str | None = None


class AgentTriggerWebhookUrlResponse(_Model):
    agent_id: str
    trigger_id: str
    webhook_url: str | None = None


class AgentTriggerDeleteResponse(_Model):
    agent_id: str
    trigger_id: str
    deleted: bool = False


class SharedAgentTrigger(AgentTrigger):
    is_shared: bool = False
    my_trigger_id: str | None = None
    accounts_needed: list[str] = Field(default_factory=list)
    parameters_needed: list[str] = Field(default_factory=list)
    timezone_needed: bool = False


class SharedAgentTriggerListResponse(_CursorPage):
    data: list[SharedAgentTrigger] = Field(default_factory=list)


class SharedAgentTriggerSubscribeRequest(_Model):
    credentials_to_use: dict[str, TriggerCredentialSelector] = Field(default_factory=dict)
    parameters: dict[str, Any] = Field(default_factory=dict)
    timezone: str | None = None


class AgentTriggerInvite(_Model):
    id: str
    email: str | None = None
    status: str
    created_at: str | None = None


class AgentTriggerInviteListResponse(_CursorPage):
    data: list[AgentTriggerInvite] = Field(default_factory=list)


class AgentTriggerInviteResult(_Model):
    email: str
    outcome: str
    invite_id: str | None = None
    granted_agent_access: bool = False


class AgentTriggerInvitesResponse(_Model):
    results: list[AgentTriggerInviteResult] = Field(default_factory=list)


class AgentAppRule(_Model):
    id: str
    name: str | None = None
    description: str | None = None
    status: str | None = None
    server_id: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    priority: int | None = None


class AgentAppRulesResponse(_Model):
    agent_id: str
    app_rules: list[AgentAppRule] = Field(default_factory=list)


class AgentAppRuleConfig(_Model):
    check_type: str | None = None
    action: str | None = None
    server_id: str | None = None
    tool_names: list[str] | None = None
    conditions: str | None = None
    condition_kind: str | None = None
    action_config: dict[str, Any] | None = None


class AgentAppRuleCreateRequest(_Model):
    name: str
    description: str | None = None
    status: str | None = None
    server_id: str | None = None
    config: AgentAppRuleConfig | None = None
    priority: int | None = None


class AgentAppRuleUpdateRequest(_Model):
    _CLEARED_BY_NONE = frozenset({"description", "server_id"})

    id: str | None = None
    name: str | None = None
    description: str | None = None
    status: str | None = None
    server_id: str | None = None
    config: AgentAppRuleConfig | None = None
    priority: int | None = None


class AgentAppRuleResponse(_Model):
    agent_id: str
    app_rule: AgentAppRule


class AgentAppRuleDeleteResponse(_Model):
    agent_id: str
    rule_id: str
    deleted: bool = False


class PerformanceTotals(_Model):
    tasks: int
    people: int
    credits: float
    credits_per_task: float


class PerformancePoint(_Model):
    date: str
    tasks: int
    credits: float


class PerformanceRow(_Model):
    id: str | None = None
    name: str | None = None
    tasks: int | None = None
    uses: int | None = None
    failed: int | None = None
    credits: float | None = None
    polling_credits: float | None = None
    needs_reconnect: bool | None = None


class PerformanceChangeCost(_Model):
    tasks: int
    credits: float


class PerformanceChangeItem(_Model):
    kind: str
    action: str | None = None
    id: str | None = None
    name: str | None = None


class PerformanceChange(_Model):
    changed_at: str
    changed_by: str | None = None
    items: list[PerformanceChangeItem] = Field(default_factory=list)
    before: PerformanceChangeCost | None = None
    after: PerformanceChangeCost | None = None


class AgentPerformance(_Model):
    totals: PerformanceTotals
    previous_totals: PerformanceTotals
    chart: list[PerformancePoint] = Field(default_factory=list)
    by: dict[str, list[PerformanceRow]] = Field(default_factory=dict)
    changes: list[PerformanceChange] | None = None
    hidden: list[str] = Field(default_factory=list)
    available_from: str | None = None


class AgentCredits(_Model):
    source: str
    monthly_credit_limit: int | None = None
    used: int | None = None
    resets_at: str | None = None


class AgentCreditSource(_Model):
    source: str


class AgentReflectionSummary(_Model):
    id: str
    title: str | None = None
    status: str
    change_type: str | None = None
    wasted_credits: float | None = None
    created_at: str | None = None


class AgentReflectionListResponse(_CursorPage):
    data: list[AgentReflectionSummary] = Field(default_factory=list)


class ReflectionChange(_Model):
    target: str | None = None
    before: str | dict[str, Any] | None = None
    after: str | dict[str, Any] | None = None


class ReflectionResult(_Model):
    session_id: str | None = None
    agent_version_id: str | None = None
    problem_returned: bool | None = None


class AgentReflection(AgentReflectionSummary):
    rationale: str | None = None
    expected_impact: str | None = None
    change: ReflectionChange | None = None
    session_count: int = 0
    session_ids: list[str] = Field(default_factory=list)
    result: ReflectionResult | None = None


class AgentReflectionApproval(_Model):
    outcome: str
    reflection: AgentReflection
    session_id: str | None = None


class AgentActivity(_Model):
    id: str
    server_id: str
    tool_name: str
    status: str
    message: str | None = None
    session_id: str | None = None
    duration_ms: int | None = None
    created_at: str


class AgentActivityListResponse(_CursorPage):
    data: list[AgentActivity] = Field(default_factory=list)
    available_from: str | None = None


class AgentChannelKind(str, Enum):
    EMAIL = "email"
    HOSTING = "hosting"
    IMESSAGE = "imessage"
    SLACK = "slack"
    SLACK_BOT = "slack_bot"
    TEAMS = "teams"


class AgentChannel(_Model):
    type: AgentChannelKind | str

    @field_validator("type", mode="before")
    @classmethod
    def _known_kind(cls, value: Any) -> Any:
        try:
            return AgentChannelKind(value)
        except ValueError:
            return value

    id: str | None = None
    name: str | None = None
    address: str | None = None
    enabled: bool


class AgentChannelListResponse(_CursorPage):
    data: list[AgentChannel] = Field(default_factory=list)


class AgentSlackChannelOption(_Model):
    id: str
    name: str
    is_private: bool = False


class AgentSlackChannelOptionListResponse(_CursorPage):
    data: list[AgentSlackChannelOption] = Field(default_factory=list)


class AgentSlackBotMembership(_Model):
    status: str
    is_private: bool | None = None


class AgentSlackBot(_Model):
    id: str
    name: str | None = None
    workspace_id: str | None = None
    workspace_name: str | None = None
    is_default: bool = False
    tasks: int = 0
    last_used_at: str | None = None
    connected_at: str | None = None


class AgentSlackBotListResponse(_CursorPage):
    data: list[AgentSlackBot] = Field(default_factory=list)


class AgentSlackBotOption(_Model):
    id: str
    name: str | None = None
    workspace_name: str | None = None
    unavailable_reason: str | None = None
    connected_agent_id: str | None = None
    connected_agent_name: str | None = None


class AgentSlackBotOptionListResponse(_CursorPage):
    data: list[AgentSlackBotOption] = Field(default_factory=list)


class AgentSlackBotAccount(_Model):
    id: str
    workspace_id: str
    workspace_name: str
    can_create_bots: bool = False


class AgentSlackBotAccountListResponse(_CursorPage):
    data: list[AgentSlackBotAccount] = Field(default_factory=list)


class AgentSlackBotCreateRequest(_Model):
    id: str | None = None
    name: str
    handle: str
    description: str | None = None
    scopes: list[str] | None = None
    account_id: str
    team_id: str | None = None


class AgentSlackBotInstall(_Model):
    id: str
    status: str
    install_url: str | None = None


class AgentConnection(_Model):
    server_id: str
    type: str
    name: str | None = None
    status: str
    message: str | None = None
    account: str | None = None
    scope: str | None = None
    gumloop_auth_url: str | None = None


class AgentConnectionsResponse(_Model):
    agent_id: str
    connections: list[AgentConnection] = Field(default_factory=list)


class AgentEnvironmentVariable(_Model):
    name: str
    secret_id: str
    secret_name: str | None = None
    type: str | None = None


class AgentEnvironmentVariablesResponse(_Model):
    agent_id: str
    scope: str
    environment_variables: list[AgentEnvironmentVariable] = Field(default_factory=list)


class AgentRegistryListing(_Model):
    platform: str
    status: str
    status_reason: str | None = None
    registry_ref: str | None = None
    record_ref: str | None = None
    published_version_id: str | None = None
    published_by_user_id: str | None = None
    has_unpublished_changes: bool = False
    updated_at: str | None = None
    synced_at: str | None = None


class AgentRegistryResponse(_Model):
    agent_id: str
    listing: AgentRegistryListing | None = None


class AgentScheduledReportDestination(_Model):
    destination_type: str
    destination_id: str


class AgentScheduledReportMember(_Model):
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None


class AgentScheduledReport(_Model):
    report_type: str
    enabled: bool = False
    cadence: str | None = None
    destinations: list[AgentScheduledReportDestination] = Field(default_factory=list)
    members: dict[str, AgentScheduledReportMember] = Field(default_factory=dict)


class AgentScheduledReportUpdateRequest(_Model):
    cadence: str
    enabled: bool
    destinations: list[AgentScheduledReportDestination]


class AgentScheduledReportTestResponse(_Model):
    queued: bool
    channels: list[str] = Field(default_factory=list)


class AgentServiceAccountExecutionResponse(_Model):
    agent_id: str
    slack: bool
    teams: bool


class AgentSessionVisibilityResponse(_Model):
    agent_id: str
    session_visibility: str
    is_set_by_organization: bool = False


class AgentOwnershipClaimResponse(_Model):
    agent_id: str
    owner_user_id: str
    changed: bool = False


class AgentUserSetting(_Model):
    id: str
    value: str | None = None
    options: list[str] = Field(default_factory=list)
    needs_trigger_choice: bool = False


class AgentUserSettingsResponse(_Model):
    agent_id: str
    settings: list[AgentUserSetting] = Field(default_factory=list)


class AgentTriggerRunResponse(_Model):
    agent_id: str
    trigger_id: str
    session_id: str


class AgentTriggerSharing(_Model):
    trigger_id: str
    is_shared: bool


class AgentTriggerCopy(_Model):
    id: str
    enabled: bool
    status: str | None = None
    created_at: str | None = None
    creator: CreatorPayload | None = None


class AgentTriggerCopyListResponse(_CursorPage):
    data: list[AgentTriggerCopy] = Field(default_factory=list)


class AgentWikiFactDeleteResponse(_Model):
    agent_id: str
    fact_id: str
    deleted: bool = False


class PulseSource(_Model):
    title: str | None = None
    url: str | None = None
    server_id: str | None = None


class PulseActionDetail(_Model):
    label: str
    value: str | None = None


class PulseActionTool(_Model):
    label: str
    server_id: str
    tool_name: str


class PulseAction(_Model):
    id: str
    type: str | None = None
    status: str
    title: str
    message: str | None = None
    editable_text: str | None = None
    tool: PulseActionTool | None = None
    details: list[PulseActionDetail] = Field(default_factory=list)
    due_at: str | None = None
    session_id: str | None = None


class PulseUpdate(_Model):
    id: str
    type: str
    status: str
    closed_reason: str | None = None
    urgent: bool = False
    title: str
    summary: str
    next_step: str | None = None
    actions: list[PulseAction] = Field(default_factory=list)
    sources: list[PulseSource] = Field(default_factory=list)
    session_id: str | None = None
    created_at: str | None = None


class PulseFeedResponse(_Model):
    morning_brief: PulseUpdate | None = None
    meeting_preps: list[PulseUpdate] = Field(default_factory=list)
    updates: list[PulseUpdate] = Field(default_factory=list)


class PulseUpdateListResponse(_CursorPage):
    data: list[PulseUpdate] = Field(default_factory=list)


class PulseUpdateStatusResponse(_Model):
    id: str
    status: str
    closed_reason: str | None = None


class PulseSessionResponse(_Model):
    session_id: str


class PulseAcceptResponse(_Model):
    id: str
    status: str
    session_id: str | None = None
    queue_position: int | None = None
    result: Any = None


class PulseActionStatusResponse(_Model):
    id: str
    status: str


class PulseSettingsUpdateRequest(_Model):
    _CLEARED_BY_NONE = frozenset({"meeting_prep", "model_name"})

    enabled: bool | None = None
    meeting_prep: dict[str, Any] | None = None
    delivery: dict[str, list[str]] | None = None
    model_name: str | None = None


class PulseSettingsResponse(_Model):
    enabled: bool
    meeting_prep: dict[str, Any] | None = None
    delivery: dict[str, Any] = Field(default_factory=dict)
    model_name: str | None = None


class AgentCreateRequest(_Model):
    name: str
    model_name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    tools: list[AgentTool] = Field(default_factory=list)
    resources: list[dict[str, Any]] = Field(default_factory=list)
    skill_ids: list[str] | None = None
    knowledge_sources: list[AgentKnowledgeSourceAttachment] | None = None
    metadata: AgentMetadata | None = None
    folder_id: str | None = None
    is_active: bool = True
    agent_id: str | None = None
    team_id: str | None = None
    incognito: bool = False


class AgentUpdateRequest(_Model):
    """``version`` is optional optimistic concurrency: send the ``version`` you read and
    the update is refused with ``agent_version_conflict`` if the agent changed since."""

    _CLEARED_BY_NONE = frozenset({"folder_id"})

    name: str | None = None
    model_name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    tools: list[AgentTool] | None = None
    resources: list[dict[str, Any]] | None = None
    metadata: AgentMetadata | None = None
    is_active: bool | None = None
    team_id: str | None = None
    folder_id: str | None = None
    attach_skill_ids: list[str] | None = None
    detach_skill_ids: list[str] | None = None
    attach_knowledge_sources: list[AgentKnowledgeSourceAttachment] | None = None
    detach_knowledge_source_ids: list[str] | None = None
    version: int | None = None


class Agent(_Model):
    id: str
    name: str
    description: str | None = None
    team_id: str | None = None
    is_active: bool = False
    tools: list[AgentTool] = Field(default_factory=list)
    resources: list[dict[str, Any]] = Field(default_factory=list)
    skill_ids: list[str] | None = None
    abilities: AgentAbilities | None = None
    incognito: AgentIncognito = Field(default_factory=AgentIncognito)
    knowledge_sources: list[AgentKnowledgeSource] | None = None
    triggers: list[AgentTrigger] | None = None
    version: int | None = None
    metadata: AgentMetadata = Field(default_factory=AgentMetadata)
    model_name: str | None = None
    system_prompt: str | None = None
    folder_id: str | None = None
    type: str | None = None
    created_at: str | None = None
    last_used_at: str | None = None
    last_updated_at: str | None = None
    active_trigger_count: int | None = None
    creator: CreatorPayload | None = None


class AgentSkillsResponse(_Model):
    agent_id: str
    skill_ids: list[str] = Field(default_factory=list)
    attached: list[str] = Field(default_factory=list)
    detached: list[str] = Field(default_factory=list)
    already_attached: list[str] = Field(default_factory=list)
    already_detached: list[str] = Field(default_factory=list)


class AgentMcpServerResponse(_Model):
    agent_id: str
    mcp_server: AgentTool | None = None
    created: bool = False
    auth_status: str | None = None
    version: int | None = None


class AgentMcpServerDetachResponse(_Model):
    agent_id: str
    server_id: str
    detached: bool = False


class AgentMcpServersResponse(_Model):
    agent_id: str
    mcp_servers: list[AgentTool] = Field(default_factory=list)


class AgentResponse(_Model):
    agent: Agent
    deprecations: list[FieldDeprecation] = Field(default_factory=list)


class AgentListResponse(_Model):
    agents: list[Agent] = Field(default_factory=list)
    next_cursor: str | None = None


class AgentVersionKnowledgeSource(_Model):
    connector_id: str
    config: dict[str, Any] | None = None


class AgentVersionComposition(_Model):
    complete: bool
    schema_version: int | None = None
    name: str
    description: str | None = None
    model_name: str
    system_prompt: str | None = None
    tools: list[dict[str, Any]] = Field(default_factory=list)
    resources: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    skill_ids: list[str] | None = None
    skill_version_ids: dict[str, str] = Field(default_factory=dict)
    knowledge_sources: list[AgentVersionKnowledgeSource] | None = None


class AgentVersionSummary(_Model):
    id: str
    agent_id: str
    major_version: int
    name: str
    is_deployed: bool | None = None
    created_at: str | None = None
    creator: CreatorPayload | None = None


class AgentVersion(AgentVersionSummary):
    composition: AgentVersionComposition


class AgentVersionTextHunk(_Model):
    old_start: int
    old_end: int
    new_start: int
    new_end: int
    old_text: str
    new_text: str


class AgentVersionFieldChange(_Model):
    field: str
    status: str
    old_value: Any
    new_value: Any


class AgentVersionTextFieldChange(_Model):
    field: str
    status: str
    text_hunks: list[AgentVersionTextHunk]


class AgentVersionCollectionItemChange(_Model):
    identity: dict[str, Any]
    status: str
    old_position: int | None = None
    new_position: int | None = None
    old_value: Any = None
    new_value: Any = None
    field_changes: list[AgentVersionFieldChange] = Field(default_factory=list)


class AgentVersionSkillChange(_Model):
    skill_id: str
    status: str


class AgentVersionKnowledgeSourceChange(_Model):
    connector_id: str
    status: str
    old_config: Any
    new_config: Any
    field_changes: list[AgentVersionFieldChange] = Field(default_factory=list)


class AgentVersionChanges(_Model):
    base_version_id: str
    attachment_changes_complete: bool
    field_changes: list[AgentVersionTextFieldChange | AgentVersionFieldChange] = Field(default_factory=list)
    tool_changes: list[AgentVersionCollectionItemChange] = Field(default_factory=list)
    skill_changes: list[AgentVersionSkillChange] = Field(default_factory=list)
    knowledge_source_changes: list[AgentVersionKnowledgeSourceChange] = Field(default_factory=list)


class AgentVersionResponse(_Model):
    version: AgentVersion
    changes: AgentVersionChanges | None = None


class AgentVersionsResponse(_Model):
    versions: list[AgentVersionSummary] = Field(default_factory=list)
    next_cursor: str | None = None


class AgentMoveResponse(AgentResponse):
    deleted_trigger_count: int | None = None
    unshared_skill_ids: list[str] = Field(default_factory=list)


class AgentVersionUnrestoredSkill(_Model):
    skill_id: str
    name: str | None = None
    reason: str


class AgentVersionDeployResponse(AgentResponse):
    disconnected_tools: list[str] = Field(default_factory=list)
    restored_skill_ids: list[str] = Field(default_factory=list)
    unrestored_skills: list[AgentVersionUnrestoredSkill] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Model types
# ---------------------------------------------------------------------------


class ModelListResponse(_Model):
    model_groups: list[dict[str, Any]] = Field(default_factory=list)


class ModelRouteRequest(_Model):
    input: str | list[Any] | None = None
    message: str | list[Any] | None = None
    models: list[str] | None = None
    history: list[dict[str, Any]] | None = None
    agent: dict[str, Any] | None = None
    team_id: str | None = None


class ModelRouteCandidate(_Model):
    requested_model: str
    model: str
    lanes: list[str] = Field(default_factory=list)
    lane_basis: str | None = None
    status: str


class ModelRouteDecision(_Model):
    model: str
    lane: str
    verdict_lane: str
    adjustment: str | None = None
    reasoning_effort: str | None = None
    fallback_models: list[str] = Field(default_factory=list)
    fail_closed: bool = False


class ModelRouteResponse(_Model):
    router: str
    route: ModelRouteDecision
    candidates: list[ModelRouteCandidate] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Team types
# ---------------------------------------------------------------------------


class Team(_Model):
    id: str
    name: str


class TeamsResponse(_Model):
    teams: list[Team] = Field(default_factory=list)


class Folder(_Model):
    id: str
    name: str
    parent_folder_id: str | None = None


class FoldersResponse(_Model):
    folders: list[Folder] = Field(default_factory=list)


class BrowserProfileSite(_Model):
    domain: str
    cookie_count: int = 0
    updated_ts: str | None = None


class BrowserProfile(_Model):
    profile_id: str
    owner_id: str
    owner_scope: str
    name: str
    is_default: bool = False
    version: int = 0
    sites: list[BrowserProfileSite] = Field(default_factory=list)
    size_bytes: int = 0
    has_storage: bool = False
    created_by_user_id: str | None = None
    created_ts: str | None = None
    updated_ts: str | None = None
    last_used_ts: str | None = None


class BrowserProfilesResponse(_Model):
    profiles: list[BrowserProfile] = Field(default_factory=list)


class BrowserProfileImportSummary(_Model):
    site: str | None = None
    cookie_count: int
    skipped: int = 0
    sites: list[str] = Field(default_factory=list)


class BrowserProfileImportResponse(_Model):
    profile: BrowserProfile
    imported: BrowserProfileImportSummary


class BrowserProfileCreateRequest(_Model):
    name: str = Field(min_length=1, max_length=255, pattern=r"\S")


class BrowserProfileUpdateRequest(_Model):
    name: str | None = Field(default=None, min_length=1, max_length=255, pattern=r"\S")
    is_default: Literal[True] | None = None

    @model_validator(mode="after")
    def _has_changes(self) -> BrowserProfileUpdateRequest:
        if self.name is None and self.is_default is None:
            raise ValueError("Pass name or is_default=True to update a browser profile.")
        return self


class BrowserProfileDeleteResponse(_Model):
    status: Literal["success"]


class CustomProxy(_Model):
    """A machine the agent browser can exit through. Each ``kind`` ("cli",
    "tailscale") adds its own fields."""

    id: str
    name: str
    kind: str
    is_default: bool = False


class CliCustomProxyRegisterRequest(_Model):
    kind: Literal["cli"] = "cli"
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    # The personal proxy key's raw Ed25519 public key, in unpadded base64url.
    public_key: str = Field(min_length=1, max_length=64)
    machine_name: str = Field(min_length=1, max_length=255, pattern=r"\S")
    cli_version: str = Field(min_length=1, max_length=50)


class CliCustomProxyRegistration(_Model):
    custom_proxy: CustomProxy
    # The linked proxy gateway's WebSocket. Sign-in tokens name it as their audience.
    gateway_url: str


class CustomProxyList(_Model):
    # The default first, then oldest first.
    custom_proxies: list[CustomProxy]
    # The most personal proxies the user may have.
    limit: int


class CustomProxyResponse(_Model):
    custom_proxy: CustomProxy


class CustomProxyGatewayToken(_Model):
    # Opaque to the CLI, which puts it in its sign-in tokens. It expires after an hour.
    gateway_token: str
    # ISO 8601. Older backends leave it out.
    expires_at: str | None = None


MAX_SDP_OFFER_BYTES = 1024 * 1024


class VoiceSessionCreateRequest(_Model):
    session_id: str | None = Field(default=None, min_length=1, pattern=r"\S")
    offer_sdp: str = Field(min_length=1, pattern=r"\S")
    incognito: bool = False

    @field_validator("offer_sdp")
    @classmethod
    def validate_offer_size(cls, value: str) -> str:
        if len(value.encode("utf-8")) > MAX_SDP_OFFER_BYTES:
            raise ValueError("The SDP offer exceeds 1 MiB.")
        return value


class VoiceSessionStarted(_Model):
    voice_session_id: str
    session_id: str
    answer_sdp: str
    expires_at: int
    model: str
    voice: str
    transport: str
    transcript_settle_ms: int | None = None
    user_segment_gap_ms: int | None = None
    assistant_segment_gap_ms: int | None = None
    idle_timeout_ms: int | None = None


class VoiceSession(_Model):
    voice_session_id: str
    session_id: str
    status: str
    end_reason: str | None = None


class VoiceSessionEndResponse(_Model):
    status: Literal["ending"]


# ---------------------------------------------------------------------------
# Session types
# ---------------------------------------------------------------------------


class SessionCreateRequest(_Model):
    input: str | list[Any] | None = None
    message: str | list[Any] | None = None
    session_id: str | None = None
    agent_version_id: str | None = None
    trace_session_id: str | None = None
    name: str | None = None
    metadata: dict[str, Any] | None = None
    stream: bool = False
    incognito: bool = False
    model_name: str | None = None
    reasoning_effort: str | None = None
    fallback_models: list[str] | None = None


class SessionAttachment(_Model):
    file_name: str
    media_type: str | None = None


class SessionFileResponse(SessionAttachment):
    size: int


class SessionApprovalFormResponse(_Model):
    values: dict[str, Any] = Field(default_factory=dict)


class SessionApprovalResponseItem(_Model):
    action_request_id: str
    action: Literal["accept", "reject"]
    reason: str | None = None
    response: SessionApprovalFormResponse | None = None


class SessionApprovalsRequest(_Model):
    approval_responses: list[SessionApprovalResponseItem] = Field(min_length=1, max_length=20)


class SessionContinueRequest(_Model):
    input: str | list[Any] | None = None
    message: str | list[Any] | None = None
    stream: bool = False
    attachments: list[SessionAttachment] | None = None
    approval_responses: list[SessionApprovalResponseItem] | None = None
    delivery: Literal["immediate", "queued"] = "immediate"
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=256, pattern=r"^[!-~]+\z")

    @model_validator(mode="after")
    def validate_delivery(self) -> SessionContinueRequest:
        if self.delivery == "queued":
            content = self.input if self.input is not None else self.message
            if isinstance(content, list):
                texts = []
                for part in content:
                    if isinstance(part, str):
                        texts.append(part)
                    elif (
                        isinstance(part, dict)
                        and part.get("type") in ("text", "input_text")
                        and isinstance(part.get("text"), str)
                    ):
                        texts.append(part["text"])
                    else:
                        raise ValueError("queued delivery supports only text input")
                content = "\n".join(text for text in texts if text)
            if not isinstance(content, str) or not content.strip():
                raise ValueError("input or message is required for queued delivery")
            if self.input is not None:
                self.input = content
            else:
                self.message = content
            if self.stream or getattr(self, "attachments", None) or getattr(self, "approval_responses", None):
                raise ValueError("queued delivery does not support streaming, attachments, or approvals")
        elif self.idempotency_key is not None:
            raise ValueError("idempotency_key requires queued delivery")
        return self


class SessionUpdateRequest(_Model):
    name: str


class MessagePayload(_Model):
    id: str | None = None
    role: str | None = None
    content: str | None = None
    created_at: str | None = None
    creator_id: str | None = None
    parts: list[dict[str, Any]] | None = None

    @property
    def text(self) -> str:
        if isinstance(self.content, str) and self.content:
            return self.content
        return "\n\n".join(part["text"] for part in self.parts or [] if part.get("type") == "text" and part.get("text"))

    @property
    def files(self) -> list[dict[str, Any]]:
        return [
            part["file"]
            for part in self.parts or []
            if part.get("type") == "file" and isinstance(part.get("file"), dict)
        ]


class SessionToolCredits(_Model):
    name: str
    server_id: str | None = None
    credits: float


class SessionCreditBreakdown(_Model):
    session_id: str | None = None
    agent_id: str | None = None
    name: str | None = None
    credits: float
    by_kind: dict[str, float] = Field(default_factory=dict)
    tools: list[SessionToolCredits] = Field(default_factory=list)
    waived_credits: float = 0
    subagents: list[SessionCreditBreakdown] = Field(default_factory=list)


class SessionUsage(_Model):
    credit_cost: float | None = None
    tool_credit_cost: float | None = None
    flow_credit_cost: float | None = None
    compute_credit_cost: float | None = None
    platform_credit_cost: float | None = None
    voice_credit_cost: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    breakdown: SessionCreditBreakdown | None = None


class SessionProvenance(_Model):
    connection: str
    oauth_client_id: str
    auth_subject: str
    token_jti: str
    mcp_resource: str
    oauth_client_name: str | None = None
    redirect_origin: str | None = None
    product: str | None = None


class PendingApproval(_Model):
    action_request_id: str | None = None
    type: str
    title: str | None = None
    reason: str | None = None
    recipient_user_id: str | None = None
    tool_name: str | None = None
    server_label: str | None = None
    display_fields: list[list[str]] | None = None
    questions: list[dict[str, Any]] | None = None


class Session(_Model):
    id: str
    agent_id: str
    name: str | None = None
    type: str | None = None
    parent_session_id: str | None = None
    state: str | None = None
    messages: list[MessagePayload] = Field(default_factory=list)
    messages_next_cursor: str | None = None
    created_at: str | None = None
    agent_name: str | None = None
    agent_team_id: str | None = None
    agent_creator_user_id: str | None = None
    agent_icon_url: str | None = None
    agent_tools: list[dict[str, Any]] = Field(default_factory=list)
    participants: dict[str, dict[str, Any]] = Field(default_factory=dict)
    creator: CreatorPayload | None = None
    usage: SessionUsage | None = None
    provenance: SessionProvenance | None = None
    response: str | None = None
    response_files: list[dict[str, Any]] = Field(default_factory=list)
    incognito: bool = False
    pending_approvals: list[PendingApproval] | None = None
    agent_version_id: str | None = None
    models_used: list[str] | None = None
    model_refusal: str | None = None


class SessionMessageReceipt(_Model):
    message_id: str
    status: Literal["accepted"]


class SessionResponse(_Model):
    session: Session
    queue_position: int | None = None


class SessionApprovalResult(_Model):
    action_request_id: str
    action: str
    outcome: str


class SessionApprovalsResponse(_Model):
    session: Session
    results: list[SessionApprovalResult]
    stream_cursor: str | None = None


class SessionListResponse(_Model):
    sessions: list[Session] = Field(default_factory=list)
    next_cursor: str | None = None


class SessionMessageListResponse(_CursorPage):
    data: list[MessagePayload] = Field(default_factory=list)


class QueuedMessage(_Model):
    id: str
    input: str | None = None
    state: str
    position: int
    created_at: str | None = None
    updated_at: str | None = None


class SessionQueueResponse(_Model):
    queue: list[QueuedMessage]


class SessionDeleteResponse(_Model):
    session_id: str
    deleted: bool = False


class SessionSubagent(_Model):
    session_id: str
    agent_id: str | None = None
    agent_name: str | None = None
    name: str | None = None
    state: str | None = None
    error_message: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    stopped_at: str | None = None


class SessionSubagentListResponse(_CursorPage):
    data: list[SessionSubagent] = Field(default_factory=list)


class SessionEvaluationTagsResponse(_Model):
    session_id: str
    applied_tags: list[str] = Field(default_factory=list)


class SessionQueuedMessageResponse(SessionQueueResponse):
    queued_message: QueuedMessage


class StreamEvent(_Model):
    type: str | None = None
    data: Any = None
    stream_cursor: str | None = None
    final: bool | None = None
    # Wire format uses camelCase on these two; surface snake_case attributes
    # to callers while still accepting the wire names on deserialize.
    finish_reason: str | None = Field(default=None, validation_alias="finishReason")
    error: str | None = None
    error_details: dict[str, Any] | None = Field(default=None, exclude=True)

    @model_validator(mode="before")
    @classmethod
    def _structured_error(cls, value: Any) -> Any:
        if isinstance(value, dict) and isinstance(value.get("error"), dict):
            details = value["error"]
            return {**value, "error": details.get("message") or json.dumps(details), "error_details": details}
        return value

    @model_serializer(mode="wrap")
    def _serialize_event(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data = handler(self)
        if self.error_details is not None and "error" in data:
            data["error"] = self.error_details
        return data

    error_message: str | None = Field(default=None, validation_alias="errorMessage")


# ---------------------------------------------------------------------------
# Skill types
# ---------------------------------------------------------------------------


class Skill(_Model):
    id: str
    name: str
    description: str
    team_id: str
    created_at: str | None = None
    updated_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    usage_count: int | None = None
    view_count: int | None = None
    last_used_at: str | None = None
    version_id: str | None = None
    major_version: int | None = None
    is_deployed: bool | None = None
    version_created_at: str | None = None
    can_edit: bool | None = None
    read_only_reason: str | None = None
    creator: CreatorPayload | None = None


class SkillListResponse(_Model):
    skills: list[Skill] = Field(default_factory=list)
    next_cursor: str | None = None
    total_count: int | None = None


class SkillResponse(_Model):
    skill: Skill


class SkillDetail(Skill):
    files: list[str] = Field(default_factory=list)


class SkillDetailResponse(_Model):
    skill: SkillDetail


class SkillUserUsage(_Model):
    id: str
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    uses: int


class SkillAgentUsage(_Model):
    id: str
    name: str | None = None
    uses: int


class SkillUsedByResponse(_Model):
    skill_id: str
    people: list[SkillUserUsage] = Field(default_factory=list)
    agents: list[SkillAgentUsage] = Field(default_factory=list)


class SkillMoveAgent(_Model):
    id: str
    name: str | None = None


class SkillMovePreview(_Model):
    can_move: bool
    new_name: str
    agents_to_detach: list[SkillMoveAgent] = Field(default_factory=list)
    agents_kept: list[SkillMoveAgent] = Field(default_factory=list)
    hidden_agents_to_detach: int = 0
    hidden_agents_kept: int = 0
    agents_you_cannot_edit: int = 0
    shares_removed: int = 0
    keeps_organization_access: bool = False
    connectors_removed: list[str] = Field(default_factory=list)


class SkillMoveResponse(_Model):
    skill_id: str
    dry_run: bool
    name: str
    team_id: str
    version_id: str | None = None
    preview: SkillMovePreview | None = None


class SkillPromoteTeam(_Model):
    id: str
    name: str
    role: str


class SkillPromoteReview(_Model):
    review_id: str
    can_promote: bool
    name_conflict: bool = False
    repository: str | None = None
    branch: str | None = None
    organization_role: str | None = None
    teams: list[SkillPromoteTeam] = Field(default_factory=list)
    agents_losing_access: int = 0


class SkillPromoteResponse(_Model):
    skill_id: str
    source_id: str
    dry_run: bool
    version_id: str | None = None
    commit_sha: str | None = None
    review: SkillPromoteReview | None = None


class SkillGeneralAccessResponse(_Model):
    skill_id: str
    organization_id: str
    home_team_id: str | None = None
    access: str
    role: str | None = None


class SkillTeam(_Model):
    id: str
    name: str
    role: str


class SkillTeamsResponse(_Model):
    skill_id: str
    teams: list[SkillTeam] = Field(default_factory=list)


class SkillSource(_Model):
    id: str
    repository: str
    branch: str
    root_path: str
    skill_count: int = 0


class SkillSourcesResponse(_Model):
    skill_sources: list[SkillSource] = Field(default_factory=list)


class SkillSourceTeam(_Model):
    id: str
    name: str
    role: str


class SkillSourceTeamName(_Model):
    id: str
    name: str


class SkillSourceLatestImport(_Model):
    id: str
    commit_sha: str | None = None
    status: str
    error_code: str | None = None
    created_at: str | None = None


class SkillSourceWriteAccess(_Model):
    status: str
    reason: str | None = None


class SkillSourceDetail(SkillSource):
    organization_id: str
    team_id: str | None = None
    access: str
    role: str | None = None
    teams: list[SkillSourceTeam] = Field(default_factory=list)
    latest_import: SkillSourceLatestImport | None = None
    health: str
    created_by: CreatorPayload | None = None
    write_access: SkillSourceWriteAccess | None = None


class SkillSourceResponse(_Model):
    skill_source: SkillSourceDetail


class SkillSourceTeamGrant(_Model):
    team_id: str
    role: str | None = None


class SkillSourceAccess(_Model):
    access: str
    role: str | None = None
    teams: list[SkillSourceTeamGrant] | None = None


class SkillSourceCreateRequest(_Model):
    repository_id: str
    branch: str
    root_path: str | None = None
    access: SkillSourceAccess
    dry_run: bool | None = None
    commit_sha: str | None = None


class SkillSourceIssue(_Model):
    code: str
    path: str | None = None
    name: str | None = None
    source_id: str | None = None


class SkillSourcePreviewSkill(_Model):
    path: str
    name: str


class SkillSourcePreview(_Model):
    can_connect: bool
    skill_count: int = 0
    skills: list[SkillSourcePreviewSkill] = Field(default_factory=list)
    blockers: list[SkillSourceIssue] = Field(default_factory=list)
    warnings: list[SkillSourceIssue] = Field(default_factory=list)


class SkillSourceInitialImport(_Model):
    id: str
    status: str
    error_code: str | None = None
    started: bool = False


class SkillSourceCreateResponse(_Model):
    dry_run: bool
    source_id: str | None = None
    repository_id: str
    repository: str
    branch: str
    root_path: str
    commit_sha: str
    preview: SkillSourcePreview | None = None
    initial_import: SkillSourceInitialImport | None = None


class SkillSourceDeleteResponse(_Model):
    source_id: str
    skills: str
    affected_skill_count: int = 0


class SkillSourceSkill(_Model):
    id: str
    name: str
    description: str | None = None
    path: str
    version_id: str
    version_created_at: str | None = None
    access: str
    role: str | None = None
    teams: list[SkillSourceTeamName] = Field(default_factory=list)


class SkillSourceSkillListResponse(_CursorPage):
    data: list[SkillSourceSkill] = Field(default_factory=list)


class SkillSourceUsageDay(_Model):
    date: str
    runs: int


class SkillSourceUsageResponse(_Model):
    source_id: str
    timezone: str
    range_days: int
    period_start_at: str
    period_end_at: str
    total_runs: int
    previous_total_runs: int
    change_ratio: float | None = None
    daily: list[SkillSourceUsageDay] = Field(default_factory=list)


class SkillSourceRepository(_Model):
    id: str | None = None
    provider_repository_id: int
    repository: str
    name: str
    owner: str
    state: str
    default_branch: str


class SkillSourceRepositoryListResponse(_CursorPage):
    data: list[SkillSourceRepository] = Field(default_factory=list)
    github_discovery: str | None = None


class SkillSourceRepositoryResponse(_Model):
    repository: SkillSourceRepository


class SkillSourceBranch(_Model):
    name: str
    protected: bool = False


class SkillSourceBranchListResponse(_CursorPage):
    data: list[SkillSourceBranch] = Field(default_factory=list)
    default_branch: str | None = None


class SkillSourceImport(_Model):
    id: str
    source_id: str
    trigger: str
    commit_sha: str | None = None
    status: str
    error_code: str | None = None
    error: str | None = None
    created_at: str | None = None
    validation: dict[str, int | bool] = Field(default_factory=dict)
    creator: CreatorPayload | None = None


class SkillSourceImportDetail(SkillSourceImport):
    report: dict[str, Any] | None = None


class SkillSourceImportListResponse(_CursorPage):
    data: list[SkillSourceImport] = Field(default_factory=list)


class SkillSourceImportResponse(_Model):
    import_run: SkillSourceImportDetail


class SkillSourceTeamsResponse(_Model):
    source_id: str
    teams: list[SkillSourceTeam] = Field(default_factory=list)


class SkillSourceShareTargetsResponse(_Model):
    source_id: str
    teams: list[SkillSourceTeamName] = Field(default_factory=list)


class SkillRepositoryEditFile(_Model):
    path: str
    blob_sha: str
    editable: bool
    shared_target: bool


class SkillRepositoryDirectSave(_Model):
    status: str
    reason: str | None = None


class SkillRepositoryEditResponse(_Model):
    skill_id: str
    source_id: str
    branch: str
    root_path: str
    path: str
    commit_sha: str
    content_hash: str
    version_id: str
    version_content_hash: str
    files: list[SkillRepositoryEditFile] = Field(default_factory=list)
    direct_save: SkillRepositoryDirectSave


class SkillVersionSummary(_Model):
    id: str
    skill_id: str
    major_version: int
    is_deployed: bool | None = None
    created_at: str | None = None
    creator: CreatorPayload | None = None


class SkillVersionListResponse(_CursorPage):
    data: list[SkillVersionSummary] = Field(default_factory=list)


class SkillVersionFileChange(_Model):
    filename: str
    status: str


class SkillVersionChanges(_Model):
    base_version_id: str
    files: list[SkillVersionFileChange] = Field(default_factory=list)


class SkillVersionResponse(_Model):
    version: SkillVersionSummary
    changes: SkillVersionChanges | None = None


class SkillDeleteResponse(_Model):
    deleted: bool


class SkillDownloadResponse(_Model):
    download_url: str
    filename: str
    media_type: Literal["application/zip"]
    size: int | None = None
    id: str
    version_id: str | None = None
    major_version: int | None = None


# ---------------------------------------------------------------------------
# Skill Sync response types
# ---------------------------------------------------------------------------


class CliSyncOrganization(_Model):
    organization_id: str = Field(min_length=1)
    organization_name: str = Field(min_length=1)


class CliSyncManifest(_Model):
    algorithm: Literal["sha256"]
    format_version: Literal[1]
    hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    skill_count: int = Field(ge=0)


class CliSyncLimits(_Model):
    files_per_skill: Literal[1000]
    bytes_per_file: Literal[26214400]
    bundle_transfer_bytes: Literal[104857600]
    total_uncompressed_bytes: Literal[209715200]


class CliSyncPlanResponse(_Model):
    organization: CliSyncOrganization
    manifest: CliSyncManifest
    limits: CliSyncLimits
    skill_count: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_skill_counts(self) -> CliSyncPlanResponse:
        if self.skill_count != self.manifest.skill_count:
            raise ValueError("skill_count must match manifest.skill_count")
        return self


class CliSyncBundleSkill(_Model):
    skill_id: str = Field(min_length=1)
    install_name: str = Field(min_length=1)
    published_version_id: str = Field(min_length=1)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class CliSyncBundleManifest(_Model):
    organization: CliSyncOrganization
    manifest: CliSyncManifest
    limits: CliSyncLimits
    skills: list[CliSyncBundleSkill]

    @model_validator(mode="after")
    def validate_skill_inventory(self) -> CliSyncBundleManifest:
        if self.manifest.skill_count != len(self.skills):
            raise ValueError("manifest.skill_count must match skills")
        if self.skills != sorted(self.skills, key=lambda skill: skill.skill_id):
            raise ValueError("skills must be sorted by skill_id")

        skill_ids = [skill.skill_id for skill in self.skills]
        install_names = [skill.install_name for skill in self.skills]
        if len(skill_ids) != len(set(skill_ids)):
            raise ValueError("skill identities must be unique")
        if len(install_names) != len(set(install_names)):
            raise ValueError("install names must be unique")
        return self


# ---------------------------------------------------------------------------
# Brain types
# ---------------------------------------------------------------------------


class BrainSearchRequest(_Model):
    query: str
    limit: int | None = None
    source_type: list[str] | None = Field(default=None, min_length=1)


class BrainSearchResult(_Model):
    document_id: str | None = None
    source: str | None = None
    title: str | None = None
    content: str | None = None
    url: str | None = None
    score: float | None = None
    updated_at: str | None = None
    owner_name: str | None = None
    owner_email: str | None = None
    parent_title: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class BrainSearchResponse(_Model):
    results: list[BrainSearchResult] = Field(default_factory=list)


class BrainSourceCreateRequest(_Model):
    name: str
    source_type: str | None = None
    scope: str | None = None
    team_id: str | None = None
    require_approval: bool | None = None


class BrainSource(_Model):
    id: str
    name: str
    source_type: str
    status: str
    scope: str
    team_id: str | None = None
    created_by_user_id: str | None = None
    created_at: str | None = None


class BrainSourceResponse(_Model):
    source: BrainSource


class BrainSourceListResponse(_Model):
    sources: list[BrainSource] = Field(default_factory=list)
    next_cursor: str | None = None


class BrainSourceSyncResponse(_Model):
    source_id: str
    status: Literal["queued"]
    sync_run_id: str | None = None


class BrainSourceSyncRun(_Model):
    sync_run_id: str
    source_id: str | None = None
    connector_id: str
    status: str
    trigger: str
    sync_mode: str
    coverage_status: str
    budget_status: str
    docs_seen: int = 0
    docs_changed: int = 0
    docs_deleted: int = 0
    docs_skipped: int = 0
    chunks_indexed: int = 0
    total_units: int | None = None
    units_processed: int = 0
    progress_unit: str | None = None
    error_code: str | None = None
    created_ts: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    credit_cost: float = 0
    require_approval: bool = False
    estimated_credits: float | None = None
    estimated_tokens: int | None = None
    estimate_is_sampled: bool | None = None
    estimated_documents_sampled: int | None = None
    estimated_documents_total: int | None = None


class BrainSourceHistoryResponse(_Model):
    items: list[BrainSourceSyncRun] = Field(default_factory=list)
    next_cursor: str | None = None


class BrainSourceIssue(_Model):
    source_item_key: str
    title: str | None = None
    url: str | None = None
    status: str
    error: str | None = None
    skip_reason: str | None = None
    verdict: str | None = None
    hidden_from_search: bool = False
    updated_ts: str | None = None
    details_hidden: bool = False


class BrainSourceIssuesResponse(_Model):
    items: list[BrainSourceIssue] = Field(default_factory=list)
    next_cursor: str | None = None


class BrainSourceChild(_Model):
    document_id: str
    title: str
    kind: str
    is_document: bool
    child_count: int | None = None
    descendant_doc_count: int | None = None
    retrieval_count: int = 0
    url: str | None = None
    updated_at: str | None = None
    status: str
    error: str | None = None
    ancestors: list[str] = Field(default_factory=list)


class BrainSourceChildrenResponse(_Model):
    source_id: str | None = None
    connector_id: str
    parent_id: str | None = None
    items: list[BrainSourceChild] = Field(default_factory=list)
    total_count: int | None = None
    next_cursor: str | None = None
    has_more: bool = False


class BrainSourceDeleteResponse(_Model):
    deleted: bool


class BrainFile(_Model):
    id: str
    file_name: str
    mime_type: str | None = None
    size_bytes: int | None = None
    sha256: str | None = None
    status: str
    error: str | None = None
    document_id: str | None = None
    created_at: str | None = None
    indexed_at: str | None = None


class BrainFileRejection(_Model):
    file_name: str
    error: str


class BrainFileListResponse(_Model):
    files: list[BrainFile] = Field(default_factory=list)
    next_cursor: str | None = None


class BrainFileUploadResponse(_Model):
    files: list[BrainFile] = Field(default_factory=list)
    rejected: list[BrainFileRejection] = Field(default_factory=list)
    sync_run_id: str | None = None


class BrainFileDeleteResponse(_Model):
    deleted: bool


class BrainSourceEstimate(_Model):
    sync_run_id: str
    status: str
    estimated_tokens: int
    estimated_credits: int
    document_count: int


class BrainSourceEstimateResponse(_Model):
    source_id: str
    status: str
    estimate: BrainSourceEstimate | None = None


# ---------------------------------------------------------------------------
# Artifact types
# ---------------------------------------------------------------------------


class Artifact(_Model):
    id: str
    version_id: str | None = None
    major_version: int | None = None
    agent_id: str | None = None
    session_id: str | None = None
    filename: str | None = None
    created_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    url: str | None = None
    creator: CreatorPayload | None = None


class ArtifactListResponse(_Model):
    artifacts: list[Artifact] = Field(default_factory=list)
    next_cursor: str | None = None


class SessionArtifactListResponse(_CursorPage):
    data: list[Artifact] = Field(default_factory=list)


class ArtifactDownloadResponse(_Model):
    download_url: str
    filename: str | None = None
    media_type: str | None = None
    size: int | None = None


class ArtifactPasswordResponse(_Model):
    success: bool


# ---------------------------------------------------------------------------
# Item access types
# ---------------------------------------------------------------------------


class ItemAccessPerson(_Model):
    email: str
    name: str | None = None
    role: str


class ItemAccessTeam(_Model):
    team_id: str
    role: str


class ItemAccessOrganization(_Model):
    role: str


class ItemAccessHiddenCounts(_Model):
    people: int = 0
    teams: int = 0


class ItemAccess(_Model):
    grants_visibility: str
    people: list[ItemAccessPerson] = Field(default_factory=list)
    teams: list[ItemAccessTeam] = Field(default_factory=list)
    organization_access: ItemAccessOrganization | None = None
    link: str
    link_role: str | None = None
    password_protected: bool
    hidden_by_role: dict[str, ItemAccessHiddenCounts] | None = None


class ItemAccessResponse(_Model):
    access: ItemAccess


class ItemAccessChangeResponse(ItemAccessResponse):
    notified: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MCP types
# ---------------------------------------------------------------------------


class McpServer(_Model):
    server_id: str
    name: str | None = None
    type: str
    status: str
    icon_url: str | None = None
    description: str | None = None
    gumloop_auth_url: str
    mcp_url: str | None = None
    tool_count: int | None = None
    allowed_tool_call_ids: list[str] | None = None


class McpTool(_Model):
    tool_call_id: str
    server_id: str | None = None
    server_type: str | None = None
    name: str
    description: str | None = None
    input_schema: dict[str, Any] = Field(default_factory=dict)
    server: dict[str, Any] = Field(default_factory=dict)


class McpToolCallRequest(_Model):
    account: str | None = None
    ref: str | None = None
    server_id: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class McpToolCallResult(_Model):
    ref: str
    server_id: str | None = None
    tool_name: str | None = None
    status: str
    content: list[Any] | None = None
    error: dict[str, Any] | None = None

    @property
    def decoded_content(self) -> list[Any] | None:
        """Each content string JSON-decoded; plain text passes through. guMCP returns
        one string per TextContent, usually a JSON dump but sometimes plain text."""
        if self.content is None:
            return None
        decoded: list[Any] = []
        for item in self.content:
            try:
                decoded.append(json.loads(item) if isinstance(item, str) else item)
            except json.JSONDecodeError:
                decoded.append(item)
        return decoded


class McpServerAccount(_Model):
    id: str
    label: str | None = None
    is_default: bool = False
    in_use: bool = False


class McpServerAccountsResponse(_Model):
    server_id: str
    accounts: list[McpServerAccount] = Field(default_factory=list)


class McpServersResponse(_Model):
    servers: list[McpServer] = Field(default_factory=list)


class McpServerResponse(_Model):
    server: McpServer


class McpToolsResponse(_Model):
    tools: list[McpTool] = Field(default_factory=list)
    server_id: str | None = None
    status: str | None = None
    gumloop_auth_url: str | None = None


class McpExecuteResponse(_Model):
    results: list[McpToolCallResult] = Field(default_factory=list)

    def model_dump_decoded_content(self) -> dict[str, Any]:
        payload = self.model_dump(mode="json")
        results = payload.get("results")
        if not isinstance(results, list):
            return payload
        for index, result in enumerate(self.results):
            if index < len(results) and isinstance(results[index], dict):
                results[index]["content"] = result.decoded_content
        return payload


# ---------------------------------------------------------------------------
# MCP resource types
# ---------------------------------------------------------------------------


class McpResource(_Model):
    uri: str
    name: str | None = None
    title: str | None = None
    description: str | None = None
    mime_type: str | None = None
    size: int | None = None
    server_id: str | None = None


class McpResourcesResponse(_Model):
    resources: list[McpResource] = Field(default_factory=list)
    server_id: str | None = None
    status: str | None = None
    gumloop_auth_url: str | None = None
    next_cursor: str | None = None


class McpResourceContent(_Model):
    uri: str | None = None
    mime_type: str | None = None
    # A content item is either text or a base64 blob.
    text: str | None = None
    blob: str | None = None


class McpResourceReadResponse(_Model):
    server_id: str | None = None
    uri: str | None = None
    contents: list[McpResourceContent] = Field(default_factory=list)

    @property
    def text(self) -> str | None:
        """All text contents joined with newlines, or None if the resource is
        binary/empty. Most resources are a single text blob, so this is the value
        callers usually want — parallels ``McpToolCallResult.decoded_content``."""
        parts = [content.text for content in self.contents if content.text]
        return "\n".join(parts) if parts else None


# ---------------------------------------------------------------------------
# MCP prompt types
# ---------------------------------------------------------------------------


class McpPromptArgument(_Model):
    name: str
    description: str | None = None
    required: bool | None = None


class McpPrompt(_Model):
    name: str
    description: str | None = None
    arguments: list[McpPromptArgument] = Field(default_factory=list)
    server_id: str | None = None


class McpPromptsResponse(_Model):
    prompts: list[McpPrompt] = Field(default_factory=list)
    server_id: str | None = None
    status: str | None = None
    gumloop_auth_url: str | None = None


class McpPromptMessage(_Model):
    role: str | None = None
    # content is {type, text, resource?, ...} — kept open across MCP content variants.
    content: dict[str, Any] = Field(default_factory=dict)


class McpPromptResponse(_Model):
    server_id: str | None = None
    name: str | None = None
    description: str | None = None
    messages: list[McpPromptMessage] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Evaluation types
# ---------------------------------------------------------------------------


class EvaluationConfig(_Model):
    agent_id: str
    enabled: bool = False
    is_active: bool = True
    model_name: str | None = None
    frequency: str | None = None
    language: str | None = None
    include_auto_tags: bool = False
    interaction_types: list[Any] = Field(default_factory=list)
    criteria: list[Any] = Field(default_factory=list)
    tags: list[Any] = Field(default_factory=list)
    data_points: list[Any] = Field(default_factory=list)
    sentiment: dict[str, Any] | None = None
    notifications: dict[str, Any] | None = None
    updated_ts: str | None = None
    updated_at: str | None = None
    organization_evaluations: list[Any] = Field(default_factory=list)


class EvaluationConfigResponse(_Model):
    config: EvaluationConfig


class EvaluationConfigUpdateRequest(_Model):
    enabled: bool | None = None
    model_name: str | None = None
    frequency: str | None = None
    language: str | None = None
    include_auto_tags: bool | None = None
    interaction_types: list[Any] | None = None
    criteria: list[Any] | None = None
    tags: list[Any] | None = None
    data_points: list[Any] | None = None
    sentiment: dict[str, Any] | None = None
    notifications: dict[str, Any] | None = None


class EvaluationOptionLimits(_Model):
    criteria: int
    tags: int
    data_points: int
    tag_name_max_len: int
    tag_description_max_len: int
    notification_recipients: int


class AgentEvaluationOptionsResponse(_Model):
    interaction_types: list[str] = Field(default_factory=list)
    criterion_types: list[str] = Field(default_factory=list)
    criterion_priorities: list[str] = Field(default_factory=list)
    data_point_types: list[str] = Field(default_factory=list)
    frequencies: list[str] = Field(default_factory=list)
    default_interaction_types: list[str] = Field(default_factory=list)
    limits: EvaluationOptionLimits


class AgentEvaluationMetricsResponse(_Model):
    days: int
    grades: dict[str, int] = Field(default_factory=dict)
    tags: dict[str, int] = Field(default_factory=dict)


class EvaluationRunRequest(_Model):
    session_ids: list[str]
    dry_run: bool = False


class EvaluationResult(_Model):
    evaluation_id: str
    id: str = Field(validation_alias=AliasChoices("id", "evaluation_id"))
    session_id: str = Field(validation_alias=AliasChoices("interaction_id", "session_id"))
    agent_id: str
    created_ts: str | None = None
    created_at: str | None = None
    # Null when the agent's own evaluation produced the result rather than an organization evaluation.
    organization_evaluation_id: str | None = None
    # "completed" | "failed"; grade/call_successful are null when failed.
    status: str | None = None
    grade: str | None = None
    error_code: str | None = None
    model_name: str | None = None
    call_successful: str | None = None
    sentiment: str | None = None
    summary: str | None = None
    criteria_results: list[Any] = Field(default_factory=list)
    data_results: list[Any] = Field(default_factory=list)
    applied_tags: list[Any] = Field(default_factory=list)


class EvaluationResultResponse(_Model):
    evaluation: EvaluationResult | None = None


class SessionOrganizationEvaluationResult(EvaluationResult):
    name: str | None = None


class SessionEvaluationResponse(_Model):
    session_id: str
    evaluation: EvaluationResult | None = None
    organization_evaluations: list[SessionOrganizationEvaluationResult] = Field(default_factory=list)


class EvaluationResultListResponse(_Model):
    evaluations: list[EvaluationResult] = Field(default_factory=list)
    next_cursor: str | None = None


# ---------------------------------------------------------------------------
# Organization evaluation types
# ---------------------------------------------------------------------------


class Organization(_Model):
    id: str
    name: str | None = None


class OrganizationAgent(_Model):
    id: str
    name: str
    description: str | None = None
    status: str
    owner_email: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    platform: str | None = None


class OrganizationAgentsResponse(_Model):
    items: list[OrganizationAgent] = Field(default_factory=list)
    next_cursor: str | None = None


class OrganizationsResponse(_Model):
    organizations: list[Organization] = Field(default_factory=list)


class EvaluationRubric(_Model):
    model_name: str | None = None
    frequency: str | None = None
    language: str | None = None
    include_auto_tags: bool | None = None
    session_types: list[str] | None = None
    criteria: list[Any] | None = None
    tags: list[Any] | None = None
    data_points: list[Any] | None = None
    sentiment: dict[str, Any] | None = None
    notifications: dict[str, Any] | None = None


class EvaluationTarget(_Model):
    # "organization" | "team" | "user" | "agent"; id is omitted for "organization".
    type: str
    id: str | None = None


class Evaluation(_Model):
    id: str
    scope: str
    agent_id: str | None = None
    organization_id: str | None = None
    name: str
    description: str | None = None
    enabled: bool = False
    targets: list[EvaluationTarget] = Field(default_factory=list)
    covered_agent_count: int = 0
    config: EvaluationRubric
    run_summary: dict[str, Any] = Field(default_factory=dict)
    creator: CreatorPayload | None = None
    created_at: str | None = None
    updated_at: str | None = None


class EvaluationResponse(_Model):
    evaluation: Evaluation


class EvaluationListResponse(_Model):
    evaluations: list[Evaluation] = Field(default_factory=list)
    next_cursor: str | None = None


class EvaluationCreateRequest(_Model):
    organization_id: str
    name: str
    description: str | None = None
    enabled: bool | None = None
    config: dict[str, Any] | None = None


class EvaluationUpdateRequest(_Model):
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None
    config: dict[str, Any] | None = None


class EvaluationTargetsResponse(_Model):
    targets: list[EvaluationTarget] = Field(default_factory=list)
    covered_agent_count: int = 0
    enabled: bool = False


class EvaluationResultRecord(_Model):
    id: str
    # Null when the agent's own evaluation produced the result rather than an organization evaluation.
    evaluation_id: str | None = None
    session_id: str
    agent_id: str
    status: str
    grade: str | None = None
    error_code: str | None = None
    model_name: str | None = None
    call_successful: str | None = None
    sentiment: str | None = None
    summary: str | None = None
    criteria_results: list[Any] = Field(default_factory=list)
    data_results: list[Any] = Field(default_factory=list)
    applied_tags: list[Any] = Field(default_factory=list)
    created_at: str | None = None


class EvaluationResultRecordResponse(_Model):
    result: EvaluationResultRecord


class EvaluationResultRecordListResponse(_Model):
    results: list[EvaluationResultRecord] = Field(default_factory=list)
    next_cursor: str | None = None


class EvaluationRunResult(_Model):
    # Null on a dry run, where nothing was queued yet.
    id: str | None = None
    session_id: str
    status: str


class EvaluationRunSkippedSession(_Model):
    session_id: str
    reason: str
    result_id: str | None = None


class EvaluationRunResponse(_Model):
    dry_run: bool = False
    credit_cost: int = 0
    results: list[EvaluationRunResult] = Field(default_factory=list)
    skipped: list[EvaluationRunSkippedSession] = Field(default_factory=list)


class EvaluationMetricsResponse(_Model):
    days: int
    grades: dict[str, int] = Field(default_factory=dict)


class EvaluationOptionsResponse(_Model):
    scopes: list[str] = Field(default_factory=list)
    target_types: list[str] = Field(default_factory=list)
    session_types: list[str] = Field(default_factory=list)
    default_session_types: list[str] = Field(default_factory=list)
    criterion_types: list[str] = Field(default_factory=list)
    criterion_priorities: list[str] = Field(default_factory=list)
    data_point_types: list[str] = Field(default_factory=list)
    frequencies: list[str] = Field(default_factory=list)
    grades: list[str] = Field(default_factory=list)
    statuses: list[str] = Field(default_factory=list)
    skip_reasons: list[str] = Field(default_factory=list)
    limits: dict[str, int] = Field(default_factory=dict)


class WikiCardType(str, Enum):
    PERSON = "person"
    ORGANIZATION = "organization"
    PROJECT = "project"
    AGENT = "agent"
    PROFILE = "profile"
    NOTE = "note"
    TONE = "tone"
    DESIGN = "design"


class WikiQueryRequest(_Model):
    type: WikiCardType | None = None
    entity_key: str | None = None


class WikiSource(_Model):
    type: str
    subject_id: str
    locator: str | None = None
    label: str | None = None
    agent_id: str | None = None
    observed_at: str | None = None


class WikiFact(_Model):
    id: str
    kind: str
    text: str
    origin: str
    pinned: bool
    sources: list[WikiSource] = Field(default_factory=list)
    first_seen_at: str | None = None
    last_seen_at: str | None = None


class WikiLinkedUser(_Model):
    id: str
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    profile_picture: str | None = None


class WikiCard(_Model):
    type: WikiCardType | str

    @field_validator("type", mode="before")
    @classmethod
    def _known_card_type(cls, value: Any) -> Any:
        try:
            return WikiCardType(value)
        except ValueError:
            return value

    entity_key: str | None = None
    name: str | None = None
    summary: str | None = None
    status: str = "active"
    icon_url: str | None = None
    linked_user: WikiLinkedUser | None = None
    agent_ids: list[str] = Field(default_factory=list)
    updated_at: str | None = None
    row_facts: dict[str, str] = Field(default_factory=dict)
    facts: list[WikiFact] = Field(default_factory=list)


class WikiQueryResponse(_Model):
    cards: list[WikiCard] = Field(default_factory=list)


class ArtifactVersion(_Model):
    version_id: str
    major_version: int | None = None
    created_ts: str | None = None
    is_deployed: bool | None = None
    is_current: bool | None = None
    filename: str | None = None
    media_type: str | None = None
    size: int | None = None


class ArtifactVersionsResponse(_Model):
    versions: list[ArtifactVersion] = Field(default_factory=list)


class ArtifactDeletedResponse(_Model):
    deleted: bool


class ArtifactNameResponse(_Model):
    name: str | None = None


DatabaseValue = str | int | float | bool | None


class DatabaseQueryResponse(_Model):
    """The column names once, then each row as a list. ``truncated`` is true when
    the result hit the row limit and later rows were left out."""

    columns: list[str] = Field(default_factory=list)
    rows: list[list[DatabaseValue]] = Field(default_factory=list)
    truncated: bool = False


class DatabaseInsertResponse(_Model):
    rows_inserted: int


class SavedQueryWriteResponse(_Model):
    """``rows_inserted`` for a saved insert, ``rows_changed`` for a saved update or delete."""

    rows_inserted: int | None = None
    rows_changed: int | None = None


class DatabaseFile(_Model):
    """A file of a database. ``url`` is a signed link that expires 3 hours after it was made. A lookup always
    returns it; an upload returns ``None`` when the link couldn't be made, and a later lookup gets it."""

    file_id: str
    name: str
    content_type: str | None = None
    size_bytes: int
    url: str | None = None


class DatabaseFilesResponse(_Model):
    """The requested files the database lists; an ID it doesn't list is left out."""

    files: list[DatabaseFile] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Setting options, counts, requests, notifications and archived items
# ---------------------------------------------------------------------------


class AgentSettingOptions(_Model):
    voice: dict[str, Any] = Field(default_factory=dict)
    image_models: dict[str, Any] = Field(default_factory=dict)
    browser_proxy: dict[str, Any] = Field(default_factory=dict)
    external_harness: dict[str, Any] = Field(default_factory=dict)
    mid_turn_delivery: dict[str, Any] = Field(default_factory=dict)
    thread_replies: dict[str, Any] = Field(default_factory=dict)


class AgentReflectionStats(_Model):
    pending: int
    applied: int
    problem_returned: int
    rejected: int
    last_review_at: str | None = None
    next_review_at: str | None = None


class AgentSessionDayCount(_Model):
    starts_at: str
    total: int
    by_type: dict[str, int] = Field(default_factory=dict)


class AgentSessionHistogram(_Model):
    starts_at: str
    ends_at: str
    days: list[AgentSessionDayCount] = Field(default_factory=list)


class SessionStatsWindow(_Model):
    days: int
    start_date: str
    end_date: str
    timezone: str


class SessionStatsDay(_Model):
    date: str
    completed: int


class SessionStatsWeek(_Model):
    start_date: str
    completed: int


class SessionStats(_Model):
    window: SessionStatsWindow
    completed: int
    completed_per_week: float
    recurring_triggers: int
    daily: list[SessionStatsDay] = Field(default_factory=list)
    weekly: list[SessionStatsWeek] = Field(default_factory=list)


class GumballBrief(_Model):
    id: str
    type: str | None = None
    title: str | None = None
    summary: str | None = None
    document: str | None = None
    trigger_id: str | None = None
    session_id: str | None = None
    window_start: str | None = None
    window_end: str | None = None
    highlights: list[Any] = Field(default_factory=list)
    citations: list[Any] = Field(default_factory=list)
    created_at: str | None = None


class GumballBriefResponse(_Model):
    brief: GumballBrief


class SkillShareTeam(_Model):
    id: str
    name: str | None = None


class SkillShareTargetsResponse(_Model):
    skill_id: str
    teams: list[SkillShareTeam] = Field(default_factory=list)


class RequestPerson(_Model):
    user_id: str | None = None
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None


class Request(_Model):
    id: str
    type: str
    status: str
    resolution_mode: str | None = None
    url: str | None = None
    created_at: str | None = None
    resolved_at: str | None = None
    expires_at: str | None = None
    requester: RequestPerson | None = None
    recipient: dict[str, Any] | None = None
    recipient_user_id: str | None = None
    can_decide: bool | None = None
    can_resend: bool = False
    available_actions: list[str] | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class RequestResponse(_Model):
    request: Request


class RequestListResponse(_CursorPage):
    data: list[Request] = Field(default_factory=list)
    pending_count: int | None = None
    sent_pending_request_ids: list[str] = Field(default_factory=list)


class PendingRequestsResponse(_Model):
    requests: list[Request] = Field(default_factory=list)


class RequestRecipientsResponse(_Model):
    type: str
    lookup: dict[str, Any] = Field(default_factory=dict)


class RequestCreated(_Model):
    request_id: str | None = None
    type: str
    url: str | None = None
    manage_url: str | None = None
    recipient_email: str | None = None
    email_sent: bool = False
    reused_pending: bool = False


class RequestsDismissed(_Model):
    dismissed_count: int
    pending_count: int


class RequestResend(_Model):
    request_id: str
    attempt_id: str


class RequestDecision(_Model):
    request_id: str
    status: str
    outcome: str


class NotificationDestinations(_Model):
    item_type: str
    item_id: str
    settings: dict[str, Any] = Field(default_factory=dict)


class NotificationSubscription(_Model):
    item_type: str
    item_id: str
    item_name: str | None = None
    type: str
    group: str
    report: dict[str, Any] | None = None


class NotificationSubscriptionListResponse(_CursorPage):
    data: list[NotificationSubscription] = Field(default_factory=list)


class ArchivedItemOwner(_Model):
    id: str
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None


class ArchivedItem(_Model):
    id: str
    name: str | None = None
    location_id: str | None = None
    owner_id: str | None = None
    archived_at: str
    owners: list[ArchivedItemOwner] | None = None
    icon: dict[str, Any] | None = None
    agent_id: str | None = None


class ArchivedItemListResponse(_CursorPage):
    data: list[ArchivedItem] = Field(default_factory=list)
    item_type: str | None = None


# ---------------------------------------------------------------------------
# Organization insights and admin settings
# ---------------------------------------------------------------------------


class OrganizationInsightsView(str, Enum):
    AGENTS = "agents"
    AGENT_FACETS = "agent-facets"
    AGENT_HEALTH = "agent-health"
    AGENT_LINKS = "agent-links"
    AGENT_FRAME = "agent-frame"
    AGENT_PEOPLE = "agent-people"
    AGENT_MODELS = "agent-models"
    AGENT_TASK_SOURCES = "agent-task-sources"
    AGENT_DETAIL = "agent-detail"
    AGENT_USE_CASES = "agent-use-cases"
    AGENT_CONNECTIONS = "agent-connections"
    AGENT_SKILLS = "agent-skills"
    AGENT_MEMBERS = "agent-members"
    AGENT_COMPARE = "agent-compare"
    AGENT_SPLITS = "agent-splits"
    CONNECTOR_AGENTS = "connector-agents"
    SKILL_ADOPTION = "skill-adoption"
    SKILL_BREAKDOWN = "skill-breakdown"
    SKILL_OVERVIEW = "skill-overview"
    SKILL_DETAIL = "skill-detail"
    TAG_GROUPS = "tag-groups"
    TAG_IMPACT_AGENTS = "tag-impact-agents"
    TAG_IMPACT_SKILLS = "tag-impact-skills"
    SESSIONS = "sessions"
    MEMBER_SESSIONS = "member-sessions"
    MEMBER_SESSION_COUNTS = "member-session-counts"
    TOP_SESSIONS_BY_INTENT = "top-sessions-by-intent"
    TAG_HISTORY = "tag-history"
    TASKS = "tasks"
    TASK_TYPES = "task-types"
    TASK_FACETS = "task-facets"
    TASK_QUALITY = "task-quality"
    TASK_SLACK_APPS = "task-slack-apps"
    TASK_SLACK_CHANNELS = "task-slack-channels"
    TASK_KINDS_OF_WORK = "task-kinds-of-work"
    TRIGGERS = "triggers"
    TRIGGER_FACETS = "trigger-facets"


class OrganizationInsightsResponse(_CursorPage):
    view: str
    data: Any = None


class OrganizationAgentCreditUsageOwner(_Model):
    id: str
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    profile_picture: str | None = None


class OrganizationAgentCreditUsage(_Model):
    id: str
    name: str | None = None
    icon: str | None = None
    team_id: str | None = None
    source: str
    monthly_credit_limit: int | None = None
    used: int | None = None
    at_limit: bool = False
    credits_last_30_days: float = 0
    owners: list[OrganizationAgentCreditUsageOwner] = Field(default_factory=list)


class OrganizationAgentCreditUsageGroup(_Model):
    items: list[OrganizationAgentCreditUsage] = Field(default_factory=list)
    next_cursor: str | None = None


class OrganizationAgentCreditUsageListResponse(_CursorPage):
    data: list[OrganizationAgentCreditUsage] = Field(default_factory=list)
    total_count: int = 0
    at_limit_count: int = 0
    at_limit: OrganizationAgentCreditUsageGroup | None = None


class OrganizationEvaluationTargetMember(_Model):
    id: str
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    profile_picture: str | None = None
    agent_count: int = 0


class OrganizationEvaluationTargetMembersResponse(_Model):
    members: list[OrganizationEvaluationTargetMember] = Field(default_factory=list)


class OrganizationEvaluationTargetAgent(_Model):
    id: str
    name: str | None = None
    icon_url: str | None = None
    owner_id: str | None = None


class OrganizationEvaluationTargetAgentsResponse(_Model):
    agents: list[OrganizationEvaluationTargetAgent] = Field(default_factory=list)


class OrganizationEvaluationBuilderSession(_Model):
    session_id: str
    evaluation_id: str
    name: str | None = None


class OrganizationEvaluationBuilderSessionListResponse(_CursorPage):
    data: list[OrganizationEvaluationBuilderSession] = Field(default_factory=list)


class OrganizationAgentDefaultSettings(_Model):
    agent_id: str | None = None
    model_setup: dict[str, Any] | None = None


class OrganizationAgentDefaultModelRequest(_Model):
    model_name: str | None = None
    presets: dict[str, str]
    preset_settings: dict[str, dict[str, Any]] | None = None


class OrganizationGumballDisplayName(_Model):
    display_name: str | None = None


class OrganizationAgentResource(_Model):
    resource_type: str
    resource_id: str
    mode: str
    config: dict[str, Any] | None = None
    name: str
    details: dict[str, Any] = Field(default_factory=dict)


class OrganizationAgentResourcesResponse(_Model):
    items: list[OrganizationAgentResource] = Field(default_factory=list)


class OrganizationAgentRegistry(_Model):
    platform: str | None = None
    registry_ref: str | None = None
    mode: str
    configured: bool = False
    has_management_api_token: bool | None = None


class OrganizationAgentRegistryOption(_Model):
    ref: str
    name: str
    region: str | None = None


class OrganizationAgentRegistryOptionsResponse(_Model):
    registries: list[OrganizationAgentRegistryOption] = Field(default_factory=list)


class OrganizationChannelAccess(_Model):
    channel: str
    status: str
    service_account_configured: bool
    slack_workspace_configured: bool | None = None
    teams_tenant_configured: bool | None = None


class OrganizationProviderTenant(_Model):
    provider: str
    id: str
    name: str
    added_at: str | None = None
    added_by_first_name: str | None = None
    added_by_last_name: str | None = None
    added_by_email: str | None = None


class OrganizationProviderTenantsResponse(_Model):
    provider_tenants: list[OrganizationProviderTenant] = Field(default_factory=list)


class OrganizationSkillVersion(_Model):
    id: str
    created_at: str | None = None


class OrganizationSkill(_Model):
    id: str
    name: str
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    published_version: OrganizationSkillVersion
    access: str
    role: str | None = None
    teams: list[SkillShareTeam] = Field(default_factory=list)


class OrganizationSkillListResponse(_CursorPage):
    data: list[OrganizationSkill] = Field(default_factory=list)


class OrganizationSkillCreated(_Model):
    id: str
    name: str
    version_id: str
    version: int


class OrganizationSkillsUsage(_Model):
    timezone: str
    range_days: int
    period_start_at: str
    period_end_at: str
    total_runs: int
    previous_total_runs: int
    change_ratio: float | None = None
    daily: list[SkillSourceUsageDay] = Field(default_factory=list)


class OrganizationSkillDefaultTeamsResponse(_Model):
    organization_id: str
    teams: list[SkillTeam] = Field(default_factory=list)


class OrganizationSessionPrivacy(_Model):
    mode: str
