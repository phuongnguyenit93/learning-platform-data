# Incident Drill: Slack Outages, Revoked Tokens, Archived Channels, and Backlog Recovery

This hands-on exercise simulates an operations shift in which a Slack notification system suffers multiple consecutive failures: the Slack API temporarily stops responding, the bot token is revoked, the target notification channel is archived, and the queue accumulates a large backlog. Your mission is to keep delivery states accurate, prevent futile retries, restore the right installation and channel, and drain the backlog in priority order.

You will use a Slack simulator or a dedicated sandbox workspace. Never run fault injection, token revocation, or channel archiving in a production workspace. By the end of the exercise, the system must distinguish delivered, unsent, retryable, configuration-blocked, and uncertain notifications; recovery must never create duplicate messages or send expired alerts.

## 1. Practice Objectives

Upon completion, you will be able to:

- Distinguish transport errors such as timeouts or HTTP 503 from business errors in Slack Web API responses.
- Handle `ok: false` and error codes such as `token_revoked`, `is_archived`, and `missing_scope`.
- Ingest `tokens_revoked` and invalidate the exact token record for an installation.
- Stop workers from continuing to send with revoked credentials.
- Distinguish an archived channel from an uninstalled app or revoked token.
- Halt retries for non-self-healing errors while keeping retries for transient failures.
- Preserve jobs in a durable queue while Slack is unavailable.
- Restore tokens, update channel routing, and drain the backlog with rate limits.
- Use idempotency, TTL, priority, and generation fencing to prevent duplicates or misrouted sends.
- Read metrics/logs and write a post-incident report.

## 2. Incident Scenario

You are on call for a Java/Spring application sending deployment and incident alerts to Slack. The system has one sandbox workspace, one bot installation, one alert channel, and one durable queue.

Initially everything runs normally. Then the Slack API experiences a transient outage. While the backlog grows, the workspace's bot token is revoked. Shortly afterward, the old alert channel is archived. By the time operations restores permissions and picks a replacement channel, the queue holds notifications across several different states.

**Drill timeline**

1. **09:00 — Steady baseline:** Queue empty, token active, channel open, and notifications succeed.
2. **09:05 — Transient Slack API failure:** Simulator returns HTTP 503 or timeouts; notifications begin piling up.
3. **09:10 — Bot token revoked:** Application receives `tokens_revoked`; subsequent requests return `ok: false` with auth errors.
4. **09:15 — Channel archived:** Some jobs using the old destination hit `is_archived`.
5. **09:25 — Permissions and routing restored:** Admin reinstalls/reauthorizes the app in the sandbox and selects a replacement channel.
6. **09:30 — Backlog drain:** Workers send remaining valid jobs respecting quotas, priorities, and TTLs.

These timestamps are simulated times. You may adjust them in tests as long as you preserve event ordering and record when each state transition occurs.

## 3. Required Environment and Architecture

You need a Java/Spring application with components equivalent to:

| Component | Responsibility |
|---|---|
| `NotificationIngress` | Receives events/commands, validates, and persists jobs durably |
| `NotificationOutbox` or durable queue | Stores pending jobs, retries, and schedules |
| `SlackDeliveryWorker` | Claims jobs, verifies installation, and sends to Slack |
| `SlackGateway` | Adapter calling the Slack Web API or simulator |
| `InstallationRepository` | Stores workspace, token state, expiry, and generation |
| `ChannelRoutingRepository` | Maps notification types to active channels |
| `DeliveryRepository` | Persists attempts, statuses, errors, and message timestamps |
| `RetryScheduler` | Returns due jobs to workers |
| `RateLimiter` | Limits send rate per workspace/method/channel |
| `Metrics` and structured logging | Tracks queue depth, deliveries, retries, and errors |

The send flow should resemble:

```mermaid
flowchart LR
    A[Business event] --> B[Ingress]
    B --> C[Durable outbox/queue]
    C --> D[Worker claim]
    D --> E{Installation active?}
    E -->|No| F[Suppress / blocked]
    E -->|Yes| G{Generation matches?}
    G -->|No| F
    G -->|Yes| H[Resolve token + channel]
    H --> I[Rate limiter]
    I --> J[SlackGateway]
    J --> K{API result}
    K -->|ok=true| L[ACCEPTED]
    K -->|Transient| M[RETRY_SCHEDULED]
    K -->|Revoked / archived| N[BLOCKED]
    K -->|Unknown outcome| O[UNKNOWN]
```

