# Recognizing Comments That Must Explain Obscure Code (Comments)

## Learning Objectives

After this lesson, you can:

- Explain why some **comments (in-code comments)** are a code smell signal: they are trying to compensate for unclear naming, structure, or responsibilities.
- Distinguish comments that **restate what the code is doing** from comments that **clarify reasons, constraints, and design decisions** that should be kept.
- Recognize signs such as long conditions with explanatory notes, section-dividing comments in a **Long Method**, outdated comments, comments contradicting the code, and commented-out old code.
- Verify using **business context, callers, tests, change history, and metrics** before choosing techniques such as **Rename, Extract Method, Introduce Explaining Variable, Move Method, Extract Class**, or keeping the comment as is.
- Refactor to make code easy to understand while preserving behavior, without losing important historical information or business conditions.

## 1. Why Can a Comment Also Be a Code Smell?

A comment is text meant for human readers, usually not executed by the program. Comments are useful when they provide **context that the code cannot or should not fully express on its own**. However, sometimes a long comment exists solely to explain *what the code means* because the code itself is hard to understand:

```java
// If the flag is true, retrieve the active list,
// filter by deadline, then skip already processed items...
List<Item> result = doWork(items, true, 1);
```

Here the comment is "translating" an API that lacks semantics: `doWork`, `true`, and `1` do not tell the reader the intent. Whenever the implementation changes without the comment being updated, they can become **two conflicting sources of truth**.

This form of code smell is often called **Comments** or **comments masking problems**. The smell lies in **code structure that needs narration to be understood**, not in the presence of comments themselves.

> **Central question:** If we remove this comment, does the code still reveal its *intent and responsibility*? If not, should we clarify the code through naming, data types, and function boundaries, or keep the comment because it holds information that cannot be expressed in code?

You should not delete a comment just because a static analysis tool flags a warning. A comment explaining **why something must be done differently from the usual way** may be the most important part preventing someone later from accidentally introducing a bug.

## 2. Distinguishing Comments That "Mask Obscure Code" from Comments That "Preserve Essential Knowledge"

Two comments may look similar in length yet serve different purposes.

| Comment type | Example purpose | Initial assessment |
| --- | --- | --- |
| **Repeating an obvious operation** | "Increment counter by one" right before `count++` | Little new information; can be removed if code is already clear |
| **Translating obscure names and conditions** | "Flag 1 means fast-send mode" before `send(message, 1)` | Suspect API naming, magic number, or flag argument |
| **Marking multiple steps inside one function** | "Step 1 validate", "Step 2 calculate price", "Step 3 save to DB" in a long function | May be a hint to split by responsibility; need to read the function body |
| **Explaining an unusual decision** | "For compatibility with legacy orders, the invoice uses the locked-in fee" | **Should be kept** if this is a real constraint that is hard to infer from code |
| **Documenting an API contract or limitation** | Warnings about units, exceptions, immutability, side effects | May be needed at public boundaries |
| **Explaining a grounded workaround** | "Partner X sends duplicate callbacks; handle idempotently by transaction ID" | Useful if it has context, scope limits, and reliable references |
| **Outdated comment contradicting the code** | "Orders from 500,000 VND ship free" while the expression already uses 700,000 VND | Risk of misleading readers; verify before updating |
| **Commented-out code** | Dozens of lines of old code kept as comments | Usually creates clutter and leaves readers unsure which code is active |

**Key takeaway:** comments help readers understand **why**, while code names and structure should help them understand **what and where**. This is a practical guideline, not an absolute rule: difficult algorithms, scientific formulas, or protocol constraints sometimes need comments explaining *how* as well.

## 3. Signs That Comments Are Masking a Problem

### 3.1. A Comment Needed Only to Explain a Condition

```java
// Active customers whose historical spending meets the threshold
// and whose tier is GOLD or PLATINUM receive a 5% discount.
if (c.active() && c.spent() >= 1_000_000L
        && (c.tier() == Tier.GOLD || c.tier() == Tier.PLATINUM)) {
    // ...
}
```

