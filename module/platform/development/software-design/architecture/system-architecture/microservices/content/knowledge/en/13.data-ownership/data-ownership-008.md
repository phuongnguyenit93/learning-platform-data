# Evolving Schemas Without Forcing Other Services to Deploy Together

## Lesson objectives

A major benefit of Microservices is enabling teams to develop, deploy, and operate business capabilities at independent cadences. Yet this independence vanishes quickly when multiple services read shared database tables, couple directly to internal JSON layouts, or must deploy simultaneously whenever a field is added, renamed, or dropped.

For example, Customer Service renames column `customer_name` to `full_name` in its database. If Ordering, Billing, and Notification all query the `customers` table directly or deserialize an uncontracted structure, a tiny Customer change becomes a coordinated multi-team release. If one service isn't ready, the entire release stalls or breaks at runtime.

The goal of sound design is: **the service owning the data can evolve its schema without forcing all consumers to deploy simultaneously**, within a published and tested compatibility window.

After this lesson, learners can:

1. Distinguish internal database schemas from API contracts, event schemas, and read models.
2. Explain why data ownership and access control determine independent deployability.
3. Apply the **expand → migrate → contract** strategy to potentially breaking changes.
4. Organize zero-downtime migrations while multiple application versions run concurrently.
5. Manage schema versions, consumer contracts, event evolution, and data transitions.
6. Handle rollbacks, backfills, legacy data, and incompatible changes in a controlled manner.
7. Illustrate with SQL, Java/Spring Boot, Flyway, and cross-service rollout plans.

## 1. Distinguishing four schema layers

The word "schema" can refer to different layers:

| Layer | Example | Who should own it |
| --- | --- | --- |
| Internal database schema | `customers` table, `full_name` column, indexes, constraints | Customer Service |
| API contract | `GET /customers/{id}` returning `customerDisplayName` | Service publishing the API |
| Event/integration schema | `CustomerProfileUpdated` v1 with `customerId`, `displayName` | Event publisher, governed with consumers |
| Read model/projection | `customer_snapshot` table in Ordering | Ordering owns its use-case copy |

A service can change its database schema **without changing its public API**. Conversely, altering an API or event schema can still break consumers even without touching database tables.

Example:

~~~text
Customer database:
  customers(id, first_name, last_name)

Customer public API:
  CustomerProfile { id, displayName }

Ordering projection:
  order_customer_snapshot(order_id, display_name_at_purchase)
~~~

Customer can split `first_name`/`last_name` into another layout while continuing to return `displayName` via its API. Ordering remains unaware of internal column changes.

### 1.1. Why does a shared database destroy autonomy?

Suppose multiple services query one shared table:

~~~text
Customer Service -----------+
Ordering Service -----------+----> Shared DB: customers
Billing Service ------------+
Notification Service -------+
~~~

Services become coupled to:
- Table and column names.
- Data types, nullability, and constraints.
- Joins, indexes, and transaction assumptions.
- Semantics: what the `status` column means at any instant.
- Maintenance windows, migrations, and permissions on the same database.

A change working cleanly in Customer can silently break an unknown SQL query inside Billing. That is **hidden coupling through storage**, which separate CI/CD pipelines alone cannot cure.

### 1.2. Data ownership does not demand a separate physical DB server

Database-per-service is an ownership and isolation principle, not a rule forcing a dedicated database server per service.

Options include:
- A dedicated database instance.
- Separate databases/schemas on a permission-controlled shared cluster.
- Separate tables with strict access boundaries as a transitional step.

What decides independence is that **other services do not directly read/write the owner's internal tables**. Sharing a physical cluster may be operationally pragmatic, provided logical schema, DB permissions, migration, and transaction coupling are eliminated.

A practical rule: only the data-owning service may alter its schema and define its invariants. Other services retrieve information via published APIs, events, or read models.

## 2. The goal is compatibility over time, not permanent immutability

In Microservices, multiple versions routinely coexist:

~~~text
Time ─────────────────────────────────────────────>

Customer v1 ────────── Customer v2 ───────── v3
Ordering v1 ────────────────── Ordering v2 ─────
Billing v1 ─────────────────────────────────── v2
Events   E1 ─────────── E1 + E2 ───── E2 ───────
~~~

During rolling deployments, even within a single service, v1 and v2 application instances run concurrently. Hence database migrations must work not only with new code, but throughout **the overlap window across versions**.

A change is safe only when every deployment state that can actually occur remains compatible:
- Old code running against expanded schema.
- New code running against expanded schema before backfill finishes.
- Old and new code writing concurrently.
- Old consumers reading events emitted by new producers.
- New consumers reading historical events or replayed messages.
- Application rollback while the database stays migrated.

You do not need to keep every version forever. Define a **clear compatibility window and retirement policy**, then verify against deployment states.

## 3. Backward, forward, and rollout compatibility

**Backward compatibility** in APIs/events typically means new consumers understand old contracts, or new producers don't break old consumers, depending on context. To prevent terminology confusion, name the exact interacting pair:

- **Old consumer + new producer:** can running consumers process responses/events from the new producer?
- **New consumer + old producer:** can the new consumer process responses/events from the old producer?
- **Old application + expanded database:** can old code keep reading and writing normally?
- **New application + partially migrated data:** can new code handle rows not yet backfilled?

View rollouts as a matrix:

| Producer / Consumer | Old consumer | New consumer |
| --- | --- | --- |
| Old producer | Must work pre-migration | Should work during transition |
| New producer | Must work during coexistence | Target state |

Testing only the bottom-right cell (new producer with new consumer) never proves independent deployability.

