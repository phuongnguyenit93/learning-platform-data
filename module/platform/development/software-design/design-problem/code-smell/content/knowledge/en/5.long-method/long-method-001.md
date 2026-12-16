# Identifying Long Function / Long Method by Responsibility

## Learning Objectives

After this lesson, you will be able to:

- Explain what **Long Function / Long Method** is and why **line count is only an initial signal**, not the exact definition of the smell.
- Distinguish **a single responsibility** from **a processing step**, and recognize different reasons to change mixed within the same function.
- Read code to spot signs: multiple abstraction levels, conditional branches, intermediate state, external dependencies, and side effects.
- Verify suspicions using **business context, tests, change history, and metrics**, avoiding mechanical conclusions or refactorings.
- Know when to consider **Extract Method**, **Extract Class**, **Move Method**, extracting policies, or keeping the function as is.

## 1. What Is Long Function / Long Method?

**Long Function** and **Long Method** usually refer to the same type of code smell: a unit of processing containing too many details, making it hard for readers to understand its purpose, predict the impact of changes, or test important rules in isolation.

- A **Function** is typically a standalone function or a function passed as a value.
- A **Method** is a function belonging to an object or a class.
- In this lesson, the term **function** is used for both cases.

A 100-line method might be **a clear algorithm**. A 15-line method might simultaneously validate permissions, calculate pricing, mutate storage state, and send notifications. Therefore, a more important question than "how many lines long is the function?" is:

> **What decision or outcome is this function responsible for, and how many independent reasons force it to change?**

When multiple parts of the same function belong to business or technical decisions with different lifecycles, changes easily affect one another. This is the core of identifying Long Method **by responsibility**.

### Distinguishing Length from Responsibility

| Characteristic | What Is Observed | Enough to Conclude It Is a Long Method Worth Refactoring? |
| --- | --- | --- |
| Function has 150 lines | Large size | **Not enough**; need to inspect the algorithm and responsibilities |
| Function has 8 business blocks | Multiple groups of steps | **Not enough**; may be a unified orchestration workflow |
| Function handles pricing, payment, and email | Multiple kinds of decisions, dependencies, and side effects | **Suspicious** if the rules are implemented directly inside the same function |
| 20-line function that changes for tax policy, access permissions, and report formatting | Multiple independent reasons to change | May **violate responsibility boundaries even if not long** |
| Long function that only performs a step-by-step parsing algorithm | Same goal, same reason to change | May be kept as is if still easy to understand and test |

**A smell is a hypothesis about maintenance risk, not a proven bug.** To confirm a meaningful risk, you need to read the context and observe actual changes.

## 2. What Does "One Responsibility" Really Mean?

In software design practice, a responsibility is not necessarily a single statement, processing step, or operation. Think of it as **a role or an explainable reason to change** in the system.

For example, an order placement flow consists of:

1. Validating the order.
2. Calculating price and shipping fee.
3. Charging payment.
4. Saving the transaction result.
5. Notifying the customer.

An **orchestrating method** that calls these five steps can have **one reasonable responsibility**: orchestrating the order placement workflow. However, if that same method implements all address validation rules, discounts, shipping fees, payment mechanics, SQL, and email templates, it holds more types of knowledge and reasons to change than the orchestration responsibility.

### Three Questions to Identify Boundaries

**(1) Who or what forces the code to change?**

- Business staff change the free shipping threshold.
- The payments team changes the payment gateway.
- The operations team changes the email template.
- The database team switches from direct storage to storing through an adapter.

If the same function is repeatedly modified for these independent requests, that is evidence worth investigating.

**(2) What question is each block answering?**

- "Is the order eligible?" is a business validation decision.
- "How much must be paid?" is a pricing decision.
- "How should the payment service be called?" is an interaction with the payment system.
- "How should the notification be sent?" belongs to the communication responsibility.

Blocks may serve the same use case without needing to live in **the same detailed implementation function**.

**(3) Can one block be understood, tested, or changed without knowing all the remaining blocks?**

If testing the discount policy always requires spinning up a database connection and mocking email and the payment gateway, it is likely that the boundary between pure computation and side effects is unclear.

**Note:** "One responsibility" is not a step-counting rule. An orchestrating function can call multiple components and still have only one reason to change: **the order and conditions of the workflow**.

## 3. Signals from Source Code

To diagnose Long Method by responsibility, look for **concurrent** signals rather than relying on a single metric.

