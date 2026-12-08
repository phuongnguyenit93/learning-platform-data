# Message Schema Governance and the Role of Schema Registry

## 1. Why Is Schema Governance Needed When Services Exchange Messages?

In a microservices architecture, services commonly exchange events or commands over Kafka, RabbitMQ, Pulsar, queuing systems, or internal buses. One service emits messages and multiple services consume them on independent deployment schedules.

For example, when a customer places an order:

- Ordering Service emits an `OrderPlaced` event.
- Inventory Service uses the order data to reserve stock.
- Notifications Service uses reference details to send a confirmation.
- Analytics Service updates reports.
- An old consumer may still run a program version deployed last month.

Initially the producer sends:

~~~json
{
  "eventId": "evt-100",
  "eventType": "OrderPlaced",
  "orderId": "ORD-1001",
  "customerId": "CUS-17",
  "totalAmount": 500000
}
~~~

Later, the Ordering team adds a `currency` field, renames `totalAmount` to `amount`, or switches currency units from VND to cents. Without conventions and contract governance tooling, some consumers may fail decoding; others keep processing yet misinterpret the data, which is often far more dangerous than a parse error.

A **schema** describes the exchanged data shape and types. A **Schema Registry** is a component that stores, identifies, publishes, looks up, and checks compatibility rules for versioned schemas. It supports controlled independent deployment of producers and consumers.

However, distinguish clearly:

- Schemas describe **message syntax and structure**.
- Business contracts also cover **meaning, emission conditions, ownership, ordering, replayability, and error handling**.
- A registry helps coordinate schemas, yet **does not automatically guarantee** that every change is business-correct, every client is compatible, or messages are delivered/consumed exactly once.

### Learning Objectives

After this lesson you will be able to:

1. Distinguish schema, message contract, event version, schema ID, subject, and schema version.
2. Explain why Schema Registries exist in asynchronous systems.
3. Read Avro, Protobuf, and JSON Schema examples and identify changes that can cause compatibility failures.
4. Distinguish `BACKWARD`, `FORWARD`, `FULL`, `NONE`, and transitive variants per registry rules.
5. Plan producer/consumer rollouts when adding, removing, or changing fields.
6. Understand how serializers/deserializers interact with registries and schema IDs.
7. Design schema governance: ownership, CI, reviews, compatibility checks, security, observability, and incident response.
8. Recognize registry limits regarding semantic changes, idempotency, duplicate events, ordering, and historical replays.

## 2. What Is a Schema, and How Does It Differ from a Message Contract?

### 2.1. Schema: Data Structure

A schema typically describes:

- Message type name, namespace, and version conventions.
- Fields and data types: `string`, `integer`, `decimal`, `boolean`, `array`, `record`, `enum`, `union`, `message`.
- Which fields are required, optional, nullable, or have defaults.
- Wire field identifiers, such as Protocol Buffers tag numbers.
- Value and format constraints like enums, patterns, bounds, or logical types.
- Nested structures and references to other schemas.

For example, a schema can enforce that `amount` is a `long` integer and `currency` is a `string`. Yet if the schema omits full conventions, consumers still might not know whether `amount` is in **VND, cents, or minor units**.

### 2.2. Message Contract: Structure Plus Semantics and Operations

A **message contract** combines the schema with rules:

| Component | Questions to Answer |
| --- | --- |
| Ownership | Who owns the event, schema, and business definition? |
| Trigger | When is the producer allowed to emit the event? |
| Business semantics | Does `OrderPlaced` mean order persisted, funds captured, or accepted for processing? |
| Payload | What does each field mean, in what unit, and can it be missing/`null`? |
| Identity | How are `eventId`, `aggregateId`, `correlationId`, and idempotency keys used? |
| Ordering | Within what scope are events for the same order kept ordered? |
| Delivery | Can messages arrive as duplicates, late, or out of order? |
| Privacy | Which data must never be sent onto the bus or into logs? |
| Compatibility | Which changes are permitted while old consumers still run? |
| Lifecycle | Are there replay, retention, deprecation, and schema sunset policies? |

Thus, a schema registry is essential in many systems, yet it is only **one part of contract governance**.

### 2.3. Events Are Not Commands

An **event** announces a fact that has already happened: `OrderPlaced`, `PaymentSucceeded`, `StockReserved`. Names are typically past-tense, and one producer holds authority to publish that fact.

A **command** requests an action: `ReserveStock`, `CreateShipment`, `ChargePayment`. The consumer may accept or reject it; a command does not prove the action has taken place.

Both events and commands need clear schemas. Still, their semantics and processing responsibilities differ. Changing `ReserveStock.quantity` from "item count" to "carton count" can cause business bugs even though the schema remains `integer`.

## 3. Why Is Manual Schema Management Hard at Scale?

Consider a Kafka topic `orders.events` with consumers:

~~~mermaid
flowchart LR
    O[Ordering Service Producer] --> T[(orders.events)]
    T --> I[Inventory Consumer]
    T --> N[Notifications Consumer]
    T --> A[Analytics Consumer]
    T --> F[Fraud/Risk Consumer]
~~~

Not every consumer updates at the same time. One consumer runs an older stable version; another pauses for days and then replays messages from an old offset. A change letting new consumers run may break old consumers reading new messages; a change working on new data may fail to read history.

If teams only share a sample JSON file in chat, the organization lacks:

- Unified identity for which schema is actively in use.
- Tracking of which schema versions were approved.
- Automated rules blocking compatibility-breaking changes.
- A reference store for serializers/deserializers to look up writer/reader schemas.
- History and audit trails of who registered schemas, when, and in what scope.
- Clear access permissions/ownership for schemas shared across teams.
- A mechanism linking exact schemas to live message payloads in flight.

A Schema Registry addresses these needs, depending on the product and integration level. Some ecosystems use a central registry; some manage versioned schema artifacts in Git with CI; large systems often combine both.

## 4. What Does a Schema Registry Do?