### 3.1. Commonly compatible changes

- Adding an optional response field when consumers do not enforce closed schemas.
- Adding a nullable database column while old code continues normal `INSERT`s.
- Adding an index without altering data semantics.
- Publishing a new event type alongside the legacy event.
- Adding a new API endpoint while keeping the legacy endpoint active.
- Accepting both legacy and new formats during a transition period.

### 3.2. Commonly breaking changes

- Renaming or dropping a column still queried by old code.
- Adding a `NOT NULL` column without a default while old code inserts without it.
- Changing the business meaning of a field without renaming it.
- Changing string types to integers when old consumers expect strings.
- Dropping required fields from APIs/events.
- Adding enum values when old consumers run exhaustive switches.
- Renaming events/topics and immediately halting legacy emission.
- Changing timezones or currency units without updating contracts.

The test is not merely "does JSON still parse?", but **do legacy semantics still hold**. An `amount` field that stays numeric while silently switching from dollars to cents is still a breaking change.

## 4. The expand → migrate → contract strategy

This is the standard pattern for evolving schemas without forcing simultaneous application/consumer deployments.

~~~text
Phase 1: EXPAND
  Add new structures while keeping old ones intact.
  Old code continues working.

Phase 2: MIGRATE
  Incrementally shift data, read/write code, and consumers.
  Old and new paths may coexist.

Phase 3: CONTRACT
  Only after proving zero remaining reliance on legacy structures,
  drop legacy fields/tables/endpoints or retire old events.
~~~

Key insight: **destructive removals happen afterward, never at the same time new structures are added**.

### 4.1. Column rename example

Initial state:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    customer_name VARCHAR(255) NOT NULL
);
~~~

Target state:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL
);
~~~

A direct statement:

~~~sql
ALTER TABLE customers RENAME COLUMN customer_name TO full_name;
~~~

immediately breaks running old code querying `customer_name`. A zero-downtime rollout splits this into steps.

**Expand:** add the new column initially allowing `NULL`.

~~~sql
ALTER TABLE customers
ADD COLUMN full_name VARCHAR(255);
~~~

**Migrate:** transitional code continues serving existing contracts while populating `full_name` on new writes; historical rows backfill in controlled batches.

**Contract:** once old code and jobs stop referencing `customer_name`, validate data, add appropriate constraints, and drop the legacy column in a separate migration.

On large tables, `ALTER` statements can take locks or rewrite data. Online DDL, batched migrations, and concurrent index creation depend on engine and version—validate before running in production.

## 5. End-to-end example: changing customer name fields across releases

Suppose Customer Service owns the `customers` table, while its public API exposes `displayName`. Previously the DB stored `customer_name`; the team wants to split names into `first_name` and `last_name` for international display rules.

### 5.1. Initial state

~~~text
DB:
  customers(id, customer_name)

API:
  GET /customers/42
  { "id":42, "displayName":"Nguyen Van An" }

Consumers:
  Ordering stores displayName at order placement.
  Notification uses displayName in message templates.
~~~

**Key boundary:** Consumers know only `displayName`, never `customer_name`. This boundary protects deploy independence.

### 5.2. Step A — Expand the database

~~~sql
ALTER TABLE customers
ADD COLUMN first_name VARCHAR(120);

ALTER TABLE customers
ADD COLUMN last_name VARCHAR(120);
~~~

Keep `customer_name` intact so Customer v1 keeps reading and writing. Never apply `NOT NULL` prematurely while old code inserts rows unaware of the new columns.

### 5.3. Step B — Deploy transitional version

Customer v2 can:
- On profile writes, populate `customer_name` and the new fields in one local transaction.
- On reads, prefer `first_name`/`last_name` when valid, otherwise fall back to `customer_name`.
- Keep returning `displayName` in the API as before.
- Emit `CustomerProfileUpdated` under the stable contract.

**Dual-writes are not automatically safe** if old and new writers can write divergent values concurrently. Designate the authoritative source, synchronization logic, consistency checks, and concurrent v1/v2 rollout handling.

If v1 instances can still write `customer_name` without updating `first_name`/`last_name`, v2 must read with fallback and run continuous backfill/reconciliation or synchronization. Never declare "backfill complete" while legacy writers still produce legacy-only rows.

### 5.4. Step C — Backfill historical data

Splitting names by whitespace is complex domain logic—do not blindly assume first token = `first_name` and last token = `last_name` across cultures. Use verified rules, ask users to update profiles, or retain a separate `fullDisplayName` when ambiguous.

A primary-key-ordered backfill:

~~~text
for each batch of customers ordered by id:
    find rows missing new fields
    transform using verified business rule
    update only if current version still matches
    record checkpoint and metrics
    continue until complete
~~~

Backfills require:
- Bounded batch sizes and rate limiting.
- Resumable cursors/checkpoints.
- Indexed queries.
- Idempotency: reruns do not corrupt data.
- Optimistic locking or conditional `UPDATE`s avoiding overwriting newer edits.
- Error thresholds and dead-letter/manual review for unconvertible rows.
- Progress metrics for remaining rows and ETA.

Never hold one massive transaction or full-table lock unless genuinely unavoidable.

### 5.5. Step D — Shift all reads to the new format

Deploy Customer v3:
- Read new fields as primary source once data is populated.
- Continue returning `displayName` on the API.
- Monitor whether any legacy features, queries, or jobs still touch `customer_name`.
- Stop writing `customer_name` **only after** zero legacy writers remain and rollback needs are evaluated.

### 5.6. Step E — Contract the database

