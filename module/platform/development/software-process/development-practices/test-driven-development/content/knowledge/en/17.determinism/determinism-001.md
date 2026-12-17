# Identifying Time, Random Numbers, and Environment as Sources of Nondeterminism

A reliable test needs to produce the same result given the same inputs and the same controlled conditions. However, application code often reads the current time, generates random numbers, or relies on the configuration of the machine it runs on. These values can change between runs, between a developer's machine and CI, or even while a single test is executing. If they directly affect the outcome without being controlled, tests can become flaky and failures hard to reproduce.

In Test-Driven Development (TDD), sources of nondeterminism must be identified early and routed through controllable boundaries. Time can be supplied via a `Clock`, randomness can be injected through an abstraction or a deterministic seed, and environment configuration should be read at an adapter and passed into the application as explicit values. The goal is repeatable tests while production behavior still uses real time, randomness, and configuration.

The Java examples use modern APIs, including `record` (Java 16+), `Files.readString`/`Files.writeString` (Java 11+), and `RandomGenerator` (Java 17+ in the synthesis section). For projects using an older JDK, replace these APIs with regular classes, compatible I/O APIs, or `Random` according to the supported version.

## 1. Determinism and Sources of Nondeterminism

A test is deterministic when the same input conditions and the same controlled dependency state yield the same result. A test loses determinism when the result is governed by factors that vary unexpectedly or are not declared in the prepared test data.

For example, testing a `calculateTotal(items)` function is usually deterministic if the function computes solely from the input list. However, if the function also reads the system time to apply a promotion, calls `new Random()` to pick an offer, or reads an environment variable to change the tax rate, the result can differ between runs.

Three common groups of nondeterministic sources:

| Source | Values that can change | Example impact on tests |
|---|---|---|
| Time | Date, time, timezone, expiration timestamp | An expired-coupon test passes today but fails tomorrow. |
| Random numbers | Seed, generation order, UUID, token, random selection | A test picks a different element on each run. |
| Environment | Environment variables, system properties, locale, charset, directories, external services | Date formatting results or endpoint configuration differ on CI. |

Beyond these three main groups, thread scheduling, message processing order, network response timing, and shared resource state can also introduce nondeterminism. When investigating a flaky test, look for every source outside the explicit inputs of the test case.

## 2. Identifying Time as a Source of Nondeterminism

### 2.1. Implicit Ways of Reading Time

In Java, the following calls retrieve values from the system clock or system configuration at runtime:

- `Instant.now()` and `LocalDate.now()` read the current time.
- `System.currentTimeMillis()` reads the system time; `System.nanoTime()` provides a monotonic counter for measuring elapsed intervals, not calendar time.
- `ZoneId.systemDefault()` retrieves the machine's default timezone.
- `LocalDateTime.now()` uses the default clock and default timezone.

If business logic calls these APIs directly, tests struggle to determine precisely what "now" is. A test for a payment deadline might pass initially, yet produce a different result once the day rolls over or across a timezone boundary.

Risky example:

```java
import java.time.LocalDate;

final class Coupon {
    private final LocalDate expiresOn;

    Coupon(LocalDate expiresOn) {
        this.expiresOn = expiresOn;
    }

    boolean isExpired() {
        return LocalDate.now().isAfter(expiresOn);
    }
}
```

Testing `isExpired()` has to rely on the actual calendar date. Its result can change as the execution date changes, and it is hard to verify the exact expiration date boundary.

### 2.2. Injecting `Clock` to Control Time

`java.time.Clock` is the standard abstraction for supplying the current time. Pass a clock into the component that needs to know the time instead of calling `now()` directly:

```java
import java.time.Clock;
import java.time.LocalDate;

final class Coupon {
    private final LocalDate expiresOn;
    private final Clock clock;

    Coupon(LocalDate expiresOn, Clock clock) {
        this.expiresOn = expiresOn;
        this.clock = clock;
    }

    boolean isExpired() {
        return LocalDate.now(clock).isAfter(expiresOn);
    }
}
```

