# Building a Factory Combining Fixed Dependencies with Runtime Data

An application service is usually wired from dependencies known **at application startup**: repositories, pricing policies, clocks, loggers, or external system clients. However, some objects can only be created **when an actual request arrives** because they also need a tenant ID, request ID, job parameters, or user data belonging to that specific execution.

If you put all per-request values into a singleton's constructor, you will not know which request they belong to. If you let business classes look up dependencies from a container and read configuration themselves, you lose the benefits of **Dependency Injection (DI)**. One solution is a **factory injected with fixed dependencies**, whose `create(...)` method accepts **runtime data** to produce an object with the right lifecycle.

This practice exercise belongs to the **Practice** chapter of the **DEPENDENCY_INJECTION** module. We use **plain Java** to apply constructor injection, composition roots, scope/lifecycle management, and testing without needing a DI container yet. The focus is distinguishing **what is decided at graph assembly**, **what is known only per request**, and **who manages the created object**.

## 1. Expected Outcomes

After this lesson, you will be able to:

- Distinguish **fixed dependencies of a factory** from **parameters known only at runtime**.
- Design a narrow factory interface with a `create(...)` method without turning the factory into a service locator.
- Construct per-request/per-task objects combining constructor-injected shared dependencies and an immutable context object.
- Explain why injecting a request context directly into a singleton creates a **captive dependency**, and how a factory separates lifetimes.
- Identify who owns, uses, and calls `close()` on resources created per execution.
- Test the factory with two distinct requests, shared dependencies, validation before opening resources, and rejection of use-after-close.
- Decide when **you do not need a factory** and should simply pass data via service method parameters.

## 2. Two Kinds of Information Meeting at Object Creation

Suppose a multi-tenant invoicing system shares the following components in one Java process:

| Fixed Dependency | Why Usually Wired Ahead of Time? | Example |
| --- | --- | --- |
| `PricePolicy` | Unit-pricing policy for this application instance | `FixedPricePolicy` |
| `InvoiceRepository` | Invoice persistence contract, adapter chosen per environment | In-memory or JDBC |
| `ReceiptSink` | How receipt requests are dispatched | Console, queue, or email adapter |
| `Clock` | Controlled time source swappable in tests | `Clock.systemUTC()` |
| `RequestLeaseFactory` | How per-request resources are leased and tracked | Factory opening a unit of work |

Yet only upon receiving a request does the application know:

| Runtime Data | Why It Cannot Be Fixed at the Root? |
| --- | --- |
| `tenantId` | Each request can belong to a different tenant |
| `requestId` | Distinguishes individual invocations |
| Invoice ID, SKU, quantity | Business payload of the current command, not startup config |

A suitable factory brings **both sources** together:

```text
                        COMPOSITION ROOT
      PricePolicy / InvoiceRepository / ReceiptSink
                  Clock / LeaseFactory
                           |
                    constructor-injected
                           v
                     InvoiceJobFactory
                           ^
                           | create(tenantId, requestId)
                    INCOMING REQUEST
                           |
                           v
                     New InvoiceJob
       (fixed dependencies + own context + own lease)
                           |
                      place(...)
                           |
                         close()
```

**Key insight:** the composition root does not need to know which requests will arrive; the factory does not need to access a global container; and the per-request object does not instantiate infrastructure adapters itself.

### 2.1. "Fixed" Within What Scope?

In this lesson, **fixed** means dependencies already chosen and passed into the factory **when the object graph is assembled**. It does not necessarily mean a JVM-wide singleton:

- An application root can use one long-lived factory.
- A batch job's root can create its own factory for that batch.
- A dependency inside a factory can be a proxy/provider if the contract defines scoped resolution.
- When configuration changes, the application can construct a **new graph/factory** cleanly instead of mutating references inside an existing factory.

Do not assume a `final` field automatically makes a dependency thread-safe, or that a "shared factory" means every object it creates is also shared.

## 3. Factory Pattern Combining Two Data Sources

A simple signature:

```java
interface InvoiceJobFactory {
    InvoiceJob create(String tenantId, String requestId);
}
```

The implementation receives fixed dependencies via its constructor:

```java
// Structural illustration; full classes are declared in Section 7.
final class DefaultInvoiceJobFactory implements InvoiceJobFactory {
    private final PricePolicy pricing;
    private final InvoiceRepository repository;
    private final ReceiptSink receipts;

    DefaultInvoiceJobFactory(
            PricePolicy pricing,
            InvoiceRepository repository,
            ReceiptSink receipts) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
        this.repository = java.util.Objects.requireNonNull(repository);
        this.receipts = java.util.Objects.requireNonNull(receipts);
    }

    @Override
    public InvoiceJob create(String tenantId, String requestId) {
        RequestContext context = new RequestContext(tenantId, requestId);
        return new InvoiceJob(context, pricing, repository, receipts);
    }
}
```

In this design, the factory's constructor is **where wired dependencies arrive**. The `create` method accepts **parameters that vary per request**. `InvoiceJob` is constructed using both groups.

This is commonly called **assisted injection**: part of the dependencies are resolved by DI/composition, while part of the arguments must be supplied by the caller at runtime. You do not need annotations or a utility literally named "AssistedInject" to apply this idea in plain Java.

### 3.1. A Factory Does Not Execute Business Logic on Behalf of the New Object

A focused factory primarily:

1. Receives and validates parameters needed to build the object.
2. Acquires or opens resources per contract, if required.
3. Combines fixed dependencies with the runtime context.
4. Returns the valid object and makes lifecycle ownership clear.

