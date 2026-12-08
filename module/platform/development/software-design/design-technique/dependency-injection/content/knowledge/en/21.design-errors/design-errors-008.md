# Creating interfaces or factories without substitution or lifecycle needs

## 1. Trying to "do DI properly" and making the design more complex instead

**Dependency Injection (DI)** separates **using dependencies** from **creating and wiring objects**. In plain Java, a service can receive objects already created at the **composition root** via its constructor, requiring no framework or DI container.

A common design mistake is treating DI as a rigid rule:

> Every class must have an interface; every object must be created via a factory; never write `new`.

The result can be a proliferation of `IOrderFormatter`, `OrderFormatterImpl`, `OrderFormatterFactory`, and `OrderFormatterFactoryImpl` even when the application has only a single stable formatting algorithm, needs no fresh per-call sessions, holds no closeable resources, and has no reason to swap the component.

At that point, abstractions do not hide real variation—they **add indirection hops for readers**. To understand a simple calculation, developers must open multiple files, trace bindings, and check whether the factory does anything beyond calling a constructor.

This lesson belongs to the **Design Errors** chapter of the **DEPENDENCY_INJECTION** module. Its goal is to distinguish **constructor injection**, **interfaces**, **factories**, **providers**, and the **composition root**; knowing when to use each, avoiding *overengineering* while retaining testability, implementation selection, and scope/lifecycle management when genuinely needed.

**Core point:** DI **does not require interfaces**; constructor injection can accept a concrete class. A factory **is not a prerequisite for DI**; calling `new` at the composition root is a valid wiring approach.

## 2. Recognizing abstractions that deliver no practical benefit

Consider a design that appears "flexible":

~~~java
// Sketch: dependent types within a single application.
interface ReceiptFormatter {
    String format(String id, long totalVnd);
}

final class DefaultReceiptFormatter implements ReceiptFormatter {
    @Override
    public String format(String id, long totalVnd) {
        return id + ": " + totalVnd + " VND";
    }
}

interface ReceiptFormatterFactory {
    ReceiptFormatter create();
}

final class DefaultReceiptFormatterFactory
        implements ReceiptFormatterFactory {
    @Override
    public ReceiptFormatter create() {
        return new DefaultReceiptFormatter();
    }
}
~~~

If **only one formatter** is used, it holds no per-request state, opens no resources, and creation merely calls an empty constructor, the factory above coordinates no policy at all. A class with a pure `format` method may suffice:

~~~java
final class ReceiptFormatter {
    String format(String id, long totalVnd) {
        return id + ": " + totalVnd + " VND";
    }
}

final class ReceiptService {
    private final ReceiptFormatter formatter;

    ReceiptService(ReceiptFormatter formatter) {
        this.formatter = java.util.Objects.requireNonNull(
                formatter, "formatter");
    }
}

// Composition root:
ReceiptService service = new ReceiptService(new ReceiptFormatter());
~~~

These snippets are structural examples, not standalone programs with `main`. Constructor injection is still present: `ReceiptService` **does not create the formatter inside business behavior**; the caller chooses and supplies the dependency.

**Can constructor injection itself be skipped for a strictly pure helper?** Yes, depending on responsibility boundaries. If `ReceiptFormatter` is a very stable internal detail, the service may own it or call a pure function. Still, keeping constructor injection for a concrete class remains useful when you want the composition root to decide configuration and instance sharing. There is no need to promote every decision into an interface/factory pair.

### Warning signs

- An interface has exactly one implementation, merely mirroring method signatures verbatim with no boundary or variation to protect.
- A factory only executes `return new X()`, taking no runtime parameters and coordinating no scope, cache, resources, or initialization rules.
- Adjusting one calculation requires updating an interface, implementation, factory, and DI configuration without any business reason.
- Tests have to mock pure calculations instead of using the real implementation.
- `Impl` or `Factory` suffixes appear by convention, yet nobody can answer what can be swapped or who owns the product.

These are **signals to investigate**, not automatic proof that an abstraction is wrong. An interface with a single implementation can still be a **valuable port** if it keeps the core decoupled from SDKs/DB/network or creates a seam for testing side effects.

