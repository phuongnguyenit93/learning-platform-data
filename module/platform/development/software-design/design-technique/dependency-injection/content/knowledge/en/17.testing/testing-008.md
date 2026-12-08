# Wiring Tests to Catch Missing Registrations or Wrong Selections

In **Dependency Injection (DI)**, a business class receives its collaborators via its constructor rather than choosing or instantiating them itself. Decisions about **which implementation is registered for which interface**, **how many instances are shared**, and **when resources are closed** move to the **composition root** or DI container. This is a practical expression of **Inversion of Control (IoC)**.

Separating these responsibilities makes unit testing services with fakes straightforward, yet raises another question: **how do we know the application itself wires the right dependencies under the configuration that will actually run?**

For example, `BookingService` requires a `BookingStore` and a `BookingNotifier`. Unit tests pass fakes for both and succeed. In production, however, the composition root might:

- Forget to register `BookingNotifier`;
- Register the qualifier `backup` while the consumer expects `primary`;
- Register `MemoryBookingStore` instead of the infrastructure adapter;
- Create two separate clients when the design requires one shared client;
- Close a client while the service is still using it.

Bugs like these **cannot be ruled out by `BookingService` unit tests alone**. We need a separate testing layer: **wiring tests** (*wiring test* or *composition test*).

This lesson belongs to the **Testing** chapter in the **DEPENDENCY_INJECTION** module. It uses **plain Java**, covering constructor injection, a minimal DI registry, a composition root, testing both valid and broken configurations, and scope/lifecycle rules before moving to a full-featured DI container.

## 1. What Questions Do Wiring Tests Answer?

A wiring test builds the **object graph using the application's actual configuration**, then verifies key invariants:

1. **Completeness:** every required port has an appropriate binding.
2. **Correct selection:** the resolved binding returns the implementation allowed for that profile.
3. **Unambiguity:** missing, duplicate keys, or wrong qualifiers are caught explicitly.
4. **Graph shape:** which instance goes to which consumer, shared or separate as required.
5. **Boundary behavior:** the service invokes the selected dependencies with the expected data and order.
6. **Lifecycle:** resources are created, used, and closed within valid scopes.

Not every test needs to assert all six groups. Choose invariants that genuinely belong to the application's contract. If a system does not require two consumers to share the exact same instance, do not turn `==` into an artificial constraint.

### 1.1. Distinguishing Testing Levels

| Test Type | Subject Verified | Bugs It Can Catch |
| --- | --- | --- |
| **Business unit test** | `BookingService` with directly supplied fakes | Wrong call order, wrong arguments, broken business rules |
| **Wiring/composition test** | Root/registry and graph assembled per profile | Missing bindings, wrong qualifiers, wrong adapter selection, wrong sharing |
| **Contract test** | Each port implementation | Adapter violates the semantic contract of the port |
| **Integration test** | Real adapters and infrastructure such as DB/HTTP | Connection errors, TLS config, transactions, timeouts, permissions |
| **End-to-end test** | Flow from application entry point to external effect | Overall multi-layer integration defects |

For instance, unit tests prove “after saving succeeds, the service sends a notice.” Wiring tests verify “production actually receives the remote repository and remote notifier.” Integration tests verify “the remote repository actually saves into the target system.”

**A passing wiring test does not prove the whole application works in production.** It only provides evidence for the configuration, references, scopes, and interactions that the test explicitly verified.

## 2. Having an Implementation Class Doesn't Mean the Binding Is Right

One interface can have multiple type-compatible Java implementations:

```java
interface BookingStore {
    void save(String bookingId);
}

final class MemoryBookingStore implements BookingStore {
    // Intended for local or tests.
}

final class RemoteBookingStore implements BookingStore {
    // Intended for production.
}
```

*The snippet above illustrates type relationships only; the complete example in Section 4 includes full method bodies.*

The compiler accepts either implementation in a `BookingStore` parameter. Yet **type compatibility does not mean the right infrastructure choice**.

Three distinct concepts should stay separate:

- **Requested type:** `BookingStore`.
- **Registered binding:** `BookingStore / main → provider of a specific adapter`.
- **Actual injected instance:** e.g., `remoteStore#1` holding `remoteClient#1`.

In this lesson's example, registration keys combine **port type and qualifier**:

```text
BookingStore    / main    → RemoteBookingStore
BookingNotifier / primary → RemoteNotifier
AuditTrail      / audit   → RecordingAuditTrail
```

Containers may match bindings by type, qualifier, name, conditions, profile, priority, or other rules. What matters is understanding **the actual resolution rules of your tool**, rather than assuming the right implementation will somehow be picked automatically.

