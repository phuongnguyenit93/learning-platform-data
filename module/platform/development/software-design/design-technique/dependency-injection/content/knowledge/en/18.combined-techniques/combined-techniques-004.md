# Assembling a Chain of Responsibility and Enforcing Processing Order

## Learning Objectives

After this lesson, you will be able to:

- Describe **Chain of Responsibility** and a **processing pipeline**, explaining when the current step forwards work to the next step and when it is permitted to stop the chain.
- Distinguish **object creation order** from **step execution order**, and determine which step must strictly precede another.
- Assemble steps via **constructor injection** at the **composition root**, without letting processing steps `new` the next step or look up a DI container.
- Design contracts for results, errors, **short-circuiting**, per-request state, and resource management responsibilities.
- Test processing order, early-stop branches, and side effects in **plain Java** before moving wiring into a DI container.

This lesson belongs to the **Combined Techniques** chapter of the **Dependency Injection (DI) and Inversion of Control (IoC)** module. Instead of injecting a single dependency, we compose multiple components into an ordered **collaborating chain**. DI separates *using processing steps* from *creating and connecting them*; Chain of Responsibility structures how each step **handles or forwards**.

## 1. What Problem Does a Chain of Responsibility Solve?

Suppose a checkout flow needs to perform:

1. **Validation:** verify order ID, contact address, and valid amount.
2. **Risk check:** apply policy to decide whether the order may proceed to payment.
3. **Payment:** call a simulated payment gateway.
4. **Receipt:** issue a confirmation notification after payment succeeds.
5. **Complete:** return the final result to the caller.

This order carries business meaning: you should not charge before checking risk; you should not send a paid confirmation before payment is approved.

```mermaid
flowchart LR
    V["Validate"] -->|valid| R["Risk check"]
    V -->|invalid| X["REJECTED"]
    R -->|allowed| P["Payment"]
    R -->|denied| X
    P -->|succeeded| N["Receipt"]
    P -->|failed| X
    N --> C["Complete"]
```

At each step, one of two things happens:

- **Forward:** the current step finishes its responsibility and calls the **next step**.
- **Stop the chain (short-circuit):** the step decides not to invoke the next step, returning a rejection result or raising an error per contract.

In classical Chain of Responsibility, a handler either **handles the request itself** or **passes it** to the next handler. In the *middleware/pipeline* variant used in this lesson, several steps **must run sequentially if prior steps allow**, and any step can stop early. This distinction prevents the misconception that “only one handler ever runs for each request.”

### Why Combine with DI?

Without DI, a step might instantiate the next step directly:

```java
// Counter-example, purely to illustrate the idea:
class HardCodedValidation {
    void process(CheckoutRequest request) {
        // Hard-codes both creation and ordering of downstream steps:
        new HardCodedRiskCheck(new HardCodedPaymentStep())
                .process(request);
    }
}
```

Then changing an implementation, changing order, or testing one step forces modifying or constructing many related objects. We want each step to know only **the contract it needs**, while the composition root controls the whole chain. The counter-example is not standalone runnable code; `HardCoded...` classes are illustrative names only.

## 2. Two Different Orders: Creation and Execution

An object graph can be built **back-to-front** yet **executed front-to-back**. For instance, when building a chain by wrapping sequentially from the last step:

```text
Create terminal handler
  -> wrap ReceiptStep
  -> wrap PaymentStep
  -> wrap RiskStep
  -> wrap ValidationStep

When invoked:
ValidationStep -> RiskStep -> PaymentStep -> ReceiptStep -> terminal
```

These two orders do not conflict. The composition root can use a reverse loop to **link the chain**, while business logic executes in the **declared order**. Never rely on source-file order, class-scanning order, or bean-creation order as a substitute for an **explicit ordering rule**.

