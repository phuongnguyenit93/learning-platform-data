# Distinguishing Comments Explaining Why from Comments Repeating What the Code Does

> **Chapter:** Comments Masking Problems  
> **Focus:** Treat comments as a source of hypotheses about design intent rather than assuming they are correct. Use code, requirements, and tests to separate comments explaining **why** from comments merely reading back **what the code is doing**, thereby improving naming, responsibilities, and maintainability without losing critical knowledge.

## Learning Objectives

After this lesson, you can:

1. Distinguish comments about **intent, rationale, invariants, constraints, and trade-offs** from line-by-line or step-by-step narration already obvious from the code.
2. Identify comments **masking a code smell** such as Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery instead of helping explain a decision.
3. Verify comments against **business context, tests, change history, and integration contracts**, avoiding trusting outdated comments or arbitrarily deleting essential notes.
4. Decide when to use **Rename**, **Extract Method**, **Introduce Explaining Variable**, clearer data structures, or a concise, evidence-backed comment.
5. Refactor incrementally and use tests to protect behavior, especially on lines with execution ordering, backward-compatibility cases, or operational reasons that are hard to see from code alone.

## 1. What Do Useful Comments Answer?

In most situations, good code should tell readers **what it does and how** through names, types, structure, and control flow. Comments are usually most valuable when they help answer **"Why must it be done this way?"**, which code itself struggles to express completely.

Compare:

~~~typescript
// Increment attempts by 1.
attempts += 1;

// Check paid status.
if (order.status === "PAID") {
  sendReceipt(order);
}
~~~

Both comments above merely turn syntax into prose. They do not explain why the attempt count is incremented at that moment, or why the system may only send receipts in the paid status. If the code changes without the comment being updated, the comment can even mislead readers.

Meanwhile:

~~~typescript
// Preserve the tax rate at issuance time: reissuing an invoice
// must reproduce the locked-in total even if current policy changes.
const taxVnd = Math.floor(
  invoice.subtotalVnd * invoice.taxRateAtIssue
);
~~~

The second comment explains **a business constraint of the example**: historical invoices must not be recalculated using the current tax rate. Looking at the multiplication expression alone, a reader cannot infer the reason for choosing **taxRateAtIssue** over **currentTaxRate**.

**Practical guideline:** When a comment only says "fetch list", "loop through items", or "check errors", try making the names or structure clearer. When a comment talks about a **seemingly unusual decision**, a **constraint**, a **contractual exception**, or a **lesson from an incident**, verify and preserve information that cannot be safely inferred from code.

### 1.1. "What / How / Why" Is Not an Absolute Ban

| Information type | Question answered | Example | Contextual assessment |
| --- | --- | --- | --- |
| **What – obvious narration** | What is this line doing? | **// Increment count** right above **count++**. | Usually adds no value; easily becomes stale. |
| **How – explaining a difficult mechanism** | How does this mechanism work? | Explaining a bit shift or specialized data structure. | Useful when logic is hard to express by name alone and is verified. |
| **Why – design rationale** | Why this solution or this order? | Keeping a tax rate snapshot due to reissuance requirements. | Often very valuable if accurate and still in effect. |
| **Contract – usage conditions** | What must the caller guarantee, what side effects exist? | API requires timestamps in UTC and safe retries via key. | May be needed as public documentation even when code is self-clear. |
| **Warning – what not to do** | What change would break invariants or compatibility? | Do not swap the order of writing state and publishing an event. | Useful when specific, well-founded, and backed by design/tests. |
| **Provenance – origin of a decision** | Where does this constraint come from? | Protocol version ID, ADR, or verified issue. | Useful if the source is stable and the link remains accessible. |

Do not use the slogan **"comments may only state why"** to delete API documentation, descriptions of tricky algorithms, licenses, compatibility notes, or essential operational guidance. The crux is: **does the comment carry information not adequately expressed elsewhere, and is that information accurate?**

## 2. Why Can Comments Repeating the Code Cause Harm?

A narrative comment does not always cause bugs immediately. The risk lies in the **cost of maintaining an extra description** for the same behavior.

### 2.1. Two Sources of Information Can Diverge

~~~typescript
// Free shipping for orders from 500,000 VND.
if (order.subtotalVnd >= 600_000) {
  shippingFeeVnd = 0;
}
~~~

Readers have to choose whether to trust **500,000** or **600,000**. The comment may be old, the code may be wrong, or both may differ from current policy. **You cannot deduce the answer just by staring at the snippet.**

The way to investigate is to check requirements, threshold tests, commit history, and the policy owner. Once confirmed, clarify the name and where the threshold is owned:

~~~typescript
const FREE_STANDARD_SHIPPING_THRESHOLD_VND = 600_000;

const qualifiesForFreeStandardShipping =
  order.subtotalVnd >= FREE_STANDARD_SHIPPING_THRESHOLD_VND;
~~~

In the example where the threshold is confirmed to be 600,000 VND, the comment repeating the value is no longer needed. But if the threshold varies by market or time, the policy must be modeled rather than using a single constant for all cases.

