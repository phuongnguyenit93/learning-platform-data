# Avoiding Mechanical Interfaces for Every Class

In the **Dependency Contracts** chapter of the **Dependency Injection (DI)** module, a common misconception is: "To apply DI properly, every class must have a matching interface." No such rule exists in Java or in DI. **DI is how an object receives its dependencies from outside; an interface is simply one tool for expressing a contract when there is a sound design reason.**

The goal of DI and **Inversion of Control (IoC)** is to separate **using dependencies** from **creating and wiring objects**. With **constructor injection** and a **composition root**, you can inject a concrete class for stable components while using interfaces at boundaries where implementations need to be swapped or infrastructure needs isolation. This choice directly affects code clarity, pure Java testing, and future scaling to a DI container.

After this lesson, you will be able to:

- Explain why every class does not need a matching interface.
- Distinguish a **behavioral contract** from Java's `interface` syntax.
- Decide when to use a concrete class, an interface, a factory, or a configuration value.
- Inject both concrete classes and interfaces via constructor in the same use case.
- Test business components and infrastructure adapters using pure Java.
- Assess the cost of premature abstraction and how to refine designs when real needs arise.

## 1. Interfaces Are a Design Choice, Not a Requirement of DI

Consider a car rental system with a simple price calculator:

```java
public final class RentalPriceCalculator {
    public long total(long dailyRate, int days) {
        if (dailyRate <= 0 || days <= 0) {
            throw new IllegalArgumentException("Invalid pricing input");
        }
        return Math.multiplyExact(dailyRate, days);
    }
}
```

If there is currently only one pricing algorithm, with no business reason or technical boundary requiring variants, we **can pass `RentalPriceCalculator` directly via constructor**:

```java
final class RentalQuoteService {
    private final RentalPriceCalculator calculator;

    RentalQuoteService(RentalPriceCalculator calculator) {
        this.calculator = java.util.Objects.requireNonNull(calculator);
    }

    long quote(long dailyRate, int days) {
        return calculator.total(dailyRate, days);
    }
}

// Composition root:
RentalQuoteService quoteService =
        new RentalQuoteService(new RentalPriceCalculator());
```

The final wiring snippet illustrates code placed in the application startup method. `RentalQuoteService` **does not instantiate** `RentalPriceCalculator` itself; it receives an instance from outside. Therefore, this is still **constructor injection**. Having a concrete class as the parameter type does not invalidate DI.

A mechanical design often generates an extra pair without a clear need:

```java
interface RentalPriceCalculatorInterface {
    long total(long dailyRate, int days);
}

final class RentalPriceCalculatorImpl implements RentalPriceCalculatorInterface {
    @Override
    public long total(long dailyRate, int days) {
        if (dailyRate <= 0 || days <= 0) {
            throw new IllegalArgumentException("Invalid pricing input");
        }
        return Math.multiplyExact(dailyRate, days);
    }
}
```

Here, the interface merely repeats the single method of the single class without describing a meaningful variant or boundary. An interface can be added later once a real need emerges. Having only one implementation **does not automatically prove an interface is redundant**; conversely, if an interface represents a contract with an external system or a stable public API, a single implementation can be completely justified. Evaluate the **role** of the abstraction, do not count classes.

## 2. Dependency Contracts Are Broader Than `interface` Syntax

A **dependency contract** describes what a consumer can expect from a collaborator: operations, input conditions, results, errors, side effects, and sometimes lifecycle or concurrency rules.

Java offers several ways to express parts of a contract:

| Representation | What does it support? | When is it appropriate? |
| --- | --- | --- |
| `interface` | Declares a behavioral type, allowing multiple implementing classes | I/O boundaries, swappable strategies, contracts shared across implementations |
| Concrete class | Provides both API and implementation | Stable components, pure behavior, or no need to swap |
| `abstract class` | Shares common state/behavior and extension points | Genuine need for a shared implementation base; not the default choice for DI |
| Immutable value object | Holds data and meaningful invariants | Validated configuration, money, date ranges, identifiers |
| Existing JDK functional interface | Concisely expresses a single function via lambda/method reference | Small callbacks when standard type semantics are clear, e.g. `Supplier<T>` |
| Factory or provider | Creates objects on demand with explicit lifecycles | Need a fresh instance per operation or runtime implementation selection |

