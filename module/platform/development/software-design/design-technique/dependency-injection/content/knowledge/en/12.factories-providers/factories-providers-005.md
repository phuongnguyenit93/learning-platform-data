# Provider, Supplier, and Semantics of Fresh Creation vs. Returning a Shared Instance

In **Dependency Injection (DI)**, passing a dependency directly via a constructor is a simple way to state that a service needs that object to do its job. However, sometimes a service needs to **obtain an object while performing business work**, such as opening a separate file export session per run, creating a unit of work per request, or deferring the initialization of a resource-heavy client. In those cases, you can pass a **Supplier**, **Provider**, or **factory** instead of a pre-built instance.

A common pitfall is: **receiving a `Supplier<T>` or `Provider<T>` does not by itself state whether each call to `get()` creates a new object or returns the same object**. That rule resides in the registration, implementation, scope, and contract supplied by the composition root.

This lesson belongs to the **Factory and Provider** chapter of the Dependency Injection module. We will practice **constructor injection, composition root, scope, and lifecycle management in plain Java**, then connect those concepts to how a DI container resolves Providers based on configuration. The focus is on accurately determining **object identity, allocation timing, and resource ownership**.

After this lesson, you can:

- Distinguish a **dependency instance** from an **object capable of providing a dependency**.
- Explain accurately the roles of `java.util.function.Supplier<T>` and Provider in DI frameworks.
- Distinguish **fresh creation every time**, **shared instance**, **lazy initialization then shared**, and **reuse within a defined scope**.
- Write clear contracts for factories/providers, avoiding retrieving the wrong instance or closing a shared resource.
- Assemble a plain Java program, and test the number of created instances and resource closing states.
- Recognize when to inject a dependency directly via constructor and when to use a Supplier/Provider/factory.

## 1. Injecting an Instance Differs from Injecting the Capability to Obtain an Instance

With direct constructor injection:

~~~java
final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }
}
~~~

The composition root passes **one concrete reference** into `ReportService` when constructing the service. Throughout the service's lifetime, the `repository` field points to that reference, unless the design includes a separate replacement mechanism.

If replaced with `Supplier<ReportRepository>`:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class ReportService {
    private final Supplier<ReportRepository> repositories;

    ReportService(Supplier<ReportRepository> repositories) {
        this.repositories = Objects.requireNonNull(repositories);
    }

    void generate() {
        ReportRepository repository =
                Objects.requireNonNull(repositories.get());
        // Use repository for the current generate invocation.
    }
}
~~~

The service now holds a **dependency-providing object**. It decides **when** to call `get()`, yet **does not know** whether `get()` creates a new instance or reuses one.

There are two levels of identity to distinguish:

1. **Identity of the Supplier/Provider**: the service may keep the exact same Supplier object across many calls.
2. **Identity of the returned object**: the Supplier may return the same instance, create a new one, or fetch from the current context.

Thus, seeing `this.repositories` as a `final` field **does not** mean every result of `repositories.get()` is the same repository. `final` only fixes the reference to the Supplier itself.

## 2. What Does `Supplier<T>` Guarantee and Not Guarantee?

`Supplier<T>` is a standard Java functional interface in the `java.util.function` package. It has a single method:

~~~java
@FunctionalInterface
public interface Supplier<T> {
    T get();
}
~~~

That is the minimal signature for **supplying a value when requested**. Java **does not inherently guarantee**:

- Each `get()` creates a new object.
- Each `get()` returns the same instance.
- The object is initialized only once.
- The Supplier is automatically safe when multiple threads call it concurrently.
- `get()` will not return `null` or throw an exception.
- The Supplier owns, closes, or automatically releases the returned resource.

Those properties must be described in **the usage contract** and implemented at the **composition root** or specific factory.

### Three Suppliers of the Same Type, Three Different Meanings

~~~java
import java.util.function.Supplier;

// 1. Creates a new object on each get().
Supplier<Object> fresh = Object::new;

// 2. Returns a previously created object.
Object sharedInstance = new Object();
Supplier<Object> shared = () -> sharedInstance;

// 3. Creates only on the first get(), then returns the same instance.
// Memoized is defined in a later section.
Supplier<Object> lazyShared = new Memoized<>(Object::new);
~~~

When invoked:

~~~java
System.out.println(fresh.get() == fresh.get());      // false
System.out.println(shared.get() == shared.get());    // true
System.out.println(lazyShared.get() == lazyShared.get()); // true
~~~

