# Detecting Tests Dependent on Execution Order or Shared State

A good test should produce consistent results when run alone, alongside other tests, or in a different order. If a test only succeeds after another test has run, or fails depending on leftover data from a previous run, the test suite contains hidden dependencies.

Two common root causes are **order dependency** and **shared state**. Order dependency occurs when a test's outcome depends on what another test previously prepared, modified, or cleaned up. Shared state occurs when multiple tests read or write a mutable resource such as static variables, singletons, databases, files, caches, queues, network ports, or external accounts.

These dependencies reduce test reliability and often reflect design flaws in the application: components holding global state, unmanaged resource lifecycles, reliance on ambient environment data, or unclear boundaries. In the loosely coupled software design module, spotting these signals helps identify where components share state or rely on implicit execution ordering.

This lesson presents how to recognize order-dependent tests and shared state, distinguish valid business sequences from accidental test ordering, reproduce flaky failures, isolate fixtures and resources, control parallel execution, and design tests to catch coupling before it causes failures in CI or production.

## 1. Why Must Tests Be Independent?

An independent test sets up the data and conditions it needs for itself, executes the behavior under test, verifies outcomes, and cleans up resources it created. It does not assume another test ran beforehand to create data or modify environment state.

For example, an order-confirmation test should create a valid order and an appropriate payment within the test itself or its own fixture. The test should not assume another test already created an order with ID `ORD-1`.

### 1.1. Independence Makes Results Repeatable

When tests are independent, the same code version and input conditions yield predictable results. Tests can be run:

- alone;
- with the entire test suite;
- in reverse order;
- in random order;
- in parallel with other tests;
- repeatedly on the same machine;
- on developer machines and CI.

If outcomes change across these runs, uncontrolled state or order dependencies may exist.

### 1.2. Dependent Tests Can Hide Design Bugs

Suppose a service stores the current tenant in a static variable. Test A sets tenant to `TENANT-A`. Test B does not set a tenant yet reads data. Test B only succeeds when A has already run beforehand.

The problem does not lie only in tests. In the real application, two concurrent requests could overwrite each other's tenant. Order-dependent tests signal that state has a broader scope than its actual required lifecycle.

### 1.3. Independence Does Not Mean Every Test Checks Only One Line of Code

Integration tests or end-to-end tests can exercise multiple collaborating components and involve multiple steps. What to avoid is tests depending on side effects of another test or an uncontrolled environment.

A workflow test can create an order, pay, and confirm the order in the right business sequence within the same test. That is intentional sequencing. Another test should not have to run beforehand to create the order or hold state for that workflow.

## 2. Distinguishing Order Dependency from Business Sequencing

Not all execution ordering is faulty coupling. Many business processes have mandatory sequences: authenticating before granting authorization, creating an order before payment, or initializing data before reading.

### 2.1. Valid Sequence Inside the Behavior Under Test

For example:

~~~java
@Test
void confirmsOrderAfterPaymentCapture() {
    Order order = Order.pendingPayment();
    PaymentResult payment = PaymentResult.capturedFor(order.id());

    order.confirm(payment);

    assertThat(order.status()).isEqualTo(OrderStatus.CONFIRMED);
}
~~~

The test sets up initial state itself and invokes steps according to business rules. The sequence is part of the behavior being tested.

### 2.2. Test Order Dependency Is State Created Elsewhere

For example:

~~~java
class OrderTests {
    static Order sharedOrder;

    @Test
    void createsOrder() {
        sharedOrder = orderRepository.save(sampleOrder());
    }

    @Test
    void confirmsOrder() {
        orderService.confirm(sharedOrder.id());
        assertThat(sharedOrder.status()).isEqualTo(OrderStatus.CONFIRMED);
    }
}
~~~

`confirmsOrder` only works after `createsOrder`. If the framework changes execution order or runs the second test alone, it can fail or use stale data. The two tests are no longer two independent examples.

