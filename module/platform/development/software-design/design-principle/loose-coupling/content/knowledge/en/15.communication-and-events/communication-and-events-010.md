# Tracing Execution Flows When Direct Call Paths Disappear

## Lesson Objectives

In a direct-call flow, we usually walk the stack from caller to callee to see which functions a request passed through. However, when components communicate via events, message brokers, queues, callbacks, or background jobs, the producer may finish before the consumer even starts. There is no continuous call stack explaining the entire execution.

Tracing execution flows in an event-driven architecture requires combining trace context, business identifiers, causal relationships between messages and events, structured logs, and processing statuses. A single ID or a single log line is rarely enough to reconstruct the flow.

In loosely coupled design, strong observability keeps components independent in timing and deployment while still making their collaboration transparent. After this lesson, you will be able to:

- Distinguish direct call stacks from message/event-driven execution flows.
- Use trace IDs, span IDs, correlation IDs, and causation IDs for their proper purposes.
- Propagate trace context via message headers or metadata.
- Track producers, brokers, consumers, retries, and fan-out branches.
- Analyze failures when events are delayed, duplicated, out of order, or dropped.
- Combine distributed tracing, structured logging, metrics, and business workflow state.
- Avoid observability pitfalls such as losing context, conflating unrelated flows, or putting high-cardinality IDs into metric labels.

## 1. Why Losing Direct Call Paths Makes Tracing Harder

With synchronous communication, a request typically traverses a chain of calls:

```mermaid
flowchart LR
    A[HTTP Controller] --> B[Order Service]
    B --> C[Payment Adapter]
    C --> D[Payment Provider]
    D --> C
    C --> B
    B --> A
```

We can inspect stack traces, request-scoped logs, or a trace showing nested spans. The caller/callee relationship is relatively clear because each call starts in one component and waits for the next to return.

With event-based communication, the flow may look like this:

```mermaid
flowchart TD
    A[Order Service] -->|publish OrderPaid| Q[(Message Broker)]
    Q -->|deliver| B[Receipt Worker]
    Q -->|deliver| C[Analytics Consumer]
    B --> D[Email Provider]
    C --> E[Analytics Store]
```

`OrderService` can complete the request once the message is accepted by the broker. `ReceiptWorker` and `AnalyticsConsumer` run later, potentially in different processes, on different machines, or at different times. There is no direct call from `OrderService` to those two consumers inside the original request's call stack.

This raises several questions:

- Which business operation produced which message?
- Which consumer received the message and how far did processing get?
- Did one event fan out into multiple work branches?
- Does a retry belong to the same execution or represent a new attempt?
- Was the message published and not yet consumed, or did the consumer process it while its acknowledgment was lost?
- Which original request is tied to an error occurring in a consumer?

Answering these requires representing both identity and causality, then propagating context across asynchronous boundaries.

## 2. Distinguishing Identifier Types

Do not use a single ID for every purpose. Each identifier captures a distinct perspective on the execution flow.

| Identifier | Meaning | Typical Scope |
|---|---|---|
| `traceId` | Identifies one distributed trace, grouping related spans in a technical trace | Observing a request or linked execution sequence |
| `spanId` | Identifies one unit of work/time within a trace | An operation such as publish, consume, database call, or provider call |
| `parentSpanId` | Indicates which span context created the current span | Expressing parent/child relationships inside a trace |
| `correlationId` | Identifies a business flow tracked across multiple messages or services | An order, workflow, or business request |
| `causationId` | Identifies the message/event that directly caused the current message/event | Causal relationship between messages |
| `eventId` / `messageId` | Uniquely identifies one specific event or message | Deduplication, auditing, retries, and message lookup |
| `attempt` / delivery count | Number of times the broker or worker attempted delivery/processing | Analyzing retries and poison messages |

### 2.1. Trace ID Is Not Correlation ID

`traceId` serves telemetry. It can change when a workflow spans hours, gets resumed by a scheduler, or splits across independent traces. Sampling can also prevent parts of a trace from being retained completely.

