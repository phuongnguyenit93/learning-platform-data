# Object Identity Consistency Within a Unit of Work

In an application using **Dependency Injection (DI)**, passing the right interface into a constructor only solves **dependency structure**. When multiple services operate on the same order, another crucial question of **lifecycle and scope** arises: are two services looking at **the same object instance** or two independent copies representing the same order?

For instance, service A loads order `ORD-100` and applies a discount; service B also loads `ORD-100` to approve it. If each load creates a new object, B may inspect state not yet updated by A. This can happen even when both objects carry the same order ID and all classes receive dependencies via constructor injection.

This lesson focuses on **object identity consistency within a unit of work**: when the same logical entity is accessed multiple times within a business operation, the system may need to guarantee that all participants receive **the same managed object**. We will practice using **plain Java**, a composition root, and self-managed scopes before connecting to persistence contexts and DI containers.

After this lesson, you will be able to:

- Distinguish **Java object identity**, **value equality**, and **business identity**.
- Describe what a *unit of work* is, what an appropriate scope boundary looks like, and why it differs from a singleton.
- Analyze the risks when two services receive different repositories/sessions within the same operation.
- Design an **Identity Map** ensuring one entity has at most one managed object inside a unit of work.
- Wire services via constructor injection so they share the proper unit of work.
- Write tests verifying same reference within a scope, different references across scopes, and finishing/discarding work.
- State clearly what an Identity Map **does not** guarantee by itself: transactions, concurrency, durability, and cross-process consistency.

## 1. Three Concepts Often Conflated Into One

Suppose two Java objects both represent order `ORD-100`.

~~~java
Order first = repositoryA.getById("ORD-100");
Order second = repositoryB.getById("ORD-100");
~~~

Separate three questions:

| Concept | Question | How to observe |
| --- | --- | --- |
| **Object identity** | Do two variables point to **the same Java instance**? | `first == second` |
| **Value equality** | Do two objects have contents defined as equal? | `first.equals(second)`, if defined appropriately |
| **Business identity** | Do two objects represent **the same order**? | `first.id().equals(second.id())`, if order ID is the identifying key |

Two objects can share the same order ID while `first != second`. If each object holds separate mutable state, mutations on `first` do not automatically appear on `second`.

~~~java
// Illustration: two copies of the same record.
Order first = new Order("ORD-100", 10_000);
Order second = new Order("ORD-100", 10_000);

System.out.println(first == second); // false
~~~

The snippet above assumes a constructor `Order(String, long)`. In the runnable example below, `Order` will be constructed from an `OrderSnapshot`.

The `==` check tests **same reference**, whereas `equals` may compare values or business keys depending on how the class is written. Even if you override `equals` so two objects with the same ID are considered equal, that **does not merge their state**, turn them into one instance, or synchronize two mutations.

**Guarantee to learn in this lesson:** *Within a unit of work, if the same entity is requested multiple times through the same management mechanism, accesses return the same instance* (within defined boundaries and preconditions).

## 2. What Boundary Is “a Unit of Work”?

A **unit of work** typically refers to a sequence of related actions that together produce a coherent business change: for example, checking pricing, applying a discount, approving the order, and saving the result. In persistence design, the *Unit of Work pattern* typically tracks loaded, added, modified, or deleted entities to coordinate saving changes.

A unit of work does not necessarily coincide with:

- **An HTTP request:** one request may contain multiple independent operations; a background job may have no HTTP request at all.
- **A database transaction:** the two concepts are often paired, yet object scope and DB commit/rollback mechanics are distinct responsibilities.
- **A thread:** thread pools reuse threads across many jobs; a single job can also span asynchronous steps.
- **The entire application:** this is usually far too long a boundary for entities holding per-operation mutable state.

In this lesson's example, we choose **each handling of an order-modification request** as one unit of work. Each unit owns **its own Identity Map**, living from when work starts until commit or closing/discarding the work.

