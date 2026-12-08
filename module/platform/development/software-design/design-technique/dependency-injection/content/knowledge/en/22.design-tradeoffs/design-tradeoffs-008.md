# Evaluating Design Through Concrete Change Scenarios and Tests

## Learning objectives

After this lesson, you will be able to:

- Evaluate a Dependency Injection (DI) design based on **likely changes** and **tests you can write**, rather than merely counting interfaces or annotations.
- Analyze the impact of **swapping implementations**, **changing business rules**, **simulating failures**, and **changing scopes/lifecycles** on the object graph.
- Compare direct collaborator creation with `new`, constructor injection, narrowly contracted factories, and overly generic abstractions by **cost of change and complexity**.
- Identify **test seams** to replace real dependencies with fakes without starting a database, network, or DI container.
- Use a plain Java problem with both runnable examples and behavioral tests to make evidence-based design decisions.
- Write a **brief design decision record** stating assumptions, evidence, risks, and revisit triggers.

This lesson belongs to the **Design Tradeoffs** chapter of the **Dependency Injection (DI) and Inversion of Control (IoC)** module. The entire module focuses on separating *using dependencies* from *creating and assembling them*, practicing constructor injection, composition roots, scopes/lifecycles, and plain Java testing before adopting a DI container. Here, DI is not treated as an end in itself. The goal is to **choose a design that handles real changes without introducing unnecessary complexity**.

## 1. A "clean-looking" design is not necessarily the right design

Suppose two teams—actually three—build order confirmation:

- Team A writes one `CheckoutService` class that calls `new` on repository and notifier internally; fewer files, quick at first.
- Team B uses constructor injection for every collaborator, adding interfaces and a composition root; more lines, yet implementations can be swapped without editing business logic.
- Team C creates a `UniversalComponentProvider` supporting lookups for any class plus a generic plugin system, even though the app currently has only two choices.

You cannot declare A, B, or C the winner **purely by file count, constructor parameter count, or pattern count**. You must ask: will the app need to switch notification providers? Do payment failures need simulation? Will it run concurrently? Do dependencies hold closable resources? Is the framework/plugin complexity justified by concrete upcoming needs?

A useful principle:

> Evaluate design by **the cost of changes and tests the real system must sustain**, then weigh that against the cost of creating and maintaining abstractions.

That does not mean "design for every imaginable change." Every abstraction has an **upfront cost** and a **maintenance cost**: extra concepts, contracts, config sites, wiring tests, and mental load for maintainers. For an unsubstantiated change, an abstraction can make the system harder to understand.

### What should be measured?

| Dimension | Review question | Good sign |
| --- | --- | --- |
| **Change blast radius** | When swapping an adapter, how many business classes must change? | Most edits stay in adapters/composition root. |
| **Dependency leakage** | Does the service know concrete classes, endpoints, or container APIs? | Constructor states only required capabilities. |
| **Testability** | Can the service be built with fakes in plain Java? | No external services or registries needed for unit tests. |
| **Flow clarity** | Can you see from code when charging, saving, and sending happen? | Business sequence and conditions are visible. |
| **Lifecycle** | Who creates, shares, and closes clients/sessions? | Clear ownership; no accidental closing of shared resources. |
| **Structural cost** | How many interfaces/factories/routers serve only hypothetical variants? | Abstraction matches real demand. |
| **Failure contract** | When receipt sending fails after payment, what happens? | Failures and intermediate states are explicit with a recovery plan. |

These are **qualitative criteria**, not standardized benchmark scores. Line or class counts are only secondary signals; check whether those lines clarify or obscure business intent.

## 2. Choose change scenarios before choosing patterns

Let us use a **checkout and receipt** problem. The system must:

1. Call `PaymentGateway` to attempt charging.
2. If successful, call `OrderRepository.markPaid(...)`.
3. Send a receipt only when `ReceiptPolicy` permits.

In the demo, the policy is: send receipts only for **orders of 500,000 VND or more**. This exists solely to provide a changeable, testable rule—not a real-world product policy.

Consider four changes:

| Code | Plausible scenario | Acceptance criteria |
| --- | --- | --- |
| **C1 — Swap provider** | Switch demo notifier from console to email/queue adapter | Do not edit `CheckoutService`; swap object at composition root and test the new adapter. |
| **C2 — Change policy** | Switch from 500,000 VND threshold to sending receipts for all orders | Do not edit gateway/repository/notifier; new policy is independently testable. |
| **C3 — Failure testing** | Gateway declines, repository fails, or notifier throws | Simulatable with plain Java fakes; observe exact call order and side effects. |
| **C4 — Change lifecycle** | Adapter must open a fresh network session per send | Separate open/close boundary; do not force the service to hold per-request connections longer than needed. |

These scenarios are concrete enough to **stress-test the design**, without claiming the app will definitely hit all four. A quality review must state **which assumptions are certain and which still need validation**.

## 3. Option A: consumer creates its own dependencies

Counter-example (using interface names defined in Section 5):

```java
// Illustrative snippet, not a standalone runnable file.
final class RigidCheckoutService {
    private final PaymentGateway payments = new DemoPaymentGateway();
    private final OrderRepository orders = new InMemoryOrderRepository();
    private final ReceiptNotifier receipts = new ConsoleReceiptNotifier();

    CheckoutResult checkout(OrderRequest order) {
        if (!payments.charge(order)) {
            return CheckoutResult.declined();
        }
        orders.markPaid(order);
        if (order.amountVnd >= 500_000L) {
            receipts.send(order);
        }
        return CheckoutResult.paid(order.amountVnd >= 500_000L);
    }
}
```

For a demo that never swaps providers or tests failure paths, this code is straightforward. Once scenarios C1–C4 enter the picture, costs appear:

- **C1:** Edit the business class to replace `new ConsoleReceiptNotifier()` or embed infrastructure conditionals inside the service.
- **C2:** Edit the `if` expression inside the service; if multiple places compute the policy, you must hunt down and sync every spot.
- **C3:** No constructor exists to pass fakes; simulating a declined payment in isolation is difficult.
- **C4:** When the notifier opens connections/sessions itself, resource open/close logic mixes into checkout code.

### A hard-wired graph

```mermaid
flowchart LR
    S["RigidCheckoutService"] -->|calls new| P["DemoPaymentGateway"]
    S -->|calls new| R["InMemoryOrderRepository"]
    S -->|calls new| N["ConsoleReceiptNotifier"]
    S -.->|threshold if| B["Receipt rule inside method"]
```

Every decision converges inside `RigidCheckoutService`. Adding an external DI container **does not remove** the `new` calls buried inside the service. This design may be acceptable for a tiny example, provided change and testing costs are acknowledged before expanding business logic.

## 4. Option B: separating the right variation points

In this option, we define four contracts:

- `PaymentGateway`: attempt payment.
- `OrderRepository`: record paid status.
- `ReceiptNotifier`: send receipt.
- `ReceiptPolicy`: decide whether an order requires a receipt.

`CheckoutService` **knows neither** which implementations are used nor whether they are wired in plain Java or a DI container.

```mermaid
flowchart TB
    M["Main / composition root"] -->|wires| S["CheckoutService"]
    S --> P["PaymentGateway"]
    S --> R["OrderRepository"]
    S --> N["ReceiptNotifier"]
    S --> Q["ReceiptPolicy"]
    M -->|picks provider| P
    M -->|picks adapter| R
    M -->|picks provider| N
    M -->|picks policy| Q
```

This diagram shows **the kinds of edges needed**, without claiming every interface must have multiple implementations in production. Their value here is four responsibilities that can change or be tested **independently under concrete scenarios**.

### Why extract a separate policy?

If we only needed to swap `ConsoleReceiptNotifier` for another notifier, three dependencies might suffice. However, C2 requires **changing the receipt rule** without touching payment orchestration. Therefore, `ReceiptPolicy` is a justified abstraction in this problem.

If a real application had a permanent "always send receipt" rule with no planned changes and no reuse elsewhere, a simple method could be better. **Do not turn every `if` condition into an interface just to apply a pattern.**

## 5. Complete plain Java example

