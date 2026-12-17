# Refactoring Both Production Code and Test Code

In Test-Driven Development (TDD), tests protect behavior while code is improved through the Red–Green–Refactor cycle. In the Refactor step, the goal is to make the design easier to understand and change while preserving verified behavior. This applies to both production code and test code.

Hard-to-read production code makes adding new rules error-prone. Hard-to-read, duplicated, or implementation-coupled tests also make changes risky: tests may fail simply because the implementation was reorganized, or developers may fail to recognize which behavior a test is protecting.

Therefore, refactoring must care for both sides. Production code should clearly express rules and responsibilities. Test code should clearly state conditions, actions, and expected outcomes, while providing stable feedback when behavior actually changes.

## 1. What Is Refactoring and What Must Be Preserved?

Refactoring is changing the internal structure of software without altering its observable behavior. Users, API callers, and dependent components continue to receive results under the same contract.

For example, you can rename variables, extract a method, group constants, create a value object, or extract a shared fixture in tests. These changes can make code clearer without changing business rules.

Distinguish three kinds of work:

| Work | Purpose | Example |
|---|---|---|
| Refactor | Improve structure, preserve behavior | Extract a discount calculation method |
| Functional change | Add or modify required behavior | Change discount threshold from 5 items to 4 |
| Bug fix | Restore correct behavior per existing requirements | Fix an operator causing orders right at the threshold to be miscalculated |

A task may require both refactoring and a new feature, but they should be split into small steps. First establish a verifiable state; then refactor and confirm tests remain green; finally add the new behavior with new tests. This separation helps distinguish whether a test failure stems from changed structure or a new rule.

## 2. Why Refactor Both Production Code and Tests?

Production code and tests mutually support each other:

- Production code expresses business rules and how the system executes them.
- Tests document the behaviors the system must continue to provide.
- When production code is refactored, tests reveal whether behavior was unintentionally altered.
- When tests are refactored, readers understand requirements faster and can spot gaps in verification.

If only production code is cared for, the test suite can gradually turn into a brittle web. A method rename or change in object construction can break dozens of tests even though users notice no difference. If only tests are cared for, production code may still harbor overly long methods, nested conditionals, and overlapping responsibilities.

Watch for the following signs:

| Area | Sign to Inspect | Direction for Improvement |
|---|---|---|
| Production code | Long methods, multiple levels of conditionals | Extract methods named after business meaning |
| Production code | Magic numbers or hardcoded strings in multiple places | Name constants or create appropriate data types |
| Production code | One class calculates, persists data, and sends notifications | Split responsibilities by reason to change |
| Tests | Multiple tests repeat the same setup block | Create a fixture or small helper function |
| Tests | Generic test names, hard to understand on failure | Name by condition and outcome |
| Tests | Mocking many internal calls | Verify results or externally meaningful interactions |
| Tests | One test verifies too many unrelated behaviors | Split tests by rule or scenario |

Not every repeated code block needs abstraction. Only refactor when the new organization helps readers understand faster, reduces coupling, or makes the next change safer.

## 3. Starting with Tests That Protect Behavior

Before changing structure, you must know which behavior is protected. Run existing tests and identify important cases. If tests do not exist yet, add tests describing observable behavior before refactoring.

For example, a store applies a volume discount policy:

- From 0 to 4 items: no volume discount.
- From 5 to 9 items: 5% discount.
- From 10 items and up: 10% discount.
- Members receive an additional 2% discount.
- Total discount does not exceed the order subtotal.

Tests can record boundary cases with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "4, 0",
        "5, 5000",
        "9, 5000",
        "10, 10000"
    })
    void appliesVolumeDiscountByItemCount(int itemCount, long expectedDiscount) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(100_000L, itemCount, false)
        );
    }
}
~~~

The test invokes the discount calculator's public API and verifies the actual discount amount. If the project currently exposes a different business API, test through that API rather than writing tests for a private method merely for convenience.

In TDD, before refactoring, a green test suite on the current version is required. If tests are red, determine the cause first: the code may already have a bug, the environment may not be ready, or test expectations may no longer match requirements. Do not start refactoring without understanding the initial state.

## 4. Refactoring Production Code

Production code should clarify business rules, bound responsibilities, and manage dependencies so they are easy to test. Common techniques include:

- Naming variables, methods, and constants by meaning.
- Extracting a method for a clearly named calculation or decision step.
- Replacing complex expressions with named intermediate variables.
- Grouping related data into a data type or value object when it clarifies a business concept.
- Moving dependency creation out of business logic so it can be controlled in tests.
- Removing dead code, duplicate branches, and unnecessary parameters.

### Before Refactoring: Rules Mixed in One Method

The illustrative code below calculates volume discount, adds member benefit, and caps total discount. All numbers and branches sit together in one method:

~~~java
public final class DiscountCalculator {
    public long discountFor(long subtotal, int itemCount, boolean member) {
        if (subtotal < 0 || itemCount < 0) {
            throw new IllegalArgumentException();
        }

        long discount = 0;
        if (itemCount >= 10) {
            discount = subtotal * 10 / 100;
        } else if (itemCount >= 5) {
            discount = subtotal * 5 / 100;
        }

        if (member) {
            discount += subtotal * 2 / 100;
        }

        if (discount > subtotal) {
            discount = subtotal;
        }
        return discount;
    }
}
~~~

The method is not very long yet, but it handles multiple decisions: validating input, selecting the volume discount rate, applying the member discount, and capping the result. The numbers 10, 5, and 2 also do not explain their meaning.

### After Refactoring: Naming Each Rule

The calculation parts can be extracted while preserving operation order and rounding:

~~~java
public final class DiscountCalculator {
    private static final int BULK_DISCOUNT_THRESHOLD = 10;
    private static final int STANDARD_DISCOUNT_THRESHOLD = 5;
    private static final int BULK_DISCOUNT_PERCENT = 10;
    private static final int STANDARD_DISCOUNT_PERCENT = 5;
    private static final int MEMBER_DISCOUNT_PERCENT = 2;

    public long discountFor(long subtotal, int itemCount, boolean member) {
        validateInput(subtotal, itemCount);

        long volumeDiscount = volumeDiscountFor(subtotal, itemCount);
        long memberDiscount = member ? percentOf(subtotal, MEMBER_DISCOUNT_PERCENT) : 0;
        return capAtSubtotal(volumeDiscount + memberDiscount, subtotal);
    }

    private void validateInput(long subtotal, int itemCount) {
        if (subtotal < 0 || itemCount < 0) {
            throw new IllegalArgumentException("subtotal and itemCount must be non-negative");
        }
    }

    private long volumeDiscountFor(long subtotal, int itemCount) {
        if (itemCount >= BULK_DISCOUNT_THRESHOLD) {
            return percentOf(subtotal, BULK_DISCOUNT_PERCENT);
        }
        if (itemCount >= STANDARD_DISCOUNT_THRESHOLD) {
            return percentOf(subtotal, STANDARD_DISCOUNT_PERCENT);
        }
        return 0L;
    }

    private long percentOf(long amount, int percent) {
        return amount * percent / 100;
    }

    private long capAtSubtotal(long discount, long subtotal) {
        return Math.min(discount, subtotal);
    }
}
~~~

The extracted methods are named after the rules they implement. When reading the public method, a developer can understand the sequence: validate, compute volume discount, compute member discount, then cap the result.

This is an illustrative example of behavior-preserving refactoring. When applying it to a real project, verify data types, rounding rules, overflow potential, and discount application order with tests. For instance, changing the order of operations or switching numeric types can alter results even if the structure looks simpler.

### Preserving Semantics During Extraction

A safe refactoring must preserve details that affect behavior:

- Whether conditions use greater-than or greater-than-or-equal.
- Order of validation and calculation.
- Rounding rules and data types.
- When exceptions are thrown.
- Order or count of meaningful side effects.
- Handling of null values, empty lists, and boundary values.

If a change alters results, it is a behavior change or bug fix, no longer pure refactoring. Record it with tests and review it as a separate functional change.

## 5. Refactoring Test Code

Tests are also code that must be read, understood, and maintained. A good test lets readers quickly answer three questions: what condition is being tested, what action is performed, and what result must occur.

### Improving Test Names

Names like test1, testDiscount, or works do not explain behavior. Name tests after condition and expected outcome:

~~~java
@Test
void appliesBulkDiscountWhenOrderHasAtLeastTenItems() {
    // Arrange, Act, Assert
}
~~~

This name makes failure messages meaningful even before the reader opens the test body.

### Reducing Duplication with Small Helper Functions

