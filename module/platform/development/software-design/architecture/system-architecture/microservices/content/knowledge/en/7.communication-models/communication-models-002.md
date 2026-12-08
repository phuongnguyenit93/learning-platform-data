# Synchronous, Asynchronous, and Hybrid Communication in Microservices

## Learning Objectives

When an application is split into microservices, a business operation is no longer a chain of function calls within the same process. Order may need data from Catalog, reservation results from Inventory, payment confirmation from Payment, and notifications from Notification. Every boundary introduces network latency, communication failures, contract changes, and questions about completion timing.

This lesson focuses on three choices:

- **Synchronous communication:** The caller waits for a response to decide the next step within the same processing flow.
- **Asynchronous communication:** The sender can accept or dispatch work up front; processing and results happen later via queues, events, callbacks, or stored state.
- **Hybrid approach:** Choose synchronous or asynchronous communication for each segment of a business flow based on timing constraints, correctness, fault tolerance, and user needs.

After this lesson, learners will be able to:

1. Distinguish **synchronous/asynchronous** from **blocking/non-blocking**, and distinguish **query**, **command**, and **event** from transport types.
2. Choose HTTP/REST, gRPC, queues, or an event bus based on concrete requirements rather than popular technologies.
3. Analyze the impact of each model on **latency, temporal coupling, availability, backpressure, consistency**, and operations.
4. Design API/event contracts with clear idempotency, schemas, correlation, errors, and states.
5. Apply common hybrid patterns: **sync acceptance + async processing**, **async events + sync read model**, **saga**, **request–reply over a broker**, and **parallel fan-out with partial responses**.
6. Explain when timeouts, retries, duplicate messages, out-of-order events, or slow consumers corrupt business state.
7. Diagram the Order–Inventory–Payment flow, test failure paths, and verify final outcomes.

**Principle:** “Using Kafka” does not automatically create a true event-driven architecture; “using REST” does not inherently create bad coupling. Architecture is defined by **business semantics and contracts**, while transport is an implementation mechanism.

## 1. Context: Network Calls Differ from In-Process Function Calls

An in-process call can terminate with a return value or an exception within the same process. When Order calls Inventory over the network, a timeout can occur at several points:

- The request was never sent or never reached Inventory.
- Inventory received the request but it is queued.
- Inventory has started processing.
- Inventory committed the reservation, but the response was delayed.
- Inventory sent the response, but a proxy or the network dropped it.
- Order hit its deadline and stopped waiting, while Inventory kept running.

Therefore, **not receiving a response does not prove an operation did not execute**. This property affects both request–response and messaging. A retried command or redelivered event can trigger duplicate side effects without idempotency.

Before choosing a communication mechanism, answer:

- Who is the **owner of the business decision** and the source-of-truth data?
- Does the user need the result **immediately within the current request**, or only need to know the request was accepted?
- What counts as **completed**, and what is only **in progress**?
- If the receiver fails or responds late, what does the sender do?
- How long can **eventual consistency** be tolerated?
- Do multiple independent consumers need to receive the same event?
- How does the system track and recover operations stuck in PENDING?

## 2. Three Conceptual Axes to Separate

### 2.1. Synchronous vs. asynchronous

**Synchronous communication** expresses a timing relationship in an interaction: the caller must wait for a response to proceed. For example, Order calls Inventory and waits for the ReserveInventory result before returning order status.

**Asynchronous communication** lets the sender continue after handing off work or publishing an event, while the receiver processes and reports results later. For example, Order persists PENDING, sends ReserveInventory to a queue, and returns an orderId for the user to track.

An HTTP POST returning **202 Accepted** is synchronous request–response at the acceptance layer, while the **underlying business work** may complete asynchronously. Be explicit about which layer you are examining so “the server accepted the work” is not confused with “the business operation succeeded”.

### 2.2. Blocking vs. non-blocking

**Blocking** describes execution resources being held while waiting; **non-blocking** describes resource/I/O usage that does not hold a thread merely to wait.

- REST using a reactive/non-blocking HTTP client can still be **business-synchronous** if Order must obtain Inventory’s result before returning a response.
- A worker pulling messages from a queue may use **blocking database calls**, even though communication between producer and worker is asynchronous.
- Virtual threads reduce waiting overhead in many scenarios, but they do not eliminate temporal coupling between services.

Do not choose synchronous or asynchronous behavior merely because a framework supports CompletableFuture, reactive streams, coroutines, or virtual threads. Those are implementation tools, not business contracts.

### 2.3. Query, command, and event

| Message type | Meaning | Example | Responsibility |
|---|---|---|---|
| Query | Ask for data or state | GetAvailability | Owner returns data per contract |
| Command | Ask the owner to perform an action | ReserveInventory | Receiver decides to accept/reject |
| Event | Announce a business fact that occurred | InventoryReserved | Producer owns the published fact |
| Request–reply | Request and receive a correlated result | GetPrice → PriceResult | Both sides share a reply contract |
| Notification | Notify of a change or outcome | OrderConfirmed webhook | Has send, receive, and retry rules |

**OrderCreated** expresses an event that has happened. **ReserveInventory** expresses an intent asking Inventory to perform an operation. If Order publishes OrderCreated and implicitly assumes Inventory succeeded in reserving stock, the system lacks an explicit decision contract and clear state.

## 3. Synchronous Request–Response

### 3.1. Basic flow

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Order API
    participant I as Inventory API
    U->>O: GET /orders/preview?sku=X
    O->>I: GET /inventory/availability?sku=X
    I-->>O: available=true
    O-->>U: Current preview
