# Distinguishing Design Independence from Runtime Fault Isolation

A component can be designed with clean contracts, minimal coupling to other components' implementations, and the ability to change relatively independently. Yet at runtime, two components may still share a thread pool, connection pool, memory, database, or process. One component hanging or exhausting resources can bring down the other. Conversely, two services can run in separate containers and never crash each other's processes, while still being tightly coupled to the same database schema, the same data model, or synchronized deployment order.

These two scenarios show that **design independence** and **runtime fault isolation** solve two different problems. Design independence limits the impact of changes to source code, contracts, and data models. Fault isolation limits the blast radius when a component becomes slow, fails, runs out of resources, or loses connectivity at runtime. A resilient architecture must address both.

This lesson helps distinguish the two concepts, identify design dependencies and fault propagation paths, understand failure domains, apply timeouts, bulkheads, circuit breakers, bounded retries, fallbacks, and graceful degradation, and test to confirm a local fault does not escalate into a cascading outage.

## 1. What Is Design Independence?

Design independence is the ability for a module or component to be understood, modified, tested, and replaced without forcing unrelated components to change alongside it. It comes from clear responsibility boundaries, encapsulation, stable contracts, and proper dependency direction.

A component with strong design independence typically has:

- clearly owned responsibilities and data;
- an API or interface describing caller needs;
- implementation details kept inside its boundary;
- minimal dependence on other components' types, schemas, or frameworks;
- internal changes that do not alter the contract while public behavior stays intact;
- tests able to substitute implementations with appropriate fakes or adapters.

For example, Checkout depends on `PaymentPort` with `authorize` and `capture` operations. Checkout does not import the provider's SDK, read internal payment tables, or interpret raw provider status codes. Payment can swap SDKs or databases while Checkout continues using the same contract.

### 1.1. Independence Does Not Mean Zero Dependencies

Collaborating components always have dependencies. Checkout needs a payment capability; Order needs payment confirmation; Reporting needs data from multiple domains. The goal is making dependencies explicit, small, and stable.

An interface does not erase dependencies. It defines what callers are allowed to know and rely upon. If the interface still leaks SDK types, provider states, or storage schemas, design independence remains low despite the abstraction layer.

### 1.2. Independence Shows Up in Change Impact

Consider a change inside Payment:

- swapping HTTP libraries;
- migrating from one SDK to another;
- changing how transactions are persisted;
- adding indexes or renaming internal columns;
- changing the retry algorithm inside the adapter.

If these changes do not require Checkout, Order, or Reporting to change while the contract holds, the design boundary is protecting well.

Conversely, if renaming one internal field forces multiple consumers to update queries, DTOs, or enums, design coupling has crossed the boundary.

## 2. What Is Runtime Fault Isolation?

Runtime fault isolation is the ability to confine the impact of a fault within a component or failure domain so it does not degrade other components' availability beyond acceptable limits.

A runtime fault can be:

- a process crash;
- hanging requests or overly slow responses;
- dropped network connections;
- database unavailability;
- a dependency returning continuous errors;
- exhausted thread, connection, or worker pools;
- unbounded queue growth;
- excessive memory or CPU consumption by one task;
- malformed input causing a worker crash loop.

Fault isolation uses execution boundaries and control mechanisms to stop incidents from spreading:

- timeouts and deadlines;
- bulkheads and resource limits;
- circuit breakers;
- bounded retries;
- queues and asynchronous processing;
- process or container isolation;
- quotas, concurrency limits, and backpressure;
- fallbacks and graceful degradation;
- health checks, monitoring, and recovery workflows.

### 2.1. The Goal Is Not Eliminating Every Error

In distributed systems, networks, processes, and dependencies will fail. Fault isolation does not guarantee every request succeeds. Its goals are:

- healthy parts continue serving within bounds;
- faults are detected and surfaced clearly;
- resources are not monopolized by one dependency;
- the system has a path to recover;
- users receive comprehensible results or degraded status;
- incidents stay bounded in blast radius and duration.

### 2.2. Failure Domains

A failure domain is the scope of components that can be affected together by a single fault or resource incident. A process, container, node, availability zone, database cluster, or queue consumer group can each act as a failure domain depending on deployment topology.

