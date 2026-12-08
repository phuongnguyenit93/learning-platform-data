# Latency and Availability Budgets for Dependency Chains in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Distributed Systems Fundamentals.  
> **Goal:** Learn how to define time and reliability budgets for a multi-service user journey, allocate them across components, prevent cascading failures, and verify them with empirical measurements.

## 1. Why Must You Design End-to-End Budgets?

Microservices divide capabilities along business boundaries, while introducing additional network hops, RPCs, message brokers, caches, databases, reverse proxies, and failure points into a single journey. Fast individual services do not guarantee a fast multi-service request; strong per-service SLOs do not guarantee the user journey meets its SLO.

Example of a user confirming an order:

~~~text
Browser
  |
API Gateway
  |
Order Service
  |---------------------|
  |                     |
Pricing Service    Inventory Service
  |                     |
Pricing DB          Inventory DB
  |---------------------|
            |
      Payment Service
            |
     Payment Provider
            |
         Order DB
~~~

If Order must wait for Pricing, Inventory, and Payment before returning a valid response, those components form the **critical path**. Whenever one slows down or fails, users wait longer, receive errors, or encounter indeterminate states.

Two budgets govern this:

1. **Latency budget:** total time a journey may consume, divided across mandatory steps, network overhead, and reserves.
2. **Availability budget:** permissible error rate within a measurement window and the risk each dependency introduces to the end-to-end outcome.

Budgets become useful when they drive concrete implementation choices: timeouts, deadlines, retries, fallbacks, bulkheads, sync vs. async boundaries, SLIs/SLOs, alerts, and recovery procedures.

## 2. Distinguishing Easily Confused Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Latency** | Elapsed time from a defined start mark to end mark | Gateway handling takes 430 ms |
| **End-to-end latency** | Actual elapsed time across the entire measured journey | Browser sends request until usable result arrives |
| **Latency SLI** | Indicator measuring latency distribution | Fraction of requests under 500 ms |
| **Latency SLO** | Target on a latency SLI over an evaluation window | 99% of valid requests under 500 ms over 30 days |
| **Timeout** | Wait limit before a caller abandons an operation | Pricing call timeout 120 ms |
| **Deadline** | Final expiration timestamp for the overall task | Request has 210 ms left before expiring |
| **Availability SLI** | Fraction of requests succeeding per business contract | Requests returning valid status within deadline |
| **Availability SLO** | Internal target for availability SLI | 99.9% of valid checkout requests succeed |
| **Error budget** | Permissible SLO shortfall within the window | 0.1% of requests when SLO is 99.9% |
| **Critical path** | Path determining total completion duration | Slowest fork/join branch plus Payment |
| **Mandatory dependency** | Without it, the journey cannot complete per contract | Authorizing payment for a paid-order confirmation |
| **Optional dependency** | Without it, a valid response can still be returned | Product recommendations on a product detail page |

**A timeout is not a latency SLO.** A p99 SLO under 500 ms does not mean each child call can wait 500 ms. Three sequential calls each with a 500 ms timeout can exceed 1.5 seconds.

**HTTP success does not equal business success.** A late 200 response, corrupted data, duplicate payment capture, or returning `SUCCESS` while provider outcome is unknown may violate business SLIs. Define correctness, timeliness, and acceptable states explicitly.

## 3. Start From the User Journey and Define SLIs

Do not set blanket SLOs for an entire service before knowing which requests matter. For each journey, document:

- **Subject:** e.g., `checkout.confirm`, `search.products`, or `account.profile`.
- **Request scope:** valid/invalid, regions, customer tiers, versions, device types, internal vs. external traffic.
- **Measurement boundaries:** gateway receipt to response completion; if targeting browser UX, collect browser telemetry.
- **Success criteria:** which responses satisfy the contract? Are degraded responses acceptable?
- **SLO:** percentage, latency threshold, observation window, review cadence, and owner.
- **Execution paths:** cache hit/miss, new vs. returning users, sync/async dependencies.
- **Constraints:** business budget, data risk tolerance, and operational cost.

Example cart-view API specification:

~~~text
Latency SLO:
  99% of valid requests complete <= 400 ms over 30 days.

Availability SLO:
  99.9% of valid requests return accurate cart contents per contract.

Correctness requirement:
  Never mix another user's cart; never display stale checkout totals as authoritative.
~~~

These numbers are illustrative. Real systems pick thresholds from user experience needs, baselines, risks, and engineering capacity. Each journey's SLO map can differ: product recommendations, profile reads, and payment confirmation should not share identical thresholds blindly.

### Percentiles and Distributions

