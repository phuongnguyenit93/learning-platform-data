# Identifying a Distributed Monolith Through Practical Coordination Demands

A system with many services does not automatically have an independent microservices architecture. If a small change forces multiple services to be modified simultaneously, services must deploy in a fixed order, a request traverses a long synchronous call chain, or multiple services write to the same database, the system may be operating as a **distributed monolith**.

A distributed monolith is a system split into multiple independently deployed processes or services, yet the parts remain tightly coupled in change, data, runtime, or operations. Deployment boundaries have been separated while responsibility boundaries and collaboration contracts are not yet sufficiently independent. As a result, teams must coordinate across many places just like changing one large application, while also paying network latency, distributed failures, and operational overhead.

You cannot diagnose a distributed monolith solely by counting services, checking for synchronous calls, or seeing a shared platform. A business workflow may legitimately require coordinating multiple independent services. What to examine is the **actual coordination required by a change or a request**: which components must change together, deploy together, be available simultaneously, and share data or state.

This lesson helps identify common forms of coupling, collect evidence from releases and operations, distinguish a distributed monolith from a valid distributed workflow, and select remedies suited to business boundaries and real costs.

## 1. What Is a Distributed Monolith?

### 1.1. Process Separation Alone Does Not Create Independent Services

An independent service needs clear responsibilities, appropriate data ownership, manageable collaboration contracts, and the ability to change within defined bounds. It can communicate with other services, yet should not force every consumer to know internal implementation details or release together every time an implementation changes.

Distributed monoliths commonly exhibit these traits:

- Services deploy separately, yet a single change routinely touches many services.
- Contracts between services change simultaneously or lack compatibility policies.
- Requests require many services running together to finish, even when steps could be independent.
- Multiple services read/write directly to the same schema or data tables.
- Teams cannot release independently because they must wait on each other's releases.
- Failures or slowness in one service readily cascade across many other services.
- Integration tests require spinning up nearly the entire system just to test a minor change.

A system can have ten services and still act as one tightly bound change and deployment block. Conversely, a multi-step workflow across several services can still be well designed if each service owns a distinct capability and the coordination flow has clear contracts, state, and recovery.

### 1.2. Comparison with Other Architecture Styles

| Architecture Style | Characteristics | Typical Change Pattern |
|---|---|---|
| Modular monolith | Single deployment unit; modules have clear internal boundaries | Module changes build/deploy with the app; coupling is controlled in code |
| Well-bounded microservices | Multiple services owning distinct capabilities and data, collaborating via contracts | Many services can change independently while contracts remain compatible |
| Distributed monolith | Multiple deployment units, yet coupling forces tight coordination | Routinely requires editing, testing, or deploying multiple services together |
| Valid distributed workflow | Multiple services participate in one workflow, each with its own owner and state | Coordinated via commands/events, sagas, or process managers with clear failure handling |

"Distributed monolith" is not a label for every system with network calls. It describes the gap between deployment boundaries and actual component independence.

### 1.3. Core Diagnostic Questions

When a team needs to modify a capability, ask:

1. Can the service owning that capability be edited and tested without editing other services?
2. Can a new version be deployed while existing consumers keep working?
3. Do consumers depend on public contracts, or on internal schemas and details?
4. Does one slow or failing service knock out unrelated services?
5. Can one service be rolled back without simultaneously rolling back the entire chain?
6. Can the team clearly identify who owns the data and business rules?

If many answers are no, examine the actual coupling and pinpoint specific root causes.

## 2. Identifying Coupling Through Change Coordination Demands

### 2.1. A Single Business Change Always Pulls in Many Services

A strong signal is when a change can only finish once multiple teams modify code across multiple services, even though the change originates in one specific capability.

For example, adding a `DeliveryInstruction` field to the delivery workflow forces edits to:

- Order Service to add a column to the order table.
- Checkout Service to write the new field.
- Shipping Service to read the field.
- Notification Service to include the field in emails.
- Reporting Service to update queries.
- API Gateway to forward the field.

Some cross-cutting changes genuinely require updating multiple consumers. However, if all consumers must change simultaneously because an internal schema or model is shared, contract boundaries may be wrong.

