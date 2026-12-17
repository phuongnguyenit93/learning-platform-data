# Limiting Shared Setup Data Across Test Cases

In the **Test Structure** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, each test case must be able to run independently and produce the same result whether run alone, with the full suite, or in a different order. Setup data (test fixtures) creates initial state for tests, but sharing mutable fixtures across multiple cases can create hidden dependencies, causing tests to pass sometimes and fail other times.

The key principle is to share immutable data when doing so simplifies tests, while mutable data should be created separately for each case or restored to a deterministic state before each run. In JUnit 5, it is important to understand test instance lifecycles, how to use `@BeforeEach` and `@BeforeAll`, and the impact of external resources such as databases, files, and environment variables.

## Setup Data and Test Independence

A fixture is the data and objects that must be prepared to run a test. For instance, when testing shopping cart functionality, a fixture might include a customer, two products, and an already created cart.

An independent test case must define its own input state and verify its own outcome. It should not depend on whether another case ran before it, added data, or restored state.

For example, the following two tests share a product list:

~~~java
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductCatalogTest {
    private static List<String> products;

    @BeforeAll
    static void setUpCatalog() {
        products = new ArrayList<>(List.of("Notebook", "Pen"));
    }

    @Test
    void startsWithTwoProducts() {
        assertEquals(2, products.size());
    }

    @Test
    void removesPenFromCatalog() {
        products.remove("Pen");

        assertEquals(1, products.size());
    }
}
~~~

The list is created once in `@BeforeAll` and shared across the entire class. If `removesPenFromCatalog` runs first, `startsWithTwoProducts` will fail because only one item remains in the list. If execution order changes, the outcome can change accordingly. The first test has come to depend on state mutated by the second test.

This is a sign of sharing mutable state. The flaw is not in the assertion, but in how data is prepared: the fixture outlives its needed scope, allowing one case to alter the inputs of another.

## Share Immutable Data, Create Separate Mutable Data

Not all shared data is dangerous. You can share constants, configurations, or immutable objects if no test case can modify them.

For example, a list of product names used only as reference data can be declared as:

~~~java
private static final List<String> DEFAULT_PRODUCT_NAMES =
    List.of("Notebook", "Pen");
~~~

`List.of` creates a list whose elements cannot be added or removed. Sharing such an immutable list does not introduce state mutations between cases.

However, distinguish between shallow immutability and deep immutability. A structurally unmodifiable list can still contain mutable objects. If an element has setters or mutable internal state, a test case can still affect another case through that element.

| Data Type | How to Share | Notes |
|---|---|---|
| String, numeric, or enum constants | Can be shared | Has no mutable state |
| Immutable list containing immutable values | Generally safe | Elements must also be immutable |
| Record containing only immutable values | Can be shared | Records do not automatically make inner mutable objects immutable |
| Objects with setters or mutable collections | Should be created separately per case | One case can mutate another case's state |
| Connections, transactions, or external resources | Lifecycle must be managed explicitly | Must be closed, rolled back, or given separate namespaces |

If a test needs to modify a list, create a separate mutable copy for each case:

~~~java
private List<String> products;

@BeforeEach
void setUp() {
    products = new ArrayList<>(DEFAULT_PRODUCT_NAMES);
}
~~~

On each test run, `products` is a new list. Adding, removing, or reordering elements in one case does not affect the original data or any other case.

## Understanding Test Instance Lifecycle in JUnit 5

By default, JUnit 5 uses the `PER_METHOD` lifecycle: each test method runs on a new instance of the test class. Therefore, instance fields are reinitialized with each new instance. However, static fields, external resources, and objects stored in shared areas can still persist across multiple cases.

Example:

~~~java
class CartTest {
    private final List<String> items = new ArrayList<>();

    @Test
    void addsItem() {
        items.add("Notebook");
        assertEquals(1, items.size());
    }

    @Test
    void startsEmpty() {
        assertEquals(0, items.size());
    }
}
~~~

With JUnit 5's default lifecycle, each method runs on a new instance, so the instance list `items` is created fresh. The two tests do not share this list.

If the class is configured as `PER_CLASS`, JUnit uses one instance for all test methods in the class. In that case, instance fields can retain state across cases:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

import java.util.ArrayList;
import java.util.List;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedInstanceCartTest {
    private final List<String> items = new ArrayList<>();

    @Test
    void addsItem() {
        items.add("Notebook");
    }

    @Test
    void expectsEmptyCart() {
        // Result depends on whether addsItem has already run.
    }
}
~~~

With `PER_CLASS`, you must proactively reset fixtures before each case or design the test class so it holds no shared mutable state. Do not rely on execution order to clean up data.

