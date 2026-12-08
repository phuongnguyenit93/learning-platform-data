# Local Failures and Non-Simultaneous Failure States in Microservices

> Topic: **Software Architecture → System Architecture → Microservices**  
> Knowledge Group: **Distributed Systems Fundamentals**

## Learning Objectives

After this lesson, learners will be able to:

- Explain **local failure** and **partial failure** in distributed systems, distinguishing failures of an instance, a service, a call, and an entire business workflow.
- Recognize why components **do not detect an incident simultaneously** and why a timed-out request may have already been processed successfully.
- Interpret **succeeded, failed, in-progress, and indeterminate outcome** states without conflating the caller's observation with the provider's truth.
- Design state coordination across orders, inventory, and payments when steps complete or fail at different times.
- Select appropriate measures such as timeouts, controlled retries, idempotency, transactional outbox, reconciliation, sagas, and distributed observability.

## 1. Why Does "One Broken Part" Not Mean "The Whole System Is Broken"?

In a single-process application, function calls tend to share a process lifecycle. With microservices, each service may run multiple instances across multiple machines over a network and use its own database or broker. Thus one part can operate normally while another is slow, disconnected, or stopped.

Example of an ordering system:

~~~text
Customer
    |
    v
[API Gateway] -------> [Order Service] ---------> [Order DB]
                            |
                            +----> [Inventory Service] ---> [Inventory DB]
                            |
                            +----> [Payment Service] -----> [Payment DB]
                                            |
                                            +----> External Payment Gateway
~~~

Suppose Payment Service loses connectivity to the payment gateway:

- Order Service and Inventory Service may still function.
- The system may still accept new requests, though it may not complete payments.
- An in-flight payment command may have already been processed by the payment gateway before the link dropped.
- The user may experience a timeout even though the charge was recorded.
- A background job handling webhooks or reconciliation can update the state afterward.

This is the hallmark of **partial failure**: a subset of components or operations fails while others continue running. Faults can reside in a process, host, connection, dependency, resource, data, or logic branch.

### 1.1. Levels of "Failure" to Distinguish

| Level | Example | What Can Be Concluded |
| --- | --- | --- |
| **Instance failure** | One Pod of Order Service crashes | That instance cannot serve; other replicas may still be working. |
| **Request failure** | A request returns 503 or times out | The observed request failed/did not complete; do not infer the whole service is dead. |
| **Dependency failure** | Payment cannot reach the external gateway | A dependent capability may be temporarily unavailable. |
| **Service-level outage** | All Payment instances fail to serve valid requests | Payment capability is disrupted, even while other services remain healthy. |
| **Workflow failure** | Order created, but stock reservation rejected | Ordering workflow did not reach its goal; does not mean order creation auto-rolled back. |
| **Data inconsistency** | Order shows "paid", Payment shows "unpaid" | Views/sources of truth disagree; root cause and convergence mechanism needed. |

An instance failure may be masked by a load balancer. Conversely, many healthy instances can still return business errors if a shared database is overloaded. Never infer the health of the entire system from a single HTTP status or a single health check.

### 1.2. Local Failure vs. Partial Failure

A **local failure** is a fault occurring within the scope of a specific component or operation: process out-of-memory, rolled-back transaction, exhausted thread pool, or a request violating a data constraint. It may already be isolated and handled inside that component.

**Partial failure** describes system-level impact: part of the system cannot fulfill its responsibility while other parts continue operating. A local failure can cause a partial failure, though not every local failure escalates into a broad incident. Conversely, a network loss between two services can create a partial failure even though **both processes are running**.

Example:

~~~text
Inventory Service
  - JVM is still alive
  - /health responds
  - database is still reachable

Order Service
  - cannot connect to Inventory within 3 seconds
  - stock reservation request times out
~~~

At that moment, Order only knows **it did not receive an answer on time**. Order cannot conclude with certainty whether Inventory is dead, did not process the request, or processed it and lost the response.

## 2. What Does "Non-Simultaneous Failure States" Mean?

In distributed systems, components do not share a single execution state or a perfect global clock. Information travels across networks, queues, callbacks, and databases with varying delays. Therefore, **the moment an incident occurs, the moment it is detected, the moment it is recorded, and the moment the user learns of it can all differ**.

A workflow can consist of sequential or asynchronous steps. During a fault, different steps can transition states at different times:

~~~text
Time --------------------------------------------------------->

Order:      CREATED ---- PENDING_PAYMENT -------- CONFIRMED
Inventory:  RESERVING --- RESERVED ---------------- RESERVED
Payment:    REQUESTED -- PROCESSING -- SUCCEEDED
Network:    OK ---------- TIMEOUT ----- RECOVERED
Client:     SUBMITTED --- "Outcome unknown" --- Sees confirmation
~~~

