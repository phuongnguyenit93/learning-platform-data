# Dependency Cycles at the Type Level vs. Instance Level

> **Chapter:** Object Graph  
> **Context:** In Dependency Injection (DI) and Inversion of Control (IoC), it is essential to understand both the dependency relationships declared in Java code and the actual references created when the application runs. This lesson uses plain Java, constructor injection, and a composition root before scaling up to a DI container.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **type-level dependency cycle** from an **instance-level reference cycle**.
2. Explain why a type-level cycle can exist without a cycle among live objects, and conversely why observing the actual object graph matters.
3. Identify cases where two **required constructor dependencies** leave the wiring process with no valid starting point.
4. Recognize the impact of cycles on initialization, method calls, serialization, scope, lifecycle, and testing, without confusing them with Java garbage collection.
5. Break dependency cycles in design by adjusting responsibilities, extracting orchestration, or replacing direct call relationships with appropriate contracts.
6. Use **constructor injection**, a **composition root**, and fakes to wire and test an acyclic object graph in plain Java.

## 2. Three Related but Distinct Graphs

When studying DI, the word "dependency" can refer to different relationships. We must agree on which graph is being examined.

| Perspective | Graph vertices | Meaning of a directed edge `A → B` | When determined? |
| --- | --- | --- | --- |
| **Type-dependency graph** | Classes, interfaces, or types chosen for analysis | Code in type `A` mentions, uses, or declares a dependency on type `B` (e.g., field, method parameter, constructor parameter) | Primarily when reading/analyzing source code |
| **Construction dependency graph** | Component types to be wired | Creating a complete `A` per its constructor contract requires having a `B` first | When designing or wiring the application |
| **Runtime object-reference graph** | Concrete live objects: `a1`, `b1`, `b2`… | Instance `a1` actually holds a reference to instance `b1` (via a field or owned data structure element) | At runtime, changing over time |

In this lesson, a **type-level dependency cycle** is a directed path returning to the same type. An **instance-level cycle** is a chain of references among concrete objects leading back to the same instance.

The construction graph is a **narrower** view than the type-usage graph: having a method on `A` take a parameter of type `B` does not mean `A`'s constructor needs a `B` instance. Conversely, if both `A(B b)` and `B(A a)` constructors are required, the construction graph has a genuine cycle that blocks straightforward wiring.

> **Important convention:** In the instance graph, we primarily care about **retained references** stored in object state. Temporary arguments on the call stack during a single invocation do not automatically count as a persistent link between two instances.

## 3. A Type-Level Cycle Does Not Necessarily Create an Instance-Level Cycle

Consider two classes whose methods mention each other:

```java
final class ReportExporter {
    String export(ReportFormatter formatter) {
        return formatter.format("Report");
    }
}

final class ReportFormatter {
    String format(String content) {
        return "[" + content + "]";
    }

    String previewWith(ReportExporter exporter) {
        return exporter.export(this);
    }
}
```

Analyzing type-usage relationships yields the edges:

- `ReportExporter → ReportFormatter`: the `export` method accepts a `ReportFormatter`.
- `ReportFormatter → ReportExporter`: the `previewWith` method accepts a `ReportExporter`.

```mermaid
flowchart LR
    E["ReportExporter (type)"] -->|"used in export parameter"| F["ReportFormatter (type)"]
    F -->|"used in previewWith parameter"| E
```

This is a **type-level dependency cycle** by the definition above. Yet neither class **stores a reference field** to the other. At runtime:

```java
ReportExporter exporter = new ReportExporter();
ReportFormatter formatter = new ReportFormatter();
System.out.println(formatter.previewWith(exporter)); // [Report]
```

two instances are created independently. They use each other during temporary calls, without forming a reference cycle in their fields.

Consequently:

1. Java can still compile these mutually referencing class declarations as long as all required types are present.
2. There is no **required constructor cycle** here; each instance is created with a no-arg constructor.
3. There is no **retained reference cycle** between `exporter` and `formatter`.
4. Mutual API coupling is still worth evaluating: do both parts truly need to know about each other, or are responsibility boundaries blurry?

