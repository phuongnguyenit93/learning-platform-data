# No Need to Inject Every Value, Data Object, or Local Creation

**Dependency Injection (DI)** does not mean every `new` statement is wrong, every parameter must come from a container, or every data class needs an interface and a factory. DI's purpose is to **separate using collaborators from deciding how to instantiate and assemble them** when that separation delivers practical benefits: swappable implementations, testability, configuration management, or lifecycle control.

In a booking application, `BookingService` likely needs `BookingRepository` injected to persist data, `ReceiptSender` to send notices, and `Clock` to control time. However, a per-request `BookingRequest`, a `Money` computed from pricing, a newly created `Booking`, or a temporary `StringBuilder` inside a method **does not need to be injected**. Those values are typically passed per call or created locally near where they are used.

This lesson belongs to the **Design Tradeoffs** chapter of **Dependency Injection and Inversion of Control (IoC)**. We will build criteria to distinguish *behavioral/infrastructure dependencies* from *data values*, examine when `new` is the right choice, when factories/providers make sense, practice constructor injection and a composition root in plain Java, and weigh the cost of over-applying DI before adopting a DI container.

## 1. DI is a dependency-management tool, not a ban on `new`

Compare two situations:

```java
// An infrastructure collaborator created directly by the service:
BookingRepository repository = new JdbcBookingRepository(/* DB config */);

// A new business value computed from incoming data:
Money total = Money.ofCents(unitPriceCents).multiply(nights);
```

In the first case, if repository instantiation sits **inside `BookingService`**, the service becomes coupled to storage technology details, configuration, and resource initialization. Moving that decision to the **composition root** and passing `BookingRepository` via the constructor usually clarifies architectural boundaries.

In the second case, `Money` is a **value** computed from the current operation's inputs. Creating it right where the calculation happens is far more sensible than asking the composition root to pre-build a `Money` for every request. Data objects may be created thousands of times with different values; instantiation itself is not necessarily a swappable dependency.

The criterion is not "is `new` used or not," but rather:

- Is the created object a **collaborator with behavior and policy**, or a **value for the current operation**?
- Does creation depend on **environment, resources, scope, strategy, or non-deterministic sources** that the caller should control?
- Does extracting creation make **tests and contracts clearer**, or merely insert an extra middle layer?
- Who owns the object, and when must resources be released?

**IoC does not require inverting instantiation of every object in the program.** It is most valuable at boundaries where implementation choices and lifecycles should belong to the assembler.

## 2. Classifying what is passed or created

| Category | Examples | Typically appropriate approach | Why |
| --- | --- | --- | --- |
| **Infrastructure collaborators** | `BookingRepository`, `PaymentGateway`, `EmailClient` | Inject via constructor | Implementation choices, config, side effects, or dedicated lifecycles |
| **Behavioral/policy collaborators** | `TaxPolicy`, `DiscountPolicy`, `FraudChecker` | Inject when policy swapping or behavior testing is needed | Service depends on an independently variable rule |
| **Runtime non-deterministic sources** | `Clock`, `IdGenerator`, random source | Inject when results must be controlled or simulated | Avoids random time/IDs making tests flaky |
| **Per-request data** | `bookingId`, `BookingRequest`, `actorId` | Method parameters | Values vary per request; do not belong in singleton state |
| **Value/domain objects** | `Money`, `Booking`, `DateRange` | Create locally or via domain constructor/factory method | Carries per-operation data and invariants; needs no container |
| **Purely technical temporaries** | `StringBuilder`, local `ArrayList` | Create locally | Cheap; no replaceable infrastructure policy |
| **Stable configuration** | Timeouts, business limits, paths | Parse at boundary and inject into components that need them | Separates deployment config from per-request inputs |
| **Complex dynamic objects** | Resource-backed export sessions, format-based renderers | Typed factory/provider when genuinely needed | Must pick variants, coordinate setup, or manage ownership |

