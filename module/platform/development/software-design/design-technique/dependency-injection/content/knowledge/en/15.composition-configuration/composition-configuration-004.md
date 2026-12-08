# Conditional Configuration, Optional Features, and Graph Clarity

## Learning Objectives

After this lesson, you will be able to:

- Explain **conditional composition**: creating and wiring different implementations based on configuration while keeping consumer dependencies transparent.
- Distinguish **optional features** from **optional dependencies**; choose among a no-op implementation, `Optional`, a factory, or a policy based on actual needs.
- Validate configuration **right at the composition root**, avoiding creating a graph missing dependencies or holding an unready object.
- Draw the two **actual instance graphs** corresponding to two configuration branches, rather than looking only at `if` statements in code.
- Distinguish **startup-time** selection from decisions based on **per-request** data or flags changed at runtime.
- Practice constructor injection, composition roots, scope/lifecycle management, and testing each branch in plain Java before using a DI container.

This lesson belongs to the **Composition Configuration** chapter in the **Dependency Injection (DI)** and **Inversion of Control (IoC)** module. The overarching idea of DI is separating **using dependencies** from **creating and wiring them**. When a component can be toggled on or off, this separation should remain consistent: **the consumer uses the contract, while the composition root decides which implementation exists in the graph at startup**.

## 1. What Does Conditional Configuration Change?

Suppose an application has an order checkout feature. Two capabilities are **mandatory**:

1. `PaymentGateway`: processes payment.
2. `OrderRepository`: stores the paid order state.

The system also has an **optional** feature: sending a receipt after successful payment. In a test environment, printing receipts to the console may be enabled; in another configuration, this feature is turned off completely.

Name the configuration `ReceiptMode`:

| Configuration Mode | Wiring Result | Observed Behavior |
| --- | --- | --- |
| `CONSOLE` | Inject `ConsoleReceiptNotifier` into checkout | After payment, the program prints a simulated receipt. |
| `DISABLED` | Inject `NoOpReceiptNotifier` into checkout | Pays and updates state as usual; skips sending a receipt. |

The key point is that **`CheckoutService` does not need `if (config.receiptMode == ...)`**, nor does it know how `ConsoleReceiptNotifier` or `NoOpReceiptNotifier` is instantiated.

In both configurations, `CheckoutService`'s constructor keeps the same contract:

```java
CheckoutService(OrderRepository orders,
                PaymentGateway payments,
                ReceiptNotifier receipts)
```

`ReceiptNotifier` remains a **mandatory object dependency under this design**; *the receipt-sending behavior* is what can be enabled/disabled. When disabled, a valid implementation performs **no side effects**. Expressing it this way differs from injecting `null` or instantiating a service while missing a constructor parameter.

### Distinguishing Three Decision Layers

| Layer | Responsibility | Example |
| --- | --- | --- |
| **Startup configuration** | Describes which features the environment wants enabled | `--receipt=console` or `--receipt=off`. |
| **Composition root** | Validates configuration, creates the right implementation, wires the object graph | Chooses `ConsoleReceiptNotifier` or `NoOpReceiptNotifier`. |
| **Business consumer** | Calls the injected contract and executes the business flow | `receipts.notifyPaid(order)`. |

Conditional dependency wiring is not an invitation to push every configuration flag into every service. If business logic does not need to know *why* an implementation was chosen, it does not need to know the flag used to choose it.

## 2. Both Object Graphs Must Be Easy to Read

Edge convention `A → B`: **A uses B**. In the configuration with receipts enabled:

```mermaid
flowchart LR
    C["checkout : CheckoutService"] -->|orders| O["orders : InMemoryOrderRepository"]
    C -->|payments| P["payments : DemoPaymentGateway"]
    C -->|receipts| R["receipts : ConsoleReceiptNotifier"]
```

When configuration disables receipts:

```mermaid
flowchart LR
    C["checkout : CheckoutService"] -->|orders| O["orders : InMemoryOrderRepository"]
    C -->|payments| P["payments : DemoPaymentGateway"]
    C -->|receipts| N["receipts : NoOpReceiptNotifier"]
```

Both graphs have the **same edge structure** and the same constructor dependency types. They differ at the **implementation node** corresponding to `ReceiptNotifier`. In this example, `CheckoutService` does not perform dependency lookups, does not call `new`, and does not handle `null`.

