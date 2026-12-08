# Recognizing Limits When Wiring Code Grows Large and Needs Restructuring

**Manual Dependency Injection (DI)** is the practice where a Java program creates, selects, and passes dependency objects at the **composition root**, rather than delegating that job to a DI container. It is an effective way to understand **Inversion of Control (IoC)**: business classes simply receive and use collaborators, while startup code is responsible for building the object graph.

When an application is small, the composition root might be just a few lines. Once multiple modules, environment configurations, resources with differing lifecycles, and multiple entry points appear, wiring code easily balloons. The real limit to watch for is **the ability to understand, change, and verify the wiring**, rather than a fixed threshold on line count or dependency count.

This lesson in the **Manual DI** chapter helps you spot when wiring code needs restructuring, how to split subgraphs while keeping the composition root clear, how to control scope/lifecycle, and how to decide when a DI container delivers genuine value. All examples use plain Java before moving to a framework.

After this lesson, you will be able to:

- Recognize signals that object creation and dependency wiring code is becoming hard to maintain.
- Distinguish **wiring** objects from **executing business logic** and from **managing resources**.
- Organize wiring code into parts grouped by responsibility without pushing instantiation back into business services.
- Verify configuration paths, creation order, scope, lifecycle, and defects in the graph.
- Use fakes to test services and verify wiring to the extent needed.
- Evaluate when to continue using manual DI and when to consider a DI container.

## 1. How can a small composition root grow large?

Suppose an order-processing application starts with one service and two adapters:

~~~java
OrderRepository orders = new InMemoryOrderRepository();
PaymentGateway payments = new DemoPaymentGateway();
CheckoutService checkout = new CheckoutService(orders, payments);
~~~

Design-wise, this is manual DI: external code creates dependencies and passes them via the constructor. Over time, however, the application may need:

- Per-environment configuration: API endpoints, amount limits, timeouts, retry strategies.
- Adapters for storage, payment, notification, and auditing.
- Resource-sharing objects such as HTTP clients, connection pools, or schedulers.
- Use cases sharing many collaborators, such as checkout, refunds, and reporting.
- Different entry points: command line, HTTP server, batch jobs, event consumers.
- Different object scopes: application-wide, per request, or per job run.

A composition root can turn into code like this. This is a **condensed illustration**; class names are explained in the runnable example later:

~~~java
AppConfig config = new AppConfig("RECEIPT", 500_000);
LocalAuditTrail audit = new LocalAuditTrail();
Clock clock = Clock.systemUTC();

OrderRepository orders = new InMemoryOrderRepository();
PaymentGateway payments = new DemoPaymentGateway(clock, audit);
ReceiptSender receipts =
        new ConsoleReceiptSender(config.receiptPrefix());
AmountRule rule = new MaxAmountRule(config.maxAmountCents());

CheckoutService checkout =
        new CheckoutService(orders, payments, receipts, rule);
// As more use cases are added, the list keeps growing.
~~~

The snippet above is not wrong simply because it is long. Problems emerge when a small change, such as changing how an HTTP client is created, forces edits in multiple places or readers can no longer tell which dependencies are shared, which are created per use, and who is responsible for closing resources.

**Code size is a signal to watch; tight coupling and wiring bugs are the actual problems to solve.**

## 2. Signs that wiring code needs restructuring

| Signal | What may be happening | Consequence |
| --- | --- | --- |
| `main` or bootstrap has hundreds of ungrouped instantiations | Multiple subgraphs are interleaved in one block | Hard to track changes and spot miswiring |
| The same `new Client(...)` block is repeated across entry points | Adapter creation rules are duplicated | Environments easily end up with different config and lifecycles |
| A business service starts calling `new Repository(...)` or reading env vars | Wiring code has leaked into business logic | Tests struggle to isolate infrastructure and swap adapters |
| `if (env...)` conditionals appear scattered across many classes | Implementation selection decisions are decentralized | Hard to ensure every environment wires consistent contracts |
| A closeable dependency has no clear creator or closer | Resource ownership is implicit | Risk of resource leaks or closing a shared object |
| Multiple scopes exist, yet one object gets reused everywhere | Lifecycle chosen out of convenience | State leaks across requests or concurrency bugs |
| Missing dependency errors appear only in rare business paths | Graph is not verified at startup | Failures happen late and are hard to trace |
| Unit testing requires booting the whole application | Object creation boundaries are too rigid | Slow tests, hard to inject fakes, hard to isolate failures |
| A dependency cycle forces setter or field “late wiring” | Responsibility boundaries between services are unclear | Objects may be unready or hard to reason about |

