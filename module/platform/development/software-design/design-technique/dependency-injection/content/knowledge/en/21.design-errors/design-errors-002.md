# Constructors with too many parameters and classes carrying too many responsibilities

## 1. The real issue is not a number

In **Dependency Injection (DI)**, constructor injection makes required dependencies visible directly in a class's signature. This is a major advantage: looking at `new CheckoutService(...)`, we know which collaborators the object needs in order to operate. Yet that very transparency sometimes reveals a problem: the constructor accepts too many unrelated things because the class is taking on too many responsibilities.

Consider an ordering service with a constructor like this:

```java
// Code snippet illustrating a design smell, not a standalone program.
CheckoutService(
        OrderStore orders,
        DiscountPolicy discounts,
        TaxPolicy taxes,
        PaymentGateway payments,
        ReceiptSender receipts,
        AuditLog audit,
        InventoryGateway inventory,
        Clock clock) {
    // ...
}
```

Eight parameters **do not automatically prove** the design is wrong. An orchestration class may legitimately need to coordinate several steps of a use case. Conversely, a class with only three parameters can still do too much if those parameters are "super services" handling everything.

**The key question:** why must the class know each of those dependencies, which business changes force us to edit the class, and can cohesive subsets of behavior be extracted into smaller components?

This lesson is in the **Design Errors** chapter of the **Dependency Injection** module, focusing on **Inversion of Control (IoC)**, constructor injection, and the composition root. We will identify the design smell, practice refactoring in **plain Java**, preserve independent testability, and examine scope and lifecycle before moving to a DI container.

After this lesson, you will be able to:

1. Evaluate a long constructor without relying on a rigid parameter threshold.
2. Distinguish **wiring complexity** from **a class holding too many responsibilities**.
3. Recognize ways of "shortening a constructor" that merely hide dependencies, such as a service locator, an omnibus `Dependencies` object, or a misplaced builder.
4. Refactor by responsibility while keeping constructors explicit and the composition root easy to test.
5. Use test doubles to preserve behavior while splitting classes, and manage ownership/scope properly for dependencies.

## 2. Constructor injection exposes the problem rather than causing it

DI solves **who creates and supplies dependencies**. It does not guarantee that the class using those dependencies has well-scoped responsibilities. Constructor injection can turn a design with many hidden dependencies into a long signature:

```java
// Before: dependencies are hidden behind new calls and lookups.
final class HiddenCheckoutService {
    private final PaymentGateway payments = new RealPaymentGateway();
    private final AuditLog audit = ServiceLocator.auditLog();
    // ...
}
```

The snippet above is a sketch and does not compile standalone because the infrastructure classes are undefined. Even with an empty constructor, the service still depends on payment and audit infrastructure. Once dependencies are moved into the constructor, that coupling **becomes visible**, helping uncover design areas that need improvement.

**Do not "fix" a long constructor by pushing dependencies back into `new`, static getters, or a service locator.** That only moves complexity out of the public signature and forces unit tests to set up real infrastructure or resort to reflection/static mocking tricks.

### 2.1. Separating two kinds of complexity

| Complexity type | Symptom | Where it should be handled |
| --- | --- | --- |
| **Composition complexity** | The system has many beans, adapters, factories, and configurations | Composition root, wiring modules, factories, or DI container |
| **Responsibility complexity** | One class calculates prices, charges payments, sends emails, queries the DB, generates files, and records audits | Class/use-case responsibility design |
| **Configuration complexity** | Many timeouts, retries, endpoints, and feature flags passed as scattered values | Named configuration, appropriate value objects, validation |
| **Lifecycle complexity** | One class holds resources with different scopes and opens/closes multiple clients itself | Ownership, scopes, and lifecycle boundaries |

A DI container can reduce the cost of **wiring**, but it cannot cure **a class taking on too many responsibilities**. Conversely, splitting a class may add a few `new` lines to the composition root; that is completely acceptable if the dependency graph becomes clearer and easier to test.

## 3. Identifying a long constructor that warrants review

Do not start by asking "how many parameters are too many?"; look at the impact of the parameter list:

| Signal | What to investigate |
| --- | --- |
| Multiple dependencies belong to unrelated business areas | Is the class violating the Single Responsibility Principle (SRP)? |
| Testing a small branch requires setting up many unrelated mocks | Which dependencies serve only other parts of the class's responsibilities? |
| Adding a new feature repeatedly requires modifying the constructor and many old tests | Has the class become a magnet for changes? |
| Constructor has many low-meaning `boolean`s, numbers, and strings | Should a named configuration value object be created instead of adding loose parameters? |
| One dependency is used in every step while others are used in only one step | Can a collaborator with its own responsibility be extracted? |
| Multiple overloads/builders exist just to build different valid combinations | Are the object's invariants clear? Are multiple usage modes being merged? |
| The class both assembles adapters and orchestrates business logic | Can adapter selection/creation move to the composition root? |
| The constructor receives singletons, streams, and transaction/request contexts together | Are the scopes compatible and is ownership clear? |

Certain **heuristics** (such as reviewing classes with 6–8 or more dependencies) can serve as a prompt during code review, but they are **not hard rules**. Patterns like application orchestrators or configuration objects have genuinely different needs. What matters is evaluating **cohesion, reasons to change, testability, and lifecycle**, rather than chasing a number.

### 3.1. Single Responsibility Principle does not mean "one method per class"

The **Single Responsibility Principle (SRP)** suggests a module should have one meaningful reason to change, typically tied to one group of actors or business decisions. A `QuoteCalculator` may have several methods to calculate prices and check related rules while remaining cohesive. Conversely, a `CheckoutService` with a single `checkout` method can still violate SRP if internally it implements tax formulas, manages HTTP retries, formats emails, and writes files.

Splitting classes by **responsibilities that change together** is better than splitting mechanically by method count or line count.

## 4. Before-refactor example: everything inside checkout

Suppose the first version calculates discounts/taxes, chooses the gateway, sends receipts, and writes audit logs. Even with constructor injection, the class can become a focal point for many changes:

```java
// Sketch of the old design; interface types are not defined here.
final class OverloadedCheckoutService {
    private final DiscountPolicy discounts;
    private final TaxPolicy taxes;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final ReceiptSender receipts;
    private final AuditLog audit;
    private final InventoryGateway inventory;
    private final Clock clock;

    OverloadedCheckoutService(
            DiscountPolicy discounts,
            TaxPolicy taxes,
            PaymentGateway payments,
            OrderStore orders,
            ReceiptSender receipts,
            AuditLog audit,
            InventoryGateway inventory,
            Clock clock) {
        this.discounts = discounts;
        this.taxes = taxes;
        this.payments = payments;
        this.orders = orders;
        this.receipts = receipts;
        this.audit = audit;
        this.inventory = inventory;
        this.clock = clock;
    }

    // checkout(...) calculates pricing, checks inventory, processes payment,
    // saves the order, sends the receipt, writes the audit, and handles timestamps.
}
```

The list above warrants review because multiple **independent reasons to change** converge here:

- Changing discount formulas or tax rounding rules.
- Changing inventory logic or stock reservation rules.
- Changing payment protocols, retries, or idempotency.
- Changing receipt formatting or delivery channels.
- Changing auditing or observability mechanisms.
- Changing order persistence or timestamp handling.

If every change edits `OverloadedCheckoutService`, reviews lose focus and regression tests bloat. Having eight `final` fields does not solve the responsibility burden.

### 4.1. Responsibility map before splitting

```mermaid
flowchart TD
    Old["OverloadedCheckoutService"]
    Pricing["DiscountPolicy / TaxPolicy"]
    Pay["PaymentGateway"]
    Store["OrderStore"]
    Receipt["ReceiptSender"]
    Audit["AuditLog"]
    Stock["InventoryGateway"]
    Time["Clock"]

    Old -->|"calculates price"| Pricing
    Old -->|"charges payment"| Pay
    Old -->|"saves"| Store
    Old -->|"sends notification"| Receipt
    Old -->|"records audit"| Audit
    Old -->|"reserves inventory"| Stock
    Old -->|"reads time"| Time
```

This is a **design smell** diagram: it helps ask questions rather than serving as automatic proof that everything must be split into tiny services. For instance, if reserving inventory must always coordinate with payment under a consistent protocol, we must define appropriate transaction/process boundaries rather than splitting arbitrarily.

## 5. Refactoring by responsibility: reduce coupling, do not hide it

Let us pick a small yet realistic learning scope:

1. **`QuoteCalculator`** executes discount and tax rules without sending payments.
2. **`CheckoutService`** orchestrates calculating the total, charging, saving the order, and sending the receipt. It contains no pricing formulas or audit code.
3. **`AuditedReceiptSender`** wraps a `ReceiptSender` and writes an audit record upon successful delivery. This observability concern has its own responsibility using the same receipt-sending contract.
4. **Composition root** creates all instances, selects discount/tax policies, and injects the outermost wrapper.

