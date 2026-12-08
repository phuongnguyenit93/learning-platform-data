# Choosing Microservice Boundaries from Real Independence Needs

Splitting a system into microservices is a decision about ownership, change, and operations. Good boundaries allow one team to develop, deploy, and operate a business capability without tightly coordinating with every other team. Poor boundaries produce many small services that still have to be edited together, released together, and call one another over the network for operations that inherently require immediate consistency.

Domain-Driven Design (DDD) provides a language for discovering business boundaries through subdomains, Bounded Contexts, Aggregates, and Context Maps. However, a Bounded Context does not automatically equal a microservice. Model boundaries are an essential foundation for discussion; deployment boundaries must also satisfy real independence needs such as rate of change, data ownership, load, availability, security, team structure, and operational cost.

This lesson explains how to select service boundaries from business capabilities and evidence of independence needs. You will learn how to evaluate a service candidate, recognize signs of a distributed monolith, compare microservices against a modular monolith, and plan a safe service extraction path.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish domain boundaries, Bounded Contexts, modules, and deployable services.
- Start discovering service boundaries from business capabilities and subdomains.
- Use Aggregates and invariants to identify data requiring local consistency.
- Evaluate independence needs across change, deployment, scaling, security, and failure isolation.
- Recognize coupling across databases, APIs, events, and release workflows.
- Analyze the costs of network communication, eventual consistency, and operations.
- Compare options to merge, split, or keep within a modular monolith.
- Use change scenarios and a decision matrix to validate boundary hypotheses.
- Extract part of an existing system along an observable and rollback-capable path.

## 1. What does a microservice boundary actually decide?

A microservice is a unit of software that can be developed, deployed, and operated relatively independently, typically owning a business capability along with its associated data and behavior. "Relatively independently" means the service has clear contracts with the rest of the system and can change internally without requiring other services to deploy together for routine changes.

A service boundary determines:

- Which business capability the service is responsible for.
- Which data the service has authority to read and write as the source of truth.
- Which rules the service must protect.
- Which APIs or events are published externally.
- Which team is responsible for developing and operating it.
- To what degree the service can be deployed, scaled, and recovered independently.

A service is not merely a process or a container. If two services always have to be released together, access the same database tables, and call each other continuously to complete a simple operation, splitting processes may only add network and operational overhead.

### Distinguishing types of boundaries

| Concept | Question it answers | Example |
| --- | --- | --- |
| Subdomain | Which business capabilities exist in the problem? | Sales, Inventory, Billing |
| Bounded Context | Where is a single model and consistent language valid? | Sales Context, Inventory Context |
| Module | How are code and dependencies organized within a codebase? | sales, inventory, billing packages |
| Microservice | Which unit can be developed, deployed, and operated independently? | sales-service, inventory-service |

These boundaries are related but do not have to coincide. A Bounded Context can be deployed as a module inside a modular monolith. A deployable service can contain multiple modules or model parts if they do not yet need independent releases. A large Bounded Context is sometimes divided into multiple services when justified independence needs emerge, though such division must preserve the context's ownership and language.

### A Bounded Context is an input, not a mapping formula

DDD helps find where a model makes sense and where terms change meaning. That is a strong starting point for identifying service boundaries. Yet a context may not need physical extraction if the same team owns it, shares the same release cadence, has the same scaling requirements, and can use local transactions.

Conversely, a single context may need multiple deployment units when components genuinely differ in load, availability, security, or ownership. Do not split simply because you can; split when the benefits of independence are large enough to outweigh distributed costs.

## 2. Start from business capabilities and subdomains

One way to discover service candidates is mapping business capabilities rather than starting from database tables or lists of Entities.

For example, an e-commerce system has capabilities:

- Catalog manages product information and how products are presented.
- Sales accepts purchase requests and manages the Order lifecycle.
- Inventory manages allocatable quantities and Reservations.
- Billing/Payments manages authorization, capture, refunds, and reconciliation.
- Delivery manages shipments, carriers, and delivery status.
- Customer Management manages customer profiles and relationships.

Each capability has different goals, rules, data, and rates of change. Investigate:

- What business outcome does the capability produce?
- Who is accountable for the outcome?
- Which decisions does only this capability have the authority to make?
- Which data is its source of truth?
- Which capabilities does it coordinate with, and through what contracts?
- When rules change, which teams need to be involved?