### 2.3. Rules for Identification

Ask:

- If only this test runs, does it create sufficient input conditions itself?
- If this test runs before another test, does the outcome change?
- If this test runs multiple times, does state accumulate?
- If run in parallel, can two tests overwrite the same resource?
- If the test suite stops mid-run, will subsequent tests still work properly?

If answers to these questions show a test needs another test to prepare state, that is a sign of order dependency.

## 3. Common Sources of Shared State

Shared state is not limited to global variables. Any mutable resource with a lifecycle broader than a test that can be observed or modified by multiple tests needs control.

### 3.1. Static Variables and Mutable Singletons

For example:

~~~java
public final class CurrentUser {
    public static String userId;
}
~~~

Or a Spring singleton holding per-request data:

~~~java
@Component
public class TenantContext {
    private String tenantId;

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String tenantId() {
        return tenantId;
    }
}
~~~

If multiple tests share the same JVM or Spring context, state can linger between tests. When running in parallel, tests can overwrite each other's values.

### 3.2. Shared Databases

Tests may share the same database, schema, and fixed identifier data. One test updating an order's status can break another test because the order is no longer in its initial state.

Signs:

- tests pass only on a freshly reset database;
- tests fail on the second run;
- duplicate key collisions;
- queries return extra records from an earlier test;
- parallel tests read data another test is currently updating.

### 3.3. Caches and Registries

Singleton caches, in-memory registries, static maps, or memoization can retain results across tests. The first test populates data; later tests receive stale data even though fixtures changed.

If caching is part of the behavior under test, tests must be able to reset it or create dedicated instances. If caching is merely an implementation detail, business tests should not depend on its global contents.

### 3.4. Files and Temporary Directories

Multiple tests writing to the same file such as `output.json` or sharing a fixed temp directory can overwrite or read each other's data. Uncleaned files also cause subsequent runs to produce different outcomes.

Create a dedicated temporary directory per test or per test class and clean up afterward.

### 3.5. Network Ports and Mock Servers

Integration tests may bind to a fixed port. If two tests start servers simultaneously, one fails to bind the port or sends requests to the wrong server.

Use OS-assigned dynamic ports, dedicated endpoints per test, or explicitly managed server lifecycles.

### 3.6. Queues, Topics, and Message Brokers

Messages from a previous test can remain in a queue. Later consumer tests receive old messages and produce wrong outcomes. Shared topics can also receive messages from parallel tests.

Use dedicated queues/topics, dedicated consumer groups, correlation IDs, and controlled cleanup. When testing replay or duplicate delivery, create message fixtures with specific identifiers.

### 3.7. Clocks, Randomness, and Environment

Tests depending on real time, timezones, locales, environment variables, current working directory, or random seeds can vary across machines and runs.

Inject `Clock`, fix timezone/locale, control random seeds, and configure environment explicitly. Avoid using current time or unrecorded random data in assertions.

### 3.8. External Accounts or Services

Payment sandboxes, email, cloud storage, or external APIs can persist state across tests. One test creating an account or transaction can affect another test. Rate limits, stale data, and unresettable state also destabilize suites.

Prefer fakes or mock servers for unit/contract tests. For integration tests requiring real sandboxes, create uniquely identified resources and clean up via supported APIs.

## 4. Signs of Order-Dependent Tests

Order dependency commonly surfaces as flaky tests: identical code sometimes passes, sometimes fails.

### 4.1. Test Passes Alone, Fails in the Full Suite

A test can pass when run standalone because the environment is clean. When running the full suite, an earlier test leaves behind data or state that breaks the test.

This is one of the clearest signs of shared state.

### 4.2. Changing Test Order Changes Outcomes

If reversing order, randomizing order, or running a different subset of tests alters outcomes, look for shared state or asymmetric setup/teardown.

Do not fix this by pinning execution order unless ordering is part of the behavior under test. Pinning order merely hides the dependency.

