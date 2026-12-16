# Tracking Progress with a Parent Message and Threaded Updates

## 1. Exercise Objectives

In this lab, you will build a progress notification flow for a Java/Spring application. Each job creates **one parent message** in a Slack channel. Progress milestones, alerts, and the final result are posted as replies in that message's thread.

This exercise combines the capabilities of the `SUPPORT_NOTIFICATION_SLACK` module: sending messages with the Web API and Slack Java SDK, channel routing, `thread_ts` management, token protection, error/rate-limit handling, persisting delivery state, and testing the sender.

Upon completion, you will be able to:

- Create a parent message and save the `channel` and `ts` returned by Slack.
- Post multiple replies to the same thread using the parent message's `thread_ts`.
- Store a separate `ts` for each reply without overwriting `root_ts`.
- Prevent duplicate replies when business events are replayed.
- Handle ambiguous timeouts and perform controlled retries.
- Test delivery ordering, thread routing, state transitions, and Slack errors.

## 2. Problem Context

A support system runs verification and incident-remediation jobs. A job can span several minutes and emit multiple milestones:

1. The job is accepted.
2. The system begins inspection.
3. An issue is detected and the operations team is investigating.
4. A remediation action is applied.
5. The job completes or fails.

If every milestone creates a new message in the channel, the channel quickly fills up with scattered notifications belonging to the same task. Readers struggle to follow a single job's progress, and updates become fragmented.

Target design:

```text
#support-ops
└── Root message: [RUN-4821] Handling billing-api incident
    ├── Reply 1: Request accepted and inspection started.
    ├── Reply 2: Confirmed bug in new release; rolling back.
    ├── Reply 3: Rollback completed; error rate is decreasing.
    └── Reply 4: Recovered; monitoring complete.
```

Each job has its own thread. Operators view the root message for a summary, then open the thread to read the full timeline in order.

## 3. Lab Scope and Rules

Build the notification service following these rules:

- One `notificationId` corresponds to one root message.
- The root message is sent to a configured, allowlisted channel.
- Every progress update uses `thread_ts = root_ts`.
- Never use the latest reply's timestamp as `thread_ts` for the next reply.
- Every update has a monotonically increasing `sequence` and a stable `eventKey`.
- A redelivered business event must not create an additional reply.
- Only mark `SENT` after Slack confirms and the application persists the message reference.
- A timeout after sending a request without receiving a response must be treated as an uncertain outcome (`UNKNOWN`).
- Only broadcast a reply to the channel when explicitly required by business rules.

In this lab, use a test Slack workspace and a dedicated channel such as `#support-ops-lab`. Do not use real customer data or real incidents.

## 4. Preparing the Slack App and Java Project

### 4.1. Configuring the Slack App

Create a Slack app for the test workspace, add the `chat:write` bot OAuth scope, install the app into the workspace, and invite the bot to the test channel. If the app already had scopes but you changed configuration, reinstall the app as required by Slack.

Obtain the channel ID from Slack or from your workspace administration workflow. In the application, store the channel ID rather than relying on the channel name for long-term message routing.

Do not put the bot token in source code, committed YAML files, or logs. Store the token in a secret manager or an environment variable in the test runtime.

### 4.2. Dependencies

Maven example using a Slack Java SDK version compatible with your Java/Spring project:

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>${slack-sdk.version}</version>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

`${slack-sdk.version}` is a project-managed property. Pin a specific tested SDK version instead of using a dynamic version. If the project uses Spring Boot dependency management, let the BOM manage the corresponding Spring dependencies.

## 5. Designing the Overall Flow

The processing flow consists of one thread-creation step and multiple reply-sending steps:

```mermaid
sequenceDiagram
    participant Job as Job / Incident service
    participant Notify as Notification service
    participant DB as Delivery database
    participant Slack as Slack Web API

    Job->>Notify: Start notification (notificationId)
    Notify->>DB: Create ROOT_PENDING
    Notify->>Slack: chat.postMessage(channel, root text)
    Slack-->>Notify: ok=true, channel, ts
    Notify->>DB: Save root_ts, status=ACTIVE

    Job->>Notify: Progress event #1
    Notify->>DB: Insert update event if absent
    Notify->>Slack: chat.postMessage(channel, thread_ts=root_ts)
    Slack-->>Notify: ok=true, reply ts
    Notify->>DB: Save reply ts, update status

    Job->>Notify: Final event
    Notify->>DB: Insert final event if absent
    Notify->>Slack: chat.postMessage(channel, thread_ts=root_ts)
    Slack-->>Notify: ok=true, reply ts
    Notify->>DB: Mark notification COMPLETED
```

