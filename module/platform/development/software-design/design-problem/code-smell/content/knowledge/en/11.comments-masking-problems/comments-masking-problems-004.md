# Using Clear Names and Extracting Functions to Replace Unnecessary Explanations

A snippet of code can contain plenty of comments and still be hard to understand. For instance: `// Calculate subtotal` sitting above a variable named `x`, or `// Check whether the customer qualifies` above a long chain of conditions with unnamed numbers. The comments are only **translating each line of code into prose**, while the code structure fails to reveal intent on its own. When code changes without the comments changing, outdated explanations can even mislead the reader.

That is a sign of **Comments Masking Problems**: comments are used to **cover up vague names, functions doing too much, unbounded rules, or unclear contracts**. The remedy is not deleting all comments. Name things after their intent, extract functions at meaningful boundaries, and **keep comments that supply information code itself cannot sufficiently express**, especially reasons, external constraints, and hard-to-guess decisions.

This lesson belongs to the **Comments Masking Problems** chapter of module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. The module focuses on identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verifying with **context, tests, and metrics**, and choosing appropriate refactorings. This lesson focuses on a supporting skill: using **clear naming and Extract Function/Method** to make code readable without turning "comment cleanup" into mechanical editing.

After this lesson, you can:

1. Identify comments compensating for **Mysterious Name**, **Long Method**, or unclear responsibility boundaries.
2. Distinguish comments explaining "**what**" from useful comments about "**why**", contracts, and exceptions.
3. Replace redundant explanations with variable, function, constant, and conditional names that express intent.
4. Extract cohesive groups of statements into helper functions while preserving behavior and side-effect ordering.
5. Know when **not to delete comments** and how to verify refactoring with tests, reviews, and business context.

## 1. When Is a Comment Masking a Problem?

Comments are a necessary means of communication in many cases. They become a signal worth investigating when **readers must rely on a comment to understand an operation that code naming and structure could express directly**.

~~~typescript
// Get item subtotal.
let x = 0;
for (const i of cart.lines) {
  x += i.p * i.q;
}

// Check if customer qualifies for discount.
if (cart.customer.t === "G" && cart.customer.a && cart.customer.s >= 500) {
  // Discount.
  x = Math.round(x * 0.9);
}

// Add remote area fee.
if (cart.z === "R") x += 50_000;
~~~

Readers have to decode `p`, `q`, `t`, `a`, `s`, `z`, `x`, and `"G"`, `"R"`. The comments describe the **general flow**, yet fail to clarify property concepts, currency units, the reason for the 500 threshold, or where the policy lives. This may be a combination of **Mysterious Name**, **magic values**, and a logic cluster that could be extracted into a function.

Try a simple check: **temporarily cover the comments and re-read the code**. If almost all behavior becomes unintelligible merely because variable/function names are too vague, that is a sign to improve how the code expresses itself. However, this check **does not mean every comment should be replaced by code**; legal constraints, compatibility reasons, and design context often cannot be inferred from syntax.

### 1.1. Types of Comments and Appropriate Responses

| Comment type | Example | Review action |
| --- | --- | --- |
| **Narrating a statement** | `// Increment i by 1` above `i++` | Usually remove if it adds no extra information |
| **Explaining an obscure name** | `// x is item subtotal` | Rename `x` to `subtotalVnd` if semantically accurate |
| **Explaining a block with its own intent** | `// Check discount eligibility` above six conditions | Consider a function `isEligibleForGoldDiscount()` |
| **Explaining mixed steps** | `// Step 1... Step 2...` throughout a long function | Check **Extract Function/Method** and cohesion of each step |
| **Explaining a non-obvious reason** | `// Keep original price version to reproduce old invoices` | May need to **keep**, adding spec/tests if appropriate |
| **Warning about a technical constraint** | `// Do not retry because receiver lacks idempotency` | Keep when accurate; add link to decision/issue or test |
| **Describing a public API** | Contract for parameters, errors, consumer compatibility | Keep and update with the API; do not replace with function name alone |
| **TODO/FIXME** | `// TODO: handle email send failure` | Investigate risk, attach issue if needed; do not delete just to tidy up |
| **Wrong or outdated comment** | `// No IO` on a function writing to database | Verify code/spec; fix or delete wrong comment, handle behavior separately |

**A comment is not a smell simply because it is long or contains the word TODO.** The question is whether the comment is hiding a real risk, forcing readers to guess, or providing misleading information.

## 2. Replacing Explanations with Intent-Revealing Names

Good names are not merely longer. They state the right **business concept, unit, state, and effect** at the scope readers need to know.

### 2.1. Variables: Name by Meaning, Not Position

~~~typescript
// Before: comment explains variable meaning.
let n = 0; // n is the count of failed payment attempts.