### 4.3. Re-Running Immediately After Failure Passes

The first test may create or partially clean state before failing; the second run sees the altered state and passes. This pattern typically points to incomplete cleanup or tests with multiple dependent states.

### 4.4. Test Fails Only Under Parallel Execution

This usually indicates two tests accessing the same resource:

- the same ID;
- the same file;
- the same cache key;
- the same account;
- the same port;
- the same mutable singleton;
- the same database record.

### 4.5. Test Fails After Running a Specific Test

If test X running earlier consistently breaks test Y, check whether:

- X modifies global state;
- X skips cleanup when assertions fail;
- X leaves background transactions or threads running;
- X updates data that Y uses;
- X alters configuration or clocks.

### 4.6. Suite Passes Locally but Fails on CI

CI may run in parallel, start with a clean database, use a different timezone, different filesystem, or execute tests in a different order. Do not assume CI is randomly broken; environmental differences expose hidden dependencies.

## 5. How to Reproduce and Isolate Failures

When an unstable test is spotted, gather evidence before fixing. A single failure alone is not enough to conclude order dependency is the cause.

### 5.1. Run the Test in Isolation

Run just the failing test without the rest of the suite:

~~~bash
./mvnw -Dtest=OrderServiceTest#confirmsOrder test
~~~

Or with Gradle:

~~~bash
./gradlew test --tests "com.example.OrderServiceTest.confirmsOrder"
~~~

If the test passes alone yet fails in the suite, look for state left behind by other tests or shared configuration.

### 5.2. Repeat the Same Test

Run the test multiple times in the same process or consecutively to catch accumulating state. Save the seed, order, and logs of the failing run so it can be reproduced.

Some test runners support reruns or random seeds. Use the runner's actual features and record the specific seed instead of simply re-running until green.

### 5.3. Run in Reverse or Random Order

If the framework supports random order, enable it in an investigative run. Once a seed triggers a failure, preserve that seed and identify the interfering test pair.

Randomizing the entire suite can slow down isolation. Bisect the test set or run individual classes to find the state-polluting group.

### 5.4. Compare Parallel and Sequential Runs

If it fails only in parallel, focus on shared resources and race conditions. If it fails only sequentially, focus on leftover state from earlier tests.

Both can coexist: tests sharing a database can be both order-dependent and racing under parallel execution.

### 5.5. Record Initial Input State

Before tests run, record or inspect:

- database/schema and fixture records;
- environment variables;
- timezone and locale;
- random seed;
- relevant cache keys;
- queue state;
- running ports and processes;
- active profile or application context;
- clock in use.

Do not log secrets or sensitive data. Capture only enough metadata to reproduce conditions.

### 5.6. Find the Interfering Test

Once you know test Y fails after test X, run:

1. X then Y;
2. Y alone;
3. Y then X;
4. X then Y after manual cleanup;
5. X and Y in parallel if supported by the runner.

Compare state before and after X. This distinguishes whether X creates needed data, X corrupts Y's state, or both contend for one resource.

## 6. Dependence on Shared Fixture Data

Fixtures are data prepared for tests. Shared fixtures can reduce duplication, yet if mutable or side-effecting, they easily create coupling.

### 6.1. Class-Level Mutable Fixtures

For example:

~~~java
class OrderServiceTest {
    private static Order order;

    @BeforeAll
    static void setup() {
        order = sampleOrder();
    }

    @Test
    void changesStatus() {
        order.confirm();
        assertThat(order.status()).isEqualTo(CONFIRMED);
    }

    @Test
    void startsPending() {
        assertThat(order.status()).isEqualTo(PENDING_PAYMENT);
    }
}
~~~

Both tests share a single instance. If `changesStatus` runs first, `startsPending` can fail.

### 6.2. Creating Fresh Fixtures for Each Test

