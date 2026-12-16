# Progress Notifications, Final Outcomes, and Preventing Stale Status Overwrites

A background task in a Java/Spring application can run from a few seconds to several minutes. Users need to know when the task started, where it currently stands, and what final outcome it reached. A Slack thread is well suited for grouping updates related to the same event. However, when multiple workers process concurrently or retry, an older update can arrive at Slack late and overwrite a newer status.

In the `SUPPORT_NOTIFICATION_SLACK` system, treat the state in the application database as the source of truth, and the Slack message as a presentation of that state. Every state transition should carry a monotonically increasing version or sequence number; sending to Slack must be serialized per message so progress updates cannot overwrite final outcomes.

## 1. Distinguishing progress notifications from final outcomes

A task can emit several types of updates:

| Notification type | Example | Purpose |
| --- | --- | --- |
| Started | `Received deployment request for version 2.8.1` | Confirms the system accepted the task |
| Progress | `Build finished; running integration tests` | Shows the task is still running and its current step |
| Warning | `Integration tests encountered 2 retries; retrying` | Alerts on issues that may affect progress |
| Final success | `Deployment complete; health check PASSED` | Closes the task with a successful outcome |
| Final failure | `Deployment failed at migration step` | Closes the task with a failure outcome and where to view logs |

Avoid posting a new message for every minor change if it only clutters the channel. Two presentation styles are commonly used:

- **Updating the root message:** post one message at the start, then use `chat.update` to replace that message's content as progress advances. Readers always see the latest status in a single place.
- **Posting replies in a thread:** post a root message as the task header, then send each step via `chat.postMessage` with `thread_ts` pointing to the root message. This preserves chronological history and is useful for auditing.

Both approaches can be combined: update the root message as a summary of the current status while keeping key milestones—such as start, retries, approvals, and final results—in the thread. Avoid posting every heartbeat to the thread; only send updates on meaningful changes.

## 2. Storing message identifiers for lifecycle management

When posting the root message with `chat.postMessage`, Slack returns `channel` and `ts`. Save both values alongside the internal task ID. `ts` identifies the message in the channel and is also used as `thread_ts` when sending replies.

A tracking record can contain:

| Field | Meaning |
| --- | --- |
| `taskId` | Internal task identifier, stable across the lifecycle |
| `channelId` | Slack channel where the root message was posted |
| `rootMessageTs` | Timestamp of the root message, used for `chat.update` or `thread_ts` |
| `status` | Current business status |
| `version` | Monotonically increasing version incremented on every state change |
| `lastPublishedVersion` | Latest version confirmed sent to Slack |
| `updatedAt` | Time when the business state changed |

A unique constraint on `taskId` or `incidentKey` prevents creating multiple root messages for the same task when workers retry. If a task must notify multiple channels, persist a separate target record per channel because each message has a different `ts`.

Example posting a root message with the Slack Java SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Preparing to deploy payment-api version 2.8.1")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

taskNotificationRepository.saveRootMessage(
    taskId,
    response.getChannel(),
    response.getTs()
);
```

Only save `rootMessageTs` after Slack confirms successful delivery. If a request times out and you do not know whether the message was posted, record an indeterminate delivery state and handle it using the application's reconciliation/idempotency mechanism; do not immediately create a new root message without checking for duplication risk.

## 3. Designing a state machine for tasks

Statuses should represent business progress and restrict valid transitions. Example:

```text
PENDING -> RUNNING -> SUCCEEDED
                   -> FAILED
                   -> CANCELLED
```

If tasks support retries, you can add `RETRY_WAIT` or `RETRYING`, while clearly defining whether it can transition back to `RUNNING`. A sample status set:

| Status | Category | Considered terminal? |
| --- | --- | --- |
| `PENDING` | Queued | No |
| `RUNNING` | In progress | No |
| `RETRY_WAIT` | Waiting to retry | No |
| `SUCCEEDED` | Final outcome | Yes |
| `FAILED` | Final outcome | Yes |
| `CANCELLED` | Final outcome | Yes |

Do not rely on simple enum ordinal comparisons to decide whether a new status is valid. For instance, `FAILED` and `SUCCEEDED` are both terminal statuses, so neither is greater or lesser than the other. Validate transitions through a state machine checking the current state, target state, and business rules.

Once a task reaches a terminal state, any late-arriving progress updates from old workers must be rejected. If business rules allow re-running after a final outcome, create a new `taskRunId` or `generation` for the new run. Never reopen the same generation and allow progress messages from a previous run to affect the new state.

## 4. Why stale updates can overwrite newer updates

Suppose two workers process the same task:

1. Worker A reads status `RUNNING`, version 4.
2. Worker B completes the task, updates status to `SUCCEEDED`, version 5, and posts the final outcome to Slack.
3. Worker A resumes after a delay and sends `RUNNING` progress to Slack.

If both workers call `chat.update` directly without coordination, the message can end up showing `RUNNING` even though the task succeeded. Slack has no awareness of the application's business version, and `chat.update` does not provide compare-and-set semantics on an application-defined `version`.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as Database
    participant S as Slack
    A->>DB: Read RUNNING v4
    B->>DB: Write SUCCEEDED v5
    B->>S: chat.update(SUCCEEDED)
    S-->>B: ok
    A->>S: chat.update(stale RUNNING)
    S-->>A: ok
    Note over S: Message reverts to stale state
```