// After: meaning is in the name.
let failedPaymentAttemptCount = 0;
~~~

You should not rename every local variable `i` to a long name. In a few-line loop, `i` can be a very clear index. Yet a monetary variable passed across multiple calculations needs to distinguish **`subtotalVnd`**, **`discountedSubtotalVnd`**, and **`totalVnd`** if those concepts differ.

Names must also be **honest**: renaming `x` to `finalAmountVnd` would be wrong if the function has not yet added tax or shipping fees. Understand the contract before picking a name.

### 2.2. Constants: Replace "Mystery Numbers" with a Named Policy

~~~typescript
// Before:
if (customer.points >= 500) { /* ... */ } // Points threshold for GOLD.

// After:
const MIN_GOLD_DISCOUNT_POINTS = 500;
if (customer.points >= MIN_GOLD_DISCOUNT_POINTS) {
  /* ... */
}
~~~

A constant name lets maintainers know **what points threshold `500` represents**. Yet it does not explain **why the threshold is 500**. If the number is specified in an external policy or changes periodically, a comment describing the **source and how validity is managed** may still be necessary.

Do not extract every number into a constant. Values with obvious meaning in simple expressions (`0` as initial sum, `1` when incrementing a counter) usually do not need separate names. Business thresholds and measurement units carry much higher risk of confusion.

### 2.3. Booleans: Name the Condition Instead of Explaining the Expression

~~~typescript
// Before: must read a long condition or comment.
if (
  customer.tier === "GOLD" &&
  customer.active &&
  customer.points >= 500
) {
  // Apply discount for eligible GOLD customers.
}

// After: condition named after business contract.
if (isEligibleForGoldDiscount(customer)) {
  // Branch body performs required behavior.
}
~~~

An `isEligibleForGoldDiscount` function is only good if it genuinely checks **all conditions** under the policy. If there are also sales-channel, effective-date, or product-type conditions, that name may become overly broad. In that case, clarify a `policy` parameter, a more specific name, or where the behavior is owned.

In particular, do not use a generic name like `isValid()` for permission checks, input validation, and promotional rules alike. Different conditions usually have different error reporting and different owners.

### 2.4. Functions: Names Must Indicate Side Effects

~~~typescript
// Name and comment mismatch responsibility.
async function getInvoice(id: string): Promise<Invoice> {
  const invoice = await repository.findById(id);
  await repository.markAsViewed(id); // Update viewed timestamp.
  return invoice;
}
~~~

`getInvoice()` normally suggests a read operation, whereas the example **writes state**. If the business requires marking as viewed upon reading, a name like `loadInvoiceAndMarkViewed()` may express the contract more clearly. If the write operation is a separate responsibility, consider separating reading and updating when permitted.

Do not delete the warning about side effects and leave `getInvoice()` with surprising behavior. **The name must match behavior**, not merely replace a comment with a prettier phrase.

## 3. Running Example: Calculating a Quote with Too Many Comments

Suppose a quote use case has illustrative rules:

1. Item subtotal is the sum of `unitPriceVnd × quantity` across lines.
2. Customers in tier **GOLD**, who are active and have at least **500 points**, receive **10% off the item subtotal**.
3. The discount is rounded to an integer VND amount **before** adding the delivery fee.
4. **REMOTE** zone delivery adds **50,000 VND**; LOCAL zone adds no fee.
5. `quoteTotalVnd()` only calculates the price; it does **not** save an order or send notifications.

To focus on refactoring, assume unit prices and quantities have already been validated at a trusted boundary; a real product must handle price-viewing permissions, data sources, and abnormal values separately. The numbers here are **assumed rules for the lesson**, not policies of a real project.

### 3.1. Initial Version: Comments Carrying the Responsibility of Names

~~~typescript
type OldCart = {
  c: { t: "STD" | "G"; active: boolean; p: number };
  z: "L" | "R";
  lines: Array<{ p: number; q: number }>;
};

function calc(cart: OldCart): number {
  // Step 1: calculate item subtotal.
  let x = 0;
  for (const i of cart.lines) {
    x += i.p * i.q;
  }

  // Step 2: calculate discount if customer is GOLD, active, and has >= 500 points.
  if (cart.c.t === "G" && cart.c.active && cart.c.p >= 500) {
    x = Math.round(x * 0.9); // 10% off.
  }

  // Step 3: add delivery fee if remote zone.
  if (cart.z === "R") {
    x += 50_000;
  }

  // Step 4: return quoted total.
  return x;
}
~~~

The comments are not necessarily wrong; they help guess intent at first glance. Yet maintainers must constantly **translate between comments and vague symbols**. If a seasonal delivery-fee condition is added, it is easy to update the statement and forget `// Step 3`. If a change applies delivery fees before discounts, an outdated comment can hide a rounding bug.

