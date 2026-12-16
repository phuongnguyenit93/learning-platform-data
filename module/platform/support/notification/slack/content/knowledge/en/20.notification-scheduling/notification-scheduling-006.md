# `chat.deleteScheduledMessage` and Pre-Dispatch Cancellation Conditions

A Java/Spring application can schedule a Slack notification for future posting using `chat.scheduleMessage`. When a schedule changes, an incident is resolved early, or a user withdraws a request, the application must cancel the scheduled message before Slack dispatches it. The Slack Web API provides `chat.deleteScheduledMessage` for this operation.

In the `SUPPORT_NOTIFICATION_SLACK` system, cancelling a schedule is a time-sensitive operation: the application can only delete a scheduled message while it remains in a pending state and the delete request is accepted by Slack before the schedule executes. When the posting time and cancellation request occur close together, the two operations can race. Therefore, it is necessary to store the schedule identifier, internal state, and explicitly handle undetermined outcomes.

## 1. Scheduled Messages Differ from Posted Messages

Slack has two distinct stages:

1. **Scheduled:** Slack has accepted the scheduling request, and the message is waiting until `post_at`.
2. **Posted:** when the scheduled time arrives, Slack dispatches the message as a normal message in the channel.

`chat.deleteScheduledMessage` is only used to cancel a pending schedule before dispatch. It is not an API for deleting a message that has already appeared in a channel. Once the schedule has been dispatched, cancelling the schedule cannot recall the posted message.

| State | Can `chat.deleteScheduledMessage` Be Used? | Appropriate Action |
| --- | --- | --- |
| Scheduled, before posting time | Yes, if the message belongs to the calling credential and still exists in the schedule list | Send delete request with the exact channel and scheduled message ID |
| Very close to posting time | Possible, but there is a race condition between Slack posting the message and the delete request | Send cancellation as early as possible and check response/state afterward |
| Slack has already posted the message | No | Treat the message as a regular message; if business rules allow recall, use a separate workflow with the posted-message delete API |
| Schedule was previously cancelled | No schedule left to delete again | Keep internal state `CANCELLED`; handle duplicate responses idempotently |
| Unclear whether schedule still exists or has posted | Cannot conclude yet | Reconcile the scheduled messages list or inspect the channel using the app's tracking mechanism |

Do not use `chat.deleteScheduledMessage` to delete a posted message, and do not use `chat.delete` in place of cancelling a pending schedule. The two APIs act on two different stages.

## 2. Saving the Right Identifier When Creating a Schedule

When calling `chat.scheduleMessage`, Slack returns details of the scheduled message, from which the application must store `scheduled_message_id`, channel, and expected posting time. This identifier is different from the `ts` of a posted message.

Example creating a schedule with the Slack Java SDK:

```java
ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
    .channel(channelId)
    .postAt(postAt.getEpochSecond())
    .text("Reminder for the Payments team to review the reconciliation report.")
);

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}

scheduledMessageRepository.save(
    notificationId,
    response.getChannel(),
    response.getScheduledMessageId(),
    postAt
);
```

Response accessor names may differ by Slack Java SDK version; verify the model in the dependency version being used. The key is to save the `scheduled_message_id` returned by Slack, never fabricate an ID, and never replace it with `ts` or `post_at`.

Also save the internal `notificationId`, `workspaceId`/installation, the user or service that created the schedule, rendered content or a safe payload reference, and current status. Never store bot tokens or webhook URLs in schedule records.

## 3. Parameters of `chat.deleteScheduledMessage`

The API requires two main pieces of information:

| Parameter | Meaning |
| --- | --- |
| `channel` | ID of the channel in which the scheduled message was created |
| `scheduled_message_id` | Scheduled message identifier returned by Slack upon creation |

The credential used to call the API must have appropriate message write permissions, typically the `chat:write` scope, and must be authorized to act on the corresponding scheduled message. Use the same Slack app/installation and bot identity that created the schedule. Do not rely solely on channel ID: the scheduled message ID must match the associated channel and credential.

Example API call:

```java
ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
    .channel(scheduled.channelId())
    .scheduledMessageId(scheduled.scheduledMessageId())
);

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}
```

`chat.deleteScheduledMessage` typically returns a JSON response containing `ok`. Check `response.isOk()`; an HTTP request completing without an exception is not enough to conclude the schedule was cancelled. Request/response class names and builders may vary across SDK versions, but the two API fields to pass remain the channel and scheduled message ID.

## 4. Conditions for Successful Cancellation

Before calling the API, the application should verify internal preconditions:

- The schedule record exists and belongs to the right workspace/installation.
- Saved `channelId` and `scheduledMessageId` from the schedule creation response are present.
- Internal status is `SCHEDULED` or a state allowing cancellation requests.
- Current time has not exceeded the expected posting time; if very close to the deadline, still treat the outcome as potentially racing.
- The caller is authorized by business rules to cancel the notification, such as the schedule creator, notification owner, or an authorized administrator.
- The Slack credential used matches the schedule's creation context and holds required permissions.

Checking `now < postAt` is only a pre-flight check before sending the request; it does not guarantee Slack has not posted the message. Application clocks can drift, requests experience network latency, and Slack may execute the schedule right on time while the delete request is in flight. Slack's response is what must be recorded; if no response is received, the state must be treated as undetermined.

## 5. Designing a State Machine for Scheduled Notifications

Do not use just a `cancelled` boolean. A state machine separates cancellation request, Slack-confirmed cancellation, and posted delivery:

```text
SCHEDULE_REQUESTED -> SCHEDULED -> CANCEL_REQUESTED -> CANCELLED
                                  |                  -> POSTED
                                  -> POSTED
SCHEDULED -----------------------> POSTED
```

States that can be persisted:

| State | Meaning |
| --- | --- |
| `SCHEDULE_REQUESTED` | Application is about to call `chat.scheduleMessage` |
| `SCHEDULED` | Slack confirmed schedule creation and the application saved the scheduled message ID |
| `CANCEL_REQUESTED` | Cancellation request recorded, awaiting call/response from Slack |
| `CANCELLED` | Slack confirmed the schedule was cancelled |
| `POSTED` | Schedule reached its due time and the message was dispatched |
| `CANCEL_UNKNOWN` | Delete request timed out or response was unclear; needs reconciliation |
| `CANCEL_FAILED` | Cancellation was rejected due to an actionable error, e.g., invalid credential or channel |

Transitioning to `CANCEL_REQUESTED` before calling Slack prevents the application from scheduling further work or treating duplicate cancel requests as new operations. Transition to `CANCELLED` only after Slack returns `ok: true`. If Slack reports the schedule is no longer valid, do not assume cancellation succeeded; it may have already been posted or cancelled elsewhere. Route it to reconciliation to establish the outcome.

## 6. Cancelling Schedules in a Java/Spring Service

A cancellation service can separate business authorization checks, recording the request, and calling Slack:

```java
@Service
public class ScheduledNotificationService {
    private final MethodsClient methods;
    private final ScheduledMessageRepository repository;

    public ScheduledNotificationService(
        MethodsClient methods,
        ScheduledMessageRepository repository
    ) {
        this.methods = methods;
        this.repository = repository;
    }

    public void cancel(String notificationId) {
        ScheduledMessage scheduled = repository.findById(notificationId)
            .orElseThrow(() -> new ScheduledNotificationNotFoundException(notificationId));

        if (scheduled.status() == ScheduledStatus.CANCELLED) {
            return; // Duplicate request already completed earlier.
        }

        if (scheduled.status() != ScheduledStatus.SCHEDULED) {
            throw new ScheduledNotificationStateException(
                "Cannot cancel scheduled notification in state " + scheduled.status()
            );
        }

        if (!repository.markCancelRequestedIfScheduled(notificationId)) {
            throw new ScheduledNotificationStateException(
                "Scheduled notification state changed; reload before retrying"
            );
        }

        try {
            ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
                .channel(scheduled.channelId())
                .scheduledMessageId(scheduled.scheduledMessageId())
            );

            if (response.isOk()) {
                repository.markCancelledIfRequested(notificationId);
                return;
            }

            String errorCode = safeErrorCode(response.getError());
            if (isAmbiguousCancellationError(errorCode)) {
                repository.markCancelUnknownIfRequested(notificationId, errorCode);
            } else {
                repository.markCancelFailedIfRequested(notificationId, errorCode);
            }
            throw new SlackSchedulingException(response.getError());
        } catch (IOException | SlackApiException exception) {
            repository.markCancelUnknownIfRequested(notificationId);
            throw new SlackSchedulingException(
                "Could not confirm scheduled message cancellation",
                exception
            );
        }
    }
}
```

