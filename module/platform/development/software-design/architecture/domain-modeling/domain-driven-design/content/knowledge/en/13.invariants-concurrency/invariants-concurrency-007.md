# Retrying After Conflict by Reloading and Re-Evaluating Business Rules

In a Domain-Driven Design system, a concurrency conflict signals that a business decision was made against stale state. When a write operation is rejected because the Aggregate's version has changed, the safe way to handle it is to reload the latest Aggregate and re-evaluate the same business request against the fresh state.

The key lies in the phrase **re-evaluating business rules**. Retrying does not mean taking the old Aggregate and resending the write statement. The old Aggregate holds invalidated assumptions. If the fresh state still satisfies all invariants, the operation can be performed again; if the invariants no longer hold, the retry must conclude with an appropriate business outcome.

This lesson sits within Domain-Driven Design, where the Aggregate is the consistency boundary for rules that must be protected together. Concurrency control detects that state has changed; the domain model itself decides whether the operation remains valid afterward.

## 1. Where Do Concurrency Conflicts Appear?

Consider an inventory management Aggregate.

At version 12, the warehouse has 10 items remaining. Two concurrent requests read the Aggregate together:

    Warehouse version 12
    available = 10

    Request A reads version 12
    Request B reads version 12

A wants to reserve 7 items. B also wants to reserve 7 items.

If both only check the state they read without write control, both see 10 >= 7 and both can write their results. The final stock could end up at 3 while the system promised 7 items to each request. The inventory invariant has been broken.

Optimistic concurrency control solves conflict detection with a version. When A writes successfully, the version increments from 12 to 13. B still holds version 12, so its write requiring "current version must be 12" fails.

    A:
      read v12 -> reserve(7) -> write if version = 12 -> succeeds -> v13

    B:
      read v12 -> reserve(7) -> write if version = 12 -> conflict

The conflict here is not the final business outcome. It only indicates that the state B used to make its decision is no longer current.

## 2. Why Must You Reload Before Retrying?

An Aggregate read at an old version can hold many facts used during the first attempt:

- current quantities;
- lifecycle status;
- consumed limits;
- permissions or conditions applicable at read time;
- choices already made based on old data;
- invariants the Aggregate must protect.

Once another transaction commits, any of those facts may have changed.

If B keeps the object read at version 12, merely changes its version to 13, and writes it back, B is masking the conflict rather than resolving it. If B calls the method again on the same old object, B is still checking invariants against stale state.

A proper retry must create a new decision cycle:

    load latest Aggregate
        ↓
    evaluate command on fresh state
        ↓
    if valid → mutate state
        ↓
    save with new expected version
        ↓
    if conflict again → start a new cycle

Therefore, retrying after an optimistic concurrency conflict is part of the business decision workflow, not merely a persistence-layer loop.

## 3. Inventory Example: The Same Command Can Yield Different Outcomes

Suppose the command is:

    ReserveStock(productId, quantity = 7)

On the first attempt, B sees:

    version = 12
    available = 10

The domain method allows reserving 7 because of the invariant:

    available >= quantity

B decrements stock from 10 to 3. On save, however, B discovers that A wrote first.

B must discard the computation made on the old Aggregate and reload:

    version = 13
    available = 3

Then B re-evaluates the exact same request `ReserveStock(7)`.

This time:

    available = 3
    quantity = 7
    3 >= 7 → false

The correct outcome is a business error ("insufficient stock"), not retrying endlessly until a write succeeds.

If B's command were `ReserveStock(2)`, the outcome differs:

    available = 3
    quantity = 2
    3 >= 2 → true

B can perform the reservation on Aggregate version 13 and save it as version 14.

With the exact same concurrency mechanism, the outcome after retry depends on the new business state. That is why a conflict must never be treated as a technical error to loop over infinitely.

## 4. Invariants Decide Whether the Retry Can Proceed

Concurrency control answers the question:

> "Is the data I read still the version I am allowed to overwrite?"

The domain model answers the question:

> "Given the current state, is this action still valid?"

These two questions must be kept separate.

For example, the inventory Aggregate has these invariants:

| Invariant | Meaning |
|---|---|
| Requested quantity must be greater than 0 | Do not create meaningless reservations |
| Available quantity must not be negative | Do not sell beyond stock on hand |
| Reservations allowed only while SKU is active | Lifecycle status affects behavior |
| Each request has a unique idempotency key | Retries do not create duplicate reservations |
| Reservation does not exceed request's own limits | Protects business rules |