`correlationId` serves business linking. It can be generated when starting an order or workflow and carried across related messages throughout the business lifecycle. One correlation ID may appear across several distinct technical traces.

For example, an order is created in an initial request, then paid, receipted, and reconciled across different workers. Each stage may produce its own trace while carrying the order's `correlationId`.

### 2.2. Causation ID Is Not Parent Span ID

`causationId` describes message/business causality: which event caused the current event. `parentSpanId` describes structural nesting between trace spans. They may point back to the same originating operation yet are not synonymous.

A consumer can emit multiple events from one input message. Each output event has the input message as its `causationId`, whereas processing and publish spans connect via parent/child relationships or span links per tracing semantics.

## 3. Designing Envelopes to Carry Business Context

A message envelope can pair the business payload with metadata for tracking:

```typescript
type MessageEnvelope<T> = Readonly<{
  messageId: string;
  messageType: string;
  schemaVersion: number;
  occurredAt: string;
  correlationId: string;
  causationId?: string;
  payload: T;
  headers: Readonly<Record<string, string>>;
}>;
```

Example successful-payment event:

```typescript
type OrderPaid = Readonly<{
  orderId: string;
  customerId: string;
  amount: number;
  currency: string;
}>;

const event: MessageEnvelope<OrderPaid> = {
  messageId: "evt-7f31",
  messageType: "OrderPaid",
  schemaVersion: 1,
  occurredAt: "2026-12-11T09:30:00.000Z",
  correlationId: "order-flow-2048",
  causationId: "cmd-91a2",
  payload: {
    orderId: "ORD-2048",
    customerId: "CUS-100",
    amount: 1250000,
    currency: "VND",
  },
  headers: {},
};
```

An envelope separates transport metadata from the business payload. Consumers can inspect `correlationId`, `messageId`, and `causationId` without stuffing observability fields into domain entities.

### 3.1. Principles for Choosing IDs

- `messageId` must stay stable when the broker redelivers the same message; do not generate a new ID for each delivery attempt.
- `correlationId` should be created at the boundary starting the workflow if absent, then forwarded across related business steps.
- `causationId` should point to the message/event that directly triggered the new message, not always back to the first message of the entire workflow.
- `traceId` and `spanId` should be managed by tracing infrastructure or generated per instrumentation standards; do not invent custom formats when using OpenTelemetry/W3C Trace Context.
- Never place secrets, authentication tokens, or unnecessary personal data in tracing metadata.

## 4. Propagating Trace Context Across Message Boundaries

Distributed tracing divides execution into spans. When a component sends a message, it injects trace context into metadata so the consumer can continue the trace or attach linked spans.

In the OpenTelemetry ecosystem, context propagation commonly uses W3C Trace Context via fields like `traceparent` and optionally `tracestate`. Exact broker header names depend on adapters, yet the rule is preserving context values through serialization and extraction on the consumer.

### 4.1. Producer Creates a Publish Span

TypeScript pseudocode:

```typescript
async function publishOrderPaid(
  event: OrderPaid,
  broker: MessageBroker,
  tracer: Tracer,
): Promise<void> {
  await tracer.startActiveSpan("orders.publish OrderPaid", async (span) => {
    try {
      const headers: Record<string, string> = {};
      propagation.inject(context.active(), headers);

      await broker.publish({
        messageId: createMessageId(),
        messageType: "OrderPaid",
        correlationId: event.orderId,
        payload: event,
        headers,
      });
    } catch (error) {
      span.recordException(error);
      span.setStatus({ code: "ERROR" });
      throw error;
    } finally {
      span.end();
    }
  });
}
```

This pseudocode illustrates instrumentation flow; actual APIs depend on the OpenTelemetry SDK version and broker library. The key is injecting the active context into message headers before publishing, while recording exceptions and ending the span.

### 4.2. Consumer Extracts Context and Starts Processing Span

