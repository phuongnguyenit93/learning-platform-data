# Writing your own test doubles or using Mockito as needed

In Test-Driven Development (TDD), testing a unit of code often requires isolating dependencies such as databases, payment services, email systems, or clocks. These dependencies may be slow, hard to initialize, unstable, or outside the scope of the behavior under test. A **test double** is a substitute object introduced into a test to control or observe such a dependency.

In Java, there are two common approaches: writing your own test doubles using small classes, or using Mockito to create and configure mocks, stubs, and spies. Neither approach is always better. Choose based on what the test needs to prove: outcomes and state, simulated responses, or an interaction belonging to the contract.

This lesson distinguishes the types of test doubles, demonstrates writing simple stubs/fakes yourself, using Mockito with JUnit Jupiter, and shows when to pick each approach to keep tests clear, fast, and maintainable.

## 1. What problem do test doubles solve?

Suppose an ordering service needs to check inventory and send a payment request. If every unit test calls the real database and payment gateway, tests can:

- Be slow due to opening connections or waiting on the network.
- Depend on shared accounts, data, or environments.
- Send real transactions or create unintended external side effects.
- Fail due to temporary third-party service unavailability.
- Struggle to reproduce rare scenarios like timeouts, declines, or authentication errors.

Test doubles allow controlling those dependencies. A stub can always return “sufficient stock”; a fake repository can store data in memory; a mock can verify the payment gateway was called with the right amount.

The goal is isolating the question under test. If a test needs to verify OrderService's business rules, it does not necessarily need to test connectivity to the database or payment provider at the same time. Those integrations should be verified at another appropriate layer.

Not every dependency needs replacing. If an object is small, pure Java, fast, and deterministic, using the real implementation usually makes tests simpler. Replace only dependencies that make tests slow, unstable, hard to control, or out of scope.

## 2. Distinguishing types of test doubles

Common terms come from test double classification in testing practice. A concrete object may exhibit multiple traits, but understanding the primary purpose helps pick the right tool.

| Type | Purpose | Example |
|---|---|---|
| Dummy | Passed in to satisfy a signature but unused by test | An empty logger when logging is unrelated to behavior |
| Stub | Returns predefined data or results | Inventory always returning sufficient quantity |
| Fake | Has a simple but working implementation | A repository storing data in a Map instead of a database |
| Spy | Records or wraps calls to observe interactions | A counter recording notification send counts |
| Mock | Configured with expectations and verifies interactions | Verifying the payment gateway received the exact amount |

**Stubs focus on answers.** The test predefines how the dependency will respond, then verifies the outcome of the object under test.

**Fakes focus on working substitute behavior.** A fake implements a slice of rules or storage sufficient within test scope. It usually holds internal state and can be inspected through data after operations.

**Mocks focus on interactions to verify.** The test confirms a call occurred with appropriate arguments or counts. Only verify interactions when they are part of a contract needing protection.

**Spies focus on observing calls.** A spy can wrap a real object or record operations. Spies easily couple tests to implementation details if overused.

In practice, Mockito can create mocks and spies while configuring stub-style behavior. A library's API name does not replace testing intent: a Mockito mock used to return predefined data may be playing the stub role in that test.

## 3. Choosing hand-written doubles or Mockito?

Hand-writing test doubles fits when substitute behavior is small, easy to understand, and reusable. Mockito fits when you need to create mocks quickly, configure many responses, or verify interactions.

| Criterion | Hand-written stub/fake | Mockito |
|---|---|---|
| Low complexity | Great fit; substitute class is often just a few lines | Usable, though sometimes adds unnecessary syntax |
| In-memory state | Fake expresses simple data and rules clearly | Can be mocked, but usually harder to read than a stateful fake |
| Fixed answers | Hand-written stub is easy to understand | when(...).thenReturn(...) is concise |
| Interaction verification | Can use recording fake or hand-written spy | verify(...) is convenient |
| Multiple response branches | Can create multiple classes or configurations | Easy to configure per arguments and scenarios |
| Reuse across many tests | Fakes/stubs have clear business names and logic | Can use mock-setup helpers, though overly generic helpers should be avoided |
| Coupling to call details | Easy to control through the fake's API | Easy to accidentally verify too many details |