~~~

In this example, the user needs stock availability for display. A synchronous query can fit if Inventory meets the deadline. Even so, **a preview result is not a reservation guarantee**; before committing a sale, Inventory must still verify invariants against current data.

### 3.2. Advantages

- Clear control flow: send request, wait, receive result or error.
- Fits queries and decisions users need immediately.
- HTTP/REST and gRPC offer rich tooling for contracts, testing, tracing, and operations.
- Easy to express errors within the same request via status codes, error bodies, and deadlines.
- Fewer components to manage when queues or event fan-out are not needed.

### 3.3. Limitations

**Temporal coupling:** The caller depends on the receiver responding at the exact time of the request. If Inventory fails, Order’s request may fail too.

**Tail latency:** Total latency is often heavily affected by the slowest dependency or the sum of sequential hops. One slow p99 service can slow down the entire user journey.

**Resources:** Connections, threads (if blocking), connection pools, and concurrency slots are consumed while waiting. Many waiting requests can trigger cascading resource exhaustion.

**Failure propagation:** Unbounded timeouts and retries can turn a single dependency outage into a load storm across multiple layers.

**No automatic distributed ACID:** Calling Inventory then Payment over HTTP does not combine two database transactions into a single atomic transaction.

### 3.4. REST vs. gRPC

**REST/HTTP** fits public APIs, resource queries, gateways, browsers, and broad integrations. JSON or other formats can be used; status codes, pagination, error shapes, and caching semantics must be specified.

**gRPC** fits internal service-to-service interactions where typed schema contracts, deadlines, and certain streaming patterns add value. It still requires compatibility strategies, timeouts, load balancing, and tracing. gRPC does not remove the essence of coupling if a business flow still calls too many services sequentially.

Both REST and gRPC have blocking and non-blocking clients. Do not assume transport automatically handles idempotency, authorization, or ambiguous outcomes.

### 3.5. When to choose synchronous

- The result is required to decide within the same screen or request.
- Task duration is predictable within the overall deadline.
- Dependencies have appropriate SLOs and degradation strategies.
- Business errors and technical errors can be distinguished.
- There is no need to buffer long-running work or fan out to multiple consumers.
- Handling exists for cases where the server succeeds but the client times out.

**Suitable examples:** GetProductDetail, GetAvailabilityPreview, ValidateCoupon, fetching the current exchange rate from a trusted owner. Depending on the domain, a short command can also be synchronous.

## 4. Asynchronous via Queues and Events

### 4.1. Commands over a queue

Order writes PENDING and dispatches ReserveInventory for a consumer to process later:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Order
    participant B as Broker
    participant I as Inventory
    U->>O: POST /orders
    O->>O: Commit PENDING + outbox
    O-->>U: 202 + orderId
    O->>B: ReserveInventory
    B->>I: ReserveInventory
    I->>I: Record reservation per invariant
    I->>B: InventoryReserved / InventoryRejected
    B->>O: Result
    O->>O: Update Order
    U->>O: GET /orders/{id}
    O-->>U: Latest status
~~~

The main benefit is that Order does not have to wait for Inventory to finish before confirming **the request was received**. However, the queue accepting the message and Inventory successfully reserving stock are two distinct milestones.

### 4.2. Event-driven publish–subscribe

An **OrderConfirmed** event is published, and multiple consumers can react:

~~~mermaid
flowchart LR
    O["Order"] --> B["OrderConfirmed"]
    B --> N["Notification"]
    B --> A["Analytics"]
    B --> L["Loyalty"]
~~~

Order does not need to know where Notification is running. Notification can retry sending emails if SMTP fails, Analytics can update reports later, and Loyalty can award points according to its own contract.

However, OrderConfirmed being published **does not prove Notification finished sending the email**, nor does it prove Analytics has updated. Consumers can lag, fail, or receive duplicates.

### 4.3. Advantages

- **Temporal decoupling:** Producers can hand off work to a durable broker/queue when consumers are not yet available.
- **Burst buffering:** Queues absorb traffic spikes within capacity, retention, and storage limits.
- **Fan-out:** Independent consumers can be added via contracts without the producer calling each one synchronously.
- **Long-running processing:** Fits report generation, image processing, prolonged payment confirmation, and notifications.
- **Read projections:** Consumers can build query-optimized views instead of fanning out on every read.

### 4.4. Limitations

- **Eventual consistency:** Different views may not update at the exact same time.
- **Duplicate/out-of-order messages:** Requires idempotent handlers, versioning, ordering, or state transition guards.
- **Harder to trace:** The initial request may end before a failure occurs; requires state machines, correlation IDs, logs/traces, and alerts.
- **Brokers/queues can fail too:** Consumer lag, partitions, retention, ACLs, publish failures, and replay capabilities must be operated.
- **No cross-party transactions:** DB commits, broker deliveries, and effects at payment providers are independent boundaries.
- **Long-lived event contracts:** Changing field meanings or payload structures can break older consumers.

### 4.5. When to choose asynchronous

- Users accept PENDING and receive results later.
- Tasks have variable duration and require batch or queued processing.
- Producers do not need consumers online at the exact time of sending.
- Multiple consumers need to react independently to the same event.
- There is a need to buffer bursts, limit concurrency, or prevent overload.
- Data can be eventually consistent and has reconciliation mechanisms when delayed.

## 5. Comparison Table of Choices