### 2.1. Failures That Share the Symptom “Cannot Build Service”

| Situation | Example | How to Detect |
| --- | --- | --- |
| **Missing registration** | `BookingNotifier / primary` was never bound | Resolution fails at bootstrap |
| **Wrong qualifier** | Bound `backup`, while root requests `primary` | Resolution finds no matching candidate |
| **Duplicate binding** | Two providers register `BookingStore / main` | Reject duplicates or verify explicit precedence rules |
| **Wrong implementation** | `MemoryBookingStore` wired for production profile | Assert final resolved type and observed behavior |
| **Wrong instance/scope** | Two adapters need a shared client yet get separate ones | Reference identity check `==` |
| **Wrong lifecycle** | Root closes client before service call | Exercise behavior before/after close and track `close()` |

**Missing or duplicate bindings** can be caught right when constructing the graph. **Wrong implementations sharing an interface** usually do not trigger type errors: you must assert profile rules or observable behavior.

## 3. Designing a Verifiable Object Graph

We use a booking application with three ports:

- `BookingStore.save(id)` to persist a booking.
- `BookingNotifier.bookingCreated(id)` to send a notice.
- `AuditTrail.record(event)` to log an audit entry.

`BookingService` knows only these three ports. Two profiles are supported:

| Profile | Store | Notifier | Audit | Client |
| --- | --- | --- | --- | --- |
| `LOCAL` | `MemoryBookingStore` | `ConsoleNotifier` | `NoOpAuditTrail` | None |
| `PRODUCTION` | `RemoteBookingStore` | `RemoteNotifier` | `RecordingAuditTrail` | One shared `RemoteClient` |

In this lesson, “remote” is a **simulated trace-recording adapter** with no real network I/O. That keeps tests deterministic in plain Java; real projects must add infrastructure integration tests.

```mermaid
flowchart TD
    P["Profile / configuration"]
    R["Composition root"]
    Registry["Registry: port + qualifier → provider"]
    S["BookingService"]
    Store["BookingStore"]
    Notify["BookingNotifier"]
    Audit["AuditTrail"]
    MR["MemoryBookingStore"]
    RR["RemoteBookingStore"]
    CN["ConsoleNotifier"]
    RN["RemoteNotifier"]
    Client["RemoteClient"]
    AT["RecordingAuditTrail / NoOpAuditTrail"]

    P --> R
    R -->|"registers"| Registry
    Registry -->|"resolves and injects"| S
    S --> Store
    S --> Notify
    S --> Audit
    MR -.-> Store
    RR -.-> Store
    CN -.-> Notify
    RN -.-> Notify
    AT -.-> Audit
    RR --> Client
    RN --> Client
```

This diagram is a **component-level model** and does not by itself prove runtime instance sharing. To prove both production adapters share a single client instance, wiring tests compare references created after bootstrap.

## 4. Plain Java Example: A Testable Registry and Composition Root

