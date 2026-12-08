# Reducing Implementation Coupling Without Removing Business Relationships

**Dependency Injection (DI)** is often introduced with a compelling example: instead of letting `SubscriptionService` instantiate `JdbcSubscriptionRepository` directly, you pass a `SubscriptionRepository` into its constructor. When switching from in-memory storage to a database or using a fake in tests, the service code may not have to change at all.

From that, it is easy to draw the wrong conclusion: "DI eliminates all dependencies between components." In reality, **DI reduces unnecessary coupling to how a capability is implemented, without removing the business relationships that require components to collaborate**.

If the subscription enrollment rule is "only eligible customers may be enrolled, and a welcome message is sent only after saving succeeds," the service still needs to know how **eligibility assessment**, **enrollment persistence**, and **welcome notification** coordinate. That is an intentional dependency on **contracts and business semantics**, not a design flaw simply because the service has multiple dependencies.

In the **Design Tradeoffs** chapter of the **DEPENDENCY_INJECTION** module, this lesson distinguishes *technical coupling* from *business coupling*, clarifies the limits of Inversion of Control (IoC), practices constructor injection with a composition root in plain Java, and tests the guarantees that must still hold even when swapping adapters.

## 1. Two kinds of dependencies that should not be equated

Consider a subscription enrollment service:

```text
Enrollment request
    → assess eligibility
    → if eligible: save enrollment
    → after saving succeeds: send notification
```

You can identify two very different questions:

1. **Which technology or implementation performs each step?** For example, assessing via an API, persisting via JDBC, and notifying via email.
2. **Why must these steps run, and how do they relate to one another?** For example, do not save an enrollment when rejected; do not send a success notification before persistence succeeds.

The first question concerns **implementation choices**. The second concerns **business rules and workflow**.

| Aspect | Implementation coupling | Business relationship |
| --- | --- | --- |
| Core question | "*How* is this work performed?" | "*What* must happen and under which conditions?" |
| Example | `JdbcSubscriptionStore`, SMTP library, HTTP client | Save only if eligible; notify only after saving succeeds |
| What DI typically improves | Lets consumers accept interfaces/ports and lets the root choose adapters | Makes required collaborators explicit in the constructor |
| What DI does **not** automatically solve | Proper adapter config and resource/lifecycle correctness without design and tests | Business ordering, consistency, transactions, retries, idempotency |
| When this part changes | Often only the adapter or composition root changes if the contract holds | Usually requires changing service/domain policies and business tests |

**The goal is not zero dependencies.** The goal is for dependencies to be **explicit, meaningful, stable at the right layer, and easy to verify**.

### 1.1. Three levels of coupling to distinguish

To analyze this more precisely, we can separate three levels:

- **Concrete implementation coupling:** Business code imports `SqlClient`, calls `new Jdbc...`, or handles vendor-specific exceptions directly.
- **Contract coupling:** Business code depends on `EligibilityGateway.assess(...)` and the `ELIGIBLE/INELIGIBLE` result.
- **Semantic/workflow coupling:** Business code requires "only save after an eligible result" and "do not notify after a save failure."

DI primarily helps **replace concrete implementation coupling with contract coupling**. Semantic coupling may remain mandatory for the product to be correct.

Do not treat "coupling" as automatically bad. When a service implements a use case, depending on the necessary ports and the rules between them is **intentional coupling**. Conversely, a service knowing about a JDBC driver or environment URL just to perform the same use case is usually coupling worth reducing.

## 2. A before/after example: changing instantiation, keeping business rules

### 2.1. Before DI: implementations leak straight into the service

A version tightly bound to infrastructure might look like this:

```java
// Sketch example, not a standalone runnable file.
final class SubscriptionService {
    private final VendorEligibilityClient eligibility =
            new VendorEligibilityClient("https://eligibility.example");
    private final JdbcSubscriptionStore store =
            new JdbcSubscriptionStore("jdbc:...");
    private final SmtpWelcomeSender notifier =
            new SmtpWelcomeSender("smtp.example");

    EnrollmentResult enroll(EnrollmentRequest request) {
        var decision = eligibility.callRemoteApi(request);

        if (decision.isRejected()) {
            return EnrollmentResult.REJECTED;
        }

        store.insertSubscription(request);
        notifier.sendWelcome(request);
        return EnrollmentResult.ENROLLED;
    }
}
```

This class is simultaneously deciding:

- Which eligibility provider to use;
- Which storage technology to use;
- Which notification provider to use;
- How URLs/connections are configured;
- The business sequence when eligible or ineligible.

When you only want to test the rule "rejected applicants are not saved," tests may still depend on the network or database. Changing providers risks directly touching the business class.

### 2.2. After DI: ports hold capabilities, the service holds the sequence

Instead of instantiating them itself, the service accepts three contracts:

```java
interface EligibilityGateway {
    Eligibility assess(EnrollmentRequest request);
}

interface EnrollmentStore {
    void save(Enrollment enrollment);
}

interface WelcomeNotifier {
    void notifyEnrolled(Enrollment enrollment);
}
```

And uses constructor injection:

```java
SubscriptionService(
        EligibilityGateway eligibility,
        EnrollmentStore store,
        WelcomeNotifier notifier) {
    this.eligibility = java.util.Objects.requireNonNull(eligibility);
    this.store = java.util.Objects.requireNonNull(store);
    this.notifier = java.util.Objects.requireNonNull(notifier);
}
```

The business class still executes **assess → save if valid → notify after save**. The difference is that it does not need to know **who** performs each capability or **who** creates each adapter.

