# Strongly Typed Factories for Specific Business Needs

In **Dependency Injection (DI)**, constructor injection allows a class to receive its required collaborators from the outside. However, sometimes a business class needs to **create a new object while handling a request**, when the information needed to create that object only becomes available at that moment. For example, `BookingService` must issue a receipt for a newly completed booking. The user may request text or HTML format, and the issuance timestamp is determined only when creating the receipt.

If `BookingService` writes `new TextBookingReceipt(...)`, `new HtmlBookingReceipt(...)`, and a `switch` branch for each format itself, it begins knowing object-creation details that should be separated from orchestration logic. A **strongly typed factory tailored to a specific business need** expresses the exact requirement: *create a receipt for this booking, in this format*. The factory receives the per-creation business parameters, uses the configuration dependencies already injected into it, and returns an object adhering to a predefined contract.

This lesson belongs to the **Factory and Provider** chapter of **Dependency Injection and Inversion of Control (IoC)**. We focus on designing specialized factories, wiring factories at the composition root, when on-demand creation is needed, the lifecycle of created objects, and how to test in plain Java. A DI container can automatically generate and inject factories, yet the design principles can still be practiced fully without a framework.

## 1. The Problem: Object-Creation Needs Appear After the Service Is Initialized

Suppose the program creates a `BookingService` at startup. At this time, neither the specific booking nor the receipt format requested by the user is known:

```text
Startup:
  composition root creates BookingService

Request A:
  booking = BK-001, format = TEXT
  -> needs a TEXT receipt for BK-001

Request B:
  booking = BK-002, format = HTML
  -> needs an HTML receipt for BK-002
```

Two kinds of data must be distinguished:

| Information type | Example | When available | Appropriate place |
| --- | --- | --- | --- |
| Stable dependency/configuration | `Clock` used to determine issuance time | At application wiring | Injected into the **factory** via constructor |
| Operation-specific data | `Booking` and `ReceiptFormat` of the current request | When the service handles a request | Passed into the **factory method** |
| Resulting object | New receipt for a specific booking | After calling the factory | Returned via the `BookingReceipt` contract |

If `BookingService` were forced to accept a pre-made receipt instance in its constructor, that instance could not accurately represent all subsequent bookings. If the service created every variant itself, the service would become coupled to concrete implementations. A factory solves both problems by **injecting the capability to create**, and then **invoking creation once concrete data is available**.

## 2. What Is a "Strongly Typed" Factory?

A factory contract expressed in business terminology can be written as:

```java
interface BookingReceiptFactory {
    BookingReceipt createFor(Booking booking, ReceiptFormat format);
}
```

Here:

- **`BookingReceiptFactory`** states *what is created*: a booking receipt.
- **`createFor(...)`** states *the action*: create a receipt for a booking.
- **`Booking` and `ReceiptFormat`** are strongly typed parameters; the caller does not pass a class name string or an arbitrary object array.
- **`BookingReceipt`** is the result type that business code uses directly, not `Object` requiring a cast.

A factory does not have to name its methods `create`; you can use `createFor`, `openFor`, or `forBooking` when that makes the contract clearer. What matters is that the signature explains **the specific business need**, the input data, and the output type.

Compare two designs:

```java
// Generic API: caller must remember keys, parameter order, and cast type.
Object create(String type, Object... arguments);

// Business-oriented API: input/output types are checked by the compiler.
BookingReceipt createFor(Booking booking, ReceiptFormat format);
```

With the first API, typos like `"htlm"`, passing parameters in the wrong order, or casting the result to the wrong type often surface only at runtime. With the second API, method names and data types help the IDE/compiler catch many mistakes while writing code. The factory still needs to validate **business-invalid** values such as `null` or empty bookings, because Java's type system does not enforce all invariants automatically.

> **A typed factory does not always mean creating an interface.** You can inject a concrete factory class directly when multiple implementations or fakes are unnecessary. The interface in this lesson establishes a clear boundary between the service and receipt-creation rules, while also illustrating how to swap the factory in unit tests.

## 3. Distinguishing Specialized Factory, Provider, and Service Locator

These mechanisms all "give an object to the caller", yet they describe the need differently:

| Mechanism | Typical form | When useful | What to watch out for |
| --- | --- | --- | --- |
| **Specialized factory** | `BookingReceipt createFor(Booking, ReceiptFormat)` | Creating objects from **runtime business data** | Contract must be specific, with clear creation and lifecycle rules |
| **Provider/Supplier** | `Supplier<BookingReceipt>` with `get()` | Fetching an object on demand when no input parameters are needed from caller | Does not directly express the booking/format of that creation; needs extra context or a wrapper if data must be passed |
| **Direct constructor injection** | `BookingService(BookingRepository repository)` | Service needs a collaborator stable across its lifetime | Unsuitable if each request needs a new object carrying different data |
| **General Service Locator** | `registry.get(BookingRepository.class)` | Dynamic lookup in certain specialized infrastructure | If used in business logic, dependencies are hidden from the constructor |
| **Local `new` call** | `new Booking(id, amount)` | Creating simple data objects belonging to the method's responsibility | No factory needed if there are no creation rules worth separating or significant variants |

`Supplier<T>` has only `get()`, so it fits when creation **needs no additional input at the call site**. You can use `Function<Booking, BookingReceipt>` when a factory truly takes one parameter and has simple logic. However, for requirements with multiple business parameters and a meaningful operation name, **a specialized factory interface usually expresses intent better** than a generic function.

A provider does not guarantee returning a new instance on each call; it may return the same instance, an object from the current scope, or a new object depending on contract and configuration. Likewise, a factory does not inherently always create new objects: if the caller needs a fresh instance, **that semantics must be explicitly stated**. This lesson's example intentionally creates a new receipt per issuance.

## 4. Dependency Graph and Where Creation Decisions Live

```mermaid
flowchart TD
    Root["Composition root: main()"] --> Clock["Clock.systemUTC()"]
    Clock --> Factory["DefaultBookingReceiptFactory(clock)"]
    Factory --> Service["BookingService(factory)"]
    Service --> Request["issueReceipt(booking, format)"]
    Request --> Create["factory.createFor(booking, format)"]
    Create --> Text["TextBookingReceipt"]
    Create --> Html["HtmlBookingReceipt"]
```

At **startup time**, the composition root creates `Clock` and the factory, then injects the factory into the service. At **business processing time**, the service passes the booking and requested format to the factory; the factory picks the receipt class and creates an instance for that call.

Distinguish two decision levels:

1. **The composition root chooses the factory implementation** and the stable dependencies the factory needs. For example: `new DefaultBookingReceiptFactory(clock)`.
2. **The factory chooses how to create the business object based on request data**, such as `TEXT` or `HTML`. That creation rule belongs to the factory's role; it does not need to live in the service.

Therefore, placing a `switch (format)` inside the factory **does not violate the principle of choosing implementations at the composition root**. The composition root chooses **who fulfills the receipt-creation role**; the factory resolves **output variants according to the business request**. If the format were actually a fixed application-wide setting, choosing one fixed renderer at startup and injecting it directly could be simpler.

At the source-code level:

```mermaid
flowchart LR
    Service["BookingService"] --> Contract["BookingReceiptFactory (interface)"]
    Contract --> Result["BookingReceipt (interface)"]
    Impl["DefaultBookingReceiptFactory"] -. "implements" .-> Contract
    Text["TextBookingReceipt"] -. "implements" .-> Result
    Html["HtmlBookingReceipt"] -. "implements" .-> Result
```

The service knows **the creation contract** and **the result contract**, not how text/HTML is rendered or which concrete result class is used. A factory can be replaced with a fake when testing the service.

## 5. Plain Java Example: A Factory Creating Receipts by Format

We implement two receipt types. Each receipt holds booking data and issuance time; it is **a new value object created for each request**. The factory uses an injected `Clock` to determine the timestamp, allowing a fixed clock to be used in tests.

