# Replacing Service Locator with Explicitly Typed Dependencies

## 1. Why refactor from Service Locator to Dependency Injection?

In **Dependency Injection (DI)**, a class **receives** its collaborators from the outside rather than actively looking them up or instantiating them itself. With **constructor injection**, required dependencies appear in the constructor signature; the **composition root** is responsible for choosing implementations, wiring the object graph, and managing scopes/lifecycles. This inversion of creation and usage responsibilities is an expression of **Inversion of Control (IoC)**.

A legacy Java application sometimes uses a **Service Locator**: a business object calls a global registry, container, or singleton to look up the services it needs.

```java
// Illustrative example of structure to refactor, not a standalone runnable file.
final class LegacyOrderService {
    void confirm(String orderId, long amountVnd) {
        OrderRepository repo =
                GlobalServices.get(OrderRepository.class);
        ReceiptSender sender =
                GlobalServices.get(ReceiptSender.class);

        OrderEntry order = new OrderEntry(orderId, amountVnd);
        repo.save(order);
        sender.send(order);
    }
}
```

Looking at the `new LegacyOrderService()` signature, callers **cannot tell** that the object needs a repository and a sender. Only at runtime when `confirm` executes does the system attempt to locate both dependencies via a mechanism outside the constructor contract. An unregistered or misregistered registry entry can cause the program to fail late; tests often have to mutate global state before running.

The goal **"Replacing Service Locator with Explicitly Typed Dependencies"** does not just mean deleting `get()` calls. The goal is replacing **hidden dependencies** with **named, typed contracts right at the object creation boundary**:

```java
// Desired design direction.
final class OrderService {
    private final OrderRepository repository;
    private final ReceiptSender sender;

    OrderService(OrderRepository repository, ReceiptSender sender) {
        this.repository = java.util.Objects.requireNonNull(
                repository, "repository");
        this.sender = java.util.Objects.requireNonNull(
                sender, "sender");
    }
}
```

As a result, the composition root must decide what to pass to the class, tests can pass fakes directly, and swapping adapters no longer requires editing business logic.

**Learning objectives:**

1. Recognize Service Locators, even when disguised under names like `Context`, `Registry`, `Container`, or a generic provider.
2. Explain the difference between "a lookup returning a Java type" and "an explicitly declared dependency."
3. Refactor sequentially to constructor injection while preserving behavior and controlling change.
4. Manually wire the graph at the composition root and test with plain Java and fakes.
5. Handle runtime implementation selection via **domain-role-specific** factories/resolvers without reverting to a general locator.
6. Verify scopes, ownership, circular dependencies, and startup errors before considering a DI container.

## 2. How does Service Locator differ from DI?

Put the two designs side by side:

```text
BEFORE: Service Locator

OrderService ------> GlobalServices / Container
     |                    |
     | calls get(...)     +----> OrderRepository
     |                    +----> ReceiptSender
     |
  Actual dependencies are hidden from the constructor


AFTER: Constructor Injection

Composition Root
     | creates, configures
     +----> OrderRepository implementation ----+
     +----> ReceiptSender implementation ------+----> OrderService
                                                        |
                                                 uses via interface
```

| Criterion | Service Locator inside business class | Constructor injection |
| --- | --- | --- |
| Where dependencies are declared | Scattered across `get` calls, often inside methods. | Shown in the constructor signature and concretely typed fields. |
| Who finds/picks implementations? | The dependency-using class itself calls the locator. | The composition root chooses and passes instances. |
| Readability and reviewability | Reading the constructor alone does not show what is needed; must hunt for lookup points. | Readers immediately see required dependencies at object creation. |
| Missing dependency errors | May only surface when a method is first invoked. | Can fail fast at the composition root/constructor on creation. |
| Unit testing | Typically requires initializing/resetting a registry or container. | Instantiate the service directly with fakes and stubs. |
| Coupling | Coupled to the locator API, registration rules, and registry readiness timing. | Coupled to collaborator interfaces meaningful to the use case. |
| Scope management | Lookups may grab an instance with an unintended implicit lifecycle. | Callers choose properly scoped instances; lifecycle still requires design. |

