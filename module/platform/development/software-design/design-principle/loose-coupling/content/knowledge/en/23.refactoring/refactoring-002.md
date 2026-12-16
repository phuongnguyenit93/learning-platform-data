# Adding Characterization Tests Before Changing Structure

**Chapter:** Refactoring  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

When refactoring a running system, the main difficulty is often not rewriting a class or splitting packages. The difficulty is determining exactly what the current system does and which parts of its behavior callers rely on. Legacy code may contain undocumented business rules, edge-case handling accumulated over years, data formats read by other systems, or side effects that operations depend on. If you change the structure before understanding those behaviors, a seemingly safe refactor can accidentally alter results.

**Characterization testing** is the practice of writing tests to record the observable behavior of an existing implementation. Tests help answer: given specific inputs and state, what results does the system return, what data does it modify, what messages does it emit, and how does it interact with dependencies? Once a baseline exists, the team can change the structure step by step and re-run tests to detect differences.

Characterization testing is especially useful when a system lacks tests, has incomplete documentation, contains hard-to-read code, or has many dependencies. It provides a safety net for improving encapsulation, introducing ports for dependencies, extracting adapters, and reducing coupling. However, a test recording current behavior does not by itself prove that behavior is right. The team must distinguish behavior confirmed as a contract to preserve from anomalous behavior that needs fixing per a business decision.

## 1. What is characterization testing?

A typical test starts from requirements or specifications: given input X, the system must return result Y. Characterization testing starts from the existing implementation: given input X, what result does the system actually return?

For example, business documentation might only state "inner-city orders qualify for free shipping above a certain threshold," while legacy code may:

- use different thresholds by zone;
- calculate the fee based on the total before or after discounts;
- handle unrecognized zone codes with a default fee;
- round amounts on each line item rather than at the end of the invoice;
- return `null` in a missing-data case;
- apply a long-standing exception for a specific customer group.

Characterization tests record these actual outcomes before changing how the code is organized. Once tests run stably, the team can extract pricing logic out of the controller or swap implementations while still checking the observed cases.

### 1.1. Differences between characterization tests and specification tests

| Aspect | Characterization test | Specification/acceptance test |
|---|---|---|
| Starting point | Running behavior | Requested rule |
| Question | "What does the system currently do?" | "What should the system do?" |
| Initial outcome | May record quirks or bugs | Must reflect accepted behavior |
| Primary goal | Protect baseline during structural changes | Verify the system meets requirements |
| Usage | Before and during refactoring | Feature development, bug fixing, and business validation |

Both types of tests can coexist. Once current behavior is understood and confirmed, the team can turn important cases into specification tests with names and assertions expressing business rules. Remaining characterization tests help catch unexplained differences during the transition.

### 1.2. Why test before changing structure?

Ideally, refactoring changes internal structure while preserving observable behavior. Without a baseline, the team has no reliable evidence to distinguish:

- differences accidentally introduced by refactoring;
- bugs that already existed before refactoring;
- intentionally requested behavior changes;
- differences caused by data, environment, or uncontrolled dependencies.

Characterization tests provide a comparison baseline before code changes. They do not eliminate all risk, but they make differences easier to detect, reproduce, and discuss.

## 2. Choose the right behavior to capture

Do not try to write tests for every line of legacy code. Start with behavior that matters to callers and is at risk of being affected by restructuring.

Questions to answer:

- Who calls this component and what do they observe?
- Which inputs represent important business branches?
- What results are returned or persisted?
- Are any events, emails, payments, files, or side effects produced?
- How does the system react when data is missing, invalid, or in an unusual state?
- Which dependencies could cause results to vary by time or environment?
- Which behaviors are relied upon by documentation or external consumers?

### 2.1. Prioritize by risk

A practical approach is to prioritize flows that:

1. affect money, access permissions, critical data, or business state;
2. are used by many consumers;
3. have many conditional branches or hard-to-understand rules;
4. are modified frequently;
5. depend on SDKs, databases, filesystems, or external services;
6. are hard to recover if changes cause production failures.

A pure helper that only formats strings is less critical than a payment flow or order state transition. Test areas with high change risk and high impact first.

### 2.2. Start at public entry points

Prefer calling public methods, application services, or APIs that callers actually use. Testing through entry points reveals the combined behavior of collaborating classes.

If a test has to call private methods, read private fields, or mutate internal state via reflection, the test may be targeting the wrong boundary. A private helper only needs to be tested indirectly through the public behavior of the component that owns it.

When no seam exists to control a dependency, you may need to introduce a small observation or injection point before writing tests. Keep this change minimal and controlled; do not start with a major redesign and then call those tests a baseline.

