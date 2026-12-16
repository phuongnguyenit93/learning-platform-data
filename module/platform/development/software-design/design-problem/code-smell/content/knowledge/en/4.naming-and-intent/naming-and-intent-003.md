# Naming by Business Intent Instead of Only Describing Technical Operations

In an ordering system, two methods **processData** and **checkValue** may work properly, have tests, and satisfy all current requirements. Yet a maintainer still has to read their entire bodies to learn: which data is processed, which value is checked, and **why** that check matters. If the method actually determines whether an order qualifies for free shipping, **isEligibleForFreeShipping** usually communicates much more meaning than **checkValue**.

Naming is part of design. Names help readers infer **responsibilities**, **business intent**, **true/false conditions**, and **promised behavior**. A good name cannot rescue a misplaced responsibility, yet a vague name often obscures boundaries between business policy, orchestration, and technical operations. Learning to name well is therefore also learning to read signs such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery with solid evidence.

This lesson in the **Naming and Intent** chapter focuses on choosing names based on real behavior and context, verifying them against requirements, tests, and change history, and only then deciding whether to apply Rename, Extract Function, Move Method, or Extract Class.

## Learning objectives

After this lesson, you will be able to:

- Recognize names that only recount technical operations without expressing the code's purpose.
- Write variable, function, class, and API names that accurately reflect domain concepts, conditions, and outcomes.
- Distinguish names for **side-effect-free queries** from names for **state-mutating commands**.
- Spot situations where renaming merely hides misplaced responsibilities or inconsistent behavior.
- Rename safely based on contracts, counterexamples, tests, and compatibility scope.

## 1. Technical names answer "how"; intention-revealing names answer "what for"

A name can accurately describe an operation without showing its purpose. For instance, **setValue** says the program assigns a value; it does not say whether this **applies a promotion**, **locks an account**, or **confirms an order**. Both operations are assignments, yet they have completely different business consequences and preconditions.

| Operation-focused name | What remains unclear | Intention-revealing name, if matching behavior |
| --- | --- | --- |
| **checkOrder** | Checking what, returning a result or throwing? | **isEligibleForCancellation** if it only answers a cancellation condition. |
| **updateStatus** | Which status, under what circumstances? | **markOrderAsDispatched** if recording that the order was handed off to shipping. |
| **processPayment** | Authorizing, capturing, refunding, or reconciling? | **authorizePayment**, **capturePayment**, or **refundPayment** per actual operation. |
| **handleUser** | Handling what about the user? | **suspendAccountForPolicyViolation** if actually suspending an account for a violation. |
| **calculate** | Calculating which quantity, by what rule? | **calculateRefundableAmount** if returning the amount still eligible for refund. |
| **flag** | Which condition does the flag represent? | **hasExceededLoginAttemptLimit** if representing exceeding the login attempt limit. |
| **data** | Which domain concept does the data belong to? | **shippingAddress**, **outstandingBalanceCents**, **refundDecision** by role. |

These are **candidate name examples**, not a mechanical replacement table. A **checkOrder** function might validate multiple invariants and throw errors; blindly renaming it to **isEligibleForCancellation** would be misleading if it does not actually return a boolean. To choose a name, read the behavior and verify requirements.

### 1.1. Naming by intent does not mean banning technical names

At the right technical layer, names like **serialize**, **parseJson**, **save**, **decodeUtf8**, **mapToDto**, or **retryRequest** are accurate because their responsibility is precisely that operation. A repository having **saveOrder** makes sense; a domain policy having **saveOrder** when it is only supposed to compute cancellation eligibility is suspicious.

A helpful rule of thumb is: **a name should reveal why the component exists at the level of abstraction it owns**.

- Domain layer: names close to behavior and policy, such as **approveRefund**, **calculateLateFee**, **isEligibleForFreeDomesticShipping**.
- Application/orchestration layer: names close to use cases, such as **confirmOrder**, **issueRefund**, **registerCustomer**.
- Integration/infrastructure layer: names close to technical contracts, such as **loadPaymentById**, **publishOrderConfirmedEvent**, **serializeInvoiceToCsv**.
- Inside an algorithm: technical names such as **currentIndex**, **visitedNodes**, **bufferOffset** can be completely accurate.

The problem is not using "process" or "update" in every context; the problem arises when a name is so generic that readers cannot tell the **specific responsibility**, or when the name promises behavior different from what the code actually does.