```typescript
async function handleOrderPaid(
  message: BrokerMessage<OrderPaid>,
  tracer: Tracer,
): Promise<void> {
  const parentContext = propagation.extract(context.active(), message.headers);

  await context.with(parentContext, async () => {
    await tracer.startActiveSpan("receipt.consume OrderPaid", async (span) => {
      try {
        logger.info("Handling OrderPaid", {
          messageId: message.messageId,
          correlationId: message.correlationId,
        });

        await receiptService.sendForOrder(message.payload.orderId);
      } catch (error) {
        span.recordException(error);
        span.setStatus({ code: "ERROR" });
        throw error;
      } finally {
        span.end();
      }
    });
  });
}
```

The consumer extracts context from the message before starting its processing span. When the tracing backend supports it and context propagates cleanly, the trace links producer and consumer even though they execute at different times.

### 4.3. When to Use Parent-Child vs. Span Links

If one message is produced directly by an operation and the consumer continues that exact trace context, the consumer span can be a descendant of the producer span under a parent-child model.

However, some relationships are no longer simple trees:

- A consumer processes a batch containing messages from many traces.
- A scheduled workflow runs hours later.
- An event aggregates multiple input sources.
- A worker processes a message independently yet needs linkage back to the original trace.

In those situations, span links express relationships between traces/spans without forcing an artificial parent-child hierarchy. Match the model to actual causality and tracing SDK support.

## 5. Tracking End-to-End Flows Across Producer, Broker, and Consumer

A message flow typically involves at least three stages:

1. **Producer:** constructs and publishes the event.
2. **Broker/transport:** receives, persists, routes, and delivers the message.
3. **Consumer:** receives the message, processes it, commits outcomes, and acknowledges.

```mermaid
sequenceDiagram
    participant API as Order API
    participant P as Event Publisher
    participant Q as Message Broker
    participant W as Receipt Worker
    participant E as Email Provider
    API->>P: Complete order
    P->>Q: Publish OrderPaid + trace context
    Q-->>P: Accepted / message ID
    Note over API,Q: Request may finish here
    Q->>W: Deliver message
    W->>E: Send receipt
    E-->>W: Accepted
    W-->>Q: Ack message
```

When investigating a message, collect evidence at each stage:

| Stage | Evidence to Record | Diagnostic Question |
|---|---|---|
| Producer | Publish trace/span, message ID, correlation ID, publish outcome | Did the application create and send the message? |
| Broker | Enqueue time, topic/queue, partition, delivery count, consumer lag | Was the message received, queued, or dead-lettered? |
| Consumer | Consume/process span, message ID, attempt, handler outcome | Did the consumer receive and process the message? |
| Side effect | Provider/database call span, operation ID, commit outcome | Did the side effect happen? |
| Acknowledgment | Ack/nack, offset commit, or job status | Was the broker notified of successful completion? |

Not every broker exposes every metadata field. Use the metrics, logs, and management tools provided by your transport, and never assume successful enqueueing means the consumer succeeded.

## 6. Using Correlation IDs to Follow Business Workflows

One workflow can generate many events and span many traces. `correlationId` allows querying all messages belonging to the same business journey.

Example order workflow:

```mermaid
flowchart TD
    C[CheckoutRequested] --> P[PaymentAuthorized]
    P --> O[OrderConfirmed]
    O --> R[ReceiptRequested]
    O --> I[InventoryReserved]
    R --> S[ReceiptSent]
    I --> F[FulfillmentStarted]
```

Events can share the workflow/order code as `correlationId`. Each event has its own `messageId` and a `causationId` pointing to the event that directly caused it.

Example:

| Event | `messageId` | `correlationId` | `causationId` |
|---|---|---|---|
| `CheckoutRequested` | `m-100` | `flow-2048` | None |
| `PaymentAuthorized` | `m-101` | `flow-2048` | `m-100` |
| `OrderConfirmed` | `m-102` | `flow-2048` | `m-101` |
| `ReceiptRequested` | `m-103` | `flow-2048` | `m-102` |
| `InventoryReserved` | `m-104` | `flow-2048` | `m-102` |

