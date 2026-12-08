# Live and Simulated Environment Adapter Suites for Testing

## 1. Scenario: One Application, Two Execution Environments

Consider a **booking** application: when a user confirms a booking, the system needs to perform two operations outside business logic:

1. **Capture payment** through a payment system.
2. **Send a confirmation notification** after payment succeeds.

In the real (*production/live*) environment, these two operations may go through provider SDKs or APIs. In the simulated (*simulation/test*) environment, tests need to observe transactions and notifications **without actually charging money or sending emails**.

If the business class calls real SDKs directly:

~~~java
class BookingService {
    void confirmBooking(String bookingId, long amountCents, String email) {
        // Code illustrating direct dependency on external systems.
        String receiptId = paymentSdk.capture(bookingId, amountCents);
        mailSdk.dispatch(email, "Confirmation " + bookingId, receiptId);
    }
}
~~~

then testing `BookingService` may require connecting to external services, needing real accounts and configuration data, running slowly, or causing unintended side effects. If `if (testing)` branches are added at every SDK call site, business code ends up having to know which environment it is running in.

**Abstract Factory** is a pattern in the **Creational Design Patterns** group that solves selecting **an entire family of related objects**. In this scenario, we can define two adapter families:

- **Live Family:** the payment adapter and notification adapter both connect to configured real services.
- **Simulation Family:** the payment adapter and notification adapter both record operations in memory for testing.

The client receives only **one factory** and uses both products through shared interfaces. The goal is to switch environments by supplying the appropriate factory, while ensuring tests never accidentally call a real product mixed with a simulated one.

> In this lesson, "live environment" means adapters wired to **external provider clients**. The runnable Java example only uses the Simulation family; Live adapters are defined to illustrate the integration boundary and must be supplied real SDK/API clients when deployed in production.

## 2. Identifying the Exact Product Families in the Problem

This is an Abstract Factory case because the client has **multiple types of external dependencies** that must be selected together based on **one execution mode**.

| Product Role | Live Family | Simulation Family |
| --- | --- | --- |
| Payment capture | `LivePaymentAdapter` calls payment client | `FakePaymentAdapter` generates fake receipt ID, records command |
| Notification sending | `LiveMessageAdapter` calls message client | `FakeMessageAdapter` stores notification content in memory |
| Family-providing factory | `LiveIntegrationFactory` | `SimulatedIntegrationFactory` |
| Consuming client | `BookingService` | **Same** `BookingService` |

The **product types** are `PaymentPort` and `MessagePort`. They have distinct responsibilities and therefore do not implement the same interface.

The **product families** are pairs of variants corresponding to the run mode. In the Simulation family, both payment and messaging are simulated. In the Live family, both target real services supplied by production configuration.

The condition making Abstract Factory appropriate here is the **environment-level coordination rule**: for fully isolated testing, related adapters must not produce real side effects; for live environments, the entire adapter suite must be consistently configured for the system the application intends to use.

### 2.1. Distinguishing two layers of abstraction

**Product interfaces** describe the behavior the business logic needs:

~~~java
interface PaymentPort {
    String capture(String bookingId, long amountCents);
}

interface MessagePort {
    void sendConfirmation(
        String email,
        String bookingId,
        String receiptId
    );
}
~~~

**Abstract Factory** describes how to request creation of those products:

~~~java
interface IntegrationFactory {
    PaymentPort createPaymentPort();
    MessagePort createMessagePort();
}
~~~

`BookingService` does not need to know whether the implementation class is `LivePaymentAdapter` or `FakePaymentAdapter`. It only needs the `PaymentPort` and `MessagePort` contracts.

**Note:** the `IntegrationFactory` interface does not need an `isTest()` method for the client to branch on. If the client uses `if (factory.isTest())` to alter business logic, environment-selection responsibility has leaked right back where it was supposed to be avoided.

### 2.2. Adapter and Abstract Factory solve two different problems

The class names include *Adapter* because they **adapt external system APIs** to the interfaces used by business logic:

- The payment SDK has `provider.captureCharge(...)`; the adapter presents it under the `PaymentPort.capture(...)` contract.
- The mail SDK has `provider.dispatch(...)`; the adapter presents it under the `MessagePort.sendConfirmation(...)` contract.

That is the role of the **Adapter pattern** (a structural pattern).