The condition may be accurate, but the names `c` and `spent()` lack context. If this condition is a **rule that is reused or changes independently**, a function name like `qualifiesForLoyaltyDiscount` helps readers recognize the intent right at the call site.

**Do not jump to conclusions:** a condition that is long yet unique, easy to scan, and rarely changes may not need its own class/function. Consider responsibility, change frequency, and tests.

### 3.2. Comments Used as Headings for Unrelated Sections of a Long Method

```java
void checkout(Order order) {
    // Check permissions and validate data.
    // ... many branches ...

    // Calculate discount and shipping fee.
    // ... many branches ...

    // Charge payment and persist data.
    // ... many side effects ...

    // Send email.
    // ... call provider ...
}
```

Comments make a long function look organized, but they may be **hiding independent reasons to change**. A clear orchestrating function can keep the step order; meanwhile, the details of validation, pricing, payment, and notification should be evaluated to see whether they have an appropriate owner.

### 3.3. Comments Explaining Obscure Variables or Parameters

```java
// true = send confirmation; false = save only.
saveOrder(order, true);

// 2 = partial refund mode.
refund(payment, 2);
```

Intent is hard to read at the caller. You can consider **clearly named methods**, an enum, or an appropriate domain type, depending on whether the options represent independent behaviors or merely data values.

### 3.4. "Do Not Touch" Comments Without a Reason

```java
// DO NOT MODIFY THIS SECTION!!!
if (legacyFlag) {
    // ...
}
```

This comment signals **uncertainty or fear of change**. Investigate whether there are compatibility constraints, partner contracts, historical bugs, or missing tests. If so, document the exact **cause, impact scope, and how to verify**, instead of keeping a vague warning.

### 3.5. Outdated Comments or Comments Contradicting Current Behavior

```java
// Free shipping for orders from 500,000 VND.
return totalVnd >= 700_000L ? 0L : 30_000L;
```

This is a **contradiction that needs verification**, not a signal to immediately change the number to match the comment. The rule may have changed to 700,000 VND in a new requirement while the comment was forgotten. Or the code may be wrong and the comment still right. You must check specifications, tests, and history.

### 3.6. Commented-Out Code and Contextless TODOs

```java
// paymentGateway.charge(order); // Disabled previously?
// oldBillingClient.send(...);    // Still used?

// TODO: fix this logic later.
```

Commented-out code makes it hard for readers to distinguish the **live execution path** from old alternatives. Git history is usually better suited for storing discarded versions. As for a TODO, a helpful note should state **what remains to be done, its impact, and the condition for handling it**; if a valid issue exists, link to the issue.

Do not delete a "temporarily disabled" block on your own if it actually describes an operational safeguard that must be kept. Check the cause and callers first.

## 4. Running Example: A Discount Condition Explained by a Comment

Suppose an e-commerce application has an illustrative policy:

- The customer must be **active**.
- Total historical spending must be **1,000,000 VND or more**.
- Membership tier is **GOLD or PLATINUM**.
- When eligible, the order amount receives a **5% discount**, rounded down to whole VND.

These values are for lesson purposes only. Real-world rules may differ on how spending is calculated, when status is snapshotted, discount scope, and rounding.

### 4.1. Before Refactoring: Comment Translating the Logic

```java
final class LoyaltyPricing {
    // Returns the amount to pay after loyalty discount.
    static long amountToPay(Customer c, long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        // Active customer, spent at least 1 million,
        // and GOLD or PLATINUM gets 5% off.
        if (c.active() && c.lifetimeSpendVnd() >= 1_000_000L
                && (c.tier() == Tier.GOLD
                    || c.tier() == Tier.PLATINUM)) {
            // Compute discount by percentage.
            long discountVnd =
                Math.multiplyExact(subtotalVnd, 5L) / 100L;
            return subtotalVnd - discountVnd;
        }

        // If not eligible, keep original price.
        return subtotalVnd;
    }
}
```

The hard-to-understand part is not just the long lines. The function is **both deciding loyalty eligibility and performing the price calculation**. The comment tries to name the condition, but the parameter name `c`, hardcoded numbers, and long expression force callers to read the details to know the criteria.

