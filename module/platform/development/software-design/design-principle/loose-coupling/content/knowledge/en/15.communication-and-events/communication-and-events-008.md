# Handling One Recipient's Failure Without Ambiguating the Overall Flow Outcome

An event can be delivered to multiple recipients: a notification service, an analytics system, a reporting data store, a search system, or another business service. Recipients typically vary in purpose and criticality. When one recipient fails, the system must preserve the results of recipients that succeeded, identify clearly which recipient needs retrying, and report what state the overall workflow is in.

If all outcomes are collapsed into a single boolean success/failure, a localized error can obscure the overall outcome. For example, an email was sent successfully, yet the analytics consumer timed out. If the publisher reports the entire event failed, operators might not know the email was already sent and risk sending duplicates on retry. If the publisher reports success merely because it emitted the message, the team might assume all consumers finished even though a critical recipient has not processed it.

This lesson explains how to separate event publication outcomes from individual recipient processing outcomes, isolate failures, classify criticality levels, track per-consumer status, and retry and recover without losing the meaning of the overall business flow.

## 1. Separating Event Publication Outcomes from Processing Outcomes

### 1.1. One Event Can Have Multiple Independent Recipients

Suppose when an order is confirmed, the system emits OrderConfirmed to three recipients:

- Notification Service sends a confirmation email.
- Analytics Consumer updates sales metrics.
- Search Indexer updates order status to support lookups.

Recipients can process independently and finish at different times. The publisher does not necessarily have to wait for every consumer to finish before returning a response for the order-confirmation request.

~~~mermaid
flowchart TD
    A[Order confirmed] --> B[Publish OrderConfirmed]
    B --> C[Notification Consumer]
    B --> D[Analytics Consumer]
    B --> E[Search Index Consumer]
    C --> F[Notification delivery status]
    D --> G[Analytics update status]
    E --> H[Search index update status]
~~~

One consumer failing does not mean the other consumers must be canceled or rerun. Each recipient needs its own status and recovery policy.

### 1.2. Three Outcomes to Keep Separate

Distinguish at least three outcomes:

1. **Event publication or recording outcome:** was the event accepted by the event bus, broker, or outbox?
2. **Per-recipient delivery outcome:** was the message delivered to the corresponding consumer or handler?
3. **Per-recipient processing outcome:** did the consumer complete its business task?

For example, the order-confirmation API can return success once the transaction saving the order and outbox record commits. That proves the event was durably recorded for subsequent emission; it does not prove the email was sent, reports were updated, or the search index is synced.

Similarly, a broker acknowledging a message usually only confirms the broker accepted the message under its guarantees. It does not prove the consumer finished processing.

### 1.3. Do Not Use One Status for All Levels

A simple status like SUCCESS or FAILED cannot describe fan-out. Separate statuses can be used:

| Scope | Example Statuses | Meaning |
|---|---|---|
| Event publication | PENDING, RECORDED, PUBLISHED, PUBLISH_FAILED | RECORDED means durably stored in outbox; PUBLISHED means broker accepted the message |
| Consumer delivery | READY, DELIVERED, RETRYING, DEAD_LETTER | Where the message stands in the delivery lifecycle |
| Consumer processing | PROCESSING, PROCESSED, FAILED, SKIPPED | Whether the recipient completed its task |
| Business workflow | COMPLETED, COMPLETED_WITH_WARNINGS, AWAITING_RECOVERY, MANUAL_REVIEW | What state the overall business workflow is in |

Status names can vary by system. What matters is not equating PUBLISHED with PROCESSED, or one consumer's error with failure of the entire workflow.

## 2. Identifying Required vs. Optional Recipients

### 2.1. Not Every Consumer Has the Same Criticality

A consumer may be:

- **Required for business invariants:** the workflow cannot complete unless the consumer has confirmed a necessary action.
- **Required for eventual consistency:** the primary business outcome is complete, yet a related system must eventually synchronize.
- **Optional or supporting:** errors can be recorded and handled later without altering the primary business outcome.
- **Observability or analytics:** consumers serving telemetry, reporting, or analytics should generally not fail the primary transaction.

