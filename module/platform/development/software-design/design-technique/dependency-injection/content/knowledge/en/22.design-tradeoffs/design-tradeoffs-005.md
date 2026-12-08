# Startup Cost, Memory, and Instantiation Mechanisms

In the **Design Tradeoffs** chapter of the **Dependency Injection (DI)** module, a practical question arises: *When moving object instantiation from inline `new` statements to a composition root or DI container, does the application start slower, consume more memory, or allocate too many instances?* The answer depends on **how, when, and with what lifecycle the object graph is built**, not merely on whether DI is used.

**Dependency Injection** and **Inversion of Control (IoC)** separate **using** dependencies from **selecting, creating, and assembling** them. With **constructor injection**, a service exposes required dependencies directly in its initialization API. With a plain Java **composition root**, you explicitly control every `new`. With a DI container, registration, resolution, scope, and lifecycle are managed via definitions. Both approaches pay the cost of the instances actually created and resources actually opened.

Do not jump to conclusions that **eager is always faster than lazy**, **singleton is always more memory-efficient than prototype**, or **a DI framework always uses more memory than manual DI**. Each choice trades one kind of cost for a benefit: startup latency, first-use latency, retained memory, allocation/garbage collection pressure, dependency clarity, error detectability, and resource management complexity.

After this lesson, you will be able to:

- Analyze the **startup, instantiation, retained memory, first-use, and shutdown** costs of a DI graph.
- Compare **eager initialization**, **lazy initialization**, and **per-request/per-operation creation**.
- Distinguish **service lifecycles**, **factories/providers**, **closable resources**, and **per-request data**.
- Explain the differences between **manual DI** and **container DI** without attributing unsubstantiated performance numbers to frameworks.
- Design constructor injection, composition roots, and factories with clear boundaries in plain Java 11.
- Measure impact through deterministic instance counts before profiling startup, allocation, heap, and latency in real environments.
- Choose object creation strategies according to **SLOs and load characteristics**, while avoiding using lazy/proxies to mask dependency cycles or missing required beans.

## 1. What does "DI cost" include?

An instance is not free. When an application root or container creates and wires objects, several distinct cost categories emerge:

| Cost category | Common causes | Observable metrics |
| --- | --- | --- |
| **Startup** (*cold start*) | Reading configs, scanning/registering definitions, validating graph, building eager singletons, opening pools/clients, loading data | Time from process start to request readiness; CPU and allocations at startup |
| **Dependency resolution** (*resolution*) | Resolving implementations, qualifiers, scopes; invoking factories/constructors; creating proxies if needed | Object creation time, resolution counts, configuration errors |
| **Retained memory** | Singletons/caches holding instances, container metadata, proxies, buffers, thread stacks, connection pools | Live heap/retained size, native memory, thread count, pool size |
| **Request-time allocation** | DTOs, tasks, sessions, per-call factory outputs, generated wrappers/proxies | Allocation rate, GC pressure, p95/p99 latency |
| **First-use latency** | Lazy singletons, lazy connections, class/data loading, JIT, network setup | First request latency, timeouts on initial call path |
| **Shutdown** | Draining tasks, closing clients/pools, flushing buffers, destroying beans | Shutdown duration, unfinished jobs, leaked open resources |

Several of these are **business and infrastructure costs**, not container overhead. For instance, opening a database pool or loading a multi-thousand-row price table still consumes resources if you call `new` manually in plain Java. A container may add metadata parsing and resolution steps, yet can also reduce wiring errors, support scopes, and automate lifecycle teardown.

Ask the right question: **Which instances are created, when, how many copies, how long do they live, and what work does creating them do?** Measurement targets should lie on real user paths rather than merely counting annotations.

### 1.1. Distinguishing creation cost from usage cost

A `BookingService` that simply assigns three references to fields is very cheap to construct. However, if an adapter's constructor makes network calls, reads large files, or builds an index, the primary cost comes from **work inside the constructor/factory**, not from constructor injection syntax.

```java
final class BookingService {
    private final PricingPolicy pricing;
    private final BookingRepository repository;

    BookingService(PricingPolicy pricing, BookingRepository repository) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
        this.repository = java.util.Objects.requireNonNull(repository);
    }
}
```

This block illustrates the idea; the remaining types are fully defined in the runnable example in Section 5. If the repository is already constructed, the constructor just stores references. If the composition root must open a database to build the repository, you must account for database cost as well.

## 2. Same graph, three ways to decide creation timing

Suppose a car-rental app has `BookingService` using `PricingPolicy`. One implementation, `WeeklyPriceTable`, precomputes total prices for up to 30 days upon initialization. Given an immutable policy with no request-specific state, there are three options:

**Eager:** Build the price table alongside the application graph.

**Lazy:** Pass a wrapper/provider into the service; the price table is built only when the first quote request arrives.

**Per-operation:** Build a new price table on every quote calculation.

```mermaid
flowchart TD
    Root["ApplicationRoot"]
    Eager["Eager: new WeeklyPriceTable<br/>during startup"]
    Lazy["LazyPricing<br/>holds factory, creates on first use"]
    PerCall["PerOperationQuoteService<br/>calls factory every time"]
    Policy["PricingPolicy"]
    Service["BookingService"]

    Root --> Eager
    Root --> Lazy
    Root --> PerCall
    Eager --> Policy
    Lazy -->|"first use"| Policy
    PerCall -->|"every call"| Policy
    Policy --> Service
```