Distinguish two cases:

- **Intentional coordination:** a new capability requires producer and consumers to support a new contract; there is a compatibility plan and phased rollout.
- **Coupling-driven coordination:** consumers depend on internal structure, database schemas, or producer implementation details and therefore cannot upgrade independently.

### 2.2. Releases Must Follow a Fixed Sequence

A service may be deployable separately on infrastructure yet in practice only releases alongside other services.

For example:

~~~text
Release Order API v3
    ↓ required before
Deploy Checkout v3
    ↓ required before
Deploy Shipping v3
    ↓ required before
Deploy Reporting v3
    ↓ only then
Enable new feature
~~~

If these steps must finish inside one deployment window and cannot roll back independently, the services have release coupling.

Release coupling can stem from:

- Breaking API or message schemas.
- Incompatible shared database schema changes.
- Consumers relying on internal fields or enums.
- Services supporting only a single contract version.
- Feature flags or configs that must flip simultaneously.
- Missing expand-and-contract strategies.
- Tests and migrations running only when every service matches versions.

Not every coordinated release is a bad sign. A foundational shift or major data migration may require planned coordination. What deserves scrutiny is when coordination becomes routine for minor changes.

### 2.3. Using Change Coupling for Evidence

Inspect pull request, issue, and release history:

- How many business changes routinely touch multiple services?
- Are services frequently released together in the same batch?
- Must consumers wait for producers to deploy first?
- Does a change in service A routinely trigger a hotfix in service B?
- Can a single service roll back on its own?
- How many releases get delayed waiting on another team?

A useful metric is the change coordination rate:

\[
ChangeCoordinationRate =
\frac{\text{changes requiring edits or deployments across multiple services}}
{\text{total changes surveyed}}
\]

This metric needs a defined scope and survey period. There is no universal threshold for all organizations; track trends and analyze change categories.

## 3. Identifying Coupling Through Requests and Runtime

### 3.1. Long Synchronous Call Chains

A request may traverse many services:

~~~mermaid
flowchart TD
    CLIENT[Client] --> GATEWAY[API Gateway]
    GATEWAY --> CHECKOUT[Checkout]
    CHECKOUT --> CUSTOMER[Customer]
    CHECKOUT --> PRICING[Pricing]
    CHECKOUT --> INVENTORY[Inventory]
    CHECKOUT --> PAYMENT[Payment]
    CHECKOUT --> ORDER[Order]
~~~

If Checkout must sequentially call Customer, Pricing, Inventory, Payment, and Order before returning a response, response time and availability depend on many services.

With sequential calls, total latency approaches the sum of step latencies plus network overhead. If calls run in parallel, waiting time is still dominated by the slowest dependency, while timeout/cancellation management grows more complex.

A synchronous chain is not automatically a distributed monolith. Synchronous calls can be warranted when the caller needs a result to decide the next step. Warning signs appear when services are forced to be simultaneously available for capabilities detachable from the main request, or when internal changes in one service ripple through the entire call chain.

### 3.2. Cascading Failures

When one service slows down, callers hold connections, threads, or workers longer. In long call chains, load and timeouts cascade:

~~~mermaid
flowchart TD
    A[Checkout waits on Pricing] --> B[Pricing waits on Catalog]
    B --> C[Catalog slows down]
    C --> D[Requests hold resources]
    D --> E[Checkout backlog grows]
    E --> F[Gateway times out]
~~~

A localized issue can turn into a system-wide outage when missing:

- Timeouts tied to an overall deadline.
- Circuit breakers.
- Bulkheads or concurrency caps.
- Retries with backoff and limits.
- Safe fallbacks.
- Queues for deferrable work.
- Latency and dependency health monitoring.

Resilience patterns mitigate runtime impact, yet do not substitute for fixing business boundaries if services still know too much about each other.

### 3.3. Measuring Request Depth and Fan-Out

For critical flows, record:

- Number of services participating in a request.
- Synchronous call chain depth.
- Fan-out calls per service.
- Request failure rate attributable to dependencies.
- p95/p99 latency of each dependency.
- Timeout, retry, and circuit-open rates.
- Share of requests completing even when an optional capability fails.

