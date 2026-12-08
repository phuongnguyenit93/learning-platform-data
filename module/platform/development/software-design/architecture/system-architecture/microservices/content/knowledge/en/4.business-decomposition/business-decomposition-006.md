# Identifying Aggregates and Invariants That Must Be Protected Locally

In microservices, business decomposition only pays off when each service knows **which data it owns, which rules must hold immediately, and which operations may execute within a single local transaction**. In Domain-Driven Design (DDD), an Aggregate is the tool that defines this boundary at the domain-model level.

This lesson focuses on identifying aggregates, distinguishing local invariants from rules spanning multiple aggregates or services, and translating design decisions into commands, code, transactions, and tests. The running example is an ordering system; the same approach applies to e-wallets, bookings, warehouse operations, or subscription management.

## 1. Concepts to Distinguish

An **Entity** is a domain object with persistent identity over time, such as `Order`, `OrderLine`, or `Subscription`. Two entities may hold identical attribute values and remain two distinct entities.

A **Value Object** has no independent identity; it is defined by its attributes and is normally immutable once created. Examples: `Money`, `Address`, `DateRange`. Validating constraints during value object construction reduces invalid states that aggregates have to handle.

An **Aggregate** is a cluster of entities and value objects treated as **a single unit for preserving consistency**. All permitted mutations must pass through the **aggregate root**, and invariants belonging to the aggregate must hold when the persistence transaction completes.

An **Aggregate root** is the entity standing at the public boundary of the aggregate. External components reference the root solely by ID, invoke behaviors on the root, and never bypass the root to directly mutate child entities.

A **Bounded context** is a boundary of domain language and business models. One bounded context can contain many aggregates. Bounded context, aggregate, and microservice are three distinct boundaries: one service may own multiple aggregates; one aggregate is normally owned authoritatively by a single service.

An **Invariant** is a business predicate that must always be true for committed aggregate state. Examples: "A confirmed order cannot have new line items added" or "The quantity of an order line must be greater than 0". Invariants differ from workflow goals like "Payment will eventually be reconciled", which may involve multiple asynchronous steps.

Visualizing the three boundary rings:

~~~text
Microservice / Bounded context: Ordering
|
+-- Aggregate Order #A101
|   +-- Order root
|   +-- OrderLine #1
|   +-- OrderLine #2
|   +-- ShippingAddress snapshot
|
+-- Aggregate Order #A102
|   +-- Order root
|   +-- OrderLine #1
|
+-- Aggregate CustomerCart #C80
    +-- Cart root
    +-- CartItem ...

Payments and Inventory services sit in separate ownership boundaries.
~~~

An aggregate is not synonymous with a database table, a nested object graph, a REST endpoint, or a service's entire database. Its boundary stems from **consistency rules and business behavior**.

## 2. What Is an Invariant That Must Be Protected Locally?

A local invariant is a rule that the root has enough data and control to verify, and that can be upheld within a single transaction inside the same storage boundary.

Examples for `Order`:

- Every `OrderLine` has `quantity` greater than 0.
- Within one `Order`, each SKU appears at most once; adding the same SKU either increments quantity or is rejected per domain policy.
- An empty `Order` cannot be confirmed.
- Line items may be edited only when `Order` is in `DRAFT` status.
- The `Order` total equals the sum of its lines and is non-negative; locked prices at checkout are stored as snapshots.
- An `Order` cannot be cancelled once it reaches a state designated non-cancellable by business rules.

These rules can be verified using the state of **a single `Order`** when executing the corresponding command. Some constraints can also be reinforced via value objects or database constraints for defense in depth.

Conversely, "Inventory must be sufficient and payment must succeed before shipping" involves Inventory, Payments, and Fulfillment. `Order` does not own real-time state across all three. Do not merge everything into one giant aggregate or assume multiple databases can be locked inside one local transaction. Model processes, intermediate states, events, error handling, and compensations instead.