Only after:
- New fields are completely populated.
- No running code reads/writes `customer_name`.
- Consumers have no direct table access.
- All batch jobs, reports, and data pipelines have been audited.
- Rollback no longer relies on `customer_name`.

execute a separate migration adding final constraints/indexes and dropping the legacy column:

~~~sql
-- Illustrative only; run once data is valid and supported by engine.
ALTER TABLE customers
DROP COLUMN customer_name;
~~~

Throughout every phase, other services keep calling Customer's API or handling the existing event contract; none have to deploy merely because Customer reshaped its internal schema.

## 6. Decision table before changing a database

| Change | Primary risk | Typical strategy |
| --- | --- | --- |
| Add nullable column | Can old code still `INSERT`? | Expand first, read later in code |
| Add `NOT NULL` | Historical rows lack values; old writers unaware | Add nullable → backfill → validate → enforce |
| Rename column | Old code still queries old name | Add new → bridge reads/writes → backfill → drop old |
| Change data type | Data loss, incompatible conversion | New column, gradual migration, domain validation |
| Split one table into two | Old read/write paths break | Shadow schema, sync, controlled cutover |
| Merge two fields | Semantics and history may be lost | Verified data migration, maintain bridge |
| Add index | Locking/rewrites, disk/I/O spikes | Online/concurrent index build if engine supports |
| Drop index | Old queries still depend on it | Inspect query plans and usage before dropping |
| Change primary/business key | Breaks FKs, caches, events, APIs | Long mapping transition with unique constraints |
| Drop table/field | Hidden dependencies and broken rollbacks | Contract only after evidence of zero consumers |

An `ALTER` statement that "worked in staging" does not guarantee non-blocking execution in production. Dataset size, query plans, and write concurrency differ markedly.

## 7. Database migrations and application deployments follow separate schedules

During releases:
- Schemas may migrate before new code boots.
- Old and new application replicas may coexist concurrently.
- Migration tools may finish DDL in seconds while backfills run for hours.
- Rolling back application code does not mean rolling back data is safe.
- Feature flags may enable behavior for a subset of users before full rollout.

Design **each step to run independently** with measurable preconditions.

Example:

~~~text
Release 1:
  DB expand: add new nullable column
  Deploy code reading old, optionally writing both per policy
  Public contract unchanged

Release 2:
  Deploy bridge code supporting both old/new
  Backfill historical data in batches
  Monitor consistency

Release 3:
  Once old writers/readers exit the system
  Switch primary reads to new column
  Keep short-term fallback path

Release 4:
  After compatibility window and proof of zero dependencies
  Contract: drop old column, enforce final constraints
~~~

You do not strictly need four releases; step count depends on risk and environment. The aim is keeping every step safe throughout version overlap windows.

### 7.1. What do migration tools actually do?

Flyway and Liquibase version migrations and execute them in order, yet tools cannot determine whether a change is backward-compatible. A `DROP COLUMN` migration still breaks old code even when Flyway executes it cleanly.

Ensure:
- Migrations live inside the schema-owning service's repository.
- A designated owner approves compatibility-breaking changes.
- Migration ordering is explicit.
- Production execution plans account for live traffic.
- Metrics capture duration, lock waits, and completion status.
- Multiple services never manage migrations for the same schema history.

## 8. Flyway example in Spring Boot

Example layout:

~~~text
customer-service/
  src/main/resources/
    db/migration/
      V1__create_customers.sql
      V2__add_name_components.sql
      V3__add_profile_indexes.sql
  src/main/java/
    customer/
      domain/
      application/
      adapter/
~~~

Expand migration:

~~~sql
-- V2__add_name_components.sql
ALTER TABLE customers
ADD COLUMN first_name VARCHAR(120);

ALTER TABLE customers
ADD COLUMN last_name VARCHAR(120);
~~~

Illustrative config:

~~~yaml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Never let Hibernate alter production schemas automatically via `update` mode when controlled migration history is required. Account for environment, engine, and Flyway configuration; not every system should run migrations automatically on every pod startup concurrently.

### 8.1. Who executes migrations?

Deployment options:
- A CI/CD migration job with scoped privileges.
- An init/migration container ensuring single-owner execution.
- A dedicated migration service within the same domain.
- Application startup migration only when locking and rollout mechanics are proven safe.

Whichever you choose, expand schemas must be ready **before** code needing the new structures receives traffic. Do not run all migrations concurrently with every new pod boot by default.

### 8.2. Do not abuse SQL migrations for massive backfills

A full-table `UPDATE` creates huge transactions, long locks, WAL/binlog bloat, and replication lag. Heavy backfills usually need dedicated workers with batching, throttling, and checkpoints. DDL migrations and data migrations can be separate phases.

## 9. Data ownership pairs with database permissions

Model:

~~~text
Customer Service
    |
    +---- writes/reads ----> Customer database/schema
    |
    +---- API / event -----> Ordering, Billing, Notification

Ordering Service
    |
    +---- writes/reads ----> Ordering database/schema
~~~

At the access layer:
- Customer app credentials read/write owned tables as required.
- Ordering app credentials hold zero direct `SELECT` rights on Customer tables.
- Migration credentials hold scoped DDL rights, separate from runtime traffic.
- Analytics and reporting use governed data pipelines, policy-controlled read replicas, or designed events/read models—avoiding hidden direct paths hardening into operational dependencies.

If service A still holds direct read privileges on B's DB, an "internal" schema refactor in B breaks A without B realizing.

### 9.1. Do not create foreign keys across service boundaries

