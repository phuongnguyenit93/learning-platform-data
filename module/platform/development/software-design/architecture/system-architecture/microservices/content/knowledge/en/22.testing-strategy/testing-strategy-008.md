# Load, Data Contention, and Endurance Testing

## 1. Lesson Objectives

A microservices system may respond fast with just a few users, yet turn sluggish, produce errors, or corrupt data when many requests arrive concurrently. These bugs do not always surface in unit tests: two requests racing for the same order, multiple consumers processing duplicate events, post-timeout retries creating double payments, exhausted connection pools, endlessly growing queues, or memory leaks appearing only after hours.

**Load testing** evaluates system behavior under a defined workload. **Concurrency/race testing** verifies business invariants when multiple tasks read and write shared resources simultaneously. **Endurance/soak testing** checks whether performance, correctness, and resource health hold steady over extended periods. In distributed systems, combine these with **stress, spike, recovery, and fault-injection testing** to understand limits and resilience.

After this lesson, you will be able to:

1. Translate business goals and SLOs into workloads, acceptance thresholds, and concrete test scenarios.
2. Distinguish load, stress, spike, capacity, soak, and concurrency testing.
3. Build realistic load scenarios spanning API Gateway, services, databases, message brokers, and external partners.
4. Detect race conditions, lost updates, duplicate side effects, deadlocks, and business state corruption.
5. Design tests with multiple threads/processes/instances, clocks, and proper synchronization.
6. Analyze throughput, tail latency, saturation, queue backlogs, memory/connection leaks, and recovery.
7. Connect test outcomes to release decisions, capacity planning, and operational runbooks.

The running example is an order checkout flow: `API Gateway → Order Service → Payment Service → Inventory Service → Message Broker → Fulfillment Service`. All figures and thresholds in examples are hypothetical learning illustrations and must be replaced with your project's baselines and targets.

## 2. Map of Test Types

| Type | Question to Answer | How to Induce Conditions | Key Outcomes |
|---|---|---|---|
| **Baseline** | How does the system behave near zero load? | Few requests, stable data | Baseline latency, error count, resource footprint |
| **Load** | Does the system meet expected load? | Target load and normal business mix | SLOs, throughput, error rate, business completion |
| **Stress** | Where is the breaking point and how does it degrade under overload? | Ramp up beyond capacity | Knee point, saturation, failure modes, backpressure |
| **Spike** | Does the system cope with sudden surges and drops? | Sharp traffic surge then return to normal | Recovery time, queues, autoscaling, timeouts |
| **Capacity** | How much load can it handle within cost/SLO bounds? | Vary load levels and replica counts | Maximum sustainable throughput, headroom |
| **Soak / Endurance** | Do resource leaks, bad data, or queue growth emerge over long runs? | Representative load for hours/days | Memory slope, connection leaks, backlogs, errors over time |
| **Concurrency** | Do tasks racing on shared data preserve invariants? | Deliberate collisions on same SKU/order/payment | No double charge, no oversell, sound idempotency |
| **Resilience / Chaos** | How does the whole flow behave when a component fails? | Latency, packet loss, restarts, failovers | Graceful degradation, recovery, data integrity |

**Load testing** and **concurrency testing** complement rather than replace each other. A 10,000 req/s load test across 10,000 distinct accounts and 10,000 distinct SKUs may create zero data contention; conversely, just two concurrent requests deducting the last remaining item in stock can expose a severe race.

Soak testing is not merely "a longer load test." It must track growth trends in memory, file descriptors, connections, retry queues, DLQs, backlogs, cost, and cumulative state correctness.

## 3. Start with Business Questions and Invariants

Before writing load scripts, define **what the system must keep true**.

### 3.1. Invariants in the order placement example

- An order with a valid `idempotency_key` creates **one** business outcome even if the client retries repeatedly.
- Stock cannot be reserved beyond available quantity: `available >= 0` per chosen inventory rules.
- Never charge twice due to retries, network timeouts, or duplicate webhooks.
- A payment attempt transitions only along valid edges in its state machine.
- Never fulfill the same fulfillment item twice due to event redelivery.
- If payment was captured yet stock could not be reserved, the workflow must compensate or open an intervention case; never lose the workflow.
- Never access the wrong tenant despite concurrent requests.
- Under dependency overload, bound concurrency and return errors/wait times per contract rather than degrading unboundedly.

### 3.2. SLOs and test metrics

Illustrative targets for the checkout flow:

| Metric | Illustrative Target | Measurement Scope |
|---|---|---|
| Checkout API P95 latency | Under 800 ms | Valid requests received at gateway under target load |
| Checkout API P99 latency | Under 1,500 ms | Same request population, including slow tail |
| Technical error rate | Under 1% | 5xx, timeouts, or infra errors per contract |
| Business completion | At least 99% within defined window | Count distinct workflow IDs, not HTTP 200s |
| Duplicate charges | 0 | Reconcile payment attempts, PSP records, and ledgers |
| Oversells | 0 | Inventory and reservations post-run |
| Stuck paid orders | 0 past recovery limit | Workflows charged yet neither terminal nor compensated |
| Queue recovery | Backlog returns to normal within 10 minutes | After spike subsides |

Values are illustrative. A test can meet P95 yet violate financial invariants; **business correctness is a separate release gate, never traded off against performance scores**.

### 3.3. Success contracts

Distinguish clearly:

- `HTTP 200/201`: synchronous API returned a contract result.
- `HTTP 202`: work accepted for asynchronous processing; not yet business completion.
- `OrderCreated`: order recorded.
- `PaymentAuthorized`: payment authorized; may not yet be captured.
- `InventoryReserved`: stock successfully held.
- `OrderCompleted`: terminal state per business definition.

Measuring only response times of an endpoint returning 202 misses the duration from user clicking "Place Order" to the order genuinely completing or clearly failing.

## 4. Architecture and Measurement Points of an E2E Scenario

~~~mermaid
flowchart LR
    L[Load generator] --> G[API Gateway]
    G --> O[Order Service]
    O --> P[Payment Service]
    O --> I[Inventory Service]
    O --> B[(Message Broker)]
    P --> D1[(Payment DB)]
    I --> D2[(Inventory DB)]
    B --> F[Fulfillment Consumer]
    P --> X[PSP Sandbox]
    O --> T[Tracing / Logs / Metrics]
    P --> T
    I --> T
    F --> T
    B --> T
~~~

Every component along the request path can become a bottleneck. Measuring a single service with mocked dependencies describes **the service's capability under mocks**, not system-wide checkout capacity.