A factory containing full pricing logic, authorization, email sending, retry loops, and transaction writes per order has likely **mixed responsibilities**. Naming a class `Factory` does not automatically guarantee good SRP or DI.

### 3.2. What Should the Created Object's Constructor Receive?

You can write:

```java
InvoiceJob(
        RequestContext context,
        PricePolicy pricing,
        InvoiceRepository repository,
        ReceiptSink receipts)
```

Where:

- `RequestContext` describes the **immutable values of this execution**.
- `PricePolicy`, `InvoiceRepository`, and `ReceiptSink` are **capabilities used during processing**.

Instead of taking multiple ambiguous strings, a named and validated `RequestContext` distinguishes tenant ID from request ID. Still, do not turn it into a **grab-bag holding all user profiles and secrets** injected everywhere; keep only data genuinely needed.

## 4. Anti-Examples: Common Wiring Mistakes

### 4.1. Attaching the First Request's Data to a Shared Service

```java
// Sketch illustrating a lifetime bug.
final class SharedInvoiceService {
    private final RequestContext firstRequest;
    private final InvoiceRepository repository;

    SharedInvoiceService(
            RequestContext firstRequest,
            InvoiceRepository repository) {
        this.firstRequest = firstRequest;
        this.repository = repository;
    }

    void handleNextInvoice(...) {
        // Still writes under the initial creation tenant/request!
    }
}
```

If the service outlives the request, this is a **captive dependency** when the context/resource is only valid per request—or at minimum a bug **retaining stale request data**. Constructor DI alone does not fix this lifetime mismatch.

### 4.2. Letting the Per-Request Object Pull Dependencies From a Container

```java
// Sketch: Container is a hypothetical API.
final class InvoiceJob {
    InvoiceJob(String tenantId, String requestId) {
        this.repository = GlobalContainer.get(InvoiceRepository.class);
        this.receipts = GlobalContainer.get(ReceiptSink.class);
    }
}
```

That is a form of **service locator**: the constructor hides required dependencies, tests must control a global registry, and repository/sender scopes become opaque. A factory should be **explicitly given its dependencies** by the root.

### 4.3. Factory Re-Reading Configuration on Every Call

```java
// Sketch: scattered wiring decision bug.
InvoiceJob create(String tenantId, String requestId) {
    String mode = System.getenv("REPOSITORY_MODE");
    InvoiceRepository repo = "jdbc".equals(mode)
            ? new JdbcInvoiceRepository(...)
            : new InMemoryInvoiceRepository();
    return new InvoiceJob(tenantId, requestId, repo);
}
```

If `mode` is **deployment configuration for the application run**, the root should read, validate, and pick the adapter during composition, then pass the chosen adapter/factory into `InvoiceJobFactory`. Never silently fall back to in-memory if production config has a typo.

**Reasonable distinction:** a factory may intentionally create a **fresh per-task resource** if that is its responsibility, such as opening a unit of work from a shared pool. Distinguish **creating a per-request resource** from **choosing an infrastructure implementation**.

### 4.4. Storing Mutable Context in a Singleton Factory Field

```java
// Sketch illustrating concurrency and request data leak bugs.
final class UnsafeFactory {
    private String currentTenant;

    void setTenant(String tenantId) {
        currentTenant = tenantId;
    }

    InvoiceJob create() {
        return new InvoiceJob(currentTenant, ...);
    }
}
```

When two requests interleave `setTenant` and `create`, the factory can produce request A's job with tenant B. Rather than keeping a mutable `currentTenant` in a shared object, pass the tenant directly into `create(tenantId, requestId)`.

## 5. When to Use a Factory vs. Passing Parameters to a Method

Not all per-request data warrants a factory.

| Situation | Usually Sufficient Design | Reason |
| --- | --- | --- |
| Stateless service handles a synchronous command and returns a result | `service.handle(request)` | No new object with state/lifecycle is needed |
| Each task needs an object carrying immutable context across **multiple steps** | `factory.create(context)` → per-task object | All steps share identity, policies, and state |
| Each task needs a transaction/session that must be closed | Factory opens resource, caller manages `AutoCloseable` object | Clear lifecycle and ownership |
| Multiple variants chosen by a startup mode | Root picks implementation, injects appropriate factory | Separates technology selection from request data |
| Strategy selected per order | Policy/selector receives business data | Avoids turning domain rules into bootstrap conditionals |
| Creating a small value object with no resources or dependencies | Constructor or simple static factory | No DI container or app-wide factory needed |

**Pragmatic rule:** if the new object is just a single-call wrapper with no meaningful state or lifetime, check whether `process(command, context)` on a stateless service is simpler. A factory earns its keep when **object creation genuinely combines fixed dependencies with runtime input or lifecycle-managed resources**.

## 6. Practice Design: Multi-Tenant, Per-Request Invoicing

We will write a plain-Java program with these roles:

| Component | Responsibility | Lifetime in Example |
| --- | --- | --- |
| `PricePolicy` | Supplies unit price by SKU | Shared in graph |
| `InvoiceRepository` | Saves new invoices and looks them up by tenant | Shared in graph |
| `ReceiptSink` | Accepts receipt requests | Shared in graph |
| `Clock` | Supplies invoice creation timestamp | Shared in graph |
| `RequestLeaseFactory` | Issues a lease per execution | Shared in graph |
| `RequestContext` | Tenant ID and request ID | Single execution |
| `InvoiceJobFactory` | Combines shared dependencies with runtime context | Shared in graph |
| `InvoiceJob` | Processes **one** invoice in one execution, owns lease | Single execution |

