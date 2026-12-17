# Testing Exceptions with Error Types and Information That Belong to the Contract

In Test-Driven Development (TDD), tests do not only verify successful outcomes. They also describe how a component responds when inputs are invalid, resources do not exist, or a business rule prevents an operation from continuing. If the contract specifies that an operation must throw an exception, the test needs to verify **the right error type and meaningful public details**.

With JUnit 5, `assertThrows` verifies that an operation throws an exception of the expected type and returns the exception instance itself for further inspection. However, checking an overly broad exception allows unrelated errors to make the test pass; checking too deeply into messages, stack traces, or internal classes makes tests brittle when the implementation changes. You should choose the assertion level based on the contract callers are actually entitled to rely on.

## Learning Objectives

After this lesson, you will be able to:

- Determine when a contract requires throwing an exception versus representing errors as return values.
- Use `assertThrows` and `assertThrowsExactly` in JUnit 5 to assert the appropriate exception type.
- Check error codes, fields, or causes only when they are public information belonging to the contract.
- Avoid assertions that are too broad or depend on unstable messages and implementation details.
- Verify that failed operations do not produce unintended side effects.
- Organize exception tests for input errors, business errors, and dependency errors.

## 1. Exceptions Are Part of the Behavioral Contract

A software contract describes what callers can expect when using a component. Contracts typically state valid inputs, success outcomes, and responses when conditions are not met. If a component specifies that an operation throws `OrderNotFoundException` when an order is missing, that exception type is part of the contract.

Examples of situations that may be represented by exceptions:

| Situation | Response potentially in the contract | What to check |
|---|---|---|
| Quantity less than 1 | `IllegalArgumentException` or custom domain exception | Error type, and possibly the invalid field name if exposed |
| Order does not exist | `OrderNotFoundException` | Error type, error code, and order ID if exposed |
| Order already shipped and cannot be cancelled | `OrderStateConflictException` | State-conflict error per business rule |
| Data store unreachable | Infrastructure exception or mapped error | How the component handles dependency errors per the contract |

Not every error requires an exception. Some APIs or business domains represent failure outcomes with `Result`, `Either`, or a response object carrying a status. Test the representation chosen by the contract; do not force every error scenario into an exception just because JUnit has `assertThrows`.

### Distinguishing Expected Errors from Unexpected Errors

An exception can be a valid component response, such as rejecting a negative quantity. It can also signal a programming bug, such as a `NullPointerException` from uninitialized data. Tests should assert the specified exception rather than accepting any exception as if all errors were valid outcomes.

If the contract requires `InvalidQuantityException`, testing with `RuntimeException.class` is too broad: `NullPointerException`, `IllegalStateException`, or an unrelated error would all let the test pass. Use a specific type to catch accidental shifts to a different error kind.

## 2. Using `assertThrows` in JUnit 5

`assertThrows` takes the expected exception type and an executable action. If the action throws an exception of that type or a subtype, the assertion passes and returns the exception object. If no exception is thrown, or an incompatible exception is thrown, the test fails.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class QuantityValidatorTest {
    @Test
    void rejectsZeroQuantity() {
        QuantityValidator validator = new QuantityValidator();

        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(0));
    }
}
```

The lambda passed to `assertThrows` is the action under test. JUnit evaluates only exceptions thrown during this action. Therefore, prepare objects and data before the assertion, and put only the call under test inside the lambda.

### Avoiding Accidentally Catching Exceptions from Setup

Do not place the entire setup inside the lambda if initialization can also throw the same exception type:

```java
// Unclear which operation threw IllegalArgumentException.
assertThrows(IllegalArgumentException.class, () -> {
    QuantityValidator validator = new QuantityValidator(null);
    validator.validate(0);
});
```

If the constructor throws, the test still passes even though the real goal was to test `validate(0)`. Move setup outside:

```java
QuantityValidator validator = new QuantityValidator();

assertThrows(
        IllegalArgumentException.class,
        () -> validator.validate(0));
```

This rule also makes tests easier to read: readers know precisely which operation must fail.

### Checking the Exact Exception Type

`assertThrows(ExpectedType.class, action)` accepts exceptions that are subtypes of `ExpectedType`. That fits well when the contract allows an exception hierarchy. If the contract requires an exact class and does not allow subtypes, JUnit Jupiter 5.8 and later provides `assertThrowsExactly`:

```java
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;