If multiple modules inside one process share a thread pool, one module exhausting the pool can affect every module. If services live in separate containers yet share an overloaded database, they still share a failure domain at the storage tier.

You cannot determine isolation solely from service names or container counts. Trace the actual resources and dependencies shared at runtime.

## 3. Two Orthogonal Axes

Design independence and fault isolation should be evaluated separately.

| Scenario | Design independence | Runtime fault isolation |
|---|---|---|
| Module has small interfaces and private data, but shares process and thread pool | Can be high | Can be low |
| Two services run in separate containers, but read/write the same tables and schema | Low | Partial at best |
| Service has stable contracts, own database, dedicated quotas, and timeouts | High | Higher |
| Multiple modules call synchronously without timeouts and share a connection pool | Low | Low |
| Two separate processes communicating over unstable contracts | Low | Can be high for crash isolation |

### 3.1. Independent Design Without Fault Isolation

A modular monolith can have well-encapsulated Order, Payment, and Inventory modules:

- each module owns its own models and repositories;
- modules communicate through interfaces;
- none imports another's internal implementation.

Yet all execute inside one process. If a Payment task enters an infinite loop, saturates CPU, or fills the shared thread pool, other modules suffer. Design independence does not automatically create runtime resource limits.

### 3.2. Fault Isolation While Design Remains Tightly Coupled

Two microservices can run in separate containers. If Payment Service renames a column or enum that Order Service queries directly, they remain tightly coupled in design. Separate containers only prevent certain process crashes from spreading directly.

If both share one database, a database outage can still take down both. If they must deploy in lockstep whenever schemas change, design independence remains low.

### 3.3. Both Kinds of Boundaries Are Needed

Design boundaries control:

- who owns data and rules;
- which components may import or call whom;
- which types and semantics are published;
- which changes require consumer coordination.

Runtime boundaries control:

- which processes share resources;
- how long requests may wait;
- concurrent execution limits;
- which errors are retried;
- when to stop calling a dependency;
- which components keep serving when a dependency fails.

A system needs both maps to understand the impact of changes and the impact of incidents.

## 4. Example: One Dependency Bringing Down an Entire Flow

Suppose an order page API calls three dependencies sequentially:

~~~python
def get_order_page(order_id):
    order = order_service.get_order(order_id)
    payment = payment_service.get_payment(order.payment_id)
    recommendation = recommendation_service.get_for_order(order_id)
    return build_page(order, payment, recommendation)
~~~

If Recommendation Service slows down, order page requests wait. As requests pile up, web workers or connection pools exhaust. Then even healthy order-reading operations cannot be served.

Propagation flow:

~~~mermaid
flowchart TD
    A["Recommendation is slow"]
    B["Requests wait longer"]
    C["Workers and connections held"]
    D["Pool exhausted"]
    E["Order API overloaded"]
    F["Users cannot view orders"]
    A --> B --> C --> D --> E --> F
~~~

Recommendation is only an auxiliary feature, yet the collaboration pattern turns it into a failure point for core functionality.

Mitigations can include:

- short timeout bound to the request deadline;
- dedicated concurrency limit for Recommendation;
- circuit breaker to pause calls when the dependency fails persistently;
- fallback such as omitting recommendations from the page;
- caching results if freshness permits;
- separating worker pools or queues for non-critical work.

These measures isolate runtime impact. To improve design independence as well, the order page needs a clean Recommendation contract decoupled from the recommendation service's internal models or database.

## 5. Identifying Fault Propagation Paths

An incident rarely stops where the fault starts. It can spread via synchronous calls, shared resources, retries, queues, or invalid data.

### 5.1. Synchronous Call Chains

If A calls B and B calls C synchronously, C's latency and errors propagate back to A. Each hop adds latency and another point of failure.

~~~text
Client
  -> Order API
       -> Payment API
            -> Provider API
~~~

Without timeouts or deadlines, one request can hold resources indefinitely. When many requests do so simultaneously, the system can overload before the dependency recovers.

### 5.2. Shared Resources

Components may share:

- thread pools;
- connection pools;
- CPU and memory;
- executors;
- file descriptors;
- queues;
- database clusters;
- caches;
- external provider API quotas.

