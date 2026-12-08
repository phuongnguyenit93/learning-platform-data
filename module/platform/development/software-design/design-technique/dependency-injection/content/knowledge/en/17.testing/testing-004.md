# Verifying Behavioral Outcomes and Avoiding Over-Coupling to Internal Interactions

**Dependency Injection (DI)** lets us replace a real dependency with a fake, stub, or mock during testing. However, being able to substitute dependencies is **not enough to produce good tests**. If a test merely polices how many times object A called method B and in what exact order, a valid refactor can break the test even though the business outcome has not changed at all.

In the **Testing** section of the **Dependency Injection** module, the core principle is: **prioritize checking outcomes and commitments observable to users or external systems**, and verify interactions between objects only when **the interaction itself is part of the contract that needs protection**.

This lesson uses plain Java 17 to practice **constructor injection**, test with doubles, and distinguish resilient assertions from assertions hardcoded to implementation details. This mindset continues to hold as applications grow, gain a composition root, manage scope/lifecycles, and adopt a DI container.

## 1. Where Do Behavior Tests and Interaction Tests Differ?

Suppose a service accepts orders. Its business contract might stipulate:

- When an order is valid and does not yet exist, the system **saves the order**, returns a receipt, and **sends a confirmation notice**.
- When the order ID already exists, the system **rejects creating it again**, leaves the existing order untouched, and sends no new confirmation.
- When saving fails, the system **does not announce that the order was accepted**.

These are **observable behaviors**. A test can use a fake repository to inspect saved state, a recorder to inspect notices, and assert on return values or exceptions.

By contrast, details such as “the service must call `repository.findById()` exactly once” or “must call private helper X first” are usually **current implementation details**. If the repository later adds `existsById()` or the service introduces caching, the business outcome remains correct, yet a test tied to those details breaks.

| What Is Checked | Example Assertion | Assessment |
| --- | --- | --- |
| **Return value** | Receipt contains the promised order ID and description | Usually a solid behavior test |
| **Persistent state** | After placing an order, the repository reads back the exact order | Verifies results at the storage boundary |
| **Meaningful side effect** | Confirmation notice is sent when the order saves successfully | Interaction at a system boundary; can be part of the contract |
| **Meaningful failure path** | Save failure sends no success confirmation | Protects an important business commitment |
| **Execution detail** | `findById` was called exactly once | Easily over-constrained unless read count is a requirement |
| **Arbitrary internal order** | Must call helper A before helper B | Fragile under refactors that preserve behavior |
| **Object graph shape in a unit test** | Service must use specific adapter class X | Defeats dependency substitution when the contract only asks for an interface |

**Do not interpret “behavior test” as “never verify interactions.”** If an outbound call to an external system **is itself the outcome** to prove—such as sending exactly one email, never charging twice, or not writing an audit log after an operation fails—the test must observe that boundary interaction. What to avoid is tracking **every internal step**, including those outside the contract.

## 2. DI Enables Testability, But Doesn't Decide What Tests Should Assert

A service that instantiates its dependencies:

~~~java
// Illustrates tight coupling; adapter types are hypothetical.
final class OrderService {
    private final OrderStore store = new SqlOrderStore();
    private final ReceiptSender sender = new EmailReceiptSender();
}
~~~

This makes it hard for unit tests to control storage and email sending, as well as hard to induce storage failures deliberately without real infrastructure.

With **constructor injection**:

~~~java
final class OrderService {
    private final OrderStore store;
    private final ReceiptSender sender;

    OrderService(OrderStore store, ReceiptSender sender) {
        this.store = java.util.Objects.requireNonNull(store, "store");
        this.sender = java.util.Objects.requireNonNull(sender, "sender");
    }
}
~~~

The composition root selects adapters for production; tests can pass an `InMemoryOrderStore` and a `RecordingReceiptSender`. **Inversion of Control (IoC)** lies in the service receiving collaborators from outside rather than choosing and creating them itself.

~~~mermaid
flowchart TD
    Production["Production composition root"] --> ServiceA["OrderService"]
    StoreA["SQL OrderStore"] --> ServiceA
    SenderA["Email ReceiptSender"] --> ServiceA
    TestRoot["Test wiring point"] --> ServiceB["OrderService"]
    Fake["InMemoryOrderStore"] --> ServiceB
    Recorder["RecordingReceiptSender"] --> ServiceB