A typical registry can provide:

1. **Schema storage:** stores Avro, Protobuf, JSON Schema, or other supported formats.
2. **Identification:** assigns each schema an ID or reference used during encoding/decoding.
3. **Version grouping:** manages schema versions under a subject or equivalent structure.
4. **Lookup:** lets clients or tools fetch schemas by ID or subject/version.
5. **Compatibility rules:** checks whether registering a new version violates the chosen compatibility policy.
6. **Reference management:** supports interdependent schemas in certain formats/ecosystems.
7. **Governance APIs:** allows validating, registering, listing versions, configuring policies, and setting permissions depending on the product.
8. **Serializer/deserializer integration:** client libraries can embed schema references in payloads or headers, look up, and cache schemas.
9. **Operational tracking:** audits, metrics, dashboards, or registration metadata depending on implementation.

A registry **is not by default** a message broker and usually does not store individual business messages. The broker stores message data per retention/partitions; the registry stores **schema definitions and governance metadata**. Message durability still depends on the broker and its storage.

### Role Diagram

~~~mermaid
flowchart TB
    D[Git / .avsc .proto .json] --> CI[CI contract validation]
    CI --> R[(Schema Registry)]
    P[Order Producer + Serializer] --> R
    P --> K[(Message Broker)]
    K --> C[Consumers + Deserializers]
    C --> R
~~~

Arrows to the Registry denote registration, lookup, or schema synchronization; **not every message passes through the Registry**. Serializers typically cache schema IDs or schema bodies. Consumers can also cache looked-up schemas, reducing network traffic to the registry.

## 5. Distinguishing Subject, Schema ID, Schema Version, and Event Version

These terms have distinct meanings and are easily confused on dashboards.

| Term | Meaning | Illustrative Example |
| --- | --- | --- |
| Message/event type | Business event kind | `OrderPlaced` |
| Schema | Definition of structure and data types | Avro record `OrderPlaced` |
| Subject (registry-dependent) | Namespace managing a list of schema versions | `orders.events-value` |
| Schema version | Sequential registration number within a subject | `version 3` |
| Schema ID | Registry identifier used to look up a schema | `ID 418` |
| Event contract version | Contract version defined by domain/API convention | `shop.order.v2` |
| Topic/queue | Destination where messages are emitted and consumed | `orders.events` |
| Producer version | Deployed software version sending messages | `ordering-service:2.8` |
| Consumer version | Deployed software version reading messages | `analytics-service:1.6` |

For example, the same schema ID may be referenced in multiple places depending on registry design. **Schema version within a subject is not synonymous with `eventVersion` written inside a payload**; the two can evolve at different cadences.

In the Confluent Schema Registry ecosystem, subjects and schema IDs follow specific conventions; other ecosystems use names, namespaces, groups, artifact IDs, or different reference mechanisms. In design docs, specify **which registry, which API, and which encoding** rather than assuming all products behave identically.

### Why Not Just Write `eventVersion=2` in JSON?

A payload field like `eventVersion` helps applications understand business rules and route when needed. However, by itself it does not provide:

- A centralized schema store queryable by ID.
- Compatibility checks prior to publishing.
- Typed client code generation mechanisms.
- Permission rules controlling who may publish schemas.
- Change histories and consumer compatibility tests.

Small systems may only need Git + JSON Schema + CI; a Registry adds value as the number of producers/consumers and rate of change grow.

## 6. Schema Example Using Apache Avro

Avro is a binary data format with a schema model. Schemas can be declared in JSON; producers and consumers must follow schema resolution rules when reading/writing.

Initial `OrderPlaced` example:

~~~json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "shop.order.events",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "customerId", "type": "string"},
    {"name": "totalAmount", "type": "long"},
    {"name": "occurredAt", "type": "string"}
  ]
}
~~~

Later the producer wants to add `currency`. A common technique is adding a field with a default so **new readers can read old messages** lacking the field:

~~~json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "shop.order.events",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "customerId", "type": "string"},
    {"name": "totalAmount", "type": "long"},
    {"name": "occurredAt", "type": "string"},
    {"name": "currency", "type": "string", "default": "VND"}
  ]
}
~~~

In Avro schema resolution, a default lets the **reader** supply a value when an older writer schema omitted the field. It does not mean producers automatically populate `currency` for every message or across other formats/serializers. A default of `"VND"` is business-valid only if historical messages truly used that currency; if multiple currencies ever existed, defaulting to VND corrupts data.

Cases to watch for:

- A new reader reading data written by an old writer: must handle new fields absent in the old writer.
- An old reader reading data written by a new writer: readers can ignore fields added by the new writer per appropriate Avro rules.
- Renaming fields, incompatible type changes, or meaning shifts can still break schema resolution or semantics.
- A nullable Avro field uses a union with `null`, typically requiring a declared default and union branch order matching the schema.
- Decimal/monetary data should specify representation and precision/scale clearly, avoiding floating-point numbers for money.

### Example: Turning `amount` into Decimal

If the business needs multi-currency, do not arbitrarily interpret `500000` as VND or cents. Use a decimal logical type with appropriate precision/scale, or an integer representing minor units paired with `currency` and documented rules. This is a contract decision, not just a type swap.

## 7. Schema Example Using Protocol Buffers

Protobuf is widely used in gRPC and can also encode messages on brokers. With Protobuf, **field numbers/tags** are a critical part of the wire contract.

~~~proto
syntax = "proto3";
package shop.order.events.v1;

message OrderPlaced {
  string event_id = 1;
  string order_id = 2;
  string customer_id = 3;
  int64 total_amount_minor = 4;
  string currency = 5;
  string occurred_at = 6;
}
~~~

Rules:

- **Never change the meaning of field tag 4** from minor units to thousands of units while keeping the same tag and contract.
- **Never reuse deleted tags.** Use `reserved` for removed field names/numbers.
- **Never change types arbitrarily**, as incompatible changes cause misreads or data corruption.
- **Never use enum value 0** to signify a "definite success" business state when absence/defaults yield `0`.
- When needing to distinguish absent fields from defaults, use presence mechanisms like `optional`/`oneof` as appropriate.

