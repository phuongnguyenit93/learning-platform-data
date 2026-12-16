# Restricting Workspaces, Channels, and Recipients to Allowed Configuration

## 1. Why Must Destinations Be Restricted?

A notification service can send messages to many Slack workspaces, channels, and users. If business requests are allowed to pass arbitrary `team_id`, `channel_id`, or user lists, a routing bug or manipulated input can send internal notifications to the wrong workspace, post into a partner channel, or expose data to unauthorized users.

For `SUPPORT_NOTIFICATION_SLACK`, destinations must be determined from trusted application configuration. Each notification may only be sent when the workspace, channel, or user recipient has been explicitly approved and matches the event type.

Core principles:

- Allowlist workspaces permitted to use Slack installations.
- Allowlist destinations by channel ID and sending purpose.
- Allowlist user IDs for DMs, mentions, or user-targeted operations.
- Bind each destination to the right workspace and installation credentials.
- Fail closed by default when configuration is missing or conflicting.
- Verify the audience before rendering and sending content.
- Audit routing decisions without logging secrets or sensitive payloads.

Do not treat the Slack API accepting a channel ID as business proof that sending to that channel is permitted. Slack checks token permissions; the application must enforce its own recipient policy.

## 2. Distinguishing Workspaces, Channels, and User Recipients

Three identifier types represent three distinct scopes:

| Identifier | Example | Scope | Purpose |
|---|---|---|---|
| Workspace ID (`team_id`) | `T012ABCDEF` | Slack workspace | Selecting the installation and tenant-matched credentials |
| Channel ID (`channel_id`) | `C012ABCDEF` | Conversation within a workspace | Selecting where to post the message |
| User ID | `U012ABCDEF` | Slack member | Selecting a DM recipient or mention target |

Across certain conversation types, IDs can have different prefixes. Do not rely on simple prefix rules as an authorization mechanism. Store Slack IDs intact and perform exact comparisons against an administered allowlist.

A channel ID is only meaningful within its corresponding workspace. Therefore, routing keys should include the workspace, such as `(workspace_id, channel_id)`. Never assume a channel ID can be reused across another workspace's installation.

User IDs must also be bound to the corresponding workspace or installation. If someone holds multiple Slack accounts across different workspaces, never infer permissions from two accounts sharing the same name or email.

## 3. Purpose-Driven Allowlist Model

Do not maintain a generic list of channels without semantics. Name destinations after their business purpose, then map each destination key to an approved workspace and channel ID.

Example:

| Destination Key | Workspace | Channel | Permitted Content Type |
|---|---|---|---|
| `support-alerts` | Internal workspace | `C01SUPPORT` | Operational alerts |
| `support-task-results` | Internal workspace | `C01TASKS` | Job outcomes |
| `customer-updates` | Approved shared workspace | `C02CUSTOMER` | Sanitized content for partners |

Names and IDs in the table are illustrative data only. In real configuration, use the exact workspace/channel IDs of managed installations.

A destination key is a logical name controlled by the application. A business event can request `support-alerts`, but must never pass an arbitrary channel and ask the sender to post there. The resolver only accepts destination keys present in configuration.

## 4. Configuring Allowlists in Spring Boot

YAML configuration example:

```yaml
slack:
  routing:
    allowed-workspace-ids:
      - T012ABCDEF
    destinations:
      support-alerts:
        workspace-id: T012ABCDEF
        channel-id: C01SUPPORT
        allowed-event-types:
          - INCIDENT_OPENED
          - INCIDENT_UPDATED
          - INCIDENT_RESOLVED
        allowed-user-ids:
          - U012ABCDEF
        allow-external-shared-channel: false
      support-task-results:
        workspace-id: T012ABCDEF
        channel-id: C01TASKS
        allowed-event-types:
          - TASK_SUCCEEDED
          - TASK_FAILED
        allowed-user-ids: []
        allow-external-shared-channel: false
    direct-messages:
      enabled: false
      allowed-workspace-ids: []
      allowed-user-ids: []
```

The IDs above are illustrative placeholders. Do not copy them into production. This configuration expresses three distinct policies:

- `allowed-workspace-ids` restricts which installations may be used.
- `destinations` maps a destination key to the exact workspace/channel and permitted event types.
- `direct-messages` disables DMs by default; if enabled, separate workspace and user allowlists must be declared.

