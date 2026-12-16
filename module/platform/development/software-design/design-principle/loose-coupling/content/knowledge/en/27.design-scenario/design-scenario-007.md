# Changing a Schema When Multiple Parties Share the Data Type

A shared data type can help multiple components exchange information consistently. However, when many consumers depend on one schema, a seemingly small change can ripple across APIs, applications, background jobs, reports, event consumers, and partner systems. Renaming a field, changing a data type, or turning a flat value into a nested structure can prevent some consumers from compiling, cause others to misread data, and cause others still to fail only at runtime.

This scenario focuses on changing the schema of `CustomerProfile` currently used by multiple parties. The team needs to migrate a string address field into a multi-part `PostalAddress` structure. The goal is to evolve the schema while keeping existing consumers running during the transition period, then remove the legacy contract once there is evidence no one uses it anymore.

This is a loose coupling problem at the data boundary. You cannot simply edit a data type in a library and demand every consumer update simultaneously if they have different release schedules, owners, or deployment capabilities. You need to understand who owns the data, who consumes the contract, what compatibility level must be preserved, how to migrate, and how to observe the transition.

After this lesson, you will be able to:

- Map consumers and dependencies when a schema is shared.
- Distinguish changes to source types, API schemas, event schemas, and database schemas.
- Evaluate backward/forward compatibility of a change.
- Choose between additive changes, expand-contract, or versioned contracts.
- Plan a multi-phase rollout across producers and consumers.
- Use contract tests, telemetry, and migration checks to verify safety.
- Identify owners, rollback boundaries, and removal criteria for the legacy schema.

## 1. Scenario: CustomerProfile shared by multiple parties

An e-commerce platform has a `CustomerProfile` data type. Initially, it was designed simply:

```java
public record CustomerProfile(
    String customerId,
    String displayName,
    String address,
    String email
) {}
```

`address` is a free-form string, such as `"12 Nguyen Hue, Ben Nghe, District 1, HCMC"`. Early on, this format met display needs. Later, the product needs to support:

- Country-specific address normalization.
- Separating postal code, province/city, and street lines.
- Zone-based shipping fee calculation.
- Issuing invoices with separate address components.
- Integrating with shipping partners that require explicit address structures.

The team proposes replacing `address: String` with `postalAddress: PostalAddress`:

```java
public record PostalAddress(
    String line1,
    String line2,
    String locality,
    String administrativeArea,
    String postalCode,
    String countryCode
) {}

public record CustomerProfile(
    String customerId,
    String displayName,
    PostalAddress postalAddress,
    String email
) {}
```

This change makes sense from a data-modeling standpoint, yet it can break consumers reading `address` as a string. Before modifying anything, the team needs to know where the schema exists and which parts each consumer relies on.

## 2. Map the parties using the schema

In this scenario, `CustomerProfile` is used by multiple components:

| Consumer/producer | Usage | Assumed owner | Update capability |
|---|---|---|---|
| Customer API | Returns profile for web/mobile | Customer team | Releases independently per app |
| Checkout | Displays and confirms shipping address | Commerce team | Releases frequently |
| Billing | Prints address on invoices | Finance team | Follows its own release schedule |
| Shipping adapter | Maps address to carrier API | Logistics team | Depends on partner schedule |
| Analytics pipeline | Reads events for delivery region analysis | Data team | Continuous jobs and consumers |
| Support console | Looks up customer addresses | Support tools team | Has its own deployment window |
| Partner integration | Receives profile payloads via API | External partner | Cannot be forced to update immediately |

This illustrates multiple consumers with differing ownership and deployment cadences. Deploying a breaking change simultaneously can bring down one or more parties.

### Analysis task

Build an actual consumer inventory before altering the schema. For each consumer, document:

- Does it receive data via library, HTTP API, event, database view, or file export?
- Which fields does it read, and what decisions depend on them?
- Does it store a copy or transform the schema?
- Who owns the code and deployment schedule?
- Are there consumers outside the organization?
- Can you observe which version/schema the consumer is currently using?

Do not assume every consumer reads every field. Some only display the address, others split the string on commas, while the shipping adapter may need the country code. These differences dictate how the migration can proceed.

## 3. Distinguish four schema layers

The term "shared schema" can refer to several distinct things. Identify the exact layer being changed because each layer has different compatibility mechanics.

