# Developing Use Cases with a Storage Port and an In-Memory Fake

A use case often needs to read or write data to complete business behavior. If unit tests have to start a database for every small change, TDD feedback becomes slow and diagnosing failures becomes harder. A common way to organize this is to define a **storage port** describing the capabilities the use case needs, and then use an **in-memory fake** to test the application flow without real infrastructure.

A storage port is a contract owned by the application core; the database adapter implements that contract in the real runtime environment. A fake is a simple working implementation that stores data in memory and provides behavior close enough to the contract to exercise the use case. This approach supports the Red–Green–Refactor cycle: test behavior first, build a minimal implementation, and then improve the design while the contract remains protected.

The Java examples use `record` (Java 16+) and `String.isBlank()` (Java 11+), along with JUnit Jupiter. For projects on older JDKs, replace records with regular classes that have equivalent constructors/accessors and use string checks appropriate for the supported version.

## 1. What Problem Does a Storage Port Solve?

Suppose an order confirmation use case needs to find an order by ID, apply domain rules, and save the new state. If the use case class creates JDBC connections, writes SQL, and maps results itself, it becomes directly coupled to storage technology. Unit tests might then have to set up a database, schema, transactions, and seed data just to verify a simple rule.

Instead, the use case can depend on an interface that describes its exact needs:

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(String orderId);
    void save(Order order);
}
```

This interface is the storage port. It describes the operations the use case requires: finding an order and saving an order. It does not say whether the data lives in an SQL table, document store, file, or memory.

A production adapter can implement `OrderRepository` using JPA or JDBC. A test fake can implement the same interface using a `HashMap`. The use case uses the same contract in both cases.

```mermaid
flowchart LR
    U["ConfirmOrder use case"] --> P["OrderRepository port"]
    P -. "implemented by" .-> F["InMemoryOrderRepository fake"]
    P -. "implemented by" .-> D["Database repository adapter"]
```

At runtime, dependency injection supplies the appropriate implementation. In unit tests, supply the fake; in the application, supply the adapter that connects to the database.

## 2. Place the Contract on the Use Case Side

A good port reflects the language and needs of the use case rather than copying a persistence library's API verbatim. For example, `findById` and `save` express what the use case needs. A generic interface with dozens of methods such as `flush`, `detach`, `getEntityManager`, or `executeNativeQuery` can couple the application to ORM details.

Clarify the semantics of each method:

| Method | Contract to clarify |
|---|---|
| `findById(id)` | Returns `Optional.empty()` when no record exists; never returns `null`. |
| `save(order)` | When completed successfully, the data is stored by order ID and can be read back within the committed consistency scope. |
| Storage errors | Specify which errors are translated into business errors and which are propagated or translated into infrastructure errors. |
| Transactions | Determine whether transaction boundaries and commit timing are the responsibility of the adapter/framework or the use case. |

Do not assume a call to `save` means data is immediately and durably committed. With an ORM, changes may remain only in the persistence context until flush/commit. The contract needs to align with the application's transaction model.

## 3. Running Example: Confirming an Order

We will build the `ConfirmOrder` use case with simple rules:

- An order has an identifier and a status.
- An order in `DRAFT` status can be confirmed.
- An already confirmed order cannot be confirmed again.
- If the order is not found, the use case reports a not-found error.
- When confirmation succeeds, the new status must be saved through the repository.

The example focuses on the application flow and storage port. A real system might also have line items, payments, inventory, and status history.

### 3.1. Immutable Domain Model

Use an immutable record to represent an order in the example:

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED
}
```

```java
public record Order(String id, OrderStatus status) {
    public Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
        if (status == null) {
            throw new IllegalArgumentException("Order status is required");
        }
    }

    public static Order draft(String id) {
        return new Order(id, OrderStatus.DRAFT);
    }

    public Order confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        return new Order(id, OrderStatus.CONFIRMED);
    }
}
```

`Order.confirm()` enforces the domain rule. The method does not write to a database and does not know a repository exists. It takes the current state, checks the condition, and returns a new order with status `CONFIRMED`.