Create `WiringVerificationDemo.java`. All types live in one file for ease of study. This minimal registry **does not scan annotations**, **does not auto-select constructors**, and **does not manage scopes**: it simply stores `Supplier`s by key, rejects duplicate registrations, and throws on missing keys. Those intentional constraints keep wiring bugs easy to observe.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public class WiringVerificationDemo {

    enum Profile {
        LOCAL, PRODUCTION
    }

    interface BookingStore {
        void save(String bookingId);
    }

    interface BookingNotifier {
        void bookingCreated(String bookingId);
    }

    interface AuditTrail {
        void record(String event);
    }

    // Consumer uses contracts only; unaware of profiles or registry.
    static final class BookingService {
        private final BookingStore store;
        private final BookingNotifier notifier;
        private final AuditTrail audit;

        BookingService(
                BookingStore store,
                BookingNotifier notifier,
                AuditTrail audit) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        void book(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid booking ID");
            }

            store.save(id);
            audit.record("created:" + id);
            notifier.bookingCreated(id);
        }
    }

    // Local adapters.
    static final class MemoryBookingStore implements BookingStore {
        private final List<String> trace;

        MemoryBookingStore(List<String> trace) {
            this.trace = trace;
        }

        @Override
        public void save(String bookingId) {
            trace.add("memory-save:" + bookingId);
        }
    }

    static final class ConsoleNotifier implements BookingNotifier {
        private final List<String> trace;

        ConsoleNotifier(List<String> trace) {
            this.trace = trace;
        }

        @Override
        public void bookingCreated(String bookingId) {
            trace.add("console-notify:" + bookingId);
        }
    }

    static final class NoOpAuditTrail implements AuditTrail {
        @Override
        public void record(String event) {
            // LOCAL intentionally skips audit recording.
        }
    }

    static final class RecordingAuditTrail implements AuditTrail {
        private final List<String> trace;

        RecordingAuditTrail(List<String> trace) {
            this.trace = trace;
        }

        @Override
        public void record(String event) {
            trace.add("audit:" + event);
        }
    }

    // Simulated remote resource; no real network I/O.
    static final class RemoteClient implements AutoCloseable {
        private final List<String> trace;
        boolean closed;
        int closeCalls;

        RemoteClient(List<String> trace) {
            this.trace = trace;
        }

        void perform(String operation, String id) {
            if (closed) {
                throw new IllegalStateException("Remote client is closed");
            }
            trace.add(operation + ":" + id);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                closeCalls++;
                trace.add("client-close");
            }
        }
    }

    static final class RemoteBookingStore implements BookingStore {
        final RemoteClient client;

        RemoteBookingStore(RemoteClient client) {
            this.client = Objects.requireNonNull(client);
        }

        @Override
        public void save(String bookingId) {
            client.perform("remote-save", bookingId);
        }
    }

    static final class RemoteNotifier implements BookingNotifier {
        final RemoteClient client;

        RemoteNotifier(RemoteClient client) {
            this.client = Objects.requireNonNull(client);
        }

        @Override
        public void bookingCreated(String bookingId) {
            client.perform("remote-notify", bookingId);
        }
    }

    // Key distinguishes port type and qualifier, not just interface name.
    static final class Key {
        final Class<?> port;
        final String qualifier;

        Key(Class<?> port, String qualifier) {
            this.port = Objects.requireNonNull(port);
            this.qualifier = Objects.requireNonNull(qualifier);
        }

        @Override
        public boolean equals(Object other) {
            if (!(other instanceof Key)) {
                return false;
            }
            Key that = (Key) other;
            return port.equals(that.port)
                    && qualifier.equals(that.qualifier);
        }

        @Override
        public int hashCode() {
            return Objects.hash(port, qualifier);
        }
    }

    static final class Registry {
        private final Map<Key, Supplier<?>> bindings = new HashMap<>();

        <T> void bind(
                Class<T> port, String qualifier,
                Supplier<? extends T> supplier) {

            Objects.requireNonNull(supplier, "supplier");
            Key key = new Key(port, qualifier);
            if (bindings.putIfAbsent(key, supplier) != null) {
                throw new IllegalStateException(
                        "Duplicate binding: "
                                + port.getSimpleName() + "/" + qualifier);
            }
        }

        <T> T require(Class<T> port, String qualifier) {
            Supplier<?> supplier = bindings.get(new Key(port, qualifier));
            if (supplier == null) {
                throw new IllegalStateException(
                        "Missing binding: "
                                + port.getSimpleName() + "/" + qualifier);
            }

            Object instance = Objects.requireNonNull(
                    supplier.get(), "Provider returned null");
            return port.cast(instance);
        }
    }

    // Handle owning the graph and closeable resources.
    static final class AppGraph implements AutoCloseable {
        final BookingService service;
        final BookingStore store;
        final BookingNotifier notifier;
        final AuditTrail audit;
        final RemoteClient client; // null in LOCAL
        final List<String> trace;
        private boolean closed;

        AppGraph(
                BookingStore store, BookingNotifier notifier,
                AuditTrail audit, RemoteClient client, List<String> trace) {
            this.store = store;
            this.notifier = notifier;
            this.audit = audit;
            this.client = client;
            this.trace = trace;
            this.service = new BookingService(store, notifier, audit);
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;
            if (client != null) {
                client.close();
            }
        }
    }

    // Accepts a configured registry; resolves all mandatory ports.
    static AppGraph wire(
            Registry registry, RemoteClient client, List<String> trace) {
        BookingStore store = registry.require(
                BookingStore.class, "main");
        BookingNotifier notifier = registry.require(
                BookingNotifier.class, "primary");
        AuditTrail audit = registry.require(
                AuditTrail.class, "audit");

        return new AppGraph(store, notifier, audit, client, trace);
    }

    // COMPOSITION ROOT: intentionally chooses bindings per environment.
    static AppGraph compose(Profile profile) {
        Objects.requireNonNull(profile, "profile");
        List<String> trace = new ArrayList<>();
        Registry registry = new Registry();
        RemoteClient client = null;

        if (profile == Profile.LOCAL) {
            registry.bind(BookingStore.class, "main",
                    () -> new MemoryBookingStore(trace));
            registry.bind(BookingNotifier.class, "primary",
                    () -> new ConsoleNotifier(trace));
            registry.bind(AuditTrail.class, "audit",
                    NoOpAuditTrail::new);
        } else if (profile == Profile.PRODUCTION) {
            client = new RemoteClient(trace);
            RemoteClient shared = client;

            registry.bind(BookingStore.class, "main",
                    () -> new RemoteBookingStore(shared));
            registry.bind(BookingNotifier.class, "primary",
                    () -> new RemoteNotifier(shared));
            registry.bind(AuditTrail.class, "audit",
                    () -> new RecordingAuditTrail(trace));
        } else {
            throw new IllegalArgumentException(
                    "Unsupported profile: " + profile);
        }

        // If resolution/creation fails, do not leak opened resources.
        try {
            return wire(registry, client, trace);
        } catch (RuntimeException | Error failure) {
            if (client != null) {
                client.close();
            }
            throw failure;
        }
    }

    public static void main(String[] args) {
        try (AppGraph local = compose(Profile.LOCAL)) {
            local.service.book("L-1");
            System.out.println("LOCAL: " + local.trace);
        }

        AppGraph production = compose(Profile.PRODUCTION);
        try (AppGraph scope = production) {
            scope.service.book("P-1");
        }
        System.out.println("PRODUCTION: " + production.trace);
    }
}
```

Compile and run with **JDK 11 or later**:

```bash
javac WiringVerificationDemo.java
java WiringVerificationDemo
```

Expected output:

```text
LOCAL: [memory-save:L-1, console-notify:L-1]
PRODUCTION: [remote-save:P-1, audit:created:P-1, remote-notify:P-1, client-close]
```

### 4.1. What Is Explicit in This Example?

- `BookingService` never references `Registry`, `Profile`, `MemoryBookingStore`, or `RemoteClient`.
- `compose` picks bindings and creates one shared `RemoteClient` for both production adapters.
- `wire` demands all three required ports using exact keys; a missing binding is never silently ignored.
- `Registry.bind` rejects duplicate registrations under the same key rather than silently overwriting.
- `AppGraph` holds resources and closes them when its scope ends; the service only uses ports.
- Simulated adapters append to `trace`, enabling verification of adapter selection and interaction ordering without external services.

**Intentional limitation:** `Registry.require` calls `supplier.get()` on every lookup. It does not cache, support annotation-driven scopes, or auto-assemble graphs via reflection. Currently `wire` resolves each binding once; sharing `RemoteClient` comes from the root creating one instance and passing it to both suppliers. A real container has its own scope and lifecycle rules that must be tested.

### 4.2. Production Object Graph After Composition Root Assembly

```mermaid
flowchart TB
    Root["Composition root"]
    App["AppGraph#1"]
    Service["BookingService#1"]
    Store["RemoteBookingStore#1"]
    Notify["RemoteNotifier#1"]
    Audit["RecordingAuditTrail#1"]
    Client["RemoteClient#1"]

    Root -->|"creates and returns"| App
    App -->|"service"| Service
    App -->|"holds to close"| Client
    Service -->|"store"| Store
    Service -->|"notifier"| Notify
    Service -->|"audit"| Audit
    Store -->|"client"| Client
    Notify -->|"client"| Client
