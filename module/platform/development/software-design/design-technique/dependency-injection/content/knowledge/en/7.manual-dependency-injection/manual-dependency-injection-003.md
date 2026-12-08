# Creating a Shared Dependency and Passing the Exact Same Instance

In manual **Dependency Injection (DI)**, we create objects ourselves and pass them into the constructors of the classes that need them. When multiple services need to **share a single collaborator**, what matters is not only passing the right *type* of dependency, but also passing the **exact same instance**.

For example, an inventory lookup service and a reservation service must see the same inventory state. If the startup code accidentally creates two independent stores, each service still receives an object of a valid type, yet the two services observe two different states. This is an **object graph wiring error**, not necessarily a bug inside either service.

This lesson belongs to the **Manual DI** chapter of the **Dependency Injection** module. We will create a single shared object at the **composition root**, inject the same reference into multiple services, verify it using plain Java, and establish boundaries for scope, lifecycle, resource ownership, and concurrency safety. These principles still apply when later moving to a DI container.

## 1. Distinguishing same type from same instance

In Java, a `new` expression normally creates a new object:

```java
InventoryStore a = new InMemoryInventoryStore(/* initial data */);
InventoryStore b = new InMemoryInventoryStore(/* initial data */);

// a and b have the same interface type, but are two distinct objects.
System.out.println(a == b); // false
```

The snippet above is illustrative; the full implementation will be defined in the hands-on section. Two objects can have the same type, the same configuration, and even contain identical initial data, yet their internal state and lifecycles are **independent**.

Conversely:

```java
InventoryStore shared = new InMemoryInventoryStore(/* initial data */);
InventoryStore firstReference = shared;
InventoryStore secondReference = shared;

System.out.println(firstReference == secondReference); // true
```

In this example, both variables hold **references to one object**. The `==` operator on two reference variables compares **object identity**. `equals()` may compare value equality if the data type defines it appropriately; `equals()` returning `true` **does not prove** that two references point to the same instance.

| Scenario | Actual number of objects | Do the two services share state in that object? |
| --- | ---: | --- |
| `new Store()` twice and pass each to a service | 2 | No, if each store keeps independent state |
| `Store shared = new Store()` once and pass `shared` to both | 1 | Yes, if both use that store's own state |
| Two instances accessing the same external database | 2 | May see the same database data, **but are not the same instance** |

Therefore, ask specifically: does the system need the **same object**, or only the **same external data source**? In an in-memory test application, using the exact same object is often critical. In a database-backed application, multiple repository instances might share a database or pool, and whether to share a repository instance also depends on its concurrency capability and scope.

## 2. Common mistake: giving each service a fresh store

Suppose two services have separate responsibilities:

- `CatalogService` displays the remaining quantity in stock.
- `ReservationService` reserves one unit of stock when a customer places an order.

If the wiring code is written as below, both services are injected with `InventoryStore`, but they are **two different instances**:

```java
// WRONG if both services must share the same in-memory inventory state.
CatalogService catalog = new CatalogService(
        new InMemoryInventoryStore(Map.of("BOOK-1", 2)));

ReservationService reservations = new ReservationService(
        new InMemoryInventoryStore(Map.of("BOOK-1", 2)));
```

After `reservations` reserves one book, the store used by `catalog` may still report two books left, because the data in the first store never changed.

Notice: **constructor injection was used syntactically correctly**. The fault lies in the **composition root**: it failed to preserve the instance-sharing relationship required by the business logic.

Diagram depicting the incorrect wiring:

```mermaid
flowchart TD
    Root["Main / composition root"]
    C["CatalogService"]
    R["ReservationService"]
    S1["InMemoryInventoryStore A"]
    S2["InMemoryInventoryStore B"]
    Root --> C
    Root --> R
    C -->|"reads"| S1
    R -->|"reserves stock"| S2
```

The services only know the `InventoryStore` interface. The wiring point itself must decide whether they use two independent stores or one shared store.

## 3. The right way: create once and pass the same reference