In this example, `Object::new` actually calls the constructor each time it executes, whereas `shared` captures a pre-built reference. `Memoized` implements a caching mechanism to avoid calling the factory again after the first call.

**Do not guess from the `Supplier<Object>` type.** All three variables above have the same compile-time type, yet produce different identity behaviors. If business logic requires a fresh session every time, the contract must state that requirement clearly and tests must catch a Supplier returning an old session.

## 3. How Does a Provider Differ from a Supplier?

In a DI context, a **Provider** is typically a contract for obtaining a dependency via an API like `get()` and may be managed by a container. For instance, a Jakarta Inject-based API uses `jakarta.inject.Provider<T>`; some frameworks also offer their own provider mechanisms.

Common points:

- The consumer holds a **handle** to fetch the dependency when needed.
- `get()` returns an object according to a configured or implemented policy.
- Dependency retrieval can happen later than consumer construction.

Important differences:

| Criterion | Java `Supplier<T>` | Provider supplied by a DI framework |
| --- | --- | --- |
| Where defined | Java standard library | Corresponding DI API or framework |
| Core API | `T get()` | Usually `T get()`; additional capabilities vary by API |
| Object source | Lambda, method reference, or arbitrary class | Usually tied to container bindings/registrations |
| Scope semantics | Determined by code supplying the Supplier | Determined by container scope configuration and resolution rules |
| Requires a DI container? | No | Usually yes if you want the container to resolve it; the interface itself does not require a specific container |
| Guarantees new instance per `get()`? | No | **Not by default**: depends on scope and framework |
| Plain Java testing | Can pass lambdas/fakes directly | Can build fakes if the API permits; no need to boot the full container for unit tests |

Do not equate Provider with "a factory that always creates new objects". For example, a container can be configured to provide:

- **Singleton**: multiple retrievals of a dependency return the same registered instance.
- **Unscoped/transient**: may create a new instance on each resolution, per container rules.
- **Request-scoped**: within one request returns the object bound to that request; another request may receive a different instance.
- **Custom scope**: the object is shared per transaction, job, or application-defined boundary.

Details on when a provider returns a proxy, a real object, or fails outside a scope depend on the framework. **Read the scope contract of the technology you use**, rather than inferring behavior from the Provider type alone.

## 4. Four Semantics to Distinguish: Fresh, Shared, Lazy, and Scoped

Two independent questions are:

1. **When is the object created/retrieved?** At bootstrap, on the first `get()` call, or on each need?
2. **Within what boundary is the object reused?** Not reused, application-wide, within one request, or within one unit of work?

| Provisioning style | Creation example | What does each call receive? | When is it usually appropriate? |
| --- | --- | --- | --- |
| **Per-call / fresh** | `() -> new ExportSessionImpl()` | New instance per `get()` | Independent working sessions per operation |
| **Shared / eager** | `T one = new T(); () -> one` | Same pre-created instance | Immutable configuration, safely shared collaborators |
| **Lazy shared** | `new Memoized<>(T::new)` | Created on first call, reused afterward | Expensive initialization where only one instance is needed |
| **Scoped** | Scope-managed provider | Same instance within a scope, different across scopes | Request context, unit of work, per-task session |

A **lazily creating** Supplier is not necessarily **shared**: `() -> new T()` also creates objects only when called, yet may create a new one every time. Conversely, a **singleton** may be created eagerly or lazily.

~~~mermaid
flowchart TD
    S["Consumer calls get()"] --> P{"Object provisioning policy?"}
    P -->|"Create new each time"| A["Instance A, then B, then C"]
    P -->|"Shared"| B["Same pre-created instance"]
    P -->|"Lazy + memoize"| C["Created on first call, then same instance"]
    P -->|"Scoped"| D["Same instance within current scope"]
~~~

The criterion to evaluate is **contract correctness**. A service performing two steps within the same unit of work may need the same session; a service exporting two independent reports may need two sessions. There is no universal rule that "Provider is always better than Supplier" or "always create new".

## 5. Complete Example: One New Session Per Document Export

Suppose each document export requires its own `ExportSession` because the session holds job state and must close when finished. `ExportService` outlives individual exports, so we inject a **Supplier that creates a new session** instead of a specific session instance.

Save the following **Java 17+** program as `Main.java`. No DI container or external libraries are needed.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

record Document(String id) {
    Document {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid document id");
        }
    }
}

interface ExportSession extends AutoCloseable {
    void write(Document document);

    @Override
    void close();
}