At the moment of timeout, Payment may have succeeded while Order has not yet received evidence. As a result, **observed state across parties is not instantaneously consistent**. Once connectivity recovers, webhooks, events, or reconciliation jobs help components converge to the correct outcome.

Three concepts should be separated:

1. **Execution time:** when the operation actually happens at its owner, e.g., Payment records a transaction.
2. **Observation time:** when another component sees the result, e.g., Order receives `PaymentSucceeded`.
3. **Business decision time:** when the system has sufficient evidence to change order state, ship goods, or notify the final outcome.

The three times may coincide closely in happy paths, but must never be assumed to always coincide.

### 2.1. Asynchrony Happens Even Without Message Queues

Even a synchronous HTTP flow can have skewed failure states:

~~~text
t0  Order sends POST /payments
t1  Payment receives request, processes transaction
t2  Payment records SUCCEEDED
t3  Response from Payment is lost on the network
t4  Order times out, records UNKNOWN state
t5  Reconciliation job verifies transaction succeeded
t6  Order updates to PAID
~~~

At t4, timeout is the **result of waiting**, not proof that t2 did not happen. If Order marks `PAYMENT_FAILED` on its own and calls payment again without idempotency, the user may be charged twice.

### 2.2. Why Do Components Have Different Views?

- **Network latency:** packets arrive slowly, traverse multiple hops, or get dropped.
- **Different timeouts:** client expires waiting before the server actually finishes.
- **Queueing:** events are produced but sit in the broker or consumer backlog.
- **Independent scheduling:** processes receive CPU time at different moments; an instance may be in garbage collection or restarting.
- **Retry mechanisms:** the same request can arrive multiple times at different moments.
- **Data replicas:** caches, read replicas, or projections can lag behind the primary write source.
- **Clock skew:** timestamps on different machines do not yield a reliable absolute order for all events.

Therefore, **do not use timestamps on two machines to definitively infer causal order** without a communication relationship or appropriate ordering mechanism. Rely on artifacts such as request IDs, message IDs, state versions, sequence numbers, or "event A caused B" relationships.

## 3. Outcome Observation Model: Succeeded, Failed, and Unknown

When a caller invokes a remote service, distinguish **provider truth** from **caller observation**.

| Caller Observes | What May Have Happened at Provider | Action to Consider |
| --- | --- | --- |
| Valid success response | Provider commits to having completed its part per contract | Record exact success semantics; do not assume extra steps outside contract. |
| Clear business error like "out of stock" | Provider evaluated condition and rejected operation | Record business failure; usually do not retry verbatim unless data changed. |
| Cannot connect before sending request | Request may not have reached provider, though evidence depends on network layer | Classify error; retry if contract permits. |
| Timeout after sending | Provider may not have received, may be running, may have succeeded, or may have failed | Mark **UNKNOWN/IN_DOUBT**; query outcome and retry safely if designed. |
| Connection dropped while receiving response | Provider may have committed before response was lost | Use operation ID/idempotency key to query or reconcile. |
| Receives 5xx | Provider system not serving normally; side effect may have happened depending on failure point and contract | Do not auto-treat every 5xx as "did nothing"; evaluate retry semantics. |

The **UNKNOWN** state does not mean the provider has an `UNKNOWN` status in its database. It represents **lack of information at the observer**. In some business domains, it must be persisted as a technical state like `VERIFYING` or `PAYMENT_RESULT_PENDING` to drive reconciliation.

### 3.1. Technical Errors vs. Business Failures

- **Technical error:** timeout, broker unavailable, connection reset, database failover, process crash. Indicates a problem in the processing channel.
- **Business failure:** out of stock, card declined, insufficient limit, order already cancelled. Represents a conclusion under domain rules.
- **Unknown outcome:** insufficient evidence to confirm success or failure. Especially common when the response path is lost.

If Payment returns "card declined" per contract, Order can transition to `PAYMENT_REJECTED`. If Order only experiences a timeout, recording `PAYMENT_REJECTED` would be a false assumption. The safe approach is typically keeping a verifying state and defining a separate handling deadline.

### 3.2. "No Response Received" Does Not Prove "No Side Effect Occurred"

Consider a mutating command:

~~~text
Caller                 Provider                  Database
   | POST /reserve         |                          |
   |---------------------->|  BEGIN                   |
   |                       |  UPDATE reservation      |
   |                       |------------------------->|
   |                       |  COMMIT                  |
   |                       |<-------------------------|
   |   X response lost     |                          |
   | ...timeout...         |                          |
~~~

