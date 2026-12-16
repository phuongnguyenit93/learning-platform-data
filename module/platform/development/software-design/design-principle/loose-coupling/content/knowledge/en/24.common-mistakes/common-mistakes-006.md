# Using Overly Generic Data Types That Reduce Contracts to Implicit Conventions

A good collaboration contract tells callers what data means, what an operation expects, and how results should be interpreted. Yet many APIs rely on overly generic types such as `Object`, `Map<String, Object>`, `String`, `List<Object>`, or collections of unnamed primitives. Method signatures stay short and look flexible, while most of the actual meaning gets pushed outside the type system.

For example, a method accepting `Map<String, Object>` might require callers to just know that the key `customerId` must be present, `amount` must be an integer in cents, `currency` must be an ISO code, and `priority` accepts only a few special strings. None of these rules appear in the signature. Callers must read documentation, inspect source code, or run trials to call it correctly.

This creates an **implicit contract**: two components appear to exchange a generic type, yet actually depend on conventions that neither the compiler nor a schema checks thoroughly. When one side renames a key, changes a unit, or adds a value, failures surface at runtime or ripple across multiple consumers.

Loosely coupled design requires right-sized contracts with clear semantics. Named types, records, value objects, enums, sealed interfaces, and managed schemas express what callers may send and receive. The goal is not wrapping every single value in a class, but placing type boundaries where meaning, validity, or contract evolution must be protected.

## 1. Overly Generic Types Hide the Real Contract

Consider a refund processing API:

~~~java
interface RefundService {
    Map<String, Object> refund(Map<String, Object> request);
}
~~~

Callers must guess or memorize the structure:

~~~java
Map<String, Object> request = new HashMap<>();
request.put("paymentId", "PAY-102");
request.put("amount", 4900L);
request.put("currency", "VND");
request.put("reason", "CUSTOMER_REQUEST");

Map<String, Object> result = refundService.refund(request);
String status = (String) result.get("status");
~~~

The signature fails to tell you:

- Whether `paymentId` is an internal ID or a provider reference.
- Whether `amount` is in minor units or display units.
- Whether `currency` permits any arbitrary string.
- Whether `reason` is free text or a controlled code.
- Which fields are required and which are optional.
- Which statuses the result can contain.
- Whether a timeout counts as failed or indeterminate.

One consumer might pass `4900.0`, another `4900`, and a third the string `"4900"`. Type errors emerge only during casting or when the adapter submits an external request.

Generic types reduce what the compiler can verify. They also prevent IDEs from autocompleting fields, make renames unsafe, and cause documentation to drift from implementations.

## 2. Use Structured, Domain-Named Contracts

You can model the request with a record:

~~~java
public record RefundRequest(
        PaymentReference payment,
        Money amount,
        RefundReason reason,
        String idempotencyKey) {
}
~~~

The outcome can be its own dedicated type:

~~~java
public sealed interface RefundResult {
    record Accepted(RefundReference reference)
            implements RefundResult {}

    record Rejected(RefundRejectionReason reason)
            implements RefundResult {}

    record OutcomeUnknown()
            implements RefundResult {}
}
~~~

The signature becomes self-describing:

~~~java
interface RefundPort {
    RefundResult refund(RefundRequest request);
}
~~~

Callers know they must supply a payment reference, money, reason, and idempotency key. Consumers must handle the published outcome variants. The compiler checks parameter types and supports exhaustive handling over sealed hierarchies.

Structured contracts also create clear translation points. An adapter can map `RefundRequest` to the provider's payload and convert external responses into `RefundResult`, keeping partner DTOs and status codes at the integration boundary.

## 3. Identifying Overly Generic Data Types

Common examples include:

| Overly Generic Type | Implicit Convention Typically Hidden | Clearer Design Direction |
|---|---|---|
| `Object` | Callers must know the actual runtime class | Concrete type, interface, or sealed hierarchy |
| `Map<String, Object>` | Key names, value types, required fields, nullability | Record/DTO or validated schema |
| `String` for all IDs | Conflates order ID, customer ID, tokens, external codes | Value objects or distinct ID types |
| `String` for statuses | Valid values and state transitions are unclear | Enum or sealed result |
| `long` for all money amounts | Units, currency, sign, and precision are hidden | `Money` carrying currency and rules |
| `boolean` for multiple outcomes | `true`/`false` obscures specific states | Enum or named result variants |
| `List<Object>` | Elements may vary in type and order may be positional | `List<SpecificType>` or structured element type |
| Positional arrays | Element meaning exists only in documentation | Record with named fields |
| Schemaless JSON | Consumers guess structure and values | Versioned schema and validation |