Specify explicitly:

1. Load injection point: public API via Gateway or direct internal calls.
2. Business flows: read, write, checkout, refund, search, admin, event consumers.
3. Call counts to each dependency and retry behavior.
4. Connection pools, timeouts, caches, circuit breakers, rate limits, autoscaling.
5. Whether databases, brokers, caches, object storage, and PSP sandboxes share the limit characteristics of the target environment.
6. Terminal outcome measurement points: DB data, events, workflow projections, or API responses.

### 4.1. Measurement matrix

| Layer | What to Collect | Signals |
|---|---|---|
| Client / generator | Arrival rate, request latency, timeouts, dropped iterations | Injector failing to sustain target load |
| Gateway | RPS, 4xx/5xx, P95/P99, rate limits, upstream timeouts | Load shedding or upstream overload |
| Application | Queues/thread pools, request latency, heap, GC, CPU, retries | Saturation, blocking, leaks |
| Database | Active connections, lock waits, deadlocks, slow queries, IOPS | Transaction contention |
| Broker | Publish latency, lag, oldest age, DLQ, redelivery | Backpressure or slow consumers |
| External dependencies | Timeouts, 429, response errors, per-provider rate limits | Partner throttling or outages |
| Workflow | Started/completed/failed/stuck, duplicate side effects | System looks "green" yet business state is wrong |
| Infrastructure | CPU/memory/disk/network, autoscaling events | Resource or infra limits |

Never put high-cardinality `user_id`, `order_id`, or `workflow_id` in metric labels. Keep them in access-controlled logs/traces/event stores and correlate to drill down.

## 5. Workload Models Must Represent Reality

A script calling one endpoint repeatedly with a fixed payload does not reflect production workloads. Understand:

- Read/write mix; e.g., 60% view products, 20% search, 15% checkout, 5% read order status.
- Data distribution: hot SKUs, rare SKUs, 1–20 item carts, high/low-value orders.
- Client and gateway retry frequency; operations with and without idempotency keys.
- Cache hit/miss ratio; warm cache vs. cold cache.
- Multi-region, multi-tenant, varying devices/connections.
- Traffic over time: peak hours, ramp order, promo bursts, end-of-day batches.
- Natural pacing: think time, polling, webhooks, or async events.
- Background load: jobs, indexing, backups, analytics, outbox publishers, message consumers.

Illustrative expected workload:

| Journey | Illustrative Share | Requirements |
|---|---:|---|
| View product / catalog | 55% | Read-heavy, cached |
| Search | 20% | Search index and queries |
| Start checkout | 10% | Initialize workflow |
| Place order / reserve stock | 10% | DB writes, contention, outbox |
| Track order / refund | 5% | Reads + state transitions |

Shares should come from analytics/production traffic or explicitly documented business assumptions. When testing to catch oversells, deliberately create **hot SKUs** with high contention rather than using a uniform distribution.

### 5.1. Arrival rate vs. virtual users

Two common load generation models:

**Closed model:** a fixed number of virtual users, each waiting for a response before sending the next (often with think time). When the server slows down, user loops slow down, causing **arrival rate to drop**. This fits certain user behaviors, yet can mask load-induced degradation.

**Open model:** emits requests at a target arrival rate (e.g., 200 iterations/sec) regardless of slow responses; requires enough VUs/workers to maintain the send schedule. Fits measuring systems against request rates independent of response times.

**Little's Law** in steady state:

\[
L = \lambda W
\]

Where `L` is average concurrent work in the system, `λ` is actual throughput/arrival rate, and `W` is average time spent per unit of work. At 100 requests/sec and 0.4s mean latency, average in-flight requests are roughly 40. The formula applies under steady-state assumptions and consistent measurement boundaries; it does not replace capacity testing when queues are unstably backing up.

### 5.2. Do not let the load generator become the bottleneck

If the load generator runs out of CPU/network, connections, or VUs, results reflect the injector instead of the system. Always measure:

- Target arrival rate vs. actual sent rate.
- `dropped_iterations` or equivalent.
- Generator CPU, memory, file descriptors, network.
- DNS/TLS handshakes, connection reuse, and client-side timeouts.
- Gap between intended rate and completed throughput.

When needed, use multiple distributed injectors in suitable regions, synchronize clocks, and separate load generation from monitoring infrastructure.

## 6. Designing Load Scenarios

### 6.1. Baseline

Run low request volume without heavy contention; check business correctness and telemetry wiring. Baselines catch script bugs, auth issues, environment defects, or fake data before ramping up.

### 6.2. Normal load

Sustain expected traffic long enough for autoscaling and queues to reach steady state. Check P95/P99, errors, business completion, resources, and backlogs.

### 6.3. Peak load

Apply projected peak traffic, e.g., 2–3x normal if backed by valid business assumptions. Check headroom and SLOs; never assume an arbitrary multiplier represents production demand.

### 6.4. Spike

Ramp load sharply as in a flash sale opening, then drop back down. Observe rate limits, HPA, cold starts, connection bursts, queue backlogs, and **time to return to normal**. Spikes can be dangerous even when average traffic is low.

### 6.5. Stress and breaking points

Step load upward from sustainable levels until the system misses SLOs. Record the "knee point" where latency/queues grow nonlinearly, error thresholds, error types, and post-load recovery state. Breaking points are not just 100% CPU: they can be DB connections, lock contention, PSP quotas, or consumer limits.

### 6.6. Soak

Run representative workloads continuously long enough to catch cumulative leaks, queue stalls, disk growth, log rotation issues, retry storms, or test data accumulation. Inspect hourly trends, not just final summaries. If workload intensity is too low, a long run may miss leaks tied to hot transactions.

### 6.7. Recovery / fault injection

While sustaining representative traffic, inject controlled faults: restart pods, increase Payment latency, stop a consumer, fail over DB, or throttle egress. Measure workflow completion to terminal states, backlog draining, resource recovery, and post-incident invariants.

## 7. An Actionable Test Plan

Example test plan for Order Checkout in a dedicated staging environment:

| Phase | Illustrative Load | Duration | Objective |
|---|---:|---:|---|
| Warm-up | 10 req/s | 5 min | Warm caches/JIT, validate data |
| Baseline | 20 req/s | 10 min | Reference measurements at low load |
| Normal | 100 req/s | 20 min | Verify everyday SLOs |
| Peak | 200 req/s | 20 min | Verify peak traffic |
| Spike | 50 → 400 → 50 req/s | 5 min | Verify bursts and backlog drain |
| Stress | +100 req/s per step | Until stop condition | Locate limits |
| Soak | 100 req/s | 6–24 hours | Detect drift/leaks |
| Recovery | 100 req/s + fault injection | Per scenario | Verify behavior under dependency faults |

