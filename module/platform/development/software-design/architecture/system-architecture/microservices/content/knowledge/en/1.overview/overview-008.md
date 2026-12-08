# Learning Roadmap and Relationships Between Microservices Topics

## Lesson Objectives

Microservices is a way of organizing a system into services with clear business boundaries that deploy and evolve relatively independently. To understand this architecture, learners must connect multiple topics: domain decomposition, inter-service communication, data ownership, distributed consistency, fault tolerance, observability, security, deployment, and operations.

After this lesson, you should be able to:

1. Order Microservices topics by **prerequisite → next topic → applied capability**, rather than learning disconnected tool names.
2. Explain how a service-boundary decision affects APIs, data, transactions, latency, and team organization.
3. Recognize cross-cutting relationships such as **synchronous communication ↔ fault tolerance**, **data ownership ↔ eventual consistency**, and **independent deployment ↔ automation and observability**.
4. Build a practical learning roadmap of increasing complexity with verifiable deliverables at each stage.
5. Recognize when to consider a modular monolith instead of splitting into Microservices prematurely.

**Scope:** This is a learning map connecting concepts, not an implementation guide for a specific framework. REST, gRPC, message brokers, Docker, or Kubernetes are technology choices for practicing; they do not automatically produce a good Microservices architecture.

## 1. Principle for Choosing a Learning Order

Move from **the problem to solve** to **business boundaries**, and only then to **interactions, data, and operations**. A service does not acquire proper boundaries merely by having its own repository, container, or HTTP endpoint.

Four guiding questions:

- **Why split?** What pain points does the system face regarding team size, release velocity, scaling limits, reliability, or domain independence?
- **Where to split?** Which business capabilities have sufficiently distinct data, rules, and change rates to own a boundary?
- **How do parts collaborate?** Which operations need immediate responses, which accept asynchronous handling, and how does state stay synchronized?
- **How do we know the system works properly?** When the network slows down, a service fails, events arrive twice, or a new version deploys, how do we observe, test, and recover?

A good roadmap revisits these questions at every stage. Learning tools before architectural decisions often produces a distributed system that remains as tightly coupled as a monolith.

## 2. Knowledge Dependency Map

~~~mermaid
flowchart TD
    A["Context, quality goals, and modular monolith"] --> B["Domain modeling, bounded context, service boundaries"]
    B --> C["API contracts, synchronous / asynchronous"]
    B --> D["Data ownership and business invariants"]
    C --> E["Multi-service workflows, saga, events, and consistency"]
    D --> E
    C --> F["Timeouts, retries, idempotency, and fault tolerance"]
    E --> F
    C --> G["Logs, metrics, traces, and contract testing"]
    E --> G
    F --> G
    B --> H["Packaging, configuration, deployment, and delivery"]
    F --> H
    G --> H
    H --> I["Security, operations, SLOs, architectural evolution"]
    G --> I
    I -. "Production feedback" .-> B
~~~

Read the diagram in two directions:

- **Dependency direction:** You cannot design a meaningful saga without knowing which service owns which data and business rules; you cannot pick a safe retry strategy without knowing whether an operation can run repeatedly.
- **Feedback direction:** Once operating, traces, latency metrics, communication errors, and deployment frequency may reveal that initial service boundaries were suboptimal. Architecture must evolve based on evidence.

**Cross-cutting threads** start early and deepen over time: testing, security, observability, contract change management, deployment automation, cost management, and operations. They are not "the final chapter" bolted on after the system is finished.

## 3. Seven-Stage Learning Roadmap

### Stage 1 — Understanding Architectural Problems and Alternatives

**What to learn**

- System architecture, functional requirements, and quality attributes: availability, latency, throughput, deployment independence, maintainability, and cost.
- Differences among monolith, **modular monolith**, and microservices: code boundaries, process boundaries, data boundaries, and operational costs.
- Coupling/cohesion: the more two components must change together, the higher the risk that splitting them into two services creates complex communication and coordination.
- Trade-offs: extracting services brings autonomy at the expense of networking, observability, deployment, distributed data, and failure handling.

