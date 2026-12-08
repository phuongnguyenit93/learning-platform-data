# Establishing Context Boundaries and Anti-Corruption Layers Around Legacy Systems

Migrating a legacy system using Domain-Driven Design (DDD) is not just changing frameworks, databases, or rewriting screens. The goal is to gradually split business capabilities into Bounded Contexts with clear models, language, and data ownership. During transition, the new system still has to communicate with the old system. If the legacy model leaks directly into the new domain model, the team carries old names, states, data structures, and limitations into the new architecture.

An Anti-Corruption Layer (ACL) creates a translation boundary between two models. It translates requests, responses, events, status codes, and data meanings from the legacy system into the language of the new Bounded Context; simultaneously, it translates commands from the new context into contracts that legacy can understand. An ACL helps the new model protect its own invariants and terminology while the two systems coexist.

This lesson presents how to identify boundaries to split, apply the Strangler Fig strategy, design an ACL around legacy, manage data ownership during coexistence, migrate data and traffic safely, run compatibility testing, perform cutover, and prepare rollback. The running example uses a legacy sales system currently managing orders, inventory, and payments in a monolithic application.

## 1. Why Are Boundaries Needed When Migrating Legacy?

Legacy systems often accumulate years of technical and business decisions:

- A single table or class is shared by multiple modules.
- A status field carries multiple meanings depending on the screen or workflow.
- Product codes, customer codes, or error codes are used as implicit conventions.
- Business rules are scattered across stored procedures, batch jobs, triggers, and applications.
- A change in one module can break another module due to schema coupling.
- Integrated systems understand internal data structures instead of stable contracts.

Writing a new system without recognizing these dependencies can produce a new version of the same old problems. Specifically, if the new domain model directly uses legacy DTOs, enums, tables, or terminology, the new model becomes hard to evolve independently.

### 1.1. Example: One Status with Multiple Meanings

Suppose legacy has an `ORDER_STATUS` column with these values:

| Legacy value | How legacy screens interpret it |
|---|---|
| N | Newly created order, not yet submitted |
| P | Order placement request submitted |
| A | Accepted or stock reserved, depending on the flow |
| C | Completed or closed |
| X | Cancelled or rejected |

The new Ordering context may need clearer states such as `DRAFT`, `PLACED`, `AWAITING_CONFIRMATION`, `CONFIRMED`, `FULFILLED`, `CANCELLED`, and `REJECTED`.

Do not rename the old enum and reuse it as the new enum. Investigate which events cause state transitions, what each code means in each workflow, and how to handle cases where one old code represents multiple situations. The ACL is where those verified differences are translated.

### 1.2. Legacy Is Not Necessarily a Single Application

A "legacy system" can consist of a monolithic application, database, batch jobs, exchange files, job schedulers, reports, and external consumers. Before replacing a capability, know who reads and writes data, who depends on current behavior, and which processes will be affected.

## 2. Identify Bounded Contexts Before Choosing a Migration Approach

Do not start with the question "Which service should we split first?", but rather "Which business capability needs its own model and ownership?". A Bounded Context defines the scope within which a model and Ubiquitous Language have consistent meaning.

For the illustrative sales system, candidate contexts might be explored:

| Candidate context | Business responsibility | Authoritative data |
|---|---|---|
| Ordering | Placing, confirming, cancelling orders | Orders and order lifecycle |
| Inventory | Managing stock and reservations | Quantities, reservations |
| Payment | Authorization, capture, refund | Payment transactions |
| Catalog | Product information and list prices | Product catalog |
| Shipping | Creating shipments and tracking delivery | Shipments and delivery status |

These are candidate boundaries that must be validated against domain experts and real flows. A module in legacy does not automatically correspond to a Bounded Context. Conversely, a new Bounded Context may gradually replace part of logic spread across multiple old modules.

### 2.1. Find Boundaries from Rules and Ownership

For each capability, determine:

1. Who is accountable for the business outcome?
2. Which invariants must be protected?
3. Which data must be changed atomically together?
4. Which terms have distinct meaning within the capability?
5. Which system is currently the authoritative source?
6. Which consumers depend on current data or behavior?
7. Can ownership be transferred without migrating the entire system?

For example, Ordering can reference `Sku` and `CustomerId`, but should not own inventory quantities or payment status. When splitting out Inventory, the new context must own the decision to reserve stock. Ordering only sends commands and handles results according to contract.

### 2.2. Use a Context Map to Visualize Relationships

A Context Map describes how Bounded Contexts connect. During migration, a new context is often downstream of legacy until it owns its own data and rules.