**Abstract Factory** does not translate SDK APIs itself. It is responsible for **creating and supplying the right suite of adapters** per environment. The two patterns collaborate: *Adapter gives dependencies uniform contracts; Abstract Factory selects the implementation family of those contracts.*

## 3. Structure and Dependency Direction

~~~mermaid
flowchart TB
    Root["Composition root: select execution mode"] --> Factory["IntegrationFactory"]
    Service["BookingService"] --> Factory
    Service --> Payment["PaymentPort"]
    Service --> Message["MessagePort"]
    Live["LiveIntegrationFactory"] -. "implements" .-> Factory
    Sim["SimulatedIntegrationFactory"] -. "implements" .-> Factory
    Live --> LP["LivePaymentAdapter"]
    Live --> LM["LiveMessageAdapter"]
    Sim --> FP["FakePaymentAdapter"]
    Sim --> FM["FakeMessageAdapter"]
    LP -. "implements" .-> Payment
    FP -. "implements" .-> Payment
    LM -. "implements" .-> Message
    FM -. "implements" .-> Message
    LP --> SDK1["Payment Provider Client"]
    LM --> SDK2["Message Provider Client"]
~~~

In this structure:

1. `BookingService` is the **client** of Abstract Factory, or can be initialized with the products supplied by the factory.
2. `PaymentPort` and `MessagePort` are **Abstract Products**.
3. The `Live...` and `Fake...` adapters are **Concrete Products**.
4. The two `...IntegrationFactory` classes are **Concrete Factories**.
5. The **Composition root** decides which factory to use based on environment configuration and allowlist policies.

Dependencies point toward stable interfaces. Details about SDKs, URLs, external accounts, or test fakes stay on the implementation side.

A useful design rule is: **the client does not instantiate adapters itself and does not read environment names itself**. The selection decision should live where the application is assembled, before business logic begins executing.

## 4. Defining Shared Contracts Before Implementing Adapters

To substitute the Simulation family for Live, both families must agree on the behaviors expected by business logic.

### 4.1. The PaymentPort contract

In the example:

~~~java
String receiptId = payment.capture(bookingId, amountCents);
~~~

- `bookingId` is the business identifier of the booking.
- `amountCents` is an integer amount in the smallest unit of an illustrative currency, avoiding `double` precision errors.
- When payment succeeds, the method returns a **non-empty receipt ID**.
- When payment fails, the method throws an error; it must not return a fake "success" receipt.
- A real system's contract must also clarify **idempotency**, timeouts, error code handling, retryability, and reconciliation.

In the fake, receipt IDs can carry a `SIM-` prefix to avoid confusion with real receipts, yet the client **must not branch business logic based on this prefix**. The client treats it simply as a valid receipt string under the contract.

### 4.2. The MessagePort contract

~~~java
message.sendConfirmation(email, bookingId, receiptId);
~~~

The client invokes this method **after payment capture succeeds**. In the live environment, the adapter translates the request into a provider send operation; in simulation, the adapter simply **records** the send request.

"Sent successfully" must have an agreed meaning: did the external service accept the request, was the message queued, or did the recipient actually receive it? The simple example models only a call that does not throw. Production applications must define delivery states and separate retry mechanisms.

### 4.3. Compatibility between the two product types

The factory groups two adapters by environment, yet that **does not automatically guarantee an atomic distributed transaction**. Payment capture can succeed while notification fails. In such cases, strategies like controlled retries, outbox, compensation, or state orchestration must be designed in the business and infrastructure layers.

Therefore, do not confuse **product family consistency** with **transaction workflow atomicity**. Abstract Factory solves how to create matching adapters; it does not replace error handling across external systems.

## 5. Runnable Java: Live and Simulation Factories

The following example is complete enough to save in a single file `EnvironmentAdapterDemo.java`. It runs with a standard JDK and no external libraries. Running the program executes **two test scenarios on fakes**, with no network calls, no charges, and no emails sent.

The Live family in the same file consists of adapters **delegating to provider client interfaces**. During real integration, the application supplies implementations of `PaymentProviderClient` and `MessageProviderClient` backed by the corresponding SDKs. This example does not pretend an SDK is already wired.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

// ===== 1. Abstract Products: APIs needed by business logic =====