```mermaid
flowchart TD
    Root["Composition root"]
    Factory["InvoiceJobFactory<br/>lives with graph"]
    Shared["PricePolicy / Repository / ReceiptSink / Clock<br/>injected dependencies"]
    LeaseFactory["RequestLeaseFactory"]
    ReqA["Request A: tenant-a / req-1"]
    ReqB["Request B: tenant-b / req-2"]
    JobA["InvoiceJob A<br/>context A + lease A"]
    JobB["InvoiceJob B<br/>context B + lease B"]
    Root -->|"creates and injects"| Factory
    Root -->|"creates"| Shared
    Root -->|"creates"| LeaseFactory
    Shared --> Factory
    LeaseFactory --> Factory
    ReqA -->|"create(...)"| Factory
    ReqB -->|"create(...)"| Factory
    Factory -->|"creates"| JobA
    Factory -->|"creates"| JobB
```

The diagram shows **one reused factory** producing **two distinct per-request objects**. Context data is not stored as mutable fields in the factory; each `create(...)` creates a fresh context and a fresh lease.

**Intentional model limitations:** `InvoiceRepository` uses an in-memory `LinkedHashMap`, not a real database or transaction. `RequestLease` only simulates lifetime without opening real sockets/connections. The program runs **sequentially on a single thread**. Concurrency, tenant security, and durability must be verified separately when swapping in real adapters.

## 7. Complete `Main.java` Program

