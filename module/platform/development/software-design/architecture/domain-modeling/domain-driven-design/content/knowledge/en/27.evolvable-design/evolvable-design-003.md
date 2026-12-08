# Verifiable Preconditions, Postconditions, and Invariants

In Domain-Driven Design (DDD), a good domain model must make clear which behaviors are permitted, what must hold true before a behavior begins, and what is guaranteed after the behavior completes. These commitments allow a team to evolve software while preserving business rules.

**Design by Contract (DbC)** expresses behavior through three concepts: preconditions, postconditions, and invariants. A precondition describes what must be true before calling a behavior. A postcondition describes what is guaranteed if the behavior completes successfully. An invariant describes state that must always remain valid at the public boundaries of an object or Aggregate.

In DDD, these contracts can be expressed via Value Objects, Entity/Aggregate methods, application use cases, validation, database constraints, and automated tests. The goal is to turn rules into something readable, executable, and verifiable so future changes do not accidentally break behavior agreed upon with domain experts.

## 1. What is Design by Contract?

Design by Contract treats a software operation as an agreement between the caller and the provider:

- The caller must satisfy the promised input conditions.
- The provider must preserve invariants and deliver the promised outcome when the operation succeeds.
- If the conditions are not met, the operation must reject in the defined manner.

A contract can be expressed in Hoare notation:

\[
\{P\}\ C\ \{Q\}
\]

Where:

- \(P\) is the precondition: the condition that must hold before running.
- \(C\) is the command or behavior being executed.
- \(Q\) is the postcondition: the condition that must hold after the behavior completes successfully.

For example, a withdrawal behavior:

