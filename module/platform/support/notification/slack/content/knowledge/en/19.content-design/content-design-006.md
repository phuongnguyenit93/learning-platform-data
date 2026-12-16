# Routing by Owning Team and Avoiding Sending the Same Content to Too Many Places

A Slack notification is only useful when it reaches the exact team responsible for handling it. If an alert for `payment-api` is sent simultaneously to `#backend`, `#platform`, `#on-call`, `#incidents`, and a project channel, readers struggle to tell which channel is primary, who must respond, and where discussion should happen. Broadcasting the same content to many places also increases message volume, mentions, retries, and rate-limit risk.

A notification system for Java/Spring should have a routing layer independent of business logic and transport. This layer determines the workspace, primary channel, owning team, and update handling based on event attributes. Next, the distribution policy decides whether additional broadcasting is needed or whether to send one message and continue discussion in its thread.

This lesson explains how to build routing based on service/team ownership, manage destination channels using Slack channel IDs, choose one primary destination, control fan-out, handle fallbacks, deduplicate repeated content, and test routing decisions. The goal is to deliver alerts to the accountable people without sending unnecessary duplicate alerts across multiple channels.

## 1. Distinguishing Routing, Fan-Out, and Audience

Three decisions are often lumped into a single message-sending snippet:

- **Routing**: determines which workspace and channel receive the message.
- **Fan-out**: decides how many destinations a single event is sent to.
- **Audience**: determines which group or individuals need to be notified, via mentions or channel membership.

Example of a `payment-api` incident:

| Decision | Outcome |
|---|---|
| Routing | Workspace `production-vn`, channel `#team-payment` |
| Primary destination | Channel ID `C012PAYMENT` |
| Audience | Payment on-call |
| Fan-out | Do not send a copy to `#team-backend` |
| Updates | Reply in the incident thread |
| Escalation | Send to `#incident-command` only when severity escalates to `CRITICAL` |

Sending a message to five channels is fan-out. Sending to one channel while mentioning the wrong group means routing is right but audience is wrong. Sending to the right channel while creating a new message on every update means the destination is right but distribution policy causes noise.

Separate these steps into independent policies so each can be tested and changed independently.

## 2. Identifying the Owning Team from Business Data

Do not infer teams arbitrarily from channel names or service name strings. The application needs an authoritative source of ownership data.

Ownership sources can include:

- A service catalog storing service owners and support teams.
- Routing configuration managed in a repository.
- A service-to-team mapping table in the database.
- Metadata from deployment or incident management systems.
- Approved business-domain rules.

An event should carry sufficient attributes for routing:

| Attribute | Example | Role |
|---|---|---|
| `workspace_key` | `production-vn` | Select Slack installation |
| `service` | `payment-api` | Look up owning team |
| `owner_team` | `payments` | Identify accountable group |
| `environment` | `production` | Select environment-specific route |
| `event_type` | `incident.opened` | Select distribution policy |
| `severity` | `HIGH` | Decide escalation |
| `incident_id` | `INC-2026-031` | Dedupe and group updates |
| `correlation_id` | `evt-01J...` | Trace from source to delivery |

`owner_team` can be resolved from the service catalog rather than trusting values sent directly by callers. If an incoming event carries both `service` and `owner_team` and they mismatch the catalog, routing should reject or flag for review rather than silently routing to a caller-claimed team.

### 2.1. Ownership Must Have Clear Accountability

One team may own multiple services; one service may also have a primary owner and a secondary/supporting team. Define who the primary owner is so multiple teams do not each assume the other will handle an alert.

Example:

| Service | Primary owner | Supporting team |
|---|---|---|
| `payment-api` | Payments | Platform |
| `catalog-api` | Commerce | Search |
| `identity-api` | Identity | Security |
| `notification-worker` | Platform | Product team |

A supporting team does not automatically become a destination for every alert. Add a supporting team only when the event requires their expertise or action.