| Object | Reasonable scope in the example | Why? |
| --- | --- | --- |
| Immutable configuration | Application-wide | Contains no mutable state for a single order |
| Root store `InMemoryOrderStore` | Shared across the console program | Holds snapshots so subsequent units can load saved data |
| `WorkUnit` / Identity Map | **Per unit of work** | Guarantees identity and state are shared strictly within that operation |
| `DiscountService` and `ApprovalService` | Created or wired for the current work | Both receive the repository managed by one `WorkUnit` |
| Loaded mutable `Order` | Within its owning unit | Steps operating on the same ID must observe the same modified state |

**Scope** answers “which instance is reused and for how long?”. **Lifecycle** describes “when is it created, used, committed/discarded, and released?”. In manual DI, the composition root is responsible for choosing and wiring these scopes. A DI container can automate supplying instances only if we choose the right scopes and policies.

## 3. Classic Bug: Same ID, Two Independent Objects

Consider a repository that reads data anew and calls `new Order(...)` on every call:

~~~java
// Code illustrating the problem; not a standalone program.
Order getById(String id) {
    OrderSnapshot snapshot = store.read(id);
    return new Order(snapshot); // creates a different instance every time
}
~~~

A use case calls sequentially:

~~~java
Order a = discountService.discount("ORD-100", 1_000);
Order b = approvalService.approve("ORD-100");

// The two services may have operated on two different copies.
System.out.println(a == b); // may be false
~~~

If `discountService` holds a discounted copy while `approvalService` fetches another copy from the un-updated store, the approval step may use the old amount. If both then write back their own full snapshots, the later write can even **overwrite the change** from the earlier write.

The issue is not merely that two services hold two Java variables. The issue is that **the unit of work's state contract** requires steps to view the same managed entity, whereas the repositories create independent instances.

Avoid “fixing” this by keeping **every entity in an application-wide singleton Map** either. That retains the same instance across requests, easily exposes uncommitted state, keeps stale data alive too long, grows memory, and opens concurrency bugs. We need **the exact same instance within a defined scope**, not the same instance everywhere and forever.

## 4. Identity Map: Guaranteeing One Instance per Business Key Within a Scope

An **Identity Map** is a structure mapping an entity's identifying key to the managed object:

~~~text
Unit A's Identity Map
  "ORD-100"  ──>  Order instance #A1
  "ORD-101"  ──>  Order instance #A2

Unit B's Identity Map
  "ORD-100"  ──>  Order instance #B1
~~~

When unit A first requests `ORD-100`, the repository loads the snapshot and creates `#A1`. The second time within **the same unit A**, the repository returns that exact `#A1`; thus every step in the unit sees uncommitted mutations on that instance. Unit B has its own map and creates `#B1` when loading the same order ID.

~~~mermaid
flowchart TB
    Root["Composition root"] --> UA["WorkUnit A"]
    Root --> UB["WorkUnit B"]
    UA --> MA["Identity Map A"]
    UB --> MB["Identity Map B"]
    SA["DiscountService A"] -->|"getById(ORD-100)"| MA
    SB["ApprovalService A"] -->|"getById(ORD-100)"| MA
    MA --> OA["Order #A1"]
    MB --> OB["Order #B1"]
    OA -.->|"same business ID; different instance"| OB
~~~

Conditions for the guarantee to hold meaningfully:

1. **Stable identifying keys:** use a unique business key within the entity type—for example, entity type + order ID if the map manages multiple types.
2. **Lookup through the same management mechanism:** steps inside the unit must go through the same repository/context or adapters sharing one Identity Map.
3. **Never construct parallel copies manually:** if a service calls `new Order(...)` from raw data outside the context, the Identity Map cannot control that instance.
4. **Explicit scope termination:** the map must be discarded when the unit ends so references and mutable state are not retained indefinitely.
5. **Clear concurrency rules:** the map in the example is built for a sequential execution flow, not arbitrary sharing across multiple threads.

**An Identity Map is an identity-preservation mechanism inside a unit of work, not a global cache.** Nor does it automatically guarantee data is durably persisted or isolated across concurrent transactions.

## 5. Separating Two Forms of “Sharing the Same Instance” in DI

The same identity requirement often appears at **two different layers** of the graph:

**A. Identity of the injected collaborator**

Within one unit, `DiscountService` and `ApprovalService` must use **the same repository/context**:

~~~java
WorkUnit unit = new WorkUnit(store);
DiscountService discounts = new DiscountService(unit);
ApprovalService approvals = new ApprovalService(unit);
~~~