**Conclusion for this case:** spotting a type cycle is not enough to conclude the application will hit a "circular dependency" error at startup.

## 4. An Instance-Level Cycle Is a Relationship Between Concrete Objects

The simplest example is a linked list that can form a ring:

```java
final class Link {
    final String name;
    Link next;

    Link(String name) {
        this.name = name;
    }
}

Link first = new Link("A");
Link second = new Link("B");

first.next = second;
second.next = first;

System.out.println(first.next.next == first); // true
```

```mermaid
flowchart LR
    A["first: Link (instance A)"] -->|"next"| B["second: Link (instance B)"]
    B -->|"next"| A
```

The two objects `first` and `second` genuinely **hold references to each other**. This is a cycle in the **instance graph**. At the type level, `Link → Link` only indicates that one `Link` *may* point to another `Link`; it does not prove that every pair of `Link` objects forms a cycle.

The example below uses the **exact same `Link` type** without creating a cycle:

```java
Link first = new Link("A");
Link second = new Link("B");
first.next = second;
// second.next remains null: the object graph is a chain, with no cycle.
```

Thus, type diagrams describe *possible* relationships, whereas instance graphs describe *actual* references. At runtime, two instances of the same type can have very different relationships.

### 4.1. An Instance Cycle Does Not Mean a Memory Leak

Java uses a garbage collector based on **reachability** from GC roots. If an entire group of cyclically linked objects **is no longer reachable from any GC root**, the whole group can still be collected. The cycle `first → second → first` alone is not enough to conclude there is a memory leak.

Memory leaks happen when unneeded instances **remain reachable** via long-lived references, such as unbounded caches, global registries, unregistered listeners, or collections whose elements are never removed.

What usually matters with instance cycles is:

- A `toString()`, `equals()`, or serializer traversing mutual references without tracking visited objects can loop infinitely or cause a `StackOverflowError`.
- An object containing request data can be retained by a longer-lived object, extending scope and lifetime unintentionally.
- Two objects may attempt to close or control each other's lifecycle, making shutdown order and resource ownership hard to determine.
- A domain model with bidirectional links can be valid; traversal methods should be bounded and lifecycle ownership stated clearly.

**Not every instance cycle is a design flaw.** Trees where children hold back-references to parents, social network graphs, or graph data structures may genuinely need cycles. What matters is knowing why the cycle exists and whether code operating on it handles it properly.

## 5. Constructor Dependency Cycles: A Special Problem in DI Wiring

In DI, more serious cycles usually arise when components need **each other at initialization time**.

Suppose the initial design is:

```java
import java.util.Objects;

final class OrderService {
    private final BillingService billing;

    OrderService(BillingService billing) {
        this.billing = Objects.requireNonNull(billing);
    }
}

final class BillingService {
    private final OrderService orders;

    BillingService(OrderService orders) {
        this.orders = Objects.requireNonNull(orders);
    }
}
```

These declarations **compile**, because the method/constructor types are completely valid. The problem lies in constructing both objects with constructor injection:

```text
To create OrderService:
    BillingService is needed first.
To create BillingService:
    OrderService is needed first.

OrderService → BillingService → OrderService → ...
```

```mermaid
flowchart LR
    O["OrderService"] -->|"constructor needs"| B["BillingService"]
    B -->|"constructor needs"| O
```

There is no **linear initialization order** that produces two valid instances using only the constructors above, because each constructor demands the other instance already exist. If you start with `new OrderService(...)`, you need a `BillingService`; but to create `BillingService`, you need an `OrderService`.

Distinguish three conclusions:

1. **The Java compiler does not automatically error** merely because two types have constructor parameters pointing to each other.
2. **Direct wiring cannot complete** if we preserve the required constraints of both constructors without invalid placeholder values.
3. A **DI container** may detect the cycle while building the object graph and report a startup error; exact diagnostics and handling depend on the container, scope, and bean creation mechanism.