The key takeaway is that an `ok` response from Slack only means the update request was accepted. It does not guarantee the update content is business-wise newer. Therefore, stale states must be prevented from reaching Slack after newer states.

## 5. Using optimistic locking or compare-and-set in the database

Every state change must increment `version`. A worker is allowed to update only if the version it read is still the current version and the state transition is valid.

Example SQL compare-and-set:

```sql
UPDATE task_notification
SET status = :new_status,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE task_id = :task_id
  AND version = :expected_version
  AND status IN ('PENDING', 'RUNNING', 'RETRY_WAIT');
```

If the updated row count is `1`, the change won and holds the new version. If it is `0`, another worker modified the state or the current status disallows that transition. The worker must re-read the record, evaluate the new state, and decide whether to discard or retry per business logic. Never dispatch a Slack update based on stale data after a compare-and-set fails.

With Spring Data JPA, you can use `@Version` to enable optimistic locking:

```java
@Entity
class TaskNotification {
    @Id
    private String taskId;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private TaskStatus status;
}
```

When two transactions write to the same entity concurrently, the transaction holding the stale version encounters `OptimisticLockException` or the persistence provider's equivalent. Catch the error at the transaction boundary, re-read the current state, and do not emit notifications from the outdated snapshot.

## 6. Serializing Slack delivery per message

Optimistic locking protects database state, but it is not enough if Slack requests are already scheduled concurrently. For example, Worker A commits version 4 to the database and pauses before sending; Worker B writes version 5 and sends immediately. Worker A's request can still reach Slack late.

To protect the Slack message, serialize publish operations per key `channelId + rootMessageTs` or `taskId`:

1. The transaction writes the new state and an outbox record atomically.
2. Workers deliver outbox entries in ascending `version` order per message key.
3. Before publishing, the worker loads the latest state from the database; if the outbox event is stale, skip it and publish only the latest snapshot.
4. Never allow two workers to send updates for the same root message simultaneously. You can use a queue partition key per message, a distributed lock, or a single-writer dispatcher per key.
5. On receiving `429`, preserve ordering for that message key while waiting for `Retry-After`; never let an older update overtake a newer one while waiting.

You do not need to serialize the entire system. Different tasks/messages can be processed independently; only updates targeting the same root message require consistent ordering.

### Using a transactional outbox

Do not call Slack inside a business transaction and assume both systems commit atomically. Write the state and outbox record in the same database transaction; a separate publisher sends to Slack after the transaction commits. An outbox record can include `taskId`, `messageKey`, `version`, `eventType`, `createdAt`, `publishedAt`, and attempt count.

When rapid progress updates arrive, you can coalesce them: keep only the latest snapshot per message key rather than sending every intermediate version. However, never drop mandatory audit milestones such as approvals, task cancellations, or final outcomes. Milestones requiring history can be recorded as separate thread replies.

## 7. Updating the root message with `chat.update`

If readers should always see the latest status at the top of the thread, use `chat.update` with the saved `channel` and `ts`. The request replaces the current message content; therefore, build text/blocks from the latest state snapshot.

```java
ChatUpdateResponse response = methods.chatUpdate(request -> request
    .channel(notification.channelId())
    .ts(notification.rootMessageTs())
    .text("SUCCEEDED: payment-api version 2.8.1 deployed. "
        + "Health check: PASS. Run: " + notification.taskId())
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

If the root message uses Block Kit, update `blocks` and top-level `text` together. Updating only `text` while keeping old blocks can leave the visual layout out of sync with the fallback. Generate both from the same snapshot object to avoid drift.

`chat.update` can only update messages the active token has permission to edit, typically messages posted by that bot itself. Ensure the app has `chat:write` and uses the right channel/message timestamp. If Slack rejects the update, preserve the business state in the database and retry or route the error to a handling queue; never revert task state just because the UI update failed.

## 8. Recording progress and final outcomes in a thread

If step-by-step history is needed, use `chat.postMessage` with `thread_ts` pointing to the root message. Example:

```java
ChatPostMessageResponse progress = methods.chatPostMessage(request -> request
    .channel(notification.channelId())
    .threadTs(notification.rootMessageTs())
    .text("Integration tests finished; running smoke tests.")
);