```

The `#1` labels illustrate distinct instances, not JVM-assigned IDs. **Checking `==` on actual references** confirms both adapters share the exact same client rather than relying solely on a diagram.

## 5. Complete Wiring Verification Test

Create `WiringVerificationTest.java` in the same directory. The tests will:

1. Assemble the graph for each supported profile and assert the selected adapters.
2. Verify the identity of the shared production client.
3. Exercise behavior to confirm dependency edges are actually invoked.
4. Deliberately build broken registries to prove missing, duplicate, and wrong qualifiers are caught.
5. Deliberately build a **type-valid graph with the wrong adapters** to prove tests catch misselection.
6. Verify resources close once and reject calls afterward.

```java
import java.util.ArrayList;
import java.util.List;

public class WiringVerificationTest {

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectRegistrationError(Runnable action) {
        boolean rejected = false;
        try {
            action.run();
        } catch (IllegalStateException expected) {
            rejected = true;
        }
        check(rejected, "Expected registration/resolve failure");
    }

    static void expectAssertion(Runnable action) {
        boolean detected = false;
        try {
            action.run();
        } catch (AssertionError expected) {
            detected = true;
        }
        check(detected, "Wrong wiring was not detected");
    }

    static void assertProductionGraph(
            WiringVerificationDemo.AppGraph graph) {

        check(graph.store instanceof
                WiringVerificationDemo.RemoteBookingStore,
                "Production must use remote store");
        check(graph.notifier instanceof
                WiringVerificationDemo.RemoteNotifier,
                "Production must use remote notifier");
        check(graph.audit instanceof
                WiringVerificationDemo.RecordingAuditTrail,
                "Production must record audit");
        check(graph.client != null,
                "Production must own a remote client");

        var store = (WiringVerificationDemo.RemoteBookingStore)
                graph.store;
        var notifier = (WiringVerificationDemo.RemoteNotifier)
                graph.notifier;

        check(store.client == graph.client
                        && notifier.client == graph.client,
                "Production adapters must share exactly this client");
    }

    static void testLocalGraph() {
        try (var graph = WiringVerificationDemo.compose(
                WiringVerificationDemo.Profile.LOCAL)) {

            check(graph.store instanceof
                    WiringVerificationDemo.MemoryBookingStore,
                    "LOCAL store is wrong");
            check(graph.notifier instanceof
                    WiringVerificationDemo.ConsoleNotifier,
                    "LOCAL notifier is wrong");
            check(graph.audit instanceof
                    WiringVerificationDemo.NoOpAuditTrail,
                    "LOCAL audit is wrong");
            check(graph.client == null,
                    "LOCAL must not create remote client");

            graph.service.book("L-10");
            check(graph.trace.equals(List.of(
                    "memory-save:L-10",
                    "console-notify:L-10")),
                    "LOCAL behavior is wrong");
        }
    }

    static void testProductionGraphAndLifecycle() {
        var graph = WiringVerificationDemo.compose(
                WiringVerificationDemo.Profile.PRODUCTION);

        try (WiringVerificationDemo.AppGraph scope = graph) {
            assertProductionGraph(scope);
            scope.service.book("P-10");

            check(scope.trace.equals(List.of(
                    "remote-save:P-10",
                    "audit:created:P-10",
                    "remote-notify:P-10")),
                    "Production behavior is wrong");
            check(scope.client.closeCalls == 0,
                    "Client closed while service was still using it");
        }

        check(graph.client.closed && graph.client.closeCalls == 1,
                "Client must be closed once at scope end");

        graph.close(); // Idempotent per AppGraph contract.
        check(graph.client.closeCalls == 1,
                "Repeated graph close must not close client twice");

        check(graph.trace.equals(List.of(
                "remote-save:P-10",
                "audit:created:P-10",
                "remote-notify:P-10",
                "client-close")),
                "Incorrect lifecycle event order");

        expectRegistrationError(
                () -> graph.service.book("P-after-close"));
    }

    static void testMissingBinding() {
        List<String> trace = new ArrayList<>();
        var registry = new WiringVerificationDemo.Registry();

        registry.bind(
                WiringVerificationDemo.BookingStore.class,
                "main",
                () -> new WiringVerificationDemo.MemoryBookingStore(trace));
        registry.bind(
                WiringVerificationDemo.AuditTrail.class,
                "audit",
                WiringVerificationDemo.NoOpAuditTrail::new);

        // BookingNotifier/primary intentionally omitted:
        expectRegistrationError(
                () -> WiringVerificationDemo.wire(
                        registry, null, trace));
    }

    static void testWrongQualifier() {
        List<String> trace = new ArrayList<>();
        var registry = new WiringVerificationDemo.Registry();

        registry.bind(
                WiringVerificationDemo.BookingStore.class,
                "main",
                () -> new WiringVerificationDemo.MemoryBookingStore(trace));
        registry.bind(
                WiringVerificationDemo.BookingNotifier.class,
                "backup",
                () -> new WiringVerificationDemo.ConsoleNotifier(trace));
        registry.bind(
                WiringVerificationDemo.AuditTrail.class,
                "audit",
                WiringVerificationDemo.NoOpAuditTrail::new);

        // Consumer requests primary, while registry only has backup.
        expectRegistrationError(
                () -> WiringVerificationDemo.wire(
                        registry, null, trace));
    }

    static void testDuplicateBinding() {
        List<String> trace = new ArrayList<>();
        var registry = new WiringVerificationDemo.Registry();

        registry.bind(
                WiringVerificationDemo.BookingStore.class,
                "main",
                () -> new WiringVerificationDemo.MemoryBookingStore(trace));

        expectRegistrationError(() -> registry.bind(
                WiringVerificationDemo.BookingStore.class,
                "main",
                () -> new WiringVerificationDemo.MemoryBookingStore(trace)));
    }

    static void testWrongImplementationIsDetected() {
        List<String> trace = new ArrayList<>();
        var registry = new WiringVerificationDemo.Registry();

        // All bindings present and type-valid, but wrong choices for PRODUCTION.
        registry.bind(
                WiringVerificationDemo.BookingStore.class,
                "main",
                () -> new WiringVerificationDemo.MemoryBookingStore(trace));
        registry.bind(
                WiringVerificationDemo.BookingNotifier.class,
                "primary",
                () -> new WiringVerificationDemo.ConsoleNotifier(trace));
        registry.bind(
                WiringVerificationDemo.AuditTrail.class,
                "audit",
                () -> new WiringVerificationDemo.RecordingAuditTrail(trace));

        try (var wrong = WiringVerificationDemo.wire(
                registry, null, trace)) {
            // Resolution and constructor injection both succeed.
            // Only profile-specific assertions catch the misselection.
            expectAssertion(() -> assertProductionGraph(wrong));
        }
    }

    public static void main(String[] args) {
        testLocalGraph();
        testProductionGraphAndLifecycle();
        testMissingBinding();
        testWrongQualifier();
        testDuplicateBinding();
        testWrongImplementationIsDetected();
        System.out.println("PASS: wiring, selection and lifecycle");
    }
}
```

