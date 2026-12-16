# Reducing Test Coupling Caused by Leftover State

A good test should be able to run independently, in any order, and repeatedly produce the same result when input conditions are unchanged. This is hard to achieve if one test leaves behind state that another test inadvertently uses. Leftover state can live in static variables, singletons, caches, databases, files, environment variables, message queues, or shared services.

When a test passes only after another test has already run before it, the two tests have a hidden dependency. This is a form of coupling between tests: changing execution order, running a single test in isolation, running in parallel, or running on a different machine can alter the result. Bugs of this kind typically produce flaky tests, costing the team time debugging root causes and eroding confidence in the test suite.

Reducing coupling from leftover state means designing each test with explicit data, resources, and lifecycles. The component under test should receive its dependencies from the outside, necessary state must be initialized explicitly, and anything modified during execution must be isolated or cleaned up in a controlled manner.

## 1. How Does Leftover State Couple Tests?

Suppose one test turns on a feature flag in a shared variable. Another test assumes that flag is off. If the flag-enabling test runs first, the other test fails; if run alone, it may pass. The second test's outcome no longer depends solely on data it created itself—it also depends on process history.

A test can accidentally mutate:

- **In-memory state:** static variables, singletons, global registries, caches, counters, or shared fixture objects.
- **Persisted data:** database records, files, directories, object storage, or fixed test seed data.
- **Process configuration:** system properties, environment variables, locale, timezone, or working directory.
- **External resources:** queues, topics, buckets, sandbox accounts, third-party APIs, or data in shared services.
- **Sources of nondeterminism:** system clock, random numbers, data ordering, or state created by background threads.

| Symptom | Consequence |
| --- | --- |
| Test A must run before Test B | The test suite is order-dependent |
| Running a single test passes, running the whole suite passes intermittently | Likely state leakage or resource contention |
| Tests are stable only when parallel execution is disabled | Multiple tests share mutable state |
| Rerunning the suite or restarting the IDE makes errors disappear | Process or environment state is not isolated |
| Tests use fixed IDs and data from previous runs | Stale data affects new results |

This is not merely a test-framework issue. It reflects how the application manages state and how tests establish boundaries with dependencies.

## 2. Example: A Static Variable Coupling Two Tests

Consider a simple feature flag registry:

~~~java
public final class FeatureFlags {
    private static final Set<String> enabled = new HashSet<>();

    private FeatureFlags() {}

    public static void enable(String name) {
        enabled.add(name);
    }

    public static void disable(String name) {
        enabled.remove(name);
    }

    public static boolean isEnabled(String name) {
        return enabled.contains(name);
    }
}
~~~

Two tests may look independent:

~~~java
@Test
void enablesNewCheckout() {
    FeatureFlags.enable("new-checkout");
    assertTrue(FeatureFlags.isEnabled("new-checkout"));
}

@Test
void legacyCheckoutIsUsedByDefault() {
    assertFalse(FeatureFlags.isEnabled("new-checkout"));
}
~~~

The first test mutates static state without restoring it. The second test assumes initial state without establishing that assumption itself. If execution order changes, the result changes too.

You could patch around it by clearing the flag after each test, but a better approach is to make state an injectable dependency:

~~~java
public interface FeatureFlagStore {
    boolean isEnabled(String name);
}

public final class CheckoutPolicy {
    private final FeatureFlagStore flags;

    public CheckoutPolicy(FeatureFlagStore flags) {
        this.flags = flags;
    }

    public CheckoutMode mode() {
        return flags.isEnabled("new-checkout")
                ? CheckoutMode.NEW
                : CheckoutMode.LEGACY;
    }
}
~~~

In tests, each test creates its own store:

~~~java
final class InMemoryFeatureFlagStore implements FeatureFlagStore {
    private final Set<String> enabled = new HashSet<>();

    void enable(String name) {
        enabled.add(name);
    }

    @Override
    public boolean isEnabled(String name) {
        return enabled.contains(name);
    }
}

@Test
void newCheckoutCanBeEnabled() {
    var flags = new InMemoryFeatureFlagStore();
    flags.enable("new-checkout");
    var policy = new CheckoutPolicy(flags);

    assertEquals(CheckoutMode.NEW, policy.mode());
}

@Test
void legacyCheckoutIsDefaultForAnEmptyStore() {
    var flags = new InMemoryFeatureFlagStore();
    var policy = new CheckoutPolicy(flags);

    assertEquals(CheckoutMode.LEGACY, policy.mode());
}
~~~

Each test has a fresh object graph and declares its own initial state. Constructor injection exposes the dependency explicitly, while an in-memory implementation provides an easily controlled boundary. In production, the composition root can supply an implementation backed by real configuration.