Prefer the simplest approach a test reader can understand immediately. A ten-line fake repository can be clearer than a long chain of when and verify calls. Conversely, if verifying a specific interaction with multiple arguments, Mockito often cuts significant boilerplate.

## 4. Running example: ordering service depending on inventory and payment

Suppose an ordering service needs to:

1. Ask inventory to reserve the product quantity.
2. If inventory rejects, the order result is REJECTED and no payment is sent.
3. If inventory accepts, the service sends a payment request and returns ACCEPTED.

This is a small example to illustrate test doubles. A real ordering workflow also needs to handle transactions, payment failures after reservation, rollbacks, or releasing holds. Those rules need their own contracts and tests.

Dependency ports:

~~~java
package com.example;

interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

interface PaymentGateway {
    void charge(String customerId, long amount);
}

enum PlacementResult {
    ACCEPTED,
    REJECTED
}

record OrderRequest(
    String sku,
    int quantity,
    String customerId,
    long amount
) {}
~~~

Service under test:

~~~java
package com.example;

public final class OrderService {

    private final InventoryPort inventory;
    private final PaymentGateway paymentGateway;

    public OrderService(
        InventoryPort inventory,
        PaymentGateway paymentGateway
    ) {
        this.inventory = inventory;
        this.paymentGateway = paymentGateway;
    }

    public PlacementResult place(OrderRequest request) {
        boolean reserved = inventory.reserve(
            request.sku(),
            request.quantity()
        );

        if (!reserved) {
            return PlacementResult.REJECTED;
        }

        paymentGateway.charge(
            request.customerId(),
            request.amount()
        );

        return PlacementResult.ACCEPTED;
    }
}
~~~

Constructor injection helps tests actively supply real implementations or test doubles for each port. The service does not need to create database connections or initialize payment SDKs itself.

## 5. Hand-writing stubs when only fixed responses are needed

If a test only needs to simulate inventory rejecting or accepting a request, a small stub can be written:

~~~java
final class StubInventory implements InventoryPort {

    private final boolean reservationAccepted;

    StubInventory(boolean reservationAccepted) {
        this.reservationAccepted = reservationAccepted;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        return reservationAccepted;
    }
}
~~~

Tests can use the stub to verify the outcome:

~~~java
@Test
void rejectsOrderWhenInventoryDoesNotAcceptReservation() {
    InventoryPort inventory = new StubInventory(false);
    PaymentGateway paymentGateway = (customerId, amount) -> {};

    OrderService service = new OrderService(inventory, paymentGateway);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertEquals(PlacementResult.REJECTED, result);
}
~~~

The empty lambda here is a dummy implementation for the payment gateway because this test does not need to use payment. To prove payment was not called, you need a recording fake or a mock capable of verifying interactions; an empty lambda does not tell the test whether the call occurred.

Fixed stubs fit well when a test only needs one answer. If results must depend on SKU, quantity, or stored state, consider a fake instead of adding many conditionals to a stub.

## 6. Hand-writing fakes to test meaningful state

A fake can simulate part of real behavior using in-memory data structures. For example, a fake inventory holding quantities by SKU:

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {

    private final Map<String, Integer> availableBySku =
        new HashMap<>();

    InMemoryInventory(Map<String, Integer> initialStock) {
        availableBySku.putAll(initialStock);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int available = availableBySku.getOrDefault(sku, 0);

        if (quantity <= 0 || quantity > available) {
            return false;
        }

        availableBySku.put(sku, available - quantity);
        return true;
    }

    int available(String sku) {
        return availableBySku.getOrDefault(sku, 0);
    }
}
~~~

Test verifying state after reserving stock:

~~~java
@Test
void fakeInventoryReducesAvailableQuantityAfterReservation() {
    InMemoryInventory inventory = new InMemoryInventory(
        Map.of("SKU-1", 8)
    );

    boolean accepted = inventory.reserve("SKU-1", 3);

    assertAll(
        () -> assertTrue(accepted),
        () -> assertEquals(5, inventory.available("SKU-1"))
    );
}
~~~

This fake can be reused across many service tests without starting a database. It implements a minimal meaningful rule, so keep it simple and give it its own tests if the fake's logic becomes substantial.

The fake does not prove the real repository implementation works correctly. It only helps test components depending on the InventoryPort contract. Separate integration tests are needed to verify queries, transactions, and data constraints of the real repository.