Save as **`Main.java`** (JDK 8 or later). Demo implementations use only memory and console; **no real money is charged, no database is written, and no real emails are sent**.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

// Data for a single checkout, not a container-managed service.
final class OrderRequest {
    final String orderId;
    final String recipient;
    final long amountVnd;

    OrderRequest(String orderId, String recipient, long amountVnd) {
        this.orderId = requiredText(orderId, "orderId");
        this.recipient = requiredText(recipient, "recipient");
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("amountVnd phải dương");
        }
        this.amountVnd = amountVnd;
    }

    private static String requiredText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(field + " không được rỗng");
        }
        return value;
    }
}

// Business contracts, free of implementation creation details.
interface PaymentGateway {
    boolean charge(OrderRequest order);
}

interface OrderRepository {
    void markPaid(OrderRequest order);
}

interface ReceiptNotifier {
    void send(OrderRequest order);
}

interface ReceiptPolicy {
    boolean shouldSend(OrderRequest order);
}

final class AmountThresholdReceiptPolicy implements ReceiptPolicy {
    private final long fromVnd;

    AmountThresholdReceiptPolicy(long fromVnd) {
        if (fromVnd <= 0) {
            throw new IllegalArgumentException("fromVnd phải dương");
        }
        this.fromVnd = fromVnd;
    }

    @Override
    public boolean shouldSend(OrderRequest order) {
        Objects.requireNonNull(order, "order");
        return order.amountVnd >= fromVnd;
    }
}

// Result only meaningful within this synchronous demo:
// payment and receipt step (if needed) returned normally.
final class CheckoutResult {
    final boolean paid;
    final boolean receiptSent;
    final String status;

    private CheckoutResult(boolean paid, boolean receiptSent, String status) {
        this.paid = paid;
        this.receiptSent = receiptSent;
        this.status = Objects.requireNonNull(status, "status");
    }

    static CheckoutResult paid(boolean receiptSent) {
        return new CheckoutResult(true, receiptSent, "PAID");
    }

    static CheckoutResult declined() {
        return new CheckoutResult(false, false, "PAYMENT_DECLINED");
    }
}

// Consumer: only uses injected dependencies.
final class CheckoutService {
    private final PaymentGateway payments;
    private final OrderRepository orders;
    private final ReceiptNotifier receipts;
    private final ReceiptPolicy policy;

    CheckoutService(PaymentGateway payments, OrderRepository orders,
                    ReceiptNotifier receipts, ReceiptPolicy policy) {
        this.payments = Objects.requireNonNull(payments, "payments");
        this.orders = Objects.requireNonNull(orders, "orders");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    CheckoutResult checkout(OrderRequest order) {
        Objects.requireNonNull(order, "order");
        if (!payments.charge(order)) {
            return CheckoutResult.declined();
        }
        orders.markPaid(order);

        boolean sendReceipt = policy.shouldSend(order);
        if (sendReceipt) {
            receipts.send(order);
        }
        return CheckoutResult.paid(sendReceipt);
    }
}

// Simulated payment adapter.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(OrderRequest order) {
        System.out.println("[DEMO] Charge " + order.amountVnd
                + " VND cho " + order.orderId);
        return true;
    }
}

// In-memory state adapter.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Boolean> paid = new HashMap<>();

    @Override
    public void markPaid(OrderRequest order) {
        paid.put(order.orderId, true);
        System.out.println("[DEMO] Mark PAID " + order.orderId);
    }

    boolean isPaid(String orderId) {
        return Boolean.TRUE.equals(paid.get(orderId));
    }
}

// Console printing adapter, sends no real email.
final class ConsoleReceiptNotifier implements ReceiptNotifier {
    @Override
    public void send(OrderRequest order) {
        System.out.println("[DEMO] Receipt " + order.orderId
                + " -> " + order.recipient);
    }
}