Distributed tracing reconstructs actual call graphs. Distinguish mandatory calls from supporting calls; a request having many spans does not automatically mean every span represents unnecessary coupling.

### 3.4. Distinguishing Request-Response from Business Workflows

If checkout must receive an authorization decision before confirming payment, synchronous or request-response communication may make sense. If checkout merely needs to notify analytics so reports update, waiting for analytics inside the primary request is usually unnecessary.

The key question is whether the dependency's outcome is a precondition for the caller to finish its business action, or simply a follow-up task.

## 4. Identifying Coupling Through Data Ownership

### 4.1. Multiple Services Writing to One Database Schema

A system split into multiple services where all write directly to shared tables typically has strong data coupling.

~~~mermaid
flowchart TD
    ORDER[Order Service] --> DB[(Shared Database)]
    CHECKOUT[Checkout Service] --> DB
    REPORT[Reporting Service] --> DB
    SUPPORT[Support Service] --> DB
~~~

When Order alters the schema, Checkout or Support can break even if Order's API stayed unchanged. A service writing directly into tables can accidentally bypass the owner's validation or invariants.

Sharing a database server is not necessarily problematic. Multiple independent databases/schemas can run on the same cluster. What to avoid is multiple services sharing ownership and mutating the same business data without a clear owner.

### 4.2. Distinguishing Shared Infrastructure from Shared Data Ownership

Cases:

- **Shared infrastructure:** multiple services share a database cluster, yet each owns a distinct schema and write rights. This is infrastructure sharing.
- **Controlled shared read model:** a consumer reads a projection or replica published for a specific purpose. This can be a valid read contract.
- **Shared write ownership:** multiple services write directly to the same table or aggregate. This is a high-risk sign.
- **Database-as-integration:** other services query internal tables directly instead of using API/event contracts. This couples to the persistence model.

One service should own the data and business invariants it is responsible for. Consumers needing data should use well-designed APIs, events, or read models.

### 4.3. Signs of Schema Coupling

- Consumers import table names, columns, or ORM entities from another service.
- One service's migration breaks another service.
- Changing a column requires multiple services to deploy together.
- Multiple services write to the same aggregate.
- Consumers directly join internal tables of producers.
- No one can tell who is responsible for repairing invalid data.

When these signs appear, map read/write paths by service, establish owners, and move interactions to contracts or projections.

## 5. Identifying Coupling Through Organization and Operations

### 5.1. Many Services, Yet One Group Must Understand Everything

One team can own multiple services—that is not automatically wrong. However, if every change requires a handful of people who understand the entire call graph, schemas, and release sequence, boundaries are not reducing coordination load.

Signs:

- No clear owner for APIs or data.
- One team must review every change across multiple services.
- Teams cannot deploy when another team is unavailable.
- Incidents require multiple teams just to trace a simple bug.
- Runbooks fail to clarify which service owns a capability.

### 5.2. Mismatched Team Boundaries and Service Boundaries

If each service belongs to a different team yet every change requires multiple teams to edit code, the system may reflect an org chart rather than business capabilities.

Conversely, multiple services under one team can still maintain clean boundaries if data, contracts, and deployments stay independent. Team count does not dictate coupling, though cross-team coordination cost is real evidence worth measuring.

### 5.3. Operations Must Coordinate All Services Simultaneously

Additional signs:

- One incident routinely affects multiple services along a dependency chain.
- Rolling back one service breaks another because schemas changed.
- Scaling one capability forces scaling a whole group of services.
- One service cannot run tests or local development unless the entire system boots up.
- Health checks depend on all downstream services, marking a service unhealthy even while its core capability works.

Health checks should reflect a service's readiness to serve its primary responsibility. Optional dependencies can be monitored separately rather than failing the whole service's readiness.

## 6. Real-World Example: An Ordering System That Looks Like Microservices

### 6.1. Initial Architecture

Suppose a system has these services:

- Checkout Service.
- Customer Service.
- Pricing Service.
- Inventory Service.
- Payment Service.
- Order Service.
- Notification Service.

