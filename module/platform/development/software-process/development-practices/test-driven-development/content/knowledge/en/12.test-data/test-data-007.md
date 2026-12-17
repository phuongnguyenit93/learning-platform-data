# Avoiding Shared Mutable Data and Execution-Order Dependencies

A reliable test suite must produce the exact same result whether run one case at a time, as a single class, or across the whole suite. When multiple tests mutate the same data object, share global state, or rely on outcomes created by another test, results can change depending on execution order. Such tests are often called **order-dependent tests** and can produce flaky tests.

In Test-Driven Development (TDD), fast feedback is only useful when test results are stable. Shared mutable data can cause a test to pass when run after another test yet fail when run in isolation. This lesson explains the sources of shared state, how to create independent fixtures in JUnit Jupiter, how to manage external resources, and how to detect order dependencies.

## 1. What Is Shared Mutable State?

Shared mutable state is data that multiple tests can read or modify. An object is considered shared whenever multiple test cases reference it, whether directly or through a singleton, cache, `static` variable, database, or system resource.

Common examples:

- A list, map, or business object declared `static` and mutated inside individual tests.
- A fixture created in `@BeforeAll` and then updated by multiple tests.
- A test class using `@TestInstance(PER_CLASS)` that stores mutable data in instance fields.
- A cache, singleton, or global variable retaining results from a previous run.
- Multiple tests sharing a database record, file, directory, network port, or test account.
- Tests modifying system properties, default locale, timezone, clock, or mocked service state without restoring them.

The `final` keyword only prevents reassigning the reference variable; it does not make the referenced object immutable. For instance, `static final List<String>` can still have `add`, `remove`, or `clear` called on it if the list itself is mutable.

## 2. Why Execution-Order Dependencies Cause Failures

A test should prepare its own input state, exercise the behavior to verify, and check the outcome. If it relies on data created by another test, the result is no longer independent.

Suppose two tests share a static list:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class CartTest {
    private static final List<String> cartItems = new ArrayList<>();

    @Test
    void startsWithAnEmptyCart() {
        assertTrue(cartItems.isEmpty());
    }

    @Test
    void addsAnItemToTheCart() {
        cartItems.add("SKU-1");

        assertEquals(1, cartItems.size());
    }
}
```

If `addsAnItemToTheCart` runs first, the list is no longer empty when `startsWithAnEmptyCart` runs. The second test can fail even though the cart-checking logic itself is not broken. Running `startsWithAnEmptyCart` alone in a fresh process passes. The outcome depends on the suite's execution history.

Do not fix this by forcing `startsWithAnEmptyCart` to run before `addsAnItemToTheCart`. That leaves the root cause intact and makes the suite fragile whenever other cases are added, removed, or run in parallel.

## 3. Understanding Test Instance Lifecycle in JUnit Jupiter

JUnit Jupiter defaults to the `PER_METHOD` lifecycle: creating a new instance of the test class for each test method. Thus, instance fields are normally isolated across test cases.

```java
class CartTest {
    private List<String> cartItems;

    @BeforeEach
    void setUp() {
        cartItems = new ArrayList<>();
    }

    @Test
    void startsWithAnEmptyCart() {
        assertTrue(cartItems.isEmpty());
    }

