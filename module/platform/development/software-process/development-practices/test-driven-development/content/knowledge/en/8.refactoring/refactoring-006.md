# Choosing When to Generalize from Existing Examples

In Test-Driven Development (TDD), teams usually start with a concrete example: one rule, one input, and one expected result. As new examples appear, some duplicated code snippets may emerge. The question then is: **do we understand enough to create a shared concept yet, or is the current similarity merely syntactic coincidence?**

Generalization is creating a common structure or rule to represent multiple concrete cases. It is a design decision during Refactor. Doing it too early can create an abstraction based on unverified assumptions; doing it too late can cause the same business rule to be copied and changed out of sync. The goal is to pick the moment when existing examples reveal what is genuinely stable and what needs to vary.

## 1. What Does Generalization Mean in TDD?

Suppose a system has three discount policies for three customer groups. Initially, each policy may be implemented directly according to its specific requirement. After seeing more examples, the team notices all three follow the same rule: if the order total reaches a threshold, deduct a percentage of the entire order total; if it has not reached the threshold, deduct nothing.

Generalization can express the shared rule with a component accepting the threshold and percentage as parameters. Differences between customers are represented by configuration data, while the shared behavior is written once.

A good abstraction should make clear:

- **Shared concept:** Which business rule is genuinely shared?
- **Points of variation:** Which values or policies differ across examples?
- **Applicability conditions:** Do the cases share the same meaning and the same boundary rules?
- **Contract:** Can all cases using the abstraction accept the same handling of inputs, outputs, and errors?

Generalization is not simply replacing several similar snippets with one function taking many parameters. It must reflect a meaningful concept in the business domain or technical design.

## 2. Why Shouldn't We Generalize Too Early?

A single first example only proves one concrete case needs to work. It rarely reveals the boundaries of the rule, exception cases, or future dimensions of change.

If you abstract right from the first example, the team may:

- Add parameters and configuration flags for cases that do not yet exist.
- Name the abstraction after an unconfirmed generic assumption.
- Create interfaces, factories, hierarchies, or mini-frameworks just to support one implementation.
- Make code harder to understand because readers must trace through multiple layers to find a simple rule.
- Make new requirements harder to meet because the initial abstraction locked the team into the wrong model.