These are **illustrative separate tests or controlled stages**, not a requirement to run all back-to-back in one session. If test data produces side effects, clean/reconcile data between phases or isolate results via namespaces/test IDs.

### 7.1. Entry and exit/stop criteria

Before running:

- Environment, data, permissions, and test window agreed upon.
- Dashboards/traces/logs and business-outcome measurement ready.
- Snapshotted config, code versions, replicas, CPU/memory limits, DB sizing, broker partitions.
- PSP in sandbox or mock with clear limits, avoiding real transactions.
- Data reset capability and plan for in-flight transactions.
- Generators sized to produce target traffic.
- Abort criteria defined if double charges, corruption, runaway queues, or shared-system impact occur.

**Stop criteria must follow real risk.** A stress test may intentionally exceed SLOs, yet must not run unboundedly when data corruption or shared-environment disruption occurs.

## 8. Load Test Example with k6

The example below uses the **constant arrival rate** model to send order creation requests to a hypothetical `POST /api/orders` endpoint. Data and idempotency keys must be distinct per workflow; to test retries with the same key, run a separate scenario.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';

const baseUrl = __ENV.BASE_URL || 'https://staging.example.invalid';
const token = __ENV.TEST_TOKEN || '';

export const options = {
  scenarios: {
    create_order: {
      executor: 'constant-arrival-rate',
      rate: 50,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 100,
      maxVUs: 300,
      gracefulStop: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    'http_req_duration{scenario:create_order}': ['p(95)<800', 'p(99)<1500'],
    checks: ['rate>0.99'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const unique = String(exec.scenario.iterationInTest);
  const idempotencyKey = 'load-' + unique;
  const body = JSON.stringify({
    customerRef: 'test-customer-' + (exec.vu.idInTest % 500),
    lines: [{ sku: 'test-sku-' + (exec.vu.idInTest % 100), quantity: 1 }],
    clientRequestId: unique,
  });

  const res = http.post(baseUrl + '/api/orders', body, {
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer ' + token,
      'Idempotency-Key': idempotencyKey,
    },
    timeout: '15s',
    tags: { operation: 'create_order' },
  });

  check(res, {
    'accepted or created': (r) => r.status === 201 || r.status === 202,
    'has correlation header': (r) => Boolean(r.headers['X-Correlation-Id']),
  });
}
~~~

Illustrative run command:

~~~bash
BASE_URL=https://staging.example.invalid TEST_TOKEN=sample-test-token k6 run checkout.js
~~~

Notes:

- `BASE_URL` must point to an authorized test environment. `TEST_TOKEN` on the command line is just a placeholder; production workflows should inject secrets securely via the runner and avoid printing tokens to shell history/logs.
- The code targets a hypothetical API. Match payloads, headers, and status codes to your real contract.
- `exec.scenario.iterationInTest` gives a unique iteration index per scenario run; across multiple runs sharing a dataset, prepend a safely generated run ID to idempotency keys to avoid colliding with old keys.
- `http_req_duration` measures HTTP responses, not `OrderCompleted`. Add terminal-workflow verification via post-run DB/event checks or a dedicated validation job.
- The `checks` threshold may fail due to hypothetical headers; define thresholds matching your real environment rather than deleting criteria just to turn green.
- `dropped_iterations` shows the injector failed to schedule iterations on time; if non-zero, check generator/VU settings before drawing throughput conclusions.
- If the system returns 429 per protective policies, separate "graceful rejection" from technical errors; SLOs must define how it counts.
- Example data uses 100 SKUs and 500 customer refs; for realistic load distributions, draw from realistic data distributions instead of simple modulo arithmetic.

### 8.1. When testing idempotency, deliberately send duplicate keys

Regular load tests use distinct keys to create new transactions. Retry tests pick **one specific business operation**, send multiple concurrent requests with the same key and payload, and verify:

- Every response has consistent semantics per contract (e.g., 201/200/202 or valid conflict).
- Only one order/payment effect is committed.
- If the same key carries a different payload, the system rejects or applies defined deterministic conflict policy.
- On client timeout, retrying with the same key produces no new side effects.
- Outcomes hold across multiple instances, not just on one pod.

Never reuse a single fixed key across every iteration in general capacity tests, as that benchmarks the idempotency cache rather than real order creation.

## 9. Interpreting Load Test Metrics Correctly

### 9.1. Latency, throughput, and error rate

- **Latency:** time per request or workflow; examine P50/P95/P99 and max where useful.
- **Throughput:** requests/sec, transactions/sec, or completed workflows/sec; state exact units and granularity.
- **Arrival rate:** incoming requests/sec, which can diverge from throughput if queues grow.
- **Error rate:** separate timeouts, 5xx, 429, 4xx validation, and business declines.
- **Saturation:** CPU, memory, thread/connection pools, queues, DB lock waits, broker lag.
- **Backlog:** queued work and age of oldest queued item.
- **Business correctness:** completed orders, compensation errors, duplicate side effects.

In steady state, arrival rate and completion throughput should match closely over a sufficiently long window. Sending 200 req/s while completing only 150 workflows/s grows the backlog by ~50 workflows/s unless requests are cleanly rejected/cancelled per contract.

### 9.2. P95 does not tell the whole story

Suppose 95% of checkouts finish under 500 ms, yet the remaining 5% take 20 seconds and some captured payment without holding stock. P95 passes while tail latency and business state are severely broken. Combine:

- P99 and timeout rate.
- Worst-case workflow age by status.
- Stuck workflow count and recovery.
- Status of orders that already have payment side effects.
- Breakdowns by route, region, method, and release version.
- Denominators and sample counts to ensure percentiles are statistically stable.

Never average a 5-minute batch where the first minute looked fine and the last 4 minutes suffered runaway queue growth. Plot time series to spot drift and degradation onset.

### 9.3. Locate bottlenecks with evidence

For instance, at 200 req/s, P99 jumps from 400 ms to 3 seconds while service CPU sits at 45%, yet DB active connections max out and lock waits climb. Adding more service replicas can worsen contention. Investigate transaction scope, queries/indexes, lock ordering, connection pool sizing, and in-flight request limits.

Similarly, growing queue lag may stem from slow consumers, producer bursts, partition skew, poison messages, or downstream rate limits. Never conclude "the broker is slow" solely from queue depth.

## 10. Data Contention: Fundamental Failure Modes

A **race condition** occurs when outcomes depend on the execution order or timing of concurrent tasks. In microservices, concurrency arises from parallel HTTP requests, threads, pods, workers, consumer groups, third-party callbacks, and retries.

### 10.1. Lost update

Two requests read `stock=1`, both decide stock is available, and both write `stock=0` while creating two reservations. Final DB reads 0 yet two items were sold.

~~~text
Request A                   Request B
READ stock=1                READ stock=1
CHECK >= 1                  CHECK >= 1
WRITE stock=0               WRITE stock=0
CREATE reservation A        CREATE reservation B
Result: two reservations for one unit
~~~

The bug lies in the non-atomic "read → check → write" sequence, not faulty arithmetic.

### 10.2. Check-then-act

Two workers simultaneously check "payment attempt does not exist yet" and both insert. Checking before writing without a unique constraint or atomic operation lets both create separate payment attempts.

### 10.3. Double spend / duplicate side effect

Client submits payment, PSP processes it, yet the response times out. Client retries, and Payment Service sends another charge request. Never infer from "timeout" that an external transaction failed; use idempotency keys and reconciliation.

### 10.4. Write skew

Two transactions read overlapping data and update two disjoint rows, each individually valid yet breaking a cross-row invariant. For example, an on-call schedule requiring at least one person on call; both people read "the other is still on call" and toggle themselves off. Depending on isolation level, this requires constraints, locks, or serializable transactions with retry handling.

### 10.5. Deadlocks and starvation

Two transactions lock A then B and B then A, causing a deadlock. Databases typically abort one victim; applications must catch transaction errors and perform bounded retries with idempotency. Starvation occurs when certain tasks continually lose contention or are bypassed by priority queues.

### 10.6. Out-of-order events

`PaymentSucceeded` arrives ahead of `PaymentPending` due to different consumers/partitions or replays. If a service applies updates purely by arrival time, it can revert from succeeded back to pending. Transition guards, versions/sequences, and reconciliation logic are required.

## 11. Techniques to Protect Invariants Under Concurrency

### 11.1. Atomic conditional updates

Replace read-then-write with a conditional DB update:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

The application checks `rows_updated == 1` to confirm reservation. This prevents overselling on **a single inventory row** when the database guarantees statement atomicity. You still need to:

- Record reservation ID and enforce a unique key to handle same-order retries.
- Ensure reservation insert and inventory update share the same transaction.
- Handle multiple warehouses, multiple SKUs, bundles, and reserved vs. available states.
- Handle transaction retries/deadlocks and failed transactions.
- Verify effects of isolation levels and distributed writes.

An illustrative transaction:

~~~text
BEGIN
  INSERT reservation(order_id, sku, qty) ... 
    ON CONFLICT (order_id, sku) DO NOTHING;
  if newly inserted:
      UPDATE inventory
      SET available = available - qty
      WHERE sku = skuKey AND available >= qty;
      if no row updated: ROLLBACK
COMMIT
~~~

This pseudocode must be adapted to your DB, schema, and multi-reservation order rules. The objective is **unique business key + atomic stock deduction + single transaction**, not copy-pasted syntax.

### 11.2. Optimistic locking

Attach a version column to entities; updates succeed only if the version is unchanged.

~~~sql
UPDATE inventory
SET available = :new_available,
    version = version + 1
WHERE sku = :sku AND version = :expected_version;
~~~

If affected rows = 0, another transaction modified the row; re-read/re-evaluate and perform bounded retries. In JPA, `@Version` supports optimistic locking on suitable entities. Do not retry infinitely on fiercely contested hot SKUs; add backoff and consider switching to atomic updates.

### 11.3. Pessimistic locking

`SELECT ... FOR UPDATE` or equivalent row locks can protect multi-field updates. However, holding locks long increases latency and deadlocks. Never hold a DB transaction open while waiting on PSPs or external network calls.

### 11.4. Unique constraints

Database unique constraints are a critical defense line for business identity, e.g.:

~~~sql
CREATE UNIQUE INDEX uniq_payment_idempotency
ON payment_attempts(merchant_id, idempotency_key);

CREATE UNIQUE INDEX uniq_inventory_reservation
ON inventory_reservations(order_id, sku);
~~~

Illustrative keys depend on domain rules. If a valid order may reserve multiple times across warehouses or attempts, keys must reflect that design. **Checking solely in application code** without database constraints is rarely sufficient across concurrent instances.

### 11.5. Isolation levels and transaction boundaries

| Mechanism | Practical Meaning | Caveats |
|---|---|---|
| Read Committed | Prevents dirty reads | Does not prevent lost updates/check-then-act |
| Repeatable Read / Snapshot | Consistent snapshot per DB rules | Depending on DB, write skew or other quirks may remain |
| Serializable | Equivalent to valid serial execution | Must catch serialization failures and retry safely |
| Row lock | Locks specific resource | Risks contention/deadlocks |
| Optimistic version | Detects conflicts at update | Requires conflict handling |
| Atomic conditional update | Conditional state transition in one statement | Needs surrounding constraints/business transaction |

Never assume isolation level names imply identical behavior across every database. Read the exact engine/version docs and verify with real integration tests.

## 12. Real Concurrency Testing in Java

Sequential unit tests do not expose races. A concurrency test should induce **deliberate contention** on the same resource, synchronize start timing, and verify invariants after all tasks finish.

Illustrative JUnit 5 example: one unit in stock, 20 threads try to reserve the same SKU; only one succeeds.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class InventoryConcurrencyTest {

    // Fixture wired to a real DB via the project's repository/service.
    private InventoryService inventoryService;
    private InventoryRepository inventoryRepository;

    @Test
    void onlyOneReservationWinsForLastItem() throws Exception {
        String sku = "HOT-SKU";
        inventoryRepository.setAvailableForTest(sku, 1);

        int workers = 20;
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();

        try {
            for (int i = 0; i < workers; i++) {
                final String orderId = "order-" + i;
                results.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(10, TimeUnit.SECONDS)) {
                        throw new TimeoutException("start signal missing");
                    }
                    return inventoryService.reserve(orderId, sku, 1);
                }));
            }

            assertTrue(ready.await(10, TimeUnit.SECONDS));
            start.countDown();

            int success = 0;
            for (Future<Boolean> result : results) {
                if (result.get(20, TimeUnit.SECONDS)) {
                    success++;
                }
            }

            assertEquals(1, success);
            assertEquals(0, inventoryRepository.available(sku));
            assertEquals(1, inventoryRepository.countReservations(sku));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

This is a **test pattern**, not a standalone runnable Java file because `InventoryService`, `InventoryRepository`, and DB setup belong to the project. What matters is the method: real fixtures and transaction boundaries, synchronized start, result collection, and final invariant assertions.

### 12.1. Avoiding "tests passing because no real contention happened"

- High thread counts do not guarantee overlapping critical paths; use barriers/latches or controlled fault injection.
- If tests use in-memory H2 while production runs PostgreSQL/MySQL, lock/isolation semantics differ. Test transaction logic on a production-like engine, e.g., Testcontainers with a real DB.
- Wrapping the whole test method in `@Transactional` can put every operation on the test transaction or roll back differently from runtime; define transactions per worker.
- Passing once does not prove absence of races; repeat across seeds/interleavings, use targeted schedules, and test multiple pods/processes when needed.
- Verify both return values and durable state: reservation count, stock levels, payment attempts, outbox events.
- If conflicts are permitted to return "try again," tests must confirm bounded retries without duplicate side effects.

## 13. Typical Microservices Contention Scenarios

### 13.1. Multiple buyers racing for the last SKU

**Precondition:** stock = 1 unit, 20 distinct orders, all simultaneous. **Invariant:** valid reservations <= 1, available never negative, losing orders are notified properly without spurious charges.

Tests should run through Order/Inventory in at least one E2E scenario beyond DB integration tests; include cases where Payment authorized before Inventory failed and compensation ran.

### 13.2. Retrying the same idempotency key across multiple pods

**Precondition:** one logical operation, same key + payload, sent concurrently through a load balancer to multiple pods. **Invariant:** one durable order or payment attempt; consistent response semantics; no double charge at PSP.

Variants: same key with different payload, expired key TTL, process crash after commit before response, network timeout, client retry after failover. Idempotency needs explicit scope (user/merchant/resource), TTL, and conflict rules.

### 13.3. Two webhooks for the same transaction

PSP sends `PaymentSucceeded` twice plus a delayed `PaymentPending`. Payment Service must verify signatures, match transactions, deduplicate, and enforce state transitions. Never "regress state" or trigger fulfillment twice.

### 13.4. Message broker redelivery

Consumer commits DB then crashes before ACK. Broker redelivers. Invariant: one event creates one logical side effect regardless of delivery count. Test both redelivery with the same `event_id` and logically equivalent events with different IDs to test business keys.

### 13.5. Concurrent refund and capture

Two authorized commands race on the same payment's state. If both refund and capture read stale state, invalid transitions can occur. State machines must permit only valid transitions with proper locking/versioning.

### 13.6. Saga compensation racing with the next step

Payment times out yet PSP charged; Inventory reports out-of-stock; orchestration starts a refund while a late success callback arrives. Invariant: clear final outcome, no unauthorized fulfillment, no duplicate refunds, and intact audit trails.

### 13.7. Read-after-write under eventual consistency

After `OrderPlaced`, search projection updates a few seconds later. Tests must distinguish "stale read within contract" from "lost update" or "dropped event." When strong consistency is required for confirmation, read from the authoritative source or apply a read-your-writes strategy.

## 14. Idempotency and Correctness Across Multiple Transactions

Microservices rarely share a single ACID transaction spanning Order DB, Payment DB, broker, and PSP. Broker "exactly once" does not guarantee single external side effects.

A common design:

1. Client attaches `idempotency_key` to logical commands.
2. Service persists request/attempt records with a unique DB key.
3. Domain updates and outbox events commit in the same transaction when appropriate.
4. Publisher sends outbox; consumers deduplicate by event ID or business key.
5. PSP calls use the PSP's idempotency mechanism per contract.
6. Recovery/reconciliation resolves ambiguous external outcomes.
7. Workflows transition to terminal states strictly per state machine.

### 14.1. Failure windows to test

| Crash / Timeout Window | Risk | Expected Outcome |
|---|---|---|
| Before DB commit | Command unrecorded | Retries processed safely |
| After DB commit, before HTTP response | Client thinks it failed | Retry with same key returns same logical result |
| After outbox commit, before publish | Event not yet emitted | Publisher emits after restart |
| After publish, before mark sent | Event may emit repeatedly | Consumer is idempotent |
| After consumer DB commit, before ACK | Broker redelivery | No duplicate side effects |
| After PSP charge, before response | Charge state unknown | Query/reconcile via attempt ID, no new charge |
| Callback arrives after compensation | Competing state transition | Terminal invariant preserved |

Injecting faults precisely at these windows yields far higher value than merely bumping RPS randomly.

## 15. Designing Multi-Instance and Distributed Tests

A race may appear only when multiple replicas handle the same key. Therefore, test:

- Multiple pods/service instances concurrently receiving requests.
- Load balancers not always sticky to one instance.
- Shared DB, Redis, broker, and external APIs resembling production.
- Distributed locks, if used, covering TTL, lease renewal, fencing tokens, and dead lock-holders.
- Clock skew, network partitions, and delayed messages.
- State machines tolerating events from multiple producers/consumers.
- Never relying on in-JVM `synchronized` to guard resources across pods.

If using distributed locks, test the locks themselves: holder pauses longer than TTL, old holder wakes up and writes late, lock service failover, token fencing. **Distributed locks do not replace unique constraints and state guards** when critical data lives in the database.

### 15.1. Kafka and processing order

With partitioned brokers, ordering is typically guaranteed only within a specific partition/key; never assume global ordering across an entire topic or multiple topics. When an order needs sequential processing, choose a stable partition key while still handling replays, duplicates, consumer rebalances, and database side effects. Test after scaling consumer/partition counts and during rolling deploys.

### 15.2. Comparing two workload shapes

- **Wide-key load:** thousands of distinct customers/SKUs; good for testing throughput and infrastructure pressure.
- **Hot-key contention:** hundreds of requests targeting the same SKU/order/payment intent; good for testing locks, unique constraints, per-key queues, and retry conflicts.

Both are needed. A system tuned for wide-key load can still collapse during a flash-sale product drop even at moderate total RPS.

## 16. Endurance Testing (Soak)

Soak runs representative load long enough to expose **degradation over time**. The objective is sustaining not only request rate, but **correctness and resource equilibrium**.

### 16.1. Long-term failure modes

- Growing heap from retained caches/listeners or unreleased references.
- Growing native/off-heap memory in clients/drivers.
- Connection pool leaks: borrowed connections climbing without returning.
- File descriptor/socket leaks, thread leaks.
- Queue backlogs accumulating because consumer throughput trails producer slightly.
- Growing retry backlogs/DLQs after background faults go unhandled.
- Database bloat, index bloat, log/WAL volume, temporary files.
- Disk/log retention exceeding caps.
- Clock/timezone rollovers, schedulers firing duplicates at day boundaries.
- Token/certificate expiration and rotation disrupting long-lived jobs.
- Abnormal cache growth/eviction gradually pushing P99 higher.
- Steadily lengthening garbage collection pauses.
- Increasing data skew as orders and historical records accumulate.
- Orders/payment workflows getting stuck on late-arriving callbacks.

### 16.2. Soak methodology

1. Run warm-up to exclude JIT/cache cold starts from primary trend analysis.
2. Apply representative workload including reads/writes, events, retries, jobs, and terminal states.
3. Run continuously across meaningful cycles: hours, days, cron jobs, or rotation events, depending on the system.
4. Capture metrics over time; compare hour 1, hour 3, hour 6, hour 12, etc.
5. Distinguish healthy **sawtooth patterns** from GC/caches versus resources climbing without returning to baseline.
6. Verify final data correctness: no oversells, no double charges, no stuck paid workflows, no lost events.
7. After stopping load, continue observing backlog drain and resource return.

**A 24-hour run does not automatically prove stability across every cycle.** If a bug only triggers during monthly billing or weekly token rotation, design scenarios simulating those cycles rather than merely extending test duration.

### 16.3. Time-series trend metrics

| Metric | Expected Behavior | Warning Sign |
|---|---|---|
| Heap used post-GC | Oscillates within stable band | Post-GC floor climbs steadily |
| Live threads | Stable per concurrency level | Climbs steadily without dropping |
| DB active/borrowed connections | Rises with load, returns afterward | Borrowed count stays persistently high |
| Queue lag / oldest age | Bounded oscillation, drains cleanly | Grows steadily under constant load |
| Disk/log usage | Matches retention/rotation | Grows unboundedly |
| P95/P99 latency | Relatively stable | Climbs hour by hour under identical workload |
| Workflow terminal ratio | Matches baseline/cohort | Pending count accumulates |
| Duplicate side effects | 0 | Appears after retries/replays |

P99 climbing from 300 ms to 2 seconds over six hours at constant RPS demands investigation. Inspect GC, DB pools, disk, queues, dependencies, and record counts together; never jump to "memory leak" from looking at one graph alone.

## 17. Recovery Testing Under Load

In microservices, resilience testing should happen while **workflows are actively running**, because defects often surface only when work is mid-flight.

### 17.1. Fault-injection matrix

| Fault | Scenario | What to Verify |
|---|---|---|
| Kill an Order pod | Requests in flight | Retries create no duplicate orders, load balancer reroutes |
| Payment timeout | PSP did/did not charge | Idempotency and reconciliation; no double charge |
| Broker unavailable | Outbox publisher cannot send | Events remain durable; backlog drains once broker recovers |
| Consumer crashes before ACK | DB committed | Redelivery causes no duplicate reservations |
| DB failover | In-flight transactions | Retries right error classes, no lost writes |
| Network latency 500–2000 ms | Services calling one another | Timeouts/deadlines, circuit breakers, bounded queues |
| Node/zone failure | Multi-replica system | HPA/failover and proper load redistribution |
| PSP throttling/rate limit | 429 or low quota | Bounded backoff+jitter, no retry storm |
| Secret/certificate rotation | Long-running connections | Refresh/reconnect and valid permissions |
| Full disk/logs | Extended soak | Early alerts, graceful degradation, or fail-safe |

### 17.2. Recovery criteria

After faults, measure:

- Time from fault to service/workflow recovery.
- Number of affected requests/users/workflows.
- Queue/backlog drain rate.
- Remaining stuck workflows requiring manual intervention.
- Delayed compensations and reconciliation results.
- Whether CPU/memory/connections return to stable baselines post-recovery.
- Any bad data, duplicate charges, oversells, or unrecoverable states.

A service reporting healthy again is insufficient if thousands of paid orders still lack inventory reservations. **Recovery must be proven through terminal business outcomes.**

## 18. Backpressure, Retries, and Overload Resilience

When arrival rate exceeds processing capacity, the system must choose how to **bound work**. Admitting unbounded requests into memory/queues drives latency and resource usage up until the system crashes.

### 18.1. Control mechanisms

- Rate limiting per principal/tenant/endpoint and quota policies.
- Bounded queues, in-flight request limits, and per-dependency bulkheads.
- Client-to-downstream timeouts/deadlines.
- Conditional retries, max attempts, exponential backoff + jitter.
- Circuit breakers to stop calling temporarily broken dependencies.
- Load shedding: failing fast with clear errors or 429/503 per contract.
- Autoscaling on meaningful metrics, bounded by real resource ceilings.
- Idempotency for write retries; never blindly retry side-effecting operations.

### 18.2. Retry amplification

Suppose Gateway retries 3 times and Order retries Payment 3 times. Under bad conditions, one user request can generate up to 9 Payment calls—excluding client retries. Under rising load, retries can push downstream deeper into overload. Tests must enable the real retry policies in use, measure attempts per logical operation, and enforce **retry budgets**.

### 18.3. Measure from two perspectives

- **External reliability:** do users receive clear results/errors on time?
- **Internal containment:** under overload, does the system reject controllably, keep queues bounded, and recover?

A 429 response can be correct protective behavior; yet high 429 rates at target load still fail user experience and capacity goals. Never lump all errors into one uncategorized chart.

## 19. Test Data and Environments

### 19.1. How close to production is the environment?

To forecast capacity, account for differences between staging and production:

- CPU, memory, node types, pod counts, autoscaling limits.
- Database engine/version, indexes, partitions, data volume, connection limits.
- Broker partitions, retention, throughput quotas.
- Cache hit ratios and keyspace sizes.
- Inter-region and partner network latency.
- Secret/identity policies, TLS, tracing, sidecar overhead.
- Background traffic, batch jobs, and maintenance tasks.
- Request payload sizes, SKU popularity, customer distributions.

If staging has only 1/10th the resources, document extrapolation limits; throughput rarely scales linearly with replica counts because shared DBs/locks/brokers become bottlenecks.

### 19.2. Generating sufficiently large, purposeful data

Use a run-ID-tagged data generator to:

- Create sufficient SKUs, customers, orders, payment attempts, and history.
- Include both normal distributions and hot-key contention.
- Generate seeded random data for reproducibility when needed.
- Keep test fixtures isolated, easily reconcilable, and cleanable.
- Use sandboxes/mocks for PSP, SMS, shipping; never emit real notifications/transactions.
- Never use real customer data without an approved data governance process.

A test with just a handful of rows misses changes in index selectivity, partitioning, and query plans at scale. Data volume is an explicit axis to include in test reports.

### 19.3. Protecting shared environments

Enforce rate caps, abort conditions, isolated namespaces, resource quotas, test accounts, test topics/DBs, and budgets for external sandboxes. Never run unbounded stress tests against production or unauthorized customer-facing systems. If intentionally testing in production, tightly bound scope and coordinate operations and monitoring with operational owners.

## 20. Analyzing Results and Finding Breaking Points

Every run needs metadata:

~~~yaml
testRun:
  id: "checkout-peak-2026-11-12"
  environment: "perf-staging"
  serviceVersions:
    order: "2.4.0"
    payment: "2.7.3"
    inventory: "1.9.1"
  configRevision: "git:6f1a2bc"
  dbSize: "approximately-10m-order-records"
  workload:
    arrivalRatePerSecond: 200
    durationMinutes: 20
    scenario: "normal-plus-hot-sku"
  businessChecks:
    noDuplicateCharge: true
    noOversell: true
    noStuckPaidOrders: true
~~~

Metadata is illustrative, not a claim of real test results. Fields to save: commit/image digests, config revisions, infra sizing, replica counts, DB snapshots, test data seeds, scenarios, timestamps, dashboards, report generators, and artifact locations. Without these, comparing two runs is guesswork.

### 20.1. Illustrative results table

| Arrival Rate | API P95 | API P99 | Tech Errors | Queue Lag | Assessment |
|---|---:|---:|---:|---:|---|
| 20 req/s | 120 ms | 220 ms | 0.0% | 0–2 s | Baseline |
| 100 req/s | 350 ms | 800 ms | 0.1% | 2–5 s | Within thresholds |
| 200 req/s | 740 ms | 1.4 s | 0.7% | 5–10 s | Near limit |
| 300 req/s | 1.9 s | 5.5 s | 4.0% | Growing steadily | Missed SLO |
| 400 req/s | 8 s | timeout | 18.0% | Not draining | Clear overload |

If targets are P95 < 800 ms, P99 < 1,500 ms, and errors < 1%, 200 req/s *may* pass in this hypothetical table, yet you must still verify workflow completion, correctness, memory, and post-load backlog drain. At 300 req/s, signals point to an earlier breaking point; locate the real bottleneck via traces/DB/queues instead of randomly adding replicas.

### 20.2. Post-run reconciliations

After tests, reconcile:

~~~text
Distinct logical create-order commands
= successful orders
+ contract-rejected/declined commands
+ pending workflows (explainable)

Total inventory available + valid reserved + sold
= accurately modeled stock, accounting for restocks/deductions

Unique payment attempts per idempotency scope
= accepted logical payment operations

Every captured payment
-> fulfilled or compensated or active bounded recovery case

No duplicate charges
No negative stock
No invalid terminal state transitions
No unbounded pending workflows
~~~

Adjust equations for returns, cancellations, multiple warehouses, and split shipments. Never declare a "pass" solely from HTTP success; reconcile final outcomes against persistent stores and external sandboxes.

## 21. Investigating Test Failures

### 21.1. P99 rises while CPU stays low

Likely culprits: lock contention, DB pool starvation, network latency, synchronous queue/blocking, external dependencies, or slow queries. Inspect long traces, DB lock waits, connection pool waits, blocked threads, and dependency timings.

### 21.2. Throughput stops scaling despite adding replicas

Likely culprits: shared bottlenecks like the database, topic partitions, cache hot keys, PSP quotas, or distributed locks. Check per-component throughput, contention, and downstream CPU/IO; scaling services may simply pile extra pressure on the bottleneck.

### 21.3. API returns 200 yet orders never complete

Likely culprits: dropped events, outbox backlogs, consumer schema rejections, DLQs, duplicates, or stuck saga states. Inspect workflow projections and correlation IDs across services; reconcile Order DB, Payment DB, broker, and consumer logs.

### 21.4. Two reservations exist when only one item remained

Likely culprits: check-then-act races, wrong transaction boundaries, missing unique constraints, or insufficient isolation levels. Reproduce against a real DB with synchronized workers; inspect transaction logs, locks/versions, updated row counts, and business keys.

### 21.5. Bugs appear only after hours

Likely culprits: memory/connection leaks, accumulating queue lag, data growth, GC, disk, caches, token expiry, or scheduled jobs. Compare post-GC memory, borrowed connections, queue age, and data growth over time; take controlled heap/thread dumps or profiles if needed.

### 21.6. After a fault, all pods are healthy yet backlog remains large

Likely culprits: under-provisioned consumer capacity, downstream rate limits, poison events, or replays. Track oldest message age and terminal workflow counts; calculate drain rate against normal background load, scaling workers only if downstreams can sustain it.

## 22. Common Practical Mistakes

1. **Ramping VU count and calling it RPS.** VUs are not arrival rates; when servers slow down, closed-loop workloads throttle themselves. Measure actual sent rate and pick the right model.
2. **Measuring only one endpoint returning 200 OK.** Ignores business completion and async side effects.
3. **Using static payloads.** Caches flatter numbers, contention distributes unrealistically, real traffic is missed.
4. **Failing to create hot-key contention.** Misses races on the last SKU, order ID, and payment intent.
5. **Testing concurrency in a single JVM only.** Misses multiple pods, distributed locks, and network delays.
6. **Using H2 to declare PostgreSQL transactions safe.** Semantics differ; test on a production-like engine.
7. **Skipping post-run persistent state checks.** Latency may pass while data is already corrupted.
8. **Counting retries as fresh transactions.** Artificially inflates business throughput.
9. **Lumping valid 4xx with 5xx.** Makes failure-rate analysis unactionable.
10. **Not monitoring load generators.** Saturated injectors produce bogus numbers.
11. **Scaling service replicas when DB is the bottleneck.** Worsens lock and connection pressure.
12. **Running 5 minutes and calling it endurance.** Misses leaks, periodic jobs, rotations, and slow backlog buildup.
13. **Stopping checks the instant traffic ends.** Leaves unknown whether queues drain and workflows terminate.
14. **Omitting run IDs and config revisions.** Makes results impossible to reproduce or compare.
15. **Chaos testing by checking only pod readiness.** Does not prove money, inventory, and workflows recovered accurately.
16. **Treating every timeout as an unexecuted failure.** Causes double charges on retry.
17. **Tracking only average latency.** Tail latency and stuck workflows stay hidden.
18. **Changing data/infra between runs unrecorded.** Prevents attributing gains to code changes.
19. **Assuming one passing run proves no races exist.** Interleavings are nondeterministic; test across conditions and boundaries.
20. **Running overload tests with no stop conditions.** Risks breaking shared environments without adding test value.

## 23. CI/CD and Pre-Release Integration

You do not need a 24-hour soak on every pull request. Layer execution:

| Tier | Timing | Contents | Purpose |
|---|---|---|---|
| Unit/property tests | Every PR | Pure state transitions, invariants, validation | Catch logic bugs early |
| DB integration concurrency | Every PR or nightly | Multi-threaded, transactions, unique constraints, isolation | Catch lost updates and DB races |
| Service contract + async | CI | Retries, duplicate events, out-of-order, idempotency | Protect multi-service communication |
| Load smoke | Pre-merge/release | Moderate load, short duration, baseline SLOs | Block major regressions |
| Peak/stress | Before major releases | Peak traffic and bottleneck discovery | Confirm capacity |
| Soak | Nightly/periodic | Multi-hour runs, resource trends, and backlogs | Catch leaks and long-term degradation |
| Chaos/recovery | Periodic / pre-infra changes | Fault injection and invariant audits | Verify resilience |

A **release gate** might require:

- Zero violated data invariants.
- All critical concurrency scenarios pass on real DBs.
- Normal/peak workloads meet agreed SLOs.
- Zero lost business outcomes; any pending workflows past limits are explained.
- Queues drain within the recovery window.
- No unbounded resource growth in appropriate soak runs.
- Reports carry run metadata, baseline comparisons, and owner sign-off.

When regressions occur, attach evidence to the issue: run ID, traces/correlations, workload, reproduction steps, and affected metrics. A bare "P95 rose 20%" without context is not enough to assess severity.

## 24. Practice Exercises

### Exercise A — Computing concurrency

A system receives 150 requests/sec with a 600 ms mean response time in steady state. Use Little's Law to estimate average in-flight requests. If response time rises to 2 seconds while arrival rate stays constant, estimate the new concurrency. Explain why a 50-connection pool might become a bottleneck and why the formula cannot be applied mechanically when queues grow unboundedly.

**Hint:** `L = λW`, in seconds. Do not equate in-flight requests 1:1 with DB connections: not every request holds a DB connection for its entire lifetime.

### Exercise B — Last SKU

Stock has 1 item. Fifty customers order the same SKU within 100 ms; each request hits a different pod. Design a test specifying data setup, concurrent invocation, database assertions, expected API outcomes, and compensation checks if Payment executed ahead of Inventory.

**Hint:** at most one valid reservation; available never negative; zero duplicate payments; all other workflows end in terminal errors or valid refunds.

### Exercise C — Retrying after PSP timeout

Payment Service calls the PSP. The PSP captures funds, yet the TCP response drops. Gateway retries order creation and Payment receives the same idempotency key. List failure windows, DB unique keys, PSP idempotency mappings, status-lookup paths, and tests proving zero double charges.

### Exercise D — Broker redelivery

Inventory consumer receives `ReserveInventory(event_id=E1)`, commits the reservation, then crashes before ACK. On restart, E1 arrives twice more and E2 (same logical order, different event ID) arrives late. Design an idempotent consumer using business keys, inbox/outbox, and state transitions; explain why deduplicating E1 alone is insufficient.

### Exercise E — Soak test

Checkout runs steadily at 120 req/s for 8 hours. P95 climbs steadily, active DB connections approach max, and queue age rises. How will you inspect timestamps, connection leaks, transaction durations, consumer throughput, retries, data volumes, and event freshness? Design stop and post-test recovery criteria.

### Exercise F — Fault injection

While Order → Payment → Inventory processes 100 req/s, restart one Payment pod and inject 2 seconds of PSP latency. List SLIs to monitor, expected degradation, retry budgets, recovery windows, and final reconciliation steps proving zero double charges or stuck paid orders.

## 25. Preparation and Acceptance Checklist

### Before running

- [ ] Objectives, SLOs, business invariants, and owners defined.
- [ ] Right test type chosen: load, stress, spike, concurrency, soak, recovery.
- [ ] Workload defines traffic mix, arrival model, data, think time, and hot keys.
- [ ] Resources, app/config versions, and DB/broker characteristics recorded.
- [ ] Isolated test data, PSP sandbox/mocks, permissions, cleanup, and abort conditions ready.
- [ ] Generators sufficiently sized; tracking target/actual rates and dropped iterations.
- [ ] Collecting latency, throughput, errors, saturation, queue lag, workflow outcomes.

### During execution

- [ ] Monitor P95/P99 and time series, not just final summaries.
- [ ] Watch memory, GC, threads, DB locks, connections, broker lag, DLQs.
- [ ] Check response semantics and workflows advancing to terminal states.
- [ ] Can trace affected workflow instances when errors appear.
- [ ] Monitor injector load and safety abort criteria.

### After running

- [ ] Reconcile no double charges, no oversells, no duplicate reservations.
- [ ] Count logical workflows accurately without double-counting retries/events.
- [ ] Wait for backlog drain and verify recovery of in-flight workflows.
- [ ] Confirm memory/connections/disk/queues return to stable baselines.
- [ ] Compare against baselines under matching conditions, noting extrapolation limits.
- [ ] Archive run ID, commit/config revisions, workload, metrics, conclusions, and action items.
- [ ] Assign owners for discovered bottlenecks and regressions.

## 26. Key Takeaways

A multi-service system "handling load well" must satisfy **three conditions simultaneously**:

1. **Fast with sufficient capacity:** keeps latency, throughput, and error rates within SLOs under the stated workload.
2. **Data-correct under contention:** zero oversells, double charges, lost updates, duplicate side effects, or invalid state transitions under concurrent execution.
3. **Stable and recoverable:** no resource leaks, no unbounded backlog growth, and when dependencies fail it continues or compensates to bring workflows to explicit outcomes.

Thus, a report stating only "10,000 RPS" never proves safety. You need realistic workload models, business invariants, cross-service measurement points, deliberate concurrency tests, cycle-appropriate soak tests, and post-run state reconciliation. The value of the test suite lies in showing the team **where limits sit, why, what failures can occur, and how to verify fixes truly protect users**.
