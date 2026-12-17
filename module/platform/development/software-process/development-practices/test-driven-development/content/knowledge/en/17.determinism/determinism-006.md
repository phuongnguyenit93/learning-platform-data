# Isolating Global State and Shared Mutable Data

A reliable TDD test needs to produce the same result when run in isolation, alongside other tests, or in a different order. That is hard to achieve if code behavior depends on global state or mutable data accessed concurrently by multiple components. One test can mutate data that the next test unintentionally uses; as a result, the test suite flips between Green and Red even when production code has not changed.

Global state commonly appears as static variables, singletons, shared caches, system configuration, or direct access to clocks and random number generators. Shared mutable data also shows up in shared test fixtures, shared collections, test databases, or objects referenced by multiple services. These two problems often go hand in hand: widely shared state causes a change in one place to affect another without appearing explicitly in parameters or contracts.

This lesson shows how to identify hidden state, decouple mutable data from global scope, inject dependencies via constructors or parameters, isolate data within each test, and verify determinism under parallel execution. The goal is to make data and behavioral side effects explicit so TDD can deliver stable feedback.

## 1. Distinguishing Global State from Shared Mutable Data

**Global state** is data accessible from many places without being explicitly passed via parameters or an owning object. Common examples:

- Mutable static variables.
- Singletons holding active state.
- Application-wide registries or service locators.
- Static caches with insert, update, and delete operations.
- Directly read system properties or environment variables.
- System clocks, default timezones, or default locales.
- Shared random number generators.

**Shared mutable data** is an object or data source where multiple parties hold read/write access. It can be a global variable, or simply a collection passed into several classes, a shared test fixture, or a database record modified by multiple tests.

The two concepts are related but not identical:

| Case | Global? | Shared? | Primary risk |
|---|---|---|---|
| Immutable static constant | Broad access scope | Can be read in common | Usually low if truly immutable |
| Mutable static map | Yes | Yes | Other tests or components mutate data |
| Object passed to two services | Not necessarily | Yes | Both sides mutate each other's state |
| Fresh fixture created per test | No | No | Generally easy to control |
| Shared test database | Infrastructure scope | Yes | Tests overwrite or read each other's data |
| System clock called directly | Depends on global environment | Not necessarily a shared object | Outcome depends on execution time |

Not all shared data is bad. Immutable configuration, fixed lookup tables, or unmodifiable value objects can be shared safely. The problem arises when multiple parties mutate state without clear ownership and synchronization rules.

## 2. Why Hidden State Destroys Test Determinism

A test may appear to make a single method call while its result depends on data mutated earlier elsewhere.

For example, a promotion registry using a static variable:

~~~java
public final class PromotionRegistry {

    public static final Map<String, Integer> DISCOUNTS =
        new HashMap<>();

    private PromotionRegistry() {
    }
}
~~~

The first test adds a discount code to the registry:

~~~java
@Test
void registersPromotion() {
    PromotionRegistry.DISCOUNTS.put("SAVE10", 10);

    assertEquals(
        10,
        PromotionRegistry.DISCOUNTS.get("SAVE10")
    );
}
~~~

The second test assumes the registry is empty:

~~~java
@Test
void unknownPromotionIsNotAvailable() {
    assertFalse(
        PromotionRegistry.DISCOUNTS.containsKey("SAVE10")
    );
}
~~~

If the first test runs first, the second test fails. If run alone, the second test passes. Execution order has become a hidden input to the test.

Common symptoms:

- A test passes only when run alone or only when run as part of the full suite.
- Re-running multiple times produces different outcomes.
- Reordering tests makes failures appear or disappear.
- Parallel tests fail while sequential runs pass.
- One test has to call a reset or cache-clearing method on another class.
- Tests depend on system time, timezone, locale, or environment data.
- A test creates data and fails to clean it up afterward.

These are signs of test pollution: one test alters the environment used by another test. The sustainable fix is to clarify state ownership and lifetime rather than merely tweaking execution order.

## 3. Start by Identifying Who Owns the Data

Before refactoring, list mutable data and answer:

1. Which component creates the data?
2. Which component is allowed to modify the data?
3. Who needs to read that data?
4. How long does the data live: one call, one use case, one request, one session, or the entire application?
5. When a test ends, what state must be restored or discarded?
6. Do multiple tests or requests modify that data concurrently?
7. Is sharing a business requirement, or merely an implementation convenience?