## 3. Creating Independent Data for Each Test

Each test should prepare the data it needs rather than relying on data created by another test. This pattern is commonly called arrange-act-assert:

1. **Arrange:** construct initial state and dependencies for the test.
2. **Act:** execute the behavior under test.
3. **Assert:** verify outcomes and important effects.

For example, an order test should create its own order with the right status, total, and customer. It should not assume a previous test already inserted an order with ID `ORD-100`.

Factories or builders help construct valid data:

~~~java
Order order = anOrder()
        .withStatus(OrderStatus.PENDING)
        .withTotal(Money.of(250_000, "VND"))
        .build();
~~~

Factories should create fresh objects for every test rather than returning a shared mutable fixture. You can share data-creation helpers, but you should not share a single mutable instance.

A shared fixture is helpful when it contains only immutable data. If a test might mutate a list, map, or property inside a fixture, create an independent copy or build a fresh fixture.

## 4. Isolating Database Data

A shared database is a common source of leftover state. Tests may write to the same record, share hardcoded primary keys, or depend on seed data ordering.

For example, two tests both use order ID 100:

- Test A creates the order and asserts status `PENDING`.
- Test B recreates order ID 100 with status `PAID`.
- If A's record was not deleted, Test B can hit a unique constraint error or read the wrong record.

Common isolation strategies:

| Strategy | How It Works | Considerations |
| --- | --- | --- |
| Unique IDs per test | Use UUIDs or per-test namespaces for records | Requires post-test cleanup or temporary schemas |
| Transaction rollback | Run each test inside a transaction and roll back on completion | Only isolates writes inside that transaction; separate connections or async workers may sit outside the transaction |
| Separate schema/database | Each test or worker has its own isolated data area | Costs extra resources and startup time |
| Per-suite dedicated container | Spin up a clean database for a suite run | Tests within the suite must still avoid overwriting each other's data |
| Cleanup by ownership key | Delete data created by a test using a dedicated ID or run ID | Cleanup must be safe and avoid deleting another test's data |

With relational databases, transaction rollback is very useful for integration tests. However, it does not automatically isolate all side effects. If code opens another connection, commits its own transaction, sends a message to a worker, or calls an external service, those effects can outlive the rollback.

Example using unique IDs:

~~~java
@Test
void findsAnOrderByItsId() {
    OrderId orderId = OrderId.of(UUID.randomUUID());
    Order order = anOrder().withId(orderId).build();

    repository.save(order);

    Optional<Order> found = repository.findById(orderId);

    assertTrue(found.isPresent());
    assertEquals(orderId, found.orElseThrow().id());
}
~~~

When using a real database in tests, include a matching cleanup mechanism or dedicated database/schema. Never rely on another test to delete records for you.

## 5. Cleaning Up Resources and Restoring State

A test may need to modify a shared resource because creating a fresh one per run is impractical. In that case, restore state intentionally and guarantee cleanup runs even when assertions or test steps fail.

In JUnit, lifecycle hooks can be used:

~~~java
private Locale originalLocale;

@BeforeEach
void rememberEnvironment() {
    originalLocale = Locale.getDefault();
}

@AfterEach
void restoreEnvironment() {
    Locale.setDefault(originalLocale);
}
~~~

This example saves and restores the locale. The same principle applies to system properties, timezones, or other process-wide settings. However, mutating global state remains dangerous when tests run in parallel: one test may read a value while another test is modifying it. For such settings, it is better to pass configuration directly into the component or run tests that mutate global state in an isolated process.

For temporary files, create a dedicated directory per test:

~~~java
@TempDir
Path temporaryDirectory;

@Test
void writesExportIntoItsOwnTemporaryDirectory() throws IOException {
    Path output = temporaryDirectory.resolve("orders.csv");

    exporter.export(sampleOrders(), output);

    assertTrue(Files.exists(output));
}
~~~

The framework manages the temporary directory across the test's lifecycle. This avoids two tests writing to the same fixed path in the working directory.

If managing resources manually, use constructs that guarantee closing or restoration on all paths:

~~~java
var previous = configuration.currentValue();
try {
    configuration.setValue("test-mode");
    runScenario();
} finally {
    configuration.setValue(previous);
}
~~~

Cleanup should target only resources owned by the test. Never run broad wipe commands or delete all data in a shared environment just to keep tests clean.

## 6. Isolating Clocks, Randomness, and Configuration

A test may depend on current wall-clock time, host timezone, or random numbers. These factors make outcomes difficult to reproduce.

### System Clock