One consumer can monopolize most resources, starving other components. Enforce limits by component, tenant, or workload type.

### 5.3. Retry Amplification

When a dependency fails, callers retry immediately. Many callers retrying together spike request volume, preventing the dependency from recovering. This is a retry storm or retry amplification.

Retries without bounds, jitter, and idempotency analysis can turn brief glitches into prolonged outages.

### 5.4. Queue Backlogs

Queues decouple execution timing, yet if consumers run slower than producers, backlogs grow. Messages may expire, fill storage, introduce high latency, or force the system to process obsolete work.

Queues need capacity limits, backpressure, expiry policies, dead-letter handling, and monitoring of message age.

### 5.5. Data or Schema Faults

A malformed message can crash a consumer repeatedly. If the consumer fails to isolate poison messages, an entire partition or queue can stall. When multiple services share schemas, data written under a new convention can break older consumers en masse.

Here the two axes meet: schema contracts and compatibility are design concerns; poison message handling and consumer isolation are runtime concerns.

## 6. Timeouts and Deadlines

A timeout bounds how long an individual operation waits. A deadline is the final timestamp by which the entire flow must complete or return. Both concepts must be designed together.

### 6.1. Every Call Needs a Wait Limit

Example:

~~~python
response = payment_client.authorize(
    request,
    timeout=2.0,
)
~~~

If the provider fails to reply within the bound, the caller stops waiting and handles it per contract. A timeout does not necessarily mean the provider never processed the request; for side-effecting operations, the outcome may be unknown.

### 6.2. Timeouts Based on Request Budget

Suppose a total request has a 3-second deadline and calls two dependencies. Do not set a 3-second timeout on each dependency and still continue waiting in later steps.

Allocate a budget:

| Step | Example budget |
|---|---:|
| Read Order | 300 ms |
| Read Payment | 800 ms |
| Compute and build response | 400 ms |
| Reserve buffer | 500 ms |
| Total | 2,000 ms |

These numbers are illustrative. Real budgets must be derived from SLOs, latency percentiles, and product needs.

Propagating deadlines or remaining timeouts across hops stops child components from continuing work after the caller has already timed out.

### 6.3. Timeouts Are Not Complete Cancellation

A caller stopping its wait does not mean server-side work stopped. To cancel remote work, you need a cancellation protocol or explicit task cancellation support. For tasks uncancellable once sent, track outcomes using request IDs.

### 6.4. Choosing Appropriate Timeouts

Timeouts that are too long hold resources and prolong incidents. Timeouts that are too short cause false failures during minor slowdowns. Base values on:

- dependency latency percentiles;
- user deadline;
- hop count;
- internal processing time;
- retry budget;
- side effects and outcome queryability.

## 7. Bulkheads: Limiting Impact Through Isolated Resources

Bulkheads take inspiration from watertight ship compartments: flooding one compartment does not sink the vessel. In software, bulkheads partition resources so one component or workload cannot exhaust capacity for everything else.

### 7.1. Dedicated Thread Pools or Semaphores

Example:

~~~python
recommendation_slots = Semaphore(10)
payment_slots = Semaphore(30)

def get_recommendations(order_id):
    if not recommendation_slots.acquire(timeout=0.05):
        return RecommendationsUnavailable()
    try:
        return recommendation_client.fetch(order_id)
    finally:
        recommendation_slots.release()
~~~

If Recommendation overloads, it uses at most its allocated slots. Payment operations retain their own pool.

Code like this must guarantee the semaphore is released on every exit path, including cancellation. In production frameworks, use async semaphores or executors suited to the concurrency model.

### 7.2. Bounding Connection Pools

If every dependency shares one connection pool, one slow dependency can tie up connections and starve other queries. Split pools or enforce per-dependency bounds.

Splitting pools increases maximum possible connections and can strain databases if sized too large. Compute total limits across all instances, not just per process.

### 7.3. Separating Queues by Priority

Marketing emails, order notifications, and payment processing carry different criticality. Sharing one queue lets floods of low-priority work delay urgent tasks.