| Criterion | Synchronous | Asynchronous |
|---|---|---|
| Result delivery timing | Within the waiting call | Later via event, callback, status, or message |
| Dependencies online together | Usually requires timely response | Broker can accept while consumer is offline, depending on durability |
| UX impact | Suits immediate results | Needs PENDING, progress, polling, or notifications |
| Client-perceived latency | Includes dependency duration | Acceptance can be fast; completion may be slower |
| Backpressure | Rate limits, concurrency limits, circuit breakers | Queue depth, consumer capacity, lag, admission control |
| Data consistency | A response does not turn multiple DBs into ACID | Usually needs eventual consistency and state machines |
| Duplicate requests | Timeout retries can create duplicate side effects | Broker redelivery/retries can deliver duplicates |
| Observability | Request traces are often easier to follow | Needs correlation across messages and time |
| Contract changes | API schemas and error semantics | Event schemas, consumer compatibility |
| Failure handling | Timeouts, retries, fallbacks, degradation | Delayed retries, DLQ, replay, reconciliation |
| Runtime | HTTP/gRPC clients, discovery, gateway | Broker, consumer groups, retention, outbox |
| Best suited for | Queries and immediate decisions | Long workflows, fan-out, background tasks |

Neither column is “more right” in every case. The same protocol can be used across many scenarios, but business contracts and deadlines determine how it is applied.

## 6. Hybrid Pattern: Synchronous Acceptance, Asynchronous Background Processing

This is a common design in Microservices:

1. Client sends POST.
2. Order validates, checks local preconditions, and **durably persists** the operation in PENDING state.
3. Order writes an outbox/job record in the same local transaction so processing is guaranteed to continue.
4. Order returns 202 Accepted, operationId, and statusUrl.
5. Workers/brokers coordinate Inventory and Payment.
6. Client polls, uses SSE/WebSocket, or receives a notification to learn the final state.

~~~http
POST /orders
Content-Type: application/json
Idempotency-Key: checkout-O-101-v1

