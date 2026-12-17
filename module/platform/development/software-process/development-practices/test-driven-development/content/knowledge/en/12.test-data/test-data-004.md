# Using Business-Meaningful Illustrative Data

Test data is not just numbers or strings passed into a method. A good dataset expresses a scenario that users or the system actually encounter, maintains logical relationships among values, and helps readers understand why the expected result is right. Such data makes tests readable, reviewable, and effective at catching business logic errors.

In Test-Driven Development (TDD), test examples are how behavior is expressed before implementation. If data consists only of arbitrary values like `1`, `2`, `foo`, or `bar`, readers struggle to tell which case the example represents. Using business-meaningful data helps the team connect requirements to tests, spot unclear assumptions, and pick valuable cases during the Red–Green–Refactor cycle.

This lesson belongs to the **Test Data** section of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module. It focuses on crafting illustrative data, keeping data consistent, selecting representative and boundary values, organizing fixtures in JUnit 5, and following safety and maintainability principles.

## What Is Business-Meaningful Test Data?

Business-meaningful test data is data named and chosen based on the concepts, rules, and scenarios of the application domain. Readers can look at the data and understand which customer, order, product, payment, deadline, or state it represents.

For example, testing a shipping policy might use:

```java
long subtotal = 500_000L;
long expectedShippingFee = 0L;
```

These two values are already more meaningful than `a = 500000` and `b = 0`, yet unit and role can still be made clearer:

```java
long eligibleGoodsSubtotalVnd = 500_000L;
long expectedShippingFeeVnd = 0L;
```

When data comprises multiple objects, choose values with sensible relationships. An order has positive item quantities, realistic product prices, and a subtotal matching quantities and unit prices; a payment must relate to the order under test; a deadline must have a clear relationship to the current timestamp in the example.

Good business data does not have to look like production data. It needs to accurately reflect the rules and context under test while being safely constructed, repeatable, and free of real personal information.

## Why Meaningful Data Makes Better Tests

**Easy-to-understand intent.** A name like `eligibleGoodsSubtotalVnd` tells readers the number is used to evaluate the free-shipping threshold. Viewers do not have to trace the code to guess what `value1` or `amount` represents.

**Spotting wrong assumptions.** When data describes a concrete order, the team easily notices inconsistent totals, promo codes, delivery zones, or statuses. An arbitrary dataset can hide these relationships.

**Focusing on business rules.** Examples can clearly state an order reaching the threshold, an excluded product, or an unverified customer. This ensures assertions reflect behavior users care about.

**Supporting communication and code review.** Product owners, developers, and testers can read the same scenario and discuss whether the expected result matches policy.

**Lower maintenance cost.** Clearly named, well-organized data helps maintainers understand why a value was chosen and update it when rules change.

## Choosing Data from a Concrete Business Scenario

Start with the behavior to verify, then describe the context and choose just enough data to express that behavior. For example, a store applies a shipping policy:

- Orders with an eligible goods subtotal under 500,000 VND incur a standard fee of 30,000 VND.
- Orders with an eligible goods subtotal of 500,000 VND or more receive free shipping.
- Products excluded from the promotion do not count toward the threshold subtotal.

This is an illustrative policy for the lesson; real projects must use rules confirmed by business stakeholders. From that policy, the team can build scenarios:

| Scenario | Illustrative data | Expected outcome |
|---|---|---|
| Order below threshold | Two packs of coffee at 180,000 VND and one accessory at 139,999 VND, all eligible | Standard fee of 30,000 VND |
| At threshold | Two packs of coffee at 180,000 VND and one accessory at 140,000 VND, all eligible | Free shipping |
| Above threshold | Two packs of coffee at 180,000 VND and one accessory at 141,000 VND, all eligible | Free shipping |
| Contains excluded item | Eligible goods 360,000 VND and an ineligible gift card 200,000 VND | Standard fee of 30,000 VND if policy excludes gift cards from threshold |

These examples show which products the numbers come from and why the outcome must be what it is. The gift card case also illustrates a distinct rule: the total cart value may exceed the threshold while the eligible subtotal remains below it.

When requirements have not clarified how totals are computed, how excluded items are treated, or when discounts apply, note the questions and confirm before locking in expected results. Concrete data helps raise questions, though it does not replace business decisions.

## Keeping Data Consistent with Sensible Relationships