Each service has its own container and pipeline. However, Checkout directly reads the customer schema, Pricing queries Catalog's product tables, Order reads inventory tables to check status, and Notification reads Order tables to build email content.

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> CUSTOMER[Customer]
    CHECKOUT --> PRICING[Pricing]
    CHECKOUT --> INVENTORY[Inventory]
    CHECKOUT --> PAYMENT[Payment]
    CHECKOUT --> ORDER[Order]
    ORDER --> NOTIFY[Notification]
    CHECKOUT -. direct SQL .-> CUSTOMERDB[(Customer DB)]
    PRICING -. direct SQL .-> CATALOGDB[(Catalog DB)]
    ORDER -. direct SQL .-> INVENTORYDB[(Inventory DB)]
    NOTIFY -. direct SQL .-> ORDERDB[(Order DB)]
~~~

Services expose separate endpoints yet consumers remain coupled to database schemas and deployment ordering. Changing a field in Customer can force edits in Checkout; changing Order tables can force edits in Notification.

### 6.2. A Small Change Reveals Coupling

Product wants to add regional shipping policies. To ship it, the team must:

1. Add a field to the Customer database.
2. Update Checkout to read the new field.
3. Update Pricing to compute fees.
4. Update Order to store the result.
5. Update Notification to display the fee.
6. Update Reporting to group revenue.
7. Deploy in strict sequence so consumers do not read a missing schema.

This is concrete evidence of release and data coupling. If a shipping-fee policy change forces multiple services to alter internal representations, capability boundaries are unclear.

### 6.3. Improvement Direction

We can establish:

- Customer Service owns customer profiles and publishes addresses by contract.
- Pricing Service owns regional fee rules and returns a time-bounded quote.
- Order Service owns a snapshot of conditions accepted at order placement.
- Checkout orchestrates the flow and stores state per contract.
- Notification consumes `OrderConfirmed` events or queries via public API instead of reading internal tables.
- Reporting uses dedicated events/projections suited to reporting needs.

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> CUSTOMERAPI[Customer Contract]
    CHECKOUT --> PRICINGAPI[Pricing Contract]
    CHECKOUT --> INVENTORYAPI[Inventory Contract]
    CHECKOUT --> PAYMENTAPI[Payment Contract]
    CHECKOUT --> ORDERAPI[Order Contract]
    ORDERAPI --> EVENT[OrderConfirmed Event]
    EVENT --> NOTIFY[Notification Consumer]
    EVENT --> REPORT[Reporting Projection]
~~~

This direction does not eliminate all coordination. Checkout still requires mandatory steps to confirm an order. The improvement is that consumers no longer touch internal data, follow-up tasks no longer block the primary request, and contracts can evolve under compatibility policies.

## 7. Distinguishing a Distributed Monolith from a Valid Distributed Workflow

### 7.1. A Workflow with Multiple Mandatory Steps Can Still Be Sound

An order transaction may legitimately need:

- Reserving stock.
- Authorizing payment.
- Creating the order.
- Confirming status.

These steps are business-related. If one step fails, the workflow must retry, reject, or compensate. This is intentional orchestration, not automatically a distributed monolith.

What matters is that the workflow has a clear owner or process manager, observable state, isolated service data, and contracts that do not leak implementation details.

### 7.2. Using Sagas or Process Managers for Long-Running Workflows

A saga tracks steps and compensating actions:

~~~mermaid
stateDiagram-v2
    [*] --> RESERVING
    RESERVING --> AUTHORIZING: Reservation succeeded
    RESERVING --> REJECTED: Reservation rejected
    AUTHORIZING --> CONFIRMING: Payment authorized
    AUTHORIZING --> RELEASING: Payment failed
    CONFIRMING --> COMPLETED: Order confirmed
    CONFIRMING --> COMPENSATING: Confirmation failed
    RELEASING --> FAILED: Reservation released
    COMPENSATING --> MANUAL_REVIEW: Compensation unresolved
    COMPENSATING --> FAILED: Compensation completed
~~~

Each step needs idempotency, deadlines, and recovery states. A saga does not turn a workflow into an atomic transaction; it manages partial outcomes and compensating actions.

### 7.3. Event-Driven Does Not Automatically Mean Low Coupling

A system emitting events where consumers depend on unversioned schemas, require simultaneous consumer deployments, or expose internal events can still be tightly coupled.