In production, you can pass `Clock.systemUTC()` or a clock configured with the business timezone. In tests, use `Clock.fixed()` to freeze the instant in time:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CouponTest {
    private static final Instant NOW = Instant.parse("2026-06-15T10:00:00Z");

    @Test
    void isNotExpiredOnItsExpiryDate() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        Coupon coupon = new Coupon(LocalDate.of(2026, 6, 15), clock);

        assertFalse(coupon.isExpired());
    }

    @Test
    void isExpiredAfterItsExpiryDate() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        Coupon coupon = new Coupon(LocalDate.of(2026, 6, 14), clock);

        assertTrue(coupon.isExpired());
    }
}
```

Both tests always use the exact same `NOW` instant, regardless of which day they run. Expected results are derived from the defined rule: a coupon expires only when the current date is after the expiration date. If the policy specifies expiration at the very start of the date printed on the coupon, adjust the condition and examples to match that requirement.

### 2.3. Testing Time Boundaries

Time frequently has error-prone boundaries:

- Immediately before, exactly at, and immediately after an expiration instant.
- Midnight when the calendar date changes.
- Month-end, year-end, and leap years.
- Conversions between UTC and local timezones.
- Daylight Saving Time (DST) in regions where it applies.
- Timestamps with differing second, millisecond, or nanosecond precision.

Write tests for specific instants rather than using `Thread.sleep()` to wait for time to pass. `sleep` makes tests slow, depends on thread scheduling, and still might not land at the exact point you need to verify.

If time needs to advance, you can use `Clock.offset()` to create an offset clock from a fixed base clock, or define a fake clock controllable within the test. For calendar-date business logic, pass an explicit `ZoneId` and verify the rule against the confirmed timezone.

For example, do not assume the CI machine uses the same timezone as the development machine:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = LocalDate.now(clock.withZone(businessZone));
```

The timezone must come from business policy or explicit configuration, not from the operating system default if that could alter the meaning of dates and times.

## 3. Identifying Random Numbers as a Source of Nondeterminism

### 3.1. Ways Random Data Is Generated

An application may use randomness for many purposes:

- Picking a random element from a list.
- Generating test data, reference codes, or UUIDs.
- Assigning A/B tests or selecting variants.
- Generating random backoff for retries.
- Creating security tokens or nonces.

APIs such as `new Random()`, `Math.random()`, `UUID.randomUUID()`, and `SecureRandom` should not be called implicitly inside logic where a test needs to assert a specific outcome. Each run can produce a different value. With `SecureRandom`, unpredictability is a security requirement; never weaken it in production just to make testing easier.

For example, logic that creates its own random source:

```java
import java.util.List;
import java.util.Random;

final class PrizePicker {
    String pick(List<String> prizes) {
        return prizes.get(new Random().nextInt(prizes.size()));
    }
}
```

A test cannot reliably assert a specific element because each call can choose a different one.

### 3.2. Injecting a Deterministically Seeded Random Source

If an algorithm genuinely needs pseudo-randomness, pass the random source in from the outside. You can use `java.util.Random` with a fixed seed in tests:

```java
import java.util.List;
import java.util.Random;

final class PrizePicker {
    private final Random random;

    PrizePicker(Random random) {
        this.random = random;
    }

    String pick(List<String> prizes) {
        if (prizes.isEmpty()) {
            throw new IllegalArgumentException("Prize list cannot be empty");
        }
        return prizes.get(random.nextInt(prizes.size()));
    }
}
```

In the test, supply a fixed seed:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class PrizePickerTest {
    @Test
    void choosesTheSamePrizeForTheSameSeedAndInput() {
        PrizePicker picker = new PrizePicker(new Random(12345L));

        String result = picker.pick(List.of("BOOK", "MUG", "VOUCHER"));

        assertEquals("VOUCHER", result);
    }
}
```

The expected value in the example must be verified against the Java version and random algorithm used by the project; if you want to avoid depending on the details of a pseudo-random sequence, use a fake that supplies a predetermined value. A fixed seed makes the generated sequence repeatable under a compatible algorithm and environment, but the test still depends on the number of calls and the order in which random values are consumed.

### 3.3. Using a Fake When Testing Specific Branches

If the goal is not to test the random algorithm itself but to test how the application reacts to the outcome, create a small abstraction or pass a value-providing function. A fake lets the test choose the exact output:

```java
import java.util.List;
import java.util.function.IntUnaryOperator;