## 2. Names are promises about behavior, not mere labels

Callers typically read **name + parameters + return type**, rarely opening every function body. Therefore, a name needs to set accurate expectations on four aspects:

1. **Purpose:** Which question or business task does the function address?
2. **Result:** What does the function return, or what state does it change?
3. **Side effects:** Does the function only read, or does it persist data, emit events, or call external services?
4. **Conditions:** Does the behavior occur unconditionally or only when a policy is satisfied?

| Name | Reasonable reader expectation | What to avoid |
| --- | --- | --- |
| **isPaymentRefundable(payment)** | Returns a boolean expressing a condition; does not mutate payment. | Automatically submitting a refund request or writing to the database. |
| **calculateRefundableAmount(payment)** | Computes and returns an amount under current rules. | Silently updating the refundable balance. |
| **assertCanCancelOrder(order)** | Completes normally if valid; raises an error if invalid. | Returning a boolean that callers assume they can ignore. |
| **reserveInventory(order)** | Performs inventory reservation, which may fail. | Only checking stock availability without reserving anything. |
| **publishOrderConfirmedEvent(order)** | Publishes an event per the defined contract. | Changing order status during the call without stating it in the contract. |
| **getOrderById(id)** | Retrieves order information. | Automatically confirming the order during the read. |

Conventions such as **is**, **has**, **can**, **should**, **calculate**, **ensure**, **reserve**, and **approve** are only useful if behavior honors expectations. **shouldRetryPayment** usually refers to *deciding whether to retry*, whereas **retryPayment** is the *action of performing a retry*. Prepending **is** to a function with side effects does not make it a safe query.

Precision also lives in nouns: **totalCents** differs from **totalDollars**; **paidAt** differs from **createdAt**; **eligibleForRefund** differs from **refundCompleted**. Names that appear similar may refer to different stages, units, or business conditions. Including units in names when the data type does not express them helps avoid currency and time bugs.

## 3. Running example: from processData to a free-shipping policy

Suppose there is the following business requirement:

> Orders shipped **within Vietnam** receive free shipping if the merchandise subtotal before shipping reaches **500,000 VND**, or if the customer has **GOLD** tier. Orders shipped outside Vietnam are not eligible for this policy.

In the example, money is represented as **integer VND** and the **500_000** threshold is the pre-shipping merchandise subtotal. Assume **subtotalVnd** is always validated by the order-creation component; the illustrative scope here is naming and separating responsibilities.

### 3.1. Code that works but hides intent

~~~typescript
type Order = {
  destinationCountryCode: string;
  subtotalVnd: number;
  customerTier: "STANDARD" | "GOLD";
  shippingFeeVnd: number;
};

function processData(o: Order): void {
  const a = o.destinationCountryCode === "VN";
  const b = o.subtotalVnd >= 500_000;
  const c = o.customerTier === "GOLD";

  if (a && (b || c)) {
    o.shippingFeeVnd = 0;
  }
}
~~~

**processData** gives the reader very little information. **a**, **b**, and **c** obscure both the policy and the relationship among conditions. A maintainer wanting to change the threshold has to deduce what the comparison means.

Renaming this function directly to **isEligibleForFreeDomesticShipping** would be **wrong**, because it does not return a boolean and it **mutates shippingFeeVnd**. Intention-revealing names must not lie about behavior just to sound "domain-oriented".

### 3.2. Naming the business conditions first

You can start by expressing each part of the condition:

~~~typescript
function isDomesticDelivery(order: Order): boolean {
  return order.destinationCountryCode === "VN";
}

function meetsFreeShippingThreshold(order: Order): boolean {
  return order.subtotalVnd >= 500_000;
}

function hasGoldShippingBenefit(order: Order): boolean {
  return order.customerTier === "GOLD";
}

function isEligibleForFreeDomesticShipping(order: Order): boolean {
  return isDomesticDelivery(order)
    && (
      meetsFreeShippingThreshold(order)
      || hasGoldShippingBenefit(order)
    );
}
~~~

Now the rule reads close to the business description: **domestic delivery** and (**meets free-shipping threshold** or **has GOLD shipping benefit**). The names **meetsFreeShippingThreshold** and **hasGoldShippingBenefit** are not eternal truths; they must stay aligned with product terminology and specifications.

To avoid "magic numbers", you can name the threshold where the policy is owned:

~~~typescript
const FREE_DOMESTIC_SHIPPING_THRESHOLD_VND = 500_000;
~~~

Using that constant in **meetsFreeShippingThreshold** clarifies the rule's source. Still, sharing the numeric value **500_000** across business rules does not automatically mean they must share one constant: two policies might share a threshold today while having separate effective dates and owners.

### 3.3. Separating the question "is eligible?" from the command "apply benefit"

If the rest of the system needs to know whether an order qualifies for free shipping **without mutating the order**, keep a pure query returning a boolean and assign the update to another function:

~~~typescript
function waiveShippingFee(order: Order): void {
  order.shippingFeeVnd = 0;
}

function applyDomesticShippingBenefit(order: Order): void {
  if (isEligibleForFreeDomesticShipping(order)) {
    waiveShippingFee(order);
  }
}
~~~

In this example, **waiveShippingFee** performs the mutation, **isEligibleForFreeDomesticShipping** answers the question, and **applyDomesticShippingBenefit** orchestrates them. The naming clearly reflects the difference between *decision* and *effect*.

This remains an example operating on an in-memory object. In a real system, waiving shipping fees might need to recalculate a quote, persist data, emit events, or stay consistent with carrier contracts. Then the name and ownership of each operation must reflect its real obligations; never silently add side effects into an **isEligible...** function.

### 3.4. What evidence proves the new names are right?

The code itself only proves the **current condition**, not that the condition is the right business rule. You must cross-check the specification, business examples, and boundary tests:

| Order | Shipping waived? | Meaning protected |
| --- | --- | --- |
| Delivered in Vietnam, STANDARD, 499,999 VND | No | Below threshold, no GOLD benefit. |
| Delivered in Vietnam, STANDARD, 500,000 VND | Yes | At boundary threshold, eligible. |
| Delivered in Vietnam, GOLD, 100,000 VND | Yes | GOLD receives benefit regardless of threshold. |
| Delivered outside Vietnam, GOLD, 900,000 VND | No | Policy applies only to domestic delivery. |

If actual business rules state "GOLD gets free shipping internationally too", then both the **FreeDomesticShipping** name and the current condition need review. Do not change a name to mask a mismatch between code and requirements.

## 4. Naming by component kind

### 4.1. Variables: reflecting role, condition, and unit

~~~typescript
// Hard to determine meaning and unit.
const n = 500_000;
const result = amount - discount;

// Expresses data intent.
const freeShippingThresholdVnd = 500_000;
const payableSubtotalVnd = subtotalVnd - discountVnd;
~~~

**result** is not always wrong: in a three-line function, its role may be obvious right away. Yet in longer functions or when multiple totals exist, specific nouns reduce cognitive load. **amount** should clarify whether it is *original*, *remaining*, *paid*, or *refunded* when those concepts coexist.

Boolean variables should answer a question:

~~~typescript
const isOrderCancelled = order.status === "CANCELLED";
const hasUnpaidBalance = order.outstandingBalanceVnd > 0;
const shouldNotifyCustomer = notificationPolicy.allowsEmail(order);
~~~

Avoid double-negative names like **isNotIneligible** or ambiguous flags like **ok**, **flag**, or **active** when the system has several notions of "active".

### 4.2. Functions: verbs for actions, questions for queries

The names **approveRefund** and **isRefundAllowed** have different contracts. The former expresses an **approval action**; the latter expresses a **condition evaluation**. If **approveRefund** only returns a boolean without approving anything, the name is misleading.

| Case | Candidate name | Note |
| --- | --- | --- |
| Returns refundable amount | **calculateRefundableAmount** | Should clarify currency unit or money type. |
| Checks cancellation condition without mutating data | **canCancelOrder** | Expects a boolean or a decision with reason. |
| Throws an error if invalid | **assertOrderCanBeCancelled** | Caller must know an exception may be raised. |
| Marks order as handed to carrier | **markOrderAsHandedToCarrier** | Do not use if only a dispatch request was sent without confirmation. |
| Starts a refund request with provider | **requestRefund** | Do not promise refund completion when only requesting. |
| Records provider confirmation of refund | **recordRefundCompleted** | Distinguishes completed state from requested state. |

Specific names distinguish *starting a task*, *accepting a request*, and *completing a task*. This is vital in asynchronous systems.

### 4.3. Classes/modules: reflecting stable responsibilities

