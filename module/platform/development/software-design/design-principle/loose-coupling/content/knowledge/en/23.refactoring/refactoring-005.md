# Replacing Oversized Data Objects with Just-Enough Contracts

A component often needs only a small slice of data to finish its job. Yet in many systems, callers pass an entire domain entity, object graph, or large DTO to a consumer even when the consumer reads only a few fields. For example, an email notification service receives an entire `Order` containing line items, payment details, shipping address, status history, and customer references, when it only needs the recipient's name, email address, order number, and total amount.

Passing broad data structures like this creates unnecessary dependencies. Consumers can access details owned by other modules; entity structural changes can force consumers to change along with them; sensitive data can cross boundaries that have no reason to see it; and tests must construct extensive unrelated state just to invoke a single method.

A **just-enough contract** publishes only the data and behavior needed for a specific interaction. It provides enough for the consumer to fulfill its responsibility while limiting the details the consumer is allowed to depend on. The goal is not creating the tiniest possible object at all costs, but keeping contracts semantically clear, stable, and aligned with ownership boundaries.

This lesson explains how to identify oversized data objects, determine actual consumer needs, design purpose-built requests/responses, choose between passing data and passing identifiers, and refactor safely without altering committed behavior.

## 1. Identify oversized data objects

An object can be oversized for a contract when it carries more information than the consumer needs or lets the consumer depend on the provider's internal structure.

For example:

~~~java
public class Order {
    private OrderId id;
    private Customer customer;
    private Address shippingAddress;
    private List<OrderLine> lines;
    private Payment payment;
    private List<OrderStatusChange> history;
    private PricingBreakdown pricing;
    private InternalRiskAssessment riskAssessment;

    // getters, domain behavior...
}
~~~

The notification service receives the entire object:

~~~java
interface EmailNotificationService {
    void sendOrderConfirmation(Order order);
}
~~~

Yet the implementation reads only:

~~~java
void sendOrderConfirmation(Order order) {
    String recipient = order.getCustomer().getEmail();
    String name = order.getCustomer().getDisplayName();
    String orderNumber = order.getId().value();
    Money total = order.getPricing().total();
    // Render and send email.
}
~~~

The contract allows the notification service to access payment, risk assessment, order history, and line items even though it does not need them. Over time, the consumer may gradually rely on more of those fields, widening the boundary further.

Common signals:

- A method takes a large entity yet reads only a few attributes.
- The consumer must import multiple types belonging to the data-owning module.
- Tests must build a complex object graph even for a small behavior check.
- An unrelated change in the entity forces multiple consumers to recompile or retest.
- An API returns the full record when callers only need a summary.
- Payloads carry unnecessary sensitive or internal information.
- Consumers rely on lazy-loaded relations, causing a seemingly simple call to trigger many queries.
- One generic DTO is shared across multiple use cases with different data requirements.

Field count alone is only an initial signal. An object with many fields can still be an appropriate contract if those fields belong to one concept and the consumer genuinely needs them. Conversely, an object with only three fields can still create tight coupling if they expose internal provider types or semantics.

## 2. Distinguish domain entities, DTOs, and collaboration contracts

Not all data objects serve the same purpose.

| Data type | Purpose | Who owns semantics? |
|---|---|---|
| Domain entity / aggregate | Protect identity, state, and business rules | Domain owning the entity |
| Value object | Represent immutable values and invariants | Domain owning the value |
| DTO / projection | Transfer or present data for a specific read need | Consumer/API contract owns the appropriate shape |
| Command | Express an intent to perform an action | Use case handling the command |
| Event | Announce that an occurrence happened | Publisher owns event meaning and published schema |
| Persistence model | Map stored data | Adapter/infrastructure owns it |

A domain entity typically holds rich behavior and relationships because it protects invariants. That does not mean every consumer should receive that entity. When an entity crosses module boundaries, consumers may depend on details the provider needs the freedom to change.

