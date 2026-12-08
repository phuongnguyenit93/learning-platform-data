# Instances Shared Unintentionally or Created Too Often

## 1. Two Opposite Bugs in the Same Object Graph

In **Dependency Injection (DI)**, a service receives dependencies from outside, while the **composition root** or DI container creates and wires objects. This organization reduces coupling, yet **does not automatically guarantee the expected instance count or instance lifetime**.

An object graph can suffer from two opposite bugs:

- **Accidental sharing:** an object holding state meant for a single request or task is retained by a singleton/app-scoped service. Subsequent requests see data from earlier ones, concurrent operations overwrite one another, or expired resources remain in use.
- **Over-creation:** a client, connection pool, template compiler, or cache meant to be shared is recreated on every request. The system wastes initialization time, memory, connections, and open/close overhead without improving data isolation.

Both bugs stem from **the actual runtime scope of an instance not matching its intended design scope**. They can exist even when every constructor receives valid dependencies and there is not a single `new` statement anywhere in the business layer.

This lesson belongs to the **DI Diagnostics** chapter of the **DEPENDENCY_INJECTION** module. The goal is to accurately observe *which instance is created, who uses it, for how long, and who closes it*, practice diagnostics in plain Java, and then relate to singleton, prototype, request scope, provider, and lifecycle mechanisms of DI containers.

### Intuitive Example

An application receives two requests:

- Request A from `alice` needs a separate draft cart with `ORDER-A1`.
- Request B from `bob` needs a separate draft cart with `ORDER-B1`.
- Both can share one order-submission gateway designed for multiple requests.

**Correct:** create two independent request states while keeping only one shared gateway for the application lifetime.

**Mistake type 1:** an order `List` stored inside a singleton handler causes Bob to see `ORDER-A1`.

**Mistake type 2:** recreating an expensive gateway/pool for every request even though it holds no request state; after two requests, two gateways have been opened and closed.

## 2. Before Fixing, Determine the Expected Instance Count

You cannot conclude an object is created "too often" without knowing its **intended scope and cardinality**.

| Object Type | Expected Scope | Expected Count for Two Requests A, B | Why |
| --- | --- | ---: | --- |
| Stateless `OrderService` | Application | 1 | Shared rules and shared dependencies |
| `GatewayClient` safe for shared use | Application | 1 | Pre-configured client/pool, reusing resources |
| `RequestSession` with identity and draft list | Request | 2 | State of A and B must remain isolated |
| `Transaction` or per-task stream | Task | 2, if each request needs one | Must close/commit/rollback when task completes |
| `OrderSummary` business result | Per result creation | Per order count, not fixed per request | Value object, not a shared dependency |
| Shared business cache | Application or tenant, per design | Per defined key/scope | Needs data correctness and concurrency safety |

In the example, "1 gateway" is a **design assumption** for a reusable client. With a non-thread-safe client, one client for all requests may be wrong; you might need a pool, factory, or scoped instance. **Do not force singleton onto every expensive object**: inspect the library's contract and actual concurrency model.

### Correct and Incorrect Diagrams

~~~mermaid
flowchart TB
    subgraph WrongShare["Wrong: short-lived state shared globally"]
        H1["Singleton Handler"] --> C1["One mutable RequestCart"]
        A1["Request A"] --> H1
        B1["Request B"] --> H1
    end

    subgraph WrongCreate["Wrong: shared client recreated continuously"]
        A2["Request A"] --> G1["GatewayClient A"]
        B2["Request B"] --> G2["GatewayClient B"]
    end

    subgraph Correct["Correct under the example contract"]
        Root["Composition root"] --> Gateway["One GatewayClient"]
        Root --> Service["One OrderService"]
        Service --> Gateway
        RA["Request A"] --> CA["RequestSession A"]
        RB["Request B"] --> CB["RequestSession B"]
        CA -->|"calls temporarily"| Service
        CB -->|"calls temporarily"| Service
    end
~~~

The diagram depicts **instance counts**, not just types. A single type `GatewayClient` may have one or many instances depending on where it is created. Reading class names or annotations alone is insufficient to know how many objects exist at runtime.

## 3. First Bug: Instance Shared Unintentionally

A frequent case is a **singleton service holding a mutable field meant for a request**:

~~~java
// Bug sketch, not a standalone program.
final class WrongOrderHandler {
    private final java.util.List<String> pendingOrders =
            new java.util.ArrayList<>();

