# Published Contracts, Versioning, and Compatibility

In Domain-Driven Design, a Bounded Context does not only have its own model and language; when exchanging data with other contexts, it must also define a **published contract**. A contract describes the data and meaning that the provider commits to supplying to consumers. Contract versioning is how that commitment evolves over time, while compatibility determines whether existing consumers continue functioning when the provider changes.

These three concepts are tightly connected:

| Concept | Question to Answer | Example |
|---|---|---|
| Published contract | What are other contexts allowed to depend on? | OrderPlaced contains orderId, customerId, total |
| Versioning | How are contract changes managed? | /v1/orders, /v2/orders, or schema version |
| Compatibility | Can current consumers still understand the contract? | Adding an optional field is usually compatible with old consumers |

The goal is not to make all contexts share a single model. Each context still protects its own model; the contract only defines the exchange surface that must remain stable across boundaries.

## 1. Published Contracts Live at Boundaries Between Bounded Contexts

Suppose a sales system has three contexts:

- **Order Context** manages orders, statuses, and totals.
- **Billing Context** manages invoices and payments.
- **Shipping Context** manages deliveries.

Order Context can publish an event:

~~~text
Order Context
    |
    | OrderPlaced
    v
+-----------+       +-------------+
| Billing   |       | Shipping    |
| Context   |       | Context     |
+-----------+       +-------------+
~~~

Billing does not need to know Order Context's `Order` class. Shipping should not read the `Order` aggregate directly either. The published contract sits between them:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "orderId": "ORD-1001",
  "customerId": "CUS-42",
  "total": {
    "amount": 129.90,
    "currency": "USD"
  }
}
~~~

In DDD, this forms part of the Context Map. Relationships between contexts must state who supplies the integration language and who is responsible for adapting when that language differs from internal models.

Crucially, **a contract is not identical to the domain model**. A domain model may contain dozens of properties, invariants, and associations; a published contract should expose only what other contexts genuinely need.

## 2. Contracts Must Describe Meaning, Not Just Structure

Valid JSON does not automatically make a good contract. Consumers need to know:

- Which context `orderId` identifies an order in.
- Which currency `total.amount` uses and whether it includes taxes.
- Whether `eventType` indicates an occurred fact or merely a request.
- Whether `eventVersion` changes based on schema or business meaning.
- Whether consumers can assume event ordering or must handle late-arriving events.
- Which fields are required and which may be absent.

For instance, the following description carries far greater business value than merely documenting `total: number`:

> `total` is the order total at the moment the order is placed, including discounts applied but excluding shipping fees.

If Billing interprets `total` differently, both sides could comply with the JSON schema while still integrating with incorrect business behavior.

Thus, a contract should have at least four layers of information:

~~~text
Contract
├── Shape       → fields, types, required/optional
├── Semantics   → business meaning
├── Rules       → invariants and usage conditions
└── Evolution   → versioning and compatibility policy
~~~

## 3. Published Language Enables Context Communication Without Sharing Domain Models

DDD commonly uses **Published Language** when multiple contexts need a clearly documented exchange language. This language may take the form of JSON events, REST resources, message schemas, or another format.

For example, Order Context has a domain model:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Money total() {
        // Domain rules enforced inside Order.
        return calculateTotal(lines);
    }
}
~~~

Do not turn this class into the contract just because Billing needs `orderId`, `customerId`, and `total`. Instead, Order Context creates dedicated DTOs/events:

~~~java
public record OrderPlaced(
        String eventType,
        int eventVersion,
        String orderId,
        String customerId,
        MoneyPayload total
) {
}

public record MoneyPayload(
        BigDecimal amount,
        String currency
) {
}
~~~

This keeps internal aggregate changes from automatically becoming integration changes.

If Order adds `fraudScore`, changes how `OrderLine` is stored, or replaces its repository, the contract does not necessarily have to change.

## 4. API Contracts and Event Contracts Evolve Differently

There are two common integration patterns.

### API Request/Response

The consumer actively calls the provider:

~~~text
Billing → GET /orders/ORD-1001 → Order
~~~

The provider must preserve its ability to respond to valid requests sent by consumers.

