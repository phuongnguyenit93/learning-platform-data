# Reducing Public Surface Area and How Many Details Consumers Must Know

Every method, data type, configuration field, event, and error rule that a component exposes can become something consumers depend on. When the public surface is too broad, consumers must know many details to call it properly, easily become coupled to the implementation, and struggle to adapt when the component changes.

Loosely coupled design requires a contract clear enough for collaboration while exposing only what consumers truly need. Reducing the public surface narrows the number of decisions other components must know, reduces points that can change, and keeps control over the implementation where it belongs.

After this lesson, learners will be able to identify an API surface, distinguish necessary contracts from internal details, design just-enough operations and data types, avoid leaking infrastructure or storage models, and test boundaries from the consumer's perspective.

## 1. What Is the Public Surface?

The **public surface** (or *public API surface*) is the set of parts of a component that consumers can see and use. Depending on the level, this surface can include:

- Public classes, interfaces, functions, methods, and constructors.
- Parameter types, return types, DTOs, enums, and exceptions.
- Data fields, properties, collections, and constants.
- HTTP endpoints, JSON field names, status codes, and protocols.
- Events, message schemas, topics, and versioning rules.
- Configuration, environment variables, command-line options, and default behaviors.
- Rules regarding call ordering, timeouts, retries, atomicity, and possible errors.

An API may have few methods yet still have a large dependency surface if each method requires many internal data types or implicit rules. Conversely, an API with a few clear operations, stable data types, and well-described semantics can be much easier to use.

Treat the public surface as a contract. Once a consumer starts relying on a detail, that detail becomes a compatibility constraint. If it is later renamed, removed, or changed in meaning, the development team may have to update many consumers.

## 2. Why Reduce How Many Details Consumers Must Know?

### 2.1. Reduce Dependence on Implementation Decisions

Consumers only need to know how to request a behavior and interpret the result. If an API forces consumers to know which table, cache, SDK, or algorithm the system uses, an implementation change will propagate across the boundary.

For example, `InventoryService` should provide a `reserve(sku, quantity)` operation. Consumers do not need to know whether quantities are stored in a `Map`, a `stock_balance` table, or a remote warehouse management service.

### 2.2. Reduce the Cost of Learning and Using the API

An API with many similar-looking methods, rarely used options, and hidden states makes it hard for consumers to know what to call. A small API with intent-revealing names and a clear contract helps users focus on the business domain.

### 2.3. Reduce Risk When Making Changes

Each public type, method, or field can have multiple consumers. Narrowing the public surface reduces the number of points requiring backward compatibility and shrinks the scope of verification when making changes.

### 2.4. Increase Substitutability of Implementations

If consumers only depend on a small contract, the component can change its database, library, data structure, or vendor without forcing consumers to change along with it.

## 3. Distinguishing Essential Contracts from Internal Details

Before exposing an API element, ask: "What does the consumer need to know to complete its job?" and "What is merely an implementation choice of the providing component?"

| Information | Typically Part of the Public Contract | Typically Kept Internal |
|---|---|---|
| Business logic | Stock reservation, price calculation, order confirmation | Specific algorithmic steps to perform the operation |
| Data | Product code, quantity, reservation result | Table names, cache keys, collection structures |
| Errors | Insufficient stock, invalid input, retryable outcome | ORM- or SDK-specific exceptions unless part of business guarantees |
| Infrastructure | Consistency guarantees, response latency if required by contract | Database engine, connection pool, HTTP client |
| Configuration | Options the consumer genuinely needs to control | Internal flags, technical thresholds, deployment-specific settings |
| Operations | Retry or idempotency semantics if consumers must rely on them | Thread layout, backoff algorithm, or logging details |

The boundary is not always identical everywhere. A library API may need to expose algorithm options for callers to choose from; a business service usually should not force consumers to control internal technical steps. Decide based on actual consumer needs and how likely each piece of information is to change.

## 4. Example: A Wide API Exposing Too Many Details

Suppose an e-commerce application has an inventory service with the following API:

```java
class InventoryService {
    public Map<String, Integer> getStockMap() {
        // Returns internal storage structure.
        return stockRepository.loadAllAsMap();
    }

    public void updateStockRow(
        String tableName,
        String skuColumn,
        String quantityColumn,
        String sku,
        int quantity
    ) {
        // Consumer must know the table structure and how to write data.
        stockRepository.updateRow(
            tableName, skuColumn, quantityColumn, sku, quantity
        );
    }
}
```

Consumers must know that stock is represented as a `Map`, understand table and column names, and decide how to update quantities themselves. The API does not clearly describe business behavior and allows multiple consumers to implement reservation rules on their own. If the schema changes or an anti-overselling rule is added, every call site may have to change.

The API also exposes numerous technical parameters unrelated to consumer needs. Those parameters turn implementation details into part of the contract.

## 5. Redesigning the API Around Consumer Needs

The contract can be narrowed down to an operation with clear business meaning:

```java
record ReservationRequest(String sku, int quantity) {}

record ReservationResult(
    boolean accepted,
    int remainingQuantity
) {}

interface InventoryPort {
    ReservationResult reserve(ReservationRequest request);
}
```