When a price table is **immutable and shared**, eager or lazy usually makes more sense than per-operation. Conversely, if a factory's product is a **stateful per-transaction session**, creating a fresh one per operation is a correctness requirement, not poor optimization.

### 2.1. Cost and risk comparison table

| Option | When is creation cost paid? | Retained memory | Pros | Tradeoffs |
| --- | --- | --- | --- | --- |
| **Shared eager** | At wiring/startup | Holds instance for runtime | Catches creation errors early; predictable first request | Costs startup time and memory even for rarely used features |
| **Shared lazy** | On first use | Holds instance after first use | Defers unneeded work; can reduce cold start | First request pays the cost; init errors surface late; needs thread-safe init |
| **Per-operation factory** | Each time consumer needs product | Usually only held during operation if no ref leaks | Isolates state/scope; short-lived resources have clear owners | More allocation/cleanup; wasteful if product is safely shareable |
| **Object pool** | Pre-creates some instances, leased/returned on demand | Holds multiple instances and resources | Caps expensive resources like DB connections | Contention, wait/timeouts, lease leaks, capacity tuning; do not pool tiny objects |

**There is no universal rule that "singleton wins on performance."** A mutable, non-thread-safe singleton may require locking, causing contention, or leak state across requests. Creating a fresh small object can eliminate shared state and simplify correctness; the JVM can optimize many short-lived allocations, though you must never rely on assumed optimizations without measuring.

## 3. Eager initialization: pay upfront, increase readiness

With eager wiring, the composition root constructs required dependencies before exposing the service:

```java
// Conceptual illustration: classes belong to the full application.
PricingSettings settings = new PricingSettings(200_000L, 30);
PricingPolicy pricing = new WeeklyPriceTable(settings, stats);
BookingService service =
        new BookingService(pricing, new MemoryBookingRepository());
```

The big advantage is **fail fast**. If configuration is missing, a factory cannot instantiate, or opening a resource fails, the app can refuse traffic immediately. For systems that must serve the first request very quickly, doing mandatory work at startup can be the right choice.

The drawback is **cold start**. If there are many services or rarely invoked features, eagerly creating everything can lengthen the time from deploy to health/readiness passing. In serverless, autoscaling, or rolling deployments, cold start directly impacts scaling responsiveness and standby instance cost.

Distinguish four phases:

- **Construct:** Allocate objects and in-memory fields.
- **Initialize:** Prepare caches, schema metadata, or data indexes.
- **Connect:** Establish live connections to external I/O.
- **Ready:** Application declares it can serve required business flows.

A class with a lightweight constructor that only connects to the database on the first query can make startup fast while **readiness fails to reflect true serving capability**. Conversely, startup does not need to pre-warm every rare edge-case task. Identify which paths must be ready first and check against actual commitments.

### 3.1. Eager does not mean "create the entire JVM object graph"

Applications still create DTOs, request contexts, transactions, tasks, and certain adapters per operation. Using eager initialization for **long-lived, required** dependencies does not mean every instance must be a singleton. Typical layout:

```text
Startup:
  PricingSettings (immutable)
  PricingPolicy (stateless, shared)
  ConnectionPool (long-lived, owned)
  BookingService (shared, holds no per-request state)

Per request:
  BookingCommand
  Transaction/session or connection lease
  Booking result
  Close/return short-lived resources before request ends
```

This distinction prevents putting a transaction or request-scoped context into a singleton field just to reduce allocations.

## 4. Lazy initialization: lower startup, shift cost to first use

Lazy creation can fit a heavy, rarely used feature not on the startup critical path—for example, a reporting module invoked only a few times a day where prebuilding its lookup table is unnecessary.

One plain Java implementation holds a `Supplier<PricingPolicy>` or factory supplied by the composition root. **The consumer should still accept `PricingPolicy`**, while a lazy wrapper decides when to instantiate the implementation:

```java
// Sketch; Section 5 has full LazyPricing handling concurrent sharing.
PricingPolicy lazy = new LazyPricing(
        () -> new WeeklyPriceTable(settings, stats));
BookingService bookings = new BookingService(lazy, repository);
```

This **keeps lazy logic at the wiring/adapter boundary**, instead of forcing `BookingService` to call a container or hold a batch of factories.

Practical tradeoffs:

1. **First call may be slower** due to object construction, class loading, cache initialization, or connecting.
2. **Errors are deferred:** Startup succeeds, and only the first call to the feature discovers misconfiguration.
3. **Concurrent initialization:** If multiple requests arrive simultaneously, you must define whether one or multiple instances may be created, synchronization, thread-safe publication, and error handling.
4. **Memory is not permanently saved:** After first use, a lazy singleton retains its instance until the scope ends.
5. **Circular dependencies are not truly fixed:** Deferring one edge may hide a responsibility problem and shift failure to runtime.

### 4.1. Lazy and "optional" are not the same

A dependency **required for functionality** remains required even if created late. If `BookingService` needs `PricingPolicy` for every booking, making the policy lazy does not mean the system can process bookings without pricing. Depending on operational needs, initialize it proactively or warm up/check readiness for that dependency.

