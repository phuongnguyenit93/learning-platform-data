# Testing Timeouts, Retries, Duplicate Messages, and Out-of-Order Delivery

In microservices systems, a single request may traverse multiple services, networks, queues, and databases. Those components do not share a single clock, do not always reply on time, and do not provide a single global ordering guarantee for all events. A call can **time out even after the receiver has completed it**; retries can produce two identical commands; a message can be replayed after successful processing; a newer event version can arrive before an older one.

Therefore, testing the single-pass happy path is insufficient. This lesson establishes a **reproducible testing strategy** for four closely related scenarios: timeouts, retries, duplicate messages, and out-of-order messages. The emphasis is proving *business correctness* under failure, not merely checking HTTP status codes or function call counts.

Examples use the Order, Payment, and Inventory services of a microservices architecture. Java and SQL snippets serve as learning examples and must be adapted to your project's real transaction boundaries, brokers, SDKs, and contracts.

## 1. Learning Outcomes

After this lesson, learners can:

- Explain why a timeout does not prove an operation failed server-side and why retries require idempotency mechanisms.
- Design tests for connect timeouts, response timeouts, overall deadlines, bounded retries, backoff, and unsafe-retry cases.
- Intentionally induce duplicate deliveries, post-crash replays, delayed messages, and reordered messages.
- Specify business invariants: no double charging, no double stock deduction, no state regression, and no lost required events.
- Distinguish unit, integration, contract, consumer, end-to-end, and fault-injection testing.
- Use fake clocks, fake transports, proxies, test brokers, and real databases within appropriate scopes to keep tests stable.
- Set pass/fail criteria grounded in data state, side-effect traces, and recovery time.

## 2. Failure Model: What Actually Happens?

Consider a call from Order Service to Payment Service:

~~~text
Order Service           Network            Payment Service
     |                      |                      |
     |---- charge(order) -->|--------------------->|
     |                      |                create charge
     |                      |<---- response ------|
     |<--- response --------|                      |
     |                      |                      |
~~~

On a normal run, Order receives the result and saves order state. However, the network can drop the **request**, drop the **response**, or delay the response past the caller's deadline. Different scenarios produce different consequences:

| Phenomenon | What the Caller Knows | What May Have Happened on the Receiver |
|---|---|---|
| Cannot connect before sending | No response received; connection known failed | Operation usually was not sent, though transport specifics matter |
| Request sent, caller times out | Final outcome unknown | May be unreceived, still processing, or already committed |
| Server returns 5xx | Error response received | May have rolled back, yet side effects might have committed before returning error |
| Success response lost | Caller sees timeout | Server completed; retrying may execute again |
| Consumer commits DB then crashes before broker ACK | Broker sees unacked message | Business DB updated; message may be redelivered |
| Two messages for the same aggregate arrive reversed | Consumer receives both | Blindly applying updates can regress final state |

This is the foundation of these tests: **the caller's observation does not always match the callee's state**. Specifically, "timeout" describes *stopping waiting*, not automatically "server cancelled transaction."

### Fault, failure, outcome, and recovery

- **Fault:** an induced condition, e.g., 2-second network latency, HTTP 503, lost ACK, or deliberately re-sending a message.
- **Failure:** a request failing its contract, e.g., responding past deadline or causing a duplicate charge.
- **Outcome:** the actual post-processing state, which may be success, failure, or unknown to the caller.
- **Recovery:** how the system resolves an unknown state via safe retry, status lookup, reconciliation, or replay while preserving business invariants.

Tests must measure outcomes from authoritative sources: DB, fake provider command ledger, aggregate state, event store, consumer offsets, or audit logs; relying solely on the caller's response can miss real side effects.

## 3. Setting Up a Business Example and Invariants to Protect

Suppose an order flows through these steps:

~~~text
POST /orders
    |
    v
Order Service -- reserve --> Inventory Service
    |
    v
OrderCreated event
    |
    v
Payment Service -- charge --> Payment Provider
    |
    v
PaymentCompleted / PaymentFailed event
    |
    v
Order Projection updates status
~~~

An order has `orderId`, a charge command has `paymentAttemptId`, and each event has `eventId`, `aggregateId`, and `aggregateVersion`. These IDs serve different roles:

| ID | Purpose |
|---|---|
| orderId | Identifies the business entity |
| idempotencyKey or paymentAttemptId | Identifies the same logical operation across retries |
| eventId | Identifies the same event across multiple deliveries |
| aggregateVersion / sequence | Orders updates within an aggregate |
| traceId / correlationId | Technical tracing; should not default to being an idempotency key |

**Business invariants** are conditions that must hold under every tested execution schedule:

1. One payment attempt creates at most one actual charge at the provider.
2. Replaying an `InventoryReserved` event does not deduct stock a second time.
3. Order state never reverts to an earlier status due to a late-arriving event.
4. Messages are ACKed only after required state is durably persisted per handling contract.
5. Retries do not exceed bounds on attempt count, total deadline, and extra traffic.
6. An event gap is never silently marked "processed" if logic requires contiguous versions.
7. An invalid event is never treated as successful merely because the handler threw no exception.