\[
\{amount > 0 \land balance \ge amount\}
\ \operatorname{withdraw}(amount)\
\{balance' = balance - amount\}
\]

The contract states that the withdrawal amount must be positive and the balance must be sufficient beforehand. If the withdrawal succeeds, the new balance equals the old balance minus the withdrawal amount.

This notation describes logical meaning. In real code, you must also define errors, side effects, concurrency, and what is guaranteed when the operation fails.

### What do contracts help a team clarify?

A good contract answers:

- Who is responsible for providing valid data?
- Which behaviors are permitted in the current state?
- Which state must always remain valid?
- Upon success, what does the system guarantee?
- Upon failure, does state remain unchanged?
- Which parts are allowed to change?
- How can that commitment be tested?

Contracts are not mere comments or documentation. Critical conditions must be enforced in code and verified with appropriate tests or constraints.

## 2. Distinguishing Preconditions, Postconditions, and Invariants

These three concepts are related, but they do not replace one another.

| Concept | Question | Timing | Example |
|---|---|---|---|
| Precondition | What must be true to start the behavior? | Before operation | Reserved quantity must be positive |
| Postcondition | What is guaranteed after success? | After operation | Reserved quantity increases by requested amount |
| Invariant | What state must always be valid? | Before and after every public operation | Available stock is non-negative |

Example with an `Inventory` Aggregate:

- Precondition of `reserve(quantity)`: `quantity` is greater than 0 and available quantity is sufficient.
- Postcondition upon success: `reserved` increases by `quantity`, `available` decreases by `quantity`.
- Invariant: `onHand` is non-negative, `reserved` is non-negative, and `reserved` does not exceed `onHand`.

A precondition may verify an invariant before a behavior runs. A postcondition may prove an invariant still holds afterward. Yet each answers a distinct question.

### Invariants are not conditions checked only at object creation

An invariant must hold throughout the object's entire lifecycle at public boundaries. If it is checked only in the constructor while subsequent methods can corrupt state, the invariant is not protected.

### Postconditions apply only when the behavior succeeds

If a command is rejected due to insufficient stock, the postcondition of the success branch does not apply. The contract should specify the failure outcome clearly—for example, state remains unchanged and no `StockReserved` event is emitted.

## 3. Preconditions: conditions to allow a behavior to start

Preconditions specify the minimum requirements for a behavior to be meaningful and safely executable.

For example:

- `Order.confirm()` requires the order to still be in Draft status and contain at least one order line.
- `Payment.capture(amount)` requires the payment to be authorized and `amount` to be within the capturable limit.
- `Inventory.reserve(quantity)` requires `quantity` to be positive and enough stock to be available.
- `Membership.upgrade(tier)` requires the new tier to be higher than the current tier and the customer to meet upgrade eligibility.

Preconditions may include:

1. Type and data-structure conditions.
2. Value conditions.
3. Current-state conditions.
4. Authorization conditions.
5. Related-resource or reference-data conditions.
6. Time or version conditions.

Not all preconditions belong to the same layer. For instance, verifying JSON types is the API adapter's responsibility; whether an `Order` can be confirmed is the domain's responsibility; whether an actor has permission on an order is typically checked in the application/security layer.

### Enforce preconditions at the authoritative location

Suppose an endpoint checks that an order is in Draft status before calling the handler:

    if (order.status() == DRAFT) {
        handler.confirm(orderId);
    }

This check can be useful for providing early feedback, but it is insufficient to protect the rule. State can change after the read, and another use case might call the Aggregate without going through this endpoint.

The Aggregate must still check the condition upon execution:

    order.confirm();

Domain behavior must protect business-meaningful preconditions. API checks serve only as an early feedback layer, not the final authority.

## 4. Postconditions: commitments after behavior completes

A postcondition describes what the caller can rely on after the behavior returns successfully.

Example with `Order.confirm()`:

- Order status transitions from Draft to Confirmed.
- The confirmation timestamp is recorded.
- All required order lines remain attached to the order.
- An `OrderConfirmed` event is recorded for publishing after commit.

Example with `Inventory.reserve(quantity)`:

- `reserved` increases by exactly `quantity`.
- `available` decreases by exactly `quantity`.
- The new Reservation has an identity.
- Total reserved quantity does not exceed physical on-hand stock.

A good postcondition does not merely say "the method returns true." It specifies what business outcome is guaranteed.

### Postconditions and frame conditions

In addition to what changes, a contract can describe what must not change. In DbC, this is often called a frame condition.

For example, when changing a shipping address:

- `deliveryAddress` must equal the new address.
- `orderId`, `customerId`, and order lines remain unchanged.
- Total amount remains unchanged if shipping fees do not depend on address.
- Order status remains unchanged if the business permits address changes in the current status.

Frame conditions help prevent refactorings from accidentally altering data outside the use case's scope.

### Failed behaviors also need a contract

For example, `reserve(quantity)` may return `InsufficientStock`. The contract should make clear:

- No reservation is created.
- `onHand` and `reserved` remain unchanged.
- No success event is emitted.
- The failure result carries enough information for the application to handle.

This matters especially for operations with side effects or multiple steps.

## 5. Invariants: state that must always be valid

An invariant is a rule that an object or Aggregate must maintain. It restricts which states can exist at public boundaries.

For example:

- An `OrderLine`'s quantity must be greater than 0.
- An `Order`'s total amount must not be negative.
- Total reserved quantity must not exceed on-hand quantity.
- A Captured `Payment` cannot transition back to Authorized.
- An Issued `Invoice` cannot be deleted like a draft.
- A closed account cannot continue recording new transactions.

Invariants can exist at multiple scopes:

| Scope | Example | Enforcement mechanism |
|---|---|---|
| Value Object | Quantity is always positive | Constructor/factory |
| Entity | Email or identity cannot be mutated arbitrarily | Encapsulation and behavior |
| Aggregate | Order cannot confirm with no lines | Aggregate Root |
| Bounded Context | Invoice number is unique | Domain policy and database unique constraint |
| Distributed system | Do not reserve beyond stock | Inventory-owning context, transactions, and concurrency control |

### Invariants must be protected along every mutation path

If an Aggregate has multiple public methods, every method capable of changing state must maintain invariants. Do not rely on a single application handler to preserve a rule if another write path exists.

### Invariants may depend on external data

Some rules require information owned by another context, such as credit limits or inventory stock. An Aggregate should not make network calls on its own to fetch data. The Application layer can fetch the data via a port and pass the necessary facts into the domain behavior. If that data can change concurrently, the owning context must protect the final decision.

## 6. Place contracts in the right layer in DDD

A rule must be placed in the layer that has sufficient information and authority to enforce it.

### Value Object

A Value Object protects the intrinsic invariants of a value.

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than zero"
            );
        }
    }
}
~~~

Once constructed successfully, every `Quantity` holds a positive value. Domain methods can rely on that commitment without repeating the check.

