# Avoiding Adding Unneeded Behavior or Abstraction Layers

In Test-Driven Development (TDD), the **Green** step requires writing just enough code for the Red test to turn green. "Just enough" means implementing the full specified behavior, keeping old behaviors accurate, and resolving the case the test describes. It is not an invitation to build features that might be needed in the future, create generic frameworks, or add multiple layers just to make code look flexible.

Keeping the Green scope small speeds up the feedback loop and clarifies the relationship between requirements and written code. When adding only what has evidence from tests or the current contract, teams easily understand why each branch exists, spot errors quickly, and defer architectural decisions until more information is available.

However, minimal code does not mean patched-together code. A fixed returned constant can make an isolated test green yet fail to satisfy other known behaviors. The goal is **the simplest solution that remains accurate for all current requirements**, not the shortest solution at any cost.

## 1. What Must Green Achieve?

Once the Red test is confirmed, implement the behavior according to these criteria:

- The new test turns green because the business result is accurate.
- Related existing tests stay green; the change does not break the existing contract.
- Code handles only rules belonging to the defined scope.
- The structure is clear enough for others to read and modify, without adding intermediate layers without reason.
- Do not ignore errors, weaken assertions, or alter tests just to hide wrong behavior.

Green is usually a short implementation step. After tests pass, the Refactor step is where organization, naming, and structure are improved while preserving behavior. If you spot a better design opportunity while writing code, note it down and evaluate it after the test suite is green; do not mix unnecessary changes into the same step.

## 2. Example: Adding a Free-Shipping Rule

Suppose the system currently charges a standard shipping fee of 30,000 VND for every order. A new confirmed requirement states that orders with a subtotal of 500,000 VND or more receive free shipping. A Red test has been written for the exact threshold value:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void waivesShippingAtFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(0L, calculator.calculate(500_000L));
    }
}
```

Current code:

```java
final class ShippingFeeCalculator {
    long calculate(long subtotal) {
        return 30_000L;
    }
}
```

A small change satisfying the new rule is adding the threshold condition:

```java
final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    long calculate(long subtotal) {
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0L;
        }

        return STANDARD_FEE;
    }
}
```

This solution expresses the exact two branches needed: meet the threshold and get free shipping; below the threshold, keep the standard fee. It does not need a `ShippingPolicyEngine`, an interface per fee type, a strategy factory, or a configuration system if the product currently has only one such rule.

To protect the old behavior, keep a test below the threshold as well:

```java
@Test
void chargesStandardFeeBelowFreeShippingThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(30_000L, calculator.calculate(499_999L));
}
```

Both tests together define the boundary of the rule. If there were only a free-shipping test at the threshold, an implementation returning `0` for every order could also make that test pass. The below-threshold test prevents this misinterpretation. If the requirements explicitly state that negative data must be rejected, a corresponding test and handling are needed; if requirements have not mentioned it yet, clarify before extending the contract on your own.

## 3. Simplest Does Not Mean Wrong Hardcoding

In TDD, you can start with a constant result to prove a test can detect behavior. Then, when adding a second test with a different condition, the code is generalized just enough to satisfy both. This is how tests guide rule formation.

For instance, if the first test only asks for free shipping at 500,000 VND, returning `0` can make the test green. But if the below-threshold test already exists or is part of the requirement, returning `0` for all inputs is wrong. Green must consider the entire current behavior, not just a newly added assertion.

Distinguish three situations:

| Implementation approach | Assessment | Reason |
|---|---|---|
| Returning `0` for all orders even though the rule only waives fees from the threshold upward | Unacceptable | Breaks existing behavior below the threshold. |
| Adding `subtotal >= threshold` and keeping the old fee in the other branch | Acceptable if aligned with all known requirements | Solves the exact two required cases. |
| Building a multi-policy engine configurable by region, customer, and campaign despite no requirement | Out of scope | Creates ungrounded behavior and structure. |

A good Green implementation must be general enough to be accurate for defined cases, without guessing unrequested variants.

## 4. Do Not Invent Business Rules

While writing code, many plausible scenarios may come to mind: negative orders, VIP customers getting free shipping at a lower threshold, fees varying by province, free shipping on weekends, or usage caps on promotions. These possibilities may become future requirements, but they do not automatically become behaviors of the current feature.

Before adding a branch, ask:

1. Is there a requirement, business decision, or test confirming this rule?
2. Does any current caller or flow need this behavior?
3. If omitted, does it violate the contract or break a known scenario?
4. If added, does it introduce changes that users or other systems must handle?

If there is no basis, record the idea in the backlog or discuss with the requirement owner. Do not turn assumptions into production behavior by adding unverified branches.

For example, the requirement "orders from 500,000 VND get free shipping" does not yet define how to handle orders with negative subtotals. Do not invent multiple rules, error codes, and exception types just because you think all negative values should be rejected. Check existing input validation rules or clarify with business owners. Once agreed, write a test for that behavior and only then implement it.

## 5. Avoid Creating Abstraction Layers Before There Is Need

Abstraction layers, interfaces, factories, strategies, and internal frameworks all carry costs: readers must understand extra concepts, data paths grow longer, and debugging can become harder. They add value when solving a real problem such as multiple interchangeable implementations, dependency boundaries needing isolation, or a recurring rule with stable semantics.

For a simple shipping fee rule, classes like these can be excessive:

```java
interface ShippingFeeStrategy {
    long calculate(long subtotal);
}