Good tests turn each invariant into assertions read from system state. For instance, `count(charges where paymentAttemptId = X) == 1` is more meaningful than `HTTP 200` because an endpoint can return success even after double-charging.

## 4. Testing Timeouts: Simulating Multiple Failure Points

Timeouts exist at multiple layers:

- **Connection timeout:** failed to establish a connection to the target address within the allowed window.
- **Read/response timeout:** connection established, request likely sent, yet response data arrives too late.
- **Request deadline:** total time budget for the whole operation, including queuing, retries, and all downstream calls.
- **Broker/worker timeout:** lease duration, visibility timeout, or ACK deadline expires; message may be redelivered.
- **Business timeout:** order awaits payment too long, reservation expires, saga needs compensation.

Do not lump everything into a single "server sleeps long then check exception" case. Each timeout class has different implications for side effects and recovery.

### 4.1. Multi-hop time budgets

Suppose the API Gateway allows at most 2,000 ms to return a response. Order must call Inventory and Payment; you cannot assign 2,000 ms to **each** downstream and expect the whole request under 2,000 ms.

~~~text
Total deadline: 2,000 ms
|-- Auth / validation:    150 ms
|-- Reserve Inventory:    550 ms
|-- Charge Payment:       800 ms
|-- Persist state:        250 ms
|-- Buffer:               250 ms
                         ------
                         2,000 ms
~~~

Numbers illustrate budgeting mechanics, not mandatory settings. For parallel calls, evaluate the critical path rather than mechanically summing; for sequential calls, total time must include backoff wait times.

**Test:** make Inventory respond after 1,200 ms. Verify Order does not proceed to call Payment once the deadline has expired; connections and resources are freed; client receives a clear error/status within budget. If Inventory finishes processing after the caller stopped waiting, data must remain consistent.

### 4.2. Concrete timeout test cases

| ID | Injected Scenario | Required Assertions |
|---|---|---|
| T01 | Cannot connect to Inventory | Timeout/fail fast per policy; no indefinitely blocked threads |
| T02 | Inventory accepts request yet delays response | Total deadline preserved; caller does not assume operation definitely failed |
| T03 | Inventory commits reservation then response dropped | Retry/lookup does not reserve twice |
| T04 | Payment response arrives just after deadline | No second charge created when handling late outcome and retrying |
| T05 | Many concurrent requests time out | Pools, queues, and connections stay bounded; unrelated requests still served |
| T06 | Slow early hop leaves little deadline for next hop | Remaining deadline propagated or uncompletable step rejected early |
| T07 | Worker ACK times out after DB commit | Redelivery does not apply changes twice |
| T08 | Caller cancels request | Cancellation propagated when supported; never assume committed side effects are rolled back |

Measure durations using a monotonic clock; never use wall-clock system time, which can jump, to compute elapsed durations. In unit tests, prefer fake clocks or virtual schedulers. In integration tests, use test servers/proxies to drop or delay responses.

### 4.3. Distinguishing timeouts from "unknown outcome"

A critical payment test case:

~~~text
T0  Order sends charge(paymentAttemptId=P-42)
T1  Provider receives command
T2  Provider records charge successfully
T3  Response is severed
T4  Order times out
T5  Order retries with same paymentAttemptId=P-42
T6  Provider returns P-42's result without creating a new charge
~~~

If the provider does not support key-based idempotency, Order must have a status-lookup/reconciliation mechanism and a workflow for unknown outcomes. Simply configuring timeout-based retries without protecting side effects is a design flaw.

## 5. Testing Retries: Right Targets, Right Counts, Right Deadlines

Retries help survive transient faults, yet can also amplify incidents. Tests must simultaneously cover **when to retry**, **how many times**, **spacing between attempts**, **when to stop**, and **business impact**.

### 5.1. Error classification

| Response / Error | Typical Retry Behavior | Rationale |
|---|---|---|
| Connection drop or timeout with unknown outcome | Conditional retry; must protect side-effecting operations | Outcome may be unknown |
| HTTP 503, 502, or 504 from dependency | Bounded retry/backoff if endpoint allows | Usually transient, though no guarantee transaction didn't commit |
| HTTP 429 | Honor rate-limit / Retry-After signals if present; enforce deadline | Immediate hammering worsens congestion |
| HTTP 400 due to bad payload | Do not retry same payload | Validation errors will not self-heal |
| HTTP 401/403 permission error | Usually no automatic retry; fix identity/permissions | Often a non-transient config fault |
| Business semantic conflict | Decide per API contract | May need refreshing version/state instead of blind retry |
| Transient message handling fault | Retry/backoff then DLQ or parking per policy | Avoid infinite loops |
| Unfixable bad message data | DLQ/quarantine and report error | Retrying the same payload will not fix it |

