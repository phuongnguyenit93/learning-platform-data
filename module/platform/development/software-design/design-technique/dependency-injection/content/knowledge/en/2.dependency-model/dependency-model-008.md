# Global Variables, `static` Members, and Shared State

> **Chapter:** Dependency Model  
> **Scope:** Identifying hidden dependencies caused by global variables, `static` members, and shared state; reorganizing them with Dependency Injection (DI), constructor injection, and a composition root in plain Java.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a `static` member from a local variable, an instance variable, and shared state.
2. Explain why a seemingly convenient call to global state can create a **hidden dependency**.
3. Recognize the impact of mutable shared state on testing, concurrency, and lifecycle.
4. Choose appropriate cases for `static`; distinguish `static final` from true immutability.
5. Replace a dependency on `static` state with **constructor injection**, wire at a **composition root**, and test in plain Java.
6. Explain when to use a shared instance and when separate per-request or per-task instances are needed.

## 2. Three Easily Confused Concepts

### 2.1. What Is a Global Variable in Java?

In some languages, a *global variable* is a variable accessible from anywhere in the program. **Java does not have free file-level variables** in the sense of global variables in C. Even so, a broadly accessible `static` field—especially `public static`—can act as **de facto global state**.

For example:

```java
final class AppSettings {
    // A static field belongs to the class, not to an individual AppSettings instance.
    static String currentRegion = "VN";
}

final class ShippingService {
    String calculateRegion() {
        return AppSettings.currentRegion;
    }
}
```

`ShippingService` declares no dependency via its constructor yet relies on `AppSettings.currentRegion`. If any other part of the program modifies that value, the return value of `calculateRegion()` changes too.

> More precisely, a `static` field belongs to a loaded `Class` (typically one copy per class loader). In practical terms for a typical Java application, treat a broadly accessible `static` field as global state within its corresponding scope.

### 2.2. Does `static` Mean Shared Mutable State?

No. `static` indicates that a member belongs to the class, but **does not say whether it can change**.

| Example | Is `static`? | Has shared mutable state? | Remarks |
| --- | --- | --- | --- |
| `static final int MAX_RETRIES = 3;` | Yes | No | Simple constant; usually creates no hidden-dependency issues. |
| `static int nextId = 0;` | Yes | Yes | Multiple places read/write a single counter. |
| `static final AtomicLong COUNTER = new AtomicLong();` | Yes | Yes | `final` fixes the *reference*, yet the counter value still changes. |
| `static String normalize(String value)` | Yes | No, if pure | A pure computational function using no shared state is often appropriate as `static`. |
| `private final List<String> names` | No | Depends on how the object is shared | The list can still be mutated, and multiple consumers using the same instance still share state. |

Pay special attention to these two cases:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

final class Examples {
    // final keeps the reference constant; the List contents can still change.
    static final List<String> EVENTS = new ArrayList<>();

    // Map.of creates an unmodifiable map rejecting mutating operations.
    static final Map<String, String> DEFAULT_HEADERS =
            Map.of("Accept", "application/json");
}
```

Do not assume `final` automatically means immutable data. Nor should you assume every `static` method is dangerous.

### 2.3. Shared State Does Not Have to Be `static`

*Shared state* is data that **multiple places can observe or modify** through a common reference. For example:

```java
final class Cart {
    int itemCount;
}

Cart sameCart = new Cart();
Cart firstReference = sameCart;
Cart secondReference = sameCart;
firstReference.itemCount++;

// secondReference.itemCount is also 1.
```

Here are two references to **the same object**, without using `static`. In Dependency Injection, an instance passed by the composition root into two services is also shared state if that instance holds mutable data.

## 3. When Global State Becomes a Hidden Dependency

Suppose an application generates order IDs using a counter. Initial code:

```java
final class GlobalOrderIds {
    static long nextNumber = 0;

    static String nextId() {
        return "ORD-" + (++nextNumber);
    }
}

