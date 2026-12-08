# Keeping Business Logic Testable and Reusable Outside the Container

## 1. Goal: The Framework Assists Wiring, Not Own Business Rules

In the **DEPENDENCY_INJECTION** module, we learn to use **Dependency Injection (DI)** and **Inversion of Control (IoC)** to separate *where dependencies are used* from *where objects are created, configured, and assembled*. This mindset remains valid when an application begins using Spring, Jakarta CDI, or another DI container.

A DI container can help build object graphs, resolve dependencies by type/qualifier, and manage scopes. Yet **business logic does not need to know which container is running**, nor should it force booting the entire framework just to test a calculation rule or a use case.

The design goal of this lesson is:

> **Be able to instantiate business classes with `new` using caller-supplied dependencies, run and test them in plain Java; while the framework is solely responsible for wiring and integrating with the execution environment.**

For example, a `CheckoutService` class receiving `PaymentGateway` through its constructor:

~~~java
final class CheckoutService {
    private final PaymentGateway payments;

    CheckoutService(PaymentGateway payments) {
        this.payments = java.util.Objects.requireNonNull(payments);
    }
}
~~~

This is constructor injection even without any annotations. A CLI application can use `new CheckoutService(fakeGateway)`; a web application can let the container supply `payments`. **The constructor contract and business behavior do not need to change.**

A distinction is needed: "container-independent" does not mean "never use external libraries" in every situation. Boundaries should be chosen based on reuse goals and maintenance cost. In this lesson, we deliberately build the core in plain Java to see the mechanics clearly before introducing a DI container.

## 2. Signs Business Logic Is Tightly Coupled to a Framework

Not every use of annotations is wrong. The problem is **letting container or transport protocol details dictate the structure of business logic**.

| Symptom in a business class | Risk | Alternative approach |
| --- | --- | --- |
| Injects the whole `ApplicationContext` and calls `getBean()` | Real dependencies are hidden; bean selection errors appear late | Declare dependencies via constructor; inject a dedicated factory if needed |
| Business class calls `new HttpClient(...)`, opens DB, or reads env vars | Mixes business rules with infrastructure creation; hard to supply fakes | Composition root or adapter owns client creation |
| Business method accepts `HttpServletRequest` or returns `ResponseEntity` | Hard to reuse in CLI, batch, or message consumers | Controller converts HTTP into use-case commands/data |
| Core imports `@Autowired` or container APIs just to receive dependencies | Unit tests and core module depend on the framework unnecessarily | Plain-Java constructor; container invokes constructor via configuration |
| Domain directly uses a concrete repository bean with ORM-specific APIs | Coupled to persistence details; hard to test and swap adapters | Port shaped around consumer needs with an adapter doing the mapping |
| Uses `@Value` in domain to pull configuration policies | Hard to see inputs and hard to instantiate objects in tests | Inject a validated configuration value object |
| Tests for simple rules always boot the whole application context | Slow, sensitive to environment conditions, hard to diagnose | Unit-test business classes directly; test the container at integration level |

A service can be managed by a container while still **importing no framework types**. The container will instantiate it via its constructor, just like code in `main()`. Only classes genuinely responsible for HTTP communication, persistence, messaging, or framework lifecycles need to know the corresponding APIs.

### Distinguishing IoC from the Dependency Inversion Principle

- **IoC** is moving control/assembly out of the consuming class.
- **DI** is a technique for achieving that separation by supplying dependencies from outside.
- **Dependency Inversion Principle (DIP)** guides high-level policies away from depending directly on low-level details; suitable contracts sit at boundaries that need stability.

Having a DI container **does not automatically guarantee DIP**. If `CheckoutService` directly receives an HTTP repository or a JPA object defined in an infrastructure module, it can still be coupled to details. Conversely, a pure, stable formatter in the same module can be injected via concrete class without creating an interface solely to "follow DI."

## 3. Dividing Responsibilities: Core, Ports, Adapters, and Composition Root

A manageable structure consists of four roles:

1. **Business logic (core/use cases):** validation rules, invariants, ordering of business steps, meaning of outcomes.
2. **Dependency contracts (ports):** capabilities the core needs from outside, such as `PaymentGateway.charge` or `ReceiptJournal.save`.
3. **Adapters:** implement ports using concrete APIs such as HTTP, JDBC, ORM, queues, files, or in-memory storage.
4. **Composition root:** selects adapters, creates/configures instances, attaches lifecycles, and passes them into core constructors.