Use separate queues or consumer groups, separate concurrency settings, and in-flight message limits. Avoid spawning excessive tiny queues lacking owners or monitoring.

### 7.4. Bulkheads by Tenant or Request Type

A large tenant or heavy job type can consume disproportionate resources. Per-tenant rate limits, quotas, or concurrency limits protect other tenants.

Policies must be fair and return clear feedback when limits are exceeded. Avoid generic errors that provoke callers into tight retry loops.

### 7.5. Bulkheads Do Not Fix Design Coupling

A dedicated pool keeps Recommendation from starving Payment workers, yet if Checkout still imports Recommendation's internal models, design changes still ripple. Bulkheads are runtime controls that must pair with clear contracts and data ownership.

## 8. Circuit Breakers: Stopping Calls to Failing Dependencies

A circuit breaker tracks call outcomes to a dependency and pauses sending requests when error rates or timeouts pass a threshold. The goal is to avoid overloading the dependency further and stop holding caller resources.

### 8.1. Three Common States

- **Closed:** requests flow through; error counters are tracked.
- **Open:** requests are blocked immediately or routed to error/fallback; dependency is not called.
- **Half-open:** after a wait duration, a few test requests evaluate whether the dependency recovered.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error threshold reached
    Open --> HalfOpen: Recovery interval elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

### 8.2. Circuit Breakers Protect Both Sides

When a dependency times out continuously:

- callers stop tying up workers waiting;
- the dependency avoids receiving wasted load;
- the system can switch to fallbacks or return controlled errors;
- after a cooldown, probes detect recovery.

### 8.3. Selecting Errors to Count

Not every error response proves a dependency is broken. For instance, `PaymentDeclined` is a normal business result and should not trip the breaker. Auth errors from invalid requests may require fixing config or data, not treating the dependency as overloaded.

Circuit breakers should classify timeouts, network errors, server errors, and overload signals appropriately. Input errors and normal business rejections typically do not count as dependency failures.

### 8.4. Thresholds and Windows

A circuit breaker requires:

- minimum request count before evaluation;
- error rate or count within a window;
- open duration;
- half-open probe count;
- handling behavior for rejected requests;
- metrics and logs for visibility.

Overly sensitive thresholds trip on random blips; overly lax thresholds keep callers hammering an overloaded dependency. Tune according to traffic and SLOs.

### 8.5. Circuit Breakers Do Not Replace Timeouts

Circuit breakers usually rely on call outcomes to update state. If a call hangs forever, the breaker never receives timely feedback. Always pair circuit breakers with timeouts.

Nor are circuit breakers retries. Breakers decide when to pause calling; retries decide whether to re-attempt a single operation.

## 9. Bounded and Safe Retries

Retries help when errors are transient and self-healing. Improper retries amplify outages or duplicate side effects.

### 9.1. Retry Only Recoverable Errors

Candidates for retry:

- transient connection errors;
- timeouts before the request was sent;
- HTTP 429 honoring `Retry-After`;
- certain 5xx server errors;
- transient broker or database errors.

Typically do not retry:

- invalid data;
- insufficient permissions;
- declined payments;
- non-existent resources;
- logic errors or invariant violations.

For timeouts after sending a side-effecting request, the outcome may be unknown. Require idempotency or outcome lookup before resending.

### 9.2. Exponential Backoff and Jitter

A common policy increases delays exponentially and adds jitter so callers do not retry in lockstep:

\[
d_n = \min(d_{max}, d_0 \times 2^n) + jitter
\]

This is an illustrative model; jitter is chosen within an appropriate range, and total retry duration must remain within the deadline.

### 9.3. Bounding Attempts and Total Duration

Retries must bound:

- attempt count;
- total elapsed time;
- concurrent in-flight retries;
- retry budget per service or dependency.

Once a request has exhausted its deadline, lower layers must stop retrying. Multi-layer retries multiply calls: three attempts at the client and three at the service can send up to nine requests to the provider.

### 9.4. Idempotency

For operations creating payments, orders, or reservations, callers need a stable request ID. Resending the same intent must create no extra side effects under the contract.

Adapters must map request IDs to provider idempotency mechanisms where available and define how to query outcomes after timeouts. Never assume merely attaching a UUID makes a system idempotent.