For example, if the system requires stock reservation and payment approval before confirming an order, those are required steps of the workflow. Sending an email after confirmation may be an asynchronous supporting task. Do not treat both identically merely because both are triggered by an event.

### 2.2. Classify by User Commitments and Business Rules

Ask:

1. If this recipient fails to process, is the outcome the user just requested still valid?
2. Can the primary business operation complete while this recipient is processed later?
3. Does the recipient own an invariant that must be protected before the workflow changes state?
4. Can it be retried independently without duplicating effects in other recipients?
5. When automatic recovery fails, who is responsible for handling it?

Examples:

| Recipient | Potentially Appropriate Classification | Reason |
|---|---|---|
| Inventory Reservation during order placement | Required before confirmation | Cannot confirm order if reservation conditions are unmet |
| Payment Authorization in prepaid checkout | Required before confirmation | Payment result directly governs business validity |
| Order confirmation email | Usually a post-confirmation supporting task | Email failure does not necessarily invalidate a confirmed order |
| Analytics Consumer | Optional with respect to primary transaction | Can be updated later from persisted events |
| Search Indexer | Usually eventual consistency | Can resynchronize without altering source data |

This classification must reflect real product commitments. If a business rule guarantees the customer receives a confirmation code through a specific channel before completion, that channel can become a required condition. There is no universal rule that email, analytics, or search are always optional.

### 2.3. Separate Required Steps from Notification Events

If the publisher needs a consumer to return a result to decide whether to continue, that is likely a command or request/response rather than a pure notification event.

- **Command:** asks a responsible party to perform an action; usually has a clear owner.
- **Event:** announces that something happened; can have multiple independent consumers.
- **Workflow / Process Manager:** coordinates required steps and persists workflow state.

Do not use fan-out events to disguise a required synchronous call. If Inventory or Payment outcomes determine whether an order can be confirmed, model that step explicitly in the workflow with clear results.

## 3. Isolating Each Recipient's Failure

### 3.1. Do Not Let One Error Stop Independent Recipients

With synchronous in-process fan-out, using `Promise.all` causes the aggregate Promise to reject as soon as one handler rejects. Other handlers may keep running, yet the caller does not get a complete report cleanly that way.

`Promise.allSettled` waits for all handlers to finish and preserves each recipient's individual outcome:

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
};

type Recipient = {
  id: string;
  required: boolean;
  handle(event: OrderConfirmed): Promise<void>;
};

type RecipientResult =
  | {
      recipientId: string;
      required: boolean;
      status: "PROCESSED";
    }
  | {
      recipientId: string;
      required: boolean;
      status: "FAILED";
      errorCode: string;
    }
  | {
      recipientId: string;
      required: boolean;
      status: "UNKNOWN";
      errorCode: string;
    };

async function dispatchInProcess(
  event: OrderConfirmed,
  recipients: Recipient[],
): Promise<RecipientResult[]> {
  const settled = await Promise.allSettled(
    recipients.map((recipient) => recipient.handle(event)),
  );

  return settled.map((result, index) => {
    const recipient = recipients[index];

    if (result.status === "fulfilled") {
      return {
        recipientId: recipient.id,
        required: recipient.required,
        status: "PROCESSED",
      };
    }

    return {
      recipientId: recipient.id,
      required: recipient.required,
      ...classifyError(result.reason),
    };
  });
}

function classifyError(
  error: unknown,
): { status: "FAILED" | "UNKNOWN"; errorCode: string } {
  if (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    error.code === "TIMEOUT_AFTER_SEND"
  ) {
    return {
      status: "UNKNOWN",
      errorCode: "TIMEOUT_RESULT_UNKNOWN",
    };
  }

  if (error instanceof Error) {
    return { status: "FAILED", errorCode: "HANDLER_FAILURE" };
  }

  return { status: "FAILED", errorCode: "UNKNOWN_FAILURE" };
}
~~~

Each result is tied to a recipient ID. When one handler fails, successful results remain preserved. The dispatcher should not retry the entire list merely because one handler failed.

This example illustrates in-process fan-out. It does not automatically provide durable storage, retries across process restarts, or cross-service delivery guarantees. For distributed systems, persist per-event and per-consumer state or use a broker with appropriate semantics.

