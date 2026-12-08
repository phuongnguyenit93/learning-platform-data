# Overly Broad Interfaces, Splitting Contracts, and Avoiding Implementation Leaks

In the **Dependency Contracts** chapter of the **Dependency Injection** module, the design question does not stop at "have we created an interface yet?" More importantly: **what is the interface promising, who actually needs that promise, and does it force business code to understand the underlying technical mechanism?**

**Dependency Injection (DI)** lets an object receive collaborators from outside, separating code that **uses** dependencies from code that **creates and wires** them. **Inversion of Control (IoC)** describes shifting wiring coordination outside the consuming code. However, neither DI nor a DI container guarantees well-designed dependency contracts: an overly broad interface or one that leaks infrastructure details still forces consumers to depend on things they do not need.

This lesson focuses on crafting **right-sized contracts** for consumers. We will analyze an overly broad interface, split it by **role**, design method signatures that do not leak JDBC/HTTP, and practice **constructor injection**, the **composition root**, and **pure Java testing**, while examining scope and lifecycle consequences before using a DI container.

After this lesson, you will be able to:

- Identify an overly broad interface by its number of responsibilities, consumers, reasons to change, and methods a consumer never calls.
- Apply the **Interface Segregation Principle (ISP)** to design contracts around consumer needs rather than mechanically splitting every method into its own interface.
- Distinguish a **port** (the contract a use case needs) from an **adapter** (implementations using JDBC, HTTP, files, email, etc.) and keep technical details out of business signatures.
- Create, swap, and test adapters via constructor injection and wire them at the composition root using pure Java.
- Recognize when to keep a larger interface, handle multiple operations in one transaction, or use factories/providers and dedicated lifecycle management.

## 1. An Interface Can Be "Syntactically Valid" Yet Have the Wrong Boundary

Suppose a car rental application has a **confirm booking** use case. To confirm, the program needs to check vehicle availability, save the booking, and send a notification. Initially, the team creates a single interface for all rental-related functions:

```java
import java.io.OutputStream;
import java.sql.Connection;
import java.time.LocalDate;

interface RentalPlatform {
    boolean isVehicleAvailable(String vehicleId,
                               LocalDate from, LocalDate untilExclusive);
    void saveBooking(String bookingId, String vehicleId);
    void cancelBooking(String bookingId);
    void chargeCard(String bookingId, String paymentToken);
    void exportBookings(OutputStream target);
    Connection openConnection();
}
```

A `BookingService` that only uses `isVehicleAvailable` and `saveBooking` still has to declare a dependency on `RentalPlatform`. Consequences:

1. **Unnecessary dependencies:** Business code is coupled to cancellation, payment, report exporting, and JDBC connection features it does not need.
2. **Hard-to-write test doubles:** An adapter that only supports vehicle availability checks must still implement unrelated methods, typically via `throw new UnsupportedOperationException()`.
3. **Widespread ripple effects:** Changing payment data types or JDBC access may force implementations of the same interface to recompile, even though the booking consumer does not use them.
4. **Leaked technical details:** `Connection` and `OutputStream` speak in terms of JDBC and I/O mechanisms rather than business needs. A consumer merely confirming a booking should not have visibility into or management over connections.
5. **Unclear lifecycles:** A class implementing a "do-everything" interface can accidentally mix long-lived dependencies with short-lived connections, streams, or transactions.

In particular, `openConnection()` lets the consumer manipulate JDBC directly. Even though `RentalPlatform` is an interface, the use case still must understand transactions, connections, and JDBC resources; thus the interface failed to establish a meaningful abstraction boundary.

An overly broad interface is commonly called a **fat interface** or **god interface**. You cannot judge solely by method count: the core issue is **whether the group of behaviors serves a single cohesive responsibility and the same group of consumers**.

## 2. The ISP Principle: Contracts Driven by Consumer Needs

The **Interface Segregation Principle (ISP)** is commonly stated as: *clients should not be forced to depend on methods they do not use*. Here, "client" refers to the **code consuming the interface**, such as an application service, task processor, export job, or contract-implementing class.

For the car rental booking use case, we can split it into:

```java
import java.time.LocalDate;

interface VehicleAvailability {
    boolean isAvailable(String vehicleId,
                        LocalDate from, LocalDate untilExclusive);
}

interface BookingWriter {
    void save(Booking booking);
}

interface BookingNotifier {
    void confirmed(Booking booking);
}
```

Now each interface describes **one capability the use case needs**:

| Contract | What does the consumer need? | How might it be implemented? |
| --- | --- | --- |
| `VehicleAvailability` | Answer whether a vehicle is available in the booking date range | In-memory data, database, fleet management API |
| `BookingWriter` | Save a booking per application rules | JDBC/JPA repository, storage service, fake adapter in tests |
| `BookingNotifier` | Emit a booking confirmation signal | Console, email, message broker, event recorder in tests |

**Worth noting:** This is not one interface per implementation class; a single contract can have multiple adapters. Nor does it require one interface per method. Split only when there are **distinct responsibility boundaries or consumer groups**.

### How Does ISP Relate to DIP and DI?

| Concept | Design decision |
| --- | --- |
| **ISP** | Consumers should see a contract sized appropriately to the behaviors they actually use. |
| **Dependency Inversion Principle (DIP)** | High-level business code depends on suitable abstractions instead of directly on JDBC/email details. |
| **DI** | Objects receive collaborators via constructors or other dependency-providing mechanisms, rather than creating them. |
| **IoC** | Selecting and wiring components is coordinated outside the consumer, such as at the composition root. |

ISP **shapes** interfaces, DIP **directs** dependencies in source code, and DI **supplies** dependencies; they complement one another without being synonymous. A system with DI and many interfaces can still violate ISP if every consumer is handed a massive contract.

## 3. Split by Role, Not Mechanically by Method

A practical analysis workflow is to **work backward from consumers to contracts**:

1. List concrete consumers, such as `BookingService`, `CancellationService`, and `BookingReportJob`.
2. For each consumer, write down the **behaviors it truly needs**, along with expected semantics and failure cases.
3. Group behaviors typically needed **together for the same responsibility** into one contract.
4. Check which parts can vary independently: availability checking, data persistence, and notification sending.
5. Let the composition root select adapters and wire them into consumers via constructors.

Example from the consumer perspective:

| Consumer | Behaviors needed | Suitable contracts |
| --- | --- | --- |
| `BookingService` | Check vehicle, write booking, send confirmation | `VehicleAvailability`, `BookingWriter`, `BookingNotifier` |
| `CancellationService` | Find booking and cancel according to rules | Either `BookingReader` and `BookingCanceller`, or a `BookingRepository` fitting both behaviors |
| `BookingReportJob` | Query aggregated data for reporting | `BookingReportQuery` |
| JDBC adapter class | Build SQL queries, manage connections/transactions within assigned scope | Internal adapter detail; do not make consumers call JDBC APIs |

You do not need to create separate `BookingReader` and `BookingWriter` interfaces just because one reads and the other writes. If a use case always needs to read and write **within the same transaction** and they form a cohesive responsibility, a two-method `BookingRepository` can be clearer. Conversely, do not force multiple consumers to share one interface merely because they touch the same database table.

**Contract structure should reflect stable behaviors consumers need**, not an accidental list of features offered by a tool or package names.

### Signs a Contract Needs Splitting

- Multiple adapters must throw `UnsupportedOperationException` on methods outside their responsibility.
- A use case's test double has to implement many methods that are never called.
- A change related only to reporting, payments, or external integrations impacts the booking consumer.
- A class receives full gateway privileges even though in business terms it should only read or only write.
- A contract mixes business behavior, runtime configuration, resource access rights, and data transport mechanisms.

However, **do not split automatically** whenever an interface has multiple methods. A `Map` or a transactional contract can legitimately contain several cohesive operations. Base your choice on reasons to change, cohesion, and real consumer needs.

## 4. Do Not Let Infrastructure Types Cross Business Boundaries

Method signatures form the public contract between consumer and dependency. Return types, parameter types, exceptions, behavior, and data consistency are all parts of the contract.

The following contract still forces the use case to know JDBC:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;

