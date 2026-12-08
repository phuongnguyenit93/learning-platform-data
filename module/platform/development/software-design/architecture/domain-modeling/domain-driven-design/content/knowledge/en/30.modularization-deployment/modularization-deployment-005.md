# Operational and Coordination Costs When Splitting Deployment

A sales system can initially be organized into Sales, Inventory, Payment, and Fulfillment modules inside a single application. When scaling is needed, the development team considers extracting each module into a separate service and deploying them independently. This approach can allow each business capability to scale, release, and be owned independently. Yet as soon as modules run in separate processes, an in-process call becomes network communication; a local transaction can become a multi-step workflow; debugging a request requires tracing across multiple services; and a contract change may require coordinating multiple teams.

**Splitting deployment increases autonomy at certain boundaries while introducing operational and coordination costs.** Therefore, the decision to extract a service must be grounded in measurable benefits such as release velocity, independent scalability, fault isolation, data ownership, and alignment with team structure. Merely splitting code into multiple repositories or containers does not automatically produce independent services.

In Domain-Driven Design (DDD), Bounded Contexts define model and business language boundaries; modularization turns those boundaries into modules with clear APIs and ownership; deployment topology decides which modules run in the same process and which are deployed separately. These three decisions are related but not identical. A Bounded Context can start inside a modular monolith and only split deployment when a sufficiently strong reason arises.

After this lesson, you will be able to:

- Distinguish module boundaries, Bounded Contexts, process boundaries, and deployment boundaries.
- Explain the costs incurred when moving from a modular monolith to distributed services.
- Weigh the benefits of independent deployment against infrastructure, observability, security, and operational support costs.
- Recognize network latency, partial failures, distributed transactions, and eventual consistency.
- Design data ownership and contracts so services can evolve independently.
- Estimate cross-team coordination costs and the impact of team topology.
- Identify signals indicating a module should be extracted into a service.
- Plan a step-by-step service extraction roadmap and verify production readiness.

## 1. Distinguishing modules, Bounded Contexts, and deployable services

These concepts are often used interchangeably, yet they describe different boundaries.

| Concept | Question answered | Example |
|---|---|---|
| Module | Which source code and responsibilities are grouped together? | Sales package or Gradle module |
| Bounded Context | Which model and business language apply within this boundary? | Sales manages Order; Inventory manages Stock |
| Process boundary | Which components run in the same process? | One JVM running Sales and Inventory |
| Deployment boundary | Which components are built, released, configured, and rolled back independently? | sales-service and inventory-service |
| Team ownership boundary | Which team is responsible for design, releases, and operations? | Sales team, Inventory team |

A modular monolith can have multiple Bounded Contexts and internal modules, yet everything is still built and deployed as a single application. A microservice is typically an independent deployment unit with its own data and operational responsibilities. However, a service does not automatically map one-to-one with a Bounded Context; sometimes one service hosts several small modules, or a large Bounded Context requires multiple processes for technical reasons.

### Why split boundaries step by step?

If the code lacks clear module boundaries, splitting processes transfers the tangled dependencies directly onto the network. Instead of calling an internal class, service A calls service B over HTTP while still needing to know many of B's internal details. The system takes on networking, deployment, and failure modes without gaining real autonomy.

A usually sensible path:

~~~text
Hard-to-divide monolith
        |
        v
Modular Monolith
  - clear module ownership
  - internal public API
  - owned data access
        |
        v
Validated Service Boundary
  - stable contract
  - data ownership
  - failure behavior
        |
        v
Independent Deployment
  - dedicated pipeline
  - observability
  - on-call and operations
~~~

A modular monolith is an intentional architectural choice, not a temporary phase that must be eliminated. It can serve long-term if scaling and release needs do not require splitting processes.

## 2. What benefits does splitting deployment bring?

Extracting services can deliver the following benefits, though each benefit must connect to a real problem.

### Independent scaling

If Inventory receives heavy load during promotional campaigns while Reporting has light load, additional resources can be allocated to Inventory without scaling the entire application. The benefit is clearest when workloads, resources, or performance profiles differ significantly across capabilities.

### Independent releases

A change in Payment can be built, tested, and released without redeploying Sales as long as contracts remain compatible. This helps when capabilities have different release cadences and teams are capable of owning separate pipelines.

### Fault isolation and resource limits

Process boundaries allow separate CPU, memory, thread pool, and restart policies. A memory leak in Reporting does not necessarily crash all of Sales if the system is designed to handle failing dependencies.

However, process isolation does not automatically create resilience. If Sales calls Reporting synchronously on every request, Reporting going down can still cause Sales to fail.

### Data ownership and technology choices