| Order type | Who decides? | Example | What to verify |
| --- | --- | --- | --- |
| **Instantiation order** | Composition root or DI container | Create gateway before creating `PaymentStep` | Each step receives valid dependencies when created |
| **Chain-wiring order** | Assembly code | Declare `[Validation, Risk, Payment, Receipt]` | `next` edges point to the right handler |
| **Execution order** | Chain contract | Validation → Risk → Payment → Receipt | Side effects do not happen before prerequisites |
| **Short-circuit order** | Step deciding to stop early | Risk denies → Payment/Receipt are not called | Downstream steps are not invoked |
| **Cleanup order** | Resource ownership, `try/finally` | Open session → use → close | Cleanup executes even when errors occur |

A step may also run logic **after calling `next`**, in which case execution order is no longer a simple linear list. We examine that case in section 6.

## 3. Define a Strongly Typed Chain Contract

We need to distinguish:

- **Request data:** `CheckoutRequest` holding details of the active checkout.
- **Result:** `CheckoutResult` indicating approved or rejected.
- **Processing step:** `CheckoutStep` processes the request and is given the ability to forward.
- **Link to the rest of the chain:** `CheckoutNext` is a small interface for `proceed(...)`, not a general-purpose container.

```java
@FunctionalInterface
interface CheckoutNext {
    CheckoutResult proceed(CheckoutRequest request);
}

interface CheckoutStep {
    CheckoutResult handle(CheckoutRequest request, CheckoutNext next);
}
```

Each step **does not need a field pointing to the next step**. The assembler supplies `next` when building the chain. This allows reusing the same step instance across multiple chains if the implementation **holds no per-request state** and its dependencies support sharing.

### Forwarding Contract

For the pipeline in this lesson:

1. A step may **call `next.proceed(request)` exactly once** to continue, or **not call it** if rejecting.
2. Validation, risk, and payment steps **must not call downstream steps before their own condition succeeds**.
3. `CheckoutResult.approved` is only returned from the terminal after required pipeline steps complete normally.
4. If a step throws an exception, the chain stops with that exception; prior side effects are not assumed to be rolled back.
5. The demo runs **synchronously** and passes a dedicated request per invocation. Switching to asynchronous execution requires redesigning the `next` contract, completion timing, and resource closing.

Nothing in Java's method signatures guarantees a handler **calls `next` only once**. That is a behavioral convention that must be documented, enforced, and tested. A retrying step calling multiple times needs a **different contract** and must account for idempotency of side-effecting steps like payment.

## 4. Plain Java: Wiring the Chain at the Composition Root

The example below only simulates payment and receipt delivery via console; **no real money is charged and no real email is sent**. Each step receives its collaborators via constructor, and the pipeline wires them at the assembly boundary.

Save the entire code below into **`Main.java`** (JDK 8 or later):

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

// Data specific to each checkout invocation.
final class CheckoutRequest {
    final String orderId;
    final String recipient;
    final long amountVnd;

    CheckoutRequest(String orderId, String recipient, long amountVnd) {
        this.orderId = Objects.requireNonNull(orderId, "orderId");
        this.recipient = Objects.requireNonNull(recipient, "recipient");
        // Allow invalid data to reach ValidationStep for demonstration.
        this.amountVnd = amountVnd;
    }
}

final class CheckoutResult {
    final boolean approved;
    final String code;

    private CheckoutResult(boolean approved, String code) {
        this.approved = approved;
        this.code = Objects.requireNonNull(code, "code");
    }

    static CheckoutResult paid() {
        return new CheckoutResult(true, "PAID");
    }

    static CheckoutResult rejected(String reason) {
        return new CheckoutResult(false, reason);
    }
}

@FunctionalInterface
interface CheckoutNext {
    CheckoutResult proceed(CheckoutRequest request);
}

interface CheckoutStep {
    CheckoutResult handle(CheckoutRequest request, CheckoutNext next);
}

// Stable dependencies of the steps.
interface TraceSink {
    void record(String event);
}

interface RiskPolicy {
    boolean allows(CheckoutRequest request);
}

interface PaymentGateway {
    boolean charge(CheckoutRequest request);
}

interface ReceiptNotifier {
    void notifyPaid(CheckoutRequest request);
}

final class ConsoleTraceSink implements TraceSink {
    @Override
    public void record(String event) {
        System.out.println("[TRACE] " + event);
    }
}