If a module is **truly an optional feature**, model feature flags and disabled-state behavior explicitly instead of letting the first call throw an exception and treating that as optional handling.

### 4.2. Supplier has no default caching semantics

`java.util.function.Supplier<T>` only promises that `get()` returns a `T` per the implementation's contract. It **does not guarantee fresh creation**, **does not guarantee caching**, and **does not guarantee thread safety**. When you want a lazy singleton, a wrapper/scope must implement caching. When you want a fresh object every time, state it explicitly in the factory contract.

## 5. Self-contained Java 11 example: count creations instead of guessing performance

This example **uses no DI container** and **does not pretend to accurately measure wall-clock time or heap bytes**. We build an immutable `WeeklyPriceTable` precomputing prices for allowed rental days, and use `CreationStats` to count how many tables are actually constructed. Creation count is a **deterministic** signal sufficient to explain eager/lazy/per-operation before breaking out a profiler.

The three wiring modes are isolated into separate paths:

- `composeEager(...)`: creates the policy immediately, then supplies it to `BookingService`.
- `composeLazy(...)`: passes `LazyPricing`, creating the table only on the first `quote(...)` call.
- `PerOperationQuoteService`: intentionally calls the factory on every quote to show repeated cost when the product is actually immutable.

`WeeklyPriceTable` in the example holds a small array and **does not represent production database or memory costs**. Creation count is what the checks assert; **do not extrapolate microseconds or megabytes** from instance counts.

Save all of the following code to `ObjectCreationTradeoffDemo.java` and run with **Java 11 or later**:

```bash
javac ObjectCreationTradeoffDemo.java
java ObjectCreationTradeoffDemo
```