Averages hide tail latency. If 99 requests take 100 ms and 1 request takes 4 seconds, the mean is near 139 ms while some users suffer severe delays. Monitor p50/p95/p99, threshold-breach rates, histograms, and sample sizes.

Remember: **the p99 of total duration does not equal the sum of each service's p99**. Components correlate, have differing distributions, and often reflect different request populations. Use end-to-end traces and histograms as primary truth; component budgets are planning and diagnostic tools.

## 4. Mapping the Dependency Graph for One Specific Journey

Do not take every service in the architecture and sum latencies or multiply availabilities. A given request traverses only the components on its execution path.

Map out:

- Nodes: gateways, services, DBs, caches, brokers, providers, and local compute.
- Edges: synchronous calls, queued outcomes, shared data stores, deployment dependencies.
- Ordering: sequential, parallel, conditional, async.
- Criticality: must all results arrive, or are partial results valid?
- Conditions: cache misses, payment methods, new users, cross-region calls.
- Owners / failure domains: owning teams, databases, clusters, zones, regions, IAM, or shared upstreams.

Example:

~~~text
Gateway [25 ms]
     |
Order [40 ms]
     |
     |--------------------------|
     v                          v
Pricing [90 ms]            Inventory [110 ms]
     |--------------------------|
              JOIN
               |
         Payment [170 ms]
               |
            Response
~~~

If Pricing and Inventory are independent in data and logic, they can run in parallel. If Inventory requires Pricing's output for business rules, they must run sequentially. Never reorder execution in ways that break correctness just to shrink numbers on a diagram.

A single request can follow multiple paths: happy path, provider timeout, cache miss, throttled path, or failover. Identify hot paths and paths prone to tail latency.

## 5. Latency Budget Models

### 5.1. Sequential Chains

For sequential steps within a single execution:

\[
T_{\mathrm{total}} =
T_{\mathrm{ingress}} + \sum_i T_i + T_{\mathrm{network}} +
T_{\mathrm{response}}.
\]

This sums observed or budgeted times for **a single execution**, not a rule for adding p99s.

Suppose an end-to-end target of **500 ms**:

| Item | Illustrative Budget |
|---|---:|
| Gateway and ingress | 25 ms |
| Internal Order processing | 40 ms |
| Pricing | 90 ms |
| Inventory | 110 ms |
| Payment | 170 ms |
| Network, proxy, serialization | 35 ms |
| Variance reserve | 30 ms |
| **Sequential total** | **500 ms** |

This table is an allocation plan, not proof that p99 hits 500 ms. A GC pause, pool saturation, or network hiccup can push steps over budget. Reserves must never be used as "fake padding" for overly optimistic averages.

### 5.2. Chains with Parallel Calls

When Pricing and Inventory run concurrently and both are mandatory, the fork/join duration tracks the slower branch plus coordination overhead:

\[
T_{\mathrm{path}} \approx
T_{\mathrm{gateway}} + T_{\mathrm{order}} +
\max(T_{\mathrm{pricing}}, T_{\mathrm{inventory}}) +
T_{\mathrm{payment}} + T_{\mathrm{overhead}} + T_{\mathrm{reserve}}.
\]

Using the example table:

\[
25 + 40 + \max(90,110) +170+35+30 = 410\text{ ms}.
\]

Compared to 500 ms sequential, this frees roughly **90 ms** of headroom. However, parallel execution increases concurrency, connections, and contention. Claim that headroom only after load testing and verifying whether the two branches share underlying infrastructure.

### 5.3. Asynchronous Components

If sending confirmation emails need not finish before responding, offload it to a queue. Email latency leaves the HTTP response's critical path, though you must still track **business completion latency** and message durability. Never move payment confirmation to async and call a `"PENDING"` response `"payment succeeded"` if the contract requires final confirmation.

### 5.4. Practical Budget Allocation Steps

1. Measure end-to-end latency per journey/route under representative load.
2. Capture traces on slow paths; separate CPU work, pool waits, queues, TLS, network, DB, and upstream delays.
3. Identify components on the critical path and inspect their latency distributions.
4. Keep an intentional reserve; never allocate 100% of the target to averages.
5. Define end-to-end deadlines and per-dependency maximum timeout caps.
6. Validate under high load, partial failures, and infrastructure faults.
7. Re-measure after major traffic, logic, or dependency changes.

### 5.5. A Conservative Probabilistic Bound

For a sequential path with components \(T_i\), if thresholds \(b_i\) are chosen such that:

\[
P(T_i>b_i)\leq \epsilon_i
\quad\text{and}\quad
\sum_i\epsilon_i\leq\epsilon,
\]

then by the union bound:

\[
P\left(\sum_i T_i>\sum_i b_i\right)
\leq \sum_i P(T_i>b_i)\leq\epsilon.
\]

This approach **requires no independence assumptions**, though it can be conservative. It holds only when all additive terms on the path, including overhead, are modeled. Fork/join structures require analyzing the max branch. In all cases, empirically measured end-to-end percentiles remain the definitive SLO validation.

## 6. End-to-End Deadlines and Per-Call Timeouts

A deadline represents the **remaining time budget for the task**, shrinking at every step. Each call timeout must be smaller than the remaining deadline, leaving time for subsequent work.

For example, Order has only 180 ms left before deadline yet calls Payment with a 500 ms timeout. The client may already have abandoned the request while Payment holds connections/threads and executes side effects. Under heavy load, held resources accumulate and trigger cascading failures.

An allocation policy:

~~~text
remaining = deadline - elapsed

available_for_call = remaining
                   - followup_required_time
                   - safety_margin

call_timeout = min(available_for_call, configured_dependency_cap)

if call_timeout <= 0:
    fail_fast_or_valid_fallback()
~~~

**Implementation notes:**

- Connect timeout, read timeout, idle timeout, and overall request deadline are distinct concepts. Read timeouts that reset on each received chunk can let total duration exceed expectations.
- When a call is cancelled, never assume downstream work stopped or rolled back side effects.
- Use a monotonic clock to measure elapsed time within a process. Never transmit `System.nanoTime` values from host A to host B for direct comparison.
- Propagate **remaining budget** via internal HTTP/RPC metadata or native RPC deadline mechanisms, bounded by local maximum policies.
- Never let untrusted external callers impose unbounded deadlines via unchecked headers.
- Deadlines must account for connection acquisition, pool wait, retries, backoff, and serialization.

Suppose an incoming request has a 500 ms deadline. Upon reaching Order, 70 ms has elapsed, leaving 430 ms. If 40 ms is needed after Payment and 30 ms is reserved:

~~~text
remaining:           430 ms
future local work:    40 ms
safety reserve:       30 ms
available for call:  360 ms
Payment hard cap:    180 ms

actual call timeout: min(360, 180) = 180 ms
~~~

Never raise the hard cap from 180 to 360 simply because budget remains; 180 may have been chosen from latency baselines or provider-protection limits.

## 7. Retries Consume Both Time and Resources

Retries can recover from transient errors while adding requests, backoff delays, and latency. For `n` attempts and backoff intervals:

\[
T_{\mathrm{retry\ sequence}} =
\sum_{i=1}^{n} T_{\mathrm{attempt},i} + \sum_j T_{\mathrm{backoff},j}.
\]

This sequence must fit **inside the overall task deadline**. With 120 ms remaining and a typical attempt taking 100 ms, launching another 100 ms retry cannot meet the deadline and piles load onto a weakened upstream.

### Multi-Layer Retry Amplification

If Gateway, Service A, and Service B each permit up to **3 attempts** for one logical operation, worst-case execution generates **3 × 3 × 3 = 27** calls to the leaf dependency. This is retry amplification.

Essential rules:

- Retry only errors classified by contract as recoverable; never blindly retry all 4xx, all timeouts, or business rejections.
- Designate a primary retry-owning layer, cap total attempts, and enforce retry budgets or rate limits.
- Use exponential backoff with jitter to avoid synchronized retry waves.
- Each attempt must compute from **remaining deadline** and reserves rather than resetting a full timeout.
- For side effects, require stable idempotency keys, deduplication, or outcome lookup APIs.
- Instrument attempt counts, retry reasons, backoff waits, outcomes, and retry traffic overhead.

### Retry Budget Example

Inventory has 170 ms total budget remaining, a 70 ms per-attempt cap, at least 20 ms backoff, and 20 ms reserved for downstream work. Attempt 1 times out at 70 ms → 100 ms left; subtract 20 ms backoff and 20 ms reserve → attempt 2 gets at most 60 ms. If 60 ms is too short for a meaningful completion, skip the retry rather than wasting load on a doomed call.

**A Payment command timeout does not prove payment did not happen.** The provider may have processed successfully while the response was lost. Use idempotency, status lookup, and reconciliation before deciding how to retry mutating writes.

## 8. Chain Availability Models

For a journey requiring **all** `n` components assuming **independent** availability:

\[
A_{\mathrm{chain}} = \prod_{i=1}^{n} A_i.
\]

Suppose four mandatory dependencies each have 99.9% independent availability:

\[
A_{\mathrm{chain}} = 0.999^4 \approx 0.996006 = 99.6006\%.
\]