// Demo policy: orders exceeding threshold cannot be paid automatically.
final class AmountLimitRiskPolicy implements RiskPolicy {
    private final long maxAmountVnd;

    AmountLimitRiskPolicy(long maxAmountVnd) {
        if (maxAmountVnd <= 0) {
            throw new IllegalArgumentException("maxAmountVnd must be positive");
        }
        this.maxAmountVnd = maxAmountVnd;
    }

    @Override
    public boolean allows(CheckoutRequest request) {
        return request.amountVnd <= maxAmountVnd;
    }
}

final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(CheckoutRequest request) {
        System.out.println("[DEMO] Paying order " + request.orderId
                + ": " + request.amountVnd + " VND");
        return true;
    }
}

final class ConsoleReceiptNotifier implements ReceiptNotifier {
    @Override
    public void notifyPaid(CheckoutRequest request) {
        System.out.println("[DEMO] Receipt " + request.orderId
                + " -> " + request.recipient);
    }
}

final class ValidationStep implements CheckoutStep {
    private final TraceSink trace;

    ValidationStep(TraceSink trace) {
        this.trace = Objects.requireNonNull(trace, "trace");
    }

    @Override
    public CheckoutResult handle(CheckoutRequest request, CheckoutNext next) {
        trace.record("validation");
        if (request.orderId.trim().isEmpty()
                || request.recipient.trim().isEmpty()
                || request.amountVnd <= 0) {
            return CheckoutResult.rejected("INVALID_ORDER");
        }
        return next.proceed(request);
    }
}

final class RiskStep implements CheckoutStep {
    private final RiskPolicy policy;
    private final TraceSink trace;

    RiskStep(RiskPolicy policy, TraceSink trace) {
        this.policy = Objects.requireNonNull(policy, "policy");
        this.trace = Objects.requireNonNull(trace, "trace");
    }

    @Override
    public CheckoutResult handle(CheckoutRequest request, CheckoutNext next) {
        trace.record("risk");
        if (!policy.allows(request)) {
            return CheckoutResult.rejected("RISK_DENIED");
        }
        return next.proceed(request);
    }
}

final class PaymentStep implements CheckoutStep {
    private final PaymentGateway gateway;
    private final TraceSink trace;

    PaymentStep(PaymentGateway gateway, TraceSink trace) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.trace = Objects.requireNonNull(trace, "trace");
    }

    @Override
    public CheckoutResult handle(CheckoutRequest request, CheckoutNext next) {
        trace.record("payment");
        if (!gateway.charge(request)) {
            return CheckoutResult.rejected("PAYMENT_REJECTED");
        }
        return next.proceed(request);
    }
}

final class ReceiptStep implements CheckoutStep {
    private final ReceiptNotifier notifier;
    private final TraceSink trace;

    ReceiptStep(ReceiptNotifier notifier, TraceSink trace) {
        this.notifier = Objects.requireNonNull(notifier, "notifier");
        this.trace = Objects.requireNonNull(trace, "trace");
    }

    @Override
    public CheckoutResult handle(CheckoutRequest request, CheckoutNext next) {
        trace.record("receipt");
        notifier.notifyPaid(request);
        return next.proceed(request);
    }
}

// Wires a list of steps in their declared order.
final class CheckoutPipeline {
    private final CheckoutNext entry;

    CheckoutPipeline(List<CheckoutStep> steps, CheckoutNext terminal) {
        Objects.requireNonNull(steps, "steps");
        CheckoutNext current =
                Objects.requireNonNull(terminal, "terminal");

        // Wrap from back to front so runtime execution flows from front to back.
        for (int i = steps.size() - 1; i >= 0; i--) {
            CheckoutStep step =
                    Objects.requireNonNull(steps.get(i), "step " + i);
            CheckoutNext downstream = current;
            current = request -> step.handle(request, downstream);
        }
        this.entry = current;
    }

    CheckoutResult process(CheckoutRequest request) {
        return entry.proceed(Objects.requireNonNull(request, "request"));
    }
}

// Top-level consumer unaware of how the pipeline was constructed.
final class CheckoutService {
    private final CheckoutPipeline pipeline;

