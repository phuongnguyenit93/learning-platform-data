# What Is a Code Smell and Why Does Identifying It Matter?

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **code smell** is and distinguish it from a bug, a security vulnerability, and an intentional design decision.
- Recognize early symptoms of **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**.
- Explain why these signs increase the cost of change and maintenance risk, while knowing when they may be false alarms.
- Propose how to **verify using context, tests, change history, and metrics** before choosing a refactoring direction.

## 1. What Is a Code Smell?

A **code smell** (an indicator of potentially problematic code) is an observable characteristic in source code that makes us **suspect** the design or division of responsibilities is making it harder to understand, modify, test, or extend the system.

For example: an order-processing function validates data, calculates discounts, calls a payment gateway, writes to the database, and sends an email. That function may still return the right result for all current tests. However, every small change to discounts risks touching the payment or email flow. That way of organizing code deserves review.

The key point is: **a smell is a signal to investigate, not a conclusion that the code is wrong**. We must ask: *Who is responsible for this rule? When the rule changes, where do we need to make edits? What tests protect the current behavior?*

### How Is a Smell Different from Commonly Confused Issues?

| Concept | Nature | Example |
| --- | --- | --- |
| **Bug** | The system produces behavior that deviates from requirements. | An order of 600,000 VND is still charged a shipping fee even though the rule specifies free shipping starting from 500,000 VND. |
| **Code smell** | Code structure suggests risks to design or maintainability; behavior may still be correct. | The shipping fee formula exists in three places and all three currently produce the same result. |
| **Security vulnerability** | The system has a weakness that can be exploited. | User input is concatenated directly into an SQL query. |
| **Technical debt** | Future cost caused by a suboptimal technical or design decision; may be taken on intentionally. | The team temporarily leaves fee-calculation logic in the controller to meet a deadline, knowing future extensions will take extra effort. |
| **Style issue** | Code is inconsistent with reading/formatting conventions, not necessarily reflecting a design flaw. | A file uses a naming convention different from the project standard. |

A smell can be a *symptom* of technical debt, though the two concepts are not identical. And even though it is not a bug, a smell can still create conditions for bugs to appear when the system changes.

## 2. Why Do We Need to Identify Code Smells?

Most software outlives its initial deployment. Business requirements change, bugs need fixing, and new team members must understand the code. A design that is hard to change creates recurring costs in every development cycle.

### 2.1. Reducing the Cost of Understanding and Modifying Code

If a rule lives in a single component with clear responsibility, developers can easily locate where to make changes. Conversely, when they must trace through many conditional branches and unrelated classes, reading and comprehension time usually increases.

### 2.2. Limiting Bugs Introduced During Changes

Suppose the free-shipping threshold changes from **500,000 VND** to **700,000 VND**. If checkout, invoicing, and confirmation emails each compute the fee independently, a developer can easily miss one place. As a result, the system displays inconsistent amounts. **Duplicate Code** and **Shotgun Surgery** are two signals that may appear in this situation.

### 2.3. Clarifying Responsibilities and Boundaries of Change

A class that simultaneously handles discounts, payments, data persistence, and notifications has multiple different reasons to change. When responsibilities intertwine, modifying one feature can affect others. Identifying smells helps us ask again: *Which responsibilities truly belong to this component?*

### 2.4. Making Testing, Impact Analysis, and Handoff Easier

A code unit with a narrow responsibility is usually easier to set up test data for, mock dependencies for, and observe results from. New team members can also trace a business flow more easily when function names, class boundaries, and the source of rules are consistent.

These benefits are **goals to evaluate**, not automatic outcomes of splitting functions or increasing the number of classes. Aimless refactoring can sometimes make code harder to follow.

## 3. Five Common Code Smells

The smells below all speak to **design risk** but appear at different levels: method, class, logic snippet, relationships between objects, and the scope of change for a requirement.

### 3.1. Long Method — a method that is too long or does too much

**Symptoms:** a method contains many business steps, multiple `if/else` branches, nested loops, temporary variables that must be tracked throughout, or mixes calculation with data access and side effects.

For example, a `checkout()` method performs all of the following tasks itself:

```text
checkout(order)
 ├─ Validate recipient information
 ├─ Check inventory
 ├─ Calculate each discount
 ├─ Calculate shipping fee
 ├─ Call payment gateway
 ├─ Persist order
 └─ Send confirmation email
```