`ReceiptRequested` and `InventoryReserved` are two branches both triggered by `OrderConfirmed`. Do not infer ordering between those two branches merely because they share the same correlation ID.

### 6.1. Correlation Does Not Prove Causation

Two events sharing a `correlationId` belong to the same defined workflow or business scope. That does not prove event A directly caused event B.

To understand causality, rely on `causationId`, trace links, or workflow state. When causation metadata is absent, only conclude the events are correlated—never guess execution order or causal dependency.

### 6.2. Correlation IDs Need Clear Scope

A correlation ID can represent:

- a user request;
- an order;
- a saga/workflow;
- a batch run;
- a partner integration request.

Define the scope and generation point. Reusing the same ID across unrelated workflows mixes flows together in log searches. Generating a fresh correlation ID on every message breaks end-to-end traceability.

## 7. Tracking Fan-Out, Fan-In, and Batches

### 7.1. Fan-Out

One event can activate multiple independent consumers. Each consumer needs its own processing span while preserving links back to the source event.

```mermaid
flowchart TD
    E[OrderConfirmed]
    E --> R[Receipt Consumer]
    E --> I[Inventory Consumer]
    E --> A[Analytics Consumer]
```

When one branch fails, do not conclude the whole workflow failed if other branches succeeded. Track status per branch alongside overall completion rules.

### 7.2. Fan-In

An aggregation step may wait on multiple outcomes:

```mermaid
flowchart TD
    R[Receipt Sent]
    I[Inventory Reserved]
    P[Payment Captured]
    R --> F[Order Fulfillment Gate]
    I --> F
    P --> F
```

The aggregation step must know which conditions are required, how timeouts apply, and how late arrivals are handled. Traces can visualize individual branches, while the workflow state machine determines when aggregation may proceed.

### 7.3. Batches Containing Multiple Messages

When a worker receives a batch of multiple messages, do not force them all under one simple parent-child relationship if they come from different traces. Create a batch processing span and attach span links to each message's context. Each message still keeps its own message ID, correlation ID, and processing outcome.

If part of a batch fails, log exactly which messages succeeded, which need retries, and which were rejected. A generic "batch failed" log cannot support reconciliation.

## 8. Retries, Duplicates, and Message Ordering

In messaging systems, deliveries can repeat. A consumer might complete a side effect yet crash before committing its acknowledgment. The broker redelivers the message and the consumer receives it again.

### 8.1. Keep Message IDs Stable Across Retries

When the same message is redelivered, keep `messageId` unchanged. Delivery attempt count can increment, but never mint a new message ID for the same logical message just because the broker retried.

```typescript
type DeliveryMetadata = Readonly<{
  messageId: string;
  deliveryAttempt: number;
  receivedAt: string;
}>;
```

This lets logs distinguish one message delivered multiple times from distinct messages in the same workflow.

### 8.2. Idempotent Consumers

Consumers must avoid repeating side effects on redelivery. One common technique is recording processed message IDs in the same transaction as business updates:

```typescript
async function consumeOrderPaid(
  message: MessageEnvelope<OrderPaid>,
): Promise<void> {
  await database.transaction(async (tx) => {
    const alreadyProcessed = await tx.processedMessages.exists(message.messageId);
    if (alreadyProcessed) return;

    await receiptRepository.createIfAbsent(tx, message.payload.orderId);
    await tx.processedMessages.insert({ messageId: message.messageId });
  });
}
```

This example assumes creating the receipt and recording the processed message share one transaction. If the side effect calls an external provider, the provider cannot automatically join the database transaction; use idempotency keys, outbox/inbox patterns, or reconciliation workflows.

### 8.3. Tracking Retries and Dead-Letters

Logs should record:

- message ID and correlation ID;
- consumer and queue/topic;
- delivery attempt;
- error category and root cause;
- next retry timestamp if scheduled;
- dead-letter or rejection status.

Do not dump full sensitive payloads into logs for search convenience. Log only essential metadata and safe record references for investigation.

### 8.4. Message Ordering