~~~mermaid
flowchart TB
    App["Application startup / DI container"]
    HTTP["HTTP Controller (inbound adapter)"]
    CLI["CLI command (inbound adapter)"]
    Core["CheckoutService (core)"]
    Port1["PaymentGateway (port)"]
    Port2["ReceiptJournal (port)"]
    HTTPGateway["HTTP payment adapter"]
    DbJournal["Database receipt adapter"]
    App -->|"wires"| Core
    App -->|"creates"| HTTPGateway
    App -->|"creates"| DbJournal
    HTTP -->|"invokes use case"| Core
    CLI -->|"invokes same use case"| Core
    Core -->|"depends on"| Port1
    Core -->|"depends on"| Port2
    HTTPGateway -.->|"implements"| Port1
    DbJournal -.->|"implements"| Port2
~~~

Along the **source-code** dependency direction, the core knows ports, and adapters know ports to implement them. The core does not need to import HTTP adapters, databases, or bean configuration classes.

The diagram does not mean every project must create four physical modules or an interface for every class. In small applications, these roles can live in the same module while staying distinct in **responsibilities and dependencies**. Splitting into physical modules becomes useful when you need build rules or architectural checks to prevent framework imports in the core.

### Who should own ports?

If `CheckoutService` only needs "charge by order ID and amount," the port should express exactly that need. Do not force the core to accept an external library client with dozens of configuration, retry, and tracing methods that the use case never uses.

~~~java
interface PaymentGateway {
    void charge(String orderId, long amountVnd);
}
~~~

An adapter can translate that call into a concrete API request. When switching payment providers, the core never has to know the new provider's DTOs, headers, tokens, or response codes.

## 4. Complete Plain-Java Example: The Same Use Case Running Outside a Container

The example builds payment processing and receipt journaling with these traits:

- `CheckoutService` receives two ports and `Clock` via constructor injection.
- Minimum/maximum amount configuration is validated right when creating the service.
- Per-operation data is validated inside the `checkout` method.
- Console and in-memory adapters serve the small program; later they can be swapped for real adapters without modifying the core.
- Uses no Spring, CDI, or mocking-framework annotations.

Save everything into **`FrameworkFreeCheckoutDemo.java`** (Java 11 or later):

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class FrameworkFreeCheckoutDemo {

    // Ports shaped around business needs.
    public interface PaymentGateway {
        void charge(String orderId, long amountVnd);
    }

    public interface ReceiptJournal {
        void save(Receipt receipt);
    }

    // Business result, not an HTTP response or ORM entity.
    public static final class Receipt {
        private final String orderId;
        private final long amountVnd;
        private final Instant createdAt;

        public Receipt(String orderId, long amountVnd, Instant createdAt) {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            if (amountVnd <= 0) {
                throw new IllegalArgumentException("amountVnd must be positive");
            }
            this.orderId = orderId;
            this.amountVnd = amountVnd;
            this.createdAt = Objects.requireNonNull(
                    createdAt, "createdAt");
        }

        public String orderId() {
            return orderId;
        }

        public long amountVnd() {
            return amountVnd;
        }

        public Instant createdAt() {
            return createdAt;
        }
    }

    // Plain-Java use case; unaware of container, HTTP, or database.
    public static final class CheckoutService {
        private final PaymentGateway gateway;
        private final ReceiptJournal journal;
        private final Clock clock;
        private final long minAmountVnd;
        private final long maxAmountVnd;

        public CheckoutService(
                PaymentGateway gateway,
                ReceiptJournal journal,
                Clock clock,
                long minAmountVnd,
                long maxAmountVnd) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
            this.journal = Objects.requireNonNull(journal, "journal");
            this.clock = Objects.requireNonNull(clock, "clock");

            if (minAmountVnd <= 0 || maxAmountVnd < minAmountVnd) {
                throw new IllegalArgumentException("Invalid amount limits");
            }

            this.minAmountVnd = minAmountVnd;
            this.maxAmountVnd = maxAmountVnd;
        }

        public Receipt checkout(String orderId, long amountVnd) {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            if (amountVnd < minAmountVnd || amountVnd > maxAmountVnd) {
                throw new IllegalArgumentException("Amount out of limits");
            }

            // Read time via dependency so results are deterministic in tests.
            Receipt receipt = new Receipt(orderId, amountVnd, clock.instant());

            gateway.charge(orderId, amountVnd);
            journal.save(receipt);

            return receipt;
        }
    }

    // Simple adapters for CLI/demo.
    public static final class ConsolePaymentGateway
            implements PaymentGateway {
        @Override
        public void charge(String orderId, long amountVnd) {
            System.out.println("CHARGE " + orderId + ": " + amountVnd);
        }
    }

    public static final class InMemoryReceiptJournal
            implements ReceiptJournal {
        private final List<Receipt> receipts = new ArrayList<>();

        @Override
        public void save(Receipt receipt) {
            receipts.add(Objects.requireNonNull(receipt, "receipt"));
        }

        public List<Receipt> snapshot() {
            return List.copyOf(receipts);
        }
    }

    public static void main(String[] args) {
        // Manual composition root: decides implementations, scope, and config.
        PaymentGateway payments = new ConsolePaymentGateway();
        InMemoryReceiptJournal journal = new InMemoryReceiptJournal();
        Clock clock = Clock.systemUTC();

        CheckoutService checkout =
                new CheckoutService(payments, journal, clock, 1_000, 5_000_000);

        Receipt receipt = checkout.checkout("ORDER-001", 150_000);
        System.out.println("RECEIPT " + receipt.orderId()
                + ": " + receipt.amountVnd() + " VND");
        System.out.println("JOURNAL SIZE " + journal.snapshot().size());
    }
}
~~~