### 2.2. "Line-by-Line Translation" Comments Interrupt Reading

~~~typescript
// Create total variable.
let totalVnd = 0;

// Loop through each item.
for (const item of order.items) {
  // Multiply unit price by quantity.
  const lineTotalVnd = item.unitPriceVnd * item.quantity;
  // Add to total.
  totalVnd += lineTotalVnd;
}

// Return total.
return totalVnd;
~~~

Readers have to wade through a lot of text without gaining any new knowledge about **units, invariants, edge cases, or algorithmic rationale**. A cleaner version expresses the same calculation:

~~~typescript
function calculateSubtotalVnd(items: readonly OrderItem[]): number {
  return items.reduce(
    (subtotalVnd, item) =>
      subtotalVnd + item.unitPriceVnd * item.quantity,
    0
  );
}
~~~

The improvement here is **function and value names describing meaning**, not changing **for** to **reduce**. A clear **for** loop is also a good option if it matches project style. There is no need to change how the calculation is written just to drop comments.

### 2.3. Comments Can Mask a Larger Problem

~~~typescript
// Validate order.
// Calculate fees.
// Save to database.
// Send email.
function completeOrder(order: Order): Promise<void> {
  // Hundreds of lines handling multiple responsibilities...
}
~~~

Section-heading comments can provide temporary navigation inside a long function. However, if a single function validates invariants, calculates prices, hits the database, and sends emails, this may be **Long Method** or **Large Class** caused by mixed responsibilities. Adding comments does not by itself improve **testability**, **cohesion**, or **side-effect ordering**.

A better approach may be naming the steps or separating policy ownership, **after** checking transactional constraints and behavior that must be preserved. Removing comments should not be treated as the sole goal.

## 3. Why Comments: Information Code Usually Cannot Prove on Its Own

### 3.1. Reason for a Business Constraint

~~~typescript
function calculateReissuedInvoiceTaxVnd(
  invoice: IssuedInvoice
): number {
  // Reissued invoices must keep the locked-in amount.
  // Do not use the current tax rate to recalculate historical documents.
  return Math.floor(
    invoice.subtotalVnd * invoice.taxRateAtIssue
  );
}
~~~

The name **taxRateAtIssue** shows this is the rate at issuance time, while the comment explains **why** it must be preserved. This is an illustrative rule of the example, not a legal statement applicable to every kind of invoice.

If the invoice already stores the actual locked-in tax amount, a better design might use **taxAmountAtIssueVnd** directly, depending on the rounding contract and stored data. The comment exposes the decision that needs checking; **it does not make the current design automatically right**.

### 3.2. Reason for Side-Effect Ordering

~~~typescript
async function confirmOrder(order: Order): Promise<void> {
  // Event consumers may read order state immediately upon notification.
  // Durable state must be written before publishing the event.
  await orders.saveConfirmed(order);
  await events.publish("OrderConfirmed", { orderId: order.id });
}
~~~

The comment explains the **ordering** that must be kept. However, two sequential calls as shown **do not guarantee** reliability: saving may succeed and publishing may fail, or publishing may send duplicates. In systems requiring reliable transactions and event delivery, consider the **transactional outbox**, retries, and idempotency as appropriate.

Comments **do not replace proper architecture**. If an explanation reveals an unprotected invariant, address that risk with appropriate design and tests, not just added text.

### 3.3. Reason for a Workaround or Backward Compatibility

~~~typescript
function readLegacyCustomerId(
  payload: { customerId?: string; customer_id?: string }
): string | undefined {
  // Adapter still accepts customer_id for legacy data exports.
  // Remove this branch only after legacy data sources have been migrated.
  return payload.customerId ?? payload.customer_id;
}
~~~

Looking at the code alone, a reader might think the **customer_id** branch is duplication and delete it. The comment explains why the branch exists and the condition for removing it. For the comment to remain valuable, it should have **concrete evidence** such as schema versions, legacy data tests, migration milestones, or accessible documentation links.

### 3.4. Reason for a Performance Limit

~~~typescript
// Keep batch <= 200 items because upstream limits payload to 200 records.
// Changing this number requires re-checking API limits and integration tests.
const MAX_UPSTREAM_BATCH_SIZE = 200;
~~~

The comment states the **source of the constraint** and **what to check when changing it**. Still, if the limit actually belongs to a vendor contract, it is better to link to documentation/version or contract tests to avoid turning the comment into an unverified claim.

**Do not write "performance optimization" as a blanket excuse** without measurements or confirmed limits. If a special loop exists because of a benchmark, summarize the assumptions, measurement scope, and result source; when conditions change, re-measure.

### 3.5. Reason for a Safety Safeguard

~~~typescript
// Do not log raw tokens: logs are replicated to the monitoring system
// and have a wider reader scope than the secrets store.
logger.info("Payment request received", {
  requestId,
  tokenPresent: Boolean(paymentToken)
});
~~~