### Entity

An Entity protects its identity and valid transitions throughout its lifecycle.

For example, `Payment` may allow `authorize` while Pending and `capture` while Authorized. External code should not be allowed to assign `status` directly.

### Aggregate Root

The Aggregate Root protects invariants that must remain consistent within the Aggregate boundary. It acts as the gateway for mutating child entities.

For example, `Order` decides whether lines can be added, confirmed, or cancelled. The Application layer calls root behaviors instead of modifying `OrderLine` directly and updating totals itself.

### Application Layer

The Application Layer verifies and coordinates use-case conditions:

- Is the actor authorized to perform the action?
- Does the resource exist?
- Has reference data been loaded?
- What are the transaction boundary and expected version?
- What result should be returned after commit?

The Application layer should not replace Aggregate invariants with scattered conditional checks.

### Infrastructure and database

Database constraints protect conditions that must hold even across multiple instances or concurrent writers:

- Unique constraints.
- Foreign keys.
- Check constraints.
- Optimistic version columns.
- Atomic conditional updates.

These constraints complement the domain model; they do not replace expressing rules in the domain language.

## 7. Example: contract of the Inventory Aggregate

Suppose `Inventory` manages stock quantities at a warehouse. The model has:

- `onHand`: physical quantity in the warehouse.
- `reserved`: quantity reserved for orders.
- `available`: quantity still available to reserve.

Invariants:

\[
onHand \ge 0
\]

\[
reserved \ge 0
\]

\[
reserved \le onHand
\]

\[
available = onHand - reserved
\]

Precondition of `reserve(quantity)`:

\[
quantity > 0 \land quantity \le available
\]

Postconditions upon success:

\[
reserved' = reserved + quantity
\]

\[
available' = available - quantity
\]

Frame conditions:

- `onHand` does not change.
- `productId` and `warehouseId` do not change.
- Existing reservations are not altered.

### Domain model implementation

~~~java
public final class Inventory {
    private final ProductId productId;
    private final WarehouseId warehouseId;
    private int onHand;
    private int reserved;

    public Inventory(
            ProductId productId,
            WarehouseId warehouseId,
            int onHand,
            int reserved
    ) {
        this.productId = Objects.requireNonNull(productId);
        this.warehouseId = Objects.requireNonNull(warehouseId);

        if (onHand < 0 || reserved < 0 || reserved > onHand) {
            throw new IllegalArgumentException(
                    "Invalid inventory state"
            );
        }

        this.onHand = onHand;
        this.reserved = reserved;
    }

    public int available() {
        return onHand - reserved;
    }

    public int onHand() {
        return onHand;
    }

    public int reserved() {
        return reserved;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive"
            );
        }

        if (quantity > available()) {
            throw new InsufficientStock();
        }

        reserved += quantity;
    }

    public void release(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive"
            );
        }

        if (quantity > reserved) {
            throw new IllegalStateException(
                    "Cannot release more than reserved"
            );
        }

        reserved -= quantity;
    }
}
~~~

The constructor enforces the initial invariant. Public behaviors enforce preconditions and preserve invariants after each change.

In this simple example, `reserved += quantity` cannot exceed `onHand` because the precondition checked `quantity <= available()`. In a real system, Reservation identity and lifecycle, persistence, transactions, and concurrency control would be added.

### Verifying postconditions

After `reserve(3)` succeeds:

- New `reserved` equals old `reserved` plus 3.
- New `available` equals old `available` minus 3.
- `onHand` is unchanged.
- Invariants still hold.

If `reserve(3)` fails due to insufficient stock, state must remain unchanged.

## 8. Command preconditions and authorization

Not every input condition is a domain invariant. A use case may require the actor to have permission to act on the resource.

For example, `CancelOrderCommand` may require:

- A valid Order ID.
- An authenticated actor.
- The actor has permission to cancel that customer's order.
- The order has not yet shipped.
- The cancellation reason satisfies policy.

Classification:

- Order ID is structurally valid: boundary or Value Object.
- Actor is authenticated: authentication layer.
- Actor is authorized to cancel the order: application authorization policy.
- Order can be cancelled in its current state: domain behavior.
- Cancellation reason is mandatory per policy: application or domain depending on ownership.