The provider committed to the database. The caller never saw the outcome. Resending the command as a new transaction can reserve stock twice if the provider lacks duplicate-request recognition.

Core takeaway: **transport failure** is not equivalent to **business transaction failure**.

## 4. A Case Study: Orders, Stock Reservation, and Payment

Suppose a system has three services:

- **Order Service** owns the order lifecycle.
- **Inventory Service** owns stock levels and reservations.
- **Payment Service** owns payment requests and outcomes.

A "successful" order must meet system-defined domain conditions, such as successful stock reservation and successful payment. However, there is no single shared ACID transaction automatically spanning all three databases.

### 4.1. Fault-Free Flow

~~~text
Client               Order              Inventory           Payment
  | CreateOrder         |                    |                  |
  |-------------------->|                    |                  |
  |                     | Reserve            |                  |
  |                     |------------------->|                  |
  |                     |<---- RESERVED -----|                  |
  |                     | Charge                                |
  |                     |-------------------------------------->|
  |                     |<---------------- SUCCEEDED -----------|
  |<---- CONFIRMED -----|                    |                  |
~~~

Each service commits data within its own boundary. Once conditions are met, Order Service updates order status and returns a response per contract.

### 4.2. Flow with Failures at Multiple Points in Time

| Logical Time | Order | Inventory | Payment | Client Observation |
| --- | --- | --- | --- | --- |
| T0 | Saved order `PENDING` | Command not yet received | Command not yet received | Order submitted |
| T1 | Sent `Reserve` | Processing | Command not yet received | Waiting |
| T2 | Knows `RESERVED` | Reservation committed | Command not yet received | Waiting |
| T3 | Sent `Charge` | `RESERVED` | Received and processing payment | May still be waiting |
| T4 | Timed out waiting for Payment; saved `VERIFYING` | `RESERVED` | Actually `SUCCEEDED` | UI shows "Verifying" |
| T5 | Event not yet received due to broker lag | `RESERVED` | Published `PaymentSucceeded` | May view temporary status |
| T6 | Receives event or reconciles outcome | `RESERVED` | `SUCCEEDED` | UI transitions to `CONFIRMED` |

At T4, if Order immediately refunds or releases stock assuming Payment failed, it can trigger compensation at the wrong time. When receiving `PaymentSucceeded` at T6, Order must evaluate its current state and transition rules.

### 4.3. Impact of Reordering and Duplicates

Suppose due to retries and delays, Order receives events in this order:

~~~text
T1: PaymentSucceeded(payment-7)
T2: PaymentProcessing(payment-7)     (stale event arriving late)
T3: PaymentSucceeded(payment-7)      (redelivered event)
~~~

If handled naively as "overwrite status on every incoming event", Order could regress from `PAID` back to `PROCESSING` or dispatch shipment twice.

A safe design requires:

- Using **paymentId/operationId** to identify the transaction under consideration.
- Checking **valid transitions**: `PAID` does not regress to `PROCESSING` merely because an older message arrives late.
- Detecting duplicate events via **eventId**, aggregate version, or idempotent handlers.
- Recording state updates and an "event processed" marker within an appropriate transaction boundary where possible.
- When events conflict, performing **reconciliation** against Payment's source of truth instead of guessing from arrival order.

A late-arriving message may still be accurate historical data; the bug occurs when a consumer uses it to overwrite current state without checking semantics and ordering.

## 5. Designing a State Machine Resilient to Partial Failures

A boolean like `paymentSuccess=true/false` is rarely sufficient to represent a process with timeouts, slow processing, and verification steps.

An example order state diagram:

~~~text
              +----------------+
              |    CREATED     |
              +-------+--------+
                      |
                      v
             +------------------+
             | RESERVING_STOCK  |
             +---+----------+---+
                 |          |
          reserved         rejected
                 |          v
                 v       REJECTED
          +----------------+
          | PAYMENT_PENDING|
          +-------+--------+
                  |
            send request
                  v
          +----------------+
          | PAYMENT_CHECK  |
          +---+--------+---+
              |        |
       verified paid    verified rejected
              |        |
              v        v
          CONFIRMED   COMPENSATING
                           |
                           v
                        CANCELLED
~~~

This is an **illustrative model**, not a mandatory state list for every system. State names and transition conditions must be grounded in actual business requirements.

### 5.1. State Machine Principles

1. **Separate intermediate states from terminal states.** `PAYMENT_CHECK` may span minutes; `CONFIRMED` or `CANCELLED` generally carry conclusive order-level meaning.
2. **Every transition is conditional.** For instance, transition to `CONFIRMED` only with valid payment evidence and an active reservation.
3. **Do not blindly trust message arrival order.** Rely on identifiers and state versions; handle stale events via explicit rules.
4. **Ensure safe duplicate handling.** A redelivered success event must not trigger a second shipment or second charge.
5. **Every temporary state needs an exit.** Have monitoring jobs, deadlines, alerts, and verification procedures instead of hanging indefinitely.
6. **Decisions are durably persisted.** Holding state only in a single instance's RAM loses progress when a Pod restarts.