### Domain Events or Integration Events

The provider emits a notification:

~~~text
Order → OrderPlaced → Message Broker → Billing
                                  └──────→ Shipping
~~~

Consumers should not assume the provider will wait or retry on their behalf. Event contracts must specify event schemas, versions, identities, and semantics.

An event typically has an envelope:

~~~json
{
  "eventId": "evt-8c1",
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "occurredAt": "2026-11-18T10:15:00Z",
  "producer": "order-context",
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-42",
    "total": {
      "amount": 129.90,
      "currency": "USD"
    }
  }
}
~~~

`eventId` helps consumers identify the message; `eventType` identifies the message type; `eventVersion` identifies the schema of `data`; `occurredAt` and `producer` aid observability and operations.

## 5. Distinguishing Domain Events from Integration Contracts

Domain events describe meaningful occurrences inside the domain model. Integration events are the form designed to transmit that information across context boundaries.

Example internal domain event:

~~~java
public record OrderPlaced(
        OrderId orderId,
        CustomerId customerId
) {}
~~~

Integration contract:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-42",
    "total": {
      "amount": 129.90,
      "currency": "USD"
    }
  }
}
~~~

The two representations can match, though they are not required to. When Billing needs `total` while the internal domain event does not yet require it, the application/integration layer can construct a separate integration event.

This prevents every change to the domain model from becoming a breaking change for the whole system.

## 6. Versioning Starts from a Change Policy

Versioning is more than bumping a `v2` number. Before incrementing a version, classify the change.

| Change | Typically Compatible? | Example |
|---|---|---|
| Adding an optional field | Yes | adding `discount` |
| Adding an enum value | Conditionally | `status = RETURNED` may break old consumers |
| Renaming a field | No | `customerId` → `buyerId` |
| Removing a field | No | removing `currency` |
| Changing a field type | Usually no | `number` → `string` |
| Changing semantics | No, even if schema stays identical | changing `total` from pre-tax to post-tax |
| Adding a new endpoint | Yes | `GET /orders/{id}/invoice` |
| Changing required fields | Risk of breaking consumers | adding required `shippingAddress` |

A key rule is that **semantic compatibility** matters more than schema compatibility. A field that remains a number yet shifts from "pre-tax price" to "post-tax price" is still a breaking change for consumers.

## 7. Consumer-Driven Contracts and Provider Contracts

A provider can publish an official schema:

~~~text
OrderPlaced v1
  orderId: required string
  customerId: required string
  total: required object
    amount: required number
    currency: required string
~~~

Yet the provider also needs to know what consumers actually use. A consumer-driven contract test can express:

~~~text
Billing expects:
  eventType == "OrderPlaced"
  data.orderId exists
  data.customerId exists
  data.total.amount exists
  data.total.currency exists
~~~

The goal is to catch changes that break consumers before the provider deploys.

However, contract tests do not replace business contracts. A test can verify that `total.amount` exists, yet cannot decide on its own whether `total` includes shipping fees. That meaning must be agreed upon in ubiquitous language and contract documentation.

## 8. Backward Compatibility Rules

A backward-compatible consumer can continue processing new messages within committed bounds.

Example contract v1:

~~~json
{
  "orderId": "ORD-1001",
  "customerId": "CUS-42",
  "total": {
    "amount": 129.90,
    "currency": "USD"
  }
}
~~~

Contract v1.1 adds an optional field:

~~~json
{
  "orderId": "ORD-1001",
  "customerId": "CUS-42",
  "total": {
    "amount": 129.90,
    "currency": "USD"
  },
  "discount": {
    "amount": 10.00,
    "currency": "USD"
  }
}
~~~

Old consumers ignore `discount` and continue processing the message. This change is typically backward compatible.

Conversely, if the provider turns `currency` into an object:

~~~json
"currency": {
  "code": "USD",
  "numericCode": 840
}
~~~

consumers expecting a string will fail. This is a breaking change even though the field name remains `currency`.

## 9. Forward Compatibility Must Also Be Designed

Forward compatibility asks the opposite question: can a new consumer read data produced by an old producer?

If a new consumer requires a field to always be present while old producers never sent that field, the consumer may be incompatible.

