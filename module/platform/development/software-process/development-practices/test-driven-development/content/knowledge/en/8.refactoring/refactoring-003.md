# Identifying Code Duplication, Unclear Names, and Mixed Responsibilities

Refactoring is the process of improving the internal structure of source code without changing the observable behavior of the software. Before refactoring, developers need to recognize signs that code is hard to read, hard to test, or hard to change. Three common signs are duplicated code, variable or method names that fail to express meaning, and a class or method carrying multiple distinct responsibilities.

In Test-Driven Development (TDD), an automated test suite provides the safety net for making small structural changes. When relevant tests are green, the team can address a code smell, rerun tests, and continue. If improving structure alters behavior, it is no longer pure refactoring; the new behavior must be described with tests and handled as a functional change.

This lesson belongs to the **Refactoring** section of module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. The goal is to identify these three groups of issues in code, understand their impact, and select appropriate refactoring steps to maintain fast feedback and safe code changes.

## What Is a Code Smell?

A code smell is a symptom indicating that a piece of code may have structural or maintainability issues. A smell is not necessarily a runtime bug. The software may still produce correct results, yet readers spend a long time understanding it, a small change requires editing multiple places, or testing one behavior forces initializing too many components.

A code smell should be treated as a signal to investigate, not a rigid rule that every similar-looking snippet must be rewritten. For example, two duplicated blocks may represent two different business policies, and trying to merge them will create a confusing abstraction. Conversely, the same fee calculation rule copied across multiple places risks drifting out of sync when requirements change.

When you spot a smell, ask:

- What concrete difficulty does it cause when reading, testing, or changing the code?
- Are the code blocks actually expressing the same business rule?
- Which components need to change together, and which components have different reasons to change?
- Are there sufficiently reliable tests protecting behavior before editing?
- What is the smallest structural change that reduces the problem while keeping code easy to understand?

## Identifying Code Duplication

Code duplication occurs when the same rule, calculation, or processing sequence is written in multiple places. Duplication can be verbatim copying or nearly identical blocks differing only in a few values or conditions.

For example, two methods independently determine whether an order qualifies for free shipping:

```java
class CheckoutService {
    long shippingFeeFor(Order order) {
        if (order.eligibleSubtotal() >= 500_000L) {
            return 0L;
        }
        return 30_000L;
    }

    String shippingMessageFor(Order order) {
        if (order.eligibleSubtotal() >= 500_000L) {
            return "Free shipping";
        }
        return "Shipping fee: 30,000 VND";
    }
}
```

The condition `eligibleSubtotal() >= 500_000L` is duplicated. If the threshold changes, both places must be updated. If only one place is edited, the fee and message can contradict each other. This is a sign that one rule has multiple copies.

The eligibility decision can be placed in a method with a name expressing its meaning:

```java
class ShippingPolicy {
    boolean qualifiesForFreeShipping(Order order) {
        return order.eligibleSubtotal() >= 500_000L;
    }

    long feeFor(Order order) {
        return qualifiesForFreeShipping(order) ? 0L : 30_000L;
    }

    String messageFor(Order order) {
        return qualifiesForFreeShipping(order)
            ? "Free shipping"
            : "Shipping fee: 30,000 VND";
    }
}
```

The rule lives in one place, and different outcomes reuse that decision. In a real application, the shipping policy could be a separate component passed into the service that uses it.

### Not Every Similar Snippet Is Duplication to Eliminate

Two code blocks that look syntactically similar but represent two independent rules may need to remain separate. For example, a withdrawal limit and a transfer limit both compare an amount against a threshold, yet they may have different business owners, effective periods, or exceptions. Merging them into one shared function with multiple boolean flags can make intent harder to understand.

Prioritize eliminating duplication of **knowledge or rules that must change together**, rather than merely looking for identical lines of characters. Questions that help identify this:

- When the rule changes, do these locations need to be updated in the same way?
- Do these code blocks share the same business meaning, or do they only happen to share similar structure?
- Can a change in one place make another place wrong or outdated?
- Will extracting create clearer names and abstractions?

### Common Signs