If a service lacks an owner, use an explicitly managed fallback route such as `#service-ownership-triage`. Record `owner_missing` so the service catalog gets updated. Never broadcast alerts to every team just because no owner was found.

## 3. Using Slack Channel IDs as Destination Identifiers

In code, store Slack channel IDs rather than relying on channel names like `#team-payment`.

Channel names can change, channels can be archived, and the same name can exist across multiple workspaces. Channel IDs are stable within a workspace.

Configuration example:

~~~yaml
slack:
  routes:
    production-vn:
      payments:
        primaryChannelId: "C012PAYMENT"
        mentionUserGroupId: "S012PAYONCALL"
      platform:
        primaryChannelId: "C012PLATFORM"
      ownership-triage:
        primaryChannelId: "C012TRIAGE"
~~~

The IDs above are illustrative data. In production, they must come from verified Slack installations and channels.

A destination should be identified by the pair:

~~~text
workspace_id + channel_id
~~~

Do not use channel ID alone as a global key because multi-workspace routing must remain scoped to each installation.

If channel names need to appear in an admin UI, store the display name for readability while still using the ID when sending. When a channel is archived or the bot is removed from the channel, the sender must return a clear routing error and mark the route as needing repair.

## 4. Designing a Routing Matrix

A routing matrix defines which team receives which event types, in which environment, and how.

Example:

| Environment | Owner team | Event type | Primary channel | Fan-out |
|---|---|---|---|---|
| Production | Payments | Incident opened | `#team-payment` | None |
| Production | Payments | Severity critical | `#team-payment` | Escalate `#incident-command` |
| Production | Platform | Deployment failed | `#team-platform` | None |
| Staging | Payments | Deployment completed | `#team-payment-staging` | None |
| Production | Commerce | Job failed | `#team-commerce` | None |
| Any | Unknown | Incident opened | `#service-ownership-triage` | None |

The routing matrix must also define unmatched cases. Avoid an implicit fallback to a broad default channel when that channel contains many people who do not need those alerts.

Rule evaluation order should be explicit:

1. Validate workspace/installation.
2. Identify service and primary owner.
3. Determine event type and severity.
4. Apply the most specific matching rule.
5. Select primary destination.
6. Compute escalation/fan-out if policy permits.
7. Verify destination is active and bot has posting rights.
8. Persist the routing decision.

More specific rules should override general rules. For example, `production + payments + incident.critical` overrides `production + payments + incident.*`.

If two rules share equal specificity/priority yet point to different primary channels, configuration validation must reject them. Never pick the first matching rule arbitrarily.

## 5. Versioned Routing Configuration Model

Routing policies evolve with ownership, teams, and channel structure. Configurations should be versioned and auditable.

YAML example:

~~~yaml
version: 12
workspaceKey: production-vn
defaultRoute: ownership-triage

teams:
  payments:
    primary:
      channelId: C012PAYMENT
    mention:
      userGroupId: S012PAYONCALL
      onlyFor:
        - incident.critical

  platform:
    primary:
      channelId: C012PLATFORM

  commerce:
    primary:
      channelId: C012COMMERCE

rules:
  - id: payment-critical-escalation
    service: payment-api
    environment: production
    eventType: incident.critical
    ownerTeam: payments
    escalation:
      channelId: C012INCIDENT
      mode: additional

  - id: payment-normal-incident
    service: payment-api
    environment: production
    eventType: incident.*
    ownerTeam: payments
    escalation: none
~~~

This illustrative configuration shows that the primary channel is always resolved from the owner team; escalation is a separate conditional action. Validate channel IDs, workspace keys, team keys, rule priorities, and destinations before publishing changes.

Do not place bot tokens or webhook URLs inside routing files. Configuration should hold only destination IDs and references to installations or secret stores.

### 5.1. Changing Routing Safely

When updating routing:

- Validate the new configuration before activating it.
- Verify destinations exist in the workspace.
- Verify the bot can post messages to those channels.
- Ensure no two primary rules share identical priority and matching conditions.
- Record version, author, and change timestamp.
- Support rolling back to a previous version.
- Do not alter destinations of already-sent jobs.
- For queued jobs, define clearly whether they use creation-time or current routing versions.