Do not lump every condition into a single giant `validate()` method. Place each condition where responsibility lies and ensure the use case cannot bypass security- or business-critical checks.

## 9. Contracts for state transitions

An Entity or Aggregate often has a state machine. Each behavior's contract should define source states, target states, and transition conditions.

Example for `Order`:

    DRAFT
      | confirm
      v
    CONFIRMED
      | ship
      v
    SHIPPED
      | deliver
      v
    DELIVERED

Some transitions must be rejected:

    DRAFT -> DELIVERED
    CANCELLED -> SHIPPED
    DELIVERED -> CANCELLED

Contract table:

| Behavior | Precondition | Postcondition |
|---|---|---|
| `confirm()` | Draft, at least one line, pricing finalized | Confirmed, `confirmedAt` recorded |
| `ship()` | Confirmed, fulfillment ready | Shipped, `shippedAt` recorded |
| `deliver()` | Shipped, valid proof of delivery | Delivered, `deliveredAt` recorded |
| `cancel(reason)` | Not Shipped or Delivered, valid reason | Cancelled, `reason` and `cancelledAt` saved |

The Aggregate must control these transitions. Do not expose a setter for `status` that lets callers pick the target state themselves.

### State transitions can emit Domain Events

If `confirm()` succeeds, the Aggregate can record `OrderConfirmed`. The event is published only after the transaction saving the Aggregate commits, typically via an outbox if delivery guarantees are needed.

A domain method's postcondition may be that the event has been recorded on the Aggregate; the use case's postcondition may include the event being durably persisted alongside the state change. Those two commitments belong to different scopes.

## 10. Contracts and business errors

When a precondition is not met, the system needs a clear way to reject the request.

You can use domain-meaningful exceptions:

~~~java
if (quantity > available()) {
    throw new InsufficientStock();
}
~~~

Or return a result type:

~~~java
public sealed interface ReserveResult {
    record Reserved(ReservationId id) implements ReserveResult {}
    record Rejected(ReservationFailure reason) implements ReserveResult {}
}
~~~

Choosing exceptions or Result types depends on application conventions and semantics. What matters is:

- Business rejections are not confused with infrastructure errors.
- Callers know whether the behavior succeeded or was rejected.
- State is not partially mutated outside the contract.
- Stack traces or internal details are not returned in APIs.
- Important errors carry stable codes for clients and operations to handle.

A postcondition of the rejected branch can be that state remains unchanged. If an operation performs intermediate steps before failing, transactions or workflow design are required to uphold that commitment.

## 11. Contracts between Application Service and Repository

A Repository also has a contract, not just a data-access API.

For example:

`findById(id)`:

- If found, returns the Aggregate matching the identity.
- If absent, returns empty or an agreed error.
- Never returns an Aggregate belonging to a different identity.

`save(aggregate)`:

- Persists the Aggregate's state by identity.
- Respects optimistic versioning if present.
- Changes commit within the use case's transaction.
- On conflict, throws/returns a clear concurrency error.
- Does not silently overwrite newer state.

A crucial contract detail is that `save()` semantics should not be mistaken for committed data if an ORM has only flushed. The Application layer must know when the transaction completes before announcing results or publishing events.

### Repository contract tests

If multiple implementations exist—such as an in-memory repository and a SQL repository—contract tests can verify both obey the same semantics:

- Saving then loading returns an equivalent Aggregate.
- Missing IDs return the expected empty/error result.
- Version conflicts do not overwrite data.
- Queries do not leak other Aggregates.
- Transaction rollbacks leave no failed changes behind.

Contract tests enable swapping persistence implementations without altering the behavior expected by the application.

## 12. Contracts at API boundaries

API requests can be validated before constructing a Command:

- Required fields are present.
- String lengths are valid.
- Data types are correct.
- Quantities are positive.
- Headers and versions match expected formats.

However, API validation is not the final domain contract. Clients can bypass validation, requests can arrive from message consumers or batch jobs, and state may change after the request is validated.

An appropriate flow:

    HTTP DTO
       |
       v
    Structural validation
       |
       v
    Command
       |
       v
    Application authorization
       |
       v
    Aggregate precondition + invariant
       |
       v
    Persistence constraint / concurrency
       |
       v
    Application result
       |
       v
    HTTP response

Each layer enforces a distinct kind of contract. Do not duplicate the same rule everywhere without reason, but authoritative conditions must be enforced where they can actually be controlled.