interface PaymentPort {
    String capture(String bookingId, long amountCents);
}

interface MessagePort {
    void sendConfirmation(
        String email,
        String bookingId,
        String receiptId
    );
}

// ===== 2. Abstract Factory =====

interface IntegrationFactory {
    PaymentPort createPaymentPort();
    MessagePort createMessagePort();
}

// ===== 3. Provider clients to plug in for live environment =====
// These two interfaces represent the external SDK/API boundary,
// never used directly by BookingService.

interface PaymentProviderClient {
    String captureCharge(String bookingId, long amountCents);
}

interface MessageProviderClient {
    void dispatch(
        String destination,
        String subject,
        String body
    );
}

// ===== 4. Live Family: adapters delegating to provider clients =====

class LivePaymentAdapter implements PaymentPort {
    private final PaymentProviderClient provider;

    LivePaymentAdapter(PaymentProviderClient provider) {
        this.provider = Objects.requireNonNull(provider);
    }

    @Override
    public String capture(String bookingId, long amountCents) {
        return provider.captureCharge(bookingId, amountCents);
    }
}

class LiveMessageAdapter implements MessagePort {
    private final MessageProviderClient provider;

    LiveMessageAdapter(MessageProviderClient provider) {
        this.provider = Objects.requireNonNull(provider);
    }

    @Override
    public void sendConfirmation(
            String email,
            String bookingId,
            String receiptId) {
        provider.dispatch(
            email,
            "Booking confirmation " + bookingId,
            "Receipt: " + receiptId
        );
    }
}

class LiveIntegrationFactory implements IntegrationFactory {
    private final PaymentProviderClient paymentClient;
    private final MessageProviderClient messageClient;

    LiveIntegrationFactory(
            PaymentProviderClient paymentClient,
            MessageProviderClient messageClient) {
        this.paymentClient = Objects.requireNonNull(paymentClient);
        this.messageClient = Objects.requireNonNull(messageClient);
    }

    @Override
    public PaymentPort createPaymentPort() {
        return new LivePaymentAdapter(paymentClient);
    }

    @Override
    public MessagePort createMessagePort() {
        return new LiveMessageAdapter(messageClient);
    }
}

// ===== 5. Simulation Family: in-memory recording fakes =====

class FakePaymentAdapter implements PaymentPort {
    private final List<String> recordedCaptures = new ArrayList<>();
    private boolean rejectNext;

    @Override
    public String capture(String bookingId, long amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException(
                "Amount must be greater than 0"
            );
        }

        if (rejectNext) {
            rejectNext = false;
            throw new IllegalStateException(
                "Simulated payment rejection"
            );
        }

        recordedCaptures.add(bookingId + ":" + amountCents);
        return "SIM-" + bookingId;
    }

    void rejectNextCapture() {
        rejectNext = true;
    }

    List<String> captures() {
        return Collections.unmodifiableList(recordedCaptures);
    }
}

class FakeMessageAdapter implements MessagePort {
    private final List<String> recordedMessages = new ArrayList<>();

    @Override
    public void sendConfirmation(
            String email,
            String bookingId,
            String receiptId) {
        // Record send intent only; do not call external services.
        recordedMessages.add(
            email + "|" + bookingId + "|" + receiptId
        );
    }

    List<String> messages() {
        return Collections.unmodifiableList(recordedMessages);
    }
}

// One Simulation factory keeps the same fakes so tests can inspect results.
class SimulatedIntegrationFactory implements IntegrationFactory {
    private final FakePaymentAdapter payment =
            new FakePaymentAdapter();
    private final FakeMessageAdapter message =
            new FakeMessageAdapter();

    @Override
    public PaymentPort createPaymentPort() {
        return payment;
    }

    @Override
    public MessagePort createMessagePort() {
        return message;
    }

    // These inspection methods belong on the concrete factory
    // for tests, not on IntegrationFactory.
    FakePaymentAdapter recordedPayments() {
        return payment;
    }

    FakeMessageAdapter recordedMessages() {
        return message;
    }
}

// ===== 6. Business client: unaware of SDKs or fakes =====

class BookingService {
    private final PaymentPort payment;
    private final MessagePort message;

    BookingService(IntegrationFactory factory) {
        Objects.requireNonNull(factory);
        this.payment = factory.createPaymentPort();
        this.message = factory.createMessagePort();
    }