`Promise.allSettled` still waits for every handler to finish. If a handler can hang indefinitely, use per-handler deadlines, concurrency limits, and cancellation policies, or move it to a separate worker/queue. Simply racing with `Promise.race` to report a timeout does not stop the underlying work; the handler may still cause side effects after the caller timed out. When a side effect's outcome is unclear, record UNKNOWN and reconcile before retrying.

### 3.2. Do Not Fake One Transaction Across Independent Systems

A local database transaction cannot roll back an email already sent, a message accepted by a broker, or a commit already executed in another service.

If three consumers run sequentially and the third fails, you cannot assume the first two effects can be undone by throwing an exception in the publisher.

Define consistency boundaries clearly:

- Local transactions protect changes belonging to the same database transaction.
- Outbox records events alongside source data changes.
- Consumers process messages in their own transactions.
- Sagas or compensating actions handle multi-step workflows needing business recovery.
- Supporting tasks can retry independently without rolling back the primary outcome.

Never label an entire fan-out atomic unless the underlying platform actually provides that guarantee.

### 3.3. Persist Per-Consumer Outcomes

For critical or long-lived tracked consumers, you can store a delivery record per event-and-recipient pair:

| event_id | recipient_id | status | attempts | last_error |
|---|---|---|---:|---|
| evt-501 | notification | PROCESSED | 1 | |
| evt-501 | analytics | RETRYING | 2 | TEMPORARY_TIMEOUT |
| evt-501 | search-index | PROCESSED | 1 | |

This record shows precisely which recipients finished and which still need processing. When analytics retries, notification and search-index do not rerun simply because they belong to the same event.

A separate delivery table is not always required if the broker or platform already tracks equivalent state. Yet the system must have a reliable source of truth for each consumer's progress.

## 4. Determining the Overall Flow Outcome Explicitly

### 4.1. Overall Outcome Depends on Business Policy

Once individual recipient outcomes are known, apply policy to determine the workflow state. Examples:

- All required recipients finished, optional ones may still be retrying: COMPLETED or COMPLETED_WITH_WARNINGS depending on commitments.
- A required recipient has a transient error: AWAITING_RECOVERY.
- A required recipient has an unrecoverable error: MANUAL_REVIEW or FAILED per business rules.
- Only optional recipients failed: primary business operation can complete, while preserving warnings and retry tasks.
- Event has not yet been durably recorded: workflow must not claim the event was published successfully.

Example status-aggregation function:

~~~ts
type FlowStatus =
  | "COMPLETED"
  | "COMPLETED_WITH_WARNINGS"
  | "AWAITING_RECOVERY"
  | "PENDING_RECONCILIATION"
  | "MANUAL_REVIEW";

function summarizeRecipients(
  results: RecipientResult[],
): FlowStatus {
  const requiredUnknown = results.some(
    (result) => result.required && result.status === "UNKNOWN",
  );

  const requiredFailures = results.some(
    (result) => result.required && result.status === "FAILED",
  );

  const optionalFailures = results.some(
    (result) => !result.required && result.status !== "PROCESSED",
  );

  if (requiredUnknown) {
    return "PENDING_RECONCILIATION";
  }

  if (requiredFailures) {
    return "AWAITING_RECOVERY";
  }

  if (optionalFailures) {
    return "COMPLETED_WITH_WARNINGS";
  }

  return "COMPLETED";
}
~~~

In real implementations, distinguish retryable required errors from permanent ones. Once retries are exhausted or an unprocessable error occurs, status can transition to MANUAL_REVIEW. The function above illustrates general policy; it does not replace workflow-specific rules.

### 4.2. Do Not Arbitrarily Collapse Consumer Outcomes into HTTP Results

For example, the order-confirmation API might return:

~~~json
{
  "orderId": "order-42",
  "businessStatus": "CONFIRMED",
  "eventStatus": "RECORDED",
  "followUpStatus": "PENDING",
  "correlationId": "corr-901"
}
~~~

