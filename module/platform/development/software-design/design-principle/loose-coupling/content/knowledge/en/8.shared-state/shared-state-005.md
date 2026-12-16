# Distinguishing Passing by Reference from Granting Mutation Authority

When passing an object to another component, the receiver may obtain a reference to the same object the caller holds. That creates the possibility for both sides to observe the same state. However, receiving a reference does not automatically mean the receiver is granted authority to modify that state. Read access, modification authority, and data ownership must be explicitly designed and published in the contract.

If a component can mutate shared data that other components depend on, changes can leak beyond the scope of the call. An operation intended purely for calculation might accidentally mutate its input list; a module might retain a reference and mutate the object after the caller has moved on; two threads might write concurrently to the same state. These situations increase coupling and make behavior difficult to predict.

In loosely coupled design, you must explicitly establish whether data is shared for reading, permitted to be modified within a bounded scope, or transferred in ownership. After this lesson, you will be able to:

- Distinguish passing a reference from granting authority to modify an object.
- Explain aliasing and the risks when multiple components hold references to mutable state.
- Choose appropriate read-only, immutable, copied, or ownership-transfer data contracts.
- Avoid exposing internal state through mutable collections or objects.
- Write tests verifying that receivers do not modify data beyond their granted authority.

## 1. Passing a Reference Does Not Mean Granting Mutation Authority

Suppose an application has a list of order lines. `CheckoutService` passes the list to `DiscountCalculator` to compute a discount:

```java
final class DiscountCalculator {
    Money calculate(List<OrderLine> lines) {
        // Compute total value of order lines.
        return ...;
    }
}
```

If `OrderLine` is mutable and the list itself can be modified, the receiver could call `lines.clear()`, remove elements, or change the quantity of an order line. The caller still holds a reference to the same list and will observe those changes.

In Java, object parameters are passed by value: the copied value is the reference to the object. Caller and callee can point to the same object, though reassigning the parameter variable inside the callee does not make the caller's reference variable point to a different object. What matters is that both sides observe the same object state if the callee invokes operations that mutate that object.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
change(names);

void change(List<String> values) {
    values.add("Chi");          // Mutates the object the caller holds.
    values = new ArrayList<>(); // Only reassigns the local parameter variable.
}
```

After the call, `names` also contains `"Chi"`. Reassigning `values` to a new list does not change the caller's `names` variable. This example illustrates two distinct things: passing a copy of a reference versus mutating the referenced object.

## 2. Aliasing: Multiple References Pointing to One State

**Aliasing** occurs when multiple variables or components hold references to the same object. When the object is mutable, one party mutating the object can affect all other parties.

```mermaid
flowchart TD
    Caller[CheckoutService] --> RefA[Reference A]
    Callee[DiscountCalculator] --> RefB[Reference B]
    RefA --> Shared[(Shared OrderLine list)]
    RefB --> Shared
```

Example:

```java
List<OrderLine> orderLines = order.lines();
List<OrderLine> calculationInput = orderLines;

