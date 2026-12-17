# Reviewing Test Code as Part of Design Review

In Test-Driven Development (TDD), test code is written and changed continuously alongside production code. Therefore, when reviewing a pull request, the team should not only inspect whether the implementation is correct; it must also read the tests to understand the contract being protected, how the design is used, and how safe future changes will be.

A good test is an executable example of how the system should behave. The test name, prepared data, action, and assertions together tell a story: what condition is under consideration, which component is responsible, and what outcome is guaranteed. If a test is hard to read, checks internal details, or needs too many mocks to run, that can be a sign that the production design also has issues.

Reviewing test code is therefore part of design review. Reviewers use tests to evaluate APIs, dependency boundaries, class responsibilities, behavioral stability, and failure diagnosability. At the same time, test review helps catch important missed cases before changes are integrated.

## Learning Objectives

After this lesson, you can:

- Explain why test code needs to be reviewed alongside production code.
- Read tests by their condition, action, and expected outcome structure.
- Evaluate test names, data, fixtures, assertions, and test doubles.
- Identify tests that lock onto implementation details or hide bugs.
- Use tests to spot problems with APIs, responsibilities, and dependency boundaries.
- Give specific, evidence-based review feedback that helps the author improve the design.
- Distinguish issues that must be fixed before merging from improvement suggestions that can wait.
- Build a habit of reviewing tests within the Red–Green–Refactor cycle.

## 1. Why Must Test Code Be Reviewed?

Tests are long-lived source code. They can become the most important documentation of system behavior, especially when business documentation is incomplete. If tests are weak or wrong, the team can gain false confidence about how safe a change is.

Reviewing tests helps answer questions that reviewing the implementation does not always catch:

- Can the test actually fail if the behavior is broken?
- Is the test verifying what the user or caller needs?
- Does the prepared data accurately represent the scenario's condition?
- Do the assertions distinguish right results from wrong results?
- Does the test depend on execution order, real time, network, or shared state?
- Are mocks describing a collaborator's contract or recreating the entire internal structure?
- Is the test clear enough for someone else to diagnose when CI fails?

### Tests Also Reflect Production Design

A test is typically a caller of the API under test. If writing a simple test requires instantiating many unrelated objects, configuring global variables, or mocking deeply across multiple layers, the API may be awkward to use or responsibilities may be poorly divided.

For example:

- A constructor with ten required parameters may indicate a class is doing too much.
- A test needing reflection to mutate private fields may indicate inappropriate public boundaries.
- A test having to mock multiple internal helpers may indicate the test is coupled to implementation structure.
- A test needing to boot the whole system just to check a pure calculation may indicate business logic is mixed with I/O.

Not every large fixture proves bad design. A complex workflow may genuinely require multiple components. Still, test cost and complexity are useful signals to question the design.

## 2. Reading a Test as a Clear Story

A unit test usually has three parts:

1. **Arrange:** create the required data, objects, and conditions.
2. **Act:** invoke the behavior under test.
3. **Assert:** verify the observable outcome or side effect.

