# Evaluating Blast Radius After Each Isolation Measure

An isolation measure is valuable only when it bounds the scope an incident can affect. Adding a timeout, circuit breaker, bulkhead, queue, or separate process does not automatically prove the system is safer. A measure may block one propagation path while leaving another open through a shared thread pool, database, cache, event consumer, or business state. Therefore, after every change, re-evaluate the **blast radius**: when a dependency or component fails, which requests, users, tenants, features, data, and resources can still be impacted?

In loose coupling design, the goal is limiting inter-component coupling and keeping faults confined inside intended boundaries. Evaluating blast radius means comparing before-and-after states around a measure, checking remaining dependency paths, verifying via fault injection, and tracking operational metrics. Looking only at a passing unit test or an opened circuit breaker can miss impacts on data, load, user experience, or other features.

This lesson presents how to map failure propagation, define units of impact, choose metrics, evaluate isolation measures, and spot trade-offs. You will learn how to turn claims like "faults are isolated" into evidenced conclusions with clear bounds.

After this lesson, you will be able to:

- Define blast radius across requests, features, tenants, resources, data, and deployment scope.
- Build dependency/failure graphs and locate both direct and indirect propagation paths.
- Establish baselines before applying timeouts, bulkheads, circuit breakers, queues, or process isolation.
- Evaluate post-measure blast radius using tests, traces, metrics, and fault injection.
- Spot shared resources or side effects that still bridge failure boundaries.
- Document residual risks, trade-offs, and acceptance criteria after every change.

## 1. What Is Blast Radius?

Blast radius is the scope of systems, data, or users impacted when a component fails. It is not merely the number of services throwing errors. One dependency might cause only one API to return errors while simultaneously exhausting the connection pool, forcing unrelated APIs to time out as well. A queue might keep requests off synchronous worker threads while increasing latency and backlog for every tenant sharing that queue.

To evaluate thoroughly, examine multiple dimensions:

| Impact dimension | Question to answer | Example |
|---|---|---|
| Request/operation | Which request types fail or slow down? | `checkout` and `view-recommendations` |
| Feature | Which features degrade or halt? | Product suggestions stop; payments keep running |
| User/tenant | Is one tenant or all tenants affected? | A high-volume tenant consumes the whole quota |
| Resource | Which pool, thread, connection, CPU, or queue saturates? | Recommendation occupies the shared thread pool |
| Data/state | Are there partial side effects, duplicates, or unknown states? | Reservation created before response timed out |
| Time | How long does impact last and how long does recovery take? | Circuit stays open long after dependency recovers |
| Deployment scope | One instance, one zone, or the entire system? | One zone fails and shifts traffic onto remaining zones |

An isolation measure can improve one dimension while worsening another. For instance, queues reduce requests holding threads yet may keep backlogs lingering longer; bulkheads cap concurrent calls yet increase fast rejections. Evaluations must state which dimensions improved and which shifted.

## 2. Define the Unit of Impact Before Measuring

Before inspecting metrics, identify the unit the system needs to protect. It may be:

- A request or a business transaction.
- A feature category, such as recommendation or export.
- A tenant, customer, or user tier.
- A dependency, such as payment provider or inventory service.
- A resource pool, worker group, or queue.
- An instance, availability zone, or region.
- A dataset or aggregate with its own invariants.

The unit of impact must match the isolation goal. If the goal is preventing one tenant from degrading another, measuring system-wide error rates is not enough; split metrics by tenant or quota class. If the goal is keeping recommendation from affecting checkout, measure latency and errors for both flows separately while recommendation is slowed down.

Never rely on one aggregate figure like "99.9% of requests succeeded" to claim all boundaries are protected. Aggregate percentages can hide a small yet critical feature failing 100% of the time.

## 3. Drawing Dependency Graphs and Failure Graphs

A dependency graph shows which component calls or uses which other component. A failure graph adds the question: when a node or edge fails, which resources and states can be impacted next?

Example before isolation:

```mermaid
flowchart TD
    API[API instance] --> Checkout[Checkout handler]
    API --> Recommend[Recommendation handler]
    Checkout --> SharedPool[Shared HTTP thread pool]
    Recommend --> SharedPool
    SharedPool --> Reco[Recommendation provider]
    SharedPool --> Pay[Payment provider]
    Checkout --> DB[(Orders database)]
```

