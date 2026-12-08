# Incremental Replacement Using the Strangler Approach When Appropriate

When a legacy system is still serving active business operations, replacing the entire system at once usually carries high risk. The system may hold hidden rules, historical data, external integrations, and workflows that documentation does not fully describe. A full rewrite project can drag on while the old system must still be maintained; by cutover day, the new system may not cover all real-world behaviors.

The **Strangler Pattern** is an approach to incremental modernization: building a routing layer or entry point that moves business capabilities one by one to the new implementation, while unmigrated capabilities keep running on the legacy system. Over time, the new system assumes increasing responsibility; the old system shrinks and can eventually be decommissioned.

In Domain-Driven Design (DDD), this approach is useful when the team has identified Bounded Contexts or capabilities that can be gradually separated from the legacy system. Each new part needs clear models, contracts, and data ownership. Strangler is not merely placing a reverse proxy in front of two applications; it is a strategy for controlled transfer of business responsibility and data.

## 1. What Problems Does the Strangler Pattern Solve?

A legacy system may be running stably yet be hard to change because:

- Different business areas share a single data model and codebase.
- A small change impacts many features.
- Technology, libraries, or platforms have become hard to maintain.
- Business rules are scattered across stored procedures, batch jobs, UI, and services.
- There are insufficient tests to know which behaviors must be preserved.
- Stopping the system to switch over disrupts business operations.
- Data and external integrations make big-bang replacement high risk.

Strangler enables the team to migrate one valuable slice at a time. The legacy system and the new part coexist for a period; a routing point decides which requests go where. Once a capability is transferred and verified, traffic for that capability shifts to the new part.

The goal is gradually reducing the legacy system's scope of responsibility while keeping operations running. Migration must have clear progression, completion criteria, and a recovery plan if the new part encounters incidents.

## 2. Core Idea: Wrap, Transfer, Retire

Strangler usually involves three major activities:

1. **Wrap the existing system:** create an entry point or facade layer to control how clients access existing capabilities.
2. **Transfer piece by piece:** build the new capability, verify outcomes, and route corresponding requests to the new part.
3. **Retire the old part:** once no consumers, data, or jobs depend on the old capability, stop and delete that implementation.

~~~mermaid
flowchart TD
    C["Client / Consumer"] --> F["Facade / Router"]
    F --> L["Legacy System"]
    F --> N["New System"]
    L --> D[("Legacy Data")]
    N --> ND[("New Data")]
    F -. "Gradually shift routes by capability" .-> N
~~~

Initially, most requests still go to the legacy system. After each migration wave, the router sends another capability to the new system. Eventually, old routes are no longer used and the legacy system can be shut down.

Not every project needs an entirely new facade. You can use an API gateway, reverse proxy, load balancer, in-app router, or an adapter at the application layer. What matters is having a single point controlling traffic routing so destinations can change without forcing every client to know about two systems.

## 3. Strangler Is Not a Full Rewrite

A full rewrite usually tries to build a broad replacement system and switch all users at one point in time. Strangler divides scope into capabilities that can be deployed and verified independently.

| Criterion | Big-bang replacement | Strangler |
| --- | --- | --- |
| Release scope | Most or all of the system | One capability or slice |
| Switch timing | One large cutover | Multiple handovers |
| Legacy system | Continues serving until cutover day | Coexists and shrinks gradually |
| Risk | Concentrated at the big cutover | Distributed, though requires managing two-system state |
| Verification | Hard to get real feedback until big integration | Verifiable piece by piece with real users and data |
| Temporary cost | May maintain a long-lived rewrite branch | Must operate two implementations and compatibility layers |

Strangler still requires a clear target design. If you only add new routes without defining data ownership, contracts, and criteria for deleting old code, the system can get stuck with two implementations coexisting forever.

## 4. Choose Migration Slices by Business Capability

Do not choose slices purely by package, table, or class count. Start from a business capability that can be described in the language of users and domain experts.

Examples in a sales system:

| Capability | Potential migration scope |
| --- | --- |
| Price lookup | Calculate and return selling price for a product |
| Customer management | Create, update, and look up customer profiles |
| Stock reservation | Check and create reservations for orders |
| Payment | Authorize, capture, and refund |
| Order tracking | Return order status and history |

A good slice typically:

- Has clear enough business value to prioritize.
- Has defined inputs, outputs, and consumers.
- Can establish a data ownership boundary.
- Can be transferred without altering too many other capabilities.
- Can be tested and observed independently.
- Has fallback handling if the new part is not ready.

