# Preventing Consumers from Depending on Algorithms or Storage Structures

A business component often needs a capability such as calculating prices, finding products, reserving seats, or saving orders. It does not necessarily need to know which algorithm implements that capability or which data structure stores the data. If consumers must understand how a list is sorted, how lookups work in a `HashMap`, SQL queries, or table layouts in order to invoke a feature, internal details have become part of the collaboration contract.

**Information hiding** is a design principle in which a module conceals design decisions likely to change and exposes only the interface required by other parts of the system. Those decisions may involve algorithms, data structures, storage mechanisms, libraries, optimization rules, or internal error handling. Consumers rely on the meaning of operations and contract guarantees, which limits ripple effects when internals change.

In loosely coupled design, information hiding keeps collaboration contracts clear while allowing implementations to evolve. After this lesson, you will be able to:

- Recognize when internal algorithms or storage structures are leaking to consumers.
- Distinguish information hiding from encapsulation and abstraction.
- Design contracts that express business intent rather than implementation details.
- Swap algorithms or storage structures without forcing consumers to change.
- Test contracts to ensure hiding details does not remove required behavior.

## 1. Why Hide Algorithms and Storage Structures?

Suppose a ticketing application needs to check seat availability. The caller only needs to know whether the requested number of seats can be reserved. However, if the API forces the caller to read the seat list, sort by section, filter out locked seats, and pick a suitable seat itself, the allocation algorithm has been pushed outside the component that owns it.

Similarly, if callers directly access a `Map` used to store seat states, the internal storage structure has been exposed. Migrating from a `HashMap` to a database, or from one seat-selection algorithm to another, will impact all consumers.

```mermaid
flowchart LR
    Caller[Consumer] -->|knows how to sort and pick seats| Algorithm[Allocation algorithm]
    Caller -->|reads Map directly| Store[Storage structure]
    Algorithm --> Store
```

When details leak, consumers must change alongside internal decisions. When details are hidden behind a contract, consumers only need to know what the operation means and what results are promised.

## 2. What Is Information Hiding?

Information hiding is a way of organizing modules so that each module conceals design decisions that may change while providing a small, meaningful interface to other modules. This principle is associated with David Parnas's concept of modularization: module boundaries should be chosen around design decisions that need to be shielded from the rest of the system.

For example, a storage module may decide:

- Whether to use a `HashMap`, search tree, file, or relational database.
- How to organize indexes and query data.
- Whether to use a cache or access the data source on every call.
- How to encode data or paginate results.

A business module may decide:

- Which priority-ordered seat-selection algorithm to use.
- How to compute discounts by customer segment.
- How to allocate inventory when multiple requests compete.
- How to determine task processing order.

Consumers should depend on contracts such as `reserveSeats(request)` or `calculatePrice(order)` rather than implementing those decisions themselves. The contract publishes what outsiders need to know: inputs, outputs, errors, preconditions, and significant side effects.

Information hiding does not mean keeping everything secret. Parties still need enough semantic clarity to use a feature properly. For example, a caller of `reserveSeats` needs to know the outcomes can be success, insufficient seats, or an invalid request; it does not need to know whether seats are selected by scanning a list or querying an index.

## 3. Distinguishing Information Hiding, Encapsulation, and Abstraction

These three concepts are related yet emphasize different concerns:

| Concept | Focus | Example |
|---|---|---|
| Encapsulation | Bundling data and behavior, controlling access to state | The `seats` field is private; state changes go through the object's methods |
| Information hiding | Shielding change-prone design decisions from other modules | Callers do not know whether seat data is stored in a `Map` or a database |
| Abstraction | Exposing a model or contract expressing what consumers need | `SeatReservation.reserve(request)` expresses the reservation capability |

Encapsulation is a mechanism commonly used to achieve information hiding, yet marking fields `private` alone is not enough. If a public method returns the internal `Map` itself, or an API requires callers to understand how states are encoded, internal decisions still leak.

Abstraction creates a shared language for consumers. Good abstractions aid information hiding by expressing stable behavior rather than copying the names of specific algorithms or libraries.