Example transition rules:

| Current State | Signal | Transition | Notes |
| --- | --- | --- | --- |
| `PAYMENT_PENDING` | `PaymentRequested` persisted | `PAYMENT_CHECK` | Do not treat sending a request as already paid. |
| `PAYMENT_CHECK` | Valid `PaymentSucceeded` | `CONFIRMED` | Verify `paymentId`, `amount`, `orderId`, and reservation status. |
| `PAYMENT_CHECK` | Confirmed `PaymentRejected` | `COMPENSATING` | Start releasing reservation if stock was reserved. |
| `PAYMENT_CHECK` | HTTP timeout | `PAYMENT_CHECK` | Continue verification; do not infer failure yet. |
| `CONFIRMED` | Duplicate `PaymentSucceeded` | `CONFIRMED` | Ignore duplicate side effects; can still record metric. |
| `CONFIRMED` | Late `PaymentProcessing` | `CONFIRMED` | Disallow backward state transition. |
| `COMPENSATING` | `ReleaseStockSucceeded` | `CANCELLED` | Complete only after required compensation conditions are met. |

If a business flow can change after being "final", model a **new transition** such as `REFUND_PENDING`/`REFUNDED` instead of silently altering the meaning of `CONFIRMED`.

### 5.2. Where Are the Limits of Local Transactions?

~~~text
Order DB transaction:
  - save Order = PAYMENT_CHECK
  - save OutboxEvent = PaymentRequested
  - COMMIT

Payment DB transaction (independent):
  - save PaymentAttempt = SUCCEEDED
  - COMMIT
~~~

The first transaction only guarantees atomicity among changes inside Order DB. It does **not automatically** commit or roll back Payment DB. When a downstream step fails, Order needs forward-recovery or compensation workflows per the business contract.

## 6. Timeouts, Retries, and Idempotency: Three Inseparable Mechanisms

### 6.1. Timeout Is a Wait Limit, Not Proof of Failure

Callers need timeouts to avoid hanging forever. Yet a timeout only bounds **how long the caller is willing to wait**. It does not guarantee the server has stopped processing.

Consider:

- **Connection timeout:** limit for establishing a connection.
- **Request/read timeout:** limit for waiting on a call's response.
- **Overall deadline:** time limit for the entire operation/request spanning multiple services.
- **Business deadline:** business time limit, e.g., holding a stock reservation for at most a defined duration.

If the API Gateway waits 2 seconds, Order waits 3 seconds on Inventory, and Inventory waits 5 seconds on the database, conflicting limits cause wasted work after the client has given up. Deadlines should be propagated across hops and cancellation supported where appropriate, though sending a cancel signal **does not guarantee side effects are rolled back**.

### 6.2. Conditional Retries

Retries make sense for certain transient faults, yet retries can add load precisely when the system is overloaded. Every layer retrying multiplies call counts:

~~~text
Gateway retries 3 times
   x Order retries 3 times
      x Payment retries 3 times
          = up to 27 attempts for one logical operation
~~~

This illustrates **retry amplification**, even before client/broker retries.

Principles:

- Only retry when **the contract explicitly specifies safe conditions** and the error is likely transient.
- Use **bounded retries**, exponential backoff, and jitter; respect deadlines and `Retry-After` if present.
- Avoid multiple layers independently retrying the same operation without a shared budget.
- Do not endlessly retry a definite business error, such as ordered quantity exceeding available stock.
- For operations with side effects, require **idempotency** or a query/reconciliation step before issuing another attempt.
- Monitor attempt counts, latency, and downstream impact.

### 6.3. What Is Idempotency?

An **idempotent** operation means repeating the same logical request produces no additional business changes beyond the effect accepted on the first execution. This differs from requiring identical response bytes at all times, though many APIs return the stored result for consumer convenience.

Example:

~~~http
POST /v1/payments
Idempotency-Key: order-1001-payment-v1
Content-Type: application/json

{
  "orderId": "order-1001",
  "amount": 340000,
  "currency": "VND"
}
~~~

If the request times out, the client calls again with **the same key for the same logical operation**. Payment Service can return the status or result of the prior payment attempt instead of creating a new transaction.

Simply attaching a header is not enough. The provider must design:

- Key scoping: by tenant, customer, order, or operation type.
- Payload validation: same key with different data must be handled per published contract.
- Durable persistence of attempt status and appropriate result/operation ID.
- Handling **concurrent** duplicate requests, e.g., via unique constraints and appropriate transactions/locking.
- Key TTL and post-expiration policy; callers must not assume keys live forever.
- Distinguishing responses for completed operations versus operations still `IN_PROGRESS`.

**Idempotency on internal APIs does not automatically protect side effects on external systems.** Payment Service must also use idempotency identifiers/keys supported by the external payment gateway or corresponding reconciliation flows.

### 6.4. At-Most-Once, At-Least-Once, and Practical Processing

| Delivery/Processing Model | Capability | Trade-off |
| --- | --- | --- |
| **At-most-once** | Does not actively redeliver after one delivery attempt | Tasks/messages may be lost on failure. |
| **At-least-once** | Redelivers to increase likelihood of processing | May deliver or process duplicates. |
| **Exactly-once** | Some platforms guarantee within very specific defined boundaries | Never assume all side effects across services, DBs, and external APIs execute once. |

With at-least-once delivery, consumers must tolerate duplicate messages. Financial operations require an **idempotent business effect**, not merely "having acked a message".

## 7. Preventing Message Loss at Data Storage Boundaries

A subtle bug is **dual write**: a service writes to its database and sends a message, yet the two actions are not inside a single atomic transaction.

~~~text
Step 1: Order DB commits status PAYMENT_CHECK
Step 2: Process crashes before publishing PaymentRequested
=> State changed, but Payment never receives the command
~~~

Reversing the order to publish before commit creates the opposite window: an event is sent successfully, yet Order data rolls back. Both naive orderings leave failure windows.

### 7.1. Transactional Outbox

A common approach:

1. Within the **same Order DB transaction**, store the business state and an outbox record.
2. A separate publisher reads the outbox and sends the event/message to the broker.
3. Only after receiving proper confirmation does the publisher mark it sent; on crash, it can re-send.
4. Consumers use idempotent handlers or inbox/deduplication to tolerate duplicates.

~~~text
Order Service
  BEGIN DB TRANSACTION
     UPDATE orders SET status = PAYMENT_CHECK ...
     INSERT INTO outbox(event_id, type, payload, status) ...
  COMMIT

Outbox Publisher ----> Message Broker ----> Payment Consumer
       retry                                   deduplicate
~~~

Outbox reduces the risk of **DB committed yet event permanently lost due to process crash**. It **does not mean the message is delivered once**: the publisher can send successfully and crash before marking sent, so consumers still need duplicate handling.

If Payment receives a message and crashes after executing the side effect but before acking, the broker may redeliver. Combine message IDs, business operation IDs, transaction records, and processed-state tracking to avoid repeating effects.

### 7.2. Inbox/Deduplication and Message Ordering

A consumer can persist processed `eventId`s in the same transaction as its local data update. When encountering a duplicate, it detects it and skips the side effect. However, a new event ID representing the same business operation can also cause duplication; therefore message deduplication and **idempotency by business key** are two distinct layers.

If ordering is required, consider:

- Per-`orderId` sequence/version independent of machine clocks.
- Aggregate-based partition keys to preserve ordering within broker-defined scopes.
- Optimistic concurrency on domain records.
- Buffering or re-querying state when missing versions are detected.

Do not assume global ordering across all partitions, all services, and all transports.

## 8. Sagas and Compensation When Failures Happen at Different Times

An inter-service transaction is commonly expressed as a **sequence of local transactions**. A Saga coordinates steps and recovery actions when a step fails to meet requirements.

Example:

~~~text
1. Order creates PENDING order
2. Inventory reserves stock
3. Payment collects funds
4. Order confirms order

If step 3 is verified as failed:
    -> Request Inventory to release stock
    -> Update order status based on compensation outcome
~~~

Two common approaches:

- **Choreography:** services react to each other's events per agreed rules; removes a central coordinator, though the overall flow can become harder to trace.
- **Orchestration:** a coordinating component/workflow process decides the next step and tracks saga state; typically easier to observe end-to-end, though the orchestrator itself must persist progress and recover on failure.

Neither approach is automatically best for every system. What matters is **which service owns which decision, which steps can be compensated, and when termination may be declared**.

### 8.1. Compensation Is Not a Physical Rollback

A compensating action is a **new business operation** that mitigates or reverses the effect of an earlier step. It can fail itself and may not restore the world exactly as if the operation never occurred.

Examples:

- Stock reserved → releasing the reservation is a relatively straightforward compensation.
- Payment charged → refunding is a separate transaction with latency, fees, controls, and a `REFUND_PENDING` state.
- Email sent → you cannot "unsend" an email via database rollback.
- Goods shipped → requires a return workflow; shipment history cannot simply be erased.