To decide whether refactoring is needed, try answering these concrete questions:

1. If you swap the `PaymentGateway` implementation, how many wiring points must change?
2. If you add a collaborator to `CheckoutService`, which entry points need updating?
3. Can you look at the composition root and tell who creates, owns, and closes shared clients?
4. Can you instantiate `CheckoutService` in isolation with fakes in plain Java?
5. If initialization fails halfway through, how are previously created resources handled?

When the answers become hard to pin down, the wiring code needs restructuring even if the program still compiles.

## 3. Preserving composition root boundaries when splitting code

The **composition root** is the logical boundary where the program picks implementations, constructs the object graph, and hands ready objects to the execution flow. A composition root **does not have to be a single long method**; it can invoke subgraph-building functions located in helper classes.

A commonly useful structure separates:

1. **Validated configuration:** values needed to choose and create dependencies.
2. **Infrastructure assembly:** builds adapters and shared infrastructure dependencies.
3. **Application assembly:** wires adapters into services/use cases.
4. **Application runtime:** holds entry-point objects and ownership of closeable resources.

~~~mermaid
flowchart TB
    Entry["main / bootstrap"] --> Config["AppConfig: validated configuration"]
    Entry --> Resources["Shared resources"]
    Config --> Infra["InfrastructureAssembly"]
    Resources --> Infra
    Infra --> Graph["InfrastructureGraph: adapters"]
    Config --> App["ApplicationAssembly"]
    Graph --> App
    App --> Service["CheckoutService"]
    Entry --> Runtime["AppRuntime: holds service and closes resources"]
    Service --> Runtime
    Resources --> Runtime
~~~

Meaning of this division:

- **The entry point** still presents the overall picture of assembly; it can call several small assembly functions.
- **Assembly** only knows how to create and wire dependencies. It should not process orders, compute prices, or execute use cases.
- **Business services** receive collaborators via constructors. They know nothing about containers, assembly, or startup config paths.
- **The runtime/lifecycle owner** releases application-owned resources when their corresponding lifecycle ends.

An assembly class can simply be a collection of static methods. You do not need to invent a custom mini-framework, a global service locator, or a swarm of factory interfaces just to wrap every `new` operator.

## 4. Java 17 example: splitting a wiring graph into two groups

The following example keeps the application small while simulating multiple kinds of dependencies: an order repository, payment gateway, receipt sender, amount limit rule, clock, and audit trail. The goal is to **observe the wiring structure**. Adapters only simulate using memory and console—no real charges or emails occur.

Save the entire snippet in `Main.java` and run on Java 17 or later.

~~~java
import java.time.Clock;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

// Configuration validated at the initialization boundary.
record AppConfig(String receiptPrefix, long maxAmountCents) {
    AppConfig {
        if (receiptPrefix == null || receiptPrefix.isBlank()) {
            throw new IllegalArgumentException("Receipt prefix is required");
        }
        if (maxAmountCents <= 0) {
            throw new IllegalArgumentException("Maximum must be positive");
        }
    }
}

