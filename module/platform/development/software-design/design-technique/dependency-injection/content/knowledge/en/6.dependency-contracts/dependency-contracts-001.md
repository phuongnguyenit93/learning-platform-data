# Designing Interfaces from the Consumer's Needs

In a Java application, we often separate business logic from technical details such as databases, HTTP services, or notification systems. A common approach is to define an `interface` and use **Dependency Injection (DI)** to pass an implementing object into the business class. However, simply using an `interface` does not guarantee a good design. If the contract is designed around what the technology provides, the business layer still ends up knowing many unnecessary details.

This lesson belongs to the **Dependency Contracts** chapter of the **Dependency Injection** topic. We will learn how to design interfaces **from the needs of the dependency consumer**, rather than copying all capabilities of the provider. This approach supports **Inversion of Control (IoC)**, constructor injection, the composition root, pure Java testing, and lifecycle management as the application grows or transitions to a DI container.

## 1. Whose Contract Is an Interface?

Suppose there is a `BookingService` that handles booking confirmation logic. After validating the data, the service needs to:

1. Record that a booking ID has been confirmed at a specific point in time.
2. Request that a notification be sent to the customer.

Those are the **needs of the service**, regardless of whether the application uses PostgreSQL, Redis, files, an HTTP API, or a messaging queue system.

An easy mistake to make is starting from a list of database operations:

```java
interface DatabaseGateway {
    void connect(String jdbcUrl);
    int executeUpdate(String sql);
    Object executeQuery(String sql);
    void commit();
    void rollback();
    void close();
}
```

If `BookingService` receives `DatabaseGateway`, it may have to build SQL statements itself, know how to open and close connections, and understand transactions. The business layer becomes coupled to the language and lifecycle of the infrastructure. Switching to a different storage API would require modifying the service as well, even though the *confirm booking* business logic remains unchanged.

A contract designed around the needs of `BookingService` might look like this:

```java
interface BookingConfirmationStore {
    void saveConfirmed(String bookingId, java.time.Instant confirmedAt);
}

interface BookingMessageSender {
    void sendConfirmation(String bookingId);
}
```

The names and parameters express *business intent*. The service does not need to know whether the provider saves via SQL or which API sends the message.

> Principle: The dependency consumer should decide **the minimum capability it needs**. The implementer decides **how to fulfill that capability**.

This does not mean every service must have a brand-new interface. Multiple consumers can share a stable contract if they genuinely share the same need and semantics. Conversely, a very large interface is often a sign that multiple distinct needs have been lumped into one place.

## 2. Start from Behavior, Not from Implementation Classes

An effective design workflow is to briefly write down the consumer's behavior before naming any interface.

| Question | Example with `BookingService` | Design decision |
| --- | --- | --- |
| What must the consumer accomplish? | Confirm a booking ID | This is the service's business responsibility |
| Who does it need help from? | A component that records confirmations | `BookingConfirmationStore` |
| Which operation does it need? | Save the booking ID and confirmation timestamp | `saveConfirmed(id, time)` |
| What additional capability does it need? | Request sending a notification | `BookingMessageSender.sendConfirmation(id)` |
| Does it need to know SQL, connections, or HTTP? | No | Keep those details in the adapter |
| Who creates and selects the adapter? | The application startup point | Composition root |

Starting from these questions helps avoid two extremes: **depending directly on infrastructure APIs** and **over-abstraction** with dozens of interfaces that add no meaningful expression.

### 2.1. Name According to the Requested Capability

`saveConfirmed(...)` is usually clearer than `execute(...)` or `process(...)` because it states what is being done. `BookingConfirmationStore` can be clearer than `CommonDAO` because it narrows the role. Parameters should carry business data such as a booking ID and timestamp, not `Connection`, `PreparedStatement`, `HttpRequest`, or configuration objects from a specific library.

A name alone does not replace semantics: `saveConfirmed` must have corresponding behavioral rules. The next sections clarify the commitments needed alongside the method signature.

### 2.2. Distinguish Between Contracts and Adapters

