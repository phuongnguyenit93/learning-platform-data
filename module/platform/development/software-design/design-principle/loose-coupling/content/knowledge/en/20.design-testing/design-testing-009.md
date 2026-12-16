# Controlling Clock, Randomness, and Environment Dependencies

A test might pass on the author's machine yet fail on CI, in another timezone, or when run in parallel. Often the cause does not lie in the business rule under test, but stems from hidden inputs: current time, random numbers, environment variables, locale, working directory, filesystem, network, or host machine configuration.

These inputs are part of the program's behavior. If code reads the system clock directly, instantiates random generators internally, or accesses global environment across many places, outcomes become unpredictable and tests depend on when, where, or in what order they run.

Loosely coupled design must make these sources of variation explicit. Business components receive time, randomness sources, and configuration through controllable contracts; the Composition Root wires real implementations; tests supply fixed values or suitable fakes. That way, identical inputs produce repeatable results while production continues using system clocks and entropy.

This lesson focuses on three dependency categories: **clock**, **randomness**, and **environment**. The goal is spotting global access, choosing sufficient abstractions, testing boundary cases, and keeping outcomes independent of the host machine.

## 1. Recognizing Hidden Inputs That Make Tests Hard to Repeat

Look at a simple expiration rule:

~~~java
final class TrialPolicy {
    boolean isExpired(Trial trial) {
        return trial.endsAt().isBefore(Instant.now());
    }
}
~~~

The result of the same test changes depending on when it runs. A trial might not be expired when the test starts, yet expire when re-run. Tests are forced to use real time or construct dates relative to the current instant, making exact reproduction difficult.

Another example:

~~~java
final class ReferenceGenerator {
    String nextReference() {
        return UUID.randomUUID().toString();
    }
}
~~~

If a test must verify the reference written to a repository, it has to know which random value was generated or check only part of the result. Depending directly on `UUID.randomUUID()` makes it hard to control collisions, formatting, or specific execution paths.

Hidden inputs commonly take these forms:

| Dependency source | Direct access example | Testing risk |
|---|---|---|
| System clock | `Instant.now()`, `LocalDate.now()` | Outcomes vary by execution time and timezone |
| Randomness | `Math.random()`, `UUID.randomUUID()` | Cannot control output sequence |
| Environment variables | `System.getenv()` | Developer machines, CI, and production differ |
| System properties | `System.getProperty()` | Tests may depend on JVM configuration |
| Default locale/timezone | `Locale.getDefault()`, `ZoneId.systemDefault()` | Formatting and dates vary across machines |
| Filesystem | `Path.of("data/file.txt")` | Depends on working directory, permissions, and OS |
| Default charset | `Charset.defaultCharset()` | Same file may be read differently |
| Network | Calling real APIs in unit tests | Slow, unstable, external service dependencies |
| Global state | Mutable singletons, static caches | Tests interfere with each other and fail in parallel |

Not every system access needs a separate interface. What is needed is identifying which inputs can alter the outcome of the rule under test and passing those inputs across an appropriate boundary.

## 2. Injecting a Clock Instead of Reading Time Directly

In Java, `java.time.Clock` is a built-in abstraction for supplying time. Instead of calling `Instant.now()` inside logic, accept `Clock` via constructor:

~~~java
final class TrialPolicy {
    private final Clock clock;

    TrialPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Trial trial) {
        return !trial.endsAt().isAfter(Instant.now(clock));
    }
}
~~~

Production can use the system clock:

~~~java
Clock systemClock = Clock.systemUTC();
TrialPolicy policy = new TrialPolicy(systemClock);
~~~

Tests can fix the instant:

~~~java
@Test
void trialIsExpiredAtItsEndInstant() {
    Instant end = Instant.parse("2026-12-01T00:00:00Z");
    Clock clock = Clock.fixed(
            end,
            ZoneOffset.UTC);

    TrialPolicy policy = new TrialPolicy(clock);
    Trial trial = new Trial(end);

    assertTrue(policy.isExpired(trial));
}
~~~