These are **selection guidelines**, not rigid laws. An already-constructed `Money` might be passed from a caller instead of created in the service. A `TaxPolicy` might be a simple pure function called directly if swapping is unneeded. Evaluate **context and responsibility**, rather than turning class names into the sole rule.

## 3. Two easily confused questions: "depends on" vs. "needs injection"

Every method **depends on data types, the standard library, or arithmetic** in a broad sense. Yet not every dependency of that kind is a **container-supplied dependency**.

```java
final class BookingService {
    private final BookingRepository repository;

    BookingService(BookingRepository repository) {
        this.repository = repository;
    }

    void create(BookingRequest request) {
        Money amount = Money.ofCents(request.unitPriceCents());
        // ...
    }
}
```

`BookingService` has three distinct relationships:

1. **Receives collaborator** `BookingRepository` via constructor for ongoing use.
2. **Receives input** `BookingRequest` via method call on each request.
3. **Creates value** `Money` locally from that input.

Moving all of them into the constructor distorts lifecycles: the service is created once, while requests and amounts change on every call. A constructor with dozens of parameters is not automatically good DI; what matters is that parameters reflect **what is genuinely required to initialize that object**.

```mermaid
flowchart TD
    Root["Composition root"] --> Repo["BookingRepository"]
    Root --> Sender["ReceiptSender"]
    Root --> Clock["Clock"]
    Repo --> Service["BookingService(repository, sender, clock)"]
    Sender --> Service
    Clock --> Service
    Request["Per-call BookingRequest"] --> Call["service.create(request)"]
    Service --> Call
    Call --> Money["Locally created Money"]
    Call --> Booking["Locally created Booking"]
    Booking --> Repo
```

The diagram separates the **wiring path of stable collaborators** from the **data flow through a business operation**. `Money` and `Booking` remain meaningful domain types without needing construction at the composition root.

## 4. Anti-pattern: "inject everything"

The following design turns per-request data into dependencies of a long-lived service:

```java
// Anti-pattern illustration, not a runnable class in the example below.
final class OverInjectedBookingService {
    private final BookingRepository repository;
    private final BookingRequest request;
    private final Money total;
    private final Booking draftBooking;

    OverInjectedBookingService(
            BookingRepository repository,
            BookingRequest request,
            Money total,
            Booking draftBooking) {
        this.repository = repository;
        this.request = request;
        this.total = total;
        this.draftBooking = draftBooking;
    }
}
```

Why is this problematic?

- The service becomes **bound to one specific request** at construction time. Reusing the instance for another request risks stale or wrong data.
- Callers must pre-create both `Money` and `Booking`, even though those values belong to booking creation logic.
- The constructor accepts values **derivable from one another**; passing booking A's `request` with booking B's `total` allows inconsistent states.
- The composition root gets dragged into business logic instead of merely wiring collaborators.
- Unit tests grow verbose, assembling extra objects just to test a simple behavior.

The fix is not deleting all constructors. Keep constructors for **required collaborators**, while inputs and derived values belong to **business methods or appropriate domain objects**.

## 5. Plain Java example: inject where appropriate, instantiate locally where appropriate

Let us build a simple booking application:

- `BookingService` accepts `BookingRepository`, `ReceiptSender`, and `Clock` via constructor.
- `BookingRequest` is input data for **each invocation**.
- `Money` is an immutable value object computing totals with overflow-checked multiplication.
- `Booking` is created locally from the request, total price, and timestamp.
- The composition root in `main` creates only **shared collaborators**.

