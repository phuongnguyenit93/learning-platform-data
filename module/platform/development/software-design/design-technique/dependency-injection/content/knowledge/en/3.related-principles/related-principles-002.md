# Dependency Inversion Principle (DIP) and How It Differs from DI

**Dependency Inversion Principle (DIP)** is a design principle that helps keep high-level business rules less constrained by low-level technical details. **Dependency Injection (DI)** is the technique of supplying dependency objects from the outside to the object that needs to use them. The two concepts often go together, yet they answer **two different questions**:

- **DIP:** Which types and contracts should the business source code depend on?
- **DI:** Who creates, chooses, and passes the objects implementing those contracts into the business logic?

In the Dependency Injection module, distinguishing these two questions is crucial: constructor injection, the composition root, scope management, and lifecycle management all become clearer once we have established the right dependency direction in the design. This can be understood and practiced in plain Java before using a DI container.

After this lesson, you will be able to identify DIP violations, accurately explain the relationship between DIP, DI, and Inversion of Control (IoC), design a business *port* and an adapter implementing it, and test a service using fakes without connecting to infrastructure.

## 1. What does DIP say?

The *Dependency Inversion Principle*, one of the five SOLID principles, is commonly stated in two clauses:

1. **High-level modules should not depend directly on low-level modules. Both should depend on abstractions.**
2. **Abstractions should not depend on implementation details. Implementation details should depend on abstractions.**

In the context of a Java application:

- **High-level module:** business rules or use cases, such as placing an order, calculating fees, or evaluating refund eligibility.
- **Low-level module:** technical details serving a use case, such as sending emails via SMTP, persisting data via JDBC, or calling a REST API.
- **Abstraction:** a stable contract describing what the business needs, for example `OrderStore` or `ConfirmationSender`.

"Inversion" here refers primarily to **source-code dependency direction**, not reversing the execution sequence. At runtime, the business service still calls the repository or adapter as usual. What changes is that the business logic **does not need to import concrete infrastructure implementation class names**.

### Two easily confused relationships

| Relationship type | Example | How do DIP/DI relate? |
| --- | --- | --- |
| **Source-code dependency** | `PlaceOrderService` declares a field of type `OrderStore` | DIP guides source code to point toward a stable contract |
| **Runtime object dependency** | An instance of `PlaceOrderService` needs an instance of `OrderStore` | DI decides how to supply an appropriate instance |

A service may still invoke the same `save` operation, yet after applying DIP, saving is described through a contract needed by the business rather than depending on a concrete `JdbcOrderStore` or `InMemoryOrderStore` class.

## 2. Violation example: business logic depending on details

Suppose a system needs to accept an order, persist the order, and send a confirmation notice. Initially, a developer writes:

~~~java
// Code illustrating a design problem.
final class PlaceOrderService {
    void place(Order order) {
        JdbcOrderStore store = new JdbcOrderStore(/* DB config */);
        SmtpConfirmationSender sender =
                new SmtpConfirmationSender(/* mail config */);

        // Validate business conditions...
        store.save(order);
        sender.send(order);
    }
}
~~~

`PlaceOrderService` represents the business workflow yet **knows the concrete JDBC and SMTP classes**, and even creates and configures them itself. This style causes several problems:

- Changing the database or email provider can force modifications to `PlaceOrderService` even though order placement rules did not change.
- Testing order placement logic risks requiring a database or mail server.
- Connection, client, and configuration lifecycles live inside the processing flow instead of a centralized control point.
- Business policy tends to get mixed with how infrastructure is operated.

Two issues must be distinguished: **depending on concrete classes** is a DIP issue; **self-creating dependencies inside the service** is a wiring issue that DI typically solves. Fixing only one of the two does not necessarily fix the other.

## 3. Inverting dependency direction: business defines the contract

In a DIP-aligned design, the business layer works with contracts expressing its own needs:

~~~java
interface OrderStore {
    void save(Order order);
}

interface ConfirmationSender {
    void send(Order order);
}

final class PlaceOrderService {
    private final OrderStore store;
    private final ConfirmationSender sender;

    PlaceOrderService(OrderStore store, ConfirmationSender sender) {
        this.store = store;
        this.sender = sender;
    }

    void place(Order order) {
        // Validate business conditions...
        store.save(order);
        sender.send(order);
    }
}
~~~

Low-level adapters now **implement** those contracts:

~~~java
final class JdbcOrderStore implements OrderStore {
    @Override
    public void save(Order order) {
        // Save via JDBC: details stay inside the adapter.
    }
}

