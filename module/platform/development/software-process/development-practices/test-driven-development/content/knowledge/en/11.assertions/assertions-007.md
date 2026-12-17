# Designing Failure Messages That Pinpoint Root Causes

In Test-Driven Development (TDD), a test does not only tell you whether behavior is right or wrong. When it fails, it also needs to help developers understand **what went wrong, in what context, and how the actual result differed from expectations**. A good failure message shortens diagnostic time, points directly to the relevant code, and makes the test suite useful documentation during maintenance.

Default assertion messages usually already show expected and actual values. However, for complex business rules, multi-field data, or many edge cases, two raw values may not be enough. You need to design assertions, test names, and contextual information so that when a test turns red, readers can trace the cause without repeatedly re-running or guessing where to place breakpoints.

This lesson explains how to craft clear failure messages with JUnit, choose what information to display, avoid noisy messages, and use test failures to support the Red–Green–Refactor cycle.

## 1. What Should a Good Failure Message Tell You?

When a test fails, readers need to identify four things quickly:

1. **Behavior under test:** which test and which rule no longer holds?
2. **Relevant context:** which input data, state, or condition led to that result?
3. **Expected and actual results:** what value was required, and what value was returned?
4. **Where to investigate:** which assertion or action step detected the discrepancy?

For example, the default message:

~~~text
expected: <0> but was: <30000>
~~~

This message shows that two values differ, yet does not explain why 0 was expected. If the test checks free shipping when an order reaches the threshold, more helpful context is:

~~~text
Shipping fee must be 0 when subtotal reaches the free-shipping threshold.
expected: <0> but was: <30000>
~~~

The second message helps readers connect the failure to the business rule. A good test name also supplies context, so do not cram every piece of information into the message if the test name and data already make it clear.

A good message is typically short, specific, actionable, and avoids repeating what the report already displays. The goal is to reduce time to root cause, not write a long paragraph for every assertion.

## 2. Start with a Meaningful Test Name

Before adding custom messages, give the test a name that describes the behavior. Test names usually appear in reports and stack traces, helping locate failures even when assertions use default messages.

An unclear name:

~~~java
@Test
void test3() {
    // ...
}
~~~

A behavior-oriented name:

~~~java
@Test
void shippingIsFreeWhenOrderReachesThreshold() {
    // ...
}
~~~

When the test fails, the second name reveals which rule is being tested. When the report also shows the class name, readers can immediately pinpoint the relevant business area.

You can use `@DisplayName` to present a more readable sentence:

~~~java
@DisplayName("Free shipping when order reaches threshold")
@Test
void shippingIsFreeWhenOrderReachesThreshold() {
    // ...
}
~~~

The test name and display name should complement each other. Do not repeat the entire condition across the method name, display name, and assertion message. Pick one place for the primary context and let the others supply missing details.

## 3. Use Assertions That Surface Expected and Actual Values

JUnit Jupiter provides common assertions such as `assertEquals`, `assertTrue`, `assertFalse`, `assertNull`, `assertNotNull`, `assertThrows`, and `assertIterableEquals`. Choose the assertion that directly expresses the condition to verify.

Example:

~~~java
@Test
void totalEqualsSumOfItemAmounts() {
    Cart cart = new Cart();
    cart.addItem(new BigDecimal("120000"), 2);
    cart.addItem(new BigDecimal("80000"), 1);

    assertEquals(
        new BigDecimal("320000"),
        cart.total(),
        "Total must equal the sum of item amounts"
    );
}
~~~

With `assertEquals`, pass expected first and actual second. On failure, JUnit can display both values. A custom message explains the meaning of the comparison.

Never swap expected and actual. Reversing them can mislead readers in reports about which value is the requirement and which came from the program.

Other examples:

~~~java
assertTrue(
    order.isConfirmed(),
    "Order must be confirmed after payment is accepted"
);

assertFalse(
    stock.reserve(9),
    "Request to reserve more than available quantity must be rejected"
);

assertNotNull(
    order.confirmationCode(),
    "Confirmed order must have a confirmation code"
);
~~~

If the test name already conveys the behavior accurately and expected/actual are self-explanatory, a custom message may not be needed. A short default message is often more helpful than a long message repeating the test name.

## 4. Include Context in Messages When Data Has Multiple Fields