final class PrizePicker {
    private final IntUnaryOperator nextIndex;

    PrizePicker(IntUnaryOperator nextIndex) {
        this.nextIndex = nextIndex;
    }

    String pick(List<String> prizes) {
        if (prizes.isEmpty()) {
            throw new IllegalArgumentException("Prize list cannot be empty");
        }
        int index = nextIndex.applyAsInt(prizes.size());
        if (index < 0 || index >= prizes.size()) {
            throw new IllegalStateException("Random source returned an invalid index");
        }
        return prizes.get(index);
    }
}
```

The test can force selecting the first or last element:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class PrizePickerFakeTest {
    @Test
    void returnsThePrizeAtTheProvidedIndex() {
        PrizePicker picker = new PrizePicker(bound -> bound - 1);

        assertEquals("VOUCHER", picker.pick(List.of("BOOK", "MUG", "VOUCHER")));
    }
}
```

This fake lets you test branches without relying on a random number sequence. In production, you can pass a lambda using `ThreadLocalRandom.current().nextInt(bound)` or a corresponding adapter. If using `SecureRandom` for tokens, create a dedicated port such as `TokenGenerator` and use a fake in unit tests; do not replace the security source with `Random` in the real application.

### 3.4. Recording Seeds in Random Data Generation Tests

Property-based testing or fuzz testing can generate many random inputs to uncover failure cases. When a case fails, record the seed and the generated data so it can be reproduced. If the framework supports seed replay, use that exact seed in the next run.

Randomness is useful for exploring the input space, but it should never make test results unexplainable. Keep a suite of explicit regression examples for discovered bugs, even when the bug was originally found through data generation.

## 4. Identifying the Environment as a Source of Nondeterminism

"Environment" encompasses all external configuration and resources that can differ between personal machines, CI runners, containers, and production.

### 4.1. Environment Variables and System Properties

Calls such as `System.getenv("PAYMENT_URL")` and `System.getProperty("feature.enabled")` read process state. If business code reads these values directly, tests become dependent on the configuration of the host machine.

Instead of reading environment variables deep inside the domain or use cases, read them at the composition root or in a configuration adapter, validate them, and pass the configuration into the components that need it:

```java
record PaymentSettings(String endpoint, boolean enabled) {
    PaymentSettings {
        if (endpoint == null || endpoint.isBlank()) {
            throw new IllegalArgumentException("Payment endpoint is required");
        }
    }
}

final class PaymentService {
    private final PaymentSettings settings;

    PaymentService(PaymentSettings settings) {
        this.settings = settings;
    }

    boolean isEnabled() {
        return settings.enabled();
    }
}
```

In tests, construct `PaymentSettings` directly with deterministic values. A separate configuration test can verify that the adapter maps environment variables to the configuration object properly. Consequently, unit tests do not need to mutate process environment variables.

### 4.2. Default Locale, Timezone, and Charset

Formatting of numbers, currency, dates, and text can change depending on the default locale, timezone, or charset:

- Decimal separators can be a period or a comma.
- Dates can be displayed in day/month/year or month/day/year order.
- Default timezone names can differ across machines.
- Default charsets can affect file reading and writing if no encoding is specified.

Pass `Locale`, `ZoneId`, and `Charset` explicitly whenever they affect the contract. For example:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

final class PriceFormatter {
    String format(BigDecimal amount, Locale locale) {
        NumberFormat format = NumberFormat.getCurrencyInstance(locale);
        return format.format(amount);
    }
}
```

The test specifies a concrete locale:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class PriceFormatterTest {
    @Test
    void formatsPriceUsingTheRequestedLocale() {
        PriceFormatter formatter = new PriceFormatter();

        String result = formatter.format(
            new BigDecimal("1234.50"), Locale.US
        );

        assertEquals("$1,234.50", result);
    }
}
```

If formatting according to Vietnamese conventions is required, pass `Locale.forLanguageTag("vi-VN")` and verify the expected output against the JDK/CLDR version supported by the project. Do not use `Locale.getDefault()` in tests if the contract requires a stable format.