Create `TypedReceiptFactoryDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

enum ReceiptFormat {
    TEXT,
    HTML
}

final class Booking {
    private final String id;
    private final int amount;

    Booking(String id, int amount) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be >= 0");
        }
        this.id = id;
        this.amount = amount;
    }

    String id() {
        return id;
    }

    int amount() {
        return amount;
    }
}

interface BookingReceipt {
    String bookingId();
    ReceiptFormat format();
    Instant issuedAt();
    String render();
}

interface BookingReceiptFactory {
    BookingReceipt createFor(Booking booking, ReceiptFormat format);
}

final class TextBookingReceipt implements BookingReceipt {
    private final Booking booking;
    private final Instant issuedAt;

    TextBookingReceipt(Booking booking, Instant issuedAt) {
        this.booking = Objects.requireNonNull(booking, "booking");
        this.issuedAt = Objects.requireNonNull(issuedAt, "issuedAt");
    }

    @Override
    public String bookingId() {
        return booking.id();
    }

    @Override
    public ReceiptFormat format() {
        return ReceiptFormat.TEXT;
    }

    @Override
    public Instant issuedAt() {
        return issuedAt;
    }

    @Override
    public String render() {
        return "TEXT BOOKING " + booking.id()
            + " amount=" + booking.amount()
            + " issuedAt=" + issuedAt;
    }
}

final class HtmlBookingReceipt implements BookingReceipt {
    private final Booking booking;
    private final Instant issuedAt;

    HtmlBookingReceipt(Booking booking, Instant issuedAt) {
        this.booking = Objects.requireNonNull(booking, "booking");
        this.issuedAt = Objects.requireNonNull(issuedAt, "issuedAt");
    }

    @Override
    public String bookingId() {
        return booking.id();
    }

    @Override
    public ReceiptFormat format() {
        return ReceiptFormat.HTML;
    }

    @Override
    public Instant issuedAt() {
        return issuedAt;
    }

    @Override
    public String render() {
        // Booking.id() only accepts letters, digits, and hyphens,
        // so the ID in this example cannot inject HTML tags.
        return "<article><h1>Booking " + booking.id()
            + "</h1><p>Amount: " + booking.amount()
            + "</p><time>" + issuedAt
            + "</time></article>";
    }
}

final class DefaultBookingReceiptFactory implements BookingReceiptFactory {
    private final Clock clock;

    DefaultBookingReceiptFactory(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    @Override
    public BookingReceipt createFor(Booking booking, ReceiptFormat format) {
        Objects.requireNonNull(booking, "booking");
        Objects.requireNonNull(format, "format");

        Instant issuedAt = clock.instant();
        switch (format) {
            case TEXT:
                return new TextBookingReceipt(booking, issuedAt);
            case HTML:
                return new HtmlBookingReceipt(booking, issuedAt);
            default:
                throw new IllegalArgumentException("Unsupported format: " + format);
        }
    }
}

final class BookingService {
    private final BookingReceiptFactory receiptFactory;

    BookingService(BookingReceiptFactory receiptFactory) {
        this.receiptFactory =
            Objects.requireNonNull(receiptFactory, "receiptFactory");
    }

    BookingReceipt issueReceipt(Booking booking, ReceiptFormat format) {
        return receiptFactory.createFor(booking, format);
    }
}

public class TypedReceiptFactoryDemo {
    public static void main(String[] args) {
        // Composition root: wire stable dependencies.
        Clock clock = Clock.systemUTC();
        BookingReceiptFactory factory = new DefaultBookingReceiptFactory(clock);
        BookingService service = new BookingService(factory);

        // Per-creation data is only available during business processing.
        Booking booking = new Booking("BK-101", 350);
        BookingReceipt text =
            service.issueReceipt(booking, ReceiptFormat.TEXT);
        BookingReceipt html =
            service.issueReceipt(booking, ReceiptFormat.HTML);

        System.out.println(text.render());
        System.out.println(html.render());
    }
}
```

Run with JDK 8 or later:

```bash
javac TypedReceiptFactoryDemo.java
java TypedReceiptFactoryDemo
```

Output looks like (the issuance timestamp varies by run):

```text
TEXT BOOKING BK-101 amount=350 issuedAt=2026-11-18T02:00:00Z
<article><h1>Booking BK-101</h1><p>Amount: 350</p><time>2026-11-18T02:00:00Z</time></article>
```

The two timestamps in the sample output are illustrative; in the program they are retrieved separately via `clock.instant()` for each factory call, so they may differ slightly. All booking data and formats remain consistent per receipt.

