# Networking, Data, Testing, and Operational Costs of Choosing Microservices

## 1. Why Is This an Architecture Selection Criterion?

Microservices divide a system into services with relatively independent business boundaries, data, deployment lifecycles, and scaling profiles. This independence is valuable when multiple teams must develop in parallel, one business domain needs to scale differently from the rest, or the organization needs per-service deployment and fault isolation. In return, work that previously happened inside a single process or database becomes network interactions and coordination across multiple components.

Imagine an order-placement flow:

~~~text
Client -> API Gateway -> Order Service
                           |-> Inventory Service
                           |-> Payment Service
                           |-> Order Database
                    -> Event Broker -> Notification Service
~~~

In a **modular monolith**, the Order, Inventory, and Payment modules can call one another in-process; some data updates can share the same transaction. With microservices, each call to another service adds data transmission, timeouts, authentication, connection loss possibilities, API contract versioning, and state handling when one side succeeds and the other fails. Each service also needs to be built, configured, monitored, deployed, and supported during incidents.

Therefore, the architectural selection question is: **is the value of independent deployment, independent scaling, and team boundaries large enough to offset the costs of distribution?** "More services" on its own guarantees neither easier maintenance nor higher throughput.

## 2. Networking Costs: Latency, Reliability, and Traffic

### 2.1. A Remote Call Is More Expensive Than an In-Process Call

An HTTP/gRPC call or message broker exchange typically involves some subset of these steps: connection setup/reuse, TLS, address resolution, serialization/deserialization, network transit, passing through proxies/load balancers, authentication, queuing at the destination, business processing, and receiving the response. Even if each service processes very quickly, total latency can still grow across multiple hops.

A synchronous path can be roughly estimated as:

~~~text
T_request ≈ T_gateway + Σ(T_network_i + T_queue_i + T_service_i)
            + T_serialization + T_other
~~~

This formula is a rough model for **sequential** steps. With parallel calls, the parallel portion's duration depends primarily on the slowest branch plus coordination overhead. Do not simply sum individual p95 values and assume the result is the end-to-end p95; you must measure the actual latency distribution at the user boundary.

Illustrative example: an endpoint has a 300 ms budget. An architect might allocate roughly 20 ms to the gateway, 40 ms to Order, 60 ms to Inventory, 100 ms to Payment, and 80 ms reserve for network/queue variance. This is a **design budget**, not a measurement or performance guarantee. If Payment frequently hovers near 100 ms and occasionally spikes far higher, end-to-end p99 will degrade even when averages look fine.

### 2.2. Dependency Chains Can Reduce Success Probability

If a request requires five sequential calls to succeed, and assuming *each call* succeeds independently with 99.9% probability, the probability that the entire chain succeeds is approximately:

~~~text
0.999 ^ 5 ≈ 99.50%
~~~

This is merely a mathematical illustration showing cumulative impact: in reality, failures can be correlated because services share networks, infrastructure, or brokers. User-facing success must be measured end-to-end, not inferred simply from individual container uptime.

Failure modes to design for upfront include: timeouts; reset connections; DNS or service discovery failures; overloaded upstreams; delayed responses; requests processed on the server where the client never receives the response; and broker redeliveries. In particular, **a timeout does not prove an operation failed**: for example, a payment may already have been recorded on the destination side.

### 2.3. Retries Can Amplify Load

Retries help with transient errors, but if multiple layers retry independently, load escalates rapidly. For example, three layers each attempting up to three sends per operation can generate up to 3 × 3 × 3 = 27 attempts on a downstream dependency in the worst case. When the system is already overloaded, this triggers a "retry storm."

Design principles:

- Set a **timeout/deadline at the start of the request**; every sub-call must fit within the remaining budget.
- Limit retries, paired with exponential backoff and jitter; apply only to recoverable errors and operations safe to repeat.
- Use **idempotency keys** for order creation, stock reservation, or payment capture; receivers must store and check keys to prevent duplicate processing.
- Use **circuit breakers** to temporarily stop calling failing dependencies, **bulkheads** to isolate resources, and **backpressure** to avoid accepting work beyond capacity.
- Choose business-appropriate fallbacks. Returning cached data for a product catalog may be fine, but never guess "payment succeeded" when Payment Service does not respond.

### 2.4. Bandwidth, Network Infrastructure, and Security Costs

Call counts, payload sizes, retries, replication, logs, and cross-zone/region traffic all incur costs. Hypothetical example: 1 million requests/day, each generating three internal calls with an average total payload of 2 KB per call, yields roughly **6 GB/day** of application data before adding headers, telemetry, retries, and other transport overhead. Actual pricing depends on deployment topology, egress policies, cross-zone/cross-region traffic, and cloud providers.