## 3. Example: capturing legacy shipping fee calculation behavior

Suppose the system has a legacy service for calculating shipping fees. Documentation only gives a high-level description, while the running implementation is as follows:

```java
public class LegacyShippingFeeService {
    public BigDecimal calculate(String zone, BigDecimal subtotal) {
        if (subtotal == null) {
            return new BigDecimal("45000");
        }

        if ("CITY".equals(zone)) {
            if (subtotal.compareTo(new BigDecimal("500000")) >= 0) {
                return BigDecimal.ZERO;
            }
            return new BigDecimal("25000");
        }

        if ("REMOTE".equals(zone)) {
            return new BigDecimal("65000");
        }

        return new BigDecimal("45000");
    }
}
```

We do not yet know whether `subtotal == null` returning 45,000 is a valid rule or an old bug. Before editing, record the exact current results:

```java
class LegacyShippingFeeServiceCharacterizationTest {
    private final LegacyShippingFeeService service =
        new LegacyShippingFeeService();

    @Test
    void cityOrderBelowThresholdPaysStandardCityFee() {
        assertThat(service.calculate("CITY", new BigDecimal("499999")))
            .isEqualByComparingTo("25000");
    }

    @Test
    void cityOrderAtThresholdHasNoShippingFee() {
        assertThat(service.calculate("CITY", new BigDecimal("500000")))
            .isEqualByComparingTo("0");
    }

    @Test
    void remoteZoneUsesRemoteFee() {
        assertThat(service.calculate("REMOTE", new BigDecimal("100000")))
            .isEqualByComparingTo("65000");
    }

    @Test
    void unknownZoneUsesFallbackFee() {
        assertThat(service.calculate("UNKNOWN", new BigDecimal("100000")))
            .isEqualByComparingTo("45000");
    }

    @Test
    void nullSubtotalUsesCurrentFallbackBehavior() {
        assertThat(service.calculate("CITY", null))
            .isEqualByComparingTo("45000");
    }
}
```

These tests describe the current implementation, including the potentially suspicious null case. Do not automatically treat that result as the right business rule. Note cases needing confirmation from the owner or authoritative documentation.

### 3.1. Decide which behavior to keep after recording the baseline

Suppose the product owner confirms:

- `CITY` is free from 500,000 upward;
- `REMOTE` always charges 65,000;
- unrecognized zones must be rejected;
- subtotal is required and must not be null.

In that case, the two tests for `unknown zone` and `null subtotal` capture legacy behavior rather than desired behavior. You can keep them in a temporary characterization test suite to make differences explicit, then update them into new specification tests expecting validation errors. That change is an intentional bug fix, not pure refactoring.

Document clearly in the pull request or refactoring notes which cases are preserved, which cases change per business decision, and why. This prevents the team from accidentally legitimizing a bug just because old tests pass.

## 4. Capture behavior via input and output examples

A useful characterization test typically has a case-descriptive name and assertions on observable outcomes.

### 4.1. Choose meaningful input sets

For a fee calculation function, the input set should include:

- each currently supported zone group;
- just below, right at, and just above the threshold;
- zero amounts and valid boundary values;
- null or missing data;
- unknown zone codes;
- uppercase/lowercase or whitespace if inputs can currently contain them.

You do not need to enumerate every possible amount endlessly. Pick values at points where branching conditions change the result.

### 4.2. Use parameterized tests for similar cases

```java
@ParameterizedTest
@CsvSource({
    "CITY, 499999, 25000",
    "CITY, 500000, 0",
    "CITY, 500001, 0",
    "REMOTE, 100000, 65000",
    "SUBURB, 100000, 45000"
})
void recordsCurrentShippingFeeBehavior(
    String zone,
    String subtotal,
    String expectedFee
) {
    var actual = service.calculate(zone, new BigDecimal(subtotal));

    assertThat(actual).isEqualByComparingTo(expectedFee);
}
```

Parameterized tests clarify the behavior table and make it easy to add edge cases without repeating boilerplate. If a case has distinct meaning or requires separate setup, an independent test with a clear name may be more readable.

### 4.3. Do not check only return values

A use case can produce side effects observable by callers or other systems. Verify what belongs to the contract:

- which record is saved and in what state;
- which event is published and what meaningful payload it carries;
- whether an email or notification is queued;
- whether a reservation is created or released;
- which file is written with what key and metadata;
- which error is returned when a dependency rejects.

Do not verify every internal method call. Only verify interactions that are meaningful to the contract, such as not publishing `OrderConfirmed` when reservation fails.