Never store bot tokens, app-level tokens, signing secrets, or Incoming Webhook URLs in this YAML. Credentials must be fetched from a secret manager or a workspace-scoped credential store.

## 5. Binding Configuration into Validated Java Types

Use `@ConfigurationProperties` to bind structured configuration and Bean Validation to catch missing fields at application startup:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.util.Map;
import java.util.Set;

@Validated
@ConfigurationProperties(prefix = "slack.routing")
public record SlackRoutingProperties(
    @NotEmpty Set<@NotBlank String> allowedWorkspaceIds,
    @NotEmpty Map<@NotBlank String, @Valid DestinationPolicy> destinations,
    @Valid DirectMessagePolicy directMessages
) {
    public record DestinationPolicy(
        @NotBlank String workspaceId,
        @NotBlank String channelId,
        @NotEmpty Set<@NotBlank String> allowedEventTypes,
        Set<@NotBlank String> allowedUserIds,
        boolean allowExternalSharedChannel
    ) {}

    public record DirectMessagePolicy(
        boolean enabled,
        Set<@NotBlank String> allowedWorkspaceIds,
        Set<@NotBlank String> allowedUserIds
    ) {}
}
```

Register properties in Spring Boot using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(SlackRoutingProperties.class)`. Ensure the Bean Validation dependency is included in the application. If the DM policy can be absent in some profiles, set a safe default in the constructor or require explicit configuration; never let `null` accidentally create a permissive branch.

Structural validation only checks that fields are present and properly typed. The resolver must still validate relationships among workspace, destination, channel, event type, and recipients at runtime.

## 6. Fail Closed When Configuration Is Missing or Invalid

`Fail closed` means that if the application cannot prove a valid sending destination, it does not send the message. Situations that must be rejected:

- Workspace is not in `allowedWorkspaceIds`.
- Destination key does not exist.
- Destination belongs to a different workspace than the event/installation.
- Event type is not in the destination's allowed list.
- User recipient or mention target is not in the corresponding allowlist.
- DMs are disabled or the workspace/user is not permitted for DMs.
- Channel is marked as Slack Connect while policy disallows external sharing.
- Installation credentials do not match the selected workspace.
- Configuration data is incomplete or cannot be verified.

Do not automatically fall back to a default channel when a destination key is invalid. Such fallback can turn a routing bug into a data leak. Log a clearly coded error, transition the delivery to an invalid-configuration state, and require fixing the mapping.

## 7. Do Not Accept Arbitrary Channel IDs from External Requests

Internal APIs should accept a destination key or defined notification type, never an arbitrary channel ID from an untrusted client.

Risky design:

```json
{
  "eventType": "INCIDENT_OPENED",
  "workspaceId": "T012ABCDEF",
  "channelId": "C099UNKNOWN",
  "text": "Incident details..."
}
```

Safer design:

```json
{
  "eventType": "INCIDENT_OPENED",
  "destinationKey": "support-alerts",
  "incidentId": "inc-7f21"
}
```

The server resolves the workspace/channel from configuration, loads incident data from the authoritative business source, verifies the audience, and renders the message. Clients must not decide the channel or which sensitive content gets shared.

If an administrative use case genuinely requires dynamic channel selection, place it behind admin permissions, validate the channel ID against an allowlist or approval workflow, verify the workspace, and audit it. Never turn a notification-sending endpoint into an arbitrary proxy to Slack.

## 8. Resolver Checking Workspace and Destination

Example command model and resolver result:

```java
public record NotificationCommand(
    String workspaceId,
    String destinationKey,
    String eventType,
    java.util.Set<String> recipientUserIds
) {}

public record ResolvedSlackDestination(
    String workspaceId,
    String channelId,
    String destinationKey,
    java.util.Set<String> allowedUserIds,
    boolean allowExternalSharedChannel
) {}
```

The resolver performs centralized checks:

```java
import java.util.Set;

public final class SlackDestinationResolver {
    private final SlackRoutingProperties properties;

    public SlackDestinationResolver(SlackRoutingProperties properties) {
        this.properties = properties;
    }

    public ResolvedSlackDestination resolve(NotificationCommand command) {
        if (command == null
                || command.workspaceId() == null || command.workspaceId().isBlank()
                || command.destinationKey() == null || command.destinationKey().isBlank()
                || command.eventType() == null || command.eventType().isBlank()) {
            throw new DestinationNotAllowedException("routing_request_incomplete");
        }

        if (!properties.allowedWorkspaceIds().contains(command.workspaceId())) {
            throw new DestinationNotAllowedException("workspace_not_allowed");
        }

        var policy = properties.destinations().get(command.destinationKey());
        if (policy == null) {
            throw new DestinationNotAllowedException("destination_not_configured");
        }

        if (!policy.workspaceId().equals(command.workspaceId())) {
            throw new DestinationNotAllowedException("destination_workspace_mismatch");
        }

        if (!policy.allowedEventTypes().contains(command.eventType())) {
            throw new DestinationNotAllowedException("event_type_not_allowed");
        }

        Set<String> rawUsers = command.recipientUserIds() == null
            ? Set.of()
            : command.recipientUserIds();
        if (rawUsers.stream().anyMatch(userId -> userId == null || userId.isBlank())) {
            throw new DestinationNotAllowedException("recipient_id_invalid");
        }
        Set<String> requestedUsers = Set.copyOf(rawUsers);
        Set<String> allowedUsers = policy.allowedUserIds() == null
            ? Set.of()
            : policy.allowedUserIds();

        if (!allowedUsers.containsAll(requestedUsers)) {
            throw new DestinationNotAllowedException("recipient_not_allowed");
        }

        return new ResolvedSlackDestination(
            command.workspaceId(),
            policy.channelId(),
            command.destinationKey(),
            allowedUsers,
            policy.allowExternalSharedChannel()
        );
    }
}
```

`DestinationNotAllowedException` is an application-defined business exception. This example checks configuration policies; in production, add verification of installation/credentials, channel state, and membership when required by the use case. Do not include raw commands in exceptions or logs if they could contain private data.

## 9. Binding Slack Installations and Tokens to Workspaces

An application can be installed in multiple workspaces. Never use a single default token for every `team_id`.

When handling an event or creating a delivery:

1. Determine the workspace ID from the event source or authenticated tenant configuration.
2. Verify the workspace is in the allowlist.
3. Look up the installation record by workspace and Slack app ID.
4. Retrieve the bot token from that installation's credential store.
5. Confirm the destination policy also belongs to the same workspace.
6. Call the Web API using the selected credential.

Do not trust a client-supplied `team_id` if the client lacks permission to select tenants. For inbound Slack events, verify the request signature and cross-check `api_app_id`/`team_id` against managed app installations before processing.

The credential store should use a logical key such as `(slack_app_id, workspace_id, token_type)`. Application code receives the credential only after authorization has selected the right installation; tokens must never be put into `NotificationCommand`, destination YAML, or audit events.

## 10. Distinguishing Allowlists from Slack OAuth Scopes

OAuth scopes and allowlists address two different layers:

| Mechanism | Question Answered |
|---|---|
| OAuth scope | Which Slack API methods is the token permitted to call? |
| Workspace allowlist | Is the application permitted to use this installation/workspace? |
| Channel allowlist | Is the business permitted to send this content type to this channel? |
| User allowlist | Is the business permitted to DM or mention this user? |
| Audience policy | Is specific content permitted to be shared with that recipient group? |

A bot with the `chat:write` scope and membership in a channel can still be denied by the application if the channel is not in the allowlist. Conversely, if a channel is in the allowlist but the token lacks the scope or the bot lacks membership, Slack will still reject the request.

Do not grant broad scopes to substitute for routing policy. Grant the minimal scopes needed and keep allowlists at the application layer.

## 11. Verifying the Actual Channel Before Sending

A configured channel ID can become invalid if the channel is archived, the app is removed, or the installation changes. For tightly controlled systems, inspect the channel via Slack Web APIs such as `conversations.info` and verify membership using the appropriate API.

Attributes that may require verification:

- Does the channel exist in the selected workspace?
- Is the channel archived?
- Can the bot installation access the conversation?
- Is the channel a shared/Slack Connect channel?
- Does current policy permit the content and audience to be sent to that channel?

There is no need to call `conversations.info` before every single message if doing so adds unnecessary latency and rate-limit pressure. You can verify at startup, on configuration changes, or via a TTL-bounded cache; however, when Slack returns `channel_not_found`, `is_archived`, or `not_in_channel`, stop retrying and refresh the route state.