The **YAGNI (You Aren't Gonna Need It)** principle reminds teams to build capability only when there is a real need. In TDD, let examples and tests drive the design. That does not mean waiting until code is heavily duplicated; it means having clear enough evidence before choosing a shared structure.

### Rule of Three

A commonly used heuristic is:

1. **First time:** Write a simple solution for the concrete case. No need to look for a general abstraction yet.
2. **Second time:** When encountering a similar case, compare it with the first. A little duplication can be tolerated to clearly understand similarities and differences.
3. **Third time:** When encountering another case of the same form, consider extracting the shared rule because you now have multiple examples to compare.

The Rule of Three is a suggestion to defer the decision, not a rigid law requiring waiting strictly for three instances. If two examples already clearly prove a shared rule with the same meaning and copying creates risk, you can generalize sooner. Conversely, three snippets that look alike in form can still represent three different concepts.

## 3. Example: Developing Discount Policies from Concrete Cases

Suppose requirements have confirmed three policies:

| Customer Group | Condition | Discount Amount |
|---|---|---:|
| GOLD | Orders from 1,000,000 VND | 10% of order total |
| SILVER | Orders from 2,000,000 VND | 5% of order total |
| PARTNER | Orders from 500,000 VND | 8% of order total |

In this example, every policy uses the same calculation basis (order total), the same threshold comparison (greater than or equal to), the same rule rejecting negative totals, and the same rounding down to the smallest whole currency unit. Those conditions are business assumptions confirmed for this lesson.

### First Example: Implementing Exactly One Policy

For the GOLD policy, a direct implementation could be:

```java
public final class GoldDiscount {
    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < 1_000_000L) {
            return 0L;
        }
        return orderTotal / 10;
    }
}
```

This is a readable approach for a simple rule. Write tests for below-threshold, at-threshold, and above-threshold cases. There is no need to create `DiscountStrategy`, `DiscountFactory`, or a generic configuration structure when no second case has yet demonstrated the need.

### Second Example: Identifying Similarities and Differences

When the SILVER policy arrives, it can be implemented separately:

```java
public final class SilverDiscount {
    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < 2_000_000L) {
            return 0L;
        }
        return orderTotal / 20;
    }
}
```

Both classes share the same structure while differing in threshold and rate. This is a signal to examine, not yet sufficient evidence to abstract every discount policy. Compare the meaning of each part:

- Both reject negative order totals.
- Both use an inclusive threshold including values equal to the threshold.
- Both compute the percentage over the entire order total.
- Both round down to the smallest whole currency unit.
- Only the threshold and percentage vary.

If these points hold according to requirements, we have identified a clearer general rule: "deduct a fixed percentage when the order total reaches a threshold." If another policy calculates the discount only on the amount exceeding the threshold, has a maximum discount cap, or combines multiple conditions, it no longer shares the same contract even if the code looks similar at a glance.

### Third Example: Testing the General Rule with One More Case

The PARTNER policy adds a third example. If it also follows the exact rule stated above, we have stronger evidence that threshold and percentage are parameters of the same concept. At this point, the abstraction can be extracted.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class ThresholdPercentageDiscount {
    private final long minimumOrderTotal;
    private final int percentage;

    public ThresholdPercentageDiscount(long minimumOrderTotal, int percentage) {
        if (minimumOrderTotal < 0) {
            throw new IllegalArgumentException("Threshold cannot be negative");
        }
        if (percentage < 0 || percentage > 100) {
            throw new IllegalArgumentException("Percentage must be from 0 to 100");
        }
        this.minimumOrderTotal = minimumOrderTotal;
        this.percentage = percentage;
    }

    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < minimumOrderTotal) {
            return 0L;
        }

        return BigDecimal.valueOf(orderTotal)
            .multiply(BigDecimal.valueOf(percentage))
            .divide(BigDecimal.valueOf(100), 0, RoundingMode.DOWN)
            .longValueExact();
    }
}
```

Specific policies can be instantiated with parameters:

```java
var gold = new ThresholdPercentageDiscount(1_000_000L, 10);
var silver = new ThresholdPercentageDiscount(2_000_000L, 5);
var partner = new ThresholdPercentageDiscount(500_000L, 8);
```

This abstraction clearly expresses the shared part and moves the points of variation into the constructor. Parameter validation in the constructor protects the abstraction's own contract; checking the order total in `calculate` protects each invocation's input.

The example uses `BigDecimal` and `RoundingMode.DOWN` to make explicit the rule of rounding down on the smallest whole currency unit. In a real system, a business-approved rounding policy must be used; if money is represented in another unit or involves tax, fee, and cap rules, the contract must be extended based on actual requirements.

### Preserving Tests Before and After Extraction

Before refactoring, tests for GOLD and SILVER already described the behavior of the two separate classes. When adding PARTNER, write tests for the new example first. After extracting the abstraction, keep the verified expected values unchanged and rerun all relevant tests.

A parameterized test can verify the shared cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ThresholdPercentageDiscountTest {
    @ParameterizedTest
    @CsvSource({
        "1000000, 10, 999999, 0",
        "1000000, 10, 1000000, 100000",
        "1000000, 10, 1000010, 100001",
        "2000000, 5, 1999999, 0",
        "2000000, 5, 2000000, 100000",
        "500000, 8, 500000, 40000"
    })
    void calculatesDiscountForEachConfirmedPolicy(
        long threshold,
        int percentage,
        long orderTotal,
        long expectedDiscount
    ) {
        var policy = new ThresholdPercentageDiscount(threshold, percentage);

        assertEquals(expectedDiscount, policy.calculate(orderTotal));
    }
}
```

These tests protect the threshold, percentage, and boundary cases for each configuration. Add separate tests for negative order totals, negative thresholds, out-of-range percentages, and rounding rules if those cases belong to the contract. Do not test only one representative configuration and assume all other policies are correct.