A conflict can occur after another transaction altered any fact relevant to those invariants. Thus, the retry must re-run all necessary domain logic.

Never simply verify the version and "replay" a delta computed from stale state.

## 5. Where Should the Aggregate Model Place Rules?

The Aggregate Root should be the place controlling changes capable of breaking invariants inside its boundary.

Java example:

    public final class InventoryItem {
        private final InventoryItemId id;
        private int availableQuantity;

        public InventoryItem(
                InventoryItemId id,
                int availableQuantity
        ) {
            if (availableQuantity < 0) {
                throw new IllegalArgumentException(
                        "availableQuantity must be >= 0"
                );
            }

            this.id = id;
            this.availableQuantity = availableQuantity;
        }

        public void reserve(int quantity) {
            if (quantity <= 0) {
                throw new InvalidReservationQuantity();
            }

            if (availableQuantity < quantity) {
                throw new InsufficientStock(
                        id,
                        quantity,
                        availableQuantity
                );
            }

            availableQuantity -= quantity;
        }

        public int availableQuantity() {
            return availableQuantity;
        }
    }

The `reserve` method does not accept a "new availableQuantity" from the application service. It receives the business intent to reserve a quantity and checks invariants against the Aggregate's current state.

This matters greatly during retries. After reloading the Aggregate, the application service invokes the same domain behavior:

    inventory.reserve(command.quantity());

The second evaluation therefore uses fresh data.

If the application service instead computed:

    newAvailable = oldAvailable - quantity

and passed that value to the repository, retry logic easily remains tied to stale state. The Aggregate's boundary also weakens because business rules leak outside.

## 6. Version Is Proof of the State on Which a Decision Relied

The repository can represent the version as part of the Aggregate snapshot:

    public record InventorySnapshot(
            InventoryItemId id,
            int availableQuantity,
            long version
    ) {}

When saving, the repository must require the expected version:

    public interface InventoryItemRepository {

        InventoryItem load(InventoryItemId id);

        void save(
                InventoryItem inventory,
                long expectedVersion
        );
    }

At the persistence layer, the update operation means:

    UPDATE inventory
    SET available_quantity = ?,
        version = version + 1
    WHERE id = ?
      AND version = ?

If the updated row count is 0, the expected version no longer matches. The repository translates this situation into an explicit technical error, such as `OptimisticConcurrencyConflict`.

Version is not a business rule like "do not oversell stock." It is proof enabling persistence to verify whether the state used to make a decision changed before writing.

## 7. Complete Retry Flow

An application service can coordinate the cycle as follows:

    public ReservationResult reserve(
            ReserveStock command
    ) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            InventoryItem inventory =
                    repository.load(command.productId());

            try {
                inventory.reserve(command.quantity());

                repository.save(
                        inventory,
                        inventory.version()
                );

                return ReservationResult.success(
                        command.productId(),
                        command.quantity()
                );
            } catch (OptimisticConcurrencyConflict conflict) {
                if (attempt == 3) {
                    throw new ConcurrentModification(
                            command.productId()
                    );
                }
            }
        }

        throw new IllegalStateException(
                "unreachable"
        );
    }

The crucial point in the loop is where `load` sits. Each iteration must load a fresh Aggregate.

The actual flow is:

    attempt 1
      load v12
      evaluate command
      save expected v12
      conflict

    attempt 2
      load v13
      evaluate command again
      save expected v13
      success
      or business rule rejects

If attempt 2 hits `InsufficientStock`, that exception must not be treated as `OptimisticConcurrencyConflict`. It is a domain logic result and must be translated into the appropriate business outcome.

## 8. Do Not Catch Every Exception to Retry

Retrying makes sense only when the cause of failure could change after reloading state.

| Failure type | Retry via Aggregate reload loop? | Reason |
|---|---|---|
| Optimistic concurrency conflict | Yes | State changed; needs re-evaluation |
| Aggregate does not exist | No | No state to evaluate |
| Invariant violation | No | Current state already rejected the command |
| Invalid command | No | Retrying will not make invalid input valid |
| Authorization failure | Usually no | Permissions do not change just by re-writing |
| Database connection timeout | Not the same kind of retry | This is a transient infrastructure failure |
| Deadlock | May have separate retry | Requires technical policy and a new transaction |
| Duplicate idempotency key | Do not apply extra effects | Must return recorded outcome or follow policy |
| Data validation error | No | Input must be corrected |