This is a **composition root** decision: create one `WorkUnit` and pass the same reference to both services through the `OrderRepository` interface.

**B. Identity of the entity loaded through the repository**

Even when both services share the same repository, the repository must have **an appropriate contract and implementation** so repeated `getById("ORD-100")` calls return the same instance within the unit. Merely sharing one repository object **is not enough** if the repository always returns `new Order(...)`.

Conversely, using two repository instances can still be valid if they are designed to **share the same identity context** within the scope. What matters is the specified boundary, rather than inferring from variable names or constructor counts.

| What must be guaranteed | Typical mechanism | Responsible party |
| --- | --- | --- |
| Two services receive the same collaborator in a unit | Constructor injection, composition root | Wiring code |
| Two loads of the same business key yield the same entity instance | Identity Map / persistence context | Repository or unit-of-work context |
| Entities do not outlive the work | Explicit scope + lifecycle | Composition root and unit owner |
| Changes are saved validly | Unit of Work + real persistence/transaction mechanism | Storage adapter, transaction manager, and application |
| Two concurrent units do not overwrite each other | Locking, versioning, appropriate isolation | Infrastructure mechanism and business design |

This is why we must distinguish **DI** (who provides dependencies), **IoC** (moving creation and wiring outside), and **identity contracts** (which instance the repository/context returns within a scope).

## 6. Java 17 Practice: A WorkUnit Owning an Identity Map

The example below is a complete plain Java program focusing on **in-scope identity**, free of DI containers, ORMs, or databases. The root store holds **immutable snapshots**, while each unit constructs mutable `Order` objects from snapshots and stores them in an Identity Map.

For easy observation, `commit()` writes current snapshots from the map into the in-memory store. This is **not** a database transaction or durable commit mechanism; all operations in the example run sequentially on one thread.