{
  "customerId": "C-7",
  "items": [{"sku": "SKU-8", "quantity": 2}]
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /orders/O-101
Content-Type: application/json

{
  "orderId": "O-101",
  "status": "PENDING",
  "statusUrl": "/orders/O-101"
}
~~~

**Important:** 202 Accepted only means the system accepted the work under contract. Do not display “Order placed successfully” if Inventory or Payment can still reject it.

A serious anti-pattern is returning 202 before durably writing data/jobs and then running an in-memory background task. When the process restarts, work can be lost even though the client received Accepted.

### Ways to report progress

| Mechanism | Characteristics | Risks to handle |
|---|---|---|
| GET polling | Client checks status periodically | Excessive frequency, wasted requests, needs backoff |
| Server-Sent Events | Server pushes one-way updates | Reconnect, last-event-id, authoritative state |
| WebSocket | Bidirectional channel | Long-lived connections, reconnect, auth, scaling |
| Webhook | Server sends callback to another server | Auth/signatures, retries, replay, and idempotency |
| Broker event | Internal consumers subscribe | Topic permissions, delivery, lag, DLQ |

If a browser uses SSE or WebSocket for progress updates, there should be an API to re-read **authoritative state** after reconnect. Missing a UI update must never lose business truth.

## 7. Hybrid Pattern: Event-Updated Read Model, Synchronous Reads

An “Order Details” page needs Order, Payment, and Catalog. You could call all three services synchronously, but every page load would suffer the latency and availability of all three. An aggregated read model is an alternative:

~~~mermaid
flowchart LR
    O["Order"] -->|OrderUpdated| B["Event Bus"]
    P["Payment"] -->|PaymentUpdated| B
    C["Catalog"] -->|ProductChanged| B
    B --> R["Order Read Model"]
    U["UI"] -->|GET /orders/{id}/view| Q["Query API"]
    Q --> R
~~~

In this model, **updating the view is asynchronous**, while **reading the view is synchronous**. Benefits:

- No fan-out to multiple services on every query.
- Views are optimized for display needs and query indexes.
- Producers still own source-of-truth data.
- Reduces temporal coupling on the read path.

Conditions:

- Must tolerate potential read model staleness.
- Must monitor consumer lag and data freshness.
- Must handle duplicate, late, and out-of-order events.
- Needs a way to rebuild the read model if state becomes corrupted.
- Do not use stale projections to enforce core invariants without verification at the owner.

**CQRS** can separate read and write models without requiring event sourcing. **Event sourcing** stores the event stream as the source of truth and is a deeper decision involving storage, replay, and evolution.

## 8. Hybrid Pattern: Synchronous for Local Decisions, Asynchronous for Workflows

In an ordering flow, each service still needs local transactions to uphold invariants, while services coordinate via commands and events:

- Inventory reserves stock and enforces the rule not to exceed available quantity.
- Payment manages a single logical charge and transaction outcome.
- Order coordinates the ordering workflow and PENDING/CONFIRMED/CANCELLED states.
- Notification sends emails after the order is confirmed.

### Orchestrated Saga

~~~mermaid
stateDiagram-v2
    [*] --> ORDER_PENDING
    ORDER_PENDING --> INVENTORY_RESERVED: InventoryReserved
    ORDER_PENDING --> REJECTED: InventoryRejected
    INVENTORY_RESERVED --> PAYMENT_PENDING: AuthorizePayment
    PAYMENT_PENDING --> CONFIRMED: PaymentAuthorized
    PAYMENT_PENDING --> RELEASE_PENDING: PaymentRejected
    RELEASE_PENDING --> CANCELLED: InventoryReleased
    CONFIRMED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
~~~

A Saga is not a cross-service ACID transaction. A committed step must be handled with **business compensation** if its effects need to be undone. For example, if Payment rejects after Inventory reserved stock, Order requests ReleaseInventory. If Release fails, keep RELEASE_PENDING or an equivalent state, then retry/reconcile; do not declare cancellation successful merely for sending the command.

### Choreography vs. orchestration

| Aspect | Choreography | Orchestration |
|---|---|---|
| Coordination style | Consumers react to events | Coordinator directs steps |
| Short flows | Fewer coordinating components | Can add unnecessary complexity |
| Long flows, many compensations | Easy to lack a single place seeing the whole flow | Clearer state machine and ownership |
| Coupling | Producer need not know consumers; event semantic coupling remains | Coordinator knows contracts and flow |
| Failure handling | Needs event correlation across consumers | Needs persisted coordinator state, retries, compensation |
| Risks | Implicit event chains, event cycles | Coordinator accumulates too much domain logic |

It is not mandatory to pick one exclusively. You can use an orchestrator for the order placement flow while using choreography for Analytics/Notification. Domain responsibilities still belong to their respective owners.

### Synchronous for one step, asynchronous for another

If Inventory can consistently confirm reservations within a short deadline, Order can call ReserveInventory synchronously and process Payment asynchronously. Or conversely, certain authorizations must be decided immediately before publishing an event.

The right pattern depends on **what the user needs to know immediately** and **which invariants must hold before committing an outcome**, not a desire that “every service use a queue”.

## 9. Hybrid Pattern: Request–Reply over a Message Broker

A system can send a request over a broker and receive a reply on another topic/queue, correlated by correlationId:

~~~json
{
  "messageId": "REQ-101",
  "correlationId": "CORR-O-101",
  "type": "GetRiskDecision",
  "replyTo": "order.risk.reply",
  "payload": {"orderId": "O-101"}
}
~~~

Reply:

~~~json
{
  "messageId": "REP-102",
  "correlationId": "CORR-O-101",
  "type": "RiskDecisionCompleted",
  "payload": {"decision": "APPROVED"}
}
~~~

Order must maintain a mapping between pending requests and correlationIds, handle timeouts, and handle duplicate or late replies arriving after the deadline.

**Putting request–reply on a broker does not automatically remove temporal coupling.** If Order still blocks waiting 500 ms for Risk’s reply, the business flow still requires Risk to respond on time. A broker may help with buffering or routing, yet adds queue lag, latency, and operational overhead. Do not use broker request–reply just to replace HTTP as a slogan.

## 10. Hybrid Pattern: Parallel Fan-Out and Partial Responses

A BFF needs Catalog, Ratings, and Recommendations to build a product page:

~~~mermaid
flowchart TD
    U["UI"] --> B["BFF"]
    B --> C["Catalog"]
    B --> R["Ratings"]
    B --> M["Recommendations"]
    C --> B
    R --> B
    M --> B
    B --> U
~~~

If the queries are independent, calling them in parallel can reduce wait time compared to sequential calls. Parallelism does not eliminate latency; it shifts the bottleneck to the **slowest branch**, increases concurrency, and requires cancellation/deadline management.

If Catalog is mandatory while Recommendations are optional, the BFF can return Catalog information when Recommendations time out. The response contract must distinguish **no recommendations** from **failed to load recommendations**.

Questions to ask:

- Which branches are mandatory and which are optional?
- What is the overall deadline?
- If the client cancels, are unfinished branches stopped?
- Can partial responses or streamed results be returned?
- How many times does each branch retry, and who owns that policy?
- When one branch is slow, are resources for the other branches held too long?

Hybrid does not have to involve a message broker. You can combine synchronous fan-out, async logging, caching, and event projections as needed.

## 11. Timeouts, Deadlines, Retries, and Cancellation in Synchronous Models

With three services called sequentially, do not configure a 2-second timeout on each service and assume user requests always finish in 2 seconds. You need an **overall deadline** and must compute remaining budget.

Illustrative example with a 2,000 ms budget:

| Processing segment | Budget |
|---|---:|
| Validation and local processing | 150 ms |
| Inventory | 450 ms |
| Payment | 900 ms |
| Persist state/response | 150 ms |
| Network and queue buffer | 350 ms |
| **Total** | **2,000 ms** |

This is only an illustrative example. Actual numbers must be based on SLOs, p95/p99 latency, load, and business conditions. When moving to the next step, the system must subtract elapsed time rather than resetting the full budget.

**Retries** only help for transient failures and safely repeatable operations. You need max attempts, backoff, jitter, a retry budget, and one clearly responsible layer. If the client, gateway, and service each retry three times, a single request can multiply into many unintended attempts.

**Idempotency** is especially important for POSTs that create payments or reserve stock. The same logical operation must reuse the same idempotency key; the server must check uniqueness, payload fingerprint, and stored results rather than merely inspecting the header and ignoring it.

**Cancellation** is a signal that the caller no longer wants to wait or continue. It does not prove the remote service stopped or rolled back its transaction. Canceling a committed reservation or charge requires a state transition or business compensation with its own contract.

## 12. Delivery Semantics in Asynchronous Communication

### 12.1. At-most-once, at-least-once, and exactly-once

**At-most-once:** Messages can be lost and are not redelivered within the guarantee boundary.

**At-least-once:** The system attempts full delivery and may redeliver messages. Consumers must tolerate duplicates.

**Exactly-once:** Some platforms provide once-only processing mechanisms within a specific transaction or stream boundary. This does not automatically extend to side effects in external databases, email providers, or payment gateways.

Therefore, design **idempotent business effects** instead of merely hoping the broker never delivers duplicates.

### 12.2. EventId, operationId, and idempotency

Example:

~~~json
{
  "eventId": "EVT-501",
  "eventType": "InventoryReserved",
  "schemaVersion": 1,
  "aggregateId": "O-101",
  "aggregateVersion": 3,
  "correlationId": "CORR-O-101",
  "causationId": "CMD-481",
  "occurredAt": "2026-11-11T09:00:00Z",
  "payload": {
    "orderId": "O-101",
    "reservationId": "RES-501"
  }
}
~~~

- **eventId:** Prevents duplicate processing of a specific event.
- **aggregateId:** Domain identity used for partitioning or correlation.
- **aggregateVersion:** Detects stale or out-of-order events.
- **correlationId:** Connects steps of the same business flow.
- **causationId:** Identifies the message or operation that caused this event.
- **operationId/idempotency key:** Prevents the same logical charge or reservation from executing multiple times, even across different messageIds.

A consumer can store processedEventId in the same transaction that updates state. If the same event is redelivered, return the processed outcome or skip the side effect; the business operation must still have its own guard.

### 12.3. Event ordering

Suppose a projection receives:

~~~text
OrderConfirmed (version 4)
OrderCancelled (version 5)
~~~

If version 5 arrives before version 4, the projection must not revert from CANCELLED back to CONFIRMED just because version 4 arrived late. Use aggregateVersion, state transition guards, per-aggregate partition keys, and sequence-gap handling.

Do not assume a broker provides global total ordering. Many platforms only guarantee ordering within a partition/key or do not guarantee ordering in the way the application requires.

### 12.4. Retries, dead-letter queues, and replay

A consumer can fail due to a slow database (transient) or a malformed payload schema (permanent). Retrying a poison message forever clogs processing.

Classify errors, apply bounded retries with backoff, route unprocessable messages to a DLQ, alert the owner, and maintain a replay runbook once the root cause is fixed. Replays must remain idempotent.

**Sending a message to a DLQ does not mean the business operation is terminally FAILED.** The state owner must track the situation and reconcile so users do not see PENDING forever.

### 12.5. Backpressure

If a producer emits 12,000 messages/second while consumers process 2,000/second, backlog grows by 10,000/second. A queue only **buffers** load; it does not create infinite capacity.

Monitor queue depth, oldest message age, consumer lag, processing time, DLQ count, retention, storage, and bottlenecks at databases or external APIs. Throttle producers, scale consumers, batch work, or enforce concurrency limits depending on actual constraints.

## 13. Transactional Outbox to Prevent Lost Work

A risk:

~~~text
1. Order commits Order(PENDING) to the database.
2. Order publishes ReserveInventory to the broker.
~~~

If the process dies between steps 1 and 2, the order is saved with no command to continue processing. If publishing happens before DB commit, an event can appear even if the business transaction later rolls back.

**Transactional outbox** writes in the same local transaction:

~~~text
BEGIN TRANSACTION
  INSERT order(orderId, status = PENDING)
  INSERT outbox(eventId, type, payload, status = NEW)
COMMIT

Relay:
  read unpublished outbox rows
  publish to broker
  record published status
~~~

If the relay publishes successfully and crashes before marking delivered, the event can be published again. Therefore consumers still need idempotency. An outbox improves reliability between business commits and publication, without creating a system-wide distributed ACID transaction.

The relay can poll the outbox or use CDC. CDC is a mechanism for streaming committed changes; it does not replace defining event schemas, ownership, or duplicate handling.

An **inbox/processed-message table** on the consumer combines deduplication and business state updates in the same local transaction. With external payment providers, also include provider-supported idempotency keys and reconciliation.

## 14. Contracts for APIs and Events

### 14.1. Synchronous contracts

~~~http
POST /inventory/reservations
Idempotency-Key: order-O-101-reserve-v1
Content-Type: application/json

{
  "orderId": "O-101",
  "items": [{"sku": "SKU-8", "quantity": 2}]
}
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "RES-501",
  "status": "RESERVED",
  "expiresAt": "2026-11-11T09:15:00Z"
}
~~~

