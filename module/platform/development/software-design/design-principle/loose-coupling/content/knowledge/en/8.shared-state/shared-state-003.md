# Restricting Write Access and Establishing a State Owner

Shared state arises when multiple components need to read or modify the same data to coordinate. Sharing data can be necessary, but if multiple components have write access and apply their own rules, state easily becomes inconsistent. A change in one place can break assumptions elsewhere, and root-cause analysis becomes difficult because it is unclear which component is ultimately responsible.

Loosely coupled design requires identifying a **state owner** and limiting which components are permitted to change that state. Other consumers can read through an appropriate contract or send change requests to the owner. As a result, business rules and invariants are enforced at a clear boundary, while collaborating components do not need to know how data is stored or updated internally.

After this lesson, learners will be able to recognize the risks of shared mutable state, identify a data owner, distinguish read access from write access, design update flows through commands/APIs, and test ownership and consistency at boundaries.

## 1. Shared State and the Risk of Multiple Writers

**Shared state** is data accessed by multiple components in order to coordinate. Examples include inventory quantities, account balances, order statuses, customer information, or shared configuration.

A key distinction is the difference between read access and write access:

- Multiple components reading the same state can be a reasonable choice if the data is published through a stable contract with clear consistency rules.
- Multiple components writing to the same state without a clear owner and coordination rules creates hard-to-control *shared mutable state*.

For example, `CheckoutService`, `ReturnsService`, and `WarehouseJob` all have permission to update quantities directly in the inventory table. Each component may deduct or add stock in its own way. If one component forgets to check available quantity or fails to record an adjustment history, inventory state can become wrong even though the remaining components work properly.

The problem is not only concurrent access. Even when updates do not happen at the same time, multiple writers can still apply inconsistent rules, overwrite results, or produce data that does not accurately reflect the business domain.

## 2. Identifying a State Owner

The state owner is the component ultimately responsible for:

- The business meaning of the data and the invariants that must be maintained.
- Which valid operations can change the state.
- Validation, authorization, and update conflict resolution rules.
- How data is persisted, audited, and recovered.
- The contract consumers use to read or request changes to the data.

The owner is usually a module or service representing a business capability. For instance, `InventoryService` owns stock quantities and reservation rules; `CheckoutService` owns the checkout workflow; `ReturnsService` orchestrates the returns workflow without directly editing the inventory table.

A data-owning component does not have to be a separate microservice. In a monolithic application, a module or aggregate can own the state. Ownership boundaries must be clear in source code, access permissions, and contracts; splitting into separate processes is purely a deployment decision.

## 3. Distinguishing Read Access from Write Access

Not every consumer needs permission to modify data. Grant permissions according to purpose:

| Role | Appropriate Access | Example |
|---|---|---|
| Owning component | Read and write according to business rules | `InventoryService` reserves and releases stock |
| Business consumer | Send change requests via command/API | `CheckoutService` requests a stock reservation |
| Query consumer | Read published data | Warehouse screen reads available quantity |
| Reporting or analytics | Read projections or published data | Dashboard reads inventory events or a read model |
| Operational process | Controlled operations via authorized tools and workflows | Stocktaking job submits an adjustment request with a reason |

A consumer may need to know the current quantity without needing permission to update it. A stocktaking job may need to change inventory, but that change should go through an `adjustStock` operation that verifies authorization, requires a reason, and records an audit trail instead of allowing direct field writes.

Read access also needs to consider data consistency and freshness. A read model may lag behind the source data; the contract must clarify if consumers need to know update timestamps or guaranteed consistency levels.

## 4. Example: Multiple Components Writing Inventory

An error-prone implementation allows every service to edit quantities directly:

```java
class CheckoutService {
    private final StockRepository stock;

    CheckoutService(StockRepository stock) {
        this.stock = stock;
    }

    void checkout(String sku, int quantity) {
        int available = stock.getQuantity(sku);
        if (available < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        stock.setQuantity(sku, available - quantity);
    }
}

class ReturnsService {
    private final StockRepository stock;

    ReturnsService(StockRepository stock) {
        this.stock = stock;
    }

    void returnItem(String sku, int quantity) {
        int available = stock.getQuantity(sku);
        stock.setQuantity(sku, available + quantity);
    }
}
```

Both services share a way of updating the data. `CheckoutService` checks quantity before writing, whereas `ReturnsService` does not check whether the returned quantity is valid. Both must know how to read and write inventory. When adding a new rule—such as returned items needing quality inspection first—every writer must be located and updated.