The composition root can be pictured as the creation and wiring zone outside the usage graph:

```mermaid
flowchart TB
    CFG["AppConfig: ReceiptMode"] --> ROOT["ApplicationComposition.compose(...)"]
    ROOT -->|always creates/supplies| ORD["OrderRepository"]
    ROOT -->|always creates/supplies| PAY["PaymentGateway"]
    ROOT -->|CONSOLE| REAL["ConsoleReceiptNotifier"]
    ROOT -->|DISABLED| NOOP["NoOpReceiptNotifier"]
    ORD --> USE["CheckoutService"]
    PAY --> USE
    REAL -.->|one branch selected| USE
    NOOP -.->|one branch selected| USE
```

The combined diagram shows the **possible wiring branches**; it does not mean both `ConsoleReceiptNotifier` and `NoOpReceiptNotifier` are injected into the service at the same time. At runtime, only **one** implementation is chosen in this example.

## 3. Plain Java Example: Configuration Selected at the Composition Root

The program below only simulates payment, stores state in memory, and prints receipts to the console. It **does not charge real money or send real emails**. The application requires an explicit command-line argument to avoid silently toggling features due to missing configuration.

Save the entire code below into **`Main.java`** (JDK 8 or higher):

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

enum ReceiptMode {
    CONSOLE, DISABLED
}

// Immutable configuration for one application startup.
final class AppConfig {
    final ReceiptMode receiptMode;

    AppConfig(ReceiptMode receiptMode) {
        this.receiptMode = Objects.requireNonNull(receiptMode, "receiptMode");
    }

    static AppConfig fromArgs(String[] args) {
        Objects.requireNonNull(args, "args");
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Requires one argument: --receipt=console or --receipt=off");
        }
        if ("--receipt=console".equals(args[0])) {
            return new AppConfig(ReceiptMode.CONSOLE);
        }
        if ("--receipt=off".equals(args[0])) {
            return new AppConfig(ReceiptMode.DISABLED);
        }
        throw new IllegalArgumentException(
                "Unsupported mode: " + args[0]);
    }
}

// Data for one order; not a container dependency.
final class Order {
    final String id;
    final String email;
    final long amountVnd;

    Order(String id, String email, long amountVnd) {
        this.id = Objects.requireNonNull(id, "id");
        this.email = Objects.requireNonNull(email, "email");
        if (id.trim().isEmpty() || email.trim().isEmpty()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid order details");
        }
        this.amountVnd = amountVnd;
    }
}

// Contracts required by checkout.
interface PaymentGateway {
    boolean charge(Order order);
}

interface OrderRepository {
    void markPaid(Order order);
}

interface ReceiptNotifier {
    void notifyPaid(Order order);
}

// Simulated provider; does not perform real payment.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(Order order) {
        System.out.println("[DEMO] Charged " + order.amountVnd
                + " VND for " + order.id);
        return true;
    }
}

// Simulated provider; does not access a database.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Boolean> paid = new HashMap<>();

    @Override
    public void markPaid(Order order) {
        paid.put(order.id, true);
        System.out.println("[DEMO] PAID " + order.id);
    }

    boolean isPaid(String orderId) {
        return Boolean.TRUE.equals(paid.get(orderId));
    }
}

// Implementation when the receipt feature is enabled.
final class ConsoleReceiptNotifier implements ReceiptNotifier {
    @Override
    public void notifyPaid(Order order) {
        System.out.println("[DEMO] Receipt sent to " + order.email
                + " for " + order.id);
    }
}

// Implementation with valid contract but intentionally no side effects.
final class NoOpReceiptNotifier implements ReceiptNotifier {
    @Override
    public void notifyPaid(Order order) {
        Objects.requireNonNull(order, "order");
        // Feature disabled: do not send.
    }
}

// Consumer uses only contracts; does not hold AppConfig/Container.
final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final ReceiptNotifier receipts;

    CheckoutService(OrderRepository orders, PaymentGateway payments,
                    ReceiptNotifier receipts) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.payments = Objects.requireNonNull(payments, "payments");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
    }

    boolean checkout(Order order) {
        Objects.requireNonNull(order, "order");
        if (!payments.charge(order)) {
            return false;
        }
        orders.markPaid(order);
        receipts.notifyPaid(order);
        return true;
    }
}