Event contracts require:

- Clear business meaning.
- Producer and consumer ownership.
- Schema evolution policies.
- Unknown-field handling rules.
- Idempotency and duplicate handling.
- Retries, dead-letter queues, and replay.
- Correlation/causation IDs.
- Lag and consumer health observability.

Converting HTTP calls into events without defining semantics and failure handling may simply shift coupling into a harder-to-debug form.

### 7.4. Synchronous Is Not Always Bad

A query needing current data or an authorization decision may require request-response. Evaluate:

- Does the caller genuinely need the result immediately?
- Is the dependency a mandatory business precondition?
- Can previously confirmed data or a read model suffice?
- Are overall deadlines and failure behaviors defined?
- Can the contract stay compatible when the implementation changes?

The goal is reducing unnecessary coupling, not banning every synchronous call.

## 8. Evidence Set for Identifying a Distributed Monolith

Do not rely on a single metric. Collect evidence across change, runtime, data, tests, and organization.

### 8.1. Change and Release Evidence

| Question | Evidence Source |
|---|---|
| How many services does a typical change edit? | Pull requests, commits, issues |
| Are simultaneous deployments required? | Release pipelines, deployment history |
| Must consumers wait for producers? | Rollout plans, compatibility policies |
| Are rollbacks independent? | Incident and rollback records |
| Are breaking changes frequent? | API/schema version history |

### 8.2. Runtime Evidence

| Question | Evidence Source |
|---|---|
| How many services does one request traverse? | Distributed traces |
| Which dependencies inflate latency? | Span durations, p95/p99 |
| Do failures cascade? | Error traces, timeouts, circuit states |
| Which services are genuinely mandatory? | Failure injection, fallback tests |
| Do retries amplify load? | Retry counts, queue depth |

### 8.3. Data Ownership Evidence

| Question | Evidence Source |
|---|---|
| Which service owns a table or aggregate? | Schema owners, repository mappings |
| Who writes to the table? | Query logs, database permissions |
| Do consumers query internal tables? | SQL searches, connection identities |
| Which services does a migration impact? | Migration history, deployment plans |
| Is data copied without governance? | Data lineage, sync jobs |

### 8.4. Testing and Team Evidence

- Do a single service's tests require booting the entire stack?
- Are there dedicated contract tests for producers/consumers?
- Which team owns each capability and API?
- Do changes wait on reviews from multiple teams?
- Can incidents be handled by the service owner alone?
- Are runbooks and dashboards aligned with service boundaries?

Combining multiple sources avoids mistaking a sound engineering trade-off for systemic coupling.

## 9. Coupling Assessment Matrix

A qualitative matrix can guide synthesis:

| Dimension | Low Coupling | Needs Attention | High Coupling |
|---|---|---|---|
| Change | Changes usually stay within one owner | Some changes require consumer updates | Most changes edit multiple services |
| Release | Can deploy compatibly and independently | Occasional planned coordinated releases | Routinely requires simultaneous or sequenced deployments |
| Runtime | Mandatory dependencies are bounded | Some requests have wide fan-out | Deep call chains, cascading failures |
| Data | Owner writes data; consumers use contracts | Managed shared read models exist | Multiple services read/write shared internal tables |
| Contract | Clear versioning and compatibility | Coordinated breaking changes occur | Contracts change simultaneously without transitions |
| Test | Unit/contract/integration per boundary | Some tests span multiple services | Testing tiny changes requires booting the whole system |
| Team | Clear ownership and on-call | Some overlapping responsibilities | Every change/incident requires multiple teams together |

This matrix facilitates discussion rather than acting as an absolute scoring standard. Record concrete examples for each judgment and track trends over time.

## 10. Remedies Matched to Root Causes

### 10.1. If Business Boundaries Are Unstable, Consider a Modular Monolith

Not every module needs independent deployment. If capabilities always change together, are owned by one team, and lack a clear runtime reason to split, a modular monolith can be simpler.

A sound modular monolith still maintains:

- Module ownership.
- Clear public APIs.
- Controlled dependency direction.
- No direct access to another module's internal state.
- Architecture tests.
- Module-level and integration-boundary tests.