Ingress must not wait for Slack delivery to finish before acknowledging the event. Persist the job before ACKing per the active protocol. Workers send asynchronously and update delivery state upon receiving outcomes.

### Suggested Tools

- JDK 17 or higher and Spring Boot.
- JUnit 5 and Mockito for unit tests.
- H2 or PostgreSQL test database for queue and installation state.
- WireMock or a fake `SlackGateway` to simulate HTTP responses.
- Micrometer or an equivalent metrics abstraction.
- A sandbox Slack workspace if you want a final check against real Slack.

You do not need real credentials to complete the fault-injection portion. The simulator must allow deterministic per-attempt response scripting.

## 4. Preparing Initial Data

Create a simulated installation:

| Field | Simulated value |
|---|---|
| `app_id` | `A-SANDBOX` |
| `team_id` | `T-SANDBOX` |
| `installation_id` | `inst-sandbox-01` |
| `status` | `ACTIVE` |
| `generation` | `7` |
| `bot_user_id` | `U-BOT-SANDBOX` |
| `token_status` | `ACTIVE` |
| `channel_id` | `C-ALERTS-OLD` |
| `channel_status` | `ACTIVE` |

Token values are fake secrets or held inside mocks. Never write plaintext tokens into fixtures, logs, or source control.

Create three notification types:

| ID | Priority | Content | Exercise TTL |
|---|---|---|---|
| `N-CRIT-001` | Critical | Production checkout is down | 2 hours |
| `N-NORM-001` | Normal | Staging deployment completed | 4 hours |
| `N-BULK-001` | Bulk | Periodic summary report | 30 minutes |

Each job needs `notification_id`, `installation_id`, `installation_generation`, `channel_route_key`, `priority`, `created_at`, `expires_at`, `attempt_count`, `next_attempt_at`, `status`, and `idempotency_key`.

Example job record:

```json
{
  "notification_id": "N-CRIT-001",
  "installation_id": "inst-sandbox-01",
  "installation_generation": 7,
  "channel_route_key": "production-incidents",
  "priority": "CRITICAL",
  "created_at": "2026-12-13T09:00:00Z",
  "expires_at": "2026-12-13T11:00:00Z",
  "attempt_count": 0,
  "status": "PENDING",
  "idempotency_key": "incident:INC-842:opened"
}
```

The timestamps above are fixture data, not wall-clock time. Use `Instant`/UTC for expiry and store channel routing as a business key so destinations can be updated without rewriting old job payloads.

## 5. Building the Slack Simulator

Create an interface so the worker does not depend directly on an HTTP client:

```java
public interface SlackGateway {
    SlackSendResult postMessage(
        String accessToken,
        String channelId,
        String text,
        String idempotencyReference
    );
}

public record SlackSendResult(
    int httpStatus,
    boolean apiOk,
    String error,
    String channelId,
    String messageTs,
    Integer retryAfterSeconds
) {}
```

`idempotencyReference` is an internal correlation reference within the simulator; the Slack Web API does not provide a general idempotency key for `chat.postMessage`. Never assume passing such a field to Slack causes Slack to deduplicate automatically.

Create a fake gateway configurable with a sequence of responses per call:

```java
public final class ScenarioSlackGateway implements SlackGateway {
    private final Queue<SlackSendResult> scriptedResults = new ArrayDeque<>();
    private final List<RecordedSlackRequest> requests = new ArrayList<>();

    public void thenReturn(SlackSendResult result) {
        scriptedResults.add(result);
    }

    @Override
    public SlackSendResult postMessage(
            String token,
            String channel,
            String text,
            String reference) {
        requests.add(new RecordedSlackRequest(channel, text, reference));
        SlackSendResult next = scriptedResults.poll();
        if (next == null) {
            return new SlackSendResult(
                200, true, null, channel, "1700000000.000100", null);
        }
        return next;
    }

    public List<RecordedSlackRequest> requests() {
        return List.copyOf(requests);
    }
}
```