## 4. Example of Algorithm Leakage: Caller Selects Seats Directly

An API with poor information hiding might provide a list of seats and force callers to decide which seat is appropriate:

```java
class SeatService {
    List<Seat> allSeatsFor(String showId) { ... }
    void markReserved(String showId, String seatId) { ... }
}

class CheckoutService {
    private final SeatService seats;

    void buy(String showId) {
        List<Seat> available = seats.allSeatsFor(showId).stream()
            .filter(Seat::isAvailable)
            .sorted(Comparator.comparing(Seat::row)
                .thenComparing(Seat::number))
            .toList();

        Seat selected = available.get(0);
        seats.markReserved(showId, selected.id());
    }
}
```

`CheckoutService` knows how to find available seats, the priority order, and how to mark a seat reserved. If the policy changes to prefer aisle seats or select contiguous groups of seats, the checkout class must change too. If multiple callers use the same logic, the algorithm can get duplicated and gradually diverge into inconsistent results.

You can move seat selection and reservation decisions into the module that owns that capability:

```java
record SeatRequest(String showId, int quantity, SeatPreference preference) {}

record SeatReservationResult(List<String> seatIds) {}

interface SeatReservation {
    SeatReservationResult reserve(SeatRequest request);
}

class CheckoutService {
    private final SeatReservation reservation;

    CheckoutService(SeatReservation reservation) {
        this.reservation = reservation;
    }

    void buy(String showId) {
        SeatRequest request = new SeatRequest(
            showId,
            1,
            SeatPreference.ANY_AVAILABLE
        );
        reservation.reserve(request);
    }
}
```

`CheckoutService` expresses its reservation need. The module implementing `SeatReservation` takes responsibility for finding seats, applying selection policies, and reserving seats consistently. When the algorithm changes, checkout does not need to know how seats are chosen, provided the contract and result semantics remain preserved.

## 5. Example of Storage Structure Leakage: Caller Accesses Map

A design may encapsulate data incompletely:

```java
class SeatInventory {
    private final Map<String, SeatState> seats = new HashMap<>();

    Map<String, SeatState> getSeats() {
        return seats;
    }
}

class SeatReport {
    int availableCount(SeatInventory inventory) {
        return (int) inventory.getSeats().values().stream()
            .filter(state -> state == SeatState.AVAILABLE)
            .count();
    }
}
```

The `seats` field is private, yet `getSeats()` returns the internal structure. Callers know the data is organized as a `Map`, understand the state enum, and could inadvertently mutate the map. Migrating to a database, cache, or partitioned structure forces callers to change.

A more meaningful contract exposes only the necessary operations:

```java
interface SeatInventory {
    int countAvailable(String showId);
    boolean isAvailable(String showId, String seatId);
}

class SeatReport {
    private final SeatInventory inventory;

    SeatReport(SeatInventory inventory) {
        this.inventory = inventory;
    }

    int availableCount(String showId) {
        return inventory.countAvailable(showId);
    }
}
```

One implementation can use an in-memory `HashMap`:

```java
final class InMemorySeatInventory implements SeatInventory {
    private final Map<String, SeatState> seats = new HashMap<>();

    public int countAvailable(String showId) {
        // Search and count in the internal structure.
        return ...;
    }

    public boolean isAvailable(String showId, String seatId) {
        return seats.get(key(showId, seatId)) == SeatState.AVAILABLE;
    }
}
```

Another implementation can query a database:

```java
final class SqlSeatInventory implements SeatInventory {
    private final DataSource dataSource;

    public int countAvailable(String showId) {
        // Execute a COUNT query in the database.
        return ...;
    }

    public boolean isAvailable(String showId, String seatId) {
        // Query status by showId and seatId.
        return ...;
    }
}
```

`SeatReport` knows only `SeatInventory`. At the composition root, the application decides whether to use `InMemorySeatInventory` or `SqlSeatInventory` and supplies it via dependency injection. Changing the storage structure does not alter reporting logic as long as the contract maintains the same semantics.

## 6. Contracts Must Describe What Consumers Genuinely Need