    CheckoutService(CheckoutPipeline pipeline) {
        this.pipeline = Objects.requireNonNull(pipeline, "pipeline");
    }

    CheckoutResult checkout(CheckoutRequest request) {
        return pipeline.process(request);
    }
}

// Composition root: chooses providers, specifies order, links chain.
public class Main {
    public static void main(String[] args) {
        TraceSink trace = new ConsoleTraceSink();
        RiskPolicy risk = new AmountLimitRiskPolicy(500_000L);
        PaymentGateway payments = new DemoPaymentGateway();
        ReceiptNotifier receipts = new ConsoleReceiptNotifier();

        // Business order is explicitly visible in the list.
        List<CheckoutStep> steps = Arrays.asList(
                new ValidationStep(trace),
                new RiskStep(risk, trace),
                new PaymentStep(payments, trace),
                new ReceiptStep(receipts, trace));

        CheckoutNext terminal = request -> {
            trace.record("complete");
            return CheckoutResult.paid();
        };

        CheckoutService service =
                new CheckoutService(new CheckoutPipeline(steps, terminal));

        CheckoutResult success = service.checkout(
                new CheckoutRequest("DH-OK", "a@example.com", 200_000L));
        System.out.println("DH-OK: " + success.approved
                + " | " + success.code);

        CheckoutResult denied = service.checkout(
                new CheckoutRequest("DH-RISK", "b@example.com", 600_000L));
        System.out.println("DH-RISK: " + denied.approved
                + " | " + denied.code);
    }
}
```

Run with JDK:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[TRACE] validation
[TRACE] risk
[TRACE] payment
[DEMO] Paying order DH-OK: 200000 VND
[TRACE] receipt
[DEMO] Receipt DH-OK -> a@example.com
[TRACE] complete
DH-OK: true | PAID
[TRACE] validation
[TRACE] risk
DH-RISK: false | RISK_DENIED
```

The first invocation traverses all four steps. The second **stops at `RiskStep`**; there is no `[TRACE] payment`, `[TRACE] receipt`, or `[TRACE] complete` for the rejected order.

### Why Does a Reverse Loop Still Execute in Forward Order?

The key snippet:

```java
CheckoutNext current = terminal;
for (int i = steps.size() - 1; i >= 0; i--) {
    CheckoutStep step = steps.get(i);
    CheckoutNext downstream = current;
    current = request -> step.handle(request, downstream);
}
```

In each iteration, `downstream` holds **the portion of the chain already wired**. The new lambda invokes the current step and gives it the handle to forward into that downstream portion. When assembly finishes, `entry` points to the wrapper around `ValidationStep`. Only when `process(...)` runs do the steps actually execute.

**The step visited first during construction is not the step executed first.** Look at the `next` wrapping structure to deduce execution order. Each `step` and `downstream` variable is declared freshly per iteration so the lambda captures the step at that position rather than a mutating loop index.

## 5. Which Order Is Mandatory, and Which Is Configurable?

Do not treat every permutation of steps as valid. In the checkout example:

| Step pair | Precedence relationship | Why? |
| --- | --- | --- |
| Validation → Risk | **Mandatory** in this design | Policy should only receive requests passing basic data checks. |
| Risk → Payment | **Mandatory** | Never charge orders denied by risk policy. |
| Payment → Receipt | **Mandatory** | Only send paid confirmation after gateway returns success. |
| Receipt → Complete | **Per demo contract** | Demo considers checkout complete after receipt call ends normally. |
| Metrics/Tracing → other steps | **Flexible by goal** | Tracing that needs to measure rejected branches too can sit outside the whole chain. |

If you move `ReceiptStep` before `PaymentStep`, the program may still **compile**, yet it issues a “paid” receipt before knowing payment was accepted. That is a **business ordering bug**, not a constructor-injection error.

In larger systems, when certain steps really are configurable:

1. Identify **mandatory steps** that configuration is forbidden from omitting.
2. Specify **precedence rules** (e.g., `Validation` before `Payment`) instead of storing meaningless numeric indices.
3. Validate for **missing steps, duplicates, or ordering violations** at startup.
4. Only allow reordering steps that are **independent or permitted by contract**.
5. Test at least one valid chain and critical invalid configurations.