~~~java
class OrderServiceTest {
    private Order newPendingOrder() {
        return Order.pendingPayment(
            OrderId.random(),
            sampleLines()
        );
    }

    @Test
    void changesStatus() {
        Order order = newPendingOrder();
        order.confirm(capturedPaymentFor(order));
        assertThat(order.status()).isEqualTo(CONFIRMED);
    }

    @Test
    void startsPending() {
        Order order = newPendingOrder();
        assertThat(order.status()).isEqualTo(PENDING_PAYMENT);
    }
}
~~~

A factory creates a fresh instance per test. Immutable fixture helpers or builders can be shared, but never share a mutable object across tests.

### 6.3. Builders and Object Mothers

Builders or Object Mothers help construct meaningful data:

~~~java
Order order = anOrder()
    .withStatus(PENDING_PAYMENT)
    .withTotal(Money.usd("125.50"))
    .build();
~~~

Builders should produce new objects and retain no mutated state from prior calls. Avoid singleton builders or static builders holding mutable collections.

### 6.4. Fixtures Should Not Hide Important Conditions

A helper creating a default order is convenient, yet if a test needs a specific state, express it explicitly:

~~~java
Order order = anOrder()
    .pendingPayment()
    .withCustomer(customerId)
    .build();
~~~

Avoid a global fixture with dozens of implicit values that leaves readers unsure which conditions the test relies on.

## 7. Static State, Singletons, and Caches

State scoped to the JVM or Spring context typically outlives a single test method. Prevent one test from altering state observed by another.

### 7.1. Resetting Static State

Where static state cannot yet be eliminated, tests must restore state before and after each test:

~~~java
@BeforeEach
void resetState() {
    CurrentUser.clear();
    FeatureFlags.resetToDefaults();
}

@AfterEach
void cleanupState() {
    CurrentUser.clear();
    FeatureFlags.resetToDefaults();
}
~~~

Resetting is a temporary control measure. A better design usually passes dependencies/contexts via constructors or parameters, or creates per-test instances.

### 7.2. Spring Singletons and Context Caching

The Spring test framework can cache `ApplicationContext` across tests for speed. Mutable singleton beans can persist across multiple test classes sharing the same context.

If tests mutate singleton state, you should:

- remove mutable state from services;
- use dedicated test fake beans;
- reset state via an intentional API;
- create a fresh context only when truly necessary;
- avoid relying on class execution order.

Using `@DirtiesContext` forces Spring to evict the context from cache, yet slows tests down and usually treats only the symptom. Do not use it as a default band-aid to mask every shared-state issue.

### 7.3. Caches Need Explicit Reset APIs When Under Test

If a cache itself must be tested, create dedicated instances or inject a controllable cache implementation. Avoid using reflection to mutate private fields or clear static maps in every test, as that couples tests to implementation.

### 7.4. Testing Clocks and Randomness

Instead of calling the system clock:

~~~java
Instant now = Instant.now();
~~~

inject `Clock`:

~~~java
public class ReservationService {
    private final Clock clock;

    public ReservationService(Clock clock) {
        this.clock = clock;
    }

    public boolean expired(Reservation reservation) {
        return !clock.instant().isBefore(reservation.expiresAt());
    }
}
~~~

Tests use a fixed `Clock`. Likewise, random generators or ID generators can be injected so tests control input data without relying on hidden seeds.

## 8. Isolating Databases in Tests

Databases are the most common source of shared state in integration tests. Choose isolation strategies matching the test type and system capabilities.

### 8.1. Transaction Rollback

Some test frameworks run tests inside a transaction and roll back at completion. This works well when all operations share the same transaction context.

Limitations:

- code opening a separate transaction can commit independently;
- asynchronous threads do not join the test transaction;
- message consumers may execute after the test transaction finishes;
- sequences or non-database side effects may not roll back;
- transaction-wrapped tests do not fully reflect real commit behavior.

Do not assume a transactional annotation protects every side effect.