Multiple retry layers can exist, yet they must not be mixed into one single loop.

For example, a database timeout may need a transaction retry at the infrastructure layer. An optimistic conflict needs reloading the Aggregate and re-running domain behavior. Both situations share the word "retry," yet serve different purposes.

## 9. Conflict Retries Must Create a New Transaction

Once a transaction detects an optimistic conflict, the old transaction is no longer suitable for continuing work.

A retry loop should give each attempt its own transaction boundary:

    transaction 1
        load
        domain decision
        conditional write
        conflict
        rollback/end

    transaction 2
        fresh load
        domain decision
        conditional write
        commit

Doing so ensures the retry sees fresh state and does not hold stale snapshots, sessions, or transactions open longer than necessary.

If an ORM framework manages a persistence context, take special care with entities that have become stale. "Refreshing" an object can have varying semantics across frameworks; a cleaner design usually ends the current unit of work, starts a new unit of work, and reloads the Aggregate.

## 10. Do Not Blindly Merge Using the Old Aggregate

A dangerous handling pattern is:

    oldAggregate = load(v12)
    oldAggregate.reserve(7)

    conflict

    latest = load(v13)

    latest.setAvailableQuantity(
        oldAggregate.getAvailableQuantity()
    )

This approach treats state calculated on v12 as a patch to slap directly onto v13. It can erase valid modifications made by another transaction.

The right approach preserves **business intent** and discards **calculations made on stale state**:

    command = ReserveStock(productId, 7)

    oldAggregate = load(v12)
    oldAggregate.reserve(7)
    conflict

    latest = load(v13)
    latest.reserve(7)

The command is the intent. The Aggregate is the state against which intent is evaluated. After a conflict, the state must be refreshed before re-evaluating.

## 11. Distinguishing Command from Delta

This distinction makes retry design clearer.

A command describes what a user or process wants to do:

    ReserveStock(productId, quantity = 7)

A delta describes a computed result on a specific state:

    availableQuantity: 10 -> 3

The delta depends on version 12. Once state moves to version 13, that delta may no longer be valid.

Therefore, the application service should keep the command or an immutable use-case request across retries, while instantiating a fresh Aggregate on each attempt.

You can picture it as:

    Command
       |
       v
    Aggregate v12
       |
       v
    Domain decision
       |
       v
    Conflict
       |
       +---- discard v12 state results
       |
       v
    Aggregate v13
       |
       v
    Domain decision again

Retrying this way preserves the caller's intent without preserving stale state assumptions.

## 12. Be Careful with Time-Dependent Decisions

Re-evaluating does not always mean executing identical lines blindly. If a domain decision depends on time, time must be determined according to the command's exact semantics.

Example:

    ReserveStock(
        productId,
        quantity,
        expiresAt
    )

If the command specifies a fixed expiration timestamp, retries should continue using the business-determined `expiresAt`.

Conversely, if a rule states "reservations are allowed only during current opening hours," re-evaluation must check the current time via the domain/application clock. A retry a few seconds later could yield a different outcome.

To keep code testable, avoid calling the system clock directly inside the Aggregate. Pass a `Clock` or a timestamp resolved at the application boundary, depending on domain semantics.

## 13. Be Careful with External Side Effects

Retrying an Aggregate is straightforward when state changes remain scoped within the Aggregate's transaction. Things become harder if a command both mutates an Aggregate and calls external systems.

Example:

    reserve inventory
    charge payment
    publish message

If a conflict occurs after an external side effect, re-running the entire command can cause a duplicate charge or duplicate request.

Therefore, separate two concerns:

1. Retrying Aggregate evaluation and persistence.
2. Retrying external side effects.

Side effects require suitable mechanisms such as idempotency keys, outbox, or workflows/process managers depending on the problem. Never assume an HTTP call or payment request is naturally safe to call again.

If a payment was accepted yet the response was lost, resending the request can create a second transaction unless the receiver recognizes the earlier request. That is an idempotency problem, distinct from Aggregate optimistic concurrency.

## 14. Domain Events Must Originate from Valid Committed Outcomes

Suppose an Aggregate emits an event:

    StockReserved

When `reserve` is first called on Aggregate v12, the domain may produce the event in memory. If saving encounters a concurrency conflict, that event must never be published as though the reservation succeeded.