record Order(String id, long amountCents) {
    Order {
        if (id == null || id.isBlank() || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String reference) {}

// Contracts required by business logic.
interface OrderRepository {
    void save(Order order);
}

interface PaymentGateway {
    Receipt charge(Order order);
}

interface ReceiptSender {
    void send(Order order, Receipt receipt);
}

interface AmountRule {
    void validate(Order order);
}

final class MaxAmountRule implements AmountRule {
    private final long maximum;

    MaxAmountRule(long maximum) {
        if (maximum <= 0) {
            throw new IllegalArgumentException("Invalid maximum");
        }
        this.maximum = maximum;
    }

    @Override
    public void validate(Order order) {
        if (order.amountCents() > maximum) {
            throw new IllegalArgumentException("Order amount too large");
        }
    }
}

// Illustrative resource: must close when the application shuts down.
final class LocalAuditTrail implements AutoCloseable {
    private boolean closed;

    void record(String message) {
        if (closed) {
            throw new IllegalStateException("Audit trail is closed");
        }
        System.out.println("AUDIT: " + message);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("AUDIT CLOSED");
        }
    }
}

// Concrete adapters belonging to the infrastructure group.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        if (orders.putIfAbsent(order.id(), order) != null) {
            throw new IllegalStateException("Duplicate order: " + order.id());
        }
    }
}

final class DemoPaymentGateway implements PaymentGateway {
    private final Clock clock;
    private final LocalAuditTrail audit;

    DemoPaymentGateway(Clock clock, LocalAuditTrail audit) {
        this.clock = Objects.requireNonNull(clock);
        this.audit = Objects.requireNonNull(audit);
    }

    @Override
    public Receipt charge(Order order) {
        audit.record("Simulated charge for " + order.id());
        return new Receipt(
                "DEMO-" + order.id() + "-"
                        + clock.instant().getEpochSecond());
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    private final String prefix;

    ConsoleReceiptSender(String prefix) {
        this.prefix = Objects.requireNonNull(prefix);
    }

    @Override
    public void send(Order order, Receipt receipt) {
        System.out.println(
                prefix + ": " + order.id() + " / " + receipt.reference());
    }
}

// Use case accepts collaborators; does not build object graph itself.
final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final ReceiptSender receipts;
    private final AmountRule amountRule;

    CheckoutService(
            OrderRepository orders,
            PaymentGateway payments,
            ReceiptSender receipts,
            AmountRule amountRule) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
        this.receipts = Objects.requireNonNull(receipts);
        this.amountRule = Objects.requireNonNull(amountRule);
    }

    Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");
        amountRule.validate(order);

        Receipt receipt = payments.charge(order);
        orders.save(order);
        receipts.send(order, receipt);
        return receipt;
    }
}

// A group of pre-created adapters, used only within the assembly layer.
record InfrastructureGraph(
        OrderRepository orders,
        PaymentGateway payments,
        ReceiptSender receipts) {}

// Infrastructure assembly: builds dependencies belonging to the same group.
final class InfrastructureAssembly {
    static InfrastructureGraph build(
            AppConfig config,
            Clock clock,
            LocalAuditTrail audit) {
        OrderRepository orders = new InMemoryOrderRepository();
        PaymentGateway payments = new DemoPaymentGateway(clock, audit);
        ReceiptSender receipts =
                new ConsoleReceiptSender(config.receiptPrefix());
        return new InfrastructureGraph(orders, payments, receipts);
    }
}

// Application assembly: connects adapters to the use case.
final class ApplicationAssembly {
    static CheckoutService build(
            AppConfig config,
            InfrastructureGraph infrastructure) {
        AmountRule rule = new MaxAmountRule(config.maxAmountCents());

        return new CheckoutService(
                infrastructure.orders(),
                infrastructure.payments(),
                infrastructure.receipts(),
                rule);
    }
}

// Runtime holds ownership of resources created during bootstrap.
record AppRuntime(
        CheckoutService checkout,
        LocalAuditTrail audit) implements AutoCloseable {
    @Override
    public void close() {
        audit.close();
    }
}

// Composition root: maintains an overall view of the assembly process.
public class Main {
    static AppRuntime assemble(AppConfig config) {
        Objects.requireNonNull(config, "config");
        LocalAuditTrail audit = new LocalAuditTrail();

        try {
            InfrastructureGraph infrastructure =
                    InfrastructureAssembly.build(
                            config, Clock.systemUTC(), audit);

            CheckoutService checkout =
                    ApplicationAssembly.build(config, infrastructure);

            return new AppRuntime(checkout, audit);
        } catch (RuntimeException | Error failure) {
            // If bootstrap fails, do not leave newly created resources behind.
            audit.close();
            throw failure;
        }
    }