A good practice is storing `routing_version` on the notification job. When a worker processes it, it uses the policy version decided at creation unless the event type allows re-routing. This preserves auditability for why an alert reached a particular channel.

## 6. Choosing One Primary Destination per Event

By default, each event should have only one primary channel. Recipients know this is the place to discuss and track that event's status.

Example of a `payment-api` incident:

~~~text
Incident INC-2026-031
  |
  +--> Primary: #team-payment
          |
          +--> Root message
          +--> Investigation updates in thread
          +--> Recovery update in same thread
~~~

Do not send the same root message to `#team-payment`, `#team-platform`, and `#incidents` just for visibility. If Platform assistance is needed, mention the right group or trigger a deliberate escalation. The incident command channel should receive updates only when severity or coordination roles require it.

One primary destination helps:

- Establish primary accountability.
- Avoid fragmented discussions across channels.
- Reduce duplicate messages.
- Simplify storing `channel_id` and `message_ts` for thread updates.
- Measure delivery success and queue age cleanly per route.

Periodic summaries can go to a management channel, but that is a separate notification type with aggregated content and its own cadence—not an automatic copy of every alert.

## 7. When Is Fan-Out Allowed?

Fan-out is useful when multiple teams genuinely must act independently or an event spans multiple teams. However, fan-out must be policy-driven, not based on “this channel might also find it interesting”.

Valid fan-out cases:

- Critical incidents requiring coordination between the owning team and incident command.
- Security incidents requiring parallel work by security and service owners.
- Events impacting multiple services with distinct owners.
- Platform deployments affecting multiple downstream teams where each must take specific action.

Cases where you should not fan out:

- A service fails and other teams only need passive awareness.
- Every retry re-posts to all channels.
- A minor incident status update posts a fresh root message everywhere.
- Merely because an owner could not be found.
- The exact same message is sent to a team channel, project channel, and general channel without tailored content.

Before adding a destination, ask: what independent action does the group in that destination need to take? If no independent action is required, do not send a copy.

### 7.1. Bounded and Justified Fan-Out

Each route can define:

- `maxDestinations`: maximum number of destinations per notification.
- `allowedEventTypes`: event types permitted to fan out.
- `minimumSeverity`: minimum severity required to add destinations.
- `destinationRole`: `primary`, `escalation`, or `awareness`.
- `reason`: business justification for adding the destination.

Policy example:

~~~yaml
fanout:
  maxDestinations: 2
  rules:
    - eventType: incident.critical
      destinations:
        - channelId: C012PAYMENT
          role: primary
        - channelId: C012INCIDENT
          role: escalation
    - eventType: incident.opened
      destinations:
        - channelId: C012PAYMENT
          role: primary
~~~

A cap of 2 is just an example; the right limit depends on organization structure. What matters is that every extra destination comes from an explicit rule with an auditable reason.

Do not let callers pass arbitrary channel lists into the notification API. Callers should submit only the event and business attributes; the routing service owns destination selection.

## 8. Escalation Is Different from Broadcast

Escalation is an intentional change in response level or accountable team. Broadcast simply copies information to multiple places.

Example:

- Incident starts in `#team-payment`.
- After 10 minutes without owner acknowledgement, escalation policy posts to `#incident-command`.
- Severity rises to `CRITICAL`; the incident commander is mentioned.
- Once someone claims ownership, ongoing updates continue in the primary thread.

Escalation should have explicit triggers:

- Severity increases.
- No acknowledgement within SLA.
- Impact crosses a threshold.
- Incident spreads to additional services.
- Owning team requests assistance.

Do not re-send the same alert on every poll to remind people. If reminders are needed, use a dedicated reminder with a defined cadence, acknowledgement state, and send cap.

Each escalation should carry an `escalation_level` or `escalation_id` to prevent repeating the same stage. Once escalated, do not recreate the same escalation merely because a worker reprocesses a duplicate event.

