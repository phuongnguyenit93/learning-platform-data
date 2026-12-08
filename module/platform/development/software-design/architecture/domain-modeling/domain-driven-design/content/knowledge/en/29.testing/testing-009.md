# Testing Events and Cross-Context Integration Contracts

In a Domain-Driven Design (DDD) system, each Bounded Context owns its own model, data, and rules. When one context needs to notify another context of something that happened, it typically publishes an Integration Event via a message broker or equivalent messaging mechanism. Two contexts can be deployed, released, and scaled independently, yet must preserve their communication commitments.

Cross-context integration testing must therefore answer two questions:

- Does the producer emit the exact message promised by the contract?
- Can the consumer understand and process that message with the exact semantics it depends on?

A test checking solely that JSON serializes successfully does not prove two contexts share the same meaning. Conversely, an end-to-end test running across the entire system can catch failures yet often struggles to pinpoint which contract broke. It is necessary to combine contract tests, consumer tests, producer tests, adapter tests, and selective realistic integration tests.

## 1. Why Test Cross-Context Contracts?

Suppose Order Management publishes an `OrderPlaced` event so Inventory reserves stock and Payment initiates billing:

~~~mermaid
flowchart LR
    O[Order Management] -->|OrderPlaced| B[(Message Broker)]
    B --> I[Inventory]
    B --> P[Payment]
~~~

Each context may run as a separate application, database, or team. They do not share transactions and do not necessarily release at the same time.

Seemingly minor changes can break integration:

- Producer renames `orderId` to `id`.
- Producer changes `amount` from minor currency units to a decimal string without notice.
- Consumer assumes currency is always `VND` while producer starts emitting multiple currencies.
- Producer changes the meaning of `OrderConfirmed` from "order confirmed" to "order ready to ship".
- Consumer cannot handle a new event version introducing an extra enum value.
- Producer commits the Order yet fails to record the message for publishing.
- Consumer processes the message successfully yet crashes before acknowledging, causing redelivery.

Contract testing catches structural and communication expectation mismatches early. Other tests must verify semantics, state, and behavior when messages arrive late, duplicated, or out of order.

## 2. Distinguishing Domain Events from Integration Events

A Domain Event describes something meaningful within a Bounded Context. It belongs to that context's internal language and model.

An Integration Event is a published contract for other contexts to consume. It is often derived from one or more Domain Events, yet does not have to share the same structure or naming.

Example in Order Management:

~~~java
public record OrderId(String value) {}

public record OrderPlaced(
        UUID eventId,
        OrderId orderId,
        Instant occurredAt,
        Money total,
        List<OrderLine> lines
) {}
~~~

`OrderPlaced` is an internal Domain Event in this example. When publishing to Inventory, the producer may construct an Integration Event:

~~~java
public record OrderPlacedV1(
        String orderId,
        Instant occurredAt,
        String totalAmount,
        String currency,
        List<OrderLineV1> lines
) {}

public record OrderLineV1(
        String productReference,
        int quantity
) {}
~~~

Integration Events contain only the data consumers need to fulfill their responsibilities. Do not publish an entire Aggregate or internal objects merely because they happen to be in memory.

### 2.1. Contracts Are Language Boundaries

Producers and consumers may call the same concept by different names. For instance, Order Management uses `Order`, while Inventory uses `Fulfillment Request`. Contracts must clearly define meaning at the boundary.

Do not force consumers to understand the producer's entire internal model. An Anti-Corruption Layer (ACL) on the consumer side can translate Integration Events into local commands or domain concepts.

## 3. What Does an Integration Event Contract Contain?

A contract is not just a list of JSON fields. It also encompasses:

- Event name and business meaning.
- Unique message identifier.
- Schema and schema version.
- Meaning of each field, measurement units, and nullability conventions.
- Time and timezone rules.
- Ordering and causality semantics if applicable.
- Event emission preconditions and when the event is considered to have occurred.
- Compatibility policy when schemas evolve.
- Delivery and retry guarantees consumers must account for.

Envelope example:

~~~json
{
  "eventId": "e9f3a7d4-6a0a-4d6f-8a4e-123456789abc",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "producer": "order-management",
  "aggregateType": "Order",
  "aggregateId": "order-123",
  "aggregateVersion": 4,
  "correlationId": "checkout-456",
  "causationId": "place-order-command-789",
  "payload": {
    "orderId": "order-123",
    "occurredAt": "2026-11-18T10:15:00Z",
    "currency": "VND",
    "totalAmount": "1250000",
    "lines": [
      {
        "productReference": "SKU-001",
        "quantity": 2
      }
    ]
  }
}
~~~