Generic names such as **OrderManager**, **BusinessHelper**, or **CommonUtils** warrant review when they contain unrelated policies. A class responsible for shipping fee policy can be named **ShippingFeePolicy**; an orchestrator for order confirmation can be **OrderConfirmationService**; a persistence access component is **OrderRepository**.

However, renaming **OrderManager** to **OrderConfirmationService** does not give the class a single responsibility if it still handles login, report exports, and sending emails. A new name is only good when it matches actual responsibility scope.

### 4.4. APIs, events, and states: names are multi-party contracts

The names **OrderConfirmed**, **PaymentAuthorized**, **RefundRequested**, and **RefundCompleted** reflect **different events**. Collapsing them all into **OrderUpdated** or **PaymentChanged** forces consumers to guess purpose and timing.

When a public API uses a field named **isPaid**, you must determine whether it means *payment succeeded* or *a payment request has started*. Renaming a public contract requires checking compatibility, versioning, and transition plans; a simple IDE Rename will not update external clients outside the codebase.

## 5. A Long Method flow: good step names reveal structure

Consider an order confirmation method with multiple steps: validating conditions, reserving inventory, authorizing payment, recording status, and publishing an event. When all logic sits inside **doEverything**, readers struggle to distinguish *policy* from *orchestration*.

A step-separated version might look like this:

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  const order = await orderRepository.load(orderId);

  assertOrderCanBeConfirmed(order);
  await inventoryGateway.reserveItemsForOrder(order);
  await paymentGateway.authorizePaymentForOrder(order);

  await orderRepository.recordConfirmation(orderId);
  await eventPublisher.publishOrderConfirmed(orderId);
}
~~~

**This example illustrates intent, not production-ready transactional code.** In a real product, you need error handling between reserving inventory and authorizing payment, idempotency, recording consistency, and reliable event publishing. Renaming or extracting functions does not solve those constraints on its own.

The key point is that the names let readers follow the business flow without immediately opening every step. Yet if **assertOrderCanBeConfirmed** both checks and persists data, the name **assert** hides a side effect. If **publishOrderConfirmed** only writes an outbox event record, the name and contract must clarify the guarantee promised.

Naming by intent helps us *see* the design; it does not replace behavioral verification.

## 6. Which code smells can vague names hide?

| Signal | Names that often mask the issue | How to diagnose |
| --- | --- | --- |
| **Long Method** | **process**, **execute**, **handleData**, **step1** | Is the method one unified workflow or multiple policies changing for different reasons? Do extracted steps have clear business names? |
| **Large Class** | **Manager**, **Helper**, **Utils**, **Core** | Are there multiple groups of methods with separate reasons to change? Does a single-responsibility name honestly describe the whole class? |
| **Duplicate Code** | **calc1**, **calc2**, **commonMethod** | Are two snippets duplicating one rule or two independent policies coincidentally sharing a formula? |
| **Feature Envy** | **getInfo**, **readFields**, **updateObject** | Is the function formatting data for an adapter or enforcing invariants belonging to another object? |
| **Shotgun Surgery** | **updateFlag**, **syncStatus**, **applyRule** scattered everywhere | Does one business change force editing the same decision across multiple layers? Does any component actually own that rule? |

**Accurate naming can aid diagnosis**—for example, after renaming **check** to **isEligibleForCancellation** in three places, a team realizes the same policy is duplicated. Yet the new name **does not merge the policies automatically**. Conversely, if two identical conditions belong to separate contracts, **isEligibleForPartnerDiscount** and **isEligibleForLoyaltyDiscount** can indicate they should remain independently managed.

### 6.1. Only extract a function when its name expresses a real concept

A mechanical extraction:

~~~typescript
function step1(order: Order): boolean { /* ... */ return true; }
function step2(order: Order): void { /* ... */ }
~~~

Creating extra functions does not help anyone understand what "step1" decides. Try writing an intention-revealing name first. If you cannot name it because the snippet mixes unrelated responsibilities, that may signal **splitting by concept**. If you cannot name it because you do not understand the requirement, **investigate** rather than inventing a plausible-sounding label.

### 6.2. Rename does not replace Move Method or Extract Class

If **calculateLoyaltyPoints** sits inside a CSV exporter, renaming it does not solve the fact that the **loyalty points rule** lives in the presentation layer. Once confirmed that the logic belongs to the loyalty policy, you can move it to a domain component and have the CSV exporter simply consume the result.

