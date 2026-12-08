# Schema and Message Compatibility Testing

**Topic:** Testing strategy in system architecture and microservices.

In a microservices architecture, services may communicate over Kafka, RabbitMQ, cloud queue services, or other event streams. One producer publishes messages, while one or more consumers read and process them. Both sides are typically deployed independently: a producer may upgrade to a new version while a consumer remains on an older version, or a new consumer must read messages stored months earlier.

For example, Order Service emits an OrderCreated event with two fields: orderId and totalAmount. A new version adds currency, renames totalAmount to amount, and changes the monetary representation from decimal to integer in the smallest currency unit. Each change may seem minor on the producer side, yet consumers might misread values, drop events, miscalculate totals, or stall processing across an entire partition. **Schema and message compatibility testing** catches this class of risk prior to release and throughout the deployment lifecycle.

This lesson moves from concepts to examples, purposeful test suite design, CI/CD automation, safe version upgrades, and failure verification. Examples illustrate JSON, Avro, Protocol Buffers, and Java; core principles apply to both event-driven and asynchronous command-messaging systems.

## 1. Mental Model: Messages Are Contracts Between Software Versions

An event is not merely a sequence of bytes on a broker. It carries a contract between creator and consumer:

~~~mermaid
flowchart LR
    P1["Producer v1"] --> B[("Broker / Topic")]
    P2["Producer v2"] --> B
    B --> C1["Consumer v1"]
    B --> C2["Consumer v2"]
    B --> R["Consumer replaying old data"]
~~~

At any given moment, the system may have **multiple writer and reader versions** live. Brokers typically only store or forward bytes; brokers do not automatically guarantee that receiving applications interpret business content accurately.

A message contract typically has four layers:

1. **Data shape (schema):** which fields appear, data types, required/optional, nested structures, enums, field numbers, and serialization format.
2. **Semantics:** what each field means, units of measure, valid states, interpretation rules, and when the event is emitted.
3. **Delivery protocol:** topic/queue, keys, routing, consumer groups, ordering, delivery counts, deadlines, retries, DLQ, and retention.
4. **Evolution contract:** which version can read messages from which version, when old fields may be retired, and in what order applications must deploy.

Schema testing covers only the first layer well. **Practical compatibility** requires testing the remaining three layers too. A schema registry returning valid does not prove business behavior is unchanged.

## 2. Distinguishing Schema Validation, Compatibility, and Contract Testing

| Concept | Question | Example |
|---|---|---|
| **Schema validation** | Does this payload match the declared format? | amountMinor must be integer, orderId must exist |
| **Schema compatibility** | Can new/old readers decode new/old writers? | New consumer reads old record missing an optional field |
| **Contract testing** | Does the producer publish what consumers need, with the agreed meaning? | PaymentCompleted event only emitted after payment confirmed |
| **Integration testing** | Going through real libraries, serializers, broker, and handlers, does the flow work? | Producer emits Avro; consumer deserializes and commits offset |
| **End-to-end testing** | Does a cross-service business scenario remain right? | Create order → pay → update order status |

These test levels complement one another. Schema checks are cheap and should run frequently. Integration tests have fewer cases but catch bugs in serializer configs, subject naming, registries, and broker permissions. End-to-end tests verify overall flows yet rarely pinpoint the exact compatibility break.

**Outcome of this lesson:** an automatable version matrix, fixtures describing old/new data, business semantic checks, and deployment/rollback plans tied to change types.

## 3. Writer Schema and Reader Schema

Distinguish between:

- **Writer schema:** how the producer creates bytes on the wire or in stored records.
- **Reader schema:** how the consumer decodes and interprets those bytes.

For Avro, decoding can use **schema resolution** between writer schema and reader schema. For JSON, parsers and validators typically rely on schemas or DTOs chosen by the application; there is no universal automatic reader/writer resolution mechanism across all JSON libraries. For Protobuf, field interpretation relies primarily on **field number + wire type**, not merely field names in source code.

Scenarios to protect go beyond producer v2 meeting consumer v2. Consider:

~~~text
                Reader v1        Reader v2
Writer v1       baseline         upgrade consumer first
Writer v2       upgrade producer target state
                 first
~~~

If the broker retains data produced by writer v1, reader v2 must handle old data even after all current producers upgrade to v2. During rolling deployments, writer v2 may send data to reader v1 throughout the transition window.

## 4. Backward, Forward, Full, and Transitive Compatibility

These terms are easily reversed. Always state explicitly **who reads whose data**.

| Mode | Direct Meaning Between New and Previous Version | Typically Favorable Deployment Scenario |
|---|---|---|
| **Backward compatible** | **New reader** reads data from **old writer** | Upgrade consumers first, then producers |
| **Forward compatible** | **Old reader** reads data from **new writer** | Upgrade producers first, accounting for un-upgraded consumers |
| **Full compatible** | Both new reader ↔ old writer and old reader ↔ new writer work | Multi-directional version skew during deployments |
| **None** | No corresponding compatibility checks enforced | Only with controlled change management and clear risk scope |

In many schema registries, mode names without a **TRANSITIVE** suffix compare only against the latest prior version per tool rules; **BACKWARD_TRANSITIVE**, **FORWARD_TRANSITIVE**, or **FULL_TRANSITIVE** check against multiple earlier versions. Exact mechanisms and mode names depend on the product.

For example, a chain v1 → v2 → v3 might pass consecutive single-version checks yet v3 cannot decode v1 data still within retention. Thus, deciding whether transitive checks are needed depends on **data retention periods, replays, long-lived un-upgraded consumers, and full reprocessing**.

**Do not interpret "backward" as meaning code rollback is always safe.** Backward only ensures the **new** reader handles **old** writers under the corresponding check. Rolling back a consumer to an old reader after a new producer has emitted data generally requires **forward** compatibility or another migration plan.