calculationInput.get(0).changeQuantity(10);
```

If `orderLines` and `calculationInput` point to the same list and `OrderLine` is mutable, order state can be updated even when the code only intended to run a calculation. This is a source of state-based coupling: the caller must know whether the receiver mutates the object, and the receiver must know who else holds a reference.

Aliasing is not always a bug. Multiple components can safely read an immutable object together or access an object protected by explicit synchronization. Risk emerges when there are multiple aliases to mutable state without defined modification authority and lifetime.

## 3. Distinguishing Four Concepts: Reference, Mutability, Ownership, and Lifetime

When designing an API, answer these questions separately:

- **Reference:** does the receiver hold an access path to an object?
- **Mutability:** does the object expose operations that change its state?
- **Ownership:** which component is responsible for protecting validity and deciding when state changes?
- **Lifetime:** how long is the receiver permitted to retain the reference?

These concepts are not interchangeable. An object may be mutable internally yet passed through a read-only interface. An immutable object can be referenced by many components without copying. A reference may be passed to a function briefly without being permitted to persist after the function returns.

| Sharing Pattern | Caller Keeps Reference? | Receiver Allowed to Mutate? | Contract Example |
|---|---|---|---|
| Share immutable object | Optional | No | Shared reading of immutable `Money` or `OrderSnapshot` |
| Borrow for reading | Yes | No, per contract | Calculation function reading order lines only |
| Borrow for bounded mutation | Optional | Yes, within stated scope | Function normalizing a caller-provided buffer |
| Transfer ownership | Does not continue using per contract | Receiver owns and may mutate | Caller transfers an exclusive buffer to a processor |
| Copy data | Keeps its own original | Receiver mutates its own copy | Creating a snapshot for independent processing |

In languages like Java, borrowing or ownership transfer is typically expressed via conventions, data types, encapsulation, and API documentation. Some languages provide type systems that enforce borrowing and ownership more strictly. Regardless of language, the contract must state rights and lifetimes explicitly.

## 4. Sharing for Reading: Designing APIs Without Exposing Write Access

If a receiver only needs to read data, the API should express that intent and avoid returning mutable references that callers could alter unchecked.

For example, instead of returning the internal list directly:

```java
class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    List<OrderLine> lines() {
        return lines;
    }
}
```

Callers can delete or add order lines at will. An unmodifiable view can prevent mutation through the returned reference:

```java
class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    List<OrderLine> lines() {
        return Collections.unmodifiableList(lines);
    }
}
```

The view prevents callers from succeeding with `add`, `remove`, or `clear` through that view. However, it is an unmodifiable view, not an immutable snapshot: if `Order` modifies its internal list, the caller can still observe the new contents through the view. Moreover, if `OrderLine` is mutable, callers can still mutate individual elements.

Thus, `Collections.unmodifiableList` only restricts collection mutations through the view. It does not create a copy and does not make child objects immutable.

## 5. Data Immutability and Immutable Collections

If callers need a snapshot that never changes after receipt, create a copy of the collection:

```java
List<OrderLineView> snapshot = List.copyOf(orderLineViews);
```

`List.copyOf` creates an unmodifiable collection that does not reflect additions or removals in the source list after creation. Still, this is a shallow copy: if inner elements are mutable, element state can still change through another reference.

A stronger approach uses immutable elements:

```java
record OrderLineView(
    ProductId productId,
    int quantity,
    Money unitPrice
) {}