The Arrange–Act–Assert (AAA) structure does not require three explicit comments. What matters is that a reader can easily recognize what the test sets up, what action it performs, and what it expects.

Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CartTest {
    @Test
    void calculatesTotalFromAllLines() {
        Cart cart = new Cart();
        cart.add(new CartLine("BOOK-1", 2, 5000));
        cart.add(new CartLine("PEN-2", 3, 1000));

        long total = cart.totalInCents();

        assertEquals(13000, total);
    }
}
```

A reviewer can quickly see the condition consists of two line items, the action is computing the total, and the expected result is 13,000 cents. If the calculation is wrong, the assertion catches it.

### One Test Should Focus on One Behavior

A test can contain multiple assertions if they together describe one outcome. For example, after cancelling an order, you can check both the new status and cancellation reason. However, if a single test creates an account, logs in, changes the password, deletes the account, and checks email, it will be hard to tell which behavior broke when it fails.

Review whether a test has one clear objective or bundles multiple independent scenarios. Splitting tests is not a mechanical rule: multiple related assertions in one scenario are often better than splitting to the point where fixtures are duplicated and overall meaning is lost.

## 3. Test Names Should Describe Behavior and Conditions

Good test names let readers understand the rule right from CI reports. Avoid overly generic names like `test1`, `works`, `shouldPass`, or names that merely repeat the called method.

Some useful naming patterns:

- `returnsEmptyWhenCustomerHasNoOrders`
- `rejectsCancellationWhenOrderIsShipped`
- `appliesMemberDiscountToEligibleSubtotal`
- `doesNotSendReceiptWhenPersistenceFails`

A name does not need to be long if the condition and outcome are clear. The goal is to distinguish behaviors, not write a long prose sentence.

### Reviewing Test Names with Questions

- Does the name state the important condition?
- Does the name state the observable outcome?
- If the test fails on CI, can a reader guess which area to investigate?
- Does the name describe behavior or merely technical details?

For example, `callsRepositorySaveOnce` may be appropriate if the save count is part of the contract. If what matters is that the order was saved in `CANCELLED` status, `savesCancelledOrderAfterSuccessfulCancellation` usually expresses the intent better.

## 4. Assertions Must Be Strong Enough and Focused

Assertions are what make a test distinguish right outcomes from wrong ones. A test can execute many lines of code and still fail to protect behavior if its assertions are too weak.

### Overly Weak Assertions

```java
@Test
void createsOrder() {
    Order order = service.createOrder(command);

    assertNotNull(order);
}
```

The test only checks that an object was returned. It does not check the order ID, line items, total amount, or status. An implementation returning an empty order could still turn this test green.

### Business-Meaningful Assertions

```java
@Test
void createsPendingOrderWithRequestedLines() {
    Order order = service.createOrder(command);

    assertEquals(OrderStatus.PENDING, order.status());
    assertEquals(command.lines(), order.lines());
    assertEquals(13000, order.totalInCents());
}
```

These assertions check outcomes the caller cares about. Reviewers should check that expected values are derived independently from requirements, rather than copying the same expression or same bug from the implementation.

### Avoid Tautological Assertions

Tautological assertions are always true or compare a value with itself:

```java
assertEquals(order.totalInCents(), order.totalInCents());
```

That provides no evidence. Similarly, a test should not compute the expected value by calling the same method under test. Expected values should come from example data or an independent rule.

### Checking Errors by Contract

If an operation must throw an exception, verify the exact error type and necessary public details:

```java
OrderCannotBeCancelledException exception = assertThrows(
        OrderCannotBeCancelledException.class,
        () -> service.cancel(shippedOrder.id()));

assertEquals(shippedOrder.id(), exception.orderId());
```

Do not use `Exception.class` just to make the test pass. Nor should you compare the entire message string if wording is not part of the public API.

### Checking Side Effects When Needed

If a failed operation must not send an email or charge payment, the test should confirm that effect did not happen. But there is no need to verify every internal call. Review whether the assertion protects a meaningful rule or just locks down how the code happens to run.

## 5. Test Data Must Be Clear and Purposeful

Test data is part of the specification. Chosen values should clarify the condition and boundary being tested.

### Choose Data That Distinguishes Branches

Suppose shipping is free for order totals of 1,000,000 cents or more. A test at 1,500,000 is not enough to confirm the boundary. Include examples just below and right at the threshold:

```java
@Test
void chargesShippingBelowFreeShippingThreshold() {
    assertEquals(25000, policy.shippingFee(999999));
}