The contract must define:

- Does this request actually complete the operation or only accept it for processing?
- What codes/statuses represent business rejections?
- On timeout, can the reservation be queried by orderId or idempotency key?
- What are the scope and lifetime of the idempotency key?
- Under what conditions can a reservation be rolled back or released?
- Are schema changes compatible with consumers still running older versions?

### 14.2. Event contracts

An event needs a clear semantic owner and typically includes eventType, schemaVersion, eventId, aggregateId, occurredAt, and payload. If the workflow needs ordering or correlation, add aggregateVersion, correlationId, and causationId.

**Structural compatibility does not mean semantic compatibility.** If InventoryReserved once meant “stock has been reserved” and was silently changed to mean “reservation request received”, old consumers can wrongly confirm orders even though the JSON schema did not change.

Principles:

- Do not arbitrarily change the meaning of published fields.
- Add fields following backward/forward compatibility policies.
- Provide deprecation/migration periods for breaking changes.
- Use contract tests and schema compatibility checks.
- Consumers must tolerate messages from producers/consumers on different supported versions.
- Replaying old events must be designed around version and retention contracts.

## 15. Data Ownership and Business Semantics Drive Communication

In the Order–Inventory–Payment model:

| Context | Owns | Should not do |
|---|---|---|
| Order | Order lifecycle, state machine, workflow coordination | Directly write stock or Payment transactions |
| Inventory | Available stock, reservations, releases | Let other services update stock tables directly |
| Payment | Payment intents, transactions, reconciliation, refunds | Let Order modify payment tables directly |
| Notification | Sending notifications, retries, and delivery status | Decide OrderConfirmed based on SMTP failures |

