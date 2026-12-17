# Stopping Refactoring When Code Is Clear Enough for the Next Behavior

In Test-Driven Development (TDD), Refactor is the step for improving code structure after tests are green. The goal is to make code easier to understand, change, and test while preserving verified behavior. Refactoring is not a contest to make code shortest, most abstract, or completely free of every sign of repetition.

A useful question at the end of every refactoring pass is: **is the current code clear enough for a developer to safely continue adding the next behavior?** If the answer is yes, stop. Continuing to edit when there is no longer a concrete problem can increase cost, introduce extra abstraction layers, or make the design harder to understand. TDD lets you return to refactoring whenever a new test or requirement reveals that the current structure genuinely hinders change.

## 1. Refactoring Aims for Sufficient Clarity

Code being clear enough does not mean it is perfect or has nothing left that could ever be improved. Clear enough means readers can understand intent, recognize business rules, locate the right place to change, and predict the impact of that change.

At a practical level, after a Red–Green–Refactor cycle, check:

- Do class, method, and variable names accurately express meaning?
- Can the main flow be read in a natural order?
- Does each component have sufficiently focused responsibility?
- Are business rules expressed clearly in the right places?
- Is there duplicated code that genuinely makes edits harder or error-prone?
- Can tests verify behavior without coupling too tightly to internal details?
- Can the next behavior be added without solving a known design obstacle?

If the important questions have good answers and there is no concrete problem left to address, the current structure is clear enough for the next step.

## 2. Practical Criteria for Stopping Refactoring

There is no universal number such as maximum line count, minimum class count, or zero duplication ratio to decide when to stop. Rely on observable criteria instead.

### Intent Is Clearly Expressed

Readers can understand what a method does through its name and body. A name like `calculateFinalPrice` expresses purpose more clearly than `processData`. If you must read multiple calling classes or infer meaning from generic variable names to understand a rule, a rename or method extraction can be helpful.

Once names are clear and flow is easy to follow, continuing to swap synonyms based on personal taste rarely delivers proportional value.

### Responsibilities and Boundaries Are Appropriate

A method should carry out one concisely describable intent. A class should not bundle responsibilities that change for completely different reasons. However, you do not need to create a new class for every statement or every calculation.

Split components when the boundary helps express a meaningful concept, isolates a dependency, or makes changes more independent. If splitting merely moves a few lines of code into a new class without clarifying responsibilities, the old structure may be easier to understand.

### No Concrete Obstacle Remains for the Next Behavior

Look at the test list or upcoming requirement. If the next change can be made in an easy-to-find location with an easily testable impact scope, there is no need to prepare extra structure just because it might be needed in the future.

For example, if the system currently has only one way to calculate shipping fees and the next requirement only adds a small condition within the same rule, there is likely no need yet to build a pluggable strategy framework supporting multiple algorithms.

### Tests Remain Green and Meaningful

After each structural change, rerun related tests. The test suite should protect observable behavior, including success, boundary, and important error cases. If tests are overly coupled to internal structure, consider improving the tests before continuing deep refactoring.

Green tests are supporting evidence that tested behavior remains intact; they do not prove every behavior is correct. Combine them with reading the code and understanding the change scope.

## 3. Example: Stopping After Clarifying a Discount Rule

Suppose the requirement is to apply a discount percentage to a non-negative amount, with the percentage between 0 and 100.

An initial implementation could be written as:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid input");
        }
        return amount - amount * percent / 100;
    }
}
```

After having tests for normal and boundary cases, the developer notices the validation condition makes the calculation line harder to read. The validation rule can be extracted into a clearly named method:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        validate(amount, percent);
        return amount - amount * percent / 100;
    }

    private void validate(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid input");
        }
    }
}
```

After the change, the `apply` method clearly shows two steps: validating input and calculating the post-discount amount. If tests remain green, naming is clear, and there are no other rules needing separation, this can be a reasonable stopping point.

You could keep going to create `DiscountValidationService`, `DiscountPolicyFactory`, `DiscountRuleRegistry`, and a plugin system to support multiple future strategies. Yet if there is currently only one simple rule and no requirement for extensibility, those classes increase the number of concepts readers must track. When a real requirement arrives, new tests will show which boundaries are needed.

The example uses integers to illustrate structure. Real currency systems need to specify units, numeric types, and rounding rules.

## 4. Distinguishing Useful Improvements from Preference Edits

Before making another change, state clearly the current problem and expected benefit. If you cannot point to a problem, a change may not be needed yet.

| Sign in Code | Potentially Useful Improvement | When to Stop |
|---|---|---|
| Variable name does not convey meaning | Rename after the business concept | Name is already clear; further edits are just personal style |
| A long conditional block obscures a rule | Extract the condition into a method named for intent | Splitting forces readers to jump around without increasing clarity |
| Identical logic in multiple places changing together | Put the shared rule in one place | Similar blocks are only syntactically alike with different meanings |
| A class has multiple independent reasons to change | Split responsibilities along real boundaries | Creating a new class solely to reduce line or method count |
| External dependency is hard to test | Pass dependency via constructor or interface | Adding an abstraction solely to swap out a pure, low-risk object |
| Current structure clearly meets requirements | Leave unchanged and continue to next behavior | No need to keep looking for ways to abstract |