@Test
void waivesShippingAtFreeShippingThreshold() {
    assertEquals(0, policy.shippingFee(1000000));
}
```

Reviewers should ask whether the data actually distinguishes both branches, covers critical boundaries, and reflects the right units.

### Avoid Cryptic Magic Numbers

Values like `999999`, `25000`, or `3` may be clear in one small test, but if multiple tests share the same rule, named constants reduce confusion:

```java
private static final long FREE_SHIPPING_THRESHOLD = 1_000_000;
private static final long STANDARD_SHIPPING_FEE = 25_000;
```

You do not need constants for every number. Use names when they explain business meaning or avoid repeating critical data.

### Fixtures Must Be Easy to Understand

A fixture is the data and objects used to prepare a test. A factory like `anEligibleMember()` can make a test clearer than `customer("A", true, 0, null, "VN")`, as long as the factory does not hide critical conditions.

When reviewing factories, check:

- Are default values reasonable?
- Is any field silently set to a value that alters the outcome?
- Can the properties needed for the scenario under test be overridden?
- Does the factory create an invalid state impossible in production?
- Does the test depend on factory call order or shared state?

## 6. Fixtures and Setup Should Not Obscure Intent

`@BeforeEach` can reduce duplication, but an oversized setup forces readers to open multiple helpers to understand a test.

Example of shared setup:

```java
class CheckoutServiceTest {
    private InMemoryOrderRepository repository;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new CheckoutService(repository);
    }
}
```

This is a short, readable setup. But if `setUp()` creates ten customers, multiple products, several payments, and default states that only a few tests need, the reviewer should suggest moving fixtures closer to the tests using them or creating descriptive factories.

### Independent Tests

Every test should run independently, regardless of order. Signs to watch for:

- A test depends on data created by an earlier test.
- Shared mutable `static` variables exist.
- A test must run in order or only passes when running the whole class.
- One test cleans up state needed by another test.
- Tests share a mock or fake with accumulated interaction history.

Prefer creating fresh state in each test and cleaning up resources explicitly. If sharing a container or database for speed, still isolate data between tests.

## 7. Reviewing the Use of Mocks, Stubs, Fakes, and Spies

Test doubles help control dependencies, but each kind serves a different purpose. Reviewers should verify that test doubles sit at reasonable boundaries and do not couple tests too deeply to the implementation.

| Type | Review Question |
|---|---|
| Stub | Does the return value put the test onto the exact branch to be tested? |
| Fake | Is the fake behavior close enough to the real contract for the result to be meaningful? |
| Mock | Is the verified interaction part of the contract or producing an observable effect? |
| Spy | Do real calls have any side effects? Why is part of the real behavior kept? |

### Mock at Boundaries, Not Every Object

Mocks are often useful for HTTP clients, payment gateways, email gateways, or publishers. Domain objects and pure value objects should generally be instantiated directly.

If a test has many mocks, ask:

- Is the SUT coordinating too many collaborators?
- Is the test verifying call order that is not part of the contract?
- Could a fake or small integration test express the behavior more clearly?
- Does the interface reflect the caller's needs or exist only so a framework can mock it?

### Do Not Arbitrarily Verify Internal Details

Example:

```java
verify(order).calculateTax();
verify(order).calculateDiscount();
verify(order).rebuildSummary();
```

If these are internal helpers and the user only cares about the final total, the test locks down implementation structure. A refactor merging or splitting steps will fail the test even though behavior stays unchanged.

Instead, verify the outcome:

```java
assertEquals(expectedTotal, order.totalInCents());
```

Verify interactions only when the interaction itself is the contract, such as not sending an email before saving the receipt.

## 8. Tests Must Prove They Can Fail

A green test does not automatically prove value. Reviewers should ask: if the implementation broke in a common way, would this test turn red?

For instance, a shipping fee test might miss:

- Using `>` instead of `>=` at the threshold.
- Always returning the standard fee.
- Ignoring remote zones.
- Miscalculating currency units.

A good test chooses inputs capable of catching those bugs. Mutation testing can provide additional signal: a tool intentionally mutates operators or values in production code and checks whether the suite catches them. Mutation testing is a signal of test strength, not a target percentage to chase at all costs.

### Coverage Does Not Replace Assertion Quality

Code coverage shows which lines or branches were executed. It does not prove outcomes were checked. A test can walk through 100% of lines with no assertions, or overly weak ones.

During review, do not only ask "are there tests?" or "how much did coverage increase?". Ask whether the tests catch plausible bugs in the behavior being changed.

## 9. Tests Should Protect Contracts, Not Freeze Implementation

A test can be overly sensitive to implementation choices. When refactoring, that test fails even though public behavior has not changed. This discourages the team from improving design.

### Example of a Brittle Test

```java
@Test
void usesExpectedInternalCallSequence() {
    service.process(command);

    InOrder order = inOrder(validator, calculator, formatter);
    order.verify(validator).validate(command);
    order.verify(calculator).calculate(command);
    order.verify(formatter).format(any());
}
```

If the contract does not require this call order, the test is binding details. A new implementation might fold validation into the command handler or use a different calculator while still producing the right output.

### Testing Observable Behavior

```java
@Test
void returnsFormattedSummaryForValidCommand() {
    String summary = service.process(command);

    assertEquals("Order ORD-12: 130.00", summary);
}
```

If string formatting is part of the API, this assertion is appropriate. If the string is only a presentation detail and format can vary by locale, you can verify structured data at the service layer and dedicate separate tests for the formatter.

Reviewers need to understand contract boundaries before asking to change assertions. Not every interaction check is wrong; charging money before marking an order paid can be a critical rule.

## 10. Evaluating Readability and Diagnosability When Tests Fail

When CI reports a red test, developers need to understand quickly:

- Which test failed?
- What were the input conditions?
- Where do expected and actual results differ?
- Is this a product bug, fixture bug, or environment failure?

### Helpful Assertion Messages

For loops or parameterized data, messages can add context:

```java
assertEquals(
        expected,
        actual,
        () -> "unexpected total for quantity=" + quantity);