Create `SelectiveDiDemo.java` in a dedicated directory for the example:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class BookingRequest {
    private final String bookingId;
    private final long nightlyPriceCents;
    private final int nights;

    BookingRequest(String bookingId, long nightlyPriceCents, int nights) {
        if (bookingId == null || !bookingId.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("bookingId khong hop le");
        }
        if (nightlyPriceCents < 0) {
            throw new IllegalArgumentException("Gia khong duoc am");
        }
        if (nights <= 0) {
            throw new IllegalArgumentException("nights phai duong");
        }
        this.bookingId = bookingId;
        this.nightlyPriceCents = nightlyPriceCents;
        this.nights = nights;
    }

    String bookingId() {
        return bookingId;
    }

    long nightlyPriceCents() {
        return nightlyPriceCents;
    }

    int nights() {
        return nights;
    }
}

final class Money {
    private final long cents;

    private Money(long cents) {
        if (cents < 0) {
            throw new IllegalArgumentException("Money phai >= 0");
        }
        this.cents = cents;
    }

    static Money ofCents(long cents) {
        return new Money(cents);
    }

    Money multiply(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity phai duong");
        }
        // Fail explicitly if total cannot be represented as a long.
        return new Money(Math.multiplyExact(cents, quantity));
    }

    long cents() {
        return cents;
    }
}

final class Booking {
    private final String id;
    private final Money total;
    private final Instant createdAt;

    Booking(String id, Money total, Instant createdAt) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("id khong hop le");
        }
        this.id = id;
        this.total = Objects.requireNonNull(total, "total");
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    String id() {
        return id;
    }

    Money total() {
        return total;
    }

    Instant createdAt() {
        return createdAt;
    }
}

interface BookingRepository {
    void save(Booking booking);
    Booking findById(String bookingId);
}

final class InMemoryBookingRepository implements BookingRepository {
    // Sequential example; not thread-safe by default.
    private final Map<String, Booking> data = new HashMap<>();

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        if (data.putIfAbsent(booking.id(), booking) != null) {
            throw new IllegalStateException("Booking ID da ton tai");
        }
    }

    @Override
    public Booking findById(String bookingId) {
        return data.get(bookingId);
    }
}