### 3.2. Defining the Storage Port

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(String orderId);
    void save(Order order);
}
```

The port uses `Optional` to represent the not-found case. Saving does not return an ORM entity or a database-specific type. As a result, the application depends only on its own contract.

### 3.3. Writing the Use Case

```java
public final class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(String orderId) {
        super("Order not found: " + orderId);
    }
}
```

```java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;

    public ConfirmOrderHandler(OrderRepository orders) {
        this.orders = orders;
    }

    public Order handle(String orderId) {
        Order current = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        Order confirmed = current.confirm();
        orders.save(confirmed);
        return confirmed;
    }
}
```

The handler coordinates the steps: load the order, invoke domain behavior, save the result, and return the result to the caller. The state rule remains in `Order`; storage details remain behind `OrderRepository`.

## 4. Creating an In-Memory Fake Repository

A fake is a simple working implementation of a contract. For this example, the fake uses a `Map` to store orders by ID:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> data = new HashMap<>();

    public InMemoryOrderRepository(Order... initialOrders) {
        for (Order order : initialOrders) {
            data.put(order.id(), order);
        }
    }

    @Override
    public Optional<Order> findById(String orderId) {
        return Optional.ofNullable(data.get(orderId));
    }

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }
}
```

The fake supports the operations the use case needs: finding and saving. Because `Order` is an immutable record, the fake can hold references to the object without worrying about a test mutating its state through another reference. If the domain model is mutable, the fake should copy data on read/write or use isolated fixtures to prevent unintended mutations.

The constructor accepts initial data so each test can create a repository in a specific state. Do not use a `static` instance shared across the test class; each test should create its own fake so tests do not depend on execution order.

## 5. Testing the Use Case with the Fake Using JUnit Jupiter

Tests should focus on observable outcomes through the use case and the fake repository. We do not need to verify that `HashMap.put` was called or count internal `findById` calls, unless interaction count is part of the contract.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ConfirmOrderHandlerTest {
    private InMemoryOrderRepository orders;
    private ConfirmOrderHandler handler;

    @BeforeEach
    void setUp() {
        orders = new InMemoryOrderRepository(Order.draft("ORDER-42"));
        handler = new ConfirmOrderHandler(orders);
    }

    @Test
    void confirmsAndPersistsDraftOrder() {
        Order result = handler.handle("ORDER-42");

        assertEquals(OrderStatus.CONFIRMED, result.status());

        Order stored = orders.findById("ORDER-42").orElseThrow();
        assertEquals(OrderStatus.CONFIRMED, stored.status());
    }

    @Test
    void reportsWhenOrderDoesNotExist() {
        assertThrows(
            OrderNotFoundException.class,
            () -> handler.handle("MISSING")
        );
    }

    @Test
    void doesNotChangeAnOrderThatCannotBeConfirmedAgain() {
        orders = new InMemoryOrderRepository(
            new Order("ORDER-99", OrderStatus.CONFIRMED)
        );
        handler = new ConfirmOrderHandler(orders);

        assertThrows(
            IllegalStateException.class,
            () -> handler.handle("ORDER-99")
        );

        Order stored = orders.findById("ORDER-99").orElseThrow();
        assertEquals(OrderStatus.CONFIRMED, stored.status());
    }
}
```

The first test verifies both the returned result and the state stored in the fake. This matters: if you only check `result.status()`, a handler could return a new object while forgetting to call `save`, and the test would still pass. Reading back from the fake repository verifies that the use case fulfilled its persistence contract.

The second test verifies the error when the ID does not exist. The third test verifies that the domain rule rejects confirming a second time and that data in the fake retains its previous state. Each test creates its own repository and handler; no mutable state is shared between tests.

## 6. Step-by-Step TDD with a Storage Port and Fake

You can develop the example through the Red–Green–Refactor loop as follows:

1. **Red – describe behavior:** Write a test for an existing `DRAFT` order. Expect `handle` to return `CONFIRMED` and reading back from the repository to also show `CONFIRMED`.
2. **Expose the storage need:** The test needs a way to seed initial data and read back results. This helps identify the minimal port: `findById` and `save`.
3. **Green – simple implementation:** Create the fake with a `HashMap`, model `Order` with `confirm` behavior, and write the handler coordinating the two repository operations.
4. **Add failure examples:** Write tests for a nonexistent ID and an already confirmed order. Ensure expected outcomes come from business rules.
5. **Refactor:** Improve naming, separate domain/application packages, remove unnecessary details, and keep tests passing.
6. **Implement the real adapter:** Once the use case stabilizes, build a database adapter implementing the same `OrderRepository` contract.
7. **Integration test:** Verify that the adapter saves and reads data properly against a test database.

You do not need to create a generic repository for every entity upfront. Start with the queries and operations the current use case actually needs. When new requirements emerge, expand the port in the language of the use case.

## 7. How Do Fake, Stub, and Mock Differ?

Three kinds of test doubles are often loosely called mocks, yet their roles differ:

| Kind | Characteristics | Example in this lesson |
|---|---|---|
| Stub | Returns canned answers | A stub repository returns a `DRAFT` order when looked up by ID. |
| Fake | Simple working implementation | `InMemoryOrderRepository` stores multiple orders in a `HashMap`. |
| Mock | Records calls to verify interactions | A Mockito mock verifies `save` was called with a confirmed order. |

A fake fits well when a use case operates on data across multiple steps and the test needs to observe the resulting state. A stub fits when you only need to control a single return value. A mock is useful when a specific interaction is part of the contract, such as ensuring an order is not saved when a domain rule rejects it.

Avoid mocking every repository method when a simple fake expresses behavior more naturally. Checking post-operation state is usually less coupled to implementation details than verifying every method call.

## 8. Verifying a Shared Contract Between Fake and Real Adapter

A fake is only useful if it accurately models the contract the application relies on. If a fake allows behavior that the real database rejects, unit tests may pass while production fails.

For example, the repository contract might require:

- Looking up a nonexistent ID returns `Optional.empty()`.
- Saving an order and finding it by ID returns the same business data.
- Saving again with the same ID updates the record according to the defined policy.
- Invalid data errors are handled using a defined error type.
- Transaction boundaries and consistency follow the adapter's guarantees.

You can write a shared suite of contract tests for multiple implementations. Each implementation provides a factory to create the repository and a cleanup mechanism, while the shared tests verify contract behavior. The same test suite can run against both the in-memory fake and the database adapter, provided both can satisfy the same semantics.

Illustrative example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository newRepository();

    @Test
    void savesAndFindsAnOrderById() {
        OrderRepository repository = newRepository();
        Order order = Order.draft("ORDER-CONTRACT-1");

        repository.save(order);

        assertEquals(
            order,
            repository.findById("ORDER-CONTRACT-1").orElseThrow()
        );
    }
}
```

