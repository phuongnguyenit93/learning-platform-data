# Boundary Between Application Durable Queues and SDK Queues

A reliable Slack notification system needs to know which notifications are waiting to be sent, which were sent, which need retries, and which must move to manual handling. That state belongs to the application. Internal queues, async schedulers, or rate-limit handlers inside the Java Slack SDK can assist with sending requests, but they should never be treated as durable storage for business notifications.

The crucial boundary is: **the application's durable queue manages the lifecycle and delivery commitment of notifications; the SDK executes Slack calls and whatever transport mechanisms the SDK version supports**. If an application merely drops a message into an in-memory executor or queue and considers it sent, a single restart or process crash can lose the notification.

## 1. Two types of queues solve two different problems

The application's durable queue preserves work across restarts, redeployments, or host failures. It stores enough data for workers to resume processing, track attempt counts, schedule retries, and record final outcomes. This queue can be implemented with a database outbox, a broker such as RabbitMQ/Kafka, or a queue service with durable persistence.

Queues or buffers at the SDK/client layer serve request execution. Depending on the library and configuration, this layer may include an async executor, connection pool, rate throttle, or wait/retry handling upon hitting rate limits. Those mechanisms are generally scoped to the running instance or process. Never assume they persist business notifications across restarts, expose queryable delivery status later, or coordinate rate limits across multiple instances.

| Criterion | Application durable queue | Internal SDK or HTTP client queue/buffer |
|---|---|---|
| Goal | Manage notification jobs and delivery lifecycle | Dispatch requests and transport them to Slack |
| Storage | Database or persistent broker | Typically memory, executor, or internal structures; library-dependent |
| Survives restarts | Yes, per system persistence policy | Not to be assumed; check the specific SDK contract |
| Business retries | Schedules, attempt counts, error classification, dead-lettering | May have technical retries within a single call |
| Status tracking | By event ID, recipient, destination, and delivery status | Usually reflects only the current in-flight request |
| Rate-limit scope | Can coordinate across workers/instances/workspaces | Usually scoped to the configured client or instance |
| Drop/resend decisions | Driven by application business policies | Driven by client technical rules if enabled |
| Reconciliation and audit | Retains required historical records | Does not replace business history |

The phrase "SDK queue" can refer to an SDK-provided executor, a rate limiter, or an application queue wrapping the SDK. Identify the exact component in use. The Java Slack SDK provides synchronous and asynchronous clients with configurable request handling; exact retry, executor, and rate-limit handler details depend on the version and client initialization. Never infer durability guarantees simply because an API includes the word `async` or `queue`.

## 2. The architecture needs a single source of truth for notification state

The application should own one durable record per delivery request. Workers read the record, render the payload, invoke the Slack adapter, and update the outcome. The SDK sits behind the adapter as a transport implementation detail.

~~~mermaid
flowchart TB
    E["Business event"] --> O["Transactional outbox / durable queue"]
    O --> W["Notification worker"]
    W --> V["Validate + route + render"]
    V --> A["Slack adapter"]
    A --> S["Java Slack SDK / HTTP client"]
    S --> API["Slack Web API"]
    API --> R["Response"]
    R --> U["Update durable status"]
    U --> O
    W -. "transient error" .-> D["Retry schedule"]
    D --> O
    W -. "unrecoverable error" .-> DLQ["Dead-letter / manual review"]
~~~

The durable queue answers:

- Which event needs sending and to whom?
- Which workspace, destination, and template does the message belong to?
- Is the job waiting, being processed by a worker, sent, or failed?
- When is it eligible to retry, and how many attempts have occurred?
- If it cannot recover automatically, who needs to review and redrive it?

The SDK answers request-layer questions:

- Was the request dispatched to the Slack endpoint?
- What response did Slack return?
- Did a rate limit or transport error occur?
- Has the sync/async call finished?

Do not treat the SDK's internal queue state as the source of truth for operational reporting. When the application needs to know whether Slack accepted an alert, read the durable state updated by the worker after receiving the response.