Notice the separation of responsibilities:

| Component | Responsibility | What it does not need to know |
| --- | --- | --- |
| `BookingService` | Requests creating a receipt for a booking in the chosen format | How `TextBookingReceipt` or `HtmlBookingReceipt` is constructed |
| `BookingReceiptFactory` | Strongly typed receipt creation contract | How the composition root builds the concrete factory |
| `DefaultBookingReceiptFactory` | Picks the receipt variant and instantiates it when data arrives | Request handling flow or driving UI |
| `BookingReceipt` | Contract of the resulting object | Which component created it |
| `TypedReceiptFactoryDemo.main` | Selects factory implementation, configures clock, wires service | Receipt content rendering rules |

The factory takes `Clock` (a stable dependency) in its constructor and receives `Booking` and `ReceiptFormat` (dynamic data) in `createFor(...)`. Separating these two kinds of inputs is why the factory design is easier to test and understand than a generic creation method taking everything via `Object...`.

### Why Choose an Enum?

`ReceiptFormat` is an enum so callers can pick only from defined formats. With arbitrary strings, every call site must agree on spelling (`"text"` vs `"html"`) and how unknown values are handled. An enum lets the compiler catch many type mismatches, though **it does not automatically update every branch when a new format is added**: if `PDF` is added, you must extend creation accordingly or reject it explicitly. In the example, the `default` branch catches unhandled formats instead of silently returning wrong output.

The HTML in the example is assembled from an ID validated against a whitelist; when rendering HTML from arbitrary user input, you must **escape content according to context** or use an appropriate template engine. That is a requirement of HTML rendering, independent of factory principles.

## 6. Testing Factory and Service in Plain Java

Having a dedicated factory creates **two test boundaries**:

1. Testing `BookingService` only needs to verify that the service calls the `BookingReceiptFactory` contract properly with the requested data.
2. Testing `DefaultBookingReceiptFactory` needs to verify that the right format is chosen, new objects are created on demand, and the issuance timestamp comes from the injected `Clock`.