```java
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class ObjectCreationTradeoffDemo {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // 1. Settings are validated before choosing eager or lazy.
    static final class PricingSettings {
        final long dailyRate;
        final int maxDays;

        PricingSettings(long dailyRate, int maxDays) {
            if (dailyRate <= 0 || maxDays < 1) {
                throw new IllegalArgumentException("Invalid pricing settings");
            }
            this.dailyRate = dailyRate;
            this.maxDays = maxDays;
        }
    }

    static final class CreationStats {
        private final AtomicInteger tablesBuilt = new AtomicInteger();

        void recordTableBuilt() {
            tablesBuilt.incrementAndGet();
        }

        int tablesBuilt() {
            return tablesBuilt.get();
        }
    }

    interface PricingPolicy {
        long quote(int days);
    }

    // 2. An immutable price table safely shareable at runtime.
    static final class WeeklyPriceTable implements PricingPolicy {
        private final long[] totals;

        WeeklyPriceTable(PricingSettings settings, CreationStats stats) {
            Objects.requireNonNull(settings);
            Objects.requireNonNull(stats);

            long[] computed = new long[settings.maxDays + 1];
            for (int days = 1; days <= settings.maxDays; days++) {
                long gross = Math.multiplyExact(settings.dailyRate, days);
                computed[days] =
                        days >= 7 ? gross - gross / 10 : gross;
            }
            this.totals = computed;
            stats.recordTableBuilt();
        }

        @Override
        public long quote(int days) {
            if (days < 1 || days >= totals.length) {
                throw new IllegalArgumentException("Days out of range");
            }
            return totals[days];
        }
    }

    // 3. Wrapper caching the first initialization.
    // volatile + synchronized ensures only one instance is created and published.
    static final class LazyPricing implements PricingPolicy {
        private final Supplier<? extends PricingPolicy> factory;
        private volatile PricingPolicy delegate;

        LazyPricing(Supplier<? extends PricingPolicy> factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        private PricingPolicy getDelegate() {
            PricingPolicy current = delegate;
            if (current == null) {
                synchronized (this) {
                    current = delegate;
                    if (current == null) {
                        current = Objects.requireNonNull(
                                factory.get(), "factory result");
                        delegate = current;
                    }
                }
            }
            return current;
        }

        @Override
        public long quote(int days) {
            return getDelegate().quote(days);
        }
    }

    // 4. Minimal model and repository without external infrastructure.
    static final class Booking {
        final String id;
        final long totalPrice;

        Booking(String id, long totalPrice) {
            if (id == null || id.isBlank() || totalPrice <= 0) {
                throw new IllegalArgumentException("Invalid booking");
            }
            this.id = id;
            this.totalPrice = totalPrice;
        }
    }

    interface BookingRepository {
        void save(Booking booking);
        Booking find(String id);
        int count();
    }

    static final class MemoryBookingRepository
            implements BookingRepository {
        private final ConcurrentHashMap<String, Booking> saved =
                new ConcurrentHashMap<>();

        @Override
        public void save(Booking booking) {
            Objects.requireNonNull(booking);
            if (saved.putIfAbsent(booking.id, booking) != null) {
                throw new IllegalArgumentException("Duplicate booking ID");
            }
        }

        @Override
        public Booking find(String id) {
            return saved.get(id);
        }

        @Override
        public int count() {
            return saved.size();
        }
    }

    static final class BookingService {
        private final PricingPolicy pricing;
        private final BookingRepository repository;

        BookingService(PricingPolicy pricing,
                       BookingRepository repository) {
            this.pricing = Objects.requireNonNull(pricing);
            this.repository = Objects.requireNonNull(repository);
        }

        Booking book(String id, int days) {
            Booking booking = new Booking(id, pricing.quote(days));
            repository.save(booking);
            return booking;
        }
    }

    // 5. Used solely to illustrate rebuilding the policy on every operation.
    static final class PerOperationQuoteService {
        private final Supplier<? extends PricingPolicy> factory;

        PerOperationQuoteService(
                Supplier<? extends PricingPolicy> factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        long quote(int days) {
            PricingPolicy pricing = Objects.requireNonNull(
                    factory.get(), "factory result");
            return pricing.quote(days);
        }
    }

    static final class AppGraph {
        final BookingService bookings;
        final MemoryBookingRepository repository;

        AppGraph(BookingService bookings,
                 MemoryBookingRepository repository) {
            this.bookings = Objects.requireNonNull(bookings);
            this.repository = Objects.requireNonNull(repository);
        }
    }

    // 6. Two composition roots sharing the same consumer contract.
    static AppGraph composeEager(
            PricingSettings settings, CreationStats stats) {
        PricingPolicy policy = new WeeklyPriceTable(settings, stats);
        MemoryBookingRepository repository =
                new MemoryBookingRepository();
        return new AppGraph(new BookingService(policy, repository), repository);
    }

    static AppGraph composeLazy(
            PricingSettings settings, CreationStats stats) {
        PricingPolicy policy = new LazyPricing(
                () -> new WeeklyPriceTable(settings, stats));
        MemoryBookingRepository repository =
                new MemoryBookingRepository();
        return new AppGraph(new BookingService(policy, repository), repository);
    }

    public static void main(String[] args) {
        PricingSettings settings = new PricingSettings(200_000L, 30);

        // 7. Eager: one price table built when the composition root runs.
        CreationStats eagerStats = new CreationStats();
        AppGraph eager = composeEager(settings, eagerStats);
        check(eagerStats.tablesBuilt() == 1,
                "Eager policy must already exist");
        Booking eagerBooking = eager.bookings.book("BK-EAGER", 7);
        check(eagerBooking.totalPrice == 1_260_000L
                && eager.repository.count() == 1,
                "Wrong eager booking");
        check(eagerStats.tablesBuilt() == 1,
                "Eager should reuse the same policy");
        System.out.println("Eager: 1 bang gia da tao tai startup");

        // 8. Lazy: no price table built before the first quote call.
        CreationStats lazyStats = new CreationStats();
        AppGraph lazy = composeLazy(settings, lazyStats);
        check(lazyStats.tablesBuilt() == 0,
                "Lazy policy should not be initialized at startup");
        Booking first = lazy.bookings.book("BK-LAZY-01", 7);
        Booking second = lazy.bookings.book("BK-LAZY-02", 2);
        check(first.totalPrice == 1_260_000L
                && second.totalPrice == 400_000L
                && lazy.repository.count() == 2,
                "Wrong lazy booking");
        check(lazyStats.tablesBuilt() == 1,
                "Lazy policy should be created exactly once");
        System.out.println("Lazy: 0 truoc su dung, 1 sau su dung");

        // 9. Per-operation: every policy lookup builds a new price table.
        CreationStats perCallStats = new CreationStats();
        PerOperationQuoteService perCall = new PerOperationQuoteService(
                () -> new WeeklyPriceTable(settings, perCallStats));
        check(perCall.quote(7) == 1_260_000L,
                "Wrong first per-call quote");
        check(perCall.quote(2) == 400_000L,
                "Wrong second per-call quote");
        check(perCallStats.tablesBuilt() == 2,
                "Per-operation should build two tables");
        System.out.println("Per-operation: 2 bang gia sau 2 lan goi");

        // 10. Invalid config is caught even before lazy setup.
        try {
            new PricingSettings(0L, 30);
            throw new AssertionError("Invalid config should fail");
        } catch (IllegalArgumentException expected) {
            check("Invalid pricing settings".equals(expected.getMessage()),
                    "Unexpected config error");
        }

        // Yet errors inside the lazy factory are deferred until first use.
        AtomicInteger attempts = new AtomicInteger();
        PricingPolicy brokenLazy = new LazyPricing(() -> {
            attempts.incrementAndGet();
            throw new IllegalStateException("Cannot load pricing");
        });
        check(attempts.get() == 0,
                "Lazy factory must not run during composition");
        try {
            brokenLazy.quote(1);
            throw new AssertionError("Expected first-use failure");
        } catch (IllegalStateException expected) {
            check("Cannot load pricing".equals(expected.getMessage())
                    && attempts.get() == 1,
                    "Unexpected lazy failure");
        }
        System.out.println("Lazy error: loi xuat hien luc su dung");
        System.out.println("Kiem thu Java thuan: PASS");
    }
}
```

Expected output:

```text
Eager: 1 bang gia da tao tai startup
Lazy: 0 truoc su dung, 1 sau su dung
Per-operation: 2 bang gia sau 2 lan goi
Lazy error: loi xuat hien luc su dung
Kiem thu Java thuan: PASS
```

At a rate of **200,000 VND/day**, 7 days have a gross price of **1,400,000 VND** and a 10% discount brings it to **1,260,000 VND**; 2 days receive no discount and total **400,000 VND**.