A service can own its schema, database, and technology choices suited to its workload. For example, Transaction History can use storage optimized for reading history, while Inventory uses a relational database with transactions and locking.

This benefit only materializes when ownership is genuinely clear. If multiple services still write directly to the same database, independent deployment is in name only.

### Alignment with team structure

One team can own a business capability from design through operations, reducing waits on other teams to edit code or release. Yet if the organization has too many small services relative to the number of teams, coordination costs may increase rather than decrease.

## 3. Hidden costs of each deployment boundary

An independent service needs far more than a buildable project. It needs runtime configuration, deployment, networking, security, observability, backups, alerting, operational documentation, and people accountable when incidents happen.

| Cost category | Running in the same process | Splitting deployment |
|---|---|---|
| Communication | Method calls or in-process messaging | HTTP/gRPC/message broker, serialization, and network |
| Data | Can share transactional resource | Database ownership, replication, and consistency |
| Deployment | Single pipeline and single release unit | Dedicated pipelines, artifacts, configs, and rollbacks |
| Observability | Logs/traces in a single process | Cross-service correlation and distributed tracing |
| Security | In-application boundaries | Service identity, tokens, TLS, secrets, and network policies |
| Reliability | Some failures within the same process | Timeouts, retries, circuit breakers, partial failures |
| Testing | Testing in a single runtime | Contract, integration, and distributed testing |
| On-call | One application and support group | Multiple SLOs, dashboards, alerts, and runbooks |
| Team coordination | Can edit the same codebase | Contracts, release schedules, and cross-team ownership |
| Infrastructure | Fewer runtime units | Increased containers, orchestration, networking, and telemetry |

Cost is not only cloud billing. It also includes engineering time, incident investigation time, coordination meetings, release delays, and the risk of contract changes.

### Even a small service carries baseline overhead

A service with a single endpoint and very low traffic still requires:

- Build and dependency management.
- Image/container and runtime configuration.
- Health/readiness checks.
- Authentication and authorization.
- Logging, metrics, tracing.
- Deployment, rollback, and secret rotation.
- Backup/restore if it holds data.
- Alerts, dashboards, and runbooks.
- An accountable owner.

If the baseline overhead outweighs the independence benefits, the module should continue running inside the modular monolith.

## 4. Network calls replace method calls

Inside the same JVM, a method call typically has tiny latency, passes objects directly, and can share a transaction/context. When services are split, communication must serialize requests, traverse the network, authenticate, execute in another process, and serialize responses.

~~~text
In-process:
  OrderService -> InventoryModule.reserve()

Distributed:
  OrderService
      -> DNS / service discovery
      -> connection pool
      -> network
      -> authentication
      -> InventoryService
      -> database
      -> response over network
~~~

A network call can fail due to DNS, connection timeout, TLS, load balancers, process restarts, network partitions, or service overload. The caller cannot assume that sending a request means the callee definitely received it, or that a timeout means the callee did not execute it.

### Cumulative latency

Suppose a synchronous request calls Sales, Inventory, Pricing, and Payment in sequence. Total time can approach the sum of each step's latency, plus serialization, networking, and queueing.

~~~text
Client
  |
  v
Sales (20 ms)
  |
  v
Inventory (45 ms)
  |
  v
Pricing (35 ms)
  |
  v
Payment (120 ms)

Approximate critical path = 220 ms + network/queue overhead
~~~

If calls run sequentially, one slow dependency prolongs the entire request. If run in parallel, latency may decrease, though timeouts, cancellation, and partial results become more complex to handle.

Avoid placing a long chain of synchronous calls on the critical request path if the business can move to an asynchronous workflow.

### Tail latency

Average latency may look fine while a small fraction of requests are very slow. When a request depends on multiple services, the probability of hitting tail latency on at least one dependency rises. Measure percentiles such as p50, p95, and p99 per hop and end-to-end, rather than looking only at averages.

## 5. Partial failures and timeouts

In a distributed system, part of the system can function normally while another part encounters errors. This is a partial failure.

Examples:

- Sales writes the Order successfully, but Inventory does not respond.
- The Payment provider captures funds, but the response is lost.
- The broker receives the message, but the publisher never gets an acknowledgment.
- A new service version is deployed, yet some old instances are still running.

A timeout only tells the caller it did not receive a response within the deadline. It does not prove the server-side operation did not occur.

### Set timeouts for every network dependency

Never let requests wait indefinitely. Set connection timeouts, read timeouts, and an overall deadline for the use case. Downstream hop timeouts should fit the caller's remaining deadline; if the caller only has 500 ms left, do not send a downstream request with a 5-second timeout.

### Conditional retries

Retries can help with transient errors, yet unsafe retries can cause duplicate side effects:

- Charging a card twice.
- Creating two Orders.
- Reserving stock twice.
- Sending two emails.

Retries require idempotency keys, retry limits, exponential backoff, jitter, and error classification. For unknown outcomes, query status or reuse the same idempotency key instead of issuing a brand-new command.

### Circuit breakers and bulkheads

A circuit breaker temporarily stops calling a dependency that fails repeatedly, preventing thread/connection pool exhaustion. A bulkhead limits resources dedicated to each dependency so one slow service does not consume all of the caller's resources.

These are technical protective mechanisms; they do not replace business decisions about whether to proceed in a Pending state or reject the operation.

## 6. Distributed transactions and consistency boundaries

In a modular monolith, a database transaction can update Order and Reservation if they share a transactional resource. When Sales and Inventory are split into two services with separate databases, there is no longer a single local transaction spanning both.

~~~text
One database transaction:
  update Order
  update Reservation
  COMMIT

Two independent services:
  Sales DB: OrderPlaced
       |
       v
  Inventory DB: ReserveStock
       |
       v
  StockReserved / StockUnavailable
~~~

If Sales commits an Order and Inventory then fails to reserve stock, the system must handle the intermediate state. Sales can keep the Order in PendingInventory, issue the reserve command, wait for the outcome, and transition to Accepted or Rejected.

### Sagas and compensation

A Saga models a multi-step workflow where each step commits inside the owning service's local transaction. When a step fails, the workflow can perform compensation for steps that already succeeded.

Example:

1. Sales creates an Order in Pending state.
2. Inventory reserves stock.
3. Payment authorizes payment.
4. Sales transitions the Order to Confirmed.
5. If Payment fails, Inventory releases the reservation and Sales cancels the Order per policy.

Compensation is a new business action, such as StockReservationReleased or PaymentVoided. It is not a physical rollback of a transaction already committed in another service.

### Eventual consistency

After a service emits an event, read models or other services may update with delay. The UI may temporarily show stale state. The design must decide:

- Which intermediate states are allowed to appear?
- Is the caller told the request was received or completed?
- Can the user retry or cancel?
- After how long is a workflow considered overdue?
- Who handles failed messages or stuck workflows?

Do not promise the user an order is confirmed if only the placement request has been saved.

## 7. Data ownership when splitting services

A service must own the data it is responsible for protecting. Example:

| Context/service | Owned data | Ownership rules |
|---|---|---|
| Sales | Order, OrderLine, order acceptance status | When an Order is created, edited, confirmed, or canceled |
| Inventory | Stock, Reservation | Available quantity and rules for reserving/releasing stock |
| Payment | PaymentAttempt, Authorization, Capture | Payment status and provider reconciliation |
| Fulfillment | Shipment, Pick/Pack, Delivery | Preparation and delivery workflow |

Other services should not write directly to the owner's internal tables. If Sales needs to know whether a Reservation succeeded, it calls Inventory's contract or receives a StockReserved event.

### Database per service is an ownership principle

Database per service does not necessarily mean each service must have its own physical database machine. Multiple services can share a database cluster or physical instance, provided schemas/credentials/write permissions enforce ownership. The goal is preventing other services from depending on internal storage structures.

### Do not use a shared database to bypass contracts

If Reporting reads all tables directly, Sales's schema migrations can break Reporting. Provide read models, event streams, or data pipelines with explicit contracts. For analytical reporting, build a separately managed data warehouse/lakehouse instead of turning the transactional database into a public API.

### Duplicated data can be a sensible choice

A service can store a copy of customer name or shipping address to serve its business logic. That introduces duplication while reducing runtime coupling. Clarify at what point in time the copy is a snapshot, where the source of truth lives, and whether changes need synchronization.

Do not sync every field just because you can. Copy only data needed for the use case and define snapshot semantics.

## 8. API and event contracts become internal products

When a module is deployed independently, its contracts become boundaries between teams. Contracts should be designed and managed like products:

- Have an owner.
- Have documentation and examples.
- Have clear schemas/types.
- Have semantics, error behavior, and retry policies.
- Have a compatibility policy.
- Have a deprecation process.
- Have contract tests or consumer-driven tests as appropriate.

### Contracts should not expose internal domain objects

Do not return full ORM entities or Aggregates over REST. Create request/response DTOs or Integration Events containing only the information consumers need. If consumers depend on internal object graphs, persistence or domain model changes will break the contract.

### Versioning

Adding optional fields is often compatible if old consumers ignore unknown fields. Changing field semantics, changing units, removing fields, or altering enums can be breaking changes.

A contract change workflow:

1. Identify consumers using the contract.
2. Assess compatibility with old consumers.
3. Add fields or new versions if needed.
4. Deploy consumers supporting both forms.
5. Deploy producers in compatible order.
6. Monitor usage and errors.
7. Retire the old contract only after confirming no consumers remain.

In rolling deployments, old and new versions can run concurrently. Contracts must support this transition window.

## 9. Costs of event-driven integration

Events free producers from knowing every consumer directly, yet add responsibilities:

- Messages can be delivered multiple times.
- Consumers can process slowly or go down.
- Events can arrive late or out of order.
- Schemas can evolve.
- Queues can accumulate backlogs.
- Poison messages can stall consumers.
- Dead-letter queues and replay procedures are needed.
- Correlation IDs and cross-message tracing are needed.

### Outbox

If a service updates its database and then publishes an event to a broker, there is a gap between the two actions. A successful database commit followed by a failed publish can lose events. Transactional Outbox writes domain changes and the outbox record in the same transaction; a relay sends the message afterward.

~~~text
Local transaction:
  update Order
  insert OutboxMessage
  COMMIT
       |
       v
Outbox Relay
  -> publish to broker
  -> mark delivered / checkpoint
       |
       v
Consumer (idempotent)
~~~

Outbox does not guarantee exactly-once processing by consumers. The relay may republish if it crashes after the broker accepts the message but before recording delivery. Consumers still need idempotency/deduplication.

### Monitoring backlogs and dead letters

Do not only monitor whether the broker is alive. Monitor message age, queue depth, retry count, dead-letter count, and processing duration. A queue can be running while a growing backlog prevents business workflows from completing on time.

## 10. Observability grows with the number of processes

In a single application, logs and stack traces typically live in the same process. When a request traverses Sales, Inventory, Payment, and Fulfillment, root-cause investigation requires linking traces across multiple systems.

Three commonly used pillars:

- **Logs:** structured events with context, error codes, service, correlation/trace IDs.
- **Metrics:** latency, throughput, error rate, saturation, queue backlog.
- **Distributed traces:** spans showing which services the request visited and where time was spent.

~~~text
Client request
  traceId = T-123
      |
      v
Sales span
      |
      +--> Inventory span
      |
      +--> Payment span
                 |
                 +--> Provider HTTP span
~~~

Avoid logging full payloads containing personal or payment information. Standardize fields, redaction, and retention. Propagate trace context across HTTP and message headers when tooling supports it.

### Every service needs meaningful dashboards and alerts

Example:

| Service | Key metrics |
|---|---|
| Sales | Order acceptance latency, rate of overdue Pending Orders |
| Inventory | Reservation success rate, conflicts, stock update latency |
| Payment | Authorization/capture success, unknown outcomes, reconciliation backlog |
| Fulfillment | Shipment creation delay, pick/pack backlog, delivery exceptions |

A good alert ties to business impact and has a runbook. A CPU spike with no user impact may not need to page on-call.

## 11. Reliability and SLOs

With multiple services, the availability of a business journey depends on its dependencies. If all services must be available simultaneously for a synchronous request, the journey's availability can be lower than each individual service's.

Illustrative example: if three independent dependencies each have 99.9% availability and a request requires all three to succeed, theoretical critical-path availability is approximately:

~~~text
0.999 × 0.999 × 0.999 ≈ 0.997
~~~

That is around 99.7% before factoring in caller failures and other variables. Independence assumptions rarely hold strictly in practice, yet the calculation shows how adding mandatory dependencies can reduce journey reliability.

### Set SLIs/SLOs around business journeys

Do not set SLOs only for individual services. Define:

- Percentage of customers able to place a valid Order.
- Time from PlaceOrder to Confirmed.
- Percentage of payments with a resolved outcome within deadline.
- Percentage of reservations completed or released on time.
- Number of workflows stuck in Pending beyond SLA.

SLOs should reflect what users need. A service with 99.99% uptime while all Orders remain stuck due to consumer backlog is not a good outcome.

### Error budgets and releases

If a service repeatedly violates its SLO, the team needs to invest time in reliability before accelerating feature releases. Error budgets ground discussions in data instead of endless debate between speed and stability.

## 12. Security and access management

In a monolith, some internal calls can rely on in-process trust. When splitting services, every network request needs explicit identity and policies.

Additional tasks:

- Service-to-service authentication.
- TLS and certificate rotation.
- Token audience/scope.
- Capability-based authorization.
- Secret management.
- Network policies and ingress/egress controls.
- Audit logs for sensitive actions.
- Separate database access permissions.

Do not share one credential across all services. If one service is compromised, its permissions should be limited to the exact data and APIs it requires.

### Trust boundaries shift