A DTO is not automatically a good contract either. An `OrderDto` containing 60 fields used for screens, emails, exports, and partner APIs is still an overly broad contract if consumers need different slices. Name and structure them by purpose: `OrderSummary`, `OrderConfirmationData`, `OrderExportRow`, or `OrderDetailsResponse`.

A just-enough contract describes exactly what the consumer needs to know without turning domain entities into universal shared structures.

## 3. Start by asking what the consumer actually needs

Before splitting DTOs, examine each consumer:

1. Which responsibility does the consumer execute?
2. Which fields are actually read?
3. Which fields are used for decisions, and which are purely for display?
4. Is there behavior the consumer should ask the provider to execute instead of reading raw data?
5. Does the consumer need a point-in-time snapshot or the latest live data?
6. Is there sensitive or internal data that should not cross the boundary?
7. Which fields are part of a long-term commitment and which are implementation details?

For example, the notification service may need:

- Order number for display and lookup.
- Recipient name to personalize the message.
- Target email to deliver to.
- Total amount and currency for display.
- Confirmation timestamp to include in the notice.

It probably does not need:

- The entire `Order` aggregate.
- `Payment` or `Customer` entities.
- Risk scoring details.
- Internal state transition history.
- References to repositories or lazy relations.

The findings should be captured as a clearly named contract rather than an ad-hoc field list inside the implementation.

## 4. Create purpose-built DTOs

Instead of passing `Order`, create an immutable type containing only the data needed for order confirmation:

~~~java
public record OrderConfirmationData(
        String orderNumber,
        String recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {
}
~~~

The notification service contract becomes explicit:

~~~java
interface OrderConfirmationSender {
    void send(OrderConfirmationData data);
}
~~~

The application service translates from the domain to the contract:

~~~java
final class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderConfirmationSender notifications;
    private final Clock clock;

    ConfirmOrderService(
            OrderRepository orders,
            OrderConfirmationSender notifications,
            Clock clock) {
        this.orders = orders;
        this.notifications = notifications;
        this.clock = clock;
    }

    void confirm(OrderId id) {
        Order order = orders.get(id);
        Instant confirmedAt = Instant.now(clock);

        order.confirm(confirmedAt);
        orders.save(order);

        OrderConfirmationData data =
                new OrderConfirmationData(
                        order.number(),
                        order.customerName(),
                        order.customerEmail(),
                        order.total(),
                        confirmedAt);

        notifications.send(data);
    }
}
~~~

The notification service only knows `OrderConfirmationData`. It does not import `Order`, `Payment`, `Customer`, or repositories. If the aggregate structure changes, mapping at the application boundary is updated while the notification contract can remain intact.

Purpose-built DTOs also clarify data intent. Reading the signature `send(OrderConfirmationData data)` immediately tells a maintainer what information the method requires.

## 5. Just-enough contracts must preserve semantics, not merely shrink field count

A small yet ambiguous DTO is still a weak contract.

For example:

~~~java
record NotificationData(
        String a,
        String b,
        long amount,
        String status) {}
~~~

The consumer does not know whether `a` is an order number or customer ID, whether `amount` is in cents or whole currency units, or which lifecycle `status` belongs to.

Use meaningful names and types:

~~~java
record OrderConfirmationData(
        OrderNumber orderNumber,
        RecipientName recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {}
~~~

Types like `Money`, `OrderNumber`, and `EmailAddress` can be shared value objects if they have stable semantics and appropriate ownership. If sharing types couples a module to an overly broad domain library, use dedicated contract types and convert at the boundary.

A contract should make clear:

- Units of measurement and currency.
- Time zone or meaning of timestamps.
- Mandatory versus optional fields.
- Null/empty rules.
- Which system an identifier belongs to.
- Allowed statuses and enum values.
- At which point in time the snapshot was taken.
- How incomplete data is handled.

Do not reduce field count by packing multiple distinct concepts into an untyped string or map. A just-enough contract needs minimal dependencies while remaining self-descriptive.

## 6. Choose between passing data and passing identifiers

When a consumer needs an entity's information, two patterns are common:

- Pass a snapshot of the needed data.
- Pass an identifier and let the consumer query via a read contract.

Snapshot example:

~~~java
record OrderShippedEvent(
        OrderId orderId,
        CustomerId customerId,
        String recipientEmail,
        Instant shippedAt) {}
~~~

The consumer immediately has the information needed at the time the event occurred. This helps when an event must be self-contained for processing, or when data must reflect state at emission time.

Identifier example:

~~~java
record OrderShippedEvent(OrderId orderId) {}

interface OrderReadPort {
    OrderShippingDetails findShippingDetails(OrderId orderId);
}
~~~

The consumer fetches the latest data during processing. This reduces message size and avoids copying many fields, yet adds another interaction and a dependency on the read port's availability. Data may also have changed since the event was emitted.

| Criterion | Pass snapshot | Pass identifier |
|---|---|---|
| Data reflected | State when snapshot was created | State when consumer queries |
| Message size | Larger | Smaller |
| Number of calls | Can process immediately | Requires extra query |
| Runtime dependency | Less dependent on read service after receipt | Depends on read service |
| Consistency | Preserves historical event facts | May see newer data |
| Risks | Data duplication, exposing unneeded fields | N+1 queries, mutated data, unavailable service |

Neither option fits every scenario. For historical events, snapshots are often important because consumers need to know what was true at emission time. For screens displaying live status, identifiers and queries may be more suitable.

Avoid passing only an ID and forcing the consumer to call back to the provider repeatedly for individual fields. When data is needed, offer a just-enough query contract returning an appropriate projection.

## 7. Avoid overly thin contracts that cause chatty communication

Shrinking objects does not mean splitting every field into a separate API. If a consumer must make five calls to assemble one message, the boundary becomes chatty:

~~~java
String name = customerReader.findName(customerId);
String email = customerReader.findEmail(customerId);
String address = customerReader.findAddress(customerId);
Money total = orderReader.findTotal(orderId);
Instant confirmedAt = orderReader.findConfirmedAt(orderId);
~~~

This creates multiple calls, multiple failure points, and the risk of values coming from different points in time. Over a network, latency cost becomes even clearer.

A purpose-built projection is usually better:

~~~java
record OrderNotificationView(
        String recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {}

interface OrderNotificationQuery {
    OrderNotificationView getForConfirmation(OrderId orderId);
}
~~~

A just-enough contract balances two extremes:

- Too broad: the consumer receives the internal model and can couple to many details.
- Too thin: the consumer must make multiple calls or stitch data from inconsistent sources.

Design around a meaningful use case and a reasonable interaction count.

## 8. Do not pass objects capable of mutating provider state

A data contract should not grant a consumer permission to mutate an aggregate belonging to another module.

For instance, passing an `Order` with public setters:

~~~java
void notifyCustomer(Order order) {
    order.setStatus(OrderStatus.CANCELLED);
}
~~~

The consumer could accidentally or intentionally alter entity state without going through the owning module's rules. This breaks encapsulation and makes invariants hard to protect.

Use immutable DTOs or read-only projections:

~~~java
public record OrderSummary(
        OrderNumber number,
        OrderStatus status,
        Money total) {}
~~~

If a consumer needs to request a change, use a command through a port:

~~~java
record CancelOrderCommand(
        OrderId orderId,
        CancellationReason reason) {}

interface OrderCancellation {
    CancellationResult cancel(CancelOrderCommand command);
}
~~~

Reading data and requesting changes are two distinct contracts. Queries return projections; commands express intent and let the owning module enforce rules.

Do not turn a DTO into an object packed with setters or callbacks enabling consumers to edit source data. A read contract should be immutable; a state change request should go through a named behavior with clear outcomes.

## 9. Restrict data by ownership and security

Oversized objects broaden the data flowing through a system. Consumers may receive unnecessary data such as phone numbers, addresses, payment details, internal notes, or risk assessments.

Just-enough contracts support the principle of data minimization:

- Pass only fields required for the defined purpose.
- Do not send secrets or personal data if the consumer lacks a reason and authorization.
- Avoid ORM entities that can pull in sensitive relations.
- Do not log full DTOs if they contain personal or secret fields.
- Define snapshot retention periods and where consumers may store data.
- Enforce access control at API or message boundaries rather than relying on consumers "not reading" a field.

For example, an analytics service may only need customer segment, region, and group totals. It may not need emails or full street addresses. Creating a dedicated `OrderAnalyticsFact` reduces data exposure and keeps analytics decoupled from the order entity.

Do not treat creating a new DTO as the sole security control. Apply caller authentication, authorization, encryption in transit/at rest, and log governance per system policy.

## 10. Avoid a single generic DTO shared across use cases

An `OrderDto` often starts small and keeps growing fields as individual consumers ask for more data:

~~~java
record OrderDto(
        String id,
        String customerName,
        String email,
        String phone,
        Address address,
        List<OrderLineDto> lines,
        PaymentDto payment,
        RiskDto risk,
        List<StatusDto> history,
        InvoiceDto invoice) {}
~~~

Over time, every API returns this object, even though list views only need number, status, and total; emails need recipient and confirmation details; and exports need a different field set.

Split by purpose:

~~~java
record OrderListItem(
        OrderNumber number,
        OrderStatus status,
        Money total) {}

record OrderConfirmationData(
        OrderNumber number,
        RecipientName recipient,
        EmailAddress email,
        Money total,
        Instant confirmedAt) {}

record OrderExportRow(
        OrderNumber number,
        CustomerReference customer,
        Money subtotal,
        Money tax,
        Money total,
        Instant createdAt) {}
~~~

These types may intentionally duplicate some data. Duplicating a few fields across contracts is not inherently bad design; it helps each consumer keep a stable contract independent of internal models.

However, avoid creating dozens of nearly identical DTOs if they represent one stable concept with one owner. Name by purpose, evaluate each contract's lifecycle and change frequency, and split when consumer needs genuinely diverge.

## 11. Keep a boundary between persistence models and API models

A common mistake is returning ORM entities directly from repositories or controllers:

~~~java
@GetMapping("/{id}")
Order getOrder(@PathVariable String id) {
    return orderRepository.findById(new OrderId(id));
}
~~~

This can expose:

- Internal fields and lazy relationships.
- Table structures and persistence annotations.
- Entity lifecycle details.
- Data not intended for callers.
- Database changes that should never become API changes.

Create response models tailored to the use case:

~~~java
record OrderDetailsResponse(
        String orderNumber,
        String status,
        List<OrderLineResponse> lines,
        MoneyResponse total) {}

@GetMapping("/{id}")
OrderDetailsResponse getOrder(@PathVariable String id) {
    Order order = orderQueries.getDetails(new OrderId(id));
    return orderResponseMapper.toResponse(order);
}
~~~

The controller or application adapter owns the mapping. API contracts can be versioned and evolved through a publication process while entities and database schemas refactor independently.

Do not let controllers reach deep into entity graph fields on their own. Creating query projections or mappers with clear ownership limits coupling to internal structures.

## 12. Design contracts for events and messages

Events consumed by many subscribers need special care because producers do not know every consumer or their upgrade schedules.

An overly broad event:

~~~json
{
  "eventType": "OrderUpdated",
  "order": {
    "id": "ORD-1001",
    "customer": {
      "name": "An",
      "email": "an@example.test",
      "phone": "..."
    },
    "payment": {},
    "risk": {},
    "history": [],
    "lines": []
  }
}
~~~

If consumers only need to know that an order shipped, a dedicated event is clearer:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderShipped",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T10:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "shipmentId": "SHP-501",
    "shippedAt": "2026-12-11T09:58:00Z"
  }
}
~~~