`Clock.fixed()` keeps time constant during the test. Multiple clocks with different instants can be created to verify before expiry, at expiry, and after expiry without waiting for a real clock.

### Testing Time Boundaries

A rule often needs to define precisely what happens at boundary instants:

- Before `endsAt`: is the trial still valid?
- Equal to `endsAt`: is it expired or still valid?
- After `endsAt`: what is the state transition?
- If start and end times are equal, what is the result?

Write separate tests for these cases. For example, `isBefore()` excludes equality; `!isAfter()` includes equality. Choose the comparison operator per the business contract and state it clearly in the test name.

Do not use `Thread.sleep()` to wait until a desired instant. Sleeping slows tests and depends on OS thread scheduling. Control the clock to advance time directly.

## 3. Distinguishing Calendar Time from Elapsed Duration

Not all time measurements use the same kind of clock.

**Wall-clock time** represents points on a calendar, typically using `Instant` or `ZonedDateTime`. It suits order creation dates, payment timestamps, stored expiration dates, or event timestamps.

**Elapsed time** measures duration passed within a process. For this purpose, `System.nanoTime()` is more suitable than `Instant.now()` because it uses a *monotonic clock*, is not intended to represent calendar time, and does not jump backward on system clock adjustments the way a wall clock can.

Example measuring timeout within the same process:

~~~java
long startedAt = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - startedAt;
if (elapsedNanos > timeout.toNanos()) {
    handleTimeout();
}
~~~

If duration-measuring logic needs testing, wrap the monotonic tick source behind a small contract:

~~~java
@FunctionalInterface
interface Ticker {
    long readNanos();
}

final class ElapsedTimer {
    private final Ticker ticker;
    private final long startedAt;

    ElapsedTimer(Ticker ticker) {
        this.ticker = ticker;
        this.startedAt = ticker.readNanos();
    }

    Duration elapsed() {
        return Duration.ofNanos(
                ticker.readNanos() - startedAt);
    }
}
~~~

Production can pass `System::nanoTime`; tests can use a fake ticker advancing step by step. Do not use `Clock.fixed()` to test elapsed-time timeouts if the real implementation measures with `nanoTime`.

Do not compare `nanoTime()` values across machines or persist them as long-term timestamps. They are meaningful only for measuring differences within the same process. Conversely, `Instant` can be stored and exchanged across systems, yet is not the best source for accurately measuring short operation durations.

## 4. Handling Timezones Explicitly

`LocalDate.now()` and `ZoneId.systemDefault()` can yield different results on machines in different timezones. If business logic relies on dates in a region, that timezone should be part of the contract or configuration.

For example, daily revenue reporting by business day in Vietnam:

~~~java
final class BusinessDateProvider {
    private final Clock clock;
    private final ZoneId businessZone;

    BusinessDateProvider(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    LocalDate today() {
        return LocalDate.now(clock.withZone(businessZone));
    }
}
~~~

Tests can fix an instant near UTC midnight:

~~~java
@Test
void businessDateUsesConfiguredZone() {
    Instant instant = Instant.parse("2026-12-31T17:30:00Z");
    Clock clock = Clock.fixed(instant, ZoneOffset.UTC);

    BusinessDateProvider provider =
            new BusinessDateProvider(
                    clock,
                    ZoneId.of("Asia/Ho_Chi_Minh"));

    assertEquals(
            LocalDate.of(2027, 1, 1),
            provider.today());
}
~~~

The same instant can fall on different calendar dates depending on timezone. This matters especially for daily reports, payment deadlines, delivery schedules, and age-calculation rules.

Regions with daylight saving time (DST) rules also have local times that do not exist or occur twice during clock transitions. If business logic schedules by local time, specify how gaps and overlaps are handled instead of assuming every day has 24 hours. For absolute moments, store `Instant`; for local schedules, store both local date/time and `ZoneId` according to business semantics.

Avoid relying on machine default locale or timezone for business rules. Display formatting may use user locale; business calculations require explicitly chosen timezones.

## 5. Injecting Randomness Sources for Reproducible Tests

Randomness can appear in reference generation, sampling, retry backoff, experiment assignment, or simulation algorithms. If logic calls `Math.random()` or creates `new Random()` internally, tests struggle to control the generated sequence.

In Java 17 and above, `java.util.random.RandomGenerator` can serve as the abstraction:

~~~java
final class RetryDelayPolicy {
    private final RandomGenerator random;