### 8.2. Unique Data Identifiers

Each test should generate unique IDs or its own namespace:

~~~java
String testRunId = UUID.randomUUID().toString();
String customerEmail = "customer-" + testRunId + "@example.test";
~~~

This reduces collisions in parallel tests. Data still needs cleanup or placement inside temporary schemas/databases with clear lifecycles.

### 8.3. Dedicated Databases or Schemas

You can create separate databases/schemas per test class, worker, or test run. This increases isolation, though creation, migrations, cleanup, and resources must be managed.

For parallel tests, give each worker its own namespace. Avoid two workers resetting the same schema simultaneously.

### 8.4. Testcontainers or Ephemeral Databases

Dedicated database containers per test run provide production-like environments with clear lifecycles. Ensure test suites or workers do not accidentally share the same container state if tests can overwrite one another.

### 8.5. Cleanup by Resource Owner

Tests creating customers, orders, or payments must delete them via appropriate APIs or repositories. Cleanup must run even when assertions fail. Use `try/finally`, lifecycle callbacks, or auto-closeable resource abstractions.

Do not wipe shared data with broad statements like `DELETE FROM orders` in a single test's teardown while other tests are running on the same database.

### 8.6. Avoid Relying on Hard-Coded IDs

If every test uses `ORD-1`, `PAY-1`, or the same email, data collides. Generate unique identifiers per test or use controlled fixture namespaces.

## 9. Isolating Files, Queues, and External Services

Non-database resources also need explicit lifecycles.

### 9.1. Dedicated Temporary Directories

~~~java
@TempDir
Path tempDirectory;

@Test
void writesReportToTemporaryDirectory() {
    Path report = tempDirectory.resolve("report.json");
    reportWriter.write(report);
    assertThat(report).exists();
}
~~~

Each test receives its own directory. Never use a fixed output path inside the repository or a directory shared across multiple tests.

### 9.2. Queues and Message Correlation

Messages should carry event IDs, correlation IDs, or test-run IDs. Consumer tests should accept only messages belonging to the test under execution. Drain queues or create dedicated destinations after tests.

Do not purge an entire shared topic in teardown if other tests are still running.

### 9.3. Mock Servers and Dynamic Ports

Use mock servers or embedded servers with dynamically allocated ports. Tests retrieve the base URL from the server instance rather than hard-coding `localhost:8080`.

Close servers and connections when tests end. If a test opens a server in static setup, clarify whether it is intentionally shared or risks conflicts.

### 9.4. External Sandboxes

When testing against real sandboxes:

- create resources tagged with test-run identifiers;
- use dedicated test accounts and credentials;
- respect rate limits;
- track resource IDs for cleanup;
- avoid real customer data;
- handle failed cleanups gracefully;
- do not assume sandboxes reset instantaneously.

## 10. Parallel Execution and Race Conditions Between Tests

Parallel testing shortens CI runtime but exposes shared state and resource collisions.

### 10.1. Race Conditions in Tests

Suppose two tests update the same order:

1. Test A reads status `PENDING`.
2. Test B reads the same status `PENDING`.
3. A confirms the order.
4. B cancels the order based on stale data.

Outcomes depend on execution timing. Unless tests are explicitly designed to test concurrency, they must not share the same order ID.

### 10.2. Separating Data and Resources by Worker

When running in parallel:

- each test has its own IDs;
- each worker has its own schema or namespace if needed;
- files and queues do not share names;
- ports are dynamically assigned;
- fakes and mocks do not inadvertently share mutable state;
- singletons remain stateless or are safely reset.

### 10.3. Synchronize Only When Testing Concurrency

If the goal is testing race conditions in the application, create intentional contention using barriers, latches, or coordination primitives. Do not use arbitrary sleeps hoping two threads overlap.

Conceptual example:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Runnable action = () -> {
    ready.countDown();
    await(start);
    service.confirm(orderId);
};