| Layer | Example | Affected consumers |
|---|---|---|
| Source type/shared library | Java record `CustomerProfile` in a shared artifact | Modules compiling against that artifact |
| API schema | JSON response of `GET /customers/{id}` | Web/mobile apps, partners, and API callers |
| Event/message schema | `CustomerProfileUpdated` on broker | Event consumers, data pipelines, background jobs |
| Database schema | `customer_address` table or address columns | Repositories, queries, reports, ETL, migrations |

A single change can span multiple layers. For example, changing a field in a Java record can alter the JSON serializer, event payload, and database persistence. Never conclude "it is compatible" just because code compiles; inspect every published contract.

In the remainder of this lesson, we use `CustomerProfile` as the general concept and specify whenever we mean the source type, API/event payload, or database.

## 4. Why can changing a field directly cause ripple effects?

Suppose the producer immediately swaps:

```java
// Before
String address;

// After
PostalAddress postalAddress;
```

Possible impacts:

- Java consumers fail to compile when calling `profile.address()`.
- JSON clients cannot find the `address` key.
- Legacy consumers receive `null` or defaults because the serializer only emits `postalAddress`.
- Analytics SQL keeps querying `address` and yields empty results.
- Consumers with strict parsers reject the unknown new field.
- Replaying historical events uses the old schema while new consumers expect only the new schema.
- A database migration drops the old column before background jobs finish migrating.
- External partners cannot upgrade on schedule yet receive the new payload.

The coupling point is not just a single Java class. It lies in a data contract shared across multiple boundaries and deployment timelines.

## 5. Determine required compatibility levels

Before choosing a migration strategy, answer these questions:

1. Must old consumers keep working with the new producer?
2. Must the old producer keep serving new consumers during rollout?
3. Must historical events or records remain readable?
4. Do external consumers have upgrade windows or API SLA commitments?
5. Can producer and consumers deploy simultaneously, or must they roll out independently?
6. Might the producer need to roll back after some consumers have already switched?

Common compatibility terms:

- **Backward compatibility:** new consumers can still read data produced by old producers.
- **Forward compatibility:** old consumers can process data produced by new producers, typically by ignoring unknown fields or relying on clear defaults.
- **Full compatibility:** satisfies both directions within a defined scope.
- **Breaking change:** one or more valid consumers can no longer operate without modification.

These terms must be anchored to concrete formats and contracts. A JSON parser may ignore unknown fields, whereas a generated client or schema validator may reject them. An additive change may be safe for one consumer yet break another if the new field is required or shifts semantics.

## 6. Evaluate compatibility of each change type

| Change | Common risk | Questions to verify |
|---|---|---|
| Add optional field | Strict-schema consumers may reject unknown fields | Does the parser ignore unknown fields? |
| Add required field | Old consumers do not supply a value | Is there a default or an optional transition phase? |
| Remove field | Old consumers still read that field | Is there telemetry proving zero remaining usage? |
| Rename field | Old consumers cannot find the old name | Can we alias or dual-publish? |
| Change `String` to object | Legacy parsers and code are incompatible | Can the new field be added alongside the old one? |
| Change field meaning while keeping name | Consumers keep running but misinterpret data | Did semantics change, requiring a new version? |
| Narrow enum values | Consumers do not recognize new/omitted values | Is there unknown/default handling? |
| Change null to empty/default | Business logic may shift | Do absence and emptiness carry different meanings? |

Semantic changes are often more dangerous than syntactic ones. For example, `address` remains a string, yet previously held shipping address and now holds billing address. Every consumer parses cleanly yet acts on the wrong data.

## 7. Choose a strategy: additive, expand-contract, or versioning

No single strategy fits all changes. Choose based on breaking severity, rollout capability, and consumer count.

| Strategy | When appropriate | Key considerations |
|---|---|---|
| Additive change | Adding optional fields or new capabilities | New field needs clear semantics/default; old consumers must handle unknown fields |
| Expand-contract | Replacing fields/schemas while needing a transition window | Serve old and new side by side, migrate consumers, remove only after verification |
| Versioned contract | Breaking changes or major semantic shifts | Manage versions, support windows, and consumer migration |
| Consumer-specific model | Multiple consumers have distinct data needs | Map at boundaries; avoid a bloated shared DTO |

