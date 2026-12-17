# Deriving Save, Find, Update, and Delete Contracts from Business Behavior

In software development, storage operations are often referred to in shorthand as CRUD: Create, Read, Update, and Delete. Yet a business requirement rarely says only "insert a row", "read a record", or "delete data". Users want to register an account, place an order, search recent orders, change a delivery address, cancel an order, or close a profile. Each behavior carries rules about permissions, state, uniqueness, integrity, and data lifecycle.

Therefore, the storage contract should be derived from business behavior. We must determine when data is created, who is allowed to find which data, which changes are permitted, what happens on deletion, and how the system responds if a record does not exist or has changed concurrently. Only then should we choose repository methods, SQL statements, APIs, or appropriate storage mechanisms.

In Test-Driven Development (TDD), each rule can be described with test examples before implementation. Unit tests verify domain and service behavior; repository or integration tests verify that the contract is fulfilled accurately on a real storage system.

## Learning Objectives

After this lesson, you will be able to:

- Translate a business behavior into verifiable storage requirements.
- Distinguish create, update, upsert, saving an aggregate, and hard deletion.
- Define search contracts including filter criteria, access permissions, sorting, pagination, and not-found handling.
- Clarify update rules, integrity, versioning, and concurrency conflicts.
- Choose a deletion policy suited to the data lifecycle and retention requirements.
- Design repository interfaces in business language rather than merely copying generic CRUD.
- Write tests upfront for save, find, update, and delete behavior using JUnit.
- Verify both business rules and how the storage adapter enforces the contract.

## 1. Start from Business Behavior, Not Database Tables

Consider the requirement:

> A support agent can cancel an order that has not yet been shipped. After cancellation, the order must have status `CANCELLED` and no longer be processed for delivery.

This requirement contains several decisions that need clarification:

- Which identifier identifies the order?
- Can an agent cancel orders for any customer, or only orders within an authorized scope?
- How is a nonexistent order reported?
- Can a shipped or already cancelled order be cancelled again?
- On cancellation, does the system change status or delete the data entirely?
- Must updating the status and recording history happen atomically?
- If another process just transitioned the order to `SHIPPED`, how must the cancellation request be handled?

These questions shape the storage contract. If you start with an `orders` table and auto-generate `insert`, `select`, `update`, and `delete` methods, you can miss business rules or leave the caller to handle critical cases on its own.

### Breaking a Behavior into Parts

For each behavior, identify:

1. **Actor and permissions:** who is allowed to perform the operation and on which data?
2. **Identity:** which key identifies the record or aggregate?
3. **Preconditions:** what state and data must already exist?
4. **Business rules:** what is allowed or forbidden?
5. **Data changes:** create new, change status, append history, save a version, or delete?
6. **Outcome:** return data, confirm success, not-found error, or conflict?
7. **Consistency:** which changes must succeed together or fail together?

### Mapping from Behavior to Storage Contract

| User behavior | Questions about data | Contract to define |
|---|---|---|
| Register account | Is the email already taken? What status does a new account have? | Create account with unique email; report duplicates per contract |
| View order | Does the order exist and is the user authorized to view it? | Find by ID within access scope; distinguish not-found from unauthorized if policy requires |
| Change delivery address | What status is the order in? Is the address valid? | Update address only while order still permits modification |
| Cancel order | Has the order shipped yet? | Transition status and record history; do not delete order data |
| Delete draft | Is the draft referenced by other data? | Delete per policy; define behavior when missing or referenced |
| Search recent transactions | How is "recent" measured in time? Is there pagination? | Filter by owner and time range, stable ordering, page limits |

## 2. Identify Objects and Data Boundaries

Before designing a repository, determine which data belongs to the same business object and which changes must be protected together.

### Entities and Aggregates

An entity has its own identity and lifecycle. For example, `Order` has an `OrderId`, a status, and line items. An aggregate is a cluster of domain objects managed through an aggregate root to protect business invariants.

When a behavior updates an aggregate, the repository typically loads the aggregate root, lets the domain execute rules, and then persists the new state. Callers should not directly modify multiple tables in ways that could violate invariants.