## Using `@BeforeEach` for Per-Case Fixtures

`@BeforeEach` runs before each test method. It is usually the right place to create mutable objects that require the same initial state.

Fixing the product catalog example:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductCatalogTest {
    private List<String> products;

    @BeforeEach
    void setUp() {
        products = new ArrayList<>(List.of("Notebook", "Pen"));
    }

    @Test
    void startsWithTwoProducts() {
        assertEquals(2, products.size());
    }

    @Test
    void removesPenFromCatalog() {
        products.remove("Pen");

        assertEquals(1, products.size());
    }
}
~~~

Each case starts with two products, regardless of how another case modified its own list. The setup stays close to the test class and clearly shows the initial state.

Fixture creation can be placed in helper methods when multiple tests need the same data structure. Ensure the helper method returns a new object on every call rather than returning a mutable object stored in a static field.

## When Should `@BeforeAll` Be Used?

`@BeforeAll` runs once before the tests in a class. It suits expensive initialization that does not mutate across cases, such as loading an immutable dataset or starting a shared service with an explicitly managed lifecycle.

With the default `PER_METHOD` lifecycle, a `@BeforeAll` method usually must be static. If using `@TestInstance(PER_CLASS)`, it can be an instance method.

Do not place per-case mutable data in `@BeforeAll` just to save a few lines of setup. If one case mutates that data, other cases may receive unexpected state. When sharing an expensive resource is truly necessary, share the underlying resource and create separate data or transactions for each case.

For example, you can share an immutable configuration object:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PricingServiceTest {
    private PricingRules rules;

    @BeforeAll
    void loadRules() {
        rules = PricingRules.standard();
    }
}
~~~

If `PricingRules` is immutable, tests can read it concurrently. If it is mutable, make a copy or restore its state before each case.

## Using Factories or Builders to Create Fresh Data

When fixtures are complex, repeating many initialization lines makes tests hard to read. You can use a factory or test data builder to produce consistent data while still allocating fresh objects.

Example:

~~~java
final class OrderMother {
    static Order standardOrder() {
        return new Order(
            "ORDER-100",
            new ArrayList<>(List.of(
                new OrderLine("Notebook", 2),
                new OrderLine("Pen", 1)
            ))
        );
    }
}
~~~

Each call to `standardOrder()` creates a new `Order` and a new list of order lines. A test can modify the order's line list without affecting orders in other cases.

~~~java
class OrderTest {
    @Test
    void canRemoveLineFromOrder() {
        Order order = OrderMother.standardOrder();

        order.removeLine("Pen");

        assertEquals(1, order.lines().size());
    }

    @Test
    void standardOrderContainsTwoLines() {
        Order order = OrderMother.standardOrder();

        assertEquals(2, order.lines().size());
    }
}
~~~

Factory names should express business state, such as `standardOrder`, `orderWithTwoItems`, or `customerWithActiveMembership`. Avoid an overly generic factory with multiple boolean parameters like `createOrder(true, false, true)`; such calls are hard to read and easily produce invalid combinations.

With a test data builder, you can provide valid default values and allow overriding the properties relevant to the behavior under test. The builder should still construct a new object on each `build()` call.

## Share Only Truly Common Setup

A test class may have shared data, yet not every case needs all of it. If `@BeforeEach` constructs many objects, invokes multiple services, or prepares a large data graph for every case, execution time increases and each test's purpose becomes harder to see.

Split fixtures according to need:

- Use small factory methods for frequently needed objects.
- Create special-case data directly inside the test that needs it.
- Separate groups of tests with very different setups into distinct classes when that clarifies scope.
- Do not pre-create many objects that the test does not use.
- Do not put complex business logic into setup; if behavior needs verification, call the public API or production factory.

For example, testing order pricing does not require creating an account, shipping address, and payment history if those details do not affect the calculation. The smaller the fixture, the easier it is to locate failure causes.

## Managing External Data and Resources

Test isolation is not only about fields in the test class. Databases, filesystems, queues, environment variables, network ports, and external services can all create shared state.

### Databases

If multiple tests share a database, they may read or write the same records. One test deleting data can cause another case to fail.

Common isolation approaches:

- Create isolated data with unique identifiers for each case.
- Run each case inside a transaction and roll it back after completion if supported by the application and test suite.
- Use a separate schema or database per worker or test group.
- Clean up data created by the case itself in teardown.
- Avoid depending on ordering or pre-existing record counts from a previous run.

Transaction rollback does not always isolate every side effect. Operations that send messages, call other services, or run over a separate connection may fall outside the rolled-back transaction. Understand the actual transaction boundaries.

### Filesystem