## 3. Writing to the outbox in the same transaction as business logic

When an event originates from a database transaction, the transactional outbox pattern avoids situations where a business update commits yet the application fails to enqueue the notification request.

For example, when a payment transitions to failed, write both the payment status and the outbox record in the same transaction:

~~~java
@Service
public class PaymentService {
    private final PaymentRepository payments;
    private final NotificationOutboxRepository outbox;

    @Transactional
    public void markPaymentFailed(
            String paymentId,
            String reasonCode) {

        Payment payment = payments.findById(paymentId)
            .orElseThrow();
        payment.markFailed(reasonCode);

        outbox.save(NotificationOutbox.pending(
            "payment-failed:" + paymentId,
            "payment-failed",
            "payment-alerts",
            Map.of(
                "paymentId", paymentId,
                "reasonCode", reasonCode
            )
        ));
    }
}
~~~

This illustrative example assumes both repositories participate in the same database transaction. Event IDs must be stable to prevent creating multiple requests for the same event if a business handler is invoked repeatedly. Never put bot tokens, webhook URLs, or cardholder data into outbox payloads. Workers can fetch authorized business display data via a reference key or use a sanitized snapshot.

If using a broker, the application can publish outbox rows to the broker via a dispatcher. Updating business state and publishing directly to a broker is not atomic by default; an outbox enables recovery if either operation fails. Even if the broker supports transactions or publisher confirms, reconciliation and duplicate-publish handling remain necessary.

## 4. Designing the durable queue record

A minimal record should carry enough data for a worker to resume after a process stop:

| Field | Purpose |
|---|---|
| **id** | Internal job ID |
| **event_id** | Stable ID preventing duplicate request creation |
| **workspace_id** | Target Slack workspace |
| **destination_key** | Allow-listed routing key |
| **template_key** | Content template to render |
| **payload** | Curated data snapshot or reference key |
| **status** | `pending`, `processing`, `retry_wait`, `sent`, or `dead` |
| **attempts** | Number of worker attempts |
| **available_at** | Time when the job becomes eligible to run |
| **lease_until** | Expiration of the current worker's processing ownership |
| **last_error_code** | Sanitized error code for diagnostics |
| **created_at / updated_at** | Creation and update timestamps |

Depending on the system, you can also store recipient ID, thread root timestamp, Slack message timestamp, template version, request correlation ID, and send timestamp. Never store access tokens or webhook URLs inside queue records. Workers must fetch credentials from a secret manager using verified workspace installations.

Choose payload storage deliberately:

- **Snapshot:** stores normalized fields captured at event time. Suitable when the message must reflect the state at occurrence time.
- **Reference:** stores the business record ID and reads the latest data at send time. Suitable when the message must reflect current state.
- **Hybrid:** stores a snapshot of critical fields plus a reference key to the full record.

Do not assume data read a few minutes later matches the data at event occurrence time. For instance, a ticket might have been reassigned before the worker sends. Choosing snapshot versus reference is a business decision.

## 5. Worker claims work and confirms only after Slack responds

Workers should not hold database transactions open across slow HTTP calls to Slack. Instead, claim a batch with a short lease, commit `processing` state, send outside the transaction, and then update the final state.

~~~java
@Component
public class SlackNotificationWorker {
    private final NotificationQueue queue;
    private final SlackNotificationSender sender;

    @Scheduled(fixedDelay = 1000L)
    public void poll() {
        List<QueuedNotification> jobs =
            queue.claimBatch("slack-worker", 20);

        for (QueuedNotification job : jobs) {
            deliver(job);
        }
    }

    private void deliver(QueuedNotification job) {
        try {
            SlackSendResult result = sender.send(job);
            queue.markSent(job.id(), result.channelId(), result.messageTs());
        } catch (SlackRateLimitedException ex) {
            queue.scheduleRetry(job.id(), ex.retryAt(), "ratelimited");
        } catch (SlackPermanentException ex) {
            queue.markDead(job.id(), ex.safeErrorCode());
        } catch (Exception ex) {
            queue.scheduleRetry(
                job.id(),
                queue.nextBackoff(job.attempts()),
                "temporary_delivery_error"
            );
        }
    }
}
~~~