Run:

```bash
javac WiringVerificationDemo.java WiringVerificationTest.java
java WiringVerificationTest
```

Expected output:

```text
PASS: wiring, selection and lifecycle
```

**Note on negative tests:** `testWrongImplementationIsDetected` does not expect the app to work with an in-memory store in production. It intentionally builds the wrong graph and requires `assertProductionGraph` to **throw `AssertionError`**. The test passes when error detection works, not by treating an invalid configuration as valid.

### 5.1. Three Distinct Failure Modes

- **Missing binding:** `Registry.require(BookingNotifier.class, "primary")` throws `IllegalStateException` before returning a graph.
- **Wrong qualifier:** a notifier exists under `backup`, yet `primary` is missing; the outcome is still **no matching binding**.
- **Wrong selection that is type-valid:** every `require` call succeeds and `BookingService` is created. Only checking production profile invariants reveals the graph is unsupported.

Hence, you cannot replace an “intended implementation” check with a trivial `graph.store != null`. That only checks a reference exists, not that the reference is the right adapter.

### 5.2. Testing Identity and Close Order

In `assertProductionGraph`:

```java
check(store.client == graph.client
                && notifier.client == graph.client,
        "Production adapters must share exactly this client");
```

`==` verifies **exact instance identity**; `equals` is insufficient because distinct instances can be value-equal.