**Important:** `GlobalServices.get(OrderRepository.class)` can still be an API **returning `OrderRepository` at the call site**. The return type looks safe, yet **the dependency remains hidden**: `OrderService`'s constructor does not advertise that a repository is required, and the actual implementation is only resolved inside the registry at runtime. "Explicitly typed" in this lesson emphasizes **contracts published at the object creation and control boundary**, not merely a generic `get(Class<T>)`.

### 2.1. A DI container is not synonymous with Service Locator

A DI container may expose `getBean`, `resolve`, or `getInstance` APIs. **That API alone does not turn the whole application into a Service Locator.** If the composition root uses the container **at the startup boundary** to resolve wired entry points and passes explicit dependencies to services, usage remains consistent with DI.

The problem arises when business classes themselves call the container to look up dependencies ad hoc:

```java
// Anti-pattern: hiding dependencies behind an injected container.
final class CheckoutService {
    private final AppContainer container;

    CheckoutService(AppContainer container) {
        this.container = container;
    }

    void checkout() {
        PaymentGateway gateway =
                container.get(PaymentGateway.class);
        // ...
    }
}
```

This merely **injects the locator itself**. The real dependency (`PaymentGateway`) stays hidden; tests must prepare a container or fake container and ensure the service key is registered. Renaming `GlobalServices` to `AppContainer` does not complete the refactoring.

### 2.2. Distinguishing a business strategy registry from a general locator

An injected `Map<PaymentMethod, PaymentProcessor>` used to **pick a processor by payment method** is a dependency with a clear role. The service chooses only among a family of strategies sharing an interface, keyed by a valid business domain key.

Conversely, `Map<Class<?>, Object>`, `Context.get(String)`, or `resolve(Class<T>)` allows retrieving **any service type in the system**. Calling that structure from business logic is usually just renaming Service Locator.

Not every lookup is wrong: looking up a product by ID, fetching a record from a repository, or selecting a strategy by transaction type are **business operations**. Service Locator is criticized for **looking up program dependencies**, not because lookup itself is forbidden.

## 3. Recognizing Service Locator variants in legacy code

Service Locator appears in many guises:

### 3.1. Singleton or global variable

```java
// Example of hidden dependency structure:
EmailSender sender = Services.instance().get(EmailSender.class);
```

Common problems: tests interfere with each other through a shared registry, hard to construct multiple isolated graphs, hard to clean up resources after a test, and registration order can silently matter more than constructor contracts.

### 3.2. Framework container accessed deep in business logic

```java
// Anti-pattern seen when business classes know framework APIs:
PaymentGateway gateway = applicationContext.getBean(
        PaymentGateway.class);
```

Here business code depends on the framework and works only when the context exists. Unit tests must boot a context or fake an overly broad API, even though the logic only needs one `PaymentGateway`.

### 3.3. Disguised generic provider/registry

```java
interface Dependencies {
    <T> T get(Class<T> type);
}

final class ReportService {
    private final Dependencies dependencies;

    ReportService(Dependencies dependencies) {
        this.dependencies = dependencies;
    }

    void run() {
        ReportStore store = dependencies.get(ReportStore.class);
        // ...
    }
}
```

This is an illustrative snippet; `ReportStore` is not declared in this excerpt. `Dependencies` has no business role of its own; it merely moves hidden dependencies from a global variable into a field. The object graph still lacks static verification that `ReportService` requires `ReportStore`.

### 3.4. Constructor looking up services instead of receiving instances

```java
// Anti-pattern during construction:
OrderService() {
    this.repository = Services.get(OrderRepository.class);
    this.sender = Services.get(ReceiptSender.class);
}
```

Failures no longer wait until `confirm`, yet the class still locates its own dependencies; tests still need a registry. **Eager lookup does not turn Service Locator into constructor injection.**

### 3.5. Lookups inside lambdas or async callbacks

A `Runnable`, event handler, or background job might call the locator minutes after a request completes. Beyond hiding dependencies, this risks fetching the wrong request-scoped instance, running after container shutdown, or picking up another user's context.

When auditing legacy code, do not inspect only constructors: check asynchronous execution paths and places where a resolver gets passed across layers.

## 4. Step-by-step refactoring workflow without rewriting the whole system at once