### 5.1. Interpreting results within their proper scope

| Check | What the program proves | What cannot be inferred |
| --- | --- | --- |
| Eager builds one table before requests | The table constructor was called once | How many milliseconds faster/slower startup will be |
| Lazy builds no table at composition | Table creation cost is deferred | That lazy will always save total CPU or memory |
| Lazy still builds only one table across two bookings | Wrapper caches the instance across consecutive calls | Latency under first concurrent access |
| Per-operation builds two tables after two calls | Data construction count doubled in this example | That GC will definitely run twice |
| Lazy factory fails on first use | Initialization failure path shifts to first use | That a real container/framework handles errors identically |

`CreationStats` only counts successful constructor invocations. It is **not a profiler**, and measures neither native memory, object headers, JIT, class loading overhead, nor thread stacks. `WeeklyPriceTable` holds small data and performs no I/O; **do not generalize** this example's costs into a benchmark for Spring, CDI, database pools, or HTTP clients.

### 5.2. Why does constructor injection still work smoothly with eager and lazy?

`BookingService` only accepts `PricingPolicy` and `BookingRepository`, without needing to know when the policy is created. In the eager variant, `PricingPolicy` points to `WeeklyPriceTable`. In the lazy variant, it points to `LazyPricing`. **The service contract and business tests remain unchanged**; the performance decision lives in the composition root and a purpose-built wrapper.

If a consumer genuinely needs to **create a dedicated resource per transaction**, such as `BookingSessionFactory.open()`, injecting a factory is right. However, do not inject `Supplier<PricingPolicy>` into every service just so they can locate a singleton on every call. That spreads instantiation responsibility and invites unnecessary allocations.

### 5.3. Notes on concurrent initialization

`LazyPricing` in the example uses `volatile` and a `synchronized` block so **only one thread creates the instance on first access**, publishing the initialized instance safely via the `volatile` reference. Synchronization adds cost on the initialization branch; subsequent calls generally only perform a volatile read.

The example does not run a multi-threaded stress test. In a real system, check whether the factory can block or throw, how first-init exceptions are handled, and interactions with recursive initialization or other dependencies. If the factory throws, `delegate` stays `null`, meaning a later call **can retry creation**; if you need single-attempt failure caching, design that explicitly.

Do not build complex concurrent lazy machinery just to save a trivial constructor. Use your framework's scope/lifecycle mechanisms when appropriate and measure actual gains.

## 6. Memory: allocation does not equal retained memory

At least three concepts should be kept separate:

1. **Allocation count:** How many new objects are created over a time window.
2. **Allocated bytes/rate:** Bytes allocated while the program runs.
3. **Live/retained memory:** Objects still reachable and the object graph kept alive by them.

A factory creating many small DTOs can produce a high allocation rate while those DTOs quickly become unreachable. Conversely, a single singleton holding a `Map` with millions of entries can retain huge amounts of memory long-term. **Counting objects is insufficient to estimate heap bytes**; object headers, alignment, arrays, reference fields, and child objects all contribute to footprint.

```text
AppRuntime (long-lived)
   |
   +-- BookingService
   |      |
   |      +-- PricingPolicy (immutable price table)
   |
   +-- Cache
   |      |
   |      +-- many entries and long-retained data
   |
   +-- ExecutorService
          |
          +-- queued tasks and objects captured by tasks
```

**A single instance can indirectly retain an entire graph.** In particular, a singleton holding a request context, listener, or uncleaned `CompletableFuture` can prevent per-request data from being reclaimed. That is an ownership/lifetime issue, not fixed by switching from `new` to annotations.

### 6.1. Memory costs outside the Java heap

Connection pools, thread pools, and network clients can consume **sockets, native buffers, thread stacks, or OS resources** beyond heap objects. Heap dumps alone do not always reveal native memory or open descriptor counts. When optimizing resources, observe the right metrics such as thread counts, active connections, direct buffers, and OS resource limits.

### 6.2. Singleton does not equal thread-safe

An immutable `PricingPolicy` can be shared safely. A singleton repository using an unsynchronized mutable `ArrayList` can suffer race conditions. Or a singleton holding a single JDBC `Connection` can violate transaction boundaries and concurrency.

| Object | Typically appropriate scope | Tradeoffs to weigh |
| --- | --- | --- |
| Immutable `PricingSettings` | Single snapshot at startup | Saves recreation; needs refresh policy if config is dynamic |
| Immutable `WeeklyPriceTable` | Shared eager or lazy | Pays build cost once; retains table in heap |
| Stateless `BookingService` | Shareable | Internal dependencies must also be safe to share |
| `BookingCommand` / DTO | Per request | Fresh creation avoids state leaks; allocation is usually acceptable |
| Transaction/session/connection lease | Per operation | Create/borrow and close by clear owner; never hold in singleton |
| Connection pool / HTTP client / executor | Per runtime/module | Startup and shutdown cost more, yet resources can be reused |
| Large cache | Per demand and policy | Reduces repeated work, yet raises retained memory and needs eviction |

**Scope is a correctness decision before it is a performance optimization.** Never turn a transaction into a singleton to save allocations, and never force every service to be prototype out of fear of shared state.

## 7. Creation mechanics in DI containers: registration, resolution, and proxies