No generic table replaces the actual API contract. For example, an upstream returning 500 after committing a payment still leaves an unknown outcome, so retrying is safe only with the same idempotency key.

### 5.2. Backoff and jitter

Suppose a policy allows at most 3 **total** attempts (initial attempt + 2 retries), using exponential backoff and jitter:

~~~text
Attempt 1: call immediately
If transient error:
    wait randomly within 0..100 ms
Attempt 2:
    if deadline budget remains, call again
    if transient error:
        wait randomly within 0..200 ms
Attempt 3:
    if deadline budget remains, make final call
Out of attempts or deadline: stop and return error/unknown result
~~~

Jitter reduces the chance of thousands of clients retrying at the exact same instant. Total attempts must be **bounded**; retry count = attempts - 1. Name configuration keys explicitly to avoid off-by-one bugs.

Tests using fake schedulers should verify attempt counts, delays staying within allowed ranges, skipping attempts when insufficient deadline remains, and avoiding bursts of concurrent retries. Do not assert exact random millisecond values; inject a fixed random seed and assert valid bounds.

### 5.3. Retry amplification

If Order receives 100 req/s and each calls Inventory once, baseline load is 100 downstream calls/s. If every request allows up to 3 attempts and fails continuously, the system can generate up to roughly 300 calls/s in steady state—not counting queues and intermediate layers retrying too.

If Gateway, Order, and Inventory's client **all retry**, worst-case calls multiply together. Thus, test retries **across the entire request path**, not solely in one client library.

Tests apply load and transient faults to observe:

- Attempt counts per request and system-wide.
- Request success rate after retries.
- p95/p99 latency during retries.
- Pool active/waiting counts and queue depths.
- Whether retry budgets, circuit breakers, bulkheads, and rate limits work properly.
- Whether retries stop piling load once the dependency recovers.

### 5.4. Testing retries with scripted doubles

A fast technique is using a scripted fake: first call returns a transient error, second succeeds, third is never called. Another fake fails continuously to verify attempt caps. Another simulates "server committed yet response dropped" to confirm idempotency.

~~~java
// Pseudocode: test fake client, not a production adapter.
final class ScriptedGateway {
    int calls = 0;

    Receipt charge(String idempotencyKey) {
        calls++;
        if (calls == 1) {
            throw new TemporaryNetworkException();
        }
        return Receipt.success("charge-42");
    }
}

// Expected assertions with maxAttempts=3:
// receipt succeeds; calls == 2;
// same idempotencyKey across every attempt;
// total deadline not exceeded.
~~~

Asserting only `calls == 2` is insufficient when side effects matter: you must also verify the provider simulator recorded exactly one charge and the application updated state consistently.

## 6. Duplicate Messages: What Does "At Least Once" Really Mean?

In many message broker systems, **at-least-once** delivery permits redelivering a message if the consumer has not confirmed completion. Even when the producer publishes exactly once, consumers can receive multiple times.

Example:

~~~text
Broker                   Consumer                 Database
   |-- Event E1 ----------->|
   |                        |-- UPDATE state ----->|
   |                        |<-- COMMIT ------------|
   |                        X  crashes before ACK
   |
   |-- Event E1 ----------->|  another consumer receives again
   |                        |-- UPDATE again? ----->|
~~~

If the UPDATE is an unprotected "subtract 1 unit of stock," stock gets deducted twice. If the UPDATE is "set status to the same value," it may look safe yet still duplicate other side effects like sending emails, issuing payment commands, or emitting new events.

**At least once is not exactly once.** Some brokers support exactly-once within a bounded scope, such as log-and-offset transactions, yet do not automatically guarantee single effects against external databases or payment systems. Tests must state guarantee boundaries explicitly.

### 6.1. Idempotency across three layers

1. **Producer/API command:** same business command or idempotency key does not produce multiple effects.
2. **Consumer:** redelivering the same eventId does not mutate business state again.
3. **External side effect:** the same payment/provider request is identified by a stable business key or reconciled when outcome is unclear.

Do not equate **eventId** with **business operation ID**. If a producer retry generates two events with different IDs yet identical meaning "charge order X," deduplicating by eventId alone fails to stop two charges. Business-key invariants are required.

### 6.2. Inbox / processed-event within the same transaction

A common design uses a table tracking processed events:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Target processing flow:

~~~text
BEGIN TRANSACTION
  Attempt INSERT (consumerName, eventId) into processed_message
  If already exists:
      do not re-apply business update
      COMMIT and ACK as valid duplicate
  If new:
      validate data, version, and business state
      update business DB
      write outbox event if further emission needed
      COMMIT
ACK after transaction commits successfully
~~~

The idea is that **dedup record, business update, and outbox share the same database transaction** when they belong to one consistency boundary. Marking "processed" first and failing the business update causes replays to skip and lose work. Committing the business update first and failing to record dedup lets replays duplicate side effects.

