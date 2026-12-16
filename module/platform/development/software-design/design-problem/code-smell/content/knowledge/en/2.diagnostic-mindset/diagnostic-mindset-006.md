# Recognizing Multiple Signs That May Co-Occur at One Spot

An order-processing function can be **long**, contain **duplicated logic**, and repeatedly read attributes of another object. The class containing that function might also need edits in multiple places whenever pricing rules change. If a reviewer attaches only one label, they risk overlooking other risks; if they attach every label at once, they risk over-diagnosing and refactoring in the wrong place.

This lesson belongs to the **Diagnostic Mindset** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. In this module, we learn to identify **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** to understand risks regarding responsibilities and maintainability; then verify with **context, tests, and metrics** before choosing refactoring. The focus of this lesson is a key reality: **multiple code smells can co-occur at a single location, yet each smell describes a different dimension of design and requires its own evidence**.

## 1. Understanding “One Spot” and “Multiple Signs” Properly

“One spot” in a code review can be a code block, a method, a class, a business flow, or a hotspot of changes. It is not necessarily a single line of code. For example, when opening the `checkout()` method, a reviewer might observe:

- **Directly inside the method:** multiple processing steps and business conditions mixed together, suggesting **Long Method**.
- **Between two methods:** the same discount algorithm repeated in `checkout()` and `preview()`, suggesting **Duplicate Code**.
- **At an object boundary:** the method uses much data from `Customer` to make a decision that could belong to `Customer` itself or a pricing policy, suggesting **Feature Envy**.
- **At class scope:** `OrderService` has too many independently changing responsibility groups, potentially suggesting **Large Class** after inspecting the whole class.
- **Across change history:** any discount change consistently forces edits across multiple modules, potentially suggesting **Shotgun Surgery**.

Thus, calling something a “hotspot” only marks **where to start investigating**. One cannot conclude all five smells from a single code excerpt alone.

| Code smell | Useful unit of observation | Most important question |
| --- | --- | --- |
| **Long Method** | One method and its control branches | Are there too many steps or responsibilities making behavior hard for readers to grasp? |
| **Large Class** | The whole class, field/method clusters, and dependencies | Does the class have multiple reasons to change that **do not belong to one responsibility**? |
| **Duplicate Code** | At least two code blocks / rules | Are both places maintaining **the same business knowledge**? |
| **Feature Envy** | One method and behavior/data ownership relationships | Does logic sit far from where the rule or the data it depends on is owned? |
| **Shotgun Surgery** | One type of change request, files affected over time | Does a small change to one rule repeatedly spread across many places unnecessarily? |

**Principle:** One sign may lead to discovering another; do not treat them as synonymous because of that. **Duplicate Code** describes repetition, whereas **Shotgun Surgery** describes the dispersion of edits. They can be closely related yet do not have to appear together.

## 2. End-to-End Example: Checkout That Is Both Long and Knows Too Much

Suppose an e-commerce system has the following rules:

1. Active **GOLD** customers with at least **500 points** receive a **10%** discount on item subtotal.
2. Delivery to the `REMOTE` zone adds **50,000 VND**.
3. Checkout must reserve inventory, save the order, and send a receipt. Preview only calculates price, causing no side effects.

The TypeScript snippet below illustrates part of `OrderService`. To stay focused on design, assume product price and quantity have been validated at the input boundary; a real system must still enforce those checks at the appropriate boundary.

~~~typescript
type Customer = {
  id: string;
  tier: "STANDARD" | "GOLD";
  active: boolean;
  points: number;
};

type Cart = {
  customer: Customer;
  deliveryZone: "LOCAL" | "REMOTE";
  lines: Array<{ productId: string; unitPriceVnd: number; quantity: number }>;
};

interface Inventory {
  reserve(lines: Cart["lines"]): Promise<void>;
}
interface OrderRepository {
  save(data: { customerId: string; totalVnd: number }): Promise<void>;
}
interface Mailer {
  sendReceipt(customerId: string, totalVnd: number): Promise<void>;
}

class OrderService {
  constructor(
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
    private readonly mailer: Mailer
  ) {}

  preview(cart: Cart): number {
    const subtotal = cart.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    let total = subtotal;
    if (
      cart.customer.tier === "GOLD" &&
      cart.customer.active &&
      cart.customer.points >= 500
    ) {
      total = Math.round(subtotal * 0.9);
    }
    if (cart.deliveryZone === "REMOTE") total += 50_000;
    return total;
  }

