# Distinguishing Dummy, Stub, Fake, Spy, and Mock by Purpose

A major benefit of **Dependency Injection (DI)** is that a business class can receive its collaborators through its constructor instead of creating them itself. During testing, you can replace a real dependency such as a database, email service, or payment system with a **test double**: a stand-in object that satisfies the contract required by the class under test.

However, not every stand-in object has the same job. One object merely **fills a slot** so the constructor can be called; another **returns preconfigured data**; another **simulates part of the real behavior**; another **records calls**; and another **verifies expected interactions**. Their common names are **dummy, stub, fake, spy, and mock**.

This lesson belongs to the **Testing** chapter of the **DEPENDENCY_INJECTION** module. We will distinguish these five roles by the **purpose of each test**, using **constructor injection**, **plain Java**, hand-written test doubles, and a standalone runnable program, before examining how mocking libraries and DI containers support these techniques.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what all kinds of **test doubles** have in common and why they let you test a class independently of system-wide wiring.
- Choose a **dummy**, **stub**, **fake**, **spy**, or **mock** based on the testing question you need to answer.
- Distinguish **state-based verification** (*state/result checking*) from **interaction-based verification** (*interaction checking*).
- Create simple test doubles yourself using plain Java interfaces, lambdas, and classes without needing a mocking library.
- Recognize tests that are overly coupled to call-level details, as well as the risks when a fake does not faithfully uphold the real adapter's contract.
- Know when **contract tests** or **integration tests** are still necessary alongside unit tests.

## 2. A Test Double Is a Role, Not Necessarily a Fixed Class Type

Suppose a business class `CheckoutService` takes four dependencies:

```java
CheckoutService(
        PriceCatalog prices,
        OrderStore orders,
        ReceiptSender receipts,
        AuditSink audit)
```

In production, `OrderStore` might be a database adapter and `ReceiptSender` might call an email service. In a unit test, we want to control prices, avoid sending real emails, observe saved orders, and verify audit events. We replace each dependency with an object suited to that responsibility.

**Test double** is the umbrella term for those stand-in objects. A practical classification:

| Role | Primary Purpose | Example | What Is Usually Checked? |
| --- | --- | --- | --- |
| **Dummy** | Passed to satisfy parameters, **unused** in the execution path under test | `AuditSink` never called when invalid input is rejected early | Does execution stop before touching the dependency? |
| **Stub** | Supplies **predefined outputs** to steer the scenario | `PriceCatalog` always returns 2,000 cents for the test SKU | The business result when the dependency returns that value |
| **Fake** | Has a **simple but working implementation** of part of the contract | `InMemoryOrderStore` stores and reads orders using a `Map` | Post-operation state/results without a database |
| **Spy** | **Records what happened** for the test to inspect afterward | `RecordingReceiptSender` collects the list of sent orders | Actual calls, arguments, and order if needed |
| **Mock** | Represents **interaction expectations** and verifies them | `ExpectedAuditSink` requires one specific event | Which calls must or must not happen |

These descriptions are a **common testing vocabulary**, not five mandatory Java interfaces. A hand-written object can **both return preset data and record calls**. In that case, its role depends on **how the test uses it**.

In particular, a library such as Mockito may call an object created via `mock(...)` a “mock” even when you only configure return values like a **stub**. Conversely, a “spy” in some libraries can be a **wrapper around a real object**, letting real methods run while recording interactions. Therefore, state the **purpose and verification style** clearly instead of relying solely on variable names or framework method names.

## 3. Start from the Test Question, Not the Tool

A unit test usually follows three familiar steps:

1. **Arrange**: construct the object under test (*system under test — SUT*) and set up the required data and dependencies.
2. **Act**: execute the behavior being tested.
3. **Assert**: verify outcomes/state or interactions that matter to the contract.

Diagram:

```mermaid
flowchart TD
    Test["Test"]
    SUT["CheckoutService<br/>system under test"]
    Prices["PriceCatalog<br/>stub: fixed price"]
    Store["OrderStore<br/>fake: in-memory storage"]
    Sender["ReceiptSender<br/>spy: records calls"]
    Audit["AuditSink<br/>mock: expectations"]
    Test -->|"constructs and invokes"| SUT
    Test -->|"configures/observes"| Prices
    Test -->|"observes state"| Store
    Test -->|"inspects calls"| Sender
    Test -->|"sets expectations, verifies"| Audit
    SUT --> Prices
    SUT --> Store
    SUT --> Sender
    SUT --> Audit
```

In a test that rejects input **before calling any dependency**, all four objects next to the SUT can act as dummies because **none of them may be used**. In a success-path test, those same constructor positions suit a stub, a fake, a spy, and a mock.

Before choosing a double, ask:

- Do I want to **feed input data into the SUT** or **observe an effect**?
- Can the business behavior be verified via **return values/state**?
- Is there an interaction that is a **mandatory contract requirement** (for example, sending a payment request at most once)?
- Do I need a near-real working implementation to support multiple sequential operations?
- Should the dependency not be called at all in the branch under test?

## 4. Dummy: Just Fills a Slot, Never Used

A **dummy** exists to satisfy a constructor or method signature, and **the test's execution path never uses it**. For example, `CheckoutService.place(...)` must reject quantity 0 **before** looking up prices or persisting data. We still have to pass constructor dependencies, even though they do not need to work.

```java
// Illustrative code: AuditSink is an interface with a record(String) method.
AuditSink unusedAudit = event -> {
    throw new AssertionError("dummy must not be called");
};
```

If the test enters a path that calls the dummy, that error catches the unexpected call. When only an irrelevant placeholder is needed and the constructor permits `null`, some tests pass `null` as a dummy. However, **do not pass `null` just to avoid creating a double** if the constructor enforces `requireNonNull`: the test will fail during Arrange before reaching the behavior under test.

**Tell-tale sign:** the test does not care **what the dummy returns** or **how many times it was called**, because it is never used in the scenario under examination. If you need the dummy to return a value, it is acting as a stub; if you need to check whether it was called, it is acting as a spy/mock.

## 5. Stub: Controlling Dependency Outputs

A **stub** returns prepared data to place the SUT into a deterministic situation:

```java
// Example of a SKU price lookup contract.
PriceCatalog prices = sku -> 2_000L;
```

When the service buys 2 items, a stub returning 2,000 cents lets you check the 4,000-cent total calculation without calling a real pricing service.

A stub can:

- Return a fixed value.
- Return values keyed by arguments, such as SKU A = 2,000, SKU B = 3,500.
- Intentionally throw an exception to exercise an error branch.
- Return data following a preconfigured sequence.

A stub **does not necessarily** inspect how the SUT calls it. Its usual goal is to **control inputs** so the test can assert on the SUT's output.

```java
// Used in a test covering dependency error handling.
PriceCatalog unavailablePrices = sku -> {
    throw new IllegalStateException("price source unavailable");
};
```

The test can prove the service reports errors properly when prices cannot be looked up, but a stub throwing an exception **does not prove** that the real network adapter throws that exact exception in every circumstance. You still need to verify the real adapter's error contract.

## 6. Fake: A Simple Implementation with Real Behavior

A **fake** provides a working implementation of the contract, usually enough to support multiple calls and observable state. For example:

```java
final class InMemoryOrderStore implements OrderStore {
    private final java.util.Map<String, Order> orders =
            new java.util.LinkedHashMap<>();

    @Override
    public void save(Order order) {
        if (orders.putIfAbsent(order.id, order) != null) {
            throw new IllegalStateException("duplicate order id");
        }
    }

    java.util.Optional<Order> find(String id) {
        return java.util.Optional.ofNullable(orders.get(id));
    }
}
```

This is **illustrative code**; the complete types and runnable program appear in Section 9. The fake has real state: `save` mutates the `Map`, `find` looks entries up, and duplicate IDs are rejected. It does more than return a hardcoded answer.

A fake is useful when a test needs **read-after-write**, multiple records, or a small workflow, yet it is not equivalent to a real database:

- It has no database-like transactions, locking, or isolation.
- It does not faithfully reproduce connection errors, timeouts, or data corruption.
- A plain `LinkedHashMap` is not safe for concurrent updates across multiple threads.
- It has no durability across runs unless specifically designed for that.

Therefore, a fake should **preserve the contract guarantees that tests rely on**, while **contract tests** or **integration tests** still verify the real adapter. Never treat passing fake-based unit tests as proof that database mappings or transactions are right.

## 7. Spy: Observing Calls That Occurred

A **spy** records a trace of interactions so the test can inspect it **after execution**:

```java
final class RecordingReceiptSender implements ReceiptSender {
    final java.util.List<String> sentOrderIds =
            new java.util.ArrayList<>();

    @Override
    public void send(Order order) {
        sentOrderIds.add(order.id);
    }
}
```

After invoking the SUT:

```java
// Assumes the spy was injected and the service placed order O-1.
if (!spy.sentOrderIds.equals(java.util.List.of("O-1"))) {
    throw new AssertionError("unexpected receipt requests");
}
```

Why is this a spy?

- When created, the spy **does not require a specific call to happen** to define its validity up front.
- It records what it received: call counts, arguments, or order if needed.
- The test performs **assertions on the recorded data** after Act.

Not every spy only records: a spy in a mocking library can delegate to a real object or run default behavior. However, if running the real method sends real emails or processes real payments, you must **avoid wrapping real adapters with spies in unit tests** unless side effects are controlled.

**Be careful with ordering:** only assert call order if it matters to the contract. If saving and auditing can happen in either order while keeping the business behavior valid, a test that forces “always audit before save” becomes brittle and impedes refactoring.

## 8. Mock: Verifying Expected Interactions

Under the behavior-focused distinction, a **mock** is configured with an **interaction expectation** before running and provides a mechanism to verify that expectation:

```java
final class ExpectedAuditSink implements AuditSink {
    private final String expectedEvent;
    private int calls;

    ExpectedAuditSink(String expectedEvent) {
        this.expectedEvent = expectedEvent;
    }

    @Override
    public void record(String event) {
        if (!expectedEvent.equals(event)) {
            throw new AssertionError("unexpected audit event");
        }
        calls++;
        if (calls > 1) {
            throw new AssertionError("audit called more than once");
        }
    }

    void verify() {
        if (calls != 1) {
            throw new AssertionError("audit must be called once");
        }
    }
}
```

Here, the test sets up the **expectation before Act**: a specific event must be recorded **exactly once**. While the SUT runs, the mock rejects wrong events or extra calls, and `verify()` catches **missing** calls.

A helpful distinction:

- **Spy:** “What calls happened? Let me inspect the recorded data afterward.”
- **Expectation-based mock:** “I require interaction X to happen according to these rules; verify it.”

Do not turn every collaborator into a mock just to police every internal call. When a test asserts call counts for `getPrice`, `save`, `send`, the order of every method, and the algorithmic structure even when outputs are correct, it suffers from **over-specification** (binding too tightly to implementation details). Mock **contract-significant interactions**, such as not calling a gateway on invalid input or requesting payment only once.

## 9. Plain Java: A Hands-On Example Using All Five Roles

We implement `CheckoutService` with four required collaborators:

1. `PriceCatalog` supplies unit prices.
2. `OrderStore` saves priced orders.
3. `ReceiptSender` requests sending a receipt.
4. `AuditSink` records an order-creation event.

To show each role clearly, the success test uses a **price stub**, a **fake store**, a **spy sender**, and an **audit mock**. The zero-quantity rejection test uses **dummies**, because execution must stop before any dependency is called.