## 5. Initial Version Example of the OrderCreated Event

Suppose the initial business flow uses JSON:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "orderId": "ord-123",
  "amountMinor": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-12T02:00:00Z"
}
~~~

Consumers read orderId to look up the order and amountMinor to sum totals. amountMinor uses **the smallest currency unit per application contract**; this example represents money as an integer, avoiding assuming floating point suits monetary calculations.

A contract description must clarify:

- What durable state of the order does the **OrderCreated** event name signify?
- Across what scope is eventId unique, and how is it used to deduplicate?
- Can orderId be null/empty, and are there length limits?
- Can amountMinor be negative, or are there refund cases?
- Which currency codes are used, and is it always VND?
- Is occurredAt when the business event occurred or when it was sent to the broker?
- If two events for the same orderId arrive out of order, how does the consumer handle them?

Valid data types are a necessary condition; a message with amountMinor = -999999 may be type-valid JSON yet violate the business contract.

## 6. Which Schema Changes Are Usually Safe vs. Risky?

The table below is only **initial guidance**. Actual safety depends on format, serializer, registry mode, how consumers handle unknown fields, and business meaning.

| Change | Typical Risk | Testing Conditions |
|---|---|---|
| Add optional field with clear default | Old reader rejects unknown field; new reader lacks value on old replay | Test both v1 → v2 and v2 → v1 |
| Add required field | Old data lacks value; old producer cannot emit it | Needs transition or adapter |
| Remove field | Old consumer still uses it | Check all consumers, retention, and replays |
| Rename field | Old reader sees field vanish | Aliases or dual-field phase if format supports |
| Change data type | Deserializer fails or loses precision | Test real serializers and value boundaries |
| Change unit of money/speed/time | Parses cleanly yet computes wrongly | Semantic tests and boundary values |
| Add enum value | Old consumer does not recognize state | Test unknown enums, defaults, and branches |
| Change eventType / topic | Consumers fail to find events | Test routing, migration, and versioning |
| Change key/partition | Ordering per aggregate or distribution impacted | Integration tests for ordering and consumer behavior |
| Change emission timing | Schema unchanged yet meaning differs | Contract tests tied to business state |

**Subtle bug example:** keep the name **amount** and type number, but the producer changes values from "VND" to "cents" (or major to minor units). A schema checker catches nothing. Consumers still parse it yet miscalculate charges by 100x. That is a **contract-breaking semantic change**, which must be caught by concrete-value fixtures and an explicit rename/version step.

## 7. Avro: Adding a Field with Default and Practical Testing

Avro describes records using typed schemas. Version v1:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"}
  ]
}
~~~

Version v2 adds sales channel:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "salesChannel", "type": ["null", "string"], "default": null}
  ]
}
~~~

In this example:

- **Reader v2 + writer v1:** old writer lacks salesChannel; new reader can apply default null per Avro schema resolution rules. This is a key backward check.
- **Reader v1 + writer v2:** old reader can skip the new field if serializer/deserializer perform standard resolution and remaining fields match. This is the forward direction to test.
- If a new **salesChannel** is added without an appropriate default on reader v2, decoding v1 data can fail.
- For unions like **["null","string"]**, defaults must obey Avro rules and match the corresponding branch; never assume a null in JSON automatically equals a valid schema.
- Changing **amountMinor** from long to string should not be assumed compatible merely because both can represent digits as text.

**Common misconception:** a default in the reader schema fills missing fields when reading old data; it is not necessarily "a value the producer auto-sends" when using the new schema. Evidence must come from serializing/deserializing with the running libraries, not just eyeballing JSON definitions.

### 7.1. Renaming Fields in Avro

Avro supports alias mechanisms during resolution in appropriate cases. However, whether old names map to new names depends on how reader/writer schemas are supplied and which library is used. Moreover, renaming can affect consumers not using Avro resolution, audit systems, or JSON conversion pipelines. Do not treat aliases as a substitute for cross-version testing.

For critical data, use an intermediate phase carrying both old and new fields, then migrate consumers step by step. While both fields coexist, test that they always carry identical values and define which field is the source of truth in each phase.

## 8. Protobuf: Field Numbers Matter More Than Names

In Protocol Buffers, field numbers are a core part of the binary format. Example:

~~~proto
syntax = "proto3";
package example.orders;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
}
~~~

A later version adds a field:

~~~proto
syntax = "proto3";
package example.orders;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  optional string sales_channel = 3;
}
~~~

Principles to remember:

1. **Never reuse a field number** for a different meaning. When removing a field, use **reserved** to prevent inappropriate reuse of numbers and names.
2. **Adding a new field number** typically allows old readers to skip unknown fields on the binary wire, though application logic and conversion paths still need testing.
3. **Renaming while keeping the field number** may leave binary wire format unchanged, yet JSON mappings, reflection, generated code, and semantics can be affected.
4. **Changing types** is not necessarily safe; two types can share a wire type yet differ in interpretation, such as signedness, encoding, or value bounds.
5. **Defaults and presence in proto3** must be understood: empty strings, zero numbers, and absent fields can be hard to distinguish without proper presence tracking.
6. **oneof, enums, and repeated fields** need specific tests; never assume changing cardinality or adding enum values is always safe for consumer business branches.
7. **Unknown fields** may be preserved through some binary decode/serialize flows, yet lost when converting to JSON or when code manually rebuilds messages. Test the actual pipeline.

Example when removing field number 3:

~~~proto
message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  reserved 3;
  reserved "sales_channel";
}
~~~

With Protobuf, a change passing binary serializer tests may still break when messages pass through HTTP JSON transcoding or a data warehouse reading only field names. Map out all intermediate representations explicitly.