A meaningful dataset must satisfy relationships across related fields. If an order has two items, the subtotal must match quantities and unit prices; if status is `PAID`, there must be matching payment data; if delivery date precedes order date, there must be a reason or it must be an invalid-data scenario under test.

Examples of relationships to watch:

| Object | Relationship requiring consistency | Example data |
|---|---|---|
| Order | Subtotal matches quantity times unit price | 2 items × 180,000 VND = 360,000 VND |
| Payment | Paid amount relates to total amount due | Order 500,000 VND, paid 500,000 VND |
| Inventory | Available quantity is non-negative and sufficient for valid orders | Stock 8 units, order 3 units |
| Deadlines | Created and expiration timestamps have logical ordering | Created at 09:00, expires at 10:00 same day |
| Account | Status and attributes align with rules | Unverified account cannot perform actions requiring verification |

Not every dataset needs to populate every field of an object. Create only the data required for the behavior under test. Oversized data makes it hard for readers to spot what influences the outcome and couples tests to unrelated attributes.

When intentionally creating inconsistent data to test validation, make it clear that it is an error case. For example, a test confirming the system rejects an order with quantity `0` should have a name clearly indicating invalid data. Do not let accidentally broken data appear in tests meant to verify the happy path.

## Using Meaningful Names Instead of Cryptic Values

Variable, constant, and builder-method names should express the data's role in the scenario. Compare:

```java
long a = 499_999L;
long b = 30_000L;
assertEquals(b, policy.feeFor(a));
```

With:

```java
long eligibleGoodsSubtotalBelowThresholdVnd = 499_999L;
long standardShippingFeeVnd = 30_000L;

assertEquals(
    standardShippingFeeVnd,
    policy.feeFor(eligibleGoodsSubtotalBelowThresholdVnd)
);
```

The second version lets readers immediately understand what the data represents. Include units in names when it prevents confusion, such as `amountVnd`, `durationSeconds`, or `createdAtUtc`. Do not repeat units if the data type or domain object already expresses them clearly.

Names should also express expected roles: `expectedFee`, `actualFee`, `eligibleSubtotal`, `ineligibleGiftCard`. Avoid generic names like `data`, `value`, `obj`, `test1`, or `sample` when they do not help clarify the scenario.

## Creating Data with JUnit 5

JUnit 5 supports multiple ways to organize data. For a small example, declare data inline in the test method. When the same rule needs multiple values, use a parameterized test. When data comprises multiple objects or needs structured assembly, use factory methods, builders, or fixtures.

### Inline Data in Tests

For a simple scenario, place data right next to the action and assertion:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeWhenEligibleGoodsSubtotalIsBelowThreshold() {
        List<CartLine> cart = List.of(
            new CartLine("COFFEE-250G", 2, 180_000L, true),
            new CartLine("FILTER-01", 1, 139_999L, true)
        );

        long actualFee = policy.feeFor(cart);

        assertEquals(30_000L, actualFee);
    }
}
```

In this example, each `CartLine` contains product SKU, quantity, unit price in VND, and free-shipping eligibility status. Two packs of coffee at 180,000 VND each plus an accessory at 139,999 VND yield an eligible subtotal of 499,999 VND. Readers can check the arithmetic and see why the standard fee applies.

The snippet assumes `CartLine` and `ShippingFeePolicy` are example domain types. In a real project, use the project's existing types and factories instead of creating extra classes solely for a simple test.

### Using Parameterized Tests for the Same Rule

When multiple input values test the same rule, `@ParameterizedTest` and `@CsvSource` express examples cleanly:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeThresholdTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest(name = "subtotal={0} VND, fee={1} VND")
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void appliesFreeShippingThreshold(long eligibleSubtotalVnd,
                                      long expectedFeeVnd) {
        long actualFeeVnd = policy.feeForEligibleSubtotal(eligibleSubtotalVnd);

        assertEquals(expectedFeeVnd, actualFeeVnd);
    }
}
```

The values 499,999, 500,000, and 500,001 VND represent immediately below, exactly at, and immediately above the threshold respectively. Parameter names and invocation names help readers understand the units and meaning of each row. If you need to verify relationships across multiple products, discount codes, and eligibility flags, a `@MethodSource` returning objects or `Arguments` can be easier to read than a multi-column CSV table.

### Using Factory Methods or Builders

