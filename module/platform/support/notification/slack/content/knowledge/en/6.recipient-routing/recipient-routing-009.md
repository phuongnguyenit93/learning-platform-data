# Binding Workspace, Tenant, and Recipient Constraints to Prevent Misdelivery

## 1. Why Does Routing Require Multi-Layer Checks?

A Slack notification can have completely accurate content yet still cause an incident if delivered to the wrong workspace, wrong customer, or wrong recipient. In a multi-tenant Java/Spring application, a routing bug can leak business data across customers. Even when content is non-sensitive, sending alerts to the wrong channel causes operations teams to miss actionable events.

Routing must therefore verify both the originating context and the target destination. Before sending, the system must answer:

- Which tenant in the application does the event belong to?
- Which Slack workspace or installation is linked to that tenant?
- Which workspace was the current credential issued for?
- Which channels or users is this event type permitted to reach?
- Does the recipient fall within the allowed access boundary of the tenant and workspace?

The `SUPPORT_NOTIFICATION_SLACK` module builds a notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit. Those delivery mechanisms merely transport messages; they do not decide which tenant a message belongs to. The application must enforce routing rules and access checks before calling Slack, while protecting tokens, handling delivery errors, and testing misdelivery scenarios.

## 2. Distinguishing Tenant, Slack Organization, and Workspace

These concepts operate at different layers and should not be used interchangeably.

A **tenant** is the data and configuration boundary within the enterprise application. A tenant typically represents a customer, business unit, or independently managed data partition. Tenant IDs are application-defined and used to partition data, access rights, integration settings, and background jobs.

A **Slack workspace** is a collaboration space containing members, channels, and installed apps. A workspace has its own identifier, typically returned by the API under `team_id` in workspace-scoped contexts.

A **Slack organization** is the enterprise-level scope, commonly seen in Slack Enterprise Grid, capable of managing multiple workspaces. An app may be installed per workspace or at the organization level depending on the installation model and Slack policies.

An application tenant may map to one workspace, multiple workspaces, or an organization-level installation with distribution rules to specific workspaces. Do not assume a one-to-one relationship in every system. If a product intentionally allows multiple tenants to share a workspace, an explicitly approved content-partitioning and permission model is required; the safe default is binding each Slack destination to one defined tenant context.

| Identifier | Managed by | Used for |
| --- | --- | --- |
| `tenantId` | Java/Spring application | Partitioning customer data, configuration, and permissions. |
| `enterpriseId` | Slack, when Enterprise Grid is used | Identifying the top-level Slack organization. |
| `teamId` | Slack | Identifying a workspace. |
| `installationId` | Application | Identifying a Slack app installation and its stored credential set. |
| `channelId` | Slack | Identifying a channel within the corresponding workspace. |
| `userId` | Slack | Identifying a member or bot user within the Slack context. |

Do not use workspace names, channel names, emails, or display names as primary routing keys. Names can change, are not guaranteed unique, or can collide; use IDs and store them alongside installation/workspace context.

## 3. Constrained Routing Model

A safe routing flow can be represented as follows:

```mermaid
flowchart TD
    A[Business event or background job] --> B[Resolve trusted tenant context]
    B --> C[Load tenant Slack installation]
    C --> D[Verify workspace and credential context]
    D --> E[Resolve allowed recipient key]
    E --> F{Destination belongs to installation?}
    F -->|Yes| G[Build message and send]
    F -->|No| H[Reject and record routing error]
    G --> I[Verify send response and record delivery]
```

The workflow should execute in order:

1. Extract `tenantId` from the authenticated context of the request, event, or background job.
2. Load the active Slack installation bound to that tenant.
3. Verify the credential belongs to the expected workspace/organization using stored verification results or an appropriate token-verification flow.
4. Use `eventType` and `recipientKey` to resolve an allowed destination.
5. Verify the destination belongs to the exact installation, workspace, and tenant.
6. Render the message, strip unauthorized data, and send via the adapter.
7. Record delivery status along with tenant, installation, event ID, and destination ID for traceability.

If any mandatory link is missing, the system should reject routing and place the event in a state requiring attention. Never fall back to a shared default channel or pick the first channel found in the database.

## 4. Storing Tenant-to-Slack-Installation Mappings

Instead of storing a single `SLACK_CHANNEL_ID` variable for the whole application, manage installations and destinations per tenant. A minimal data model can include:

| Table/entity | Key fields | Meaning |
| --- | --- | --- |
| `slack_installation` | `installation_id`, `tenant_id`, `enterprise_id`, `team_id`, `credential_ref`, `status` | Links a tenant to an installation and secrets managed outside the database. |
| `slack_destination` | `destination_id`, `installation_id`, `destination_key`, `destination_type`, `channel_id`, `user_id`, `enabled` | Allowed channels or recipients within the installation. |
| `notification_event` | `event_id`, `tenant_id`, `event_type`, `recipient_key`, `payload_ref`, `status` | Event pending delivery and its distribution status. |
| `slack_delivery` | `event_id`, `installation_id`, `destination_id`, `attempt`, `slack_ts`, `status`, `error_code` | Slack delivery outcome for tracing and retries. |

Important data constraints:

- `installation_id` must belong to the exact `tenant_id`.
- `destination_id` must reference the installation that owns that destination.
- `destination_key` should be unique within an installation, not necessarily globally across the system.
- An `event_id` must stay bound to its originating tenant; workers must never switch tenants during retries.
- `credential_ref` is only a reference to a secret manager, never plaintext token storage.
- When an installation is revoked or disabled, the router must stop using destinations belonging to that installation.

If a tenant has multiple workspaces, each workspace should have its own installation or context, and destinations must belong to the exact context. If a Slack Enterprise installation serves multiple workspaces, store both the enterprise ID and the workspace ID associated with each destination; never infer the target workspace solely from the enterprise ID.

## 5. Selecting Channels via Routing Keys Rather Than Arbitrary Input

Business services should emit a semantic key, such as `platform-operations`, `report-operations`, or `business-alerts`. They should not accept a raw channel ID from an external request and forward it verbatim to Slack.

For example, an event might contain:

```json
{
  "eventId": "evt-91d8f0",
  "tenantId": "tenant-42",
  "eventType": "REPORT_EXPORT_FAILED",
  "recipientKey": "report-operations",
  "subjectId": "EXP-8241",
  "severity": "ERROR"
}
```

`tenantId` in the example must be attached to the event from an authenticated server context. Never trust a client-supplied tenant value without verifying the current principal's permissions. `recipientKey` is a logical key; the router looks up an allowed channel ID within the tenant's installation.

Example per-tenant configuration:

```yaml
slack:
  tenants:
    tenant-42:
      installation-id: inst-42-prod
      expected-team-id: T012AB3CDE
      destinations:
        report-operations: C012REPORT
        platform-operations: C012PLATFORM
    tenant-77:
      installation-id: inst-77-prod
      expected-team-id: T077AB3CDE
      destinations:
        report-operations: C077REPORT
```

This is an illustrative structure; in production, credentials should be referenced via a secret manager and mappings are usually stored in a database or protected configuration. Do not commit tokens or webhook URLs to YAML files. Example channel IDs are synthetic placeholders.

## 6. Example Resolver in Java/Spring

Encapsulating destination lookup in a dedicated component ensures all notification types enforce the same policy. Data types can be modeled as follows:

```java
public record NotificationContext(
    String tenantId,
    String eventId,
    String eventType,
    String recipientKey
) {}

public record SlackInstallation(
    String installationId,
    String tenantId,
    String enterpriseId,
    String teamId,
    String credentialRef,
    boolean active
) {}

public record SlackDestination(
    String installationId,
    String teamId,
    String channelId
) {}
```

The resolver looks up tenant, installation, and allowed destination by key:

```java
@Service
public class SlackDestinationResolver {
    private final SlackInstallationRepository installations;
    private final SlackDestinationRepository destinations;

    public SlackDestinationResolver(
            SlackInstallationRepository installations,
            SlackDestinationRepository destinations) {
        this.installations = installations;
        this.destinations = destinations;
    }

    public SlackDestination resolve(NotificationContext context) {
        SlackInstallation installation = installations
            .findActiveByTenantId(context.tenantId())
            .orElseThrow(() -> new RoutingException("No Slack installation"));

        if (!installation.active()
                || !installation.tenantId().equals(context.tenantId())) {
            throw new RoutingException("Slack installation context mismatch");
        }

        return destinations.findEnabled(
                installation.installationId(),
                context.recipientKey())
            .filter(destination -> destination.installationId()
                .equals(installation.installationId()))
            .filter(destination -> destination.teamId()
                .equals(installation.teamId()))
            .orElseThrow(() -> new RoutingException(
                "Destination is not allowed for this installation"));
    }
}
```

This sketch illustrates the constraints. In real implementations, specify how to handle a tenant with multiple active installations: the context must name the intended installation or the router must apply an unambiguous selection rule with workspace checks. Never call `findFirst()` on an installation list without an explicit rule.

The delivery layer receives a destination verified by the resolver and retrieves credentials via `credentialRef`. Never allow business services to pass arbitrary tokens, webhook URLs, or channel IDs into the sender. If using Incoming Webhooks, the destination must point to the webhook secret created for that exact channel; if using the Web API, the sender uses the installation's bot token and verified channel ID.

## 7. Routing to Specific Users