## 9. JSON Schema: Required, Optional, and Unknown Field Policies

For JSON, schemas can be declared as:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "eventId": {"type": "string", "minLength": 1},
    "eventType": {"const": "OrderCreated"},
    "orderId": {"type": "string", "minLength": 1},
    "amountMinor": {"type": "integer", "minimum": 0},
    "currency": {"type": "string", "minLength": 3, "maxLength": 3},
    "salesChannel": {"type": ["string", "null"]}
  },
  "required": ["eventId", "eventType", "orderId", "amountMinor", "currency"],
  "additionalProperties": true
}
~~~

In the schema above, salesChannel is omitted from **required**, so older payloads can skip it. **additionalProperties: true** allows unknown fields past the schema validator, yet the consumer's DTO may still reject unknown fields if the deserializer is configured strictly.

Switching **additionalProperties** from true to false can cause a consumer to begin rejecting messages with unlisted fields. This change must be tested against real data and active producer versions.

Note: the **default** keyword in JSON Schema primarily documents a default value per spec, not a guarantee that every validator automatically injects the field into payloads. If business logic needs default filling, the consumer must implement that behavior or use specific tooling that supports and is tested for it.

JSON Schema has multiple drafts with differing rules for nullable, format, unevaluatedProperties, and `$ref` resolution; schemas, validators, and registry tools must use compatible versions. Avoid mixing syntax across drafts and treating one validator's result as valid for every consumer.

## 10. Event Envelope: Separating Event Metadata from Business Data

A consistent envelope helps consumers determine message type, version, and processing origin:

~~~json
{
  "eventId": "evt-72f1",
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "occurredAt": "2026-11-12T02:00:00Z",
  "producer": "order-service",
  "correlationId": "checkout-991",
  "aggregateId": "ord-991",
  "payload": {
    "orderId": "ord-991",
    "amountMinor": 125000,
    "currency": "VND",
    "salesChannel": "WEB"
  }
}
~~~

Clarify clearly:

- Is **eventVersion** a business contract version or merely a schema version?
- Where is **schema ID** stored if serializers/registries embed IDs in the wire format?
- Is **eventId** stable across retries, redeliveries, and replays?
- Is **aggregateId** used as the partition key to preserve per-order ordering?
- Is **occurredAt** the transaction commit time, event emission time, or broker receipt time?
- Is **producer** self-declared by the sender or bound to an authenticated identity?
- Are **correlationId/traceId** used for observability linking, and restricted from sensitive data?

Do not merely set eventVersion=2 and skip registering/validating schemas; nor treat text **producer: order-service** as authentication proof. Metadata aids interpretation, while sender authorization belongs to broker and application security layers.

If schema IDs are carried in headers or payloads, consumers must be able to fetch matching schemas even when the registry has incidents; managed caching can help, provided there is a policy for cache misses or stale entries.

## 11. Schema Registry: Check at the Publication Gate, Don't Stop There

A Schema Registry or versioned contract repository helps:

- Store immutable schemas or change histories per subject/resource.
- Associate a schema with a schema ID, version, or normalized content.
- Run compatibility checks when registering new versions.
- Restrict who may register, alter check settings, or delete schemas.
- Supply schemas to serializers/deserializers or replay tools.

A typical flow:

~~~text
Developer modifies schema
    |
    v
Syntax check + code generation
    |
    v
Compatibility check against registration history
    |
    +-- Rejected -> fix schema / plan migration
    |
    v
Run contract tests with producer/consumer fixtures
    |
    v
Register schema via authorized workflow
    |
    v
Canary/rollout producer-consumer + observe
~~~

**Clarify explicitly:** subject naming strategy. A subject can bind to a topic, a record, or a topic+record pair depending on ecosystem and serializer. Changing naming strategies without control lets applications register new schemas under a different subject and "bypass" historical compatibility checks.

Registry compatibility checkers typically inspect **schema structure per format rules**; they do not know whether the producer changed currency units, stopped emitting a required event, altered publish timing, or changed partition keys. Combine them with code-level tests.

Protect registry APIs like critical infrastructure: TLS, authentication, RBAC, auditing, restricted delete or compatibility-mode changes. Never let every application flip its policy to NONE just to pass a build.

## 12. Compatibility Matrix: Turning "Compatible" into Executable Test Cases

Suppose you have writers **W1, W2** and readers **R1, R2**. Build a matrix specifying input data, decoding paths, and business outcomes.

| Writer | Reader | Minimum Cases | Expected Outcome |
|---|---|---|---|
| W1 | R1 | Baseline data | Reads and processes correctly |
| W1 | R2 | Replaying old data | New reader applies default/adapter properly |
| W2 | R1 | Un-upgraded consumer | Reads cleanly or isolated per plan |
| W2 | R2 | Both new versions | Reads and processes correctly |
| Very old W0 | R2 | Long retention / backup restore | Readable when required by contract |
| W2 with invalid data | R2 | Missing field, wrong type, out-of-range | Rejected with reason, does not stall pipeline |

When R0 readers or W0 writers still exist, expand the matrix. You do not need the Cartesian product of every historical version if retention and migration policies prove certain pairs can never meet; document the conditions for omitting pairs explicitly.

Each matrix cell must verify at least:

1. Producer builds bytes using the real schema/serializer.
2. Consumer decodes and validates—or rejects properly—per contract.
3. Critical fields retain exact values, units, and meaning.
4. No duplicate side effects during redelivery tests.
5. Errors do not block queues or partitions indefinitely.
6. Logs/metrics suffice to identify compatibility failures.

When adding fields, test all three states: **absent**, **null if allowed**, and **concrete value**. Nullable does not automatically mean optional in every library or schema.