For example, cancelling an order might require:

- Changing the order status.
- Recording cancellation timestamp and actor.
- Recording cancellation reason.
- Releasing inventory reservations if rules require.
- Producing a business event for other components to handle.

Which changes must live within the same transaction needs to be explicitly defined. Not every external effect, such as sending an email, can or should live inside a database transaction.

### Do Not Let the Schema Dictate Business Language

A table may have dozens of columns, while business behavior needs only a few meaningful operations. Conversely, a single behavior might update multiple tables or write multiple history records. The storage interface should express the caller's goal, not necessarily map one-to-one to tables.

For example, `cancelOrder(orderId, reason)` can express business intent more clearly than `updateOrderColumn(orderId, "status", "CANCELLED")`. The latter forces the caller to decide column names, status values, and transition conditions.

## 3. Define Create and Save Contracts

"Save" can carry several meanings. Decide explicitly whether a method creates new records, updates existing records, or both.

### Creation (Create/Insert)

A creation contract typically needs to specify:

- Is the identifier assigned by the application or generated by the data store?
- Which fields are required?
- Which uniqueness constraints must be protected?
- If the ID or email already exists, what error does the system return?
- After creation, what is the initial state?
- Must the generated ID, timestamp, or version assigned by the data store be returned?

Contract example:

```java
public interface CustomerRepository {
    CustomerId add(NewCustomer customer);
}
```

The name `add` communicates that the operation creates a new customer. If the email is already registered, the repository or application layer must return a conflict outcome per contract rather than silently overwriting the existing customer.

### Updating Existing Records

An update contract needs to clarify:

- Must the record already exist, or can it be created if missing?
- Does it update the entire aggregate or only specific fields?
- Which fields are immutable after creation?
- Is a version check performed to prevent overwriting concurrent changes?
- Is the result the affected row count, new version, or success/failure status?

If updating a nonexistent object must be an error, do not use an upsert operation without stating so clearly. If an operation is allowed to create when absent, name and test it so callers understand the exact semantics.

### Upsert

An upsert creates if absent or updates if already present. It is useful for certain synchronization, configuration, or repeated external ingestion cases. However, upsert can be dangerous for workflows where creation and update have different rules.

For example, when receiving a duplicate account-creation event, an upsert could accidentally overwrite a name or status the user already updated. Define:

- The key used to identify an existing record.
- Which fields are updated when already present.
- Whether duplicate events are treated as idempotent.
- Whether the result needs to distinguish "created" from "already existed".

### Clear Contract Naming

| Method name | Semantics that should be specified |
|---|---|
| `add(customer)` | Creates new; fails if identifier already exists |
| `save(order)` | May save a new or existing aggregate; rules must be explicitly documented |
| `updateProfile(id, changes)` | Updates only permitted fields; does not auto-create a new profile |
| `upsert(settings)` | Creates or replaces/updates by a defined key |
| `recordPayment(payment)` | Records a transaction according to uniqueness/idempotency rules |

Names do not replace contract documentation. The same word `save` can mean different things across projects. Clearly document preconditions, outcomes, and possible errors.

## 4. Define Search and Read Contracts

Finding data is not only querying by ID. User behavior determines scope, filters, ordering, pagination, and how missing results are handled.

### Lookup by Identifier

A lookup-by-ID method typically needs to distinguish:

- Record exists: return the object.
- No record exists: return `Optional.empty()`, a not-found result, or an exception per contract.
- Not authorized to view: return a response matching security policy.
- Archived or soft-deleted data: treated as nonexistent or given a distinct status?

