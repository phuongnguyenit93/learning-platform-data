# Breaking Cycles by Separating Responsibilities or Reversing Coordination Direction

## Learning Objectives

After this lesson, you will be able to:

- Look at an **object graph** and identify dependency cycles between components rather than seeing only a startup error.
- Distinguish **reference/dependency cycles** from **infinite recursion**; a cycle in a graph does not necessarily make a program loop forever, yet it can make wiring, testing, and lifecycle management difficult.
- Break cycles by **extracting orchestration responsibility**, **moving shared capabilities into an independent component**, or **reversing the direction of information exchange**.
- Explain why merely adding an interface, switching to setter injection, or deferring object creation may **fail to eliminate** the actual dependency cycle.
- Wire an acyclic graph using **constructor injection** in plain Java, then test it with fakes before using a DI container.

This lesson belongs to the **Object Graph** chapter under **Dependency Injection (DI)** and **Inversion of Control (IoC)**. The central idea is separating **using** dependencies from **creating and wiring** them. When encountering a dependency cycle, re-examine the responsibility relationships among objects rather than just looking for tricks to make a container initialize them.

## 1. How Do Dependency Cycles Arise?

By convention in this lesson, an edge `A → B` means **A needs/uses B**. A cycle occurs when following dependency edges brings you back to the starting vertex:

```mermaid
flowchart LR
    A["OrderService"] -->|"needs payment processing"| B["PaymentService"]
    B -->|"needs order update"| A
```

Suppose `OrderService` calls `PaymentService.pay(...)`, while `PaymentService` calls `OrderService.markPaid(...)` once payment succeeds. Both services now have a reason to hold references to each other.

A condensed code version might look like this (this is a **structural illustration**, not a complete Java program):

```java
final class OrderService {
    private final PaymentService payments;

    OrderService(PaymentService payments) {
        this.payments = payments;
    }

    void checkout(Order order) {
        payments.pay(order);
    }

    void markPaid(String orderId) {
        // Update order status.
    }
}

final class PaymentService {
    private final OrderService orders;

    PaymentService(OrderService orders) {
        this.orders = orders;
    }

    void pay(Order order) {
        // If payment succeeds:
        orders.markPaid(order.id);
    }
}
```

At the **type** level, we already have two edges `OrderService → PaymentService` and `PaymentService → OrderService`. If both dependencies are required in constructors and neither instance already exists, we cannot wire these two objects directly with ordinary `new` calls: creating `OrderService` requires `PaymentService`, yet creating `PaymentService` requires `OrderService`.

A DI container may detect the cycle and fail, or some frameworks provide proxies/lazy references to handle certain cases. The fact that a framework can instantiate them **does not prove that responsibilities between the two services are well separated**.

### Three Relationships Not to Conflate

| Relationship | Question | Example |
| --- | --- | --- |
| **Type-level dependency** | Which contract or type B must class A know? | `OrderService` has a `PaymentService` field. |
| **Runtime instance reference** | Which concrete instance does object A hold a reference to? | `orders` holds `payments`, and `payments` holds `orders`. |
| **Call order** | When running an operation, which method calls which method? | `checkout()` calls `pay()`, then `pay()` calls `markPaid()`. |

A reference cycle **is not the same as** infinite recursion: `markPaid()` might simply update state and return. Conversely, a method can recurse infinitely even without two mutually referencing instances. We are addressing **cycles in the dependency graph and wiring**, not assuming a `StackOverflowError`.

## 2. Reading the Cycle by Responsibility: Why Do Both Sides Need Each Other?

Before editing code, answer two questions:

1. `OrderService` needs a **payment capability** to complete the checkout process.
2. Does `PaymentService` truly need the **entire OrderService**, or does it only need to **report the payment outcome** so another component updates order status?

Ordinarily, calling a payment gateway and saving order state are **two distinct responsibilities**. `PaymentService` does not need to know how orders are managed. The dependency cycle shows that responsibility for **orchestrating the business sequence** is split across both services.

We can divide the system into three capabilities:

- `OrderRepository`: reads orders and updates payment status.
- `PaymentGateway`: attempts payment and returns the result.
- `ReceiptSender`: sends a confirmation notification once the order is paid.

Then assign **a single orchestrator**, `CheckoutWorkflow`, to decide the call order across these three capabilities. Within this example, sending the receipt depends on payment succeeding.

```mermaid
flowchart TB
    W["CheckoutWorkflow<br/>(orchestration)"] -->|"find and update order"| R["OrderRepository"]
    W -->|"attempt payment"| P["PaymentGateway"]
    W -->|"send confirmation"| N["ReceiptSender"]
```