## 13. Standard Fixtures: Old, New, Boundary, and Contract-Violating Data

Fixtures should be real messages serialized by the corresponding writers, optionally accompanied by human-readable JSON. Do not build fixtures using new-version objects pretending to be "old data," because newer serializers may emit fields old writers never knew about.

A minimal fixture layout:

~~~text
fixtures/
  order-created/
    v1/
      valid-basic.json
      valid-zero-amount.json
      valid-old-enum.json
      serialized-event.bin
    v2/
      valid-with-sales-channel.json
      valid-without-optional.json
      valid-unknown-field.json
      serialized-event.bin
    invalid/
      missing-order-id.json
      negative-amount.json
      bad-currency.json
      wrong-event-type.json
      malformed-payload.json
~~~

Fixtures should record **writer version, schema ID, creation timestamp, and business meaning**. For Avro/Protobuf, preserve binary outputs generated by older schemas so newer libraries do not accidentally alter test data.

Test boundary cases beyond the schema: large integers, nulls, Unicode strings, nested objects, empty lists, unknown enum values, oversized payloads, timezone-shifted timestamps, duplicate eventIds, and out-of-order delivered messages. These boundaries are where data is type-compatible yet behaviorally incompatible.

For production data used in fixtures, de-identify and strip secrets. Fixtures must be deterministic, runnable offline, and suitable for storing alongside source/test artifacts.

## 14. Java Example: A Consumer Understanding Both Old and New Payloads

A new consumer needs to read v1 events missing **salesChannel**, while still rejecting other contract violations. The example below uses Jackson and Java 21; this is a simple validator/mapper, not a full JSON Schema validator:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Locale;

record OrderCreated(
        String eventId,
        String orderId,
        long amountMinor,
        String currency,
        String salesChannel) {}

final class OrderEventReader {
    private final ObjectMapper mapper = new ObjectMapper();

    OrderCreated read(String rawJson) throws Exception {
        JsonNode root = mapper.readTree(rawJson);

        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Event must be an object");
        }
        if (!"OrderCreated".equals(text(root, "eventType"))) {
            throw new IllegalArgumentException("Unexpected event type");
        }

        String eventId = requiredText(root, "eventId");
        String orderId = requiredText(root, "orderId");
        String currency = requiredText(root, "currency");

        JsonNode amount = root.get("amountMinor");
        if (amount == null || !amount.isIntegralNumber()
                || !amount.canConvertToLong()) {
            throw new IllegalArgumentException("amountMinor must be int64");
        }
        long amountMinor = amount.longValue();
        if (amountMinor < 0) {
            throw new IllegalArgumentException("amountMinor must be >= 0");
        }
        if (currency.length() != 3
                || !currency.equals(currency.toUpperCase(Locale.ROOT))) {
            throw new IllegalArgumentException("Invalid currency");
        }

        // New field absent in v1: assign agreed business default.
        String salesChannel = root.hasNonNull("salesChannel")
                ? requiredText(root, "salesChannel")
                : "UNKNOWN";

        return new OrderCreated(
                eventId, orderId, amountMinor, currency, salesChannel);
    }

    private String text(JsonNode root, String field) {
        JsonNode value = root.get(field);
        return value != null && value.isTextual() ? value.textValue() : null;
    }

    private String requiredText(JsonNode root, String field) {
        String value = text(root, field);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing/invalid " + field);
        }
        return value;
    }
}
~~~

This reader **accepts unknown fields** because it extracts only known fields, fitting the structural expansion strategy in the example. However, another system might reject unknown fields for security or strict contract reasons. The decision must stay consistent with forward compatibility policy.

When using DTOs/records with automatic Jackson deserialization, unknown-field handling, constructor settings, and annotations affect behavior. Therefore, **test the real reader class used in production**, not merely a simulated helper.

### 14.1. Unit Tests for v1 and v2 Data

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class OrderEventReaderTest {
    private final OrderEventReader reader = new OrderEventReader();

    @Test
    void newReaderReadsOldEventWithoutOptionalField() throws Exception {
        String oldJson = """
            {
              "eventId":"evt-1",
              "eventType":"OrderCreated",
              "orderId":"ord-1",
              "amountMinor":10000,
              "currency":"VND"
            }
            """;

        OrderCreated event = reader.read(oldJson);

        assertEquals("ord-1", event.orderId());
        assertEquals(10000L, event.amountMinor());
        assertEquals("UNKNOWN", event.salesChannel());
    }

    @Test
    void newReaderReadsNewEventWithExtraField() throws Exception {
        String newJson = """
            {
              "eventId":"evt-2",
              "eventType":"OrderCreated",
              "orderId":"ord-2",
              "amountMinor":20000,
              "currency":"VND",
              "salesChannel":"MOBILE",
              "futureMetadata":"ignored"
            }
            """;

        OrderCreated event = reader.read(newJson);

        assertEquals("MOBILE", event.salesChannel());
        assertEquals(20000L, event.amountMinor());
    }

    @Test
    void invalidMonetaryValueIsRejected() {
        String invalid = """
            {
              "eventId":"evt-3",
              "eventType":"OrderCreated",
              "orderId":"ord-3",
              "amountMinor":-100,
              "currency":"VND"
            }
            """;

        assertThrows(
            IllegalArgumentException.class,
            () -> reader.read(invalid));
    }

    @Test
    void missingRequiredOrderIdIsRejected() {
        String invalid = """
            {
              "eventId":"evt-4",
              "eventType":"OrderCreated",
              "amountMinor":100,
              "currency":"VND"
            }
            """;

        assertThrows(
            IllegalArgumentException.class,
            () -> reader.read(invalid));
    }
}
~~~

These tests exercise the consumer's real JSON reading path and business rules. To prove **bidirectional** compatibility, run real reader v1 against payload v2; testing only the new reader class cannot prove the old reader handles the new format.

