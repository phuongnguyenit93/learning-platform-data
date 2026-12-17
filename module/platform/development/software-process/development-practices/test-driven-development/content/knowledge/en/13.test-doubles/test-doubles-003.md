# Using stubs to control dependency responses

In Test-Driven Development (TDD), a component often calls dependencies such as a payment gateway, pricing service, data store, or external API. Results from these dependencies can vary based on network, system state, or external data. If tests call real services, tests can be slow, costly, and fail for reasons outside the component under test.

A **stub** is a test double that returns pre-prepared responses to calls from the component under test. Stubs help proactively create scenarios such as approved payment, declined payment, or temporarily unavailable service. This lets learners write tests for each execution branch following the Red–Green–Refactor cycle, with deterministic data and repeatable responses.

For the **Practicing Test-Driven Development with the Red–Green–Refactor cycle** module, using stubs supports edge case testing and dependency isolation. The key point is that a stub controls indirect inputs of a component: it supplies responses from a collaborator so we can observe how the component reacts. A stub typically does not aim to verify call counts or interaction order; when interaction verification is needed, consider a spy or mock.

## What is a stub?

A stub is a type of test double with preconfigured behavior. When production code calls a method on the stub, the stub returns a predefined value or raises a predefined error. That response does not depend on the network, database, or state of an external system.

For example, an ordering service calls `PaymentGateway.authorize(...)`. In testing, we can pass a stub that always returns `APPROVED` to verify the successful payment path. Another test passes a stub returning `DECLINED` to check how the service handles a bank decline. Both tests use the same production code and vary only the dependency's response.

Stubs are especially useful when controlling:

- Return values: data present, data absent, success, or declined result.
- Boundary states: balance at threshold, quota right at limit, or empty list.
- Dependency errors: timeout, service unavailable, or authentication error from external system.
- Response sequences: first call succeeds, subsequent call fails, if sequential behavior is part of the scenario under test.

Stubs help create the exact conditions needed for a test without waiting for an external system to naturally produce that scenario. Thus, tests run faster and more reliably.

## Distinguishing stubs from other test doubles

Different types of test doubles serve different goals. Naming is sometimes not entirely consistent across teams, but distinguishing by purpose below is very helpful when designing tests:

| Type | Primary role | Example |
| --- | --- | --- |
| Dummy | Fills a required parameter without participating in behavior | An unused object passed into a constructor |
| Stub | Supplies predefined responses | A stub payment gateway always returning `DECLINED` |
| Spy | Records calls for later inspection | Recording requests sent to the payment gateway |
| Mock | Sets expectations and verifies interactions | Verifying `authorize` was called with exact order ID and amount |
| Fake | Provides a simplified working implementation | An in-memory repository supporting save and query |

A stub can simultaneously record calls, in which case it also takes on the spy role. However, keep the primary purpose clear: if the question is “how does the service react when the dependency returns X?”, a stub is the natural choice. If the question is “did the service send the right request through the gateway?”, a spy or mock is more suitable.

## Designing boundaries so dependencies can be substituted

To use a stub, the component under test must receive its dependency across a replaceable boundary. Constructor injection is a common approach: pass the collaborator into the constructor instead of creating a concrete client directly inside a method.

For example, define the payment gateway contract:

```java
enum AuthorizationStatus {
    APPROVED,
    DECLINED
}

record AuthorizationResult(AuthorizationStatus status, String authorizationCode) {}

interface PaymentGateway {
    AuthorizationResult authorize(String orderId, int amountInCents);
}
```

The payment-handling component depends only on `PaymentGateway`:

```java
enum CheckoutStatus {
    PAID,
    PAYMENT_REJECTED,
    PAYMENT_UNAVAILABLE
}

record CheckoutResult(CheckoutStatus status, String authorizationCode) {}

final class PaymentGatewayUnavailableException extends RuntimeException {
    PaymentGatewayUnavailableException(String message) {
        super(message);
    }
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    CheckoutResult checkout(String orderId, int amountInCents) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        try {
            AuthorizationResult authorization =
                    gateway.authorize(orderId, amountInCents);

            if (authorization.status() == AuthorizationStatus.APPROVED) {
                return new CheckoutResult(
                        CheckoutStatus.PAID, authorization.authorizationCode());
            }
            return new CheckoutResult(CheckoutStatus.PAYMENT_REJECTED, null);
        } catch (PaymentGatewayUnavailableException exception) {
            return new CheckoutResult(CheckoutStatus.PAYMENT_UNAVAILABLE, null);
        }
    }
}
```