Replacing a Service Locator is an **architectural and wiring change**, not just a syntax tweak. A safe roadmap consists of the following steps.

### Step 1: Inventory lookups and classify needs

For every `locator.get(...)`, record:

| Detail | Question to answer |
| --- | --- |
| Contract currently fetched | What capability does the class actually need? Is it pulling an overly broad API? |
| Call timing | In the constructor, per request, per job execution, or only in a rare branch? |
| Scope | Is the dependency application-scoped, request-scoped, or task-scoped? |
| Ownership | Who creates and closes connections, streams, clients, or executors? |
| Failure behavior | If the lookup is missing or the implementation fails, how does the app currently react? |
| Existing tests | Do tests rely on a singleton registry, or can they construct dependencies independently? |

Do not refactor every `get` mechanically. Some calls perform **dynamic strategy selection** and should become role-specific factories; others are bootstrap-created infrastructure that can become direct constructor arguments.

### Step 2: Choose small contracts tailored to usage

Rather than injecting `DatabaseConnection` and letting the service write SQL in every use case, define an `OrderRepository` reflecting order-persistence needs.

For example:

```java
interface OrderRepository {
    void save(OrderEntry order);
}

interface ReceiptSender {
    void send(OrderEntry order);
}
```

Contracts should be small enough to fake, yet **you do not need an interface for every data class**. If a value object has no side effects and no replaceable collaborators, it can be instantiated directly.

### Step 3: Move dependencies to the constructor and validate missing config

```java
OrderService(OrderRepository repository, ReceiptSender sender) {
    this.repository = Objects.requireNonNull(
            repository, "repository");
    this.sender = Objects.requireNonNull(sender, "sender");
}
```

This exposes both required dependencies. Java checks **parameter types** at compile time; `requireNonNull` catches `null` values at construction time. They **do not automatically guarantee** real adapters connect properly or that I/O errors disappear.

### Step 4: Move implementation selection to the composition root

Instantiate adapters first, then pass them into the service constructor. Decisions about environment, configuration, retries, logging, scope, and resource management are coordinated at startup rather than scattered inside `OrderService`.

### Step 5: Migrate callers to use the wired object

Replace call sites like:

```java
OrderService service = locator.get(OrderService.class);
service.confirm(...);
```

with a caller that receives `OrderService` via injection, or an entry point initialized by the root and passed `OrderService` through its constructor. Callers do not need to know how `OrderRepository` and `ReceiptSender` are built.

### Step 6: Remove legacy lookups, verify behavior, and clean up global state

Once all call paths use explicit dependencies, delete unused locator calls and registry entries. Gradual removal avoids massive hard-to-rollback changes. **Do not keep a locator "just in case" deep in business logic**: if it stays around, new dependencies will quietly revert to the old lookup pattern.

## 5. Complete plain Java example: after replacing Service Locator

Now we write an `OrderService` accepting its exact two collaborators without static registries, frameworks, or DI containers.

**Demonstrated behavior:** validate an order with a valid ID and amount, save the order first, and then send a notification. If saving fails, do not send the notification. The example uses memory and console to keep focus on refactoring, **with no real database or email**.