`RecordedSlackRequest` is an internal record containing channel, text, and correlation reference; never store tokens in request history. In concurrent tests, guard queues/lists with thread-safe collections or proper synchronization.

Prepare response fixtures:

```java
SlackSendResult success = new SlackSendResult(
    200, true, null, "C-ALERTS-OLD", "1700000000.000100", null);

SlackSendResult transientFailure = new SlackSendResult(
    503, false, "service_unavailable", null, null, null);

SlackSendResult revoked = new SlackSendResult(
    200, false, "token_revoked", null, null, null);

SlackSendResult archived = new SlackSendResult(
    200, false, "is_archived", null, null, null);

SlackSendResult rateLimited = new SlackSendResult(
    429, false, "ratelimited", null, null, 30);
```

This model simulates both HTTP and Slack API layers. In a real adapter, `retryAfterSeconds` comes from the HTTP `Retry-After` response header, while `apiOk` is read from the JSON Web API body. HTTP 503 has no reliable `ok` JSON field; the simulator sets `false` purely to indicate lack of API success.

## 6. Designing Delivery States Before the Drill

Use explicit states so each failure type triggers a distinct action:

| State | Meaning | Eligible for further worker claims? |
|---|---|---|
| `PENDING` | New job, not yet sent | Yes |
| `IN_FLIGHT` | Worker currently processing attempt | No |
| `ACCEPTED` | Slack returned `ok: true` | No |
| `RETRY_SCHEDULED` | Transient error with `next_attempt_at` | When due |
| `BLOCKED_AUTH` | Token revoked or installation needs reauthorization | No, awaits permission recovery |
| `BLOCKED_DESTINATION` | Channel invalid/archived | No, awaits routing update |
| `SUPPRESSED` | Job expired TTL, duplicate, or dropped by policy | No |
| `UNKNOWN` | Timeout leaves uncertainty whether Slack created the message | Do not resend before reconciling |
| `DEAD_LETTER` | Retry budget exhausted or requires investigation | No, intentional replay only |

A job transitions to `ACCEPTED` only when the Slack Web API returns `ok: true`. HTTP 200 with `ok: false` must never be marked accepted. Incoming Webhooks have a different response contract; this drill uses the Web API to focus on `ok` and error codes.

## 7. Phase A — Successful Delivery Baseline

**Objective:** verify the normal send path before injecting faults.

1. Set installation `ACTIVE`, generation `7`, token `ACTIVE`.
2. Point route `production-incidents` to `C-ALERTS-OLD`.
3. Enqueue `N-CRIT-001`.
4. Configure the gateway to return HTTP 200, `ok: true`, channel, and message timestamp.
5. Run one worker attempt.
6. Inspect the delivery record and request history.

**Expected results:**

- Job transitions `PENDING → IN_FLIGHT → ACCEPTED`.
- `attempt_count` equals 1.
- `channel_id` and `message_ts` from the response are persisted.
- No retry job exists.
- Accepted metric increments by 1; queue depth decreases by 1.
- Logs contain notification ID, method, HTTP status, and `ok=true`, with no tokens or sensitive message text.

Record baseline latency, queue wait time, and delivery duration. These metrics provide the baseline for comparison during incidents.

## 8. Phase B — Transient Slack API Failures and Backlog Growth

**Objective:** keep jobs durable, retry at proper intervals, and avoid blocking workers while waiting.

1. Create 20 additional jobs spanning Critical, Normal, and Bulk.
2. Configure the gateway to return HTTP 503 for the first three attempts.
3. Then configure it to return HTTP 200 with `ok: true`.
4. Pause workers briefly while continuing to ingest jobs so the queue grows.
5. Observe queue depth, oldest job age, retry count, and worker saturation.

**Practice questions:**

- Does ingress continue accepting events while the Slack API is failing?
- Are jobs persisted before ingress acknowledges them?
- Is HTTP 503 classified as transient or permanent?
- Do workers call sleep during backoff?
- Do retries enforce `next_attempt_at`, jitter, max attempts, and TTL?
- Are Critical jobs processed ahead of Bulk jobs while still respecting the rate limiter?