This response clearly states the order is confirmed, the event is durably recorded in the outbox, and follow-up tasks are still pending. It does not falsely claim the broker accepted the message or that all consumers finished.

If the API only needs to return the primary business result, it can return the order status plus a tracking ID for querying progress. Do not force an HTTP request to wait on every consumer if those consumers are designed asynchronously.

### 4.3. Unknown Outcomes Must Be Represented as Unknown

A timeout when invoking a consumer does not prove the consumer did not process it. The consumer may have committed data while the response or ack was lost.

Therefore, avoid turning timeouts into definitive FAILED states or automatically marking PROCESSED. Use statuses like DELIVERY_UNKNOWN or PENDING_RECONCILIATION until lookups or safe retries determine the outcome.

Similarly, a publisher timing out while sending a message may not know whether the broker received it. Use stable message IDs, idempotency, or outbox/broker state queries to prevent duplicate effects on resend.

## 5. Retrying Only Failed Recipients

### 5.1. Classify Errors Before Retrying

Not every error can be fixed by retrying:

| Error Type | Examples | Typically Appropriate Handling |
|---|---|---|
| Transient | Timeout, connection reset, HTTP 503 | Retry with backoff and limits |
| Rate limited | HTTP 429 | Honor Retry-After or backoff |
| Data error | Bad schema, missing required field | Stop blind retries; move to dead-letter or investigate |
| Business error | Consumer rejects due to invalid state | Route to business branch or manual handling |
| Unknown outcome | Request timed out after send | Query or retry with idempotency key |
| Config/auth | Expired credentials, permission denied | Alert operations; do not loop retries until config is fixed |

Retries should target only the failed recipient. Do not rebroadcast the entire fan-out if other recipients already completed.

### 5.2. Backoff, Limits, and Jitter

A retry policy typically includes:

- Maximum number of attempts.
- Increasing wait intervals between attempts.
- Jitter to prevent many consumers retrying simultaneously.
- Overall deadline or maximum message retention time.
- Criteria for moving to dead-letter or manual review.

For example, a consumer might retry after 1 second, 2 seconds, 4 seconds, scaling up to a cap. Actual values should match latency, SLA, and provider policies.

Never retry a data-error message infinitely. A poisoned or invalid message can cause a consumer to fail continuously and back up queues.

### 5.3. Dead-Letter Queues and Recoverability

When a message exceeds retry policy, move it to a dead-letter queue (DLQ) with metadata:

- Event ID and recipient ID.
- Attempt count.
- Timestamp of most recent error.
- Classified error code.
- Correlation ID and schema version.
- Appropriately protected reference to the payload.

A DLQ is not a place to forget errors. Establish processes for alerting, root-cause analysis, fixing data or adapters, and controlled replay. Replays must preserve event identity or create distinct attempt identities by design to avoid duplicates.

## 6. Ensuring Safe Duplicate Processing

### 6.1. Why Can a Consumer Receive the Same Event Multiple Times?

Common scenarios:

- Consumer finished processing but crashed before acking.
- Broker missed the ack and redelivered the message.
- Publisher resent because it did not know whether the prior send succeeded.
- Operator replayed messages from the DLQ.
- Worker retried after a timeout.
- A consumer group rebalanced assignments and uncommitted messages were reprocessed.

Thus, many distributed systems provide at-least-once delivery. Never assume an event is processed only once by default.

### 6.2. Idempotency by Event and Consumer

Each consumer should define a suitable idempotency key, usually event ID combined with consumer ID or action type. Recording completion must coordinate with the business effect.

~~~ts
interface Inbox {
  executeOnce(
    consumerId: string,
    eventId: string,
    work: () => Promise<void>,
  ): Promise<"EXECUTED" | "ALREADY_PROCESSED">;
}

interface AnalyticsRepository {
  recordOrderConfirmed(orderId: string): Promise<void>;
}

class AnalyticsConsumer {
  constructor(
    private readonly inbox: Inbox,
    private readonly analytics: AnalyticsRepository,
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    await this.inbox.executeOnce(
      "analytics-order-confirmed",
      event.eventId,
      async () => {
        await this.analytics.recordOrderConfirmed(event.orderId);
      },
    );
  }
}
~~~