If the recommendation provider hangs and both flows share the pool, checkout cannot get workers even though the payment provider is healthy. The failure path does not stop at the recommendation call; it travels through the shared resource.

After splitting pools:

```mermaid
flowchart TD
    API[API instance] --> Checkout[Checkout handler]
    API --> Recommend[Recommendation handler]
    Checkout --> PayPool[Payment pool]
    Recommend --> RecoPool[Recommendation pool]
    PayPool --> Pay[Payment provider]
    RecoPool --> Reco[Recommendation provider]
    Checkout --> DB[(Orders database)]
```

The shared worker contention path has been split. Still, inspect whether CPU, memory, database connections, event loops, or ingress gateways remain shared enough for one workload to starve another.

When drawing graphs, include:

- Synchronous and asynchronous calls.
- Resources shared across flows.
- Shared state/caches/databases/topics.
- Retries, callbacks, and background workers.
- Side effects that can occur before the caller receives a response.
- Fallback or reconciliation paths when outcomes are unknown.

## 4. Establishing a Baseline Before Applying Measures

You cannot prove blast radius shrank without knowing the pre-change state. Collect baselines under normal operation and during a repeatable failure scenario.

Useful baseline data includes:

- Request rate, p50/p95/p99 latency, and error rate per feature.
- Waiting requests, active workers, and rejected requests.
- Thread/connection pool utilization, queue depth, and permit wait times.
- Retry counts, timeout counts, circuit states, and fallback counts.
- Database connections, lock waits, CPU, memory, and network saturation.
- Number of affected tenants or users.
- Count of succeeded, failed, and unknown-outcome side effects.
- Time from dependency failure to full feature recovery.

Tie baselines to a concrete failure scenario. For example: "Recommendation provider responds slower than deadline for 5 minutes at load X; observe checkout p95, error rate, payment pool utilization, and count of tenants experiencing checkout failures." Clear scenarios make before/after comparisons fair.

## 5. Defining Expected Blast Radius

Before implementing a measure, write down the intended outcome. Example:

> When the recommendation provider is unresponsive, recommendation requests may time out or fall back. Checkout flows independent of recommendation must remain within SLO; the payment pool and database connections must not be exhausted by recommendation. Unprocessed recommendation events may be retried within limits once the provider recovers.

This statement specifies:

- Failure source: recommendation provider.
- Allowed impact: recommendation feature degrades.
- Protected functions: checkout/payment.
- Protected resources: payment pool and database capacity.
- Recovery expectation: bounded backlog retries.
- Residual risk: recommendation results may be missing or stale during outage.

Without declaring which features may degrade, it is hard to judge whether a measure succeeded. Also define safe behavior: some actions may fall back, whereas payment or inventory must never report success without confirmation.

## 6. Evaluating After Adding Timeouts and Deadlines

Timeouts bound how long callers wait on a dependency. They reduce indefinitely held requests, yet do not automatically cap concurrency or guarantee the server cancelled its work.

After adding timeouts, verify:

- Requests finish within the published deadline.
- Callers release workers, connections, and permits on timeout.
- Cancellation propagates to dependencies where clients support it.
- Can dependencies still execute side effects after the caller times out?
- Do retries increase total load and expand blast radius?
- Can late results overwrite state or cause duplicate side effects?
- Do other flows still share resources held during the timeout window?

For instance, a client times out at 800 ms while the server takes 4 seconds to process. The caller frees its thread, yet the server keeps spending CPU and connections. If every timeout retries immediately, actual server load climbs. Thus timeouts must be evaluated alongside cancellation, retry budgets, idempotency, and concurrency limits.

## 7. Evaluating After Adding Bulkheads

Bulkheads limit resources or concurrency for a dependency/workload so trouble in one group does not exhaust capacity for another.

After adding bulkheads, do not stop at checking that a semaphore or separate pool exists. Verify:

- Active calls never exceed the configured cap.
- At full capacity, requests reject or wait per explicit policy.
- Another workload with its own pool/permits keeps processing requests.
- Permits return after success, exceptions, timeouts, and cancellation.
- Per-group queues are bounded and do not hold infinite backlogs.
- Shared downstream resources (DB, CPU, network) are not exhausted by the failing workload.
- Metrics expose saturation and rejections for each bulkhead.