The safe flow is:

    load v12
       ↓
    reserve(7)
       ↓
    produce event in unit of work
       ↓
    save -> conflict
       ↓
    discard unit of work and uncommitted event
       ↓
    load v13
       ↓
    reserve(7)
       ↓
    save -> succeeds
       ↓
    commit event of the successful attempt

If using an outbox, the outbox record must also belong to the same transaction as the Aggregate update. An event should enter the outbox only when the corresponding Aggregate write commits successfully.

This prevents events from a failed attempt from leaking to external systems.

## 15. Idempotency Is Still Required

Optimistic concurrency does not automatically resolve duplicate commands.

Suppose a user clicks "Place Order" twice. The two requests express the same business intent yet run in separate transactions. If processed sequentially twice, each execution might appear valid individually.

An idempotency key helps the domain/application distinguish:

    reservationRequestId = R-123

The first request with `R-123` succeeds. A second request with the same `R-123` must not create a second reservation simply because the application service retried or the client resent it.

You can persist a mapping:

    idempotencyKey -> outcome

When a request arrives again:

- if the key already completed, return the stored outcome;
- if the key is currently in flight, apply an appropriate synchronization mechanism;
- if the key has never been seen, begin processing.

Idempotency and optimistic concurrency complement each other:

| Mechanism | What it protects |
|---|---|
| Version / optimistic concurrency | Prevents overwriting state modified by another transaction |
| Domain invariant | Prevents state from entering a business-invalid condition |
| Idempotency key | Prevents processing the same intent multiple times |
| Transaction | Keeps changes within an atomic unit of work |
| Outbox | Keeps integration event emission consistent with commit |

## 16. Limit the Number of Retries

Conflicts can occur continuously on a high-contention Aggregate.

For example, a very popular SKU:

    A -> conflict
    B -> conflict
    C -> conflict
    D -> conflict
    ...

Without a limit, a single request can tie up resources for a long time.

There should usually be an explicit retry budget:

    MAX_ATTEMPTS = 3

Once attempts are exhausted, return a technical outcome such as `ConcurrentModification` or let the application layer decide the appropriate response.

The retry count should not be chosen simply on the assumption that "more is safer." Every retry reloads data, runs domain logic, and hits persistence. Under high contention, excessive retries can amplify contention rather than reduce it.

## 17. Backoff Only Solves Part of the Problem

If multiple requests collide simultaneously, having all of them retry immediately can trigger another wave of contention.

A technical policy can use backoff and jitter between attempts. However, backoff does not replace reloading and re-evaluating.

The sequence must still be:

    conflict
       ↓
    end current transaction
       ↓
    wait per retry policy if needed
       ↓
    load fresh state
       ↓
    evaluate domain command
       ↓
    conditional save

Backoff belongs to infrastructure/application policy. The rule "whether reserving is allowed" still belongs to the domain.

## 18. When Should You NOT Retry?

Not every conflict deserves an automatic retry.

You may choose not to retry or to ask the user to re-confirm if:

- the command depended on a choice the user viewed on the UI and that choice no longer holds;
- new changes altered pricing, limits, or contract terms;
- the action carries irreversible side effects;
- the domain requires the user to make a fresh decision when data changes;
- the Aggregate experiences excessively high contention;
- the command has expired;
- attempts exceed the retry budget.

For example, a user confirms buying an item at 100,000 VND. While the request waits, the price changes to 120,000 VND. Reloading the Aggregate and automatically buying at the new price may be technically valid yet business-wrong. Here retrying must stop and ask for a new decision.

This shows that "re-evaluate" does not mean "always redo it." It can lead to:

    ACCEPT
    REJECT
    REQUIRE_NEW_DECISION
    RETRY

## 19. An Explicit Design for Re-Evaluation Outcomes

Instead of using exceptions for every case, the application layer can model domain outcomes explicitly:

    public sealed interface ReservationDecision
            permits ReservationApproved,
                    ReservationRejected,
                    ReservationRequiresConfirmation {
    }

    public record ReservationApproved(
            int quantity
    ) implements ReservationDecision {
    }

    public record ReservationRejected(
            String reason
    ) implements ReservationDecision {
    }

    public record ReservationRequiresConfirmation(
            String reason
    ) implements ReservationDecision {
    }

After reloading, the Aggregate or domain service can return the appropriate decision.

An optimistic conflict merely sends the application service back to the load step. It does not decide the domain outcome.

## 20. A More Complete Application Service Version