If a capability depends deeply on many legacy functions, look for a smaller seam or extract dependencies behind clear contracts before moving it.

## 5. Use Bounded Contexts to Define Target Boundaries

DDD helps the team recognize that a legacy system may mix multiple business models together. Strangler can move individual Bounded Contexts or specific capabilities within a context to the new implementation.

For example, a legacy ERP application has a `Customer` class shared across sales, billing, and support. In the new model:

- Sales owns buyer data and details needed to create transactions.
- Billing owns legal entities and invoicing details.
- Support owns contact information for handling support requests.

Do not move the legacy `Customer` class verbatim into a new service and keep sharing it. Define the target models and inter-context contracts. Old data may need mapping into several distinct models.

A Bounded Context does not have to become a microservice immediately. It can move into a new module inside the same modular monolith first, then split deployment later if operational reasons require it.

## 6. Find Seams: Where to Cut Without Breaking the System

A seam is a point where the team can swap behavior or processing targets without modifying every consumer. Seams can reside at:

- API endpoints or controllers.
- Application services called by multiple screens.
- Interfaces or adapters between modules.
- Message handlers or event consumers.
- Batch jobs or scheduled tasks.
- A data access layer used by multiple features.
- An API gateway or reverse proxy in front of the application.

For example, if all clients hit the legacy database or internal endpoints directly, moving a capability is hard because there is no centralized routing point. The team can build an API facade first, migrate clients to the facade, and only then swap the implementation behind it.

Not every seam has to be HTTP. Inside a monolith, Java interfaces can be used; in integrated systems, message contracts can be used. Choose seams based on how consumers interact and how easily implementations can be swapped.

## 7. Strangler Facade and Router

The Facade provides a stable contract to consumers while the implementation behind it changes. The Router decides whether requests are handled by legacy or the new part.

Example contract:

~~~java
public interface PriceQuote {
    QuoteResult calculate(QuoteRequest request);
}
~~~

During transition, two implementations may exist:

~~~java
public final class LegacyPriceQuote implements PriceQuote {
    private final LegacyPricingClient legacy;

    public LegacyPriceQuote(LegacyPricingClient legacy) {
        this.legacy = legacy;
    }

    @Override
    public QuoteResult calculate(QuoteRequest request) {
        return legacy.calculate(request);
    }
}

public final class NewPriceQuote implements PriceQuote {
    private final PricingApplication pricing;

    public NewPriceQuote(PricingApplication pricing) {
        this.pricing = pricing;
    }

    @Override
    public QuoteResult calculate(QuoteRequest request) {
        return pricing.calculate(request);
    }
}
~~~

The router can select the implementation via configuration:

~~~java
public final class RoutingPriceQuote implements PriceQuote {
    private final PriceQuote legacy;
    private final PriceQuote modern;
    private final MigrationRoutingPolicy routing;

    public RoutingPriceQuote(
        PriceQuote legacy,
        PriceQuote modern,
        MigrationRoutingPolicy routing
    ) {
        this.legacy = legacy;
        this.modern = modern;
        this.routing = routing;
    }

    @Override
    public QuoteResult calculate(QuoteRequest request) {
        return routing.useNewImplementation(request)
            ? modern.calculate(request)
            : legacy.calculate(request);
    }
}
~~~

This is a structural example. In production, the routing policy must be stable by a business key, configurable by tenant, user group, or capability. Do not let the same transaction arbitrarily read from legacy one moment and write to the new system the next.

## 8. Shift Routes by Capability, Tenant, or User Group

There are several ways to roll out the new part gradually:

| Strategy | How it works | When suitable |
| --- | --- | --- |
| By capability | All requests for a capability switch to the new implementation | Capability has clear boundaries |
| By tenant | A subset of customers/organizations use the new system | B2B or multi-tenant systems |
| By user group | Internal staff or beta users use the new part first | Controlled real-world testing needed |
| By percentage | A percentage of requests goes to the new part | Traffic is splittable and data remains consistent |
| By region or channel | One region or sales channel switches first | System has regional/channel operational differences |

Switching by capability is usually easier to understand because one capability has one owner and one primary implementation at a time. Percentage-based routing only fits when you can guarantee a business entity is not written by two competing implementations. For example, do not randomly route update requests for the same order across two systems.

Routing keys must be stable and observable. If using tenants, ensure all related requests for the same tenant go to the same implementation during handover, unless the data model explicitly supports coexistence state.