The database stores state and message references. Slack is where the conversation is displayed; the database is where the application enforces idempotency, business ordering, and recoverability.

## 6. Understanding `ts` and `thread_ts`

When calling `chat.postMessage` to create the root message, Slack returns `channel` and `ts`. This timestamp becomes the thread's `root_ts`.

When calling `chat.postMessage` to send a reply:

- `channel` remains the root message's channel.
- `thread_ts` must equal `root_ts`.
- The response returns the new `ts` of the reply.
- Save the reply `ts` on the corresponding update record.

Example:

```text
Root message:
  channel = C012ABCDEF
  ts      = 1797150000.000100

Reply 1:
  channel   = C012ABCDEF
  thread_ts = 1797150000.000100
  ts        = 1797150100.000200

Reply 2:
  channel   = C012ABCDEF
  thread_ts = 1797150000.000100
  ts        = 1797150200.000300
```

Reply 2 still uses the root message's timestamp, not `1797150100.000200`. If you use Reply 1's timestamp, you may create a different thread or attach replies in an unintended structure.

Store all Slack timestamps as strings. Never convert them to `double` or synthesize timestamps from the application clock.

## 7. Defining the Business Data

A progress thread notification requires at minimum:

| Field | Meaning |
|---|---|
| `notification_id` | Internal ID of the progress thread |
| `workspace_id` | Selected Slack workspace |
| `channel_id` | Conversation receiving messages |
| `root_ts` | Root message timestamp; populated after Slack accepts the root |
| `status` | Notification lifecycle status |
| `last_sequence` | Sequence number of the last processed update |
| `created_at` | Notification creation time |
| `completed_at` | Completion time, if applicable |

Each progress update has:

| Field | Meaning |
|---|---|
| `update_id` | Internal ID of the update |
| `notification_id` | Thread the update belongs to |
| `event_key` | Idempotency key of the source event |
| `sequence` | Order of the update in the progress sequence |
| `message_text` | Rendered content to send |
| `message_ts` | Timestamp of the reply after Slack confirmation |
| `status` | `PENDING`, `SENDING`, `SENT`, `UNKNOWN`, or `FAILED` |
| `created_at` | Timestamp when the event was recorded |
| `sent_at` | Timestamp when the reply was confirmed |

Do not merge `root_ts` and `message_ts` into one shared field. `root_ts` identifies the thread; `message_ts` identifies each individual reply.

### Java Records and Repository Contract

The records below standardize the data types used in subsequent examples:

```java
import java.util.Optional;

public record ProgressNotification(
    String notificationId,
    String workspaceId,
    String channelId,
    String serviceName,
    String jobId,
    String environment,
    String correlationRef
) {}

public record ProgressUpdate(
    String notificationId,
    String eventKey,
    long sequence,
    String updateType,
    String title,
    String summary
) {}

public record ThreadReference(
    String notificationId,
    String channelId,
    String rootTs,
    String status,
    long lastSequence
) {}

public record StoredProgressUpdate(
    ProgressUpdate update,
    String status
) {}

public interface ProgressRepository {
    Optional<ThreadReference> findByNotificationId(String notificationId);
    void createRootPending(ProgressNotification notification);
    void markRootPosted(String notificationId, String channelId, String rootTs);
    void markRootUnknown(String notificationId, String reasonCode);
    void markRootFailed(String notificationId, String reasonCode);
    boolean insertUpdateIfAbsent(ProgressUpdate update);
    Optional<StoredProgressUpdate> claimNextPendingUpdate(String notificationId);
    void markUpdateSent(String eventKey, String messageTs);
    void markUpdateUnknown(String eventKey, String reasonCode);
    void markUpdateFailed(String eventKey, String reasonCode);
}

public interface ProgressRenderer {
    String renderRoot(ProgressNotification notification);
    String renderUpdate(ProgressUpdate update);
}
```

In the database, `notification_id` can use `UUID`; the Java examples use `String` for readability and test convenience. If you choose `UUID` in your project, update the types in the records, repository, and parameters consistently.

## 8. Creating the Database Schema

PostgreSQL example:

```sql
CREATE TABLE slack_progress_thread (
    notification_id UUID PRIMARY KEY,
    workspace_id    VARCHAR(80) NOT NULL,
    channel_id      VARCHAR(80) NOT NULL,
    root_ts         VARCHAR(40),
    status          VARCHAR(24) NOT NULL,
    last_sequence   BIGINT NOT NULL DEFAULT 0,
    correlation_ref VARCHAR(80) NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL,
    completed_at    TIMESTAMPTZ
);

CREATE UNIQUE INDEX uq_slack_progress_root
    ON slack_progress_thread (workspace_id, channel_id, root_ts)
    WHERE root_ts IS NOT NULL;

CREATE TABLE slack_progress_update (
    update_id       UUID PRIMARY KEY,
    notification_id UUID NOT NULL REFERENCES slack_progress_thread(notification_id),
    event_key       VARCHAR(180) NOT NULL UNIQUE,
    sequence_no     BIGINT NOT NULL,
    update_type     VARCHAR(40) NOT NULL,
    message_text    TEXT NOT NULL,
    message_ts      VARCHAR(40),
    status          VARCHAR(24) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL,
    sent_at         TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    UNIQUE (notification_id, sequence_no)
);
```

The unique constraint on `event_key` prevents the same source event from creating two updates. The unique constraint `(notification_id, sequence_no)` ensures each progress position holds only one update. If the system serves multiple workspaces, keep `workspace_id` on the thread to match against the right installation and channel.

In production, you can add an outbox table and attempt history table to track the request lifecycle separately. Never store bot tokens or webhook URLs in these tables.

## 9. Defining Notification States

A simple state machine:

| Status | Meaning |
|---|---|
| `ROOT_PENDING` | Internal delivery created, root message not yet confirmed |
| `ROOT_UNKNOWN` | Root creation request timed out or lost its response |
| `ACTIVE` | Root confirmed and ready to receive replies |
| `COMPLETING` | Final business result received, sending closing reply |
| `COMPLETED` | Closing reply confirmed by Slack and saved |
| `FAILED` | Job ended in business failure or cannot continue sending |
| `CANCELLED` | Notification cancelled per business request |

Separate update statuses:

| Update status | Meaning |
|---|---|
| `PENDING` | Update saved, waiting to be sent |
| `SENDING` | Worker claimed and started sending |
| `UNKNOWN` | Slack may have received the reply, but the application lacks confirmation |
| `SENT` | Success response received and `message_ts` saved |
| `FAILED` | Clear failure that cannot be retried without fixing the root cause |

Do not transition the thread to `ACTIVE` before `root_ts` is saved. Do not transition an update to `SENT` solely because the HTTP status is 200; verify `ok: true`, `channel`, and `ts` from the Slack response.

## 10. Configuring the Destination Safely

Declare the logical destination in Spring configuration:

```yaml
slack:
  progress:
    enabled: true
    destination-key: support-ops-lab
    workspace-id: ${SLACK_WORKSPACE_ID}
    channel-id: ${SLACK_PROGRESS_CHANNEL_ID}
    broadcast-final-update: false
```

These IDs are configured for the test workspace. `SLACK_BOT_TOKEN` is loaded separately from a secret manager or environment variable. Do not let API callers pass an arbitrary `channel_id` in the command; the service resolves the destination key to an allowlisted workspace/channel.

In multi-workspace deployments, credentials must be retrieved for the authenticated workspace. Do not use a single default bot token across all installations.

## 11. Configuring MethodsClient

Spring configuration example:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    MethodsClient slackMethodsClient(
            @Value("${SLACK_BOT_TOKEN}") String botToken) {
        return Slack.getInstance().methods(botToken);
    }
}
```

In Spring configuration, property references can use `slack.bot-token` pointing to a secret provider. The example uses the placeholder directly to make the token source clear; never place a literal token in annotations or source files. `MethodsClient` is reused rather than instantiated per reply.

## 12. Creating the Gateway to Send Root and Replies

For testability, decouple the Slack SDK from the business service using an interface:

```java
public record SlackMessageRef(String channelId, String ts) {}

public interface SlackThreadGateway {
    SlackMessageRef postRoot(String channelId, String text)
        throws java.io.IOException, com.slack.api.methods.SlackApiException;