You can retain one deployment unit while strengthening code boundaries. Only split into services when ownership, scaling, reliability, or release-independence benefits are substantial.

### 10.2. If Consumers Depend on Schemas, Move to Contracts

- Identify the service owning the data.
- Publish appropriate APIs or event contracts.
- Migrate consumers off internal table queries.
- Use DTOs/read models for reading needs.
- Add versioning and compatibility policies.
- Revoke direct write privileges to the owner's schema.

Transitions may require a parallel phase. Track remaining consumers on the old schema before removing it.

### 10.3. If Release Coupling Is High, Use Expand-and-Contract

A schema or API change can roll out in phases:

1. **Expand:** add new fields/APIs compatibly.
2. **Dual support:** producer supports both old and new contracts during transition.
3. **Migrate consumers:** update consumers group by group.
4. **Observe:** verify old consumers are no longer active.
5. **Contract:** remove old fields/APIs in a separate release.

Never drop old fields as soon as the producer supports new ones. Consumers may not be upgraded yet, or multiple versions may be running concurrently.

### 10.4. If Runtime Coupling Is High, Reduce Mandatory Dependencies

- Set timeouts from an overall deadline.
- Cap fan-out and concurrency.
- Use circuit breakers and bulkheads.
- Offload optional tasks to queues/events.
- Use caches/read models when freshness permits.
- Return partial responses with clear statuses if business accepts them.
- Provide safe fallbacks and `UNKNOWN` states for uncertain outcomes.

Do not make a mandatory step asynchronous merely to lower latency. If the caller needs the outcome to protect an invariant, keep it in the workflow while making failure semantics explicit.

### 10.5. If Team Coupling Is High, Clarify Ownership

- Assign owners to capabilities, data, and contracts.
- Clarify who is accountable when APIs change.
- Establish deprecation announcement processes.
- Build per-service runbooks and dashboards.
- Empower owners to deploy and roll back within compatibility windows.
- Reduce changes requiring approval by a central committee.

Reorganizing teams without changing data ownership and contracts rarely solves technical coupling.

## 11. Avoiding Wrong Reactions When Discovering a Distributed Monolith

### 11.1. Do Not Split More Services Just to Shrink Service Size

Splitting one service into five can multiply network hops, deployment units, and failure modes without lowering coupling. Establish capabilities and owners before splitting.

### 11.2. Do Not Turn Every Call into an Event

Events fit notifying about facts that happened or asynchronous tasks runnable later. They do not replace every request-response or command needing an immediate result.

### 11.3. Do Not Build an Even Larger Shared Database for Quick Sync

A shared database simplifies queries temporarily while eroding data ownership. If a shared read model is needed, publish explicit schemas and semantics while keeping one writer owner.

### 11.4. Do Not Add an API Facade Just to Hide Many Dependencies

A gateway or orchestration service can aggregate calls yet still create coupling if it depends on every implementation and changes alongside every consumer. A facade needs clear business responsibilities and contracts.

### 11.5. Do Not Demand Absolute Independence

Services cannot be independent of everything. Workflows with genuine business relationships require coordination. The goal is for every dependency to have a clear reason, owner, and failure behavior, while consumers are never forced to know non-contract details.

## 12. Process for Assessing a Suspected Distributed Monolith

Execute a scoped assessment:

1. **Pick a capability:** start with a business flow spanning many services or needing frequent release coordination.
2. **Map runtime flow:** record synchronous calls, events, queues, and mandatory dependencies.
3. **Map data ownership:** identify which service owns each aggregate, table, and read model.
4. **Sample changes:** review recent changes and record how many services/teams participated.
5. **Sample releases:** inspect deploy ordering, rollbacks, and compatibility windows.
6. **Measure runtime:** inspect traces, latency, timeouts, retries, circuit breakers, and failure propagation.
7. **Inspect contracts:** check API/schema versions, consumer compatibility, and direct database access.
8. **Evaluate testing:** check how many services small changes must boot and which boundaries lack contract tests.
9. **Pinpoint root causes:** change coupling, data coupling, runtime coupling, ownership, or release policies.
10. **Pick one boundary to improve:** prioritize high-impact areas with willing owners.
11. **Change incrementally:** contracts first, migrate consumers, observe, then remove old paths.
12. **Re-measure:** compare coordination rates, release independence, call chains, and failure impact.

