# Completing Testing, Metrics, and Operational Runbooks for the Slack Channel

## Practice Objectives

This hands-on exercise ties together the components of a Slack notification service into a deployable, operable workflow. You will build an end-to-end path from a support event to a Slack message, then prove the system behaves correctly through automated tests, metrics, and operational runbooks.

End-to-end scenario: the Support system receives events when a ticket is created, changes priority, or is claimed by a responder. The Java/Spring application must route the event to the right Slack workspace and channel, build a readable Block Kit message, send via the Slack Web API, store response evidence, and handle rate limits or delivery errors. During an outage, operators must know which messages Slack accepted, where backlogs are growing, and how to recover without causing duplicates or alert storms.

After this exercise, you will be able to:

- Design an idempotent notification pipeline from event ingestion to Slack.
- Separate business logic, routing, message formatting, the Slack gateway, and delivery persistence.
- Verify requests and responses with WireMock or `MockWebServer` without sending real messages.
- Simulate HTTP 429, `Retry-After`, 5xx, timeouts, and `UNKNOWN` outcomes.
- Measure accepted throughput, attempt rate, queue age, errors, and retry amplification.
- Build operational dashboards and alerts with bounded cardinality.
- Write runbooks for authentication errors, channel issues, rate limits, queue backlogs, and Redis limiter failures.
- Deploy incrementally and perform controlled rollbacks.

## Business Context and Requirements

A Support team operates multiple Slack workspaces. Ticket events fall into these categories:

| Event | Priority | Slack behavior |
|---|---|---|
| New Critical ticket | P0 | Send immediately to the configured on-call channel |
| New High ticket | P1 | Send to the owning team's channel |
| Ticket claimed | P2 | Update the existing message if suitable evidence exists, or post a reply per policy |
| Rapid ticket status changes | P2 | Coalesce unsent status updates into the latest snapshot |
| Periodic activity summary | P3 | Aggregate into a scheduled digest |

Mandatory requirements:

1. Never send the same event twice merely because a broker redelivers or a worker restarts.
2. Never use channel names as identifiers; routing must rely on configured workspace IDs and channel IDs.
3. Only use active installations holding the right scopes and bot membership.
4. The Web API adapter must return structured results, including Slack `ok`/error, `channel`, and message timestamp when available.
5. HTTP 429 must honor `Retry-After` and update a shared cooldown.
6. Only a single layer owns retries for a logical delivery.
7. Timeouts after the request may have reached Slack must be treated as uncertain outcomes rather than retried blindly.
8. Messages and credentials must never be logged verbatim.
9. Automated tests must never call production Slack.
10. Operators must be able to pause the dispatcher, inspect the backlog, and drain in a controlled manner.

Rate numbers, timeouts, retry budgets, and SLOs in this lesson are illustrative internal configuration values. In deployment, verify current Slack quotas by app, workspace, method, and transport; always prioritize actual `Retry-After` responses.

## Target Architecture

~~~mermaid
flowchart TD
    A[Ticket service] --> B[Domain event]
    B --> C[Inbox / event consumer]
    C --> D[Idempotency and delivery creation]
    D --> E[Routing resolver]
    E --> F[Installation and destination]
    D --> G[Delivery queue]
    G --> H[Priority scheduler]
    H --> I[Workspace / method limiter]
    I --> J[Channel pacing limiter]
    J --> K[Slack gateway]
    K --> L[Slack Web API]
    L --> M[Response mapper]
    M --> N[Delivery evidence and attempt]
    N --> O[Metrics, logs, traces]
    H --> P[Retry / DLQ / recovery]
    P --> G
~~~

Component responsibilities:

| Component | Responsibility |
|---|---|
| Event consumer | Authenticates event origin, parses schema, and records event ID |
| Delivery creator | Creates logical deliveries with idempotency keys |
| Routing resolver | Selects installation and destination by workspace, event, and priority |
| Message factory | Produces fallback text and Block Kit payloads |
| Delivery scheduler | Claims deliveries, picks retry timestamps, and enforces retry budgets |
| Distributed limiter | Grants permits shared across replicas |
| Slack gateway | Invokes the right Web API method and normalizes responses |
| Evidence repository | Persists attempts, channel, `ts`, file IDs, and status |
| Observability | Emits metrics, structured logs, traces, and dashboards |
| Operations controls | Pause, recovery mode, DLQ replay, and runbooks |