A specialized event has a name expressing what occurred and data sufficient for consumers to react. If consumers need the shipping address as of dispatch time, explicitly decide whether to include that snapshot in the event or use a history-guaranteed query. Never dump an entire aggregate into an event just so one consumer can grab one field.

For event contracts, define:

- Mandatory and optional fields.
- Event and aggregate identifiers.
- Occurrence timestamp and version.
- Enum semantics and units.
- Schema compatibility policy.
- Handling duplicate and out-of-order messages.
- Which personal data is permitted to be published.

## 13. Refactor incrementally from large objects to just-enough contracts

Do not change every consumer at once if a broad contract is widely used. Proceed in steps:

### Step 1: Measure and locate consumers

Find where the large object crosses boundaries. Record which consumer uses which fields and which fields appear merely because the object was available.

### Step 2: Define the target contract

Name it by use case and define required data, semantics, and ownership. Avoid designing DTOs from accidental field lists.

### Step 3: Place mappers at boundaries

Translate from entities or persistence models to contracts. Mapping should live at application boundaries or dedicated adapters, not scattered across consumers.

### Step 4: Keep the old API during transition if needed

Add new methods or compatibility adapters. If the old contract is public, deprecate it on a schedule and provide migration guidance.

### Step 5: Migrate consumers one by one