- The same business condition is copied across multiple methods.
- The same data transformation or formatting appears in multiple places.
- Multiple methods share the same sequence of steps, but each edits a separate copy.
- A bug was fixed in one branch but still exists in a copied branch.
- A single change requires searching and editing multiple similar locations.

IDE search tools, text search, or static analysis can help locate duplicated snippets. However, you must read the context to determine whether they share the same meaning before merging.

## Identifying Unclear or Misleading Names

Names are part of the interface developers use to understand code. Good names tell readers what data represents, what action a method performs, and what a result means. Unclear names force readers to trace many lines of implementation to decode intent.

For example:

```java
long x = order.eligibleSubtotal();
int r = discountPolicy.rateFor(x);
long v = x - (x * r / 100);
```

The names `x`, `r`, and `v` do not indicate that they are eligible subtotal, discount percentage, or payable amount after discount. They can be renamed:

```java
long eligibleSubtotal = order.eligibleSubtotal();
int discountPercent = discountPolicy.rateFor(eligibleSubtotal);
long payableSubtotal = eligibleSubtotal
    - (eligibleSubtotal * discountPercent / 100);
```

The new names clarify the purpose of each value. Readers do not need to infer meaning from types or arithmetic operations.

### Signs Names Need Improvement

- Overly generic names like `data`, `value`, `result`, `temp`, `manager`, or `process` in contexts requiring precision.
- Abbreviations only the author understands, such as `custAmt` or `calcVal`.
- Names that omit units or scope, for example `time` could be milliseconds, seconds, or minutes.
- Method names that fail to state the action, such as `handle()`, `doWork()`, or `process()`.
- Names that promise one behavior while the code does something else.
- Names that fail to distinguish values before and after conversion, tax, or discount.

### Choosing Names by Meaning and Contract

Variable names should express the noun or concept the value represents. Method names should express the action or the question the method answers. For example:

| Vague Name | Clearer Name | Reason |
|---|---|---|
| `x` | `eligibleSubtotal` | Explicitly states the merchandise subtotal being evaluated |
| `calc()` | `calculateShippingFee()` | States both action and result |
| `flag` | `isEligibleForFreeShipping` | Expresses a boolean condition |
| `time` | `requestTimeoutMillis` | States meaning and unit |
| `getData()` | `findOrderById()` | States data type and lookup criterion |

Names must fit the conventions of the language and project. There is no need to make long names just to describe every detail. The goal is sufficient clarity in the context of use. For common domain abbreviations, keeping them is fine if the team shares a consistent understanding.

In particular, avoid the `get` prefix for methods with side effects if the project convention treats `get` as data retrieval. Likewise, names like `is...` or `has...` typically suit methods answering a boolean question. Names should accurately reflect the contract and not hide data writes, notifications, or state mutations.

## Identifying Mixed Responsibilities

A class or method has mixed responsibilities when it handles multiple distinct concerns and has to change for independent reasons. This often makes code hard to test, hard to reuse, and prone to unintended side effects.

For example, an order-processing class might simultaneously:

1. Validate input data.
2. Calculate merchandise subtotal and discount.
3. Calculate shipping fee.
4. Save the order to the database.
5. Send a confirmation email.

These tasks belong to the same business workflow, yet they have different rules and dependencies. Changing how emails are sent should not force edits to pricing logic. Changing the database should not alter the discount policy.

A common sign is an overly long method containing multiple conditional branches with unrelated goals or mixing business logic with I/O operations. Another sign is a class with many unrelated dependencies, such as needing a repository, an HTTP client, a PDF formatter, and an email sender all at once.

### Example of Mixed Responsibilities

```java
class OrderService {
    private final OrderRepository repository;
    private final EmailSender emailSender;

    void checkout(Order order) {
        if (order.items().isEmpty()) {
            throw new IllegalArgumentException("Order is empty");
        }

        long subtotal = order.eligibleSubtotal();
        int discountPercent = subtotal >= 500_000L ? 5 : 0;
        long discount = subtotal * discountPercent / 100;
        long payable = subtotal - discount;

        Order saved = order.withPayableAmount(payable);
        repository.save(saved);
        emailSender.sendConfirmation(saved);
    }
}
```