With Avro or Protobuf, generate binary payloads using the corresponding writer schema version and decode with the tested reader version. Never substitute text comparisons of two schemas for this check.

## 15. Contract Testing Between Independent Producers and Consumers

A producer can change its contract while still passing its own unit tests. Consumers hold expectations not written in the schema, such as:

- **OrderCreated** must appear after order commit, never before the transaction succeeds.
- Redelivering an event with the same eventId must not deduct payment or reserve stock twice.
- eventType must stay stable; amountMinor uses smallest units and is non-negative.
- paymentStatus only takes states with explicit handling contracts.
- The producer must not unilaterally stop emitting an event a consumer still depends on.

**Consumer-driven contract testing** lets consumers publish scenarios they need: event format, payload examples, and interpretation conditions. Producer pipelines run verification checks against published expectations before releasing.

~~~mermaid
flowchart LR
    C["Consumer defines expectations"] --> K[("Contract / fixture store")]
    K --> PT["Producer CI"]
    PT --> V{"Does producer still comply?"}
    V -->|Yes| D["Allow rollout to proceed"]
    V -->|No| F["Fix contract or coordinate version upgrade"]
~~~

A valuable contract test covers both **structure** and **behavior**. For example, a consumer contracts that amountMinor is a non-negative integer and OrderCreated fires once per logical eventId; if the producer switches to a string amountDecimal, the change must fail tests before deployment.

Tools like Pact or a custom fixture suite can support async contract testing. Specific APIs vary across releases; the tool-agnostic goal is that **consumer expectations are verified against outputs genuinely produced by the producer**.

## 16. Integration Tests: Testing Serializer, Registry, Broker, and Handler Together

A test calling **handle(orderCreated)** directly does not adequately simulate the environment. In live systems, bugs can sit in wire formatting, schema IDs, subject naming, authentication, routing, offsets, or retry mechanics.

A typical integration test:

~~~text
1. Start test broker and schema registry if needed by the product.
2. Create required topics/queues and ACLs/configs using test fixtures.
3. Start producer using real serializer/version.
4. Emit fixtures of both old writer and new writer.
5. Start consumer using real deserializer and consumer group.
6. Wait via bounded condition polling, never fixed sleep intervals.
7. Verify side effects, metrics, and post-processing offset/ack.
8. Test bad payloads, unreachable registry, duplicate delivery, retry, and DLQ.
9. Clean up created test resources and isolate between runs.
~~~

You can use Testcontainers or dedicated lifecycle test environments. For Kafka, test consumer groups, partitions, and offsets; for RabbitMQ, test exchanges/bindings/routing keys and ACK/NACK; for managed queue services, test IAM and product-specific limits.

Example test plan:

| Scenario | Expectation |
|---|---|
| Producer v2 emits message with registered schema | Consumer v2 decodes and handles properly |
| Consumer v2 reads binary from writer v1 | Backward compatible or rejected with reason per policy |
| Consumer v1 reads binary from writer v2 | Properly detects level of forward compatibility |
| Consumer receives uncached schema ID | Fetches valid schema or handles error per policy |
| Registry temporarily unreachable | No infinite retry loop; clear cache/failure policy |
| Schema-invalid or business-invalid message | Creates no side effect, routes to error flow properly |
| Consumer restarts before ACK/commit | Event may redeliver without duplicating side effects |
| v1 message replayed after rollout | Current reader still understands it per retention contract |

Keep test data inside dedicated test environments; never send fixtures with side effects to production queues/topics.

## 17. Defining Change Strategy: Expand → Migrate → Contract

When adding fields or changing formats, prefer multi-step transitions over simultaneous big-bang upgrades of producers and consumers.

### 17.1. Example: Changing amount from Decimal to amountMinor

Initially the producer sends:

~~~json
{
  "eventType": "OrderCreated",
  "orderId": "ord-1",
  "amount": 1250.50
}
~~~

The team wants to move to integers in smallest units. Replacing **amount** directly with **amountMinor** in one deploy can leave old consumers unable to read or silently miscalculating.

**Phase 1 — Expand consumer:**

- Release consumers understanding both old amount and new amountMinor.
- Explicitly test rounding, units, and currencies.
- Ensure consumers read older retained data and define precedence when both fields appear.

**Phase 2 — Expand producer:**

- Producer temporarily emits both fields if the contract and format permit.
- When both coexist, test the invariant **amountMinor matches amount under the approved conversion rule**.
- Monitor how many consumers still rely on the old field.

**Phase 3 — Migrate:**

- Upgrade remaining consumers, batch jobs, dashboards, and replay tools.
- Run the compatibility matrix, consumer contract tests, and replay tests on historical data.

**Phase 4 — Contract:**

- Once no consumers need the old field and retention/replay conditions are addressed, drop the old field in a controlled schema/release.
- Re-evaluate consumer rollback feasibility: if old code cannot read new events, block old-code rollback or provide an adapter.

New field names prevent misinterpreting units. If a change cannot be expressed compatibly within the same message, consider a new event type or topic version with a migration plan.

### 17.2. How to Handle Incompatible Changes?

When major structural or semantic event changes are needed:

- Create a new event type like OrderCreatedV2 or a new schema/contract version identifier per convention.
- Temporarily run dual-emitting producers if data and cost allow, or provide a translation bridge.
- Run new-version consumers in parallel; define cutover boundaries and deduplication strategies.
- Determine when the old version can retire based on live consumers, retention, and backlogs.
- Test the rollback path before enabling emission of the new version.
- Data migrations or upcaster tools may be required for historical replays.

**Do not automatically version topics for every tiny change.** New topics carry operational, permission, consumer group, monitoring, and migration costs. Choose versioning based on compatibility impact and semantic isolation needs.