Even with every component at 99.9%, the full chain reaches only ~99.60% under that model. Converted over 30 days, ~0.3994% unavailability equals **172.5 minutes**. This is a mathematical illustration, not a real-world downtime forecast.

### Deriving Requirements for Each Dependency

If `n` independent dependencies share availability \(a\), and the end-to-end target is \(A_{\mathrm{target}}\):

\[
a \geq A_{\mathrm{target}}^{1/n}.
\]

For a 99.9% end-to-end SLO across four mandatory dependencies, each needs roughly **99.975%** in an ideal model. Real operations must also include gateways, networks, failure domains, load distributions, and SLI measurement semantics.

### When Dependencies Are Correlated

In microservices, services frequently share databases, DNS, cloud regions, IAM, load balancers, service meshes, or deployment configs. Correlated failures break independence assumptions.

For two components:

\[
P(A\cap B) = P(A)\times P(B\mid A).
\]

Without knowing conditional failure probabilities, you cannot safely multiply service SLAs. Shared outages can knock out multiple components simultaneously; end-to-end probability must be **measured from actual journeys**, alongside auditing shared failure domains.

### AND, OR, and Fallback Dependencies

- **AND:** all required. Any failure fails the journey; under independence, availability multiplies.
- **OR:** any single independent path suffices. For truly independent paths, availability is \(1-\prod_i(1-A_i)\).
- **Optional dependency:** Recommendations fail yet the page renders core info accurately; count the page request as successful while tracking recommendation quality separately.
- **Invalid fallback:** using an expired cached price to finalize checkout when exact pricing is mandated. Never inflate availability metrics with wrong results.

Vendor SLAs, service SLOs, and journey SLOs often use different denominators, windows, or success definitions. Never combine them without checking definitions.

## 9. Error Budgets and Burn Rate

For a 99.9% availability SLO over 30 days:

\[
\text{Allowed error fraction}=1-0.999=0.001=0.1\%.
\]

With 10 million valid requests in the period, the budget is **10,000 failed requests**. For time-based availability, 0.1% of 30 days equals **43.2 minutes**. Never convert between request-based and time-based budgets directly when hourly traffic fluctuates sharply.

**Burn rate** measures budget consumption relative to the permitted error rate. If the SLO permits 0.1% errors yet a window experiences 0.5% errors, burn rate is **5×**. Multi-window alerts catch both sudden spikes and slow sustained degradation. Error budgets balance feature velocity and reliability: rapid burn calls for fixing root causes, pausing risky rollouts, or adding capacity.

Do not optimize to "spend all" of an error budget. Budgets exist to guide evidence-based engineering decisions.

## 10. Fan-Out and Tail Latency

When a request concurrently fans out to `n` shards and **needs all of them**, completion tracks the slowest shard. The probability that "at least one shard is slow/failing" grows with branch count.

If each independent shard meets its deadline with 99% probability, all 20 shards meet it with probability:

\[
0.99^{20}\approx81.79\%.
\]

If each shard has 99.9% availability and all 20 are mandatory, joint availability under independence is:

\[
0.999^{20}\approx98.02\%.
\]

This is an illustrative model, not a substitute for measuring real fan-outs. Shards often share brokers, databases, networks, and load spikes.

Risk-reduction techniques:

1. Batch or consolidate operations to reduce hot-path calls.
2. Use caches/read models where consistency allows.
3. Permit partial results when business rules allow, with clear missing-data indicators.
4. Cap fan-out concurrency; avoid unbounded child requests.
5. Enforce deadlines on both the fork/join and individual branches, discarding expired results.
6. Consider controlled hedged reads where safe and proven to reduce tail latency more than their extra load cost.
7. Monitor slowest branch latency, failed branch counts, partial-result rates, and downstream load.

When one branch fails, retrying all 20 branches amplifies load heavily. Scope retries narrowly and conditionally.

## 11. Mechanisms to Prevent Cascading Failures

### Timeout

Timeouts bound waiting, yet must match latency distributions, SLOs, and deadlines. Too short causes false timeouts and retry storms; too long pins threads/connections and blows end-to-end deadlines.

### Circuit Breaker

When a dependency fails frequently or slows severely, breakers temporarily halt calls, fail fast, or trigger fallbacks. They need clear windows, thresholds, half-open probing, and telemetry. For mandatory dependencies, failing fast is still a business failure; the breaker's value is protecting local resources and limiting chain reactions.

### Bulkhead

Isolate or cap concurrency per dependency so one slow provider cannot exhaust all connection pools, threads, or queues. A low-CPU app can still go completely down if every connection hangs on one wedged API.