Never let controllers or business services call Slack HTTP endpoints directly. All sends must pass through the gateway and scheduler so policies apply uniformly.

## Event Contract and Routing

### Input Event

Example JSON event emitted by the ticket system:

~~~json
{
  "event_id": "evt-2026-004821-created",
  "event_type": "ticket.created",
  "occurred_at": "2026-12-13T09:15:00Z",
  "tenant_id": "support-vn",
  "workspace_id": "T_SUPPORT",
  "ticket": {
    "id": "SUP-4821",
    "title": "Unable to sign in to support portal",
    "priority": "CRITICAL",
    "status": "OPEN",
    "service": "customer-portal",
    "owner_team": "support-platform",
    "url": "https://support.example.com/tickets/SUP-4821"
  }
}
~~~

This is an illustrative payload. In a real system, event producers need schema versioning, signatures or service-to-service authentication, correlation IDs, and dedicated retry rules. Never accept an arbitrary workspace ID or destination from a public client and send to Slack without verifying the tenant.

### Routing Configuration

Destination configuration by tenant, workspace, team, and priority:

~~~yaml
slack:
  routing:
    support-vn:
      workspace-id: T_SUPPORT
      channels:
        critical: C_ONCALL_CRITICAL
        support-platform: C_SUPPORT_PLATFORM
        default: C_SUPPORT_GENERAL
~~~

Never store bot tokens or webhook URLs in source-controlled configuration files. The installation store retains app/workspace/enterprise context and secret references. The resolver retrieves credentials from the secret manager after verifying the installation is `ACTIVE` and holds the appropriate scopes.

### Resolver Rules

The resolver should verify:

1. Whether the event's tenant is permitted to use this integration.
2. Whether the workspace ID matches a configured installation.
3. Which destination the priority or owner team maps to.
4. Whether the channel ID belongs to the target workspace.
5. Whether the bot has membership and permission to send messages.
6. Whether the installation is `ACTIVE` and the credential reference is accessible.

If no valid route is found, record a configuration error or move to the DLQ per policy. Never automatically fall back to a different workspace.

## Delivery and Idempotency Design

### Logical Delivery vs. HTTP Attempt

One event can produce one or more logical deliveries if fanned out to multiple channels. Each logical delivery can involve multiple HTTP attempts due to retries.

Example:

~~~text
event_id = evt-2026-004821-created
destination_key = support-vn:critical
notification_type = ticket-created
idempotency_key = event_id + destination_key + notification_type
~~~

A unique constraint on the idempotency key prevents broker redeliveries from creating additional logical deliveries. A separate attempt record tracks each HTTP call.

Do not use message text as an idempotency key because text can change, be localized, or collide across different tickets.

### State Machine

| State | Meaning | Next action |
|---|---|---|
| `PENDING` | Created, not yet sent | Scheduler claims |
| `IN_FLIGHT` | Worker actively processing under lease | Await outcome |
| `RETRY_WAIT` | Waiting for retry time | Run only when due |
| `ACCEPTED` | Slack confirmed success | Do not resend |
| `UNKNOWN` | Unsure whether Slack created the message | Reconciliation |
| `FAILED_PERMANENT` | Error requiring config or payload fix | DLQ/investigation |
| `EXPIRED` | Notification passed useful deadline | Do not auto-send |
| `SUPERSEDED` | Replaced by a newer snapshot | Retain audit link |

Do not revert every lease-expired `IN_FLIGHT` delivery to `PENDING`. If a worker died after Slack received the request, the delivery may have already created a message. Transition to `UNKNOWN` for reconciliation.

### Minimum Schema

~~~sql
CREATE TABLE slack_delivery (
    id                 UUID PRIMARY KEY,
    event_id           VARCHAR(128) NOT NULL,
    tenant_id          VARCHAR(128) NOT NULL,
    workspace_id       VARCHAR(64) NOT NULL,
    destination_key    VARCHAR(128) NOT NULL,
    channel_id         VARCHAR(64) NOT NULL,
    notification_type  VARCHAR(64) NOT NULL,
    priority           VARCHAR(16) NOT NULL,
    status             VARCHAR(32) NOT NULL,
    idempotency_key    VARCHAR(256) NOT NULL UNIQUE,
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP,
    next_attempt_at    TIMESTAMP,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_until        TIMESTAMP,
    last_error_code    VARCHAR(128)
);