interface ExportLog {
    void record(String documentId);
}

// Simulated adapter: prints to console, does not export a real file.
final class ConsoleExportSession implements ExportSession {
    private final int sequence;
    private boolean closed;

    ConsoleExportSession(int sequence) {
        this.sequence = sequence;
    }

    @Override
    public void write(Document document) {
        if (closed) {
            throw new IllegalStateException("Session already closed");
        }
        System.out.println(
                "WRITE " + document.id() + " via session " + sequence);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("CLOSE session " + sequence);
        }
    }
}

final class InMemoryExportLog implements ExportLog {
    private final List<String> ids = new ArrayList<>();

    @Override
    public void record(String documentId) {
        ids.add(documentId);
    }

    List<String> ids() {
        return List.copyOf(ids);
    }
}

// Consumer: receives capability to open a session, does not choose implementation.
final class ExportService {
    private final Supplier<ExportSession> sessionFactory;
    private final ExportLog log;

    ExportService(
            Supplier<ExportSession> sessionFactory,
            ExportLog log) {
        this.sessionFactory =
                Objects.requireNonNull(sessionFactory, "sessionFactory");
        this.log = Objects.requireNonNull(log, "log");
    }

    void export(Document document) {
        Objects.requireNonNull(document, "document");

        // Factory contract: returns a NEW session, owned by the caller.
        try (ExportSession session = Objects.requireNonNull(
                sessionFactory.get(), "sessionFactory.get()")) {
            session.write(document);
            log.record(document.id());
        }
    }
}