**Expected results:**

- No jobs are lost while workers are paused.
- HTTP 503 produces `RETRY_SCHEDULED` with a future retry time.
- Workers do not block threads with `Thread.sleep()` waiting on retries.
- Queue depth grows during the outage and shrinks once the gateway recovers.
- Jobs past TTL become `SUPPRESSED` or transition per policy; stale alerts are never sent.
- Retries stay within the retry budget.

Do not treat an assumed throughput number as a real Slack quota. In the simulator, you can configure processing rates to test draining; in real deployments, rely on method-specific rate limits and `Retry-After`.

## 9. Phase C — Bot Token Revocation

**Objective:** halt only the revoked token and stop sending with invalidated credentials.

In the sandbox, emit a simulated event:

```json
{
  "type": "event_callback",
  "team_id": "T-SANDBOX",
  "api_app_id": "A-SANDBOX",
  "event_id": "Ev-TOKEN-REVOKED-001",
  "event": {
    "type": "tokens_revoked",
    "tokens": {
      "oauth": [],
      "bot": ["U-BOT-SANDBOX"]
    }
  }
}
```

The `tokens_revoked` event contains user IDs in `oauth` and `bot` arrays, not access tokens or refresh tokens. The handler must locate the exact token record by app/workspace/token type/user ID.

Steps:

1. Deduplicate the event by `event_id`.
2. Mark the bot token record `REVOKED`.
3. Increment the version/generation of that exact token record so workers holding stale credential snapshots are blocked. Increment the installation generation only if policy requires halting all deliveries for the installation; do not invalidate other valid tokens just because one bot token was revoked.
4. Evict the token from cache and delete/revoke its corresponding refresh lease.
5. Transition unsent jobs for the installation to `BLOCKED_AUTH` or hold them awaiting reauthorization per your data model.
6. Never retry `token_revoked` or `invalid_auth` with the old token.
7. Never automatically fail over to another user token to bypass a bot token revocation.

**Expected results:**

- Only the specified bot token record is revoked.
- Other workspaces/installations remain unaffected.
- Workers claiming older jobs are blocked before sending.
- No new requests use the revoked token.
- Unexpired valid jobs remain preserved for processing once permissions recover.
- Logs/audit record the event ID, workspace alias, token type, and matching user ID; never log token values.

Distinguish `tokens_revoked` from `app_uninstalled`: this event indicates only that specific tokens were revoked. Do not delete the entire installation unless an uninstall signal arrives or policy confirms the app was removed.

## 10. Phase D — Alert Channel Archived

**Objective:** distinguish destination errors from token errors and avoid infinite retries.

Keep the token active in a separate test branch, while configuring the gateway to return HTTP 200 with body `ok: false`, `error: is_archived` when sending to `C-ALERTS-OLD`.

1. Send a job to the old channel.
2. Verify the API response is parsed as a failure despite HTTP status 200.
3. Transition the job to `BLOCKED_DESTINATION`.
4. Flag the route key as needing an update; never guess a replacement channel.
5. Verify workers do not keep retrying the same channel ID.

**Expected results:**

- The token remains `ACTIVE`; do not move the installation to `BLOCKED_AUTH`.
- The job is never marked `ACCEPTED`.
- `is_archived` is classified as a destination/configuration failure.
- No retries occur unchanged against the same channel.
- Routing changes require owner/admin confirmation before switching to another channel.

If a method returns `channel_not_found`, check workspace, channel ID, and access permissions as well. Do not conclude a channel is archived from a generic error unless the response confirms it.

## 11. Phase E — Restoring Permissions and Channel Routing

**Objective:** restore the installation via valid OAuth, update the target destination, and preserve job history.

In the sandbox, an admin completes OAuth authorization/reinstallation per app configuration. The application receives a new token and updates the installation store. Next, the owner confirms a new channel, such as `C-ALERTS-NEW`, and the bot has been added to that channel.

Recovery procedure:

1. Verify the OAuth callback and `state` per the app's installation flow.
2. Store the new token along with refresh token/expiry if token rotation is enabled.
3. Verify the new token holds required scopes, such as `chat:write`.
4. Update the token record and installation status to `ACTIVE`.
5. Issue a new installation generation (e.g., `8`) to distinguish older jobs from the restored installation.
6. Verify the bot is a member of the new channel and the channel ID belongs to the right workspace.
7. Update route key `production-incidents → C-ALERTS-NEW` through an approved workflow.
8. Evict stale caches and broadcast invalidation events to replicas.
9. Send one canary notification clearly marked as a test.
10. Only after Slack accepts the canary, unpause backlog drain consumers.

Do not write the new token into old job records. Jobs retain only `installation_id` and route key; workers resolve the current token and current channel at dispatch time. If historical destination tracking is required, record `resolved_channel_id` per attempt for auditing.

### Handling Late-Arriving Events

An older `tokens_revoked` or `app_uninstalled` event can arrive after the app has already been reinstalled. Handlers must check `event_id`, timestamp, and installation generation to avoid mistakenly deleting the newly issued token. If generation cannot be determined from the payload, retain a tombstone and route ambiguous cases to reconciliation; never delete fresh credentials solely by `team_id`.

## 12. Phase F — Classifying the Backlog Before Draining

Do not replay the entire queue blindly. Before enabling workers, classify jobs into groups:

| Group | Condition | Action |
|---|---|---|
| Eligible to send | Within TTL, installation active, route confirmed, valid generation | Move into drain queue |
| Awaiting permissions | Token/installation not yet active | Keep `BLOCKED_AUTH`; wait for OAuth completion |
| Awaiting destination | Old channel archived or route unconfirmed | Keep `BLOCKED_DESTINATION`; do not auto-reroute |
| Expired | `expires_at` has passed | `SUPPRESSED` or dead-letter per policy |
| Duplicate | Idempotency key already accepted | Suppress duplicate and link to prior delivery |
| Unknown outcome | Prior request timed out after potentially reaching Slack | Reconcile before retrying |
| Coalesceable bulk | Multiple updates for same incident/resource where only latest state matters | Coalesce into a summary per policy |

### Example Backlog Snapshot

| Job | Priority | Pre-recovery status | TTL remaining? | Decision |
|---|---|---|---|---|
| `N-CRIT-001` | Critical | `BLOCKED_AUTH` | Yes | Send after canary |
| `N-NORM-001` | Normal | `RETRY_SCHEDULED` | Yes | Send after critical |
| `N-BULK-001` | Bulk | `RETRY_SCHEDULED` | No | Suppress as expired |
| `N-CRIT-002` | Critical | `UNKNOWN` | Yes | Reconcile first |
| `N-NORM-002` | Normal | `BLOCKED_DESTINATION` | Yes | Send after route confirmation |
| `N-NORM-003` | Normal | `ACCEPTED` | Yes | Do not replay |

This is illustrative data. In the exercise, compute decisions dynamically from `status`, `expires_at`, `idempotency_key`, installation state, and route version; never hardcode decisions by ID.

## 13. Controlled Backlog Draining

Once tokens, routes, and the canary are all healthy:

1. Start one small worker or a single consumer partition first.
2. Claim jobs by priority while preserving fairness across workspaces/channels.
3. Verify installation status and generation right before sending.
4. Resolve the channel from the route key and verify route version.
5. Apply the rate limiter before every request.
6. Send notifications still within TTL and not yet accepted.
7. Persist `channel_id`, `message_ts`, response code, and attempt record.
8. On HTTP 429, read `Retry-After`, block the matching bucket, and move the job to the delayed queue.
9. On permanent `ok:false`, transition to a blocked state; never retry as-is.
10. Increase concurrency gradually once queue age and error rates stabilize.

Never set high worker concurrency merely to empty the queue quickly. Aggregate throughput must comply with method/workspace/channel rate limits. Large backlogs may take time to drain; that is safer than causing additional 429s, duplicates, or channel spam.

### Drain Monitoring Formula

If arrival rate is lower than completion rate, the backlog shrinks. Approximate net drain rate:

\[
\text{drain rate} = \text{completion rate} - \text{new arrival rate}
\]