The comment explicitly states the security risk rather than narrating the **logger.info** call. However, this constraint should be enforced through logging configuration, sensitive-data reviews, and tests where possible. **A warning comment is not a mechanism that prevents data leaks.**

## 4. "What" Comments Still Have a Place

Some information describing **public behavior** or **hard-to-read mechanics** still needs to be written in prose.

### 4.1. API Documentation and Usage Contracts

~~~typescript
type TimeInterval = Readonly<{
  startMs: number;
  endMs: number;
}>;

/**
 * Checks whether an instant falls within the half-open interval [startMs, endMs).
 *
 * Inputs use milliseconds since the Unix epoch.
 * Returns false if the interval is invalid (startMs >= endMs).
 */
function containsInstant(
  interval: TimeInterval,
  instantMs: number
): boolean {
  if (interval.startMs >= interval.endMs) return false;

  return interval.startMs <= instantMs
    && instantMs < interval.endMs;
}
~~~

The comment describes the **contract**, **units**, and **boundary conditions** callers need to know. Part of this is expressed in code, yet stating the half-open interval clearly helps avoid mistakes when calling the API. The code also handles the **startMs >= endMs** case as stated; API documentation must stay consistent with behavior and be verified by tests.

In a stricter design, you might validate **startMs < endMs** when constructing the interval or directly inside the function, depending on the contract. The example above does not check all abnormal numeric values like **NaN** or **Infinity**; such validation requirements should be confirmed at data boundaries.

### 4.2. Explaining Formulas, Bit Manipulation, or Tricky Algorithms

~~~typescript
// Mask 0xff preserves only the low 8 bits of the input value
// per the single-byte field format of the protocol being read.
const lowByte = rawValue & 0xff;
~~~

For developers unfamiliar with the protocol, a comment explaining the meaning of **& 0xff** is helpful. Clear names and types should be used, yet certain algorithms, binary representations, and formulas cannot be fully explained through variable names alone.

For complex algorithms, comments should describe **loop invariants**, **termination conditions**, **proof intuition**, or **algorithm references**, rather than reading back each assignment.

### 4.3. Standards Citations, Licenses, and Generated-Code Notices

Required copyright notices, descriptions of file generation sources, protocol standard versions, and licenses have reasons to exist outside the readability of an individual calculation. Do not delete them just because they do not start with "why".

If a file is auto-generated, the right fix may be editing the **generator** or generation config rather than hand-editing comments in the generated output.

### 4.4. Actionable TODOs with Ownership and Completion Criteria

Compare:

~~~typescript
// TODO: Fix this later.
~~~

with:

~~~typescript
// TODO(PROJ-214): Remove the customer_id fallback branch after legacy
// record count is migrated to 0 and compatibility tests are updated.
~~~

The second comment has a **reason**, **concrete work**, and **removal condition**. The ticket ID is illustrative only; in a real project, use an existing, traceable source. A TODO does not replace issue tracking, rollout scheduling, or safeguards for current behavior.

## 5. Recognizing Comments That Mask Code Smells

A signal worth investigating is comments repeating the same pattern to help readers "navigate" code whose responsibility boundaries are blurry.

| Observed symptom | Typical comment | Possible related smell | What to verify before changing |
| --- | --- | --- | --- |
| A long function consisting of multiple independent steps. | **// Validate**, **// Calculate**, **// Save**, **// Notify**. | **Long Method**. | Are the steps' responsibilities, data, and side effects truly independent? |
| A class with several very different feature areas. | **// Email methods**, **// Pricing methods**, **// DB methods**. | **Large Class**. | Do the groups have independent reasons to change and clean data boundaries? |
| The same rule written in multiple places with the same explanation. | Repeated **// VIP discount is 10%**. | **Duplicate Code**. | Do both places share the exact same policy and effective date? |
| A method pulls lots of data from another object to decide on its own. | **// Read customer fields then compute eligibility**. | **Feature Envy**. | Where does decision ownership and business invariant belong? |
| One change requires updating several classes, each with similar comments. | **// Keep in sync with X**. | **Shotgun Surgery**. | Do those places hold **the same decision** or merely consume it? |
| A pricing block contains obscure numbers. | **// 500000 means free shipping threshold**. | **Primitive Obsession / magic number**. | Are units, scope, policy, and ownership clearly defined? |
| Multiple parameters travel together, comments explain positional meaning. | **// first is city, second is postal code**. | **Data Clumps / Long Parameter List**. | Do they form a single concept suited for a type or parameter object? |

**There is no automatic mapping "long comment → refactor".** Some functions are long due to a cohesive algorithm, some classes are large because they jointly guard a set of invariants, and some similar-looking snippets belong to two policies that evolve independently. Comments can be a clue to a problem, not sufficient proof of its root cause.

### 5.1. Why Comments Do Not Replace Good Names

~~~typescript
// Check whether the customer qualifies for a refund.
if (o.s === "PAID" && o.h >= 24 && !o.r) {
  // ...
}
~~~

Changed to:

~~~typescript
const isPaid = order.status === "PAID";
const isWithinRefundWindow = order.hoursUntilEvent >= 24;
const hasNotBeenRefunded = !order.refunded;