In manual DI, the **composition root** is typically `main()` or the application startup code. It creates each dependency, holds the instance in a variable, and passes that same instance to the objects that need it.

```java
// Illustrative wiring; the classes are defined in section 4.
InventoryStore sharedStore =
        new InMemoryInventoryStore(Map.of("BOOK-1", 2));

CatalogService catalog = new CatalogService(sharedStore);
ReservationService reservations = new ReservationService(sharedStore);
```

Diagram of the correct object graph:

```mermaid
flowchart TD
    Root["Main / composition root"]
    C["CatalogService"]
    R["ReservationService"]
    Shared["One InMemoryInventoryStore"]
    Root -->|"creates"| Shared
    Root -->|"creates, injects sharedStore"| C
    Root -->|"creates, injects sharedStore"| R
    C -->|"reads stock"| Shared
    R -->|"decrements stock"| Shared
```

Here, the critical lines are **instantiating `sharedStore` exactly once** and **passing that exact variable** to both constructors. No `static` field, global singleton, service locator, or DI container is needed. From the outside, the assembler controls the dependency relationships; on the inside, each service simply carries out its responsibility.

## 4. Complete Java 17 example: two services sharing one inventory store

This example runs standalone on JDK 17 or later. `InventoryStore` is the shared contract, `InMemoryInventoryStore` is a simple implementation keeping state in a `Map`, and both services have constructors accepting `InventoryStore`.

The store operations are marked `synchronized` so that reading and decrementing quantities on the **same instance** do not race with each other in the example. This is only a small implementation choice; it does not mean every shared dependency is automatically thread-safe.

Save the entire code below into `Main.java`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

interface InventoryStore {
    int available(String sku);
    boolean reserveOne(String sku);
}

final class InMemoryInventoryStore implements InventoryStore {
    private final Map<String, Integer> quantities;

    InMemoryInventoryStore(Map<String, Integer> initialQuantities) {
        Objects.requireNonNull(initialQuantities, "initialQuantities");
        for (var entry : initialQuantities.entrySet()) {
            Objects.requireNonNull(entry.getKey(), "sku");
            Objects.requireNonNull(entry.getValue(), "quantity");
            if (entry.getKey().isBlank() || entry.getValue() < 0) {
                throw new IllegalArgumentException("Invalid initial quantity");
            }
        }
        // Make a copy so external input data cannot mutate internal state.
        this.quantities = new HashMap<>(initialQuantities);
    }

    @Override
    public synchronized int available(String sku) {
        Objects.requireNonNull(sku, "sku");
        return quantities.getOrDefault(sku, 0);
    }

    @Override
    public synchronized boolean reserveOne(String sku) {
        Objects.requireNonNull(sku, "sku");
        int current = quantities.getOrDefault(sku, 0);
        if (current == 0) {
            return false;
        }
        quantities.put(sku, current - 1);
        return true;
    }
}

final class CatalogService {
    private final InventoryStore store;

    CatalogService(InventoryStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    int available(String sku) {
        return store.available(sku);
    }
}

final class ReservationService {
    private final InventoryStore store;