final class OrderService {
    String createOrder(String buyer) {
        return GlobalOrderIds.nextId() + ":" + buyer;
    }
}
```

`OrderService`'s signature gives no clue that the service needs an order ID generator. In reality, it depends on:

- The `GlobalOrderIds` class being present and usable.
- The value of `nextNumber` at the moment it is called.
- Whether other parts of the application are reading or modifying that counter.
- How the counter behaves when multiple threads call it concurrently.

That is a **hidden dependency**: conditions determining the outcome lie outside the object's declared inputs and dependencies.

### 3.1. Tests Affected by Execution History

Imagine two independent tests that both instantiate `new OrderService()` and both expect the first order to have ID `ORD-1`. If the first test calls `GlobalOrderIds.nextId()`, the second test may receive `ORD-2`. Results depend on **test execution order**, leftover state from prior tests, and other calls in the same process.

Adding a `reset()` method to zero the counter only treats the symptom in small examples. Resetting can disrupt other code sharing the counter, especially when tests run in parallel.

### 3.2. Results May Be Unsafe With Multiple Threads

The expression `++nextNumber` is a multi-step read-increment-write operation. If multiple threads call it simultaneously, a **race condition** can occur: two threads read the same old value and overwrite each other, causing duplicate IDs or lost increments.

Replacing it with `AtomicLong.incrementAndGet()` makes the increment atomic, yet **solves only part of the concurrency problem**. It does not make the dependency explicit, does not isolate state between tests, and does not by itself enforce uniqueness across multiple processes or application restarts.

### 3.3. Ambiguous Lifecycle and Ownership

If `static` holds an HTTP client, connection, cache, or executor, you must decide who creates and who closes the resource. When many parts can access it globally, responsibility for configuration, replacement, and cleanup becomes hard to trace.

A similar issue occurs with per-request configuration: storing `currentTenantId` or `currentUserId` in a shared `static` field lets concurrent requests read each other's data. That is a bug in both correctness and data boundaries.

### 3.4. Dependency Diagram Before Improvement

```mermaid
flowchart TD
    A["OrderService A"] -->|"reads/writes indirectly"| G["GlobalOrderIds.nextNumber (static mutable)"]
    B["OrderService B"] -->|"reads/writes indirectly"| G
    T["Tests"] -->|"mutate together"| G
```

The diagram shows that creating a new `OrderService` object **does not mean** a new counter is created. The shared part sits behind the `static` call.

## 4. Moving to Dependency Injection in Plain Java

The goal of DI is to **separate using a dependency from choosing, creating, and wiring the dependency object**. We declare the ID-generation capability as a dependency, supply it via constructor, and decide sharing scope at the composition root.

### 4.1. Runnable Example: Constructor Injection

Create `Main.java`:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

interface OrderIdGenerator {
    String nextId();
}

final class SequentialOrderIdGenerator implements OrderIdGenerator {
    private final AtomicLong nextNumber = new AtomicLong(0);

    @Override
    public String nextId() {
        return "ORD-" + nextNumber.incrementAndGet();
    }
}

final class OrderService {
    private final OrderIdGenerator idGenerator;

    OrderService(OrderIdGenerator idGenerator) {
        this.idGenerator = Objects.requireNonNull(idGenerator, "idGenerator");
    }

    String createOrder(String buyer) {
        return idGenerator.nextId() + ":" + buyer;
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: chooses and wires dependencies.
        OrderIdGenerator sharedIds = new SequentialOrderIdGenerator();

        // Two services explicitly share the same generator.
        OrderService webOrders = new OrderService(sharedIds);
        OrderService batchOrders = new OrderService(sharedIds);

        System.out.println(webOrders.createOrder("Lan"));
        System.out.println(batchOrders.createOrder("Minh"));
    }
}
```

Run:

```bash
javac Main.java
java Main
```

Output:

```text
ORD-1:Lan
ORD-2:Minh
```

What changed:

1. `OrderService` publishes its `OrderIdGenerator` dependency in its constructor.
2. `SequentialOrderIdGenerator` keeps the counter in **instance state**, not a `static` field.
3. `Main` decides to share one instance between the two services. When needed, the composition root can create separate instances for each workload.
4. `AtomicLong` protects the increment within **a single instance** when multiple threads use that instance.

Scope note for the example: this generator illustrates only DI and an in-memory counter. **Do not use it to guarantee unique order IDs in a distributed system or across restarts**; that requirement typically needs a different ID scheme or persistent storage.

```mermaid
flowchart TD
    Root["Main (composition root)"] -->|"creates one instance"| IDs["SequentialOrderIdGenerator"]
    Root -->|"injects"| Web["OrderService webOrders"]
    Root -->|"injects"| Batch["OrderService batchOrders"]
    Web -->|"shares via interface"| Contract["OrderIdGenerator"]
    Batch -->|"shares via interface"| Contract
    IDs -.->|"implements"| Contract
```

Shared state still exists, yet it is **intentionally chosen and clearly represented during wiring**. That is the critical difference between deliberate sharing via DI and accessing global state everywhere.

### 4.2. Independent Testing Without Touching Global State

Keep `Main.java` above; create `OrderServiceTest.java` in the same directory:

```java
final class RecordingOrderIdGenerator implements OrderIdGenerator {
    int callCount;

    @Override
    public String nextId() {
        callCount++;
        return "TEST-123";
    }
}

public class OrderServiceTest {
    public static void main(String[] args) {
        RecordingOrderIdGenerator fake = new RecordingOrderIdGenerator();
        OrderService service = new OrderService(fake);

        String result = service.createOrder("An");

        if (!"TEST-123:An".equals(result) || fake.callCount != 1) {
            throw new AssertionError("OrderService sử dụng generator sai");
        }

        System.out.println("PASS");
    }
}
```

