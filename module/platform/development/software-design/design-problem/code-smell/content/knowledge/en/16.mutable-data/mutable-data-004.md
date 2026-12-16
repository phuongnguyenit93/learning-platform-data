# Narrowing Scope and Identifying State Owners

## Learning Objectives

After this lesson, you will be able to:

- Explain why **Mutable Data** is a code smell worth investigating when multiple places can mutate the same state without clarity on who is responsible for protecting correctness.
- Identify **lifetime scope, sharing scope, and state ownership** across local variables, objects, domain aggregates, requests, transactions, and distributed systems.
- Recognize risks of **aliasing (multiple references to the same object), invalid intermediate states, out-of-sync derived data, hidden side effects, and concurrent updates**.
- Weigh **Encapsulate Variable, Split Variable, Change Reference to Value, Remove Setting Method, Move Method**, and using snapshots or immutable value objects in context.
- Verify decisions using **caller inspection, invariant tests, change history, metrics, and operational conditions**, rather than mechanically making every object immutable.

## 1. What Is Mutable Data and When Does It Become a Problem?

A **mutable** value can change after creation. For example:

```java
int retryCount = 0;
retryCount++;

List<String> items = new ArrayList<>();
items.add("SKU-01");
```

These operations are not inherently bad. A local variable `retryCount` used in a clear loop, or a list created and modified only within a single function, is usually very easy to understand.

Problems appear when **one piece of state can be mutated from multiple places**, while readers do not know:

- **Who is allowed to mutate it?** Controller, service, domain object, repository, or another component?
- **When is it mutated?** Before payment, after finalizing an order, inside a transaction, or after publishing an event?
- **What must always remain true?** Totals matching line items, non-negative stock, payment status following valid transitions.
- **Who observes the change?** Objects holding old references, caches, screens, webhooks, and other services.
- **Does the change need synchronization?** A single-threaded request differs from multiple workers writing to a database simultaneously.

The following example exposes state directly:

```java
final class MutableOrder {
    public final List<OrderLine> lines = new ArrayList<>();
    public long totalVnd;
}
```

A caller can add or remove line items via `order.lines`, while `order.totalVnd` remains unchanged. Another caller can assign `totalVnd = -1` with no explanation. If both fields are trusted as sources of truth, the order can enter a **contradictory state**.

**Core takeaway:** do not "ban mutation", but **narrow mutation rights to the place that knows and protects the invariants**.

## 2. Three Questions About Any State

To diagnose Mutable Data systematically, separate three concepts that are often conflated.

### 2.1. Scope: Where Does the Data Live and Where Is It Visible?

- **Local variable:** exists only inside a function or block, usually with very few write sites.
- **Field on an object:** accessible to multiple methods depending on encapsulation.
- **Per-request shared object:** processing steps of a single request may hold references to it.
- **Singleton / static / cache:** multiple requests or workers in the same process can access it concurrently.
- **Database / distributed cache:** multiple processes, services, or app instances can write the same data.
- **Events and replicas across services:** state may be replicated for reading; not every holder of a copy has authority to decide updates.

The wider the scope, the harder reasoning and synchronization usually become. However, **wide scope is not automatically a smell**: a shared data store may be a requirement of the system.

### 2.2. Owner: Who Decides Valid State?

The owner is not necessarily **the class holding the field**. It is the component or boundary **responsible for enforcing change rules**.

For example:

- `ShoppingCart` can own adding, removing, and changing item quantities.
- `Payment` or a payment aggregate can own transitions `PENDING → AUTHORIZED → CAPTURED`.
- An inventory service and database can be where **available stock for reservation** is decided.
- An issued invoice can store **a snapshot of finalized amounts**, instead of re-reading totals from the current cart.

If an `OrderController` directly edits every field of a cart, and a `DiscountService` directly edits the total, the system has not clearly assigned invariant ownership.

### 2.3. Mutation Authority: Who Can Execute a Write?

Mutation authority is expressed through APIs and operational conditions:

- `private` fields, never returning an internal mutable collection directly.
- Meaningful methods such as `changeQuantity()` or `markPaid()`, instead of `setAnything()`.
- Transactions, optimistic locking, authorization, status preconditions, and idempotency when needed.
- Source-of-truth control: other services can consume **events/snapshots**, not arbitrarily write into the owner's data store.

**Important:** marking a field `private` is **not enough** if a getter still returns the modifiable list itself or if callers use APIs that bypass invariants.

## 3. Signs to Read Carefully in Code

