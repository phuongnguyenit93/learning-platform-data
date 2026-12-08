# Call Graph Analysis and Circular Dependency Risks in Microservices

## 1. Lesson Objectives

In a microservices system, each service may have an independent codebase and deployment pipeline yet still depend on several other services when executing a business request. A simple endpoint at the API Gateway can trigger a chain Order → Inventory → Pricing → Promotion → Customer, which then calls back into Order. This complexity is often hard to spot just by browsing repository structures or deployment diagrams.

A **service call graph** models services and the communication relationships among them. Analyzing this graph helps answer:

1. Which services does a request traverse, and how many synchronous calls sit on the critical path?
2. Which services depend on which others in terms of runtime, data, contracts, and deployments?
3. Do **dependency cycles** such as A → B → C → A exist? Are they synchronous calls, asynchronous event flows, or source-code dependencies?
4. If one service slows down or becomes unavailable, which requests and services are affected?
5. Which edges can be removed, reversed, converted into events, replaced with projections, or merged into a single business boundary?

The practical goal is building an **evidence-backed map of communication relationships**, identifying bottlenecks, and prioritizing boundary redesigns that eliminate unnecessary dependencies. Not every cycle is a bug; what must be evaluated is **degree of coupling, recoverability, and business impact**.

## 2. Call Graph Concepts

### 2.1. Directed graphs

Model the system as a directed graph $G = (V, E)$:

- **V (vertices):** nodes, typically services, modules, or operations depending on analysis granularity.
- **E (edges):** directed edges; A → B means A initiates a call or creates a communication dependency toward B under the graph’s definition.
- **Path:** a sequence of edges connecting a starting node to a target node.
- **Cycle:** a directed path returning to its starting vertex, such as A → B → C → A.
- **Strongly Connected Component (SCC):** a subset of vertices where every vertex can reach every other vertex via directed paths. An SCC with two or more vertices contains at least one cycle.
- **DAG (Directed Acyclic Graph):** a directed graph containing no cycles, permitting topological ordering.

Example graph:

```mermaid
flowchart LR
    Gateway["API Gateway"] --> Order["Order"]
    Order --> Inventory["Inventory"]
    Order --> Payment["Payment"]
    Inventory --> Catalog["Catalog"]
    Payment --> Fraud["Fraud"]
    Fraud --> Customer["Customer"]
```

In this example, Gateway depends on Order; Order depends on Inventory and Payment. **The path from Gateway to Customer** can contribute to request latency if those edges are synchronous calls and Customer’s result sits on the critical path.

A large system can have multiple kinds of graphs. Define vertices and edges upfront to avoid wrong conclusions.

### 2.2. Choosing the right vertex granularity

| Granularity | Vertices represent | When to use |
| --- | --- | --- |
| Service-level | Order, Payment, Inventory | Analyze cross-service coupling, blast radius, ownership |
| API operation-level | POST /orders, POST /payments/authorize | Find actual per-endpoint call cycles; analyze latency |
| Module/package-level | order.application, inventory.client | Find compile-time dependencies inside a repository |
| Business-process-level | ReserveStock, AuthorizePayment, ConfirmOrder | Inspect business workflows, intermediate states, and compensations |
| Data dependency-level | Reading/writing a data source, event projections | Spot shared databases, cross-queries, and sources of truth |

Never infer that a loop in a business process is always a request/response loop. For example, a payment workflow may have a retry or compensation step returning to a prior state; that is controlled business logic. By contrast, **an A → B → A request before the initial request finishes** is a far more dangerous signal.

### 2.3. Edge type matters as much as edge direction

For each edge, record at least:

| Attribute | Example | Meaning |
| --- | --- | --- |
| Source → Target | Order → Inventory | Caller and callee |
| Protocol | HTTP, gRPC, Kafka event, AMQP | Transport mechanism |
| Mode | Sync, async | Whether caller waits immediately for a result |
| Operation / event | POST /reserve, StockReserved | Basis for determining semantics |
| Frequency | 120 requests/s | Edge hotness |
| Latency | p50 20 ms, p99 280 ms | Impact on latency budget |
| Error / timeout rate | 0.3% / 0.1% | Reliability assessment |
| Retries | Max 2 retries with backoff | Load amplification risk |
| Business criticality | Required for checkout | Failure impact |
| Owner and contract | Inventory team, API v2 | Accountability and change scope |
| Cardinality / fan-out | 1 request calls B 10 times | Sign of chatty communication |

Labeling edges prevents misreading diagrams that show only bare arrows.

## 3. Distinguishing Dependency Types

### 3.1. Synchronous call dependency

A sends a request to B and waits for a response before continuing. When B is slow, A’s threads, connections, CPU, or time budget can be tied up. If B is unavailable, A needs timeouts, fallbacks, or error responses.

For example, Order calls Inventory.reserve before returning an order placement result. If business rules require knowing immediately whether stock was held, this call has justification. Yet if Order calls Pricing 20 times to price individual order lines, that is likely unnecessary coupling and fan-out.

### 3.2. Asynchronous dependency via broker

A emits an event; B consumes it later, usually without A waiting for B’s processing. Example: OrderConfirmed → Notification and Analytics.