A helpful rule is to place mutable data in the smallest scope that meets the requirement. Test data should belong to that test. Request state should belong to the request. Order state should belong to the aggregate or repository responsible for persisting it. Use application-wide scope only when data genuinely represents a shared resource with explicit access rules.

Do not turn every variable into a parameter or create an interface for every class. Expose dependencies that can vary behavior, time, data, or external side effects.

## 4. Share Immutable Data, Isolate Mutable Data

If multiple components only need to read the same dataset, consider sharing an immutable representation. For instance, a list of currency codes or a validated configuration table can be built once and exposed as an unmodifiable copy.

Java offers several options:

~~~java
List<String> supportedRegions =
    List.of("NORTH", "CENTRAL", "SOUTH");
~~~

For maps:

~~~java
Map<String, Integer> defaultDiscounts =
    Map.of(
        "SAVE5", 5,
        "SAVE10", 10
    );
~~~

If you need a snapshot from a mutable map:

~~~java
Map<String, Integer> snapshot =
    Map.copyOf(source);
~~~

Immutable copies prevent recipients from mutating the structure through that reference. However, keep in mind that this is a shallow copy: if the inner values are themselves mutable objects, those objects can still be mutated via another reference. Use immutable value types or create deep copies when the contract requires it.

Do not share a mutable HashMap and simply hope callers will not mutate it. If data must change over time, channel mutations through an owning component with an explicit API.

## 5. Replacing Mutable Static Variables with Dependency Injection

One way to decouple global state is to pass the data source into the object through its constructor. Instead of looking up a global registry itself, the consumer receives an interface representing what it needs.

For example, instead of reading PromotionRegistry.DISCOUNTS directly, define a promotion lookup port:

~~~java
import java.util.Optional;

public interface PromotionCatalog {
    Optional<Promotion> findByCode(String code);
}

public record Promotion(String code, int percentOff) {
}
~~~

The checkout service receives the catalog via its constructor:

~~~java
import java.math.BigDecimal;
import java.util.Optional;

public final class CheckoutService {

    private final PromotionCatalog promotions;

    public CheckoutService(PromotionCatalog promotions) {
        this.promotions = promotions;
    }

    public BigDecimal total(
        BigDecimal subtotal,
        String promotionCode
    ) {
        if (promotionCode == null || promotionCode.isBlank()) {
            return subtotal;
        }

        Optional<Promotion> promotion =
            promotions.findByCode(promotionCode);

        if (promotion.isEmpty()) {
            return subtotal;
        }

        int percentOff = promotion.get().percentOff();
        BigDecimal multiplier =
            BigDecimal.valueOf(100 - percentOff);

        return subtotal
            .multiply(multiplier)
            .divide(BigDecimal.valueOf(100));
    }
}
~~~

Production implementations can read the catalog from a database or configuration source. Unit tests can use an in-memory fake. The service does not care where the data comes from and does not depend on a static registry.

A small fake example:

~~~java
import java.util.Map;
import java.util.Optional;

final class InMemoryPromotionCatalog implements PromotionCatalog {

    private final Map<String, Promotion> promotions;

    InMemoryPromotionCatalog(Map<String, Promotion> promotions) {
        this.promotions = Map.copyOf(promotions);
    }

    @Override
    public Optional<Promotion> findByCode(String code) {
        return Optional.ofNullable(promotions.get(code));
    }
}
~~~

The fake holds an immutable snapshot of the initial data. Each test can instantiate its own catalog without affecting other tests.

## 6. Creating Isolated Data for Each Test

A core unit-testing principle is that each test creates the state it needs. Never rely on another test to initialize data.

~~~java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutServiceTest {

    @Test
    void appliesPromotionFromItsOwnCatalog() {
        PromotionCatalog catalog =
            new InMemoryPromotionCatalog(
                Map.of("SAVE10", new Promotion("SAVE10", 10))
            );

        CheckoutService service = new CheckoutService(catalog);

        BigDecimal actual = service.total(
            new BigDecimal("100.00"),
            "SAVE10"
        );

        assertEquals(
            0,
            actual.compareTo(new BigDecimal("90.00"))
        );
    }

    @Test
    void returnsSubtotalWhenPromotionDoesNotExist() {
        PromotionCatalog catalog =
            new InMemoryPromotionCatalog(Map.of());

        CheckoutService service = new CheckoutService(catalog);

        BigDecimal actual = service.total(
            new BigDecimal("100.00"),
            "UNKNOWN"
        );

        assertEquals(
            0,
            actual.compareTo(new BigDecimal("100.00"))
        );
    }
}
~~~

