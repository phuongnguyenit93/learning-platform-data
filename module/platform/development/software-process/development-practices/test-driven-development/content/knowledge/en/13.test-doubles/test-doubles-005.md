# Using spies or mocks to test meaningful interactions

In Test-Driven Development (TDD), many behaviors are expressed through the effects a component produces on other systems: sending a payment request, emitting an event, sending an email, writing data, or calling an external service. When the important outcome lies in such an interaction, checking only the return value may not be enough. We need to confirm that the component collaborated with the right object, passed the right data, and performed the side effect under the contract's conditions.

**Mock** and **spy** are two types of test doubles commonly used to observe interactions. A mock lets you define responses and verify expected calls. A spy wraps a real object, allowing the object to keep performing real behavior while recording calls. Both are useful when testing meaningful interactions, but if used to verify every internal call, tests become coupled to the implementation and hard to maintain.

## Learning objectives

After this lesson, you can:

- Distinguish state-based testing from interaction-based testing.
- Recognize which interactions are part of the observable contract.
- Use mocks to set responses and verify calls with Mockito and JUnit 5.
- Use spies to observe a real object and understand the risks of partial mocking.
- Verify arguments, call counts, non-invocation conditions, and call order when order has business meaning.
- Avoid testing helpers, getters, or internal details that make tests brittle when refactoring.
- Combine mocks/spies with fakes, stubs, and integration tests at the right boundaries.

## 1. When is interaction testing needed?

A state-based test verifies the outcome after an action: return value, object state, or readable data. An interaction-based test verifies that a component communicated with a collaborator in the manner required by the contract.

For example, after issuing a receipt, the system must send an email to the buyer's address. If we only verify that `issueReceipt()` returns without throwing an exception, we do not know whether the email was sent. If the email is an effect expected by consumers, verifying the call to the email gateway is meaningful.

| Behavior to verify | Suitable evidence |
|---|---|
| Calculate cart total | Assert returned total amount |
| Order transitions to `PAID` | Read state after operation or check data via appropriate repository |
| Payment gateway receives exact amount | Verify call at the `PaymentGateway` boundary |
| Receipt email is sent to buyer | Verify `EmailGateway` call with right recipient and data |
| Do not send notification when saving receipt fails | Verify email collaborator was not called |
| An internal helper method was called | Usually does not need testing; it is a code organization detail |

Not every call is a behavior that needs verification. Ask: **can the caller or an external system observe and rely on this interaction?** If yes, it may belong to the contract. If the call is merely how the class breaks down its internal work, tests should focus on the final outcome.

### State testing and interaction testing complement each other

The two approaches are not mutually exclusive. A service may need both: verifying that business state changed and verifying that a message was sent to an external system. Choose the most direct evidence for each part of the contract.

For example, if the system stores receipts in a database, a unit test can use a fake repository to confirm the receipt was saved; an adapter or integration test verifies data is actually written properly to the database. If the system sends emails, a unit test can confirm the email gateway received the right content; a separate adapter test verifies connectivity with the email provider.

## 2. Distinguishing mocks, spies, and other test doubles

A test double is a substitute object used in testing to control or observe a collaborator. Common types:

| Type | Primary role | Use when |
|---|---|---|
| Dummy | Passed in to satisfy a signature but unused | A required parameter is unrelated to the test scenario |
| Stub | Returns predefined data | Need to control a dependency's result to enter a branch |
| Fake | Has a simplified but working implementation | Need to store and read data in memory instead of a real database |
| Mock | Records and verifies expected interactions | External calls are part of the contract |
| Spy | Wraps a real object, executes real behavior, and records calls | Need to observe a real object or selectively replace part of its behavior |

In practice, a framework like Mockito can create mocks, stub behavior on mocks, and create spies. The terms describe roles in a test; one object can both be configured to return data and have its calls verified.

### Mock

A mock typically does not execute the collaborator's real logic. The test configures expected outcomes and then verifies how the object under test uses the mock. If unconfigured, a mock may return default values such as `null`, `false`, `0`, or empty collections depending on types and framework settings. Therefore, set necessary responses explicitly.

### Spy

A spy wraps a real instance. Unstubbed calls usually forward to the real object while the framework records interactions so tests can verify them. This means calls through a spy may perform I/O or mutate real state. Only use a spy when you genuinely want to preserve that real behavior.

### Differences in selection

- Use a **stub** when what is needed is supplying a known result.
- Use a **mock** when needing to verify an effect or call belonging to the contract.
- Use a **spy** when needing to observe a real object or selectively replace part of its behavior.
- Use a **fake** when a small in-memory implementation represents realistic, easily controlled behavior.