## 9. Data Ownership During Coexistence

This is often the hardest part of Strangler. When legacy and the new system run side by side, you must know which place is the authoritative source for each piece of data.

A safe rule is establishing **a single authoritative write owner for each business dataset at any given time**. The other system may hold a replica for reading or translation, but how that replica is updated must be explicit.

Example:

| Data | Early-stage owner | Post-migration owner |
| --- | --- | --- |
| Customer profile | Legacy CRM | New Customer Management |
| Price quote | Legacy Sales | New Pricing/Sales |
| Inventory reservation | Legacy Inventory | New Inventory |
| Payment transaction | Payment provider or legacy module | New Payment context, depending on ownership |

Do not let both legacy and the new part write to the same master data without an arbitration mechanism. Two writers can create irreconcilable states.

Specify owners by capability or aggregate, not just by database. One database can hold multiple schemas while ownership still remains clear.

## 10. Data Migration Strategies

Depending on legacy capabilities and business requirements, choose one of these approaches:

**Cutover data transfer by slice**

Freeze or restrict updates in a short window, migrate data, reconcile, then switch owner and route. Fits when a small maintenance window is acceptable.

**Backfill then sync changes**

Copy historical data first, then capture changes occurring during backfill. Once sync lag reaches zero or stays within tolerance, switch ownership.

**Read from old source, write to new source**

For a phase, the new system can read data from legacy via an adapter while writing only new changes to its own store. Clear rules are needed for which data may be read and when the dependency ends.

**Read projections or replicas**

Consumers maintain local read models from events or change feeds. Replicas need versions/checkpoints and a rebuild mechanism.

No strategy fits every case. Evaluate data volume, change-capture capability, downtime requirements, acceptable latency, and rollback feasibility.

## 11. Avoid Uncontrolled Dual Writes

A common anti-pattern is writing the same change to both the legacy database and the new database within a single request:

~~~text
Request
  -> write Legacy DB
  -> write New DB
  -> return success
~~~

If the first write succeeds and the second fails, the two systems go out of sync. If retried, the operation may execute twice. A standard transaction cannot guarantee atomicity across two independent databases.

Ways to reduce risk:

- Designate a single write owner per phase.
- Use a transactional outbox on the owning system to publish changes reliably.
- Use CDC (change data capture) when suitable for the legacy platform.
- Consumers process idempotently and save checkpoints.
- Reconcile data by key and version.
- Use sagas or compensating workflows when business requires coordinating multiple systems.

Dual write should only be used with explicit designs for partial failure, retries, deduplication, and reconciliation. Do not treat calling two repositories sequentially as a data synchronization mechanism.

## 12. Expand-and-Contract for Schemas and Contracts

During coexistence, legacy and the new system may need to use the same contract or schema. Breaking changes can bring down one side.

Expand-and-Contract breaks changes into steps:

1. **Expand:** add new fields, endpoints, or event versions in a backward-compatible way.
2. Deploy consumers capable of reading both old and new formats.
3. Switch producers to emit the new format or write the new data.
4. Backfill old data and verify.
5. Monitor to ensure no consumers still use the old format.
6. **Contract:** remove old fields, endpoints, or schemas after all consumers have migrated.

For example, when replacing `customer_code` with `customer_id`:

- Add `customer_id` while keeping `customer_code`.
- Backfill `customer_id` from existing data.
- New consumers read `customer_id` with a fallback during transition.
- Producers write `customer_id`.
- Confirm all consumers use the new ID.
- Drop `customer_code` once no dependencies remain.

Do not drop columns or alter field meanings as soon as the new part deploys. Multiple application versions may run simultaneously during rolling deployments.

## 13. Migrate One Capability in Phases

A capability migration workflow may look like:

~~~mermaid
flowchart TD
    A["Survey capability and consumers"] --> B["Place facade / seam"]
    B --> C["Specify behavior and data"]
    C --> D["Build new implementation"]
    D --> E["Backfill / sync data"]
    E --> F["Compare results and test"]
    F --> G{"Meets cutover criteria?"}
    G -->|No| D
    G -->|Yes| H["Switch route to new part"]
    H --> I["Monitor and keep rollback window"]
    I --> J{"Stable and no old dependencies left?"}
    J -->|Not yet| I
    J -->|Yes| K["Retire legacy capability"]
~~~

Not every capability needs all the exact same steps. A read-only API can transition more simply than a financial update workflow. For critical data, add reconciliation and recovery plans.

