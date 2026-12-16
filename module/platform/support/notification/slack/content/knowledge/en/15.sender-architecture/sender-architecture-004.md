# Workers Reading from Outbox or Queue and Orchestrating Delivery

In a Slack notification system for Java/Spring, business flows should not wait for a Slack response every time an event occurs. A confirmed order, a completed deployment, or an incident state change should be durably recorded first; sending the notification can happen in a dedicated worker.

The worker reads jobs from an **outbox** or **message queue**, selects the right transport and destination, builds the payload, sends via Incoming Webhooks or the Web API, and updates state. It is also responsible for retries, respecting rate limits, preventing duplicate processing, and routing unrecoverable failures into operational handling.

This lesson explains how to design a scalable Slack delivery worker in a Java/Spring application. The focus is on transaction boundaries, safe job claiming mechanisms, coordinating multiple transports, and managing delivery state under network errors or sudden worker shutdowns.

## 1. Why use a dedicated notification worker?

If Slack is called directly inside a business request, application response times depend on the network and Slack's service. When Slack is slow or rate-limiting, user requests can hang or fail even though the business transaction already succeeded.

For example, an incident update transaction may need to:

1. Save the incident state to the database.
2. Record the event to notify.
3. Return the result to the business flow.
4. Have a worker read the event and send the Slack notification.
5. Have the worker store the delivery result or schedule a retry.

The worker establishes a boundary between business logic and the notification service. The database or broker stores the job; the worker handles external delivery under its own policies.

Key benefits:

- **Lower business request latency:** the main flow does not wait on Slack.
- **No lost notifications across application restarts:** durably persisted jobs can resume once the application starts back up.
- **Controlled retries:** transient errors do not force users to repeat business transactions.
- **Load throttling:** the worker controls send rates per workspace and API method.
- **Observability:** pending jobs, failed jobs, wait times, and delivery success rates can be tracked.

A worker does not turn Slack into a synchronous delivery system or guarantee strictly once-only delivery. Instead, it creates a stateful, recoverable, and traceable process.

## 2. Distinguishing an outbox from a message queue

An **Outbox** is a table in the business database storing events that need external processing. A **Message queue** is a messaging system between producers and consumers, such as a broker operated by the organization.

The two components can be used separately or combined:

| Pattern | Processing flow | When appropriate |
|---|---|---|
| Worker polls outbox | Business writes outbox; worker reads database directly | Small systems or minimizing infrastructure |
| Queue consumer | Producer publishes job; worker consumes from broker | Broker already exists and consumer scaling is needed |
| Transactional outbox + relay | Business writes outbox in transaction; relay publishes job ID; worker processes | Reliability required between database and broker |
| Queue + delivery state in DB | Queue transports jobs; database holds business state and delivery results | Retries, audit, and status querying required |

There is no default distributed transaction spanning a business database and Slack. Nor should you assume a database write and a broker publish always succeed together if they sit outside a shared transaction.

### 2.1. Transactional outbox

When business logic changes state, write both the business update and the outbox record in the same database transaction:

~~~text
Business transaction
       |
       +--> UPDATE incident
       |
       +--> INSERT notification_outbox
                    |
                    v
              COMMIT together
~~~

If the transaction rolls back, neither the business update nor the notification event exists. If it commits, the worker can read the event afterward.

Example:

~~~java
@Service
public class IncidentService {
    private final IncidentRepository incidents;
    private final OutboxRepository outbox;

    public IncidentService(
            IncidentRepository incidents,
            OutboxRepository outbox
    ) {
        this.incidents = incidents;
        this.outbox = outbox;
    }

    @Transactional
    public void resolveIncident(String incidentId) {
        Incident incident = incidents.findById(incidentId)
            .orElseThrow();

        incident.resolve();

        outbox.save(NotificationOutboxEvent.forIncidentResolved(
            incident.getId(),
            incident.getVersion()
        ));
    }
}
~~~

`NotificationOutboxEvent` should store the required business data or a stable reference so the worker can build the notification. Do not call Slack inside this transaction. A slow HTTP call can hold database locks and prolong transactions.

### 2.2. Using a broker after the outbox

When the system needs a broker, a relay reads unpublished outbox rows and sends messages to the queue. The message should carry a job or event identifier, for example:

~~~json
{
  "eventId": "evt-01JABCDEF",
  "notificationId": "ntf-01JXYZ123",
  "eventType": "INCIDENT_RESOLVED",
  "createdAt": "2026-12-13T10:15:00Z"
}
~~~