Databases permit FKs across tables, yet in Microservices each service owns its data and transactions. Cross-database FKs or direct cross-owner joins create coupling.

Instead of Ordering holding a direct FK to the Customer database:
- Ordering stores `customerId` as a business reference.
- Customer Service remains the authoritative source for profiles.
- Ordering calls Customer API when validating business rules.
- Ordering saves snapshots of attributes needed at order placement.
- Reactions to profile changes flow through events/projections.

Cross-service consistency must be modeled at the business level, never assuming one SQL transaction spans everything.

## 10. API contracts form the protective wall around internal schemas

A clean DB migration still causes release coupling if APIs serialize JPA entities directly:

~~~java
@GetMapping("/customers/{id}")
public CustomerEntity getCustomer(@PathVariable long id) {
    return repository.findById(id).orElseThrow();
}
~~~

When `CustomerEntity` renames columns, alters relationships, or gains sensitive fields, serialization shifts unexpectedly. APIs should return intentionally versioned and maintained DTOs:

~~~java
public record CustomerProfileResponse(
    String id,
    String displayName,
    String preferredLanguage
) {}

@GetMapping("/customers/{id}")
public CustomerProfileResponse getCustomer(@PathVariable String id) {
    Customer customer = queryUseCase.find(id);
    return new CustomerProfileResponse(
        customer.id(),
        customer.displayName(),
        customer.preferredLanguage()
    );
}
~~~

DTOs are not entities. The DB can switch from one `name` column to multiple columns while the DTO preserves `displayName`. Consumers need zero redeploys.

### 10.1. Adding fields is not always automatically safe

Adding optional JSON fields is generally safer than removing fields, yet consumers configuring strict JSON parsers to reject unknown properties will fail. Know actual consumer behaviors and maintain contract tests for key clients.

Never sneak sensitive fields or fields requiring mandatory consumer processing into legacy responses just because parsers ignore unknown fields. When business semantics change, plan migrations with explicit communication.

### 10.2. Renaming a public field

Instead of immediately:
- Removing `name`.
- Adding `displayName`.
- Requiring every consumer to deploy the same day.

Do this:
1. Temporarily include both `name` and `displayName` in responses.
2. Announce deprecation and measure consumers still reading `name`.
3. Consumers gradually migrate to `displayName`.
4. After the compatibility window, publish a new API version or drop the legacy field cleanly.

While both old and new fields coexist, enforce semantic equivalence from the same source—never serve conflicting values.

## 11. API versioning is not the only answer

Versioning mechanisms include:
- URLs, e.g., `/v1/customers` and `/v2/customers`.
- Headers or content negotiation.
- GraphQL schemas with field deprecation/evolution.
- Consumer-specific BFFs or adapters.
- Capability-based contracts.

Do not spin up `/v2` every time an optional field is added. The goal is practical compatibility and contract lifecycle governance. Versions only pay off when:
- Old/new behaviors are clearly documented.
- Ownership and retirement plans exist.
- Usage metrics are tracked.
- Parallel versions are tested.
- Shared code paths do not accidentally alter both v1 and v2 semantics silently.

A service can keep API v1 stable across many internal database schema migrations.

## 12. Event schema compatibility

In event-driven architectures, producers emit integration events while consumers process them later, potentially running older versions or replaying historical data. Event schemas therefore have a lifecycle distinct from database schemas.

Old event example:

~~~json
{
  "eventId":"evt-71",
  "eventType":"CustomerUpdated",
  "schemaVersion":1,
  "customerId":"c-42",
  "name":"Nguyen Van An"
}
~~~

Producer wants to transition to:

~~~json
{
  "eventId":"evt-72",
  "eventType":"CustomerUpdated",
  "schemaVersion":2,
  "customerId":"c-42",
  "displayName":"Nguyen Van An",
  "locale":"vi-VN"
}
~~~

Dropping `name` immediately breaks v1 consumers or drops data. A transition plan:
- Add `displayName` in the new event schema per compatibility policy.
- During migration, emit payloads containing both fields or publish both event versions on designated channels.
- New consumers tolerate legacy events across required replay windows.
- Track active v1 consumer share.
- Retire old fields/events only after required consumer contracts migrate or announced deadlines expire.

### 12.1. Do not confuse internal domain events with public integration events

An internal domain event can use domain types convenient inside one service. Integration events must be more stable contracts, never raw serializations of ORM entities or database layouts.

Example:
- Internal Customer: `NamePartsChanged(firstName, lastName)`.
- Public: `CustomerProfileUpdated(customerId, displayName, occurredAt)`.

When internal name storage shifts, consumers stay insulated from internal parts.

### 12.2. Compatibility by serialization format

JSON, Avro, Protobuf, and other formats impose distinct compatibility rules.

Examples:
- In JSON, never assume consumers ignore unknown fields if parsers run strict.
- In Protobuf, never reuse retired field numbers for new meanings; manage `reserved` fields/numbers.
- In Avro, schema changes must follow reader/writer compatibility and default-value rules.
- With schema registries, configure compatibility modes matching producer/consumer rollout order and replay horizons.

Never equate "registry says compatible" with business semantic compatibility. Registries verify structural rules; changing business meaning can still pass technical checks and break consumers.

## 13. Adding enum values can also break consumers

Suppose `PaymentStatus` starts with:
- `PENDING`
- `SUCCEEDED`
- `FAILED`

The producer adds `REVIEW_REQUIRED`, while an old consumer runs a `switch` over the original three and throws on anything else.