if (isPaid && isWithinRefundWindow && hasNotBeenRefunded) {
  // ...
}
~~~

Good names make the **current condition** clearer and reduce the need for descriptive comments. Still, readers do not yet know **why the limit is 24 hours**. If the business requires this limit for a verification, reconciliation, or contractual constraint, store the **verified reason** where the policy is owned instead of writing an unexplained "24h rule".

### 5.2. "Do Not Touch This" Comments Are Often a Signal That Tests Are Needed

~~~typescript
// DO NOT CHANGE THIS ORDER!
updateState();
publishEvent();
~~~

The comment conveys a warning, yet remains too vague: what will break, what failure paths exist, what is the consequence? Look for evidence in the design and tests. You can rewrite it as a specific rationale note after verification, and add tests guarding the critical condition. If the ordering of two calls does not ensure atomicity, address that in the architecture rather than stopping at a warning comment.

## 6. Running Example: From Narrative Comments to Clear Intent

Suppose a system stores issued invoices. The **illustrative** contract of the example:

1. An invoice has line items whose unit price and quantity were locked at issuance time.
2. Document tax is calculated from **taxRateAtIssue**, not from the current tax rate.
3. The final total is **subtotal + tax**, with tax rounded down to whole VND in this example.
4. Reissuing an invoice must produce **the same result given the same locked-in data**.
5. Input data is already normalized; the example does not implement full validation, negative numbers, overly large numbers, or real-world tax policies.

These rules serve lesson purposes only; real taxes, rounding, and invoicing must follow the business contract and regulations applicable to the specific system.

### 6.1. Before: Many Descriptive Comments, Yet the Crucial Reason Is Missing

~~~typescript
type InvoiceLine = {
  unitPriceVnd: number;
  quantity: number;
};

type IssuedInvoice = {
  id: string;
  lines: InvoiceLine[];
  taxRateAtIssue: number;
};

type InvoiceAmounts = {
  subtotalVnd: number;
  taxVnd: number;
  totalVnd: number;
};

function calculateAmountsBefore(
  invoice: IssuedInvoice
): InvoiceAmounts {
  // Create subtotal variable.
  let subtotal = 0;

  // Iterate over lines.
  for (const line of invoice.lines) {
    // Multiply unit price by quantity.
    subtotal += line.unitPriceVnd * line.quantity;
  }

  // Calculate tax.
  const tax = Math.floor(subtotal * invoice.taxRateAtIssue);

  // Calculate total.
  const total = subtotal + tax;

  // Return amounts.
  return {
    subtotalVnd: subtotal,
    taxVnd: tax,
    totalVnd: total
  };
}
~~~

**Difficulty:** most comments only read back the operations; they do not tell why **taxRateAtIssue** is used. When a developer sees **currentTaxRate** in another module, they might think this function is using stale data and "fix the bug" by switching to the current rate, altering historical invoice results.

**Design signal:** the names **subtotal**, **tax**, and **total** are fairly clear, though the local variable names lack units. Extracting the subtotal calculation can be useful if that step is reused or needs isolated verification; creating a new class is not mandatory.

### 6.2. After: Let Code Say "What", Comments Say "Why"

~~~typescript
function calculateSubtotalVnd(
  lines: readonly InvoiceLine[]
): number {
  return lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );
}

function calculateAmountsAfter(
  invoice: IssuedInvoice
): InvoiceAmounts {
  const subtotalVnd = calculateSubtotalVnd(invoice.lines);

  // Under the reissuance contract, use the tax rate locked on the invoice.
  // Do not replace with the current tax rate, as it alters historical totals.
  const taxVnd = Math.floor(
    subtotalVnd * invoice.taxRateAtIssue
  );

  const totalVnd = subtotalVnd + taxVnd;
  return { subtotalVnd, taxVnd, totalVnd };
}
~~~

What changed:

| Aspect | Before | After |
| --- | --- | --- |
| **Operation narration** | Many comments saying "iterate", "calculate", "return". | Function and variable names show the calculation; removes non-informative comments. |
| **Reason for using old tax rate** | Not stated explicitly. | A concise comment states the reissuance constraint and what must not be changed. |
| **Result units** | Local variables did not state VND. | **subtotalVnd**, **taxVnd**, **totalVnd** expose units. |
| **Testability** | Calculations sat in one function. | Subtotal has its own contract and can be tested independently when needed. |
| **Behavior** | Calculates subtotal, tax, and total. | Preserves the exact same calculation and rounding order for valid inputs. |

**Note:** If the only problem is redundant comments, the simplest approach can be **removing narrative comments and renaming variables** without changing the **for** loop or extracting a helper. Extract Method is used here to illustrate one option for clarifying responsibilities; not every repetitive comment requires structural refactoring.

### 6.3. Should You Turn a "Why" Comment into a Very Long Function Name?

Someone might think of:

~~~typescript
calculateTaxUsingRateCapturedAtIssuanceToKeepHistoricalTotal();
~~~

