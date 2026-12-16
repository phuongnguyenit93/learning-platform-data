# Designing Evolvable APIs and Messages

In distributed systems, components are typically developed and deployed independently. A service may change its API, a producer may add a field to an event, or a consumer may upgrade more slowly than other components. If contract changes force all consumers to update at once, services become tightly coupled through deployment timing and data versions.

Designing evolvable APIs and messages enables each side to change at its own pace while still collaborating safely. That requires understanding backward and forward compatibility, distinguishing structural changes from semantic changes, rolling out changes in phases, and testing the contracts consumers actually rely on.

Evolvability does not mean keeping every field and every version forever. The goal is controlled change: knowing who is affected, providing a transition window, monitoring legacy contract usage, and removing old parts once no consumers depend on them.

After this lesson, you will be able to:

- Distinguish backward compatibility, forward compatibility, and breaking changes.
- Assess the impact of adding, deleting, renaming, or changing the meaning of API/message fields.
- Design extensible schemas with optional fields, default values, and unknown-data handling.
- Roll out changes using the expand-and-contract strategy to avoid simultaneous upgrade requirements.
- Choose appropriate versioning, deprecation, and schema management approaches.
- Use consumer-driven contract tests and integration tests to protect compatibility.

## 1. Why Do Distributed Contracts Need to Evolve?

Suppose `OrderService` emits an `OrderConfirmed` event and `FulfillmentService` consumes it. Initially, the payload contains `orderId` and `total`. Later, the business needs to include the confirmed shipping address so the warehouse can prepare the order.

If producer and consumer always deployed simultaneously, both could change in a single release. However, in distributed systems, consumers may run multiple versions, a consumer may be down for hours, or messages may sit in a broker or be replayed days later. A new event may be read by an old consumer; a new consumer may also read events stored from a previous version.

```mermaid
flowchart LR
    P[OrderService producer] -->|OrderConfirmed v1/v2| B[Message Broker]
    B --> C1[Fulfillment v1]
    B --> C2[Analytics v3]
    B --> C3[Email v2]
```

Components do not necessarily run the same version. Contracts must therefore tolerate periods in which old and new versions coexist.

Synchronous APIs face the same issue. A provider may be called by multiple applications; you cannot assume all clients will update immediately when the provider changes. Evolvability lets providers add functionality without breaking active clients.

## 2. Distinguishing Backward Compatibility and Forward Compatibility

The two terms describe the ability of different versions to work together, though the direction of comparison must be stated clearly.

- **Backward compatibility:** a new version of a provider/schema continues to serve old consumers. For example, an API adds a response field while old clients still parse and use the fields they know.
- **Forward compatibility:** an old consumer can handle data produced by a newer version. For example, a consumer ignores unknown fields in a message instead of rejecting the whole payload.
- **Breaking change:** a change that prevents a previously valid consumer from continuing to work without modification.

| Change | Backward Compatible? | Forward Compatible? | Notes |
|---|---|---|---|
| Add an optional response field | Usually yes | Possibly, if old consumers ignore unknown fields | Depends on parser and schema rules |
| Remove a required field | Usually no | Possibly no | New consumers may lack data they need from old payloads |
| Rename a field | Usually no | Usually no | Needs a transition phase supporting both old and new names |
| Add an enum value | Possibly no | Possibly no | Consumers with exhaustive switches may fail on unknown values |
| Change unit from grams to kilograms while keeping field name | Unsafe | Unsafe | Structure stays identical, but semantics changed |
| Add a new endpoint | Usually yes | Usually yes | Does not affect old clients if old endpoints stay unchanged |

Labels like "usually yes" are not automatic guarantees. A JSON client might ignore new fields, while a strict schema-generated client might demand exact structure. Always evaluate both schema rules and actual consumer behavior.

## 3. Structural Changes vs. Semantic Changes

A contract has two aspects:

- **Structure:** field names, data types, required/optional fields, endpoints, status codes, message formats.
- **Semantics:** what a field represents, units, timing, scope, error rules, side effects, and consistency levels.

Structural changes are easy to catch with a schema diff. Semantic changes can be more dangerous because the payload still parses successfully while consumers misinterpret it.

For example, initial response:

```json
{
  "amount": 1250000,
  "currency": "VND"
}
```

If the provider changes `amount` from "pre-tax total" to "tax-included total" without changing the field name or description, clients will not notice the change yet business results diverge. Similarly, `createdAt` might change from order creation time to database commit time; the format remains a timestamp while the meaning changed.

Treat semantics as part of the contract. Document units, time zones, rounding rules, snapshot timing, statuses, and the meaning of missing data. Never reuse an old field for a new meaning simply because the data type is compatible.

## 4. Prefer Extending Contracts Safely

Additive changes are generally lower risk than breaking changes, provided consumers are designed to tolerate unknown data.

Useful guidelines:

- Add new fields as optional if old consumers can keep working when the field is absent.
- Define default values or handling rules when a field is omitted.
- Preserve types, units, and meanings of existing fields.
- Consumers should ignore unused fields rather than rejecting payloads for unknown properties, unless the contract requires strict validation.
- Producers should not begin depending on a new field from consumers until consumers are capable of supplying it.
- For enums or event types, consumers should handle unknown values gracefully, such as an `UNKNOWN` branch or controlled rejection.

For example, a response can expand from:

```json
{
  "orderId": "ord-204",
  "status": "CONFIRMED"
}
```

to:

```json
{
  "orderId": "ord-204",
  "status": "CONFIRMED",
  "estimatedDeliveryDate": "2026-12-15"
}
```

Clients that only need `orderId` and `status` continue working if they ignore the new field. New consumers can leverage the estimated delivery date once the provider starts sending it.

## 5. Optional Fields and Defaults Need Clear Semantics

Marking a field as optional does not mean its meaning when missing can be ignored arbitrarily. Define:

- Under what conditions can the field be absent?
- How does absence differ from `null`, an empty string, or `0`?
- What default should consumers use if the field is missing?
- Does that default preserve correct business semantics for old events/APIs?
- Once the field begins arriving, are consumers permitted to change behavior based on it?

For instance, `discountAmount` is absent in old events. If a consumer defaults to `0`, that is valid only if old events meant "no discount" or the system can reliably recompute it. If absence meant "unknown", defaulting to `0` loses information.

Do not overload a single value to represent multiple distinct states. You may need an explicit status field, `Optional`, a union type, or a nested object distinguishing known vs. unknown data.

## 6. Handling Unknown Fields and Enums

Consumers often outlive a single schema version or receive data created by a newer producer. Tolerating unknown fields reduces version coupling.

In JSON, many parsers allow ignoring unmapped properties. However, verify this behavior in actual configuration, especially when using schema validation or code generation. In Protocol Buffers, respect field numbers and unknown-field preservation rules; never reuse a deleted field number for another field.

Enums demand extra care. Suppose a producer sends:

```json
{ "status": "ON_HOLD" }
```

A consumer knowing only `NEW`, `CONFIRMED`, and `CANCELLED` may throw during deserialization or enter an unhandled branch. Options include:

- Provide an `UNKNOWN` fallback value and handle it safely.
- Retain the raw enum value as a string if unknown values must be stored or forwarded.
- Reject in a controlled way and route the message to a dead-letter/review queue if safe continuation is impossible.
- Clearly define which consumers must understand every value and which may ignore unknown ones.

Never turn every unknown status into `CONFIRMED` or a default state carrying business effect. Fallbacks must be safe and must not corrupt data.

## 7. The Expand-and-Contract Strategy

When renaming or restructuring a field, do not remove the old field in the same deployment that adds the new field. Use **expand-and-contract** so old and new versions coexist during the transition window.

Example renaming `customerName` to `displayName`:

```mermaid
flowchart TD
    A[1. Expand: producer supports both old and new names] --> B[2. Consumer updates to read new name, falling back to old name]
    B --> C[3. Producer starts emitting new name while keeping old name]
    C --> D[4. Monitor old consumers, confirm none read old name]
    D --> E[5. Contract: stop emitting old name in announced phase]
    E --> F[6. Clean up fallback code and old documentation]
```

The exact sequence varies by ownership and deployment setup. A safe process generally includes:

1. Expand the provider/schema to support both old and new representations.
2. Update consumers to read the new field with fallback for old data.
3. Deploy consumers before the producer begins sending only the new field.
4. Switch the producer to write/emit the new field; both fields may be emitted during transition.
5. Monitor logs, metrics, and contract tests to confirm consumers have migrated.
6. Announce deprecation and remove the old field only when no valid consumers depend on it.

For databases, the same idea applies via adding columns, dual read/write, backfill, migrating consumers, and dropping the old column. Avoid inconsistent dual-writes; if writing two fields, update them atomically or define clear reconciliation rules.

## 8. Versioning APIs and Messages

Versioning helps when changes cannot remain compatible. Yet bumping a version does not substitute for sound contract design.

Common approaches:

| Versioning Approach | Example | Appropriate When |
|---|---|---|
| URL version | `/v1/orders`, `/v2/orders` | Public APIs needing multiple explicit contracts maintained |
| Header/media type | `Accept: application/vnd.example.v2+json` | Wanting stable URLs and representation negotiation |
| Schema version in message | `schemaVersion: 2` | Consumers need to know how to interpret payloads or replay old data |
| Event type version | `OrderConfirmed.v2` | Event semantics or structure change incompatibly |
| No explicit version | Compatible extensions only | Minor changes can evolve safely under shared rules |

There is no need to create a new version for every added field. Too many versions raise deployment, documentation, testing, and support costs. Version only on incompatible changes or when distinct contracts must exist independently.

When introducing API v2, plan for v1: support window, usage metrics, deprecation notice, migration guide, and retirement criteria. Do not maintain every version indefinitely without active consumers or operational justification.

## 9. Event Messages Outlive a Single Deployment

Messages can sit in brokers, retry queues, dead-letter queues, archives, or event stores for replay. Consequently, old schemas may be read months after the producer has upgraded.

Event design considerations:

- Events describe facts that happened, so avoid retroactively changing the meaning of emitted payloads.
- New fields should be added in ways old consumers can tolerate.
- Consumers need to handle old events still remaining in queues or archives.
- If semantics must change, introduce a new event type/version rather than reinterpreting old events.
- Upcasters/adapters can convert old schemas into the current internal model during replay.
- Keep metadata such as `eventId`, `eventType`, `schemaVersion`, `occurredAt`, aggregate ID, and version when needed for ordering, deduplication, and tracing.

For example, `OrderConfirmed` v1 has only `orderId` and `total`; v2 adds `shippingAddressSnapshot`. Consumers can support both: v2 reads the address from the payload; v1 can query a legacy API or flag the record for data enrichment per migration workflow. Define behavior for v1 explicitly; never assume old events vanish right after deployment.

## 10. Consumer-Driven Contract Testing

A provider may think a change is compatible, yet an actual consumer may depend on an undocumented detail. Consumer-driven contract testing captures the parts of the contract consumers actually rely on.

A typical workflow:

1. Consumer specifies the request/response or event fields it needs.
2. Contracts are stored and shared with the provider.
3. Provider runs verification to confirm its implementation still meets those expectations.
4. CI verifies contracts whenever provider or consumer changes.
5. Old contracts are updated or retired when consumers stop using them.

Contract tests should focus on required semantics and behavior rather than locking down every response field or implementation detail. If a consumer only uses `orderId` and `status`, the contract should not fail merely because the provider adds `internalProcessingCode` which the consumer ignores.

