# Distinguishing Tooling Test Friction from Design Issues Needing Adjustment

## Learning Objectives

After this lesson, you will be able to:

- Distinguish friction caused by testing tools and environments from difficulties originating in design structure.
- Diagnose based on evidence: reproduce failures, run minimal tests, compare IDE/CLI/CI, isolate dependencies, and observe data paths.
- Identify design signals that make testing hard: hardcoded dependencies, global state, uncontrolled time/randomness, side effects mixed with business rules, oversized object graphs, constructors performing I/O, and unclear responsibilities.
- Identify tooling friction: misconfigured runners, missing test dependencies, unstable environments, broken test discovery, seed data issues, and slow container startup.
- Choose the appropriate testing level: unit tests for pure logic, component/contract tests for boundaries, integration tests for persistence and networking, and end-to-end tests for critical flows.
- Use test seams and dependency injection in moderation; know when to use fakes, stubs, mocks, or real dependencies.
- Refactor incrementally using Extract Method, Extract Class, Move Method, Inject Clock, Replace Global State, Adapter, or separating side effects from policy.
- Use coverage, mutation testing, runtime, flaky rate, and ease of diagnosis as signals; never treat a single metric as proof of good design.
- Relate diagnostic findings to Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery without jumping to mechanical conclusions from one difficult test.

## 1. Why Must We Distinguish the Source of Difficulty?

When a test is hard to write or hard to run, common reactions include switching frameworks, adding mocks, increasing timeouts, or rewriting classes. Those actions may help in some cases, yet they can also mask the underlying cause.

A test that fails to run because the JUnit engine is not configured is a tooling issue. A test that must boot the entire application, connect to a database, call a payment gateway, and wait on the system clock just to test a method that computes a renewal date is a design signal worth examining.

Both situations are described as "hard to test", yet their remedies are completely different.

**Tooling friction** occurs when the design is testable, but tools, configuration, or the environment impede running, observing, or repeating the test.

**Design-driven test difficulty** occurs when the code structure makes it hard to isolate behavior, control inputs, observe outputs, or substitute dependencies without standing up the whole system.

An application can suffer from both at once. A misconfigured runner can prevent tests from being discovered, while an overloaded service still makes discovered tests very difficult to run.

> **Diagnostic principle:** Before changing the design, prove that the difficulty persists once tooling and environment are controlled. Before blaming the tooling, check whether the code structure forces the test to depend on too many things.

The goal of Code Smell lessons is to detect risks around responsibility and maintainability, then verify them with context, tests, and metrics. A difficult test is a **signal to investigate**, not an automatic verdict that a class is poorly designed.

## 2. Two Cause Groups and Recognition Examples

| Observation | Possibly tooling friction | Possibly a design issue |
| --- | --- | --- |
| IDE cannot find tests | Plugin, source set, or JUnit engine not configured | Usually insufficient evidence about design |
| Tests run in CLI but not in IDE | IDE uses a different JDK or profile | If only part of the code relies on a special runtime, investigate further |
| Test needs to boot the whole application | Test runner or test fixture is set up too broadly | Class depends on many services, static registries, or side effects |
| Tests fail intermittently | Ports, containers, CI clock, or shared resources | Race conditions, shared mutable state, order dependence |
| Tests have to sleep to wait | Test harness lacks an appropriate synchronization mechanism | Code does not emit state signals, depends on real time |
| Tests must mock dozens of methods | Mocking framework or setup approach is unsuitable | Large object graph, mixed responsibilities, direct dependence on too many collaborators |
| Tests cannot create boundary inputs | Test data builder or fixture lacks utilities | Constructor/validation coupled to I/O or global state |
| Tests can only verify through HTTP | Tooling only has an E2E harness | Business logic sits deep inside controller/service without an appropriate test boundary |
| Tests are slow due to database container | Container startup, image pull, migrations | Tests may be using integration for pure logic, or module lacks separated boundaries |
| Tests require specific filesystem paths | Permissions, paths, encoding, or OS differences | Business logic directly creates and reads files instead of taking an appropriate abstraction |
| Tests depend on execution time | Runner machine's timezone/locale | Code calls system clock directly or uses default timezone |
| Tests need hard-to-build production data | Missing fixtures/seeds/tooling | Domain model has too much hidden state or unclear invariants |

This table only suggests investigative directions. One row is not enough to conclude. For example, testing solely through HTTP can be reasonable for an API contract; the real concern is when **no low-level test can verify an important rule** even though that rule needs no network.

## 3. Common Tooling Friction

### 3.1. Unconfigured Test Runner and Dependencies

Symptoms:

- Tests compile but are not discovered.
- JUnit 4 and JUnit 5 engines are mixed.
- IDE and Gradle/Maven use different JDKs.
- A source set is excluded from the test task.
- Annotations or extensions are not loaded.

Experiment:

1. Create or run a minimal test with no application dependencies.
2. Run that test from the CLI.
3. Run the same test inside the IDE.
4. Compare JDK, classpath, profiles, and test engines.
5. Inspect the runner output before modifying business code.

If even a minimal test fails to run, there is no reason to refactor the service yet. Fix the runner or environment configuration first.

### 3.2. Non-Reproducible Test Environment

Symptoms:

- Tests pass only on one machine.
- CI lacks environment variables or mocked secrets.
- Tests depend on an available port, default timezone, or default locale.
- Container images are re-pulled or the registry is unstable.
- The test database is shared with another process.

How to verify:

- Run in a clean environment or version-pinned container.
- Fix timezone, locale, and configuration.
- Allocate ports dynamically instead of assuming one port is always free.
- Provision a separate database/schema per suite or worker.
- Log relevant configuration without printing secrets.
- Re-run the same test with deterministic seed data.

This is environment reliability work. There is no need to modify domain classes if the root cause lies in the runner or test infrastructure.

### 3.3. Test Discovery and Source Set Organization

A project may place tests correctly for the IDE but in the wrong build source set, or vice versa. In that case:

- Verify test source paths.
- Verify test plugins and engines.
- Check whether filters/tags exclude tests from the task.
- Check reports to distinguish "0 tests executed" from "tests ran and passed".
- Never treat 0 failures as proof of success when the executed test count is also 0.

### 3.4. Hard-to-Manage Data and Fixtures

