# Tracing Workflow from Resolution Request to Registration, Graph, and Lifecycle

When a Java application using **Dependency Injection (DI)** fails to start or a service receives the wrong collaborator, the first error message often fails to explain the whole cause. For instance, the screen may display only "cannot create `CheckoutHandler`", while the real problem is an unregistered `AuditClient`, a qualifier selecting the wrong implementation, or a request-scoped dependency retained inside a singleton.

To diagnose reliably, we must trace **the entire path from the resolution request to registration/binding, object graph, scope, and resource ownership**. Do not fix by inserting `new`, tweaking annotations, or turning every bean into a singleton before knowing where the bug lies.

This lesson belongs to the **DI Diagnostics** chapter of the Dependency Injection module, building on constructor injection, Inversion of Control (IoC), composition root, scope, and lifecycle. We will learn a tracing workflow applicable to both **manual DI** and **DI containers**, then practice in plain Java 17 with a small event-recording resolver. The example requires no framework and does not replace a production container.

> **Principle:** a single resolution involves multiple independent decisions: *what type is requested*, *which binding satisfies it*, *what graph must be built*, *in what scope is the instance shared*, and *who holds and closes the resource*. Diagnostics must pinpoint the wrong decision before changing wiring.

## 1. Identifying Symptoms and Classifying Fault Locations

DI symptoms often look alike while having distinct causes:

| Symptom | First Question | Example Causes |
|---|---|---|
| "No bean/binding for X" | Along which path is X requested? | Unregistered interface, registration outside current profile |
| "Multiple candidates for X" | How many bindings exist, which qualifier is selected? | Two implementations satisfy contract, missing explicit choice |
| "Circular dependency" | Which constructor path forms the cycle? | A requires B, and B requires A |
| "Cannot resolve scoped dependency" | Inside which scope is resolution running? | Request dependency requested outside a request |
| Request B's service uses request A's data | Which instance is retained longer than its contract? | Singleton holds request context or session |
| Tasks still call client after shutdown | Who stops intake and who closes client first? | Pool closed before consumers drained |
| Service created fine, yet first call fails | When is registration validated? | Lazy resolution, bad config, or unavailable infrastructure |
| Tests pass yet production uses wrong implementation | Where does test graph differ from production graph? | Qualifiers, profiles, overrides, feature flags, or tenant settings |

Do not immediately blame the framework for every failure. If a constructor demands `PaymentGateway` with no binding, that is a **composition error**. If the gateway was supplied yet the network times out, that is an **operational error of the collaborator**. If the gateway returns wrong business outcomes, that is a **behavior or contract bug**, not a resolver error.

A sound diagnostic method separates three layers:

1. **Composition:** types, registrations, selection, constructors, and graph.
2. **Lifetime:** scope, caching, lifespan, closing authority, and overly long-retained dependencies.
3. **Execution:** business calls, timeouts, networking, transactions, and response data.

The third layer may call for fakes, integration tests, or health checks; do not try to "fix bindings" to mask runtime incidents.

## 2. Standard Workflow: From Resolution Request to Resource Shutdown

Suppose an HTTP request needs a `CheckoutHandler`. Intended graph:

```text
                  Composition root
                         │
             register / pick factory
                         │
                         ▼
  RequestScope(REQ-1).resolve(CheckoutHandler)
                         │
                         ▼
           Binding: CheckoutHandler
                  scope=REQUEST
                         │
              ┌──────────┴─────────┐
              ▼                    ▼
     CheckoutService         RequestLedger
       scope=APP             scope=REQUEST
       /       \                  │
      ▼         ▼                 ▼
   Catalog   PricePolicy       AuditClient
   scope=APP scope=APP         scope=APP
```

Steps to check in strict order:

1. **Request:** which component invokes `resolve(CheckoutHandler.class)`? Is there a valid request scope?

2. **Registration:** does the container or composition root know how to build `CheckoutHandler`? Does its binding belong to the active environment?

3. **Selection:** are there multiple implementations, qualifiers, names, or keys? Are precedence rules explicit?

4. **Graph:** from the handler's constructor/factory, which collaborators are requested next? Which path lacks a binding or forms a cycle?

5. **Scope/cache:** is each dependency application-wide, request-scoped, or transient? Does a second resolution reuse the right instance within scope?

6. **Construction:** does the factory/constructor throw, return null, hit the network, or perform side effects?

7. **Lifecycle:** when the request ends, which resources close? When the app stops, which consumers must stop before shared clients/pools?

General diagnostic diagram:

```text
REQUEST: resolve(T)
        │
        ▼
Binding for T exists? ── no ───► MISSING_BINDING
        │ yes
        ▼
Right key/qualifier picked? ───► AMBIGUOUS / WRONG_BINDING
        │
        ▼
Current scope valid? ─── no ───► MISSING_SCOPE
        │
        ▼
Long-lived dependency holds
request dependency? ──── yes ──► CAPTIVE_DEPENDENCY
        │
        ▼
T already on build path? ──────► CYCLE
        │
        ▼
Valid cached instance exists?
       / \
     yes  no
      │     │
      ▼     ▼
    REUSE  resolve dependencies → CREATE
      │     │
      └──┬──┘
         ▼
     Use object
         │
         ▼
  Stop/drain → close scope → close app resources
```

Error labels are **classification codes for this practice lesson**, not universal standard error codes across all DI containers.

## 3. Gathering Evidence Before Changing the Graph

When encountering a DI failure, record a minimal set of facts:

| Evidence | Example | Why It Matters |
|---|---|---|
| **Resolution target** | `CheckoutHandler` | Shows where the request started |
| **Entry point** | HTTP controller, worker, CLI startup | Identifies scope-opening boundary |
| **Binding/key** | `AuditClient → RealAuditClient` | Identifies the actual implementation |
| **Qualifier/profile** | `@Qualifier("primary")`, `prod` | Distinguishes multiple candidates |
| **Dependency path** | `Handler → Ledger → AuditClient` | Pinpoints where binding is missing/wrong |
| **Scope of each node** | APP / REQUEST / TRANSIENT | Detects lifetime mismatches |
| **Instance identity** | Same or different reference across two requests | Confirms caching and sharing |
| **Failure timing** | Compile, startup, first resolve, request, shutdown | Isolates failure mechanism |
| **Ownership** | Root owns pool, request owns session | Isolates close/leak bugs |
| **Runtime conditions** | Config, feature flags, tenant, deploy version | Explains graph differences across environments |

A dependency path is far better than a generic "cannot create handler" message:

```text
MISSING_BINDING
  target : CheckoutHandler
  path   : CheckoutHandler
           → RequestLedger
           → AuditClient
  missing: AuditClient
  scope  : REQ-1
```