In this example, three reasonable directions exist:

- Rename fields, variables, and functions to clarify their **roles**.
- Separate named **concepts**: item subtotal, GOLD eligibility, delivery fee, quoted total.
- Keep explanations that do not emerge directly from expressions, such as **why the delivery fee is excluded from the discount base** if that is an important rule to cross-check with the specification.

### 3.2. Identifying Intent and Boundaries Before Extracting

| Original block | Clearer intent | Required data | Result | Side effect |
| --- | --- | --- | --- | --- |
| Loop computing `x` | `calculateSubtotalVnd` | Order lines | Item subtotal | None |
| GOLD condition | `isEligibleForGoldDiscount` | Customer | Eligibility boolean | None |
| Multiply `0.9` and round | `applyGoldDiscountVnd` | Subtotal, eligibility | Discounted subtotal | None |
| Remote area fee | `calculateDeliveryFeeVnd` | Delivery zone | Delivery fee | None |
| Combine values | `calculateQuotedTotalVnd` | Cart | Quoted total | None |

Creating these helper functions is **one illustrative option**, not a rule of "one function per calculation". In a small codebase, a few fee lines can stay directly inside the quote function if they are already clear and do not obscure intent.

### 3.3. After Naming and Extracting Functions

~~~typescript
type Customer = {
  tier: "STANDARD" | "GOLD";
  active: boolean;
  points: number;
};

type OrderLine = {
  unitPriceVnd: number;
  quantity: number;
};

type Cart = {
  customer: Customer;
  deliveryZone: "LOCAL" | "REMOTE";
  lines: OrderLine[];
};

const MIN_GOLD_DISCOUNT_POINTS = 500;
const GOLD_DISCOUNT_RATE = 0.1;
const REMOTE_DELIVERY_FEE_VND = 50_000;

function calculateSubtotalVnd(lines: OrderLine[]): number {
  return lines.reduce(
    (subtotalVnd, line) =>
      subtotalVnd + line.unitPriceVnd * line.quantity,
    0
  );
}

function isEligibleForGoldDiscount(customer: Customer): boolean {
  return (
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= MIN_GOLD_DISCOUNT_POINTS
  );
}

function applyGoldDiscountVnd(
  subtotalVnd: number,
  customer: Customer
): number {
  if (!isEligibleForGoldDiscount(customer)) {
    return subtotalVnd;
  }
  return Math.round(subtotalVnd * (1 - GOLD_DISCOUNT_RATE));
}

function calculateDeliveryFeeVnd(
  deliveryZone: Cart["deliveryZone"]
): number {
  return deliveryZone === "REMOTE" ? REMOTE_DELIVERY_FEE_VND : 0;
}

function calculateQuotedTotalVnd(cart: Cart): number {
  const subtotalVnd = calculateSubtotalVnd(cart.lines);
  const discountedSubtotalVnd = applyGoldDiscountVnd(
    subtotalVnd,
    cart.customer
  );
  const deliveryFeeVnd = calculateDeliveryFeeVnd(
    cart.deliveryZone
  );

  return discountedSubtotalVnd + deliveryFeeVnd;
}
~~~

The new version primarily uses names to show **what is being calculated** and where each step lives. Someone reading `calculateQuotedTotalVnd()` does not need to open helper functions just to see there are three steps: sum item subtotal, apply discount, add delivery fee.

**Important:** This is a behavior-preserving example **under the stated calculation and assumed conditions**. Changing `subtotal * 0.9` to `subtotal * (1 - 0.1)` is equivalent in business meaning, yet with IEEE 754 floating-point numbers, different representations/computations can lead to tiny rounding differences at boundary cases. In a real refactoring with strict output-preservation requirements, **keep the original arithmetic expression**, or thoroughly test values near rounding boundaries before changing the formula. Changing a monetary calculation algorithm should be treated as a separate decision.

### 3.4. Keep "Why" Comments in the Right Place When Grounded

If the specification actually forbids discounting the delivery fee, a comment describing the **constraint**—not merely restating addition—can be useful:

~~~typescript
function calculateQuotedTotalVnd(cart: Cart): number {
  const subtotalVnd = calculateSubtotalVnd(cart.lines);
  const discountedSubtotalVnd = applyGoldDiscountVnd(
    subtotalVnd, cart.customer
  );
  const deliveryFeeVnd = calculateDeliveryFeeVnd(cart.deliveryZone);

  // Per quote policy: GOLD discount applies only to item subtotal,
  // not delivery fee. Preserve this order when updating fee schedules.
  return discountedSubtotalVnd + deliveryFeeVnd;
}
~~~