~~~mermaid
flowchart LR
    L[Legacy Sales System] -->|Legacy order API / tables| A[ACL]
    A --> O[New Ordering Context]
    O -->|Reserve command| I[New Inventory Context]
    I -->|Inventory events| O
    O -->|Payment request| P[Payment Context]
    P -->|Payment result| O
    O -->|Published order event| R[Reporting / Other Consumers]
~~~

The diagram should clearly show data direction and ownership. If legacy is still upstream for a piece of data, the new context should not arbitrarily update the source table directly. Once the new context becomes the owner, old consumers must be migrated to contracts provided by the new context or via a compatibility adapter.

## 3. The Strangler Fig Strategy

Strangler Fig is a strategy for replacing a system piece by piece. A routing layer or façade receives requests and routes each capability to the new system once that part is ready. Unmigrated functions continue running on legacy.

Instead of running a huge rewrite project and switching all traffic at once, the team picks a well-scoped business slice, builds the new context, verifies it, shifts traffic, and repeats.

~~~mermaid
flowchart TD
    C[Clients / Channels] --> R[Routing Facade]
    R -->|Unmigrated capability| L[Legacy System]
    R -->|Migrated capability| N[New Bounded Context]
    N --> A[ACL / Legacy Adapter]
    A --> L
    N --> D[(New Context Data)]
~~~

In early stages, the new context may still call legacy through an ACL to fetch data or execute certain actions. Over time, behaviors and ownership shift to the new context. When no dependent consumers remain, the corresponding legacy part can be retired.

### 3.1. Choosing the First Slice

A suitable slice usually:

- Has visible business value.
- Has relatively clear boundaries and consumers.
- Can be deployed independently or isolated behind an adapter.
- Has sufficiently understood data and rules to test.
- Has a plan for traffic shifting and recovery.
- Does not force simultaneous changes to too many other capabilities.

For example, moving order history lookup to a new read model may carry less risk than simultaneously migrating ordering, inventory, payment, and shipping. However, if the new read model relies on unreliable data or lacks stable access, that slice may not be a good choice.

### 3.2. Do Not Equate Strangler with a Simple Proxy

A routing façade is only one part. Real migration also requires:

- Defining which capability belongs to legacy and which belongs to the new context.
- An ACL to translate models and contracts.
- Clear data ownership.
- Synchronization and reconciliation mechanisms.
- Testing old and new behaviors.
- Plans for consumer migration, cutover, and retirement.

If you only add a proxy while all new services still query legacy tables directly, old dependencies have not been untangled.

## 4. How Does an ACL Protect the New Model?

An Anti-Corruption Layer is a translation and isolation layer between two models. It translates data and actions from legacy language into the new context's language while hiding details of communicating with the old system.

An ACL may consist of:

- **Legacy Gateway/Port:** internal interface describing capabilities needed from legacy.
- **Adapter:** implements HTTP, SOAP, file, message, or database view communication.
- **Translator/Mapper:** converts structures, codes, units, and states.
- **Policy:** decides how to handle missing values, unknown codes, or conflicting data.
- **Error Translator:** converts technical or legacy errors into meaningful outcomes in the new context.
- **Anti-corruption façade:** provides a stable entry/exit point for the domain/application layer.

An ACL does not merely rename fields. It must preserve business meaning, detect data that cannot be safely translated, and prevent legacy models from infiltrating the new domain model.

### 4.1. ACL on the Outbound Call to Legacy

When the new context needs to fetch data from legacy:

1. The Application Layer calls a port named in the new language.
2. The Adapter invokes an allowed legacy API or query.
3. The Translator converts the legacy payload into internal Value Objects or DTOs.
4. The Domain/Application Layer receives interpreted data.

For example, Ordering needs a product snapshot at order placement time. It calls `LegacyCatalogPort`, not receiving `LegacyProductRow` directly.

### 4.2. ACL on the Command-Sending Side

When the new context needs to ask legacy to perform an action:

1. The Application Layer creates a command in internal language.
2. The ACL determines the corresponding operation in legacy.
3. The Adapter translates the command into legacy request, status codes, and format.
4. The ACL translates responses/errors back into internal outcomes.

For example, `CancelOrder` in Ordering might map to SOAP operation `UpdateSalesDoc` with code `X`. This mapping must be verified from actual behavior, not guessed solely from code names.

### 4.3. The ACL Should Not Become a Second Domain Model

The ACL needs enough logic to translate and protect the boundary. It should not take over owning all ordering, pricing, or inventory rules. Ordering rules belong to Ordering; legacy communication and mapping rules belong to the ACL/adapter.

If the ACL accumulates more and more business conditions, determine whether each is:

- A rule that truly belongs to the new context but was placed in the wrong layer.
- A rule that only exists for legacy compatibility.
- A rule that is not yet understood and requires further discussion with experts.

## 5. Design Ports and Translators in the New Context's Language

For example, Ordering needs a product snapshot at order placement time:

~~~java
public interface ProductCatalog {
    Optional<ProductSnapshot> findForOrdering(Sku sku);
}

public record ProductSnapshot(
    Sku sku,
    ProductName name,
    Money unitPrice
) {}
~~~

The interface does not mention table `PRD_MST`, flag `ACTIVE_FLG`, or SOAP data types. Those are details of the legacy adapter.

The adapter may receive a legacy response:

~~~java
public record LegacyProductResponse(
    String productCode,
    String productName,
    String priceText,
    String currency,
    String activeFlag
) {}
~~~

The translator converts the response:

~~~java
public final class LegacyProductTranslator {
    public ProductSnapshot toProductSnapshot(LegacyProductResponse source) {
        if (!"Y".equals(source.activeFlag())) {
            throw new ProductNotAvailable(source.productCode());
        }

        Sku sku = new Sku(source.productCode());
        ProductName name = new ProductName(source.productName());
        Currency currency = Currency.getInstance(source.currency());
        Money price = new Money(
            new BigDecimal(source.priceText()),
            currency
        );

        return new ProductSnapshot(sku, name, price);
    }
}
~~~

This is a simplified example. In a real application, the translator must handle missing fields, number formatting, unsupported currency codes, whitespace, malformed data, and payload versions. Do not replace invalid values with 0 or default prices if that could distort ordering decisions.

### 5.1. Status Mapping Must Be Semantic

Example mapping table:

| Legacy code | Verified meaning | Ordering status |
|---|---|---|
| N | Draft, not submitted | `DRAFT` |
| P | Order request submitted | `PLACED` |
| A | Accepted and eligible to proceed | `CONFIRMED` |
| C | Fulfillment completed | `FULFILLED` |
| X | Cancelled on request | `CANCELLED` |

If code `A` in some flows means only stock reservation, you cannot map all occurrences to `CONFIRMED`. You may need to call another API, read event history, or return `UNKNOWN_LEGACY_STATE` for investigation. Mapping must be based on semantics, not name similarity.

### 5.2. Handling Unknown Codes

When legacy adds a new code, the translator may encounter an unsupported value. Three common approaches to consider:

- Reject and route to an observable error-handling flow.
- Map to an internal `UNKNOWN` state if the use case can proceed safely.
- Quarantine the record and require investigation before allowing actions.

Do not default every unfamiliar code to a success state or silently ignore it. For financial, inventory, or access-control decisions, unknown states usually need to fail closed.

### 5.3. Translating Errors

Legacy errors must be translated according to meaning:

| Legacy/transport error | Interpretation in new context |
|---|---|
| HTTP 404 or "not exists" code | Object not found if the contract confirms that meaning |
| HTTP 409 or "already processed" code | Conflict or request already processed; query the outcome |
| HTTP 429 / rate limit | Temporary limit; eligible for retry per policy |
| Timeout | Outcome undetermined; do not conclude the operation failed |
| Business code "insufficient stock" | `InsufficientStock` if Inventory/legacy confirms meaning |
| Payload schema mismatch | Integration contract error; log and quarantine |

Do not turn every error into `NotFound` or `BusinessRejected`. A timeout may occur after legacy has already committed; an idempotency key or status-lookup API is needed to determine state.

## 6. Define Data Ownership During Coexistence

This is often the hardest part of migration. When both systems run together, you must know which system holds official write authority for each type of data and behavior.

A transitional ownership table might look like:

| Capability / data | Pre-migration | Transition phase | Post-migration |
|---|---|---|---|
| New orders | Legacy | New Ordering for enabled slices | New Ordering |
| Historical orders | Legacy | Legacy as historical source, new copy for queries | Historical store or Ordering per policy |
| Inventory | Legacy | New Inventory or legacy, only one authoritative writer | New Inventory |
| Payment | Provider/legacy | Current payment owner | Payment context/provider contract |
| Reporting | Legacy database | Consolidated read model with checkpoints | Read model from new source |

Ownership can vary by capability, tenant, region, order type, or time window. Record the exact scope and transfer point, not just system names.

### 6.1. One Authoritative Writer per Data Set

In every phase, establish a single authoritative writer for each invariant/data set. If both legacy and the new context can independently update the same order, the system risks:

- Lost updates.
- Two conflicting states.
- Events emitted twice.
- Ambiguity over which data is true.
- Inability to know where rollback should restore from.