Good communication goes through contracts published by the owner. If all services read and write a shared table, adding an event bus does not create business autonomy. Similarly, giving each service its own container and DB does not guarantee well-bounded business responsibilities.

## 16. Complete Sample Workflow: Order–Inventory–Payment

### 16.1. Requirements

- UI receives an operationId quickly.
- Inventory decides stock reservations.
- Payment never double-charges the same logical attempt.
- If Payment is declined after stock was reserved, Inventory must release the reservation.
- Notification can be delayed without invalidating OrderConfirmed.
- Users can query terminal and ambiguous statuses.

### 16.2. Happy path

~~~mermaid
sequenceDiagram
    participant U as User
    participant O as Order
    participant B as Broker
    participant I as Inventory
    participant P as Payment
    participant N as Notification
    U->>O: POST /orders + Idempotency-Key
    O->>O: Commit PENDING + outbox
    O-->>U: 202 + orderId
    O->>B: ReserveInventory
    B->>I: ReserveInventory
    I->>I: Commit reservation
    I->>B: InventoryReserved
    B->>O: InventoryReserved
    O->>B: AuthorizePayment
    B->>P: AuthorizePayment
    P->>P: Commit idempotent result
    P->>B: PaymentAuthorized
    B->>O: PaymentAuthorized
    O->>O: Commit CONFIRMED + outbox
    O->>B: OrderConfirmed
    B->>N: OrderConfirmed
    N->>N: Send notification and retry independently
    U->>O: GET /orders/{id}
    O-->>U: CONFIRMED
~~~

**Sync segments:** POST acceptance and GET status.

**Async segments:** ReserveInventory command, InventoryReserved event, AuthorizePayment command, PaymentAuthorized event, OrderConfirmed event.

**Local transactions:** Each service updates only the data it owns; there is no distributed transaction across the entire flow.

### 16.3. Inventory out of stock

~~~text
PENDING
  -> ReserveInventory
  -> InventoryRejected(reason=OUT_OF_STOCK)
  -> REJECTED
~~~

Order does not issue AuthorizePayment when stock reservation preconditions fail.

### 16.4. Payment declined

~~~text
INVENTORY_RESERVED
  -> AuthorizePayment
  -> PaymentRejected
  -> ReleaseInventory
  -> InventoryReleased
  -> CANCELLED
~~~

If ReleaseInventory fails, Order transitions to **COMPENSATION_PENDING** and reconciles. Do not conclude CANCELLED before compensation completes per contract.

### 16.5. Payment succeeds but response/event is lost

Payment may have committed or the provider may have charged while Order still sees PAYMENT_PENDING. Recovery requires using the same operationId/idempotency key, event replay, or querying Payment by transaction reference. Do not issue a new charge with a different key before determining the outcome.

### 16.6. Notification fails

Once Order is CONFIRMED, an email delivery failure should generally not turn the order into a failure. Notification owns retries, DLQ, alerts, and delivery status; Order retains its confirmed business state.

### 16.7. Suggested states

| State | Meaning |
|---|---|
| PENDING | Request has been persisted and is being processed |
| INVENTORY_PENDING | Waiting for stock reservation result |
| PAYMENT_PENDING | Waiting for Payment result |
| CONFIRMED | Order confirmation conditions have been met |
| REJECTED | Business preconditions were not met |
| COMPENSATION_PENDING | Undoing a previously committed step |
| CANCELLED | Valid cancellation process completed |
| REVIEW_REQUIRED | Outcome unclear; reconciliation needed |

State names depend on the domain, but intermediate states should not be hidden just to show only two UI labels SUCCESS/FAILED. When an outcome is unknown, the system must expose the current truth accurately.

## 17. Code/Pseudocode Patterns

### 17.1. Synchronous query via a port

~~~java
public interface InventoryQueryPort {
    Availability getAvailability(String sku, Duration deadline);
}

// Application service pseudocode:
Availability a = inventoryQuery.getAvailability(
        "SKU-8", Duration.ofMillis(300)
);
return a.canSell(2) ? Preview.available() : Preview.unavailable();
~~~

The Availability and Preview types are application-defined domain examples. A preview query must not be treated as proof of a committed reservation.

### 17.2. Async acceptance and outbox

~~~text
submitOrder(command):
    validate command
    transaction:
        existing = findByIdempotencyKey(command.key)
        if existing exists:
            return existing.orderId and status
        order = createOrder(PENDING)
        insertOutbox(ReserveInventory, order.id, stableMessageId)
    return Accepted(order.id, statusUrl)
~~~

The work record must be durably persisted **before** returning Accepted.

### 17.3. Idempotent consumer

~~~text
on PaymentAuthorized(event):
    transaction:
        if event.id already processed:
            return
        order = loadOrder(event.orderId)
        if order.status == PAYMENT_PENDING:
            order.transition(CONFIRMED)
            insertOutbox(OrderConfirmed)
        else:
            reconcile unexpected transition
        mark event.id processed
~~~

Do not unconditionally update state on receiving an event; enforce valid transitions and protect against duplicate/late events.

### 17.4. GET status

~~~http
GET /orders/O-101

HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "O-101",
  "status": "PAYMENT_PENDING",
  "lastUpdatedAt": "2026-11-11T09:02:00Z"
}
~~~