```

There is no need to add messages to every simple assertion. Use them when data or scenarios cannot be easily inferred from the test name.

### Avoid Catching and Swallowing Exceptions

Tests should not swallow errors and continue:

```java
try {
    service.process(command);
} catch (RuntimeException ignored) {
    // test continues and might still turn green
}
```

If an exception is the expected result, use `assertThrows` with a specific type. Otherwise, let the test fail naturally or verify results per the contract.

### Avoid Unnecessary Real Environment Dependencies

Unit tests should not rely on public networks, real clocks, developer machine timezones, or shared database state if the goal is testing pure logic. Integration tests can use real infrastructure, but need explicit configuration, isolated data, and useful error messages.

## 11. Reviewing Parameterized and Property-Based Tests

Parameterized tests are useful when multiple data rows test one rule. Reviewers should check that the dataset covers important partitions and boundaries.

```java
@ParameterizedTest
@CsvSource({
        "0, 0",
        "1, 25000",
        "999999, 25000",
        "1000000, 0"
})
void calculatesShippingFeeAtRelevantBoundaries(long total, long expectedFee) {
    assertEquals(expectedFee, policy.shippingFee(total));
}
```

Reviewers should confirm:

- Each data row has a clear purpose.
- Important boundaries are covered.
- Expected values are calculated independently.
- Failures identify the specific case rather than only reporting a vague general error.

With property-based testing, review the property before the generator. A wrong property can generate thousands of cases while still verifying the wrong invariant. Generators must produce data within the valid domain and have strategies for boundaries; seeds/counterexamples should be recorded to reproduce failures.

## 12. Reviewing Integration and Contract Tests

Integration tests carry higher cost and environmental risk than unit tests. Reviewers need to check test scope and how much relies on real dependencies.

Key questions:

- Which components run for real and which are substituted?
- Does the test check the exact boundary that changed?
- Is the database or broker the same kind as production where it matters?
- Is test data isolated and cleaned up?
- Can the tests run in parallel?
- Are timeouts and wait conditions bounded?
- Are environment failures distinguished from product failures?
- Can the tests run in CI without production secrets or manual intervention?

Contract tests should check the requests/responses the consumer actually depends on. Avoid locking irrelevant fields or omitting required ones. Integration tests do not need to verify every provider detail; they need to protect the boundary contract.

## 13. Reading Tests to Evaluate API Design

Tests are a client of the API. If the API is well-designed, tests can usually express behavior with few setup steps and little knowledge of internals.

### Signs of an Awkward API

- Must call multiple setters in a specific order to build a valid object.
- Many temporary invalid states exist that callers could accidentally use.
- A method takes many unrelated parameters.
- Callers must know how to construct concrete collaborators.
- The API returns `null` or meaningless error codes instead of clear result types.
- Tests must access private fields or use reflection to set up conditions.

### Design Questions Prompted by Tests

- Can a valid object be created directly via constructor or factory?
- Can required dependencies be passed explicitly?
- Do method names express business intent?
- Can external dependencies be swapped without changing domain logic?
- Do results carry enough info for callers without inspecting internal state?

Do not change an API solely to shorten one test. Some workflows are genuinely complex. But if many tests repeat the same error-prone setup sequence, a suitable factory or abstraction may be needed.

## 14. Giving Specific and Actionable Review Feedback

A good review comment states location, issue, impact, and suggestion. Avoid vague remarks like "this test isn't good" or "rewrite this cleanly."

### Examples of Useful Comments

**On weak assertions:**

> This test currently only checks that the result is not null. If the service returned an empty order, it would still pass. Can we verify the status, line items, and total amount the caller expects?

**On internal mocks:**

> These verifications lock the call order of three internal helpers. Does the current contract require that order? If only the correct final total is needed, asserting on the final result would allow easier refactoring.

**On boundary data:**

> The test checks a total well above the threshold. The rule uses `>=`, so adding a case right at the threshold will protect the difference between `>` and `>=`.

**On independence:**

> This test reads data created by the previous test. When run alone or in parallel, results could differ. Can we create a dedicated fixture inside this test so it is independent?

### Distinguishing Blockers from Suggestions

Not every comment needs to block merging. You can categorize them:

| Severity | Examples | How to Handle |
|---|---|---|
| Blocker | Test does not check the new behavior; test passes when implementation is wrong; test exposes sensitive data | Must fix before merging |
| Major | Missing high-risk error case; test depends on ordering or unstable environment | Usually needs resolution before merging or an explicit agreed plan |
| Improvement | Unclear test name, fixture could be tidier, assertion message could be more helpful | Can fix in the PR or create a follow-up depending on impact |

Use severity levels aligned with team conventions. The goal of review is improving quality and sharing understanding, not turning every formatting preference into a blocker.

## 15. Reviewing Tests in the Red–Green–Refactor Cycle

TDD brings tests into existence before or alongside production code, so review can examine the behavior discovery process itself.

### Red: The Test Accurately Describes What Needs to Change

Reviewers check whether the new test clearly reflects the requirement, condition, and outcome. If a test is red due to compile or fixture errors, there is not yet evidence of the missing behavior.

### Green: Implementation Is Just Enough for the Test to Pass

Reviewers check whether the implementation satisfies the contract without adding unrequested behavior. Tests must be strong enough to catch common wrong implementations.

### Refactor: Tests Protect Behavior While Allowing Structural Change

Reviewers watch whether tests depend on helpers, internal order, or specific class names. If refactoring breaks tests while observable outcomes stay unchanged, re-examine assertion boundaries.

A good PR can show a small progression: a new test fails first, implementation turns it green, and refactoring keeps all related tests green. Keeping snapshots of every step is unnecessary, though clear commit history can help review complex changes.

## 16. A Review Example: From Brittle Test to Behavioral Test

Suppose an order cancellation service must reject shipped orders. Current test:

The old snippet assumes the class fixture already provides `service`, `validator`, `repository`, and `orderId`.

```java
@Test
void callsValidatorBeforeRepository() {
    service.cancel(orderId);

    InOrder order = inOrder(validator, repository);
    order.verify(validator).validate(orderId);
    order.verify(repository).findById(orderId);
}
```

The test may check call order, but it does not show the cancellation outcome. Nor does it show that `SHIPPED` status must be rejected. The reviewer should ask whether call order is part of the contract and suggest a behavior-focused test.

Example of a behavioral test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {
    @Mock
    OrderRepository repository;

    @Test
    void rejectsCancellationAndKeepsShippedOrderUnchanged() {
        OrderId orderId = new OrderId("ORD-42");
        Order order = new Order(orderId, OrderStatus.SHIPPED);
        when(repository.findById(orderId)).thenReturn(Optional.of(order));
        CancelOrderService service = new CancelOrderService(repository);

        assertThrows(
                OrderCannotBeCancelledException.class,
                () -> service.cancel(orderId));

        assertEquals(OrderStatus.SHIPPED, order.status());
        verify(repository, never()).save(org.mockito.ArgumentMatchers.any());
    }
}
```