Channel metadata caches must be partitioned by workspace and have an expiration. Never cache authorization results indefinitely because channel membership and sharing state can change.

## 12. Controlling Slack Connect and External Workspaces

Slack Connect allows a conversation to be shared across workspaces. This is useful for customer support or partner coordination, yet alters the message audience: content becomes visible to users outside the organization.

Safe policy:

- Disallow Slack Connect destinations from receiving internal data by default.
- Enable `allowExternalSharedChannel` only for explicitly approved channels.
- Use separate templates and data contracts for external audiences.
- Never include internal hostnames, stack traces, private runbook links, access tokens, or unnecessary customer data in shared messages.
- Verify sharing state from Slack conversation metadata and recheck upon configuration changes.
- Audit the approver, sharing purpose, workspace, and channel ID.

Do not rely on a channel name like `customer-support` to conclude a channel is internal. Channels can be renamed or shared externally after a route is created.

## 13. Recipient Allowlists for Mentions

Slack text mentions typically use `<@USER_ID>`. If a user ID is inserted from untrusted input, the application can accidentally ping unrelated people or create spam.

Before rendering a mention:

1. Obtain the user ID from an authenticated business source or configuration.
2. Verify the user ID is in the destination's or matching policy's allowlist.
3. Verify the user belongs to the appropriate workspace and remains valid if business rules require.
4. Cap the number of people mentioned in a single message.
5. Never allow free-form input to generate `<!channel>`, `<!here>`, or `<!everyone>`.

Example:

```java
public String renderMention(String userId, Set<String> allowedUserIds) {
    if (userId == null || !allowedUserIds.contains(userId)) {
        throw new DestinationNotAllowedException("mention_target_not_allowed");
    }
    return "<@" + userId + ">";
}
```

This function only illustrates allowlist checking. In a real application, the user ID must be verified against the corresponding installation/workspace and other text still needs `mrkdwn` escaping. Do not treat a user ID's existence as proof that the user should be mentioned in every alert.

## 14. Allowlists for Direct Messages

DMs deliver information directly to an individual. Therefore, DM policies should be separate from channel allowlists and disabled by default unless the product explicitly requires them.

If DMs are enabled:

- Only allow workspaces configured for DMs.
- Only allow user IDs in the allowlist.
- Verify the user belongs to that workspace/installation.
- Use `conversations.open` with the user ID to open or retrieve the appropriate DM conversation.
- Use the channel ID returned by `conversations.open` when calling `chat.postMessage`.
- Grant the OAuth scopes required to open conversations and send messages.
- Never send a DM to a user ID taken directly from a query parameter or unverified webhook.

Do not derive a DM channel ID by concatenating user IDs. Use the Slack API to open the conversation and handle errors such as invalid users or inability to open a DM.

A dedicated policy check can be written as follows:

```java
public void assertDirectMessageAllowed(
        SlackRoutingProperties.DirectMessagePolicy policy,
        String workspaceId,
        String userId) {

    if (policy == null || !policy.enabled()) {
        throw new DestinationNotAllowedException("direct_messages_disabled");
    }
    if (workspaceId == null || policy.allowedWorkspaceIds() == null
            || !policy.allowedWorkspaceIds().contains(workspaceId)) {
        throw new DestinationNotAllowedException("dm_workspace_not_allowed");
    }
    if (userId == null || policy.allowedUserIds() == null
            || !policy.allowedUserIds().contains(userId)) {
        throw new DestinationNotAllowedException("dm_recipient_not_allowed");
    }
}
```

Once policy allows it, the sender calls `conversations.open` with the user ID, receives the DM conversation ID from Slack, and only then calls `chat.postMessage`. If verifying that the user still belongs to the workspace is required, check via the appropriate API/directory data with a TTL cache; an allowlist only proves the person was approved, not that the account remains active.

## 15. Do Not Confuse the Business Recipient with the Event Sender

In some workflows, the person who creates a ticket or sends a Slack event is not authorized to receive the outcome content. For instance, a message coming from an external member in Slack Connect does not automatically grant permission to receive internal operational logs.

Distinguish:

- **Actor:** the person or system generating the event.
- **Recipient:** the person or conversation selected to receive the notification.
- **Approver/owner:** the person authorized to approve routes or modify allowlists.
- **Installation identity:** the Slack app/bot representing the sending operation.