Event relationships are still dependencies, though they do not necessarily create **runtime blocking dependencies** like HTTP. Draw distinct edge styles or separate graphs:

```mermaid
flowchart LR
    Order["Order"] -. "OrderConfirmed event" .-> Notification["Notification"]
    Order -. "OrderConfirmed event" .-> Analytics["Analytics"]
    Order --> Payment["Payment API"]
```

What needs analysis here is schema compatibility, event ordering, duplicates, lag, replays, and event feedback loops—not just single synchronous request latency.

### 3.3. Data dependency

A reads directly from B’s database, or multiple services UPDATE the same table. This may never show up in service-to-service tracing, yet it creates strong coupling around schemas, migrations, and ownership.

If Order reads Inventory’s stock table directly, an Inventory schema change can break Order without any API call. An HTTP communication graph alone therefore underrepresents architectural dependencies.

### 3.4. Build/deploy and library dependency

A depends on a shared library from B or must deploy alongside B when contracts change. This is compile-time/deployment-time coupling. It may require a different diagram from the runtime request graph.

**A system with an acyclic runtime graph can still suffer lockstep deployments** if contracts lack version compatibility. Conversely, two services calling each other do not automatically share compile-time version coupling if API boundaries stay stable.

## 4. Why Do Circular Dependencies Matter?

### 4.1. Synchronous call cycles can amplify latency and failures

Consider the cycle:

```mermaid
flowchart LR
    Order["Order"] --> Payment["Payment"]
    Payment --> Risk["Risk"]
    Risk --> Order
```

An inbound request to Order calls Payment; Payment calls Risk; Risk calls back into Order to check status. If Risk hits a read-only Order endpoint that is handled independently, the program will not necessarily recurse infinitely. Still, the system now has a **runtime dependency cycle** making paths hard to predict—especially if that endpoint can lead back to the originating endpoint.

Risks include:

- **Request loops / recursion:** an endpoint responds by re-invoking the original chain; without termination guards or loop-prevention tokens, new calls spawn continuously.
- **Thread/connection starvation:** waiting requests interlock, exhausting pools and lengthening queues.
- **Timeout cascades:** one slow node stalls callers around the cycle, causing cascading timeouts.
- **Retry storms:** each hop retries on timeout; call counts multiply rapidly.
- **Business deadlocks:** A holds a lock or state awaiting B’s confirmation while B waits for A to finish.
- **Hard incident isolation:** multiple teams must debug a single request together and cannot roll back independently.
- **Hard independent deployments:** contract edits in one service require coordinated upgrades across others.

Not every cycle triggers every failure above. Inspect **specific operations, states, concurrency, timeouts, and real execution paths**.

### 4.2. Asynchronous cycles behave differently

Example:

```mermaid
flowchart LR
    Order["Order"] -. "OrderUpdated" .-> Billing["Billing"]
    Billing -. "InvoiceUpdated" .-> Order
```

Two services exchanging events can be a legitimate workflow: Order changes → Billing issues an invoice → Order stores the invoice reference. Yet if Order emits a generic OrderUpdated without distinguishing what changed, Billing processes it again and emits InvoiceUpdated, creating an **event feedback loop**.

To tell valid loops from broken loops, check:

1. Do events express **facts that occurred** rather than vague “object updated” notices?
2. Does each step make a meaningful state change before emitting the next event?
3. Are state machines, versions, idempotency, deduplication, or stopping rules enforced?
4. Does the workflow converge if events arrive duplicated, late, or out of order?
5. Are retry caps, dead-letter queues, and runaway-chain alerts configured?

Asynchrony reduces immediate waiting, yet **does not eliminate data coupling, contract coupling, or event loops**.

## 5. Collecting Data to Build the Call Graph

Never infer the entire call graph solely from architecture docs. Combine **static evidence** with **runtime observation**.

### 5.1. Evidence sources

- **Distributed tracing:** OpenTelemetry and trace stores reveal parent/child spans across services and operations.
- **API Gateway and service mesh metrics:** source-destination connections, traffic volume, p95/p99, errors, and timeouts.
- **Access logs:** service, endpoint, correlation ID, timestamps, status codes, and retry counts if logged.
- **Code search:** HTTP clients, gRPC stubs, service discovery lookups, message producers/consumers, schedulers, and outbound wrappers.
- **Infrastructure configuration:** routing, DNS, ingress, egress policies, broker topics, and subscriptions.
- **Schema/database access:** direct database connections and cross-schema queries invisible to service-call tracing.
- **API/event contract docs:** published endpoints and events, consumers, versions, and semantics.
- **Conversations with owners:** business intent, failure paths, and synchronous waiting rules.

Tracing shows **paths sampled during the observation window**, not proof that every possible flow appeared. Code search may find dead edges no longer called. Combine sources and annotate confidence per edge.

### 5.2. Distinguishing logical edges and physical edges

An event from Order passing through Kafka to Billing can be drawn as:

- **Infrastructure diagram:** Order → Broker → Billing.
- **Business dependency diagram:** Order --OrderConfirmed→ Billing.
- **Synchronous request diagram:** no Order → Billing edge if Order does not wait on Billing.