The `checkout` method validates input, decides discount policy, calculates amounts, persists data, and sends emails. Changing either the discount policy or the email mechanism forces modifying this method. It is also hard to unit test because both the repository and email sender must be controlled.

Responsibilities can be separated into components with clear contracts:

```java
class OrderValidator {
    void validate(Order order) {
        if (order.items().isEmpty()) {
            throw new IllegalArgumentException("Order is empty");
        }
    }
}

class DiscountPolicy {
    int rateFor(long eligibleSubtotal) {
        return eligibleSubtotal >= 500_000L ? 5 : 0;
    }
}

class OrderService {
    private final OrderValidator validator;
    private final DiscountPolicy discountPolicy;
    private final OrderRepository repository;
    private final EmailSender emailSender;

    void checkout(Order order) {
        validator.validate(order);
        long subtotal = order.eligibleSubtotal();
        int rate = discountPolicy.rateFor(subtotal);
        long payable = subtotal - (subtotal * rate / 100);
        Order saved = order.withPayableAmount(payable);
        repository.save(saved);
        emailSender.sendConfirmation(saved);
    }
}
```

The example illustrates how to separate responsibilities, not a mandatory formula to create a class for every operation. `OrderService` still orchestrates the checkout flow; validation and discount rules reside in separate components. In a small system, validation could be a method on `Order`, or the discount policy could be a simple function. Only split when the boundary makes code easier to understand and change.

### Signs a Component Carries Too Many Responsibilities

- A class has multiple independent reasons to change.
- A single method performs calculations while also accessing the network, database, or filesystem.
- Multiple conditional branches handle different business concerns.
- A small change requires editing multiple unrelated sections of the same class.
- Testing a single rule forces initializing many unnecessary dependencies.
- Class or method names are overly broad, such as `Manager`, `Handler`, or `Processor`, without a clearly explainable scope.

## Relationship Among the Three Signs

Code duplication, unclear names, and mixed responsibilities often appear together. When a class does too much, business logic may be copied across multiple methods. Generic names make it hard for maintainers to notice that two blocks execute the same rule. Extracting a shared policy with clear naming in turn makes responsibility boundaries easier to see.

For example, if several classes contain `subtotal >= 500_000L`, the variable name `subtotal` does not indicate whether it is the eligible subtotal or payable total, and the checkout class both calculates totals and sends emails, the team may need to look at all three aspects:

- Move the free shipping decision into a shared policy if it is the same rule.
- Rename variables to clarify the threshold basis.
- Separate the policy from persistence and notification orchestration if they have independent reasons to change.

Do not perform all three large changes at once. Pick one small step, run tests, and evaluate the structure after each step.

## Safe Identification and Refactoring Process in TDD

A practical workflow can include the following steps:

1. **Observe the code:** look for duplicated blocks, unclear names, long methods, multiple branches, or many dependencies.
2. **Identify the impact:** describe the specific problem the smell causes, such as two copies of the same discount rule.
3. **Verify current behavior:** check the existing test suite. If legacy code lacks tests, consider writing characterization tests to record currently used behavior.
4. **Choose one small structural change:** rename, extract a method, consolidate a rule, or split a responsibility.
5. **Execute the refactor:** preserve inputs, outputs, and meaningful side effects.
6. **Rerun tests:** verify behavior did not change. If tests turn red, locate the change causing the discrepancy and fix it immediately.
7. **Re-evaluate:** check whether the smell has decreased and whether the new names and boundaries are clearer before choosing the next step.

In the Red–Green–Refactor cycle, a red test defines new behavior, the Green step makes that behavior work, and the Refactor step improves structure while tests are green. Do not start a large refactoring while tests are red because it is hard to distinguish old bugs from new ones.

### Common Refactoring Techniques

| Smell | Technique to Consider | Expected Result |
|---|---|---|
| Unclear variable or method name | Rename Variable / Rename Method | Name accurately expresses meaning |
| Similar logic within the same class | Extract Method | Name a behavior and reuse it |
| Rule duplicated across multiple classes | Extract Class or create an appropriate policy/service | Centralize one rule with the same meaning |
| Class carrying multiple responsibilities | Extract Class / Move Method | Separate parts with different reasons to change |
| Method with too many related parameters | Introduce Parameter Object | Group data with shared meaning |
| Complex, repeated conditional | Decompose Conditional | Name each condition and branch |