Additional components that may be needed: API gateway, service discovery, ingress, load balancers, TLS/mTLS, certificate rotation, network policies, rate limiting, DNS, and service mesh. Not all are required; each added layer must provide clear value and have an accountable operator.

**How to reduce network costs:** design APIs around business tasks to avoid many fine-grained calls; limit deep synchronous chains; batch data sensibly; paginate and bound payloads; reuse connections; cache appropriately; co-locate tightly communicating services; consider async messaging when an immediate answer is unnecessary. Also measure p50/p95/p99 latency, throughput, error rate, retry rate, and traffic per dependency.

## 3. Data Costs: Ownership, Consistency, and Cross-Service Queries

### 3.1. Each Service Owns Its Data

Service boundaries are only truly independent when data and schema-change authority have clear owners. Order Service should not directly update Payment Service's tables. If all services still read and write freely across a shared database, splitting source code into multiple deployments has not eliminated coupling.

Data ownership introduces new costs:

- Each team must manage schema migrations, backups, restores, capacity, indexing, and data security within its ownership scope.
- A cross-domain `JOIN` can turn into API calls, read-model construction, or event synchronization.
- Aggregate reporting, search, and analytics may require dedicated data pipelines; replicated data needs refresh, reconciliation, and drift-handling mechanisms.
- The system must clearly define the authoritative source for every attribute, rather than keeping multiple writable copies.

One service does not require one separate database server. The same infrastructure cluster can be used with separate schemas and access permissions, provided services cannot arbitrarily manipulate one another's data. The choice depends on isolation requirements, complexity, and operational capability.

### 3.2. Distributed Transactions Instead of Local Transactions

Within one process and one database, an operation like "create order + deduct inventory + record payment" can be expressed easily in a single transaction. When three services own three data stores, there is no default ACID transaction spanning the whole flow. Using distributed transactions/2PC can create tight coupling, increase latency, and complicate recovery; they usually require very careful scrutiny before adoption.

A common approach is a **Saga**: each step commits a local transaction; if a later step fails, compensating actions aligned with business semantics are triggered.

~~~text
1. Order creates a PENDING order.
2. Inventory attempts to reserve stock.
3. Payment attempts to authorize payment.
4. If required steps succeed: Order transitions to CONFIRMED.
5. If Payment fails: Inventory releases reservation; Order transitions to FAILED.
~~~

Distinguish **compensation** from a database rollback: issuing a refund, canceling a reservation, or sending a correction notice can take time and can fail on its own. You cannot assume the external world snaps back to its initial state instantaneously.

For some workflows, reduce synchronous steps: persist an initial state, emit an event, track progress, and return an in-progress status to the user. However, UX must be transparent: `PENDING` does not mean `SUCCESS`.

### 3.3. Outbox, Duplicate Delivery, and Idempotency

If a service writes to its database and publishes an event in two separate operations, states like "database committed but event not sent" or vice versa can occur. **Transactional Outbox** persists business data and the event record in the same local transaction; another process relays the event to the broker.

~~~sql
BEGIN;

INSERT INTO orders (id, status)
VALUES (:order_id, 'PENDING');

