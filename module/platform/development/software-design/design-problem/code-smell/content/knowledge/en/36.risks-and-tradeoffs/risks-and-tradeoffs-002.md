# Checking Impacts on Serialization, Data Mapping, and Configuration

A team refactors Customer to replace primitives with value objects, rename fields, and consolidate mapping into an adapter. Unit tests all pass. After deployment, however, the API returns different JSON than before, the ORM fails to read several old rows, and production fails to start because an environment variable changed.

This is a frequently overlooked risk when refactoring code smells: **internal structure may change, but data crossing system boundaries must still honor the contract**. Serialization, mapping, and configuration rarely show up in unit tests, yet they directly affect API consumers, databases, message brokers, storage files, and deployment environments.

This lesson belongs to the **Risks and Trade-offs** chapter of the Code Smell module. We will identify boundaries before refactoring, distinguish internal models from external schemas, verify compatibility between old and new data, protect default/null/enum semantics, and roll out configuration changes in phases.

**Renaming a class or field is not merely an internal operation if that name appears in JSON, a database, an event, a cache key, or configuration.** Before making changes, determine where data is written, read, and consumed.

## Learning Objectives

After this lesson, you can:

1. Locate serialization, mapping, and configuration boundaries related to the code being refactored.
2. Distinguish domain models, DTOs, persistence schemas, and external contracts.
3. Evaluate the impact of field renames, data types, nullability, enums, and defaults.
4. Plan compatibility when legacy data exists or consumers deploy out of sync.
5. Verify ORM mappings, JSON serialization, message schemas, and configuration bindings.
6. Design appropriate characterization, contract, integration, and migration tests.
7. Choose rollout, expand/contract, or adapters to reduce risk.

## 1. Nature of Risk at Data Boundaries

Applications exchange data with HTTP APIs/clients, databases/ORMs, event brokers, caches, import/export files, environment variables, secret stores, feature flags, batch jobs, and legacy integration systems.

A field might be just an internal property in the domain, yet become a JSON key, database column, message attribute, or config key once it crosses an adapter.

### 1.1. Data Layers Should Not Be Conflated

| Layer | Example | Who Depends on It? |
| --- | --- | --- |
| Domain model | CustomerId, EmailAddress | Business rules and use cases |
| API DTO | customer_id, email | Clients, SDKs, and API consumers |
| Persistence model | customer_id column | Database/schema and migrations |
| Event schema | customerId, emailAddress | Event consumers |
| Configuration | PAYMENT_TIMEOUT_MS | Runtime, deployment, and operators |

Layers may share similar fields without having to be the exact same class. Using one model for everything can cause internal refactoring to unintentionally alter external contracts.

### 1.2. Mapping Is an Intentional Boundary

~~~typescript
type Customer = {
  id: CustomerId;
  email: EmailAddress;
};

type CustomerResponse = {
  customer_id: string;
  email: string;
};

function toResponse(customer: Customer): CustomerResponse {
  return {
    customer_id: customer.id.value,
    email: customer.email.value
  };
}
~~~

Mapping shields the API contract from how the domain model is organized. If you delete the mapper and serialize the domain object directly, renaming a class or restructuring properties can unintentionally change the response.

## 2. Serialization: Names and Data Types Can Be Contracts

Serialization converts objects into transport/storage formats such as JSON, XML, protobuf, Avro, or binary formats. Refactoring risks include property renames, camelCase/snake_case mismatches, string-to-number/object changes, null becoming an omitted field, defaults, enum names/ordinals, date formats, currency/rate representations, and required fields.

### 2.1. Field Renames

Old API:

~~~json
{
  "customer_id": "C-101",
  "display_name": "Lan"
}
~~~

The refactored domain model might use id and name. If the serializer infers keys automatically from property names, the response could change to:

~~~json
{
  "id": "C-101",
  "name": "Lan"
}
~~~

This can be a breaking change for clients reading customer_id and display_name. Keep a DTO/mapper or declare explicit serialization names so domain renames do not alter the API.

### 2.2. Null, Missing, and Empty Are Not Equivalent

~~~json
{ "display_name": null }
~~~

~~~json
{}
~~~

~~~json
{ "display_name": "" }
~~~