Example when removing an old field:

~~~proto
message OrderPlaced {
  string event_id = 1;
  string order_id = 2;
  reserved 3;
  reserved "customer_id";
  int64 total_amount_minor = 4;
  string currency = 5;
  string occurred_at = 6;
}
~~~

The `reserved` example shows tag-protection syntax. It **does not by itself prove** `customer_id` is safe to remove: you must still check whether consumers depend on it, audit needs, and privacy policies. Depending on registry compatibility rules, removing a field may also be rejected by the policy.

**Protobuf schema compatibility and business compatibility are not the same.** Two codebases that both compile cleanly can still misbehave when new enum values appear or a field changes meaning.

## 8. JSON Schema Example

A JSON event can also be governed with JSON Schema.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "title": "OrderPlaced",
  "properties": {
    "eventId": {"type": "string", "minLength": 1},
    "orderId": {"type": "string", "minLength": 1},
    "customerId": {"type": "string"},
    "amountMinor": {"type": "integer", "minimum": 0},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"}
  },
  "required": ["eventId", "orderId", "amountMinor", "currency"],
  "additionalProperties": false
}
~~~

This example illustrates schema validation, not a universal prescription for every `OrderPlaced`. Setting `additionalProperties: false` strictly controls extra fields, yet it can also cause old consumers/validators to reject payloads when a producer adds a new field. That trade-off directly affects contract extensibility.

Depending on the registry and implementation, JSON Schema compatibility checks may have distinct rules for required fields, optional properties, complex combinators, and keywords. Never apply conclusions from Avro or Protobuf mechanically to JSON Schema.

### Notes on JSON Schema and JSON Data

- JSON Schema validates/describes data; it does not alter how JSON travels across a broker.
- Plain JSON messages may omit a schema ID. Registry integrations must define how clients locate schemas.
- Some serializers pair a schema ID with JSON payloads via custom framing; that is a library/product convention, not an inherent property of all JSON events.
- Schema validation can block malformed messages, yet cannot verify a payment actually succeeded based solely on a `status` field.

## 9. Compatibility: What Must Be Compatible with What?

In asynchronous systems, there is always a **writer schema** (used by the producer when writing) and a **reader schema** (used by the consumer when reading/interpreting). Saying "schema v2 is compatible with v1" without stating direction easily leads to broken rollouts.

Practical definitions:

- **Backward compatibility:** consumers/readers using the new schema can read data written under the old schema. In some ecosystems, `BACKWARD` checks the new schema against the previous schema.
- **Forward compatibility:** consumers/readers using the old schema can read data written under the new schema.
- **Full compatibility:** supports both compatibility directions.
- **None:** the registry enforces no compatibility constraints under this policy. This does not guarantee changes are safe.
- **Transitive:** checks the new schema against **all relevant prior versions** in the subject, rather than just the single most recent prior version.

Read the documentation of your specific product because compatibility evaluation depends on **schema format**, transformations, subject naming, and version history.

### Intuition Table

| Mode | Supported Direction Pair | Typical Implication |
| --- | --- | --- |
| `BACKWARD` | New reader reads old writer | Suits upgrading consumers first before replaying old data |
| `FORWARD` | Old reader reads new writer | Crucial when producers upgrade before old consumers |
| `FULL` | Both new/old readers and old/new writers | Creates a more flexible transition window |
| `BACKWARD_TRANSITIVE` | New reader reads every stored prior writer | Useful for long-history replays |
| `FORWARD_TRANSITIVE` | Every old reader version reads new writer | Useful when very old consumers remain active |
| `FULL_TRANSITIVE` | Both directions across all historical versions | Strictest; limits permissible schema changes |
| `NONE` | No policy-enforced compatibility checks | Use only with explicit migration/consumer plans |

These are **conceptual semantics**. Products may name policies or add rules differently. Never treat this table as a promise that any given change will be accepted across every format.

### Reading "Transitive"

Suppose schemas v1, v2, and v3 exist, and we are registering v4:

~~~text
Non-transitive:
    v4 is checked against v3 per policy.

Transitive:
    v4 is checked against v1, v2, and v3 per policy.
~~~

Even if v4 is compatible with v3, v4 might fail against v1 records persisted in older logs. If consumers can replay messages from years ago, transitive modes are worth considering.

## 10. Rollout Example: Adding a New Field

Initially the system has `OrderPlaced` v1:

~~~json
{
  "eventId": "evt-1",
  "orderId": "ORD-1001",
  "amountMinor": 500000
}
~~~

We want to add `currency` and support multiple currencies in the future.

### Safe Evolution Path

1. **Lock down new semantics:** `amountMinor` is in the minor units of `currency`, or another clearly defined unit.
2. **Audit history:** did past events truly always use VND? If not, never slap on a `"VND"` default and assume data is accurate.
3. **Update contract:** add the field in a way compatible with target consumers.
4. **Check registry:** does the new schema pass the compatibility policy against target versions?
5. **Update consumers:** support the new field and handle old records cleanly.
6. **Deploy needed consumers/adapters:** ensure running consumers understand post-change messages.
7. **Deploy producer:** emit events under the registered schema.
8. **Observe:** watch deserialization errors, DLQs, lag, and business metrics.
9. **Migration/backfill:** if historical data needs correction, run a dedicated strategy and record provenance.

Using `BACKWARD` while upgrading the producer first can still break old consumers, because backward only promises new readers can read old writers. For a new producer to work with old readers, ensure **true forward compatibility** and verify consumer behavior.

### Case Requiring Monetary Meaning Changes

Suppose `totalAmount` v1 meant "whole VND," while v2 wants "USD cents." That is a **semantic breaking change**. Even if the tag/type stays `long`, the registry may miss it because structure is unchanged. Handle this safely with a new field and definition, or a new event/contract version with an explicit migration, rather than silently reinterpreting old data.