| Signal | Potential Risk | What Needs Verification? |
| --- | --- | --- |
| Public mutable fields or setters for every property | Callers break invariants or alter state outside workflows | Do those fields truly need arbitrary updates? |
| Getter returns internal mutable `List`/`Map` | Callers mutate "sneakily" via reference | Is there a defensive copy or suitable read-only view? |
| Two or more fields can be mutated independently yet must stay synced | Derived values go out of sync | Can one be recomputed from a single source of truth? |
| Method mutates an input object without saying so in its name | Hidden side effects, unpredictable tests | Can it return a result instead, or expose a mutation-named API? |
| Heavy use of `static` mutable fields | State leaks between requests or tests | Does process-wide scope actually need sharing? |
| Multiple aliases to the same object | One site mutates, another observes unexpectedly | Are references crossing responsibility boundaries? |
| Multiple branches mutate one variable for different meanings | Hard to track lifecycle and variable purpose | Should **Split Variable** or separate calculations be used? |
| State modified by multiple jobs/processes | Lost updates, double charges, inconsistency | Where are DB transactions, versions, locks, and idempotency enforced? |

Do not conclude from a single setter. An entity with a lifecycle and intentional changes **must be able to change**; proper design restricts **how changes happen**, rather than eliminating all mutation.

## 4. Walkthrough Example: A Cart Shared and Mutated From Many Places

Consider a shopping cart system with these assumptions:

- Each line item has an SKU, a non-negative unit price in VND, and a positive integer quantity.
- Within this example, a cart does not contain two lines with the same SKU.
- **Subtotal** equals the sum of `unit price × quantity`, before tax, discounts, or shipping.
- The Java examples use `long` for VND and check arithmetic overflow for illustration; a real system might use a `Money` type with explicit currency units and rounding rules.

### 4.1. Before: Many Places Can Mutate the Same Data

```java
final class MutableCart {
    final List<CartLine> lines = new ArrayList<>();
    long subtotalVnd;
}

final class CartLine {
    String sku;
    long unitPriceVnd;
    int quantity;

    CartLine(String sku, long unitPriceVnd, int quantity) {
        this.sku = sku;
        this.unitPriceVnd = unitPriceVnd;
        this.quantity = quantity;
    }
}
```

One place adds a line item:

```java
cart.lines.add(new CartLine("BOOK", 100_000L, 2));
cart.subtotalVnd += 200_000L;
```

Another place changes the quantity:

```java
cart.lines.get(0).quantity = 3;
// Forgot to update subtotalVnd.
```

A third place trusts `subtotalVnd` to generate a quote:

```java
long payableVnd = cart.subtotalVnd;
```

The result diverges: the two list operations reflect **300,000 VND**, whereas the stored `subtotalVnd` variable is still **200,000 VND**.

This illustrates **conflict between source data and derived data**. Extracting line-addition logic into small helpers may not solve the problem if all callers still have permission to write directly to `lines` and `subtotalVnd`.

### 4.2. Aliasing Makes Changes Surprising

Even when fields are not public, a getter can expose a reference:

```java
final class CartWithLeakyGetter {
    private final List<CartLine> lines = new ArrayList<>();

    List<CartLine> lines() {
        return lines; // Returns the internal mutable collection itself.
    }
}
```

A caller can run:

```java
List<CartLine> exposed = cart.lines();
exposed.clear();
```

Even though `lines` is declared `private`, the data can still be cleared directly from outside. This is **aliasing**: `exposed` and `cart.lines` point to **the same collection**.

If `CartLine` is also mutable, returning a list that **forbids add/remove** is still not enough: callers can directly mutate properties of each element.

## 5. Refactoring Step 1: Identify Who Owns Cart State

Design hypothesis:

> **`ShoppingCart` is the only place that modifies the item list and enforces rules related to that list.** Callers can request adding or changing quantities, but cannot mutate the collection themselves.

A Java 17 version can be organized as follows:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record CartLine(String sku, long unitPriceVnd, int quantity) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid cart line");
        }
    }

    long lineTotalVnd() {
        return Math.multiplyExact(unitPriceVnd, (long) quantity);
    }
}

record CartSnapshot(List<CartLine> lines) {
    CartSnapshot {
        lines = List.copyOf(lines);
    }

    long subtotalVnd() {
        long total = 0L;
        for (CartLine line : lines) {
            total = Math.addExact(total, line.lineTotalVnd());
        }
        return total;
    }
}

final class ShoppingCart {
    private final List<CartLine> lines = new ArrayList<>();

    void addLine(CartLine line) {
        Objects.requireNonNull(line, "line");
        boolean duplicateSku = lines.stream()
            .anyMatch(existing -> existing.sku().equals(line.sku()));

        if (duplicateSku) {
            throw new IllegalArgumentException("Duplicate SKU");
        }

        lines.add(line);
    }

    void changeQuantity(String sku, int newQuantity) {
        Objects.requireNonNull(sku, "sku");
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        for (int i = 0; i < lines.size(); i++) {
            CartLine old = lines.get(i);
            if (old.sku().equals(sku)) {
                lines.set(
                    i,
                    new CartLine(old.sku(), old.unitPriceVnd(), newQuantity)
                );
                return;
            }
        }

        throw new IllegalArgumentException("SKU not in cart");
    }