With **manual DI**, the path is usually visible in `new` calls and constructors in the composition root. With a **container**, the path may appear in the exception cause chain, debug logs, graph reports, or generated sources. If the container does not expose a path, you can add composition tests or diagnostics at the application boundary rather than scattering verbose logging across every business service.

**Avoid writing secrets into logs.** Diagnostic fields should be type names, keys, lifetimes, correlation IDs, and configuration versions; never log passwords, tokens, full request DTOs, or sensitive data just to find a binding.

## 4. Reading Registrations and Implementation Selection Rules Properly

An interface may have multiple implementations:

```java
interface AuditClient {
    void append(String event);
}

final class LocalAuditClient implements AuditClient { /* ... */ }
final class RemoteAuditClient implements AuditClient { /* ... */ }
```

If `RequestLedger` needs `AuditClient`, the system must determine **which implementation is supplied**. In plain Java:

```java
AuditClient audit = new RemoteAuditClient(settings);
RequestLedger ledger = new RequestLedger(audit);
```

In a container, selection can rely on qualifiers, names, type keys, profiles, or factories. There is no universal rule like "with two implementations, the container picks the newest class" across all frameworks. Some containers report ambiguous bindings, some use default/primary/registration precedence, and some require explicit choice.

When diagnosing, ask in order:

1. **Does the registration exist?** Was it actually loaded in the running process and profile?
2. **Does the key match?** `Catalog` differs from `Catalog<Product>` if the container checks generic types; qualifier `local` differs from `remote`.
3. **Are there multiple candidates?** If so, what selection mechanism is configured?
4. **Was the registration overridden?** Did a test module, profile, plugin, or another module replace the binding?
5. **Which implementation does the factory return?** Does the factory read environment variables or tenant keys?
6. **When is the choice fixed?** Startup, request, or per invocation?

If the issue is a missing binding, adding the right binding may suffice. If the choice is wrong, fix the **selection policy**. If the scope is wrong, changing qualifiers will not fix overly long resource retention.

## 5. Object Graph: Follow Constructor Paths Rather Than Guessing from Class Names

A node in the graph represents a **dependency to resolve**, and an edge `A → B` means A depends on B:

```text
CheckoutHandler → CheckoutService → Catalog
                 │                  └→ PricePolicy
                 └→ RequestLedger → AuditClient
```

If `AuditClient` is unbound, the failure originates deep in the graph. Reading `CheckoutHandler`'s constructor alone might miss that node.

When suspecting a cycle:

```text
ServiceA → ServiceB → ServiceC
   ▲                    │
   └────────────────────┘
```

Identify the **dependency path being constructed**, not merely classes holding runtime references to each other. Constructor cycles usually make it impossible to instantiate any complete object, unless the framework provides lazy/proxy/provider mechanisms and corresponding semantics.

Injecting `Provider<ServiceB>` can defer an edge yet does not fix a flawed model itself. If A and B genuinely require each other to initialize, you still need to split responsibilities, extract a third collaborator, or change how they communicate.

**Distinguish constructor cycles from recursive method calls:** an acyclic constructor graph does not guarantee business calls never recurse infinitely; that is a different class of bug.

## 6. Java 17 Practice: Minimal Resolver with Tracing

We build a small container to observe every step:

- `register(key, lifetime, factory)` registers how to build a type.
- `resolve(key)` resolves an application-level dependency.
- `openRequest(id).resolve(key)` resolves a dependency inside a request scope.
- Every instance creation or reuse step is recorded in an event list.
- Missing binding, missing scope, request dependency captured by singleton, and constructor cycle errors emit **codes and paths**.
- Application/request resources implementing `Managed` are closed within owner-managed scopes.

This is an **educational model**, not a production container: no reflection, qualifiers, full generic keys, concurrent dynamic registration, proxies, async scope propagation, or framework lifecycle hooks. We use explicit Java factories to focus on the **diagnostic workflow**, not class-scanning algorithms.