Each attempt's execution can be extracted into a unit of work:

    public ReservationResult reserve(
            ReserveStock command
    ) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return transaction.execute(
                        () -> reserveOnce(command)
                );
            } catch (OptimisticConcurrencyConflict conflict) {
                if (attempt == maxAttempts) {
                    throw new ConcurrentModification(
                            command.productId()
                    );
                }

                retryPolicy.pauseBeforeNextAttempt(attempt);
            }
        }

        throw new IllegalStateException("unreachable");
    }

    private ReservationResult reserveOnce(
            ReserveStock command
    ) {
        InventoryItem inventory =
                repository.load(command.productId());

        inventory.reserve(command.quantity());

        repository.save(
                inventory,
                inventory.version()
        );

        return ReservationResult.success(
                command.productId(),
                command.quantity()
        );
    }

The key design point is that the transaction wraps loading, the domain decision, and the conditional save of a single attempt.

When a conflict occurs, the transaction finishes. The next attempt starts with a fresh repository load.

## 21. Testing the True Nature of Retries

A useful unit test does more than verify that an exception was caught. It must prove that the Aggregate was reloaded and invariants were evaluated against the fresh state.

You can simulate:

    load 1:
        version = 12
        available = 10

    save 1:
        OptimisticConcurrencyConflict

    load 2:
        version = 13
        available = 3

    domain:
        reserve(7)

    result:
        InsufficientStock

This test guards a vital behavior: retries must never use stale state.

Another test verifies the successful retry case:

    load 1:
        version = 12
        available = 10

    save 1:
        conflict

    load 2:
        version = 13
        available = 10

    reserve(7)

    save 2:
        success

    result:
        reservation succeeded

You should also assert that the second save uses the expected version from the second load, not the version from the first load.

## 22. Tests That Catch "Replaying Stale State" Bugs

A bug easily slips through if a test only asserts repository call counts.

Suppose a developer writes:

    load v12
    reserve(7)
    conflict
    load v13
    copy result from v12 into v13
    save v13

A test might still observe "two loads" and "two saves," yet the behavior is wrong.

A strong test must alter the state between the two loads:

    attempt 1: available = 10
    attempt 2: available = 3

Then reserving 7 must fail with `InsufficientStock`.

If the code still succeeds, the test has exposed a retry that replays a stale calculation.

## 23. Aggregate Boundaries Directly Affect Conflicts

The larger an Aggregate, the more unrelated updates can raise conflicts for a single write.

For example, if `Order`, `CustomerProfile`, `PaymentPreferences`, and `ShippingHistory` all sit inside one Aggregate, a small change to `ShippingHistory` increments the version of the whole Aggregate. Another operation updating an `OrderLine` can hit a conflict even though the two business changes do not actually need to be consistent together.

Aggregate design must pinpoint which invariants genuinely need protection together.

Ask:

- Which data must be consistent within the same transaction?
- Which state does this command need to read to make its decision?
- If one part of the state changes, must the decision be recomputed?
- Which changes can be separated into another Aggregate?
- Are conflicts on this Aggregate happening too frequently?

If conflicts are too frequent, do not simply increase the retry count. The issue may lie in the Aggregate boundary.

## 24. Retries and Consistency Across Multiple Aggregates

A transaction may involve multiple Aggregates. Retrying becomes more complex because multiple versions are involved.

Example:

    Order v8
    Inventory v12

An order-placement command needs to update both.

If the system must mutate both in one atomic transaction, the application service must enforce consistency according to the system's transaction design. If one Aggregate conflicts, never commit the remaining part and retry the other separately without a compensating model or suitable workflow.

DDD encourages keeping Aggregates small and protecting invariants inside each Aggregate's boundary. When a business process coordinates multiple Aggregates, use a domain service, application service, process manager, or saga depending on consistency needs.

The core principle remains unchanged: each Aggregate is reloaded before re-evaluating the rules it owns.

## 25. Eventual Consistency Does Not Remove the Need to Re-Evaluate

In distributed systems, a read model may not reflect new state immediately. If a command uses stale data from a read model to decide a critical invariant, retrying solely against that read model is not enough.

An invariant that must be protected has to be verified where authority over that state resides.

Example:

    UI read model:
        available = 10

    command:
        reserve 7

    write-side Aggregate:
        available = 3

If the write-side Aggregate is the authoritative source, only it can decide whether reserving 7 is still valid.

Read models can display data or support decisions, yet should never be treated as the final proof for invariants owned by the write side.

## 26. Observing Retries to Uncover Real Contention