Save the complete code below as `ServiceLocatorRefactorDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class OrderEntry {
    final String id;
    final long amountVnd;

    OrderEntry(String id, long amountVnd) {
        this.id = Objects.requireNonNull(id, "id");
        this.amountVnd = amountVnd;
    }
}

// Two contracts directly meaningful to the use case.
interface OrderRepository {
    void save(OrderEntry order);
}

interface ReceiptSender {
    void send(OrderEntry order);
}

// Business class knows nothing about Registry, container, database, or SDKs.
final class OrderService {
    private final OrderRepository repository;
    private final ReceiptSender sender;

    OrderService(OrderRepository repository, ReceiptSender sender) {
        this.repository = Objects.requireNonNull(
                repository, "repository");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    OrderEntry confirm(String orderId, long amountVnd) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("INVALID_ORDER_ID");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }

        OrderEntry order = new OrderEntry(orderId, amountVnd);
        repository.save(order);
        sender.send(order);
        return order;
    }
}

// Demo adapter: uses memory, not durable persistence.
final class InMemoryOrderRepository implements OrderRepository {
    private final List<OrderEntry> orders = new ArrayList<>();

    @Override
    public void save(OrderEntry order) {
        orders.add(Objects.requireNonNull(order, "order"));
    }

    int count() {
        return orders.size();
    }
}

// Demo adapter: prints to console only, sends no real mail.
final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(OrderEntry order) {
        System.out.println("Receipt sent: " + order.id);
    }
}

// Entry point also receives explicit dependencies.
final class OrderCommand {
    private final OrderService orders;

    OrderCommand(OrderService orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    void execute(String orderId, long amountVnd) {
        OrderEntry result = orders.confirm(orderId, amountVnd);
        System.out.println("Confirmed: " + result.id);
    }
}

public class ServiceLocatorRefactorDemo {
    public static void main(String[] args) {
        // Composition root: knows and selects concrete implementations.
        InMemoryOrderRepository repository =
                new InMemoryOrderRepository();
        ReceiptSender sender = new ConsoleReceiptSender();
        OrderService orders = new OrderService(repository, sender);

        // Entry point only receives the wired service.
        OrderCommand command = new OrderCommand(orders);
        command.execute("ORD-100", 250_000L);

        System.out.println("Saved orders: " + repository.count());
    }
}
```

Compile and run:

```bash
javac ServiceLocatorRefactorDemo.java
java ServiceLocatorRefactorDemo
```

Expected output:

```text
Receipt sent: ORD-100
Confirmed: ORD-100
Saved orders: 1
```

### 5.1. Comparing before and after refactoring

**Before:**

```text
new LegacyOrderService()
   -> confirm(...)
       -> GlobalServices.get(OrderRepository.class)
       -> GlobalServices.get(ReceiptSender.class)
       -> uses two implementations looked up at runtime
```

**After:**

```text
main (composition root)
  -> new InMemoryOrderRepository()
  -> new ConsoleReceiptSender()
  -> new OrderService(repository, sender)
  -> new OrderCommand(orders)
  -> command.execute(...)
```

Key changes:

- **`OrderService`'s dependencies appear in its constructor signature**, rather than hidden inside `confirm`.
- **No global registry** or technical lookup in business logic.
- **Callers receive `OrderService`**, not a container or lookup API.
- **The root chooses implementations**; replacing the memory adapter with an SQL adapter later requires no edits to order confirmation logic.
- **Objects missing dependencies fail at construction time** via `Objects.requireNonNull`, rather than at an arbitrary later lookup call.

**Important limitation:** the demo calls `repository.save` then `sender.send`. If notification fails, the order may already be saved. Refactoring to DI does not automatically create distributed transactions; real systems may need an outbox, idempotency, or retries depending on business rules. Never treat `ConsoleReceiptSender` as proof a real email succeeded.

## 6. Testing after refactoring: fakes and intentional failures

A clear advantage of explicit dependencies is that unit tests **do not need to reset a global registry**. You simply build the object graph tailored to each scenario.

Save `ServiceLocatorRefactorTest.java` in the same directory as the demo file:

```java
final class RecordingRepository implements OrderRepository {
    int calls;
    OrderEntry saved;

    @Override
    public void save(OrderEntry order) {
        calls++;
        saved = order;
    }
}

final class RecordingSender implements ReceiptSender {
    int calls;
    OrderEntry sent;

    @Override
    public void send(OrderEntry order) {
        calls++;
        sent = order;
    }
}

final class FailingRepository implements OrderRepository {
    @Override
    public void save(OrderEntry order) {
        throw new IllegalStateException("TEST_STORAGE_FAILED");
    }
}

public class ServiceLocatorRefactorTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RecordingRepository fakeRepository = new RecordingRepository();
        RecordingSender fakeSender = new RecordingSender();
        OrderService service =
                new OrderService(fakeRepository, fakeSender);

        OrderEntry confirmed = service.confirm("TEST-1", 70_000L);
        check(confirmed == fakeRepository.saved
                        && confirmed == fakeSender.sent,
                "Service did not pass the same order to both collaborators");
        check(fakeRepository.calls == 1 && fakeSender.calls == 1,
                "Incorrect interaction counts");
        check("TEST-1".equals(confirmed.id)
                        && confirmed.amountVnd == 70_000L,
                "Incorrect confirmation data");

        // Invalid input must be rejected before causing side effects.
        boolean invalidRejected = false;
        try {
            service.confirm(" ", 10_000L);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "Did not reject blank order ID");
        check(fakeRepository.calls == 1 && fakeSender.calls == 1,
                "Side effects occurred on invalid input");

        // Missing required dependency must fail during wiring.
        boolean nullRejected = false;
        try {
            new OrderService(null, fakeSender);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected, "Service created despite missing dependency");

        // Create a second independent graph without mutating global registry.
        RecordingSender senderOnFailure = new RecordingSender();
        OrderService failingService =
                new OrderService(new FailingRepository(),
                                 senderOnFailure);
        boolean storeFailed = false;
        try {
            failingService.confirm("TEST-FAIL", 80_000L);
        } catch (IllegalStateException expected) {
            storeFailed = true;
        }
        check(storeFailed, "Did not propagate storage error");
        check(senderOnFailure.calls == 0,
                "Sent notification even though saving failed");

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ServiceLocatorRefactorDemo.java ServiceLocatorRefactorTest.java
java ServiceLocatorRefactorTest
```

Expected output: `PASS`.

The test verifies:

1. `OrderService` uses the **exact** dependencies passed to it.
2. Invalid data is rejected before saving or sending.
3. Missing required dependencies fail in the constructor.
4. Tests can construct distinct graphs **free of global state**.
5. If saving fails, the sender is not invoked per the example's business sequence.

Tests with fakes do not prove real SQL adapters, email protocols, or production configuration work. After refactoring, still run adapter integration tests, composition root smoke tests, and appropriate lifecycle tests.

## 7. When implementations must be chosen dynamically: use role-specific factories/resolvers

Not every dependency is picked once at startup. A checkout might need a sender per `ReceiptChannel`, or a job might need a fresh `UnitOfWork` on every run. Replacing every dynamic lookup with a generic registry easily recreates a Service Locator.

**Better direction:** inject **a factory or resolver with a narrow business contract**, resolving only the specific object type needed.

### 7.1. Strategy lookup by business key

Suppose `ReceiptSender` has two implementations and the request picks the channel. Instead of:

```java
// Anti-pattern: service fetches arbitrary beans by dynamic name.
ReceiptSender sender =
        container.get("sender." + requestedChannel);
```

define a contract dedicated strictly to receipts:

```java
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

enum ReceiptChannel {
    CONSOLE, EMAIL
}

// Factory/resolver responsible solely for selecting ReceiptSender.
interface ReceiptSenderSelector {
    ReceiptSender select(ReceiptChannel channel);
}

final class MapReceiptSenderSelector implements ReceiptSenderSelector {
    private final Map<ReceiptChannel, ReceiptSender> senders;

    MapReceiptSenderSelector(Map<ReceiptChannel, ReceiptSender> source) {
        Objects.requireNonNull(source, "source");
        EnumMap<ReceiptChannel, ReceiptSender> copy =
                new EnumMap<>(ReceiptChannel.class);
        for (Map.Entry<ReceiptChannel, ReceiptSender> entry
                : source.entrySet()) {
            copy.put(
                    Objects.requireNonNull(entry.getKey(), "channel"),
                    Objects.requireNonNull(entry.getValue(), "sender"));
        }
        this.senders = java.util.Collections.unmodifiableMap(copy);
    }

    @Override
    public ReceiptSender select(ReceiptChannel channel) {
        Objects.requireNonNull(channel, "channel");
        ReceiptSender result = senders.get(channel);
        if (result == null) {
            throw new IllegalArgumentException(
                    "UNSUPPORTED_RECEIPT_CHANNEL");
        }
        return result;
    }
}
```

This snippet fits in the same package as `ReceiptSender` from the earlier example; it uses `enum` and `Map` to eliminate arbitrary lookups by service name. The composition root builds the `Map<ReceiptChannel, ReceiptSender>` and passes `ReceiptSenderSelector` to use cases **that truly need dynamic channel selection**. Although a selector performs a lookup, it differs from a general Service Locator because it is **scoped to one explicit business role**.