## 18. Replay: Old Data Is Part of the Living Contract

Kafka or event stores can retain data long-term; RabbitMQ, DLQs, or external archives may hold pending messages across versions. A new consumer starting from the earliest offset encounters **old writer schemas**, not just the current schema.

Replay testing must evaluate:

1. **Version range:** all writer versions still possible to encounter in retention, backups, or DLQs.
2. **Formats:** binaries from old serializers, old headers/schema IDs, and removed fields.
3. **Temporal semantics:** are older business states still acceptable?
4. **Ordering:** could processing an older event after a newer event regress state?
5. **Idempotency:** replaying an already processed event creates no second side effect.
6. **Throughput:** replaying large volumes does not overwhelm downstream DBs/APIs.
7. **Observability:** distinguish replay traffic from live traffic, track error rates by schema version.

**Example:** A new consumer understands schemas v3 and v2 but not v1. If topic retention is only 7 days with no older snapshots, DLQs, or backups, the team may accept that limit after evaluation. If the business requires replaying 2 years of history, v1 readability, an upcaster, or historical migration must be maintained. Conditions must be documented in the system contract.

An **upcaster** is a converter that transforms old events to the current model at read time. It should not arbitrarily invent historical data that never existed; for new fields that cannot be inferred, it needs meaningful defaults, an unknown representation, or explicit exclusion/marking rules.

## 19. Schema Compatibility Does Not Guarantee Exactly-Once Event Processing

The broker may redeliver the same message after a consumer restart, timeout, or ACK/commit failure. If eventId is not stable across retries, the consumer cannot easily detect duplicates. If a new schema adds a field yet the consumer checks the wrong idempotency key, side effects can be duplicated.

Tests to add:

- One eventId processed twice: creates only one business side effect per contract.
- Two events with different eventIds but the same business command: check whether a business idempotency key is required.
- Consumer crashes after writing to the DB but before committing the offset: redelivery does not write duplicates.
- Out-of-order event arrival: aggregateVersion/sequence protects state from regressing.
- Poison event: bounded retries then DLQ, without halting the entire topic or queue.
- New-schema consumer still understands the old idempotency field; do not accidentally change the meaning of eventId when upgrading versions.

"Exactly-once" provided by a platform applies only within the scope of the described transaction/mechanism. It does not automatically guarantee that every external side effect, such as an HTTP call to a payment gateway or an independent DB, occurs only once.

## 20. Failure Scenarios and How to Test Reactions

### 20.1. Missing Required Field

The payload is missing orderId. The schema validator or reader must reject it before calling the DB or publishing downstream events. Record a categorized error code such as **MISSING_REQUIRED_FIELD** and route it into the error-handling flow per policy.

### 20.2. Unknown Enum Value

The producer adds the state ORDER_ON_HOLD. The old consumer parses the string, yet its switch-case has no matching branch. Tests must define whether the **unknown state** is logged, ignored in a controlled manner, or sent to the DLQ; never default to "unknown = completed".

### 20.3. Change in Unit or Value Domain

The amount field switches from major currency units to smallest units while remaining an integer. Schema tests may pass. A contract test with an order of 12,500 currency units and the expected result must detect the discrepancy.

### 20.4. Registry Unavailable

The deserializer encounters an uncached schema ID and the registry times out. The consumer should have a budgeted retry policy, observability, and error handling that avoids infinite loops. If the schema is only temporarily missing, routing straight to the DLQ can cause unnecessary error volume; distinguish genuinely invalid schema errors from transient infrastructure failures.

### 20.5. Malicious or Oversized Messages

A payload compressed with an abnormal ratio, oversized arrays, or deeply nested structures can consume CPU/RAM. Set size and depth limits at appropriate places; test with data near the acceptance thresholds. A valid schema does not mean the payload is resource-safe.

### 20.6. Producer Changes Routing

The event still matches the schema, yet is published to a different topic or with a changed partition key. Consumers may fail to see data or lose per-orderId ordering. Integration tests must verify the actual topic name, routing key, partition, and consumer group.

### 20.7. Valid Data but Wrong Side Effects Occur

The PaymentCompleted event is emitted before the DB commit. The payload matches the schema, yet the consumer updates the order to PAID when the actual transaction fails. Contract tests must verify **event emission preconditions**, using an outbox or an appropriate reliable mechanism.

## 21. DLQ and Schema Error Observability

A DLQ is a quarantine for messages that cannot be processed after the retry policy, not a bin to forget errors. A message entering the DLQ should carry diagnostic metadata **without leaking secrets**:

~~~json
{
  "failureType": "SCHEMA_VALIDATION",
  "reasonCode": "INVALID_AMOUNT_MINOR",
  "sourceTopic": "orders.created",
  "sourcePartition": 2,
  "sourceOffset": 91832,
  "eventId": "evt-981",
  "writerSchemaVersion": 3,
  "consumerVersion": "checkout-reader-7",
  "firstSeenAt": "2026-11-12T02:00:00Z",
  "attempts": 3
}
~~~

This metadata example must be adjusted to the actual broker: RabbitMQ does not have Kafka-style offsets; routing information will be queue/exchange/routing key and delivery metadata. The original message should only be stored alongside when data policies and permissions permit, with appropriate encryption and retention.

Useful metrics:

| Category | Suggested Metric | Meaning |
|---|---|---|
| Version classification | events_received_total by eventType/schemaVersion | Which writer versions are being seen? |
| Decoding errors | deserialization_failures_total | Serializer, schema ID, or wire format error? |
| Validation errors | contract_rejections_total by reasonCode | Which field or business rule failed? |
| Processing latency | consumer_processing_duration | Did a schema change slow down processing? |
| Backlog | consumer_lag / queue_age | Are failing messages causing a backlog? |
| Retries and DLQ | retries_total, dlq_messages_total | Repeated failures and quarantined volume |
| Side effects | duplicate_suppressed_total | Is idempotency working? |
| Deployment | producer_version, consumer_version | Are there any untested version combinations? |