Example:

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
}
```

`Optional.empty()` indicates that the repository found no order within the query scope. The application service can translate that result into `OrderNotFoundException` or an HTTP 404 response. The repository should not decide how errors are presented to the user.

### Access Scope and Tenancy

If the application serves multiple organizations or users, queries must restrict data to the authorized scope. A `findById(id)` method may be insufficient if every caller must check tenant access. Scope can be included in the signature:

```java
Optional<Order> findById(TenantId tenantId, OrderId orderId);
```

Do not load data across all tenants and check permissions only in the UI. The query boundary must protect data right at the read site. Specify the response when an ID exists but belongs to another tenant; in some systems, returning not-found avoids leaking whether the record exists.

### Conditional Search

A requirement such as "show customer's recent orders" needs clarification:

- Is "recent" based on `createdAt`, `paidAt`, or `updatedAt`?
- Are cancelled orders included?
- Newest-first or oldest-first?
- Is there a limit on result count?
- If multiple orders share the same timestamp, is secondary ordering deterministic?

Contract example:

```java
public interface OrderQueryRepository {
    Page<OrderSummary> findRecentOrders(
            CustomerId customerId,
            OrderStatus status,
            PageRequest pageRequest);
}
```

`PageRequest` should specify page size, offset or cursor, and a maximum limit. Paginated queries need deterministic ordering, usually with a tie-breaker key such as ID so pages do not duplicate or skip items when multiple records share the same timestamp.

### Multiple Results or Empty Results

The contract must define whether an empty collection is a valid result or an error. For list queries, returning an empty collection is usually preferable to throwing `NotFoundException` simply because there are zero items. When looking up a required single resource, `Optional` or a not-found error may be clearer.

Never return `null` for a collection when the contract can return an empty collection. That reduces null-check branches at call sites.

### Sorting and Pagination

If users see a list in a specific order, that order is part of the contract. Do not rely on the database's default ordering. Specify `ORDER BY`, secondary tie-breakers, and how nulls are ordered.

With continuously changing data, offset pagination can cause records to appear twice or be skipped between pages. Cursor/keyset pagination may be better suited for large or frequently changing streams. Choose based on behavior and query scale, not merely convenience methods in an ORM.

## 5. Derive Update Contracts from Domain Rules

Updates are where business rules appear most prominently. A requirement like "change delivery address" does not mean every field of the order may be modified.

### Behavior-Driven Updates

Instead of letting the presentation layer update arbitrary columns directly, express business operations:

- `changeDeliveryAddress(orderId, address)` — only when the order has not yet been handed off to the carrier.
- `cancelOrder(orderId, reason)` — only when status allows cancellation.
- `markPaymentReceived(orderId, paymentReference)` — only when payment is confirmed.

These methods convey conditions and meaning. The repository may simply provide loading and saving of the aggregate; the service or aggregate is responsible for enforcing rules.

### Full Replacement or Partial Update?

Two common contracts exist:

**Full replacement (replace):** the caller sends the complete new state. Omitted fields may be reset or treated as missing data, depending on the contract.

**Partial update (patch):** only specified fields change. You must distinguish "field omitted" from "field explicitly sent as null to clear the value".

If left undefined, an update API might accidentally erase data when a client only meant to change one field. Write tests for omitted fields, fields sent as null, and fields sent with new values if the API supports all three cases.

### Protecting Invariants

A valid update must preserve domain invariants. For example:

- Cannot change the amount of a settled transaction.
- Cannot move a delivered order back to pending status.
- Email must be unique across the system or tenant.
- Inventory quantity cannot become negative.
- End date cannot precede start date.

Invariants must be checked in the domain or appropriate business boundary, not solely through UI validation. Database constraints serve as the final safeguard for data integrity rules expressible at the storage layer.

## 6. Handling Concurrent Updates

Two users or two processes may read the same record and update it nearly simultaneously. Without a concurrency policy, the later write can overwrite the earlier write's changes (lost update).

### Lost Update Example

1. Process A reads inventory quantity as 10.
2. Process B also reads quantity as 10.
3. A subtracts 2 and writes 8.
4. B subtracts 3 based on the stale value 10 and writes 7.
5. The final result is 7, whereas if the two changes had been applied sequentially the result would be 5.

### Optimistic Locking with a Version

A common approach is storing a `version` column. When reading, the application receives the current version. When updating, the database writes only if the version still matches the value read; otherwise, the operation fails with a concurrency conflict.

SQL example:

```sql
UPDATE inventory
SET quantity = :newQuantity,
    version = version + 1
WHERE product_id = :productId
  AND version = :expectedVersion;