CREATE TABLE slack_delivery_attempt (
    id                  UUID PRIMARY KEY,
    delivery_id         UUID NOT NULL,
    attempt_number      INTEGER NOT NULL,
    started_at          TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP,
    http_status         INTEGER,
    slack_ok            BOOLEAN,
    slack_error         VARCHAR(128),
    retry_after_seconds INTEGER,
    latency_ms          BIGINT,
    result_status       VARCHAR(32) NOT NULL,
    UNIQUE (delivery_id, attempt_number)
);

CREATE TABLE slack_message_evidence (
    id             UUID PRIMARY KEY,
    delivery_id    UUID NOT NULL,
    workspace_id   VARCHAR(64) NOT NULL,
    channel_id     VARCHAR(64),
    message_ts     VARCHAR(32),
    thread_ts      VARCHAR(32),
    file_id        VARCHAR(64),
    resource_type  VARCHAR(32) NOT NULL,
    created_at     TIMESTAMP NOT NULL
);
~~~

This schema is illustrative; add foreign keys, indexes, partitioning, and timestamp types matching your project's database. Slack message `ts` must be stored as a string to preserve the decimal portion. Never store bot tokens, webhook URLs, `response_url`, or upload URLs in these tables.

## Building Block Kit Messages

Messages need fallback text and blocks. Content should be concise, scannable, and include a link to the ticket in the source system.

Payload example:

~~~json
{
  "channel": "C_ONCALL_CRITICAL",
  "text": "[CRITICAL] SUP-4821 - Unable to sign in to support portal",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Critical support ticket"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Ticket*\nSUP-4821"
        },
        {
          "type": "mrkdwn",
          "text": "*Service*\ncustomer-portal"
        },
        {
          "type": "mrkdwn",
          "text": "*Priority*\nCRITICAL"
        },
        {
          "type": "mrkdwn",
          "text": "*Status*\nOPEN"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Unable to sign in to support portal"
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "action_id": "ticket_open",
          "text": {
            "type": "plain_text",
            "text": "Open ticket"
          },
          "url": "https://support.example.com/tickets/SUP-4821",
          "value": "SUP-4821"
        }
      ]
    }
  ]
}
~~~

This example illustrates Block Kit structure only; verify current Slack block/element schemas and limits. Escape user-supplied text rather than interpolating raw input into `mrkdwn` where it could inject unintended markup or mentions. Fallback text must carry sufficient meaning when clients do not render blocks.

If using action buttons instead of link buttons, configure appropriate `action_id` and `value`, set the Interactivity Request URL, verify signatures, and check actor permissions in the backend. Never treat button `value` as authoritative data.

### Formatter in Java

~~~java
public record TicketNotification(
    String ticketId,
    String title,
    String priority,
    String status,
    String service,
    URI ticketUri
) {}

public interface SlackMessageFactory {
    SlackMessage create(TicketNotification ticket, String channelId);
}
~~~

Separate the formatter from the gateway so Block Kit output can be unit tested without spinning up an HTTP server. Formatter tests verify fallback text, channel, block types, `action_id`, and escaping behavior.

## Slack Gateway and Response Handling

The gateway performs exactly one HTTP attempt per invocation. Retries are owned by the delivery scheduler.

Successful `chat.postMessage` responses must persist `channel` and `ts`. HTTP 200 does not guarantee success; Slack can return `ok=false` in JSON.

~~~java
public record SlackSendResult(
    boolean ok,
    String channelId,
    String messageTs,
    String errorCode,
    Integer retryAfterSeconds
) {}

public interface SlackGateway {
    SlackSendResult postMessage(SlackMessage message);
}
~~~

Classification rules:

| Response | Delivery action |
|---|---|
| HTTP 200, `ok=true`, with `channel` and `ts` | Persist evidence, `ACCEPTED` |
| HTTP 200, `ok=false`, `not_in_channel` | Membership/config error; do not retry continuously |
| HTTP 200, `ok=false`, `invalid_blocks` | Fix payload; do not retry stale payload |
| HTTP 429 | Save `Retry-After` and defer under shared cooldown |
| HTTP 5xx | Bounded retry; evaluate side effects |
| Timeout/connection reset | `UNKNOWN` if Slack may have received the request |
| `token_revoked`/`invalid_auth` | Halt installation and require reauthorization |

Do not log raw responses if they might contain sensitive data. Log error code, status, method, workspace context, and delivery ID.

## Retries and Distributed Rate Limiter