This is an illustrative example. A system might place metadata in message headers instead of the body. What matters is that producer and consumer agree on placement, data types, and meaning.

In the Java examples below, `OrderPlacedV1` is the payload; `eventId`, `eventType`, and `schemaVersion` belong to the envelope or message headers managed by the publisher/adapter. `occurredAt` is the business occurrence timestamp and therefore belongs inside the payload in this contract. The broker adapter unwraps the payload before invoking the listener.

### 3.1. Distinguish Business Time from Processing Time

Avoid a single ambiguous timestamp field. Concepts can differ:

| Field | Meaning |
|---|---|
| `occurredAt` | Instant when the business event occurred |
| `publishedAt` | Instant when the producer/publisher emitted the message |
| `receivedAt` | Instant when the consumer received the message |
| `processedAt` | Instant when the consumer completed processing |

Consumers need to know when the event occurred to apply business rules. Operations need to know how long a message was delayed. These two concerns must not be conflated.

### 3.2. Units and Formats Must Be Explicit

Fields like `amount`, `quantity`, `percentage`, and `duration` require clear units or conventions. For instance, is `amount` a decimal string in major currency units or an integer in minor units? Is `quantity` an integer or are decimals allowed? A unit change can remain schema-valid while corrupting business calculations.

## 4. Consumer Contracts and Producer Contracts

Both sides carry distinct responsibilities.

| Side | Commitment | Testing Question |
|---|---|---|
| Producer | Emit the published event and schema accurately | Does the actual emitted message match the contract? |
| Consumer | Accept and process the contract it depends on accurately | Can the consumer parse and interpret valid messages properly? |
| Contract owner | Manage definitions, versioning, and compatibility | Are changes communicated and verified? |

Producer contracts are typically verified by capturing the actual generated message and comparing it against the published schema/expectations.

Consumer contracts are typically verified by feeding contract-compliant sample messages into the consumer and verifying the adapter decodes them properly, produces the right command, and executes expected behavior.

### 4.1. Consumers Should Not Demand Every Field Producers Emit

A consumer should depend only on the contract subset needed for its use case. If a consumer only needs `orderId` and `lines`, it should not fail simply because the producer adds an optional field like `salesChannel`.

This reduces coupling between producer and consumer and enables schema evolution.

### 4.2. Producers Must Not Assume All Consumers Have Upgraded

Producers may deploy before or after consumers. When multiple independent consumers exist, producers must follow the agreed compatibility policy. Do not ship a breaking change solely because consumers in the same repository were updated.

## 5. Schema Tests Differ from Semantic Contract Tests

Schema tests verify data shape:

- Required fields are present.
- Data types match.
- Enums and formats are valid.
- Nested object structures match.
- Versions are supported.

Semantic contract tests verify meaning:

- `OrderPlaced` is emitted only after order placement actually succeeds.
- `totalAmount` represents the total amount in the declared currency.
- `quantity` in the event reflects the stock quantity the consumer must reserve.
- `OrderCancelled` is not synonymous with `PaymentRefunded`.
- Events do not claim goods were shipped when the order was merely confirmed.

A valid schema does not guarantee accurate semantics. For example, the producer might emit `totalAmount` as the pre-discount price instead of the post-discount total defined by the contract. JSON still parses, yet the consumer processes wrong numbers.

## 6. Testing Producers

Producers should be tested at least at three points:

1. Business rules governing when events emit.
2. Mapping from Domain Event to Integration Event.
3. Serialization and publishing contracts.

### 6.1. Testing Event Emission Conditions

For instance, Order Management emits `OrderPlaced` only after order placement succeeds:

~~~java
@Test
void publishesOrderPlacedAfterOrderIsCreated() {
    PlaceOrderResult result = placeOrderService.handle(validCommand());

    assertEquals(OrderStatus.PLACED, result.status());
    assertThat(outbox.findPendingEvents())
            .extracting(OutboxMessage::eventType)
            .contains("OrderPlaced");
}
~~~

Another test must verify failed operations emit no events:

~~~java
@Test
void doesNotPublishOrderPlacedWhenOrderCannotBeCreated() {
    assertThrows(
            InvalidOrder.class,
            () -> placeOrderService.handle(invalidCommand())
    );

    assertThat(outbox.findPendingEvents()).isEmpty();
}
~~~

These examples assume test repositories/outboxes injected into the service. The goal is testing use case behavior without depending on a live broker in unit tests.

### 6.2. Testing Domain Event to Integration Event Mapping

Domain Events should not be serialized directly if they contain internal details or domain types outside the public contract.