Decision question: **If two concurrent requests modify two pieces of data, does the business require them to be checked and committed atomically together?** If yes, treat them as candidates for the same aggregate and verify ownership boundaries. If not, prefer splitting aggregates and linking via IDs, events, or workflows.

## 3. Classifying Rules by Consistency Scope

| Category | Example | Appropriate enforcement |
| --- | --- | --- |
| Inside a value object | `Money` rejects negative amounts where disallowed | Constructor/factory validation |
| Inside an aggregate | Confirmed `Order` must contain at least one `OrderLine` | Root behavioral method and transaction saving the root |
| Between two aggregates in the same service | After creating `Order`, update `Customer` stats | Same transaction only if strictly essential; prefer events if eventual convergence suffices |
| Across services | Authorize payment, reserve stock, and create shipment | Saga/process manager, pending states, events/messages, retries, and compensation |
| Read/display rules | Dashboard total revenue reflects received events | Projection/read model, tolerating documented lag |

Classification is a design decision that must be justified by business requirements. "Same service" does not automatically mean "same aggregate". "Having a foreign key" also does not prove items belong in the same transactional boundary.

For cross-service rules, document valid intermediate states, wait timeouts, expiration owners, and what happens when a step fails. Eventual consistency does not mean ignoring invariants; it requires placing immediate invariants locally and coordinating cross-boundary processes to converge.

## 4. Step-by-Step Process for Identifying Aggregates from the Domain

### Step 1 — Identify Bounded Contexts and Vocabulary

Interview domain practitioners; list meaningful concepts in context such as `Order`, `Payment`, `StockReservation`, `Shipment`. Avoid forcing one shared entity across contexts with different meanings: Sales' "Order" is not necessarily Shipping's "Order".

### Step 2 — Gather Business Commands and Events

Start from behavior, not table diagrams. Example:

| Command | Expected outcome/event |
| --- | --- |
| `AddOrderItem` | `OrderItemAdded` |
| `RemoveOrderItem` | `OrderItemRemoved` |
| `ConfirmOrder` | `OrderConfirmed` |
| `CancelOrder` | `OrderCancelled` |
| `ReserveStock` | `StockReserved` or `StockReservationRejected` |
| `AuthorizePayment` | `PaymentAuthorized` or `PaymentDeclined` |

Ask who issues each command, when it gets rejected, which concurrent states can arise, and what evidence proves success.

### Step 3 — Express Invariants as Testable Predicates

Replace "valid order" with "`ConfirmOrder` is rejected if line count is 0". Replace "never oversell" with "total reserved quantity of an SKU at a warehouse must not exceed allocatable quantity", then pinpoint the Inventory aggregate owning that data.

A well-formed invariant specifies scope, conditions, timing, and violation handling. Not every business rule is an immediate invariant; policies evaluated against data outside the aggregate sometimes belong in an application service and must be re-checked at the appropriate point.

### Step 4 — Identify Data That Must Mutate Atomically

Group attributes/objects that must stay synchronized to prevent invalid states. If adding a line item must update the order total simultaneously, `OrderLine` and `Order` total belong inside the `Order` boundary; safer yet, compute total from lines or update within the same root method.

Do not embed entire `Customer` and `Product` objects inside `Order` merely because `Order` needs a customer name or product price. Store `CustomerId`, `ProductId`, and a snapshot of attributes fixed at order placement.

### Step 5 — Choose the Root and Behavioral API

The root must have a stable ID, control over state transitions, and intention-revealing methods such as `addItem`, `confirm`, `cancel`. Do not expose public setters allowing callers to mutate states or child collections arbitrarily.

Callers load the root, invoke behaviors, and save the root within a transaction. Querying DTOs/read models can be optimized independently without hydrating the full aggregate.

### Step 6 — Check Concurrent Conflicts