The new graph **has no dependency paths pointing back to `CheckoutWorkflow`**. The three lower components do not call one another for orchestration. `CheckoutWorkflow` does not care how they are created; its constructor simply accepts the capabilities it needs.

### What Changed?

| Before | After |
| --- | --- |
| `OrderService` calls `PaymentService`. | `CheckoutWorkflow` calls `PaymentGateway`. |
| `PaymentService` calls back `OrderService.markPaid(...)`. | `PaymentGateway` **returns a result** to `CheckoutWorkflow`. |
| Both services participate in driving the process. | One workflow decides when to update the order and send confirmation. |
| Both constructors can need each other. | Dependencies are created first; the workflow is created afterward. |

This combines **extracting orchestration responsibility** with **reversing result exchange**: the payment gateway returns data, and the orchestrating component decides the next step.

## 3. Complete Java Example: From Dependency Cycle to Acyclic Graph

The program below uses **plain Java**, simulating an in-memory order store, successful payment, and console confirmation. It does not connect to real payment or email systems. Save the entire code to **`Main.java`**:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

// Order data passed between components.
final class Order {
    final String id;
    final String email;
    final long amountVnd;

    Order(String id, String email, long amountVnd) {
        this.id = Objects.requireNonNull(id, "id");
        this.email = Objects.requireNonNull(email, "email");
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("amountVnd must be positive");
        }
        this.amountVnd = amountVnd;
    }
}

// Three separate contracts, with no back-reference to the workflow.
interface OrderRepository {
    Order findById(String orderId);
    void markPaid(String orderId);
}

interface PaymentGateway {
    boolean charge(String orderId, long amountVnd);
}

interface ReceiptSender {
    void send(String email, String orderId);
}

final class CheckoutWorkflow {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final ReceiptSender receipts;

    CheckoutWorkflow(OrderRepository orders, PaymentGateway payments,
                     ReceiptSender receipts) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.payments = Objects.requireNonNull(payments, "payments");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
    }

    boolean checkout(String orderId) {
        Order order = orders.findById(orderId);
        if (order == null) {
            throw new IllegalArgumentException("Order not found: " + orderId);
        }

        boolean paid = payments.charge(order.id, order.amountVnd);
        if (!paid) {
            return false;
        }

        orders.markPaid(order.id);
        receipts.send(order.email, order.id);
        return true;
    }
}

// Demo implementation: keeps data in memory.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();
    private final Map<String, Boolean> paid = new HashMap<>();

    void add(Order order) {
        orders.put(order.id, order);
        paid.put(order.id, false);
    }

    @Override
    public Order findById(String orderId) {
        return orders.get(orderId);
    }

    @Override
    public void markPaid(String orderId) {
        if (!orders.containsKey(orderId)) {
            throw new IllegalArgumentException("Order not found: " + orderId);
        }
        paid.put(orderId, true);
        System.out.println("[DEMO] Recorded PAID status for " + orderId);
    }

    boolean isPaid(String orderId) {
        return Boolean.TRUE.equals(paid.get(orderId));
    }
}

final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(String orderId, long amountVnd) {
        System.out.println("[DEMO] Charged " + amountVnd
                + " VND for " + orderId);
        return true;
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(String email, String orderId) {
        System.out.println("[DEMO] Confirmation for order " + orderId
                + " sent to " + email);
    }
}

// Composition root: create components and wire them together.
public class Main {
    public static void main(String[] args) {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        repository.add(new Order("DH-07", "customer@example.com", 120_000L));

        PaymentGateway gateway = new DemoPaymentGateway();
        ReceiptSender sender = new ConsoleReceiptSender();
        CheckoutWorkflow workflow = new CheckoutWorkflow(repository, gateway, sender);

        boolean success = workflow.checkout("DH-07");
        System.out.println("Payment succeeded: " + success);
        System.out.println("Order is PAID: " + repository.isPaid("DH-07"));
    }
}
```

Run with the JDK:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[DEMO] Charged 120000 VND for DH-07
[DEMO] Recorded PAID status for DH-07
[DEMO] Confirmation for order DH-07 sent to customer@example.com
Payment succeeded: true
Order is PAID: true
```

### Tracing the Wiring Steps