// Composition root: chooses, creates, and wires collaborators.
public class Main {
    public static void main(String[] args) {
        AtomicInteger nextId = new AtomicInteger();

        // Each get() call creates an independent session.
        Supplier<ExportSession> perExport =
                () -> new ConsoleExportSession(nextId.incrementAndGet());

        // One shared log for both exports in the console example.
        InMemoryExportLog log = new InMemoryExportLog();
        ExportService service = new ExportService(perExport, log);

        service.export(new Document("DOC-1"));
        service.export(new Document("DOC-2"));

        System.out.println("Log entries: " + log.ids().size());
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
WRITE DOC-1 via session 1
CLOSE session 1
WRITE DOC-2 via session 2
CLOSE session 2
Log entries: 2
~~~

### Reading the Object Creation and Closing Flow

1. `Main` creates `perExport`, a Supplier holding the recipe to instantiate a session. Creating the Supplier itself **does not** create a `ConsoleExportSession`.
2. `Main` injects the Supplier and `ExportLog` into `ExportService`'s constructor. This is **manual DI** at the composition root.
3. When `export(DOC-1)` runs, `sessionFactory.get()` creates session 1. `try-with-resources` closes session 1 upon completion.
4. When `export(DOC-2)` runs, `get()` creates **a different session 2**. The two operations do not share session state.
5. `ExportLog` is created once and shared; this is a scope choice made by the composition root, not dictated by Supplier syntax.

`InMemoryExportLog` uses `ArrayList` in this sequential example. If `ExportService` is shared on a multi-threaded server, the log adapter must be designed to be concurrency-safe or replaced with an appropriate implementation.

**Ownership rule is critical:** in the example, `ExportService` is allowed to close the session because `sessionFactory.get()`'s contract promises a fresh session owned by the current export. If someone swapped the factory for `() -> sharedSession`, the first export would close the shared session and the next export would fail. That is a **contract violation** even though the code still compiles.

## 6. When You Want to Return a Shared Instance

Not every dependency should be recreated when `get()` is called. For example, an **immutable** fee policy that holds no per-request state can be safely shared.

~~~java
record FeePolicy(long fixedCents) {
    FeePolicy {
        if (fixedCents < 0) {
            throw new IllegalArgumentException("Negative fee");
        }
    }

    long calculate(long amountCents) {
        return amountCents + fixedCents;
    }
}

// Composition root:
FeePolicy policy = new FeePolicy(500);
java.util.function.Supplier<FeePolicy> shared = () -> policy;

// Regardless of how many times called, the result is the same reference.
System.out.println(shared.get() == shared.get()); // true
~~~

This code illustrates **predetermined sharing**, not lazy creation: `policy` is created immediately when the composition root runs. Using a `record` with immutable values makes sharing simpler.

However, if the consumer **always** needs a single `FeePolicy`, direct constructor injection is usually clearer:

~~~java
final class PriceService {
    private final FeePolicy policy;

    PriceService(FeePolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }
}
~~~

Using `Supplier<FeePolicy>` just to wrap a mandatory dependency with no deferral or scoping reason generally makes the API harder to read. Use Supplier when the consumer truly needs **control over when to retrieve** the value.

### Memoization: Create on First Call, Reuse Thereafter

A plain Java way to lazily initialize and share:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class Memoized<T> implements Supplier<T> {
    private final Supplier<? extends T> source;
    private boolean initialized;
    private T value;

    Memoized(Supplier<? extends T> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public synchronized T get() {
        if (!initialized) {
            T created = Objects.requireNonNull(source.get(), "source.get()");
            value = created;
            initialized = true;
        }
        return value;
    }
}
~~~

With this implementation:

- Once initialization succeeds, all subsequent `get()` calls return **the same reference**.
- `synchronized` prevents multiple threads from concurrently running a successful initialization; it **does not make `T` itself thread-safe** when threads use `T`.
- If `source.get()` throws an exception or returns `null`, that attempt fails and subsequent calls can retry because `initialized` remains `false`.
- `Memoized` **does not automatically close** the created object. If `T` owns sockets, connections, or thread pools, you must add appropriate ownership and shutdown mechanisms.

Do not use this memoization pattern for sessions that must be **fresh every time**. Memoization intentionally changes the policy from "create new" to "share after first creation".

## 7. Scoped Provider: Same Instance Within One Task, Different Across Tasks

Between the two extremes of "new every time" and "application-wide shared", many systems need **the same object within a single unit of work**. For example, a discount service and an approval service must use the same context managing order state for one operation.

~~~text
Task A:
  provider.get() -> WorkContext #A
  provider.get() -> WorkContext #A

Task B:
  provider.get() -> WorkContext #B
  provider.get() -> WorkContext #B

#A != #B
~~~

In DI frameworks with scopes, a provider can be configured to resolve from the current task's context. **Do not assume `Provider.get()` automatically has this semantics**: the outcome depends on binding and scope. Calling it outside an active scope may even throw an error, or return a framework-specific proxy.

In plain Java, the clearest approach is to **create a context at the task boundary and pass the same reference**:

~~~java
// Assuming WorkContext exists and both services receive it via constructor.
try (WorkContext context = new WorkContext(store)) {
    DiscountService discounts = new DiscountService(context);
    ApprovalService approvals = new ApprovalService(context);

    discounts.discount(orderId);
    approvals.approve(orderId);

    context.commit();
}
~~~

This snippet illustrates a scope boundary, not a standalone Java example. The same `context` is shared during the task, even though the two services may be short-lived. When starting a new task, the composition root creates another `WorkContext`.

**Common mistake:** each step independently calls a fresh-creating Supplier:

~~~java
// If the factory creates a new one every time, the two services get two different contexts.
DiscountService discounts =
        new DiscountService(contextFactory.get());
ApprovalService approvals =
        new ApprovalService(contextFactory.get());
~~~

This can break entity identity consistency within the same operation. If the contract requires **one context per task**, obtain it **once** at the task-start boundary and pass the same instance to all steps.

Conversely, if a container's provider already manages the unit-of-work scope, calling `get()` multiple times may return the same instance while the scope is active. Verify that via the scope specification and meaningful behavioral tests rather than relying on assumptions about call counts.

## 8. Explicitly Named Factories Help Express Object Creation Contracts

`Supplier<T>` has only `get()`, so when lifecycle requirements are strong, you can write an interface **in the language of the application**:

~~~java
interface ExportSessionFactory {
    /**
     * Opens a new, independent session owned by the caller.
     * Caller must call close() after use.
     */
    ExportSession open();
}
~~~

Compared to `Supplier<ExportSession>`, the name `open()` and Javadoc help readers recognize that creating a session **allocates resources** along with a closing obligation. If creation requires runtime data, the factory can take parameters:

~~~java
interface ExportSessionFactory {
    ExportSession open(String tenantId);
}
~~~

A `Supplier<T>` fits when no runtime parameters are needed and `get()` is expressive enough. A specialized factory fits when multiple parameters, distinct result types, or an explicit ownership contract are required. Both can be injected via constructors.

**You do not need a factory interface for every `new`.** If an object is a short-lived value like `new Document(id)`, creating it inside business code can be completely normal. What matters is separating **choosing, configuring, and owning collaborators** from business code, not forbidding all object instantiation.

## 9. Ownership Boundaries and Error Handling

When a factory returns a closeable resource, the application must state clearly **who owns** the result:

| Provider/factory contract | Which party usually closes? | What to avoid |
| --- | --- | --- |
| Opens **a new instance owned by caller** | Caller using `try-with-resources` or closing at the right time | Forgetting to close when an error occurs |
| Returns **a shared instance belonging to application runtime** | Composition root or lifecycle manager | Consumer closing it after one operation |
| Returns **an instance bound to request/work scope** | Scope manager | Keeping a reference and using it after the scope expires |
| Returns **an immutable value with no resources** | No need to close | Adding unnecessary closing mechanisms |

In the `ExportService` example, `try-with-resources` ensures the session is closed if `write` or `log.record` throws an exception. Closing the session **does not mean** the document export was rolled back or had no external side effects. If a partial write fails, retry policy and consistency must be designed separately.

Consider also:

- **Null:** may the provider return `null`, or must it always return a valid instance? The example above uses `Objects.requireNonNull` to catch errors right at the resource retrieval boundary.
- **Creation failure:** if `get()` fails, should the consumer retry or fail? Never retry blindly when creation has side effects or lacks idempotency.
- **Closing failure:** resources may fail during `close()`. `try-with-resources` preserves the primary exception and attaches close exceptions as suppressed exceptions per Java rules.
- **Scope:** a long-lived singleton must not retain a reference to a short-lived object after its scope ends.
- **Concurrency:** if sharing a mutable dependency, verify thread safety; `Supplier` or Provider does not automatically synchronize calls to the obtained object.

## 10. Testing the Contract: Fresh Every Time, Properly Closed, and Not Logged on Failure

A good test for a provider checks **expected semantics**, not just that `get()` returns a non-null object. For `ExportService`, we want each export to get a new session; each session to be closed; and the session still closed even when `write` fails.

Save `ExportServiceTest.java` alongside `Main.java` from section 5:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class ExportServiceTest {
    static final class FakeSession implements ExportSession {
        final int id;
        final boolean failOnWrite;
        boolean closed;
        int writes;

        FakeSession(int id, boolean failOnWrite) {
            this.id = id;
            this.failOnWrite = failOnWrite;
        }

        @Override
        public void write(Document document) {
            if (closed) {
                throw new IllegalStateException("Use after close");
            }
            writes++;
            if (failOnWrite) {
                throw new IllegalStateException("Simulated write failure");
            }
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        AtomicInteger created = new AtomicInteger();
        List<FakeSession> opened = new ArrayList<>();

        Supplier<ExportSession> fresh = () -> {
            FakeSession session =
                    new FakeSession(created.incrementAndGet(), false);
            opened.add(session);
            return session;
        };

        InMemoryExportLog log = new InMemoryExportLog();
        ExportService service = new ExportService(fresh, log);

        service.export(new Document("TEST-1"));
        service.export(new Document("TEST-2"));

        check(created.get() == 2, "Must create two sessions");
        check(opened.get(0) != opened.get(1),
                "Must not reuse the same session");
        check(opened.get(0).closed && opened.get(1).closed,
                "Each session must be closed");
        check(opened.get(0).writes == 1 && opened.get(1).writes == 1,
                "Each session must be written once");
        check(log.ids().equals(List.of("TEST-1", "TEST-2")),
                "Successful exports must be logged");

        FakeSession failing = new FakeSession(99, true);
        ExportService failingService =
                new ExportService(() -> failing, id -> {
                    throw new AssertionError("Must not log failed write");
                });

        boolean failed = false;
        try {
            failingService.export(new Document("FAIL"));
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed, "Expected write failure");
        check(failing.closed, "Failed session must still be closed");

        System.out.println("PASS");
    }
}
~~~

Run:

~~~bash
javac Main.java ExportServiceTest.java
java ExportServiceTest
~~~

Expected output: `PASS`.

This test verifies the **fresh-creation and resource-closing contract** of a Supplier given to `ExportService`. If someone accidentally replaced `fresh` with a Supplier returning a shared session, `opened.get(0) != opened.get(1)` or the check on operating on a closed session would catch the discrepancy.

Note: the test uses `ArrayList` and mutable state in a single-threaded program; it is not a concurrency test of a production provider. If an implementation has multiple threads calling `get()`, add race condition and scope tests accordingly.

## 11. Common Design Mistakes

| Symptom | Problem | How to fix |
| --- | --- | --- |
| Injecting `Supplier<T>` and assuming every `get()` is a new object | The Supplier type makes no such promise | Document a per-call contract and test identity |
| Using `() -> sharedClient` yet consumer closes on every use | Accidentally closes shared resource | Let the composition root owner manage closing |
| Injecting `Provider<RequestContext>` into a singleton and calling outside a request | Current scope may not exist | Resolve only within valid scope boundaries |
| Consumer calls provider twice in one transaction that needs a shared session | May receive two different instances | Retrieve once at task boundary and pass the same reference |
| Memoizing a mutable non-thread-safe object | Multiple requests share unsafe state | Use an immutable/thread-safe object or change scope |
| Using Provider only to hide cycle `A → B → A` | Defers initialization error; circular dependency remains | Revisit responsibility boundaries and data flow |
| Letting business logic call `GlobalContainer.get(...)` | Turns provider into service locator, hides dependencies | Inject strongly typed factories/providers via constructor |
| Using factories for every tiny value, including temporary DTOs | Adds needless indirection | Introduce abstraction only for real creation policies or scopes |
| Test checks `get() != null` and stops | Fails to verify identity, ownership, errors, or scope | Test creation counts, closing, retries, and scoped behavior |

### Distinguishing a Provider from Dodging a Dependency Cycle

A cycle like `A -> Provider<B> -> B -> A` may not block immediate startup if obtaining `B` is deferred. However, **the bidirectional business relationship still exists**, and calling `get()` may hit the cycle at runtime. Use a provider only when it solves **a valid object creation/retrieval need**; do not treat successful container startup as proof that the cycle has been fixed.

## 12. Process for Choosing Provider, Supplier, or Direct Instance

1. **State the collaborator's role:** is the dependency required right when the consumer is constructed?
2. **Ask about identity:** does each operation need a new instance, one application-wide instance, or one instance per scope?
3. **Ask about timing:** initialize eagerly, only on first use, or on every call?
4. **State ownership:** who closes the resource on success or failure?
5. **Choose the simplest API:** pass the instance directly for stable dependencies; Supplier for simple parameterless provisioning; named factory for complex creation contracts or runtime parameters.
6. **Put decisions in the composition root:** create, configure, wire, and choose scopes at the application boundary; keep business services depending on appropriate contracts.
7. **Test lifetime contracts:** verify `==` when same object is needed, `!=` when different objects are needed, creation counts, scope boundaries, and `close()` behavior.
8. **Scale intentionally to a container:** register bindings/scopes according to the agreed contract; never assume a Provider's semantics from its type name alone.

### Self-Check

**Scenario A:** `Supplier<Worker> workers = Worker::new;`. Do two calls to `workers.get()` yield the same Worker?

**No**, if `Worker::new` actually calls a new constructor each time with no wrapping layer. Yet that is the semantics of **this implementation**, not of the Supplier interface in general.

**Scenario B:** `Supplier<Client> clients = () -> sharedClient;` is injected into a shared service. May the service call `close()` after each processing pass?

**No if `sharedClient` is owned by the application runtime.** The consumer may only use it and must let the owner close it at the end of its lifecycle; using a Supplier does not transfer resource ownership.

**Scenario C:** `Provider<Context>` is registered by the container with request scope. Within one request, do two `get()` calls always create new instances?

**You should not conclude that.** With a normal request-scoped binding, resolutions within the same request can receive the same scoped instance. Check the scope contract, proxy behavior, and rules of your specific framework.

**Scenario D:** A service only needs an already available immutable configuration, yet its constructor takes `Supplier<Config>` to save a few lines of wiring. Is that necessary?

**Usually no.** Passing `Config` directly expresses a mandatory dependency more clearly. A Supplier helps only if deferral or scope-based retrieval is genuinely needed.

**Scenario E:** A factory uses `Memoized<ExportSession>` in the document export example. The second export throws `"Session already closed"`. Why?

**Because memoization caused every export to receive back a session already closed after the first export.** The "fresh every time, caller-owned" contract was replaced with "shared". Remove memoization and issue a new session for each export.

## Remember

**`Supplier<T>` and Provider represent the capability to supply a dependency; identity and lifecycle semantics live in the implementation, scope, and wiring contract.** One `get()` might create fresh instances, return a shared object, lazily initialize and reuse, or resolve from the current scope. Choose based on **unit of work, ownership, concurrency needs, and usage timing**, inject via constructor injection, and keep the composition root responsible for wiring. When moving to a DI container, those rules still need to be specified and verified through concrete behavioral tests.