Depending on the contract, null may mean the field is present with no value; missing may mean no update requested; empty is a zero-length string. In PATCH requests, missing may mean unchanged, null may mean clear, and empty may mean set to empty. Do not collapse them if the API distinguishes them.

### 2.3. Default Values Can Alter Behavior

A new property defaulting to ACTIVE may cause legacy data to be interpreted differently. A missing boolean field might be parsed as false when the domain requires Unknown.

Do not use defaults to mask missing data if missing data is an error that must be detected. Test the serializer/deserializer when fields are absent, null, or of the wrong type.

## 3. Enums and Persisted Values

Enums can be serialized as string names or numeric ordinals.

### 3.1. String Enums

~~~typescript
enum PaymentState {
  Pending = "PENDING",
  Paid = "PAID",
  Declined = "DECLINED"
}
~~~

If the database/event stores DECLINED and a refactor renames it to REJECTED, legacy data and old consumers may fail to parse. You can keep wire values stable while renaming internal symbols. Always confirm whether the serializer uses explicit values or enum member names.

### 3.2. Numeric Ordinals

If an enum is stored as an ordinal number, inserting a member in the middle can cause old values to point to different states. For persisted/external enums, prefer explicitly declared stable codes; do not rely on source order.

### 3.3. Unknown Enum Values

A consumer may receive a new enum value from a producer deployed earlier. Decide whether to reject the payload, preserve the raw value for forwarding, map to Unknown, dead-letter the message, or apply a fallback with clear semantics.

Never silently map an unknown payment status to Paid, Active, or a success state.

## 4. Database and ORM Mapping

Refactoring may change classes, constructors, or value objects in the domain while the database schema must remain intact.

Common risks:

- ORMs relying on property names silently change column mappings;
- Embedded/value objects alter column structure;
- Lazy/eager loading changes behavior;
- Nullable fields become NOT NULL;
- Enum mappings switch string/ordinal;
- Decimal precision/scale changes;
- Timezone/date types change;
- Relationship/cascade behavior changes;
- Constructors/private setters prevent the ORM from materializing entities.

### 4.1. Keep Mappings Explicit

~~~typescript
type CustomerRow = {
  customer_id: string;
  display_name: string | null;
};

function toDomain(row: CustomerRow): Customer {
  return Customer.reconstitute({
    id: CustomerId.from(row.customer_id),
    displayName: row.display_name
  });
}

function toRow(customer: Customer): CustomerRow {
  return {
    customer_id: customer.id.value,
    display_name: customer.displayName
  };
}
~~~

A mapper decouples the persistence schema from the domain representation. Renaming internal properties does not automatically rename columns.

### 4.2. Check Decimals and Units

Money may be stored as integer minor units or decimals with specific precision/scale. Refactoring from integer cents to floating-point can introduce rounding errors. A field named amount does not clarify currency or unit.

Before changing types, determine currency/minor units, rounding mode, precision/scale, null/default semantics, historical data, and how APIs/events represent amounts. Do not treat type changes as pure refactoring if persisted data changes.

### 4.3. Transactions and Write Behavior

A new mapper might save an order before its line items or alter cascades. Tests that only inspect returned objects may miss transactional changes. Integration tests should verify constraints, rollbacks, ordering, and round-trip data read back from a compatible database.

## 5. Event and Message Schemas

Events are often stored or processed asynchronously by consumers. Renaming a field, enum, topic, or event version can cause failures after the producer deploys.

~~~json
{
  "event_type": "OrderPaid",
  "order_id": "O-101",
  "amount_minor": 12500
}
~~~

If a producer changes amount_minor to a nested object amount.value, older consumers may ignore or reject messages.

### 5.1. Forward and Backward Compatibility

- Backward compatibility: new consumers can read data created by old producers.
- Forward compatibility: old consumers can process data created by new producers within schema rules.
- Full compatibility: satisfies both directions according to schema registry rules.

Do not assume adding a field is always safe. Required fields, new enums, new unions, or semantic shifts can break consumers.

### 5.2. Versioning and Dual-Read/Dual-Write

When changing schemas, you can upgrade consumers to read both old and new fields; have producers emit the new field while temporarily keeping the old field; monitor consumer adoption; retire the old field after the compatibility window; and remove fallbacks in a separate phase.

Dual-writing risks divergence between the two fields. Maintain a canonical data source, consistency tests, and a removal deadline.