Each test builds a fresh catalog and service. No promotion state persists after the test finishes. If tests run in parallel, they still operate on independent data.

JUnit creates a new test instance per test method under its default PER_METHOD lifecycle. Even so, static variables, singletons, or external data sources can still be shared. The default lifecycle does not automatically isolate all application state.

## 7. Injecting Time as a Controllable Dependency

Calling Instant.now(), LocalDate.now(), or System.currentTimeMillis() directly makes results depend on execution time. Tests for promotion expiration, payment deadlines, or account lockouts can vary with the real clock.

Instead of reading system time in business logic, accept java.time.Clock:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class PromotionExpiryPolicy {

    private final Clock clock;

    public PromotionExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isActive(Instant expiresAt) {
        return clock.instant().isBefore(expiresAt);
    }
}
~~~

Tests use a fixed clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void promotionIsInactiveAtItsExpiryInstant() {
    Instant expiry = Instant.parse("2026-12-31T00:00:00Z");
    Clock fixedClock = Clock.fixed(
        expiry,
        ZoneOffset.UTC
    );

    PromotionExpiryPolicy policy =
        new PromotionExpiryPolicy(fixedClock);

    assertFalse(policy.isActive(expiry));
}
~~~

The test no longer depends on the machine's current date and time. You can create Clock.fixed for a specific instant or Clock.offset to advance time under control. Be sure to define the boundary rule clearly: does it expire at the exact instant or only strictly afterward?

Default timezone and locale are also environmental state. If business rules require a specific timezone or locale, pass them explicitly instead of relying on CI runner defaults.

## 8. Controlling Random Numbers and Auto-Generated Identifiers

Random numbers, UUIDs, or transaction codes can make tests hard to reproduce if the test does not control the generator. You can inject a Supplier or generator into the object:

~~~java
import java.util.UUID;
import java.util.function.Supplier;

public final class ReferenceGenerator {

    private final Supplier<UUID> uuidSupplier;

    public ReferenceGenerator(Supplier<UUID> uuidSupplier) {
        this.uuidSupplier = uuidSupplier;
    }

    public String nextReference() {
        return uuidSupplier.get().toString();
    }
}
~~~

The test supplies a fixed value:

~~~java
@Test
void usesProvidedReference() {
    UUID expectedId =
        UUID.fromString("123e4567-e89b-12d3-a456-426614174000");

    ReferenceGenerator generator =
        new ReferenceGenerator(() -> expectedId);

    assertEquals(expectedId.toString(), generator.nextReference());
}
~~~

For algorithms needing random numbers, pass RandomGenerator or a similar abstraction. A fixed seed helps reproduce a number sequence, yet each test should still create its own generator. If multiple tests share a single generator, the number of calls in an earlier test alters the sequence seen by later tests.

Do not neglect testing randomness simply because you use fixed seeds. Unit tests verify how code handles a known sequence of inputs; testing distribution quality or cryptographic strength requires specialized evaluation.

## 9. Avoiding Shared Mutable Fixtures Across Tests

A shared fixture can couple tests together:

~~~java
class SharedFixtureTest {

    private static final List<String> ITEMS =
        new ArrayList<>();

    @BeforeEach
    void addItem() {
        ITEMS.add("SKU-1");
    }

    @Test
    void hasOneItem() {
        assertEquals(1, ITEMS.size());
    }
}
~~~

After the first run, the list is no longer empty. Subsequent tests see more elements than expected. A better fix is creating a fresh fixture for each test:

~~~java
class IsolatedFixtureTest {

    private List<String> items;

    @BeforeEach
    void setUp() {
        items = new ArrayList<>();
        items.add("SKU-1");
    }

    @Test
    void hasOneItem() {
        assertEquals(1, items.size());
    }
}
~~~

If fixtures are large, use a factory that builds a fresh object graph for each test. Factories should take important values as parameters and have context-revealing names, such as anOrderWithTwoLines(). Avoid factories that return a mutable singleton reused across tests.