If business logic demands ordered processing, understand what scope the broker guarantees: partition, key, queue, or consumer. Sharing a correlation ID does not automatically guarantee ordered delivery.

Sequence numbers or aggregate versions help detect late or missing messages:

```typescript
type OrderEventMetadata = Readonly<{
  orderId: string;
  aggregateVersion: number;
  messageId: string;
}>;
```

Consumers can compare current state version against event version to decide whether to apply, wait, ignore stale events, or trigger resynchronization. Policy must match the event model and replay capabilities.

## 9. Tracking Workflow State, Not Just Traces

Distributed traces are technical telemetry; they should never be the sole source of truth for business state. Traces can be sampled away, expire past retention, or drop context across an uninstrumented adapter. Critical workflows need their own durable state.

Example:

```typescript
type OrderWorkflowState = Readonly<{
  orderId: string;
  correlationId: string;
  payment: "PENDING" | "AUTHORIZED" | "FAILED";
  receipt: "PENDING" | "SENT" | "FAILED";
  inventory: "PENDING" | "RESERVED" | "FAILED";
  updatedAt: string;
}>;
```

Workflow state answers "which step is this order on?" even when traces are no longer retained. Traces answer "why did this step run slowly or fail?" Both data types complement each other.

### 9.1. Using Explicit State for Long-Running Processes

For long-running workflows, individual transitions can be recorded:

| Transition | Prior State | Next State | Related Message |
|---|---|---|---|
| Payment authorized | `PAYMENT_PENDING` | `PAYMENT_AUTHORIZED` | `m-101` |
| Receipt requested | `RECEIPT_PENDING` | `RECEIPT_QUEUED` | `m-103` |
| Receipt sent | `RECEIPT_QUEUED` | `RECEIPT_SENT` | `m-109` |
| Inventory reserved | `INVENTORY_PENDING` | `INVENTORY_RESERVED` | `m-110` |

This reveals pending steps, failed steps, and which messages require retries or reconciliation.

### 9.2. Distinguishing Message State from Business State

Broker acknowledgment of a message does not automatically mean the entire business workflow is finished. It may simply mean the consumer handled that message per queue semantics while other branches remain in flight.

Conversely, business work may have succeeded while the acknowledgment was lost, causing the broker to redeliver. Separate:

- transport state: queued, delivered, acknowledged, retried, dead-lettered;
- consumer processing state: started, succeeded, failed;
- business state: payment authorized, order confirmed, receipt sent.

## 10. Structured Logging and Metrics

Traces do not replace logs and metrics.

### 10.1. Structured Logging

Logs should use structured fields rather than free-form strings alone:

```typescript
logger.info("Message processed", {
  messageId: message.messageId,
  correlationId: message.correlationId,
  causationId: message.causationId,
  traceId: activeTraceId(),
  consumer: "receipt-worker",
  messageType: message.messageType,
  deliveryAttempt: metadata.deliveryAttempt,
  outcome: "succeeded",
});
```

These fields enable filtering by message, workflow, consumer, or trace. Standardize field names and types across services for consistent querying.

### 10.2. Metrics

Metrics are well suited for tracking trends and system health:

- messages published/consumed;
- processing success/failure rates;
- queue depth and consumer lag;
- time spent waiting in queue;
- consumer processing duration;
- retry rates and dead-letter counts;
- rejected or expired messages.

Do not use `messageId`, `correlationId`, `orderId`, or `traceId` as high-cardinality metric labels. Unique per-message labels can blow up metrics cardinality rapidly. Keep those IDs in traces or structured logs.

### 10.3. Traces, Logs, and Metrics Answer Different Questions

| Signal | Primary Question | Example |
|---|---|---|
| Trace | Where did a specific flow go and where was it slow? | Consumer spent 4 seconds calling provider |
| Log | Why did a step succeed or fail? | Provider returned rate limit error on attempt 3 |
| Metric | How widespread is the issue and what is the trend? | Queue lag climbed steadily for 10 minutes |
| Workflow state | Where does the business operation stand right now? | Order paid, receipt still pending |