The worker receives the ID and loads the payload and status from the database. This keeps queue messages small and avoids putting bot tokens, webhook URLs, or sensitive content into the broker unnecessarily.

The relay might publish successfully and crash before marking the outbox row as published. Thus, the same job may appear multiple times in the queue. Consumers must be idempotent; never assume the queue delivers strictly once.

## 3. Designing the Slack delivery job record

A delivery job should have its own identifier, link to the business event, and store enough information for a worker to process independently.

Minimal schema example:

~~~sql
CREATE TABLE slack_notification_job (
    id BIGINT PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL UNIQUE,
    event_id VARCHAR(64) NOT NULL,
    workspace_id VARCHAR(32) NOT NULL,
    destination_key VARCHAR(128) NOT NULL,
    transport VARCHAR(24) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMP NOT NULL,
    lease_owner VARCHAR(64),
    lease_until TIMESTAMP,
    last_error_code VARCHAR(64),
    last_error_at TIMESTAMP,
    slack_message_ts VARCHAR(32),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

Field meanings:

- **notification_id**: unique ID of the delivery job, used to prevent duplicate job creation.
- **event_id**: links to the source business event.
- **workspace_id**: selects the right Slack installation and credentials.
- **destination_key**: configuration key for the target; does not necessarily store the display channel name.
- **transport**: selects Web API or Incoming Webhook.
- **payload_json**: data needed to build/send, excluding tokens or webhook secrets.
- **status**: current job state.
- **attempt_count**: number of send attempts made by workers.
- **available_at**: time when the job becomes eligible for processing again.
- **lease_owner/lease_until**: temporary processing ownership of a worker.
- **last_error_code/last_error_at**: sanitized error information.
- **slack_message_ts**: timestamp returned by Slack if the API response provides one.

If an event must go to multiple channels, create one delivery job per destination. That lets success/failure be tracked independently and prevents one failing channel from losing status for the others.

Do not store bot tokens or Incoming Webhook URLs inside the job payload. The worker should retrieve credentials from a secret store or installation repository using the verified `workspace_id` and transport.

## 4. Job state model

The worker needs to update states explicitly so it knows which jobs are ready to send, which are in flight, and which need human intervention.

Suggested state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: claim
    RETRY_WAIT --> PROCESSING: available_at reached
    PROCESSING --> SENT: Slack confirmed success
    PROCESSING --> RETRY_WAIT: transient error / rate limit
    PROCESSING --> BLOCKED: permission or destination error
    PROCESSING --> FAILED: permanent error / retries exhausted
    PROCESSING --> UNKNOWN: timeout with uncertain outcome
    UNKNOWN --> SENT: reconciliation succeeded
    UNKNOWN --> RETRY_WAIT: decided to retry
    BLOCKED --> PENDING: configuration fixed
~~~

| Status | Meaning | What may the worker do? |
|---|---|---|
| `PENDING` | New job, not yet sent | Claim and process |
| `PROCESSING` | A worker holds the lease | The lease-owning worker continues processing |
| `RETRY_WAIT` | Waiting for retry time | Claim only when `available_at` is reached |
| `SENT` | Slack confirmed successful delivery | Do not resend |
| `BLOCKED` | Missing permission, missing target, or needs intervention | Wait for configuration/permission fix |
| `FAILED` | Permanent error or exceeded retry policy | Route to DLQ/operational flow |
| `UNKNOWN` | Cannot determine whether Slack received it | Reconcile before deciding |

State names are an internal model. Different names may be used as long as they express equivalent semantics and enforce controlled transitions.

Distinguishing `FAILED` from `BLOCKED`: `FAILED` represents jobs that cannot proceed automatically under the current policy; `BLOCKED` can be reopened once an administrator fixes scopes, membership, or routing. `UNKNOWN` is necessary when a timeout leaves the delivery outcome uncertain.

## 5. Claiming jobs safely with multiple workers

When running multiple Spring Boot instances, multiple workers may read the same outbox table concurrently. Using a plain `SELECT` followed by sending allows two workers to pick the same row and send duplicates.

An atomic claim mechanism is required. With PostgreSQL, `FOR UPDATE SKIP LOCKED` lets each worker lock distinct rows in a short transaction:

~~~sql
WITH candidates AS (
    SELECT id
    FROM slack_notification_job
    WHERE status IN ('PENDING', 'RETRY_WAIT')
      AND available_at <= CURRENT_TIMESTAMP
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
    ORDER BY available_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_notification_job job
SET status = 'PROCESSING',
    attempt_count = attempt_count + 1,
    lease_owner = :worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds',
    updated_at = CURRENT_TIMESTAMP
FROM candidates
WHERE job.id = candidates.id
RETURNING job.*;
~~~

This statement is an example for PostgreSQL; interval syntax and `RETURNING` must be adapted for other databases.

Claim workflow:

1. Open a short transaction.
2. Select due jobs without an active lease.
3. Lock rows and skip rows locked by other workers.
4. Set `PROCESSING`, `lease_owner`, and `lease_until`.
5. Commit the transaction.
6. Call Slack after the claim transaction finishes.

**Do not keep transactions or row locks open while waiting for a Slack HTTP response.** External networks can be slow or time out; holding locks long degrades throughput and causes database contention.

When updating the result, verify the worker still owns the lease:

~~~sql
UPDATE slack_notification_job
SET status = 'SENT',
    slack_message_ts = :message_ts,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id;
~~~

If the updated row count is 0, the worker may have lost its lease or another worker already processed the job. Never let a stale worker overwrite a newer outcome.

The lease should exceed the expected send timeout and can be renewed for long-running work. A periodic recovery task finds `PROCESSING` jobs with expired leases and transitions them appropriately after evaluating whether the prior request might have reached Slack.

## 6. Worker structure in Spring Boot

A worker can run via `@Scheduled` to poll the database, or use a broker listener. With the outbox polling model, separate the claim transaction from the network delivery call.

Skeleton example:

~~~java
@Component
public class SlackOutboxWorker {
    private final OutboxClaimer claimer;
    private final SlackDeliveryService delivery;
    private final NotificationJobRepository jobs;
    private final RetryPolicy retryPolicy;

    public SlackOutboxWorker(
            OutboxClaimer claimer,
            SlackDeliveryService delivery,
            NotificationJobRepository jobs,
            RetryPolicy retryPolicy
    ) {
        this.claimer = claimer;
        this.delivery = delivery;
        this.jobs = jobs;
        this.retryPolicy = retryPolicy;
    }

    @Scheduled(fixedDelayString =
        "${app.slack.sender.poll-interval:1000}")
    public void poll() {
        var claimed = claimer.claimBatch(20);

        for (var job : claimed) {
            try {
                process(job);
            } catch (RuntimeException ex) {
                log.error("Could not persist delivery result for job {}",
                    job.id(), ex);
            }
        }
    }

    private void process(ClaimedNotification job) {
        SlackDeliveryResult result;
        try {
            result = delivery.send(job);
        } catch (SlackRateLimitedException ex) {
            jobs.scheduleRetry(
                job.id(),
                job.workerId(),
                ex.retryAt(),
                "rate_limited"
            );
            return;
        } catch (SlackBlockedException ex) {
            jobs.markBlocked(
                job.id(),
                job.workerId(),
                ex.safeErrorCode()
            );
            return;
        } catch (SlackPermanentException ex) {
            jobs.markFailed(
                job.id(),
                job.workerId(),
                ex.safeErrorCode()
            );
            return;
        } catch (SlackTemporaryException ex) {
            jobs.scheduleRetry(
                job.id(),
                job.workerId(),
                retryPolicy.nextAttempt(job.attemptCount()),
                ex.safeErrorCode()
            );
            return;
        } catch (SlackDeliveryOutcomeUnknownException ex) {
            jobs.markUnknown(
                job.id(),
                job.workerId(),
                ex.safeErrorCode()
            );
            return;
        }

        jobs.markSent(
            job.id(),
            job.workerId(),
            result.messageTs()
        );
    }
}
~~~

`OutboxClaimer`, `SlackDeliveryService`, `ClaimedNotification`, `SlackDeliveryResult`, and the exceptions in this example are application-defined types. `SlackBlockedException` represents errors requiring permission or destination fixes; `SlackPermanentException` represents data errors that retries cannot fix; `SlackDeliveryOutcomeUnknownException` is used only when the request might have reached Slack without a definitive response. Repository update methods must check `workerId`/lease owner as shown in the SQL above.

The loop isolates errors per job so one failing job does not halt the batch. If updating the database fails after Slack confirmed delivery, the job remains `PROCESSING` until its lease expires and goes to reconciliation; do not resend merely because writing `SENT` failed. Only mark `UNKNOWN` when the delivery outcome is genuinely uncertain.

Enabling scheduling in the application:

~~~java
@SpringBootApplication
@EnableScheduling
public class NotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            NotificationApplication.class,
            args
        );
    }
}
~~~