Furthermore, the read-then-write pair can lose updates when two requests run concurrently. Two checkouts both read quantity 5, each reserves 4, and both write quantity 1. The system has confirmed 8 items in total even though only 5 existed initially.

## 5. Moving Write Authority Back to the Owning Component

Consumers should send a request with clear business intent. The owner is responsible for validating, protecting invariants, and performing atomic updates:

```java
record ReservationRequest(String sku, int quantity) {}
record ReservationResult(boolean accepted, int remaining) {}

interface InventoryPort {
    ReservationResult reserve(ReservationRequest request);
    void release(String reservationId);
}

class CheckoutService {
    private final InventoryPort inventory;

    CheckoutService(InventoryPort inventory) {
        this.inventory = inventory;
    }

    ReservationResult reserveForCheckout(String sku, int quantity) {
        return inventory.reserve(new ReservationRequest(sku, quantity));
    }
}
```

`CheckoutService` does not need to read the quantity and write a new value itself. It requests a reservation and handles the result according to the contract. `InventoryPort` is the collaboration port; the implementation behind the port owns storage and update rules.

The owner can implement atomic updates in the database using conditional statements, transactions, or appropriate locks. Illustrative SQL example:

```sql
UPDATE stock
SET available_quantity = available_quantity - :quantity
WHERE sku = :sku
  AND :quantity > 0
  AND available_quantity >= :quantity;
```

If the number of updated rows is 1, the reservation succeeded; if it is 0, either the SKU does not exist or the quantity is insufficient under the condition. In a real implementation, determine separately how to distinguish those two cases if the business contract requires it. What matters is that checking and updating execute as a single atomic operation where the data is owned.

## 6. Restricting Write Access at the Database Level

Application contracts guide how modules collaborate, and data-layer permissions should also reflect ownership.

Several measures can be applied:

- Grant `INSERT`, `UPDATE`, or `DELETE` privileges only to the database account of the component owning the table.
- Give consumers read-only access on published views or read replicas.
- Use separate schemas or separate databases when stronger ownership boundaries are needed.
- Perform updates via stored procedures or validated data APIs where operationally appropriate.
- Separate database accounts per service instead of using a single account with broad write access for all processes.

Not every system needs a separate database per service. If multiple modules still share one database, identify which module owns which tables or schemas, restrict write permissions, and manage cross-module queries through explicit contracts. A shared account with write privileges on every table undermines boundaries even when source code is modularized.

## 7. Dependency Inversion and Dependency Injection Around Ownership

**Dependency Inversion** lets a consumer depend on an abstraction describing the capability it needs. `CheckoutService` depends on `InventoryPort`, not on `StockRepository`, ORM entities, or a specific database. The abstraction expresses business operations such as `reserve` and `release`.

**Dependency Injection** supplies the port implementation to the consumer, typically via constructor. In production, the application passes an adapter using the database or calling a remote inventory service; in unit tests, a fake can be passed to test the checkout flow.

These techniques clarify collaboration relationships, but they do not automatically protect write authority. The `InventoryPort` implementation must still enforce authorization, transactions, invariants, and atomicity. Avoid exposing `StockRepository` in the public contract and expecting consumers to manage updates themselves.

## 8. When Can Multiple Writers Be Permitted?

The single-write-owner principle does not mean a system may only have one physical process writing data. A component can run multiple instances to scale load; those instances still enforce the same ownership contract and use synchronization or transactions to protect data.

Some cases require multiple sources requesting changes:

- Multiple sales channels simultaneously requesting stock reservations.
- Payment systems sending confirmation or refund results.
- Stocktaking processes requesting inventory adjustments.
- Event consumers needing to update their own read models.

These sources can send commands to the same owner. If data is partitioned or multiple services genuinely own independent portions, clearly define ownership scopes and coordination rules. Avoid letting multiple components write to the same invariant without a conflict-resolution mechanism.

With distributed data, a single ACID transaction across multiple services is not always feasible. Sagas, event-driven workflows, idempotency, and compensating actions may be required. In those cases, the contract must describe intermediate states, asynchronous outcomes, and duplicate-request handling.

## 9. Reading Data via Queries and Read Models

A data-owning component can expose query APIs or publish events so consumers can build their own read models. This lets consumers read according to their needs without querying internal tables directly.

For example, `InventoryService` emits a `StockLevelChanged` event with SKU, available quantity, and change timestamp. A dashboard can update a read-oriented projection. That projection is a query-serving replica, not the place that decides how much stock can be reserved.

If a read model updates asynchronously, consumers must know the data can lag. Flows that need to make reservation decisions must send a command to the owner to confirm current state, rather than relying on a potentially stale projection to deduct stock themselves.