## 3. Interfaces are contracts: create them for boundaries or variation

An **interface** describes capabilities needed by a consumer. It brings value when backed by a **concrete design reason**, not merely to satisfy the Dependency Inversion Principle (DIP) on paper.

| Situation | Can an interface help? | Reason |
| --- | --- | --- |
| Two interchangeable algorithms/policies | Yes | Consumers depend on a shared contract rather than each algorithm |
| External communication: email, HTTP, payments, DB persistence | Usually yes | Isolates core from I/O and SDKs; testable with fakes |
| A stable module needs isolation from another module's implementation | Possibly | Clear architectural boundary and change ownership |
| Single immutable calculation, no I/O | Usually unnecessary | A concrete class or pure function is simple enough |
| Tests need to simulate infrastructure errors/latency | Usually yes | Port allows fakes to simulate failure behavior |
| Vague speculation "maybe we'll swap it someday" | Not sufficient | Can refactor when the real need appears, avoiding premature design |

**The current number of implementations is not the sole criterion.** For instance, `PaymentGateway` may have only one production adapter yet remain a sound port because business logic should avoid depending directly on a payment SDK, and unit tests must avoid charging real money.

By contrast, `ShippingCalculator` with a stable, pure formula does not need `ShippingCalculatorInterface` just to use constructor injection. In unit tests, the **real calculator** can be used directly because it is fast, deterministic, and side-effect-free.

### Distinguishing DI and DIP

- **DI:** an object receives dependencies from outside; dependency types may be classes, abstract classes, or interfaces.
- **DIP:** high-level policies avoid depending on low-level details by relying on abstractions at meaningful boundaries.

Using a DI container, adding interfaces, or appending `Impl` suffixes **does not automatically** produce a DIP-compliant architecture. Dependency quality depends on contracts expressing **the consumer's needs**, rather than copying a provider's sprawling API verbatim.

## 4. Factories are not mandatory wrappers around constructors

A **factory** is a component producing products under a contract. It adds value when creating the product entails a decision that the caller should not make itself.

A factory can be useful if:

1. **Parameters are known only at runtime**, such as `reportId`, an export path, or per-request configuration.
2. **Each task needs a fresh instance** with its own state, transaction, buffer, or session.
3. **Constructing a complex object graph**, validating preconditions and cleaning up resources if creation fails halfway.
4. **Deferring creation** of an expensive dependency until first use; the factory/provider expresses creation timing.
5. **Pooling, caching, or implementation-selection policies** are needed that the composition root cannot satisfy with a single fixed instance.

However, a factory **is unnecessary** when the result is a pure object, cheap to construct, has no state needing isolation, and its constructor already describes all inputs.

~~~java
// A wrapper that may add no real value.
final class EmptyHelperFactory {
    Helper create() {
        return new Helper();
    }
}
~~~

If `Helper` is an immutable calculation object, the composition root can simply call `new Helper()` and inject it. Conversely, if `Helper` must be **created fresh per request due to mutable state**, needs runtime arguments, or manages a resource, a factory can be the exact right seam.

**Key point:** the name `Factory` does not automatically mandate creating a fresh instance on every call, nor does `Supplier<T>.get()` promise fresh creation, caching, or lifecycle management. A factory contract must explicitly specify *when creation happens, how long the product lives, and who closes it*.

## 5. Selection table: direct, interface, factory, or provider?

| Real need | Usually fitting lean solution | Check before choosing |
| --- | --- | --- |
| Pure, immutable class configured at startup | Inject **concrete class** via constructor | Are variants or module boundaries needed? |
| Calculation used purely internally | Class or pure function | Are you adding an abstraction solely to mock? |
| External I/O or SDK needing isolation from core | **Port interface** and adapter | Does the contract reflect consumer needs? |
| Multiple independent algorithms | **Strategy interface** | Is there real behavioral variation, not just differing config numbers? |
| A new session per job | Session-creating **factory** | Does the caller know when to close it? |
| One-time lazy init or resolving in active scope | **Provider/lazy holder** | Are thread safety and lifecycle guaranteed? |
| Many dependencies yet simple, stable graph | **Manual composition root** | Is a general-purpose container/factory actually needed? |
| Complex configuration, multiple scopes, multiple variants | DI container/contextual factories | Does overall complexity decrease? |