The example illustrates the orchestration flow rather than a complete repository implementation. In production code, cap batch sizes, handle exceptions per job so one failure does not abort the batch, configure thread pools, and enforce HTTP timeouts.

Do not run concurrent sends on the same `MethodsClient` by sharing a request builder. Create a new request object per job and let the SDK manage shared transport per configuration.

## 7. Separating orchestration logic from Slack transports

The worker should not know HTTP details of individual delivery mechanisms. Define a delivery abstraction:

~~~java
public interface SlackSender {
    SlackDeliveryResult send(ClaimedNotification job);
}
~~~

There can be two implementations:

- `SlackWebApiSender`: obtains a `MethodsClient` by workspace/install ID, calls `chat.postMessage`, and returns the message timestamp upon success.
- `SlackWebhookSender`: retrieves the webhook URL from the secret store by destination key, posts the JSON payload, and checks the `ok` response.

A registry or factory selects the sender based on the job's `transport` field:

~~~java
public class SlackSenderRegistry {
    private final Map<DeliveryTransport, SlackSender> senders;

    public SlackSenderRegistry(
            SlackWebApiSender webApiSender,
            SlackWebhookSender webhookSender
    ) {
        this.senders = Map.of(
            DeliveryTransport.WEB_API, webApiSender,
            DeliveryTransport.INCOMING_WEBHOOK, webhookSender
        );
    }