### 9.5. Coordinating Retries and Circuit Breakers

Retries handle isolated transient glitches within bounds. Circuit breakers halt calls when a dependency suffers prolonged failure. Overly aggressive retries can trip breakers sooner or prevent dependency recovery.

A sound policy typically combines:

- per-attempt timeout;
- attempt cap;
- backoff and jitter;
- overall deadline;
- idempotency for side effects;
- circuit breaker;
- metrics on retry counts and terminal errors.

## 10. Fallbacks and Graceful Degradation

Fallbacks supply alternative behavior when a dependency is unavailable. Graceful degradation is the system's ability to keep delivering core value even while some features are impaired.

### 10.1. Fallbacks Must Respect Data Semantics

For instance, an order page can display cached Order info while Recommendation Service fails and simply omit product suggestions. Users can still view their orders.

Another fallback returns "payment history temporarily unavailable" rather than displaying stale figures as current.

### 10.2. Do Not Use Stale Data for Every Decision

Stale caches may suit catalog displays or dashboards with acceptable lag. They are usually unsuitable for:

- deciding sufficient funds;
- confirming payments;
- checking access permissions;
- reserving inventory;
- deciding whether a session was revoked.

Fallbacks must declare freshness and bounds. Never turn "unknown" into "succeeded."

### 10.3. Disabling Non-Core Features

Feature flags or degradation modes can turn off:

- product recommendations;
- external profile avatars;
- real-time analytics;
- personalization features;
- non-essential reports.

Core features must take priority with clear contracts. Never silently disable security or authentication rules just to keep a service responding.

### 10.4. Fallbacks Must Not Hide Incidents

The system still needs metrics, logs, and alerts so operations teams know a dependency is failing. If fallbacks silently return default data with no telemetry, prolonged outages go unnoticed.

## 11. Queues and Asynchronous Processing for Temporal Decoupling

Queues reduce temporal coupling between producers and consumers. Producers enqueue messages and continue; consumers process when capacity allows.

### 11.1. Producers Do Not Wait for Consumers to Finish

For example, after an order is confirmed, Order Service emits `OrderConfirmed`. Notification Service consumes the message and sends the email later.

Order does not hold HTTP requests open while the email provider runs. Even if Notification slows down, orders still confirm.

### 11.2. Queues Do Not Automatically Isolate Every Fault

Queues can fill up, brokers can fail, consumers can stall, poison messages can arrive, or backlogs can grow unbounded. Enforce:

- length or storage bounds;
- backpressure or controlled rejection;
- concurrency limits;
- message TTLs or deadlines;
- bounded retries;
- dead-letter queues;
- monitoring of oldest-message age and processing lag.

### 11.3. Dead-Letter Queues

Messages failing after a set number of attempts can move to a dead-letter queue for investigation. Preserve failure reason, event ID, correlation ID, and enough context for safe replay.

Keep sensitive data and credentials out of DLQ logs. Replays must verify idempotency and schema versions.

### 11.4. Backpressure

If producers generate messages faster than consumers handle them, the system must slow intake or cap accepted work. Backpressure can be implemented via quotas, bounded queues, 429/503 responses, or concurrency throttling.

Never leave queues unbounded simply so producers always see success. Continuously growing queues represent accumulating operational failure.

## 12. Isolation at Process, Container, and Resource Levels

Different execution boundaries provide different isolation guarantees.

### 12.1. Modules in the Same Process

Modules may be design-independent yet still share:

- heap and garbage collector;
- CPU;
- thread pools;
- event loops;
- file descriptors;
- process lifecycle.

A severe fault like out-of-memory or a process crash affects every module. Code-level modularity does not stop process-wide failures.

### 12.2. Separate Processes

Running components in separate processes isolates crashes and certain memory errors. Yet they can still share host CPU, memory, disk, network, or databases. Enforce resource limits and host monitoring.

### 12.3. Containers and Orchestration

Containers can provide:

- memory and CPU requests/limits;
- health checks and restarts;
- network policies;
- filesystem boundaries;
- independent deployment and scaling.

Containers are not absolute failure domains. Multiple containers can sit on the same node, same zone, or same database. A shared node or dependency can still cause broad impact.