## 7. Hand-writing recording fakes or spies to observe interactions

To verify the service only sends payment after inventory accepts, a recording fake can be written:

~~~java
import java.util.ArrayList;
import java.util.List;

record PaymentCall(String customerId, long amount) {}

final class RecordingPaymentGateway implements PaymentGateway {

    private final List<PaymentCall> calls = new ArrayList<>();

    @Override
    public void charge(String customerId, long amount) {
        calls.add(new PaymentCall(customerId, amount));
    }

    List<PaymentCall> calls() {
        return List.copyOf(calls);
    }
}
~~~

The happy-path test can inspect the result and calls:

~~~java
@Test
void chargesCustomerAfterInventoryReservationSucceeds() {
    InventoryPort inventory = new StubInventory(true);
    RecordingPaymentGateway payments = new RecordingPaymentGateway();
    OrderService service = new OrderService(inventory, payments);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertAll(
        () -> assertEquals(PlacementResult.ACCEPTED, result),
        () -> assertEquals(
            List.of(new PaymentCall("customer-1", 150_000)),
            payments.calls()
        )
    );
}
~~~

A recording fake turns interactions into readable, inspectable data. It is useful when the team wants pure-Java test doubles without depending on a mocking framework.

To test the declined branch, RecordingPaymentGateway can be paired with StubInventory(false) and verify the call list is empty. Thus the test proves payment did not happen when inventory declined.

## 8. Using Mockito when fast configuration and verification are needed

Mockito helps create test doubles without writing a separate class for each test. With JUnit Jupiter, MockitoExtension manages annotations like Mock and mock initialization.

Add mockito-junit-jupiter to the project's test dependencies. With Maven, the dependency entry looks like:

~~~xml
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
~~~

This example assumes the Mockito version is already managed by the project's parent POM or BOM. If the project does not centrally manage versions, declare a compatible version and keep Mockito artifacts aligned. Do not place test libraries in the application's runtime dependencies.

Example test for the same inventory-rejected branch:

~~~java
package com.example;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderServiceMockitoTest {

    @Mock
    InventoryPort inventory;

    @Mock
    PaymentGateway paymentGateway;

    @InjectMocks
    OrderService service;

    @Test
    void rejectsOrderAndDoesNotChargeWhenInventoryIsInsufficient() {
        when(inventory.reserve("SKU-1", 2)).thenReturn(false);

        PlacementResult result = service.place(
            new OrderRequest("SKU-1", 2, "customer-1", 150_000)
        );

        assertEquals(PlacementResult.REJECTED, result);
        verify(inventory).reserve("SKU-1", 2);
        verifyNoInteractions(paymentGateway);
    }
}
~~~

In this test:

- Mock creates fake dependencies.
- InjectMocks instantiates OrderService and supplies mocks to its constructor or appropriate injection mechanism.
- when(...).thenReturn(false) defines the inventory response.
- verify(...) confirms the contractual call.
- verifyNoInteractions(...) confirms the payment gateway was not used.

For the success branch:

~~~java
@Test
void chargesExpectedAmountWhenInventoryReservationSucceeds() {
    when(inventory.reserve("SKU-1", 2)).thenReturn(true);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertEquals(PlacementResult.ACCEPTED, result);
    verify(paymentGateway).charge("customer-1", 150_000);
}
~~~

Mockito fits when configuring outcomes and verifying interactions keeps tests short and clear. If tests start having many when, verify, matcher, and repetitive setup lines, consider creating a fake or helper with a business name.

## 9. Using ArgumentCaptor when inspecting sent arguments

Sometimes a test needs to inspect part of an object passed across a port, such as verifying a payment request contains the right customer ID, amount, and order ID. ArgumentCaptor allows retrieving arguments from a verified call.

~~~java
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

@Test
void sendsPaymentRequestWithOrderDetails() {
    when(inventory.reserve("SKU-1", 2)).thenReturn(true);

    service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    ArgumentCaptor<String> customerCaptor =
        ArgumentCaptor.forClass(String.class);
    ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

    verify(paymentGateway).charge(
        customerCaptor.capture(),
        amountCaptor.capture()
    );

    assertAll(
        () -> assertEquals("customer-1", customerCaptor.getValue()),
        () -> assertEquals(150_000L, amountCaptor.getValue())
    );
}
~~~