We intentionally **do not** create a new class just to wrap `PaymentGateway` and `OrderStore` together, because in a small example that would only add indirection layers. After refactoring, `CheckoutService` has four dependencies: each plays a clear role in the checkout workflow.

```mermaid
flowchart TB
    Root["App: composition root"]
    Quotes["QuoteCalculator"]
    Discount["DiscountPolicy"]
    Tax["TaxPolicy"]
    Checkout["CheckoutService"]
    Gateway["PaymentGateway"]
    Store["OrderStore"]
    Decorated["AuditedReceiptSender"]
    CoreReceipt["ConsoleReceiptSender"]
    Audit["AuditLog"]

    Root -->|"creates/wires"| Quotes
    Root -->|"creates/wires"| Checkout
    Root -->|"creates/wires"| Decorated
    Quotes -.->|"uses"| Discount
    Quotes -.->|"uses"| Tax
    Checkout -.->|"calculates price"| Quotes
    Checkout -.->|"charges payment"| Gateway
    Checkout -.->|"saves order"| Store
    Checkout -.->|"sends receipt"| Decorated
    Decorated -.->|"delegates"| CoreReceipt
    Decorated -.->|"records"| Audit
```

In this approach, **the object graph may not have fewer nodes**, yet **each node holds a clearer responsibility**. That is a better sign of refactoring than merely reducing parameter counts at any cost.

## 6. Complete code after refactoring (plain Java)

The following example simulates payment by printing to the console and performs no real transactions. Monetary amounts use **cents** with type `long` to avoid `double` representation errors in the example. The tax/discount rules here are intentionally simple and do not represent real tax law.

Create file **`App.java`** (JDK 11 or later):

```java
import java.util.Objects;

// 1. Contracts for pricing policies.
interface DiscountPolicy {
    long discountCents(long subtotalCents);
}

interface TaxPolicy {
    long taxCents(long amountAfterDiscountCents);
}

// 2. Component dedicated to price calculation.
final class QuoteCalculator {
    private final DiscountPolicy discounts;
    private final TaxPolicy taxes;

    QuoteCalculator(DiscountPolicy discounts, TaxPolicy taxes) {
        this.discounts = Objects.requireNonNull(discounts, "discounts");
        this.taxes = Objects.requireNonNull(taxes, "taxes");
    }

    long totalCents(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotal must be >= 0");
        }
        long discount = discounts.discountCents(subtotalCents);
        if (discount < 0 || discount > subtotalCents) {
            throw new IllegalStateException("invalid discount");
        }
        long discounted = Math.subtractExact(subtotalCents, discount);
        long tax = taxes.taxCents(discounted);
        if (tax < 0) {
            throw new IllegalStateException("negative tax");
        }
        return Math.addExact(discounted, tax);
    }
}

// 3. Infrastructure ports used by checkout.
interface PaymentGateway {
    void charge(String orderId, long amountCents);
}

interface OrderStore {
    void save(String orderId, long amountCents);
}

interface ReceiptSender {
    void send(String orderId, long amountCents);
}

interface AuditLog {
    void record(String event);
}

// 4. Decorator solely responsible for observing receipt delivery.
final class AuditedReceiptSender implements ReceiptSender {
    private final ReceiptSender delegate;
    private final AuditLog audit;

    AuditedReceiptSender(ReceiptSender delegate, AuditLog audit) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    @Override
    public void send(String orderId, long amountCents) {
        delegate.send(orderId, amountCents);
        audit.record("receipt.sent:" + orderId);
    }
}

// 5. Orchestrator coordinating only the steps of one use case.
final class CheckoutService {
    private final QuoteCalculator quotes;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final ReceiptSender receipts;

    CheckoutService(
            QuoteCalculator quotes,
            PaymentGateway payments,
            OrderStore orders,
            ReceiptSender receipts) {
        this.quotes = Objects.requireNonNull(quotes, "quotes");
        this.payments = Objects.requireNonNull(payments, "payments");
        this.orders = Objects.requireNonNull(orders, "orders");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
    }

    long checkout(String orderId, long subtotalCents) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is blank");
        }

        // Pricing code changes independently of this workflow.
        long due = quotes.totalCents(subtotalCents);

        // This is only an illustrative workflow, without distributed transactions.
        payments.charge(orderId, due);
        orders.save(orderId, due);
        receipts.send(orderId, due);
        return due;
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(String orderId, long amountCents) {
        System.out.println("RECEIPT " + orderId + ": " + amountCents);
    }
}

public final class App {
    public static void main(String[] args) {
        // Composition root: chooses policies and infrastructure implementations.
        DiscountPolicy discount = subtotal -> subtotal / 10; // 10%
        TaxPolicy tax = discounted -> discounted / 20;       // 5%
        QuoteCalculator quotes = new QuoteCalculator(discount, tax);

        PaymentGateway gateway = (orderId, cents) ->
            System.out.println("CHARGE " + orderId + ": " + cents);
        OrderStore store = (orderId, cents) ->
            System.out.println("SAVE " + orderId + ": " + cents);
        AuditLog audit = event ->
            System.out.println("AUDIT " + event);

        ReceiptSender receipts = new AuditedReceiptSender(
            new ConsoleReceiptSender(), audit);

        CheckoutService checkout =
            new CheckoutService(quotes, gateway, store, receipts);
        long due = checkout.checkout("O-100", 10_000);
        System.out.println("TOTAL " + due);
    }
}
```