Fixtures may be oversized, lack builders, or depend on seed ordering. This can be a test support issue rather than a design smell.

Try constructing a minimal fixture showing only the required data. If you must construct dozens of unrelated entities just to invoke one small rule, that is evidence the object graph or aggregate boundary may be too broad.

### 3.5. Incompatible Frameworks or Test Dependencies

An incompatible mocking library, test container, or plugin version can produce errors unrelated to the code under test. Shrink the test, read the root cause of the exception, check versions, and try a standalone test.

Do not upgrade multiple versions at once without a reproduction; doing so makes the root cause hard to pinpoint.

## 4. Signs of Test Difficulty Originating from Design

### 4.1. Dependencies Instantiated Directly Inside Methods

```java
final class InvoiceService {
    Invoice issue(Order order) {
        var repository = new JdbcInvoiceRepository();
        var gateway = new HttpTaxGateway();
        var clock = java.time.Clock.systemDefaultZone();

        // Business logic, DB access, network, and time are mixed together.
        // ...
        return null;
    }
}
```

Tests cannot replace the repository, gateway, or clock without static mocking, starting a database, and making real network calls.

This is a stronger signal when those dependencies are part of the behavior that needs to be controlled in tests. Not every `new` statement is bad: constructing a small value object or internal collection is usually completely reasonable.

### 4.2. Global and Mutable State

```java
final class PricingConfig {
    static int discountPercent = 10;
}
```

One test mutating configuration can affect another test. If the suite runs in parallel, order and timing can change outcomes.

Distinguish between:

- Immutable static constants: usually not a problem.
- Static mutable state: can create coupling between tests.
- Singletons with lifecycle and hidden state: inspect reset mechanisms, scope, and concurrency.
- Truly global configuration: may require an explicit configuration boundary and per-request snapshot.

### 4.3. Uncontrolled Time and Randomness

```java
boolean isExpired(Subscription subscription) {
    return subscription.expiresAt().isBefore(
        java.time.LocalDate.now()
    );
}
```

The test depends on the calendar date when it runs. When testing the exact expiry date boundary, timezones or crossing midnight can make tests flaky.

Similarly, code that directly calls `UUID.randomUUID()`, instantiates `Random`, or reads from random sources makes tests hard to reproduce unless the result is injected.

### 4.4. Side Effects Mixed with Rules

A single method that computes fees, writes to the database, sends emails, publishes events, and updates caches is difficult to test per behavior.

Tests have to stand up multiple systems, and a failure in one side effect can fail a logic test even when the rule is right.

Separating **pure decisions** from **side-effect execution** usually makes tests clearer. However, do not split one method into many forwarding wrappers without creating a meaningful boundary.

### 4.5. Oversized Object Graphs and Constructors

A class requiring 12 dependencies may be coordinating too many responsibilities. However, dependency count is not an absolute threshold.

Investigate:

- Which use case does each dependency serve?
- Is there a group of dependencies used only in one rare branch?
- Does any logic belong to another collaborator?
- Is one application service doing everything?
- How many objects must a test construct just to verify one decision?

A large constructor is a signal to examine cohesion and ownership, not a reason to automatically generate interfaces for every field.

### 4.6. Depending on Concrete Implementations

A domain service directly depending on a JDBC repository, HTTP client, or filesystem makes unit tests hard to isolate. If that boundary is meaningful to the domain/application, the dependency can be introduced via a port or interface.

However, an abstraction is only useful when it expresses a meaningful contract. Do not create one-to-one interfaces for every class solely for mockability.

### 4.7. Logic Hidden in Framework Lifecycle

Behavior that runs only inside annotations, callbacks, reflection, ORM hooks, or static initializers can be hard to invoke independently.

Identify what is business logic and what is framework adapter. Test framework integration at the right boundary; do not try to unit test every internal detail of the framework.

## 5. Evidence-Based Diagnostic Process

### Step 1 — Describe the Observed Difficulty

Avoid writing "the test is hard". Record a verifiable observation:

- The test is not discovered.
- The test takes 40 seconds because it boots a database.
- The test passes only when run after another test.
- Cannot verify expiration date without waiting on the clock.
- One method requires creating 15 collaborators.
- Verifying one rule requires calling an HTTP endpoint and waiting for an email.

Specify which test, which command, which environment, and the expected result.

### Step 2 — Create a Minimal Reproduction

- Run the failing test in isolation.
- Remove unnecessary fixtures.
- Use minimal inputs.
- Run repeatedly to determine if it is deterministic or flaky.
- Capture stack traces and relevant logs.
- Do not add retries or sleeps just to make the test green.

If the minimal test stops failing, compare the removed fixture parts one by one to find the dependency causing it.

### Step 3 — Verify Runner and Environment

Run the same test via CLI and IDE; check JDK, profiles, timezone, locale, environment variables, and test engine.

If the test does not run or the runner errors before entering the test method, fix the tooling first.

### Step 4 — Trace the Dependency Path

Document:

- Which class does the test call?
- Which dependencies does that class instantiate or call?
- Which dependencies are I/O, clock, random, or global state?
- Which outcomes are observed?
- Which side effects occur?
- Can dependencies be substituted at a stable boundary?

A brief diagram often clarifies the issue:

```mermaid
flowchart TD
    T["Test"] --> S["SubscriptionService"]
    S --> C["System clock"]
    S --> R["JDBC Repository"]
    S --> P["Payment HTTP client"]
    S --> E["Email sender"]
    R --> DB["Database"]
    P --> NET["Network"]
    E --> SMTP["Mail server"]
```

If testing a date calculation requires booting a database, payment gateway, and mail server, ask why the business decision depends on those side effects.

### Step 5 — Try Substituting One Dependency at a Seam

Use a fixed clock, fake repository, or stub gateway at an appropriate boundary. If the test becomes simple and stable, that seam has value.

If you need to mock private methods, constructors of numerous classes, or static state in many places, the boundary may not be placed correctly yet. Do not keep adding mocks just to preserve an opaque structure.

### Step 6 — Classify the Findings