Even when using WebSocket/SSE to push status updates, the client still needs a way to resynchronize from GET after a disconnect or missed update.

## 18. Observability: Tracking Both Acceptance and Completion

In a synchronous model, one request trace captures most of the waiting path. With async, an operation can span dozens of messages and process restarts. Connect **business operation IDs** with **technical traces/correlation**.

- **traceId:** Links spans in distributed tracing; async flows can use propagation or span links.
- **correlationId:** Links messages belonging to the same business flow.
- **causationId:** Points to the operation that caused the current message.
- **operationId/orderId:** Stable identifier for users and reconciliation.
- **eventId/messageId:** Identifies a message for deduplication/tracking.
- **attempt:** Attempt number to measure retry amplification.

Do not use orderId/customerId as high-cardinality metric labels; controlled logs/traces are the right place. Never log tokens or sensitive data.

### Metrics to measure

| Metric | Purpose |
|---|---|
| API p50/p95/p99 latency | Latency of synchronous calls |
| Timeout/error rate | Network, dependency, and deadline failures |
| In-flight requests/connections | Waiting resource pressure |
| Retry attempts and retry budget | Whether failures are amplifying load |
| Queue depth and oldest message age | Whether consumers are falling behind |
| Consumer processing duration | Worker bottlenecks |
| DLQ count and replay count | Work failing automatic recovery |
| Accepted → Completed duration | True duration of the business operation |
| Stuck operations | Operations staying in intermediate states beyond threshold |
| Compensation/reconciliation rate | Distributed workflow failures and recovery effectiveness |
| End-to-end success rate | Actual business outcome |

If POST /orders returns 202 in 50 ms but only 70% of orders complete within 5 minutes, the experience cannot be considered good based solely on API response latency. Separate SLOs are needed for **acceptance** and **business completion**.

## 19. Security in Communication Models

**Sync API:** Caller/service authentication, resource-level authorization, TLS, rate limiting, payload validation, deadlines, and internal API access controls. Do not trust every forwarded header merely because a request passed through a gateway.

**Async messaging:** Define topic/queue ACLs, producer/consumer identities, payload and sensitive-data limits, and retention/replay policies. Messages in DLQs can persist for a long time and require appropriate access control.

**Webhook:** Verify sender authenticity via signatures or equivalent mechanisms; enforce freshness/replay protection and idempotent consumers. External callbacks must not automatically hold permission to mutate arbitrary domain state.

**Hybrid status/cancel API:** POST creation, GET status, and cancel commands must enforce the same authorization scope. User A must never be able to read or cancel User B’s operation simply by guessing operationId.

## 20. Anti-Patterns to Avoid

1. **Overly deep sync call chains:** Client → Gateway → Order → Inventory → Pricing → Promotion → Payment. Availability and latency become chained together. Review boundaries, read models, parallelism, or async post-processing.
2. **Publishing events then waiting for all consumers:** An event bus only changes transport; temporal coupling remains if the producer blocks on Notification/Analytics before responding.
3. **Using events as ownerless commands:** OrderCreated does not automatically mean Inventory must reserve stock and Payment must charge; explicit workflow contracts are required.
4. **Returning 200/201 upon merely enqueuing:** Users mistake acceptance for completion. Use 202 and an accepted status.
5. **In-process fire-and-forget:** Returning Accepted and spawning a thread without persisting a job; restarts can lose work.
6. **Retrying POST with a new key:** Causes double payments or duplicate reservations when the first attempt committed but the response was lost.
7. **Believing broker once-only delivery guarantees once-only side effects:** Consumers still need idempotency at the business boundary.
8. **Putting full internal schemas into events:** Consumers couple to producer internals and breaking changes become frequent.
9. **Ignoring queue lag/DLQ:** Work piles up indefinitely while the API keeps returning 202 quickly.
10. **Every service reading/writing a shared database:** Communicating over a broker provides no real autonomy if business and data ownership remain entangled.
11. **Request–reply over a queue with short blocking timeouts:** Adds broker hops and queue lag without removing temporal coupling.
12. **Treating a timeout as a definite business failure:** Reconciliation is required because side effects may already have happened.
13. **Forcing simultaneous releases for every contract change:** Use schema evolution, contract tests, and versioning.
14. **Overusing async for operations requiring immediate answers:** Adds complexity without value; consider sync queries.
15. **Scaling consumers infinitely to clear backlog:** The bottleneck may be the DB or an external API; apply backpressure and capacity planning.

## 21. Pattern Selection Matrix by Use Case

| Use case | Needed immediately | Can process later | Suitable approach |
|---|---|---|---|
| View product details | Display information | View analytics | Sync query + async analytics |
| View estimated stock | Current estimate | Projection updates | Sync query or read model |
| Apply promo code | Validity and discount amount | Usage statistics | Sync decision + async telemetry |
| Create multi-step order | Accepted orderId | Stock reservation, payment, notification | Sync acceptance + async saga |
| Payment needing immediate result | Authorization result | Settlement/notification | Sync step if SLO permits + async post-processing |
| Export large report | Job created | File generation, notification | Async job + GET status |
| Send post-order email | Not needed in request | Email send retries | Async event/queue |
| Order summary page | Display view | Multi-domain data sync | Async projection + sync query |
| Multi-step approval workflow | Current request state | Approval stages | Async workflow + status |
| BFF fetching multiple sections | Mandatory info | Optional recommendations | Parallel sync + partial fallback |

These options are starting recommendations; verify latency, consistency, and business rules in each system.

## 22. Practice Lab: Designing a Hybrid Flow and Verifying Failures