| Order | Code in `Main` | Role |
| --- | --- | --- |
| 1 | `new InMemoryOrderRepository()` | Creates the order store, needing no workflow. |
| 2 | `new DemoPaymentGateway()` | Creates the provider implementing `PaymentGateway`. |
| 3 | `new ConsoleReceiptSender()` | Creates the provider implementing `ReceiptSender`. |
| 4 | `new CheckoutWorkflow(repository, gateway, sender)` | **Constructor injection**: wires the three dependencies into the consumer. |
| 5 | `workflow.checkout("DH-07")` | Runs business logic on the completed graph. |

`CheckoutWorkflow` never calls `new DemoPaymentGateway()` or looks up dependencies in a container. This keeps a crisp boundary between **use** and **creation/wiring**, while letting each provider be swapped at the composition root.

Instance-level graph for this run:

```mermaid
flowchart LR
    W["workflow : CheckoutWorkflow"] --> R["repository : InMemoryOrderRepository"]
    W --> G["gateway : DemoPaymentGateway"]
    W --> S["sender : ConsoleReceiptSender"]
```

**Limitations of the example:** if payment succeeds but `markPaid(...)` or `send(...)` fails, a real system must design retries, idempotency, intermediate state persistence, or compensation. Breaking a dependency cycle **does not automatically solve** consistency across operations with side effects.

## 4. Second Approach: Reversing Coordination Direction by Passing Required Data

Not every cycle demands a new workflow. Sometimes two services reference each other because one service **queries back** for data the caller already possesses.

For example, `AccountService` needs to send a welcome email, so it holds `WelcomeSender`. But `WelcomeSender` holds `AccountService` solely to call `accountService.findEmail(userId)`:

```mermaid
flowchart LR
    A["AccountService"] -->|"sendWelcome(userId)"| W["WelcomeSender"]
    W -->|"findEmail(userId)"| A
```

If `AccountService` already has the email address after creating the account, `WelcomeSender` **does not need to know** `AccountService`. We adjust the contract so the caller passes the needed data:

```java
interface WelcomeSender {
    void sendWelcome(String email);
}

final class AccountService {
    private final UserRepository users;
    private final WelcomeSender welcomeSender;

    AccountService(UserRepository users, WelcomeSender welcomeSender) {
        this.users = users;
        this.welcomeSender = welcomeSender;
    }

    void register(String userId, String email) {
        users.save(userId, email);
        welcomeSender.sendWelcome(email);
    }
}

interface UserRepository {
    void save(String userId, String email);
}
```

This is an **API illustration** independent of `Main.java` in section 3. `WelcomeSender` only needs the email to send, while `AccountService` is responsible for account creation. The two dependencies are now:

```mermaid
flowchart LR
    A["AccountService"] --> U["UserRepository"]
    A --> W["WelcomeSender"]
```

We removed the edge `WelcomeSender → AccountService` by **pushing required data through parameters**. Reversing information flow this way makes sense when the email is data for **a single call**. Do not pass the entire `AccountService` or an `ApplicationContext` into the sender just so it can access one value.

If the sender needs several related pieces of data, pass a small DTO such as `WelcomeMessage(userId, email, locale)` instead of many scattered parameters. The DTO should hold only required data; never turn it into a bag of services or a general-purpose container.

## 5. Third Approach: Extracting Shared Capability into an Independent Component

Another situation: two services go back and forth because both hold part of a reusable rule. For example:

- `InvoiceService` calls `ShippingService` to calculate shipping fees.
- `ShippingService` calls `InvoiceService` to retrieve discount/tax rules used in calculating shipping.

If that calculation rule does not truly belong exclusively to `InvoiceService`, extract it into an independent `PricingPolicy`. Each service then depends **directly on what it needs**:

```mermaid
flowchart TB
    I["InvoiceService"] --> P["PricingPolicy"]
    S["ShippingService"] --> P
    I -->|"if shipping result is genuinely needed"| S
```

This graph has no `ShippingService → InvoiceService` edge. The separation makes clear that both sides use **a shared rule**, rather than forcing one service to act as a utility bucket for the other.

However, **do not extract a class merely to erase an arrow from a diagram**. `PricingPolicy` must carry a meaningful business responsibility, a clear contract, and be independently testable. If the new class simply calls around through the old services, the actual cycle may still exist at the instance or call level.

## 6. Approaches That Look Like They Broke the Cycle but Actually Haven't

### 6.1. Merely Adding an Interface

Suppose `OrderService` is changed to depend on `PaymentPort` instead of `PaymentService`:

```java
interface PaymentPort {
    void pay(Order order);
}

// OrderService holds PaymentPort, yet the PaymentPort implementation
// still holds a reference to OrderService to call markPaid(...).
```