- **Tooling:** tests not discovered, runner errors, wrong classpath/profile.
- **Environment:** missing services, ports, seeds, timezone, secrets, or unstable containers.
- **Test design:** oversized fixtures, vague assertions, order dependence, overly detailed mocks.
- **Production design:** hardcoded dependencies, hidden state, side effects mixed with logic, unclear responsibilities.
- **Mixed:** multiple causes present simultaneously.

### Step 7 — Choose the Smallest Action That Addresses the Cause

Fix the runner if the runner is misconfigured. Create fixtures if fixtures are missing. Inject a clock if code reads time directly. Extract a policy if pure logic is mixed with I/O. Only refactor what is backed by evidence.

### Step 8 — Re-measure

After the change, check:

- Is the test reproducible?
- Did the number of dependencies that need to be built decrease?
- Can the test run fast without losing coverage of critical behavior?
- Are integration boundaries still verified at the right layer?
- Did flaky test counts and runtime improve?
- Did the change introduce unnecessary abstractions, wrappers, or duplication?

## 6. End-to-End Example: Checking Subscription Renewal Date

Suppose a SaaS service automatically renews subscriptions. Illustrative rules:

- The subscription is in `ACTIVE` status.
- If the expiration date is before today's date, it is eligible for the renewal workflow.
- An expiration date equal to today's date remains valid for that day.
- The service sends a payment request; if payment succeeds, it updates the renewal date.
- If payment fails, it records the failure and does not renew.
- The system uses `LocalDate` according to the configured business timezone.

These are illustrative rules. A real system must confirm grace periods, retries, holidays, tenant timezones, idempotency, and billing policies.

### 6.1. Initial Design Mixing Time, Persistence, and Payment

```java
import java.time.LocalDate;

final class SubscriptionRenewalService {
    boolean renew(String subscriptionId) {
        JdbcSubscriptionRepository repository =
            new JdbcSubscriptionRepository();

        HttpPaymentGateway gateway = new HttpPaymentGateway();

        Subscription subscription =
            repository.findById(subscriptionId);

        if (subscription == null) {
            throw new IllegalArgumentException("Unknown subscription");
        }

        LocalDate today = LocalDate.now();

        if (subscription.status() != SubscriptionStatus.ACTIVE
                || !subscription.expiresAt().isBefore(today)) {
            return false;
        }

        PaymentResult payment = gateway.charge(
            subscription.customerId(),
            subscription.renewalAmountVnd()
        );

        if (!payment.success()) {
            repository.recordPaymentFailure(
                subscriptionId, payment.reference()
            );
            return false;
        }

        repository.extend(
            subscriptionId,
            subscription.expiresAt().plusMonths(1)
        );
        return true;
    }
}
```

The testability issues here have multiple causes:

- The repository is instantiated directly, making it hard for tests to supply data.
- The HTTP gateway is instantiated directly, so tests risk calling real payments if unblocked.
- `LocalDate.now()` makes the date depend on the runner machine.
- One method decides eligibility, calls payment, and writes data.
- Testing one small rule requires standing up full infrastructure or using deep mocking tools.

Still, we cannot conclude the entire issue is production design yet. If tests are not discovered due to JUnit configuration, that is a separate blocker and must be fixed separately.

### 6.2. Classify Before Refactoring

| Difficulty | Likely cause | Verification experiment |
| --- | --- | --- |
| Cannot control date | Direct call to `LocalDate.now()` | Try passing a fixed date into a policy |
| Cannot supply subscription | Concrete repository instantiated inside | Try passing a fake repository via constructor |
| Cannot stub payment | Concrete HTTP client | Try replacing gateway at application boundary |
| Test must call database | Service mixes persistence with decisions | Unit test pure policy; integration test repository separately |
| Test does not run in IDE | Runner/source set/JDK | Run minimal test via CLI |
| Test passes sometimes, fails sometimes | Clock, shared state, network, or concurrency | Repeat reproduction, isolate each dependency |

Experiment results determine which part is tooling and which part is design.

## 7. Incremental Refactoring to Improve Testability

### 7.1. Step One: Extract the Business Decision into a Pure Policy

```java
import java.time.LocalDate;

record Subscription(
    String id,
    String customerId,
    SubscriptionStatus status,
    LocalDate expiresAt,
    long renewalAmountVnd
) {}

enum SubscriptionStatus {
    ACTIVE,
    SUSPENDED,
    CANCELLED
}

final class RenewalPolicy {
    boolean isEligible(
            Subscription subscription,
            LocalDate today
    ) {
        return subscription.status() == SubscriptionStatus.ACTIVE
            && subscription.expiresAt().isBefore(today);
    }
}
```

`RenewalPolicy` does not read the clock, database, network, or global state. Identical inputs always yield identical results.

This creates a natural test seam: tests pass a fixed `today` and a concrete subscription. No mocks are needed.

### 7.2. Step Two: Express Side Effects via Meaningful Contracts

```java
import java.time.LocalDate;
import java.util.Optional;

interface SubscriptionRepository {
    Optional<Subscription> findById(String subscriptionId);

    void extend(
        String subscriptionId,
        LocalDate newExpiryDate
    );

    void recordPaymentFailure(
        String subscriptionId,
        String paymentReference
    );
}

interface PaymentGateway {
    PaymentResult charge(
        String customerId,
        long amountVnd,
        String idempotencyKey
    );
}

record PaymentResult(
    boolean success,
    String reference
) {}
```

These interfaces represent real boundaries: reading/saving subscriptions and requesting payments. Do not create interfaces for every value object or internal method.

An idempotency key is included in the contract because payment retries can cause duplicate charges. For example, a stable key per subscription and renewal period is needed; key generation must be defined in the real use case.

### 7.3. Step Three: Application Service Orchestrates Dependencies

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

final class SubscriptionRenewalService {
    private final SubscriptionRepository repository;
    private final PaymentGateway paymentGateway;
    private final RenewalPolicy policy;
    private final Clock clock;

    SubscriptionRenewalService(
        SubscriptionRepository repository,
        PaymentGateway paymentGateway,
        RenewalPolicy policy,
        Clock clock
    ) {
        this.repository = Objects.requireNonNull(repository);
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.policy = Objects.requireNonNull(policy);
        this.clock = Objects.requireNonNull(clock);
    }

