# Refactoring Circular Dependencies by Separating Responsibilities

> **Chapter:** Practice  
> **Context:** Dependency Injection (DI) and Inversion of Control (IoC) separate using dependencies from creating and wiring them. This practice exercise uses **constructor injection**, a **composition root**, and **plain-Java testing** to eliminate a circular dependency between services before considering a DI container.

## 1. Objectives and Deliverables

After this lesson, you will be able to:

1. Draw and explain the constructor cycle `OrderService → PaymentService → OrderService`.
2. Distinguish the **construction problem** from the **design root cause**: two services are each handling part of the orchestration of a single use case.
3. Define distinct responsibilities for order management, payment handling, and checkout orchestration.
4. Refactor the object graph into dependency directions with **no constructor cycle**.
5. Wire implementations at the **composition root** via constructor injection, without using a container or Service Locator.
6. Test the happy path, payment decline, invalid input, missing order, repeated requests, and order update failures.
7. State clearly what DI improved and what still requires dedicated solutions for transactions, idempotency, scope, and concurrency in a real system.

**Deliverables:** A `Main.java` program runnable with the JDK, a `CheckoutCoordinatorTest.java` file with fake dependencies, before/after dependency diagrams, and a brief explanation of responsibility boundaries.

## 2. Scenario: Confirming an Order and Collecting Payment

A small application processes order checkout:

- Allow checkout only when the order **exists** and **has not been marked paid**.
- Call the payment gateway to attempt charging a valid amount.
- If the payment gateway declines, do not mark the order paid.
- If the payment gateway approves, mark the order paid.
- Storage and payment dependencies are supplied from outside; services do not connect to a database or create HTTP clients themselves.

Initially, a development team split the code into `OrderService` and `PaymentService`, yet made them **know about and call back into each other**. The goal of this exercise is to clarify that "two services need to collaborate" **does not mean** "two services must hold direct references to each other."

### 2.1. Acceptance Criteria Before Refactoring

| Criterion ID | Desired Behavior |
| --- | --- |
| AC-01 | Wire the entire application with constructor injection; no passing `null` or calling setters to break a cycle. |
| AC-02 | `OrderService` does not depend on `PaymentService`; `PaymentService` does not depend on `OrderService`. |
| AC-03 | Payment approved: charge once, mark paid once, return success. |
| AC-04 | Payment declined: charge once, do not mark paid, return failure. |
| AC-05 | Missing order, already paid, blank ID, or invalid amount: reject before calling the gateway. |
| AC-06 | Both infrastructure dependencies can be swapped with fakes in plain-Java tests. |
| AC-07 | Composition root selects concrete implementations and manages their lifecycles if they hold closeable resources. |

**Exercise limitations:** The demo uses in-memory storage and a simulated gateway. The criteria above **do not prove** that checkout is safe under network failures, concurrent requests, or distributed payments; those concerns are discussed separately at the end.

## 3. Broken Design: Circular Dependency Between Two Services

Example code before refactoring (assuming `OrderStore` and `PaymentGateway` are infrastructure contracts):

```java
import java.util.Objects;

// ANTI-EXAMPLE: both services require each other in their constructors.
final class LegacyOrderService {
    private final OrderStore store;
    private final LegacyPaymentService payments;

    LegacyOrderService(
            OrderStore store, LegacyPaymentService payments) {
        this.store = Objects.requireNonNull(store);
        this.payments = Objects.requireNonNull(payments);
    }

    boolean checkout(String orderId, int amountInCents) {
        // Order service delegates checkout orchestration to payment service.
        return payments.chargeAndComplete(orderId, amountInCents);
    }

    void markPaid(String orderId) {
        store.markPaid(orderId);
    }
}

final class LegacyPaymentService {
    private final PaymentGateway gateway;
    private final LegacyOrderService orders;

    LegacyPaymentService(
            PaymentGateway gateway, LegacyOrderService orders) {
        this.gateway = Objects.requireNonNull(gateway);
        this.orders = Objects.requireNonNull(orders);
    }

    boolean chargeAndComplete(String orderId, int amountInCents) {
        if (!gateway.charge(orderId, amountInCents)) {
            return false;
        }
        // Payment service calls back into OrderService to update order status.
        orders.markPaid(orderId);
        return true;
    }
}
```