    CartSnapshot snapshot() {
        return new CartSnapshot(lines);
    }
}
```

This version illustrates several important choices:

1. `ShoppingCart` **owns the mutable collection**. No caller receives a reference to the internal `ArrayList`.
2. `CartLine` is a **shallowly immutable record** whose components are all immutable values or primitives, so callers cannot mutate a line's `quantity` after creation.
3. `addLine()` and `changeQuantity()` express **named business actions**, enabling invariant checks before mutating.
4. `CartSnapshot` holds a copied list that cannot be modified through the returned list API.
5. `subtotalVnd()` is **computed from the lines**, eliminating a separate field assignable independently of source data.

### 5.1. Why Not Store `subtotalVnd` as a Field Too?

If subtotal is simply a value derived from the line items, storing an extra mutable copy creates an invariant to maintain:

```text
subtotalVnd == sum(line.unitPriceVnd * line.quantity)
```

Any place that forgets to update one side can cause data drift. When summing is inexpensive, **Replace Derived Variable with Query** — computing the result from source data when needed — generally lowers risk.

If performance demands caching the total, storing the derived value can still be reasonable, provided the owner protects **cache updates, invalidation, and consistency checks**. Do not assume recomputation is always free.

### 5.2. Why Use a Snapshot?

A snapshot creates a **meaningful read view at a point in time**. A caller can use:

```java
ShoppingCart cart = new ShoppingCart();
cart.addLine(new CartLine("BOOK", 100_000L, 2));

CartSnapshot quoted = cart.snapshot();
long quoteSubtotal = quoted.subtotalVnd(); // 200,000 VND

cart.changeQuantity("BOOK", 3);

long currentSubtotal = cart.snapshot().subtotalVnd(); // 300,000 VND
// quoted still represents the cart at snapshot time: 200,000 VND.
```

Important points:

- The snapshot **does not change** just because the original cart changes later.
- A snapshot does not mean the order has been **transactionally finalized**. Quoting, placing orders, and paying need separate business boundaries.
- `List.copyOf` produces a structurally unmodifiable list, yet performs a **shallow copy**. Here `CartLine` is immutable by design, so elements cannot be mutated externally. If elements are mutable objects, consider deeper snapshots or appropriate value objects.
- `ShoppingCart` in this example is **not thread-safe**. If multiple threads act on it, synchronization or state ownership at a suitable layer is required.

**Do not name every immutable DTO an "event" or "transaction snapshot".** Type names must reflect their real meaning and validity period.

## 6. Verifying With Tests: Are Write Boundaries Protected?

Tests should answer **two distinct questions**:

1. Do valid changes produce accurate results according to the rules?
2. Can external callers bypass the owner to cause invalid state?

### 6.1. JUnit 5 Unit Tests for the Example

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShoppingCartTest {
    @Test
    void subtotalReflectsQuantityChange() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 2));

        assertEquals(200_000L, cart.snapshot().subtotalVnd());

        cart.changeQuantity("BOOK", 3);

        assertEquals(300_000L, cart.snapshot().subtotalVnd());
    }

    @Test
    void snapshotDoesNotChangeWhenCartChanges() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 2));

        CartSnapshot before = cart.snapshot();
        cart.changeQuantity("BOOK", 3);

        assertEquals(200_000L, before.subtotalVnd());
        assertEquals(300_000L, cart.snapshot().subtotalVnd());
    }

    @Test
    void callerCannotMutateSnapshotList() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 1));

        List<CartLine> view = cart.snapshot().lines();

        assertThrows(
            UnsupportedOperationException.class,
            () -> view.add(new CartLine("PEN", 10_000L, 1))
        );

        assertEquals(100_000L, cart.snapshot().subtotalVnd());
    }

    @Test
    void rejectsDuplicateSkuAndInvalidQuantity() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 1));

        assertThrows(
            IllegalArgumentException.class,
            () -> cart.addLine(new CartLine("BOOK", 90_000L, 1))
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> cart.changeQuantity("BOOK", 0)
        );
    }

    @Test
    void rejectsArithmeticOverflowWhenSubtotalIsQueried() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", Long.MAX_VALUE, 2));

        assertThrows(
            ArithmeticException.class,
            () -> cart.snapshot().subtotalVnd()
        );
    }
}
```

These tests verify the **illustrative model and invariants**. They do not prove that real-world discount, tax, shipping, or payment rules are correct.

### 6.2. Tests Matter More Than Line Counts

A refactoring can turn 30 lines of setters into 20 lines of wrappers while still letting callers write invalid state. Good tests should protect:

- Lines with blank SKUs or invalid quantities cannot be added.
- Changing quantity updates totals computed from source data accurately.
- Snapshots taken prior to a change are not altered along with the cart.
- Callers cannot modify the returned list.
- Error states and arithmetic overflow are handled per contract.
- External system interactions use **confirmed values captured at the right time**.

