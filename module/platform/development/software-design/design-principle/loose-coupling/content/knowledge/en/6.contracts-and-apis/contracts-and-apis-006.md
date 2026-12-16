# Choosing Just-Enough Parameters and Return Values for Operations

## Objectives

An API is a contract between a component providing a capability and a component using that capability. An operation's signature—its name, parameters, return type, and error representation—determines what the caller must know to collaborate. If an API demands too much data, exposes internal models, or returns a broader structure than needed, the caller becomes coupled to unnecessary details. If an API provides too little information, the caller must guess, make multiple calls, or re-implement the provider's rules.

The principle of **choosing just-enough parameters and return values for operations** produces small, clear, and stable contracts. "Just enough" means providing all information needed to perform the operation and every outcome the caller needs to decide its next step, while limiting the data and details shared.

In loosely coupled design, a good contract reduces ripple effects when a component changes how it is implemented. This lesson explains how to identify required inputs, choose meaningful data types, design outcomes and errors, avoid returning exposed internal structures, and validate contracts before publishing.

After this lesson, you will be able to:

- Identify the minimal yet sufficient data for an operation.
- Choose between individual parameters, value types, and request objects.
- Design return values that accurately express the outcomes callers need.
- Avoid ambiguous parameters, overly wide DTOs, and return values that expose internal models.
- Evaluate compatibility and test API contracts.

## 1. Start from the Purpose of the Operation

Before picking a signature, describe the operation in one sentence: what does this component need to do, under what conditions, and what does the caller need to know after the operation completes?

For example, a shipping service needs to calculate delivery fees. Looking only at objects readily available in the application, one might design:

~~~java
ShippingQuote quote(Order order);
~~~

However, the shipping service may only need the delivery address, parcel weight, and shipping speed. Passing the entire `Order` couples the shipping component to a large model containing customer info, payment, promotions, status, and other unrelated details.

The contract can be defined based on actual needs:

~~~java
ShippingQuote quote(
    Address destination,
    ParcelDimensions dimensions,
    Weight weight,
    DeliverySpeed speed
);
~~~

Or group fields that always travel together into a meaningful request:

~~~java
record ShippingRequest(
    Address destination,
    ParcelDimensions dimensions,
    Weight weight,
    DeliverySpeed speed
) {}

ShippingQuote quote(ShippingRequest request);
~~~

Both signatures can be reasonable. The choice depends on field count, relationships among them, reusability, and how the contract will evolve. What matters is that the shipping service receives enough data to calculate fees without having to understand the entire order.

Distinguish between:

- **Data needed for the decision:** information that genuinely affects the outcome of the operation.
- **Conveniently available data:** fields present on a large object that are not needed for the operation.
- **Internal data:** information the caller should not depend on because it is a storage or implementation detail.
- **Non-inferable context:** information such as currency, time zone, or actor identity that must be passed explicitly if it affects the outcome.

An API should accept the data needed for its responsibility, not an entire object merely because that object happens to be at hand at the call site.

## 2. Choose Parameter Types That Express Accurate Meaning

Parameters are part of the contract. Their names and types should help callers pass valid values and understand what those values mean.

### 2.1. Use Domain Types Instead of Ambiguous Primitives

The following signature is hard to understand from type names alone:

~~~java
Money calculateTax(
    long amount,
    String country,
    int category
);
~~~

Callers must remember what unit `amount` uses, whether `country` is an ISO code or full name, and what valid values exist for `category`. Primitives of the same type can also be passed in the wrong order easily.

Meaning can be expressed more clearly:

~~~java
TaxAmount calculateTax(
    Money taxableAmount,
    CountryCode country,
    TaxCategory category
);
~~~

Types like `Money`, `CountryCode`, and `TaxCategory` clarify units, value domains, and validity rules. They can validate data upon construction, surfacing errors close to the input source.

You do not need to create a new type for every string or number. Create value objects when the type carries distinct business meaning, validation rules, units, or custom equality/comparison rules. If a value is used only once and creates no ambiguity, a primitive type may be clear enough.

### 2.2. Use Named Parameters and Avoid Ambiguous Booleans

An operation like:

~~~java
invoiceService.generate(order, true, false);
~~~

gives the reader no clue what the two boolean values mean. Callers must inspect documentation or source code to decipher the flags. As options are added, the signature becomes hard to read and permits many invalid combinations.

Replace them with enums or named option types:

~~~java
invoiceService.generate(
    order,
    InvoiceDelivery.EMAIL,
    InvoiceFormat.PDF
);
~~~

If options have complex combination rules, use a configuration or request object with named fields:

~~~java
record InvoiceOptions(
    InvoiceDelivery delivery,
    InvoiceFormat format
) {}

invoiceService.generate(order, options);
~~~

An enum or options object should contain only choices that genuinely belong to the caller's decision. Do not turn it into a bag of flags allowing the caller to steer the provider's internal algorithm.

### 2.3. Limit Parameter Count by Grouping Cohesive Concepts

A method with many loose parameters easily causes confusion:

~~~java
Reservation reserve(
    String warehouseId,
    String sku,
    int quantity,
    String unit,
    String destinationCode,
    boolean priority
);
~~~

If several values form a meaningful concept, group them:

~~~java
record StockItem(ProductId productId, Quantity quantity) {}

record ReservationRequest(
    WarehouseId warehouse,
    List<StockItem> items,
    Destination destination,
    ReservationPriority priority
) {}

ReservationResult reserve(ReservationRequest request);
~~~

A request object makes field names explicit, simplifies validation, and eases extension. It also keeps the signature more stable when adding a related optional field.

However, do not create a wrapper class just to shrink parameter count. If values have no conceptual relationship, bundling them into a generic DTO can mask low cohesion. Group fields that together describe a specific request, value, or context.

## 3. Just-Enough Parameters Does Not Mean the Fewest Possible

An overly tiny contract can force the provider to guess or query additional data. For example:

~~~java
ShippingQuote quote(ProductId productId);
~~~

If the shipping fee also depends on address, quantity, parcel dimensions, and delivery speed, passing only the product ID is insufficient to compute an accurate result. The service might have to query the order itself, look up customer profiles, or rely on hidden defaults. Those hidden dependencies make behavior hard to control.

Conversely, passing the entire order object can share too much data. The goal is **sufficient for the contract, minimal in scope**.

Evaluate each parameter with these questions:

1. Does the operation truly need this value to execute or enforce rules?
2. Does the caller own the decision for this value, or does another component own it?
3. Does the data type clearly express units, value domain, and meaning?
4. Can the value be reliably derived from another parameter?
5. If this parameter is removed, would the provider have to introduce hidden dependencies or unpredictable defaults?
6. If this parameter is added, does it tightly couple the contract to the caller's internal model?

Do not omit `currency` just because the system currently uses a single currency. If an operation has monetary meaning and may serve multiple markets, currency is part of the semantics. Conversely, do not pass `customerDisplayName` into a tax calculation if the display name does not affect tax rules.

## 4. Design Return Values Around Caller Decisions

Return values need to tell the caller what happened and help it choose the next step. They should represent the public outcome of the operation without exposing internal structure.

For example, a reservation operation might only return a boolean:

~~~java
boolean reserve(ReservationRequest request);
~~~

Returning `false` does not tell whether the reservation failed due to insufficient stock, warehouse unavailability, or an invalid request. If the caller needs to distinguish these cases to inform the user or decide whether to retry, a boolean does not carry enough information.

Return a meaningful result type instead:

~~~java
enum ReservationStatus {
    RESERVED,
    INSUFFICIENT_STOCK,
    WAREHOUSE_UNAVAILABLE
}

record ReservationResult(
    ReservationStatus status,
    ReservationId reservationId
) {
    boolean accepted() {
        return status == ReservationStatus.RESERVED;
    }
}
~~~

The caller can branch on the status. The result type publishes distinctions meaningful to the contract without exposing internal error codes or raw warehouse system response structures.

Not every operation needs a result object. If the caller only needs to know that the operation succeeded and failures are represented by exceptions per the contract, the method can return `void`. If a single computed value is needed, returning the corresponding value object may be the clearest choice.

### 4.1. Choosing Between void, Value, Result Object, and Exception

| Form | Appropriate When | What to Avoid |
|---|---|---|
| `void` | Caller needs no return data; errors are handled per contract | Returning void when the caller needs an ID or status to proceed |
| Single value | Output is a single well-defined value, like `Money` or `TaxAmount` | Returning raw integers or strings lacking units and semantics |
| Result type | Multiple valid business outcomes exist that the caller must distinguish | Leaking stack traces, SQL, or vendor codes into the contract |
| Exception | Operation cannot complete per contract or encounters an error shifting control flow | Using exceptions for all ordinary business outcomes |
| Optional | Result may not exist and absence is a valid case | Using Optional to hide errors or obscure why no result exists |