~~~

**DI lets us control the context**, while the **business contract** must determine the assertions. If you replace every dependency with a mock and demand every internal call match a script, tests remain brittle even though DI was applied cleanly.

## 3. Write the Behavioral Contract Before Choosing Test Doubles

Before writing a test, answer four questions:

1. **What are the inputs and preconditions?** For instance, an order with a valid ID, positive quantity, and an ID not yet present.
2. **What is the public outcome?** The returned receipt, the saved order, or the published exception.
3. **Which side effects are contractual?** Sending confirmation on success; sending nothing if saving fails.
4. **Which details are free to change?** How duplicates are checked, private helper call counts, implementation names, caching, or internal class splits.

If a test cannot point to a business or API-contract reason for an assertion, examine whether that assertion is locking down an **implementation detail**.

An expressive phrasing template:

> **Given** the store does not yet hold order O-1 and the service is injected with stand-in collaborators; **when** placing order O-1; **then** the expected receipt is returned, the order can be read back, and one matching confirmation is recorded.

This specification does not require the service to have a specific number of private methods, call `findById` a fixed number of times, or use any particular internal data structure.

## 4. Standalone Java 17 Example: Checking Outcomes Instead of Call Scripts

The example below is intentionally small to focus on **assertion abstraction level**. The service accepts two contracts:

- `OrderStore`: looks up and persists orders.
- `ReceiptSender`: dispatches acceptance confirmations.

In the tests, `InMemoryOrderStore` maintains in-memory state, and `RecordingReceiptSender` captures dispatched receipts. These are **test-owned doubles**, requiring no Mockito, JUnit, or DI container. The tests use a simple `check` helper so they run directly with JDK 17.