```bash
javac Main.java OrderServiceTest.java
java OrderServiceTest
```

Output: `PASS`.

Each test can create its own fresh fake, dictate the returned value, and inspect the call count. The test does not need to reset `GlobalOrderIds`, touch a network, or use a DI container. This illustrates **test isolation** enabled by explicit dependency passing; it does not test ID uniqueness in a production system.

### 4.3. Is an Interface Always Necessary?

No. A constructor like `ReportService(PdfRenderer renderer)` is still constructor injection if `PdfRenderer` is passed from outside. The `OrderIdGenerator` interface helps in the example because it decouples business rules from ID generation and allows swapping in a fake during tests. **Do not create an interface for every class just to eliminate `new`.**

## 5. Choosing Scope and Lifecycle for Shared Data

Once wiring is centralized at the composition root, the application must decide **how long each instance lives and who shares it**.

| Policy | Examples | Things to watch out for |
| --- | --- | --- |
| **Application / shared** | Thread-safe HTTP client, immutable configuration, properly synchronized generator | Check thread safety, mutable state, and resource shutdown plans. |
| **Per request / unit of work** | Request context, transaction context, current user data | Do not store directly inside shared objects outliving the request. |
| **Created on demand** | Processor holding state for a single task | Each instance has separate state; if state coordination is needed, design it explicitly. |

For instance, if you replace the composition root in Section 4 with:

```java
OrderService webOrders =
        new OrderService(new SequentialOrderIdGenerator());
OrderService batchOrders =
        new OrderService(new SequentialOrderIdGenerator());
```

then both services have generators starting from 0, so **both can produce `ORD-1`**. That is not a DI bug: the instance creation policy changed. Whether it is right or wrong depends on business requirements. DI makes that decision explicit and reviewable in one place.

### 5.1. Sharing an Object Does Not Automatically Make It Thread-Safe

When two services share an instance, inspect whether internal data can be mutated concurrently. Different tools address different guarantees:

- `synchronized` or `Lock` controls concurrent critical sections.
- `AtomicLong` provides atomic operations for a single numeric value.
- `volatile` supports cross-thread visibility under Java memory rules, **and does not make `++` atomic**.
- Immutable design reduces mutation paths and is usually simpler to share.

DI does not replace synchronization mechanisms. Similarly, using `static` does not inherently cause race conditions if the data is truly immutable.

### 5.2. Resource Ownership and Closing Time

For dependencies holding file handles, connection pools, or executors, the party creating and managing the object's lifecycle must specify closing rules. In plain Java, the composition root can use `try-with-resources` if the object is owned there and implements `AutoCloseable`, or run an explicit shutdown step.

Avoid letting a service that does not own a resource close a dependency shared by other services. Conversely, do not store a dependency valid only for one request in a field of an application-wide singleton.

## 6. When Is `static` Still a Good Choice?

DI is a tool for organizing **collaborators** and lifecycles, not a reason to eliminate every `static` member.

### 6.1. Constants, Pure Functions, and Factories Without Hidden State

```java
import java.util.Locale;

final class TextRules {
    static final int MAX_TITLE_LENGTH = 120;

    private TextRules() {
    }

    static String normalizeTitle(String input) {
        return input.strip().toLowerCase(Locale.ROOT);
    }
}
```

`normalizeTitle` depends only on its input, without reading configuration or mutating global data. Calling it from business classes does not create the shared-state problem seen with `GlobalOrderIds`.

A **`static` factory method** can also fit well when its job is creating an object solely from explicit parameters. Evaluate dependency level by **behavior**, not syntax alone.

### 6.2. What Should Be Considered for Converting Into a Dependency

Values that introduce variability or need control in tests are usually good injection candidates:

- Current time: calling `Instant.now()` directly ties tests to the system clock; you can inject `java.time.Clock`.
- Random number generators: if tests need reproducible outputs or seeded policies, pass an appropriate generator.
- Notifiers, HTTP clients, repositories, and stateful/resource-backed caches: pass collaborators with clear scopes.
- Environment/tenant configuration: provide values or config objects across an appropriate boundary instead of an arbitrarily mutable `static` field.

Example with time:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class InvoiceService {
    private final Clock clock;

    InvoiceService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    Instant issuedAt() {
        return Instant.now(clock);
    }
}