When an object requires many fields, create a scenario-named factory or builder so readers only have to declare important properties. Illustrative example:

```java
private static Cart aCartWithEligibleSubtotal(long subtotalVnd) {
    return Cart.builder()
        .addEligibleLine("COFFEE-250G", 2, 180_000L)
        .addEligibleLine("FILTER-01", 1, subtotalVnd - 360_000L)
        .build();
}
```

The name `aCartWithEligibleSubtotal` signals the data's purpose. However, the factory is only sensible if it can produce a valid cart for the passed values. If the value is below 360,000 VND, this example will produce a negative unit price; you need to restrict the input domain, split products differently, or use a more general builder. A test data factory must never silently produce an object that violates its contract.

Builders are helpful when an object has many optional attributes or multiple relationships. Keep builders small and use domain language, such as `withVerifiedCustomer`, `addEligibleItem`, or `withPaidStatus`. Avoid giant builders with dozens of methods unrelated to the scenario.

## Choosing Representative and Boundary Values

Meaningful data does not mean picking only nice-looking or common values. The dataset needs to reflect input groups and boundaries that can alter decisions.

For the 500,000 VND free-shipping threshold, typical values include:

| Role | Value | Reason for selection |
|---|---:|---|
| Below threshold | 499,999 VND | Checks the condition immediately below the boundary |
| At threshold | 500,000 VND | Checks whether the rule includes the threshold value |
| Above threshold | 500,001 VND | Checks the free-shipping branch past the threshold |
| Cart with no eligible goods | 0 VND eligible | Checks handling when no value counts toward threshold |

The value `0` should only be used when it is a valid state or a specified error case. If an empty cart is not allowed for fee calculation, test the rejection of an empty cart instead of assuming the system must charge the standard fee.

For date/time data, choose timestamps immediately before, at, and immediately after the deadline. For quantities, consider minimum valid value, zero, negative, and maximum limit. For text, consider empty strings, whitespace, Unicode characters, boundary lengths, and invalid formats. Every value should represent a meaningful condition, not merely increase data volume.

## Keeping Test Data Stable and Repeatable

Tests should produce the same result when rerun under the same conditions. Data depending on current time, random numbers, execution order, or shared state can make results flaky.

Useful practices:

- **Use fixed time:** inject a `Clock` or time source into the component to test precisely at a specific point in time.
- **Control random numbers:** pass a generator with a fixed seed or provide predictable substitute values.
- **Create separate data for each test:** prevent one test from mutating shared objects and making other tests order-dependent.
- **Initialize state explicitly:** each test should create its own required data and clean up resources if any.
- **Avoid environment dependencies:** never use production accounts, services, or data in unit tests.