### 5.1. Why Setter Injection Is Not an Automatic Fix

One side could be changed to an empty constructor and wired via a setter later:

```java
// Illustrating a two-phase design, not a recommended solution.
final class MutableOrderService {
    private BillingService billing;

    void setBilling(BillingService billing) {
        this.billing = billing;
    }
}
```

This allows creating an **incomplete** object and attaching the reference afterward. But it raises questions: what happens if a thread or callback uses the object before `setBilling(...)` is called? What happens if a setter is forgotten or a dependency calls back during initialization?

Setter injection is appropriate for **truly optional dependencies with safe defaults**. Using setters to mask a required dependency cycle easily introduces *temporal coupling* (correctness depending on call order). When the root cause is two services knowing too much about each other, review the design rather than just changing how injection happens.

### 5.2. Lazy, Providers, and Proxies Change Timing, Not Necessarily the Dependency

Some frameworks or plain Java apps use `Supplier<BillingService>`, providers, lazy initialization, or proxies to **defer** retrieving a dependency. That lets initial construction step past a constructor cycle in some cases.

However:

- The logical relationship `OrderService → BillingService → OrderService` may still remain.
- If `get()` or a proxy method is called too early during construction, the initialization cycle can reappear.
- If two services invoke each other without a termination condition, the program can still hit infinite recursion even if the container boots.
- Proxies/providers add scope and resolution-timing semantics; misusing them can create harder-to-observe bugs.

These techniques are valid when lifecycle needs clearly justify them, but **they should not be treated as the default fix for a cyclic dependency design**.

## 6. How to Break a Cycle: Separate Responsibilities and Orchestrate from Outside

Ask two questions:

1. Does `OrderService` need to know **`BillingService` itself**, or only the "paid" outcome?
2. Does `BillingService` genuinely need to call back into `OrderService`, or is it trying to perform a workflow orchestration step on its behalf?

A better organization is:

- `OrderService` manages order state via an `OrderStore`.
- `BillingService` performs payment collection via a `PaymentGateway`.
- `CheckoutCoordinator` **orchestrates**: it calls billing, and only on success asks the order service to mark the order paid.

The two services no longer need to reference each other. The coordinator depends on them in **one direction**.

```mermaid
flowchart TD
    Root["Main / composition root"] --> C["CheckoutCoordinator"]
    C --> O["OrderService"]
    C --> B["BillingService"]
    O --> OS["OrderStore"]
    B --> PG["PaymentGateway"]
```

At both the type level and the instance level, the structure of **retained dependencies** in this example flows from coordinator to services and from services to adapters, with no path returning to an earlier node.

### 6.1. Runnable Plain Java Example

Create `Main.java` with the following complete content:

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

interface OrderStore {
    void markPaid(String orderId);
    boolean isPaid(String orderId);
}

interface PaymentGateway {
    boolean charge(String orderId, int amountInCents);
}

final class InMemoryOrderStore implements OrderStore {
    private final Set<String> paidOrders = new HashSet<>();

    @Override
    public void markPaid(String orderId) {
        paidOrders.add(orderId);
    }

    @Override
    public boolean isPaid(String orderId) {
        return paidOrders.contains(orderId);
    }
}

// Simulated adapter; does not charge real money.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(String orderId, int amountInCents) {
        System.out.println("CHARGE " + orderId + ": " + amountInCents);
        return true;
    }
}

final class OrderService {
    private final OrderStore store;

    OrderService(OrderStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    void markPaid(String orderId) {
        store.markPaid(orderId);
    }
}

final class BillingService {
    private final PaymentGateway gateway;

    BillingService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    boolean charge(String orderId, int amountInCents) {
        return gateway.charge(orderId, amountInCents);
    }
}

final class CheckoutCoordinator {
    private final OrderService orders;
    private final BillingService billing;