During investigations, start from metrics spotting anomalies, filter logs to find message/correlation IDs, then open associated traces and inspect workflow state.

## 11. Diagnosing Missing Continuous Execution Paths

An incomplete trace does not necessarily mean a message went unprocessed. Context propagation may have dropped, sampling may have omitted spans, the consumer may have started a new trace, or the broker lacked instrumentation.

Diagnose systematically:

1. Search structured logs by `messageId` or `correlationId`.
2. Verify whether the producer logged a successful publish and the broker received the message.
3. Inspect queue/topic, partition, consumer lag, delivery count, and dead-letter queue.
4. Search consumer logs/spans by message ID and propagated trace context.
5. Check whether the handler started, completed, errored, or timed out.
6. Verify whether side effects committed before acknowledgment.
7. If retried, compare attempts and verify `messageId` remained unchanged.
8. Inspect workflow state to see how far business processing progressed.
9. If the trace broke, pinpoint which boundary failed to inject/extract context or create trace links.

### 11.1. Common Symptoms

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Producer logs exist, no consumer span | Message not yet delivered, consumer uninstrumented, or trace context lost | Check broker, consumer lag, and message headers |
| Consumer logs exist with a different trace ID | Consumer started a new trace or context was not extracted | Check propagation adapters and span links |
| Same message appears multiple times | Redelivery/retry or duplicate producer publish | Compare message ID, delivery attempt, and idempotency records |
| Workflow stalls after one branch | Consumer errored, dead-lettered, or aggregation gate unmet | Inspect per-branch statuses and workflow transitions |
| Unusually long trace duration | Queue delay, retry backoff, or slow consumer | Compare publish time, enqueue time, receive time, and process duration |
| Logs show event, no side effect exists | Handler failed prior to commit or logged prematurely | Check DB/provider spans and transaction outcomes |
| Metrics spike, traces missing | Sampling, retention, or missing linking IDs in logs | Use logs/broker metadata and inspect sampling policy |

## 12. Security and Observability Data Quality

Trace context and message metadata can traverse multiple systems, including third parties. Propagate only necessary data.

- Never put passwords, access tokens, session secrets, or sensitive content in baggage, headers, or logs.
- Avoid using personal data as correlation IDs when a random identifier or workflow code works.
- Restrict access to traces/logs because they may contain customer IDs, order IDs, or operational metadata.
- Apply retention and sampling aligned with investigation needs, cost, and privacy.
- Validate incoming metadata on external messages; do not blindly trust arbitrary client-supplied trace headers without a trust policy.
- Cap header and metadata sizes to avoid oversized or rejected messages.

Trace context is observability data, not proof of identity or authorization. Never grant business permissions based on `traceparent`, `correlationId`, or `causationId`.

## 13. Process for Designing Traceability in Event Flows

### Step 1: Map the Business Flow

List producers, brokers, consumers, side effects, and branches. Mark where direct requests end and background processing begins.

### Step 2: Select Identifiers per Purpose

Define where `correlationId` is created, how `messageId` is generated, how `causationId` is assigned, and how the tracing SDK manages `traceId`/`spanId`.

### Step 3: Standardize Envelopes and Headers

Define schemas, versions, business metadata, and where W3C trace context lives. Avoid mixing trace metadata into business payloads when transport headers fit better.

### Step 4: Instrument Producers and Consumers

Create spans for publish, receive/process, and key side effects. Inject context before publishing; extract context before processing. Consider span links for fan-in or long-running workflows.

### Step 5: Define Retries, Duplicates, and Ordering

Keep message IDs stable across redeliveries, log delivery attempts, design idempotency, and use versions/sequences if ordering matters.

### Step 6: Persist Business State for Long Flows

Do not rely solely on traces to know if a workflow finished. Persist transitions or durable states for critical workflows.

### Step 7: Standardize Logs and Metrics

Use structured logs with consistent fields. Use bounded-cardinality metrics to monitor queues, latencies, errors, and retries.

### Step 8: Test Context Propagation and Failure Paths