### 3.1. Mixing Multiple Abstraction Levels

A function might open with business-level intent ("process order"), drop into low-level details ("read JSON field", "concatenate SQL string", "format HTML"), and then return to a business-level question ("does a VIP customer get free shipping?").

The reader is forced to switch constantly between **purpose** and **mechanism**. This is a sign that a block of logic may deserve its own name or belong to another component.

### 3.2. Branches Changing for Different Rules

One group of `if/else` statements checks promo codes, another selects the payment gateway, and another selects the email template. Do not just count branches; determine **who owns each decision** and whether they share a reason to change.

### 3.3. Many Intermediate Variables to Keep in Mind

The function has variables such as `subtotal`, `discount`, `eligibleTotal`, `shippingFee`, `paymentStatus`, `savedOrder`, and `notificationResult`; some variables are updated again in distant sections.

Pay special attention when:

- A variable changes meaning throughout the function.
- An early branch sets a flag that affects behavior much later at the end.
- Editing one section requires remembering invariants relied upon by other sections.
- Long-lived local variables actually represent a business object with its own responsibility.

### 3.4. Mixing Computation with Side Effects

**Pure computation** that returns results from inputs is usually easier to test and reason about than logic that simultaneously reads/writes a database, makes HTTP calls, sends emails, and mutates global state.

A function needing side effects is not inherently bad. Problems arise when side effects obscure rules, execution order, and error handling.

### 3.5. A Function Hard to Name Accurately

If names like `processEverything()`, `handleData()`, or `doWork()` are the only way to cover everything in the function body, the function may be carrying multiple goals. However, a name like `processOrder()` can still be valid for **an orchestrating function** if the details already live in components with clear responsibilities.

### 3.6. A Small Change Touches Multiple Areas in the Same Function

Look at actual commits or pull requests: if every pricing policy tweak forces developers to edit a branch at the top of the function, a branch in the middle, and notification formatting at the bottom, that is a more reliable signal than the function merely exceeding a 50-line threshold.

## 4. Example: An Order Placement Function Containing Multiple Decisions

Consider the following simplified Java code. This is an **illustration of responsibility organization**; the types `OrderDraft`, `PaymentGateway`, `OrderRepository`, `EmailSender`, and helper methods are assumed to exist in the application.

```java
class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;
    private final EmailSender emailSender;

    Receipt placeOrder(OrderDraft draft) {
        // A. Validate order data.
        if (draft.items().isEmpty()) {
            throw new IllegalArgumentException("Empty order");
        }
        if (draft.customerEmail() == null
                || draft.customerEmail().isBlank()) {
            throw new IllegalArgumentException("Missing email");
        }

        // B. Subtotal, discount, shipping fee.
        long subtotal = 0L;
        for (OrderItem item : draft.items()) {
            if (item.quantity() <= 0 || item.unitPriceVnd() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
            subtotal += item.unitPriceVnd() * item.quantity();
        }

        long discount = draft.hasPromotionCode()
                ? subtotal / 10
                : 0L;
        long eligibleTotal = subtotal - discount;
        long shipping = eligibleTotal >= 500_000L
                ? 0L : 30_000L;
        long payable = eligibleTotal + shipping;

        // C. Call the payment system.
        PaymentResult payment =
                paymentGateway.charge(draft.paymentToken(), payable);
        if (!payment.approved()) {
            throw new PaymentDeclinedException();
        }

        // D. Record transaction result.
        OrderRecord saved = orderRepository.save(
                draft, payable, payment.transactionId());

        // E. Notify the customer.
        emailSender.sendConfirmation(
                draft.customerEmail(), saved.orderNumber(), payable);

        return new Receipt(saved.orderNumber(), payable);
    }
}
```

This method may work correctly for typical examples. Pointing out an "excessively high line count" still does not explain the **risk** accurately. Let us separate the types of responsibilities currently coexisting.

| Block | What It Is Doing | Potential Independent Reason to Change |
| --- | --- | --- |
| A — Order Validation | Defines a valid order | Customer/order data rules change |
| B — Pricing | Calculates discount and shipping fee | Promotions or fee thresholds change |
| C — Payment | Calls payment gateway, handles decline | Provider API, error/payment handling changes |
| D — Persistence | Writes transaction data | Schema or storage model changes |
| E — Notification | Sends confirmation email | Notification template and channel change |
| Entire method | Orchestrates business sequence | Order placement workflow changes |