Compile and run:

```bash
javac App.java
java App
```

Illustrative output:

```text
CHARGE O-100: 9450
SAVE O-100: 9450
RECEIPT O-100: 9450
AUDIT receipt.sent:O-100
TOTAL 9450
```

The calculation is **10,000 − 1,000 discount = 9,000**, then **5% of 9,000 = 450 tax**, totaling **9,450 cents**. `CheckoutService` now takes four objects instead of the seven/eight granular collaborators in the old sketch.

### 6.1. Why is this not just wrapping parameters to make the list shorter?

`QuoteCalculator` is an abstraction with real business content: it validates monetary rules and performs the calculation. When discount/tax formulas need to change, maintainers focus on the pricing policies or calculator; `CheckoutService` does not need to know the details.

`AuditedReceiptSender` shares **the same contract** as `ReceiptSender`; it adds an observational behavior to sending receipts. If auditing is not desired, the root can inject `ConsoleReceiptSender` directly. This is a **Decorator** wired via DI, not a meaningless "hold-all-dependencies" container.

`CheckoutService` still orchestrates a multi-step workflow. That makes sense because those steps belong to the same checkout use case. If future workflow variations, retry policies, or complex transaction boundaries emerge, we revisit the design based on **actual reasons to change** rather than blindly splitting every statement into its own service.

### 6.2. Business limitations of the payment example

The example above **has no atomic transaction** spanning gateway charging, order persistence, and receipt delivery. If `payments.charge` succeeds while `orders.save` fails, the system may have collected money without saving the order. If `receipts.send` fails after saving, retrying the entire `checkout` could double-charge the customer.

This is a **consistency and idempotency** problem in the payment workflow, not an issue DI solves on its own. Real systems need idempotency keys, order states, outbox/events, or proper compensation mechanisms. **Do not increase the number of classes merely to mask an unresolved transaction boundary.**

Additionally, `AuditedReceiptSender` calls `audit.record` after sending the receipt. If auditing throws an exception, the caller may receive an error **even though the receipt was already sent successfully**. Whether "auditing is mandatory" or "telemetry is best-effort" must be explicitly defined in the contract; the example only illustrates separating responsibilities and does not provide formal delivery guarantees.

## 7. Focused unit tests after splitting responsibilities

Constructor injection allows tests to instantiate the exact component under test using fakes or lambdas, without booting the entire application or a DI container. More importantly, after refactoring, **pricing formulas** and **orchestration order** can be tested separately.

Create file **`AppTest.java`** next to `App.java`:

```java
import java.util.ArrayList;
import java.util.List;

public final class AppTest {
    public static void main(String[] args) {
        testQuoteCalculation();
        testCheckoutWorkflow();
        testFailedPaymentSkipsLaterSteps();
        testInvalidOrderSkipsDependencies();
        System.out.println("PASS");
    }

    static void testQuoteCalculation() {
        QuoteCalculator quotes = new QuoteCalculator(
            subtotal -> subtotal / 10,
            discounted -> discounted / 20);

        check(quotes.totalCents(10_000) == 9_450,
              "incorrect total for discount and tax");
        check(quotes.totalCents(0) == 0, "zero subtotal");

        QuoteCalculator invalidDiscount = new QuoteCalculator(
            subtotal -> subtotal + 1, discounted -> 0);
        boolean invalidRejected = false;
        try {
            invalidDiscount.totalCents(100);
        } catch (IllegalStateException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "invalid discount not rejected");
    }

    static void testCheckoutWorkflow() {
        List<String> calls = new ArrayList<>();

        // Pricing is tested separately; the workflow test uses very simple rules.
        QuoteCalculator quotes = new QuoteCalculator(
            subtotal -> 100,
            discounted -> 50);
        PaymentGateway payment = (id, cents) ->
            calls.add("charge:" + id + ":" + cents);
        OrderStore store = (id, cents) ->
            calls.add("save:" + id + ":" + cents);
        ReceiptSender core = (id, cents) ->
            calls.add("receipt:" + id + ":" + cents);
        AuditLog audit = event -> calls.add("audit:" + event);

        CheckoutService checkout = new CheckoutService(
            quotes, payment, store, new AuditedReceiptSender(core, audit));
        long total = checkout.checkout("O-test", 1_000);

        check(total == 950, "incorrect checkout total");
        check(calls.equals(List.of(
            "charge:O-test:950",
            "save:O-test:950",
            "receipt:O-test:950",
            "audit:receipt.sent:O-test")),
            "unexpected workflow calls: " + calls);
    }

    static void testFailedPaymentSkipsLaterSteps() {
        List<String> calls = new ArrayList<>();
        QuoteCalculator quotes = new QuoteCalculator(
            subtotal -> 0, discounted -> 0);
        PaymentGateway failingPayment = (id, cents) -> {
            calls.add("charge");
            throw new IllegalStateException("declined");
        };
        OrderStore store = (id, cents) -> calls.add("save");
        ReceiptSender receipts = (id, cents) -> calls.add("receipt");
        CheckoutService checkout = new CheckoutService(
            quotes, failingPayment, store, receipts);

        try {
            checkout.checkout("O-failed", 500);
            throw new AssertionError("expected payment failure");
        } catch (IllegalStateException expected) {
            check("declined".equals(expected.getMessage()),
                  "wrong failure");
        }
        check(calls.equals(List.of("charge")),
              "later steps ran after failure: " + calls);
    }

    static void testInvalidOrderSkipsDependencies() {
        List<String> calls = new ArrayList<>();
        QuoteCalculator quotes = new QuoteCalculator(
            subtotal -> 0, discounted -> 0);
        CheckoutService checkout = new CheckoutService(
            quotes,
            (id, cents) -> calls.add("charge"),
            (id, cents) -> calls.add("save"),
            (id, cents) -> calls.add("receipt"));

        try {
            checkout.checkout(" ", 100);
            throw new AssertionError("expected validation failure");
        } catch (IllegalArgumentException expected) {
            // Correct: do not invoke dependencies when ID is invalid.
        }
        check(calls.isEmpty(), "invalid input triggered side effects");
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
javac App.java AppTest.java
java AppTest
```

Expected output:

```text
PASS
```

Tests require no database, mock framework, or DI container. The same `CheckoutService` constructor is used at both the composition root and in tests. Testing `QuoteCalculator` verifies **calculation rules**; testing `CheckoutService` verifies **dependency coordination**; the two concerns are not tangled together.

**Limitation:** These tests only check plain Java logic and do not prove real payments are safe against network timeouts or mid-flight DB errors. That requires integration tests and dedicated idempotency/transaction design.

## 8. Fake fixes that merely shorten the constructor

Some techniques make the parameter list look shorter on the surface while actually hiding dependencies.

### 8.1. "God Dependencies" object

```java
// Sketch of an anti-pattern.
final class AllDependencies {
    OrderStore orders;
    PaymentGateway payments;
    ReceiptSender receipts;
    DiscountPolicy discounts;
    TaxPolicy taxes;
    AuditLog audit;
    // ... adds everything the application has
}

final class CheckoutService {
    CheckoutService(AllDependencies everything) {
        // the service can fetch any dependency inside "everything"
    }
}
```

The constructor is down to one parameter, yet **actual coupling has not decreased**. Tests still must know which fields `AllDependencies` contains, classes can access unneeded infrastructure, and adding a new dependency no longer forces the constructor to expose a change in responsibility.

This differs from a **meaningful parameter object**, such as `RetryOptions(maxAttempts, timeout)`: those settings together express a single concept with invariants and can be validated as one unit.

### 8.2. Service locator

```java
// Sketch of an anti-pattern.
final class CheckoutService {
    void checkout(String id) {
        PaymentGateway payment = GlobalServices.get(PaymentGateway.class);
        // ...
    }
}
```