**Why it is concerning:** readers must hold a lot of context in mind; editing one branch easily affects another; testing a small rule might require setting up the database, payment gateway, and email service.

**What to verify:** does the length actually come with multiple responsibilities? A long function describing a coherent sequential algorithm may be easier to understand than many small functions with vague names.

**Potentially suitable approaches:** `Extract Method` to separate meaningful steps, `Replace Temp with Query` where appropriate, or moving business logic to a component with clear responsibility. The orchestrating function can still retain the role of calling steps in order.

### 3.2. Large Class — a class carrying too many responsibilities

**Symptoms:** a class has many loosely related groups of methods and data, depends on many systems, or multiple teams in the project must continuously modify the same class for different reasons.

For example, `OrderService` simultaneously prices products, checks inventory, processes refunds, renders PDFs, sends emails, and calculates revenue. That may be a "catch-all" class rather than a component with a cohesive responsibility.

**Why it is concerning:** many unrelated changes converge on the same file, creating merge conflicts during team collaboration and expanding the scope of regression testing.

**What to verify:** do the methods share a common set of data and serve a single responsibility? A large auto-generated class or a data-mapping class is not necessarily a harmful Large Class.

**Potentially suitable approaches:** `Extract Class` by responsibility groups, separating pricing policies from payment processing, and using dedicated objects instead of splitting classes merely to meet a line-count limit.

### 3.3. Duplicate Code — logic repeated in multiple places

**Symptoms:** two or more code segments describe the **same rule** but are implemented independently, possibly with different variable names or phrasing.

A simplified Java example:

```java
BigDecimal checkoutShippingFee(Order order) {
    if (order.total().compareTo(new BigDecimal("500000")) >= 0) {
        return BigDecimal.ZERO;
    }
    return new BigDecimal("30000");
}

BigDecimal receiptShippingFee(Order order) {
    if (order.total().compareTo(new BigDecimal("500000")) >= 0) {
        return BigDecimal.ZERO;
    }
    return new BigDecimal("30000");
}
```

The two methods currently agree with each other. The problem arises when the policy changes and only one place gets updated.

**Why it is concerning:** one business requirement requires updating multiple copies; they easily drift apart over time and cause inconsistent behavior.

**What to verify:** do the two segments *truly share the same business meaning* and the same reason to change? Two formulas that happen to match syntactically today but belong to two independent policies probably should not be forced into sharing.

**Potentially suitable approaches:** `Extract Method` or placing the rule into a shared policy/function object, accompanied by tests covering edge cases. Avoid creating complex abstraction layers just for a few similar lines.

### 3.4. Feature Envy — a method "cares" more about another class's data than its own

**Symptoms:** a method repeatedly calls getters on another object to compute a rule tightly coupled to that object, whereas the current class should only consume the result.

For example, `InvoiceReport` computes the remaining amount due by accessing multiple fields of `Invoice`:

```java
class InvoiceReport {
    BigDecimal remainingAmount(Invoice invoice) {
        return invoice.getSubtotal()
            .add(invoice.getTax())
            .subtract(invoice.getPaidAmount());
    }
}
```

If this is an invoice rule, a clearer organization of responsibilities might be:

```java
class Invoice {
    // Fields subtotal, tax, paidAmount and constructor omitted.
    BigDecimal remainingAmount() {
        return subtotal.add(tax).subtract(paidAmount);
    }
}

class InvoiceReport {
    String render(Invoice invoice) {
        return "Amount due: " + invoice.remainingAmount();
    }
}
```

**Why it is concerning:** an invoice rule is placed outside the owner of the data; changing the structure of `Invoice` can break many classes accessing it directly.

**What to verify:** which object does the executed behavior belong to? If `Invoice` is intentionally just a DTO or moving the method introduces an invalid architectural layer dependency, do not mechanically move the method.

**Potentially suitable approaches:** `Move Method` or introducing a domain method in the component that owns the rule; maintain proper boundaries across domain, persistence, and presentation.

### 3.5. Shotgun Surgery — one small change must "shoot" into many places

**Symptoms:** to implement a relatively small business change, a developer must edit many scattered classes or files, often outside the expected scope of responsibility.

For example, changing the free-shipping threshold forces edits across:

```text
CheckoutService       -> calculates total at order placement
InvoiceGenerator      -> total amount on the invoice
ConfirmationEmail     -> amount shown in the email
OrderReport           -> amount shown in the report
```

If all four places implement the policy themselves, that is a strong signal that the rule is scattered.