  async checkout(cart: Cart): Promise<number> {
    if (cart.lines.length === 0) {
      throw new Error("Cart is empty");
    }
    if (!cart.customer.active) {
      throw new Error("Customer is inactive");
    }

    let subtotal = 0;
    for (const line of cart.lines) {
      subtotal += line.unitPriceVnd * line.quantity;
    }
    let total = subtotal;
    if (
      cart.customer.tier === "GOLD" &&
      cart.customer.active &&
      cart.customer.points >= 500
    ) {
      total = Math.round(subtotal * 0.9);
    }
    if (cart.deliveryZone === "REMOTE") {
      total += 50_000;
    }

    await this.inventory.reserve(cart.lines);
    await this.orders.save({
      customerId: cart.customer.id,
      totalVnd: total
    });
    await this.mailer.sendReceipt(cart.customer.id, total);
    return total;
  }
}
~~~

In the example, `checkout()` performs **business validation, price calculation, inventory reservation, order persistence, and receipt sending**. The pricing block also appears in `preview()`. Discount logic directly reads three attributes of `Customer`. These observations suffice to form **hypotheses**, yet conclusions and fixes must proceed through the steps below.

### 2.1. Tagging Labels with Confidence Levels

| Initial observation | Immediate evidence | Cannot yet be inferred from excerpt | Provisional conclusion |
| --- | --- | --- | --- |
| `checkout()` has multiple reasons to edit | One method combines pricing and side effects | Would splitting definitely make the business flow clearer in this system? | **Long Method: strong candidate**, inspect complexity and design goals |
| `preview()` and `checkout()` both calculate price | Both multiply price by quantity, apply discount, and add remote fee | Must both flows share the exact same price snapshot and policy? | **Duplicate Code: evidence exists**, confirm shared rule before reusing |
| Checkout reads `tier`, `active`, `points` for perks | An application component accesses multiple customer fields | Does eligibility ownership belong to `Customer`, `PricingPolicy`, or a domain service? | **Feature Envy: suspected**, verify business ownership |
| `OrderService` is a **Large Class** | Only constructor and two methods are visible | What other independent responsibility groups exist across the whole class? | **Insufficient evidence** |
| This is **Shotgun Surgery** | Similar calculation appears in two methods | When a policy changes, must multiple modules genuinely be edited? | **Insufficient evidence**, inspect actual change scope |

**One code location can spawn multiple tickets or one ticket can carry multiple observations**, yet one should not “check off all five smells” just to make a report look serious. Every label must have evidence matching its unit of observation.

## 3. From Overlapping Signs to Root-Cause Hypotheses

We can visualize relationships rather than just listing smells:

~~~mermaid
flowchart TD
  A["checkout(): where review begins"] --> B["Many steps + side effects"]
  A --> C["Pricing rule duplicated with preview()"]
  A --> D["Reads much Customer data"]
  B --> E["Long Method?"]
  C --> F["Duplicate Code?"]
  D --> G["Feature Envy?"]
  C -.->|If changes often spread| H["Shotgun Surgery?"]
  B -.->|If whole class holds many responsibilities| I["Large Class?"]
~~~

Solid arrows denote **signs observable directly in the code**, while dashed arrows represent **hypotheses requiring additional evidence outside the snippet**. The diagram does not assert certain causality.

### 3.1. Multiple Signs Can Share a Common Cause

For instance, if pricing policy lacks a clear owner, each flow calculates fees on its own, leading to:

- **Duplicate Code** because one rule is copied.
- **Shotgun Surgery** if every fee change forces edits across multiple flows and those edit points are architecturally unnecessary.
- **Long Method** if each flow both calculates prices and orchestrates multiple tasks.

One improvement **may** resolve several symptoms: creating a shared pricing site with a clear contract and stable tests. Yet that does not automatically solve everything: the class might still carry too many responsibilities, or inventory reservation and email sending might still be tangled and hard to follow.

### 3.2. Signs Can Also Be Independent

A `Large Class` may consist of many small methods with **no** `Long Method` at all. A `Long Method` might duplicate logic nowhere else. A short, clean function can still exhibit `Feature Envy` if the behavior belongs to another object. `Shotgun Surgery` can occur with no identical code snippets—for instance, the same rule encoded differently across multiple classes.