**Practice task:** Pick an e-commerce system with Catalog, Order, Inventory, and Payment. Write one page describing the context, number of teams, release cadence, independent scaling scenarios, and quality goals. Propose keeping a modular monolith or extracting services with verifiable reasoning.

**Stage gate:** You can explain *why* Microservices are or are not needed without citing "wanting to use Kubernetes."

**Connection:** Architectural decisions in this stage serve as the yardstick for evaluating every boundary and tool in later stages.

### Stage 2 — Defining Service Boundaries from the Business Domain

**What to learn**

- Strategic Domain-Driven Design (DDD): domain, subdomain, **bounded context**, ubiquitous language, and context maps.
- Business capability: cohesive business work with relatively stable goals and rules, contrasted with splitting purely by database tables or controller/service/repository layers.
- Aggregates and business invariants: which rules must hold within one local transaction, and who is accountable for enforcing them.
- Service ownership: one team owns a service's contracts, data, deployment, and operational quality; avoid multiple teams editing one domain without clear boundaries.

**Practice task:** Draw a context map for Catalog, Order, Inventory, and Payment. For each context, note responsibilities, authoritative data, business rules, exposed events or APIs, and required dependencies. Check whether a payment policy change forces edits in inventory code.

**Stage gate:** Each service has a clear mission, owns specific data, and can explain business scenarios without referencing raw technical table layouts.

**Connection:** **Business boundaries dictate communication contracts and data ownership.** If a boundary cuts across an invariant requiring immediate atomicity, later stages will be forced to "patch" over it with expensive distributed mechanisms.

### Stage 3 — Inter-Service Communication and Contract Design

**What to learn**

- **Synchronous** communication (HTTP/REST, gRPC): suitable when the caller needs an immediate result; must account for timeouts, network errors, latency chains, and runtime coupling.
- **Asynchronous** communication (messages/commands/events): suitable for deferred tasks, event integration, reducing simultaneous uptime requirements; introduces lag, duplicates, out-of-order delivery, and broker operations.
- Distinguish **commands** (requests to perform an action) from **events** (facts that occurred). An event is not a promise that all receivers have finished processing.
- API contracts, schemas, forward/backward compatibility, versioning, error handling, pagination, and resource identifiers.
- API Gateway/BFF and service discovery: entry points, routing, endpoint resolution; avoid stuffing core business logic into the gateway.

**Practice task:** Design a REST API to create an order and an event published when the order is created. Document payloads, status semantics, error codes, duplicate-submission prevention, timeouts, and event consumers. Diagram how many services each request calls synchronously.

**Stage gate:** You can explain why an operation should be synchronous or asynchronous, who handles communication failures, and how contracts evolve while older consumers keep running.

**Connection:** Communication style directly affects data consistency in Stage 4 and fault tolerance in Stage 5. Switching from REST to a broker **does not automatically solve** consistency or duplicate problems.

### Stage 4 — Data Ownership and Cross-Service Consistency

**What to learn**

- The **database per service** principle in terms of ownership: one service is the sole authority executing rule-bound mutations on its data; storage technologies may vary. Never allow other services to write directly to internal tables.
- Local transactions, aggregate invariants, and the limits of ACID transactions when requests span multiple services.
- **Eventual consistency**: replicas or views can diverge temporarily; define acceptable lag, intermediate states, and how users are informed.
- **Saga**: a workflow of multiple local transactions with coordination steps and compensating actions on failure; distinguish choreography vs. orchestration.
- **Transactional outbox**: persist business changes and pending messages in the same local transaction to reduce "committed without publishing event" risks; relays can redeliver, so consumers must be idempotent.
- CQRS, event sourcing, read models, CDC: conditional supplementary techniques; **not mandatory** for every Microservices system.