This table is a thinking aid, **not an absolute rule**. Product volatility, module structure, test isolation needs, and operational requirements can all shift the choice.

## 6. Plain Java example: concrete dependency and a genuinely needed port

The following example intentionally **avoids** creating an interface for the shipping fee calculator because it is a small, stable, I/O-free computation. Meanwhile, recording invoices causes side effects, so we define `InvoiceJournal` as a **port** so tests do not write production data.

Object graph:

~~~mermaid
flowchart TB
    Root["App.main / Composition root"]
    Calc["ShippingCalculator (concrete, pure)"]
    Journal["ConsoleInvoiceJournal : InvoiceJournal"]
    Clock["Clock"]
    Service["InvoiceService"]
    Root -->|"creates fee config"| Calc
    Root -->|"creates adapter"| Journal
    Root -->|"supplies"| Clock
    Root -->|"constructor injection"| Service
    Service -->|"uses concrete"| Calc
    Service -->|"uses I/O port"| Journal
    Service --> Clock
~~~

`InvoiceService` knows only **how to use** the calculator and journal. The composition root retains decisions on how to create and supply them. An extra interface for the calculator would not make this design "more DI."

Save the following program as **`LeanDiDemo.java`** (requires Java 11 or later):

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class LeanDiDemo {

    // Concrete dependency: calculation with no I/O and no mutable state.
    public static final class ShippingCalculator {
        private final long standardFeeVnd;
        private final long freeFromVnd;

        public ShippingCalculator(long standardFeeVnd, long freeFromVnd) {
            if (standardFeeVnd < 0 || freeFromVnd <= 0) {
                throw new IllegalArgumentException(
                        "Cấu hình phí/ngưỡng không hợp lệ");
            }
            this.standardFeeVnd = standardFeeVnd;
            this.freeFromVnd = freeFromVnd;
        }

        public long feeFor(long subtotalVnd) {
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException(
                        "subtotalVnd phải dương");
            }
            return subtotalVnd >= freeFromVnd ? 0 : standardFeeVnd;
        }
    }

    // Justified port: persistence/transmission boundary with side effects.
    public interface InvoiceJournal {
        void save(Invoice invoice);
    }

    // Value object as business outcome; no factory needed merely to avoid new.
    public static final class Invoice {
        private final String id;
        private final long subtotalVnd;
        private final long shippingFeeVnd;
        private final long totalVnd;
        private final Instant createdAt;

        public Invoice(
                String id, long subtotalVnd, long shippingFeeVnd,
                long totalVnd, Instant createdAt) {
            if (id == null || !id.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("id không hợp lệ");
            }
            if (subtotalVnd <= 0 || shippingFeeVnd < 0) {
                throw new IllegalArgumentException("Số tiền không hợp lệ");
            }
            if (totalVnd != Math.addExact(subtotalVnd, shippingFeeVnd)) {
                throw new IllegalArgumentException("Tổng tiền không khớp");
            }
            this.id = id;
            this.subtotalVnd = subtotalVnd;
            this.shippingFeeVnd = shippingFeeVnd;
            this.totalVnd = totalVnd;
            this.createdAt = Objects.requireNonNull(
                    createdAt, "createdAt");
        }

        public String id() { return id; }
        public long subtotalVnd() { return subtotalVnd; }
        public long shippingFeeVnd() { return shippingFeeVnd; }
        public long totalVnd() { return totalVnd; }
        public Instant createdAt() { return createdAt; }
    }

    public static final class InvoiceService {
        private final ShippingCalculator shipping;
        private final InvoiceJournal journal;
        private final Clock clock;

        // Constructor injection accepts both classes and interfaces.
        public InvoiceService(
                ShippingCalculator shipping,
                InvoiceJournal journal,
                Clock clock) {
            this.shipping = Objects.requireNonNull(shipping, "shipping");
            this.journal = Objects.requireNonNull(journal, "journal");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public Invoice issue(String invoiceId, long subtotalVnd) {
            if (invoiceId == null
                    || !invoiceId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException(
                        "invoiceId không hợp lệ");
            }
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException(
                        "subtotalVnd phải dương");
            }

            long fee = shipping.feeFor(subtotalVnd);
            long total = Math.addExact(subtotalVnd, fee);

            Invoice invoice = new Invoice(
                    invoiceId, subtotalVnd, fee, total, clock.instant());
            journal.save(invoice);
            return invoice;
        }
    }

    // Illustrative adapter: no database needed to run the lesson.
    public static final class ConsoleInvoiceJournal
            implements InvoiceJournal {
        @Override
        public void save(Invoice invoice) {
            System.out.println(
                    "ISSUED " + invoice.id()
                    + ": subtotal=" + invoice.subtotalVnd()
                    + ", shipping=" + invoice.shippingFeeVnd()
                    + ", total=" + invoice.totalVnd());
        }
    }

    public static void main(String[] args) {
        // Plain Java composition root; no factory needed per class.
        ShippingCalculator calculator =
                new ShippingCalculator(20_000, 200_000);
        InvoiceJournal journal = new ConsoleInvoiceJournal();
        Clock clock = Clock.systemUTC();

        InvoiceService service =
                new InvoiceService(calculator, journal, clock);
        service.issue("INV-001", 150_000);
        service.issue("INV-002", 200_000);
    }
}
~~~