## 11. Relationship Between Compatibility Mode and Deployment Order

There are two separate questions:

1. **Does the registry allow registering the new schema?**
2. **Do running consumers actually read and process the new payload properly?**

Checking one does not answer the other.

### Consumer-First Pattern

- Deploy new consumers able to understand the new schema/field.
- Ensure they still read old events.
- Afterward, deploy the producer emitting messages with the new field.
- Retain old-data support long enough for retention/replay needs.

This pattern is usually favorable for additive contract changes, though it does not exempt verifying that old readers still work if any remain.

### Producer-First Pattern

- New producer emits the new schema while old consumers are still running.
- Must guarantee old consumers handle new messages cleanly.
- When safe, consumers update incrementally.

This pattern demands solid **forward compatibility** or old consumers ignoring new fields without causing semantic breaks.

### Dual Publish / Parallel Versions

For incompatible changes, the producer can temporarily emit two event types or two versioned topics/subjects during migration. This has costs:

- Must prevent consumers from double-processing equivalent versions.
- Must set a retirement plan, support window, and telemetry showing remaining consumers.
- Must ensure the source data generates both representations consistently per policy.
- May require schema aliases/references or boundary adapters to preserve compatibility.

**Never treat dual publishing as free.** It lowers risk for old consumers at the expense of operational complexity and duplicate handling.

## 12. How Are Schema IDs Used During Serialization/Deserialization?

A typical flow with registry-integrated serializers:

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant R as Schema Registry
    participant B as Broker
    participant C as Consumer

    P->>R: Register / Lookup writer schema
    R-->>P: Schema ID
    P->>P: Serialize payload + schema reference
    P->>B: Publish message bytes
    B-->>C: Deliver bytes
    C->>C: Extract schema reference
    C->>R: Fetch schema by ID if not cached
    R-->>C: Writer schema
    C->>C: Decode with reader expectations
~~~

**Brokers usually do not query the Registry per message.** Lookups happen inside producer/consumer serializers/deserializers or a separate validation pipeline depending on design. Clients typically cache schemas to minimize round trips.

### Confluent Ecosystem Framing Example

Some serializers compatible with the **Confluent wire format** prepend a magic byte and a schema ID to identify the schema—commonly an initial byte followed by a 4-byte schema ID in the format's byte order, followed by encoded payload bytes. Protobuf adds message index metadata per that format's spec.

**Do not treat this as a standard of Kafka or all registries.** Kafka simply stores key/value bytes; serializer libraries choose representations. Other registries or configurations use different encodings, headers, or ID strategies. Consumers must use a deserializer matching the exact wire format chosen by the producer.

### Does the System Stop If the Registry Fails?

Depends on clients and caches:

- Producers with cached schema IDs may continue sending per policy if no registry call is required.
- Consumers with cached writer schemas may continue decoding already-seen IDs.
- Producers or consumers encountering an unknown schema may need to contact the Registry.
- Registering a new schema fails when the Registry is unreachable or permissions are lacking.
- Clients configured to verify against the Registry on every message face wider impact.

You cannot conclude "Registry down stops all messages" or "Registry down has zero impact" without knowing serializers, caching, ACLs, and deployment paths.

## 13. Subject Naming and Compatibility Check Scope

In registries that use **subjects**, each subject typically represents a stream of schema versions checked under one compatibility policy. Choosing the right subject matters because it decides **which schemas must be compatible with each other**.

In Confluent-style usage, common strategies include:

| Strategy | Idea | Scenario |
| --- | --- | --- |
| `TopicNameStrategy` | Subject derived from topic plus key/value, e.g., `orders.events-value` | One schema family/value contract per topic |
| `RecordNameStrategy` | Subject by fully-qualified record name | Multiple record types in one topic with per-record versioning |
| `TopicRecordNameStrategy` | Combines topic and fully-qualified record name | Separating contracts per record type within a specific topic |

These are **strategy names from a specific ecosystem**, not mandatory concepts in every registry. When a broker topic carries multiple event types, a naive subject-per-topic forces unrelated message types into an unwanted shared compatibility history. Conversely, per-record subjects increase the number of contract streams to manage and require consumers to route message types properly.

### Example

~~~text
Topic: orders.events
Record A: shop.order.OrderPlaced
Record B: shop.order.OrderCancelled

Topic-oriented subject:
  orders.events-value

Record-oriented subjects:
  shop.order.OrderPlaced
  shop.order.OrderCancelled
~~~

If `orders.events` holds multiple event types, decide how consumers distinguish types—via metadata, fully-qualified record names, `oneof`/unions, or routing conventions. Never switch subject naming strategies in production without checking wire formats, serializers, registry history, and downstream dependencies.

### Key Schemas and Value Schemas

Kafka messages have a **key** and a **value**. Both can have separate schemas. Keys typically govern partitioning, ordering, and log compaction.

Example:

~~~text
key   = orderId ("ORD-1001")
value = OrderPlaced(orderId, customerId, amountMinor, ...)
~~~

Changing the key type from string to record or changing key meaning from `orderId` to `customerId` can route events for the same order to different partitions, disrupting ordering. **Registry key schema checks do not replace evaluating partitioning semantics.**

## 14. Contract Version Is Not Schema Version

A producer can add an optional field in schema v5 while keeping the same `OrderPlaced` v1 business contract. Conversely, a semantic breaking change can require event contract v2 despite minimal structural change.

Distinguish:

- **Schema version**: a revision registered in a subject's history.
- **Event type/version**: the communication identity teams define and commit to.
- **Software version**: deployed service build version.
- **Broker offset**: message position in a partition log, not a schema version.
- **Database schema version**: producer's internal storage layout, not a public event contract.

Do not rename an event `OrderPlacedV2` for every tiny field addition. Yet never cram two distinct semantics into one event type merely because serializers still decode it.