Look for two commands that could execute simultaneously: two requests editing quantities on the same `Order`, two transactions reserving the same SKU, confirming and cancelling the same `Order`. Choose optimistic locking, conditional updates, row locks, or techniques suited to actual contention levels. Checking only in application code before saving fails if two transactions read the same stale state.

### Step 7 — Control Aggregate Size and Data Loading

An aggregate should stay small enough to load and persist efficiently. If an `Order` accumulates millions of tracking history entries, that history should not sit as a collection inside the `Order` root just for ORM convenience. Reporting-only data or data outside invariants can move to separate aggregates or projections.

### Step 8 — Validate Against Failure Scenarios

Test duplicate commands, out-of-order commands, rolled-back transactions, workers replaying events, timeouts calling external services, and concurrent mutations. If the root boundary cannot uphold invariants under these conditions, revisit the model or transaction mechanism.

## 5. Example: Aggregates in an Order Placement Flow

Suppose an e-commerce system comprises Ordering, Inventory, Payments, and Shipping.

**Ordering** owns `Order`. It enforces valid state transitions, positive line quantities, confirmation criteria, locked totals, and cancellation rules. `Order` holds `CustomerId`, `ProductId` references, price snapshots, and shipping address. Product catalog entries are not child entities of `Order`.

**Inventory** owns reservation rules at an appropriate granularity—such as an `InventoryPosition` per SKU per warehouse, or a stock unit lockable independently. The rule "never reserve past allocatable stock" must execute atomically where stock counts live, handling concurrency.

**Payments** owns `Payment`/`PaymentAttempt`, provider transaction states, and the rule against recording a payment twice. Gateway tokens and raw responses stay outside the `Order` aggregate.

**Shipping** owns `Shipment` and delivery transitions; `Order` status only reflects high-level progress needed by the buyer.

Illustrative decision table:

| Rule | Responsible aggregate | Enforced locally |
| --- | --- | --- |
| Non-empty order required to confirm | `Order` | Yes, inside Ordering's transaction |
| Total equals locked price details | `Order` | Yes, inside `Order` |
| No line edits after confirmation | `Order` | Yes, via the root |
| Total reserved units cannot exceed available stock | Appropriate inventory aggregate | Yes, inside Inventory |
| Payment cannot be recorded twice | `Payment`/`PaymentAttempt` | Yes, plus integration idempotency |
| Ship only after payment and stock hold succeed | Cross-service workflow | Via orchestration; not a sole local invariant of `Order` |

A possible flow:

~~~text
Ordering: ConfirmOrder
  -> Order transitions from DRAFT to PENDING_FULFILLMENT
  -> write OrderConfirmed to outbox in the same transaction

Inventory: receives OrderConfirmed
  -> attempts stock reservation
  -> emits StockReserved / ReservationRejected

Payments: processes payment request
  -> emits PaymentAuthorized / PaymentDeclined

Process manager / saga:
  -> once preconditions are met, requests Shipping to create Shipment
  -> if a step fails, releases reservation or refunds per policy
  -> records final state and routes to manual handling when needed
~~~

State and event names are illustrative; the sequence of holding stock versus capturing payment depends on business policy. The key is that each service **decides and updates what it owns**, while the overarching workflow coordinates committed outcomes.

## 6. Implementing an `Order` Aggregate in Java

A simple example demonstrating rules inside an aggregate. The locked price is passed in when adding an item; validating current pricing or applying promotions happens in the application flow and relevant pricing policies prior to locking. The class omits ORM details to focus on behavior.

~~~java
import java.math.BigDecimal;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

public final class Order {
    public enum Status { DRAFT, CONFIRMED, CANCELLED }

    private final UUID id;
    private final UUID customerId;
    private final Map<String, OrderLine> lines = new LinkedHashMap<>();
    private Status status = Status.DRAFT;
    private static final int MAX_DISTINCT_SKUS = 50;

    public Order(UUID id, UUID customerId) {
        if (id == null || customerId == null) {
            throw new IllegalArgumentException("Missing order or customer id");
        }
        this.id = id;
        this.customerId = customerId;
    }