The new test protects three things: the domain error is thrown, the order status remains unchanged, and the repository does not save an invalid change. If the order between helpers is not part of the contract, the test does not need to assert them.

The example uses existing domain types in the application; the essential point of the review is that the test expresses the cancellation rule through observable outcomes. If `Order` is immutable or the service returns a result type instead of throwing, the test should follow the project's actual API.

## 17. Test Code Review Checklist

When reviewing a PR that adds or edits tests, you can use the following checklist:

### Behavior and Scope

- [ ] The test describes a clear behavior or scenario.
- [ ] Conditions and expected outcomes align with business requirements.
- [ ] High-risk edge cases and error branches have been considered.
- [ ] Expected values are derived independently of the implementation.

### Readability

- [ ] The test name describes the condition and outcome.
- [ ] Arrange–Act–Assert is easy to recognize.
- [ ] Fixtures do not obscure critical data.
- [ ] Assertions are strong enough and error messages are helpful where needed.
- [ ] The test does not bundle multiple independent behaviors into one hard-to-diagnose scenario.

### Design and Test Doubles

- [ ] The SUT runs for real; collaborators are replaced only when needed.
- [ ] Mocks sit at sensible boundaries and verify contract-level interactions.
- [ ] No arbitrary locking of helpers, getters, or internal order.
- [ ] Spies do not inadvertently trigger I/O or unintended side effects.
- [ ] Test setup does not reveal overly complex APIs or responsibilities.