### Use Event Storming and workflows to see boundaries

A workflow like placing an order can be described through events:

~~~mermaid
flowchart LR
    A["OrderPlaced"] --> B["InventoryReserved"]
    B --> C["PaymentAuthorized"]
    C --> D["OrderConfirmed"]
    D --> E["ShipmentCreated"]
    E --> F["OrderDelivered"]
    B -->|Unavailable| X["OrderRejected"]
    C -->|Declined| Y["ReservationReleased"]
~~~

An event diagram helps reveal participating capabilities and handoff points. It does not by itself prove every event must correspond to a separate service. Identify which context owns the event, the decision, and the data that generates it.

### Distinguish capabilities from technical steps

"Send email", "write log", "transform JSON", or "call database" are typically technical activities, not necessarily business capabilities. A Notification Service can be an independent service if notifications are a product capability with their own policies, channels, schedules, retries, and ownership. If it is just a small adapter serving one application, an internal module may suffice.

## 3. Data and rule ownership are the foundation of boundaries

A service should own the data it is responsible for maintaining and the rules that keep that data valid. External parties interact via published APIs, commands, or events.

Example:

| Data/decision | Suggested owner | What other parties should receive |
| --- | --- | --- |
| Accepted selling price in an Order | Sales | Order line snapshot, total amount |
| Order status and line items | Sales | Order view or Order events |
| Allocatable quantity | Inventory | Availability/reservation result |
| Payment authorization/capture | Payments | Payment status and reference |
| Shipment and delivery status | Delivery | Shipment reference and delivery events |
| Current product description | Catalog | Product view or catalog contract |

### Do not share a database as a contract

If Sales and Inventory both update the Stock table, neither truly owns inventory rules. One team can change the schema and break the other service with no API change to detect it.

Signs of unclear boundaries:

- Service A writes directly to tables managed by Service B.
- Multiple services update the same business record.
- Consumers must join internal tables across multiple services to serve a query.
- Database migrations force multiple teams to deploy simultaneously.
- It is unclear which service has authority to decide the final state.

A service can provide a read API or emit projections/events for others to use. Recipients may store copies for reading, yet they must not treat those copies as the source of truth to write back to the owner.

### Intentional data duplication

An Order may store a snapshot of product name, unit price, shipping address, and recipient name at the time of placement. That does not make Sales the owner of Catalog or Customer. The snapshot preserves the context of the transaction that occurred and avoids changing Order history when source data is later edited.

Duplicating data for reading and explaining transactions can make sense. Duplicating data and letting multiple services edit the same fact is an ownership problem.

## 4. Use Aggregates and invariants to determine consistency boundaries

Aggregates help identify changes that must be consistent within a single business operation. This is crucial evidence when deciding whether to split data across two services.

For example, Order and OrderLine typically need to be checked together:

- An Order must have at least one valid line before confirmation.
- The total amount must match the line items and accepted pricing policies.
- Line items must not be modified in a way that invalidates a confirmed state.

If Order and OrderLine are split into two services yet every confirmation requires network calls to check and update both, the boundary may have sliced across a local invariant. Consider keeping them in the same Aggregate and the same consistency boundary.

Conversely, Inventory has its own allocation rules. Sales cannot guarantee inventory merely by reading available quantity beforehand. Inventory must receive a ReserveStock command and decide within its own transaction.

### Ask three questions about each rule

1. At what exact moment must the rule hold true?
2. Which context or Aggregate has enough data and authority to protect it?
3. If the related data lives in two services, can intermediate states and compensating workflows be tolerated?

If the answer is "it must be immediate and atomic" and the data frequently changes together, that is a sign to place them inside the same boundary or redesign the model. If reservations, authorizations, deadlines, and Sagas can be used, splitting contexts may fit better.

### Do not use distributed transactions to mask poor boundaries

A distributed transaction can commit multiple resources together in some architectures, yet it brings dependencies on coordinators, locking, availability, and failure recovery. Do not split data that always has to change atomically and expect distributed transactions to solve everything. First examine whether they belong to the same capability and the same business owner.

## 5. Evaluate real independence needs

A service candidate should be evaluated on concrete needs, not merely the desire to "split small to scale easily".

### Independence of change and release

Look at recent changes or upcoming scenarios:

- Do pricing rules change frequently while the Order lifecycle is stable?
- Do shipping policies change without modifying Sales?
- Does one team need to deploy daily while another releases periodically?
- Can internal changes be hidden behind stable API/event contracts?

If two parts always change together and must release together, splitting them may not yield autonomy.

### Independence of scale

Are workloads markedly different?

- Catalog search has heavy read load and needs a search index.
- Checkout has bursty load and needs low latency.
- Billing runs batch reconciliation jobs.
- Image processing needs dedicated CPU or storage.

Load differences can be a reason to split, though you should check whether the part can scale via a separate module, worker pool, or infrastructure component without creating a new business microservice.

### Independence of availability and failure isolation

If one capability is temporarily unavailable, in what valid state can the rest continue?

- A Catalog search failure may still allow viewing placed Orders.
- A Notification failure should not roll back an order.
- Inventory not responding yet may leave an Order in PENDING state.
- A Payment provider timeout may require querying status before retrying.

If service A calls service B synchronously on every request with no fallback or waiting state, B's failure can cascade into A. Splitting processes without designing for resilience does not automatically create fault isolation.

### Independence of security and compliance

Payment data, identity information, or data under different compliance scopes may require separate boundaries for access control, secrets, auditing, and operations. Identify real requirements from security policies and data owners; do not use "compliance" as a generic excuse to split everything.

### Independence of team ownership

One team can take end-to-end responsibility for a capability: backlog, design, code, deployment, alerts, and production support. Good boundaries reduce the coordination required for normal changes.

If a service has no clear owner or every change requires intervention from a platform team, the service has not achieved the intended autonomy.

## 6. Testing coupling with change scenarios

Instead of debating in the abstract, propose plausible changes and trace how many components must be modified.

Example:

| Change scenario | If boundary is good | Sign of weak boundary |
| --- | --- | --- |
| Add a payment method | Payments changes internal adapter/contract | Sales, Inventory, and Delivery all edit code |
| Change pricing calculation | Pricing/Sales changes per ownership | Multiple services read a shared PriceRule table |
| Change shipping carrier | Delivery changes integration | Checkout must understand carrier-specific APIs |
| Add an Order state | Sales manages state transitions | Multiple services write Order.status |
| Change Customer schema | Customer publishes contract/version | All services depend directly on database schema |

A good boundary does not mean contracts never change. It means frequent changes inside a service are isolated; when a contract changes, there is a compatibility plan and consumers have time to transition.

### Measuring coordinated change

Observe:

- How many repositories/services does a typical business change modify?
- How often are synchronized releases needed?
- How many cross-boundary API calls happen in a single workflow?
- How many teams are affected by a schema migration?
- How many incidents cascade from one service to others?
- How many exceptions must be handled because a consumer interpreted a contract differently?

This is evidence for adjusting boundaries once the system is operating.

## 7. Practical example: choosing boundaries for an ordering flow

Suppose a team is designing a commerce platform. Candidates include Catalog, Sales, Inventory, Payments, and Delivery.

### Sales: keep Order and OrderLine together

Order and OrderLine usually change within the same behaviors: adding items, calculating totals, applying sales policies, and confirming. They share invariants and lifecycles in the sales context. Therefore, they should belong to the same Aggregate or Sales write boundary.

There is no need to create an OrderLine Service just because OrderLine is a separate Entity. An Entity is a domain modeling concept; it is not automatically a deployment unit.

### Inventory: extract when ownership and independence needs are clear enough

Inventory manages reservable stock, Reservations, expiration, and allocation policies. It has its own consistency boundary, can be used by multiple sales channels, and may have a different load or change schedule than Sales.

Sales sends a ReserveStock command; Inventory decides and returns a reservationId or rejection result. Sales stores the reference and workflow state. When an order is canceled, Sales requests ReleaseReservation. This is a boundary verifiable through ownership and behavior.

### Payments: extract when payment integration and controls need autonomy

Payments manages authorization, capture, refunds, provider integrations, idempotency, and reconciliation. It has distinct security, audit, and failure-handling requirements. Sales should not store or directly handle sensitive provider data.

Sales can keep the payment reference and necessary business outcome. Payments is the authority deciding payment transaction status.

### Delivery: extract when the delivery lifecycle is a distinct capability