Use a separate temporary directory for each case and delete it after completion. In JUnit 5, `@TempDir` can provide a temporary directory to tests:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportToTemporaryDirectory() throws Exception {
        Path report = tempDir.resolve("report.txt");

        new ReportWriter().write(report, "completed");

        assertTrue(report.toFile().exists());
    }
}
~~~

Do not write to the same fixed file inside the project directory across multiple cases. If two tests run in parallel, they may overwrite or delete each other's files.

### External Services

For unit tests, use stubs, fakes, or mocks to control external service responses. Each case should have its own test double if it records calls or holds state. Do not share a mutable mock across cases because the interaction history from a previous case can affect the assertions of a later case.

When real connectivity needs testing, use integration tests with explicitly managed resources and isolated data. Close connections, stop containers, or delete resources in appropriate teardown.

## Setup and Teardown Must Be Symmetric

Each case needs a clear starting state and a way to release the resources it created. In JUnit 5, `@BeforeEach` typically creates fixtures, while `@AfterEach` can close or clean up resources after the case.

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ConnectionTest {
    private TestConnection connection;

    @BeforeEach
    void setUp() {
        connection = TestConnection.open();
    }

    @AfterEach
    void tearDown() {
        if (connection != null) {
            connection.close();
        }
    }

    @Test
    void canReadFromConnection() {
        // Act and assert behavior.
    }
}
~~~

Prefer `try-with-resources` when a resource implements `AutoCloseable`, because the closing scope is visible right where it is used:

~~~java
@Test
void readsFromTemporaryConnection() throws Exception {
    try (TestConnection connection = TestConnection.open()) {
        // Act and assert behavior.
    }
}
~~~

Do not use a blanket teardown method to wipe all data in a shared environment. It might delete data belonging to other tests or people working in that environment. Clean up only the resources created by the current case.

## Parallel Test Execution and Global State

When a test suite runs in parallel, bugs caused by sharing mutable state appear more clearly. Two cases may simultaneously modify a static variable, write to the same file, or update the same record.

The preferred solution is per-case data and resource isolation:

- Each case creates its own mutable objects.
- Each case uses its own key or temporary directory when interacting with external resources.
- Do not use mutable static variables to hold intermediate test results.
- Do not rely on execution order or arbitrary wait times.
- Use JUnit's resource locking mechanism only when a global resource genuinely cannot be isolated and access must be coordinated.

A lock can prevent two cases from accessing the same resource simultaneously, but it does not automatically clean fixtures between runs. If state is not reset, results can still depend on which case ran earlier.

## Recognizing Signs of Excessive Data Sharing

Signs that cases depend on a shared fixture include:

- A test passes when run alone but fails when run with the entire class.
- Results change when parallel execution is enabled or disabled.
- One "data initialization" case must run before another case.
- The test class has many mutable static fields.
- Tests share an object with setters or mutable collections.
- Adding a new test causes old tests to fail even though production code did not change.
- Setup or teardown deletes data that another case also uses.

When encountering unstable failures, run cases individually, run the class in different orders if tooling supports it, and inspect fixtures and external resources. Do not rush to add sleep times or change execution order to mask symptoms. Find which state is shared and who can mutate it.

## Common Mistakes When Organizing Fixtures

- **Putting all data into `@BeforeAll`:** mutable fixtures live too long and are easily mutated by multiple cases.
- **Sharing objects to save initialization:** cases mutate each other's state.
- **Confusing `final` with immutable:** the reference cannot change, but the referenced object may still be mutable.
- **Factories returning the same instance:** the factory name suggests creating a new object while actually returning a shared instance.
- **Overly large setup:** every case has to prepare unrelated resources.
- **Overly broad teardown:** may affect other tests or data outside the current case's scope.
- **Relying on execution order:** hides dependencies instead of eliminating them.
- **Sharing stateful mocks or fakes:** call history or data from an earlier case lingers.

## Review Checklist for Every Test Class

- Each case can run independently and produce deterministic results.
- Mutable fixtures are created fresh or reset before every case.
- Shared data is genuinely immutable, including all nested elements.
- `@BeforeAll` contains only shared initialization with an appropriate lifecycle.
- `@BeforeEach` creates the initial state for each case.
- Factories or builders return new objects with valid default values.
- External resources are isolated, closed, or rolled back within the right scope.
- Teardown cleans up only data created by the current case.
- Tests do not depend on execution order and can run in parallel if configured.
- When a case fails, the error can be reproduced without running another case beforehand.

Limiting shared setup data makes each test a reliable example of behavior. Share immutable values, allocate fresh mutable data, manage fixture lifecycles with appropriate hooks, and isolate external resources. When one case cannot alter another case's inputs, the test suite becomes more stable, easier to parallelize, and delivers fast, clear TDD feedback.