Simulator example: backlog has 90 valid jobs, workers complete 2 jobs/second, and new jobs arrive at 0.5 jobs/second. Net drain rate is roughly 1.5 jobs/second; ideal backlog clearing time is around 60 seconds. Real execution takes longer due to rate limits, errors, retries, and priorities. This calculation is for the simulator, not a Slack quota.

## 14. Handling Notifications with `UNKNOWN` Status

A request may time out after its body was transmitted. Slack may have created the message while the response was lost. Never automatically create a new message solely because the client missed the response.

Reconciliation workflow:

- Keep the job in `UNKNOWN` and save the attempt ID/correlation ID.
- Inspect available response/log/request IDs.
- If methods and permissions allow, search for the matching message in the channel/time window using safe metadata; never assume searches can always identify matches uniquely.
- If the message is confirmed to exist, update to `ACCEPTED` and store `channel_id`/`ts`.
- If confirmed no side effect occurred and the notification still has TTL, move back to `RETRY_SCHEDULED`.
- If it cannot be determined, require an operational decision or apply a duplicate-tolerant policy approved for that notification class.

Never claim exactly-once delivery without an idempotency mechanism supported by the Slack method. Internal idempotency keys stop your application from creating multiple jobs for the same business event, but they do not make Slack automatically deduplicate every `chat.postMessage` request.

## 15. Skeleton Code for Handling Slack Outcomes

The example below demonstrates how the worker distinguishes success, token errors, destination errors, and transient errors. Repositories and enums are internal abstractions.

```java
public void handleResult(NotificationJob job, SlackSendResult result) {
    if (result.httpStatus() == 429) {
        Duration delay = result.retryAfterSeconds() != null
                && result.retryAfterSeconds() > 0
            ? Duration.ofSeconds(result.retryAfterSeconds())
            : retryPolicy.fallbackDelay(job);
        retryScheduler.schedule(
            job.id(),
            clock.instant().plus(delay));
        deliveryRepository.markRetryScheduled(job.id(), "ratelimited");
        return;
    }

    if (result.httpStatus() >= 500) {
        retryPolicy.scheduleTransient(job, "http_" + result.httpStatus());
        return;
    }

    if (result.httpStatus() == 200 && result.apiOk()) {
        deliveryRepository.markAccepted(
            job.id(), result.channelId(), result.messageTs());
        return;
    }

    String error = result.error() == null ? "unknown_error" : result.error();
    switch (error) {
        case "token_revoked", "invalid_auth", "not_authed" -> {
            installationService.blockCredential(
                job.installationId(), job.tokenType(), job.userId());
            deliveryRepository.markBlockedAuth(job.id(), error);
        }
        case "is_archived", "channel_not_found", "not_in_channel" ->
            deliveryRepository.markBlockedDestination(job.id(), error);
        case "missing_scope" ->
            deliveryRepository.markBlockedPermission(job.id(), error);
        case "invalid_blocks", "invalid_arguments", "msg_too_long" ->
            deliveryRepository.markPermanentFailure(job.id(), error);
        default ->
            deliveryRepository.markUnknownOrDeadLetter(job.id(), error);
    }
}
```

This is skeleton logic; complete response validation, retry budgets, TTL checks, transactions, and error classifiers per your actual SDK/HTTP client. `retryPolicy.fallbackDelay(job)` must return a bounded delay when a 429 response lacks a valid header; in practice, prioritize Slack's returned `Retry-After`. `blockCredential` accepts token type and user ID to invalidate only the affected token record. `not_in_channel` may reflect membership rather than channel archiving; grouping destination errors here serves purely to stop automatic retries and require route/membership verification. For `token_revoked`, revoke only the exact token record identified from the response/event rather than locking an entire workspace if token scope is narrower.

## 16. Automated Testing for the Full Drill

Write integration tests using a test database and `ScenarioSlackGateway`. Each test should assert API outcomes, delivery states, queue states, and side effects.