Simple Java example:

```java
final class IsolatedRecommendationClient {
    private final Semaphore permits = new Semaphore(12);
    private final RecommendationGateway gateway;

    IsolatedRecommendationClient(RecommendationGateway gateway) {
        this.gateway = gateway;
    }

    RecommendationResult recommend(Request request) {
        if (!permits.tryAcquire()) {
            throw new RecommendationCapacityExceededException();
        }
        try {
            return gateway.recommend(request);
        } finally {
            permits.release();
        }
    }
}
```

Tests should hold initial calls running to occupy permits, confirm excess calls reject, then invoke another feature and confirm it works. Also confirm permits return when the gateway throws. In real apps, pair with timeouts so calls do not hold permits indefinitely.

## 8. Evaluating After Adding Circuit Breakers

Circuit breakers stop callers from calling a dependency once errors pass a threshold. They typically use closed, open, and half-open states. Breakers can cut load on failing dependencies and help callers fail faster.

After adding a circuit breaker, check:

- Which errors count toward the failure threshold; are business errors miscounted?
- Does the circuit open under the right conditions and block new dependency calls?
- How are in-flight requests handled when the circuit opens?
- Does half-open cap probe counts?
- Under what conditions does the circuit close when the dependency recovers?
- Do multiple instances hold per-instance or shared circuit state, and is that appropriate?
- Do open-circuit fallbacks preserve proper semantics?

Circuit breakers do not isolate all resources. If callers still share a pool, run CPU-heavy fallbacks, or grow queues, blast radius can stay large. Nor do breakers resolve side effects of requests already sent before opening.

## 9. Evaluating After Moving to Asynchronous Queues

Queues decouple producer and consumer execution timing. Producers write messages and move on; consumers process when the dependency is ready. This reduces temporal coupling while introducing coupling via backlogs, ordering, delivery semantics, and eventual consistency.

After moving to a queue, measure:

- Queue depth and age of the oldest message.
- Consumer lag and processing throughput.
- Retry rates, dead-letter rates, and poison messages.
- End-to-end time from publish to completed side effect.
- Backlog per tenant or partition.
- Recovery behavior once consumers/dependencies come back.
- Duplicate processing and idempotency.
- Storage footprint and retention during extended consumer outages.

A shared queue can become a new propagation point. If a high-volume tenant or repeatedly failing message ties up workers, other tenants slow down. You may need partitions, quotas, dedicated consumer groups, or per-message-type retry caps.

## 10. Evaluating After Splitting Processes or Services

Splitting processes can contain crashes, memory leaks, or CPU saturation within one runtime. However, two processes can still share databases, brokers, networks, credentials, storage, or cluster capacity.

Check:

- Does one failing process trigger restarts or readiness loss in another?
- Are CPU/memory limits separate with adequate headroom?
- Can one process exhaust the connection pool or quota of a shared database?
- Are gateways, DNS, service discovery, or message brokers shared dependencies?
- Do retries/failovers shift load onto surviving processes?
- Are deployments, autoscaling, and shutdowns isolated?
- Are secrets, credentials, and access scopes restricted per service?

Process splits shift failure boundaries on some axes without guaranteeing data or infrastructure independence. Re-evaluate the full dependency graph after splitting.

## 11. Evaluating After Splitting Thread Pools or Connection Pools

Separate pools are common for protecting workloads. Yet separate pools can push aggregate connections past database limits or inflate memory footprints.

Evaluate both sides:

- **Isolation:** workload A cannot occupy workers/connections reserved for B.
- **Aggregate capacity:** total connections across all pools stay within database capacity and quotas.
- **Fairness:** one pool cannot monopolize shared CPU/network.
- **Queueing:** where do waiting requests sit, what are their bounds, and what happens when full?
- **Lifecycle:** how are pools drained and closed on deploy/shutdown?

If every service opens an oversized pool, the database can overload even though individual pools are bounded. Local limits must reconcile against global system limits.

## 12. Evaluating Isolation by Tenant and Workload