Even inside the same cluster, requests from other services still require authentication and authorization checks. Do not treat internal networks as implicitly trustworthy. Ensure admin APIs or debug endpoints are never exposed outside permitted scopes.

## 13. Deployment pipelines and release coordination

Independent deployment can shrink release scope, yet each service needs its own pipeline:

~~~text
Source
  -> Build
  -> Unit tests
  -> Integration/contract tests
  -> Security/dependency scan
  -> Container image
  -> Deploy staging
  -> Smoke/health checks
  -> Progressive rollout
  -> Monitor SLO
~~~

Rollout strategies:

- Rolling deployment: replacing instances gradually.
- Blue/green: switching traffic between two environments.
- Canary: routing a slice of traffic to the new version before expanding.
- Feature flags: enabling new behavior by cohort or condition.

Each approach has different costs and infrastructure requirements. Crucially, the service must support coexistence of old and new versions when needed.

### Database migrations must be compatible with rolling deployments

If the old version is still running while the new version has deployed, breaking schema migrations can crash the old version. The expand-and-contract pattern typically includes:

1. Expand: add new columns/tables in a way old code can still run.
2. Deploy new code capable of reading/writing old and new forms.
3. Backfill data.
4. Switch completely to the new structure.
5. Contract: drop old fields after all instances/consumers have switched.

Never combine a compatibility-breaking schema change and new code deployment into a single step without a rollback path.

## 14. Rollbacks are harder when side effects exist

In a monolith, rolling back a binary can be relatively straightforward if the database schema is compatible. In a distributed system, a version may have already:

- Published a new event that old consumers do not understand.
- Written data under a new schema.
- Called a payment provider or sent emails.
- Triggered workflows in other services.

Rolling back a binary cannot undo side effects that already occurred. You need forward fixes, compensation, or controlled data repair.

Release design should favor backward/forward compatibility, feature flags, and gradual rollouts. For event schemas, keep consumers able to read both old and new events during transition periods.

## 15. Testing costs in distributed systems

A modular monolith can test modules with unit and integration tests inside one runtime. When splitting services, the testing scope expands:

| Test type | Objective |
|---|---|
| Unit test | Domain rules and local logic |
| Module test | Public API and module boundaries |
| Adapter integration test | Database, broker, HTTP adapters |
| Contract test | Producer and consumer compatibility |
| Component test | Service running against mocked/real dependencies |
| End-to-end test | Journeys spanning multiple services |
| Resilience test | Timeouts, retries, unavailable dependencies |
| Migration test | Schema upgrades while old/new versions coexist |

Do not rely on end-to-end tests to verify every branch. They are slow, prone to flakiness, and make it hard to tell which service failed. Keep most rules in unit tests, verify adapters/contracts at boundaries, and reserve a few end-to-end tests for critical journeys.

### Contract tests reduce coordination risk

Consumer-driven contract tests capture how consumers use a provider's API. The provider runs checks to verify changes still satisfy contracts. This catches breaking changes before production deployment.

For events, test both schema and semantics, not just whether JSON parses successfully. Two fields with the same string type can still have different business meanings.

## 16. Coordination costs across teams

Extracting services often accompanies splitting ownership. If multiple teams modify the same flow, they must coordinate on:

- Designing and changing API/event contracts.
- Deployment schedules and rollout order.
- Environment and data access permissions.
- Cross-service incident response.
- Schema changes and backfills.
- SLOs and backlog handling responsibilities.
- Version compatibility and deprecation.

If a change frequently requires simultaneous edits to Sales, Inventory, and Payment, boundaries may be wrong or the workflow needs redesigning. If one team owns too many services, they may spend more time operating infrastructure than developing business capabilities.

### Team topology

A good service boundary typically has one capable team owning it end-to-end: code, pipeline, dashboards, alerts, and on-call. A platform team can provide shared foundations like deployment templates, logging, secrets, and observability so each team does not rebuild them from scratch.

The platform team should not become a bottleneck that must approve every minor change. A good platform offers self-service with clear guardrails.

### Conway's Law

Communication architectures often mirror organizational communication structures. If teams are divided by technical layers such as database, backend, frontend, and operations, every business change may cross multiple handoffs. Capability-aligned or value-stream teams can reduce coordination, provided they have real decision authority and operational capability.

Do not split services solely to draw a neat team org chart. Boundaries must fit domain, ownership, and deployment needs.

## 17. Direct costs and opportunity costs

When evaluating service extraction, count both direct costs and engineering time diverted from product development.