    public SlackSender get(DeliveryTransport transport) {
        SlackSender sender = senders.get(transport);
        if (sender == null) {
            throw new IllegalArgumentException(
                "Unsupported Slack transport"
            );
        }
        return sender;
    }
}
~~~

`SlackDeliveryService` can take responsibility for resolving workspace and destination keys, building Block Kit payloads, selecting the sender, and normalizing outcomes. The worker simply invokes the delivery service and updates job state.

Do not fall back from Web API to Incoming Webhook or vice versa solely because the first request failed. The two transports have different credentials, permissions, and targets. Fallback is valid only when explicitly configured and approved for the specific event, workspace, and channel.

## 8. Routing destinations and message ordering

A business event may need to go to multiple destinations, such as an operations channel and a service channel. Each destination should have its own delivery record so status and retries stay independent.

Example:

~~~text
Incident INC-2026-031
       |
       v
Notification event
       |
       +--> Job A: workspace-1 / #support-alerts
       |
       +--> Job B: workspace-1 / #payment-ops
       |
       +--> Job C: workspace-2 / #customer-ops
~~~

When routing:

- Select the installation using the verified workspace ID.
- Resolve the destination key from an admin-configured routing table.
- Verify the transport matches the destination.
- Use the right channel ID for Web API or webhook key for Incoming Webhook.
- If a mapping is missing, mark `BLOCKED` and await configuration repair.
- Never auto-route to a similarly named channel or an unrelated default channel.

If multiple updates must go into the same Slack thread, store the parent timestamp alongside channel ID and workspace ID. All replies use the original message's `thread_ts`. If strict ordering is required by business rules, partition work by incident/thread or enforce sequential locking by business reference; `SKIP LOCKED` by itself does not guarantee global ordering.

For independent alerts, prioritize throughput via parallel processing. For the same incident, serialization may be necessary so a "recovered" notification does not appear before an "investigating" notification.

## 9. Retries, rate limits, and dead-letter handling

The worker must classify errors before deciding to retry.

| Slack outcome | Worker action |
|---|---|
| Web API response `ok=true` | Mark `SENT`, save `ts` |
| Webhook HTTP 200 and body `ok` | Mark `SENT` |
| HTTP 429 / `ratelimited` | Read `Retry-After`, transition to `RETRY_WAIT` |
| HTTP 5xx or transient network error | Bounded retry with exponential backoff and jitter |
| `missing_scope` | `BLOCKED`, await permission grant |
| `not_in_channel` | `BLOCKED`, await bot invitation or approved target change |
| `channel_not_found` / `is_archived` | `BLOCKED`, verify destination |
| `invalid_payload` / `no_text` | `FAILED`, fix payload |
| `invalid_auth` / `token_revoked` | `BLOCKED`, fix credentials |
| Timeout uncertain if Slack received | `UNKNOWN`, reconcile before resending |