    public void addItem(String sku, int quantity, BigDecimal unitPrice) {
        requireDraft();
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid item");
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid unit price");
        }

        OrderLine old = lines.get(sku);
        if (old == null) {
            if (lines.size() >= MAX_DISTINCT_SKUS) {
                throw new IllegalStateException("Order line limit reached");
            }
            lines.put(sku, new OrderLine(sku, quantity, unitPrice));
        } else {
            if (old.unitPrice().compareTo(unitPrice) != 0) {
                throw new IllegalArgumentException("Different price snapshot for SKU");
            }
            lines.put(sku, new OrderLine(
                sku, Math.addExact(old.quantity(), quantity), unitPrice));
        }
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Cannot confirm an empty order");
        }
        status = Status.CONFIRMED;
    }

    public void cancel() {
        if (status == Status.CANCELLED) {
            return; // idempotent local transition
        }
        if (status != Status.DRAFT && status != Status.CONFIRMED) {
            throw new IllegalStateException("Order cannot be cancelled");
        }
        status = Status.CANCELLED;
    }

    public BigDecimal total() {
        return lines.values().stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public Status status() { return status; }
    public UUID id() { return id; }
    public UUID customerId() { return customerId; }

    public Map<String, OrderLine> lines() {
        return Collections.unmodifiableMap(lines);
    }

    private void requireDraft() {
        if (status != Status.DRAFT) {
            throw new IllegalStateException("Order is not editable");
        }
    }

    public record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
        public OrderLine {
            if (sku == null || sku.isBlank() || quantity <= 0
                    || unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }
}
~~~

Design notes in this example:

1. Callers cannot mutate `OrderLine` directly because records are immutable, the map is encapsulated, and only the root permits mutations.
2. The root rejects edits after `CONFIRMED`; invalid states fail before transaction commit.
3. Each SKU has a single line per `Order` because the map is keyed by SKU. Locked prices per SKU must match; if business rules allow multiple prices for the same SKU, line identity keys must be designed differently.
4. Total is computed from lines, avoiding keeping a separate total column in sync. Multi-currency systems need a `Money` type pairing amount and currency rather than adding two currencies indiscriminately.
5. `cancel` illustrates a sample policy; in practice, paid/shipped orders may require refund workflows and additional intermediate states. An aggregate only enforces conditions based on information it truly owns.

This is illustrative domain model code, omitting persistence mapping, authorization checks, request idempotency, maximum quantity per line, taxes, discounts, and integration events. Those responsibilities must be added per real requirements without breaking invariant boundaries.

## 7. Transactions, Concurrency, and Integrity

### One Command Writes One Aggregate

A common pattern:

~~~text
HTTP/message handler
  -> Application service: authenticate caller, load Order by id
  -> Order.confirm(): enforce invariants
  -> Repository.save(Order): same local transaction
  -> Commit succeeds
  -> Return response / emit integration signal safely
~~~

The application service orchestrates; the aggregate decides whether the operation is valid. Do not put all rules in controllers or repositories; if another code path invokes the service or a batch job runs, it must still traverse the same domain rules.

### Preventing Lost Updates

Suppose two requests concurrently read `Order` version 7 and apply different edits. If both write without checking version, the second overwrite can silently erase the first change. Use optimistic concurrency control—for example, a `version` column and conditional update:

~~~sql
UPDATE orders
SET status = :new_status, version = version + 1
WHERE order_id = :id AND version = :expected_version;
~~~

If zero rows are updated, the transaction must handle the conflict, reload state, and decide whether retrying is safe or returning a business error is appropriate. In an ORM, equivalents such as JPA `@Version` can be used. Blind retries can duplicate side effects; retry only when the command remains valid and idempotency is guaranteed.

### Invariants Where Concurrent Requests Contend for Shared Resources

Rules like "do not book beyond available seats" or "do not reserve past stock" suffer from write skew if each request checks numbers outside a transaction lock scope. Choose an aggregate representing the contended resource, paired with locking, conditional updates, or unique constraints matching the isolation level. If multiple resources must be booked atomically, re-examine requirements: do you need a local transaction locking a small resource set, or a timed hold workflow with compensation?

### Events Must Travel Together with Committed State

If you save `Order` and then publish a message separately, a crash in between drops the event. A transactional outbox writes the event record in the same transaction as `Order`; a worker relays events to the broker post-commit. Consumers must tolerate duplicate deliveries, delays, and occasional out-of-order messages via event IDs, versions, inbox/idempotency, and appropriate handling policies. Outbox alone does not magically produce "exactly-once end-to-end".

## 8. Avoiding Confusion Between Aggregates and Microservices

**One aggregate does not have to equal one service.** Ordering may own `Order`, `Cart`, and `ReturnRequest`, each with its own transactions and invariants. Service boundaries align with business capabilities, team ownership, deployment needs, data, and integration protocols.

**Do not use aggregates to force cross-service consistency.** Nesting `Payment` and `Inventory` entities inside an `Order` object does not turn cross-service calls into an atomic transaction. When another service is the true owner, `Order` should store only IDs, snapshots, or states confirmed via events.

**Do not split child entities into standalone aggregates just because they have an ID.** `OrderLine` may carry an ID for UI use while remaining inside `Order`'s lifecycle, because editing it affects `Order` invariants. Conversely, a customer's `AddressBookEntry` might be its own aggregate if it has an independent lifecycle, edit permissions, and contention profile.

**Do not pick the root by the largest table.** The root is the behavioral gatekeeper protecting consistency; table names, ORM cascades, or JSON shapes do not determine it.

**Do not allow repositories to mutate child entities directly.** A SQL statement updating `OrderLine` while bypassing the root can break invariants enforced only in domain code. For bulk operations, design equivalent guards or an explicit domain process.

## 9. Signs of Problematic Aggregate Boundaries

| Signal | Potential need for review |
| --- | --- |
| Every minor operation loads thousands of child objects | Aggregate spans data unnecessary for invariants |
| Unrelated requests continually collide on the same lock/version | Root bundles too many independent change streams |
| Rules are duplicated across controllers, workers, and APIs | Missing domain behavior on the root |
| One command must directly mutate another service's database | Data ownership boundary violated |
| A "local" invariant calls an external API to validate every time | Rule actually belongs outside the aggregate or needs a contracted snapshot |
| Commit succeeds yet the domain event disappears | Missing consistent state and outbox mechanism |
| Cross-service foreign keys or shared entities as if one schema | Independent deployment and ownership unclear |
| Every data relationship is assumed to need a shared transaction | Immediate consistency confused with eventual consistency |

These are signals to investigate, not automatic conclusions. Occasionally a larger aggregate or pessimistic lock is justified when strict atomicity is truly required and contention is low.

## 10. How to Test Invariants

Test through **commands and observable state on the root**; avoid coupling tests to setters or storage internals.

| Scenario | Expected outcome |
| --- | --- |
| Create line item with `quantity = 0` | Rejected |
| Confirm `Order` with zero lines | Rejected, status unchanged |
| Confirm valid `Order` | Transitions `DRAFT` to `CONFIRMED` |
| Add item after confirmation | Rejected |
| Re-add same SKU with same price | Increments quantity or follows chosen merge policy |
| Two commands using the same stale version | At most one write succeeds; the other gets conflict |
| Transaction saving `Order` rolls back | Corresponding outbox event also rolls back |
| Consumer receives duplicate event | No duplicate payment/stock reservation created |
| Event fails or arrives late | Workflow exhibits retries, timeouts, and observable state |

Unit tests suit pure invariants inside the root. Integration tests are needed to prove repositories, optimistic locks, transactions, and unique constraints work. Cross-service workflow tests must cover failures, retries, and compensation; unit testing `Order` alone cannot replace them.

Example pure test for confirmation:

~~~java
Order order = new Order(UUID.randomUUID(), UUID.randomUUID());

try {
    order.confirm();
    throw new AssertionError("Expected rejection");
} catch (IllegalStateException expected) {
    assert order.status() == Order.Status.DRAFT;
}

order.addItem("SKU-1", 2, new BigDecimal("10.00"));
order.confirm();
assert order.status() == Order.Status.CONFIRMED;
assert order.total().compareTo(new BigDecimal("20.00")) == 0;
~~~

In real projects, use JUnit and an assertion library instead of Java `assert`, because `assert` may be disabled if the JVM runs without `-ea`.

## 11. Short Design Decision Sheet

For each command, record these fields before coding:

| Question | What to answer |
| --- | --- |
| Which bounded context owns the behavior? | Context name, language, and responsibility |
| Which root receives the command? | Aggregate type, aggregate ID |
| Which data does the root own directly? | Child entities, value objects, snapshots |
| Which invariants must hold at commit? | Concrete predicates and rejection cases |
| Which data belongs to other aggregates/services? | Reference IDs, read/event contracts |
| How severe is write contention? | Locks, version, unique constraints, retry policy |
| What changes fall inside the transaction? | One atomic commit inside owned database |
| Are integration events needed? | Outbox, schema/version, idempotency |
| How are multi-service flows handled? | States, deadlines, retries, compensation, monitoring |

Example decision sheet for `ConfirmOrder`:

~~~text
Context: Ordering
Aggregate root: Order(orderId)
Input: ConfirmOrder(orderId, expectedVersion)
Local invariants:
  - status == DRAFT
  - at least one OrderLine
  - each quantity > 0; valid price snapshot
Atomic write:
  - update Order, version, and OrderConfirmed in outbox
Outside boundary:
  - Inventory decides stock availability
  - Payments decides payment acceptance
  - Saga coordinates order completion or rejection
Concurrency:
  - optimistic lock; return conflict on version mismatch
~~~

## 12. Questions to Finalize with Business Practitioners

- Does "Confirm Order" mean confirming the customer's request or guaranteeing stock has been reserved? Both definitions imply different states and invariants.
- Are backorders permitted for out-of-stock items? Is there a reservation hold timeout?
- Is price taken at cart-view time or confirmation time? Who has authority to override locked prices?
- Is cancellation allowed once payment is authorized/captured or a shipment is created? Which refund workflow applies?
- Is order number uniqueness system-wide, per tenant, or per customer? Apply unique constraints at the exact scope.
- How late may events arrive, and who handles workflows that fail to converge?
- Which operations can run concurrently on the same aggregate? Is contention high enough to require a different model?

Answering these questions keeps developers from smuggling unverified policies into setters or transactions.

## 13. Suggested Practice Exercise

Consider a clinic appointment booking app: patients choose a doctor, date, and time slot; patients may cancel prior to a cutoff time; a doctor must never accept two appointments in the same slot.

Identify: (1) the bounded context owning schedules; (2) the aggregate protecting the no-double-booking rule under concurrent transactions; (3) which state transitions the `Appointment` aggregate owns; (4) what happens when a deposit payment succeeds yet slot locking fails; (5) what concurrency test proves double-booking cannot happen.

Hint: simply checking "slot is free" via a read query and then inserting an `Appointment` independently invites race conditions. Identify an authoritative lockable resource or appropriate unique constraint, paired with transactions and asynchronous payment handling.

---

**Guiding rule:** Identify aggregates by **invariants that must hold after a local commit**, pick roots to guard every mutation affecting them, and treat cross-aggregate/service workflows as orchestration problems with their own states, failures, deadlines, and recovery. When these boundaries are sharp, microservices gain genuine data ownership and consistency that is easy to explain, test, and operate.