Delivery manages shipments, carriers, tracking, and delivery exceptions. It can serve multiple order types or channels. If this is an independent capability with its own team and rules, a service boundary has solid grounds.

### Catalog: does not always need a separate service

If Catalog is just a small product list managed by the same Sales team, it can remain a module. If Catalog involves search, merchandising, media, display pricing, and its own release cadence, a separate service can provide benefits.

A reasonable option for a system with clear independence needs:

~~~mermaid
flowchart TB
    Client["Web / Mobile / Partner"] --> Sales["Sales Service"]
    Sales -->|ReserveStock command| Inventory["Inventory Service"]
    Sales -->|AuthorizePayment command| Payments["Payments Service"]
    Sales -->|CreateShipment command| Delivery["Delivery Service"]
    Client -->|Product queries| Catalog["Catalog Service"]
    Inventory -->|Reservation events| Sales
    Payments -->|Payment events| Sales
    Delivery -->|Shipment events| Sales
~~~

The diagram is only a boundary hypothesis. It does not dictate that every request must call all services sequentially or that every service must be created on day one. Workflows need timeouts, idempotency, intermediate states, and appropriate compensation.

## 8. Poor boundaries often create a distributed monolith

A distributed monolith is a system with multiple deployable services that still depend tightly on one another like a monolithic application. It carries the cost of distribution without commensurate autonomy benefits.

Common signs:

- All services must deploy at the same time.
- One request passes through many services just to perform a simple operation.
- Multiple services write to the same database or schema.
- Contracts change constantly and consumers have no compatibility window.
- One service cannot start or operate if another service is temporarily down.
- Teams must coordinate continuously to change a single rule.
- Business logic is split across multiple services with no final decision owner.
- Nested retries create amplifying load when a dependency is slow.
- A minor fault cascades into a system-wide outage.

### Chatty communication

If a screen needs 20 synchronous calls to 6 services to display data, the boundaries or read strategy may be flawed. You can use a composite read model, API composition, or a BFF to serve queries, provided write ownership is not shifted to the aggregator.

### Shared database

Sharing a database can be a transitional phase, yet if multiple services own and update the schema together, they remain coupled through storage. When extracting, gradually move write authority to the owner, publish contracts, and eliminate cross-access along a roadmap.

### Services by Entity or technical layer

Services such as CustomerNameService, OrderLineService, AddressService, or ValidationService rarely represent a complete business capability. They easily create many network calls for one operation and scatter rules.

## 9. Microservices or modular monolith?

Not every Bounded Context needs a deployable service immediately. A modular monolith can keep multiple modules in one process while still enforcing boundaries via packages, interfaces, dependency rules, and logical data ownership.

| Criterion | Modular monolith | Microservices |
| --- | --- | --- |
| Deployment | Single unit | Multiple independent units |
| Communication | In-process/module API | Network API/messaging |
| Transactions | Can share transactions if same DB | Usually local transactions and workflow coordination |
| Scaling | Usually scales whole application | Can scale individual services |
| Failure isolation | Shared process | Can isolate per service if designed properly |
| Operations | Fewer components | Needs discovery, observability, deployment, resilience |
| Best suited for | Clear boundaries not yet needing independent deploy | Proven independence needs |

### A modular monolith is a proving ground for boundaries

You can organize:

- sales owns Order and sales rules.
- inventory owns Stock and Reservation.
- payments owns Payment.
- delivery owns Shipment.

Modules communicate only via defined interfaces or internal events. Accessing another module's repositories or internal tables is prohibited. When a module needs separate scaling, releases, or isolation, it can be extracted into a service with far less rediscovery of ownership.

A modular monolith is not a failed microservice. It is a way to keep clear boundaries while avoiding paying distributed costs before there is a need.

## 10. Decision matrix: comparing boundary candidates

You can use the following table to compare options. It is a discussion tool, not a universal scoring formula.

| Criterion | Evidence favoring split | Evidence favoring merge |
| --- | --- | --- |
| Business capability | Distinct goal and decisions | Just a small technical step |
| Data ownership | Clear source of truth and owner | Multiple parts edit the same data |
| Invariants | Can be protected locally | Frequent atomic updates needed with the other part |
| Change cadence | Changes independently | Always changes together |
| Deployment | Needs separate releases | Must release simultaneously |
| Scale | Markedly different workloads | Similar load, scales together |
| Availability | Can proceed with pending states/fallbacks | Tight synchronous dependency on every request |
| Security | Distinct access/secret/audit boundaries | No isolation requirement |
| Team ownership | One team responsible end-to-end | Multiple teams edit the same rule |
| Operations | Has monitoring and on-call capacity | Lacks distributed operational capacity |