Read replicas can exist in multiple places, but a read copy does not grant write authority. When transferring ownership, establish a clear cutover point and mechanisms preventing the old writer from continuing to accept changes.

### 6.2. Avoid Direct Dual Writes

Dual write means one request writes to two independent systems. For example, the application saves an order to the new database and then calls the legacy API to save a copy. If the first write succeeds and the second fails, the systems diverge. If retried without idempotency, duplicate records may be created.

Instead of ad-hoc dual writes, pick one authoritative source and synchronize replicas via outbox, CDC, or a recoverable event-publishing mechanism. If two writes in a single use case are unavoidable, design explicit state workflows, retries, reconciliation, and compensation.

## 7. Data Migration Phases

Data migration is not just copying tables. It requires transforming structure, semantics, identity, history, and relationships so the new context can protect its invariants.

A process typically includes:

1. **Data inventory:** identify tables, views, files, batches, triggers, consumers, and owners.
2. **Profiling:** measure nulls, duplicates, unknown codes, malformed data, and orphaned relations.
3. **Mapping:** define source-to-target in the language of the new context.
4. **Bulk load:** migrate historical data in checkpointed batches.
5. **CDC or incremental sync:** capture changes occurring during bulk load.
6. **Validation/reconciliation:** compare counts, totals, states, and relationships.
7. **Cutover:** switch writers/readers at an established watermark.
8. **Retain/retire:** keep legacy read-only for the required retention period, then retire gradually.

### 7.1. Data Profiling Before Writing Migration Code

Example initial checks:

~~~sql
-- Existing legacy statuses
SELECT ORDER_STATUS, COUNT(*)
FROM LEGACY_ORDER
GROUP BY ORDER_STATUS;

-- Records missing customer code
SELECT COUNT(*)
FROM LEGACY_ORDER
WHERE CUSTOMER_CODE IS NULL;

-- Duplicate order numbers
SELECT ORDER_NO, COUNT(*)
FROM LEGACY_ORDER
GROUP BY ORDER_NO
HAVING COUNT(*) > 1;
~~~

These queries are illustrative only. Adjust them to your actual schema and permissions. The goal is understanding data quality and spotting cases that cannot be mapped automatically.

### 7.2. Mapping Must Preserve Provenance

When migrating identities, store a mapping from old ID to new ID:

| Legacy ID | New ID | Migration batch | Status |
|---|---|---|---|
| SO-001 | ORD-1001 | batch-2026-01 | Verified |
| SO-002 | ORD-1002 | batch-2026-01 | Verified |

The mapping supports traceability, handling legacy callbacks, reconciliation, and error investigation. Do not derive new IDs by slicing old ID strings unless identity rules guarantee that works.

### 7.3. Combining Bulk Load with CDC

When the old system continues receiving writes, a plain bulk load becomes stale immediately upon completion. A common approach:

1. Select a watermark or log position `L0`.
2. Start reading changes from `L0`.
3. Bulk load baseline data.
4. Apply changes after `L0` in the order/sequence provided by CDC.
5. Monitor lag until caught up.
6. Reconcile and switch write authority at a confirmed watermark.

CDC depends on database capabilities and transaction log capture. Understand semantics for deletes, updates, transaction ordering, schema changes, and retention. Not every CDC platform offers the same guarantees.

### 7.4. Idempotency and Checkpoints

Migration jobs must be safe to re-run after failures without creating duplicates or corrupting state. Use:

- Stable source keys or ID mappings.
- Unique constraints on the target.
- Checkpoints/batch IDs.
- Conditional upserts.
- Versions or source sequences to ignore stale updates.
- Recording failed records for separate handling.

A repeated migration operation should produce the same result as the first run, or be detected as already processed. Do not rely solely on file line numbers read if the source can reorder data.

### 7.5. Handling Deletes and Historical Data

CDC must distinguish hard deletes from hidden or deactivated records. If the new context needs audit history, avoid hard-deleting by storing tombstones or deleted states in the new model. This decision must follow business requirements, retention rules, and data regulations.

## 8. Transfer Ownership in Small Steps

Migrating data and migrating business processing authority are related but distinct. A new context may already hold a data copy without having write authority yet. Conversely, a capability may begin accepting new commands while historical data is still read from legacy through an ACL.

An example progression:

| Phase | System handling new commands | Authoritative data source | Goal |
|---|---|---|---|
| 0. Baseline | Legacy | Legacy | Measure current behavior and errors |
| 1. Shadow read | Legacy | Legacy | Compare new query outputs against legacy |
| 2. New read model | Legacy writes; new projection reads | Legacy | Validate mapping and data |
| 3. Canary write | A traffic cohort in new context | New context for canary scope | Validate writes and bounded operations |
| 4. Expand ownership | New context by cohort | Ownership shifts per scope | Gradually expand traffic and consumers |
| 5. Retire legacy capability | New context | New context | Retire replaced legacy code/tables |