### Backpressure and Load Shedding

When intake rate exceeds capacity, bound queues, propagate backpressure, or shed load deliberately rather than queuing unboundedly until every request times out. Requests whose deadlines already expired in the queue should be dropped before wasting compute.

### Cache

Caches cut latency and synchronous calls. Define TTLs, invalidation, stampede protection, staleness tolerance, and authorization. Stale-while-revalidate fits select read paths, never default payment or balance mutations.

### Failover

Backup paths work only with sufficient capacity, consistent data, and truly separate failure domains. Two replicas in the same zone sharing one DB provide zero isolation when that DB or zone fails. Failover itself takes time and requires budget inside deadlines.

## 12. Queueing, Pool Waits, and Latency Under Load

A service with 20 ms pure processing time waiting 300 ms for a connection pool exceeds 300 ms latency. As load nears saturation, queue waits grow non-linearly and p99 degrades without any code changes.

In steady state, Little's Law states:

\[
L=\lambda W,
\]

where \(L\) is average in-flight work, \(\lambda\) is average throughput, and \(W\) is average time in the system. For example, 200 req/s at 0.25 s average latency corresponds to roughly **50 concurrent requests** on average under steady assumptions.

This law alone cannot predict p99 or burst sizing. Always measure:

- Queue wait and queue depth at ingress, executors, and brokers.
- Connection acquisition, connect, TLS, server processing, serialization, and transfer times.
- In-flight requests, active/waiting pool connections, and retry concurrency.
- CPU, memory, GC, lock contention, and I/O saturation.
- Cache hit ratios, resource limits, and autoscaling lag.
- Slowest-branch latency during fan-out load ramps.

Never merely raise timeouts to mask a saturated pool. If 250 ms goes to pool waits and 30 ms to the database, shaving 5 ms off an SQL query misses the root bottleneck.

## 13. Sync, Async, and Consistency Boundaries

| Communication Pattern | Latency | Availability and Trade-Offs |
|---|---|---|
| Synchronous HTTP/gRPC | Caller waits; sits on critical path | Dependency may become a hard prerequisite for the request |
| Durable queue / events | API can return `ACCEPTED`/`PENDING` early | Needs idempotency, lag SLOs, retries, DLQ/reconciliation |
| Cache / read model | Eliminates synchronous read RPCs | Data may lag; requires freshness contracts |
| Materialized view | Fast reads | Update pipeline can lag or fail |
| Failover replica | Backup serving path | Needs independent failure domain and consistency controls |
| Fire-and-forget without confirmation | Fast return, zero guarantee work was received | Risks silent work loss; unfit for required side effects |

Distinguish **request acceptance latency** from **business completion latency**. Accepting an order in 120 ms with `PENDING` while payment finishes in 3 seconds cannot be advertised as "payment completes in 120 ms". Define separate SLOs for intake, completion, queue age, failure outcomes, and reconciliation.

Never downgrade a mandatory dependency to optional merely by ignoring its response if doing so breaks business correctness.

## 14. Indeterminate States When Requests Time Out

For operations with side effects, outcomes fall into three states:

1. **`CONFIRMED_SUCCESS`:** transaction definitively succeeded.
2. **`CONFIRMED_FAILURE`:** transaction definitively did not execute per contract.
3. **`UNKNOWN`/`PENDING`:** response lost or timed out, so whether the side effect occurred is unknown.

Example:

~~~text
POST /payments
Idempotency-Key: order-48392-attempt-1

Request reaches provider, payment is captured.
Response is lost on the network.
Caller times out.
~~~

The caller must never treat timeout as `PAYMENT_FAILED` and immediately create a separate payment. Systems need stable idempotency keys, status-query APIs, reconciliation, business-operation-ID logging, conditional retries, and user-facing state updates.

**Availability measured by fast wrong answers is fake availability.** Never use fallbacks to mask indeterminate outcomes on money, bookings, inventory, or critical side effects without an explicit business contract.

## 15. Java Example: Computing Remaining Deadline In-Process

The snippet below tracks time budgets within **a single Java process**, decoupled from specific HTTP clients or frameworks.

~~~java
import java.time.Duration;

public final class RequestDeadline {
    private final long startedAtNanos;
    private final long totalBudgetNanos;