```

If affected rows equal 0, the record may not exist or may have been modified by another process. The repository needs to distinguish those two situations if the contract requires it; otherwise, it can return a general conflict outcome and let the application layer query further when needed.

### Versioned Update Contract

```java
public interface InventoryRepository {
    Optional<InventoryItem> findById(ProductId productId);

    void update(InventoryItem item, long expectedVersion)
            throws ConcurrentUpdateException;
}
```

Tests must verify:

- Updating with the current version succeeds.
- Updating with a stale version is rejected.
- Another process's change is not silently overwritten.
- The application layer responds to conflicts per policy, such as prompting reload-and-retry or notifying the user.

Do not blindly auto-retry every conflict. For some operations, re-reading and re-applying the command is safe if commutative or safely re-evaluable. For others, the user must reconfirm.

## 7. Define Deletion Contracts

"Delete" has multiple meanings and must be defined by the data lifecycle. Not every UI "delete" request corresponds to `DELETE FROM`.

### Hard Delete

Data is permanently removed from storage. Determine:

- Is deletion allowed if the record is referenced elsewhere?
- Are child records cascaded, retained, or required to be deleted first?
- Is a transaction required to ensure no orphaned records remain?
- If the ID does not exist, does the operation return not-found or succeed idempotently?
- Must an audit entry be recorded prior to deletion?

Hard delete fits temporary data, drafts, or data that policy permits removing completely. It may be unsuitable for financial transactions, orders, or data requiring auditability.

### Soft Delete

Instead of deleting the row, the system sets a marker such as `deletedAt`, `isDeleted`, or `ARCHIVED` status. The contract must specify:

- Do standard queries exclude deleted records?
- Who can view or restore deleted records?
- Is deleting again allowed?
- Does a soft-deleted record still occupy unique keys?
- When is data physically purged according to retention policy?

If email must remain unique even when an account is soft-deleted, constraints or registration logic must reflect that. If re-registration is allowed, clearly specify how old accounts are handled.

### Archiving and Status Transitions

Some workflows are called "delete" yet actually need to retain data for lookup or auditing. For example, cancelling an order should normally transition its status and record a reason instead of deleting the order. Closing an account might lock login and hide the profile from regular searches while keeping transaction history according to policy.

### Idempotency of Delete Operations

If the same delete request is sent twice, should the outcome be the same? With an idempotent API, the second call may still succeed because the desired "deleted" state is already reached. Another API may return not-found if the resource is already gone.

There is no single right choice for every system. Decide based on how clients handle retries and whether the business needs to distinguish "already deleted earlier" from "never existed". Write tests for the first call, repeated calls, and an ID that never existed.

## 8. Define Transaction Boundaries and Atomicity

A business action may need multiple storage operations to succeed together or fail together. For example, creating an order may require inserting the order, its line items, and an inventory reservation record. If only part is written, data can end up in an invalid state.

### Transactions Within One Data Store

When multiple changes reside in the same database and must be atomic, use a transaction to ensure all commit or roll back together.

Example:

```text
BEGIN
  INSERT order
  INSERT order_line rows
  UPDATE inventory reservation
COMMIT
```

If one step fails, the transaction rolls back. The contract must clarify the state after failure and whether any side effects occurred outside the database.

### Do Not Hold Transactions Open Across Long Network Calls

Calling a payment gateway or sending an email while holding a database transaction open can hold locks for too long and cause problems when the network is slow. Distributed workflows generally require different coordination patterns, such as a saga or transactional outbox.

### Transactional Outbox

When you need to update data and emit an event reliably, you can persist the business change and an outbox record within the same transaction. A separate process reads the outbox and dispatches messages. This avoids situations where the database commits successfully but message publishing fails, or a message is sent before the transaction rolls back.

The contract should define:

- Which event is produced when the business action succeeds.
- How the event and primary data are written atomically.
- How consumers handle duplicates.
- How delivery status and retries are tracked.

## 9. Design Repository Interfaces in Business Language

A repository is the boundary between the domain/application and the persistence mechanism. It should provide the operations required by behaviors while hiding SQL, ORM, or database API details.

### Overly Generic Interfaces

```java
public interface GenericRepository<T, ID> {
    T insert(T entity);
    T update(ID id, T entity);
    Optional<T> find(ID id);
    void delete(ID id);
}
```

Such an interface can work for simple data, yet fails to express business distinctions: conditional updates, soft deletes, uniqueness, version conflicts, or scoped searches. If every service has to enforce those rules itself, logic becomes scattered.

### Interfaces Expressing Concrete Contracts

```java
import java.util.Optional;