Inbox implementations must ensure claiming the event and recording processing occur atomically via a transaction or appropriate synchronization. Checking `hasProcessed` and recording in separate operations can create a race when two workers receive the same event concurrently.

If the consumer calls an external provider, pass a consumer idempotency key when supported. Do not rely on the inbox database alone to guarantee a remote external effect happens only once if the two operations lack coordination.

### 6.3. Idempotency Does Not Mean Ignoring Every Repetition

The same event can be redelivered and should be ignored after succeeding once. Yet a new event sharing the same order ID can still be a legitimate new business change. Deduplication keys must be based on event or action identity, not solely on entity ID.

## 7. Preserving Ordering and Consistent State

### 7.1. A Slow Consumer Need Not Block Other Consumers

If a broker uses a single shared queue with one sequential worker, a failing first message can block subsequent messages. When recipients have independent requirements, separate subscriptions or consumer groups can decouple progress.

Examples:

- Notification Consumer has its own backlog.
- Analytics Consumer has its own offset.
- Search Index Consumer has its own retries/DLQ.

This keeps a slow consumer from stalling others. However, splitting queues or groups must weigh ordering, operational overhead, and replayability.

### 7.2. Preserve Ordering Within the Needed Scope

Some consumers need events ordered per aggregate. For example, OrderCreated must apply before OrderConfirmed.

You can use a partition key by `orderId`, aggregate sequence/version numbers, or precondition state checks before applying. There is no need to serialize every event system-wide; that unnecessarily reduces throughput.

If an older event arrives after a newer one, the consumer should detect the stale version and act per contract: skip, retry later, or reconcile. Never silently overwrite newer state with older data.

### 7.3. One Consumer's Failure Must Not Lose Another Consumer's Progress

Each consumer needs its own checkpoint or processing status. Sharing a single offset across multiple independent tasks means one failing consumer can force all tasks to replay or make it impossible to tell which completed.

Separating progress keeps retries properly scoped and simplifies incident investigation.

## 8. Using Outbox and Inbox to Track Fan-Out Durably

### 8.1. Publisher-Side Transactional Outbox

When primary business data and events must be recorded consistently, persist the event to an outbox in the same transaction as source data:

1. Update order status.
2. Write the OrderConfirmed record to the outbox.
3. Commit transaction.
4. Publisher reads outbox and emits the message.
5. Mark record published or save retry status.

If the publisher stops after the broker receives the message yet before updating outbox status, the message may be resent. Thus consumers still need idempotency.

Outbox prevents scenarios where data commits without any event ever recorded for publication. It does not guarantee every consumer has already processed the event.

### 8.2. Consumer-Side Inbox

The inbox records events received and processed by a consumer. It prevents duplicates and provides processing history. If a consumer executes multiple steps, it can store distinct statuses such as RECEIVED, PROCESSING, PROCESSED, RETRYING, and DEAD_LETTER.

Not every service needs to share the same inbox database. Each consumer can own its state store; what matters is clear ownership and processing semantics.

### 8.3. Delivery Ledger When Per-Recipient Status Is Needed

A fan-out system can maintain an event-recipient status table or store:

~~~text
event_id       recipient_id       status       attempts
evt-501        notification       PROCESSED    1
evt-501        analytics          RETRYING     2
evt-501        search-index       PROCESSED    1
~~~

A delivery ledger is useful when product or operations must answer: which consumer has processed, which is still pending, and which event needs intervention.

Store only necessary information. Payloads may contain sensitive data; prefer storing references, error codes, and metadata instead of duplicating full payloads unnecessarily.

## 9. Handling a Required Recipient Failure in a Business Workflow

### 9.1. Do Not Blindly Roll Back Successful Parties

Suppose an order confirmation workflow requires reserving stock, authorizing payment, and saving the order. These steps are business-coupled. If payment succeeds yet saving the order fails, define compensating actions such as voiding authorization or reconciling.

Conversely, if a notification email fails after the order is already confirmed, do not automatically cancel the order just to make every consumer succeed together. The two tasks differ in meaning and reversibility.

### 9.2. Process Manager or Saga Holds Workflow State