// Composition root: chooses implementations and rules once.
public class Main {
    public static void main(String[] args) {
        PaymentGateway payments = new DemoPaymentGateway();
        InMemoryOrderRepository orders = new InMemoryOrderRepository();
        ReceiptNotifier receipts = new ConsoleReceiptNotifier();
        ReceiptPolicy policy = new AmountThresholdReceiptPolicy(500_000L);

        CheckoutService checkout =
                new CheckoutService(payments, orders, receipts, policy);

        OrderRequest low =
                new OrderRequest("DH-LOW", "low@example.com", 120_000L);
        OrderRequest high =
                new OrderRequest("DH-HIGH", "high@example.com", 600_000L);

        CheckoutResult first = checkout.checkout(low);
        CheckoutResult second = checkout.checkout(high);
        System.out.println(first.status + ", receipt=" + first.receiptSent);
        System.out.println(second.status + ", receipt=" + second.receiptSent);
        System.out.println("HIGH persisted=" + orders.isPaid(high.orderId));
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
[DEMO] Charge 120000 VND cho DH-LOW
[DEMO] Mark PAID DH-LOW
[DEMO] Charge 600000 VND cho DH-HIGH
[DEMO] Mark PAID DH-HIGH
[DEMO] Receipt DH-HIGH -> high@example.com
PAID, receipt=false
PAID, receipt=true
HIGH persisted=true
```

Running sequentially here, `DH-LOW` sends no receipt while `DH-HIGH` does. `CheckoutService` remains **a single shared instance** across both requests; `OrderRequest` is per-call data. To change how receipts are sent, create a new `ReceiptNotifier` implementation and pass it into the constructor in `Main`; do not touch `CheckoutService`.

### Evaluating against the proposed changes

- **C1 — Swap provider:** Replace `new ConsoleReceiptNotifier()` with another adapter at the composition root. If the new adapter needs a configured client, that belongs to the wiring point or an infrastructure factory.
- **C2 — Change policy:** Replace `new AmountThresholdReceiptPolicy(...)` with another policy. `CheckoutService` continues calling `policy.shouldSend(order)`.
- **C3 — Failure testing:** Construct the service from three fakes and a fake/lambda policy with zero need for `Main`, database, SMTP, or container.
- **C4 — Change lifecycle:** If the notifier needs a fresh session per send, swap the adapter for one backed by `ReceiptSessionFactory`; `CheckoutService` still depends only on `ReceiptNotifier`.

**Business limitation:** the example is intentionally simplified. If `orders.markPaid(...)` or `receipts.send(...)` fails **after payment succeeds**, the program can leave partial side effects behind. Never assume returning `CheckoutResult.paid(...)` or using DI guarantees transactions, idempotency, or external email delivery.

## 6. Testing concrete scenarios, not just "does it run"

To verify whether DI truly enables substitutability, write a **test suite capable of proving or disproving the design choices**. We need:

1. Order below threshold: charge and mark paid, **do not send**.
2. Order at threshold: charge, mark paid, **and send**, in that exact order.
3. Gateway declines: **neither mark paid nor send**.
4. Swap policy to always-send: **without editing the service**.
5. Notifier throws after payment: observe this is a **partial failure**, without pretending automatic rollback exists.

Save **`DesignTradeoffCheck.java`** beside `Main.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class DesignTradeoffCheck {
    static final class FakePayments implements PaymentGateway {
        final List<String> events;
        boolean approved = true;
        int calls;

        FakePayments(List<String> events) {
            this.events = events;
        }

        @Override
        public boolean charge(OrderRequest order) {
            calls++;
            events.add("charge:" + order.orderId);
            return approved;
        }
    }

    static final class FakeOrders implements OrderRepository {
        final List<String> events;
        int marks;

        FakeOrders(List<String> events) {
            this.events = events;
        }

        @Override
        public void markPaid(OrderRequest order) {
            marks++;
            events.add("paid:" + order.orderId);
        }
    }

    static final class FakeReceipts implements ReceiptNotifier {
        final List<String> events;
        int sends;
        boolean failOnSend;

        FakeReceipts(List<String> events) {
            this.events = events;
        }

        @Override
        public void send(OrderRequest order) {
            sends++;
            events.add("receipt:" + order.orderId);
            if (failOnSend) {
                throw new IllegalStateException("simulated notification error");
            }
        }
    }

    static void expectEvents(List<String> actual, String... expected) {
        if (!actual.equals(Arrays.asList(expected))) {
            throw new AssertionError(
                    "Sai thứ tự: " + actual
                    + ", kỳ vọng " + Arrays.asList(expected));
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        FakePayments payments = new FakePayments(events);
        FakeOrders orders = new FakeOrders(events);
        FakeReceipts receipts = new FakeReceipts(events);
        ReceiptPolicy threshold = new AmountThresholdReceiptPolicy(500_000L);
        CheckoutService checkout =
                new CheckoutService(payments, orders, receipts, threshold);

        // Below threshold: do not send receipt.
        CheckoutResult low = checkout.checkout(
                new OrderRequest("LOW", "a@example.com", 499_999L));
        if (!low.paid || low.receiptSent || payments.calls != 1
                || orders.marks != 1 || receipts.sends != 0) {
            throw new AssertionError("Sai nhánh dưới ngưỡng");
        }
        expectEvents(events, "charge:LOW", "paid:LOW");

        // At threshold: must send after marking paid.
        events.clear();
        CheckoutResult high = checkout.checkout(
                new OrderRequest("HIGH", "b@example.com", 500_000L));
        if (!high.paid || !high.receiptSent || payments.calls != 2
                || orders.marks != 2 || receipts.sends != 1) {
            throw new AssertionError("Sai nhánh đúng ngưỡng");
        }
        expectEvents(events,
                "charge:HIGH", "paid:HIGH", "receipt:HIGH");

        // Gateway declines: must not touch repository or notifier.
        events.clear();
        payments.approved = false;
        CheckoutResult declined = checkout.checkout(
                new OrderRequest("DENIED", "c@example.com", 900_000L));
        if (declined.paid || declined.receiptSent
                || payments.calls != 3 || orders.marks != 2
                || receipts.sends != 1) {
            throw new AssertionError("Sai nhánh từ chối");
        }
        expectEvents(events, "charge:DENIED");

        // Swap policy with fake/lambda without editing CheckoutService.
        events.clear();
        payments.approved = true;
        ReceiptPolicy alwaysSend = order -> true;
        CheckoutService changedPolicy =
                new CheckoutService(payments, orders, receipts, alwaysSend);
        CheckoutResult sent = changedPolicy.checkout(
                new OrderRequest("NEW-POLICY", "d@example.com", 1L));
        if (!sent.paid || !sent.receiptSent || receipts.sends != 2) {
            throw new AssertionError("Service không dùng policy đã inject");
        }
        expectEvents(events,
                "charge:NEW-POLICY",
                "paid:NEW-POLICY",
                "receipt:NEW-POLICY");

        // Receipt send error: payment/repository already ran beforehand.
        events.clear();
        receipts.failOnSend = true;
        try {
            changedPolicy.checkout(
                    new OrderRequest("SEND-ERROR", "e@example.com", 2L));
            throw new AssertionError("Phải báo lỗi notifier");
        } catch (IllegalStateException expected) {
            if (!"simulated notification error".equals(
                    expected.getMessage())) {
                throw expected;
            }
        }
        expectEvents(events,
                "charge:SEND-ERROR",
                "paid:SEND-ERROR",
                "receipt:SEND-ERROR");

        // Reject null required dependency.
        try {
            new CheckoutService(payments, orders, null, threshold);
            throw new AssertionError("Constructor phải từ chối null");
        } catch (NullPointerException expected) {
            // Correct: detect object configuration missing a dependency.
        }

        System.out.println("PASS: thay policy, giả lập lỗi và thứ tự gọi");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java DesignTradeoffCheck.java
java DesignTradeoffCheck
```

This test starts no framework. It keeps **`CheckoutService` unchanged** when swapping the policy and toggling fake gateway/notifier behavior. `expectEvents(...)` catches bugs such as calling receipt notification **before** marking the order paid.

**Interpret tests accurately:** verifying behavior with fakes **does not prove** a real bank, database, or email service works properly. Integration tests must still check real adapter wiring, state consistency, and external error contracts.

## 7. Evaluating options with a change matrix

With concrete scenarios and tests in place, we can compare:

| Scenario | A: Inline `new` in service | B: Constructor DI + composition root | C: Generic provider/locator |
| --- | --- | --- | --- |
| **C1 — Swap notifier** | Edit service or add config branches inside business logic | Swap adapter at root; keep service | Registration can change, yet service often knows resolve keys/APIs |
| **C2 — Change policy** | Edit expression inside method | Swap `ReceiptPolicy`/config at root | If policy stays inside service, locator **solves nothing** |
| **C3 — Fake payment failure** | Hard to swap dependency if hard-coded | Pass `FakePayments` directly | Often requires setting up a fake registry/provider |
| **C4 — Per-send session** | Open/close logic easily leaks into checkout | Narrow adapter/factory manages lifecycle | Possible, yet scope and ownership easily obscured |
| **Upfront cost** | Few classes/minimal config | Several interfaces, constructors, and root | More mechanisms, registrations, and rules |
| **Watch out for** | High coupling and poor test seams | Avoid useless interfaces; keep root clear | Avoid turning providers into Service Locators or magic registries |

**Conclusion under assumptions C1–C4:** Option B wins because it places variation points at the right boundaries. This is a **conditional conclusion**, not a universal law that "four interfaces are always good." If the product has no C2 need, you can drop `ReceiptPolicy` and simplify; if per-operation sessions are needed, you can add a factory inside the adapter without overhauling the entire architecture.

### Do not confuse "fewer lines edited" with "lower risk"

Changing one config line to point to a new email provider does not make the change **safe**. The new adapter may differ in:

- Definition of **completion**: synchronous send, queued acceptance, or end-user delivery.
- Timeouts, retries, idempotency, and network error modes.
- Client, session, transaction, or connection acquisition/closing rules.
- Scope and thread-safety requirements compared to a console adapter.

Change evaluation must pair **code edit locations** with **contract compatibility** and matching tests. DI lowers coupling; it does not replace system testing or business error design.

## 8. Option C: overly broad abstractions are also a tradeoff

Suppose for "maximum flexibility," a team designs:

```java
// Counter-example, hypothetical API; not used with Main.java.
interface UniversalProvider {
    <T> T resolve(Class<T> type, String key);
}

final class RegistryCheckoutService {
    private final UniversalProvider provider;

    RegistryCheckoutService(UniversalProvider provider) {
        this.provider = provider;
    }

    void sendReceipt(OrderRequest order) {
        ReceiptNotifier notifier =
                provider.resolve(ReceiptNotifier.class, "primary");
        notifier.send(order);
    }
}
```

Now the constructor shows only `UniversalProvider`; the real requirement (`ReceiptNotifier`) hides inside the method body. Renaming the `primary` key or changing the registry API breaks the service. Furthermore, whether `resolve(...)` returns a singleton, transient, or request-scoped object is unclear to readers.

A **narrow factory** differs in that its contract provides **only one meaningful capability**:

```java
interface ReceiptSession extends AutoCloseable {
    void send(OrderRequest order);
    @Override void close();
}

interface ReceiptSessionFactory {
    ReceiptSession open(String requestId);
}
```

This illustrative API snippet is independent of the main example. If a notifier needs per-operation sessions, an adapter can inject `ReceiptSessionFactory`, open a session, and close it within a single `send(...)`. Callers cannot use that factory to pull arbitrary repositories or gateways. That is **just enough abstraction for change C4**.

**Using a provider or registry is not inherently wrong.** Composition roots and framework integration layers may need general registration/resolution tools. Trouble arises when **business logic** depends directly on that tool instead of stating the collaborators it needs.

## 9. Scope and lifecycle can overturn design conclusions

Change the assumption: the new email provider opens a network session on every send. Putting an `EmailSession` into the constructor of a long-lived shared `CheckoutService` risks:

- Reusing an already-closed session;
- Unsafely sharing per-request state across threads;
- Closing the session after one request and breaking subsequent requests.

A better design keeps `CheckoutService` with a stable `ReceiptNotifier`, while the notifier uses a factory:

```mermaid
flowchart LR
    C["CheckoutService (shared)"] --> N["EmailReceiptNotifier"]
    N --> F["ReceiptSessionFactory"]
    F -.->|open per send| A["ReceiptSession A"]
    F -.->|open for next| B["ReceiptSession B"]
```

API example:

```java
// Illustrates adapter structure only; requires classes/interfaces from prior snippets.
final class EmailReceiptNotifier implements ReceiptNotifier {
    private final ReceiptSessionFactory sessions;

    EmailReceiptNotifier(ReceiptSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions, "sessions");
    }

    @Override
    public void send(OrderRequest order) {
        try (ReceiptSession session = sessions.open(order.orderId)) {
            session.send(order);
        }
    }
}
```

This extension assumes **synchronous** sending and that `ReceiptSession.send(...)` finishes using the session before returning. With an asynchronous API, **never** close the session immediately upon receiving a `CompletionStage`; keep it open until actual completion.

### Lifecycle reference table

| Object | Suggested scope in example | Ownership rule |
| --- | --- | --- |
| `CheckoutService` | Reusable if holding no per-request state | Never closes shared gateways/notifiers itself. |
| `PaymentGateway` | Matches client/adapter scope | Composition root or container manages created resources. |
| `ReceiptPolicy` | Shareable when immutable | If runtime flags are needed, define read timing and caching. |
| `ReceiptSessionFactory` | Reusable to open per-operation sessions | Manages underlying client/pool per contract. |
| `ReceiptSession` | Single send or pool-leased handle | Assigned owner closes session right after final use. |
| `OrderRequest` | Data for a single operation | Never stored in mutable fields of a shared service. |

A DI container can automate instantiation, injection, and scope management, yet **cannot automatically know** when a session is truly done on the business side if work continues on another thread. Tradeoff evaluation must examine **usage patterns**, not just singleton/prototype annotations.

## 10. When is a simpler design actually better?

To avoid turning a DI lesson into "every class needs an interface," look at another case:

```java
// Value object: each fee calculation can create a fresh result.
final class Money {
    final long vnd;

    Money(long vnd) {
        if (vnd < 0) {
            throw new IllegalArgumentException("vnd phải >= 0");
        }
        this.vnd = vnd;
    }
}
```

If a method creates `new Money(total)`, that is generally **not a dependency leak**. `Money` is a data value, not a configured client or long-lived resource. Creating `MoneyFactoryProviderManager` and injecting it into every service harms readability without helping any of C1–C4.

Cases where **no new abstraction may be needed**:

- A small, pure calculation with no resources, used inside one class.
- A DTO or value object with a clear constructor.
- A highly stable implementation needing no fake to test differently.
- A simple feature where a new abstraction merely moves a few `new` lines to another file.

Cases **usually worth a clear contract**:

- Infrastructure providers that can swap by environment or vendor.
- Side effects needing deterministic error simulation in unit tests.
- Resources with lifecycles distinct from the consumer, needing factories/ownership.
- Business rules with real variants or independent rates of change.

The choice depends on **context**, not on how many patterns are applied.

## 11. Evaluating through a simulated change rehearsal

Instead of debating abstractly whether "this architecture is flexible," run a **change rehearsal** on paper or in an experimental branch:

1. **Phrase the requirement as a concrete change:** "Swap notifier to a queue adapter while keeping checkout logic," rather than "the system must be extensible."
2. **Name boundaries that must stay untouched:** `CheckoutService`, business signatures, and the charge → mark → notify sequence must hold.
3. **List every edit location:** adapters, composition root, config, contract tests, or business service?
4. **Build minimal tests:** fake payment returning false, fake notifier throwing, boundary policy values; how much infrastructure is needed to run them?
5. **Inspect the object graph:** which clients are shared; which requests/sessions are short-lived; who closes resources?
6. **Check failures after side effects:** could retries double-charge? Are idempotency/outbox or intermediate states needed?
7. **Measure added complexity:** were any abstractions or config branches added that serve no confirmed scenario?
8. **Record the decision with revisit conditions:** e.g., "keep policy interface because two policies exist," "omit plugin registry until dynamic loading is required."

### Sample brief decision record

| Field | Sample entry |
| --- | --- |
| **Problem** | Checkout needs swappable notifiers and gateway failure testing without editing business logic. |
| **Options compared** | A: inline creation; B: constructor DI; C: generic provider. |
| **Target scenarios** | C1 swap notifier, C2 change policy, C3 simulate failures, C4 per-operation session. |
| **Choice** | B: clear contracts and composition root; narrow factory only when C4 arrives. |
| **Expected benefits** | Plain Java fake tests; adapter swaps at root; clear ownership. |
| **Accepted costs** | Extra interfaces, constructor parameters, and a composition area to maintain. |
| **Remaining risks** | Payment succeeds yet notifier fails; needs dedicated state/idempotency handling. |
| **Revisit trigger** | Simplify if no real policy variants emerge; evaluate a registry only if dynamic plugins are required. |

This is not a mandatory form for every commit. It helps when a team is debating an **architectural tradeoff** and needs clear rationale to revisit later.

## 12. Common misconceptions

| Misconception | Accurate view |
| --- | --- |
| "More interfaces mean better design." | Interfaces only add value if they capture useful contracts and lower real change/testing costs. |
| "Fewer lines of code are always easier to maintain." | Short code that hides `new` dependencies can be costly when swapping providers or simulating errors. |
| "A DI container guarantees extensibility." | Containers only wire according to your design; responsibilities and contracts must still be sound. |
| "Using `Map<String, Object>` handles every case." | Generic registries hide dependencies, scopes, and config errors from consumers. |
| "Swapping an adapter without editing the service needs no tests." | Network contracts, completion semantics, errors, and resource handling of the new adapter still need testing. |
| "Passing unit tests with fakes means the real system is safe." | Wiring, integration, and partial side effects must still be tested. |
| "Factories are always better than injecting instances." | Factories fit per-operation creation; stable dependencies should usually be injected directly. |
| "With DI, `new` is never used." | Calling `new` for value objects, DTOs, and inside the composition root is completely valid. |
| "Singleton scope implies thread safety." | Scope controls instance sharing; thread safety depends on implementation and usage. |
| "Design tradeoffs cannot be measured." | Concrete change scenarios, tests, and object graphs make them measurable even without a universal score. |

## 13. Applied exercise

A ticketing system uses `TicketService` for three tasks: saving tickets, charging payment, and sending notifications. Currently, the service creates `new EmailSender()` directly, while the repository is constructor-injected.

The team receives three new requirements:

- **Requirement A:** test environments must never send real emails.
- **Requirement B:** when payment is declined, do not create a ticket or send a notification.
- **Requirement C:** a new email provider requires a separate session per send.

Answer:

1. For Requirement A, should you edit the **service** or introduce `TicketNotifier` and swap implementations at the **composition root**? What fakes does an isolated unit test need?
2. For B, what call sequence must be asserted? Should tests check only the return value and ignore side effects?
3. For C, should you inject **one session** directly into a shared service or use `TicketNotifier` with a per-operation session factory? Who has authority to close the session?
4. If the product never adds another repository provider, should interfaces still be created indiscriminately? What evidence guides the choice?
5. If charging succeeds yet ticket persistence fails, can DI serve as a rollback mechanism?

**Answer hints:** (1) Move notifier selection to the composition root; a fake notifier guarantees tests send no real emails. (2) Assert `charge` declined → no `save`, no `send` using a fake event trace and counters. (3) Inject a stable notifier backed by a narrow factory; the adapter opens/closes sessions per contract while the service never holds a request session. (4) Not necessarily; weigh the value of test seams and real variation before adding abstractions. (5) No. You must design appropriate transactions, idempotency, compensation/outbox, or workflows; DI only separates and wires collaborators.

**Conclusion:** Design tradeoffs in DI are not a binary choice between "framework" and "no framework," or between "fewer classes" and "more classes." Start from **justified changes, observable tests, and scope/lifecycle rules**, then pick **just enough** abstraction to lower coupling while keeping business flows clear. When a design survives concrete scenarios in plain Java, moving it into a DI container later is mostly changing **creation and wiring**, not rewriting consumer dependency semantics.