Distinguish **business outcomes** from **technical errors**. For example, "insufficient stock" can be a normal business outcome the caller must display; "inventory connection timed out" is a technical error that may trigger retry or fallback. The contract must describe this distinction consistently.

## 5. Do Not Return Large Objects or Internal State

An easy way to create tight coupling is to return an entity or internal object simply because the caller wants a few fields.

For example:

~~~java
OrderEntity findOrder(OrderId id);
~~~

If `OrderEntity` is an ORM object containing lazy relationships, persistence state, internal flags, and table structures, callers can become dependent on storage details. Schema or ORM framework changes can ripple across many components.

If the caller only needs the order ID, total, and public status, return a DTO designed for that purpose:

~~~java
record OrderSummary(
    OrderId id,
    Money total,
    OrderStatus status
) {}

Optional<OrderSummary> findOrderSummary(OrderId id);
~~~

DTOs are neither inherently bad nor always required. They are useful for shaping exchanged data, limiting shared fields, and decoupling external contracts from storage models. Avoid creating DTOs that blindly copy every field of an entity when the caller only needs a small subset.

Evaluate return values along these dimensions:

- **Data scope:** return only the fields the caller needs for its specific purpose.
- **Semantics:** use types with clear names and units.
- **Immutability:** prefer immutable values to prevent callers from accidentally mutating provider state.
- **Ownership:** do not return direct references to mutable internal structures.
- **Stability:** avoid coupling the API to frameworks, schemas, or vendor-specific types.

## 6. Bound Collections and Large Payloads

A search operation might return an unbounded list:

~~~java
List<OrderSummary> findOrders(CustomerId customerId);
~~~

As order counts grow, loading all results can consume excessive memory, increase latency, and create an unscalable contract. The caller may only need one page of data or a specific subset of fields.

Pagination can be designed as:

~~~java
record PageRequest(int page, int size) {}

record Page<T>(
    List<T> items,
    int page,
    int size,
    long totalItems
) {}

Page<OrderSummary> findOrders(
    CustomerId customerId,
    PageRequest pageRequest
);
~~~

In systems with large or continuously changing datasets, cursor-based pagination can be more stable than offset-based pagination. The contract must specify result ordering, page size limits, how to advance, and cursor semantics. Do not leave callers to guess ordering or load all data themselves.

For sensitive data or wide records, projections or specialized queries can be offered. Still, avoid creating dozens of endpoints differing by a single field unless they represent distinct, meaningful usage needs. Balance data selection flexibility against the number of contracts to maintain.

## 7. Explicitly Specify Units, Time, and Absent Values

Many APIs have short signatures yet create implicit coupling because both sides interpret data differently.

For example:

~~~java
Receipt charge(long amount, String createdAt);
~~~

Unanswered questions include: is `amount` in VND or cents? Is `createdAt` local time or UTC? Does the string include an offset? May it be empty?

A clearer contract can use value types:

~~~java
Receipt charge(Money amount, Instant requestedAt);
~~~

Or if time is determined by the system itself, do not require passing a timestamp merely so callers supply a default value. The component can use an injected clock for testing and time control.

For each parameter and return field, specify:

- Units and precision.
- Time zone or time conventions.
- Valid value domains and required conditions.
- Meaning of `null`, absent values, and defaults.
- Normalization, rounding, or comparison rules.
- Size and format limits if data travels over the network.

Do not use `null` to represent multiple distinct states such as "unknown," "not applicable," "not found," and "rejected." If those states affect the caller's decisions, express them via explicit types or result statuses.

## 8. Design Requests and Results in Business Language

A good contract lets readers understand its purpose without knowing the implementation. For example, `reserveStock`, `calculateTax`, and `authorizePayment` describe business actions. Names like `processData` or `handleRequest` are usually too generic and force parameters to carry the explanation.

Name request and result types by their meaning:

~~~java
record PaymentAuthorizationRequest(
    OrderId orderId,
    Money amount,
    PaymentMethod paymentMethod
) {}

record PaymentAuthorization(
    AuthorizationId id,
    AuthorizationStatus status,
    Optional<DeclineReason> declineReason
) {}

PaymentAuthorization authorize(PaymentAuthorizationRequest request);
~~~

The request type groups the data needed for an action. The result type communicates business status and the information the caller needs to proceed. It does not need to contain the entire payment object or raw response from the payment gateway.

