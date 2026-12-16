# Checking Useful Lifetime Before Every Retry

A Slack notification can remain sitting in a queue after its content has gone stale or the underlying event has been resolved. If a worker relies solely on retry counts without checking the useful lifetime, the system can send a payment-failure alert after the transaction has completed, report an outage after the service has recovered, or remind an on-call engineer about a cancelled request. Successfully delivering an expired notification is still a bad delivery.

For `SUPPORT_NOTIFICATION_SLACK`, every notification type needs an explicit expiration policy. Workers must check the useful lifetime before the initial send and before every retry, accounting for rate-limit wait durations and queue latency. If the next attempt no longer fits within the useful window, finish the delivery as `EXPIRED` or route to reconciliation if the prior attempt had an ambiguous outcome. Never reset the deadline from scratch on each retry.

## 1. What is a useful lifetime?

The useful lifetime (delivery deadline or `useful-until`) is the point in time after which the application should not initiate a new send attempt because the information can no longer help recipients make timely decisions or take action. This is an application policy; Slack does not know the business lifetime of each alert and will not expire a request just because an outbox record is old.

Examples:

| Notification | Why can it lose value? | Applicable expiration policy |
|---|---|---|
| Short-lived verification code or action link | Once the code expires, the recipient cannot use it | Expire at the code's expiration timestamp |
| Pending transaction alert | Transaction already completed, was cancelled, or changed state | Expire per processing SLA or when state no longer requires alerting |
| Open incident alert | Service has recovered or incident was closed | Expire per incident state; optionally supersede with recovery notification |
| On-call acknowledgement reminder | Someone already acknowledged or the shift ended | Expire at response SLA or end of shift |
| Periodic report | Reporting period passed and newer data exists | Expire per reporting period or superseded by newer version |

There is no single default TTL suited to every notification. A P1 alert may stay useful longer than a short-lived transaction notice; a security alert may need retention for investigation even if the event is old. Policies must be driven by business purpose and lifecycle, not merely the Slack API type.

## 2. Distinguishing deadline, TTL, timeout, and retry count

These limits solve different problems:

| Concept | Question answered | Example |
|---|---|---|
| Useful-until / expires-at | After what time should we stop initiating new sends? | Alert must reach Slack before business relevance expires |
| TTL | How long is a data item or notification kept in the system? | Outbox records retained 30 days for auditing |
| Request timeout | How long can a single Slack call wait for a response? | HTTP client waits at most 8 seconds |
| Max attempts | How many times can a delivery be tried at most? | Up to 5 attempts |
| Backoff | How do wait intervals grow between attempts? | 1 second, 2 seconds, 4 seconds, then capped |
| Retry-After | How long does Slack require waiting after rate limit? | HTTP 429 with seconds to wait |

Max attempts do not replace a deadline. A notification may have been tried only twice yet already lost value due to queue congestion. Conversely, a notification with a long deadline still needs an attempt cap to prevent infinite load when credentials or destinations are misconfigured.

Storage TTL is not the same as send deadline either. You can keep `EXPIRED` records in the database for a while for investigation, even though workers must stop sending them. Do not delete expired records immediately if auditing, backlog measurement, or delay root-cause analysis is needed.

## 3. Computing the deadline from event time, not each retry

The deadline should be calculated once when the notification is created and stored in the outbox. For instance, if an alert is useful for 15 minutes from when the event occurred, calculate:

~~~text
useful_until = event_occurred_at + 15 minutes
~~~

Do not recalculate it as:

~~~text
useful_until = retry_time + 15 minutes
~~~

Resetting the deadline on every retry allows an old alert to keep getting sent hours or days later simply because a worker kept retrying. The deadline must be anchored to the original event or business policy, not the worker's execution schedule.

Persist at minimum:

| Field | Meaning |
|---|---|
| `event_occurred_at` | Time the business event actually occurred |
| `created_at` | Time the application created the notification/outbox record |
| `useful_until` | Latest time the notification is permitted to be sent per policy |
| `next_attempt_at` | Earliest time a worker is allowed to retry |
| `attempt_count` | Number of send requests actually initiated |
| `last_attempt_at` | Start time of the most recent attempt |
| `status` | Current delivery status |