    CheckoutCoordinator(OrderService orders, BillingService billing) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.billing = Objects.requireNonNull(billing, "billing");
    }

    boolean checkout(String orderId, int amountInCents) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("amountInCents must be positive");
        }

        if (!billing.charge(orderId, amountInCents)) {
            return false;
        }

        orders.markPaid(orderId);
        return true;
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: select implementations and build the object graph.
        OrderStore orderStore = new InMemoryOrderStore();
        PaymentGateway gateway = new DemoPaymentGateway();

        OrderService orders = new OrderService(orderStore);
        BillingService billing = new BillingService(gateway);
        CheckoutCoordinator checkout = new CheckoutCoordinator(orders, billing);

        boolean confirmed = checkout.checkout("ORD-001", 125_000);
        System.out.println("confirmed=" + confirmed
                + ", paid=" + orderStore.isPaid("ORD-001"));
    }
}
```

Compile and run with the JDK, without a DI container:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
CHARGE ORD-001: 125000
confirmed=true, paid=true
```

**Key observation:** The `new` statements creating adapters and services live in `Main.main`, the **composition root**. Each service receives required dependencies through **constructor injection**. `OrderService` does not need `BillingService`, and vice versa. Each provides operations matching its own responsibility; `CheckoutCoordinator` owns the orchestration flow.

**Example limitations:** The charge-then-mark-paid sequence only illustrates dependency structure. Real payment systems must handle idempotency, cases where payment succeeds but order update fails, retries, cross-system consistency, and appropriate reconciliation/compensation. Removing a DI cycle does not automatically solve these distributed problems.

## 7. Testing the Cycle-Free Object Graph in Plain Java

The one-way design lets us test orchestration by swapping adapters through constructors without spinning up a real database or payment system.

Keep `Main.java` and create `CheckoutCoordinatorTest.java` in the same directory:

```java
final class RecordingOrderStore implements OrderStore {
    int marks;
    String lastPaidOrderId;

    @Override
    public void markPaid(String orderId) {
        marks++;
        lastPaidOrderId = orderId;
    }

    @Override
    public boolean isPaid(String orderId) {
        return orderId != null && orderId.equals(lastPaidOrderId);
    }
}

final class StubPaymentGateway implements PaymentGateway {
    boolean approved;
    int calls;

    StubPaymentGateway(boolean approved) {
        this.approved = approved;
    }

    @Override
    public boolean charge(String orderId, int amountInCents) {
        calls++;
        return approved;
    }
}

public class CheckoutCoordinatorTest {
    public static void main(String[] args) {
        // Payment failed: do not mark order as paid.
        RecordingOrderStore rejectedStore = new RecordingOrderStore();
        StubPaymentGateway reject = new StubPaymentGateway(false);
        CheckoutCoordinator failedCheckout = new CheckoutCoordinator(
                new OrderService(rejectedStore),
                new BillingService(reject));

        check(!failedCheckout.checkout("ORD-A", 200),
                "Payment rejected must return false");
        check(reject.calls == 1, "Gateway must be called once");
        check(rejectedStore.marks == 0, "Rejected order must not be marked");

        // Payment succeeded: update order exactly once.
        RecordingOrderStore acceptedStore = new RecordingOrderStore();
        StubPaymentGateway accept = new StubPaymentGateway(true);
        CheckoutCoordinator successCheckout = new CheckoutCoordinator(
                new OrderService(acceptedStore),
                new BillingService(accept));

        check(successCheckout.checkout("ORD-B", 500),
                "Approved payment must return true");
        check(acceptedStore.marks == 1, "Order must be marked once");
        check(acceptedStore.isPaid("ORD-B"), "Wrong order updated");

        // Invalid input must be rejected before calling gateway.
        boolean invalidRejected = false;
        try {
            successCheckout.checkout(" ", 500);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "Blank orderId must be rejected");
        check(accept.calls == 1, "Invalid call must not charge");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

```bash
javac -encoding UTF-8 Main.java CheckoutCoordinatorTest.java
java CheckoutCoordinatorTest
```

Expected output: `PASS`.

Here the fakes `StubPaymentGateway` and `RecordingOrderStore` are passed from the test (acting as a mini composition root). The test verifies the **orchestration flow** and decision order via observable outcomes; there is no need to construct one service and then supply the missing service via a setter.

## 8. When Should You Not "Break the Cycle" at All Costs?

Not every bidirectional relationship should be forced into a one-way relationship at all costs. Distinguish:

| Situation | Example | How to handle |
| --- | --- | --- |
| **Cycle between services requiring each other in constructors** | `OrderService ↔ BillingService` | Revisit responsibilities; typically extract a coordinator, policy, or independent port. |
| **Valid bidirectional domain relationship** | `TreeNode.parent` and `TreeNode.children` | May keep; control graph traversal, serialization, and lifecycle ownership. |
| **Types A and B using each other via method parameters** | `ReportExporter ↔ ReportFormatter` | Evaluate API coupling; do not automatically assume an initialization bug. |
| **Two services calling each other at runtime** | `A.execute() → B.execute() → A.execute()` | Check termination conditions or processing protocol; changing wiring alone does not stop infinite recursion. |
| **Provider/lazy resolves initialization but logical cycle remains** | `A → Supplier<B>` and `B → A` | Use only when lifecycle demands it; analyze resolution timing and re-entrancy risk. |

### 8.1. Extracting an Interface Does Not Automatically Remove a Cycle

Changing `BillingService` to `BillingPort` in `OrderService`'s constructor still does not break the cycle if the `BillingPort` implementation needs `OrderService` to be constructed:

```text
OrderService → BillingPort
                  ↑ implements
           BillingAdapter → OrderService