Be wary of overly broad request objects like `GenericOperationRequest` containing dozens of optional fields shared across many operations. Unrelated fields create invalid states and force the provider to guess which combinations are permitted. Each operation should have a contract tailored to its own purpose.

## 9. Parameters and Return Values Affect API Compatibility

Public contracts can be used by many components or clients. Changing signatures or semantics can affect them even when the internal implementation code remains correct.

Commonly risky changes include:

- Changing parameter types, units, or field meanings.
- Changing return values from a simple type to a structure with different rules.
- Making an optional field required.
- Adding a result status that old callers do not handle.
- Changing how business outcomes and technical errors are distinguished.
- Changing default collection ordering or pagination limits.

When extending a contract, consider:

1. Adding optional fields with well-defined defaults, provided it does not alter old semantics.
2. Creating a new API version or request type when the operation's meaning changes substantially.
3. Maintaining compatibility during a transition period when multiple consumers use it.
4. Publishing new error and result states so callers handle them explicitly.
5. Using contract tests to confirm provider and consumer share the same understanding.

Not every change needs a new version. Adding an optional result field can be compatible if consumers are not forced to read it. Yet changing units from VND to cents while keeping the field name is a contract-breaking semantic change, even though the data type did not change.

## 10. Complete Example: Shipping Quote API

Suppose a place-order use case needs a shipping fee quote. A poor design might pass the entire entity and return the carrier's raw response:

~~~java
WarehouseShippingResponse calculate(OrderEntity order);
~~~

The caller must know the persistence entity and the carrier's structure. If the database or carrier changes, the contract may have to change.

A contract can be designed around business needs:

~~~java
record ShippingRequest(
    Address destination,
    ParcelDimensions dimensions,
    Weight weight,
    DeliverySpeed speed
) {}

record ShippingQuote(
    Money fee,
    EstimatedDeliveryWindow deliveryWindow,
    QuoteValidity validity
) {}

interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}
~~~

An adapter translates between the internal contract and the carrier's API:

~~~java
final class CarrierShippingAdapter implements ShippingQuotePort {
    private final CarrierClient client;

    CarrierShippingAdapter(CarrierClient client) {
        this.client = client;
    }

    @Override
    public ShippingQuote quote(ShippingRequest request) {
        CarrierResponse response = client.getQuote(
            toCarrierPayload(request)
        );

        return mapToShippingQuote(response);
    }
}
~~~

The caller only provides destination, dimensions, weight, and speed; it receives fee, estimated delivery window, and quote validity. Carrier-specific response types stay inside the adapter.

This contract also enables clear testing:

- Use case unit tests confirm the fee and delivery window are used properly.
- Contract tests confirm the adapter converts units and maps statuses properly.
- Integration tests verify real connectivity with the carrier in an appropriate environment.

If the carrier adds internal fields or changes JSON structure, the caller does not need to know as long as the adapter upholds the contract. If the business adds a new delivery option, `DeliverySpeed` can be extended or a compatible contract defined under versioning rules.

## 11. Checklist for Evaluating an API Signature

Before publishing an operation, check:

| Question | Sign of Quality |
|---|---|
| Does the operation name express purpose? | Clear business verb and noun |
| Are parameters truly necessary? | Every parameter affects behavior or is required context |
| Are data types clear in units and meaning? | No guessing what `String`, `int`, or `boolean` represents |
| Is an entire large object passed unnecessarily? | Only contract data is shared |
| Do parameters form a cohesive request? | Request object represents one concept, not an arbitrary bag of fields |
| Is the return value sufficient for the next step? | Caller knows outcome, status, and needed data |
| Is internal state exposed? | No mutable references or implementation entities returned |
| Are errors and absence cases clear? | Business outcomes distinguished from technical errors |
| Are collections bounded and clearly ordered? | Appropriate pagination, cursors, or limits |
| Can the implementation change while keeping the contract? | Consumers do not need to know frameworks or vendors |

An API does not need to score perfectly on every criterion by adding excessive layers. Every data type, parameter, and return state should clarify the contract or protect a meaningful boundary.

## Conclusion

Parameters and return values are the core of a collaboration contract. Pass enough data to execute the operation and check rules, use meaningful types, return outcomes that serve the caller's decisions, and keep internal details inside the component that owns them. Just-enough contracts prevent dependencies on large models, implementation types, and hidden state, while keeping APIs easy to understand, test, and evolve over time.