An isolation measure may split by feature type while still allowing one tenant to impact another. For example, all tenants share one queue or global rate limit. A noisy tenant occupies workers, partitions, or quotas.

Identify isolation keys:

- Tenant ID or customer tier.
- Workload class such as interactive, batch, or analytics.
- API operation or dependency.
- Region/zone or data partition.
- Priority class with explicit fairness rules.

After adding quotas or partitions, verify:

- A tenant hitting quota does not cause out-of-policy rejections for other tenants.
- Low-traffic tenants continue making progress while a large tenant has a backlog.
- Limits cannot be bypassed by sending concurrent requests.
- Metrics split by protected group rather than showing only global totals.
- Partition/pool splitting overhead does not exceed overall capacity.

You do not always need physical resources per tenant. Quotas, fair scheduling, or logical partitioning work well—provided tests verify limits hold under concurrent load.

## 13. Evaluating Shared State and Side Effects

Call-layer isolation does not guarantee isolated data state. Two components may use separate pools yet write to the same table, cache key, or aggregate.

Look for:

- Shared mutable objects or singleton state.
- Database rows/tables updated by multiple workflows.
- Shared cache keys or cascading cache invalidations.
- Events that may be processed multiple times.
- Side effects executed before timeouts.
- Incomplete compensations or reconciliations.
- Locks or transactions holding resources across boundaries.

For example, payment and order services run as separate processes yet both update order status in a database. If payment times out after the provider charged the card, the order may stay pending. That is an unknown state requiring reconciliation—you cannot claim process isolation prevented data impact.

Evaluation must cover business invariants: never double-charge, never confirm an order without a valid reservation, and never persist a definitive failure when actual outcome is unknown.

## 14. Measuring Blast Radius with Traces and Metrics

Distributed traces reveal a request's path across services. When a dependency slows or fails, traces show duration per span, retry counts, and fallback branches.

Useful metrics:

| Category | Suggested metrics | Interpretation |
|---|---|---|
| Caller | Request rate, latency, error rate per operation | Which features are impacted? |
| Dependency | Latency, timeouts, 5xx, connection errors | Is the failure source what we hypothesized? |
| Bulkhead | Active permits, wait duration, rejected calls | Does capacity hold bounds and protect other groups? |
| Circuit breaker | State duration, open count, rejected calls, probe results | Does the circuit block calls and recover properly? |
| Queue | Depth, oldest age, consumer lag, DLQ count | Are backlogs turning into prolonged impact? |
| Resource | CPU, memory, threads, connections, locks | Which shared resource remains a bottleneck? |
| Data correctness | Duplicates, reconciliations, pending/unknown counts | Are side effects and business states safe? |

Traces should propagate correlation/trace IDs across boundaries. Avoid placing sensitive data or raw tenant identifiers into high-cardinality labels; group safely in ways appropriate to the observability stack.

## 15. Fault Injection to Verify Blast Radius

Fault injection creates controlled faults to test isolation hypotheses. You can simulate:

- Dependency responding slower than timeout.
- Connections resetting or refusing to establish.
- Dependency returning persistent 5xx errors.
- Consumers stopping while producers keep publishing.
- One tenant generating traffic beyond quota.
- One pool reaching capacity.
- One process stopping or losing network connectivity.

A solid experiment defines beforehand:

1. Failure source and trigger mechanism.
2. Background load and environmental conditions.
3. Features permitted to degrade.
4. Features/resources that must stay protected.
5. Metrics and traces to observe.
6. Abort thresholds and recovery procedure.

Execute in controlled environments or approved scoped production experiments. Never inject faults on live systems outside authorized scope. Start with small load, ramp gradually, and halt if protected functions cross thresholds.

## 16. Comparing Before and After Under the Same Scenario

To evaluate a measure, keep test conditions as identical as possible:

| Comparison dimension | Before isolation | After isolation |
|---|---|---|
| Failure injection | Same dependency, error rate, and duration | Repeat exact scenario |
| Workload | Same request mix and concurrency | Same request mix and concurrency |
| Protected function | Measure checkout latency/errors | Re-measure identical metrics |
| Resource | Pool/queue/connection saturation | Measure both legacy and new resources |
| Side effects | Count pending/duplicate/partial states | Verify no out-of-bounds growth |
| Recovery | Time to return to normal | Measure recovery time and backlog drain |
| User/tenant | Count of affected groups | Compare by identical isolation keys |