This example clearly specifies three outcomes that `CheckoutService` can return. A transient gateway error is translated into `PAYMENT_UNAVAILABLE`; a valid decline result is translated into `PAYMENT_REJECTED`. In a real system, retry policies, logging, or user notifications need to be specified separately. Tests should reflect the agreed contract.

## Writing a stub returning predefined responses

The stub below takes a fixed response in its constructor:

```java
final class StubPaymentGateway implements PaymentGateway {
    private final AuthorizationResult configuredResult;

    StubPaymentGateway(AuthorizationResult configuredResult) {
        this.configuredResult = configuredResult;
    }

    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        return configuredResult;
    }
}
```

The stub makes no network calls and does not need to know the order ID or amount. It only supplies the prepared response. This fits when the goal is to verify how `CheckoutService` interprets gateway results.

To simulate a transient error, a separate stub can be created:

```java
final class UnavailablePaymentGatewayStub implements PaymentGateway {
    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        throw new PaymentGatewayUnavailableException("gateway is unavailable");
    }
}
```

The two stubs have clear purposes and avoid complex configuration flags. If many scenarios need controlling, a configurable stub via factory or builder can be used, provided configuration names express the response the test wants to create.

## Testing the happy path with JUnit 5

First, create a stub returning `APPROVED` and verify the checkout result:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class CheckoutServiceApprovedTest {
    @Test
    void marksCheckoutAsPaidWhenGatewayApprovesPayment() {
        var approved = new AuthorizationResult(
                AuthorizationStatus.APPROVED, "AUTH-701");
        PaymentGateway gateway = new StubPaymentGateway(approved);
        var service = new CheckoutService(gateway);

        CheckoutResult result = service.checkout("ORD-42", 25_000);

        assertEquals(CheckoutStatus.PAID, result.status());
        assertEquals("AUTH-701", result.authorizationCode());
    }
}
```

This test needs no connection to a real payment gateway. The response is always identical, so when the test fails, the cause lies in the code under test or the test's assumptions, not in a payment provider outage.

## Testing declined responses and dependency errors

Another stub produces a `DECLINED` response:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CheckoutServiceDeclinedTest {
    @Test
    void rejectsCheckoutWhenGatewayDeclinesPayment() {
        var declined = new AuthorizationResult(
                AuthorizationStatus.DECLINED, null);
        var service = new CheckoutService(new StubPaymentGateway(declined));

        CheckoutResult result = service.checkout("ORD-43", 25_000);

        assertEquals(CheckoutStatus.PAYMENT_REJECTED, result.status());
        assertNull(result.authorizationCode());
    }
}
```

For transient errors, use the exception-throwing stub:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class CheckoutServiceUnavailableTest {
    @Test
    void reportsUnavailableWhenGatewayCannotBeReached() {
        var service = new CheckoutService(new UnavailablePaymentGatewayStub());

        CheckoutResult result = service.checkout("ORD-44", 25_000);

        assertEquals(CheckoutStatus.PAYMENT_UNAVAILABLE, result.status());
        assertNull(result.authorizationCode());
    }
}
```

The tests above show that the same component can be tested with multiple dependency responses. Changing the stub changes the indirect input condition; the test then asserts the outcome the service provides to the rest of the application.

`assertNull` directly expresses that there is no authorization code when payment is declined or the gateway is unavailable.

## Using stubs to test edge cases

Stubs can produce rare or hard-to-reproduce outcomes from real services. For example:

- The gateway returns a declined result despite a valid request.
- A pricing service returns a zero price under a promotion.
- A repository returns `Optional.empty()` when no record is found.
- A rate-limiting service returns zero remaining attempts.
- An external service throws a transient or unrecoverable error.
- An API returns empty data or an optional field with no value.

Choose boundary data according to the contract. If the component must enforce a maximum amount limit, test with responses at the threshold, just below the threshold, and just above the threshold. If it handles a result list, test with an empty list, one element, and multiple elements. Do not create multiple tests that only differ in data without changing logic branches or business meaning.

JUnit 5 `@ParameterizedTest` can verify multiple responses for the same rule. For example, suppose the service maps different declined gateway states into the same rejected checkout status. `@MethodSource` can pass each result:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class CheckoutServiceDeclineCasesTest {
    static Stream<AuthorizationResult> declinedResults() {
        return Stream.of(
                new AuthorizationResult(AuthorizationStatus.DECLINED, null),
                new AuthorizationResult(AuthorizationStatus.DECLINED, "")
        );
    }

    @ParameterizedTest
    @MethodSource("declinedResults")
    void mapsDeclinedResponsesToRejectedCheckout(AuthorizationResult response) {
        var service = new CheckoutService(new StubPaymentGateway(response));

        CheckoutResult result = service.checkout("ORD-45", 25_000);

        assertEquals(CheckoutStatus.PAYMENT_REJECTED, result.status());
    }
}
```