executor.submit(action);
executor.submit(action);
ready.await();
start.countDown();
~~~

Concurrency tests require assertions on invariants and contention outcomes. They differ from test suites accidentally sharing data.

### 10.4. Do Not Fix Every Flaky Test by Disabling Parallelism

Disabling parallelism may temporarily reduce collisions, yet leaves order dependencies intact. One test may still rely on an earlier test to prepare state.

Restrict parallelism only for clear resource or environmental reasons. Prioritize isolating state and resources so tests can run independently.

## 11. Responsible Setup and Teardown

Setup prepares input conditions; teardown releases resources. Both need clear scope and order.

### 11.1. Setup Should Create Needed State, Not Rely on History

Good setup creates its own fixture:

~~~java
@BeforeEach
void setUp() {
    order = orderRepository.save(newPendingOrder());
}
~~~

Risky setup looks up an arbitrary record created by an earlier test:

~~~java
@BeforeEach
void setUp() {
    order = orderRepository.findByStatus(PENDING_PAYMENT)
        .get(0);
}
~~~

The test may pick up the wrong record or become order-dependent.

### 11.2. Teardown Must Run Even When Tests Fail

If a test creates external resources, use cleanup mechanisms guaranteed to execute:

~~~java
ResourceHandle handle = resourceFactory.create();
try {
    exercise(handle);
} finally {
    handle.close();
}
~~~

Framework lifecycle callbacks must also ensure cleanup does not depend on assertions passing.

### 11.3. Do Not Clean Up Too Broadly

Teardown should delete only resources owned by the test. Do not wipe the entire database, purge all queues, or clear global caches if other tests may be using them.

### 11.4. Cleanup Must Not Mask the Primary Failure

If a test fails on an assertion and cleanup also fails, preserve both pieces of information. Do not silently swallow cleanup errors completely, as resource leaks can break subsequent tests.

## 12. Distinguishing Flaky Tests from Contract-Driven Non-Determinism

A test may yield varying results because the system is asynchronous or eventually consistent. Not every discrepancy is shared-state coupling.

### 12.1. Eventual Consistency

After emitting an event, a read model may not update immediately. A test checking instantaneously may fail depending on timing.

Instead of a fixed sleep:

~~~java
Thread.sleep(1000);
assertThat(readModel.find(orderId)).isPresent();
~~~

wait on the condition with a bounded timeout:

~~~java
await()
    .atMost(Duration.ofSeconds(3))
    .untilAsserted(() ->
        assertThat(readModel.find(orderId)).isPresent()
    );
~~~

Waiting on conditions reflects the asynchronous contract. Timeouts prevent tests from hanging forever.

### 12.2. Clocks and Latency

Tests relying on real time can fail when CI is slow or runs in a different timezone. Inject `Clock` and fix timestamps to test time rules. For real integration tests, use sensible timeouts and completion conditions.

### 12.3. Randomized Tests

Randomized tests need reproducible seeds. On failure, log the seed and inputs. Do not keep changing the seed until passing without investigating.

### 12.4. Probabilistic Tests

A load test or statistical test may produce results following a distribution. Define meaningful thresholds and sample sizes. Do not use probabilistic tests to verify deterministic logic without controlling randomness and environment.

## 13. Tools for Detecting Order Dependency

Frameworks and build tools can help rerun, reorder, or parallelize tests.

### 13.1. JUnit 5

JUnit 5 by default should not be treated as a guarantee that test methods run in source order. Method ordering or random ordering can be enabled for specific purposes, yet if tests routinely require ordering, that signals a design review is needed.

Example configuring random order:

~~~java
@TestMethodOrder(MethodOrderer.Random.class)
class OrderServiceTest {
    // tests should remain independent
}
~~~

A fixed seed can reproduce a specific ordering when supported by the framework configuration.

### 13.2. Maven Surefire and Gradle