Concurrency conflicts are a useful operational signal.

You can track:

| Metric | Meaning |
|---|---|
| conflict count | How many attempts failed due to version mismatch |
| retry success rate | How many conflicts eventually succeeded on retry |
| retry exhaustion | How many requests exhausted the retry budget |
| conflicts per Aggregate type | Which Aggregates experience high contention |
| attempts per successful command | Average attempts needed per successful command |
| business rejection after conflict | Whether conflicts usually lead to rejection or eventual success |

If an Aggregate regularly requires 3 or 4 attempts, the root issue may lie in load, partitioning, or Aggregate boundaries.

Logs should also record correlation IDs and aggregate IDs while avoiding unnecessary sensitive data. A useful log entry might indicate:

    aggregateType = InventoryItem
    aggregateId = SKU-42
    attempt = 2
    expectedVersion = 13
    outcome = INSUFFICIENT_STOCK_AFTER_CONFLICT

This information helps distinguish "retry failed due to contention" from "retry failed due to business rules."

## 27. Common Mistakes

### Mistake 1: Retrying on the same object

    catch (OptimisticConcurrencyConflict e) {
        repository.save(aggregate, aggregate.version());
    }

The object still contains stale state. This is not re-evaluation.

### Mistake 2: Reloading only the version

    aggregate.setVersion(latestVersion);

Changing the version does not turn the Aggregate's internal state into fresh state.

### Mistake 3: Copying an old delta onto the new Aggregate

A delta calculated from stale state may no longer be valid.

### Mistake 4: Retrying business exceptions

If the Aggregate reports "insufficient stock," retrying immediately will not increase inventory.

### Mistake 5: Infinite retries

Contention can persist and cause the system to generate self-inflicted load.

### Mistake 6: Publishing domain events before commit

An attempt may conflict while its event still leaks externally.

### Mistake 7: Mixing database retries with domain retries

Database timeouts, deadlocks, and optimistic conflicts have distinct causes. They require distinct policies.

### Mistake 8: Ignoring idempotency

Retries can cause the same request to produce side effects multiple times if side effects are not identified by an idempotency key.

### Mistake 9: Overly large Aggregates

High conflict rates can be a symptom of poor boundaries.

### Mistake 10: Automatically accepting new state

Some business operations require the user to re-confirm when prices, permissions, or conditions have changed. Not every command can automatically continue.

## 28. A Memorable Design Formula

A safe retry after an optimistic concurrency conflict can be summarized concisely:

    intent + fresh state + domain rules = new decision

Where:

- **intent** is the original command or business intention;
- **fresh state** is the Aggregate reloaded after the conflict;
- **domain rules** are the domain's invariants and behaviors;
- **new decision** is the fresh outcome: success, rejection, requiring a new decision, or another conflict.

Avoid:

    old state + old decision + new version = retry

The second formula merely alters metadata on a stale decision.

## 29. Implementation Checklist

Before implementing retries after optimistic conflicts, check:

- Does the Aggregate have a version or concurrent modification detection mechanism?
- Does persistence perform a conditional write checking the expected version?
- Are conflicts distinguished from business exceptions?
- After a conflict, does the current transaction terminate?
- Does the new attempt load a fresh Aggregate?
- Is the original command preserved unchanged?
- Does the domain method re-run on the fresh state?
- Are invariants fully re-checked?
- Does the retry save use the new version?
- Is there a retry budget?
- Is there backoff under high contention?
- Are domain events committed only alongside successful state writes?
- Do external side effects have idempotency?
- Is the Aggregate overly large, inflating conflicts?
- Do tests change state between the first and second loads?
- Are metrics tracking conflicts and retries?
- Are there business cases requiring a fresh user decision when state changes?

## 30. Conclusion

Retrying after a concurrency conflict is a fresh decision cycle. The version lets the system detect that a previous decision was made on stale state; the Aggregate and domain behavior decide whether the original intent remains valid on the fresh state.

A sound design keeps three things separate:

    Command
      = what the user wants to do

    Aggregate state
      = where the domain currently stands

    Domain behavior
      = given the current state, is that permitted

When a conflict happens, keep the command, discard calculations from stale state, reload the Aggregate, and re-run domain behavior. If invariants still hold, commit the new version. If invariants no longer hold, return the corresponding business outcome. If changes rendered the decision meaningless, ask for a new decision.

That is how optimistic concurrency becomes an explicit part of the business model rather than a persistence-layer write loop.
