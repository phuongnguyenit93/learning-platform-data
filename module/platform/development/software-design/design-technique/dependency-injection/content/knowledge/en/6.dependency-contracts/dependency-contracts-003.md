# Abstraction Ownership Between Business and Infrastructure Layers

## 1. Who Should Define the Contract Used by the Business Layer?

In a system using **Dependency Injection (DI)**, a service may need to save bookings, send notifications, or call a payment system. Those needs can be described through an **abstraction**, typically a Java interface. An important design question is: **does that interface belong to the side needing the capability, or to the side providing a specific technology?**

For example, `ConfirmBookingService` needs to save a booking confirmation. If the service must import `JdbcBookingRepository` or an interface containing JDBC details, the business layer must know how the infrastructure operates. If the business layer defines a contract such as `BookingStore.markConfirmed(...)` and infrastructure implements it, the business layer can swap storage mechanisms without changing its needs.

Core idea:

> **A contract serving a use case should be designed around the consumer's needs; the infrastructure adapter implements that contract.** Place the contract in the appropriate business or application layer so source-code dependencies point inward.

"**Abstraction ownership**" is not just about which directory holds a file. It is also the authority to decide **the meaning of methods, data types, validation rules, and rules for changing the contract**. Organizing ownership properly clarifies who is permitted to change the API and why.

This lesson belongs to the **Dependency Contracts** group in the **DEPENDENCY_INJECTION** module. The goal is to understand the relationship among the **Dependency Inversion Principle (DIP)**, **Inversion of Control (IoC)**, constructor injection, and the **composition root** before introducing a DI container. We will use pure Java to demonstrate both compile-time dependency direction and runtime wiring.

## 2. Distinguish Three Commonly Confused Relationships

Consider two components:

- **Business/application:** `ConfirmBookingService` decides a booking needs to be confirmed and requests saving the result.
- **Infrastructure:** `JdbcBookingStore` knows how to use JDBC to write data.

At runtime, the service **calls** a repository object. However, that does not require the service's **source code** to import the concrete repository class.

| Relationship | Question | Desired design |
| --- | --- | --- |
| **Runtime call** | Who invokes whose method? | Service calls `BookingStore.markConfirmed(...)` on the provided adapter. |
| **Compile-time dependency** | Which class imports/references which type to compile? | Service knows `BookingStore`; `JdbcBookingStore` implements `BookingStore`. |
| **Object wiring** | Who creates instances and connects them? | `Main.main()` or bootstrap creates `JdbcBookingStore` and passes it into the service. |

We can visualize this as:

```mermaid
flowchart TD
    subgraph APP["Application / business"]
        USECASE["ConfirmBookingService"]
        PORT["BookingStore (outbound port)"]
        USECASE -->|"calls contract"| PORT
    end

    subgraph INFRA["Infrastructure"]
        ADAPTER["JdbcBookingStore"]
    end

    BOOT["Main / Composition root"]
    ADAPTER -. "implements; depends on" .-> PORT
    BOOT -. "creates adapter, passes to service" .-> USECASE
    BOOT -. "selects implementation" .-> ADAPTER
```

**The inversion point:** although the service calls infrastructure **at runtime**, source-code dependencies from infrastructure can point inward toward an abstraction owned by the application side. This is an application of **DIP**. **DI** performs the runtime delivery of objects; the **composition root** selects the actual implementation.

Do not confuse **DIP** with **DI**:

- **DIP** concerns how dependencies are structured among high-level modules, low-level details, and abstractions.
- **DI** concerns how objects needed by a consumer are supplied, such as through a constructor.
- It is possible to use DI while still designing abstractions poorly (a service receiving a raw `JdbcConnection` and knowing every SQL query).
- It is also possible to organize dependency direction according to DIP without using a DI framework, as shown in the pure Java example below.

## 3. What Happens When the Contract Belongs to Infrastructure?

A common pitfall is having infrastructure define its own interface and requiring every business service to depend on it:

```java
// Illustrative snippet, not standalone runnable code.
// The interface belongs to the infrastructure library and exposes technical details.
interface JdbcBookingRepository {
    int executeUpdate(String sql, Object... parameters);
}

final class ConfirmBookingService {
    private final JdbcBookingRepository repository;

    ConfirmBookingService(JdbcBookingRepository repository) {
        this.repository = repository;
    }

    void confirm(String bookingId) {
        repository.executeUpdate(
                "UPDATE bookings SET confirmed = true WHERE id = ?", bookingId);
    }
}
```

The service must know the table schema, SQL syntax, how parameters are packed, and the meaning of affected row counts. Even though it *injects an interface*, business logic remains **coupled to an infrastructure API**. Replacing storage with an HTTP API or event store can force modifications to the service.

Another variant places the interface inside an `infrastructure.persistence` package with technology-oriented names and methods:

```text
infrastructure.persistence.JdbcRepository
    executeSql(...)
    getConnection(...)
    flushEntityManager(...)
```

Business code importing such an interface still depends architecturally on outer-layer concepts. **The word "interface" does not automatically create a good boundary.**

Improve this by starting from the use case's needs:

```java
interface BookingStore {
    void markConfirmed(String bookingId);
}
```

The method conveys business meaning and does not force the caller to know how writes occur. A JDBC adapter can translate `markConfirmed` into SQL; an HTTP adapter can call an API; a test double can simply record the invocation.

Still, an abstraction should not be so vague that it drops important rules. If the use case needs guarantees that "the booking must exist" or "confirmation must not be recorded twice," the contract must explicitly state the conditions and error reporting.

## 4. Where Should Ports Be Owned: Domain, Application, or Infrastructure?

In a layered design, do not assume every interface belongs in a single `domain` folder. Determine **who needs the contract and who is entitled to decide its meaning**.

| Abstraction | Typical owner | Reason |
| --- | --- | --- |
| `BookingStore` for the "confirm booking" use case | **Application**, e.g. `application.port.out` | The use case needs to save or read state via a technology-independent contract. |
| `CurrencyRateProvider` if domain rules themselves need exchange rates | **Domain** or the core containing those rules | The domain needs to express an exchange rate requirement without depending on external APIs. |
| `ConfirmBookingUseCase` called by a controller | **Application**, e.g. `application.port.in` | This is the inbound contract of a use case. |
| `JdbcConnectionFactory`, `SmtpTransport` | **Infrastructure** | Technical contracts used only by infrastructure adapters. |
| JDK's `Clock` | Java standard library | A shared general abstraction is already suitable; no need to duplicate into a new interface without a distinct need. |

**Rule of thumb for choosing the owning layer:** if you removed all JDBC, SMTP, and HTTP clients from the project, would the interface's meaning still be complete and understandable from a business perspective? If yes, it is a candidate for the application/domain layer. If the interface only makes sense when knowing a technical API, it usually belongs to infrastructure adapters.

### Suggested Package Structure

```text
com.example.booking
├── domain
│   └── Booking.java
├── application
│   ├── usecase
│   │   └── ConfirmBookingService.java
│   └── port
│       ├── in
│       │   └── ConfirmBookingUseCase.java
│       └── out
│           ├── BookingStore.java
│           └── ConfirmationNotifier.java
├── infrastructure
│   ├── persistence
│   │   └── JdbcBookingStore.java
│   └── notification
│       └── EmailConfirmationNotifier.java
└── bootstrap
    └── Main.java
```

The structure above is **one architectural example**, not a mandatory naming convention. A small project can use fewer packages. More importantly:

1. `ConfirmBookingService` knows the domain model and `application.port.out`.
2. `JdbcBookingStore` **implements** `BookingStore` and knows JDBC.
3. `EmailConfirmationNotifier` **implements** `ConfirmationNotifier` and knows the email client.
4. `Main` knows the interfaces, consumers, and implementations to wire them together.
5. `application` never needs to import `infrastructure`, avoiding package dependency cycles.