Instead of reading current time directly in business logic, pass a `Clock`:

~~~java
public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Tests can supply a fixed clock:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-12-01T10:00:00Z"),
        ZoneOffset.UTC
);

var policy = new SubscriptionPolicy(fixedClock);
assertTrue(policy.isExpired(Instant.parse("2026-12-01T09:00:00Z")));
~~~

Each test picks its own point in time without depending on the host clock or waiting in real time.

### Random Numbers and Identifiers

If tested behavior depends on random values, pass a generator or supplier from outside. In tests, use a deterministic source. Avoid asserting specific values for random UUIDs unless the test only needs to check uniqueness and validity.

### Configuration

Pass configuration as immutable objects or constructor parameters. Avoid reading environment variables and system properties deep inside logic. Tests can construct custom configurations per scenario, while the real application reads the environment at the composition root and converts it into configuration objects.

## 7. Caches, Singletons, and In-Memory State

Caches or singletons can retain data across tests running in the same process. One test warms a cache while another expects an empty cache; or one test mutates a singleton and another receives the altered instance.

Several approaches help:

- Create a fresh instance per test when component lifecycle permits.
- Inject caches or registries via interfaces so tests use private implementations.
- Expose an explicit reset operation and call it in setup/teardown when global state cannot be avoided.
- Scope caches per test or per worker rather than process-wide statics.
- Clarify which tests verify cache behavior and which merely need a fake data source.

Do not wipe a global cache after every test if that cache is shared by parallel tests. A global reset can pull data out from under another running test. When testing a shared cache, isolate the process or lock the resource explicitly.

## 8. Queues, Events, and Asynchronous Work

Tests involving message brokers or async workers often suffer from leftover state such as unconsumed messages, consumer offsets, retry queues, or still-running background tasks.

Common safeguards:

- Use dedicated topics, queues, or routing keys per test or per worker.
- Attach a unique run ID and correlation ID to messages.
- Wait on completion conditions with a timeout instead of sleeping for an arbitrary duration.
- Verify the specific message belonging to the current test rather than grabbing the first message off a shared queue.
- Clean up test-created queues or namespaces on completion.
- Stop workers and close connections in teardown.
- Also test duplicate processing or late messages when those behaviors must be guaranteed.

For instance, an order test should filter events by the order ID it just created. If a test merely reads "the next event" from a shared queue, it may receive an event emitted by another test and draw the wrong conclusion.

For background tasks, tests need an observable completion signal such as a future, latch, callback, or inspection endpoint. Fixed sleeps slow tests down and still do not guarantee the task has finished.

## 9. Shared State and Parallel Test Execution

Parallel execution shortens suite runtime but exposes hidden assumptions about shared resources. Two tests might write to the same file, update the same record, change a system property, or share one sandbox account.

To support parallel execution:

- Each test generates its own IDs and resource names.
- Never share mutable objects across tests.
- Give each test its own transaction, schema, or data namespace as appropriate.
- Tests must not mutate global state simultaneously.
- External resources can be partitioned per worker.
- Cleanup deletes only resources owned by that test.

If a resource cannot be isolated and must be shared, mark that group of tests to run sequentially or use an explicitly scoped lock. This should be reserved for a boundary that genuinely cannot be partitioned, not used to mask general state coupling.

The diagram below illustrates the difference:

~~~mermaid
flowchart TB
    subgraph BAD["Not isolated"]
        A[Test A] --> S[(Shared mutable state)]
        B[Test B] --> S
        C[Test C] --> S
    end
    subgraph GOOD["Isolated per test"]
        D[Test A] --> SA[(State A)]
        E[Test B] --> SB[(State B)]
        F[Test C] --> SC[(State C)]
    end
~~~

In the isolated model, tests can run in any order or in parallel without overwriting each other's state. When you need to test interactions among multiple components sharing a resource, write a dedicated integration test with controlled scope and data.

## 10. Distinguishing Setup, Teardown, and State Reset

These three operations address distinct needs:

| Operation | Purpose | Example |
| --- | --- | --- |
| Setup | Create isolated initial state for the test | Create fake repository, config, order, and temporary directory |
| Teardown | Release resources created by the test | Close clients, stop workers, delete files or data by run ID |
| Reset | Return a shared component to a known state | Clear a cache or restore a registry in sequential tests |

Setup is the most critical foundation: each test must establish the preconditions it requires. Teardown prevents resource leaks. Reset is helpful when creating fresh instances is impossible, but it should not become an excuse to keep relying on global state in new designs.

Cleanup must remain safe when a test fails mid-execution. Use `finally`, resource scopes, or lifecycle hooks to guarantee resources close. For external data, track created resource identifiers so cleanup targets only the intended objects.