For late-arriving events from another system, compute the deadline from a trustworthy `event_occurred_at`. If only `created_at` is used, an event delayed 20 minutes upstream could be granted a brand-new full TTL despite already being stale before reaching the application. If upstream does not provide a reliable event timestamp, document an explicit fallback policy rather than assuming receipt time equals occurrence time.

## 4. Checking the deadline at multiple points in the worker

Checking the deadline only when a worker pulls the record from the database is insufficient. Between claim and send, queue delays, thread scheduling, rate limits, or concurrent business state updates can intervene.

Workers should check at least at these points:

1. **When selecting records:** exclude already-expired notifications from normal send batches.
2. **After claiming:** re-check because the record may have waited or its state changed.
3. **Immediately before calling Slack:** re-check after fetching tokens, resolving destinations, and building the payload.
4. **After failure and before scheduling a retry:** verify whether the next retry still falls within the useful window.
5. **When workers resume after restart:** do not trust stale `RETRY_WAIT` states if `useful_until` has already passed.

~~~mermaid
flowchart TD
    A[Claim pending delivery] --> B{Still within deadline?}
    B -->|No| X[Mark EXPIRED]
    B -->|Yes| C[Resolve installation, token, and destination]
    C --> D[Re-check deadline]
    D -->|Insufficient time| X
    D -->|Sufficient time| E[Call Slack]
    E --> F{Outcome}
    F -->|Success| G[Mark SENT]
    F -->|Permanent failure| H[Mark FAILED]
    F -->|429 / transient error| I[Compute retry time]
    I --> J{Retry still before deadline?}
    J -->|No| K[Mark EXPIRED or UNKNOWN]
    J -->|Yes| L[Schedule RETRY_WAIT]
~~~

The final check must sit right at the API-call boundary. If a worker fetched a token or built a payload and then stalled in a queue for several minutes, it must not fire simply because the first check passed.

## 5. Combining deadlines with `Retry-After` and backoff

When Slack returns HTTP 429, the `Retry-After` header specifies the minimum time to wait before the next call. The worker must honor that wait even if internal backoff is shorter.

The retry timestamp can be computed as:

~~~text
retry_at = max(
    now + exponential_backoff_with_jitter,
    now + retry_after
)
~~~

After calculating `retry_at`, compare it with `useful_until`. If the retry timestamp plus the minimum time needed to execute a request exceeds the deadline, do not schedule an attempt that is certain to arrive too late. Transition the delivery to `EXPIRED` if the prior attempt was explicitly rejected; if the prior attempt timed out and Slack may have created the message, keep `UNKNOWN` or `UNKNOWN_EXPIRED` for reconciliation.

Examples:

| Current time | Useful-until | Retry-After | Outcome |
|---|---|---|---|
| 10:00:00 | 10:10:00 | 5 seconds | Can retry after wait if request budget remains |
| 10:08:00 | 10:10:00 | 30 seconds | Retry expected at 10:08:30; verify sufficient time remains to send |
| 10:09:50 | 10:10:00 | 30 seconds | Retry exceeds useful window; mark expired if prior attempt was explicitly rejected |
| 10:10:01 | 10:10:00 | 0 seconds | Do not start a new send attempt |

Never shorten `Retry-After` to squeeze in a send before the deadline. If Slack asks to wait longer than the remaining useful lifetime, let the notification expire or switch to an alternative channel permitted by business rules.

## 6. Example deadline policy in Java