@Test
void rejectsInvalidQuantityWithTheDeclaredExceptionType() {
    QuantityValidator validator = new QuantityValidator();

    assertThrowsExactly(
            InvalidQuantityException.class,
            () -> validator.validate(-1));
}
```

Use exact-type checking only when exactness of the type is part of the contract. If callers can safely handle any exception belonging to a superclass, `assertThrows` is usually more flexible. Mechanically using exact checks can break tests when the system introduces a valid subtype without changing how callers use the contract.

## 3. Choosing the Specificity Level of the Error Type

Choose the narrowest exception type that accurately expresses the error category callers need to distinguish. Do not check an overly general class merely because it is convenient.

| Assertion | Specificity level | When appropriate |
|---|---|---|
| `assertThrows(RuntimeException.class, action)` | Very broad | Rarely fits a contract; often masks unrelated bugs |
| `assertThrows(IllegalArgumentException.class, action)` | Invalid argument error | When the API uses standard types and callers only need to distinguish input errors |
| `assertThrows(OrderNotFoundException.class, action)` | Specific domain error, allowing subtypes | When the contract exposes a domain error category |
| `assertThrowsExactly(OrderNotFoundException.class, action)` | Exact error class | When the contract requires that exact class, rejecting subtypes |

### Using Domain Exceptions to Distinguish Business Rules

`IllegalArgumentException` may suffice for a small utility function. For business logic, dedicated exceptions such as `OrderNotFoundException`, `OrderAlreadyShippedException`, or `InsufficientBalanceException` often help callers understand why an operation failed and decide how to respond.

You do not need an exception class for every statement. Create a dedicated type when it represents a situation callers may handle differently or when it is part of the public interface. If all cases are handled identically, an agreed-upon common type can work.

## 4. Checking Information That Actually Belongs to the Contract

`assertThrows` returns the exception instance. You can inspect its public attributes if they are meaningful to callers, such as:

- A documented, stable error code.
- The name of the invalid field or parameter.
- The identifier of the missing resource, if policy permits exposing it.
- The preserved root cause when the contract requires exception wrapping.
- The state or conflict kind that callers must distinguish.

For example, a domain exception with a stable error code:

```java
public final class OrderNotFoundException extends RuntimeException {
    private final String code;
    private final String orderId;

    public OrderNotFoundException(String orderId) {
        super("Order was not found");
        this.code = "ORDER_NOT_FOUND";
        this.orderId = orderId;
    }

    public String code() {
        return code;
    }

    public String orderId() {
        return orderId;
    }
}
```

A service uses a repository and throws the exception when no result is found. Assume `Order` is an existing domain type in the application:

```java
import java.util.Objects;
import java.util.Optional;

public interface OrderLookup {
    Optional<Order> findById(String orderId);
}

public class OrderService {
    private final OrderLookup repository;