### 5.3. Idempotency and Replay

Events can be replayed or processed multiple times. Mapping refactors must not accidentally alter event IDs, idempotency keys, or deduplication semantics. Test consumers receiving duplicate events and out-of-order events if the system permits them.

## 6. Configuration Is an Operational Contract

Configuration includes environment variables, secret names, feature flags, and config file keys. They are consumed by deployment pipelines, operators, or other services.

~~~text
PAYMENT_TIMEOUT_MS=3000
PAYMENT_RETRY_LIMIT=2
PAYMENT_PROVIDER=legacy
~~~

If a refactor renames PAYMENT_TIMEOUT_MS to PAYMENT_REQUEST_TIMEOUT_MS, existing deployments might not provide the new key. The app might fall back to a different default and still start successfully.

### 6.1. Map Old and New Config Keys

| Old Config | New Config | Impact to Verify |
| --- | --- | --- |
| PAYMENT_TIMEOUT_MS | PAYMENT_REQUEST_TIMEOUT_MS | Units and default |
| PAYMENT_RETRY_LIMIT | PAYMENT_MAX_ATTEMPTS | Whether first attempt counts |
| PAYMENT_PROVIDER | PAYMENT_ADAPTER | Enum values and fallback |
| CUSTOMER_CACHE_TTL | CUSTOMER_CACHE_TTL_SECONDS | Time units |
| ORDER_FEATURE_ENABLED | CHECKOUT_ENABLED | Rollout flag and default |

Names are illustrative. When renaming keys, keep aliases/deprecation if multiple deployments cannot update simultaneously.

### 6.2. Units and Data Types

Timeout 3000 could be milliseconds or seconds. Retry limit could be extra retries or total attempts. Boolean "false" remains a string if the parser does not coerce properly.

Parse config at startup, validate ranges, and fail with clear errors. Do not silently fall back for required configs.

### 6.3. Secrets and Security

When changing config keys holding secrets, do not log secret values; update secret managers and deployment manifests; verify access permissions; avoid writing secrets to snapshots/test artifacts; support rotation if applicable; and do not retain fallbacks to old secrets indefinitely.

Configuration compatibility is both an operational contract and a security boundary.

## 7. Data Migration and Phased Rollout

If refactoring alters persisted representations or external schemas, a compatibility plan is needed.

### 7.1. Expand–Migrate–Contract

1. Expand: add the new schema/field while still supporting the old field.
2. Migrate: convert historical data and update consumers/producers incrementally.
3. Verify: reconcile counts, nulls, defaults, and semantics.
4. Contract: drop the old field only after no consumers or data depend on it.

Never run destructive migrations before verifying backups, rollback/forward-fix plans, and deployment order.

### 7.2. Dual-Read

Read the new field first and fall back to the old field when not yet migrated. Explicitly define what happens if both exist with different values.

~~~typescript
function readDisplayName(row: {
  display_name_v2?: string | null;
  display_name?: string | null;
}): string | null {
  if (row.display_name_v2 !== undefined) {
    return row.display_name_v2;
  }

  return row.display_name ?? null;
}
~~~

This is illustrative only. Do not use nullish coalescing if the schema assigns different semantics to null and missing. Emit metrics on fallback record counts without logging personal data.

### 7.3. Backfill and Data Verification

Migrations must specify expected record counts, handling of null/empty/invalid values, uniqueness and foreign keys, concurrent updates, idempotency/resumability, error record detection, and completion/reconciliation criteria.

Refactoring code does not automatically ensure legacy data is valid under the new model.

## 8. Essential Compatibility Tests

| Boundary | Tests to Consider |
| --- | --- |
| JSON/API | Golden responses, schema validation, null/missing/empty, enum values |
| Database/ORM | Read old rows, write new rows, mappings, constraints, transactions |
| Event/message | Schema compatibility, unknown fields/enums, replay/idempotency |
| Config | Missing keys, legacy aliases, defaults, types, ranges, units |
| Cache | Key format, value serialization, TTL, and versioning |
| File import/export | Headers, encoding, date/decimal formats, optional columns |
| External SDK | Request mapping, response mapping, error translation |

### 8.1. JSON Contract Tests