This comment can be backed or replaced by a business test alongside policy documentation if the organization already maintains a clear spec source. If kept, the comment must be **accurate, verifiable, close to the relevant code, and updated alongside the rule**. Do not write "per policy" unless a confirmed policy actually exists.

## 4. Extract Function/Method: Turning an Explanatory Block into a Meaningful Call

A comment beginning with "check registration eligibility", "lock fee from tariff", or "ensure return conditions" can point to a **conceptual boundary** worth extracting. Yet a block of `if` statements is not automatically a helper function that must be created.

Example:

~~~typescript
// Before: readers must inspect the condition to understand "allowed to issue".
function issueInvoice(invoice: Invoice): void {
  // Issue only if invoice is in draft and has at least one line.
  if (invoice.status !== "DRAFT" || invoice.lines.length === 0) {
    throw new Error("Invoice cannot be issued");
  }
  invoice.status = "ISSUED";
}
~~~

In this example, assume `Invoice` is a mutable domain object with `status` and `lines`, and the issuance policy matches the comment. You can extract:

~~~typescript
function canIssueInvoice(invoice: Invoice): boolean {
  return invoice.status === "DRAFT" && invoice.lines.length > 0;
}

function issueInvoice(invoice: Invoice): void {
  if (!canIssueInvoice(invoice)) {
    throw new Error("Invoice cannot be issued");
  }
  invoice.status = "ISSUED";
}
~~~

The name `canIssueInvoice` states the **domain condition**; `issueInvoice` retains the state-update responsibility. You could place this condition directly on the `Invoice` entity if it owns the issuance invariant. Choosing **Move Method** should follow domain design, not merely a desire to remove a comment.

### 4.1. Checking Whether a Helper Function Has Real Intent

Before extracting, ask:

1. Can I name it using **domain language**, without resorting to `part1`, `doThings`, or `helper`?
2. Does the new function have a concise, clear input/output contract?
3. Does someone reading the main flow understand better **without opening** the new function?
4. Does the new function hide an important rule, alter ordering, or introduce hidden state?
5. Does it move changeable logic closer to the **responsibility owner**?

An `isEmptyCart(cart)` function merely returning `cart.lines.length === 0` might be too granular if called once in a clear context. Yet if "empty cart" ignores canceled items and is used in multiple situations, that same name adds value because it **encapsulates a rule**.

### 4.2. Do Not Use Function Names as a New Screen

~~~typescript
// Name sounds good, yet implementation still holds multiple responsibilities.
async function completeCheckout(request: CheckoutRequest) {
  // 200 lines calculating prices, writing database, sending mail, updating reports.
}
~~~

Renaming `process` to `completeCheckout` may improve searchability, yet **does not fix Long Method or Large Class** if responsibilities remain mixed. If the code has multiple independent phases, see whether you can use functions with clear contracts and keep an orchestration method for the use case.

Do not extract logic into `CheckoutUtil.doEverything()` just to make the original method shorter. Moving complexity into a shared utility with no clear ownership can create a new smell.

## 5. Distinguishing "What/How" Comments from "Why/Constraint" Comments

There is no absolute keyword rule. A comment starting with "because" can still be meaningless, while a comment describing "how" can sometimes be vital for a difficult algorithm. Evaluate the **information it adds beyond the code**.

| Question when reading a comment | Mostly replaceable with clearer code | Often has a reason to stay |
| --- | --- | --- |
| Only explains `tmp`, `x`, `d`? | Rename variables after concepts | When external identifier constraints prevent renaming |
| Only repeats `if (x > 0)`? | Name the condition or keep expression if clear enough | If the **threshold 0** has a non-obvious policy source |
| Only says "call database then send email"? | Extract functions and name side effects accurately | When ordering is mandatory due to transactions or external systems |
| Explains why a simpler solution was not used? | Code cannot express all design trade-offs | Keep concise decision rationale with evidence |
| Describes API/DB version constraints? | Not merely code style | Keep, with compatibility tests and source links |
| Notes how a specialized algorithm works? | Can improve names, create diagrams or examples | Keep invariants, mathematical proofs, or non-obvious complexity |

### 5.1. Examples of "Why" Comments Worth Keeping

~~~typescript
async function sendReceipt(orderId: string): Promise<void> {
  // Receiver does not yet support idempotency keys; do not auto-retry
  // on ambiguous errors where delivery status is unknown, to avoid duplicate sends.
  await receiptGateway.send(orderId);
}
~~~

The comment explains an **integration constraint** that the name `sendReceipt` cannot fully convey. If the real system later gains safe retries or an outbox, the explanation must be updated; better yet, tie it to service contracts and tests. Do not keep this comment as an eternal truth, since it depends on the receiver's capabilities.

Another example:

~~~typescript
function calculateHistoricalTax(
  invoice: Invoice,
  policySnapshot: TaxPolicySnapshot
): number {
  // Use the tax schedule attached to the transaction, not the current schedule:
  // issued invoices must remain reproducible after policy changes.
  return applyTaxPolicy(invoice, policySnapshot);
}
~~~

This is a **historical data preservation** rationale, very different from `// Call applyTaxPolicy`. In a real product, this rule must be confirmed with business/legal stakeholders and backed by tests proving old records do not change when tax schedules are updated.

### 5.2. Public Documentation and Inline Code Comments Serve Different Purposes

API documentation like JSDoc may need to describe **units, error conditions, side effects, versioning, and backward compatibility**, even when the function name is clear:

~~~typescript
/**
 * Returns the quoted total in whole VND.
 * Does not save an order or reserve inventory.
 * Value is valid only for the policy and input data of this call.
 */
function calculateQuotedTotalVnd(cart: Cart): number {
  // Clear-named implementation as in the earlier example.
  return 0; // Dummy value solely to illustrate the API signature.
}
~~~

The snippet above is only a **documentation syntax example**; the stub `return 0` is not business implementation and must not replace the function defined in section 3. Note that documentation comments must also **match actual behavior**. When public contracts are managed in OpenAPI, schemas, or separate docs, keep those sources in sync rather than letting each comment create a separate contract version.

## 6. Signs That a Comment Is Outdated or Misleading

### 6.1. Comment and Code Contradict

~~~typescript
// No side effects; only returns invoice details.
async function loadInvoice(id: string) {
  const invoice = await repository.findById(id);
  await auditRepository.recordInvoiceView(id);
  return invoice;
}
~~~

The comment is wrong: the code writes an audit record. There is insufficient basis to **delete audit logging** just to match the comment. First verify the contract and side effect: is auditing required, may it fail, do callers know? Then fix the name, comment, or architecture accordingly.

### 6.2. Comment Forgotten After a Rule Change

~~~typescript
const MIN_POINTS = 600;
// Customers with 500 points receive a discount.
const eligible = customer.points >= MIN_POINTS;
~~~

This could be an old comment, or it could be wrong code. **Do not pick one side arbitrarily** without checking specifications and tests. Concluding "just change the comment to 600" is dangerous if the business still requires a 500 threshold.

### 6.3. TODO Hiding an Unhandled Risk

~~~typescript
// TODO: if sending the receipt fails, ensure no duplicate send occurs.
await receiptGateway.send(orderId);
~~~

Deleting the TODO does not improve the design. You must identify the real risk, impact severity, idempotency/retry strategy, or appropriate outbox mechanism; log an issue and tests as needed. **A refactoring scope aimed at renaming/extracting functions does not by itself solve distributed transactions.**

### 6.4. Comments Disabling Code

~~~typescript
// await repository.save(order);
await queue.publish(order);
~~~

Commented-out code may be a leftover from a migration or unfinished maintenance work. Neither restore nor delete by default; check history, system contracts, and current error handling. If you decide to remove the leftover, verify tests and ensure no rollback path depends on it. This is verified cleanup, not merely "reducing comment lines".

## 7. Refactoring Workflow: From Comments to Self-Explaining Structure

A controlled process should separate **observation**, **verification**, **change**, and **testing**. Avoid bundling renames, class splits, bug fixes, and deleting all comments into one giant diff whenever avoidable.

1. **Read full behavior:** inputs, outputs, state, side effects, errors, and step ordering. Also inspect callers and specifications when needed.
2. **Classify comments:** which merely narrate code; which explain constraints; which show signs of inaccuracy or hold critical TODOs?
3. **Diagnose root cause:** obscure names, long conditions, mystery constants, functions with too many responsibilities, or rules placed in the wrong owner?
4. **Record contracts to preserve:** edge cases, rounding, I/O ordering, error behavior, and key business conditions.
5. **Protect with tests before changing:** use spec-based tests when available; characterization tests if only current behavior is known and correctness still needs verification.
6. **Rename before extracting when appropriate:** use semantic symbol rename to avoid accidentally editing strings, colliding names, and imports.
7. **Extract Function/Method for cohesive intent blocks:** let readers understand the main flow without immediately opening helper functions; pass required data explicitly.
8. **Keep/refresh needed comments:** rule origins, performance decisions, compatibility, transactions, and non-obvious invariants; verify comment accuracy.
9. **Re-read code without explanatory comments:** are names accurate, is each step at the right abstraction level, are there too many trivial helpers?
10. **Run tests/typecheck/review diff:** compare behavior, errors, side-effect order, and API scope; check whether the new structure is genuinely easier to modify.

### 7.1. Verifiable Review Template