**Note:** This snippet illustrates the broken design, not a standalone runnable file. The `OrderStore` and `PaymentGateway` interfaces are fully declared in the refactored example.

```mermaid
flowchart LR
    OS["LegacyOrderService"] -->|"constructor needs"| PS["LegacyPaymentService"]
    PS -->|"constructor needs"| OS
    OS --> Store["OrderStore"]
    PS --> Gateway["PaymentGateway"]
```

### 3.1. How Does a Constructor Cycle Deadlock Wiring?

To construct a valid `LegacyOrderService`, you need a `LegacyPaymentService` **first**. To construct `LegacyPaymentService`, you need a `LegacyOrderService` **first**. There is no linear `new` order that validly instantiates both with these mandatory constructors.

**This is not a Java syntax error.** Both classes compile if the referenced types exist. The failure hits when trying to wire the object graph via constructors, and a DI container will likewise reject constructor cycles during bean creation.

Do not "solve" this by:

- Passing `null` to one constructor and patching it later with a setter.
- Replacing all dependencies with `ServiceLocator.resolve(...)` inside method bodies.
- Using `Supplier<LegacyOrderService>` or proxies merely to defer the cycle while keeping the callback logic intact.
- Converting one side to field injection so partially initialized objects can be constructed.

Those workarounds may **shift when the error surfaces**, yet fail to answer the core design question: *Who is responsible for orchestrating payment collection and order status updates?*

### 3.2. Do Not Confuse Three Kinds of Relationships

| Relationship | In This Problem | Meaning |
| --- | --- | --- |
| **Type dependency** | `LegacyOrderService` references `LegacyPaymentService`, and vice versa. | Both classes know and use each other's types. |
| **Constructor dependency** | Each constructor requires an instance of the other class. | No valid starting point using mandatory constructors alone. |
| **Behavioral call cycle** | One service calls the other, which calls back into the first. | Can lead to infinite recursion if unchecked; in the sample code, the constructor cycle is the immediate blocker. |

A runtime reference cycle in a data model such as `Node.parent/children` can be valid; however, a constructor cycle between services here signals a need to examine **use-case responsibilities**, not merely force a container to accept it.

## 4. Analyzing Responsibilities: Who Does What?

Before editing code, restate the **business rules** and categorize each action.

| Action | Component That Should Own It | Reason |
| --- | --- | --- |
| Check order exists and is unpaid | `OrderService` | Rule concerning order state. |
| Attempt charge via payment gateway | `PaymentService` | Collaboration with payment gateway. |
| Decide whether payment runs **before or after** order update | `CheckoutCoordinator` | Orchestration flow of the checkout use case. |
| Read and update order records | `OrderStore` adapter | Storage detail. |
| Call concrete payment API | `PaymentGateway` adapter | Payment infrastructure detail. |
| Choose concrete classes and wire object graph | `Main` (composition root) | Configuration/startup responsibility. |

The key change: **CheckoutCoordinator** is the use-case-level component orchestrating both services. It knows both `OrderService` and `PaymentService`, while those two services **do not know each other**.

```mermaid
flowchart TD
    Root["Main / composition root"]
    Checkout["CheckoutCoordinator"]
    Order["OrderService"]
    Payment["PaymentService"]
    Store["OrderStore"]
    Gateway["PaymentGateway"]

    Root -->|"creates and injects"| Checkout
    Checkout -->|"checks and marks"| Order
    Checkout -->|"collects payment"| Payment
    Order -->|"reads/writes"| Store
    Payment -->|"charges"| Gateway
```

The new graph has no dependency edge pointing back to the coordinator or between the two services. It flows **from orchestration down to narrowly focused components**.

### 4.1. Why Not Put All Logic Inside `OrderService`?

A simple application might choose `OrderService` as the orchestrating application service. However, in the prior example, `OrderService` and `PaymentService` each performed their own domain work while calling back into one another. Extracting `CheckoutCoordinator` clearly illustrates **where multi-service workflow coordination belongs**.

**Do not invent coordinators just for the name.** In real code, balance module boundaries, responsibilities, and naming. The core goal is **one explicit orchestration direction**, avoiding two services holding mutual back-references.

## 5. Step-by-Step Refactoring

Proceed in sequence to avoid changing structure and behavior simultaneously:

**Step 1 — Document behavior to preserve.** Write tests or at least list outcomes for payment approval/decline, invalid data, and already-paid orders. Legacy code might lack validation; note any newly added behavior explicitly rather than silently claiming it was unchanged.

**Step 2 — Extract infrastructure contracts.** Identify `OrderStore` and `PaymentGateway` as the true external dependencies. Interfaces expose only needed operations; avoid generic abstractions like `get(Class<T>)`.

**Step 3 — Narrow `OrderService`.** Keep it managing order-state rules; remove the `LegacyPaymentService` reference and the method delegating checkout orchestration to payments.

**Step 4 — Narrow `PaymentService`.** Keep it calling only `PaymentGateway`; remove the back-reference to `LegacyOrderService`. `charge(...)` returns the gateway's outcome instead of updating orders itself.

**Step 5 — Add `CheckoutCoordinator`.** Its constructor takes `OrderService` and `PaymentService`, and `checkout(...)` defines the call sequence.

**Step 6 — Wire at the composition root.** Create concrete `OrderStore` and `PaymentGateway`, create the two services, then create the coordinator. No service calls `new` to create infrastructure dependencies.

**Step 7 — Test all branches.** Use fakes and stubs to verify how the coordinator invokes the gateway, updates the order store, or rejects requests. Tests need no DI container or network.

**Step 8 — Review limitations.** Once the code works, evaluate transactions, retries/idempotency, concurrency, scope, and resource ownership before production deployment.

## 6. Refactored Java Code: Standalone Program

Create `Main.java` with all of the content below. It uses Java 8+ and **requires no frameworks or external libraries**.

```java
import java.util.Arrays;
import java.util.Collection;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

// Storage contract: decouples service from any specific database.
interface OrderStore {
    boolean exists(String orderId);
    boolean isPaid(String orderId);
    void markPaid(String orderId);
}

// Payment contract: returns true when gateway approves.
interface PaymentGateway {
    boolean charge(String orderId, int amountInCents);
}

// Demo adapter: stores state in memory only.
final class InMemoryOrderStore implements OrderStore {
    private final Set<String> knownOrders = new HashSet<>();
    private final Set<String> paidOrders = new HashSet<>();

    InMemoryOrderStore(Collection<String> orderIds) {
        knownOrders.addAll(Objects.requireNonNull(orderIds, "orderIds"));
    }

    @Override
    public boolean exists(String orderId) {
        return knownOrders.contains(orderId);
    }

    @Override
    public boolean isPaid(String orderId) {
        return paidOrders.contains(orderId);
    }

    @Override
    public void markPaid(String orderId) {
        if (!exists(orderId)) {
            throw new IllegalArgumentException(
                    "Order not found: " + orderId);
        }
        paidOrders.add(orderId);
    }
}

// Demo adapter: does not transfer real money.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(String orderId, int amountInCents) {
        System.out.println(
                "CHARGE " + orderId + ": " + amountInCents);
        return true;
    }
}

// Manages rules related to order state.
final class OrderService {
    private final OrderStore store;

    OrderService(OrderStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    void requirePayable(String orderId) {
        if (!store.exists(orderId)) {
            throw new IllegalArgumentException(
                    "Order not found: " + orderId);
        }
        if (store.isPaid(orderId)) {
            throw new IllegalStateException(
                    "Order already paid: " + orderId);
        }
    }

    void markPaid(String orderId) {
        store.markPaid(orderId);
    }
}

// Collaborates only with payment gateway; unaware of OrderService.
final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    boolean charge(String orderId, int amountInCents) {
        return gateway.charge(orderId, amountInCents);
    }
}

// Orchestrates use case; creates no repository or gateway itself.
final class CheckoutCoordinator {
    private final OrderService orders;
    private final PaymentService payments;

    CheckoutCoordinator(OrderService orders, PaymentService payments) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.payments = Objects.requireNonNull(payments, "payments");
    }

    boolean checkout(String orderId, int amountInCents) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException(
                    "amountInCents must be positive");
        }

        orders.requirePayable(orderId);

        if (!payments.charge(orderId, amountInCents)) {
            return false;
        }

        orders.markPaid(orderId);
        return true;
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: select concrete adapters and wire the graph.
        OrderStore store = new InMemoryOrderStore(
                Arrays.asList("ORD-101", "ORD-102"));
        PaymentGateway gateway = new DemoPaymentGateway();

        OrderService orders = new OrderService(store);
        PaymentService payments = new PaymentService(gateway);
        CheckoutCoordinator checkout =
                new CheckoutCoordinator(orders, payments);

        boolean accepted = checkout.checkout("ORD-101", 125_000);
        System.out.println("accepted=" + accepted);
        System.out.println("paid=" + store.isPaid("ORD-101"));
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
CHARGE ORD-101: 125000
accepted=true
paid=true
```

