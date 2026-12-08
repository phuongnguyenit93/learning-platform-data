# Moving Dependencies to Constructors in Small Steps

A long-lived Java application may work reliably yet be very hard to test and change because a business class **creates all its collaborators internally**. Whenever you need to change databases, swap notification adapters, or test an error path, developers have to modify the business class itself rather than just changing wiring configuration.

In **Dependency Injection (DI)**, the better design is for the class to **receive dependencies through its constructor**, while the application startup area (*composition root*) creates and connects the objects. However, migrating an entire system to DI in one big edit is risky: many constructors change simultaneously, callers break, scopes shift, and old behavior can unintentionally change.

This lesson belongs to the **Refactoring to DI** chapter of the **Dependency Injection** module. We will follow a **small-step roadmap with checkpoints after every step**: capture current behavior, create a dependency boundary, move one dependency at a time to the constructor, preserve temporary compatibility, move wiring to the composition root, and finally retire the legacy creation path. Every example uses **plain Java** before reaching for a DI container.

## 1. Initial problem: a class creating its own dependencies

Suppose a service accepts orders, saves them to a store, and records an audit event:

~~~java
// Illustrative code before refactoring; types are defined in the practice section.
final class OrderService {
    private final InMemoryOrderRepository repository =
            new InMemoryOrderRepository();
    private final ConsoleAuditSink audit =
            new ConsoleAuditSink();

    Receipt place(Order order) {
        repository.save(order);
        audit.record("order-placed:" + order.id());
        return new Receipt(order.id(), order.quantity());
    }
}
~~~

From the outside, callers only invoke `new OrderService()`. Inside, however, the service decides **which repository** and **where audit events go**. Those decisions do not belong to order-placement business logic.

Consequences:

- **Hard to swap implementations:** switching from an in-memory store to a database requires editing `OrderService`.
- **Hard to test failure paths:** you cannot easily pass a fake repository that intentionally throws an exception.
- **No control over sharing:** every `OrderService` creates its own store, even when multiple services need the same source of state.
- **Unclear lifecycle:** if the repository is replaced by an adapter holding a connection pool, the service easily ends up responsible for opening/closing resources.
- **Hard to configure per environment:** production, staging, and tests are all forced into the same internal choice.

**The goal of refactoring is not to delete every `new` call.** Instantiating a value object or an internal collection is usually harmless. We only need to externalize **dependencies whose implementation policy, configuration, scope, or test doubles need to vary**.

## 2. Principle of safe refactoring: every step must preserve a clear contract

A sound process tracks two axes:

1. **Behavior:** inputs, return values, exceptions, persisted state, important side effects, and the conditions triggering them.
2. **Wiring:** who creates dependencies, whether instances are shared, where configuration comes from, and who owns resource lifecycles.

Small steps let you verify **both axes** after every change, rather than debugging dozens of defects emerging from one massive diff.

| Phase | Small change | Acceptance criteria |
| --- | --- | --- |
| **0. Freeze behavior** | Write characterization tests around the existing API | Expected outcomes for critical flows are captured |
| **1. Create seam/port** | Place an abstraction around a varying dependency | Business logic and public behavior remain unchanged |
| **2. Move first dependency to constructor** | New constructor accepts repository; legacy path delegates temporarily | Existing callers keep working; tests can inject a fake repository |
| **3. Move next dependency to constructor** | Full constructor additionally accepts audit sink | Side effects can be tested without a real console |
| **4. Move instantiation to composition root** | Root chooses adapters and passes appropriate instances | No production callers depend on the old self-creation path |
| **5. Retire temporary bridge** | Remove or deprecate default constructor as planned | Final API is clean; ownership/scope are no longer hidden |

**Not everything has to happen in one commit.** Especially on a system serving live traffic, each step can be split into a small change and deployed independently after verification.

## 3. Step 0 — Characterization tests: confirming existing behavior

**Characterization tests** record the observable behavior of existing code before structural edits. That is different from claiming every legacy detail is good design: tests build a **safety net during change** while providing evidence for later discussions if behavior should be updated.

For `OrderService`, facts to capture might include:

- A valid order is saved and returns a receipt with the right ID and quantity.
- Duplicate orders with the same ID are not saved twice, per current policy.
- Audit is recorded only when saving succeeds.
- When saving fails, the error propagates per contract and no success audit event is emitted.

Before dependency injection is in place, some side effects are hard to observe directly. You can check through the **public API** or introduce a thin seam at the I/O boundary without changing business rules.

**Avoid overly coupled internal checks.** A test asserting `repository.save()` is called exactly once when call count itself is not part of the contract breaks easily during refactoring. Prefer **meaningful outcomes and side effects** over locking down every private helper path.

### What if existing behavior has bugs?

Do not automatically treat every old bug as an immutable spec. Classify clearly:

- **Current behavior to preserve** during structural refactoring.
- **Known bugs** to fix in a separate business change with explicit tests and decisions.
- **Uncertainties** requiring more data or contract clarification before modifying.

Changing DI APIs, altering persistence rules, and modifying retries all at once makes diffs hard to review and roll back. Separating **behavior-preserving refactoring** from behavior changes makes root causes much clearer.

## 4. Step 1 — Creating a small dependency boundary

In the old version, the field on `OrderService` has a concrete implementation type:

~~~java
private final InMemoryOrderRepository repository =
        new InMemoryOrderRepository();
~~~

Introduce a small **port** describing what the service needs, not every capability of the adapter:

~~~java
interface OrderRepository {
    void save(Order order);

    java.util.Optional<Order> findById(String id);
}

final class InMemoryOrderRepository implements OrderRepository {
    // Existing implementation can remain unchanged.
}
~~~

Next, change the field type to the interface while keeping the current initialization:

~~~java
private final OrderRepository repository =
        new InMemoryOrderRepository();
~~~

This step is **not yet constructor injection**, but it establishes a **seam**: the service now depends on a minimal contract rather than directly on a concrete class.

Key notes:

- Design the interface around **consumer needs**, rather than mechanically copying 30 methods from an infrastructure adapter.
- If there are multiple implementations or test doubles needed, a port provides clear value.
- If only one class exists with no reason to substitute it, you do not have to force an interface just to "follow DI rules." A constructor may accept a concrete class if that is a sensible contract.
- Keep the old adapter's semantics intact; avoid rewriting storage logic during an abstraction-only step.

**Checkpoint after step 1:** all flows documented in step 0 still produce the same results.

## 5. Step 2 — Injecting the first dependency while temporarily keeping the old path

Now move **repository** to the constructor. To avoid updating every caller at once, add a constructor accepting the dependency and have the no-arg constructor **delegate**:

~~~java
final class OrderService {
    private final OrderRepository repository;
    private final ConsoleAuditSink audit;

    // Temporary bridge so existing callers continue to compile.
    OrderService() {
        this(new InMemoryOrderRepository());
    }

    // New path for tests and composition root.
    OrderService(OrderRepository repository) {
        this.repository = java.util.Objects.requireNonNull(
                repository, "repository");
        this.audit = new ConsoleAuditSink(); // Not yet refactored.
    }

    // Business methods stay the same.
}
~~~

This step is small enough to swap the repository in tests without **forcing changes across all service creation sites**. The default constructor still represents the legacy choice; treat it as a **bridge scheduled for removal**, not a permanent configuration mechanism.

### Why constructor chaining helps

Using `this(new InMemoryOrderRepository())` routes both the legacy path and the new path through **one field-assignment and null-check location**, avoiding divergent wiring logic across constructors. Fields remain `final`, guaranteeing required dependencies are ready right after construction.

Avoid writing:

~~~java
OrderService(OrderRepository repository) {
    this.repository = repository != null
            ? repository
            : new InMemoryOrderRepository();
}
~~~

If a new caller accidentally passes `null`, a fallback like this **masks wiring bugs**. For required dependencies, **fail fast** with `Objects.requireNonNull`. If a default path is needed for compatibility, provide a **clearly named constructor or factory** rather than silently substituting for null.

**Checkpoint after step 2:** the legacy path works; the new path accepts a fake repository; order placement and save-error behavior remain unchanged.