~~~text
Location: quoteTotal(cart)
Observations:
- Comments "Step 1", "Step 2", "Step 3" explain variable x and fields p/q.
- Function combines subtotal calculation, GOLD eligibility, and delivery fee calculation.

Hypotheses:
- Vague names are why comments are needed to translate each step.
- Calculation parts can carry clearer business names.

To verify:
- Are GOLD conditions and rounding timing right per specification?
- Is the delivery fee included in the discount base?

Candidate refactorings:
- Rename data fields and constants.
- Extract Function for subtotal, GOLD eligibility, delivery fee.
- Keep comment explaining the rule excluding delivery fee from discounts if grounded.

Verification:
- Test STANDARD/GOLD, 499/500 points, LOCAL/REMOTE.
- Test rounding boundary values; ensure no side effects.
~~~

This template helps reviewers see **the reason for changing the code**, rather than merely receiving a request to "remove comments". If analysis reveals no block needing extraction, renaming a few variables may be enough.

## 8. Testing: A More Readable Refactor Can Still Alter Behavior

True renaming rarely affects runtime behavior, yet extracting functions can accidentally alter execution order, boundary conditions, thrown errors, or mutated state. With monetary amounts, rounding can also change results.

### 8.1. Cases Under the Illustrative Specification

Suppose a cart has two identical items at 100,000 VND each, subtotal 200,000 VND:

| Customer | Points | Delivery zone | Subtotal | Discount | Delivery fee | Expected total |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| STANDARD active | 600 | LOCAL | 200,000 | 0 | 0 | **200,000 VND** |
| GOLD active | 500 | LOCAL | 200,000 | 20,000 | 0 | **180,000 VND** |
| GOLD active | 500 | REMOTE | 200,000 | 20,000 | 50,000 | **230,000 VND** |
| GOLD active | **499** | REMOTE | 200,000 | 0 | 50,000 | **250,000 VND** |
| GOLD inactive | 800 | REMOTE | 200,000 | 0 | 50,000 | **250,000 VND** |

Key points are **`points >= 500`** and discounting **before** the delivery fee. The 499/500 test catches a one-character bug (`>` vs `>=`). The inactive GOLD test ensures we do not accidentally drop the `active` check when naming `isEligibleForGoldDiscount`.

### 8.2. Unit Test Example for the Refactored Function

With Vitest, assuming `Cart` and `calculateQuotedTotalVnd` from section 3 are imported from the application module:

~~~typescript
import { describe, expect, it } from "vitest";

function sampleCart(
  points: number,
  active: boolean,
  tier: Customer["tier"],
  zone: Cart["deliveryZone"]
): Cart {
  return {
    customer: { tier, active, points },
    deliveryZone: zone,
    lines: [{ unitPriceVnd: 100_000, quantity: 2 }]
  };
}

describe("calculateQuotedTotalVnd", () => {
  it("keeps GOLD policy at the 500-point threshold", () => {
    expect(calculateQuotedTotalVnd(
      sampleCart(500, true, "GOLD", "REMOTE")
    )).toBe(230_000);
    expect(calculateQuotedTotalVnd(
      sampleCart(499, true, "GOLD", "REMOTE")
    )).toBe(250_000);
  });

  it("does not discount inactive GOLD customers", () => {
    expect(calculateQuotedTotalVnd(
      sampleCart(800, false, "GOLD", "REMOTE")
    )).toBe(250_000);
  });

  it("does not alter total for STANDARD in LOCAL zone", () => {
    expect(calculateQuotedTotalVnd(
      sampleCart(600, true, "STANDARD", "LOCAL")
    )).toBe(200_000);
  });
});
~~~

These tests guard **expected business values**, rather than deriving expectations from the implementation itself. To control `Math.round` effects, add odd amounts sitting near rounding boundaries, and verify operation ordering if strict numerical compatibility is required.

### 8.3. Tests Must Fit the Refactoring Type

| Refactoring | What to test/check | Easy-to-miss bugs |
| --- | --- | --- |
| **Rename Variable/Function** | Typecheck, call sites, imports/exports, public API if any | Renaming the wrong symbol, missing dynamic access |
| **Extract Condition** | True/false branches, boundary values, edge-case inputs | Dropping a condition or inverting a branch |
| **Extract Function** | Inputs/outputs, state mutations, exceptions, ordering | Hidden closures, missing `await`, changed evaluation timing |
| **Move Method** | State ownership and invariants; dependency direction | Creating new Feature Envy or circular coupling |
| **Delete explanatory comments** | Review readability and check no critical warnings were removed | Losing policy context, workaround causes |
| **Fix wrong comments** | Cross-check spec, tests, and actual code | "Fixing" a comment to legitimize a bug |