For changing `address` to `postalAddress`, expand-contract is typically appropriate when consumers cannot update together. If new semantics diverge deeply or a public API has long-term guarantees, a versioned contract may be necessary.

## 8. Expand-contract plan for CustomerProfile

A safe transition plan can be divided into phases.

### Phase 1 — Expand schema

Add `postalAddress` as a new field while continuing to supply the old `address`. Do not remove or change the meaning of the old field in this phase.

```json
{
  "customerId": "cus-204",
  "displayName": "Nguyen An",
  "address": "12 Nguyen Hue, Ben Nghe, District 1, HCMC",
  "postalAddress": {
    "line1": "12 Nguyen Hue",
    "line2": null,
    "locality": "Ho Chi Minh City",
    "administrativeArea": "Ho Chi Minh City",
    "postalCode": "700000",
    "countryCode": "VN"
  },
  "email": "an@example.test"
}
```

The producer generates both representations from a single canonical data source. Avoid letting both fields be edited independently because they can diverge.

### Phase 2 — Migrate consumers

Updated consumers read `postalAddress` when present and fall back to `address` during the transition. Consumers deploy in an agreed order; each owner verifies tests and telemetry.

### Phase 3 — Switch producer and observe usage

The producer prioritizes writing/serving the new structure. Track which consumers still read the old field, including batch jobs, exports, and partners. Do not rely on code search returning zero hits, as some consumers may reside in other repositories or query via SQL.

### Phase 4 — Contract

Only after no valid consumers depend on `address`, remove the old field from the API/source type or the old column from the database. Update the schema registry, documentation, and contract tests.

```mermaid
flowchart LR
    A[1. Expand: old + new] --> B[2. Consumers migrate]
    B --> C[3. Observe old-field usage]
    C --> D{All consumers migrated?}
    D -->|No| C
    D -->|Yes| E[4. Contract: remove old field]
```

Do not collapse all phases into a single release if consumers have independent deployment schedules. Expand-contract creates a compatibility window so producers and consumers can evolve without strict lockstep.

## 9. Maintain a single canonical data source

When serving both `address` and `postalAddress`, designate one as the canonical source of truth. If both fields can be updated independently, the system can enter an inconsistent state:

```json
{
  "address": "12 Nguyen Hue, HCMC",
  "postalAddress": {
    "line1": "99 Le Loi",
    "locality": "Ho Chi Minh City",
    "countryCode": "VN"
  }
}
```

The two representations contradict each other. Old and new consumers will produce different outcomes.

A safe rule:

- Establish one canonical model at the data-owning boundary.
- Derive the legacy representation from the canonical model when needed to serve legacy consumers.
- Never let consumers guess which field is right when two fields conflict.
- Record provenance and conversion timestamps if legacy data lacks components.
- Define behavior when an old address string cannot be parsed into the new structure.

If the producer must accept writes from both old and new consumers, establish a single conversion rule. For instance, an adapter accepts legacy `address` and converts it into the canonical representation before saving; new consumers send `postalAddress` through the exact same validation. Do not let two write paths have differing semantics.

## 10. Database migration: expand, backfill, verify, contract

If addresses are stored in a database, migration can follow:

1. Add new columns or tables for address components, initially nullable while legacy rows are unmigrated.
2. Deploy application code capable of reading both old and new structures.
3. Write new data into the canonical representation; if the legacy column must stay populated, generate the legacy projection from the same data inside the transaction or a consistent mechanism.
4. Backfill historical data in bounded batches.
5. Measure unmigrated records, unparseable records, and fallback counts.
6. Switch queries, reports, and jobs to the new structure.
7. Verify no readers or writers still access the old column.
8. Contract: drop the old column/table in a separate migration after gathering evidence.

Illustrative schema:

```sql
-- Expand: add new structure, do not drop old column yet.
ALTER TABLE customer
    ADD COLUMN address_line1 VARCHAR(200),
    ADD COLUMN address_line2 VARCHAR(200),
    ADD COLUMN locality VARCHAR(120),
    ADD COLUMN administrative_area VARCHAR(120),
    ADD COLUMN postal_code VARCHAR(30),
    ADD COLUMN country_code CHAR(2);
```

Backfills must be idempotent and resumable after interruption. For example, only process rows missing `country_code` and track progress. Do not run an unbounded single `UPDATE` on a large table if it can cause locks or degrade production workloads.