Conversely, **renderLoyaltyPointsAsCsv** reading fields from a loyalty object to format output can be a legitimate responsibility of the CSV exporter. Do not move it into the domain model merely because it accesses several properties.

### 6.3. Shared names do not prove code should be shared

Two functions currently sharing the same expression:

~~~typescript
function isEligibleForLoyaltyDiscount(totalVnd: number): boolean {
  return totalVnd >= 1_000_000;
}

function isEligibleForPartnerDiscount(totalVnd: number): boolean {
  return totalVnd >= 1_000_000;
}
~~~

If loyalty discount and partner discount belong to two independent contracts, keeping two distinct business names may be right. Extracting a shared **isEligibleForDiscount** risks coupling two policies so they must change together.

If business documentation confirms they share **a single condition**, history shows they must update in sync, and omissions have caused bugs, then consolidating the policy has solid grounds. **Names express ownership and reasons to change**, not mere syntactic similarity.

## 7. Domain vocabulary: align before naming

A name clear to backend engineers may be ambiguous to product or operations teams. For example, "complete order" could mean **paid**, **handed to carrier**, or **delivered**, depending on product definition.

Build a minimal shared vocabulary for the domain area you are working in:

| Term | Definition to confirm | Easily confused names |
| --- | --- | --- |
| **OrderConfirmed** | Which acceptance criteria did the order pass, and when is it recorded? | "OrderCompleted" if completion actually means delivered. |
| **PaymentAuthorized** | Funds approved for authorization by the payment provider, not necessarily captured. | "PaymentPaid" if not yet captured or settled. |
| **RefundRequested** | Refund request submitted; final outcome not yet confirmed. | "RefundCompleted" when processing has only begun. |
| **AvailableStock** | Quantity sellable under reservation rules. | "Stock" if it includes inventory already reserved. |
| **FreeShippingEligibility** | Eligibility for free shipping, and for which region? | "ShippingStatus" if it is only a promotional condition, not delivery status. |

Before an official definition exists, avoid guessing a name and using it to drive large refactorings. Ask the requirement owner or read reliable specifications; use acceptance examples to test semantic boundaries. Terminology can differ across business contexts, so **the same word does not have to map to one system-wide type or class**.

### 7.1. Choosing the right level of specificity

- **calculateTotal** may be clear enough inside **Invoice**, yet ambiguous in a system handling carts, shipping fees, and refunds simultaneously.
- **invoice.calculatePayableTotal()** is usually clearer than **invoice.calculateTotalAmountAfterApplyingAllPossibleDiscountAndTaxes()** if those steps are invariants of Invoice.
- **order.status** is easy to read in an Order context; **order.orderStatusValueField** is long without adding meaning.
- **createdAt** is good if the object has one clear creation event; when distinction is needed, use **requestedAt**, **authorizedAt**, **capturedAt**, **completedAt**.

Names need to be **accurate enough to prevent wrong guesses** while **concise enough to read comfortably**. There is no mandatory word-count formula; context and trustworthiness of the name are the real measures.

## 8. Naming by behavioral contract and tests

One way to verify a name is to see whether tests read like business statements. For the free-shipping example:

~~~typescript
describe("free domestic shipping eligibility", () => {
  it("accepts a domestic standard order exactly at the threshold", () => {
    const order = makeOrder({
      destinationCountryCode: "VN",
      subtotalVnd: 500_000,
      customerTier: "STANDARD"
    });

    expect(isEligibleForFreeDomesticShipping(order)).toBe(true);
  });

  it("rejects international orders even for GOLD customers", () => {
    const order = makeOrder({
      destinationCountryCode: "SG",
      subtotalVnd: 900_000,
      customerTier: "GOLD"
    });

    expect(isEligibleForFreeDomesticShipping(order)).toBe(false);
  });
});
~~~

Here **makeOrder**, **describe**, **it**, and **expect** belong to a hypothetical test environment; this snippet illustrates test cases rather than representing a standalone runnable file. Beyond true/false outputs, add a test asserting **no state mutation** if the function name promises a pure query.

Tests verify the *promise* of a name, but they do not prove the business language itself is right. For example, if a test says "GOLD is free internationally" contrary to the specification, clarify the requirement; changing the name to match a wrong test does not fix the issue.

### 8.1. Checking with counterexamples