    void handle(String orderId) {
        pendingOrders.add(orderId);
        process(pendingOrders);
    }

    private void process(java.util.List<String> orders) {
        // Every request sees the same list.
    }
}
~~~

If `WrongOrderHandler` is created once and serves many requests, `pendingOrders` does not magically become a fresh list for each request. Request B can see A's data; under concurrency, two threads can also concurrently mutate an un-thread-safe `ArrayList`.

Similar variants:

- `currentUserId` or `currentTenantId` stored in a singleton field.
- `EntityManager`, transaction/session, or connection borrowed per request and retained long-term.
- Shared builders, parsers with mutable buffers, or stateful formatters that are not thread-safe.
- Global caches storing objects directly containing single-request info.
- Long-lived callbacks/lambdas capturing an expired `RequestContext`.

### Why Is Adding `synchronized` Not Enough?

Synchronization may prevent concurrent access from corrupting the `List` structure, yet **does not change the scope semantics**. After handling request A, the list still holds order A. Subsequent request B still sees A's data even if all calls run strictly sequentially.

What needs fixing is **state ownership and reference retention duration**, not merely a race condition.

## 4. Second Bug: Instance Created Too Often

The opposite case:

~~~java
// Sketch: creating client/pool inside every call.
void handle(String orderId) {
    try (GatewayClient gateway = new GatewayClient(config)) {
        gateway.send(orderId);
    }
}
~~~

If `GatewayClient` is an expensive client/pool supporting reuse across requests, this approach can cause:

- Repeated connection/TLS handshakes or config parsing, increasing request latency.
- Many sockets, background threads, buffers, or pools alive simultaneously.
- Cache not being leveraged across calls.
- Higher GC pressure and risk of exhausting file descriptor/connection limits.
- If `close()` is forgotten, resources leak linearly with request count.

The `try-with-resources` code above **does not leak under the closing contract**, yet can still be **inefficient due to over-creation**. These are two different diagnoses.

A client that is **not thread-safe**, a transaction, or a per-request buffer may indeed **need fresh creation** each time: in such cases, increasing instance count is right behavior. Only conclude "too many" after checking the object's **purpose, scope, cost, and shareability**.

## 5. Causes That Drift Actual Scope Away from Intended Scope

| Origin | Symptom | How to Verify |
| --- | --- | --- |
| `new` placed inside request handler | Client count grows with request count | Count how often constructor/factory is invoked |
| Composition root rebuilt on every call | Each request receives an entire new graph | Locate graph creation site and owning object lifetime |
| Container initialized multiple times | Each application context has its own singleton | Count contexts and instances per context |
| `prototype`/transient scope used on expensive resource | Every resolve creates a new instance | Check registered scope and `get()` call count |
| Factory/provider returns new instance unexpectedly | `get()` inside loop/request creates many objects | Test identity with `==` and count creations |
| Singleton holds real request instance | Later request uses expired state | Trace field paths and dependency lifetimes |
| Cache or static mutable field | Request A data appears in B | Test multiple distinct requests, even sequentially |
| Dependency cached in caller longer than scope | Provider returns right instance but caller stores it wrongly | Check where reference is kept after resolution |
| Unsynchronized lazy provider | Two threads initialize "once" simultaneously | Check init races, count constructor calls |
| Two independent instances created while thinking shared | Inconsistent cache, doubled pools | Compare identity and creation/registration sites |

**Note:** a container typically defines singleton **within the scope of that container/context itself**, not necessarily across the entire JVM or all processes. Two independent application contexts can validly hold two singletons yet still duplicate resources when operations expect only one pool.

## 6. Diagnostic Workflow: From Symptom to Object Graph

Follow a sequence instead of adding annotations or caches by trial and error:

1. **Record the concrete symptom.** E.g., request B sees cart A, or created client count rises per request.
2. **Write down expected instance cardinality.** Specify one per application, one per request, one per job, or one per factory call.
3. **Trace reference paths.** Who creates? Who injects? Who holds fields? Does the caller store objects returned from providers?
4. **Attach lifetimes.** Is the instance created at startup, request, or task; when does it expire/close?
5. **Observe identity and creation count.** Use counters, instance IDs, or controlled tracing; do not look solely at types.
6. **Check both directions.** Does any object live too long via sharing? Is any object meant to be shared being recreated?
7. **Reproduce with at least two requests.** Switch actor/tenant and verify no state mixing; measure client instance counts before and after.
8. **Fix at the right boundary.** Move initialization to the composition root, create per-request state, or use properly scoped factories.
9. **Verify cleanup/shutdown.** Created resources must have an owner; fixing duplicate creation must not introduce leaks or use-after-close.
10. **Add regression tests and runtime observability.** Track counts/latency in a representative environment.