Generic types are not always wrong. `Object` may fit generic frameworks or libraries; `Map` fits genuinely open key-value metadata; `String` fits free-form text. Trouble starts when a generic type carries specific domain semantics that remain unexpressed.

## 4. Avoid Using `String` for Every Identifier

A method like this is dangerously easy to mis-invoke:

~~~java
void transfer(String sourceId, String destinationId, String customerId);
~~~

All three parameters are `String`. A caller can pass arguments in the wrong order without a compiler warning:

~~~java
transfer(customerId, sourceId, destinationId);
~~~

Use dedicated identifier types:

~~~java
public record AccountId(String value) {}
public record CustomerId(String value) {}

interface AccountTransfer {
    TransferResult transfer(
            AccountId source,
            AccountId destination,
            CustomerId requestedBy);
}
~~~

The compiler immediately catches passing `CustomerId` where `AccountId` is expected.

Value objects can enforce formatting and invariants:

~~~java
public record AccountId(String value) {
    public AccountId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "AccountId must not be blank");
        }
    }
}
~~~

Distinct types pay off when values share the same physical representation yet differ in meaning, ownership, or lifecycle. You do not need wrappers for every internal string when there is neither confusion risk nor invariants to guard.

In particular, never reuse a single `String id` across internal IDs, partner IDs, and correlation IDs. They may look similar as strings while differing completely in scope and usage.

## 5. Clarify Currencies, Units, and Measurements

Primitive types cannot express units on their own. For example:

~~~java
void charge(String accountId, long amount);
~~~

Callers cannot tell whether `amount` is major currency units, cents, minor units, pre-tax, or post-tax. A factor-of-100 mistake can corrupt financial figures without any compile error.

Use a value object:

~~~java
public record Money(
        long minorUnits,
        Currency currency) {

    public Money {
        Objects.requireNonNull(currency);
    }
}
~~~

The contract becomes explicit:

~~~java
PaymentResult charge(AccountId account, Money amount);
~~~

Similarly, other quantities should carry units wherever confusion can cause bugs:

- `Duration` instead of `long timeout`.
- `Distance` or a unit-qualified type instead of `double distance`.
- `Percentage` instead of `double rate`.
- Explicit-unit temperature instead of an unnamed number.
- `PageSize` and `PageNumber` instead of two interchangeable integers.

You do not need to build a massive units framework. Standard Java types such as `Duration`, `Instant`, and `Currency`—or small value objects where the domain protects units and ranges—go a long way.

## 6. Use Enums for Closed Value Sets, While Managing Extensibility

A `String status` field permits anything:

~~~java
record PaymentView(String paymentId, String status) {}
~~~

Consumers write checks like:

~~~java
if (view.status().equals("SUCCEEDED")) {
    // ...
}
~~~

If the provider switches to `"SUCCESS"` or adds `"REVERSED"`, consumer logic can silently miss cases.

When the value set is controlled, an enum clarifies the contract:

~~~java
enum PaymentStatus {
    PENDING,
    AUTHORIZED,
    CAPTURED,
    DECLINED,
    REVERSED
}

record PaymentView(
        PaymentReference reference,
        PaymentStatus status) {}
~~~

However, an enum in a library or wire contract is also a commitment. Adding a new enum constant can break older consumers that assume an exhaustive fixed set or deserialize against a strict list. In distributed systems, specify how unknown values, schema versions, and compatibility are handled.

When consumers must distinguish known and unknown external values, wrap them in a structured type:

~~~java
sealed interface ExternalStatus {
    record Known(PaymentStatus value)
            implements ExternalStatus {}

    record Unknown(String rawValue)
            implements ExternalStatus {}
}
~~~

Never silently map an unknown status to `DECLINED` or `SUCCESS` just to satisfy parsing. Unknown values should be handled under a safe, observable policy.

## 7. Replace Ambiguous Booleans with Named Outcomes

Booleans work well for simple yes/no questions, but poorly for representing multiple states or business outcomes.

For example:

~~~java
boolean processPayment(PaymentRequest request);
~~~

`false` might mean declined, timed out, authentication failed, service paused, or invalid request. Callers cannot pick the right recovery path.

Use named outcomes:

~~~java
sealed interface PaymentResult {
    record Approved(PaymentReference reference)
            implements PaymentResult {}

