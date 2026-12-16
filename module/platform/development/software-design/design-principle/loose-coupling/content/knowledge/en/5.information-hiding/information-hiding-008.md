# Designing Meaningful Operations Instead of Returning Entire Internal Structures

In object-oriented and modular design, a component should expose **operations that express what the consumer wants to do**, while keeping its data organization and processing rules inside. This belongs to the principle of **information hiding**: each component shields design decisions likely to change and provides only a sufficient collaboration contract.

One sign of a weak boundary is a component returning its entire internal structure so callers can read it, make decisions, and mutate state themselves. When that happens, callers must understand how data is organized, how fields relate to one another, and which methods must be called in what order. That knowledge creates tight coupling and causes internal changes to spread to many places.

Instead of exposing structure, design meaningful operations such as `reserveStock(quantity)`, `withdraw(amount)`, `confirmOrder()`, or `calculateShippingQuote(destination)`. The component receiving the request applies its own rules and protects its state. When consumers need to read information, provide targeted queries or results tailored to the need without leaking the entire internal structure.

## 1. Information Hiding Protects Design Decisions

A component typically holds internal decisions such as:

- Whether data is stored in fields, lists, maps, trees, or other structures.
- Which state transitions are permitted and what preconditions govern them.
- Which steps must execute together to preserve consistency.
- Which algorithm is used for calculation or lookup.
- Which technical details are used for persistence, caching, or communicating with external systems.

If callers depend directly on those decisions, the component becomes hard to change. For example, switching from a list to a map for faster lookups may force every site accessing the list to update.

Information hiding establishes a boundary: callers know **what the component can do and what it promises**, without needing to know **how the component accomplishes it**.

```mermaid
flowchart LR
    C[Consumer component] -->|Meaningful operation| API[Public contract]
    API --> I[Internal logic and state]
    I --> D[(Data structure / implementation detail)]
```

The public contract is where a component's capabilities are expressed. Internal state and structures stay behind that boundary, allowing implementers to change how things work without forcing consumers to change alongside them.

## 2. Why Returning Entire Internal Structures Increases Coupling

Suppose an inventory management module tracks stock on hand and quantities reserved for pending orders. A weak design might return a state object containing all fields:

```java
class InventoryState {
    public int onHand;
    public int reserved;
    public Map<String, Integer> reservations;
}

class InventoryService {
    InventoryState getState(String sku) {
        // Directly returns state managed by the module
        return states.get(sku);
    }
}
```

Callers can compute remaining stock and mutate the data themselves:

```java
InventoryState state = inventoryService.getState("SKU-01");

if (state.onHand - state.reserved >= quantity) {
    state.reserved += quantity;
    state.reservations.put(orderId, quantity);
}
```

This approach causes several problems:

1. **Exposing internal structure:** callers know the module uses `onHand`, `reserved`, and a `Map` to manage reservations.
2. **Scattering business rules:** stock-sufficiency checks and state-update mechanics live in callers. Different places may apply different rules.
3. **Risk of breaking invariants:** a caller updates one field and forgets to update a related field, leaving data inconsistent.
4. **Expanding blast radius on change:** changing how reservations are stored or how available stock is computed can force many consumers to edit.
5. **Harder testing and tracing:** state-mutating behavior occurs across many sites instead of being centralized in the module owning the data.

Even when returning a copy or a read-only object, exposing all fields can still couple callers to internal structure and semantics. Protecting write access is necessary, yet hiding design decisions also requires contracts not to leak details consumers do not need to know.

## 3. Exposing Intent-Expressing Operations

The inventory module should accept a reservation request and decide for itself whether the request is valid. Callers express **business intent**, while the module owning the state takes responsibility for enforcing rules.

For example:

```java
enum ReservationStatus {
    ACCEPTED,
    INSUFFICIENT_STOCK
}

class InventoryItem {
    private final String sku;
    private final String displayName;
    private int onHand;
    private int reserved;

    InventoryItem(String sku, String displayName, int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("Invalid initial quantity");
        }
        this.sku = sku;
        this.displayName = displayName;
        this.onHand = initialQuantity;
        this.reserved = 0;
    }

    public String sku() {
        return sku;
    }

    public String displayName() {
        return displayName;
    }

    public ReservationStatus reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        int available = onHand - reserved;
        if (quantity > available) {
            return ReservationStatus.INSUFFICIENT_STOCK;
        }

        reserved += quantity;
        return ReservationStatus.ACCEPTED;
    }

    public void receive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Received quantity must be greater than 0");
        }

        onHand += quantity;
    }

    public int availableQuantity() {
        return onHand - reserved;
    }
}
```

Here:

- `reserve(quantity)` is a business operation: it checks quantity and updates state in one place.
- `receive(quantity)` expresses receiving additional stock and enforces input preconditions.
- `availableQuantity()` is a query returning a specific value needed for display or reporting.
- The `onHand` and `reserved` fields remain private details of the object.

Callers simply use the contract:

```java
ReservationStatus status = inventoryItem.reserve(orderLine.quantity());

if (status == ReservationStatus.ACCEPTED) {
    order.markInventoryReserved();
} else {
    order.markWaitingForStock();
}
```

Callers do not read and overwrite inventory fields themselves. The inventory module controls state transitions and returns a meaningful outcome. If the module later replaces the two integer fields with a `StockLedger` object, the `reserve` contract can stay unchanged.

The example above illustrates an in-memory object boundary. Real applications must also handle concurrency, transactions, and durable persistence as required. Those details should be managed inside the module's implementation or corresponding infrastructure layer; callers should still interact through the business contract.

## 4. Meaningful Operations vs. Generic Getters

Not every data-reading method weakens encapsulation. A query returning a specific value can be a sound part of a contract if consumers genuinely need that information.

For example:

- `availableQuantity()` returns sellable stock.
- `isEligibleForDiscount()` returns the result of a rule.
- `currentStatus()` returns the public status of a workflow.
- `estimatedDeliveryDate(destination)` returns an estimated delivery date.

These queries express meaningful information. They do not force callers to know internal storage structures to compute answers themselves.

Be cautious with generic methods such as:

- `getInternalState()`
- `getAllFields()`
- `getReservationsMap()`
- `getMutableTransactions()`

Such methods easily turn implementation details into public contracts. If a caller needs a slice of information, provide a specific query or a read model designed for that purpose.

| Design | What the Caller Must Know | Assessment |
|---|---|---|
| `reserve(quantity)` | Meaning of the reservation request and outcome | Clear business contract |
| `availableQuantity()` | Meaning of sellable quantity | Narrow query, suitable when reading is needed |
| `getState()` returning all fields | Structure and relationships among internal fields | Likely to create implementation coupling |
| `getReservationsMap()` returning a mutable map | How reservations are stored and updated | Risks exposing and corrupting internal state |

A practical guideline is: **read information through meaningful queries, mutate state through meaningful operations**. There is no need to eliminate getters mechanically; evaluate whether the returned data is part of the contract consumers truly need or merely an internal detail opened up for convenience.

## 5. Designing Just-Enough Public Results

Sometimes callers need several pieces of information to continue their work. In that case, return a result or DTO (*Data Transfer Object*) designed specifically for that need.

For example, an inventory management screen needs an item SKU, display name, available quantity, and low-stock alert status. It does not need the entire internal object containing change history, reservation structures, cache settings, and repository references.

```java
record InventorySummary(
        String sku,
        String displayName,
        int availableQuantity,
        boolean lowStock) {
}

class InventoryQueryService {
    public InventorySummary getSummary(InventoryItem item) {
        int available = item.availableQuantity();

        return new InventorySummary(
                item.sku(),
                item.displayName(),
                available,
                available < 10);
    }
}
```

This illustrates a read model. `InventorySummary` contains only the fields the screen needs to display. If internal inventory storage structures change while display fields stay the same, the read contract can remain unchanged.

When designing public results, keep in mind:

- Include only fields serving a specific use case.
- Use names expressing business meaning rather than copying internal field names.
- Never return objects capable of mutating the module's internal state.
- Clearly specify units, value domains, optional fields, and the meaning of missing data.
- Avoid one giant DTO shared across many consumers with different needs.

A DTO does not automatically make a design good. If a DTO merely copies an entire entity structure or serves as a universal contract for too many purposes, it can still create wide coupling. The size and meaning of a result should stem from the consumer's actual needs.

## 6. Combining Meaningful Operations with Encapsulation and Information Hiding

**Encapsulation** keeps state and related behavior in the same component while controlling how outsiders interact with them. **Information Hiding** determines which design decisions should be kept behind the boundary so they can change independently.

The two concepts reinforce each other:

- Encapsulation protects state and rules from arbitrary modification.
- Information hiding limits which implementation details callers are allowed to know.
- Meaningful operations express the capabilities the component promises to provide.
- Selective results let callers proceed with their work without accessing internal structures.

A good interface therefore typically describes behaviors needed by consumers:

```java
interface Inventory {
    ReservationStatus reserve(String sku, int quantity);
    void receive(String sku, int quantity);
    int availableQuantity(String sku);
}
```

Implementations may use a relational database, an in-memory store, or a remote inventory service. Callers depend only on the contract's operations and result semantics.

If an interface exposes methods such as `getInternalMap()`, `replaceBackingList()`, or `setReservedCounter()`, the abstraction has leaked the very structure it was meant to hide. Having an interface alone is not enough to achieve loose coupling.

## 7. Relationship to Dependency Inversion and Dependency Injection

Dependency Inversion encourages high-level business logic to depend on suitable abstractions rather than directly on infrastructure details. Dependency Injection supplies the implementation of an abstraction to the component using it.

These two techniques organize dependency direction, yet the exposed contract still needs sound design. If an abstraction returns full entities or allows callers to mutate internal structures, components remain tightly coupled to data layout.

For example, an ordering service should depend on an inventory contract expressing business operations:

```java
interface Inventory {
    ReservationStatus reserve(String sku, int quantity);
}

class OrderService {
    private final Inventory inventory;

    OrderService(Inventory inventory) {
        this.inventory = inventory;
    }

    void reserveLine(OrderLine line) {
        ReservationStatus result =
                inventory.reserve(line.sku(), line.quantity());

        if (result == ReservationStatus.ACCEPTED) {
            line.markReserved();
        } else {
            line.markWaitingForStock();
        }
    }
}
```

The implementation is supplied through the constructor. `OrderService` does not need to know which fields store stock levels or how quantity checks are implemented. The contract focuses on the reservation request and business outcome.

When swapping implementations, ensure operation semantics, error rules, and observable guarantees still align with the contract. That is what keeps consumers stable when internal implementations change.

## 8. Testing Behavior Through Contracts

When a component exposes meaningful operations, tests can focus on observable behavior. Tests do not need to access private fields or depend on internal data structures.

For `InventoryItem`, important test cases include:

1. When the requested quantity is valid and stock is sufficient, reservation returns `ACCEPTED`.
2. When the requested quantity exceeds sellable stock, the operation returns `INSUFFICIENT_STOCK`.
3. After a successful reservation, querying `availableQuantity()` reflects the remaining sellable quantity.
4. Invalid quantities are handled according to the contract.
5. Consumers cannot directly mutate the `onHand` and `reserved` fields.

Example using JUnit:

```java
@Test
void reserveReducesAvailableQuantity() {
    InventoryItem item = new InventoryItem("SKU-01", "Widget", 10);

    ReservationStatus status = item.reserve(4);

    assertEquals(ReservationStatus.ACCEPTED, status);
    assertEquals(6, item.availableQuantity());
}

@Test
void reserveRejectsQuantityAboveAvailableStock() {
    InventoryItem item = new InventoryItem("SKU-02", "Gadget", 3);

    ReservationStatus status = item.reserve(5);

    assertEquals(ReservationStatus.INSUFFICIENT_STOCK, status);
    assertEquals(3, item.availableQuantity());
}
```

These tests check the contract through public operations and queries. The implementation can change how quantities are represented as long as observable outcomes meet guarantees. For operations involving databases or remote services, contract tests and integration tests can be added to verify adapters honor the contract.

## 9. Common Mistakes

- **Returning full entities or aggregates to every consumer:** callers easily access fields outside their responsibility and become coupled to the internal model.
- **Returning directly mutable collections:** callers can add, remove, or modify elements, breaking module invariants.
- **Letting callers execute business rules themselves:** multiple sites read fields and update them in different sequences, scattering business rules.
- **Generating getters for every field out of habit:** the API becomes a mirror of the data structure instead of expressing collaboration needs.
- **Exposing overly technical operations:** names like `setReservedCounter` force callers to know how the module manages state; an operation like `reserve` expresses intent much better.
- **Over-hiding:** withholding necessary information so consumers must make multiple calls or compute answers circuitously. Contracts must be usable and clear.
- **Using one DTO for all scenarios:** consumers with different needs become coupled to the same large structure, so changing one field impacts many places.

Information hiding does not mean turning a component into an unusable black box. It means publishing the right capabilities, data, and guarantees needed to collaborate while keeping change-prone decisions inside.

## 10. Process for Designing Meaningful Operations

When reviewing an API or module that returns too much internal data, follow these steps:

1. **Identify the caller's need:** what task does the caller want to complete, or what information does it need to know?
2. **Find the genuinely needed data:** identify which fields are required for that decision or result.
3. **Move rules to the state owner:** if an operation modifies state, the component managing that state should check preconditions and perform the update.
4. **Name by business intent:** prefer `reserve`, `confirm`, `cancel`, `approve` over operations exposing field mutations.
5. **Design narrow queries:** return a value or DTO sized specifically for the read purpose.
6. **Keep internal details behind the boundary:** avoid returning mutable collections, internal entities, or references to implementation structures unless callers truly need them.
7. **Specify contract guarantees:** define inputs, outputs, errors, state effects, and edge cases.
8. **Test through public behavior:** verify outcomes and invariants without relying on private field layouts.

## 11. Checklist for Evaluating Public Contracts

Before finalizing a component, ask yourself:

- [ ] Do public operations express the business intent callers want to carry out?
- [ ] Does the component protect the preconditions and invariants of the state it owns?
- [ ] Must callers know internal data structures or update sequences?
- [ ] Do queries return only the information consumers genuinely need?
- [ ] Do return values avoid leaking internal entities, collections, or references?
- [ ] Does the contract clearly describe outcomes, errors, and operational effects?
- [ ] Can storage structures or algorithms change without forcing caller edits when public behavior holds?
- [ ] Do tests verify behavior through the contract rather than depending on private fields?

Designing meaningful operations instead of returning entire internal structures helps each component keep control over its own state and rules. Consumers collaborate through well-scoped behaviors and queries, relying on a stable contract rather than an implementation. Combining this approach with encapsulation, Dependency Inversion, dependency injection, and boundary testing reduces ripple effects when the system needs to change.