This is breaking behavior even though `status` remains a string. Strategies:
- Document in contracts that enums are extensible and consumers must handle `UNKNOWN`/fallbacks.
- Implement default branches for unknown values where business rules allow.
- Never map unknown states blindly into `SUCCEEDED` or `FAILED` when consequences differ.
- Introduce new schema versions or capability negotiation if consumers must understand new semantics.
- Roll out consumer support before producers emit the new enum value.

Not every enum can safely be treated as extensible. For payments or authorization, unknown values often require failing closed rather than falling back loosely.

## 14. Consumer-driven contract tests

To deploy independently, producers must know **which parts of contracts consumers genuinely rely on**—rather than guessing "it's just one extra field."

Consumer-driven contract testing lets:
1. Consumers declare minimal expected requests/responses/events.
2. Providers verify those contracts inside provider CI pipelines.
3. Teams know whether a new provider version stays compatible with deployed consumers.
4. Breaking changes to fields, types, or statuses fail early.

Example:
- Ordering relies on `customerId` and `displayName` from `GET /customers/{id}`.
- Billing relies on `customerId` and `billingAddress`.
- Notification relies on `locale` and `preferredChannel`.

Customer can refactor internal schemas freely without touching those contracts; whenever public responses change, CI verifies every registered consumer contract.

### 14.1. Contract tests do not replace integration tests

Contract tests verify shapes and documented examples. You still need:
- Integration tests against real database migrations.
- Tests covering v1/v2 coexistence.
- Tests for backfills and unmigrated rows.
- Event compatibility and replay tests.
- End-to-end smoke tests on critical flows.
- Performance/lock tests on representative data volumes.

An API returning exact field shapes can still fail business logic if values are wrong or latency spikes post-migration.

## 15. Transactional outbox keeps events and DB locally consistent

When Customer Service updates profiles and notifies Ordering via events, a classic bug arises:

~~~text
1. UPDATE customers ... succeeds
2. COMMIT DB
3. Process crashes before publishing CustomerUpdated
4. Consumers never learn of the change
~~~

Publishing before DB commit risks consumers seeing changes that never persisted. Transactional outbox closes this gap by writing domain changes and outbox records in the same local DB transaction:

~~~sql
BEGIN;

UPDATE customers
SET first_name = :first_name,
    last_name = :last_name
WHERE id = :customer_id;

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, schema_version, payload
) VALUES (
    :event_id, :customer_id, 'CustomerProfileUpdated', 1, :payload
);

COMMIT;
~~~

A relay/CDC reads the outbox and publishes. Relays can redeliver on restart, requiring idempotent consumers.

### 15.1. Outbox does not replace versioning

Outbox ensures publishing intent commits atomically with local state; it does not make new event schemas compatible. When Customer changes DB layouts, its mapping adapter to integration events must intentionally preserve contract stability.

### 15.2. Direct table CDC can leak internal schemas

If Ordering subscribes directly to raw CDC on the `customers` table, renaming columns breaks Ordering immediately. Treat CDC as a technical change-capture mechanism rather than a stable business contract. An explicit mapping/contract layer or outbox event insulates consumers from internal churn.

## 16. Read models and replicated data are not shared schemas

Ordering may need customer names at order placement. Calling Customer on every order read couples runtime availability and risks mutating order history when customers rename profiles.

Design:

~~~text
Customer owns:
  CustomerProfile(customerId, currentDisplayName)

Ordering owns:
  Order(orderId, customerId, displayNameAtPurchase)
~~~

Ordering captures a snapshot at order placement. Customer still owns current profiles, while Ordering owns purchase-time display history.

When projections are needed for search:
- Ordering/Reporting subscribe to versioned integration events.
- Each consumer owns its own projection tables.
- Event handlers enforce idempotency and out-of-order rules per contract.
- Projections can be eventually consistent and support rebuild/replay.

Building an event-driven read model **never grants consumers rights to touch the producer's internal schema**. Consumers evolve their own projection schemas independently of producers.

## 17. Hard changes: splitting and merging tables

Suppose Order Service initially stores:

~~~text
orders(id, customer_id, address, payment_status, ...)
~~~

The team wants to extract internal payment fields into an `order_payments` table or a dedicated Payment Service. This goes beyond renaming a column—it alters ownership, transaction boundaries, and query paths.

Migration sequence:
1. Design new owners and inter-service contracts.
2. Expand: add new tables/read models/adapters.
3. Begin writing new data along an ordered, audited path.
4. Backfill historical records with batches/checkpoints.
5. Reconcile counts and business invariants.
6. Shift read paths via feature flags or canaries.
7. Monitor correctness and latency.
8. Shift write ownership in a controlled step.
9. Remove legacy paths after the compatibility window.

Never assume **dual-writing across two databases** is atomic. Where parallel sync is needed, define explicit consistency/eventual consistency models, outbox, retries, idempotency, and reconciliation.

### 17.1. Strangler pattern

Legacy endpoints can stay online while logic shifts incrementally to new services through adapters/anti-corruption layers. Old clients keep using familiar contracts while gateways/BFFs/service adapters route to new implementations under controlled rules.

Strangler decouples release timing, at the cost of operating two paths longer. Set clear completion criteria and cleanup plans for legacy contracts.

## 18. Safe backfill: avoiding overwriting newer data

Suppose one million rows need new fields populated. If a worker reads a row at 10:00 and writes at 10:05 while a user edited it at 10:04, backfill can overwrite newer state.

Safeguards:
- Optimistic locking versions.
- `UPDATE ... WHERE version = :observed_version`.
- `UPDATE` only when the target field is still `NULL` and source conditions hold.
- Small batches with checkpoints and rate limits.
- Handling rows needing manual review.
- Idempotent transformations.