| Test | Setup | Key assertion |
|---|---|---|
| Baseline success | HTTP 200, `ok:true` | `ACCEPTED`, stores `channel` and `ts` |
| Slack 503 | HTTP 503, then 200 `ok:true` | Scheduled retry; eventually accepted; no lost jobs |
| HTTP 200 + `ok:false` | `not_in_channel` | Never marked accepted |
| Token revoked event | `tokens_revoked.bot` contains bot user ID | Only the matching token record is revoked; old workers blocked |
| Revoked token response | `token_revoked` | Does not retry with same credential |
| Archived channel | HTTP 200, `ok:false`, `is_archived` | `BLOCKED_DESTINATION`, no retry on same channel |
| Missing scope | `ok:false`, `missing_scope` | Awaits reauthorization, no continuous retry |
| Rate limited | HTTP 429, `Retry-After: 30` | `next_attempt_at` no earlier than 30 seconds |
| Expired job | `expires_at` in the past | Suppressed; `SlackGateway` never called |
| Duplicate event | Same `event_id` twice | Single side effect |
| Duplicate notification | Same idempotency key | Does not create two independent jobs |
| Stale generation | Job generation 7, installation generation 8 | Worker suppresses before sending |
| Unknown outcome | Timeout after sending | Does not retry immediately; moves to `UNKNOWN` |
| Recovery | Active token/route and canary succeeds | Only valid jobs drain |
| Cross-workspace isolation | Workspace B active while A revoked | Workspace B jobs still send |

### Token Revocation Test Example

```java
@Test
void revokedBotTokenBlocksOldInstallationJobs() {
    installationRepository.activate("inst-sandbox-01", 7);
    tokenRepository.markActive("inst-sandbox-01", "BOT");
    queue.enqueue(job("N-CRIT-010", "inst-sandbox-01", 7));

    revocationHandler.handle(tokensRevokedEvent(
        "T-SANDBOX", "U-BOT-SANDBOX"));

    worker.processNext();

    assertEquals(TokenStatus.REVOKED,
        tokenRepository.findBot("inst-sandbox-01").status());
    assertEquals(0, slackGateway.requests().size());
    assertEquals(DeliveryStatus.BLOCKED_AUTH,
        deliveryRepository.find("N-CRIT-010").status());
}
```

Helpers `job(...)`, `tokensRevokedEvent(...)`, and repositories are internal fixtures. Tests must verify that the handler incremented generation or invalidated credential snapshots rather than merely changing a database status column.

### Archived Channel Test Example

```java
@Test
void archivedChannelDoesNotCauseInfiniteRetry() {
    gateway.thenReturn(new SlackSendResult(
        200, false, "is_archived", null, null, null));

    worker.process(job("N-NORM-020", "inst-sandbox-01", 8));

    assertEquals(DeliveryStatus.BLOCKED_DESTINATION,
        deliveryRepository.find("N-NORM-020").status());
    assertEquals(1, gateway.requests().size());
    verify(retryScheduler, never()).schedule(any(), any());
}
```

If policy provides a wait state for owners to fix routing, jobs can stay blocked rather than dead-lettered. What matters is never retrying an archived channel indefinitely.

## 17. Dashboard and Completion Criteria

During the drill, monitor at minimum these metrics:

| Metric | What to observe |
|---|---|
| `slack_queue_depth` | Queue grows during outage and shrinks after recovery |
| `slack_queue_oldest_age_seconds` | Whether the oldest job remains within TTL |
| `slack_delivery_total{status}` | Accepted, retried, blocked, suppressed, unknown |
| `slack_api_errors_total{error}` | Distinguishes token, destination, scope, payload, and transient errors |
| `slack_retry_total{reason}` | Retries occur only for recoverable failures |
| `slack_token_state` | Revoked tokens are no longer used by workers |
| `slack_route_state` | Old route blocked; new route confirmed |
| `slack_worker_active` | Workers do not exceed configured concurrency |
| `slack_rate_limit_wait_seconds` | Workers respect `Retry-After`/buckets |
| `slack_duplicate_suppressed_total` | Duplicate jobs do not produce second messages |

**The exercise passes when:**

- No ingress-acknowledged jobs are lost.
- No requests are sent using revoked tokens.
- `is_archived`, `missing_scope`, or `invalid_blocks` are never retried continuously.
- Notifications are never rerouted to another channel without routing approval.
- Older jobs with invalid generations are blocked.
- `UNKNOWN` jobs are reconciled before resending.
- Expired or already-accepted jobs are never replayed.
- Backlog shrinks at a controlled rate without bursting past quotas.
- Other workspaces are unaffected by the sandbox installation incident.
- Logs contain no tokens, refresh tokens, webhook URLs, or Signing Secrets.