Run:

~~~bash
javac FrameworkFreeCheckoutDemo.java
java FrameworkFreeCheckoutDemo
~~~

Sample output:

~~~text
CHARGE ORDER-001: 150000
RECEIPT ORDER-001: 150000 VND
JOURNAL SIZE 1
~~~

**The core is unaware of any container:** `CheckoutService` only needs `PaymentGateway`, `ReceiptJournal`, `Clock`, and the limits. `main()` can swap `ConsolePaymentGateway` for another adapter or hand graph construction over to a container.

**The core is unaware of transport:** there is no `HttpServletRequest` or `ResponseEntity`. CLI, HTTP controllers, and message consumers can all call the same `checkout(...)` method when passing proper business data.

**The core is unaware of persistence:** `Receipt` is a plain Java result object. When using JPA or JDBC, outer adapters can map `Receipt` to database tables or entities.

**The core still holds business rules:** validating limits, order IDs, and the sequence of calling both ports remains inside `CheckoutService`. "Framework-independent" does not mean pushing all logic into controllers or the composition root.

### Important note on transactions and side effects

The example calls `gateway.charge(...)` and then `journal.save(...)`. If payment succeeds yet saving the journal fails, **there is no atomic transaction across the two systems**. DI, constructor injection, and using a transaction manager bean do not automatically make external network calls atomic.

Real applications must choose an appropriate consistency policy: idempotency keys, payment statuses, controlled retries, outbox, sagas, or compensation when needed. This lesson focuses on **dependency boundaries and testability**, not describing a complete production payment system.

## 5. Unit Testing Without Booting Spring or Any Container

To prove the core is independently testable, we construct `CheckoutService` directly via its constructor, pass fakes to observe side effects, and use `Clock.fixed` to control time.

