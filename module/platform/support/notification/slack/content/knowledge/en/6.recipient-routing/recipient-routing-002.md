# Mapping Event Types, Environments, and Severity Levels to Destinations

In the `SUPPORT_NOTIFICATION_SLACK` system, the Java/Spring application needs to pick the right destination for each alert. A failed payment event in production might need to go to the payments team's channel and the on-call group; a debug alert in development should only go to the development team's channel. If all events are sent into the same channel, recipients struggle to separate urgent issues from routine information and easily miss critical alerts.

Routing should be based on three business attributes: **event type**, **originating environment**, and **severity level**. Policies can then select the appropriate channel, recipient group, mention strategy, and thread. This article explains how to model rules, implement a destination resolver, and test so notifications reach the right team without creating noise.

## 1. Defining Data Used for Routing

Before selecting a channel, normalize event data. A basic structure can include:

| Attribute | Example | Role in routing |
| --- | --- | --- |
| `eventType` | `payment.failed`, `deployment.completed`, `database.connection_lost` | Identifies the responsible business domain or service team |
| `environment` | `dev`, `staging`, `prod` | Separates alerts by environment and impact scope |
| `severity` | `INFO`, `WARN`, `ERROR`, `CRITICAL` | Determines urgency, who must be mentioned, and presentation |
| `service` | `payment-api` | Adds context for choosing the owning team or dashboard |
| `eventId` | `evt-01J...` | Unique identifier for tracing, deduplication, and logging |
| `incidentKey` | `payment-api:prod:db-timeout` | Groups related events into the same incident/thread |
| `occurredAt` | Timestamp in UTC | Orders events and calculates resolution times |

These values should come from trusted backend event sources. Do not infer the production environment from a channel name or user-submitted text. Normalize `eventType`, `environment`, and `severity` into enums or controlled value sets to avoid bugs from casing/spelling variants like `Production`, `prod`, and `PROD`.

Severity levels must carry consistent meaning across the entire system. For example:

| Level | Meaning | Typical handling |
| --- | --- | --- |
| `INFO` | Informational event, no immediate action required | Send to a summary channel or record in batches |
| `WARN` | Signs of anomaly, but the service continues operating | Send to the owning team's channel, limit mentions |
| `ERROR` | A feature or processing flow is failing | Send to the service's operational channel and monitor response |
| `CRITICAL` | Incident with severe impact or requiring immediate response | Send to the incident channel and mention the on-call group per policy |

Severity should not be used as the sole criterion. For instance, an error in development usually does not merit the same priority as a similar error in production. Routing rules must evaluate environment and event type simultaneously.

## 2. Designing the Event Type, Environment, and Severity Matrix

A matrix helps operations teams align on destinations before writing code. Illustrative example:

| Event type | Environment | Severity | Destination | Notification behavior |
| --- | --- | --- | --- | --- |
| `payment.failed` | `prod` | `ERROR` and above | `#payments-alerts` | Standard message with links to masked transaction/log details |
| `payment.failed` | `prod` | `CRITICAL` | `#payments-alerts` | Mention payments on-call group, create incident thread |
| `deployment.failed` | `prod` | `ERROR` and above | `#release-operations` | Include version, pipeline, and rollback link |
| `database.connection_lost` | `prod` | `CRITICAL` | `#incident-command` | Mention infrastructure and affected service teams |
| `deployment.completed` | `staging` | `INFO` | `#staging-releases` | Concise informational message, no mention |
| `*` (remaining events) | `dev` | `WARN` and above | `#dev-alerts` | Aggregate or rate limit |

Channel names in the table are illustrative. In production configuration, store channel IDs rather than relying on display names because channels can be renamed. The bot must be added to the target channel; private channels require a member with sufficient permissions to invite the bot.

Key principles when building the matrix:

- Separate production, staging, and development channels so recipients do not confuse test alerts with real incidents.
- Route according to the service-owning team, not merely the event producer.
- Only mention the on-call group for severities and event types defined as requiring immediate response.
- Provide a default rule for undeclared events, but never silently route production alerts to a development channel.
- If an event needs to go to multiple destinations, declare fan-out explicitly within the same routing policy and specify each target clearly. Avoid creating competing rules that cause the resolver to pick only one rule or send unintended duplicates.

## 3. Precedence Rules and Fallbacks

In practice, multiple rules may match the same event. For example, `payment.failed` in production at `CRITICAL` severity could match both a payment-specific rule and a general rule for all critical incidents. Without a precedence order, the same event could be sent multiple times or to an unintended channel.

An easy-to-operate policy is:

1. Rules specific to an event type and environment take higher precedence than generic rules.
2. Higher-severity rules can select a different mention strategy. If the business requires fan-out to multiple channels, represent the destination list in a single routing result or a dedicated fan-out configuration.
3. Every rule has an explicit `priority`; do not allow two rules with the same priority and overlapping match conditions.
4. If no rule matches, transition the event to an `UNROUTED` state or dead-letter queue, emit structured logs, and raise an operational signal. For critical events, configure an approved dedicated fallback channel.

Fallbacks should not be treated as an excuse to dump every unmapped event into the incident channel. That creates noise and dilutes urgent alerts. If no appropriate fallback exists, hold the event in an error queue so operators can handle it and fix the configuration.

Routing decisions should be persisted: `eventId`, `ruleId`, `channelId`, severity, environment, selection timestamp, and match reason. This data helps explain why an alert was delivered to a specific channel.

## 4. Expressing Rules in Spring Configuration

Do not scatter channel names and routing conditions across business classes. Centralize rules in configuration so they can be reviewed, validated, and changed safely. Example `application.yml`:

```yaml
slack:
  routing:
    rules:
      - id: payment-prod-critical
        event-type: payment.failed
        environment: prod
        min-severity: CRITICAL
        priority: 120
        channel-id: C_PAYMENTS_ALERTS
        mention-user-group-id: S_ONCALL_PAYMENTS
        thread-by-incident: true

      - id: payment-prod-error
        event-type: payment.failed
        environment: prod
        min-severity: ERROR
        priority: 100
        channel-id: C_PAYMENTS_ALERTS
        thread-by-incident: true

      - id: all-prod-critical
        event-type: "*"
        environment: prod
        min-severity: CRITICAL
        priority: 90
        channel-id: C_INCIDENT_COMMAND
        mention-user-group-id: S_ONCALL_PLATFORM
        thread-by-incident: true

      - id: dev-warnings
        event-type: "*"
        environment: dev
        min-severity: WARN
        priority: 50
        channel-id: C_DEV_ALERTS
        thread-by-incident: false
```

IDs starting with `C_` and `S_` in the example are placeholders, not real Slack IDs. Replace them with channel IDs and user group IDs taken from the corresponding workspace. Do not put bot tokens or Incoming Webhook URLs into committed configuration files; credentials must reside in a secret manager or protected environment variables.

If rules change frequently, they can be stored in a database or configuration service. Regardless of storage choice, schema validation, duplicate-rule detection, versioning, author tracking, and rollback capability are still needed. Never allow direct edits to a production rule without review.

## 5. Implementing the Destination Resolver in Java

A resolver receives a normalized event and returns the matching rule. The snippet below illustrates filtering by event type, environment, and severity threshold, then selecting the rule with the highest priority.

```java
enum Severity {
    INFO(0), WARN(1), ERROR(2), CRITICAL(3);

    private final int rank;

    Severity(int rank) {
        this.rank = rank;
    }

    public boolean atLeast(Severity minimum) {
        return this.rank >= minimum.rank;
    }
}

record NotificationEvent(
    String eventId,
    String eventType,
    String environment,
    Severity severity,
    String service,
    String incidentKey
) {}

record SlackRouteRule(
    String id,
    String eventType,
    String environment,
    Severity minSeverity,
    int priority,
    String channelId,
    String mentionUserGroupId,
    boolean threadByIncident
) {
    boolean matches(NotificationEvent event) {
        boolean eventMatches = "*".equals(eventType)
            || eventType.equals(event.eventType());
        boolean environmentMatches = "*".equals(environment)
            || environment.equals(event.environment());

        return eventMatches
            && environmentMatches
            && event.severity().atLeast(minSeverity);
    }
}

final class SlackRouteResolver {
    private final List<SlackRouteRule> rules;

    SlackRouteResolver(List<SlackRouteRule> rules) {
        this.rules = List.copyOf(rules);
    }

    Optional<SlackRouteRule> resolve(NotificationEvent event) {
        return rules.stream()
            .filter(rule -> rule.matches(event))
            .max(Comparator.comparingInt(SlackRouteRule::priority));
    }
}
```

