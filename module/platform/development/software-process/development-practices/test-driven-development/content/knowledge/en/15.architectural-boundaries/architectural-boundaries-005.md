# Using Shared Contracts to Verify Implementations of the Same Port

In a ports and adapters architecture, a port describes how business logic interacts with an external capability, such as saving orders, sending notifications, or charging payments. Multiple adapters can implement the same port: an in-memory repository for testing, a database repository for production, or multiple adapters connecting different storage systems.

If each implementation is tested with a completely different set of examples, they can gradually diverge into inconsistent behavior despite claiming to implement the same contract. A **shared contract test suite** solves this problem by defining a set of behaviors that every implementation of the port must satisfy. The exact same test suite runs against each adapter, helping detect discrepancies in return values, boundary rules, and error handling.

In Test-Driven Development (TDD), shared contracts help the team express port behavior before or while developing adapters. They provide a safety net for changing infrastructure connections while preserving the behavior that business logic relies on. This lesson belongs to the **Architectural Boundaries** chapter of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module.

## What Is a Port Contract?

A port contract describes what callers are entitled to expect when using that interface. A contract typically includes:

- Provided operations and the meaning of each operation.
- Valid inputs, required data, and preconditions.
- Return values, state changes, and guaranteed side effects.
- How not-found cases, conflicts, or invalid data are represented.
- Rules regarding uniqueness, ordering, idempotency, or atomicity if required.
- Relevant constraints callers must know about, such as whether an operation can fail due to storage errors.

For example, `OrderStore` may guarantee that after saving an order, the caller can look it up by ID; looking up a non-existent ID returns `Optional.empty()`; deleting an ID ensures subsequent lookups no longer return that order. This is caller-observable behavior; it does not dictate whether adapters must use SQL, an in-memory map, or a remote service.

Contracts must be clear enough for different teams to interpret identically. If "save an order" leaves unspecified what happens when the ID already exists, the team must decide upfront: overwrite, reject, or create a new version? Shared tests should not pick policies on behalf of the business owner or architect.

## Why Run the Same Contract Against Multiple Adapters?

Suppose an application has two `OrderStore` implementations:

- `InMemoryOrderStore` stores orders in memory, commonly used in unit tests or local development.
- `JdbcOrderStore` stores orders via a relational database.

If tested only separately, the team might miss differences such as:

- One adapter returning `Optional.empty()` when not found while another returns `null`.
- One adapter updating the record on duplicate ID while another throws an exception.
- One adapter preserving monetary precision while another rounds or converts incorrectly.
- One adapter deleting records outright while another soft-deletes without reflecting that through the interface.
- One adapter returning an object still linked to internal state that can be mutated inadvertently.

A shared contract test suite forces all adapters to meet the same expectations. When adding a new adapter or changing infrastructure, the team re-runs the suite against that implementation before integrating it.

| Testing Approach | Value Provided | Limitations |
|---|---|---|
| Separate tests per adapter | Verifies specific details like queries, configuration, or mappings | Easy to miss discrepancies in shared behavior |
| Shared contract run on all adapters | Compares observable behavior against identical criteria | Does not replace technology-specific detailed tests |
| Full-application integration tests | Verifies multiple components and configuration working together | Usually slower and harder to pinpoint which adapter violated the contract |

Shared contracts complement per-adapter tests and integration tests. They do not prove performance, load capacity, availability, or every production characteristic unless those properties are part of the contract and tested at the right level.

## Defining Boundaries and Shared Behaviors

Before writing the test suite, properly identify the port and the commitments every implementation must share.

1. **Identify the caller:** Which component depends on the port and what does it need from it?
2. **Write operations in domain language:** Names and data types should express business meaning rather than adapter details.
3. **List observable outcomes:** Return values, states, exceptions, or meaningful side effects.
4. **Clarify edge cases:** Missing IDs, duplicate data, invalid inputs, empty results, or dependency errors.
5. **Distinguish shared guarantees from optional capabilities:** Put only behaviors mandatory for all adapters into the shared contract suite.
6. **Identify environmental conditions:** Which adapters need a database, temporary directory, broker, or test service?

A good contract focuses on what callers can observe. Avoid requiring every adapter to use the same algorithm, class structure, storage layout, or transaction organization unless that is an explicit commitment of the port.

## Example: Defining an Order Storage Port

The following Java example describes a small port. `Order` is the domain data and `OrderStore` is the contract adapters must fulfill:

```java
import java.util.Optional;

public record Order(String id, long totalVnd) {}

public interface OrderStore extends AutoCloseable {
    void save(Order order);
    Optional<Order> findById(String id);
    void deleteById(String id);

    @Override
    void close() throws Exception;
}
```

In this illustrative contract, the team must agree on the following rules:

- `id` is a non-empty identifier.
- `totalVnd` is the total amount in VND and non-negative.
- `save` persists an order so it can be retrieved later by the same ID.
- If `save` receives an order whose ID already exists, it updates the order for that ID.
- `findById` returns `Optional.empty()` when no matching ID exists.
- `deleteById` makes that ID no longer retrievable; deleting a non-existent ID is a safe no-op.
- `close` releases resources opened by the adapter; for adapters holding no resources, it can do nothing.

These rules are merely an example contract. If the system needs to reject duplicate IDs or distinguish "not found" from "storage unreachable," express that policy in the interface and corresponding tests.

## Writing a Shared Contract Test Suite with JUnit 5

JUnit 5 allows an abstract test class containing `@Test` methods to be inherited by concrete test classes. The base class defines the contract's examples and requires each subclass to supply an adapter under test.

```java
import java.util.Optional;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

abstract class OrderStoreContractTest {
    private OrderStore store;

    protected abstract OrderStore createStore();

    @BeforeEach
    void setUpStore() {
        store = createStore();
    }

    @AfterEach
    void closeStore() throws Exception {
        store.close();
    }

    @Test
    void savesAndFindsAnOrderById() {
        Order order = new Order("order-1001", 250_000L);

        store.save(order);

        assertEquals(Optional.of(order), store.findById("order-1001"));
    }

    @Test
    void returnsEmptyWhenOrderDoesNotExist() {
        assertTrue(store.findById("missing-order").isEmpty());
    }

    @Test
    void replacesAnOrderWhenTheSameIdIsSavedAgain() {
        store.save(new Order("order-1002", 100_000L));
        Order updated = new Order("order-1002", 150_000L);

        store.save(updated);

        assertEquals(Optional.of(updated), store.findById("order-1002"));
    }

    @Test
    void deletesAnExistingOrder() {
        store.save(new Order("order-1003", 80_000L));

        store.deleteById("order-1003");

        assertFalse(store.findById("order-1003").isPresent());
    }

    @Test
    void deletingAMissingOrderIsSafe() {
        store.deleteById("missing-order");

        assertTrue(store.findById("missing-order").isEmpty());
    }
}
```

The test methods are executable examples of the contract. Each test run creates a fresh adapter via `createStore()`, then closes it in `@AfterEach`. Fresh initialization reduces cross-case interference. Adapters may use a test database or temporary directory, but must ensure previous test data does not corrupt later cases.

Note: this example assumes `Order` is a record and thus provides value equality. If your project's domain model uses regular classes, use `equals` defined by contract or assert each required public property individually.

## Running the Same Contract Against Each Implementation

Each concrete adapter extends the contract test class and provides a way to construct its implementation. For example, for the in-memory adapter:

```java
class InMemoryOrderStoreContractTest extends OrderStoreContractTest {
    @Override
    protected OrderStore createStore() {
        return new InMemoryOrderStore();
    }
}
```

For the JDBC adapter, the subclass can spin up a test database or obtain a connection from a project fixture:

```java
class JdbcOrderStoreContractTest extends OrderStoreContractTest {
    @Override
    protected OrderStore createStore() {
        return TestDatabase.createOrderStore();
    }
}
```

`TestDatabase.createOrderStore()` is an illustrative factory to be implemented according to how the project provisions test databases, such as a temporary database or dedicated test container. Never point contract tests at a production database. If the adapter requires migrations, schemas, and transactions, the integration fixture must prepare them to test real behavior accurately.

When running the test suite, JUnit executes the inherited test methods on each subclass. Thus, the exact same "save and retrieve order" example runs for both `InMemoryOrderStore` and `JdbcOrderStore`. If an adapter returns a different result, the test class name identifies which implementation violated the contract.

## Designing Fixtures for Reliable Contract Runs

A fixture handles test environment setup and teardown. For contract tests, fixtures must be designed so the same set of examples can execute across multiple adapters.

**Create isolated state per case.** Every test should start with an empty store or its own namespace. When using a shared database, create separate schemas or identifiers and clean up data after each case.

**Manage resources.** Adapters using connections, transactions, temporary directories, or containers must release them properly. Use `@BeforeEach`/`@AfterEach`, `@BeforeAll`/`@AfterAll`, or `AutoCloseable` depending on resource lifecycles.

**Avoid order dependencies.** One test case must never assume an earlier test already saved data. The contract test suite must pass when run individually and in any order.

**Use meaningful data.** Use clear order IDs, monetary amounts, and states. Data should be varied enough to verify shared behavior without containing real personal data or secrets.

**Isolate external environments.** For adapters needing remote services, use test environments or mock servers with clear contracts. Never let an automated test suite call production services.

If adapter initialization is expensive, you may reuse the environment at the class or suite level, provided state between test cases is reset deterministically. Speed should never be traded for test independence and reliability.

## Shared Contracts Do Not Cover Every Adapter Characteristic

Adapters may possess capabilities beyond the shared contract. For instance, a database supports paginated queries, whereas a simple adapter only provides lookup by ID. Do not include pagination in the shared contract test if the port does not guarantee that feature.

Tests can be organized into layers:

| Test Layer | Contents | Run Target |
|---|---|---|
| Shared contract | Mandatory port behaviors | All adapters |
| Capability-extended contract | Behaviors guaranteed only by a subset of adapters | Adapters supporting that capability |
| Adapter-specific tests | Mappings, queries, configuration, specific error handling | One concrete adapter |
| System integration tests | Real connections, transactions, protocols, and configuration | Combined components in a test environment |

For example, if only certain adapters support date-range queries, you can define a separate capability interface like `SearchableOrderStore` and a matching test suite. Avoid weakening the shared contract or forcing unsupported adapters to emulate behavior outside their scope.

## Distinguishing Shared Contract Tests from Consumer-Driven Contract Tests

Two uses of the term "contract test" are related but not identical.

- **Shared contract test suite for internal ports:** a reusable test suite verifying that all implementations of the same internal interface or abstraction behave consistently.
- **Consumer-driven contract testing:** a service consumer defines the interactions it depends on, and the provider verifies it meets that contract. Tools like Pact often support managing and verifying contracts between consumers and providers across service boundaries.

The `OrderStoreContractTest` example above is a shared test suite for multiple port implementations inside application code. It does not automatically become a consumer-driven contract test merely because there is an interface and multiple adapters. If an application communicates with a payment service over HTTP, the team may need separate consumer-provider contract tests to verify requests/responses, schemas, and version compatibility.

Choose the tool for the boundary you need to protect. JUnit and abstract test classes fit internal contracts across adapters; Pact or similar tools fit managing communication contracts between independent services.

## Integrating Shared Contracts into the TDD Cycle

Shared contracts can be evolved alongside ports and adapters through Red–Green–Refactor:

1. **Clarify the contract:** Agree on operations, inputs, outputs, and edge cases every implementation must support.
2. **Write a contract example:** Start with one small behavior, such as saving and retrieving an order.
3. **Red:** Run the example against the adapter under development and confirm it fails because the behavior is missing or wrong.
4. **Green:** Implement just enough for the adapter to satisfy the example; re-run the contract test suite.
5. **Expand:** Add examples for not-found, updates, deletes, or error cases per contract.
6. **Refactor:** Improve adapters and fixtures while all shared tests remain green.
7. **Check other adapters:** Run the same contract suite on every implementation to catch discrepancies.

When adding a new adapter, there is no need to rewrite the shared examples. Create a subclass supplying the fixture and run the contract. If an adapter cannot meet a shared guarantee, determine whether the adapter has a bug or the port describes a contract broader than callers actually require.

## Common Mistakes

- **Testing implementation details in contract tests:** requiring all adapters to use the same SQL statements, table layouts, or algorithms. Verify outcomes and behavior through the port.
- **Putting optional capabilities into mandatory contracts:** forcing unsupported adapters to fake features. Extract separate capability interfaces.
- **Fixtures sharing state:** one test alters another test's data. Create isolated state or reset deterministically.
- **Using production data:** risks exposing personal data and makes results depend on live data. Use synthetic data in test environments.
- **Running contracts only on the in-memory adapter:** real databases or services can behave differently. Register every important adapter in the appropriate suite and add integration tests.
- **Overly vague contracts:** adapters interpret duplicate IDs, nulls, or errors differently. Clarify rules and write concrete examples.
- **Overly prescriptive contracts:** constraining implementation details so adapters become hard to replace. Specify only what callers must rely on.
- **Confusing shared contracts with consumer-driven contracts:** they cover different testing scopes. Pick tooling according to internal boundaries versus inter-service communication.
- **Ignoring resource lifecycles:** JDBC adapters or test services leak connections, transactions, or data. Close resources and clean up environments in fixtures.
- **Failing to verify new adapters:** a new class may implement the interface yet violate semantics. Run the contract suite before putting it into use.

## Contract and Adapter Review Checklist

- [ ] The port describes a capability meaningful to callers.
- [ ] Guarantees regarding inputs, outputs, state, and errors are clear.
- [ ] The contract test suite verifies only mandatory shared behavior.
- [ ] Every important adapter runs the same test suite.
- [ ] Every test case starts with deterministic state and has no order dependencies.
- [ ] Fixtures release connections, transactions, containers, or temporary directories.
- [ ] Tests do not couple to SQL, schemas, or internal adapter details unless that is the goal of a dedicated test.
- [ ] Optional capabilities have separate contracts if needed.
- [ ] Integration tests verify risks not covered by shared contract tests.
- [ ] Clear distinction is kept between internal adapter contracts and inter-service consumer-provider contracts.

## Conclusion

Shared contracts enable using a single test suite to verify that different implementations of a port all meet caller expectations. By focusing on observable outcomes, using isolated fixtures per adapter, and separating optional capabilities from mandatory contracts, the team can swap infrastructure while preserving consistent semantics. In TDD, a contract test suite provides executable examples from Red to Green and continues guarding architectural boundaries as adapters are added or refactored. Supplement it with adapter-specific tests and integration tests for properties a shared contract cannot prove.