| Cost | Examples to account for |
|---|---|
| Compute | CPU, memory, replicas, autoscaling |
| Network | Load balancers, egress, service mesh, DNS |
| Storage | Databases, backups, log, trace, and metric retention |
| Platform | Kubernetes/containers, registries, secrets, CI/CD |
| Reliability | On-call, incidents, disaster recovery, SLO engineering |
| Security | Identities, certificates, scanning, policies, audits |
| Engineering | Contracts, integrations, testing, migrations |
| Coordination | Cross-team reviews, release scheduling, incident handoffs |
| Cognitive load | Number of codebases, pipelines, dashboards, and runtimes to understand |

Opportunity cost is critical: time spent building dashboards, rotating certificates, upgrading clusters, or investigating distributed traces is time not spent on new business rules.

### Estimating cost per service

There is no fixed number for every organization. You can create a monthly or quarterly estimation sheet:

| Item | Questions |
|---|---|
| Runtime | How many minimum, peak, and staging replicas are needed? |
| Database | Does it need a separate database, or are separate schema/credentials enough? |
| Telemetry | How much log, trace, and metric volume must be retained? |
| On-call | Who receives after-hours alerts and are runbooks ready? |
| Pipeline | Are self-service templates available, or must pipelines be built manually? |
| Integration | How many upstreams/downstreams and contracts must be maintained? |
| Change coordination | How many teams does a typical change require? |
| Failure handling | Who is accountable when a workflow gets stuck? |

Estimates should use current numbers or explicitly documented assumptions. Do not decide solely based on container count or CPU cost.

## 18. When should you keep a modular monolith?

A modular monolith is usually suitable when:

- The domain and module boundaries are still being discovered.
- Modules frequently change together.
- Scaling needs do not yet differ significantly.
- One team or a small group can own the whole application.
- Cross-module transactions require strong consistency.
- Distributed operational infrastructure is not ready.
- Operational costs of independent services outweigh current benefits.

You can improve evolvability through:

- Packages/modules aligned to Bounded Contexts.
- Internal public APIs.
- No direct access to another module's tables.
- Dependency rules and architecture tests.
- Module ownership and code reviews.
- An internal outbox or event dispatcher when decoupling tasks.
- Pipelines and configurations structured for future separation.

Running in the same process does not mean ignoring boundaries.

## 19. When is a module worth extracting?

A module may be worth extracting when multiple signals appear together:

- There is a distinct, measurable scaling need.
- Frequent independent releases are required.
- There is a stable owning team capable of on-call support.
- Data and invariants can be owned inside a single boundary.
- Contracts between modules are relatively stable.
- The resulting consistency model after extraction is acceptable.
- Failure behavior and workflows have been designed.
- Observability, security, and deployment automation are in place.
- Current coupling cost exceeds distributed operational cost.

A single reason like wanting to use microservices or having a large codebase is not enough. A large codebase may need modularization, refactoring, or build optimization without splitting processes.

### An evaluation matrix

Score each criterion as low/medium/high and record evidence:

| Criterion | Questions to answer |
|---|---|
| Business autonomy | Does the capability have its own lifecycle and decisions? |
| Change independence | Does it frequently release without other modules? |
| Scale independence | Is the workload distinct enough to scale separately? |
| Data ownership | Can it own its data and invariants independently? |
| Consistency tolerance | Does the business accept intermediate states? |
| Operational readiness | Are monitoring, SLOs, runbooks, and on-call in place? |
| Team ownership | Is there a capable team to take responsibility? |
| Cost benefit | Do expected benefits exceed runtime and coordination costs? |

If many answers remain vague, continue modularizing within the same process and gather data before splitting.

## 20. Avoiding a distributed monolith

A distributed monolith is a system with many services that remain tightly coupled:

- A single request must synchronously call across many services.
- A change requires deploying multiple services simultaneously.
- Services share a database and modify each other's tables.
- There is no contract compatibility.
- A service cannot function when a minor dependency fails.
- Teams cannot release independently despite having separate pipelines.

~~~text
Service A <--> Service B <--> Service C
    ^              |              |
    +--------------+--------------+
       shared database / shared release assumptions
~~~

The system pays distributed costs without receiving corresponding autonomy. Eliminate dependency cycles, clarify ownership, design contracts, and remove unnecessary synchronous call chains.

## 21. Step-by-step service extraction roadmap

A safe process usually starts with a well-bounded, lower-risk capability.

**Step 1: Pick a concrete driver.** For example, Inventory needs independent scaling due to surging reservation traffic, or Payment needs an independent team and release cadence.

**Step 2: Confirm Bounded Context and ownership.** Identify which models, Aggregates, data, and rules belong to the chosen module.

**Step 3: Clean up module boundaries.** Separate public APIs, eliminate internal imports, and remove cross-database accesses.

**Step 4: Define communication contracts.** Choose APIs or events, specifying schemas, errors, timeouts, idempotency, and compatibility.