    @Test
    void addsAnItemToTheCart() {
        cartItems.add("SKU-1");

        assertEquals(1, cartItems.size());
    }
}
```

Under the `PER_METHOD` default, each test gets its own instance; `@BeforeEach` runs before each method to create fresh data. This is the right pattern for fixtures that must change per test case.

However, the `PER_METHOD` lifecycle does not isolate everything automatically. `static` variables, singletons, databases, files, and external resources can still be shared across test instances.

### Be Careful with `PER_CLASS`

When using `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, JUnit reuses one instance for all test methods in the class. Instance fields are therefore shared too:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedCartTest {
    private final List<String> cartItems = new ArrayList<>();

    @Test
    void addsFirstItem() {
        cartItems.add("SKU-1");
    }

    @Test
    void expectsAnEmptyCart() {
        assertTrue(cartItems.isEmpty());
    }
}
```

The two methods can affect each other. If you genuinely need `PER_CLASS`, reset mutable state in `@BeforeEach` or build per-test fixtures. Never rely on method execution order to clean up data.

## 4. Creating Fresh Data for Each Test Case

The easiest principle to apply is **each test owns its mutable data**. Use constructors, factories, or builders to instantiate new objects.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CartServiceTest {
    private Cart cart;
    private CartService service;

    @BeforeEach
    void setUp() {
        cart = new Cart(new ArrayList<>());
        service = new CartService();
    }

    @Test
    void addsAnItem() {
        service.add(cart, "SKU-1");

        assertEquals(List.of("SKU-1"), cart.items());
    }

    @Test
    void doesNotAddAnItemWhenTheCartIsNotEligible() {
        cart = new Cart(new ArrayList<>(List.of("BLOCKED")));

        service.add(cart, "SKU-1");

        assertEquals(List.of("BLOCKED"), cart.items());
    }
}
```

Each test has its own cart. If a test needs a different initial state, create that state right inside the test or use a parameterized factory. This helps readers see which data serves as the precondition for the behavior under test.

### Use Factories Instead of Sharing One Mutable Fixture

Factories can reduce repetitive setup while still returning fresh objects:

```java
private Order newUnpaidOrder() {
    return new Order(
        "ORDER-TEST",
        new ArrayList<>(List.of(new OrderLine("SKU-1", 2)))
    );
}

@Test
void confirmsAnUnpaidOrder() {
    Order order = newUnpaidOrder();
    order.confirm();

    assertEquals(OrderStatus.CONFIRMED, order.status());
}
```

If `newUnpaidOrder()` is called multiple times, each call must create a new `Order` and new collection. Never return the same static object that previous tests mutated.

### Share Immutable Data When Appropriate

Not all shared data is dangerous. Immutable constants can be shared safely if the objects inside are genuinely unmodifiable:

```java
private static final List<String> DEFAULT_ROLES =
    List.of("READER", "EDITOR");
```

`List.of` creates an unmodifiable list. If a test needs a mutable list, make a fresh copy:

```java
List<String> rolesForThisTest = new ArrayList<>(DEFAULT_ROLES);
```

Note that an unmodifiable collection does not automatically make its elements immutable. If a list holds mutable objects, multiple tests can still mutate the same element. Share immutable value objects or perform a deep copy appropriate to the data structure.

## 5. Using `@BeforeEach` and `@AfterEach` Properly