For example, with time, instead of calling `Instant.now()` directly in the logic under test, inject a `Clock`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T09:00:00Z"),
    ZoneOffset.UTC
);
```

A fixed timestamp makes the scenario easy to understand and reproduce. The variable name `fixedClock` together with the UTC timestamp lets readers know the exact condition of the test.

## Protecting Personal Data and Secrets

Business-meaningful data does not mean copying real data. Avoid putting personal information, customer records, card numbers, credentials, tokens, or secrets from production environments into source code and test suites.

Prefer synthetic data created specifically for testing. If an integration testing activity genuinely needs a dataset from another system, follow an approved process to anonymize or pseudonymize it, strip sensitive fields, and restrict access. Simply replacing names while keeping phone numbers, addresses, identifiers, or linkable attributes can still expose identities.

Basic principles:

- Never write real passwords, API keys, access tokens, or credentials into fixtures.
- Never use real people's emails, phone numbers, or addresses; use test-reserved values per project conventions.
- Never copy an entire production dataset into the repository.
- Store only the fields necessary to reproduce the scenario.
- If transformed data must be used, verify that the data can no longer identify individuals under applicable policies.

Synthetic data can still reflect the necessary business structure and distribution without carrying real customer information.

## Distinguishing Test Data from Test Doubles

Test data and test doubles are often used together but serve different roles:

| Component | Role | Example |
|---|---|---|
| Test data | Inputs and expectations used to verify behavior | 500,000 VND order, expected fee 0 VND |
| Stub | Supplies predetermined answers from a dependency | Lookup service returns a supported delivery zone |
| Fake | Replaces a dependency with a simple working implementation | Repository storing orders in memory |
| Mock | Allows verifying expected interactions | Payment gateway called with the right order ID |

A test can combine synthetic order data with a fake repository. Data describes the business scenario; the fake repository replaces the real database. Do not treat creating sample data as having isolated dependencies, nor treat a fake as input data.

## Organizing Fixtures for Maintainability

A fixture is the data and state prepared for a test. How you organize it depends on complexity and reuse:

- **Local data inside the method:** suited for small tests, keeping inputs and outcomes immediately visible.
- **Named constants:** suited for thresholds, fee levels, or statuses reused with shared meaning.
- **Factories or builders:** suited for domain objects with many fields or relationships.
- **`@MethodSource`:** suited for complex datasets constructed per example or needing individual descriptions.
- **Test data files:** suited when datasets are large, structured, or managed separately, though source and meaning must be documented clearly.

Do not create a giant `TestData` class containing every object for the entire test suite. When a shared fixture changes, many unrelated tests can be affected. Prefer creating data close to where it is used and extract only when genuine duplication exists.

If using JUnit `@BeforeEach`, put only the shared initialization needed by every test in the class. Scenario-specific data should live in the test method itself or a clearly named factory. Avoid sharing mutable objects across tests.

## Common Mistakes

- **Using meaningless values:** `x = 1`, `y = 2` reveals nothing about the scenario. Name and select values according to business rules.
- **Inconsistent data:** subtotal does not match quantity and unit price, or status disagrees with other facts. Check relationships between fields.
- **Using too much data:** large fixtures obscure what influences the outcome. Prepare only the data needed for the behavior.
- **Using production data unsafely:** personal info or secrets can end up committed to the repository. Use synthetic data or policy-compliant processed data.
- **Expected value computed using production logic:** the same bug can appear in both actual and expected results. State expected values independently.
- **Data depending on real time:** tests change based on when they run. Use a fixed clock or replaceable time source.
- **Sharing mutable fixtures:** one test mutates another test's data. Create fresh objects for each run.
- **Testing only typical values:** missing thresholds and invalid cases. Pick examples representing partitions and boundaries.
- **Factory creating contract-violating objects:** factory inputs can lead to unintended negative prices or invalid states. Validate value ranges and name intentional error cases clearly.
- **Confusing data with test doubles:** sample data does not replace external dependencies. Separate inputs from collaborators that need isolation.

## Workflow for Creating Data in a TDD Cycle

You can apply the following sequence for each behavior:

1. **Define the rule:** clearly write down the condition and outcome to protect.
2. **Pick the scenario:** identify the business context, input data, and action.
3. **Create meaningful data:** use consistent names, units, and relationships; include only required fields.
4. **Determine independent expectations:** explicitly note expected values, states, or errors per confirmed rules.
5. **Write the test and run Red:** ensure the test fails because the behavior is not yet implemented.
6. **Implement Green:** write just enough code to satisfy the example.
7. **Refactor and expand:** improve structure, then add data for boundary values, other branches, or new risks.
8. **Verify stability:** rerun independently, ensuring data does not depend on execution order or environment.

In code review, reviewers may ask: does the data reflect a realistic scenario, are values consistent, why was this value chosen, are additional boundary cases needed, does the data contain sensitive information, and does the fixture couple tests together?

## Test Data Review Checklist

- [ ] Each value has a name or context clear enough for readers to understand its meaning.
- [ ] Measurement units and currency are clearly expressed when needed.
- [ ] Related fields are consistent with each other.
- [ ] Data contains only attributes needed for the behavior under test.
- [ ] Representative examples and boundary values match the rule.
- [ ] Expected outcomes are determined independently of the logic under test.
- [ ] Data is synthetic or safely processed, free of secrets or real personal information.
- [ ] Time, random numbers, and dependent state are controlled.
- [ ] Each test has its own data or immutable fixture, with no unintended shared mutable state.
- [ ] Test doubles are used strictly to replace dependencies, not confused with input data.

## Conclusion

Business-meaningful test data makes scenarios readable, consistent, and directly tied to the rules software must enforce. Select data from concrete contexts, give it meaningful names, keep relationships between fields sensible, cover representative and boundary values, and keep data stable and safe. When data and expected results are clearly defined right from the Red step, JUnit tests become reliable examples that guide implementation in Green and protect behavior through subsequent refactors.