    record Declined(DeclineReason reason)
            implements PaymentResult {}

    record PendingReview()
            implements PaymentResult {}

    record OutcomeUnknown()
            implements PaymentResult {}
}
~~~

Consumers handle each case explicitly:

~~~java
switch (result) {
    case PaymentResult.Approved approved ->
            completeOrder(approved.reference());
    case PaymentResult.Declined declined ->
            rejectOrder(declined.reason());
    case PaymentResult.PendingReview ignored ->
            markForReview();
    case PaymentResult.OutcomeUnknown ignored ->
            scheduleReconciliation();
}
~~~

Branch names convey meaning and help readers understand behavior. Booleans remain appropriate for `isExpired()`, `hasPermission()`, or `isEmpty()` when genuinely binary and no reason code is needed.

## 8. Replace `Map` with Records or Typed Schemas

`Map<String, Object>` makes sense when structure is truly open—such as plugin-defined metadata or user-defined attributes. When keys are known and stable, a record is almost always better.

Map contract:

~~~java
Map<String, Object> createUser(
        Map<String, Object> attributes);
~~~

Typed contract:

~~~java
public record CreateUserRequest(
        EmailAddress email,
        DisplayName displayName,
        Locale preferredLocale) {
}

public record CreateUserResult(
        UserId userId,
        UserStatus status) {
}

interface UserRegistration {
    CreateUserResult create(CreateUserRequest request);
}
~~~

Records allow the compiler to check types and IDEs to rename fields safely. Constructors can validate required fields, and API documentation can describe every member clearly.

If part of the data truly needs extensibility, combine typed core fields with an explicit extension map:

~~~java
public record PluginCommand(
        CommandName name,
        Map<String, JsonValue> extensionAttributes) {
}
~~~

Here, the extensible portion is explicitly declared as extension data while core fields remain strongly typed. Define key namespaces, size limits, permitted JSON value types, validation, and handling of unknown keys.

Never let a general map become an unstructured dumping ground for required fields, statuses, sensitive data, and arbitrary metadata.

## 9. Do Not Use `Object` or `List<Object>` to Model Multiple Result Shapes

An API might return `Object` because outcomes vary in shape:

~~~java
Object evaluate(RuleInput input);
~~~

Callers must probe the runtime class using `instanceof`, casts, or reflection. The contract fails to declare valid outcomes.

When outcomes form a closed set, use a sealed interface:

~~~java
sealed interface RuleEvaluation {
    record Allowed(String policyId)
            implements RuleEvaluation {}

    record Denied(String reason)
            implements RuleEvaluation {}

    record NeedsApproval(String approverRole)
            implements RuleEvaluation {}
}
~~~

If a collection contains multiple element kinds, ask whether they share a real abstraction or are merely lumped together. You can define a meaningful interface:

~~~java
interface AuditEntry {
    Instant occurredAt();
    ActorId actor();
}

List<AuditEntry> entries();
~~~

Or a sealed hierarchy when types are controlled:

~~~java
sealed interface AuditEntry {
    record OrderCreated(
            Instant occurredAt,
            ActorId actor,
            OrderId orderId) implements AuditEntry {}

    record PaymentCaptured(
            Instant occurredAt,
            ActorId actor,
            PaymentReference payment) implements AuditEntry {}
}
~~~

Use `List<Object>` only when the consumer genuinely operates over heterogeneous objects and the contract specifies safe interpretation. Otherwise, the element type should express the shared capability consumers rely on.

## 10. Avoid Positional Arrays and Delimited Strings as Contracts

Arrays make contracts depend on positional conventions:

~~~java
Object[] createInvoice();
~~~

Callers must remember that element 0 is the invoice number, element 1 is the total, and element 2 is the creation date. Inserting a field in the middle breaks every consumer silently.

Similarly, delimited strings such as:

~~~text
INV-1001|490000|VND|2026-12-11
~~~

require callers to know field order, delimiter rules, escaping rules, and units.

Use a record with named fields:

~~~java
record InvoiceSummary(
        InvoiceNumber number,
        Money total,
        Instant createdAt) {}
~~~

When exchanging data over files or networks, serialize records into JSON, Avro, Protobuf, or another suitable schema format. Wire formats may differ from internal types, but translation must be controlled in adapters with schema versioning rules.

## 11. Distinguish Optional, Missing, and Null Data

Overly generic types blur the distinction between:

- Field omitted (not sent).
- Field explicitly sent as `null`.
- Field set to an empty value.
- Field not applicable.
- Field unknown due to an older schema version.

For example, in a profile update API, `phone = null` may mean deleting the phone number, whereas omitting `phone` means keeping the current number. Parsing both into the same `null` destroys semantics.

Model updates explicitly to match the protocol. Internally in Java, `Optional<T>` expresses a potentially absent read value, though it is not always suited for update DTO fields because it does not automatically distinguish every wire state.

You can use an explicit field-update type:

~~~java
sealed interface FieldUpdate<T> {
    record Unchanged<T>() implements FieldUpdate<T> {}
    record Set<T>(T value) implements FieldUpdate<T> {}
    record Clear<T>() implements FieldUpdate<T> {}
}
~~~

Callers explicitly state whether to leave unchanged, set, or clear the field. For public APIs, schemas should define precisely how these three cases are represented.

## 12. Generics Need Meaningful Constraints

Generics support structural reuse while preserving type safety:

~~~java
interface Repository<T, ID> {
    Optional<T> findById(ID id);
    void save(T entity);
}
~~~

This can be useful at persistence layers. However, if a business API accepts `Object` or `Map` to avoid defining domain types, generics will not solve the problem on their own.

A good generic abstraction captures genuinely shared behavior:

~~~java
interface ResultHandler<T> {
    void handle(T result);
}
~~~

If every consumer needs different rules for `T`, or an interface carries multiple unrelated type parameters, the abstraction may be overly generic and hard to read.

Check:

- Do type parameters have clear bounds and semantics?
- What can consumers do with `T` without casting?
- Do implementations share consistent contract behavior?
- Is a generic hiding a finite set of business variants that should be a sealed type?
- Is the API trying to support speculative cases with no real demand?

Do not build a generic framework merely to avoid writing a few named records.

## 13. Public Data Types Must Match Module Boundaries

A contract can use concrete types yet still create tight coupling if it exposes the provider's internal classes directly.

For example:

~~~java
public interface ShippingPort {
    InternalShippingAggregate calculate(
            InternalOrderEntity order);
}
~~~

Consumers are forced to depend on internal entities and aggregates. If the shipping module changes persistence or domain structure, consumers may break.

Boundary contracts should use types designed for publication:

~~~java
public record ShippingQuoteRequest(
        Destination destination,
        List<PackageItem> packages) {
}

public record ShippingQuote(
        Money amount,
        Duration estimatedTransitTime) {
}

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}
~~~

Adapters or application services translate between internal types and published types. Contract types should reside in a module or package that consumers are permitted to depend on.

Not every module needs a separate contract library. Within a single application, a small API package may suffice. Across network boundaries, published schemas require independent versioning and validation separate from internal entities.

## 14. Validation Is Part of the Contract

Static types check only part of a contract. A record with `int quantity` can still hold negative numbers; `String currency` can still carry invalid codes; a URI endpoint might use a disallowed scheme.

Enforce invariants at construction time:

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }
    }
}
~~~

Or validate at boundaries:

~~~java
public record CreateOrderRequest(
        @NotNull CustomerId customerId,
        @NotEmpty List<@Valid OrderLineRequest> lines) {
}
~~~

Validation should distinguish malformed input from domain business rule errors. Do not pack all business logic into DTOs; DTOs validate structure and basic value ranges, while the domain model enforces invariants and business decisions.

For data arriving from external systems, never assume JSON parsing into a record guarantees semantic validity. Adapters must validate schemas, versions, enum values, units, and origins.

## 15. Keeping Typed Contracts Evolvable

Concrete types clarify contracts, yet also become commitments consumers rely on. Type changes must be managed:

- Adding a record component can break consumer constructor calls or serialization.
- Renaming fields can break source and wire contracts.
- Adding enum values can break older consumers.
- Changing `long` to `Money` requires migration and adapters.
- Changing sealed hierarchies affects consumers using exhaustive `switch` statements.
- Changing nullability can trigger runtime errors even when static types stay identical.

For Java libraries, evaluate source and binary compatibility. For APIs and messages, manage schema compatibility and older consumer support.

Apply an expand-and-migrate path:

1. Publish the new type with clear semantics.
2. Provide adapters from the old contract when lossless conversion is possible.
3. Mark the old API deprecated with migration examples.
4. Migrate consumers and run contract tests.
5. Remove the old type according to your published versioning schedule.