Create **`FrameworkFreeCheckoutDemoTest.java`** next to the example file:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class FrameworkFreeCheckoutDemoTest {

    static final class RecordingGateway
            implements FrameworkFreeCheckoutDemo.PaymentGateway {
        int calls;
        String lastOrderId;
        long lastAmountVnd;
        boolean fail;

        @Override
        public void charge(String orderId, long amountVnd) {
            calls++;
            lastOrderId = orderId;
            lastAmountVnd = amountVnd;
            if (fail) {
                throw new IllegalStateException("Payment failed");
            }
        }
    }

    static final class RecordingJournal
            implements FrameworkFreeCheckoutDemo.ReceiptJournal {
        final List<FrameworkFreeCheckoutDemo.Receipt> saved =
                new ArrayList<>();

        @Override
        public void save(FrameworkFreeCheckoutDemo.Receipt receipt) {
            saved.add(receipt);
        }
    }

    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    static void expect(
            Class<? extends RuntimeException> type,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException failure) {
            if (type.isInstance(failure)) {
                return;
            }
            throw new AssertionError("Wrong exception type", failure);
        }
        throw new AssertionError("Missing exception: " + type.getSimpleName());
    }

    public static void main(String[] args) {
        RecordingGateway gateway = new RecordingGateway();
        RecordingJournal journal = new RecordingJournal();

        Clock fixed = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);

        FrameworkFreeCheckoutDemo.CheckoutService checkout =
                new FrameworkFreeCheckoutDemo.CheckoutService(
                        gateway, journal, fixed, 1_000, 1_000_000);

        FrameworkFreeCheckoutDemo.Receipt receipt =
                checkout.checkout("ORDER-100", 150_000);

        check(gateway.calls == 1, "Must charge exactly once");
        check("ORDER-100".equals(gateway.lastOrderId), "Wrong order ID");
        check(gateway.lastAmountVnd == 150_000, "Wrong amount");
        check(journal.saved.size() == 1, "Must save one receipt");
        check(journal.saved.get(0) == receipt, "Must save returned result");
        check(receipt.createdAt().equals(
                Instant.parse("2026-01-01T00:00:00Z")),
                "Timestamp must come from injected clock");

        expect(IllegalArgumentException.class,
                () -> checkout.checkout("bad id", 100_000));
        expect(IllegalArgumentException.class,
                () -> checkout.checkout("ORDER-101", 500));
        check(gateway.calls == 1, "Invalid input must not call gateway");
        check(journal.saved.size() == 1, "Invalid input must not save");

        gateway.fail = true;
        expect(IllegalStateException.class,
                () -> checkout.checkout("ORDER-102", 200_000));
        check(gateway.calls == 2, "Failed attempt still calls gateway");
        check(journal.saved.size() == 1,
                "Failed payment must not record receipt");

        expect(NullPointerException.class,
                () -> new FrameworkFreeCheckoutDemo.CheckoutService(
                        null, journal, fixed, 1_000, 1_000_000));

        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac FrameworkFreeCheckoutDemo.java FrameworkFreeCheckoutDemoTest.java
java FrameworkFreeCheckoutDemoTest
~~~

These checks execute without any context, profile, annotation, database, or network. They verify business outcomes, input preconditions, port call counts, and failure paths when the adapter declines payment.

These tests **do not prove real HTTP or JDBC adapters work properly**. They prove the core behaves as expected against published contracts. Those contracts still need verification at other test layers so fakes and real adapters do not diverge in understanding.

## 6. Bringing the Same Core into Spring Without Editing Business Code

A DI container like Spring can construct the exact same object graph wired in `main()`. When adopting Spring in an application, put wiring configuration in the **application/integration layer** and keep core types free of framework imports.

The configuration example below is **Spring illustrative code**, requiring Spring dependencies and a matching Spring application context; it **does not belong to the two plain-Java files** run in the previous section.

