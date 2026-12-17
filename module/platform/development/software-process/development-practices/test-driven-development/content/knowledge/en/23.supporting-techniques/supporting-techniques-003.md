# Data Generation, Shrinking Failing Inputs, and Saving Regression Examples

A good test needs data diverse enough to expose bugs, yet easy to reproduce when a failure occurs. If every test uses only a few fixed fixtures, many edge cases can be missed. If random data is used without saving the seed and failing input, the team may be unable to reproduce a failure. If the failing input is too large or contains many unrelated fields, finding the root cause takes unnecessary time.

In Test-Driven Development (TDD), data generation, shrinking failing inputs, and saving regression examples complement one another:

- **Test data generation:** creating many structured inputs with controlled distributions to verify rules.
- **Shrinking:** finding a smaller input that still triggers the same failure, making the root cause easier to understand.
- **Saving regression examples:** retaining the minimal input and expected behavior so the bug does not return.

This article explains how to combine purposeful fixtures, deterministic generators, property-based testing, combinatorial testing, shrinking, and delta debugging. Examples use Java, JUnit Jupiter, and jqwik. The same principles apply to property-based frameworks in other languages.

## 1. Why Is Purposeful Data Generation Needed?

A typical unit test often uses a few concrete inputs:

~~~java
@Test
void calculatesOrderTotal() {
    Order order = new Order();
    order.addLine("SKU-1", 2, new BigDecimal("10.00"));

    assertEquals(
        new BigDecimal("20.00"),
        order.total()
    );
}
~~~

This test is readable and useful, but it checks only one case. It does not answer:

- What if quantity is 1 or very large?
- What if the order has many lines?
- What if the price is 0 or has boundary decimal places?
- What if the list is empty?
- What if line items have widely differing values?
- What if the total is near the data type limit?

Purposeful data generation expands input coverage without manually writing hundreds of identical tests. However, the goal is not to create massive amounts of random data. Each generator must reflect the structure, invariants, and value domains of the problem.

A useful strategy combines three groups:

1. **Fixed examples:** key scenarios, boundaries, and known bugs.
2. **Rule-generated data:** many controlled valid or invalid inputs.
3. **Reproducible random data:** exploring less obvious combinations while retaining the seed when a failure occurs.

## 2. Distinguishing Fixtures, Factories, Builders, and Generators

Test data creation techniques serve different purposes:

| Technique | Purpose | When Appropriate |
|---|---|---|
| Fixed fixture | A clear example with concrete values | Key business tests, regression tests |
| Test data factory | Create objects with valid default values | Many tests need the same data structure |
| Builder | Allow changing specific attributes intentionally | Objects with many fields or relationships |
| Generator | Produce many values by domain or rule | Property-based, boundary, and combinatorial testing |
| Random generator | Explore many input combinations | Fuzzing or seeded property tests |
| Corpus | Store inputs that previously uncovered bugs | Regression, parser, and protocol testing |

Factories and builders should not hide important data. For example, if a test checks a quantity limit, make the quantity visible right in the test instead of inheriting a hard-to-find default from a helper.

Example of a simple builder:

~~~java
final class OrderBuilder {

    private String customerId = "customer-1";
    private final List<OrderLine> lines = new ArrayList<>();

    OrderBuilder withCustomer(String customerId) {
        this.customerId = customerId;
        return this;
    }

    OrderBuilder withLine(String sku, int quantity, BigDecimal price) {
        lines.add(new OrderLine(sku, quantity, price));
        return this;
    }

    Order build() {
        Order order = new Order(customerId);
        lines.forEach(order::addLine);
        return order;
    }
}
~~~

Usage:

~~~java
Order order = new OrderBuilder()
    .withCustomer("customer-42")
    .withLine("SKU-A", 2, new BigDecimal("12.50"))
    .build();
~~~

Default values in a builder must be valid and recognizable. If a test needs to check a non-existent customer, specify that data explicitly in the test instead of letting the factory choose a special ID.