The class depends on a global container/registry that the constructor never discloses. Unit tests cannot easily swap an individual collaborator, and missing-binding errors may surface only when executing a specific business branch. **Using a DI container does not mean consumers call the container themselves to find dependencies.**

### 8.3. Builder for every service

```java
// Not necessarily better just because there is no multi-parameter constructor:
new CheckoutServiceBuilder()
    .orders(orders)
    .payment(payments)
    .tax(tax)
    .discount(discount)
    .audit(audit)
    .receipt(receipts)
    .build();
```

This is a usage sketch. A builder is useful when constructing **a configuration value object with many optional fields** or when the ordering of multiple values of the same type is error-prone. However, if those six objects reflect six unrelated responsibilities, a builder merely converts the parameter list into chained calls. Moreover, the builder must validate required fields before `build` to avoid creating an invalid object.

### 8.4. Optional dependencies and `null`

A constructor containing many nullable parameters can force tests to pass strings of `null`s:

```java
// Hard to read: what does null mean for each parameter?
new CheckoutService(repo, payment, null, null, null, true);
```

When a capability is genuinely optional, consider a meaningful **Null Object** (`NoOpAuditLog` if permitted), a well-defined configuration, or splitting business modes that have distinct contracts. Do not automatically treat `null` as "disable feature" for every required dependency; it can mask wiring errors.

## 9. When should a long constructor be kept?

Not every long parameter list requires splitting the class right away. Consider keeping it if:

- All parameters serve **a unified reason to change** and are used consistently in the primary behavior.
- Collaborators have clear lifecycles and roles, without overly coupling the service to concrete infrastructure.
- Splitting would only produce one-line delegating classes, increasing indirection without creating a meaningful abstraction.
- Unit tests can still isolate key behaviors and changes do not continually force unrelated old tests to be edited.

Conversely, prioritize refactoring when the class is frequently modified for **independent reasons**, mixes business logic with creating connections/files/gateways, or when testing a single rule requires mocking nearly the whole application.

**Judge by real changes:** an orchestration service with 5–6 clear dependencies can be better than a "manager" with 2 dependencies where each dependency is an object exposing the entire system.

## 10. Incremental refactoring in a live project

You do not need to rewrite an entire multi-responsibility class in one pull request. A controlled process:

1. **Measure the current state:** list each dependency, which methods use it, and why it changes. Distinguish dependencies from per-call data, configuration options, and lifecycle-managed resources.
2. **Protect existing behavior:** add unit tests or characterization tests for key flows, errors, and business outcomes.
3. **Identify cohesive clusters of behavior:** for example, discount/tax calculation has its own invariants and can be grouped into `QuoteCalculator`.
4. **Extract just enough abstraction:** move the logic and inject needed collaborators into the new component. Avoid creating an interface for every class when substitution or a testing seam is not needed.
5. **Wire at the composition root:** the root decides implementations and creation order; high-level consumers accept the new collaborator via constructor. During transitional refactoring, an outer façade/use case can be kept to preserve the public API.
6. **Re-run tests and inspect behavior:** check operation ordering, exceptions, idempotency, and resource cleanup—not just whether the code compiles.
7. **Remove unused dependencies:** avoid keeping legacy constructor parameters or temporary wrappers around indefinitely after refactoring.

### 10.1. A "which dependency is used where?" matrix

Before splitting, a small table can suggest boundaries:

| Business step | Discount | Tax | Payment | Store | Receipt | Audit |
| --- | --- | --- | --- | --- | --- | --- |
| Calculate total | Yes | Yes | No | No | No | No |
| Charge payment | No | No | Yes | No | No | No |
| Save order | No | No | No | Yes | No | No |
| Send/confirm | No | No | No | No | Yes | Yes |

In the example, **Discount and Tax** are used together in the pricing step, forming a meaningful group. **Receipt and Audit** both participate in sending/confirming, so a Decorator fits well. **Payment and Store** remain two separate ports in the orchestration; there is no strong reason to merge them merely to reduce parameter count.

This is not an automatic SRP-detection algorithm; it must be combined with domain understanding, consistency boundaries, and how the product actually evolves.

## 11. Relationship between long constructors, scope, and resources

A long constructor can also conceal another issue: **the class is accepting resources belonging to different lifecycles**.

Suppose `CheckoutService` is created once at application startup, yet its constructor receives a request-specific `Connection` or an `InputStream` read for a single transaction:

```java
// Dangerous design when CheckoutService is a singleton:
final class BadCheckoutService {
    private final java.io.InputStream requestBody;

    BadCheckoutService(java.io.InputStream requestBody) {
        this.requestBody = requestBody;
    }
}
```