When a test runs against multiple datasets, the message should identify the specific case failing. For example, testing the same shipping fee rule across multiple subtotal tiers.

~~~java
@ParameterizedTest
@CsvSource({
    "499999, 30000",
    "500000, 0",
    "700000, 0"
})
void shippingFeeFollowsOrderThreshold(
    long subtotal,
    long expectedFee
) {
    ShippingPolicy policy = new ShippingPolicy();

    long actualFee = policy.shippingFee(subtotal);

    assertEquals(
        expectedFee,
        actualFee,
        () -> "Incorrect shipping fee for subtotal " + subtotal + " VND"
    );
}
~~~

When a case fails, the message shows which input value caused the failure. With parameterized tests, you can also name each invocation using the `name` attribute of `@ParameterizedTest` so the data appears in the report:

~~~java
@ParameterizedTest(
    name = "subtotal {0} VND, expected shipping fee {1} VND"
)
~~~

You can combine invocation names with assertion messages, yet avoid displaying the exact same information twice if the report is already clear.

## 5. Use Supplier Messages When Conditional Construction Is Needed

JUnit Jupiter lets you pass a `Supplier<String>` to many assertions that support message suppliers. For example:

~~~java
assertEquals(
    expectedFee,
    actualFee,
    () -> "Incorrect shipping fee for order " + orderId
);
~~~

The supplier is evaluated only when the assertion fails, making it suitable when building the message is expensive or requires formatting data. For short literal strings, a direct string message is usually easier to read.

Do not build an elaborate formatting framework for every assertion. Use a supplier only when there is a clear benefit in performance or information retrieval. Message content still needs to stay concise and focused on relevant context.

## 6. Check Multiple Conditions with `assertAll`

One behavior may produce multiple related postconditions. For instance, a successful reservation must return accepted, decrease stock, and record the reservation. With separate standalone assertions, the test stops at the first failure.

JUnit Jupiter provides `assertAll` to execute every assertion in a group and report all failing ones:

~~~java
@Test
void reservationUpdatesStockAndRecordsReservation() {
    Stock stock = new Stock(8);

    boolean accepted = stock.reserve(3);

    assertAll(
        "Successful reservation",
        () -> assertTrue(
            accepted,
            "Reservation request must be accepted"
        ),
        () -> assertEquals(
            5,
            stock.available(),
            "Available quantity must decrease from 8 to 5"
        ),
        () -> assertEquals(
            List.of(3),
            stock.reservations(),
            "System must record reservation of 3 units"
        )
    );
}
~~~

When multiple postconditions belong to a single behavior, `assertAll` reveals every discrepancy in one run. This is especially useful when inspecting object state or outcomes of a multi-step operation.

Do not bundle unrelated assertions into one giant `assertAll`. If conditions belong to independent behaviors, separate the tests so each test has one clear purpose. Furthermore, expressions inside `assertAll` should be independent assertions; if an earlier setup step failed, handle that failure in Arrange/Act rather than expecting `assertAll` to continue.

## 7. Designing Messages for Exceptions

When the contract specifies that invalid input must raise an exception, use `assertThrows` to check the exception type. You can then inspect the message or exception properties if that content is part of the contract.

~~~java
@Test
void rejectsNonPositiveReservationQuantity() {
    Stock stock = new Stock(8);

    IllegalArgumentException exception = assertThrows(
        IllegalArgumentException.class,
        () -> stock.reserve(0),
        "Reservation quantity of 0 must be rejected"
    );

    assertEquals(
        "Reservation quantity must be positive",
        exception.getMessage(),
        "Error message must explain the quantity rule"
    );
}
~~~

Assert the exception message content only when users or callers have reason to rely on it, or when the message is part of an agreed-upon requirement. If the text is merely an implementation detail, checking it too strictly makes tests brittle when wording improves.

If you only need to verify the exception type, skip additional assertions on the message. If you need to verify the exact exception class and forbid subclasses, JUnit Jupiter provides `assertThrowsExactly`. Choose strictness appropriate to the contract.

Assertion messages should distinguish input errors from technical errors. For example, an invalid quantity is a predictable business/input error; a database connection failure is an infrastructure error. Mixing both into the same message makes it hard for operators to decide how to respond.

## 8. Comparing Objects and Data Structures

When checking an object with multiple fields, reporting merely "objects differ" may not be enough. You can use `assertAll` to call out each important field:

~~~java
assertAll(
    "Confirmed order details",
    () -> assertEquals(
        OrderStatus.CONFIRMED,
        actual.status(),
        "Order status must be CONFIRMED"
    ),
    () -> assertEquals(
        2,
        actual.lines().size(),
        "Order must have two line items"
    ),
    () -> assertEquals(
        new BigDecimal("320000"),
        actual.total(),
        "Order total is incorrect"
    )
);
~~~

This approach identifies which field is wrong. If the data class implements `equals` properly per the contract, you can use `assertEquals` on the whole object and add a contextual message.

For collections, determine whether order is part of the contract:

- If order matters, use an order-sensitive assertion like `assertIterableEquals`.
- If order does not matter, compare as sets or normalize the data appropriately.
- If only presence matters, check membership and explain which elements are required.

Do not use order-dependent assertions when business logic does not guarantee order. Conversely, if priority order or processing order is a requirement, the test must check it explicitly.

Example:

~~~java
assertIterableEquals(
    List.of("A", "B", "C"),
    actualCodes,
    "Product codes must preserve priority order"
);
~~~

For `BigDecimal`, standardize scale rules. `equals` compares both value and scale, so `10.0` and `10.00` are not equal under `equals`. If business logic cares only about numeric value, use `compareTo`:

~~~java
assertEquals(
    0,
    actualAmount.compareTo(expectedAmount),
    "Monetary value must equal expected amount"
);
~~~

## 9. Failure Messages Must Avoid Exposing Sensitive Data

Messages can appear in CI logs, test reports, issue trackers, or shared artifacts. Therefore, include only information needed for diagnosis.

Do not include in messages:

- Passwords, tokens, API keys, or secrets.
- Full payment card numbers or authentication credentials.
- Personal data unnecessary for identifying the defect.
- Service response bodies that may contain private information.
- Entire objects when those objects contain sensitive fields.

Instead of printing full user details, use dummy test IDs or sanitized identifiers. If diagnosing sensitive-data handling is needed, use fake test data and controlled logging in appropriate environments.

A good message provides enough context to fix the bug without creating security risks when stored or shared.

## 10. Avoiding Noisy or High-Maintenance Messages

Common mistakes:

**Messages that just say "test failed".** This adds zero information beyond the failure status. State which rule or postcondition was not met.

**Messages repeating the entire test name.** If the test name already states the context, use the message to supply missing details such as a test identifier or boundary condition.

**Messages manually restating expected.** Assertions already print expected/actual; do not stitch both into the message when the report output is already clear. Use the message to explain business meaning.

**Messages describing implementation details.** For instance, "method calculateTotal called wrong helper" is inappropriate if the test checks a public contract. State the required outcome rather than tying messages to internal method names.

**Overly long messages.** Multi-page log dumps bury key details. Display only directly relevant inputs or state.

**Messages depending on volatile values.** Do not assert or print timestamps, random ordering, or environment data unless essential to the behavior. Tests should control clocks, IDs, or data sources whenever possible.

**Messages masking the real cause.** Do not catch errors and throw a generic `AssertionError` when letting JUnit display the specific assertion and original stack trace works better.

## 11. Using Test Failures to Distinguish Behavior Errors from Environment Errors

Not every red run means production code is wrong. Inspect the error type and where it occurred:

| Signal in report | Possible meaning | Investigation path |
|---|---|---|
| Expected and actual differ | Assertion ran; behavior may be wrong | Check inputs, rules, and implementation |
| Test not discovered | Test runner did not find the case | Check class name, annotations, source set, and config |
| `NoClassDefFoundError` or dependency loading error | Environment or classpath is wrong | Check JDK, dependencies, and build tool |
| Test skipped | Test disabled or assumption failed | Inspect skip reason |
| Timeout | Behavior too slow, deadlock, or unresponsive dependency | Check timing, synchronization, and test doubles |
| `NullPointerException` in Arrange | Invalid test data or setup | Check fixtures and preconditions |
| Secondary-state assertion failed | Side effect or postcondition is wrong | Inspect all post-action state |

Test names, assertion messages, and stack traces complement one another. Do not read only the last line of the report; inspect the first failing assertion, aggregated failures in `assertAll`, and the root cause if present.