If tests only verify that getters/setters work, you have not proven that **narrowing mutation scope was useful**.

## 7. Narrowing Scope Further: Local Variables and Temporary Data

Not all state needs a domain object. In many cases, you simply need to shorten a **variable's lifetime**.

### 7.1. Do Not Keep Temporary State in a Field If Used Only in One Calculation

Consider a service using a mutable field for calculation:

```java
final class PriceCalculator {
    private long runningTotalVnd;

    long sum(List<Long> amounts) {
        runningTotalVnd = 0L;
        for (long amount : amounts) {
            runningTotalVnd += amount;
        }
        return runningTotalVnd;
    }
}
```

If one instance serves multiple requests or threads, `runningTotalVnd` can suffer interleaved writes. Even without concurrency, it makes calculations depend on previous object state.

State can be moved to a local variable:

```java
final class PriceCalculator {
    long sum(List<Long> amounts) {
        long runningTotalVnd = 0L;
        for (long amount : amounts) {
            runningTotalVnd = Math.addExact(runningTotalVnd, amount);
        }
        return runningTotalVnd;
    }
}
```

This is a conditional improvement: the temporary variable only needs to exist during the `sum()` call, not across the entire object's scope.

**Note:** the second example adds overflow checking via `Math.addExact`, so its behavior differs from `+=` on overflow. In a refactoring aimed at preserving behavior, handle overflow rule changes **separately**, or apply the same check to both versions before comparing.

### 7.2. Split Variable: One Variable Should Not Carry Multiple Meanings

```java
long amount = subtotalVnd;
amount -= discountVnd;
amount += shippingFeeVnd;
return amount;
```

This snippet is not necessarily wrong. However, if there are many branches and a single variable is reused for **pre-discount total, post-discount total, and payable total**, reading diffs and debugging can become difficult.

A version expressing steps more clearly:

```java
long discountedSubtotalVnd = subtotalVnd - discountVnd;
long payableVnd = discountedSubtotalVnd + shippingFeeVnd;
return payableVnd;
```

When state needs to be traced by business meaning, **Split Variable** can be more helpful than comments explaining what a variable represents at each line.

Do not apply this mechanically to loop counters or accumulators that keep **the same meaning** throughout their lifetime.

## 8. Identifying Owners by Business Boundaries

State should not be decided solely by the class structure holding it. Especially in a domain, the question **who is allowed to execute a state transition** matters more than where the field sits.

### 8.1. Order Status Example

Suppose an order has statuses:

- `CREATED`: newly created, payment not yet confirmed.
- `PAID`: payment confirmed.
- `SHIPPED`: handed over to the carrier.

A problematic design:

```java
order.setStatus(OrderStatus.SHIPPED);
```

If any caller can assign `SHIPPED`, the system can mark an order as shipped even though it was never paid.

The aggregate can own named state transitions instead:

```java
enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED
}

final class Order {
    private OrderStatus status = OrderStatus.CREATED;

    OrderStatus status() {
        return status;
    }

    void markPaid() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Order is not payable");
        }
        status = OrderStatus.PAID;
    }

    void markShipped() {
        if (status != OrderStatus.PAID) {
            throw new IllegalStateException("Order is not ready to ship");
        }
        status = OrderStatus.SHIPPED;
    }
}
```

These methods **do not let callers choose arbitrary statuses**; they name actions and verify preconditions before writing.

This is only an **illustrative** state machine. A real system needs to consider cancellations, refunds, partial payments, duplicate webhooks, address changes, and many operational states.

### 8.2. How Are Responsibilities Divided Between Aggregates and Services?

- The payment gateway returns an external outcome; **it does not directly get write access to Order's status field**.
- An application service can call the gateway, verify the result, and invoke `order.markPaid()` according to valid workflow.
- `Order` protects **internal state transitions** of the order.
- The repository or transaction boundary is responsible for persisting changes consistently per requirements.
- Listeners/emails can receive events or snapshots to read, **without setting status on the Order record themselves**.

One aggregate method does not solve everything: authorization, payment reconciliation, cross-system transactions, retries, and concurrency protection still have their own owners.

### 8.3. Owner and Write-Authority Matrix

| State | Decision Maker | Who Can Request a Change? | Primary Readers |
| --- | --- | --- | --- |
| Line items in cart | ShoppingCart/aggregate | Use cases sending `addLine`, `changeQuantity` | Checkout, UI via snapshot |
| Order status | Order and application workflow | Business commands after verifying conditions | Invoice, notification, reporting |
| Available inventory | Inventory owner + DB transaction | Controlled reserve/release flows | Quotes and UI via projection |
| Finalized order fees | Order confirmation workflow and official store | Only operations defined in the contract | Invoice, email, order history |
| Display cache | Cache/projection component | Synced from events or primary source | Read queries |