    public RequestDeadline(Duration totalBudget) {
        if (totalBudget.isZero() || totalBudget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        this.startedAtNanos = System.nanoTime();
        this.totalBudgetNanos = totalBudget.toNanos();
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedAtNanos;
        long available = Math.max(0L, totalBudgetNanos - elapsed);
        return Duration.ofNanos(available);
    }

    public Duration budgetForCall(Duration configuredCap,
                                  Duration requiredAfterCall,
                                  Duration safety) {
        Duration available = remaining()
                .minus(requiredAfterCall)
                .minus(safety);
        if (available.isZero() || available.isNegative()) {
            throw new IllegalStateException("Deadline exhausted");
        }
        return available.compareTo(configuredCap) < 0
                ? available
                : configuredCap;
    }
}
~~~

Usage:

~~~java
RequestDeadline deadline =
        new RequestDeadline(Duration.ofMillis(500));

Duration paymentCallBudget = deadline.budgetForCall(
        Duration.ofMillis(180), // Payment configured hard cap
        Duration.ofMillis(40),  // Required local work after call
        Duration.ofMillis(30)   // Safety reserve
);

PaymentResult result =
        paymentClient.authorize(command, paymentCallBudget);
~~~

**Example limitations:**

- Constructing a `Duration` does not enforce timeouts; HTTP/RPC clients must enforce deadlines at connect, request, and cancel layers.
- `System.nanoTime` measures elapsed time within one process, not an absolute timestamp transferable across machines.
- Does not by itself solve cancellation, retries, queue waits, idempotency, or unknown outcomes.
- Production abstractions need trace/correlation IDs, error classification, and endpoint-level configuration caps.
- Downstream servers receiving a request must honor propagated remaining budgets rather than granting a fresh 500 ms.

### Pseudocode for Remaining-Budget Retries

~~~text
for attempt in 1..MAX_ATTEMPTS:
    remaining = deadline.remaining()
    allowed = min(perAttemptCap, remaining - followupReserve)

    if allowed <= 0:
        return DEADLINE_EXCEEDED

    result = dependency.call(timeout=allowed,
                             idempotencyKey=stableKey)

    if result.success:
        return result
    if not isRetryable(result):
        return result

    backoff = jitteredBackoff(attempt)
    if deadline.remaining() <= backoff + followupReserve:
        return RETRY_BUDGET_EXHAUSTED