The implementation keeps the storage structure internal:

```java
class InventoryService implements InventoryPort {
    private final StockRepository stockRepository;

    InventoryService(StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }

    @Override
    public ReservationResult reserve(ReservationRequest request) {
        if (request == null || request.sku() == null
                || request.sku().isBlank() || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }

        return stockRepository.reserveAtomically(
            request.sku(), request.quantity()
        );
    }
}
```

Consumers only need to request a reservation and handle the outcome. `InventoryService` owns the input rules and delegates to the repository for consistent updates. The repository can use a conditional SQL update, a transaction, or another storage mechanism without altering the `InventoryPort` contract.

The contract also needs to describe what happens when stock is insufficient, the SKU does not exist, or the system is temporarily unavailable. If `accepted=false` has multiple meanings, an explicit status outcome or appropriate domain error type can be used. The goal is for consumers to know enough to react properly without knowing internal details.

## 6. Reducing Unnecessary Options and Parameters

### 6.1. Prefer Business-Intent Operations

A method like `reserve` expresses intent better than a generic method like `updateStock`. Business-oriented operation names tell consumers what outcome is guaranteed and avoid forcing them to combine multiple technical steps themselves.

If there are multiple public operations such as `loadStock`, `lockRow`, `decrement`, and `saveHistory`, consumers may have to know the call order and transaction details. Consider grouping sequences of steps that belong to a single rule into one higher-level behavior.

### 6.2. Accept Only Necessary Data

Do not require consumers to pass an entire entity or large object if the operation only needs a few values. For instance, if billing calculation only needs `planId` and `billingPeriod`, an API accepting the entire `CustomerEntity` can expose too many fields and couple callers to the persistence model.

Conversely, do not split a request into too many scattered parameters if they always travel together and represent a single business concept. A small request object can make the contract easier to read.

### 6.3. Avoid Internal Control Parameters

Parameters such as table names, column names, cache types, transaction manager names, or serializer classes are usually implementation details. Expose them only when the consumer is genuinely configuring that capability, such as in a general-purpose infrastructure library.

### 6.4. Be Careful with Configuration and Boolean Flags

A method with multiple boolean flags like `process(order, true, false, true)` forces consumers to memorize what each flag means and which combinations are valid. These can be replaced with specialized operations or named option types when the choices genuinely belong in the contract.

Do not create a public option merely to avoid making an internal decision. Every option increases the number of states and combinations that must be tested, documented, and kept backward compatible.

## 7. Do Not Leak Infrastructure Types and Errors

A contract can look small and still tie consumers to a vendor if public data types are taken directly from an SDK or ORM.

For example, an API returning `HibernatePersistentCollection`, `VendorPaymentException`, or lazy-loaded entities can force consumers to understand the implementation technology. When swapping ORMs or payment providers, consumers have to be modified as well.

Translate infrastructure types in an adapter:

```java
record PaymentRequest(String orderId, long amountInCents) {}
record PaymentReceipt(String paymentId, PaymentStatus status) {}

interface PaymentPort {
    PaymentReceipt charge(PaymentRequest request);
}
```

The adapter translates internal types to the vendor's types and maps technical errors to contract outcomes or errors:

```java
class VendorPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentReceipt charge(PaymentRequest request) {
        try {
            VendorChargeResponse response = client.charge(
                request.orderId(), request.amountInCents()
            );
            return new PaymentReceipt(
                response.reference(), mapStatus(response.status())
            );
        } catch (VendorUnavailableException ex) {
            throw new PaymentTemporarilyUnavailableException(ex);
        }
    }
}
```

Consumers only need to understand `PaymentPort`, `PaymentRequest`, `PaymentReceipt`, and the guaranteed errors. The adapter encapsulates knowledge of the SDK and translates it in one place.

Do not hide errors so thoroughly that consumers cannot react appropriately. If consumers need to distinguish between payment decline, invalid input, and temporary service unavailability, the contract needs to represent those cases clearly.

## 8. Reducing Public Surface Area at the Module and Service Level

### 8.1. Export Only Necessary Module APIs

Within a module, restrict which packages or namespaces are accessible from outside. Helper classes should remain internal in visibility. If the language or build system supports explicit module exports, export only packages belonging to the contract.

### 8.2. Use a Facade or Port When There Are Many Underlying Details

A facade can provide a simple entry point for a group of related operations. A port defines the contract that business logic requires; an adapter implements that contract using a database, SDK, or external service. Both help reduce the number of types consumers must know.

### 8.3. Avoid Exposing Persistence Models

Do not return ORM entities or database rows directly from business APIs if consumers do not need persistence fields and behaviors. Use DTOs or result types designed around the contract to decouple the API lifecycle from the schema.

### 8.4. Keep Events at Business Meaning Level

Public events should describe what happened, such as `OrderPlaced`, along with the data consumers need. Avoid publishing events like `OrderTableRowUpdated` if that is just a storage detail. Event names and schemas can be consumed long-term by many subscribers, so every field needs a clear meaning and compatibility policy.