### 12.4. Availability Zones and Regions

Spreading instances across zones reduces local infrastructure blast radius. Data, quorum, replication, and cross-zone networking must be designed accordingly. Multi-region setups introduce far higher complexity around consistency, failover, and data residency.

Do not pick isolation tiers solely from industry trends. Base decisions on availability targets, recovery time, recovery point, cost, and specific failure modes to withstand.

## 13. Designing Dependencies Not to Amplify Faults

How components depend on each other governs both modifiability and fault tolerance.

### 13.1. Synchronous vs. Asynchronous Dependencies

Synchronous fits when callers need immediate results and dependencies meet SLAs within deadlines. Asynchronous fits when work can finish later and callers can track status.

Never convert a synchronous operation to asynchronous while keeping the old contract and pretending results already exist. Publish `accepted`/`pending` states, operation IDs, and ways to retrieve outcomes.

### 13.2. Critical Path vs. Optional Dependencies

Classify dependencies:

- critical: required to complete the core operation;
- optional: can be skipped or degraded;
- asynchronous: can be processed later;
- auxiliary: purely for observability or extra polish.

For example, authorization checks may be critical; recommendations may be optional; confirmation emails may be asynchronous; tracing exporters are auxiliary.

This classification guides timeout, fallback, and failure policies. Never use fallbacks to bypass dependencies enforcing permissions or correctness.

### 13.3. Keep Dependency Graphs Comprehensible

A service calling chains of many other services increases latency and failure points. Trim unnecessary hops, avoid synchronous call cycles, and avoid thin pass-through services that merely forward requests.

When long workflows require multiple steps, process managers or sagas clarify state and recovery.

### 13.4. Dependency Inversion Helps Design, Not Runtime Isolation Alone

Ports keep callers independent of concrete implementations. Adapters translate protocols. Nevertheless, calls through an interface can still time out, exhaust pools, or throw errors. Layer timeouts, bulkheads, circuit breakers, and runtime policies at the boundary.

## 14. Observing and Controlling Degraded States

Fault isolation requires signals to detect, diagnose, and confirm recovery.

### 14.1. Metrics

Monitor:

- error and timeout rates per dependency;
- p50, p95, p99 latency;
- queued request counts;
- active slots/pools in use;
- retry counts;
- circuit breaker states;
- queue depth and oldest-message age;
- fallback/degradation rates;
- CPU, memory, connection, and worker saturation.

### 14.2. Logs and Traces

Logs should carry correlation ID, dependency name, operation, timeout, retry attempt, and final outcome. Avoid logging tokens, secrets, or sensitive payloads.

Distributed tracing reveals time spent at each hop and pinpoints slowdowns. Propagate trace context across messages when platforms support it.

### 14.3. Health Checks

Distinguish:

- liveness: process is running and not deadlocked requiring restart;
- readiness: instance can accept traffic;
- dependency health: status of downstream services.

Do not mark an entire application unready merely because an optional feature failed while core features remain healthy. If readiness requires every single dependency, a single optional outage can pull the whole fleet from the load balancer and worsen the incident.

### 14.4. Alerts Tied to User Impact

A circuit breaker opening for a few seconds is a signal, whereas alerts should look at failure rates, SLO burn, degradation severity, and duration. Avoid paging on isolated individual error logs.

## 15. Testing Fault Isolation

Unit tests validate local logic, not resilience against slow dependencies, resource exhaustion, or dropped connections. Test key failure modes explicitly.

### 15.1. Timeout Tests

Use fake dependencies intentionally slower than deadlines and verify:

- callers return within bounds;
- workers or slots are released;
- unknown outcomes are represented accurately for side-effecting ops;
- other requests continue being served.

### 15.2. Bulkhead Tests

Hang or slow down an optional dependency, send concurrent requests, and verify:

- concurrency never exceeds configured caps;
- core feature pools retain available slots;
- excess requests receive controlled errors or fallbacks;
- resources release properly after errors and cancellation.

### 15.3. Circuit Breaker Tests

Verify:

- errors crossing thresholds open the circuit;
- open-state calls skip invoking the dependency;
- half-open probes run after wait duration;
- successful probes close the circuit;
- failed probes reopen it;
- normal business errors do not trip the circuit.