PostgreSQL-style command example:

~~~sql
BEGIN;

-- Only one worker claims processing rights in a transaction.
INSERT INTO processed_message (consumer_name, event_id)
VALUES ('order-projection', 'evt-001')
ON CONFLICT DO NOTHING;

-- Check inserted row count via database API.
-- If 0: message already handled; skip business update.
-- If 1: validate state/version, update projection,
-- and write transactional outbox if needed.

COMMIT;

-- ACK broker only after COMMIT succeeds.
~~~

This outlines the transactional workflow; real code must handle rollbacks, SQL errors, and transaction isolation. A "processed" record should correspond to committed business effects, not merely "handler was entered."

### 6.3. Duplicate scenarios to test

| ID | Scenario | Expectation |
|---|---|---|
| D01 | Same eventId delivered twice sequentially | Business update occurs exactly once |
| D02 | Same eventId delivered concurrently to two consumer instances | Unique constraint/transaction blocks duplicate update |
| D03 | Consumer crashes before database commit | Message redelivers and processes cleanly |
| D04 | Consumer commits DB, crashes before ACK | Message redelivers without reapplying side effects |
| D05 | Producer resends same command with same business key, different eventId | Business invariant still blocks duplicate operation |
| D06 | Redelivery after consumer rebalance/restart | No lost events, no duplicated side effects |
| D07 | Valid event yet external provider times out after processing | Uses same idempotency key or reconciliation |
| D08 | Blank eventId or improper key reuse | Rejects invalid input, prevents silent corruption |

Inspect business tables, dedup tables, outboxes, fake provider outcomes, and broker/ACK status together. Checking only one table can overlook side effects outside the transaction.

## 7. Out-of-Order Delivery: Define "Which Ordering?"

Distributed systems do not inherently provide total ordering across all events. Define the ordering the business genuinely requires, usually **per aggregate**, such as Order-123.

Suppose Order Projection must process:

~~~text
E1: OrderCreated         order=O-123, version=1
E2: PaymentAuthorized    order=O-123, version=2
E3: OrderCompleted       order=O-123, version=3
~~~

Right order: E1 → E2 → E3. However, due to multiple producers, retry topics, or consumer concurrency, the system may observe E3 → E1 → E2. If a handler naively overwrites status from every incoming event, the result can be wrong or regressed.

In Kafka, messages on the same partition are stored in partition order. Still, there is no global ordering across partitions, and moving to retry topics, parallel consumer processing, or distinct event sources can cause applications to see unexpected orders. Partitioning by aggregate key preserves order along a properly configured stream, yet does not replace consumer-side version checks.

### 7.1. Choosing a handling strategy

| Strategy | Suitable When | Risks to Test |
|---|---|---|
| Partition/queue by aggregateId | Want same-entity events on one ordered stream | Repartitioning, concurrency, retry topics, producer ordering |
| Monotonic version + version check | Projection must apply exact change sequence | Gaps, missing events, replays, optimistic locks |
| Buffer early-arriving events | Can wait bounded time for missing version | Unbounded buffers, memory leaks, permanently unfilled gaps |
| Ignore stale events | Lower-version event superseded and logic permits | Accidentally dropping mandatory side effects |
| Rebuild projection from event log | Durable event source and deterministic reducer | Rebuild time, schema migrations, old snapshots |
| Design commutative updates | Order-independent operations fitting the domain | Not all business rules are commutative/monotonic |

**Do not blindly "drop older events" for every message type.** For instance, `PaymentAuthorized` and `RefundIssued` are distinct business events. If each event carries a required side effect, discarding based on timestamp or status name can lose a refund step. Design appropriate state machines, versions, or ledgers.

### 7.2. Gap detection

If the projection is at version 3 and receives version 5:

- Never treat version 5 as version 4 and update state if the contract requires every transition.
- Optionally store/park version 5, waiting for version 4 within allowed limits.
- If a gap persists, re-read the event log, request replay, resync snapshots, or route to an intervention queue.
- Mark version 5 applied only when business preconditions actually hold.

Receiving version 2 when the projection is already at version 5 may be stale/replay; handle it consistently with the consumer contract. Already-processed eventIds should be recognized as duplicates; unprocessed eventIds with older versions may need investigation or deliberate skipping if business rules allow.

### 7.3. Never use receipt time as business order

**receivedAt** only tells when the consumer saw the event; it guarantees neither creation order nor business commit order. **eventCreatedAt** can suffer from clock skew, queues, retries, and multiple producers. When exact aggregate ordering is needed, prefer sequence/version numbers issued by the authoritative source, or log ordering defined within the same transaction boundary.

## 8. Java Example: Testing Duplicates and Out-of-Order Reproducibly

The example below shows an in-memory reducer to clarify behavior; production requires transactions, unique constraints, durable inboxes, and concurrency safety.

~~~java
import java.util.HashSet;
import java.util.Set;

