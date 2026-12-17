# Choosing State and Data Representations That Preserve Invariants

In the **Test-Driven Design** chapter of module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, Test-Driven Development (TDD) helps discover design through concrete behavioral examples. How state and data are represented directly affects whether the system can maintain its business rules. A good representation makes valid states easy to construct, invalid states hard to appear, and state transitions testable.

An invariant is a condition that must always hold true for an object or piece of data throughout its lifecycle. For example, reserved stock quantity cannot be negative and cannot exceed capacity. When designing through tests, you write examples expressing those conditions, observe where the current representation allows invalid states to appear, and choose suitable data types and responsibility boundaries to protect the invariant.

## What Is an Invariant?

An invariant describes things that must always be true, both before and after any operation that changes state. It differs from a single return value of one method: an invariant applies to every valid state within the object's scope.

Common examples include:

- Inventory quantity must not be negative.
- Reserved quantity must not exceed available supply.
- Account balance must not be negative unless the product supports overdraft.
- An order's identifier must be unique within the defined scope.
- A cancelled order cannot transition directly to shipped status.
- The total amount must equal the sum of line items and adjustments according to business rules.

Invariants must be stated concretely so they can be tested. "Data must be valid" is too vague. "Reserved quantity is always between 0 and capacity" can be turned into clear tests.

Define the scope of the invariant. A condition may belong to a value, an object, an aggregate in the domain, or the entire system. For instance, a Stock object can guarantee that reserved quantity does not exceed its own capacity; aggregating capacity across multiple warehouses may belong to a higher-level service.

## Starting from Behavior, Not Class Structure

Suppose a warehouse manages capacity and currently reserved quantity. Agreed requirements are:

- Capacity is a non-negative integer.
- Reserved quantity is always from 0 to capacity.
- Only a positive quantity can be reserved.
- You cannot reserve more than the available quantity.
- You can only release up to the currently reserved quantity.
- When an operation is rejected, stock state must remain unchanged.

We can write the invariant as:

\[
0 \leq reserved \leq capacity
\]

Available quantity is derived from these two values:

\[
available = capacity - reserved
\]

Initial behavioral examples might be:

| Behavior | Initial state | Operation | Expected result |
|---|---|---|---|
| Create stock with capacity 5 | No stock yet | Initialize with 5 | Available 5, reserved 0 |
| Reserve 2 in stock of capacity 5 | Available 5 | Reserve 2 | Reserved 2, available 3 |
| Reserve exact remaining quantity | Available 3 | Reserve 3 | Reserved equals capacity, available 0 |
| Reserve more than remaining quantity | Available 2 | Reserve 3 | Rejected, state unchanged |
| Reserve 0 or negative quantity | Any valid state | Reserve 0 or -1 | Rejected, state unchanged |
| Release more than currently reserved | Reserved 2 | Release 3 | Rejected, state unchanged |

These examples describe the contract of the stock without deciding how many classes must exist, which fields are public, or how methods are named. The design emerges gradually as you work to make those behaviors correct and easy to maintain.

## Choosing Data Types That Fit the Domain

Data types should express the nature of the information and its valid bounds. Choosing a type that is too broad or unsuitable can introduce invalid states or calculation errors.

### Quantities and counts

For integer item counts, use integer types rather than floating-point numbers. Floating-point numbers can represent approximate values and cause unexpected errors when comparing.

In the stock example, int fits if capacity limits stay within that type's range. If the domain can exceed that limit, pick a wider type and define explicit bound rules. Do not pick long out of habit if the data domain does not need it.

### Money

Do not use float or double to represent monetary amounts requiring decimal precision. In Java, BigDecimal suits monetary calculations when paired with clearly specified scale and rounding rules. Pay attention to currency units because the number of decimal digits differs across currencies.

If the system handles multiple currencies, a monetary value should carry both the amount and the currency unit. When adding or comparing, verify that both values share the same currency or have an explicit exchange-rate conversion rule. A bare number alone cannot express the full meaning of money.