**Why it is concerning:** it is easy to miss a file, hard to review the full impact, and increases the risk that one flow continues using the old rule.

**What to verify:** is the number of changed files caused by **a scattered rule**, or by a legitimate change requiring updates across UI, API, data, and tests in different layers? Not every change touching multiple files is a smell.

**Potentially suitable approaches:** consolidate the policy into a clearly owned place so other locations call it; `Move Method`, `Extract Class`, or centralizing configuration may be options depending on the root cause.

> **Quick distinction:** `Duplicate Code` describes *similar logic existing in multiple places*; `Shotgun Surgery` describes *the consequence where one requirement forces edits in many places*. They often appear together but are not synonymous.

### Quick Comparison Table

| Smell | Detection question | Primary risk | Refactoring direction to consider |
| --- | --- | --- | --- |
| **Long Method** | Does a method have many steps and multiple reasons to change? | Hard to understand, hard to test individual rules | Extract Method; separate business logic |
| **Large Class** | How many independent responsibilities does a class own? | High coupling, edit conflicts | Extract Class; separate responsibilities |
| **Duplicate Code** | Is the same rule implemented multiple times? | Copies gradually diverge | Extract Method; share policy |
| **Feature Envy** | Does logic belonging to object A live in B? | Weak encapsulation, external data dependency | Move Method; place behavior where it belongs |
| **Shotgun Surgery** | Which files must usually change for a small modification? | Easy to miss edits, high regression risk | Centralize responsibility and points of change |

## 4. A Realistic Scenario: Changing the Shipping Fee Policy

An e-commerce platform specifies that orders starting from 500,000 VND receive free shipping. At launch, the system works correctly. Later, the business team wants to raise the threshold to 700,000 VND.

A developer finds the rule in the checkout flow, updates the threshold, and sees the checkout tests pass. However, the invoice still uses 500,000 VND, and the confirmation email displays a different amount from checkout.

We can analyze this step by step:

1. **Observe:** one rule has multiple implementations (suspected `Duplicate Code`); the same requirement requires edits in multiple places (suspected `Shotgun Surgery`).
2. **Identify responsibility:** the shipping fee belongs to the pricing/shipping policy; invoicing and email should receive the calculated result rather than deciding the threshold themselves.
3. **Protect behavior:** add or check tests for orders below the threshold, right at the threshold, above the threshold, and consistency of displayed results across channels. Clarify the old and new threshold requirements; do not guess edge cases.
4. **Improve structure:** if all places follow the same policy, create a `ShippingPolicy` or `ShippingFeeCalculator` as the shared calculation point. Checkout, invoicing, and email consume one consistent result.
5. **Re-verify:** run related tests and compare expected behavior. After the change, evaluate whether the next adjustment will still require modifying the formula in multiple places.

A simple responsibility model:

```mermaid
flowchart TD
    A["Order request"] --> B["Checkout"]
    B --> C["ShippingFeeCalculator"]
    C --> D["Shipping fee result"]
    D --> E["Order total"]
    E --> F["Invoice"]
    E --> G["Confirmation email"]
```

The diagram illustrates **a single source responsible for calculating the policy**. In a real system, the invoice might store the amount finalized at order placement rather than recalculating under a new policy; that is a business constraint that must be preserved when refactoring. The key point is that channels do not independently infer or re-implement the same rule.

## 5. Verifying a Smell Before Drawing Conclusions

Metrics and static analysis tools help **pinpoint places worth inspecting**, but they cannot automatically decide whether code needs refactoring.

### 5.1. Read Context and Change History

Identify the component's responsibility, the business flows using it, and current architectural boundaries. For Shotgun Surgery, inspect commit or pull request history: do similar changes repeatedly touch the same group of files? For Duplicate Code, verify whether the copies share the same business rule, policy version, and lifecycle.

### 5.2. Read Existing Tests and Check Edge Cases

Tests answer two separate questions:

- **What behavior must be preserved?** For example, totals, currency rounding, orders right at the threshold, cancellations, refunds.
- **Is there enough confidence to change the structure?** Unit tests protect rules; integration tests catch errors at database, payment, API, or display boundaries.

If tests are missing, you can add **characterization tests** (*tests recording existing behavior*) before changing the structure. Note: recording the current state does not prove the current state matches requirements; cross-check with business logic to avoid "freezing" a bug.

### 5.3. Use Metrics as Hints, Not Verdicts