In this example, charge's arguments are part of the contract between the service and the payment gateway, so checking them is meaningful. Do not use captors to verify every parameter of every call if they do not affect the behavior needing protection.

If an API accepts a request object, capturing that object and checking key business properties is usually enough. Keep assertions focused on data the receiver genuinely needs.

## 10. Handling void methods and dependency errors with Mockito

For methods returning void, doThrow(...).when(...) can simulate errors:

~~~java
doThrow(new PaymentUnavailableException())
    .when(paymentGateway)
    .charge("customer-1", 150_000);
~~~

Then invoke the service and verify handling per contract, such as whether the exception propagates or an error result is returned. Tests must verify the behavior of the class under test, not just confirm Mockito can throw an exception.

For methods returning a value, you can use:

~~~java
when(inventory.reserve("SKU-1", 2)).thenReturn(true);
when(inventory.reserve("SKU-2", 5)).thenReturn(false);
~~~

If responses depend on arguments, argument matchers or thenAnswer can be used. However, broad matchers can make tests hard to understand. Prefer specific configurations for the scenario under test.

Do not use lenient() indiscriminately to silence unnecessary stubbing warnings. Unused stubbings usually indicate tests have redundant configuration or overly broad shared setup. Remove unneeded configuration before relaxing checks.

## 11. When should you use a spy?

A spy is typically used when observing a real object or keeping most real behavior while replacing a small part. Mockito can create a spy:

~~~java
List<String> names = spy(new ArrayList<>());

names.add("Lan");

verify(names).add("Lan");
assertEquals(List.of("Lan"), names);
~~~

In this example, the real add method still runs while Mockito records the call. Spies can be helpful when testing legacy code hard to alter or when observing a specific interaction.

However, spies make tests depend more on how the object works internally. When structure changes, tests can fail even while public outcomes remain correct. If the entire dependency needs replacing, a mock or fake is usually clearer.

Note that when stubbing a spy, the expression when(spy.someMethod()).thenReturn(...) may invoke the real method immediately during setup. For methods with side effects or unsafe to call, use doReturn(...).when(spy).someMethod() if truly needed. Limit spies and avoid using them to test private methods.

## 12. Avoiding over-mocking and testing implementation details

A test may use many mocks and verify every internal call. Then, merely changing call order or extracting a method breaks the test even though external behavior has not changed.

For example, if the contract only requires an order to be confirmed when payment succeeds, tests should usually assert order status. It is unnecessary to verify every helper was called once unless call count is a meaningful requirement like not charging twice.

Signs of over-mocking:

- Tests create mocks for pure data objects or simple classes.
- Most assertions are verify(...) rather than business outcomes.
- Tests must stub many methods just to execute one small behavior.
- Internal structural changes make tests red even when APIs and results do not change.
- Mock setup is longer than the action being tested.
- Tests use verifyNoMoreInteractions everywhere even when remaining interactions are non-contractual.

Place mocks at dependency boundaries and check meaningful interactions. For pure logic, use real objects. For simple state, consider fakes. For easily determined results, use stubs. Only verify when the interaction is something callers or external systems rely on.

## 13. Do not let test doubles hide integration bugs

A unit test using a fake repository can prove the service applies rules properly. It does not prove the real repository stores data accurately. A payment gateway mock can verify the service sends the exact amount. It does not prove the payment provider accepts the transaction.

Therefore, stratify testing:

| Layer | Dependency object | What to verify |
|---|---|---|
| Unit test | Stub, fake, mock, or simple real object | Rules and behavior of one component |
| Integration test | Real database, adapter, or broker in controlled environment | Configuration, queries, transactions, and real communication |
| Contract test | Contract between provider and consumer | Schema, response codes, versioning, and compatibility |
| End-to-end test | System close to real usage environment | Business flows across multiple components |

There is no need to replace all test doubles with real environments. Each layer has a different purpose. Fast unit tests give feedback in the Red–Green–Refactor loop; integration tests verify boundaries that fakes cannot prove.

## 14. Organizing test doubles for maintainability

When a test double is shared across many tests, place it in a test support directory or suitable test package. Useful principles:

- Name to reflect role, such as InMemoryInventory, StubExchangeRateProvider, RecordingNotifier.
- Keep fakes small and implement only the contract slice tests need.
- Do not add complex business logic to a fake if that logic is not under test.
- Create fresh state for each test to prevent data leakage.
- Do not share mutable mocks across tests.
- Keep Mockito setup helpers close to the tests using them if used only once.
- If repetitive configurations exist, create factories with business names keeping important arguments visible.

If a fake becomes nearly as complex as the real implementation, consider using the real implementation in integration tests or splitting smaller contracts. A fake should not become a second system needing independent maintenance.

## 15. Process for choosing test doubles in TDD

When a test needs to replace a dependency, follow these steps:

1. Identify the behavior of the class under test and which dependencies are out of scope.
2. Check whether the real dependency can be used in the test quickly, stably, and safely.
3. If only a fixed answer is needed, write a stub or use Mockito stubbing.
4. If simple in-memory state and behavior are needed, write a fake.
5. If an interaction belonging to the contract needs verifying, use a recording fake or Mockito verify.
6. If an unused object is only needed to satisfy a signature, use a simple dummy.
7. Only use a spy when needing to observe or wrap a real object and no better replacement boundary exists.
8. Keep tests focused on business outcomes and re-run after every change.
9. Add integration/contract tests for real dependencies replaced by unit tests.

~~~mermaid
flowchart TD
    A["Test needs to handle a dependency"] --> B{"Can real implementation be used safely and fast?"}
    B -- "Yes" --> C["Use real object"]
    B -- "No" --> D{"What needs checking?"}
    D -- "Fixed response" --> E["Stub or Mockito stubbing"]
    D -- "Simple state" --> F["Hand-written fake"]
    D -- "Contractual interaction" --> G["Recording fake or Mockito verify"]
    D -- "Unused object" --> H["Dummy"]
    D -- "Observe real object" --> I["Spy, used sparingly"]
    C --> J["Verify behavior and postconditions"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Add integration tests for real boundaries"]
~~~

## 16. Common mistakes

**Mocking every dependency out of habit.** This makes tests verbose and hard to read. Use real implementations for simple objects, fakes for in-memory state, and mocks for interactions needing verification.

**Using mocks to test mocks themselves.** If a mock is configured to return 100 and the test asserts receiving 100, the test only confirms Mockito configuration. Call the production class needing testing and verify its outcome.

**Fakes simulating too much of the system.** A fake repository with complex rules and concurrency handling can become a second implementation. Keep fakes minimal and test real logic with integration tests.

**Verifying every call.** Verifying internal methods makes tests brittle. Only verify interactions that are part of the contract or have external effects needing protection.

**Using spies on classes with many side effects.** Spies still execute most real code, so tests may call networks, write files, or mutate unexpected state. Isolate boundaries before spying.

**Sharing stateful test doubles.** One test mutating a fake can affect the next test. Create a fresh instance per test or reset explicitly if there is a reason to share.

**Skipping integration tests.** Unit tests with mocks do not prove real databases or services work. Add tests at appropriate layers for important boundaries.

**Overly broad or unused stubbings.** Configuring many responses unused by tests makes setup hard to understand. Keep only stubbings serving the behavior under test.

## 17. Checklist for choosing between hand-written and Mockito

Before finishing a test, check:

- [ ] Dependencies are replaced for a clear reason.
- [ ] Real objects are used if fast, stable, and safe.
- [ ] Stubs supply only necessary responses.
- [ ] Fakes have small, deterministic behavior and names expressing purpose.
- [ ] Recording fakes or mocks only verify interactions belonging to the contract.
- [ ] Spies are used only when observing a real object is required.
- [ ] The test calls the production implementation needing verification.
- [ ] Expected results are determined independently of test doubles.
- [ ] Setup contains no redundant stubbings.
- [ ] Stateful test doubles are not unintentionally shared.
- [ ] The test stays focused on business outcomes, not internal details.
- [ ] Real boundaries have appropriate integration or contract tests.

Hand-written test doubles and Mockito are complementary tools. A small fake can make tests easier to read when simulating state; Mockito can make tests more concise when predefining responses or verifying interactions. Start from the question the test must prove, choose the right substitute type, keep setup minimal, and protect real integrations at appropriate test layers. As a result, Red–Green–Refactor loops stay fast while retaining confidence in system behavior.