This matrix is not a universal rule. A system might use event sourcing, CQRS, or another model, yet it still must answer **who holds authority over state truth**.

## 9. Derived State, Snapshots, and Source of Truth

A common mistake is maintaining **two sources authorized to be considered true** for the same fact.

For example:

```java
cart.lines.add(...);
cart.subtotalVnd = ...;
order.totalVnd = ...;
invoice.totalVnd = ...;
```

If all of these values can change independently, it is hard to know which is right when they disagree.

Three kinds of data must be separated:

1. **Mutable source data:** cart lines, current quantities.
2. **Recomputable derived values:** subtotal of an editable cart.
3. **Business-point finalized results:** order amount confirmed and stored as the basis for payment/invoicing.

### When to Recompute, When to Store a Snapshot?

**Editable shopping cart:** subtotal can be recomputed from line items, provided policies and input data remain valid per contract.

**Confirmed order:** generally must preserve the total and pricing details as of confirmation time. Recomputing from new promotions, catalog prices, or shipping fees can unexpectedly alter historical invoices.

A conceptual flow:

```mermaid
flowchart TD
    A["ShoppingCart: editable state"] --> B["CartSnapshot: consistent read within model scope"]
    B --> C["Pricing: apply effective policies"]
    C --> D["Order: finalize amounts and versions/rules if needed"]
    D --> E["Transactional data store"]
    E --> F["Invoice / Email / Reporting: read finalized results"]
```

**Do not confuse an immutable snapshot object with a database transaction.** An immutable snapshot protects callers from directly mutating received data; finalizing an order still requires appropriate concurrency, inventory, payment, and recovery mechanisms.

## 10. Mutation Scope and Concurrency Issues

Putting state into a class with `private` fields does not make it safe when multiple threads or processes operate concurrently.

### 10.1. Within One Process: Race Conditions

Suppose a singleton stores `remainingSeats`:

```java
final class SeatCounter {
    private int remainingSeats = 1;

    boolean reserveOne() {
        if (remainingSeats > 0) {
            remainingSeats--;
            return true;
        }
        return false;
    }
}
```

Two threads can both observe one remaining seat and both decrement it. This is a non-atomic **read–check–write**.

For **a simple single process**, synchronization can be considered:

```java
final class SeatCounter {
    private int remainingSeats = 1;

    synchronized boolean reserveOne() {
        if (remainingSeats > 0) {
            remainingSeats--;
            return true;
        }
        return false;
    }
}
```

`synchronized` protects the critical section **on the same instance** if all related operations obey that lock. It **does not protect** seats when two instances on different servers write to a shared database.

### 10.2. In the Database: Write Owners and Transactions

For a stock pool shared across processes, a conditional update (illustrative SQL) can be appropriate:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
  AND version = :expectedVersion;