~~~mermaid
flowchart TD
    Start["Symptom detected"] --> Expect["Write expected scope and instance count"]
    Expect --> Observe["Count create/close + observe identity"]
    Observe --> Problem{"Which direction did it drift?"}
    Problem -->|"Shared too broadly"| Isolate["Move mutable state into request/job"]
    Problem -->|"Created too often"| Reuse["Share safe dependency at app root"]
    Problem -->|"No drift"| Else["Check logic, transactions, thread safety"]
    Isolate --> Test["Test two requests and lifecycle"]
    Reuse --> Test
    Test --> Measure["Re-measure and confirm symptom gone"]
~~~

### Diagnosing by Identity Instead of Data Equality Alone

In Java, `a == b` checks whether **two references point to the exact same object** (for ordinary references). `equals()` can return `true` for two distinct objects carrying identical data, so it is **unsuitable for counting identity**.

`System.identityHashCode(object)` can assist diagnostic logging, yet **does not guarantee absolute uniqueness** across all instances, nor stability across runs. To observe precisely, you can attach **a monotonically increasing ID at construction** or use an appropriate tracing/profiling tool.

When logging in practice, **never log raw tokens, passwords, cart contents, or sensitive data** just to verify scope. Properly sanitized instance IDs, scope IDs, counters, and request correlation IDs are usually sufficient for diagnosis.

## 7. Java 11 Example: Simulating Both Bugs and the Right Graph

The example below **makes no real network connections**. `TrackingGateway` acts as a shared resource with counters tracking creations, closes, and sends. The goal is illustrating **identity, instance count, request isolation, and lifecycle** without external I/O.