    SlackMessageRef postReply(String channelId, String rootTs, String text,
                              boolean broadcast)
        throws java.io.IOException, com.slack.api.methods.SlackApiException;
}
```

Adapter using the Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public final class SlackWebApiThreadGateway implements SlackThreadGateway {
    private final MethodsClient methods;

    public SlackWebApiThreadGateway(MethodsClient methods) {
        this.methods = methods;
    }

    @Override
    public SlackMessageRef postRoot(String channelId, String text)
            throws java.io.IOException, com.slack.api.methods.SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
            .mrkdwn(true)
            .unfurlLinks(false)
            .unfurlMedia(false));

        return requireMessageRef(response);
    }

    @Override
    public SlackMessageRef postReply(
            String channelId, String rootTs, String text, boolean broadcast)
            throws java.io.IOException, com.slack.api.methods.SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .threadTs(rootTs)
            .text(text)
            .mrkdwn(true)
            .replyBroadcast(broadcast)
            .unfurlLinks(false)
            .unfurlMedia(false));

        return requireMessageRef(response);
    }

    private SlackMessageRef requireMessageRef(ChatPostMessageResponse response) {
        if (response == null || !response.isOk()) {
            if (response == null) {
                throw new SlackOutcomeUnknownException("empty_response");
            }
            String error = response.getError();
            throw new SlackMessageRejectedException(error);
        }
        if (response.getChannel() == null || response.getTs() == null) {
            throw new SlackOutcomeUnknownException("message_reference_missing");
        }
        return new SlackMessageRef(response.getChannel(), response.getTs());
    }
}
```

`SlackMessageRejectedException` and `SlackOutcomeUnknownException` are application exceptions. `MethodsClient.chatPostMessage` can throw `IOException` or `SlackApiException`, so the gateway declares both checked exceptions to let the orchestration layer classify errors. In a complete implementation, the adapter must distinguish clear API rejections from transport/timeout failures; do not turn every exception into `FAILED`. If a response lacks `channel` or `ts` despite appearing successful, keep it in a state requiring reconciliation because Slack may have already created the message.

## 13. Rendering the Root Message

The root message should contain a sufficient summary so readers understand the job without opening the thread. Example:

```text
*Handling incident* — `billing-api`
Job ID: `RUN-4821`
Environment: production
Status: Accepted
Further milestones will be updated in this thread.
Ref: `progress-8f3a2c`
```

`Ref` is a non-sensitive internal correlation marker to help reconcile if the root request times out and its response is lost. Do not put tokens, customer data, or secrets into the marker.

Renderer example:

```java
public String renderRoot(ProgressNotification notification) {
    return "*Handling incident* — `" + escapeCode(notification.serviceName()) + "`\n"
        + "Job ID: `" + escapeCode(notification.jobId()) + "`\n"
        + "Environment: " + escapeMrkdwn(notification.environment()) + "\n"
        + "Status: Accepted\n"
        + "Further milestones will be updated in this thread.\n"
        + "Ref: `" + notification.correlationRef() + "`";
}
```

`escapeCode` and `escapeMrkdwn` are application-defined helpers that escape dynamic data for its insertion context. Do not assume JSON escaping automatically protects Slack `mrkdwn` syntax. For untrusted data, enforce length limits and disallow out-of-policy mentions.

## 14. Creating the Root Message and Saving `root_ts`

Root creation flow:

1. Generate a stable `notification_id` and `correlation_ref`.
2. Insert a `ROOT_PENDING` record into the database.
3. Render the root content from validated business data.
4. Call `postRoot(channelId, text)`.
5. Verify a successful Slack response.
6. Persist the returned `channel` and `ts` as `channel_id` and `root_ts`.
7. Transition the status to `ACTIVE`.

Never send a progress reply if the root does not yet have `root_ts`. Without a root reference, the application does not know which thread is the target.

Skeleton service example:

```java
public ThreadReference start(ProgressNotification notification)
        throws java.io.IOException, com.slack.api.methods.SlackApiException {
    ThreadReference existing = repository.findByNotificationId(
        notification.notificationId()).orElse(null);
    if (existing != null) {
        if (existing.rootTs() != null) {
            return existing;
        }
        throw new ReconciliationRequiredException("root_creation_not_confirmed");
    }

    repository.createRootPending(notification);
    String text = renderer.renderRoot(notification);
    SlackMessageRef root;
    try {
        root = gateway.postRoot(notification.channelId(), text);
    } catch (SlackOutcomeUnknownException unknown) {
        repository.markRootUnknown(notification.notificationId(), "root_post_unknown");
        throw unknown;
    } catch (SlackMessageRejectedException rejected) {
        repository.markRootFailed(notification.notificationId(), rejected.getCode());
        throw rejected;
    }

    repository.markRootPosted(
        notification.notificationId(), root.channelId(), root.ts()
    );
    return repository.findByNotificationId(notification.notificationId())
        .orElseThrow();
}
```