The canary scope should be defined by a stable key such as tenant, region, or customer group so the same entity is not routed randomly across two writers.

### 8.1. Shadow Traffic

Shadow traffic sends a copy of requests to the new system to compare outcomes, while only legacy responds to users and is permitted to produce side effects. Shadow requests must avoid real writes, sending emails, charging payments, or reserving stock a second time.

For commands, use an evaluate-only mode or isolated data. Never send the same payment/order command to both systems assuming you can just discard one result.

### 8.2. Dual Reads

During comparison, the application can read both legacy and the new read model, then compare normalized business fields. Define how discrepancies are handled and which source answers the user.

Comparisons should ignore technical differences such as different timestamp formats if semantics are unaffected, but must never ignore differences in status, total amounts, or identity. All normalizations must be documented clearly.

### 8.3. Canary Releases

Canary shifts a small percentage or cohort of traffic to the new context. Select monitoring metrics before expanding:

- Command success rate.
- Domain and technical error rates.
- p95/p99 latency.
- Number of retried or timed-out requests.
- Reconciliation mismatches.
- Rate of stuck workflows or failed compensations.
- Impact on upstream/downstream systems.

If metrics cross agreed thresholds, halt expansion and trigger the appropriate investigation/rollback procedure.

## 9. ACL and Integration During Coexistence

While both systems run together, the ACL often needs to support multiple directions:

- New context calls legacy APIs.
- Legacy calls the new context's façade APIs.
- Legacy emits events/files and the ACL translates them into internal events.
- New context publishes integration events following contracts legacy consumers understand.
- Data migration reads the legacy schema and writes to the target schema.

Not every flow should share the same translator. Separate them by contract and purpose so mappings are easy to test, versioned, and owned.

### 9.1. Use a Published Language When Multiple Consumers Need a Stable Contract

If the new context publishes events for multiple consumers, define a Published Language or stable integration contract. Legacy consumers receive new events through an adapter if they still require the old format.

For example, the new context emits `OrderConfirmed` with `orderId`, `confirmedAt`, and `total`. A compatibility adapter can translate it into a fixed-width file or message with code `A` for the legacy system. Do not let internal domain events depend on legacy file formats.

### 9.2. Prevent Database Schema Coupling

Avoid letting the new application query legacy tables directly by sharing schemas or ORM entities. If temporary reads are required, place a read adapter with an explicit contract, read-only permissions, and a clear removal plan.

Sharing a database during transition may be a practical constraint, yet scope must be restricted, arbitrary writes disallowed, and remaining consumers tracked. The goal is reducing coupling over time, not turning it into a permanent architecture.

## 10. Manage Schema Evolution with Expand–Migrate–Contract

When both legacy and the new context use a shared contract or database, breaking changes can bring down one side.

A safe approach is:

1. **Expand:** add new fields/APIs/events in a backward-compatible way; old consumers keep working.
2. **Migrate:** update consumers, backfill data, and transition gradually to new fields/contracts.
3. **Contract:** remove old fields or operations only after confirming no dependent consumers remain.

For example, if legacy uses `CUSTOMER_CODE` while the new context uses `customerId`, you can add the mapping field and support both during transition. After all consumers migrate, the old field is retired in a separate step.

Do not rename or drop fields in a single deployment before knowing every consumer. Measure and verify usage before contracting.

## 11. Testing Before and During Migration

Migration requires testing legacy behavior, ACL mapping, and new domain model behavior. You cannot write only unit tests for the new service and assume cutover is safe.

| Test type | Goal | Example |
|---|---|---|
| Characterization test | Capture actual legacy behavior | For the same input, which status/amount does legacy return |
| Golden master test | Store and compare known outputs for a fixed input set | Legacy report output or old calculations |
| ACL mapping test | Verify bidirectional translation | Legacy `A` becomes `CONFIRMED` under the right conditions |
| Contract test | Ensure APIs/events/files do not break consumers | Required fields, schema version, error codes |
| Domain unit test | Verify rules of the new context | Empty order cannot be confirmed |
| Integration test | Verify database, transactions, outbox, CDC | Append event and checkpoint atomically |
| Migration validation | Compare source-target data | Order counts, totals, states, relationships |
| Shadow comparison | Compare new and old results on identical inputs | Price, status, shipping fee |
| End-to-end test | Verify journeys through routing and connected systems | Place order from API to final state |