Create `TypedReceiptFactoryTest.java` in the same directory as the demo file:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class TypedReceiptFactoryTest {
    static final class RecordingFactory implements BookingReceiptFactory {
        int calls;
        Booking receivedBooking;
        ReceiptFormat receivedFormat;
        private final BookingReceipt result;

        RecordingFactory(BookingReceipt result) {
            this.result = result;
        }

        @Override
        public BookingReceipt createFor(Booking booking, ReceiptFormat format) {
            calls++;
            receivedBooking = booking;
            receivedFormat = format;
            return result;
        }
    }

    public static void main(String[] args) {
        Booking booking = new Booking("BK-TEST", 250);
        Instant fixedInstant = Instant.parse("2026-01-01T00:00:00Z");
        Clock fixedClock = Clock.fixed(fixedInstant, ZoneOffset.UTC);

        // Test service: fake factory records parameters.
        BookingReceipt sentinel = new TextBookingReceipt(
            booking, Instant.EPOCH);
        RecordingFactory fake = new RecordingFactory(sentinel);
        BookingService service = new BookingService(fake);
        BookingReceipt returned =
            service.issueReceipt(booking, ReceiptFormat.HTML);

        check(returned == sentinel, "Service must return factory result");
        check(fake.calls == 1, "Factory must be called once");
        check(fake.receivedBooking == booking, "Wrong booking passed to factory");
        check(fake.receivedFormat == ReceiptFormat.HTML,
            "Wrong format passed to factory");

        // Test real factory: result has right type and timestamp.
        BookingReceiptFactory realFactory =
            new DefaultBookingReceiptFactory(fixedClock);
        BookingReceipt text =
            realFactory.createFor(booking, ReceiptFormat.TEXT);
        BookingReceipt html =
            realFactory.createFor(booking, ReceiptFormat.HTML);
        BookingReceipt anotherText =
            realFactory.createFor(booking, ReceiptFormat.TEXT);

        check(text instanceof TextBookingReceipt, "Wrong TEXT implementation");
        check(html instanceof HtmlBookingReceipt, "Wrong HTML implementation");
        check(text != anotherText, "Each issuance needs a new instance");
        check("BK-TEST".equals(text.bookingId()), "Wrong bookingId");
        check(text.format() == ReceiptFormat.TEXT, "Wrong TEXT format");
        check(html.format() == ReceiptFormat.HTML, "Wrong HTML format");
        check(text.issuedAt().equals(fixedInstant), "Wrong TEXT timestamp");
        check(html.issuedAt().equals(fixedInstant), "Wrong HTML timestamp");
        check(text.render().contains("amount=250"), "Wrong TEXT content");
        check(html.render().contains("Amount: 250"), "Wrong HTML content");

        // Invalid values are rejected right at the boundary.
        boolean rejectedNullFormat = false;
        try {
            realFactory.createFor(booking, null);
        } catch (NullPointerException expected) {
            rejectedNullFormat = true;
        }
        check(rejectedNullFormat, "Must reject null format");

        System.out.println("TypedReceiptFactoryTest PASSED");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac TypedReceiptFactoryDemo.java TypedReceiptFactoryTest.java
java TypedReceiptFactoryTest
```

Expected output:

```text
TypedReceiptFactoryTest PASSED
```

In the service test, the fake factory returns a prepared sentinel object. The service does not need to know it is a `TextBookingReceipt`; the test only proves the service **delegates creation exactly once** with the corresponding booking and format. In the real factory test, `Clock.fixed(...)` confirms a stable timestamp and that both result types are created properly.

Note: `text != anotherText` proves the **fresh-creation semantics** of the current implementation. If business rules required reusing an immutable object, the factory contract could allow caching; in that case you should document it in the API and adjust the test, rather than assuming every factory must call `new`.

## 7. When to Use a Factory and When to Keep the Design Simple?

Not every `new` statement calls for a factory. Consider **why** a separate creation mechanism is needed:

| Situation | Usually reasonable choice | Reason |
| --- | --- | --- |
| Service creates a simple DTO/value object from parameters | `new Booking(...)` inside the method | Creation clearly belongs to the method's responsibility and has no variants worth separating |
| A service needs a stable repository throughout its lifetime | Inject `BookingRepository` directly | No factory needed to recreate the same collaborator |
| Each request needs a new result from business input with multiple creation paths | Inject `BookingReceiptFactory` | Service knows the need; factory handles creation rules |
| Each time needs an instance of the same kind, with no request input | `Supplier<T>` or an appropriate provider | The `get()` contract provides enough information |
| Need to pick among shared strategies without creating new objects | Inject strategies or a strongly typed router | A factory creating new objects may add unnecessary complexity |
| An external resource must be opened per request and then closed | Specialized factory with clear ownership contract | Must manage cleanup, exceptions, and resource scope |

If `BookingService` could simply call `ReceiptRenderer.render(booking, format)` directly and there is no separate receipt object with a lifecycle or identity to model, a renderer design may be simpler than a factory. **A factory is a tool for modeling object creation**, not a default solution for every business branch.

One sign a factory adds value is when creation needs to combine **dynamic parameters**, **stable dependencies**, **object-type selection rules**, and **initialization invariants**. If a factory merely wraps a single `return new SimpleObject(x);` without creating a useful design boundary, you can skip that extra layer.

## 8. Scope, Lifecycle, and Ownership of the Factory and Its Products

A factory and the objects it creates **do not inherently share the same scope**.

```mermaid
flowchart TB
    subgraph App["Application scope"]
        Clock["Clock"]
        Factory["DefaultBookingReceiptFactory"]
        Service["BookingService"]
        Clock --> Factory
        Factory --> Service
    end
    subgraph Req1["Request A"]
        Booking1["Booking BK-001"]
        Receipt1["TextBookingReceipt A"]
    end
    subgraph Req2["Request B"]
        Booking2["Booking BK-002"]
        Receipt2["HtmlBookingReceipt B"]
    end
    Booking1 -->|"createFor"| Factory
    Factory --> Receipt1
    Booking2 -->|"createFor"| Factory
    Factory --> Receipt2
```

In the example:

- **The factory** holds only `Clock` and does not store a request's `Booking` or `ReceiptFormat` in mutable fields. With an appropriate clock implementation and thread-safe creation, the factory can be shared across the application.
- **`BookingReceipt`** is created fresh per call. Its fields are `final`, and `Booking` in the example is also immutable data; callers can hold or return the receipt without sharing in-flight creation state across requests.
- **The composition root** owns the decision to create the factory and inject it into the service. Callers receive the receipt and decide how to use, store, or discard it per business needs.

Do not write:

```java
// Illustrative anti-pattern: shared factory stores request data in a field.
final class UnsafeReceiptFactory {
    private Booking currentBooking;

    void setBooking(Booking booking) {
        currentBooking = booking;
    }

    // If two requests interleave, currentBooking can be overwritten.
}
```

Placing request-specific data in `createFor(booking, format)` parameters avoids depending on call order (`setBooking(...)` then `create(...)`) and avoids unnecessary shared state.

If a factory **opens connections, creates streams, or returns `AutoCloseable` objects**, you must define clearly who closes them:

```java
// Pseudocode: classes in this snippet are not defined.
try (ExportSession session = exportSessionFactory.openFor(bookingId)) {
    session.write(data);
} // Caller closes the session it borrowed/used.
```

In the pattern above, the factory may hold a shared connection pool owned by the composition root, while **the caller owns the lifetime of the specific session**. You should not let the service close the entire pool after each session. Nor should you assume a DI container will automatically call `close()` on every on-demand created object: cleanup rules for singletons, request-scoped, prototype/transient, and manually created objects can differ.

## 9. Improving API Clarity When Creation Requirements Are Complex

If a factory starts taking many parameters of the same type, it is easy to pass them in the wrong order:

```java
// Hard to read if tenantId, bookingId, and localeCode are all String:
createFor(String tenantId, String bookingId,
          String localeCode, ReceiptFormat format);
```

In that case, you can group **the parameters of a creation request** into a named object with invariant checks:

```java
// API design illustration, not part of the runnable program in section 5.
interface BookingReceiptFactory {
    BookingReceipt createFor(ReceiptRequest request);
}

final class ReceiptRequest {
    private final Booking booking;
    private final ReceiptFormat format;

    ReceiptRequest(Booking booking, ReceiptFormat format) {
        this.booking = java.util.Objects.requireNonNull(booking);
        this.format = java.util.Objects.requireNonNull(format);
    }

    Booking booking() {
        return booking;
    }

    ReceiptFormat format() {
        return format;
    }
}
```

The core idea stays the same: `ReceiptRequest` **is strongly typed for the business domain**, and the factory returns `BookingReceipt`. A parameter object helps when there are many fields or shared validation is needed; there is no need to add a request class if the initial signature is already short and clear.

When the number of variants grows, the factory can use a mapping table `ReceiptFormat → ReceiptBuilder` or strategies injected at the composition root. Do this only when the variant count genuinely makes a `switch` hard to maintain; avoid building a miniature container with `String` keys and generic objects just to pick between two result types.

## 10. Common Anti-Patterns

### 10.1. Generic Factory Turning Into a Service Locator

```java
// Anti-pattern sketch:
Object get(String componentName, Object... parameters);
```

If every service depends on `GlobalFactory` to fetch repositories, gateways, clocks, and renderers by string key, constructor signatures no longer show what the service actually needs. At that point, the factory has become a **Service Locator** in disguise. Inject stable collaborators directly, and inject a specialized factory only when there is a genuine need for **dynamic object creation**.

### 10.2. Moving All Business Logic Into the Factory

The factory needs to know **how to construct a valid receipt**, not take it upon itself to confirm payments, update inventory, or send emails merely because it was asked to create a receipt. If one method executes an entire long business workflow, evaluate whether that responsibility belongs to an application service or domain service. Creation may validate invariants, but should avoid undisclosed side effects.

### 10.3. Factory Returning a Generic Type That Requires Casting

```java
// Type-unsafe API sketch:
HtmlBookingReceipt receipt =
    (HtmlBookingReceipt) genericFactory.create("html", booking);
```

Instead, the caller can receive `BookingReceipt` via `BookingReceiptFactory.createFor(...)` and use operations permitted by the contract. If the caller needs HTML-specific behavior, revisit the contract definition or split out a specialized API rather than casting after every call.

### 10.4. Treating the Factory as a Shortcut to Hold Request State in a Singleton

Do not store the `bookingId` of the most recent call in a mutable field of a shared factory. If the created object depends on the request, pass that data **directly when calling the creation method**. Store state in a factory only when that state has clearly designed scope, synchronization, and ownership.

### 10.5. Hiding Infrastructure Implementation Choices Inside a Business Factory

`BookingReceiptFactory` should not read `System.getenv("DATABASE_URL")` and instantiate repositories arbitrarily. Environment configuration belongs to the composition root or a dedicated infrastructure factory. The receipt factory only receives the collaborators and configuration supplied to it for building receipts; if data access is needed, that dependency contract must be declared explicitly.

### 10.6. Assuming Every `get()` or `create()` Call Yields a New Instance

A `Supplier<T>` may return a cached singleton. A factory may return a shared object if its contract allows. Clarify **identity, state, and lifecycle** before asserting instance counts or assuming thread safety.

## 11. Process for Designing a Factory for a Business Need

1. **Identify the creation scenario:** when does the service need a new object, and which data appears only then?
2. **Name it in business terms:** `BookingReceiptFactory`, `createFor(Booking, ReceiptFormat)` is clearer than `GeneralFactory.create(String, Object...)`.
3. **Choose input and output types:** use domain types, enums, or validated request objects; avoid returning `Object`.
4. **Separate dynamic data from stable dependencies:** request data goes into the creation method; clocks, policies, or adapters go into the factory constructor.
5. **Keep wiring decisions at the composition root:** pick the factory implementation and inject the factory via constructor into the service.
6. **Clarify creation semantics:** fresh creation or cacheable; who owns the object and who closes resources if any.
7. **Test service and factory separately:** service tests verify delegation; factory tests verify creation rules, bad parameters, identity, timestamps, and result types.
8. **Assess complexity:** if there is no significant dynamic creation need, direct constructor injection or a simple `new` may suffice.

## 12. Self-Practice Exercises

**Exercise 1 — Identify the factory need.** `ReportService` must export reports to CSV or JSON depending on each request's choice. Propose an interface like `ReportExportFactory`, an `ExportFormat` enum, and a `ReportExport` result type. Indicate which parameters belong to the factory's constructor and which belong to the creation method.

**Exercise 2 — Compare with a provider.** A `JobRunner` needs a fresh `JobContext` for each job, yet the context takes no parameters from the runner. Use `Supplier<JobContext>`, then explain when you would replace it with `JobContextFactory.createFor(JobId id)`.

**Exercise 3 — Eliminate the service locator.** A service contains `registry.get("receiptFactory")` followed by a cast. Replace it with a `BookingService(BookingReceiptFactory receiptFactory)` constructor and let the composition root instantiate the concrete implementation.

**Exercise 4 — Test dynamic data.** Extend `TypedReceiptFactoryTest` with two bookings `BK-1` and `BK-2`. Using the same `DefaultBookingReceiptFactory` instance, create two receipts and verify each receipt retains its own `bookingId`; no shared state field holds the last booking.

**Exercise 5 — Lifecycle rules.** An `ExportSessionFactory` is shared, yet each `ExportSession` opens a new stream. Determine where `close()` is called for the stream, whether the factory may close the stream right upon returning the session, and who is responsible for closing shared resources when the application stops.

**Exercise 6 — Is a factory really needed?** An immutable `DiscountCalculator` is reused across all requests and requires no input at creation time. Evaluate the practical benefit of injecting `DiscountCalculatorFactory` versus injecting `DiscountCalculator` directly. *Hint:* prefer the simpler approach when there is no need to create fresh instances or select variants at runtime.

A strongly typed factory proves its worth when a business need requires **creating an object at the right time**, with **specific inputs**, **type-checked outputs**, and **clear lifecycle semantics**. Constructor injection and the composition root still decide how the factory is supplied to the service; the factory takes care of building dynamic objects when the service needs them. That is how to apply DI/IoC while keeping dependencies readable, replaceable, and easy to test in plain Java before adopting a DI container.