This is an illustrative skeleton; exceptions and repositories are internal application components. The claim step must update leases atomically so two workers do not process the same record. With supporting databases, use **SELECT ... FOR UPDATE SKIP LOCKED**; with brokers, use acknowledgement/visibility timeouts per the broker's contract.

Only mark **sent** after receiving a Slack response confirming success, such as a Web API response with **ok: true**. Calling an async method and receiving a `Future`, or submitting a task to an executor, proves only that the async layer accepted the work—not that Slack received the message.

If a worker dies while `processing`, lease expiration lets another worker reclaim the job. Leases should exceed normal processing time or be renewed during long uploads/sends. If the lease is too short, two workers may send the same notification concurrently.

## 6. Async clients do not replace durable queues

Asynchronous clients prevent business threads from blocking directly on HTTP calls. However, async calls still depend on memory, executors, and process lifecycles.

Conceptual example:

~~~java
CompletableFuture<ChatPostMessageResponse> future =
    asyncMethods.chatPostMessage(request);

future.whenComplete((response, error) -> {
    if (error != null) {
        // Record failure outcome in the durable queue.
        return;
    }
    if (response.isOk()) {
        // Only now mark the job as sent.
    } else {
        // Classify response error and update queue.
    }
});
~~~

Actual client class names and async method signatures must be checked against the Slack SDK version in use. The core rule is API-independent: finalize the durable record only after the `Future` completes and its response is classified. Never mark `sent` immediately upon obtaining a `Future`.

If the application terminates before the callback fires, the `Future` may never finish. The queue record must remain in `processing` with a lease so it can recover. Upon callback completion, update the record with status/version guards so stale callbacks cannot overwrite another worker's outcome after a lease expires.

An application-managed executor wrapping the SDK does not become a durable queue either. A `ThreadPoolTaskExecutor` with an in-memory queue helps bound concurrent tasks, yet queued tasks are lost when the process stops. Use it strictly as a short-lived execution layer after claiming work from the durable queue.

## 7. Retry boundary between application and SDK

Retries can exist at two layers:

- **SDK/client retries:** handle certain transport failures or rate limits within a single call, if supported by the version and configuration.
- **Application retries:** return the notification job to a waiting state with a new scheduled run time, attempt count, and error history.

The two layers need an explicit contract. If the SDK already waits on **Retry-After** and retries inside a single call, the worker should not simultaneously schedule another job retry for that same request before the call finishes. Conversely, if the SDK returns a rate-limit error to the application, the worker must schedule the retry per Slack's requested delay.

| Scenario | SDK/client layer | Application layer |
|---|---|---|
| HTTP 429 | May wait/retry if configured | If error surfaces, persist retry time per `Retry-After` |
| HTTP 5xx or network error | May perform bounded retries depending on client | Decides whether the job retries and caps total attempts |
| Missing scope or revoked token | Cannot self-heal permissions | Marks config error, halts auto-retries, alerts admins |
| Channel missing/inaccessible | Cannot self-heal routing | Transitions to destination-fix state or dead-letter |
| Invalid payload | Never retry identical payload | Records error and requires template/data fix |
| Timeout after sending | Client cannot always tell if Slack created the message | Records unknown status and reconciles before resending |

Check the documentation and configuration of your pinned Java Slack SDK version to verify which handlers auto-retry, under what conditions, and with what maximum wait. Avoid stacking uncoordinated retry layers: one SDK call might attempt several retries while the worker retries the entire job multiple times, multiplying total requests.

## 8. Error classification and durable retry policies

The application queue should persist retry schedules and failure reasons. A baseline policy:

| Error category | Handling |
|---|---|
| HTTP 429 / `ratelimited` | Set `available_at` per `Retry-After`, optionally adding jitter after minimum time |
| HTTP 5xx | Exponential backoff with jitter, capped attempts |
| Timeout/dropped connection | Bounded retry; if Slack might have received it, mark unknown state for reconciliation |
| `invalid_auth`, `token_revoked` | Halt sending for that installation and require credential renewal |
| `missing_scope` | Move to permission-repair state; do not retry repeatedly |
| `channel_not_found`, `not_in_channel` | Fix destination or membership before redriving |
| `invalid_blocks`, `msg_too_long` | Fix payload/template; do not retry verbatim content |

Backoff can scale with attempt count—such as 5 seconds, 15 seconds, 45 seconds, 2 minutes—up to a maximum cap. These are only examples; tune according to SLOs and urgency. For 429s, never schedule retries earlier than `Retry-After`.

When attempts are exhausted, transition the job to **dead** or a dead-letter queue, preserving error codes and sanitized diagnostics. Establish a workflow to review, fix root causes, and perform controlled redrives. Never delete failed jobs immediately, as doing so destroys auditability and troubleshooting data.

## 9. Delivery semantics: at-least-once and duplicate risks

Between the database/broker and Slack, there is no atomic distributed transaction spanning both message delivery and queue acknowledgment. Consequently, the following can happen:

1. Worker calls Slack.
2. Slack creates the message successfully.
3. Connection drops before the worker receives the response or persists `sent`.
4. Lease expires and the job is retried.
5. Recipients see two messages for the same event.

This is why systems generally target **at-least-once delivery**: never silently drop work, while accepting that ambiguous failures require reconciliation to curb duplicates. Never claim exactly-once merely because a queue supports acknowledgments.

Reduce duplicates by:

- Generating stable event IDs and enforcing unique constraints at enqueue time.
- Persisting individual send statuses and Slack timestamps when present.
- Including a recognizable event reference inside messages.
- For endpoints supporting deduplication keys or client message IDs, using them strictly per method documentation and limitations; do not assume every endpoint supports them.
- Reconciling timed-out requests before redriving when message lookup is possible.

Enqueue-time idempotency stops one business event from spawning multiple jobs. It does not by itself ensure Slack displays only one message when a worker loses a response. Those are two separate concerns.

## 10. Rate limits across multiple workers or instances

Slack rate limits apply per method and corresponding workspace/token rules. A limiter living inside one SDK client can only throttle requests seen by that client. If an application runs multiple pods, each with its own client and limiter, aggregate traffic can still exceed shared limits.

A durable queue lets the application coordinate rates before calling the SDK:

- Cap jobs claimed per polling cycle.
- Cap concurrency per workspace or installation.
- Enforce separate quotas per API method group when needed.
- Prioritize critical alerts ahead of periodic reports.
- Shed load when Slack returns 429 by updating job availability times.
- Cap in-flight requests so executor/connection pools are not exhausted.

To coordinate across multiple instances, use a distributed rate limiter, per-workspace leases, or queue partitioning by installation. Never rely on static fields or per-JVM semaphores for cluster-wide throttling.

Example grouping:

| Job tier | Policy |
|---|---|
| P1: critical incident alerts | High priority, still honoring Slack rate limits |
| P2: ticket updates | Normal pace, may coalesce repeated updates |
| P3: periodic reports | May be deferred or batched as queue grows |

Do not add more workers to clear a queue backlog caused by Slack rate limits. Raising concurrency in that situation produces even more 429s and prolongs the backlog.

## 11. Backpressure and memory bounds

Durable queues can buffer work safely in the database/broker, whereas executors and HTTP clients must bound in-flight tasks in memory. Never load the entire queue into a giant list or pull every payload onto the heap.

Measures:

- Claim small batches, e.g., 10–50 jobs depending on payload size and worker capacity.
- Cap executor queue capacity.
- When the executor is full, pause claiming new jobs rather than queueing more tasks.
- Stream large files; never retain multiple byte-array copies on the heap.
- Monitor oldest job age, backlog depth, and wait times.
- Apply per-workspace limits so one rate-limited installation does not starve all tenants.

Backpressure must push back all the way to work acquisition. If the executor lacks capacity, leave jobs in the durable queue for the next claim cycle. Never pull jobs out into an unbounded in-memory queue only to discover system overload afterward.

## 12. Delivery order and updating the same thread

An event may produce a root message followed by multiple replies. If multiple workers process in parallel, replies can arrive before the root message or out of order. Store the relationship between event ID, channel ID, and root timestamp, and partition or lock by an appropriate routing key.

For example:

- The incident's root message is sent and Slack returns a timestamp.
- The worker saves the root timestamp alongside the event ID.
- Subsequent updates are ordered by sequence number and share the same thread timestamp.
- Update N runs only after update N-1 completes or resolves under error policy.

Never substitute an application-generated timestamp for the Slack-returned timestamp. If sending the root message times out and it is unknown whether Slack created it, do not create a second root message before reconciling.

When strict ordering is unnecessary, updates can dispatch independently, provided messages carry event timestamps and sequence/correlation IDs so recipients can follow the timeline.

## 13. Graceful shutdown and recovery after restart

When Spring Boot receives a shutdown signal:

1. Stop claiming new jobs.
2. Allow in-flight calls to finish within a configured shutdown grace period.
3. Persist success/failure outcomes if responses arrive.
4. Leave incomplete jobs in `processing` with active leases so another worker can reclaim them upon expiration.
5. Never purge queues or mark `sent` merely because tasks were handed to an executor.

Shutdown timeouts must align with HTTP timeouts and lease durations. If the app shuts down faster than request timeouts, workers may fail to save results. If leases expire while an old request is still running, another worker may send duplicates. Use adequately sized leases, heartbeats/renewals where needed, and owner/version checks on status updates.

After restarting, workers read only `pending`, due `retry_wait`, and expired-lease `processing` jobs. Never depend on in-memory task lists left behind before shutdown.

## 14. Example boundary between queue and Slack adapter in Spring

Define a sender interface so the queue layer stays free of SDK details:

~~~java
public interface SlackTransport {
    SlackSendResult send(SlackOutboundMessage message)
        throws SlackTransportException;
}

public record SlackOutboundMessage(
    String workspaceId,
    String destinationKey,
    String text,
    String threadTs,
    String eventId
) {}

public record SlackSendResult(
    String channelId,
    String messageTs
) {}
~~~

Adapter using the Java Slack SDK:

~~~java
public class SlackSdkTransport implements SlackTransport {
    private final SlackMethodsClientProvider clients;
    private final SlackDestinationResolver destinations;

    @Override
    public SlackSendResult send(SlackOutboundMessage message) {
        String channelId = destinations.resolve(
            message.workspaceId(),
            message.destinationKey()
        );
        MethodsClient methods = clients.forWorkspace(message.workspaceId());

        ChatPostMessageRequest.Builder request =
            ChatPostMessageRequest.builder()
                .channel(channelId)
                .text(message.text())
                .unfurlLinks(false)
                .unfurlMedia(false);

        if (message.threadTs() != null) {
            request.threadTs(message.threadTs());
        }

        ChatPostMessageResponse response =
            methods.chatPostMessage(request.build());

        if (!response.isOk()) {
            throw SlackTransportException.from(response.getError());
        }
        return new SlackSendResult(channelId, response.getTs());
    }
}
~~~

Providers, resolvers, and exceptions in this example are internal components. The snippet emphasizes the boundary: the adapter sends a prepared message; it does not manage backlogs, retry schedules, or dead-lettering. The worker invokes the adapter and updates the durable queue with the outcome.

Do not place claim/ack logic inside the Slack adapter. If an adapter internally enqueues a task into an executor and returns "success", name that status `accepted-for-execution` or `queued-in-memory`, never `sent`.