Mixing these three diagrams without edge labels makes a central broker look like every service depends on every other service. That is a frequent source of **false positives** in cycle detection.

### 5.3. Minimal data per call

An observation table might include columns:

| Field | Example | Purpose |
| --- | --- | --- |
| trace_id | t-123 | Groups spans from the same request |
| span_id / parent_span_id | s-3 / s-2 | Reconstructs the call tree |
| source_service | order | Calling service |
| target_service | inventory | Called service |
| operation | POST /reservations | Distinguishes business flows |
| communication_type | sync-http | Basis for coupling analysis |
| start / duration | 10:00:00 / 48 ms | Critical path and bottlenecks |
| outcome | 200 / timeout | Identifies failure paths |
| retry_attempt | 1 | Checks load amplification |
| business_flow | checkout | Groups by use case |

Redact credentials, tokens, payment details, and personal data from traces/logs; keep sensitive payloads out of high-cardinality labels. Use stable identifiers and protect access to observability data.

## 6. Graph Construction and Analysis Process

### Step 1: Select scope and time window

Define systems, environments, use-case groups (checkout, search, payment), observation window, and load conditions. Plot rare paths separately—such as retries, batch jobs, or disaster recovery—if they do not appear in normal traffic.

### Step 2: Normalize vertex names

A service may appear under multiple pod names, hostnames, versions, or discovery aliases. Map them to logical names like Order, Payment, Inventory, while retaining version/region/environment in detailed metadata for rollout analysis.

### Step 3: Normalize edges

Create directed edges by operation and connection type. Aggregate multiple calls into one edge only while preserving frequency, latency, error rate, and per-use-case breakdowns. Never rely solely on averages: an edge with low p50 and high p99 can still trigger severe timeouts.

### Step 4: Analyze distinct graph layers

Run at least two separate analyses:

- **Synchronous graph:** HTTP/gRPC/blocking wait calls. Prioritize finding single-request cycles, deep call chains, and high fan-out.
- **Asynchronous graph:** producer-consumer links by event type. Prioritize finding feedback loops, unclear ownership, and non-converging reactions.

To evaluate independent deployability, add an API/schema and shared-database dependency graph. Base conclusions for each dependency kind on its corresponding graph.

### Step 5: Detect SCCs and cycles

Find strongly connected components in the directed graph. SCCs of two or more vertices or self-loops warrant inspection. Then drill down by **operation and trace** to verify whether a cycle actually executes within a request or merely connects unrelated use cases.

### Step 6: Compute paths, depth, and bottlenecks

For each entry point, find critical paths, fan-out, and latency budgets. On graphs with cycles, do not naively compute “longest path” because cycles loop indefinitely; instead **condense each SCC** into a single node to analyze the resulting DAG condensation.

### Step 7: Propose changes and verify

Pick edges with the highest dependency cost, verify data ownership and invariants, and prototype a cycle-breaking design. Compare before/after traces on latency, error rate, retry count, sync edge count, and cross-team coordination overhead.

## 7. Detecting Cycles Using Graph Algorithms

### 7.1. Three-color DFS

In a directed graph, use DFS to detect **back edges**:

- WHITE: unvisited vertex.
- GRAY: vertex currently on the active DFS recursion stack.
- BLACK: vertex completely explored.

Traversing an edge from u to v when v is GRAY proves a directed cycle exists. Since v is an ancestor on the DFS stack, the path from v to u plus edge u → v forms a cycle.

Pseudocode:

```text
for each vertex u:
    state[u] = WHITE

dfs(u):
    state[u] = GRAY
    for v in outgoingEdges(u):
        if state[v] == GRAY:
            report cycle through edge (u, v)
        else if state[v] == WHITE:
            dfs(v)
    state[u] = BLACK

for each vertex u:
    if state[u] == WHITE:
        dfs(u)
```

Complexity with adjacency lists: **O(V + E)** time; O(V) space for state and stack beyond graph storage. DFS answers whether a cycle exists; to group all nodes participating in mutual dependencies, compute SCCs.

### 7.2. Strongly Connected Components (Tarjan or Kosaraju)

Tarjan traverses the graph once, assigning **index** and **lowlink** values to group mutually reachable vertices into SCCs. Kosaraju runs two DFS passes using the reversed graph. Both run in **O(V + E)**.

Example:

```mermaid
flowchart LR
    A["Order"] --> B["Inventory"]
    B --> C["Catalog"]
    C --> B
    A --> D["Payment"]
    D --> E["Fraud"]
    E --> D
    E --> F["Customer"]
```

Cyclic SCCs are:

- {Inventory, Catalog}, due to B → C and C → B.
- {Payment, Fraud}, due to D → E and E → D.

Order and Customer stand alone as single-vertex SCCs (with no self-loops), outside cycles in this example.

**An SCC only proves directed reachability at the model level.** It does not prove an actual request loops infinitely. Drill down to operations and control conditions.

### 7.3. Java sample to detect cycles at the service level

The snippet below takes an adjacency map and returns true if a directed cycle exists. It suits lightweight analysis scripts/CLIs or automated checks:

```java
import java.util.*;

public final class CallGraphCycles {
    private static final int WHITE = 0;
    private static final int GRAY  = 1;
    private static final int BLACK = 2;

    public static boolean hasCycle(
            Map<String, List<String>> edges) {
        Map<String, Integer> state = new HashMap<>();
        Set<String> nodes = new HashSet<>(edges.keySet());

        for (List<String> targets : edges.values()) {
            nodes.addAll(targets);
        }

        for (String node : nodes) {
            if (state.getOrDefault(node, WHITE) == WHITE
                    && dfs(node, edges, state)) {
                return true;
            }
        }
        return false;
    }

    private static boolean dfs(
            String node,
            Map<String, List<String>> edges,
            Map<String, Integer> state) {
        state.put(node, GRAY);
        for (String next : edges.getOrDefault(
                node, Collections.emptyList())) {
            int s = state.getOrDefault(next, WHITE);
            if (s == GRAY) {
                return true;
            }
            if (s == WHITE && dfs(next, edges, state)) {
                return true;
            }
        }
        state.put(node, BLACK);
        return false;
    }

    public static void main(String[] args) {
        Map<String, List<String>> calls = Map.of(
            "Order", List.of("Inventory", "Payment"),
            "Inventory", List.of("Catalog"),
            "Catalog", List.of("Inventory"),
            "Payment", List.of("Fraud"),
            "Fraud", List.of()
        );

        System.out.println(hasCycle(calls)); // true
    }
}
```

This snippet detects **whether a cycle exists**; it does not enumerate every SCC, carry operation/traffic metadata, or avoid stack overflow on very deep graphs without switching to iterative DFS. Its output is meaningful only when fed properly filtered edges (e.g., sync edges only).

### 7.4. Distinguishing detection from verification

Never run cycle detection over an unfiltered “A calls B” list and immediately claim a request loop exists. A might call B in use case X while B calls A in a completely separate use case Y. At the service graph level they form an SCC, yet at the operation graph level no single request loops.

Verification steps:

1. Pick a specific cycle from an SCC.
2. Record source operation → target operation on each edge.
3. Find traces or code paths confirming those operations chain together.
4. Identify termination guards, retries, timeouts, and resources held across calls.
5. Score actual risk; separate **cycle present** from **recursive execution proven**.

## 8. Latency Analysis: Depth, Fan-Out, and Critical Path

### 8.1. Sequential call chains

Suppose API A calls B (40 ms), B calls C (70 ms), and C calls D (60 ms) sequentially. Downstream waiting alone takes roughly 170 ms before local work, network overhead, queuing, and serialization.

As services successively call other services, **end-to-end p99** can degrade far worse than any single service’s p50. Never sum percentiles as a mathematical identity; measure the critical path on representative traces and inspect full-request distributions.

### 8.2. Parallel fan-out

A calls B, C, and D in parallel. When waiting for **all** to finish, wait latency approaches the slowest call plus overhead. Yet end-to-end reliability can be lower than any single component because failure in any mandatory dependency fails the request.

If independent calls have success probabilities of 99%, 99.5%, and 99.8%, the probability all three succeed together is roughly their product (around 98.31%). This assumes independence; in practice, failures often correlate via shared networks, availability zones, or databases.

### 8.3. Chatty communication and cross-service N+1 calls

For example, Order calls Catalog.getProduct per order line. A 40-line order triggers 40 synchronous calls. When a screen lists 100 orders, repeating this pattern generates thousands of requests.

Fixes depend on requirements:

- **Batch API:** fetch multiple product IDs in one request.
- **Business snapshot:** persist confirmed product names/prices on order lines at purchase time.
- **Read projection:** aggregate read data from events.
- **Improve ownership:** move business rules to the data-owning service instead of chattering back and forth for simple decisions.

Not every repeated call is a bug, yet large fan-out on the critical path must be measured.

### 8.4. Latency budgets and timeouts

If an end-to-end request has an 800 ms deadline, downstream calls must receive the **remaining deadline** rather than each layer waiting a full 800 ms. A chain A → B → C where every tier configures a 5-second timeout can keep users waiting far longer than intended.

Requirements:

- Propagate deadlines/cancellations when protocols support them.
- Set timeouts from the latency budget and dependency behavior.
- Bound retries, only when safe/idempotent, with backoff and jitter.
- Apply circuit breakers, bulkheads, queue limits, or load shedding where appropriate.
- Avoid stacked retries at every tier when one tier already retries.
- Never treat circuit breakers as a substitute for removing unsound architectural cycles.

## 9. Common Dangerous Cycle Patterns

### 9.1. Authorization or data lookup cycles

```mermaid
flowchart LR
    Order["Order: Confirm"] --> Customer["Customer: CheckEligibility"]
    Customer --> Order
```

Order calls Customer to verify customer eligibility; Customer calls back into Order to inspect purchase history within the same flow. If the invoked Order endpoint itself depends on Customer, recursion risk arises.

**Fix:** locate decision ownership. Customer can evaluate eligibility from its own data and prior event snapshots; Order checks Order-owned rules. When multi-domain data is needed, consider an application-level process or read model matching freshness requirements.

### 9.2. Holding database locks across network callbacks

Inventory opens a transaction, locks a stock row, then calls Order; Order needs confirmation data by calling Inventory while the first transaction is still open. This causes lock contention or timeouts even without language-runtime deadlocks.

