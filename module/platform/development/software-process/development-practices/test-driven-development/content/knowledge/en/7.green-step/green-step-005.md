# Choosing Direct Implementation When the Solution Is Already Clear

In the Green step of Test-Driven Development (TDD), the goal is to make a failing test pass with the simplest code that satisfies the described behavior. When the business rule and calculation are already clear, a developer can implement them directly using a short expression, conditional, or loop. There is no need to create additional classes, interfaces, or extension mechanisms when the current case does not require them.

Direct implementation does not mean skipping the Red step or writing an entire feature speculatively. First, a test must describe the behavior and fail for the right reason. Then, just enough code is added to satisfy the test. When the next case shows a new need, the design is extended or refactored based on concrete evidence.

## 1. When Is the Solution Clear Enough for Direct Implementation?

Direct implementation can be chosen when the team already understands the inputs, processing rules, and expected outcomes, and the current solution does not require a complex structure.

Common signs:

- The rule can be expressed with a single calculation or a few clear conditions.
- The necessary data is already available in the object or passed via parameters.
- The behavior does not depend on external services, distributed state, or multi-step workflows.
- The test case has a concrete expected result that can be determined independently of production code.
- Sufficient code can be written in a small, readable, and testable change.

For example, a shipping policy states that orders with a subtotal of 500,000 VND or more receive free shipping; orders below the threshold pay 30,000 VND. If that is the entire confirmed rule, an `if` statement or conditional operator is enough to implement it.

Conversely, if the policy also depends on region, weight, carrier, promotions, time of day, or customer status, the solution is not yet clear enough to fit into a single expression. The team needs to clarify the rules or pick a smaller slice before implementing.

## 2. Principles of the Green Step

A good Green implementation needs to meet three principles.

### Solve Only the Behavior Under Test

Read the current test and identify exactly what it asks for. If the test only checks the shipping fee for an order below the threshold, the code needs to compute that case accurately. There is no need to proactively add multi-tier fee configuration, a regional zoning system, or a generic policy engine if no test case asks for it yet.

This does not encourage sloppy code. The code still needs to be correct, understandable, and aligned with project conventions. The main point is to avoid implementing capabilities that have no evidence from requirements or tests.

### Prefer Clear Expression

Short code is not always simple code. An expression with nested operators can be harder to read than an `if` statement. Choose a way that lets others understand the rule without having to decode it.

For example, the following two ways have the same meaning:

~~~java
return subtotal >= 500_000 ? 0 : 30_000;
~~~

~~~java
if (subtotal >= 500_000) {
    return 0;
}
return 30_000;
~~~

For a simple condition, both are appropriate. If there are multiple branches or conditions that need explanation, an `if` statement is usually easier to extend and debug.

### Do Not Design Ahead for Unseen Variants

A configuration class, strategy interface, or factory can be helpful when there truly are multiple interchangeable policies. But if there is currently only one stable rule, those abstractions can increase the number of components to understand and maintain.

Keep the design small, observe subsequent cases, and extract abstractions when multiple behaviors or responsibilities genuinely need to be separated.

## 3. Example: Calculating Threshold-Based Shipping Fee

Suppose the confirmed requirement is:

- Order subtotal of 500,000 VND or more: shipping fee is 0.
- Order subtotal below 500,000 VND: shipping fee is 30,000 VND.
- The currency unit is represented as integer Vietnamese dong.
- The current problem considers only the subtotal, not region or weight yet.

An initial test case list can include:

| ID | Order subtotal | Expected shipping fee | Purpose |
|---|---:|---:|---|
| T1 | 300,000 | 30,000 | Verify the below-threshold branch |
| T2 | 500,000 | 0 | Verify the exact threshold value |
| T3 | 700,000 | 0 | Verify the above-threshold branch |
| T4 | 499,999 | 30,000 | Check the value just below the threshold |

T1 is a suitable first case: it only needs one input value, one call, and one result. It forces the system to provide fee calculation behavior for an order below the threshold. The remaining cases verify the boundary and the free-shipping branch.

## 4. Write the Test First and Confirm Red

Create a test class using JUnit Jupiter. The example below assumes the source code belongs to package `com.example`:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        long fee = calculator.calculate(300_000);

        assertEquals(30_000, fee);
    }
}
~~~

At the start, the `ShippingFeeCalculator` class may not exist yet. Create the minimal skeleton so the test compiles and executes:

~~~java
package com.example;

public final class ShippingFeeCalculator {

    public long calculate(long subtotal) {
        return 0;
    }
}
~~~

Run the test using the project's wrapper. JUnit must discover the test method and report a failure because the actual fee is 0 while expected is 30,000. This is a meaningful Red: the test ran, the assertion was evaluated, and the behavior is not yet satisfied.

If the build reports no tests found, missing JUnit, or fails to compile due to JDK configuration, that is an environment error. Fix the configuration before treating the result as Red.

## 5. Implement Directly to Reach Green

Because the current rule has only one threshold and two fee levels, a direct implementation is sufficient:

~~~java
package com.example;

public final class ShippingFeeCalculator {

    public long calculate(long subtotal) {
        if (subtotal >= 500_000) {
            return 0;
        }

        return 30_000;
    }
}
~~~

Re-run the test. When the result is 30,000 and the test turns Green, the implementation satisfies T1.

Notice that the code contains only the rule needed to handle the tested behavior. There is no need yet for a `ShippingPolicy` interface, a `FreeShippingRule` class, or a configuration list. If multiple policies appear later, the team can re-evaluate the structure using new test cases.