interface JdbcBookingLookup {
    ResultSet executeSearch(Connection connection, String sql)
            throws SQLException;
}
```

Here the consumer must know how to write SQL, iterate a `ResultSet`, handle `SQLException`, keep `Connection` open, and close resources. The interface merely renames where JDBC is called; it **does not isolate implementation details**.

Instead, express the capability in the consumer's language:

```java
interface BookingReader {
    java.util.Optional<Booking> findById(String bookingId);
}
```

The adapter can use `PreparedStatement`, `ResultSet`, or HTTP internally, convert data into a domain/application type like `Booking`, and return `Optional.empty()` when not found. The consumer sees only **the meaning of the operation**, not the tool.

### Signature Design Rules

| Aspect | Prone to leaking implementation | Consumer-oriented contract |
| --- | --- | --- |
| Inputs | `String sql`, `Connection connection`, table names | `bookingId`, `Booking`, date range to check |
| Outputs | `ResultSet`, `HttpResponse`, vendor JSON | `Booking`, `Optional<Booking>`, business-meaningful result types |
| Errors | `SQLException` or specific HTTP codes passing through every layer | Application exceptions with clear semantics; preserve technical details in logs/`cause` |
| Resources | Consumer must hold and close adapter connections/streams | Adapter or appropriate lifecycle manager owns and closes resources |
| Configuration | Consumer fetches URLs, credentials, or pools directly | Configuration and adapters are selected at the composition root |

Keeping details outside the boundary does not mean **erasing all error information**. For instance, "booking not found" differs from "database unavailable." The adapter should express that distinction according to the application's contract, preserve `cause` for diagnostics when wrapping exceptions, and not turn every storage failure into `Optional.empty()`. Furthermore, details such as transactions, deadlines, or idempotency must be designed as **behavioral commitments**, even when signatures do not mention JDBC.

**Avoid fake abstractions:** Renaming `ResultSet` to `MyResultSet` or wrapping a raw `HttpResponse` in `BookingResponse` while still forcing the consumer to inspect vendor status codes/headers does not establish a real boundary. Start by asking "what outcome does the use case want to know?"

## 5. Pure Java Example: Narrow Contracts and Composition Root

The following example uses Java 11 or later, requiring only the JDK. It demonstrates a `BookingService` depending on three **small ports**. In-memory and console adapters are wired from `main`; tests create fakes via lambdas.

Save to `NarrowContractsDemo.java`:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class NarrowContractsDemo {
    // Business model unaware of JDBC, HTTP, or console.
    static final class Booking {
        final String id;
        final String vehicleId;
        final LocalDate from;
        final LocalDate untilExclusive;

        Booking(String id, String vehicleId,
                LocalDate from, LocalDate untilExclusive) {
            if (id == null || id.isBlank()
                    || vehicleId == null || vehicleId.isBlank()) {
                throw new IllegalArgumentException("Invalid booking identity");
            }
            this.from = Objects.requireNonNull(from, "from");
            this.untilExclusive =
                    Objects.requireNonNull(untilExclusive, "untilExclusive");
            if (!untilExclusive.isAfter(from)) {
                throw new IllegalArgumentException("Booking range is empty");
            }
            this.id = id;
            this.vehicleId = vehicleId;
        }
    }

    @FunctionalInterface
    interface VehicleAvailability {
        boolean isAvailable(String vehicleId,
                            LocalDate from, LocalDate untilExclusive);
    }

    @FunctionalInterface
    interface BookingWriter {
        void save(Booking booking);
    }

    @FunctionalInterface
    interface BookingNotifier {
        void confirmed(Booking booking);
    }

    static final class VehicleUnavailableException
            extends RuntimeException {
        VehicleUnavailableException(String vehicleId) {
            super("Vehicle unavailable: " + vehicleId);
        }
    }

    // Consumer depends only on the behaviors it needs.
    static final class BookingService {
        private final VehicleAvailability availability;
        private final BookingWriter writer;
        private final BookingNotifier notifier;

        BookingService(VehicleAvailability availability,
                       BookingWriter writer, BookingNotifier notifier) {
            this.availability =
                    Objects.requireNonNull(availability, "availability");
            this.writer = Objects.requireNonNull(writer, "writer");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        void book(Booking booking) {
            Objects.requireNonNull(booking, "booking");
            boolean available = availability.isAvailable(
                    booking.vehicleId, booking.from, booking.untilExclusive);
            if (!available) {
                throw new VehicleUnavailableException(booking.vehicleId);
            }
            writer.save(booking);
            notifier.confirmed(booking);
        }
    }

    // Illustrative adapter, implementing only the booking write behavior.
    static final class InMemoryBookingWriter implements BookingWriter {
        final List<Booking> saved = new ArrayList<>();

        @Override
        public void save(Booking booking) {
            saved.add(booking);
        }
    }

    public static void main(String[] args) {
        // Composition root: chooses and creates dependencies.
        VehicleAvailability availability =
                (vehicleId, from, until) -> true;
        InMemoryBookingWriter realWriter = new InMemoryBookingWriter();
        BookingNotifier consoleNotifier =
                booking -> System.out.println("Confirmed: " + booking.id);
        BookingService service = new BookingService(
                availability, realWriter, consoleNotifier);

        Booking booking = new Booking(
                "B-01", "CAR-12",
                LocalDate.of(2026, 12, 1), LocalDate.of(2026, 12, 4));
        service.book(booking);
        if (realWriter.saved.size() != 1
                || realWriter.saved.get(0) != booking) {
            throw new AssertionError("Booking was not stored");
        }

        // Test doubles only need to implement behaviors used by the consumer.
        List<Booking> stored = new ArrayList<>();
        List<Booking> notified = new ArrayList<>();
        BookingService testService = new BookingService(
                (vehicleId, from, until) -> true,
                stored::add,
                notified::add);
        testService.book(booking);
        if (stored.size() != 1 || notified.size() != 1
                || stored.get(0) != booking || notified.get(0) != booking) {
            throw new AssertionError("Successful flow was incorrect");
        }

        // Failure branch: when vehicle is unavailable, do not save or notify.
        BookingService unavailableService = new BookingService(
                (vehicleId, from, until) -> false,
                stored::add,
                notified::add);
        boolean rejected = false;
        try {
            unavailableService.book(booking);
        } catch (VehicleUnavailableException expected) {
            rejected = true;
        }
        if (!rejected || stored.size() != 1 || notified.size() != 1) {
            throw new AssertionError("Unavailable flow was incorrect");
        }
        System.out.println("Pure Java test: PASS");
    }
}
```