Build tools can run tests by class, fork JVMs, or execute in parallel. Exact configuration depends on versions and plugins. When investigating:

- record the exact command and options used;
- distinguish method order, class order, and fork order;
- check whether tests run in the same JVM or separate processes;
- inspect logs to see which worker or fork ran each test.

Running every test in a separate JVM can mask static state between test classes, yet does not solve shared data in databases, files, or sandboxes.

### 13.3. Random Order and Seeds

Random ordering is a detection technique, not a solution. When a failure surfaces, save the seed and reproduce it before fixing.

### 13.4. Rerunning Flaky Tests

Reruns can help gather evidence about instability, yet should never become an acceptance criterion. A test passing on retry may still be masking a real bug.

## 14. Classifying and Prioritizing Severity

Not all shared state carries the same risk. Evaluate scope and impact.

| Symptom | Risk | Resolution direction |
|---|---|---|
| Shared immutable fixture | Low | Keep if free of side effects |
| Shared mutable builder | Medium | Create fresh builder per test |
| Static variable mutated across tests | High | Eliminate or reset/isolate |
| Fixed database record IDs | High under parallelism | Unique IDs, dedicated schemas, or cleanup |
| Shared queue without message filtering | High | Dedicated destinations, correlation IDs |
| Test depends on prior method | High | Combine into intentional scenario or self-setup |
| Test depends on real time | Medium to high | Inject `Clock`, await conditions |
| Tests share real sandbox account | Varies | Namespaces, quotas, and cleanup |

### 14.1. Prioritize Fixing Root Causes

Typical priority order:

1. eliminate global mutable state;
2. create isolated fixtures and resources;
3. inject dependencies and clocks;
4. establish clear lifecycles and cleanup;
5. limit shared infrastructure;
6. restrict parallelism only when the environment genuinely cannot be isolated.

### 14.2. When Is Sequential Test Flow Intentional?

Some test scenarios require multiple consecutive steps to verify a workflow. In that case, keep the steps inside one test or a scenario runner with its own isolated state.

To test migrating from state A to B to C, model it as one explicit scenario. Do not split it into three test methods sharing state and relying on implicit ordering.

## 15. Comprehensive Example: Order Tests Affected by Shared State

Suppose `OrderServiceTest` uses a Spring context and a singleton holding the current customer:

~~~java
@Component
public class CurrentCustomer {
    private CustomerId customerId;

    public void set(CustomerId id) {
        customerId = id;
    }

    public CustomerId get() {
        return customerId;
    }
}
~~~

Test A sets customer A. Test B assumes the default customer is B without resetting it. When A runs before B, test B reads A.

### 15.1. How to Detect

- running B alone: passes or fails depending on context state;
- running A then B: B fails;
- running B then A: may pass;
- running in parallel: non-deterministic outcomes;
- logging `currentCustomer` before and after each test.

### 15.2. Fixing Application Design

Replace the mutable singleton with explicit dependencies:

~~~java
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    public List<Order> forCustomer(CustomerId customerId) {
        return orders.findByCustomer(customerId);
    }
}
~~~

`CustomerId` is passed from the request or use case. The service holds no global user state.

### 15.3. Fixing Tests

~~~java
@Test
void returnsOrdersForRequestedCustomer() {
    CustomerId customerA = CustomerId.random();
    CustomerId customerB = CustomerId.random();
    orderRepository.save(orderFor(customerA));
    orderRepository.save(orderFor(customerB));

    List<Order> result = service.forCustomer(customerA);

    assertThat(result)
        .allMatch(order -> order.customerId().equals(customerA));
}
~~~

The test creates its own data and passes the customer ID explicitly. It does not depend on state set by other tests.

### 15.4. Parallel Testing

Run the same test with different customer IDs and confirm no data leaks across tests. If sharing a database, each test needs its own IDs and queries must scope strictly to the owner.

## 16. Comprehensive Example: Queue Test Receiving Stale Messages