## 9. Using Threads to Keep Same-Event Updates Together

After posting the root message to the primary channel, store `channel_id`, `message_ts`, and `incident_id`. Subsequent updates for that incident go into the thread using the root message's `thread_ts`.

Example:

~~~text
#team-payment

[HIGH] INC-2026-031 — Payment API database error
Impact: New payment requests may fail.
Owner: Payments on-call
Next: Check connection pool.
Open incident: ...

  ├── 10:48 — Confirmed error on db-prod-02.
  ├── 11:02 — Shifted traffic to standby node.
  └── 11:15 — Service recovered, continuing monitoring.
~~~

Threads prevent one incident from spawning dozens of new root messages. Nor do you need to send every reply to every escalated channel. Escalation channels can receive a closing outcome update when coordination roles require it; detailed investigation remains in the primary thread.

Store message references per destination:

~~~sql
CREATE TABLE slack_notification_destination (
    id BIGSERIAL PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    destination_role VARCHAR(24) NOT NULL,
    message_ts VARCHAR(32),
    thread_ts VARCHAR(32),
    delivery_status VARCHAR(24) NOT NULL,
    routing_version BIGINT NOT NULL,
    UNIQUE (notification_id, workspace_id, channel_id)
);
~~~

A notification can have multiple destinations when fan-out is allowed, but each destination gets its own delivery record. Never share a single `message_ts` across multiple channels.

## 10. Preventing Duplicate Delivery of the Same Content

Distinguish two types of duplication:

1. **Delivery duplicate**: the same job/event is reprocessed due to retries, worker restarts, or broker redelivery.
2. **Semantic duplicate**: two events with different IDs describe the same state or the same incident.

Use idempotency keys to stop delivery duplicates. For semantic duplicates, you need a business key and aggregation policy.

Business key example:

~~~text
workspace_id : incident_id : notification_type : state_version
~~~

Examples:

~~~text
T012ABCDEF:INC-2026-031:INCIDENT_OPENED:1
T012ABCDEF:INC-2026-031:INCIDENT_UPDATE:4
T012ABCDEF:INC-2026-031:INCIDENT_RESOLVED:5
~~~

If `INCIDENT_OPENED` at version 1 has already been sent, another event generating the same content is deduplicated. When `state_version` increments, meaningful new updates are still sent.

Do not dedupe solely on `service + severity`. Two independent incidents for the same service can occur concurrently. Business keys must include an incident/event identifier or appropriate aggregate key.

### 10.1. Storing Dedupe Keys with a Unique Constraint

Delivery idempotency table example:

~~~sql
CREATE TABLE slack_delivery_dedupe (
    idempotency_key VARCHAR(256) PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ
);
~~~

When creating a delivery, insert the key atomically. If the key already exists, do not create another delivery for the same destination and semantic event.

If fan-out is permitted, key per destination or store a notification-level key and create per-destination records with their own unique constraints. Never accidentally let one shared key block a legitimate escalation destination.

### 10.2. Bounded Content-Hash Deduplication

Hashing message content helps detect identical messages, but it should not be the sole key. Identical text can belong to two distinct incidents; minor punctuation tweaks can still represent the same event.

If using a content hash, combine it with business identity, event type, destination, and a time window. Example:

~~~text
hash(
  workspace_id,
  incident_id,
  event_type,
  destination_id,
  normalized_payload
)
~~~

Do not feed tokens, webhook URLs, or personal data into loggable hash inputs. Use HMAC if payloads contain sensitive fields and a non-reversible fingerprint is needed.

## 11. Coalescing Updates into One Notification

When the same service emits many events close together, aggregate them into one summary or send only on meaningful state transitions rather than sending every event.

Example of 50 timeouts in two minutes:

~~~text
Avoid:
  50 identical messages in #team-payment

Better:
  One alert:
  payment-api recorded 50 timeouts in 2 minutes.
  Impact: checkout may fail.
  Status: Investigating.
  Open incident: INC-2026-031
