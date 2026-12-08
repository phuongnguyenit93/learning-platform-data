# Distinguishing Creating a New Dependency from Mutating State on a Shared Instance

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **creating a new dependency instance** from **calling a method that mutates state** on an existing dependency.
- Inspect an object graph to determine whether two consumers use **the same instance** or two distinct instances, even when both accept the same interface.
- Explain why creating more **consumers** does not necessarily create more **dependencies**, and why passing a dependency via a constructor does not automatically determine its scope.
- Recognize the risks when a shared service holds per-request state, or when a stateful dependency is accidentally shared.
- Choose creation sites, sharing boundaries, configuration update strategies, and resource-closing responsibilities in **plain Java** before working with a DI container.

This lesson sits in the **Lifecycle and Scopes** chapter of **Dependency Injection (DI)** and **Inversion of Control (IoC)**. DI separates *using* a dependency from *creating and wiring* it; to realize that benefit in practice, we must also know **which instance is passed into each consumer** and **how long state on that instance lives**.

## 1. Three Easily Confused Concepts

In Java, distinguish three events:

1. **Creating an instance:** `new CounterGenerator("WEB")` creates an object with its own identity and its own initial state.
2. **Sharing an instance:** passing the same `generator` reference to multiple consumers. Those consumers access **the same object**, so they can observe changes made to that object.
3. **Mutating state:** calling `generator.changePrefix("APP")` or `generator.nextCode()` updates fields inside **the existing object**. These calls do not create additional `CounterGenerator` instances.

A variable holds a **reference**, not an automatic copy of the object. Assigning `another = generator` or passing `generator` through a constructor copies only **the reference value**; two variables can point to a single instance.

```java
CounterGenerator first = new CounterGenerator("WEB");
CounterGenerator alias = first;                    // Same instance
CounterGenerator second = new CounterGenerator("WEB"); // Different instance

System.out.println(first == alias);  // true
System.out.println(first == second); // false
```

This snippet uses the `CounterGenerator` class defined fully in Section 3. For ordinary Java objects, the `==` operator on two references checks **whether they share the same object identity**. Two distinct instances can have identical contents, the same type, and return identical outputs, yet `first == second` is still `false`.

### How Do Creating New and Mutating State Differ?

| Action | Instance identity | State | Who is affected? |
| --- | --- | --- | --- |
| `new CounterGenerator("WEB")` | Creates a **new** identity | Initializes a new counter and prefix | Only code handed the new reference |
| `CounterGenerator alias = existing` | **Does not create anew** | Preserves existing state | Both `alias` and `existing` see the same instance |
| `new OrderService(existing)` | Creates a **new consumer** | Dependency `existing` keeps its identity | The new consumer shares `existing` with older consumers passed the same reference |
| `existing.nextCode()` | **Does not create a new `CounterGenerator`** | Counter increments on the current instance | Every consumer using that instance sees subsequent numbers |
| `existing.changePrefix("APP")` | **Does not create anew** | Prefix on the current instance changes | Every consumer sharing that instance observes the new prefix |

**Note:** a method on a dependency may internally create **other objects**, such as returning a new DTO. What must be distinguished here is the identity of **the injected dependency**: it does not turn into a new instance merely because a method was invoked.

## 2. Problem: Two Ordering Flows Share a Code Generator

Suppose an application has two order-creation flows, `webOrders` and `mobileOrders`. Both need an order-code generation capability, `OrderCodeGenerator`.

An implementation `CounterGenerator` maintains two pieces of state:

- `counter`: the generated sequence number, incremented on each `nextCode()` call;
- `prefix`: the code prefix, which can be updated via `changePrefix(...)`.

If both consumers share one generator, the counter is shared. Changing the prefix in one place also changes the prefix observed by the other consumer. If the two consumers receive **two independent generators**, each counter and prefix has separate state.

In production, order codes must guarantee uniqueness across multiple threads, multiple processes, and after application restarts. The in-memory counter below **is strictly a learning example about identity and state**, not a production ID generation mechanism.

### Two Different Object Graphs

**Sharing one dependency:**