record OrderEvent(String eventId, String orderId, long version, String status) {}

enum ApplyResult {
    APPLIED, DUPLICATE, STALE, GAP
}

final class OrderProjection {
    private final Set<String> processedEvents = new HashSet<>();
    private long currentVersion = 0;
    private String status = "NONE";

    ApplyResult apply(OrderEvent event) {
        if (processedEvents.contains(event.eventId())) {
            return ApplyResult.DUPLICATE;
        }
        if (event.version() <= currentVersion) {
            return ApplyResult.STALE;
        }
        if (event.version() != currentVersion + 1) {
            return ApplyResult.GAP;
        }

        // Simplified example for a single order, not for production storage.
        status = event.status();
        currentVersion = event.version();
        processedEvents.add(event.eventId());
        return ApplyResult.APPLIED;
    }

    long version() {
        return currentVersion;
    }

    String status() {
        return status;
    }
}
~~~

Test with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrderProjectionTest {
    @Test
    void holdsFutureEventAndIgnoresDuplicateWithoutRegressing() {
        var projection = new OrderProjection();

        var created = new OrderEvent("evt-1", "order-42", 1, "CREATED");
        var paid = new OrderEvent("evt-2", "order-42", 2, "PAID");

        assertEquals(ApplyResult.GAP, projection.apply(paid));
        assertEquals(0, projection.version());

        assertEquals(ApplyResult.APPLIED, projection.apply(created));
        assertEquals(ApplyResult.DUPLICATE, projection.apply(created));

        assertEquals(ApplyResult.APPLIED, projection.apply(paid));
        assertEquals(ApplyResult.STALE, projection.apply(
            new OrderEvent("evt-old", "order-42", 1, "CREATED")
        ));

        assertEquals(2, projection.version());
        assertEquals("PAID", projection.status());
    }
}
~~~

The test intentionally applies version 2 **before** version 1; if code blindly overwrote status by arrival time, assertions catch the bug. It also proves the GAP event is not added to `processedEvents`, allowing later processing once the missing event arrives.

**Model limitations:** the code tracks only one projection for a single order without locks or DB; an in-memory Set disappears on restart. In production, route by `orderId`, persist state, write transactionally, and enforce version/uniqueness constraints. Never use this demo to claim parallel or crash safety.

## 9. Testing DB Handling and ACKs After Crashes

A production consumer typically passes through these milestones:

~~~text
A. Broker delivers event E1
B. Consumer begins DB transaction
C. Write dedup record
D. Update business state and outbox
E. Commit DB transaction
F. ACK broker
~~~

Injecting faults at each point creates high-value tests:

| Crash Point | DB State | What Can the Broker Do? | Assertion |
|---|---|---|---|
| Before B | Unchanged | Redeliver E1 | E1 processed subsequently |
| Between C and D before commit | Transaction rolls back | Redeliver E1 | Not permanently marked processed |
| After D, before E | Transaction rolls back if same DB transaction | Redeliver E1 | No partial commit |
| After E, before F | Business effect committed | Redeliver E1 | Effect not duplicated |
| After F | DB committed | Normally no redelivery | Durable state accurate |

When using external providers like payment gateways, external effects do not sit inside the database transaction. You need outbound idempotency keys, transactional outboxes recording intent with a worker talking to the provider, or reconciliation. A single database transaction cannot make two independent systems atomic on its own.

### 9.1. Concurrency testing

Two consumers may receive the same message due to rebalancing, retries, or scheduling glitches. Single-threaded tests with an in-memory Set do not prove concurrency safety.

Experiments should run two workers with the same `eventId`, use a barrier so both reach the dedup insert together, then release simultaneously. Expected results:

- Unique constraint allows only one transaction to claim processing.
- The other worker does not run business effects a second time.
- No state exists where dedup committed while business effects failed to commit.
- If one worker rolls back, the other worker or redelivery still has a path to succeed.

Never use `Thread.sleep(100)` "hoping" two workers collide. Barriers/latches make race intersections explicit and reproducible.

## 10. Structuring a Layered Test Strategy

Not every scenario needs a full microservices environment. Pick the test layer by the evidence required:

| Test Layer | Suitable Tools/Techniques | What It Verifies |
|---|---|---|
| Unit | Fake clock, scripted fakes, in-memory reducers | Retry decisions, deadlines, error classification, state transitions |
| Component | Embedded/fake server, test application context | HTTP client, exception mapping, retry interceptors, cancellation |
| Integration | Real database or test containers, test broker | Transactions, unique constraints, redelivery, ACK, versions, serialization |
| Contract | API/message schemas, error codes, idempotency contracts | Both sides share the same timeout/retry/event semantics |
| End-to-end | Multiple services in staging and test provider | Cross-service business invariants |
| Fault injection | Bounded proxies/chaos jobs, network delay/drop/reset | Real behavior under latency, dropped responses, or restarts |