~~~

Techniques:

- **Coalescing**: group multiple events of the same type within a short window.
- **Aggregation**: report count, time range, and a representative error sample.
- **Debounce**: wait briefly before sending to avoid flapping alerts.
- **State transition**: send only when transitioning OK to DEGRADED, OPEN to RESOLVED, or when severity changes.
- **Thread update**: post updates for the same incident to its thread rather than creating new root messages.
- **Digest**: batch non-urgent notices into scheduled summaries.

Do not delay critical alerts just to wait for an aggregation window. Policies need explicit exceptions by severity and event type.

## 12. Routing Fallbacks and Destination Failures

A route may fail to deliver because:

- Channel ID does not exist or the channel is archived.
- Bot has not been invited to the channel.
- Installation was uninstalled or credentials expired.
- Workspace mismatches the route.
- Channel was replaced without updating configuration.
- Slack API returned a permission or destination error.

Never fall back to a channel in another workspace. Never fall back to a broader default channel without an explicit policy.

Failures can be categorized as follows:

| Failure | Handling |
|---|---|
| Unknown service owner | Route to configured ownership triage |
| Unknown workspace installation | `BLOCKED`, installation configuration needed |
| Channel archived / not found | `BLOCKED`, route update needed |
| Bot not in channel | `BLOCKED`, invite bot or choose valid destination |
| HTTP 429 | Retry per `Retry-After`, keeping same destination |
| HTTP 5xx / network | Retry with backoff, preserving idempotency |
| Missing permission | Do not retry infinitely; raise configuration alert |
| Destination disabled | Do not auto-select a substitute channel |

If fallback is allowed, it must stay in the same workspace and be explicitly configured per notification type. Record `fallback_reason` and actual destination for auditing.

For critical incidents, if the primary destination fails, an approved emergency route may be used. Never broadcast indiscriminately to all channels just to increase the chance someone sees it.

## 13. Designing the Routing Service in Java/Spring

Separate the event model, resolver, and distribution policy.

Model example:

~~~java
public record SlackRoutingEvent(
    String workspaceKey,
    String service,
    String environment,
    String eventType,
    String severity,
    String incidentId,
    long stateVersion
) {}
~~~

Routing decision result:

~~~java
public record SlackDestination(
    String workspaceId,
    String channelId,
    DestinationRole role,
    String mentionUserGroupId
) {}

public enum DestinationRole {
    PRIMARY,
    ESCALATION,
    AWARENESS
}

public record SlackRoutingDecision(
    List<SlackDestination> destinations,
    long routingVersion,
    String reason
) {}
~~~

Resolver:

~~~java
public interface SlackRoutingResolver {
    SlackRoutingDecision resolve(SlackRoutingEvent event);
}
~~~

Dispatcher:

~~~java
public class SlackNotificationDispatcher {
    private final SlackRoutingResolver routingResolver;
    private final SlackDeliveryService deliveryService;

    public void dispatch(SlackRoutingEvent event, SlackMessage message) {
        SlackRoutingDecision decision = routingResolver.resolve(event);

        if (decision.destinations().isEmpty()) {
            throw new NoSlackRouteException(event.service());
        }

        for (SlackDestination destination : decision.destinations()) {
            deliveryService.deliver(
                destination,
                message,
                event.incidentId(),
                decision.routingVersion()
            );
        }
    }
}
~~~

This is a minimal example. `SlackRoutingResolver` must validate workspace and channel, enforce fan-out limits, dedupe per destination, and return an auditable decision. `SlackDeliveryService` handles individual delivery records, rate limiting, and retries. Do not let business services loop over channel lists directly.

In production, resolve and persist the decision within the notification job creation transaction; workers then deliver to the decided destinations. This prevents routing policy changes from shifting targets mid-flight between event creation and retry.

## 14. Choosing When to Snapshot Routing

Two strategies exist:

| Strategy | Meaning | When suitable |
|---|---|---|
| Snapshot at creation | Save destinations and routing version when creating the notification | Incidents, audits, notifications requiring consistency |
| Resolve at delivery | Compute destination right before worker sends | Digests or notices that can follow latest ownership |

For open incidents, usually snapshot the primary channel at creation so updates stay in the same thread. If service ownership changes while an incident is open, execute an explicit handoff workflow: notify the new owner, record the new channel, and update routing state.

For unsent reminders or periodic digests, re-resolving against current configuration before sending can work. Still verify the destination belongs to the right workspace and record the actual version used.

Do not mix both strategies undocumented. If retries silently re-resolve to a new channel after every failure, the same notification can scatter across multiple places.

## 15. Mentioning the Owning Team at the Right Time

Mentions help draw attention, but wrong or excessive mentions train recipients to ignore alerts.

Slack supports mentioning a user group by its user group ID using the syntax:

~~~text
<!subteam^S012PAYONCALL>
~~~

Use verified workspace IDs; never build strings like `@payments-oncall` assuming Slack will resolve the group.

Mention policies should evaluate:

- Severity.
- Event type.
- Primary owner.
- Acknowledgement state.
- Quiet hours and on-call schedule.
- Whether the recipient was already mentioned in the current incident.

Example:

| Event | Mention |
|---|---|
| Successful deployment | No mention |
| `MEDIUM` incident | No mention, or mention owner per policy |
| `HIGH` incident | Mention primary team's on-call |
| `CRITICAL` incident | Mention on-call and escalation role |
| Thread update without severity change | Do not repeat mention |
| Incident resolved | Do not re-mention entire group unless workflow requires |

Do not use `@channel`, `@here`, or `@everyone` by default. Broad mentions require explicit rules constrained by severity.

Persist `mentioned_group_ids` or `mention_state` to avoid repeating mentions on every update. A new escalation stage may trigger a new mention if policy defines it as a new state transition.

## 16. Managing Channel Lifecycles and Bot Permissions

A routing policy can be data-correct yet fail delivery if the bot lacks channel access.

When adding a new route:

1. Verify channel ID belongs to the intended workspace.
2. Check that the channel is not archived.
3. Invite the bot to the private/public channel per governance process.
4. Verify the bot can post messages.
5. Send a test notification containing no production data.
6. Mark the route `ACTIVE` after verification.

Periodically audit critical routes and alert if a channel is archived or the bot is removed. Do not test channels by posting frequent probe messages into live operational channels; use read APIs or a dedicated test channel.

If a channel is renamed, its ID remains the routing key. Update the display name in admin configuration without changing the destination while the channel ID stays valid.

## 17. Coordinating Rate Limits per Destination

When fanning out to multiple destinations, each channel has its own posting rate limit and the workspace has overall limits. The routing service needs to coordinate with sender limiters.

Example of a critical incident sent to two channels:

~~~text
Notification job
      |
      +--> Workspace limiter
      |
      +--> Primary channel limiter
      |
      +--> Escalation channel limiter
~~~

Do not fire dozens of copies concurrently and wait for Slack to return HTTP 429. Enforce fan-out caps before creating delivery jobs, then pass each destination through appropriate rate limiters.

If one destination hits 429, delay delivery only for that destination. You do not necessarily delay an independent primary channel if its quota and policy are separate—while still respecting applicable workspace/method limits.

Retries must not create a new delivery with a new idempotency key. Preserve `notification_id`, destination key, and attempt history so worker restarts never spawn duplicates.

## 18. Auditing Routing Decisions

When operators ask “Why was this alert posted to that channel?”, the system must be able to answer.

Store a routing decision record containing:

- Notification ID and event ID.
- Workspace/installation key.
- Service and resolved owner team.
- Event type, severity, and environment.
- Routing version.
- Primary destination.
- Additional destinations and roles.
- Fan-out/escalation reason.
- Fallback reason if applicable.
- Dedupe decision.
- Decision timestamp.

Example:

~~~json
{
  "notification_id": "ntf-01JXYZ123",
  "workspace_key": "production-vn",
  "service": "payment-api",
  "owner_team": "payments",
  "event_type": "incident.critical",
  "routing_version": 12,
  "destinations": [
    {
      "channel_id": "C012PAYMENT",
      "role": "PRIMARY",
      "reason": "service_owner"
    },
    {
      "channel_id": "C012INCIDENT",
      "role": "ESCALATION",
      "reason": "critical_severity"
    }
  ]
}
~~~

Never log tokens, webhook URLs, or sensitive payloads in routing audits. Store a payload hash or reference for traceability without duplicating full data.

## 19. Metrics to Measure Fan-Out and Noise

Track not just successful sends, but also destinations per notification.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `slack_routing_decisions_total` | Total routing decisions made |
| `slack_routing_no_owner_total` | Events where no owner was found |
| `slack_routing_fallback_total` | Number of times fallback was used |
| `slack_notification_destinations_per_event` | Destinations per event |
| `slack_notification_fanout_total` | Additional deliveries beyond primary |
| `slack_delivery_duplicate_suppressed_total` | Deliveries blocked by deduplication |
| `slack_delivery_by_destination_total` | Deliveries by destination type |
| `slack_route_blocked_total` | Routes blocked by permissions or config |
| `slack_thread_updates_total` | Updates posted inside threads |
| `slack_escalations_total` | Total escalations triggered |

Quality indicators:

- Share of notifications with exactly one primary destination.
- Mean and p95 fan-out.
- Duplicate suppression rate.
- Alerts landing in ownership triage.
- Routes failing due to missing bot permissions.
- Frequency of on-call group mentions.
- Share of incidents updated in threads vs. spawning new root messages.

Do not use channel IDs as metric labels if destination counts are large and volatile; use logs or audit tables for per-channel drill-downs.

## 20. Testing Routing and Fan-Out

Test the resolver separately against the routing matrix and test the dispatcher to guarantee delivery counts match policy.

| Scenario | Input | Expected outcome |
|---|---|---|
| Service with owner | `payment-api`, `production` | Primary `#team-payment` |
| Escalated to `CRITICAL` | Payment incident | Primary + escalation channel per rule |
| `HIGH` severity | Payment incident | Primary only if policy excludes escalation |
| Service without owner | Unknown service | Ownership triage, `owner_missing` recorded |
| Non-existent workspace | Invalid workspace key | Blocked, no fallback to another workspace |
| Conflicting rules | Two primaries with equal priority | Config validation fails |
| Archived channel | Inactive destination | Route blocked, config fix needed |
| Bot not in channel | Missing permission | Blocked, no looping sends to another channel |
| Duplicate event | Same business key | No duplicate delivery created |
| Incident update | Existing incident root message | Reply in primary thread |
| Incident resolved | New state version | Single recovery update, no multiple root messages |
| Fan-out exceeds cap | Multiple matching rules | Config rejected or capped per policy |
| Single destination retry | HTTP 429 | Retry same destination/idempotency key |
| Routing config changed | Job with older version | Use snapshot or defined re-route policy |
| Mention already sent | Update without severity change | No repeated mention |

Resolver unit test example:

~~~java
@Test
void routesPaymentIncidentToItsPrimaryOwner() {
    SlackRoutingEvent event = new SlackRoutingEvent(
        "production-vn",
        "payment-api",
        "production",
        "incident.opened",
        "HIGH",
        "INC-2026-031",
        1L
    );

    SlackRoutingDecision decision = resolver.resolve(event);

    assertThat(decision.destinations()).hasSize(1);
    assertThat(decision.destinations().get(0).channelId())
        .isEqualTo("C012PAYMENT");
    assertThat(decision.destinations().get(0).role())
        .isEqualTo(DestinationRole.PRIMARY);
}
~~~

Escalation test example:

~~~java
@Test
void criticalPaymentIncidentAddsOnlyConfiguredEscalation() {
    SlackRoutingEvent event = new SlackRoutingEvent(
        "production-vn",
        "payment-api",
        "production",
        "incident.critical",
        "CRITICAL",
        "INC-2026-031",
        2L
    );

    SlackRoutingDecision decision = resolver.resolve(event);

    assertThat(decision.destinations())
        .extracting(SlackDestination::channelId)
        .containsExactly("C012PAYMENT", "C012INCIDENT");
}
~~~

Model names and test frameworks are examples. Add tests covering real workspaces, verified channel IDs, rule precedence, fan-out caps, duplicate deliveries, and thread lifecycles.

## 21. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Sending all alerts to a general channel | Owners struggle to recognize accountability | Route by service owner |
| Inferring owner from channel name | Renames or collisions break routing | Use service catalog and channel IDs |
| Sending every event to multiple teams | Fan-out noise and rate limits | One primary destination, conditional escalation |
| Not storing routing version | Cannot explain past routing decisions | Snapshot version and audit record |
| Letting callers pass channel lists | Wrong channels or excessive destinations | Routing service controls destinations |
| Sharing one `message_ts` across channels | Thread replies fail or hit wrong target | Store per-channel message references |
| Posting a new root message per update | Channel floods with notices | Use incident threads |
| Defaulting to `@channel` mentions | Too many people disturbed | Mention owner/on-call per severity |
| Retries generating new notification IDs | Same alert appears multiple times | Preserve idempotency key across retries |
| Falling back to any arbitrary channel | Data may reach wrong audience | Configured fallback within same workspace |
| Deduplicating only by service/severity | Merges two independent incidents | Use incident/business identity |
| Skipping bot membership checks | Route resolves but sends fail | Validate destination permissions |

## 22. Pre-Release Routing Policy Checklist

- [ ] Every service has a clear primary owner or fallback owner.
- [ ] Owners are sourced from an authoritative catalog.
- [ ] Workspace is resolved before selecting channels.
- [ ] Destinations use channel IDs, not channel names.
- [ ] Every notification has one primary destination.
- [ ] Fan-out is enabled only for specific event types/severities.
- [ ] Destination caps and escalation reasons exist.
- [ ] Callers cannot inject arbitrary channels.
- [ ] Routing rules have explicit priorities without conflicts.
- [ ] Routing version is persisted on notification jobs.
- [ ] Clear snapshot vs. re-route policy is defined.
- [ ] Incident updates use the root thread in the right channel.
- [ ] Each destination has its own delivery record and message timestamp.
- [ ] Deduplication separates delivery duplicates and semantic duplicates.
- [ ] Mentions target only the right owner/on-call when needed.
- [ ] Bot has post permissions on all configured destinations.
- [ ] Fallbacks never cross workspaces or unapproved audiences.
- [ ] Retries preserve idempotency keys and destinations.
- [ ] Metrics exist for fan-out, duplicate suppression, fallbacks, and route failures.
- [ ] Tests cover rule precedence, no-owner, escalation, retries, and threading.

## 23. Implementation Principles

Routing starts from service ownership and event context. Identify the workspace, owning team, event type, and severity, then select one primary channel using a verified channel ID. Use threads to keep updates for the same incident in one place.

Fan out only when additional destinations have an independent actionable role and policy allows it. Escalations must have triggers, caps, and auditable reasons; never broadcast identical content merely for wider eyeballs. Combine idempotency, semantic deduplication, aggregation, and rate limiting to prevent repeated sends.

Persist the routing version and actual decision to explain why a message went where it did. When an owner is missing or a destination fails, use a configured fallback and log it to fix ownership or access rights. This design delivers alerts to the right team, maintains one primary discussion source, and reduces cross-channel noise.

## 24. Official References

- [Slack Conversations API](https://docs.slack.dev/apis/web-api/using-the-conversations-api/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack message threading](https://docs.slack.dev/messaging/retrieving-messages/)
- [Slack message formatting and mentions](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack user groups](https://docs.slack.dev/reference/methods/usergroups.list/)
- [Java Slack SDK Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