final class SmtpConfirmationSender implements ConfirmationSender {
    @Override
    public void send(Order order) {
        // Send via SMTP: details stay inside the adapter.
    }
}
~~~

These two snippets focus on describing design relationships; they are not yet a complete program connecting to JDBC/SMTP. The key point is that `PlaceOrderService` only knows `OrderStore` and `ConfirmationSender`. The adapters must conform to the contracts the business requires.

~~~mermaid
flowchart TB
    subgraph Before["Before: direct dependency on details"]
        H1["PlaceOrderService"] --> L1["JdbcOrderStore"]
        H1 --> L2["SmtpConfirmationSender"]
    end
    subgraph After["After: dependency on abstractions"]
        H2["PlaceOrderService"] --> P1["OrderStore (port)"]
        H2 --> P2["ConfirmationSender (port)"]
        L3["JdbcOrderStore"] -->|"implements"| P1
        L4["SmtpConfirmationSender"] -->|"implements"| P2
    end
~~~

**The arrows in the diagram represent source-code dependencies.** At runtime, `PlaceOrderService` still invokes `save` and `send` on the concrete objects supplied to it; DIP does not make calls disappear. The important shift is that **technical details depend on stable contracts**, rather than forcing business logic to depend on those details.

In multi-module projects, interfaces like `OrderStore` and `ConfirmationSender` are usually placed in the business/application core module or a contracts module owned by the business side. Infrastructure adapters reference that module. Placing an interface next to a JDBC class and forcing the business module to depend on the entire JDBC module can leave source-code dependencies pointing in the wrong direction, even though the service uses an interface.

## 4. Where does DIP differ from DI?

| Perspective | DIP — Dependency Inversion Principle | DI — Dependency Injection |
| --- | --- | --- |
| Essence | Design principle for dependency direction | Technique for passing dependencies into an object |
| Core question | "Which contracts should the business class depend on?" | "Who supplies the needed object, and when?" |
| Focus | Degree of coupling between policy and implementation details | Instantiating, passing, wiring, and managing objects |
| Manifestation | Core references ports; adapters implement ports | Constructor accepts parameters created outside |
| Needs a container? | No | No |
| Common mistake | Core directly imports concrete JDBC, HTTP, or SMTP classes | Service creates or looks up hidden dependencies itself |

**DI does not automatically guarantee DIP.** The snippet below uses constructor injection, yet the service still depends on a concrete class:

~~~java
// Illustrative code: dependency is "injected" but dependency direction is not inverted.
final class ReportService {
    private final SqlReportRepository repository;

    ReportService(SqlReportRepository repository) {
        this.repository = repository;
    }
}
~~~

Someone else can create `SqlReportRepository` and pass it into `ReportService`, so this is still DI. However, `ReportService` has to know the `SqlReportRepository` type, so replacing one adapter with another implementation may force edits to the service. If `SqlReportRepository` is an infrastructure detail, the design still has not achieved DIP's goal.

Conversely, **DIP does not require using constructor injection or a specific DI framework**. Business code can properly depend on abstractions while the application wires things via factories, plugin mechanisms, or a hand-written composition root. Constructor injection is usually the simplest and most transparent way to combine the two ideas, but it is not the definition of DIP.

### How do DI, DIP, and IoC relate to one another?

**Inversion of Control (IoC)** is the broader idea of shifting orchestration authority for certain activities away from the object doing the work. **DI** is a technique realizing IoC when an external party supplies dependencies to an object instead of the object locating or creating them itself. **DIP** guides which contracts modules should reference in the design.

A reasonable sequence of practice is:

1. Following **DIP**, define the `OrderStore` contract according to business needs.
2. Following **DI**, have `PlaceOrderService` receive `OrderStore` via its constructor.
3. At the **composition root**, decide to use `InMemoryOrderStore` in the example or a real storage adapter in the deployment environment.
4. Manage the **scope and lifecycle** of adapters in the appropriate place, especially when they own connections or shared resources.

Do not equate IoC with a DI container. IoC can appear in many other mechanisms such as callbacks and framework lifecycles; DI is just one specific case.

## 5. Combining DIP and constructor injection in plain Java

The example below is a standalone runnable Java 17+ program. It demonstrates both **source-code relationships** (the service uses interfaces) and **object wiring** (`Main` creates adapters and passes them to the constructor).

Save everything into `Main.java`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

// Business data.
record Order(String id, long totalVnd) {}

// Contracts at the business boundary (ports).
interface OrderStore {
    void save(Order order);
}

interface ConfirmationSender {
    void send(Order order);
}