**What changed in the object graph:**

- `OrderService` depends only on `OrderStore`.
- `PaymentService` depends only on `PaymentGateway`.
- `CheckoutCoordinator` receives both already-constructed services.
- `Main` knows the concrete classes and owns wiring.
- There is no mandatory constructor cycle and no "half-initialized" objects.

### 6.1. What Has *Not* Yet Been Solved?

In `InMemoryOrderStore`, `HashSet` does not support safe concurrent writes when a single instance is shared. The example is a **sequential** simulation. Moreover, checking `isPaid` and then calling the gateway **is not atomic**, so two requests could pass the check together and both charge.

Furthermore, if the gateway collects payment and `markPaid` then fails, the system ends up **charged yet not marked paid**. Real systems need idempotency policies, proper transactions, safe retry mechanisms, reconciliation, and/or compensation. **Breaking a dependency cycle does not automatically provide transactional consistency.**

## 7. Test Suite: Using Fakes to Observe Responsibilities

Keep `Main.java` from Section 6; create `CheckoutCoordinatorTest.java` in the **same directory**.

Tests use:

- `FakeOrderStore` recording update calls, reporting order existence/paid state, or simulating storage failures.
- `StubPaymentGateway` approving or declining payments and counting calls.
- The real `CheckoutCoordinator` built with both real services over fake infrastructure.

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

final class FakeOrderStore implements OrderStore {
    private final Set<String> knownOrders;
    private final Set<String> paidOrders = new HashSet<>();

    int markCalls;
    boolean failOnMark;

    FakeOrderStore(String... orderIds) {
        knownOrders = new HashSet<>(Arrays.asList(orderIds));
    }

    @Override
    public boolean exists(String orderId) {
        return knownOrders.contains(orderId);
    }

    @Override
    public boolean isPaid(String orderId) {
        return paidOrders.contains(orderId);
    }

    @Override
    public void markPaid(String orderId) {
        if (failOnMark) {
            throw new IllegalStateException("Simulated storage failure");
        }
        if (!exists(orderId)) {
            throw new IllegalArgumentException("Unknown order");
        }
        markCalls++;
        paidOrders.add(orderId);
    }
}

final class StubPaymentGateway implements PaymentGateway {
    final boolean approved;
    int chargeCalls;
    String lastOrderId;
    int lastAmount;

    StubPaymentGateway(boolean approved) {
        this.approved = approved;
    }

    @Override
    public boolean charge(String orderId, int amountInCents) {
        chargeCalls++;
        lastOrderId = orderId;
        lastAmount = amountInCents;
        return approved;
    }
}

public class CheckoutCoordinatorTest {
    public static void main(String[] args) {
        testSuccessfulPayment();
        testPaymentDeclined();
        testValidation();
        testUnknownOrder();
        testRepeatedCheckoutIsRejected();
        testStorageFailsAfterPayment();
        System.out.println("PASS");
    }

    private static CheckoutCoordinator build(
            FakeOrderStore store, StubPaymentGateway gateway) {
        return new CheckoutCoordinator(
                new OrderService(store),
                new PaymentService(gateway));
    }

    private static void testSuccessfulPayment() {
        FakeOrderStore store = new FakeOrderStore("ORD-A");
        StubPaymentGateway gateway = new StubPaymentGateway(true);
        CheckoutCoordinator checkout = build(store, gateway);

        check(checkout.checkout("ORD-A", 500),
                "Approved payment must succeed");
        check(gateway.chargeCalls == 1, "Charge must happen once");
        check("ORD-A".equals(gateway.lastOrderId),
                "Wrong payment order");
        check(gateway.lastAmount == 500, "Wrong amount");
        check(store.markCalls == 1, "Order must be marked once");
        check(store.isPaid("ORD-A"), "Order must be paid");
    }

