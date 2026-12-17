# Creating a Test Harness for Legacy Code and Incrementally Improving Design

Legacy code is often written before a comprehensive automated test suite exists. A single class might read from a database, fetch the system date/time, evaluate business rules, update data, and send emails all at once. Without a reliable test harness, changing structure is risky: a refactoring that looks like it merely reorganizes code can accidentally alter results, the order of side effects, or error handling.

The goal of this practice is to build a **safe test harness** for an existing flow, and then use that harness to improve the design in small increments. We will start by observing behavior through the public API, setting up an isolated test environment, capturing current behavior with characterization tests, creating seams for hidden dependencies, extracting pure rules out of the legacy class, and continuing development with Red–Green–Refactor.

There is no need to rewrite the entire system before testing. We need a slice small enough to run, observe, and improve without losing control.

## 1. Practice Scenario

Suppose the system has a subscription renewal feature. The legacy class loads the subscription from a static DAO, fetches the current date directly, calculates the expiration date and plan fee, updates the database, and then sends a confirmation email.

```java
import java.time.LocalDate;

public final class LegacyRenewalService {
    public RenewalResult renew(String subscriptionId) {
        Subscription subscription = LegacyDatabase.load(subscriptionId);
        if (subscription == null) {
            throw new SubscriptionNotFoundException(subscriptionId);
        }
        if (subscription.status() != SubscriptionStatus.ACTIVE) {
            throw new IllegalStateException("Subscription is not active");
        }

        LocalDate today = LocalDate.now();
        LocalDate baseDate = subscription.expiresOn().isBefore(today)
            ? today
            : subscription.expiresOn();
        LocalDate newExpiry = baseDate.plusMonths(1);

        long fee = subscription.plan() == Plan.PREMIUM
            ? 199_000L
            : 99_000L;

        Subscription renewed = subscription.withExpiry(newExpiry);
        LegacyDatabase.update(renewed);
        LegacyMailer.send(
            subscription.email(),
            "Subscription renewed: " + subscription.id()
        );

        return new RenewalResult(subscription.id(), newExpiry, fee);
    }
}
```

This illustrative snippet has several traits that make testing harder:

- `LegacyDatabase` is a static call, so tests cannot pass a fake repository directly.
- `LocalDate.now()` reads the machine's current date, making the expired-subscription branch hard to reproduce on a fixed date.
- `LegacyMailer.send(...)` creates an external side effect.
- Renewal date and fee rules are mixed with read/write operations.
- The order of reading, updating, and sending notifications cannot be clearly observed by looking only at the return value.

Simplified domain types for the example:

```java
import java.time.LocalDate;

public enum Plan { BASIC, PREMIUM }

public enum SubscriptionStatus { ACTIVE, CANCELLED }

public record Subscription(
    String id,
    Plan plan,
    SubscriptionStatus status,
    LocalDate expiresOn,
    String email
) {
    public Subscription withExpiry(LocalDate newExpiry) {
        return new Subscription(id, plan, status, newExpiry, email);
    }
}

public record RenewalResult(String subscriptionId, LocalDate expiresOn, long fee) {}

public final class SubscriptionNotFoundException extends RuntimeException {
    public SubscriptionNotFoundException(String id) {
        super("Subscription not found: " + id);
    }
}
```

This is a hypothetical scenario for practice. Class names, fee amounts, and renewal policies must be replaced with the real contracts of the system you are working on.

## 2. First Step: Identify Behaviors to Protect

Before modifying code, identify what callers can observe. Do not start with a list of private methods to test. Describe the behavior of `renew(subscriptionId)` via results, persisted state, and side effects.

With the illustrative policy, an initial example table can be drawn up:

| Initial State | Expected Outcome | Side Effects |
|---|---|---|
| ACTIVE subscription, expiry date in the future, BASIC plan | Expiry advances by one month; fee 99,000 | Updates subscription and requests sending one email. |
| ACTIVE subscription, expiry date in the future, PREMIUM plan | Expiry advances by one month; fee 199,000 | Updates subscription and requests sending one email. |
| ID not found | Throws `SubscriptionNotFoundException` | No update and no email sent. |
| Non-ACTIVE subscription | Throws business error | No update and no email sent. |
| Expired subscription | Renewal date calculated from current date plus one month | Needs clock control for stable expected values. |