// Business policy: unaware of database type or messaging mechanism.
final class PlaceOrderService {
    private final OrderStore store;
    private final ConfirmationSender sender;

    PlaceOrderService(OrderStore store, ConfirmationSender sender) {
        this.store = Objects.requireNonNull(store, "store");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void place(Order order) {
        if (order == null
                || order.id() == null
                || order.id().isBlank()
                || order.totalVnd() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        store.save(order);
        sender.send(order);
    }
}

// Implementation detail: stores in RAM for illustration, not a real DB.
final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    boolean contains(String orderId) {
        return orders.containsKey(orderId);
    }
}

// Implementation detail: prints notification, does not send real email.
final class ConsoleConfirmationSender implements ConfirmationSender {
    @Override
    public void send(Order order) {
        System.out.println("Order recorded: " + order.id());
    }
}

// Composition root: knows both core and adapters in order to wire them.
public class Main {
    public static void main(String[] args) {
        InMemoryOrderStore store = new InMemoryOrderStore();
        ConfirmationSender sender = new ConsoleConfirmationSender();

        PlaceOrderService service = new PlaceOrderService(store, sender);

        Order order = new Order("ORD-100", 250_000);
        service.place(order);

        System.out.println("Saved: " + store.contains(order.id()));
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
Order recorded: ORD-100
Saved: true
~~~

Analyzing each role:

- **DIP:** `PlaceOrderService` declares `OrderStore` and `ConfirmationSender`, without directly referencing `InMemoryOrderStore` or `ConsoleConfirmationSender`. Adapters fulfill the business layer's contracts.
- **DI:** Both dependencies are passed into `PlaceOrderService`'s constructor from outside.
- **Composition root:** `Main` chooses concrete implementations, instantiates objects, and connects them into an object graph before invoking business logic.
- **Scope:** the example creates one instance of each adapter for the entire `main` run. For a server handling multiple requests, sharing objects must account for state and thread safety.

In a single-threaded console example, `HashMap` suffices to illustrate structure. For a multi-threaded server, a concurrency-safe store or suitable structure must be chosen; DI does not automatically make an adapter thread-safe.

Note: if sending confirmation fails after the order has been saved, the system can end up in an "order saved but not notified" state. DIP and DI do not automatically solve that consistency issue. Real systems must design retries, an outbox, or error-handling mechanisms appropriate to business requirements.

## 6. Testing: DIP creates substitution seams, DI supplies fakes

When a service only knows its ports, tests can replace real adapters with hand-written fakes or spies. Constructor injection makes supplying these fakes straightforward.

Put the following in `OrderServiceTest.java`, in the same directory as `Main.java`:

~~~java
final class FakeOrderStore implements OrderStore {
    Order savedOrder;
    int saveCount;

    @Override
    public void save(Order order) {
        savedOrder = order;
        saveCount++;
    }
}

final class RecordingConfirmationSender implements ConfirmationSender {
    Order sentOrder;
    int sendCount;

    @Override
    public void send(Order order) {
        sentOrder = order;
        sendCount++;
    }
}

public class OrderServiceTest {
    public static void main(String[] args) {
        FakeOrderStore store = new FakeOrderStore();
        RecordingConfirmationSender sender =
                new RecordingConfirmationSender();

        PlaceOrderService service = new PlaceOrderService(store, sender);
        Order order = new Order("TEST-1", 99_000);

        service.place(order);

        if (!order.equals(store.savedOrder)
                || !order.equals(sender.sentOrder)
                || store.saveCount != 1
                || sender.sendCount != 1) {
            throw new AssertionError("Incorrect order placement flow");
        }

        try {
            service.place(new Order("", 10));
            throw new AssertionError("Must reject blank order ID");
        } catch (IllegalArgumentException expected) {
            // Valid: invalid order was rejected before calling dependencies.
        }

        if (store.saveCount != 1 || sender.sendCount != 1) {
            throw new AssertionError("Invalid order called dependencies");
        }

        System.out.println("PASS");
    }
}
~~~

Run:

~~~bash
javac Main.java OrderServiceTest.java
java OrderServiceTest
~~~

Expected output: PASS.

The test requires no database, mail server, or DI container. It proves `PlaceOrderService` coordinates the contracts as expected and does not call dependencies when the order is invalid. **DIP** creates the boundary to swap adapters with fakes; **DI** passes the fakes into the service. Real adapters still require separate integration tests.

## 7. Choosing abstractions according to business needs

Following DIP does not mean creating an interface for *every* class. A useful abstraction needs to remain stable relative to business needs and not accidentally leak infrastructure details.

Compare two ways of defining a contract:

~~~java
// Coupled to the adapter's technology, hard to replace:
interface JdbcOrderGateway {
    void executeSql(String sql);
}

// Expressed in terms of what the business needs:
interface OrderStore {
    void save(Order order);
}
~~~

The first interface still forces the use case to know SQL and take responsibility for building statements. The second expresses the ability to store an order at the business level. It can be implemented via JDBC, an external API, a file, or a fake in tests without forcing the service to know the details.

When designing an abstraction, ask yourself:

- Does the contract describe a **capability the business needs** or merely mirror a library's API?
- Would changing the storage or notification technology force changes to the contract and business rules?
- Is a separate abstraction needed at this boundary, or is this just a simple value/object carrying no infrastructure details?
- Is the core depending on framework data types, such as an HTTP request object or ORM entity, in a way that makes it hard to use independently?

In layered, hexagonal, or clean architecture, interfaces like `OrderStore` and `ConfirmationSender` are commonly called **ports**, while JDBC/SMTP/HTTP implementations are **adapters**. DIP explains why having references point from adapters toward ports matters. This is a common way to apply it, not a requirement to adopt an entire specific architectural style.

## 8. Common misconceptions

| Misconception | What to understand |
| --- | --- |
| "Just adding `@Inject`/`@Autowired` achieves DIP." | Annotations/containers only relate to wiring mechanisms; the service can still directly import infrastructure classes. |
| "Passing through a constructor means dependencies are inverted." | A constructor accepting a concrete type is still DI, not necessarily DIP. |
| "DIP requires every class to have an interface." | Abstractions should serve meaningful boundaries of change; creating pointless interfaces makes code more complex. |
| "Inverting dependencies means the adapter calls the service." | DIP describes source-code dependency direction. Runtime call order still originates from the use case. |
| "With a DI container, no composition root is needed." | The container handles wiring per configuration, yet the application still needs a bootstrap boundary and decisions about implementations, scopes, and lifecycles. |
| "Swapping an adapter definitely will not affect business logic." | Only true when the new adapter fulfills the same contract and expected semantics, including errors, consistency, and non-functional constraints. |

A subtler mistake is giving an interface a neutral name while including adapter-specific types, such as accepting a JDBC connection type or returning an ORM library object. The name may look like an abstraction, yet the business module remains governed by infrastructure details at the source-code level.

## 9. Process for applying DIP and DI when refactoring Java

1. **Identify high-level business policy:** which class/use case holds rules that should not change when swapping the DB, API, or messaging method?
2. **Locate low-level dependencies:** inspect imports, fields, constructors, and direct calls to infrastructure implementation classes.
3. **Define contracts at appropriate boundaries:** use names and methods expressing needed business capabilities; place contracts where the core does not have to depend on infrastructure modules.
4. **Have adapters implement the contracts:** move JDBC, SMTP, REST, and technical configuration out to adapter classes; ensure they implement the exact semantics of the contract.
5. **Use constructor injection for required dependencies:** this ensures the business object receives all collaborators when created and can keep `final` fields.
6. **Wire at the composition root:** choose adapters per environment, decide scope, lifecycle, and who closes owned resources.
7. **Test in two layers:** fakes/stubs verify policy independently; integration tests verify real adapters honor the contract.

### Self-check questions

**1. A service receives `JdbcOrderStore` via its constructor without calling `new JdbcOrderStore` itself. Is DI or DIP applied?**

DI is applied because the dependency is provided from outside. DIP's goal is not yet achieved if `JdbcOrderStore` is a technical detail that the business service directly depends on.

**2. Why can an interface named `OrderStore` that accepts a JDBC `Connection` parameter still be a poor design?**

Because the contract still pulls JDBC concepts into the business layer. Technical details have leaked through the abstraction; changing infrastructure may force edits to the service's code.

**3. When replacing `InMemoryOrderStore` with `JdbcOrderStore`, which files should change?**

Typically initialization/configuration and the new adapter need to change. `PlaceOrderService` does not need to change if both adapters satisfy the same `OrderStore` contract with appropriate semantics.

**4. Does DIP guarantee concurrency safety, zero resource leaks, or transactional consistency?**

No. DIP guides source-code dependencies. DI/the composition root helps clarify ownership and lifecycles, while thread safety, resource management, and transactions require separate design decisions.

**Takeaway:** **DIP governs dependency direction between parts of the codebase; DI governs how objects receive dependencies at runtime.** Combining DIP with constructor injection and a composition root in plain Java makes the business layer more independent of infrastructure while building a solid foundation for learning DI containers, scopes, and lifecycle management.