This name tries to cram the whole rationale into the API, making the code hard to read and the naming unstable. A name like **calculateIssuedInvoiceTaxVnd** paired with **taxRateAtIssue** is enough to express the operation; a short comment holds the **motivation and historical exception**.

Names and comments should **complement**, not duplicate each other. When a rule is a critical invariant, it can also be expressed via an API that offers no path to recalculate from the current rate, backed by tests protecting it.

## 7. Testing: How to Protect Intent from Outdated Comments

If a comment says "reissuing must not use the current tax rate", a test should demonstrate the observable outcome when the current tax rate changes. For this example:

~~~typescript
// Jest/Vitest example; types and functions defined in section 6.
describe("reissued invoice amounts", () => {
  const issuedInvoice: IssuedInvoice = {
    id: "inv-42",
    lines: [
      { unitPriceVnd: 120_000, quantity: 2 },
      { unitPriceVnd: 50_000, quantity: 1 }
    ],
    taxRateAtIssue: 0.08
  };

  it("preserves the calculation when refactoring", () => {
    expect(calculateAmountsAfter(issuedInvoice))
      .toEqual(calculateAmountsBefore(issuedInvoice));
  });

  it("uses the tax rate captured on the issued invoice", () => {
    expect(calculateAmountsAfter(issuedInvoice)).toEqual({
      subtotalVnd: 290_000,
      taxVnd: 23_200,
      totalVnd: 313_200
    });
  });

  it("does not depend on an unrelated current tax rate", () => {
    const currentTaxRate = 0.1;
    expect(currentTaxRate).not.toBe(issuedInvoice.taxRateAtIssue);

    const reissued = calculateAmountsAfter(issuedInvoice);
    expect(reissued.totalVnd).toBe(313_200);
  });
});
~~~

The third test only shows that the function does not accept or read the local **currentTaxRate** variable in the example; it **does not yet simulate the system actually changing configuration**. In a real product, you must verify that the invoicing path uses the right snapshot, the reissuance flow does not depend on new config, and locked-in data is persisted/restored accurately. For currency, you must also test rounding rules and numeric representation as required.

### 7.1. Tests and Comments Do Two Different Jobs

- **Comments** explain **why** a decision exists, possibly stating operational conditions, history, or regulations.
- **Tests** verify **observable behavior**, such as output when config changes, under retries, or with boundary inputs.
- **Data types and APIs** restrict allowed states/usages when properly designed.
- **Business specs/ADRs** record major choices, rejected alternatives, and conditions for revisiting.

Do not say "since we have tests, we don't need comments" when tests only prove outputs without explaining policy origins. Conversely, "a comment already states it" is not enough to replace tests protecting behavior.

### 7.2. Both Comments and Tests Can Become Outdated Together

If business requirements change, both tests and comments must be reviewed together. A green test may be locking in behavior that is wrong under the new requirement; a well-written comment may cite an expired document. Policy decisions must be verified through authoritative sources, not inferred from code or comments alone.

## 8. Diagnosing a Suspect Comment Step by Step

Instead of declaring "redundant comment, delete it", try this workflow:

~~~mermaid
flowchart TD
  A["Read comment and related code"] --> B{"Is the information obvious from names, types, structure?"}
  B -- "Yes" --> C["Candidate narrative comment"]
  B -- "No" --> D["Look for rationale, contract, invariant, or warning"]
  C --> E{"Is the comment compensating for hard-to-read code?"}
  E -- "Yes" --> F["Consider Rename / Extract Method / organizing responsibilities"]
  E -- "No" --> G["Can delete if no information is lost"]
  D --> H["Verify with requirements, tests, history, owners"]
  H --> I{"Accurate and still in effect?"}
  I -- "Yes" --> J["Keep, make concise, place properly, add tests if needed"]
  I -- "No/unclear" --> K["Do not guess: investigate and clarify the contract"]
  F --> L["Small refactor, test, re-read"]
  G --> L
  J --> L
  K --> L
~~~

### Step 1 — Separate Observed Facts from Interpretation

Explicitly note:

- **What the code is doing:** reads tax rate snapshot, multiplies by subtotal, then rounds down.
- **What the comment claims:** historical invoice total must remain unchanged.
- **Available evidence:** tests, product decisions, data persistence contracts, incidents, or ADRs.
- **Unclear points:** was the tax rate or the tax amount locked? What happens to data from older versions?

Do not invent plausible-sounding reasons without a source. A comment claiming "required by law" can be seriously misleading if unverified.

### Step 2 — Check Whether the Comment Duplicates Information

Ask: **If the comment is removed, do readers still get the same meaning from names, types, and code?** If yes, the comment may add no value. If no, ask next: **should the missing info live in a name, API, test, doc, or comment?**

Example:

~~~typescript
// Only allow paid orders.
if (order.status !== "PAID") return false;
~~~

If this is just a current check, a function name **canIssueReceipt** or **isPaidOrder** can clarify it. If there is also a requirement **not to issue documents before payment to avoid sending invalid records**, that rationale may be worth keeping near the key decision, once verified.