What matters is finding the **unit of knowledge or responsibility placed in the wrong spot**, not just the label count.

## 4. How to Verify Each Hypothesis at the Same Hotspot

### 4.1. Long Method: Look at Responsibilities, Not Just Line Count

In `checkout()`, a reviewer can mark each phase:

`validate conditions → compute subtotal → apply discount → compute delivery fee → reserve inventory → save order → send email`.

Ask whether readers must hold too many details in mind to understand `checkout`'s goal; whether each phase can be named clearly and tested independently; whether nested conditions, transaction errors, and rollbacks make safe changes difficult. **Line count, cyclomatic complexity, or cognitive complexity** can help locate hotspots, yet there is no magic threshold.

Important nuance: `checkout()` is an **application service**; orchestrating inventory reservation, order saving, and notifications can rightly belong at the application layer. What warrants inspection is that it also **implements pricing policy directly** and mixes abstraction levels, not simply that it calls three dependencies.

### 4.2. Duplicate Code: Verify “Same Semantics” Before Extracting

Two pricing locations look similar. To confirm they are a dangerous duplicate, ask:

1. Do preview and checkout use **the same discount/shipping policy**?
2. Is preview an estimate or a price commitment? Is price locked by timestamp, coupon, or policy version?
3. Are there exceptions where the two flows **intentionally differ**?
4. When the rule changed previously, did both places have to be edited in sync?

If requirements confirm both flows share one policy, using a pure pricing function can reduce divergence. If preview uses estimated prices and checkout locks prices under a different snapshot, forcing both flows onto one shared function without distinguishing parameters or policies can introduce new bugs. **Same syntax** does not equal **same responsibility**.

### 4.3. Feature Envy: Determine the Owner of Behavior

The condition `customer.tier === "GOLD" && customer.active && customer.points >= 500` uses several `Customer` attributes. Two designs can be reasonable depending on the domain:

- If membership status and perk eligibility are **invariants managed by Customer**, a method like `customer.isEligibleForGoldDiscount()` can fit well.
- If perks depend on campaigns, timing, sales channels, delivery zones, and policy versions, **PricingPolicy / PromotionPolicy** may be a better owner, with `Customer` merely supplying data.

Do not assume “a function reads many fields of object X, so move the function to X.” Consider encapsulation, access scope, domain stability, and dependency direction. Moving blindly can create new coupling or force `Customer` to know too much about orders.

### 4.4. Large Class: Inspect the Whole Class and Change History

Two methods in the example are **not enough** to label `OrderService` a Large Class. Check whether the rest of the class also handles refunds, partner sync, customer care, delivery scheduling, marketing emails, and whether these responsibility groups change independently.

A check table can help:

| Question | Useful evidence |
| --- | --- |
| Which groups of fields/methods usually travel together? | Grouping responsibilities by use case, field-method cohesion |
| Which group does a single change request usually impact? | Commits / PRs over time |
| Must tests of the class mock many unrelated systems? | Setup cost, isolation, ability to pinpoint failures |
| Are there two or more independent reasons to change inside the class? | Pricing rules, permissions, logistics, notifications… |

A class with many lines due to mapping tables, generated code, or one complex algorithm is not automatically a Large Class in terms of design responsibilities.

### 4.5. Shotgun Surgery: Trace a Change Request

Suppose an **illustrative scenario** to verify in a real project: when changing the GOLD discount from 10% to 8%, the team had to edit `OrderService.preview()`, `OrderService.checkout()`, `InvoiceRenderer`, `PromotionEmail`, and a revenue job, because each place **implemented the calculation itself**. If the number of edit points results from scattering the same rule, that is fairly strong evidence of `Shotgun Surgery`.

However, if the same PR merely updated an API, docs, tests, UI display, and migration compatible with a contract change, a large file count is **not enough** to conclude a smell. Determine whether **the rule is scattered or whether legitimate dependent components had to update together**.

Reliable observations include a history of two or three similar changes, duplicated/diverged rule implementations, bugs from missing an edit site, and actual synchronization cost. Without historical data, record “risk of Shotgun Surgery” rather than a definitive conclusion.

## 5. Multi-Label Diagnosis Using Context, Tests, and Metrics

An effective workflow separates **observation → hypothesis → verification → decision**. That keeps reviews contestable and objective.

### Step 1 — Describe Behavior That Must Be Preserved