```

An abstraction decouples infrastructure from business logic, yet **the concrete instance graph can still be cyclic**. Resolving it requires changing the collaboration relationship or orchestration flow, not merely renaming or adding an interface.

### 8.2. Events, Callbacks, and Message Queues Also Have Conditions

Some systems use domain events or a message broker to replace direct callbacks. For example, `BillingService` emits `PaymentCompleted` and a handler updates order status. This can reduce direct coupling between the two services.

However, it also introduces design concerns: duplicate message handling, latency, delivery failures, event ordering, retries, and consistency. If two handlers keep emitting events that trigger each other, a **behavioral cycle** still exists even though the constructor graph looks acyclic.

## 9. Scope and Lifecycle in Cyclic Graphs

A DI graph is not just about who points to whom; each edge also relates to **how long an instance lives** and **who owns resources**.

### 9.1. Long-Lived Objects Holding Short-Lived Objects

For example, a singleton directly holds a reference to a `RequestContext` created per request. Even without a cycle, this is already a **scope error**: the singleton can see stale request data or retain resources past their valid lifetime.

A reference cycle makes tracing which object retains the old context even harder. Inject an appropriate abstraction/factory or pass data per call rather than keeping a request-scoped object directly inside a singleton.

### 9.2. Closing Resources by Ownership

An object graph with a cycle between two adapters owning `AutoCloseable` resources easily leads both to try closing each other's resources or releasing them in the wrong order. The composition root or lifecycle manager must define **who creates and who closes** shared objects. Just because `A` holds a reference to `B` does not mean `A` owns the right to close `B`.

### 9.3. Thread Safety Cannot Be Inferred from Graph Shape

For example, `InMemoryOrderStore` uses a `HashSet`, so it offers no multithreading guarantees if one instance is shared across requests. Removing a cycle does not make dependencies thread-safe. If the application runs concurrently, choose thread-safe implementations, proper synchronization, or separate scopes. Conversely, a cyclic object graph can still function properly if carefully designed, accessed, and lifecycle-managed.

## 10. How to Diagnose Circular Dependencies in a Project

When encountering a startup failure or suspecting coupling:

1. **Draw the constructor graph first:** which dependencies does each service need **at creation time**? If `A → B → C → A`, direct wiring using only required constructors cannot succeed without changing the design or creation mechanism.
2. **Separate edges caused by method parameters:** a type using another type inside a method does not necessarily retain a reference or need it at construction time.
3. **Inspect the actual object graph:** check which **concrete instances** are stored in fields, collections, listeners, and callbacks, and when.
4. **Look for unnecessary back-calls:** is this service performing orchestration that belongs to a use case/coordinator?
5. **Verify lifetimes:** does a singleton hold request data, which adapters need closing, and is any dependency resolved too early through a provider?
6. **Propose a one-way graph:** move orchestration responsibility, extract appropriate contracts, and rewire at the composition root.
7. **Test in plain Java:** pass fakes via constructors to verify isolated services; add integration tests when containers or real infrastructure are involved.

Some DI containers report the bean chain involved in a circular dependency. Treat that as a **clue about the construction graph**, then inspect the code to find the root cause. Do not default to fixing it by adding `@Lazy`, providers, or enabling circular references; those options can postpone errors rather than clarifying responsibility relationships.

## 11. Practice Exercises

**Exercise 1 — Classify the cycle.** Two classes have methods accepting each other's type as parameters, without storing related fields. Is there a type-level cycle? Is there necessarily an instance-level cycle? Is there necessarily a constructor injection failure?

**Exercise 2 — Analyze the object graph.** Given `Node a, b, c` of the same type: `a.next = b`, `b.next = c`, `c.next = null`. Then change `c.next = a`. State the type-level graph, the instance-level graph before and after, and whether Java GC is guaranteed to keep all three objects alive forever.

**Exercise 3 — Break a business cycle.** `InventoryService` needs `ShippingService` to create a shipment, while `ShippingService` needs `InventoryService` to deduct stock. Propose a coordinator, the contracts to inject, and the responsibility order so neither service must hold the other.

**Exercise 4 — Evaluate solutions.** One team converts a constructor cycle to setters, calling the setters after creating the objects. Another team injects `Supplier<ServiceB>`. Do both approaches necessarily resolve coupling and runtime call cycles? State two distinct risks.

**Exercise 5 — Extend the tests.** Starting from `CheckoutCoordinatorTest`, add a case where the payment gateway returns `false` twice in a row; verify the order is never marked paid. What does this case test about orchestration behavior that Java type checking cannot guarantee?

**Reference answers:**

1. There is a type cycle via method parameter relationships; it does not imply a field cycle between instances and does not imply a constructor cycle.
2. `Node → Node` is the type-level relationship in both cases. Before `c.next = a`, the instance graph is a chain; afterward it is the cycle `a → b → c → a`. If all three become unreachable from GC roots, Java can still collect them.
3. A `ShippingCoordinator` or orchestrating use case receiving `InventoryPort` and `ShippingPort`; adapters implement the ports, while each service performs its own responsibility. Real workflows also require designing order, rollback, or compensation.
4. Setters can expose incomplete objects; providers defer resolution yet can still leave logical cycles or runtime failures. Neither inherently eliminates the bidirectional dependency.
5. The test verifies that **no state update step runs** after payment is rejected, even on repeated calls; the compiler only checks the `boolean` return type, not the business rule governing how that value is used.

## 12. Takeaways

A **type-level cycle** describes types knowing and referencing each other; an **instance-level cycle** describes concrete objects actually holding references back to one another. Both must be distinguished from a **constructor dependency cycle**, which leaves constructor-injection graph construction with no feasible order. Java does not treat every type cycle as a compile error, and the garbage collector can reclaim mutually referencing instance groups once they are no longer reachable.

In Dependency Injection, the most sustainable way to handle a cycle of **required services** is usually to revisit responsibilities: move orchestration into an explicit component, keep dependency direction one-way, and create and wire objects at the **composition root**. Plain Java and small fakes let you verify this design before introducing a DI container.