In Red–Green–Refactor, Red is meaningful when the test executed and failed because the behavior was not yet satisfied. JDK config, dependency, or test discovery errors must be resolved before treating a failure as business Red evidence.

## 12. Complete Example: Diagnosing a Stock Reservation Bug

Suppose a warehouse holds 8 units. When reserving 3 units, the system must accept, reduce available stock to 5, and record the reservation. The test can be written as:

~~~java
@Test
@DisplayName("Successful reservation reduces stock and records quantity")
void reservationUpdatesAvailableStockAndReservationRecord() {
    // Arrange
    Stock stock = new Stock(8);

    // Act
    boolean accepted = stock.reserve(3);

    // Assert
    assertAll(
        "Result of reserving 3 units from stock of 8 units",
        () -> assertTrue(
            accepted,
            "Reservation of 3 units when sufficient stock exists must be accepted"
        ),
        () -> assertEquals(
            5,
            stock.available(),
            "Available stock must be 5 after reserving 3 units"
        ),
        () -> assertEquals(
            List.of(3),
            stock.reservations(),
            "Reservation list must record exact quantity 3"
        )
    );
}
~~~

Suppose the implementation has a bug: `reserve` returns `true` yet forgets to decrement available stock. The report will pinpoint the `available` assertion failing, while `accepted` and `reservations` may still pass. Thanks to `assertAll`, the developer sees multiple postconditions in a single run and isolates the stock-update logic.

If only `boolean accepted` had been checked, the test would pass despite corrupted stock state. If the message had simply said "reservation failed", readers would have to hunt down which outcome was wrong. Specific assertions paired with contextual messages speed up defect detection.

After fixing the implementation, re-run the test. Once all assertions pass, you can proceed with refactoring while keeping postconditions protected.

## 13. Workflow for Designing Failure Messages

When writing a new test, follow this sequence:

1. Write a test name describing the behavior and key conditions.
2. Determine the expected result from agreed requirements or contracts.
3. Invoke the actual behavior and store the result in a variable if it improves Assert readability.
4. Choose an assertion that directly expresses the condition to check.
5. Add a message only when expected/actual and the test name lack sufficient context.
6. For multiple postconditions of the same behavior, consider `assertAll`.
7. For multiple datasets, display inputs in the parameterized test name or message.
8. Verify messages contain no secrets or unnecessary personal data.
9. Run the test and inspect the report to confirm displayed information is helpful.
10. If the test is red, fix the root cause; never loosen assertions or change expected to hide bugs.

~~~mermaid
flowchart TD
    A["Identify behavior to test"] --> B["Name test after behavior"]
    B --> C["Choose expected and assertion"]
    C --> D["Add necessary context"]
    D --> E["Run test"]
    E --> F{"Test passes?"}
    F -- "Yes" --> G["Keep test and continue"]
    F -- "No" --> H["Read name, message, expected/actual, and stack trace"]
    H --> I{"Behavior or environment error?"}
    I -- "Behavior" --> J["Fix implementation or test per contract"]
    I -- "Environment" --> K["Fix configuration and re-run"]
    J --> E
    K --> E
~~~

## 14. Failure Message Review Checklist

Before finalizing a test, verify:

- [ ] Test name describes meaningful behavior and conditions.
- [ ] Assertion chosen matches the type of outcome being verified.
- [ ] Expected is passed before actual in `assertEquals`.
- [ ] Expected is determined independently of the implementation.
- [ ] Messages explain business meaning when extra context is needed.
- [ ] Important input data is identifiable when the test runs multiple datasets.
- [ ] Relevant postconditions are verified thoroughly.
- [ ] `assertAll` groups only conditions belonging to the same behavior.
- [ ] Exceptions are checked for the right type, and exception messages are checked only when necessary.
- [ ] Collection and `BigDecimal` comparisons match the contract.
- [ ] Messages contain no secrets or unnecessary personal data.
- [ ] Messages are concise, avoiding redundant repetition of the test name or expected/actual.
- [ ] When red, reports point directly to the assertion and location to investigate.

A good test suite does more than flip between Red and Green; it also explains why a behavior is not yet met. Combine clear test names, appropriate assertions, readable expected/actual values, and concise contextual messages. When tests fail, that information enables developers to distinguish business defects, implementation bugs, and environment errors rapidly, keeping Red–Green–Refactor backed by reliable feedback.