## 14. Verify Equivalent Behavior Before Cutover

The new part must satisfy confirmed business behaviors. Do not compare only HTTP responses or record counts.

Verification methods:

- **Characterization tests:** capture current legacy behavior across representative scenarios.
- **Contract tests:** verify consumers and providers adhere to contracts.
- **Golden master:** save reference outputs for a fixed input set and compare where feasible.
- **Shadow traffic:** send request copies to the new implementation for comparison, while allowing only one side to produce side effects.
- **Data reconciliation:** cross-check counts, monetary totals, states, and data relationships.
- **Business acceptance:** experts confirm outputs and edge cases.

Not every output needs to match byte-for-byte. The new part may return clearer errors or use a different data model, but business outcomes must be confirmed. Intentional differences must be documented and approved by the business owner.

## 15. Shadow Traffic and Limiting Side Effects

Shadow traffic tests the new implementation on real requests before shifting official processing authority.

~~~mermaid
flowchart LR
    C["Client Request"] --> R["Router"]
    R --> L["Legacy: returns primary result"]
    R -. "Read-only / shadow copy" .-> N["New: computes comparison result"]
    L --> O["Response to client"]
    N --> M["Metrics / Diff"]
~~~

The shadow implementation must not send emails, charge money, create reservations, dispatch shipments, or trigger real side effects if the goal is only comparison. Use test data, sandboxes, or dry-run modes.

If the new implementation needs state that only legacy holds, use a replica or controlled read adapter. Do not let shadow traffic write back to the primary data source.

Comparison results should be classified:

- Differences caused by bugs in the new implementation.
- Differences caused by unsynchronized data.
- Differences caused by timing or state changes between the two executions.
- Intentional differences due to new rules.

Unexplained discrepancy metrics must be resolved before cutover.

## 16. Cutover: Shifting Processing Authority to the New System

Cutover is the moment the router shifts a capability or dataset to the new implementation. Before switching, determine:

- Exact route and routing key.
- Post-cutover data write owner.
- Final sync status and checkpoint.
- Which consumers, jobs, and integrations must shift along with it.
- Conditions to pause or abort cutover.
- How rollback and post-cutover data will be handled.

A cutover can follow these steps:

1. Pause or restrict writes within the migrated scope if needed.
2. Wait for events/change feeds to process up to the agreed checkpoint.
3. Reconcile data and confirm no critical discrepancies remain.
4. Switch routes and write ownership.
5. Run smoke tests with controlled transactions.
6. Monitor error rates, latency, business metrics, and data.
7. Expand traffic or tenants according to plan.

If the system supports zero-downtime switching, a full write freeze may not be required. Still, define rules for in-flight requests, late-arriving events, and uncommitted transactions at switch time.

## 17. Rollback Is More Than Switching the Route Back to Legacy

Rollback is simple if the new part has not written data or if new data is not yet treated as authoritative. Once the new part has accepted writes, switching routes back to legacy can lose or ignore new changes.

Before cutover, classify recovery options:

- **Technical rollback:** switch route back to legacy when the new part fails, data has not changed, or changes can be discarded.
- **Roll-forward:** fix the bug on the new system and continue once data has been written in the new model.
- **Reverse migration:** transfer post-cutover data back to legacy if safe bidirectional mapping exists.
- **Compensation:** record compensating business actions instead of restoring state by editing data directly.

A rollback plan must answer: which transactions committed in the new system, who owns them, can legacy read them, which events were emitted, and are there irreversible external side effects?

For payments, shipping, or invoicing, rollback may require refunds, shipment cancellations, or credit notes rather than merely flipping status.

## 18. Migrating Historical Data and Identifiers

Legacy and the new model may use different identifiers, status codes, or structures. Clear mappings are required:

| Legacy data | New model | What to verify |
| --- | --- | --- |
| `customer_code` | `CustomerId` | Uniqueness, normalization rules, and duplicate data |
| `order_status` | `OrderStatus` | Old status mapping, unrecognized statuses |
| `amount + currency_code` | `Money` | Precision, rounding, and currency |
| `created_date` | `occurredAt` | Timezone and timestamp meaning |
| `deleted_flag` | Lifecycle state | Distinguishing soft delete, cancellation, and archival |

Do not treat legacy data as unconditionally valid. Migration may reveal duplicate records, missing relationships, invalid values, or obsolete states.

Define:

- Cleanup rules and invalid-data handling.
- Mapping keys between old and new IDs.
- How references are retained for historical lookup.
- How records created or updated during backfill are handled.
- How post-migration reconciliation is done.
- Retention or deletion policies for old data.

Data migration needs logging and safe re-runnability. Migration scripts should be idempotent or checkpointed so retries do not create duplicate records.

## 19. Handling Unmigrated Consumers and Integrations

A capability may have moved to the new system while legacy consumers still call legacy directly. For instance, the new UI calls the new API while a nightly batch job still accesses old tables.

Inventory all consumers:

- Web/mobile clients.
- Admin tools.
- Batch jobs and schedulers.
- Reports/BI.
- External partners.
- Message producers/consumers.
- Stored procedures and triggers.
- Data exports/imports.
- Operational or support scripts.

Do not shut down old endpoints or tables just because the main flow migrated. Verify every consumer, migrate them to the new contract, or establish a clear retirement plan.

A helpful technique is tracking access logs by route, client identity, and timestamp. Before removing an old API, prove it has not been called across a representative business cycle.

## 20. Observability During Coexistence

When two implementations coexist, you must know which requests were handled where and with what outcome.

Signals to track:

- Selected route and implementation version.
- Request counts by capability, tenant, or user group.
- Error rates and latency for legacy vs. new.
- Pending event counts, sync lag, and dead letters.
- Shadow comparison results.
- Data reconciliation mismatches.
- Count of rollback or compensation transactions.
- Percentage of requests still hitting legacy endpoints.

Use correlation IDs across facades, application services, messages, and adapters to trace a workflow. Avoid logging unnecessary personal information or sensitive data.

Dashboards should clearly show traffic split per implementation and cutover alerts. If the router shifts traffic without the team knowing where requests went, operations and rollback become difficult.

## 21. Feature Flags and Routing Configuration

Feature flags can control enabling the new implementation:

~~~java
public interface MigrationRoutingPolicy {
    boolean useNewImplementation(QuoteRequest request);
}
~~~

The policy can read configuration or a flag service:

~~~text
pricing.new.enabled = true
pricing.new.tenants = tenant-12, tenant-18
pricing.new.percentage = 0
~~~

This is an illustrative configuration example. The system must define precedence rules among kill switches, allowlists, tenants, and percentages; configuration changes must be audited and applied safely.

Migration feature flags need an owner, expiration date, and removal criteria. Kept indefinitely, routing code and dual implementations become new technical debt.

## 22. Strangler with a Shared Database

Sometimes legacy and the new part share a database initially. This can reduce migration effort, though it easily creates schema coupling.

If sharing is unavoidable:

- Specify which tables or schemas belong to which owner.
- Only the owner may write master data.
- Consumers use published APIs or views/projections.
- Do not share ORM entities between old and new codebases.
- Evolve schemas via expand-and-contract.
- Monitor queries from legacy to know when splitting is possible.
- Plan to move data to separate schemas/databases when needed.

One physical database does not mean shared ownership. If both implementations update the same table without clear concurrency and migration rules, Strangler increases coupling instead of reducing it.

## 23. Strangler for Read Paths and Write Paths

Reads and writes can migrate at different times, provided data sources and consistency models are clear.

**Read path migrates first**

The new part can build a new read model or query API while writes still belong to legacy. This works well to validate the read model, performance, or user experience. The read model must be kept updated from the authoritative source.

**Write path migrates first**

The new part becomes the write owner; reads may temporarily go through legacy or projections. This is harder because new data must be reflected to consumers still on the old system. Controlled one-way sync or migrating the read path simultaneously is needed.

**Read and write migrate together**

Suitable when a capability has clean data boundaries and can cut over consistently. Prepare backfill, routing, consumers, and rollback.

Do not route reads and writes independently without understanding the consistency model. A user could write successfully in the new system yet read stale data back from legacy.

## 24. When Is Strangler Appropriate?

Strangler generally fits when:

- The legacy system must remain operational during modernization.
- Relatively independent capabilities or Bounded Contexts can be identified.
- Seams exist to place facades or routers.
- The team can migrate data and consumers incrementally.
- Risks of a single big cutover must be reduced.
- Two implementations can be maintained for a bounded period.
- Sufficient observability and operational capability exist to monitor coexistence.

Suitable examples include moving price lookup, customer management, or inventory out of a legacy ERP application one capability at a time while other parts keep running.

## 25. When Is Strangler Unsuitable or Risky?