- **Consumer:** `BookingService`, which knows it needs to save the confirmation and send a notification.
- **Contract (port/interface):** `BookingConfirmationStore` and `BookingMessageSender`, which describe the capabilities the consumer needs.
- **Adapter/provider:** `JdbcBookingConfirmationStore`, `InMemoryBookingConfirmationStore`, `EmailBookingMessageSender`, etc., which turn the contract into concrete technical operations.
- **Composition root:** the place that selects adapters, creates objects, and passes them into `BookingService`.

```mermaid
flowchart TB
    Start["Composition root / main"] --> Service["BookingService"]
    Start --> DB["InMemoryBookingConfirmationStore"]
    Start --> Notify["ConsoleBookingMessageSender"]
    Start --> Time["Clock"]
    Service --> Port1["BookingConfirmationStore (interface)"]
    Service --> Port2["BookingMessageSender (interface)"]
    Service --> Time
    DB -. "implements" .-> Port1
    Notify -. "implements" .-> Port2
```

In the **source code**, the service depends on the contracts; adapters depend on the contracts when implementing them. In the **runtime object graph**, the composition root wires the service with concrete adapter instances. These two views do not conflict.

## 3. Complete Java Example: Interfaces Derived from Service Needs

The following example runs on **Java 11 or later**, without frameworks or a DI container. To stay focused on contracts, storage is simulated with a `Map` and notifications are printed to the console.

Save all the code to `ConsumerContractExample.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class ConsumerContractExample {
    // Contract defined by the consumer's need to record confirmations.
    public interface BookingConfirmationStore {
        void saveConfirmed(String bookingId, Instant confirmedAt);
    }

    // Contract defined by the consumer's need to send notifications.
    public interface BookingMessageSender {
        void sendConfirmation(String bookingId);
    }

    public static final class BookingService {
        private final BookingConfirmationStore confirmationStore;
        private final BookingMessageSender messageSender;
        private final Clock clock;

        public BookingService(
                BookingConfirmationStore confirmationStore,
                BookingMessageSender messageSender,
                Clock clock) {
            this.confirmationStore = Objects.requireNonNull(
                confirmationStore, "confirmationStore");
            this.messageSender = Objects.requireNonNull(
                messageSender, "messageSender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void confirm(String bookingId) {
            if (bookingId == null || bookingId.trim().isEmpty()) {
                throw new IllegalArgumentException("bookingId must not be blank");
            }

            Instant confirmedAt = clock.instant();
            confirmationStore.saveConfirmed(bookingId, confirmedAt);
            messageSender.sendConfirmation(bookingId);
        }
    }

    public static final class InMemoryBookingConfirmationStore
            implements BookingConfirmationStore {
        private final Map<String, Instant> confirmed = new HashMap<>();

        @Override
        public void saveConfirmed(String bookingId, Instant confirmedAt) {
            confirmed.put(bookingId, confirmedAt);
        }

        // This lookup capability serves verification or debugging.
        // The BookingService consumer does not need it, so it is not in the interface.
        public Instant findConfirmedAt(String bookingId) {
            return confirmed.get(bookingId);
        }
    }

    public static final class ConsoleBookingMessageSender
            implements BookingMessageSender {
        @Override
        public void sendConfirmation(String bookingId) {
            System.out.println("Sent confirmation request for " + bookingId);
        }
    }

    public static void main(String[] args) {
        // Composition root: decides the adapters and the lifecycle of each object.
        InMemoryBookingConfirmationStore store =
            new InMemoryBookingConfirmationStore();
        BookingMessageSender sender = new ConsoleBookingMessageSender();
        Clock clock = Clock.systemUTC();

        BookingService service = new BookingService(store, sender, clock);
        service.confirm("BK-101");

        System.out.println("Stored at: " + store.findConfirmedAt("BK-101"));
    }
}
```

Compile and run:

```bash
javac ConsumerContractExample.java
java ConsumerContractExample
```

The program prints a notification line and a stored timestamp in UTC, for example:

```text
Sent confirmation request for BK-101
Stored at: 2026-01-10T10:15:30Z
```

The actual timestamp depends on execution time. What matters is that `BookingService` does not import JDBC, knows nothing about database tables, and does not instantiate `ConsoleBookingMessageSender`. The constructor declares exactly **three required direct dependencies**; `main()` creates and wires them together.

In this example, `Clock` is a built-in abstract class from the JDK, not a custom interface we defined. The service still receives the clock from outside to control time during testing. **There is no need to create a separate interface** like `MyClock` just to add another layer of abstraction, unless the business domain genuinely requires a different contract.

## 4. Write Behavioral Contracts, Don't Stop at Signatures

The signature `void saveConfirmed(String bookingId, Instant confirmedAt)` does not answer every important question: what constitutes valid input, what effect does a repeated call have, what happens on error, and what does a successful return guarantee?

A minimal contract description might look like this:

| Contract element | Commitment in the example |
| --- | --- |
| Preconditions | `bookingId` is non-null/non-blank; `confirmedAt` represents a valid instant provided by the caller |
| Effect of `saveConfirmed` | Records the booking ID and corresponding timestamp in the store managed by the adapter |
| On success | The adapter completes the write according to its mechanism; does not imply an email was already delivered |
| On failure | The adapter reports failure via an exception; does not silently ignore errors |
| Data scope | The example stores data in memory inside the `InMemoryBookingConfirmationStore` instance, not persisted after the program exits |
| `sendConfirmation` | Performs the notification request; for the console adapter, the effect is writing to standard output |

**This is an illustrative contract, not a complete business policy.** In a real system, you must explicitly decide matters such as checking whether the booking exists, duplicate confirmations, idempotency, access control, transactions, retries, and notification delivery guarantees. You should not silently treat `void` as a guarantee of durable storage or that the recipient has read the message.

For instance, if `saveConfirmed(...)` succeeds but `sendConfirmation(...)` fails, the program may have saved the confirmation while failing to send the notification. That is a **consistency problem across two side effects**, which is not automatically solved merely by adding interfaces or DI. Systems with delivery guarantees may require transactions/outbox patterns, queues, retries, and deduplication by design.

### 4.1. Design Return Types Based on Consumer Decisions

If the consumer needs to know whether confirmation succeeded from a business standpoint, an API that throws exceptions for every situation can be hard to read. For example, for a normal expected case such as a missing booking, you might consider an explicit result type:

```java
enum ConfirmationOutcome {
    CONFIRMED,
    ALREADY_CONFIRMED,
    BOOKING_NOT_FOUND
}

interface BookingConfirmationPort {
    ConfirmationOutcome confirm(String bookingId, java.time.Instant at);
}
```

This is a **different contract option** for a different business scenario; do not drop it directly into the earlier example without adjusting the responsibilities of `BookingService`. `BookingConfirmationPort` now handles confirmation state checks as well, so you must decide which logic belongs in the domain/service and which belongs in the data store. The point is to show that the return type should reflect **the information the consumer needs to make a decision**. Do not return extra data simply because the adapter can easily fetch it.

### 4.2. Keep Technical Details Out of the Contract

A business-facing interface should not force callers to know about `SQLException`, vendor HTTP status codes, SQL strings, or ORM session objects. The adapter can translate technical errors into a meaningful application error type, or preserve an appropriate exception if that is genuinely what the consumer needs to handle. Do not catch and swallow errors; diagnostic information must be preserved at the appropriate boundary.

Conversely, **there is no need to hide every technical concept** at all costs. If the consumer is genuinely a technical query component, using a technical API may be the right contract. Design boundaries depend on the consumer's responsibility.

## 5. Pure Java Testing to Prove Substitutability

By depending on interfaces and constructors, we can test `BookingService` without creating a database, sending real notifications, or relying on the system clock.