~~~java
public record IntegrationEventEnvelope<T>(
        UUID eventId,
        String eventType,
        int schemaVersion,
        T payload
) {}

public final class OrderEventMapper {
    public OrderPlacedV1 toIntegrationEvent(OrderPlaced event) {
        return new OrderPlacedV1(
                event.orderId().value(),
                event.occurredAt(),
                event.total().amount().toPlainString(),
                event.total().currency().getCurrencyCode(),
                event.lines().stream()
                        .map(line -> new OrderLineV1(
                                line.productReference(),
                                line.quantity()
                        ))
                        .toList()
        );
    }

    public IntegrationEventEnvelope<OrderPlacedV1> toEnvelope(
            OrderPlaced event
    ) {
        return new IntegrationEventEnvelope<>(
                event.eventId(),
                "OrderPlaced",
                1,
                toIntegrationEvent(event)
        );
    }
}
~~~

The publisher uses the envelope to carry a stable event ID and contract version, while the payload mapper simply translates domain data to the public schema. Mapping tests:

~~~java
@Test
void mapsDomainEventToPublishedContract() {
    OrderPlaced domainEvent = sampleOrderPlaced();

    OrderPlacedV1 integrationEvent =
            mapper.toIntegrationEvent(domainEvent);

    assertEquals("order-123", integrationEvent.orderId());
    assertEquals("1250000", integrationEvent.totalAmount());
    assertEquals("VND", integrationEvent.currency());
    assertEquals(1, integrationEvent.lines().size());
    assertEquals("SKU-001", integrationEvent.lines().get(0).productReference());
}
~~~

~~~java
@Test
void wrapsPayloadWithStableEventMetadata() {
    OrderPlaced domainEvent = sampleOrderPlaced();

    IntegrationEventEnvelope<OrderPlacedV1> envelope =
            mapper.toEnvelope(domainEvent);

    assertEquals(domainEvent.eventId(), envelope.eventId());
    assertEquals("OrderPlaced", envelope.eventType());
    assertEquals(1, envelope.schemaVersion());
    assertEquals("order-123", envelope.payload().orderId());
}
~~~

Tests should verify units, formats, and semantics, not merely that fields were copied.

### 6.3. Testing Serialization

~~~java
@Test
void serializesOrderPlacedAccordingToContract() throws Exception {
    OrderPlacedV1 event = sampleOrderPlacedV1();

    String json = objectMapper.writeValueAsString(event);
    JsonNode root = objectMapper.readTree(json);

    assertEquals("order-123", root.get("orderId").asText());
    assertEquals("VND", root.get("currency").asText());
    assertTrue(root.hasNonNull("lines"));
}
~~~

When using JSON Schema, Avro, Protobuf, or AsyncAPI, validate serialized messages against the published schema/version. Test the real serializer and its configured naming, date/time, decimal, and enum settings.

## 7. Testing Consumers

Consumers typically consist of a message-receiving adapter, mapper/ACL, Application Service, and Domain Model. Do not test merely that a listener method gets called.

A consumer test can verify:

- Valid messages deserialize cleanly.
- Contracts translate into accurate commands.
- IDs and units map accurately.
- Application layer invokes the right behavior.
- Aggregates preserve invariants.
- Duplicates or invalid events are handled per policy.

### 7.1. Testing Integration Event to Command Mapping

~~~java
public record ReservationLine(
        String productReference,
        int quantity
) {}

public record ReserveInventoryCommand(
        OrderReference orderReference,
        List<ReservationLine> lines,
        Instant orderPlacedAt
) {}
~~~

The ACL translates the contract into local types:

~~~java
public final class InventoryOrderEventMapper {
    public ReserveInventoryCommand toCommand(OrderPlacedV1 event) {
        return new ReserveInventoryCommand(
                new OrderReference(event.orderId()),
                event.lines().stream()
                        .map(line -> new ReservationLine(
                                line.productReference(),
                                line.quantity()
                        ))
                        .toList(),
                event.occurredAt()
        );
    }
}
~~~

A consumer might use `ProductLine` or other data better suited to stock reservation; this example simply illustrates translating a contract into Inventory's domain types.

Mapper tests should check translated identifiers and lines:

~~~java
@Test
void mapsExternalOrderEventToInventoryCommand() {
    ReserveInventoryCommand command =
            mapper.toCommand(sampleOrderPlacedV1());

    assertEquals("order-123", command.orderReference().value());
    assertEquals(
            List.of(new ReservationLine("SKU-001", 2)),
            command.lines()
    );
}
~~~

### 7.2. Testing Consumers Independently of Brokers