`ThreadReference`, `ProgressNotification`, `repository`, and `renderer` are application abstractions. `ReconciliationRequiredException` is an application business exception preventing creation of a new root when the prior attempt is unverified. The example shows the happy/error flow; a full implementation needs short transactions for database operations, a unique constraint on notification ID, and `ROOT_UNKNOWN` handling when Slack may have received the request while the client timed out. If two start requests run concurrently, creating `ROOT_PENDING` must be an atomic insert-if-absent/claim; the losing request must read back the existing record.

## 15. Sending a Progress Update to the Right Thread

When receiving a progress event, only record the event in the database with its idempotency key. The update dispatch worker claims the next record, loads `channel_id` and `root_ts` from the saved thread, and then calls Slack. Never take the channel or thread timestamp arbitrarily from the event caller.

```java
public void acceptUpdate(ProgressUpdate update) {
    repository.insertUpdateIfAbsent(update);
    // Duplicate events do not create a new row; the worker still processes the existing PENDING row.
}

public void dispatchNextUpdate(String notificationId)
        throws java.io.IOException, com.slack.api.methods.SlackApiException {
    StoredProgressUpdate stored = repository.claimNextPendingUpdate(notificationId)
        .orElse(null);
    if (stored == null) {
        return;
    }

    ProgressUpdate update = stored.update();
    ThreadReference thread = repository.findByNotificationId(notificationId)
        .orElseThrow(() -> new IllegalStateException("notification_not_found"));
    if (thread.rootTs() == null || !"ACTIVE".equals(thread.status())) {
        throw new IllegalStateException("thread_not_ready");
    }

    String text = renderer.renderUpdate(update);
    try {
        SlackMessageRef reply = gateway.postReply(
            thread.channelId(), thread.rootTs(), text, false
        );
        repository.markUpdateSent(update.eventKey(), reply.ts());
    } catch (SlackOutcomeUnknownException unknown) {
        repository.markUpdateUnknown(update.eventKey(), "thread_reply_unknown");
        throw unknown;
    } catch (SlackMessageRejectedException rejected) {
        repository.markUpdateFailed(update.eventKey(), rejected.getCode());
        throw rejected;
    }
}
```

In production, `claimNextPendingUpdate` must use a transaction/lease so only one worker claims the next update; commit the claim before calling Slack. Never hold a transaction open while calling Slack. If a worker dies after Slack accepted the reply but before `reply.ts` was saved, lease expiry must route the attempt to reconciliation and transition the update to `UNKNOWN` if the outcome is uncertain. The gateway should map transport errors that could happen after the request was sent into `SlackOutcomeUnknownException`; do not treat every `IOException` as definitely having had no side effects.

## 16. Rendering Progress Update Content

Updates should be concise, numbered, and include business timestamps when needed. Example:

```text
*Update #2 — Mitigating*
Confirmed error started after deploying release `2026.12.13.2`.
The team is rolling back and monitoring error rates.
```

Renderer example:

```java
public String renderUpdate(ProgressUpdate update) {
    return "*Update #" + update.sequence() + " — "
        + escapeMrkdwn(update.title()) + "*\n"
        + escapeMrkdwn(update.summary()) + "\n"
        + "Ref: `" + update.eventKey() + "`";
}
```

`eventKey` must be non-sensitive, stable, and short enough to locate in the thread if reconciliation is needed. Do not use the entire event payload as a correlation marker.

Do not send stack traces or full logs into the thread. Send a summary, impact level, and a link to an internal system with proper access controls.

## 17. Guaranteeing Update Ordering

If multiple workers process updates concurrently, update #3 could be sent before update #2. To prevent out-of-order delivery:

- Each notification has a monotonically increasing `sequence_no`.
- The unique constraint `(notification_id, sequence_no)` prevents two updates from occupying the same position.
- Workers only claim the update whose sequence is immediately after the last sent `last_sequence`.
- Update `last_sequence` after the reply is confirmed and `message_ts` is saved.
- Use row locks, optimistic versioning, or partitioning by `notification_id` to serialize sends within a single thread.

Slack does not provide transactions spanning multiple `chat.postMessage` calls. If update #2 times out with an unknown outcome, do not immediately send #3 before reconciling #2; otherwise, the thread may have both a missing update and out-of-order entries.

Example database claim condition:

```sql
SELECT u.*
FROM slack_progress_update u
JOIN slack_progress_thread t
  ON t.notification_id = u.notification_id
WHERE u.notification_id = :notification_id
  AND u.sequence_no = t.last_sequence + 1
  AND u.status = 'PENDING'
  AND t.status = 'ACTIVE'
FOR UPDATE OF u, t SKIP LOCKED;
```