Save the following test in `ConsumerContractCheck.java`, in the same directory as the example above:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class ConsumerContractCheck {
    public static void main(String[] args) {
        Instant expectedAt = Instant.parse("2026-01-10T10:15:30Z");
        Clock fixedClock = Clock.fixed(expectedAt, ZoneOffset.UTC);

        List<String> calls = new ArrayList<>();
        List<Instant> savedTimes = new ArrayList<>();

        // Test double 1: records only what the consumer requests.
        ConsumerContractExample.BookingConfirmationStore store =
            (bookingId, confirmedAt) -> {
                calls.add("save:" + bookingId);
                savedTimes.add(confirmedAt);
            };

        // Test double 2: no real email, SMS, or stdout.
        ConsumerContractExample.BookingMessageSender sender =
            bookingId -> calls.add("notify:" + bookingId);

        ConsumerContractExample.BookingService service =
            new ConsumerContractExample.BookingService(store, sender, fixedClock);

        service.confirm("BK-TEST");

        check(calls.equals(Arrays.asList("save:BK-TEST", "notify:BK-TEST")),
              "Incorrect order or missing operation");
        check(savedTimes.size() == 1 && expectedAt.equals(savedTimes.get(0)),
              "Confirmation timestamp must come from the injected Clock");

        // When saving fails, notification must not be invoked.
        List<String> attemptedNotifications = new ArrayList<>();
        ConsumerContractExample.BookingConfirmationStore failingStore =
            (bookingId, confirmedAt) -> {
                throw new IllegalStateException("Storage unavailable");
            };
        ConsumerContractExample.BookingMessageSender recordingSender =
            attemptedNotifications::add;
        ConsumerContractExample.BookingService failingService =
            new ConsumerContractExample.BookingService(
                failingStore, recordingSender, fixedClock);

        boolean failed = false;
        try {
            failingService.confirm("BK-FAIL");
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed && attemptedNotifications.isEmpty(),
              "Do not send notification when saving fails");

        System.out.println("PASS: contract-based consumer tests");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac ConsumerContractExample.java ConsumerContractCheck.java
java ConsumerContractCheck
```

Expected output:

```text
PASS: contract-based consumer tests
```

Both test doubles are created with lambdas because each interface has exactly **one abstract method**, fitting Java's functional interface model. `Clock.fixed(...)` makes time-based outcomes deterministically repeatable. The `check(...)` calls always execute, regardless of Java's `-ea` assertion flag.

This test proves the **consumer's orchestration rules**: save before sending, use the provided clock, stop if saving fails. It does not prove that a real-world JDBC adapter, messaging API, or delivery mechanism works correctly; those parts require separate adapter tests and integration tests.

### 5.1. Contract Tests for Adapters

Every adapter implementing the interface must obey the **same public semantics**. For instance, after `saveConfirmed("BK-1", instant)` succeeds, a readable storage adapter must reflect the data according to its commitment. With an in-memory adapter, you can verify via `findConfirmedAt(...)`; with a DB adapter, verify via a query in a test environment. Such tests verify the *adapter*, without exposing lookup operations to a consumer that does not need them.

A contract test suite can be reused across multiple adapters if there is a mechanism to construct the adapter under test and observe the corresponding outcome. However, do not write tests assuming every adapter has unbounded storage, shared instances, or identical durability if the contract does not specify those properties. **Substitutability is measured by the commitments the consumer relies on**, not by whether implementations have identical internal structures.

## 6. Interface Segregation: Each Consumer Knows Only What It Uses

A large interface often arises when a team bundles every operation related to an entity into a single type:

```java
interface BookingManagementGateway {
    void saveConfirmed(String id, java.time.Instant at);
    String exportReport();
    void deleteOldBookings();
    void rebuildSearchIndex();
    void updateCustomerContact(String id, String email);
}
```

`BookingService` only needs `saveConfirmed(...)`. If it receives `BookingManagementGateway`, test implementations may have to declare four unrelated methods even though they are never called. That is a sign of violating the spirit of the **Interface Segregation Principle (ISP)**: a consumer should not depend on operations it does not use.

The contract can be split by role:

```java
interface BookingConfirmationWriter {
    void saveConfirmed(String id, java.time.Instant at);
}

interface BookingReportExporter {
    String exportReport();
}

interface BookingRetentionManager {
    void deleteOldBookings();
}
```

A single adapter class can still implement multiple interfaces if it genuinely provides all of those capabilities. Splitting interfaces **does not force** splitting databases or creating multiple instances. It only ensures each consumer sees the slice of the contract that matches its own responsibility.

In our running example, `BookingConfirmationStore` is already a small contract tailored to one need. If a `BookingQueryService` later needs to read history, design the read contract from the query service's specific questions, rather than automatically adding every read method onto the confirmation service's write contract.

## 7. Consumer-Oriented Interfaces and the Dependency Inversion Principle

The **Dependency Inversion Principle (DIP)** states that high-level policy should not depend directly on low-level details; both should depend on appropriate abstractions. When `BookingService` defines the confirmation recording contract and the storage adapter implements it, the source-code dependency direction no longer forces the service to know concrete DB classes.

**DI** is the mechanism of supplying adapter instances via the constructor. **IoC** describes delegating the authority to create and choose collaborators to the outside. These three concepts are related but distinct:

| Concept | Core question | In the example |
| --- | --- | --- |
| Interface/contract design | What capabilities and commitments does the consumer need? | `BookingConfirmationStore.saveConfirmed(...)` |
| DIP | Does source code depend on policy or technical details? | Service uses the interface; adapter implements the interface |
| DI | How are required instances passed in? | Pass store, sender, and clock via constructor |
| IoC/composition root | Who owns object creation and wiring? | `main()` selects adapters and creates `BookingService` |

Merely changing a field type from `JdbcBookingStore` to `BookingStore` while still calling `new JdbcBookingStore()` inside the service does not decouple implementation selection. Conversely, a service using constructor injection with a concrete class can still benefit from receiving objects externally, even though the degree of source-code dependency inversion is lower than with a stable consumer-defined contract.

An interface's package location should generally reflect architectural ownership: it can live in the application/domain layer or the module containing the consumer, which infrastructure can depend on. Avoid mechanically putting all interfaces into a meaningless `common` package; **actual boundaries and import directions** determine the degree of decoupling.

## 8. Dependencies, Scopes, and Lifecycles Still Need Decisions

A small interface does not automatically solve resource and state concerns. The composition root in the example creates `InMemoryBookingConfirmationStore` once; if a new service is created with a different store, data saved in the first store does not automatically appear in the new one. If the same store is shared across multiple services, that sharing is a scope decision.

| Component | Potentially suitable lifecycle decision | Conditions to verify |
| --- | --- | --- |
| `BookingService` | Shared if it holds no per-request state | Shared collaborators must also meet concurrency requirements |
| `Clock.systemUTC()` | Usually safe to share | No need to recreate the clock on every call |
| `InMemoryBookingConfirmationStore` | Single instance for the exercise | `HashMap` is not safe under concurrent writes from multiple threads |
| DB access adapter | Follows pool, connection, and transaction design | Do not hold a short-lived connection in an uncontrolled singleton |
| User/request information | Scoped to the request or passed per call | Avoid storing per-request data in a shared service |

**Behavioral contracts may need to address thread safety or lifecycle** if the consumer genuinely relies on those guarantees. Do not assume every adapter is thread-safe or every method is transactional simply because they share an interface. A DI container can manage singletons, request scopes, factories, or lifecycle hooks; the responsibility for designing contracts still belongs to the application before moving to a container.

## 9. Design Practices to Avoid

### 9.1. Copying Provider APIs 1:1

If an interface merely renames `JdbcTemplate.execute(...)` to `DatabasePort.execute(...)`, the business layer still has to know SQL. A useful abstraction must elevate to the level of **the capability the consumer uses**, such as `saveConfirmed(...)`, rather than wrapping technology names.

### 9.2. Creating Interfaces for Every Class Without a Boundary to Protect

A pure, immutable, and stable monetary calculation function can use a concrete class directly. If there is only one implementation, no infrastructure to isolate, and no behavioral variation, adding `SimpleCalculatorInterface` rarely helps. Interfaces are valuable when they express a **stable contract with real consumers**, not simply to increase file count.

### 9.3. Broad Names and Ambiguous Return Types

`process(Object input): Object` forces consumers to cast types and guess states. Purpose-built signatures and domain-specific types help catch errors earlier at compile time. Avoid passing `Map<String, Object>` for data that already has a clear structure.

### 9.4. Tying Test Doubles to Implementation Details

Test doubles should only respond to operations belonging to the contract. If a `BookingService` test has to spin up a connection pool, transaction manager, and mock HTTP server, check whether the service depends on an API that is too low-level. Still, simple fakes can miss race conditions or transaction bugs; integration tests remain a necessary complement.

### 9.5. Modifying Contracts for Individual Adapters

Adding a parameter solely because adapter X needs a token or its own configuration object can drag all consumers into X's details. If a token is implementation configuration, supply it when instantiating the adapter in the composition root. Only include information in a call if it genuinely changes the meaning of the consumer's request.

### 9.6. Changing an Interface Without Considering Other Consumers

When multiple consumers share an interface, adding a new abstract method can force existing implementations to change or fail to compile. Assess the impact on all implementers, consider splitting the interface if the new need belongs to only one group of consumers, and run contract tests after the change. `default` methods can help in some libraries, but they are not a way to hide an increasingly unfocused contract.

## 10. Process for Applying This in Real Projects

1. **Pick a specific consumer.** For example `BookingService.confirm(...)`, rather than starting from every capability of a database or SDK.
2. **Write down the external behaviors needed.** Record confirmation, request notification, read time; distinguish input data from collaborators.
3. **Design small, meaningful signatures.** Business-oriented names, with parameters and results matching only what the consumer uses; avoid provider details.
4. **Describe the semantics.** Preconditions, postconditions, errors, idempotency/repeatability, concurrency, and guarantees as needed.
5. **Place the contract at the right boundary.** The consumer depends on the interface; adapters implement it and translate technical details.
6. **Provide instances from the composition root.** Decide configuration, constructor injection, scope, and lifecycle at the wiring point.
7. **Test each boundary.** Use test doubles for service rules, contract tests for adapters, and integration tests for real resources.
8. **Re-evaluate when needs change.** Split an interface when a consumer starts using only a small subset; do not expand a contract just because an adapter gained extra features.

### Self-Check Exercise

An `InvoiceService` currently receives a `CloudBillingClient` with methods `createInvoice`, `searchCustomer`, `uploadLogo`, `listProjects`, `closeSession`, and `deleteArchive`. The service actually only needs to **send approved invoices** and **look up delivery status**; the code currently instantiates `CloudBillingClient` with an API key directly inside its constructor.

Try redesigning it before looking at the hint:

1. Which capabilities does the consumer need? Which methods are irrelevant details?
2. How would you name the interface(s) and define signatures to avoid coupling to one provider's API?
3. Where should the API key be used? Who is responsible for creating the adapter and managing the client's lifecycle?
4. How can you test the invoice-sending and status-lookup rules without making network calls?

One possible solution: define `InvoiceDelivery` with `requestDelivery(ApprovedInvoice invoice)` and `lookupDeliveryStatus(InvoiceId id)` if both operations belong to the same consumer need. If different consumers only use one operation each, consider splitting into `InvoiceSender` and `InvoiceStatusReader`. Pass the API key configuration into the adapter at the composition root, inject the contract via the constructor, and use fake adapters to simulate success, failures, and status changes. Types like `ApprovedInvoice`, `InvoiceId`, and `DeliveryStatus` should have clear business semantics; these are illustrative names, not built-in Java classes.

**Key takeaway:** Designing interfaces around the consumer's needs ensures dependencies express exactly *what the class requires*, while reducing knowledge of *how external systems execute it*. Constructor injection supplies concrete implementations through that contract; the composition root controls wiring and lifecycle; and pure Java tests verify service behavior before integrating with a DI container.