## 5. Capture complex output with a golden master

For systems with large responses, reports, or complex generated content, writing individual assertions can be time-consuming. You can save representative outputs as a baseline, commonly called a golden master or approval/snapshot test.

For example, a JSON report can be captured as follows:

```java
@Test
void recordsCurrentMonthlyStatementShape() throws Exception {
    var statement = legacyStatementService.generate(fixedRequest());

    var normalized = normalizeVolatileFields(statement);
    assertThat(normalized).isEqualTo(readFixture("monthly-statement.json"));
}
```

Golden masters are useful when outputs have many fields and formatting rules. However, they can freeze random data or unwanted bugs if fixtures are not reviewed.

### 5.1. Normalize unstable data

Before comparing snapshots, you can normalize:

- auto-generated timestamps;
- random UUIDs;
- element order if order is not part of the contract;
- temporary paths or environment-specific hostnames;
- trace/correlation fields that change on every run.

Only normalize fields that callers are not allowed to rely on. If invoice line ordering or timestamps are part of the contract, do not strip them from snapshots just to make tests pass easily.

### 5.2. Review fixtures like code

When a golden master changes, inspect the diff and ask:

- Which field changed and why?
- Is this difference caused by refactoring, fixture data, or a requirement change?
- Can consumers observe this change?
- Were any sensitive fields accidentally recorded into the fixture?
- Does the fixture contain too much data, making review hard to understand?

Never blindly accept bulk snapshot updates. A large diff can hide important changes.

## 6. Create seams to control external dependencies

Legacy code often calls databases, HTTP clients, filesystems, static utilities, or the system clock directly. This makes tests hard to reproduce because results depend on the environment.

A **seam** is a point where behavior or a dependency can be substituted without rewriting the entire component. While preparing for refactoring, seams help tests run repeatably with controlled data and dependencies.

For example, instead of calling system time directly:

```java
public class ExpirationService {
    public boolean isExpired(Instant expiresAt) {
        return Instant.now().isAfter(expiresAt);
    }
}
```

you can use Java's built-in `Clock`:

```java
public class ExpirationService {
    private final Clock clock;

    public ExpirationService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
```

Test with fixed time:

```java
@Test
void recordsExpirationAtTheBoundary() {
    var fixedTime = Instant.parse("2026-12-11T10:00:00Z");
    var service = new ExpirationService(
        Clock.fixed(fixedTime, ZoneOffset.UTC)
    );

    assertThat(service.isExpired(fixedTime.minusSeconds(1))).isTrue();
    assertThat(service.isExpired(fixedTime)).isFalse();
    assertThat(service.isExpired(fixedTime.plusSeconds(1))).isFalse();
}
```

Passing `Clock` into the constructor is a small structural change to create a seam. Determine current boundary behavior before changing comparison conditions. In the example, a timestamp equal to `expiresAt` is not yet considered expired because the code uses `isAfter`, not `!isBefore`.

### 6.1. Seams for databases and external services

If a service calls a repository directly, you can use a test database or an appropriate fake repository. If it calls an HTTP provider, you can use a stub server or a fake port. Choose the level of substitution based on what needs to be captured:

- to capture overall use case behavior: use a fake port or sandbox;
- to verify HTTP mapping and error contracts: use a stub HTTP server;
- to verify queries, transactions, and constraints: use a database integration test;
- to verify real provider interactions: use a sandbox or integration environment with controlled data.

Do not replace every dependency with mocks if doing so prevents tests from reflecting important semantics such as transactions, serialization, or idempotency.

### 6.2. Create seams without refactoring prematurely

If a static dependency makes tests impossible to control, wrap just that dependency with a small interface or constructor injection. Record this as a seam-creation step, run baseline tests, and avoid changing business algorithms at the same time. Once tests are in place, continue restructuring incrementally.

Do not build a new plugin framework or dependency injection container just to test one method. Choose the smallest seam that allows replacing the hard-to-control behavior.

## 7. Test legacy systems with real data and side effects

Some behaviors only appear with real data, transactions, or external dependencies. Create a safe and repeatable test environment.

### 7.1. Use representative fixtures

Fixtures should include normal data and meaningful edge cases:

- minimal data;
- complete data with relationships;
- missing or null records;
- legacy or anomalous states;
- boundary values and large datasets;
- special encodings, timezones, or locales if relevant.

Do not copy personal data or sensitive production data into tests. Generate synthetic or anonymized data according to organizational policy.

### 7.2. Database baseline

If behavior depends on SQL, transaction isolation, constraints, or triggers, a fake repository may not suffice. Use a test database compatible with the real DBMS to record:

- created/updated/deleted records;
- default values and nullability;
- relationships and cascades;
- ordering or consistency observed by callers;
- rollbacks when a step fails.

Do not use H2 alone to conclude behavior is equivalent to PostgreSQL, MySQL, or SQL Server if code relies on database-specific features. Choose a test environment with production-like semantics for critical parts.

### 7.3. Control external side effects

Email, SMS, payments, object storage, and webhooks should be routed to sandboxes, fakes, or test endpoints. Never let characterization tests send real emails, charge real money, or overwrite user files. Record payloads and side effects at the boundary the system actually commits to.

### 7.4. Do not rely on leftover state from previous tests

Each test must set up its own data and dependencies, perform explicit cleanup, or run inside a rolled-back transaction when appropriate. Tests that depend on execution order can create false baselines and cause flaky CI failures.

## 8. Distinguish current behavior from accepted behavior

This is the most important step when using characterization testing. Legacy systems may be doing something wrong that users have not reported because it is rare or worked around.

Classify the recorded outcomes:

| Classification | Meaning | How to handle |
|---|---|---|
| Confirmed behavior | Owner/contract confirms it must be kept | Convert into a stable regression/spec test |
| Unclear behavior | Unknown whether it is an intended commitment | Keep temporary baseline; consult owner or gather more data |
| Known bug | Current behavior is wrong and a fix is decided | Document the change; add tests for desired behavior |
| Non-reproducible behavior | Result depends on environment or race conditions | Create seams, add telemetry, and test under control |
| Unused behavior | No valid consumers or already deprecated | Confirm consumers before removing |

Do not delete a characterization test just because it "looks weird." First understand why it exists and who could be affected. Conversely, do not indefinitely keep a test that records a confirmed bug slated for fixing without converting it into a new specification test.

### 8.1. Record exceptions and decisions

For unclear behavior, leave a short note in the test or in an issue/refactoring note:

- inputs causing the discrepancy;
- current outcome;
- consumer or owner needing confirmation;
- temporary decision;
- condition for removing or replacing the baseline test.

You do not need to embed an entire business discussion into test names. However, provide enough information so reviewers understand why an unusual outcome is being protected.

## 9. Safe refactoring workflow with characterization tests

Once a baseline exists, proceed with refactoring in small steps.

```mermaid
flowchart TD
    A["Select high-risk flow"] --> B["Call public entry point and observe"]
    B --> C["Write characterization tests"]
    C --> D["Run tests and save baseline"]
    D --> E["Classify behavior: keep, unclear, bug"]
    E --> F["Make small structural change"]
    F --> G{"Do tests still pass?"}
    G -->|"Yes"| H["Review diff and continue small steps"]
    H --> F
    G -->|"No"| I["Analyze difference"]
    I --> J{"Intentional change?"}
    J -->|"No"| K["Fix refactor to preserve behavior"]
    J -->|"Yes"| L["Update specification and approved tests"]
    K --> F
    L --> F
```

### 9.1. A small loop

1. Select one behavior or a group of classes with clear boundaries.
2. Run current tests and record results.
3. Make one structural change, such as moving an SDK call into an adapter or extracting a mapper.
4. Re-run characterization tests.
5. If differences appear, identify the root cause before editing tests.
6. When behavior is preserved, commit the small change and continue.

Avoid combining mass renames, framework swaps, schema changes, and algorithm changes in one pass when the goal is behavior-preserving refactoring. Multiple simultaneous changes make it difficult to pinpoint the source of differences.

### 9.2. When tests fail

A failing test does not automatically prove the refactor is wrong. Compare:

- are inputs and fixtures identical to the baseline?
- are environment, timezone, locale, and clock stable?
- do external dependencies return the same data?
- is the difference in public output or merely in uncontracted internal ordering?
- is the change within the approved scope?

If the difference is unintentional, fix the implementation to preserve behavior. If the difference is intentional, update specification tests and document the reason clearly; do not just change expected values to make CI green.

## 10. Characterization testing in coupling-reduction refactoring

In loose-coupling design, common changes include injecting dependencies via constructors, creating ports, extracting adapters, converting DTOs, hiding entities, and splitting modules. These changes can preserve caller behavior while altering internal paths.

### 10.1. Extract an SDK from an application service

Before refactoring, the use case calls the SDK directly. Characterization tests record:

- request data sent;
- monetary units and currency;
- status mapping;
- provider errors and results received by callers;
- idempotency keys;
- order state after each outcome.

After creating a `PaymentGateway` port and `PaymentSdkAdapter`, run the same use case tests with a fake port and adapter contract tests. If callers still receive the expected status and side effects, decoupling the dependency has been verified at the respective boundaries.