Run in the directory containing the file:

```bash
javac NarrowContractsDemo.java
java NarrowContractsDemo
```

Expected output:

```text
Confirmed: B-01
Pure Java test: PASS
```

**What to observe:** `BookingService` knows nothing about `InMemoryBookingWriter` or how notifications are sent; the constructor declares **three required dependencies** and stores them in `final` fields. `main` is the **composition root**, where concrete adapters are selected. Tests only need lambdas or method references satisfying each interface, not a giant mock supporting payments, report exports, and JDBC.

```mermaid
flowchart TD
    Root["main(): composition root"]
    S["BookingService: consumer"]
    A["VehicleAvailability: port"]
    W["BookingWriter: port"]
    N["BookingNotifier: port"]
    AV["Availability adapter"]
    IW["InMemoryBookingWriter"]
    CN["Console notifier"]
    Root -->|wires| S
    Root --> AV
    Root --> IW
    Root --> CN
    S -->|checks| A
    S -->|saves| W
    S -->|notifies| N
    AV -.->|implements| A
    IW -.->|implements| W
    CN -.->|implements| N
```

The diagram distinguishes **source-code dependency direction** (`BookingService` sees the ports) from **runtime selected objects** (`main` creates and passes adapters). Replacing `InMemoryBookingWriter` with `JdbcBookingWriter` requires no changes to `BookingService` as long as the new adapter honors the `BookingWriter` contract.

The example is intentionally simple: `VehicleAvailability` returns `true` to focus on contract shape; the in-memory list is not safe for concurrent writes. In a real product, checking and saving bookings must be designed consistently when multiple requests pick the same vehicle simultaneously.

## 6. Beyond Signatures: Contracts Must State Semantics

A small yet **vague** interface can still cause bugs. For instance:

```java
interface BookingWriter {
    void save(Booking booking);
}
```

Consumer and adapter must agree on the following points:

- **Input conditions:** Is `booking` valid? If `id` already exists, should it overwrite, reject, or behave idempotently?
- **Meaning of success:** Does `save` merely write to a buffer or guarantee committed storage per the promise? Is a transaction needed?
- **Possible errors:** Do business data errors differ from transient infrastructure errors? Which exceptions may cross the boundary?
- **Concurrency:** How are two competing `save` calls for the same vehicle handled? Availability checked via `isAvailable` before `save` could change between steps.
- **Lifecycle:** Can the adapter be shared across threads or requests? Who creates and closes resources it owns?

**You cannot solve race conditions merely by splitting interfaces.** In the example, the window between `isAvailable` and `save` could allow two requests to see the vehicle as available and both save a booking. If the business rule is "never double-book," the contract may need to evolve into **an operation guaranteeing atomicity**:

```java
interface BookingCommitter {
    // Application contract: completes booking if still available,
    // or returns a rejection result with clear semantics.
    BookingAttempt tryBook(Booking booking);
}
```

Here `BookingAttempt` is a business result type that must be clearly defined (success, unavailable, booking already exists, etc.). The adapter executes the atomic operation using a transaction, lock, or appropriate consistency mechanism. This demonstrates that **contract boundaries must reflect business invariants**, not merely split or merge methods.

Similarly, having `BookingService` call `writer.save` and then `notifier.confirmed` does not make those two tasks a distributed transaction. If saving succeeds while notifying fails, a separate policy is needed: retries, outbox, or handling pending-notification state. Do not hide distributed failure modes by lumping every adapter into an "all-in-one" object.

## 7. Do Not Overuse Interfaces and Abstractions

Splitting contracts is meant to **reduce unnecessary dependencies**, not to maximize file counts. Consider these cases:

| Scenario | Reasonable choice |
| --- | --- |
| A stable algorithm with one implementation, no I/O boundary, and no clear substitution need | You can inject the **concrete class** via constructor; DI does not require an interface. |
| A consumer needs to read and write the same entity within one consistent transaction | One cohesive repository contract may be better than two ports that lose transactional guarantees. |
| Two consumers call similar methods but have different access policies | Consider two distinct role interfaces to express needed permissions rather than handing out full gateway privileges. |
| Splitting every method into its own interface even though they are always used together | Consider grouping methods sharing one responsibility and the same consumer group. |
| Adapter returns a domain object that actually just wraps the vendor's raw JSON | Redesign the return type with application semantics; renaming a data type is not enough. |
| Dozens of interfaces merely forwarding the same signature | Check whether the abstraction creates a useful boundary, isolates change, or aids real testing. |

A sign of a good abstraction is: **you can write a replacement adapter without opening the consumer's source code to inspect hidden assumptions**. An interface does not need to be "reusable everywhere"; it can be a very specific contract for a single use case. Conversely, do not create abstractions solely on the distant speculation that "anything might change someday."

## 8. Scope, Lifecycle, and DI Containers

Contracts define **which behaviors a consumer needs**; scope and lifecycle define **which instances are provided, how long they live, and who owns resources**. These are related but distinct decisions.

| Component | Potentially suitable lifecycle choice | What to verify |
| --- | --- | --- |
| Stateless `BookingService` | Can be reused if all dependencies are suitable | Avoid storing booking-specific data in fields of a shared service. |
| In-memory adapter using `ArrayList` | Only for single-threaded demos/tests, or requires synchronization if shared | `final` on the reference does not make `ArrayList` thread-safe. |
| JDBC adapter using a connection pool | Can hold the pool reference long-term | Connections are borrowed/returned per operation or transaction; never share one `Connection` arbitrarily across threads. |
| Adapter holding session or request context | Typically scoped to operation/request | Avoid injecting short-lived instances into a singleton and reusing them past expiration. |
| Factory/provider for short-lived resources | Can inject the factory into the consumer | The factory must clearly declare whether it returns a fresh or reused instance and who closes resources. |

In pure Java, the composition root can create adapters and pass them through constructors. As an application grows to many components, a DI container automates creating, choosing, and supplying instances based on scope configuration; it **does not automatically determine** proper ISP boundaries, does not make unsafe adapters thread-safe, and does not eliminate the need to close resources properly.

