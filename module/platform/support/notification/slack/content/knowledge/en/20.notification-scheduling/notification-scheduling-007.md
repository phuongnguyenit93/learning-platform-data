# Rescheduling via Cancel-and-Recreate and Handling Mid-Step Failures

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can use the Slack Web API to schedule a notification for future delivery. When a user changes the send time, Slack does not provide a direct in-place update operation to modify `post_at` on a scheduled message. The standard workflow is to cancel the old schedule using `chat.deleteScheduledMessage`, then create a new schedule using `chat.scheduleMessage`.

These two calls are two independent operations on Slack. They do not share a transaction with the application's database and cannot be atomically rolled back. If cancellation succeeds but creating the new schedule fails, the notification will be left with no old schedule. If the new schedule is created first and deleting the old one fails, two schedules may exist and recipients may receive duplicate notifications. Therefore, rescheduling requires a workflow with explicit states, concurrency locking, reconciliation, and recovery policies.

## Slack Scheduled Messages and Related APIs

The Slack Web API provides the primary operations:

| API | Purpose | Data to Persist |
| --- | --- | --- |
| `chat.scheduleMessage` | Create a message to be sent by Slack at `post_at` | `scheduled_message_id`, `channel_id`, `post_at`, and notification content/version |
| `chat.deleteScheduledMessage` | Cancel an already-created scheduled message | `scheduled_message_id` together with `channel_id` |
| `chat.scheduledMessages.list` | List created schedules for inspection or reconciliation | ID, channel, posting time, and message metadata returned by Slack |

`post_at` is a Unix timestamp in seconds. In Java, convert from `Instant` via `instant.getEpochSecond()`; do not pass epoch milliseconds. The API requires a valid channel ID and a token with appropriate sending permissions, typically a bot token with the `chat:write` scope. The bot/installation must also have access to the target conversation.

Slack returns `scheduled_message_id` when schedule creation succeeds. This is the ID required to cancel the schedule; do not substitute the `post_at` timestamp, a regular message's `ts`, or a channel ID. A schedule whose time has arrived and has been posted as a regular message is no longer a cancellable scheduled message. Therefore, before rescheduling, verify that the old schedule still appears in the list and has not been dispatched by Slack.

## Why Is Rescheduling a Two-Step Process?

An existing scheduled message has its own ID. The `post_at` timestamp is bound to that schedule record. When a user changes the time, the application must manage a new schedule and terminate the old one:

```text
Current schedule: scheduled_message_id = SCHED-OLD
                  |
                  v
             Reschedule request
                  |
                  v
       Cancel SCHED-OLD via chat.deleteScheduledMessage
                  |
           succeeded?
             /       \
           Yes       No / unclear
           |               |
           v               v
   Create new schedule   Reconcile old state
   chat.scheduleMessage    |
           |               v
           v         Pending handling / recovery
    Save new schedule ID
```

Slack does not provide a transaction spanning both APIs. A Java/Spring database transaction also cannot roll back operations already executed on Slack. Pay attention to state between the two steps and design workers so they can resume after a process stops.

## Choosing the Order of Cancellation vs. Creation

There are two strategies, each carrying a different type of risk:

| Strategy | Advantage | Risk |
| --- | --- | --- |
| Cancel old schedule first, create new schedule second | Reduces likelihood of two schedules existing concurrently and sending duplicates | If creating the new schedule fails after cancellation, the notification has no schedule left |
| Create new schedule first, cancel old schedule second | Preserves one schedule if creation succeeds and cancelling the old one fails | Two schedules can coexist; the old schedule may dispatch before being cancelled |

For operational alerts where duplicate notifications cause significant noise, **cancel first then create** is usually chosen, paired with a recovery state if creation fails. For notifications where missing a delivery carries very high risk and brief duplicates are tolerable, creating first then cancelling second can be considered, provided there is a deadline, reconciliation, and duplicate-cleanup mechanism.