    boolean renew(String subscriptionId) {
        Subscription subscription = repository
            .findById(subscriptionId)
            .orElseThrow(() ->
                new IllegalArgumentException("Unknown subscription")
            );

        LocalDate today = LocalDate.now(clock);

        if (!policy.isEligible(subscription, today)) {
            return false;
        }

        String idempotencyKey =
            "renewal:" + subscription.id() + ":" + subscription.expiresAt();

        PaymentResult payment = paymentGateway.charge(
            subscription.customerId(),
            subscription.renewalAmountVnd(),
            idempotencyKey
        );

        if (!payment.success()) {
            repository.recordPaymentFailure(
                subscriptionId,
                payment.reference()
            );
            return false;
        }

        repository.extend(
            subscriptionId,
            subscription.expiresAt().plusMonths(1)
        );
        return true;
    }
}
```

The service remains responsible for orchestrating the use case and side effects. The eligibility decision has been extracted, time is controlled via `Clock`, and the repository and gateway can be replaced with test implementations.

**This is a minimal example, not a complete production design.** A real system must address transactions, indeterminate payment outcomes, timeouts, retries, idempotency storage, events/outbox, and race conditions when two workers renew the same subscription. Dependency injection must not be treated as an automatic solution to distributed systems problems.

### 7.4. Step Four: Use a Fixed Clock in Unit Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RenewalPolicyTest {
    private final RenewalPolicy policy = new RenewalPolicy();

    @Test
    void expiredActiveSubscriptionIsEligible() {
        Subscription subscription = new Subscription(
            "sub-1",
            "customer-1",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 9),
            100_000L
        );

        assertTrue(
            policy.isEligible(
                subscription,
                LocalDate.of(2026, 3, 10)
            )
        );
    }

    @Test
    void subscriptionExpiringTodayIsStillActiveToday() {
        Subscription subscription = new Subscription(
            "sub-2",
            "customer-2",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 10),
            100_000L
        );

        assertFalse(
            policy.isEligible(
                subscription,
                LocalDate.of(2026, 3, 10)
            )
        );
    }

    @Test
    void suspendedSubscriptionIsNotEligible() {
        Subscription subscription = new Subscription(
            "sub-3",
            "customer-3",
            SubscriptionStatus.SUSPENDED,
            LocalDate.of(2026, 3, 1),
            100_000L
        );

        assertFalse(
            policy.isEligible(
                subscription,
                LocalDate.of(2026, 3, 10)
            )
        );
    }

    @Test
    void clockCanBeFixedForApplicationService() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-03-10T00:00:00Z"),
            ZoneOffset.UTC
        );

        assertEquals(
            LocalDate.of(2026, 3, 10),
            LocalDate.now(clock)
        );
    }
}
```

Policy tests do not need `Clock` because the date is passed directly. Application service tests that verify integration with time use `Clock.fixed`. Do not inject `Clock` into every class if the class does not read time.

### 7.5. Step Five: Fake Dependencies for the Application Service

A small fake can hold data in memory and record the necessary behavior:

```java
import java.time.LocalDate;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemorySubscriptionRepository
        implements SubscriptionRepository {
    private final Map<String, Subscription> subscriptions =
        new HashMap<>();

    private String lastFailureReference;

    void add(Subscription subscription) {
        subscriptions.put(subscription.id(), subscription);
    }

    @Override
    public Optional<Subscription> findById(String id) {
        return Optional.ofNullable(subscriptions.get(id));
    }

    @Override
    public void extend(String id, LocalDate newExpiryDate) {
        Subscription current = subscriptions.get(id);
        if (current == null) {
            throw new IllegalArgumentException("Unknown subscription");
        }

        subscriptions.put(
            id,
            new Subscription(
                current.id(),
                current.customerId(),
                current.status(),
                newExpiryDate,
                current.renewalAmountVnd()
            )
        );
    }

    @Override
    public void recordPaymentFailure(String id, String reference) {
        lastFailureReference = reference;
    }

    String lastFailureReference() {
        return lastFailureReference;
    }

    Subscription get(String id) {
        return subscriptions.get(id);
    }
}

final class FakePaymentGateway implements PaymentGateway {
    private final boolean succeeds;
    private String lastIdempotencyKey;

    FakePaymentGateway(boolean succeeds) {
        this.succeeds = succeeds;
    }

    @Override
    public PaymentResult charge(
            String customerId,
            long amountVnd,
            String idempotencyKey
    ) {
        lastIdempotencyKey = idempotencyKey;
        return new PaymentResult(
            succeeds,
            succeeds ? "payment-ok" : "payment-failed"
        );
    }

    String lastIdempotencyKey() {
        return lastIdempotencyKey;
    }
}
```

The fake repository implements the minimal behavior needed for tests without pretending to be JDBC. The fake gateway provides controllable outcomes and stores the idempotency key for assertions.

If a fake starts re-implementing dozens of queries, transactions, and production-like rules, it can become a second implementation to maintain. In that case, use a test database/container at the integration boundary or a simpler fake.