In this lesson, the step list is **code configuration in the composition root**. If you later read the list from a config file, add validation; never trust a user-supplied list that lets someone skip `RiskStep` or put `PaymentStep` first.

## 6. When a Step Calls `next` and Keeps Working: Order Reverses on Exit

A pipeline can contain **wrapper/interceptor** steps that run logic **before** and **after** calling `next`. For example, a timing step:

```java
final class TimingStep implements CheckoutStep {
    private final TraceSink trace;

    TimingStep(TraceSink trace) {
        this.trace = java.util.Objects.requireNonNull(trace, "trace");
    }

    @Override
    public CheckoutResult handle(CheckoutRequest request, CheckoutNext next) {
        long startedAt = System.nanoTime();
        trace.record("timing-enter");
        try {
            return next.proceed(request);
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            trace.record("timing-exit-ns=" + elapsedNanos);
        }
    }
}
```

This is an extension snippet **you can place alongside `Main.java`**, though it is not added to the main example's step list. `System.nanoTime()` is suitable for measuring **elapsed durations within the same process**, not wall-clock timestamps, and makes no SLA guarantees.

With two wrappers A, B and a terminal, the execution flow can be:

```text
A: before
  B: before
    terminal
  B: after
A: after
```

```mermaid
sequenceDiagram
    participant Caller
    participant A as Wrapper A
    participant B as Wrapper B
    participant T as Terminal
    Caller->>A: handle(request)
    Note over A: before
    A->>B: next.proceed(request)
    Note over B: before
    B->>T: next.proceed(request)
    T-->>B: result
    Note over B: after
    B-->>A: result
    Note over A: after
    A-->>Caller: result
```

`finally` runs even when inner parts of the chain throw exceptions. However, if cleanup itself throws another exception, it can interfere with error reporting; in real systems, define cleanup error handling/logging policies.

**Do not misuse the wrapper model for critical side effects.** Putting payment in the “after” phase of a step could let the terminal report success before charging unless results and rollbacks are carefully designed. For complex or multi-state business flows, an **explicit workflow/orchestrator** is often easier to verify than a multi-layered callback chain.

## 7. Scope, Thread Safety, and Step Lifecycle

In the example, `ValidationStep`, `RiskStep`, `PaymentStep`, and `ReceiptStep` hold **stable references** to collaborators; `CheckoutRequest` data only passes through `handle` parameters. Because steps do not store `currentOrder` in mutable fields, the same pipeline can be reused across requests **provided** its collaborators also support safe concurrent calls.

| Component | Scope in demo | Real-world considerations |
| --- | --- | --- |
| `CheckoutService` / `CheckoutPipeline` | Created once in `Main` | Does it hold per-request state? |
| `ValidationStep` | Single instance in chain | Validates inputs only; stores no request info. |
| `RiskStep` | Single instance holding `RiskPolicy` | Is shared policy immutable or thread-safe? |
| `PaymentStep` | Single instance holding `PaymentGateway` | Is shared payment client thread-safe with proper timeouts/idempotency? |
| `ReceiptStep` | Single instance holding `ReceiptNotifier` | Synchronous or async delivery? When is it considered done? |
| `CheckoutRequest` | Fresh instance per call | Never store in a shared step or pipeline field. |
| Transaction/session/stream | Usually per operation | Needs narrow factory and explicit closing contract. |

**Constructor injection does not automatically make singletons.** If `Main` wires two `CheckoutPipeline` instances from two separate step lists, they are two graphs. If both use the same `PaymentGateway`, they still share that gateway. Scope depends on **where instances are created and how they are passed**, not on the pattern's name.

### Never Leak Request State Across Calls

Counter-example:

```java
// Dangerous if the step is shared across multiple requests.
class UnsafeRiskStep {
    private CheckoutRequest currentRequest;

    void setRequest(CheckoutRequest request) {
        this.currentRequest = request;
    }

    boolean allowed() {
        return currentRequest.amountVnd <= 500_000L;
    }
}
```