**Practice task:** Model the checkout workflow: create Order in `PENDING`, reserve stock in Inventory, confirm payment in Payment, then move Order to `CONFIRMED`. Sketch the payment-failure branch and stock-release compensation. Pinpoint where deduplication is needed and how final state is verified.

**Stage gate:** You can explain what happens when one saga step succeeds and the next fails, design appropriate compensation, and explain why a local database transaction cannot span three independent services.

**Connection:** **Separated data → distributed consistency → saga/outbox/idempotency.** If multiple services constantly need cross-table joins or cross-service transactions, revisit Stage 2 boundaries.

### Stage 5 — Fault Tolerance and Distributed Observability

**What to learn**

- Distributed failures: a service can remain running while responding slowly, packets can drop, or the client cannot tell whether a request completed.
- Timeouts, deadlines, and **bounded retries**; exponential backoff + jitter to avoid traffic storms during outages. Retry only when operation safety and idempotency are clear.
- Circuit breakers, bulkheads, rate limiting, backpressure, queue buffering, load shedding, and graceful degradation.
- Consumer controls: acknowledgments, retry queues, dead-letter queues, controlled replay, and poison-message handling.
- Observability with **structured logs, metrics, and distributed tracing**; propagate request IDs, correlation IDs, and trace context; define SLIs/SLOs and actionable alerts.
- Distinguish health checks from true reliability: a process returning `200 OK` does not prove order checkout completes cleanly.

**Practice task:** Simulate Payment responding slowly, Inventory disconnecting, and the broker redelivering the same event. Measure per-hop latency, trace an order end-to-end, and prove retries do not double-charge or double-deduct inventory.

**Stage gate:** You can answer "where is this order stuck, why, for how long, and how do we recover it?" from telemetry rather than reading a single isolated log file.

**Connection:** **Synchronous calls → timeouts/circuit breakers**; **asynchronous calls → retries/idempotency/DLQ**; **multiple services → cross-boundary traces**. Resilience mechanisms must match the contracts and data semantics from earlier stages.

### Stage 6 — Packaging, Deployment, Configuration, and Security

**What to learn**

- Artifact independence and release lifecycles: builds, tests, container images, per-environment configs, migrations, rollbacks, and version compatibility.
- CI/CD, per-service deployment, rolling/canary/blue-green strategies as needed; contrast true independent deployment against lockstep system-wide releases.
- Containers, scheduling/orchestration, autoscaling, service discovery, ingress, and secret management. Kubernetes can serve as a deployment platform, not a prerequisite for understanding Microservices.
- Authentication and authorization across client–gateway–service; service identity, least privilege, trusted identity propagation, token/certificate management, and transport encryption.
- Operational ownership: who gets paged, who decides rollbacks, who replays events, and who owns the SLO of a business flow.

**Practice task:** Package two or three services and run them in a multi-process/container setup. Deploy a new version of Order while Inventory runs an older version; verify contract compatibility, confirm secrets are absent from source code, and ensure logs/traces remain connected.

**Stage gate:** You have a repeatable build–test–deploy pipeline, know how active configurations are resolved, and can update one service without simultaneously modifying all dependent services.

**Connection:** **Independent deployment depends on stable contracts, strong observability, and rollback plans**; merely having multiple containers does not prove business independence.

### Stage 7 — Testing, Governance, and Architectural Evolution

**What to learn**

- Test pyramid in distributed systems: unit/component tests, integration tests, producer–consumer contract tests, and a targeted set of end-to-end tests for critical journeys.
- Failure testing: timeouts, duplicate events, out-of-order delivery, slow consumers, schema changes, mixed-version deployments, and incident recovery.
- Architecture Decision Records (ADRs), dependency maps, API lifecycles, ownership, logging/tracing standards, and contract deprecation policies.
- Observing real release cycles, cross-team changes, communication overhead, critical-path latency, and operational risks; using that evidence to merge, split, or refine boundaries.
- Techno-economic evaluation: Microservices help teams scale independently while increasing infrastructure, development, security, and operational costs.