// Composition root: conditionals live here, not inside CheckoutService.
final class ApplicationComposition {
    private ApplicationComposition() {}

    static CheckoutService compose(
            AppConfig config,
            OrderRepository orders,
            PaymentGateway payments,
            Supplier<? extends ReceiptNotifier> enabledNotifierProvider) {
        Objects.requireNonNull(config, "config");
        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(payments, "payments");

        ReceiptNotifier notifier;
        switch (config.receiptMode) {
            case CONSOLE:
                // Create the enabled implementation only when this branch is selected.
                notifier = Objects.requireNonNull(
                        Objects.requireNonNull(enabledNotifierProvider,
                                "enabledNotifierProvider").get(),
                        "enabledNotifierProvider returned null");
                break;
            case DISABLED:
                notifier = new NoOpReceiptNotifier();
                break;
            default:
                throw new IllegalArgumentException(
                        "Unsupported mode: " + config.receiptMode);
        }

        return new CheckoutService(orders, payments, notifier);
    }
}

public class Main {
    public static void main(String[] args) {
        // Invalid/extra/missing arguments are rejected right at startup.
        AppConfig config = AppConfig.fromArgs(args);

        InMemoryOrderRepository orders = new InMemoryOrderRepository();
        PaymentGateway payments = new DemoPaymentGateway();
        CheckoutService checkout = ApplicationComposition.compose(
                config, orders, payments, ConsoleReceiptNotifier::new);

        Order sample = new Order("DH-401", "khach@example.com", 120_000L);
        boolean success = checkout.checkout(sample);
        System.out.println("Checkout paid: " + success);
        System.out.println("Repository paid: " + orders.isPaid(sample.id));
    }
}
```

### Run Both Configurations

```bash
javac -encoding UTF-8 Main.java
java Main --receipt=console
java Main --receipt=off
```

With **`--receipt=console`**, expected output:

```text
[DEMO] Charged 120000 VND for DH-401
[DEMO] PAID DH-401
[DEMO] Receipt sent to khach@example.com for DH-401
Checkout paid: true
Repository paid: true
```

With **`--receipt=off`**, expected output:

```text
[DEMO] Charged 120000 VND for DH-401
[DEMO] PAID DH-401
Checkout paid: true
Repository paid: true
```

The two outputs differ only in **the effect of the receipt step**. The business code `CheckoutService.checkout(...)` does not change. When an invalid argument is passed, such as `--receipt=maybe`, `AppConfig.fromArgs` throws `IllegalArgumentException` instead of silently picking a branch.

### Notable Points in the Code

| Location | Decision | Significance for DI |
| --- | --- | --- |
| `AppConfig.fromArgs` | Accepts only supported modes | Detects invalid configuration before running business logic. |
| `ApplicationComposition.compose` | Selects the `ReceiptNotifier` implementation | **Conditional wiring** resides at the assembly boundary. |
| `ConsoleReceiptNotifier::new` | Provides the ability to construct the enabled implementation | Avoids prematurely creating resources for disabled branches. |
| `new NoOpReceiptNotifier()` | Provides intentional no-op behavior | Service constructor still receives a non-null dependency. |
| `new CheckoutService(...)` | Accepts exactly three mandatory dependencies | Consumer is valid immediately upon instantiation. |
| `checkout.checkout(sample)` | Uses contracts of the selected dependencies | Service knows neither configuration nor container APIs. |

`Supplier<? extends ReceiptNotifier>` is merely a **narrowly typed factory** to supply `ReceiptNotifier` when needed. It is not a general service-resolution API like `container.resolve(Class<T>)`. In the demo code, the supplier creates `ConsoleReceiptNotifier` with no external resources. With a real implementation, the factory might receive clients/connections already configured at bootstrap and requires a clear ownership contract.

## 4. No-Op vs. `Optional`: Choosing by Contract Meaning

Not every optional capability should use a no-op, and not every potentially absent dependency should be represented with `null`.

### 4.1. When No-Op Is a Reasonable Choice

A no-op is appropriate when:

- The component provides **auxiliary side effects**, such as demo output, optional metrics recording, or notifications that can be turned off on demand.
- The consumer **does not need a return value** from that action to decide the primary outcome.
- Skipping the action is **explicitly allowed** by the business contract and system users.
- The API can express doing nothing while still upholding required input preconditions.

For example, `ReceiptNotifier.notifyPaid(order)` returns `void`. `NoOpReceiptNotifier` preserves the signature and is substitutable in **the exact configuration that allows disabling it**.

However, **do not use a no-op to hide failures** in mandatory capabilities: payments, access authorization, mandatory audit logging, or data durability. A `NoOpPaymentGateway` that silently skips charging and returns success **violates business semantics**. If a mandatory capability cannot be initialized, the application should refuse to start or reject the operation per contract.

### 4.2. When `Optional<Dependency>` Is Clearer

There are cases where the consumer **needs to know whether a feature exists** to decide its processing flow—for example, displaying an "Export PDF" button only if a PDF exporter is actually available. In such cases, representing an optional dependency via an explicit API can make sense:

```java
import java.util.Objects;
import java.util.Optional;