public interface OrderRepository {
    void add(Order order);

    Optional<Order> findById(OrderId id);

    void save(Order order);

    void archive(OrderId id, ArchiveReason reason);
}
```

This is an illustrative example, not a mandatory set of methods for every project. `add` creates a new record; `findById` reads; `save` persists changes to an existing aggregate; `archive` expresses archiving behavior instead of hard deletion. The contract must specify whether `save` checks versions, how `archive` responds when not found, and whether archived records still appear in default queries.

### Repository and Query Service

Operations that mutate an aggregate typically need to load the domain object, enforce rules, and save. Reporting queries or large lists may need a dedicated read model to avoid loading entire aggregates.

You can separate:

- `OrderRepository` for loading and saving aggregates.
- `OrderQueryService` or `OrderReadRepository` for list queries, filtering, pagination, and projections.

Split these when there is a clear benefit in responsibility or performance. Do not introduce extra abstractions if the application is small and a single interface remains clear.

## 10. Using TDD to Define Storage Contracts

A practical approach is to write tests for business behavior first, and only then decide which methods the repository needs. The first test does not need to know about databases or SQL.

### Example: Cancelling an Unshipped Order

Suppose the agreed rules are:

- Order not found: throw `OrderNotFoundException`.
- `SHIPPED` order: cannot cancel; throw `OrderCannotBeCancelledException`.
- `PAID` order: can transition to `CANCELLED` and save changes.
- Do not delete the order record.

A simple model:

```java
enum OrderStatus {
    PAID,
    SHIPPED,
    CANCELLED
}

record OrderId(String value) {}

final class Order {
    private final OrderId id;
    private OrderStatus status;

    Order(OrderId id, OrderStatus status) {
        this.id = id;
        this.status = status;
    }

    OrderId id() {
        return id;
    }

    OrderStatus status() {
        return status;
    }

    void cancel() {
        if (status != OrderStatus.PAID) {
            throw new OrderCannotBeCancelledException(id);
        }
        status = OrderStatus.CANCELLED;
    }
}
```

Repository:

```java
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Service:

```java
final class CancelOrderService {
    private final OrderRepository repository;

    CancelOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void cancel(OrderId id) {
        Order order = repository.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));
        order.cancel();
        repository.save(order);
    }
}
```

This example keeps the state transition rule in `Order`, while the service coordinates finding and saving. In real projects, exceptions and domain types must be defined to match the application's contract.

### Test for Successful Cancellation

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {
    @Mock
    OrderRepository repository;

    @Test
    void changesPaidOrderToCancelledAndSavesIt() {
        OrderId id = new OrderId("ORD-12");
        Order order = new Order(id, OrderStatus.PAID);
        when(repository.findById(id)).thenReturn(Optional.of(order));
        CancelOrderService service = new CancelOrderService(repository);

        service.cancel(id);

        assertEquals(OrderStatus.CANCELLED, order.status());
        verify(repository).save(order);
    }
}
```

This test verifies that the service loads the order, executes the domain rule, and saves the modified aggregate. It does not yet verify SQL or mappings; that belongs in integration tests of the real repository.

### Test When the Order Does Not Exist

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void reportsNotFoundAndDoesNotSaveWhenOrderIsMissing() {
    OrderId id = new OrderId("ORD-404");
    when(repository.findById(id)).thenReturn(Optional.empty());
    CancelOrderService service = new CancelOrderService(repository);

    assertThrows(OrderNotFoundException.class, () -> service.cancel(id));

    verify(repository, never()).save(org.mockito.ArgumentMatchers.any());
}
```

The test verifies that no save occurs when the order is missing. You can use `verifyNoMoreInteractions` if the contract demands it, yet you do not need to forbid every auxiliary interaction. Asserting the important effects keeps tests more resilient.