This table is an example plan, not tests that must all be written at once. Pick a small flow with easy fixture setup and few dependencies first. For the first example, use an ACTIVE subscription whose expiry date is in the future to avoid depending on the real date boundary. After creating a seam for time, add tests for expired cases.

Explicitly note unknowns as well: is the fee calculated before or after the update? Is the email sent if the update fails? If sending the email fails after the database has been updated, what is the business outcome? Do not guess these answers; check requirements or existing behavior in a safe environment.

## 3. Creating a Safe Test Execution Path Before Refactoring

When legacy code calls databases and mail clients directly, the first characterization test may be an integration test. The goal is to execute through the public API while controlling external resources.

A suitable test harness requires:

- A dedicated test database, dedicated schema, or transactions with reliable cleanup.
- A local mail sink or sandbox so real emails are not sent.
- Fixture data created separately per test.
- Explicit test endpoint and credential configuration.
- Cleanup mechanisms that run even when assertions fail.
- Logs sufficient for diagnosis without recording credentials or unnecessary personal data.

If the application already has configuration to swap datasource and mail endpoints in a test profile, use it. If not, create configuration hooks at the infrastructure boundary before running tests. Do not run characterization tests against a production database or send real messages just to capture behavior.

### Initial Characterization Test Example

The snippet below illustrates calling the public API and checking results via a test database and mail sink. `testDatabase` and `mailSink` are test-environment fixtures, not standard JUnit APIs.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class LegacyRenewalServiceCharacterizationTest {
    @Test
    void renewsAnActiveBasicSubscription() {
        LocalDate oldExpiry = LocalDate.now().plusMonths(2);
        testDatabase.insert(subscription(
            "SUB-100", Plan.BASIC, SubscriptionStatus.ACTIVE,
            oldExpiry, "learner@example.test"
        ));

        LegacyRenewalService service = new LegacyRenewalService();
        RenewalResult result = service.renew("SUB-100");

        assertEquals(oldExpiry.plusMonths(1), result.expiresOn());
        assertEquals(99_000L, result.fee());
        assertEquals(
            oldExpiry.plusMonths(1),
            testDatabase.load("SUB-100").expiresOn()
        );
        assertEquals(1, mailSink.messages().size());
    }
}
```

This test chooses an expiry date in the future so the `baseDate = today` branch is not used. Expected is derived from the policy "future expiry date plus one month", not by copying the formula from the service to compute the result. Reading back from the database confirms the service persisted the change, and the mail sink confirms the requested side effect.

In a real system, `@BeforeEach`/`@AfterEach` fixtures, `@TempDir`, Testcontainers, or a dedicated test profile may be needed. Use your project's existing mechanisms and ensure tests can run independently. If a static dependency cannot be controlled, the next step is to create a small seam rather than using reflection to call private helpers.

### Characterization Tests Document Behavior, Not Judge Requirements

The first test reflects observed behavior. If a bug is discovered, log it separately and confirm with the business owner before changing expected values. Do not silently alter rules inside a commit described only as a refactor.

## 4. Creating the First Seam: Wrapping the Static Database

Once the characterization test runs, a small interface can be created to replace static database calls. Start with a forwarding adapter that still calls the legacy API internally:

```java
import java.util.Optional;

public interface SubscriptionRepository {
    Optional<Subscription> findById(String id);
    void save(Subscription subscription);
}
```

```java
public final class LegacySubscriptionRepository
    implements SubscriptionRepository {

    @Override
    public Optional<Subscription> findById(String id) {
        return Optional.ofNullable(LegacyDatabase.load(id));
    }

    @Override
    public void save(Subscription subscription) {
        LegacyDatabase.update(subscription);
    }
}
```

This adapter does not replace the database yet. It just places a named boundary with a contract so the service no longer has to call `LegacyDatabase` directly. This transitional step is useful because you can migrate incrementally while still using the legacy storage system.

Next, add a constructor accepting the repository and retain the legacy constructor for compatibility with existing callers during the transition:

```java
public final class LegacyRenewalService {
    private final SubscriptionRepository subscriptions;