This is **Inversion of Control** from a composition perspective: authority over implementation selection and instantiation timing moves outside the consumer; business behavior stays where responsibility for that behavior belongs.

### 2.3. Dependency graph after refactoring

```mermaid
flowchart TD
    Root["Composition root"]
    Service["SubscriptionService<br/>use case"]
    Eligibility["EligibilityGateway<br/>port"]
    Store["EnrollmentStore<br/>port"]
    Notify["WelcomeNotifier<br/>port"]
    RiskAdapter["RiskApiAdapter"]
    JdbcAdapter["JdbcEnrollmentAdapter"]
    MailAdapter["SmtpWelcomeAdapter"]

    Root -->|"creates and injects"| Service
    Service -->|"assesses"| Eligibility
    Service -->|"saves when eligible"| Store
    Service -->|"sends after save"| Notify
    RiskAdapter -.->|"implements"| Eligibility
    JdbcAdapter -.->|"implements"| Store
    MailAdapter -.->|"implements"| Notify
    Root -.->|"selects/configures"| RiskAdapter
    Root -.->|"selects/configures"| JdbcAdapter
    Root -.->|"selects/configures"| MailAdapter
```

The edges from the service to the three ports are **essential dependencies of the use case**. The edges from adapters to ports are contract implementation relationships. Replacing `RiskApiAdapter` with another adapter does not eliminate the need to **assess enrollment eligibility**.

*This diagram depicts the intended architecture; JDBC/SMTP adapter names are illustrative. The next section uses plain Java adapters so it runs standalone.*

## 3. Semantic contracts are what bind layers together

A port is not just a Java signature. It is a **commitment regarding data, outcomes, and errors**. For example:

| Port | Normal outcome | Failure cases | What the consumer relies on |
| --- | --- | --- | --- |
| `EligibilityGateway.assess(request)` | `ELIGIBLE` or `INELIGIBLE` | `EligibilityUnavailableException` when unable to assess | `INELIGIBLE` is a genuine rejection decision, not a network error |
| `EnrollmentStore.save(enrollment)` | Returns normally when persistence satisfies its commitment | Exception if saving fails; real infrastructure may also produce uncertain state | If the method returns normally, the service may proceed to the next step |
| `WelcomeNotifier.notifyEnrolled(enrollment)` | Returns normally per the port's delivery guarantee | Exception when sending fails | The service must know whether notification failure affects the overall use case outcome |

If a new adapter still `implements EligibilityGateway` yet **returns `INELIGIBLE` on an API timeout**, the Java types may match completely while **business semantics are broken**. The service will reject customers instead of recognizing that the eligibility system is experiencing an outage.

Therefore, saying "swap implementations without editing the service" always carries an implicit condition:

> **The replacement implementation must preserve the data, error, and behavioral contracts and the guarantees the consumer actually depends on.**

This is the intersection of the **Dependency Inversion Principle (DIP)**, the **Liskov Substitution Principle**, and dependency contract design. DI is how objects are supplied; DIP speaks to depending toward abstractions; safe substitutability still requires semantics and tests.

### 3.1. Avoid interfaces that merely mask a vendor API

An interface like the following looks abstract, yet still locks the consumer to JDBC:

```java
interface EnrollmentStore {
    java.sql.ResultSet execute(String sql)
            throws java.sql.SQLException;
}
```

If the service has to construct SQL and process a `ResultSet`, switching the implementation to HTTP still forces edits to the service. A port shaped around the use case's needs is better:

```java
interface EnrollmentStore {
    void save(Enrollment enrollment);
}
```

Here, **technical coupling is reduced** by not leaking SQL/JDBC across the boundary. Yet the service still intentionally depends on the semantics of `save`: if saving fails, it must not proceed as if it had succeeded.

## 4. Plain Java program: swappable implementations, preserved business relationships