    private static void testPaymentDeclined() {
        FakeOrderStore store = new FakeOrderStore("ORD-B");
        StubPaymentGateway gateway = new StubPaymentGateway(false);
        CheckoutCoordinator checkout = build(store, gateway);

        check(!checkout.checkout("ORD-B", 700),
                "Declined payment must return false");
        check(gateway.chargeCalls == 1, "Gateway must be called once");
        check(store.markCalls == 0,
                "Declined payment must not mark order paid");
        check(!store.isPaid("ORD-B"), "Order must remain unpaid");
    }

    private static void testValidation() {
        FakeOrderStore store = new FakeOrderStore("ORD-C");
        StubPaymentGateway gateway = new StubPaymentGateway(true);
        CheckoutCoordinator checkout = build(store, gateway);

        expectIllegalArgument(() -> checkout.checkout(" ", 100));
        expectIllegalArgument(() -> checkout.checkout("ORD-C", 0));
        expectIllegalArgument(() -> checkout.checkout(null, 100));
        expectIllegalArgument(() -> checkout.checkout("ORD-C", -10));

        check(gateway.chargeCalls == 0,
                "Invalid input must not reach gateway");
        check(store.markCalls == 0,
                "Invalid input must not update store");
    }

    private static void testUnknownOrder() {
        FakeOrderStore store = new FakeOrderStore("ORD-D");
        StubPaymentGateway gateway = new StubPaymentGateway(true);
        CheckoutCoordinator checkout = build(store, gateway);

        expectIllegalArgument(
                () -> checkout.checkout("MISSING", 100));
        check(gateway.chargeCalls == 0,
                "Unknown order must not be charged");
        check(store.markCalls == 0,
                "Unknown order must not be updated");
    }

    private static void testRepeatedCheckoutIsRejected() {
        FakeOrderStore store = new FakeOrderStore("ORD-E");
        StubPaymentGateway gateway = new StubPaymentGateway(true);
        CheckoutCoordinator checkout = build(store, gateway);

        check(checkout.checkout("ORD-E", 100),
                "First payment should succeed");

        boolean rejected = false;
        try {
            checkout.checkout("ORD-E", 100);
        } catch (IllegalStateException expected) {
            rejected = true;
        }

        check(rejected, "Already paid order must be rejected");
        check(gateway.chargeCalls == 1,
                "Sequential repeat must not charge twice");
        check(store.markCalls == 1,
                "Sequential repeat must not mark twice");
    }

