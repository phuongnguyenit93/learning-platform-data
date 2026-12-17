# Using JUnit Assertions or Libraries Like AssertJ Based on Need

An assertion is a statement verifying whether an actual result satisfies what the test expects. In Test-Driven Development (TDD), assertions are the checkpoints that make the **Red** step meaningful: a test must fail because the behavior is not yet right, then turn green when production code meets the requirement. Clear assertions help readers understand a feature's contract and quickly pinpoint the cause when something breaks.

In Java, JUnit 5 includes many assertions out of the box via `org.junit.jupiter.api.Assertions`. The AssertJ library adds a fluent API, allowing conditions to be chained and expressed more clearly when checking strings, collections, or objects. You can use JUnit for most straightforward tests and add AssertJ when assertion expressions become long or hard to read. What matters is choosing checks that highlight the behavior being protected.

## 1. Where Do Assertions Fit in a Unit Test?

A test typically has three parts (**Arrange–Act–Assert**):

1. **Arrange:** create the data, the object under test, and any fake dependencies needed.
2. **Act:** invoke the public action the test wants to verify.
3. **Assert:** compare the actual outcome with the expected outcome.

For example, an order creation service returns an order ID, status, list of line items, and total amount. The test should assert conditions meaningful to callers of the service, such as the order being created with the expected status and containing the requested items.

```java
Order order = orderService.placeOrder(cart);

assertNotNull(order);
assertEquals(OrderStatus.PAID, order.status());
assertEquals("ORD-42", order.id());
```

In this example, `Order` may be a record with `status()` and `id()` accessors. The test does not need to know how many private methods the service called or what internal steps it used to persist data. Assertions focus on observable outcomes through the public interface.

A good assertion has three traits: it verifies something meaningful, fails when behavior is wrong, and produces a message that helps identify the unsatisfied condition. Avoid bundling unrelated conditions into a single long boolean expression because the failure message usually only reports that the entire expression was false.

## 2. Using Built-In JUnit 5 Assertions

JUnit works well when you need common checks, do not want extra dependencies, and want to keep tests concise. Frequently used methods include:

| Assertion | Purpose | Example |
|---|---|---|
| `assertEquals(expected, actual)` | Compares two values via `equals`. | `assertEquals(3, result.size())` |
| `assertNotEquals(unexpected, actual)` | Verifies a value differs from an unexpected one. | `assertNotEquals(Status.CANCELLED, order.status())` |
| `assertTrue(condition)` / `assertFalse(condition)` | Checks whether a condition is true or false. | `assertTrue(account.isActive())` |
| `assertNull(value)` / `assertNotNull(value)` | Checks for null or non-null values. | `assertNotNull(order)` |
| `assertSame(expected, actual)` / `assertNotSame(...)` | Checks whether two variables reference the same object. | `assertSame(cached, repository.find(id))` |
| `assertArrayEquals(expected, actual)` | Compares array contents. | `assertArrayEquals(new int[]{1, 2}, result)` |
| `assertIterableEquals(expected, actual)` | Compares elements of two iterables in order. | `assertIterableEquals(expectedIds, actualIds)` |
| `assertThrows(Type.class, executable)` | Verifies an action throws an exception of the expected type. | `assertThrows(IllegalArgumentException.class, action)` |
| `assertDoesNotThrow(executable)` | Verifies an action does not throw an exception. | `assertDoesNotThrow(() -> service.refresh())` |

JUnit places the expected value first and the actual value second in `assertEquals(expected, actual)`. Following this order keeps failure messages readable and consistent across tests.

### Comparing Results and Conditions

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AccountServiceTest {

    @Test
    void activatesAccountAfterEmailConfirmation() {
        AccountService service = new AccountService();

        Account account = service.confirmEmail("user@example.com");

        assertNotNull(account);
        assertEquals("user@example.com", account.email());
        assertTrue(account.isActive());
        assertFalse(account.isLocked());
    }
}
```

The assertions above verify independent outcomes: an object is returned, the email is set properly, and the account state is valid. If one condition fails, JUnit pinpoints that exact assertion.

### Grouping Related Checks with `assertAll`

Normally, JUnit stops a test at the first failing assertion. When you want to check multiple independent properties of the same result and get all failures in one run, use `assertAll`:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

assertAll("account after confirmation",
    () -> assertEquals("user@example.com", account.email()),
    () -> assertEquals(AccountStatus.ACTIVE, account.status()),
    () -> assertFalse(account.isLocked())
);
```

Each lambda is executed and JUnit aggregates any failures. Ensure the object is non-null before accessing properties inside `assertAll`; otherwise, a null failure can trigger secondary errors and clutter the report. Only group checks that belong together.

### Verifying Exceptions