Specify checkout's business contract: who gets discounts, discount rate, rounding method, shipping fee, price lookup timing, reservation rollback behavior, and side-effect ordering. Do not start with “split this function into five functions” before knowing which behavior must be protected.

For the example above, test cases can be defined:

| Valid input | Item subtotal | Discount | Delivery fee | Expected total |
| --- | ---: | ---: | ---: | ---: |
| STANDARD, LOCAL, 2 items × 100,000 VND | 200,000 | 0 | 0 | 200,000 |
| GOLD active, 500 points, LOCAL, 2 × 100,000 VND | 200,000 | 20,000 | 0 | 180,000 |
| GOLD active, 500 points, REMOTE, 2 × 100,000 VND | 200,000 | 20,000 | 50,000 | 230,000 |
| GOLD active, **499** points, REMOTE, 2 × 100,000 VND | 200,000 | 0 | 50,000 | 250,000 |

These are illustrative test data following the **lesson's hypothetical rules**. In a real project, cross-check against specifications; never treat current code behavior as canonical if the code is already buggy.

### Step 2 — Write Tests at Appropriate Boundaries

Before refactoring, have **pricing** tests for boundary values (499/500 points, LOCAL/REMOTE, active status), **checkout** tests for persisting orders and reserving inventory, and tests ensuring **preview causes no side effects**. If preview and checkout must by spec report identical prices at the same moment, add a comparison test for that case.

Example partial test for the later extracted pricing function:

~~~typescript
const goldRemoteCart: Cart = {
  customer: {
    id: "c-1", tier: "GOLD", active: true, points: 500
  },
  deliveryZone: "REMOTE",
  lines: [{ productId: "p-1", unitPriceVnd: 100_000, quantity: 2 }]
};

expect(quoteTotalVnd(goldRemoteCart)).toBe(230_000);
expect(
  quoteTotalVnd({
    ...goldRemoteCart,
    customer: { ...goldRemoteCart.customer, points: 499 }
  })
).toBe(250_000);
~~~

`quoteTotalVnd()` is the **target function after extraction**, defined in the refactoring section below; the snippet illustrates meaningful tests. Do not use a giant snapshot test to replace checking critical business invariants.

### Step 3 — Gather Evidence Across Multiple Scopes

| Evidence source | Helps verify | Limitations to remember |
| --- | --- | --- |
| Reading control flow and responsibility split | Long Method, Feature Envy | Code-reading impressions need domain verification |
| Comparing two or more processing blocks | Duplicate Code | Matching syntax does not guarantee matching semantics |
| Grouping methods/fields of the entire class | Large Class | Method count or line count does not define responsibility |
| PR/commit history for the **same change type** | Shotgun Surgery, Duplicate Code | Multi-file commits may stem from valid contract updates |
| Unit/integration tests, boundary tests | Preserves behavior before/after refactoring, detects drift | Green tests do not prove good design |
| Complexity, duplication %, fan-out, coupling, change frequency | Finds areas worth investigating and compares impact | Never treat one metric threshold as “sole proof” |

There is no need to run every tool on every function. Choose evidence capable of **refuting or supporting** the hypothesis under consideration.

### Step 4 — Separate Confirmed Observations from Speculation

Example of a responsible review note:

> **Observation:** `preview()` and `checkout()` implement the same GOLD condition and the same remote-zone fee calculation. **Hypothesis:** this is Duplicate Code prone to divergence when policy changes. **Needs verification:** whether both flows share the same pricing rule and price-lock timing. **Planned verification:** boundary tests at 499/500 points, LOCAL/REMOTE, and checking history of pricing changes.

An insufficiently grounded note would be: “Class is too large, has Feature Envy and Shotgun Surgery; move all logic to Customer.” That comment both concludes multiple unverified labels and picks a refactoring destination before knowing who owns the rule.

### Step 5 — Evaluate Risk by Expected Changes

Prioritize not by **number of smells found**, but by how much friction occurs in likely changes. Consider:

- Does the rule change frequently? How much effort does each edit take and how many spots are usually touched?
- Have bugs already happened due to missed updates or difficult test writing?
- Are there transactions, side effects, concurrency, or external contracts that make refactoring risky?
- Do tests protect key branches yet, and what gaps remain?
- Does the proposed architectural change make things simpler **for callers of the API**?