~~~typescript
it("keeps the public customer response shape", () => {
  const response = toResponse(customerFixture);

  expect(response).toEqual({
    customer_id: "C-101",
    display_name: "Lan"
  });
});
~~~

Expected output must reflect the published API contract. If multiple schema versions exist, test every supported version.

### 8.2. Legacy Data Tests

Use representative fixtures from old schemas or migration test databases. Verify deserialization/materialization and post-load behavior, not just mappers on fresh in-memory objects.

### 8.3. Config Tests

~~~typescript
it("accepts the legacy timeout key during migration", () => {
  const config = parsePaymentConfig({
    PAYMENT_TIMEOUT_MS: "3000"
  });

  expect(config.timeoutMs).toBe(3000);
});
~~~

Add cases for the new key, both keys present, missing key, unparseable values, and out-of-range values. If aliases have precedence rules, test precedence explicitly.

## 9. Example: Refactoring Value Objects While Preserving API and Database

Suppose the domain changes from:

~~~typescript
type CustomerBefore = {
  customerId: string;
  email: string;
};
~~~

to:

~~~typescript
type CustomerAfter = {
  id: CustomerId;
  email: EmailAddress;
};
~~~

There is no need to change external JSON or database columns. Keep DTO and row mappings:

~~~typescript
type CustomerDto = {
  customer_id: string;
  email: string;
};

type CustomerRow = {
  customer_id: string;
  email_address: string;
};

function toDto(customer: CustomerAfter): CustomerDto {
  return {
    customer_id: customer.id.value,
    email: customer.email.value
  };
}

function toRow(customer: CustomerAfter): CustomerRow {
  return {
    customer_id: customer.id.value,
    email_address: customer.email.value
  };
}
~~~

Verify that API responses retain old keys/formats; database columns map accurately; old rows materialize cleanly; validation does not unexpectedly reject historical data; event consumers continue receiving supported schemas; and configs/serializers do not depend on internal property names.

If the actual goal is to change the API/schema, that is a contract migration, not merely internal refactoring. It requires versioning, deprecation, consumer coordination, and a rollout plan.

## 10. Common Mistakes

- Serializing domain entities directly so property renames change the API.
- Reusing a single class for domain, database row, and API response, coupling lifecycles.
- Changing enum ordinals, causing historical data to point to different states.
- Collapsing null, missing, and empty, causing PATCH to unintentionally erase data.
- Changing defaults without checking legacy data, altering semantics.
- Renaming config keys without aliases, causing deployments to fall into dangerous defaults.
- Mappers silently trimming, lowercasing, or shifting timezones, losing information.
- Running destructive migrations too early, breaking unmigrated consumers.
- Testing only in-memory objects without testing real serializers/ORMs/schemas.
- Assuming code rollback automatically reverses migrations or already-emitted events.

## 11. Risk Assessment Process Before Refactoring

1. Inventory boundaries: JSON/API, database, events, cache, files, config, and external SDKs.
2. Trace producers/consumers: who writes, who reads, which versions are running, out-of-repo consumers.
3. Document current schemas: field names, types, nullability, defaults, enum values, units, and date formats.
4. Identify planned changes: domain renames, value objects, mappers, serialization rules, or external contracts.
5. Classify compatibility: backward, forward, full, or breaking change.
6. Write contract tests, integration tests, old-data fixtures, config parsing, and failure cases.
7. Choose rollout: adapters, aliases, expand–migrate–contract, versioning, or coordinated deployment.
8. Add observability: monitor fallbacks, parse failures, and consumer errors without logging sensitive data.
9. Remove legacy paths only after verifying no consumers/data need them.
10. Reconcile after deployment: read back data, inspect events/APIs, and monitor errors.

## 12. Case Exercises

### Exercise A — Property Rename Alters API Key

A domain class renames displayName to name. The serializer infers keys automatically and legacy clients fail to read responses.

**Analysis direction:** Separate a DTO or declare explicit wire names. Add contract tests and only version the API if the external contract genuinely needs to change.

### Exercise B — ORM Cannot Materialize Value Object

A refactor replaces a string field with EmailAddress having a private constructor. The ORM fails to construct entities from old rows.

**Analysis direction:** Use an appropriate persistence mapper/factory or converter. Test materialization against a real schema; do not make domain constructors public merely to satisfy the ORM if doing so breaks invariants.

