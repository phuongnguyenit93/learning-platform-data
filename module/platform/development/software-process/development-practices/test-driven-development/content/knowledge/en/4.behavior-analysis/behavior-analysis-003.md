# Choosing Concrete Examples to Uncover Ambiguous Rules

In Test-Driven Development (TDD), the first test describes a behavior the team wants the software to fulfill. However, if requirements remain ambiguous, writing tests immediately may cause developers to unconsciously pick one interpretation and turn that assumption into product behavior. A safer approach is to use concrete examples to clarify rules before translating them into tests.

A good example describes the context, input data, action, and observable outcome. When changing one detail in an example leaves the outcome unclear, the team has found a question worth discussing. Multiple purposefully chosen examples expose boundaries, exceptions, and conflicts in business rules. Once stakeholders agree on the outcomes, those examples become the basis for acceptance criteria and automated tests.

In module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, this practice supports the Red–Green–Refactor cycle: describing behavior with a failing test, writing just enough code, and then improving the design. This lesson focuses on the behavior analysis step before writing tests, so JUnit and testing tools verify a rule that is understood consistently.

## Why Do Concrete Examples Uncover Ambiguity?

Requirements are often written with concise phrases such as “large order”, “active customer”, “fast delivery”, “valid”, “early”, or “over threshold”. These terms seem clear when read in isolation, yet each person may interpret them differently.

For instance, the statement “orders from 500,000 VND get free shipping” does not fully answer these questions:

- Does an order of exactly 500,000 VND qualify for free shipping?
- Is the threshold evaluated before or after applying discount codes?
- Are shipping fees and taxes included in the amount checked against the threshold?
- Do only eligible items count, or does every item in the cart count?
- If a customer cancels one item after placing the order, how is the shipping fee recalculated?

A general description can hide many decisions. Placing concrete numbers and scenarios side by side lets the team see where rules remain undefined.

Examples do not decide policy on behalf of the product owner. They are tools for asking the right questions, helping business experts and software builders agree on desired outcomes. Developers should not unilaterally choose the outcome for a case that affects pricing, user entitlements, or obligations if the requirement is silent on it.

## What Components Should an Example Have?

For an example to be usable in discussions and later translated into a test, record all four components:

1. **Context:** relevant state or facts, such as whether the customer is logged in or the order has a discount code.
2. **Input:** the specific values or conditions under consideration.
3. **Action:** the operation that triggers the rule, such as calculating shipping fees or confirming payment.
4. **Expected outcome:** what the user or system can observe, such as amount payable, order status, or error message.

An example stating “a 500,000 VND order” is still insufficient without specifying what total that is and what action is being performed. A clearer example is:

> A customer has a cart containing eligible items with an item subtotal of 500,000 VND. When the system calculates the shipping fee before creating the order, what is the expected shipping fee?

If the team has not agreed on the answer yet, record it as an open question. Do not fill in an answer in a test table just to complete documentation.

## Selecting Examples from Business Rules

Start with a user story or a specific requirement. Then split the description into small verifiable rules. Each rule should express one decision or condition that affects the outcome.

Example story:

> As a customer, I want to know the shipping fee before placing an order so I can decide whether to proceed with the purchase.

An initial rule:

> Orders from 500,000 VND get free shipping.

From this rule, the team can create an initial set of examples:

| Item subtotal | Expected shipping fee per initial understanding | Question to confirm |
|---:|---:|---|
| 499,999 VND | Undetermined | Does the standard fee apply? |
| 500,000 VND | Undetermined | Does “from 500,000” include the exact threshold? |
| 500,001 VND | Undetermined | Is this clearly a free-shipping case? |

The key point is not assigning an outcome when requirement wording is unclear. Three values—below, right at, and above the threshold—expose the interpretation of “from”. Only if the product owner confirms the threshold is greater than or equal to 500,000 VND should the team record the corresponding outcome in the examples.

Once the boundary is agreed upon, continue varying one factor at a time to uncover hidden rules. For example, keep the item subtotal the same but add a discount code. If the outcome changes, you need to know whether the threshold is based on the amount before or after the discount code. If the outcome does not change, explicitly document the threshold calculation basis to avoid differing interpretations during implementation.

## Categories of Examples to Consider

No fixed list fits every requirement. However, several categories of examples regularly help teams spot unspecified details.

### Typical Cases

Pick a representative example of the common flow. It helps the team confirm the baseline understanding before examining exceptions.

Example: a cart has three eligible items, an item subtotal of 700,000 VND, and no discount code. The team needs to determine the expected shipping fee and its calculation basis.

### Boundary Values

When a rule has a threshold, examine the value just below the threshold, right at the threshold, and just above the threshold. This triplet catches confusion between conditions such as `>`, `>=`, `<`, and `<=`.

| Threshold | Just below | Right at | Just above |
|---:|---:|---:|---:|
| 500,000 VND | 499,999 VND | 500,000 VND | 500,001 VND |