## 15. Data Correctness: Syntax Differs from Semantics

A schema may allow:

~~~json
{
  "eventType": "PaymentSucceeded",
  "orderId": "ORD-1001",
  "amountMinor": 0,
  "currency": "VND"
}
~~~

If the schema only enforces non-negative integers on `amountMinor`, this message is structurally valid. Yet is `PaymentSucceeded` with `amount=0` valid? That depends on **payment rules**: free orders, vouchers, or zero-charge cases, and whether the event name accurately reflects semantics.

Schema Registries typically **cannot verify**:

- Whether funds were genuinely confirmed by the provider.
- Whether `paymentId` belongs to the right `orderId`.
- Whether the event was emitted before or after transaction commit.
- Whether an order emitted `PaymentSucceeded` twice.
- Whether a reservation is still active or expired.
- Whether the amount matches the locked payment quote.
- Whether the user/service is authorized to access the data.

Combine domain validation, transactions, authorization, idempotency, event outboxes, consumer state machines, and monitoring. **Schema validity is often necessary, never sufficient for business correctness.**

## 16. Implementing a Schema Governance Pipeline in CI/CD

Schemas can live alongside source code or in a dedicated contract repository, for example:

~~~text
contracts/
  orders/
    order-placed-v1.avsc
    order-cancelled-v1.avsc
  payments/
    payment-succeeded-v1.proto
  shipping/
    shipment-created.schema.json
~~~

These paths are illustrative. Whether using a monorepo or multi-repo, the core principle is **reviewed, reproducible contract artifacts**.

### Proposed Pipeline

~~~mermaid
flowchart TD
    PR[Pull Request changing schema] --> L[Lint / Parse / Format]
    L --> C[Compatibility Check vs registry/baseline]
    C --> T[Producer / Consumer Contract Tests]
    T --> S[Security / PII / Ownership Review]
    S --> M[Merge when policy passes]
    M --> D[Register schema per environment]
    D --> R[Deploy consumers/producers per rollout plan]
    R --> O[Monitor errors / lag / business outcomes]
~~~

### Step 1: Syntax Checks

- Do Avro/Protobuf/JSON Schema files parse cleanly?
- Are any field/tag numbers duplicated or violating rules?
- Do field names, enums, namespaces, and types follow conventions?
- Do schema references/dependencies exist?

### Step 2: Compatibility Checks

- Which subject is the PR modifying?
- What is that subject's compatibility mode?
- Checking against the immediate predecessor or full history?
- Are older schemas still replayed?
- Is migration or dual-format support required?

### Step 3: Contract Testing

- Can the producer emit valid messages matching the registered schema?
- Can old consumers read new messages properly?
- Can new consumers read historical data encoded with old writer schemas?
- Do optional/unknown/default fields or new enums alter logic?
- Do deserializers handle unknown schema IDs and registry outages safely?

### Step 4: Semantic and Privacy Review

- Does a new field introduce PII or secrets?
- Do currency units or timezones change?
- Does the event name still reflect the true business fact?
- Does the new field grant data access to consumers that shouldn't see it?
- Who approves if the contract serves multiple teams?

### Step 5: Registration and Deployment

- Schemas register into the target environment's registry via an appropriately scoped pipeline.
- Producers emit messages only under approved schemas.
- Consumers/producers roll out in the verified compatibility order.
- Observability and rollback/forward-fix plans exist when incidents occur.

**Do not rely solely on `auto.register.schemas=true` in production** if it allows services to register new schemas bypassing review. Exact policies vary by organization: dev environments may auto-register for convenience; production generally needs tight control over ownership, permissions, and version promotion.

## 17. End-to-End Example: `OrderPlaced` v1 to v2

Suppose there are three consumers:

- Inventory: needs `orderId` and line items.
- Notifications: needs `orderId` and `customerRef`.
- Analytics: needs `amount` and `currency` for aggregation.

Initial event:

~~~json
{
  "eventId": "evt-101",
  "eventType": "OrderPlaced",
  "orderId": "ORD-1001",
  "customerRef": "CUS-17",
  "amountMinor": 500000
}
~~~

The business expands to multi-currency and needs `currencyCode`.

### Step A: Define Business Meaning

Designers must answer:

- Did historical records strictly use VND?
- Does `amountMinor` currently mean "currency minor units" or "whole currency units"?
- Are there currencies with differing decimal places?
- How must Analytics handle historical records?
- Where are price quotes locked, and do they carry their own currency?

Do not treat these questions as solved merely by adding a string field.

### Step B: Update the Schema

In Avro, a new field may have a default **only if genuinely accurate**. If no accurate default exists for old records, use migration, adapters, or new representation conventions. In Protobuf, the new field gets an unused tag; consumers still need to check absence/defaults if new data must be populated.

### Step C: Controlled Rollout

1. Update Analytics to recognize `currency` and handle history properly.
2. Update Inventory/Notifications to safely ignore the new field if the contract permits.
3. Run compatibility checks and consumer contract tests.
4. Register the new schema under the proper subject.
5. Deploy the Ordering producer emitting new payloads.
6. Monitor invalid payloads, deserialization errors, anomalous totals, and DLQs.
7. Maintain historical replay capability per retention and audit requirements.

### Step D: Incident Handling

If an old consumer fails to read new messages:

- Halt or throttle the producer rollout if impact is severe and safe to do so.
- Recover the consumer with a compatible build or deploy an adapter.
- Ensure offsets/retries/DLQs do not silently drop data.
- Never secretly overwrite an existing schema ID to point to a different definition.
- Reconcile business outcomes if messages were skipped or misprocessed.

**Rolling back software does not revert messages already on the broker to the old schema.** Emitted new-schema messages remain in the log and must be handled by consumers or a conversion process.

## 18. Replay and Historical Storage: Why Transitive Matters

Kafka and streaming platforms allow consumers to re-read old messages within retention or from archives. New consumers may need to decode writer schemas emitted years earlier.