    public OrderService(OrderLookup repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Order findOrder(String orderId) {
        return repository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

Tests can verify the error type, error code, and exposed order ID:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceTest {
    @Test
    void reportsOrderNotFoundWithStableCodeAndIdentifier() {
        OrderLookup repository = orderId -> Optional.empty();
        OrderService service = new OrderService(repository);

        OrderNotFoundException exception = assertThrows(
                OrderNotFoundException.class,
                () -> service.findOrder("ORD-404"));

        assertEquals("ORDER_NOT_FOUND", exception.code());
        assertEquals("ORD-404", exception.orderId());
    }
}
```

Here `code()` and `orderId()` are treated as public information in the example contract. If the system does not expose the order ID in errors for security reasons, do not assert or return that field. Check only information callers are actually permitted to use.

### Should You Assert the Exception Message?

Messages are typically meant for logs or operators. They may change when wording is edited, translated into another language, or enriched with context. Therefore, do not assert the entire `getMessage()` by default.

Assert the message only when the message itself is part of a promised interface, such as a public library requiring exact wording. For user-facing APIs, it is better to assert stable error codes or response fields; display text can then be localized independently.

If you only need to ensure the message contains a documented code or text fragment, check only that fragment instead of comparing the full string. Even then, a structured property like `code` is usually clearer and more durable than parsing message text.

## 5. Checking Root Cause When Exceptions Are Wrapped

A layer may catch an exception from a library or infrastructure and wrap it in a domain or application exception. For example, a data access adapter might translate `SQLException` into `OrderStorageException`. In such cases, the contract may specify the outer exception type and require preserving the cause for diagnostics.

```java
public class OrderStorageException extends RuntimeException {
    public OrderStorageException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

If preserving the cause is part of the contract, tests can assert it:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.sql.SQLException;

@Test
void wrapsStorageFailureAndPreservesItsCause() {
    OrderStorageException exception = assertThrows(
            OrderStorageException.class,
            () -> repositoryAdapter.load("ORD-7"));

    assertInstanceOf(SQLException.class, exception.getCause());
}
```

This snippet assumes the adapter is configured to encounter a deterministic storage error. In real tests, use a stub or test database to trigger that scenario in a controlled way. Do not assert driver class names, SQL messages, or specific stack traces if they do not belong to the adapter's contract.

### When You Do Not Need to Check `cause`

If callers only need to know that the save operation failed and are not permitted to depend on the underlying library's error type, checking the specific cause ties tests to infrastructure. In that case, assert only the specified application exception. Test cause details in tests for the adapter or error-translation layer if that is its responsibility.

## 6. Asserting the Absence of Unintended Side Effects

A failed operation must sometimes leave state unchanged or avoid calling dependencies. For example, an invalid amount must be rejected before calling the payment gateway; a shipped order must not transition to `CANCELLED` when a cancellation request is rejected.

Exception tests should assert both parts when they belong to the contract:

1. The operation throws the right exception.
2. Related state or side effects do not occur.

Example with a fake gateway tracking call count and `FakeOrderRepository` introduced earlier:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class RecordingPaymentGateway implements PaymentGateway {
    private int calls;

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        calls++;
        return PaymentResult.APPROVED;
    }

    int callCount() {
        return calls;
    }
}

class CheckoutValidationTest {
    @Test
    void rejectsInvalidAmountBeforeCallingPaymentGateway() {
        RecordingPaymentGateway gateway = new RecordingPaymentGateway();
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout("ORD-9", 0));

        assertEquals(0, gateway.callCount());
        assertTrue(repository.paidOrderIds().isEmpty());
    }
}
```

Checking `callCount()` is meaningful because the contract specifies that invalid input must be rejected before sending a payment request. If internal helper call counts have no external impact, do not assert them. Focus on effects observable to users or external systems.

For domain state, you can check values before and after the operation. For example, when cancelling a shipped order is rejected, the status remains `DELIVERED`. That protects the rule that data must not be mutated when an action is invalid.

## 7. Testing Different Error Categories

A feature may have multiple reasons to fail. Choose separate examples for each error type callers need to distinguish.

| Error category | Example | What should be asserted |
|---|---|---|
| Input error | Quantity is 0 or negative | Input error type and invalid field if exposed |
| Not found | Order ID does not exist | Domain exception or not-found response per contract |
| Business conflict | Cancelling a shipped order | Conflict error type or stable error code |
| Insufficient preconditions | Insufficient balance to pay | Domain error and data needed for caller handling |
| Infrastructure error | Data store unreachable | How the error is translated or propagated per contract |
| Authentication/authorization error | Caller lacks permission | Security response; avoid leaking unauthorized data |

Do not lump every scenario into one test using `Exception.class`. When each error has different handling, separate tests help document the contract clearly and make failure reports easy to interpret.

### Input Errors

For small APIs, a standard type like `IllegalArgumentException` may suffice:

```java
assertThrows(
        IllegalArgumentException.class,
        () -> calculator.calculateQuantity(0));
```

If the application needs to return field-level error codes, use a domain exception or structured validation result so callers identify the invalid field without parsing messages.

### Business Errors

Business errors should express the violated rule. For example, `OrderStateConflictException` indicates the operation is invalid in the current state. Tests should assert the type or error code callers use to decide their response. If the contract also specifies providing the current state in the exception, check that property.

### Infrastructure Errors

Do not make unit tests rely on a real server to induce network errors. Use stubs or fakes to simulate timeouts, connection failures, or invalid responses. Then test the adapter separately in an integration environment to verify error translation from real protocols.

## 8. Checked and Unchecked Exceptions

Java has checked exceptions—subclasses of `Exception` other than `RuntimeException`—and unchecked exceptions such as `IllegalArgumentException`. JUnit `assertThrows` works with both.

Example with a file-reading operation that can throw `IOException`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportReaderTest {
    @TempDir
    Path tempDirectory;

    @Test
    void reportsIoFailureWhenFileCannotBeRead() {
        ReportReader reader = new ReportReader();
        Path missingFile = tempDirectory.resolve("missing.csv");

        assertThrows(IOException.class, () -> reader.read(missingFile.toString()));
    }
}
```

The lambda is executed by JUnit via `Executable`, which permits throwing exceptions. Tests should create error conditions reliably—for example, using a non-existent file in a temporary directory or a fake file system if the class supports an abstraction.

Declaring `throws IOException` on an API does not mean every error must be tested in every test. Pick important cases based on the contract and the component's responsibilities. For errors translated into a result or domain exception, test them at the boundary performing the translation.

## 9. Using `assertDoesNotThrow` Appropriately

`assertDoesNotThrow` asserts that an operation does not throw an exception. It can be useful when not throwing is an important part of the contract or when you want to capture the return value from an operation:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void calculatesTotalForValidQuantity() {
    QuantityCalculator calculator = new QuantityCalculator();

    int total = assertDoesNotThrow(() -> calculator.total(3, 1200));

    assertEquals(3600, total);
}
```

Usually, if a test already calls a method and asserts its result, an unexpected exception will fail the test on its own. Thus, there is no need to wrap every call in `assertDoesNotThrow`. Use it when the intent to verify the absence of exceptions should be explicitly expressed or when capturing a result from `ThrowingSupplier`.

Do not write a test containing only `assertDoesNotThrow` when business outcomes matter. Not throwing an exception does not prove the method returns the right data or creates the right state.

## 10. Testing Exceptions at API Boundaries

An internal exception may be translated into an HTTP response or communication message. When testing controllers or APIs, assert the external contract received by clients rather than requiring clients to know internal exception classes.

For instance, the service throws `OrderNotFoundException`, while the API layer maps it to HTTP 404 with error code `ORDER_NOT_FOUND`. Service tests assert the domain exception; API tests assert the status and payload:

| Test layer | Contract to assert |
|---|---|
| Unit test of `OrderService` | `OrderNotFoundException` is thrown when order is missing |
| Controller/API test | HTTP 404 and error code `ORDER_NOT_FOUND` |
| Adapter or middleware test | Exception-to-response mapping rules are applied properly |

If the API promises an `errorCode` field, assert that field. Do not assert the Java exception class name in API tests because clients cannot see that detail. Conversely, service unit tests do not need to assert JSON structure or HTTP status codes.

## 11. Misleading Exception Assertions

### Accepting Any Exception

```java
// Too broad: NullPointerException could also make the test pass.
assertThrows(Exception.class, () -> service.cancelOrder("ORD-1"));
```

Use the specified exception type:

```java
assertThrows(OrderStateConflictException.class,
        () -> service.cancelOrder("ORD-1"));
```

### Checking Unstable Messages

```java
// Brittle if wording is edited or localized.
assertEquals("Order ORD-1 cannot be cancelled because it has shipped",
        exception.getMessage());
```

If the contract has an error code, assert the error code. Compare messages only when exact wording is publicly promised.

### Putting Multiple Actions in One Assertion

```java
// Hard to tell which action threw the exception.
assertThrows(IllegalArgumentException.class, () -> {
    validator.validate(-1);
    service.process(command);
});
```

Separate tests so each assertion checks a single meaningful action. If testing multiple inputs, use separate tests or parameterized tests.

### Checking Implementation Details

Do not assert driver class names, stack traces, line numbers, private method call order, or internal library messages. Those details can change without altering the contract. Assert the domain error type, public error code, return value, and observable side effects.

## 12. Organizing Tests for Multiple Error Cases

When the same rule has multiple invalid inputs, JUnit 5 supports parameterized tests to reduce duplication. However, each case must still have clear meaning and must not blur distinctions between different error types.

Example testing multiple invalid quantities with `@ParameterizedTest` and `@ValueSource`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuantityValidatorParameterizedTest {
    private final QuantityValidator validator = new QuantityValidator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantities(int quantity) {
        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(quantity));
    }
}
```

Parameterized tests fit well when values belong to the same partition and must produce the same kind of response. If `0` is a missing-quantity error while negative numbers are a different error with a different code, split them into groups or supply the expected type/code per case.

## 13. Workflow for Writing Exception Tests in TDD

When analyzing failure behavior, follow these steps:

1. **Read the contract:** determine which conditions cause the operation to fail and whether the system responds with an exception or a result type.
2. **Choose the error type:** identify the specific type callers may rely on; clarify whether subtypes are accepted.
3. **Choose public details:** determine which error codes, invalid fields, identifiers, or causes truly belong to the contract.
4. **Prepare conditions:** construct the input or state triggering the error, using fakes/stubs if dependencies need control.
5. **Write the assertion:** put only the target action inside `assertThrows` and check required public properties.
6. **Check side effects:** if required by the contract, verify state remains unchanged or collaborators are not called.
7. **Run the test:** confirm Red comes from unimplemented behavior, not setup or environment errors.
8. **Implement and verify:** make the test pass, re-run related tests, and keep previous cases passing.

During Refactor, preserve the error type and public details callers depend on. If you want to switch from an exception to a different result type, that is a contract change that must be reviewed and tested as a behavioral change.

## 14. Exception Test Review Checklist

Before considering a test complete, verify:

- [ ] The contract truly requires an exception for the scenario under test.
- [ ] The test asserts a specific enough error type to distinguish it from unrelated errors.
- [ ] `assertThrows` wraps only the action under test.
- [ ] Fixture setup cannot accidentally throw the same expected exception.
- [ ] The test checks the message only when exact wording is part of the contract.
- [ ] Any checked error codes, fields, or causes are public and stable information.
- [ ] The test does not depend on stack traces, driver classes, or private details.
- [ ] External side effects and state are asserted if the contract forbids changes on error.
- [ ] Different error types have separate tests when callers handle them differently.
- [ ] Both the new test and related tests pass after implementation.

Good exception tests describe precisely how a component rejects an operation. Assert the error type callers need to recognize and inspect only genuinely promised properties. This keeps tests meaningful to API consumers, resilient when implementations evolve, and effective across every Red–Green–Refactor cycle.