A straightforward strategy:

- New fields have sensible defaults.
- Consumers handle missing fields.
- Parsers ignore unknown fields.
- Enums include an `UNKNOWN` branch or appropriate fallback policy.
- Do not infer business meaning from a field's absence unless the contract specifies it.

Java example:

~~~java
public record OrderPlacedPayload(
        String orderId,
        String customerId,
        MoneyPayload total,
        DiscountPayload discount
) {
    public DiscountPayload discountOrZero() {
        return discount == null
                ? DiscountPayload.zero(total.currency())
                : discount;
    }
}
~~~

Defaults are only valid if allowed by the domain. Do not arbitrarily convert missing data into default values.

## 10. Enums Are an Easily Overlooked Source of Breaking Changes

Suppose the initial contract has:

~~~json
{
  "status": "PLACED"
}
~~~

The consumer has code:

~~~java
switch (status) {
    case PLACED -> processPlaced();
    case CANCELLED -> processCancelled();
}
~~~

The provider adds `RETURNED`. If the consumer deserializes the enum strictly, the new message may be rejected.

Therefore, adding an enum value must be treated as a risky change. For integration contracts, strings with fallback handling can be used:

~~~java
public enum OrderStatus {
    PLACED,
    CANCELLED,
    UNKNOWN;

    public static OrderStatus parse(String value) {
        try {
            return value == null
                    ? UNKNOWN
                    : valueOf(value.toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            return UNKNOWN;
        }
    }
}
~~~

This fallback only solves readability. The consumer still needs to decide business behavior when encountering an unknown status.

## 11. When Is a New Version Needed?

Do not bump the major version for every minor change. A clear policy can use:

~~~text
Patch  → documentation fixes, metadata, bug fixes not altering contract
Minor  → compatible data additions
Major  → changes breaking compatibility or semantics
~~~

Example:

~~~text
OrderPlaced v1
       |
       +-- v1.1: add optional discount
       |
       +-- v1.2: add optional couponCode
       |
       +-- v2: change total semantics
               or change customerId into a different structure
~~~

Actual numbering schemes may vary by transport and platform. What matters is maintaining consistent, testable rules.

## 12. Versioning Can Happen at Multiple Layers

Versions can appear in URLs:

~~~text
GET /api/v1/orders/ORD-1001
GET /api/v2/orders/ORD-1001
~~~

or media types:

~~~text
Accept: application/vnd.shop.order+json;version=2
~~~

or event schemas:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 2
}
~~~

With message brokers, versions usually belong in the schema or event type. Do not pick a versioning scheme merely because it is familiar; consider consumer lifecycles, rollout strategies, and parallel execution capability.

Example event migration:

~~~text
                 ┌── Billing v1
Order Context ───┤
                 └── Billing v2
                       |
                       v
                 migrate consumers
                       |
                       v
                 retire v1
~~~

During the transition phase, the provider can emit both contracts or supply an adapter. Support windows for old versions must have an owner and exit criteria.

## 13. Anti-Corruption Layer Protects the Receiving Model

If the provider's Published Language does not align with the consumer's model, the consumer can place an **Anti-Corruption Layer (ACL)** at the boundary.

For example, the provider sends:

~~~json
{
  "customer": {
    "id": "CUS-42",
    "tier": "GOLD"
  }
}
~~~

Billing instead models:

~~~java
public record BillingCustomerId(String value) {}
public record BillingCustomerSegment(Segment value) {}
~~~

The ACL translates:

~~~java
public final class CustomerContractTranslator {

    public BillingCustomer translate(CustomerPayload payload) {
        return new BillingCustomer(
                new BillingCustomerId(payload.id()),
                toSegment(payload.tier())
        );
    }

    private BillingCustomerSegment toSegment(String tier) {
        return switch (tier) {
            case "GOLD" -> new BillingCustomerSegment(Segment.PREMIUM);
            case "SILVER" -> new BillingCustomerSegment(Segment.STANDARD);
            default -> new BillingCustomerSegment(Segment.UNKNOWN);
        };
    }
}
~~~