### 7.6. Step Six: Test Orchestration Flow Using Fakes

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubscriptionRenewalServiceTest {
    private final Clock clock = Clock.fixed(
        Instant.parse("2026-03-10T12:00:00Z"),
        ZoneOffset.UTC
    );

    @Test
    void successfulPaymentExtendsSubscription() {
        InMemorySubscriptionRepository repository =
            new InMemorySubscriptionRepository();

        repository.add(new Subscription(
            "sub-1",
            "customer-1",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 1),
            100_000L
        ));

        FakePaymentGateway gateway = new FakePaymentGateway(true);

        SubscriptionRenewalService service =
            new SubscriptionRenewalService(
                repository,
                gateway,
                new RenewalPolicy(),
                clock
            );

        assertTrue(service.renew("sub-1"));
        assertEquals(
            LocalDate.of(2026, 4, 1),
            repository.get("sub-1").expiresAt()
        );
        assertEquals(
            "renewal:sub-1:2026-03-01",
            gateway.lastIdempotencyKey()
        );
    }

    @Test
    void failedPaymentDoesNotExtendSubscription() {
        InMemorySubscriptionRepository repository =
            new InMemorySubscriptionRepository();

        repository.add(new Subscription(
            "sub-2",
            "customer-2",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 1),
            100_000L
        ));

        SubscriptionRenewalService service =
            new SubscriptionRenewalService(
                repository,
                new FakePaymentGateway(false),
                new RenewalPolicy(),
                clock
            );

        assertFalse(service.renew("sub-2"));
        assertEquals(
            LocalDate.of(2026, 3, 1),
            repository.get("sub-2").expiresAt()
        );
        assertEquals(
            "payment-failed",
            repository.lastFailureReference()
        );
    }

    @Test
    void unknownSubscriptionIsRejected() {
        SubscriptionRenewalService service =
            new SubscriptionRenewalService(
                new InMemorySubscriptionRepository(),
                new FakePaymentGateway(true),
                new RenewalPolicy(),
                clock
            );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.renew("missing")
        );
    }
}
```

These tests verify the application flow using fakes. They do not yet verify JDBC mapping, real transactions, HTTP timeouts, or idempotency guarantees at the provider. Those boundaries require separate integration/contract tests.

## 8. Choosing the Right Test Type: Unit, Component, Contract, Integration, and E2E

Not every test needs to isolate every dependency.

| Test type | Scope | Appropriate dependencies | Main question |
| --- | --- | --- | --- |
| **Unit** | A policy, value object, or algorithm | No I/O; deterministic input/output | Is the rule correct for the selected cases? |
| **Component** | A service/module with close collaborators | Fakes or local implementations | Do components inside the boundary coordinate properly? |
| **Contract** | Agreement between consumer and provider | Real provider or contract fixtures | Do both sides agree on the schema/behavior? |
| **Integration** | Database, filesystem, message broker, HTTP adapter | Real dependencies in a test environment | Are mapping, transactions, and protocols correct? |
| **End-to-end** | A critical user flow | System wired close to production | Do the major boundaries work together successfully? |
| **Architecture** | Dependency direction and package/module boundaries | Bytecode or source analysis | Do modules depend in the right direction without accessing internals? |

Some practical rules:

- Unit tests should focus on pure logic and decisions with many boundary cases.
- Integration tests are necessary when behavior depends on SQL, transactions, serialization, filesystem, or real protocols.
- Contract tests protect APIs/events when providers and consumers are developed or released independently.
- E2E should cover only high-value flows; do not turn every business branch into an E2E test.
- Architecture tests help guard boundaries that unit test assertions cannot prove.

**Do not spin up a real database for a date calculation just because a service instantiates a repository internally.** Equally, do not fake the database everywhere when the goal is to verify SQL, constraints, or transactions.

## 9. What Is a Test Seam and Where Should Seams Be Placed?

A **test seam** is a structural point that allows replacing or controlling a dependency's behavior during testing without modifying production code or reaching into internals.

A good seam usually sits at a natural boundary:

- Clock/time provider.
- Repository or persistence port.
- Payment/email/message gateway.
- File storage.
- Random/ID generator.
- External API client.
- Policy/strategy selected at the composition root.

A seam does not have to be an interface. A constructor parameter, function parameter, immutable configuration, or concrete adapter can also suffice.

### 9.1. Seam via Parameters

```java
long calculateLateFee(long balanceVnd, int overdueDays, int rateBasisPoints) {
    if (balanceVnd < 0L || overdueDays < 0 || rateBasisPoints < 0) {
        throw new IllegalArgumentException("Invalid input");
    }

    return java.math.BigDecimal.valueOf(balanceVnd)
        .multiply(java.math.BigDecimal.valueOf(rateBasisPoints))
        .multiply(java.math.BigDecimal.valueOf(overdueDays))
        .divide(
            java.math.BigDecimal.valueOf(10_000L * 30L),
            0,
            java.math.RoundingMode.HALF_UP
        )
        .longValueExact();
}
```

Explicit parameters allow testing every case without mocks. However, if three parameters always travel together and carry distinct business meaning, consider a Parameter Object.

### 9.2. Seam via Clock

```java
final class ExpiryService {
    private final java.time.Clock clock;

    ExpiryService(java.time.Clock clock) {
        this.clock = clock;
    }