**Green tests do not prove name quality**, yet they help prevent refactoring from altering behavior. Whether code is easier to understand must be evaluated through ease of locating edit points, dependency levels, and context-aware review experience.

## 9. When Can Comments Not Be Replaced by Names or Helper Functions?

### 9.1. Security, Consistency, and Compatibility Reasons

A comment may describe:

- Why sensitive information is not logged even though the data is present on the object.
- Why permission checks are needed at this boundary rather than only in the UI.
- Why a specific transaction, lock, or retry ordering is mandatory.
- Why a parser accepts a legacy format no longer produced by new data.
- Why changing a JSON field or monetary representation would break old consumers.

These factors are **causes, assumptions, or limits external to the code**; a function name is usually insufficient to convey them. When relevant architecture docs, decision records, or standards exist, a short comment can link to that source. Do not write comments asserting "legally required" unless backed by verified evidence.

### 9.2. Algorithms That Cannot Explain Themselves by Name Alone

For a complex numerical algorithm, the name `calculateChecksum` cannot explain loop invariants, proof conditions, numerical stability reasons, or formula origins. Diagrams, mathematical notes, and boundary examples can still make maintenance safer. **Over-splitting** an algorithm can make data flow harder for readers to follow.

### 9.3. Warning About a Non-Obvious Choice

~~~typescript
// Keep the policy snapshot applied when the invoice was created.
// Do not fetch the latest policy when reloading historical invoices.
const taxPolicy = invoice.taxPolicySnapshot;
~~~

The comment conveys **something that must not be done** which current code cannot prove by name alone. Combined with tests covering historical invoice reproduction, comments and tests protect the rule far better.

### 9.4. Comments Must Be Maintained Like a Contract

Comments are not checked by the compiler. Therefore:

1. Place them **right next to the relevant code** to increase the chance they are kept updated.
2. Avoid repeating the same rule in dozens of places; if a central policy source exists, use a stable name/path reference.
3. When changing behavior, search for related comments and inspect them.
4. Do not write "never touch this" without stating **conditions, consequences, and evidence**.
5. For bug workarounds, state validity conditions and how to verify removal; avoid outdated comments lingering indefinitely.

## 10. Pitfalls When Fixing Comments Masking Problems

| Mistake | Why it fails to solve the real problem | Better response |
| --- | --- | --- |
| **Deleting all comments** | Loses rationale, contracts, warnings, and hard-to-infer context | Classify before deleting |
| **Long but inaccurate renames** | `finalTotal` might not include tax or fees yet | Check against business rules, units, and state |
| **Creating helpers for single statements** | Forces readers to jump across meaningless functions | Extract blocks with a genuine single intent |
| **Creating `processData()`** | Simply moves comments into a vague abstraction | Find names reflecting outcomes or domain actions |
| **Hiding side effects in `get`/`calculate`** | Surprises callers with write operations | Name accurately; separate reads/writes if appropriate |
| **Changing logic while cleaning comments** | Hard to tell if test failures come from rename, extract, or rule changes | Keep changes small, lock behavior |
| **Deleting unresolved TODOs** | Real risk persists while losing its trace | Record and handle according to priority |
| **Keeping comments that are no longer true** | Wrong comments can be worse than no comments | Cross-check and fix comment/behavior per contract |
| **Dumping every rule into Utilities** | Simply moves the smell to an ownerless place | Place behavior in an appropriate module/domain policy |

A good refactoring makes **intent easier to see and change risk lower**, not merely reducing comment lines or increasing method counts.

## 11. Connections to Other Code Smells in the Module

Over-explaining comments can be a signal pointing to other smells; yet you should not jump to conclusions from the mere presence of comments.

| Related smell | Typical comment pattern | What to verify? |
| --- | --- | --- |
| **Mysterious Name** | `// x is item subtotal` | Does renaming clarify meaning without changing the contract? |
| **Long Method** | `// Step 1`, `// Step 2`, and long conditional blocks | Are multiple intents/abstraction levels mixed in one method? |
| **Large Class** | Regions `// Pricing`, `// Reporting`, `// Notifications` in one class | Do groups have independent reasons to change and low cohesion? |
| **Duplicate Code** | Same comment "apply 10% discount" across multiple flows | Is the same policy copied, or are they two independent rules? |
| **Feature Envy** | Comment explaining why a function accesses many fields on another object | Which entity or policy truly owns the rule? |
| **Shotgun Surgery** | Comment "remember to also update three other modules when pricing changes" | Does history show a scattered rule with missed edits? |

For example, a comment `// When changing discounts, remember to update quote, checkout, and email` is a clue that **Shotgun Surgery** might exist, yet not proof on its own. If email only **displays** the price without calculating it, updating templates may be a legitimate dependency. Check where **pricing calculation knowledge is actually owned**.