    private static void testStorageFailsAfterPayment() {
        FakeOrderStore store = new FakeOrderStore("ORD-F");
        store.failOnMark = true;
        StubPaymentGateway gateway = new StubPaymentGateway(true);
        CheckoutCoordinator checkout = build(store, gateway);

        boolean failed = false;
        try {
            checkout.checkout("ORD-F", 200);
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Storage failure must be observed");
        check(gateway.chargeCalls == 1,
                "Payment may have succeeded before storage failure");
        check(store.markCalls == 0, "Storage update failed");
        check(!store.isPaid("ORD-F"),
                "Order state is not yet consistent with payment");
    }

    private static void expectIllegalArgument(Runnable work) {
        boolean rejected = false;
        try {
            work.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Expected IllegalArgumentException");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java CheckoutCoordinatorTest.java
java CheckoutCoordinatorTest
```

Expected output:

```text
PASS
```

### 7.1. Invariants Protected by These Tests

| Test | What It Proves Within the Example's Scope |
| --- | --- |
| `testSuccessfulPayment` | Use case calls gateway with right order/amount, succeeds, then marks the order. |
| `testPaymentDeclined` | When charge is declined, order is not updated. |
| `testValidation` | Invalid data is rejected **before** causing side effects. |
| `testUnknownOrder` | Missing order is never forwarded to the gateway. |
| `testRepeatedCheckoutIsRejected` | **Sequential** repeat checkout on the same state is rejected without double charging. |
| `testStorageFailsAfterPayment` | Failure on the final step is observed; the test **does not hide** the risk of payment taken without status updated. |

None of these tests prove a real gateway is idempotent, a real DB runs atomic transactions, or concurrent calls are thread-safe. Those requirements belong explicitly to production architecture and integration tests.

### 7.2. These Tests Verify Responsibilities, Not Just "It Compiles"

The Java compiler can confirm `CheckoutCoordinator` receives the right `OrderService` and `PaymentService` types. It **cannot confirm** that a declined payment leaves the order unpaid, or that calls happen in the right business order. Fake dependencies let us observe those rules without touching external services.

Adding a DI container to these tests adds little value for business rules; tests only need a tiny plain-Java object graph. When production uses a container, add separate **wiring tests** to verify bindings, scopes, and lifecycles.

## 8. Reviewing the Design After Refactoring

Do not stop merely because the program runs. Inspect three kinds of changes:

### 8.1. Static Dependencies and Object Graph

Before:

```text
LegacyOrderService <--> LegacyPaymentService
       |                       |
   OrderStore             PaymentGateway
```

After:

```text
             CheckoutCoordinator
               /           \
       OrderService      PaymentService
           |                  |
       OrderStore         PaymentGateway
```

With **top-down** dependencies, there are no back-edges between the two services. You can list a linear construction order:

1. `OrderStore` and `PaymentGateway`.
2. `OrderService(store)` and `PaymentService(gateway)`.
3. `CheckoutCoordinator(orders, payments)`.

This is the exact order the composition root executes; no setter injection or provider is needed to break an initialization cycle.

### 8.2. Cohesion: Each Service Has a Narrower Responsibility

`OrderService` manages order state. `PaymentService` represents payment interactions. `CheckoutCoordinator` owns the **collaboration sequence** completing checkout.

This separation gives future changes clear homes:

- Add pre-checkout order status checks: `OrderService` or an order policy.
- Swap real gateway with demo gateway: composition root, without editing coordinator.
- Adjust logic when gateway declines: `CheckoutCoordinator`.
- Add bounded technical retries: adapter/payment policy, accounting for idempotency.

### 8.3. Testability: Which Dependencies Need Faking?

`OrderService` can be tested with `FakeOrderStore`. `PaymentService` can be tested with `StubPaymentGateway`. `CheckoutCoordinator` uses both real services tested over fake adapters. If contracts grow richer later, you can also fake the application-service interfaces when that reduces test complexity.

Faking beneath the infrastructure boundary keeps tests free from network connections, credentials, or databases. Still, **do not create interfaces solely to mock every class**; choose abstractions around genuine axes of change and responsibility boundaries.

## 9. Superficial Fixes Not to Treat as Solutions

### 9.1. Replacing Constructor Injection with Setter Injection

Giving `LegacyOrderService` a no-arg constructor and calling `setPaymentService` lets you instantiate both objects before linking them. However, each object is unready for use between setter calls. A callback, another thread, or an early method call can hit a `null` dependency; design-wise, the services still know each other.

**Conclusion:** Setter injection suits deliberately optional dependencies, not mandatory dependency cycles.

### 9.2. Passing the Whole Container Into Services

A `LegacyOrderService` calling `container.getBean(PaymentService.class)` at runtime hides the constructor cycle from the container, turning the dependency into a **Service Locator**. The service is now coupled to a lookup mechanism, harder to test in isolation, and logical call cycles may still remain.

**Conclusion:** Do not trade a constructor cycle for runtime lookups when the real goal is separating responsibilities.

### 9.3. Injecting `Supplier<T>` to Defer Creation

`Supplier<PaymentService>` or a lazy proxy shifts **when** a dependency is resolved. That is valid for genuine lazy/scope needs, yet the `OrderService ↔ PaymentService` cycle remains if both still depend on each other functionally. Even when startup succeeds, unbounded call loops can cause `StackOverflowError`.

**Conclusion:** When facing a dependency cycle, examine **dependency direction and use-case boundaries** before reaching for lazy mechanisms.

### 9.4. Adding an Interface Only to "Break the Cycle"

If `OrderService` depends on `PaymentPort`, while implementation `PaymentAdapter` depends back on `OrderService`, the concrete instance graph still contains a cycle:

```text
OrderService --> PaymentPort
                   ^ implements
            PaymentAdapter --> OrderService
```

**Conclusion:** Interfaces define boundaries, yet merely changing parameter types does not eliminate an actual back-dependency.

### 9.5. Using Events Without Checking for Behavioral Loops

A system might publish `PaymentCompleted` and let a handler update the order instead of calling a service directly. That is a different architectural style, yet if two handlers publish events that endlessly trigger each other, the **behavioral cycle** persists. Events also introduce delivery guarantees, retries, ordering, duplicate handling, and eventual consistency.

**Conclusion:** Use events only when asynchronous contracts, consistency models, and added complexity fit what the project actually needs.

## 10. Scope and Resource Ownership After Breaking the Cycle

A one-way refactoring makes wiring clean, yet **scope and lifecycle still require design**.

| Component | Typical Scope | Owner / Key Checks |
| --- | --- | --- |
| Stateless `CheckoutCoordinator` | Shareable at application scope if collaborators are safe | Do not store `currentOrderId` or per-request user data in singleton fields. |
| Stateless `OrderService`, `PaymentService` | Shareable per contract | Do not close injected gateway/store when owned by root/container. |
| `PaymentGateway` client or HTTP pool | Shareable if API permits | Composition root/container/lifecycle owner manages shutdown. |
| `OrderStore` / connection pool | Pool typically shared; do not share one transaction arbitrarily | Each request/unit of work manages its connection/transaction lease within scope. |
| Per-checkout transaction/session | Short-lived, per unit of work | Must finish/close even if business logic throws. |

In the example, `InMemoryOrderStore` is purely a toy in-memory store; in production, avoid storing per-user state or request-scoped sessions in singletons. Inject a typed factory/provider when opening sessions per operation, and state explicitly whether the caller or scope manager closes them.

### 10.1. When Resources Need Closing

A plain-Java composition root can use `try-with-resources`:

```java
// Illustrative idea with hypothetical AutoCloseable adapters.
try (ManagedOrderStore store = new ManagedOrderStore();
     ManagedPaymentGateway gateway = new ManagedPaymentGateway()) {
    OrderService orders = new OrderService(store);
    PaymentService payments = new PaymentService(gateway);
    CheckoutCoordinator checkout = new CheckoutCoordinator(orders, payments);
    // Do work while both resources remain open.
}
```

`ManagedOrderStore` and `ManagedPaymentGateway` are illustrative names, not classes in `Main.java`. With multiple resources, `try-with-resources` closes them in **reverse declaration order**, even if an operation throws.

Consumers only **borrow** store/gateway; they do not call `close()` on shared dependencies after each checkout. If async tasks exist, the owner must await/cancel them per policy before closing resources they use.

## 11. Real Deployments: Ensuring Idempotency, Concurrency, and Consistency

A clean DI refactoring makes **collaborations explicit**, but does not turn a distributed sequence of steps into an atomic transaction.

### 11.1. Check-Then-Charge Has a Race Condition

Two concurrent requests checking out the same order can interleave:

```text
Request A                      Request B
---------------------------    ----------------------------
isPaid == false
                               isPaid == false
gateway.charge(...)
                               gateway.charge(...)
markPaid(...)
                               markPaid(...)
```

`testRepeatedCheckoutIsRejected` only checks **sequential repeats**, not concurrent requests. Production may need idempotency keys, unique constraints, reservation/pending order states, transactions, or per-order-ID serialization, depending on domain and infrastructure.

### 11.2. Gateway Approval Does Not Guarantee Store Update Succeeds

After `charge` succeeds, `markPaid` can throw due to a database failure. The test in Section 7 **deliberately exposes** this state. Never blindly retry `charge` without checking the previous transaction, as that can double-charge.

A production system must define:

- Intermediate checkout states (e.g., pending/processing) and how they persist.
- An idempotency key for a payment attempt per the gateway's contract.
- Safe retries and the ability to query prior charge outcomes.
- Reconciliation/compensation if updating the order fails.
- Proper logging/tracing and handling of sensitive data.
- Acceptable consistency guarantees between payment provider and database.

These are **business and transactional architecture decisions**, not responsibilities of a DI container.

### 11.3. Why Authorize Using a Trusted Context?

The sample code assumes callers are authorized to process the given order ID. In multi-user/multi-tenant systems, you cannot just check `OrderStore.exists(orderId)` and charge. You must verify the authenticated user/tenant owns that order **at the appropriate boundary**. An application-scoped coordinator must never keep `currentUserId` in a mutable field; pass request data in a properly scoped context.

## 12. Milestone-Based Practice Guide

If you redo this exercise from scratch instead of copying the solution, split it into four milestones:

| Milestone | Work | Completion Signal |
| --- | --- | --- |
| **M1 — Diagnose** | Draw the legacy graph and highlight the two constructor edges forming a cycle. | Can explain why plain constructor wiring is deadlocked. |
| **M2 — Separate Responsibilities** | Remove bidirectional references; move call sequence into `CheckoutCoordinator`. | One-way graph where every constructor needs only previously constructed dependencies. |
| **M3 — Run Program** | Create simulated adapters and wiring in `Main`. | `java Main` prints expected output without a container. |
| **M4 — Test** | Use fake gateway/store; test happy path, failure paths, and repeated requests. | `java CheckoutCoordinatorTest` prints `PASS` with zero network calls. |

### 12.1. Code Review Questions

1. Does any class both hold infrastructure dependencies and orchestrate a multi-service flow?
2. Must any object be created missing a dependency and patched later via a setter?
3. Does any reverse edge exist solely because the second service must tell the first service what step comes next?
4. Is the coordinator purely coordinating, or duplicating domain/store/payment logic unnecessarily?
5. Do unit tests verify the **gateway is never called** on invalid data?
6. Is the failure branch after a successful charge but before saving results handled/exposed?
7. Is any dependency closed by a consumer when the composition root is the owner?
8. Is any user/request data held inside a shared service?

## 13. Advanced Exercises

**Exercise A — Break a three-service cycle.** `InventoryService` needs `ShippingService` to create a shipment, `ShippingService` needs `BillingService` to confirm fees, and `BillingService` needs `InventoryService` to update stock. Draw the cycle `Inventory → Shipping → Billing → Inventory` and propose a coordinator with three clearly bounded interfaces.

**Exercise B — Do not use setters to escape a cycle.** Write an anti-example creating two objects via empty constructors followed by `setOther(...)`. List at least two failure states if a callback or thread uses an object before both setters run.

**Exercise C — Test gateway exceptions.** Enhance `StubPaymentGateway` to throw `IllegalStateException`. Verify the exception propagates, `markPaid` is not called, and state stays unchanged. How does this differ from the gateway **returning `false`**?

**Exercise D — Protect against concurrent repeated calls.** Two requests target the same order ID. Propose an idempotency key, how pending state is stored, and how double charging is prevented. Identify what needs database transactions/locks versus payment-provider support; do not treat in-JVM `synchronized` as sufficient across multiple service instances.

**Exercise E — Test ownership.** Suppose a real `PaymentGateway` is a closeable HTTP client with `close()`. Design `RecordingGateway` counting closes, use `try-with-resources` at the root, and verify: processing multiple checkouts does not close the client; exiting the root closes it properly per contract.

**Exercise F — Evaluate abstractions.** If `OrderService` always receives a single `InMemoryOrderStore` in a small app, is an `OrderStore` interface mandatory? Describe when concrete constructor injection is still DI and when an abstraction pays off.

**Self-check hints:**

1. A: Coordinator owns the workflow; inventory, shipping, and billing each handle their own task through contracts without calling back to advance the workflow.
2. B: `null` dependencies, partially initialized state, and call ordering becoming a hidden precondition.
3. C: `false` is a normal business decline handled smoothly; an exception can be an operational error needing distinct retry/observability policies. Neither marks the order paid in the demo.
4. D: Coordinate locks/states in durable storage, idempotency at the gateway, and multi-process safety; avoid trusting a flag inside a singleton.
5. E: Owner closes the resource after all consumers finish; services never close injected dependencies.
6. F: An interface is not mandatory for every class; concrete injection is still DI. Interfaces pay off at variation boundaries, adapter swaps, or to reduce coupling to infrastructure.

## 14. Key Takeaways

**A circular dependency between services usually signals blurred responsibility boundaries.** Do not just force a container past the cycle with setters, lazy providers, or a Service Locator. Re-examine **who owns the workflow**, extract coordination into an appropriate component, and keep each service depending only on its own narrow contracts.

After refactoring, `CheckoutCoordinator → OrderService → OrderStore` and `CheckoutCoordinator → PaymentService → PaymentGateway` form clear one-way dependency paths that can be wired at the **composition root** via **constructor injection** and tested in **plain Java**. A unidirectional design resolves coupling and construction cycles; idempotency, transactions, concurrency, scope, and ownership still require solutions matching the real system's contracts.