    public LegacyRenewalService() {
        this(new LegacySubscriptionRepository());
    }

    public LegacyRenewalService(SubscriptionRepository subscriptions) {
        this.subscriptions = subscriptions;
    }

    // The renew behavior is migrated incrementally to use subscriptions.
}
```

There is no need to update every caller in the same step. The default constructor can preserve legacy behavior while tests and new callers use constructor injection. Once all callers have migrated, removing the default constructor can be considered in a separate change.

## 5. Creating Seams for Mail and Time

### 5.1. Wrapping the Mail Client

Similar to the database, define a port for notification requests:

```java
public interface RenewalNotificationGateway {
    void sendRenewalConfirmation(String email, String subscriptionId);
}
```

The legacy adapter continues to call the static mail client:

```java
public final class LegacyRenewalNotificationGateway
    implements RenewalNotificationGateway {

    @Override
    public void sendRenewalConfirmation(String email, String subscriptionId) {
        LegacyMailer.send(
            email,
            "Subscription renewed: " + subscriptionId
        );
    }
}
```

Now the service can accept a fake notification gateway in unit tests, while production continues using the legacy adapter.

### 5.2. Injecting Clock

Replace direct `LocalDate.now()` calls with `Clock`:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class RenewalDatePolicy {
    private final Clock clock;

    public RenewalDatePolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public LocalDate nextExpiry(LocalDate currentExpiry) {
        LocalDate today = LocalDate.now(clock);
        LocalDate baseDate = currentExpiry.isBefore(today)
            ? today
            : currentExpiry;
        return baseDate.plusMonths(1);
    }
}
```

In production, the composition root can pass `Clock.systemDefaultZone()` if the policy uses the confirmed default time zone, or a clock with a business `ZoneId`. In tests, use `Clock.fixed(...)` to set a specific point in time. Do not replace `LocalDate.now()` with a hard-coded date in production.

## 6. Extracting Business Rules into Pure Policies

Once characterization tests and seams are in place, extract fee calculation into a policy that does not read databases, send emails, or fetch system time itself:

```java
public final class RenewalFeePolicy {
    public long feeFor(Plan plan) {
        return switch (plan) {
            case BASIC -> 99_000L;
            case PREMIUM -> 199_000L;
        };
    }
}
```

The policy takes explicit data and returns a result. Its tests can run very fast:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class RenewalFeePolicyTest {
    private final RenewalFeePolicy policy = new RenewalFeePolicy();

    @Test
    void chargesTheBasicPlanFee() {
        assertEquals(99_000L, policy.feeFor(Plan.BASIC));
    }

    @Test
    void chargesThePremiumPlanFee() {
        assertEquals(199_000L, policy.feeFor(Plan.PREMIUM));
    }
}
```

Expected values are explicitly taken from the example fee table. If fees come from configuration or change by date, model that source explicitly instead of letting the policy read environment variables or databases itself.

## 7. Converting the Service into a Dependency-Injected Use Case

Once ports and policies exist, the service can be gradually migrated into an orchestrating handler:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class RenewSubscriptionHandler {
    private final SubscriptionRepository subscriptions;
    private final RenewalNotificationGateway notifications;
    private final RenewalDatePolicy dates;
    private final RenewalFeePolicy fees;

    public RenewSubscriptionHandler(
        SubscriptionRepository subscriptions,
        RenewalNotificationGateway notifications,
        RenewalDatePolicy dates,
        RenewalFeePolicy fees
    ) {
        this.subscriptions = Objects.requireNonNull(subscriptions);
        this.notifications = Objects.requireNonNull(notifications);
        this.dates = Objects.requireNonNull(dates);
        this.fees = Objects.requireNonNull(fees);
    }

    public RenewalResult handle(String subscriptionId) {
        Subscription current = subscriptions.findById(subscriptionId)
            .orElseThrow(() -> new SubscriptionNotFoundException(subscriptionId));

        if (current.status() != SubscriptionStatus.ACTIVE) {
            throw new IllegalStateException("Subscription is not active");
        }

        LocalDate newExpiry = dates.nextExpiry(current.expiresOn());
        long fee = fees.feeFor(current.plan());

        Subscription renewed = current.withExpiry(newExpiry);
        subscriptions.save(renewed);
        notifications.sendRenewalConfirmation(current.email(), current.id());

        return new RenewalResult(current.id(), newExpiry, fee);
    }
}
```