## 9. Dependency Inversion and Dependency Injection

**Dependency Inversion** keeps high-level logic depending on abstractions that reflect its own needs. For example, `CheckoutService` depends on `PaymentPort`, while `VendorPaymentAdapter` depends on the SDK. The `PaymentPort` contract should not contain SDK-specific data types or exceptions.

**Dependency Injection** supplies the implementation to the consumer, typically via constructor. In production, the composition root can pass `VendorPaymentAdapter`; in tests, a fake `PaymentPort` can be passed.

These two techniques help reduce the details consumers must know when abstractions are kept small and meaningful. There is no need to create an interface for every class. Create abstractions at boundaries that are likely to change, have multiple implementations, or need independent testing.

## 10. Reducing Public Surface While Keeping the API Usable

An API that is too small or overly generic can also cause difficulties. If consumers must call many low-level operations, combine rules themselves, or pass confusing strings of flags, the surface may have few members yet still carry a high cognitive load.

Evaluate an API by both element count and the complexity consumers must understand:

- **Count:** how many methods, data types, options, and fields are exposed?
- **Relevance:** does each element serve an actual consumer need?
- **Concept count:** how many states, call orders, and implicit rules must the consumer understand?
- **Stability:** are the exposed elements likely to change frequently?
- **Discoverability:** do names and documentation help consumers pick the right operation?
- **Consistency:** do operations share common conventions for errors, null, timeouts, and outcomes?

A facade can reduce call counts, but it should not mask important business distinctions. An API should be simple on the consumer side while still faithfully representing the guarantees and outcomes consumers need to know.

## 11. Testing the Public Surface

Boundary tests should verify both contract correctness and that consumers do not depend on internal details.

1. **Test consumers with fakes:** replace real adapters with port fakes to test business logic without initializing an SDK or database.
2. **Provider contract tests:** verify that implementations satisfy published inputs, outcomes, errors, and guarantees.
3. **Compatibility tests:** run existing consumers against new provider versions in contract-change scenarios.
4. **Public API inspection:** review exported types, exceptions, packages, and endpoints; catch leaked infrastructure types or internal fields.
5. **Implementation replacement tests:** swap the storage structure or adapter in tests to confirm consumers still work through the same contract.

When changing an API, classify the change:

| Change Type | Example | Handling |
|---|---|---|
| Compatible addition | Adding an optional field with a sensible default | Can be released independently if old consumers ignore new fields |
| Semantic change | Keeping the return type but changing rounding rules | Requires testing consumers because behavior may change |
| Breaking change | Removing a method or changing a required type | Requires a transition period or new contract version |
| Internal change | Switching from `HashMap` to a database behind the same contract | Consumers need no changes if guaranteed behavior stays intact |

## 12. Process for Reviewing and Narrowing an API

When a component has a large public surface, proceed in order:

1. **List exposed elements.** Include methods, data types, fields, endpoints, events, configuration, and errors.
2. **Identify consumers and usage purposes.** Record who uses which elements and what job they accomplish with them.
3. **Separate contracts from internal details.** Identify which fields, types, or operations merely reflect implementation.
4. **Design operations around needs.** Group technical steps belonging to the same rule into appropriate business behaviors.
5. **Isolate infrastructure types in adapters.** Translate vendor DTOs, exceptions, and protocols into internal contract types.
6. **Narrow visibility.** Keep internal classes and packages unexported; remove unnecessary setters or APIs after verifying consumers.
7. **Add contract tests.** Ensure consumers rely on guaranteed behavior rather than internal structure.
8. **Migrate consumers in phases.** If a used API must be removed, provide a transition period and monitor deprecation progress.

Do not delete an element merely because no references appear in the same repository. Consumers may live in other applications, operational scripts, or external integrations. Verify usage scope before removing a contract.

## 13. Self-Assessment Checklist

- Can consumers complete their jobs through a small set of clear business operations?
- Does the API expose table names, collection structures, SDKs, ORM entities, or vendor-specific exceptions?
- Must consumers know internal call ordering or combine multiple steps themselves to preserve an invariant?
- Does every public parameter and option have a clear reason to be used?
- Does the contract describe outcomes, errors, timeouts, retries, and consistency when consumers need to rely on them?
- Can implementations be swapped without modifying consumers?
- Are internal types and packages kept outside the exported surface?
- Have consumers been verified before removing or changing an API element?

If consumers must know a great deal about how the providing component works, look for implementation decisions that are leaking and move them inside the boundary. If an API provides too little information and forces consumers to implement rules themselves, add an appropriate business contract instead of forcing consumers to reach into internals.

## Conclusion

Reducing the public surface limits the number of contracts and implementation decisions consumers must know. Expose operations based on business needs, keep infrastructure types and errors inside adapters, control internal packages and state, and clearly describe the outcomes and guarantees consumers rely on. Combining abstraction, Dependency Inversion, Dependency Injection, and contract testing allows components to change how they work with fewer ripple effects while keeping the API clear and easy to use.