    RetryDelayPolicy(RandomGenerator random) {
        this.random = random;
    }

    Duration nextDelay() {
        int seconds = random.nextInt(1, 6);
        return Duration.ofSeconds(seconds);
    }
}
~~~

In production, supply an appropriate generator:

~~~java
RandomGenerator productionRandom =
        RandomGenerator.getDefault();

RetryDelayPolicy retryPolicy =
        new RetryDelayPolicy(productionRandom);
~~~

In tests, use a generator with a fixed seed:

~~~java
@Test
void retryDelayStaysWithinConfiguredRange() {
    RandomGenerator random = new Random(42L);
    RetryDelayPolicy policy = new RetryDelayPolicy(random);

    Duration delay = policy.nextDelay();

    assertTrue(delay.compareTo(Duration.ofSeconds(1)) >= 0);
    assertTrue(delay.compareTo(Duration.ofSeconds(5)) <= 0);
}
~~~

A fixed seed makes pseudo-random sequences reproducible within the same implementation and compatible environment. If a test fails on a specific generated sequence, log the seed and inputs so it can be replayed.

When exact branch testing is needed, a fake with predefined outcomes is often clearer than a seed. Fakes used in tests should verify call counts and handle exhaustion explicitly, avoiding silently returning defaults that mask bugs.

## 6. Distinguishing Pseudo-Random from Secure Random

`Random`, `SplittableRandom`, and pseudo-random generators fit simulations, algorithms, and tests needing reproducible sequences. They are not designed for generating security secrets.

For authentication tokens, password resets, session secrets, or security nonces, use a cryptographic entropy source such as `SecureRandom` or an appropriate security service. Do not swap `SecureRandom` for a fixed-seed generator to make tests easier to run; doing so risks predictable tokens if the configuration reaches production.

Token generation can be separated behind a port:

~~~java
interface TokenGenerator {
    String nextToken();
}

final class SecureTokenGenerator implements TokenGenerator {
    private final SecureRandom secureRandom;

    SecureTokenGenerator(SecureRandom secureRandom) {
        this.secureRandom = secureRandom;
    }

    @Override
    public String nextToken() {
        byte[] bytes = new byte[32];
        secureRandom.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

Use-case tests can use a fake token generator returning a known value to verify business flow. The security adapter needs separate tests for length, encoding, usage, and entropy source configuration. Do not validate cryptographic quality solely via a simple statistical unit test.

If using randomness for canary or A/B experiment assignment, define stability per user/session. Fresh random selection on every request can cause a user to flip cohorts continuously. You can use a deterministic hash over identifier and experiment salt, then persist or record the decision per experiment requirements.

## 7. Placing Environment Configuration at a Clear Boundary

Environment variables and system properties commonly configure endpoints, deadlines, feature flags, paths, or connection limits. If many classes call `System.getenv()` or `System.getProperty()` directly, configuration scatters and tests must modify global state.

Instead, read configuration at the startup boundary, validate it, and pass an immutable settings object to components that need it.

~~~java
public record OrderSettings(
        ZoneId businessZone,
        Duration reservationTimeout,
        URI paymentEndpoint,
        int maximumItems) {

    public OrderSettings {
        Objects.requireNonNull(businessZone);
        Objects.requireNonNull(reservationTimeout);
        Objects.requireNonNull(paymentEndpoint);

        if (reservationTimeout.isNegative()
                || reservationTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "reservationTimeout must be positive");
        }

        if (maximumItems < 1) {
            throw new IllegalArgumentException(
                    "maximumItems must be positive");
        }
    }
}
~~~

The use case receives already-validated values:

~~~java
final class PlaceOrderService {
    private final OrderSettings settings;

    PlaceOrderService(OrderSettings settings) {
        this.settings = settings;
    }