### Single Retry Owner

In this exercise, the delivery scheduler is the retry owner. HTTP clients and Slack SDK adapters must not introduce duplicate retry loops. Each scheduler attempt corresponds to one countable HTTP attempt.

### Dual Bucket Limiter

Throttle both:

- Workspace/method bucket per Slack Web API quotas.
- Channel posting bucket to pace message cadence into individual channels.

All replicas and services sharing an installation must share limiter state. Per-pod in-memory token buckets are insufficient.

### Handling 429

When receiving HTTP 429:

1. Parse `Retry-After` from the HTTP header.
2. Compute the cooldown deadline.
3. Update the shared bucket using `max` so a newer deadline is never overwritten by an earlier one.
4. Defer the delivery using `next_attempt_at`.
5. Never block worker threads with sleep.
6. Never retry before `Retry-After`.
7. Add positive jitter past the deadline if needed to spread bursts.

Do not apply workspace-wide cooldowns for HTTP 200/`ok=false` errors caused by payload or membership issues.

### Timeouts and UNKNOWN

If a timeout occurs after the request may have reached Slack, you do not know whether the message was created. Mark `UNKNOWN` and reconcile according to evidence/correlation policy. Never claim exactly-once delivery based solely on database unique constraints.

## Comprehensive Testing Plan

### Unit Tests

| Component | Required tests |
|---|---|
| Event parser | Valid schema, missing required fields, unsupported schema version |
| Idempotency | Same event/destination creates only one delivery |
| Routing resolver | Workspace, priority, team mappings, and fallback policy |
| Message factory | Fallback text, Block Kit structure, input escaping |
| Retry policy | Retryable/permanent/unknown classification and retry budget |
| State machine | Valid transitions, never replay `ACCEPTED` |
| Metrics mapper | Increments the exact counters and histograms |

### HTTP Contract Tests with WireMock or MockWebServer

Mock servers must verify:

- `POST` goes to the right method/path.
- `Authorization` header is attached from test credentials.
- JSON body contains expected `channel`, `text`, and `blocks`.
- HTTP 200 with `ok=true` maps `channel` and `ts`.
- HTTP 200 with `ok=false` is never marked successful.
- HTTP 429 reads `Retry-After` accurately.
- HTTP 5xx, malformed JSON, and empty bodies are properly classified.
- Timeouts are not retried automatically at the HTTP layer.
- Incoming Webhooks follow their own contract if supported.
- No automated test sends requests out to the Internet.

Compact WireMock example:

~~~java
slackServer.stubFor(post(urlEqualTo("/api/chat.postMessage"))
    .withHeader("Authorization", equalTo("Bearer test-bot-credential"))
    .withRequestBody(matchingJsonPath("$.channel", equalTo("C_TEST")))
    .willReturn(okJson("""
        {
          "ok": true,
          "channel": "C_TEST",
          "ts": "1734000000.000100"
        }
        """)));
~~~

The credential above is a dummy value. Tests must verify exact request counts and confirm no internal HTTP retries occurred.

### Integration Tests

Use the Spring Boot test context and a test database to verify:

1. Event consumer receives an event.
2. Delivery is persisted with an idempotency key.
3. Routing resolver picks the right channel.
4. Formatter creates the payload.
5. Gateway calls the mock HTTP server.
6. Evidence `channel`/`ts` is persisted.
7. Delivery transitions to `ACCEPTED`.
8. Broker redelivery does not create an extra logical delivery.

Use a shared Redis test instance/container across two limiter clients to prove cooldowns and permits are shared. An in-memory fake does not prove Redis script atomicity.

### Failure Tests

| Scenario | Expected outcome |
|---|---|
| Broker redelivers event | No duplicate delivery created |
| Two workers claim same delivery | Only one worker holds the lease |
| Slack returns 429 | Shared cooldown updated |
| Pod B hasn't hit 429 while Pod A has | Pod B is still blocked by the shared cooldown |
| Redis restarts or unavailable | Failure mode follows policy |
| Timeout after mock server receives request | Delivery marked `UNKNOWN` |
| Database error after Slack accepted | Evidence persistence failure; no blind resend |
| Token revoked | Installation moves to reauthorization-required state |
| Bot not in channel | Permanent/configuration error |
| Backlog after downtime | Slow-start recovery without bursting |
| Message superseded | Stale snapshot is not sent |
| Delivery expired | `EXPIRED` with saved reason |