If runtime still wires `orders → paymentsImplementation → orders`, **the reference cycle remains**. An interface can invert **source-code** dependency direction, but it does not automatically change how two instances need and retain each other. Draw **both the type graph and the instance graph**, then ask which arrow truly disappeared.

### 6.2. Switching to Setter Injection to Instantiate Sequentially

A common workaround is creating `A` without `B`, creating `B` referencing `A`, then calling `A.setB(b)`. That can let initialization run, but:

- The final graph still has `A → B → A`.
- There is an interval where `A` is invalid or unconfigured.
- Ordering, testing, and thread safety become harder.

Setter injection has its place for **optional or legitimately mutable** dependencies, but it should not be the default way to mask a cycle among required dependencies.

### 6.3. Using `Supplier`, Lazy Proxies, or `Provider<T>`

Injecting a factory/lazy reference can **defer** fetching `B` until a method on `A` is invoked. That can be appropriate when an object is **short-lived** or **contextually selected**, yet if at runtime `A` still needs `B` and `B` still needs `A`, the overlapping responsibility has not disappeared.

Similarly, moving all `new` calls into a DI container or calling `container.getBean(...)` from a service only changes the lookup mechanism. **A container does not replace deciding who orchestrates whom.**

### 6.4. Switching to Events Just to Avoid a Constructor Cycle

Events/callbacks can fit if business logic genuinely needs processing **after** an event occurs without requiring an immediate result. For instance, payment publishes `PaymentAccepted` and an independent handler updates information under eventual consistency.

However, an event bus may still hold references to handlers; draw the full **runtime** graph of the bus, publishers, handlers, and sub-dependencies. Never assume events automatically eliminate all cycles. You must also define ordering, transactions, failures, retries, idempotency, and when the outcome is considered complete. If business logic must update the order **synchronously before returning**, a workflow that returns a direct result is usually easier to reason about than asynchronous events.

## 7. Scope and Lifecycle Can Also Expose Dependency Cycles

Even an acyclic graph must manage **scope** properly. For example, `CheckoutWorkflow` is created once and reused across requests, while current customer details are **per-call** data. Never store `currentCustomer` in a mutable field on a shared workflow just to avoid passing parameters.

| Component | Suitable lifecycle | Notes |
| --- | --- | --- |
| `CheckoutWorkflow` | One reusable instance if holding no request state | Constructor receives stable dependencies. |
| `PaymentGateway` | Shared client if implementation is thread-safe | Creator manages configuration and shared resources. |
| `Order` | Single-operation data | Passed or loaded per operation; does not belong in a container. |
| Closeable transaction/session | Single operation or request | Inject a narrow factory if a new session must be opened; specify who closes it. |

Some DI containers even fail when a short-scoped dependency is injected directly into a long-lived consumer. The fix is aligning lifecycle boundaries properly, not hiding everything behind a lazy reference.

In plain Java, if a separate payment session must be created per call, inject a `PaymentSessionFactory` into the workflow and open/close the session inside the handling method. The factory should provide **only the exact resource type needed**; avoid passing the entire `Container` into the workflow. **A factory is not an automatic cycle breaker**: if the factory holds the workflow to call back into it, revisit the graph.

## 8. Testing the Graph After Breaking the Cycle in Plain Java

No DI container is needed to verify that `CheckoutWorkflow` coordinates its three dependencies per contract. Create fakes that record invocations, then test both the **success** and **payment rejected** paths.

Save **`CheckoutWorkflowCheck.java`** alongside `Main.java`:

```java
public class CheckoutWorkflowCheck {
    static final class FakeOrders implements OrderRepository {
        final Order order = new Order("DH-T", "test@example.com", 70_000L);
        int finds;
        int marks;

        @Override
        public Order findById(String orderId) {
            finds++;
            return order.id.equals(orderId) ? order : null;
        }

        @Override
        public void markPaid(String orderId) {
            marks++;
        }
    }

    static final class FakePayments implements PaymentGateway {
        boolean approved = true;
        int charges;
        long lastAmount;

        @Override
        public boolean charge(String orderId, long amountVnd) {
            charges++;
            lastAmount = amountVnd;
            return approved;
        }
    }

    static final class FakeReceipts implements ReceiptSender {
        int sends;
        String lastEmail;

        @Override
        public void send(String email, String orderId) {
            sends++;
            lastEmail = email;
        }
    }

    public static void main(String[] args) {
        FakeOrders orders = new FakeOrders();
        FakePayments payments = new FakePayments();
        FakeReceipts receipts = new FakeReceipts();
        CheckoutWorkflow workflow = new CheckoutWorkflow(orders, payments, receipts);

        boolean succeeded = workflow.checkout("DH-T");
        if (!succeeded || orders.finds != 1 || orders.marks != 1
                || payments.charges != 1 || payments.lastAmount != 70_000L
                || receipts.sends != 1
                || !"test@example.com".equals(receipts.lastEmail)) {
            throw new AssertionError("Success path is incorrect");
        }

        // Reuse workflow, but the gateway rejects the second payment.
        payments.approved = false;
        boolean failed = workflow.checkout("DH-T");
        if (failed || orders.finds != 2 || orders.marks != 1
                || payments.charges != 2 || receipts.sends != 1) {
            throw new AssertionError("Must not update/send when payment fails");
        }

        System.out.println("PASS: workflow coordinates dependencies properly");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java CheckoutWorkflowCheck.java
java CheckoutWorkflowCheck
```