Compile and run:

```bash
javac LeanDiDemo.java
java LeanDiDemo
```

Expected output:

~~~text
ISSUED INV-001: subtotal=150000, shipping=20000, total=170000
ISSUED INV-002: subtotal=200000, shipping=0, total=200000
~~~

### Why not add an interface for `ShippingCalculator`?

- The current algorithm is a pure formula making no network or database calls.
- `ShippingCalculator` is configured with two numbers at startup and holds no mutable request state.
- We can **test the real class** quickly; no mock is needed to avoid side effects.
- `InvoiceService` still does not call `new ShippingCalculator`: the composition root creates and supplies it.
- Should **genuinely independent policies** arise later, we can extract `ShippingPolicy` and migrate the constructor parameter to that contract protected by tests.

There is no factory because **no per-order session needs to be opened**. `Invoice` is created with `new` right inside the use case because it is a **business outcome**, not an infrastructure dependency hidden inside.

### Why is `InvoiceJournal` an interface?

`journal.save` is a side-effect boundary. Tests can pass a fake recording calls; production can use files, a database, or a queue. This interface serves a **practical role**, even if the small application currently has only a console adapter.

Still, an interface **is not mandatory for every I/O task**. In a small tool that only writes one file and is tested with a temporary directory, injecting a concrete class can suffice. The decision rests on the cost of protecting the boundary and testing needs, not a rule that "every I/O requires an interface."

## 7. Unit tests without mocking pure calculations

Let us verify the fee configuration and use case using the **real calculator**, replacing only the side-effecting journal with a fake. This is a clear example of **minimal abstractions yet strong testability**.