Example:

~~~sql
UPDATE customers
SET new_normalized_name = :converted_value,
    version = version + 1
WHERE id = :id
  AND version = :observed_version
  AND new_normalized_name IS NULL;
~~~

Adjust illustrative SQL to real engine/schema details. When `updatedRows=0`, workers must never force-overwrite; reload state and decide whether to retry.

### 18.1. Unmigrated data must be handled explicitly

During transitions, new application code must tolerate:
- Rows missing new columns.
- Rows holding unparseable legacy values.
- Values written by old writers.
- Legacy-formatted data in caches or message queues.
- Historical events replayed later.

Never enforce `NOT NULL` until **new writers, old writers, and backfills** all satisfy the constraint in every possible scenario.

## 19. Rollout order: who deploys first?

For potentially breaking changes, the safe rule is **widen acceptance first, change emission behavior afterward**.

Event schema example:
1. Deploy consumers supporting both old and new formats.
2. Producer begins emitting the new format once sufficient consumers are ready.
3. Monitor errors, backlogs, and event replays.
4. Retire old format after the compatibility window per plan.

Database schema example:
1. Expand database.
2. Deploy code able to read/write both old and new schemas.
3. Backfill.
4. Verify zero old code remains.
5. Contract.

Analyze each contract individually: if a producer merely adds an optional field and consumers genuinely ignore unknown fields, pre-deploying consumers may be unnecessary. Never turn every change into heavy coordination once compatibility is proven.

### 19.1. Do not create long release dependency chains

Anti-pattern:
- Customer team opens PRs asking Billing, Ordering, and Notification to change parsers.
- Everything must merge and deploy in one synchronized "release train."
- One delayed team blocks everyone else.
- During incidents, no one knows which group of versions to roll back.

Good design uses compatibility windows and contracts so teams migrate independently without lockstep deployments.

## 20. Rolling back after a schema change

This is the top reason to use expand–migrate–contract. Rolling back application code does not make rolling back the database safe.

Examples:
- DB added an optional column: old code typically keeps running cleanly.
- DB dropped a column: old code breaks immediately on rollback.
- Lossy type conversion occurred: data rollback cannot restore original precision.
- New writers inserted data unreadable by old readers: app rollback fails even though schema remains.

**Preferred approach:** forward-compatible schemas and **roll forward**, or roll back app code while keeping the expanded schema intact. Run contract/drops in a later release after old-version rollback windows close.

A rollback plan must clarify:
- Which app versions remain runnable on the current schema.
- Which event/API versions the producer already emitted.
- Whether old code can read newly created data.
- Whether feature flags must toggle off before rolling back.
- What DB state results if a DDL migration fails mid-way.
- Who decides to retain expanded schemas and remediate forward.

Never run automatic destructive down-migrations deleting production data just to "revert to the old version." Down-migrations can destroy newly written data or cause severe locking.

## 21. Feature flags and traffic shifting

Feature flags decouple **deploying code** from **activating new-schema behaviors**.

Example:
- Release v2 supports reading both old and new.
- Flag `newNameRead` enables for 1% of users.
- Monitor error rates, latency, and missing-field ratios.
- Ramp to 10%, 50%, 100% against criteria.
- Contract only after all writers switch to the new format.

However, feature flags **do not replace DB migrations**. Enabling flags before new columns exist causes failures. Design ordering and guardrails. Stale flags left behind complicate code paths and dependencies; assign owners and cleanup dates.

### 21.1. Canary deployments

Canary producers must still be tested against active consumer versions, especially for broadcast events. If a canary emits a new event schema onto a shared topic, even 1% canary traffic exposes incompatible payloads to every legacy consumer.

Traffic shifting on producers alone does not safeguard event schemas. Prove compatibility or enforce explicit versioned event routing/feature gates.

## 22. Preventing coupling via shared libraries

Some organizations pack JPA entities and DTOs into one shared Java library:

~~~text
shared-model.jar
  CustomerEntity.java
  OrderEntity.java
  CustomerUpdatedEvent.java
~~~

Then every service pins the same version, creating a **library-level distributed monolith**: changing an entity or field forces version bumps and multi-service deploys.

Better alternatives:
- Services own their internal domain models and persistence entities.
- Publish stable OpenAPI/AsyncAPI/Protobuf/Avro contracts.
- Generate client/DTO types from contracts where useful.
- Share only very stable, simple common types when clearly justified—never database entities.
- Use adapters/anti-corruption layers to guard bounded contexts.

You do not need to ban all shared libraries. Logging, tracing, and auth utilities share nicely. The problem is shared models coupling release trains and leaking domain rules across services.

## 23. Schema registries and governance

In event-driven systems, schema registries help:
- Store and version schemas.
- Enforce policy-driven compatibility checks.
- Ensure producers/consumers adhere to registered schemas.
- Block accidental field-type changes or dropped required fields.

Governance is still required:
- Who owns each event?
- Who is authorized to emit it?
- What semantic/schema versioning applies?
- How long are consumer support windows and replay horizons?
- Must consumer usage be verified before removing fields?
- Which events contain sensitive data or retention caps?
- How are business-meaning changes communicated?

Technical schema registries cannot catch all semantic breaks. For instance, keeping `customerTier` as a string while redefining `"bronze/silver/gold"` into new labels with different discount rules breaks consumers without failing type checks.

## 24. CI/CD controls for contracts and migrations

A data-owning service pipeline can run:

~~~text
Developer changes Customer Service
              |
              v
       Compile / Unit Tests
              |
              v
      Migration Test on DB
              |
              v
    Compatibility Check with
    old app + expanded schema
              |
              v
    Provider Contract Tests
              |
              v
      Event Schema Checks
              |
              v
     Integration / Replay Tests
              |
              v
     Deploy expand migration
              |
              v
       Canary application
              |
              v
      Observe and promote
~~~

Test with representative data:
- Legacy production-like data with `NULL`s and old values.
- Data written while multiple writer versions run concurrently.
- Currently deployed and supported consumer versions.
- Historical messages/events from brokers or archives.
- Large row-count schemas to evaluate locks and migration times.

### 24.1. Forward-migration and compatibility tests

Valuable tests:
1. Database migrates cleanly from version N to N+1.
2. Old app still runs on the expanded DB.
3. New app reads data accurately prior to backfill.
4. Old writers and new readers coexist safely.
5. Re-running backfills produces no corruption.
6. Rows updated mid-backfill are not overwritten.
7. Migrations on large tables stay within lock budgets.
8. App rolls back cleanly while the expanded schema stays active.
9. Legacy contracts remain satisfied by the new producer.
10. Historical events replay cleanly through new consumers.

Never treat a passing migration on an empty database as proof of production migration safety.

## 25. Observability during schema transitions

Key metrics to track:

| Group | Examples |
| --- | --- |
| Data readiness | Rows missing new fields, rows failing conversion |
| Read path | Fallback read rate to old fields, parsing error counts |
| Write path | Writes still targeting old columns, dual-write mismatches |
| Backfill | Rows/sec, checkpoints, retries, lock waits |
| DB performance | p95 query latency, slow queries, replication lag |
| API compatibility | 4xx/5xx rates, contract failures, v1/v2 usage split |
| Event compatibility | Deserialization errors, DLQ counts, active schema versions |
| Rollout | Active app versions, traffic shares, config/feature flags |
| Migration safety | DDL duration, locks held, affected row counts |
| Business correctness | Customers with malformed display names, orders missing snapshots |

Never embed individual customer or order IDs in metric labels due to high cardinality and data exposure risks. Keep detailed audit logs inside properly permissioned, retention-governed stores.

### 25.1. Base contraction decisions on evidence

Retiring legacy columns should depend on:
- Zero old app instances running.
- Zero cron jobs/queries referencing the old column name.
- Backfill verified complete under business rules.
- Zero consumer compatibility errors across an observation window.
- Rollback window superseded by newer verified releases.
- External dependencies like BI/reporting/CDC verified.

Never drop fields merely because "two weeks passed" while hidden consumers or batch jobs remain active.

## 26. Cross-team coordination while keeping independent deploys

Independent deployment does not mean zero communication between teams.

Producers/contract owners should:
- Publish proposed changes and compatibility scope.
- Maintain legacy contracts throughout compatibility windows.
- Supply migration guides and sample payloads.
- Announce deprecation timelines for breaking changes.
- Run contract tests with critical consumers.
- Track usage before contracting.
- Plan support for consumers unable to upgrade on time.

Consumers should:
- Never read producer databases directly.
- Never depend on undocumented fields outside contracts.
- Handle unknown optional fields and enum evolution per policy.
- Update contract tests when adopting new semantics.
- Maintain their own projections/adapters for custom views.
- Account for replay and retention when consuming events.

This is **contract-based coordination**, not "every team must deploy on the same day."

## 27. Common mistakes

### "Every service has its own DB, so deploys are always independent"

Not necessarily. If public APIs, event schemas, or shared models change incompatibly, consumers still face forced lockstep deploys.

### "Using Flyway gives zero-downtime migrations"

Flyway versions migrations; a `DROP COLUMN` still breaks running old code. Safety depends on rollout sequencing, DDL behavior, traffic, and compatibility.

### "Renaming a column is a tiny internal change"

True only when zero old code runs and zero consumers access the schema directly. During rolling rollouts, direct renames are usually breaking.

### "Adding `NOT NULL` in one step is harmless"

Old code unaware of the column fails `INSERT`s. Expand nullable/default per contract, backfill, and enforce afterward.

### "Schema-compatible events mean business-semantic compatibility"

False. Changing currency units, status meanings, or business policies breaks consumers even when serializers accept the payload.

### "Consumers needing data should just query the shared DB"

Creates intense schema and transaction coupling. Use APIs, events, or projections with clear ownership.

### "Dual-writing two databases is one transaction"

False without proper distributed transactions. Typically you need outbox, idempotency, reconciliation, or clear ownership transfer workflows.

### "Once backfilled, we can drop the old column"

Not necessarily, as old writers may still produce legacy values or batch jobs may still read the old column. Verify consumer and writer usage first.

### "Code rollback just means running down-migrations"

Risks losing newly written data, breaking constraints, or taking heavy locks. Keep expanded schemas intact on app rollbacks; contract in a later step.

### "Adding optional fields is guaranteed safe"

Strict consumer parsers or specialized semantics can still break. Know actual consumers and verify with tests.

### "Schema registries replace contract tests"

Registries primarily check serialization shapes and policies; contract tests and integration tests remain essential to guard business behavior.

### "A shared entities library reduces coupling"

It often forces synchronized version bumps across every service. Share explicit contracts where helpful, never internal domain persistence models.

## 28. Sample Architecture Decision Record

~~~text
Title:
  Customer Service migrates name storage from one column to new structure.

Context:
  Customer Service owns profiles; Ordering and Notification
  consume only public APIs/events.
  Multiple v1/v2 app instances coexist during rollout.