Only put multiple values into a parameterized test when they are truly examples of the same rule. If each result has its own meaning or leads to different behavior, write separate tests so test names clearly express each scenario.

## Controlling multiple calls

Some components call the same dependency multiple times and must handle responses in sequence. For example, a task may retry after a transient error and succeed on the next attempt. A stub returning a sequence of results can be built:

```java
import java.util.ArrayDeque;
import java.util.Queue;

final class SequentialPaymentGatewayStub implements PaymentGateway {
    private final Queue<Object> responses = new ArrayDeque<>();

    SequentialPaymentGatewayStub thenReturn(AuthorizationResult result) {
        responses.add(result);
        return this;
    }

    SequentialPaymentGatewayStub thenThrow(RuntimeException exception) {
        responses.add(exception);
        return this;
    }

    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        Object next = responses.remove();
        if (next instanceof RuntimeException exception) {
            throw exception;
        }
        return (AuthorizationResult) next;
    }
}
```

This example shows how to produce sequential responses, but it should be used intentionally. A sequential stub holds state depending on call count; if the test makes extra calls or order changes, outcomes can be hard to read. For one or two simple responses, separate stubs are usually clearer. If call order is part of the contract to verify, a spy or mock expresses the intent better.

Do not use `ArrayDeque` in this example to handle `null` because the queue does not allow null elements. If a response can be null, represent it with an explicit result type instead of putting null into the sequence.

## Stubs do not verify interactions

A simple stub usually does not care how many times a method was called or with which arguments. It only supplies a response when invoked. That means a test with a stub returning `APPROVED` does not prove the service sent the right `orderId` or exact amount to the gateway.

If outgoing data is part of the contract, a spy recording requests can be used:

```java
import java.util.ArrayList;
import java.util.List;

record PaymentRequest(String orderId, int amountInCents) {}

final class RecordingPaymentGateway implements PaymentGateway {
    private final AuthorizationResult response;
    private final List<PaymentRequest> requests = new ArrayList<>();

    RecordingPaymentGateway(AuthorizationResult response) {
        this.response = response;
    }

    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        requests.add(new PaymentRequest(orderId, amountInCents));
        return response;
    }

    List<PaymentRequest> requests() {
        return List.copyOf(requests);
    }
}
```

This object both returns a fixed response and records requests; it combines the stub and spy roles. The test can inspect sent requests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceRequestTest {
    @Test
    void sendsOrderIdAndAmountToGateway() {
        var response = new AuthorizationResult(AuthorizationStatus.APPROVED, "AUTH-9");
        var gateway = new RecordingPaymentGateway(response);
        var service = new CheckoutService(gateway);

        service.checkout("ORD-99", 12_500);

        assertEquals(List.of(new PaymentRequest("ORD-99", 12_500)), gateway.requests());
    }
}
```

If the team uses Mockito, `when(...).thenReturn(...)` can configure responses and `verify(...)` can verify calls. These two operations serve two distinct purposes: `when/thenReturn` creates a stub; `verify` checks interactions in the mock style. Only verify interactions when meaningful to the contract, avoiding locking tests to unimportant internal calls.

Example configuring a response with Mockito:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CheckoutServiceMockitoStubTest {
    @Test
    void mapsApprovedGatewayResponseToPaidCheckout() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        var approved = new AuthorizationResult(
                AuthorizationStatus.APPROVED, "AUTH-12");
        when(gateway.authorize("ORD-12", 18_000)).thenReturn(approved);
        var service = new CheckoutService(gateway);

        CheckoutResult result = service.checkout("ORD-12", 18_000);

        assertEquals(CheckoutStatus.PAID, result.status());
    }
}
```