```

The application side must check the affected row count:

- **1 row:** the update met conditions at the moment the database executed the statement.
- **0 rows:** insufficient stock, version changed, or record missing; distinguish and handle per contract.

This illustrates **conditional update / optimistic concurrency**. Correctness also depends on data constraints, isolation levels, transactions, DB engine, and how other write paths interact. A single SQL statement does not automatically make reserving, charging, and notifying atomic.

### 10.3. Across Services: An Authoritative Write Owner

If an Inventory service owns stock, other services should **send reserve/release requests** or consume events/snapshots rather than directly editing a local inventory copy and treating it as official data.

Centralizing rules this way introduces its own design considerations:

- Latency and eventual consistency of read copies.
- Idempotency when requests or events are redelivered.
- Preserving update ordering or versions.
- Failure recovery across services.
- Access control over writes and conflict detection.

**Do not adopt a distributed model when an application only needs simple local state.** Owner scope must match the scope across which state is actually shared.

## 11. Distinguishing Actively Mutating State from Immutable Value Objects

An **entity or aggregate** typically has identity and a valid lifecycle of change; you should not necessarily force all of it into immutable objects.

Conversely, many **value objects** like `Money`, `DateRange`, `OrderId`, or `ShippingRegion` fit immutability well:

- Clear value semantics.
- Invariants verified at creation.
- When "changing" a value, construct a new object.
- Compared by value rather than identity.

For example:

```java
record MoneyVnd(long amount) {
    MoneyVnd {
        if (amount < 0) {
            throw new IllegalArgumentException("Amount must be non-negative");
        }
    }
}
```

This illustrates a **non-negative money type for a specific context**. Do not enforce non-negativity on every money value if the system needs negative amounts for refunds or accounting adjustments.

An entity can hold an immutable `MoneyVnd` while the entity itself allows changes via contracted methods.

### Immutable Wrappers Do Not Replace Ownership

If callers can replace every `MoneyVnd` on `Order` through an unconditional setter, immutable value objects still fail to protect the rule "do not change the amount after the order is finalized".

Therefore, **immutability of components** and **mutation authority of the owning entity** are two distinct layers of protection.

## 12. Choosing Refactoring by Root Cause

| Verified Symptom | Appropriate Direction | What to Avoid |
| --- | --- | --- |
| Mutable field editable by any caller | **Encapsulate Variable**; private field, named write API, no leaked references | Getter returning the internal mutable collection itself, or unchecked setters |
| Temporary variable reused for multiple meanings | **Split Variable**, Introduce Explaining Variable | Creating too many variables/helpers making algorithm flow hard to read |
| Derived state often drifts from source data | **Replace Derived Variable with Query**, or cache with owner/invalidation | Deleting finalized transaction snapshots meant to stay intact |
| Multiple aliases mutate the same data | **Change Reference to Value**, defensive copies, immutable elements | Assuming `Collections.unmodifiableList` makes elements immutable |
| Write operation sits in the wrong responsibility class | **Move Method**, Extract Class/Policy, named domain methods | Moving behavior into entities when it depends on external infrastructure |
| Setter allows invalid states | **Remove Setting Method**, replace with guarded transitions | Removing valid mutability the workflow genuinely needs |
| Mutable state shared across multiple requests | Narrow to local/request scope, or synchronize appropriately | Putting `synchronized` on one instance and calling the whole cluster safe |
| Multiple services write primary data | Define authoritative owner, commands, and transaction boundaries | Creating multiple copies that all claim authority |
| Compact local state, single owner, easy to test | **Keep current mutation** | Mechanically refactoring into dozens of immutable wrappers |

### 12.1. Do Not Just Rename `setX()`

If `updateOrderStatus(anyStatus)` still lets callers pick arbitrary statuses, renaming reduces very little risk. An API like `markPaid()` or `cancel()` should **enforce confirmed preconditions and postconditions**.

### 12.2. Do Not Duplicate Policies When Moving Logic

If both the controller and service check "an order can only ship after payment", moving logic must establish **one core place enforcing the invariant**. Other layers can still perform input validation or authorization for their own purposes, but you should not have multiple authorities deciding the same policy and drifting apart.

### 12.3. Do Not Turn Every Change into Copying Entire Data Structures

A mutable object scoped to one function or a clear-owner transaction can be reasonable and efficient. Copying a large structure after every operation can create noticeable overhead. On performance-sensitive paths, measure in practice rather than guessing "immutable is always faster/slower".

## 13. Verifying Through Source Code, Tests, History, and Metrics

Before refactoring, state a concrete hypothesis:

> "The cart currently lets multiple components mutate `lines` and `subtotalVnd` directly. This can cause totals to diverge from quantities. I will inventory all write sites, test invariants, and check related bugs before moving mutation into `ShoppingCart`."

### 13.1. Mapping Reads and Writes

Read the code and its callers, not just the class holding the field:

| State | Who Reads? | Who Writes? | Invariant to Protect |
| --- | --- | --- | --- |
| `cart.lines` | Checkout, UI, pricing | Controller, promotion, cart service? | No invalid lines; SKUs follow rules |
| `cart.subtotalVnd` | Checkout, payment | Sites updating line items? | Matches lines at calculation time |
| `order.status` | Reporting, notification | Payment worker, shipping worker? | Valid status transitions |
| `inventory.available` | Checkout, operations | Inventory owner and jobs? | Non-negative and not oversold per policy |
| `settledOrder.payableVnd` | Invoice, email, audit | Order finalization workflow | Not recomputed from new policies |

Question marks in the table mean **must be verified against the real project**. This is an investigation template, not a claim that a given architecture uses those exact components.

To uncover scattered write authority, look for:

- Setters, collection mutations (`add`, `remove`, `clear`, `put`), field assignments, and callbacks editing input objects.
- Places returning mutable collections/arrays via getters or DTOs.
- Static state, caches, singletons, shared instances.
- Error-handling flows that partially mutate state before throwing.
- Snapshot creation points, transaction saves, or event emissions.
- Callers of mutating methods and the circumstances under which they can run concurrently.

### 13.2. Testing by Invariants, Not Only Single-Step Values

For a shopping cart, tests should prove:

- Invalid line items are rejected.
- Changing quantity preserves unit price and SKU.
- Totals are computed from current data.
- Snapshots are not modified when the source cart changes.
- Callers cannot mutate collections indirectly.

For order status, also test:

- Cannot `markShipped()` from `CREATED`.
- Cannot repeat `markPaid()` if the contract forbids it.
- If payment fails, the order is not recorded as paid.
- With retries/duplicate webhooks, status and side effects follow the contract.

For cross-process data, unit tests do not replace **integration/concurrency tests** and transaction verification.

### 13.3. Reading Change History

Commits/PRs or bug reports may reveal:

- One field updated while forgetting a derived field.
- Developers repeatedly adding setters "for quickness".
- A bug appearing after putting a mutable object into a cache/singleton.
- Past lost updates or double charges from two different write paths.
- A group of related rules frequently modified across many places instead of a shared owner.

**History alone does not prove root cause.** A multi-file change can be valid when updating API, schema, UI, and tests; check whether **decision logic** itself is fragmented.

### 13.4. Using Metrics With Clear Limits

| Metric/Signal | What It Suggests | Limitation |
| --- | --- | --- |
| Number of write sites to a field/collection | May indicate hard-to-control multiple writers | One owner can have multiple valid write methods |
| Number of aliases crossing boundaries | Blast radius of mutation may be wide | Passing references does not cause bugs if write rights are controlled |
| Number of setters or public mutable fields | Opportunity to examine encapsulation | DTOs/frameworks may need specific binding patterns |
| Number of tests needing mutable context setup | May show state is hard to isolate | Full use-case tests sometimes need wide context |
| State-related regression bugs | Practical evidence of maintenance pain | Requires root-cause analysis, not generalizing from one bug |
| Number of threads/processes writing same data | Risk of contention and conflict | Also depends on transaction/isolation and owner model |
| Change frequency / co-change | State and rules may be scattered | Commits including UI/tests routinely touch multiple files |

**There is no universal threshold** such as "two writers on a field is a smell" or "every List must be immutable". Metrics help prioritize reading; conclusions require business context and behavioral evidence.

## 14. Relationship to Other Code Smells

Mutable Data often interacts with responsibility smells in software design modules.

| Smell | Connection to State Mutation Authority |
| --- | --- |
| **Long Method** | Long function calculates, mutates state, writes DB, and emits events, making order and intermediate state hard to control |
| **Large Class** | An object holds state for unrelated workflows and has too many reasons to change |
| **Duplicate Code** | Multiple callers repeat the same invariant checks before mutating state, drifting when rules change |
| **Feature Envy** | A service repeatedly reads/writes fields of another object instead of invoking owner behavior |
| **Shotgun Surgery** | Changing a state rule forces edits to many setters/callers because write authority is scattered |
| **Primitive Obsession** | Status/string/flag parameters fail to express valid states or clear units |
| **Data Clumps** | Multiple values must change together yet are mutated independently, lacking a concept holding the invariant |
| **Lazy Class / Middle Man** | Merging redundant wrappers can make sense, but do not delete owners/boundaries merely because a class is small |

Do not call every multi-file edit Shotgun Surgery, or every DTO with setters a Large Class. Identify **which business responsibility has scattered writers** and what the real consequences are.

## 15. Process for Narrowing Scope and Choosing Owners

A practical process can follow eight steps:

1. **Identify the specific state.** Record data type, storage location, change timing, and invariants to preserve.
2. **List all writers and readers.** Find direct mutations, aliases, callbacks, framework configs/runtime hooks, and async flows.
3. **Identify the rightful business owner.** Who decides a change command is allowed? Who recovers on error?
4. **Pick the smallest reasonable scope.** Local variable, per-request instance, aggregate, or authoritative service/DB.
5. **Define named write APIs.** `changeQuantity`, `markPaid`, `reserveStock`; validate inputs and invariants.
6. **Choose appropriate read access.** Read-only APIs, snapshots, immutable value objects, queries, or projections; do not leak mutable collections accidentally.
7. **Protect and migrate incrementally.** Write tests first, switch callers to the owner, verify side effects, concurrency, and historical data if relevant.
8. **Evaluate results and stop.** Did uncontrolled write sites decrease? Are invariants centralized? Did you introduce overengineering or needless copy costs?

### Decision Diagram

```mermaid
flowchart TD
    A["Mutable state spotted"] --> B{"Who can currently write?"}
    B -->|"Only local owner"| C{"Any broken invariants or hard to read?"}
    C -->|"No"| D["Keep local mutation if reasonable"]
    C -->|"Yes"| E["Improve names, Split Variable, or API"]
    B -->|"Multiple aliases/callers"| F["Map writer-reader and invariants"]
    F --> G{"Can one owner protect state?"}
    G -->|"Yes"| H["Encapsulate writes, return snapshot/value"]
    G -->|"Multiple processes/services"| I["Define authoritative owner + transactions"]
    H --> J["Test behavior and boundaries"]
    I --> J
    E --> J
    J --> K{"Preserves invariants and needed behavior?"}
    K -->|"No"| L["Investigate differences, adjust"]
    K -->|"Yes"| M["Assess coupling, cost, and stopping point"]