**Step 5: Choose a data migration strategy.** Decide the data owner, backfill method, dual-read/dual-write if truly unavoidable, and when to switch the source of truth.

**Step 6: Design consistency and failure handling.** Define Pending states, retries, compensation, reconciliation, and dead letters.

**Step 7: Prepare operations.** Pipelines, secrets, TLS, dashboards, tracing, SLOs, alerts, runbooks, backups, and on-call.

**Step 8: Extract via Strangler pattern.** Route a flow or endpoint to the new service, keeping the old path controlled during transition.

**Step 9: Shift data and traffic with verification.** Compare outcomes, monitor errors, and have a way to halt rollout.

**Step 10: Remove the old path.** Only once traffic and data are confirmed no longer dependent on the old implementation.

Avoid arbitrary dual-writes to two databases because failures between the two writes cause data drift. For complex migrations, design the source of truth, outbox/CDC, and reconciliation upfront.

## 22. Strangler pattern and traffic shifting

The Strangler pattern lets you replace parts of a legacy system incrementally with new services. A gateway or routing layer directs selected requests to the new implementation.

~~~text
Client
  |
  v
API Gateway / Router
  |
  +--> Legacy Application (existing capabilities)
  |
  +--> New Inventory Service (extracted capability)
~~~

Initially you may route just one endpoint or a group of tenants. Clearly designate which data is the source of truth at each stage, avoiding both legacy and new services writing to the same business fact.

Techniques include:

- Routing by endpoint or capability.
- Controlled routing by tenant/percentage.
- Shadow traffic to compare read results without duplicating side effects.
- Backfilling data before switching the write owner.
- Reconciliation to detect discrepancies.
- Rolling back routing if metrics cross thresholds.

Shadow traffic is only suitable for safe requests or requests designed to avoid side effects. Never issue real charge/cancel commands twice just to compare outputs.

## 23. Example decision: extracting Inventory

An e-commerce platform has four modules:

| Module | Load | Rate of change | Characteristics |
|---|---|---|---|
| Sales | High | Frequent business changes | Orchestrates Order |
| Inventory | Very high during campaigns | Distinct reservation rules | Needs SKU-level concurrency and scaling |
| Payment | Medium | Dependent on providers | Security and reconciliation requirements |
| Reporting | Batch/read-heavy | Releases less often | Can run long-running jobs |

Inventory has a compelling case for extraction due to its distinct reservation workload, concurrency optimization needs, and dedicated owning team. Yet before extracting, resolve:

- Sales no longer updates the stock table.
- Inventory exposes a reservation API/command and outcome events.
- Reservations carry an idempotency reference for safe retries.
- Sales models a PendingInventory state.
- Timeouts and expiration cleanup exist for expired reservations.
- Events are published reliably.
- Dashboards measure reservation latency, conflicts, and backlogs.
- The Inventory team has on-call rotation and runbooks.

If these prerequisites are not ready, first make Inventory an internal module with a clean API inside the modular monolith. After measuring load and validating boundaries, splitting the process becomes much lower risk.

## 24. Operational questions to answer before production

A service is not ready merely because its container runs. Before splitting deployment, answer:

### Ownership

- Which team is accountable?
- Who receives after-hours alerts?
- Who approves contracts and migrations?
- Who handles corrupted data or stuck workflows?

### Deployment

- Is there an independent pipeline and immutable artifact?
- Are health/readiness/liveness probes properly configured?
- Are rollout and rollback strategies in place?
- Can old and new versions run concurrently?

### Data

- Which schemas/tables does the service own?
- Have backups and restores been tested?
- Is there a migration and backfill plan?
- Are retention and privacy policies defined?

### Reliability

- Are timeouts/deadlines set?
- Are retries idempotent and bounded?
- Are circuit breakers/bulkheads in place where needed?
- How are partial failures represented as business states?

### Observability

- Are structured logs and trace propagation configured?
- Are there metrics aligned with business journeys?
- Do alerts have owners and runbooks?
- Are there dashboards for dependencies and backlogs?

### Security

- Are service identities and secret rotation ready?
- Are TLS and authorization policies clear?
- Are database credentials scoped by least privilege?
- Are payloads/logs properly redacted?

## 25. Common mistakes

**Splitting services by class or package.** A class is not a deployment unit. Split by capability, ownership, and independence needs.

**Assuming every Bounded Context must be a microservice.** A Bounded Context is a model boundary; it can share a process with other contexts.

**Splitting before establishing module boundaries.** Tangled dependencies turn into network calls and shared database coupling.

**Counting containers as a measure of progress.** More containers do not equate to autonomy, scalability, or faster releases.