### 4.2. Proposed After Refactoring: Naming the Decision

If determining eligibility is a meaningful rule that can be tested independently, you can write:

```java
import java.util.Objects;

enum Tier { BASIC, GOLD, PLATINUM }

record Customer(
    boolean active,
    long lifetimeSpendVnd,
    Tier tier
) {}

final class LoyaltyPricing {
    private static final long MIN_LIFETIME_SPEND_VND = 1_000_000L;
    private static final long DISCOUNT_PERCENT = 5L;

    static long amountToPay(Customer customer, long subtotalVnd) {
        Objects.requireNonNull(customer, "customer");

        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (!qualifiesForLoyaltyDiscount(customer)) {
            return subtotalVnd;
        }

        long discountVnd =
            Math.multiplyExact(subtotalVnd, DISCOUNT_PERCENT) / 100L;
        return subtotalVnd - discountVnd;
    }

    static boolean qualifiesForLoyaltyDiscount(Customer customer) {
        boolean preferredTier =
            customer.tier() == Tier.GOLD
            || customer.tier() == Tier.PLATINUM;

        return customer.active()
            && customer.lifetimeSpendVnd() >= MIN_LIFETIME_SPEND_VND
            && preferredTier;
    }
}
```

In the refactored version:

- `amountToPay` reveals its intent: **if not eligible, keep the price unchanged; if eligible, apply the discount**.
- `qualifiesForLoyaltyDiscount` names a meaningful decision.
- `preferredTier` explains a **group of conditions** instead of a comment translating each operator.
- Both values `MIN_LIFETIME_SPEND_VND` and `DISCOUNT_PERCENT` are named, clarifying their roles.

Still, you must ask **who owns the eligibility policy**. If multiple other flows also need this rule, a standalone `LoyaltyEligibilityPolicy` might make sense. If there is only one simple function, splitting into multiple classes may not be warranted.

**Limitation of the example:** `Math.multiplyExact` can throw an exception when the subtotal is very large; overflow handling and rounding must be confirmed against the monetary contract. The code only illustrates naming and separating responsibilities, not a complete discount model.

### 4.3. Why Shouldn't You Delete All Comments?

Suppose the policy has a contractual exception: **paid orders must preserve the discount confirmed when the order was placed**, even if the membership tier changes later.

A comment explaining the reason may be essential near where the result is finalized:

```java
// For already issued invoices, display the discount amount locked on the order.
// Do not recalculate from the current membership tier, because historical
// results must match the transaction record at confirmation time.
Invoice invoice = invoiceFactory.fromSettledOrder(settledOrder);
```

The name `fromSettledOrder` expresses the action, while the comment preserves the **temporal consistency rule**. If this rule already has a business specification or architecture decision document, point to the trusted source in the project.

This is a **valuable comment**, not a smell just because it is long.

## 5. Verifying with Tests: Do Clear Names Really Preserve Behavior?

When extracting a condition into a named function, you must verify that the **logical expression is unchanged**. Changing parentheses or replacing `&&` with `||` can completely alter who qualifies.

### 5.1. Decision Table According to the Example's Assumptions

| Active? | Lifetime spend | Tier | Eligible? | Amount after discount if subtotal is 200,000 VND |
| --- | ---: | --- | --- | ---: |
| Yes | 1,000,000 VND | GOLD | Yes | 190,000 VND |
| Yes | 1,000,000 VND | PLATINUM | Yes | 190,000 VND |
| Yes | 999,999 VND | GOLD | No | 200,000 VND |
| No | 2,000,000 VND | PLATINUM | No | 200,000 VND |
| Yes | 2,000,000 VND | BASIC | No | 200,000 VND |

The table expresses the **illustrative specification**: all three conditions (active, spend threshold, matching tier) are required, with two valid options for tier.