### Step 3 — Check Proper Ownership of Knowledge

If a comment about the **free shipping threshold** is repeated in controller, email, and job, the issue may be that **the same policy is being copied**. Moving the policy to one place and letting display sites receive the result can reduce divergence risk. Still, two similar-looking thresholds may belong to **two independent policies**; distinguish their reasons for change.

If a comment about a **sorting algorithm** lives inside a pure helper, an invariant explanation can sit right above the algorithm. If a comment is about an **architectural decision** spanning multiple modules, an ADR or overview doc may be appropriate; the comment at the call site keeps a one-sentence summary and a stable link.

### Step 4 — Examine Relationships to Code Smells

If comments repeatedly compensate for:

- Vague names (**x**, **tmp2**, **flag**): prefer **Rename / Introduce Explaining Variable**.
- Functions with multiple responsibility sections: consider **Extract Method**, after protecting ordering and side effects.
- Classes mixing policy, I/O, and UI: examine responsibility boundaries before **Extract Class**.
- Multiple places maintaining one decision: inspect **Duplicate Code / Shotgun Surgery**, verifying identical semantics before merging.
- Strings/numbers with implicit meaning: use appropriate names or domain types; no need to keep literal-explaining comments forever.

Do not "fix smells by lookup table". Choose the smallest step that addresses an evidence-backed cause.

### Step 5 — Update Comments Alongside Protected Behavior

After refactoring, re-check whether the comment is still in the right place and accurately describes the logic. Comments overly tied to old variable names, lines, or ordering are easily forgotten when extracting functions.

If a comment holds an important warning, keep it **near the decision boundary** future maintainers are likely to edit, and add appropriate tests/contract checks. If the comment now merely repeats a newly renamed function, remove it to avoid two duplicate information sources.

## 9. How to Write Clear and Responsible "Why" Comments

A useful comment does not merely differ from a "what" comment; it must also be **accurate, specific, concise, and clearly scoped**.

| Aspect | Weak | Better |
| --- | --- | --- |
| **Target/constraint** | "Must do it this way." | "Keep taxRateAtIssue on reissue so locked-in amounts do not change." |
| **Cause** | "Fix strange bug." | "Do not retry this request with a new ID: gateway may process twice." |
| **Validity condition** | "Never delete." | "Remove legacy branch only after all v1 records have migrated." |
| **Verification source** | "Per requirement." | "Per adapter v2 contract; contract tests verify this field." |
| **Change scope** | "Do not touch!" | "Changing event publish order requires updating transaction/outbox guarantees." |
| **Specificity** | "For performance." | "Keep batching because upstream limits 200 records/request." |

The examples in the "Better" column still need to be **confirmed in a real project**. A clearly written yet fabricated sentence is still a bad comment.

### 9.1. Place Comments Near the Decisions They Protect

If a reason relates to using a snapshot instead of current config, place it right next to the value-source selection. If it relates to a **public contract**, place it in the API or appropriate documentation. If it is an architectural trade-off affecting multiple components, record the decision in a searchable document and use a short referencing comment.

Avoid placing a rationale only in a distant location where someone editing the logic will not see the warning. Also avoid copying a long comment verbatim across dozens of files — that is a form of scattered knowledge that can go stale.

### 9.2. Write About Invariants, Not Step-by-Step Narration

Example with idempotency:

~~~typescript
// Idempotency key is tied to the original request, not each retry.
// Generating a new key on retry may cause the gateway to treat it as another transaction.
const key = paymentRequest.idempotencyKey;
~~~

The comment clarifies the relationship that must hold. Correct execution still requires enforcement at the gateway/system level, timeouts, retries, and unknown-state handling. Comments should not be used to declare payment safety without tests or contract verification.

### 9.3. Avoid Writing Time-Bound Knowledge as Eternal Truth

A sentence like **"API X always limits to 100 records"** may become false once the provider changes its contract. Include version, date, or source when actually needed to understand the decision, and maintain contract tests or periodic checks if risk warrants it.

If a comment describes a **temporary choice**, describe the conditions required to remove/migrate it, rather than adding an indefinite TODO.

## 10. Comments Must Be Treated as Potentially Wrong Data

In a pull request, a comment may be:

- **Older than the code:** logic changed while the explanation was not updated.
- **Older than the requirement:** a new policy took effect while the comment still states the old level.
- **True in one environment, false in another:** differences in markets, contract versions, timezones, or configurations.
- **Right goal, wrong mechanism:** comment says "guaranteed once" while code only sends events sequentially without idempotency.
- **Protecting a bug by mistake:** a "do not touch" comment exists because of missing tests or an unverified workaround.
- **Lost verification source:** issue or doc was deleted, author is no longer on the team.

Do not automatically delete a suspected wrong comment, and do not automatically edit code to match the comment. Check the **authoritative source and required behavior**. In internal systems, prioritize tests, ADRs, integration contracts, PR history, and business owners; if sources are insufficient, explicitly note hypotheses and risks instead of asserting certainty.