// Composition root in the real app:
// InvoiceService invoiceService = new InvoiceService(Clock.systemUTC());
//
// In tests, Clock.fixed(instant, zone) can be passed to fix time.
```

This example demonstrates another kind of hidden dependency: the **execution environment** (the clock), even if not stored in a user-defined `static` variable.

## 7. Distinguishing DI, Singleton, and Service Locator

All three approaches can appear together, yet they are not synonymous:

| Approach | Characteristics |
| --- | --- |
| **DI + one shared instance** | The composition root creates one object and passes the same reference to clients; the dependency is declared in the constructor. |
| **Singleton with `SomeService.getInstance()`** | Clients fetch the object themselves from a global entry point; initialization timing and policy can be obscured. |
| **Service locator, e.g., `Registry.get(Foo.class)`** | Clients look up dependencies in a registry themselves; constructors usually do not reveal everything the client needs. |

In the **Inversion of Control (IoC)** model, wiring is moved out of the consuming class. Constructor injection is a technique implementing IoC. The **Dependency Inversion Principle (DIP)** is the principle that high-level business logic relies on suitable abstractions rather than infrastructure details. DI, IoC, and DIP are related, but the names are not interchangeable.

A **DI container** can manage scopes such as singleton, request, or transient. A container-managed singleton can still be injected explicitly; it differs from clients calling a `static getInstance()` everywhere. Before needing a container, you can already make the same decisions in plain Java.

### 7.1. Can `ThreadLocal` Replace Per-Request Dependencies?

`ThreadLocal` binds data to a thread, not automatically to a request's entire lifecycle. In thread pools, threads are reused; improperly cleaned data can leak into subsequent work. With asynchronous processing, a single request can hop across multiple threads.

Therefore, do not use `ThreadLocal` as the default way to hide `currentUser` or `currentTenant`. Pass request context in a way aligned with the execution flow and manage its lifecycle explicitly.

## 8. How to Evaluate and Refactor Code Using Global State

When encountering a `static` field or singleton, check these steps in order:

1. **Can it change?** Distinguish constants and truly immutable values from `final` references pointing to mutable objects.
2. **Who reads/writes it?** If multiple business classes access a mutable global directly, that signals coupling through hidden state.
3. **What is the actual sharing scope needed?** Whole application, per request, per task, or per test?
4. **Does it hold resources or lifecycle-sensitive context?** Identify who creates, who closes, and whether a short-lived dependency is captured in a long-lived object.
5. **Does it need to be swapped in tests?** If so, pass a suitable abstraction or object via constructor and supply a fake in tests.

In legacy systems, refactor boundary by boundary. For example, start by creating an adapter wrapping the old library's `static` API calls, then inject that adapter into business classes. The rest can migrate gradually without rewriting the entire application at once.

Avoid overcorrecting: turning every simple calculation, DTO, or constant into an injected bean/service adds configuration and complexity without improving dependency isolation.

## 9. Practice Exercises

**Exercise 1 — Identification.** Among the following fields, identify which ones definitely have shared mutable state:

```java
static final int PORT = 8080;
static final java.util.concurrent.atomic.AtomicInteger ACTIVE = new java.util.concurrent.atomic.AtomicInteger();
static final java.util.List<String> NAMES = new java.util.ArrayList<>();
```

**Exercise 2 — Choosing Scope.** A `RequestContext` class holds `tenantId` and current user info. An `ApiClient` class is safe to share across threads. Which scope would you give each object? Why should `RequestContext` not be stored in a shared `static` field?

**Exercise 3 — Refactoring.** A `PaymentService` reads `GlobalConfig.currency` and calls `GlobalPaymentGateway.charge(...)`. Propose which dependencies its constructor should receive, what should be created at the composition root, and what can be faked in tests.

**Exercise 4 — Reasoning.** In Section 4, if you create a new `SequentialOrderIdGenerator` for each `OrderService`, would the output differ from sharing one instance? Does `AtomicLong` guarantee non-duplicate IDs between two instances or across two servers?

### Reference Answers

1. `ACTIVE` and `NAMES` can change even though their references are `final`; `PORT` is a primitive constant.
2. `RequestContext` is typically per request or unit of work; `ApiClient` can be shared if the library supports it and its lifecycle is managed. Storing user context in a `static` variable risks one request reading another request's data.
3. You can inject a `PaymentGateway` and a configuration/currency value object scoped to the business need; the composition root selects the real adapter; tests pass a fake gateway. The currency's scope depends on whether it is app-wide, per-tenant, or per-transaction configuration.
4. Two independent generators both start from 0 and can therefore both produce `ORD-1`. `AtomicLong` only guarantees atomic increments **within that single instance**.

## 10. Takeaways

**The problem is not the `static` keyword itself, but hiding dependencies and mutable state behind a shared access point.** Immutable data and pure `static` functions are usually appropriate; mutable globals, registries, or singletons accessed directly across business code easily make tests order-dependent and obscure scope and lifecycle. Constructor injection and a composition root clarify what a class needs, where dependencies are created, who shares them, and who owns resource management. From that plain Java foundation, you can expand to a DI container as object counts and lifecycle policies grow more complex.