Pragmatic rule: test pure logic at low layers for fast feedback; verify transaction/ACK behavior with real resources; draw conclusions about network/cluster faults only at the corresponding environment layer.

Testing with a mocked `paymentClient.charge()` returning success twice cannot prove the provider actually deduplicates keys. You need contract/integration tests with a fake provider maintaining a charge history, or the vendor's sandbox if supported.

## 11. Designing Reproducible Experiments

### 11.1. Controlling inputs

Record explicitly:

- Request, order, and event identities: `orderId`, `eventId`, `idempotencyKey`.
- Aggregate versions, sent message order, and expected delivery schedule.
- Fake/proxy response schedules: success, 503, latency, dropped response.
- Load and concurrency: single request, multiple requests, two concurrent workers.
- Retry policy: max attempts, backoff, jitter, deadline.
- Initial state: DB, inbox/outbox, offsets, provider side-effect ledger.
- Expected final state and side-effect counts.

### 11.2. Using fake clocks and controllable schedulers

For backoff, real clocks and `Thread.sleep` create slow or flaky tests. Fake clocks let you advance time deliberately to check:

~~~text
deadline = 1,000 ms
attempt 1 starts t=0, fails t=100
backoff = 200 ms -> attempt 2 starts t=300
attempt 2 times out at t=800
next backoff = 400 ms
t=1,200 > deadline -> DO NOT run attempt 3
~~~

Note: if the scheduler and HTTP client read different clocks, faking only one side cannot prove real deadlines. Unit tests can simulate pure logic; integration tests use real timeouts with sensible safety margins.

### 11.3. Controlling delivery schedules

For events E1, E2, E3, instead of waiting for a broker to accidentally reorder them, build fake delivery schedules:

~~~text
[E1, E2, E3]            -- normal
[E1, E1, E2, E3]        -- duplicate
[E2, E1, E3]            -- reordered
[E1, E3, E2]            -- gap then recovery
[E3, E2, E1]            -- fully reversed
[E1, E2, crash, E2, E3] -- post-crash redelivery
~~~

For small `n` events, you can run all finite permutations or property-based testing. What matters is defining the expected outcome for each schedule rather than assuming every permutation must return "immediate success."

### 11.4. Seeded tests

If tests use random latency/jitter, set a seed and log it on test failure. For hard-to-reproduce bugs, record the chosen fault sequence and actual event schedule. The goal is deterministically reconstructing any failing schedule.

## 12. Combined Test Matrix for Timeouts, Retries, Duplicates, and Ordering

These four phenomena often combine. The matrix below is a starter scenario set adaptable to your contract:

| Case | Fault / Execution Schedule | What to Assert |
|---|---|---|
| M01 | Inventory returns 503 once then succeeds | Valid retry, within limit, no duplicate reservation |
| M02 | Inventory slower than timeout without committing | Caller stops at deadline; no connection leaks |
| M03 | Inventory commits then response is dropped | Retry with same key or reconciliation, reserved only once |
| M04 | Payment charge succeeds then Order times out | No second charge, status verifiable |
| M05 | Repeated HTTP 400 | No futile retries |
| M06 | HTTP 429 with Retry-After exceeding deadline | Stops when budget exhausted, no late calls |
| M07 | Two consumers process E1 concurrently | Exactly one business effect via transaction/unique key |
| M08 | DB commit then consumer crashes before ACK | Replay recognized, state unchanged a second time |
| M09 | E2 arrives before E1 | Does not apply invalid state; after E1, E2 can be processed |
| M10 | E3 arrives before E1 and E2 | Gap held/managed; no lost events |
| M11 | E1 repeats after E3 already processed | State does not regress |
| M12 | Retry topic brings older message back later | Consumer handles stale/duplicate per policy |
| M13 | Two events share business key yet have different eventIds | No duplicate business side effects |
| M14 | Service retries while upstream gateway also retries | Total attempts remain within system limits |
| M15 | Secret/dependency temporarily unavailable within retry window | Retries only permitted faults, no privilege escalation or validation bypass |
| M16 | Backlog remains after network fault clears | Backlog drains; no lost events, no replayed side effects |

Each case should explicitly state **setup → fault → action → observed outcome → assertion**. Never mark a test green merely because it exited without throwing an exception.

## 13. Writing Assertions for Data and Side Effects

Different assertions answer different questions:

**Exact side-effect count:** fake provider has `chargeCountByKey("pay-42") == 1`; DB has one valid reservation for the order.

**Exact downstream call count:** `attemptCount <= maxAttempts`. Multiple calls with the same key are acceptable provided the provider effect happens once and policy allows retries.

**Right final state:** Order never transitions backward from `PAID` to `PENDING` on an older event; projection version never decreases.

**Right gap handling:** event version 3 is not treated as committed while version 2 has not arrived, if the contract requires sequencing.

**Right recovery:** once dependencies recover, retries/backoff and queues resume within the designed time window.