### 11.1. Characterization Tests for Legacy

When old docs are missing or behavior is unclear, write tests recording observed behavior. These tests detect unintended changes while swapping adapters or refactoring legacy.

Characterization tests do not assert that current behavior is business-correct. They record "what the system currently does". Experts then decide which behaviors to preserve and which are bugs to fix in the new context.

### 11.2. Golden Master and Sensitive Data

Golden master helps with complex outputs, but personal data, payment info, and secrets must be masked or replaced. Comparison datasets must be version-controlled with clear provenance.

### 11.3. Test Mapping Unknown Values

Do not test only known legacy codes. Test:

- Newly added unsupported status codes.
- Null fields or empty strings.
- Malformed monetary values or unknown currencies.
- Dates with wrong timezone/format.
- Duplicate or non-existent IDs.
- Responses missing required fields.
- Timeouts after sending commands.

Tests must confirm the system handles these safely and observably, without inventing default business data.

## 12. Cutover: Shifting Traffic and Write Authority

Cutover is the moment a capability moves from legacy to the new context. Prepare in advance, rehearse, and establish clear stop conditions.

A cutover checklist may include:

1. Confirm application versions and ACL are deployed.
2. Verify backup/restore and source data traceability.
3. Confirm bulk load and CDC have caught up to the watermark.
4. Run final reconciliation and resolve outstanding discrepancies.
5. Confirm consumers, batches, and integrations are routed properly.
6. Stop or lock the old writer for the migrated scope.
7. Drain in-flight messages and record the final watermark.
8. Switch routing to the new context.
9. Check health, latency, error rates, and newly written data.
10. Monitor closely during the hypercare period.

~~~mermaid
sequenceDiagram
    participant Ops as Operations
    participant Route as Routing Facade
    participant Old as Legacy
    participant New as New Context
    participant Data as Migration / CDC
    Ops->>Data: Verify final watermark and reconciliation
    Data-->>Ops: Ready
    Ops->>Old: Stop writes for migrated capability
    Old-->>Ops: Writer fenced / queues drained
    Ops->>Route: Switch capability route
    Route->>New: Send new commands
    New-->>Route: New context response
    Ops->>New: Verify health and business invariants
~~~

### 12.1. Fencing the Old Writer

Changing routing at the API gateway is not enough if batch jobs, admin tools, or other integrations still write to legacy. Fencing is required: revoke write permissions, disable jobs, rotate credentials, or use version/lease mechanisms so the old writer cannot keep updating migrated data.

Fencing must be verified. If a legacy batch runs after cutover and writes old states, the new context can be overwritten or reconciliation becomes complicated.

### 12.2. Migrate by Cohort

Cutover can happen by tenant, region, order type, or customer segment. Cohorts must be stable with clear identity. An entity should never be routed to two different writers across requests.

### 12.3. Hypercare

After cutover, monitor an intensive stabilization period:

- Mapping errors and unknown status codes.
- Data discrepancies and unmigrated record counts.
- Message backlogs, retries, and dead letters.
- Workflows pending too long.
- Errors from legacy consumers.
- Performance and database load.
- Feedback from operations and users.

Only end hypercare once metrics stabilize and critical discrepancies are resolved.

## 13. Rollback and Forward Recovery

Rollback is not always "switch the route back to legacy". Once the new context has accepted commands and written new data, legacy may not know about those changes. Reverting without reverse synchronization can lose transactions or create invalid states.

Before cutover, classify recovery capabilities:

| Situation | Potentially appropriate recovery |
|---|---|
| No writes in new context yet | Route can switch back to legacy if data is unchanged |
| New context only serves reads | Switch read route back to legacy or old read model |
| New context accepted writes with reliable reverse sync | Reverse-sync up to watermark before re-routing |
| New context executed external side effects | Reconcile and execute business compensation/forward recovery |
| Two systems hold data that cannot auto-merge | Pause cohort, lock writes, and resolve manually with audit |

### 13.1. Define Rollback Triggers Upfront

Example triggers:

- Command failure rate exceeds threshold over a time window.
- Total amount or status discrepancy exceeds allowable tolerance.
- Message backlog grows continuously.
- Critical invariants fail protection.
- Data errors unrecoverable via retry.

Thresholds must align with SLAs, risks, and operational capacity. Do not wait for a major incident to agree on who has authority to halt cutover.

### 13.2. Reverse Sync Is Not Simply Copying Tables Backward

Schemas and semantics of the two systems may differ. Reverse syncing requires reverse translators, ID mappings, version handling, and conflict rules. A new state may have no corresponding representation in legacy.