Do not keep an overly generic type forever just to avoid managing change—and do not swap to a new type without planning for existing consumers.

## 16. When Are Generic Data Types Still Appropriate?

There are cases where generic types accurately reflect the nature of the data:

- Optional plugin-defined extension metadata.
- User-defined custom attribute maps.
- General-purpose JSON processors.
- Frameworks that must inspect objects of unknown concrete types.
- Caches or registries holding genuinely heterogeneous key-value entries.
- Data analytics tools operating over dynamic schemas.

Even when generic types fit, define clear boundaries:

- Specify namespaces and key-naming rules.
- Define supported value types.
- Provide schemas or validators whenever structure is known.
- Specify handling for unrecognized keys and invalid values.
- Cap payload size and nesting depth.
- Avoid mixing extension maps with core domain fields.
- Version the structure if consumers depend on it.

Generic types are the right abstraction when structure is genuinely open. They become an implicit contract when a stable structure is still passed around as arbitrary untyped data.

## 17. Common Mistakes

- **Using `Map<String, Object>` for requests with a known schema:** callers must memorize keys and types.
- **Using `Object` as a return type:** consumers must inspect classes and cast.
- **Using `String` for every ID:** invites mixing identifiers across domains.
- **Using unitless primitives:** amounts, durations, and percentages are easily misinterpreted.
- **Using `boolean` for multi-state outcomes:** collapses rejections, errors, and indeterminate results.
- **Using arbitrary status strings:** typos and new statuses surface only at runtime.
- **Using `List<Object>` for structured collections:** consumers lack clarity on valid element types.
- **Using positional arrays or delimited strings:** ordering and delimiters become implicit conventions.
- **Collapsing missing, null, and empty:** updates can carry unintended meanings.
- **Creating overly generic abstractions:** obscures readability and weakens semantic guarantees.
- **Publishing internal types:** couples consumers to provider entities or frameworks.
- **Assuming records alone enforce contracts:** validation, semantics, and schema evolution are still required.
- **Wrapping every primitive:** adds ceremony without reducing real risk.
- **Changing types without migration:** breaks compilation, deserialization, or runtime behavior in older consumers.

## 18. Process for Replacing Implicit Contracts with Meaningful Types

When encountering an API relying on overly generic types, follow these steps:

1. **Inventory current conventions:** list keys, actual runtime types, units, statuses, nullability, and casts.
2. **Identify consumers:** check which parts each caller actually reads or writes.
3. **Separate open structure from known structure:** open metadata can remain a map; stable requests need typed schemas.
4. **Name in domain language:** create meaningful IDs, amounts, statuses, and request/result types.
5. **Select the right type constructs:** records, value objects, enums, sealed hierarchies, or bounded generics.
6. **Define validation:** required fields, value ranges, units, and unknown-value handling.
7. **Keep internal types inside the provider:** translate at boundaries via adapters or mappers.
8. **Plan evolution:** versioning, deprecation, and legacy consumer handling.
9. **Test the contract:** compile-time checks, validation, serialization, unknown values, and contract tests.
10. **Migrate consumers:** provide migration examples and retire old conventions once safe.

## 19. Checklist

- [ ] Do API signatures express the types and meanings consumers need?
- [ ] Are `Object` and `Map<String, Object>` restricted to genuinely open structures?
- [ ] Are identifiers from different domains kept distinct rather than merged into raw `String`?
- [ ] Do measurements carry explicit units, currencies, or clear semantics?
- [ ] Do statuses and outcomes expose documented value sets?
- [ ] Are booleans restricted to genuinely binary questions?
- [ ] Are positional arrays and delimited strings avoided as unvalidated contracts?
- [ ] Are missing, null, empty, and unknown distinguished wherever business rules require?
- [ ] Do generics have clear purpose and appropriate type bounds?
- [ ] Are internal and framework types kept out of module boundary contracts?
- [ ] Are boundary validation and domain invariants enforced?
- [ ] Is there a clear policy for new values and schema evolution?
- [ ] Are consumers tested with migration paths when types evolve?
- [ ] Are ceremonial wrappers avoided when they protect no real semantics?

Using overly generic data types forces callers and consumers to rely on implicit conventions for key names, runtime types, units, statuses, and nullability. Properly named and typed contracts let compilers, IDEs, validation, and tests collaborate to protect boundaries. Choosing records, value objects, enums, sealed results, or bounded generics intentionally ensures components understand what they exchange and can evolve implementations with minimal unintended ripple effects.