    sleep(backoff)
~~~

Retries only make sense when the operation is safe to repeat and the next attempt can plausibly finish before the deadline. On Payment timeouts, query status instead of retrying blindly.

## 16. Observing Budgets via Metrics and Tracing

A CPU dashboard will not tell you where time budgets are spent. Connect request flows across services, pools, databases, brokers, and upstreams.

| Metric or Signal | Meaning |
|---|---|
| End-to-end duration histogram | Measures latency SLI and p95/p99 |
| Request success/error fraction | Measures contractual availability SLI |
| Downstream call duration | Identifies dependencies consuming budget |
| Timeouts, cancellations, deadline exceeded | Detects calls breaching limits |
| Retry attempts, backoff, outcomes | Controls retry amplification |
| In-flight requests, queue depth/wait | Detects overload or saturation |
| Connection pool wait | Distinguishes resource waits from downstream latency |
| Circuit breaker open/half-open | Identifies fail-fast and recovery phases |
| Cache hit/miss | Segments differing execution paths |
| Fan-out slowest branch | Reveals the branch dominating critical path |
| Partial/degraded responses | Separates full success from degraded results |
| Message queue lag, oldest age | Measures business completion latency |

Traces with spans for gateway, service calls, pool waits, DB queries, brokers, and upstreams pinpoint the critical path. Example:

~~~text
checkout.request                  484 ms
  gateway.auth                     24 ms
  order.logic                      39 ms
  pricing.rpc                      72 ms  (parallel)
  inventory.rpc                   155 ms  (parallel, critical)
      pool.wait                    98 ms
      db.query                     30 ms
  payment.rpc                     181 ms
  response.write                   19 ms
~~~

If Inventory takes 155 ms while actual DB work is 30 ms and pool wait is 98 ms, the culprit is contention or pool saturation. Raising the DB query timeout will not fix that bottleneck.

Sample traces appropriately to manage overhead and sensitive data. Never extrapolate exact error rates or p99 from biased trace samples; SLIs require reliable metrics and denominators.

## 17. End-to-End Design Scenario: 500 ms Checkout

Suppose checkout targets **p99 <= 500 ms** and **99.9%** availability SLO. Two options:

### Option A: Sequential

~~~text
Gateway 25
Order 40
Pricing 90
Inventory 110
Payment 170
Network + serialization 35
Reserve 30
----------------------------
Total budget 500 ms
~~~

This consumes the entire planned budget outside reserve. If any dependency needs a retry or hits pool wait, missing the deadline becomes likely.

### Option B: Pricing and Inventory in Parallel

~~~text
Gateway 25
Order 40
max(Pricing 90, Inventory 110) = 110
Payment 170
Network + serialization 35
Reserve 30
----------------------------
Critical path budget 410 ms
~~~

Budgeting yields 90 ms of margin under 500 ms. However, each step's figures must be measured under the exact same load context, and shared DB contention under higher concurrency must be verified.

### Availability Analysis

With four mandatory components at 99.9% assuming independence, the path reaches only ~99.6006%. Thus "every service achieves 99.9%" does not ensure checkout achieves 99.9%.

Improvements include reducing mandatory dependencies, hardening critical components, adding valid caches/fallbacks, creating truly independent failovers, or moving steps async under an explicit contract. Every change must be verified via end-to-end SLIs.

### Decision on Payment Timeout

If Payment receives the command and loses the response, the system returns `PENDING`/`UNKNOWN` per contract and uses a stable operation ID for lookup and reconciliation. Never assert `FAILED` when uncertain, and never count `PENDING` as payment succeeded. Separate user-facing interim status from final transaction state.

## 18. Testing Under Load and Partial Failures

**Baseline:** measure p50/p95/p99, throughput, error rates, queues, pools, retries, cache hits, and resource utilization under representative load. Record versions, configs, request types, and timestamps for fair comparisons.

**Slow dependency:** inject controlled latency into one dependency in staging. Observe deadline propagation, orphaned work continuing after clients give up, retry traffic, circuit breakers, and cross-endpoint blast radius.

**Totally unavailable dependency:** simulate outage; test mandatory/optional classification, valid fallbacks, fail-fast latency, recovery behavior, and error budget burn.

**Pool saturation:** ramp load to observe pool waits, max in-flight counts, and whether saturation spills over to other services. Enforce concurrency limits and load shedding before queues grow unbounded.

**Fan-out:** increase branch/shard counts, measure slowest branch and partial-result rates, and verify whether one slow shard breaks SLOs.

**Timeout with side effects:** simulate a provider committing payment while dropping the response. Verify idempotency, `PENDING` states, status lookups, and reconciliation.

**Failover:** simulate zone/replica loss safely; verify backup capacity, data consistency policy, and failover duration stay within budget.

Experiments need hypotheses, blast-radius controls, abort criteria, telemetry, and SLO pass/fail checks. You do not have to break production to learn your design's limits.

## 19. Common Mistakes When Building Budgets

1. **Summing per-step p99s to get end-to-end p99.** Percentiles are non-additive; measure end-to-end.
2. **Setting every timeout equal to the outer deadline.** Call chains can overrun the target multiple times over.
3. **Letting every layer retry independently.** One request explodes into exponential calls.
4. **Retrying mutating writes after timeouts without idempotency.** Causes duplicate transactions.
5. **Multiplying SLAs of every service in the system.** Only mandatory dependencies along the journey enter the model under valid probability assumptions.
6. **Assuming replicas are always independent.** Shared regions/DBs/IAM still fail together.
7. **Counting only HTTP 200.** Late responses or wrong business results still violate contracts.
8. **Queuing Payment and calling `ACCEPTED` a completed payment.** Track business completion separately.
9. **Measuring only CPU while ignoring pool waits.** Resource wait times frequently dominate tail latency.
10. **Omitting reserves.** Tiny variance immediately breaks SLOs.
11. **Failing to separate optional from mandatory dependencies.** Auxiliary services unnecessarily break core workflows.
12. **Having only per-service SLOs.** Users experience journeys, not architecture boxes.
13. **Ignoring regional/hourly traffic spikes.** A brief outage at peak volume burns huge error budgets.
14. **Skipping recovery drills.** Untested failovers and rollbacks are mere hypotheses.

## 20. Applicable Budget Document Template

| Field | What to Specify |
|---|---|
| Journey/endpoint | `checkout.confirm` |
| Product owner / tech owner | Business and engineering decision owners |
| Latency SLO | Percentile, threshold, window, request scope |
| Availability SLO | Success definition and error budget |
| Critical path | Conditional dependency map |
| Time breakdown | Per-step budgets, overhead, reserve |
| Deadlines/timeouts | Propagation, per-call caps, cancellation |
| Retries | Owning layer, attempts, backoff, idempotency |
| Mandatory dependencies | Services whose outcomes are required |
| Optional dependencies | Acceptable fallbacks and degraded outputs |
| Failure domains | Shared DBs, regions, providers, IAM |
| Baseline | SLI histograms, traces, errors, queue/pool waits |
| Open risks | Root cause, owner, target mitigation date |
| Review date | Post-pilot, after major traffic or dependency shifts |

Short example:

~~~text
Journey: checkout.confirm
SLO latency: 99% <= 500 ms
SLO availability: 99.9% valid requests succeed
Critical path:
  Gateway 25 ms
  Order 40 ms
  Parallel Pricing 90 ms / Inventory 110 ms -> max 110 ms
  Payment 170 ms
  Network overhead 35 ms
  Reserve 30 ms
Budgeted path: 410 ms

Verification:
  End-to-end histogram
  Downstream traces and retry rate
  Circuit state and pool wait
  Business correctness and Payment unknown-state rate
~~~

Use versioned ADRs or design docs so timeout and retry tweaks do not drift arbitrarily across repositories.

## 21. Self-Check Exercise

**Problem:** An aggregation API has a 300 ms deadline. Gateway takes 20 ms; initial logic 30 ms; post-fork/join work 25 ms; network overhead 15 ms; reserve 30 ms. The API calls A and B in parallel, both mandatory. A is budgeted 80 ms; B is budgeted 120 ms. Both A and B have 99.95% availability, assumed independent; ignore failures of other components for now.

**Question 1: How much time remains for the fan-out?**

\[
300 - 20 - 30 - 25 - 15 - 30 = 180\text{ ms}.
\]

Since both run in parallel, budgeted time is `max(80,120)=120 ms`, leaving 60 ms headroom inside the fan-out budget. If run sequentially, total is 200 ms, exceeding the budget by 20 ms. These are estimates and must be measured under real load.

**Question 2: What is the journey's availability?**

\[
A = 0.9995^2 = 0.99900025 \approx 99.900025\%.
\]

The path barely clears 99.9% even in an ideal model before factoring in gateway, aggregation, network, and correlated failures. Measure actual end-to-end SLIs before declaring the target met.

**Question 3: B times out at 150 ms?**

Because B is mandatory, you must not return full success without B. Fail fast and return a contract-compliant error rather than waiting all the way to 300 ms once success is impossible. If Product accepts B as optional, return a partial result clearly disclosing what is missing.

**Question 4: A and B share the same database?**

Independent availability no longer holds reliably. Parallel calls can spike pool waits and lock contention. Load-test, audit shared failure domains, and consider consolidating dependencies or tuning concurrency.

**Question 5: B has side effects and times out after processing?**

Use idempotency keys and status-verification workflows; never blindly retry mutating calls without verified duplicate protection.

## 22. Pre-Production Architecture Checklist

### Latency

- [ ] Latency SLOs clearly specify included requests, measurement boundaries, and window.
- [ ] Baseline end-to-end p50/p95/p99 and breach rates exist.
- [ ] Critical path is mapped, separating sequential, parallel, conditional, and async work.
- [ ] Budgets include pool waits, network, serialization, overhead, and reserves.
- [ ] End-to-end deadline enforced; downstreams do not reset budgets.
- [ ] Client timeouts are properly configured; cancellation and expirations handled.
- [ ] Retries are bounded, use backoff/jitter, and respect deadlines.
- [ ] Cache misses, fan-outs, high load, and slow dependencies tested.

### Availability

- [ ] Success SLIs reflect business contracts, not just HTTP status codes.
- [ ] Mandatory vs. optional dependencies and fallbacks classified.
- [ ] Failure domain inventory compiled, identifying correlated risks.
- [ ] Error budgets and burn-rate alerts configured.
- [ ] Side effects covered by idempotency/status lookup/reconciliation on timeout.
- [ ] Bulkheads, circuit breakers, and load limits applied where suitable.
- [ ] Failovers tested for capacity, consistency, and recovery duration.
- [ ] Every critical dependency has an owner and runbook.

### Decision Making

- [ ] Traces/metrics cover latency, timeouts, retries, and pool waits.
- [ ] Never estimate end-to-end percentiles by summing per-service p99s.
- [ ] Never estimate real availability solely by multiplying vendor SLAs.
- [ ] Correctness verified across retries, timeouts, and partial failures.
- [ ] Product signed off on permitted degraded states.
- [ ] Budgets treated as design hypotheses and re-measured after changes.

## 23. Practical Conclusion

A latency budget bounds the **critical path** and is enforced through deadlines, timeouts, capacity sizing, retry policies, and observability. An availability budget bounds errors on the **user journey**, shaped by mandatory dependency counts, fan-outs, failure correlations, and valid fallback behavior.

Rather than inflating timeouts or adding retries across the board, remove synchronous dependencies where possible, classify mandatory work accurately, allocate budgets from measured telemetry, isolate resources, and handle indeterminate states explicitly. Formulas build intuition; end-to-end SLIs, traces, load tests, and controlled fault injection prove the design actually meets its targets.