Meanwhile, the trace shows:

```text
remote-save:P-10
audit:created:P-10
remote-notify:P-10
client-close
```

`client-close` must occur **after** all business calls in the scope, not right after the repository finishes saving. The test also verifies `closeCalls == 1` on repeated graph closure and that the client refuses new operations once closed.

A real resource might involve threads, pools, or concurrent tasks; those require stronger shutdown contracts. This example tests **sequential** lifecycle rules using a simulated resource.

## 6. “Registration Succeeded” Doesn't Mean “Fully Resolved”

Some DI containers instantiate all beans at startup; others instantiate lazily upon first use. Under lazy creation, a bad binding or missing transitive dependency may **surface only when that path is triggered**.

Distinguish these stages:

| Stage | What Can Be Verified |
| --- | --- |
| **Registration** | Keys and providers exist without duplicate conflicts per registry rules |
| **Resolution / graph construction** | Providers produce instances, required dependencies exist, return types match |
| **Invoking business methods** | Adapters are actually exercised in the intended order and yield expected outcomes |
| **Scope end** | Resources close and are no longer used by consumers |
| **Integration test** | Real adapters connect and behave properly with external systems |

In `WiringVerificationDemo`, `wire` resolves all three dependencies eagerly, exposing missing keys right away. Yet if a supplier is only invoked when the first request arrives, a test that only runs bootstrap might never trigger it and miss the failure.

To increase confidence, **construct each critical graph and trigger representative paths** in tests. When a container supports eager graph validation at bootstrap, enable appropriate checks; for lazy dependencies, ensure tests resolve them in a controlled manner.

### 6.1. Circular Dependencies and Unconstructable Constructors

Beyond missing keys, a composition root/container can hit cycles such as:

```text
ServiceA requires ServiceB in its constructor
ServiceB also requires ServiceA in its constructor
```

If a container tries to instantiate both directly via constructors, no finite initialization order satisfies both. Some frameworks offer provider/lazy/proxy workarounds for specific cases, yet you should not treat hiding a cycle as evidence of good design.

Wiring tests should catch graph-construction errors when the affected configuration is activated rather than waiting for end users to hit them. Also review the responsibilities of both services: cycles often indicate misplaced boundaries.