Before contracting, verify:

- Remaining legacy-only rows equal zero or are accounted for under an explicit policy.
- New data satisfies required invariants.
- No queries, views, triggers, stored procedures, or ETL jobs still read the old column.
- Backup/restore and rollback plans have been tested.
- Currently running application versions no longer require the old column.

## 11. Dual-write: use with caution

Dual-writing means updating two representations or two stores at the same time. It can serve as a transitional measure, yet introduces the risk that one write succeeds while the other fails.

Dangerous example:

```java
legacyRepository.saveAddress(customerId, legacyAddress);
structuredRepository.savePostalAddress(customerId, postalAddress);
```

If the first call succeeds and the second fails, the two schemas drift apart. Retries can produce divergent state if operations are not idempotent.

Prefer one canonical data source and derive projections from it. If two stores truly must be updated, use a shared transaction when in the same database, or an outbox/event with retries, idempotency, and reconciliation across separate systems. Track synchronization state and how discrepancies are detected.

Dual-writing is not safe by default just because code calls two writes in sequence. You must define failure modes and recovery paths.

## 12. Consumer migration: bounded tolerant reader

Consumers can support both old and new schemas during the transition:

```java
PostalAddress resolveAddress(CustomerProfilePayload payload) {
    if (payload.postalAddress() != null) {
        return payload.postalAddress();
    }
    return legacyAddressParser.parse(payload.address());
}
```

This is an intentional tolerant reader: prefer the new field, fall back to the old field. Define:

- When both fields are populated yet differ, which field takes precedence?
- If parsing the legacy string fails, how is it handled?
- Are there logs/metrics on the fallback to tell whether the consumer still relies on the old schema?
- Does the fallback have an expiration date and removal criteria?
- Might the consumer replay historical data carrying the old schema?

Do not keep fallbacks forever without observability. Unmonitored fallbacks mask consumers that have not completed migration.

## 13. Consumer-specific models instead of one bloated shared DTO

A shared type sometimes turns into an oversized contract because each consumer needs a different subset of fields. `CustomerProfile` might carry details for checkout, billing, support, analytics, and partners even though no single consumer needs all of them.

Consider capability-oriented models:

```java
public record ShippingAddress(
    String line1,
    String locality,
    String postalCode,
    String countryCode
) {}

public record BillingAddress(
    String legalName,
    String line1,
    String locality,
    String postalCode,
    String countryCode
) {}

public record CustomerSupportSummary(
    String customerId,
    String displayName,
    String maskedEmail,
    String formattedAddress
) {}
```

These models do not need to become three persisted copies. They can be dedicated read models or API contracts projected from canonical data. Each consumer depends only on the information it requires.

Do not split DTOs purely to avoid sharing any field. If multiple consumers truly share a stable concept with identical semantics, a small shared contract may fit well. Split when needs, ownership, or rates of change diverge.

## 14. Versioned APIs when changes are breaking

If the new schema alters semantics or cannot coexist cleanly with the old schema, versioning may be clearer.

For example:

- `/v1/customers/{id}` returns `address` as a string.
- `/v2/customers/{id}` returns `postalAddress` as an object.

Versioning requires defining:

- Support duration for v1.
- Sunset criteria and consumer notifications.
- Request routing and per-version observability.
- Mapping between the canonical model and each version.
- Whether security and authorization rules are identical or differ.
- A retirement plan for v1 after consumers migrate.

Do not create a new version for every small additive field when a contract can evolve compatibly. Conversely, do not cling to a single version by piling on special cases that obscure semantics.

## 15. Event schemas and historical data

Events differ from API request/response payloads because emitted events can be stored long-term and replayed. Changing the `CustomerProfileUpdated` schema means new consumers may still encounter legacy events.

Example legacy event:

```json
{
  "eventType": "CustomerProfileUpdated",
  "eventVersion": 1,
  "customerId": "cus-204",
  "address": "12 Nguyen Hue, HCMC"
}
```

New event:

```json
{
  "eventType": "CustomerProfileUpdated",
  "eventVersion": 2,
  "customerId": "cus-204",
  "postalAddress": {
    "line1": "12 Nguyen Hue",
    "locality": "Ho Chi Minh City",
    "countryCode": "VN"
  }
}
```