This example keeps the save-then-notify order from the legacy code. In a real system, if sending notification fails after saving succeeds, a separate retry policy, outbox, or delivery status must be defined. Do not arbitrarily alter side-effect ordering during a refactoring step.

The handler now uses `RenewalDatePolicy` injected via its constructor. Thus, date calculations are tested independently; the handler simply coordinates reading, status checking, calculating results, saving, and sending notifications.

## 8. Testing the Handler with In-Memory Fakes

Once the handler receives ports via its constructor, the database and mail client can be replaced with fakes. Example fake repository:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemorySubscriptionRepository
    implements SubscriptionRepository {

    private final Map<String, Subscription> data = new HashMap<>();

    public InMemorySubscriptionRepository(Subscription... initial) {
        for (Subscription subscription : initial) {
            data.put(subscription.id(), subscription);
        }
    }

    @Override
    public Optional<Subscription> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Subscription subscription) {
        data.put(subscription.id(), subscription);
    }
}
```

Recording fake for notifications:

```java
import java.util.ArrayList;
import java.util.List;

public final class RecordingRenewalNotificationGateway
    implements RenewalNotificationGateway {

    private final List<String> recipients = new ArrayList<>();

    @Override
    public void sendRenewalConfirmation(String email, String subscriptionId) {
        recipients.add(email + "|" + subscriptionId);
    }

    public List<String> sentRequests() {
        return List.copyOf(recipients);
    }
}
```

Test with a fixed clock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class RenewSubscriptionHandlerTest {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.parse("2026-05-10T10:00:00Z"), ZoneOffset.UTC
    );

    @Test
    void renewsAnActiveSubscriptionAndRecordsNotification() {
        var current = new Subscription(
            "SUB-1", Plan.BASIC, SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 7, 10), "learner@example.test"
        );
        var repository = new InMemorySubscriptionRepository(current);
        var notifications = new RecordingRenewalNotificationGateway();
        var dates = new RenewalDatePolicy(FIXED_CLOCK);
        var handler = new RenewSubscriptionHandler(
            repository, notifications, dates, new RenewalFeePolicy()
        );

        RenewalResult result = handler.handle("SUB-1");

        assertEquals(LocalDate.of(2026, 8, 10), result.expiresOn());
        assertEquals(99_000L, result.fee());
        assertEquals(
            LocalDate.of(2026, 8, 10),
            repository.findById("SUB-1").orElseThrow().expiresOn()
        );
        assertEquals(
            List.of("learner@example.test|SUB-1"),
            notifications.sentRequests()
        );
    }

    @Test
    void extendsAnExpiredSubscriptionFromTheFixedCurrentDate() {
        var expired = new Subscription(
            "SUB-2", Plan.PREMIUM, SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 4, 1), "premium@example.test"
        );
        var repository = new InMemorySubscriptionRepository(expired);
        var notifications = new RecordingRenewalNotificationGateway();
        var dates = new RenewalDatePolicy(FIXED_CLOCK);
        var handler = new RenewSubscriptionHandler(
            repository, notifications, dates, new RenewalFeePolicy()
        );

        RenewalResult result = handler.handle("SUB-2");

        assertEquals(LocalDate.of(2026, 6, 10), result.expiresOn());
        assertEquals(199_000L, result.fee());
    }

    @Test
    void doesNotNotifyWhenSubscriptionIsNotActive() {
        var cancelled = new Subscription(
            "SUB-3", Plan.BASIC, SubscriptionStatus.CANCELLED,
            LocalDate.of(2026, 7, 10), "cancelled@example.test"
        );
        var repository = new InMemorySubscriptionRepository(cancelled);
        var notifications = new RecordingRenewalNotificationGateway();
        var dates = new RenewalDatePolicy(FIXED_CLOCK);
        var handler = new RenewSubscriptionHandler(
            repository, notifications, dates, new RenewalFeePolicy()
        );

        assertThrows(IllegalStateException.class, () -> handler.handle("SUB-3"));

        assertEquals(List.of(), notifications.sentRequests());
        assertEquals(
            SubscriptionStatus.CANCELLED,
            repository.findById("SUB-3").orElseThrow().status()
        );
    }
}
```