Each consumer receives only the just-enough contract. Run tests and verify consumers no longer touch internal types.

### Step 6: Verify semantics

Ensure data, units, timestamps, permissions, and behavior do not change unintentionally. If snapshots are taken at a different point than before, evaluate the impact.

### Step 7: Remove the broad data path

Delete old methods only after confirming no consumers remain and compatibility policies are satisfied.

### Step 8: Monitor post-refactor

Observe the number of modules depending on domain entities, payload sizes, call counts, generated queries, and how many consumers change when contracts update.

## 14. Testing just-enough contracts

Tests should prove two things: the consumer receives enough information to do its job, and it does not depend on data outside the contract.

### Unit tests for mappers

~~~java
@Test
void mapsOnlyConfirmationFieldsFromOrder() {
    Order order = sampleOrderWithPaymentAndRiskData();

    OrderConfirmationData data =
            mapper.toConfirmationData(order, FIXED_TIME);

    assertEquals(order.number(), data.orderNumber());
    assertEquals(order.customerEmail(), data.recipientEmail());
    assertEquals(order.total(), data.total());
    assertEquals(FIXED_TIME, data.confirmedAt());
}
~~~

Tests should cover missing emails, empty names, multi-currency totals, or statuses disallowing confirmation. Mappers must not silently supply defaults that alter business meaning.

### Contract tests for consumers

Create fixtures matching the `OrderConfirmationData` schema and verify the consumer can process them without the provider's domain entities or repositories. For API or event contracts, verify serialization, versioning, and required fields.

### Verify sensitive data is not leaked

Check that serialized JSON excludes internal fields like risk assessment, payment tokens, or unrelated personal data. This is a useful safeguard alongside code review and authorization checks.

### Verify interaction counts

If replacing a large object with queries, integration tests can catch N+1 queries or abnormal spikes in call counts. Small contracts must maintain reasonable communication efficiency.

## 15. Evaluating benefits and costs of just-enough contracts

After refactoring, evaluate using observable indicators:

| Aspect | Before | Expected after |
|---|---|---|
| Type dependencies | Consumer imports entity and many relations | Consumer depends on specialized contract |
| Data scope | Passes full object graph | Passes only needed data |
| Test setup | Must construct many related entities | Creates small request/response |
| Internal changes | May affect many consumers | Mapping absorbs changes at the boundary |
| Security | Unnecessary data crosses boundaries | Reduced exposed fields |
| Performance | May trigger lazy queries or large payloads | Can reduce queries/payloads |
| Interaction count | Possibly one call with broad object | Must avoid multiplying into many calls |