A test directly invoking the application handler or message handler with an event fixture verifies mapping and business logic without Kafka/RabbitMQ.

~~~java
@Test
void handlesOrderPlacedEvent() {
    OrderPlacedV1 event = sampleOrderPlacedV1();

    orderPlacedHandler.handle(event);

    verify(reservationService).reserve(
            argThat(command ->
                    command.orderReference().value().equals("order-123")
            )
    );
}
~~~

This test verifies the consumer adapter calls the right use case. It does not prove broker config, serializers, consumer groups, or real transactions work; those need separate integration tests.

## 8. Consumer-Driven Contract Testing

In Consumer-Driven Contract (CDC) testing, consumers describe the interactions and data subsets they rely on. Producers verify their emitted messages satisfy those expectations.

General flow:

~~~mermaid
flowchart TD
    C[Consumer tests define expectations] --> K[Contracts stored/shared]
    K --> P[Producer verification]
    P --> R{Contract valid?}
    R -->|Yes| G[Allow deployment per policy]
    R -->|No| F[Detect breaking change]
~~~

CDC excels when multiple independent consumers consume the same event. It shows producers exactly which contract fields consumers rely upon.

### 8.1. Consumers Declare Only What They Need

For example, Inventory requires:

- `eventType` is `OrderPlaced`.
- `orderId` is the order identifier.
- `lines` contains `productReference` and `quantity`.
- `quantity` is greater than 0.

Inventory does not need to depend on:

- Buyer display name.
- Marketing email.
- UI language.
- Order Management internal metadata.

Contract tests should focus on fields affecting the consumer.

### 8.2. Producer Verification

The producer runs verification against consumer contracts to guarantee emitted messages meet expectations. If the producer removes a required field, changes a type, or drops a value needed by a consumer, verification fails before release.

CDC does not replace schema governance. Shared contracts still need owners, versions, compatibility policies, and deprecation processes.

### 8.3. CDC Must Not Turn Consumers into Producer Owners

Consumers can request data required for their use cases, yet producers retain ownership of semantics and decide what data to publish. If multiple consumers make conflicting demands, discuss the contract rather than dumping every field into the event.

## 9. Testing Schemas and Schema Evolution

Integration Events are contracts with lifecycles. Schemas evolve as the business and consumers evolve.

Potentially compatible changes:

- Adding optional fields with defaults or clear handling conventions.
- Adding metadata that does not affect existing consumers.
- Adding a field that old consumers safely ignore.

Typically breaking changes:

- Removing required fields.
- Renaming fields.
- Changing data types.
- Changing field units or meaning.
- Changing enums such that old consumers fail to parse.
- Converting optional fields into required ones without migration.

Compatibility also depends on format and serializer. Never conclude a change is safe solely because the JSON parser still runs.

### 9.1. Backward Compatibility

Backward compatibility generally means new consumers can read old messages. For example, consumer version 2 still reads event schema version 1.

### 9.2. Forward Compatibility

Forward compatibility generally means old consumers can handle new messages within agreed bounds, such as ignoring unknown fields. This is not guaranteed if consumers use strict enum parsing or reject unknown fields.

### 9.3. Full Compatibility

Some schema registries or governance processes verify both directions. Compatibility definitions must align with your organization's formats, registries, and deployment practices.

### 9.4. Compatibility Testing

A schema evolution test suite might include:

| Consumer | Producer Schema | Expectation |
|---|---|---|
| Consumer v1 | Event v1 | PASS |
| Consumer v2 | Event v1 | PASS if legacy data supported |
| Consumer v1 | Event v2 | PASS only if forward-compatible per contract |
| Consumer v2 | Event v2 | PASS |
| Consumer v1 | Event v3 breaking | FAIL or requires dedicated version route |

Store representative message fixtures for released schemas and run them through new consumers. This catches regressions whenever consumer code changes.

## 10. Versioning Integration Events

When schema changes are incompatible, a clear versioning strategy is required.

Versioning can live in the type name:

~~~text
OrderPlaced.v1
OrderPlaced.v2
~~~

Or in the envelope:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "payload": {}
}
~~~

There is no single mandatory format. What matters is that consumers know how to pick the decoder and producers know which versions are supported.

### 10.1. Bumping Version Does Not Automatically Solve Semantic Changes

If `totalAmount` changes from "pre-tax total" to "post-tax total", bumping `schemaVersion` alone is not enough. The contract must state the new meaning clearly, consumers must confirm it fits their use cases, and a new event type may be warranted to avoid misinterpretation.

### 10.2. Never Alter the Meaning of Past Events