Therefore, when Payment times out and the outcome is unknown, **do not rush to refund**. First identify and verify which transaction actually succeeded.

### 8.2. Preventing Stuck States

A saga must be designed so it does not remain stuck indefinitely in `PAYMENT_CHECK` or `COMPENSATING`:

- Persist state, attempt count, operation ID, deadline, and next step.
- Run workers to scan overdue workflows and check sources of truth.
- Retry unfinished steps according to policy without blindly repeating business actions.
- Route conflicting or unresolvable cases to **manual review** with audit trails.
- Define when transitioning to a terminal state is allowed and how users are notified.

Note: a **technical deadline** is not automatically a business expiration limit. An API response timeout does not authorize cancelling an already-committed payment transaction.

## 9. Isolating Faults and Preventing Cascading Failures

A slow dependency easily exhausts threads, connection pools, or queues in upstream services. When many requests stall together, a local failure can escalate into a wider outage.

Mechanisms commonly considered:

| Measure | Purpose | Risk If Misused |
| --- | --- | --- |
| **Timeout/deadline** | Bounds how long a caller holds resources | Too short causes false timeouts and many `UNKNOWN` outcomes. |
| **Retry with backoff/jitter** | Recovers from transient faults | Amplifies load and side effects if idempotency is missing. |
| **Circuit breaker** | Temporarily halts calling high-error-rate dependencies | May block recovered traffic if misconfigured. |
| **Bulkhead** | Isolates pools/resources so one slow branch does not sink all branches | Requires allocating resources according to real priorities. |
| **Rate limit/backpressure** | Bounds intake rate relative to processing capacity | Without clear response/queue policies, clients see confusing errors. |
| **Load balancing/health check** | Routes around failed instances to healthy replicas | Simple health checks miss many business or dependency errors. |
| **Graceful degradation** | Keeps safe available capabilities running | Must not pretend "paid/ordered" without confirmation. |
| **Reconciliation** | Compares and repairs state discrepancies | Requires knowing sources of truth and reliable business IDs. |

These measures serve different purposes. A circuit breaker protects caller resources; it **does not prove** the other side did not process an earlier request. Reconciliation verifies truth after failure; it **does not replace** idempotency on replay.

### 9.1. When Should You Degrade?

A product page can temporarily omit "recommended items" if Recommendation Service fails. Conversely, you should not allow "order placed successfully" by skipping stock checks or payment confirmation when those are core business invariants.

Degradation strategies must be decided by **business tolerance**, not simply because an HTTP client can catch an exception.

## 10. API Contracts and User Experience Under Uncertainty

A good API clearly expresses **request accepted**, **completed**, and **outcome indeterminate**.

Example asynchronous payment creation API:

~~~http
POST /v1/payments
Idempotency-Key: order-1001-payment-v1
Content-Type: application/json

{
  "orderId": "order-1001",
  "amount": 340000,
  "currency": "VND"
}
~~~

If the provider has accepted the task for asynchronous processing, a contract might return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/payment-operations/payop-77
Content-Type: application/json

{
  "operationId": "payop-77",
  "status": "PROCESSING"
}
~~~

A progress lookup endpoint:

~~~http
GET /v1/payment-operations/payop-77

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "payop-77",
  "status": "SUCCEEDED",
  "paymentId": "pay-9001"
}
~~~

This is an **illustrative contract**, not a mandatory standard for every service. `202` confirms the request was accepted for processing and **does not guarantee the final outcome**. The API must still specify error formats, security, polling frequency, state retention TTL, and status value meanings.

From a product perspective:

- When the outcome is unknown, display **"Verifying result"** rather than concluding "Failed" or "Paid".
- Provide a transaction/order ID so users can query again without creating a new transaction.
- If a "Retry" button is provided, the system must reuse the same operation ID or run safety checks.
- Communicate the final status only after evidence arrives from the owning source.
- For critical transactions, retain state history and support reconciliation when needed.

Contract design should clarify the distinction between **business status** and **HTTP/transport status**. An HTTP `200` on `GET /operations` only says the status query succeeded; inside the payload, the operation may be `FAILED`.

## 11. Observing and Investigating Time-Skewed Failures

Because parties observe faults at different times, a single "timeout" log line at Order is insufficient to conclude root cause.

### 11.1. Identifiers That Should Propagate End-to-End

- **Trace ID:** links spans of a request or distributed flow when tracing is supported.
- **Correlation ID:** links operations belonging to the same business workflow, including across async messages.
- **Order ID, paymentId, reservationId:** identifies domain entities and business operations.
- **Request ID, idempotency key, eventId:** distinguishes individual attempts, a logical operation, and each message.
- **Service, instance, version:** pinpoints where processing occurred and which version was running.