## 3. Define the Data Domain Before Writing Generators

Before generating data, define the input domain:

- Data types and representation limits.
- Required values, optional values, and null values.
- Invariants between fields.
- Relationships between objects.
- Boundary conditions.
- Invalid combinations.
- Values that must be normalized before processing.

Example for an order line:

| Attribute | Valid Domain | Cases to Check |
|---|---|---|
| SKU | Non-empty string, max 50 characters | Empty, whitespace, exact 50, length 51 |
| Quantity | Integer from 1 to 10,000 | 0, -1, 1, 10,000, 10,001 |
| Unit price | Non-negative `BigDecimal`, max scale 2 | 0, 0.01, many decimal digits, very large price |
| Customer ID | Valid customer ID | Null, empty, non-existent |
| Lines | List per order rules | Empty, single line, multiple lines, duplicate SKU |

Valid generators should create data satisfying invariants. Invalid generators should intentionally produce data that violates a rule. Avoid a generic generator that creates everything and discards most samples via filter conditions, as this can yield very few useful samples and make shrinking struggle to find smaller inputs.

## 4. Create Boundary Data Before Using Randomness

Boundary values have a higher probability of exposing bugs than uniformly distributed random data. For a range of 1..100, values to include are:

- 0: just below the valid domain.
- 1: lowest valid boundary.
- 2: adjacent to the low boundary.
- 99: adjacent to the high boundary.
- 100: highest valid boundary.
- 101: just above the valid domain.

For strings with a 50-character limit, test 0, 1, 49, 50, and 51 characters. For timestamps, test just before, right at, and just after the deadline. For monetary amounts, test 0, the smallest currency unit, and values near maximum precision.

JUnit `@ValueSource` suits small, clear boundary sets:

~~~java
@ParameterizedTest
@ValueSource(ints = {0, -1, -100})
void rejectsNonPositiveQuantity(int quantity) {
    assertThrows(
        IllegalArgumentException.class,
        () -> new OrderLine("SKU-1", quantity, new BigDecimal("1.00"))
    );
}
~~~

Property-based testing does not replace named boundary examples. Keep critical boundary cases as explicit tests so readers know which policy is being guarded.

## 5. Use JUnit Parameterized Tests When the Dataset Is Known

If the set of cases is finite and clear in meaning, `@CsvSource`, `@MethodSource`, or `@EnumSource` is often simpler than a property framework.

~~~java
@ParameterizedTest(name = "quantity={0}, expected={1}")
@CsvSource({
    "1, true",
    "2, true",
    "10000, true",
    "0, false",
    "-1, false",
    "10001, false"
})
void validatesQuantity(int quantity, boolean expected) {
    assertEquals(expected, QuantityRules.isValid(quantity));
}
~~~

Use `@MethodSource` when each case involves complex objects or multiple fields:

~~~java
static Stream<Arguments> invalidOrderLines() {
    return Stream.of(
        Arguments.of("", 1, new BigDecimal("1.00")),
        Arguments.of("SKU-1", 0, new BigDecimal("1.00")),
        Arguments.of("SKU-1", 1, new BigDecimal("-0.01"))
    );
}

@ParameterizedTest
@MethodSource("invalidOrderLines")
void rejectsInvalidOrderLine(
    String sku,
    int quantity,
    BigDecimal price
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> new OrderLine(sku, quantity, price)
    );
}
~~~

Explicit datasets are easy to review and do not depend on seeds. When the input space is large or combines many attributes, property-based testing is more suitable.

## 6. Property-Based Testing Checks Rules Instead of Single Examples

Property-based testing describes a property that must hold across many inputs. Rather than saying "with quantity 2 and price 10 the total is 20", the test expresses a general rule such as:

- Order total is non-negative if all lines have non-negative prices.
- Adding a line with a positive value does not reduce the total.
- Reordering lines does not change the total.
- The total of an empty list equals 0.
- Encoding and then decoding a valid value must recover an equivalent value.