This is an illustrative core; in a Spring application, bind configuration with `@ConfigurationProperties` and inject the rule list into the resolver. Validate configuration at startup: non-empty channel IDs, valid severities, unambiguous priorities, and ensuring wildcard rules do not accidentally shadow specific rules. If two rules with equal priority match simultaneously, fail configuration validation instead of relying on YAML element order.

When the resolver finds no matching rule, the service should not arbitrarily pick a channel:

```java
SlackRouteRule rule = resolver.resolve(event)
    .orElseThrow(() -> new UnroutedNotificationException(event.eventId()));

notificationOutbox.enqueue(event, rule);
```

In this example, `notificationOutbox` persists the event and selected rule before a worker delivers it to Slack. This can be replaced with whatever queue mechanism the system uses, but the routing decision must be preserved so retries do not accidentally pick a different destination after configuration changes.

## 6. Selecting Channels, Mentions, and Threads

Once a rule is selected, the delivery layer decides how to present the message. Use `chat.postMessage` when dynamically selecting channels, capturing `channel` and `ts`, or managing threads. Incoming Webhooks fit fixed channels; if each rule needs a different destination, a corresponding webhook must be managed for each configured channel.

### Mentioning the Right Group

Do not build mentions from arbitrary group name strings. Store verified Slack user group IDs and format ID-based mention syntax, such as `<!subteam^S12345678>`. Add mentions only when permitted by the rule and when severity meets the defined threshold. For individuals, the syntax is `<@U12345678>`; do not use email or display name as a mention identifier.

Restricting mentions prevents waking up the on-call team for informational alerts. A possible policy:

- `INFO`: no mention.
- `WARN`: send to the owning team's channel, no mention by default.
- `ERROR`: mention only if the service has an SLA requiring response or the alert persists.
- `CRITICAL`: mention the configured on-call group and provide a runbook link.

### Grouping Events into Threads

When multiple events belong to the same incident, post a root message in the selected channel and persist `channelId`, `messageTs`, and `incidentKey`. Subsequent updates use `thread_ts` set to the root message's timestamp to keep discussion within one thread.

The thread key should represent a specific incident, not just a service name. Using `payment-api` as the sole key could collapse all payment incidents over a long period into the same thread. Keys can be built from service, environment, and an incident ID issued by the monitoring system or incident manager.

Example posting a thread update using the Slack SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(existingThread.channelId())
    .threadTs(existingThread.rootMessageTs())
    .text("Update: error rate has decreased; the team continues monitoring.")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

If no thread exists yet for the incident, send the root message first, then save the returned timestamp. When multiple workers process concurrently, enforce locking or a unique constraint on `incidentKey` to avoid creating duplicate root messages for the same incident.

## 7. Controlling Noise and Keeping Alerts Actionable

Routing to the right channel is not enough if an error repeats thousands of times. Combine these mechanisms:

- **Deduplication:** compute a fingerprint from event type, service, environment, and affected entity key. Within a defined window, update the same incident instead of posting a new alert on every retry.
- **Grouping:** group multiple errors for the same incident into one thread or a periodic digest.
- **Rate limiting:** cap message volume per channel or event type. When exceeded, send a summary containing counts and the time window.
- **Escalation:** if a critical incident goes unacknowledged within a deadline, escalate to the on-call group or backup channel per defined policy.
- **Recovery notification:** when an incident recovers, update the existing thread or post a recovery message linking to the initial alert.