| Metric or evidence | What does it help suggest? | Why is it not enough to conclude? |
| --- | --- | --- |
| Method/class length (LOC) | Locations that may be hard to read or carrying too much work | A coherent algorithm or auto-generated code can also be long |
| Cyclomatic complexity / nesting depth | Execution paths and testing difficulty may be increasing | A legitimately complex algorithm may require many branches |
| Number of dependencies, coupling | A component may impact many other places | An application-layer orchestrator may need to coordinate multiple services |
| Duplication level and locations of similar blocks | Places that may share a common rule | Syntactic similarity does not equal shared responsibility |
| File edit frequency and co-changed files | Locations prone to conflicts or Shotgun Surgery | Changes across multiple system layers can sometimes be a normal requirement |
| Test coverage and regression defects | Level of behavior protection and areas with past risk | High coverage does not guarantee strong assertions or correct business logic |

**There are no universal thresholds** like "over 30 lines is definitely a Long Method" or "more than 10 methods is definitely a Large Class." Metrics must be paired with the component's purpose, rate of change, and actual cost of modifying it.

### 5.4. Weigh Priority

A smell is usually worth prioritizing when it sits in a critical business flow, changes frequently, has caused regression bugs, or makes a small requirement demand many edits and checks. Smells in stable, rarely used code, or code requiring a very risky migration, can be documented and addressed later.

You can self-assess using three questions:

1. **Impact:** if modified incorrectly, how much behavior or how many users are affected?
2. **Frequency:** does this area frequently change with new requirements?
3. **Confidence:** are responsibilities understood and are tests strong enough to refactor safely?

Do not choose to refactor just because a tool emits a high-score warning.

## 6. A Safe Identification and Improvement Workflow

A practical approach consists of six steps:

1. **Record specific signals.** Instead of "bad code," state "the free-shipping rule is calculated in three classes" or "every discount change requires modifying five files."
2. **Verify the root cause.** Read callers, class responsibilities, data, and change history. Determine whether this is one rule or multiple rules that merely look similar.
3. **Establish expected behavior.** Cross-check requirements; run existing tests and add tests for important branches and edge cases if needed.
4. **Choose a targeted structural change.** For instance, `Extract Method` for a complex step, `Extract Class` for an independent responsibility, or `Move Method` when behavior sits with the wrong owner.
5. **Refactor in small steps.** Keep observable behavior consistent with requirements; run tests after each significant step. Avoid changing business rules and doing large structural changes simultaneously, because when tests fail it becomes hard to pinpoint the cause.
6. **Evaluate effectiveness.** Check whether readers find the rule more easily, whether the number of places needing edits for the same requirement decreased, whether tests are easier to write, and whether new dependencies align with architectural boundaries.

**Refactoring** is an internal structural change to improve design **while preserving external behavior**. If a requirement shifts the fee threshold from 500,000 VND to 700,000 VND, that is a **business behavior change**; consolidating the logic into a shared policy is **refactoring**. In practice, the two tasks may belong to the same plan but should be verified separately.

## 7. Hasty Conclusions to Avoid

- **"Long code is bad code."** Length is a signal to read more closely. Quality also depends on algorithmic clarity and consistency of responsibility.
- **"Whenever two snippets look alike, merge them."** If they represent two independent rules, sharing can create false dependencies on the next change.
- **"A change across many files is definitely Shotgun Surgery."** Adding an attribute can legitimately require updating schema, API, UI, and tests. The problem is a *rule* scattered without clear ownership.
- **"A tool reporting a smell is enough."** Tools do not know the full design history, business context, and operational requirements.
- **"The more refactoring, the better."** Every new abstraction carries a learning and maintenance cost. Improvement only matters when it makes code easier to understand, easier to change, or less risky in the actual context.

## 8. Self-Check After the Lesson

Look at a project you are working on or a familiar codebase, and try answering:

1. When a business policy changes, where do you find the rule's **single source of truth**? Are there duplicate copies?
2. Is there a method or class that forces you to understand multiple responsibilities at once? Is that a real risk or merely long code in appearance?
3. How many places did a recent small change require editing? Why did those places have to change together?
4. If you refactor today, which tests will prove critical behaviors remain intact? Which edge cases are easy to overlook?
5. After refactoring, what signs prove things improved: fewer places to edit, clearer responsibilities, simpler tests, or fewer regression bugs?

**Takeaway:** A code smell is the starting point of a design question. Observe the sign, understand the context, verify the risk, and only then decide whether refactoring is needed and which technique to apply.