**Note:** `OrderService` in section 5 **does not need a selector**, because it uses a single fixed sender. Never add factories merely to "satisfy DI style"; introduce them only when runtime requirements demand it.

### 7.2. Factory for per-task objects

When each task must open its own transaction, injecting a factory with an `open()` method fits better than injecting a shared transaction:

```java
// The interfaces below are standalone illustrative contracts.
interface UnitOfWork extends AutoCloseable {
    void commit();

    @Override
    void close();
}

interface UnitOfWorkFactory {
    UnitOfWork open();
}

final class ImportService {
    private final UnitOfWorkFactory workFactory;

    ImportService(UnitOfWorkFactory workFactory) {
        this.workFactory = java.util.Objects.requireNonNull(
                workFactory, "workFactory");
    }

    void importOne() {
        try (UnitOfWork work = workFactory.open()) {
            // Execute write operations for the use case.
            work.commit();
        }
    }
}
```

The injected factory has an **explicit type and meaning**; `ImportService` only knows how to "open a unit of work," not `AppContainer.get(...)`. `try-with-resources` guarantees `close()` on scope exit, while commit/rollback semantics must still be defined by the real implementation.

### 7.3. Signs a factory has turned into a locator

Watch out when an API evolves into:

```java
interface EverythingFactory {
    <T> T create(Class<T> type);
}
```

If a business class can request any arbitrary service, its constructor signature once again stops stating what it truly needs. Split factories by role (`ReceiptSenderSelector`, `UnitOfWorkFactory`, `ReportExporterFactory`) or turn required objects into direct constructor arguments.

## 8. Incremental refactoring in a live application

A legacy system may have hundreds of callers using a locator, making a single-step rewrite impossible. Proceed along **responsibility branches**:

1. **Write characterization tests:** capture current behavior, side-effect order, and failure paths before changing wiring. Do not assume legacy code is always right; distinguish behaviors to keep from bugs to fix separately.
2. **Pick one class with clear boundaries:** e.g., `OrderService`, without touching every controller and background worker in the same commit.
3. **Define interfaces/ports where truly needed:** separate SDK or database details from the use case.
4. **Add a dependency-accepting constructor:** if temporary compatibility with old APIs is required, put a forwarding factory/adapter at bootstrap rather than letting the service keep a no-arg constructor calling the locator.
5. **Shift lookup location:** only the composition root/legacy bootstrap touches the registry; new business classes receive explicit instances.
6. **Migrate callers incrementally:** controllers, commands, schedulers, and consumers receive the new service from the root rather than looking it up themselves.
7. **Re-run unit and integration tests:** verify adapter selection, scope/lifecycle, and failure behavior.
8. **Remove legacy paths:** once no callers remain, drop obsolete locator APIs, static state, and registry-specific cleanup.

A transparent transition boundary can look like:

```java
// Pseudocode: adapter layer placed ONLY at legacy bootstrap.
// Ultimate goal is deleting this lookup once callers migrate.
static OrderService createLegacyCompatibleOrderService(
        LegacyRegistry legacy) {

    OrderRepository repository =
            legacy.get(OrderRepository.class);
    ReceiptSender sender =
            legacy.get(ReceiptSender.class);

    return new OrderService(repository, sender);
}
```

This code still performs lookups, but **only at the wiring site**, no longer inside `OrderService`. It is a sensible intermediate step when the entire system's configuration cannot be replaced at once. The final goal is for the root to pick adapters directly or use a DI container confined to the bootstrap boundary.

### 8.1. Avoid changing API and behavior simultaneously without control

If the locator previously let `ReceiptSender` vary per request, switching to a singleton sender changes functionality. Separate **fixed required dependencies** from **dynamically selected strategies** before refactoring.

Similarly, if the old locator instantiated a per-request repository while the new composition root creates a singleton, you may silently alter **scope** even though the code compiles. Build a "before/after" table covering instance counts, creation timing, thread safety, and resource closing authority.

## 9. Scope and lifecycle: two commonly overlooked risks

### 9.1. Do not hold request-scoped instances inside singletons

Suppose `GlobalServices.get(CurrentRequest.class)` previously returned the active request context per execution. Mechanically refactoring it into:

```java
// Wrong if this service is shared application-wide.
final class SharedOrderService {
    private final RequestContext firstRequest;

    SharedOrderService(RequestContext request) {
        this.firstRequest = request;
    }
}
```

**captures one specific request** inside a long-lived service. Subsequent requests may read the first request's data, and the service retains a reference after the request ends.

Fixes, depending on the use case:

- Pass `RequestContext` or required request data **via method parameters**, not singleton fields.
- Instantiate `OrderService` per request if the service genuinely holds per-request state.
- Inject a factory/provider with a request-scope contract to resolve the active-scope instance when framework integration demands it.

`RequestContext` above is an illustrative type. The point is that **constructor injection does not automatically solve scoping**; it makes relationships explicit so designers can audit them.

### 9.2. Resource ownership must move with wiring

Previously the locator/container might have owned `DataSource`, HTTP clients, or connection pools. Once the composition root creates those resources directly, **re-establish who closes them**.

```text
Composition root:
  creates client/pool ---> creates adapter ---> injects into service
       |                                             |
       +-------- owns close() right                  +-- only uses it
```

If multiple services share a repository adapter or HTTP client, individual services **should never call `close()` themselves**. The root or lifecycle manager must stop intake, finish remaining tasks, and close the resources it owns per each library's contract.

Passing dependencies via constructor **does not automatically ensure** clients get closed, make singletons thread-safe, or fix resource leaks already inside an adapter.

### 9.3. Error timing can shift

- With Service Locator, a missing binding might only fail when a rarely executed method runs.
- With constructor injection and eager wiring, missing required dependencies can be caught at startup.
- If the root injects a lazy provider, dependency-creation errors may still surface on first use.

This is a **readiness and failure policy** choice. For essential dependencies, failing early before serving traffic is usually preferred; for optional features, lazy initialization can be reasonable if first-use failure is handled explicitly.

## 10. Anti-patterns when "already migrated to DI"

### 10.1. Injecting the whole container

`CheckoutService(Container container)` followed by `container.get(PaymentGateway.class)` still hides `PaymentGateway`. Fix it to `CheckoutService(PaymentGateway gateway)` when the dependency is fixed.

### 10.2. Stuffing everything into a dependency bag

```java
final class AllDependencies {
    OrderRepository repository;
    ReceiptSender sender;
    Object cache;
    Object logger;
    Object client;
}
```

If every service receives `AllDependencies`, constructors look short while dependency contracts lose precision. Only group **configuration/dependencies** when they form a cohesive concept genuinely belonging to the class's role; never turn that group into a field-backed locator.

### 10.3. Moving `new` from methods to constructors while still instantiating concrete implementations

```java
// Still self-selecting implementations:
OrderService() {
    this.repository = new SqlOrderRepository();
}
```

This illustrative snippet does not move selection responsibility outward. If adapters must swap by environment or test, move creation to the composition root.

### 10.4. Creating interfaces for everything

DI does not require every value object, local algorithm, or collection to have an interface. Use abstractions when they represent a clear-bounded capability/collaborator needing substitution or supporting testing/lifecycle.

### 10.5. Constructors with too many parameters

If after refactoring a service accepts 18 dependencies, the issue may be **excessive responsibilities**. Do not hide everything in `Dependencies` just to shorten the constructor. Check whether the service handles too many use cases and should split into cohesive specialized components.

### 10.6. Deleting the registry while skipping the composition root

If every controller starts calling `new SqlOrderRepository()` and `new SmtpReceiptSender()`, implementation selection remains scattered. DI works best when **creation and wiring are centralized at bootstrap**, while controllers and services simply use provided dependencies.

### 10.7. Breaking dependency cycles by adding a locator

If `A` needs `B` and `B` needs `A`, constructor injection exposes the cycle clearly. Do not hide it behind `get(A.class)` inside a method. Re-examine responsibilities, extract a shared role, or use events/callbacks; choose a factory/provider only when lifecycle or dynamic creation genuinely demands it.

## 11. Before-and-after verification table