**Fix:** enforce invariants at the owner, keep transactions inside one database, and never hold DB locks across network calls. For cross-service flows, use intermediate states with bounded coordination.

### 9.3. Cascading retry cycles

A calls B, B calls C; when C times out, B retries 3 times and A retries 3 times. One request to A can trigger up to 9 attempts on C, excluding gateway or client retries. If a C → A edge also exists, retry loops and saturation worsen dramatically.

**Fix:** designate which tier retries, enforce overall deadlines, use exponential backoff + jitter, retry budgets, and idempotency keys; measure retry amplification.

### 9.4. Non-converging event cycles

Catalog emits ProductChanged; Search updates its index and emits SearchIndexUpdated; Catalog consumes that event and updates its Product record, causing ProductChanged to fire again even though content did not change.

**Fix:** separate domain events from operational events; emit events only on meaningful state changes; use idempotent consumers, version guards, correlation/causation IDs, and clear authoritative data direction. Events must never re-emit themselves merely upon receiving a sync notice.

### 9.5. Deployment dependency cycles

Service A requires schema v2 from B, B requires schema v2 from C, and C only works when A v2 is live. Even with separate CI/CD pipelines, upgrades cannot complete independently.

**Fix:** expand/contract migrations, backward-compatible contracts, consumer-driven contract tests, versioned event schemas, and transition-window policies. Re-examine responsibility splits if three services constantly change together.

## 10. Real-World Example: Checkout, Payment, and Fraud

Hypothetical system:

- Order holds order status.
- Payment handles authorization/payment attempts.
- Fraud evaluates payment risk.
- Customer stores user profiles.

Initially, the team designed:

```mermaid
flowchart TD
    UI["Checkout API"] --> O["Order"]
    O --> P["Payment"]
    P --> F["Fraud"]
    F --> O
    F --> C["Customer"]
```

A **Payment → Fraud → Order → Payment** cycle can emerge if Fraud calls Order.calculateTotal and that endpoint calls Payment.quoteFee. The system then lacks clear decision ownership over fraud-check inputs.

### 10.1. Responsibility and data breakdown

| Operation | Who owns data/decision? | Feasible communication approach |
| --- | --- | --- |
| Determine discounted order total | Order/Pricing per domain model | Lock a versioned snapshot prior to payment |
| Risk evaluation | Fraud | Fraud receives full payment context; queries Customer only if needed |
| Execute authorization | Payment | Payment calls gateway via outbound adapter |
| Confirm order state | Order | Handles PaymentAuthorized/Declined idempotently |
| Update customer history | Customer or projection | Reacts to committed events; never calls back into active lock chains |

### 10.2. A cycle-breaking design

```mermaid
flowchart LR
    UI["Checkout API"] --> O["Order"]
    O -->|PaymentRequested with total snapshot| P["Payment"]
    P --> F["Fraud"]
    F --> C["Customer"]
    P -. "PaymentAuthorized / Declined" .-> O
```

In this design:

1. Order decides the total and creates an immutable snapshot for the payment attempt.
2. Payment receives full context for Fraud, so Fraud never calls back to Order to finish its decision.
3. Fraud evaluates data from Customer or a feature store with clear ownership and freshness bounds.
4. Payment returns a result or emits an event to Order per sync/async requirements.
5. Order updates state and exposes Pending/Confirmed/Rejected with clear semantics.

**Note:** the Payment → Order event edge still creates a two-way arrow in a logical business interaction graph. However, because Payment does not block waiting on Order during command execution and no recursive request chain remains, **the synchronous wait cycle is broken**. Distinguish the two edge types during analysis.

### 10.3. Alternative: process manager

If checkout is a multi-step long-running flow, introduce **CheckoutProcess** as an application-level orchestrator:

```mermaid
flowchart TB
    Client["Client"] --> Process["Checkout Process Manager"]
    Process --> Order["Order"]
    Process --> Inventory["Inventory"]
    Process --> Payment["Payment"]
    Payment --> Fraud["Fraud"]
    Process --> State[("Workflow state")]
```

The process manager coordinates commands, persists state, and handles failures/compensations. Domain services do not call one another in circles asking “what step comes next?”.

Do not turn the orchestrator into a **God Service** owning every invariant. Order still owns order status, Inventory guards stock invariants, and Payment prevents double charging; the process manager owns **cross-domain progression**, not local domain rules.

## 11. Strategies for Breaking Dependency Cycles

### 11.1. Move decisions to the invariant owner

If A calls B to check a rule while B calls A for data needed by that rule, identify the true owner of the decision and data. Consolidate validation at one service, expose business-meaningful commands/queries, and eliminate ping-pong calls.

### 11.2. Pass required context or snapshots

When B needs an immutable dataset as of the moment A issues a command, pass a **versioned snapshot** in the request or event. For example, Payment receives orderId, amount, currency, pricingVersion, and required metadata.

Include only necessary fields, enforce authentication/authorization, and restrict sensitive data. Avoid copying whole aggregates indiscriminately or treating snapshots as valid for every operation.

### 11.3. Build read models/projections

If A repeatedly calls B just to read display data or non-transactional calculations, A can maintain an event-updated read model. Specify:

- Who is the **source of truth**.
- Acceptable lag and how stale data is communicated.
- How late or out-of-order events are handled.
- Rebuild, backfill, and reconciliation procedures.
- Which rules still require querying the owner for live data.

Read models reduce synchronous coupling in exchange for replication cost and eventual consistency.

### 11.4. Use asynchronous events for post-commit reactions

A emits DomainEvent after a committed change; B processes independently. When reliable emission is required, use transactional outbox and consumer idempotency.

Do not turn every call into an event merely to “erase an arrow” from a diagram. Some use cases require immediate answers, and unmanaged long event chains can be harder to understand than synchronous APIs.

### 11.5. Reshape service boundaries

If two services constantly call each other to enforce the same invariant, change together, and release together, consider merging them into one business boundary or moving the logic to the proper owner. That can be cleaner than adding brokers, caches, or complex sagas.

Do not merge solely upon seeing an SCC: if one service merely reads data from another while domains stay independent and contracts remain stable, changing the read path may suffice.

### 11.6. Separate inbound/outbound ports inside a service

Ports and Adapters manage **internal source-code dependencies**: use cases depend on port interfaces, while adapters implement HTTP/database/broker details. This improves testability and swappability.

However, inverting code dependencies **does not remove runtime request cycles**. If A still calls B and B calls A, naming interfaces PaymentPort or OrderPort does not break the cycle. Actual execution flow or ownership must change.

## 12. Assessing Risk of an SCC

Once an SCC is found, prioritize remediation using measurable criteria:

| Criterion | Lower risk | Higher risk |
| --- | --- | --- |
| Edge type | Async events, conditional reactions | Sync calls waiting on each other on the critical path |
| Frequency | Rare, rate-limited flows | High-traffic hot paths |
| Depth | Few steps, cannot recurse | Long chains capable of re-invoking earlier operations |
| Timeouts/retries | Clear deadlines and retry budgets | Each tier sets long timeouts and retries independently |
| Invariant protection | Clear owner, local transactions | Multiple services committing/locking concurrently |
| Termination guards | State machine, idempotency, version guards | Unbounded event loops or recursion |
| Blast radius | Fallbacks and bulkheads present | Failure in one service cascades across many |
| Ownership | Clear teams and contracts | Frequent coordinated changes/deployments required |
| Observability | Cross-service traces, metrics, alerts | Cannot trace recursion sources |

You can assign **High / Medium / Low** tiers for backlog prioritization, but never substitute a mechanical score for real business consequences. A potential cycle on a payment flow—even at low volume—still merits priority due to financial side effects.

## 13. Metrics to Verify Improvements

| Metric | Meaning |
| --- | --- |
| Cyclic SCC count in sync graph | Footprint of circular dependencies needing review |
| Proven cyclic operation-paths | Filters false positives from coarse service-level graphs |
| Call depth on critical path | Hop depth traversed by requests |
| Average and p95 fan-out | Calls spawned per inbound request |
| Retry amplification | Total downstream attempts / original requests |
| End-to-end p95/p99 | User-facing latency impact |
| Timeout/circuit-open rate | Instability along edges |
| Coordinated releases required | Real deployment independence |
| Event lag/duplicates/replays | Load and risk in async paths |
| Incident recovery time | Isolation and recoverability |

**A lower cycle count** alone does not prove a better architecture. Removing a sync cycle by introducing unacceptable queue lag or making a critical invariant unsafely eventually consistent trades one problem for another. Evaluate both business and operational impact.

### 13.1. Critical-path trace analysis

A trace contains parallel spans. To find latency bottlenecks, examine the dependency chain **that actually blocks the response** rather than summing every span duration, which double-counts parallel work. Parent spans also include child span durations.

When a call retries, separate wait time, backoff, queue time, and network time. A service with low self-time and high wait-time is usually where symptoms surface, not necessarily the root cause.

## 14. Blast Radius Analysis When a Service Fails

Call graphs estimate impact zones by traversing **reverse callers** from a failing service.

Example:

```mermaid
flowchart LR
    Checkout["Checkout"] --> Order["Order"]
    Admin["Admin API"] --> Order
    Order --> Inventory["Inventory"]
    Search["Search"] --> Catalog["Catalog"]
    Inventory --> Catalog
```

If Catalog slows down:

- Search is impacted directly.
- Inventory may be impacted if it calls Catalog synchronously.
- Order and Checkout may be impacted indirectly via Inventory.
- Admin API may also be impacted if its endpoint reaches the Inventory branch.

However, reverse reachability only shows **structural impact potential**. Determining actual impact requires distinguishing required vs. optional edges, fallbacks, caches, circuit breakers, traffic volume, and specific operations.

Add annotations:

- **Required:** request fails without this dependency.
- **Optional:** can be skipped or degraded gracefully.
- **Cached:** stale data within TTL is acceptable.
- **Async:** current request need not wait, though the business process may lag.
- **Bulkhead:** failures stay isolated inside a dedicated pool/resource.

This analysis guides graceful degradation and SLO prioritization for central dependencies.

## 15. Designing Readable Communication Diagrams

In large systems, a single graph with hundreds of nodes and thousands of edges is unreadable. Use layered views:

1. **System context:** major bounded contexts, users, and external systems.
2. **Service graph:** services and sync/async/data dependency types.
3. **Critical flow:** one use case like checkout, focusing on actual operations/paths.
4. **Trace detail:** spans, retries, timeouts, latencies, and outcomes of one request.
5. **SCC view:** showing only cyclic clusters and their involved edges.

Visual conventions:

- Solid lines for synchronous request/response.
- Dashed lines for events or async messages.
- Label edges with explicit event types or endpoints.
- Highlight data reads if a shared database exists.
- Mark service teams as owners, never treating a broker as a business owner.
- Use colors or line weights for traffic/risk if supported, always paired with clear text labels.

**Never draw every event consumer as a synchronous call.** Readers will misread latency and runtime dependencies.

## 16. Integrating Into CI/CD and Architecture Checks

Once an organization maintains a service dependency map, automated checks can enforce rules:

- Warn when a service adds a new outbound dependency.
- Detect new directed cycles among declared synchronous edges.
- Flag call depth exceeding thresholds on use cases with strict latency budgets.
- Detect services connecting directly to another service’s database where prohibited.
- Run contract tests when API/event schemas change.
- Diff dependency manifests before/after releases to spot growing coupling.

Illustrative manifest example:

```yaml
services:
  order:
    synchronous:
      - inventory
      - payment
    publishes:
      - OrderConfirmed
  inventory:
    synchronous:
      - catalog
  payment:
    synchronous:
      - fraud
  fraud:
    synchronous: []
    consumes:
      - PaymentRiskRequested
```

Analysis tools can build a sync graph from the `synchronous` keys and run DFS/SCC. Yet manifests are merely declared documentation: cross-check against traces/code to catch undeclared edges. Alerts should trigger root-cause review rather than blindly forbidding every cycle without classification.

### 16.1. Policies matched to maturity level

**Basic:** maintain diagrams of core services and key use cases; review new dependencies.

**Intermediate:** extract traces/metrics automatically, flag SCCs, track critical paths and fan-out, and compare before/after refactors.

**Advanced:** reconcile declared architecture with runtime graphs, set per-flow thresholds for checkout/payment/search, gate contracts and new dependencies in CI/CD, and alert on major blast-radius shifts.

The more automated the rules, the more accurate **semantics** must be. A conditional event feedback loop cannot be judged reliably by a generic SCC script alone.

## 17. Procedure for Handling a Detected Dependency Cycle

Suppose the dashboard shows SCC {Order, Inventory, Catalog}.

**Step 1: Confirm cycle type.** Filter to production synchronous edges; inspect operations and traces.

**Step 2: Reconstruct the exact call path.** E.g., POST /orders → POST /inventory/reserve → GET /catalog/product → GET /orders/customer-price. Verify whether the final endpoint can lead back to the first, or belongs to an unrelated flow.

**Step 3: Identify what each edge truly needs.** Why does Inventory call Catalog? Which facts must be live, and which data can travel inside a command/snapshot?

**Step 4: Clarify invariants and owners.** If Inventory needs stock rules, keep them in Inventory. If pricing belongs to Pricing/Catalog, Order can lock a price version before reserving; Inventory should not call back to recalculate order totals.

**Step 5: Propose a few viable options.** E.g., pass snapshots, use projections, relocate rules to the right owner, or merge two tightly coupled transactional slices.

**Step 6: Analyze failure paths.** Test timeouts after downstream commits, duplicate requests, stale data, rollback/compensation, and async releases.

**Step 7: Experiment on a narrow slice.** Change one path, monitor p95/p99 latency, call counts, retries, and errors while preserving client contract compatibility.

**Step 8: Update dependency graph and documentation.** Record which cycle was removed, which was accepted under controls, and who owns remaining risks.

Never start by “adding a message broker” before knowing which dependencies are actually needed. A broker only changes transport; invariants and ownership still must be solved.

## 18. Misconceptions and Anti-Patterns

### “Each service deploys independently, so circular dependencies cannot exist”

Independent build/deploy does not prevent runtime dependencies. Service A can still call B while B calls A. Analyze real communication graphs.

### “Whenever A ↔ B appears, merge the services”

Two services may serve completely unrelated use cases or have a valid event cycle. Inspect operations, conditions, ownership, and real impact before deciding.

### “Converting all HTTP to Kafka removes all cycles”

The sync graph has fewer edges, yet if consumers react and emit events back and forth, feedback loops persist. Eventual consistency, duplicate messages, and lag also introduce new challenges.

### “Circuit breakers solve every circular dependency”

Circuit breakers bound wait times and call rates to failing dependencies, yet do not fix an architecture where an endpoint must call back into its own chain to satisfy an invariant.

### “The largest SCC is always the top priority to fix”

A large but rarely executed SCC may carry less risk than a two-node cycle sitting on every checkout and causing timeouts. Prioritize by criticality, traffic, latency, failures, and feasibility.

### “Graphs only need code imports”

Service clients can invoke targets via config, service meshes, dynamic SDKs, brokers, and shared databases. Code imports miss runtime reality, while runtime tracing can miss rare branches.