The stream may already be closed after the first request, yet the singleton still retains the reference. This is a **captive dependency / scope mismatch** bug. Shrinking an eight-parameter constructor down to one parameter does not fix it.

Distinguish clearly:

- **Long-lived dependencies:** `PaymentGateway`, `OrderStore`, `QuoteCalculator` can be created by the root and injected into an application-scoped service if the implementations allow sharing.
- **Per-call data:** `orderId` and `subtotalCents` should be passed into `checkout(...)`.
- **Short-lived resources:** streams, transactions, or connections may need a factory/provider or be passed at the operation boundary with a clear ownership contract.

Example of a per-operation stream factory:

```java
interface InputFactory {
    java.io.InputStream open() throws java.io.IOException;
}

final class UploadImporter {
    private final InputFactory inputs;

    UploadImporter(InputFactory inputs) {
        this.inputs = java.util.Objects.requireNonNull(inputs);
    }

    long countBytes() throws java.io.IOException {
        // The factory is injected; the new stream belongs to this operation.
        try (java.io.InputStream in = inputs.open()) {
            long count = 0;
            while (in.read() != -1) {
                count++;
            }
            return count;
        }
    }
}
```

**Do not close a shared dependency merely because it was injected.** The composition root or designated owner closes long-lived resources once all consumers have stopped using them. With `InputFactory`, the `open()` contract in the example specifies that **the caller owns the returned stream**, so `try-with-resources` sits right at the operation. A DI container later helps with scope/lifecycle, but it cannot automatically fix using expired resources or double-closing them.

### 11.1. Singleton does not mean thread-safe

After refactoring, components like `QuoteCalculator` hold two `final` fields. That prevents reassigning references, but does not guarantee that the `DiscountPolicy`, `TaxPolicy`, or `PaymentGateway` implementations are safe under concurrent use. If the composition root shares one instance across requests, you must examine mutable state, execution threads, and concurrency contracts.

Conversely, do not hide per-request state in a singleton's fields just to reduce `checkout(...)` parameters. That creates races across requests and can leak data between threads.

## 12. Validating the design against business changes

Suppose the product team raises four requests:

| Request | First component to inspect | Why? |
| --- | --- | --- |
| Change discount from 10% to a tier-based rule | `DiscountPolicy` or strategy selection configuration | Pricing-specific formula |
| Switch from console receipts to email | `ReceiptSender` implementation and composition root | No need to modify pricing or workflow |
| Record an observability event after sending a receipt | `AuditedReceiptSender` / `AuditLog` | Observability responsibility at the delivery boundary |
| Payment times out; prevent double charging | `PaymentGateway` + checkout/idempotency workflow | Affects consistency and processing state, not just swapping an adapter |

If the first change forces edits to both `CheckoutService` and three unrelated tests, improper coupling likely remains. By contrast, the fourth request **may legitimately require** modifying the orchestrator, because idempotency concerns ordering and state across the whole use case. Good refactoring does not mean "from now on, the orchestrator never changes."

## 13. Design-error table and how to spot them

| Design smell | Impact | Direction to fix |
| --- | --- | --- |
| Constructor has many dependencies belonging to independent reasons to change | Class easily becomes a change bottleneck | Analyze responsibilities; extract cohesive collaborators |
| Trying to reduce parameter count with `AllDependencies` | Hides dependencies, hurts readability and testability | Keep specific dependencies in the constructor |
| Service uses a service locator or instantiates adapters with `new` | Hard to test, coupled to infrastructure details | Constructor injection and composition root |
| Builder merely wraps an overloaded class | Does not solve responsibility issues | Revisit SRP before choosing creation syntax |
| Mixing many nullable flags with required dependencies | Object easily initialized incompletely; confusing API | Meaningful configuration value objects; validate invariants |
| Testing one branch requires mocking every dependency | The class may be doing too much | Split logic by use case / business step |
| Over-splitting into many one-line wrappers | Increases indirection, hard to trace | Only create abstractions with clear behavior and boundaries |
| Mixing singletons with connections/request contexts | Use-after-close, state leakage | Factory/provider or per-operation parameters |
| Consumer closes an injected, shared resource | Double close, other consumers break | Define ownership at root or in contract |
| Creating a mega-facade "to have only one dependency" | Facade becomes a God Object | Use a façade only when it offers a cohesive contract |
| Wrapping payment, DB save, and email without failure handling | Risks double charges or inconsistent state | Design consistency, idempotency, and transactions separately |