This is an illustrative skeleton: subclasses must provide a clean repository per test and manage data cleanup. For a database adapter, run contract tests in isolated transactions or schemas according to system capabilities. Do not reuse the same fixed ID in a shared database if tests may run in parallel.

Contract tests help catch drift between a fake and an adapter. However, they do not turn a fake into proof of properties that only a real database has, such as SQL dialect, indexes, constraints, locking, isolation, or transaction commit.

## 9. An In-Memory Fake Does Not Replace Real Database Testing

A fake repository typically uses simple data structures such as `HashMap`. It is fast and convenient, yet it does not fully simulate a database management system.

| Aspect | In-memory fake | Real database adapter |
|---|---|---|
| Speed | Very fast, no infrastructure startup needed | Slower, requires a database or container |
| Queries | Usually supports only simple logic | Affected by SQL, indexes, collation, and query planner |
| Transactions | Usually no real transactions | Has commit, rollback, and isolation levels |
| Concurrency | A plain `HashMap` does not model locking or optimistic concurrency | Can use database versions, locks, and constraints |
| Data types | Stores objects directly | Has mapping, serialization, precision, and null semantics |
| Constraints | Only checks coded into the fake | Has unique, foreign key, check constraints, and schema |
| Durability | Lost when the process exits | Has durable storage and recovery |

Therefore, use fakes for use-case unit tests, while still writing integration tests for real adapters. Passing fake-based tests does not prove ORM mapping is correct, migrations run cleanly, or transaction rollback works.

### Cases Requiring Database Integration Tests

- Mapping entities/records to tables or documents.
- Queries with joins, filters, sorting, pagination, or aggregation.
- Unique constraints, foreign keys, and check constraints.
- Transaction commit/rollback and propagation.
- Optimistic/pessimistic locking and concurrent update handling.
- Currency precision, timestamps, timezones, and data types.
- Schema migrations across versions.

You can use Testcontainers or a compatible test database instance to verify the adapter in a production-like environment. Keep this setup separated from fast unit tests so the team clearly knows which tests require infrastructure.

## 10. Limitations of Fakes and How to Avoid Drift

### 10.1. Fake Oversimplifies Too Much

If the fake merely puts data into a map while the real database has a unique constraint, tests can miss conflicts. Identify rules that belong to the contract and simulate essential behaviors; engine-dependent behavior must be tested on a real database.

### 10.2. Fake Shares State Across Tests

Do not use a `static` fake for an entire suite. Each test should create a fresh repository, or use reliable setup/teardown so data does not leak. If the fake holds mutable objects, copy them or design isolated fixtures.