Inject a `Clock` to test time consistently and keep unit tests independent of the system wall clock. The example below defines the latest moment a request may begin, maximum attempts, and the minimum remaining time needed to perform a request.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public class DeliveryDeadlinePolicy {
    public enum Decision {
        SEND,
        EXPIRED,
        MAX_ATTEMPTS_REACHED,
        INSUFFICIENT_TIME
    }

    private final Clock clock;

    public DeliveryDeadlinePolicy(Clock clock) {
        this.clock = clock;
    }

    public Decision beforeAttempt(
        Instant usefulUntil,
        int attempts,
        int maxAttempts,
        Duration minimumAttemptBudget
    ) {
        if (attempts >= maxAttempts) {
            return Decision.MAX_ATTEMPTS_REACHED;
        }

        Instant now = clock.instant();
        if (!now.isBefore(usefulUntil)) {
            return Decision.EXPIRED;
        }

        Duration remaining = Duration.between(now, usefulUntil);
        if (remaining.compareTo(minimumAttemptBudget) < 0) {
            return Decision.INSUFFICIENT_TIME;
        }

        return Decision.SEND;
    }
}
~~~

`minimumAttemptBudget` should reflect the timeout or minimum time the application needs to devote to a single request. This is an application policy, not an SLA guaranteed by Slack. If the deadline merely marks the latest instant a request may begin, a small budget can suffice; if Slack must accept before that mark, reserve enough safety margin for network timeouts and response handling.

Example usage in a worker:

~~~java
public void deliver(NotificationOutbox item) {
    DeliveryDeadlinePolicy.Decision decision = deadlinePolicy.beforeAttempt(
        item.getUsefulUntil(),
        item.getAttemptCount(),
        item.getMaxAttempts(),
        Duration.ofSeconds(8)
    );

    if (decision != DeliveryDeadlinePolicy.Decision.SEND) {
        results.finishWithoutSending(item, decision.name());
        return;
    }

    // Re-check business/superseded state and destination.
    // Only then call Slack; request timeout should not exceed remaining budget.
    slackSender.send(item);
}
~~~

This example is a design skeleton; `finishWithoutSending` must distinguish expiration from attempt exhaustion. Do not increment `attempt_count` merely when claiming or checking the deadline; increment only when actually initiating a send request. If the business deadline changes, update it transactionally and re-check before calling Slack.

## 7. Persisting deadlines and filtering outboxes in the database

Outbox records should store expiration as absolute timestamps, such as `TIMESTAMP WITH TIME ZONE` or the database equivalent. Store and compare in UTC; never store a worker host's local wall-clock time as a deadline.

Example column definitions:

~~~sql
ALTER TABLE notification_outbox
    ADD COLUMN event_occurred_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN useful_until TIMESTAMP WITH TIME ZONE,
    ADD COLUMN last_attempt_at TIMESTAMP WITH TIME ZONE;
~~~

The claim query can filter out expired records:

~~~sql
SELECT *
FROM notification_outbox
WHERE status IN ('PENDING', 'RETRY_WAIT')
  AND next_attempt_at <= CURRENT_TIMESTAMP
  AND useful_until > CURRENT_TIMESTAMP
ORDER BY next_attempt_at, created_at
FOR UPDATE SKIP LOCKED;
~~~

Locking syntax depends on the database; `SKIP LOCKED` is just one example for engines supporting it. A separate sweep process is needed to find expired `PENDING`/`RETRY_WAIT` records and transition them to `EXPIRED`. Do not merely exclude them from queries, because without updating their state, backlog metrics and operational reports will keep showing those records as if they are still waiting.

After claiming, commit the short transaction before calling Slack. Before making the network call, re-read the state or use a version/lease check so the worker does not send a record already marked `EXPIRED` or `SUPERSEDED` by another flow.

## 8. Handling superseded notifications or closed events

Time-based deadlines are one layer of protection; business state can render a notification obsolete even sooner. For example, a "service is degraded" alert is created at 10:00, and the service recovers at 10:02. By 10:05, the old alert has not passed its 15-minute TTL, yet it is no longer accurate for the current state.

Support `SUPERSEDED` or `CANCELLED` states for notifications replaced or cancelled:

- When an incident closes, mark unsent notifications appropriately or emit a dedicated recovery notification.
- When a newer report replaces an older one, mark the older one `SUPERSEDED`.
- When a transaction is cancelled, cancel unsent reminders for that transaction.
- When someone acknowledges an alert, cancel "unassigned" reminders if that message is no longer accurate.