**Using a shared database to preserve old transactions.** Services remain coupled to each other's schemas and ownership. Decide consistency and data ownership deliberately.

**Keeping long synchronous call chains.** One slow or failing dependency can bring down the entire journey.

**Retrying every timeout.** A timeout can mean an unknown outcome; the side effect may already have occurred.

**Assuming exactly-once message delivery.** Consumers need idempotency and duplicate handling.

**Publishing events before data commits.** Consumers may receive facts that were never persisted. Use outbox or durable subscriptions.

**Lacking contract compatibility.** Rolling deployments can break incompatible old and new versions.

**Ignoring on-call costs.** Services require accountable people, dashboards, alerts, and runbooks.

**Splitting services yet teams still coordinate every change.** Ownership boundaries or contracts may be misplaced.

**Using microservices to avoid modularization.** Splitting processes does not fix domain models, dependency cycles, or unclear responsibilities.

## 26. Decision and readiness checklist

- [ ] Concrete business/technical reason for splitting exists.
- [ ] Independence benefits are described and measurable.
- [ ] Module has high cohesion and a clear public API.
- [ ] Bounded Context, Aggregates, and data ownership are defined.
- [ ] No direct writes into another service's internal data.
- [ ] Contracts define semantics, versions, and compatibility policies.
- [ ] Timeouts, retries, idempotency, and unknown outcomes are designed.
- [ ] Consistency model and intermediate states are accepted by the business.
- [ ] Saga/compensation has an owner if workflows span multiple services.
- [ ] Outbox or durable publishing mechanism is chosen.
- [ ] Logs, metrics, traces, and correlation are established.
- [ ] SLOs, alerts, dashboards, and runbooks exist.
- [ ] Service identities, secrets, TLS, and authorization are ready.
- [ ] CI/CD, migrations, rollouts, and rollbacks are automated.
- [ ] Owning team has capacity to support production.
- [ ] Infrastructure, coordination, and cognitive load costs are estimated.
- [ ] Plan exists to migrate traffic/data and retire the old path.
- [ ] Keeping a modular monolith was evaluated as a valid alternative.

## 27. Self-check exercise

A company operates a modular monolith comprising Sales, Inventory, Payment, and Reporting. Leadership proposes splitting all four into microservices within one quarter. Current state:

- Sales and Inventory both write to the Stock table.
- Payment is called synchronously during the Order creation request.
- Reporting queries all tables directly.
- One six-person team develops and handles on-call for the entire system.
- Inventory experiences traffic spikes during campaigns.
- Every release currently requires deploying the whole application.

Analyze:

1. What benefits could be achieved by extracting Inventory?
2. What immediate costs and risks would appear?
3. Should all four modules be extracted at the same time? Why or why not?
4. Before extraction, how must ownership of the Stock table change?
5. If Payment times out after the provider has already captured funds, how should Sales represent the outcome?
6. How should Reporting obtain data to avoid coupling to internal schemas?
7. Can a six-person team effectively own four independent services and on-call duties?
8. Which metrics would prove that extracting Inventory delivered real benefits?
9. Which roadmap carries the lowest risk?
10. What conditions would indicate staying with a modular monolith?

Hints:

| Issue | Analysis direction |
|---|---|
| Inventory scaling | Clear signal of distinct workload; measure reservation throughput, latency, and saturation |
| Shared Stock table | Inventory becomes owner; Sales uses reservation contract |
| Payment timeout | Unknown outcome; use idempotency/references and reconciliation instead of blindly creating a new payment |
| Reporting | Separate read model/data pipeline with clear contracts and retention |
| Team ownership | Six people may be insufficient to operate four services simultaneously; assess on-call and cognitive load |
| Extraction order | Modularize and clarify ownership first; prioritize Inventory if benefits are measurable; keep other modules in monolith |
| Measuring benefits | Independent deployment frequency, reservation p95/p99, scaling cost, incident blast radius, wait time on other teams |
| Stop splitting | If workload/ownership do not yet diverge or distributed operational costs exceed benefits, keep the modular monolith |

## Conclusion

Splitting deployment can enable independent scaling, releases, fault isolation, and ownership. In return, the system pays costs in networking, partial failures, distributed consistency, contract versioning, observability, security, deployment automation, on-call, and team coordination. These costs arise even for small, low-traffic services.

DDD helps locate model and responsibility boundaries; modularization makes those boundaries explicit in code; only when sufficiently strong independence needs exist should they become deployment boundaries. Start with a modular monolith with clear module ownership, measure actual bottlenecks, prepare contracts and operations, and extract capabilities one by one along a verifiable path. A system with fewer services and well-defined boundaries is usually far easier to evolve than a distributed monolith with many processes that remain tightly coupled.