Similarly, code sections divided by `// Pricing`, `// Reporting`, `// Persistence` within one class are a reason to inspect for **Large Class**. If the class is merely a facade orchestrating steps, dividing into sections might just be code organization; do not split classes based on comment count.

## 12. Practice: Keep or Replace the Comment?

For each scenario, note **whether the comment adds real information**, **why readability suffered**, and **a verifiable handling approach**.

### Scenario A — Variable Name Omits Units

~~~typescript
const t = 30_000; // t is timeout in milliseconds.
await requestWithTimeout(t);
~~~

**Hint:** If the API expects milliseconds, `requestTimeoutMs` or `timeoutMs` usually replaces the comment. Verify `requestWithTimeout`'s contract, since `30_000` could be milliseconds or another unit depending on the library.

### Scenario B — Comment Explaining an Eligibility Rule

~~~typescript
// Customer qualifies for discount when GOLD, active, and >= 500 points.
if (customer.tier === "GOLD" &&
    customer.active && customer.points >= 500) {
  applyDiscount();
}
~~~

**Hint:** If this is a stable domain concept, you can use `isEligibleForGoldDiscount(customer)` and constant `MIN_GOLD_DISCOUNT_POINTS`. Yet verify whether `applyDiscount()` has side effects and whether GOLD policy has other conditions.

### Scenario C — Comment Warning of API Compatibility

~~~typescript
// Field amount_vnd must remain a JSON number in API V1.
// Some older clients cannot read the new Money object.
return { amount_vnd: moneyVnd.value };
~~~

**Hint:** Keep the comment if it reflects the active contract; you can move details to contract documentation and add serializer tests. Changing an internal model does not permit arbitrarily changing the V1 payload shape.

### Scenario D — Function Divided into Three Regions by Comments

`processOrder()` has comments `// Validate`, `// Calculate`, `// Persist`, `// Notify`. Each region has many lines; only the pricing part can be tested independently, yet it currently requires mocking the database.

**Hint:** This is a signal to investigate **Long Method / mixed responsibilities**. Consider Extract Function for pure pricing and clearly named steps; keep I/O ordering. It is not mandatory to extract every step into its own class.

### Scenario E — Comment About a Hard-to-Guess Decision

~~~typescript
// Issued invoices must use the tax schedule at issuance time,
// not recalculated with the current tax schedule.
const rate = invoice.issuedTaxRate;
~~~

**Hint:** The comment adds an important reason, likely worth keeping and testing with historical invoices. The name `issuedTaxRate` clarifies the data yet does not replace the full context of reproducing results.

### Scenario F — TODO After an Incident

`// TODO: add idempotency key for order webhook` appeared after a duplicate-send bug; no issue or test exists yet.

**Hint:** Do not delete the TODO during code cleanup. Investigate integration requirements, create an owned issue, reproduction tests, or an appropriate handling mechanism. This is a behavioral/consistency risk, not merely a comment issue.

### Scenario G — Comment and Code Mismatch

`// Check customer has at least 500 points` yet code uses `customer.points > 500`.

**Hint:** Do not decide immediately whether to edit the comment or the operator. Check specifications and test the **500** boundary. If the requirement is `>= 500`, the code has a bug; if `> 500`, the comment is wrong. Fix the right problem and guard it with a regression test.

## 13. Pre-Completion Review Checklist

- [ ] Does this comment merely restate **an expression**, or provide **rationale/conditions** not inferable from code?
- [ ] Do variable, function, and constant names accurately express **intent, units, and effects**?
- [ ] Does a comment describing **multiple steps** point to a block worth Extract Function?
- [ ] Do new function boundaries have clear inputs/outputs, without creating hidden dependencies or too many tiny helpers?
- [ ] Have comments on **compatibility, errors, algorithms, security, and transactions** been verified and kept where needed?
- [ ] Does any old comment contradict code or specification? If so, did we investigate rather than guess which side is right?
- [ ] Do TODO/FIXME items represent unhandled risks, and do those risks have owners?
- [ ] Have **behavior-preserving refactorings** been separated from bug fixes or business requirement changes?
- [ ] Do tests protect boundary conditions, rounding, exceptions, and relevant side effects?
- [ ] If a renamed function belongs to a public API, have imports, consumers, and compatibility been considered?
- [ ] After replacing redundant explanations, can readers follow the **main flow from code** without guessing?

**Key takeaway:** Comments are not the enemy of clean code. **Comments used to translate vague names and poorly bounded code blocks** can mask a design issue: rename semantically, extract functions by intent, and use tests to preserve behavior. Conversely, comments describing **why the system must obey a non-obvious constraint** remain valuable. The goal is not the fewest comments possible, but **code revealing what it can reveal, while comments supply the information code cannot state clearly on its own**.