### 15.4. Retry Tests

Verify:

- only permitted error types retry;
- attempt counts and total duration are bounded;
- backoff/jitter follow policy;
- deadlines propagate downward;
- side-effecting requests use idempotency;
- no unintended multi-layer retry multiplication occurs.

### 15.5. Graceful Degradation Tests

When Recommendation or Analytics fails, the order page still serves core data. When Payment or Authorization fails, the system never pretends payment succeeded.

Verify responses accurately mark stale, partial, or unavailable fields.

### 15.6. Fault Injection and Chaos Testing

Fault injection deliberately introduces timeouts, network errors, process restarts, queue delays, or database slowdowns in test environments. Chaos testing expands failure-mode experimentation under controlled conditions.

Start with small scope, clear hypotheses, stop conditions, and recovery signals. Never inject broad production failures without proper safeguards and authorization.

## 16. Comprehensive Example: Protecting the Order Page from Recommendation

Suppose the Order page needs order data, payment status, and product recommendations. Recommendations are not required for users to view their orders.

### 16.1. Dependency Design

`CheckoutPage` uses explicit ports:

~~~python
class OrderQuery(Protocol):
    def get(self, order_id: OrderId) -> OrderView:
        ...

class PaymentStatusQuery(Protocol):
    def get_status(self, payment_id: PaymentId) -> PaymentStatusView:
        ...

class RecommendationQuery(Protocol):
    def get_for_order(self, order_id: OrderId) -> RecommendationView:
        ...
~~~

Public types contain no ORM entities or raw provider responses. That provides design independence.

### 16.2. Runtime Policy

~~~python
def build_order_page(order_id):
    order = order_query.get(order_id)
    payment = payment_status_query.get(
        order.payment_id,
        timeout=0.8,
    )

    try:
        recommendations = recommendation_bulkhead.call(
            lambda: recommendation_query.get_for_order(
                order_id,
                timeout=0.2,
            ),
            circuit_breaker=recommendation_circuit,
        )
    except DependencyUnavailable:
        recommendations = RecommendationView.unavailable()

    return OrderPage(order, payment, recommendations)
~~~

This snippet illustrates the concept; real APIs should use async/cancellation and unified deadline propagation. Payment is critical to the page, so it gets its own timeout and explicit error path. Recommendation can degrade. If payment status cannot be retrieved, the UI should show unverified status rather than guessing paid.

### 16.3. Failure Policy

| Dependency | Role | On failure |
|---|---|---|
| Order Query | Core | Return controlled error; never fabricate page |
| Payment Status | Important | Show unverified status and allow retry |
| Recommendation | Auxiliary | Omit recommendations or use cache with freshness label |
| Analytics | Observability | Never block response; log errors separately |

### 16.4. Testing

- Slow down fake Recommendation and verify the Order page returns within deadline.
- Saturate the recommendation semaphore and verify Payment queries retain capacity.
- Simulate open circuit and verify provider is not invoked.
- Simulate Payment timeout and verify UI does not display paid status.
- Swap Recommendation implementation without altering Order data types or rules.

This example exercises both axes: ports protect design, while timeouts/bulkheads/circuit breakers/fallbacks bound runtime faults.

## 17. Common Mistakes

### 17.1. Assuming Interfaces Equal Fault Isolation

Interfaces hide implementation knowledge. They do not bound CPU, memory, threads, connections, or wait times. Separate runtime mechanisms are required.

### 17.2. Assuming Separate Containers Equal Design Independence

Containers do not stop services from sharing schemas, ORM models, or lockstep deployments. Audit contracts and data ownership.

### 17.3. Setting Timeouts Only at the Outermost Client

Internal calls can still hang and hold resources. Deadlines must propagate across hops with appropriate bounds per dependency.

### 17.4. Retrying All Errors

Retrying business errors or non-idempotent operations duplicates side effects and increases load. Classify errors and cap retries.

### 17.5. Using Circuit Breakers Instead of Timeouts

Circuit breakers need call results to evaluate health. Hanging calls still tie up resources indefinitely. Pair timeouts with breakers.