If it cannot be represented safely, use forward recovery: fix the bug in the new context, issue compensating commands, or complete the workflow via another business action. Do not force a new state into an approximate legacy code.

### 13.3. Rollback Differs from Compensation

Rollback restores an uncommitted change within a transaction or reverts a deployed version. Compensation is a new business action designed to offset an already committed effect, such as releasing reserved stock or issuing a refund. A cutover plan may need both, but they do not replace each other.

## 14. Reconciliation and Observing Drift

During coexistence, the system must detect drift between source and copy. Reconciliation should not arbitrarily overwrite another context's data; it should request the owner to act via contract.

Reconciliation checks may include:

- Record counts by cohort and status.
- Monetary totals by currency, date, or order group.
- Line-item counts and total quantities.
- Source–target ID mappings.
- Emitted/processed event counts.
- CDC checkpoints and lag.
- Untranslatable records or unknown states.

For example, comparing monetary totals must group by currency. Summing VND and USD into a single total is meaningless without conversion rules and locked exchange rates.

### 14.1. Use Correlation IDs and Migration Batch IDs

Each migrated request or record should carry metadata for traceability:

- `correlationId`: groups operations of the same use case.
- `legacyId` and `newId`: links old/new identities.
- `migrationBatchId`: identifies the migration run.
- `sourceVersion` or log position: identifies source data version.
- `eventId` and `causationId`: traces events and causes.

Do not write sensitive payloads to logs merely for reconciliation convenience. Controlled identifiers and aggregate figures can be logged instead.

### 14.2. Operational Dashboards

Useful metrics:

- Request counts routed through legacy vs. new context.
- ACL error rates by operation and error code.
- Records awaiting mapping or quarantined.
- CDC lag and age of unprocessed events.
- Reconciliation discrepancies by cohort.
- Retry, dead-letter, and unknown-state rates.
- Legacy writers still active after fencing.

Dashboards must pinpoint which capability and cohort have issues so the team stops only the affected scope rather than shutting down the whole system.

## 15. Protecting the New Domain Model Throughout Migration

A new context is only truly independent when it can express and protect its rules without directly depending on how legacy stores data.

Principles:

1. The domain model uses terminology of the new Bounded Context.
2. Do not bring legacy DTOs, enums, or ORM entities into Aggregates.
3. Communicate with legacy via ports and ACLs.
4. Mappings preserve semantics, not just data types.
5. Invariants are checked at the owning Aggregate/Policy.
6. Legacy data is treated as external input; validate and handle unknowns.
7. Do not share unrestricted database write permissions across two contexts.
8. Integration contracts are versioned and tested.
9. Temporary migration rules have owners and retirement dates.

### 15.1. An ACL Is a Boundary That Can Be Removed or Kept

When a legacy capability is retired, adapters used solely to talk to legacy can be deleted. However, if the new context still integrates with an external system that has a different model, a similar ACL remains valuable long-term.

Do not delete an ACL simply because migration off the monolith finished. Ask whether any external system still has a model that must be translated and isolated.

### 15.2. Avoid Letting Migration Code Become Permanent Domain Code

Temporary mappings, legacy fallbacks, dual reads, and feature flags may be necessary during transition. Document their purpose, removal conditions, and accountable owner. Otherwise, migration branches persist forever, coupling the new domain model to migration history.

## 16. Common Pitfalls

- **Big-bang rewrite:** replacing the whole system at once, accumulating risk and delaying real feedback.
- **Splitting services by old modules:** copying technical boundaries instead of discovering business boundaries.
- **No Context Map:** unclear who is upstream, downstream, and data owner.
- **Pulling legacy schemas into the new domain model:** old terms and structures continue dominating the new model.
- **ACL merely renaming fields:** ignoring semantic, state, and error differences.
- **Not handling unknown codes:** new data from legacy gets mismapped or silently accepted.
- **Two systems writing the same data:** causing lost updates, conflicts, and unclear source of truth.
- **Dual writes without recovery:** one write succeeds while the other fails.
- **One-off data copy then cutover:** changes occurring during copying are missed.
- **No checkpoints/idempotency:** re-running jobs creates duplicates or skips records.
- **Comparing only record counts:** failing to catch incorrect totals, states, or relationships.
- **Shadow traffic causing side effects:** submitting payments/orders twice.
- **Only flipping routes on rollback:** ignoring writes that already occurred in the new system.
- **Not fencing old writers:** batches or admin tools keep writing after cutover.
- **Keeping feature flags and fallbacks forever:** increasing code branches and obscuring authority.
- **Retiring legacy too early:** consumers, reports, or jobs still depend on it.
- **No cutover rehearsals:** the plan exists only on paper and remains unproven.