## 6. Step 3 — Moving the second dependency to the constructor

Once the repository is injectable, extract the **audit sink** next:

~~~java
final class OrderService {
    private final OrderRepository repository;
    private final AuditSink audit;

    // Legacy bridge now delegates to the full constructor.
    OrderService() {
        this(new InMemoryOrderRepository(), new ConsoleAuditSink());
    }

    // Constructor for new callers.
    OrderService(OrderRepository repository, AuditSink audit) {
        this.repository = java.util.Objects.requireNonNull(
                repository, "repository");
        this.audit = java.util.Objects.requireNonNull(audit, "audit");
    }

    // Business methods no longer know how adapters are created.
}
~~~

`AuditSink` is a small interface:

~~~java
@FunctionalInterface
interface AuditSink {
    void record(String event);
}
~~~

At this point, **every dependency whose policy needs to vary** can be supplied externally. Tests can pass a `RecordingAuditSink` to inspect events instead of capturing and parsing console output. That is **testing outcomes at the side-effect boundary**; tests do not need to know how many internal helpers the service uses.

**Keep steps genuinely small:** if the code still contains `Clock.systemUTC()`, `new JdbcClient()`, or `System.getenv()` inside use cases, evaluate each remaining dependency the same way—you do not have to extract all three in one go. Only move to the constructor things whose **lifecycle or policy** must be managed from the outside.

### Do not alter default behavior during transition

If the old program logged audits to the console, the no-arg constructor should keep using `ConsoleAuditSink` during the compatibility phase. Replacing it with `event -> { }` (a No-Op) just to silence test output is a **behavioral change**; in systems requiring auditing, it can even drop critical events.

## 7. Step 4 — Moving dependency creation to the composition root

At this stage, the new constructor is ready for the composition root to wire:

~~~java
// Placed in application startup, not inside OrderService.
OrderRepository repository = new InMemoryOrderRepository();
AuditSink audit = new ConsoleAuditSink();

OrderService orders = new OrderService(repository, audit);
~~~

In production, the root can select `JdbcOrderRepository` or another adapter and supply its configuration, connection pool, and executor. In tests, the root passes `InMemoryOrderRepository` with `RecordingAuditSink`.

~~~mermaid
flowchart TD
    subgraph Before["Before refactoring"]
        OldCaller["Caller"] --> OldService["OrderService"]
        OldService -->|"self-instantiates"| OldRepo["InMemoryOrderRepository"]
        OldService -->|"self-instantiates"| OldAudit["ConsoleAuditSink"]
    end
    subgraph After["After refactoring"]
        Root["Composition root"] -->|"creates"| Repo["OrderRepository adapter"]
        Root -->|"creates"| Sink["AuditSink adapter"]
        Root -->|"constructor injection"| NewService["OrderService"]
        Repo -->|"passed in"| NewService
        Sink -->|"passed in"| NewService
        NewCaller["Caller"] --> NewService
    end
~~~

How dependencies are used does not change: `OrderService` still saves orders and records audits. Only **the authority to pick implementations** moved outward. This is **IoC** in practice: the business class uses dependencies without deciding how to create and wire them.

### Deliberate instance sharing

If multiple services need the same in-memory stateful repository, the root can create **one instance** and pass it to both. If they should not share state, the root creates separate instances. Decide based on **scope** requirements rather than forcing classes into the Singleton pattern.

With database adapters, multiple repository instances can share a connection pool without sharing identity. Sharing a **thread-safe pool/factory** differs from sharing **a request-bound session or active transaction**.

## 8. Complete Java 17 example: keeping old path, adding DI path, and testing

The following example represents an **intentional intermediate state**: `OrderService` now has full constructor injection while keeping a no-arg constructor so legacy callers can migrate gradually. It illustrates how a small step preserves compatibility while creating a **testing seam**.