`isAmbiguousCancellationError` is an internal classifier: errors indicating the scheduled message ID is no longer valid/present should route to reconciliation; clear authentication, permission, or channel errors can transition to `CANCEL_FAILED`. The error code list must be verified against actual Slack API responses in use.

This is an illustrative skeleton; the repository must implement state transitions using compare-and-set or optimistic locking. In production code, do not hold a database transaction open across the Slack call. Split it into two steps: a short transaction transitioning `SCHEDULED` to `CANCEL_REQUESTED`, calling Slack outside the transaction, then another transaction recording the outcome. `safeErrorCode` must strip tokens, URLs, and sensitive content.

If multiple requests try to cancel the same schedule concurrently, only one request transitions `SCHEDULED` to `CANCEL_REQUESTED`. Remaining requests read the updated state and return an appropriate response; never send multiple parallel delete commands.

## 7. Handling Race Conditions Between Cancellation and Dispatch Time

A schedule may be dispatched at the exact moment a user clicks cancel. Two operations happen independently:

1. The application sends `chat.deleteScheduledMessage`.
2. Slack's scheduler simultaneously reaches `post_at` and dispatches the message.

There is no shared transaction between the application database and Slack's scheduler. Thus, the application cannot guarantee cancellation succeeds merely by locking an internal row. Handle according to the actual outcome:

```mermaid
sequenceDiagram
    participant U as User/API
    participant A as Spring app
    participant DB as Database
    participant S as Slack
    U->>A: Cancel notification
    A->>DB: SCHEDULED -> CANCEL_REQUESTED
    DB-->>A: State claimed
    A->>S: chat.deleteScheduledMessage
    alt Slack processes cancellation before dispatch time
        S-->>A: ok=true
        A->>DB: CANCELLED
    else Slack already dispatched or schedule no longer pending
        S-->>A: ok=false / error
        A->>DB: CANCEL_UNKNOWN or reconcile
    end
```

If Slack returns `ok: true`, the application can record `CANCELLED`. If the API reports the schedule does not exist/is invalid, the schedule may have already been dispatched, previously cancelled, or had the wrong ID/channel. Do not immediately transition to `CANCELLED` based solely on a generic error; reconcile using the scheduled messages list API if still listed, check whether the message appeared in the channel, or ask an operator to verify.

If the request times out, the outcome is also `CANCEL_UNKNOWN`. The request may have been processed by Slack while the response was lost. You can retry the same delete command after reconciliation; avoid creating a new schedule or marking `CANCELLED` without proof.

## 8. Distinguishing Schedule Cancellation from Deleting a Posted Message

Once a schedule has been dispatched, `scheduled_message_id` no longer represents a pending message. Slack has created a regular message with a `ts`. If business logic requires retracting posted content, that is a separate workflow and must use the posted-message deletion API (e.g., `chat.delete`) with `channel` and message `ts`, along with appropriate permissions.

Do not automatically delete a posted message when the user clicks “Cancel schedule”. The UI should clearly reflect the states:

- `Scheduled`: pending dispatch, cancellable.
- `Cancelled`: Slack confirmed the schedule was cancelled.
- `Posted`: message has been dispatched; no longer a scheduled message.
- `Cancellation pending/unknown`: verifying outcome; cannot yet confirm cancellation.