**Practice task:** Write an ADR for a decision to "keep a modular monolith," "extract Inventory," or "move status updates to events." Include success criteria, risks, experiment results, and reversal triggers.

**Completion criteria:** You can defend an architectural decision using business needs, coupling metrics, operational measurements, and alternatives—not merely by drawing many service boxes.

## 4. Connections Between Core Topics

| Current Topic | Prerequisite Knowledge | Directly Connected Topics | Diagnostic Connection Question |
|---|---|---|---|
| Service boundaries | Business domain, cohesion/coupling | APIs, data, ownership, teams | If one business rule changes, how many services must be edited? |
| Bounded context | Domain language, local rules | Aggregates, integration contracts | Are two contexts using the same word with two different meanings? |
| Synchronous REST/gRPC | Consumers and contracts | Timeouts, latency chains, circuit breakers | If one dependency slows down, how are user requests affected? |
| Events/messages | Commands/events, schemas | Outbox, deduplication, eventual consistency, tracing | Can events arrive twice or late, and how do consumers handle it? |
| Data ownership | Boundaries and invariants | Saga, read models, CQRS | Who is the source of truth for state and who is allowed to update it? |
| Saga | Local transactions, compensating logic | Orchestration, outbox, idempotency | If step three fails, which prior steps can validly be compensated? |
| Resilience | Failure modes, communication styles | Retry budgets, backpressure, SLOs | Could retries corrupt state or amplify load during an outage? |
| Observability | Cross-service business flows | Metrics, tracing, alerts, incident response | How do you trace one order across the entire processing path? |
| Independent deployment | Compatible contracts, automated tests | CI/CD, rollouts, rollbacks, security | Can one service release while older consumers keep working? |
| Security | Trust boundaries, identity | Gateways, service identity, least privilege | Who authenticates calls and who enforces resource permissions? |
| Contract testing | API/event contracts, versioning | CI/CD, schema compatibility | Could a new producer version break existing consumers? |

**How to use this table:** When studying a new topic, first pick one question from the last column. If you cannot answer it yet, revisit the prerequisite column. Then build a small working proof rather than memorizing a long list of tools.

## 5. End-to-End Example: Ordering, Stock Reservation, and Payment

Suppose a system has three bounded contexts:

- **Order** owns orders and statuses `PENDING`, `CONFIRMED`, `CANCELLED`.
- **Inventory** owns sellable stock quantities and reservation records.
- **Payment** owns payment requests, authorization outcomes, and transaction records.

No service directly writes to another service's internal tables. One design choice is an **orchestrated saga** driven by Order: create order, request reservation, request payment, confirm or compensate. The example below illustrates the flow via messages; production implementations require outbox, message IDs, and deduplication.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Order
    participant B as Message Broker
    participant I as Inventory
    participant P as Payment
    U->>O: Create order + idempotency key
    O->>O: Save PENDING and outbox
    O-->>U: Order ID and PENDING status
    O->>B: ReserveInventory(orderId)
    B->>I: ReserveInventory
    I->>I: Write reservation once
    I->>B: InventoryReserved(orderId)
    B->>O: InventoryReserved
    O->>B: AuthorizePayment(orderId)
    B->>P: AuthorizePayment
    P->>P: Persist outcome by unique key
    P->>B: PaymentAuthorized(orderId)
    B->>O: PaymentAuthorized
    O->>O: Transition to CONFIRMED
~~~

What happens when the system deviates from the happy path?

1. **Inventory out of stock:** Emits reservation-failed result; Order transitions to `CANCELLED` without requesting payment.
2. **Payment declined:** Order issues a command to release reserved stock; Inventory performs an idempotent compensation; Order moves to `CANCELLED` once cancellation rules are met.
3. **Broker delivers duplicates:** Inventory and Payment use `orderId` or unique operation keys so they never double-reserve or double-charge; handlers are safe on re-execution.
4. **No response received:** Order cannot assume whether the remote step succeeded; inspect status and reconcile before retrying or intervening, avoiding equating timeouts with business failure.
5. **Consumer temporarily down:** Messages queue up; track message age, retry policies, DLQs, and controlled replay mechanisms.
6. **User queries too early:** The API returns `PENDING` instead of claiming the order is confirmed before the saga completes.