Example:

~~~text
2024: OrderPlaced writer schema v1
2025: OrderPlaced writer schema v2
2026: OrderPlaced writer schema v3
2027: Analytics rebuilds from old logs -> must read v1, v2, v3
~~~

Even if v3 passes checks against v2, it may not read v1 across cumulative changes. `BACKWARD_TRANSITIVE` helps verify this direction across subject history, though it still depends on whether the stored data actually suffices to reconstruct semantics.

A replaying consumer can:

1. Read each message's schema ID.
2. Look up the matching writer schema (or hit cache).
3. Decode the message using the writer schema.
4. Transform into the current domain/read model per migration policy.
5. Handle duplicates and control side effects so emails/charges are not repeated on replay.

Never equate **replay** with re-running all production side effects. Consumers rebuilding read models must isolate business state updates from external output side effects intentionally.

### What If the Registry Deletes Old Schemas?

If the broker holds messages referencing old schema IDs while the registry can no longer resolve them, new consumers fail to decode data. Schema deletion policies, backup/restore, retention, and recovery procedures must be coordinated. Some registries distinguish soft delete from permanent delete; follow product specifics.

## 19. The Registry and Problems It Does Not Solve

| Need | What the Registry Helps With | What Else Is Needed |
| --- | --- | --- |
| Agreeing on message structure | Store/identify/validate schemas | Domain contract documentation |
| Safe field evolution | Policy-based compatibility checks | Consumer tests and rollout plans |
| Reading multi-version data | Look up writer schema by ID | Appropriate deserializers and reader logic |
| Non-duplicate messages | Not guaranteed automatically | `eventId`, idempotent consumers, unique constraints |
| Event ordering | Not guaranteed automatically | Partition keys, sequence/version, state machines |
| Durable message delivery | Registry does not store messages | Broker retention, replication, backups |
| Cross-service transactions | Not provided automatically | Local transactions, outbox, Sagas |
| Sensitive data access control | May offer schema RBAC | Message ACLs, encryption, data governance |
| Business-accurate events | Schemas are insufficient | Domain invariants and producer governance |
| Handling producer/consumer timeouts | Does not manage retries | Retries, DLQs, reconciliation, observability |
| Stopping breaking changes | Enforces configured structural rules | Semantic review and dependency inventory |
| Generating typed models | Tooling-dependent support | Codegen build pipelines and SDK versioning |

**The Registry is not the guardian of business truth.** If a producer emits `PaymentSucceeded` before the payment transaction is confirmed, the payload may be schema-valid while business logic is wrong.

## 20. Managing Producer and Consumer Ownership

Every event or contract needs clear ownership:

~~~text
Event: OrderPlaced
Owner: Ordering Team
Consumers: Inventory, Notifications, Analytics
Schema subject: orders.events-value (example)
Source schema: contracts/orders/order-placed.avsc
Compatibility policy: BACKWARD_TRANSITIVE (example)
Semantic definition: order recorded and accepted for processing
Change policy: PR + producer/consumer contract tests
Production registration: CI service account
Deprecation: notice, consumer tracking, migration
Contact/on-call: Ordering Team
~~~

This is a documentation template, not a real company declaration. What matters is that **every contract has an owner and a consumer map**, so nobody ships breaking changes blindly without knowing who is impacted.

### Questions When Approving a New Schema

- Which producers emit this event type?
- Are multiple producers sharing the same subject?
- Which consumers use the changed/removed fields?
- Are there scheduled consumers or frequent replay consumers?
- Does the current policy check transitively or only against the previous version?
- Are there schema references or shared generated libraries creating coupling?
- Does this force consumers to upgrade simultaneously? If so, why?
- How will rollback handle new-schema messages already in the log?
- Who handles registry or deserializer failures?
- Does the change impact privacy/compliance or access boundaries?

## 21. Preventing the Registry from Becoming a Single Point of Failure

The Registry is critical metadata infrastructure requiring availability and operational planning:

- **Replication/HA:** avoid letting a single registry instance take down systems if producers/consumers require lookups.
- **Backup/restore:** keep schema contents, subject histories, and ID mappings recoverable. Restoration must never arbitrarily reassign IDs already referenced by historical data.
- **Client caching:** reduces round trips, yet requires understanding TTL/invalidation and handling newly added schemas.
- **Change management:** registry service versions, serializer libraries, and wire formats must stay compatible.
- **Access control:** separate permissions for reading schemas, registering new versions, changing policies, deleting schemas, and administration.
- **Rate limits/capacity:** prevent a buggy client from flooding lookup/register calls.
- **Network/TLS:** protect client-registry connections without leaking credentials.
- **Disaster recovery:** plan joint recovery of both broker and registry when schema ID dependencies exist.
- **Environment isolation:** never mix dev/staging/prod schemas haphazardly; use proper promotion workflows.

Some environments run Schema Registry alongside control planes or dedicated service accounts. Specific designs depend on deployment; never extrapolate defaults from one example.

### Be Careful with Caching

Caching boosts performance yet makes incidents look like "only a few instances are failing." Running consumers with schema ID v42 cached continue working; a freshly restarted instance tries to query the registry and fails. Alerts should distinguish lookup errors, authorization errors, schema-not-found, and parse errors.

## 22. Error Handling: Which Schema Fails at Which Stage?

There are at least three failure points:

**1. Build/registration time:** unparseable schema, rejected by compatibility policy, missing references, or missing registration permissions.

**2. Serialization time:** producer cannot encode payload per schema, missing values, wrong types, unregistered schema ID, or registry unavailable during lookup/register.

**3. Deserialization/processing time:** consumer cannot find schema ID, bytes fail wire format, incompatible reader, unhandled enum/value, or schema-valid message fails domain rules.

Each failure point needs tailored handling:

| Stage | Example | Action |
| --- | --- | --- |
| CI | New Avro field breaks `BACKWARD` compatibility | Block merge and require migration |
| Deploy | Producer auto-register gets `403` | Fix permissions and pipeline; do not blindly disable ACLs |
| Publish | Payload missing required field | Fix producer/validation; do not retry invalid payload forever |
| Consume | Unknown schema ID | Check registry, serializer, migration; preserve message |
| Consume | Schema decodes, but new enum is unknown | Transition to unknown/alert state per policy; never treat as `SUCCESS` |
| Replay | Old schema permanently deleted | Restore registry metadata/backups properly |
| Business | Order amount in wrong unit despite valid schema | Stop impact, reconcile, fix contract semantics |
| Operations | Consumer crash-looping on poison message | Quarantine/DLQ with monitoring, fix, then replay safely |

### DLQs Are Not Where Errors Go to Disappear

When encountering undecodable messages or failed business validations, pipelines often route messages to a **dead-letter queue** with safe metadata for later handling. Decide:

- Store the raw payload or a reference to the original message?
- How to preserve topic/partition/offset/schema ID?
- Who can inspect payloads, and do they contain PII?
- After fixing the consumer, could replaying resend emails/collect money/decrement stock twice?
- How are quarantined messages tracked until reconciled?

Never silently skip critical data just to drive consumer lag down.

## 23. Ordering, Keys, Idempotency, and Schema Evolution

Schema Registry does not replace partitioning and ordering decisions. For example, a Kafka topic uses `orderId` as its partition key so events for the same order typically land in the same partition per configured key-to-partition mapping.

~~~text
key=ORD-1001, value=OrderPlaced(v1)
key=ORD-1001, value=OrderPaid(v2)
key=ORD-1001, value=OrderCancelled(v2)
~~~

Even when an order's events go to one partition, consumers must handle ordering under retries, parallelism, rebalancing, or non-compliant producers. Switching the key to `customerId` during a schema upgrade can route the same order's events to different partitions, breaking consumer ordering assumptions.

Ensure:

- **Key contracts** are governed independently from value schemas when needed.
- **`eventId`** prevents duplicate processing; never substitute schema ID for event ID.
- **`aggregateVersion`/sequence** helps consumers avoid applying stale state regressions where appropriate.
- **Idempotency** prevents repeated side effects upon broker redelivery or consumer restarts.
- **Outbox** ties DB commits to persisted event emission intent within local transactions.
- **Replay controls** prevent re-executing unwanted external actions.

Schema registries help parties agree on **message shape**; ordering rules and consumer actions remain architectural responsibilities.

## 24. Security, PII, and Schema Governance

A schema itself can expose **sensitive field names or internal data structures**, even without concrete values. Registry governance should align with security policies:

1. Only authorized humans/CI accounts may register or delete schemas on sensitive subjects.
2. Never put passwords, raw payment card data, secret tokens, or private keys in events.
3. Restrict sharing emails/addresses/phones when consumers only need `customerId`.
4. Use broker/topic ACLs to control who can read messages; Registry RBAC **does not replace** broker ACLs.
5. Enforce encryption in transit/at rest as required; a valid schema does not make a payload secure.
6. Define retention, personal data erasure capabilities, and how to handle events fanned out across systems.
7. Never log sensitive payload data inside serializer/deserializer schema error logs.
8. When adding identity fields, assess which existing consumers will see the new values even if they only consume old fields.

For example, adding `customerEmail` to `OrderPlaced` for Notifications convenience can inadvertently distribute emails to Analytics and many other consumers. A better option is passing `customerRef` and letting authorized consumers call an API or consume a scoped private event.

## 25. Common Conceptual Mistakes

### "With a Schema Registry, breaking changes can never happen"

False. A registry blocks certain structural changes per configured policy and format capabilities. It does not understand all semantics and can be set to `NONE` or overly narrow scopes.

### "New schema passed BACKWARD, so deploying the producer first is always safe"

False. `BACKWARD` mainly governs new readers reading old writers. New producers with old readers require verifying the reverse direction and real consumer behavior.

### "Schema version equals event version"

False. A subject's registration number is registry metadata; event contract versions are business-contract-level decisions.

### "With a default on the field, historical data is guaranteed accurate"

False. Defaults only solve schema resolution mechanics. If history had multiple currencies, defaulting to VND introduces business inaccuracies.

### "A schema ID uniquely describes how consumers must process the message"

False. Schema IDs only locate schemas/encodings per ecosystem conventions. Consumers still need domain semantics, authorization, and unknown-value handling.

### "Kafka understands Avro/Protobuf natively"

False. Kafka brokers typically handle opaque record bytes and metadata; producer/consumer serializers, schema registry integrations, or configured services handle specific schemas.

### "Changing keys is unrelated to schemas"

False. Even with unchanged value schemas, altering keys or key serialization alters partitioning, compaction, and per-aggregate ordering.

### "Rolling back the producer removes new-schema messages"

False. Already published messages remain in the topic and must be handled under the schema used when written.

### "If the Registry goes down, the entire message bus halts"

False if clients hold caches and need no lookups; also false to claim zero impact. Evaluate actual serializers, caches, and availability.

### "Message decoded OK means business succeeded"

False. Parser success does not prove business invariants and side effects succeeded properly.

## 26. Practice Exercises: Designing a Contract for `OrderPlaced`

### Exercise A — Describe the Contract

Write a contract for `OrderPlaced` including at least:

~~~text
eventId          : unique identifier of the event
eventType        : OrderPlaced
aggregateId      : orderId
aggregateVersion : version of the Order
occurredAt       : timestamp when the business fact occurred
customerRef      : customer reference
lines            : SKU + quantity + locked price if needed
amountMinor      : amount in defined units
currency         : currency code
correlationId    : checkout correlation ID
~~~

Then answer:

- Is the event emitted after Order commits or as soon as the request arrives?
- Does the event carry unnecessary PII?
- Does Ordering or Payments have authority over `amount`?
- Which consumers need which fields?
- To what extent is event ordering guaranteed per `orderId`?