For required steps across multiple services, a process manager can track:

- Completed steps.
- Steps currently waiting or retrying.
- Failed steps and error categories.
- Compensating actions needed.
- Final state or state awaiting manual handling.

Example state machine:

~~~mermaid
stateDiagram-v2
    [*] --> RESERVING
    RESERVING --> AUTHORIZING: Reservation succeeded
    RESERVING --> REJECTED: Reservation rejected
    AUTHORIZING --> CONFIRMING: Payment authorized
    AUTHORIZING --> COMPENSATING: Payment declined or unrecoverable
    CONFIRMING --> COMPLETED: Order confirmed
    CONFIRMING --> COMPENSATING: Confirmation failed
    COMPENSATING --> MANUAL_REVIEW: Compensation unresolved
    COMPENSATING --> FAILED: Compensation completed
    COMPLETED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

This diagram illustrates the required steps. Notification or Analytics can continue running after COMPLETED with their own statuses; they do not need to sit inside the saga if they do not govern order invariants.

### 9.3. Distinguish Business Completion from Supporting-Task Completion

An order can be COMPLETED in the domain while notification is still RETRYING. This is not a contradiction if the two statuses describe different scopes.

Example operational report:

- Business status: COMPLETED.
- Notification status: RETRYING.
- Analytics status: PROCESSED.
- Search index status: PROCESSED.

Operators immediately see the order is confirmed and only the notification task needs attention. Never downgrade the order status to FAILED merely because an email could not be sent.

If the product guarantees email delivery is part of business completion, update the workflow definition and statuses upfront rather than inferring it after an error occurs.

## 10. Observing and Alerting per Recipient

### 10.1. Contextual Logging

Each processing attempt should log appropriate metadata:

- eventId.
- recipientId or consumerName.
- correlationId.
- causationId if present.
- attempt number.
- schema version.
- processing status.
- classified error code.
- start and end timestamps.

Never log tokens, payment credentials, or sensitive payloads.

### 10.2. Per-Consumer Metrics

Useful metrics:

- Pending events per consumer.
- Consumer lag or age of oldest message.
- Success and failure rates.
- Average retry counts.
- Messages in DLQ.
- Processing latency p50/p95/p99.
- Rate of events in unknown or manual-review states.

A single aggregate metric for the whole broker is insufficient to pinpoint which consumer is backing up.

### 10.3. Alerting by Business Impact

Alerts should reflect impact:

- Short-lived failure in a supporting consumer: operational warning or automatic retry.
- Required consumer backlog breaching SLA: high-priority alert.
- Event entering DLQ: requires investigation and replay decision.
- Business workflow in MANUAL_REVIEW: requires workflow owner intervention.
- Unusual spike in duplicates: inspect acks, retries, or idempotency.

Do not page with high-severity alerts on every transient retry; that creates noise and causes operators to ignore critical alerts.

## 11. Testing Single-Recipient Failures

### 11.1. Testing Fan-Out Without Losing Successful Outcomes

Create three fake consumers: one succeeding, one failing, and one succeeding. Verify the dispatcher returns all three results and preserves the state of the two succeeding recipients.

Checks to include:

- A failing handler does not block independent handlers from running.
- Results map accurately to recipient IDs.
- Errors are classified and leak no sensitive data.
- Completed recipients are not retried.

### 11.2. Testing Required/Optional Policies

Scenarios should cover:

| Consumer Outcomes | Expected Overall Flow Outcome |
|---|---|
| All required and optional succeed | COMPLETED |
| Only optional consumers fail | COMPLETED_WITH_WARNINGS |
| Required consumer fails transiently | AWAITING_RECOVERY |
| Required consumer fails permanently | MANUAL_REVIEW or FAILED per business rules |
| Timeout with unknown outcome | PENDING_RECONCILIATION |
| Publisher has not durably recorded event | Must not claim event was published |

Tests must reflect real product policy. Never hardcode one generic outcome for every workflow.

### 11.3. Testing Retries and Duplicates