Builders or immutable sample data can be shared. Sharing how data is constructed is generally safer than sharing mutable instances themselves.

## 10. Do Not Use Global Reset as the Default Solution

A quick patch for static state is clearing data in @BeforeEach or @AfterEach:

~~~java
@BeforeEach
void resetRegistry() {
    PromotionRegistry.DISCOUNTS.clear();
}
~~~

This can serve as a transitional measure when legacy code cannot yet be refactored. However, it has limitations:

- Tests still depend on the global registry.
- A test running in parallel can mutate the registry while another test is resetting it.
- If a test fails before cleanup, leftover state may remain.
- Tests must know another class's internal details to clear data.
- New state sources can be introduced without a matching reset.

When global state cannot yet be eliminated, create an explicit test-only reset point, ensure cleanup via finally or lifecycle hooks, and disable parallel execution for the group of tests sharing that resource if necessary. This is risk mitigation, not a substitute for redefining state ownership.

Never invoke a global reset while another test is actively using the same data. Resets must be guarded by the same synchronization mechanism or a controlled sequential execution scope.

## 11. Test Database Data Must Also Be Isolated

A shared test database is a form of shared mutable state. Test A may insert an order with a hardcoded ID; test B uses that same ID and hits a conflict or reads the wrong record.

Isolation strategies include:

- Creating separate data with unique identifiers for each test.
- Using transaction rollback when all operations stay within the test transaction.
- Provisioning a separate schema or database per worker or test group.
- Deleting explicitly scoped data before/after tests when transaction rollback does not apply.
- Never relying on records created by another test.
- Isolating shared queues, buckets, or file directories per test run.

Rollback is not always sufficient. If the application opens independent transactions, emits broker messages, or calls external services, rolling back the test transaction may not undo those side effects. Use test containers, fake adapters, or isolated integration environments to control boundaries.

Under parallel testing, sharing a single database without data partitioning invites race conditions. Use per-run namespaces or isolated resources so two tests never modify the same record simultaneously.

## 12. Sharing Caches and Singletons Intentionally

Caches and singletons may legitimately need long lifetimes in an application. The issue is not banning them, but clarifying:

- Who owns the lifecycle?
- Which data is permitted to change?
- When can the cache be evicted or refreshed?
- Are reads and writes concurrency-safe?
- Can tests swap out the implementation or initialize an isolated scope?

Rather than calling a global singleton directly from every class, construct the instance at the composition root and pass it to the components that need it. Sharing scope is then decided where the application is assembled.

A cache can be placed behind an interface:

~~~java
public interface CustomerCache {
    Optional<Customer> find(String customerId);
    void put(Customer customer);
}
~~~

Tests can instantiate a fresh in-memory cache per test. Production can use a distributed cache. Services depend on the contract rather than the storage mechanism.

Thread-safe does not mean deterministic. ConcurrentHashMap protects its internal structure from corruption under concurrent thread access, yet tests can still yield different results if threads mutate data in nondeterministic order. Control data and synchronization according to the contract, rather than merely choosing a thread-safe collection.

## 13. Running Tests in Parallel Without Order Dependencies

Parallel execution reduces CI duration while exposing shared state. Before enabling parallel execution, check that:

- Each test creates its own mutable data.
- No mutable static variables are modified across tests.
- Tests sharing a database have proper namespacing or transaction isolation.
- No temporary files, network ports, or fixed queue names are contended.
- Clocks and random generators are supplied per test.
- No test depends on ordering or data created by another test.

If a resource must be shared, mark the tests requiring coordination. JUnit Jupiter provides @ResourceLock to declare tests accessing a shared resource that must be synchronized during parallel execution. Scope locks accurately, because overly broad locks negate the benefits of parallelism.

Example:

~~~java
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock("legacy-promotion-registry")
class LegacyPromotionRegistryTest {
    // Tests accessing the legacy global registry.
}
~~~

Resource locks coordinate only tests adhering to the same lock name inside JUnit. They do not lock the application outside the test runner or across separate processes. If multiple processes share a resource, system-level isolation is needed.

## 14. Using TDD to Uncover and Eliminate Hidden State

TDD can be used incrementally to untangle a global dependency:

1. Write a test describing expected behavior with isolated data.
2. Run the test alone and as part of the full suite to observe differences.
3. If the test depends on global data, locate the state source and all consumers.
4. Create a small abstraction representing the dependency, such as PromotionCatalog or Clock.
5. Pass the dependency in via constructor or parameters.
6. Create an isolated fake per test.
7. Re-run the target test and the suite to confirm order independence.
8. Refactor remaining callers to eliminate the old global access path.
9. Add integration tests for the real repository or cache implementation if needed.

~~~mermaid
flowchart TD
    A["Write test with isolated data"] --> B["Run in isolation and in full suite"]
    B --> C{"Does result depend on order?"}
    C -- "No" --> D["Keep test independent"]
    C -- "Yes" --> E["Locate global state or shared data"]
    E --> F["Inject dependency via interface/constructor"]
    F --> G["Create isolated fake or fixture per test"]
    G --> H["Re-run test and suite"]
    H --> I{"Are results stable?"}
    I -- "Yes" --> J["Refactor remaining global access paths"]
    I -- "No" --> E
    J --> K["Verify integration and parallel execution"]
~~~

You do not need a big-bang refactor across the entire system. Replace one global access path at a time, keep tests Green, and move on to the next component.

## 15. Verifying Determinism Across Multiple Execution Modes

A test passing once does not prove it is independent. Verify it in several ways:

- Run the test in isolation.
- Run the entire test class.
- Run the full suite.
- Run the suite in randomized order if the build tool supports it.
- Run repeatedly multiple times to detect intermittent failures.
- Run with parallel execution when the project enables it.
- Run in a clean CI environment rather than relying on developer-machine state.

If a test turns Red only when run alongside others, preserve the failing order or seed to reproduce it. Find the preceding test that left dirty data, unclosed resources, or unrestored configuration. Do not merely reorder tests to make the failure vanish.

Repeated runs can help spot flaky behavior, though they do not replace root-cause analysis. A randomly failing test may stem from a race condition, timeout, network hiccup, or clock issue; distinguish those causes from shared data.

## 16. Common Mistakes

**Making variables static for convenient access.** This widens sharing scope and introduces hidden coupling. Keep state inside an owning object and pass dependencies explicitly.

**Using a single mutable fixture for an entire test class.** One test can mutate data reused by later tests. Create a fresh fixture per test; share only immutable data.

**Adding resets without changing ownership.** Resets mitigate some failures but fail to stop parallel contention or new code paths bypassing cleanup. Treat resets as temporary bridges.

**Assuming thread-safe collections are sufficient.** Concurrency-safe data structures can still produce order-dependent outcomes. Define explicit synchronization rules and isolated data.

**Reading system time directly in the domain.** Tests depend on execution time and fail near time boundaries. Inject Clock and control timezones.

**Using unseeded or uncontrolled randomness.** Failures become hard to reproduce. Create isolated generators per test and log seeds when diagnosing issues.

**Sharing a database without partitioning data.** Tests read or delete one another's records. Use transactions, schemas, databases, or unique identifiers.

**Running tests only sequentially.** The suite can mask resource contention. When CI runs in parallel, verify shared resources are isolated or properly locked.

## 17. Checklist for Isolating Global State and Shared Mutable Data

Before completing a TDD change, verify:

- [ ] Mutable static variables have been identified.
- [ ] Every piece of mutable state has a clear owning component.
- [ ] Behavior-affecting dependencies are passed via constructors or parameters.
- [ ] Read-only data is shared in immutable form or as snapshots.
- [ ] Mutable fixtures are created freshly for each test.
- [ ] No test relies on data created by another test.
- [ ] Clocks, timezones, locales, and random sources are controlled when they affect outcomes.
- [ ] Caches and singletons have explicit lifecycles and mutation rules.
- [ ] Database data and external resources are partitioned or cleaned up cleanly.
- [ ] Global state resets are purely transitional and properly guarded.
- [ ] Isolated tests, full suites, and parallel runs yield consistent results.
- [ ] Thread safety and determinism are evaluated as two distinct requirements.

Isolating global state and shared mutable data clarifies who owns the data, who may modify it, and which inputs a test requires. Share immutable data, instantiate fresh state in narrow scopes, inject dependencies like Clock or repositories, and run tests across multiple execution orders. When behavior no longer depends on hidden state, Red–Green–Refactor provides far more reliable feedback and parallel test execution becomes safe.