Choose techniques based on the actual problem. There is no need to apply a heavy design pattern if renaming or extracting a method suffices to make the code understandable.

## Tests Protecting Behavior During Refactoring

Tests help verify that structural changes do not alter behavior observable by users or callers. Before refactoring, appropriate tests should exist for important branches.

For a discount policy, consider examples right at the threshold and on both sides of it:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 0",
        "500000, 5",
        "500001, 5"
    })
    void returnsDiscountRateForEligibleSubtotal(
        long subtotal,
        int expectedRate
    ) {
        assertEquals(expectedRate, policy.rateFor(subtotal));
    }
}
```

These tests verify the policy's behavior without depending on variable names or how methods are organized internally. After renaming or moving logic, rerun them to ensure results remain the same.

If tests only verify a single happy-path result, they may miss boundary bugs. Add tests for important cases before changing structure. If legacy software lacks a test suite, characterization tests can help record the outcomes currently relied upon. When a behavior cannot be automated, document appropriate manual verification steps and run them after the change.

Do not write tests solely to assert implementation details such as how many times a private method was called if that is not part of the component's contract. Tests coupled to internal structure will frequently break during refactoring even when behavior has not changed.

## How to Spot These During Code Review

When reviewing a change, reviewers can read the code with the following questions:

- Is any business rule being duplicated in multiple locations?
- Do variable, method, and class names convey meaning without needing to read the entire function body?
- Is one class bearing multiple independent reasons to change?
- Is calculation logic mixed with I/O operations or external orchestration?
- Does one change require editing multiple copies of the same rule?
- Do the tests protect behaviors and edge cases before refactoring?
- Does a new abstraction clarify intent or merely add an indirection layer?

Reviewers should state concrete impacts instead of merely saying "bad code" or demanding class splits on gut feeling. For example: "The free shipping condition is copied across two methods; if the threshold changes, the message and amount can diverge. We could put this decision into a shared policy." Such feedback helps the author understand the problem and choose a proportionate change.

## Common Mistakes

- **Eliminating all similar-looking code:** may merge distinct business rules and create confusing abstractions. Confirm shared meaning before extracting.
- **Choosing overly long or overly generic names:** long names are not automatically clear, and generic names fail to express the contract. Pick names sufficient in context.
- **Splitting classes solely because a method is long:** length is a signal, not the sole proof. Look for responsibilities and independent reasons to change.
- **Creating too many tiny classes:** each new class needs a clear role. Avoid turning a simple operation into multiple forwarding classes that add no meaning.
- **Changing behavior while refactoring:** if business results need to change, write tests for the new behavior and separate that change from structural edits.
- **Refactoring when tests are red:** impossible to tell whether a bug existed beforehand or came from the new change. Restore green or identify the bug clearly before continuing.
- **Mocking every dependency to make testing easier:** can tightly couple tests to internal structure. Only replace dependencies at boundaries that need control.
- **Relying mechanically on metrics:** line count, complexity, or static analysis warnings are signals to inspect, not substitutes for evaluating semantics and context.

## Pre- and Post-Refactor Checklist

Before changing:

- [ ] Identified the specific smell and its impact.
- [ ] Confirmed duplicated snippets share the same business meaning.
- [ ] Planned new names accurately reflect the data or behavior.
- [ ] Responsibility boundaries are determined based on reasons to change.
- [ ] Appropriate tests exist for current behavior and important edge cases.

After changing:

- [ ] Related tests all pass.
- [ ] Observable behavior remains unchanged.
- [ ] New code reduces duplication or clarifies names and responsibilities.
- [ ] No unnecessary abstractions or classes were created.
- [ ] Tests remain focused on behavior rather than internal details.

## Conclusion

Code duplication indicates a rule may be maintained in multiple places; unclear names obscure intent; mixed responsibilities force a component to change for multiple independent reasons. These are useful code smells to guide refactoring, but they must be evaluated by semantics and context rather than applied mechanically. In TDD, keep tests green, address one smell at a time with small structural changes, and rerun tests after each step. This approach keeps code readable, lowers the cost of change, and preserves verified behavior.