Save the entire program in **`Main.java`**. This is a self-contained example—**no emails sent, no database connections, no network calls, and no testing framework needed**.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class Main {
    interface PriceCatalog {
        long unitPriceCents(String sku);
    }

    interface OrderStore {
        void save(Order order);
    }

    interface ReceiptSender {
        void send(Order order);
    }

    interface AuditSink {
        void record(String event);
    }

    // Value object representing the business outcome.
    static final class Order {
        final String id;
        final String sku;
        final int quantity;
        final long totalCents;

        Order(String id, String sku, int quantity, long totalCents) {
            this.id = Objects.requireNonNull(id, "id");
            this.sku = Objects.requireNonNull(sku, "sku");
            if (id.isBlank() || sku.isBlank() || quantity <= 0
                    || totalCents < 0) {
                throw new IllegalArgumentException("invalid order");
            }
            this.quantity = quantity;
            this.totalCents = totalCents;
        }
    }

    // SUT: knows only the contracts, never constructs adapters itself.
    static final class CheckoutService {
        private final PriceCatalog prices;
        private final OrderStore orders;
        private final ReceiptSender receipts;
        private final AuditSink audit;

        CheckoutService(
                PriceCatalog prices,
                OrderStore orders,
                ReceiptSender receipts,
                AuditSink audit) {
            this.prices = Objects.requireNonNull(prices, "prices");
            this.orders = Objects.requireNonNull(orders, "orders");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        Order place(String orderId, String sku, int quantity) {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(sku, "sku");
            // Must reject invalid input BEFORE calling collaborators.
            if (orderId.isBlank() || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("invalid order input");
            }

            long unitPrice = prices.unitPriceCents(sku);
            if (unitPrice < 0) {
                throw new IllegalStateException("negative catalog price");
            }

            long total = Math.multiplyExact(unitPrice, quantity);
            Order order = new Order(orderId, sku, quantity, total);
            orders.save(order);
            receipts.send(order);
            audit.record("created " + orderId);
            return order;
        }
    }

    // STUB: provides a predefined unit price for a SKU.
    static final class FixedPriceCatalog implements PriceCatalog {
        private final String expectedSku;
        private final long price;

        FixedPriceCatalog(String expectedSku, long price) {
            this.expectedSku = Objects.requireNonNull(expectedSku);
            if (price < 0) {
                throw new IllegalArgumentException("negative stub price");
            }
            this.price = price;
        }

        @Override
        public long unitPriceCents(String sku) {
            if (!expectedSku.equals(sku)) {
                throw new IllegalArgumentException("unknown test SKU");
            }
            return price;
        }
    }

    // FAKE: actually stores into a Map, though only in memory.
    static final class InMemoryOrderStore implements OrderStore {
        private final Map<String, Order> saved = new LinkedHashMap<>();

        @Override
        public void save(Order order) {
            Objects.requireNonNull(order, "order");
            if (saved.putIfAbsent(order.id, order) != null) {
                throw new IllegalStateException("duplicate order id");
            }
        }

        Optional<Order> find(String id) {
            return Optional.ofNullable(saved.get(id));
        }
    }

    // SPY: merely observes receipt sending requests.
    static final class RecordingReceiptSender implements ReceiptSender {
        final List<String> sentOrderIds = new ArrayList<>();

        @Override
        public void send(Order order) {
            sentOrderIds.add(order.id);
        }
    }

    // Hand-written MOCK: sets expectations upfront, verifies afterward.
    static final class ExpectedAuditSink implements AuditSink {
        private final String expectedEvent;
        private int calls;

        ExpectedAuditSink(String expectedEvent) {
            this.expectedEvent = Objects.requireNonNull(expectedEvent);
        }

        @Override
        public void record(String event) {
            if (!expectedEvent.equals(event)) {
                throw new AssertionError("unexpected audit event: " + event);
            }
            calls++;
            if (calls > 1) {
                throw new AssertionError("audit called more than once");
            }
        }

        void verify() {
            if (calls != 1) {
                throw new AssertionError(
                        "expected one audit call; actual=" + calls);
            }
        }
    }

    static void checkHappyPath() {
        // Arrange: each double plays a distinct role in the test.
        PriceCatalog stub = new FixedPriceCatalog("BOOK", 2_000L);
        InMemoryOrderStore fake = new InMemoryOrderStore();
        RecordingReceiptSender spy = new RecordingReceiptSender();
        ExpectedAuditSink mock = new ExpectedAuditSink("created O-1");

        CheckoutService sut = new CheckoutService(
                stub, fake, spy, mock);

        // Act.
        Order actual = sut.place("O-1", "BOOK", 2);

        // Assert business result and fake state.
        if (actual.totalCents != 4_000L
                || actual.quantity != 2
                || fake.find("O-1").isEmpty()
                || fake.find("O-1").get() != actual) {
            throw new AssertionError("incorrect order result");
        }

        // Assert interactions recorded by the spy.
        if (!spy.sentOrderIds.equals(List.of("O-1"))) {
            throw new AssertionError("incorrect receipt requests");
        }

        // Verify the expectations configured on the mock.
        mock.verify();
    }

    static void checkInvalidInputWithDummies() {
        // Arrange: every dependency is just a DUMMY for this branch.
        PriceCatalog unusedPrices = sku -> {
            throw new AssertionError("dummy prices were used");
        };
        OrderStore unusedStore = order -> {
            throw new AssertionError("dummy store was used");
        };
        ReceiptSender unusedReceipts = order -> {
            throw new AssertionError("dummy receipts were used");
        };
        AuditSink unusedAudit = event -> {
            throw new AssertionError("dummy audit was used");
        };

        CheckoutService sut = new CheckoutService(
                unusedPrices, unusedStore, unusedReceipts, unusedAudit);

        // Act: invalid quantity; the service must stop early.
        boolean rejected = false;
        try {
            sut.place("O-BAD", "BOOK", 0);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("invalid quantity was accepted");
        }
    }

    public static void main(String[] args) {
        checkInvalidInputWithDummies();
        System.out.println("Dummy check: PASS");

        checkHappyPath();
        System.out.println("Stub/Fake/Spy/Mock check: PASS");

        System.out.println("Plain Java verification: PASS");
    }
}
```

Compile and run with **JDK 11 or later**:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Dummy check: PASS
Stub/Fake/Spy/Mock check: PASS
Plain Java verification: PASS
```

### 9.1. Analyzing the Success-Path Test

In `checkHappyPath()`:

1. `FixedPriceCatalog` is a **stub** because it controls **returned data**: a unit price of 2,000 cents for `BOOK`. The test does not need to know how real price lookups work.
2. `InMemoryOrderStore` is a **fake** because it actually maintains order state and allows subsequent lookups. It can support multiple operations, though it does not replicate a full real database.
3. `RecordingReceiptSender` is a **spy** because it merely records the order IDs for which the SUT requested a receipt; the test inspects the list after Act.
4. `ExpectedAuditSink` is a **mock** because it sets an upfront expectation that `"created O-1"` is recorded once; `verify()` ensures it was not missed.
5. `CheckoutService` is created using **constructor injection**; it has no idea whether its four dependencies are real, simulated, or test-only.

The test verifies both **business outcomes** (total price) and **observable effects** (order saved, receipt requested, audit recorded). There is no need to boot the application, invoke a composition root, or run a DI container.

### 9.2. Analyzing the Input-Rejection Test

In `checkInvalidInputWithDummies()`, all four collaborators have implementations that throw `AssertionError` if used. Even though they execute a defensive check when called, **their role in this scenario is still dummy**: the test does not need an answer from any collaborator.

If `CheckoutService` accidentally called `prices.unitPriceCents(...)` **before** checking quantity, the test would fail with an `AssertionError`. That confirms the boundary: “invalid input must be rejected before any side effects.”

**Important note:** this test currently proves only *the quantity = 0 branch* stops in the right place. It does not automatically prove that all invalid input cases—such as blank SKU, blank ID, negative price, or arithmetic overflow—have matching policies. You should add tests for those cases in real production code.

### 9.3. Why Fake Results Do Not Prove Transactions Are Correct

The SUT saves the order, requests a receipt, and records an audit event. If `ReceiptSender.send(...)` throws **after the fake store has already saved**, the data remains in the store. The example **does not implement rollback** across this sequence of side effects.

In production, you may need transactions, an outbox, idempotency, or compensation strategies depending on the business requirements. **Fake-based unit tests do not automatically guarantee consistency across databases and external services.** Keep testing DI design separate from testing real transactions and operations.

## 10. State-Based Verification vs. Interaction-Based Verification

Both verification styles are often used together, each emphasizing different aspects:

| Verification Style | Question | Example | Common Doubles |
| --- | --- | --- | --- |
| **State-based** | After the action, are the state and result correct? | Total = 4,000 cents; fake store contains order `O-1` | Stub supplies inputs, fake holds state |
| **Interaction-based** | Did the SUT collaborate properly with its dependencies? | Sender was called for `O-1`; audit was called once | Spy or mock |

Prefer **observable results/behavior** when they suffice to prove the contract. Add interaction checks only when **calling a collaborator is itself part of the requirement**, such as:

- Do not transfer money twice.
- Do not publish an event when data is invalid.
- Unregister listeners when closing resources.
- Request persistence before returning success, if that is the use case contract.

By contrast, interactions such as how many times a private helper was called, whether a loop or stream was used, or whether a read method was invoked two or three times are typically **implementation details**. Mocking them too rigidly makes tests fail on refactors that preserve business behavior.

**There is no absolute rule** that state-based is always good and interaction-based is always bad. A side effect such as sending an email often leaves no internal SUT state to assert on; a spy/mock is the right choice when checking a **genuinely important collaboration boundary**.

## 11. One Test Double Can Play Multiple Roles

Consider an object that both returns a preset value and logs the SKUs looked up:

```java
// Conceptual code: the PriceCatalog interface is defined in Section 9.
final class RecordingPriceCatalog implements PriceCatalog {
    final java.util.List<String> queriedSkus =
            new java.util.ArrayList<>();

    @Override
    public long unitPriceCents(String sku) {
        queriedSkus.add(sku);
        return 2_000L;
    }
}
```

If the test only uses the 2,000 price to check the total, this object serves as a **stub**. If the test asserts on `queriedSkus`, it also serves as a **spy**. If the test configures “must receive SKU `BOOK` once” and verifies that expectation, it exhibits **mock-like behavior**.

This explains why classifying by **purpose** is more useful than classifying by class name or double-creation tool. A mocking library may provide objects supporting all three styles, yet you still must decide **what to assert**.

### 11.1. Is the Difference Between a Stub and a Fake Always Sharp?

Not always. A stub can look up answers from a table; a fake might wrap only a small `Map`. A practical boundary is:

- **Stub:** focused on **returning canned answers** to steer a test scenario.
- **Fake:** provides a **working version** of a dependent system, usually maintaining state or simple rules so tests can interact with it repeatedly.

If classifying them does not make the test clearer, do not turn it into a terminology debate. What matters more is that the double has a **clear contract**, **appropriate scope**, and **does not mask business bugs**.

## 12. Choosing a Double by Test Objective

| Objective | Starting Choice | Why |
| --- | --- | --- |
| Check validation stops before touching dependencies | **Dummy** with a guard if called | No need to build behavior that should never run |
| Check calculation when catalog returns a fixed price | **Stub** | Easy to control inputs and expected output |
| Check write-then-read flows via a simple repository | **Fake** | Holds real in-memory state without a database |
| Check that a notification request includes the right ID | **Spy** | Inspects after Act; easy to read |
| Check that a gateway is called strictly once | **Mock** or spy with explicit assertions | Interaction is part of the contract |
| Check transactions, isolation, and database schema | **Real adapter in an integration test** | Fakes do not reproduce real infrastructure fully |
| Check the full object graph and adapter selection config | **Composition/integration test** | Unit tests with doubles do not verify production wiring |
| Check retry when a dependency throws an exception | **Stub/programmable double** | Produces repeatable failures, though assert retries only if policy warrants |

A single test can need **multiple types of doubles at once**, as shown in the Java example above. That does not make the test less of a “pure unit” test if it exercises one SUT and actively controls out-of-scope collaborators.

## 13. Using a Mocking Library Without Losing Design Clarity

Mocking libraries auto-generate interface/class implementations, configure return values, capture arguments, and verify call counts. Still, **no library chooses business-appropriate assertions for you**.

Illustrative **pseudocode showing the idea**, not a standalone program or mandatory API syntax for any specific framework:

```text
prices = mock(PriceCatalog)
when prices.unitPriceCents("BOOK") -> return 2000

sender = mock(ReceiptSender)
service = new CheckoutService(prices, store, sender, audit)

service.place("O-1", "BOOK", 2)

verify sender.send(order whose id == "O-1") exactly once
```

In this snippet, `prices` is created via an API named *mock*, yet because it only **returns preset data**, it plays the **stub role**. `sender` is used to **verify an interaction**, closer to the mock purpose. If a tool offers a spy wrapping a real instance, check whether calling the real method causes I/O or unintended side effects.

When moving from plain Java to JUnit/Mockito or another framework:

- Keep **assertions that describe business behavior** rather than mirroring the entire list of internal calls.
- Do not assume unconfigured mock defaults (`null`/0/false) match domain semantics; they can cause misleading failures.
- Do not use mocks to ignore the real adapter's contract altogether.
- Consider using a fake for a repository when it clarifies state-based checks; consider a spy/mock for **output ports** with side effects.
- Do not treat mock-creation or mock-injection annotations as proof that production scopes, lifecycles, or the composition root are correct.

## 14. How DI Shapes Unit Testing

With **constructor injection**, the business object publicly declares its required contracts:

```java
CheckoutService sut = new CheckoutService(
        priceCatalog,
        orderStore,
        receiptSender,
        auditSink);
```

The test instantiates the SUT **in plain Java**, without starting a container. That is a useful sign of a testable design: the test can pick stubs/fakes/spies/mocks suited to its goal without altering global configuration.

However, **DI does not mean every dependency must be mocked**. A value object, pure calculator, or simple immutable strategy can usually be used for real. Mocking them can make tests harder to read.

By contrast, if a service calls `GlobalContainer.get(ReceiptSender.class)` or `new SmtpClient(...)` internally, tests struggle to substitute appropriate doubles. It is better to let the **composition root** pick adapters at runtime while tests pass collaborators directly into the constructor.

### 14.1. When Do You Need to Test the Composition Root Too?

Unit testing `CheckoutService` with doubles only proves the service works **with the supplied dependencies**. It does not prove:

- The composition root picks the right adapter for production.
- All required dependencies are created and wired completely.
- A singleton does not mistakenly hold onto a request-scoped dependency.
- Pools, clients, and listeners start and close in the right lifecycle order.
- Real database/email adapters obey the contract assumed in tests.

Therefore, after unit tests, you still need appropriate **composition/wiring** and **integration** checks. This is especially important before scaling from manual DI to a DI container.

## 15. Common Pitfalls

| Pitfall | Consequence | How to Improve |
| --- | --- | --- |
| Calling every double a “mock” and verifying every call | Tests couple to implementation details | Pick by goal: data, state, or interaction |
| Using a dummy when the service actually calls it | Test fails or gets unexpected `null` | Use dummies only on paths that truly never need the collaborator |
| Stub returns values violating the contract | Tests pass on unrealistic domain behavior | Document units, error conditions, and invariants |
| Fake diverges from the real adapter on key rules | Unit tests pass while production fails | Add contract tests and integration tests |
| Spy wraps a real client in a unit test | Accidentally sends real emails/transactions | Use side-effect-free recording doubles or isolate adapters |
| Mock expects too many internal steps | Harmless refactors break tests | Verify only interactions that are true contract obligations |
| Testing only the happy path | Misses bad input, retries, dependency errors, cleanup | Add deliberate failure-path tests |
| Sharing mutable test doubles across tests | Order-dependent test results | Instantiate fresh doubles per test or reset explicitly |
| Treating an in-memory fake as proof of transaction safety | Misses isolation, rollback, concurrency | Run integration tests with a real database/adapter |
| Mocking dependencies of dependencies instead of the SUT's | Overly complex setup, unclear boundaries | Place test doubles right at the SUT's boundary |

## 16. Workflow for Selecting Test Doubles for a Use Case

1. **Identify the SUT and the contract to prove.** For example, `CheckoutService.place` must calculate the right total and request a receipt for valid orders.
2. **List the dependencies the SUT uses directly.** Base this on its constructor, not on every bean in the container.
3. **Mark dependencies not called** in the branch under test. These can be guarded dummies.
4. **Mark dependencies needed to supply data** that drives the scenario. Use stubs with explicit values or exceptions.
5. **Mark dependencies needing a simple working implementation** across multiple operations. Consider a fake and the scope of its state.
6. **Mark effects to observe** on output ports. Use a spy to capture arguments or a mock when an interaction expectation is mandatory.
7. **Write behavioral assertions.** Favor meaningful outcomes and state; verify call counts or order only when the contract requires it.
8. **Add failure branches**: invalid input, dependency errors, overflow, duplicates, timeouts, or cancellation where relevant.
9. **Review double limitations.** Fakes/spies do not fully represent real adapters; plan appropriate contract and integration tests.
10. **Separate test lifecycles from production.** Do not use production adapters just for coverage, and do not leak recorders or fake state across tests.

## 17. Self-Check

**Scenario A.** `PaymentService` must reject negative amounts before calling the gateway. The test passes a gateway that throws an error if invoked; since the amount is negative, the gateway is never called. What role does the gateway play?

**Hint:** **Dummy** in this branch. The test needs neither data nor effects from the gateway; it only ensures the error path stops before touching the dependency.

**Scenario B.** A test verifies discounts when `CustomerTierProvider` always returns `GOLD`. The stand-in object merely returns that value and records nothing. What role is it?

**Hint:** **Stub**, because it controls the data the SUT receives to test a scenario.

**Scenario C.** A repository uses a `HashMap` to support `save` and `find`, letting the test read data back after saving. What role is it? Does it prove SQL transactions work?

**Hint:** **Fake**. It has a simple stateful implementation, yet it does not fully represent database transactions, isolation, or mappings; the real adapter must still be tested.

**Scenario D.** A sender stores every order ID it receives in a `List`. After the SUT runs, the test asserts the list equals `["O-1"]`. What role is it?

**Hint:** **Spy**, used for recording interactions and inspecting them afterward.

**Scenario E.** Before calling the SUT, the test specifies that audit must receive `"created O-1"` once and calls `verify()` afterward. What role is it?

**Hint:** **Mock**, based on interaction expectations.

**Scenario F.** Mockito creates an object with `mock(PriceCatalog.class)`, configures it to return a fixed price, and the test only asserts the total amount without verifying calls. By purpose, what role is the object playing?

**Hint:** **Stub**, even though the creation API is named “mock”.

**Scenario G.** A mock requires `OrderService` to call three helpers in exact order; after refactoring to a different algorithm with the same business result and side effects, the test turns red. How can it be improved?

**Hint:** The test is coupled to implementation details. Verify the outcome and contract-significant interactions instead of non-essential helper ordering.

**Scenario H.** All unit tests using a fake repository pass, yet production fails when two concurrent requests save the same ID. Is there a contradiction?

**Hint:** No. Fakes typically lack database concurrency, isolation, and constraints. Add contract/integration tests and review the real adapter's concurrency guarantees.

## 18. Key Takeaways

- **Dummy** fills a slot and is **unused** in the test scenario.
- **Stub** provides **preconfigured outputs** to control test conditions.
- **Fake** is a simple implementation with **real behavior/state** for part of the contract.
- **Spy** **records interactions** for post-act inspection; a **mock** typically carries **interaction expectations** to be verified.
- **Tool names do not dictate roles.** An object created via `mock()` can be used as a stub; one object can serve multiple roles.
- **Both state-based and interaction-based checks are useful** as long as assertions reflect business behavior rather than implementation details.
- **Constructor injection and a composition root** let tests supply appropriate doubles in plain Java; a DI container is not a prerequisite for good unit tests.
- **Test doubles do not replace real adapters** when verifying transactions, connectivity, configuration, concurrency, and resource lifecycles.

When facing a dependency in a test, ask: **“Do I need to ignore it, give the SUT a canned answer, simulate behavior, record what happened, or require an interaction to occur?”** That question guides you to pick a dummy, stub, fake, spy, or mock by **purpose**, rather than by habit or framework naming.