record OrderSnapshot(
    OrderId orderId,
    List<OrderLineView> lines,
    Money total
) {
    OrderSnapshot {
        lines = List.copyOf(lines);
    }
}
```

`OrderLineView` and `Money` must have immutable semantics so the snapshot truly cannot be altered indirectly. `OrderSnapshot` can be shared across multiple components without locking for normal read operations.

Not all data needs a snapshot. If the source object is already immutable, passing a reference is usually cheaper and still safe. If a consistent snapshot across multiple fields is required, construct it where all fields are guaranteed to belong to the same logical state.

## 6. Granting Mutation Authority Intentionally

Some APIs need to allow the receiver to mutate data. For example, a buffer normalization function can be designed to edit a caller-supplied memory region directly. That can be efficient and appropriate when mutation authority is clearly advertised.

```java
void normalizeInPlace(byte[] buffer) {
    for (int i = 0; i < buffer.length; i++) {
        buffer[i] = normalize(buffer[i]);
    }
}
```

The name `normalizeInPlace` makes clear that the input data will be modified. The contract should state:

- The caller grants permission to mutate `buffer` for the duration of the call.
- Which elements can change and what input bounds apply.
- Whether the receiver retains the reference after returning.
- If the operation fails mid-way, whether the buffer may be left partially modified.

If callers do not want original data mutated, the API can return a new copy:

```java
byte[] normalizedCopy(byte[] input) {
    byte[] output = Arrays.copyOf(input, input.length);
    normalizeInPlace(output);
    return output;
}
```

Choosing between mutating in place and returning a copy is a trade-off. In-place mutation reduces allocation and copying but grants direct write authority. Returning a copy preserves the input at the cost of extra memory and time. The contract must make behavior clear so callers choose appropriately.

## 7. Ownership Transfer Differs from Reference Sharing

In some workflows, a caller wants to hand an object over to another component to manage. Both sides must then agree on ownership and lifetime.

For example, a processor accepts an `InputStream` and takes responsibility for closing the stream:

```java
Result importFile(InputStream input) {
    try (input) {
        return parseAndImport(input);
    }
}
```

If the contract specifies that the callee closes the stream, the caller must not continue reading from the stream after the call. If the callee does not own the stream, it should not close it. A small discrepancy in resource ownership can cause errors when caller or callee reuses an already-closed resource.

For mutable data objects, transferring ownership can mean the caller commits not to use or mutate the object after transfer. Java does not enforce this rule via its type system, so API design and clear conventions are required. If the caller keeps an alias, "ownership transfer" is merely a promise that must be policed in source code.

## 8. Why Ambiguous Mutation Authority Increases Coupling

When multiple components can mutate the same object, they become coupled to:

- Call order: who mutates first and who reads afterward.
- Implicit conventions: does a method mutate its input or only read it?
- Lifetime: does the receiver retain the reference after the caller finishes?
- Intermediate states: can a caller observe the object while it is partially updated?
- Synchronization: can two threads mutate or read/write concurrently?
- Side effects: a change inside one function can affect an unrelated module holding an alias.

For example, `DiscountCalculator` directly edits order line quantities to compute promotional pricing. `OrderRepository` then persists the order with altered quantities, even though the user only requested a price quote. Callers must know internal details of the calculator to avoid this bug. A read-only contract or immutable DTO clarifies that calculation may not modify the order.

## 9. Sharing Mutable State and Concurrency Concerns

If multiple threads access a mutable object, granting mutation authority also involves thread safety. A read may observe a mid-update state; two writes may overwrite each other; standard collections may not support concurrent access.

Common design approaches:

- Share immutable data so multiple threads only read.
- Restrict ownership so a single component mutates state.
- Use synchronization mechanisms or concurrent data structures when sharing mutable state is truly necessary.
- Pass messages or commands so the state owner processes them sequentially.
- Create consistent snapshots for long-running read operations.

Do not slap locks onto every object merely to permit broad sharing. Locks add complexity, risk deadlocks, and can reduce throughput. First check whether mutable state sharing can be reduced through ownership or immutable data.

## 10. Consolidated Example: Pricing Service Must Not Mutate Orders

Suppose `PricingService` calculates totals and applies discounts. A risky design accepts a mutable list directly:

```java
Money calculate(List<OrderLine> lines) {
    lines.removeIf(line -> line.quantity() <= 0);
    for (OrderLine line : lines) {
        line.applyTemporaryDiscount(...);
    }
    return sum(lines);
}
```

The caller does not know the method removed lines and mutated prices on shared objects. Running pricing can alter orders actively used by other modules.

A read-only contract can be designed using immutable input data:

```java
record PricingLine(ProductId productId, int quantity, Money unitPrice) {}

record PricingRequest(List<PricingLine> lines, CustomerTier tier) {
    PricingRequest {
        lines = List.copyOf(lines);
    }
}

record PriceQuote(Money subtotal, Money discount, Money total) {}

interface PricingService {
    PriceQuote quote(PricingRequest request);
}
```

`PricingService` receives a snapshot of the data needed for calculation and returns a `PriceQuote`. It holds no reference to mutable `OrderLine` entities. If pricing policy changes, the implementation can change algorithms without mutating orders or affecting other callers.

```mermaid
flowchart LR
    Order[Order aggregate] --> Snapshot[Create immutable PricingRequest]
    Snapshot --> Pricing[PricingService]
    Pricing --> Quote[PriceQuote]
    Quote --> Caller[CheckoutService]