## 7. Testing Multiple Profiles Without Duplicating Business Logic

In the example, **the two supported profiles** have different selection tables. A profile test should make its profile's expectations explicit:

| Invariant | LOCAL | PRODUCTION |
| --- | --- | --- |
| Store | Memory | Remote |
| Notifier | Console | Remote |
| Audit | No-op | Recording |
| RemoteClient | None | One shared instance |
| Lifecycle | No remote client to close | Close client when scope ends |
| Sample behavior | Memory save → console notify | Remote save → audit → remote notify |

A sensible testing strategy:

1. **Positive test for each supported profile** using that profile's real root.
2. **Negative tests for meaningful rules:** missing bindings, wrong qualifiers, key collisions, invalid configs.
3. **Targeted checks for resource-sharing invariants** when sharing is a design requirement.
4. **Contract/integration tests** for production adapters—never infer from fakes that real adapters work.

With multiple independent configuration axes, combinations explode quickly. Declare the supported variants, reject unsupported combinations, and test high-risk combinations. Testing each supported profile plus intentional negative cases is usually far more effective than trying to exercise every flag combination the product does not commit to.

## 8. Keeping Tests Independent of Live Environments

A useful wiring test must be repeatable without:

- Sending emails to real customers;
- Writing to production databases;
- Depending on live network availability;
- Requiring production secrets or privileges just to catch a binding mistake.

That is why the example uses a simulated `RemoteClient`; the wiring test verifies **that the graph picked the profile's intended simulated adapters** and produced the expected trace. In real projects, you can:

- Point test configurations to stub servers or ephemeral databases;
- Swap external boundaries with fakes while keeping **the exact bootstrap/binding logic under test**;
- Run separate contract tests against real adapters;
- Validate production configs in a safe deployment check without invoking unwanted side effects.

There is a trap: if a test **registers its own fakes completely divorced from production wiring logic**, it may only prove “the test setup works,” not “production wiring works.” Test the real production root or production configuration at the right level, swapping only **the specific infrastructure boundaries that need isolation**.

### 8.1. Why Not Pull from the Registry Directly Inside the Service?

The following hides dependencies:

```java
final class BookingService {
    void book(String id) {
        BookingStore store = GlobalContainer.get(BookingStore.class);
        store.save(id);
    }
}
```

Here, the constructor signature does not disclose `BookingStore` as a required dependency. The service knows how to query the container, becoming a **service locator**. Tests must configure global state, risking cross-test contamination.

It is far better to keep:

```java
final class BookingService {
    private final BookingStore store;

    BookingService(BookingStore store) {
        this.store = java.util.Objects.requireNonNull(store);
    }

    void book(String id) {
        store.save(id);
    }
}
```

*These two snippets illustrate moving from service locator to constructor injection; they are not part of Section 4's standalone file.* Registration and resolution belong in the composition root/container, not scattered inside business logic.

## 9. Auto-Discovery Still Requires Testing the Final Selection

With containers supporting component scanning, code might look like:

```text
@Component
class ConsoleNotifier implements BookingNotifier

@Component
class RemoteNotifier implements BookingNotifier
```

This is a **conceptual illustration**; actual annotations and syntax depend on the framework. When both are discovered, a selection rule is needed if the consumer requires a single `BookingNotifier`.

Cases worth testing:

- A required class sits outside the scanned package or metadata index.
- Two candidates share a qualifier or compete for one port with no disambiguation rule.
- A bean activates only under another profile, leaving production missing a binding.
- Bindings get silently overridden when config load order shifts.
- Proxies or factories instantiate targets under an unexpected scope.

You cannot stare at annotations on a class and assume the consumer receives the right implementation. Query the **effective configuration**, build the graph per profile, and verify the final choice. Some containers expose APIs to inspect bindings; those help with visibility, though they do not replace behavioral checks.

When a container intentionally uses collection/multibinding, multiple implementations may be valid. In that case, tests must reflect the real contract: element count, ordering (if guaranteed), and identity of each element—never blindly assert “only one binding exists.”

## 10. Scope and Lifecycle Caveats

### 10.1. Assert Identity According to Actual Scope

An application-scoped shared dependency may require:

```java
check(store.client == notifier.client,
        "Expected shared client");
```

Yet if the design allows two consumers to hold independent clients, asserting `==` is over-constraining. Conversely, for per-request dependencies, verify **the same request shares the exact object** and **different requests never accidentally share mutable state**, if that is the contract.

In DI containers using proxies, `==` on proxies does not necessarily test identity of the underlying per-request target. Know whether you are comparing **the injected wrapper** or **the target instance** supplied by the proxy, and inspect appropriately.