If load or configurations changed significantly, results cannot be compared directly. Document differences and avoid attributing improvements solely to the isolation change.

## 17. Assessing Residual Risk After Measures

No isolation measure eliminates every failure path. After implementation, document paths that remain:

- Shared databases or brokers can still become bottlenecks.
- CPU/memory/network remain shared at node or cluster level.
- Retries can amplify load once circuits close.
- Queues can fill or retain backlogs for long periods.
- Side effects may already have committed before timeouts.
- Fallbacks may serve stale or incomplete data.
- One tenant may still consume shared quotas.
- Control planes or service discovery can affect multiple services.

Residual risks require owners, detection signals, and mitigation plans. If a risk is accepted, document the rationale and conditions that trigger re-evaluation.

## 18. Avoiding Single-Metric Isolation Conclusions

Common premature conclusions:

- The circuit breaker opened, so the dependency is isolated. Yet in-flight requests or shared pools can still cause damage.
- Short timeouts are set, so resources are freed. Yet servers may continue side effects and retries may raise load.
- A queue exists, so producers are unaffected. Yet queues can fill, brokers are shared, or consumer lag can linger.
- Separate processes exist, so services are independent. Yet databases, networks, credentials, or cluster quotas are shared.
- Aggregate error rate is low, so blast radius is small. Yet one tenant or critical feature may be 100% down.
- Unit tests pass, so isolation works. Yet unit tests do not verify resource contention or real network behavior.

Require multiple lines of evidence: logic tests, integration/fault-injection tests, traces, metrics, and data-invariant checks.

## 19. Comprehensive Example: Recommendation Slow While Checkout Must Continue

A product page calls recommendation to display suggestions. Checkout does not need recommendation to complete transactions. Before isolation, both features shared an HTTP client pool and the same executor.

### Baseline

- Recommendation provider holds responses for several seconds.
- Executor workers fill up with recommendation requests.
- Checkout p95 climbs and begins timing out despite a healthy payment provider.
- Heavy recommendation traffic from some tenants slows down other tenants.

### Measures

- Split executors/pools for recommendation and checkout.
- Add timeouts/deadlines for recommendation.
- Use empty or policy-compliant cached fallback when recommendation is unavailable.
- Bound recommendation concurrency and queue depth.
- Keep payment and checkout on dedicated capacity.

### Post-Change Evaluation

1. Fault-inject latency into the recommendation provider with the same request mix.
2. Measure recommendation timeouts/fallbacks and queue depth.
3. Measure checkout p95/p99, error rate, and payment pool utilization.
4. Spike load from one tenant to verify fairness.
5. Verify threads, CPU, memory, and database pools remain within limits.
6. Restore the provider and measure queue drain time.
7. Verify checkout sees no side effects from recommendation and fallbacks never alter orders.

```mermaid
flowchart TD
    Request[Product page request] --> RecoPool[Recommendation bulkhead]
    RecoPool --> Reco{Provider responds in deadline?}
    Reco -->|Yes| Show[Show recommendations]
    Reco -->|No| Fallback[Cache or empty result]
    Checkout[Checkout request] --> PayPool[Checkout/payment capacity]
    PayPool --> Payment[Payment and order workflow]
    Fallback -. Does not block .-> Checkout
```

Conclude only "recommendation failures no longer push checkout past its SLO in the tested scenario" if metrics prove it. Do not claim "recommendation is completely independent" if shared databases or cluster resources remain untested.

## 20. Evaluating Side Effects of Isolation Measures

Measures that shrink blast radius introduce new costs. Weigh both benefits and trade-offs:

| Measure | Expected benefit | Trade-off to evaluate |
|---|---|---|
| Timeout/deadline | Bounds wait times and worker holding | Unknown outcomes, incomplete cancellation |
| Bulkhead/separate pools | Stops one workload from eating another's capacity | Higher total resource overhead; one pool may starve too small |
| Circuit breaker | Stops calling failing dependencies | Wrong fallback semantics, stuck-open circuits, or probe spikes |
| Asynchronous queue | Decouples producer/consumer timing | Backlogs, duplicates, ordering, eventual consistency |
| Process isolation | Contains crashes and leaks per process | Shared infrastructure remains; higher ops and network overhead |
| Tenant quota | Bounds cross-tenant blast radius | Fairness, quota tuning, risk of poor utilization |
| Cache fallback | Keeps responses flowing on provider outage | Stale data, invalidation, freshness contracts |

A sound measure must reduce critical risks more than the new costs it creates. Otherwise, adjust the boundary or pick a simpler approach.

## 21. Setting Acceptance Thresholds and Abort Criteria

Before running experiments, define thresholds protected functions must never breach. For example:

- Checkout error rate rises no more than the agreed threshold.
- Checkout p99 stays within SLO.
- Payment pool utilization stays under its cap.
- Pending/unknown orders do not grow unchecked.
- Recommendation queue never exceeds capacity or max message age.
- No tenants outside the test tenant suffer out-of-policy degradation.

Exact figures must reflect system SLOs, traffic, and capacity. Never copy illustrative thresholds blindly without measuring. Whenever an abort threshold trips, stop fault injection, restore the dependency, and investigate before resuming.

## 22. Recording Evaluation Results

After each measure, keep a short record covering:

- Failure scenario and protected boundary.
- Before/after dependency graph or changed propagation paths.
- Baseline and post-test metrics.
- Protected functions/tenants/resources.
- Intentionally degraded functions.
- Verified side effects and data invariants.
- Residual risks and remaining propagation paths.
- Trade-offs, owners, and next actions.
- Repeatable test/fault-injection scenario.

This record helps the team remember why a measure was chosen and prevents repeating mismatched experiments. It also helps reviewers distinguish architectural claims from operational evidence.

## 23. Process for Evaluating Blast Radius After Each Measure

Apply this workflow to timeouts, bulkheads, circuit breakers, queues, process isolation, or similar measures:

1. **State the failure scenario.** Which dependency fails, in what manner, and under what load?
2. **Define protected scope.** Which features, tenants, resources, data, and SLOs must hold?
3. **Map the failure graph.** Trace call chains, shared resources, state, and side effects.
4. **Capture baseline.** Record latency, errors, saturation, backlog, and data state pre-change.
5. **State the isolation hypothesis.** Which edge does the measure cut, and where is remaining impact expected?
6. **Run controlled tests.** Apply unit/integration tests and appropriate fault injection.
7. **Re-measure all relevant dimensions.** Measure not only the failing dependency, but also protected functions and shared resources.
8. **Verify recovery.** Confirm retries, circuits, queues, pools, and business state return to normal.
9. **Document residual risks/trade-offs.** State remaining paths and new costs clearly.
10. **Decide next step.** Accept, tune, add isolation, or roll back based on evidence.

## 24. Review Questions Before Approving a Measure

- Were the failure source and failure mode modeled accurately?
- Is it explicit which features are allowed to degrade?
- Did protected features meet SLOs during testing?
- Can shared threads, connections, CPU, memory, queues, or databases still propagate faults?
- Was impact measured separately per tenant/workload?
- Can timeouts/retries create duplicate side effects or unknown states?
- Are queues/backlogs bounded and able to recover?
- Do fallbacks preserve semantics and freshness?
- Are circuits, bulkheads, rejections, and saturation observable in production?
- Do residual risks have owners and tracking actions?

If evidence is missing for an important impact dimension, explicitly mark it unverified instead of assuming it is isolated.

## Summary

After every isolation measure, re-evaluate blast radius across requests, features, tenants, resources, data, time, and deployment scope. Draw failure graphs to spot direct calls, shared resources, queues, shared state, and side effects; capture pre-change baselines and repeat the same failure scenario afterward. Timeouts, bulkheads, circuit breakers, queues, process isolation, and tenant quotas each carry distinct limits and trade-offs. Use fault injection, traces, metrics, contract/integration tests, and invariant checks to prove which features stay protected, which degrade intentionally, and which propagation paths remain. Never declare isolation achieved just because a circuit opened or one test passed. Document residual risks, owners, and review triggers so each measure verifiably shrinks blast radius.