Neither order eliminates the failure window completely. Base the decision on the consequence of a missed notification versus a duplicate send. Document that policy per notification type rather than applying one rule blindly to every route.

## State Model for Reschedule Requests

Manage a reschedule operation separately from the scheduled message's own status. Example:

| State | Meaning |
| --- | --- |
| `SCHEDULED` | Slack confirmed the current schedule and the application saved its ID |
| `RESCHEDULE_REQUESTED` | Time-change request received, waiting for worker processing |
| `CANCEL_PENDING` | Worker is preparing to cancel the old schedule |
| `CANCELLED` | Slack confirmed the old schedule was cancelled |
| `CREATE_PENDING` | Old schedule cancelled, waiting to create the new schedule |
| `RESCHEDULED` | Slack confirmed the new schedule; new ID and `post_at` saved |
| `CANCEL_OUTCOME_UNKNOWN` | Cancel request timed out or response lost; unclear if old schedule still exists |
| `CREATE_OUTCOME_UNKNOWN` | Create request timed out; unclear whether Slack created the new schedule |
| `RESCHEDULE_FAILED` | Could not complete rescheduling per policy; requires retry or operator action |
| `EXPIRED` | Desired time has passed or no longer meets eligibility to schedule |

Typical state flow:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> RESCHEDULE_REQUESTED
    RESCHEDULE_REQUESTED --> CANCEL_PENDING
    CANCEL_PENDING --> CANCELLED: Slack confirms cancellation
    CANCEL_PENDING --> CANCEL_OUTCOME_UNKNOWN: Timeout / lost response
    CANCEL_PENDING --> RESCHEDULE_FAILED: Permanent error
    CANCEL_OUTCOME_UNKNOWN --> CANCELLED: Reconciliation shows already cancelled
    CANCEL_OUTCOME_UNKNOWN --> CANCEL_PENDING: Old schedule still present, controlled retry
    CANCELLED --> CREATE_PENDING
    CREATE_PENDING --> RESCHEDULED: Slack returns new schedule ID
    CREATE_PENDING --> CREATE_OUTCOME_UNKNOWN: Timeout / lost response
    CREATE_PENDING --> RESCHEDULE_FAILED: Permanent error
    CREATE_OUTCOME_UNKNOWN --> RESCHEDULED: Reconciliation finds new schedule
    CREATE_OUTCOME_UNKNOWN --> CREATE_PENDING: Confirmed not created, retry