### 10.3. Fake Uses Algorithms Completely Different from the Adapter

A fake filtering data with `String.equals` while the database uses a case-insensitive collation can produce different results. A fake comparing dates in the machine's local timezone while the database stores UTC can also diverge. Document these differences and add integration tests where semantics depend on technology.

### 10.4. Tests Only Verify the Fake

If every test runs only against the fake, the team only knows the use case works with the fake. At least one test suite must verify that the production adapter correctly implements the port contract against the real infrastructure.

## 11. Transaction Boundaries and Save Failures

A use case may invoke multiple storage operations within a single business workflow. In that case, atomicity must be defined: either all changes commit, or none commit. A simple map-based fake usually does not provide transaction semantics on its own.

For example, if a use case updates an order and writes history across two different repositories, a failure in the second operation can leave partial state without a transaction or compensation mechanism. Decide:

- Are the two operations in the same database transaction?
- Does the transaction boundary live in the application service, a decorator, or a framework adapter?
- Can external side effects like sending emails or publishing messages be rolled back?
- If they cannot be rolled back, is an outbox, idempotent retry, or compensation needed?

A fake can check ordering and outcomes at the use case level, yet it should not pretend to simulate database transactions if it lacks that mechanism. Verify transaction semantics using integration tests with the real adapter.

## 12. Workflow for Developing Use Cases with a Storage Port

1. **Describe business behavior:** Write examples for success, missing data, and rejected cases.
2. **Write the use case test first:** Use a simple fake repository or minimal test double to express initial data and expected saved state.
3. **Define the smallest port:** Add only the read/write operations the use case needs; clarify `Optional`, errors, consistency, and transactions.
4. **Implement the domain:** Place invariants and state transitions in entities/value objects.
5. **Implement the handler:** Coordinate reading, invoking domain logic, saving, and returning results.
6. **Align the fake with the contract:** Create fresh data per test, avoid shared state, and add contract tests when multiple implementations exist.
7. **Refactor:** Name types and packages by responsibility; keep ORM APIs and SQL out of the application layer.
8. **Build the real adapter:** Implement the port using the appropriate database or storage mechanism.
9. **Integration test:** Verify mappings, queries, constraints, and transactions on real or compatible infrastructure.

## 13. Design Review Checklist

- [ ] The use case depends on an interface/port rather than a concrete repository class.
- [ ] The port reflects the business needs of the use case without exposing ORM APIs.
- [ ] The domain holds invariants and behavior without connecting to a database itself.
- [ ] The fake implements the same contract and is capable of testing the use case flow.
- [ ] Each test has its own fake or clearly isolated data.
- [ ] Tests verify persisted data after saving, not just the return value.
- [ ] Not-found, invalid data, and save error cases are defined.
- [ ] Differences in constraints, queries, transactions, and concurrency are tested via integration tests.
- [ ] An in-memory fake is not mistaken for proof that the real database works properly.

## 14. Practice Exercise

Build the `RegisterMember` use case with the following requirements:

- Each member has an ID, an email, and an `ACTIVE` status.
- Email must not be blank.
- The use case checks whether the email already exists before registering.
- If the email already exists, return a business error and do not save a new member.
- If the email does not exist, create the member and save it via the repository.

Tasks:

1. Write a `MemberRepository` port with operations to look up by email and save a member.
2. Create an `InMemoryMemberRepository` using a `Map` or appropriate data structure.
3. Write JUnit tests for successful registration, duplicate email, and invalid email.
4. After a successful registration, read the member back from the fake to verify the data was saved.
5. Write a contract test to confirm the fake and the database adapter obey the same lookup/save semantics.
6. Explain why checking "email does not exist yet, then save" can suffer from a race condition under two concurrent requests.
7. Propose how to enforce uniqueness in the database with a unique constraint and how to translate constraint errors into an appropriate business error.

In this exercise, the fake helps test single-threaded flow. Uniqueness under concurrent load must be protected at the real storage layer; never assume a `find` before `save` is an atomic operation.

## Conclusion

A storage port allows a use case to depend on a stable read/write contract instead of database details. An in-memory fake provides a fast implementation for testing application flows, verifying post-operation state, and developing with Red–Green–Refactor. Keep invariants in the domain, coordination in the application layer, database implementation in adapters, and integration-test the properties a fake cannot simulate. When the contract is clear and the fake's limitations are well understood, a team can get fast feedback while maintaining confidence in real storage systems.