Hiding algorithms and storage structures does not mean creating a vague generic interface and leaving decisions ambiguous. A contract must be clear enough for consumers to use it properly and for implementations to be swapped safely.

For a seat reservation operation, the contract should clarify:

- `quantity` must be greater than 0.
- `preference` represents supported options, not internal algorithm names.
- The result contains the exact number of seat IDs successfully reserved.
- If seats are insufficient, the operation returns a stable business error such as `SeatsUnavailableException`.
- If the reservation operation is atomic, the contract must explicitly state so or describe how partial reservations are handled.
- Hold expiration and release rules may need to be published if consumers must coordinate with a payment step.

The contract does not need to state "sorted with quicksort", "looked up via HashMap", or "stored in the `seat_inventory` table". Those details belong to the implementation.

| Should Be Published | Should Be Kept Internal |
|---|---|
| Operation meaning and input preconditions | Specific search or sorting algorithms |
| Results and handleable business errors | Maps, trees, heaps, or index structures |
| Guarantees on atomicity, ordering, or consistency (if any) | SQL statements, table names, and partitioning schemes |
| Expiration rules or side effects impacting consumers | Caching, internal retry strategies, and performance optimizations |
| Usage constraints meaningful to callers | Implementation library and framework details |

If an internal detail affects a caller's decision, a conceptual guarantee may need to be published. For example, callers may need to know that results might not follow the requested order, without needing to know which data structure produced that order.

## 7. Hiding Algorithms While Preserving Semantics

A common mistake is swapping an algorithm and inadvertently altering observable behavior. For example, the old algorithm chose seats by row and seat number order; the new algorithm picks seats randomly. If the contract promised contiguous seats or a specific ordering, swapping the algorithm violates the contract even though the signature stays unchanged.

Before changing an algorithm, classify what is:

- **Public guarantee:** callers are entitled to rely on it, such as preferring adjacent seats if documented.
- **Internal decision:** implementations are free to change it, such as using a heap instead of sorting the entire list.
- **Unpromised characteristic:** may change without breaking the contract, such as result ordering if the contract explicitly states results are unordered.

If callers need a specific option, represent that need with a business concept like `SeatPreference.NEAR_AISLE`. Do not ask callers to sort data themselves or pass algorithm names like `BEST_FIT_V2`, because doing so pulls implementation decisions back to the consumer side.

## 8. Signs That Algorithms or Storage Are Leaking

When reviewing an API or module, watch for:

- Public signatures containing storage library types such as `EntityManager`, `ResultSet`, `DocumentSnapshot`, or SDK-specific response objects.
- Consumers filtering, sorting, paginating, or selecting items from raw data because the module owning the data does not provide meaningful operations.
- APIs returning a `Map`, `Set`, tree, or mutable list that is an internal data structure.
- Callers needing to know table names, column names, cache keys, or serialization formats.
- Multiple callers implementing the same algorithm or sharing knowledge of how data is stored.
- Consumer tests having to construct internal structures or mock SQL calls just to use a simple business operation.
- Changing an algorithm or database forcing unrelated modules to be edited.

Not every collection return is an information leak. Returning `List<ProductSummary>` can be a reasonable contract if consumers genuinely need a list of products in business terms. The risk lies in exposing internal representations that callers do not need to know or allowing callers to rely on unpromised details.

## 9. Organizing Boundaries for Information Hiding

A practical process for designing or improving a module:

1. **Find change-prone decisions.** List algorithms, data structures, storage technologies, libraries, and optimizations that might change.
2. **Identify the module owning the decision.** Place related data and behavior together so that module is responsible for protecting consistency.
3. **Determine caller needs.** Which actions do callers need to perform, which inputs and outputs do they need, and which errors or side effects must they know?
4. **Design contracts around semantics.** Use operation names and data types from the business language; avoid names tied to storage structures or algorithms.
5. **Keep details inside the implementation.** Use private fields, adapters, repositories, or internal modules; avoid returning mutable objects or SDK types unnecessarily.
6. **Supply implementations from the wiring point.** Use dependency injection so callers depend on the contract while the application selects the concrete implementation.
7. **Test the contract.** Verify that all implementations meet the same promises and callers do not rely on internal details.
8. **Test an implementation swap.** Replace the storage structure or algorithm in a test environment; observe which modules must change and which tests need updating.