### Exercise B — Adding an Optional Field

Starting from schema v1 without `currency`, add `currency` in v2. Describe the plan so new consumers read old messages and old consumers read new messages. Explain when defaults are reasonable and when migration is mandatory.

### Exercise C — Removing a Field

A `legacyCustomerId` field was emitted by producers but is unused by new clients. List steps required before removal, from consumer inventory, contract tests, and deprecation to Protobuf `reserved` field numbers.

### Exercise D — Replaying Three Years of Data

Analytics must rebuild a projection from a topic holding v1, v2, and v3 data. The registry uses non-transitive `BACKWARD`. Explain why passing compatibility against v3 does not prove reader v4 decodes/interprets v1 accurately, and outline a historical testing plan.

### Exercise E — Schema Registry Unavailable

A producer already knows schema ID v10, while a newly restarted consumer has not cached that schema. Registry connectivity drops. Explain why both components experience different impacts, along with observability and HA measures.

### Exercise F — Consumer Misinterprets Semantics

The new schema keeps `amountMinor` as `long`, yet the producer starts sending amounts in a different unit. The registry passes and JSON/Avro parsing succeeds; Analytics reports 100x revenue. What kind of failure is this? What controls beyond compatibility checkers are needed?

### Exercise G — One Topic, Multiple Event Types

Topic `orders.events` contains `OrderPlaced` and `OrderCancelled`. Analyze when to use topic-based subjects vs. record-based subjects, and the impact on schema compatibility, consumer routing, and contract governance.

### Exercise H — An Undecodable Message

A consumer encounters an unknown schema ID in a payload. Outline a safe investigation procedure: identify wire format, schema ID, Registry endpoint/permissions, serializer version, producer source, and how to preserve messages for replay without silently dropping them.

## 27. Checklist When Changing Message Schemas in Real Projects

| Item | Questions to Confirm |
| --- | --- |
| Contract owner | Which team owns the event/command and schema? |
| Change purpose | What business need drives this, and can semantics remain unchanged? |
| Message type | Event, command, snapshot, or CDC record? |
| Schema format | Avro, Protobuf, JSON Schema, or another format? |
| Subject/artifact | Registered under what name and which version stream? |
| Compatibility | Which mode (`BACKWARD`/`FORWARD`/`FULL`/`TRANSITIVE`) applies? |
| History | Which old versions must remain readable/replayable? |
| Producer | How are new serializer code and schema IDs deployed? |
| Consumer | Consumer list and behavior on unknown fields/enums? |
| Field semantics | Currency units, timestamps, null/defaults, ownership? |
| Key | Does message key/partitioning or compaction change? |
| Privacy | Does payload introduce PII/secrets or broaden data distribution? |
| Validation | Lint, schema parsing, compatibility checks, and domain tests? |
| Deployment | Consumer-first or producer-first? Dual publish needed? |
| Rollback | How will newly written log messages be read? |
| Error handling | Deserialization failures, DLQ, retries, poison messages? |
| Observability | Publish/consume error metrics, registry lookups/lag? |
| Operations | Registry HA, backup/restore, RBAC, secret handling? |
| Deprecation | When are old schemas/fields/types removed and who approves? |
| Documentation | Who updates event catalogs, change notes, and consumer guides? |

### Example Change Record

~~~yaml
event: OrderPlaced
owner: Ordering Team
format: Avro
subject: orders.events-value
change: add currency field
compatibilityPolicy: BACKWARD_TRANSITIVE
historyAssumption: "All historical records use VND - must be verified"
producerRollout: "after consumer compatibility tests"
consumers:
  - Inventory
  - Notifications
  - Analytics
risk:
  - "Analytics may interpret historical money incorrectly"
  - "Rollback must still decode messages written with new schema"
validation:
  - schema-parse
  - registry-compatibility
  - consumer-contract-tests
  - historical-fixtures
operations:
  - monitor-deserialization-errors
  - monitor-consumer-lag
  - monitor-business-totals
~~~

This is an illustrative record; it **does not** assert real historical records only contain VND. Real projects must verify assumptions before applying defaults or processing backlogs.

## 28. Quick End-of-Lesson Review

1. How does a schema differ from a message contract?
2. Does a Registry store business messages or schema definitions?
3. Must a subject's schema version and a payload's `eventVersion` always match?
4. Which reader/writer directions do `BACKWARD` and `FORWARD` test?
5. What extra checking does `Transitive` add across multiple versions?
6. Why does passing compatibility checks not guarantee semantic compatibility?
7. Can Protobuf field numbers be reused after deletion?
8. What is the purpose of `reserved` in Protobuf?
9. Is embedding a schema ID in payloads a mandatory Kafka property?
10. In a multi-event-type topic, how does subject naming impact schema governance?
11. When changing the message key from `orderId` to `customerId`, what can happen to partitions and ordering?
12. Why do new consumers need old writer schemas during replay?
13. How does Registry downtime affect cached vs. uncached clients differently?
14. Can schema validation substitute for idempotency?
15. When rolling back a producer, do messages already emitted under the new schema disappear?
16. When adding `customerEmail` to a widely consumed event, what privacy review is needed?

## 29. Summary

A **Schema** describes message shape and data types; a **message contract** describes interpretation and business responsibilities as well. A **Schema Registry** centralizes schema identity, versioning, and compatibility enforcement so producers and consumers can evolve under control.

In microservices, schema management does not end at creating `.avsc`, `.proto`, or `.json` files. Place schemas under clear ownership, check format-appropriate compatibility, test real producers and consumers, design rollouts/rollbacks accounting for in-flight and historical replay data, and govern semantics, security, keys/partitions, and side effects.

A resilient system does not merely ask **"Can this message be parsed?"**, but also **"Who emitted it, why is it valid, how will old and new consumers interpret it, and when the schema changes, how will messages still sitting in the broker be handled?"** That is the true value of schema governance and Schema Registries in asynchronous communication.