## 13. Postconditions with transactions and side effects

Postconditions must distinguish in-memory outcomes from committed outcomes.

For example, the application calls:

    order.confirm();
    orders.save(order);

After `save()` returns, the transaction may not have committed yet. If the commit fails, the use case cannot claim success.

For side effects outside the database, such as sending emails or publishing messages, postconditions must also clarify timing:

- The domain method records an event.
- The transaction saves the Aggregate and an outbox record.
- The database commit succeeds.
- A publisher dispatches the event.
- A consumer processes the event.

A use case can guarantee "a notification request was durably recorded" after commit, but it cannot guarantee an email has arrived in the recipient's inbox simply because an outbox record was committed.

Specify the exact commitment level of each step. This is especially important for payments, shipping, notifications, and multi-context workflows.

## 14. Invariants and concurrency

A precondition can hold when reading state yet no longer hold when writing.

For example, `Inventory` has 5 available units. Two requests both read 5 and each wants to reserve 4. If both validate in memory and then write, total reserved stock could exceed available stock.

Therefore, invariants must be protected at commit time via an appropriate mechanism:

- Optimistic locking with version numbers.
- Pessimistic locking on the protected resource.
- Atomic conditional updates.
- Unique/check constraints.
- Serializing commands by identity.
- Appropriate transaction isolation levels.

Example of a conditional update:

~~~sql
UPDATE inventory
SET reserved = reserved + :quantity,
    version = version + 1
WHERE product_id = :productId
  AND warehouse_id = :warehouseId
  AND on_hand - reserved >= :quantity
  AND version = :expectedVersion;
~~~

If the updated row count is 0, either the condition no longer holds or the version has changed. The Application layer must reload fresh state and decide again, or return a conflict.

Do not check preconditions only in Java and assume the database will maintain invariants under concurrent requests.

## 15. Invariants across multiple Aggregates and Bounded Contexts

An invariant confined to a single Aggregate can be enforced by root behaviors and a local transaction. However, some rules span multiple Aggregates or contexts.

For example:

- A customer may have at most 3 active reservations.
- Total spending in a billing period must not exceed the credit limit.
- A coupon code can be redeemed at most N times.
- An airline seat cannot be sold to two bookings.

Identify where the decision is owned and how contention is controlled. You may use a dedicated quota/reservation Aggregate, atomic counters, unique constraints, or suitable transactions.

When rules span multiple bounded contexts, do not assume a distributed transaction will enforce a global invariant instantaneously. Reservations, workflows, sagas, and intermediate states may be needed.

The contract of a distributed use case should state clearly:

- When a request is accepted.
- When an outcome is merely pending.
- Which conditions mark completion.
- If a step fails, what compensation applies.
- When users must retry or intervene manually.

## 16. Contracts verifiable by automated tests

A contract is useful only when there is a way to verify it still holds after code changes.

Test layers may include:

| Test type | Goal | Example |
|---|---|---|
| Value Object unit test | Verify intrinsic invariants | Quantity rejects negative numbers |
| Aggregate unit test | Verify preconditions/postconditions/invariants | Order cannot confirm with no lines |
| Property-based test | Verify rules across wide inputs | Total reserved never exceeds onHand |
| State transition test | Verify state-dependent behavior | Delivered order cannot be cancelled |
| Repository contract test | Verify persistence semantics | Optimistic conflict does not overwrite |
| Integration test | Verify transactions and DB constraints | Two competing requests cannot exceed quota |
| API contract test | Verify input/output contract | Invalid requests return stable errors |

### Unit tests for Inventory

~~~java
class InventoryTest {
    @Test
    void reserveReducesAvailableAndIncreasesReserved() {
        Inventory inventory = new Inventory(
                new ProductId("P-1"),
                new WarehouseId("W-1"),
                10,
                2
        );

        inventory.reserve(3);

        assertEquals(5, inventory.available());
    }

    @Test
    void cannotReserveMoreThanAvailable() {
        Inventory inventory = new Inventory(
                new ProductId("P-1"),
                new WarehouseId("W-1"),
                10,
                8
        );

        assertThrows(
                InsufficientStock.class,
                () -> inventory.reserve(3)
        );

        assertEquals(2, inventory.available());
    }
}
~~~