## Metrics and Dashboards

### Minimum Metrics

| Metric | Type | Meaning |
|---|---|---|
| `slack_delivery_created_total` | Counter | Logical deliveries created |
| `slack_delivery_accepted_total` | Counter | Deliveries confirmed by Slack |
| `slack_http_attempt_total` | Counter | Total HTTP attempts, including retries |
| `slack_delivery_failed_total` | Counter | Failed deliveries by category |
| `slack_rate_limited_total` | Counter | Count of HTTP 429 responses |
| `slack_delivery_unknown_total` | Gauge/Counter | Deliveries with uncertain outcomes |
| `slack_queue_depth` | Gauge | Deliveries currently waiting |
| `slack_queue_oldest_age_seconds` | Gauge | Age of the oldest queued delivery |
| `slack_delivery_latency_seconds` | Histogram | Time from event to Slack acceptance |
| `slack_http_latency_seconds` | Histogram | Duration of a single HTTP attempt |
| `slack_retry_total` | Counter | Retry count |
| `slack_limiter_wait_seconds` | Histogram | Wait time for permits |
| `slack_evidence_persist_failure_total` | Counter | Slack accepted but DB failed to save evidence |

### Cardinality

Never put unbounded values like delivery ID, event ID, message `ts`, or channel ID into metric labels. Use bounded labels such as:

- `transport`: `WEB_API` or `INCOMING_WEBHOOK`.
- `method`: `chat.postMessage`, `files.completeUploadExternal`.
- `priority`: `P0`, `P1`, `P2`, `P3`.
- `result`: `accepted`, `rate_limited`, `permanent_error`, `unknown`.
- `environment`: `dev`, `staging`, `production`.

Detailed workspace/channel identifiers belong in access-controlled structured logs or traces rather than default metric labels.

### Dashboard Panels

Dashboards should include:

1. Accepted messages per minute.
2. HTTP attempts per minute and attempts-per-delivery ratio.
3. HTTP 429 counts and `Retry-After` distribution.
4. Queue depth and oldest age.
5. Delivery latency p50/p95/p99.
6. `UNKNOWN` counts and evidence persistence failures.
7. Retry counts by cause.
8. Limiter wait times and permit denials.
9. DLQ depth and expired/superseded deliveries.
10. Breakdown by transport, method, and priority.

Low accepted throughput paired with rising attempt throughput indicates retry amplification or Slack-side failures. Growing queue depth alongside growing oldest age shows the system is not draining incoming load.

## SLO and Alert Policy

Set SLOs around operational needs rather than Slack quotas. Initial examples for team tuning:

| SLI | Illustrative target | Alert |
|---|---|---|
| Critical delivery latency | 95% accepted by Slack within 30 seconds | p95 stays above threshold |
| Normal delivery latency | 95% within 5 minutes | Queue oldest age rising |
| Delivery acceptance ratio | 99% within operational window, excluding classified permanent errors | Sudden drop in ratio |
| 429 ratio | Kept low and non-sustained | Persistent 429 spikes or unshrinking cooldowns |
| `UNKNOWN` backlog | Cleared within reconciliation window | `UNKNOWN` age exceeds threshold |
| DLQ | Owned and actively triaged | DLQ depth grows without investigation ticket |

These thresholds are examples only. Tune them for business hours, priority, volume, and actual Slack quotas. Alerts should include severity, owner, runbook link, and sanitized workspace/method metadata.

Avoid paging on single isolated HTTP 429 responses. Short bursts are handled normally by the limiter; alerts should fire on sustained rates, duration, and queue/SLO impact.

## Structured Logs and Traces

A useful log event:

~~~json
{
  "event": "slack.delivery.accepted",
  "delivery_id": "dly-test-4821",
  "event_id": "evt-test-4821",
  "workspace_id": "T_SUPPORT",
  "destination_key": "support-vn:critical",
  "channel_id": "C_ONCALL_CRITICAL",
  "method": "chat.postMessage",
  "attempt": 1,
  "http_status": 200,
  "slack_ok": true,
  "message_ts": "1734000000.000100",
  "latency_ms": 184
}
~~~

Never log message bodies, bot tokens, `Authorization` headers, webhook URLs, `response_url`, upload URLs, or signed URLs. Redact query strings in proxy/access logs and error trackers.

Traces can link event consumer, delivery creation, scheduler, limiter, Slack gateway, and evidence persistence via correlation IDs. Never attach credentials or sensitive raw payloads as span attributes.