Consider alternatives or narrow scope if:

- Business boundaries are unclear and features always change together.
- The legacy system lacks routing seams and every feature talks directly to the database.
- Shared data has multiple writers and no clear owner can be established.
- Two implementations cannot coexist due to incompatible platforms or data constraints.
- Operating two systems costs more than the benefit of gradual migration.
- A full replacement fits inside a small maintenance window with low risk.
- There is no observability, reconciliation, or rollback capability.

Strangler does not automatically fix coupling. If the team migrates package by package while still sharing databases, schemas, and mutable models, the new system will remain coupled to legacy. Invest in boundaries and ownership before scaling migration.

## 26. Common Mistakes When Applying Strangler

**Moving code before defining capabilities.** The team may relocate classes without transferring business responsibility. Slice by behavior and owner.

**Adding a facade while clients keep calling legacy directly.** The router cannot control traffic. Migrate consumers to a manageable entry point.

**Both systems writing master data.** Leads to conflicts and difficult reconciliation. Define write owners per phase.

**Dual writes without outbox or reconciliation.** One side commits while the other fails. Design synchronization and duplicate handling explicitly.

**Shadow traffic producing side effects.** May charge payments or reserve stock twice. Only use dry-run/sandbox modes for copied requests.

**Cutover without a rollback plan.** Switching routes back to legacy does not restore transactions written in the new system. Define roll-forward, reverse migration, or compensation.

**Forgetting batch jobs and secondary consumers.** The main flow works yet legacy keeps overwriting data. List every consumer.

**Keeping two implementations forever.** Feature flags and adapters become technical debt. Set retirement criteria and timelines.

**Using random traffic percentages for stateful data.** Requests for the same Aggregate may hit two places. Use stable routing keys and clear ownership.

**Skipping data reconciliation.** The system returns success responses while historical data is missing or wrong. Build reconciliation and resolve mismatches.

## 27. Step-by-Step Process for a Strangler Wave

1. **Survey the current system:** list capabilities, consumers, databases, batch jobs, integrations, and critical behaviors.
2. **Choose a slice:** prioritize a capability with value, clear seams, and ownable data scope.
3. **Define the target model:** clarify Bounded Context, Aggregate, language, and rules.
4. **Specify contracts:** define APIs, commands, queries, events, and errors consumers need.
5. **Create facade/router:** route clients through a configurable, observable routing point.
6. **Assign data ownership:** define authoritative write source, replicated data, and consistency.
7. **Build the new implementation:** implement behaviors, persistence adapters, and scenario tests.
8. **Migrate data:** backfill, CDC/outbox, or migration within the agreed window.
9. **Verify:** characterization, contracts, shadow runs, reconciliation, and business acceptance.
10. **Controlled cutover:** switch routes and write ownership per plan.
11. **Monitor and respond:** watch errors, latency, mismatches, legacy consumers, and rollback triggers.
12. **Retire legacy capability:** migrate remaining consumers, stop jobs, revoke write permissions, and delete old implementations when evidence suffices.
13. **Repeat:** choose the next capability and update the overall plan.

## 28. Pre-Route-Switch Checklist

- Does the capability have clear scope and a business owner?
- Have all related consumers and jobs been identified?
- Is there a facade or seam controlling every request?
- Is the new contract compatible with consumers?
- Has the new implementation passed characterization and acceptance tests?
- Has data been backfilled and reconciled?
- Is there a single clear write owner after cutover?
- Do events/change feeds have checkpoints and idempotency?
- Does shadow mode block side effects?
- Are routing keys stable for the same Aggregate/tenant?
- Are dashboards and correlation IDs available for tracing?
- Are stop, rollback, roll-forward, or compensation criteria defined?
- Is there a list of legacy consumers needing migration?
- Are retirement conditions defined for old code and schemas?

## 29. Key Principles to Remember

The Strangler Pattern modernizes a system by transferring individual business capabilities from legacy to new implementations through a controlled routing point. DDD helps pick slices using Bounded Contexts, models, and data ownership; facades and routers enable swapping implementations without forcing every consumer to know about the transition.

During coexistence, maintain one write owner per master dataset, manage backfills and change synchronization, avoid uncontrolled dual writes, verify behavior before cutover, and prepare rollback strategies suited to newly generated data. Once all consumers have migrated and no dependencies on the old implementation remain, retire the legacy capability. Migration succeeds when business responsibility and data ownership are genuinely transferred, not merely when new code is deployed.