Options include:

- Add optional fields to the existing event if consumers handle unknown/missing fields and semantics do not change.
- Introduce a new event version when structure or semantics break.
- Use an upcaster/translator on the consumer side to convert historical events into the current internal model.
- Keep the old schema during replay/backfill windows and retire it once the retention window expires.

Never silently mutate historical event payloads if the system relies on event immutability or auditing. If history must be reinterpreted, use an auditable migration process.

## 16. Shared libraries: version and public API management

If `CustomerProfile` lives in a Java library imported by many modules, changing the record can break compilation or alter JSON serialization. One approach is publishing new versions under a compatibility policy:

- Add new fields with clear defaults/constructor strategies if source compatibility can be maintained.
- Keep old constructors or factories during transition if public APIs must remain supported.
- Mark old accessors `@Deprecated` before removal.
- Publish a migration guide and target removal timeline.
- Run compile tests against representative consumer fixtures.
- Check binary compatibility if consumers deploy precompiled artifacts independently.

With Java records, adding a new component alters the canonical constructor and accessor set. Therefore, adding a field is not always source-compatible for consumers invoking positional constructors. Factories/builders or classes with overloaded constructors can manage migration, weighed against model simplicity.

Do not use a single shared library holding every enterprise DTO as the sole way to share data. If modules evolve at different speeds, consumer-specific contracts or small API modules often reduce coupling better.

## 17. Contract tests between producer and consumer

Contract tests verify that producers supply the schema/semantics consumers expect and consumers handle payloads per contract. During transition, test version pairs:

| Producer | Consumer | Question |
|---|---|---|
| Old | Old | Is current behavior preserved? |
| New (old + new fields) | Old | Does old consumer ignore new fields and keep reading old fields? |
| New | New | Does new consumer prefer the new structure and handle fallbacks properly? |
| Old | New | Can new consumer read historical data? |
| New (new only) | Old | Only tested after verifying no old consumers remain |

Contract tests should cover:

- Required/optional fields and nullability.
- Formats, enums, and unknown fields.
- Semantics of address, country code, and postal code.
- Error behavior on invalid data.
- Promised backward/forward compatibility directions.
- Actual payloads generated by the producer, not only hand-crafted test fixtures.

Consumer-driven contracts help when multiple independent consumers exist. Producers learn which fields and semantics consumers rely on, while avoiding forcing producers to support every unpublished internal detail.

## 18. Observability: knowing who still uses the old schema

Do not delete an old field just because new code was merged. You need runtime evidence that consumers have switched.

Signals to collect:

- Count of requests/API clients still calling the old version.
- Count of payloads serialized with the old field.
- Count of consumers/event handlers still reading `address`.
- Fallback rate from `address` to `PostalAddress`.
- Count of database rows not yet backfilled or unparseable.
- Count of historical events still requiring upcasting.
- Validation/deserialization errors by consumer version.
- Partner requests broken down by client identity or contract version.

Metrics should be tagged by consumer or version without leaking personal data. Never log full customer addresses to measure usage; count field accesses, fallbacks, or contract versions instead.

Set concrete removal criteria—for example: zero v1 requests within the published support window, zero legacy fallbacks over a sufficient observation window, confirmation from all consumer owners, and zero jobs/reports accessing the old column.

## 19. Rollout order for producer and consumers

Deployment order depends on whether producer and consumers can both understand both schemas.

With expand-contract, a typically safe sequence is:

1. Expand the schema so producer and consumers recognize the new field without deleting the old one.
2. Deploy tolerant-reader consumers before or alongside the expanded producer, depending on the contract.
3. Deploy the producer emitting both representations.
4. Migrate consumers per owner and verify usage metrics.
5. Switch canonical writes to the new structure.
6. Stop writing legacy values once no old consumers need them.
7. Monitor over a stabilization window.
8. Remove the legacy field/schema in a separate release.

For databases, migrations may need to precede application rollouts. For events, preserve historical readability. For partner APIs, provide notices and dedicated version deadlines. Never apply a single fixed sequence across all schema layers without checking actual dependencies.

## 20. Rollback while migration is in progress

A migration plan must specify rollback behavior at every phase. For example:

- If the new producer malfunctions, can you roll back to the old producer while the new field still exists?
- If a new consumer misreads `postalAddress`, can it toggle back to falling back on `address`?
- If a backfill writes bad data, can it rerun from the canonical source or restore a snapshot?
- If v2 events have already been emitted, can old consumers ignore them or must v2 publishing stop?
- Once the old column is dropped, is rolling back the old application binary still feasible?

For this reason, the contract step must come last. Dropping legacy columns or fields complicates rollback; execute it only after verifying all consumers and preparing an appropriate data recovery plan.

Rollback is not merely redeploying an old binary. If data has already been written in the new schema that old code cannot understand, reverse mapping or compatibility views are needed. Determine this before rollout.

## 21. Ownership of shared schemas

A shared schema requires an owner accountable for its semantics and evolution. Without an owner, each consumer may interpret fields differently.

The contract owner should:

- Publish field meanings, formats, nullability, and invariants.
- Govern additive/breaking changes and versioning policies.
- Maintain a schema registry or API/event documentation if used.
- Coordinate with consumer owners before removing fields.
- Provide contract tests and migration guides.
- Define support windows for legacy versions.

Consumer owners are responsible for:

- Documenting how they use the schema.
- Updating parsers/mappings and tests.
- Confirming via telemetry that the legacy field is no longer used.
- Communicating early if extra migration time is needed.

Schema owners should not force every consumer to share one internal model when needs differ. They own the published contract, not necessarily every representation consumers use internally.

## 22. When to use a shared type vs. splitting models?

| Condition | Shared type may fit | Consumer-specific model may fit |
|---|---|---|
| Semantics | Parties agree on the exact same meaning | Same field name but different meanings |
| Rate of change | Consumers need to evolve together | Consumers have different release cadences/owners |
| Field scope | Small, stable contract | Large DTO with many fields needed by only one party |
| Ownership | Clear owner and versioning process | No single owner for all semantics |
| Changes | Additive and compatible | Frequent breaking changes or different domains |
| Mapping | Almost no conversion needed | Each consumer needs a distinct projection |

Do not split models just to avoid sharing a single field. If `PostalAddress` is a value object with unified semantics, multiple modules can share that small contract. However, `ShippingAddress`, `BillingAddress`, and `SupportAddressView` may differ in required fields, masking, and access permissions.

## 23. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Renaming/removing a field all at once | Legacy consumers fail parsing or compiling | Use expand-contract or versioning |
| Assuming adding a field is always compatible | Strict parsers or validators may reject it | Verify each consumer's parser behavior |
| Dual-writing without a canonical source | Two schemas can drift out of sync | Single source of truth, transaction/outbox, reconciliation |
| Keeping fallbacks forever | Masks consumers still relying on legacy data | Fallback metrics and removal criteria |
| Searching only one repository | Misses partners, jobs, and data pipelines | Owner-based consumer inventory and runtime telemetry |
| Running one unbounded backfill | Locks, high load, or unresumable migrations | Idempotent batches, checkpoints, rate limits |
| Dropping database columns before checking queries | Legacy reports/jobs break | Inventory readers/writers before contracting |
| Using a single shared DTO for every use case | Schema bloat and consumer coupling | Consumer-specific projections when semantics diverge |
| Testing only the new producer | Does not prove legacy consumers still work | Producer/consumer compatibility matrix |

## 24. Detailed walkthrough: phased address schema change

An implementation plan can be laid out as follows.

### Before the change

- `CustomerProfile.address` is a string.
- Customer API serializes the `address` field.
- Checkout and support display the string.
- Billing prints the string on invoices.
- Shipping adapter parses the string itself to build carrier requests.
- Analytics jobs split the string on commas.
- Partner integrations read `address` in JSON.

### New contract design

`PostalAddress` has explicit fields and country-specific rules. Legacy `address` is retained during the transition and derived from the canonical structured address via a formatter with defined semantics.

### Consumer migration

- Shipping adapter switches to `PostalAddress` first because it needs structured fields for carrier APIs.
- Billing verifies how individual address components are printed.
- Checkout and support adopt the formatter or new fields depending on display needs.
- Analytics updates pipelines and backfills historical data.
- Partners are notified with a migration window; API v1 continues returning `address`.

### Contract

Only once telemetry confirms no internal consumer reads `address`, partners have migrated or v1's support window has expired, and data has been backfilled/verified does the team remove the old field from the respective contracts.