### 9.1. Exponential backoff

For transient errors, use bounded, increasing wait intervals:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
wait  = delay + randomJitter
~~~

Example internal policy:

| Retry attempt | Base wait time |
|---|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |

These values are illustrative only. Choose `maxDelay`, attempt count, and total retry duration based on notification criticality. When Slack returns `Retry-After`, honor Slack's requested wait rather than using a shorter backoff.

### 9.2. Rate limits per workspace and method

Individual workers should not blindly retry immediately on HTTP 429. A shared coordinator or distributed rate limiter scoped by installation/workspace and API method is needed. A `not_before` timestamp can be persisted for the rate-limit bucket so other workers also know to wait.

When the queue holds diverse message types, apply sensible prioritization: critical incident alerts can be processed ahead of periodic digests while still honoring Slack limits. Never bypass `Retry-After` just because a job has high priority.

### 9.3. Dead-letter queue

When a job exceeds its retry limit or hits an unrecoverable error, route it to a dead-letter flow or `FAILED` state. Persist a safe error code, attempt count, failure timestamp, and business reference.

A DLQ needs operational workflows:

- Dashboard showing job counts and error categories.
- Operators can inspect sanitized failure causes.
- Controlled replay once configuration is fixed.
- Replays preserve the original notification ID or create a new delivery attempt linked to the old job.
- No bulk replays without checking duplicate risks.

## 10. Idempotency and uncertain delivery outcomes

Queues and outboxes generally provide at-least-once delivery. A job can be received again by a worker if a process crashes or a broker redelivers.

To prevent creating duplicate jobs:

- Assign a stable `notification_id` to each delivery.
- Enforce a unique constraint in the database.
- When a consumer receives a duplicate message, inspect job status before claiming.
- Allow only the lease-owning worker to update the result.
- Acknowledge the broker only after persisting state or ensuring durable storage.

Even so, database idempotency alone cannot guarantee Slack receives only one message. For instance, a worker sends successfully but crashes before recording `SENT`; the next run may send again.

For the Web API, if the method and SDK in use support a client message identifier field like `client_msg_id`, you can attach a stable ID per send to assist reconciliation/deduplication per Slack's behavior. Do not assume this field yields exactly-once delivery in every scenario. Incoming Webhooks have no general idempotency key in the payload.

When a timeout occurs after a request may have reached Slack:

1. Mark `UNKNOWN`.
2. Do not immediately move the job back to `PENDING`.
3. Reconcile via message events or an appropriate read API if the app has permissions and stored a correlation marker.
4. If confirmed received by Slack, mark `SENT`.
5. If confirmed absent, schedule a retry.
6. If unverifiable, follow a clear business policy: accept duplicate risk or require operator decision.

Do not place tokens or confidential data into correlation markers. Non-sensitive incident IDs or notification references can be included in Block Kit/text so recipients can recognize duplicate updates.

## 11. Ack, lease, and recovery when workers stop

With a broker, acknowledge a message only after the worker has durably saved the processing outcome or recorded a retry/dead-letter state. Acking before updating the database risks losing work if the process crashes.

With an outbox poller, lease expiration lets another worker resume if the old instance stops. However, an expired lease does not prove the prior Slack request failed.

A recovery task can scan for:

- `PROCESSING` rows whose `lease_until` has passed.
- `RETRY_WAIT` rows whose `available_at` has arrived.
- `UNKNOWN` rows exceeding the reconciliation window.
- `BLOCKED` rows eligible to reopen after configuration updates.

For expired `PROCESSING` leases, do not blindly retry if the old worker might have sent the message. Transition to `UNKNOWN` or a reconciliation state depending on how far the request progressed.

During application shutdown:

- Stop claiming new jobs.
- Give active workers a bounded grace period to finish.
- Release leases if certain no request was sent.
- Let leases expire if the process terminates abnormally; recovery handles them later.
- Do not ack in-flight jobs before durably persisting their outcome.

## 12. Observing workers in production