### 10.2. Hide JPA entities from the API

Before refactoring, the controller returns entities. Baseline tests capture the JSON responses clients currently rely on, including field names, nulls, date formats, and statuses. Next, create response DTOs and mappers, then re-run contract tests. If a field is dropped, renamed, or reformatted, determine whether it was an old serialization bug or an API change requiring versioning/deprecation.

Do not snapshot every internal field simply because the entity currently serializes everything. Select fields belonging to the client contract and evaluate accidentally exposed fields separately.

### 10.3. Extract logic from a large class

If `OrderManager` checks inventory, calculates pricing, saves orders, and sends emails, characterization tests should cover public use cases and their side effects. After splitting into smaller services, use-case-level tests confirm callers still observe preserved behavior; dedicated unit tests verify rules of the new domain services.

There is no need to preserve the old internal call structure. The goal is to protect behavior and contracts while allowing responsibilities to be reorganized.

## 11. Common mistakes when writing characterization tests

| Mistake | Consequence | Fix |
|---|---|---|
| Writing tests after a major refactor | No reliable baseline | Record behavior before changing structure |
| Testing only the happy path | Misses branches and edge values | Select cases by branch conditions and risk |
| Treating all current behavior as correct | Freezes bugs and outdated rules | Classify behavior and confirm with owner |
| Testing private methods | Couples tests to internal structure | Call public entry points or create intentional seams |
| Mocking all dependencies | Fails to verify real database/provider semantics | Combine fakes, contract tests, and integration tests |
| Snapshotting entire output without review | Freezes random or sensitive data | Selectively normalize and review fixtures |
| Tests depending on real clock/network/database | Unstable results | Use fixed clocks, fixtures, and test environments |
| Updating expected values just to pass tests | Hides behavior changes | Analyze diffs and record decisions before updating |
| One test checking too many behaviors | Hard to pinpoint cause on failure | Split by meaningful behavior/commitment |
| Repeating the same assertions across layers | Slow and hard to maintain | Choose the right layer for each contract |

## 12. Checklist before starting structural changes

Before a refactor of significant scope, confirm:

- [ ] Public entry points and main consumers have been identified.
- [ ] High-risk behaviors to capture have been selected.
- [ ] Tests exist for happy paths, errors, and key boundary values.
- [ ] External dependencies are controlled or have a repeatable test environment.
- [ ] Clock, timezone, locale, randomness, and data are fixed where needed.
- [ ] Meaningful side effects have been recorded.
- [ ] Golden masters/fixtures have been reviewed and contain no sensitive data.
- [ ] Unusual behaviors are classified: preserve, unclear, or bug.
- [ ] Baseline tests run stably before editing structure.
- [ ] The team has a process for analyzing differences and making decisions when tests fail.

Not every small refactor needs a large characterization test suite. For local, low-risk changes where behavior is already thoroughly tested, existing tests can be used. This checklist helps choose protection proportional to scope and risk.

## 13. Process for turning baselines into a maintainable long-term test suite

Once the refactor stabilizes, review the characterization tests:

1. **Keep confirmed commitments.** Rename tests to express the business rule or behavior callers rely on.
2. **Convert bugs into specification tests.** When fixing bugs, write tests describing desired behavior and preserve the decision history.
3. **Remove temporary baselines that lost value.** Only delete after confirming no consumers need the old behavior.
4. **Reduce duplication.** If multiple tests check the same contract at the same layer, retain cases with distinct value.
5. **Keep tests at the right boundaries.** Domain unit tests, use case tests via ports, adapter contract tests, and API integration tests each have distinct responsibilities.
6. **Maintain test data.** Fixtures need clear owners, generation methods, and update rules.
7. **Track flakiness.** Unstable tests must have their root cause fixed, not disabled or retried infinitely to hide issues.

When finished, characterization tests are no longer just temporary snapshots of legacy code. Tests reflecting real commitments become the regression suite protecting contracts after refactoring.

## 14. Conclusion

Before restructuring an existing system, capture observable behavior through public entry points. Characterization tests establish a baseline for outputs, errors, and side effects; from there, the team can separate responsibilities, route dependencies through ports, hide internal types, and swap adapters step by step while still catching differences.

Current behavior is not right by default. Classify what to keep, what is unclear, and which bugs are slated to be fixed. Use controlled fixtures and dependencies, check critical branches, review snapshots, and analyze every test failure before updating baselines. A well-understood baseline makes refactoring safer, while specification tests ultimately protect the contracts callers truly need.