When reading or writing files, specify the charset:

```java
Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);
```

This prevents results from depending on the machine's default charset.

### 4.3. Operating System, Paths, and Working Directory

Hardcoded paths like `C:\\temp\\report.csv`, separator assumptions, or working directory assumptions can cause tests to run on only one machine. Use `Path`, `Files.createTempDirectory`, or JUnit `@TempDir` to create temporary resources; do not rely on a shared global directory.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @Test
    void createsReportInTheProvidedDirectory(@TempDir Path directory)
        throws Exception {
        Path report = directory.resolve("report.csv");
        Files.writeString(report, "id,total\n1,100\n");

        assertTrue(Files.exists(report));
    }
}
```

`@TempDir` provides an isolated directory for the test, and JUnit manages cleanup. For tests that depend on file permissions or specific OS behavior, define the CI environments that must be supported and avoid assuming administrator privileges.

### 4.4. External Services and Networks

Results from HTTP, databases, DNS, brokers, or payment services can vary due to data, service health, timeouts, and network conditions. Unit tests should not call production services. Use stubs/fakes/mocks for internal logic and reserve integration/contract tests for adapters running against an appropriate test environment.

If an integration test calls a sandbox, control the endpoint, credentials, data, and cleanup. Do not let one test depend on data that someone else can modify in the same sandbox. Clearly document which networks or services a test requires so CI can be configured properly.

## 5. Routing Nondeterministic Sources Through Controllable Boundaries

A useful design pattern is to keep business logic APIs explicit: inputs contain the values the logic needs, and variable dependencies are passed via constructors or parameters. Reading the environment, system clock, and random sources stays at the edges of the application.

| Source | Avoid | Prefer |
|---|---|---|
| Time | Calling `LocalDate.now()` deep in the domain | Injecting `Clock` or passing the timestamp into the method |
| Randomness | Creating `new Random()` on every call | Injecting `Random`, `RandomGenerator`, or an appropriate abstraction/fake |
| Random IDs | Calling `UUID.randomUUID()` directly inside rules under test | Injecting `IdGenerator` or `Supplier<UUID>` |
| Configuration | Reading `System.getenv()` in every service | Reading once at the composition root and creating immutable settings |
| Locale/timezone | Using machine default values | Passing `Locale` and `ZoneId` according to the contract |
| Files | Using hardcoded paths | Passing `Path`, using `@TempDir` |
| External services | Making real HTTP calls in unit tests | Ports and test doubles; separate integration tests for adapters |

There is no need to create an abstraction for every value. If a pure function takes a `LocalDate` parameter and returns a result, passing a specific date can be simpler than injecting a `Clock`. Only inject a source when the component genuinely needs to fetch that value itself or when controlling the source provides clear value.

## 6. TDD with Time, Randomness, and Configuration

Sources of nondeterminism can be brought into the Red–Green–Refactor loop with the following workflow:

1. **Write a requirement with concrete examples:** Choose the timestamp, seed, locale, or configuration the test case needs.
2. **Identify implicit sources:** Look for `now()`, `Random`, UUIDs, `System.getenv`, default locale/timezone, and hardcoded paths.
3. **Separate the boundary:** Pass `Clock`, random source, ID generator, or settings via constructor or parameters.
4. **Red:** Write the test with deterministic data and observe it fail because the behavior being built is not yet correct.
5. **Green:** Implement just enough to satisfy the confirmed expected outcome.
6. **Refactor:** Keep business logic pure, move system access out to adapters, and clarify configuration.
7. **Check integration:** Verify in a controlled environment that adapters retrieve time, configuration, or communicate with real services properly.

For instance, for a promotional policy valid only during a time window, tests should pass a fixed clock and verify the start of the window, the end of the window, immediately before, and immediately after. Do not change expected values to match the time on the running machine.

## 7. Distinguishing Nondeterministic Tests from Genuine Flaky Bugs

Not every non-repeatable test failure is caused by randomness. Causes can be categorized for investigation:

| Symptom | Potentially related source | How to investigate |
|---|---|---|
| Passes today, fails tomorrow | Time, expiration date, run schedule | Fix the `Clock`; check boundary instants. |
| Different results every run | Random, UUID, generated data | Record the seed; inject a fake or replay the data. |
| Fails only on CI | Locale, timezone, charset, environment variables, OS | Print relevant configuration; pass configuration explicitly. |
| Fails only when run in parallel | Shared state, files, ports, database | Create isolated namespaces; control resources. |
| Fails when the network is slow | Timeouts, retries, external services | Stub in unit tests; control timeouts and sandboxes in integration tests. |

When a failure caused by random input is discovered, save the data and seed to reproduce it. When discovered due to time, save the instant and zone. When caused by environment, record non-sensitive configuration such as locale, timezone, charset, and runtime version. Never log credentials, tokens, or secrets into test logs.

## 8. Common Mistakes

| Practice | Problem | Better approach |
|---|---|---|
| Using `Thread.sleep()` to wait for a desired time | Slow and dependent on thread scheduling | Use `Clock.fixed`, `Clock.offset`, or a controllable fake clock. |
| Calling `LocalDate.now()` inside logic under test | Tests change with the actual calendar date | Inject `Clock` or pass the date in. |
| Setting a single global fixed seed for all tests | Tests may consume the random sequence in different orders | Create a separate random source per test; only share a seed intentionally. |
| Using `Random` instead of `SecureRandom` in production | Weakens security requirements | Inject a token/nonce port; fake the port in unit tests, keep the real cryptographic source in production. |
| Mutating process-wide environment variables in individual tests | Other tests can observe the change; parallel runs easily conflict | Pass settings directly; test the configuration adapter separately. |
| Relying on default locale/timezone | Results differ between dev machines and CI | Pass `Locale` and `ZoneId` explicitly. |
| Using hardcoded endpoints or files | Resource collisions and environment coupling | Use sandbox endpoints, dynamic ports, temporary directories, and unique IDs. |
| Ignoring flaky tests | Real bugs may be masked | Find the nondeterministic source, record reproduction data, and fix the root cause. |

## 9. Checklist for Writing Deterministic Tests

- [ ] The current instant is fixed or passed explicitly.
- [ ] Timezones and calendar date rules are defined according to business requirements.
- [ ] Random sources are injected, or seeds and generated data are recorded for replay.
- [ ] UUIDs, tokens, or IDs are generated across a replaceable boundary when tests need control.
- [ ] Locale, charset, and environment configuration do not depend on machine defaults.
- [ ] Test files, directories, database records, and endpoints are isolated or explicitly cleaned up.
- [ ] Unit tests do not call production services or rely on a real network.
- [ ] Tests can run in isolation and repeatedly with the same result.
- [ ] When a test fails due to generated data, time, or environment, the information needed to reproduce it is saved without leaking secrets.

## 10. Practice Exercise

A `PromotionService` applies a promotional code if the code has not expired and the user is randomly selected into an experiment group. The service also reads an environment variable to enable or disable the program.

Carry out the following:

1. Write tests for a valid promotional code, on its exact expiration date, and after expiration. Use `Clock.fixed` to set the instant.
2. Write tests for a user selected into the group and not selected into the group. Inject a random source or fake to force each outcome.
3. Create an immutable configuration object containing the enable/disable flag; write tests for the service by passing the configuration directly.
4. Propose a separate test for the adapter that reads the environment variable and maps it to the configuration.
5. Run the tests with different locales and timezones; confirm the business logic does not change when those values are not part of the contract.
6. Record the seed or instant when a data-generating test fails and demonstrate that it can be reproduced with the same data.

After completing the exercise, identify which sources of nondeterminism were routed across boundaries, which tests are deterministic unit tests, and which tests require an integration environment.

## Conclusion

Time, randomness, and environment configuration are input sources that can alter test outcomes even when business data stays the same. Identify implicit calls, route them across controllable boundaries, and supply explicit instants, seeds, locales, timezones, or settings in tests. Use adapters to connect to the real environment, fakes/stubs for unit tests, and retain enough data to reproduce failures. When sources of nondeterminism are controlled, TDD tests become repeatable and provide trustworthy feedback for Red–Green–Refactor.