Metric labels should not contain eventId, orderId, or arbitrary payloads because they increase cardinality and may leak data. Use a reasonCode with a controlled set of values.

Alerts must distinguish a single fixture error from a rising schema error rate after deployment. When the count of failing events rises, rollback must not be executed blindly if the new producer has already emitted data that the old consumer cannot understand.

## 22. CI/CD: Placing Checks at Contract Change Points

A pipeline can be organized in layers:

~~~mermaid
flowchart TD
    S["Change schema, producer, or consumer"] --> V["Syntax + schema validation"]
    V --> G["Compatibility check against registry/history"]
    G --> F["Fixture matrix and semantic contract tests"]
    F --> I["Integration test broker + serializer + handler"]
    I --> R{"Meets release criteria?"}
    R -->|No| B["Block release and report failing version pair"]
    R -->|Yes| C["Canary / rolling deploy"]
    C --> M["Observe schema errors + DLQ + business metrics"]
    M --> O["Expand rollout or perform controlled recovery"]
~~~

**On a schema pull request:**
- Parse and lint the schema; generate code with the right plugin/version.
- Check compatibility against schemas published in the registry.
- Run the reader/writer fixture matrix for still-supported versions.
- Run semantic assertions on value domains, units, and business meaning.

**On a producer pull request:**
- Publish a real event using the active serializer and verify against consumer contracts.
- Check that the event is emitted at the right timing and no event is lost when the DB transaction succeeds.
- Check message key, topic, headers, schema ID, and routing.

**On a consumer pull request:**
- Read old/new, malformed, and boundary fixtures.
- Verify the handler, side effects, retries, idempotency, DLQ, and error metrics.
- Test at least the version skew between the current build and the version running in production.

**Before production rollout:**
- Determine the deploy order suited to backward/forward/full compatibility.
- Check actual running producer/consumer counts and the compatibility window.
- Choose canary settings, metric guardrails, and stop conditions.
- Prepare a recovery path in case new messages have already been sent.

Pipelines should report contextual errors like **Writer v3 → Reader v1, field salesChannel, enum unsupported**, rather than a generic "contract failed." Never switch compatibility mode to NONE in CI just to force through a difficult error.

## 23. Rollout and Rollback When New Messages Are Already in the Broker

A major difference from synchronous HTTP changes is: **emitted messages may remain in the broker after the producer is rolled back**. Thus, rolling back an application is not always sufficient.

Scenario:

~~~text
T0: Writer v1 + Reader v1
T1: Reader v2 deployed, reads both v1 and v2
T2: Writer v2 emits new data
T3: Business bug found, want to rollback
T4: Broker still holds unprocessed v2 messages
~~~

If rolling back the reader to v1 when v1 does not understand v2, the consumer will fail immediately upon startup. Remediation approach:

1. **Halt rollout expansion**, identify emitted message versions and timestamps/offsets.
2. **Keep a compatible reader** or adapter/upcaster capable of reading already-existing data.
3. **Roll back the producer** if new emission behavior is the cause, without breaking the read path for in-flight messages.
4. Process backlogs, DLQs, and already-triggered side effects per business policy.
5. Roll back the consumer to an old version only after proving it handles remaining data or isolating incompatible data via an approved plan.
6. Confirm consumer lag/queue age, error rates, and business state return to normal.

For breaking schema changes, you may need a **forward-compatible reader**, a separate topic, or a roll-forward fix plan rather than trying to roll all services back simultaneously.

Rollback decisions must evaluate **code, schemas, in-broker data, and side effects**, not just container images.

## 24. Comprehensive Case Study: Adding Sales Channel to Order Events

**Context:** Order Service currently sends OrderCreated v1. Billing and Inventory read it; Analytics wants to add salesChannel to analyze web/mobile. Teams deploy independently, the topic retains events for 30 days, and a periodic job can replay from the beginning.

**Plan:**

1. Define schema v2 adding salesChannel with an optional/default representation suited to the format.
2. Verify Reader v2 reads Writer v1 across 30 days of history. Generate binary fixtures from schema v1.
3. Verify Reader v1 reads Writer v2 if the producer plans to deploy before all consumers upgrade; specifically test unknown-field handling.
4. Document the semantics of UNKNOWN or null: does it mean historical data lacking info or a new producer bug? Do not conflate the two cases.
5. Register the schema under the right subject, using a compatibility mode covering the required version span.
6. Upgrade and canary Billing/Inventory/Analytics in the determined compatibility order.
7. Upgrade the Order Service producer, emitting v2; monitor error rate, deserialize failures, consumer lag, and salesChannel stats.
8. Test replaying v1 data with current readers, confirming analytics logic is unbroken.
9. If producer rollback is needed, keep v2-capable readers running because v2 messages remain in the broker.
10. Only consider dropping v1 support once retention, replays, and consumer inventories prove conditions are met.

**Subtlety:** the added field may pass schema checks yet skew reports if Analytics treats UNKNOWN as WEB. Contract tests must verify historical values are distinctly grouped as UNKNOWN rather than guessed into a sales channel.