interface PdfExporter {
    byte[] export(String content);
}

final class DocumentFacade {
    private final Optional<PdfExporter> exporter;

    DocumentFacade(Optional<PdfExporter> exporter) {
        this.exporter = Objects.requireNonNull(exporter, "exporter");
    }

    boolean canExportPdf() {
        return exporter.isPresent();
    }
}
```

This is an **independent** example from `Main.java` above. `Optional` expresses **meaningful absence**; `DocumentFacade` needs to observe it to advertise capability. You should not wrap **every mandatory dependency** in `Optional` just to avoid startup wiring errors. Nor should you use `Optional` to replace `ReceiptNotifier` if sprinkling `ifPresent` everywhere merely clutters business logic without real meaning.

### 4.3. Comparing Representations

| Approach | When Suitable | Trade-offs to Note |
| --- | --- | --- |
| **No-op implementation** | Behavior can validly be skipped; consumer does not need to know whether feature is on or off | Can mask misconfiguration or a business obligation if misused. |
| **`Optional<T>`** | Presence/absence is information the consumer genuinely needs to observe | Branching can spread throughout business code. |
| **Typed factory/provider** | Needs to create distinct resources per call/scope; supplied only when feature is active | Must define when new instances are created, who owns them, and who closes them. |
| **Refuse application startup** | Mandatory dependency is missing or configuration is self-contradictory | Correct behavior for configuration errors; should not be masked with arbitrary defaults. |

**Rule:** choose the representation based on the *business contract*, not merely to reduce `if` statements or stop a DI container from complaining about missing beans.

## 5. Validate Configuration Early: A Valid Graph Must Be Constructible

Conditional composition produces **multiple possible graphs**. Without testing each branch, the application may work fine in one mode and fail in another.

For example, if `CONSOLE` mode requires a transport that `DISABLED` does not, the composition root must ensure:

1. Mode is recognized, with no unknown values.
2. Dependencies **required by the chosen branch** are complete and valid.
3. The chosen branch's factory does not return `null`.
4. **Conflicting** configurations are rejected early.
5. Resources used only in another branch are not unnecessarily initialized if they carry cost or side effects.

`ApplicationComposition.compose(...)` validates `AppConfig`, `OrderRepository`, `PaymentGateway`, and the supplier's result when `CONSOLE` is selected. In `DISABLED` mode, it does not call the supplier: this is the difference between **passing a reference that can create on demand** and **eagerly creating an unneeded implementation**.

If the product adds `ReceiptMode.EXTERNAL_API`, you must specify accompanying data such as `endpoint`, `credential`, timeout, and client management. Never turn an invalid value into `DISABLED` and skip sending receipts: configuration errors would be hidden. Conversely, when policy permits disabling, `DISABLED` is a valid **intentional** mode, not "an error where we keep running anyway."

### Combinatorial Configurations Requiring Validation

Suppose an application has independent `receiptMode` and `auditMode`, each with two values. The theoretical number of combinations is **four**; adding a two-valued `exportMode` raises combinations to **eight**. Not every combination is business-valid.

| Receipt | Audit | Allowed? | Reason |
| --- | --- | --- | --- |
| On | On | Yes, if other conditions are met | Both features operate together. |
| Off | On | Yes, if receipts are optional | Preserves mandatory audit. |
| On | Off | **No** if audit is mandatory | Must report misconfiguration; do not construct `NoOpAudit`. |
| Off | Off | **No** if audit is mandatory | Absence of an optional feature does not allow disabling a mandatory obligation. |

The table above illustrates hypothetical rules; in a real product, confirm which policies are mandatory. The value of validating combinations is moving failures from **a rare runtime branch** to **configuration/wiring check time**, where they can be cleanly diagnosed.

## 6. Startup Configuration Differs from Per-Request Changing Flags

The `Main.java` program selects `ReceiptMode` **once**. If `AppConfig` or a flag in an external source changes after `CheckoutService` has been created, the `CheckoutService` object **does not automatically swap its dependency**: the `receipts` field still points to the initial implementation.

This holds true even if:

- Configuration is read from the environment instead of command-line arguments.
- `AppConfig` is replaced with a new object elsewhere.
- Someone modifies a `receiptEnabled` flag variable after the graph was created.

To swap implementations, you must **recreate and rewire the consumer/graph** at an appropriate boundary, or design a runtime routing mechanism with a concrete contract. Changing a flag value alone does not transform `NoOpReceiptNotifier` into `ConsoleReceiptNotifier`.

### When a Flag Truly Must Be Evaluated Per Request

For example, the product lets users choose whether to receive a receipt. That can be a **per-order decision**, not just a runtime environment setting. An alternative design puts this policy into a business interface:

```java
interface ReceiptPolicy {
    boolean shouldNotify(Order order);
}