For adapters needing `close()`, **ownership** must be agreed upon: whoever creates and manages the adapter's lifecycle usually handles closing, while `BookingService` merely uses the port. If an adapter opens a connection per operation, the adapter must close that connection within the appropriate operation scope; the consumer should not receive a `Connection` just to close it on the adapter's behalf.

## 9. Process for Refactoring an Overly Broad Interface

When encountering an interface used by many classes, refactor in a controlled way:

1. **List consumers and the methods actually called.** Do not guess from the interface name. Build a consumer × behavior matrix to spot distinct responsibility groups.
2. **Define ports in the application's language.** Names and parameters should express behaviors the consumer needs, along with error rules and transaction semantics.
3. **Move infrastructure types inside adapters.** Translate `ResultSet`, `SQLException`, `HttpResponse`, or vendor formats into appropriate domain/application results.
4. **Update consumer constructors.** Accept only the required ports. Create concrete adapters at the composition root, never `new Jdbc...` inside business logic.
5. **Test each behavior with simple fakes.** Verify success, not found, infrastructure failures, and business edge cases per contract.
6. **Review atomicity and lifecycle.** Ensure splitting interfaces did not break transactions, synchronization, or resource-closing policies.
7. **Remove old dependency paths once all callers have migrated.** Do not keep a "god gateway" around allowing classes to continue relying on the bloated API.

When changing a contract published to multiple components, consider backward compatibility and migration strategy. **Do not delete methods still used by other consumers** until those consumers have been migrated. Within this lesson's scope, pure Java wiring and tests help you observe refactoring impact before moving to annotations or containers.

## 10. Practice Exercises and Self-Check

### Exercise 1 — Spot Redundant Contracts

Given `CustomerGateway` with methods `findCustomer`, `saveCustomer`, `sendMarketingEmail`, `generateInvoicePdf`, and `openConnection`. A `CustomerLookupService` only needs to look up customer information.

Identify the unnecessary forced dependencies. Propose a port providing only lookup capability; clearly distinguish "not found" from "backend failed." Explain why returning `ResultSet` is a poor design for that port.

### Exercise 2 — Swap Adapters Without Changing the Consumer

Starting from `NarrowContractsDemo.java`:

1. Create `RejectAllAvailability` returning `false` and pass it into `BookingService` at the composition root.
2. Run the vehicle-unavailable case. Verify neither save nor notification is called.
3. Create `RecordingNotifier` that stores a list of confirmed `Booking`s; replace `ConsoleBookingNotifier`. Verify no edits to `BookingService` are needed.

### Exercise 3 — Re-examine Transactions

Suppose multiple customers can attempt to book the same vehicle for the same date range. Even with separate `VehicleAvailability` and `BookingWriter` ports, explain how two requests could both be accepted. Design a port like `BookingCommitter.tryBook(...)` with an atomic guarantee; write a table of possible outcomes. Avoid exposing `Connection` or framework transaction names in business-facing signatures.

### Exercise 4 — Weigh When Not to Split

A use case needs `loadCart`, `addLine`, and `removeLine` within a consistent unit of work. Compare designing three single-method interfaces against one cohesive `CartRepository` contract. Decide based on **transaction boundaries and actual consumers**, not method count.

### Self-Check Questions

- What problem does ISP solve that using constructor injection alone does not?
- Does an interface returning `HttpResponse` or `ResultSet` already "hide infrastructure" from the use case? Why or why not?
- If two small separate ports prevent a business invariant from being guaranteed atomically, what must change in the **contract semantics**?
- Why does `private final BookingWriter writer` not guarantee the underlying adapter is immutable or thread-safe?
- When does a DI container help, and why must ports, adapters, scopes, and lifecycles still be designed beforehand?

A well-designed dependency contract lets the consumer state **what behavior it needs**, lets the adapter decide **which technology fulfills it**, and lets the composition root decide **which implementation to wire into the application**. When interfaces are right-sized, leak no infrastructure details, and uphold business commitments, constructor injection and pure Java testing become clear; scaling up to a DI container later mainly changes the wiring mechanism, not the purpose of the contracts.