When input is invalid, tests should verify the exception type specified by the public contract. `assertThrows` returns the thrown exception instance so you can inspect its message or properties further:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsAnEmptyCart() {
    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> orderService.placeOrder(List.of())
    );

    assertEquals("Cart must contain at least one item", error.getMessage());
}
```

This test verifies both the error type and the committed message. Check the message only when its content is a useful part of the contract; if the message is only for logging or may vary by locale, checking the exception type and a stable error code is usually better.

## 3. When Should You Use AssertJ?

AssertJ is a Java assertion library with a fluent API. Instead of passing a boolean condition or multiple arguments into a single method, you start with the actual value via `assertThat(...)` and chain conditions describing what to verify.

AssertJ is particularly helpful when tests frequently check:

- Whether a string contains, starts with, or matches a pattern.
- Whether a collection contains specific elements, in exact order, or as an exact set.
- Properties of objects or nested data structures.
- Whether exceptions have the right type and message.
- Multiple conditions grouped together to report all failures in one pass.

### Adding AssertJ to a Project

If the project uses Gradle and already has JUnit Jupiter, add AssertJ to the test configuration. The example below assumes the project manages library versions centrally via a version catalog or dependency management mechanism:

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.assertj:assertj-core")
}
```

If the project does not manage versions centrally, declare the team-approved AssertJ version following the project's build conventions. Do not add AssertJ just to replace a single simple `assertEquals`; adopt it when the fluent API makes tests noticeably clearer.

### Rewriting the Same Check with AssertJ

The following example assumes `Order` is a record with accessors `id()`, `status()`, `lines()`, and `total()`, and `OrderLine` has accessor `sku()`:

```java
import static org.assertj.core.api.Assertions.assertThat;

@Test
void createsAnOrderWithExpectedContents() {
    Order order = orderService.placeOrder(cart);

    assertThat(order)
        .isNotNull()
        .extracting(Order::status)
        .isEqualTo(OrderStatus.PAID);

    assertThat(order.id()).isEqualTo("ORD-42");
    assertThat(order.lines())
        .extracting(OrderLine::sku)
        .containsExactly("SKU-01", "SKU-02");
}
```

The expressions read closely to the business description: the order is non-null, its status is `PAID`, its order ID matches, and the SKU list has the exact elements in the exact order. If order does not matter, use `containsExactlyInAnyOrder(...)`. If you only need to confirm certain elements are present, use `contains(...)`.

Commonly used AssertJ methods:

| Method | Meaning |
|---|---|
| `isEqualTo(value)` / `isNotEqualTo(value)` | Compares expected and actual values. |
| `isNull()` / `isNotNull()` | Checks for null or non-null. |
| `isTrue()` / `isFalse()` | Checks boolean values. |
| `startsWith(...)`, `contains(...)`, `endsWith(...)` | Checks string content. |
| `contains(...)`, `containsExactly(...)` | Checks collection elements. |
| `containsExactlyInAnyOrder(...)` | Checks for all elements regardless of order. |
| `doesNotContain(...)`, `isEmpty()` | Verifies an element is absent or a collection is empty. |
| `hasSize(n)` | Checks element count. |
| `extracting(...)` | Extracts properties for further assertions. |
| `as("description")` | Adds context to the failure message. |

### Checking Numbers and `BigDecimal`

For integer types, `isEqualTo` is usually sufficient. For `BigDecimal`, remember that `equals` distinguishes scale: `new BigDecimal("10.0")` does not equal `new BigDecimal("10.00")` under `equals`, even though both represent the same numeric value.

If the business rule only cares about numeric value, AssertJ provides `isEqualByComparingTo`:

```java
import java.math.BigDecimal;

import static org.assertj.core.api.Assertions.assertThat;

BigDecimal total = invoice.total();

assertThat(total).isEqualByComparingTo(new BigDecimal("125000.00"));
```

If scale is part of the data contract, check the exact scale and value using an appropriate comparison. Avoid using scale-ignoring comparisons when the system must preserve a specific number of decimal places.

## 4. Checking Collections and Structured Objects

Collections often need more than an equality check. Choose assertions according to the meaning of ordering and element sets:

```java
List<String> actualSkus = order.lines().stream()
    .map(OrderLine::sku)
    .toList();

assertThat(actualSkus).contains("SKU-01");
assertThat(actualSkus).containsExactly("SKU-01", "SKU-02");
assertThat(actualSkus).containsExactlyInAnyOrder("SKU-02", "SKU-01");
assertThat(actualSkus).doesNotContain("SKU-99");
```

The examples above are alternatives depending on what the test needs to verify; in a concrete test, keep only the fitting assertions. `containsExactly` verifies count, elements, and order. `containsExactlyInAnyOrder` verifies all elements without enforcing order. `contains` requires only that the listed elements appear.

For DTOs or nested objects, you can check specific properties with `extracting`:

```java
assertThat(order)
    .extracting(Order::id, Order::status)
    .containsExactly("ORD-42", OrderStatus.PAID);
```

Or use `usingRecursiveComparison()` when comparing nested property structures:

```java
assertThat(actualAddress)
    .usingRecursiveComparison()
    .isEqualTo(expectedAddress);
```

Recursive comparison is useful for DTOs with many fields, but it can make tests overly sensitive to fields outside the behavior under test. When only a few fields are meaningful, checking those fields directly makes the test's intent clearer.

## 5. Verifying Exceptions with AssertJ