## 15. Monitoring queues and SDK separately

Both layers need separate metrics to pinpoint where backlogs form:

| Metric group | Examples | Question answered |
|---|---|---|
| Durable queue | `pending` count, oldest job age, retry count, dead count | How many notifications remain unprocessed by the app? |
| Worker | claimed jobs, processing duration, lease expiry, worker concurrency | Are workers fetching and processing work steadily? |
| SDK/HTTP | request latency, timeouts, 429s, 5xxs, in-flight requests | Are Slack calls slow or throttled? |
| Delivery | success rate, failure category, duplicate suspicion | How many notifications has Slack accepted? |

Never attach tokens, webhook URLs, message text, or recipient emails to metric labels. Use sanitized workspace/destination keys and bounded-cardinality error codes.

Diagnostic scenarios:

- **Queue growing, normal SDK latency:** workers lack capacity, fail to claim jobs, or hit mapper errors.
- **Queue growing with 429s:** send rate exceeds limits; throttle per workspace/method.
- **Low queue, growing SDK in-flight:** executor or client is holding too many open requests.
- **Dead-letters rising due to `missing_scope`:** fix installation/scopes rather than scaling workers.
- **Oldest job age rises after deploy:** inspect worker lifecycle, leases, and graceful shutdown.

## 16. Testing boundaries and failure scenarios

Test the durable queue layer using a real test database/broker or appropriate test containers; test the Slack adapter using mock clients or HTTP stubs. You do not need to call production Slack to prove transactions, leases, or retry schedules.

Essential test cases:

1. Business transaction rolls back, so outbox record also rolls back.
2. Business transaction commits, and outbox record survives restart.
3. Two workers claiming concurrently never obtain the same active lease.
4. Worker dies during processing; job is reclaimed after lease expiration.
5. Adapter returns `ok: true`; only then does worker mark `sent`.
6. Async SDK returns a `Future`; queue does not mark `sent` before the `Future` completes successfully.
7. HTTP 429 is scheduled per `Retry-After`.
8. `missing_scope` and `invalid_auth` do not retry continuously.
9. Post-send timeout produces an unknown status for reconciliation.
10. Re-enqueueing the same event ID does not create two jobs when unique constraints are configured.
11. Full executor causes worker to stop claiming more jobs.
12. Shutdown does not lose incomplete work.
13. Multiple instances share per-workspace rate limits.
14. One workspace hitting 429 does not stall other workspaces.
15. Dead-lettered jobs can be inspected and redriven after fixing the root cause.

Real Slack integration tests should run only against a sandbox workspace, test channel, and synthetic messages. Verify both `ok` responses and returned Slack timestamps.

## 17. Checklist for choosing the right boundary

- [ ] Every notification request has a durable record before a worker dispatches it.
- [ ] Business state and outbox are written in the same transaction where applicable.
- [ ] Queue stores event ID, destination/template key, and status—never secrets.
- [ ] Workers claim via leases or acknowledgments with recovery mechanisms.
- [ ] Marked `sent` only after Slack confirms success in its response.
- [ ] Async `Future` or executor acceptance is never treated as delivery success.
- [ ] SDK retries and application retries are bounded and do not multiply attempts unexpectedly.
- [ ] HTTP 429 honors `Retry-After`.
- [ ] Configuration errors route to repair states or dead-lettering.
- [ ] Handling exists for uncertain timeouts and duplicate message risks.
- [ ] Rate limits coordinate per workspace across multiple instances.
- [ ] Backpressure bounds batch sizes, concurrency, and memory.
- [ ] Shutdown and restart do not drop queued work.
- [ ] Queue, worker, SDK, and delivery metrics are tracked independently.

The application's durable queue owns business commitments and delivery tracking. The SDK handles calling Slack per the library's API and transport mechanics. Keeping this boundary crisp ensures restarts, rate limits, network failures, or scaling workers never loses track of notifications still waiting to be delivered.