### Test When Status Disallows Cancellation

```java
@Test
void doesNotSaveOrderWhenItHasAlreadyShipped() {
    OrderId id = new OrderId("ORD-13");
    Order order = new Order(id, OrderStatus.SHIPPED);
    when(repository.findById(id)).thenReturn(Optional.of(order));
    CancelOrderService service = new CancelOrderService(repository);

    assertThrows(OrderCannotBeCancelledException.class, () -> service.cancel(id));

    verify(repository, never()).save(org.mockito.ArgumentMatchers.any());
    assertEquals(OrderStatus.SHIPPED, order.status());
}
```

This test protects the invariant: a shipped order does not change status or get saved as cancelled. If the business requires writing an audit entry for failed cancellation attempts, the contract and test must explicitly express that separate audit effect.

## 11. Testing the Repository Contract

After service tests establish behavior, verify that the real repository adapter satisfies the contract. A shared suite of contract tests can be built for repository implementations.

For example, a contract test might require every implementation to satisfy:

- `findById` returns `Optional.empty()` when absent.
- `add` creates a record that can be read back with the same business data.
- `add` does not overwrite an existing ID.
- `save` properly updates an existing aggregate.
- `save` handles missing records per the chosen contract.
- `archive` excludes the record from default queries while retaining history if policy requires.
- Updating with an old version returns a conflict if the repository supports optimistic locking.