In this example, **orchestration** may be an appropriate responsibility for `CheckoutService`; however, **details of pricing rules, validation, and notification formatting** likely belong in other components.

### Specific Problems That Can Arise

- Changing the free shipping threshold forces edits inside a method that also handles payment and email.
- To unit test the amount right at the 500,000 VND threshold, a test going through `placeOrder()` has to mock the payment gateway, repository, and email.
- Email failure after charging payment and saving the order requires a separate business decision about retries or notification status. This is a **workflow risk** and must not be altered arbitrarily when refactoring just to extract functions.
- The formula may be duplicated on the quote screen or invoice generation, leading to **Duplicate Code** and risking **Shotgun Surgery** later.

**Example scope:** integer VND values and simple formulas are only for clarifying responsibilities; in reality, you need to consider overflow, rounding policies, discount eligibility conditions, and the point at which prices are finalized.

## 5. Reading the Same Function Through a Responsibility Lens

Instead of starting with "split the function into five parts because there are five comments," build a **responsibility map**.

```mermaid
flowchart TD
    A["CheckoutService.placeOrder()"] --> B["Validate order"]
    A --> C["Make pricing decision"]
    A --> D["Charge payment"]
    A --> E["Record transaction result"]
    A --> F["Send confirmation"]
    B -. "Validation rules change" .-> G["Reason to change"]
    C -. "Pricing policy changes" .-> G
    D -. "Payment gateway changes" .-> G
    E -. "Persistence changes" .-> G
    F -. "Notification changes" .-> G
```

For each logical region, write one line:

> **What question does this region answer? Who might ask for it to change? What data does it use, what result does it return, and what side effects does it have?**

For example:

- Pricing answers "how much must the order pay?", uses the item list and policy, and returns an amount breakdown.
- Payment answers "can the confirmed amount be collected?", uses the amount and payment token, and communicates with an external provider.
- Notification answers "what information does the customer need to receive?", uses finalized transaction data, and has the side effect of sending a message.

The goal is to find **stable boundaries** aligned with reasons to change, not to create tons of methods that are each only a few lines long.

## 6. A Long Function Can Still Be Reasonable

Having many lines does not automatically mean there is a smell that needs fixing.

### Case A: A Cohesive Algorithm

Consider a programming language token scanner algorithm: iterating character by character, maintaining lexer state, handling strings, escapes, numbers, and comments. The function can be long because there are many syntax cases, yet all serve **one responsibility: producing tokens accurately according to the grammar**.

Consider:

- Do the branches belong to the same algorithm specification?
- Is there a state transition table or another organization that makes it easier to understand?
- Would splitting it make state flow harder to follow or increase the parameter count?
- Are tests by syntax group and edge cases already sufficient?

If a function is long yet clear, well-tested, and rarely mis-edited, **keeping it as is can be reasonable**.

### Case B: A Multi-Step Orchestration Function

```java
Receipt placeOrder(OrderDraft draft) {
    ValidatedOrder order = validator.validate(draft);
    PriceBreakdown price = pricing.calculate(order);
    PaymentResult payment = payments.charge(order, price);
    OrderRecord saved = orderStore.record(order, price, payment);
    notifications.sendConfirmation(saved);
    return receiptFactory.from(saved);
}
```

This is an **orchestration flow sketch**. Although it has five calls, the method has one readable responsibility: **executing the order placement workflow**.

The snippet above **is not an automatic replacement** for the example in section 4: a real implementation must preserve error conditions, side-effect ordering, payment data, and return values. Clear function names alone do not guarantee good design; you must check what responsibilities the called components actually own.

### Case C: Auto-Generated Code

Code generated by compilers, schema generators, or client generation tools can be long by pattern. Editing generated code directly is usually unsustainable; you need to adjust the generation source or configuration. The LOC count of generated code should not be judged the same way as human-written business code.

## 7. A Short Function Can Still Hold Multiple Responsibilities

Consider a short method:

```java
void updateCustomer(Customer customer) {
    security.checkPermission(customer);
    repository.update(customer);
    mailingList.sync(customer);
    auditLog.append(customer);
}
```

Four calls are not automatically a smell. If the function's job is to orchestrate the **update customer use case**, this may be the right design. However, if it decides authorization rules, schema mapping, email content, and auditing through helper functions with mixed responsibilities, the problem still exists even though the function body is short.

Therefore, there are two symmetrical mistakes:

1. **Measuring lines to conclude a long function is bad.**
2. **Extracting functions to make them short and concluding responsibilities are clear.**

A system can look "good" by LOC and still be hard to maintain if policies lack an owner, dependencies point the wrong way, or a single change requires editing many functions.

## 8. Diagnosing with Context, Tests, and Change History

### 8.1. Identifying Evidence in Code

Read **both the function body and its callers**. Questions to ask:

1. Which variables serve only the same rule? Can they be grouped into meaningful inputs/outputs?
2. Are the `if/else` branches based on **the same policy**, or multiple independent policies?
3. Are many methods of external classes accessed just to process one of their rules (**Feature Envy**)?
4. Which sections return values, and which have side effects? Can each section be checked independently?
5. When an external operation fails, what invariants must the function maintain (money, inventory, order status)?
6. Does a responsibility already have another owner? Would extracting more create **Duplicate Code** or violate architectural boundaries?

From these findings, form a **testable hypothesis**, for example:

> `placeOrder()` implements the shipping fee policy directly inside the payment flow. When the fee threshold changes, the team must edit the transactional function and set up multiple dependencies to test it. I will confirm the fee conditions, read the call sites, and check boundary tests before proposing to extract the policy.

### 8.2. What Do Tests Help Verify?

Tests serve two roles:

- **Protecting behavior** before and after structural reorganization.
- **Revealing responsibility isolation**: does a test for a calculation need to boot up the entire payment flow or send emails?

If the pricing part can be extracted into a pure function with clear inputs and outputs, testing boundary conditions is usually easier. However, tests may **lack assertions** or only confirm current behavior without necessarily matching requirements.

Example of an illustrative policy:

- Use integer VND with no fractional part.
- 10% discount on the item subtotal if the order has a promo code; round down to VND.
- Shipping fee is 30,000 VND if **total after discount** is under 500,000 VND; free if 500,000 VND or more.
- Only consider non-negative item subtotals.

A pure calculation function to illustrate writing isolated tests:

```java
final class CheckoutPricing {
    static long payableVnd(long subtotalVnd, boolean hasPromotion) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        long discountVnd = hasPromotion ? subtotalVnd / 10 : 0L;
        long eligibleVnd = subtotalVnd - discountVnd;
        long shippingVnd = eligibleVnd >= 500_000L ? 0L : 30_000L;
        return Math.addExact(eligibleVnd, shippingVnd);
    }
}
```