**Having an interface does not guarantee a good contract.** For instance, `BookingRepository.save(...)` must specify what successful saving means, how failures are reported, and which guarantees are maintained. A class that merely logs and discards data does not count as a valid substitute adapter simply because it declares `implements BookingRepository` when the contract requires persistence.

Conversely, a concrete class like `RentalPriceCalculator` still has a contract: `dailyRate > 0`, `days > 0`, the total follows the specified formula, and multiplication overflow throws `ArithmeticException`. Contracts do not magically appear or vanish simply by switching between classes and interfaces.

## 3. Costs of the "One Class — One Interface" Formula

With patterns like `OrderService` / `OrderServiceImpl`, `CustomerManager` / `CustomerManagerImpl`, or `TaxCalculator` / `TaxCalculatorImpl` applied to every class, several costs accumulate:

1. **More navigation hops:** readers must open both the interface and its implementation to understand simple behavior, while the interface adds no useful information.
2. **Higher API change cost:** a small change forces simultaneous edits across multiple files, DI declarations, and unnecessary test doubles.
3. **Illusion of substitutability:** two classes sharing method signatures may differ in preconditions, errors, consistency, or side effects. Polymorphism is safe only when behavioral contracts are honored.
4. **Encourages overly broad abstractions:** interfaces defined before understanding consumer needs can turn into a "bag of methods" that is hard to implement properly.
5. **Misdirects tests:** when every class gets mocked, tests may end up verifying that mocks call each other rather than catching bugs in business calculations.

This is not an argument for eliminating interfaces altogether. Those costs are worth paying only when they buy **a clear boundary, independent changeability, or a contract with clear ownership**. Good design concentrates on areas genuinely prone to variation, rather than maximizing interface count.

## 4. When to Use Concrete Classes vs. Interfaces?

Start from the **consumer**: what behavior does it actually need, which details can vary, and who is responsible for supplying the object?

| Component in a car rental system | Usually sensible initial choice | Reason |
| --- | --- | --- |
| `RentalSettings` holding validated rates/limits | Immutable class, injected directly | Configuration data with no polymorphic behavior to swap |
| `RentalPriceCalculator` with one pure, stable formula | Concrete class, can be injected directly | Real algorithm can be tested directly without mocks |
| `Booking` holding data for one rental booking | Data class / value object | Data model, not a strategy |
| `BookingRepository` where use case persists bookings | Consumer-defined interface/port, if storage needs isolation | JDBC, in-memory, and other mechanisms can fulfill a shared contract |
| `PaymentGateway` calling a payment provider | Application-driven interface/port | Limits impact of external APIs, failures, and vendor technology |
| Standard, holiday, and corporate pricing rules coexisting | `PricingPolicy` as a strategy interface | Multiple business algorithms share one call site and contract |
| `Clock` for time-dependent operations | Inject built-in `java.time.Clock` | `Clock.fixed(...)` supports deterministic testing; no need to mechanically invent `IClock` |
| Opening a fresh connection/transaction per operation | Inject an appropriate factory, provider, or adapter | The core issue is **lifecycle**, not merely swapping classes |

In particular, **an interface can be worthwhile even with only one production adapter**: a persistence port separates application logic from JDBC, enables test fakes, and lets infrastructure teams change implementations independently. Having "at least two implementing classes" is only **one heuristic**, not a mandatory condition.

### A Short Decision Flow