For messages, verify schema compatibility in a registry, confirm consumers can parse new payloads, and run replay tests with old message samples. Schema validation is part of testing, not a replacement for business behavior testing.

## 11. Schema Registries and Compatibility Rules

When multiple producers/consumers share message schemas, a schema registry can store schema versions and enforce compatibility rules upon registration.

Common modes:

- **Backward:** the new schema can read data written under the old schema.
- **Forward:** the old schema can read data written under the new schema.
- **Full:** both directions are supported.
- **Transitive:** verifies compatibility against multiple prior versions, not just the immediately preceding one.

Exact names and mode details depend on the registry/serialization tool. Verify actual configuration, especially with Avro, Protobuf, JSON Schema, and default/optional rules. A schema passing compatibility checks can still alter semantics or break consumer code if enums, nullability, or parsers behave differently.

## 12. Changes That Can Break Compatibility

The following changes typically require a migration plan or a new version:

- Removing or renaming a field consumers actively use.
- Changing a data type in a way that cannot convert safely, such as string to an object with different structure.
- Turning an optional field into a required field that old producers do not send.
- Changing units, time zones, rounding rules, or field meaning.
- Changing status codes or error semantics used by clients for flow control.
- Changing ordering, atomicity, idempotency, or event emission timing.
- Adding enum values that exhaustive consumers cannot handle.
- Tightening validation so previously valid requests get rejected.

Before deploying, identify affected consumers, whether parallel support is possible, migration timelines, rollback strategies, and how old-version usage is monitored.

## 13. Deprecation and Retiring Old Contracts

Deprecation announces that an endpoint, field, or message version will cease to be supported after a specified milestone or condition. It must come with a practical plan:

- Clearly state the deprecated element and its replacement.
- Publish the timeline or support window.
- Provide migration guides and examples.
- Monitor consumers/versions still using the old contract.
- Communicate with owners of active consumers.
- Remove only when end-of-support criteria are met.
- Maintain a rollback plan if removal triggers unexpected failures.

For HTTP APIs, deprecation/sunset headers (if supported by the platform), documentation, and usage dashboards can be used. For events, remember old messages may be replayed after the producer stops emitting the old schema. Consumers may need to retain parsers/upcasters longer than the producer emits old events.

Never delete old code merely because "the new version was deployed." Require evidence that no valid consumers depend on it.

## 14. Compatibility During Multi-Version Deployments

During a rollout, old and new producers as well as old and new consumers may run concurrently. Verify all combinations that can occur.

| Producer | Consumer | Question to Verify |
|---|---|---|
| Old | Old | Existing behavior still works |
| New | Old | Can old consumers tolerate new payloads? |
| Old | New | Can new consumers read old payloads? |
| New | New | Do both sides agree on new contract and semantics? |

If the system stores long-lived messages, also verify new consumers against old archived events. On rollback, must new consumers continue working with old producers after the producer rolls back?

Canary or rolling deployments reduce risk, but only when coexisting versions are compatible. If a change breaks the contract, use parallel versions or a coordinated migration instead of rolling out gradually over an incompatible contract.

## 15. Example: Renaming `customerName` to `displayName`

Suppose an API initially returns:

```json
{
  "customerId": "cus-18",
  "customerName": "Nguyen An"
}
```

The field `customerName` needs to become `displayName` because it is a display name, not necessarily a legal name. Changing it immediately breaks old clients reading the name.

A phased migration:

**Phase 1 — Provider expands response:**

```json
{
  "customerId": "cus-18",
  "customerName": "Nguyen An",
  "displayName": "Nguyen An"
}
```

**Phase 2 — Consumer switches to reading the new field with fallback:**

```java
String name = response.displayName() != null
    ? response.displayName()
    : response.customerName();
```

**Phase 3 — Provider stops emitting the old field after monitoring usage:**

```json
{
  "customerId": "cus-18",
  "displayName": "Nguyen An"
}
```