This example links **bounded context → data ownership → event contract → outbox → saga → idempotency → resilience → observability** together. Omitting one link can yield a system that works fine in demos yet cannot explain state during incidents.

**Cross-stage exercise:** Record an `orderId`, `traceId`, `eventId`, and business state in a tracking table. Run the happy path, payment failure, and duplicate-event scenarios; verify final states across all three services. This is stronger learning evidence than merely showing APIs returning HTTP 200.

## 6. Parallel Learning Loops to Maintain

A staged roadmap helps identify prerequisites, yet real projects require repeating these loops as soon as two services interact:

**Testing loop:** Whenever adding a contract, add tests for inputs, outputs, errors, compatibility, and duplicate handling. When adding sagas, test compensations; when adding independent deployment, test mixed versions.

**Observability loop:** From the very first call between two services, log correlation IDs, durations, error codes, and business states. As services grow, add distributed traces, SLIs, and user-impact alerts.

**Security loop:** Every service boundary is a trust boundary to examine: caller identity, data authorization, sensitive fields in logs/events, secrets, transport encryption, and required audits.

**Architecture loop:** After every feature, ask: "How many teams and services had to change together for this feature?" If small changes routinely touch multiple services, revisit bounded contexts or contract design.

**Operations loop:** From the moment deployment starts, define ownership and recovery actions: where to inspect logs/traces, how to roll back, how to replay messages, retry limits, and who resolves state divergence.

## 7. Sample Six-Week Practice Plan

The durations below are reference guidelines for learners already familiar with backend programming and databases; adjust pace based on prior background. Each week should produce runnable proof or a clear decision document.

| Week | Focus | Verifiable Deliverable |
|---|---|---|
| 1 | Architectural context, modular monolith, quality attributes | Problem statement + initial ADR choosing the approach |
| 2 | DDD, bounded contexts, service ownership | Context map + responsibilities and authoritative data per context |
| 3 | APIs, events, contracts, and versioning | Two communicating services; tested contracts documenting sync/async choices |
| 4 | Data ownership, saga, outbox, idempotency | Order flow with intermediate states, compensation, and duplicate-event handling |
| 5 | Timeouts, retries, circuit breakers, traces, metrics | Failure-injection report (Payment/broker) showing traces and final states |
| 6 | CI/CD, security, rollouts, contract tests, architectural review | Repeatable pipeline + single-service upgrade test + boundary-review ADR |

**Weekly evaluation criteria:** (1) I can explain why this decision was made; (2) I proved both normal behavior and at least one significant failure case; (3) I know who owns which data and contracts; (4) I know what metrics reveal a flawed decision.

### Three Specialization Paths Beyond the Core Roadmap

- **Backend developer:** go deep into local transactions, outbox, consumer idempotency, API evolution, contract testing, sagas, and read-model design.
- **Platform/DevOps engineer:** go deep into release strategies, schedulers/orchestrators, discovery, secrets, autoscaling, SLOs, observability, incident response, and cost.
- **Software architect/tech lead:** go deep into domain decomposition, ownership models, modular monolith ↔ microservices trade-offs, coupling limits, trust boundaries, and data-driven ADRs.

These paths **complement** one another; every role still needs the core foundations from Stages 1–4.

## 8. Warning Signs of Out-of-Order Learning or Premature Adoption