The test needs only **three fakes**, because `CheckoutWorkflow`'s constructor openly declares all required collaborators. There is no need to wire `OrderService` and `PaymentService` into a circular pair, and no container or infrastructure startup is required. It verifies coordination relationships; transactional guarantees and network failures require integration tests in real development.

## 9. Process for Identifying and Breaking Cycles in a Codebase

1. **Draw edges in the right direction:** for each class, write `consumer → dependency` from constructors/fields and calls. Do not confuse execution sequence with dependency direction.
2. **Find cycles:** start at a service and follow edges; if you return to a vertex already on the current path, there is a cycle. In large graphs, DFS or finding **strongly connected components (SCC)** helps identify groups of components participating in cycles.
3. **Inspect each edge in the cycle:** why does `A` need `B`? Does it need the entire service or just a value, event, or specific capability?
4. **Locate orchestration responsibility:** if two services call back into each other to chain business steps, consider a dedicated workflow/coordinator; sub-steps should return results through their contracts.
5. **Extract shared logic if present:** if two services just need a common rule, extract it into an independent component with a clear responsibility.
6. **Replace back-queries with input data:** if the callee only needs data the caller already has, pass it via parameters or a small DTO.
7. **Redraw both type and instance graphs:** verify which edges actually vanished; do not rely merely on whether the program compiles or a container boots.
8. **Wire from leaf nodes at the composition root:** create repository/gateway/sender first, orchestrating consumers afterward; verify scopes and resource ownership.
9. **Test independently:** replace each dependency with a fake, verify success/failure paths, and avoid unnecessary reverse calls.

### Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Dependency cycles always cause `StackOverflowError`." | Reference cycles and infinite recursion are two different phenomena. |
| "Just turning one side into an interface removes the cycle." | Check the **instance** graph; the implementation may still hold a reference back to the consumer. |
| "Setter injection / lazy references already broke the cycle." | They may only enable construction while the final usage graph remains cyclic. |
| "Putting all logic into one huge class is best." | A workflow should only orchestrate; each dependency keeps its specialized, testable responsibility. |
| "Creating an event bus eliminates all coupling." | Inspect the handler registration graph along with sync/async semantics, errors, and consistency. |
| "The DI container will resolve cyclic design automatically." | Containers wire according to the designed model; responsibility boundaries remain the developer's job. |

## 10. Applied Exercise

Consider two services:

```text
ReservationService → BillingService
BillingService → ReservationService
```

`ReservationService.reserve(...)` calls billing. `BillingService` then calls `ReservationService.confirm(...)` after collecting payment.

Answer for yourself:

1. Is the cycle in the type graph, the instance graph, or both if each service holds a reference to the other?
2. If `BillingService` only needs to return `PaymentResult`, which component should receive the result and call `ReservationRepository.confirm(...)`?
3. If `BillingService` calls back only to fetch `currency` that the caller already knows, what contract change eliminates that edge?
4. If `Provider<ReservationService>` is used inside billing, what remains **unresolved** at the responsibility level?

**Hints:** (1) Both, if the two instances actually retain references back to each other. (2) A `ReservationWorkflow` or coordinator responsible for calling billing and then updating the reservation; billing only handles payment. (3) Pass `currency` in the relevant call or payment request DTO instead of calling back into the reservation service. (4) A provider can defer creating/fetching the instance, yet billing still knows and needs the reservation service; the responsibility cycle remains intact.

A good graph does not necessarily have the fewest classes; what matters is that every edge has a **clear business reason**, required dependencies are explicit, and **orchestration flows in a consistent direction**. When adopting a DI container, these cycle-breaking principles stay the same: design and wire objects so they collaborate through concrete contracts without having to instantiate or look up each other in reverse.