A DI container may use annotation scanning, configuration classes, module registrations, reflection, generated code, or Ahead-of-Time (AOT) compilation. These steps introduce different overheads:

```mermaid
flowchart TD
    Startup["Container startup"] --> Definitions["Load/register bean definitions"]
    Definitions --> Validate["Resolve types, qualifiers, cycles, scopes"]
    Validate --> EagerBean["Instantiate eager beans per rules"]
    Validate --> LazyDef["Keep lazy beans uninstantiated"]
    EagerBean --> Ready["Application ready"]
    LazyDef --> First["First call to lazy bean"]
    First --> Build["Create / initialize, possibly via proxy"]
    Build --> Use["Consumer invokes behavior"]
    Ready --> Use
```

This diagram is a general model. **Not every container validates the entire graph at startup** or wraps every bean in a proxy. Discovery, initialization, scope proxies, lifecycle callbacks, and AOT depend on the framework, version, and configuration.

Key points:

- **Registering a definition** does not equal **instantiating immediately**.
- **Constructor injection** does not by default allocate extra objects on every method call. Once a singleton is built, the consumer usually holds a direct reference to it.
- **Proxies/interceptors** add an indirection layer per call, yet can provide transactions, security, caching, or scope routing in return. Do not strip them out just to cut overhead without measuring and understanding their role.
- **Reflection/code generation** can affect startup or instantiation paths, yet most requests spend the bulk of their time in I/O, business work, and other system load. Do not assume a fixed percentage overhead.
- **AOT/native image** can shift startup and memory profiles while raising build configuration, reflection metadata, and compatibility demands. It is a deployment choice to measure for your specific system, not an automatic win everywhere.

### 7.1. Do not use lazy to hide missing beans or responsibility cycles

Suppose `PaymentService` and `BookingService` depend directly on each other. Making one side a lazy provider may let the container start, yet the business flow still contains a circular responsibility. Check whether a `CheckoutCoordinator` or shared port/policy is missing.

Similarly, making an unregistered required dependency lazy can push an error from startup to the first request. For core functionality, **fail-fast** and readiness can matter far more than saving a few milliseconds at startup.

## 8. Factories, providers, and pools: avoiding over-creation in the wrong scope

A factory is useful when the product **must genuinely be fresh** because it holds per-request state, takes runtime parameters, or needs separate ownership. A provider is useful when you need to access the current scope or defer creation. A pool is useful when resources are **expensive and bounded**, such as database connections.

| Need | How to supply dependency to consumer | Who decides creation? |
| --- | --- | --- |
| Compute price with immutable policy | Inject pre-built `PricingPolicy` (eager/lazy wrapper) | Composition root/container |
| Open a write session per checkout | Inject `BookingSessionFactory` with `open()` | Use case decides when to open; factory builds, caller closes lease |
| Shared HTTP client needed | Inject `NotificationSender` adapter | Root builds client, adapter uses it; root/runtime owns close |
| Multiple implementations chosen by request data | Inject selector/factory with clear contract | Consumer supplies business data; selector chooses per rule |
| Borrow connection from pool | Inject `DataSource`/pooled repository | Runtime owns pool; transaction borrows/returns connection |

**Do not turn factories into service locators**:

```java
// Illustrative anti-pattern: caller pulls arbitrarily from global registry.
// Object service = GlobalContainer.get("bookingService");
// Object policy  = GlobalContainer.get("pricingPolicy");
```

This hides dependencies, obscures graph analysis, and can scatter resolution costs unpredictably. Better: services take exact ports via constructors; only places needing per-operation sessions receive narrow factories.

### 8.1. Resource lifecycles can invert performance gains

Creating a fresh `HttpClient` or database pool per request can open far too many connections and exhaust resources. Conversely, reusing a single concrete **connection** as a singleton can cause transaction/concurrency bugs. The typical solution is **reusing the pool**, while **leasing a logical connection per transaction**:

```java
// Conceptual example; DataSource is created by composition root or container.
try (java.sql.Connection connection = dataSource.getConnection()) {
    // Perform operations with this connection within transaction boundaries.
} // With a pooled DataSource, close usually returns the logical connection to the pool.
```

`javax.sql.DataSource` does not by default have a `close()` method; pool shutdown depends on the concrete implementation. **Never let every repository method close the entire pool.** Likewise, only the runtime owning an `ExecutorService` decides `shutdown()` and task draining, not a service using the executor for a single request.

## 9. Measuring performance properly: from hypothesis to numbers

Any change from eager → lazy or singleton → per-request should begin with a **concrete hypothesis**:

> "The reporting module is rarely called, and building its index at startup causes heavy allocations. Deferring the index may reduce time-to-readiness while increasing latency on the first report request."

Then choose metrics that measure the **tradeoff** directly:

| Hypothesis | What to measure | Watch out for |
| --- | --- | --- |
| Lazy improves cold start | Process start → readiness, startup CPU/heap | First request may be slow or fail |
| Shared policy cuts allocations | Allocation rate and creation counts under load | Shared mutable state can cause lock contention |
| Per-request factory isolates state better | Multi-threaded correctness, allocation/GC, p95/p99 | Do not miss cleanup/transactions |
| AOT container cuts startup overhead | Startup, image size, build time, memory in comparable env | Framework support limits and behavior differences |
| Fewer beans/proxies speed up requests | CPU profile, per-endpoint latency, call stacks | Do not sacrifice transaction/security interceptors |