### 10.1. "Comment Says One Thing, Code Does Another": Three Possibilities

With **// threshold 500000** next to **>= 600000**, there are at least three possibilities:

1. **Code is right, comment is old:** simply fix/remove the comment and keep the right tests.
2. **Comment is right, code has a bug:** fix the bug, test the threshold, and inspect affected historical data.
3. **Both lack context:** policy varies by market/time, requiring proper rule modeling and updating both sides.

Merely "syncing comment with code" only handles the first possibility. It does not automatically ensure requirements are met.

### 10.2. Should Code Quality Be Measured by Comment-to-Code Ratio?

Do not use **comment-to-code ratio** as a standalone quality target:

- A high ratio may represent API documentation and important algorithm explanations; or it may be hundreds of meaningless narrative comments.
- A low ratio may be self-describing code, or a design missing key rationales and contracts.
- Adding comments does not guarantee **cohesion**, lower **coupling**, or better tests.
- Deleting comments does not automatically fix **Long Method**, **Duplicate Code**, or wrong policies.

A more practical assessment is: **When changing a real requirement, can a maintainer locate the right decision point, understand constraints, and verify the change without guessing?**

## 11. Code Review Scenarios Requiring Subtle Distinction

### Scenario A — Long Comment Describing a Long Function

A **checkout()** function several hundred lines long has sections:

~~~typescript
// Check inventory
// Calculate discount
// Charge payment
// Send email
~~~

**Diagnosis:** comments provide sectioning but do not resolve mixing business logic and I/O. Verify which steps can be extracted into pure functions, which are orchestration, transactions, and retry constraints. **Extract Method** with clear names can help readability; do not move side effects around to reduce nesting if it breaks behavior.

### Scenario B — Comment Explaining a "Magic" Number

~~~typescript
// 86400000 is the number of milliseconds in one day.
expiresAt = createdAt + 86_400_000;
~~~

**Diagnosis:** the comment explains unit conversion but does not explain **whether the requirement is 24 elapsed hours or one local calendar day**. If the goal is a 24-hour TTL, a name **EXPIRATION_TTL_MS** may suffice and the comment becomes redundant. If the goal is a calendar day, adding milliseconds can be wrong across daylight saving transitions; proper time modeling is needed. Renaming a constant cannot fix a wrong business model.

### Scenario C — Workaround for an Old API Bug

~~~typescript
// Keep deduplication step to avoid reprocessing webhooks
// from the legacy integration version; see duplicate delivery test.
deduplicateByEventId(events);
~~~

**Diagnosis:** this is a comment about **rationale** and an important system condition; do not delete it just because **deduplicateByEventId** already describes the operation. Still, verify whether the dedup mechanism is sufficient under concurrency and key retention windows; a comment does not prove idempotency.

### Scenario D — Comment Explaining a Duplicated Decision

Controller, job, and UI all have **// VIP customers get 10% off** and compute the rate themselves. When the policy changes, the team must edit all three places.

**Diagnosis:** the problem does not lie primarily in the comment; this may be **Duplicate Code** and **Shotgun Surgery** from representing the same policy multiple times. After confirming all three places share the same VIP contract, centralize the decision and have the other components consume the result, rather than only replacing the comment with a shared constant.

### Scenario E — An Algorithm with an Invariant Comment

A parser has many branches, with an explanatory comment:

> At the start of each loop iteration, the pointer is at the first unconsumed character.

**Diagnosis:** this is an **algorithmic invariant** that can be very helpful even though it describes how things work. Only change it if proven wrong or if another structure expresses the invariant more clearly; do not delete under a "comments about how are bad" rule.

### Scenario F — Comment Mentioning an Unsourced Legal Risk

~~~typescript
// Law requires keeping all invoices for 10 years.
archive(invoice);
~~~

**Diagnosis:** legal constraints must be verified by jurisdiction, document type, effective period, and organizational policy. Do not turn an unsourced assertion into a technical requirement. You can keep a temporary note about **what needs verification**, but do not assert correctness or delete data based on guesswork.

## 12. Self-Check Exercises

### Exercise 1 — Which Comment Merely Restates the Code?

~~~typescript
// Add 1 to attempts.
attempts++;

// Do not use the new tax rate on reissue because the invoice must keep the old total.
const taxVnd = Math.floor(subtotalVnd * taxRateAtIssue);
~~~

**Question:** Which comment carries value about intent? What should be done with the other comment?

**Hint:** The first comment merely narrates **attempts++** and can usually be removed. The second explains why the snapshot is used; keep it if the requirement is verified, while protecting behavior with tests and locked-in data.

### Exercise 2 — Comment Contradicting the Code

The function checks threshold **>= 600_000**, while the comment still states **500,000**.

**Question:** Should you immediately change the code to 500,000 to match the comment?

**Hint:** No. Check requirements, threshold tests, change history, and the policy owner. The code might be right, the comment might be right, or both might lack context. Only fix according to verified behavior.

### Exercise 3 — Does Deleting Comments Solve Long Method?

A 200-line method has 12 section comments: **// validate**, **// calculate**, **// save**...