Published events belong to communication history. If business meaning changes, introduce a new contract or new event. Never silently redefine how an old event is interpreted, because old messages may be replayed in the future.

## 11. Testing Nulls, Optional Fields, and Enums

Several contract bugs appear at boundary values:

- Field absent.
- Field explicitly null.
- Field is an empty string.
- Field contains an unknown enum value.
- Empty list.
- Decimal with unexpected scale.
- Timestamp with different timezone.

Contracts must specify the difference between "field omitted", "field null", and "field with default value".

Consumers need a strategy for new enum values. If an enum represents a critical business status, do not silently map unknown values to a default state that triggers side effects. Reject, quarantine, or handle according to the compatibility policy.

## 12. Testing Producer Outbox

Transactional Outbox ensures domain data changes and outbound message records are persisted in the same local database transaction.

~~~mermaid
flowchart TD
    A[Place Order use case] --> T[Local DB transaction]
    T --> O[Save Order]
    T --> B[Insert Outbox message]
    O --> C[Commit]
    B --> C
    C --> P[Outbox Publisher]
    P --> M[(Message Broker)]
~~~

Key tests:

- When Order commits successfully, the outbox record is created.
- When the transaction rolls back, no outbox record commits.
- Publisher fetches pending records and publishes accurate payloads.
- Upon successful publish, the record is marked according to policy.
- If publisher crashes after broker receives the message yet before marking published, the message may be republished; consumers must be idempotent.

### 12.1. Testing Rollback

~~~java
@Test
void orderAndOutboxAreRolledBackTogether() {
    assertThrows(
            RuntimeException.class,
            () -> placeOrderService.handle(commandThatFailsBeforeCommit())
    );

    assertThat(orderJpaRepository.findAll()).isEmpty();
    assertThat(outboxJpaRepository.findAll()).isEmpty();
}
~~~

This test must run inside a real database transaction integration test. Mock repositories cannot prove transactional atomicity.

### 12.2. Testing Publisher Redelivery

Simulate a publisher that publishes successfully yet fails to record published status. When the publisher reruns, the event may be resent with the same `eventId`. Tests should verify `eventId` is not regenerated on each retry.

## 13. Testing Consumer Inbox and Idempotency

An Inbox tracks processed messages. When the same event is redelivered, the consumer detects the duplicate and avoids repeating side effects.

A typical consumer transaction:

~~~text
BEGIN
  insert inbox(consumer, eventId)
  apply local domain change
  save local state
COMMIT
ACK broker message
~~~

Key tests:

- Delivering the same `eventId` twice produces only one local side effect.
- Two independent consumers can both process the same event if each owns its own inbox.
- If the domain update fails, the inbox record rolls back so the message can be retried.
- If commit succeeds yet ACK fails, redelivery is detected as a duplicate.
- Events with different `eventId`s but the same business key must still protect business invariants.

### 13.1. Test Against a Real Database

Inbox unique constraints and transactional behavior must be tested against a database engine compatible with deployment. Mocks do not faithfully replicate race conditions or unique constraint enforcement.

## 14. Testing Duplicates, Retries, and Out-of-Order Events

An event contract should specify metadata needed for consumers to detect duplicates or ordering:

- Stable `eventId`.
- `aggregateId` or business key.
- `aggregateVersion` if per-aggregate ordering matters.
- `occurredAt` for business timing.
- `correlationId` and `causationId` for tracing.

Tests:

| Scenario | Expectation |
|---|---|
| Same `eventId` delivered twice | Side effect occurs only once |
| Older version arrives late | Ignored or handled per policy |
| Newer version arrives before older version | Buffered, retried, or snapshot-updated per policy |
| Missing intermediate version | Gap detected with recovery path |
| Retry after timeout | No double side effects |
| Same business key with different `eventId` | Business invariants remain protected |

Not every consumer requires sequential processing. Audit logs may tolerate out-of-order events; last-state projections may ignore stale events; Inventory reservations may require per-Order ordering. Tests must match the consumer's actual requirements.

## 15. Testing ACLs and Translation Between Two Languages

An Anti-Corruption Layer translates Integration Events into local commands or models. This is a prime spot for semantic errors:

- External statuses mapped to wrong internal statuses.
- External amounts interpreted with wrong currencies.
- A cancellation event mapped to a refund.
- Producer product references used directly as internal `ProductId` without lookup/mapping.

ACL tests should include fixtures covering:

- Valid events.
- Absent optional fields.
- Unknown enum values.
- Unsupported currencies.
- Invalid IDs.
- Older schema versions.