Suppose multiple tests share a queue named `order-events`. Test A emits `OrderConfirmed` yet its consumer misses it before the test ends. Test B starts and waits for an `OrderConfirmed` event; it receives A's message and passes even though B's behavior emitted no event.

### 16.1. Signs

- test B passes when run after A;
- test B fails when run alone;
- test B receives an event whose order ID does not belong to it;
- results change when consumer concurrency changes.

### 16.2. Isolation Approaches

- create a dedicated queue/topic per test run if supported by the broker;
- attach a unique correlation ID or aggregate ID;
- have the consumer test wait only for messages belonging to that test;
- clean up messages or destinations;
- wait for consumer completion before ending the test.

### 16.3. Right Assertions

Tests must assert that the event carries the correlation ID and aggregate ID matching the test's command—not merely check "there is a message in the queue."

## 17. Process for Investigating Order-Dependent or Shared-State Tests

When a test suite is unstable, follow this sequence:

1. **Record symptoms:** which test fails, in which environment, and whether parallelism is enabled?
2. **Run standalone:** determine whether the test works on its own.
3. **Run repeatedly:** check for accumulating state or time/randomness factors.
4. **Reorder:** use a random seed or reverse order to surface dependencies.
5. **Compare sequential vs. parallel:** distinguish order coupling from races/resource collisions.
6. **Inventory resources:** statics, singletons, DB, caches, files, ports, queues, clocks, and external services.
7. **Locate interfering test:** identify what an earlier test changed.
8. **Audit setup/teardown:** ensure creation and cleanup match the right scope.
9. **Fix root cause:** eliminate shared mutable state or provision isolated resources.
10. **Replay the old seed:** confirm the original failure is resolved.
11. **Run the suite multiple ways:** standalone, full suite, randomized, and parallel if supported.
12. **Monitor CI:** ensure no flaky tests or cleanup leaks remain.

## 18. Review Checklist

Before accepting a test or test suite, ask:

- [ ] Does the test create all input conditions it needs?
- [ ] Can the test run alone without another test?
- [ ] Can the test run repeatedly without accumulating state?
- [ ] Are mutable fixtures freshly created per test?
- [ ] Are there static variables or mutable singletons?
- [ ] Does Spring context caching retain state from earlier tests?
- [ ] Are database IDs, files, ports, queues, and cache keys shared?
- [ ] Does cleanup run even when the test fails?
- [ ] Does cleanup delete only resources owned by the test?
- [ ] Are clocks, timezones, locales, and random seeds controlled?
- [ ] Does the test give consistent results when reordered?
- [ ] Can the test run in parallel or have explicit resource constraints?
- [ ] Are messages filtered by event ID/correlation ID?
- [ ] Do async tests await conditions instead of using fixed sleeps?
- [ ] Do concurrency tests use intentional synchronization?
- [ ] Are logs sufficient to reproduce flaky tests without leaking secrets?

## 19. Key Takeaways

- Order dependency occurs when a test relies on another test running earlier to prepare or alter state.
- Shared state includes statics, singletons, databases, caches, files, ports, queues, clocks, randomness, and external services.
- Tests passing standalone yet failing in the suite, changing outcomes on reorder, or failing only in parallel are signals to investigate.
- Valid business sequences belong inside a single scenario; do not share state across separate test methods.
- Mutable fixtures and external resources should be privately created, uniquely identified, and cleaned up within scope.
- Injecting `Clock`, random generators, and dependencies puts test conditions under control.
- Transaction rollbacks do not automatically undo side effects in threads, queues, or external systems.
- Random ordering and reruns are detection tools, not root-cause fixes.
- Isolating tests exposes design coupling and makes CI results more trustworthy.

When every test owns its own data and resources, results no longer depend on the suite's execution history. Remaining bugs become easier to reproduce, and global state or unclear resource boundaries in the application are caught sooner.