The following JUnit 5 tests express **the expected behavior of the example**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CheckoutPricingTest {
    @Test
    void chargesShippingJustBelowThreshold() {
        assertEquals(529_999L, CheckoutPricing.payableVnd(499_999L, false));
    }

    @Test
    void waivesShippingExactlyAtThreshold() {
        assertEquals(500_000L, CheckoutPricing.payableVnd(500_000L, false));
    }

    @Test
    void promotionCanMoveOrderBelowThreshold() {
        // 500_000 - 10% = 450_000; add 30_000 shipping fee.
        assertEquals(480_000L, CheckoutPricing.payableVnd(500_000L, true));
    }

    @Test
    void promotionStillQualifiesForFreeShipping() {
        // 600_000 - 10% = 540_000, meets free shipping threshold.
        assertEquals(540_000L, CheckoutPricing.payableVnd(600_000L, true));
    }
}
```

**Scope warning:** the code is an example for the lesson, not a real project policy. A real system might apply the threshold before discount, support multiple item types, multiple tax/fee tiers, or store finalized amounts. You must **confirm the business contract** before writing expected values.

A test that only checks the result of the calculation function does not protect the complete order placement flow. For this example, **integration tests** are still needed for charged/saved/confirmed values and failure cases related to payment, order persistence, and notification.

### 8.3. Using History to Find Reasons to Change

Git history can help answer: **in recent changes, what types of requests caused a function to be edited?**

Suppose history shows (illustrative, not data from the active repository):

| Edit | Content | Affected Code Area |
| --- | --- | --- |
| A | Change shipping fee threshold | Pricing branch in `placeOrder()` |
| B | Replace payment gateway API | Payment interaction branch in the same function |
| C | Add address validation requirement | Validation branch in the same function |
| D | Change email structure | Notification branch in the same function |

Four unrelated requests affecting the same function body are evidence **supporting** the hypothesis that independent details are piling into one place.

However, you need to inspect **diff content and commit rationale**:

- An orchestrating method changing only call sites or step order because a use case changed can be reasonable.
- A commit reformatting an entire file does not indicate that multiple responsibilities must change together.
- Projects with short history or frequent squashed commits may not provide enough data.
- A function that rarely changes is not guaranteed to be good; it might simply be in an area without further development.

Thus, history is **supplementary evidence**, not a verdict tool.

### 8.4. Metrics Are Useful but Do Not Replace Responsibility Assessment

| Metric | Can Indicate | Limitation |
| --- | --- | --- |
| **LOC (line count)** | Function requires reading a lot of information | Does not distinguish one algorithm from multiple responsibilities |
| **Cyclomatic complexity** | Many decision branches and independent execution paths | Essential algorithmic complexity can still be high |
| **Cognitive complexity** | Difficulty following nested branches, conditions, and control flow | Does not know business boundaries or rule owners |
| **Number of parameters, temp variables, reassigned variables** | Amount of context the reader must hold | Many variables can be reasonable for clear calculation |
| **Fan-out / external dependencies** | Function interacts with many components | A valid orchestrating function can also have many dependencies |
| **Test coverage** | Portion of code executed by tests | Does not guarantee sufficient assertions or correct behavior |
| **Edit frequency and request types** | Areas frequently impacted | Frequently edited files may simply be under active development |

**There is no universal threshold** such as "functions over 30 lines must be split" or "more than 5 branches is wrong." Internal thresholds can be used to **prioritize investigation**, but decisions must be based on risk, clarity, business characteristics, and confidence when changing code.

## 9. Choosing Refactoring Techniques by Root Cause

A technique is only useful when it solves **the root cause making the function hard to understand or hard to change**.

| Verified Situation | Approach to Consider | Sign of Success |
| --- | --- | --- |
| Meaningful steps expressed at an overly detailed level | **Extract Method** to give each step a clear name | High-level function speaks about intent; small steps have understandable contracts |
| A pure computation area mixed with I/O | Extract calculation into a **pure function** or appropriate policy | Rule tests do not need to mock payment, DB, or email |
| Method accesses many fields of another object to process a rule belonging to it | **Move Method** or place behavior where the data is owned | Clear encapsulation boundaries, fewer unnecessary dependencies |
| Multiple responsibilities in the same class along with many long functions | **Extract Class** by reason to change | Groups of methods have clear roles and data |
| Many branches applying independent policy variants | Extract **policy/strategy** when variants genuinely have separate lifecycles | Adding a new variant touches little unrelated logic |
| Function is long due to a unified and easily testable algorithm | **May keep as is** or improve useful names/comments | Does not make algorithm flow harder to follow |

**Extract Method** does not automatically solve **Large Class** if all responsibilities remain inside the same class. Likewise, moving all code blocks into a `UtilityService` can blur responsibility boundaries even further.

### Refactoring with the Goal of Preserving Behavior

Proceed in a controllable sequence:

1. **Confirm current specification:** inputs, outputs, errors, interaction order, and side effects.
2. **Create protective tests:** unit tests for rules, integration tests for flows with external dependencies.
3. **Choose the smallest meaningful boundary:** for instance, extract only pricing before thinking about restructuring the whole system.
4. **Move related logic and data together:** avoid passing ten temporary variables from the old function to the new one if they form a single business concept.
5. **Run tests after changes:** verify both success and failure cases, finalized data, and side-effect ordering.
6. **Review the result:** can others find where the policy is managed? Did it add pointless dependencies or generic classes?

**Refactoring** preserves observable behavior under the confirmed contract. If you also change the free shipping threshold from 500,000 VND to 700,000 VND, that is a **business change** requiring new expected values; verify it separately to avoid confusing structural bugs with policy bugs.

### Caution with Transactions and Side Effects

Do not assume splitting `placeOrder()` into multiple calls is automatically safe. Real flows may contain invariants such as:

- Do not send payment confirmation when the transaction has not been approved.
- Do not automatically charge twice on retry.
- Information in the email must match the saved amount and status.
- If saving the order fails after charging payment, an appropriate recovery/reconciliation workflow is needed.
- If sending the email fails, a handling policy is needed without accidentally changing the order status.

**Replacing synchronous with asynchronous execution, changing interaction order, or altering transaction mechanisms** can change business and operational behavior. Those require separate decisions and separate tests; do not sneak them in as a "shorten the function" step.

## 10. Process for Diagnosing Long Method by Responsibility

You can practice in six steps:

1. **Mark functional regions.** Read the function and divide it into regions based on the decisions, data, and side effects handled.
2. **Assign a reason to change to each region.** State the type of request or stakeholder that could cause that region to change.
3. **Find dependency boundaries.** Identify which regions are pure computation, which access external systems, and the invariants between them.
4. **Verify via callers, tests, and history.** Check how the function is used, whether tests protect edge cases, and whether past changes actually collided with unrelated regions.
5. **Choose the smallest useful action.** Keep as is, rename/explain, Extract Method, Move Method, Extract Class, or extract policy depending on the root cause.
6. **Evaluate after the change.** Are fewer independent reasons forcing edits to the same function? Are tests and readability better? Did it break behavior or introduce new dependencies?

### Short Diagnostic Record Template

```text
Suspicion:
  Long Method in CheckoutService.placeOrder()