You do not need to re-architect the entire system at once. Improving one boundary provides evidence and templates for subsequent capabilities.

## 13. Testing Independence After Refactoring

### 13.1. Contract Tests

Verify producers still satisfy published schemas and semantics; verify consumers handle supported contract versions. For events, test schema evolution, optional fields, and unknown-field behavior.

### 13.2. Consumer-Driven Contracts

Consumers publish the API slices they actually use. Producers run contract tests to ensure changes do not break registered consumers. This identifies real consumers and reduces keeping unused APIs alive.

### 13.3. Architecture Tests

Automatically verify:

- Domains do not import adapters or vendor SDKs.
- Modules do not access internal packages of other modules.
- Forbidden dependency cycles are absent.
- Consumers do not depend on persistence entities of other services.
- Dependencies cross only approved public APIs.

### 13.4. Failure Injection and Resilience Tests

Simulate:

- A downstream service timing out.
- A consumer stopping event consumption.
- Temporary broker unavailability.
- A dependency returning rate-limit errors.
- A service recovering after caller retries.
- Message redelivery.

Verify failures remain isolated, states stay observable, and no duplicate side effects occur.

### 13.5. Deployment Compatibility Tests

Exercise supported version pairs:

- New producer with old consumer.
- Old producer with new consumer.
- New schema with consumer ignoring unknown fields.
- Rolling back producer while consumers remain on the new version.

Not every combination must be supported forever. However, the compatibility window must be defined and tested.

## 14. Metrics to Track After Improvements

| Metric | Meaning |
|---|---|
| Change coordination rate | Share of changes requiring edits to multiple services |
| Coordinated deployment rate | Share of releases requiring simultaneous deployment |
| Independent rollback rate | Ability to roll back a single service alone |
| Synchronous call depth | Depth of call chains inside a request |
| Dependency failure contribution | Share of request failures caused downstream |
| Shared-write count | Number of services holding write access to data outside their ownership |
| Contract breaking frequency | Frequency of breaking changes |
| Consumer migration time | Time consumers take to move to new contracts |
| Cross-team review count | Number of teams required to review a change |
| Incident blast radius | Number of capabilities/services affected by one failure |

Track these alongside SLAs, latency, business quality, and operational costs. Cutting call counts or changed-service counts is meaningless if the system becomes harder to understand or loses invariant protection.

## 15. Distributed Monolith Identification Checklist

- [ ] Does a small change routinely require editing multiple services?
- [ ] Must services deploy simultaneously or in a fixed sequence?
- [ ] Do consumers depend on database schemas or internal ORM entities of other services?
- [ ] Do multiple services write to the same aggregate or business table?
- [ ] Do requests have deep synchronous call chains or wide fan-out?
- [ ] Does failure in one dependency cascade to unrelated capabilities?
- [ ] Can a service roll back and operate with supported consumer versions?
- [ ] Do contracts have versioning, deprecation, and compatibility windows?
- [ ] Do events have clear semantics, idempotency, retries, and replay?
- [ ] Does every service have data, API, and operational owners?
- [ ] Does testing a small change require booting nearly the entire system?
- [ ] Do you have evidence from PRs, releases, traces, and incidents rather than architecture diagrams alone?
- [ ] Have you considered a modular monolith if independent deployment is not yet needed?
- [ ] Is there an incremental boundary-improvement plan with follow-up measurements?

**Conclusion:** A distributed monolith emerges when services are separated by deployment yet remain tightly bound in change, release, data, or runtime coordination. Diagnose it using change history, deployments, dependency traces, data write privileges, and resilience. Distinguish valid distributed workflows with genuine business coordination from coupling caused by weak contracts or unclear ownership. When improving, fix the true root cause: clarify owners and contracts, separate data ownership, drop non-mandatory synchronous dependencies, add compatibility and resilience—or keep a modular monolith if that is the simpler, better-fitting boundary. The goal is reducing mandatory coordination and real ripple impact, not hitting a target service count.