### Dates and times

Use types that express exact business meaning. Instant fits a point on the timeline; LocalDate fits a calendar date without a time zone; LocalDateTime cannot identify a global instant by itself without a time zone. Choosing the wrong type can introduce bugs at day boundaries, daylight saving transitions, or when data crosses time zones.

### Finite states and categories

If a state has only a known set of values, use an enum or bounded type instead of arbitrary strings. For example:

~~~java
enum OrderStatus {
    DRAFT,
    PAID,
    CANCELLED,
    SHIPPED
}
~~~

Enums prevent misspelled values like PAIDD or CANCELED from appearing as new states. However, an enum only restricts the set of values; it does not enforce valid state transitions on its own. Business methods still need to check current state before allowing a transition.

## Encapsulating State to Protect Invariants

If any caller can mutate fields directly, the invariant depends on every caller remembering to check the right rules. Missing validation on just one call path can put the object into an invalid state.

An object should control how its state is created and modified:

- Fields are kept private.
- Constructors or factories validate initialization preconditions.
- Business methods validate operations before changing state.
- Do not provide general setters if they allow bypassing rules.
- Expose only the operations and data callers actually need.

In the stock example, callers must not assign reserved quantity directly. They must call reserve or release. Those two methods are the boundaries where the invariant is protected.

### An implementation that preserves the invariant

~~~java
final class Stock {
    private final int capacity;
    private int reserved;

    Stock(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException(
                "capacity must be non-negative"
            );
        }

        this.capacity = capacity;
        this.reserved = 0;
    }

    int capacity() {
        return capacity;
    }

    int reserved() {
        return reserved;
    }

    int available() {
        return capacity - reserved;
    }

    void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        if (quantity > available()) {
            throw new IllegalStateException(
                "not enough available stock"
            );
        }

        reserved += quantity;
    }

    void release(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        if (quantity > reserved) {
            throw new IllegalStateException(
                "cannot release more than reserved"
            );
        }

        reserved -= quantity;
    }
}
~~~

The class stores only two values: capacity and reserved. Both are controlled by the class. The available value is computed from those two values instead of stored in a separate field. Because reserve only increments reserved when enough space remains and release only decrements when reserved quantity is large enough, the invariant holds after every valid operation.

The constructor guarantees a valid initial state. The reserve and release methods guarantee valid transitions. When an operation is invalid, an exception is thrown before state is modified.

In the example, IllegalArgumentException denotes an invalid parameter, such as zero or negative quantity. IllegalStateException denotes an operation that cannot execute in the current state, such as insufficient available capacity or insufficient reserved quantity to release. Error conventions should remain consistent with the application's contract.

## Using Tests to Drive State Representation

Write JUnit 5 tests from the agreed behaviors:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class StockTest {
    @Test
    void startsWithAllCapacityAvailable() {
        Stock stock = new Stock(5);

        assertEquals(5, stock.capacity());
        assertEquals(0, stock.reserved());
        assertEquals(5, stock.available());
    }

    @Test
    void reservingQuantityReducesAvailableStock() {
        Stock stock = new Stock(5);

        stock.reserve(2);

        assertEquals(2, stock.reserved());
        assertEquals(3, stock.available());
    }

    @Test
    void canReserveExactlyTheRemainingCapacity() {
        Stock stock = new Stock(5);

        stock.reserve(2);
        stock.reserve(3);

        assertEquals(5, stock.reserved());
        assertEquals(0, stock.available());
    }

    @Test
    void rejectsReservationBeyondCapacityWithoutChangingState() {
        Stock stock = new Stock(5);
        stock.reserve(3);

        assertThrows(
            IllegalStateException.class,
            () -> stock.reserve(3)
        );

        assertEquals(3, stock.reserved());
        assertEquals(2, stock.available());
    }

    @Test
    void rejectsZeroOrNegativeReservation() {
        Stock stock = new Stock(5);

        assertThrows(
            IllegalArgumentException.class,
            () -> stock.reserve(0)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> stock.reserve(-1)
        );

        assertEquals(0, stock.reserved());
        assertEquals(5, stock.available());
    }

    @Test
    void rejectsReleaseBeyondReservedQuantityWithoutChangingState() {
        Stock stock = new Stock(5);
        stock.reserve(2);

        assertThrows(
            IllegalStateException.class,
            () -> stock.release(3)
        );

        assertEquals(2, stock.reserved());
        assertEquals(3, stock.available());
    }

    @Test
    void releasingReservationRestoresAvailableStock() {
        Stock stock = new Stock(5);
        stock.reserve(2);

        stock.release(1);

        assertEquals(1, stock.reserved());
        assertEquals(4, stock.available());
    }

    @Test
    void rejectsNegativeCapacity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Stock(-1)
        );
    }
}
~~~