Verify headers are injected/extracted, retried messages preserve IDs, consumer failures are logged, dead-letters remain traceable, and trace links work in applicable flows.

## 14. Testing Traceability

| Test | What to Verify | Example |
|---|---|---|
| Context propagation | Trace context crosses transport | Producer injects and consumer extracts the same trace context |
| Correlation | Messages in one workflow share correlation ID | Payment and receipt events belong to the same order |
| Causation | New event references the triggering message | `ReceiptRequested.causationId` points to `OrderConfirmed.messageId` |
| Fan-out | Each branch has its own span/log linked to origin | Receipt and analytics consumers |
| Retry | Redelivery keeps message ID and increments attempt | Worker retry attempt 2 logs the same message ID |
| Duplicate | Consumer does not repeat unintended side effects | Inbox/dedup record prevents issuing two receipts |
| Ordering | Sequence/version catches out-of-order messages | Version 5 arrives before version 4 |
| Failure visibility | Errors, nacks, and dead-letters remain traceable | Logs include message ID, attempt, and error type |
| Workflow state | Business state accurately reflects branches | Order awaits inventory even though payment finished |
| Cardinality | Metrics avoid per-message unique ID labels | IDs stay in logs/traces instead of metric labels |

Integration tests should use appropriate test brokers/transports to verify real headers and acknowledgments. Unit tests can check envelope construction, ID assignment, and consumer error policies.

## 15. Common Mistakes

- **Logging trace ID only at the producer:** consumers receive no context, breaking traces at the message boundary.
- **Using correlation ID as trace ID:** merges all retries or workflow stages into one giant trace, obscuring latency analysis.
- **Using trace ID as business correlation ID:** long-running workflows or split traces lose business linkage.
- **Confusing correlation with causation:** two messages in the same workflow do not necessarily share direct cause-and-effect.
- **Minting a new message ID on every retry:** makes redeliveries of the same message unrecognizable and undermines deduplication.
- **Skipping broker/consumer instrumentation:** you only know the producer sent, not whether the message is queued or processed.
- **Using traces as business source of truth:** sampling and retention lose data; workflow state must be stored separately.
- **Logging sensitive payloads:** increases security and privacy exposure.
- **Using unique IDs as metric labels:** explodes cardinality and destabilizes metrics systems.
- **Omitting delivery attempts:** makes first attempts indistinguishable from retries.
- **Equating acknowledgment with workflow completion:** ack usually only confirms the consumer handled the message per transport semantics.
- **Assuming events always arrive in order:** brokers guarantee order only within specific scopes and conditions.

## 16. Self-Assessment Checklist

- [ ] Are producer, broker, consumer, and side-effect flows clearly mapped?
- [ ] Do `traceId`, `spanId`, `correlationId`, `causationId`, and `messageId` have distinct purposes?
- [ ] Is `correlationId` created at the right boundary and preserved across the workflow?
- [ ] Does `causationId` point to the message/event that directly triggered the new event?
- [ ] Is trace context injected into message headers and extracted on the consumer?
- [ ] Do fan-out, fan-in, batches, and long-running workflows use appropriate span/link models?
- [ ] Do retries preserve message IDs, log attempts, and enforce idempotency?
- [ ] Are ordering/versions checked when business logic requires it?
- [ ] Are logs structured with consistent linking fields?
- [ ] Are metrics kept within bounded cardinality?
- [ ] Is workflow state persisted separately when traces cannot capture business progress?
- [ ] Do traces, logs, and metadata avoid secrets and unnecessary personal data?
- [ ] Do tests cover context propagation, duplicates, retries, dead-letters, and failure paths?

When direct call paths disappear, you cannot rely on stack traces alone to reconstruct execution. Connect producers and consumers with trace context, link messages with correlation and causation IDs, preserve message IDs across retries, and record transport and business states separately. Distributed tracing shows the technical path; structured logs explain individual decisions; metrics reveal scope and trends; workflow state shows where the business stands. Combining these signals keeps loosely coupled systems observable and diagnosable.