A long yet stable, well-tested function can have lower priority than two small copies of a pricing policy changing weekly. There is no need to “fix” every warning at once.

## 6. Refactoring When Signs Are Interconnected

If it is confirmed that `preview` and `checkout` share one pricing policy, a relatively safe starting point is **extracting the pure calculation**. For example:

~~~typescript
function quoteTotalVnd(cart: Cart): number {
  const subtotal = cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );

  const customer = cart.customer;
  const eligible =
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;

  const afterDiscount = eligible
    ? Math.round(subtotal * 0.9)
    : subtotal;

  return afterDiscount +
    (cart.deliveryZone === "REMOTE" ? 50_000 : 0);
}
~~~

Then, `preview()` can simply return `quoteTotalVnd(cart)`; `checkout()` uses the same function after input checks and before inventory/order persistence calls. This **removes one source of duplication** while allowing pricing logic to be tested independently of databases and emails.

However, the new pure function still **knows details of Customer**. That is not necessarily a leftover flaw: if `quoteTotalVnd` belongs to the pricing policy layer, using customer data can be appropriate. Only consider `Move Method`, `Extract Class`, or a `DiscountPolicy` when there is solid basis regarding **invariant ownership** and **dependency direction**.

A controlled refactoring roadmap:

1. **Lock behavior:** add necessary boundary and side-effect tests; confirm under what cases preview/checkout are allowed to differ.
2. **Extract pure part:** use **Extract Function/Method** for pricing; keep the change small to compare before/after outputs.
3. **Clarify policy ownership:** if the policy belongs to `Customer`, consider moving eligibility checks onto the domain object; if it belongs to pricing programs, encapsulate in `PricingPolicy`.
4. **Simplify orchestration:** keep `checkout` presenting the high-level application sequence, while transaction failures, idempotency, and notifications follow system contracts.
5. **Only when evidence warrants:** if the whole class has multiple independent responsibility groups, consider **Extract Class**; if multiple modules maintain the same rule, consolidate knowledge along sensible boundaries to reduce **Shotgun Surgery**.
6. **Re-measure impact:** rerun tests, check how many spots a sample policy change requires editing, and check whether reviewers can trace the flow faster.

Do not assume a single refactoring cures every smell. Extracting `quoteTotalVnd()` may eliminate Duplicate Code, yet if the new API forces other classes into awkward cross-calls, coupling increases. Dumping everything into a generic `Utils` can also blur policy ownership.

### Trade-offs Not to Overlook

| Option | Potential benefit | Risk if applied mechanically |
| --- | --- | --- |
| **Extract Function** from `checkout` | Separates pure logic for testing, reduces mixed abstraction levels | Too many intermediate functions make flow harder to trace |
| **Consolidate Duplicate Logic** | Single place to update shared rules | Accidentally merges two policies allowed to differ |
| **Move Method** to `Customer` | Places rule near `Customer`'s data and invariants | `Customer` gets forced to depend on pricing, shipping, or promotions |
| **Extract Class / PricingPolicy** | Separates responsibilities, clarifies domain boundaries | Creates meaningless wrapper classes or bidirectional coupling |
| **Centralize widely changing rules** | Cuts number of implementation sites edited per rule change | Creates an oversized shared dependency hub or hides context differences |

The goal is **reducing cost of change while keeping behavior accurate**, not maximizing the number of refactoring techniques applied.

## 7. Avoid Confusing “Many Smells” with “Many Bugs”

A code smell is a **design and maintainability signal**, not automatically a functional bug or security vulnerability. A method with both Long Method and Duplicate Code can still return exact results per specification. Conversely, a very short function can still miscalculate money or omit permission checks.

When multiple finding types appear at the same hotspot, record them separately:

| Finding | Confirmation basis | Handling direction |
| --- | --- | --- |
| **Functional bug** | Actual output differs from spec for a specific input | Fix behavior and add regression test |
| **Security vulnerability** | Data/authorization flow enables unauthorized access or action | Fix security control and verify risk |
| **Code smell** | Structure impedes comprehension, testing, or change, with context/evidence | Choose refactoring with clear benefit and bounds |
| **Formatting issue** | Style deviates from convention without altering semantics | Use style formatter / linter |