The ACL should turn unintelligible data into an observable integration failure, never silently substituting dangerous defaults.

## 16. Testing Message Brokers and Adapters

Unit tests need no live broker. However, integration tests are required for broker-dependent behavior:

- Topic/queue names and routing keys.
- Real serialization/deserialization.
- Consumer groups and subscriptions.
- Headers and metadata.
- Acknowledgement modes.
- Retries/backoff and dead-letter routing.
- Transactions or offset commits if used.

With Spring Boot, test listeners and publishers using broker test support or Testcontainers. Pick the setup matching the real broker in use.

### 16.1. Testing with a Broker Container

An integration test can:

1. Start a broker container.
2. Start producer and consumer adapters in the test context.
3. Publish a serialized event.
4. Wait for consumer processing using Awaitility or appropriate synchronization.
5. Verify local state or side effects.
6. Clean up data and containers afterward.

Avoid long fixed sleeps waiting for messages when bounded conditional waits can be used. Async tests need explicit timeouts so pipelines never hang.

### 16.2. Tests Should Not Assume Global Ordering

Brokers may guarantee ordering within a partition or queue per configuration, yet never assume global ordering across partitions, topics, or producers. Tests must specify the actual ordering domain and key.

## 17. Testing Contracts with Published Message Fixtures

Maintain a collection of sample messages representing supported contract versions:

~~~text
contracts/
  order-placed/
    v1/
      basic-order.json
      order-with-discount.json
    v2/
      basic-order.json
  order-cancelled/
    v1/
      customer-cancelled.json
      system-cancelled.json
~~~

These fixtures help:

- Verify new consumers can read legacy messages.
- Ensure producers do not accidentally change format.
- Serve as clear examples for integrating teams.
- Support replay and incident investigation.

Fixtures should not be arbitrary samples. Each file should document event type, schema version, scenario meaning, and origin. Never commit PII or production secrets to the repository.

## 18. Testing Event Replay and Projection Rebuilds

Some consumers are read projections rebuildable by replaying events. Test:

- Replaying the same event set produces identical projection state.
- Replay triggers no unintended side effects like resending emails or recharging payments.
- Consumers can start from valid checkpoints or snapshots.
- Legacy schema events decode properly or transform via upcasters.
- Multiple replays do not inflate totals or counts.

Projection handlers should be separated from non-idempotent side effects. If a single handler updates a read model and sends emails, replay will send duplicate emails.

## 19. Testing Dead Letters and Poison Messages

A schema-invalid or contract-violating message must not retry forever.

Tests should verify:

- Transient failures retry per policy.
- Unrecoverable errors route to DLQ or quarantine.
- Original message, `eventId`, error details, and metadata are preserved for investigation.
- Alerts/metrics are recorded.
- Reprocessing after a fix does not cause duplicate side effects.

Not every out-of-order event is a poison message. If a preceding version is missing, the consumer might wait, request replay, or follow policy instead of immediately dead-lettering.

## 20. Testing Contract Security and Privacy

Integration Events travel across brokers, logs, traces, and multiple systems. Contract tests should check:

- No passwords, tokens, secrets, or credentials are published.
- Only personal data strictly required by consumers is published.
- Masking/redaction policies apply in logs.
- Consumers verify permissions and ownership in their own context.
- Events are not trusted blindly solely because they arrived from the broker; verify producers or secure channels per architecture.
- Messages remain traceable without exposing sensitive payloads.

A schema-valid event can still violate data policies if it broadcasts unnecessary sensitive fields.

## 21. Consumer Contracts with Multiple Consumers

One event can be consumed by several contexts:

~~~mermaid
flowchart TD
    P[Order Management] --> T[(OrderPlaced)]
    T --> I[Inventory]
    T --> Pay[Payment]
    T --> N[Notification]
    T --> A[Analytics]
~~~

Each consumer has distinct needs:

| Consumer | Data Potentially Needed |
|---|---|
| Inventory | Product reference, quantity, fulfillment location |
| Payment | Order reference, amount, currency, payment terms |
| Notification | Customer contact reference, locale, order summary |
| Analytics | Event time, category, amount, channel |

Do not bloat a single event to satisfy every demand. Define core contracts, specialized events, or appropriate queries/APIs. Sensitive data should also not be broadcast widely just because one consumer asks for it.

### 21.1. When a Consumer Needs More Data

Options:

- Add optional fields if appropriate and compatible.
- Create a specialized event for the use case.
- Let the consumer query an authorized API/read model.
- Use references so consumers fetch authoritative data.

Base the decision on coupling, latency, consistency, and ownership. Never add fields to an event without considering all existing consumers.