if (!progress.isOk()) {
    throw new SlackDeliveryException(progress.getError());
}
```

Upon completion, post a final reply containing the outcome and task ID. If updating the root message at the same time, use the same snapshot and versioning rules. A final message can state `SUCCEEDED`, `FAILED`, or `CANCELLED`, completion time, and a link to logs.

Thread replies form an append-only history, so they do not overwrite earlier progress messages. Still, ordering must be controlled across multiple workers: a late `RUNNING` reply arriving after a `SUCCEEDED` reply makes the history look as if the task is still running. Only the publisher should emit committed state milestones in version order; if an update is already stale, do not post the reply.

Do not post replies for every percentage point or brief heartbeat. Post on phase transitions, time-threshold breaches, notable warnings, or final outcomes. That keeps the thread's history useful.

## 9. Preventing duplicate updates and handling timeouts

Each state transition should carry an `eventId` or internal idempotency key, such as `taskId + version`. Before sending, the publisher checks whether the event was already published and only marks it `published` after receiving a successful Slack response.

However, a window of uncertainty exists: Slack may have applied the update while the response was lost in transit. On retry, repeating the same `chat.update` snapshot is generally content-idempotent because it replaces the message with the same text/blocks; for thread replies, retrying can create duplicate replies because each call creates a new message. Therefore:

- For `chat.update`, retry with the latest snapshot and never resend an older snapshot.
- For thread replies, persist event IDs, delivery status, and reconciliation logic; account for the fact that timeouts may require manual inspection or risk duplicate replies.
- Do not create a new root message when only the initial response was lost; reconcile first to avoid spawning multiple threads for the same task.
- When a newer state exists in the database, skip retrying older versions and send the latest snapshot.

Slack does not offer application-version compare-and-set on `chat.update`. Overwrite protection must be enforced on the application side via database versions, an ordered outbox, and a single writer per message key.

## 10. Java model for versioned updates

A publisher should consume committed snapshots rather than arbitrary text strings passed from business workers:

```java
record TaskSnapshot(
    String taskId,
    String channelId,
    String rootMessageTs,
    TaskStatus status,
    long version,
    String summary
) {}

void publishLatest(String taskId) {
    // Invoked inside a dispatcher serialized by taskId.
    TaskSnapshot latest = repository.loadSnapshot(taskId);

    if (latest.version() <= repository.lastPublishedVersion(taskId)) {
        return;
    }

    String text = renderFallback(latest);
    List<LayoutBlock> blocks = renderBlocks(latest);

    ChatUpdateResponse response = methods.chatUpdate(request -> request
        .channel(latest.channelId())
        .ts(latest.rootMessageTs())
        .text(text)
        .blocks(blocks)
    );

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    repository.markPublished(taskId, latest.version());
}
```

This snippet assumes the dispatcher locks or partitions by `taskId`, the repository reads a consistent snapshot, and `markPublished` never regresses the recorded version. If messages are sent to multiple channels, locks and `lastPublishedVersion` must be tracked separately per destination.

When progress events arrive in bursts, the publisher can wait a short debounce window before reading the latest snapshot. Debouncing only reduces Slack API calls; it does not replace version checks or serialization. Final outcomes should be prioritized and published promptly through the queue for that message key.

## 11. Testing lifecycle and race conditions

Tests should focus on scenarios that could cause Slack to display stale state:

| Scenario | Expected result |
| --- | --- |
| Task starts and posts root message | Stores the exact `channelId` and `rootMessageTs` |
| Progress version 2 after version 1 | Message displays version 2 |
| Worker sends progress version 3 after DB already holds `SUCCEEDED` version 4 | Version 3 is discarded |
| Two workers update concurrently from the same expected version | Only one compare-and-set succeeds |
| Two outbox events for the same message key | Publisher sends in order or publishes only the latest snapshot |
| Final `FAILED` committed, stale worker emits `RUNNING` | No stale update or reply appears after the final outcome |
| Slack returns `429` for a progress update | Waits `Retry-After` while preserving message-key ordering |
| `chat.update` times out after Slack may have processed it | Retries latest snapshot; never sends stale snapshot |
| Thread reply times out | Reconciles or handles duplicate-reply risk via event ID |
| Task is re-run | New generation/taskRun does not receive progress from the previous run |
| Slack rejects update due to permissions or invalid message | DB preserves business state; publish failure tracked separately |

Include integration tests against a mocked Slack API to verify `channel`, `ts`, `thread_ts`, text, and blocks in requests. To test race conditions, use two simulated workers with barriers controlling commit and publish order; confirm a terminal state can never be overwritten by an older progress state. Validate against a dedicated Slack test workspace before enabling the publisher in production.

## 12. Operational principles

- Store `channelId` and `rootMessageTs` immediately after Slack confirms the root message post.
- Use a state machine to enforce valid states; treat `SUCCEEDED`, `FAILED`, and `CANCELLED` as terminal states for a run.
- Increment `version` on every business state transition and enforce optimistic locking/compare-and-set.
- Write state and outbox entries in the same transaction; publish in order per message key.
- When updating the root, build `text` and `blocks` from the same snapshot before calling `chat.update`.
- When history is required, use thread replies with `thread_ts` and emit only committed events in order.
- Discard outdated progress events; prevent stale workers from overwriting final outcomes.
- Handle timeouts and retries according to operation type; `chat.update` can retry snapshots while thread replies require dedicated deduplication.
- Track business status and Slack delivery status separately; display update failures must not alter the task's actual outcome.

When the database manages state versions and the publisher serializes delivery per message, Slack threads accurately reflect progress and final outcomes. Recipients can follow a task end-to-end without encountering stale notifications corrupting the latest status.