final class FreeShippingStrategy implements ShippingFeeStrategy {
    public long calculate(long subtotal) {
        return 0L;
    }
}

final class StandardShippingStrategy implements ShippingFeeStrategy {
    public long calculate(long subtotal) {
        return 30_000L;
    }
}

final class ShippingFeeStrategyFactory {
    ShippingFeeStrategy forSubtotal(long subtotal) {
        return subtotal >= 500_000L
            ? new FreeShippingStrategy()
            : new StandardShippingStrategy();
    }
}
```

When there are only two fixed branches and a single call site, adding many classes forces readers to jump across multiple files to understand one simple condition. A method with a clear conditional is usually easier to read and edit.

When does an abstraction start becoming useful?

- Multiple implementations are genuinely selected by configuration or environment.
- Multiple components need to share the same contract and swapping implementations is a real requirement.
- A recurring rule has stabilized in meaning and changes to it must be applied consistently.
- An external dependency needs to be isolated to test logic without calling the real system.
- Differences between variants are clear and tested, rather than merely predicted.

There is no fixed number of repetitions before abstracting. Two similar code snippets might just be coincidence; two slightly different snippets might belong to the same concept. Abstract based on meaning and reasons to change, not merely line similarity.

## 6. Do Not Create Interfaces Just to Mock Everything

A common misconception is that every class needs an interface for unit testing. If an object contains pure logic, has no side effects, and is easy to instantiate, it can be used directly in tests. An interface makes sense when creating a boundary for a replaceable dependency, such as a repository, payment gateway, time service, or notification sender.

For example, an ordering service needs to call an external payment gateway. This is a reasonable boundary:

```java
interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountVnd);
}

final class OrderService {
    private final PaymentGateway payments;

    OrderService(PaymentGateway payments) {
        this.payments = payments;
    }