In systems packaged with multiple Java modules or Gradle modules, source-code dependency direction can also be enforced via build configuration: `infrastructure` depends on `application` to implement ports; `application` does not depend on `infrastructure`. Since this lesson focuses on pure Java, it illustrates the logical structure only.

### Inbound Ports and Outbound Ports Do Not Play the Same Role

- An **inbound port** like `ConfirmBookingUseCase` describes how **the outside calls the application**. The service typically implements this port; controllers call through the interface when beneficial.
- An **outbound port** like `BookingStore` describes what **the application needs external systems to provide**. The service uses the port; infrastructure adapters implement it.

In both cases, **application contracts** describe the application's needs. The term "port" is simply common terminology from ports and adapters (hexagonal architecture); it is not a special Java annotation or language feature.

## 5. Pure Java Example: Business Layer Owns the Contracts It Uses

The example below places all types in one `Main.java` file for easy compilation. In a real project, move ports to `application.port.out`, services to `application.usecase`, and adapters to `infrastructure`. **Nesting them here is purely for demonstration**, and does not mean the composition root should own the abstraction source code.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class Main {
    // OUTBOUND PORT: defined from the use case's needs.
    interface BookingStore {
        void markConfirmed(String bookingId);
    }

    // OUTBOUND PORT: describes what the application needs from a notification channel.
    interface ConfirmationNotifier {
        void confirmed(String bookingId, String email);
    }

    // APPLICATION USE CASE: depends on ports, unaware of adapters.
    static final class ConfirmBookingService {
        private final BookingStore store;
        private final ConfirmationNotifier notifier;

        ConfirmBookingService(
                BookingStore store, ConfirmationNotifier notifier) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        void confirm(String bookingId, String email) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("bookingId must not be blank");
            }
            if (email == null || email.isBlank()) {
                throw new IllegalArgumentException("email must not be blank");
            }

            store.markConfirmed(bookingId);
            notifier.confirmed(bookingId, email);
        }
    }

    // ADAPTER: infrastructure substitute for a database in this example.
    static final class InMemoryBookingStore implements BookingStore {
        private final Map<String, Boolean> bookings = new HashMap<>();

        InMemoryBookingStore() {
            bookings.put("B-100", false);
        }

        @Override
        public void markConfirmed(String bookingId) {
            if (!bookings.containsKey(bookingId)) {
                throw new IllegalArgumentException(
                        "Booking does not exist: " + bookingId);
            }
            bookings.put(bookingId, true);
        }

        boolean isConfirmed(String bookingId) {
            return Boolean.TRUE.equals(bookings.get(bookingId));
        }
    }

    // ADAPTER: a concrete notification implementation.
    static final class ConsoleConfirmationNotifier
            implements ConfirmationNotifier {
        @Override
        public void confirmed(String bookingId, String email) {
            System.out.println(
                    "Sent confirmation " + bookingId + " to " + email);
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: creates implementations and passes them to the consumer.
        InMemoryBookingStore store = new InMemoryBookingStore();
        ConfirmationNotifier notifier = new ConsoleConfirmationNotifier();
        ConfirmBookingService service = new ConfirmBookingService(store, notifier);

        service.confirm("B-100", "customer@example.com");
        System.out.println("Saved: " + store.isConfirmed("B-100"));
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Sent confirmation B-100 to customer@example.com
Saved: true
```

In this example:

- **Owner of contract meaning:** the use case needs `markConfirmed` and `confirmed`. The interfaces describe those exact needs.
- **Contract implementers:** `InMemoryBookingStore` and `ConsoleConfirmationNotifier`. They know their own technical mechanisms.
- **Dependency provider:** `Main.main()`. The composition root chooses which adapters to use and injects them via constructor.
- **Dependency consumer:** `ConfirmBookingService`. The consumer never calls `new InMemoryBookingStore()` or pulls adapters from a global registry.

Replacing `InMemoryBookingStore` with a `JdbcBookingStore` implementing `BookingStore` only requires adjusting the adapter and wiring code, **provided the business contract remains intact**. That does not mean any arbitrary change in requirements avoids modifying the service.

### What Should the Interface Express?

`BookingStore.markConfirmed(String bookingId)` only expresses the action name. In a real system, the contract must also answer **semantic** questions:

| Question | Decision to make explicit |
| --- | --- |
| What if `bookingId` does not exist? | Throw an application/domain-defined exception, or return an explicit outcome. |
| What if confirmation is repeated? | Is it allowed to be idempotent, or treated as a business error? |
| When the method returns, is the data committed? | Agreement on transaction boundaries and persistence guarantees. |
| Can it be called concurrently? | Thread-safety/scope convention in the runtime environment. |
| What if the data source is temporarily unavailable? | The error contract can map technical errors to appropriate application errors. |

These clauses **do not necessarily require extra methods**. They can be expressed through the API, return types, meaningful exception types, and contract documentation. Avoid letting the application catch `SQLException`, return `ResultSet`, or pass `EntityManager` into a port: that lets infrastructure details flow backward into the core.

## 6. Testing Demonstrates the Benefit of Abstraction Ownership

When a port is a small contract tailored to the consumer's needs, tests can create minimal fakes. Add `ConfirmBookingTest` after the `Main` class in the same `Main.java` file from section 5:

```java
class ConfirmBookingTest {
    static final class RecordingStore implements Main.BookingStore {
        String confirmedId;
        int calls;

        @Override
        public void markConfirmed(String bookingId) {
            confirmedId = bookingId;
            calls++;
        }
    }

    static final class RecordingNotifier implements Main.ConfirmationNotifier {
        String confirmedId;
        String recipient;
        int calls;

        @Override
        public void confirmed(String bookingId, String email) {
            confirmedId = bookingId;
            recipient = email;
            calls++;
        }
    }

    public static void main(String[] args) {
        RecordingStore store = new RecordingStore();
        RecordingNotifier notifier = new RecordingNotifier();
        Main.ConfirmBookingService service =
                new Main.ConfirmBookingService(store, notifier);

        service.confirm("B-200", "test@example.com");

        if (!"B-200".equals(store.confirmedId) || store.calls != 1) {
            throw new AssertionError("Confirmation was not saved properly");
        }
        if (!"B-200".equals(notifier.confirmedId)
                || !"test@example.com".equals(notifier.recipient)
                || notifier.calls != 1) {
            throw new AssertionError("Notification was not sent properly");
        }

        System.out.println("PASS: use case works through outbound ports");
    }
}
```

Recompile, then run:

```bash
javac -encoding UTF-8 Main.java
java ConfirmBookingTest
```

Output:

```text
PASS: use case works through outbound ports
```

This test verifies that the service calls the contracts and passes the right data on the happy path. It **does not test** real database storage, actual email delivery, or consistency when `store.markConfirmed` succeeds while `notifier.confirmed` fails. Problems like transactions, retries, idempotency, or transactional outbox need additional solutions based on system requirements.

Note: test fakes are **not the only reason** to create an interface. The primary architectural reason remains **establishing a meaningful boundary defined by the application and implemented by infrastructure**. Testability is an accompanying benefit.

## 7. When Should the Application Not Create Its Own Interface?

The rule "consumer owns the abstraction" must be applied **in context**, not mechanically for every class.

### 7.1. A Shared General Contract Already Fits

If a service needs a source of time, Java already provides `java.time.Clock`. If it only needs a random number generator, an appropriate JDK abstraction can be used. Forcing the creation of `ApplicationClock`, `ClockPort`, and an extra adapter merely to call `clock.instant()` can complicate the system without adding value.

Use an existing abstraction when it does not leak technical details inappropriate for the business boundary.

### 7.2. The Application Layer Does Not Truly Need Substitution

A small, pure, and stable internal helper—such as a side-effect-free value converter—can be called directly without creating an interface. DI is a technique, not a goal that "every constructor must take interfaces."

### 7.3. Provider-Defined APIs Must Be Followed

When integrating a framework, protocol, or extension point where the provider already defines a strict contract, the application may be required to implement an interface owned by the framework. For instance, a UI listener or plugin interface is usually defined by the platform. The proper approach is to keep an adapter implementing the framework's contract at the edge, and forward requests into the application via appropriate calls.

**Do not try to force a framework to change its contract to "switch owners."** Instead, pick the right boundary so the framework API does not bleed into the business core.

### 7.4. Multiple Consumers Have Different Needs

A giant infrastructure interface:

```java
interface EverythingRepository {
    void markBookingConfirmed(String bookingId);
    void generatePayrollReport();
    void deleteUser(String userId);
    void flushDatabaseCache();
}
```

does not become a good contract just by placing it inside `application`. `ConfirmBookingService` only needs `markBookingConfirmed`. Splitting interfaces according to **the actual needs of consumers** avoids forcing a service to know a swath of unrelated operations (related to the **Interface Segregation Principle – ISP**).

At the same time, there is no need to split into dozens of single-method interfaces if they genuinely belong to one cohesive role. Contract size must balance clarity, cohesion, and maintenance cost.

## 8. Common Mistakes When Dividing Ownership

| Mistake | Problem | How to improve |
| --- | --- | --- |
| Placing `BookingStore` in `infrastructure` and importing it in `application`. | Core depends on the infrastructure package, risking package cycles when adapters need application models. | Move the use-case-driven contract into `application.port.out` or `domain` as appropriate. |
| Placing the interface in `application` with a method like `executeSql(String sql)`. | File ownership changed, but the API is still coupled to SQL. | Switch to a business-meaningful operation like `markConfirmed`. |
| Exposing `SQLException`, `ResultSet`, or ORM entities on the port. | The business layer must understand infrastructure errors and data types. | Use domain/application types and intentional error contracts; adapters translate. |
| Calling `new JdbcBookingStore()` inside `application`. | Business code decides the implementation despite having an interface. | Composition root creates the adapter and injects it via constructor. |
| Letting infrastructure define booking confirmation rules. | Business rules can get buried in adapters and become hard to test independently. | Keep business policy where it belongs; adapters execute contracted infrastructure tasks. |
| Forcing every interface into `domain`. | `domain` gets mixed with orchestration and application-service details. | Distinguish what `domain` needs versus what `usecase`/`application` needs. |
| Creating an interface solely to mock a class with simple behavior. | Increases type count and indirection without a clear substitution boundary. | Evaluate architectural need first; only create meaningful abstractions. |
| Mistaking the interface as owning the physical resource. | Consumers might close a shared connection pool or retain a request-scoped adapter too long. | Composition root or lifecycle management owns creation, scope, and closing resources. |

**Distinguish two senses of "ownership":** the application may **own the contract** (`BookingStore`) without **owning the lifecycle** of the adapter instance (`JdbcBookingStore`). The composition root/DI container decides creation, sharing, and destruction of instances per scope; infrastructure implements resource-usage logic. These are two distinct responsibilities.

## 9. Steps to Design a Contract from a Use Case

When adding a new dependency, you can proceed step by step:

1. **Start from the consumer's behavior.** Write one sentence: "To confirm a booking, the use case needs to record the confirmed status for a booking ID."
2. **Name the contract using business language.** `BookingStore.markConfirmed` states *what needs to be done*, not JDBC or HTTP.
3. **Choose the owning layer.** Place the contract in `application` if it serves use case orchestration; in `domain` if domain models/rules themselves require it; in `infrastructure` if only internal adapters use it.
4. **Define parameter and return types.** Prefer value objects/domain types or appropriate Java types; do not pass internal framework structures across the boundary.
5. **Specify error semantics and consistency.** Missing bookings, state conflicts, temporary unavailability, and retries may lead to different decisions.
6. **Create an adapter implementing the port.** JDBC/HTTP/in-memory adapters depend on the abstraction and translate calls into infrastructure work.
7. **Inject the adapter into the consumer at the composition root.** Use constructor injection so required dependencies are explicit.
8. **Try swapping the adapter for a fake.** If you have to modify the use case to swap in a fake, check whether the contract leaks technical details.
9. **Review lifecycle.** Adapters with state or resources need an explicit scope and safe closing mechanism; `final` on the consumer does not automatically make an adapter thread-safe.

As a self-check, try **removing `infrastructure` packages from `application`'s compilation path**. If the application layer still compiles with its own ports and domain models, that is a good signal for source-code dependency direction. This lesson only illustrates the principle; in multi-module projects, exact verification depends on build configuration.

## 10. Practice Exercises

### Exercise 1 — Identify the Abstraction Owner

A final-price calculation use case needs an exchange rate. Three options exist:

- `application.port.out.ExchangeRateProvider` with `rate(from, to)`.
- `infrastructure.http.RatesApiClient` with `getRawJson(url, apiKey)`.
- `java.time.Clock` to capture the quote timestamp.

Analyze which types should be injected directly into the use case, which should live inside an adapter, and why `Clock` is needed without writing a custom interface.

### Exercise 2 — Invert the Dependency Direction

Suppose `CheckoutService` currently imports `infrastructure.payment.StripeGateway` and calls `charge(String apiKey, Map<String, Object> payload)`. Propose an outbound port tailored to checkout needs, an adapter implementing the port, and where wiring code should live. Explain why merely turning `StripeGateway` into an interface while keeping the API key and payload parameters does not necessarily reduce coupling.

### Exercise 3 — Design an Error Contract

For `BookingStore.markConfirmed`, we need to distinguish: booking does not exist, booking is already confirmed, and database temporarily lost connection. Propose a return/exception contract so the application understands business states without importing `SQLException`. Describe how to design idempotency if repeated confirmation is allowed.

### Exercise 4 — Swap Implementation and Test

Starting from the Java code in section 5, add `SilentConfirmationNotifier implements ConfirmationNotifier` that prints nothing to the console, and swap it at the wiring point in `main()`. Then run `ConfirmBookingTest` from section 6. Explain why `ConfirmBookingService` needs no changes. If a real email API is added, which component will need to understand tokens and HTTP statuses?

### Self-Check Answers

- **Exercise 1:** The use case needs an exchange rate source with business semantics, such as `ExchangeRateProvider`. `RatesApiClient` is an HTTP detail inside an adapter. JDK's `Clock` can be injected directly if the use case needs time; no need to wrap it just to "have a port."
- **Exercise 2:** Place `PaymentGateway.charge(PaymentRequest)` or an equivalent operation in the application layer using business-meaningful data types; `StripePaymentAdapter` implements it and translates to Stripe's payload. The composition root supplies the adapter; the application does not hold the API key or Stripe payload.
- **Exercise 3:** You can use a strongly typed outcome or domain/application-defined exceptions, with the adapter mapping technical errors appropriately. If repeated confirmation is idempotent, specify that repeated calls return success or the same status; the guarantee must be accurately enforced by the adapter/storage.
- **Exercise 4:** The use case only calls `ConfirmationNotifier.confirmed`, so swapping adapters happens at the composition root; tokens and HTTP statuses live inside the email/API adapter in the infrastructure layer, translating only meaningful error info across the contract if needed.

**Remember:** abstraction ownership should reflect **the needs and policies of the consumer**, not merely the accidental location where an interface was created. When application/domain defines appropriate ports, infrastructure implements them, and the composition root injects implementations, we decouple **business rules**, **technical details**, and **object wiring**. This forms the foundation for applying constructor injection, managing scope/lifecycle, and writing meaningful pure Java tests before adopting a DI container.