### 10.2. Passing a Reference Does Not Transfer Ownership

A service injected with `RemoteClient` or a client-backed port **does not automatically gain permission to close the client**. In the example, the root owns the resource via `AppGraph` and closes it once consumers are done.

If a factory opens a fresh stream per operation and the contract grants ownership to the caller, the consumer can wrap it in `try-with-resources`. If the container owns a shared connection pool, however, consumers must never close the pool after each call.

Wiring tests must verify the **actual owner**, not merely `close()` counts. Two services closing the same resource can produce misleading counts; worse, a resource closed once **too early** is still a bug.

### 10.3. Startup Failures Must Leave Resources in a Clean State

If the composition root opens resource A and then fails while resolving resource B, the root must clean up A. Our main example catches `RuntimeException | Error` when `wire` fails in order to close the simulated client. With multiple resources, use `try-with-resources` or the container's ordered lifecycle cleanup.

Testing **mid-bootstrap failures** with fake resources tracking open/close events exposes leaks that “happy-path startup” tests never catch.

## 11. Checklist for a Valuable Wiring Test

| Question | Evidence to Gather |
| --- | --- |
| Does every required port have a binding? | Actual resolution succeeds or fails clearly on missing keys |
| Is the right qualifier used? | Consumer requests the exact expected key |
| How are duplicate bindings handled? | Rejection or explicit override rule verified |
| Does production pick the right adapter? | Implementation type/identity and boundary behavior |
| Are scopes right? | Identity checks matching defined scopes |
| Does the service actually use those adapters? | Fake/spy/trace along an application call path |
| Who owns resources? | Creation–usage–closure events in proper order |
| Do bootstrap failures clean up? | Fake throws mid-wiring and already-opened resources close |
| Are there unintended environment differences? | Profile table and tests for each supported variant |
| Does the test diverge from production config? | Compare graph assembly paths and isolated boundaries |
| Do real adapters obey the contract? | Complementary contract/integration tests |
| Are unwanted test side effects prevented? | Isolated stubs/fakes/test environments |

**Do not turn wiring tests into line-by-line policing of service internals.** Focus on meaningful application commitments: complete dependencies, right selections, right scopes, and right boundary behavior. Reordering independent factory calls without breaking contracts should not fail tests unless that order impacts lifecycles or side effects.

## 12. Hands-On Exercises

**Exercise 1 — Missing registration.** In `compose(Profile.PRODUCTION)`, temporarily remove the `AuditTrail / audit` registration. Predict when and what error occurs when `wire` runs. Why should this error be caught before the app accepts requests?

**Exercise 2 — Wrong qualifier.** Change `RemoteNotifier`'s qualifier to `secondary` while keeping `wire` requesting `primary`. Contrast “a notifier adapter exists in source code” with “a matching binding exists for the consumer's requirement.”

**Exercise 3 — Right interface, wrong environment.** Register `MemoryBookingStore` in the production profile. Re-run tests and explain why the program still compiles cleanly while `assertProductionGraph` fails.

**Exercise 4 — Duplicate key.** Register two different suppliers for `BookingStore / main`. Observe the error from `Registry.bind`. If a framework uses an override policy instead, how would you test against silently picking the wrong implementation?

**Exercise 5 — Accidental client split.** Change the production branch so both adapters receive separate `RemoteClient` instances. Which test check catches it? If two separate clients were genuinely desired, how would you update `AppGraph` ownership and the contract/tests to close both?

**Exercise 6 — Mid-bootstrap failure.** Create a supplier for `AuditTrail / audit` that always throws `IllegalStateException`. When a client was already opened prior to resolution, verify the root invokes `close()` on that client when graph assembly fails.

**Exercise 7 — Unit tests vs. wiring tests.** Write a fake `BookingStore` storing IDs in a list and a recording notifier. Unit-test `BookingService.book` in isolation. Compare its scope with `WiringVerificationTest`: which bugs does each catch that the other misses?

## 13. Key Takeaways

**Wiring tests verify the configuration and object graph the application actually builds**, not just individual service logic. Bugs appear as missing registrations, wrong qualifiers, duplicate bindings, wrong type-compatible implementations, broken sharing/scoping, or improper resource closure.

Keeping **constructor injection** in business code and centralizing adapter choices in the **composition root** makes targeted wiring tests straightforward. In plain Java, a small registry, event-recording fakes, `==` identity checks, and profile assertions are enough to learn how to catch these errors. When adopting a DI container, preserve those invariants against the real configuration and pair them with contract/integration tests for external infrastructure.