    boolean expired(java.time.LocalDate expiresAt) {
        return expiresAt.isBefore(
            java.time.LocalDate.now(clock)
        );
    }
}
```

`Clock` is a built-in abstraction in Java. Do not invent a `TimeProvider` interface if `Clock` satisfies the contract.

### 9.3. Seam via Repository Port

```java
interface CustomerLookup {
    java.util.Optional<Customer> find(String customerId);
}
```

This port is useful when the application/domain needs to look up a customer without depending on JDBC/ORM. If there is only a pure helper needing no persistence, creating a repository abstraction is overkill.

### 9.4. Seam via File Storage

```java
interface DocumentStorage {
    void write(String documentId, byte[] content);
    byte[] read(String documentId);
}
```

Tests for content generation policies may not need storage. Adapter integration tests must still verify encoding, paths, permissions, atomicity, and I/O errors.

### 9.5. Do Not Create a Seam for Every Line of Code

Do not turn every private method into an interface. Do not mock `String`, `List`, records, or internal algorithms. Seams are valuable when placed at **boundaries of change, I/O, time, state, or genuine variation**.

## 10. Test Doubles: Stub, Fake, Mock, and Spy

| Type | Purpose | Example | When to use |
| --- | --- | --- | --- |
| **Stub** | Returns predefined data | Gateway always returns payment success | Testing a branch that depends on one outcome |
| **Fake** | Simple but working implementation | Repository storing objects in a map | Need to interact via contract without a DB |
| **Mock** | Records/verifies expected interactions | Assert payment command includes idempotency key | Observable interaction is part of the contract |
| **Spy** | Wraps real implementation and records calls | Observe an adapter being called in a specific test | Need controlled observation of real behavior |

### 10.1. When Should Mocks Be Used?

Use mocks when **interaction is a meaningful outcome**: sending the right payment command, publishing the right event after commit, or not sending email when validation fails.

Avoid checking every private/helper call or internal order that is not part of the contract. Such tests break easily during refactoring even when user-visible behavior does not change.

### 10.2. When Is a Fake Better Than a Mock?

A fake repository can be easier to read when testing multiple data states. A mock with 15 expectations and callback chains can be harder to understand than a small fake implementation.

However, fakes must stay simple and not re-implement the entire production database. For SQL, constraints, and transactions, use integration tests with an appropriate database.

### 10.3. Do Not Mock Every Dependency

If a test has to mock every object, it may be because:

- The class has too many responsibilities.
- The test is checking implementation rather than behavior.
- Abstractions are too granular and lack semantic meaning.
- A pure function could replace several collaborators.
- The test is placed at the wrong boundary.

Examine the structure before adding the tenth mock.

## 11. Flaky Tests: Environment Fault or Design Fault?

A **flaky test** is a test that can pass or fail when the code and inputs are supposedly identical. It is a symptom to investigate, not the name of a root cause.

### 11.1. Environment-Driven Causes

- Shared ports or resources.
- Unstable container startup or service readiness.
- CI lacking CPU/RAM, timeouts too low.
- Test data shared across workers.
- Different clocks, locales, or timezones.
- Network depending on external endpoints.

### 11.2. Design-Driven Causes

- Global mutable state not reset.
- Code depending on uncontrolled `now()` or randomness.
- Race conditions caused by shared mutable objects.
- Asynchronous events without explicit synchronization conditions.
- Methods with non-idempotent side effects.
- Results depending on test order or undefined collection ordering.

### 11.3. How to Distinguish

1. Run the test in isolation multiple times in the same process.
2. Run the test alongside the rest of the suite to detect shared state.
3. Run on a clean runner with fixed environment configuration.
4. Record seeds, timestamps, timezones, ports, and dependency versions.
5. Disable external dependencies one by one via fakes/stubs where boundaries allow.
6. If failures appear only under parallel execution, check resource contention and mutable state.
7. If failures disappear when fixing the clock or random seed, inspect whether code should receive explicit time/randomness sources.

Do not fix flaky tests by adding `Thread.sleep(5000)` by default. Sleeps slow tests down and can still fail on slower machines. Use explicit conditions/events/polling with deadlines or appropriate fake schedulers.

## 12. Coverage, Mutation Testing, and Other Metrics

### 12.1. What Does Code Coverage Tell Us?

Coverage shows which parts of the code were executed by tests in a run. It does not prove by itself that:

- Assertions check the right things.
- Tests cover all boundary states.
- Side effects are verified.
- Tests are isolated and reproducible.
- The design is easy to change.

A test that invokes a method without assertions can increase line coverage without protecting behavior.

### 12.2. Mutation Testing Adds Another Perspective

Mutation testing introduces small intentional changes into the code (such as changing greater-than to greater-than-or-equal, removing a condition, or altering a value) and checks whether the suite detects them.

If an important mutant survives, tests may lack assertions or boundary inputs. However, a low mutation score can also stem from unreachable/equivalent mutants, unsuitable test setup, or misconfigured mutation tools.

Use mutation testing on critical logic with a reasonable scope; you do not need to run every mutant across the entire system on every development cycle.

### 12.3. Metrics Worth Observing

| Metric | What it evaluates | How to interpret cautiously |
| --- | --- | --- |
| Test discovery count | Whether the test runner finds the tests | 0 tests is not a pass |
| Test execution time | Feedback speed | Slow tests may need integration; inspect what takes time |
| Flaky rate | Stability across multiple runs | Classify infra vs race before refactoring |
| Failure diagnosis time | Ability to understand cause on failure | Clear assertions/logs usually reduce diagnosis time |
| Coverage | Scope of code executed | Not synonymous with valuable assertions |
| Mutation score | Ability to catch certain faulty changes | Depends on mutant types and tooling |
| Setup complexity | Cost of building fixtures/dependencies | Object count is a signal, not a threshold |
| Dependency count | Number of collaborators a class needs | Read the role and cohesion of each dependency |
| Change fan-out | Number of places needing edits when behavior changes | Distinguish duplicated rules from contract consumers |
| Test isolation | Whether tests depend on ordering/shared state | Compare isolated vs parallel runs |

Do not optimize one metric by weakening another. For instance, deleting integration tests to reduce runtime can sacrifice verification of SQL and transactions.

## 13. Connecting Diagnostic Findings to Code Smells

Test difficulty can expose many design issues. However, identify the specific smell and its evidence.

| Code smell | Symptom in tests | What to verify |
| --- | --- | --- |
| **Long Method** | Tests must prepare extensive state for a multi-branch method | Can steps be extracted into named decisions/behaviors with their own contracts? |
| **Large Class** | Test fixtures construct many unrelated dependencies | Does the class have multiple reasons to change and behavior groups with different owners? |
| **Duplicate Code** | Same test/fixture suite repeated across multiple implementations | Is the same rule duplicated or only the same input format? |
| **Feature Envy** | Tests must build another object so a class can read deeply into its data | Does the behavior belong to the object supplying the data? |
| **Shotgun Surgery** | One rule change requires updating many tests and modules | Are there multiple copies of the same decision, or is fan-out a legitimate contract? |
| **Primitive Obsession** | Tests must coordinate many unclear strings/ints | Would a value object/parameter object express the invariant? |
| **Global Data** | Tests pass alone, fail in suite | Is there shared mutable state or hidden configuration? |
| **Temporal Coupling** | Tests must call methods in a special order | Is there a lifecycle or hidden state that should be modeled explicitly? |
| **Inappropriate Intimacy** | Tests must access collaborator fields/package internals | Do two classes know too many details about each other? |
| **Middle Man** | Tests mock a chain of classes that merely forward calls | Do intermediate layers guard boundaries or only add indirection? |
| **Premature Generalization** | Tests need complex framework/plugin config for a few variants | Does the abstraction have real demand and a stable contract? |

One hard test does not equal Long Method or Large Class. For example, a database integration test can be slow even when the class has strong cohesion. Conversely, a class that is very easy to mock can still have buggy logic and weak boundaries.

## 14. Choosing Refactoring Based on Root Cause

| Evidence | Remedy | When NOT to apply |
| --- | --- | --- |
| Pure logic mixed with I/O | **Extract Function/Method or Policy** | When logic is just a few simple lines and extraction creates wrappers |
| Class hardcodes dependencies | **Dependency Injection at boundary** | Do not create abstractions for internal objects that do not need replacement |
| Reads time directly | **Inject Clock** | Class does not read time or only uses a passed-in timestamp |
| Global mutable state | **Encapsulate State / Inject Configuration** | Static immutable constants need no change |
| One class has multiple reasons to change | **Extract Class / Move Method** | Do not split a class just to reduce line count |
| Logic accesses another object deeply | **Move Method / Tell, Don't Ask** | Behavior does not belong to that object or would pull I/O into the wrong layer |
| Multiple callers duplicate the same rule | **Extract Policy/Module** | Bounded contexts have different semantics |
| Hard to test database/network | **Port/Adapter and integration tests** | Do not fake a boundary whose goal is to verify the real protocol |
| Test fixtures repeat heavily | **Test Data Builder / Mother** | Builder turns into a huge framework hiding test data |
| Order-dependent tests | **Reset state, isolate resources, or fix lifecycle** | Do not add arbitrary resets to mask production races |
| Only the runner is misconfigured | **Fix test plugin/source set/JDK** | Do not refactor unrelated domain code |
| Too many E2E tests | **Add unit/component/contract tests at boundaries** | Do not delete E2E tests for business-critical flows |

### 14.1. Do Not Refactor Just to Make Something Mockable

A meaningless interface created solely to mock a private method can make code harder to understand. Ask:

- Which boundary does the interface represent?
- Who owns the contract?
- Which real implementations can be substituted?
- What does the caller need to know?
- Can this be tested with inputs/outputs without mocking?

### 14.2. Do Not Treat Testability as the Sole Goal

A highly testable design packed with excessive abstractions, indirection, and interfaces can raise the cost of reading code. Balance testability with clarity, performance, security, transactions, and operability.

### 14.3. Do Not Sacrifice Integration Evidence

If refactoring makes unit tests fast while leaving no tests verifying SQL, serialization, or payment contracts, verification quality has dropped. Move tests to the right layer instead of discarding evidence.

## 15. Example Decision Matrix: A Test That Will Not Run

Suppose a developer reports: "The `SubscriptionRenewalService` test is hard to run and occasionally fails."

| Experiment | Hypothetical result | Next diagnosis |
| --- | --- | --- |
| Run minimal test via CLI | Pass | Basic runner works |
| Run same test in IDE | Not discovered | Fix IDE/JUnit configuration |
| Run service test alone multiple times | Fails near midnight | Check clock/timezone |
| Inject `Clock.fixed` | Boundary date failures vanish | Confirmed hidden time dependency |
| Replace gateway with fake | No more network timeouts | Isolate external boundary for unit tests |
| Run repository adapter with DB container | SQL tests stabilize | Keep integration tests for persistence |
| Run suite in parallel | Two tests write to same subscription ID | Isolate data or fix shared state |

This is hypothetical data illustrating the workflow, not measured output from the current repository. A real diagnosis must record actual results from each experiment.

**Multiple causes can coexist:** the IDE configuration is wrong and the service also has hardcoded dependencies. Fixing the IDE does not eliminate the design problem; refactoring the service does not fix the runner on its own.

## 16. Workflow for Improving Testability Without Redundant Abstractions

1. **Pick one critical behavior.** Start with a rule that has real bugs or risks.
2. **Write a characterization test.** Capture current behavior before moving code.
3. **Identify nondeterministic sources.** Time, randomness, environment, network, database, global state.
4. **Extract pure logic.** Separate calculations/decisions from I/O if the boundary is meaningful.
5. **Place seams at boundaries.** Inject `Clock`, repository ports, or gateways when substitution is needed.
6. **Use just enough test doubles.** Stubs/fakes for unit/component; real dependencies for integration boundaries.
7. **Preserve contracts and side effects.** Verify commit ordering, events, retries, idempotency, and errors.
8. **Run tests in target environments.** CLI, IDE, and CI must have compatible configurations.
9. **Re-measure feedback.** Runtime, flaky rate, setup, failure diagnosis, and behavioral coverage.
10. **Review structure after each step.** Did coupling genuinely drop, or did wrappers/interfaces merely increase?
11. **Remove old code paths once all callers migrate.** Search for callers, DI registrations, and reflection before deleting.
12. **Stop when tests are clear enough and boundaries are stable enough.** Do not keep abstracting just to chase a number.

### Decision Flowchart

```mermaid
flowchart TD
    A["Test is hard to run or hard to write"] --> B{"Is the test discovered and started?"}
    B -->|"No"| C["Check runner, source set, JDK, and dependencies"]
    B -->|"Yes"| D{"Does the failure reproduce in a fixed environment?"}
    D -->|"No"| E["Check flakiness, clock, random, resources, and shared state"]
    D -->|"Yes"| F{"Does difficulty vanish when replacing boundary dependencies?"}
    F -->|"Yes"| G["Review seams, dependency direction, and side effects"]
    F -->|"No"| H["Shrink fixture, assertions, and reproduction"]
    E --> H
    G --> I["Choose tooling fix or refactor matching the root cause"]
    H --> I
    C --> J["Re-run minimal test"]
    J --> B
    I --> K["Re-verify behavior, contract, and appropriate test layers"]
