# Choosing the Minimal Data That Highlights the Rule Under Test

In Test-Driven Development (TDD), a good test needs to clarify the expected behavior and provide fast feedback when that behavior changes. Test data plays a decisive role: if the data contains too many details, readers struggle to see which condition is being tested; if the data fails to hit the right condition or boundary, the test may stay green even when the rule is wrong.

**Minimal meaningful data** is a dataset that contains only the information necessary to trigger the rule under test and observe its outcome. "Minimal" does not mean always using a single record or a trivial value. It means removing irrelevant details while keeping enough conditions for the test to represent real behavior.

This lesson guides you through moving from a business rule to a concise dataset, choosing representative and boundary values, using fixtures and test doubles at the right level, and keeping data stable so tests are readable and repeatable.

## 1. Why Choose Minimal Data?

Imagine a test that creates a customer, an address, a product list, an invoice, a promotion, a payment history, and multiple system settings just to verify inventory subtraction. When the test fails, the reader has to wade through many objects before understanding the critical condition.

If the rule depends only on the product SKU, current stock, and quantity to reserve, the test should clearly show those three facts. Other information is only needed when it affects behavior.

Choosing concise data helps:

- **Clarify intent:** readers immediately see the condition that triggers the rule.
- **Isolate failures:** fewer dependencies make it easier to tell which component may be causing a discrepancy.
- **Reduce setup cost:** tests construct data faster and require less fixture maintenance.
- **Reduce flakiness:** fewer states and external dependencies lead to stable results.
- **Increase reusability:** simple sample data is easy to adapt for other cases.
- **Avoid obscuring the rule:** irrelevant values do not distract the reader.

Too little data can also be misleading. For example, if a rule requires an order to have at least one active product, a product object missing an active status will not create a valid scenario. Keep every piece of data needed for the test to genuinely exercise the behavior you want to verify.

## 2. Start from the Rule, Not from the Fixture

Before creating data, write the rule as a single sentence:

> When the quantity to reserve is a positive integer and does not exceed available stock, the system accepts the request and reduces stock by the reserved quantity.

From this sentence, identify:

| Component | Required data |
|---|---|
| Input condition | Quantity to reserve is greater than 0 |
| Initial state | Product stock |
| Action | Submit a reservation request for the product SKU |
| Outcome | Request is accepted and stock decreases by the exact quantity |
| Irrelevant data | Buyer name, shipping address, product images, purchase history |

If you are testing the reservation rule in isolation, irrelevant data does not need to appear in the test. If you later test the entire ordering workflow, the address or payment details may become necessary data for the new behavior.

A useful check is to ask: **If I remove this data field, does the test still verify the exact same rule?** If the answer is yes, that field may not be needed in the current test.

## 3. Example: Minimal Data for a Stock Reservation Rule

Suppose the system has the following rules:

- The requested quantity must be greater than 0.
- The request is accepted when current stock is greater than or equal to the requested quantity.
- After acceptance, stock decreases by the reserved quantity.
- If stock is insufficient, the system rejects the request and leaves stock unchanged.

For the basic happy path, only one product and two quantities are needed:

| Data item | Value | Why it is needed |
|---|---:|---|
| Product SKU | **P-1** | Identifies the product to reserve |
| Initial stock | 5 | Establishes the initial state |
| Requested quantity | 2 | Triggers the reservation rule |
| Expected stock | 3 | Verifies the outcome |

There is no need to create multiple products or customers if the behavior under test only concerns the stock of a single product.

A JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class StockReservationServiceTest {
    @Test
    void reducesStockByReservedQuantity() {
        InMemoryInventoryRepository inventory =
            new InMemoryInventoryRepository(
                new Product("P-1", 5)
            );
        StockReservationService service =
            new StockReservationService(inventory);

        service.reserve("P-1", 2);

        Product updated = inventory.findBySku("P-1").orElseThrow();
        assertEquals(3, updated.availableQuantity());
    }
}
~~~

Product, InMemoryInventoryRepository, and StockReservationService are illustrative components; constructors and return types must match your project's model. The test creates only one product, performs one request, and checks one meaningful outcome.