Some events need to notify a specific assignee, such as a task requester or ticket handler. When sending directly to a user, map the internal account to a Slack user ID in the exact workspace.

Do not route based solely on email or display name. Emails can change, be hidden by privacy settings, or collide across linked records; display names are not guaranteed unique. Persist verified mappings such as:

| Application context | Slack context | Notes |
| --- | --- | --- |
| `tenantId` + `internalUserId` | `installationId` + `teamId` + `slackUserId` | Links accounts within the right tenant and workspace. |
| `recipientKey=report-owner` | Slack user ID of the assignee | Use only while the user mapping remains valid. |
| `recipientKey=report-operations` | Channel ID of the reporting team | Use for a group rather than an individual. |

When sending DMs via the Web API, the application typically needs to open or resolve the appropriate conversation and post to the returned conversation ID. Permissions and API behavior must be verified for the Slack method in use. Do not assume a user ID can substitute directly for a channel ID across all delivery methods.

Before naming or mentioning a user in a message, verify the person belongs to the right workspace and is relevant to the event. Mentions should be built from verified Slack user IDs rather than directly concatenating user-supplied strings. Limit `@here` or `@channel` mentions because they disrupt entire groups; use them only when alerting policy permits.

If the user mapping is missing, the user has left the workspace, or the user is no longer authorized to view the content, the router should apply a defined fallback for that event type, such as the owning team's channel. Fallbacks must be configured per tenant and tested; never divert to a shared default account's DM.

## 8. Incoming Webhooks and Web API in Multi-Tenant Routing

The two delivery mechanisms bind destinations differently:

| Criterion | Incoming Webhooks | Slack Web API |
| --- | --- | --- |
| Credential | Webhook URL bound to the chosen destination | Token of the app installation |
| Channel selection | Router picks the webhook URL created for that channel | Request passes an allowlisted channel ID |
| Multi-tenant | Manage separate webhooks per tenant/workspace/channel | Manage separate installations/tokens and channel mappings per tenant |
| Threads | Can reply to threads when holding a valid `thread_ts` in the webhook's channel | Can pass `thread_ts` alongside channel ID via the appropriate method |
| Workspace check | Compare webhook metadata in configuration; URLs do not use `auth.test` | Can verify token via `auth.test` and cross-check workspace/identity |

Never share a single webhook URL or bot token across tenants unless that sharing is an explicitly controlled installation design. With the Web API, a valid token is not enough: the bot still needs scopes and channel permissions. With webhooks, the URL must belong to the right workspace and channel. Both mechanisms require verifying installation context before sending.

## 9. Preventing Data Leakage via Slack Connect and Shared Channels

Slack Connect channels can include members from external organizations. A channel being visible in a workspace does not mean all tenant data is permitted there.

Before routing sensitive information to a channel with external members, enforce a data classification policy and confirm the channel is approved for that content type. For instance, a generic "job completed" notice may be shareable, whereas content containing customer names, transaction data, or personal information may need to stay in internal systems.

For channels shared among multiple internal teams, clarify which teams are authorized to view each event type. Do not infer notification eligibility merely because a channel exists or the bot can post there. Bot posting permissions and member reading permissions are separate concerns; the application must ensure content reaches only an approved destination.

Store policy attributes on destinations, such as `allowedEventTypes`, `dataClassification`, `externalMembersAllowed`, and `enabled`. Before rendering, check whether the event type and data classification are compatible with the destination. If not, reject delivery or route to an approved internal destination for that tenant.

## 10. Handling Installation or Mapping Changes

Slack links can change when customers uninstall or reinstall the app, switch workspaces, change channels, or alter membership permissions. The system needs lifecycle statuses for installations and destinations, such as `PENDING`, `ACTIVE`, `SUSPENDED`, and `REVOKED`.

When the app is uninstalled or a token is revoked:

1. Mark the installation inactive or revoked.
2. Stop selecting destinations belonging to that installation.
3. Retain unsent events in the tenant-scoped queue and flag the appropriate routing/authentication error.
4. When an admin reinstalls the app, create or update the installation via the new verification workflow.
5. Verify workspace ID, credentials, channel membership, and mappings before replaying still-valid events.

When a channel is deleted or the bot is removed from a channel, do not keep infinitely retrying the same destination. Flag a configuration or permission error, notify administrators via an appropriate operational channel, and retry only after the mapping or permissions are fixed.

If a channel is replaced, never automatically divert queued messages to a new channel just because the names match. An administrator must confirm the new destination belongs to the right tenant and workspace before updating the mapping. For older events, evaluate freshness and sensitivity before replaying.

## 11. Testing Against Cross-Tenant and Wrong-Recipient Misdelivery

Routing tests must prove both valid cases and rejection cases. Essential tests include:

- **Tenant isolation:** an event from tenant A cannot resolve an installation or destination from tenant B.
- **Workspace mismatch:** a token for workspace A cannot post to a channel ID configured for workspace B.
- **Installation disabled:** a revoked or suspended installation cannot be selected as a destination.
- **Unknown recipient key:** an unmapped `recipientKey` must return an explicit error; never use a cross-tenant default destination.
- **Cross-tenant user mapping:** a Slack user ID linked to another tenant/workspace must not be used for DMs or mentions.
- **Channel policy:** a destination disallowing the event type or data classification must be rejected.
- **Slack Connect:** restricted content must not be sent to a channel with external members without approval.
- **Retry stability:** retries preserve the original tenant, installation, and event ID; never re-route to a different tenant.
- **Revocation:** when the app is uninstalled or credentials are revoked, the system halts delivery and records a remediation-needed status.

Example unit test for tenant boundaries:

```java
@Test
void mustRejectDestinationFromAnotherTenant() {
    NotificationContext context = new NotificationContext(
        "tenant-42", "evt-91d8f0", "REPORT_EXPORT_FAILED", "report-operations"
    );

    when(installations.findActiveByTenantId("tenant-42"))
        .thenReturn(Optional.of(installationFor("tenant-42", "inst-42", "T012")));
    when(destinations.findEnabled("inst-42", "report-operations"))
        .thenReturn(Optional.of(destinationFor("inst-77", "T077", "C077REPORT")));

    assertThrows(RoutingException.class, () -> resolver.resolve(context));
}
```

This illustrates a negative test: the repository returns a destination with a mismatched installation/workspace, and the resolver must reject it. Real test suites should also verify that repository queries already filter by tenant/installation at the database layer, avoiding loading cross-tenant rows and relying solely on Java-layer checks.

In integration tests, use dedicated test workspaces and test channels for each test tenant. Never use production credentials or channels containing real customer data. Test logs should record only allowed IDs, statuses, and error codes—never tokens or webhook URLs.

## 12. Observing and Tracing a Delivery

Every delivery attempt should have a delivery record linked to the event and tenant. Useful fields include:

- `eventId`, `tenantId`, and `eventType`.
- Selected `installationId`, `enterpriseId`, and `teamId`.
- `destinationId`, `destinationKey`, and destination type.
- `attempt`, send timestamp, status, and Slack error code.
- `channelId` and `ts` returned by Slack when available.
- `correlationId` linking to the source job's logs and traces.

Never log access tokens, webhook URLs, or sensitive payload contents. If payload inspection is needed, store a reference to an access-controlled record with an enforced retention period. Metrics should separate internal routing errors from Slack API errors, such as `routing_rejected`, `workspace_mismatch`, `credential_invalid`, `not_in_channel`, `rate_limited`, and `delivery_failed`.

When investigating a notification that appeared in the wrong channel, trace from the originating event: which tenant emitted it, which installation the resolver picked, which destination was chosen, which workspace ID was verified, and which channel Slack returned in its response. Never draw conclusions solely from message text or channel name.

## 13. Safe Routing Checklist

Before promoting the integration to production, confirm the following:

- [ ] Tenant ID is derived from an authenticated server context and permanently bound to the event.
- [ ] Each Slack installation has its own status, workspace/organization ID, and credential reference.
- [ ] Destinations are scoped to an installation and use explicit routing keys.
- [ ] The router does not accept arbitrary channel IDs or webhook URLs from clients or untrusted payloads.
- [ ] Tokens are verified against the expected workspace; webhooks are managed separately per issued destination.
- [ ] Target channels and user recipients belong to the right workspace, tenant, and data policy.
- [ ] No global fallback is used when a mapping is missing or mismatched.
- [ ] Retries preserve the original event's tenant and installation context.
- [ ] Negative tests exist for cross-tenant access, workspace mismatch, revoked installations, and invalid destinations.
- [ ] Delivery logs contain enough identifiers for tracing without secrets or sensitive data.

## 14. Key Principles to Remember

The application tenant, Slack organization, and Slack workspace are distinct boundaries. Model their relationships explicitly and bind every destination to a specific installation. Use stable IDs such as `tenantId`, `installationId`, `teamId`, `channelId`, and `userId`; avoid routing by display names or client-supplied values.

The router must verify tenant, credential, workspace, and destination before sending. Incoming Webhooks need dedicated URLs for their bound destinations; the Web API needs the right installation's token and an allowlisted channel ID. For DMs, mentions, and Slack Connect, enforce recipient mappings and dedicated data policies. When any constraint mismatches, reject delivery and record the error for remediation. These rules ensure notifications reach the right team, preserve tenant data boundaries, and prevent a configuration mistake from becoming a data leak.