### 9.1. Conditions to hold constant across measurements

- Use the **same JVM, machine resources, heap settings, dataset, profile, and connection counts** across runs.
- Distinguish **cold start** from **warm start**; class loading and JIT can skew results dramatically. Avoid drawing conclusions from a single run.
- Measure **p50/p95/p99**, throughput, error rate, and startup across multiple iterations, not just averages.
- Collect **allocated bytes, GC pause/frequency, live heap/retained size**, thread counts, and pool occupancy where relevant.
- For Java microbenchmarks, consider tools like **JMH** to avoid dead-code elimination, warm-up, and JIT pitfalls; never run a single `System.nanoTime()` loop and publish absolute comparisons.
- Use **JDK Flight Recorder (JFR)**, profilers, or appropriate observability tools to find allocation/hot paths. For native memory, heap dumps alone are insufficient.
- Compare **correctness and configuration errors** too: a fast lazy startup that fails on the first request may be worse than an eager fail-fast startup.

The `CreationStats` example in Section 5 only performs **object counting**, suited to teaching creation mechanics—**not a benchmark**. Profiling or benchmarking is not executed in this lesson; measurement is recommended as a separate practical step.

### 9.2. Do not optimize the wrong unit of measurement

A pure pricing function doing one multiplication is already tiny. If every booking also runs a database transaction or HTTP call, shaving a few wrapper allocations may make zero noticeable difference to end-to-end latency. Conversely, inside a CPU-bound pipeline running millions of iterations, hot-loop allocations can matter greatly. Therefore **profile the real path**, rather than relying on biases like "frameworks are slow" or "allocating objects is always expensive."

## 10. Context-driven decision rules

A sound design usually starts with **correctness and scope**, then optimizes with data.

```mermaid
flowchart TD
    Need["Which dependency does the consumer need?"]
    New{"Is a fresh instance mandatory<br/>per request/transaction?"}
    Factory["Inject narrow factory;<br/>open and close per scope"]
    Shared{"Safely shareable<br/>and long-lived?"}
    Direct["Inject pre-built instance<br/>via constructor"]
    Eager{"Need fail-fast or fast<br/>first request?"}
    Start["Eager in composition root"]
    Lazy["Consider controlled lazy;<br/>measure first-use and error handling"]
    Review["Review ownership,<br/>concurrency, and boundaries"]

    Need --> New
    New -->|"Yes"| Factory
    New -->|"No"| Shared
    Shared -->|"Unclear"| Review
    Shared -->|"Yes"| Direct
    Direct --> Eager
    Eager -->|"Yes"| Start
    Eager -->|"No, rarely used"| Lazy
```

This flow **does not automate architectural decisions**. For example, an HTTP client might be a shared object, open connections lazily, and still require an eager health check. Consider commitments like readiness, SLOs, resilience, shutdown capability, and security requirements.

### 10.1. Reference scenarios

**Low-latency car-rental API.** `PricingPolicy` is immutable and used on nearly every request: eager creation at startup catches errors and avoids first-use latency. `BookingCommand` and transactions are per-request objects.

**Admin-heavy app with rarely used tools.** A report exporter with a heavy cache: consider lazy; measure first-use latency and add warm-up if the first report must still meet an SLO.

**Background worker processing orders.** The worker is long-lived, yet each job needs its own session: inject `JobSessionFactory`. Never retain a session from an earlier job or a finished HTTP request.

**Serverless system with tight startup budgets.** Consider lazy/AOT/trimming non-essential init, while factoring in first-call latency, memory caps, warm-up costs, and dependencies strictly required to handle requests.

**Large monolith with many beans.** Count and analyze actually constructed beans, identifying heavy dependencies and lifetime cycles. Do not flip everything to lazy just because there are many definitions; some require eager fail-fast and clear lifecycles.

## 11. Common pitfalls

| Pitfall | Why it is dangerous | Improvement |
| --- | --- | --- |
| Claiming "DI container is N% slower than manual DI" without measuring | Ignores I/O, JIT, scope, and configuration | Measure under identical workloads and environments |
| Making every bean lazy to optimize startup | Missing required-bean errors hit the first request; first-use latency spikes | Use lazy selectively; verify readiness and hot paths |
| Making every bean singleton to cut allocations | Can retain request state or short-lived resources | Choose scopes per contract and thread safety |
| Creating a new repository/client on every call just because a factory exists | Unnecessary repeated cost; opens too many resources | Reuse adapters/pools with proper lifecycles |
| Holding a single JDBC `Connection` in a singleton | Wrong transaction scope and concurrency conflicts | Use a pool and lease connections per operation |
| Caching every object without eviction | Retained heap grows and serves stale data | Define bounds, refresh policies, and measure |
| Using `Supplier<T>` and assuming it caches or always creates fresh | Wrong instance counts and accidental sharing | Document contract; use appropriate factory/lazy wrappers |
| Abusing proxies/lazy to hide constructor cycles | Responsibility cycle remains unfixed; errors delayed | Refactor coordinators/ports across the graph |
| Measuring once with `nanoTime()` and concluding | JIT/warm-up/OS noise invalidates benchmark | Use JMH/JFR and repeated measurements |
| Counting objects and calling it memory footprint | Ignores retained heap/native memory | Use proper heap/native/profiler metrics |
| Not closing clients, pools, or executors because "GC will collect them" | Leaks sockets/threads/connections and breaks shutdown | Root/runtime owns and closes via API |
| Optimizing startup while forgetting first-use SLO | First users hit large delays or failures | Measure both readiness and first request |