Types `Subscription`, `Plan`, `SubscriptionStatus`, `RenewalResult`, and the exceptions are illustrative domain/application models. Tests use `Clock.fixed`, so renewal dates produce stable outcomes. The fake repository and notification gateway are created per test, avoiding shared state and allowing persisted data verification.

## 9. Keeping Characterization Tests While Adding Unit Tests

After having unit tests for policies and handlers, do not immediately delete the initial characterization tests. The two test groups guard different risks:

| Test Group | What Is Protected | Required Infrastructure |
|---|---|---|
| Characterization/integration test | Legacy flow through public API, database mapping, and mail sink connectivity | Test database and mail sink/sandbox. |
| Policy unit test | Fee rules, renewal dates, and boundary cases | Real objects, fixed clock. |
| Handler unit test | Orchestration of reading, checking, saving, and notifying | Fake repository and recording gateway. |
| Adapter integration test | SQL/ORM mapping, transactions, provider requests/responses | Compatible database or HTTP server/sandbox. |

Once real adapters are thoroughly tested and old characterization tests add no further value, trimming or replacing them can be considered. Removing tests must be justified by risk coverage, not merely because new unit tests run faster.

## 10. Improving Design in Small Increments

A practical roadmap can be divided as follows:

1. **Step A — Establish baseline:** Run the public flow in an isolated environment and record results, persisted data, and side effects.
2. **Step B — Wrap one dependency:** Create a repository adapter forwarding to the static DAO; rerun characterization tests.
3. **Step C — Inject repository:** Add a constructor accepting the port, keeping the old initialization path during transition; rerun tests.
4. **Step D — Wrap notifications:** Create the gateway and forwarding adapter; verify emails are still requested just as before.
5. **Step E — Control time:** Inject `Clock`, add fixed-date tests, and verify expired cases.
6. **Step F — Extract policies:** Separate fee/date calculations into pure components and write independent unit tests.
7. **Step G — Test handler:** Use fakes to test results and side effects without needing a database or mail provider.
8. **Step H — Remove legacy paths:** Once callers have migrated and tests confirm, remove default constructors or temporary adapters no longer needed.
9. **Step I — Integration testing:** Verify database and notification adapters work against compatible infrastructure.

After each step, run relevant tests before moving to the next step. If a test turns red, determine whether it failed due to changed behavior, broken fixtures, or misconfigured adapters. Do not bundle many large steps into one edit before running tests.

## 11. Preserving Behavior During Refactoring

When the goal is improving structure, pay special attention to details that might change unintentionally:

- Expiry date condition: `isBefore` differs from `isEqual` and `isAfter`.
- End-of-month addition behavior, e.g. adding one month to day 31 may produce the last day of the next month.
- Time zone used to convert an instant to a business date.
- Currency units, numeric types, overflow, and rounding methods.
- Which statuses are allowed to renew.
- Ordering of database save and notification delivery.
- Exception types and when exceptions are thrown.
- Behavior when the database succeeds but sending email fails.
- Safe repeatability (idempotency) when clients retry requests.

Do not change policies on your own simply because the old way looks unpretty. If you want to fix a bug, create a test expressing the desired behavior and separate that change from pure refactoring whenever possible.

## 12. Handling Situations Where Full Characterization Tests Are Not Yet Possible

You may encounter cases where a legacy class depends on a service without a sandbox, non-copyable data, or a static API that cannot be configured. Reduce scope instead of skipping verification:

- Find a smaller public flow that can run in a test environment.
- Use database snapshots or anonymized fixtures if data policy permits.
- Create a forwarding adapter at the closest boundary to swap endpoints or data sources.
- Test pure calculation parts only after extracting them via a small, reviewable change.
- Explicitly note what remains unverified and add integration/contract tests when the environment is ready.