Save as **`LeanDiDemoTest.java`** in the same directory as the program:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class LeanDiDemoTest {

    static final class RecordingJournal
            implements LeanDiDemo.InvoiceJournal {
        final List<LeanDiDemo.Invoice> saved = new ArrayList<>();

        @Override
        public void save(LeanDiDemo.Invoice invoice) {
            saved.add(invoice);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectFailure(
            Class<? extends RuntimeException> expected, Runnable work) {
        try {
            work.run();
        } catch (RuntimeException failure) {
            if (expected.isInstance(failure)) {
                return;
            }
            throw new AssertionError("Sai loại ngoại lệ", failure);
        }
        throw new AssertionError("Không xảy ra ngoại lệ mong đợi");
    }

    public static void main(String[] args) {
        LeanDiDemo.ShippingCalculator realCalculator =
                new LeanDiDemo.ShippingCalculator(20_000, 200_000);

        check(realCalculator.feeFor(150_000) == 20_000,
                "Dưới ngưỡng phải chịu phí");
        check(realCalculator.feeFor(200_000) == 0,
                "Đúng ngưỡng phải miễn phí");
        check(realCalculator.feeFor(250_000) == 0,
                "Trên ngưỡng phải miễn phí");

        expectFailure(IllegalArgumentException.class,
                () -> new LeanDiDemo.ShippingCalculator(-1, 200_000));
        expectFailure(IllegalArgumentException.class,
                () -> realCalculator.feeFor(0));

        RecordingJournal journal = new RecordingJournal();
        Clock fixed = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);

        LeanDiDemo.InvoiceService service =
                new LeanDiDemo.InvoiceService(
                        realCalculator, journal, fixed);

        LeanDiDemo.Invoice first = service.issue("INV-001", 150_000);
        check(first.shippingFeeVnd() == 20_000, "Sai phí");
        check(first.totalVnd() == 170_000, "Sai tổng");
        check(first.createdAt().equals(
                Instant.parse("2026-01-01T00:00:00Z")),
                "Clock phải kiểm soát thời gian");
        check(journal.saved.size() == 1
                && journal.saved.get(0) == first,
                "Journal phải nhận đúng kết quả");

        LeanDiDemo.Invoice second = service.issue("INV-002", 200_000);
        check(second.shippingFeeVnd() == 0, "Sai ngưỡng miễn phí");
        check(journal.saved.size() == 2, "Phải lưu hai hóa đơn");

        expectFailure(IllegalArgumentException.class,
                () -> service.issue("sai mã", 10_000));
        expectFailure(IllegalArgumentException.class,
                () -> service.issue("INV-003", 0));
        check(journal.saved.size() == 2,
                "Dữ liệu không hợp lệ không được lưu");

        // Guard arithmetic overflow before calling adapter.
        LeanDiDemo.InvoiceService hugeService =
                new LeanDiDemo.InvoiceService(
                        new LeanDiDemo.ShippingCalculator(
                                20_000, Long.MAX_VALUE),
                        journal,
                        fixed);
        expectFailure(ArithmeticException.class,
                () -> hugeService.issue("INV-004", Long.MAX_VALUE - 1));
        check(journal.saved.size() == 2,
                "Tràn số không được gây tác dụng phụ");

        expectFailure(NullPointerException.class,
                () -> new LeanDiDemo.InvoiceService(
                        null, journal, fixed));

        System.out.println("Tất cả kiểm thử đều đạt.");
    }
}
~~~

Run:

~~~bash
javac LeanDiDemo.java LeanDiDemoTest.java
java LeanDiDemoTest
~~~

The test requires no Spring, annotations, test containers, mocking frameworks, or real files. `ShippingCalculator` is a concrete implementation yet still injected and tested directly. `Clock.fixed` keeps time deterministic. `RecordingJournal` isolates side effects because **that is the boundary requiring substitution in tests**.

A separate integration test remains necessary if `InvoiceJournal` is later backed by a database or HTTP. Unit tests with fakes do not prove a real adapter maps data properly.

## 8. Before and after removing unnecessary abstractions

Suppose a team currently uses a wrapper chain:

~~~mermaid
flowchart LR
    Root["Composition root"]
    FactoryInterface["IShippingCalculatorFactory"]
    FactoryImpl["ShippingCalculatorFactoryImpl"]
    CalcInterface["IShippingCalculator"]
    CalcImpl["ShippingCalculatorImpl"]
    Service["InvoiceService"]
    Root --> FactoryInterface
    FactoryInterface --> FactoryImpl
    FactoryImpl -->|"new"| CalcImpl
    CalcImpl -.-> CalcInterface
    Service --> CalcInterface
~~~

If all those classes exist merely for **a single fixed formula**, this graph raises comprehension cost without adding meaningful operational capability.

After simplifying:

~~~mermaid
flowchart LR
    Root["Composition root"]
    Calc["ShippingCalculator"]
    Service["InvoiceService"]
    Root -->|"new and constructor injection"| Service
    Root -->|"new"| Calc
    Service -->|"uses"| Calc
~~~

Removing redundant interfaces/factories does not eliminate **dependency injection**. When the need arises, a seam can be introduced right where required instead of maintaining speculative seams from day one.

### Comparing cost of change

| Change | Unnecessarily complex model | Lean model |
| --- | --- | --- |
| Change free-shipping threshold | May require tracing factory/bean bindings | Update config at the composition root |
| Change fee calculation details without changing contract | Still edits the implementation | Edit calculator class and tests |
| Test `InvoiceService` | May mock unnecessary interfaces | Use real calculator and fake journal |
| Add a genuinely different fee policy | Must reorganize bindings/implementation selection | Add a purposeful `ShippingPolicy` and tests |
| Need short-lived stateful sessions | Current factory may still lack explicit lifecycle | Add a dedicated factory with an ownership contract |

**There is no rule that every refactor must shrink the number of classes.** When flexibility delivers real value or a library API is used independently by multiple modules, keeping the abstraction can be right. What to avoid is maintaining layers purely out of fear of unproven future changes.

## 9. When is a single-implementation interface still worth keeping?

The flaw does not lie in the number "one implementation." The following are legitimate reasons even with a single production adapter:

**Protecting infrastructure boundaries.** `PaymentGateway` has only one payment provider today, yet the core must avoid depending on the payment SDK, and fake tests must avoid charging real cards.

**Defining cross-module contracts.** One team owns the business module while another owns the data adapter. A consumer-side port lets both modules evolve independently within the contract.

**Reducing side-effect testing risk.** If tests would otherwise have to open network connections, databases, or real queues just because no seam exists, a small interface makes tests faster and more reliable.

**Confirmed policy volatility.** Product requirements already call for multiple pricing, notification, or regional dispatch strategies, even though only one is implemented today.

**Limiting library or runtime dependencies.** A core reused across both CLI and web should not have to import web framework libraries.

In every case, ask **which side owns the interface**. A good port expresses consumer needs like `save(invoice)`, rather than mirroring an entire vendor repository or SDK API.

### Do not use an interface as a "free pass" for coupling

Suppose:

~~~java
interface PaymentSdkWrapper {
    VendorPaymentResponse postVendorCharge(VendorPaymentRequest request);
}
~~~

If the core still has to import `VendorPayment...` types, adding the interface has not truly isolated vendor details. A more business-meaningful port might accept `orderId` and an amount, leaving the adapter to map vendor DTOs.

An interface helps when it **defines a change boundary**, not simply because it carries the `interface` keyword.

## 10. When does a factory genuinely solve lifecycle?

A factory is worth more than a `new` wrapper when it addresses **creation timing, scope, runtime arguments, or ownership**.

For example, each report export needs to open a different file; a single `BufferedWriter` cannot be injected into a singleton `ReportService` and reused for every report.

~~~java
// Contract sketch; remaining types are defined by the application.
interface ExportSession extends AutoCloseable {
    void write(String line) throws java.io.IOException;

    @Override
    void close() throws java.io.IOException;
}

interface ExportSessionFactory {
    ExportSession open(String reportId) throws java.io.IOException;
}

final class ReportService {
    private final ExportSessionFactory sessions;

    ReportService(ExportSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(
                sessions, "sessions");
    }

    void export(String reportId, String content)
            throws java.io.IOException {
        try (ExportSession session = sessions.open(reportId)) {
            session.write(content);
        }
    }
}
~~~

Here the factory carries **real responsibility**:

- Accepts `reportId`, known only when the operation begins.
- Each `open()` supplies an appropriate session.
- The caller owns the returned product and closes it with `try-with-resources`.
- If `open()` fails after allocating partial resources before returning, the factory must clean up what it opened itself.
- The factory may retain references to configuration or shared resources, yet should never inadvertently transfer closing rights of app-level resources to individual reports.

This factory is **not equivalent** to `DefaultReceiptFormatterFactory.create()` in the opening example, because it models a lifecycle policy that direct constructor injection cannot represent with a single instance.

### Providers and lazy loading differ from per-call factories

If you only want to build an expensive index **on first access and reuse it**, a caching lazy provider fits better than a factory creating new objects every call. If a singleton must access a request-scoped dependency, the provider must resolve within the active scope and **must not** allow caching a real request instance inside the singleton.

`Supplier<T>` is a functional API and does not automatically guarantee lazy, memoization, or fresh-instance semantics. When picking an abstraction, document its behavior rather than guessing from the method name `get()`.

## 11. Impact of overengineering on the object graph, scope, and configuration errors

Unnecessary abstractions not only multiply files—they increase the number of joints to manage:

- **More bindings:** an interface with one implementation still needs registration; multiple implementations bring risks of wrong, duplicate, or missing bindings.
- **Ambiguous lifecycles:** pointless factories/proxies obscure who creates, holds, and closes products.
- **Brittle tests:** mocking every pure helper makes tests verify "called the right method" instead of business outcomes.
- **Navigation overhead:** jumping across interfaces, factories, implementations, and bean configs just to follow one formula.
- **Needless error deferral:** using lazy/providers for required dependencies can push configuration errors from startup to first use.
- **Masked responsibility issues:** a service can keep violating single responsibility even when every dependency has an interface.

Conversely, deleting every abstraction also risks losing protective infrastructure boundaries. The goal is **placing abstractions where real variation exists**: algorithm variants, side effects, scoped creation, or inter-module interfaces.

~~~mermaid
flowchart TD
    Need["Need a dependency"]
    Need --> Different{"Multiple behaviors or boundary to protect?"}
    Different -->|"Yes"| Port["Purposeful interface / port"]
    Different -->|"No"| Concrete["Inject concrete class or use pure helper"]
    Need --> Lifetime{"Need fresh/deferred creation or resource management per use?"}
    Lifetime -->|"Yes"| Factory["Factory / provider with lifecycle contract"]
    Lifetime -->|"No"| Direct["Create at composition root, inject directly"]
~~~

The two questions in the diagram are **independent**: you may need an interface without needing a factory, or need a factory producing concrete objects without needing an interface per product.

## 12. Safe refactoring process when there are already too many interfaces/factories

Do not delete interfaces en masse just because you see one implementation. Ensure changes do not break public APIs, module boundaries, or prior test goals.

1. **Map the dependency graph.** For each interface/factory, record consumers, implementations, creation sites, scope, and owner.
2. **Look for why it exists.** Are there multiple strategies, I/O ports, SDKs, cross-module contracts, runtime arguments, caching, or closeable resources?
3. **Inspect actual usage.** Is the factory called per request? Do products carry isolated state? Is the interface used in integrations or plugins?
4. **Lock down behavior and existing tests.** Test business outcomes, boundary conditions, and error paths—not only mock invocations.
5. **Simplify pointless seams first.** For instance, remove a factory that only calls a no-arg constructor and let the composition root construct the concrete dependency.
6. **Update consumers to appropriate constructors.** When dropping an interface, inject the concrete class directly; validate required dependencies with `Objects.requireNonNull`.
7. **Keep ports that genuinely protect infrastructure.** If faking I/O or isolating SDKs is needed, do not delete the port just because there is one adapter.
8. **Verify lifecycle and scope.** If an old factory truly opened/closed resources, transfer that responsibility to another owner before removing it.
9. **Run unit tests and scoped wiring/integration tests.** Structural refactoring must not silently alter business semantics or ownership.
10. **Document criteria for adding abstractions later.** For example, when a second strategy arrives, task-scoped instances are needed, or the core must avoid vendor APIs.

This is **evidence-based refactoring**, rather than building every abstraction layer upfront hoping the future will need it.

## 13. Common judgment errors

| Misconception | More accurate view |
| --- | --- |
| "DI requires injecting interfaces." | Concrete constructor injection is still DI |
| "An interface with one implementation is always wrong." | It may be an I/O port, test seam, or module contract |
| "Factories always make code easier to test." | Responsibility-free factories may just add classes to mock |
| "Every `new` in an app violates IoC." | Creating value objects, collections, and wiring at the composition root is normal |
| "Using a DI container requires an interface per bean." | Containers can instantiate and inject concrete classes |
| "To change code later, create every abstraction upfront." | You can refactor when real variation appears with tests in place |
| "An immutable class needs a factory to manage lifecycle." | Without resources, mutable state, or creation policy, a constructor suffices |
| "Injecting a singleton means wrong scope." | Shared singletons can be right if they hold no request state and are thread-safe |
| "Using `Supplier` means creating a new instance every time." | Behavior is defined by the supplier's implementation |
| "Mocking every dependency makes a good unit test." | Using real pure concrete classes and faking only at real boundaries yields better tests |
| "Adding more interfaces guarantees looser coupling." | Coupling depends on boundary quality, not interface count |
| "A factory automatically closes everything it returns." | Ownership must be stated: does the caller, factory, or scope manager close it? |

## 14. Decision checklist before adding an abstraction

Before creating an **interface**, answer:

- Are there at least two interchangeable behaviors, or a confirmed variation point?
- Is there an I/O, SDK, module, or test boundary needing isolation?
- Does the contract express **the consumer's needs** rather than copying the implementation's API?
- If a concrete class is used today, would changing it later truly be expensive and risky?

Before creating a **factory/provider**, answer:

- Are runtime parameters known only per task needed?
- Is a fresh object needed per request, session, or transaction?
- Are there lazy, pooling, caching, implementation-selection, or complex initialization rules?
- Who owns/closes the product? If partial creation fails, who cleans up?
- Is `new` at the composition root already simple, clear, and lifecycle-correct?

Before adopting a **DI container**, ask further: have the object graph, configuration variants, and scopes grown complex enough that a container significantly cuts maintenance cost? With only a few dependencies and a readable composition root, **manual DI may already suffice**.

## 15. Practice exercises and self-evaluation

**Exercise 1 — Remove a pointless factory.** Given `TaxCalculatorFactory.create()` always returning `new TaxCalculator(10)` with no state, I/O, or selection logic, move instantiation to the composition root, inject `TaxCalculator` directly, and confirm tests still produce the same results.

**Exercise 2 — Keep a justified interface.** An `OrderService` uses only a single JDBC adapter to persist data, yet unit tests currently have to open a real database. Explain why `OrderRepository` is a valuable port even with only one production implementation. Design a test fake and a JDBC persistence adapter.

**Exercise 3 — Real variation arrives.** `ShippingCalculator` gains two independent business strategies: weight-based and region-based shipping. Determine when extracting `ShippingPolicy` pays off, which parameters the contract needs, and where the policy is selected at the composition root.

**Exercise 4 — Per-task factory.** A `ReportService` needs to open a different file per request. Write `ExportSessionFactory` and `ExportSession extends AutoCloseable` interfaces. Who must close the session? If opening a second file fails after opening the first, who releases the opened resource?

**Exercise 5 — Try testing without mocks.** Using `LeanDiDemo`, combine the real `ShippingCalculator`, `Clock.fixed`, and a fake `InvoiceJournal` to test the free-shipping threshold, totals, invalid inputs, and absence of side effects after arithmetic overflow.

**Exercise 6 — Redraw the object graph.** A project has `UserService → UserValidatorInterface → UserValidatorImpl` and `UserValidatorFactoryImpl` simply calling a constructor. Draw before/after graphs after removing redundant layers; list conditions under which you would **not** remove that abstraction.

**Exercise 7 — Scope and concurrency.** A factory returns the same mutable builder for every request. Does naming the method `create()` guarantee a fresh product? Write a two-request test, point out the state-mixing risk, and propose a new factory contract if each request needs an isolated instance.

**Exercise 8 — Reasoning in code review.** When a colleague insists every service must have an interface "to follow SOLID," explain using three example groups: (a) pure concrete helpers; (b) single-implementation I/O ports; (c) multi-implementation strategies. For each group, propose the minimal justified abstractions.

**Conclusion:** Good DI design **declares needed dependencies, places instantiation decisions at the right boundary, and manages lifecycles intentionally**. Interfaces protect boundaries or swap behavior; factories coordinate creation and scopes. Without those needs, injecting concrete classes and wiring in plain Java is usually clearer, easier to test, and easier to maintain than a maze of indirection layers.