Do not use the actor ID as the default recipient. Recipients must be determined by business rules and destination allowlists. For inbound events, verify the sender has permission to perform the action before allowing the event to generate notifications or change routing.

## 16. Controlling Content by Audience

A destination allowlist only defines where sending is allowed; it does not prove every data field is appropriate for that place.

Classify fields before rendering:

| Data Type | Approved Internal Channel | Slack Connect / Partner |
|---|---|---|
| Service name, service status | Per internal policy | Can share if approved |
| Internal Incident ID | Per access rights | Only when approved |
| Stack traces and internal hostnames | Only operational teams that need them | Do not share by default |
| Tokens, signing secrets, webhook URLs | Never | Never |
| Customer or payment data | Minimized and permission-controlled | Share only with justification and approval |
| Internal runbooks | Per access rights | Do not include inaccessible links or internal content |

Create separate renderers or DTOs for each audience. Do not render an internal message and send it verbatim to an external channel. Verify the audience before building blocks, fallback text, button URLs, and file attachments.

## 17. Checking Recipients Within a Channel

A channel can have many members and membership can change. If a notification may only go to a specific group, decide the policy at the conversation level:

- Allow all members of an approved channel to view the content; or
- Send content only when membership/channel policy satisfies specific conditions; or
- Choose DMs for an allowlisted set of users instead of posting in a broad channel.

Do not treat a channel allowlist as a guarantee of a fixed member list. If policy requires a channel to contain only a specific group, verify membership via the appropriate API or channel governance process, and establish a mechanism to detect membership changes.

When checking membership via API, remember to paginate results if the endpoint supports pagination. Never inspect only the first page and conclude the member list is complete.

## 18. Controlling Channel-Wide Mentions

Mention tokens such as `<!here>`, `<!channel>`, and `<!everyone>` notify many people. This behavior has far greater impact than mentioning a specific user.

Recommended policy:

- Forbid channel-wide mentions by default.
- Allow only on destinations dedicated to critical incidents.
- Bind to verified event types and severities.
- Require an approver or explicit rule for high severity.
- Audit every usage of broad mentions.
- Never allow user-entered free-form message text to inject broad mentions into payloads.

If an alert simply needs highlighting, use a severity text label and send to a dedicated channel. Do not use `<!channel>` to compensate for inaccurate routing.

## 19. Environment-Specific Configuration and Change Management

Dev, staging, and production typically have different workspaces/channels. Do not share a single allowlist without separating environments.

Example structure:

```text
application.yml
application-dev.yml
application-staging.yml
application-prod.yml
```

Each profile should reference only destinations for its matching environment. On production startup, verify that every workspace/channel is in the approved production registry and contains no sandbox workspace IDs.

Allowlist changes need a process:

1. Change request stating purpose, workspace, channel/user, and content type.
2. Verification that the channel/recipient belongs to the right workspace.
3. Assessment of audience, Slack Connect, and data classification.
4. Approval by an appropriate owner.
5. Versioned configuration deployment with rollback capability.
6. Audit log recording who changed it, when, and why.

Do not allow an ordinary business event to dynamically append channels or users to the allowlist. Routing configuration is a security boundary and must be governed separately.

## 20. Startup Configuration Validation

Beyond Bean Validation, run a startup validator to check consistency:

- Every destination's `workspaceId` belongs to the workspace allowlist.
- Every destination key is unique and non-empty.
- No channel ID is mapped to conflicting workspaces.
- Event types are values supported by the application.
- Recipient allowlists contain no blank values or placeholders.
- DMs are disabled if workspace/user lists are not fully declared.
- External shared channels are enabled only on approved destinations.
- Credential store has an installation matching configured workspaces.

If production configuration is invalid, fail startup or explicitly disable the misconfigured destination per policy. Never silently skip part of an allowlist and fall back to sending to a default channel.

Validator logic example:

```java
public void validateRoutingConfiguration(SlackRoutingProperties properties) {
    properties.destinations().forEach((key, destination) -> {
        if (!properties.allowedWorkspaceIds().contains(destination.workspaceId())) {
            throw new IllegalStateException(
                "Destination " + key + " references a workspace outside the allowlist"
            );
        }
    });
}
```