~~~java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CheckoutWiring {

    @Bean
    FrameworkFreeCheckoutDemo.PaymentGateway paymentGateway() {
        // In production this can be a configured HTTP adapter.
        return new FrameworkFreeCheckoutDemo.ConsolePaymentGateway();
    }

    @Bean
    FrameworkFreeCheckoutDemo.ReceiptJournal receiptJournal() {
        // In production this can be a JDBC/JPA adapter.
        return new FrameworkFreeCheckoutDemo.InMemoryReceiptJournal();
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    FrameworkFreeCheckoutDemo.CheckoutService checkoutService(
            FrameworkFreeCheckoutDemo.PaymentGateway gateway,
            FrameworkFreeCheckoutDemo.ReceiptJournal journal,
            Clock applicationClock) {
        return new FrameworkFreeCheckoutDemo.CheckoutService(
                gateway, journal, applicationClock, 1_000, 5_000_000);
    }
}
~~~

Here, `CheckoutWiring` is a form of **composition root expressed as bean configuration**. Spring calls the factory methods to create beans and wires them according to their parameters. `CheckoutService` does not change a single line of code.

In real systems, replace demo adapters with production adapters; keep HTTP client creation, credential configuration, DB connections, and resource limits on the integration side. When multiple beans share a type, explicitly configure selection via qualifiers or framework-appropriate candidate resolution. Never rely on accidental variable names to decide an important business rule.

**Lifecycle note:** Spring can manage init/destroy callbacks for context-owned beans, yet successful bean creation **does not mean** external resources are healthy, nor does it automatically create transactions spanning multiple systems. Clarify scopes, owners, shutdown, and health/readiness per application.

### What about controllers?

It is completely normal for a controller class to depend on Spring, because its responsibility is precisely the **HTTP entry point**. It receives transport data, runs appropriate boundary validations, extracts trusted authenticated identity, converts data into use-case arguments, and maps outcomes/errors to HTTP responses.

~~~java
// Boundary sketch, not a standalone program.
final class CheckoutHttpController {
    private final FrameworkFreeCheckoutDemo.CheckoutService checkout;

    CheckoutHttpController(
            FrameworkFreeCheckoutDemo.CheckoutService checkout) {
        this.checkout = checkout;
    }

    ReceiptResponse handle(CheckoutRequest request) {
        FrameworkFreeCheckoutDemo.Receipt result =
                checkout.checkout(request.orderId(), request.amountVnd());
        return ReceiptResponse.from(result);
    }
}
~~~

`CheckoutRequest` and `ReceiptResponse` in the sketch are DTOs belonging to the HTTP adapter, to be defined in a real project. The point of the example is **the direction of translation**: the controller knows the use case, while the use case does not know the controller.

The same `CheckoutService` can be used from a command-line tool, a message consumer, or a scheduled job by swapping the **inbound adapter**, rather than duplicating business rules into every entry point.

## 7. Where Should Framework Annotations and Metadata Live?

There is no need to strictly ban every annotation in the core. However, if the goal is reusability outside the container, evaluate each framework dependency: **does it serve business rules or merely how the application is hosted?**

| Component | Should it know the framework? | Why |
| --- | --- | --- |
| Domain value objects, calculations, policies | Usually no | Can be instantiated and run in plain Java |
| Application use cases/services | Best to avoid DI container dependencies | Clean constructor API, easy to test and reuse |
| JPA/JDBC/HTTP/messaging adapters | Yes, when needed | Their job is integrating with the external environment |
| REST controllers | Yes, when needed | Responsible for HTTP protocol and DTO conversion |
| Bean configuration/composition root | Yes | Responsible for registration, bean selection, scopes, and lifecycle |
| HTTP DTO validation | Can use validation frameworks | Transport inputs need their own constraints and error messages |
| Domain invariants | Must live in the core | Must not rely solely on annotations on controllers |

For example, `@NotBlank` on an HTTP DTO can help catch malformed requests, yet **does not replace** invariant checks if the same use case is also invoked from a CLI or message consumer. Even if the HTTP adapter is removed, the core must still reject inputs violating its rules.

Likewise, `@Transactional` can be a very useful mechanism for database writes when placed at the **right transaction boundary**. Yet when a use case also calls an external gateway, consistency across multiple systems must be designed; a transaction annotation on a class does not turn two side effects into one atomic transaction.

### When the core genuinely needs a framework-provided capability

Sometimes a use case needs to emit events, manage a unit of work, or run retry policies. Ask what **capability** it needs before letting it know framework APIs.

For example, instead of letting the core call the framework's event bus directly, provide an `OrderEventPublisher` port if that is a boundary worth protecting. Adapters will decide whether to use Kafka, a message broker, an in-memory event bus, or another mechanism.

Do not create interfaces for every `String`, `List`, or pure helper. Only add abstractions where a genuine **point of variation/responsibility boundary** exists.

## 8. Layered Testing: Each Layer Answers a Different Question

Keeping the core independent does not mean skipping integration tests. A solid testing strategy defines clearly **what must be guaranteed at each layer**:

| Testing layer | How performed | What is verified |
| --- | --- | --- |
| **Core unit tests** | `new CheckoutService(fakeGateway, fakeJournal, fixedClock, ...)` | Rules, call ordering, error cases, invariants |
| **Port/adapter contract tests** | Same scenario suite run against fakes and real adapters when feasible | Adapters understand contracts identically; compatible data/exceptions |
| **Adapter integration tests** | Call HTTP sandbox, test database, or isolated integration environment | DTO mapping, persistence, protocols, config, and connectivity |
| **DI wiring/context tests** | Boot container with representative config | Beans present, qualifiers right, graph builds, scopes/hooks valid |
| **End-to-end tests** | Go through inbound adapters and involved systems | Application flow behavior at user or job level |

If every test boots the Spring context, small business bugs can be obscured by profile, database, or network conditions. Conversely, if **only** unit tests with fakes exist, a mismapped production adapter or missing bean binding can still break the application.

A practical guideline is **many fast, isolated unit tests, fewer yet targeted integration/wiring tests**, plus system tests for critical flows. Exact counts depend on project risk and scale; no fixed ratio is required.

### Testing a wiring bug is not testing business logic

For example, `CheckoutService` working with fakes does not guarantee the production `PaymentGateway` is registered with the container. A dedicated context test should confirm the application has the right adapter for the target environment, no two indistinguishable beans, no improper request-scope retention, and proper resource-closing callbacks. That is the responsibility of the **wiring layer**, not something core unit tests should carry.

## 9. Reusing Across CLI, Batch, and Workers Without Rewriting Business Logic

An architecture separating core from container allows reusing the same classes across multiple execution forms:

~~~mermaid
flowchart LR
    CLI["CLI composition root"] --> Core["CheckoutService"]
    Spring["Spring web application wiring"] --> Core
    Worker["Worker composition root"] --> Core
    Core --> Payments["PaymentGateway port"]
    Core --> Journal["ReceiptJournal port"]
    Sandbox["SandboxGateway"] -.-> Payments
    Http["HTTP Gateway adapter"] -.-> Payments
    Memory["InMemoryJournal"] -.-> Journal
    Database["DatabaseJournal"] -.-> Journal
~~~

What is reused are the **rules and use-case APIs**. Each application can build a different object graph:

- **CLI:** constructs local adapters, invokes the use case once, and exits.
- **Web:** container constructs and shares needed beans; controllers invoke the use case on incoming requests.
- **Worker:** its own composition root constructs adapters suited to queues, transactions, and jobs.

All three entry points do not necessarily share **the same instances**, configurations, or scopes. Code reuse does not mean sharing physical resources or permissions; each environment must configure authentication, authorization, timeouts, and ownership according to its needs.

An independent core library lets multiple applications share rules, yet must keep APIs stable, handle errors clearly, and avoid leaking transport objects from individual frameworks into public contracts.

## 10. Special Boundaries: Scopes, Transactions, Time, and Background Tasks

### 10.1. Scopes and captive dependencies

A shared `CheckoutService` can hold shared `PaymentGateway` and `ReceiptJournal` instances if they support sharing. However, it **should not directly retain a request context, session, or transaction living only for a single request**, even if the container allows injecting some reference via special mechanisms.

In plain Java, valid request data can be passed via method parameters or a request-scoped use case can be created via a factory. In containers, scoped proxies/providers can help resolve the current scope's object, yet **do not extend the request's lifetime**.

### 10.2. Transactions and consistency

A use case needing a database transaction can be executed inside a wrapper/orchestrator on the integration application side, or use a unit-of-work abstraction if it brings real architectural value. What matters is **choosing the right transaction boundary and avoiding treating external side effects as if they shared the same transaction**.

Simply moving `@Transactional` out of the core does not automatically make the system right; you must ensure the transaction mechanism actually wraps the data accesses it needs to cover. When using a proxy-based transaction framework, calling through the proxy, method visibility, and framework rules also affect whether the annotation takes effect.

### 10.3. Time, randomness, and configuration

Avoid scattering `Instant.now()` calls or environment-variable reads inside logic requiring deterministic tests. Injecting `Clock` or configuration value objects via the constructor lets tests fix time and swap policies without mutating process-wide environment state.

You do not need to invent custom interfaces for every JDK API. `Clock` is an abstract class supplied by Java that already serves as a clean seam for many time-related problems.

### 10.4. Async and request contexts

When work is handed off to an executor/queue, do not retain `HttpServletRequest` or request-scoped objects in a lambda running after the HTTP request finishes. Convert them into **appropriate command/job data with an independent lifecycle**, and apply authorization checks and data-protection policies during execution.

A DI container can manage worker beans yet does not automatically guarantee an HTTP request's context exists on another thread, nor ensure business-correct retries/idempotency.

## 11. Review Checklist: Is the Core Truly Container-Independent?

When reviewing a use-case class, try answering these questions:

1. Can I instantiate the class with `new` and its required dependencies without needing `ApplicationContext`?
2. Does the constructor clearly declare required dependencies, configuration parameters, and invariants?
3. Does the core import `HttpServletRequest`, `ResponseEntity`, client SDKs, ORM entities, or container APIs just to run business logic?
4. Do ports describe capabilities the consumer needs rather than copying the entire API of an external adapter?
5. Can I replace real adapters with fakes and freeze time in unit tests?
6. Is information available only per request/job passed and used within the right scope?
7. Who creates, uses, and closes shared pools, connections, files, or clients?
8. Are authorization logic and sensitive data handled at trusted boundaries, rather than relying on bean names/qualifiers?
9. When replacing Spring with a CLI entry point, which code has to change: **wiring/adapters** or business algorithms too?
10. Is there a wiring test verifying critical bean configuration and lifecycles in addition to core unit tests?

If most answers show that **only adapters and the composition root depend on the framework**, the architecture has a strong foundation for fast testing and reuse.

### Mistakes to avoid

| Practice | Why it causes problems | Better approach |
| --- | --- | --- |
| Core calls `context.getBean(...)` itself | Hides dependencies, couples core to container | Constructor injection or dedicated factory |
| Putting all business logic into controllers | Cannot reuse in CLI/workers; HTTP tests bear business logic | Thin controllers, clear use cases |
| Turning everything into interfaces | Unnecessary complexity for stable helpers/value objects | Abstractions at real points of variation |
| Validating only HTTP DTOs without protecting core invariants | Other entry points can create invalid state | Validate at boundaries and protect invariants in core |
| Using singleton beans to hold request data in fields | Wrong scope, mixes data across requests | Method injection, request factories, or proper scoped providers |
| Testing everything with `@SpringBootTest` | Slow and prone to environment dependencies | Direct unit tests + targeted integration tests |
| Testing only with fakes, skipping adapter/wiring tests | Misses mapping bugs, missing beans, and lifecycle issues | Test port contracts, adapters, and context |
| Using `@Transactional` to "guarantee" both network payment and DB | DB transactions do not span external systems | Design consistency, retries/idempotency properly |
| Service closes shared dependencies itself | Other consumers may use an already-closed resource | Composition root/lifecycle manager owns resources |
| Pushing all adapter selection into the domain | Core becomes aware of environment, vendors, profiles | Select adapters in wiring; pass contracts into core |

## 12. Practice Exercises

**Exercise 1 — Decoupling a framework from a use case.** An `InvoiceService` currently accepts `HttpServletRequest`, calls `getBean("invoiceRepository")`, and returns `ResponseEntity`. Redesign the constructor, use-case input/output, a repository port, and an HTTP translation controller. Explain which classes are allowed to import the framework.

**Exercise 2 — Container-free testing.** Using `FrameworkFreeCheckoutDemo`, add a plain-Java `DiscountPolicy` to the constructor. Create fake gateway/journal implementations and `Clock.fixed` to verify discounted totals, invalid inputs, and exact port call counts.

**Exercise 3 — Swapping adapters.** Write another `LoggingPaymentGateway` or `SandboxPaymentGateway`. Leave `CheckoutService` unchanged and change only one configuration line at the composition root. Then sketch a corresponding `@Bean` in the Spring wiring class.

**Exercise 4 — Reusing across two entry points.** Design a CLI command and an HTTP controller that both call `CheckoutService`. Compare input types, where trusted identity comes from, how errors map to exit codes/HTTP responses, and which business rules are shared.

**Exercise 5 — Scope and lifecycle.** Given a shared bean holding a real `RequestContext` in a field, write a test with two different requests that exposes the bug, fix it using method parameters or a per-request factory, and clarify resource-closing responsibility.

**Exercise 6 — Partitioning test boundaries.** Create a test matrix for a JDBC-backed receipt-saving adapter: what core unit tests can verify; what must be tested against a database; and what only a Spring context startup test catches.

**Exercise 7 — Handling business consistency.** If `gateway.charge` succeeds yet `journal.save` fails, describe the real-world state that can occur. Propose an idempotent recovery mechanism and explain why a DI container is not a cross-system transaction mechanism.

Key takeaway: **a framework can construct and manage the object graph, while business behavior should be expressed through clear Java contracts**. By keeping controllers/adapters at the edges, wiring at the composition root, managing scopes/lifecycles deliberately, and testing the core directly, you can move from manual DI to a DI container without losing testability or reusability in other environments.