**Phase 4 — Consumer removes fallback and provider removes legacy compatibility code.**

If old events remain stored or replayed, consumers may need to retain the ability to read `customerName` in upcasters or historical adapters longer than typical API responses.

## 16. Process for Evaluating a Contract Change

Before modifying an API or message schema, walk through these steps:

1. **Identify owner and consumers.** Who publishes the contract, who uses it, and who owns migration?
2. **Describe structural changes.** Which fields/endpoints are added, removed, renamed, retyped, or changed in optionality?
3. **Describe semantic changes.** Do units, timing, statuses, errors, or side effects change?
4. **Evaluate bidirectional compatibility.** Can old consumers read new data? Can new consumers read old data?
5. **Check parsers and schema rules.** How do unknown fields, enums, nulls, defaults, and generated clients behave?
6. **Select rollout strategy.** Can expand-and-contract be used, or are parallel versions required?
7. **Write contract tests.** Test provider and consumers with both old and new payloads.
8. **Deploy and observe.** Watch parse errors, old field/version usage rates, consumer lag, and retries.
9. **Conditionally deprecate.** Remove old contracts only with evidence that no consumers need them.
10. **Update docs and examples.** Document schemas, semantics, migrations, and support timelines.

## 17. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Assuming every field addition is safe | Strict parsers or consumer code may fail | Verify parser behavior and run real contract tests |
| Changing field meaning without renaming | Consumers parse successfully but compute wrong business results | Keep old semantics or introduce a new field/event version |
| Removing a field as soon as the producer deploys | Old consumers or event replays fail | Use expand-and-contract and monitor usage |
| Creating a new version for every minor change | Increases number of contracts to support | Prefer compatible changes and version when needed |
| Checking only schemas, ignoring behavior | Schema validates, yet consumer logic fails | Add consumer/provider contract and integration tests |
| Assuming consumers update simultaneously | Rolling deployments produce incompatible version pairs | Design for old/new coexistence during migration |
| Emitting entire entities in events | Leaks data and couples to internal models | Design payloads around event semantics and consumer needs |

## 18. Testing and Observing Evolvability

A suitable test suite may include:

| Test Type | Goal | Example |
|---|---|---|
| Schema compatibility check | Catch incompatible schema changes | CI checks new schema against supported versions |
| Consumer contract test | Confirm provider keeps fields/semantics consumer needs | Old client still reads response after a new field is added |
| Provider verification | Confirm implementation satisfies published contract | Provider returns expected status, types, and semantics |
| Cross-version test | Test old/new payloads with new/old consumers | Replay v1 event using current consumer |
| Migration integration test | Verify expand-and-contract | Both old and new fields work together during transition |
| Deprecation test/monitor | Confirm no consumers still use old contract | Dashboard shows zero requests to v1 endpoint |

In production, monitor:

- Requests/messages by schema version and client version.
- Deserialization, validation, unknown-enum, and contract-violation errors.
- Share of consumers using legacy fields or endpoints.
- Consumer lag, dead-letter rates, and replay errors.
- Error response rates after each rollout.
- Time from deprecation notice until the last consumer migrates.

Usage metrics inform when an old contract can be safely retired. Without telemetry, development teams rely on assumptions that no consumers remain, easily overlooking rarely used integrations.

## Key Takeaways

APIs and messages must evolve while multiple producer and consumer versions coexist. Distinguish backward compatibility, forward compatibility, and breaking changes; evaluate both structure and semantics. Prefer adding optional fields with clear meanings, handle unknown fields and enums safely, and never reuse an existing field name for a new meaning. For breaking changes, use expand-and-contract, versioning, and tracked deprecation instead of requiring simultaneous deployments. Contract tests, schema compatibility checks, replay tests, and telemetry verify that changes are genuinely safe. Good evolvability keeps contracts stable for consumers, allows providers to improve independently, and retires legacy components only once evidence confirms no users remain.