```

These states are internal conventions, not Slack API values. State names may be simplified, but you must clearly distinguish confirmed requests, requests with undetermined outcomes, and recoverable failures.

## Persisting Schedule Data and Operation History

A schedule record should store the current scheduled message ID, expected timestamp, and content version. A separate reschedule operation table tracks the reschedule intent and two-step progress.

Example data structure:

| Field | Meaning |
| --- | --- |
| `schedule_id` | Internal business schedule ID |
| `team_id`, `channel_id` | Workspace and conversation receiving the notification |
| `slack_scheduled_message_id` | Current schedule ID returned by Slack |
| `scheduled_at` | Current send time, stored as `Instant`/timestamp |
| `desired_scheduled_at` | New time requested by the user |
| `schedule_revision` | Revision incremented on each reschedule |
| `status` | Schedule or reschedule operation status |
| `payload_version`, `payload` | Version and content to send |
| `operation_id` | Unique ID of the reschedule request |
| `attempt_count`, `next_attempt_at` | Retry information |
| `last_error_code` | Most recent sanitized error code |
| `created_at`, `updated_at` | Management timestamps |

Never store bot tokens or webhook URLs inside schedule records. Tokens must be fetched from the installation/secret store; a Slack schedule ID is not a credential.

Abbreviated DDL example:

```sql
CREATE TABLE slack_schedule (
    schedule_id UUID PRIMARY KEY,
    team_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    slack_scheduled_message_id VARCHAR(120),
    scheduled_at TIMESTAMPTZ NOT NULL,
    desired_scheduled_at TIMESTAMPTZ,
    schedule_revision BIGINT NOT NULL DEFAULT 1,
    status VARCHAR(40) NOT NULL,
    payload JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE slack_reschedule_operation (
    operation_id UUID PRIMARY KEY,
    schedule_id UUID NOT NULL REFERENCES slack_schedule(schedule_id),
    requested_revision BIGINT NOT NULL,
    old_scheduled_message_id VARCHAR(120),
    new_scheduled_message_id VARCHAR(120),
    desired_scheduled_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (schedule_id, requested_revision)
);
```

This illustrative DDL must be adapted to the project's database and storage model. The unique constraint on `(schedule_id, requested_revision)` prevents the same reschedule request revision from generating multiple operations. Operation history should be retained long enough for investigation and reconciliation.

## Step 1: Validating the Reschedule Request

Before calling Slack, verify:

1. The current schedule exists and belongs to the right tenant/workspace.
2. The requester has permission to modify that schedule.
3. The old schedule is still in a cancellable state, has not been sent, and has not expired.
4. The new time is in the future and meets Slack's current scheduling limits.
5. The channel ID and installation remain valid.
6. Content and route are resolved; if content changes, persist a new payload version.

`post_at` must be Unix epoch seconds. Example:

```java
Instant desiredTime = request.desiredScheduledAt();
long postAt = desiredTime.getEpochSecond();

if (!desiredTime.isAfter(clock.instant())) {
    throw new InvalidScheduleTimeException();
}
```

This example checks only that the time is in the future. The application must also check the scheduling window permitted by the Slack API at implementation time; do not hard-code an outdated limit if Slack documentation changes. If the user's chosen time passes while the operation is queued, transition the operation to `EXPIRED` or prompt for a new time.

Create `operation_id` and increment `schedule_revision` inside a database transaction before the worker invokes Slack. Lock the schedule record or use optimistic versioning so two concurrent reschedule requests never act on the same scheduled message together.

## Step 2: Cancelling the Old Schedule via `chat.deleteScheduledMessage`

The delete call requires both the stored `channel_id` and `scheduled_message_id`. Example with the Slack Java SDK:

```java
ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
    .channel(schedule.channelId())
    .scheduledMessageId(schedule.slackScheduledMessageId()));

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}
```

Transition the operation to `CANCELLED` only after Slack confirms the operation succeeded or reconciliation proves the old schedule is no longer in the scheduled messages list. If Slack reports the schedule was not found, do not assume it was cancelled: it may have already been sent, cancelled by someone else, or had an invalid ID/channel. Use `chat.scheduledMessages.list` and inspect regular messages/events if needed to establish status.

If the delete request times out, transition to `CANCEL_OUTCOME_UNKNOWN`. Do not immediately create a new schedule while unsure whether the old schedule still exists, unless policy tolerates duplicates and includes a reconciliation step. Check the schedule list by channel and match the old ID.

## Step 3: Creating the New Schedule via `chat.scheduleMessage`

After the old schedule is confirmed cancelled, create the new schedule with the new timestamp. Example:

```java
ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
    .channel(schedule.channelId())
    .postAt(desiredTime.getEpochSecond())
    .text(payload.text()));

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}

String newScheduledMessageId = response.getScheduledMessageId();
scheduleRepository.markRescheduled(
    schedule.id(),
    operation.operationId(),
    newScheduledMessageId,
    desiredTime);