## 22. Verifying Consistency Between Events and Sources of Truth

Events must reflect committed changes per contract. A consumer should never receive an `OrderPlaced` event while the Order transaction rolled back.

Testing should cover:

- Events are published only after local transactions commit.
- Payloads reflect snapshots or facts as defined by the contract.
- Event versions match aggregate versions if required by contract.
- Consumers do not treat events as the source of truth for data owned by another context.
- When needing fresh authoritative data, consumers query the appropriate contract/API.

Outbox ties local state changes to message records. It does not create distributed transactions between producer and consumer; consumers still handle eventual consistency.

## 23. Contract Testing in CI/CD

An integration pipeline may include these stages:

~~~mermaid
flowchart TD
    A[Build producer/consumer] --> B[Unit and mapping tests]
    B --> C[Schema validation]
    C --> D[Consumer contract verification]
    D --> E[Producer contract verification]
    E --> F[Persistence/adapter integration tests]
    F --> G[Broker integration tests]
    G --> H[Compatibility report]
    H --> I{Compatible?}
    I -->|Yes| J[Allow next release step]
    I -->|No| K[Block and require contract resolution]
~~~

Not every pipeline needs to run all integration tests on every commit. Tier by cadence:

- Every commit: fast unit, mapping, schema, and contract tests.
- Pull request or merge: relevant database/broker integration tests.
- Pre-release: compatibility verification against supported contract versions.
- Post-deploy: smoke tests and event flow monitoring.

CI should store contract verification results so teams know which consumers are impacted by a change.

## 24. Testing Contracts Under Independent Deployment

When producers and consumers release independently, avoid testing solely against code from the same commit.

A practical workflow:

1. Consumers publish contract expectations and versions.
2. Producer verification runs against all supported consumer contracts.
3. Verification results are stored alongside builds/versions.
4. Deployment policies check permitted producer-consumer combinations.
5. New consumers deploy once a compatible producer version is live or guaranteed.
6. Producers retire old contracts only after legacy consumers decommission per deprecation policy.

This reduces the "producer deployed before consumers were ready" failure mode.

## 25. Testing Deprecation Strategies

When retiring a field or event version:

- Mark it deprecated in contract documentation.
- Track which consumers still use it.
- Provide a transition window.
- Release compatible consumers first.
- Remove the field/version only once zero consumers depend on it or approved migration is complete.

Tests can verify the new producer still emits the old field during transition and new consumers understand both formats. After removal, compatibility suites must reflect the active supported versions.

## 26. Distinguishing Contract Tests, Integration Tests, and End-to-End Tests

| Test Type | Scope | What It Proves |
|---|---|---|
| Unit test | Mapper, policy, small handler | Local logic is right |
| Schema test | Message against schema | Structure is valid |
| Consumer contract test | Consumer against expectations | Consumer depends only on declared contracts |
| Producer contract test | Producer message against contract | Producer emits what it promised |
| Adapter integration test | Spring/JPA/broker adapters | Real configuration and conversions work |
| Cross-context integration test | Two applications or real adapters | Real message flows pass end to end |
| End-to-end test | Business journey across contexts | Overall behavior of key scenarios |

Do not use one test type to replace all others. Contract tests are faster and more targeted than E2E; E2E remains useful for critical journeys yet must not be the sole mechanism catching mapping bugs.

## 27. A Contract Testing Example with Spring

Suppose Inventory has a listener receiving `OrderPlacedV1`:

~~~java
@Component
public class OrderPlacedListener {
    private final InventoryOrderHandler handler;