1. **Learning Kubernetes before defining services:** complex infrastructure hosting services still split by database table or technical layer. Step back and analyze the business domain.
2. **Turning every CRUD operation into a service:** creates excessive network hops for simple flows and makes invariants hard to uphold. Re-evaluate cohesion and data ownership.
3. **Sharing a database to "make joins convenient":** undermines schema and deployment independence. Clarify sources of truth and move cross-domain queries to APIs or deliberate read models.
4. **Overly long synchronous call chains:** one request depends on many services being healthy simultaneously, inflating tail latency. Map the call graph, cap depth, and consider asynchronous flows.
5. **Assuming brokers guarantee end-to-end exactly-once execution:** consumers can still receive redelivered messages or re-execute operations. Design idempotency and reconciliation.
6. **Confusing eventual consistency with "data will magically fix itself":** you need intermediate states, lag thresholds, drift detection, and repair workflows.
7. **Retrying every error infinitely:** amplifies load and can repeat side effects. Classify errors, use deadlines/retry budgets, and enforce idempotent operations.
8. **Inspecting only individual service logs:** fails to reconstruct a request/order journey. Standardize correlation, tracing, and business-state tracking.
9. **Services deploy separately yet must release simultaneously:** incompatible contracts or excessive coupling. Design backward/forward-compatible changes and consumer–producer tests.
10. **Measuring success by service count:** measure change velocity, incident rate, latency, cost, cross-team coordination, and business reliability instead.

## 9. Checking Your Understanding of Topic Connections

Use these questions as a review exercise. Answer each with diagrams, reasoned choices, and failure scenarios rather than memorizing a fixed tool stack.

**Question 1.** Why can placing Order and Payment in two separate services while sharing one table destroy independent deployment benefits?  
*Hint:* schema coupling, data mutation authority, and cross-team release risk.

**Question 2.** If Order calls Payment synchronously, which failure modes must be distinguished before retrying?  
*Hint:* timeout after server success, connection error before execution, idempotency keys, and caller deadlines.

**Question 3.** Why is a saga not equivalent to a single giant ACID transaction?  
*Hint:* committed local transactions, visible intermediate states, and business-level compensations.

**Question 4.** What problem does outbox solve, and why are idempotent consumers still necessary?  
*Hint:* committing state changes atomically with outbound event records, potential duplicate relays, and message redelivery.

**Question 5.** If a team cannot update Inventory without modifying Order, what should you investigate first?  
*Hint:* bounded contexts, API/event contracts, shared tables, semantic coupling, and compatibility tests.

**Question 6.** How do you tell whether to extract another service or consolidate back into a modular monolith?  
*Hint:* real autonomy, change coordination frequency, distributed communication risks, and total operational cost.

**Question 7.** Which signals should you inspect to investigate an order stuck in `PENDING`?  
*Hint:* saga state, event age, DLQs, traces, retry counts, last processed step, and Inventory/Payment states.

## 10. End-of-Roadmap Verification Checklist

You have built a solid Microservices foundation when you can provide **concrete evidence** for the following capabilities:

- [ ] Explain the benefits, costs, and suitability conditions of microservices versus a modular monolith.
- [ ] Draw a context map distinguishing service boundaries from project/container boundaries.
- [ ] Explicitly state the data owner, invariants, and responsibilities of each service.
- [ ] Choose synchronous vs. asynchronous communication based on requirements, documenting contracts and compatible evolution.
- [ ] Design intermediate states, sagas/compensation, outbox, and deduplication for multi-service workflows.
- [ ] Analyze failure paths, timeouts, retries, and circuit breakers/backpressure for a concrete flow.
- [ ] Trace a business transaction across logs, metrics, and traces with clear failure-detection criteria.
- [ ] Test and deploy one service while dependent consumers remain on older versions.
- [ ] Enforce security boundaries, secrets management, least privilege, and operational ownership.
- [ ] Write an ADR capturing the decision, alternatives, trade-offs, and metrics to revisit it.

**Core message:** Learn Microservices along the path **business domain → boundaries → communication → data → failure handling → observability → deployment → operations**. A topic is truly understood only when you can explain how decisions in that topic impact every other topic.