### 5.2. JUnit 5 Unit Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LoyaltyPricingTest {
    @Test
    void appliesDiscountAtMinimumSpendForGoldCustomer() {
        Customer customer = new Customer(true, 1_000_000L, Tier.GOLD);

        assertTrue(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
        assertEquals(190_000L,
            LoyaltyPricing.amountToPay(customer, 200_000L));
    }

    @Test
    void rejectsCustomerJustBelowSpendThreshold() {
        Customer customer = new Customer(true, 999_999L, Tier.GOLD);

        assertFalse(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
        assertEquals(200_000L,
            LoyaltyPricing.amountToPay(customer, 200_000L));
    }

    @Test
    void inactivePlatinumCustomerIsNotEligible() {
        Customer customer = new Customer(false, 2_000_000L, Tier.PLATINUM);

        assertFalse(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
    }

    @Test
    void activeBasicCustomerIsNotEligible() {
        Customer customer = new Customer(true, 2_000_000L, Tier.BASIC);

        assertFalse(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
    }

    @Test
    void rejectsNegativeSubtotal() {
        Customer customer = new Customer(true, 2_000_000L, Tier.GOLD);

        assertThrows(IllegalArgumentException.class,
            () -> LoyaltyPricing.amountToPay(customer, -1L));
    }
}
```

The tests demonstrate the correctness of the condition **according to the described example**. They do not yet cover all currency rules, null inputs, concurrency, or transaction history. In a real project, tests must reflect the confirmed specification, not merely mirror the current way the code is written.

### 5.3. When a Comment Contradicts the Code

Suppose a comment reads "discount for all GOLD customers", yet the code also requires lifetime spending of at least one million VND.

Do not pick either the comment or the code as "truth" by intuition. You need to:

1. Find the active business decision and its effective date.
2. Check whether earlier tests asserted the spending condition.
3. Read the commit/PR that added the condition or edited the comment.
4. Clarify whether this is an **outdated comment** or a **logic bug**.
5. Update code, tests, and comment to match **once the right specification is known**.

If you only change the comment while the logic is wrong, the business bug remains. If you change the logic to match an old comment, you may introduce a new bug.

## 6. Comments That Must Be Kept Because Function Names Cannot Replace Them

A readable codebase usually has few **comments narrating operations**, though not necessarily few comments overall.

### 6.1. Explaining *Why* an Unusual Behavior Exists

```java
// The partner may resend the same event ID on retry.
// Update state only on the first receipt to avoid crediting the balance twice.
if (processedEventIds.add(event.id())) {
    balanceLedger.apply(event);
}
```

This comment describes an **integration contract and its consequence**. However, the example only illustrates the idea of idempotency within a single process: an in-memory `Set` is not enough to guarantee idempotency across multiple instances, restarts, or concurrent transactions. A real system needs an appropriate persistence and synchronization mechanism.

If there is partner documentation or a reliable incident report, the comment should point to that source rather than turning into an unverified assertion.

### 6.2. Warning About Technical Trade-Offs or Algorithm Limits

For example, a function uses extra memory to reduce runtime, or intentionally sorts data before comparing because an external API does not guarantee order. A comment can explain **the choice and the consequence of removing that step**.

The function name `sortBeforeMatching` tells you the action, but does not always convey the reason "so results are deterministic across runs".

### 6.3. Public Contracts, Units, Exceptions, and Side Effects

```java
/**
 * Returns the shipping fee locked in at order confirmation time.
 *
 * @return Amount in VND, not recalculated under the current policy.
 * @throws IllegalStateException if the order has not been confirmed yet.
 */
long settledShippingFeeVnd() {
    // ...
}
```

Javadoc is useful when API users need to know **call preconditions, units, failure cases, and result stability**. If Javadoc merely says "returns shipping fee" when the method name is already clear, it adds less value.

### 6.4. Business, Legal, or Legacy Compatibility Decisions

Exceptions regarding tax calculation timing, refund policies, rounding rules, file versions, legacy data, or external protocols may require notes explaining their origin.

However, comments do not replace official documentation. When appropriate, link to a **requirement ID, architecture decision, issue, or test** that actually exists; do not fabricate fake links just to make a comment look credible.

### 6.5. Difficult Algorithms Needing Proofs or References

Bit-level optimizations, numerical computations, concurrency protocols, or algorithmic transformations may require explanations of **invariants, convergence conditions, numerical handling, and mathematical foundations**. Forcing such an algorithm into many tiny functions just to eliminate comments can make the line of reasoning harder to follow.

**Criterion for keeping a comment:** it carries information that **cannot be expressed clearly by code through a reasonable structural change**, and that information is still confirmed to be accurate.

## 7. Comments Can Be a Symptom of Other Smells

Comments masking obscure code often **co-occur with**, though are not identical to, other responsibility-related code smells.

| Related smell | Common comment symptom | Question to verify |
| --- | --- | --- |
| **Long Method** | Multiple "Step 1, 2, 3" comments dividing a function into logical blocks | Are the blocks a unified algorithm or multiple separable responsibilities? |
| **Large Class** | Comments marking "Email section", "Payment section", "Reporting section" in one class | Does the class change for multiple independent reasons? |
| **Duplicate Code** | The same comment and business formula copied across multiple files | Do those places actually share the same business rule? |
| **Feature Envy** | Comments explaining a series of getters on another object before computing | Does the behavior belong to that other object or a separate policy? |
| **Shotgun Surgery** | Comments saying "remember to update files X, Y, Z when changing the rule" | Is one decision implemented in scattered places, risking missed updates? |
| **Long Parameter List / Flag Argument** | Comments decoding `true`, `false`, `1`, `2` of an API | Can intent be clarified with named methods, enums, or value objects? |

Example:

```java
// When changing the fee threshold, also update
// EmailFormatter and InvoiceRenderer.
if (subtotalVnd >= 500_000L) {
    // ...
}
```

This comment is evidence worth investigating for **Shotgun Surgery** or **rule-level Duplicate Code**. If this truly is a shared policy, look for a **single responsible source** and corresponding tests. However, changing UI, API, and tests across multiple layers is normal; not every comment listing multiple files proves a smell.

## 8. Choosing a Refactoring Technique Based on Root Cause

The goal is to make **intent clearer and responsibilities easier to change**, not to delete every `//`.

| Verified cause | Appropriate direction | What to avoid |
| --- | --- | --- |
| Ambiguous function, variable, or parameter names | **Rename Method / Rename Variable / Rename Parameter** | Renaming just to look nice while still hiding an important decision |
| Long condition describing a meaningful rule | **Extract Method** or **Introduce Explaining Variable** | Extracting many helpers that only return an expression with no standalone meaning |
| Magic numbers, option-encoding strings, or units | Named constants, **enum/value object** when the contract truly needs it | Merging two identical-looking values that belong to independent policies |
| One function with comments dividing unrelated steps | **Extract Method**, sometimes **Extract Class** or extracting a policy | Splitting by line count while ignoring side-effect ordering and invariants |
| Behavior belonging to another object's data or class | **Move Method** or a policy in the right owning place | Moving mechanically into an entity/DTO and breaking architectural boundaries |
| Same business rule explained via comments in multiple places | Centralize the decision and create consistent tests | Merging independent rules merely because their comments look alike |
| Comment explaining a verified contractual constraint | **Keep or rewrite the comment**, adding a link to the source of truth | Deleting business knowledge just to avoid having comments |
| Commented-out old code that no longer runs | Verify then remove dead code, relying on version history | Deleting a needed operational fallback without understanding why it exists |

### 8.1. Rename Before Creating a New Abstraction

If `x` is actually `eligibleSubtotalVnd`, renaming it can immediately remove the need for a comment saying "x is the post-promotion subtotal used for fee calculation".

Adding an `OrderPricingEligibilityContext` class just to hold `x` sometimes forces readers to take more steps to understand the code.

### 8.2. Extract Method for a Real Concept

A method like `qualifiesForLoyaltyDiscount` can be good if:

- The condition is a **named rule in the business domain**.
- Callers or tests need to understand and verify it independently.
- The rule may change independently of the percentage calculation.
- The new signature has clear inputs and outputs, with minimal hidden state dependencies.

Conversely, creating `isActive()` just to wrap `customer.active()` in one place may not help. The stopping point is when readers already understand without jumping through many helper layers.

### 8.3. Use Comments to Explain Remaining Constraints

After refactoring, you can still keep a comment:

```java
// Historical reports use the amount locked on the order,
// not recalculated from the current promotional program.
return settledOrder.discountVnd();
```

If this information is **concise, accurate, relevant, and non-obvious**, the comment is part of a maintainable design.

## 9. Verifying with Source Code, Tests, History, and Metrics

A useful suspicion needs to be more specific than "code has too many comments, clean it up". For example:

> "The `amountToPay` method has a comment explaining a long condition to determine whether a customer qualifies for a discount. When the membership policy changes, multiple callers might have to remember the same expression. I will inspect call sites, boundary tests, and change history to decide whether to name and centralize this rule."

### 9.1. Evidence from Source Code

Inspect the exact code snippet and its **callers**:

1. Which **condition, variable, or side effect** does the comment explain?
2. If you hide the comment, is the intent still visible from function/type names and layout?
3. Does the comment contain a **business requirement** or merely restate the operation?
4. Are copies of this condition and comment present in other classes?
5. Does the function or class have multiple logic groups that change independently?
6. Is there commented-out code or a TODO lacking completion criteria?
7. Are there error-handling, security, ordering, or backward-compatibility conditions that would be lost if refactored?

### 9.2. Evidence from Tests

Tests help distinguish **an accurate explanation** from **an unverified narration of behavior**.

| Suspicion | Tests or checks worth considering |
| --- | --- |
| Comment describing discount eligibility | Tests below/at/above threshold, membership tiers, and active status |
| Comment describing shipping fee | Tests for threshold boundaries, zones, discounts, and applicability rules |
| Comment on payment/persistence/notification order | Integration tests checking ordering, failures, and side effects |
| Comment on historical data | Tests confirming old transactions are not recalculated out of policy |
| Comment on idempotent handling | Retry/concurrency tests under realistic models, not just a single call |
| Comment on fallback or compatibility | Tests with legacy data versions, unknown cases, and failure conditions |

**Passing tests do not prove a comment is right** if the tests merely reproduce the old implementation. You must check the **business specification**; when the specification is unclear, you can add characterization tests to protect existing behavior during investigation, without calling that proof that the requirement is right.

### 9.3. Evidence from Change History

Commit/PR history can answer:

- When was the comment introduced and for **what problem**?
- Was the code changed many times while the comment was rarely updated?
- Have there been bugs caused by maintainers misunderstanding the condition or overlooking a constraint mentioned in the comment?
- Did multiple different methods change together for the same policy?
- Do issue IDs or documentation links inside the comment still exist and remain valid?

Do not treat a comment's creation date as the date of the business requirement. History can be affected by squashed commits, file copies, or formatting changes. **Read the diff content and accompanying decisions** before drawing conclusions.

### 9.4. Metrics Help Choose Where to Look, Not Decide Automatically

| Metric or signal | What does it suggest? | Limitation |
| --- | --- | --- |
| Comment-to-code line ratio | Areas worth reading, possibly heavy explanation | API docs or complex algorithms legitimately need many comments |
| Count of "TODO", "FIXME", "HACK" comments | Recorded technical debt hypotheses | Does not prove a bug or urgent need to fix |
| Condition complexity, nesting depth | Comments may be compensating for hard-to-read expressions | Valid algorithms can also be complex |
| Method/class length | Many section-dividing comments may reflect Long Method/Large Class | LOC does not measure number of responsibilities |
| Duplicated condition + comment occurrences | Same rule may have been copied | Two similar blocks may belong to independent policies |
| Frequency of comment-code divergence | Places where readers easily misread after changes | Still need to verify which one reflects the true spec |
| Regression bugs near vague comments | May demonstrate real maintenance cost | Cannot automatically blame the comment as root cause |

A tool cannot know whether a comment saying "for contract compatibility" truly reflects a still-active contract. **Metrics prioritize what to read; decisions rely on context.**

## 10. Process for Handling a Suspect Comment

Follow step by step:

1. **Pinpoint the signal.** Note which condition, variable, mode, or workflow the comment is explaining.
2. **Understand the real contract.** Identify inputs, outputs, exceptions, side effects, business decisions, and edge cases.
3. **Verify the comment.** Cross-check tests, requirements, callers, history, and documentation; distinguish accurate, wrong, or unclear info.
4. **Classify.** Is the comment telling *what/how*, preserving *why*, or outdated?
5. **Choose the smallest improvement.** Rename, explaining variable, Extract Method, Move Method, Extract Class, extract policy, rewrite comment, or keep as is.
6. **Protect behavior.** Test key rules and error paths before/after; when needed, also test boundary consistency.
7. **Update comments alongside code.** Remove repetitive or wrong parts; keep verified reasons and limits.
8. **Stop once code is clear and responsibilities are well-defined.** If further splitting creates extra helpers or deleting comments loses vital info, do not continue.

### Decision Diagram

```mermaid
flowchart TD
    A["Encounter a comment explaining a code block"] --> B{"Is the comment's information still accurate?"}
    B -->|"Unclear"| C["Verify requirements, tests, history"]
    C --> B
    B -->|"Wrong or outdated"| D["Confirm spec; update code/comment/tests to match"]
    B -->|"Accurate"| E{"Does the comment only restate what the code does?"}
    E -->|"Yes"| F{"Do names and code structure clearly express intent?"}
    F -->|"Not yet"| G["Rename / Extract Method / clarify responsibilities"]
    F -->|"Yes"| H["Consider removing redundant comment"]
    E -->|"No"| I{"Does the comment hold a reason or constraint worth knowing?"}
    I -->|"Yes"| J["Keep and clarify source, scope, conditions"]
    I -->|"No"| K["Re-evaluate the usefulness of the comment"]
    G --> L["Run tests and review readability"]
    H --> L
    J --> L
    K --> L
    D --> L
```

The diagram is a **tool for asking questions**. If business verification is not complete yet, do not change logic on your own just because the code looks hard to read.

## 11. When Not to Edit Comments or Over-Refactor

In some cases, the sensible decision is to **keep as is** or make only a minimal improvement.

**Algorithms with proofs:** A comment explaining loop invariants, convergence conditions, or time/space trade-offs may be more valuable than extracting many tiny functions.

**Sensitive contracts:** Comments about currency units, retry safety, settled data, access permissions, or error-handling rules can prevent readers from casually "simplifying" and changing behavior.

**Already clear code:** If a comment is just a brief structural guide without contradictions or high maintenance cost, deleting it at all costs yields little benefit. Still, consider length and accuracy.

**Insufficient information:** When you cannot verify why a workaround exists, explicitly note the missing evidence and plan to find the official source instead of deleting it yourself.

**Narrow change scope:** An urgent bug fix may only need correcting a wrong comment alongside tests; extracting an entire class does not belong in the safe scope of that change.

The stopping point of refactoring is not "reaching 0 comments". The stopping point is **code that expresses intent and responsibilities, key constraints clearly documented, behavior protected, and no strong reason to split further**.

## 12. Common Pitfalls

1. **"Lots of comments means bad code."** Comments may be API documentation, algorithm explanations, or valuable business constraints.
2. **"Just delete the comments and the smell is gone."** If obscure names, long conditions, and overlapping responsibilities remain, the problem is unresolved.
3. **"Renaming is enough in every situation."** Scattered responsibilities may require Move Method, Extract Class, or a policy with a clear owner.
4. **"Comments are always right because they were written first."** Comments can become outdated, wrong, or describe an expired policy.
5. **"Code is always right because tests are green."** Tests may lack edge cases or merely record old behavior.
6. **"Extracting every condition into many tiny methods."** This can break logical flow and increase navigation overhead.
7. **"Every TODO is technical debt that must be fixed immediately."** You must determine risk, impact, and prioritization criteria.
8. **"Seeing a comment mention multiple files definitely means Shotgun Surgery."** Coordinated updates across UI, API, schema, and tests may be legitimate; check whether the same rule is implemented multiple times.
9. **"With Git, all historical comments are redundant."** Git stores revisions; necessary comments can explain the **current reason** behind a decision that a diff does not fully convey.
10. **"You can mix refactoring with business logic fixes."** Changing structure for readability differs from changing discount eligibility, fee thresholds, or error handling; verify each goal separately.

## 13. Practice Exercises

### Scenario A — Comment Explaining an Expression

```java
// Customer qualifies for credit purchase if not locked, verified,
// and credit limit is large enough.
if (!c.locked() && c.verified()
        && c.creditLimitVnd() >= order.totalVnd()) {
    approveCreditPurchase(order);
}
```

Answer:

1. Does the comment explain *what the code does* or *why it must do so*?
2. Should we name it `eligibleForCreditPurchase` or `canPurchaseOnCredit`? Why?
3. Should the behavior live on `Customer`, `CreditPolicy`, or an orchestrator class? What additional information is needed?
4. Which tests protect the case where the credit limit is **equal to** the order total, the customer is locked, or the customer is unverified?

**Hint:** A function name can improve readability, but ownership depends on context: credit purchase eligibility might be a policy that changes independently or requires additional transaction data.

### Scenario B — Comment Contradicting the Code

```java
// Free shipping for orders from 500,000 VND.
return subtotalVnd >= 700_000L ? 0L : 30_000L;
```

Outline the process to verify **which number is right**. What kinds of documents, tests, and commits would you inspect? If the comment turns out to be outdated, where do you fix it? If the code turns out to be wrong, how do you separate fixing the business bug from cleaning up the code?

**Hint:** Do not adjust the constant merely because you trust a comment. Determine the specification and effective date first.

### Scenario C — Comment That Should Not Be Deleted

```java
// Use the amount locked at order placement time.
// Do not recalculate at invoicing because shipping policy
// may have changed after the transaction.
return order.settledShippingFeeVnd();
```

Does the comment repeat the method name? What **temporal constraint information** does it carry? Should you link a policy document or add tests verifying that historical invoices retain their original amount?

**Hint:** Even though the name `settledShippingFeeVnd` is already clear, the comment about **why it is not recalculated** can still be useful.

### Scenario D — Comments Dividing Regions in One Class

An `OrderManager` class has several section comments: "Validation", "Pricing", "Email", "Analytics", "Refunds". Each section already has over ten methods and is frequently edited by different teams.

Analyze:

1. What signals of **Large Class** and **Long Method** are present here, if any?
2. How can you use history to check whether the sections have **independent reasons to change**?
3. When should you Extract Class versus only renaming methods or keeping an orchestrator class?
4. What kinds of tests do you need to avoid breaking the order of payment, data persistence, or notifications?

### Capstone Exercise: Build a Diagnostic Profile

Pick one comment in the codebase you are studying. Record:

| Item | Required notes |
| --- | --- |
| Code/comment | Location, summary of content, caller scope |
| Suspect signal | Is the comment translating an expression, stating a reason, or outdated? |
| Evidence from code | Variable names, nesting level, responsibilities, side effects |
| Evidence from tests | Boundary behaviors and invariants already/not yet protected |
| Evidence from history | Related commit/PR, or explicitly note not yet checked |
| Counter-evidence | What critical constraint in the comment must be preserved? |
| Choice | Rename, Extract, Move, keep/rewrite comment, or leave unchanged |
| Stopping condition | Code is clearer, reason is preserved, meaningful tests pass |

A conclusion to **"keep the comment because it explains a contract and is protected by tests"** is completely valid when backed by evidence. The goal is to improve maintainability, not to minimize comment count.

## Takeaways

**A comment is a signal worth investigating when it has to decode obscure code in place of clear naming and structure.** Distinguish operation-narrating comments from knowledge explaining *why*; inspect callers, verify tests, specifications, and history before editing. Choose **Rename, Extract Method, Move Method, Extract Class, or a properly owned policy** when they genuinely improve responsibilities and changeability. Keep comments that protect essential business knowledge, contracts, and technical trade-offs; do not clean up code mechanically.