    public OrderPlacedListener(InventoryOrderHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(topics = "order-placed")
    public void onMessage(OrderPlacedV1 event) {
        handler.handle(event);
    }
}
~~~

Testing the handler with a fixture:

~~~java
@Test
void consumesPublishedOrderPlacedContract() {
    InventoryOrderHandler handler = mock(InventoryOrderHandler.class);
    OrderPlacedListener listener = new OrderPlacedListener(handler);
    OrderPlacedV1 event = new OrderPlacedV1(
            "order-123",
            Instant.parse("2026-11-18T10:15:00Z"),
            "1250000",
            "VND",
            List.of(new OrderLineV1("SKU-001", 2))
    );

    listener.onMessage(event);

    verify(handler).handle(event);
}
~~~

This verifies method-call wiring, not Kafka deserialization. A separate serialization/deserialization test can use the real configured `ObjectMapper` or serializer:

~~~java
@Test
void roundTripsOrderPlacedMessage() throws Exception {
    OrderPlacedV1 original = sampleOrderPlacedV1();

    byte[] bytes = objectMapper.writeValueAsBytes(original);
    OrderPlacedV1 restored =
            objectMapper.readValue(bytes, OrderPlacedV1.class);

    assertEquals(original, restored);
}
~~~

For records containing Lists or nested objects, equality tests must verify the full payload. When using Avro/Protobuf or custom serializers, tests must exercise those exact serializers instead of substituting Jackson.

## 28. Common Mistakes

### Checking Only That JSON Parses

Messages can parse cleanly yet have wrong units, meaning, or business timestamps. Verify semantic contracts.

### Testing Only Producer or Only Consumer

Producers may emit the right schema while consumers map it wrongly; consumers may pass with fixtures while real producers emit different fields. Verify both sides.

### Exposing Internal Domain Events as Public Contracts

Internal changes can accidentally break consumers. Create Integration Events with explicit schemas and ownership.

### Sharing One Java Class Between Producer and Consumer

Shared libraries can mask serialization/version mismatches and introduce build-time coupling. Use contract schemas/fixtures and independent compatibility tests.

### Running Only End-to-End Tests

E2E tests are slow, hard to diagnose, and often miss schema versions. Add contract and adapter tests.

### Ignoring Legacy Events

New consumers may need to replay old messages. Maintain fixtures for supported versions.

### Skipping Duplicate and Retry Tests

Brokers can redeliver messages. Consumers need idempotency and crash/retry tests.

### Changing Meaning Without Changing the Contract

Unchanged schemas with changed semantics are still breaking changes. Introduce a new version or new event and test against business rules.

### Putting Sensitive Data in Events

Events may be stored and forwarded across many systems. Publish only data consumers genuinely need.

### Consumers Depending on Every Field

This hinders producer evolution. Consumers should require only the contract slice needed for their use case.

## 29. Process for Designing and Testing Contracts

When introducing a new Integration Event:

1. Identify the producer and owner of event semantics.
2. Identify consumers and the use cases the event serves.
3. Name the event after what occurred.
4. Define envelope, payload, field meanings, units, and nullability.
5. Specify event ID, aggregate ID/version, correlation, and causation if needed.
6. Write schemas/contracts and sample messages.
7. Write consumer tests with fixtures.
8. Write producer mapping and serialization tests.
9. Verify compatibility against supported schemas/versions.
10. Test Outbox, Inbox, retries, duplicates, and ordering as needed.
11. Run adapter/broker integration tests.
12. Publish contracts, owners, and deprecation policies.
13. Monitor contract errors and metrics post-deployment.

## 30. Checklist

- [ ] Event has a clear name and business meaning.
- [ ] Producer and contract owner are identified.
- [ ] Internal Domain Events are distinguished from Integration Events.
- [ ] Envelopes have stable event IDs and required metadata.
- [ ] Fields have explicit types, units, nullability, and semantics.
- [ ] Consumers depend only on data needed for their use cases.
- [ ] Both schema validation and semantic contract tests exist.
- [ ] Producer tests verify emission conditions, mapping, and serialization.
- [ ] Consumer tests verify deserialization, ACL, and behavior.
- [ ] Fixtures exist for all supported contract versions.
- [ ] Schema evolution follows a compatibility policy.
- [ ] Breaking semantic changes are versioned or emit new events.
- [ ] Outbox is tested alongside producer transactions.
- [ ] Inbox, duplicates, and retries are tested on the consumer side.
- [ ] Ordering/gaps are tested if required by the use case.
- [ ] Broker adapters, routing, acknowledgements, and DLQ have integration tests.
- [ ] Replays do not repeat unintended side effects.
- [ ] Events contain no unnecessary sensitive data.
- [ ] CI verifies producer-consumer compatibility.
- [ ] Contracts have owners, deprecation policies, and monitoring.

## 31. Conclusion

Testing events and cross-context integration contracts protects communication commitments among independent Bounded Contexts. Producers must prove they emit accurate events, schemas, and semantics after business changes commit. Consumers must prove they interpret contracts, translate via ACLs, and uphold local model invariants.

A reliable strategy combines schema validation, semantic contract tests, consumer-driven contracts, producer verification, fixtures for legacy schemas, Outbox/Inbox testing, retries, duplicates, ordering, and real broker adapter tests. End-to-end tests remain valuable for critical journeys, yet cannot substitute focused checks at each boundary.

When contracts have clear owners, versions, compatibility policies, and CI-integrated test suites, contexts can evolve more independently while catching integration-breaking changes early. That is the goal of testing in DDD: protecting shared language and commitments between models, not merely confirming messages passed through a broker.