For example, if the discount condition in `preview` is `points > 500` while in `checkout` it is `points >= 500`, and the contract specifies `>= 500`, then a **verifiable bug**, **Duplicate Code**, and **divergence risk** coexist. Clarify the contract, reproduce the bug at 500 points, fix correctness, and lock tests before broadening refactoring. Deduplicating logic without checking specs can accidentally make both flows return **the same wrong result**.

## 8. Practice: Classifying Without Over-Concluding

**Scenario A.** A `ReportManager` class is 1,200 lines long. It generates PDF reports, sends emails, handles report viewing permissions, and stores execution logs. The PDF generation section has a 180-line function containing many complex conditions.

**Scenario B.** Two web pages share similar date-formatting code yet use two different time zones per product requirements. When updating the UI, both pages need CSS updates.

**Scenario C.** A short 12-line `calculatePrice` function directly reads 8 fields of `Customer`; in three recent PRs, changing pricing rules edited four places, and one update was once forgotten.

**Scenario D.** An `OrderController` calls `authService.authorize()`, `orderService.checkout()`, and `responseMapper.toDto()`. It has three dependencies and 15 lines of code.

Try labeling **evidenced / needs verification / insufficient basis** before reading the hints:

| Scenario | Grounded assessment | What to verify next |
| --- | --- | --- |
| **A** | **Large Class** is a strong suspicion due to multiple responsibility groups; **Long Method** is suspected in PDF generation | Do the features truly change independently? Is the long function caused by irreducible algorithm details or mixed responsibilities? |
| **B** | Insufficient basis to treat similar code as **Duplicate Code** needing consolidation; changing CSS in two spots is not necessarily **Shotgun Surgery** | Are timezone policies intentionally different? Do CSS updates represent one shared rule copied? |
| **C** | **Feature Envy is suspected**; history of four edit sites and one missed update is **evidence justifying a Shotgun Surgery investigation** | Who owns the pricing rule? Do the four places implement the same rule or are they legitimate components updating together? |
| **D** | No evidence of **Long Method** or **Feature Envy** merely from dependency count | Does the controller genuinely only orchestrate at the right layer? |

In **A**, two smells can appear together yet require two different intervention levels. In **C**, the hotspot has few lines yet major maintenance impact; line counting would miss the issue. In **B** and **D**, premature labeling can trigger pointless refactoring.

## 9. Template for Recording Diagnostic Findings

When creating an issue or writing review notes, a short framework helps:

~~~text
Starting location: OrderService.checkout()
Behavior to preserve: GOLD/REMOTE policy and checkout side effects

Observed:
- checkout() mixes pricing, inventory reservation, order save, receipt email
- preview() and checkout() both implement the pricing policy

Grounded hypotheses:
- Long Method: multiple responsibility levels in one method
- Duplicate Code: same pricing rule maintained in two places

Needs further verification:
- Feature Envy: who owns the discount eligibility condition?
- Large Class: inspect the entirety of OrderService
- Shotgun Surgery: inspect history of pricing policy edits

Verification:
- Boundary tests for member points and delivery fee
- Test that preview has no side effects
- Cross-check preview/checkout contract and policy-change PRs

Candidate direction:
- Extract Function for pure pricing; only Move Method / Extract Class
  once responsibility ownership is confirmed
~~~

This template forces reviewers to separate **what was observed**, **hypotheses**, and **missing evidence**. At the same time, it helps implementers choose small changes with measurable impact and explain why a refactoring is necessary.

## 10. Key Takeaways

1. **One location can harbor multiple smells:** Long Method, Duplicate Code, and suspected Feature Envy can coexist inside one checkout flow.
2. **Each label needs its own evidence scope:** Large Class requires understanding the whole class; Shotgun Surgery usually requires multi-change history. Never infer them from one snippet alone.
3. **Multiple symptoms can share a root cause:** a scattered pricing policy can increase both duplication and edit points; identify knowledge ownership before refactoring.
4. **Tests verify behavior, metrics prompt investigation, context decides design:** green tests do not disprove a smell; high line count does not confirm a smell.
5. **Prioritize by impact:** a frequently changed, miss-prone rule often deserves attention ahead of a long yet stable class.
6. **Refactoring needs a hypothesis and verification points:** state clearly what cost the change is expected to reduce, which contracts it protects, and how it will be re-checked.

Strong diagnostic skill is not about listing as many code smell names as possible. It lies in **seeing multiple signs at once, separating them into testable hypotheses, and resolving the root cause suited to the real system**.