Everything below runs on **JDK 11 or later**, using only the Java standard library. Save verbatim as **`Main.java`**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class Main {
    // RUNTIME DATA: immutable snapshot for one request.
    static final class RequestContext {
        final String tenantId;
        final String requestId;

        RequestContext(String tenantId, String requestId) {
            this.tenantId = requireText(tenantId, "tenantId");
            this.requestId = requireText(requestId, "requestId");
        }
    }

    static String requireText(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " is required");
        }
        return value;
    }

    // Use-case result data.
    static final class Invoice {
        final String tenantId;
        final String requestId;
        final String invoiceId;
        final long totalCents;
        final Instant createdAt;

        Invoice(
                RequestContext context,
                String invoiceId,
                long totalCents,
                Instant createdAt) {
            Objects.requireNonNull(context, "context");
            this.tenantId = context.tenantId;
            this.requestId = context.requestId;
            this.invoiceId = requireText(invoiceId, "invoiceId");
            if (totalCents < 0) {
                throw new IllegalArgumentException("negative total");
            }
            this.totalCents = totalCents;
            this.createdAt =
                    Objects.requireNonNull(createdAt, "createdAt");
        }
    }

    // FIXED DEPENDENCIES: contracts used by the job.
    interface PricePolicy {
        long unitPriceCents(String sku);
    }

    static final class FixedPricePolicy implements PricePolicy {
        private final long unitPrice;

        FixedPricePolicy(long unitPrice) {
            if (unitPrice < 0) {
                throw new IllegalArgumentException("negative unit price");
            }
            this.unitPrice = unitPrice;
        }

        @Override
        public long unitPriceCents(String sku) {
            requireText(sku, "sku");
            return unitPrice;
        }
    }

    interface InvoiceRepository {
        void saveNew(Invoice invoice);
        Optional<Invoice> find(String tenantId, String invoiceId);
    }

    // Fake: partitions data by tenant; no real transactions.
    static final class InMemoryInvoiceRepository
            implements InvoiceRepository {
        private final Map<String, Map<String, Invoice>> byTenant =
                new LinkedHashMap<>();

        @Override
        public void saveNew(Invoice invoice) {
            Objects.requireNonNull(invoice, "invoice");
            Map<String, Invoice> invoices = byTenant.computeIfAbsent(
                    invoice.tenantId, key -> new LinkedHashMap<>());
            if (invoices.putIfAbsent(invoice.invoiceId, invoice) != null) {
                throw new IllegalArgumentException(
                        "duplicate invoice for tenant");
            }
        }

        @Override
        public Optional<Invoice> find(String tenantId, String invoiceId) {
            Map<String, Invoice> invoices = byTenant.get(tenantId);
            return invoices == null
                    ? Optional.empty()
                    : Optional.ofNullable(invoices.get(invoiceId));
        }
    }

    interface ReceiptSink {
        void requestReceipt(Invoice invoice);
    }

    // Spy: records requests only, does NOT send real receipts.
    static final class RecordingReceiptSink implements ReceiptSink {
        final List<String> requests = new ArrayList<>();

        @Override
        public void requestReceipt(Invoice invoice) {
            requests.add(invoice.tenantId + "/" + invoice.invoiceId);
        }
    }

    // Resource belonging to ONE request: simulated lease.
    interface RequestLease extends AutoCloseable {
        void ensureActive();

        @Override
        void close();
    }

    interface RequestLeaseFactory {
        // Caller receives ownership and must close the lease.
        RequestLease open(RequestContext context);
    }

    static final class TrackingLeaseFactory
            implements RequestLeaseFactory {
        int opened;
        int closed;

        @Override
        public RequestLease open(RequestContext context) {
            Objects.requireNonNull(context, "context");
            opened++;
            return new RequestLease() {
                private boolean isClosed;

                @Override
                public void ensureActive() {
                    if (isClosed) {
                        throw new IllegalStateException(
                                "request lease is closed");
                    }
                }

                @Override
                public void close() {
                    if (!isClosed) {
                        isClosed = true;
                        closed++;
                    }
                }
            };
        }
    }

    // PER-REQUEST OBJECT: holds own context + own lease.
    static final class InvoiceJob implements AutoCloseable {
        private final RequestContext context;
        private final PricePolicy pricing;
        private final InvoiceRepository repository;
        private final ReceiptSink receipts;
        private final Clock clock;
        private final RequestLease lease;
        private boolean processed;
        private boolean isClosed;

        InvoiceJob(
                RequestContext context,
                PricePolicy pricing,
                InvoiceRepository repository,
                ReceiptSink receipts,
                Clock clock,
                RequestLease lease) {
            this.context = Objects.requireNonNull(context, "context");
            this.pricing = Objects.requireNonNull(pricing, "pricing");
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
            this.clock = Objects.requireNonNull(clock, "clock");
            this.lease = Objects.requireNonNull(lease, "lease");
        }

        Invoice place(
                String invoiceId, String sku, int quantity) {
            if (isClosed) {
                throw new IllegalStateException("invoice job is closed");
            }
            lease.ensureActive();
            if (processed) {
                throw new IllegalStateException(
                        "invoice job already processed");
            }

            requireText(invoiceId, "invoiceId");
            requireText(sku, "sku");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }
            long unitPrice = pricing.unitPriceCents(sku);
            if (unitPrice < 0) {
                throw new IllegalStateException(
                        "price policy violated its contract");
            }
            long total = Math.multiplyExact(unitPrice, quantity);
            Invoice invoice = new Invoice(
                    context, invoiceId, total, clock.instant());

            // After the first write side effect, place must not be called again.
            repository.saveNew(invoice);
            processed = true;
            receipts.requestReceipt(invoice);
            return invoice;
        }

        @Override
        public void close() {
            if (!isClosed) {
                isClosed = true;
                lease.close();
            }
        }
    }

    // FACTORY: holds only shared dependencies, never currentTenant.
    static final class InvoiceJobFactory {
        private final PricePolicy pricing;
        private final InvoiceRepository repository;
        private final ReceiptSink receipts;
        private final Clock clock;
        private final RequestLeaseFactory leases;

        InvoiceJobFactory(
                PricePolicy pricing,
                InvoiceRepository repository,
                ReceiptSink receipts,
                Clock clock,
                RequestLeaseFactory leases) {
            this.pricing = Objects.requireNonNull(pricing, "pricing");
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
            this.clock = Objects.requireNonNull(clock, "clock");
            this.leases = Objects.requireNonNull(leases, "leases");
        }

        InvoiceJob create(String tenantId, String requestId) {
            // Validate runtime data BEFORE opening any resource.
            RequestContext context =
                    new RequestContext(tenantId, requestId);

            RequestLease lease = Objects.requireNonNull(
                    leases.open(context), "lease factory returned null");
            try {
                // Transfer lease ownership to InvoiceJob.
                return new InvoiceJob(
                        context, pricing, repository,
                        receipts, clock, lease);
            } catch (RuntimeException | Error failure) {
                // If job creation fails, no caller exists yet to close the lease.
                try {
                    lease.close();
                } catch (RuntimeException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
                throw failure;
            }
        }
    }

    // Shared graph, assembled at one place.
    static final class Application {
        final InvoiceJobFactory jobs;
        final InMemoryInvoiceRepository repository;
        final RecordingReceiptSink receipts;
        final TrackingLeaseFactory leases;

        Application(
                InvoiceJobFactory jobs,
                InMemoryInvoiceRepository repository,
                RecordingReceiptSink receipts,
                TrackingLeaseFactory leases) {
            this.jobs = Objects.requireNonNull(jobs, "jobs");
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
            this.leases = Objects.requireNonNull(leases, "leases");
        }
    }

    // COMPOSITION ROOT: select fixed dependencies once.
    static Application compose() {
        PricePolicy prices = new FixedPricePolicy(2_500);
        InMemoryInvoiceRepository repository =
                new InMemoryInvoiceRepository();
        RecordingReceiptSink receipts =
                new RecordingReceiptSink();
        TrackingLeaseFactory leases =
                new TrackingLeaseFactory();
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);

        InvoiceJobFactory jobs = new InvoiceJobFactory(
                prices, repository, receipts, clock, leases);
        return new Application(jobs, repository, receipts, leases);
    }

    static void checkInvalidContext(
            Application app, int previousOpens) {
        boolean rejected = false;
        try {
            app.jobs.create("", "REQ-INVALID");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected || app.leases.opened != previousOpens) {
            throw new AssertionError(
                    "invalid context opened a request resource");
        }
    }

    public static void main(String[] args) {
        Application app = compose();

        // Two requests SHARE the factory and fixed dependencies.
        InvoiceJob first = app.jobs.create("tenant-a", "req-1");
        Invoice invoiceA;
        try (first) {
            invoiceA = first.place("INV-1", "BOOK", 2);
        }

        Invoice invoiceB;
        try (InvoiceJob second =
                app.jobs.create("tenant-b", "req-2")) {
            invoiceB = second.place("INV-1", "BOOK", 3);
        }

        // Same invoice ID but isolated under two different tenants.
        if (invoiceA.totalCents != 5_000
                || invoiceB.totalCents != 7_500
                || !invoiceA.requestId.equals("req-1")
                || !invoiceB.requestId.equals("req-2")
                || app.repository.find("tenant-a", "INV-1").isEmpty()
                || app.repository.find("tenant-b", "INV-1").isEmpty()
                || !app.receipts.requests.equals(
                        List.of("tenant-a/INV-1", "tenant-b/INV-1"))) {
            throw new AssertionError("request contexts were mixed");
        }
        if (!invoiceA.createdAt.equals(
                Instant.parse("2026-01-01T00:00:00Z"))) {
            throw new AssertionError("Clock was not injected");
        }

        // Using the object after close must be rejected.
        boolean closedRejected = false;
        try {
            first.place("INV-2", "BOOK", 1);
        } catch (IllegalStateException expected) {
            closedRejected = true;
        }
        if (!closedRejected) {
            throw new AssertionError("closed job accepted new work");
        }

        checkInvalidContext(app, 2);
        if (app.leases.opened != 2 || app.leases.closed != 2) {
            throw new AssertionError("request lease was leaked");
        }

        System.out.println(
                "Tenant A total: " + invoiceA.totalCents + " cents");
        System.out.println(
                "Tenant B total: " + invoiceB.totalCents + " cents");
        System.out.println("Leases opened/closed: "
                + app.leases.opened + "/" + app.leases.closed);
        System.out.println("Plain Java verification: PASS");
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
Tenant A total: 5000 cents
Tenant B total: 7500 cents
Leases opened/closed: 2/2
Plain Java verification: PASS
```

### 7.1. Why Is This a Factory Combining Two Types of Information?

`compose()` constructs `FixedPricePolicy`, `InMemoryInvoiceRepository`, `RecordingReceiptSink`, `Clock`, and `TrackingLeaseFactory` once for the object graph. All of them are passed into `InvoiceJobFactory`'s constructor. The factory **does not read environment variables on incoming requests** and **does not pick infrastructure itself**.

When calling `jobs.create("tenant-a", "req-1")`, the factory creates a `RequestContext` holding request A's data, opens lease A, and constructs `InvoiceJob A`. The call for tenant B creates a separate context, lease, and job. Both jobs share the collaborators chosen at the root.

Because `InvoiceJob` holds its own context, each call to `place(...)` does not have to re-accept `tenantId` and `requestId`, and the job can control invocation count as well as resource close timing.

### 7.2. Which States Are Shared?

- **Shared:** `PricePolicy`, repository, receipt sink, clock, and lease factory **by graph design**.
- **Not shared between executions:** `RequestContext`, `RequestLease`, `InvoiceJob`, and the job's `processed` and `isClosed` flags.
- **Multiple tenants' data** can live inside one infrastructure repository while being partitioned by tenant; in the example, `Map<String, Map<String, Invoice>>` makes that partitioning visible.

This is **not a security authorization mechanism**. Any caller with access to the in-memory repository could still pass any tenant ID to query; a production application needs **authentication, authorization, and tenant isolation at appropriate boundaries**, not just a `tenantId` key.

### 7.3. Who Is Responsible for Closing the Lease?

`RequestLeaseFactory.open(...)` **issues the resource and transfers management responsibility** to the factory. Once `InvoiceJob` is constructed successfully, responsibility to close the lease transfers onward to the **job/caller owning the job**. Therefore the caller uses:

```java
try (InvoiceJob job = jobs.create(tenantId, requestId)) {
    job.place(invoiceId, sku, quantity);
}
```

Upon exiting the `try-with-resources` block, Java invokes `InvoiceJob.close()`, and the job closes its lease. When context data is invalid, the factory **never opens a lease**. If the job constructor fails **after the lease has been issued**, the factory attempts to close the lease in its `catch` block so no unowned resource is leaked.

**Limitation:** if `RequestLeaseFactory.open(...)` partially opens a resource and throws **before returning a handle**, the factory implementation opening the resource must clean up that partial allocation itself. The outer factory cannot close a handle it never received.

### 7.4. Why Is `processed` Set Before Requesting a Receipt?

`InvoiceJob.place(...)` saves the invoice, marks the job processed, and then requests the receipt. If `ReceiptSink` throws an exception, the invoice may **already be saved**, so you must not assume retrying `place(...)` is safe. `processed` prevents blind retries on the same job, though it **does not solve cross-system consistency**.

Production may require a transactional outbox, idempotency keys, pending-send status, or compensation mechanisms. This exercise focuses on DI, factories, and lifetimes; it **does not** prove distributed transactions or cross-system atomicity.

### 7.5. Why Not Run the Demo Adapters Multithreaded?

`LinkedHashMap`, `ArrayList`, and `int` counters in the illustrative adapters are **not thread-safe**. The factory is designed without mutable context, yet **shared dependencies must still satisfy concurrency safety per contract** if the application serves parallel requests.

Swap in safer repository adapters or appropriate concurrent data structures when needed; using a factory alone does not guarantee thread safety.

## 8. Tests That Should Be Added

The program already includes checks via `AssertionError`. When structuring them into unit tests with JUnit or another framework, organize them as follows:

| Case | What to Verify | Double's Role |
| --- | --- | --- |
| Create jobs for tenants A and B | Two distinct contexts, no overwriting | Fake repository |
| Two jobs with the same invoice ID in different tenants | Results partitioned as required by contract | Fake repository |
| Only one fixed dependency instance across both jobs | Factory reuses injected dependencies | Fake/spy checking wiring |
| Blank `tenantId` | Fails **before** opening a lease | Tracking lease factory |
| Valid `create` | Each job opens exactly one lease | Spy/tracking factory |
| Exiting `try-with-resources` | Corresponding lease is closed | Spy/tracking factory |
| Calling `place` after `close` | Throws error, writes no extra data | Fake repository |
| Negative price from policy | Consumer rejects contract-violating result | Stub returning negative price |
| Invoice save failure | Does not request receipt | Failing repository stub + spy sender |
| Send failure after save | Does not assume data was rolled back | Fake repository + failing sender stub |
| Real database adapter | Tenant constraints, transactions, cleanup, concurrency | Integration/contract tests |

### 8.1. Testing the Factory with Fake Dependencies

A nice property of `InvoiceJobFactory` is that its constructor accepts interfaces/values; tests can supply:

```java
// Illustrative snippet using nested classes of Main.java from Section 7.
Main.PricePolicy stubPrice = sku -> 100;
Main.InMemoryInvoiceRepository fake =
        new Main.InMemoryInvoiceRepository();
Main.RecordingReceiptSink spy =
        new Main.RecordingReceiptSink();
Main.TrackingLeaseFactory leases =
        new Main.TrackingLeaseFactory();

Main.InvoiceJobFactory factory = new Main.InvoiceJobFactory(
        stubPrice,
        fake,
        spy,
        java.time.Clock.fixed(
                java.time.Instant.parse("2026-01-01T00:00:00Z"),
                java.time.ZoneOffset.UTC),
        leases);

try (Main.InvoiceJob job = factory.create("tenant-x", "req-x")) {
    Main.Invoice invoice = job.place("I-X", "SKU-X", 2);
    if (invoice.totalCents != 200) {
        throw new AssertionError("unexpected total");
    }
}
if (leases.opened != 1 || leases.closed != 1) {
    throw new AssertionError("lease lifecycle is wrong");
}
```

This check does not construct `Application` or call the production composition root. It verifies that **the factory properly combines dependencies and context**, without proving that real database or notification adapters work.

### 8.2. Testing Failure After Opening a Resource

For complex factories, create a test double for `RequestLeaseFactory` and an intentional way for subsequent object creation to fail (for example, a real constructor with additional validation/initialization that can throw). The test must confirm the factory cleans up the newly opened lease and leaves no unmanaged resource behind.

In the main program, `InvoiceJob`'s constructor only checks dependencies already validated in the factory constructor, so the post-`open` cleanup branch rarely runs. It still expresses the **ownership rule** to preserve when created objects have richer initialization. Do not break production null checks artificially just to "hit coverage."

### 8.3. Distinguishing Factory Tests From Use-Case Tests

- **Factory tests:** focus on wiring the right dependencies, forwarding runtime context intact, and owning/closing resources properly.
- **Use-case tests:** focus on calculation rules, validation, and behavior when repository/sender fails.
- **Wiring tests:** did the root choose the right implementation for the deployment mode?
- **Integration tests:** do real adapters uphold contracts, manage transactions/concurrency, and clean up?

Do not write a full-system boot test for every trivial pricing case, yet do not assume fake tests can replace integration tests.

## 9. Common Design Variations

### 9.1. Making the Factory an Interface When Substitution Is Needed

When callers must depend on an abstraction, you can declare:

```java
interface InvoiceJobs {
    InvoiceJob create(String tenantId, String requestId);
}

final class DefaultInvoiceJobs implements InvoiceJobs {
    // Collaborators are constructor-injected.
    // create(...) combines them with runtime data.
}
```

However, if there is currently only one simple factory, no substitution need, and the code is already easy to test, injecting the concrete factory class **is not automatically wrong**. An interface helps when it protects a stable seam, not merely so every class has a matching interface.

### 9.2. A Factory Creating an Entire Short-Lived Object Graph

Sometimes a request requires multiple collaborating objects:

```text
RequestGraphFactory
  -> creates per-request UnitOfWork
  -> creates RequestContext
  -> creates CommandHandler(context, unitOfWork, sharedPolicy)
  -> creates ResponseAssembler
  -> returns RequestGraph (AutoCloseable)
```

Here the factory acts as a **local per-request composition root**. The app-wide root still wires long-lived dependencies; the request factory receives resource factories and shared services from the root.

Do not let a request factory reach into a global container on each creation. If a framework already provides request scope, understand its mechanism before building a redundant factory layer.

### 9.3. Combining a Factory with a Provider

A provider can be an injected collaborator:

```java
interface UnitOfWorkFactory {
    UnitOfWork open();
}
```

A job factory can use this provider to open resources at the right moment, provided you clarify:

- Does `open()` return a **fresh instance** or an instance bound to the current scope?
- Who is obligated to call `close()`?
- Is calling it outside a request scope valid?
- Is the provider thread-safe?

**Injecting a provider does not fix captive dependency** if code calls the provider once and caches the request-scoped resource in a singleton's field.

### 9.4. Assisted Injection with a DI Container

Some DI frameworks offer features to auto-generate factory implementations from **registered dependencies** plus **runtime parameters**. Annotations and APIs vary by library; do not assume a universal annotation name across all containers.

Understand the plain-Java contract first:

```text
Root registers PricePolicy, Repository, ReceiptSink, Clock
         |
         v
Inject InvoiceJobFactory
         |
Caller supplies tenantId, requestId
         |
         v
Factory builds InvoiceJob with right scope and ownership
```

A container can reduce wiring boilerplate, yet you still must decide **where context comes from**, **job lifetime**, **who closes leases**, **how errors are handled**, and **whether sharing collaborators is safe**.

## 10. Factories Do Not Replace Wiring Configuration

A factory can be injected with an `InvoiceRepository` instance, yet **who chose that repository?**

The **composition root** (or DI container configuration module) picks the adapter based on validated configuration:

```java
// Sketch: pick adapter for ONE application run.
InvoiceRepository repository;
switch (settings.storageMode()) {
    case IN_MEMORY:
        repository = new InMemoryInvoiceRepository();
        break;
    case DATABASE:
        repository = new JdbcInvoiceRepository(dataSource);
        break;
    default:
        throw new IllegalArgumentException("unknown storage mode");
}

InvoiceJobFactory jobs = new InvoiceJobFactory(
        pricing, repository, receiptSink, clock, leaseFactory);
```

This sketch does not compile standalone; it uses hypothetical implementations/config. The key point is that **the factory must not re-decide based on environment variables on every request**.

Do not conflate three questions:

1. **Which implementation to choose?** Decided by configuration/composition site.
2. **When to create a new instance?** Decided by scope/lifetime and factory.
3. **With which request's data?** Supplied by the caller when invoking `create(...)`.

Answering these three questions at their proper boundaries keeps the object graph easy to explain and test.

## 11. Scope, Ownership, and Side Effects When a Factory Creates Resources

An object returned by a factory can be just a **value object** needing no closing, or a **resource-owning object** needing `AutoCloseable`. There is no rule that **every** factory must return `AutoCloseable`.

When the object holds resources:

| Step | Responsibility | Questions to Clarify |
| --- | --- | --- |
| Before `open` | Validate context | Is invalid input rejected before allocation? |
| `open` resource | Factory/resource provider | If partial open fails, who cleans up? |
| Create object | Factory combines fixed + runtime | If constructor throws, is the opened handle closed? |
| Return object | Transfer ownership | Who must call `close()`, and within what scope? |
| Process | Per-request object | Does it leak state to another request or allow unsafe retry? |
| Finish | Caller/handler | Is it closed even on exceptions or cancellation? |
| App shutdown | Root/host | Does it wait for active jobs to finish before closing shared dependencies? |

**Closing a lease differs from closing a shared resource.** If a factory receives a shared connection pool and borrows a connection per request, the caller may need to close the **connection lease** to return it to the pool. The root/host owns the pool and closes the pool at application shutdown. Exact `close()` semantics follow the specific library contract.

### 11.1. Avoid Side Effects in Constructors When Possible

For a listener, scheduler, or server, constructing an object and starting to accept work should generally be **two separate boundaries**. A job-creating factory may have to open a lease immediately as part of `create()`'s contract; if so, it must do it **deliberately**, with cleanup, and without accidentally registering background consumers before the graph is ready.

If the returned object has a `start()` method, decide:

- Does the factory only create while the caller decides when to start?
- Or is `createStarted()` an explicit API transferring ownership of an already-activated object?
- If starting fails partway through, who cleans up already-opened resources?

There is no single answer for every resource type; contract consistency and cleanup are what matter.

## 12. Anti-Patterns to Avoid

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Singleton factory has mutable `currentTenant` field | Overlapping requests can use the wrong tenant | Pass context to `create(...)` |
| Factory reads env vars and picks JDBC/console per request | Scattered config decisions, hard to test | Root chooses adapter, injects into factory |
| New object queries global container for dependencies | Hidden dependencies, opaque scopes | Factory receives fixed deps via constructor and injects explicitly |
| Root tries to create all per-request objects at startup | No `requestId`/`tenantId` yet, wrong lifetime | Factory creates when runtime input arrives |
| Shared service holds a closed per-request object | Captive dependency, use-after-close | Proper scope, factory/provider, or method parameter |
| `create()` opens lease, caller never closes it | Connection/session leak, pool exhaustion | `AutoCloseable` + clear ownership |
| Factory closes shared pool after each job | Other requests lose shared resource | Distinguish lease owner from pool owner |
| Factory returns the same mutable job for multiple requests | State/`processed` flags collide | Return a fresh instance per request |
| Switching behavior via `instanceof` in use case | Consumer knows adapter details | Shared contract, selection at root |
| Testing factory while ignoring real adapter | Misses transactions, security, concurrency | Corresponding contract/integration tests |
| Adding a factory when only passing one number to a method | Extra object/lifecycle with zero value | Prefer a simple stateless service when sufficient |
| Catching all errors and falling back to fake/no-op | Risks losing data or critical side effects | Fail fast; fallbacks must be explicitly authorized |

## 13. Extension Exercises

### Exercise A — Factory Accepting Additional Runtime Parameters

Add `correlationId` to `RequestContext`. Ensure it is passed through `InvoiceJobFactory.create(...)` and can be used for logging/tracing **without storing it in a `currentCorrelationId` field on the factory**.

**Hint:** add a `final` field to the context, validate input, and update the factory signature. If many related parameters are needed, consider `create(RequestContext)` so callers pass an already-validated value object.

### Exercise B — A Multi-Step Job

Suppose after creating a job, the caller invokes `validateItems(...)`, `calculateTotals()`, and `persist()` within the same transaction. Choose where to store state across the three steps and define the `close()` boundary.

**Hint:** state belongs to the job with its own lifetime, not the shared factory; the same lease/transaction is held inside the job and closed at the end. Enforce state rules so `persist` cannot run twice or execute after close.

### Exercise C — Real Infrastructure Adapters

Replace `InMemoryInvoiceRepository` with a JDBC adapter and `TrackingLeaseFactory` with a provider opening a real unit of work. Who closes the connection pool? Who returns the borrowed connection? Does the factory need to know SQL?

**Hint:** root/host manages the pool; request/job manages the lease/transaction. The repository adapter knows SQL; the factory only needs interfaces and resource-opening contracts, never putting SQL in `create()`.

### Exercise D — Job Creation Failure After Opening Lease

Design an initialization step after `open(...)` that can fail. Describe the test assertions needed to prove the lease does not leak when `create(...)` throws.

**Hint:** create a test double tracking `open`/`close` and configure the initialization step to throw; verify closed lease count equals opened lease count and the original error is preserved.

### Exercise E — Concurrent Requests

Run two requests in parallel using an executor. Which classes in the example are **not yet** thread-safe and must change? Could `currentTenant` be stored on the factory?

**Hint:** `LinkedHashMap`, `ArrayList`, and `int` counters are not thread-safe; replace them with appropriate adapters/concurrency policies. The factory must not hold mutable tenant state. You also need real database uniqueness rules and transaction isolation.

## 14. Self-Check

**Scenario 1.** `InvoiceJobFactory` is created once at the application root with a repository and clock. Each request calls `create(tenantId, requestId)`. Must this factory create a new repository per request?

**Hint:** No. The factory can share the repository if the contract permits; each job only needs its own context/lease. Repository scope and job scope are two separate decisions.

**Scenario 2.** A singleton service accepts `RequestContext` in its constructor and retains it for the application's lifetime. Why is this risky?

**Hint:** It can retain the first request's data and reuse it for subsequent requests, or hold an expired resource. Supply context at the right time via per-request objects or method parameters.

**Scenario 3.** A factory is injected, yet each `create` calls `System.getenv("DB_MODE")` and selects a different repository. Has implementation selection been separated properly?

**Hint:** No, if mode is application-level config. The root should parse/validate and choose the adapter, then inject it into the factory; the factory only combines it with runtime parameters.

**Scenario 4.** A caller creates a job holding a connection lease, processes it, and skips `close()` relying on Java's garbage collector. Is that acceptable?

**Hint:** No. Garbage collection does not substitute for external resource cleanup contracts. Use `try-with-resources` or equivalent guaranteed lifecycle management.

**Scenario 5.** An application service only computes `fee = unitPrice * quantity` per call, holding no state or resources. Must you create `FeeCalculationFactory` and `FeeCalculationJob` for every request?

**Hint:** No. A stateless service receiving the policy via constructor and data via method parameters is simpler.

**Scenario 6.** A factory opens a lease and then the new object's constructor throws. Who must close the lease?

**Hint:** Before transferring ownership successfully to the caller, the factory remains responsible for cleaning up the lease it received. If `open()` itself fails before returning a handle, the resource-opening implementation must clean up partial initialization.

**Scenario 7.** A factory creates two jobs for two tenants, yet the repository keys only by invoice ID without checking tenant. Has the factory completely solved data isolation?

**Hint:** No. Per-request context does not replace partition keys, authorization, and adapter/database constraints. Test data isolation and tenant security explicitly.

**Scenario 8.** The root shares an unsynchronized mutable `ArrayList`-backed `ReceiptSink` across concurrent requests. The factory holds no mutable state. Is the system thread-safe?

**Hint:** No. Shared collaborators must be thread-safe per contract; having a stateless factory alone is insufficient.

**Scenario 9.** After the repository saves an invoice successfully, `ReceiptSink` throws. Can you unconditionally call `place(...)` again to "retry"?

**Hint:** No. Saving the invoice already produced a side effect; retrying could create duplicates or corrupt state. Use idempotency/transactional outbox/proper error policies.

## 15. Workflow for Applying This in a Project

1. **Draw the current object graph.** Mark which components are created by the root and which only when a request arrives.
2. **Classify data.** Separate fixed dependencies (clients, ports, policies, clock) from runtime data (tenant, request ID, transaction ID).
3. **Verify whether a per-request object is truly needed.** For a single stateless call, prefer method parameters over a factory.
4. **Define a narrow factory.** `create(...)` takes only runtime data needed for construction; never pass a whole container or global configuration bag.
5. **Constructor-inject fixed dependencies into the factory.** The composition root picks implementations and scopes.
6. **Use typed/immutable contexts.** Validate before opening resources; avoid mutable `currentRequest` fields in singletons.
7. **Specify ownership.** Who opens/closes leases, who cleans up if `create` fails, and which shared resources the root closes on shutdown?
8. **Test separately.** Test the factory, use cases, wiring, and real adapters; add concurrency and failure scenarios where risk demands.
9. **Review contracts and states.** How many times can a per-request object be called? Is it valid after close? Which side effects need idempotency?
10. **Only then integrate a DI container if appropriate.** Containers automate fixed dependencies, not runtime input/lifecycle decisions.

## 16. Key Takeaways

- **A factory is where fixed dependencies meet runtime data.** Infrastructure/policy dependencies are injected into the factory; tenant, request, and task arguments enter via `create(...)`.
- **The composition root chooses implementations**, and the factory is injected with those choices to construct per-request objects without querying a global container.
- **Each created object can carry its own context and lifecycle** even when the dependencies it uses are shared.
- **Never store mutable current-request state in a singleton factory.** Pass runtime data via explicit parameters and immutable value objects where appropriate.
- **A factory can transfer resource ownership** to the created object/caller; close promptly, including on exceptions.
- **Factories do not automatically guarantee thread safety, transactions, tenant security, or safe retries.** Those require separate contracts and tests.
- **Not every request needs a factory.** If a stateless service handles a call cleanly, method parameters can be simpler.
- **Plain Java suffices to practice assisted injection** before using DI container features.

When deciding whether to introduce a new factory, ask: **"Which dependencies exist at graph wiring time, which data is known only when the request arrives, how long must the new object live, and who closes its resources?"** Answering those four questions keeps DI scoped cleanly without adding factories just for ceremony.