## 4. Distinguishing True Duplication from Coincidental Similarity

Two blocks of code that look alike in form do not necessarily belong to the same rule. Before extracting, ask: **if one rule changes, do these code blocks need to change together for the same business reason?**

For example, a percentage discount policy and a late-payment penalty fee per overdue day may both contain multiplication and an `if` condition. Yet they have different meanings, boundary conditions, and reasons to change. Merging them into a generic `Calculator` can produce a vague abstraction and force callers to pass multiple flags to choose behavior.

Conversely, if the same address validation rule is copied in multiple places and every place must adhere to the same standard, that may be duplication of knowledge. Changing the rule in one place while forgetting another creates bugs. This case may need extraction earlier than the Rule of Three heuristic.

| Sign | Generalizable Duplication | Coincidental Similarity |
|---|---|---|
| Meaning | Same rule or concept | Different concepts |
| Reason to change | Usually change together | Change according to separate requirements |
| Boundary conditions | Share the same interpretation | May differ significantly |
| Points of variation | A few stable parameters | Differences alter the nature of behavior |
| Abstraction | Clear name and shared contract | Easily leads to many flags, branches, and exceptions |

Do not use the number of duplicated lines as the sole criterion. A single line of business rule copied across multiple places can be more dangerous than a long but independent processing block.

## 5. Signs That It Is Time to Generalize

Extraction can be considered when several of the following appear together:

1. **Multiple real examples exist:** The team has observed enough cases to understand the shared rule and exceptions.
2. **Shared meaning:** The code blocks implement the same business behavior, not just similar syntactic structure.
3. **Clear points of variation:** Differences can be expressed with a few stable parameters or small policies.
4. **Same reason to change:** A change in the shared rule must apply consistently across cases.
5. **Easy-to-name abstraction:** It can be named after a domain concept that readers grasp immediately.
6. **Tests can describe the contract:** Existing examples and boundary cases can verify the shared behavior.
7. **Reduced complexity:** After extraction, readers have fewer concepts and fewer special branches to understand.

If an abstraction needs multiple booleans like `isGold`, `hasCap`, `useNetTotal`, `includeTax`, or a chain of `if` statements to distinguish each customer, the team may be merging policies that do not share the same contract. Consider keeping separate implementations or using clearly named strategies.

## 6. When Should Separate Cases Stay Separate?

Not every repetition needs to be removed. Keeping separate cases can be better when:

- Each case has its own rule and is expected to change independently.
- The separate code is short, readable, and poses no significant synchronization risk.
- Requirements are not yet understood well enough to identify stable variation points.
- An abstraction forces too many parameters or depends on special state.
- Readers understand specific names faster than a generic name.

For example, a threshold discount policy and a "buy three, get one free" policy both relate to discounts, yet their calculations and required data differ. Do not force both into one class merely because both return a discount amount. You can keep two separately named policies and share only a small component later if a genuinely common rule emerges, such as validating a non-negative order total.

## 7. Choosing the Right Form of Abstraction

Once you have evidence to generalize, pick the simplest structure that accurately expresses the concept.

| Form | Suitable When | Example |
|---|---|---|
| Shared function | Shared rule is small, nearly stateless, and needs no polymorphism | Function calculating percentage from order total and rate. |
| Parameterized class | Cases share one algorithm, differing only in configuration data | `ThresholdPercentageDiscount` taking threshold and percentage. |
| Interface/Strategy | Multiple distinct algorithms share the same call contract | `DiscountPolicy` with separate discount calculation implementations. |
| Composition | A behavior is built by combining small rules | Policy composed of eligibility condition, calculation, and discount cap. |
| Value object | A value has validation rules and its own behavior | `Percentage`, `Money`, or `DiscountThreshold`. |

There is no need to use inheritance just because classes share a few methods. If the difference lies in the algorithm, Strategy may be more suitable than a base class with many hooks. If the difference is only data, a parameterized class is usually simpler.

## 8. Safe Generalization Process in TDD

Extraction can be carried out in the following steps:

1. **Protect existing examples:** Write tests for the observable behavior of each case, including boundary values and important errors.
2. **Add new examples:** When a new requirement arrives, write a test for it before changing the design.
3. **Compare contracts:** List what is shared, what differs, and why it differs. Confirm boundary conditions, data units, and exceptions share the same meaning.
4. **Name the concept:** Choose a name reflecting the shared rule, not vague technical names like `GenericHelper` or `CommonProcessor`.
5. **Extract step by step:** Move shared logic into the new function or class, turning points of variation into parameters or strategies.
6. **Rerun tests:** Keep expected values unchanged; confirm all old and new examples still pass.
7. **Review complexity:** Check whether the abstraction reduces knowledge duplication and makes changes easier. If it creates many flags, branches, or intermediate layers, simplify or revert to separate cases.

In TDD, tests protect behavior during refactoring. They do not prove the new abstraction is a good design merely because all of them are green. Once tests pass, still reread the names, boundaries, dependencies, and how callers use the shared component.

## 9. Common Generalization Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Building a framework from the first example | Design relies on assumptions and becomes hard to change | Start with a concrete solution, gather more examples. |
| Applying Rule of Three as a rigid law | Delays extraction even when the shared rule is clear, or extracts mechanically on the third example | Use it as a heuristic; decide based on meaning and risk. |
| Merging code solely for syntactic similarity | Mixes concepts with different reasons to change | Compare business rules, boundary conditions, and contracts. |
| Creating a generic class with many flags | Callers must know internal details and many branches become hard to test | Use small abstractions with a clear contract or keep separate strategies. |
| Changing expected values to match after refactoring | Can hide unintended behavior changes | Keep expected values per requirements; only change when business policy is updated. |
| Testing only one generic configuration | Misses bugs in other parameters and edge cases | Test all examples used to derive the abstraction. |
| Measuring quality by reduced line count | Shorter code that can be harder to understand | Judge by clarity, number of concepts, modifiability, and sync risk. |

## 10. Checklist for Deciding When to Generalize

Before extracting, ask yourself:

- [ ] Are there at least two or three concrete examples to compare, or a clear reason to share the rule sooner?
- [ ] Do the examples represent the same concept or the same reason to change?
- [ ] Is the shared part a stable business rule, rather than merely similar syntax?
- [ ] Can the differing points be expressed with meaningful parameters or strategies?
- [ ] Have boundary conditions, rounding rules, errors, and pre/post-conditions been clarified?
- [ ] Do tests exist for each current example and important edge cases?
- [ ] Does the abstraction name accurately describe the concept and help readers understand faster?
- [ ] Does the new structure reduce overall complexity without adding many flags or special branches?

If you cannot yet answer questions about meaning or points of variation, keep concrete implementations and collect more evidence from upcoming requirements.

## 11. Practice Exercise

A system has three policies:

- GOLD customers receive a 10% discount on orders from 1,000,000 VND.
- SILVER customers receive a 5% discount on orders from 2,000,000 VND.
- Employees receive a 15% discount capped at 300,000 VND, regardless of order threshold.

Perform the following:

1. Write examples and tests for each policy, including values immediately below and right at the threshold.
2. Compare conditions, calculation basis, discount cap, and rounding across the three policies.
3. Identify what can be shared between GOLD and SILVER; explain why the employee policy may need a separate strategy.
4. Create an abstraction for GOLD and SILVER if shared assumptions are confirmed. Keep old tests and rerun them after refactoring.
5. Evaluate whether to add a general abstraction for all three policies. State the cost of extra parameters and special branches if forced together.

The goal of the exercise is to explain decisions based on evidence from the examples, not to hit a specific class count or line reduction target.

## Conclusion

Start with concrete examples and let them reveal the genuinely shared portion of a rule. Once similarities, differences, boundary conditions, and reasons to change are understood, the team can generalize with an abstraction that has a clear name and contract. Rule of Three and YAGNI help defer decisions when evidence is still scarce; the TDD test suite keeps behavior stable while extracting and improving design.