Do not silently drop alerts when throttled. Record the count of grouped events, first/last timestamps, and suppressed counts so operators still see the scale of the issue. For the Slack API, handle HTTP 429 using `Retry-After`; apply bounded retries, backoff, and jitter to avoid adding load.

Content sent to Slack should be actionable: service name, environment, severity, brief description, timestamp, event/incident ID, and links to dashboards or runbooks. Do not include access tokens, webhook URLs, personal data, or sensitive transaction payloads in messages. Prefer links to authenticated internal systems.

## 8. Recording and Observing Routing Decisions

To investigate when an alert arrives in the wrong place or fails to arrive, store these minimum fields:

| Field | Purpose |
| --- | --- |
| `eventId` and `incidentKey` | Traces the event and groups updates |
| `ruleId` and configuration version | Identifies which rule decided the destination |
| `environment`, `eventType`, `severity` | Explains match conditions |
| `channelId` and `messageTs` | Identifies the created Slack message |
| `attemptCount`, `lastError`, `nextAttemptAt` | Tracks retries and delivery errors |
| `routingStatus`, `deliveryStatus` | Distinguishes unrouted, in-flight, Slack-accepted, or failed states |

Do not conflate `routingStatus` with `deliveryStatus`. An event may have a resolved channel without yet being delivered successfully; conversely, a request accepted by Slack does not prove a recipient read or acted on it. Log by event ID and rule ID, stripping tokens, webhook URLs, and sensitive content.

Useful metrics include unrouted event counts, message volume by channel/severity/environment, grouping ratio, HTTP 429 counts, latency from occurrence to Slack acceptance, and time from alert to on-call acknowledgment. If a channel receives too many `INFO` messages while `CRITICAL` alerts get slow responses, review the matrix and mention thresholds.

## 9. Testing Routing Policies

Test the resolver independently of Slack first, then run integration tests for delivery. A test suite should cover specific rules, wildcard rules, severity thresholds, and missing-destination cases.

| Test case | Expected result |
| --- | --- |
| `payment.failed`, `prod`, `CRITICAL` | Selects the payment critical rule with highest priority |
| `payment.failed`, `prod`, `ERROR` | Selects the appropriate production payment rule |
| `deployment.completed`, `staging`, `INFO` | Selects the staging channel, does not send to production channels |
| `WARN` event in `dev` | Selects the general development rule |
| Production event with no rule and no fallback | Marks `UNROUTED` or sends to dead-letter queue; does not send randomly |
| Two rules with equal priority match | Rejects configuration or reports a clear error |
| Two workers process the same `incidentKey` | Creates only one root message; the other worker updates that thread |
| Same event replayed | Does not create duplicate messages outside deduplication policy |
| Repeated low-severity events exceed threshold | Sends a summary and records suppressed/grouped count |
| Invalid channel ID or bot not in channel | Records routing/delivery error, does not mark Slack as accepted |

In integration tests, use a test workspace and test channels. Inspect actual payloads, channel IDs, mentions, Block Kit blocks, and `thread_ts`. Simulate HTTP 429, timeouts, and permission errors to verify queues, retries, and state transitions are not corrupted. Never use production channels to test new rules.

## 10. Operational Principles

- Normalize event type, environment, and severity before routing.
- Maintain a rule matrix with owners, priorities, versions, and approved fallbacks.
- Use verified channel IDs and user group IDs; invite the bot to target channels.
- Separate channels by environment and owning team; mention only when required by severity and policy.
- Store `channelId` and `messageTs` to update incident threads while preventing duplicate root messages.
- Group, deduplicate, and throttle repeated events; respect Slack rate limits.
- Persist the selected rule and delivery status for explainability, monitoring, and recovery.

With clear routing policies, a Java/Spring application can turn every event into a notification reaching the right owner, the right channel or thread, and the right level of attention. This helps operations teams respond quickly to critical incidents while keeping Slack channels quiet enough for sustained monitoring.