Before sending, the worker can check the aggregate's current state or a saved version number. If the content was generated from an old snapshot, do not send it after the aggregate has moved to a newer state. For events that must be kept for audit, do not delete the event; send an appropriate summary notification or keep it in the audit log without emitting stale real-time alerts.

## 9. When expired after a previous attempt with an unknown outcome

Not every expired notification can be definitively marked `EXPIRED`. If the worker never started a request, or the final attempt received an explicit rejection, marking `EXPIRED` is safe because no message was accepted in that attempt.

If the final attempt timed out after Slack may have created the message, the real state remains unknown. Passing the deadline only means no new send attempt may start; it does not prove no message appeared.

| State before expiration | Action when deadline passes |
|---|---|
| `PENDING`, never sent | `EXPIRED` |
| `RETRY_WAIT` after HTTP 429 or explicit rejection | `EXPIRED` |
| Exceeded max attempts with explicit rejection | `FAILED` or `EXPIRED` per policy |
| `UNKNOWN` after timeout Slack may have processed | `UNKNOWN_EXPIRED` or `RECONCILIATION_REQUIRED` |
| Already received success response | `SENT`, even if response was observed after the deadline; record latency for investigation |

If using the Web API and the response provides `channel`/`ts`, persist the message reference upon success. With Incoming Webhooks, standard responses only indicate Slack accepted the request and do not return a message timestamp; never fabricate a fake `ts` to mark the message. If reconciliation is needed, use a correlation ID and appropriate read permissions, or route ambiguous cases to an operational workflow.

## 10. Deadlines and request timeouts

Do not set an HTTP timeout longer than the entire remaining useful lifetime. Before sending, calculate remaining time and cap the request timeout within the policy-allowed budget. This prevents a worker from holding a thread too long for a nearly expired alert.

However, a client-side timeout does not reliably cancel the operation on Slack's side. If the client times out, Slack may still have received and created the message. Therefore:

- Short timeouts free resources quickly, but can increase `UNKNOWN` outcomes.
- Deadlines block new send attempts once a notification loses value, but cannot recall a request already sent.
- If a success response arrives later, record the outcome per the response; do not send another message just because time elapsed.
- If no response arrives, apply the `UNKNOWN` and reconciliation policy; never treat a timeout as definite proof Slack never received the request.

For a requirement that "Slack must accept before time T", leave a safety margin before T to start the request. You cannot guarantee Slack's processing time simply by setting `useful_until = T` and initiating the request right on that boundary.

## 11. Clocks, time zones, and clock skew

Deadlines must be compared consistently across instances and the database:

- Store absolute timestamps in UTC/`Instant`, never local time strings without offsets.
- Synchronize host clocks with NTP or an equivalent mechanism.
- Inject `Clock` in Java for testing and controlling current time.
- Use a monotonic clock for measuring durations or timeouts within a single process if needed; never persist monotonic timestamps to the database since they are meaningless across processes/restarts.
- When claiming via database time while performing final checks via app time, monitor clock skew and pick one authoritative time source for the policy.

Never add TTL to the worker execution time if the event occurred earlier. Likewise, never use the recipient's time zone to decide technical deadlines; time zones should only govern how times are formatted inside the message.

## 12. Observing expired notifications

Expired notifications are a delivery outcome that must be measured, not omitted from reports as if they never existed. Useful metrics include:

| Metric | Meaning |
|---|---|
| `notification_expired_total` | Notifications that expired before being sent |
| `notification_superseded_total` | Notifications replaced by a newer state |
| `notification_deadline_remaining_at_attempt` | Remaining time when starting a request |
| `notification_queue_age` | Age of notification when claimed by worker |
| `notification_retry_after_beyond_deadline_total` | Times `Retry-After` pushed the next attempt outside the useful window |
| `notification_unknown_expired_total` | Notifications expiring after an attempt with an unknown outcome |
| `notification_late_success_total` | Success responses received past the useful mark on the app clock |

Logs should include notification ID, event ID, destination key, event occurred time, `useful-until`, attempt count, next attempt time, and normalized outcome. Never log tokens, webhook URLs, or payloads containing sensitive data. Dashboards should distinguish `EXPIRED` from `FAILED`: `EXPIRED` may represent correct policy behavior, whereas `FAILED` typically indicates an error prevented delivery.