Save all code below to `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;

// Immutable snapshot representing stored data.
record OrderSnapshot(String id, long totalCents, boolean approved) {
    OrderSnapshot {
        if (id == null || id.isBlank() || totalCents <= 0) {
            throw new IllegalArgumentException("Invalid order snapshot");
        }
    }
}

// Entity managed within a unit of work.
final class Order {
    private final String id;
    private long totalCents;
    private boolean approved;

    Order(OrderSnapshot snapshot) {
        Objects.requireNonNull(snapshot, "snapshot");
        this.id = snapshot.id();
        this.totalCents = snapshot.totalCents();
        this.approved = snapshot.approved();
    }

    String id() {
        return id;
    }

    long totalCents() {
        return totalCents;
    }

    boolean approved() {
        return approved;
    }

    void applyDiscount(long cents) {
        if (approved) {
            throw new IllegalStateException("Approved order is immutable");
        }
        if (cents <= 0 || cents >= totalCents) {
            throw new IllegalArgumentException("Invalid discount");
        }
        totalCents -= cents;
    }

    void approve() {
        if (approved) {
            throw new IllegalStateException("Order already approved");
        }
        approved = true;
    }

    OrderSnapshot snapshot() {
        return new OrderSnapshot(id, totalCents, approved);
    }
}

// Illustrative root store shared across multiple units.
// Do not share this HashMap across threads in the example.
final class InMemoryOrderStore {
    private Map<String, OrderSnapshot> saved = new HashMap<>();

    void seed(OrderSnapshot initial) {
        Objects.requireNonNull(initial, "initial");
        saved.put(initial.id(), initial);
    }

    OrderSnapshot read(String id) {
        return saved.get(id);
    }

    // Publishes a new map after preparing all snapshots.
    // This is sequential in-RAM manipulation, not a DB transaction.
    void writeAll(List<OrderSnapshot> snapshots) {
        Map<String, OrderSnapshot> next = new HashMap<>(saved);
        for (OrderSnapshot snapshot : snapshots) {
            next.put(snapshot.id(), snapshot);
        }
        saved = next;
    }
}

// Port needed by business services.
interface OrderRepository {
    Order getById(String id);
}

// WorkUnit owns the Identity Map for a single unit of work.
final class WorkUnit implements OrderRepository, AutoCloseable {
    private final InMemoryOrderStore store;
    private final Map<String, Order> identityMap = new HashMap<>();
    private boolean open = true;

    WorkUnit(InMemoryOrderStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    private void requireOpen() {
        if (!open) {
            throw new IllegalStateException("WorkUnit is closed");
        }
    }

    @Override
    public Order getById(String id) {
        requireOpen();
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid order id");
        }

        return identityMap.computeIfAbsent(id, key -> {
            OrderSnapshot snapshot = store.read(key);
            if (snapshot == null) {
                throw new NoSuchElementException("Missing order: " + key);
            }
            return new Order(snapshot);
        });
    }

    void commit() {
        requireOpen();
        List<OrderSnapshot> changes = new ArrayList<>();
        for (Order order : identityMap.values()) {
            changes.add(order.snapshot());
        }
        store.writeAll(changes);
        open = false;
    }

    @Override
    public void close() {
        open = false;
        identityMap.clear();
    }
}

// Service A: does not create repository, only uses the contract.
final class DiscountService {
    private final OrderRepository orders;

    DiscountService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    Order discount(String id, long cents) {
        Order order = orders.getById(id);
        order.applyDiscount(cents);
        return order;
    }
}

// Service B: uses the same contract.
final class ApprovalService {
    private final OrderRepository orders;

    ApprovalService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    Order approve(String id) {
        Order order = orders.getById(id);
        order.approve();
        return order;
    }
}

public class Main {
    public static void main(String[] args) {
        InMemoryOrderStore store = new InMemoryOrderStore();
        store.seed(new OrderSnapshot("ORD-100", 10_000, false));

        Order firstUnitEntity;

        // Composition root for one unit of work: both services share the same unit.
        try (WorkUnit unit = new WorkUnit(store)) {
            DiscountService discounts = new DiscountService(unit);
            ApprovalService approvals = new ApprovalService(unit);

            Order discounted = discounts.discount("ORD-100", 2_000);
            Order approved = approvals.approve("ORD-100");

            System.out.println("Same instance: " + (discounted == approved));
            System.out.println(
                    "Stored before commit: "
                    + store.read("ORD-100").totalCents());

            firstUnitEntity = approved;
            unit.commit();
        }

        // Next unit creates a new Identity Map.
        try (WorkUnit next = new WorkUnit(store)) {
            Order reloaded = next.getById("ORD-100");
            System.out.println(
                    "Different instance: " + (firstUnitEntity != reloaded));
            System.out.println("Total after commit: " + reloaded.totalCents());
            System.out.println("Approved: " + reloaded.approved());
        }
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
Same instance: true
Stored before commit: 10000
Different instance: true
Total after commit: 8000
Approved: true
~~~

### Reading the Output Step by Step

1. **Unit begins:** the composition root creates `WorkUnit` once, then passes the same object into the constructors of `DiscountService` and `ApprovalService`.
2. **First load:** `getById("ORD-100")` does not find the key in the Identity Map, reads `OrderSnapshot` from the store, and constructs an `Order`.
3. **Second load:** the Identity Map already contains the key, so it returns **the exact discounted object** to `ApprovalService`. Thus `discounted == approved` is `true`.
4. **Before commit:** the snapshot store still holds `10000`; the `8000` change resides on the entity managed by the unit.
5. **Commit:** the unit converts entity state into snapshots and writes to the RAM store, then marks the unit closed.
6. **New unit:** creates an empty Identity Map, so reloading the same business key yields **a different Java instance** (`firstUnitEntity != reloaded`), yet the observed values reflect the newly saved data.

**What is guaranteed strictly within this example:** one instance per order ID **within the same WorkUnit**, mutable changes visible across steps in the unit, and snapshots saved when calling `commit()`. There is no real database, distributed transaction, isolation, or protection against overwrites between concurrent units.

### Why Call `close()` Even After `commit()`?

`try-with-resources` calls `close()` when exiting the block, even if an exception occurs. `close()` releases references inside the Identity Map. If `commit()` is not called, changes exist only on the objects held by the unit and **are not written to the RAM store** in this model.

With real resources (connections, sessions, files), the unit or appropriate owner must also release them. However, merely implementing `AutoCloseable` does not turn this code into a database rollback mechanism. That is the responsibility of real adapters and transaction managers.

## 7. Testing Identity Consistency and Scope Boundaries

For a unit of work, checking only the final amount is insufficient. We also want to test **same reference within a unit**, **not reusing instances across different units**, and **uncommitted changes not appearing in the store**.

Place the following in `IdentityScopeTest.java` in the same directory as `Main.java`:

~~~java
public class IdentityScopeTest {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        InMemoryOrderStore store = new InMemoryOrderStore();
        store.seed(new OrderSnapshot("TEST-1", 10_000, false));

        Order original;

        try (WorkUnit unit = new WorkUnit(store)) {
            Order first = unit.getById("TEST-1");
            Order second = unit.getById("TEST-1");

            check(first == second, "Same unit must keep one identity");

            first.applyDiscount(1_000);
            check(second.totalCents() == 9_000,
                    "Second reference must observe in-unit changes");
            check(store.read("TEST-1").totalCents() == 10_000,
                    "Store must stay unchanged before commit");

            original = first;
            unit.commit();
        }

        try (WorkUnit next = new WorkUnit(store)) {
            Order reloaded = next.getById("TEST-1");
            check(reloaded != original,
                    "A new unit must create a new instance");
            check(reloaded.totalCents() == 9_000,
                    "Committed amount must be visible in next unit");
        }

        try (WorkUnit abandoned = new WorkUnit(store)) {
            abandoned.getById("TEST-1").applyDiscount(2_000);
            // Not committed: only closed, discarding modified version.
        }

        check(store.read("TEST-1").totalCents() == 9_000,
                "Uncommitted change must not reach the store");

        System.out.println("PASS");
    }
}
~~~

Compile and run:

~~~bash
javac Main.java IdentityScopeTest.java
java IdentityScopeTest
~~~

Expected output: `PASS`.

This test verifies the **local scope contract** of the in-memory adapter. It does not yet test harder cases such as two units committing the same order ID, interrupted transactions, or failures partway through multiple external writes.

To unit-test business logic without spinning up a real store, services can still receive a fake `OrderRepository` through their constructors. The Identity Map should be tested **separately where it is implemented**, rather than assuming every fake must share the exact same instance.

## 8. Limits That an Identity Map Alone Cannot Solve

### 8.1. Two Concurrent Units May Observe Different Snapshots

For instance, unit A and unit B both load `ORD-100` when the total is `10000`:

~~~text
Unit A: load 10000  -> discount 1000 -> intends to write 9000
Unit B: load 10000  -> discount 2000 -> intends to write 8000

Unit A commits: store = 9000
Unit B commits: store = 8000  (overwrites A's update)
~~~

Each unit is **consistent in its own identity**, yet a **lost update** still happens across units. An Identity Map does not automatically provide isolation or version control. Real systems may need optimistic locking (version column, compare-and-swap), pessimistic locking, appropriate transaction isolation, or conflict-resolution strategies.

Thus, **identity consistency within one unit** differs from **consistency across concurrently running units**.

### 8.2. Same Mutable Instance Does Not Mean Thread-Safe

Two services receiving the same `WorkUnit` must not concurrently mutate a mutable `Order` without a synchronization policy. The `HashMap` and mutable entity in the example are designed to run **sequentially on a single thread**.

If the work has asynchronous steps, determine who owns the context, how operations are serialized, and whether the context is permitted to cross threads. **Never use thread ID instead of business unit ID**; thread pools reuse threads, and an asynchronous job can traverse multiple threads.

### 8.3. Do Not Let Entities Outlive Their Owning Unit

An `Order` reference kept by external code after `close()` does not vanish from the JVM; the `firstUnitEntity` variable in the example proves that. However, that object **is no longer managed by the context**. Mutating it after the unit closes does not write to the store; using it in a new job can lead to stale data or bugs.

Applications should avoid letting mutable entities managed by a unit “escape” the work boundary. Data returned outward should normally be converted to **DTOs or immutable snapshots**, and new work should load entities through a fresh context. A persistence framework may refer to an entity separated from its context as a *detached entity*; re-attachment/update semantics must be defined separately.

### 8.4. Application-Level Caching Is a Different Concern

A shared cache may retain read data or snapshots to reduce I/O. Such caches typically involve invalidation, versioning, TTL, and concurrency requirements. **An Identity Map belonging to a unit of work** focuses on *one managed mutable instance per business key within the scope*.

Do not use a singleton `Map<String, Order>` as a substitute for an Identity Map across all requests. Sharing mutable references across units of work can expose uncommitted changes and make object ownership unclear.

### 8.5. Commit in the Example Is Not a Database Transaction

In `InMemoryOrderStore.writeAll`, we copy the map and swap the reference in a console program. That illustrates publishing snapshots upon completion **under sequential execution**. It provides no ACID guarantees, disk durability, crash recovery, cross-system rollback, or concurrent-commit protection.

When using JDBC/ORM, design transaction boundaries, connection/session lifecycles, error rollbacks, locking, and commits at the required business guarantee level. **A DI container does not create transaction guarantees merely because dependencies share a scope.**

## 9. Comparing Wiring Scope Options

| Wiring approach | Identity outcome | Trade-offs / risks |
| --- | --- | --- |
| One `WorkUnit` for all services in **one unit of work** | Same business key → same instance within the unit | Must close the unit on time and never share outside its boundary |
| A new `WorkUnit` for **each repository call** | Typically creates multiple instances for the same ID in one flow | Steps may observe differing states |
| One singleton `WorkUnit` for the whole application | Many jobs share instances long-term | State leaks, stale data, bloated memory, concurrency bugs |
| One `WorkUnit` per HTTP request | May fit when one request equals one unit of work | Wrong if a request spans multiple units or a unit spans multiple requests |
| One `WorkUnit` per batch item | Consistent identity within each item | Must specify which items commit independently and how errors are handled |
| Provider creating a scoped unit per job | Flexible when a long-lived service spawns short-lived units | Requires clear ownership, resource closing, and not calling the provider arbitrarily between steps |

A **provider/factory** is useful when a new `WorkUnit` is needed for each job. Yet if services within the same job each call `provider.get()` separately and the provider returns a fresh unit every time, identity is still split. **Correct usage:** create one unit at the start of the job, pass the same repository/context to all steps that must share it, and commit/close centrally.

For example, an application coordinator can be structured as:

~~~java
// Assumes classes are already declared as in the full example.
try (WorkUnit unit = new WorkUnit(store)) {
    DiscountService discounts = new DiscountService(unit);
    ApprovalService approvals = new ApprovalService(unit);

    discounts.discount("ORD-100", 1_000);
    approvals.approve("ORD-100");

    unit.commit();
}
~~~

A DI container may provide **request scope**, **transaction scope**, or a custom scope (depending on the framework), yet business requirements still determine **the exact boundary of a unit of work**. If the container's scope differs from the real job boundary, automatic bean registration alone will not solve identity issues.

## 10. Connection to ORMs and Persistence Contexts

Many ORMs use a **persistence context / session** whose mechanism resembles an Identity Map: within the same context, retrieving the same entity by identifying key normally returns **the same managed object**. The context can also track changes (*dirty checking*) to write them on flush/commit.

Distinguish:

- **Identity Map** enforces the one-instance-per-key rule within a scope.
- **Unit of Work** organizes changes to be written for a business activity.
- **Persistence context** may combine Identity Map, state tracking, dirty checking, load/flush, and entity management.
- **Database transaction** provides specific transactional guarantees per the database engine and configured isolation level.
- **DI scope** determines which consumers receive the same bean/session/repository from the container.

These mechanisms can coexist yet **are not synonymous**. A session may be used at different points of a transaction; a transaction may span multiple resource types; closing a session is not necessarily equivalent to a rollback the way you might expect. Always rely on the concrete contract and lifecycle of the technology in use.

In plain Java, writing `WorkUnit` yourself as in the practice section clarifies the relationships frameworks normally manage for us. When moving to an ORM or DI container, keep the **business interfaces**, constructor injection, and composition root boundaries, then swap in the appropriate scope/persistence mechanism.

## 11. Signs of an Identity or Scope Bug

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| Loading the same ID twice in one use case creates two instances | Repository has no Identity Map or each step uses a different context | Inspect repository/context scope and `getById` contract |
| One step updates yet the next step still sees the old value | Steps work on different copies or stale snapshots | Inspect references, flush/load order, and transaction boundaries |
| Request A's uncommitted changes appear in request B | Entity/context shared too broadly | Avoid singleton mutable contexts; assign owner per unit of work |
| Number of entities retained in memory grows without shrinking | Context lives too long, holding references across many jobs | Close/clear context at proper scope and measure retained references |
| Unit tests pass yet production suffers lost updates | Multiple concurrent units not tested | Add versioning/locking and contention tests |
| Same repository injected yet identities still differ | Same repository does not guarantee identity caching | Inspect `getById` implementation and Identity Map scope |
| Data mutated after the unit closed yet never saved | Entity outlived its managed lifecycle | Return DTO/snapshot, reload in a new job, and avoid mutating detached entities |
| Every service calls a provider to get a session on each use | Provider creates a new session on each call | Fetch once at the start of the job and pass the same unit to all steps |

## 12. Process for Designing and Testing a Unit of Work

1. **Define the business boundary:** where does the unit start and end? Do one or multiple steps need to see shared state?
2. **Identify business keys and entity types:** e.g., `(Order, orderId)`; ensure IDs remain stable within the scope.
3. **Choose the context owner:** composition root, application coordinator, or transaction boundary responsible for creating and closing.
4. **Design the repository contract:** state clearly whether the same key within a unit returns the same managed instance, plus how not-found and expired states are handled.
5. **Use constructor injection:** services share the unit's `OrderRepository` or context rather than calling `new WorkUnit(...)` themselves.
6. **Manage the Identity Map locally:** first load builds the entity, subsequent loads return the mapped instance; avoid singleton maps outside the unit.
7. **Specify commit/discard:** which changes are written, which errors fail the work, and whether uncommitted data is discarded.
8. **Check concurrency and ownership:** is the unit shared across threads/requests, can entities escape scope, who closes resources?
9. **Test the boundaries:** same reference within a unit, different references across units, before/after commit state, abandoned changes, and contention across multiple units if allowed by the system.
10. **Only then consider DI container/ORM:** tools automate lifecycle and identity management; the right boundaries must be determined by application design.

### Self-Check Questions

**Scenario A:** Two variables `orderA` and `orderB` share the same `id`, and `orderA.equals(orderB)` returns `true`. Can we conclude both services are using the same managed instance?

**No.** Only `orderA == orderB` checks whether two variables point to the same Java object. Comparing `equals` or business keys does not guarantee mutable state is shared.

**Scenario B:** Within one job, two services are injected with two different `OrderRepository` instances. Does this definitely violate identity consistency?

**Not necessarily.** If both repositories share **the same Identity Map/context**, they can still return the same entity instance. Yet if each repository owns a separate map or creates a new object on every load, per-unit consistency is broken.

**Scenario C:** A `WorkUnit` is kept as a singleton for all requests to “guarantee always having the same instance.” Does that meet the goal?

**No.** Overly broad scope leads to stale data, retains uncommitted state across jobs, risks concurrency bugs, and leaks memory. The requirement is same identity **within one unit of work**, not one eternal identity.

**Scenario D:** Two independent units both load the same record; one edits the price and the other edits the status. Each unit preserves its own identity cleanly. Has the system avoided lost updates?

**Not yet.** Identity Map handles identity **inside** each scope; it does not resolve conflicts **between** units. Proper locking, versioning, and transactions are required.

**Scenario E:** A controller receives `WorkUnit` from the container with request scope, yet one request processes three orders as three independent jobs. Is request scope always right?

**Not automatically.** If each order requires an independent unit of work and separate commit/discard, three distinct units must be created or the boundary redefined clearly, even though all three occur in the same HTTP request.

## Key Takeaways

**Object identity consistency** means that when steps within **the same unit of work** access the same logical entity, they receive the exact **managed instance** so all observe the operation's state together. An **Identity Map** can guarantee one instance per key within the scope, while **constructor injection** and the **composition root** ensure related services receive the shared repository/context. When the work finishes, the context must be committed or discarded and closed in accordance with its lifecycle. This is distinct from database transactions, concurrency, and persistence, which require their own technical guarantees.