Create `BusinessCouplingDemo.java`. The example uses only Java SE, requiring no DB, HTTP, or DI container. The adapters log events into a list so you can observe the sequence and results.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class BusinessCouplingDemo {

    enum Eligibility {
        ELIGIBLE,
        INELIGIBLE
    }

    enum EnrollmentResult {
        ENROLLED,
        REJECTED
    }

    // Input data is an immutable value object.
    static final class EnrollmentRequest {
        private final String customerId;
        private final String planCode;

        EnrollmentRequest(String customerId, String planCode) {
            if (customerId == null || customerId.isBlank()
                    || planCode == null || planCode.isBlank()) {
                throw new IllegalArgumentException(
                        "Customer ID and plan code must not be blank");
            }
            this.customerId = customerId;
            this.planCode = planCode;
        }

        String customerId() {
            return customerId;
        }

        String planCode() {
            return planCode;
        }
    }

    static final class Enrollment {
        private final String customerId;
        private final String planCode;

        Enrollment(String customerId, String planCode) {
            this.customerId = Objects.requireNonNull(customerId);
            this.planCode = Objects.requireNonNull(planCode);
        }

        String customerId() {
            return customerId;
        }

        String planCode() {
            return planCode;
        }
    }

    static final class EligibilityUnavailableException
            extends RuntimeException {
        EligibilityUnavailableException(String message) {
            super(message);
        }
    }

    interface EligibilityGateway {
        // INELIGIBLE = assessed and rejected.
        // Infrastructure unable to assess => throw error, do not return INELIGIBLE.
        Eligibility assess(EnrollmentRequest request);
    }

    interface EnrollmentStore {
        // Normal return = saved successfully per port contract.
        void save(Enrollment enrollment);
    }

    interface WelcomeNotifier {
        void notifyEnrolled(Enrollment enrollment);
    }

    // Use case holds business rules. It knows no concrete adapters.
    static final class SubscriptionService {
        private final EligibilityGateway eligibility;
        private final EnrollmentStore store;
        private final WelcomeNotifier notifier;

        SubscriptionService(
                EligibilityGateway eligibility,
                EnrollmentStore store,
                WelcomeNotifier notifier) {
            this.eligibility =
                    Objects.requireNonNull(eligibility, "eligibility");
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        EnrollmentResult enroll(EnrollmentRequest request) {
            Objects.requireNonNull(request, "request");

            Eligibility result = Objects.requireNonNull(
                    eligibility.assess(request),
                    "EligibilityGateway returned null");

            if (result == Eligibility.INELIGIBLE) {
                return EnrollmentResult.REJECTED;
            }

            // This ordering is a BUSINESS RELATIONSHIP to preserve.
            Enrollment enrollment = new Enrollment(
                    request.customerId(), request.planCode());

            store.save(enrollment);
            notifier.notifyEnrolled(enrollment);
            return EnrollmentResult.ENROLLED;
        }
    }

    // Simulated adapter: swap decision without editing the service.
    static final class FixedEligibilityAdapter
            implements EligibilityGateway {
        private final Eligibility decision;
        private final List<String> events;

        FixedEligibilityAdapter(
                Eligibility decision, List<String> events) {
            this.decision = Objects.requireNonNull(decision);
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public Eligibility assess(EnrollmentRequest request) {
            events.add("assess:" + request.customerId());
            return decision;
        }
    }

    static final class InMemoryEnrollmentStore
            implements EnrollmentStore {
        private final Map<String, Enrollment> data =
                new LinkedHashMap<>();
        private final List<String> events;

        InMemoryEnrollmentStore(List<String> events) {
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public void save(Enrollment enrollment) {
            Objects.requireNonNull(enrollment);
            if (data.putIfAbsent(
                    enrollment.customerId(), enrollment) != null) {
                throw new IllegalStateException(
                        "Duplicate enrollment for customer "
                                + enrollment.customerId());
            }
            events.add("save:" + enrollment.customerId());
        }

        int size() {
            return data.size();
        }
    }

    static final class RecordingWelcomeNotifier
            implements WelcomeNotifier {
        private final List<String> events;

        RecordingWelcomeNotifier(List<String> events) {
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public void notifyEnrolled(Enrollment enrollment) {
            events.add("notify:" + enrollment.customerId());
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: select implementations and inject into use case.
        List<String> events = new ArrayList<>();
        EligibilityGateway eligibility =
                new FixedEligibilityAdapter(Eligibility.ELIGIBLE, events);
        InMemoryEnrollmentStore store =
                new InMemoryEnrollmentStore(events);
        WelcomeNotifier notifier =
                new RecordingWelcomeNotifier(events);

        SubscriptionService service =
                new SubscriptionService(eligibility, store, notifier);

        EnrollmentResult result = service.enroll(
                new EnrollmentRequest("C-101", "STANDARD"));

        System.out.println("Result: " + result);
        System.out.println("Events: " + events);
        System.out.println("Stored: " + store.size());
    }
}
```

Run with **JDK 11 or later**:

```bash
javac BusinessCouplingDemo.java
java BusinessCouplingDemo
```

Expected output:

```text
Result: ENROLLED
Events: [assess:C-101, save:C-101, notify:C-101]
Stored: 1
```

The program demonstrates three things at once:

- **Adapters are swappable:** The service only accepts `EligibilityGateway`, `EnrollmentStore`, and `WelcomeNotifier`.
- **Business rules do not disappear:** It still decides not to save when `INELIGIBLE` and only notifies after `save` succeeds.
- **The composition root is where wiring happens:** `main` chooses adapters, instantiates them, and passes them into the constructor. Later, this section can be replaced with DI container configuration while keeping the use case unchanged.

### 4.1. Swapping an adapter without changing enrollment rules

Suppose another adapter evaluates by credit score, or fetches data from a different API. The composition root can pass the new implementation:

```java
// Conceptual illustration: a real adapter would have its own code and configuration.
EligibilityGateway gateway = new ExternalEligibilityAdapter(client);
SubscriptionService service =
        new SubscriptionService(gateway, store, notifier);
```

*This snippet is not part of the standalone runnable file; `ExternalEligibilityAdapter`, `client`, `store`, and `notifier` represent objects declared at bootstrap.*

The prerequisite for safe substitution is that `ExternalEligibilityAdapter` honors the contract—especially not using `INELIGIBLE` to mask connection errors. When contracts remain stable, **business orchestration logic does not need to depend on a specific provider**.

Conversely, if the business policy changes to "allow provisional enrollment when eligibility cannot be verified and review it later," that is a **business rule change**. You need to add a status like `PENDING_REVIEW`, decide where it is persisted, and test the new flow. Changing a binding alone is insufficient and should not be used to hide such a change.

### 4.2. Looking along two axes: changing implementation vs. changing behavior

| Change | Can only the adapter/root change? | Must changing the use case be considered? |
| --- | --- | --- |
| Switch persistence from file to JDBC while keeping `save` semantics | Usually yes | No, if the contract and guarantees remain intact |
| Swap email provider while keeping "send request accepted" semantics | Possibly | No, if delivery guarantees match the old contract |
| Change assessment API while preserving `ELIGIBLE/INELIGIBLE` meaning | Possibly | No |
| Allow enrolling first and reviewing later | Insufficient | Yes, because workflow order and business states changed |
| Require not sending email before transaction commit | Insufficient if current flow sends early | May need transaction/outbox and boundary changes |
| Move synchronous handling to an asynchronous queue | Sometimes swapping the adapter is not enough | May need to change delivery contract, retries, and states |
| Change "ineligible" to "data unavailable" | No; changing output meaning breaks the contract | Semantics and policy must be clarified |

**DI's promise is not "every change is just a configuration edit."** A more useful promise is **swapping non-business details without spilling changes into business logic**, when contracts are genuinely stable.

## 5. Plain Java testing: keeping business coupling, swapping technical coupling

If an abstraction simplifies testing, that is a good sign; yet tests must prove that **critical guarantees still hold**, not merely that a constructor accepts the right types.

Create `BusinessCouplingTest.java` next to the demo file:

```java
import java.util.ArrayList;
import java.util.List;

public class BusinessCouplingTest {

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void testEligibleSequence() {
        List<String> events = new ArrayList<>();

        BusinessCouplingDemo.EligibilityGateway gateway = request -> {
            events.add("assess:" + request.customerId());
            return BusinessCouplingDemo.Eligibility.ELIGIBLE;
        };

        BusinessCouplingDemo.EnrollmentStore store = enrollment ->
                events.add("save:" + enrollment.customerId());

        BusinessCouplingDemo.WelcomeNotifier notifier = enrollment ->
                events.add("notify:" + enrollment.customerId());

        var service = new BusinessCouplingDemo.SubscriptionService(
                gateway, store, notifier);

        var result = service.enroll(
                new BusinessCouplingDemo.EnrollmentRequest(
                        "C-201", "STANDARD"));

        check(result == BusinessCouplingDemo.EnrollmentResult.ENROLLED,
                "Eligible customer must be enrolled");
        check(events.equals(List.of(
                "assess:C-201", "save:C-201", "notify:C-201")),
                "Business ordering changed: " + events);
    }

    static void testIneligibleSkipsEffects() {
        List<String> events = new ArrayList<>();

        BusinessCouplingDemo.EligibilityGateway gateway = request -> {
            events.add("assess:" + request.customerId());
            return BusinessCouplingDemo.Eligibility.INELIGIBLE;
        };

        BusinessCouplingDemo.EnrollmentStore store = enrollment ->
                events.add("unexpected-save");

        BusinessCouplingDemo.WelcomeNotifier notifier = enrollment ->
                events.add("unexpected-notify");

        var service = new BusinessCouplingDemo.SubscriptionService(
                gateway, store, notifier);

        var result = service.enroll(
                new BusinessCouplingDemo.EnrollmentRequest(
                        "C-202", "STANDARD"));

        check(result == BusinessCouplingDemo.EnrollmentResult.REJECTED,
                "Ineligible customer must be rejected");
        check(events.equals(List.of("assess:C-202")),
                "Rejected customer must not be saved or notified");
    }

    static void testInfrastructureFailureIsNotRejection() {
        List<String> events = new ArrayList<>();

        BusinessCouplingDemo.EligibilityGateway unavailable = request -> {
            events.add("unavailable:" + request.customerId());
            throw new BusinessCouplingDemo.EligibilityUnavailableException(
                    "Simulated eligibility outage");
        };

        var service = new BusinessCouplingDemo.SubscriptionService(
                unavailable,
                enrollment -> events.add("unexpected-save"),
                enrollment -> events.add("unexpected-notify"));

        boolean failed = false;
        try {
            service.enroll(new BusinessCouplingDemo.EnrollmentRequest(
                    "C-203", "STANDARD"));
        } catch (BusinessCouplingDemo.EligibilityUnavailableException e) {
            failed = true;
        }

        check(failed, "Infrastructure outage must propagate");
        check(events.equals(List.of("unavailable:C-203")),
                "Outage must not cause downstream effects");
    }

    static void testStoreFailurePreventsNotification() {
        List<String> events = new ArrayList<>();

        var service = new BusinessCouplingDemo.SubscriptionService(
                request -> BusinessCouplingDemo.Eligibility.ELIGIBLE,
                enrollment -> {
                    events.add("save-failed");
                    throw new IllegalStateException("Storage unavailable");
                },
                enrollment -> events.add("unexpected-notify"));

        boolean failed = false;
        try {
            service.enroll(new BusinessCouplingDemo.EnrollmentRequest(
                    "C-204", "STANDARD"));
        } catch (IllegalStateException e) {
            failed = true;
        }

        check(failed, "Storage failure must propagate");
        check(events.equals(List.of("save-failed")),
                "Do not notify if save failed");
    }

    static void testNotificationFailureDoesNotRollbackAutomatically() {
        List<String> events = new ArrayList<>();

        var store = new BusinessCouplingDemo.InMemoryEnrollmentStore(events);
        var service = new BusinessCouplingDemo.SubscriptionService(
                request -> BusinessCouplingDemo.Eligibility.ELIGIBLE,
                store,
                enrollment -> {
                    events.add("notify-failed");
                    throw new IllegalStateException("Notification failed");
                });

        boolean failed = false;
        try {
            service.enroll(new BusinessCouplingDemo.EnrollmentRequest(
                    "C-205", "STANDARD"));
        } catch (IllegalStateException e) {
            failed = true;
        }

        check(failed, "Notification failure must be visible");
        check(store.size() == 1,
                "A prior successful save is not auto-rolled back");
        check(events.equals(List.of(
                "save:C-205", "notify-failed")),
                "Unexpected side effects");
    }

    static void testAlternativeAdapterKeepsServiceUnchanged() {
        List<String> trace = new ArrayList<>();

        var store = new BusinessCouplingDemo.InMemoryEnrollmentStore(trace);
        var notifier = new BusinessCouplingDemo.RecordingWelcomeNotifier(
                trace);

        var service = new BusinessCouplingDemo.SubscriptionService(
                new BusinessCouplingDemo.FixedEligibilityAdapter(
                        BusinessCouplingDemo.Eligibility.INELIGIBLE, trace),
                store,
                notifier);

        var result = service.enroll(
                new BusinessCouplingDemo.EnrollmentRequest(
                        "C-206", "STANDARD"));

        check(result == BusinessCouplingDemo.EnrollmentResult.REJECTED,
                "New adapter must preserve rejection semantics");
        check(store.size() == 0, "Rejected request must not be saved");
        check(trace.equals(List.of("assess:C-206")),
                "Unexpected adapter interactions");
    }

    public static void main(String[] args) {
        testEligibleSequence();
        testIneligibleSkipsEffects();
        testInfrastructureFailureIsNotRejection();
        testStoreFailurePreventsNotification();
        testNotificationFailureDoesNotRollbackAutomatically();
        testAlternativeAdapterKeepsServiceUnchanged();
        System.out.println("PASS: contract, business flow and adapter swap");
    }
}
```

Run:

```bash
javac BusinessCouplingDemo.java BusinessCouplingTest.java
java BusinessCouplingTest
```

Expected output:

```text
PASS: contract, business flow and adapter swap
```

### 5.1. What do these tests actually protect?

| Test | Guarantee protected |
| --- | --- |
| `testEligibleSequence` | Assesses eligibility, then **saves before notifying** |
| `testIneligibleSkipsEffects` | Rejection is a normal outcome; neither saved nor notified |
| `testInfrastructureFailureIsNotRejection` | Assessment outage is not conflated with a rejection decision |
| `testStoreFailurePreventsNotification` | If saving fails, notification does not proceed |
| `testNotificationFailureDoesNotRollbackAutomatically` | Notification failure after saving does not automatically roll back data |
| `testAlternativeAdapterKeepsServiceUnchanged` | Swap adapter via constructor injection without modifying the service |

These tests verify **business relationships across ports**, without binding the service to JDBC, HTTP, or email technology.

For real adapters, you still need **contract tests** checking data/error translation and **integration tests** for the infrastructure. A fake that always returns `ELIGIBLE` cannot prove that the real eligibility API handles timeouts, missing data, and rejection decisions properly.

### 5.2. Do not assert call order when order has no meaning

Overly detailed mock tests make code hard to refactor. Not every call order is a business rule. For example, two independent reads can be reordered without affecting the output; a test enforcing their order causes false failures.

In this example, **assess before save** and **save before notify** are explicitly stated commitments, so testing order is appropriate. If the system later switches to sending notifications via an outbox, tests must be updated to match the **new business contract** rather than clinging to a synchronous `notifyEnrolled` call.

## 6. DI does not solve multi-step consistency

Consider this critical block:

```java
store.save(enrollment);
notifier.notifyEnrolled(enrollment);
return EnrollmentResult.ENROLLED;
```

There are at least three outcomes:

1. **Save and notification succeed:** The service returns `ENROLLED`.
2. **Save fails:** Notification is not called.
3. **Save succeeds, notification fails:** The enrollment record already exists, yet the service call throws an exception.

Case 3 exposes a **business relationship requiring an explicit decision**, not a "DI flaw." A different interface or container does not automatically turn two operations into a single transaction.

In a real system, you must decide:

- Does `ENROLLED` mean **saved** or **saved and notification sent**?
- Can notification be sent asynchronously? Is an **outbox** mechanism needed?
- If the entire use case is retried, is an **idempotency key** needed to avoid duplicates?
- If saving fails with an unknown commit outcome, return an **uncertain** status or re-check?
- Across multiple infrastructures, how far can a transaction reach?

These are **business, consistency, and system architecture decisions**, which cannot be "hidden" behind an abstraction without clarifying the contract.

### 6.1. Do not use fakes to dodge hard decisions

A fake can make `store.save` always succeed and `notifyEnrolled` never fail. Unit tests will pass, yet that does not prove production will handle I/O failures, timeouts, or duplicate requests correctly.

Distinguish between:

- **Use-case unit tests:** Verify rules and handling of outcomes/errors defined by the ports.
- **Adapter contract tests:** Verify implementations honor those conventions.
- **Wiring tests:** Verify the root selects the right adapters, scopes, and instances.
- **Integration tests:** Verify effects and failures against real infrastructure.
- **Operational/resilience tests:** Verify retries, idempotency, and uncertain-state cases.

Not every DI lesson needs an entire test pipeline, but you must know **what each test category protects**.

## 7. If business rules are core, do not accidentally push them all into adapters

Here is a variation worth considering: `EligibilityGateway` in the example directly returns an `ELIGIBLE/INELIGIBLE` decision. This fits when "eligibility assessment" is a **delegated capability** and that contract is accepted by the product. However, if the rule "which customers may subscribe" is a **mandatory domain policy owned by the application**, you should not push the entire rule into an infrastructure adapter just to keep the service short.

An alternative architecture can separate **external facts** from the **domain decision**:

```java
// Conceptual model; types are not defined in the runnable file.
interface CustomerRiskFacts {
    RiskSnapshot loadRiskFacts(String customerId);
}

final class SubscriptionPolicy {
    boolean mayEnroll(RiskSnapshot risk, Plan plan) {
        // Domain rule owned by the application.
        return /* business condition */;
    }
}

final class EnrollmentUseCase {
    private final CustomerRiskFacts riskFacts;
    private final SubscriptionPolicy policy;
    // ...
}
```

*Symbols `RiskSnapshot`, `Plan`, and the return condition must be defined per actual business logic; this is an architectural sketch, not compilable Java.*

Then:

- The adapter provides **facts** by querying an external system.
- The domain policy decides **whether enrollment is permitted**.
- The use case orchestrates **check → save → notify**.

DI still separates **creating and selecting the fact source**, while the relationship between **domain rules and input facts** is intentional rather than coupling to be eliminated.

### 7.1. Where rules live is the critical question

| If… | Direction to consider |
| --- | --- |
| Rules are owned by the product and change often with business needs | Keep them in an easily testable domain/service/policy |
| An external service is the official authority deciding eligibility | Use a port representing the decision, with clear semantics and errors |
| The external source only supplies metrics or facts | Use a port to fetch facts, and let a domain policy decide |
| Rules vary intentionally by configuration | Inject an appropriate strategy/policy, while documenting supported variants |
| Multiple steps must uphold a single invariant | Place orchestration and transaction boundaries where the invariant is owned |

Some coupling to domain policies is **what we want to keep**: it expresses the exact purpose of the application.

## 8. Abstractions also have costs

An interface is not free. Adding ports, adapters, container configuration, and binding tests can increase:

- The number of files, types, and lookup points needed to follow a flow.
- Debugging indirection: from service through interface to adapter and infrastructure.
- The number of bindings, qualifiers, and configuration variants that can go wrong.
- Scope/lifecycle management responsibility when resources are shared or per-request.
- The cost of writing fakes, contract tests, and integration tests to protect the abstraction's true meaning.
- The risk of "premature design" for implementations that do not exist and may never be needed.

Conversely, **omitting abstractions at the right boundaries** can sharply raise the cost of changing infrastructure or testing.

### 8.1. Practical tradeoff table

| Option | Pros | Costs/risks | When appropriate |
| --- | --- | --- | --- |
| Use concrete classes directly, **injected via constructor** | Fewer classes; dependencies stay visible | Consumer knows concrete type; harder to swap implementations | Stable, internal collaborators with no contract-based substitution needed |
| Consumer-driven port + concrete adapter | Decouples infrastructure, easy fakes, narrow API | More types and contracts to maintain | DB/HTTP/email boundaries, multiple adapters, important contracts |
| "One-to-one" interface for every class | Structural uniformity | Many hollow abstractions, costly maintenance | Rarely worthwhile without a specific goal |
| Inject factory/provider | Creates resources at the right time/scope | More complex ownership and cleanup | Each task needs a fresh, lazy, or request-scoped resource |
| DI container | Automates wiring/scopes per framework | Config, scanning, bindings, and runtime errors harder to see | Large graphs, rich scopes, need for uniform management |
| Manual DI at composition root | Transparent, minimal framework coupling | Long bootstrap when graph grows large | Learning, small/medium apps, or design foundation before a container |

Do not adopt a rule that "every class must have an interface to count as DI." For example, a constructor can still accept a concrete `Clock` or `PriceCalculator` if appropriate. **Dependency injection** is how collaborators are supplied; **abstraction** is a separate design decision, even though they often work together.

### 8.2. When does an interface become worthwhile?

A port is usually worth creating when there is at least one clear reason:

1. The consumer needs a **stable capability** that can be backed by different infrastructure.
2. The system has a **module or architectural boundary** that should keep vendor APIs out of the domain.
3. An independent **test double** is needed to test behavior without hitting real infrastructure.
4. Multiple valid implementations exist across environments or profiles.
5. An API **narrower than the implementation** is needed to limit the permissions and knowledge a consumer carries.

You do not necessarily need **two production implementations** right away. However, creating an interface solely on "we might need it later" without identifying a stable contract can be over-engineering.

## 9. Do not confuse hiding dependencies with reducing coupling

### 9.1. Service locator does not create business independence

```java
final class SubscriptionService {
    EnrollmentResult enroll(EnrollmentRequest request) {
        EligibilityGateway eligibility =
                GlobalContainer.get(EligibilityGateway.class);
        EnrollmentStore store =
                GlobalContainer.get(EnrollmentStore.class);
        // ...
    }
}
```

This removes constructor parameters, yet **does not eliminate dependencies**. It also hides the service's needs and increases coupling to a global container lookup mechanism. The business relationships still exist, while tests and wiring become harder.

Constructor injection shows them explicitly:

```java
SubscriptionService(
        EligibilityGateway eligibility,
        EnrollmentStore store,
        WelcomeNotifier notifier)
```

This is useful information for readers, the composition root, and tests. **A long constructor is not automatically a bug**; if it grows unusually long, analyze the actual responsibilities rather than automatically hiding them behind a container.

### 9.2. A dependency bag does not reduce real relationships

```java
// Sketch with record (Java 16+), not part of the Java 11 demo file.
record AllDependencies(
        EligibilityGateway eligibility,
        EnrollmentStore store,
        WelcomeNotifier notifier,
        ReportingPort reports,
        BillingPort billing,
        AuditPort audit
) {}
```

Changing the constructor to `SubscriptionService(AllDependencies deps)` reduces visible parameters, yet does not prove the service only needs three capabilities for enrollment. If the service starts grabbing arbitrary collaborators from `deps`, actual coupling can increase.

A parameter object is valuable when the data or capabilities **truly form a cohesive concept**—for instance, `RetrySettings` with attempts, delay, and timeout. It is not a default way to bundle unrelated services.

### 9.3. Overly generic interfaces hide business meaning

An overly broad abstraction such as:

```java
interface GenericGateway {
    Object execute(String operation, Map<String, Object> payload);
}
```

can collapse all three business ports into a single method. The consumer must then know hidden command strings and data schemas, making runtime errors likely, contracts hard to verify, and requirements invisible from the constructor.

**Good contracts describe the exact capabilities consumers need**, such as `assess`, `save`, and `notifyEnrolled`, rather than an overly generic dynamic invocation mechanism.

## 10. Decoupling technical concerns while preserving responsibility order

A positive sign after refactoring is being able to swap adapters while still clearly identifying **who owns each decision step**.

```mermaid
flowchart TD
    Request["Enrollment request"]
    Service["SubscriptionService"]
    Assess["EligibilityGateway.assess"]
    Decision{"ELIGIBLE?"}
    Reject["REJECTED<br/>no data persisted"]
    Save["EnrollmentStore.save"]
    Notify["WelcomeNotifier.notifyEnrolled"]
    Done["ENROLLED"]
    Error["Report error, do not fake REJECTED"]

    Request --> Service --> Assess
    Assess -->|"valid result"| Decision
    Assess -->|"unreachable"| Error
    Decision -->|"No"| Reject
    Decision -->|"Yes"| Save
    Save -->|"success"| Notify -->|"success"| Done
    Save -->|"failure"| Error
    Notify -->|"failure"| Error
```

The diagram shows that business steps remain **coupled conditionally**. Adapters should not arbitrarily alter workflow order by sending emails on their own, persisting elsewhere, or silently retrying the entire use case unless that is an agreed contract at the appropriate layer.

You must also distinguish **saved outcome from notification outcome**: the diagram groups failures into one branch for readability, but in a real system, failure at each step has a different impact and needs its own policy.

### 10.1. If you see business coupling, what should you do?

You do not need to eliminate it at all costs. Instead:

- Place it in the responsible **use case/application service** or domain policy.
- Name ports after their business meaning.
- Specify preconditions, postconditions, and failure states clearly.
- Write tests for invariants such as "rejected does not save" or "save failure does not notify."
- Split a use case only when there are **distinct reasons to change** or responsibilities have grown too broad.
- Consider events/outbox or orchestration for distributed workflows, while explicitly specifying consistency and retries rather than assuming "emitting an event" removes coupling.

An `EnrollmentCreated` event still carries business semantics and a schema that publisher and subscriber must agree on. Switching from synchronous calls to a message queue can reduce temporal and deployment coupling, yet typically **increases requirements around delivery, versioning, idempotency, and observability**.

## 11. Dependencies also have time and lifecycle dimensions

DI does not only place interfaces between classes; it builds a **concrete object graph** with varying lifetimes.

In `BusinessCouplingDemo`, the fake adapters are created in `main` and own no connections that must be closed. If you swap to real JDBC or HTTP client adapters:

- The composition root creates and configures clients/pools.
- Adapters use resources according to contract.
- The service only calls ports and does not close borrowed resources itself.
- The client/pool owner closes them once all consumers stop using them.
- Short-lived sessions/transactions can be created by an injected factory and closed per operation.

### 11.1. Do not let a service wrongly own shared resources

```java
// Bootstrap pattern: types represent real infrastructure examples.
try (HttpClientHandle sharedClient = openClient()) {
    EligibilityGateway eligibility =
            new ApiEligibilityAdapter(sharedClient);
    WelcomeNotifier notifier =
            new HttpWelcomeNotifier(sharedClient);

    SubscriptionService service =
            new SubscriptionService(eligibility, store, notifier);

    service.enroll(request);
} // Root closes sharedClient after service finishes using it.
```

*`HttpClientHandle`, `openClient`, `ApiEligibilityAdapter`, `HttpWelcomeNotifier`, `store`, and `request` are illustrative names; this snippet is not part of the runnable Java file in Section 4.*

In a server handling many requests, the root must ensure the client is closed **after all related requests/tasks finish**. If a singleton service holds a request-only adapter, the reference can remain non-null even after the underlying resource's lifetime has ended. **Scope and ownership are design tradeoffs independent of using interfaces.**

### 11.2. Do not infer thread safety from constructor sharing

An `InMemoryEnrollmentStore` using a plain `LinkedHashMap` as in the example is **not suitable for concurrent writes without additional synchronization**. The composition root can inject the same instance into multiple services, yet doing so does not make the object thread-safe.

When choosing scope, evaluate: mutable state, consumer count, concurrent access, transactions, closing behavior, and target resources. A DI container can manage scopes, yet cannot by itself prove concurrency correctness or idempotency.

## 12. Evaluating an abstraction before adding another interface

A decision to introduce a port should bring **concrete benefits outweighing its costs**. You can use this table in a design session:

| Question | If the answer is "Yes" | Recommendation |
| --- | --- | --- |
| Is this a DB/HTTP/email or vendor API boundary? | Technology swaps are plausible | A business port is usually helpful |
| Does the consumer need only a small slice of an implementation's API? | The concrete interface is too wide | Create a narrow port on the consumer side |
| Must two implementations uphold the same result/error semantics? | There is a testable contract | Write contract tests for both |
| Is a fake needed to test rules without hitting infrastructure? | Tests currently depend on the environment | Constructor injection and a clear port help |
| Is the implementation a stable helper with no side effects? | No clear need for substitution | Inject the concrete class; avoid redundant interfaces |
| Does the rule belong to a team-owned domain? | Should not be buried in an adapter | Keep policy/domain behavior explicit |
| Is the dependency count growing inexplicably? | Multiple responsibilities may be mixed | Build a method × dependency matrix before splitting |
| Are there short-lived resources or shared state? | Scope/ownership affect correctness | Design factories/scopes and test lifecycles |

You can follow a pragmatic sequence:

1. State the **use case goal** and the invariants that must not break.
2. List the **required collaborators** needed to uphold those invariants.
3. Distinguish **replaceable infrastructure** details from **domain policy**.
4. Choose abstractions for boundaries with clear justification.
5. Apply constructor injection and wire at the composition root.
6. Test business behavior through ports, adapters against contracts, and wiring.
7. Review scope, ownership, and failure modes in real environments.
8. Avoid expanding abstractions just to satisfy formal slogans like "never import a concrete class anywhere." The composition root **must** know concrete implementations to build the graph.

## 13. Common misconceptions

| Misconception | More accurate view |
| --- | --- |
| "DI removes all coupling between classes." | DI reduces coupling to **creation and implementations**, while contract/business coupling remains intentional. |
| "Having an interface makes swapping any implementation safe." | Only safe if both preserve **data, error, and behavioral contracts**. |
| "A use case should not know the order of port calls." | If the order is a **business rule**, the use case must express and test it. |
| "A constructor with many dependencies is definitely wrong." | Analyze cohesion and reasons to change; count is only a signal. |
| "Putting everything in a container solves transactions and retries." | Containers do not automatically guarantee distributed workflow consistency. |
| "Using events eliminates coupling." | Events change the kind of coupling, adding schemas and delivery/idempotency demands. |
| "Passing fake tests means the real adapter works." | Real adapters still require contract/integration tests. |
| "A service taking interfaces can be shared across all threads." | Thread safety and scope must be verified separately. |
| "More interfaces always make a system more flexible." | Unnecessary interfaces add indirection, configuration, and maintenance costs. |
| "Just shorten constructors with a dependency bag." | Coupling still exists and may become hidden from readers. |

**A good DI design does not try to strip relationships out of the domain. It makes the right relationships clear and isolates infrastructure churn where it belongs.**

## 14. Practice exercises

**Exercise 1 — Classifying coupling.** An `OrderService` calls `new JdbcOrderRepository()` and also requires deducting inventory before confirming an order. Identify which part is implementation coupling and which is a business rule. When refactoring to constructor injection, what can leave the service and what must stay?

**Exercise 2 — Adapter violating its contract.** Modify `FixedEligibilityAdapter` so that when simulating a network error it returns `INELIGIBLE`. Which test should fail? Why do the return types still compile while the system wrongly rejects customers?

**Exercise 3 — Dropping business ordering.** Change `SubscriptionService.enroll` to call `notifier.notifyEnrolled` **before** `store.save`. Which test catches this? Describe a scenario where persistence fails yet the customer already received a success notification.

**Exercise 4 — One port or several ports?** A `SubscriptionGateway` class has `assess`, `save`, `notify`, and `listReports`. Enrollment only needs the first three, while reporting only needs the last. Propose narrow consumer-side ports and explain why having more interfaces **can** reduce coupling per use case.

**Exercise 5 — Unnecessary interface.** A pure, immutable `PercentageFormatter` helper has one implementation and no external resources. Is a `PercentageFormatterPort` required? State the concrete benefit needed before deciding to introduce an interface.

**Exercise 6 — Changing business policy.** The product wants unverified customers to enroll in a `PENDING_REVIEW` state. Sketch changes to the return type, persistence state, notification, and tests. Why is swapping the `EligibilityGateway` binding alone insufficient?

**Exercise 7 — Failure after saving.** Have `WelcomeNotifier` throw an exception after a successful `save`. Identify the resulting state and propose retry/outbox/idempotency approaches for a production system. Distinguish a business change from simply swapping implementations.

**Exercise 8 — Scope and ownership.** Two adapters receive the same shared HTTP client from the composition root. If one adapter closes the client after one call, what happens to the other consumer? State who should be the owner and how to test shutdown ordering.

**Exercise 9 — Practicing design decisions.** In a system with `CatalogService`, `PricingPolicy`, `RemoteTaxClient`, and `Clock`, decide which dependencies warrant ports and which can be injected as concrete classes. Evaluate based on infrastructure volatility, contracts, testability, and real complexity—not class count alone.

## 15. Takeaways

**Dependency Injection reduces coupling to implementations and assembly, without eliminating the need for components to collaborate to fulfill business logic.** A use case still has to interpret port outcomes, enforce rules, protect side-effect ordering, and handle errors per contract. Those are necessary relationships, not automatically technical debt.

Constructor injection makes dependencies explicit; the **composition root** chooses adapters, scopes, and resource ownership; **IoC** moves instantiation and assembly outside the consumer. Before scaling up to a DI container, plain Java with fakes and contract tests is enough to prove what can be swapped, what must remain semantically stable, and what must change when the business itself evolves.

**The goal of design is not "minimum coupling at all costs," but "the right kind of coupling in the right place, with proportionate abstraction cost."**