A helpful rule is to prioritize changes that reduce comprehension cost or likely modification cost. There is no need to optimize code for a scenario with no evidence it will happen.

## 5. Recognizing When You Are Over-Refactoring

Over-refactoring often appears when the new structure has more concepts than the problem being solved. Some signs:

- A small change requires editing multiple interfaces, factories, and intermediate classes.
- Readers must open many files to understand one simple rule.
- An abstraction has only one implementation and no clear reason for substitution yet.
- Configuration parameters or extension points are added for unrequested scenarios.
- Methods are split into many tiny parts whose names add no meaning.
- Refactoring drags on while the test list has no new behavior needing support.
- The developer can no longer identify which structural change delivers concrete value.

When you notice these signs, stop and consider whether you can return to a simpler structure that still meets current requirements. The YAGNI (You Aren't Gonna Need It) principle reminds teams not to build unneeded capability. This does not mean ignoring architecture or quality; it means design should evolve based on actual needs and evidence.

## 6. Using Cost and Risk to Decide

Every refactoring has costs: editing code, rereading, running tests, and handling potential risks. Benefits are usually reduced confusion, reduced meaningful duplication, or safer future changes.

You can ask yourself:

1. What concrete difficulty does the current issue cause?
2. Is that issue likely to affect the next behavior?
3. Does the proposed change make boundaries and intent clearer?
4. Do existing tests sufficiently protect the affected behavior?
5. Are the cost and risk of the edit smaller than the expected benefit?

If the benefit is unclear or the change only serves a distant assumption, note the idea if needed and move on with the work. You can return when new requirements make the problem concrete.

Not all technical debt must be paid immediately. Prioritize issues that are slowing work down, causing repeated bugs, raising risk, or making the next change hard to control. Small improvements with clear impact are usually safer and easier to evaluate than a large redesign.

## 7. Keeping Refactoring a Behavior-Preserving Change

In TDD, Refactor happens while related tests are green. A safe cycle typically goes:

1. Run the related test suite and confirm the initial state is green.
2. Pick one concrete structural problem, such as an unclear name or duplicated logic.
3. Make one small change.
4. Rerun related tests.
5. If tests fail, identify which change shifted behavior and fix or revert the step just taken.
6. Reread the code to confirm the new structure is genuinely clearer.
7. Repeat while an improvement with concrete benefit remains; stop when code is clear enough for the next behavior.

Avoid combining behavior changes and structural changes in the same step unless necessary. If you change both a formula and the structure at once, identifying the cause when tests fail is harder. Keep each step small for easy evaluation.

When a public API needs to change, contract tests or callers must also be considered. An internal refactoring should not accidentally change how clients call the API or how errors are represented.

## 8. When Should You Continue Refactoring?

Stop when code is clear enough for the next behavior, yet also recognize when continuing to improve is reasonable. Consider further refactoring when:

- A business rule remains buried inside hard-to-read conditions or expressions.
- The same logic changes in multiple places and has already drifted or carries high risk of drifting.
- One class owns unrelated responsibilities, causing small edits to affect multiple parts.
- Dependencies are instantiated directly inside code, making tests hard to isolate or configuration hard to change.
- A test requires extensive unrelated setup because the API or component boundary is awkward.
- The next behavior is clear and the current structure creates a concrete obstacle to implementing it.

In these cases, choose the smallest improvement that resolves the obstacle. There is no need to anticipate every future variant. If extracting a method or passing a dependency via constructor suffices to solve the issue, stop there and reassess later.

## 9. Transitioning from Refactor to the Next Behavior

Ending refactoring does not mean ending TDD. Return to the test list and pick the next valuable variation. Before starting a new Red cycle, check:

- Does the next item have clear conditions and expected outcomes?
- Does the current structure have a logical place to add the behavior?
- Is there any issue making the new test hard to write or isolate?
- Are existing tests still green after the final refactoring?

If there is no concrete design obstacle, start writing the test for the next behavior. The new test may expose a needed abstraction or an awkward boundary; the team can then refactor further in the next cycle.

For example, after finishing the default discount calculation, a new requirement might add discounts by membership tier. At that point, tests for different tiers will show whether separating a `DiscountPolicy` is needed. That decision is grounded in real newly requested behavior, without pre-building a policy system when only one formula existed.

## 10. Checklist for Deciding to Stop

| Question | Sign You Can Stop |
|---|---|
| Is code intent clear? | Names and flow accurately express the business domain |
| Are responsibilities focused? | Each component has an easily describable role |
| Is there a concrete obstacle for the next behavior? | No known issue is obstructing the next change |
| Do abstractions have real justification? | Each boundary separates responsibilities or isolates a dependency |
| Are related tests green? | Checked behavior remains preserved |
| Does the next refactoring have a clear benefit? | If you cannot point to a benefit, stop here |
| Is the design speculating too far ahead? | No unrequested capabilities added without evidence |

A good stopping point is when the code is easy to understand, related tests remain green, and a developer can start the next behavior without working around a known structural problem. Keeping refactoring small, purposeful, and tested helps TDD maintain a steady cadence: every cycle improves both behavior and the software's understandability and modifiability.