### 6.1. Complete Source Code: `DiDiagnosticsDemo.java`

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class DiDiagnosticsDemo {

    enum Lifetime {
        APPLICATION, REQUEST, TRANSIENT
    }

    interface Managed extends AutoCloseable {
        @Override
        void close();
    }

    @FunctionalInterface
    interface Factory<T> {
        T create(Lookup lookup);
    }

    static final class DiFailure extends IllegalStateException {
        private final String code;

        DiFailure(String code, String message, Throwable cause) {
            super(message, cause);
            this.code = code;
        }

        String code() {
            return code;
        }
    }

    static final class Registration<T> {
        final Lifetime lifetime;
        final Factory<T> factory;

        Registration(Lifetime lifetime, Factory<T> factory) {
            this.lifetime = lifetime;
            this.factory = factory;
        }
    }

    // Mỗi yêu cầu phân giải có path riêng, không dùng global locator.
    static final class ResolutionState {
        final TraceContainer container;
        final RequestScope request;
        final Deque<Class<?>> path = new ArrayDeque<>();
        final Deque<Lifetime> parentLifetimes = new ArrayDeque<>();

        ResolutionState(
                TraceContainer container, RequestScope request) {
            this.container = container;
            this.request = request;
        }
    }

    static final class Lookup {
        private final ResolutionState state;

        Lookup(ResolutionState state) {
            this.state = state;
        }

        <T> T get(Class<T> type) {
            return state.container.resolveInside(type, state);
        }

        String requestId() {
            if (state.request == null) {
                throw new IllegalStateException(
                    "No active request scope");
            }
            return state.request.id;
        }
    }

    static final class TraceContainer implements Managed {
        private final Map<Class<?>, Registration<?>> bindings =
            new LinkedHashMap<>();
        private final Map<Class<?>, Object> applicationCache =
            new HashMap<>();
        private final Deque<Managed> applicationOwned =
            new ArrayDeque<>();
        private final List<String> events;

        private boolean closed;
        private int activeRequests;

        TraceContainer(List<String> events) {
            this.events = Objects.requireNonNull(
                events, "events");
        }

        <T> void register(
                Class<T> type,
                Lifetime lifetime,
                Factory<T> factory) {
            ensureOpen();
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(lifetime, "lifetime");
            Objects.requireNonNull(factory, "factory");

            if (bindings.containsKey(type)) {
                String message =
                    "DUPLICATE_BINDING: " + type.getSimpleName();
                events.add("ERROR " + message);
                throw new DiFailure(
                    "DUPLICATE_BINDING", message, null);
            }

            bindings.put(type, new Registration<>(
                lifetime, factory));
            events.add("REGISTER " + type.getSimpleName()
                + " scope=" + lifetime);
        }

        <T> T resolve(Class<T> type) {
            ensureOpen();
            return resolveInside(
                type, new ResolutionState(this, null));
        }

        RequestScope openRequest(String requestId) {
            ensureOpen();
            if (requestId == null || requestId.isBlank()) {
                throw new IllegalArgumentException(
                    "requestId must not be blank");
            }

            activeRequests++;
            events.add("BEGIN " + requestId);
            return new RequestScope(this, requestId);
        }

        private <T> T resolveInside(
                Class<T> type, ResolutionState state) {
            ensureOpen();
            Objects.requireNonNull(type, "type");

            Registration<?> binding = bindings.get(type);
            events.add("LOOKUP " + pathFor(state, type)
                + " -> " + (binding == null
                    ? "ABSENT" : binding.lifetime));

            if (binding == null) {
                throw failure(
                    "MISSING_BINDING", type, state,
                    "No factory registered", null);
            }

            // Phải có request scope trước khi cấp request object.
            if (binding.lifetime == Lifetime.REQUEST
                    && state.request == null) {
                throw failure(
                    "MISSING_REQUEST_SCOPE", type, state,
                    "Request-scoped dependency outside request",
                    null);
            }

            // Một singleton được xây không được bắt giữ
            // dependency chỉ hợp lệ trong một request.
            if (binding.lifetime == Lifetime.REQUEST
                    && state.parentLifetimes.contains(
                        Lifetime.APPLICATION)) {
                throw failure(
                    "CAPTIVE_REQUEST", type, state,
                    "Application object captures request object",
                    null);
            }

            if (state.path.contains(type)) {
                throw failure(
                    "CIRCULAR_DEPENDENCY", type, state,
                    "Constructor path repeats a type", null);
            }

            Map<Class<?>, Object> cache = switch (
                    binding.lifetime) {
                case APPLICATION -> applicationCache;
                case REQUEST -> state.request.instances;
                case TRANSIENT -> null;
            };

            if (cache != null && cache.containsKey(type)) {
                events.add("REUSE " + type.getSimpleName()
                    + " scope=" + binding.lifetime);
                return type.cast(cache.get(type));
            }

            state.path.addLast(type);
            state.parentLifetimes.addLast(binding.lifetime);

            try {
                Object instance =
                    binding.factory.create(new Lookup(state));

                if (instance == null || !type.isInstance(instance)) {
                    throw failure(
                        "INVALID_FACTORY_RESULT", type, state,
                        "Factory returned null or wrong type",
                        null);
                }

                if (cache != null) {
                    cache.put(type, instance);
                }

                // Chỉ owner của APPLICATION/REQUEST quản lý
                // Managed instance. TRANSIENT phải có contract riêng.
                if (instance instanceof Managed managed) {
                    if (binding.lifetime == Lifetime.APPLICATION) {
                        applicationOwned.push(managed);
                    } else if (binding.lifetime == Lifetime.REQUEST) {
                        state.request.owned.push(managed);
                    }
                }

                events.add("CREATE " + type.getSimpleName()
                    + " scope=" + binding.lifetime);
                return type.cast(instance);

            } catch (DiFailure known) {
                throw known;
            } catch (RuntimeException cause) {
                throw failure(
                    "FACTORY_FAILED", type, state,
                    "Factory or constructor failed: "
                        + cause.getClass().getSimpleName(),
                    cause);
            } finally {
                state.path.removeLast();
                state.parentLifetimes.removeLast();
            }
        }

        private String pathFor(
                ResolutionState state, Class<?> requested) {
            StringBuilder path = new StringBuilder();

            for (Class<?> type : state.path) {
                if (path.length() > 0) {
                    path.append(" -> ");
                }
                path.append(type.getSimpleName());
            }

            if (state.path.isEmpty()
                    || state.path.peekLast() != requested) {
                if (path.length() > 0) {
                    path.append(" -> ");
                }
                path.append(requested.getSimpleName());
            }

            return path.toString();
        }

        private DiFailure failure(
                String code,
                Class<?> requested,
                ResolutionState state,
                String detail,
                Throwable cause) {
            String message = code
                + " path=" + pathFor(state, requested)
                + " detail=" + detail;
            events.add("ERROR " + message);
            return new DiFailure(code, message, cause);
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException(
                    "Application container is closed");
            }
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            if (activeRequests != 0) {
                throw new IllegalStateException(
                    "Close request scopes before application: "
                        + activeRequests);
            }

            closed = true;
            closeAll(applicationOwned);
            events.add("END APPLICATION");
        }

        private static void closeAll(Deque<Managed> owned) {
            RuntimeException primary = null;

            while (!owned.isEmpty()) {
                Managed resource = owned.pop();

                try {
                    resource.close();
                } catch (RuntimeException failure) {
                    if (primary == null) {
                        primary = failure;
                    } else if (primary != failure) {
                        primary.addSuppressed(failure);
                    }
                }
            }

            if (primary != null) {
                throw primary;
            }
        }
    }

    static final class RequestScope implements Managed {
        private final TraceContainer container;
        private final String id;
        private final Map<Class<?>, Object> instances =
            new HashMap<>();
        private final Deque<Managed> owned =
            new ArrayDeque<>();
        private boolean closed;

        RequestScope(TraceContainer container, String id) {
            this.container = container;
            this.id = id;
        }

        <T> T resolve(Class<T> type) {
            if (closed) {
                throw new IllegalStateException(
                    "Request scope is closed");
            }
            return container.resolveInside(
                type, new ResolutionState(container, this));
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;

            try {
                TraceContainer.closeAll(owned);
            } finally {
                container.activeRequests--;
                container.events.add("END " + id);
            }
        }
    }

    record Order(String orderId, String sku, int quantity) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || sku == null || sku.isBlank()
                    || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order");
            }
        }
    }

    record Receipt(
        String requestId, String orderId, long totalVnd) {}

    record RequestContext(String requestId) {
        RequestContext {
            if (requestId == null || requestId.isBlank()) {
                throw new IllegalArgumentException(
                    "Missing requestId");
            }
        }
    }

    interface Catalog {
        long unitPrice(String sku);
    }

    static final class InMemoryCatalog implements Catalog {
        private final Map<String, Long> prices;

        InMemoryCatalog(Map<String, Long> prices) {
            this.prices = Map.copyOf(prices);
        }

        @Override
        public long unitPrice(String sku) {
            Long price = prices.get(sku);
            if (price == null) {
                throw new IllegalArgumentException(
                    "Unknown SKU: " + sku);
            }
            return price;
        }
    }

    interface PricePolicy {
        long total(long unitPriceVnd, int quantity);
    }

    static final class RegularPricePolicy implements PricePolicy {
        @Override
        public long total(long price, int quantity) {
            return Math.multiplyExact(price, quantity);
        }
    }

    static final class AuditClient implements Managed {
        private final List<String> events;
        private boolean closed;

        AuditClient(List<String> events) {
            this.events = events;
        }

        void ensureOpen() {
            if (closed) {
                throw new IllegalStateException(
                    "AuditClient already closed");
            }
        }

        void append(String entry) {
            ensureOpen();
            events.add("AUDIT " + entry);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                events.add("CLOSE AuditClient");
            }
        }
    }

    static final class RequestLedger implements Managed {
        private final RequestContext context;
        private final AuditClient audit;
        private final List<String> events;
        private boolean closed;

        RequestLedger(
                RequestContext context,
                AuditClient audit,
                List<String> events) {
            this.context = Objects.requireNonNull(context);
            this.audit = Objects.requireNonNull(audit);
            this.events = Objects.requireNonNull(events);
        }

        void record(String orderId, long totalVnd) {
            if (closed) {
                throw new IllegalStateException(
                    "RequestLedger already closed");
            }
            audit.append(context.requestId()
                + ":" + orderId + ":" + totalVnd);
        }

        @Override
        public void close() {
            if (!closed) {
                // Dependency cấp ứng dụng còn sống khi scope đóng.
                audit.ensureOpen();
                closed = true;
                events.add(
                    "CLOSE RequestLedger " + context.requestId());
            }
        }
    }

    static final class CheckoutService {
        private final Catalog catalog;
        private final PricePolicy pricing;

        CheckoutService(Catalog catalog, PricePolicy pricing) {
            this.catalog = Objects.requireNonNull(catalog);
            this.pricing = Objects.requireNonNull(pricing);
        }

        long total(Order order) {
            return pricing.total(
                catalog.unitPrice(order.sku()),
                order.quantity());
        }
    }

    static final class CheckoutHandler {
        private final CheckoutService checkout;
        private final RequestContext context;
        private final RequestLedger ledger;

        CheckoutHandler(
                CheckoutService checkout,
                RequestContext context,
                RequestLedger ledger) {
            this.checkout = Objects.requireNonNull(checkout);
            this.context = Objects.requireNonNull(context);
            this.ledger = Objects.requireNonNull(ledger);
        }

        Receipt handle(Order order) {
            Objects.requireNonNull(order);
            long total = checkout.total(order);
            ledger.record(order.orderId(), total);
            return new Receipt(
                context.requestId(), order.orderId(), total);
        }
    }

    // Composition root: đăng ký đúng contract và scope.
    static TraceContainer configured(List<String> events) {
        TraceContainer app = new TraceContainer(events);

        app.register(
            Catalog.class, Lifetime.APPLICATION,
            r -> new InMemoryCatalog(
                Map.of("BOOK", 60_000L)));

        app.register(
            PricePolicy.class, Lifetime.APPLICATION,
            r -> new RegularPricePolicy());

        app.register(
            AuditClient.class, Lifetime.APPLICATION,
            r -> new AuditClient(events));

        app.register(
            CheckoutService.class, Lifetime.APPLICATION,
            r -> new CheckoutService(
                r.get(Catalog.class),
                r.get(PricePolicy.class)));

        app.register(
            RequestContext.class, Lifetime.REQUEST,
            r -> new RequestContext(r.requestId()));

        app.register(
            RequestLedger.class, Lifetime.REQUEST,
            r -> new RequestLedger(
                r.get(RequestContext.class),
                r.get(AuditClient.class),
                events));

        app.register(
            CheckoutHandler.class, Lifetime.REQUEST,
            r -> new CheckoutHandler(
                r.get(CheckoutService.class),
                r.get(RequestContext.class),
                r.get(RequestLedger.class)));

        return app;
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        try (TraceContainer app = configured(events)) {
            try (RequestScope request =
                     app.openRequest("REQ-1")) {
                Receipt receipt = request.resolve(
                    CheckoutHandler.class).handle(
                    new Order("ORDER-1", "BOOK", 2));

                System.out.println(
                    "REQ-1 total=" + receipt.totalVnd());
            }

            try (RequestScope request =
                     app.openRequest("REQ-2")) {
                Receipt receipt = request.resolve(
                    CheckoutHandler.class).handle(
                    new Order("ORDER-2", "BOOK", 1));

                System.out.println(
                    "REQ-2 total=" + receipt.totalVnd());
            }
        }

        // In các mốc chính; log LOOKUP vẫn có trong events.
        for (String event : events) {
            if (event.startsWith("CREATE ")
                    || event.startsWith("REUSE ")
                    || event.startsWith("CLOSE ")) {
                System.out.println(event);
            }
        }
    }
}
```

Compile and run:

```bash
javac DiDiagnosticsDemo.java
java DiDiagnosticsDemo
```

Expected output (events in execution order):

```text
REQ-1 total=120000
REQ-2 total=60000
CREATE Catalog scope=APPLICATION
CREATE PricePolicy scope=APPLICATION
CREATE CheckoutService scope=APPLICATION
CREATE RequestContext scope=REQUEST
REUSE RequestContext scope=REQUEST
CREATE AuditClient scope=APPLICATION
CREATE RequestLedger scope=REQUEST
CREATE CheckoutHandler scope=REQUEST
CLOSE RequestLedger REQ-1
REUSE CheckoutService scope=APPLICATION
CREATE RequestContext scope=REQUEST
REUSE RequestContext scope=REQUEST
REUSE AuditClient scope=APPLICATION
CREATE RequestLedger scope=REQUEST
CREATE CheckoutHandler scope=REQUEST
CLOSE RequestLedger REQ-2
CLOSE AuditClient
```

`LOOKUP` trails are also stored in `events` but omitted from stdout to avoid excessive length. For deep diagnostics, change the print filter at the end of `main` to `events.forEach(System.out::println)` to see registrations and dependency paths as well.

### 6.2. Reading the Log from the First Request

Part of the `LOOKUP` trace for the first request looks like:

```text
LOOKUP CheckoutHandler -> REQUEST
LOOKUP CheckoutHandler -> CheckoutService -> APPLICATION
LOOKUP CheckoutHandler -> CheckoutService -> Catalog -> APPLICATION
LOOKUP CheckoutHandler -> CheckoutService -> PricePolicy -> APPLICATION
LOOKUP CheckoutHandler -> RequestContext -> REQUEST
LOOKUP CheckoutHandler -> RequestLedger -> REQUEST
LOOKUP CheckoutHandler -> RequestLedger -> RequestContext -> REQUEST
LOOKUP CheckoutHandler -> RequestLedger -> AuditClient -> APPLICATION
```

How to read it:

1. `CheckoutHandler` is requested from `RequestScope`.
2. The handler's registration requests `CheckoutService`, `RequestContext`, and `RequestLedger`.
3. `CheckoutService` needs `Catalog` and `PricePolicy`. All three are built at application scope.
4. `RequestContext` is built in request scope; when `RequestLedger` requests it again, the resolver reuses the cached instance.
5. `RequestLedger` uses an application-wide `AuditClient`. It records audit entries yet **does not close the client**.
6. When the request ends, only `RequestLedger` closes. `AuditClient` remains alive for subsequent requests.
7. Once all requests have closed, the application owner closes `AuditClient`.

A **binding key** does not necessarily match the concrete class: the trace prints `Catalog`, while the real object is `InMemoryCatalog` because the factory returns that implementation. Production diagnostics should log both key and implementation when tracing is needed.

### 6.3. Important Limitations

This resolver uses no reflection, has no qualifiers, and supports only **one registration per `Class<?>`**. `APPLICATION`/`REQUEST` use caching; `TRANSIENT` creates a new instance per resolve. However, the program **does not automatically dispose of transient `Managed` instances**: if you want disposable transients, you must add a dedicated ownership contract and tests.

The example runs **sequentially, single-threaded**. `ArrayList`, `HashMap`, and `boolean` flags are not thread-safe scope management mechanisms under concurrent requests. Real containers need synchronization, request-context propagation, shutdown coordination, and control over asynchronous tasks.

The scope checks in `resolveInside` illustrate **one deliberate diagnostic rule**, not a guarantee that every container automatically detects captive dependencies. Some containers have proxies/providers and validation with different semantics. Do not use this minimal resolver as a production dependency framework.

## 7. Deliberately Triggering DI Errors and Verifying Paths

A good diagnostic process must reproduce errors deterministically. We will write a second program registering intentionally broken graphs and asserting the **error codes** and **paths** reported by the resolver.

Test cases:

| Code in Demo | Intentional Fault | Key Signal |
|---|---|---|
| `MISSING_BINDING` | Factory requests unregistered type | Path points to missing type |
| `DUPLICATE_BINDING` | Registering same key twice | Fails immediately on register, no silent overwrite |
| `CIRCULAR_DEPENDENCY` | A → B → A | Path shows constructor cycle |
| `MISSING_REQUEST_SCOPE` | Resolve request dependency at app root | No valid request boundary |
| `CAPTIVE_REQUEST` | App-scoped factory retains request dependency | Lifetime mismatch between parent and child |
| `FACTORY_FAILED` | Factory/constructor throws exception | Identifies type being constructed and preserves cause |
| **Lifecycle assertion** | Request closes before app | Resources owned and ordered right |

### 7.1. Complete Source Code: `DiDiagnosticsCheck.java`

Save in the same directory as `DiDiagnosticsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class DiDiagnosticsCheck {

    static final class UnknownDependency {}

    static final class RequiresUnknown {
        RequiresUnknown(UnknownDependency dependency) {}
    }

    static final class CycleA {
        CycleA(CycleB dependency) {}
    }

    static final class CycleB {
        CycleB(CycleA dependency) {}
    }

    static final class CaptiveSingleton {
        CaptiveSingleton(
                DiDiagnosticsDemo.RequestLedger ledger) {}
    }

    static final class ExplodingFactoryTarget {}

    private static void expectFailure(
            Runnable operation, String code, String pathPart) {
        try {
            operation.run();
        } catch (DiDiagnosticsDemo.DiFailure failure) {
            if (!code.equals(failure.code())
                    || !failure.getMessage().contains(pathPart)) {
                throw new AssertionError(
                    "Expected " + code + " and " + pathPart,
                    failure);
            }
            return;
        }
        throw new AssertionError("Expected error " + code);
    }

    public static void main(String[] args) {
        // 1. Đường thành công: app instance dùng chung,
        // request resource không dùng chung giữa hai scope.
        List<String> normalEvents = new ArrayList<>();
        DiDiagnosticsDemo.CheckoutService sharedService;
        DiDiagnosticsDemo.RequestLedger firstLedger;

        try (var app = DiDiagnosticsDemo.configured(normalEvents)) {
            try (var first = app.openRequest("REQ-A")) {
                var firstHandler = first.resolve(
                    DiDiagnosticsDemo.CheckoutHandler.class);
                var again = first.resolve(
                    DiDiagnosticsDemo.CheckoutHandler.class);

                if (firstHandler != again) {
                    throw new AssertionError(
                        "Request handler was not cached");
                }

                sharedService = first.resolve(
                    DiDiagnosticsDemo.CheckoutService.class);
                firstLedger = first.resolve(
                    DiDiagnosticsDemo.RequestLedger.class);

                var receipt = firstHandler.handle(
                    new DiDiagnosticsDemo.Order(
                        "ORDER-A", "BOOK", 2));

                if (receipt.totalVnd() != 120_000L) {
                    throw new AssertionError("Wrong first total");
                }
            }

            try (var second = app.openRequest("REQ-B")) {
                var secondService = second.resolve(
                    DiDiagnosticsDemo.CheckoutService.class);
                var secondLedger = second.resolve(
                    DiDiagnosticsDemo.RequestLedger.class);

                if (secondService != sharedService
                        || secondLedger == firstLedger) {
                    throw new AssertionError(
                        "Wrong lifetime sharing");
                }

                second.resolve(
                    DiDiagnosticsDemo.CheckoutHandler.class)
                    .handle(new DiDiagnosticsDemo.Order(
                        "ORDER-B", "BOOK", 1));
            }
        }

        int requestClose = normalEvents.indexOf(
            "CLOSE RequestLedger REQ-B");
        int appClose = normalEvents.indexOf(
            "CLOSE AuditClient");

        if (requestClose < 0 || appClose <= requestClose) {
            throw new AssertionError(
                "Application resource closed too early");
        }

        // 2. Thiếu binding: kiểm tra đường phụ thuộc.
        try (var app = new DiDiagnosticsDemo.TraceContainer(
                new ArrayList<>())) {
            app.register(
                RequiresUnknown.class,
                DiDiagnosticsDemo.Lifetime.APPLICATION,
                r -> new RequiresUnknown(
                    r.get(UnknownDependency.class)));

            expectFailure(
                () -> app.resolve(RequiresUnknown.class),
                "MISSING_BINDING",
                "RequiresUnknown -> UnknownDependency");
        }

        // 3. Hai constructor phụ thuộc vòng.
        try (var app = new DiDiagnosticsDemo.TraceContainer(
                new ArrayList<>())) {
            app.register(
                CycleA.class,
                DiDiagnosticsDemo.Lifetime.APPLICATION,
                r -> new CycleA(r.get(CycleB.class)));

            app.register(
                CycleB.class,
                DiDiagnosticsDemo.Lifetime.APPLICATION,
                r -> new CycleB(r.get(CycleA.class)));

            expectFailure(
                () -> app.resolve(CycleA.class),
                "CIRCULAR_DEPENDENCY",
                "CycleA -> CycleB -> CycleA");
        }

        // 4. Request dependency không được resolve ở app root.
        try (var app = DiDiagnosticsDemo.configured(
                new ArrayList<>())) {
            expectFailure(
                () -> app.resolve(
                    DiDiagnosticsDemo.RequestLedger.class),
                "MISSING_REQUEST_SCOPE", "RequestLedger");
        }

        // 5. Application singleton không bắt giữ request ledger.
        try (var app = DiDiagnosticsDemo.configured(
                new ArrayList<>())) {
            app.register(
                CaptiveSingleton.class,
                DiDiagnosticsDemo.Lifetime.APPLICATION,
                r -> new CaptiveSingleton(
                    r.get(DiDiagnosticsDemo.RequestLedger.class)));

            try (var request = app.openRequest("REQ-CAP")) {
                expectFailure(
                    () -> request.resolve(CaptiveSingleton.class),
                    "CAPTIVE_REQUEST",
                    "CaptiveSingleton -> RequestLedger");
            }
        }

        // 6. Đăng ký trùng key phải bị từ chối.
        try (var app = DiDiagnosticsDemo.configured(
                new ArrayList<>())) {
            expectFailure(
                () -> app.register(
                    DiDiagnosticsDemo.Catalog.class,
                    DiDiagnosticsDemo.Lifetime.APPLICATION,
                    r -> new DiDiagnosticsDemo.InMemoryCatalog(
                        Map.of("BOOK", 1L))),
                "DUPLICATE_BINDING", "Catalog");
        }

        // 7. Factory lỗi: giữ path và mã lỗi.
        try (var app = new DiDiagnosticsDemo.TraceContainer(
                new ArrayList<>())) {
            app.register(
                ExplodingFactoryTarget.class,
                DiDiagnosticsDemo.Lifetime.APPLICATION,
                r -> {
                    throw new IllegalArgumentException(
                        "bad configuration");
                });

            expectFailure(
                () -> app.resolve(ExplodingFactoryTarget.class),
                "FACTORY_FAILED", "ExplodingFactoryTarget");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac DiDiagnosticsDemo.java DiDiagnosticsCheck.java
java DiDiagnosticsCheck
```

Expected output:

```text
PASS
```

This test uses **plain Java**, with no external DI container, mocking framework, or network connections. Errors are triggered deterministically; if error codes or paths differ from expectations, the test fails rather than masking diagnostic info.

### 7.2. Reading Three Typical Errors

**Missing registration:**

```text
MISSING_BINDING path=RequiresUnknown -> UnknownDependency
detail=No factory registered
```

Do not fix by letting `RequiresUnknown` call `new UnknownDependency()` itself. That pushes composition decisions into the consumer. Register an appropriate factory/implementation at the root and test the resolution path.

**Constructor cycle:**

```text
CIRCULAR_DEPENDENCY path=CycleA -> CycleB -> CycleA
detail=Constructor path repeats a type
```

The repeating path shows A and B need each other **before a complete instance exists**. Identify responsibility boundaries to separate; avoid adding proxies or laziness merely to silence the message when the design cycle remains illogical.

**Captive request dependency:**

```text
CAPTIVE_REQUEST path=CaptiveSingleton -> RequestLedger
detail=Application object captures request object
```

If an application-scoped instance directly retains a `RequestLedger` created in a request, it can retain request state past request completion. Solutions typically involve changing the consumer's lifetime, passing data via method parameters, or injecting a factory/provider contracted to open dependencies within a valid scope. Do not fix by turning `RequestLedger` into a singleton if it holds transactions or request data.

## 8. Reading Cache Hits and Identity by Scope

A call to `resolve(X)` does not always invoke a constructor. Distinguish:

| Lifetime | In the Demo | What to Verify |
|---|---|---|
| `APPLICATION` | One instance per key in `TraceContainer` | Do two requests on the same root reuse the exact same instance? |
| `REQUEST` | One instance per key inside one `RequestScope` | Same instance within a request, different instances across requests? |
| `TRANSIENT` | Factory runs on every resolve, uncached | Is it actually re-resolved, or did a singleton retain the provided instance? |

Example trace:

```text
CREATE CheckoutService scope=APPLICATION
REUSE CheckoutService scope=APPLICATION

CREATE RequestLedger scope=REQUEST
CLOSE RequestLedger REQ-1
CREATE RequestLedger scope=REQUEST
CLOSE RequestLedger REQ-2
```

If within a single request `RequestLedger` is unexpectedly created twice, check whether **two separate request scopes** are being opened along the same execution path. If two distinct requests share the same `RequestLedger`, check whether some object retains the instance outside the scope.

Do not deduce scope solely from an annotation name. A container can have multiple contexts or nested scopes. Singleton usually means **one instance within a container/registration scope**, not unique across the entire JVM.

**Transient does not mean every method call gets a new object.** If a singleton `ReportService` receives a transient directly in its constructor, it may retain that object for the service's entire life. When every operation needs a fresh instance, inject a factory/provider and invoke it at the appropriate boundary.

## 9. Tracing Lifecycle and Resource-Closing Authority

After the graph wires cleanly, DI diagnostics are not finished. Resources can still close out of order, fail to close, or be closed by a consumer that does not own them.

In the demo:

```text
RequestScope REQ-1
   └── RequestLedger  ──uses──► AuditClient
          closes at                    │
          request end                  │
                                       ▼
                           Application owner
                           closes at app shutdown
```

Exact ordering:

```text
Create AuditClient APPLICATION
  → Create RequestLedger REQUEST
  → Process request
  → Close RequestLedger
  → Other requests can still use AuditClient
  → Close AuditClient when app shuts down
```

If `RequestLedger.close()` still needs `AuditClient` alive to flush, closing the client before the ledger will fail. In real systems, stop accepting new work, await in-flight work completion or cancel per policy, close per-scope resources, and only then close underlying pools/clients.

### Distinguishing Three Lifecycle Incidents

| Incident | Signs | What to Check |
|---|---|---|
| **Premature close** | "client already closed" during active request | Did a consumer close the resource instead of the owner? Did shutdown drain first? |
| **Missing close** | Growing connections/threads/file descriptors across requests | Does request scope call `close()` in `finally`/`try-with-resources`? |
| **Duplicate close** | Errors when multiple components shut down together | Are there multiple owners for one instance? Is the `close()` contract idempotent? |

`try-with-resources` helps by closing resources upon leaving a scope even when methods throw. However, **never assume every resource may be closed by whichever code uses it**. If a caller only borrows from a pool, the caller should not call `pool.close()` after a single request.

When startup fails midway, the composition root must clean up already-created resources that were not handed off; factories must clean up partial allocations **before throwing/returning failure**. If cleanup throws an exception, preserve the primary failure and attach cleanup errors as suppressed exceptions per Java's contract, rather than losing the original cause.

## 10. Do Not Confuse Constructor Failures with Infrastructure Readiness Failures

A dependency can be DI-valid yet unready to perform I/O:

```text
Registration OK
     │
     ▼
Object graph OK
     │
     ▼
Constructor completes
     │
     ▼
Readiness probe? ── dependency unready
     │
     ▼
Do not accept work yet / degraded mode per policy
```

For example, `DataSource` is injected into the repository yet the database is unreachable. There is no missing binding or cycle; the failure is in readiness/transport. Changing `@Qualifier` will not cure a database outage.

A diagnostic workflow should ask:

- **Did the error occur before the constructor returned or when the use case called the dependency?**
- **Does the constructor perform network I/O or expensive data loading?** If so, is it mixing object creation and readiness?
- **Was local configuration validated?** URL, mode, credential presence, key/qualifier.
- **Does readiness check the exact dependencies mandatory to accept work?**
- **Are permanent misconfigurations distinguished from transient dependency unavailability/timeouts?**
- **Once probes succeed, does request-handling code still handle subsequent outages gracefully?**

**Constructor injection aids testing with fakes**: use a fake `DataSource` or `RateGateway` to separate wiring errors from network errors. With DI containers, eager bean initialization and readiness checks can run in different phases; read the specific framework's contract.

## 11. Tracing Real Containers: Translating Concepts into Actions

Production DI containers may build graphs via runtime reflection, ahead-of-time code generation, factory methods, or a hybrid. API names differ, yet the diagnostic chain stays identical.

| Question | In Plain Java | In a DI Container |
|---|---|---|
| Who requested the dependency? | Search `new`/`factory.create` or `resolve` calls in root | Check entry point, bean creation/resolve request, stack trace |
| Where is the binding? | `register(...)` block or implementation selection statement | Configuration, qualifier, profile, module registration |
| What is the next node in the graph? | Read constructor/factory and parameters | Dependency graph, injection metadata, error path |
| Why is the instance reused? | Application/request cache maps | Scope rules and current active context |
| Why did failure appear only on first call? | Lazy factory or startup skipped that branch | Lazy bean/provider/request-specific resolution |
| Who closes the bean/resource? | Composition root, `try-with-resources` | Container lifecycle, context shutdown, custom owner |
| Does init failure clean up? | `try`/`finally` code in root | Framework startup-failure contract, tests |

Some containers validate graphs at build or startup time, yet you cannot infer **every dependency branch has been checked**. Dynamic bindings per tenant, profile, plugin, or request can still fail at runtime. Code generation/AOT can catch some issues early yet does not prove networks, credentials, or external resources are always ready.

### Watch Out for Service Locator

When a business service calls:

```java
// Anti-pattern pseudocode.
PaymentGateway gateway =
    globalContainer.resolve(PaymentGateway.class);
```

real dependencies are hidden from the constructor. Diagnosing requires hunting for lookups inside methods, which can vary across runtime branches. It is better to inject `PaymentGateway` or a narrowly contracted `PaymentGatewaySelector` from the composition root.

Calling container APIs **inside the composition root** to fetch a dependency and pass it to a service does not mean the business service uses Service Locator. The deciding boundary is **where the lookup occurs** and **whether the consumer exposes its required collaborators**.

## 12. Difference Between Registration Bugs and Business Orchestration Bugs

A service can receive complete dependencies and still execute the wrong strategy order:

```java
List<RateStrategy> ordered = List.of(
    new StandardRate(),  // catch-all at the front
    new ExpressRate()
);
```

If `StandardRate.supports(...)` always returns `true`, `ExpressRate` is never tried. The DI graph is **100% valid in types and scopes**, yet business selection is wrong.

Therefore, after confirming the graph is right, you must still check:

1. **Is collection injection ordering** a business rule?
2. **Does the decorator chain** layer logging, retries, validation, or transactions in the right outer/inner order?
3. **Do defaults/qualifiers** pick the right strategy for each environment?
4. **Do fake tests** prove the selected implementation and call counts?
5. **Do side effects** occur once or get retried/duplicated?

Wrong output does not necessarily originate from DI. The resolver only guarantees supplying a graph matching registrations; it does not prove pricing formulas, pipeline ordering, or retry semantics are correct.

## 13. Runtime Incident Troubleshooting Runbook

When receiving a dependency-related incident, follow this runbook:

1. **Pinpoint timing:** startup, first request, request under load, or shutdown? Record app version and relevant config.

2. **Identify target:** the first type/service requested to be created or used, plus request/job ID if available.

3. **Extract dependency path:** read exception cause chains and traces; identify the **first actually failing node**, not just the outermost one.

4. **Check registration:** type, qualifier, profile, module, key, and actual factory. If multiple bindings exist, check selection rules; if missing, determine why registration was not loaded.

5. **Inspect graph:** missing constructor arguments, dependency cycles, null/failing factories, or version/classpath mismatches.

6. **Inspect scope:** is the current request valid; are instances reused properly; does a singleton retain request state?

7. **Inspect lifecycle:** do requests/transactions close under the right owner; are shared clients closed prematurely or left unclosed; are tasks undrained on shutdown?

8. **Check readiness and I/O:** if the graph is right, verify clients/transport/credentials/deadlines rather than tweaking bindings "to try your luck."

9. **Reproduce under control:** write a composition test or fake yielding the expected error code/path or identity. Minimize reliance on real infrastructure for unit tests.

10. **Fix at the right boundary, add regression tests:** update root registration, fix scope, or refactor dependency cycles; capture before/after traces and confirm the failure path is handled.

Example report template for an incident:

```text
Incident: CheckoutHandler fails to start in prod profile
Resolution target: CheckoutHandler
First failing node: AuditClient
Dependency path: CheckoutHandler -> RequestLedger -> AuditClient
Finding: prod profile does not register AuditClient
Scope: REQUEST -> APPLICATION valid
Action: register right AuditClient in composition root
Validation: composition test for prod profile + startup readiness
Ownership: app root remains responsible for closing AuditClient
```

You do not need to print full requests or secrets to prove a broken dependency path.

## 14. Structured Observability and Logging Limits

In large applications, traces must suffice for investigation without flooding logs:

| Event Attribute | Illustrative Value |
|---|---|
| `phase` | `lookup`, `select`, `create`, `reuse`, `dispose` |
| `key` | `AuditClient` |
| `implementation` | `RemoteAuditClient` |
| `scope` | `application`, `request` |
| `path` | `Handler/RequestLedger/AuditClient` |
| `correlationId` | `REQ-1` |
| `outcome` | `ok`, `missing_binding`, `scope_error` |
| `durationMs` | Recorded only when actually measured |
| `configVersion` | Secret-free configuration version |

In production, you do not necessarily log **every** successful resolution. You can enable debug by environment, sample events, aggregate create/reuse/dispose metrics, and capture error paths on failure. If a singleton is used millions of times, logging every cache hit can become substantial overhead.

**Instance identity** helps spot improper sharing, yet do not rely on `hashCode()` as a global identifier: objects can override hash codes, collide, and lack stability across processes. For accurate tracing, generate owner/scope-scoped diagnostic IDs with bounded lifetimes.

Lifecycle observability should track **how many resources remain open**, not merely `close()` call counts. A resource may close while callbacks still run, or `close()` might simply return a connection to a pool. Understand library contracts when choosing metrics.

## 15. Common Diagnostic Mistakes

| Hasty Reaction | Why It Is Wrong | Better Approach |
|---|---|---|
| See missing binding and add `new` inside service | Turns consumer into collaborator creator | Fix registration in composition root |
| See two implementations and randomly delete one | May delete valid choice for another environment | Inspect qualifiers, profiles, and selection rules |
| See cycle and add lazy/providers everywhere | Hides responsibility cycle, shifts failures late | Draw dependency path and break cycle if needed |
| See scope mismatch and turn all into singletons | Leaks request state, transactions, or tenant data | Fix lifetime/parameters/factories at right boundaries |
| See one resolve succeed and conclude all branches are fine | Lazy/dynamic registrations may remain unexercised | Test composition for key configs and entry points |
| Treat timeout as proof of missing binding | Timeout is an execution/transport failure | Check readiness, clients, and runtime dependencies |
| Assert only return values | Misses resource leaks or wrong strategy order | Test interactions, instance identity, and closes |
| Use `System.identityHashCode` as system-wide ID | Not a sustainably unique identifier | Use clear scope/correlation IDs |
| Log full configuration and requests to trace graph | Can leak secrets or sensitive data | Log type/key/path and minimal info |
| Assume DI container always closes all transients | Semantics vary and owner may not exist | Read disposal contracts and test |
| Close application while requests remain open | Consumers may still use clients | Stop/drain requests before disposing root |
| Confuse factory constructor failure with business bug | Fixes wrong layer; masks real bug | Check failure timing and cause chain |

## 16. Practice Exercises

### Exercise 1 — Deep Missing Binding in the Graph

Starting from a **practice copy** of `DiDiagnosticsDemo.configured(...)`, remove the `AuditClient` registration. Resolve `CheckoutHandler` inside a request scope and record the `LOOKUP` trail leading to failure.

**Success criteria:** reports `MISSING_BINDING` with path `CheckoutHandler -> RequestLedger -> AuditClient`; do not modify `RequestLedger` to construct the client itself.

### Exercise 2 — Wrong Scope in a Singleton

Create an application-scoped `ReportService` whose constructor accepts `RequestContext`. Resolve inside a request, observe `CAPTIVE_REQUEST`. Pick one of three fixes and explain: making `ReportService` request-scoped, passing context via methods, or injecting a properly scoped provider.

**Success criteria:** requests A and B do not share an instance containing request state; do not turn `RequestContext` into a singleton just to bypass validation.

### Exercise 3 — Constructor Cycle and Responsibilities

Create `ServiceA(ServiceB)` and `ServiceB(ServiceA)`. Verify the cycle trace, then extract an independent collaborator such as `Notifier` to break the unnecessary cycle.

**Success criteria:** new build path has no repeating types; tests do not simply disable cycle detection.

### Exercise 4 — Swapping a Binding with a Fake

Register a fake `Catalog` returning 123 VND, leaving `CheckoutService` and `CheckoutHandler` untouched. Verify the total for two items is 246 VND.

**Success criteria:** implementation choice lives strictly in registration/composition; use cases never call `GlobalContainer.get(...)`.

### Exercise 5 — Verifying Resources After Shutdown

Use `events` to verify `CLOSE RequestLedger REQ-1` appears before `CLOSE AuditClient`. Try calling `app.close()` while a scope remains open and verify the coordinator rejects it; close the scope and then close the app.

**Success criteria:** never let requests use closed clients; throw informative errors when shutdown order is violated.

### Exercise 6 — Timing of Registration Validation

Add a registration for a service never `resolve`d in `main`, whose factory requests an unregistered dependency. Observe the program can still assemble other graphs. Discuss why **successful registration does not equal full graph validation**.

**Success criteria:** clearly distinguish registry validation, eager graph validation, lazy resolution, and readiness.

### Exercise 7 — Detecting Duplicate Registrations

Add a second binding for `Catalog.class`, verifying `DUPLICATE_BINDING`. Then design a way to select among multiple implementations using a key such as `CatalogMode` or a qualifier instead of silently overwriting.

### Exercise 8 — Writing a Diagnostic Report

Write a short report for a bug where `RequestLedger` is retained inside a singleton, containing fields: target, path, registration, scope, symptom, root cause, fix, and regression test. Do not print full request data in logs.

### Exercise 9 — Distinguishing Infrastructure Incidents from DI Incidents

Have a fake `AuditClient` throw an exception representing network unavailability during `append(...)`. Compare that with **not registering** `AuditClient`. When does each failure surface? Why do the fixes differ?

## 17. Self-Check Questions

1. Why must you start from the resolution target and dependency path rather than reading only the outermost exception?
2. How does a binding key differ from a concrete implementation?
3. When multiple implementations satisfy an interface, where are selection criteria determined?
4. How does a constructor cycle differ from a runtime recursive method-call loop?
5. Why shouldn't a request-scoped dependency be retained directly by a singleton?
6. Do two calls to `resolve` always create two instances?
7. Does successful container startup guarantee all lazy bindings are valid?
8. Does successfully constructing a dependency prove the database is ready?
9. Why must requests close before an application-scoped client?
10. Why can't testing that the right policy/strategy is picked be replaced merely by checking that the graph has compatible types?
11. In plain Java, what corresponds to a DI container's registrations?
12. Which fields belong in a trace to aid diagnostics without leaking data?

**Hints:** (1) path reveals root node; (2) key is requested contract, implementation is object produced by factory; (3) composition/qualifier/profile/factory; (4) one blocks building the graph, the other is runtime call behavior; (5) lifetime and request data get retained past expiry; (6) no, depends on scope/cache; (7) no, lazy/dynamic branches remain; (8) no, readiness is separate; (9) prevents using closed resources; (10) business ordering lies outside type checks; (11) composition root/factory map; (12) type, scope, path, error code, safe correlation ID.

## Key Takeaways

- **Diagnose DI sequentially:** resolution request → registration/selection → dependency path → scope/cache → constructor/factory → lifecycle and ownership.
- **Composition errors differ from execution errors:** missing bindings, constructor cycles, and scope mismatches are not timeouts/database outages.
- **Explicitness aids tracing:** constructor injection and composition roots expose real collaborators; avoid hiding them behind Service Locator.
- **Scope governs instance sharing; ownership governs who closes.** Request resources close when requests end, while shared clients close after consumers stop using them.
- **A good trace records key, path, scope, outcome, and timing**, without copying secrets or entire requests.
- **Plain Java 17 suffices to practice the diagnostic workflow:** a small registry, fake tests, and event lists help observe missing bindings, duplicate bindings, cycles, captive dependencies, reuse, and disposal before adopting real DI container diagnostic tools.
