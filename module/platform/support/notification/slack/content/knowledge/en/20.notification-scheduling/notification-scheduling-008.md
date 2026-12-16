# Expired Notifications, Business State Changes, and Skip Conditions

A notification created at the right time can become wrong or useless before a worker sends it. For example: a payment reminder remains in the queue after the invoice has already been paid; a “service degraded” alert is sent after the service has recovered; or an appointment reminder arrives after the appointment time.

Therefore, reaching `scheduled_at` is not enough to send. The worker must verify that the notification is still within its validity window, the business event remains relevant, the recipient and destination are still valid, and no condition requires skipping or cancelling delivery.

In a Slack notification system for Java/Spring, treat a scheduled send as a job with an explicit lifecycle and conditions. Persist schedules durably, handle state changes, enforce expiration, and decide send/skip right before calling Slack. This approach prevents stale notifications, reduces channel noise, and keeps content aligned with actual state.

## 1. Why Re-Check Right Before Sending?

A notification is usually created when an event occurs, yet may be delivered seconds, minutes, or hours later. During that interval, business data can change.

For example:

| At Schedule Creation | Change Before Send Time | Right Outcome |
|---|---|---|
| Invoice payment reminder at 09:00 | Invoice paid at 08:50 | Skip reminder |
| Open incident alert | Incident resolved before worker processes | Skip new-open alert or replace with recovery notice |
| Appointment reminder 30 minutes prior | Appointment cancelled | Cancel reminder |
| Job processing failure notice | Job retried and succeeded | Skip stale failure alert |
| Ticket nearing SLA breach alert | Ticket closed | Skip send |
| Deployment starting notice | Release cancelled before starting | Skip send or emit cancellation notice per policy |

If a worker only checks `scheduled_at <= now` and sends, stale notifications can still appear when no longer accurate. That erodes recipient trust in the channel and can trigger wrong actions.

A scheduled send needs to answer three questions:

1. Has the send time arrived?
2. Is the notification still valid?
3. Is there any reason to skip or cancel sending?

Only when all three conditions hold should the worker proceed to the Slack send step.

## 2. Distinguishing Send Time from Validity Expiration

Each scheduled send should have at least two timestamps:

- **scheduled_at**: the earliest time the notification is permitted to be sent.
- **expires_at**: the time at which the notification expires.

Common timing rule:

\[
scheduled\_at \le now < expires\_at
\]

If `now` is less than `scheduled_at`, the job is still waiting. If `now` is equal to or greater than `expires_at`, the job has expired and must not be sent.

For example:

~~~text
Create reminder:    08:00
scheduled_at:       09:00
expires_at:         09:15
                 |-----------|
                 09:00       09:15
                 sendable    expired
~~~

Suppose the worker is down from 08:55 to 09:20. Upon restarting, it finds the reminder is due, yet `now` has passed `expires_at`. The worker must mark it `EXPIRED` and not send the reminder late.

Not every notification type needs the same TTL:

| Notification Type | Applicable Expiration |
|---|---|
| Appointment reminder | Expires when the appointment starts or is cancelled |
| Payment reminder | Expires when the invoice is paid, cancelled, or past policy deadline |
| Incident alert | Expires when the incident closes or transitions to a state no longer needing alerting |
| SLA warning | Expires when the ticket closes or the SLA is extended |
| Periodic report | May still be useful past scheduled time, yet should have a lateness limit |
| Deployment status notice | Expires if the release is cancelled or superseded |

`expires_at` should reflect the notification's business shelf life. Never pick one global TTL for every notification merely for configuration convenience.

## 3. Data Model for Scheduled Sends

A schedule table should store enough data to identify timing, business entity, expected state, and cancellation conditions.

PostgreSQL example:

~~~sql
CREATE TABLE slack_notification_schedule (
    id BIGSERIAL PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL UNIQUE,
    event_id VARCHAR(64) NOT NULL,
    business_type VARCHAR(64) NOT NULL,
    business_id VARCHAR(128) NOT NULL,
    expected_state VARCHAR(64),
    expected_version BIGINT,
    notification_type VARCHAR(64) NOT NULL,
    workspace_id VARCHAR(32) NOT NULL,
    destination_key VARCHAR(128) NOT NULL,
    transport VARCHAR(24) NOT NULL,
    payload_json JSONB NOT NULL,
    scheduled_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    status VARCHAR(24) NOT NULL,
    cancel_reason VARCHAR(128),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL,
    lease_owner VARCHAR(64),
    lease_until TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Purpose of key fields:

| Field | Purpose |
|---|---|
| notification_id | Unique identifier of a scheduled send |
| event_id | Links to the source business event |
| business_type, business_id | Identifies the entity to re-verify |
| expected_state | Business state that must still hold at send time |
| expected_version | Data version at schedule creation time |
| notification_type | Notification kind for applying specific policies |
| workspace_id | Selects the right Slack installation |
| destination_key | Selects the configured channel or webhook |
| scheduled_at | Earliest time allowed to send |
| expires_at | Deadline past which sending is disallowed |
| status | Schedule lifecycle status |
| cancel_reason | Reason for cancellation or skipping |
| available_at | Next time the job can be claimed, including retries |
| lease_owner, lease_until | Temporary processing ownership by a worker |
| sent_at | Timestamp recorded for successful send |

Do not store bot tokens or Incoming Webhook URLs inside `payload_json`. Workers retrieve credentials from the secret store or installation repository by `workspace_id` and `destination_key`.

When creating a new schedule, `available_at` is typically initialized to `scheduled_at`. When scheduling a retry, update `available_at` to the retry timestamp; keep `scheduled_at` at the original target time for auditing and latency analysis.

`expected_state` and `expected_version` are business validation data, not a replacement for querying the latest state. For complex notifications, use a condition-checking policy/service rather than stuffing arbitrary expressions into the database.

## 4. State Machine for Scheduled Sends

A suggested state model:

~~~mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> READY: reaches scheduled_at
    SCHEDULED --> CANCELLED: business state changed
    SCHEDULED --> EXPIRED: past expires_at
    READY --> CLAIMED: worker claims
    READY --> CANCELLED: no longer eligible
    READY --> EXPIRED: expired
    CLAIMED --> SENT: Slack confirms
    CLAIMED --> RETRY_WAIT: transient error
    CLAIMED --> CANCELLED: found no longer valid
    CLAIMED --> EXPIRED: expires before next attempt
    CLAIMED --> FAILED: permanent error
    RETRY_WAIT --> CLAIMED: reaches available_at and still valid
    RETRY_WAIT --> EXPIRED: expired
    RETRY_WAIT --> CANCELLED: business state changed
~~~

| State | Meaning |
|---|---|
| SCHEDULED | Scheduled, not yet due |
| READY | Due and eligible for worker evaluation |
| CLAIMED | A worker holds a lease |
| RETRY_WAIT | Waiting to retry after a transient error or rate limit |
| SENT | Slack confirmed successful send |
| CANCELLED | Cancelled because business state or policy changed |
| EXPIRED | Past validity expiration |
| SUPPRESSED | Skipped per anti-noise policy or recipient condition |
| FAILED | Permanent error requiring operational intervention |

The `READY` state can be omitted if workers directly claim due `SCHEDULED` rows. What matters is distinguishing pending future schedules, in-progress jobs, sent deliveries, cancelled jobs, and expired jobs.

`CANCELLED`, `EXPIRED`, and `SUPPRESSED` are not the same:

- `CANCELLED`: a specific event or request invalidated the scheduled send.
- `EXPIRED`: the send validity window has passed.
- `SUPPRESSED`: a policy decided not to send, such as deduplication or quiet hours.

Persist `cancel_reason` or `suppression_reason` so you can explain why a notification did not appear in Slack.

## 5. Evaluating Send Eligibility at Processing Time

Workers should use a centralized policy to decide whether a job remains eligible.

A baseline set of checks:

1. Job status is `SCHEDULED`, `READY`, or `RETRY_WAIT` and `available_at` has arrived.
2. `now` has not passed `expires_at`.
3. The job has not already been cancelled or sent successfully.
4. The business entity still exists.
5. Current business state still aligns with the notification.
6. Business version has not been superseded if policy requires version match.
7. The recipient is still permitted to receive that notification type.
8. Destination and Slack installation remain valid.
9. No suppression rule currently applies.
10. The notification has not been deduplicated by an equivalent delivery.

Example:

~~~java
public record NotificationEligibility(
    boolean eligible,
    String reason
) {
    public static NotificationEligibility allow() {
        return new NotificationEligibility(true, null);
    }

    public static NotificationEligibility skip(String reason) {
        return new NotificationEligibility(false, reason);
    }
}
~~~

Expiration and state-checking policy:

~~~java
import java.util.Objects;

public class NotificationEligibilityPolicy {
    private final Clock clock;
    private final BusinessStateReader businessStateReader;

    public NotificationEligibilityPolicy(
            Clock clock,
            BusinessStateReader businessStateReader
    ) {
        this.clock = clock;
        this.businessStateReader = businessStateReader;
    }

    public NotificationEligibility evaluate(
            ScheduledNotification job
    ) {
        Instant now = clock.instant();

        if (job.expiresAt() != null
                && !now.isBefore(job.expiresAt())) {
            return NotificationEligibility.skip("expired");
        }

        BusinessSnapshot current =
            businessStateReader.load(
                job.businessType(),
                job.businessId()
            );

        if (current == null) {
            return NotificationEligibility.skip(
                "business_record_missing"
            );
        }

        if (job.expectedState() != null
                && !job.expectedState().equals(current.state())) {
            return NotificationEligibility.skip(
                "business_state_changed"
            );
        }

        if (job.expectedVersion() != null
                && !Objects.equals(
                    job.expectedVersion(),
                    current.version()
                )) {
            return NotificationEligibility.skip(
                "business_version_changed"
            );
        }

        return NotificationEligibility.allow();
    }
}
~~~

`Clock`, `BusinessStateReader`, `BusinessSnapshot`, and `ScheduledNotification` are application-defined types. In real code, explicitly handle conditions such as recipient opt-out, quiet hours, maintenance windows, and disabled destinations.

Do not use arbitrary `expectedState` strings supplied by external requests to build dynamic queries. Map `business_type` and `notification_type` to policies registered in the application.

## 6. Cancelling or Replacing Schedules When Business State Changes

A scheduled send is usually created due to a specific state. When that state changes, the old schedule may no longer be appropriate.

Invoice lifecycle example:

~~~text
UNPAID
   |
   +--> Create payment reminder at 09:00
   |
   +--> PAID at 08:50
             |
             +--> Cancel pending reminder
             +--> Do not send to Slack at 09:00
~~~

Incident example:

~~~text
OPEN
  |
  +--> Create incident-open alert
  |
  +--> RESOLVED before worker sends
            |
            +--> Cancel unsent OPEN alert
            +--> Create RESOLVED notice if policy requires
~~~

When processing a state transition, update business state and scheduled sends inside the same database transaction if they share the same database:

~~~java
@Transactional
public void markInvoicePaid(String invoiceId) {
    Invoice invoice = invoiceRepository.findById(invoiceId)
        .orElseThrow();

    invoice.markPaid();

    scheduleRepository.cancelPending(
        "INVOICE_PAYMENT_REMINDER",
        invoiceId,
        "invoice_paid"
    );
}
~~~

`cancelPending` should perform a conditional update, affecting only unsent schedules not yet in terminal states. Never change a `SENT` notification to `CANCELLED`; if a change notification is needed, create a new notification.

SQL example:

~~~sql
UPDATE slack_notification_schedule
SET status = 'CANCELLED',
    cancel_reason = 'invoice_paid',
    updated_at = CURRENT_TIMESTAMP
WHERE business_type = 'INVOICE'
  AND business_id = :invoice_id
  AND notification_type = 'INVOICE_PAYMENT_REMINDER'
  AND status IN ('SCHEDULED', 'READY', 'RETRY_WAIT');
~~~

If scheduled sends reside on a broker outside the business database, do not assume the transaction above automatically cancels published messages. Persist a cancellation/tombstone event or have consumers check the latest state from the database before sending.

## 7. Using Business Versions to Detect Stale Schedules

Checking state alone is sometimes insufficient. An entity can transition through the same state multiple times.

Ticket example:

~~~text
OPEN (version 4)
  |
  +--> Create nearing-SLA reminder, expected_version = 4
  |
  +--> WAITING_FOR_CUSTOMER (version 5)
  |
  +--> OPEN (version 6)
~~~

If a worker only checks `state == OPEN`, the old schedule from version 4 could still be sent even though the ticket moved through another handling cycle.

Store `expected_version` or a reminder-specific generation counter. When relevant state changes, increment the version. The worker sends only if the current version still equals the schedule's version.

This pattern is especially useful for:

- Ticket time-based reminders.
- Per-billing-cycle payment reminders.
- Approval reminders tied to a request revision.
- Deployment notices tied to a release ID.
- Incident alerts tied to a specific incident opening.

Not every data change warrants cancelling schedules. Increment generation only when the change invalidates the notification or requires a new schedule.

SQL version-check example:

~~~sql
SELECT id, status, version
FROM invoice
WHERE id = :invoice_id;
~~~

If the version mismatches `expected_version`, the worker marks the job `CANCELLED` with reason `business_version_changed`, or `SUPERSEDED` if the system has a dedicated state for replaced schedules.

## 8. Separating Expiration Sweeps from Sending

A cleanup job can mark expired schedules so database status accurately reflects the lifecycle:

~~~sql
UPDATE slack_notification_schedule
SET status = 'EXPIRED',
    cancel_reason = 'schedule_expired',
    updated_at = CURRENT_TIMESTAMP
WHERE status IN ('SCHEDULED', 'READY', 'RETRY_WAIT')
  AND expires_at IS NOT NULL
  AND expires_at <= CURRENT_TIMESTAMP;
~~~

This job is useful for reporting and reducing stale rows. However, the sending worker must still check `expires_at` right before calling Slack. Never rely solely on a scheduled cleanup job, as cleanup can run late or be stopped.

Work can be divided into two queries:

- **Expiry sweeper**: marks unclaimed expired schedules.
- **Due worker**: claims due schedules, checks eligibility, and sends.

Do not let the expiry sweeper turn a job with a valid active lease into `EXPIRED` while a Slack request is in flight without explicit rules. For `CLAIMED` jobs, the worker must check expiry before initiating the HTTP request; once the request is sent, the message cannot be recalled from Slack merely by updating the database.

## 9. Claiming Jobs and Checking Eligibility Safely

With multiple workers, jobs must be claimed atomically. On PostgreSQL, `FOR UPDATE SKIP LOCKED` can be used:

~~~sql
WITH due AS (
    SELECT id
    FROM slack_notification_schedule
    WHERE status IN ('SCHEDULED', 'READY', 'RETRY_WAIT')
      AND scheduled_at <= CURRENT_TIMESTAMP
      AND available_at <= CURRENT_TIMESTAMP
      AND (
          expires_at IS NULL
          OR expires_at > CURRENT_TIMESTAMP
      )
      AND (
          lease_until IS NULL
          OR lease_until < CURRENT_TIMESTAMP
      )
    ORDER BY scheduled_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_notification_schedule job
SET status = 'CLAIMED',
    lease_owner = :worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '45 seconds',
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
FROM due
WHERE job.id = due.id
RETURNING job.*;
~~~

This is a PostgreSQL example; adjust syntax for your actual database.

After claiming:

1. Commit the short claim transaction.
2. Read the latest business state.
3. Evaluate expiry, version, recipient, and suppression rules.
4. If ineligible, update to `CANCELLED`, `EXPIRED`, or `SUPPRESSED`.
5. If eligible, build the payload and send to Slack.
6. Record `SENT` or retry timing based on the outcome.
7. Every result update must verify `lease_owner` so stale workers cannot overwrite newer state.

Do not hold row locks or database transactions open while waiting for a Slack HTTP response. Network requests can be slow; holding transactions open causes contention and increases deadlock risk.

If a worker dies while a job is `CLAIMED`, an expired lease only indicates the worker no longer holds processing ownership; it does not prove Slack did not receive the request. Recovery should move the job to a reconciliation state (e.g., `UNKNOWN`) if the request may have started. Only return it directly to `READY`/`RETRY_WAIT` when the system establishes with certainty that the worker never sent the request.

## 10. Re-Checking Right Before the HTTP Call

A race condition is possible: a worker reads `OPEN` state, then the ticket is closed, and then the worker sends the reminder. Narrow the window between checking and sending.

A sensible sequence:

~~~text
Claim job
   |
   v
Load current business snapshot
   |
   v
Evaluate expiry/state/version/recipient
   |
   +--> invalid --> CANCELLED / EXPIRED / SUPPRESSED
   |
   v
Build payload
   |
   v
Final eligibility check
   |
   v
Send Slack
   |
   v
Persist delivery result
~~~

The final check can confirm:

- The job still belongs to the processing worker.
- `expires_at` has not passed.
- The business version still matches.
- The notification has not been cancelled.
- The destination has not been disabled.
- No new state change alters the content.

It is impossible to provide an absolute guarantee that business state will not change right after the final check and before Slack receives the request. Slack is an external system and does not participate in the application's database transaction.

If business logic demands strict ordering, notifications can be serialized per `business_id` or governed by an aggregate generation/lease. Still, define how to handle state transitions occurring while an HTTP request is in flight.

Some options:

- Accept the very short race window and post a corrective reply if needed.
- Use an updatable initial message via `chat.update` when the app has permissions and has stored the message timestamp.
- Send a new notification describing current state if a stale notice went out.
- For high-sensitivity notices, require operator confirmation before dispatch.

Never hold database locks across HTTP calls just to try eliminating the race; doing so can stall the business system whenever Slack is slow.

## 11. Handling Expiration During Retries or Rate Limits

A job may be valid on its first send attempt yet expire before its retry attempt.

For example:

- Reminder has `expires_at = 10:15`.
- Slack returns 429 at 10:12 with `Retry-After: 300`.
- Earliest retry time is 10:17.

The job is no longer valid at 10:17. The worker must mark it `EXPIRED` and must not attempt sending after cooldown ends.

When scheduling a retry:

~~~java
public RetryDecision planRetry(
        Instant retryAt,
        Instant expiresAt
) {
    if (expiresAt != null && !retryAt.isBefore(expiresAt)) {
        return RetryDecision.expired("retry_after_expiry");
    }

    return RetryDecision.retryAt(retryAt);
}
~~~

`RetryDecision` is an application-defined data type. Compute `retryAt` from `Retry-After` if present; for other transient errors, use exponential backoff with jitter and an attempt limit.

Also check expiry when the worker actually re-claims the job. `available_at` may have arrived, yet `expires_at` may have elapsed while waiting.

Do not use one short TTL for all notifications. An incident alert may still need delivery after a few minutes, whereas an appointment reminder is only useful before the appointment. Expiration must match business purpose.

## 12. Skip Conditions and Suppression Policies

Not every unexpired job should be sent. Several conditions may require skipping:

| Condition | Example | Action |
|---|---|---|
| Business state changed | Invoice paid | `CANCELLED` |
| Entity deleted | Ticket no longer exists | `CANCELLED` |
| Stale version/generation | Reminder from a previous cycle | `CANCELLED` or `SUPERSEDED` |
| Equivalent notification already sent | Duplicate event or retry generated duplicate job | `SUPPRESSED` |
| Recipient disabled notification type | User opted out of optional notifications | `SUPPRESSED` |
| Quiet hours | Non-urgent reminder falls in silent hours | Defer or `SUPPRESSED` per policy |
| Maintenance window | Recurring notice for a service under maintenance | Batch or skip per rules |
| Channel disabled | Route disabled by an admin | `BLOCKED` pending configuration fix |
| Internal limit exceeded | Too many reminders in the same group | Batch or delay |
| No valid owner left | Owning team changed | Resolve new recipient or `BLOCKED` |

Distinguish deferral from skipping:

- Quiet hours can typically defer the schedule to the next valid window.
- Deduplication drops a duplicate because an equivalent notification was already sent.
- A paid invoice is a cancellation reason because the business condition no longer holds.
- An invalid destination is usually an actionable error, not an excuse to silently drop important notifications.

For mandatory notifications such as security incidents or critical alerts, do not apply opt-out or quiet hours when operational procedures require immediate delivery. Policies must classify by `notification_type` and severity.

## 13. Quiet Hours, Time Zones, and Recurring Schedules

If notifications can be deferred by local time, store the absolute timestamp as `Instant`/`TIMESTAMPTZ` while also storing the time zone ID if local calendar calculations are needed.

For example, a recipient in `Asia/Ho_Chi_Minh` wants reminders between 08:00–20:00:

- Event generated at 21:30.
- Non-urgent notification deferred to 08:00 the next day.
- `scheduled_at` stores the instant corresponding to 08:00 in the chosen time zone.
- `expires_at` still retains the business expiration; if 08:00 arrives and the reminder has expired, skip sending.

Do not store only `UTC+7` if schedules can apply to recipients across multiple regions. Use IANA Zone IDs such as `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, or `Europe/London` to compute local times and DST changes.

For recurring cron jobs, declare the time zone explicitly:

~~~java
@Scheduled(
    cron = "0 0 8 * * MON-FRI",
    zone = "Asia/Ho_Chi_Minh"
)
public void createDailyDigestSchedules() {
    // Create digest schedules for business days.
}
~~~

`@Scheduled` fits running a schedule-creation task or database poller. Do not create a separate `@Scheduled` method per notification because dynamic schedule counts can grow large, are hard to recover after restarts, and are hard to cancel when business state changes.

## 14. Implementing a Scheduling Worker in Spring Boot

A worker periodically polling the database is a straightforward approach once a durable schedule table exists:

~~~java
@Component
public class SlackNotificationScheduleWorker {
    private final ScheduleClaimer claimer;
    private final NotificationEligibilityPolicy eligibility;
    private final SlackDeliveryService delivery;
    private final ScheduleRepository schedules;
    private final Clock clock;

    public SlackNotificationScheduleWorker(
            ScheduleClaimer claimer,
            NotificationEligibilityPolicy eligibility,
            SlackDeliveryService delivery,
            ScheduleRepository schedules,
            Clock clock
    ) {
        this.claimer = claimer;
        this.eligibility = eligibility;
        this.delivery = delivery;
        this.schedules = schedules;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString =
        "${app.slack.scheduling.poll-interval:1000}")
    public void poll() {
        for (ScheduledNotification job : claimer.claimBatch(25)) {
            process(job);
        }
    }

    private void process(ScheduledNotification job) {
        NotificationEligibility decision =
            eligibility.evaluate(job);

        if (!decision.eligible()) {
            schedules.markSkipped(
                job.id(),
                job.leaseOwner(),
                decision.reason()
            );
            return;
        }

        SlackDeliveryResult result = delivery.send(job);

        schedules.markSent(
            job.id(),
            job.leaseOwner(),
            result.messageTs(),
            clock.instant()
        );
    }
}
~~~

`ScheduleClaimer`, `ScheduledNotification`, `ScheduleRepository`, `SlackDeliveryService`, `SlackDeliveryResult`, and `NotificationEligibility` are application-defined types. `markSkipped` must map the reason to a concrete status: `expired` to `EXPIRED`, state/version mismatch to `CANCELLED` or `SUPERSEDED`, duplicate to `SUPPRESSED`. The example illustrates the main flow; production implementations must add explicit handling for rate limits, transient errors, permission errors, ambiguous timeouts, and retries.

Enable scheduling:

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

Injecting `Clock` instead of scattering `Instant.now()` makes testing expiration and scheduled timing straightforward. A default bean can be provided:

~~~java
@Bean
Clock clock() {
    return Clock.systemUTC();
}
~~~

If multiple workers or pods are needed, use atomic claiming and leases. Never use a plain `@Scheduled` poller with an ordinary `SELECT`, as multiple instances can send the same job concurrently.

## 15. Choosing Between Spring Scheduler, Quartz, and Delayed-Delivery Queues

There are several ways to implement scheduling:

| Approach | Advantages | Limitations |
|---|---|---|
| Spring `@Scheduled` polling database | Simple, easy to integrate with outbox | Requires managing state, claiming, and leases yourself |
| Spring `TaskScheduler` | Flexible for in-JVM scheduling | In-memory schedules are not durable across restarts |
| Quartz JDBC `JobStore` | Durable schedules, triggers, and misfire policies | Requires managing schema, clustering, and job lifecycle |
| Queue supporting delayed delivery | Decoupled consumers, scales with broker | Must handle cancellation/state revalidation at consumers |
| Database outbox + worker | Centralized business state, retries, and auditing | Requires designing poller and cleanup |

Choose based on requirements:

- If the notification is part of a business transaction, a schedule/outbox table usually fits best because it can be written in the same transaction.
- If complex crons, misfire policies, or many triggers are needed, Quartz may fit.
- If infrastructure already has a broker supporting delayed delivery, jobs with a delivery timestamp can be published, though consumers must still validate business state upon receipt.
- Never use in-memory schedules as the sole source of truth for reminders that must survive restarts.

Regardless of the tool chosen, the latest business data still decides whether to send. A trigger firing on time does not guarantee the notification remains valid.

## 16. Handling Race Conditions Between Cancellation and Sending Workers

A scenario to watch closely:

1. Worker claims the reminder.
2. Worker verifies the invoice is still `UNPAID`.
3. User pays the invoice.
4. Business transaction cancels the reminder.
5. Worker sends to Slack.

Once the worker has claimed and is executing the HTTP call, updating `CANCELLED` in the database cannot recall a request already sent to Slack.

Risk can be reduced by:

- Checking business state close to send time.
- Using `expected_version` to detect modified data.
- Verifying lease ownership before sending.
- Serializing processing by business ID when ordering is critical.
- Keeping the interval from final check to HTTP call short.
- Using message updates or corrective replies if stale information was already sent.

A generation counter can be used:

~~~sql
UPDATE invoice
SET status = 'PAID',
    notification_generation = notification_generation + 1
WHERE id = :invoice_id;
~~~

Old schedules retain the generation from creation time. Workers send only if the generation still matches. Whenever state changes, generation increments and all prior schedules become stale.

This is a stale-schedule detection mechanism; it cannot strictly stop a request that began before the state-changing transaction. If business rules require stronger guarantees, design per-aggregate serialization and define a compensation policy when state changes mid-send.

## 17. Retries and Expiration Must Work Together

A notification may encounter rate limits or network errors. Retrying is valid only if the notification remains in force.

For example:

- Reminder has `expires_at = 10:15`.
- Slack returns 429 at 10:12 with `Retry-After: 300`.
- Earliest retry time is 10:17.

The job is no longer valid at 10:17. The worker must mark it `EXPIRED` and not attempt sending after cooldown ends.

When scheduling a retry:

~~~java
public RetryDecision planRetry(
        Instant retryAt,
        Instant expiresAt
) {
    if (expiresAt != null && !retryAt.isBefore(expiresAt)) {
        return RetryDecision.expired("retry_after_expiry");
    }

    return RetryDecision.retryAt(retryAt);
}
~~~

`RetryDecision` is an application-defined data type. Compute `retryAt` from `Retry-After` if present; for other transient errors, use exponential backoff with jitter and an attempt limit.

Also check expiry when the worker actually re-claims the job. `available_at` may have arrived, yet `expires_at` may have elapsed while waiting.

Do not use one short TTL for all notifications. An incident alert may still need delivery after a few minutes, whereas an appointment reminder is only useful before the appointment. Expiration must match business purpose.

## 18. Recording Skip Reasons and Observability

Skipping a send is an intentional outcome, not a vanished job. Persist the reason so operators can distinguish valid notification suppression from system failures.

A set of reason codes might include:

| Reason code | Meaning |
|---|---|
| `expired` | Past `expires_at` |
| `business_state_changed` | Current state no longer matches |
| `business_version_changed` | Schedule belongs to an older version |
| `business_record_missing` | Business entity no longer exists |
| `duplicate_notification` | Equivalent delivery already exists |
| `recipient_opted_out` | Recipient does not want this notification type |
| `quiet_hours_deferred` | Deferred due to quiet hours |
| `maintenance_suppressed` | Suppressed during maintenance window |
| `destination_disabled` | Target destination is disabled |
| `retry_would_exceed_expiry` | Retrying would exceed validity expiration |

Suggested metrics:

- `slack_notification_scheduled_total`
- `slack_notification_sent_total`
- `slack_notification_cancelled_total`
- `slack_notification_expired_total`
- `slack_notification_suppressed_total`
- `slack_notification_retry_total`
- `slack_notification_stale_state_total`
- `slack_notification_oldest_due_age_seconds`

Logs should include `notification_id`, `event_id`, `business_type`, `business_id` or sanitized reference, `notification_type`, `reason_code`, `workspace_id`, `destination_key`, and correlation ID.

Do not log bot tokens, webhook URLs, Signing Secrets, or unnecessary personal data. If `business_id` can identify a customer or contains sensitive data, use a hashed reference or truncated value compliant with logging policies.

## 19. Testing Expiration and State Changes

Use a fixed `Clock` in unit tests to verify exact time boundaries.

Example:

~~~java
@Test
void expiredNotificationMustBeSkipped() {
    Instant now = Instant.parse("2026-12-13T03:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);

    ScheduledNotification job = new ScheduledNotification(
        "ntf-100",
        Instant.parse("2026-12-13T02:00:00Z"),
        Instant.parse("2026-12-13T02:59:59Z"),
        "UNPAID",
        7L
    );

    NotificationEligibilityPolicy policy =
        new NotificationEligibilityPolicy(clock, businessReader);

    NotificationEligibility result = policy.evaluate(job);

    assertThat(result.eligible()).isFalse();
    assertThat(result.reason()).isEqualTo("expired");
}
~~~

Cases to test:

| Test case | Input State | Expected Result |
|---|---|---|
| Not yet due | `now < scheduled_at` | Not claimed for sending |
| Exactly on time | `now == scheduled_at` | Eligible to process if still valid |
| Expired | `now == expires_at` | `EXPIRED` |
| Invoice paid | Expected `UNPAID`, current `PAID` | `CANCELLED` |
| Ticket version changed | Expected version differs from current | `CANCELLED` or `SUPERSEDED` |
| Incident resolved | `OPEN` alert job, current `RESOLVED` | Skip stale alert |
| Duplicate notification | Equivalent delivery already sent | `SUPPRESSED` |
| Quiet hours | Non-urgent reminder falls in restricted window | Deferred or suppressed per policy |
| Retry after expiry | `retryAt >= expires_at` | `EXPIRED` |
| Destination disabled | Route no longer active | `BLOCKED` |
| Worker restart | Unexpired job in database | Resumes processing after re-claim |
| Concurrent cancellation | State transition occurs while job is claimed | Check version/lease and apply race policy |

Beyond unit tests, integration tests with a real database or Testcontainers are needed to verify:

- Two workers cannot claim the same schedule.
- Business transaction and cancellation commit or roll back together.
- Expired leases are recovered.
- Cleanup does not erroneously cancel in-flight sending jobs.
- Retries never exceed `expires_at`.
- `SENT` jobs are not resent.
- `CANCELLED`, `EXPIRED`, and `SUPPRESSED` reasons are persisted accurately.

Mock the Slack sender in most tests. Use a test Slack workspace only when verifying actual payloads and transport.

## 20. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Checking only `scheduled_at` | Sends reminders even after business state changed | Check state and version before sending |
| Missing `expires_at` | Worker restart can send notifications far too late | Set validity expiration per notification type |
| Relying solely on cleanup job | Delayed cleanup allows sending expired jobs | Check expiry inside due worker |
| Not cancelling schedules on state transition | Stale reminders remain queued | Cancel pending schedules in the same transaction |
| Checking state without checking version | Schedules from an older cycle can still send | Use version or generation |
| Retrying regardless of expiry | Stale notifications delivered after wait period | Compare `retryAt` against `expires_at` |
| Using individual `@Scheduled` per notification | Hard to manage and not durable across restarts | Persist schedules in DB/Quartz/durable queue |
| Dropping jobs without saving reason | Impossible to explain why a message is missing | Persist state and reason code |
| Holding transaction while calling Slack | Database locks held across network latency | Short claim transaction, send externally |
| Assuming cancellation recalls in-flight requests | Message can still reach Slack after cancel | Final check and compensation policy |
| One quiet-hours rule for all alerts | Critical alerts can be wrongly delayed | Policy per notification type/severity |

## 21. Pre-Release Checklist for Scheduled Sends

- [ ] Each schedule has a stable, unique `notification_id`.
- [ ] Business-appropriate `scheduled_at` and `expires_at` are set.
- [ ] Exact expiration boundary is defined, e.g., `now >= expires_at`.
- [ ] `business_type` and `business_id` exist to read the latest state.
- [ ] `expected_state` or `expected_version` is stored where needed.
- [ ] State transitions cancel or supersede unsent schedules.
- [ ] Workers check eligibility before sending.
- [ ] Expired jobs are never retried.
- [ ] Rate limits and `Retry-After` are evaluated alongside expiry.
- [ ] Quiet hours and suppression policies include exceptions for urgent alerts.
- [ ] Schedules persist durably across restarts.
- [ ] Job claiming is safe under multiple concurrent workers.
- [ ] Cancellation-vs-send races have an explicit policy.
- [ ] `CANCELLED`, `EXPIRED`, and `SUPPRESSED` reasons are recorded.
- [ ] No credentials are stored in payloads.
- [ ] Unit tests with a fixed `Clock` and concurrency integration tests exist.

## 22. Implementation Principles

A scheduled time tells you only when a notification may be processed; it does not prove the notification is still valid. Before calling Slack, the worker must confirm it has not expired, the business entity still exists, state/version still align, recipient and destination remain valid, and no suppression rule applies.

When business state changes, cancel or supersede unsent schedules in the same transaction when possible. Use `expected_version` or generation to identify stale schedules; check expiry both at claim time and before retrying. Record clear skip reasons so operations can trace outcomes.

An HTTP request already en route to Slack cannot be recalled simply by changing database state. Therefore, narrow the race window, serialize per aggregate when needed, and provide a way to post corrections if a stale notice was sent. This design keeps reminders and alerts timely, state-accurate, and free of noise when business data changes.

## 23. Official References

- [Spring Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring TaskScheduler](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-task-scheduler)
- [Spring Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