Save all of the following in `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record Order(String id, String sku, int quantity) {
    Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(sku, "sku");
        if (id.isBlank() || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String orderId, String description) {
    Receipt {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(description, "description");
    }
}

interface OrderStore {
    Optional<Order> findById(String id);

    void save(Order order);
}

@FunctionalInterface
interface ReceiptSender {
    void send(Receipt receipt);
}

final class OrderService {
    private final OrderStore store;
    private final ReceiptSender sender;

    OrderService(OrderStore store, ReceiptSender sender) {
        this.store = Objects.requireNonNull(store, "store");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    Receipt place(Order order) {
        Objects.requireNonNull(order, "order");

        if (store.findById(order.id()).isPresent()) {
            throw new IllegalArgumentException("Duplicate order");
        }

        store.save(order);
        Receipt receipt = new Receipt(
                order.id(),
                "Accepted " + order.sku() + " x" + order.quantity());
        sender.send(receipt);
        return receipt;
    }
}

// Fake represents outcome state rather than a call-expectation script.
final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> orders = new HashMap<>();
    private boolean failOnSave;

    void setFailOnSave(boolean value) {
        failOnSave = value;
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }

    @Override
    public void save(Order order) {
        if (failOnSave) {
            throw new IllegalStateException("Storage unavailable");
        }
        orders.put(order.id(), order);
    }
}

// Recording fake observes side effects across the confirmation boundary.
final class RecordingReceiptSender implements ReceiptSender {
    private final List<Receipt> sent = new ArrayList<>();

    @Override
    public void send(Receipt receipt) {
        sent.add(receipt);
    }

    List<Receipt> delivered() {
        return List.copyOf(sent);
    }
}

public class Main {
    public static void main(String[] args) {
        testSuccessfulOrder();
        testDuplicateOrder();
        testStorageFailure();
        testAlternativeCollaborator();
        System.out.println("PASS");
    }

    private static void testSuccessfulOrder() {
        InMemoryOrderStore store = new InMemoryOrderStore();
        RecordingReceiptSender sender = new RecordingReceiptSender();
        OrderService service = new OrderService(store, sender);

        Order order = new Order("O-1", "BOOK-7", 2);
        Receipt actual = service.place(order);
        Receipt expected = new Receipt("O-1", "Accepted BOOK-7 x2");

        check(actual.equals(expected),
                "Public result must be the exact receipt");
        check(store.findById("O-1").equals(Optional.of(order)),
                "Order must be saved and readable");
        check(sender.delivered().equals(List.of(expected)),
                "A successful order must produce exactly one confirmation");
    }

    private static void testDuplicateOrder() {
        InMemoryOrderStore store = new InMemoryOrderStore();
        RecordingReceiptSender sender = new RecordingReceiptSender();
        OrderService service = new OrderService(store, sender);

        Order original = new Order("O-2", "PEN-1", 1);
        service.place(original);

        boolean rejected = false;
        try {
            service.place(new Order("O-2", "PEN-1", 9));
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        check(rejected, "Duplicate order ID must be rejected");
        check(store.findById("O-2").equals(Optional.of(original)),
                "Original order must remain intact");
        check(sender.delivered().size() == 1,
                "Retrying with a duplicate ID must not send a new confirmation");
    }

    private static void testStorageFailure() {
        InMemoryOrderStore store = new InMemoryOrderStore();
        store.setFailOnSave(true);
        RecordingReceiptSender sender = new RecordingReceiptSender();
        OrderService service = new OrderService(store, sender);

        boolean failed = false;
        try {
            service.place(new Order("O-3", "ERASER-2", 3));
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Save failure must be reported");
        check(store.findById("O-3").isEmpty(),
                "Must not leave a falsely saved order behind");
        check(sender.delivered().isEmpty(),
                "Must not confirm acceptance when saving fails");
    }

    private static void testAlternativeCollaborator() {
        InMemoryOrderStore store = new InMemoryOrderStore();
        List<String> acceptedIds = new ArrayList<>();

        // Another implementation of ReceiptSender.
        ReceiptSender sender = receipt ->
                acceptedIds.add(receipt.orderId());

        OrderService service = new OrderService(store, sender);
        Receipt receipt = service.place(new Order("O-4", "RULER-1", 1));

        check(receipt.orderId().equals("O-4"),
                "Outcome does not depend on sender implementation");
        check(store.findById("O-4").isPresent(),
                "Store still saves the order properly");
        check(acceptedIds.equals(List.of("O-4")),
                "Another adapter still satisfies the confirmation contract");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 Main.java
java Main
~~~

Expected output:

~~~text
PASS
~~~

These tests **do not inspect** how many times `findById` was called, do not care whether the service uses private helpers, and do not enforce an internal lookup sequence beyond the published business relationships. They verify the return value, whether the order is present in the store, and whether confirmations are dispatched according to contract.

**Important limitation:** this is a **sequential model with no transactions or concurrency**. The “find then save” step can race in production if two requests share the same ID; storage-level unique constraints and atomic operations must be designed separately. Likewise, succeeding on save and failing on confirmation is not durably handled by this model. For reliable event delivery, a transactional outbox, retries, and idempotency may be needed depending on the system. Do not treat the example as a complete transactional protocol.

## 5. What Does a Brittle Test Look Like?

Suppose a test uses a mocking framework to assert the entire dependency call script:

~~~java
// Mockito-style pseudocode, NOT a standalone Java program.
// No need to run this snippet to understand the issue.
verify(store, times(1)).findById("O-1");
verify(store, times(1)).save(order);
verify(sender, times(1)).send(receipt);
verifyNoMoreInteractions(store, sender);
~~~

Some of these assertions are meaningful, yet constraints such as **`findById` must be called strictly once** and **no other interactions** can break the test when:

- The service switches from `findById` to `existsById`.
- An extra read step is added to verify data without changing the result.
- Logic is extracted into a new collaborator or an adapter is optimized.
- Caching reduces query count while keeping the public contract intact.

When tests protect **the order-placement outcome**, internal changes like these should not automatically turn tests red. “Mock everything and verify every method” turns tests into mirrors of the implementation rather than detectors of business regressions.

### Why Does `verifyNoMoreInteractions` Often Over-Constrain?

`verifyNoMoreInteractions` can be justified when the contract demands **strictly zero additional side effects** at a security or payment boundary. Using it on every dependency by default, however, turns every added log line, status check, or optimization path into a test failure.

Specify clearly **which interaction path is forbidden** and why. For instance, “must not send a confirmation if saving fails” is a business commitment; “must not call any other helper” usually is not.

## 6. When Is Interaction Verification Right and Necessary?

Some behaviors are **not observable solely through return values**. This is especially true for side effects outside the process or irreversible actions.

| Contract to Protect | Appropriate Interaction Assertion | What to Avoid |
| --- | --- | --- |
| Every valid saved order is confirmed once | Recorder holds exactly one notice with expected content | Verifying every internal method leading up to notification |
| Save failure sends no confirmation | Recorder stays empty after save error | Forcing a single private helper call order |
| Rejected requests must not charge money | Fake payment gateway records zero charge calls | Policing harmless read methods outside the contract |
| Retries must not duplicate side effects | Check idempotency key or actual charge count | Assuming “method called once” proves no double charge |
| Mandatory audit logging | Check audit event carries required content | Verifying some logger call occurred without checking semantics |

**Subtle distinction:** “send a confirmation” can be a direct business requirement, whereas “call `notifier.send()` once” is one **way of checking** that requirement through a test double. Assertions should convey domain meaning rather than turning internal method names into the contract unnecessarily.

If an API promises an important ordering—such as checking permissions before charging—you can verify the **order of meaningful public side effects**. Yet if a return value merely depends on two pure calculations, enforcing the call order between those two calculations usually adds zero test value.

## 7. Fake, Stub, Mock, and Spy: Choose by the Evidence You Need

Test double terms are sometimes used slightly differently across literature and frameworks. A useful distinction is:

| Double Type | Main Purpose | Example |
| --- | --- | --- |
| **Stub** | Supplies canned answers to put the test in a needed state | Repository returns an existing order or throws an error |
| **Fake** | Simple implementation working against a useful state model | Repository stores `Order` instances in a `HashMap` |
| **Mock** | Object used to verify expected interactions | Confirms a gateway receives a charge request per contract |
| **Spy/recording fake** | Records actual events/calls for the test to inspect | `RecordingReceiptSender` stores the list of sent receipts |

In the example, `InMemoryOrderStore` is a stateful fake; `RecordingReceiptSender` is a recording fake/spy. No framework is needed to grasp the principle.

**Choose doubles based on what needs to be observed**, not out of a habit to “mock every interface.” For stateful logic, a fake often expresses behavior far more clearly than long `when(...).thenReturn(...)` chains. For gateways with side effects, a recorder or mock is usually fitting.

Fakes carry risks too: a `HashMap` does not fully simulate SQL transactions, unique constraints, concurrent locks, or network failures. Unit tests with fakes **do not prove real adapters are correct**. To avoid false confidence, supplement them with **adapter contract tests** and integration tests on real infrastructure.

## 8. Designing Tests That Survive Refactors Yet Catch Real Bugs

A good test should **fail when the contract is broken**, while **continuing to pass when the implementation changes without altering the contract**.

Consider these changes to `OrderService`:

| Refactor | Is the Business Outcome Still Right? | How Should Behavior Tests Behave? |
| --- | --- | --- |
| Rename/switch `findById` to `existsById` on the port | Can be right if duplicate logic is unchanged | Behavior assertions still pass once the adapter/test double adapts |
| Extract `Receipt` construction into a separate class | Yes | Tests do not need to know about the new helper |
| Replace `HashMap` with another repository implementation | Yes, if contract matches | Behavior tests only care about resulting data |
| Drop the confirmation notice after saving | No | Tests must fail |
| Send confirmation even when saving fails | No | Failure-path tests must fail |
| Return the wrong order ID in the receipt | No | Return-value tests must fail |

When a public port changes from `findById` to `existsById`, the test double and test code must **compile against the new API**, yet the **behavioral assertions** do not need to be rewritten into a new interaction script. That is the essence of decoupling tests from implementation.

### Too Many Mocks in One Test Is a Design Signal

A class demanding 12 collaborators—forcing every unit test to construct 12 mocks just to invoke one method—may be taking on too many responsibilities. Do not rush to hide them all behind a service locator. Inspect whether responsibilities can be split, cohesive domain logic grouped, or an appropriate facade introduced. **DI exposes dependencies**; test friction is often useful design feedback rather than an inconvenience to conceal.

## 9. Specifying Failure Paths and Observable State

The happy path is usually easy to test; failure paths are where contracts need precision. Important questions include:

- When a storage dependency throws an exception, what error does the service report, and does it mistakenly claim success?
- When input data is invalid, does the service allocate external resources or trigger side effects?
- When another dependency fails **after saving already succeeded**, what is the resulting state? Does the system retry?
- Is idempotency required so a retried request does not trigger duplicate charges or notifications?
- Are connections, streams, or sessions closed even when an operation fails?

The `testStorageFailure` example verifies **the store did not persist the order** and **no confirmation was sent**. It does not require a rigid call sequence; it guards two meaningful negative outcomes.

Do not overgeneralize `testStorageFailure` into a claim that “confirmation can never be sent before saving” across **all implementations** without transactional guarantees. The current test only proves the behavior of a **sequential** configuration with a specific fake store. If production needs consistency across process crashes or network failures, suitable design and integration tests must be added.

### Verifying Exceptions Without Coupling to Internal Messages

If an API publishes an **exception type or error code**, tests should assert on that contract. Avoid asserting on full `NullPointerException` strings or adapter class names unless they are part of the public API. Diagnostic messages can legitimately change without breaking behavior.

In `Main.java`, the test only catches `IllegalStateException` on the storage-failure path and verifies the related state. A real application might define a domain-level `StorageUnavailableException` as part of its own API, giving clearer error reporting and more stable tests.

## 10. Boundaries Between Unit, Contract, and Integration Tests

Different testing goals call for different levels of realism:

| Testing Layer | Real Subject | Double or Infrastructure | Question Answered |
| --- | --- | --- | --- |
| **Unit test** | One service and its business logic | Injected fakes/stubs/recorders | Does the service obey its behavioral contract and error paths? |
| **Port/adapter contract test** | Adapters or interface implementations | Suitable test data and environment | Does the real adapter honor the port contract assumed by the fake? |
| **Integration/wiring test** | Multiple services, composition root, or DI container | Test database/API or near-real environment | Are bindings, lifecycles, and side effects wired accurately? |
| **End-to-end test** | User flow across major boundaries | Appropriate infrastructure | Does the user receive the expected outcome in the integrated system? |

Never boot an entire DI container just to prove a pure calculation returns the right number. Conversely, unit tests with mocks alone are insufficient to prove real connections, transactions, serialization, retries, or resource lifecycles work properly.

### Contract Tests Protect Compatibility Between Fakes and Real Adapters

Suppose `OrderStore.save(order)` must ensure `findById(order.id())` returns that order, and when saving fails it must not pretend to succeed. You can write **a shared set of behaviors** for port implementations and run it against both the fake and the test database adapter.

If a real adapter diverges from an important assumption (such as unique constraints or transactions), fake-based unit tests can create a false sense of security. Contract tests help keep test doubles from becoming **an imaginary world** detached from the real system.

Still, contract tests cannot prove every production property; scenarios involving isolation levels, race conditions, network faults, or scale still need dedicated integration-level tests.

## 11. Scope, State, and Test Isolation When Using a DI Container

Many tests fail intermittently because state leaks across runs:

- A singleton-scoped fake repository retains data from an earlier test.
- A static registry/singleton accumulates notifications across multiple tests.
- An application context is cached between tests while one test mutates a binding or mutable config.
- An executor or subscription keeps running after a test finishes.

A simple unit test should **create a fresh object graph** in each test:

~~~java
// Illustrates the principle—using types from Main.java in Section 4.
InMemoryOrderStore store = new InMemoryOrderStore();
RecordingReceiptSender sender = new RecordingReceiptSender();
OrderService service = new OrderService(store, sender);
~~~

This gives every test explicit control over initial data. When using a real DI container, you can build an isolated test context or reset only components meant to be reset; always close contexts and resources according to contract.

**Do not make tests pass by silently wiping global state at unclear times.** Isolation and lifecycle should be explicit choices in test setup.

For dependencies shared across services, you can write a small wiring test to verify **shared instance identity** or **required scope separation**, rather than making every unit test depend on object identity. That is a test of **wiring configuration**, not of individual business services.

## 12. Warning Signs That Tests Are Over-Coupled to Internals

Situations worth reviewing:

1. **Renaming a helper breaks dozens of tests**, even though outputs and side effects did not change.
2. **Transitive mocking**: testing service A requires knowing the internal structure of B, C, and D.
3. **Asserting on private state** solely to check that a line of code executed, instead of verifying API outcomes.
4. **Enforcing an uncontracted call order**, such as calling a formatter before a logger when both are pure or order-independent.
5. **Calling `verifyNoMoreInteractions` on every object** even when no requirement forbids extra calls.
6. **Mocking concrete implementation classes instead of ports** when the service could depend on a small, clear abstraction.
7. **Recomputing the algorithm in the test using the same steps** as production code; both code and test can share the same flawed assumption.
8. **Excessive detailed setup** obscures the business meaning of the test.

How to improve: express behavior in domain terms, observe at meaningful outputs and boundaries, and keep only interaction assertions that genuinely protect the contract.

### Balance: Do Not Miss Important Side Effects

A test that only asserts `receipt.orderId().equals("O-1")` can be **too weak**, because the service could return the right receipt while forgetting to save the order. Therefore, check **enough public outcomes and mandatory side effects**, avoiding the extreme of “only assert return values.”

The sweet spot is **minimal dependence on internal mechanics while remaining sensitive to business defects**.

## 13. Hands-On Exercises

**Exercise 1 — Classify assertions.** For `OrderService`, mark each check as contractual or implementation detail: returns the right receipt, saves the right order, calls `findById` once, sends no email after save failure, calls helper `buildReceipt` before `send`, creates at most one charge per idempotency key.

**Exercise 2 — Refactor a brittle test.** A Mockito test uses `verifyNoMoreInteractions(store, sender)`. Replace it with assertions on the receipt, saved state, and notification content. Identify when checking the send count is still warranted.

**Exercise 3 — Swap a double.** Add another `ReceiptSender` using a lambda that records into a `List<String>`. Verify the service still meets its contract without editing `OrderService`.

**Exercise 4 — Contract test.** Define shared behavior for `OrderStore`: saving an order lets you find it; save failures report an error; duplicate keys follow the published contract. Indicate which parts require a real database test.

**Exercise 5 — Failure after save.** In `OrderService`, make `ReceiptSender.send` throw an exception after `OrderStore.save` succeeds. Determine the actual resulting state and design options such as retries, an outbox, or changing confirmation timing. Write a test capturing the **chosen contract** without assuming every operation rolls back simply because an exception was thrown.

## 14. Self-Check

**Question 1.** Does DI guarantee good tests? **No.** DI lets you substitute dependencies and control context; choosing assertions still decides whether tests are resilient and valuable.

**Question 2.** Is checking whether an email was sent always “testing internals we should avoid”? **No.** If sending an email is a contractual side effect, it must be verified at the appropriate boundary.

**Question 3.** Why is forcing `repository.findById()` to run exactly once usually brittle? **Because** read counts can change during optimization without changing use-case behavior, unless call count itself is a performance or cost requirement.

**Question 4.** Can a `HashMap` fake completely replace database integration tests? **No.** It does not simulate real database transactions, concurrency, network errors, or constraints.

**Question 5.** When saving an order fails, what should be verified? **Verify the reported error**, that persisted state remains unchanged per contract, and that no success confirmation was sent.

**Question 6.** When should you test object identity or lifecycle order? **When** verifying scope/wiring policies or an ownership contract requiring sharing, isolation, and ordered resource closure.

## Key Takeaways

- **Prioritize testing observable behavior**: return values, persistent state, public errors, and contractual side effects.
- **Avoid over-specification**: do not lock tests to helper call counts, internal ordering, or concrete implementation classes when those can change without altering behavior.
- **Interactions are not always internal details**: sending emails, recording audits, charging payments, or avoiding side effects on failure can be core business requirements to test.
- **Constructor injection** lets plain Java tests supply fakes/stubs/recorders; test doubles must be faithful to port contracts, paired with contract/integration tests for real adapters.
- **Separate logic tests from composition root, scope, and lifecycle tests.** A good test suite withstands valid refactoring yet still fails whenever the system breaks commitments to users or external systems.