Do not pretend that a fake database proves real SQL works, or that a mock mail client proves the provider receives emails. Stating the limits of each test helps reviewers understand the available evidence.

## 13. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Refactoring an entire class before establishing a baseline | Cannot tell which behaviors changed | Create characterization tests for one critical flow first. |
| Testing private methods directly | Tests couple to internal structure | Call public APIs or use cases; extract policies if independent responsibilities exist. |
| Mocking everything from the start | Tests may verify mock interactions without protecting state | Use initial integration tests when needed, then add fakes at appropriate ports. |
| Using the production database to capture behavior | Risk of mutating real data | Use a test database/schema and isolated data. |
| Keeping `LocalDate.now()` in policies needing date boundary tests | Tests change depending on the day they run | Inject `Clock` or pass dates explicitly. |
| Separating logic and changing rules simultaneously | Hard to distinguish refactoring from bug fixing | Capture behavior first, separate business changes into distinct tests. |
| Deleting characterization tests too early | Loss of evidence for cross-adapter behavior | Keep tests until corresponding risks are covered at the right level. |
| Assuming fakes prove real databases | Misses queries, transactions, constraints, and locking | Add integration tests against compatible databases. |

## 14. Checklist for Completing a Legacy Test Harness

- [ ] Selected a valuable public flow to start with.
- [ ] Have an isolated test environment that does not touch production databases or services.
- [ ] Characterization test records outputs, persisted state, and critical side effects.
- [ ] Expected values are derived from requirements or confirmed behavior, without copying algorithms.
- [ ] Hidden dependencies are listed: database, mail, clock, random, files, and configuration.
- [ ] Each new seam is added via a small change and protected by tests.
- [ ] Pure rules are extracted with explicit inputs and unit tests.
- [ ] Handler can be tested with fakes without needing real infrastructure.
- [ ] Tests verify both outcomes and contractually required state/side effects.
- [ ] Side-effect ordering, exceptions, transactions, and boundary cases are preserved.
- [ ] Real adapters have integration tests for properties fakes cannot simulate.
- [ ] Prior tests still pass after every refactoring step.

## 15. Practice Exercise

A `LegacySubscriptionService` has a `renew(subscriptionId)` method with these traits:

- Reads subscriptions using a static DAO.
- Uses the system's current date to calculate the new expiry date.
- Calculates fees for BASIC or PREMIUM plans.
- Updates the database then sends a confirmation email.
- Has no unit tests yet.

Follow this sequence:

1. Write a behavior table for ACTIVE, CANCELLED, and non-existent IDs.
2. Set up a test database and mail sink; write a characterization test via `renew` for an ACTIVE subscription with a future expiry date.
3. Assert the return value, data read back from the database, and recorded messages.
4. Create `SubscriptionRepository` along with a forwarding adapter to the static DAO; rerun the characterization test.
5. Inject the repository via constructor and create a fake repository in unit tests.
6. Create `RenewalNotificationGateway` and a recording fake; verify rejected cases send no notifications.
7. Inject `Clock.fixed` and add a test for an expired subscription where the renewal date is calculated from the fixed date.
8. Extract `RenewalFeePolicy` and write tests for BASIC/PREMIUM.
9. Rename a private helper or merge two helpers, then rerun tests to confirm tests do not depend on internal names and structure.
10. Write an integration test for the database adapter and explain why a fake repository cannot replace that test.

After each step, record which tests ran, what changed, and why the result remains equivalent. If an old bug is discovered, log the fix requirement and desired test separately instead of silently changing expected values.

## Conclusion

To improve legacy code safely, build a test harness through public behavior before changing structure. Start with an isolated environment and characterization tests, then wrap each hidden dependency behind small seams, inject repositories/gateways/clocks, extract pure rules into policies, and test handlers with fakes. Keep cross-adapter tests for risks fakes cannot simulate. Each step should be small, repeatable, and preserve confirmed behavior; in doing so, legacy code can gradually join the Red–Green–Refactor cycle without rewriting everything at once.