## 17. Process for Implementing a Migration Slice

The following sequence can be applied to each capability:

1. **Survey legacy:** identify behaviors, schemas, consumers, batches, side effects, and risks.
2. **Clarify domain:** meet with experts, align terminology and invariants.
3. **Define Bounded Context:** choose scope and new data ownership.
4. **Build Context Map:** identify upstream/downstream and contracts needing translation.
5. **Design ACL:** define ports, adapters, translators, error mapping, and unknown handling.
6. **Write characterization tests:** capture legacy behaviors to understand or preserve.
7. **Build new context:** domain model, repositories, application use cases, and tests.
8. **Prepare data:** profiling, ID mapping, bulk load, CDC, and reconciliation.
9. **Run shadow/dual reads:** compare results without duplicating side effects.
10. **Canary and transfer ownership:** route a small cohort, fence old writers, and gradually expand scope.
11. **Cutover/hypercare:** check watermarks, health, invariants, and operational metrics.
12. **Retire:** remove legacy routes, adapters, batches, permissions, and schemas once no consumers remain.
13. **Review:** update Context Map, ownership docs, and lessons learned for the next slice.

~~~mermaid
flowchart TD
    A[Survey legacy] --> B[Explore domain and invariants]
    B --> C[Select Bounded Context]
    C --> D[Design ACL and contracts]
    D --> E[Characterization + domain tests]
    E --> F[Bulk load + CDC]
    F --> G[Shadow / dual reads]
    G --> H[Canary with clear ownership]
    H --> I{Metrics and reconciliation pass?}
    I -->|No| J[Stop / recover / investigate]
    J --> G
    I -->|Yes| K[Expand cutover]
    K --> L[Hypercare]
    L --> M[Retire legacy capability]
~~~

## 18. Pre-Cutover Checklist

- [ ] Capability and Bounded Context defined by business rules.
- [ ] Ubiquitous Language and invariants confirmed by experts.
- [ ] Context Map clearly shows integration relationships.
- [ ] ACL has ports, adapters, and translators matching contracts.
- [ ] Status, error code, unit, and currency mappings verified.
- [ ] Unknown codes and invalid payloads handled safely.
- [ ] Single authoritative writer exists per data set in each cohort.
- [ ] No arbitrary dual writes remain.
- [ ] Bulk load, CDC, checkpoints, and idempotency rehearsed.
- [ ] Reconciliation checks counts, monetary totals, states, and relationships.
- [ ] Shadow traffic causes no duplicate side effects.
- [ ] Legacy consumers, batches, admin tools, and integrations inventoried.
- [ ] Fencing prevents old writers from continuing to write after cutover.
- [ ] Routing and feature flags switchable by cohort.
- [ ] Rollback triggers and decision authority defined.
- [ ] Reverse sync or forward recovery planned for new writes.
- [ ] Backup/restore, monitoring, alerts, and hypercare ready.
- [ ] Legacy retirement conditions defined with accountable owners.

## 19. Self-Check Questions

1. Why must DDD migration define Bounded Contexts instead of splitting services along legacy modules?
2. How does Strangler Fig reduce risk when replacing a system piece by piece?
3. Which types of legacy coupling does an ACL protect the new domain model from?
4. How does a Translator differ from a simple mapper?
5. How do you handle a legacy status code that has multiple meanings depending on workflow?
6. Why does each data set need a single authoritative writer during transition?
7. What failure states can dual writes cause?
8. How does combining bulk load with CDC solve the problem of changes occurring during migration?
9. Why do migration jobs need checkpoints, idempotency, and ID mappings?
10. How does shadow traffic differ from canary writes?
11. How does Expand–Migrate–Contract preserve compatibility?
12. What must be verified before cutover?
13. Why is rollback after the new system accepts writes not simply switching the route?
14. When are forward recovery or compensation needed?
15. When can the ACL and legacy capability be retired?

## Conclusion

Migrating a legacy system with DDD is a process of gradually transferring business and data ownership into Bounded Contexts with clear models. Strangler Fig enables capability-by-capability replacement; ACLs translate terms, states, data, and errors to protect the new model while both systems coexist. Ownership, data migration, CDC, idempotency, reconciliation, and cutover must be designed as integral parts of the change, not an afterthought once coding is done.

Start from business boundaries and a verifiable slice. Keep a single authoritative writer per data set, translate contracts via ACL, measure drift, and prepare recovery paths before expanding traffic. Only when a new capability owns its rules, data, and consumers can the corresponding legacy part truly be retired safely.