There is no need to mock value objects, DTOs, or pure domain objects just to test getters. These objects should usually be constructed real so tests reflect how the application uses them.

## 3. Setting up Mockito with JUnit 5

The examples in this lesson use Java, JUnit Jupiter 5, and Mockito. With Gradle, projects usually need the corresponding dependencies for JUnit Jupiter, Mockito, and the Mockito JUnit Jupiter extension. Specific versions should follow the dependency set managed by the project.

Example Gradle configuration:

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
    testImplementation("org.mockito:mockito-junit-jupiter:<mockito-version>")
}

test {
    useJUnitPlatform()
}
```

Replace version placeholders with versions approved by the project or managed via a version catalog/BOM. Do not introduce an arbitrary new version if the project already has dependency conventions.

In tests, use `@ExtendWith(MockitoExtension.class)` so Mockito initializes `@Mock` fields and manages the test session:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptServiceTest {
    @Mock
    private ReceiptRepository repository;

    @Mock
    private EmailGateway emailGateway;
}
```

Mocks can be created directly with `Mockito.mock(...)`, but the extension keeps setup clean and detects unused stubbings under default strictness. Either way, each test needs its own collaborators and state to avoid cross-test interference.

## 4. Example: verifying that a receipt email is sent

Suppose the requirement states: when issuing a receipt, the system must save the receipt first; only after saving succeeds may it send an email to the buyer's address. If saving fails, no email may be sent.

This is a behavior with external side effects. The buyer can receive the email, and the email must reference the right transaction. We will verify the call at the `EmailGateway` boundary.

### Contract and collaborators

```java
record Purchase(String id, String customerEmail, long totalInCents) {}

record Receipt(String purchaseId, String recipient, long totalInCents) {}

interface ReceiptRepository {
    void save(Receipt receipt);
}

interface EmailGateway {
    void sendReceipt(String recipient, String purchaseId, long totalInCents);
}
```

The records represent the immutable data of the example. The repository and email gateway are boundaries collaborating with infrastructure.

### Service under test

```java
import java.util.Objects;

class ReceiptService {
    private final ReceiptRepository repository;
    private final EmailGateway emailGateway;

    ReceiptService(ReceiptRepository repository, EmailGateway emailGateway) {
        this.repository = Objects.requireNonNull(repository);
        this.emailGateway = Objects.requireNonNull(emailGateway);
    }

    void issueFor(Purchase purchase) {
        Receipt receipt = new Receipt(
                purchase.id(),
                purchase.customerEmail(),
                purchase.totalInCents());

        repository.save(receipt);
        emailGateway.sendReceipt(
                receipt.recipient(),
                receipt.purchaseId(),
                receipt.totalInCents());
    }
}
```

The service expresses the ordering in the contract: save the receipt first, send email afterward. It receives collaborators through its constructor so tests can pass mocks without needing a real database or email provider.

### Verifying interactions and arguments

```java
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptServiceTest {
    @Mock
    ReceiptRepository repository;

    @Mock
    EmailGateway emailGateway;

    @Test
    void savesReceiptBeforeSendingItToThePurchaser() {
        ReceiptService service = new ReceiptService(repository, emailGateway);
        Purchase purchase = new Purchase("PUR-42", "buyer@example.test", 12500);
        Receipt expectedReceipt = new Receipt("PUR-42", "buyer@example.test", 12500);

        service.issueFor(purchase);

        InOrder order = inOrder(repository, emailGateway);
        order.verify(repository).save(expectedReceipt);
        order.verify(emailGateway).sendReceipt(
                "buyer@example.test", "PUR-42", 12500);
    }
}
```

The test verifies three key points:

1. The repository receives a receipt with the right purchase ID, recipient, and amount.
2. The email gateway receives the right recipient and transaction data.
3. Saving happens before sending the email, because the contract requires notifying only after the receipt is persisted.

Mockito's `verify(mock).method(...)` defaults to asserting that the matching call occurred exactly once. `InOrder` is used here because ordering is part of the requirement. If call order does not matter externally, verify each interaction individually; do not add `InOrder` to arbitrarily constrain internal order.

### Verifying email is not sent when saving fails

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

class ReceiptStorageException extends RuntimeException {}

@ExtendWith(MockitoExtension.class)
class ReceiptFailureTest {
    @Mock
    ReceiptRepository repository;

    @Mock
    EmailGateway emailGateway;