If two requests run concurrently and overwrite `currentRequest`, the first check may read the second request's data. Passing `CheckoutRequest` via `handle(request, next)` keeps per-operation data confined to the call scope.

### When a Step Needs to Create a Fresh Resource

If each checkout needs its own `PaymentSession`, `PaymentStep` should accept a **`PaymentSessionFactory`** via constructor and open a session inside `handle`. Do not keep a short-lived session in a shared step field or pass the entire DI container into the step just to call `resolve(...)`.

```java
interface PaymentSession extends AutoCloseable {
    boolean charge(CheckoutRequest request);
    @Override void close();
}

interface PaymentSessionFactory {
    PaymentSession open();
}

// Sketch of a step when the resource must close after a synchronous call:
final class SessionPaymentStep implements CheckoutStep {
    private final PaymentSessionFactory sessions;

    SessionPaymentStep(PaymentSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions, "sessions");
    }

    @Override
    public CheckoutResult handle(CheckoutRequest request, CheckoutNext next) {
        try (PaymentSession session = sessions.open()) {
            if (!session.charge(request)) {
                return CheckoutResult.rejected("PAYMENT_REJECTED");
            }
        }
        return next.proceed(request);
    }
}
```

This snippet is an **alternative** to `PaymentStep`, not to be added simultaneously to the demo pipeline (avoid double charging). Here, the session closes **before forwarding to `ReceiptStep`** because no downstream step needs it. For multi-step transactions or async work, closing time and ownership must be redesigned to match the real contract.

**Important:** closing a session after charging succeeds does not guarantee the overall payment operation is committed or reversible. Each resource type needs its own contract. Splitting a side-effecting flow into steps does not automatically create transactional atomicity.

## 8. Testing Ordering and Short-Circuiting in Plain Java

A good test checks not only the final `PAID` result, but also **which steps ran and which were skipped**. Using fakes lets us measure ordering deterministically without relying on clocks or external services.

Save in **`PipelineCheck.java`** next to `Main.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class PipelineCheck {
    static final class RecordingTrace implements TraceSink {
        final List<String> events = new ArrayList<>();

        @Override
        public void record(String event) {
            events.add(event);
        }
    }

    static final class FakeRisk implements RiskPolicy {
        boolean allowed = true;
        int calls;

        @Override
        public boolean allows(CheckoutRequest request) {
            calls++;
            return allowed;
        }
    }

    static final class FakePayment implements PaymentGateway {
        boolean approved = true;
        int charges;

        @Override
        public boolean charge(CheckoutRequest request) {
            charges++;
            return approved;
        }
    }

    static final class FakeReceipt implements ReceiptNotifier {
        int notifications;

        @Override
        public void notifyPaid(CheckoutRequest request) {
            notifications++;
        }
    }

    static CheckoutService build(RecordingTrace trace, FakeRisk risk,
                                 FakePayment payments, FakeReceipt receipts) {
        List<CheckoutStep> steps = Arrays.asList(
                new ValidationStep(trace),
                new RiskStep(risk, trace),
                new PaymentStep(payments, trace),
                new ReceiptStep(receipts, trace));
        CheckoutNext terminal = request -> {
            trace.record("complete");
            return CheckoutResult.paid();
        };
        return new CheckoutService(new CheckoutPipeline(steps, terminal));
    }

    static void expectOrder(List<String> actual, String... expected) {
        if (!actual.equals(Arrays.asList(expected))) {
            throw new AssertionError(
                    "Wrong order: actual=" + actual
                            + ", expected=" + Arrays.asList(expected));
        }
    }

    public static void main(String[] args) {
        RecordingTrace trace = new RecordingTrace();
        FakeRisk risk = new FakeRisk();
        FakePayment payments = new FakePayment();
        FakeReceipt receipts = new FakeReceipt();
        CheckoutService service = build(trace, risk, payments, receipts);

        // 1. Success path: steps must execute in exact order.
        CheckoutResult success = service.checkout(
                new CheckoutRequest("DH-01", "a@example.com", 200_000L));
        if (!success.approved || !"PAID".equals(success.code)
                || risk.calls != 1 || payments.charges != 1
                || receipts.notifications != 1) {
            throw new AssertionError("Success path is incorrect");
        }
        expectOrder(trace.events,
                "validation", "risk", "payment", "receipt", "complete");

        // 2. Validation denies: Risk, Payment, Receipt must not run.
        trace.events.clear();
        CheckoutResult invalid = service.checkout(
                new CheckoutRequest("  ", "a@example.com", 200_000L));
        if (invalid.approved || !"INVALID_ORDER".equals(invalid.code)
                || risk.calls != 1 || payments.charges != 1
                || receipts.notifications != 1) {
            throw new AssertionError("Did not stop cleanly at validation");
        }
        expectOrder(trace.events, "validation");

        // 3. Risk denies: Payment and Receipt must not run.
        trace.events.clear();
        risk.allowed = false;
        CheckoutResult blocked = service.checkout(
                new CheckoutRequest("DH-02", "b@example.com", 200_000L));
        if (blocked.approved || !"RISK_DENIED".equals(blocked.code)
                || risk.calls != 2 || payments.charges != 1
                || receipts.notifications != 1) {
            throw new AssertionError("Did not stop cleanly at risk");
        }
        expectOrder(trace.events, "validation", "risk");

        // 4. Gateway declines: do not send receipt or run terminal.
        trace.events.clear();
        risk.allowed = true;
        payments.approved = false;
        CheckoutResult unpaid = service.checkout(
                new CheckoutRequest("DH-03", "c@example.com", 200_000L));
        if (unpaid.approved || !"PAYMENT_REJECTED".equals(unpaid.code)
                || risk.calls != 3 || payments.charges != 2
                || receipts.notifications != 1) {
            throw new AssertionError("Did not stop cleanly at payment");
        }
        expectOrder(trace.events, "validation", "risk", "payment");

        System.out.println("PASS: ordering and short-circuit branches");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java PipelineCheck.java
java PipelineCheck
```