    public static void main(String[] args) {
        AppConfig config = new AppConfig("RECEIPT", 500_000);

        try (AppRuntime runtime = assemble(config)) {
            runtime.checkout().checkout(new Order("ORD-01", 125_000));
        }
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Sample output (the timestamp in the receipt code varies with execution time):

~~~text
AUDIT: Simulated charge for ORD-01
RECEIPT: ORD-01 / DEMO-ORD-01-<epoch-second>
AUDIT CLOSED
~~~

In this lesson, `LocalAuditTrail` merely prints to the console and tracks closed state so lifecycle is easy to observe. Real systems may own file writers, HTTP clients, thread pools, or connection pools; each resource type needs its own closing policy.

### Why is this design easier to extend?

**Main** simply presents the high-level flow: obtain config, acquire audit resource, build infrastructure graph, build use case, and place it into runtime. **InfrastructureAssembly** centralizes adapter creation. **ApplicationAssembly** centralizes wiring adapters to policies/use cases. `CheckoutService` still knows only the `OrderRepository`, `PaymentGateway`, `ReceiptSender`, and `AmountRule` interfaces.

Suppose later there is an `HttpPaymentGateway` needing an HTTP client and timeout. The change stays within building the payment adapter and its related configuration. As long as the `PaymentGateway` contract does not change, `CheckoutService` logic does not need to know how the HTTP client is created.

This illustrates the **Dependency Inversion Principle (DIP)**: business code depends on abstractions, while adapters and assembly code depend on the types needed to provide those abstractions. **DI** is passing objects through constructors. Splitting assembly into groups merely reorganizes the composition root's job without introducing a new business layer.

## 5. How to split wiring groups without creating a “mini-framework”

There are many valid ways to organize assembly. Pick the simplest level that fits the actual rate of change.

| Scale and situation | Organization style | When is it enough? |
| --- | --- | --- |
| App with a few dependencies | One `main` and clear constructors | Reading once reveals the whole graph |
| Some repeating subgraphs | Methods like `createStorage(...)`, `createPayment(...)` | Naming steps makes the sequence easy to read |
| Multiple infrastructure and use case groups | `InfrastructureAssembly`, `ApplicationAssembly`, or group factories | Parts have distinct responsibilities and configs |
| Multiple entry points sharing adapters | Reusable assembly functions with a separate composition root per entry point | Avoid duplicating client creation and lifecycle rules |
| Many scopes, providers, and implementation selection rules | Consider a DI container after understanding graphs and contracts | Manual wiring cost outweighs direct control benefits |

A rule to avoid over-engineering: **split along genuinely related dependency groups**, such as payment or storage, rather than forcing a separate factory for every class.

Assembly functions should have **explicit inputs**: required configuration, shared resources, or already-created ports. Do not pull data from global singletons or static variables that can change over time, as that merely moves the confusion elsewhere.

### The composition root must still remain a clear logical boundary

After splitting code, do not let business services call `InfrastructureAssembly.build(...)` themselves. If that happens, dependency creation sneaks back into use-case execution code and defeats IoC.

Nor should you create a global `Factory.get("payment")` for services to look up dependencies themselves:

~~~java
// Discouraged inside business services.
PaymentGateway gateway =
        (PaymentGateway) GlobalServices.get("paymentGateway");
~~~

That **service locator** style hides dependencies from the constructor, relies on string keys and casts, and forces the service to know the lookup mechanism. When a dependency is needed, declare it in the constructor and let the composition root adjust wiring.

Legitimate factories still have a place: for example, an **explicitly constructor-injected factory** to create short-lived objects from runtime data. That is a different need from the entire application querying a global service store.

## 6. Organizing configuration alongside wiring code

When multiple environments exist (development, test, production), adapter selection logic and configuration values easily get scattered. A clean pattern is:

1. Read configuration sources at the startup boundary.
2. Parse them into meaningful types, such as `AppConfig` holding a money limit as `long`.
3. Validate required values as early as possible.
4. Pass only the configuration that each assembly part actually needs.
5. Use configuration to **choose implementations** at the composition root, rather than letting services guess the environment.

Example for payment infrastructure:

~~~java
// Illustrative selection at the composition root; types are hypothetical.
PaymentGateway payment =
        config.useSandbox()
            ? new SandboxPaymentGateway(config.sandboxEndpoint())
            : new RealPaymentGateway(
                    sharedHttpClient, config.productionEndpoint());
~~~

This snippet is not a standalone Java program; it illustrates the proper place for adapter selection decisions. Do not put the selection expression inside `CheckoutService`, because that is an environment wiring policy, not an order-processing rule.

**Avoid turning config into a “god dependency.”** If an adapter only needs a timeout, passing the value directly or an adapter-specific config can be cleaner than passing a huge `AppConfig` that grants the adapter access to dozens of unrelated settings.

### Verifying the graph before serving requests

A composition root should catch errors determinable at startup early:

- Required config is blank or out of valid range.
- Missing implementation for a required dependency.
- Constructor dependency cycles or initialization branches that cannot complete.
- Shared resource provided is incompatible with the consumer's lifecycle.
- Adapter fails to construct due to bad configuration.

Not every application must proactively connect to every external system during bootstrap. Deciding between eager and lazy connectivity checks depends on availability and operational needs. However, invariants verifiable in plain Java such as `null`, invalid values, and missing config should be checked before handing the object graph over to business flows.

## 7. Scope and lifecycle grow critical when the graph scales

One of the strongest reasons to reorganize wiring is **losing track of how long each object lives**.

| Scope | Example | Risk when miswired |
| --- | --- | --- |
| **Application-wide** | Request-stateless clients, immutable config | If not thread-safe, requests can interfere with one another |
| **Per request** | Auth info or state for a single call | If injected into a singleton, request data can be retained too long |
| **Per task** | Result accumulator for a single job | If accidentally shared, tasks write into each other's state |
| **Closeable resources** | Writers, pools, clients, schedulers | Without a clear owner, easily leaked or closed prematurely |

In the runnable example, `Main.assemble` creates one `LocalAuditTrail`, uses it to build the payment adapter, and returns `AppRuntime` holding closing authority. `CheckoutService` is given the gateway to use, yet is not responsible for calling `audit.close()`.

If bootstrap encounters an error after a resource is created, the `catch` block closes the resource before rethrowing. In applications with many resources, you can use a structure managing closing in reverse order of creation, or intentionally composed `AutoCloseable` classes. Never create a resource and abandon it when a subsequent constructor throws an exception.

**Not every injected object should be shared.** For instance, `InMemoryOrderRepository` in the lesson holds a `HashMap`; the illustrative console program runs sequentially, yet is not designed safe for a multithreaded server. The composition root must pick implementations and scopes compatible with how objects will be used.

### Beware short-lived dependencies inside long-lived objects

Suppose a singleton service stores a single request's `RequestContext` in a field. Once the request finishes, that object may still hold stale data or serve the wrong request. Instead of calling `new RequestContext()` inside the service as a workaround, design the right boundary: pass `RequestContext` into each method when it is per-call data, or inject an explicit factory/provider when scoped object creation is needed.

A DI container can assist with these scopes, yet automatic wiring by a container **does not guarantee** that the chosen scope is valid for business logic or thread safety.

## 8. Testing with explicit substitution points

When splitting assembly, we want to preserve two independent testing capabilities:

- **Business tests:** instantiate services with fakes, without starting networks, databases, or the full application runtime.
- **Wiring checks:** ensure entry points build the expected graph and resources are managed properly. This can be a smoke test or integration test where appropriate.

In the example, `ApplicationAssembly.build` takes `InfrastructureGraph` containing interfaces. We can supply fakes without creating `LocalAuditTrail` or calling `InfrastructureAssembly`.

Save the following into `CheckoutWiringTest.java` in the same directory as `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.List;

public class CheckoutWiringTest {
    public static void main(String[] args) {
        List<String> calls = new ArrayList<>();

        OrderRepository orders =
                order -> calls.add("save:" + order.id());

        PaymentGateway payments = order -> {
            calls.add("charge:" + order.id());
            return new Receipt("TEST-" + order.id());
        };

        ReceiptSender receipts = (order, receipt) ->
                calls.add("receipt:" + receipt.reference());

        InfrastructureGraph fakes =
                new InfrastructureGraph(orders, payments, receipts);

        CheckoutService checkout = ApplicationAssembly.build(
                new AppConfig("TEST", 100_000), fakes);

        checkout.checkout(new Order("T-01", 50_000));

        List<String> expected = List.of(
                "charge:T-01",
                "save:T-01",
                "receipt:TEST-T-01");

        if (!calls.equals(expected)) {
            throw new AssertionError("Unexpected call order: " + calls);
        }

        boolean rejected = false;
        try {
            checkout.checkout(new Order("T-02", 120_000));
        } catch (IllegalArgumentException expectedError) {
            rejected = true;
        }

        if (!rejected || !calls.equals(expected)) {
            throw new AssertionError(
                    "Invalid amount must be rejected before dependencies");
        }

        System.out.println("PASS");
    }
}
~~~

Run:

~~~bash
javac Main.java CheckoutWiringTest.java
java CheckoutWiringTest
~~~

Expected output: `PASS`.

The test verifies that the service invokes its three collaborators in the right order and triggers no side effects when the amount exceeds the limit. **This is a business test using fakes**, not proof that real gateways, databases, or runtime work properly.

At the wiring smoke-test level, another option is calling `Main.assemble(config)` inside `try-with-resources`, verifying `AppRuntime` has a usable service, and testing resource closing behavior as needed. That test does not need to repeat every business rule already tested with fakes.

## 9. Changes that easily make the graph complex again

### 9.1. Dependency cycle between two services

~~~text
OrderService -> PaymentService -> OrderService
~~~

If two services require each other in their constructors, the composition root has no straightforward build sequence. Using setter/field injection after creation can conceal an object in an unready state.

The usual fix is to revisit responsibilities: extract a smaller contract, move coordination up into a higher-level use case, or pass needed data via method parameters. Do not automatically choose “inject later” just to make the graph compile.

### 9.2. Repeating the same decision across multiple entry points

If both an HTTP server and a batch job build `DemoPaymentGateway` with the same clock, audit, retry, and configuration, move the adapter-building rule into an assembly called by **both respective composition roots**. Each entry point must still decide the lifecycle of the resources it owns.

### 9.3. A factory turning into a service locator

If a factory creates every object, returns `Object` by string key, and is called arbitrarily from business logic, it obscures dependencies. A good factory should have strongly typed inputs/outputs and be called at the assembly boundary or injected as a concrete object-creation contract.

### 9.4. Startup code executing business logic

The composition root should not charge payments, save orders, or decide order acceptance rules itself. In the example, `Main` may invoke `runtime.checkout().checkout(...)` to run the console app, while amount-limit rules and collaborator call ordering remain inside `CheckoutService`.

### 9.5. Adding an abstraction layer for every `new` operator

A factory that merely wraps `return new Foo()` without carrying creation rules or needed substitutability forces readers to jump across many files. Extract only when there is a **meaningful wiring concept** worth naming: a resource group, selection policy, scope/lifecycle, or shared configuration.

## 10. Should you switch to a DI container?

Large wiring code **does not automatically mean a DI container is required**. A plain Java program with sensibly split assemblies can remain easy to understand, easy to test, and perfectly sufficient in production.

| Keep manual DI when... | Consider a DI container when... |
| --- | --- |
| The graph is small enough or splits cleanly into clear groups | There are many graphs, scopes, and repetitive wiring rules |
| Step-by-step creation and lifecycle need to stay crystal clear | You need a unified mechanism for lifecycle, configuration, and implementation selection |
| Entry points are few and change infrequently | Multiple entry points/plugins/modules share complex wiring rules |
| Tests construct collaborators via constructors trivially | Writing manual wiring takes significant maintenance effort |
| You prefer avoiding framework dependencies in bootstrap | The team already uses a suitable DI container with clear operational practices |

A container can provide registration, resolution, scope, and lifecycle, yet **it does not design business contracts for you**. A service directly coupled to concrete implementation classes remains tightly coupled even when instantiated by a container. Nor can a container automatically fix flawed dependency cycles, transaction consistency, or thread safety.

A safe migration path is keeping **explicit constructors** and **business interfaces**, then replacing the wiring portion at the composition root with container configuration. That way, plain Java unit tests with fakes continue to run cleanly.

## 11. Workflow for refactoring from an overly long `main`

1. **Draw the current dependency graph.** Note objects, “needs dependency” edges, configuration sources, and shared objects.
2. **Pull misplaced business code out of bootstrap.** Move business rules and use-case behaviors back into business classes; keep bootstrap for selecting and connecting objects.
3. **Identify ownership and scope.** Mark closeable resources, shared objects, and objects that should only live per request/task.
4. **Name the subgraphs.** Extract a few assembly functions around meaningful responsibility groups, such as `buildPaymentInfrastructure(...)` or `buildOrderApplication(...)`.
5. **Pass explicit inputs.** Supply typed config, interfaces, or shared resources via parameters; avoid global registries, implicit config, or mutable singletons.
6. **Keep the entry point readable.** From `main`, a reader should see the group creation order, how they connect, and which objects run or close.
7. **Test by boundary.** Test services with fakes; verify key wiring choices and lifecycles with appropriate smoke/integration tests.
8. **Reassess complexity.** If wiring still consumes significant effort, evaluate a container based on actual needs for scope, lifecycle, and registration.

Do not measure only line counts before and after refactoring. A good outcome should also reduce the number of places needing edits when swapping an adapter, clarify resource ownership, and preserve independent testing of use cases.

## 12. Self-check questions

**Scenario A:** An application has 40 dependencies, yet all are constructed in one readable bootstrap with no duplication, and resources close properly. Is switching to a container mandatory?

**No.** Size is merely an observation signal; if the code stays clear, independently testable, and low-risk to change, manual DI remains a valid choice.

**Scenario B:** After splitting assembly, `CheckoutService` calls `InfrastructureAssembly.build(...)` itself when handling a request. Has the split achieved its goal?

**No.** The business service once again knows how to build dependencies. Create dependencies at the composition root and pass them via the constructor, or inject an explicitly contracted factory if per-request creation is needed.

**Scenario C:** `ApplicationAssembly` creates a shared object holding the latest request's state and passes it to every `CheckoutService`. What needs re-examining?

Examine **scope** and **thread safety**. If state belongs to individual requests, do not share one instance across all requests. Define an appropriate state boundary or object-provisioning mechanism.

**Scenario D:** An `HttpClient` is created at the composition root and passed to multiple adapters. The first adapter calls `close()` after handling a request. Is there a problem?

**Likely yes.** If the client is owned by the application runtime and shared, a consuming adapter should not close it unilaterally. Ownership and end-of-lifecycle rules must be enforced at the wiring level.

**Scenario E:** A team finds itself creating dozens of tiny factories, each wrapping a single `new`, while use cases still directly import technical adapters. What should be fixed first?

Revisit **dependency direction** and the contracts the use cases need. Wrapping `new` inside factories does not by itself resolve infrastructure coupling or clarify responsibilities.

## Key Takeaways

The real limit of **manual DI** appears when **wiring code becomes hard to understand, hard to change, hard to test, or hard to lifecycle-manage**. Keep the composition root as a logical boundary, split subgraphs by responsibility, pass typed config and dependencies via constructors, and explicitly define who creates and closes resources. As scope rules, configuration, and implementation choices grow, a DI container can cut wiring effort; the foundation remains clear contracts and a well-designed object graph.