### 17.6. Fallbacks Serving Stale Data Silently

Stale data can corrupt payment, inventory, or authorization decisions. Fallbacks need explicit semantics and bounds.

### 17.7. Bulkheads Still Sharing Unbounded Resources

Splitting semaphores while sharing an unbounded connection pool or overloaded node is often insufficient. Audit all shared resources.

### 17.8. Unbounded Queues

Unbounded queues merely delay failures and can exhaust storage. Enforce backpressure, TTLs, quotas, and DLQs.

### 17.9. Health Checks Depending on Every Service

An optional dependency failure can pull every instance out of rotation. Readiness should reflect ability to serve core functionality.

### 17.10. Testing Only Happy Paths

A system may work fine when every dependency is healthy yet collapse when one slows down. Test timeouts, saturation, retries, duplicates, and recovery.

## 18. Process for Evaluating Both Kinds of Independence

When reviewing a component or system, perform two separate passes.

### 18.1. Design Independence Review

1. Identify owned responsibilities and data.
2. Check whether APIs/ports reflect caller needs.
3. Look for imports, queries, or data types leaking implementations.
4. Check dependency direction and dependency cycles.
5. Assess blast radius when schemas or implementations change.
6. Confirm implementations can be swapped via adapters/fakes without editing policy code.

### 18.2. Runtime Fault Isolation Review

1. Map call paths and synchronous/asynchronous dependencies.
2. Identify failure domains and shared resources.
3. Set timeouts and deadlines on critical paths.
4. Bound concurrency, pools, queues, and quotas.
5. Select retries, idempotency, and circuit breakers.
6. Define fallbacks or graceful degradation aligned with data semantics.
7. Design health checks, metrics, logs, and traces.
8. Test failure modes and recovery capability.

### 18.3. Combined Evaluation

After both passes, ask:

- Does an implementation change force multiple consumers to change?
- Can a runtime fault exhaust another component's resources?
- Do components inadvertently share the same failure domain?
- Do contracts accurately report status when dependencies are unavailable?
- Do fallbacks preserve business correctness?
- Can the system recover without coordinated fleet-wide redeploys?

## 19. Review Checklist

**Design Independence**

- [ ] Does each component have clear responsibilities and ownership?
- [ ] Do callers depend on stable contracts rather than implementations?
- [ ] Are internal schemas, models, exceptions, and state kept from leaking?
- [ ] Do internal changes avoid forcing unrelated consumers to edit?
- [ ] Can implementations be tested and swapped via adapters?

**Runtime Fault Isolation**

- [ ] Do dependencies have suitable timeouts and deadlines?
- [ ] Are resources bounded by dependency or workload type?
- [ ] Are bulkheads present for tasks prone to saturation?
- [ ] Do circuit breakers classify errors accurately?
- [ ] Are retries bounded with backoff, jitter, and idempotency?
- [ ] Do queues enforce backpressure, TTLs, and DLQs?
- [ ] Do fallbacks preserve business semantics?
- [ ] Do health checks avoid taking down the whole system over optional dependencies?
- [ ] Are metrics, logs, and traces covering latency, errors, and saturation?
- [ ] Are fault injection and recovery tested?

## 20. Key Takeaways

- Design independence limits the impact of changes to source code, data, and contracts.
- Runtime fault isolation limits the blast radius when a dependency or resource fails.
- The two concepts are related but do not substitute for one another: interfaces do not isolate runtime faults; separate processes/containers do not create stable contracts.
- Failure domains must be mapped by actual processes, resources, databases, nodes, zones, and dependencies.
- Timeouts, deadlines, bulkheads, and circuit breakers limit wait times and occupied resources.
- Retries require caps, backoff, jitter, and idempotency whenever side effects exist.
- Fallbacks and graceful degradation must preserve business meaning; never convert unknown states into success.
- Queues decouple timing yet still need backpressure, TTLs, DLQs, and backlog visibility.
- Testing must cover both design changes and runtime faults, saturation, and recovery.

A component is truly resilient only when it can evolve cleanly behind clear contracts and constrain blast radius when dependencies fail. Evaluating both axes separately prevents confusing modifiable architecture with runtime fault tolerance.