## 12. Self-assessment exercises

**Exercise 1 — Eager or lazy?** `PricingPolicy` is an immutable price table used on nearly every request, and the API has a strict SLO for the first request. Which creation style should be preferred?

*Hint:* Eager usually makes sense if build cost is acceptable: initialize and validate at startup so the first request pays no build cost. Measure in practice while keeping the policy as a constructor dependency.

**Exercise 2 — Per-transaction factory.** A `CheckoutService` needs a fresh session for each payment. Should it keep a single `BookingSession` in a singleton to reduce allocations?

*Hint:* No. Correct scope/transaction boundaries matter more than allocations. Inject a factory opening sessions per operation, use `try-with-resources`, and let the root own the pool.

**Exercise 3 — Creation count.** In `ObjectCreationTradeoffDemo`, call `composeLazy(...)` without calling `book(...)`. What is `lazyStats.tablesBuilt()`? What is it after two `book` calls?

*Hint:* Initially **0**, and after two calls **1**, because `LazyPricing` caches the implementation after first use.

**Exercise 4 — Deferred error.** A factory inside a lazy provider is misconfigured. Why might startup still report success?

*Hint:* The factory has not been called yet. The error only surfaces when the dependency is first created; if it is mandatory for the main flow, consider eager validation/warm-up.

**Exercise 5 — Allocation vs. memory.** A system allocates many DTOs per request while live heap stays flat; a singleton holding an unbounded cache makes heap grow steadily. Which cost deserves more attention?

*Hint:* DTOs generate allocation/GC churn without necessarily retaining memory long-term. A singleton cache retains heap and needs bounds/eviction; measure both.

**Exercise 6 — Scope and concurrency.** A singleton bean holds an `ArrayList` to record bookings across requests. Can it be considered thread-safe simply because the field is `final`?

*Hint:* No. `final` only freezes the reference; internal state in `ArrayList` remains mutable and unsafe across threads by default.

**Exercise 7 — Evaluating benchmarks.** Someone times `new BookingService(...)` once with `System.nanoTime()` and claims a DI framework is many times slower. Is that trustworthy?

*Hint:* No. You must separate startup/container init, warm-up/JIT, allocations, I/O, and real workloads; use repeated runs or appropriate tools like JMH.

**Exercise 8 — Purpose of pools.** Why does a connection pool make sense while pooling tiny immutable objects rarely pays off?

*Hint:* Connections are expensive, bounded external resources, whereas small objects are cheap for the JVM to allocate and reclaim; pooling tiny objects adds management overhead, locking, and state retention risks.

**Exercise 9 — Migrating to a container.** If migrating `composeEager` to Spring/CDI, must `BookingService` know container annotations?

*Hint:* Not required. The consumer still takes `PricingPolicy` and `BookingRepository` via its constructor; container config selects implementations and scopes, while plain Java tests can still construct the service directly.

**Exercise 10 — Lazy and cleanup.** An HTTP client is lazily created after the first request. Who must close the client on application shutdown if it was initialized?

*Hint:* The root/runtime or container owning the lifecycle per registration; lazy creation only shifts creation timing, without removing shutdown responsibility. Both the never-created case and in-flight tasks using the client must be handled.

## 13. Checklist before optimizing object creation mechanisms

- Have **startup/readiness, first-use latency, and request latency SLOs** been clearly defined?
- Have you identified which components **must be ready to serve the first request** and which are rarely used?
- Have you separated **object construction cost** from I/O connection, data loading, and JIT costs?
- Does every dependency have the **right scope and ownership** before optimizing allocations?
- Can policies/stateless services be safely shared? Which sessions/transactions must be per-operation?
- If using lazy, have **thread safety, caching semantics, first-use, failure handling, and warm-up** been defined?
- If using a factory/provider, does the consumer **truly need fresh creation** or just a pre-wired instance?
- Are you evaluating **retained heap, allocation rate, GC, native memory, threads, and connections** rather than just bean counts?
- Does the container actually instantiate eager/lazy beans per the real rules of your framework/version?
- Are **constructor injection** and clear composition roots preserved, avoiding Service Locators or cycles masked by proxies?
- Do you have **plain Java tests** verifying behavior and creation counts, followed by performance measurement with proper tools/workloads?
- Does shutdown reclaim resources regardless of whether objects were created eagerly, lazily, or per-operation?

**Startup cost, memory, and instantiation mechanisms are measurable, tunable tradeoffs**, not reasons to abandon DI or force every bean into the same scope. **Constructor injection** keeps service dependencies clear, the **composition root** decides eager/lazy/factory strategies in plain Java, and a **DI container** expresses those decisions via registration, resolution, and lifecycles. Good choices meet **correctness, SLOs, and operability** based on real numbers rather than assuming one instantiation technique is optimal for every system.