These IDs relate to each other but are not fully interchangeable. One `orderId` may have multiple distinct payment attempts; using `orderId` as a single unique key for all payments could wrongly block a valid retry after a user changes payment method.

### 11.2. Metrics to Monitor

| Signal Group | Example Questions |
| --- | --- |
| **Availability** | How many valid requests complete per contract? |
| **Latency** | What are P95/P99 processing and dependency wait times? |
| **Error by type** | How many business 4xx, infrastructure 5xx, timeouts, and `UNKNOWN`s occur? |
| **Retry pressure** | How many attempts per logical operation? How many duplicates? |
| **Queue health** | What are backlog, consumer lag, dead-letter count, and oldest message age? |
| **Workflow health** | How many orders are stuck in `PAYMENT_CHECK` past the business deadline? |
| **Reconciliation** | How many inconsistent records are detected/resolved? |
| **Resource** | Thread/connection pools, CPU, memory, DB locks, saturation? |

Beware **excessive cardinality** from putting individual `orderId`/`paymentId` values into metric labels. Fine-grained IDs belong in logs or traces, while metrics should keep stable low-cardinality labels.

### 11.3. Process for Investigating a Timeout Failure

1. From the user's request, retrieve the correlation ID/`orderId` and timestamps from reliable sources.
2. Locate the span/call from Order to Payment: which request was sent, to which endpoint/instance, and at which hop did it time out?
3. Look up Payment records by `operationId`/idempotency key to check actual side effects.
4. Check outbox, broker, consumer lag, and retried/dead-lettered messages.
5. Compare durable states of Order, Inventory, and Payment; separate **source-of-truth data** from potentially lagging caches/projections.
6. Use the state machine and business rules to resume, compensate, or escalate to manual review.
7. Document technical root cause, discrepancy duration, user impact, and recurrence prevention.

Do not use logs from a single instance as negative proof that other instances or external systems did not process the operation.

## 12. Testing Failure Scenarios Rather Than Only Happy Paths

A happy-path test `"Order → Inventory → Payment → CONFIRMED"` does not reveal behavior when steps fail at different times. Valuable scenarios to verify:

| Scenario | Design Expectation |
| --- | --- |
| Inventory rejects reservation for business reason | Order transitions to proper rejected state without proceeding to invalid payment. |
| Payment commits successfully but response is lost | Order enters verification, queries, and eventually records success; no duplicate payment. |
| Order crashes after DB commit before publishing message | Outbox retains record and publisher sends upon recovery. |
| Publisher sends event successfully then crashes before ack/marking | Event may be redelivered; consumer handles duplicate safely. |
| `PaymentSucceeded` arrives twice | Does not trigger second shipment or side effect. |
| `PaymentProcessing` arrives after `PaymentSucceeded` | State does not regress backward. |
| Consumer pauses, broker builds backlog | Workflow displays valid intermediate state; resumes when consumer recovers. |
| Deadline expires while payment outcome still unverified | Does not auto-mark rejected; routes to lookup/alert branch per policy. |
| Stock-release compensation suffers transient failure | Saga persists progress, retries with bounds, or escalates to operations. |
| App runs multiple instances and one instance is killed | New requests route to healthy instances; persisted workflows continue. |

These can be simulated via controlled fault injection, test doubles returning timeouts after commit, broker interruptions, delayed messages, stopping consumers, or rolling restarts in test environments. Scenarios should verify **final data, side-effect counts, and behavior on replay**, not only HTTP status.

### 12.1. A Scenario Requiring Special Attention: Timeout After Commit

~~~text
Given:
  Payment has no record for operation X.
  Order sends Charge(X) with idempotency key K.

When:
  Payment processes successfully and commits.
  The first response is lost.
  Order times out and replays Charge(X) with K.

Then:
  Only one business payment is created for X.
  The repeated call returns or points to the same result/operation per contract.
  Order eventually receives the accurate payment status.
~~~

This test is valuable because it distinguishes **"retries run"** from **"retries do not cause dangerous side effects"**.

## 13. Common Misconceptions

**"A timeout means the server did not run the operation."**  
False. The request may not have arrived, may be running, or may have already committed; a timeout only reflects that the caller did not receive a timely response.

**"One failing service brings down the whole microservices architecture."**  
Not always true. Partial failure allows remaining parts to continue if boundaries, resources, and fallbacks are designed properly. Still, a critical dependency can degrade core functionality.

**"Services must all transition to FAILED at the same time."**  
No. They do not share a clock, transaction, or instantaneous state. Each service may record outcomes at different times; workflows need convergence mechanisms.