    String completeBooking(
            String bookingId,
            long amountCents,
            String email) {
        // Failure in capture() throws;
        // sendConfirmation() will not execute in that case.
        String receiptId = payment.capture(bookingId, amountCents);
        message.sendConfirmation(email, bookingId, receiptId);
        return receiptId;
    }
}

// ===== 7. Simulation runner and manual checks =====

public class EnvironmentAdapterDemo {
    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        SimulatedIntegrationFactory simulation =
                new SimulatedIntegrationFactory();

        BookingService service = new BookingService(simulation);

        // Scenario 1: simulated payment succeeds.
        String receipt = service.completeBooking(
            "BK-101", 150_000L, "guest@example.test"
        );

        require("SIM-BK-101".equals(receipt),
            "Must return simulated receipt");
        require(simulation.recordedPayments().captures().size() == 1,
            "Must record exactly one payment capture");
        require(
            "BK-101:150000".equals(
                simulation.recordedPayments().captures().get(0)
            ),
            "Must record exact booking ID and amount"
        );
        require(simulation.recordedMessages().messages().size() == 1,
            "Must record exactly one notification");
        require(
            "guest@example.test|BK-101|SIM-BK-101".equals(
                simulation.recordedMessages().messages().get(0)
            ),
            "Notification must contain exact receipt"
        );

        // Scenario 2: fake simulates payment rejection.
        simulation.recordedPayments().rejectNextCapture();

        boolean rejected = false;
        try {
            service.completeBooking(
                "BK-102", 100_000L, "guest@example.test"
            );
        } catch (IllegalStateException ex) {
            rejected = "Simulated payment rejection"
                    .equals(ex.getMessage());
        }

        require(rejected, "Must detect payment rejection");
        require(simulation.recordedMessages().messages().size() == 1,
            "Must not record a second notification");
        require(simulation.recordedPayments().captures().size() == 1,
            "Must not record a failed capture");

        System.out.println("PASS: simulation success and rejection");
        System.out.println("Receipts recorded: "
            + simulation.recordedPayments().captures().size());
        System.out.println("Messages recorded: "
            + simulation.recordedMessages().messages().size());
    }
}
~~~

### 5.1. Running the example

Save the file as UTF-8 and run:

~~~bash
javac -encoding UTF-8 EnvironmentAdapterDemo.java
java EnvironmentAdapterDemo
~~~

Expected output:

~~~text
PASS: simulation success and rejection
Receipts recorded: 1
Messages recorded: 1
~~~

Even though the program defines `LivePaymentAdapter` and `LiveMessageAdapter`, `main()` **only selects `SimulatedIntegrationFactory`**. It never instantiates `LiveIntegrationFactory`, has no real SDK clients, opens no network connections, and sends no external notifications.

### 5.2. Why can the test verify business behavior?

When calling `service.completeBooking(...)`, `BookingService` uses the exact **two interfaces that production also uses**. In the success call:

1. `FakePaymentAdapter.capture(...)` receives the booking ID and amount.
2. The fake records the capture command and returns receipt `SIM-BK-101`.
3. `BookingService` passes that receipt to `FakeMessageAdapter`.
4. The message fake records the data without sending externally.
5. The test reads the lists from the concrete factory **on the test side only** and verifies the command sequence is right.

In the rejected call, the payment fake throws `IllegalStateException`. Execution exits `completeBooking()` before invoking `sendConfirmation()`, so the recorded message count does not increase.

**Key point:** the test verifies **business behavior across the ports**. It does not prove that the real payment client or real mail system always produces the same result. Those external boundaries require a dedicated integration test layer.

### 5.3. Why does the fake have dedicated inspection methods?

`SimulatedIntegrationFactory.recordedPayments()` and `recordedMessages()` return concrete fakes for test inspection. This is a test-only API and **does not appear on `IntegrationFactory`**.

If `getCapturedPayments()` were added to the shared Abstract Factory purely for testing, the Live factory would have to support a method meaningless in production. Keeping it separate keeps the main interface small while test utilities live on the concrete object created by tests.

### 5.4. Fake lifecycle directly affects test correctness

In the example, `SimulatedIntegrationFactory` creates one `FakePaymentAdapter` and one `FakeMessageAdapter` and **returns the same instances** each time it is called. As a result, `BookingService` records data into the exact fakes the test is observing.