This test shows that reservation reduced stock by the right amount. As the rule expands, we will add other data to test boundaries and error cases.

## 4. Choose Representative Data for Each Input Partition

A rule often has multiple inputs, but you do not need to try every possible value. Divide the input domain into groups with equivalent behavior (equivalence partitions), then pick one or a few representative values for each group.

For the quantity to reserve:

| Input partition | Example | Expected outcome |
|---|---:|---|
| Negative quantity | -1 | Reject |
| Zero quantity | 0 | Reject |
| Positive quantity, less than stock | 2 when stock is 5 | Accept |
| Quantity equal to stock | 5 when stock is 5 | Accept, remaining stock is 0 |
| Quantity greater than stock | 6 when stock is 5 | Reject |

These partitions represent distinct outcomes. Choosing one representative value in each partition helps the test cover the rule without creating hundreds of records.

### Vary One Variable at a Time

When you want to test the effect of one condition, keep the remaining data constant and change only the relevant input. For example, to test the requested quantity:

- Keep initial stock at 5.
- Keep product SKU as **P-1**.
- Change requested quantity to 4, 5, and 6 in turn.

When the outcome flips from accept to reject, you can clearly tie that change to the stock boundary.

If you simultaneously change stock, product SKU, active status, and requested quantity in the same test, it becomes hard to tell which factor caused the different result.

### When Do You Need to Combine Multiple Conditions?

Some rules have multiple conditions that must hold together. For example, reservation is only allowed if the product is active and stock is sufficient. When testing the status condition, keep stock sufficient to isolate the effect of status:

| Product status | Stock | Requested quantity | Outcome |
|---|---:|---:|---|
| Active | 5 | 2 | Accept |
| Inactive | 5 | 2 | Reject |

Then test the stock condition separately with an active product. Varying one primary condition at a time makes tests easier to explain.

## 5. Place Data at Boundaries

Many bugs appear at the transition point between two input partitions. Therefore, in addition to a representative value, pick values immediately before, at, and immediately after the boundary when they produce different outcomes.

With stock equal to 5:

- Request 4: stock remains after reservation.
- Request 5: exact match, remaining stock after reservation is 0.
- Request 6: insufficient stock, request must be rejected.

You can write a parameterized test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class StockReservationBoundaryTest {
    @ParameterizedTest
    @CsvSource({
        "4, 1",
        "5, 0"
    })
    void acceptsRequestWhenQuantityDoesNotExceedStock(
        int requested,
        int expectedRemaining
    ) {
        InMemoryInventoryRepository inventory =
            new InMemoryInventoryRepository(
                new Product("P-1", 5)
            );
        StockReservationService service =
            new StockReservationService(inventory);

        service.reserve("P-1", requested);

        assertEquals(
            expectedRemaining,
            inventory.findBySku("P-1").orElseThrow().availableQuantity()
        );
    }
}
~~~

The over-limit case needs to verify both the error and that stock remains unchanged:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsRequestAboveAvailableStockWithoutChangingStock() {
    InMemoryInventoryRepository inventory =
        new InMemoryInventoryRepository(
            new Product("P-1", 5)
        );
    StockReservationService service =
        new StockReservationService(inventory);

    assertThrows(
        InsufficientStockException.class,
        () -> service.reserve("P-1", 6)
    );

    assertEquals(
        5,
        inventory.findBySku("P-1").orElseThrow().availableQuantity()
    );
}
~~~

Both tests use the same background data so readers can easily compare them. They verify two different behaviors: accepting a request within limits and rejecting a request exceeding stock.

## 6. Using Minimal Data with JUnit 5

JUnit 5 provides several ways to organize data appropriately:

| Style | Suitable when |
|---|---|
| Inline values in the test | A simple scenario with few data points |
| @ParameterizedTest and @CsvSource | Multiple inputs testing the same rule |
| @MethodSource | Complex data, multiple fields, or object construction needed |
| Test fixture or factory | Multiple tests need the same default state |
| Test data builder | An object has many fields, but the test only needs to vary a few |

An example with `@MethodSource`, when each case requires a product object:

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.Arguments;