**"HTTP 200 means the entire business operation finished."**  
Only true if the contract defines it so. A `200` from a query endpoint may carry `status=PROCESSING`; `202` commonly represents accepting unfinished work.

**"More retries make the system more reliable."**  
Unbounded retries can amplify load and duplicate side effects. They must be paired with error conditions, deadlines, and idempotency.

**"Using Kafka/a broker gives end-to-end exactly-once."**  
You cannot infer that. You must inspect broker guarantees, database transactions, consumers, and external side effects.

**"Sagas roll back everything like a database transaction."**  
False. Compensation is a new business operation, sometimes impossible or incapable of fully reversing already-observed effects.

**"The latest-arriving event is the newest state."**  
No. Arrival order can differ from business order. Consumers must verify source, version, transitions, and causal relationships.

**"If instances are healthy, all requests to the service are healthy."**  
No. Readiness/liveness checks observe only a slice. DBs, pools, downstreams, or logic errors can fail requests while the process stays alive.

## 14. Applied Exercises

### Exercise 1: Classifying Outcomes

Order sends `Charge`; Payment commits `SUCCEEDED`, but the response is lost; Order logs a timeout.

**Question:** Is this a failed payment or just an indeterminate outcome at Order? Should a new `Charge` with a different transaction ID be sent?

**Suggested Answer:** Payment actually succeeded; Order merely lacked information at timeout time. Query status by operation ID/idempotency key or reconcile, avoiding creating a separate new `Charge`. Retrying the same logical operation is viable if the contract guarantees safety.

### Exercise 2: Two Out-of-Order Messages

Order receives `PaymentSucceeded` at time A, then receives `PaymentPending` at time B.

**Question:** Should `PAID` be transitioned back to `PENDING` because B arrived later?

**Suggested Answer:** Not automatically. Check version/sequence, `paymentId`, and valid state transitions. A late stale message is not grounds to overwrite a confirmed state; if conflicting evidence exists, reconcile with Payment's source.

### Exercise 3: Stock Reserved, Payment Unverified

Inventory is `RESERVED` for `order-81`. Payment times out. A job running 30 seconds later wants to release the stock immediately.

**Question:** What does the job need to know?

**Suggested Answer:** It needs the reservation expiration policy, the actual payment outcome, current saga state, the payment-attempt-to-order link, commitments made to the user, and how to handle a late payment success. Technical timeout expiration alone is insufficient to conclude payment failed.

### Exercise 4: Failure After Transaction

Order commits data and intends to publish `PaymentRequested` via a broker; the process crashes between the two actions.

**Question:** How do you prevent orders from waiting forever for payment because the message was lost?

**Suggested Answer:** Use a transactional outbox to store state and the event inside one local transaction; the publisher sends upon recovery. Consumers must still handle duplicates safely because outbox does not guarantee end-to-end exactly-once across all components.

### Exercise 5: Drawing a Timeline

Draw at least four timelines: **Client, Order, Payment, Broker**, marking request arrival, commit, timeout, event publish, and event consumption. Note each party's state at each moment; identify when the outcome is merely "unknown" and when sufficient evidence exists to conclude.

**Self-Check Criteria:** Do not assume the same point in time for all components by default; do not assume one service's transaction automatically rolls back another service's transaction.

## 15. Summary and Key Vocabulary

| Term | Concise Meaning |
| --- | --- |
| **Local failure** | A component or operation fails within its own scope. |
| **Partial failure** | Only part of the system fails; other parts may keep running. |
| **Delayed detection** | An observing component detects a failure after it occurred. |
| **Ambiguous outcome / in-doubt** | Caller lacks sufficient information to determine whether a remote operation succeeded or failed. |
| **Timeout** | Expiration of wait limit for a response, not proof no side effect happened. |
| **Retry** | Re-attempting an operation when safely justified; requires bounds and load control. |
| **Idempotency** | Repeating the same logical operation without creating unintended new business side effects. |
| **Eventual consistency** | Views may temporarily diverge and converge via designed mechanisms under appropriate assumptions. |
| **Outbox / Inbox** | Techniques binding DB changes with intent to publish messages and/or tracking processed messages. |
| **Saga / compensation** | Coordinating local transactions and corrective actions when a workflow fails to meet its goal. |
| **Reconciliation** | Comparing states against sources of truth to determine outcomes and repair discrepancies. |

**Practical Rule:** In microservices, always ask three questions before handling a "failure": **(1) Which component actually failed? (2) Which party merely hasn't received the outcome? (3) What evidence authorizes the final business decision?** Until question (3) is answered, keep a verifiable state, protect side effects with idempotency, and design explicit recovery paths.