```

The flowchart helps organize investigation. Not every failure follows a single path; you can step back when new evidence emerges.

## 17. Common Diagnostic Mistakes

1. **"A difficult test is a code smell."** Tests can be difficult because of the runner, environment, or data.
2. **"No tests failed means tests passed."** You must confirm the count of discovered and executed tests.
3. **"Adding timeouts will fix flaky tests."** Timeouts may simply hide races, readiness issues, or deadlocks.
4. **"Sleep stabilizes tests."** Sleeps are usually slow and remain timing-dependent.
5. **"More mocks mean more testable code."** Excessive mocks can reflect coupling and assertions on internals.
6. **"Every class needs an interface."** Abstractions must have meaningful boundaries and contracts.
7. **"Unit tests must test the database."** SQL/transactions belong in integration tests; unit tests can verify pure policies.
8. **"Integration tests are bad."** Integration tests are required for protocols, persistence, and runtime behavior.
9. **"100% coverage means zero bugs."** Coverage does not evaluate assertion quality or business correctness.
10. **"A low mutation score is always a design fault."** It can be caused by test setup, un-triggerable mutants, or tool configuration.
11. **"A constructor with many dependencies is always a Large Class."** Examine cohesion and reasons to change.
12. **"An unmockable service must be rewritten."** It may only need a single seam at a boundary.
13. **"Fake repositories prove SQL is right."** Fakes do not verify queries, constraints, or transactions.
14. **"Testing through HTTP is enough."** Low-level policy tests may still be missing.
15. **"Green unit tests prove end-to-end correctness."** Integration boundaries and contracts still require verification.
16. **"Static methods are always bad."** Pure static functions can be easy to test; static mutable state and hidden dependencies are what cause trouble.
17. **"Clock must be injected into every class."** Only classes that actually read time need it.
18. **"Splitting every method into a class makes testing easy."** Too many tiny classes can increase indirection and Middle Man.
19. **"Flaky tests are only caused by weak CI."** They can stem from race conditions or global state in production/tests.
20. **"Deleting slow tests is optimization."** Move verification to the right layer instead of dropping contracts.
21. **"A test should only assert one thing."** A test needs enough assertions to protect a behavior; assertion count alone does not determine quality.
22. **"Tests must verify every internal call."** Prefer outputs and contract-level side effects.
23. **"Refactoring until tests pass is enough."** You must verify behavior, APIs, data, and side effects.
24. **"Every difficulty must be solved by refactoring."** If the runner is misconfigured, fix the runner.
25. **"Lacking easy-to-write tests means the system is unmaintainable."** Assess scope, risk, and existing verification capabilities before concluding.

## 18. Practice Exercises

### Scenario A — Tests Not Discovered

A class has JUnit 5 annotations, yet the Gradle report shows 0 tests executed. Tests run when invoking the method manually inside the IDE.

Questions:

1. Is this already evidence of a test-resistant design?
2. Which JDK, test engine, source set, and plugins should be checked?
3. What does a standalone minimal test help distinguish?
4. When should you start reading the production class structure?
5. What evidence confirms the issue is fixed?

### Scenario B — Test Must Boot the Entire Application

A shipping fee calculation requires the Spring context, a database, Redis, and a message broker.

Questions:

1. Does the calculation actually need these dependencies?
2. Can a pure policy with explicit inputs/outputs be extracted?
3. Which boundaries still need integration tests?
4. If the test fixture constructs too many objects, is it Large Class or object graph coupling?
5. How do you avoid creating interfaces for every class?

### Scenario C — Test Fails Near Midnight

A test checks subscription expiration, yet the result changes depending on the day it runs.

Questions:

1. Is it timezone, `LocalDate.now()`, or a grace period?
2. How can `Clock.fixed` verify this?
3. Which tests protect the exact expiration date?
4. If each tenant has a different timezone, where does timezone configuration belong?
5. Does `Clock` need to be injected into domain objects?

### Scenario D — Test Flaky Under Parallel Runs

A payment test and a refund test share the same subscription ID in a shared database.

Questions:

1. Is this a test environment fault or shared mutable state?
2. How do you isolate data per test/worker?
3. Can transaction rollback be used, and what are its limits?
4. If production also has two workers processing the same subscription, what mechanism is needed?
5. Which tests protect idempotency and concurrency?

### Scenario E — Mocking Too Many Collaborators

A service test needs 14 mocks and many expectations about method call ordering.

Questions:

1. Is the test verifying behavior or implementation details?
2. Can collaborators be grouped by responsibility?
3. Is there a pure policy buried inside the service?
4. Which mocks represent genuine external boundaries?
5. Would a fake or integration test be simpler?

### Scenario F — Fast Tests That Miss SQL Bugs

The team switched all tests to fake repositories so the suite runs fast. After release, a new query returns wrong results due to column mapping.

Questions:

1. Which test was removed?
2. Can unit tests with fakes coexist with database integration tests?
3. Which contracts must be tested on the repository adapter?
4. Should both layers share the same fixtures?
5. How do you measure feedback time while keeping persistence evidence?

### Capstone Exercise — Testability Diagnostic Profile

Pick a difficult test in a hypothetical system and complete:

| Item | Evidence to record |
| --- | --- |
| Behavior under test | Specific business rule or contract |
| Symptom | Not discovered, slow, flaky, hard setup, or hard assertions |
| Reproduction | Command, environment, inputs, outputs |
| Runner/tooling | JDK, engine, source set, profile, plugin |
| Environment | DB, network, container, timezone, locale, port |
| Dependency graph | Classes, collaborators, I/O, global state |
| Test seam | Clock, repository, gateway, storage, random |
| Test double | Stub, fake, mock, spy, or real dependency |
| Design evidence | Hidden dependencies, side effects, cohesion, coupling |
| Counter-evidence | Runner error, unstable environment, missing fixture |
| Related smell | Long Method, Large Class, Feature Envy, Duplicate Code, Shotgun Surgery, or insufficient evidence |
| Smallest action | Fix tooling, fixture, seam, policy, or boundary |
| Post-fix verification | Unit, component, contract, integration, E2E |
| Metrics | Runtime, flaky rate, discovery, coverage, mutation, diagnosis time |
| Remaining risk | Side effects, concurrency, API, transactions, data |
| Stopping point | Reproducible tests, clear contracts, no redundant abstractions |

Conclude with one of the following options:

- **TOOLING/ENVIRONMENT FRICTION:** confirmed runner or environment as the primary cause.
- **DESIGN-DRIVEN TEST DIFFICULTY:** evidence of dependencies, hidden state, or responsibilities causing test difficulty.
- **MIXED:** both tooling and design issues exist.
- **INSUFFICIENT EVIDENCE:** unable to reproduce or isolate the cause yet.

State one follow-up experiment that could falsify your conclusion. A good diagnosis must be verifiable and revisable when new evidence appears.

## Key Takeaways

**Tooling-driven test difficulty and design-driven test difficulty can produce the exact same symptoms, yet require different remedies.** Reproduce the smallest test, verify the runner/environment, draw the dependency graph, and try substituting dependencies at boundaries. If the cause is tooling, fix configuration or fixtures. If the cause is hidden state, hardcoded dependencies, side effects mixed with logic, or unclear responsibilities, choose small refactorings such as Inject Clock, Extract Policy, Move Method, or separating Adapters. Use unit, contract, integration, and E2E tests at the right layers; interpret coverage, mutation, flaky rates, and runtimes in context. **Do not refactor solely because a test is hard, and do not blame tooling when the structure is hiding business decisions.**