## 18. Post-Drill Report

After finishing, write a short report using this template:

```text
Incident: Slack delivery disruption drill
Environment: sandbox
Start / end time:

Impact:
- Jobs created:
- Jobs accepted:
- Jobs retried:
- Jobs blocked by auth:
- Jobs blocked by destination:
- Jobs suppressed/expired:
- Jobs left UNKNOWN:

Timeline:
- Slack transient failure detected:
- Bot token revocation processed:
- Archived channel detected:
- OAuth recovery completed:
- New route approved:
- Backlog drain started/completed:

Root causes:
- Transport/API errors:
- Credential state:
- Destination state:

What worked:
- Durable queue:
- Token fencing:
- Destination validation:
- Retry and rate limiting:

Gaps:
- Missing metrics/tests/runbook:
- Duplicate or unknown deliveries:

Follow-up actions:
- Owner / due date / acceptance criteria:
```

Metrics must be pulled from your exercise's queue/delivery store. Never estimate accepted jobs from HTTP request counts; only `ok:true` counts as Slack API accepted.

## 19. Self-Assessment Questions

1. Why is HTTP 200 insufficient to conclude `chat.postMessage` succeeded?
2. Does `tokens_revoked` contain token strings or user IDs? Which fields must the handler use to find the right token record?
3. Why should `token_revoked` not be retried with the same credential?
4. How does `is_archived` differ from `token_revoked` in scope and recovery?
5. Why should notifications not automatically move to another channel when the old channel is archived?
6. Why check installation generation right before a worker dispatches?
7. Under what circumstances must a timed-out job enter `UNKNOWN`?
8. How do you avoid replaying jobs that are already `ACCEPTED` or past TTL?
9. When facing a large backlog, why should worker concurrency not be raised indefinitely?
10. Which metrics prove the backlog drained without creating duplicates or violating rate limits?

## 20. Exercise Extensions

After finishing the basic scenario, test these additional cases:

- **Late-arriving events:** an older-generation `tokens_revoked` arrives after the app has reinstalled. Verify the handler does not delete the new token.
- **Two replicas processing concurrently:** two workers claim the same job. Verify atomic claiming and idempotency.
- **429 during drain:** the simulator returns `Retry-After`; workspace/channel buckets must throttle other workers accordingly.
- **Cross-workspace channel mapping error:** a route returns a channel ID belonging to another installation; workers must block before sending.
- **Database unavailable:** a worker fails to persist the outcome after an `ok:true` response; handle the uncertain state and reconciliation.
- **Bulk flood:** continuous notifications arrive for the same incident; coalesce per policy while preserving critical alerts.
- **Mid-attempt shutdown:** a pod receives `SIGTERM` while a request is in flight; jobs must neither be lost nor blindly retried.

For each scenario, document before/after states, `SlackGateway` call counts, permitted side effects, and log/metric evidence.

## 21. References

- [Slack: `tokens_revoked` event](https://docs.slack.dev/reference/events/tokens_revoked/)
- [Slack: `app_uninstalled` event](https://docs.slack.dev/reference/events/app_uninstalled/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API errors](https://docs.slack.dev/reference/methods/)
- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
- [Slack Java SDK: Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api/)
- [Spring Boot: Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)

## 22. Key Principles to Remember

In this drill, transient errors like HTTP 503 receive bounded retries; revoked tokens transition to `BLOCKED_AUTH`; archived channels transition to `BLOCKED_DESTINATION`; timeouts after a request may have reached Slack transition to `UNKNOWN`. Each state requires a different recovery action. Never retry permanent errors, never send with stale tokens, and never switch channels without routing confirmation.

Once OAuth is restored and the new channel is approved, run a canary first, then classify the backlog by TTL, priority, idempotency, and generation. Drain only valid jobs, honor rate limits, and persist `ok:true` responses together with `channel`/`ts`. Conclude with dashboards and an incident report grounded in real metrics. This approach enables a Java/Spring system to withstand Slack outages while preserving notifications, avoiding duplicates, and recovering cleanly.