```

Response types and accessor names may vary by Slack Java SDK version; verify your actual dependency version. On the API side, persist the `scheduled_message_id` returned by Slack and never invent an ID. Mark `RESCHEDULED` only after the response is verified and the database records the new ID.

If creating the new schedule returns a permanent error such as missing scope, invalid channel, or invalid `post_at`, transition the operation to a state requiring configuration repair. If the error is transient, retry per policy. If it times out or loses the response, transition to `CREATE_OUTCOME_UNKNOWN` and reconcile before calling create again to avoid creating two new schedules.

## Handling Failures Between the Two Steps

This is the most critical part of the workflow. Common scenarios:

| Situation | Possible Actual State | Recovery Action |
| --- | --- | --- |
| Old cancellation succeeded, new creation succeeded | Only the new schedule is active | Save new ID and mark `RESCHEDULED` |
| Old cancellation succeeded, new creation failed | No schedule left for the notification | Keep `CREATE_PENDING`/`RESCHEDULE_FAILED`; retry creation if still within deadline and error is recoverable |
| Old cancellation timed out | Unclear whether old schedule remains or was cancelled | Reconcile `chat.scheduledMessages.list`; do not create new schedule blindly |
| New creation timed out | New schedule may have already been created by Slack | Reconcile schedule list before retrying |
| Old cancellation failed due to permissions or bad ID | Old schedule may still exist | Halt workflow, fix permissions/route, or verify whether schedule was already sent |
| Two concurrent reschedule requests | Two workers could act on the same old ID | Use locks/versions and allow only one active operation per revision |
| Old schedule reached due time during reschedule | Slack may have already sent it as a regular message | Stop cancel/create per new state; do not treat a posted message as a scheduled message |

Do not wrap both Slack calls in a single database transaction. A transaction can hold locks for a long time, yet cannot undo actions already executed on Slack. Use an operation log/outbox and update state after each step.

## Reconciling with `chat.scheduledMessages.list`

When a response is lost or database state is uncertain, use the scheduled messages list API to inspect which schedules Slack currently holds. Filter by channel if supported by the API/SDK version, then paginate via cursor until complete.

Reconciliation should rely on signals in order of confidence:

1. Stored `scheduled_message_id`, if the ID is known.
2. Channel ID and `post_at` timestamp.
3. Content/payload version or a stable correlation reference embedded in the message per content policy.
4. Creation timestamp and operation history in the database.

Matching by channel, timestamp, and text is only a heuristic if two identical messages could exist. If you cannot definitively determine whether the new schedule was created, keep it in reconciliation state or escalate to operations; never create an extra schedule assuming the previous call failed.

If the old schedule is no longer in the list, distinguish whether it was cancelled or reached due time and posted as a regular message. Check conversation history or the Events API within granted permissions to locate the corresponding message. Do not delete or resend a regular message based on guesswork.

## Safe Retries and Application-Level Idempotency

Slack does not provide a combined transaction or a global idempotency key spanning cancel-then-recreate. The application must provide idempotency for the **reschedule request** via `operation_id` and `schedule_revision`:

- Each reschedule request has a unique `operation_id`.
- A unique constraint prevents creating two operations for the same schedule and revision.
- Workers claim an operation via lock/lease before calling Slack.
- After each step, persist state and the ID returned by Slack.
- Retries resume the same operation rather than creating a new operation for the same request.
- Before repeating a call with an undetermined outcome, reconcile against Slack.

Worker pseudocode example:

```java
public void process(RescheduleOperation operation) {
    switch (operation.status()) {
        case CANCEL_PENDING -> cancelOldAndPersist(operation);
        case CREATE_PENDING -> createNewAndPersist(operation);
        case CANCEL_OUTCOME_UNKNOWN, CREATE_OUTCOME_UNKNOWN -> reconcile(operation);
        default -> { /* Other states are not processed by this worker. */ }
    }
}
```

Internal methods must verify operation version/lease before updating the database. If an old worker receives a response after its lease expired, it must not overwrite the state of a newer operation. Log each attempt with timestamp, request type, outcome, and sanitized error code.

## Handling an Old Schedule That Reaches Due Time During Rescheduling

A specific race condition happens when the old send time is imminent when the user reschedules. While the application is calling cancel, Slack may already have converted the scheduled message into a regular message. At that point, `chat.deleteScheduledMessage` may no longer find the schedule.

The workflow should:

1. Check `scheduled_at` against the current clock before starting.
2. Use a lock to prevent two reschedule operations from racing.
3. Call cancel with a bounded timeout.
4. If cancellation fails or the outcome is unclear, list scheduled messages and check posted messages.
5. If the old message was already sent, apply business policy: keep the sent message and create a new schedule only if the user genuinely requests another send.

Do not automatically delete a posted message simply because the user rescheduled. Cancelling a scheduled message affects only unsent schedules; deleting a regular message is a separate operation requiring its own permissions, confirmation, and audit trail.

## Protecting Content, Permissions, and Schedule Data

Bot tokens used for schedule/delete/list APIs must be stored in a secret manager and bound to the right Slack installation. Never log tokens, webhook URLs, or Authorization headers into operation logs. Channel ID, team ID, scheduled message ID, and timestamps are operational metadata, yet still require tenant-scoped access control.

When users reschedule, verify their permissions on the schedule and recipient. Do not allow arbitrary `channelId` changes via requests without passing through the route resolver. If content changes at the same time, record the explicit payload version so workers do not submit stale content to the new schedule.

`chat.scheduleMessage` is a Web API; Incoming Webhooks do not provide the same scheduled-message management workflow. If the system uses webhooks for immediate delivery, an internal scheduler can wait until the target time and call the webhook, but the application must then manage its own queue, cancellation, retries, deadlines, and idempotency. Do not confuse internal schedules with Slack-managed scheduled messages.

## Testing the Rescheduling Workflow

Unit and integration tests must simulate failures after each step, not just happy paths:

| Scenario | Expected Result |
| --- | --- |
| Reschedule succeeds | Old schedule cancelled, new schedule ID and new `post_at` saved |
| New time is invalid or in the past | Rejected before calling Slack |
| Cancelling old schedule returns permission error | No new schedule created; operation moves to appropriate error state |
| Old cancellation succeeds, new creation returns transient error | Operation stays `CREATE_PENDING` and retries creation per policy |
| Old cancellation times out | Transitions to `CANCEL_OUTCOME_UNKNOWN`, reconciles before continuing |
| New creation times out but Slack created it | Reconciliation finds the new schedule and saves its ID without creating another |
| New creation times out and Slack did not create it | Reconciliation confirms absence before retrying |
| Two concurrent reschedule requests | Only one operation/revision is processed |
| Old schedule hits due time during cancellation | Posted message detected; no longer treated as a scheduled message |
| Worker dies between the two steps | Another worker resumes from persisted state |
| New schedule falls outside API's allowed horizon | Validation blocks before calling Slack |
| Route belongs to another workspace | Resolver rejects before calling the API |

Unit tests should mock `chat.deleteScheduledMessage`, `chat.scheduleMessage`, and `chat.scheduledMessages.list`, verifying call order and all error branches. Integration tests should use a test workspace to schedule near-term, cancel, and recreate; inspect schedules displayed in Slack and verify only one schedule remains active. Never use production channels for reschedule tests.

## Implementation Principles

- Reschedule via `chat.deleteScheduledMessage` then `chat.scheduleMessage` in a clearly chosen order.
- Save `scheduled_message_id`, channel ID, `post_at`, revision, and operation ID.
- Verify the old schedule has not been sent before cancelling.
- Treat the two APIs as two independent operations; never assume a database transaction can roll back Slack.
- Distinguish confirmed errors from undetermined timeout outcomes.
- Use `chat.scheduledMessages.list` to reconcile before retrying ambiguous create/cancel calls.
- Use locks/leases and revisions to prevent two reschedule requests from racing.
- Never create a new schedule before knowing whether the old schedule was cancelled, unless policy tolerates duplicates.
- Never automatically delete a regular message already posted when a scheduled message hits its due time.
- Maintain an audit trail and test mid-step failures, worker restarts, and race conditions.

The cancel-then-recreate workflow lets a Java/Spring application reschedule deliveries in a controlled way. When each request has an operation ID, state is persisted after every step, workers know how to reconcile undetermined outcomes, and routes are verified before calling Slack, the system can recover from failures between the two APIs without silently dropping schedules or creating duplicate notifications.