Naming something **isEligibleForRefund**? Probe these scenarios:

- Payment is within the time limit but already fully refunded: what does the function return?
- Payment is authorized but not yet captured: can it be refunded?
- Status is "refund requested" and provider has not finished: should it return "refunded"?
- Does the same result apply across all payment channels?

If a name only holds true for some cases yet sounds like it applies to all, or requires undocumented exceptions, clarify the scope or split the policy. Sometimes a longer name is necessary; sometimes the design needs a **RefundEligibilityDecision** type with a rejection reason instead of a plain boolean.

## 9. Safe renaming process in live code

### Step 1 — Verify current behavior

Read the body, return type, primary callers, and significant side effects. Determine whether the function answers a question, executes a command, or does both. Do not infer meaning solely from the old name.

### Step 2 — Identify business terms and scope

Cross-check requirement descriptions, acceptance examples, boundary rules, and counterexamples. Clarify what "confirmed", "completed", "eligible", or "processed" means at this stage.

### Step 3 — Choose a name reflecting the current contract

If behavior is valid, simply Rename accurately. If behavior mixes decision and side effects, consider **Extract Function** to create two functions with separate promises before naming. Do not accidentally change calculation logic, currency units, or I/O order when you only intend to fix a name.

### Step 4 — Check every usage site

Use IDE/compiler Rename Symbol where possible; also inspect callbacks, reflection, string identifiers, serialization, database schemas, event names, API routes, and public docs if the name can appear outside compiler-analyzed code. Renaming a private method is usually simpler than renaming a JSON field or event that already has consumers.

### Step 5 — Protect behavior with appropriate tests

Run unit tests for the rule and integration/contract tests covering the renamed surface. For an internal-only rename, regression tests usually suffice. For renaming a public contract, compatibility checks and a transition path are required.

### Step 6 — Evaluate impact on readability and boundaries

After the change, can a maintainer guess the goal without reading the whole function? Does the name reveal policy ownership and side effects? Do callers still need to understand unrelated details? If a name still requires a long explanatory comment, the problem may lie in responsibility partitioning rather than wording.

## 10. When is Rename enough, and when is deeper refactoring needed?

| Observation and evidence | Reasonable action | Avoid jumping to conclusions |
| --- | --- | --- |
| Pure function returning boolean, vague name **checkX**, all callers use result properly. | **Rename** to a specific domain query. | Do not create a new class just because the old name was poor. |
| Function **isValidOrder** both returns a boolean and persists state. | Determine desired behavior; consider splitting **canConfirmOrder** and **confirmOrder**. | Only renaming to hide the side effect. |
| Long method containing clear business steps currently calling helpers **step1/step2**. | **Rename** steps; **Extract Function** further if it genuinely aids reading/testing. | Line count alone does not prove multiple responsibilities. |
| **CommonHelper** contains fee calculation, loyalty points, and emails, each with its own reason to change. | Confirm boundaries; consider **Extract Class** and **Move Method** by responsibility. | Renaming to **BusinessHelper** does not improve architecture. |
| Same discount policy checked across multiple layers; drift bugs occurred. | Give the policy a consistent name and place decision ownership in one spot. | Renaming each copy does not remove Duplicate Code/Shotgun Surgery. |
| Two independent policies return boolean via similar expressions. | Keep names tied to each policy; share only pure mechanics if beneficial. | Merging policies just because code looks similar. |

A **code smell** only suggests where to look. Refactoring depth must follow **verified issues**, not the appeal of a name or its length.

## 11. Common naming mistakes and how to reason about them

### 11.1. Names that promise too much

**completeOrder** may lead readers to believe the order was delivered, when the function only sends a confirmation command. If the action is not guaranteed to succeed yet, consider a stage-accurate name like **requestOrderConfirmation**. Do not use the **Completed** suffix when merely creating an asynchronous request.

### 11.2. Names that describe mechanics without stating purpose

**setFlagTrue** does not explain why state changed. If it represents an account lock rule, a name like **lockAccountAfterFailedAttempts** conveys business conditions; use it only if the function actually owns that behavior and condition.

### 11.3. Business names hiding unexpected technical operations

**calculateShippingFee** that writes to the database or sends an email violates expectations of a calculation. Pure calculation and orchestration can be separated. A "nice" name cannot replace a design with clear side effects.

### 11.4. Overly broad names mixing multiple responsibilities