The test suite verifies initial state, valid transitions, bounds, and state preservation when an operation is rejected. It does not need to know which fields the class uses or what internal variable names are called. Tests observe through public methods to protect Stock's contract.

### From Red to Green

At the start, you can write a simple test like startsWithAllCapacityAvailable. If the Stock class does not exist yet, the project will not compile. After creating the class and minimal method signatures, re-run tests to get real behavioral feedback.

Next, add a test reserving a small quantity. With only one example, an implementation could return a hardcoded value or update fields wrongly and still pass. Add an example reserving exact capacity and an example exceeding capacity to clarify the rule.

Each new example should verify a different condition. When the over-capacity test fails because reserved quantity exceeds the limit, add the check before updating. When the over-release test fails, add the matching limit check. After each change, re-run earlier tests to ensure the invariant continues to hold.

## Avoiding Redundant Data That Can Become Inconsistent

In Stock, one might think of storing capacity, reserved, and available. Yet available always equals capacity minus reserved. If all three are stored, every operation must update two fields and can forget one of them.

For example, after reserving 2 units in stock with capacity 5:

- capacity = 5
- reserved = 2
- available = 3

If code updates reserved to 2 but forgets to decrement available, the state becomes inconsistent: available is still 5. The relational invariant among the three fields is broken.

If a value can be calculated quickly and accurately from other values, it should usually be derived rather than stored separately. Only store derived values when there is a clear performance or historical reason, and then ensure a tested consistency mechanism exists.

The same principle applies to order totals, remaining quantities, age calculated from birth date, and states derivable from source data. Avoid storing the same fact in multiple places without a single source of truth.

## Using Value Objects to Group Related Data and Rules

Some values have their own validity conditions. If a positive quantity is used in multiple places, you can create a Quantity type to enforce the condition as soon as the value is constructed.

~~~java
record PositiveQuantity(int value) {
    PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}
~~~

Then methods can accept PositiveQuantity instead of int and avoid repeating positive-quantity checks everywhere. This is a value object: it represents a domain concept and holds the validity rules of that concept.

Not every primitive needs to be wrapped in its own class. Consider wrapping when a value has its own rules, is used repeatedly, can easily be confused with another data type, or needs meaningful operations. A new type should clarify the model, not add classes merely for syntactic style.

Other examples:

- EmailAddress validates and normalizes addresses according to application rules.
- Percentage constrains values within the permitted range.
- Money combines an amount with currency and rounding rules.
- DateRange guarantees the start date is not after the end date.

Tests for value objects focus on construction preconditions and allowed operations. When a value object is immutable, once validly created, callers cannot mutate it into an invalid state.

## Choosing Data Structures That Reflect Rules

Data structures can also help preserve invariants:

| Business need | Suitable representation | Reason |
|---|---|---|
| List needing preserved order | List | Element ordering is part of behavior |
| Collection without duplicates | Set | The data structure expresses uniqueness |
| Lookup by identifier | Map | Keys index access to elements |
| Finite set of states | Enum or bounded type | Restricts out-of-domain values |
| Value immutable after creation | Record or immutable class | Prevents unintended mutation |
| Value derived from source data | Computed method | Avoids redundant and inconsistent state |