In this example, `when(...).thenReturn(...)` is the stub configuration. If you need to check that `authorize` was called with the right parameters, you can add `verify(gateway).authorize("ORD-12", 18_000)`, but only do so when sending the exact order ID and amount is a contract to protect.

## Using stubs in the Red–Green–Refactor cycle

Stubs help TDD create a scenario that a real dependency struggles to provide reliably. A typical workflow:

1. **Red:** write a test describing the expected reaction when a dependency returns a specific result. For example, if the gateway declines payment, checkout must have status `PAYMENT_REJECTED`. Run the test and confirm it fails because the behavior is not yet implemented.
2. **Green:** create a stub returning `DECLINED` and write minimal logic so the service maps the response to the appropriate status. Re-run the test to confirm it passes.
3. **Refactor:** improve names, extract mapping rules, or clarify contracts without changing behavior. Re-run all related tests.
4. **Repeat:** add scenarios where the gateway approves, is unavailable, returns boundary data, or errors per contract.

In TDD, write the behavioral test before designing the stub. A stub is a tool to create test conditions and should not dictate business behavior in place of requirements. If it is unclear what the system should do when a dependency returns an error, clarify the contract before coding the reaction.

## Common mistakes when using stubs

### Overly detailed stubs

A stub with many flags and conditional branches can become a complex mock system. If only three responses are needed, create three clear configurations or named factories instead of one object with confusing boolean flags.

### Stubs not reflecting the real contract

If the real API returns `Optional.empty()` when data is not found but the stub returns `null`, the test can mislead production code into handling the wrong response type. Stubs must obey the contract's signature and semantics.

### Testing only happy-path responses

A stub that always returns success causes tests to miss declines, transient errors, empty data, and limits. Choose responses that change business branches and test them.

### Confusing stubs with call verification

A stub returning a response does not prove the component called it with the right arguments or right number of times. If that matters, use a spy or mock and write specific assertions.

### Sharing stateful stubs across multiple tests

A stub returning response sequences or holding state can be consumed by an earlier test. Create a fresh stub for each test and avoid mutable static fields.

### Using stubs instead of integration testing

Stubs do not verify HTTP protocols, TLS configuration, serialization, SQL, or transactions. Integration tests are needed for important boundaries to verify adapters work with real systems.

## How to keep stubs readable and reliable

- Name stubs after the dependency and scenario, such as `UnavailablePaymentGatewayStub` or `ApprovedPriceServiceStub`.
- Configure responses right where the test is constructed so readers see the scenario preconditions.
- Keep stubs small and simulate only the needed slice of the contract.
- Create a fresh instance per test to prevent state leakage.
- Use explicit return types instead of arbitrary `null` or unnecessary casts.
- Assert the component's business outcomes; only assert interactions if interaction is part of the contract.
- Use integration tests to verify details that stubs do not simulate.

## Practice roadmap

| Stage | Activity | Completion indicator |
| --- | --- | --- |
| 1. Recognize stubs | Distinguish stubs from dummies, spies, mocks, and fakes | Can explain that stubs provide predefined responses |
| 2. Create simple stubs | Write stubs for a repository or payment gateway | Can control results without calling real systems |
| 3. Test business branches | Produce approved, declined, and unavailable responses | Each response leads to clearly verified outcomes |
| 4. Test edge cases | Control empty data, threshold values, and dependency errors | Tests cover key branches per contract |
| 5. Verify interactions | Use spies or mocks when arguments/calls need checking | Clearly separates response control from interaction verification |
| 6. Combine test levels | Add integration tests for real adapters | Does not use stubs to draw conclusions about infrastructure behavior |

Stubs are a simple way to control dependency responses and verify how a component reacts in each scenario. When responses are chosen per contract, stubs are kept small, and each test has its own state, the Red–Green–Refactor loop can provide fast, stable feedback and help the team change code with justified confidence.