    void validate(PlaceOrderCommand command) {
        if (command.items().size() > settings.maximumItems()) {
            throw new TooManyItemsException();
        }
    }
}
~~~

In Spring Boot, configuration can bind into structured types using `@ConfigurationProperties`:

~~~java
@ConfigurationProperties(prefix = "orders")
public record OrderSettings(
        ZoneId businessZone,
        Duration reservationTimeout,
        URI paymentEndpoint,
        int maximumItems) {
}
~~~

The Composition Root or Spring configuration is responsible for binding and validation. Business logic does not need to know whether values came from environment variables, YAML files, system properties, or a secret manager.

### Separating Configuration from Secrets

Endpoints, timeouts, and limits are typically configuration. API keys, passwords, and private keys are secrets. Secrets must be supplied through appropriate secret management mechanisms, never logged or committed to repositories. You can inject a credential provider or pre-configured client so use cases do not read secrets directly.

### Avoiding Mutable Global Configuration

An immutable configuration object ensures each component receives a consistent set of values. If a test alters `System.setProperty()` mid-run, one class might read the old value while another reads the new value. Reading configuration once at the Composition Root prevents mixed old-and-new state.

## 8. Controlling Filesystem, Charset, and Working Directory

Relative paths such as `Path.of("data/orders.csv")` are resolved against the process's working directory. IDEs, Maven, Gradle, and CI may launch the program from different directories. Tests can therefore read the wrong file or write to unintended locations.

Pass the root directory via configuration:

~~~java
record FileStorageSettings(Path rootDirectory) {}

final class ReportFileStore {
    private final Path rootDirectory;

    ReportFileStore(FileStorageSettings settings) {
        this.rootDirectory = settings.rootDirectory();
    }

    Path pathFor(ReportId id) {
        return rootDirectory.resolve(id.value() + ".json");
    }
}
~~~

In tests, use a dedicated temporary directory:

~~~java
@Test
void reportIsWrittenUnderConfiguredRoot(@TempDir Path tempDir)
        throws IOException {
    ReportFileStore store =
            new ReportFileStore(new FileStorageSettings(tempDir));

    Path target = store.pathFor(new ReportId("R-100"));

    assertEquals(tempDir.resolve("R-100.json"), target);
}
~~~

Do not rely on the current working directory or a directory shared across tests. Each test should have its own data area and clean up afterward.

Also specify charset explicitly when reading/writing text:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        target,
        StandardCharsets.UTF_8)) {
    writer.write(content);
}
~~~

Using the machine's default charset can encode the same data differently on Windows and Linux. Similarly, number and date formatting should not rely on `Locale.getDefault()` if outputs are stored or exchanged between systems.

## 9. Isolating Network and External Services in Tests

Unit tests of business rules should not call real services. Route communication through ports or client adapters and use fakes to control responses.

~~~java
interface ExchangeRatePort {
    Money convert(Money amount, Currency target);
}

final class InvoiceService {
    private final ExchangeRatePort exchangeRates;

    InvoiceService(ExchangeRatePort exchangeRates) {
        this.exchangeRates = exchangeRates;
    }

    Money totalInCurrency(Invoice invoice, Currency target) {
        return exchangeRates.convert(invoice.total(), target);
    }
}
~~~

Unit tests can use a fake returning known exchange rates. HTTP adapters should be tested separately with a mock server or local test server to verify requests, responses, timeouts, and protocol errors.

For databases or brokers requiring real behavior verification, use isolated integration environments such as dedicated test containers. These tests are slower than unit tests, yet verify mapping, transactions, and real configuration.

Test layering:

| Test layer | Dependency source | Control mechanism |
|---|---|---|
| Unit test | Clock, randomness, config, repository port | Fixed clock, fake generator, settings object, fake repository |
| Adapter test | HTTP, filesystem, serializer | Mock server, temp directory, fixture payloads |
| Integration test | Database, broker, framework | Dedicated container or test service |
| Environment test | Environment variables, locale, OS, timezone | CI matrix and explicit runtime configuration |
| End-to-end test | System integrating multiple components | Staging environment with dedicated data and accounts |