The framework creates many inputs to search for counterexamples. When a failure is found, the framework can attempt to shrink the input to produce a more understandable example.

A popular Java library is jqwik, which integrates with the JUnit Platform. Example Maven dependency (the version should be managed according to project standards):

~~~xml
<dependency>
    <groupId>net.jqwik</groupId>
    <artifactId>jqwik</artifactId>
    <scope>test</scope>
</dependency>
~~~

If the project uses a Maven BOM or dependency management, declare the version in the centralized management location. Ensure Surefire/Failsafe and JUnit Platform are configured compatibly with the project's jqwik version.

Property test example:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Arbitraries;

class QuantityProperties {

    @Property(tries = 500)
    void positiveQuantityIsAccepted(
        @ForAll("positiveQuantities") int quantity
    ) {
        assertTrue(QuantityRules.isValid(quantity));
    }

    @Provide
    Arbitrary<Integer> positiveQuantities() {
        return Arbitraries.integers().between(1, 10_000);
    }
}
~~~

Here the generator produces only the valid domain. The property verifies that every value in that domain is accepted by the rule.

## 7. Build Structured Valid Generators

When an object has multiple attributes, create generators for each part and combine them. Example order data records:

~~~java
record OrderData(
    String customerId,
    List<LineData> lines
) {}

record LineData(
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}
~~~

Generator for one order line:

~~~java
@Provide
Arbitrary<LineData> validLines() {
    Arbitrary<String> skus =
        Arbitraries.strings()
            .withCharRange('A', 'Z')
            .numeric()
            .ofMinLength(4)
            .ofMaxLength(12);

    Arbitrary<Integer> quantities =
        Arbitraries.integers().between(1, 10_000);

    Arbitrary<BigDecimal> prices =
        Arbitraries.longs()
            .between(0, 100_000_000)
            .map(cents -> BigDecimal.valueOf(cents, 2));

    return Combinators.combine(skus, quantities, prices)
        .as(LineData::new);
}
~~~

Order generator combining customer ID and a list of lines:

~~~java
@Provide
Arbitrary<OrderData> validOrders() {
    Arbitrary<String> customerIds =
        Arbitraries.strings()
            .withCharRange('a', 'z')
            .numeric()
            .ofMinLength(5)
            .ofMaxLength(12);

    Arbitrary<List<LineData>> lines =
        validLines().list()
            .ofMinSize(1)
            .ofMaxSize(20);

    return Combinators.combine(customerIds, lines)
        .as(OrderData::new);
}
~~~

Sub-generators should be tested separately if they contain complex logic. If SKUs must be unique within an order, the current list generator does not guarantee that. Use a structure that produces a unique list or normalize after generation, rather than assuming collision probability is low.

Do not let a generator silently produce invalid objects if the property checks behavior on valid data. For invalid data, create a separate generator and name it to indicate the violated condition.

## 8. Write Business-Meaningful Properties

A good property has three parts:

1. **Precondition:** the data domain to which the rule applies.
2. **Action:** invoke the production behavior under test.
3. **Property:** what must always hold after the action.

For example, if the order of lines does not affect the total:

~~~java
@Property(tries = 300)
void orderTotalDoesNotDependOnLineOrder(
    @ForAll("validLineLists") List<LineData> lines
) {
    Order first = orderFrom(lines);

    List<LineData> reversed = new ArrayList<>(lines);
    Collections.reverse(reversed);
    Order second = orderFrom(reversed);

    assertEquals(first.total(), second.total());
}
~~~

Another property: order total is non-negative:

~~~java
@Property(tries = 300)
void totalIsNeverNegativeForNonNegativePrices(
    @ForAll("validOrders") OrderData data
) {
    Order order = orderFrom(data);

    assertTrue(order.total().signum() >= 0);
}
~~~