```

The diagram only helps frame questions. For multi-user state, "one owner" may be **a service and a transaction**, not a Java instance living inside a single request.

## 16. Common Mistakes

1. **"Mutation is always a code smell."** Local counters and entity state with clear lifecycles both legitimately need to change.
2. **"Making fields `private` is enough protection."** Getters returning mutable references or wide setters can still break invariants.
3. **"`List.copyOf` makes the whole object tree immutable."** Lists are shallow-copied; mutable elements can still change.
4. **"All state should be singletons so it can be shared."** Wide scope increases interference between requests and threads.
5. **"Having domain methods automatically makes it thread-safe."** A method protecting local invariants does not replace cross-process transactions.
6. **"`synchronized` alone prevents lost updates in the DB."** Locks on a single instance do not coordinate independent servers.
7. **"A getter recomputing totals can replace every snapshot."** Finalized transactions generally must keep amounts as of confirmation time.
8. **"Renaming a setter establishes ownership."** APIs must enforce valid conditions; the decision maker must be clear.
9. **"Moving all state into one huge class eliminates scattering."** That can create a Large Class with many reasons to change.
10. **"All read data requires deep copying."** Consider semantics, element mutability, and actual cost.
11. **"Green tests mean it is safe under concurrent execution."** Race conditions and transaction conflicts need dedicated tests and designs.
12. **"Changing structure and changing policy at the same time is fine."** Separate behavior-preserving refactoring from business changes so regressions can be analyzed clearly.
13. **"Another service reads a copy so it can mutate that copy as primary data."** Read models/projections can be asynchronous and require clear ownership.

## 17. Applied Exercises

### Scenario A — Temporary Variable Becomes a Field

A class shared across multiple requests has a `currentTotal` field, reset to 0 at the start of every summation and incremented inside a loop.

Answer:

1. Does this field need to outlive a single call?
2. If two requests invoke the method concurrently, what happens?
3. When turning it into a local variable, which behaviors need verification?
4. If the total must check for overflow, how do you handle that contract change?

**Hint:** narrowing scope to local can remove state dependencies between calls, but pay attention to arithmetic rules during refactoring.

### Scenario B — Cart Exposes Its List

A class has `private final List<CartLine> lines`, yet its getter returns `lines` directly. Many callers add/remove items directly, while a `subtotalVnd` field is updated by another service.

Answer:

1. Why is `private` insufficient protection?
2. How many data sources must stay synchronized?
3. Who is the right owner for `changeQuantity()`?
4. If `List.copyOf` is used while `CartLine` stays mutable, what gap remains?
5. What test proves an alias cannot alter a snapshot?

### Scenario C — Payment Status

A `PaymentRecord` has a public `setStatus(String)`. Both a webhook worker and a controller can assign `"PAID"`, `"FAILED"`, or `"PENDING"`.

Answer:

1. Which state transitions need business validation?
2. Should you create an enum, state machine, or named domain methods?
3. Who has write authority when a webhook is redelivered?
4. What do a DB version or idempotency key protect that an in-memory guarded setter cannot?

### Scenario D — Inventory Across Two Servers

Two servers both read that one product remains and both try to place an order. Each server has an `InventoryCounter` object containing a mutable field and a `synchronized reserveOne()` method.

Answer:

1. Why is locking on each instance insufficient to protect a shared inventory source?
2. Where should the owner and transaction live?
3. What bug can conditional updates/optimistic locking help prevent?
4. If reservation succeeds but charging payment fails, what must be handled separately?

### Capstone Exercise — Owner Diagnostic Dossier

Pick a mutable piece of state in a hypothetical application. Fill in the table:

| Item | Required Answer |
| --- | --- |
| State | Field/data name, semantics, lifetime scope |
| Invariants | What must always be true, what is allowed to change |
| Current writers | Classes, jobs, requests, services allowed to write |
| Readers | Consumers reading directly, via snapshot, or projection |
| Risks | Aliases, drifted derived state, race conditions, wrong timing |
| Proposed owner | Object, aggregate, transaction, or authoritative service |
| Write API | Named actions and preconditions |
| Read API | Query/snapshot/value object/read model |
| Tests | Business edges, side effects, history, and concurrency if needed |
| Counter-evidence | Why existing mutation might be completely reasonable |
| Stopping criteria | Behavior preserved, invariants clear, reasonable cost |

Write a conclusion: **KEEP / NARROW SCOPE / MOVE OWNER / INSUFFICIENT EVIDENCE**. Choosing to **keep local mutable state** is right if you have proven it does not materially raise risk.

## Key Takeaways

**Handling Mutable Data is not about eliminating every assignment, but determining who has authority to change state, within what scope, and under which invariants.** Start from real read/write sites, narrow temporary data lifetimes, encapsulate state in the proper owner, limit aliases, and separate derived data from finalized transaction results. When state is shared across multiple threads or services, also verify transactions, versioning, and idempotency. Choose refactorings based on **context, tests, history, and cost of change**, rather than modifying mechanically simply upon spotting mutable data.