```mermaid
flowchart LR
    W["webOrders : OrderService"] -->|"generator"| G["generator A : CounterGenerator<br/>prefix=WEB, counter=0"]
    M["mobileOrders : OrderService"] -->|"generator"| G
```

Here there are **two `OrderService` instances**, yet only **one `CounterGenerator` instance**. Changing `prefix` or incrementing `counter` mutates the state of node `generator A` in the graph; it **adds no new node**, nor does it alter the reference edges from the two services.

**Each consumer has its own dependency:**

```mermaid
flowchart LR
    W["webOrders : OrderService"] --> A["generator A : CounterGenerator<br/>prefix=WEB, counter=0"]
    M["mobileOrders : OrderService"] --> B["generator B : CounterGenerator<br/>prefix=WEB, counter=0"]
```

The second graph has **two generator instances**. They start with identical values yet are independent in identity and state. When one generator increments its counter, the other does not increment alongside it.

That is why you must draw the **runtime instance graph**, rather than reading only the class diagram `OrderService → OrderCodeGenerator`. The type diagram can look identical in both cases; the difference lies in **which concrete objects are wired together**.

## 3. Complete Java Example: Sharing, Mutating State, and Creating New Instances

Save the entire snippet below into **`Main.java`**. The program uses plain Java (JDK 8 or higher), with no DI container or external libraries.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

// Contract that OrderService actually needs.
interface OrderCodeGenerator {
    String nextCode();
}

// Provider holding state: counter and prefix.
final class CounterGenerator implements OrderCodeGenerator {
    private final AtomicInteger counter = new AtomicInteger();
    private volatile String prefix;

    CounterGenerator(String initialPrefix) {
        changePrefix(initialPrefix);
    }

    @Override
    public String nextCode() {
        // AtomicInteger increments the counter safely across threads.
        int number = counter.incrementAndGet();
        return prefix + "-" + number;
    }

    // Illustrates mutating state on the SAME existing instance.
    void changePrefix(String newPrefix) {
        Objects.requireNonNull(newPrefix, "newPrefix");
        if (newPrefix.trim().isEmpty()) {
            throw new IllegalArgumentException("prefix must not be blank");
        }
        prefix = newPrefix;
    }
}

// Consumer needs only the contract; does not instantiate generator itself.
final class OrderService {
    private final OrderCodeGenerator generator;

    OrderService(OrderCodeGenerator generator) {
        this.generator = Objects.requireNonNull(generator, "generator");
    }

    String createOrder() {
        return generator.nextCode();
    }
}