Do not write a property that merely repeats the implementation. For instance, if the implementation computes the total using `sum`, and the test computes the expected value using the exact same production `sum` helper, both could be wrong together. The expected value or invariant must be defined independently.

A property should be general enough to catch many bugs without being ambiguous. If a property has multiple conditions, split it into smaller properties so failures are easier to diagnose.

## 9. Choose Data Distributions, Not Just Min/Max Ranges

A generator can produce values within a range while still missing important structures. For instance, uniform random integers from 1 to 1,000,000 rarely select 1, 2, 999,999, or 1,000,000. Some generators may favor smaller values to improve shrinking; even so, teams should still inspect the distribution and explicitly include boundaries.

Ways to shape distributions:

- Choose among value classes: low boundary, typical values, high boundary.
- Generate lists ranging in length from 0 to the limit.
- Generate strings containing ASCII, Unicode, spaces, and special characters in groups.
- Generate dates before, right on, and after a milestone.
- Generate decimals with varying scales.
- Generate states from enums and combine them with commands.
- Generate a valid object first, then mutate exactly one attribute to create an invalid object.

Example generator favoring boundaries and typical values:

~~~java
@Provide
Arbitrary<Integer> quantitiesWithBoundaries() {
    Arbitrary<Integer> boundaries =
        Arbitraries.of(1, 2, 9_999, 10_000);

    Arbitrary<Integer> ordinary =
        Arbitraries.integers().between(1, 10_000);

    return Arbitraries.oneOf(boundaries, ordinary);
}
~~~

This approach ensures boundary values appear more frequently across trials. However, dedicated named tests are still needed for every critical boundary rule.

## 10. Create Invalid Data by Violating One Rule at a Time

When testing validation, do not construct invalid data arbitrarily. If an object has 10 attributes, a generator that makes all 10 attributes wrong makes it hard to identify which validation is actually being tested.

A good approach is:

1. Create a valid object.
2. Pick one attribute to check.
3. Change only that attribute to violate the rule.
4. Keep all other attributes valid.
5. Verify the specific error or rejection outcome.

Example:

~~~java
@Property
void rejectsQuantityZero(
    @ForAll("validSkus") String sku,
    @ForAll("validPrices") BigDecimal price
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> new OrderLine(sku, 0, price)
    );
}
~~~

With multiple rules, create a provider for each error class:

- Null or empty SKU.
- Zero or negative quantity.
- Negative price.
- Price exceeding allowed scale.
- Non-existent customer.
- Empty line item list if disallowed.

This helps the test pinpoint which rule failed and avoids having the assertion satisfied by a different validation error occurring earlier.

## 11. What Is Shrinking?

When a property-based test finds an input that causes the property to fail, the framework typically tries to generate smaller inputs that still trigger the failure. That process is called **shrinking**.

For example, a total-calculation bug only appears on an order with 18 lines, a long SKU, large quantities, and multiple decimal values. After shrinking, the framework might find a shorter case such as:

- Only 2 line items left.
- Quantities reduced to 1 and 2.
- Shortened SKU.
- Smaller monetary amounts.
- Several fields reset to default values.

A small input helps developers recognize the root cause, such as a bug that occurs only when the total has fractional cents or when two lines share the same SKU.

Shrinking is not simply deleting data arbitrarily. The shrunk input must still satisfy the test's generation conditions. If a property only applies to orders with at least one line, the shrinker must not turn it into an empty list and make the test fail because the precondition no longer holds.

## 12. How Does Shrinking Work?

A shrinker typically creates simpler candidates along several dimensions:

- Reducing the number of elements in a collection.
- Moving numeric values closer to 0 or a boundary.
- Shortening strings.
- Dropping optional fields.
- Simplifying nested structures.
- Reducing the number of steps in an operation sequence.
- Replacing complex values with smaller ones.

The framework runs the property on the candidate. If the candidate still fails the same property, the shrinker continues shrinking from that candidate. If it no longer fails, the framework retains the previous input and tries another shrinking direction.