Not all consumers need to use the exact same `PostalAddress` class in code. Each boundary can map to its own model as long as source semantics are managed clearly.

## 25. Applied exercises for this scenario

Complete the following tasks based on the `CustomerProfile` context.

### Task A — Consumer inventory

Create a table covering at least six consumers/producers. Record source, schema channel, fields used, owner, release cadence, and update capability.

### Task B — Classify the change

Evaluate changing `address: String` to `postalAddress: object` across:

- Java shared library.
- JSON API.
- Event payload.
- Database schema.

For each layer, give one case where source/contract continues working and one case where it breaks.

### Task C — Draw the dependency graph

Diagram producers, consumers, shared types, databases, and event/API boundaries. Mark internal and external consumers. Indicate which nodes own schemas and which only consume them.

### Task D — Draft the migration plan

Write out expand, migrate, observe, and contract steps. Document deployment order, canonical data source, backfill approach, fallback behavior, and removal criteria.

### Task E — Define the test matrix

Select producer/consumer version pairs to test. Write cases for unknown fields, missing fields, nulls, unparseable legacy addresses, and historical events.

### Task F — Define rollback

Describe conditions to halt rollout, how to revert to the old producer, and how to protect data already written in the new schema.

### Task G — Set completion criteria

Define metrics or evidence proving all consumers have migrated: legacy field usage, fallback count, legacy API requests, database readers/writers, and partner sign-off.

## 26. Migration design template

You can use the following template to present decisions:

```text
Schema/contract:
Owner:
Current version:
Proposed version:
Reason for change:

Producer(s):
Consumer(s):
External consumers:
Channels: source library / API / event / database / file

Compatibility required:
  - old producer -> new consumer:
  - new producer -> old consumer:
  - historical data/events:

Canonical data source:
Migration strategy: additive / expand-contract / versioned
Rollout order:
Backfill and validation:
Fallback behavior:
Observability signals:
Rollback conditions and procedure:
Contract/removal conditions:
Residual risks:
```

This template helps teams discuss concrete contracts and real consumers rather than looking only at a DTO diff.

## 27. Evaluation criteria

| Criterion | Meets expectations when |
|---|---|
| Consumer inventory | Includes internal consumers, jobs, events, and relevant partners |
| Schema classification | Distinguishes source, API, event, and database schemas |
| Compatibility analysis | Clearly states backward/forward directions and breaking cases |
| Ownership | Names contract owner and each consumer's responsibilities |
| Migration plan | Covers expand, consumer migration, observation, and contract |
| Data correctness | Specifies canonical source, backfill verification, and malformed data handling |
| Testing | Includes contract/compatibility matrix and integration checks |
| Rollback | States halt conditions and data protection after new-schema writes |
| Removal evidence | Requires telemetry and confirmation before deleting legacy fields |

A plan does not have to use expand-contract strictly if there is a rationale for versioning or consumer-specific models. However, it must explain how valid consumers stay operational during the transition.

## 28. Document residual risks

Even after migration completes, risks may remain:

- Historical events remain in the old schema and require upcasters on replay.
- Legacy partners remain supported via API v1 for a period.
- Some historical addresses lack postal codes or country codes.
- Legacy address strings cannot always be parsed cleanly into components.
- Consumer caches hold old profiles after the producer switches.
- The data warehouse carries a replica lagging behind the primary source.
- Rolling back an old binary is incompatible with a contracted database.

Assign an owner, detection mechanism, and review trigger for each risk. Do not silently discard unparseable data; establish a policy to repair it, retain the legacy value, or prompt users to complete it.

## Key takeaways

When multiple parties share a data type, changing its schema means changing a collaboration contract. Before editing, inventory producers/consumers, data channels, and owners; distinguish source types, APIs, events, and database schemas; evaluate backward/forward compatibility alongside semantics. For transitional changes, apply expand-contract: expand the schema, migrate consumers, observe usage, then contract and delete the old field. Maintain a single canonical data source, guard dual-writes, run idempotent backfills, and instrument fallbacks. Use contract tests across version pairs, preserve historical readability, and prepare rollback plans before deploying. A shared type should be shared only when semantics and ownership are truly shared; when needs diverge, consumer-specific models at boundaries reduce coupling. Conclude migration only when evidence proves legacy consumers have moved and data remains accurate.