## Operational Runbooks

### Runbook A: Sustained HTTP 429 Spikes

1. Identify the throttled workspace, method, transport, and bucket.
2. Verify `Retry-After` is being parsed and honored.
3. Compare logical deliveries against HTTP attempts to detect retry amplification.
4. Confirm there is only a single retry owner.
5. Verify all replicas share the same Redis limiter key and cooldown.
6. Reduce concurrency if needed; never add workers to push through a quota bottleneck.
7. Drain the backlog via slow start while monitoring accepted throughput.

### Runbook B: Invalid or Revoked Token

1. Identify affected installations and workspaces.
2. Halt retries for those installations.
3. Verify token references/secret manager entries and installation status.
4. Ask an admin to reauthorize or reinstall the app per procedure.
5. Update secret references after OAuth succeeds.
6. Replay only unexpired deliveries not yet `ACCEPTED`.
7. Never paste tokens into tickets or investigation logs.

### Runbook C: not_in_channel or channel_not_found

1. Check workspace ID and channel ID in routing config.
2. Verify the bot was invited to the channel and holds required permissions.
3. Check whether the channel was archived, changed, or deleted.
4. Fix destination mappings via an audited configuration workflow.
5. Send a controlled staging smoke test or single test delivery.
6. Replay eligible deliveries; never auto-fallback to another channel.

### Runbook D: Growing Queue Backlog

1. Inspect queue depth and oldest age by priority/workspace.
2. Compare arrival rate, accepted throughput, and retry attempts.
3. Check 429s, Redis limiter health, DB health, and broker health.
4. Coalesce status notifications while keeping audit events distinct.
5. Reconcile `UNKNOWN` deliveries before retrying.
6. Enable recovery mode with small batches and slow start.
7. Scale up rate only after 429s, latency, and queue age stabilize.

### Runbook E: Slack Accepted but Database Failed to Persist Evidence

1. Mark the delivery `UNKNOWN` or evidence persistence failure.
2. Do not immediately resend.
3. Locate the message/file using correlation metadata and appropriate API permissions.
4. If the resource is found, store `channel`/`ts` or `file_id` and transition to `ACCEPTED`.
5. If unidentifiable, apply the business-approved at-most-once or at-least-once policy.
6. Log the persistence incident and fix the underlying database issue.

## Deployment and Rollback

### Pre-Deploy Checklist

- Verify OAuth installations, workspace mappings, bot memberships, and scopes.
- Store Signing Secrets and bot tokens in the secret manager.
- Verify endpoints and network egress.
- Run unit, HTTP contract, integration, and Redis limiter tests.
- Validate database migrations and idempotency indexes.
- Verify dashboards, alerts, and runbook links.
- Confirm test profiles cannot call production Slack.

### Phased Rollout

1. Deploy backward-compatible schemas and migrations.
2. Deploy application code with the dispatcher `PAUSED`.
3. Verify health, Redis, database, secrets, and installation resolver.
4. Send a controlled smoke test to a staging channel.
5. Enable one replica or a small group of destinations.
6. Monitor acceptance rate, 429s, latency, queue age, and duplicates.
7. Gradually expand destinations/workers within limiter capacity.
8. Switch the dispatcher to `NORMAL` once SLOs hold.

### Rollback

If 429s surge, duplicates appear, or evidence fails to persist:

- Pause the dispatcher to block new outbound requests.
- Preserve existing delivery and attempt history.
- Do not purge the queue or bulk-reset retry counts.
- Roll back application code if needed while keeping compatible schemas.
- Reconcile `UNKNOWN` records before re-enabling.
- Resume with slow start after addressing the root cause.

Rolling back code does not delete messages Slack already accepted. If messages need deletion or updates, use stored `channel`/`ts` evidence under a dedicated policy.

## Exercise Tasks to Complete

Follow this order in your hands-on project:

1. **Event intake:** define the event DTO with event ID, tenant, workspace, ticket, and schema version.
2. **Idempotency:** create delivery records with unique keys per event, destination, and notification type.
3. **Routing:** implement the resolver selecting installation and channel ID from configuration.
4. **Formatting:** build fallback text and Block Kit messages for Critical tickets.
5. **Gateway:** implement a single-attempt Slack gateway mapping `ok`/error/channel/`ts`.
6. **Persistence:** persist attempts and message evidence in the database.
7. **Rate limiting:** implement workspace/method limiters with channel pacing using shared Redis state.
8. **Retries:** make the scheduler the sole retry owner, honor `Retry-After`, and handle `UNKNOWN`.
9. **Testing:** write unit, WireMock/MockWebServer contract, and multi-client Redis integration tests.
10. **Observability:** emit metrics, structured logs, and trace correlation.
11. **Operations:** create dashboards, alert policies, and runbooks for 429, token, channel, backlog, and `UNKNOWN`.
12. **Recovery drill:** simulate downtime, build a backlog, classify, coalesce, and drain with slow start.
13. **Deployment drill:** deploy to staging, run smoke tests, and practice pause/rollback.

## Acceptance Criteria

The exercise is considered complete only when all of the following are demonstrated:

- [ ] Event redeliveries do not create duplicate logical deliveries.
- [ ] Events route to the exact matching workspace and channel.
- [ ] Messages include valid fallback text and Block Kit blocks.
- [ ] The gateway checks Slack's `ok` flag, not just HTTP status.
- [ ] Successful responses store the exact `channel` and `ts` as strings.
- [ ] Each logical delivery has a single retry owner.
- [ ] HTTP 429 updates the shared cooldown and never retries before `Retry-After`.
- [ ] Two limiter clients sharing Redis never issue excess permits.
- [ ] Ambiguous timeouts transition to `UNKNOWN` and reconciliation runs before retrying.
- [ ] Automated tests never call real Slack and contain no real credentials.
- [ ] Metrics distinguish logical deliveries, HTTP attempts, and accepted outcomes.
- [ ] Dashboards display queue age, 429s, latency, retries, and `UNKNOWN`.
- [ ] Logs and traces never leak tokens, webhook URLs, or capability URLs.
- [ ] Runbooks include inspection steps, actions, recovery criteria, and rollback steps.
- [ ] Recovery drills produce no bursts or out-of-policy duplicates.
- [ ] Staging smoke tests confirm app installation, scopes, and channel membership.

## Evidence to Submit

Assemble these artifacts for reviewer verification:

| Artifact | Content |
|---|---|
| Architecture diagram | Events, queue, resolver, limiter, gateway, and evidence |
| Configuration | Destination mappings, secret references, and rate policies without secrets |
| Database migration | Delivery, attempt, evidence, and idempotency constraints |
| Source code | Event consumer, routing, formatter, gateway, scheduler, and limiter |
| Test report | Unit, HTTP contract, Spring integration, and multi-client Redis tests |
| Dashboard screenshot/export | Acceptance rate, attempts, 429s, queue age, latency, and `UNKNOWN` |
| Runbooks | 429, token revoked, channel errors, backlog, and persistence failures |
| Recovery drill report | Pre/post backlog, replayed/coalesced/expired counts, and drain time |
| Deployment record | Staging smoke test, rollout decision, and rollback procedure |

Never include tokens, Signing Secrets, webhook URLs, or signed URLs in submitted artifacts. Use test workspace/channel IDs and dummy ticket data.

## Post-Exercise Self-Assessment

Answer the following questions using data from your exercise:

1. What is your ratio of HTTP attempts to logical deliveries? How does it change upon receiving 429s?
2. How did you prove two pods observe the same cooldown deadline?
3. When Slack returns HTTP 200 with `ok=false`, which state does the delivery transition to?
4. When a timeout occurs after a request reaches the mock server, why can you not resend automatically right away?
5. Which dashboard panels help distinguish a Slack quota bottleneck from a database or worker bottleneck?
6. If the Redis limiter is unavailable, does your system fail open or fail closed under its policy?
7. When the backlog contains both audit events and superseded status snapshots, how does your recovery policy handle them?
8. Which evidence proves Slack accepted a message? Which evidence proves a user read or handled the ticket?

A strong answer cites test results, metrics, logs, or evidence records rather than merely stating expectations.

## Conclusion

This exercise completes a Slack notification channel by uniting event intake, idempotent delivery, routing, Block Kit, gateway, evidence persistence, rate limiting, retries, and recovery into a verifiable pipeline. Unit/contract/integration tests prove request and failure handling; metrics and dashboards expose accepted throughput, retries, 429s, queue age, and `UNKNOWN`; runbooks guide operators through failures and recovery. Enable production traffic only after passing checks on credentials, destinations, shared limiters, zero duplicates, observability, and rollback readiness.