The result is usually a smaller counterexample, not necessarily the absolute smallest across all possible representations. Shrinking is a search guided by the framework's strategy, not a mathematical proof that a unique minimal input has been found.

With jqwik, many data types have built-in shrinkers. When using custom generators, design them so the framework can produce simpler values that remain valid. If a generator uses heavy filtering, shrinking may become inefficient or take many attempts.

## 13. Reading Counterexamples and Saving Seeds

When a property test fails, save:

- The seed or replay token provided by the framework.
- The counterexample after shrinking.
- The property name and test version.
- The code version or commit.
- Relevant environment, JDK, and configuration details.
- Assertion messages and necessary stack traces.

The seed reproduces the framework's data generation sequence. The shrunk counterexample helps readers understand the failing input. Both serve distinct purposes: the seed replays the generation process; the counterexample is the concrete data that exposed the bug.

Do not save only the seed and delete the logs. Framework versions or generator algorithms can change, causing the same seed to no longer produce the exact old input sequence. For important bugs, save the concrete input as well.

## 14. Manual Shrinking with Delta Debugging

Not every bug appears inside a property-based framework. A failure may come from a large JSON file, an HTTP payload, a dataset, or a sequence of events. In such cases, **delta debugging** can reduce the input while preserving the failure condition.

For example, a file containing 200 records crashes a parser. You can:

1. Split the file into two halves.
2. Rerun the test with each half.
3. Keep the half that still triggers the error.
4. Continue splitting that half.
5. When it can no longer be split simply, try removing individual records or small groups of records.
6. Shorten fields or replace complex values with simpler ones.
7. Verify that the final input still reproduces the exact same error.

A frequently cited algorithm is ddmin: partition the input into parts, try removing each part, and repeat until no more parts can be removed while preserving the failure. It finds a minimal subset relative to the strategy and properties of the input, without guaranteeing a global optimum for every structure.

### Example: Shrinking a Sequence of Operations

Suppose a sequence of 12 operations puts an order into an invalid state. You can represent the input as `List<Command>` and try removing slices:

~~~java
List<Command> commands = loadFailingSequence();

while (true) {
    boolean reduced = false;

    for (int index = 0; index < commands.size(); index++) {
        List<Command> candidate = new ArrayList<>(commands);
        candidate.remove(index);

        if (stillReproducesFailure(candidate)) {
            commands = candidate;
            reduced = true;
            break;
        }
    }

    if (!reduced) {
        break;
    }
}
~~~

This illustrates a simple greedy approach, not a full implementation of the ddmin algorithm. For large inputs, try removing groups of elements instead of one element at a time to reduce the number of runs. Each trial must run in a clean environment under deterministic conditions; if the failure is flaky, the shrinker may mistakenly remove a necessary part.

## 15. Shrinking Operation Sequences Must Preserve Dependencies

With sequence data, not every operation can be deleted independently. For example:

1. Create order.
2. Add order line.
3. Submit order.
4. Pay.
5. Ship.

If the "create order" operation is removed, subsequent commands are no longer valid. The shrinker must preserve prerequisite conditions or ensure the reduced sequence remains a valid test.

A good strategy:

- Identify mandatory initialization operations.
- Group dependent operations together.
- Try removing whole blocks first, then shrink individual operations.
- After each reduction, check the scenario's preconditions.
- Preserve failures with the same meaning, not just any exception.

In particular, do not treat a newly introduced `NullPointerException` caused by the shrinker creating a nonsensical sequence as reproducing the same bug. The `stillReproducesFailure` predicate should verify the exact failure type or violated invariant.

## 16. Saving Regression Examples After Shrinking

Once a small counterexample is found, turn it into an explicit regression test. This test should not rely on a generator happening to produce the same data again.