## 10. Concurrency Control and Repeated Updates

Restricting writers centralizes rules, yet contention among valid requests must still be handled. The owner should specify:

- **Atomicity:** are condition checks and state updates performed as a single unit?
- **Concurrency control:** are optimistic locking, pessimistic locking, atomic updates, or partitioning used?
- **Idempotency:** if a consumer resends a command due to a timeout, is the operation executed twice?
- **Ordering:** must commands be processed in order for an aggregate or data key?
- **Conflicts:** how do consumers receive errors, rejection outcomes, or retryable statuses?

For instance, a reservation request should include a `reservationId` or idempotency key. If the consumer resends the same request, the owner can return the previous outcome instead of deducting stock a second time. This is especially important when network communication can lose responses even after the operation succeeded.

## 11. Process for Establishing and Enforcing Ownership

When you discover multiple components writing to the same state, follow this sequence:

1. **Identify the state and invariants.** Document which data needs protection, which conditions must always hold, and which operations change it.
2. **List all writers.** Find every service, module, job, script, endpoint, and database account that currently has write access.
3. **Choose the business owner.** Identify the component responsible for maintaining invariants and resolving conflicts.
4. **Design the command/API.** Expose business operations with clear inputs, outputs, errors, and retry semantics.
5. **Migrate consumers to the contract.** Replace direct writes with commands; provide queries or read models for read needs.
6. **Enforce technical write restrictions.** Adjust database grants, schemas, credentials, and deployment paths so only the owner has necessary write privileges.
7. **Protect consistency.** Use transactions, atomic updates, optimistic locking, idempotency, or appropriate distributed workflows.
8. **Monitor and remove old write paths.** Observe logs/audits, confirm no unexpected writers remain, and revoke legacy permissions.

Migration should be phased if multiple consumers depend on legacy write paths. During transition, log and alert on legacy writes, then migrate consumers one by one before revoking permissions. Do not revoke privileges without verifying valid operational flows.

## 12. Testing State Ownership Boundaries

Tests must verify who is permitted to change state, whether invariants hold, and whether consumers use the contract properly.

1. **Owner unit tests:** verify valid commands, invalid commands, and post-update invariants.
2. **Consumer tests with a fake port:** verify `CheckoutService` sends proper reservation requests and reacts correctly to success, rejection, or transient failure.
3. **Concurrency integration tests:** run multiple concurrent requests to verify no over-reservation or lost updates occur.
4. **Idempotency tests:** resend the same command repeatedly and verify state does not change twice.
5. **Database permission tests:** verify a consumer's account cannot write to tables owned by another module.
6. **Event/read model tests:** verify events are published after valid updates and read models handle duplicate or delayed events according to contract.

Unit tests alone cannot prove database grants or real transactions are configured correctly. Those guarantees require integration tests or verification against the corresponding deployment environment.

## 13. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Multiple services directly updating the same table | Rules are scattered, hard to assign accountability | Select an owner and route writes through commands/APIs |
| Using one database account with write access to every schema | Source code boundaries are unprotected at the data tier | Separate credentials and restrict grants |
| Consumer reads a read replica and decides writes itself | Data may be stale and cause wrong decisions | Send commands to the owner to confirm state |
| Using events as arbitrary write commands | Consumers can alter core state independently | Expose explicit commands and let the owner process them |
| Validating only in the consumer before writing | Checks can be bypassed or fail under contention | Perform checks and updates atomically at the owner |
| Injecting repositories directly into every service | Multiple modules gain write access and persistence knowledge | Inject business ports provided by the owner |

## 14. Self-Assessment Checklist

- Does the shared state have a clear business owner?
- Have all components and accounts with write permissions been identified?
- Do consumers have read-only access when they do not need to modify data?
- Do all changes go through commands/APIs controlled by the owner?
- Does the contract describe errors, retries, idempotency, and required consistency?
- Are updates atomic and safe under multiple concurrent requests?
- Do database permissions reflect ownership boundaries?
- Are read models treated as read replicas rather than write decision sources?
- Are there tests for write permissions, invariants, concurrency, and events?

If a component can mutate state without going through the owner, review the contract and access permissions. If multiple writers are genuinely necessary, define the coordination mechanism and the final authority for invariants clearly.

## Conclusion

Restricting write access and establishing a state owner centralizes business rules, protects invariants, and reduces cascading impacts. Multiple components can read or submit change requests, but the owner must control how updates happen, handle contention, and publish the contract. Combining commands/APIs, read models, Dependency Inversion, Dependency Injection, proper database permissions, and boundary testing allows a system to share data while keeping responsibilities clear and maintainable.