If many tests repeat the same object construction, a fixture can be extracted:

~~~java
private Order anOrderWithItems(int itemCount) {
    return OrderTestData.anOrder()
        .withItemCount(itemCount)
        .withSubtotal(100_000L)
        .build();
}
~~~

Helper functions should clarify default data and allow tests to override just the relevant parts. Avoid creating an overly complex test data builder with dozens of options that readers must learn before understanding a test.

### Using Parameterized Tests for the Same Rule

When multiple cases differ only in input data and expected outcome, JUnit 5 supports grouping them into one test:

~~~java
@ParameterizedTest
@CsvSource({
    "0, 0",
    "4, 0",
    "5, 5000",
    "9, 5000",
    "10, 10000"
})
void appliesVolumeDiscountByItemCount(int itemCount, long expectedDiscount) {
    assertEquals(
        expectedDiscount,
        calculator.discountFor(100_000L, itemCount, false)
    );
}
~~~

This reduces duplication while keeping a readable table of examples. However, do not group cases with different meanings into one test merely to reduce method count. A separate test for invalid input or a special interaction usually explains behavior more clearly.

### Choosing Meaningful Assertions

Prefer verifying outcomes observable by callers:

~~~java
assertEquals(15_000L, calculator.discountFor(100_000L, 5, true));
~~~

In this example, the expected 15,000 VND represents a 5% volume discount plus a 2% member discount on a 100,000 VND subtotal. If a test only verifies that a private method like volumeDiscountFor was called, it can break when methods are extracted or renamed even though the public result has not changed.

Interactions can be verified when the interaction is part of the contract. For example, the system must send exactly one payment capture request after a valid order. Do not verify every getter call, internal call order, or implementation detail that does not affect callers.

## 6. Before and After Refactoring Tests

Tests can become hard to maintain when they repeat a lot of data, use generic names, and verify internal details:

~~~java
@Test
void testDiscount1() {
    DiscountCalculator calculator = new DiscountCalculator();
    assertEquals(5_000L, calculator.discountFor(100_000L, 5, false));
}

@Test
void testDiscount2() {
    DiscountCalculator calculator = new DiscountCalculator();
    assertEquals(10_000L, calculator.discountFor(100_000L, 10, false));
}

@Test
void testDiscount3() {
    DiscountCalculator calculator = new DiscountCalculator();
    assertEquals(7_000L, calculator.discountFor(100_000L, 5, true));
}
~~~

Cases covering the same rule can be refactored into a parameterized test while keeping a separate test for the member discount:

~~~java
class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "4, 0",
        "5, 5000",
        "9, 5000",
        "10, 10000"
    })
    void appliesVolumeDiscountByItemCount(int itemCount, long expectedDiscount) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(100_000L, itemCount, false)
        );
    }

    @Test
    void addsMemberDiscountToVolumeDiscount() {
        assertEquals(
            7_000L,
            calculator.discountFor(100_000L, 5, true)
        );
    }
}
~~~

The new tests clearly express the cases of the same rule while keeping the member scenario separate because it tests an additional behavior. Expected results are computed from percentages in the data table; if computing expected values repeats the production logic itself, use concrete expected values to avoid both sides sharing the same bug.

## 7. Managing Dependencies and Test Doubles When Refactoring

A test can become fragile when mocking too many dependencies or checking too deeply into how a class works. When refactoring, consider which real dependencies each test needs and which dependencies can be substituted.

| Test Double | Role | Use When |
|---|---|---|
| Dummy | Object passed in but never used | Only needed to satisfy a method signature |
| Stub | Returns predefined data | Need to control responses from a dependency |
| Fake | Simple working implementation | Need to store and query data within test scope |
| Mock | Records and verifies interactions | Calling or not calling a port is important behavior |
| Spy | Wraps an object and records interactions | Need to observe part of a real object's behavior |

There is no need to mock every class. If testing discount rules, you can instantiate DiscountCalculator directly because it is pure logic. If testing a payment service, you can use a fake repository and stub the payment gateway. Only mock when the interaction is part of the contract to protect.

A sign to revisit is a test failing after renaming a private method, moving a piece of code to another class, or changing internal storage, even though public output stays the same. In that case, the test may be coupled to structure rather than behavior.

Conversely, not every interaction should be omitted. For example, not calling the payment gateway when a cart is invalid has business meaning and may need verification. Place assertions at boundaries meaningful to external systems.