The second test verifies both the rejection outcome and the failure postcondition: `available` remains 2 after `reserve` is rejected.

### Verifying invariants after every behavior

You can create a helper in tests:

~~~java
private void assertInventoryInvariant(Inventory inventory) {
    assertTrue(inventory.onHand() >= 0);
    assertTrue(inventory.reserved() >= 0);
    assertTrue(inventory.reserved() <= inventory.onHand());
    assertEquals(
            inventory.onHand() - inventory.reserved(),
            inventory.available()
    );
}
~~~

Expose appropriate read-only accessors if needed. Never open setters just so tests can mutate state arbitrarily.

## 17. Property-based testing for invariants

Unit tests typically check a few concrete examples. Property-based testing generates many inputs to verify a general property.

Example properties:

- For all `onHand >= 0` and `0 <= reserved <= onHand`, `available()` always equals `onHand - reserved`.
- For all `quantity > available`, `reserve(quantity)` is rejected and state remains unchanged.
- For all valid `quantity`, after `reserve`, `reserved' <= onHand`.
- After `reserve` followed by `release` of the same `quantity`, state returns to its initial values if no intervening operations occurred.

Libraries such as jqwik or QuickTheories can be used in Java. The idea does not depend on any specific library.

Property tests are helpful when:

- There are many numerical boundaries.
- Many sequences of behaviors can occur.
- Invariants involve multiple fields.
- You want to uncover input combinations that manual examples miss.

Do not simply write properties that mirror the implementation. Express properties from business rules and verify them independently.

## 18. Model-based testing for state machines

For Aggregates with many states, you can model the set of valid and invalid behaviors.

Example for `Order`:

| Current state | Command | Outcome |
|---|---|---|
| Draft | Confirm | Confirmed if lines exist |
| Draft | Ship | Rejected |
| Confirmed | Ship | Shipped if fulfillment ready |
| Shipped | Deliver | Delivered with proof |
| Delivered | Cancel | Rejected |
| Cancelled | Confirm | Rejected |

Model-based tests can generate sequences of commands and compare actual state against the expected model. This uncovers bugs that surface only after a long chain of actions.

A single `deliveredOrderCannotBeCancelled` test is insufficient if another transition path could push the order into an invalid state beforehand.

## 19. Contract tests and testing across multiple adapters

When an application has multiple adapters—such as a REST API, a message consumer, and a batch importer—all of them must uphold the same application/domain contract.

A command can arrive from multiple sources:

    REST API --------\
    Message Consumer --+--> Application Command --> Domain
    Batch Import -----/

Do not check preconditions only in controllers. Handlers and Aggregates must protect business conditions regardless of the invocation source.

Contract tests can verify:

- Adapters map data accurately into commands.
- Actor/context information is propagated accurately.
- Business rejections are not turned into successes.
- Retries do not create duplicate side effects.
- Version conflicts are returned properly.
- Postconditions hold after commit.

## 20. Do not use `assert` as the sole business protection mechanism

In Java, `assert` can be disabled at runtime if the JVM does not enable assertions. Therefore, never use it to guard inputs or critical invariants in production.

For example:

    assert quantity > 0;

If assertions are disabled, this condition provides zero protection.

Use explicit validation:

    if (quantity <= 0) {
        throw new InvalidQuantity(quantity);
    }

Assertions remain useful for internal assumptions or development-time checks, but business contracts must be enforced via always-active logic, Value Objects, Aggregates, and appropriate database constraints.

## 21. Avoid contracts that are too weak or too tight

A contract that is too weak fails to protect rules. A contract that is too tight can block valid future changes.

### Too weak

- Allowing setters to change status arbitrarily.
- Validating data only in the UI.
- Not checking concurrency.
- Not defining state after a failed command.
- Having no tests for invariants.

### Too tight

- Adding preconditions for non-domain implementation details.
- Forcing callers to supply fields the system can safely determine.
- Hardcoding enums or states in ways that make legitimate extension difficult.
- Embedding database or framework assumptions into domain contracts.
- Enforcing method call orderings that have no business meaning.

A contract should protect what matters to the domain while permitting implementation changes as long as observable behavior remains correct.

## 22. Contracts and compatibility as the model evolves

When modifying an Aggregate or API, determine whether the old contract still holds.