**Right rejections:** malformed payloads or invalid commands are rejected—optionally routed to DLQ/quarantine per policy—never silently treated as success.

Imagine an end-of-integration-test assertion block:

~~~text
assert order.status == "PAID"
assert order.version == 3
assert paymentProvider.countCharges(paymentAttemptId) == 1
assert inventory.reservationsFor(orderId) == 1
assert processedMessage.count(consumer, eventId) == 1
assert outbox.countBusinessEvent(orderId, "PAYMENT_COMPLETED") == 1
assert retryAttempts <= configuredMaxAttempts
assert noUnboundedPendingTasks
~~~

These assertions are pseudocode representing the contract, not a specific framework's API.

## 14. How Do Transactional Outbox and Inbox Fit In?

When a service both updates a database and emits an event, performing both without coordination leaves a gap:

~~~text
DB Update succeeds
    |
Process crashes
    |
Event publish never happens -> other services unaware of change
~~~

**Transactional outbox** records business state and the event to emit in the same DB transaction. A separate publisher reads the outbox and sends events. Because the publisher may emit duplicates if it crashes after publishing yet before marking sent, consumers still need idempotency.

**Inbox/processed message** stops consumers from reapplying the same event after redelivery. Both patterns work together:

~~~text
Producer Transaction:
    business update + outbox event -> COMMIT

Outbox Publisher:
    publish to broker -> may publish repeatedly

Consumer Transaction:
    inbox/dedup + business update + next outbox -> COMMIT
    ACK broker after COMMIT
~~~

Tests must inject crashes at COMMIT/PUBLISH/ACK boundaries to prove no events are lost and no effects are duplicated. When external effects lie outside the DB transaction, use stable idempotency keys or reconciliation at that integration point.

Never conclude "system-wide exactly once" merely from toggling a broker option. Define exactly once for **which entity**: event in the log, DB record, or side effect at an external provider.

## 15. Testing Consumers with Rebalancing, Retry Queues, and Dead-Letter Queues

### Rebalancing

When a consumer in a group stops, partitions may be reassigned to another worker. If offsets/ACKs do not yet reflect a committed transaction, messages can be redelivered. Tests should stop a worker after DB commit yet before ACK and confirm the next worker safely deduplicates.

### Retry queues/topics

A failing message may be routed to a retry topic while newer messages continue on the main stream. When the older message returns, per-aggregate order can change. Tests must verify the policy: preserve order by parking the aggregate, accept order-independent events, or handle gaps/stale events controllably.

### Dead-letter queues

A DLQ is not a "trash can" for every error. Know why messages enter the DLQ, who handles them, and how replays avoid duplicate side effects. Test a data-invalid message to confirm it does not retry infinitely, logs safe context, and has a recovery/remediation path.

### Poison messages

A persistently failing message can block an entire partition if the app insists on strict sequential processing. Implement retry limits, alerts, and quarantine mechanisms aligned with ordering requirements. Test both not losing messages and not stalling unrelated aggregates.

## 16. System Observability for Diagnosing Failed Tests

When tests span multiple services, one process's stack trace is insufficient. Combine correlated metrics, traces, and logs:

| Signal | Example to Collect | Meaning |
|---|---|---|
| Request latency | Order API p95/p99 | Did retries push latency over budget? |
| Dependency attempts | `payment_client_attempts_total` by outcome | How many downstream calls did each logical request generate? |
| Timeout counts | Client timeout, server timeout, broker lease expiry | Which layer timed out? |
| Duplicate detection | Inbox conflicts, idempotency hits | Are replays and dedup working properly? |
| Ordering gaps | Event version ahead of expected | Are messages reordered or missing? |
| Stale events | Older version arriving late | Any risk of state regression? |
| DLQ backlog | Count of messages awaiting intervention | Are events stuck long-term? |
| Business ledger | Counts of charges, reservations, refunds | Are final side effects accurate? |

Traces should include `correlationId`, operation names, and error codes; logs must omit sensitive payloads, tokens, or payment details. In metrics, never put every `orderId`/`eventId` in labels due to cardinality explosion; keep granular IDs in controlled traces/logs.

Record when faults are toggled on/off to correlate charts with stimuli. Hard-to-reproduce test cases should archive seeds, message schedules, software versions, and test resources.

## 17. Common Mistakes When Writing Tests

**Checking only HTTP status.** Order API may return 500 after Payment already charged successfully. Inspect side-effect ledgers.

**Treating timeout as rollback.** Severing a response does not stop the server. Test post-timeout outcomes and unknown-result handling.

**Blindly retrying non-idempotent operations.** Can duplicate orders, charges, or emails. Pick stable idempotency keys, bound retries, and verify contracts.

**Confusing attempt count with retry count.** `maxAttempts=3` typically includes the initial attempt; state semantics explicitly in tests.

**Relying on sleeps to trigger races.** Hard to reproduce, prone to false passes. Use latches/barriers or controllable schedulers.