interface ReceiptSender {
    void send(Booking booking);
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(Booking booking) {
        System.out.println("RECEIPT " + booking.id()
            + " totalCents=" + booking.total().cents());
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final ReceiptSender sender;
    private final Clock clock;

    BookingService(BookingRepository repository,
                   ReceiptSender sender, Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.sender = Objects.requireNonNull(sender, "sender");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Booking create(BookingRequest request) {
        Objects.requireNonNull(request, "request");

        // Values for this invocation: no injection needed.
        Money nightlyPrice = Money.ofCents(request.nightlyPriceCents());
        Money total = nightlyPrice.multiply(request.nights());
        Booking booking = new Booking(
            request.bookingId(), total, clock.instant());

        // Behavioral/infrastructure collaborators: already injected.
        repository.save(booking);
        sender.send(booking);
        return booking;
    }
}

public class SelectiveDiDemo {
    public static void main(String[] args) {
        // Composition root: assemble stable dependencies once.
        InMemoryBookingRepository repository =
            new InMemoryBookingRepository();
        ReceiptSender sender = new ConsoleReceiptSender();
        Clock clock = Clock.systemUTC();
        BookingService service = new BookingService(repository, sender, clock);

        // Request data: passed via method, never injected into singleton.
        BookingRequest request = new BookingRequest("BK-101", 75000, 2);
        Booking booking = service.create(request);

        System.out.println("CREATED " + booking.id()
            + " totalCents=" + booking.total().cents());
        System.out.println("SAVED "
            + (repository.findById(booking.id()) == booking));
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac SelectiveDiDemo.java
java SelectiveDiDemo
```

Output:

```text
RECEIPT BK-101 totalCents=150000
CREATED BK-101 totalCents=150000
SAVED true
```

In this example, **the same `BookingService`** can handle another booking on the next call without re-initialization. `BookingRequest`, `Money`, and `Booking` carry per-operation data. Conversely, `BookingRepository` and `ReceiptSender` mark external side effects and are supplied from outside; `Clock` is also injected so time can be controlled in tests.

### Key boundary choices to note

| Detail in code | How it is handled | Reason |
| --- | --- | --- |
| `new InMemoryBookingRepository()` | In `main` | Select implementation at composition root |
| `new ConsoleReceiptSender()` | In `main` | Select agent with side effects |
| `Clock.systemUTC()` | In `main` | Decouple real time source from business logic |
| `new BookingRequest(...)` | At caller of `create` | Input specific to one request |
| `Money.ofCents(...).multiply(...)` | Inside `create` | Local value computation with no external side effects |
| `new Booking(...)` | Inside `create` | Domain object built from current data |
| `repository.save(...)` and `sender.send(...)` | Inside service via interfaces | Interact with injected collaborators |

An object created locally does not necessarily vanish when the method returns. `Booking` is returned to the caller and stored in the repository; its actual lifetime depends on retained references. What matters is distinguishing **who owns creation** and **what purpose the object serves**, not merely where `new` appears.

## 6. Testing: locally created values remain testable

The claim "everything must be injected to be testable" is inaccurate. We can test `Money.multiply` and `Booking` outcomes directly. Only collaborators with side effects or non-determinism require fakes or controlled configuration.

Create `SelectiveDiDemoTest.java` in the same directory as the main file:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class SelectiveDiDemoTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;
        int saveCount;

        @Override
        public void save(Booking booking) {
            saved = booking;
            saveCount++;
        }

        @Override
        public Booking findById(String id) {
            return saved != null && saved.id().equals(id) ? saved : null;
        }
    }

    static final class RecordingSender implements ReceiptSender {
        Booking sent;
        int sendCount;

        @Override
        public void send(Booking booking) {
            sent = booking;
            sendCount++;
        }
    }

    static final class Fixture {
        final RecordingRepository repository = new RecordingRepository();
        final RecordingSender sender = new RecordingSender();
        final Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"), ZoneOffset.UTC);
        final BookingService service =
            new BookingService(repository, sender, clock);
    }

    public static void main(String[] args) {
        testLocalValueCreationWithInjectedCollaborators();
        testSameServiceHandlesDifferentRequests();
        testInvalidInputHasNoSideEffect();
        testOverflowFailsBeforeSaving();
        testRepositoryFailurePreventsSending();
        System.out.println("SelectiveDiDemoTest PASSED");
    }

    static void testLocalValueCreationWithInjectedCollaborators() {
        Fixture f = new Fixture();
        Booking result = f.service.create(
            new BookingRequest("BK-TEST", 12000, 3));

        check(result.total().cents() == 36000, "Sai tong tien");
        check(result.createdAt().equals(f.clock.instant()),
            "Khong su dung clock da inject");
        check(f.repository.saved == result, "Khong luu dung booking");
        check(f.repository.saveCount == 1, "Phai save mot lan");
        check(f.sender.sent == result, "Khong gui dung booking");
        check(f.sender.sendCount == 1, "Phai gui mot lan");
    }

    static void testSameServiceHandlesDifferentRequests() {
        Fixture f = new Fixture();
        Booking first = f.service.create(
            new BookingRequest("BK-A", 500, 2));
        Booking second = f.service.create(
            new BookingRequest("BK-B", 800, 3));

        check(first != second, "Hai request can hai Booking rieng");
        check(first.total() != second.total(),
            "Moi request co value object tong tien rieng");
        check(first.total().cents() == 1000, "Tong booking A sai");
        check(second.total().cents() == 2400, "Tong booking B sai");
        check(f.repository.saveCount == 2, "Phai save hai lan");
        check(f.sender.sendCount == 2, "Phai gui hai lan");
    }

    static void testInvalidInputHasNoSideEffect() {
        Fixture f = new Fixture();
        boolean rejected = false;
        try {
            // BookingRequest protects its own data invariants.
            f.service.create(new BookingRequest("BK-BAD", -1, 2));
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Gia am phai bi tu choi");
        check(f.repository.saveCount == 0, "Khong luu gia tri sai");
        check(f.sender.sendCount == 0, "Khong gui khi du lieu sai");
    }

    static void testOverflowFailsBeforeSaving() {
        Fixture f = new Fixture();
        boolean rejected = false;
        try {
            f.service.create(
                new BookingRequest("BK-BIG", Long.MAX_VALUE, 2));
        } catch (ArithmeticException expected) {
            rejected = true;
        }
        check(rejected, "Phep nhan tran so phai bao loi");
        check(f.repository.saveCount == 0, "Khong luu khi tinh toan loi");
        check(f.sender.sendCount == 0, "Khong gui khi tinh toan loi");
    }

    static void testRepositoryFailurePreventsSending() {
        BookingRepository failing = new BookingRepository() {
            @Override
            public void save(Booking booking) {
                throw new IllegalStateException("storage failed");
            }

            @Override
            public Booking findById(String id) {
                return null;
            }
        };
        RecordingSender sender = new RecordingSender();
        BookingService service = new BookingService(failing, sender,
            Clock.fixed(Instant.EPOCH, ZoneOffset.UTC));

        boolean failed = false;
        try {
            service.create(new BookingRequest("BK-FAIL", 100, 2));
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed, "Loi repository phai duoc truyen len");
        check(sender.sendCount == 0,
            "Khong gui receipt khi save khong thanh cong");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac SelectiveDiDemo.java SelectiveDiDemoTest.java
java SelectiveDiDemoTest
```

Expected output:

```text
SelectiveDiDemoTest PASSED
```

The tests verify `Money` and `Booking` values produced by real production code **without mocking constructors or injecting a `MoneyFactory`**. Fakes are reserved for the two side-effecting collaborators; `Clock.fixed` supplies deterministic time. Each `Fixture` creates fresh instances so call counts or data from one test never leak into another.

The tests also expose a business limitation: `repository.save` can succeed while `sender.send` fails, leaving the booking persisted without sending a receipt. If notification delivery must be guaranteed, you need transactions/outbox, retries, or an appropriate error policy. **DI does not automatically provide atomicity** across multiple side effects.

## 7. Why inject `Clock` while creating or passing `Instant` locally?

Compare:

```java
// Hard to control in tests if called directly everywhere.
Instant createdAt = Instant.now();

// Uses a time source provided from outside.
Instant createdAt = clock.instant();
```

`Clock` is a **source of variation**: in production it reads system time; in tests it can be fixed. `Instant` is a **resulting value** at a specific moment. Therefore, injecting the time source creates a useful test seam, whereas a booking's `Instant` is usually computed locally or passed as operation data.

The same rule applies to:

| Sources/behaviors worth considering for injection | Resulting values that rarely need injection |
| --- | --- |
| `Clock` | Computed `Instant`, `LocalDate` |
| `IdGenerator` | Generated `String bookingId` or `UUID` |
| `ExchangeRateProvider` | Rate resolved for a calculation |
| Test-controlled `RandomGenerator` | Drawn random value |
| `CustomerRepository` | Loaded or input `Customer` |

Not every application needs an abstraction for randomness or IDs. If randomness does not affect assertions and causes no unpredictable side effects, adding an interface may yield zero value. Inject when the source or policy **genuinely must be controlled**.

## 8. When is `new` inside a service reasonable?

Local creation is usually sound if the object:

- Is a **data/value object** carrying a calculation's or request's values.
- Has a constructor/static factory with **clear invariants** and is not an external closable resource.
- Does not depend on environment or infrastructure implementation choices.
- Causes no side effects that tests need to replace.
- Has clear ownership, usually scoped to the running operation or intentionally returned/stored.

For example:

```java
Money subtotal = Money.ofCents(unitPriceCents).multiply(nights);
Booking booking = new Booking(bookingId, subtotal, clock.instant());

StringBuilder message = new StringBuilder();
message.append("Booking ").append(booking.id());
```

There is no compelling reason to inject a `StringBuilderFactory` just to allocate a buffer inside a simple method. Nor should every `Money` be injected into the service at startup: monetary totals depend on each request.

However, `new` becomes problematic when it hides a **swappable decision or resource management**:

```java
// Hard-to-replace design if buried inside a service:
PaymentGateway gateway = new RealPaymentGateway(apiKey);
gateway.charge(amount);
```

Here, `RealPaymentGateway` talks externally, needs configuration, handles errors, and may own resources. Injecting `PaymentGateway` via constructor is usually much better.

## 9. When is a factory or provider warranted?

A **factory** is useful when objects must be created **from runtime-only data** alongside complex rules, multiple variants, or special lifecycles. For instance, each request needs a fresh format-specific export session that must be closed:

```java
// API sketch; the following types are not in the Section 5 demo.
interface ExportSessionFactory {
    ExportSession open(ExportFormat format, String bookingId);
}

// Service uses the injected factory:
try (ExportSession session = factory.open(format, bookingId)) {
    session.write(content);
}
```

The factory has a clear business name, accepts dynamic inputs in `open`, and can hold a client/pool provided by the composition root. `ExportSession` is created per operation, and the caller is responsible for closing it per contract.

By contrast, when you need a fresh `Money` for a cent amount, `Money.ofCents(cents)` **is already the value object's factory method** and usually suffices. Creating a `MoneyFactory` interface and injecting it does not automatically improve the design.

A `Supplier<T>` or provider can fit when callers need to fetch a dependency at usage time **without dynamic arguments**, or when scoped/lazy instantiation must be managed. Yet `get()` does not guarantee returning a fresh instance every time—that depends on contract and configuration. **A provider also does not make an object thread-safe.**

| What is needed? | Typically simplest option |
| --- | --- |
| Build a value object from available data | Constructor/`static of(...)` |
| Use a stable collaborator | Direct constructor injection |
| Create dynamic multi-variant objects from input | Explicitly typed factory |
| Fetch a scoped object at call time | Properly configured provider/supplier |
| Pick adapters per environment at startup | Composition root |

If you add a factory solely because you "do not want to see `new`," ask whether the factory hides a **rule that truly needs separating**. If not, it may simply move instantiation into another file and force readers through extra layers.

## 10. Over-engineering: the cost of injecting everything

Designing too many abstractions produces real consequences:

| Cost | Symptom | Consequence |
| --- | --- | --- |
| **Extra middle layers** | `MoneyFactory`, `MoneyFactoryImpl` simply calling `new Money(...)` | Code reading scatters; data flow harder to follow |
| **Bloated constructors** | Service takes request values, temp formatters, and derivable objects | Complex initialization invariants, mixed lifetimes |
| **Mock-heavy tests** | Mocking pure calculations instead of checking real outputs | Tests assert call mechanics and break easily on refactoring |
| **Oversized container config** | Beans/bindings for every DTO and pure helper | Higher bootstrap cost and wiring error risk |
| **Unclear boundaries** | An interface for every class with no swappable role | Hard to see meaningful differences between abstraction and impl |
| **Scope bugs** | Request-scoped object injected into a singleton | Risk of stale data or cross-request leaks |

**Abstractions carry costs**, even when compilers or frameworks support them. The cost is not just runtime speed, but code readability, edit count per change, and configuration error surface.

A practical test is comparing two common changes:

1. If swapping the in-memory repository for JDBC forces changes to `BookingService` logic, DI for the repository clearly pays off.
2. If renaming a `Money` field or changing pure multiplication forces editing the composition root, **too many local details may have leaked outward**.

The goal is **placing boundaries where meaningful variation is expected**, not maximizing interface count.

## 11. Not injecting everything does not mean writing "hard-to-test" code

Separate three testing needs:

**Testing pure calculations:** Call `Money.ofCents(12000).multiply(3)` and assert `36000`. No fake `Money` or container needed.

**Testing collaborator coordination:** Inject `RecordingRepository` and `RecordingSender` to verify the service saves and sends the right booking. No real DB writes or network calls needed.

**Testing wiring and real adapters:** Write dedicated tests for the composition root/container (selecting the right implementations) and integration tests for repositories/gateways against test resources. Fake-based unit tests do not prove JDBC or SMTP works.

Thus, **good testability** comes from choosing the right boundaries around side effects and non-determinism, not mocking every object. For immutable value objects, asserting real results is usually more trustworthy than mocking, avoiding accidentally testing only mock setup.

## 12. Scope and ownership: local objects are not always harmless

Local `new` is great for value objects, yet be careful if the created object is a **resource** or holds shared state:

```java
// Conceptual pattern: call-owned resource must have cleanup.
try (java.io.InputStream input = openInputStream()) {
    // Process stream within this scope.
}
```

In this snippet, `openInputStream()` is an undefined illustrative helper. If the method **creates and owns the stream**, closing it in `try-with-resources` is appropriate. If the stream is **borrowed from the caller** and the API expects the caller to close it, the method must not close it unilaterally. **Ownership** must be stated in the contract; it cannot be inferred solely from whether constructor injection is used.

Similarly:

- `new ArrayList<>()` inside a method is usually local state for one operation.
- `new HashMap<>()` inside a shared repository can become application-wide state requiring concurrency review.
- `new Thread(...)` or `new ExecutorService(...)` per request can be expensive and leak without a shutdown policy; shared executors usually belong to a root owner.
- `new Connection(...)` or opening sockets inside business logic is not a "local value"; it is lifecycle-managed infrastructure requiring explicit control.

Base the decision on **state, sharing, creation cost, and ownership**, not simply where `new` appears.

## 13. Stable configuration differs from per-request data

An intermediate case is configuration values like `maxNights`, `timeout`, or fee thresholds. You do not need an interface for every config value, yet you should **read and validate config at the application boundary** and pass it to the components that need it.

```java
// Illustrates stable configuration for a policy.
final class BookingLimitPolicy {
    private final int maxNights;

    BookingLimitPolicy(int maxNights) {
        if (maxNights <= 0) {
            throw new IllegalArgumentException("maxNights phai duong");
        }
        this.maxNights = maxNights;
    }

    void validate(int nights) {
        if (nights > maxNights) {
            throw new IllegalArgumentException("Qua so dem cho phep");
        }
    }
}
```

If `BookingService` uses `BookingLimitPolicy` across multiple methods and the policy must vary independently, injecting the policy makes sense. If only one method needs `maxNights` with a simple check, passing a validated config value into the constructor may suffice. **Do not call `System.getenv("MAX_NIGHTS")` inside every business invocation** when configuration is fixed at startup.

By contrast, `BookingRequest.nights()` is per-request business data and must not be injected into a singleton at startup. Both are `int`, yet they differ in **source, meaning, and lifecycle**.

## 14. Comparing two design directions before deciding

A simple service operation can be written two ways:

**Option A — Create values inside the service:**

```java
Money total = Money.ofCents(request.unitPriceCents())
    .multiply(request.nights());
repository.save(new Booking(request.bookingId(), total, clock.instant()));
```

**Option B — Inject a factory for creating bookings:**

```java
Booking booking = bookingFactory.createFor(request);
repository.save(booking);
```

Option A is usually better when calculations and `Booking` invariants are straightforward, clear, and easy to test directly. Option B can be better if creation involves multiple strategies, schema versions, or specialized resources that must vary independently.

If choosing B, keep responsibilities clear: a factory may construct a valid booking, yet should not silently send emails or write to a database just because it was called to create an object—unless the contract explicitly defines those side effects. If the factory merely wraps Option A in one line with no other purpose, the extra layer is rarely worth it.

A useful code-review test: **"If we remove this interface/factory, what is actually lost?"** If the answer is only "there's no DI there anymore," reconsider, because that is neither a business benefit nor independent testability.

## 15. A selective DI workflow for a new feature

1. **Trace the execution path:** from request input to value objects, services, and infrastructure interactions.
2. **Classify objects:** collaborators, input data, derived values, resources, stable config, or dynamic factory-created objects.
3. **Mark variation points:** per-environment adapters, time/ID sources, policy strategies, side effects, scopes, or ownership.
4. **Inject only needed collaborators:** prefer constructors for required dependencies; build them at the composition root.
5. **Pass per-request data via methods:** never retain old request/tenant/actor data in singletons.
6. **Create value objects where natural:** constructors or domain static factories enforce invariants; do not build a DI binding per value.
7. **Evaluate factories/providers only for real dynamic needs:** specify type, arguments, fresh vs. reused, and who closes resources.
8. **Test by boundary:** test real calculations, fake side-effecting collaborators, and write wiring/integration tests separately when needed.
9. **Audit abstraction cost:** how many interfaces, factories, and configs exist merely to move a simple `new` elsewhere?
10. **Document tradeoffs:** why a collaborator is injected while a value object is created inline.

## 16. Self-study exercises

**Exercise 1 — Classifying dependencies.** Inside `PaymentService`, there are `PaymentGateway`, `Clock`, `Money`, `PaymentRequest`, a generated `UUID`, and a `StringBuilder` composing a message. Classify which should be considered for injection and which are inputs or local values. Explain using substitutability, testing, and lifecycle.

**Exercise 2 — Removing over-injection.** An `OrderService` accepts `OrderRepository`, `OrderDraft`, `OrderTotal`, and `OrderReceipt` in its constructor. Redesign it so the draft is an input, total/receipt are built from input during processing, and the repository is the injected collaborator.

**Exercise 3 — Is a factory necessary?** You have `Point.of(x, y)` and a `PointFactory.create(x, y)` that only calls `new Point(x, y)`. Analyze costs and benefits. Then add an assumption that creating a point requires reading an environment-specific coordinate system config: which boundary changes?

**Exercise 4 — Testing without mocking value objects.** Extend `SelectiveDiDemoTest` to test multiple `Money.multiply` cases using real calculations without adding `MoneyFactory` or faking `Money`. Test large inputs to verify `Math.multiplyExact` throws before the repository is called.

**Exercise 5 — Time and IDs.** Refactor a service calling `Instant.now()` and `UUID.randomUUID()` mid-method so timestamps and IDs can be tested deterministically. Consider injecting `Clock` and `IdGenerator`, while still creating or using the generated `Instant` and ID as **values**.

**Exercise 6 — Scope error.** A singleton service injects `BookingRequest` via its constructor and reuses it across requests. Explain why this dependency must not be wired at the composition root. Contrast this with injecting a shared `BookingRepository`.

**Exercise 7 — Local resources.** A method creates a fresh executor on every call to send emails and never shuts it down. Is this truly "harmless local creation"? Propose a shared `NotificationExecutor` or `ExecutorService` owned by the composition root, or an alternative design with clear lifecycles.

**Exercise 8 — Design debate.** A teammate wants an interface for every class "to make mocking easy." Pick one immutable value class, one pure service, and one network-calling gateway; define criteria for when abstraction or DI is warranted versus when real results should simply be tested directly.

**Key takeaway:** Apply DI selectively. **Inject collaborators with behavior, configuration, side effects, or controlled lifecycles**; **pass per-request data via method calls**; and **instantiate simple values or temporaries right where they are used**. Factories/providers should appear only for real dynamic creation or scope management needs. This keeps constructors and composition roots concise, cuts unnecessary abstractions, protects lifecycle boundaries, and enables reliable plain Java testing before adopting a DI container.