```

## 11. How to Publish Access Rights in a Contract

When an API accepts or returns objects, documentation should clearly answer these questions:

| Question | Example Commitment |
|---|---|
| May the receiver mutate the input? | "The method only reads elements and does not mutate the collection or elements." |
| Does the receiver retain the reference? | "The reference is used only during the call; the implementation does not retain it." |
| Is returned data a view or a snapshot? | "The result is an independent snapshot at the time of the call." |
| Are child objects mutable? | "Elements are immutable value objects." |
| Who closes the resource? | "The callee is responsible for closing the stream upon completion." |
| On error, might input be partially mutated? | "On failure, input remains unmodified." |

These commitments tell callers whether they can continue using the original data or must treat it as handed over. They also let implementers change internals without breaking documented usage.

## 12. Testing Mutation Authority and Aliasing

Tests must verify both return values and input state after the call.

| Test | What to Verify | Example |
|---|---|---|
| No input mutation | Read-only function does not modify input collection | Order line list keeps same size and order |
| No child mutation | Mutable elements are not modified beyond contract | `OrderLine` quantity and unit price remain unchanged after pricing |
| Snapshot independence | Mutating source after snapshot creation does not alter snapshot | Adding a line to `Order` does not alter `PricingRequest` |
| Resource ownership | Stream is closed according to contract | Callee closes stream when contract transfers that responsibility |
| Concurrency safety | Shared access does not violate invariants | Multiple reservation requests cannot reserve the same seat |

Example test for a read-only function:

```java
@Test
void quoteDoesNotMutateInputLines() {
    List<PricingLine> lines = new ArrayList<>(List.of(
        new PricingLine(productId("P-1"), 2, money("10.00"))
    ));
    List<PricingLine> before = List.copyOf(lines);
    PricingRequest request = new PricingRequest(lines, CustomerTier.STANDARD);

    pricingService.quote(request);

    assertEquals(before, lines);
}
```

If elements are mutable, comparing lists alone may not suffice because references in `before` also point to the same elements. In that case, snapshot key field values or use immutable elements to test before-and-after state.

## 13. Process for Choosing Data Passing and Mutation Authority

When designing an API that accepts objects, follow these steps:

1. **Identify needed data.** Does the receiver need the object's full behavior or only certain values?
2. **Determine access rights.** Does the receiver only read, partially mutate, or take ownership?
3. **Identify aliases.** Do the caller or other components continue holding references to the object?
4. **Determine lifetime.** Can the receiver store the reference after the method returns?
5. **Choose sharing mechanism.** Use immutable objects, read-only views, snapshots, copies, or intentional ownership transfer.
6. **Document behavior in the contract.** Specify input mutation, reference retention, error handling, and resource responsibility.
7. **Test impact.** Verify source data, child objects, and aliases are not unexpectedly mutated.
8. **Evaluate concurrency and performance.** Use locks or deep copies only when justified by need and evidence.

If you cannot determine who has authority to modify the data, that is usually a sign that state ownership is unclear. Narrow the API or move mutation operations to the data-owning component.

## Key Takeaways

Passing a reference merely creates another access path to an object; it does not by itself define mutation authority or ownership. When multiple components hold aliases to mutable state, a change in one place can affect another and create dependencies on call order, lifetime, and synchronization. Explicitly publish what is read-only, what is permitted to be mutated, what is a snapshot, and who holds responsibility upon ownership transfer. Prefer sharing immutable objects where appropriate; use read-only views while remembering they can still reflect source mutations; create copies when independence is required; and grant mutation authority or transfer ownership only when the contract states it clearly. Tests must verify both outcomes and pre/post-call data state to keep collaboration boundaries predictable.