For example, if an order must not contain two line items with the same product ID, you can use a Map keyed by product ID or validate uniqueness when creating the list. If line item order matters on an invoice, do not use a structure that does not guarantee order, such as an unordered set.

Remember that choosing Set does not automatically solve every uniqueness rule: element equality criteria must be defined. For custom objects, equals and hashCode must reflect true business identity. Likewise, Map requires defining how to handle duplicate keys.

## Protecting Invariants Across Boundaries and State Transitions

Invariants can be violated when data enters from APIs, files, databases, or external messages. Do not trust that data is always valid just because internal code checks it.

Validate at the data-ingestion boundary and continue protecting invariants inside the object that owns the state. If an API receives a quantity as a string, the conversion layer must handle empty strings, non-numeric characters, and numeric overflow. After converting into a valid domain type, the Stock object must still protect its own conditions.

In multi-threaded or multi-process systems, check-then-update must execute atomically within the required scope. For instance, two concurrent requests both reading one remaining slot could both try to reserve it. Sequential unit tests cannot prove a concurrent system will not oversell capacity. Integration tests and appropriate transaction, locking, or conditional-update mechanisms for the data store are needed.

In-memory invariants of a single object and invariants shared across processes have different scopes. Place protection responsibility where state-changing operations can be controlled.

## Testing Invariants Across Multiple Operations

A single test verifies one path. To increase confidence, test different sequences of operations and assert that the invariant still holds after every step.

For example:

1. Create stock with capacity 8.
2. Reserve 3 units; 5 remain.
3. Reserve 2 more units; 3 remain.
4. Release 1 unit; 4 remain.
5. Attempt to reserve 5 units; the operation is rejected and state still has 4 available units.

For wide data domains, parameterized testing or property-based testing can generate many operation sequences. A property to preserve is that reserved always stays non-negative and never exceeds capacity. Generated inputs must be reproducible when a failure is found; saving seeds or shrunk examples makes investigation easier.

Do not only assert that a method throws an exception. Assert that state was not mutated after the rejected operation. This is especially important when an operation has multiple update steps or external dependencies.

## Common Design Mistakes

- **Public fields or general setters:** callers can bypass business rules.
- **Storing multiple derivable values:** fields easily drift out of sync after an operation.
- **Using overly broad types:** arbitrary strings for states or floating-point numbers for integer counts allow out-of-domain data.
- **Using null to represent multiple meanings:** fails to distinguish unset, unknown, not applicable, or error.
- **Validating only at the UI:** data from APIs or background jobs can enter through other paths.
- **Testing only the final state:** misses cases where intermediate state or state after an error was mutated.
- **Letting multiple classes mutate the same state:** ownership of invariant protection becomes unclear.

When seeing these signs, use tests to describe the condition that must hold. Then select data representations and mutation boundaries so that the condition is protected in one place with clear responsibility.

## State Design Review Checklist

- Invariants are expressed as concrete, testable conditions.
- Data types reflect the true value range and required precision.
- Constructors or factories create only valid states.
- Mutable fields are encapsulated.
- Every state-changing operation checks preconditions before updating.
- Derivable values are not redundantly stored without a clear reason.
- Value objects are used for concepts with their own rules, without creating unnecessary abstractions.
- Collection structures reflect ordering, uniqueness, and lookup needs of the domain.
- Tests cover initial state, valid transitions, boundaries, and rejected operations.
- After a failed operation, state still satisfies invariants.
- Concurrency risks and data from external systems are tested at the proper level.

Good state design makes invalid states hard to construct and easy to detect when changes occur. In TDD, you start from behavioral examples, use new test cases to expose incorrect assumptions, and choose suitable data types, value objects, collections, and encapsulation boundaries. When invariants are protected right where state is owned, code becomes easier to understand, easier to test, and safer to extend.