## 25. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Checking only whether JSON/Avro parses | Misses semantic changes | Test values and business side effects |
| Confusing backward with forward | Wrong deploy order | Explicitly write New reader ← Old writer and Old reader ← New writer |
| Comparing only against the immediate previous schema | Very old data replay fails | Check transitive modes when needed |
| Adding optional fields without testing missing/null | v1/v2 consumers behave differently | Fixtures for absent, null, concrete values |
| Changing units while keeping name/type | Silent miscalculations | Rename/re-version and assert conversions |
| Reusing Protobuf field numbers | Old bytes misread with new meaning | reserved numbers/names, schema reviews |
| Mistaking JSON Schema default for auto-filling fields | Runtime missing fields | Test real validators and deserializers |
| Letting producers emit new schemas bypassing registry checks | Bypasses compatibility workflow | Check prior to registration/emission |
| Testing consumers only with in-memory objects | Misses wire format and header bugs | Serializer + broker integration tests |
| Rolling back both producer and reader to old versions | Old reader fails on new messages left in broker | Keep compatible reader and drain backlog |
| DLQ with no owner or replay policy | Failed messages pile up or replay dangerously | Ownership, retention, auditing, bounded replays |
| Generating v1 fixtures with new serializers | Fails to represent historical data | Preserve binary fixtures from old writers |
| Testing only happy paths | Poison messages stall partitions/queues | Test malformed, retry, DLQ, idempotency |
| Ignoring external partners | Third-party consumers break contracts | Consumer inventory and published support lifecycles |
| Treating schema registry as sole source of truth | Misses event timing, partition key changes | Combine contract/integration/semantic tests |

## 26. Practice Exercises

**Exercise A — Version Matrix:** A topic has Writers v1/v2/v3, Consumers v2/v3, and v1 data remains within retention. Build the reader/writer matrix to run in CI. Choose backward or backward transitive, explaining via real replay conditions.

**Exercise B — Avro:** Schema v1 has orderId and amountMinor. Version v2 adds salesChannel. Design the schema and fixtures for missing, null, and concrete values. Write expectations for Reader v2 reading Writer v1 and Reader v1 reading Writer v2.

**Exercise C — Protobuf:** A message has field numbers 1=order_id, 2=amount_minor. The team wants to rename amount_minor to total and add a status field. Identify what preserves binary compatibility vs. what can break semantic/JSON contracts; design a plan avoiding field-number reuse plus a test suite for unknown enums.

**Exercise D — Semantics:** Producer keeps integer type yet changes amount from whole currency units to smallest minor units. Why might the schema registry accept this? Write concrete-amount fixtures verifying consumer calculation accuracy, and plan a two-phase transition.

**Exercise E — Rollback:** Writer v2 emitted 100,000 messages; Reader v2 has a performance bug, and Reader v1 does not understand v2. How will you halt rollout, keep which reader, handle the backlog, and roll back the producer? List conditions to declare the system recovered.

**Exercise F — Integration Test:** Using a test broker, Avro v2 producer, and Java consumer, write scenarios testing schema IDs, subjects, serialization, routing, consumer groups, retries, DLQs, and idempotency. Explain how to isolate test data from production.

**Exercise G — Business Contract:** PaymentCompleted has a completely valid schema yet is published before DB payment confirmation. Design a producer-side test catching this, change the event-recording mechanism for reliability, and write a consumer-side duplicate-prevention test.

## 27. Documenting a Contract So Other Teams Can Test It

A sample contract document should include:

~~~yaml
contract:
  eventType: OrderCreated
  owner: order-service
  destination: orders.created
  format: avro
  schemaSubject: orders.created-value
  compatibilityRequirement: BACKWARD_TRANSITIVE
  retainedWriterVersions: [1, 2, 3]
  fields:
    orderId:
      type: string
      required: true
      meaning: "ID of order created and durably recorded"
    amountMinor:
      type: long
      required: true
      meaning: "Order amount in smallest currency unit"
      constraints: ">= 0"
    salesChannel:
      type: "nullable string"
      required: false
      meaning: "Order origin channel, UNKNOWN when historical data lacks it"
  delivery:
    orderingKey: orderId
    duplicateHandling: "consumer idempotent by eventId"
  tests:
    - "writer v1 -> reader v3"
    - "writer v2 -> reader v3"
    - "writer v3 -> reader v3"
    - "malformed payload -> explicit rejection"
    - "duplicate eventId -> no duplicate side effect"
~~~

This is an illustrative YAML template, not a directly executable Schema Registry config file. Subject names and compatibilityRequirement must match real implementation; notably, if retention/replay requires older versions, the test list must expand accordingly.

The contract owner must know which consumers depend on it, who is authorized to approve breaking changes, version deprecation schedules, and how to notify affected teams in advance.

## 28. Key Takeaways

- **Schema validation** asks if a payload obeys a schema; **compatibility** asks which reader/writer versions can read each other; **contract testing** asks if business semantics and consumer expectations still hold.
- **Backward:** new reader reads old writer. **Forward:** old reader reads new writer. **Full:** both. **Transitive:** must account for historical versions per config and contract.
- Formats have distinct rules: **Avro** relies on writer/reader resolution; **Protobuf** requires preserving field numbers and wire semantics; **JSON Schema** requires checking required/unknown fields and real validator behavior.
- Type-valid schemas do not prevent bugs in **currency units, new enums, emission timing, ordering, routing, or side effects**.
- Testing must include **old-writer fixtures, reader/writer matrices, consumer contracts, broker/serializer integration tests, and replays**.
- Major changes should follow **expand → migrate → contract**, with an explicit deployment order and published version support windows.
- **Rolling back a producer does not delete new messages already in the broker**; maintain compatible readers or appropriate conversion/recovery paths.
- Retries, DLQs, idempotency, observability by schema version, and registry security keep compatibility issues from cascading into system-wide outages.

A trustworthy message contract is one **tested across multiple versions and verified through real behavior**. When producers, consumers, and deployment pipelines share a compatibility matrix and data history, a microservices system can evolve independently without accidentally dropping or misinterpreting each other's messages.