### “No cycles guarantees a fast, reliable system”

An acyclic DAG A → B → C → D → E can still exhibit high latency and cascading failures. Analyze depth, fan-out, timeouts, retries, bottlenecks, and availability alongside cycles.

### “If A calls B, B becomes responsible for A’s business rules”

Calling for data does not transfer ownership. Business invariants must be guarded in the appropriate bounded context. Many cycles arise because services ping-pong to make a single decision.

## 19. Template for Recording a Circular Dependency

| Field | Example |
| --- | --- |
| ID / name | CYCLE-CHECKOUT-01 |
| Scope | Production / checkout flow |
| Vertices | Order, Payment, Fraud |
| Detailed edges | Order.confirm → Payment.authorize → Fraud.evaluate → Order.getOrder |
| Edge type | Sync HTTP/gRPC |
| Confirmed trace? | Yes/No and sample trace ID |
| Frequency & load | 45% of checkout requests; 80 rps |
| Impact | p99 spikes when Fraud slows; timeout cascades |
| Owner | Order/Payment/Fraud teams |
| Related invariants | Order total, idempotent authorization |
| Root cause | Fraud fetches Order data through a path already dependent on Payment |
| Proposed fix | Pass order snapshot into Payment/Fraud; shorten sync chain |
| Trade-off | Snapshot may age; rules must define price validity window |
| Post-change metrics | Checkout p99, retry count, failure rate, verified cycle count |
| Status | Discovered / Designed / Mitigated / Accepted |

Metrics shown are **illustrative examples**. In project reports, substitute observed numbers and cite the corresponding trace/dashboard sources.

## 20. Checklist When Reviewing Communication Models

- [ ] Graph level clearly chosen: service, operation, process, or data dependency.
- [ ] Sync, async, database, and deployment edges categorized separately.
- [ ] Runtime/tracing evidence gathered for critical flows; unobserved gaps noted.
- [ ] Fan-out, call depth, latency, timeouts, retries, and errors measured per operation.
- [ ] SCCs or directed cycles detected on the appropriate graph layer.
- [ ] For key SCCs, verified whether an actual request loop exists vs. a service-level artifact.
- [ ] Analyzed transactions, locks, and invariants wherever cycles touch write paths.
- [ ] Event loops have explicit guards, idempotency, versioning, and stopping rules.
- [ ] Timeouts, deadline propagation, and retry budgets planned on mandatory sync edges.
- [ ] Clear data/decision owners per service; no arbitrary shared writes or cross-DB reads.
- [ ] Evaluated snapshots, batch APIs, projections, events, or process managers before adding new calls.
- [ ] Blast radius and graceful degradation understood for critical dependencies.
- [ ] Plan to validate gains via p95/p99, error rates, retry amplification, and operational cost.
- [ ] Graphs and contracts updated whenever service boundaries or communication patterns change.

## 21. Practice Exercise

**Scenario:** An e-commerce application has these synchronous edges:

- Checkout → Order
- Order → Inventory
- Inventory → Catalog
- Catalog → Pricing
- Pricing → Order
- Order → Payment
- Payment → Fraud

Additionally, Order emits OrderConfirmed for Notification and Analytics to process asynchronously.

**Tasks:**

1. Construct the directed graph using synchronous edges only.
2. Identify an SCC containing a cycle; list the path from Order back to Order.
3. Suppose Pricing calls Order solely to fetch applied coupons and pending totals. Identify which data should be locked upfront and who owns it.
4. Propose changing one edge to remove the sync cycle; describe trade-offs in data freshness, correctness, and latency.
5. Draw a separate event graph for Notification/Analytics and explain why their latency is excluded from checkout response time if Order does not wait for consumers.
6. List tracing metrics to compare before and after the change.

**Solution hints:**

- The sync cycle is Order → Inventory → Catalog → Pricing → Order; the SCC contains these four services if all edges are active.
- If Order locks an appropriate pricing snapshot, Pricing does not need to call back into an Order endpoint to recompute the decision mid-request. Replace Pricing → Order by passing confirmed data in commands or relocating responsibility.
- Inventory should not need the full pricing workflow if its job is only reserving stock; inspect what Inventory → Catalog genuinely needs.
- OrderConfirmed → Notification/Analytics can be emitted post-commit via an outbox and processed independently, provided business flows tolerate lag and handle duplicates.
- Expected outcome is **reducing impactful synchronous depth and coupling**, not merely recoloring arrows on a diagram.

## 22. Conclusion

Call graphs reveal **how services truly depend on one another in production**. A cycle A → B → C → A is a signal to investigate because it can inflate latency, propagate failures, trigger retry storms, cause resource contention, and block independent changes.

Sound analysis **separates sync from async, observed calls from declared dependencies, and service-level SCCs from operation-level request loops**, combining domain context, data ownership, and runtime measurements to guide decisions.

To break cycles, address root causes: adjust decision ownership, pass intentional snapshots, build read projections, switch to events when semantics allow, use process managers for long flows, or merge overly entangled responsibilities. Keep timeouts, retry budgets, idempotency, and tracing as operational safeguards. **A healthy communication architecture is one where call flows are explainable, failure states are controllable, and a change never forces unrelated services to change alongside it.**