class StockReservationMethodSourceTest {
    static Stream<Arguments> reservationCases() {
        return Stream.of(
            Arguments.of(new Product("P-1", 5), 2, true),
            Arguments.of(new Product("P-1", 5), 5, true),
            Arguments.of(new Product("P-1", 5), 6, false)
        );
    }

    @ParameterizedTest
    @MethodSource("reservationCases")
    void reportsWhetherReservationCanBeAccepted(
        Product product,
        int requested,
        boolean expectedAccepted
    ) {
        InMemoryInventoryRepository inventory =
            new InMemoryInventoryRepository(product);
        StockReservationService service =
            new StockReservationService(inventory);

        if (expectedAccepted) {
            assertDoesNotThrow(() -> service.reserve(product.sku(), requested));
        } else {
            assertThrows(
                InsufficientStockException.class,
                () -> service.reserve(product.sku(), requested)
            );
        }
    }
}
~~~

This example passes a product, requested quantity, and expected acceptance result for each case. The test body creates a separate repository and service for each run, then verifies whether the request is accepted or rejected. If the data only consists of two integers and an outcome, `@CsvSource` is usually shorter and easier to read.

Do not use `@MethodSource` or builders just because they are available. Choose the least structured approach that still conveys the meaning of the data.

## 7. Using Fixtures and Builders Without Obscuring Important Data

A fixture is data or state prepared for multiple tests to use. Fixtures reduce duplication, but if too many default values are hidden, readers may not know which conditions the test relies on.

For example, a clear helper method:

~~~java
private Product productWithStock(int availableQuantity) {
    return new Product("P-1", availableQuantity);
}
~~~

When reading `productWithStock(5)`, the reader immediately knows the product SKU and stock quantity. If the active status also affects behavior, make it explicit in the name or parameter:

~~~java
private Product activeProductWithStock(int availableQuantity) {
    return new Product("P-1", true, availableQuantity);
}
~~~

A builder can be helpful for objects with many fields:

~~~java
Product product = aProduct()
    .withSku("P-1")
    .withAvailableQuantity(5)
    .active()
    .build();
~~~

The test should explicitly state the fields that affect the outcome. Irrelevant fields can receive valid defaults in the builder, but the builder name and defaults must be easy to inspect.

Avoid:

- A `createDefaultData()` method that creates dozens of objects unused by the test.
- A builder with hidden defaults that silently make a product active or give it special stock without the reader knowing.
- A shared fixture mutated by multiple tests, making results depend on execution order.
- A helper method with too many positional parameters so readers cannot tell what each number means.

If a test needs an unusual state, state that difference explicitly at the fixture call site.

## 8. Using Test Doubles to Isolate Data and Dependencies

Test doubles help control data coming from external dependencies. For unit testing, an in-memory fake repository may be enough to provide a product and store the result after reservation.

~~~java
InMemoryInventoryRepository inventory =
    new InMemoryInventoryRepository(
        new Product("P-1", 5)
    );
~~~

This is a fake if the repository genuinely supports in-memory reads and writes. If you only need to return a predetermined product without saving changes, you can use a stub. When the goal is to verify that a stock save request was sent, a mock may be appropriate if that interaction is part of the contract you need to protect.

| Test double | Data provided | Notes |
|---|---|---|
| Dummy | An unused object | Only to satisfy parameters |
| Stub | Canned responses | Helps control a scenario |
| Fake | Working simplified data and behavior | Can hold state in memory |
| Mock | Recorded data or interactions | Verify only meaningful calls |
| Spy | Real object with interaction tracking | Avoid tracking details outside the contract |

Do not use a mock in place of the rule actually under test. If a test needs to prove that stock decreased from 5 to 3, a mock that only verifies `save` was called does not prove the new state is correct. A fake repository can help verify the saved state.

## 9. Data for Integration Tests

At the integration level, tests need enough data to cross the real boundary being verified. For example, when verifying a repository against a database, you need to create the minimal records and foreign-key relationships required by the schema.

Keep data focused:

- Create only the parent and child records needed for the query.
- Use unique identifiers per test or per run.
- Do not rely on data left over from previous runs.
- Initialize and clean up data explicitly.
- If a test depends on a specific database engine or constraint, use an appropriate environment to verify it.

For example, to test a query finding a product by SKU, you might only need one matching product and one other product as a control if the query needs to prove it does not return the wrong record. There is no need to load the entire product catalog.

Do not make test data overly similar to production data just to make it look realistic. Use synthetic data that contains no real personal information or secrets. The goal is to test rules and data structures, not copy user profiles.

## 10. Keep Data Stable and Independent

Test data needs to produce the same result when rerun with the same code and environment. Time values, random numbers, identifiers, and data ordering can make tests hard to repeat if uncontrolled.

Some principles:

- Use a fixed date/time or a replaceable clock when rules depend on time.
- Use explicit identifiers or a fixed seed when random data is necessary.
- Sort data explicitly if ordering affects the outcome.
- Have each test create its own data or receive an immutable fixture.
- Do not let one test mutate objects shared with another test.
- Clean up data and resources after a test completes.

For example, if testing an expired product, do not use the system clock without control:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-05-10T10:00:00Z"),
    ZoneOffset.UTC
);
~~~

The test can pinpoint the exact inspection time and compare it against the expiration date. That way, the test will not change its outcome when run on a different day.

## 11. Common Mistakes When Choosing Data

**Creating too much irrelevant data.** A test checking a calculation that sets up an entire account hierarchy and transaction history will be hard to understand. Keep only the facts that genuinely affect the result.

**Using a single example for every branch.** A typical input cannot prove boundaries and invalid cases. Pick representatives for each behavioral partition.

**Changing multiple factors at once.** When a test fails, it is hard to pinpoint the cause. Isolate each condition or clearly name the combination of conditions under test.

**Default data hiding the rule.** A builder that automatically creates an active product or large stock can hide important conditions from the test. Make influential values explicit.

**Computing expected values with the same algorithm as production.** If both use the same formula, a bug can appear on both sides and the test will still pass. Use independent expected results that are easy to verify manually.

**Using uncontrolled random data.** When a test fails, being unable to reproduce the input makes investigation difficult. Fix the seed or log the generated data.

**Using production data.** Real data can contain sensitive information, be hard to reproduce, and have unstable state. Prefer synthetic data tailored to the rule.

**Using a shared mutable fixture across multiple tests.** One test mutating state can cause another test to fail depending on order. Create a copy or fresh fixture for each test.

## 12. Workflow for Choosing Data Before Writing a Test

When taking on a new behavior, follow these steps:

1. Write the rule to test as a single sentence with a clear condition and outcome.
2. List the inputs that genuinely affect the rule.
3. Drop fields and objects that do not affect the behavior under test.
4. Partition the input domain into groups with equivalent outcomes.
5. Pick one representative value for each important partition.
6. Add values close to boundaries and invalid cases.
7. Keep other facts stable to isolate the cause.
8. Choose the simplest way to construct data: inline values, CSV, MethodSource, or fixture.
9. Run the test in the Red–Green–Refactor cycle and verify the expected result independently.
10. After the test turns green, refactor the fixture if it makes the test more readable without hiding important conditions.

## 13. Self-Check Checklist

- [ ] Selected data originates from a specific rule.
- [ ] Every data field is necessary to trigger or observe the behavior.
- [ ] Important input partitions have representative values.
- [ ] Boundary points and invalid cases are considered.
- [ ] Each test changes only the factors required for the scenario.
- [ ] Expected data is independent of production logic.
- [ ] Fixtures and builders do not hide important conditions.
- [ ] Test doubles are chosen for the right purpose.
- [ ] Data is stable, independent, and reproducible.
- [ ] No personal information or sensitive production data is used.

Choosing the minimal data that highlights the rule under test helps tests state clearly what needs to be protected. Start from the requirement, keep only the facts that have an effect, select representatives for each partition, and test boundary points. Combining clear data with simple fixtures, controlled dependencies, and independent expected results speeds up the TDD feedback loop, makes tests easier to diagnose, and makes code changes safer.