In a real system, add checks for channel uniqueness, event type registry, installation existence, and approval state. Do not make synchronous Slack API calls for a large number of destinations inside a bean constructor if that makes startup unnecessarily network-dependent; use health/readiness checks or a dedicated validation job.

## 21. Runtime Checks Immediately Before Sending

Startup validation does not replace runtime authorization. Destinations can be modified, channels archived, or installations revoked after the application starts.

Before sending, check:

1. The notification command originates from an authenticated business source.
2. The workspace is in the allowlist.
3. The destination key exists and belongs to that workspace.
4. The event type is permitted by the destination.
5. Recipient/mention IDs are in the appropriate allowlist.
6. Audience policy permits the data in the payload.
7. Installation/credentials belong to the right workspace and app.
8. Channel remains usable according to cached/validated state.
9. Payload contains no forbidden fields or URLs.

Only then build the Slack request. If Slack returns an access-denied or invalid-channel error, stop retrying and flag the route for inspection. Never switch destinations automatically just to force a delivery through.

## 22. Do Not Allow Arbitrary URLs or Webhook Endpoints

If the system supports Incoming Webhooks, the webhook URL is a credential tied to a destination. Never accept a webhook URL from a client request or event payload.

Store webhook credentials under an approved destination key and allow the sender to fetch the URL from the credential store only after the resolver validates the destination. Do not allow callers to supply arbitrary HTTP URLs; doing so can turn the sender into an HTTP proxy/SSRF primitive and exfiltrate data to unauthorized hosts.

For the Web API, Slack endpoints should remain fixed per SDK/API configuration. Never assemble hostnames or base URLs from external data. If a corporate proxy is used, configure the proxy in the managed HTTP client layer.

Never log webhook URLs, even when Slack returns an error. The URL can contain a secret and allows anyone holding it to post messages to the linked channel.

## 23. Auditing Routing Decisions

Every time the sender allows or denies a route, emit audit metadata sufficient for investigation:

| Field | Purpose |
|---|---|
| `decision_id` | ID of the routing decision |
| `event_id` / `delivery_id` | Links event and delivery |
| `workspace_id` | Requested or selected workspace |
| `destination_key` | Logical route |
| `channel_id` | Selected channel if any |
| `recipient_count` | Number of requested recipients/mentions |
| `policy_version` | Applied allowlist/policy version |
| `decision` | `ALLOWED` or `DENIED` |
| `reason_code` | Stable reason code |
| `actor_type` / `actor_id` | Request source or approver if relevant |
| `occurred_at` | Decision timestamp |

Do not write tokens, webhook URLs, signing secrets, or raw message payloads into audits. If knowing sent content is required, store the template ID/version and a payload reference per retention/access policy.

Reason codes should be stable, such as `workspace_not_allowed`, `destination_not_configured`, `recipient_not_allowed`, `external_channel_not_approved`, or `installation_mismatch`. Avoid using arbitrary exception messages as audit codes.

## 24. Handling Workspace, Channel, or Recipient Changes

Allowlists are not immutable configurations. A channel can be archived, change audience, or move to another workspace; users can leave workspaces; apps can be uninstalled.

When changes occur:

- Disable the old route before pointing to a new destination if the audience differs.
- Never infer a new channel ID from an old name.
- Re-verify the channel ID and workspace.
- Re-evaluate Slack Connect status and membership.
- Update recipient allowlists via an approval process.
- Rotate or revoke credentials if the installation changed.
- Record the policy version and audit trail.

If a delivery is awaiting retry and its destination has been revoked, do not send using the stale configuration. Move the delivery to a config-review-needed state or cancel it per policy.

## 25. Testing Allowlists and Tenant Isolation

Tests should confirm every sending path goes through the resolver/policy check:

1. Allowlisted workspace and valid destination: route is accepted.
2. Disallowed workspace: rejected before calling Slack.
3. Nonexistent destination key: rejected, no fallback.
4. Destination belonging to another workspace: rejected.
5. Disallowed event type on destination: rejected.
6. Channel ID mismatching mapping: caller-sent ID is not used.
7. User recipient outside allowlist: DM/mention rejected.
8. DMs disabled: `conversations.open` is not called.
9. Unapproved Slack Connect channel: rejected.
10. Archived channel or removed bot: stops retrying and flags config error.
11. Installation token of workspace A cannot be used for workspace B.
12. Incoming Webhook URL cannot be passed by the client.
13. Missing config or placeholder present: startup validation fails.
14. Policy changes while delivery is queued: runtime check enforces new policy.
15. Audit logs record the right policy version and reason code without secrets.