## 6. Add Next Cases to Verify Boundaries

After T1, select T2 to verify that an order equal to the threshold receives free shipping:

~~~java
@Test
void waivesFeeAtFreeShippingThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    long fee = calculator.calculate(500_000);

    assertEquals(0, fee);
}
~~~

With the current implementation, this test should turn Green right away. This is a normal outcome: the new case confirms another part of the contract that the conditional statement already satisfies.

Next, add T4 to verify the value just below the threshold:

~~~java
@Test
void chargesStandardFeeOneUnitBelowThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    long fee = calculator.calculate(499_999);

    assertEquals(30_000, fee);
}
~~~

Case T3 checks above the threshold:

~~~java
@Test
void waivesFeeAboveFreeShippingThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    long fee = calculator.calculate(700_000);

    assertEquals(0, fee);
}
~~~

If all cases pass, the direct implementation satisfies all listed scenarios. There is no need to refactor just to produce a change. Refactoring is meaningful when there is duplication, unclear naming, mixed responsibilities, or when a new case reveals that the current structure is hard to extend.

## 7. When Should You Stop Direct Implementation and Revisit the Design?

An initially simple rule can grow as new requirements emerge. For example, shipping fees may vary by region or weight. When that happens, avoid continuing to add multiple conditional operators into the same method if they make the control flow hard to understand.

Revisit the design when one or more of these signs appear:

- Multiple independent business branches need to be configured or swapped.
- The same rule is duplicated across multiple places.
- The method starts receiving many parameters belonging to different concepts.
- A branch needs to access external services or data.
- Small changes repeatedly break unrelated branches.
- Tests have to set up too much state just to verify a single rule.

At that point, continue TDD with a test describing the new rule. The new test will show which abstraction or boundary is truly needed. After the test turns Green, refactor to group related rules, give clear names, and eliminate duplication.

### Example When the Policy Evolves

Suppose the product adds a regional policy:

| Region | Below threshold | At or above threshold |
|---|---:|---:|
| Urban | 20,000 | 0 |
| Suburban | 35,000 | 0 |

Now the method needs to know the region. You can start with a test for a suburban fee below the threshold, and only then decide whether to extract `ShippingPolicy`. If the number of regions and rules grows, a policy object can help group data and behavior. If there are only two stable cases, a clear branch can still suffice.

Do not choose an abstraction simply because you can imagine adding more regions in the future. Let confirmed needs and concrete tests guide the decision.

## 8. Distinguishing Direct Implementation from Hardcoding Results

Direct implementation does not mean returning the exact constant for one specific test.

The following example makes test T1 green but does not implement the rule:

~~~java
public long calculate(long subtotal) {
    return 30_000;
}
~~~

This code always charges 30,000, even for orders meeting the threshold. It only matches T1's data and fails to satisfy the stated general contract.

A proper Green implementation must express the requested rule:

~~~java
public long calculate(long subtotal) {
    return subtotal >= 500_000 ? 0 : 30_000;
}
~~~

This is still direct implementation because the rule has two clear branches and the code directly expresses the business condition. It is not hardcoding a result for a single input.

When there is only one test, it is easy to write code just enough to make that test green while ignoring the broader confirmed rule. Therefore, before implementing, read the requirements and the test list to understand the scope of the current behavior. Each cycle only needs to implement a small slice, but that slice must be true to the contract.

## 9. Common Mistakes in the Green Step

**Writing premature abstractions.** Creating interfaces, factories, and configuration systems for a simple rule increases the cost of understanding the code. Only separate them when there are multiple behaviors or responsibilities that need independent management.

**Using a constant to turn a single case green.** Returning the exact expected value for the current input does not prove the general rule. Implement the agreed condition and add the next case to test the remaining branch.

**Skipping boundary values.** A test below the threshold does not verify the equal-to-threshold condition. Add cases at the threshold and immediately below or above the threshold when the rule depends on boundaries.

**Cramming multiple conditions into a hard-to-read expression.** Fewer lines of code are not necessarily easier to understand. Use `if` or extract methods when conditions carry multiple business meanings.

**Adding unspecified error handling.** Do not invent rules for negative values, `null`, or unusual data if the requirements do not state them clearly. Clarify the contract and write a test before deciding how to handle them.

**Continuing to expand a method after its responsibility has changed.** When multiple policies or dependencies appear, add a new test and consider splitting the design instead of appending unrelated branches.

**Refactoring while tests are not green.** First achieve Green for the current behavior. Only then change the structure and re-run all related tests to ensure behavior has not changed.

## 10. Direct Implementation Decision Checklist

Before writing Green code, ask yourself:

1. Is the business rule for the current case clear and confirmed?
2. Is the expected result determined independently of the implementation?
3. Can the behavior be satisfied with a single calculation or a few readable conditions?
4. Does the direct code solve the rule rather than just returning a constant for test data?
5. Are unrequested abstractions or configurations being added without real need?
6. Has the test run Red because of the exact missing behavior?
7. Which follow-up cases are needed to verify boundaries and remaining branches?
8. As requirements expand, what signs indicate it is time to split responsibilities or refactor?

If the rule is clear and the solution is simple, implement it directly with readable code to reach Green. Re-run tests, then add subsequent cases one by one and refactor when there is a concrete reason. This keeps the feedback loop short, avoids unnecessary design, and allows software structure to grow along with the actual behavior TDD is verifying.