### How to use it

1. List 2–3 boundary options for the same capability.
2. Record real evidence under each criterion, avoiding wishful thinking.
3. Highlight invariants that cannot be distributed or mandatory synchronous requirements.
4. Estimate new costs: network calls, retries, observability, deployment, data migration, and on-call.
5. Choose the option that satisfies independence needs with the smallest possible number of boundaries.
6. Document which assumptions must be verified after deployment.

Do not mechanically sum scores to declare a service "qualified". A single broken critical invariant or missing data owner can be a major issue even if many other criteria favor splitting.

## 11. Roadmap for extracting a service from an existing system

When a system is currently a monolith, do not start by moving all code and databases at once. Pick a capability with a relatively clear boundary, then separate ownership step by step.

### Step 1: establish a baseline and pick a candidate

Measure current changes, load, errors, release coordination, and dependencies. Choose a candidate with clear benefits, a ready owner, and manageable transition risk.

### Step 2: establish module boundaries inside the monolith

Move code into the owning module, define interfaces, forbid reverse dependencies, and turn cross-database accesses into calls through the module API. This exposes coupling before networking is introduced.

### Step 3: define contracts

Design APIs/commands/events in the owner's language. Specify versions, error semantics, idempotency, authorization, timeouts, and compatibility. Consumers do not depend on internal classes or the owner's database schema.

### Step 4: transfer data write ownership

Identify the source of truth, backfill data, and shift write paths step by step. Avoid arbitrary dual-writes from two services. If synchronization is needed during transition, establish clear reconciliation and conflict handling.

### Step 5: use Strangler Fig or Branch by Abstraction

Route a portion of traffic to the new service through a facade/gateway. You can start with the read path or a low-risk use case, then shift write ownership once verified.

### Step 6: design distributed workflows

If an operation previously used a shared transaction, determine which invariants remain local and which commitments need Sagas, reservations, outboxes, or compensation. Do not replicate a monolithic transaction as a chain of synchronous HTTP calls.

### Step 7: observe, compare, and retire the old path

Monitor latency, error rates, duplicates, data drift, event lag, and operational cost. Remove the old path only after data and behavior have been reconciled, a rollback plan exists, and consumers have migrated to the new contract.

### Expand-and-contract for schemas/APIs

When contracts change:

1. Add new fields or endpoints in a compatible way.
2. Deploy the producer supporting both old and new forms.
3. Migrate consumers to the new contract.
4. Monitor old consumer usage and eliminate remaining callers.
5. Remove the old field/endpoint in a separate release.

This avoids requiring every service to upgrade at the exact same moment.

## 12. Costs to account for before splitting

A new microservice brings costs that do not appear or are less pronounced in an internal module:

- Separate build, deployment, rollback, and configuration management.
- Service discovery, routing, TLS, and secret management.
- Timeouts, retries, circuit breakers, bulkheads, and rate limits.
- Message brokers, schema registries, or contract mechanisms.
- Distributed tracing, correlation IDs, and centralized logging.
- Dashboards, alerts, SLOs, and on-call rotation.
- Database migrations, backups, restores, and data retention.
- Handling duplicates, event ordering, eventual consistency, and reconciliation.
- Testing contracts, integrations, and failure modes.
- Managing access permissions and auditing per service.

### Retries can amplify incidents

If Sales retries Inventory 3 times, the API gateway retries 3 times, and the client also retries 3 times, a single operation can generate far more requests than expected. Retries need limits, backoff, jitter, an overall deadline, and idempotency keys. Do not retry all errors identically.

### Network calls have distinct latency and failure modes

An in-process call usually has different semantics from a network call. A request can time out even though the target service processed it successfully. The caller does not know for sure whether the effect happened; idempotency or status queries are needed. This directly shapes how commands and workflows are designed.

## 13. Measuring whether boundaries are working well

Boundaries are not a one-time decision you forget. After deployment, verify whether services are actually more independent.

Useful metrics:

- Percentage of changes requiring deployment of only a single service.
- Number of coordinated releases per month.
- Lead time from commit to production per service.
- Percentage of changes touching multiple services.
- Number of cross-service synchronous calls in a single workflow.
- p95/p99 latency and timeouts across dependencies.
- Number of incidents propagating across boundaries.
- Event lag, retries, dead-letters, and data drift.
- Deployment rollback rate and change failure rate.
- Clarity of ownership and incident resolution time.

Do not optimize a single metric in isolation. Reducing lines of code per service while increasing coordinated deployments can signal bad boundaries. Increasing service count without improving autonomy is also not success.

## 14. Common mistakes

- **One Bounded Context always equals one microservice:** ignores practical deployment and operational needs.
- **One Entity equals one service:** slices Aggregates and invariants apart.
- **Splitting by technical layer:** creates controller, repository, or validation services shared over the network.
- **Splitting just to scale:** without proving workload differences or accounting for communication cost.
- **Sharing a database:** erodes data ownership and forces synchronized releases.
- **Services calling each other too often:** creates chatty communication and cumulative latency.
- **Using synchronous calls for every step:** dependency failures cascade into outages.
- **No end-to-end owner:** nobody is accountable for a capability when production breaks.
- **Creating overly generic shared services:** a small change forces multiple domains onto the same release.
- **Putting every workflow into a giant orchestrator:** the coordinator becomes a container for logic from many domains.
- **Using events to replace APIs for all queries:** consumers must build complex projections and struggle to fetch immediate data.
- **Dual-writing database and broker without an Outbox:** risks losing events or publishing incorrect state.
- **Splitting too much before having operational capability:** multiplies failure points and on-call burden.
- **No roadmap to remove the monolith path:** two write sources coexist indefinitely.

## 15. Process for choosing microservice boundaries

When proposing a boundary, proceed in order:

1. **Describe the business capability.** Clearly state outcomes, users, decisions, and owner.
2. **Identify the subdomain/Bounded Context.** Find where the language and model apply.
3. **List Aggregates and invariants.** Mark which changes must be atomic.
4. **Identify the source of truth.** Specify which service/module owns each piece of data.
5. **Collect change scenarios.** Check which changes need joint releases and which are independent.
6. **Evaluate scale, availability, security, and team ownership.** Use evidence of workload, SLOs, access control, and accountability.
7. **Examine communication.** Estimate API calls, events, latency, retries, timeouts, and eventual consistency.
8. **Compare modular monolith vs. microservice.** Choose the simplest option meeting the need.
9. **Document the boundary hypothesis.** State reasons, assumptions, contracts, owner, and failure modes.
10. **Experiment at a small scope.** Extract one measurable workflow or read/write path.
11. **Observe results.** Compare autonomy, lead time, incidents, and operational cost.
12. **Adjust as new evidence arrives.** Boundaries are models that can evolve with capabilities and the organization.

Review checklist:

- [ ] Does the service represent a business capability with a clear goal?
- [ ] Are Bounded Context and service boundaries distinguished?
- [ ] Is there one owner responsible for data and decisions?
- [ ] Are Aggregates/invariants kept intact without arbitrary splitting?
- [ ] Can frequent changes be released independently?
- [ ] Is there evidence for scale, availability, or security needs?
- [ ] Do contracts avoid exposing internal schemas and classes?
- [ ] Does no service write directly to another service's database?
- [ ] Do workflows have timeouts, retries, idempotency, and compensation where needed?
- [ ] Can the team deploy, observe, and be on-call for the new service?
- [ ] Has it been compared against a modular monolith?
- [ ] Is there a plan for migration, rollback, and retiring the old path?
- [ ] Are there metrics to verify the boundary after deployment?

## Conclusion

Microservice boundaries should emerge from business capabilities and observable independence needs: data ownership, rate of change, deployment, scale, security, availability, and team accountability. DDD helps discover models and Bounded Contexts; Aggregates and invariants show which changes need local consistency. These factors form the basis for a boundary hypothesis, yet they do not automatically dictate the number of services.

A good boundary lets internals change independently behind stable contracts while keeping business rules with the right owner. If splitting forces multiple services to release together, write to the same database, or call one another incessantly, revisit the boundary. A modular monolith is a suitable choice when boundaries are clear but independent deployment needs are not yet strong enough. Extract step by step, measure benefits and costs, and adjust based on production evidence.