If the data domain permits decimals, select precision matching the business unit. VND amounts are usually stored in whole dong units, but multi-currency systems may need to account for decimal places per currency. Do not assume all monetary systems share the same precision.

### Representative Values per Partition

Divide inputs into groups that, by rule, must be handled identically, then choose at least one representative example per group. For instance, if the system only permits product quantities that are positive integers, groups might include valid quantities, zero, negative numbers, non-integers, or values exceeding limits.

Choosing representatives reduces the number of examples while still covering different behavioral types. If there is reason to believe one value within a group receives special treatment, split it into its own group.

### Invalid or Missing Data

Try cases like `null`, empty strings, missing required fields, negative numbers, malformed formats, or out-of-range values. Determine whether the system rejects the data, prompts the user to supply it, or applies a default value.

Example: when a customer omits the postal code, does the system allow calculating shipping fees or must it require the code first? If the postal code has an invalid format, what message is shown? These two scenarios may lead to different handling.

### Combinations of Conditions

A rule may depend on multiple factors. Vary one factor at a time to identify which factors affect the outcome, then check select high-risk combinations.

For shipping fees, factors may include item subtotal, product category, delivery region, and discount codes. You do not need to list every combination upfront. Prioritize combinations that change decisions—for example, an order meeting the threshold but shipping to a region excluded from free shipping.

### State and Time

For state-dependent behaviors, pick examples before and after a state transition. For time-based rules, examine just before, right at, and just after a deadline, along with time zones or holidays if they have business significance.

Example: a discount code expires at the end of December 31. The team needs to clarify which time zone governs expiration and whether a request arriving at the exact closing moment is accepted.

### Counterexamples

A counterexample is a scenario that appears to satisfy a rule on the surface yet must actually be handled differently. It checks whether the team is interpreting a condition too broadly.

For example, if the free-shipping rule applies to eligible items, a cart totaling 700,000 VND that contains 200,000 VND of excluded items can expose an undefined calculation rule. Ask whether the excluded portion counts toward the threshold.

## Varying One Factor at a Time to Find Hidden Rules

When comparing two examples, try to keep everything constant except the one factor you are clarifying. Changing multiple things at once makes it difficult to know which factor caused the difference in outcome.

The following example isolates the effect of a discount code:

| Case | Eligible item subtotal | Order-level discount | Pre-shipping payable total | Question |
|---|---:|---:|---:|---|
| A | 520,000 VND | None | 520,000 VND | Does it reach the threshold? |
| B | 520,000 VND | 30,000 VND | 490,000 VND | Is the threshold based on item subtotal or post-discount amount? |

The two cases differ only by the discount code. If A gets free shipping while B must pay a fee, the rule may be based on the post-discount amount. If both get free shipping, the rule may be based on item subtotal before order-level discounts. These are two distinct policies; the team needs the product owner to confirm the desired policy.

Next, check another factor, such as ineligible items:

| Case | Eligible items | Excluded items | Cart total | Question |
|---|---:|---:|---:|---|
| C | 480,000 VND | 0 VND | 480,000 VND | Below threshold based on eligible items? |
| D | 480,000 VND | 100,000 VND | 580,000 VND | Do excluded items help reach the threshold? |

Such pairs of examples are valuable because they highlight the effect of a single condition. If the team only examined a typical 700,000 VND order, questions about discount codes and excluded items might never surface.

## Recording Examples and Questions Structurally

During analysis sessions, the team can use Example Mapping to organize discussions. A user story is broken into rules; each rule has illustrative examples and unanswered questions. You can use index cards, a whiteboard, or a shared document.

| Element | Content to record | Purpose |
|---|---|---|
| Story | What the user wants to achieve and why | Keep discussions focused on the value to deliver |
| Rule | Business condition or decision | Break requirements into verifiable parts |
| Example | Context, input, action, and outcome | Clarify how the rule works in a concrete scenario |
| Question | Unclear point or decision needing confirmation by an authority | Avoid turning assumptions into requirements |

Example notes table from an analysis session:

| Provisional rule | Stated example | Open question |
|---|---|---|
| Orders from threshold get free shipping | Order with item subtotal of exactly 500,000 VND | Does the threshold include 500,000 itself? |
| Threshold based on merchandise value | Order with a 30,000 VND discount code | Use value before or after discount code? |
| Only eligible items count | Cart containing excluded items | Is the excluded portion subtracted from the threshold amount? |

When questions are answered, update the corresponding rules and examples. If an answer changes a recorded example, revise its expected outcome and review related examples. A clearly articulated rule usually lets the team write shorter tests with less guesswork.

## From Agreed Examples to Acceptance Tests

Once stakeholders decide how cases should be handled, convert examples into acceptance criteria. Each criterion should describe an observable outcome and avoid depending on implementation details.

Suppose the team has agreed on the following illustrative policy:

- The free-shipping threshold is 500,000 VND, inclusive of the threshold value.
- The value checked against the threshold is the total of eligible items after item-level discounts.
- Shipping fees and taxes are not added to the threshold value.
- Order-level discount codes do not change the threshold value.

This is only an example policy to illustrate translating decisions into tests; actual projects must use policies confirmed by the business owner.

An example table after agreement might be:

| Eligible items after item discounts | Order-level discount | Expected shipping fee |
|---:|---:|---:|
| 499,999 VND | None | 30,000 VND |
| 500,000 VND | None | 0 VND |
| 500,001 VND | None | 0 VND |
| 520,000 VND | 30,000 VND | 0 VND |

Part of the criteria can be expressed in Gherkin:

```gherkin
Feature: Shipping fee calculation

  Scenario Outline: Free shipping when eligible item subtotal meets threshold
    Given the eligible item subtotal after item discounts is <subtotal> VND
    When the system calculates the shipping fee
    Then the shipping fee is <fee> VND

    Examples:
      | subtotal | fee   |
      | 499999   | 30000 |
      | 500000   | 0     |
      | 500001   | 0     |
      | 520000  | 0     |
```

In automated tests, those same examples can be represented using JUnit 5's `@ParameterizedTest` and `@CsvSource`. Crucially, datasets are only put into tests once expected outcomes have been agreed upon. Tests then become executable specifications that catch regressions when code changes.

In the TDD cycle:

1. Analyze requirements and choose examples to spot ambiguities.
2. Discuss, decide rules, and record expected outcomes.
3. Write a test for one clear behavior, then run it to confirm the Red state.
4. Write minimal code to make the test turn Green.
5. Refactor while tests are green and rerun related tests.
6. When requirements change, add new examples, confirm decisions, and update tests.

If an important question remains unanswered, leave it open and clarify it with an authority before encoding the policy. TDD cannot fix an unagreed requirement; it can only accurately verify the behavior the team has decided on.

## Handling Multiple Combining Factors

When a rule depends on multiple factors, the number of combinations can grow rapidly. For example, shipping fees depend on order value, region, product category, delivery method, and discount codes. If each factor has many values, testing every combination can be time-consuming and produce many low-value examples.

Handle them by priority:

1. Identify which factors genuinely affect the rule under analysis.
2. Pick examples to test each factor's effect individually.
3. Identify factors that interact—for instance, delivery region might alter free-shipping eligibility.
4. Select high-risk combinations or ones capable of altering the outcome.
5. Document untested combinations so the team can add them if risks or requirements change.

Pairwise testing can help when you need a representative set of combinations across multiple factors. However, it does not replace understanding business rules. If a pair of conditions has a special relationship—for example, a region does not allow shipping a particular product category—a dedicated example is needed for that interaction.

## Common Mistakes When Selecting Examples

- **Choosing only common success cases:** the team misses thresholds, invalid data, and exceptions. Add cases capable of changing the decision.
- **Putting multiple changes in one example:** when outcomes differ, you cannot tell which factor caused the difference. Create pairs of examples that vary only one factor.
- **Recording inputs without outcomes:** examples cannot be verified unless the team states what must happen. Record expected outcomes or mark open questions.
- **Inferring policy from wording:** terms like “above”, “from”, “new”, “active”, or “valid” can have multiple meanings. Use concrete values to ask for clarification.
- **Treating one example as a universal rule:** one passing case does not prove all similar cases work. Find additional representative and boundary examples.
- **Writing tests for unconfirmed answers:** tests will lock an assumption into behavior. Clarify questions before placing outcomes into acceptance test suites.
- **Picking too many random examples:** large quantity does not equal good coverage. Each example should test a meaningful partition, boundary, or interaction.
- **Asserting only internal results:** examples should describe what users or calling components can observe, rather than coupling tests to how code is structured.

## Checklist Before Writing Tests

Before turning a set of examples into automated tests, confirm:

- [ ] The rule under test is stated in clear language.
- [ ] Terms or conditions with multiple possible interpretations have been clarified.
- [ ] Examples have context, input, action, and expected outcome.
- [ ] Values just below, right at, and just above thresholds have been considered where applicable.
- [ ] Invalid, missing, or important exception data has been reviewed.
- [ ] Interacting factors capable of changing outcomes have been identified.
- [ ] Expected outcomes are confirmed by someone with business authority.
- [ ] No unagreed assumptions are embedded in tests as official rules.

## Conclusion

Choosing concrete examples is an analytical step that turns vague requirement statements into scenarios that can be discussed and verified. Starting from a rule and trying typical cases, boundary values, invalid data, counterexamples, and high-risk combinations uncovers questions left unanswered by the initial description. Once each example has confirmed context, input, action, and outcome, they become acceptance criteria and automated tests. This is the foundation for TDD to deliver fast feedback and help teams change software safely.