The ACL is where mappings and adaptation decisions live. As a result, Billing's model avoids carrying terminology specific to Customer Context.

## 14. Contracts Should Have Owners and Lifecycles

An unowned contract easily becomes a dependency no one dares to change.

Metadata can be recorded:

| Field | Example |
|---|---|
| Contract | OrderPlaced |
| Version | 1 |
| Producer | Order Context |
| Consumers | Billing, Shipping |
| Owner | Order Integration Team |
| Compatibility | backward compatible |
| Deprecated at | 2026-06-01 |
| Sunset target | 2027-01-01 |

When a field needs removal, the lifecycle should follow clear steps:

~~~text
Introduce
   ↓
Adopt
   ↓
Deprecate
   ↓
Migrate consumers
   ↓
Verify no active consumers
   ↓
Remove
~~~

Deprecation is meaningful only when consumers have time to migrate. Deleting a field immediately after marking it deprecated can still break the system.

## 15. A Good Contract Should Withstand Internal Changes

Suppose Order Context changes from:

~~~text
Order
 └── List<OrderLine>
~~~

to:

~~~text
Order
 └── OrderItems
       └── PricingSnapshot
~~~

If the contract only publishes:

~~~json
{
  "orderId": "ORD-1001",
  "total": {
    "amount": 129.90,
    "currency": "USD"
  }
}
~~~

consumers do not need to know the aggregate structure changed.

This is a useful design criterion:

> Changes inside a Bounded Context should propagate to other contexts only when integration semantics actually change.

If a database or entity refactor breaks integration contracts, the contract boundary may be coupled too tightly to the internal model.

## 16. Complete Example: Evolving OrderPlaced

Initial version:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-42",
    "total": {
      "amount": 129.90,
      "currency": "USD"
    }
  }
}
~~~

Version 1.1 adds an optional discount:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-42",
    "total": {
      "amount": 129.90,
      "currency": "USD"
    },
    "discount": {
      "amount": 10.00,
      "currency": "USD"
    }
  }
}
~~~

Later, the business decides `total` must represent the pre-shipping total instead of post-shipping total. This is a semantic change, so `eventVersion = 1` should not be silently retained.

A clear design can introduce v2:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 2,
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-42",
    "pricing": {
      "merchandiseTotal": {
        "amount": 119.90,
        "currency": "USD"
      },
      "shippingFee": {
        "amount": 10.00,
        "currency": "USD"
      }
    }
  }
}
~~~

The new field names clarify semantics instead of forcing consumers to guess what `total` means.

## 17. Contract Design Checklist

Before publishing a contract, check:

- Does the contract have a clear owner?
- Does each field have clear business meaning?
- Are required and optional fields explicitly specified?
- Are units, currencies, timezones, and precision unambiguous?
- Does the contract inadvertently leak internal domain models?
- Can existing consumers handle anticipated changes?
- Are there policies for enums and unknown values?
- Do missing fields have clear semantics?
- Has a versioning policy been agreed upon?
- Is there an automated way to test compatibility?
- Are deprecation and sunset windows defined?
- Does the consumer need an ACL to protect its own model?

A contract that satisfies technical requirements yet lacks clear semantics remains a weak contract. A contract with clear semantics yet no lifecycle easily becomes an integration burden.

## 18. Connection to DDD Strategic Design

Contracts, versioning, and compatibility bridge **Bounded Contexts** and real-world systems. Context Maps show how contexts depend on one another; Published Language describes the exchange language; ACLs protect the receiving context's model; versioning and compatibility allow that relationship to evolve.

This can be visualized as:

~~~text
                 Context Map
                     │
          ┌──────────┴──────────┐
          │                     │
   Bounded Context A      Bounded Context B
          │                     │
          └──── Published ──────┘
                Contract
                   │
          ┌────────┴────────┐
          │                 │
      Versioning       Compatibility
          │                 │
          └────────┬────────┘
                   │
              ACL / Adapter
                   │
             Consumer Model
~~~

The ultimate goal is keeping each Bounded Context able to evolve alongside its domain while integration relationships maintain clear rules. Published contracts define what is committed, versioning governs changes to those commitments, and compatibility determines which changes can be deployed safely.