A Slack delivery worker needs metrics and logs sufficient to detect backlogs, rate limits, and destination failures.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `slack_notification_pending` | Count of waiting jobs |
| `slack_notification_processing` | Count of jobs currently leased by workers |
| `slack_notification_sent_total` | Total successful deliveries |
| `slack_notification_failed_total` | Total failed deliveries |
| `slack_notification_retry_total` | Total retry attempts |
| `slack_notification_unknown_total` | Count of deliveries with uncertain outcomes |
| `slack_notification_oldest_pending_seconds` | Age of the oldest waiting job |
| `slack_api_latency_seconds` | Slack response latency |
| `slack_rate_limited_total` | Count of rate-limited responses |

Logs should include notification ID, event ID, workspace/install ID, destination key, transport, attempt number, worker ID, API method, Slack error code, and correlation ID. Never log bot tokens, webhook URLs, Signing Secrets, or Authorization headers.

Operational alerts should monitor backlog depth and job age rather than error counts alone. A worker can stay alive yet fail to process jobs; JVM readiness/liveness probes do not replace delivery metrics.

## 13. Testing workers and failure scenarios

Separate unit tests for orchestration policies from integration tests for Slack adapters.

| Scenario | Test approach | Expected outcome |
|---|---|---|
| Outbox written in same transaction | Roll back business transaction | No event is sent by worker |
| Two workers claim concurrently | Run parallel claims across multiple connections | A job is held by at most one lease at a time |
| Due job | Set `available_at` in the past | Worker claims and processes |
| Future job | Set `available_at` in the future | Worker skips |
| Slack returns 429 | Mock response with `Retry-After` | Job moves to `RETRY_WAIT` at the right time |
| Slack returns 5xx | Mock server transient failure | Retries with bounded backoff |
| Missing scope | Slack adapter returns `missing_scope` | Job moves to `BLOCKED`, no infinite retry |
| Nonexistent channel | Adapter returns `channel_not_found` | Job awaits destination verification |
| Crash after Slack accepts message | Simulate successful send without writing `SENT` | Job enters `UNKNOWN`/reconciliation flow |
| Queue redelivery | Deliver same notification ID multiple times | No duplicate business job created |
| Lease expired | Stop worker after claiming | Recovery safely handles expired job |
| Single job in batch fails | Mock one sender throwing exception | Other jobs in batch still process |

Mock the Slack adapter to verify worker logic without sending live messages. Integration tests should use a test Slack workspace and channel, exercising both Web API and Incoming Webhooks if the product supports both.

## 14. End-to-end notification processing flow

A delivery flow can be organized as follows:

~~~text
Business service
      |
      | DB transaction
      v
Business table + Outbox row
      |
      v
Outbox poller / Queue relay
      |
      v
Slack notification worker
      |
      +--> Claim job + lease
      |
      +--> Resolve workspace / destination
      |
      +--> Build Block Kit payload
      |
      +--> Select Web API or Incoming Webhook sender
      |
      +--> Send to Slack
      |
      +--> Classify response
              |
              +--> SENT
              |
              +--> RETRY_WAIT
              |
              +--> BLOCKED / FAILED
              |
              +--> UNKNOWN
~~~

Incident example:

1. The Incident service transitions state to `RESOLVED` and writes an outbox event in the same transaction.
2. The worker claims the delivery job for the operations channel.
3. The worker resolves the Slack installation and channel from configuration.
4. The sender constructs Block Kit containing the incident ID, status, and dashboard link.
5. Slack confirms success; the worker stores the message timestamp if returned by the API.
6. If Slack rate-limits, the worker schedules a retry according to `Retry-After`.
7. If the bot lacks permissions, the job moves to `BLOCKED` for operations to fix membership or scopes.
8. If an uncertain timeout occurs, the job moves to `UNKNOWN` and is reconciled before resending.

## 15. Design principles

Durably persist notification events alongside business transactions using an outbox; introduce a queue if producer/consumer decoupling or scaling is needed. Workers claim jobs via leases, call Slack outside database transactions, and update state with ownership checks so stale workers cannot overwrite newer state.

Decouple orchestration logic from Web API and Incoming Webhook senders. Each delivery has its own ID, workspace, destination key, transport, and status. Retry transient failures with backoff, respect `Retry-After`, route permission/target failures to `BLOCKED`, permanent errors to `FAILED`, and uncertain timeouts through `UNKNOWN`.

This design keeps Slack notifications independent of business request latency, enables recovery from worker or broker failures, and gives better control over duplicates, rate limits, and backlogs.

## 16. Official references

- [Spring Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Boot Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