Save as **`ScopeDiagnosisDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

public final class ScopeDiagnosisDemo {

    // Công cụ đo để minh họa, không dùng làm global registry.
    public static final class Counters {
        private final AtomicInteger created = new AtomicInteger();
        private final AtomicInteger closed = new AtomicInteger();
        private final AtomicInteger sent = new AtomicInteger();
        private final List<String> deliveries = new CopyOnWriteArrayList<>();

        private void onCreate() {
            created.incrementAndGet();
        }

        private void onClose() {
            closed.incrementAndGet();
        }

        private void onSend(String actorId, String orderId) {
            sent.incrementAndGet();
            deliveries.add(actorId + ":" + orderId);
        }

        public int created() {
            return created.get();
        }

        public int closed() {
            return closed.get();
        }

        public int sent() {
            return sent.get();
        }

        public List<String> deliveries() {
            return List.copyOf(deliveries);
        }
    }

    public interface Gateway {
        void send(String actorId, String orderId);
    }

    // Mô phỏng một client dùng chung, có vòng đời cần đóng.
    public static final class TrackingGateway
            implements Gateway, AutoCloseable {
        private final Counters counters;
        private boolean closed;

        public TrackingGateway(Counters counters) {
            this.counters = Objects.requireNonNull(counters, "counters");
            this.counters.onCreate();
        }

        @Override
        public synchronized void send(String actorId, String orderId) {
            if (closed) {
                throw new IllegalStateException("Gateway đã đóng");
            }
            counters.onSend(actorId, orderId);
        }

        @Override
        public synchronized void close() {
            if (!closed) {
                closed = true;
                counters.onClose();
            }
        }
    }

    // Một request sở hữu state riêng và giới hạn thời gian sử dụng.
    public static final class RequestSession implements AutoCloseable {
        private final String actorId;
        private final List<String> pending = new ArrayList<>();
        private boolean closed;

        public RequestSession(String actorId) {
            if (actorId == null || actorId.isBlank()) {
                throw new IllegalArgumentException("actorId không hợp lệ");
            }
            this.actorId = actorId;
        }

        private void requireOpen() {
            if (closed) {
                throw new IllegalStateException(
                        "RequestSession đã hết hiệu lực");
            }
        }

        public void addOrder(String orderId) {
            requireOpen();
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("orderId không hợp lệ");
            }
            pending.add(orderId);
        }

        public String actorId() {
            requireOpen();
            return actorId;
        }

        public List<String> orders() {
            requireOpen();
            return List.copyOf(pending);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                pending.clear();
            }
        }
    }

    // Core có thể dùng chung: không giữ RequestSession trong field.
    public static final class OrderService {
        private final Gateway gateway;

        public OrderService(Gateway gateway) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
        }

        public void submit(RequestSession request) {
            Objects.requireNonNull(request, "request");
            String actorId = request.actorId();
            List<String> orders = request.orders();

            for (String orderId : orders) {
                gateway.send(actorId, orderId);
            }
        }
    }

    // LỖI 1: handler dùng chung giữ state của mọi request.
    public static final class BadSharedCart {
        private final List<String> allPending = new ArrayList<>();

        public List<String> handle(String actorId, String orderId) {
            Objects.requireNonNull(actorId, "actorId");
            Objects.requireNonNull(orderId, "orderId");
            allPending.add(actorId + ":" + orderId);
            return List.copyOf(allPending);
        }
    }

    // LỖI 2: client dùng chung bị dựng lại ở mỗi request.
    public static void sendWithNewGatewayPerRequest(
            Counters counters, String actorId, String orderId) {
        try (TrackingGateway gateway = new TrackingGateway(counters);
             RequestSession request = new RequestSession(actorId)) {
            OrderService service = new OrderService(gateway);
            request.addOrder(orderId);
            service.submit(request);
        }
    }

    // CÁCH ĐÚNG: composition root sở hữu client dùng chung.
    public static final class ApplicationGraph implements AutoCloseable {
        private final TrackingGateway gateway;
        private final OrderService orders;
        private boolean closed;

        private ApplicationGraph(
                TrackingGateway gateway, OrderService orders) {
            this.gateway = gateway;
            this.orders = orders;
        }

        public static ApplicationGraph start(Counters counters) {
            TrackingGateway gateway = new TrackingGateway(counters);
            try {
                OrderService service = new OrderService(gateway);
                return new ApplicationGraph(gateway, service);
            } catch (RuntimeException | Error failure) {
                // Nếu graph chưa được trả về, dọn resource đã tạo.
                gateway.close();
                throw failure;
            }
        }

        public void handle(String actorId, String orderId) {
            if (closed) {
                throw new IllegalStateException("ApplicationGraph đã đóng");
            }

            // State theo request được tạo/đóng trong đúng boundary.
            try (RequestSession request = new RequestSession(actorId)) {
                request.addOrder(orderId);
                orders.submit(request);
            }
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                gateway.close();
            }
        }
    }

    public static void main(String[] args) {
        // Tình huống 1: request B nhìn thấy dữ liệu A.
        BadSharedCart wrong = new BadSharedCart();
        System.out.println("BAD shared A: "
                + wrong.handle("alice", "ORDER-A1"));
        System.out.println("BAD shared B: "
                + wrong.handle("bob", "ORDER-B1"));

        // Tình huống 2: không rò rỉ, nhưng đã tạo client hai lần.
        Counters waste = new Counters();
        sendWithNewGatewayPerRequest(waste, "alice", "ORDER-A1");
        sendWithNewGatewayPerRequest(waste, "bob", "ORDER-B1");
        System.out.println("BAD over-created: created=" + waste.created()
                + ", closed=" + waste.closed());

        // Lắp ghép đúng: một client chung, state riêng mỗi request.
        Counters healthy = new Counters();
        try (ApplicationGraph app = ApplicationGraph.start(healthy)) {
            app.handle("alice", "ORDER-A1");
            app.handle("bob", "ORDER-B1");
            System.out.println("GOOD during app: created="
                    + healthy.created() + ", closed=" + healthy.closed()
                    + ", sent=" + healthy.sent());
        }
        System.out.println("GOOD after close: created="
                + healthy.created() + ", closed=" + healthy.closed());
    }
}
~~~

### Run the Program

~~~bash
javac ScopeDiagnosisDemo.java
java ScopeDiagnosisDemo
~~~

Expected output:

~~~text
BAD shared A: [alice:ORDER-A1]
BAD shared B: [alice:ORDER-A1, bob:ORDER-B1]
BAD over-created: created=2, closed=2
GOOD during app: created=1, closed=0, sent=2
GOOD after close: created=1, closed=1
~~~

**Reading the numbers accurately:**

- `BAD shared B` includes Alice's order: the scope bug happens **even when two requests run sequentially**.
- `BAD over-created` shows `created=2, closed=2`: not a leak; this is over-creation relative to a shared design.
- `GOOD during app` shows `created=1, closed=0`: the gateway stays active over the application lifetime.
- `GOOD after close` shows `created=1, closed=1`: the composition root closed its owned resource once.
- `sent=2` proves the same gateway processed two orders without `OrderService` retaining state from the prior request.

**Limitation:** `TrackingGateway` only simulates lifecycle via counters, not real network connection costs. `RequestSession`, `BadSharedCart`, and `ApplicationGraph` in the example are used **sequentially**; synchronizing `TrackingGateway.send/close` alone does not turn the whole graph into a thread-safe server under concurrent requests or shutdown interleaved with requests.

## 8. Diagnostic Testing Instead of Only Checking Final Results

A scope bug may **not surface on the first request**. An over-creation bug may still produce accurate business results. Therefore, tests must observe both **state isolation** and **cardinality/lifecycle**.

Save as **`ScopeDiagnosisDemoTest.java`** beside the demo file:

~~~java
import java.util.List;

public final class ScopeDiagnosisDemoTest {

    private static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    private static void testBadSharingIsObservable() {
        ScopeDiagnosisDemo.BadSharedCart wrong =
                new ScopeDiagnosisDemo.BadSharedCart();

        List<String> afterA = wrong.handle("alice", "ORDER-A1");
        List<String> afterB = wrong.handle("bob", "ORDER-B1");

        check(afterA.equals(List.of("alice:ORDER-A1")),
                "Request A phải tạo một dòng");
        check(afterB.equals(List.of(
                "alice:ORDER-A1", "bob:ORDER-B1")),
                "Lỗi chia sẻ state phải được tái hiện");
    }

    private static void testNewGatewayEachTimeIsMeasurable() {
        ScopeDiagnosisDemo.Counters waste =
                new ScopeDiagnosisDemo.Counters();

        ScopeDiagnosisDemo.sendWithNewGatewayPerRequest(
                waste, "alice", "ORDER-A1");
        ScopeDiagnosisDemo.sendWithNewGatewayPerRequest(
                waste, "bob", "ORDER-B1");

        check(waste.created() == 2,
                "Đường sai tạo hai gateway");
        check(waste.closed() == 2,
                "Đường sai vẫn đóng đủ gateway");
        check(waste.sent() == 2,
                "Cả hai lời gọi vẫn gửi được");
    }

    private static void testCorrectGraphAndLifecycle() {
        ScopeDiagnosisDemo.Counters metrics =
                new ScopeDiagnosisDemo.Counters();

        ScopeDiagnosisDemo.ApplicationGraph app =
                ScopeDiagnosisDemo.ApplicationGraph.start(metrics);
        try {
            app.handle("alice", "ORDER-A1");
            app.handle("bob", "ORDER-B1");

            check(metrics.created() == 1,
                    "Phải tạo một gateway cấp ứng dụng");
            check(metrics.closed() == 0,
                    "Không được đóng gateway sau từng request");
            check(metrics.sent() == 2,
                    "Hai request phải được xử lý");
            check(metrics.deliveries().equals(List.of(
                    "alice:ORDER-A1", "bob:ORDER-B1")),
                    "Không được trộn dữ liệu hai request");
        } finally {
            app.close();
        }

        check(metrics.created() == 1 && metrics.closed() == 1,
                "Phải đóng đúng một gateway khi ứng dụng kết thúc");

        // Close idempotent, tránh double-close do nhiều đường cleanup.
        app.close();
        check(metrics.closed() == 1,
                "Đóng lần hai không được tính thêm");

        boolean refused = false;
        try {
            app.handle("charlie", "ORDER-C1");
        } catch (IllegalStateException expected) {
            refused = true;
        }
        check(refused, "Không được xử lý sau khi graph đóng");
    }

    private static void testRequestScopeExpires() {
        ScopeDiagnosisDemo.RequestSession request =
                new ScopeDiagnosisDemo.RequestSession("alice");
        request.addOrder("ORDER-A1");
        check(request.orders().size() == 1,
                "Request đang hoạt động phải giữ đơn của mình");
        request.close();

        boolean refused = false;
        try {
            request.addOrder("ORDER-A2");
        } catch (IllegalStateException expected) {
            refused = true;
        }
        check(refused, "Request đã kết thúc phải từ chối sử dụng");
    }

    private static void testConstructorInjectionIsExplicit() {
        boolean rejected = false;
        try {
            new ScopeDiagnosisDemo.OrderService(null);
        } catch (NullPointerException expected) {
            rejected = true;
        }
        check(rejected, "Gateway là dependency bắt buộc");
    }

    public static void main(String[] args) {
        testBadSharingIsObservable();
        testNewGatewayEachTimeIsMeasurable();
        testCorrectGraphAndLifecycle();
        testRequestScopeExpires();
        testConstructorInjectionIsExplicit();

        System.out.println("Tất cả kiểm thử đều đạt.");
    }
}
~~~

Run:

~~~bash
javac ScopeDiagnosisDemo.java ScopeDiagnosisDemoTest.java
java ScopeDiagnosisDemoTest
~~~

Expected output:

~~~text
Tất cả kiểm thử đều đạt.
~~~

The tests for `BadSharedCart` and `sendWithNewGatewayPerRequest` **intentionally verify that the bugs are reproducible**, not to encourage keeping broken designs. The `ApplicationGraph` test verifies the fix under the example contract: gateway count is 1, A/B data stay separated, the resource is not closed prematurely, and it is closed once on shutdown.

### Why Not Test `equals()` Alone?

Two separate `TrackingGateway` instances can be configured identically and return identical send results. Ordinary business tests would pass, yet fail to catch **double creation**. The `created()` and `closed()` counters verify instance/lifecycle constraints, while the `deliveries()` list verifies behavior.

In larger tests, you can use a fake factory counting `create()` calls, assigning IDs per instance, and logging acquire/release flows. Avoid putting test-only counters inside every production service when there is no real observability need.

## 9. Fixing in Manual DI: Scope Must Align with the Right Boundary

A sound **composition root** does not necessarily create every single object at startup.

It must decide **which objects are shared**, and **how per-request/per-task objects are created**:

- **App-scoped:** created at startup or lazily once; held in the graph; closed when the graph ends.
- **Request-scoped:** created at the request boundary, used during the request, destroyed/closed at request end.
- **Job-scoped:** created when receiving a job, closed after the job completes or cancels.
- **Transient value object:** created naturally when needed, usually having no special lifecycle.

In the example, `ApplicationGraph` creates `TrackingGateway` and `OrderService` **once**. Each `handle(...)` creates a `RequestSession` with `try-with-resources`, uses it in the call, and finishes it.

The key is not "move every `new` into one file" but **placing creation decisions and ownership in the right places**:

~~~java
// Sketch of proper responsibility, using the example's types.
try (ScopeDiagnosisDemo.ApplicationGraph app =
        ScopeDiagnosisDemo.ApplicationGraph.start(metrics)) {
    app.handle("alice", "ORDER-A1");
    app.handle("bob", "ORDER-B1");
}
~~~

Another design option is using a factory for objects needed per request:

~~~java
// API sketch for larger systems.
interface RequestSessionFactory {
    ScopeDiagnosisDemo.RequestSession open(String actorId);
}
~~~

If creating `RequestSession` is just a simple constructor, a dedicated factory **may not be necessary**. A factory brings value when assembling a per-request graph, managing resources, multi-step initialization, or providing a seam to choose implementations.

### Avoid "Fixing" by Caching Every Object

If you cache every instance to cut down on `new` calls, you might accidentally keep A's `RequestSession` for B. Reducing allocations is a performance goal, yet **must never break the scope contract**.

For connections, you may need an **application-level pool** and **task-level borrowed connections**. The pool lives long; connections/sessions are acquired and released per transaction. Do not interpret "shared client" as "one single connection shared concurrently across every request."

## 10. Connecting to DI Containers: Scope Annotations Do Not Replace Verification

DI containers may support singleton, prototype/transient, request scope, factories/providers, lazy initialization, and lifecycle hooks. However, **exact scope names and rules differ across Spring, CDI, Guice, or other tools**.

Errors can stem from configurations such as:

- An expensive client bean registered as prototype and resolved on every request.
- A singleton bean holding a direct reference to a request-stateful object.
- A component scanned/registered across multiple application contexts unexpectedly.
- Provider `get()` called repeatedly because the consumer assumed it memoizes.
- A hand-written lazy singleton lacking concurrent initialization guards.
- A scoped proxy working properly at resolve time, yet the caller stores the returned object beyond the scope lifetime.

The snippets below are **conceptual illustrations only**, not a standalone runnable Spring program:

~~~java
// In Spring, scope semantics are determined by metadata/configuration and context.
// @Scope("singleton") does not prove a bean's internals are thread-safe.
// @Scope("prototype") can lead to repeated creation whenever requested.
//
// A singleton using a provider:
// final class Handler {
//     private final ObjectProvider<RequestState> states;
//     Handler(ObjectProvider<RequestState> states) { this.states = states; }
//     void handle() { RequestState current = states.getObject(); ... }
// }
//
// You must know which scope getObject() uses, who owns it, and when it closes.
~~~

In a real framework, inspect **bean definitions, qualifiers, scopes, providers, context count, and shutdown** on the actual application. Never deduce a bean's lifecycle merely from the `@Component` annotation or class name.

### Scope Mismatch: Is Changing the Annotation Alone Enough?

Not necessarily. A singleton holding a real `RequestContext` field can keep failing if the context expires. A scoped proxy/provider can solve **resolution timing** yet does not automatically solve **retaining references too long**, passing contexts to background threads, or accessing after request close.

When request data is needed only within a synchronous call, **method injection** or a semantic parameter like a validated `actorId` is often clearer than hiding context via the container.

## 11. Production Observability: Count Properly and Avoid Jumping to Conclusions

In real environments, counters are only part of the picture. Observe both cost and usage patterns:

| Signal | Could Suggest | Not Enough to Conclude |
| --- | --- | --- |
| Client creations match request count | Client is recreated in the request path | Client might genuinely need to live per request |
| Open connections climb without dropping | Duplicate pools, resource leak, or rising traffic | Must check closes/pool returns and load limits |
| Elevated P99 latency on first calls | Lazy initialization, connection/TLS, or cold cache | Not certainly DI alone |
| High GC and allocations | Many objects created | High value-object allocation may still be normal |
| Unusually low cache hit rate | Cache recreated, scope too narrow | Could also be data characteristics or invalidation |
| Request B receives A's data | State shared too broadly or wrong cache key | Must trace data path, do not assume DI alone |
| Multiple beans of same type in logs | Multiple registrations/contexts | May be valid configured instances |

**One useful metric** is active resources:

`active = created - closed`

However, that formula is trustworthy only if `created`/`closed` count the same object kind within the same observation scope, and each close is counted once. A pooled resource can be **borrowed/returned many times** without being physically created/closed; in that case, separate `acquire` and `release` metrics are needed. Do not treat `active` as live connections if the counter tracks per-request wrappers.

Never log user data to prove a state leak. Use internal request IDs, instance IDs, bean types, scopes, and lifecycle events sufficient for isolation.

## 12. Thread Safety, Scope, and Shutdown Must Be Checked Together

**Sharing the right instance count** is not enough for sound architecture:

- A singleton with a `final` field holding a mutable `ArrayList` is still **not thread-safe**.
- A shared client may have a thread-safe API yet must not be closed while requests still use it.
- A request-scoped object can be captured in a lambda or background task outliving the request.
- A provider may return per-request beans, yet callbacks on other threads may lack an active scope.
- At shutdown, you must **stop accepting new work**, await/cancel running work per policy, and then close shared resources.

The demo marks `closed` with a simple `boolean` and executes sequentially. It **is not a complete multithreaded web app**. When building a real server, you need lifecycle/concurrency coordination between `handle` and `close`, not just an unsynchronized flag. If tasks run after the graph closes, reference counting, graceful shutdown, or framework active-request management may be required.

### Under-Sharing and Over-Sharing Sometimes Happen Together

A combined anti-pattern:

- Each request creates a new `OrderService` **and** a new client (over-creation).
- Yet those new services all share a `static List` holding user state (over-sharing).

Therefore, do not stop diagnosis at "the service's scope." Check **every dependency in the object graph**, including static state, provider results, factory products, and resources inside adapters.

## 13. Common Wrong Fixes

| Hasty Action | Why Can It Be Wrong? | How to Check and Fix |
| --- | --- | --- |
| Add `@Singleton` to every component | Retains request state and non-thread-safe resources | Classify each node by true scope |
| Switch everything to transient | Creates many clients/pools and loses caches | Share genuinely safe components |
| Wrap `List` in `synchronizedList` | Prevents some races but does not clear A's data before B | Supply separate lists per request |
| Add `volatile currentUserId` | Fails to isolate users across concurrent calls | Pass actor via method/properly scoped context |
| Cache `provider.get()` result in singleton | Keeps instance likely from the first request | Use result only within valid scope |
| Call `new Client()` and close after each request | Does not leak, yet can over-create | Share client/pool if contract permits |
| Use one single DB connection for all requests | Connection/transaction may not be thread-safe | App-level pool, borrow connection per unit of work |
| Create a new container on every request | Defeats singletons within the original context | Manage application context at startup |
| Reset global static state between tests | Tests remain order-dependent and racy in parallel | Move state into independent instances/scopes |
| Compare `hashCode()` to identify objects | Two instances can have identical equals/hashCode | Use reference identity or instrumentation-assigned IDs |
| Inspect instance count only at startup | Lazy or factories may create later | Measure along runtime paths and shutdown |
| Skip close assuming GC will collect | Sockets/files/pools need explicit closing per contract | Define ownership and graceful shutdown |

There is no "standard" singleton/prototype configuration for every dependency. Every choice must be justified by **what lifetime means for correctness and performance**.

## 14. Practice Exercises and Self-Assessment Questions

**Exercise 1 — Detecting captive state.** Write a `RequestCart` with an order list and a singleton handler holding it. Call sequentially with two distinct actors; verify request B sees A's order. Fix by providing a fresh cart at the request boundary, not merely by adding `synchronized`.

**Exercise 2 — Measuring instances over time.** Add a counter recording how often the gateway constructor runs. Run 1, 10, and 100 requests under both per-request creation and composition-root creation. Record create/close counts. Explain why a fake counter cannot measure real network latency.

**Exercise 3 — Intentional scope change.** An immutable `ReportFormatter` is created once per request. Should it be shared to reduce allocations? State conditions for safe sharing. Next, consider a mutable `ReportBuilder` holding request data, and explain why the decision reverses.

**Exercise 4 — Provider does not mean singleton.** Given `Supplier<Client> supplier = Client::new`. A service calls `supplier.get()` twice. Predict the instance count. Replace the supplier with a lazy memoizing provider and list the thread-safety, init-failure handling, and shutdown conditions to add.

**Exercise 5 — Multiple application contexts.** An application accidentally creates two independent DI containers, each defining a `ClientPool` singleton. How many pools exist? Explain how to spot this from logs/metrics and ensure container lifecycle is controlled.

**Exercise 6 — Per-task resources.** A singleton service holds a connection acquired from a pool at startup. Propose a design keeping an **app-level pool** while creating/borrowing **connections per request/transaction**. Specify where commit/rollback and connection return occur.

**Exercise 7 — Testing beyond output.** Using `ScopeDiagnosisDemoTest`, add tests for `Gateway.send` after close, `RequestSession.orders()` after close, and creation counts when three requests use the same `ApplicationGraph`.

**Exercise 8 — Shutdown under load.** A worker is sending data through the gateway while the app starts shutting down. Design the sequence for stopping new requests, awaiting active work, closing request resources, and then closing the gateway. Why is a `closed` flag alone insufficient under multithreading?

**Exercise 9 — Mixed diagnosis.** A system has a `static Map<tenantId, Session>` and instantiates a new `HttpClient` for every request. List both bugs, their impact on data/performance, and fix priority. Propose two distinct tests for isolation and instance cardinality.

### Checklist When Debugging DI

- [ ] Have I explicitly written the expected instance count **per application/request/job**?
- [ ] Do I know precisely **where** each dependency is created and when factories/providers are called?
- [ ] Have I checked identity via references or appropriate instrumentation?
- [ ] Does any singleton/static/closure hold **short-lived state** too long?
- [ ] Is any shareable resource being recreated on every request?
- [ ] Are shared instances safe under real concurrency?
- [ ] Have I distinguished **over-creation** from **leaks due to not closing**?
- [ ] Do I know who closes resources and the **shutdown order**?
- [ ] Are there tests with at least two requests measuring create/close counts and checking data isolation?
- [ ] If using a container, have I verified context count, scopes, qualifiers, providers, and actual lazy behavior?

## 15. Summary

The two symptoms "instance shared unintentionally" and "instance created too often" cannot be solved by piling on interfaces, annotations, or factories. They require an accurate model of the **object graph, identity, scope, usage duration, and ownership**.

In the practice example, a stateless `OrderService` and a `TrackingGateway` can be created once for the application; `RequestSession` is created separately per request and closed when the request ends. Counters help catch **over-creation even without leaks**, while two-actor tests catch **improper state sharing even sequentially**.

The most useful diagnostic rule is: **"Who is supposed to share this instance, how many times should it be created, how long does it live, and who is responsible for closing it?"** Once you can answer all four questions in plain Java, you have the foundation to use a DI container with intentional scopes and lifecycles, rather than letting container configuration obscure design bugs.