## 10. Testing to Protect Hidden Information

Tests should verify observable behavior through the contract, not verify algorithms or storage structures when those are internal details.

| Test Type | What to Verify | Example |
|---|---|---|
| Algorithm unit test | Selection rules meet business requirements | Reservation algorithm prioritizes adjacent seats when requested by preference |
| Contract test | Implementations satisfy the same contract | Both `InMemorySeatInventory` and `SqlSeatInventory` return accurate available seat counts |
| Caller unit test | Callers use the contract properly | `CheckoutService` sends the right `SeatRequest` and handles insufficient-seat results |
| Integration test | Adapters or repositories integrate properly with infrastructure | `SqlSeatInventory` queries and updates state in a test database |
| End-to-end test | User flows remain accurate | Users select a showtime and reserve the requested number of seats |

When two implementations honor the same contract, a shared contract test suite can be run against both. This catches cases where one implementation accidentally relies on idiosyncratic behavior not promised by the contract.

Avoid testing callers by asserting they called `HashMap.get()` or emitted a specific SQL statement. Such tests lock callers to the implementation. Detailed algorithm or query tests can live inside the module that owns them; callers should be tested through contract results and errors.

## 11. When Not to Hide Further

Information hiding does not mean adding extra classes or interfaces for everything. Every new abstraction has a cost: additional configuration, data types, mappings, documentation, and test points. When a decision is stable, has only one implementation, and creates no significant coupling, adding indirection may offer no benefit.

Avoid:

- Creating interfaces purely for the sake of having interfaces when there is no change boundary or substitution need.
- Hiding business rules to the point that callers cannot predict necessary outcomes.
- Returning overly generic results like `Object` or `Map<String, Object>` to "hide" types, making the contract hard to understand.
- Building repositories so generic that they cannot express needed business operations.
- Stuffing everything into a single facade, turning it into a wide dependency bottleneck that is hard to change.

The goal is to hide **internal decisions** while publishing **necessary guarantees**. Callers need to understand what is guaranteed, not how the module achieves it.

## 12. Scenario: Migrating from In-Memory Storage to a Database

An application initially stores product pricing configurations in a `HashMap`. Later, due to needing multiple application instances and durable data, the team migrates to a relational database.

If modules access the map directly, they may rely on key formatting, missing-value handling, and update mechanics. When migrating to SQL, these modules must change alongside the storage structure.

If the application provides a `PriceCatalog` contract with operations such as `findPrice(productId)` and `updatePrice(productId, price)`, the implementation can switch from `InMemoryPriceCatalog` to `SqlPriceCatalog`. Callers keep working with `Money` and `ProductId` without knowing table names, queries, or caching.

The migration still requires checking key guarantees: how missing values are handled, whether updates are consistent, whether currency units are preserved, and whether fresh data is read as required. If the new implementation cannot satisfy the same semantics, the contract or policy must be intentionally adjusted.

```mermaid
flowchart LR
    Pricing[PricingService] --> Contract[PriceCatalog]
    Memory[InMemoryPriceCatalog<br/>HashMap] -. implements .-> Contract
    SQL[SqlPriceCatalog<br/>Database] -. implements .-> Contract
```

This example shows that storage structures can evolve independently when callers depend only on price lookup and update capabilities exposed through the contract.

## Key Takeaways

Information hiding shields change-prone design decisions, such as algorithms and storage structures, from modules that do not need to know them. Callers should rely on contracts expressing business meaning; the module owning the capability retains control over algorithms, data, and implementation. Encapsulation controls access, abstraction provides the language of collaboration, and dependency injection enables selecting implementations at the wiring point. Contracts must clearly describe inputs, outputs, errors, and critical guarantees. When changing algorithms or storage, test across boundaries to confirm behavior holds without forcing callers to depend on internal details.