| Question | Before with Service Locator | After with explicit DI |
| --- | --- | --- |
| Can you see which dependencies a service needs from its constructor? | Usually not; must search for `get` calls. | Yes; contracts are declared in the constructor. |
| Can you construct the service standalone without booting a global registry? | Hard when lookups sit deep inside methods. | Yes; pass fakes/stubs in unit tests. |
| Are missing required dependencies detected early? | May fail late on rarely run branches. | Can fail fast on instantiation if validated. |
| Who chooses implementations? | A registry configured somewhere potentially unclear. | The composition root and role-specific factories. |
| Did wiring changes accidentally alter scope? | Requires auditing the legacy mechanism. | Requires verifying instances and creation timing. |
| Who closes resources? | Locator/container or ad-hoc code. | Root/lifecycle manager per defined ownership. |
| Do callers know about a framework container? | May know it or pull services from globals. | Callers receive explicit services/ports via constructors. |
| Are tests independent of execution order? | Easily polluted by registry state. | Test object graphs can be constructed fresh per case. |

### 11.1. Tests to keep and add

- **Characterization tests:** confirm critical behavior before altering wiring.
- **Unit tests:** fake repository/sender verifying validation, side-effect order, and error paths.
- **Composition smoke tests:** instantiate the graph under real configurations, checking missing bindings, `null`s, startup cycles, and basic readiness.
- **Integration tests:** SQL, email, queue, or HTTP adapters tested in safe test environments.
- **Scope/lifecycle tests:** two requests do not share each other's state; resources open/close the expected number of times, even on startup or request failure.
- **Regression tests:** callers migrated to the new API no longer access the locator and preserve required behavior.

You cannot see unit tests PASS and conclude the entire production DI configuration is valid. The composition root must be tested as its own component of the application.

## 12. Practice exercise: replacing the locator in a notification system

**Context:** a system has `NotificationService` sending notifications after saving orders. Currently it uses:

```java
// Example code before refactoring.
final class LegacyNotificationService {
    void notifyOrder(String orderId) {
        MessageRepository repository =
                Services.get(MessageRepository.class);
        MessageSender sender =
                Services.get(MessageSender.class);
        repository.save(orderId);
        sender.send(orderId);
    }
}
```

Carry out the following:

1. **Identify hidden dependencies:** list collaborators, lookup timing, and failures possible when the registry lacks a binding.
2. **Design appropriate interfaces:** state whether `MessageRepository` and `MessageSender` are already narrow enough or need adjustment to fit the use case.
3. **Refactor the constructor:** write `NotificationService(MessageRepository repository, MessageSender sender)`, validate `null`, and remove all `Services.get` calls.
4. **Build the composition root:** wire an `InMemoryMessageRepository` and `ConsoleMessageSender` for the demo; show how to swap in real adapters without editing the service.
5. **Write unit tests:** supply a fake repository and spy sender; verify successful save triggers one send, failed save triggers no send, and missing dependencies fail fast.
6. **Handle dynamic channel selection:** if notifications support `EMAIL`, `SMS`, and `PUSH` channels, design a `MessageSenderSelector` using an enum and map. Why shouldn't you inject `Container` to pick the sender?
7. **Analyze scope:** if a sender holds a per-request user token, may that instance be injected into a singleton notification service? Propose how to supply the proper scope.
8. **Plan the migration:** if 40 callers still call `Services.get(NotificationService.class)`, outline how to migrate incrementally via bootstrap entry points/factories before deleting the registry.
9. **Verify operations:** who owns and closes the SMTP/HTTP client? If the sender or repository initializes lazily, does failure timing change?

**Self-check hints:** business classes should accept only the contracts they genuinely need; the root selects implementations and manages lifecycles. A dedicated notification-channel resolver has a narrower contract than a general Service Locator. Fakes/test spies verify usage logic without sending real messages, while integration tests check real adapters. Globally replacing `Services.get` with scattered `new` calls inside controllers is **not** the desired outcome of DI refactoring.

**Key takeaway:** refactoring Service Locator to DI means transferring **the authority to locate and select dependencies** from business classes to the **composition root**. The destination is constructors and factories with **explicit role-based contracts** that can be wired and tested in plain Java. Move step by step, preserve behavior, control scope/lifecycle, and only afterward use a DI container to reduce repetitive wiring—never bring the container back into business logic.