INSERT INTO outbox (event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderCreated', :payload);

COMMIT;
~~~

The relay worker may resend an event if it does not receive an acknowledgment. Consumers must therefore handle duplicates safely—for instance, using an **inbox/processed_events** table with a unique `event_id` constraint, or conditional updates. Practical systems generally target **at-least-once delivery + idempotent consumers**; do not assume a broker guarantees "exactly-once processing" across databases and external side effects.

You also need safeguards against lost events, dead-letter queue handling, bounded retries, consumer lag monitoring, replay, and recovery procedures for data drift.

### 3.4. Eventual Consistency and User Experience Design

If Inventory emits a `StockChanged` event to update Catalog's read model, the two datasets can diverge for a period of time. Define clearly:

- **What information must be immediately consistent?** For example, never oversell reserved stock; never record duplicate payment transactions.
- **What information can tolerate delay?** For example, view counters, near-real-time revenue dashboards, or confirmation emails.
- **What delay is acceptable?** For example, the system might target a percentage of updates appearing within a few seconds; measure and validate against product needs.
- **What does the user see while waiting?** A `PENDING` status, progress indicator, safe retry option, transaction ID lookup, and notification upon completion.

Critical business invariants must be enforced at the owning service using local transactions, unique constraints, version checks, or reservations. Do not stake overall correctness on the assumption that events always arrive in order and exactly once.

### 3.5. Versioning and Data Evolution

When one service deploys a new API or schema before others, the release must remain compatible with older consumers during the transition window. For APIs, apply additive changes first and remove old fields later; for database migrations, use **expand → migrate → contract**. For events, document schemas, field semantics, versions, optional/null rules, and consumer behavior when encountering unsupported versions.

Data cost is not just storage pricing; it is the ongoing effort to guarantee ownership, correctness, recovery, and long-term evolution.

## 4. Testing Costs: Version Combinations and Failure Scenarios

### 4.1. Why Does Testing Become More Complex?

In a monolith, many integration tests run against one artifact and one test database. With microservices, outcomes can depend on versions of multiple services, network configuration, brokers, data states, and asynchronous timing. A "happy path" passing on a developer's laptop does not prove the flow behaves correctly when responses are lost, brokers lag, or a deployment is mid-upgrade.

With many independently deployed services, theoretical version combinations explode rapidly. However, you do not need to run E2E tests for every combination; control compatibility with contracts, rollout strategies, and testing at the right layers.

### 4.2. Test Pyramid Layering to Manage Cost

| Layer | Objective | Example in order flow |
| --- | --- | --- |
| Unit/domain | Fast, stable verification of business rules without networking | Disallow confirming an order without reserved inventory |
| Component/service | Verify API, persistence, and event handling within one service | Order saves `PENDING` and outbox record in the same transaction |
| Contract | Confirm producer/consumer agree on requests, responses, and event schemas | Payment still accepts existing fields sent by Order |
| Integration | Verify interactions with DB, broker, auth, and real services in narrow scope | Duplicate event still reserves stock only once |
| End-to-end | Verify a few critical business flows from the client side | Create order → reserve stock → pay → confirm |
| Reliability/performance | Measure behavior under faults, high load, latency, and packet loss | Payment times out after charging; retry does not double-charge |

A pragmatic strategy keeps most rules in unit/component tests, uses contract tests at interaction boundaries, retains only high-value E2E tests, and runs targeted failure tests. Excessive E2E tests are slow, flaky, and make pinpointing the failing service difficult.

### 4.3. Scenarios That Must Be Simulated

Within the order workflow, test at minimum these high-impact business scenarios:

1. Inventory reports out-of-stock before Payment is called.
2. Payment returns an explicit failure response.
3. Payment succeeds, but the response to Order is lost or times out.
4. An event is delivered twice; the consumer restarts mid-processing.
5. Two concurrent requests attempt to order the last remaining stock.
6. Events arrive out of order, late, or land in a dead-letter queue.
7. A new service version runs alongside an old version during a rolling deployment.
8. A new schema must read data written by the previous version.
9. The broker goes down temporarily; outbox records accumulate and drain once connectivity recovers.

The key is not cramming all of these into one giant E2E test. Assign each risk to the cheapest test layer capable of catching real bugs, use repeatable test data, and establish clear resource cleanup.

### 4.4. Test Environments Are Also a Cost

Frequently overlooked expenses include running databases/brokers/containers in CI, spinning up ephemeral environments, seeding valid data, managing test credentials, mocking third-party services, coordinating test data across teams, debugging flaky tests, and waiting on pipelines. Performance testing requires production-like environments to avoid misleading conclusions, along with load-generation and observability costs.

Do not take "each service's own tests are green" as proof that the end-to-end flow is safe. A service meeting quality within its own walls and cross-service interactions are two distinct concerns requiring separate evidence.

## 5. Operational Costs: More Deployment Units, More Failure Points

### 5.1. Infrastructure and Deployment Lifecycle

Each service requires at least one set of decisions around build artifacts, images, secrets, per-environment configs, versioning, deployment, rollback, capacity, health checks, and backup/restore if stateful. As service count grows, costs of CI/CD, service catalogs, provisioning, certificates, network policies, namespaces, logging, and access management also grow.

Independent deployment is only real if parties preserve compatible contracts and avoid forced simultaneous releases. If changing one field requires editing six services, scheduling a synchronized deploy, and altering the same database, the benefits of deployment independence shrink dramatically.

Commonly needed strategies include rolling/canary deployments, feature flags, backward compatibility, phased schema migrations, and rollbacks that do not corrupt data written by the newer version.

### 5.2. Observability Becomes a Baseline Requirement

When a request traverses multiple services, individual container logs cannot explain the full incident. The system should have:

- **Metrics:** traffic, error rate, latency, saturation; plus queue depth, consumer lag, DB connection pools, retry rates, and overdue `PENDING` tasks.
- **Structured logs:** timestamp, service/version, trace ID, request/correlation ID, and relevant business keys; avoid logging passwords, tokens, payment details, or unnecessary PII.
- **Distributed tracing:** linking spans across gateway, Order, Inventory, Payment, and broker to see which path adds latency or errors.
- **Experience-based alerts:** based on order-flow SLIs/SLOs (completion rate, latency, age of `PENDING` tasks), avoiding alerts based solely on CPU or "container alive."

Telemetry also carries cost: collection, storage, indexing, egress, sampling, retention, and analysis time. High-cardinality labels—such as attaching `user_id` or `order_id` to metrics—can cause costs to surge; use traces/logs for high-cardinality identifiers.

### 5.3. On-Call, Incident Response, and Team Accountability

In a distributed system, what looks like a simple user-facing error may stem from a gateway timeout, broker backlog, database deadlock, API version mismatch, or a service emitting invalid events. Operations teams need dependency maps, runbooks, shared dashboards, and clear ownership boundaries.

Effective incident response must quickly answer: which service is failing, what is the user impact, which requests are stuck, is replay or compensation required, what rollback action is safe, and who owns data recovery. Rehearse backup restores, broker outages, and cross-zone disconnects proportionally to system risk. Having many services without capable operations/observability often increases MTTR.

### 5.4. Security and Governance

More internal connections mean more machine identities, policies, API authorization rules, secrets to rotate, and audit trails. Do not treat the internal network as implicitly trusted: enforce service-to-service authentication/authorization, least-privilege data access, and encryption in transit per actual requirements. Service meshes or platforms can reduce repetitive toil, but they themselves require expertise, upgrades, and troubleshooting.

## 6. Assessing Total Cost of Ownership (TCO)

Do not count only server bills. A qualitative/quantitative model for decision-making looks like:

~~~text
TCO_microservices
  = compute + storage + network + broker/gateway
  + CI/CD + observability + security/platform
  + development/testing + operations/on-call
  + incident, recovery, and cross-team coordination costs
~~~

At the application level, compare **incremental costs** against a modular monolith at the same load, availability, and business requirements. Include both upfront platform-building investment and ongoing maintenance costs; avoid comparing "microservices with full monitoring" against "an unmaintained monolith."

| Dimension | Modular monolith | Microservices |
| --- | --- | --- |
| Inter-component calls | Primarily in-process | Network, serialization, timeouts, retries |
| Business transactions | Can use single-database transactions | Usually requires local transactions, Sagas/compensation |
| Data queries | Internal JOINs are more convenient | Data ownership, read models, sync/denormalization |
| Testing | Fewer deployment combinations | Contract, integration, and failure testing become critical |
| Deployment | Fewer release units | Many pipelines, configurations, and versions |
| Monitoring | Still requires logs/metrics | Requires stronger correlation and distributed tracing |
| Scaling | Usually scales the whole app or extracts harder modules | Can scale per service when boundaries are sound |
| Teams | Coordinate within the same codebase/artifact | More autonomous when ownership and contracts are stable |

### 6.1. Example of Framing Cost Assumptions

Suppose a system has 6 services, one broker, and two database clusters. Monthly, instead of asking "how much does each container cost?", collect at least:

- Total user requests and average/worst-case internal hops; billable cross-zone traffic and retry rates.
- Baseline CPU/memory, peak hours, and minimum replicas for fault tolerance; overprovisioning margin.
- Storage capacity, replicas, backups, logs/traces, retention periods, and retained event data.
- Average CI duration, number of active environments, time to release a change, and number of components updated together.
- Engineering hours spent on platform support, testing, incident investigation, data recovery, and dependency management.
- Business SLOs: order p95/p99, checkout success rate, recovery time, and independent deploy count.

Without specific cloud pricing or load profiles, you cannot assign a single reliable TCO figure. Use these variables to establish a baseline, measure a proof of concept at realistic scale, and update assumptions as workloads evolve.

### 6.2. Which Costs Are "Worth Paying"?

Additional costs can be justified if they deliver one or more measurable benefits:

- The Payment team needs independent releases without waiting for the entire application, and contracts remain compatible.
- Notification has a vastly different event load from checkout and needs separate scaling/queuing to protect the ordering path.
- Failures in a non-critical block are isolated and cannot bring down core business flows.
- Data boundaries and business ownership are stable enough for teams to reduce development conflicts.
- Security or compliance isolation genuinely demands partitioning responsibilities.

If these needs are not yet present or the team lacks distributed-systems operational capability, starting with a modular monolith with clear module boundaries usually lowers costs while keeping future service extraction open.

## 7. Practical Decision Rules

Before choosing or extracting another microservice, answer five groups of questions:

**Business boundaries.** Is there a clear bounded context owning its own data and rules? Or are "services" merely split by controller/repository while still cross-calling constantly? If an operation always needs tight transactions across multiple components, boundaries may be too granular.

**Independence need.** Does the service differ enough in change rate, scaling needs, SLAs, security, or owning team? How many components still have to deploy together on each change?

**Networking and correctness.** How many synchronous hops lie on the critical path? Are timeouts and retries bounded? Do payment/order flows guarantee idempotency, compensation, and clear pending states?

**Testing and operations.** Are contract tests, automated pipelines, correlation-ID logs, metrics/SLOs, tracing, backup/restore, runbooks, and on-call owners in place? If not, is there a plan and budget before increasing service count?

**Measurable benefit.** Is the target outcome shorter deployment lead time, higher change frequency, reduced blast radius, faster recovery, lower scaling cost, or better team efficiency? Set targets and measure before/after; do not just count services.

A key warning sign to re-evaluate is a **distributed monolith**: multiple deployments with tight runtime and release coupling. It pays most of the costs of microservices without achieving corresponding autonomy.

## 8. How to Reduce Risk During Transition

1. **Measure the current architecture's baseline:** throughput, p95/p99, error rates, build/deploy times, incident counts, infrastructure costs, and difficulty of cross-module feature changes.
2. **Clarify domains and data ownership:** identify invariants, transaction boundaries, API/event contracts, and data needing strong consistency. Consider strengthening the modular monolith first.
3. **Extract the service with the clearest justification:** prioritize boundaries with few synchronous calls, distinct release/scaling speeds, or strong isolation needs; avoid splitting everything at once.
4. **Add baseline capabilities before scaling out:** timeouts/deadlines, idempotency, tracing, health/metrics, contract tests, automated deployment, rollbacks, and runbooks.
5. **Test under realistic load and deliberate failures:** measure end-to-end p95/p99, retry amplification, backlogs, consistency lag, telemetry costs, and recovery times; verify "succeeded but response lost" states.
6. **Re-evaluate with measurements:** if costs rise while independent deploys, fault tolerance, or change velocity fail to improve, consolidate boundaries or keep functionality in the monolith.

Not all cross-service communication should become event-driven; async reduces temporal coupling but increases state complexity, debugging difficulty, and consistency challenges. Use it only where business semantics fit.

## 9. Applied Scenario: Choosing an Architecture for Checkout

A team has an e-commerce application where orders spike during promotional hours, while content updates and reporting have low traffic. The team weighs three options:

**Option A — Modular monolith:** Order, Inventory, and Payment are clear modules in the same artifact; the database enforces appropriate schema/permission boundaries. Choose when the team is small, synchronous transaction needs are high, traffic is moderate, and a platform for distributed tracing/on-call is not yet ready. Background workers for email or background tasks can still be separated when needed.

**Option B — Extract Notification first:** Checkout retains a simple transaction boundary; post-commit, an event is published via an outbox to send notifications asynchronously. The benefit is that Notification scales and fails independently. Costs incurred include the broker, outbox, idempotent consumers, queue monitoring, and retry/dead-letter handling.

**Option C — Independent Order, Inventory, and Payment:** Choose when ownership boundaries are clear, teams need separate releases/scaling, and the organization accepts the costs of Sagas, contract testing, observability, network failures, and reconciliation. Before implementing, map Order/Payment/Reservation states, specify the final state authority, and define deadlines, retries, compensation, and pending UI states.

Regardless of option, test a hard scenario: Payment authorized the charge, but the response was lost in transit. The system must have a transaction/idempotency key, query or reconcile state, avoid duplicate authorizations, and report a definitive outcome to the user only with evidence. This illustrates that architectural selection quality lies in handling failure states properly, not just drawing service diagrams.

## 10. Key Takeaways

- Microservices trade internal calls for distributed communication, adding latency, traffic, timeouts, and failure modes; minimize hops and measure latency across the full user journey.
- Splitting data by owner enables autonomy, but makes transactions, cross-domain queries, replication, and eventual consistency harder; use appropriate invariants, Sagas/outbox, and idempotency.
- Testing must protect API/event contracts and real-world failures like duplicates, timeouts, partial success, and version skew; more E2E tests do not automatically mean safer systems.
- Operations require automation, tracing, metrics/SLOs, runbooks, security, and clear ownership; human and incident costs often exceed the container costs visible on cloud bills.
- Compare **total cost and measurable benefit** against a modular monolith. Accept distributed complexity only when business, organizational, and operational needs truly justify it.