Save the code into a single file `Main.java`. Types other than `Main` are package-private to run from one file. When organizing a real library, adjust `public`/package visibility appropriately.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record Order(String id, int quantity) {
    Order {
        Objects.requireNonNull(id, "id");
        if (id.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String orderId, int quantity) {}

interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        Objects.requireNonNull(order, "order");
        if (orders.containsKey(order.id())) {
            throw new IllegalArgumentException("Duplicate order");
        }
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}

@FunctionalInterface
interface AuditSink {
    void record(String event);
}

final class ConsoleAuditSink implements AuditSink {
    @Override
    public void record(String event) {
        System.out.println("AUDIT " + event);
    }
}

final class RecordingAuditSink implements AuditSink {
    private final List<String> events = new ArrayList<>();

    @Override
    public void record(String event) {
        events.add(event);
    }

    List<String> events() {
        return List.copyOf(events);
    }
}

final class OrderService {
    private final OrderRepository repository;
    private final AuditSink audit;

    // BRIDGE: retained while migrating legacy callers.
    OrderService() {
        this(new InMemoryOrderRepository(), new ConsoleAuditSink());
    }

    // DI PATH: application/test chooses dependencies.
    OrderService(OrderRepository repository, AuditSink audit) {
        this.repository = Objects.requireNonNull(
                repository, "repository");
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    Receipt place(Order order) {
        Objects.requireNonNull(order, "order");

        // Preserve business order: save succeeds before recording audit.
        repository.save(order);
        audit.record("order-placed:" + order.id());
        return new Receipt(order.id(), order.quantity());
    }

    Optional<Order> findById(String id) {
        return repository.findById(id);
    }
}

public class Main {
    public static void main(String[] args) {
        // 1. Legacy creation path still works.
        OrderService legacy = new OrderService();
        Order oldOrder = new Order("LEG-1", 1);
        Receipt oldReceipt = legacy.place(oldOrder);
        check(oldReceipt.equals(new Receipt("LEG-1", 1)),
                "Legacy path must return accurate receipt");
        check(legacy.findById("LEG-1").equals(Optional.of(oldOrder)),
                "Legacy path must still save order");

        // 2. DI path allows test doubles and observing behavior.
        InMemoryOrderRepository store = new InMemoryOrderRepository();
        RecordingAuditSink recorder = new RecordingAuditSink();
        OrderService injected = new OrderService(store, recorder);

        Order order = new Order("NEW-1", 2);
        Receipt receipt = injected.place(order);
        check(receipt.equals(new Receipt("NEW-1", 2)),
                "DI path must return accurate receipt");
        check(store.findById("NEW-1").equals(Optional.of(order)),
                "DI path must save order to injected store");
        check(recorder.events().equals(List.of("order-placed:NEW-1")),
                "DI path must record audit per contract");

        // 3. Duplicate ID: neither overwrites saved order nor emits new audit.
        boolean duplicateRejected = false;
        try {
            injected.place(new Order("NEW-1", 99));
        } catch (IllegalArgumentException expected) {
            duplicateRejected = true;
        }
        check(duplicateRejected, "Duplicate order must be rejected");
        check(store.findById("NEW-1").equals(Optional.of(order)),
                "Original order must remain intact");
        check(recorder.events().size() == 1,
                "Duplicate order must not emit new success audit");

        // 4. Failing fake repository: easy to test without a real DB.
        OrderRepository failingStore = new OrderRepository() {
            @Override
            public void save(Order ignored) {
                throw new IllegalStateException("Storage failure");
            }

            @Override
            public Optional<Order> findById(String id) {
                return Optional.empty();
            }
        };
        RecordingAuditSink failureRecorder = new RecordingAuditSink();
        OrderService failingService =
                new OrderService(failingStore, failureRecorder);

        boolean storageFailed = false;
        try {
            failingService.place(new Order("FAIL-1", 1));
        } catch (IllegalStateException expected) {
            storageFailed = true;
        }
        check(storageFailed, "Save error must propagate to caller");
        check(failureRecorder.events().isEmpty(),
                "Must not record success audit when save fails");

        // 5. Required dependency: do not silently replace null with default.
        boolean nullRejected = false;
        try {
            new OrderService(null, recorder);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected, "Constructor must reject missing repository");

        // 6. Root decides which instances are shared or isolated.
        OrderService isolated = new OrderService(
                new InMemoryOrderRepository(), new RecordingAuditSink());
        check(isolated.findById("NEW-1").isEmpty(),
                "Different repository must have separate state");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 Main.java
java Main
~~~

Expected output:

~~~text
AUDIT order-placed:LEG-1
PASS
~~~

What the tests verify:

1. **Behavioral compatibility:** the legacy `new OrderService()` path still saves orders and returns accurate receipts.
2. **Replaceable dependencies:** `OrderService(repo, audit)` accepts any fake/test double.
3. **Business outcomes:** saves properly, emits no new audit on duplicate IDs, and emits no success audit when saving fails.
4. **Fail-fast wiring:** passing `null` for a required dependency is rejected.
5. **Scope control:** callers can provide separate repositories for separate services.

**Intentional limitations:** the example uses `HashMap`, so it has no concurrency control; duplicate-key checking and saving sit in a simple method rather than a production transaction. If a real JDBC adapter handles concurrent requests, unique constraints and atomicity are required at the storage layer. A successful save followed by a failed audit also requires a dedicated policy if auditing is mandatory; DI alone does not create transactions spanning two systems.

## 9. Step 5 — Migrate all callers before retiring the bridge

Once production code uses the dependency-accepting constructor and wiring lives at the root, the default constructor can be removed **after assessing compatibility impact**:

~~~java
final class OrderService {
    private final OrderRepository repository;
    private final AuditSink audit;

    OrderService(OrderRepository repository, AuditSink audit) {
        this.repository = java.util.Objects.requireNonNull(repository);
        this.audit = java.util.Objects.requireNonNull(audit);
    }

    // No more OrderService() self-instantiating adapters.
}
~~~

This is the **final target state**; it does not need to happen in the very commit that introduces the new constructor. For a published public library, deleting a constructor is a **breaking change** at both source and binary compatibility levels. Deprecate it and schedule removal across releases instead of deleting abruptly.

A suitable migration workflow:

1. Add the new constructor and keep the legacy path.
2. Migrate **one group of callers** to the composition root.
3. Verify behavior, error paths, and scope.
4. Migrate remaining callers, locating every direct instantiation site.
5. Once nothing relies on the bridge and compatibility policy allows, remove the old constructor or publish deprecation.

If a caller genuinely needs an intentional default configuration, create a **clearly named factory at the application layer**. Avoid leaving business services saddled with uncontrolled infrastructure defaults.

## 10. Scope and ownership must not shift silently during refactoring

DI changes more than object creation syntax. Moving dependency creation to the composition root can **accidentally alter its lifecycle**.

Before refactoring, every `OrderService` owned its own `InMemoryOrderRepository`. After refactoring, if the root supplies the same repository to multiple services, they suddenly **share data**. That may be intentional—or a bug.

Likewise, if the service previously opened a connection per operation and the root switches to a single application-wide session, you can introduce thread-safety bugs or interleaved transactions. Never equate "fewer `new` calls" with better design.

| Check question | Why it matters |
| --- | --- |
| Was the dependency previously created **per service/per request/per call**? | Preserve or deliberately revise scope based on real needs |
| Does it hold mutable state? | Sharing an instance can cause contention or data leaks |
| Does it have `close()` or hold external resources? | Must clearly assign who owns it after the move |
| Do multiple services share it? | Ensure the exact shared instance is injected where needed |
| Do callbacks or async tasks continue running after the method returns? | Resource must outlive its last use |
| Will a DI container manage it after migration? | Verify how the container creates, manages, and closes instances per registration |

### Ownership example when migrating a JDBC repository

Suppose the root creates a shared `ConnectionPool`, creates `JdbcOrderRepository(pool)`, and injects the repository into `OrderService`. Then:

- **The composition root or lifecycle manager** typically owns the pool.
- `JdbcOrderRepository` **borrows** the pool; it should not close the pool after a single `save`.
- A transaction/connection borrowed per operation must be returned per the adapter's contract.
- The business service must never call `pool.close()` because it does not own the pool.

Constructor-injection refactoring must therefore include **defining ownership**. Do not push `close()` onto every consumer simply because the consumer used to instantiate the resource directly.

## 11. Refactoring order when a class has many dependencies

In a class with 5–10 dependencies, pushing everything into the constructor at once causes code conflicts and scatters test focus. Prioritize by these criteria:

- **Dependencies causing hard-to-control side effects** such as databases, networks, or filesystems.
- **Dependencies causing flaky tests** such as system clocks, random generators, or environment variables.
- **Dependencies needing different implementations per environment**.
- **Dependencies with unclear scope/ownership**.
- **Dependencies inflating the class's responsibilities**.

A typical order: extract repository port → inject repository → inject notifier/audit → move config and clock to root → clarify resource lifecycles → migrate callers → drop old path.

Do not turn DI into "one interface per field." Value objects like `Order`, `Receipt`, `Money`, or collections serving an algorithm can stay locally constructed. Constructors should express **long-lived collaborators required for an object to fulfill its role**, not become buckets for every method argument.

### What if the constructor already has too many parameters?

That may signal the class is taking on too many responsibilities—not a problem to hide behind a "bag of services" or service locator. Consider:

- Can a group of responsibilities be extracted into a clear collaborator?
- Are several dependencies used in only one method and better passed as method parameters?
- Are there **value** configurations that belong in a named immutable config object?
- Which dependencies are truly required for the object to always be in a valid state?

Avoid stuffing everything into a `Map<String, Object>` or `GlobalServices.get(...)`. Those hide dependencies instead of fixing the design.

## 12. Pitfalls during migration

### 12.1. Changing everything at once

Extracting ports, changing databases, altering retry strategies, adding caches, and editing business logic together makes finding the source of bugs very hard. Keep each step small enough to roll back and compare outcomes.

### 12.2. Using a null fallback to avoid updating callers

~~~java
OrderService(OrderRepository repository) {
    this.repository = repository == null
            ? new InMemoryOrderRepository()
            : repository;
}
~~~

This masks configuration errors and can let production silently run against an in-memory store. For required dependencies, use `requireNonNull` and fix wiring at the composition root.

### 12.3. Using constructor injection while still calling `new` inside methods

~~~java
void place(Order order) {
    OrderRepository repository = new InMemoryOrderRepository();
    repository.save(order);
}
~~~

Even when the constructor accepts `repository`, creating one inside the method bypasses the injected instance. Use `this.repository` consistently across all code paths.

### 12.4. Putting dependencies into a static global registry

Replacing `new X()` with `GlobalRegistry.get(X.class)` inside a service turns object creation into **implicit dependency lookup**. Callers and tests still struggle to see and replace dependencies. Constructor injection is better for required dependencies.

### 12.5. Keeping the infrastructure-selecting default constructor permanently

A temporary compatibility default constructor is helpful. Letting it remain the long-term production path scatters configuration, hides adapter choices, and obscures scopes. Track its removal as an explicit migration step.

### 12.6. Unintentionally changing instance identity

For example, switching from one `InMemoryOrderRepository` per service to a single shared repository changes observable results. Decide and test scope intentionally rather than assuming equivalence.

### 12.7. Missing cleanup paths when transferring creation authority

When the root begins creating a shared pool/client, it also needs rules for closing it after consumers stop using it. If a factory still creates sessions per call, each session still needs clear ownership and cleanup.

### 12.8. Substituting unit tests with fakes for real wiring tests

Unit tests prove the service works with injected dependencies; they **do not prove** the production root wired the right repository, audit sink, config, and scope. Add appropriate wiring/integration tests as callers migrate.

## 13. Testing inside each refactoring slice

Each slice should have a **verification checkpoint**, rather than running tests only at the very end.

| Change slice | What to verify |
| --- | --- |
| Before refactoring | Existing API behavior and important side effects |
| After creating interface/port | No change in outcomes; legacy adapter implements contract properly |
| After injecting repository | Tests can inject failing fakes; legacy callers still run |
| After injecting audit | Correct event on success; no success event when save fails |
| After moving to composition root | Production uses right adapter and shares instances where intended |
| After fixing scope/lifecycle | Resource closing rules exist; short-lived contexts are not retained too long |
| After removing legacy path | No callers depend on default constructor; compatibility meets policy |

In `Main.java`, the `check(...)` assertions use plain Java so learners can focus on DI. Real projects can use JUnit and test double frameworks while keeping the same principle: **test behavior and contracts first, internal interaction details second**.

A *wiring test* can assemble the production object graph and verify the right implementations are supplied; an *integration test* against a real database checks constraints and transaction management. Do not try to verify everything with a single test type.

## 14. Checklist before considering a refactoring complete

Review briefly across these areas:

**Behavior:** inputs, outputs, exceptions, and significant side effects match the chosen contract. Bug fixes are kept distinct from structural refactoring.

**Dependency visibility:** constructors list all required collaborators; dependencies are no longer hidden inside use-case `new` calls, static registries, or in-service environment reads.

**Composition root:** creates and configures environment-appropriate adapters; passes the right instances to the right consumers; chooses scopes intentionally.

**Lifecycle:** resources created by the root/factory have explicit owners; borrowed resources are not closed by consumers, nor are caller-owned resources leaked; async tasks respect real lifetimes.

**Tests:** characterization tests, unit tests via fakes, and wiring/integration tests exist as needed; assertions do not needlessly lock down helpers or internal call order.

**Compatibility:** old constructors are retained/deprecated/removed on an announced schedule; no hidden fallbacks silently corrupt production configuration.

## 15. Practice exercises

**Exercise 1 — Splitting a refactoring into three commits.** A `ReportService` instantiates `JdbcReportRepository` and `EmailSender`. Propose three small commits to move both dependencies to the constructor while keeping legacy callers working during transition. Note protective tests at the end of each commit.

**Exercise 2 — Testing save failure.** In `Main.java`, replace the fake repository with an implementation throwing `IllegalStateException` inside `save()`. Verify the service propagates the error and emits no success audit event.

**Exercise 3 — Scope.** Two services need to read the same state from an in-memory repository, but different requests must use separate `RequestContext` instances. Sketch the composition root creating the shared dependency and per-request scope; explain why a global context must not be used.

**Exercise 4 — Ownership rules.** During refactoring, a service switches from creating its own HTTP client to receiving one from the root. Who closes the client? If the client is shared with another service, what goes wrong if the old service still calls `close()`?

**Exercise 5 — Constructor compatibility.** A library published `OrderService()`. Propose a migration path to `OrderService(OrderRepository, AuditSink)` taking deprecation and source/binary compatibility into account.

## 16. Check your understanding

**Question 1.** Why write characterization tests before refactoring? **To** observe and protect critical behavior, avoiding unintentional business changes while altering dependency structure.

**Question 2.** Do all dependencies need to move to the constructor in one commit? **No.** You can move one dependency at a time, keep the legacy creation path temporarily, and test at each checkpoint.

**Question 3.** Is a default constructor calling `this(new DefaultRepository(), new DefaultAudit())` always a good final design? **No.** It is useful as a compatibility bridge; long term, the assembler should choose adapters and scopes explicitly.

**Question 4.** Why shouldn't you accept `null` and fall back to a default repository? **Because** it hides wiring bugs and can cause production to run with an unintended implementation.

**Question 5.** After refactoring, why pay attention to resource ownership? **Because** where pools/clients are created has changed, so who closes them and when must be defined to avoid leaks or premature closure.

**Question 6.** Do unit tests with fakes replace composition root integration tests? **No.** Unit tests verify service behavior; integration/wiring tests verify adapter selection, scope, lifecycle, and real infrastructure.

## Key takeaways

- **Refactor to DI in small slices**: protect behavior first, create a seam, move one dependency to the constructor, verify, and then move the next dependency.
- **Constructor injection** surfaces required dependencies; use `Objects.requireNonNull` instead of silent fallbacks that hide configuration errors.
- **Constructor chaining** keeps old callers working during migration, but the default creation path must have a **clear retirement plan or compatibility policy**.
- **The composition root** is where implementations are chosen, instances are created, scopes are decided, and resources are managed. Do not replace `new` with a service locator or global registry.
- **Preserving behavior does not mean preserving every implementation detail**. Test outcomes and important side effects after each step, then add wiring/integration tests to verify the production object graph.