    PaymentReceipt pay(String customerId, long amountVnd) {
        return payments.charge(customerId, amountVnd);
    }
}
```

In a unit test, a stub or fake can be passed to control the response. The interface exists because the system has an external dependency that needs replacement and control. Conversely, creating a `ShippingFeeCalculator` interface just to mock a simple calculation may yield no benefit.

Dependency injection should also reflect real dependencies. You do not need a constructor with ten parameters just so everything can be swapped in tests. Inject the collaborators the component genuinely needs, at meaningful boundaries.

## 7. Do Not Build Configuration for Options That Do Not Exist Yet

A small change can be inflated into a generic configuration system:

- Adding a YAML file to store the free-shipping threshold even though there is only one fixed threshold.
- Adding an enum for multiple policy types not yet supported by the product.
- Adding feature toggle flags with no caller needing to control them.
- Adding a builder or factory for an object that only has one valid way to be constructed.
- Adding a plugin registry to load nonexistent strategies.

These mechanisms multiply the states and configuration combinations that must be tested. They also raise operational questions: what is the default value, how is misconfiguration handled, who has permission to change it, and how is version compatibility maintained?

If the current requirement has one fixed threshold, a clearly named constant suffices. If the product later requires thresholds varying by market and managed via configuration, only then design how configuration is passed, validated, and tested across variants. Let real demand drive flexibility.

## 8. Avoid Adding Redundant Defensive Checks

Green code needs to protect contracts at appropriate boundaries, but should not repeat every check across every layer. If `PlaceOrderRequest` already guarantees the cart ID is non-blank at creation time, an internal component receiving that exact request type can rely on the established invariant, unless it crosses a different trust boundary.

For example, if every caller must construct the request through a validated constructor, re-checking the same condition in every helper method lengthens code and scatters the rule. Conversely, data arriving from HTTP, message queues, or external files still needs validation at the ingress boundary because that is where data is untrusted.

Place checks where responsibility for protecting the invariant lives:

- Validate syntax and required fields at data ingress boundaries.
- Enforce domain rules in the component that owns that rule.
- Use database constraints for invariants needing protection against concurrency or multiple processes.
- Do not rely on UI validation to protect server-side data.

Do not omit necessary checks just to shorten code. Nor should you duplicate checks across every layer without addressing any additional risk.

## 9. Using Tests to Expand the Solution Incrementally

When a new behavior is discovered, add a test expressing the new need before expanding the code. If the new test makes logic complex, only then evaluate suitable abstractions or structures.

For example, shipping fees initially have one fixed threshold. Later, the product receives a confirmed requirement: member customers get free shipping from 300,000 VND, while regular customers get it from 500,000 VND. Add tests for both customer types and boundary values. When multiple rules appear together, an injected policy or configuration object may become helpful.

A controlled growth path:

1. Test for regular customers at the current threshold.
2. Test for member customers with the newly confirmed threshold.
3. Test below and at the threshold for each customer type.
4. Implement the smallest condition satisfying the tests.
5. If branches begin duplicating or need to change independently, refactor into an abstraction named after the business policy.

There is no need to build a customer model, membership tier system, promotion rule engine, or campaign engine upfront if the requirement only has two thresholds. You can start with a small structure and refactor when real variants emerge.

## 10. Refactoring After Green Without Changing Behavior

Once related tests are all green, consider improving the code. Refactoring may include:

- Naming constants and variables after their business meaning.
- Removing duplication when the same rule is implemented multiple times.
- Splitting methods when there are multiple independent responsibilities.
- Grouping data that shares meaning into an appropriate type.
- Introducing abstractions when there are multiple real implementations or a clear dependency boundary.
- Removing branches, interfaces, or parameters that have become unnecessary.

After each structural change, re-run tests to confirm behavior is unchanged. If refactoring requires changing business results, it is no longer pure refactoring; write or update a test to describe the behavior change first.

Do not try to refactor everything right after a single test. If the code is already clear, has few branches, and has no significant duplication, keeping the structure as-is is also a reasonable decision. Refactoring aims to reduce the cost of understanding and changing code, not to increase the pattern count.

## 11. Signs of Overdoing It in the Green Step

Review your scope if you notice any of these signs:

- A simple requirement generates multiple interfaces, factories, builders, and classes that merely forward calls.
- Code supports multiple modes, strategies, or configurations that no caller uses yet.
- Many branches handle unconfirmed assumptions.
- A new test forces preparing too many objects just to invoke one small behavior.
- A small change triggers updates across many files unrelated to the contract.
- Class and abstraction names describe generic technical patterns rather than business concepts.
- Code checks the same condition across multiple layers without guarding any additional boundary.

These signs do not automatically prove a design is wrong. Ask which behavior each class or branch protects, who needs to use it, and which test proves it necessary. If there is no concrete answer, that part probably should not be added to the current Green step.

## 12. Misconceptions to Avoid

| Misconception | Appropriate understanding |
|---|---|
| Green means writing the fewest lines possible. | Green means the simplest solution that fully satisfies defined behaviors. |
| Only the new test needs to turn green. | Old tests and the existing contract must stay accurate. |
| You can hardcode any result as long as the current test passes. | All current tests and requirements must be considered; tests must suffice to distinguish related behaviors. |
| Every class needs an interface for mocking. | Create replaceable boundaries only when there are real dependencies or needs. |
| The more general the abstraction, the better. | Abstractions should represent a stable concept and reduce change cost. |
| Validation is forbidden in Green. | Add validation when the contract or tests require it; avoid inventing rules or repeating checks unnecessarily. |
| Refactoring must happen after every test. | Refactor when structure has issues worth solving; clear code can stay as-is. |

## 13. Checklist for Keeping Green Just Enough

Before moving to Refactor or finishing the change, ask yourself:

- [ ] Does the new code accurately satisfy the behavior of the Red test?
- [ ] Do related existing tests stay green and protect old behavior?
- [ ] Was any branch or rule added without a confirming requirement or test?
- [ ] Was any interface, factory, builder, or framework created solely to anticipate future needs?
- [ ] Are injected dependencies genuinely needed collaborators or boundaries?
- [ ] Is validation placed at the right boundary without pointless duplication?
- [ ] Is the code clear enough for others to understand without adding extra abstraction layers?
- [ ] If expansion is needed later, can a new test be added and refactored based on evidence?

In TDD, Green is a commitment that the code satisfies requested behaviors with a simple, understandable structure. Avoiding unneeded features or abstractions helps teams keep changes small, reduce the number of states to test, and defer under-informed decisions. When a new requirement arises, a new test provides the basis to expand code in a controlled manner.