If the factory created new fakes on every call and the test called `factory.createPaymentPort()` again to inspect, the test might mistakenly look at an empty object. Therefore, the **state-sharing scope** of products must be documented clearly.

For isolated testing, create a **new factory per test case** if they are not designed to share state. The fakes in the example use `ArrayList` and are not thread-safe for concurrent access; in multithreaded systems, fakes must also simulate necessary synchronization requirements or be guarded appropriately.

## 6. Assembling the Live Environment and Selecting the Factory

The `LiveIntegrationFactory` class above accepts two clients:

~~~java
LiveIntegrationFactory(
    PaymentProviderClient paymentClient,
    MessageProviderClient messageClient
)
~~~

In a real product, the **composition root** must create or obtain two configured SDK/API clients and pass them to the factory. Conceptual illustration (concrete provider classes depend on the project's actual SDK):

~~~java
// Integration pseudocode: the providers below must be
// implemented/initialized from real system SDKs and configuration.
PaymentProviderClient payClient = createRealPaymentClient(config);
MessageProviderClient mailClient = createRealMessageClient(config);

IntegrationFactory factory =
        new LiveIntegrationFactory(payClient, mailClient);

BookingService bookingService = new BookingService(factory);
~~~

The snippet above is **pseudocode**, not part of the standalone Java file in Section 5: `createRealPaymentClient` and `createRealMessageClient` have no implementation because provider APIs vary by project.

An appropriate division of responsibilities:

- **Live Adapters** translate SDK APIs into domain port methods.
- **Live Factory** groups the matching adapters into a production-run family.
- **Simulation Factory** groups fakes used for testing.
- **Composition root** resolves the mode, connection configuration, and factory wiring.
- **BookingService** always executes the exact same business workflow regardless of environment.

### 6.1. Environment selection must follow explicit rules

Do not use conditionals like:

~~~java
// Dangerous: any value other than "live" silently defaults to fake.
IntegrationFactory factory = "live".equals(mode)
        ? createLiveFactory()
        : new SimulatedIntegrationFactory();
~~~

If an operator mistypes `APP_MODE=liv`, the application can **silently switch to simulation**, generating fake receipts while still reporting success. That is a severe bug in payment workflows.

Selection policy should include:

1. **An allowlist of values** such as `LIVE`, `SIMULATION`.
2. **Strict input validation**, never guessing environment names on typos.
3. **Restricted simulation privileges**: e.g., allowed only in tests or explicitly configured environments.
4. **Complete configuration** before constructing the Live factory: endpoints, credentials, timeouts, API versions, permissions.
5. **No automatic fallback from Live errors to Simulation** when external dependencies fail.

For software handling money, ambiguous configuration should **fail fast**. A simulated adapter suite is not an equivalent fallback for a real payment system.

### 6.2. Do not let the client pick individual adapters

The snippet below defeats the benefit of a single factory for the whole family:

~~~java
PaymentPort payment =
        mode.equals("LIVE") ? livePayment : fakePayment;
MessagePort message =
        otherMode.equals("LIVE") ? liveMessage : fakeMessage;
~~~

Two configuration variables can disagree, leading to **charging real money while only logging notifications in memory**, or **taking fake payments while sending real emails**.

Selecting one `IntegrationFactory` at the assembly boundary expresses the requirement that both adapters belong to the same mode. Still, a concrete factory can be written incorrectly; inspect each factory's wiring to ensure family correctness and prevent mixing via proper integration checks.

## 7. Organizing Testing Layers

A good fake suite makes tests fast, deterministic, and isolated. However, **tests with fakes** and **tests of real adapters** answer different questions.

| Test Layer | Factory/Adapter Used | Objective |
| --- | --- | --- |
| **BookingService unit test** | `SimulatedIntegrationFactory` | Verify execution order, data passed across ports, reaction when payment fails |
| **Adapter contract test** | Individual adapter with contract test client | Verify request translation, data types, errors, and port outputs |
| **Integration test** | Live adapter pointed at an intentional sandbox/test endpoint | Verify real API/SDK communication, auth, timeouts, error responses |
| **End-to-end test** | Safely configured test environment | Verify multiple components collaborating across the business journey |
| **Production monitoring** | Actual Live factory | Detect operational errors, latency, success rates, and selected variant |

### 7.1. Fake tests do not prove provider APIs work

A test using `FakePaymentAdapter` can pass even while `LivePaymentAdapter` is:

- Sending the wrong fields or wrong currency unit.
- Omitting the idempotency key (*idempotency key*).
- Turning a returned error code into a success receipt.
- Failing to handle timeouts or network errors.
- Returning a transaction ID that is a valid string type but invalid to the real provider.

These bugs require **contract tests** and **integration tests** against the Live adapter in a controlled environment. Fakes must follow the shared contract, yet cannot replace real verification of external systems.

### 7.2. Fakes must simulate key failure branches

Do not let fakes **always succeed**. In the booking workflow, branches worth testing include:

- Payment succeeds, notification is requested exactly once.
- Payment is rejected, no notification is requested.
- Provider reports timeout: business logic handles uncertain state according to defined policy.
- Notification fails after payment capture succeeds: define retry handling and avoid double-charging.
- Same request is resent: test deduplication logic if the system supports idempotency.

Fakes can let tests configure scenario-based failures, like `rejectNextCapture()` in the sample code. However, fakes should not attempt to guess every nuance of networks and distributed systems; pick branches meaningful to business decisions.

### 7.3. Checking compatibility across both families

A useful strategy is defining a **shared contract suite for each product** and applying it to the appropriate implementations.

For example, for both fakes and Live adapters tested in sandbox:

- `capture(...)` returns a valid receipt ID on success.
- Payment rejection is represented via a consistent error mechanism per the domain contract.
- `sendConfirmation(...)` passes the exact email, bookingId, and receiptId to the sending boundary.
- Correlation IDs propagate across the business flow when required by the application.

Note: **you do not necessarily have to write the same side-effect assertion for both families**. For fakes, you can read in-memory recorded lists; for Live, you can inspect requests sent to a sandbox endpoint or provider records. What must match is **product semantics**, not implementation details.

## 8. Risks When Using Simulated Adapter Suites

### 8.1. Simulation leaking into live environments

The biggest risk is a production configuration accidentally selecting fakes. Outcomes may appear "successful" with `SIM-...` receipts while users have not paid.

Design safeguards include **intentional mode selection**, mandatory configuration checks, restricting conditions that enable simulation, monitoring the active mode, and never replacing production errors with fakes automatically.

Deployment environments or access controls can gate enabling simulation, provided they are integrated with the project's real configuration and control systems.

### 8.2. Fakes sharing state across tests

If one `SimulatedIntegrationFactory` is shared across an entire test suite, records from earlier tests can leak over, creating test-order dependencies.

The usual fix is simply **creating a fresh factory per test**, or providing a controlled reset mechanism. Use a shared fake only when genuinely testing interactions across operations within a single scenario.

### 8.3. Using simulation to mask limitations of the real API

A fake may return a `receiptId` immediately, whereas the real service returns a *pending* status and completes only via webhook. If the product interface defines only `String capture()` and assumes every transaction completes synchronously, this abstraction may **fail to reflect real business semantics**.

At that point, redesign the domain contract to represent proper states: `PENDING`, `SUCCEEDED`, `FAILED`, or an equivalent result type. Fakes must conform to the real contract rather than forcing Live adapters to hide the asynchronous nature of external systems.

### 8.4. Trying to make fakes replicate the entire live environment

Overly complex fakes can turn into a clone of the external SDK, becoming hard to maintain while still failing to match every edge case. Simulate only the **behaviors needed for business testing**. Provider-specific behavior should be tested via dedicated sandbox/contract tests.

### 8.5. Letting the client depend on fake capabilities

~~~java
// Do not let business code do this:
if (payment instanceof FakePaymentAdapter) {
    // Skip validation or change workflow behavior.
}
~~~

This causes the program to alter logic during simulation. The client should use only `PaymentPort` and `MessagePort`. Any fake-specific inspection belongs in **test code**, not in the business service.

### 8.6. Confusing family selection with atomic transactions

Payment capture and email sending are two separate systems. Abstract Factory helps pick the matching pair of adapters per environment; it **does not guarantee** both operations succeed or fail together.

In production, you may need transactional outbox, event processing, idempotency, retries, and reconciliation when the second operation fails. These are additional architectural decisions independent of which factory is instantiated.

## 9. When Should This Structure Be Applied?

**Good fit when:**

- A business flow uses **multiple types of external dependencies** and must swap **the entire suite** between live, sandbox, or simulation.
- Adapters have **sufficiently stable domain contracts** shared by the same client.
- Logic needs testing without calling real APIs, needing service accounts, or causing side effects.
- Environment selection, configuration, and adapter creation should be centralized in one place.
- The system is likely to add **new families** such as `StagingIntegrationFactory` or `OfflineIntegrationFactory` with the same set of product interfaces.

**Not yet necessary when:**

- There is only a single simple dependency: passing one fake `PaymentPort` to the service may suffice without Abstract Factory.
- Dependencies must be chosen **completely independently**, with no rule binding them into a shared family.
- The number of port types changes constantly, making `IntegrationFactory` bloated and forcing constant edits across all concrete factories.
- Application code is small and direct wiring is already clear enough.

Do not lump every adapter in the system into one giant factory. Group products that share **the same environment decision or coordination constraint**. A report processor and a payment suite do not necessarily belong to the same factory merely because both have fake versions.

## 10. Extension Exercises and Self-Check

### 10.1. Practice exercise

Starting from the program in Section 5, try adding **`FakeMessageAdapter` with the ability to simulate send failures**. Observe the questions that must be resolved:

- After fake payment succeeds but notification fails, what status should `BookingService` return?
- Should `payment.capture(...)` be called again when retrying email delivery?
- If both operations are retried, how do you avoid recording two charges for the same booking?
- Should a `paymentSucceededButNotificationPending` state be modeled explicitly in the domain?

This exercise is about **practical application and limits of adapter suites**, not a requirement to put distributed transaction mechanics inside the factory itself.

### 10.2. Pattern recognition questions

**Q1.** Do `LivePaymentAdapter` and `LiveMessageAdapter` have to implement a single shared `Adapter` interface?

**Answer:** Not required. They are two **different product types** (`PaymentPort` and `MessagePort`), so they have separate contracts. They belong to the same Live family because they are chosen together for the same execution mode.

**Q2.** Why must `SimulatedIntegrationFactory` return fakes that tests can inspect?

**Answer:** `BookingService` must use the exact instances that recorded the operations; tests need to read the state of those exact instances. The factory in the example holds the fakes for the lifecycle of one test.

**Q3.** Is using a payment fake alongside a real email adapter in the same test always wrong?

**Answer:** Not every mixed-mode test is wrong. An **intentional integration test** might use a mixed setup to test one port in isolation. However, if a scenario requires **full simulation with no real side effects**, that setup violates the goal and must never happen due to accidental environment selection.

**Q4.** Does a passing unit test with `FakePaymentAdapter` prove the production payment gateway works?

**Answer:** No. It verifies client logic against the fake's contract. The Live adapter must be tested separately for API calls, errors, states, and real communication in a controlled test environment.

**Q5.** If the production payment provider fails, should `LiveIntegrationFactory` automatically be swapped for `SimulatedIntegrationFactory` so users can still complete bookings?

**Answer:** No. Simulation does not process real payments and is not a business fallback mechanism. Report the appropriate error/pending state, retry, or fail over to a real provider according to designed and tested rules.

**Q6.** If the system has multiple modes such as Live, Staging, and Simulation, how many places in `BookingService` must change when adding `StagingIntegrationFactory`?

**Answer:** Usually no changes in `BookingService` are needed if the product interfaces remain unchanged. Add concrete products/factory for staging and update the assembly wiring that selects the factory.

## 11. Takeaway

**Abstract Factory fits supplying an environment-specific adapter suite** when multiple dependency types must be selected together. In the booking scenario, `IntegrationFactory` creates `PaymentPort` and `MessagePort`; the Live family connects to real providers, while the Simulation family records interactions in memory. `BookingService` always uses the same interfaces and does not need to know which environment is running.

The direct benefit is **fast, deterministic logic testing with no external side effects**, while isolating SDK wiring from business code. Important limitations are that fakes do not verify real protocols, choosing the right factory does not give multiple systems atomic transactions, and **simulation must never silently replace live** when failures occur. Good design combines fake tests, contract tests, sandbox integration tests, and explicit environment-selection policies.