    @Test
    void doesNotSendEmailWhenReceiptCannotBeSaved() {
        doThrow(new ReceiptStorageException())
                .when(repository).save(any(Receipt.class));

        ReceiptService service = new ReceiptService(repository, emailGateway);
        Purchase purchase = new Purchase("PUR-43", "buyer@example.test", 9800);

        assertThrows(
                ReceiptStorageException.class,
                () -> service.issueFor(purchase));

        verifyNoInteractions(emailGateway);
    }
}
```

Because `save` is a `void` method, Mockito uses the `doThrow(...).when(mock).method(...)` form to configure the error. The test verifies the exception propagates and the email gateway receives no calls. This is a meaningful interaction because sending an email when the receipt could not be saved would report an incorrect status to the buyer.

## 5. Verifying passed arguments

Calling the right method with wrong data can still violate the contract. For instance, sending an email through the right API but with the wrong recipient or amount is a business bug. Arguments can be verified directly when values are known:

```java
verify(emailGateway).sendReceipt("buyer@example.test", "PUR-42", 12500);
```

When you need to inspect an object constructed inside the method, use `ArgumentCaptor` to capture the argument the mock received:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);

service.issueFor(purchase);

verify(repository).save(captor.capture());
assertEquals(expectedReceipt, captor.getValue());
```

`ArgumentCaptor` is useful when the argument is built inside the service or when checking a few specific properties. If expected values are simple and known, passing them directly into `verify` is usually more concise.

Do not use a captor to check every internal field of a DTO if the receiver only relies on part of the data. Assert the properties the collaborator needs to fulfill the contract. If the object is a record or value object with proper equality, comparing the full value can be clearer.

## 6. Verifying call counts and non-invocation conditions

Interaction counts should only be checked when meaningful to behavior. For example, a payment must not be charged twice; a receipt email must only be sent once; an invalid request must not invoke the gateway.

Mockito provides common verification forms:

| Syntax | Meaning |
|---|---|
| `verify(gateway).charge(...)` | Matching call occurs exactly once |
| `verify(gateway, times(2)).charge(...)` | Call occurs exactly twice |
| `verify(gateway, never()).charge(...)` | Call does not happen |
| `verify(gateway, atLeastOnce()).charge(...)` | At least one call |
| `verify(gateway, atMost(2)).charge(...)` | At most two calls |
| `verifyNoInteractions(gateway)` | No interactions at all with the mock |

For example, if the contract specifies input validation must stop before sending a payment request:

```java
verify(paymentGateway, never()).charge(anyString(), anyLong());
```

If the contract specifies sending exactly one request, `verify(paymentGateway).charge(orderId, amount)` already expresses that. There is no need for `times(1)` unless writing it explicitly helps readability.

### Do not overuse `verifyNoMoreInteractions`

`verifyNoMoreInteractions(mock)` forces the test to assert that no other calls occurred on the mock besides verified ones. This can be helpful when the contract truly forbids any additional interaction, but using it in every test makes tests sensitive to harmless implementation changes.

For example, adding a `metrics.recordSuccess()` call might not change business behavior yet break a test that forbids all extra interactions on a shared collaborator. Verify important calls with specific `verify` statements. Only use `verifyNoMoreInteractions` when the absence of any additional interaction is an explicit requirement.

## 7. Verifying call order when order belongs to the contract

Interaction order matters when a step may only occur after the previous step succeeds. For example:

- Save receipt before sending email.
- Verify permissions before accessing sensitive data.
- Check balance before recording a debit transaction.
- Send payment request before marking an order as paid.

`InOrder` allows verifying ordering across mocks:

```java
InOrder order = inOrder(repository, emailGateway);
order.verify(repository).save(expectedReceipt);
order.verify(emailGateway).sendReceipt(recipient, purchaseId, amountInCents);
```

Do not verify order just because the current code calls A then B. Ask whether swapping the order would violate the contract or produce wrong side effects. If both calls are independent and external observers cannot distinguish the order, verifying each call separately is more resilient.

## 8. Using spies to observe real objects

A spy wraps a real instance and records calls while still forwarding unstubbed methods to the real object. A simple example with a collection:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;

List<String> names = spy(new ArrayList<>());

names.add("Lan");

assertEquals("Lan", names.get(0));
verify(names).add("Lan");
```

The `add` and `get` calls execute real `ArrayList` behavior; the spy lets us verify that `add("Lan")` was called. In application tests, spies are sometimes useful to observe a real collaborator whose behavior we still want to retain.

### Stubbing a method on a spy

When you need to replace a specific method while keeping other methods running real, Mockito can use `doReturn(...).when(spy).method(...)`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

import java.util.ArrayList;
import java.util.List;

List<String> names = spy(new ArrayList<>());
doReturn(0).when(names).size();

names.add("Lan");

assertEquals("Lan", names.get(0));
assertEquals(0, names.size());
```