**Simulating duplicates by calling a handler sequentially and concluding concurrency safety.** Unique constraints and transactions need integration tests with concurrent workers.

**Marking an event processed before writing business state.** Crashing between steps permanently skips the message. Write in the same transaction when sharing one DB.

**Using receipt timestamps for ordering.** Clocks and networks do not supply reliable business ordering. Use sequences/versions or appropriate aggregate strategies.

**Unconditionally discarding late-arriving events.** For events with independent side effects, skipping can drop required work. Define explicit stale/gap handling contracts.

**Assuming broker exactly-once implies external provider exactly-once.** Broker transaction scopes do not encompass external systems.

**Not testing post-fault recovery.** After clearing network faults, observe whether queue recovery, caches, pools, and data stabilize.

**Running tests against live real data.** Side effects like payments or emails should use sandboxes/fake providers and isolated test data.

## 18. Practice Workflow Starting from a Concrete Hypothesis

Hypothesis: *When Payment records a charge yet the response is lost, Order Service retries with the same idempotency key without creating a second charge; subsequently a PaymentCompleted event is emitted twice and arrives ahead of an older event, and Order maintains the right state.*

### Step 1 — Prepare the test system

Create `orderId=O-42`, `paymentAttemptId=P-42`. Use a provider simulator recording every request and charge; use a test broker or harness controlling delivery schedules; use staging/test databases with isolated data.

### Step 2 — Set baseline and pass criteria

Exactly one charge, one order ending in `PAID`, zero lost events, deadlines and retries within policy. Distinguish `attemptCount` (may exceed one) from `chargeCount` (must equal one).

### Step 3 — Inject lost response

Provider accepts the charge successfully then deliberately drops the first response. Confirm Order sees a timeout and retries preserving `paymentAttemptId`.

### Step 4 — Inject redelivery

Have the consumer process `PaymentCompleted(eventId=E-2)`, commit projection, then simulate a lost ACK so the broker redelivers E-2. Confirm inbox catches the duplicate with only one business effect.

### Step 5 — Inject out-of-order delivery

Deliver event version 3 ahead of version 2 along a controlled test path. Verify the projection neither misapplies nor regresses state; once all events arrive, state converges to the contract-defined outcome.

### Step 6 — Observe after clearing faults

Restore network and consumers. Monitor queue backlogs, retry counts, charge ledgers, inbox/outbox, and Order status. If HTTP recovers yet the ledger is wrong, the experiment fails.

### Step 7 — Preserve evidence

Record fault schedules, case IDs, application versions, random seeds if any, metrics, traces, database state, and provider simulator outputs. When bugs surface, fix the exact boundary and re-run the same scenario.

## 19. Practice Exercises

### Exercise A — Deadlines and retry budgets

API Gateway has a 1,500 ms deadline. Order calls Inventory with a per-attempt timeout of 900 ms and 200 ms backoff. Determine what happens if the first attempt consumes 900 ms, and propose a policy skipping new attempts when insufficient useful time remains. Write a test with a fake clock proving attempt counts and appropriate stop time.

### Exercise B — Duplicate across two consumers

Two workers read a "ReserveStock" event for `orderId=O-17`, `eventId=E-17`. Design the unique key schema, transaction, and concurrency test proving only one reservation is created even when both workers hit the write point near-simultaneously. Also test the case where the race-winning worker rolls back.

### Exercise C — Out-of-order messages

An Order has versions 1, 2, 3 and receives schedule `[3, 1, 2, 2, 3]`. Write a reducer/harness with version checks and duplicate detection. Identify when event 3 is parked for a gap, when it can be reprocessed, and why the final version must never decrease.

### Exercise D — Payment lost response

The Payment Provider created a charge and lost the response before Order received it. Write test scenarios for two cases: provider supports idempotency keys; provider does not support them yet offers a lookup API. Describe the minimal data to persist so a new charge is never created with a different key while outcome is unknown.

### Exercise E — Retry topic causing reordering

Message E1 fails transiently and moves to a retry topic; E2 for the same aggregate continues on the main topic. Design a strategy ensuring consumers never misapply E2. Compare parking the aggregate, version gap detection, and commutative event handlers.

Each exercise must state **business invariants, injected faults, outcome measurements, and recovery behavior**. A test can pass latency yet still fail data correctness.

## 20. Summary of Testing Mindset

A timeout means the caller stopped waiting; it **does not prove** the receiver did not execute the operation. Retries survive transient faults yet can amplify load and duplicate side effects. At-least-once delivery permits replays, so consumers require idempotency and sound transaction boundaries. Out-of-order delivery demands versions, state transitions, and gap management rather than overwriting with the latest-arriving event.

A trustworthy testing strategy constructs active fault schedules, keeps them reproducible, and simultaneously checks **timing**, **attempt counts**, **durable records**, **external side effects**, and **recovery state**. Only when invariants hold through timeouts, retries, duplicates, and reordering does a system have real evidence of resilience against distributed faults.