// Composition root: decides whether to share or create independent instances.
public class Main {
    public static void main(String[] args) {
        // Scenario A: one generator, two OrderService instances.
        CounterGenerator shared = new CounterGenerator("WEB");
        OrderService webOrders = new OrderService(shared);
        OrderService mobileOrders = new OrderService(shared);

        System.out.println("A1: " + webOrders.createOrder());
        System.out.println("A2: " + mobileOrders.createOrder());

        shared.changePrefix("APP"); // Mutates only shared's state.
        System.out.println("A3: " + webOrders.createOrder());
        System.out.println("A4: " + mobileOrders.createOrder());

        // Scenario B: two generators created via two new calls.
        CounterGenerator first = new CounterGenerator("WEB");
        CounterGenerator second = new CounterGenerator("WEB");
        OrderService firstOrders = new OrderService(first);
        OrderService secondOrders = new OrderService(second);

        System.out.println("B1: " + firstOrders.createOrder());
        System.out.println("B2: " + secondOrders.createOrder());

        first.changePrefix("MOBILE"); // Does not change second's state.
        System.out.println("B3: " + firstOrders.createOrder());
        System.out.println("B4: " + secondOrders.createOrder());

        System.out.println("Same generator instance? " + (first == second));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output when run sequentially:

```text
A1: WEB-1
A2: WEB-2
A3: APP-3
A4: APP-4
B1: WEB-1
B2: WEB-1
B3: MOBILE-2
B4: WEB-2
Same generator instance? false
```

### Interpreting Each Output Group

**Group A — shared instance:**

1. `shared = new CounterGenerator("WEB")` creates **one** dependency, `counter = 0`.
2. Two `new OrderService(shared)` calls create **two consumers**, yet both hold **the same `shared` reference**.
3. `webOrders.createOrder()` increments `shared`'s `counter` to 1, returning `WEB-1`; `mobileOrders.createOrder()` increments it further to 2, returning `WEB-2`.
4. `shared.changePrefix("APP")` updates **the same object**; both consumers use prefix `APP` from the next call onward. The counter **is not reset**: results continue as `APP-3` and `APP-4`.

**Group B — two instances:**

1. Two `new CounterGenerator("WEB")` calls create two independent objects; each has `counter = 0`.
2. Despite both accepting `OrderCodeGenerator`, `firstOrders` and `secondOrders` receive **two different references**. Both initial generations yield `WEB-1`.
3. `first.changePrefix("MOBILE")` modifies only `first`. Subsequent results are `MOBILE-2` and `WEB-2`.
4. `first == second` evaluates to `false`, confirming the two objects have different identities.

From these results, **equal values do not prove two references point to the same object**, and **changing values do not prove a new object was created**.

## 4. Creating a New Consumer Does Not Refresh Its Retained Dependency

In the example, consider another case:

```java
CounterGenerator generator = new CounterGenerator("WEB");
OrderService one = new OrderService(generator);
OrderService two = new OrderService(generator);
```

Two `new OrderService(...)` calls only create **two `OrderService` instances**. Their constructors receive an **already existing** dependency. If `one.createOrder()` returns `WEB-1`, `two.createOrder()` will return `WEB-2` because both call `generator`.

Conversely:

```java
OrderService one = new OrderService(new CounterGenerator("WEB"));
OrderService two = new OrderService(new CounterGenerator("WEB"));
```

Each `new CounterGenerator(...)` inside the constructor call creates **a new dependency**. Both services will generate the initial code `WEB-1` in this local counter example.

Both approaches are **constructor injection**: the consumer receives its dependency from outside. The difference is that **the composition root decides whether to share or create separate instances**; the injection technique itself does not decide that.

### Another Misconception: Resetting State Is Not Creating Anew

If `CounterGenerator` had a `reset()` method setting the counter back to 0, calling `shared.reset()` still **preserves the identity** of `shared`. Every consumer referencing `shared` continues seeing that single object, now with reset state. Conversely, `shared = new CounterGenerator("WEB")` only reassigns **the reference variable `shared`**; previously constructed `OrderService` instances **still hold references to the old generator**, unless they themselves are rewired or designed to swap dependencies.

Example:

```java
CounterGenerator original = new CounterGenerator("WEB");
OrderService existing = new OrderService(original);

CounterGenerator replacement = new CounterGenerator("APP");
// 'existing' still uses 'original', because its constructor received the old reference.
OrderService newlyWired = new OrderService(replacement);
```

**Reassigning a local variable, mutating an object's state, and replacing the dependency held by a consumer are three different operations.** The `private final` field in `OrderService` prevents the service's `generator` reference from being reassigned after construction, yet does not stop `CounterGenerator` itself from mutating internal state.

## 5. Why Is Shared State Both Useful and Dangerous?

**Intentional sharing** can fit when multiple consumers need to observe a single shared source of information, such as an in-process metrics counter or a connection client designed for reuse. Yet if a dependency holds data belonging to one user or one request, sharing can cause corruption.

| Shared state | Can be desirable when... | Can be wrong when... |
| --- | --- | --- |
| Aggregate metrics counter | All consumers contribute to one total metric | Each user needs an independent counter but they get merged |
| Shared cache | Cache keys cleanly isolate tenant/user data, with valid TTL and concurrency policies | Cache uses context-lacking keys that expose user data |
| Connection client | Client safely supports sharing and the creator manages closing | Client holds per-request mutable session state yet is held by a long-lived service |
| Live configuration | Dynamic config updates, consistent reading, and monitoring are required | One config change unexpectedly alters behavior for all in-flight requests |
| `currentUser` or `currentOrder` | Kept inside an **object genuinely scoped per request**, not shared | Placed in a field of a singleton serving many concurrent requests |

### Anti-Pattern Example: A Shared Service Holding Request Data

```java
// Dangerous design example when this instance is shared across requests.
final class UnsafeCheckoutService {
    private String currentCustomer;

    void setCurrentCustomer(String customer) {
        this.currentCustomer = customer;
    }

    String checkout() {
        return "Processing for " + currentCustomer;
    }
}
```

If request A calls `setCurrentCustomer("A")`, and request B calls `setCurrentCustomer("B")` before A calls `checkout()`, A may wrongly process customer B. Synchronizing individual setter or getter calls **is unlikely to be enough**, because the entire “select customer then checkout” sequence must remain consistent.

A simpler design is **passing data on the call itself**:

```java
final class CheckoutService {
    String checkout(String customerId) {
        return "Processing for " + customerId;
    }
}
```

Here, request data lives in the call's parameters and local variables, not in a shared field. If there is a more complex `CheckoutContext` object, it can be created **separately per request** and passed into the method. This is per-operation data, not necessarily a dependency that belongs in a DI container.

## 6. Thread Safety Does Not Mean Scope Is Bug-Free

In `CounterGenerator`, we used two techniques:

- `AtomicInteger` makes `incrementAndGet()` update **the counter alone** atomically across multiple threads.
- `volatile String prefix` ensures threads see updates to the `prefix` reference according to Java's memory guarantees.

Yet those two measures **do not turn the entire operation into a single transaction** spanning reading the prefix and incrementing the counter. When `changePrefix(...)` runs concurrently with `nextCode()`, a generated code may pair the old or new prefix depending on execution timing. If business logic requires a configuration change to take effect in lockstep with a specific counter boundary, stronger consistency must be designed.

And even when state updates are **thread-safe**, shared state can still be **wrong for business logic**. An `AtomicReference<String> currentCustomer` does not make sharing `currentCustomer` across multiple users valid; it merely governs how that value is read/written.

**Scope decides who shares an instance. Thread safety decides how threads access state.** Both must be examined, and neither substitutes for the other.

If the prefix is fixed configuration for a run, make it `final` and remove `changePrefix(...)`; when configuration must change, create a new instance and wire new consumers intentionally. If the prefix truly must change while the application is running, define **the configuration update contract and its impact on in-flight requests** before adding a setter to a shared dependency.

## 7. Scope in Plain Java vs. in a DI Container

A scope defines the rule for **creating anew or reusing** an instance within a specific boundary. In plain Java, this rule emerges from `new` calls, reference variables, factories, and wiring sites. When moving to a DI container, many rules can be declared via configuration, yet the essence remains **which instance reaches which consumer**.

| Scope by intent | Plain Java scenario | What to understand |
| --- | --- | --- |
| **Application-wide shared** | Create `shared` once in `Main`, pass to multiple services | All consumers can observe shared state; define thread safety and closing ownership |
| **One dependency per consumer** | Each time a service is created, also create `new CounterGenerator(...)` | Both consumers have separate state, even though built from the same class |
| **One instance per request** | Request entry point creates context or appropriate dependency and passes it along the flow | Do not let long-lived consumers keep references to finished requests |
| **One resource per operation** | Factory `open()` creates/leases a session; closed once finished | Do not retain closed sessions in shared fields |

Terms such as **singleton**, **request-scoped**, and **prototype/transient** are common names when learning DI containers, yet exact semantics vary by framework. For instance, a dependency declared *prototype* is not necessarily recreated **on every method call** of a singleton: if the framework resolves the prototype once when building the singleton and injects it via constructor, the singleton still keeps **the received instance**. Getting a fresh instance per operation normally requires a factory/provider or an appropriately activated scope.

### Timeline: Reusing an Instance Does Not Change It After Each Operation

```mermaid
sequenceDiagram
    participant Root as Main / composition root
    participant A as webOrders
    participant B as mobileOrders
    participant G as generator A
    Root->>G: new CounterGenerator("WEB")
    Root->>A: new OrderService(generator A)
    Root->>B: new OrderService(generator A)
    A->>G: nextCode()
    G-->>A: WEB-1
    B->>G: nextCode()
    G-->>B: WEB-2
    Root->>G: changePrefix("APP")
    Note over G: Same instance, prefix changes to APP
    A->>G: nextCode()
    G-->>A: APP-3
    B->>G: nextCode()
    G-->>B: APP-4
```

The diagram shows that `changePrefix()` only mutates **state** on `generator A`, adds no new object, and never swaps the `generator` reference held by the two services.

## 8. When Should You Inject a Factory Instead of a Concrete Instance?

If business logic needs **a new object for every operation**, do not assume simply setting a scope on the constructor is enough. You can express the requirement explicitly with a **narrow-contract factory**.

The following example needs a fresh report export session on every `export(...)` call:

```java
interface ReportSession extends AutoCloseable {
    void write(String text);

    @Override
    void close();
}

interface ReportSessionFactory {
    ReportSession open(String reportId);
}

final class ReportService {
    private final ReportSessionFactory factory;

    ReportService(ReportSessionFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory, "factory");
    }

    void export(String reportId, String text) {
        try (ReportSession session = factory.open(reportId)) {
            session.write(text);
        }
    }
}
```

Here, `ReportService` receives a **stable factory** via its constructor. `ReportSession` has a short lifetime, opened during the operation and closed via `try-with-resources`. The contract must state clearly whether each `open()` returns **an independent session** or **a pooled handle**; the name `Factory` alone does not guarantee creating a new object on every call.

For openable/closeable resources, distinguish:

- **Who creates or issues the resource?** It may be the composition root, a factory, or a pool.
- **Who owns and is allowed to close it?** It may be the caller receiving the session or pool-management infrastructure; there must be an explicit contract.
- **Who holds the reference and for how long?** A shared service must never hold a closed session or another request's session.

For `OrderCodeGenerator` in Section 3, creating a new counter per request **is not necessarily the right choice**: the counter would reset to 1 and codes could collide. A factory should only be chosen when **business semantics demand independent instances**, not as a blanket rule for every stateful dependency.

## 9. Testing Identity and State in Plain Java

We can test the difference between **sharing** and **creating anew** without relying on timing or a DI container. The test below also uses a fake to prove `OrderService` only invokes the `OrderCodeGenerator` contract, rather than creating a concrete implementation itself.

Save **`InstanceScopeCheck.java`** alongside `Main.java`:

```java
public class InstanceScopeCheck {
    static final class RecordingGenerator implements OrderCodeGenerator {
        int calls;

        @Override
        public String nextCode() {
            calls++;
            return "FAKE-" + calls;
        }
    }

    public static void main(String[] args) {
        // 1. Two consumers share the same dependency.
        CounterGenerator shared = new CounterGenerator("WEB");
        OrderService first = new OrderService(shared);
        OrderService second = new OrderService(shared);

        if (!"WEB-1".equals(first.createOrder())
                || !"WEB-2".equals(second.createOrder())) {
            throw new AssertionError("Shared counter was not shared");
        }

        shared.changePrefix("APP");
        if (!"APP-3".equals(second.createOrder())
                || !"APP-4".equals(first.createOrder())) {
            throw new AssertionError("State change not reflected across both consumers");
        }

        // 2. Two independent dependencies have separate state.
        CounterGenerator a = new CounterGenerator("WEB");
        CounterGenerator b = new CounterGenerator("WEB");
        if (a == b) {
            throw new AssertionError("Two new calls must not yield the same instance");
        }

        OrderService serviceA = new OrderService(a);
        OrderService serviceB = new OrderService(b);
        if (!"WEB-1".equals(serviceA.createOrder())
                || !"WEB-1".equals(serviceB.createOrder())) {
            throw new AssertionError("Separate counters did not start independently");
        }

        a.changePrefix("MOBILE");
        if (!"MOBILE-2".equals(serviceA.createOrder())
                || !"WEB-2".equals(serviceB.createOrder())) {
            throw new AssertionError("State of the two generators was not independent");
        }

        // 3. Fake proves consumer uses only the injected contract.
        RecordingGenerator fake = new RecordingGenerator();
        OrderService tested = new OrderService(fake);
        if (!"FAKE-1".equals(tested.createOrder()) || fake.calls != 1) {
            throw new AssertionError("Consumer did not invoke dependency as expected");
        }

        System.out.println("PASS: distinguished shared instance, new instance, and state");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java InstanceScopeCheck.java
java InstanceScopeCheck
```

This test deliberately **avoids calling `System.identityHashCode(...)`** to assert identity: identity hash codes can collide across distinct instances. `a == b` tells whether two variables point to the same object; outputs `WEB-1`, `APP-3` reveal **observable behavior from state**. The two checks complement each other.

## 10. Checklist When Deciding Between Creating New and Sharing

When adding a dependency to the object graph, answer in order:

1. **Is this a collaborator or just per-call data?** Request data typically belongs in method parameters or DTOs rather than fields of a shared service.
2. **Does the dependency have state?** If so, which state updates across calls, and does that state belong to a user, request, transaction, or the whole application?
3. **Do multiple consumers hold the same instance?** Draw edges to **actual instance nodes**, not just interface names.
4. **If state is updated, which consumers observe it?** Determine what boundary a configuration change or counter increment affects.
5. **If independent state is required, where must `new` happen?** The composition root, request boundary, or a factory? Does creating another consumer imply creating another dependency in current code?
6. **Are there concurrent calls?** Do state operations require synchronization, immutability, or avoiding sharing altogether?
7. **Does the dependency own closeable resources?** Who owns them and when are they closed, especially for shared clients or per-request sessions?
8. **When scaling to a DI container, which scope matches reality?** Is that configuration resolved when creating the consumer or on each operation?
9. **Can both shared and separate scenarios be tested in plain Java?** If difficult, check whether creation/wiring truly resides in the composition root.

### Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Calling `new OrderService(shared)` twice gives two generators.” | There are only two consumers. The `shared` dependency remains one instance. |
| “Different return values mean the dependency is a different instance.” | The same instance can increment a counter or change state to return different outputs. |
| “Two instances returning the same value means they are the same object.” | Two separate instances can have identical initial state, such as both returning `WEB-1`. |
| “`final` makes a dependency immutable.” | `final` only locks the field reference, not mutable state inside the referenced object. |
| “`AtomicInteger` makes a shared dependency right for any business rule.” | It makes incrementing the counter safe; it does not address data isolation or scope rules. |
| “Setting prototype scope means every method call gets a new object.” | Resolution is usually tied to injection time; creating per call requires an explicit provisioning mechanism. |
| “You need a DI container to manage scopes.” | Plain Java manages them through `new`, references, and factories; containers automate the chosen rules. |

## 11. Practice Exercise

Given the snippet (assuming classes from `Main.java` already exist):

```java
CounterGenerator generator = new CounterGenerator("SHOP");
OrderService serviceA = new OrderService(generator);
OrderService serviceB = new OrderService(generator);

String code1 = serviceA.createOrder();
generator.changePrefix("VIP");
String code2 = serviceB.createOrder();

CounterGenerator other = new CounterGenerator("SHOP");
OrderService serviceC = new OrderService(other);
String code3 = serviceC.createOrder();
```

Answer before checking the hints:

1. How many `OrderService` instances and how many `CounterGenerator` instances exist?
2. What are `code1`, `code2`, `code3` respectively, if calls run sequentially?
3. Does `changePrefix("VIP")` create a new dependency or swap `serviceA`'s dependency?
4. If an application runs across multiple processes, does creating one shared `CounterGenerator` in **a single JVM** guarantee system-wide unique order codes?
5. If `prefix` should **never change** during a generator's lifetime, how should the API be changed?

**Answer hints:** (1) Three `OrderService` instances and two `CounterGenerator` instances; `serviceA` and `serviceB` share one generator. (2) `SHOP-1`, `VIP-2`, `SHOP-1`. (3) Only mutates the old generator's state; both `serviceA` and `serviceB` keep the same reference. (4) No. Each JVM has its own memory; a coordinated/durable ID generation mechanism matching system-wide uniqueness requirements is needed. (5) Use `private final String prefix`, set the value at initialization, and remove `changePrefix(...)`; to use a different prefix, create a new generator and rewire the appropriate consumers.

As you go deeper into DI containers, always verify two independent things: **which instance the container creates/supplies to the consumer**, and **how methods mutate state on that instance**. Only by keeping those two distinct can you choose the right scope, manage lifecycle, and test the effects of sharing objects.
