# Limits of Setters, Lazy, and Providers When Used Only to Hide Cycles

When constructing an **object graph** with Dependency Injection (DI), two services sometimes end up referencing each other: A needs B in its constructor, and B needs A. Wiring code in plain Java does not know which object to create first. A common quick fix is switching one dependency to setter injection, deferring it with `Supplier`/**lazy**, or injecting a **provider** to fetch the object later. Those techniques can let the program start, yet they **do not necessarily eliminate the circular dependency**.

In the **Dependency Injection / Inversion of Control (IoC)** module, understanding these limits helps separate three concerns: the *source-code graph*, the *construction-time dependency graph*, and the *runtime call chain*. From there, you can use constructor injection, a composition root, and scope/lifecycle management to fix the underlying design cause before considering a DI container.

After this lesson, you will be able to:

- Recognize direct and indirect dependency cycles in an object graph.
- Explain why a constructor cycle stalls manual wiring code.
- Analyze precisely how setters, lazy, and providers change **when an object is retrieved**, and what part of the cycle remains.
- Distinguish initialization failures from call loops that cause `StackOverflowError`.
- Refactor services along responsibility boundaries to remove cycles, then test in plain Java.
- Know when lazy/providers genuinely fit performance, scope, or on-demand creation needs.

## 1. What Is a Dependency Cycle?

We represent a dependency graph with **vertices** for objects or service roles and **directed edges** for the "A needs B" relationship. If a path from a vertex returns to itself, the graph has a **cycle**.

For example:

~~~mermaid
flowchart LR
    O["OrderService"] -->|"needs"| A["AuditService"]
    A -->|"needs"| O
~~~

Expanded into an indirect cycle, we might encounter:

~~~mermaid
flowchart LR
    C["CheckoutService"] --> P["PaymentService"]
    P --> R["RiskService"]
    R --> C
~~~

In a graph consisting solely of **required constructor dependencies**, there is no complete linear initialization order: creating `CheckoutService` requires `PaymentService`; getting `PaymentService` requires `RiskService`; getting `RiskService` requires `CheckoutService`.

To analyze accurately, separate three layers of relationships:

| Perspective | What does an edge describe? | What does a cycle lead to? |
| --- | --- | --- |
| **Source-code dependency** | Class/module A references type or interface B | Coupling and dependency direction hard to maintain; potential architectural issue |
| **Construction dependency** | Creating a complete instance of A requires having instance B first | Composition root cannot find a pure constructor ordering |
| **Runtime call** | At runtime, method A invokes method B | If chained calls loop infinitely, stack overflow can occur |

A cycle in object relationships **is not always a bug**. For instance, tree data structures can retain parent ↔ child references, or intentional callbacks can point back to an owner. What must be evaluated is **who owns orchestration**, **whether the object is complete when used**, **whether lifetimes are valid**, and **whether calls have a termination condition**.

This lesson focuses on the suspect case: **two business/application services needing each other to initialize or function**, followed by using injection tricks to mask that symptom.

## 2. Why Does Constructor Injection Expose Cycles?

Consider these two classes (structural illustration only):

~~~java
import java.util.Objects;

final class OrderService {
    private final AuditService audit;

    OrderService(AuditService audit) {
        this.audit = Objects.requireNonNull(audit);
    }
}

final class AuditService {
    private final OrderService orders;

    AuditService(OrderService orders) {
        this.orders = Objects.requireNonNull(orders);
    }
}
~~~

Both classes **compile**, yet if each constructor demands that the other object already be built, the composition root cannot wire them with ordinary constructor calls:

~~~java
// Pseudocode showing the deadlock, not valid compilable Java:
OrderService orders = new OrderService(audit); // where does audit come from?
AuditService audit = new AuditService(orders); // orders must exist first
~~~

Workarounds like passing `null` and filling it in later break the constructor's required invariant; using placeholder/unwired objects merely shifts the failure from startup to runtime.

**The positive effect of constructor injection:** required dependencies appear explicitly in the signature. When a cycle occurs, the inability to wire straight through forces us to re-examine the design instead of letting unready state slip into runtime.

### What Order Can a Graph Be Wired In?

A graph free of cycles on construction-required edges allows ordering creation steps dependency-first, consumer-after. For example:

~~~mermaid
flowchart LR
    Root["Composition root"] --> Store["OrderStore"]
    Root --> Audit["AuditTrail"]
    Root --> Service["OrderService"]
    Store -.->|"passed into"| Service
    Audit -.->|"passed into"| Service
~~~

The composition root can create `OrderStore` and `AuditTrail` first, then pass both objects into `OrderService`'s constructor. This is an easy-to-follow graph with clear initialization preconditions.

In complex systems, cycles can be detected via **topological sort** or strongly connected components of the dependency graph. However, detection tools only tell you **where the cycle is**; fixing it normally requires examining business responsibilities.

## 3. Setter Injection: Solving Ordering by Creating Incomplete Objects

Setter injection supplies a dependency after the instance has been created. We can wire a cycle like this:

~~~java
import java.util.Objects;

final class A {
    private B b;

    void setB(B b) {
        this.b = Objects.requireNonNull(b);
    }

    void work() {
        if (b == null) {
            throw new IllegalStateException("A is not wired yet");
        }
        b.handle();
    }
}

final class B {
    private final A a;

    B(A a) {
        this.a = Objects.requireNonNull(a);
    }

    void handle() {
        System.out.println("B handled");
    }
}

// Code at composition root:
A a = new A();
B b = new B(a);
a.setB(b);
a.work();
~~~

This example illustrates **closing a reference cycle** with a setter step; `B.handle()` does not yet use the back-reference because the focus here is the wiring mechanism. In a real system, if B retains A to invoke some behavior, examine why B needs to know all of A and whether it can be replaced with data, a smaller contract, or an orchestrator.

Trade-offs of setters:

- After `new A()`, A exists yet is not ready; `setB` is required before `work` can run.
- Any call to A or B while wiring is still underway can observe an intermediate state.
- Required dependencies are no longer obvious in the constructor, so unit tests and other entry points easily forget the assignment step.
- If the setter can be called multiple times, the reference may change while the service is active; that demands lifecycle and thread-safety rules.
- The A → B → A relationship still exists after wiring; succeeding in creating objects **does not prove the design is cycle-free**.

**Setter injection is reasonable when configuration is genuinely optional or mutable after creation**, and pre-/post-configuration states are well defined. If a setter is used solely to get around a mandatory constructor cycle, treat it as a signal to re-evaluate responsibilities.

## 4. Lazy Injection: Defers Usage Timing, Does Not Remove the Relationship

**Lazy** means computing, initializing, or fetching a dependency only when first needed, rather than when constructing the containing object. Plain Java can express this idea with `Supplier<T>`:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class ReportService {
    private final Supplier<ReportClient> client;

    ReportService(Supplier<ReportClient> client) {
        this.client = Objects.requireNonNull(client);
    }

    void generate() {
        client.get().sendRequest();
    }
}
~~~

This can be a sound design when `ReportClient` is expensive to initialize and only some execution paths use it. However, a supplied `Supplier` **does not guarantee** that only one object is created, nor does it automatically handle thread safety, caching, or close timing. Those depend on how the supplier is implemented.

Introducing lazy into an A → B → A cycle may merely turn a direct edge into an indirect edge:

~~~mermaid
flowchart LR
    A["A"] --> S["Supplier&lt;B&gt;"]
    S -->|"get() at runtime"| B["B"]
    B --> A
~~~

In essence, A can still need B and B still needs A. The initial construction graph may avoid forcing B to exist immediately, yet **the application's behavioral dependency graph still contains a cycle**. If `get()` is called in a constructor or startup callback before B is ready, the initialization cycle or failure can resurface.

### Example of Deferring Failure with a Supplier

The snippet below uses `AtomicReference` to show a supplier accessing a dependency assigned *later*:

~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

final class A {
    private final Supplier<B> next;

    A(Supplier<B> next) {
        this.next = Objects.requireNonNull(next);
    }

    void run() {
        next.get().execute();
    }
}

final class B {
    private final A previous;

    B(A previous) {
        this.previous = Objects.requireNonNull(previous);
    }

    void execute() {
        System.out.println("B executed");
    }
}

// Illustrative code at composition root:
AtomicReference<B> slot = new AtomicReference<>();
A a = new A(() -> Objects.requireNonNull(
        slot.get(), "B is not wired yet"));
B b = new B(a);
slot.set(b);
a.run();
~~~

`AtomicReference` in the example only gives cross-thread visibility guarantees for reading/writing the reference; it **does not replace a proper initialization protocol** and does not protect against using an unready object. The structure A → supplier → B → A is still cyclic.

Calling `a.run()` before `slot.set(b)` fails at runtime. If `B.execute()` unconditionally calls `previous.run()`, the A → B → A → B call loop runs forever and eventually triggers `StackOverflowError`. Lazy provides no stopping condition for the business flow.

## 5. Provider: Changes When Dependencies Are Fetched, but Who Is Responsible?

A **Provider** is an abstraction that supplies or looks up a dependency when `get()` is called. In plain Java, we can use `Supplier<T>` as a simple provider. DI containers may offer their own provider types tied to scopes, configuration, or lifecycle management.

Points to distinguish:

| Mechanism | What it typically changes | What it **does not** automatically guarantee |
| --- | --- | --- |
| Direct constructor injection | Requires a valid instance when the consumer is constructed | Does not fix architecture or lifecycle policy on its own |
| Setter injection | Allows adding/swapping a dependency after consumer creation | Does not remove back-references or guarantee readiness |
| Lazy dependency | Defers initialization/retrieval until use | Does not necessarily cache, does not break cycles |
| Provider / factory | Turns getting or creating a dependency into an explicit contract | Does not guarantee proper scope or remove business cycles |

Example of a provider with a clear purpose and **no cycle**: each file upload needs a fresh processing session.

~~~java
import java.util.Objects;
import java.util.function.Supplier;

interface UploadSession extends AutoCloseable {
    void send(byte[] data);
    @Override
    void close();
}

final class UploadService {
    private final Supplier<UploadSession> sessions;

    UploadService(Supplier<UploadSession> sessions) {
        this.sessions = Objects.requireNonNull(sessions);
    }

    void upload(byte[] bytes) {
        Objects.requireNonNull(bytes, "bytes");
        try (UploadSession session = sessions.get()) {
            Objects.requireNonNull(session, "session").send(bytes);
        }
    }
}
~~~

Here, the provider supports **per-operation scope**: `UploadService` can be long-lived, while `UploadSession` is created and closed within each `upload` call. That is a lifecyle-meaningful reason to use a provider. For the program to work properly, the injected factory must return a fresh session or one with appropriate ownership; it must not return a shared object only for each request to close it.

Conversely, if `A` is injected with `Provider<B>` merely so B can be constructed with `A`, we have only **deferred access to B** without explaining why A and B need each other. Never turn providers into a **global service locator** so classes can look up anything at will: that hides dependencies and pushes wiring decisions into business code.

## 6. When Is a Cycle Truly Dangerous?

Not every cycle carries the same risk. Examine a cycle through four questions:

1. **A cycle of what?** Is this a cycle between constructors, between source modules, or merely a data back-reference?
2. **When is the object complete?** Can anything observe the service before setters/providers finish?
3. **Is there a runtime stopping condition?** Is A calling B then B calling A a one-time callback, or infinite recursion?
4. **Do lifetimes conflict?** Does a singleton retain a request-scoped object, or does a provider return a closeable resource nobody manages?

Common consequences:

| Symptom | Likely root cause | Why injection tricks are not enough |
| --- | --- | --- |
| Container reports circular dependency / fails to build beans | Required constructor cycle | Setters/lazy may defer it while bidirectional coupling remains |
| `NullPointerException` or uninitialized-state error | Object used before setter runs | Splitting creation and configuration opens an intermediate invalid window |
| `StackOverflowError` in a use case | Unbounded A → B → A call chain | Lazy/provider only changes instance retrieval, not call logic |
| Same dependency unexpectedly created many times | `Supplier`/provider creates an instance per `get()` | Explicit caching and scope rules are needed |
| Tests pass with container, but `new Service()` fails | Dependencies hidden in fields/providers and config | Explicit constructors or dedicated factories make tests easy to build |
| Resource closed too early or leaked | Unclear ownership when supplied by a provider | Must establish ownership and `close()` responsibility |
| Small change in B breaks A, which ripples back to B | Services share responsibilities or know too much about each other | Boundaries need refactoring, not a different injection style |

**Never treat successful container startup as proof of a sound graph.** A container may support proxies, deferred lookups, or certain circular references via configuration; technical success during instantiation does not mean business relationships are clear.

## 7. Fixing the Root Cause: Cutting Unnecessary Dependency Edges

A common scenario:

- `OrderService` creates orders and wants to record an audit entry.
- `AuditService` wants to look up order details, so it references `OrderService` back.

Initial diagram:

~~~mermaid
flowchart LR
    Order["OrderService"] --> Audit["AuditService"]
    Audit --> Order
~~~

This cycle often stems from `AuditService` receiving **too much access**: it only needs a few order attributes yet receives the entire `OrderService`. If `OrderService` already has those data when creating the order, pass them directly in the audit call:

~~~mermaid
flowchart LR
    Root["Composition root"] --> Store["OrderStore"]
    Root --> Audit["AuditTrail"]
    Root --> Order["OrderService"]
    Order --> Store
    Order --> Audit
    Audit -.-> Event["OrderPlaced: event data"]
    Order -.->|"passes data"| Event
~~~

Refactoring steps:

1. Identify **the exact reason** `AuditService` needs `OrderService`.
2. If it only needs order ID, amount, and timestamp, define a data value like `OrderPlaced`.
3. Have `OrderService` call `audit.record(event)`, passing **the required data** as an argument.
4. `AuditTrail` does not reference `OrderService`; the audit implementation can write to logs/files/DB without accessing the whole use case.
5. Wire the independent ports at the composition root and pass them into `OrderService`'s constructor.

This addresses the **root cause**: a collaborator depending back on its consumer solely to fetch already-available data. If audit genuinely needs to query long-term state, extract a **small read port** (such as `OrderLookup`) implemented by a separate adapter used by both services, rather than letting audit depend back on the whole service.

### Other Refactoring Patterns

| Initial dependency cycle | How to revisit responsibilities |
| --- | --- |
| A calls B to do work; B calls A to fetch a little info | Pass data via method parameters, or extract a small query port |
| A and B call back and forth to orchestrate a flow | Lift coordination sequence into a third service/use case; A and B perform independent steps |
| A and B share duplicate business rules | Extract a shared policy/service used by both |
| A depends on B only to report status | Design a callback/event with clear contracts, ownership, and termination conditions; avoid hidden back-references |
| B needs a per-request object while A lives for the application | Pass request data as arguments, or inject a factory/provider for **a genuine scope need** |

Renaming classes or creating an interface pointing back to A **does not eliminate the cycle**. Re-trace edge paths after refactoring: if A → B → InterfaceOfA → A, the logical cycle still exists.

## 8. Plain Java Practice: Acyclic Graph, Explicit Dependencies

Below is a complete Java 17+ program for the order-placement and audit example. `OrderService` does not create adapters itself, and `AuditTrail` holds no back-reference to `OrderService`. The composition root creates the independent dependencies and passes them to constructors.

Save the entire snippet to `Main.java`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record Order(String id, long amountInCents) {
    Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}

// Event value holding sufficient data for audit.
record OrderPlaced(
        String orderId,
        long amountInCents,
        Instant occurredAt) {}

interface OrderStore {
    void add(Order order);
}

interface AuditTrail {
    void record(OrderPlaced event);
}

final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void add(Order order) {
        Objects.requireNonNull(order, "order");
        if (orders.putIfAbsent(order.id(), order) != null) {
            throw new IllegalArgumentException(
                    "Order ID already exists: " + order.id());
        }
    }

    boolean contains(String id) {
        return orders.containsKey(id);
    }
}

final class InMemoryAuditTrail implements AuditTrail {
    private final List<OrderPlaced> events = new ArrayList<>();

    @Override
    public void record(OrderPlaced event) {
        events.add(Objects.requireNonNull(event, "event"));
    }

    List<OrderPlaced> events() {
        return List.copyOf(events);
    }
}

// Business service receiving collaborators via constructor.
final class OrderService {
    private final OrderStore store;
    private final AuditTrail audit;
    private final Clock clock;

    OrderService(OrderStore store, AuditTrail audit, Clock clock) {
        this.store = Objects.requireNonNull(store, "store");
        this.audit = Objects.requireNonNull(audit, "audit");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    void place(Order order) {
        Objects.requireNonNull(order, "order");
        store.add(order);
        audit.record(new OrderPlaced(
                order.id(),
                order.amountInCents(),
                clock.instant()));
    }
}

// Composition root: no setter, lazy, or provider needed to hide cycles.
public class Main {
    public static void main(String[] args) {
        InMemoryOrderStore store = new InMemoryOrderStore();
        InMemoryAuditTrail audit = new InMemoryAuditTrail();

        OrderService service =
                new OrderService(store, audit, Clock.systemUTC());

        service.place(new Order("ORD-001", 125_000));

        System.out.println("Saved: " + store.contains("ORD-001"));
        System.out.println("Audit event count: " + audit.events().size());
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
Saved: true
Audit event count: 1
~~~

### What Graph Was Built?

- `Main` creates `InMemoryOrderStore` and `InMemoryAuditTrail` first.
- `Main` passes them, along with a `Clock`, into `OrderService`'s constructor.
- When placing an order, `OrderService` calls `store.add(order)` and sends an `OrderPlaced` **data value** to `audit.record(event)`.
- `InMemoryAuditTrail` does not need to know `OrderService` or call back into it.

Key edges:

~~~text
OrderService --> OrderStore
OrderService --> AuditTrail
OrderService --> Clock

InMemoryOrderStore implements OrderStore
InMemoryAuditTrail implements AuditTrail
~~~

This is a straightforward wiring graph: every dependency can be created before creating `OrderService`. With **constructor injection**, required dependencies are explicit and can be checked for `null` right at construction time.

**Example limitations:** if `store.add` succeeds while `audit.record` fails, the order is saved yet the audit entry is missing. Eliminating the dependency cycle **does not automatically solve** atomicity or event reliability. Real systems may need transactions, outbox patterns, or appropriate retries. Also, `HashMap` and `ArrayList` illustrate a single-threaded app; sharing across concurrent requests requires thread safety, proper scope, and persistence.

## 9. Testing Behavior Without a DI Container

Once the cycle is cut at responsibility boundaries, testing the service does not require building an entire complex graph. We can pass fakes into the constructor and observe only the relevant calls.

Create `OrderServiceTest.java` in the same directory as `Main.java`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public class OrderServiceTest {
    public static void main(String[] args) {
        List<String> calls = new ArrayList<>();
        List<OrderPlaced> recorded = new ArrayList<>();

        OrderStore store = order -> calls.add("save:" + order.id());

        AuditTrail audit = event -> {
            calls.add("audit:" + event.orderId());
            recorded.add(event);
        };

        Instant fixed = Instant.parse("2026-01-01T00:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        OrderService service = new OrderService(store, audit, clock);
        service.place(new Order("TEST-001", 50_000));

        if (!calls.equals(List.of(
                "save:TEST-001", "audit:TEST-001"))) {
            throw new AssertionError("Wrong call order: " + calls);
        }

        if (recorded.size() != 1
                || !recorded.get(0).equals(
                        new OrderPlaced("TEST-001", 50_000, fixed))) {
            throw new AssertionError("Wrong audit event");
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

Expected output: `PASS`.

The test confirms that the service saves the order before recording the audit and emits accurate event data, with time controlled via `Clock.fixed`. It needs no database, email server, DI framework, or reflection. This test does not verify data durability or that a real audit adapter writes reliably under infrastructure failures; those requirements must be tested at the corresponding integration level.

## 10. When Lazy or Provider Remains a Good Choice

Do not turn every lazy/provider into a direct constructor dependency solely out of fear of cycles. They solve real needs when used for the right reasons.

**Lazy is useful when:**

- An object is expensive to create and only certain execution paths need it, such as a document parser used only when a special feature is enabled.
- There is a requirement to defer I/O or resource startup until a defined moment.
- Computing or creating an object only makes sense when the user invokes the relevant feature.

Document whether the value is cached once or recreated, how creation failures are handled, and who is responsible for closing resources.

**A provider or factory is useful when:**

- A long-lived service must create a short-lived collaborator **per request/task**.
- An object depends on **runtime-only data**, such as a session ID or per-job configuration.
- Conditional creation belongs to an explicitly typed factory rule.

A genuine provider is passed to the consumer via constructor and clearly defines whether `get()` returns a fresh object or a scoped object. Per-request creation **differs from** using a provider to look up the consumer itself and form a cycle.

**Setters are useful when:** a configuration is genuinely optional or mutable after construction, and the API clearly models pre- and post-configuration states. If a collaborator is mandatory for all business methods, constructor injection is generally clearer.

### Two Decision Questions

1. **If we remove setters/lazy/providers and redesign data flow, does the A ↔ B relationship actually need to exist?** If not, refactor responsibilities and remove the unnecessary edge.
2. **If the relationship is still needed, does the chosen technique guarantee initialization contracts, stopping conditions, scope, concurrency, and ownership?** If you cannot explain those guarantees, the wiring may just be deferring failures to runtime.

## 11. Checklist for Inspecting Cycles in an Object Graph

When spotting an A → B → A cycle or a longer cycle, proceed in order:

1. **Draw required dependency edges:** state clearly who needs whom to build a complete instance; do not count standalone method calls as constructor dependencies.
2. **Mark source cycles and runtime cycles separately:** a wiring cycle is not necessarily recursing infinitely; a call cycle can also happen without a constructor cycle.
3. **Find the intent of each edge:** which capability of B does A truly need? Does B only need a piece of data A already holds?
4. **Propose new boundaries:** pass data via methods, extract a read port, lift orchestration to a higher-level use case, or extract a shared policy.
5. **Redraw the graph after refactoring:** verify required dependencies now have a valid creation order at the composition root.
6. **Keep constructors explicit for required collaborators:** validate against `null` rather than leaving half-built objects to setters.
7. **Use lazy/providers only for practical reasons:** document caching, creation timing, scope, error handling, and who closes resources.
8. **Test services with fakes:** verify orchestration and data passed across contracts without booting all infrastructure.
9. **Test real wiring at the appropriate level:** test adapters, lifecycle, I/O errors, and consistency if required by the use case.
10. **Evaluate DI container techniques after understanding the graph:** automated container wiring does not substitute for fixing flawed dependency relationships.

### Self-Check

**Scenario A:** A depends on `Supplier<B>`, and B depends on A. A calls `supplier.get()` inside its constructor. Has lazy solved the cycle?

**Not yet.** A still demands B during construction, losing the benefit of deferral. If B needs a complete A, the initialization problem persists; if the supplier is populated later, unready-state risk is added.

**Scenario B:** A and B are constructed empty, then `a.setB(b)` and `b.setA(a)` are called. Can we conclude the code is good because it runs?

**No.** Wiring both references does not prove the cycle is necessary, safe during wiring, or has a stopping condition when calling back and forth.

**Scenario C:** A singleton `JobScheduler` receives `Supplier<JobContext>` to create a fresh context per job, with no dependency edge from `JobContext` back to the scheduler. Is there a cycle problem?

**Not from this description.** This is an appropriate provider pattern when the factory ensures each job receives a properly scoped context that is released on time.

**Scenario D:** `AuditTrail` needs an order's ID and total amount, yet receives the entire `OrderService` to look them up. What is the simple fix?

Pass an immutable `OrderPlaced` into `audit.record(event)`, or have audit depend on a small read port if genuine querying is needed. That removes audit's need to know the whole use case.

**Scenario E:** Constructor cycles have been removed, yet `A.run()` calls `B.run()` and `B.run()` unconditionally calls `A.run()`. Is the problem solved?

**No.** The construction graph may be valid, yet execution still recurses infinitely. Fix the stopping condition or orchestration responsibility.

## Takeaways

**Setters, lazy, and providers can change *when* a dependency is created or supplied, but they do not change *why* two components depend on each other.** If they were added merely to get past a cycle, prioritize finding the unnecessary edge in the graph: pass data instead of back-referencing an entire service, extract a small contract, or lift orchestration into an independent use case. When graph boundaries are clear, **constructor injection** and a **composition root** in plain Java are easier to test, and DI containers, scopes, and lifecycles are introduced for genuine needs.