### Stability

- [ ] Tests are independent and do not rely on execution order.
- [ ] Time, randomness, network, and shared data are controlled.
- [ ] Resources are closed and data is cleaned up.
- [ ] Integration tests have clear timeouts and wait conditions.
- [ ] Failures can be diagnosed from test names and assertion details.

### Protective Value

- [ ] The test can fail if the implementation is plausibly wrong.
- [ ] The test verifies the contract rather than merely inflating coverage.
- [ ] Unrelated structural refactorings do not break the test.
- [ ] New and related tests were executed at the appropriate scope.

## 18. Collaborative Habits for Test Review

To make test review a natural part of work, the team can agree on a few habits:

- Authors describe new behavior and tested cases in the PR.
- Reviewers read tests before or alongside implementation to understand the contract.
- When a test is hard to read, explore together whether fixtures, APIs, or responsibilities can be simplified.
- When opinions differ on expected behavior, check back with requirements or the business owner instead of arguing from the current implementation.
- Prefer specific comments backed by examples and impact.
- Do not demand mocks or assertions out of personal preference if they add no evidence.
- After merging, track flaky tests and fix root causes instead of retrying CI until green.

Test review is also an opportunity to share domain knowledge. A clear test helps new members understand why shipped orders cannot be cancelled, why payments need idempotency, or why a data field must be unique.

## 19. Common Mistakes When Reviewing Tests

- **Reviewing only production code:** missing weak or wrong tests. Read tests as part of the contract.
- **Judging quality by coverage:** overlooking assertions and data. Ask what bugs a test can catch.
- **Demanding mocks for every collaborator:** producing brittle, complex tests. Mock at meaningful boundaries.
- **Forcing one rigid style on every test:** turning preferences into hard rules. Judge readability and actual evidence.
- **Ignoring boundary data:** tests check only common cases. Identify thresholds and state transitions.
- **Accepting overly weak assertions:** tests pass without protecting outcomes. Check values and business effects.
- **Overlooking independence:** tests pass only in order. Run individually and as a suite to catch shared state.
- **Locking internal structure:** refactoring breaks tests needlessly. Check observable contracts.
- **Leaving vague or personal comments:** authors do not know what to fix. State location, risk, and improvement direction.
- **Blocking merges over minor details:** slowing review and losing focus. Separate blockers from later improvements.

Reviewing test code helps the team assess not only whether tests run, but whether they protect the right behavior and reflect an adaptable design. Read test names, data, actions, assertions, and test doubles as a story about the system's contract. When reviewers ask specific questions about evidence and boundaries, tests become living documentation, bug-catching tools, and a vital part of design decisions in every Red–Green–Refactor cycle.