- Retry only the failed consumer.
- Redelivered events do not duplicate effects.
- Consumers crashing before ack can recover.
- DLQ replays preserve identity and metadata.
- Slow consumers do not stall independent consumers.
- Ordering holds within required key or aggregate scopes.

### 11.4. Testing Ambiguous-Outcome Timeouts

Simulate a consumer completing a side effect while the response is lost. On retry, verify idempotency or state lookup prevents repeating the side effect.

This is one of the most important tests because a timeout never guarantees the task did not happen.

## 12. Design and Incident-Handling Process

When a recipient fails during fan-out, follow this sequence:

1. **Identify event and recipient:** gather event ID, consumer ID, and correlation ID.
2. **Verify event recording:** check outbox or broker acknowledgment per contract.
3. **Inspect per-recipient status:** distinguish PROCESSED, RETRYING, FAILED, DEAD_LETTER, and UNKNOWN.
4. **Determine criticality:** cross-check against each recipient's business commitments.
5. **Classify the error:** transient, permanent, business, configuration, or unknown outcome.
6. **Retry within scope:** retry only incomplete recipients and ensure idempotency.
7. **Recover or escalate manually:** replay DLQ, reconcile, or run compensating actions when needed.
8. **Update overall flow status:** apply required/optional policy and defined workflow statuses.
9. **Record and alert:** log results, attempt counts, and root causes.
10. **Close the incident:** verify consumer recovery with no duplicate effects or lost events.

In new designs, define these policies before implementing consumers. During incident response, do not check only the publisher's status; inspect each recipient's progress.

## 13. Common Design Mistakes

### 13.1. Treating Publish Success as All-Consumer Completion

The broker accepting a message does not mean consumers finished. Use separate statuses for publication, delivery, and processing.

### 13.2. One Consumer Failure Retries the Entire Fan-Out

This can resend emails, double-count analytics, or repeatedly update search indexes. Track status per recipient and retry independently.

### 13.3. Reporting Overall Flow Failure When Primary Business Succeeded

A supporting task like a failed email does not necessarily turn a confirmed order into FAILED. Separate business status and follow-up status.

### 13.4. Swallowing Errors So the Publisher Always Reports Success

Ignoring errors without saving status or alerting destroys recoverability. If a consumer fails, record recipient, event, attempt, and next-step policy.

### 13.5. Unbounded or Non-Idempotent Retries

Infinite retries build backlogs; retrying unsafe operations creates duplicate side effects. Use limits, backoff, DLQs, and idempotency.

### 13.6. Using One Status Across Every Level

A single boolean `success` cannot represent publication, delivery, processing, and business workflow. Split statuses by scope and define aggregation rules.

### 13.7. Using Events for Steps Needing Synchronous Decisions

If the workflow must wait on a required decision from a recipient, model an explicit command or workflow instead of emitting an event and guessing whether the consumer processed it.

## 14. Fan-Out Design Review Checklist

- [ ] Are publication, delivery, and processing outcomes separated?
- [ ] Does each recipient have its own identifier and processing status?
- [ ] Are required and optional recipients classified by business commitments?
- [ ] Does one consumer failing preserve successful outcomes of other consumers?
- [ ] Do retries target only incomplete recipients?
- [ ] Are timeouts or lost acks treated as unknown outcomes where appropriate?
- [ ] Do consumers have idempotency or deduplication for redelivered events?
- [ ] Are retry limits, backoff, DLQs, and replay procedures defined?
- [ ] Is event publication durably recorded when required?
- [ ] Does the business workflow have its own status separate from consumer statuses?
- [ ] Do required cross-service steps have a coordinator/saga and appropriate compensations?
- [ ] Do logs, metrics, and alerts distinguish each recipient?
- [ ] Are there tests for single-consumer failure, timeouts, duplicates, retries, and slow consumers?

**Conclusion:** In fan-out, a recipient's failure must be recorded at that recipient's scope. Separate publication, delivery, processing, and business statuses; classify consumers by commitment; track progress individually; retry only the right recipient with idempotency; and aggregate overall flow status strictly per defined policy. If a step genuinely governs business validity, put it into the required workflow. This design preserves successful work, clarifies what awaits recovery, and keeps asynchronous multi-component collaboration reliable.