If expiration rates rise, investigate queue backlog, worker concurrency, Slack rate limits, timeouts, and chosen TTLs. Do not simply extend deadlines to make metrics look prettier; verify the notification remains genuinely useful after the longer interval before changing policy.

## 13. Testing deadlines and retries

Use `Clock.fixed` or a controllable fake clock for deterministic time tests; never use `Thread.sleep` to wait out real deadlines.

Scenarios to test:

1. **Sufficient time remaining:** `PENDING` notification is sent when `useful-until` is well ahead.
2. **Already expired before first attempt:** worker marks `EXPIRED` and does not call Slack.
3. **Expired after claim:** worker re-checks and does not send.
4. **Expired while resolving destination:** final check before network call prevents stale request from firing.
5. **Retry before deadline:** transient error schedules `next-attempt-at` inside the useful window.
6. **`Retry-After` exceeds deadline:** no new attempt is scheduled; marks `EXPIRED` if prior attempt was explicitly rejected.
7. **Backoff exceeds deadline:** stops retrying even when attempt count has not hit its cap.
8. **Queue backlog:** delayed worker skips or supersedes stale notifications.
9. **Late-arriving event:** deadline is calculated from event occurred time per policy, not reset at receipt time.
10. **Aggregate changed state:** old notification is marked `SUPERSEDED` or `CANCELLED` before sending.
11. **Timeout with unknown outcome:** passing deadline transitions to `UNKNOWN_EXPIRED`/reconciliation rather than asserting no message was created.
12. **Request in-flight:** client timeout does not make the worker immediately resend or assume Slack cancelled the request.
13. **Clock boundary:** at exactly `useful_until`, decision refuses to start a new request.
14. **Max attempts:** exhausting attempts is handled separately from hitting the deadline.
15. **Clock skew:** instances and database compare timestamps using a consistent source.

A unit test for the policy can verify:

~~~java
@Test
void doesNotStartAttemptAtOrAfterDeadline() {
    Instant deadline = Instant.parse("2026-12-13T10:00:00Z");
    Clock clock = Clock.fixed(deadline, ZoneOffset.UTC);
    DeliveryDeadlinePolicy policy = new DeliveryDeadlinePolicy(clock);

    var decision = policy.beforeAttempt(
        deadline,
        0,
        5,
        Duration.ofSeconds(2)
    );

    assertEquals(DeliveryDeadlinePolicy.Decision.EXPIRED, decision);
}
~~~

This test verifies the boundary condition: when `now` equals `useful-until`, no new request is started. Separate tests should verify `Retry-After`, max attempts, and `UNKNOWN` state handling.

## 14. Pre-retry checklist

- Does the notification have `useful_until` computed from the original event or business policy?
- Is the deadline protected from accidentally resetting on each retry?
- Does the worker check the deadline at claim, post-claim, and right before the network call?
- Does aggregate state indicate the notification was cancelled or superseded?
- Are remaining attempts within limits and is there enough time left to execute the request?
- Was `Retry-After` honored, and is `next_attempt_at` still before the deadline?
- If the retry would exceed the deadline, was the prior outcome an explicit rejection or `UNKNOWN`?
- If `UNKNOWN`, does the system preserve a reconciliation state instead of assuming Slack never created the message?
- Does the request timeout fit within the remaining time?
- Are `EXPIRED`/`UNKNOWN_EXPIRED` records persisted for measurement and auditing?
- Do metrics and logs distinguish expired, failed, superseded, and late success outcomes?

Checking the useful lifetime before every retry prevents the system from emitting stale alerts, honors rate limits, and focuses resources on notifications that still matter. Compute the deadline once from event time, persist it with the outbox record, re-check right before calling Slack, and do not retry if the new wait pushes past the useful window. When the prior attempt had an ambiguous outcome, expiration only blocks further attempts; it does not prove Slack never created the message. Clearly separating these states enables Java/Spring to deliver timely notifications without creating noise.