This example only illustrates the technique: `size()` is replaced with a fake result while `add()` and `get()` still run real. Observed state can become inconsistent because part of the behavior was replaced. In business tests, use spies purposefully and avoid creating confusing half-real, half-fake objects.

With a spy, writing `when(spy.method()).thenReturn(value)` may invoke the real method immediately during stub setup. If the real call has side effects or throws an exception, test setup can cause issues. The `doReturn(value).when(spy).method()` form avoids invoking the real method during stubbing.

### When should you use a spy?

A spy can be useful when:

- Needing to observe a real object that already has appropriate behavior.
- Testing legacy code hard to change and needing to selectively replace a dependent method.
- Some methods need to run real while one specific call needs controlling in tests.

Consider refactoring to extract dependencies if spies appear frequently. Having to stub many methods on the class under test itself is often a sign of mixed responsibilities or unclear collaboration boundaries.

## 9. Why not mock the object under test?

The object under test (system under test, SUT) must execute real logic so the test can evaluate behavior. If you mock the SUT itself, the test only confirms mock configuration or calls created by the test itself, failing to check the logic needing protection.

Typically:

- Instantiate the real SUT.
- Mock or fake collaborators at boundaries needing control.
- Supply real inputs or real value objects.
- Assert outcomes and meaningful interactions.

In the `ReceiptService` example above, it is created real; only `ReceiptRepository` and `EmailGateway` are mocked. Thus, the test runs the service's real receipt-creation rules and ordering orchestration.

## 10. Avoiding tests tightly coupled to implementation details

A test overly reliant on interactions can fail when code structure changes even though behavior does not change. Common signs:

- Verifying a private helper was called an exact number of times.
- Verifying every getter call to check how a class reads data.
- Verifying call order of collaborators when order has no external meaning.
- Mocking every object, including value objects and pure domain classes.
- Using `verifyNoMoreInteractions` on every mock.
- Checking that a method was called rather than the outcome the user receives.

For example, if `ReceiptService` delegates receipt creation to `ReceiptFactory`, behavioral tests should not fail just because the new factory is called. What matters is that the repository receives the right receipt and the email is sent properly per the contract.

### Prefer testing external boundaries

Mocks are usually most valuable at communication boundaries: payment gateways, email, message publishers, HTTP clients, or storage systems. Inside a domain model, real objects are usually simple and make tests less dependent on structure.

If a service needs many mocks, review its responsibilities. The service may be orchestrating too much, or the test may be verifying a large workflow at unit scope. Sometimes a small integration test with a fake repository or real adapter expresses behavior more clearly than a test with a dozen mocks.

## 11. Testing collaborator errors

Interactions are not just successful calls. A component's behavior may depend on results or errors returned by a collaborator.

For example, when the payment gateway declines a transaction, the service must keep the order unpaid. A stub can configure the response and a mock can verify no call to mark the order paid occurred:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

// Assume paymentGateway, orderRepository, and service are prepared.
when(paymentGateway.charge(orderId, amountInCents))
        .thenReturn(PaymentResult.DECLINED);

CheckoutResult result = service.checkout(orderId, amountInCents);

assertEquals(CheckoutResult.PAYMENT_DECLINED, result);
verify(orderRepository, never()).markPaid(orderId);
```

The test verifies both the returned result and the absence of an effect contradicting the gateway result. If the contract requires retrying on timeout, state the retry policy clearly and verify the call count and stopping condition. Do not assume all errors are retried.

### Errors when calling collaborators

If a collaborator throws an exception, tests can verify how the SUT propagates the error, translates it, or preserves state. Use `doThrow` for `void` methods, or `when(...).thenThrow(...)` for methods returning a value:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;

// Assume repository, emailGateway, service, and purchase are prepared.
doThrow(new ReceiptStorageException())
        .when(repository).save(any(Receipt.class));

assertThrows(
        ReceiptStorageException.class,
        () -> service.issueFor(purchase));

verifyNoInteractions(emailGateway);
```

Check the specific exception per the contract and verify side effects did not happen if that is the rule. Avoid accepting `Exception.class` just to turn a test green.

## 12. Asynchronous interactions

Some collaborators process requests asynchronously: publishing events, pushing messages to a queue, or starting background tasks. In that case, a method call may only confirm the request was submitted, not that the task completed.

Clearly distinguish the contract:

- If the contract only requires publishing an event, verify the publisher received the right event.
- If the contract requires the task to finish before returning, await or retrieve the result via the asynchronous API and then assert the outcome.
- If the contract specifies retries or deduplication, check submission counts, idempotency keys, or final outcomes per policy.

Do not use `Thread.sleep` with arbitrary durations to wait for tasks. Use `Future`, `CompletionStage`, latches, or conditional wait mechanisms with appropriate timeouts. Tests must terminate deterministically and reproduce the scenario.

Do not inspect every internal callback invocation if consumers only care about one final event. Determine an observation boundary suited to the asynchronous protocol.

## 13. Mocks do not replace integration testing

Mocks verify how the SUT uses a simulated contract. They do not prove the real adapter sends valid HTTP requests, valid SQL statements, or that external providers are working.

| Test type | What is verified | Typical tools or collaborators |
|---|---|---|
| Unit test with mock | Orchestration logic and interactions required by SUT | Mockito mock/stub |
| Unit test with fake | Behavior with a simplified in-memory implementation | Fake repository or fake gateway |
| Adapter test | Data mapping, protocol, and errors at the boundary | HTTP stub server, test database, or fake transport |
| Integration test | Real components working together | Database/container, message broker, or sandbox |
| End-to-end test | User flows across the system | Near-production integration environment |

A reliable test suite combines these scopes according to risk. Mocks help test logic fast and under control; integration tests verify contracts that mocks cannot prove.

## 14. TDD workflow when behavior involves interactions

When a requirement includes an external side effect, follow this sequence:

1. **Identify meaningful effects:** what must the system send, save, emit, or request? What can external observers see?
2. **Clarify data and conditions:** who receives it, what payload, how many times, and under what conditions is the interaction allowed?
3. **Place collaborator boundaries:** use a small interface or contract to represent what the SUT needs.
4. **Write the test first:** create the real SUT and mock collaborators; confirm the test is Red because expected interactions or outcomes are not yet satisfied.
5. **Minimal implementation:** call the collaborator under the right conditions and pass the right data.
6. **Verify non-interaction branches:** when conditions are invalid or an earlier step fails, verify the side effect does not occur.
7. **Refactor:** improve structure without altering contractual interactions.
8. **Test real boundaries:** add adapter or integration tests for communication with providers, databases, or brokers.

During this process, only verify call order and call counts when requirements specify them. Do not turn every current code detail into a test contract.

## 15. Common mistakes

- **Mocking every object:** tests become verbose and coupled to internal structure. Use real objects for value objects and pure domain models.
- **Verifying internal helpers:** small refactors break tests even when behavior is unchanged. Verify collaborators at public boundaries.
- **Not checking arguments:** the method is called but passed the wrong recipient or amount. Verify meaningful data.
- **Checking arbitrary call counts:** adding one auxiliary call breaks tests. Only constrain counts when it is a rule.
- **Enforcing call order:** tests constrain sequences not belonging to the contract. Use `InOrder` when order affects outcomes or side effects.
- **Overusing `verifyNoMoreInteractions`:** tests become brittle when adding logging, metrics, or non-contractual calls. Specifically verify important interactions.
- **Using spies as a substitute for design:** spying many methods of the SUT often signals unclear responsibilities. Extract collaborators and inject them from outside.
- **Forgetting spy side effects:** real calls can write files, make network requests, or mutate data. Understand real behavior before spying.
- **Assuming mocks prove adapters work:** mocks only verify how the SUT calls the contract. Integration tests are needed for real communication.
- **Not testing error branches:** gateway declines or repository fails, yet tests only verify success. Add examples for important outcomes.

## 16. Checklist for testing meaningful interactions

Before finalizing a test that uses mocks or spies, check:

- [ ] The verified interaction is part of the contract or an observable effect.
- [ ] The component under test is a real instance, not a mock.
- [ ] Mocks/spies sit at collaborator boundaries needing control or observation.
- [ ] The test verifies important arguments accurately.
- [ ] Call counts are only constrained when count is a requirement.
- [ ] Order is only verified when it has business or side-effect meaning.
- [ ] Branches where interactions are forbidden are verified when needed.
- [ ] Spies do not accidentally execute unintended I/O or side effects.
- [ ] Tests do not verify helpers, getters, or private details.
- [ ] Real adapters and integrations have tests at appropriate scopes.
- [ ] New tests and related tests still pass after refactoring.

Mocks and spies help observe how a component collaborates with the rest of the system. Use them to check meaningful effects like sending payments, saving data, or emitting notifications; verify arguments and ordering when the contract requires it. When tests focus on observable boundaries rather than every internal call, they both protect behavior and allow the design to continue evolving across Red–Green–Refactor cycles.