AssertJ provides `assertThatThrownBy` to express error checks fluently:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void rejectsAnEmptyCart() {
    assertThatThrownBy(() -> orderService.placeOrder(List.of()))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessage("Cart must contain at least one item");
}
```

If you want to assert a specific exception type, you can use `assertThatExceptionOfType`:

```java
import static org.assertj.core.api.Assertions.assertThatExceptionOfType;

assertThatExceptionOfType(IllegalArgumentException.class)
    .isThrownBy(() -> orderService.placeOrder(List.of()))
    .withMessage("Cart must contain at least one item");
```

Pick one style per test to keep intent consistent. You do not need to assert the entire stack trace or internal exception details; focus on the error type, error code, or contractually meaningful message.

## 6. Grouping Multiple Assertions with SoftAssertions

By default, one failing assertion prevents the rest of the test from running. When verifying an object with several independent attributes, AssertJ provides `SoftAssertions` to collect failures and report them together:

```java
import static org.assertj.core.api.SoftAssertions.assertSoftly;

@Test
void reportsAllInvalidOrderFields() {
    Order order = orderService.placeOrder(cart);
    assertThat(order).isNotNull();

    assertSoftly(softly -> {
        softly.assertThat(order.id()).isNotBlank();
        softly.assertThat(order.status()).isEqualTo(OrderStatus.PAID);
        softly.assertThat(order.lines()).hasSize(2);
        softly.assertThat(order.total()).isPositive();
    });
}
```

The `assertSoftly` block collects failing assertions and reports them at the end. Just like JUnit's `assertAll`, ensure the object and accessed values are safely prepared before running checks that depend on them. Soft assertions fit independent conditions; if one condition is a prerequisite for the next, assert the prerequisite first with a standard assertion.

## 7. Choosing JUnit or AssertJ?

Both tools can coexist in the same project. There is no rule forcing every test to use a single library; choose the API suited to the check's complexity and keep style consistent within a test group.

| Need | Suitable Choice | Reason |
|---|---|---|
| Comparing simple numbers, strings, or booleans | JUnit | Built-in, concise, and adds no dependencies. |
| Basic exception verification | JUnit `assertThrows` | Returns the exception for further inspection. |
| Checking collections in order or any order | AssertJ | `containsExactly` and `containsExactlyInAnyOrder` express intent clearly. |
| Checking multiple object properties | AssertJ or JUnit `assertAll` | Choose whichever produces clearer failure messages with less repetition. |
| Comparing `BigDecimal` by numeric value | AssertJ | `isEqualByComparingTo` expresses the comparison directly. |
| Avoiding extra test dependencies | JUnit | Common assertions are already available. |

A practical rule is to start with JUnit. When a test involves many collection, object, or exception checks and the code becomes hard to read, consider AssertJ. Do not switch libraries just because a single assertion has different syntax; the benefit should show in the clarity of the whole test.

## 8. Writing Assertions That Keep Tests Resilient

Assertions check published behavior, so avoid patterns that tie tests to implementation details:

- **Prefer meaningful outcomes.** Verify that an order is created with the right status, amount, and items rather than verifying that every internal method was called.
- **Use specific assertions.** `assertNotNull(value)` explains the condition better than `assertTrue(value != null)`; `containsExactly(...)` expresses intent better than comparing a collection's string representation.
- **Do not over-assert.** Verify only properties relevant to the test's behavior. Asserting every field can make harmless structural changes break tests.
- **Keep messages helpful.** Use behavior-describing test names; when needed, add context via AssertJ's `as("description")` or JUnit's message parameter.
- **Pay attention to boundary values.** For threshold rules, verify values immediately below, exactly at, and immediately above the threshold. Assertions must compare results against explicit expected values.
- **Control data and dependencies.** Use stubs or fakes to provide deterministic responses; assertions then focus on the behavior of the component under test.
- **Avoid unchecked absolute-time assertions.** Inject a `Clock` or fix the timestamp in tests so results do not vary with execution time.

With floating-point numbers, avoid exact equality comparisons if calculations can introduce rounding error. JUnit supports assertions with a delta, e.g., `assertEquals(expected, actual, 0.001)`. For monetary values, prefer explicit representation and rounding rules such as `BigDecimal`, then choose a comparison matching the business scale.

## 9. A Workflow for Choosing and Reading Assertions

When writing a new test in a TDD cycle, follow these steps:

1. Write a test name describing the condition and expected outcome.
2. Identify the actual values to check: return value, state, list, exception, or contractual interaction.
3. Use simple JUnit assertions first; pick AssertJ if fluent expressions make the intent clearer.
4. Run the test and read the failure message. Confirm the test is red due to the expected wrong outcome, not a compilation or environment error.
5. Write production code to turn the test green, then refactor and re-run tests.
6. If assertions are hard to write, review the interface and dependency boundaries. The test may be accessing too much internal state or the component may hold too many responsibilities.

Assertions do not make tests good by sheer count. One accurate check tied to the contract with a clear message is worth more than several redundant assertions. Use JUnit for common checks and AssertJ when fluent expressions describe richer data better; both serve TDD's goal of fast feedback and preserving correct behavior as the design evolves.