For example, a property test discovered that two lines with the same SKU caused the total quantity to be miscalculated. After shrinking, the counterexample is two `SKU-A` lines with quantities 1 and 2. Save a concrete test:

~~~java
@Test
void sumsQuantitiesForRepeatedSku() {
    Order order = new Order("customer-1");
    order.addLine("SKU-A", 1, new BigDecimal("5.00"));
    order.addLine("SKU-A", 2, new BigDecimal("5.00"));

    assertEquals(3, order.quantityFor("SKU-A"));
}
~~~

A regression test should:

- Use the exact minimal input that reproduced the bug.
- Have a name describing the rule or bug.
- Check an independent expected result.
- Not depend on a random seed.
- Run fast and reliably.
- Stay in the suite alongside ongoing property tests.

Property tests keep exploring many cases; regression tests protect known examples. Both complement each other.

## 17. Organizing a Regression Corpus for Parsers and Complex Data

For parsers, serializers, protocols, or file-processing algorithms, a counterexample might be JSON, XML, a byte sequence, or a small file. You can store them in the test resources directory:

~~~text
src/test/resources/regression/
  parser/
    issue-184-minimal.json
    issue-219-invalid-escape.json
  protocol/
    issue-231-out-of-order.bin
  pricing/
    issue-247-rounding-boundary.json
~~~

Each file should have a test that reads it and verifies behavior. You can add a short manifest including:

- Issue ID or bug description.
- Expected behavior.
- Version where it was discovered.
- Data source: property test, fuzzing, or anonymized production reproduction.
- Constraints or assumptions to maintain.

Do not store tokens, personal information, customer data, or production secrets in the corpus. If real structure must be retained, anonymize it and verify that no personally identifiable data remains.

Do not turn the corpus into a dumping ground for every random input. Keep only counterexamples with regression value, critical boundary samples, and data required to protect the parser/protocol.

## 18. Use Reproducible Seeds Without Relying Solely on Seeds

Randomized tests must record the seed when a failure occurs. With jqwik, the framework provides seed details in the report and supports replay according to the mechanism of the version in use. Check test runner output and your project's jqwik version documentation for the exact replay syntax.

Guidelines:

- Every property test should have a recorded seed or replay capability.
- On CI failure, preserve the logs containing the seed and counterexample.
- Do not immediately change the seed just to make the test green.
- After fixing the bug, add a concrete regression example.
- Multiple seeds can be run in nightly pipelines or dedicated exploration jobs.
- Do not use global generators with shared mutable state across tests.

A fixed seed per run aids reproducibility, though using a single seed forever prevents further exploration of the input space. You can use a stable seed on pull requests and multiple seeds in scheduled jobs; every failure must save both the input and the seed.

## 19. Combinatorial Testing When Many Attributes Interact

An object with multiple attributes can have a huge number of combinations. For example:

- 5 order states.
- 4 customer types.
- 3 payment methods.
- 4 inventory levels.
- 3 promotion types.

The full Cartesian product has 5 × 4 × 3 × 4 × 3 = 720 cases. If each case runs an integration test, the suite can become too slow.

Pairwise testing selects a subset of cases such that every pair of values between any two attributes appears at least once. It does not guarantee catching every three-way or higher interaction bug, yet it can significantly reduce case count when the primary risk lies in pairwise interactions.

Strategy:

1. Identify attributes that can influence one another.
2. Eliminate business-impossible combinations.
3. Choose a pairwise or combinatorial generator.
4. Add explicit tests for high-risk combinations.
5. Use property tests for general invariants.

Do not treat pairwise testing as comprehensive assurance. For financial calculations, authorization, or critical transactions, thoroughly test high-risk business combinations.

## 20. Generating Data Based on a State Model

For objects with a lifecycle, generators need to produce valid states and command sequences. For instance, an order may move from `DRAFT` to `SUBMITTED` and then to `PAID`. Generating arbitrary commands may cause many irrelevant exceptions and fail to test the desired invariants.

You can generate command sequences from a model:

- Choose an initial state.
- Pick only valid commands from that state.
- Apply the command to a simple reference model.
- Apply the same command to the implementation.
- Compare the resulting states and observable events.

This is a form of model-based testing. The generator needs to know valid transitions, while the reference model should remain independent and simpler than the implementation.

A property can verify that after any valid command sequence, an order cannot be both `CANCELLED` and `PAID`, or that quantities remain non-negative. For invalid sequences, tests verify that commands are rejected and state remains intact per the contract.

## 21. Avoid Generators That Slow Tests or Hinder Diagnosis

A good generator does not have to build the most complex object possible. Common problems include:

- Overusing filters so the framework discards too many samples.
- Generating overly large lists that make each try slow.
- Generators depending on global randomness or state from other tests.
- Unnamed/unlabeled data that makes counterexamples hard to read.
- Shrinking producing inputs that violate preconditions.
- Creating objects via reflection or bypassing constructors/invariants.
- Changing all attributes at once so it is unclear which field caused the failure.

Improve by:

- Building valid generators directly from each value domain.
- Bounding data sizes appropriately.
- Generating each attribute purposefully and then combining them.
- Using records or data classes so counterexamples are readable.
- Separating valid and invalid generators.
- Defining clear preconditions.
- Creating dedicated generators for important structures.
- Keeping a few fixed examples for known boundaries and bugs.

If a generator contains significant logic, write tests for the generator itself: every generated value must satisfy the expected invariants.

## 22. Evaluating Generator Quality

Generators also need verification. A generator might accidentally produce only one value, skip boundaries, or generate skewed data.

Evaluate:

- Are all important value classes generated?
- Are proportions of empty, small, large, and near-boundary data reasonable?
- Do all states and enum values appear?
- Are relationships such as unique IDs or foreign keys preserved?
- Does shrinking reduce size without breaking preconditions?
- Are counterexamples readable and savable as fixtures?
- Does time per try fit within the test budget?

You can use framework statistics or labels to inspect distributions. If 500 tries result in 95% single-element lists, the generator is not adequately exploring multi-element cases. Adjust the distribution or write a separate property for long lists.

Do not evaluate a generator solely by try count. Quality also depends on the data domain, distribution, and shrinkability.

## 23. Integrating Property Tests and Regression Tests in CI

One way to structure the pipeline:

| Stage | Test Type | Goal |
|---|---|---|
| Local/PR | Unit and regression examples | Fast feedback, guard known bugs |
| PR | Property tests with moderate try count and replayable seed | Explore additional inputs |
| Main branch | Broader property tests | Increase input coverage |
| Nightly | Multiple seeds, fuzzing, or combinatorial tests | Discover rare bugs |
| Release | Regression corpus and critical integration tests | Guard discovered cases |

Not every project needs multiple pipelines. Choose try counts according to runtime and risk level. If property tests run slowly, run a small stable set on PRs and a broader set on a schedule, while still treating failures from scheduled jobs as real bugs.

Every failure must preserve logs, seed, counterexample, commit, and environment. Simply sending a "property failed" notification without replay data wastes the team's time trying to reproduce it.

## 24. TDD Workflow from Generated Data to Regression Example

A practical workflow:

1. **Identify invariants or behavior.** Clearly write what must hold for every input in the domain.
2. **Create fixed and boundary examples.** Protect business-meaningful scenarios.
3. **Design valid generators.** Produce data satisfying structure and invariants.
4. **Write property tests.** Run across many inputs and observe Red if the implementation is faulty.
5. **Record the seed and counterexample.** Do not discard the concrete failing data.
6. **Shrink the input.** Use a shrinker or delta debugging to strip out unnecessary parts.
7. **Verify the minimal failure.** Rerun the counterexample and ensure it is still the same failure.
8. **Write an explicit regression test.** Save the small input and independent expected result.
9. **Fix implementation via Red–Green.** Run both regression tests and property tests.
10. **Refactor generator/tests.** Keep data clear, stable, and replayable.
11. **Curate the corpus selectively.** Keep useful counterexamples, not all random data.
12. **Monitor CI.** Ensure future failures retain full reproduction info.