Smaller DTOs are not always faster. Mapping can cost CPU, an extra query can increase latency, and many similar DTOs increase maintenance cost. Evaluate both operational costs and change costs, not merely field count.

## 16. Common mistakes

- **Passing full domain entities to all consumers:** exposes internals and widens dependencies.
- **Sharing one generic DTO across all use cases:** couples every consumer to unrelated fields.
- **Splitting DTOs purely by field count:** ignores semantics and usage purpose.
- **Shrinking contracts until consumers make many calls:** creates chatty interfaces and adds latency.
- **Passing only IDs for historical events:** consumers query mutated data and cannot reconstruct emission-time state.
- **Putting too many fields in snapshots:** bloats payloads and risks leaking personal data.
- **Using untyped maps or strings:** reduces clarity on names, units, and nullability.
- **Allowing consumers to mutate provider entities:** breaks invariants and ownership.
- **Scattered mapping:** multiple consumers interpret the same data differently.
- **Returning ORM entities via APIs:** turns persistence models into public contracts.
- **Creating too many duplicate DTOs:** fragments contracts even when consumers share the same need.
- **Neglecting version management:** legacy consumers fail when schemas change.

## 17. Workflow for designing just-enough contracts

When a component is receiving oversized objects, apply this workflow:

1. **Identify the boundary:** who sends, who receives, and which module owns the source data?
2. **List consumer needs:** which fields are needed to read, decide, or execute an action?
3. **Separate data from behavior:** does the consumer need a snapshot, query, or command?
4. **Pick the contract form:** record/DTO, value object, command, event, or query projection.
5. **Preserve semantics:** clarify names, units, timestamps, nullability, enums, and invariants.
6. **Minimize access:** avoid passing mutable entities or unnecessary sensitive fields.
7. **Place mapping at the boundary:** provider owns entities; contract owns published data.
8. **Balance call count:** avoid both overly broad objects and overly chatty APIs.
9. **Test:** mappers, contracts, serialization, sensitive-data exclusion, and interaction counts.
10. **Migrate under control:** keep adapters/deprecations when needed, migrate consumers, then remove old paths.
11. **Measure results:** monitor type dependencies, payloads, queries, latency, and change costs.

## 18. Checklist

- [ ] Consumers receive only the data needed for their use cases.
- [ ] Contracts are named by purpose rather than using generic DTOs.
- [ ] Domain entities and persistence models are not used as default shared APIs.
- [ ] Requests/responses are immutable where appropriate.
- [ ] Field names, types, units, timestamps, and nullability have clear semantics.
- [ ] Unnecessary sensitive or internal data is excluded from contracts.
- [ ] Consumers cannot mutate aggregate state owned by other modules.
- [ ] Snapshot versus identifier/query is chosen appropriately for consistency requirements.
- [ ] No fragmented call chains causing chatty interfaces or N+1 queries are introduced.
- [ ] Mapping is placed at the appropriate ownership boundary.
- [ ] API/event schemas have compatibility and versioning policies.
- [ ] Tests cover mappers, contracts, serialization, and disallowed data exposure.
- [ ] Consumers were migrated before removing the legacy broad contract.
- [ ] Impacts on coupling, payload size, latency, and maintenance cost have been evaluated.

Replacing oversized data objects with just-enough contracts ensures each component depends only on the information and behavior required for its responsibility. Purpose-built DTOs, query projections, commands, and semantically clear events create boundaries that are easy to test and evolve. By choosing appropriately between snapshots and identifiers, protecting sensitive data, placing mapping at boundaries, and migrating consumers step by step, a system reduces coupling to internal structures while keeping communication complete and efficient.