For example, a new version of `Order` adds an `ON_HOLD` state. This may affect:

- Which commands are permitted in the new state.
- Queries and response DTOs.
- Event consumers.
- Reports.
- Workflows.
- State transition tests.

A change might keep the precondition for `confirm()` unchanged while altering its postcondition or frame condition. Assess whether that constitutes a breaking change for callers or consumers.

Techniques supporting evolution:

- Characterization tests capturing current behavior prior to refactoring.
- Contract tests for APIs and integration events.
- Event/schema versioning.
- Controlled migrations.
- Feature flags when transitioning behavior.
- Deprecation periods for external contracts.

Do not change the meaning of a postcondition without updating callers and related integration contracts.

## 23. Logging and observing contract violations

Some violations must be rejected immediately; some historical data anomalies must be recorded for investigation.

For example:

- Negative quantity: reject the command.
- Order not eligible for cancellation: return a business rejection.
- Optimistic version conflict: return conflict for controlled reload or retry.
- Violated database constraint: log technical details and map the error appropriately.
- Legacy data violating new invariants: quarantine or run migration/reconciliation.

Do not log entire sensitive payloads. Logs should include Aggregate ID, command type, correlation ID, version, and reason code where appropriate.

Useful metrics:

- Count of rejected business preconditions by reason code.
- Count of optimistic conflicts.
- Count of invariant violations from persisted data.
- Count of quarantined messages.
- Count of failed retries.
- Count of contract errors by API version.

These metrics reveal where contracts are frequently violated due to UI issues, integrations, or misaligned business workflows.

## 24. Process for designing a behavior's contract

When adding or modifying behavior in a domain model, follow these steps:

1. **Describe intent:** what business behavior needs to be supported?
2. **Identify initial states:** what state is the object/Aggregate in beforehand?
3. **List preconditions:** what must be true before execution?
4. **Determine authority:** which layer or context can verify each condition?
5. **List invariants:** what state must always remain valid?
6. **Describe postconditions:** what is guaranteed upon success?
7. **Describe failure contracts:** when rejected, what happens to state and side effects?
8. **Describe frame conditions:** what data must not change?
9. **Identify concurrency:** which conditions must be checked atomically at write time?
10. **Write executable tests:** appropriate unit, property, state transition, repository, and integration tests.
11. **Audit callers:** do all adapters and use cases still satisfy the contract?
12. **Track evolution:** which changes are breaking and require migration or versioning?

## 25. Precondition, postcondition, and invariant checklist

Before finalizing a behavior, verify:

- Are preconditions written clearly in the domain language?
- Is each condition checked at the authoritative layer?
- Does the Aggregate protect critical preconditions itself?
- Are invariants protected along every state-mutation path?
- Do Value Objects prevent creating invalid values?
- Do postconditions describe concrete outcomes upon success?
- Does the failure contract define resulting state and side effects?
- Do frame conditions clarify which data must remain unchanged?
- Are state transitions controlled via behaviors rather than setters?
- Do database constraints protect necessary uniqueness and concurrency?
- Are there race conditions between checking and writing?
- Does the Repository contract have clear semantics for `save`, commit, and versioning?
- Do all API and message adapters obey the same application contract?
- Are there unit tests for preconditions, postconditions, and invariants?
- Are there property-based or model-based tests when rules are complex enough?
- Has compatibility been checked when altering contracts?
- Do violations have appropriate reason codes, logs, and metrics?

## 26. Conclusion

Preconditions, postconditions, and invariants are how a behavior's contract is expressed. Preconditions define the requirements to start; postconditions describe outcomes guaranteed upon success; invariants define state that must always remain valid. When scoped properly across Value Objects, Entities, Aggregates, the Application Layer, and persistence, they clarify responsibilities and prevent invalid state from entering the system.

In DDD, the Aggregate Root must protect Aggregate invariants; the Application Layer orchestrates use-case conditions; Repositories and databases support consistency on save; automated tests verify commitments across scenarios. In systems with concurrency or multiple Bounded Contexts, contracts must be enforced at write time and asynchronous outcomes must be defined clearly.

A good contract is tight enough to safeguard business rules yet clear enough for the team to change implementations without altering promised behavior. When conditions become executable contracts and meaningful tests, the design becomes easier to evolve while preserving the correctness of the domain model.