### Exercise C — Enum Persisted as Ordinal

A team inserts Refunded into the middle of PaymentStatus. Legacy rows with ordinal 2 are now interpreted as a different status.

**Analysis direction:** Audit stored data, migrate to explicit stable values, and run a reconciled migration. Do not merely reorder source code and deploy.

### Exercise D — Null Turned into Empty

A PATCH API previously used null to clear and missing for unchanged. A mapper refactor collapsed both into an empty string.

**Analysis direction:** Restore all three distinct semantics; test missing/null/empty and verify no unintended data erasure occurs.

### Exercise E — Changing Timeout Config

New code reads PAYMENT_REQUEST_TIMEOUT_MS, while older deployments only supply PAYMENT_TIMEOUT_MS.

**Analysis direction:** Support a temporary alias, define precedence, update deployment/secret configuration, validate units, and monitor fallback usage before removing the old key.

### Exercise F — Slow-Deploying Event Consumer

The producer changes amount_minor to a nested amount object, while an older consumer is still running.

**Analysis direction:** Add schema versioning or time-bounded dual-read/dual-write. Verify consumer compatibility and retire the old field only after confirming adoption.

### Exercise G — New Default Changes Legacy Records

A missing isVerified field in older rows is deserialized as true under a new default.

**Analysis direction:** This is a dangerous semantic change. Use an Unknown state/explicit migration or a domain-safe default; test records missing the field.

### Exercise H — Changing Decimal to Floating Point

Money is refactored from decimal to JavaScript number to simplify code.

**Analysis direction:** Check precision, currency, rounding, and persisted representation. Do not use floating point for money if rounding errors can occur; consider integer minor units or a decimal type.

### Exercise I — Cache Key Changes

Renaming a domain type changes cache keys, causing a 100% cache miss and a traffic spike.

**Analysis direction:** Treat cache keys as operational contracts. Support reading old keys during transition, version keys, or accept planned invalidation with capacity review.

### Exercise J — Migration Ran, Code Rolled Back

The schema already dropped an old column, yet the new release must roll back to an old binary that still reads that column.

**Analysis direction:** Source rollback is insufficient. Use expand–contract so old and new binaries work together during rollout; if already destructive, a forward-fix/restore per data recovery plan may be required.

## 13. Review Checklist

- Have all serialization, persistence, event, cache, file, and config boundaries been listed?
- Are domain models serialized directly as external contracts?
- Do field names/types/nullability/defaults change?
- Do enums use strings or ordinals; are persisted values stable?
- Have ORM mappings and database columns been verified?
- Do decimals, currencies, timezones, and date formats preserve semantics?
- Are missing, null, and empty distinguished?
- Are old consumers and skewed-version deployments compatible?
- Is there a plan for config aliases, precedence, units, and secret rotation?
- Are there old-data fixtures and integration/contract tests?
- Is the migration idempotent, resumable, and reconciled?
- Is source rollback safe with respect to schemas, events, and side effects?
- Is there a clear removal deadline and owner for compatibility paths?

A pull request review comment could read:

> **Signal:** Customer refactor converts strings to value objects and renames properties.
>
> **Risk:** serializers/ORMs may alter JSON keys or column mappings; existing records and current clients may become incompatible.
>
> **Suggestion:** keep explicit DTOs and persistence mappers; use converters/factories for value objects; do not change wire keys in this refactor.
>
> **Verification:** JSON contract tests, integration tests reading old rows/writing new rows, enum/null/default tests, and config binding tests.
>
> **Rollout:** if schema/API genuinely must change, use versioning or expand–migrate–contract with monitored consumer adoption.
>
> **Criteria:** domain improves while supported external data contracts and behavior remain intact.

## Conclusion

Refactoring can make internal code cleaner yet still cause failures if it alters serialization, mapping, or configuration without recognizing them as boundary contracts. Field names, enums, nulls/defaults, units, date formats, ORM mappings, and config keys may all be depended upon by consumers or historical data.

Trace where data is written and read, separate domain models from DTOs/persistence schemas when needed, write contract/integration tests, and use compatible rollouts. For schema changes, consider expand–migrate–contract; for config renames, time-bounded aliases and startup validation; for enums, stable explicit values.

**A safe refactoring preserves data meaning across every supported boundary while allowing internal structure to evolve independently.**