## 14. Practice exercises

**Exercise 1 — Count responsibilities, not parameters.** An `InvoiceService` receives `InvoiceRepository`, `TaxPolicy`, `PdfRenderer`, `MailSender`, and `Clock`. It calculates taxes, renders PDFs, sends emails, and updates statuses. Name at least three distinct reasons to change and propose extraction boundaries.

*Hint:* Separate invoice/tax calculation, document generation, and notification sending if they have distinct contracts; the orchestrator can still coordinate an invoice-issuance use case.

**Exercise 2 — Choosing between a parameter object and God Dependencies.** Compare `RetryOptions(maxAttempts, timeoutMillis)` with `AllServices(repository, gateway, logger, clock, sender)`. Why can one be helpful while the other hides dependencies?

*Hint:* `RetryOptions` is a cohesive configuration concept with invariants; `AllServices` is a bag holding unrelated collaborators.

**Exercise 3 — Finding the right place for per-operation data.** `ReportService` has a constructor taking a repository, each report's file path, a user ID, and a clock. Which parameters should likely move to `generate(context, reportPath)` and why?

*Hint:* Repository and clock are usually stable per service; report path and user ID change per call. Validate actor/context at the trust boundary.

**Exercise 4 — Refactor and test.** Using the `CheckoutService` pattern in Section 6, add a `FixedFeeTaxPolicy` and a fake `PaymentGateway`. Write a test proving you can swap only the tax policy without modifying `CheckoutService`.

*Hint:* Inject the new implementation into `QuoteCalculator`; test `totalCents` with fixed inputs, then verify the workflow test calls payment with the computed total.

**Exercise 5 — Identify consistency issues.** In `CheckoutService.checkout`, payment succeeds but saving the order fails. Did extracting `QuoteCalculator` solve this error? What additional design is needed?

*Hint:* Not yet. This is a cross-boundary transaction and idempotency issue; states, retries, and guarantees must be defined per business requirements.

**Exercise 6 — Per-request resources.** A singleton `ImageService` receives an `InputStream` in its constructor and processes multiple times. Propose a revised API, resource owner, and testing approach.

*Hint:* The stream belongs to one operation; inject a stream-creating factory or pass the stream as a method parameter with an explicit closing contract. Test using `ByteArrayInputStream`.

**Exercise 7 — Should we split further?** An orchestration service takes only four collaborators, each with a stable responsibility. Unit tests are already isolated. A colleague wants to add two wrapper classes just to reduce four parameters down to two. What questions would you ask before agreeing?

*Hint:* What business concepts do the two wrappers represent, what reasons to change do they isolate, what new contracts do they introduce, and do they genuinely reduce coupling?

## 15. Code review checklist

1. **Does the constructor publicly declare the right required dependencies?** Are any dependencies hidden in `new`, static getters, or a service locator?
2. **Do the dependencies share a cohesive reason to change?** Can you state the primary responsibility of each collaborator?
3. **Is the class holding multiple unrelated workflows?** Should any step become a component with its own contract?
4. **Are parameters being reduced via a "dependency bag"?** Does the new object have genuine invariants or domain meaning?
5. **Is per-request data being passed into a singleton constructor?** Should it become a method parameter?
6. **Does the constructor validate invariants while avoiding I/O and side effects?** Is it easy to instantiate in unit tests?
7. **Does the composition root own wiring?** Does business logic choose implementations or read environment variables itself?
8. **Are scopes and ownership compatible?** Are short-lived or shared resources held or closed improperly?
9. **Can tests focus on individual rules?** Does testing a simple calculation require setting up a dozen mocks?
10. **After refactoring, are consistency and exception semantics preserved?** Is there risk of double charging, dropped notifications, or swallowed errors?

## 16. Takeaways

**A long constructor is a signal to examine the design, not a verdict.** Constructor injection does not create extra responsibilities; it makes **dependencies obvious**. If a class calculates prices, operates infrastructure, sends notifications, and handles unrelated policies all at once, revisit responsibility boundaries rather than pushing dependencies into a service locator, `AllDependencies`, or a builder just to make the signature look neat.

Good refactoring extracts **cohesive behavior**, so each component exposes the dependencies it needs and can be tested in plain Java. The **composition root** remains responsible for choosing and wiring implementations; more wiring lines are an acceptable trade for clearer business code. Finally, do not overlook **scope, ownership, exceptions, and transactional consistency**: a DI container can automate creation and wiring, but it cannot substitute for those core design decisions.