Decision:
  - Use expand-migrate-contract.
  - Expand schema with new nullable fields.
  - Bridge code supports old/new during compatibility window.
  - Batch backfill with checkpoints and optimistic locking.
  - Keep displayName API and integration event contracts stable.
  - Verify consumer contracts and event replay.
  - Drop legacy column only after zero old writers/readers remain.

Trade-offs:
  - Temporarily maintain two data forms and transition logic.
  - Extra monitoring/backfill effort.
  - Eliminates lockstep deploys and rollback failures.

Exit criteria:
  - New columns hold valid data per policy.
  - Zero legacy app/job dependencies.
  - Consumer compatibility tests passing.
  - Rollback window cleared.
  - Contract migration and backup plan ready.

Owner:
  Customer Service team.
~~~

An ADR does not replace detailed operational plans; it captures context, decisions, and exit criteria.

## 29. Checklist for independent schema evolution

Before modifying schemas:
- [ ] Identified the service owning the table/data?
- [ ] Checked whether any other service queries the table directly?
- [ ] Protected consumers with API/event/read-model contracts?
- [ ] Classified change as additive or breaking?
- [ ] Inventoried dependent app versions, batch jobs, and integrations?
- [ ] Defined old/new coexistence and compatibility windows?
- [ ] Planned schema expansion so old code keeps running?
- [ ] Tested old app versions against the expanded database?
- [ ] Planned batched/checkpointed backfills for large datasets?
- [ ] Protected concurrent writes and prevented dual-write drift?
- [ ] Tested API/event contracts against running consumers?
- [ ] Ensured event schema versions/replays meet policy?
- [ ] Checked DDL locking, disk usage, and replication lag?
- [ ] Prepared feature flags, canaries, or safe rollback paths?
- [ ] Added metrics tracking old-field usage and unmigrated rows?
- [ ] Defined clear exit criteria before dropping legacy fields?
- [ ] Assigned owners for migration, monitoring, and incidents?
- [ ] Confirmed teams can deploy on independent schedules?

## 30. Case-study exercises

### Exercise 1 — Renaming a customer name column

Customer Service renames `customer_name` to `full_name`. Ordering calls `GET /customers/{id}` for `displayName` with zero DB access.

**Question:** Must Ordering deploy when Customer renames the column?

**Hint:** No, provided the `displayName` API contract and semantics stay intact. Customer still needs expand-migrate-contract inside its DB since old and new Customer instances may coexist.

### Exercise 2 — Consumer reading tables directly

Billing runs SQL `JOIN`s against Customer's `customers` table. Customer wants to split the table into `customer_profiles` and `customer_addresses`.

**Question:** Why is independent deployment blocked?

**Hint:** Billing couples directly to internal schemas. Design stable APIs/events/projections, remove Billing's direct read access first, and only then run the breaking schema migration.

### Exercise 3 — Adding `NOT NULL` without a default

Customer adds a `NOT NULL` `preferred_language` column; v1 inserts omit it.

**Question:** What happens and how should the sequence change?

**Hint:** v1 `INSERT`s fail. Expand nullable or with semantically valid defaults; deploy new writers, backfill, verify, and enforce the constraint afterward.

### Exercise 4 — Adding an enum status to events

Payments emits a new `PaymentStatus` value `REVIEW_REQUIRED`. Consumer v1 switches over `PENDING`, `SUCCEEDED`, `FAILED` and throws on unknown values.

**Question:** Is adding an enum value always compatible?

**Hint:** No. Contracts must declare enum extensibility or consumers must roll out support before producers emit the new value.

### Exercise 5 — Backfill overwriting new edits

A worker reads a profile at 10:00, the user edits it at 10:01, and the worker runs `UPDATE` at 10:02.

**Question:** How do you prevent losing the edit?

**Hint:** Optimistic locking/versions, conditional `UPDATE`s, checkpoints, and controlled retries.

### Exercise 6 — Code rollback needed

Customer v2 hits a bug and must roll back to v1, yet the migration already ran `DROP COLUMN customer_name`.

**Question:** Why is rollback hard and what design prevents this?

**Hint:** v1 lacks the column it reads. Retain the expanded schema throughout the rollback window; drop legacy columns in a later release.

### Exercise 7 — Adding an API field

A producer adds a `locale` field. A Java consumer using Jackson strict unknown-property mode begins throwing errors.

**Question:** Why can an "additive" change still break consumers?

**Hint:** Real consumer parsers and behaviors dictate compatibility. Maintain provider contract tests or agreed policies to ignore unknown fields.

### Exercise 8 — CDC exposing the database

Analytics subscribes to raw CDC on `customers` and relies on `customer_name`. Customer wants to rename the column.

**Question:** Did using CDC eliminate coupling?

**Hint:** No, because raw table CDC exposes internal schemas. Map changes into contracted, versioned integration events or data products.

## 31. Conclusion

**Data ownership** is the foundation of independent schema evolution in Microservices. When a service truly owns its internal database/schema and other services consume only **stable API or event contracts**, table and column changes never force teams to deploy together.

For potentially breaking changes, **expand → migrate → contract** lets old and new code operate side by side across a transition window: add new structures first, migrate reads/writes and backfill in controlled batches, and drop legacy structures last. Combine this with **contract tests, event schema governance, idempotent backfills, monitoring, and rollback plans**.

Practical rule: **a data-owning service may reshape its storage freely as long as it keeps its contract promises within the published compatibility window; evolve contracts in independently deployable steps rather than hiding coupling behind synchronized releases.**