Do not use end-to-end tests for every boundary case. Pick the lowest layer capable of proving the rule under test.

## 10. Avoiding Mutating Global State in Tests

Certain APIs allow mutating global state:

- `System.setProperty()` and `System.clearProperty()`.
- `Locale.setDefault()`.
- `TimeZone.setDefault()`.
- `System.setOut()` or `System.setErr()`.
- Static mutable fields and singleton registries.

These changes affect other tests in the same JVM. Under parallel execution, one test may read state another test just modified, causing tests to pass or fail depending on execution order.

Prefer injecting configuration, locale, zone, and output streams via constructors or parameters. If legacy APIs force mutating global state, narrow the scope, save the prior value, and restore it in `finally` or a teardown hook:

~~~java
String previous = System.getProperty("feature.mode");

try {
    System.setProperty("feature.mode", "test");
    runLegacyCode();
} finally {
    if (previous == null) {
        System.clearProperty("feature.mode");
    } else {
        System.setProperty("feature.mode", previous);
    }
}
~~~

Even with restoration, this does not make the test safe to run in parallel with other tests reading the same property. In that case, use synchronization locks, disable parallelism for that test group, or better yet, refactor so configuration becomes an explicit dependency.

Do not let one test depend on another test having run first to initialize a singleton or cache. Each test must establish its own initial state.

## 11. Testing Edge Cases of Clocks and Environments

These dependency sources commonly cause failures in cases rarely seen in ordinary data. Maintain targeted tests:

### Clocks and Calendars

- Instant exactly equal to deadline.
- Month end and month start.
- Leap years, February 29.
- Midnight rollover in the business zone.
- DST gaps and overlaps in DST-observing zones.
- Clock adjusted backward or forward while measuring elapsed time.
- Start time greater than end time due to bad data.

### Randomness

- Minimum and maximum values of valid ranges.
- Collisions of IDs or unique keys.
- Reproducible seeds when tests fail.
- Random generator called multiple times or the wrong number of times.
- Tokens unpredictable in production.
- Stable group assignment by identifier when required by business rules.

### Environment

- Missing required configuration variables.
- Malformed or out-of-range configuration values.
- Different locales.
- Different timezones.
- Paths containing spaces or Unicode characters.
- Read-only or full filesystems in integration tests.
- Network timeouts, connection refused, and invalid responses.
- Differing charsets and line endings across operating systems.

You do not need to run every combination in every unit test. Choose representative tests for each boundary, then use CI or integration suites to check important environmental differences.

## 12. Example: Testing an Order-Reservation Use Case with Hold Expiry

A use case might need current time, reservation duration, and a request ID generator:

~~~java
final class ReserveOrderService {
    private final Clock clock;
    private final TokenGenerator tokens;
    private final InventoryPort inventory;

    ReserveOrderService(
            Clock clock,
            TokenGenerator tokens,
            InventoryPort inventory) {
        this.clock = clock;
        this.tokens = tokens;
        this.inventory = inventory;
    }

    ReservationResult reserve(Order order) {
        Instant requestedAt = Instant.now(clock);
        String requestId = tokens.nextToken();

        return inventory.reserve(
                order.id(),
                order.lines(),
                requestedAt,
                requestId);
    }
}
~~~

Tests can control both sources of variation:

~~~java
@Test
void reservationUsesInjectedTimeAndRequestId() {
    Clock clock = Clock.fixed(
            Instant.parse("2026-12-11T10:00:00Z"),
            ZoneOffset.UTC);

    TokenGenerator tokens = () -> "REQ-TEST-001";
    RecordingInventoryPort inventory =
            new RecordingInventoryPort();

    ReserveOrderService service =
            new ReserveOrderService(clock, tokens, inventory);

    service.reserve(sampleOrder());

    assertEquals(
            Instant.parse("2026-12-11T10:00:00Z"),
            inventory.lastRequestedAt());

    assertEquals(
            "REQ-TEST-001",
            inventory.lastRequestId());
}
~~~