A contract test for creation and read-back:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository createRepository();

    @Test
    void addedOrderCanBeFoundWithTheSameBusinessData() {
        OrderRepository repository = createRepository();
        Order order = new Order(new OrderId("ORD-21"), OrderStatus.PAID);

        repository.add(order);

        Order loaded = repository.findById(order.id()).orElseThrow();
        assertEquals(order.id(), loaded.id());
        assertEquals(order.status(), loaded.status());
    }
}
```

A concrete test class can inherit the contract and provide a real repository backed by a test database. If a fake repository exists for unit tests, you can run the same contract to catch fakes that diverge from the contract; however, a passing fake does not replace testing the adapter against a real database.

### Unit Tests and Integration Tests Answer Different Questions

| Test | Question |
|---|---|
| `CancelOrderServiceTest` with mock | Does the service look up the order, apply rules, and request saving at the right time? |
| Domain test of `Order` | Does the order allow transitioning from `PAID` to `CANCELLED` and reject `SHIPPED`? |
| Repository contract test with fake | Does the fake comply with the expected repository contract? |
| Repository integration test with real database | Are the SQL, mappings, constraints, transactions, and migrations correct? |

## 12. Clarifying Outcomes and Errors of the Storage Contract

A good contract describes both success and failure. Callers should not have to infer outcomes from affected row counts or low-level driver exceptions.

### Creation Outcomes

You can return the new ID, the saved aggregate, or a result type indicating that the record was created. If the ID is generated upfront by the application, the repository may simply confirm save success. If the ID is generated by the database, return it so the application layer can continue using it.

### Update Outcomes

It may be necessary to distinguish:

- Update succeeded.
- Record not found.
- Version is stale or conflict occurred.
- Constraint or business rule violation.
- Transient infrastructure failure.

Do not collapse every error into `false` or `null` when callers must handle them differently. Conversely, avoid creating excessive exception types if callers cannot or do not need to distinguish them.

### Technical Errors and Business Errors

The repository or adapter can translate technical errors such as connection errors, constraint errors, or timeouts into application error types. The business layer should receive a stable contract rather than depending directly on database driver error codes.

For example, a unique email violation can be mapped to `EmailAlreadyRegistered`, while an unreachable database can become `PersistenceUnavailable`. Translate only when the adapter has enough information to distinguish reliably; do not rely on parsing unstable error message strings.

## 13. TDD Workflow for Defining Storage Contracts

You can follow this sequence:

1. **Choose a user behavior:** write one sentence describing the action and observable outcome.
2. **Clarify the rules:** identity, permissions, state, preconditions, errors, and data effects.
3. **Write test examples:** include success, not-found, duplicate data, invalid state, and conflicts if applicable.
4. **Choose the application contract:** decide required operations and the semantics of each method.
5. **Write domain/service tests:** use real domain objects and fakes/mocks to verify rules without a database.
6. **Minimal implementation:** create the repository or adapter satisfying the contract.
7. **Write integration tests:** run the adapter against a compatible database or storage system to verify mappings, constraints, and transactions.
8. **Refactor:** improve names, boundaries, and structure; keep all relevant tests green.
9. **Update the contract:** when business requirements change, update tests and documentation before modifying implementations.

### An Initial Test List for Cancelling an Order

| ID | Example | Expected outcome |
|---|---|---|
| ORD-CANCEL-01 | `PAID` order is cancelled | Status changes to `CANCELLED`, change is persisted |
| ORD-CANCEL-02 | Nonexistent ID | Returns not-found error, does not save |
| ORD-CANCEL-03 | `SHIPPED` order | Returns cannot-cancel error, status remains unchanged |
| ORD-CANCEL-04 | Repeated cancellation request | Behavior per policy: clearly defined idempotency or conflict |
| ORD-CANCEL-05 | Two processes update concurrently | Does not overwrite concurrent change; conflict is handled |
| ORD-CANCEL-06 | Save fails mid-transaction | Leaves no partial data state |

You do not need to implement every case in a single session. Pick a small, valuable slice, keep the list, and add tests as more rules are understood.

## 14. Common Mistakes

- **Designing repositories from tables before understanding business logic:** generating generic CRUD while missing conditions and permissions. Start from behaviors, states, and outcomes.
- **Using an ambiguous `save`:** callers cannot tell whether it creates, updates, or upserts. Document preconditions and outcomes explicitly.
- **Treating UI delete as hard delete:** loses history or audit trails. Decide between archive, soft delete, or physical deletion.
- **Returning `null` when not found:** forces every caller to handle nulls and invites bugs. Use `Optional`, empty collections, or explicit result types.
- **Leaving query order unspecified:** the database may return results in different orders. Define sorting and deterministic tie-breakers.
- **Ignoring tenant/access scope:** queries may leak data. Include access scope in read contracts.
- **Replacing the whole object when changing one field:** unsent data may be overwritten. Distinguish replace from patch.
- **Relying on pre-write checks to prevent duplicates:** two processes can pass the check simultaneously. Use unique constraints and appropriate error mapping.
- **Ignoring lost updates:** newer changes get silently overwritten. Use versions, locks, or an appropriate concurrency policy.
- **Sending messages before transaction commit:** consumers may receive events for unsaved data. Consider a transactional outbox.
- **Testing only with mocks:** misses SQL, migration, or mapping bugs. Add repository integration tests.
- **Using fakes that violate the contract:** unit tests pass while the real adapter behaves differently. Use shared contract tests and test the real adapter.

## 15. Checklist for Defining Storage Contracts

Before finalizing a storage behavior, check:

- [ ] The business behavior and expected user outcome are clear.
- [ ] Identity, tenant scope, and access permissions are defined.
- [ ] Create, update, upsert, and saving aggregates have distinct, unambiguous semantics.
- [ ] Required fields, unique keys, and initial status are specified.
- [ ] Search contracts define not-found handling, filters, and view permissions.
- [ ] Ordering, pagination, and query limits are defined where needed.
- [ ] Updates permit only valid field and state modifications.
- [ ] Concurrency conflicts and overwrite detection are considered.
- [ ] Hard delete, soft delete, archive, and data retention are clearly distinguished.
- [ ] Idempotency of repeated operations is defined.
- [ ] Transactions protect changes that must be atomic.
- [ ] External side effects are coordinated reliably with transactions.
- [ ] Unit tests protect domain rules and integration tests protect storage adapters.
- [ ] Technical errors are mapped to a stable contract that callers understand.

A good storage contract starts from business behavior and clearly describes how data is created, found, modified, or removed and under what conditions. When semantics are established before choosing CRUD or SQL, a team can place rules properly in the domain and application layers, keep repositories focused on persistence, and use TDD to protect both behavior and data integrity across every change.