A class named **PaymentService** might simultaneously authorize, refund, generate reports, and format invoices. Check whether its methods truly change for the same reason before deciding to split. Do not split arbitrarily based on method count alone.

### 11.5. Long names that still lack semantics

**performAllRequiredDataChecksForOrder** is longer than **checkOrder**, yet still does not specify *which* conditions are checked. **assertOrderCanBeConfirmed** carries clearer content and expectations when matching actual behavior.

### 11.6. Same word with different meanings across contexts

**settlement** at a payment gateway and **settlement** in partner accounting may not be the same concept. Forcing one shared name across different models can create hard-to-maintain coupling. Keep vocabulary consistent **within each context** and translate explicitly at integration boundaries.

## 12. Self-check exercises

### Scenario A — Naming a condition

~~~typescript
function check(o: Order): boolean {
  return o.destinationCountryCode === "VN"
    && o.subtotalVnd >= 500_000;
}
~~~

**Question:** Should it immediately be renamed to **isEligibleForFreeDomesticShipping**?

**Analysis guide:** Not necessarily. This condition omits the GOLD benefit branch from the stated requirement. Naming it after the full policy would make the promise false. Verify whether this function is meant to represent only "meets domestic threshold" or is missing a rule; a name like **meetsDomesticFreeShippingThreshold** can be more accurate for the current condition.

### Scenario B — Query or command?

~~~typescript
function isOrderConfirmed(order: OrderRecord): boolean {
  order.confirmedAt = Date.now();
  return true;
}
~~~

**Question:** Is this name appropriate?

**Analysis guide:** No. The **is** prefix leads callers to expect a state check, yet the function mutates state. Clarify the requirement: if the goal is read-only, use existing data to return a boolean; if the goal is recording confirmation, give it an action name and protect mutation conditions with tests. Never simply fix the name while ignoring contract-breaking behavior.

### Scenario C — Two similar functions

Two functions **calculatePartnerDiscount** and **calculateMemberDiscount** currently both multiply the amount by 0.05. The team proposes renaming both to **calculateDiscount** and sharing one function.

**Analysis guide:** Check contracts, owners, effective dates, and change history. If they are two independent policies, keeping separate names accurately describes their reasons to change. Only share underlying arithmetic if beneficial and without merging rate-decision authority by mistake.

### Scenario D — Function in the wrong layer

A CSV exporter contains **calculateCustomerTier** based on total spending before writing CSV rows. The tier rule also appears in the API.

**Analysis guide:** **calculateCustomerTier** is clearer than **processUser**, yet computing tiers inside a CSV exporter may be a misplaced responsibility. If it is indeed a shared business rule, move the decision to the component owning membership tiers so both the API and CSV use the result; test tier thresholds and export contracts.

### Scenario E — Are technical names always bad?

An adapter converting **Order** to JSON uses **serializeOrder**, and a repository uses **saveOrder**. A reviewer asks to change them to more business-sounding names.

**Analysis guide:** Unnecessary if the current names accurately express the technical responsibilities of the adapter and repository. Intention-revealing naming means choosing words **appropriate to the responsibility at that boundary**, not banning technical verbs.

## 13. Quick review template for code reviews

When proposing a rename or refactor for a vague name, you can write briefly:

> **Current name:** processData.  
> **Observed behavior:** checks domestic free-shipping conditions and sets shipping fee to 0.  
> **Confirmed intent:** applies domestic benefit for orders meeting the threshold or GOLD customers.  
> **Issue:** name does not express purpose; function mixes decision with mutation.  
> **Intervention:** separate isEligibleForFreeDomesticShipping (query) and applyDomesticShippingBenefit (command); preserve existing business rule.  
> **Evidence:** business requirements, boundary tests, and international order tests.  
> **Done criteria:** callers understand contract, tests preserve behavior, no hidden side effects introduced.

This template can also conclude with **Rename only** or **keep existing technical name** if inspection shows it accurately reflects responsibility.

## Conclusion

Good names make code state clearly **why a behavior exists**, **what it decides**, **what changes it produces**, and **who is responsible**. To name by business intent, understand contracts and edge cases first; separate queries from commands, use consistent domain vocabulary, verify with tests, and only refactor deeper when evidence shows responsibility boundaries are genuinely wrong. Rename makes code easier to read; Extract Function, Move Method, or Extract Class only add value when they resolve a confirmed maintenance cause.