Never let Test B's teardown delete data that Test A is using. That is why sharing namespaces and using fixed IDs so often cause hard-to-reproduce failures.

## 11. How to Detect Tests Coupled via Leftover State

When facing flaky tests or tests that fail only in the full suite, investigate in order:

1. Run the failing test in isolation to check whether it sets up all required state itself.
2. Run it after suspected tests to see if an ordering relationship exists.
3. Run tests repeatedly or shuffle test order if the framework supports it.
4. Search for static variables, singletons, caches, system properties, fixed directories, hardcoded IDs, and shared external resources.
5. Check whether setup and teardown run even when assertions fail.
6. Enable controlled parallel execution to expose resource contention.
7. Identify which test creates state, which test consumes it, and which boundary is missing.

Code search can help audit risky spots such as static mutable fields, global registries, system clocks, or direct environment variable reads. However, not every static variable causes leaks: immutable constants and pure functions are generally safe. Check whether the value can change during execution.

Do not fix failures by locking down test execution order or adding arbitrary sleeps. Those workarounds mask symptoms and make the suite more fragile. Fix where state is created, shared, or cleaned up.

## 12. Common Anti-Patterns

| Anti-Pattern | Why It Causes Problems | Alternative |
| --- | --- | --- |
| Tests relying on data created by other tests | Order and execution-history dependence | Create fixtures inside each test |
| Shared mutable static variables | State outlives individual tests | Inject dependencies or create per-test instances |
| Hardcoded IDs in the database | Collisions between tests and runs | Unique IDs or separate namespaces |
| Cleanup wiping an entire shared table | May delete another test's data | Delete by run ID or use separate schemas |
| Mutating system properties without restoring | Affects subsequent tests and the process | Pass config or save/restore carefully |
| Using sleep to wait for a worker | Does not verify completion condition | Wait on a signal with a timeout |
| Serializing the entire suite to pass | Hides shared state | Isolate resources; serialize only where genuinely required |
| One shared mutable fixture | One test mutates data used by another | Create copies or fresh fixtures |

Fixing a deterministic test order can be useful to reproduce a bug during investigation, but it is not a permanent solution. A healthy suite allows running individual tests and reordering them while maintaining consistent results.

## 13. Connection Between Test Isolation and Loose Coupling

Independent tests are a sign that dependency boundaries are well designed. When a service receives its repository, clock, client, or configuration via constructor, tests can supply custom implementations and control state. This simultaneously makes explicit what the component needs to operate.

Design principles that directly support this:

- **Dependency Injection:** supply dependencies from outside rather than looking up or creating global singletons.
- **Encapsulation:** keep state inside the component that owns it and expose only necessary public operations.
- **Dependency Inversion:** business logic depends on stable contracts, letting tests swap implementations.
- **Pure functions and immutable data:** reduce side effects and eliminate many sources of mutable state.
- **Ports and adapters:** isolate databases, clocks, filesystems, brokers, or external APIs so tests can use dedicated fakes or sandboxes.

You do not need to mock every dependency. If a component is small, pure, and fast, using the real in-memory implementation can be simpler. What must be avoided are hidden dependencies or shared mutable state that prevent tests from controlling initial conditions.

## 14. Checklist for an Independent Test

Before considering a test independent, ask:

- Does the test create all the data it needs itself?
- Can the test run standalone without another test running first?
- Does it use any shared mutable objects, caches, or singletons?
- Do external resources have dedicated namespaces or identifiers?
- Are changes to configuration, locale, timezone, or clock isolated?
- Does cleanup affect only resources owned by the test?
- Can the test run repeatedly with the same outcome given the same inputs?
- Can the test run safely in parallel, or is there an explicit reason for sequential execution?
- Are async assertions awaited via completion conditions rather than fixed sleeps?
- Are dependencies passed explicitly so they can be easily swapped and controlled?

If any answer is unclear, identify which state is being shared and choose an isolation strategy matching its lifetime.

## 15. Conclusion

Leftover state creates hidden dependencies between tests. A test can fail because a previous test mutated a global variable, database records, files, caches, configuration, or message queues. Parallel execution and randomized test ordering usually bring these couplings to light.

To reduce coupling between tests, establish dedicated data for each test, pass dependencies via interfaces or constructors, use unique IDs and namespaces, isolate clocks and configuration, and clean up only owned resources. Resetting shared state should be a controlled fallback only when creating fresh instances is impossible. A test suite that is independent, repeatable, and order-agnostic is strong evidence that system components and boundaries are cleanly designed.