`@BeforeEach` prepares fresh state before each test; `@AfterEach` cleans up resources created by the test. You can use them to create directories, open resources, or restore global state.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ExportServiceTest {
    private Path outputDirectory;

    @BeforeEach
    void createOutputDirectory() throws Exception {
        outputDirectory = Files.createTempDirectory("export-test-");
    }

    @AfterEach
    void removeOutputDirectory() throws Exception {
        if (outputDirectory != null) {
            try (var paths = Files.walk(outputDirectory)) {
                for (Path path : paths.sorted(java.util.Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }

    @Test
    void writesAnExportFile() throws Exception {
        Path file = outputDirectory.resolve("report.csv");
        Files.writeString(file, "id,name\n1,Ada\n");

        assertTrue(Files.exists(file));
    }
}
```

The example illustrates creating and deleting an isolated directory for each test. In JUnit Jupiter, `@TempDir` is usually a more concise choice for temporary directories and manages lifecycle automatically:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportServiceTempDirTest {
    @Test
    void writesAnExportFile(@TempDir Path directory) throws Exception {
        Path file = directory.resolve("report.csv");
        Files.writeString(file, "id,name\n1,Ada\n");

        assertTrue(Files.exists(file));
    }
}
```

Prefer framework resource-management mechanisms when available. If you must clean up manually, ensure cleanup executes even when assertions or setup steps fail; use `try/finally` or an appropriate extension for resources that must be closed reliably.

## 6. Isolating Data in Databases and External Services

Fresh instance fields do not create a fresh database. If multiple tests share a database or the same test account, one test can leave behind records that break another test.

Common isolation strategies:

- **Unique data identifiers:** Each test generates unique IDs or keys so it never overwrites another test's records.
- **Dedicated schema or database:** Provision an isolated data area for a test, a class, or a test worker.
- **Transaction rollback:** Run the test inside a transaction and roll back afterward when both the framework and code under test support it.
- **Controlled cleanup:** Delete test data before or after each case by dedicated keys, avoiding accidentally deleting another test's data.
- **Fakes or stubs:** For unit tests, replace out-of-scope services with test doubles; reserve separate integration tests for real connections.

For example, using unique IDs prevents two tests from colliding on the same order ID:

```java
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderRepositoryTest {
    @Test
    void savesAnOrderWithItsOwnIdentifier() {
        String orderId = "test-" + UUID.randomUUID();
        Order order = new Order(orderId, /* test-specific data */);

        repository.save(order);

        assertTrue(repository.findById(orderId).isPresent());
    }
}
```

Transaction rollback is useful, yet not a cure-all for every side effect. Publishing messages to a broker, calling remote services, writing files outside the transaction, or running tasks on other threads may not roll back alongside the database. For those effects, you need fakes/stubs, isolated resource namespaces, or explicit cleanup mechanisms.

Never use a shared account or record where each test alters the password, status, or balance. If environment constraints force sharing a resource, define clear ownership, restore state, and avoid running tests that contend over that resource in parallel.

## 7. Avoiding Global State and Environment Dependencies

Some state lives outside fixtures yet still affects test results:

| State | Risk | How to control |
|---|---|---|
| `System.setProperty` | Other tests read the altered value | Save old value, restore in `finally`; use resource locks if tests run in parallel. |
| Default locale/timezone | Date and number formatting varies by machine or previous test | Pass `Locale`/`ZoneId` explicitly; if mutating defaults, restore after the test. |
| System clock | Tests depend on real time and can cross midnight or expire | Inject `Clock` and use `Clock.fixed` in tests. |
| Random | Results differ across runs | Pass a fixed seed or controllable random source. |
| Cache/static singleton | Stale data persists between tests | Isolate instances, provide reset hooks, or run tests across suitable boundaries. |
| Environment variables | Hard to change and may differ between dev machines and CI | Read configuration through an injectable abstraction; avoid implicit environment reliance unless necessary. |
| Fixed network port or file | Two tests write to the same resource | Use dynamic ports, isolated directories, and unique resource names. |

For example, instead of calling `LocalDate.now()` directly in an expiration rule, inject `Clock`:

```java
import java.time.Clock;
import java.time.LocalDate;

final class ExpirationPolicy {
    private final Clock clock;

    ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(LocalDate expiryDate) {
        return expiryDate.isBefore(LocalDate.now(clock));
    }
}
```

In tests, use a fixed point in time so outcomes do not depend on the day the test runs:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    @Test
    void marksYesterdayAsExpired() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-04-10T10:00:00Z"),
            ZoneOffset.UTC
        );
        var policy = new ExpirationPolicy(clock);

        assertTrue(policy.isExpired(LocalDate.of(2026, 4, 9)));
    }
}
```

A fixed clock eliminates dependency on real time. You can add tests for today and future dates to verify boundaries per business rules.

## 8. Parallel Execution and Shared Resources

Running tests in parallel can reduce suite duration, yet exposes contention if multiple tests modify the same resource. One test might delete a record while another reads it; two tests might write to the same file or change the same system property.

Prioritize in this order:

1. Create isolated data and resources for each test.
2. Use immutable or read-only resources whenever possible.
3. If a resource genuinely must be shared, synchronize access or use JUnit Jupiter's resource locking mechanism such as `@ResourceLock`.
4. Serialize only related tests when resources cannot be isolated; document the reason and lock scope clearly.

`@ResourceLock` can coordinate tests that declare use of a shared resource, such as system properties. Every test accessing that resource must follow the same locking convention. Locking does not replace cleanup and does not protect against other test processes running outside the current JUnit scope.

Do not turn on sequential execution for the entire suite merely to mask an order-dependent test. Doing so suppresses symptoms while lengthening run times and leaving the fixture design flaw intact.

## 9. Detecting Order-Dependent Tests

A test may pass when run alone yet fail when run with the suite. To find the root cause:

1. Run the failing test in isolation.
2. Run the whole class multiple times and observe whether outcomes vary.
3. Run the suite in a different order or enable random ordering if your build tool and project configuration support it.
4. Run tests likely sharing the same fixture, database, cache, or system property before and after the failing test.
5. Inspect `static` variables, singletons, `PER_CLASS`, test data created in `@BeforeAll`, and cleanup in `@AfterEach`.
6. Run related tests in parallel to uncover resource contention if the project supports parallel execution.

Once you locate the dependency, fix data ownership or resource lifecycles. Do not merely add `@TestMethodOrder` or number tests to enforce a fixed sequence. Ordering should only be tested when order itself is product behavior, not when a test relies on another test to set up data.

## 10. Preferred Test Design Patterns

| Pattern | How to apply | Benefit |
|---|---|---|
| Per-test Arrange | Create fresh objects and data inside the test or `@BeforeEach` | Every test has explicit initial state. |
| Factory returning fresh instances | `newOrder()`, `newCustomer()` create new objects each time | Reduces duplication without sharing mutable state. |
| Immutable fixtures | Use records/value objects and unmodifiable collections | Allows safer sharing of baseline data. |
| Test doubles | Use stubs, fakes, or mocks for out-of-scope dependencies | Controls responses and avoids calling real services in unit tests. |
| Temporary resources | Use `@TempDir`, dynamic ports, unique IDs | Prevents file, network, and data collisions. |
| Guaranteed cleanup | `@AfterEach`, `try/finally`, or JUnit extensions | Returns resources to a deterministic state after the test. |
| Injectable clock and random | Pass `Clock` or a random seed/source | Reproducible results and easy boundary checks. |

## 11. Pre-Completion Test Checklist

- [ ] The test constructs the mutable data it needs.
- [ ] No static or shared fixture readable by other tests is mutated.
- [ ] If constants are shared, the objects and inner elements are truly immutable or copied properly.
- [ ] The test does not depend on data produced by another test.
- [ ] External resources have isolated IDs, schemas, files, or namespaces when needed.
- [ ] Cleanup executes even when the test fails.
- [ ] Time, randomness, locale, and environment configuration are controlled when they affect results.
- [ ] The test passes consistently when run alone, in the suite, and in different orders.
- [ ] If a shared resource must be locked, every test accessing that resource adheres to the same mechanism.

## 12. Practice Exercise

A `ShoppingCartTest` class has two cases: one adds an item to the cart, and the other verifies a new cart is empty. Currently both share a `static final` list.

Perform the following steps:

1. Run the two tests individually and run the whole class to observe the difference when the list persists between cases.
2. Convert the mutable fixture into an instance field freshly initialized in `@BeforeEach`.
3. Write a `newCartWithItems(...)` factory returning a new cart on each call.
4. Create an immutable constant holding default SKUs and create a mutable copy whenever a test needs to modify the list.
5. Add a test that saves an order to a shared database; choose isolation via unique IDs, transaction rollback, or a dedicated schema, and explain the limitations of your choice.
6. If a test alters a system property or clock, ensure state is controlled and restored after each case.
7. Run the suite in a different order or in parallel if the environment supports it. Confirm each test remains independent.

Upon completion, explain which data can be shared safely, which data must be created fresh, and why test results no longer depend on execution order.

## Conclusion

Avoid shared mutable state by letting every test own its data and resources, creating fresh fixtures in `@BeforeEach` or factories, sharing immutable data, and controlling external dependencies such as databases, files, clocks, and system properties. An independent test must prepare its own state, verify behavior, and clean up the resources it owns. Once execution-order dependencies are gone, your TDD test suite becomes stable, capable of running individually or in parallel, and able to deliver trustworthy feedback for Red–Green–Refactor.