final class PolicyBasedReceiptNotifier implements ReceiptNotifier {
    private final ReceiptPolicy policy;
    private final ReceiptNotifier delegate;

    PolicyBasedReceiptNotifier(ReceiptPolicy policy, ReceiptNotifier delegate) {
        this.policy = java.util.Objects.requireNonNull(policy, "policy");
        this.delegate = java.util.Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public void notifyPaid(Order order) {
        if (policy.shouldNotify(order)) {
            delegate.notifyPaid(order);
        }
    }
}
```

This is an **independent extension snippet** and does not replace classes in `Main.java`. The composition root creates and injects `ReceiptPolicy` along with `delegate`; the per-order condition is separated into a **named policy with a clear contract**. `CheckoutService` still calls only `ReceiptNotifier`. With a feature flag fetched from a remote system, the policy must define fetch timing, caching, consistency, failure behavior when unreachable, and how to test it.

**Do not confuse them:** a *per-request changing feature flag* cannot always be solved by **conditional bean registration that runs only at startup**. Conversely, if a feature is fixed per environment, there is no need to put conditional logic into every request.

## 7. Graph Clarity Helps Verify Scope and Lifecycle

Conditional wiring decides not only **implementation types** but can also determine **which instances are created, shared, and closed**.

| Component | Scope in Example | Questions to Check for Production Use |
| --- | --- | --- |
| `CheckoutService` | One instance used for the demo call | Does it store `currentOrder` in a field? If reused concurrently, are collaborators thread-safe? |
| `PaymentGateway` | One instance in `Main` | Can the payment client be shared, and who manages its pool and timeouts? |
| `OrderRepository` | One in-memory instance | Does a real repository create a separate session per operation? |
| `ReceiptNotifier` | One instance chosen by compose | Does the enabled branch hold any resources? Does the disabled branch truly emit no side effects? |
| `Order` | Data object for a single checkout call | Do not retain the previous request's order in a shared service. |

In the example, `ConsoleReceiptNotifier` does not need closing. If the `CONSOLE` branch is replaced with a notifier using an SMTP client or message-queue client, you must specify:

- If the composition root creates and **owns** a shared client, it normally must manage startup and close it when the application stops.
- A business service must not call `close()` on a shared client just because it holds a reference to the notifier.
- If each request opens its own session, inject a **narrow factory** and close the session per contract; do not push the DI container down into `CheckoutService`.
- If a feature is disabled, avoid initializing unnecessary network resources, though related configuration validation may still be needed when operational standards require it.

In DI containers, scopes such as singleton, request, and prototype/transient help automate this. However, **constructor injection does not automatically make a dependency a singleton**, and selecting a mode once does not guarantee the implementation is safe under concurrent calls. Scope, thread safety, and resource ownership must still be specified separately.

### Multiple Features and Graph Readability

If a composition root accumulates dozens of nested `if` branches, the graph can become hard to understand even if each service is properly injected. To maintain inspectability:

1. **Group configuration by capability**: `ReceiptMode`, `StorageMode`, `AuditMode` instead of unwieldy strings.
2. **Extract clearly named wiring functions**: `createReceiptNotifier(config)` and `createPaymentGateway(config)` can be internal helpers of the composition root.
3. **Keep mandatory dependencies visible** in consumer constructors.
4. **Test the matrix of valid configurations** and instantiate each critical graph in tests.
5. **Avoid catch-all registries** like `Map<String, Object>` or service locators just to hide complexity.

The goal is not to shrink the composition root down to one line of code, but to let readers answer: *which configuration yields which graph, what dependencies does each branch have, and who is responsible for its resources?*

## 8. Testing Each Branch in Plain Java

We will verify three things:

1. The **disabled** branch does not call the factory to create the real notifier and sends no receipt.
2. The **enabled** branch calls the factory exactly once during assembly; subsequent checkout calls use the **same injected notifier**, without recreating it each time.
3. When payment is **declined**, neither repository update nor receipt sending occurs, regardless of configuration branch.

Save the following code into **`CompositionCheck.java`** next to `Main.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class CompositionCheck {
    static final class FakePayments implements PaymentGateway {
        boolean approved = true;
        int calls;

        @Override
        public boolean charge(Order order) {
            calls++;
            return approved;
        }
    }

    static final class FakeOrders implements OrderRepository {
        int marks;

        @Override
        public void markPaid(Order order) {
            marks++;
        }
    }

    static final class RecordingNotifier implements ReceiptNotifier {
        int calls;
        String lastOrderId;

        @Override
        public void notifyPaid(Order order) {
            calls++;
            lastOrderId = order.id;
        }
    }

    public static void main(String[] args) {
        Order order = new Order("DH-TEST", "test@example.com", 50_000L);
        AtomicInteger created = new AtomicInteger();
        RecordingNotifier enabled = new RecordingNotifier();
        Supplier<ReceiptNotifier> provider = () -> {
            created.incrementAndGet();
            return enabled;
        };

        // DISABLED: enabled branch's provider must not be called.
        FakePayments disabledPayments = new FakePayments();
        FakeOrders disabledOrders = new FakeOrders();
        CheckoutService disabled = ApplicationComposition.compose(
                new AppConfig(ReceiptMode.DISABLED),
                disabledOrders, disabledPayments, provider);

        if (!disabled.checkout(order) || created.get() != 0
                || disabledOrders.marks != 1 || enabled.calls != 0) {
            throw new AssertionError("DISABLED branch wired incorrectly");
        }

        // CONSOLE: provider is called during graph creation, not per checkout.
        FakePayments activePayments = new FakePayments();
        FakeOrders activeOrders = new FakeOrders();
        CheckoutService active = ApplicationComposition.compose(
                new AppConfig(ReceiptMode.CONSOLE),
                activeOrders, activePayments, provider);

        if (created.get() != 1 || !active.checkout(order)
                || !active.checkout(order)
                || enabled.calls != 2 || activeOrders.marks != 2
                || !"DH-TEST".equals(enabled.lastOrderId)
                || created.get() != 1) {
            throw new AssertionError("CONSOLE branch or scope is wrong");
        }

        // Declined payment must neither update nor send receipt.
        activePayments.approved = false;
        if (active.checkout(order)
                || activeOrders.marks != 2 || enabled.calls != 2) {
            throw new AssertionError("Emitted side effects when declined");
        }

        // Unknown configuration is rejected immediately.
        try {
            AppConfig.fromArgs(new String[] { "--receipt=unknown" });
            throw new AssertionError("Must reject invalid mode");
        } catch (IllegalArgumentException expected) {
            // Invalid configuration was blocked.
        }

        System.out.println("PASS: both graphs valid, config and scope clear");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java CompositionCheck.java
java CompositionCheck
```

The test intentionally calls checkout **twice on the same dummy order** to confirm the factory is invoked only at composition time; this is **not** a safe repeated-payment model. Real systems require order state rules, idempotency, and duplicate-charge prevention regardless of whether receipts are enabled or disabled.

The test uses no DI container, opens no connections, and sends no real emails. It does not prove a production client works properly; it proves that **configuration-driven wiring decisions** and **consumer effects** can be tested independently with stable, repeatable results.

In production testing, you should also verify creating real adapters, required resources, configuration routing, close ownership, and startup error paths. When many configuration combinations exist, prioritize a test matrix covering critical branches and constraints rather than running only the default configuration.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "For an optional feature, the dependency can always be `null`." | You can use a no-op, `Optional`, or factory per contract meaning; passing `null` is unnecessary. |
| "No-op fixes any missing bean error." | No-op is valid only when **behavior may be intentionally skipped**; a missing mandatory dependency must be a configuration error. |
| "The service should read `AppConfig` to know which branch is enabled." | If only the implementation differs, the composition root chooses up front and injects a unified contract. |
| "`if` in a DI container handles per-request changing data automatically." | Conditions evaluated at wiring time differ from policies evaluated when handling a request. |
| "Changing a flag after startup updates injected fields automatically." | Fields retain old references; you must rewire or use a runtime mechanism with an explicit contract. |
| "If a feature is enabled, you don't need to test the disabled branch." | Each branch creates a different graph; a rare branch can still miss dependencies or leak resources. |
| "Once a notifier is injected, it will always send successfully." | The contract must define success/failure boundaries; do not equate calling a method with external delivery success. |
| "A supplier guarantees creating a new instance on every request." | In the example, the supplier is called **once during compose** on the enabled branch; scope depends on call timing and contract. |

## 10. Design Workflow and Practice Exercise

When adding an optional feature to a DI graph, proceed sequentially:

1. **Identify business obligations:** is the feature genuinely allowed to be turned off? If it is security, payment, or mandatory auditing, do not create a no-op branch to mask errors.
2. **Name typed configuration:** avoid ambiguous strings and silent defaults; explicitly declare supported modes.
3. **Pick decision timing:** startup, request, tenant, or operation? Do not use a startup decision for data that appears only at processing time.
4. **Define the contract the consumer needs:** does the consumer need to know whether the feature is present, or simply invoke a common behavior?
5. **Decide how absence is represented:** no-op, `Optional`, factory, or configuration error, according to business meaning.
6. **Construct branches in the composition root:** do not push the container or bean names into business services.
7. **Draw the instance graph for each branch:** inspect which dependencies are actually created and which references are held.
8. **Verify scope and close ownership:** do not needlessly initialize disabled-branch resources, and do not mistakenly close shared resources.
9. **Test enabled, disabled, and invalid configurations:** use fakes to verify creation count, invocation count, and order of side effects.
10. **Document the operational contract:** when a feature is unavailable, does the system halt, return an error, or degrade gracefully?

### Exercise: Optional CSV Export Feature

A report management application must always save reports to a data store. Depending on configuration, the application may also provide a **CSV export** feature. Some tenants have permission to export CSV, while others do not.

Analyze:

1. If CSV export capability is fixed per **deployment environment**, where should the adapter choice be made?
2. If export permission varies per **tenant/request**, why is choosing a bean at startup alone insufficient?
3. If the UI needs to know "whether to show the CSV export button," is a no-op or a capability-check API more suitable?
4. If the CSV exporter must open a stream for each export, how should scope/factory and closing responsibility be handled?
5. How should enabled, disabled, unauthorized, and misconfigured cases be tested?

**Suggested answers:** (1) The composition root selects the adapter based on deployment configuration. (2) Tenant permission is runtime/business data, requiring a policy or permission check per request. (3) The UI needs **to know presence/absence of the capability**, so an explicit capability/permission API is preferable over a silent no-op. (4) Inject a narrow factory providing a session/stream; the session owner must close it per contract, avoiding storing a request stream inside a singleton. (5) Separate export-permission policy tests from configuration-mapping tests, and add error paths for missing dependencies or invalid modes.

The essence of **conditional composition configuration** is making differences **visible at the right boundary**: the composition root selects objects, the consumer uses contracts, and dynamic business conditions are modeled via dedicated policies when needed. When moving to a DI container, conditional registrations and scope management can replace `new` statements, yet **the graph of each configuration must remain clear, valid, and testable**.