If retracting a posted message is allowed, require the user to perform a separate action with explicit permissions and audit logging. Deleting a posted message can remove context or trails in a channel, so it requires its own policy.

## 9. Persisting Schedule Data and Cancellation Results

A table storing schedules may include:

```sql
CREATE TABLE scheduled_notification (
    id UUID PRIMARY KEY,
    event_id VARCHAR(160) NOT NULL UNIQUE,
    workspace_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    scheduled_message_id VARCHAR(120),
    post_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(32) NOT NULL,
    cancel_requested_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    posted_at TIMESTAMPTZ,
    message_ts VARCHAR(40),
    last_error_code VARCHAR(120),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

`scheduled_message_id` is populated after Slack confirms schedule creation. `message_ts` is populated only once it is confirmed the message was actually dispatched. These two fields do not substitute for one another.

The unique `event_id` constraint prevents the application from creating multiple schedules for the same business request. `version` or optimistic locking protects state transitions when a cancel request and a status-sync worker run concurrently. Store `workspace_id` to ensure selecting the right installation/credential across multiple workspaces.

Do not store tokens in the table. If message content must be saved for reconciliation, redact sensitive data and apply an appropriate retention period. Cancellation operation logs should include actor, notification ID, timestamp, before/after state, and safe response code.

## 10. Asynchronous Cancellation via Outbox

If the API request should not wait on Slack, the cancellation request can be written to an outbox for a worker to execute. This flow also aids recovery if the process stops between receiving the request and calling Slack:

1. Transaction verifies user permissions.
2. Transition state from `SCHEDULED` to `CANCEL_REQUESTED` and insert an outbox event `CANCEL_SCHEDULED_MESSAGE` in the same transaction.
3. Worker claims the event, reads `channelId` and `scheduledMessageId`, and calls `chat.deleteScheduledMessage` outside the transaction.
4. If Slack confirms `ok: true`, the worker marks the schedule `CANCELLED` and the outbox `SENT`.
5. If rate-limited, honor `Retry-After` and schedule a retry.
6. If timed out or Slack says the schedule is no longer valid, transition to `CANCEL_UNKNOWN` for reconciliation.

The outbox should have a stable event ID and retry state. Do not resend a delete command from a stale worker if its lease has expired; use claim ID/version like other notification jobs. Retrying a delete command is generally lower risk than retrying `chat.postMessage`, yet reconciliation is still necessary when the schedule has already transitioned to posted or the ID is no longer valid.

## 11. Error Handling and API Responses

Error categories to classify:

| Situation | Possible Meaning | Handling |
| --- | --- | --- |
| `ok: true` | Slack accepted the delete request | Mark `CANCELLED` |
| Invalid / non-existent scheduled message ID | Schedule already cancelled, already posted, or wrong ID/channel | Reconcile; do not immediately assume success |
| `channel_not_found` | Channel does not exist or credential cannot access it | Check channel and workspace mapping |
| `not_in_channel` | Bot lacks channel access required by the API | Check membership/permissions and credential |
| `invalid_auth` or `token_revoked` | Token is invalid or revoked | Stop retrying, update credential |
| HTTP `429` / `ratelimited` | Slack is rate-limiting | Wait for `Retry-After`, then retry |
| HTTP `5xx` | Temporary service error | Bounded retry with backoff |
| Timeout / connection reset | Uncertain whether the cancel command was processed | Mark `CANCEL_UNKNOWN`, reconcile before concluding |

Specific error codes may vary by schedule state, credential, and API version. Log HTTP status, Slack error code, and request correlation ID if present; never log tokens or full request headers. For unrecognized errors, keep state undetermined and escalate rather than assuming cancellation succeeded.

## 12. Protecting Cancellation Operations and Auditing

Cancelling a scheduled message can suppress an intended reminder or alert. Therefore, internal endpoints should authenticate the actor and enforce ownership permissions:

- The schedule creator or business owner is permitted to cancel per policy.
- Administrators may cancel schedules within their delegated scope.
- Never allow clients to submit arbitrary `channelId` and `scheduledMessageId` values to cancel any schedule; accept only an internal `notificationId` and load the persisted details.
- Audit the actor, cancellation reason, timestamp, and Slack outcome.
- For critical alerts or compliance-mandated schedules, require a reason and approval before cancelling.
- Never expose bot tokens or credential details in API responses to clients.

If a schedule originated from an incident, verify current incident state and requester permissions before cancelling. For example, once an incident is resolved, the next reminder may be cancelled; if the incident remains open, cancelling may require a reason or switching to rescheduling the reminder.

## 13. Testing Pre-Dispatch Cancellation Conditions

Test both API responses and race conditions:

| Situation | Expected Result |
| --- | --- |
| `SCHEDULED` schedule, API returns `ok: true` | Transition to `CANCELLED`, save cancellation timestamp |
| Already `CANCELLED` schedule, duplicate cancel request | Return idempotent result, do not call Slack again |
| Already `POSTED` schedule | Reject scheduled-message cancellation; direct user to separate workflow if message recall is needed |
| Missing `scheduled_message_id` | Do not call API; report data state error |
| Channel ID mismatches schedule record | Reject operation before calling Slack |
| Cancel request right before `post_at` | Send cancellation, handle response and race according to actual state |
| Slack dispatches message before receiving delete command | Do not mark `CANCELLED`; reconcile to `POSTED` if confirmed |
| Slack returns invalid ID error | Transition to `CANCEL_UNKNOWN` and reconcile |
| Request timeout | Keep `CANCEL_UNKNOWN`, do not claim cancellation succeeded |
| Slack returns 429 | Retry after `Retry-After`, do not block the request thread |
| Two requests cancel the same schedule concurrently | Only one request claims transition to `CANCEL_REQUESTED` |
| Worker dies after writing outbox | Another worker picks up and completes the cancellation request |

In unit tests, mock `MethodsClient` to verify requests pass the right channel and scheduled message ID. In integration tests, use a real database/Testcontainers to verify compare-and-set, versioning, and outbox behavior. Use a mock Slack server or test workspace to simulate pending schedules, dispatched schedules, 429s, and timeouts. Never use production schedules to test race conditions.

## 14. Monitoring Schedules and Cancellation Operations

Track the following metrics:

- Pending scheduled messages count by workspace/channel.
- Cancellation requests succeeded, failed, and undetermined.
- Latency from receiving a cancel request to Slack confirmation.
- Cancel requests occurring close to `post_at`.
- Schedules dispatched while the application was in `CANCEL_REQUESTED`.
- 429, 5xx, token, and channel error counts.
- `CANCEL_UNKNOWN` records remaining unreconciled for too long.

Alert when `CANCEL_UNKNOWN` counts rise or cancellation workers build up a backlog. Run periodic reconciliation comparing internal state against Slack's scheduled messages list and posted messages. If Slack no longer lists a pending schedule, determine whether it posted or was cancelled by another actor before updating internal state.

## 15. Implementation Principles

- Store `scheduled_message_id` and `channel` from the `chat.scheduleMessage` response.
- Use `chat.deleteScheduledMessage` only for pending scheduled messages before dispatch.
- Do not confuse `scheduled_message_id` with the `ts` of a posted message.
- Mark `CANCELLED` only when Slack confirms `ok: true`.
- Transition to `CANCEL_UNKNOWN` on timeouts or inconclusive responses.
- Expect race conditions when cancellation arrives near `post_at`; do not rely solely on local time comparisons.
- Call Slack outside database transactions; use compare-and-set and an outbox for durability.
- Separate schedule cancellation from posted-message deletion workflows.
- Authenticate requester permissions, record audits, and never accept arbitrary channel/message IDs from clients.
- Monitor backlog, 429s, API errors, and unreconciled schedules.

`chat.deleteScheduledMessage` can only cancel a schedule while Slack still considers it a deletable scheduled message. By designing identifier persistence, a state machine, an outbox, and race reconciliation, a Java/Spring application can handle cancellation requests cleanly and avoid reporting success when the message was actually dispatched.