Unit tests can mock the credential store and Slack API. Integration tests should use at least two test workspaces or two separate installations to confirm there is no cross-tenant routing. Never use production channels to test rejection cases.

## 26. End-to-End Example: Internal Alerts and Partner Updates

Suppose an incident in `billing-api` requires notifying both the operations team and affected customers.

The application creates two logical deliveries:

- `support-alerts`: internal workspace, internal channel, event type `INCIDENT_OPENED`, technical details permitted.
- `customer-updates`: approved Slack Connect workspace/channel, permitting only event type `CUSTOMER_IMPACT_UPDATE` and a sanitized DTO.

Both deliveries can reference the same incident while having different destinations, audiences, and payloads. The resolver validates each route independently. If the partner destination is no longer approved, the partner delivery is rejected or held for handling; the internal delivery can still be sent.

```mermaid
flowchart TD
    A[Incident event] --> B[Build internal delivery]
    A --> C[Build customer-safe delivery]
    B --> D[Resolve internal workspace + channel]
    C --> E[Resolve approved external destination]
    D --> F{Allowlist and audience pass?}
    E --> G{Allowlist and audience pass?}
    F -->|Yes| H[Internal Slack sender]
    F -->|No| I[Reject and audit]
    G -->|Yes| J[External Slack sender]
    G -->|No| K[Reject and audit]
```

Do not send the same payload to both destinations. Partner channels receive only approved content; internal technical details stay in the internal channel.

## 27. Common Security Mistakes

- **Trusting client-sent channel IDs:** callers can pick channels outside policy.
- **Using channel names as allowlist keys:** names can change and fail to uniquely identify workspaces.
- **Checking only OAuth scopes:** scopes authorize API calls, not business audience.
- **Using a default token for all workspaces:** risks sending with the wrong installation or wrong tenant.
- **Not binding channels to workspaces:** leads to cross-workspace routing bugs.
- **Defaulting to a fallback channel on route error:** turns configuration errors into data-leak risks.
- **Allowing DMs to any user ID:** opens paths for spam or sending private data to the wrong person.
- **Allowing unrestricted mentions:** can ping unrelated individuals or entire channels.
- **Treating Slack Connect as an internal channel:** external users can view the content.
- **Using one payload for every audience:** risks exposing stack traces, hostnames, or customer data.
- **Accepting webhook URLs from callers:** risks sending data to unauthorized endpoints and exposing credentials.
- **Validating configuration only at startup:** routes or membership can change while the app runs.
- **Not auditing allowlist changes:** makes it hard to identify who expanded sending scope.
- **Not testing tenant isolation:** cross-workspace mapping bugs can go undetected.

## 28. Implementation Principles

Manage workspaces, channels, and user recipients using exact IDs in versioned allowlists. Destination keys are solely logical names; the server maps them to approved workspaces/channels and the right installation's credentials. Fail closed by default whenever the workspace, event type, recipient, sharing state, or audience is invalid; never fall back to another channel.

Separate OAuth scopes from business authorization, govern Slack Connect and DMs with dedicated policies, and never accept arbitrary channel IDs or webhook URLs from clients. Validate configuration at startup and routes right before sending, audit reason codes with policy versions, and test tenant isolation across multiple installations. Finally, render content per audience: a channel permitted to receive messages does not mean all data is permitted to be shared there.

## 29. References

- [Slack API: Conversations API](https://docs.slack.dev/apis/web-api/using-the-conversations-api/) — managing conversations, channels, and access permissions.
- [Slack API: `conversations.info`](https://docs.slack.dev/reference/methods/conversations.info/) — reading conversation metadata to verify destinations.
- [Slack API: `conversations.open`](https://docs.slack.dev/reference/methods/conversations.open/) — opening or retrieving a DM conversation by user.
- [Slack API: OAuth scopes](https://docs.slack.dev/scopes/) — bot/user token access permissions.
- [Slack API: Slack Connect](https://slack.com/help/articles/115004151203-What-is-Slack-Connect-) — concepts of conversations shared with external organizations.
- [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — environment-based configuration management and `@ConfigurationProperties`.