Here, `CheckoutPipeline` and `CheckoutService` have no idea whether they are running with fakes or demo implementations. The test **catches ordering bugs** if `steps` is accidentally reordered, and **catches broken short-circuiting** if a step calls `next` on a branch that should have stopped.

What this lesson has not tested: real payment integration, distributed transactions, timeouts, retries, idempotency, concurrency, container correctness during bean creation, and framework-specific middleware mechanisms. Those requirements need corresponding integration/system tests.

## 9. Anti-Patterns When Assembling Chains

### 9.1. Each Step Instantiates the Next Step

```java
// Anti-pattern illustration, not a complete class.
// class PaymentStep {
//     ReceiptStep next = new ReceiptStep(new ConsoleReceiptNotifier(), trace);
// }
```

This pulls implementation selection and graph construction into processing code, making it hard to swap fakes or change order. Supply collaborators via constructor and let the composition root connect them.

### 9.2. Passing the DI Container to a Step

```java
// Anti-pattern sketch:
// PaymentGateway payment = container.resolve(PaymentGateway.class);
// CheckoutStep next = container.resolve(ReceiptStep.class);
```

The step takes on assembly work and hides true dependencies. The container belongs at the startup boundary, not inside `handle` logic. When an operation needs fresh dependencies, inject a **specifically typed factory/provider**.

### 9.3. Letting Order Emerge Implicitly from Bean Registration

In frameworks, beans can be discovered by type, annotations, or sorting mechanisms. When order carries business meaning, it must be **explicitly declared and verified**. Mechanisms like ordering annotations (if supported by a framework) should only be a **configuration vehicle**, never the sole explanation for why Risk must run before Payment.

### 9.4. Treating Every Step as Skippable

Validation and Risk may be **mandatory safeguards**. Allowing arbitrary configuration toggles to disable a security or audit step can violate system policy. If a feature is truly optional, separate it from mandatory steps and validate configuration at assembly time.

### 9.5. Using a Chain to Disguise a Complex Workflow

If steps need to jump across many states, roll back, coordinate multiple transactions, or wait asynchronously, a `next` chain becomes hard to follow. An **orchestrator** or state machine may fit better. Chain of Responsibility does not replace domain design for side-effect ordering.