```mermaid
flowchart TD
    Start["Consumer needs a dependency"] --> IO{"I/O boundary / external system<br/>needing technical detail hiding?"}
    IO -->|"Yes"| Port["Consider a port/interface<br/>from consumer's needs"]
    IO -->|"No"| Variants{"Genuine swappable behaviors<br/>or clear variation point?"}
    Variants -->|"Yes"| Strategy["Consider a shared contract<br/>for the strategies"]
    Variants -->|"No"| Concrete["Start with a concrete class<br/>or value object"]
    Port --> Contract["Document behavioral guarantees,<br/>errors, side effects, and lifecycle"]
    Strategy --> Contract
    Concrete --> Inject["Inject via constructor if needed<br/>for the whole lifecycle"]
    Contract --> Inject
    Inject --> Root["Composition root creates and wires"]
```

This diagram is a **judgment aid**, not a rigid algorithm. For example, a public library might define an interface to stabilize its API or support extensions before multiple implementations exist; conversely, a tiny I/O helper might not warrant a port depending on complexity and testing needs.

## 5. Complete Pure Java Example: Using an Interface Only at the Persistence Boundary

Suppose the application needs to record a booking and calculate pricing with a 10% discount for rentals of 7 days or more. We choose:

- `RentalPriceCalculator`: **concrete class**, holding pure and stable business math.
- `RentalSettings`: **immutable class**, holding rates and limits.
- `BookingRepository`: **interface/port**, describing the booking persistence behavior needed by the use case; concrete storage can be swapped.
- `BookingService`: **consumer**, orchestrating logic and receiving dependencies via constructor.
- `main`: **composition root**, creating and connecting concrete instances.

Save the following as `InterfaceDecisionDemo.java` and run on **Java 11 or later**:

```bash
javac InterfaceDecisionDemo.java
java InterfaceDecisionDemo
```

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class InterfaceDecisionDemo {
    // No interface needed just to pass configuration values.
    static final class RentalSettings {
        private final long dailyRate;
        private final int maxDays;

        RentalSettings(long dailyRate, int maxDays) {
            if (dailyRate <= 0 || maxDays < 1) {
                throw new IllegalArgumentException("Invalid rental settings");
            }
            this.dailyRate = dailyRate;
            this.maxDays = maxDays;
        }

        long dailyRate() {
            return dailyRate;
        }

        int maxDays() {
            return maxDays;
        }
    }

    // Pure, stable algorithm: use a concrete class.
    static final class RentalPriceCalculator {
        long total(long dailyRate, int days) {
            if (dailyRate <= 0 || days < 1) {
                throw new IllegalArgumentException("Invalid price input");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    static final class Booking {
        private final String id;
        private final int days;
        private final long totalPrice;

        Booking(String id, int days, long totalPrice) {
            this.id = Objects.requireNonNull(id);
            this.days = days;
            this.totalPrice = totalPrice;
        }

        long totalPrice() {
            return totalPrice;
        }
    }

    // Infrastructure port: save succeeds or throws, never silently ignores.
    interface BookingRepository {
        void save(Booking booking);
    }

    // Single-threaded illustrative adapter; stores only within the current process.
    static final class InMemoryBookingRepository implements BookingRepository {
        private final List<Booking> saved = new ArrayList<>();

        @Override
        public void save(Booking booking) {
            saved.add(Objects.requireNonNull(booking));
        }

        int savedCount() {
            return saved.size();
        }

        Booking savedAt(int index) {
            return saved.get(index);
        }
    }

    static final class BookingService {
        private final RentalPriceCalculator calculator; // Concrete class
        private final BookingRepository repository;       // Interface
        private final RentalSettings settings;            // Value object

        BookingService(
                RentalPriceCalculator calculator,
                BookingRepository repository,
                RentalSettings settings) {
            this.calculator = Objects.requireNonNull(calculator);
            this.repository = Objects.requireNonNull(repository);
            this.settings = Objects.requireNonNull(settings);
        }

        Booking book(String id, int days) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Booking ID is required");
            }
            if (days < 1 || days > settings.maxDays()) {
                throw new IllegalArgumentException("Days out of range");
            }

            long price = calculator.total(settings.dailyRate(), days);
            Booking booking = new Booking(id, days, price);
            repository.save(booking);
            return booking;
        }
    }

    public static void main(String[] args) {
        // Composition root: consumer does not instantiate repository itself.
        RentalSettings settings = new RentalSettings(200_000L, 30);
        RentalPriceCalculator calculator = new RentalPriceCalculator();
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        BookingService service =
                new BookingService(calculator, repository, settings);

        Booking result = service.book("BK-001", 7);
        if (result.totalPrice() != 1_260_000L || repository.savedCount() != 1) {
            throw new AssertionError("Incorrect rental price or saving");
        }
        System.out.println("Total for 7 days: " + result.totalPrice() + " VND");

        testWithoutContainer();
    }

    static void testWithoutContainer() {
        // Use the real algorithm because it has no I/O and is easy to verify.
        RentalPriceCalculator calculator = new RentalPriceCalculator();
        RentalSettings settings = new RentalSettings(100_000L, 10);
        InMemoryBookingRepository fakeRepository = new InMemoryBookingRepository();
        BookingService service =
                new BookingService(calculator, fakeRepository, settings);

        Booking booking = service.book("TEST-1", 2);
        if (booking.totalPrice() != 200_000L
                || fakeRepository.savedCount() != 1
                || fakeRepository.savedAt(0) != booking) {
            throw new AssertionError("Expected booking to be saved");
        }

        // Invalid input is rejected before creating or saving a booking.
        try {
            service.book("INVALID", 0);
            throw new AssertionError("Expected invalid-day exception");
        } catch (IllegalArgumentException expected) {
            // PASS: no need to mock calculator.
        }
        if (fakeRepository.savedCount() != 1) {
            throw new AssertionError("Invalid booking must not be saved");
        }

        // Failing fake adapter clarifies behavior when persistence fails.
        BookingRepository failingRepository = b -> {
            throw new IllegalStateException("Storage unavailable");
        };
        BookingService failingService =
                new BookingService(calculator, failingRepository, settings);
        try {
            failingService.book("TEST-ERROR", 2);
            throw new AssertionError("Expected repository failure");
        } catch (IllegalStateException expected) {
            if (!"Storage unavailable".equals(expected.getMessage())) {
                throw expected;
            }
        }

        System.out.println("Pure Java test: PASS");
    }
}
```

Expected output:

```text
Total for 7 days: 1260000 VND
Pure Java test: PASS
```

The base price for 7 days is `7 × 200_000 = 1_400_000` VND; a 10% discount leaves **1,260,000 VND**. Renting for 2 days at `100_000` VND per day yields **200,000 VND** in the test. With this structure, there is no need to create `IRentalPriceCalculator`, `IRentalSettings`, `IBooking`, or `IBookingService` just to claim the system "uses DI."

### Why Does `BookingRepository` Justify an Interface?

Application code needs to **save bookings**, without needing to know SQL statements, connection pools, or storage APIs. `BookingRepository` expresses a dependency port suited to the consumer. In a learning environment, we use `InMemoryBookingRepository`; in a real system, the composition root can inject a `JdbcBookingRepository` or another adapter *as long as that implementation upholds the contract*.

The in-memory adapter here only stores data in RAM and does not promise durability across restarts. If the business requires a "successfully saved" booking to survive immediately after a transaction, document that requirement in the production contract and test the corresponding adapter. **A fake used for unit tests does not replace integration testing of real storage.**

### Why Doesn't `RentalPriceCalculator` Need an Interface?

Currently, the algorithm is well-defined, has no I/O, and can be tested with input/output values. `BookingService` receives the calculator instance via constructor, so creation remains external. Using the real algorithm in tests also catches calculation bugs that a mock programmed to return `200_000` would hide.

If two distinct pricing policies emerge later that must be **selected by business context**, we will have a real reason to extract a pricing policy contract. That change comes from genuine need, not from an upfront requirement for interfaces on day one.

## 6. From a Concrete Class to a Strategy When Real Variation Appears

Suppose the business introduces two pricing rules: standard pricing and corporate/weekly discount pricing. At that point, the use case needs to choose an algorithm without modifying orchestration code each time a variant is added. We can extract:

```java
interface PricingPolicy {
    // Contract: dailyRate > 0; days > 0;
    // result within [0, dailyRate * days] when no overflow occurs.
    long total(long dailyRate, int days);
}

final class StandardPricing implements PricingPolicy {
    @Override
    public long total(long dailyRate, int days) {
        if (dailyRate <= 0 || days <= 0) {
            throw new IllegalArgumentException("Invalid pricing input");
        }
        return Math.multiplyExact(dailyRate, days);
    }
}

final class WeeklyDiscountPricing implements PricingPolicy {
    @Override
    public long total(long dailyRate, int days) {
        if (dailyRate <= 0 || days <= 0) {
            throw new IllegalArgumentException("Invalid pricing input");
        }
        long gross = Math.multiplyExact(dailyRate, days);
        return days >= 7 ? gross - gross / 10 : gross;
    }
}
```

This snippet illustrates the **policy layer** when extending the design, not code to append directly to `InterfaceDecisionDemo.java`. When migrating the design, replace `BookingService`'s `RentalPriceCalculator` field and constructor parameter with `PricingPolicy` and update the composition root; the `total(...)` call inside the service can stay unchanged.

Now `PricingPolicy` has a clear job: **unify the contract to pick one of several valid algorithms**. Implementations must obey the same preconditions and output guarantees. If one policy only accepts rentals of 7+ days while the contract allows 1+ days, that violates substitutability (Liskov Substitution Principle — **LSP**) even if Java compiles successfully.

Do not design an interface with a "shared method" when classes do not genuinely share a unified contract. If two algorithms differ in input, output, or error semantics, clarify the domain model first rather than adding `instanceof` checks and special branches in the consumer.

## 7. Distinguishing DI, DIP, IoC, and Interface Creation

Commonly conflated concepts:

| Concept | Question it solves | Example |
| --- | --- | --- |
| **DI** | How does the consumer receive dependencies? | `BookingService` receives `RentalPriceCalculator`, `BookingRepository`, and `RentalSettings` via constructor |
| **IoC** | Who decides and controls creation and wiring? | The composition root creates adapters and passes them into the service |
| **DIP (Dependency Inversion Principle)** | What kind of details should high-level business code depend on? | `BookingService` depends on the `BookingRepository` port rather than a concrete JDBC class |
| **Polymorphism** | How can one call site use different implementations? | Multiple classes implement `PricingPolicy` |
| **LSP** | When is a new implementation genuinely safe to substitute? | Every `PricingPolicy` preserves input domain and output guarantees |
| **Interface** | Which Java construct describes a type's set of operations? | `BookingRepository` or `PricingPolicy` |

**DIP does not mean "every dependency must be an interface."** DIP keeps high-level policy from being tied to volatile low-level details, especially infrastructure. The concrete `RentalPriceCalculator` is a stable business block in this example, not a JDBC/HTTP library hardcoded into the consumer. If pricing rules later vary frequently across variants, extract a meaningful abstraction then.

**A DI container also does not require one interface per class.** Containers can instantiate and inject concrete classes, configuration values, or interface implementations depending on framework support. Containers coordinate instantiation, configuration, and scope management; they do not verify contract correctness or decide for you where to abstract.

Dependency graph from the example:

```mermaid
flowchart TB
    Root["main / composition root"]
    Service["BookingService"]
    Calc["RentalPriceCalculator<br/>concrete class"]
    Settings["RentalSettings<br/>configuration value"]
    Port["BookingRepository<br/>port/interface"]
    Memory["InMemoryBookingRepository<br/>adapter"]
    JDBC["JdbcBookingRepository<br/>possible future adapter"]

    Root -->|"provides via constructor"| Service
    Root --> Calc
    Root --> Settings
    Root --> Memory
    Service --> Calc
    Service --> Settings
    Service --> Port
    Memory -. "implements" .-> Port
    JDBC -. "implements" .-> Port
```

The arrow to `JdbcBookingRepository` represents **extensibility**, not an implementation present in the illustrative Java snippet. Notably, the consumer depends on two appropriate concrete classes as well as one interface at the infrastructure boundary, while still practicing complete constructor injection.

## 8. Purposeful Testing: Do Not Create Interfaces Just to Mock

A common reason for generating interfaces is "mocking frameworks need interfaces." That mindset easily lets test mechanics dictate production design. Try identifying what actually needs isolation:

1. **Pure algorithms:** pass inputs directly to `RentalPriceCalculator.total(...)` and compare outputs. Usually the real class can be tested quickly and deterministically without mocks.
2. **Application services:** pass a fake/in-memory repository via constructor to test orchestration, failure cases, and passed data.
3. **Infrastructure adapters:** use integration tests with databases, APIs, or appropriate real/simulated services; contract tests are essential when multiple adapters implement the same port.
4. **Time/randomness dependencies:** prefer existing abstractions like `Clock` or an appropriate supplier when meaningful; no need to invent a custom interface matching every class name.

In section 5's Java file, `testWithoutContainer` uses the **real calculator** and an **in-memory/failing fake repository**. This tests the arithmetic, saving behavior, and infrastructure failures together. If you mocked the calculator and programmed the mock to return a hard-coded price, the test could no longer catch bugs in the calculation.

A fake can be as simple as a lambda:

```java
BookingRepository rejectingRepository = booking -> {
    throw new IllegalStateException("Storage unavailable");
};
```

For a fake to be a valid substitute, it must respect the portion of the contract relevant to the test scenario. Do not use a fake that "pretends to save" while discarding data if the test relies on reading back saved items afterward.

### Crucial Boundary: Contract Tests vs. Consumer Tests

**Consumer tests** verify `BookingService` calls the repository properly and reacts to errors. **Contract tests** verify each `BookingRepository` implementation upholds shared promises; **integration tests** confirm guarantees when interacting with real infrastructure (transactions, network errors, data consistency). No single test type completely replaces the others.

## 9. How Do Scope and Lifecycle Relate to Abstraction Decisions?

Interfaces describe behavioral types; **scope/lifecycle describes how instances exist and are shared**. These two concerns are independent:

| Component | Typically reasonable lifecycle | Notes |
| --- | --- | --- |
| Immutable `RentalSettings` | Created at startup and shared if config is fixed | Dynamic updates require an explicit snapshot/provider |
| Stateless `RentalPriceCalculator` | Can reuse a single instance | Pure calculations need no per-request state |
| Stateless `BookingService` | Can be reused if dependencies are safe | `final` fields do not automatically guarantee thread safety |
| `InMemoryBookingRepository` using `ArrayList` | Meant for single-threaded demos/tests | `ArrayList` is not safe when multiple threads write concurrently |
| JDBC adapter, connections, transactions | Depends on resource allocation and transaction boundaries | Never share a single connection carelessly across multiple requests |

Do not create `ITransaction` or `IConnection` simply because a resource is short-lived. What is needed may be injecting a factory or a repository that manages connections in the proper scope. An abstraction is good only when it describes **real consumer needs**, including error and lifecycle guarantees when those affect behavior.

## 10. Spotting and Fixing the "Interface for Every Class" Design

Signs worth reviewing:

| Sign | Question to ask | Potentially suitable improvement |
| --- | --- | --- |
| `Foo` / `FooImpl` always come in 1:1 pairs, with the interface only repeating signatures | Does any consumer need to swap implementations or hide a boundary? | If not, consider using a concrete class |
| Creating an interface immediately when writing value objects or config | Is there real polymorphic behavior or just data? | Use an immutable class or record when the Java version permits |
| Tests mock every business component | Do tests still check real algorithms? | Use real pure classes, and fake at I/O boundaries |
| Interfaces expose `ResultSet`, HTTP status codes, or vendor types | Does the consumer really need external library details? | Switch to a contract using business concepts |
| Interfaces have many methods that not every consumer uses | Is one contract forcing clients to depend on unused features? | Split into smaller consumer-driven interfaces (ISP) |
| Frequent `instanceof` checks after injecting an interface | Do implementations genuinely share semantics and behavioral guarantees? | Revisit the abstraction or split roles |
| Constructors take a dozen interfaces | Is the class taking on too many responsibilities? | Review boundaries and cohesive behavior groups; avoid service locators to hide dependencies |

Before removing a premature interface, **check consumers and API scope before changing it**. If the interface is already a public library contract, a plugin extension point, or consumed by independently compiled modules, removing it can cause major breaking changes. In that case, keeping the interface may be the right choice even with only one implementation today.

Similarly, do not delete a repository interface just because production uses one database. That boundary can serve to shield the application from infrastructure details and enable testing with fakes.

## 11. Applied Exercises

**Exercise 1 — Classify Contracts.** Given `OrderId`, `TaxSettings`, `TaxCalculator` (one stable formula), `PaymentGateway` (calls external service), and `OrderRepository` (writes to database). Which components strictly must have an interface?

*Hint:* No syntax rule forces all of them to have interfaces. `OrderId`/`TaxSettings` are value objects/config; `TaxCalculator` can be a concrete class; `PaymentGateway`/`OrderRepository` are strong port candidates due to I/O boundaries and the need to isolate external details.

**Exercise 2 — One Implementation Yet Still Justified.** The system uses only one payment provider. Should `PaymentGateway` be kept?

*Hint:* Probably yes. The interface represents the application's payment need, isolates vendor SDKs and failures, and supports fakes in tests. The reason is the **infrastructure boundary**, not implementation count.

**Exercise 3 — Interface Just for Mocking.** A team creates `IPriceMath` solely to mock addition and multiplication in tests. How should this be tested?

*Hint:* Test the real arithmetic with normal, boundary, and overflow cases. Consider removing the abstraction if it serves no other design role.

**Exercise 4 — Adding a New Pricing Policy.** Tomorrow a corporate price list appears that differs from retail pricing. What would you change?

*Hint:* First define a shared contract across policies, such as `PricingPolicy`. Create implementations honoring the same input/output rules; let the composition root or a policy selector choose the right implementation. Avoid putting `if (policy instanceof ...)` inside the consumer.

**Exercise 5 — Interfaces Do Not Solve Lifecycle.** A service holds `BookingRepository` as an interface and is a singleton. The implementing adapter holds a mutable `ArrayList` shared across multiple threads. Is the design safe yet?

*Hint:* Not yet. Interfaces and constructor injection do not guarantee thread safety; review scope, shared mutable data, and synchronization/adapter mechanisms.

## 12. Checklist When Deciding to Create an Interface

Before adding a new interface, answer:

- **Which consumer** needs this contract and which behaviors does it actually invoke?
- Is there an I/O, vendor, module, or business-variation boundary to isolate?
- Does the interface express clear **behavioral guarantees**, rather than merely echoing one class's signatures?
- Can expected implementations uphold the same preconditions, postconditions, errors, and key side effects?
- Would a concrete class, value object, built-in functional interface, or factory be simpler and more accurate?
- Is an interface being added only to mock, satisfy a naming convention, or dodge constructor injection?
- Is the composition root already the place creating and wiring dependencies? Have instance scope and lifecycle been defined?

**Avoiding mechanical interfaces** does not mean avoiding abstraction. **Place contracts at meaningful boundaries**, use concrete classes where behavior is sufficiently stable, and let **constructor injection** and the **composition root** handle supplying objects. This way, you can learn and test DI in pure Java before scaling up to a DI container while keeping the dependency model clean, clear, and easy to evolve when real requirements emerge.