**Prompt:** Design an Order–Inventory–Payment–Notification system. Inventory can respond quickly under normal conditions, Payment sometimes waits a long time for confirmation, and Notification can fail for several minutes.

### Step 1 — Write responsibility contracts

Build a table:

- GetAvailabilityPreview: query, owned by Inventory;
- CreateOrder: command, owned by Order;
- ReserveInventory: command, owned by Inventory;
- InventoryReserved/Rejected: events from Inventory;
- AuthorizePayment: command, owned by Payment;
- PaymentAuthorized/Rejected: events from Payment;
- OrderConfirmed: event from Order;
- SendConfirmationEmail: work owned by Notification.

Identify which steps the user needs to know immediately and which can wait.

### Step 2 — Draw three diagrams

Draw a fully synchronous HTTP version, a fully asynchronous version, and a hybrid version. State temporal coupling, consistency, where business state is stored, and recovery mechanisms for each.

### Step 3 — Design APIs and events

Draft samples for POST /orders, GET /orders/{id}, ReserveInventory, and PaymentAuthorized. Include idempotency keys, correlationId, eventId, versions, statuses, and error semantics.

### Step 4 — Design transaction/outbox

Write pseudocode showing Order(PENDING) and the outbox committed in the same transaction. Explain duplicate relay publishes, consumer crashes before ACK, and Payment completing while Order has not yet received the event.

### Step 5 — Fault injection

Simulate:

1. Inventory returning out of stock.
2. Payment committing and then losing the response/event.
3. Broker unavailability.
4. Consumer receiving duplicate/out-of-order events.
5. Notification encountering continuous SMTP failures.
6. User resubmitting POST after a timeout.

Each case must yield a valid final state, zero duplicate business side effects, and observable signals.

### Step 6 — Measure SLOs

Track acceptance latency, time to complete, consumer lag, DLQ, retry count, pending compensations, and operations needing reconciliation. Propose thresholds aligned with real requirements.

### Step 7 — Write an ADR

Document why sync, async, or hybrid was chosen for each interaction; note alternatives, trade-offs, risks, rollback/replay approaches, business rationale, and re-evaluation triggers.

**Deliverables:** Model selection table, two or three sequence diagrams, API/event contracts, state machine, outbox pseudocode, fault injection results, and a reviewable ADR.

## 23. Review Questions

1. How does synchronous communication differ from blocking I/O?
2. Is HTTP returning 202 Accepted synchronous or asynchronous? Answer across both layers: request and business workflow.
3. When should GetAvailabilityPreview use synchronous HTTP, and when does it need a read projection?
4. Why does an OrderCreated event not imply Payment has completed?
5. How can a broker request–reply flow still exhibit temporal coupling?
6. Why should you avoid chaining 6–7 synchronous dependencies on the user-waiting path?
7. If Notification crashes, should OrderConfirmed fail? What conditions determine this?
8. What failure window between DB commit and message publish does the outbox solve?
9. Why is an idempotent consumer still required when using an outbox?
10. When an Order POST times out but Payment already committed, how must idempotency and reconciliation work?
11. How can an event-driven system still suffer from semantic coupling?
12. How do saga orchestration and choreography differ in flow ownership and compensation?
13. When should you use polling, SSE, WebSocket, or webhooks to return async results?
14. If a consumer receives event version 5 and then version 4, how do you prevent state regression?
15. Why is low queue depth insufficient to prove a good completion SLO?
16. When a message lands in a DLQ, who owns the business state?
17. Why does replacing REST with a broker not turn a cross-domain transaction into ACID?
18. In BFF fan-out, what data can be returned partially when a dependency times out?
19. How do you measure the true benefit of hybrid beyond just POST 202 response latency?
20. What criteria will you use to pick a transport for a new use case?

## 24. Production Readiness Checklist for Communication Models

- [ ] Every interaction is classified as a query, command, or event with a clear owner.
- [ ] **Accepted** and **BusinessCompleted** milestones are clearly separated.
- [ ] Steps requiring immediate responses have appropriate deadlines and SLOs.
- [ ] Async workflows have an operationId, state machine, and status lookup mechanism.
- [ ] APIs define clear error contracts, idempotency, and timeout/retry policies.
- [ ] Messages include schema/version, eventId, correlationId, and required metadata.
- [ ] Consumers tolerate duplicates, delayed events, and out-of-order delivery.
- [ ] State writes and event publication use an outbox or equivalent durability mechanism.
- [ ] Retries are bounded with backoff and jitter and cannot amplify load indefinitely.
- [ ] Queues have lag/oldest-age metrics, DLQs, and replay runbooks.
- [ ] Multi-service workflows define compensation and reconciliation where needed.
- [ ] UI does not treat 202 as final success; timeouts are not treated as definite business failures.
- [ ] Separate SLOs exist for acceptance and end-to-end business completion.
- [ ] Auth/authz are enforced on APIs, brokers, webhooks, and status endpoints.
- [ ] Tested for lost responses after commit, broker outages, duplicate events, consumer restarts, and compensation failures.
- [ ] Chosen tools serve business requirements, latency, consistency, throughput, and operational cost.

**Conclusion:** Synchronous communication fits when timely results are needed to decide immediately. Asynchronous communication fits long-running processing, event-based integration, and bounded load buffering via queues. In real-world Microservices systems, **hybrid models** often preserve good user experience while decoupling background post-processing and cross-domain workflows. Correctness depends on contracts, state machines, data ownership, idempotency, outboxes, observability, and reconciliation across service boundaries.