This query is illustrative. Inside a short transaction, claim the update and create a lease/attempt; commit before calling Slack. Never hold row locks across a network request. After sending, persist the result in a separate transaction.

## 18. Preventing Duplicate Events with an Idempotency Key

An event source may resend the same progress event due to retries or consumer restarts. `event_key` must uniquely identify a business update, such as `RUN-4821:step:validate:completed`.

When receiving an event:

1. Validate `notification_id`, `event_key`, and `sequence`.
2. Insert the progress update with status `PENDING`.
3. If the unique constraint reports the event already exists, treat it as a duplicate and do not create a new update.
4. The worker sends the stored update.
5. Upon a successful response, save `message_ts` and status `SENT`.

Do not use message text as an idempotency key; two distinct events may produce identical text. Do not use an event timestamp as the unique key unless the source guarantees uniqueness.

## 19. Handling Timeouts and `UNKNOWN` Status

A critical scenario:

1. A worker calls `chat.postMessage` with `thread_ts = root_ts`.
2. Slack creates the reply.
3. The connection drops before the application receives the response.
4. The database does not yet have `message_ts`.

If retried immediately, the thread may receive two identical replies. Set the update to `UNKNOWN` and perform reconciliation before resending.

You can reconcile by calling `conversations.replies` with `channel` and `ts = root_ts`, then searching for the update's correlation marker among the replies. This requires appropriate conversation read scopes, complete pagination, and permission error handling. If exactly one matching reply is found, save its timestamp and transition to `SENT`. If not found or the result remains uncertain, keep `UNKNOWN` and continue reconciling with backoff.

Do not assume `event_key` is automatically stored by Slack as metadata. A marker in message text is only a controlled correlation aid; it is not a Slack-side idempotency guarantee. If the content cannot contain a marker, a different reconciliation strategy is required and manual handling must be accepted for ambiguous cases.

## 20. Handling Rate Limits and Retries

When Slack returns HTTP 429, read `Retry-After` and do not resend before that duration elapses. Retries require caps, backoff, and jitter to avoid multiple workers retrying simultaneously.

Error classification:

| Error | Action |
|---|---|
| `missing_scope` | Stop retrying; fix OAuth scopes/installation |
| `not_in_channel` | Stop retrying; check bot membership and routing |
| `channel_not_found` | Stop retrying; check workspace/channel mapping |
| `invalid_blocks` or invalid payload | Fix renderer/request before resending |
| HTTP 429 | Wait `Retry-After`, then retry with limits |
| HTTP 5xx or connection error with proof not sent | Retry per policy |
| Timeout after request may have reached Slack | `UNKNOWN`, reconcile before retrying |

Do not retry all exceptions the same way. Authentication, permission, and payload errors do not resolve themselves by waiting. Timeouts may carry side effects that already occurred; distinguish them from connection failures occurring before the request left the client.

## 21. Reply Broadcast Policy

Default to `reply_broadcast(false)` to keep updates contained inside the thread. Only use `true` for select milestones that the entire channel needs to see, such as:

- Incident recovered.
- Action required by all followers.
- Closing update with broad impact.

Do not broadcast every minor step. If the main channel receives too many broadcast replies, threads no longer reduce noise.

The broadcast policy should live in configuration or business logic rather than letting callers pass an unchecked boolean. You can allow broadcasting only when `update_type = FINAL` and severity meets the policy threshold.

## 22. Should the Root Message Be Updated?

The lab requires one parent message and replies in a thread. You can optionally extend this with `chat.update` to revise the summary in the root message, such as changing `Status: Handling` to `Status: Recovered`.

If you adopt this approach:

- Save `root_ts` from the start.
- Call `chat.update` with `channel` and `ts = root_ts`.
- Do not change the root timestamp.
- Continue posting progress milestones into the thread using `thread_ts = root_ts`.
- Serialize root updates so an older status does not overwrite a newer status.

This is an optional extension, not mandatory for the lab. Never use `chat.update` to create a reply; to add a reply, you must call `chat.postMessage` with `thread_ts`.

## 23. Testing the Gateway and Service

Write unit tests with a mocked `SlackThreadGateway` so no real Slack calls are made. Minimum tests:

1. Starting a notification calls `postRoot` exactly once.
2. `root_ts` is saved from the response and the thread transitions to `ACTIVE`.
3. A progress update calls `postReply` with the right `channel_id`.
4. `thread_ts` passed to the gateway always equals `root_ts`.
5. A reply before the root is ready is rejected or kept pending.
6. An event with the same `event_key` does not create a second reply.
7. Duplicate update sequences are rejected by the repository/database.
8. Update #3 is never sent before update #2.
9. `replyBroadcast` defaults to false.
10. An API response with `ok: false` does not mark the update `SENT`.
11. A timeout transitions the update to `UNKNOWN`.
12. When reconciliation finds the marker, it saves the right reply `ts`.
13. When the marker is not found, no blind retry happens.
14. A reply's `message_ts` never overwrites `root_ts`.

## 24. Example Unit Test Verifying the Right Thread

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;

class ProgressNotificationServiceTest {
    @Test
    void sendsEveryUpdateToTheRootThread() throws Exception {
        ProgressRepository repository = Mockito.mock(ProgressRepository.class);
        SlackThreadGateway gateway = Mockito.mock(SlackThreadGateway.class);
        ProgressRenderer renderer = Mockito.mock(ProgressRenderer.class);

        ThreadReference thread = new ThreadReference(
            "notif-1", "C123", "1797150000.000100", "ACTIVE", 0
        );
        when(repository.findByNotificationId("notif-1"))
            .thenReturn(Optional.of(thread));
        ProgressUpdate update = new ProgressUpdate(
            "notif-1", "RUN-4821:step:start", 1,
            "PROGRESS", "Started", "Inspection started"
        );
        when(repository.claimNextPendingUpdate("notif-1"))
            .thenReturn(Optional.of(new StoredProgressUpdate(update, "SENDING")));
        when(renderer.renderUpdate(Mockito.any()))
            .thenReturn("Update #1 — Inspection started");
        when(gateway.postReply("C123", "1797150000.000100",
                "Update #1 — Inspection started", false))
            .thenReturn(new SlackMessageRef("C123", "1797150100.000200"));

        ProgressNotificationService service = new ProgressNotificationService(
            repository, gateway, renderer
        );
        service.dispatchNextUpdate("notif-1");

        ArgumentCaptor<String> rootTs = ArgumentCaptor.forClass(String.class);
        verify(gateway).postReply(
            Mockito.eq("C123"), rootTs.capture(), Mockito.anyString(), Mockito.eq(false)
        );
        assertEquals("1797150000.000100", rootTs.getValue());
        verify(repository).markUpdateSent("RUN-4821:step:start", "1797150100.000200");
    }
}
```

The records, repository, and renderer in the example are lab models. When integrating into your project, adjust constructors and packages to match your codebase. The core intent of the test is verifying that the service retrieves the stored `root_ts`, uses it for the reply, and persists the reply's new `ts` on the update.

## 25. Testing the Gateway Against Slack Responses

In addition to service unit tests, test the SDK adapter or HTTP contract:

| Response/scenario | Expected outcome |
|---|---|
| `ok: true`, with `channel` and `ts` | Returns `SlackMessageRef` |
| `ok: false`, `not_in_channel` | Throws classified API rejection error |
| `ok: false`, `missing_scope` | Does not retry automatically |
| HTTP 429 | Saves `Retry-After`, routes to retry scheduler |
| Timeout after send | Marks `UNKNOWN` |
| `ok: true` but missing `ts` | Does not assume complete success; reconciliation |
| Reply request | Includes `thread_ts = root_ts` |
| Standard reply | `reply_broadcast = false` |

With the Web API, HTTP 200 does not guarantee the operation succeeded. Parse the JSON and verify `ok`. With the Slack Java SDK, verify `response.isOk()` and required fields.

## 26. Integration Testing in a Test Workspace

Run a real end-to-end trial:

1. Select a sandbox channel where the bot is a member.
2. Create a unique notification ID, such as `RUN-LAB-001`.
3. Call start and confirm only one root message appears.
4. Send three progress updates with sequences 1, 2, and 3.
5. Open the thread and verify all three replies appear under the root message.
6. Resend the sequence 2 event with the same `event_key`; verify no new reply appears.
7. Send the final update and confirm the notification reaches its terminal state.
8. Inspect the database to verify it retains `root_ts` and each reply's distinct `message_ts`.
9. Verify the main channel has no unexpected broadcast replies.

Do not rerun tests with the same ID if the repository does not support test data reset. Use a fresh correlation ID per run or clean up sandbox data per procedure.

## 27. Extension Exercise: Updating Root Status

After finishing the required parts, add root message updates:

- When started: `In progress`.
- On error: `Investigating` or `Needs support`.
- When finished: `Recovered` or `Failed`.

Call `chat.update` with `channel_id` and `root_ts`. Verify that replies continue routing to the same thread after the root is updated. Add a version/sequence check so an older update cannot overwrite a newer status.

## 28. Extension Exercise: Block Kit for the Root Message

Replace the plain root text with Block Kit:

- Header showing the job or incident name.
- Section showing status and environment.
- Fields showing owner, severity, and start time.
- Context showing a non-sensitive correlation reference.

Keep meaningful fallback `text` for screen readers and previews. Progress replies can remain simple text to reduce payload size and keep threads easy to scan.

## 29. Extension Exercise: Operator Replies

If you need to receive replies in the thread, subscribe to the Events API or Socket Mode. When receiving a message event:

1. Verify the signature if using the HTTP Events API.
2. Deduplicate by `event_id`.
3. Check that `channel` and `thread_ts` match the notification's `root_ts`.
4. Verify the user is authorized to perform the action.
5. Persist the reply event and update business state.
6. If a response is needed, post a new reply with the same `thread_ts = root_ts`.

Do not treat every message in the channel as a notification reply. Only process messages belonging to the right thread and workflow.

## 30. Acceptance Criteria

The lab is considered complete when:

- [ ] There is one root message per notification ID.
- [ ] The root response persists the exact `channel_id` and `root_ts`.
- [ ] All progress updates use `thread_ts = root_ts`.
- [ ] Each reply saves its own `message_ts`.
- [ ] Duplicate events do not create duplicate replies once already accepted.
- [ ] Sequences are processed in order.
- [ ] Replies do not broadcast by default.
- [ ] API rejections are not marked `SENT`.
- [ ] Ambiguous timeouts transition to `UNKNOWN` and have a reconciliation workflow.
- [ ] Tokens never appear in source code or logs.
- [ ] Destinations are resolved from an allowlisted configuration.
- [ ] Unit tests verify root/thread routing and idempotency.
- [ ] Integration tests verify the thread renders properly in a Slack sandbox.

## 31. Common Pitfalls

- **Sending every progress update as a root message:** clutters the channel and disconnects milestones.
- **Using the latest reply's `ts` as `thread_ts`:** replies no longer attach properly to the root thread.
- **Not saving `root_ts`:** workers do not know where to send subsequent updates.
- **Overwriting `root_ts` with a reply's `message_ts`:** loses the original thread identifier.
- **Sending a reply before the root is confirmed:** there is no valid timestamp for routing.
- **Missing idempotency key:** event retries create duplicate replies.
- **Multiple workers sending concurrently:** sequences can arrive out of order.
- **Retrying immediately after a timeout:** can create duplicate replies.
- **Broadcasting every reply:** spams the main channel.
- **Checking only HTTP 200:** the API can return `ok: false` in JSON.
- **Storing Slack timestamps as numbers:** risks losing precision.
- **Trusting caller-supplied `channel_id`:** can post to destinations outside the allowlist.

## 32. Expected Outcome

After running the lab, the test channel has one root message for `RUN-LAB-001`. Opening its thread displays the acceptance, inspection, remediation, and final outcome milestones in exact order. The database retains a single `root_ts` alongside separate `message_ts` values for each reply. Replaying the same progress event does not introduce a duplicate update in the thread.

```mermaid
flowchart TD
    A[Start RUN-LAB-001] --> B[Create one root message]
    B --> C[Save root_ts]
    C --> D[Progress event sequence 1]
    D --> E[Reply with thread_ts = root_ts]
    E --> F[Save reply message_ts]
    F --> G[Progress event sequence 2]
    G --> H[Reply with same root_ts]
    H --> I[Save next reply message_ts]
    I --> J[Final update in same thread]
    J --> K[Mark notification completed]
```

## 33. References

- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — creating root messages and threaded replies.
- [Slack API: Sending and scheduling messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/) — posting messages, replies, and broadcasts.
- [Slack API: `chat.update`](https://docs.slack.dev/reference/methods/chat.update/) — updating the root message in the extension exercise.
- [Slack API: `conversations.replies`](https://docs.slack.dev/reference/methods/conversations.replies/) — reading replies to reconcile uncertain outcomes.
- [Slack API: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/) — handling limits and HTTP 429.
- [Slack Java SDK](https://docs.slack.dev/tools/java-slack-sdk/) — calling the Slack Web API from Java.