### 9.6. Retrying the Entire Chain Without Controlling Side Effects

If payment has already executed and receipt failed, re-running **from `ValidationStep`** could **charge the customer a second time**. Retries require identifying which scope is retryable, idempotency keys, and progress state. The demo does not perform real payments and has no compensation or idempotency mechanism.

## 10. Chains in a DI Container and What You Do Not Get Automatically

When moving to a DI container, steps can be created via config/beans:

```text
composition root / configuration:
    trace        = resolve TraceSink
    riskPolicy   = resolve RiskPolicy
    gateway      = resolve PaymentGateway
    notifier     = resolve ReceiptNotifier

    validation   = new ValidationStep(trace)
    risk         = new RiskStep(riskPolicy, trace)
    payment      = new PaymentStep(gateway, trace)
    receipt      = new ReceiptStep(notifier, trace)

    pipeline     = CheckoutPipeline(
        [validation, risk, payment, receipt], terminal)
    checkout     = CheckoutService(pipeline)
```

This is **pseudocode expressing assembly semantics**, not a specific DI container API. A container can replace instantiation/resolve calls, yet:

- **You must still define business ordering** in config or a validated assembler.
- **You must still decide scopes**: which steps are shared, which dependencies must be per-request.
- **You must still define short-circuiting**: which steps may stop and what result/error they return.
- **You must still define lifecycles**, especially for database transactions, HTTP clients, or async tasks.
- **You should still preserve plain-Java testability** via step and collaborator interfaces.

A container can assist in automatically assembling a list of handlers, but it cannot infer full **transactional semantics and safety policies** solely from class names or annotation scanning order.

## 11. Design Checklist and Practice Exercise

When designing a new chain of responsibility, ask:

1. **What exact single job does each step perform?** Validation, data transformation, side effect, or recording?
2. **Do step inputs/outputs have a clear contract?** How do steps modify data, return results, or report errors?
3. **Who has the right to short-circuit?** Stop the chain with a rejection code or throw an exception?
4. **What is the mandatory business order?** Which step must precede Payment, which runs only after success?
5. **Can each step call `next` once, zero times, or multiple times?** Are retries or branching allowed?
6. **Does the composition root wire explicitly?** Can you inspect a list and immediately see execution order?
7. **Do steps store per-request state in fields?** If the pipeline is shared, prevent data mixing or enforce explicit scope.
8. **Are factories and resource ownership defined?** Which step opens a session, which closes it, and when?
9. **If a step fails after side effects, what does the system do?** Are there intermediate states, idempotency, retries, outbox, or compensation?
10. **Are there tests verifying exact trace order and early-stop branches?** Never assert only the final result.

### Exercise: Upload Processing Pipeline

A file-upload service needs to:

- Validate file name and size.
- Scan for malware.
- Write the file to storage.
- Publish a `FileStored` event.
- Record processing-time metrics (optional).

Try answering:

1. **Which order is mandatory?** Hint: validation and scanning must occur before writing the file to a trusted location; `FileStored` may only be emitted after storage succeeds per contract.
2. **Which steps can stop the chain?** Validation or scanning can reject; storage can fail and skip publishing the event.
3. **Where should metrics sit?** To measure failed requests as well, use an outermost wrapper with `try/finally` rather than placing it after storage.
4. **What if malware scanning is asynchronous?** The synchronous pipeline contract from this lesson is no longer sufficient; you need pending/scanned states, completion handling, deadlines, and stream ownership.
5. **Who wires the steps?** The composition root chooses the scanner, storage, and event publisher and connects the chain; each step receives only the contract it needs.
6. **What if publishing `FileStored` fails after the file is saved?** Do not blindly re-run the whole chain; design controlled retries, idempotency, or an appropriate outbox.

**Conclusion:** DI and Chain of Responsibility reinforce each other: **DI** keeps every step independent of creating and choosing collaborators; **the chain of responsibility** expresses **handling, forwarding, and early termination**. When order carries business meaning, treat it as **part of the system contract**—explicitly wired in the composition root, constrained, tested, and given concrete lifecycle responsibilities—rather than an accidental side effect of framework component registration.