## 8. Safe Refactoring Sequence in TDD

A practical sequence can be applied to both production code and test code:

1. **Identify behavior to preserve:** read requirements, test names, and expected outcomes. Add tests for missing edge cases if needed.
2. **Run baseline tests:** confirm related tests are green before changing. Note any failing tests and understand their cause.
3. **Choose one small structural change:** for example, rename, extract a method, or consolidate a fixture.
4. **Execute one step:** do not combine multiple unrelated changes in the same refactoring pass.
5. **Rerun related tests:** when tests are green, move to the next step. If red, read assertions and stack traces to identify what behavior changed.
6. **Refactor tests when needed:** clarify names, data, fixtures, and assertions. Verify tests still protect the same behavior.
7. **Run a broader test suite:** after small changes, run unit, integration, and contract tests relevant to the project scope.
8. **Review the diff:** confirm the diff only reflects structural changes if the goal is pure refactoring.

Loop diagram:

~~~text
Test describing behavior: PASS
          |
          v
Choose one small structural change
          |
          v
Refactor production code or test code
          |
          v
Rerun related tests
      /       \
   PASS       FAIL
    |           |
    v           v
Continue     Investigate discrepancy,
or stop      restore behavior
    |           |
    +-----------+
~~~

If a test fails due to environment or test data, fix that cause before evaluating the code. If behavior actually changed, separate the functional change from the refactoring so reviewers can evaluate clearly.

## 9. Working with Legacy Code Without Tests

Not every system has a good enough test suite to begin refactoring. For legacy code, create characterization tests describing current behavior before changing structure.

One approach:

1. Select a valuable business flow that is externally observable.
2. Prepare representative input data, including boundary cases and common errors.
3. Run the current code and record actual results.
4. Confirm whether those results match requirements or are merely old behavior needing a fix.
5. Write tests to protect correct behavior or compatibility behavior that must be kept.
6. Refactor in small steps and rerun tests after each step.

Do not turn every current behavior into an immutable expectation. Legacy code may contain long-standing bugs. If a characterization test captures wrong behavior, decide explicitly whether it is a bug to fix or compatibility behavior to preserve. When fixing a bug, record a new test expressing the correct result.

If an external dependency is hard to instantiate, create a substitution point at an appropriate boundary, such as a small adapter or interface. Avoid creating many abstraction layers solely for tests; the goal is to clarify boundaries and make dependencies controllable.

## 10. Common Mistakes

**Refactoring and changing behavior at the same time.** When altering structure and changing rules together, red tests fail to pinpoint the cause. Split into reviewable steps.

**Creating too many classes or interfaces.** Not every method needs its own class. Only split when there is a clear responsibility, boundary, or independent reason to change.

**Turning fixtures into a custom language.** Builders with too many options, nested helper functions, or hidden default data can make tests harder to read. Keep fixtures close to business data and easy to override.

**Grouping all tests into one parameterized method.** Only group cases checking the same rule. Different behaviors should have their own test names.

**Asserting internal details.** Mocking every call causes tests to break during refactoring. Prefer observable outcomes and verify only meaningful interactions.

**Skipping tests because "it's just a rename".** Renaming, moving methods, or changing dependencies can still break references, configuration, or behavior. Run appropriate tests after changes.

**Treating high coverage as sufficient proof.** Coverage indicates code was executed, not that assertions check the right behavior. Examine data quality and expectations.

## 11. Self-Check List

- [ ] I identified which behaviors must be preserved before refactoring.
- [ ] Related tests are green before starting structural changes.
- [ ] Production code has clear names and easily recognizable responsibilities.
- [ ] Tests have names describing the condition and expected outcome.
- [ ] Fixtures reduce duplication without hiding important data.
- [ ] Assertions check public behavior or meaningful interactions.
- [ ] Test doubles are used appropriately and do not replace the logic under test.
- [ ] I preserved boundary conditions, order of side effects, and error handling.
- [ ] Related tests are rerun after every meaningful change.
- [ ] The diff does not mix pure refactoring with undocumented functional changes.

Refactoring both production code and test code makes both sides easier to read and change. Clear tests protect behavior, while well-structured production code expresses rules without introducing unnecessary complexity. By refactoring in small steps and rerunning tests continuously, teams can improve design while maintaining system reliability.