    ReservationService(InventoryStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    boolean reserve(String sku) {
        return store.reserveOne(sku);
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: one instance, two services receive the same reference.
        InventoryStore sharedStore =
                new InMemoryInventoryStore(Map.of("BOOK-1", 2));
        CatalogService catalog = new CatalogService(sharedStore);
        ReservationService reservations = new ReservationService(sharedStore);

        check(catalog.available("BOOK-1") == 2,
                "Should initially have 2 books left");

        check(reservations.reserve("BOOK-1"),
                "First reservation should succeed");
        check(catalog.available("BOOK-1") == 1,
                "Catalog should see updated state after first reservation");

        check(reservations.reserve("BOOK-1"),
                "Second reservation should succeed");
        check(catalog.available("BOOK-1") == 0,
                "Catalog should see stock is depleted");

        check(!reservations.reserve("BOOK-1"),
                "Must not reserve beyond initial quantity");

        // Both variables below still reference the exact same object.
        InventoryStore anotherReference = sharedStore;
        check(sharedStore == anotherReference,
                "Must preserve identity of shared dependency");

        // Comparison with wiring bug: two instances hold two independent states.
        CatalogService separateCatalog = new CatalogService(
                new InMemoryInventoryStore(Map.of("BOOK-2", 1)));
        ReservationService separateReservations = new ReservationService(
                new InMemoryInventoryStore(Map.of("BOOK-2", 1)));

        check(separateReservations.reserve("BOOK-2"),
                "ReservationService's store should reserve stock");
        check(separateCatalog.available("BOOK-2") == 1,
                "CatalogService's independent store still has 1 unit");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS
```

The first part verifies that when `ReservationService` reduces stock, `CatalogService` immediately reads the updated count on the **same instance**. The last part deliberately creates **two different instances** to show that each service can work properly on its own while the whole system fails on state-sharing relationships.

Note: the check `sharedStore == anotherReference` only demonstrates **identity of two variables**. Verifying proper wiring between *two services* mainly comes from how `sharedStore` is passed into both constructors and the behavior observed across both services, rather than from that simple alias check.

## 5. Testing whether two services actually share a dependency

When you do not want to rely on the concrete state of `InMemoryInventoryStore`, you can use a **test double** to record calls from the services. If the same test double is supplied to both, you can verify that both interact with that object.

Here is a conceptual snippet reusing the `InventoryStore`, `CatalogService`, and `ReservationService` interfaces from section 4:

```java
final class RecordingInventoryStore implements InventoryStore {
    int readCalls;
    int reserveCalls;

    @Override
    public int available(String sku) {
        readCalls++;
        return 5;
    }

    @Override
    public boolean reserveOne(String sku) {
        reserveCalls++;
        return true;
    }
}

// These statements can be placed inside a test method.
RecordingInventoryStore fake = new RecordingInventoryStore();
CatalogService catalog = new CatalogService(fake);
ReservationService reservations = new ReservationService(fake);

int available = catalog.available("BOOK-1");
boolean reserved = reservations.reserve("BOOK-1");

if (available != 5 || !reserved ||
        fake.readCalls != 1 || fake.reserveCalls != 1) {
    throw new AssertionError("Both services must call the same test double");
}
```

The snippet above is **not** a standalone Java file because it depends on declarations from the previous example. The value of this testing style is that you measure both lookup and reservation behavior through **a single recording object**. If the assembler accidentally provided two separate fakes, a single fake would not observe both groups of calls.

In integration tests, you can swap the fake with a test data adapter and verify end-to-end business behavior. Each service's unit tests should still focus on the **contract and how the service uses its collaborator**; wiring tests add the responsibility of verifying that services are connected properly.

## 6. How does sharing an instance relate to scope?

**Scope** is the boundary within which an instance is created, retained, and reused. In plain Java, scope needs no annotations: it is formed by where the object is created, how far its reference is passed, and when the object stops being used.

| Intended scope | Manual wiring approach | Suitable examples |
| --- | --- | --- |
| **Application** | Created once at startup, passed to multiple services for the application's lifetime | Clients holding no request state, caches designed for sharing, connection pools |
| **Per request / per task** | Created at the start of a request/task, passed as the same instance to components within that boundary | Request context, unit of work, per-request temporary state holders |
| **Per use** | Created fresh when needed and not shared outside that operation | Temporary working objects, accumulators with private state |

Saying **“the same instance”** must always come with the question **“shared within what scope?”** Not every dependency should be shared application-wide. For instance, a `RequestContext` holding information about the current user may be **shared across services within a single request**, but must not be a single global instance serving multiple users concurrently.

### Sharing within a request, isolating across requests

A proper model can look like this:

```mermaid
flowchart TD
    App["Application root"]
    A["Request A"]
    B["Request B"]
    ContextA["Context A: one instance"]
    ContextB["Context B: one instance"]
    A1["Service X / A"]
    A2["Service Y / A"]
    B1["Service X / B"]
    B2["Service Y / B"]
    App --> A
    App --> B
    A --> ContextA
    B --> ContextB
    A --> A1
    A --> A2
    B --> B1
    B --> B2
    A1 --> ContextA
    A2 --> ContextA
    B1 --> ContextB
    B2 --> ContextB
```

Within each request, two services may need the **same `Context`**. Yet request A's context and request B's context must remain separate. When learning DI containers, concepts such as singleton and request scope automate similar rules; the wiring mindset needs to be in place before using a container.

## 7. Sharing an instance does not automatically make it thread-safe

The inventory example deliberately used `synchronized` on both state-accessing methods to show that reading and decrementing inventory must be controlled. If you used a mutable `HashMap` and an **unsynchronized** `quantity = quantity - 1`, two concurrent calls could both read the old value and update the inventory incorrectly.

When preparing to share an instance, determine:

1. **Does it have mutable state?** Immutable or stateless objects are generally easier to share.
2. **Can multiple threads call it simultaneously?** On a web server, this commonly happens when concurrent requests use application-scoped dependencies.
3. **Does the API guarantee thread safety?** Do not assume so merely because a class is `final` or its reference fields are `final`.
4. **Do multi-step operations require atomicity?** `available()` followed by `reserveOne()` are two separate calls; even if each method is `synchronized`, a decision based on an earlier read can still become stale. Reservations must check and update atomically, like `reserveOne()` in the example.

Practical note: a database connection or a transaction-bound persistence context is generally **not suitable to share arbitrarily across requests**. Instead, share a thread-safe pool or factory and create a connection or transaction scoped to the operation. Sharing a *resource provider* differs from sharing a *session-stateful resource*.

## 8. Who creates, owns, and closes a shared object?

In manual DI, **the place that creates a dependency** should have a clear policy on ownership and lifecycle. If the composition root opens a shared HTTP client, pool, or executor, it must ensure the object is not closed while other services are still using it.

A common pattern is:

```java
// Code sketch; SharedClient, ServiceA, ServiceB are assumed to exist.
try (SharedClient client = new SharedClient(/* configuration */)) {
    ServiceA a = new ServiceA(client);
    ServiceB b = new ServiceB(client);

    // Perform tasks needing client within this boundary.
    // Upon exiting the try block, the composition root closes client once.
}
```

This example assumes `SharedClient` implements `AutoCloseable`; it illustrates the **ownership principle**, not a standalone compilable snippet. If service A calls `close()` on the client after one call, service B may fail because both share the now-closed instance.

Nor should you assume the creator must always close it directly: an application can delegate cleanup to a lifecycle manager. What is required is a **consistently defined ownership rule** and closing only when no consumers remain active.

## 9. Why not use a global singleton or service locator?

Another way to let everywhere “get the same instance” is to create a singleton with a `getInstance()` method or a global registry. However, this makes services **look up their own dependencies** and hides their requirements:

```java
// Unnecessary for this problem:
final class CatalogService {
    private final InventoryStore store = GlobalRegistry.inventoryStore();
}
```

The constructor then fails to tell the caller which inventory store the service needs. Unit tests struggle to inject fakes or isolate state across test runs. Occasionally a registry pattern is used at specific framework boundaries, but it is not a prerequisite for **sharing an instance**.

With constructor injection:

```java
InventoryStore sharedStore = new InMemoryInventoryStore(Map.of("BOOK-1", 2));
CatalogService catalog = new CatalogService(sharedStore);
ReservationService reservations = new ReservationService(sharedStore);
```

The composition root still **controls instance identity** without global state. Nor does a Java class need to be turned into a rigid singleton simply because the application currently wants only one instance of that class.

## 10. Wiring mistakes to avoid

### 10.1. Creating two dependencies in two separate constructor calls

```java
new CatalogService(new InMemoryInventoryStore(Map.of("BOOK-1", 2)));
new ReservationService(new InMemoryInventoryStore(Map.of("BOOK-1", 2)));
```

Two `new` calls create two instances. When state really must be shared, create one variable at the root and pass it to both.

### 10.2. Putting dependencies in `static` fields for quick sharing

A mutable `static` field easily lets tests interfere with each other, complicates running multiple tenants or configurations, and hides dependency relationships. Instead, have the composition root hold the reference and inject it wherever needed.

### 10.3. Sharing a request-stateful object application-wide

A `CurrentUserContext` or transaction session shared across all requests can mix data and break isolation. Share **within the intended scope**, then release at the appropriate time.

### 10.4. Confusing same configuration with same instance

Two objects constructed with the exact same constructor arguments are still two independent objects. For dependencies with internal state, observing identical initial values is not enough to prove they are shared.

### 10.5. Closing a shared resource inside one consumer

One service closing a connection pool or HTTP client that another service also uses can cause subsequent operations to fail. Shared resources should have their lifecycles managed in a place with full visibility over all consumers.

### 10.6. Sharing to “save memory” while ignoring thread safety

If a dependency has mutable state, concurrent calls can corrupt data. Evaluate the implementation's concurrency contract before sharing; when needed, use immutable objects, proper synchronization, or a narrower scope.

## 11. Hands-on exercises

**Exercise 1 — Fix the wiring.** An application instantiates `AuditRecorder` in three different places. A new requirement is to collect all events into **a single in-memory recorder for a trial run**. Create one recorder at the composition root and pass the same instance to all three services. Verify the result using a single event list.

**Exercise 2 — Choose the scope.** Classify the following dependencies and explain the conditions required to share them: a request-stateless `HttpClient`, a `RequestContext` holding user info, a transaction-bound `EntityManager`, and an immutable `Clock`. For objects that need closing, state who manages their lifecycle.

**Exercise 3 — Diagnose integration mismatches.** `ReservationService` reports that stock was reserved, yet `CatalogService` still reports the old count. Check the composition root first: do both receive the same `InventoryStore`? Next, examine possibilities like caching, transactions, or data replicas causing unsynchronized state. Never assume every observed discrepancy is a wiring bug.

**Exercise 4 — Concurrency analysis.** Replace `InMemoryInventoryStore` with an implementation incrementing/decrementing an `int` without synchronization, then analyze the hazard when multiple threads call `reserveOne` concurrently. Propose how to keep checking and decrementing stock atomic. You do not need to write a lengthy concurrency test to see this design requirement.

## 12. Self-check questions

**Question 1.** Do two services receiving two `new InMemoryInventoryStore(Map.of("A", 2))` share the same instance? **No.** They merely receive two objects of the same type with equivalent initial data.

**Question 2.** How do you ensure two services receive the exact same dependency in manual DI? **Create it once at the composition root**, store the instance in a variable, and pass that exact variable to the constructors.

**Question 3.** Do you need to turn a class into a singleton in order to share it? **No.** Wiring decides how many instances to create; the class does not need to enforce a global count.

**Question 4.** Are two repository instances connected to the same database the same instance? **No.** They may observe the same external data, but their object identities are still different.

**Question 5.** Is an object injected into two services thread-safe by default? **No.** You must inspect mutable state, concurrent thread usage, the implementation's contract, and operation atomicity requirements.

**Question 6.** Why is a request context usually shared only within one request? **Because** per-request data must remain isolated; sharing the same context across multiple requests can mix up state.

## Key Takeaways

- **Sharing a dependency** means multiple consumers hold **references to the exact same instance**, not merely the same interface or configuration.
- **The composition root** creates the dependency once within the chosen scope and passes the same variable to the constructors that need it; this is manual DI, with no container required.
- Observing across two services and using test doubles helps catch **object graph wiring errors** when each place accidentally gets a different instance.
- **Scope** defines the sharing boundary: application-wide, per-request/task, or per-use. Not every dependency should be shared application-wide.
- Before sharing an instance, clarify **thread safety, ownership, and when to close resources**. A DI container can help manage lifecycles, but cannot replace those design decisions.