~~~mermaid
flowchart TD
    A["Identify invariants"] --> B["Create fixed and boundary examples"]
    B --> C["Design structured generator"]
    C --> D["Run property test"]
    D --> E{"Counterexample found?"}
    E -- "No" --> F["Expand distribution or try count"]
    F --> D
    E -- "Yes" --> G["Save seed and failing input"]
    G --> H["Shrinking or delta debugging"]
    H --> I["Verify minimal failure"]
    I --> J["Save regression test/corpus"]
    J --> K["Fix code: Green"]
    K --> L["Refactor and rerun suite"]
~~~

## 25. Common Mistakes

**Using only random data.** Critical boundaries may rarely appear. Keep fixed tests for boundary values and business rules.

**Not saving seeds or counterexamples.** Failures are hard to reproduce. Save both the seed and shrunk data.

**Saving only the seed.** Generator or framework version updates can prevent a seed from regenerating the exact same input. Save concrete counterexamples for important bugs.

**Generator unintentionally producing invalid data.** Properties fail due to broken preconditions. Separate valid and invalid generators, and test generator invariants.

**Overusing filters.** Many samples get discarded and shrinking performs poorly. Generate directly from the desired domain or apply controlled mutations to valid data.

**Assuming the shrinker always finds the absolute minimal input.** Shrinking is a heuristic search. Verify the counterexample and shrink further manually if needed.

**Keeping every counterexample in the corpus.** The corpus bloats and slows down. Store only inputs representing bugs, key boundaries, or valuable regressions.

**Shrinking losing the root cause.** A smaller input produces a different failure. Check the exact predicate or violated invariant.

**Using pairwise for all risks.** Three-way or higher interactions can be missed. Add tests for high-risk combinations.

**Property tests repeating the implementation.** Both share the same flawed logic. Define invariants or oracles independently.

**Not testing generators.** A generator might skip critical data classes. Monitor distributions and verify generated invariants.

**Using un-anonymized production data.** The corpus could store sensitive info. Generate synthetic data or anonymize before committing.

## 26. Checklist for Data Generation, Shrinking, and Regression

Before finishing a change, verify:

- [ ] Data domains and invariants are defined.
- [ ] Fixed examples protect key business scenarios.
- [ ] Boundary values have explicit tests.
- [ ] Valid generators produce structurally valid data.
- [ ] Invalid generators intentionally violate one rule at a time.
- [ ] Test data factories/builders do not obscure important inputs.
- [ ] Properties express invariants independent of the implementation.
- [ ] Generator distributions cover small, large, empty, and near-boundary values.
- [ ] Seeds and counterexamples are saved when a property fails.
- [ ] Shrinking preserves preconditions and the same failure type.
- [ ] Delta debugging is used when inputs are large or lack an appropriate shrinker.
- [ ] Minimal counterexamples are verified by rerunning.
- [ ] Significant bugs have explicit regression tests or corpus entries.
- [ ] Pairwise/combinatorial tests are used only within appropriate scope.
- [ ] Data stored in the corpus contains no sensitive information.
- [ ] CI stores sufficient seed, input, commit, and environment data for replay.
- [ ] Generators are verified for distribution and shrinkability.

Data generation uncovers inputs that handwritten tests easily miss; shrinking turns complex failures into understandable examples; regression examples preserve lessons learned after bugs are fixed. Combine fixed data, structured generators, and property-based testing. When a failure occurs, save the seed alongside the counterexample, shrink while preserving the exact error condition, and turn the result into a regression test with a clear name and expected outcome. That way, each discovered bug not only fixes the current implementation but also expands the test suite's protection in subsequent Red–Green–Refactor cycles.