The test needs neither real-time waiting nor guessing UUIDs. If the use case includes expiration logic, another clock can test before and after expiry. If `TokenGenerator` is used for security, production must still supply an implementation backed by cryptographic entropy; fakes are strictly for tests.

The example also shows that the inventory port receives meaningful values without reading the clock or generating IDs itself. Each component can be tested independently of sources of variation.

## 13. Common Mistakes

- **Calling `Instant.now()` directly in domain policies:** test results vary with execution time.
- **Using sleep to test timeouts or expirations:** slow tests dependent on scheduler timing.
- **Using wall clocks to measure elapsed time:** system clock adjustments can make durations negative or wrong.
- **Using default timezone for business logic:** the same instant can become different dates on different machines.
- **Seeding `SecureRandom` with a fixed seed:** can make production tokens predictable.
- **Using random seeds without logging failing seeds:** makes bugs hard to reproduce.
- **Creating a new generator inside every method:** hard to control sequences and output distribution.
- **Reading env vars across many layers:** scattered configuration forcing tests to mutate global state.
- **Relying on working directory:** tests and applications read/write wrong paths when launched from different environments.
- **Using default charset:** text data can differ across operating systems.
- **Calling real APIs in unit tests:** tests depend on network, credentials, and service state.
- **Modifying `Locale` or system properties without restoring:** other tests are affected.
- **Sharing temporary directories across tests:** parallel runs cause overwrites or cross-test reads.
- **Creating interfaces for every system input:** increases abstractions without creating meaningful boundaries.

## 14. Process for Controlling Environment Dependencies

When a test is hard to reproduce or fails only on one machine, review in sequence:

1. **Identify external inputs:** time, randomness, env, locale, zone, filesystem, network, or global state.
2. **Locate direct accesses:** search for `now()`, random calls, `System.getenv`, `System.getProperty`, default locale/zone, and relative paths.
3. **Classify semantics:** is it calendar time, duration, security entropy, configuration, or an environmental resource?
4. **Pass across an appropriate boundary:** `Clock`, `Ticker`, `RandomGenerator`, `TokenGenerator`, settings objects, or filesystem/network ports.
5. **Wire real implementations at the Composition Root:** production supplies real clocks, randomness, and configuration.
6. **Supply deterministic inputs in tests:** fixed clocks, fake tickers, seeded/fake generators, explicit config, and dedicated temp directories.
7. **Test edge cases:** exact deadline instants, DST, random boundary values, missing config, timeouts, and environmental errors.
8. **Verify parallel test execution:** avoid mutable globals and shared resources; clean up state in teardown.
9. **Run on representative CI environments:** verify important locales, timezones, OSes, and configurations.
10. **Record seeds and configuration on failure:** enables exact reproduction of failing inputs.

## 15. Checklist

- [ ] Business logic does not read system clocks directly across multiple places.
- [ ] `Clock` is injected when rules depend on calendar instants.
- [ ] Measuring elapsed time uses a monotonic source such as `System.nanoTime()`.
- [ ] Business timezone is explicitly configured rather than relying on machine defaults.
- [ ] Time tests cover before expiry, at expiry, after expiry, and boundary dates.
- [ ] Pseudo-random and secure random are separated by purpose.
- [ ] Tests use fixed seeds or fake generators to reproduce outcomes.
- [ ] Security tokens and secrets use appropriate entropy sources in production.
- [ ] Environment configuration is read and validated at the startup boundary.
- [ ] Components receive immutable settings instead of reading environment variables themselves.
- [ ] Filesystem access uses explicit roots, dedicated temp directories, and explicit charsets.
- [ ] Unit tests do not call network services or production resources.
- [ ] Tests leave no lingering changes to system properties, locale, timezone, or static state.
- [ ] Tests can run independently and in parallel without sharing mutable state.
- [ ] CI checks environmental differences affecting contracts.

Controlling clock, randomness, and environment dependencies turns sources of variation into observable, controllable inputs. `Clock` lets time be fixed; injected generators make random sequences reproducible; settings and adapters isolate configuration and system resources. When production receives real implementations and tests supply deterministic inputs, test results become more stable, failures become easier to reproduce, and components depend less on the machine running them.