**Question:** Does deleting the 12 comments improve the design?

**Hint:** Not enough. If the method mixes multiple responsibilities, find where rules belong, I/O boundaries, and testability; you may **Extract Method**, rename, or separate responsibilities when evidence supports it. Yet do not split a cohesive algorithm into dozens of tiny classes just to reduce LOC.

### Exercise 4 — Is "Do Not Reorder" a Good Comment?

~~~typescript
// DO NOT REORDER!
await saveOrder();
await publishEvent();
~~~

**Question:** What is this comment missing and how should it be handled?

**Hint:** It lacks the specific constraint, consequence, and verification source. Understand whether subscribers read state immediately, partial-failure risks, outbox/transaction needs, and corresponding tests. Then write a concise rationale comment if still needed while ensuring the design is sufficiently reliable.

### Exercise 5 — Comment on a Bitwise Operation

A decoder function has **value & 0xff** and a comment explaining the byte field in the protocol.

**Question:** Is it right to delete the comment because it describes "how"?

**Hint:** Not necessarily. Comments about binary representations, protocol fields, or invariants help readers understand what is hard to infer from names. Verify the standard and keep it concise; prefer clear names where possible, but do not strip critical contract information.

### Exercise 6 — Multiple Identical Comments

Three services share the comment **// VIP discount = 10%**, yet one uses **0.1** and two use **0.08**.

**Question:** What is the first issue to investigate?

**Hint:** The likelihood that the same rule is maintained in scattered places and has diverged. Confirm whether the services actually share the same VIP policy, market, and effective date. If it is the same decision, centralize the policy and tests; do not just edit comments to match each number.

### Exercise 7 — When Is a TODO Meaningful?

Compare **// TODO fix legacy someday** with a comment specifying the branch is still needed for schema v1, an issue ID, the condition that legacy data has been migrated, and tests that need updating.

**Question:** Which comment is actionable?

**Hint:** The second comment specifies reason, scope, and completion criteria, though the issue/schema must still be verified. Vague TODOs should usually be clarified into owned tasks or removed if no longer purposeful.

### Exercise 8 — Deleting a Security Comment

A developer sees a warning comment not to log tokens and deletes it because "the code already uses a logger named **safeLogger**".

**Question:** Is that sufficient justification?

**Hint:** A function name does not prove sensitive data is not logged. Inspect the implementation, data boundaries, tests, and filtering mechanism. If the comment still communicates a necessary threat model, keep it in the right place; do not use comments as a substitute for technical controls.

### Exercise 9 — Comment and Tests Both Assert an Old Rule

The product owner confirmed the refund policy changed from 24 hours to 12 hours, yet code, comments, and tests still use 24 hours.

**Question:** Should we keep the old behavior because the tests are green?

**Hint:** No. Tests protect old behavior but do not dictate new requirements. Update specifications, code, tests, and comments to match the new policy, while checking effective times, historical transactions, and other channels using the decision.

## 13. Diagnostic Note Template for Comments in Code Review

| Field | Question to answer |
| --- | --- |
| **Current comment** | What does the comment verbatim explain? |
| **Observed behavior** | What does the code below do and what side effects does it have? |
| **Information type** | Obvious narration, rationale, contract, algorithm, warning, or TODO? |
| **Information lost if deleted** | Are names/types/tests enough to clarify? Would any invariant or constraint be lost? |
| **Verification source** | Requirement, ADR, tests, past PR, incident, policy owner, or partner contract? |
| **Code smell signals** | Are there Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery clues to investigate? |
| **Alternative hypothesis** | Could the comment be wrong/stale, or could the code be right yet missing rationale? |
| **Minimal change** | Delete redundant comment, rename, Extract Method, add tests, update docs, or separate responsibilities? |
| **Behavior protection** | Which tests are needed to guard ordering, boundary conditions, historical data, retries, and compatibility? |
| **Success criteria** | Readers understand **intent** and **behavior** more accurately; fewer guesses and lower change risk. |

## Takeaways

- **Comments that merely read back code** often create an extra description prone to going stale. Prefer clear names, types, and structure over line-by-line narration.
- **Rationale comments** are useful when explaining non-obvious choices, invariants, limits, compatibility exceptions, trade-offs, or sourced decisions.
- **"Only write why" is not a ban**: API docs, algorithm invariants, protocol notes, licenses, and real warnings can be essential.
- **Comments can mask code smells**, yet a comment alone does not prove Extract Class or Extract Method is required. Verify responsibilities, context, change history, and tests.
- **Comments can be wrong.** When text contradicts code, do not pick one side arbitrarily; verify against requirements and authoritative sources.
- **Good refactoring preserves behavior and makes intent easier to understand.** Tests protect results; comments preserve verified rationale; design limits misuse paths.

When encountering a comment, ask yourself: **"If I remove this sentence, will readers lose an important reason, constraint, or contract?"** If not, let the code speak for itself. If yes, **verify what is stated**, place it where it belongs, and protect the related behavior with appropriate tests or design boundaries.