Observation:
  Same method implements validation, pricing, payment, persistence, email.

Hypothesis:
  Independently changing decisions make testing hard and raise the risk of mis-edits.

Code evidence:
  Specify blocks, callers, inputs/outputs, and side effects.

Test evidence:
  Need to mock three dependencies to test the fee policy in isolation.
  Test right at the fee threshold is not yet confirmed (if absent in practice).

History evidence:
  List commits/PRs per change type; state explicitly if not yet checked.

Counter-evidence:
  Part of the function body may be valid use-case orchestration.

Priority:
  Based on change frequency, impact, regression bugs, and test protection level.

Next step:
  Confirm pricing rules; protect with tests; extract pricing calculation if appropriate.
```

The record should include **counter-evidence** and unknown scope. This prevents the team from "trying to prove" every long function needs editing.

## 11. Common Mistakes

1. **Extracting every few lines into a function.** When function names are vague and readers must jump across files to understand a calculation, readability can worsen.
2. **Counting lines instead of counting reasons to change.** A long algorithm and a function holding many rules carry different risks.
3. **Moving code while keeping implicit data sharing.** Smaller functions remain hard to understand if they rely on flags or out-of-sight state.
4. **Putting every extracted piece into a generic utility class.** Easily forms a `Large Class` and loses rule ownership.
5. **Confusing orchestration with multiple responsibilities.** A use-case function calling other components can be the right design.
6. **Changing business logic during a planned refactor.** When editing pricing policy and extracting functions at the same time, test failures are hard to attribute.
7. **Testing only the happy path.** Functions involving payment, persistence, or notifications need tests for error boundaries and side effects too.
8. **Believing high coverage means safety.** Coverage does not prove sufficient assertions or specification-compliant behavior.
9. **Concluding solely from static analysis tools.** Metrics are useful for picking where to read, but context and change evidence are required.

## 12. Practice Exercises

For the following three descriptions, **do not conclude solely from length**:

| Function | Observed Characteristics | What Else Needs Investigation? |
| --- | --- | --- |
| `tokenize()` | 180 lines, manages lexer state, has syntax-based unit tests | Is this one clear algorithm or multiple mixed responsibilities? |
| `confirmOrder()` | 28 lines, calls validate, price, charge, save, notify | Is this a stable orchestrating function or are rules hidden across calls? |
| `generateInvoice()` | 70 lines, calculates tax, queries DB, builds PDF, sends email | Are the reasons to change independent? Are there tests checking amounts without PDF and email? |

Answer in turn:

1. How would you divide the logic regions and assign **responsibility names**?
2. When tax rules or shipping fee thresholds change, which part must be edited?
3. Are there side effects or finalized data that must be preserved?
4. Which boundary tests and integration tests are needed before extracting?
5. If you may make only **one small change**, which region and technique would you choose, and based on what evidence?
6. In which case would you decide to **keep the function as is**? State specific reasons.

Hint: `tokenize()` may be long yet unified around one responsibility; `confirmOrder()` may be short and still be reasonable orchestration; `generateInvoice()` shows signs of multiple reasons to change, yet you must read the code, specification, and tests before deciding. There is no answer based solely on line count.

## Key Takeaways

**Long Function / Long Method should be identified by responsibility, not by a rigid length threshold.** Identify the business decisions, reasons to change, abstraction levels, and side effects inside the function body; then cross-check callers, tests, history, and metrics to confirm risk. Choose **Extract Method, Extract Class, Move Method, or policy extraction** only when they make the design easier to understand, easier to change, and better at preserving behavior.
