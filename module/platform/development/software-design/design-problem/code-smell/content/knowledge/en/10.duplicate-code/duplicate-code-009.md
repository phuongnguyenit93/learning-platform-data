# Identifying Wrong Abstractions Formed by Premature DRY

Two code snippets share four identical lines calculating a 10% discount. Spotting the similarity, a developer extracts them into a shared **applyDiscount** function and replaces both copies with two calls. Initially line counts drop, yet a few months later the member policy changes while the weekend campaign stays the same. The shared function gains a **mode** flag, optional parameters, and separate conditional branches for each case. Every time one policy changes, the team must read and test the other policy too.

This is a classic example of a **wrong abstraction formed by applying DRY prematurely**. The issue is not that the DRY principle is flawed; the issue is **equating two syntactically similar snippets with a single shared piece of business knowledge**. Having the same formula today does not mean sharing the same reason to change tomorrow.

This lesson belongs to the **Duplicate Code** chapter in the Code Smell course. The goal is to spot when a shared function creates unnecessary coupling, verify it with context, tests, and change history, and then choose to **keep two implementations, extract a genuinely shared rule, or unwind a wrong abstraction** in a controlled way. This approach connects to smells like Long Method, Large Class, Feature Envy, and Shotgun Surgery: cutting duplicated lines adds no value if responsibilities and edit costs become harder to manage.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **syntactic duplication**, **knowledge duplication**, and **two business rules that coincidentally match today**.
2. Explain why DRY aims to avoid multiple sources of truth for **the same decision**, rather than forcing every matching snippet into one function.
3. Recognize signs of a wrong abstraction: mode flags, meaningless optional parameters, caller-identity checks, cross-domain ripples, and generic names hiding intent.
4. Analyze a concrete scenario before and after abstraction, identifying **reasons to change** and **policy owners**.
5. Compare **Extract Function**, **Inline Function**, **Move Method**, splitting policies, and keeping intentional duplication.
6. Preserve behavior with tests and use real evidence to decide whether sharing actually lowers maintenance cost.

## 2. What should DRY actually avoid?

**DRY — Don't Repeat Yourself** means avoiding **multiple independent representations of the same knowledge/rule** that must all be updated together whenever it changes. When two places are copies of one rule, editing one and missing the other causes bugs. That is a real problem worth solving.

Yet at least three kinds of "duplication" must be distinguished:

| Phenomenon | Example | Question to ask |
| --- | --- | --- |
| **Syntactic duplication** | Two functions both multiply by **10 / 100** | Do they genuinely express the same policy? |
| **Business-knowledge duplication** | Checkout and reports both define the free-shipping threshold independently | Who owns that threshold? When it changes, must all places update together? |
| **Technical structural duplication** | Two adapters both parse JSON and translate external errors | Do parsing and error-handling contracts match, or only their surface syntax? |

**A single source of truth** does not mean putting every decision into one file. Each policy should live in its proper owner. If **two independent policies** both happen to use 10%, there can still be **two distinct sources of truth**, each accurate for its own policy.

### 2.1. The "two independent changes" test

Try posing two hypothetical requirements:

- **Requirement A:** Business ops raises the Gold member discount from 10% to 12%.
- **Requirement B:** Marketing adjusts the weekend campaign: applies only from a 3,000-cent subtotal and rounds down.

If A and B have separate owners, schedules, applicability conditions, and change cadences, sharing a 10% formula earlier **does not prove they must share one policy**. Conversely, if both screens compute **the exact same delivery fee from one official price schedule**, keeping two independent copies of the formula is Duplicate Code worth addressing.

### 2.2. Do not confuse similarity with identity

Two calls to **formatMoney(amount)** may serve two different contracts: a user-facing screen and a reconciliation file requiring a rigid fixed format. Merging them solely because both currently use a dot and two decimal places can break one side when the other side's requirements change.

**Key point:** Consolidate shared knowledge; when only syntax matches, **verify semantics first**.

## 3. What is a wrong abstraction and how does it emerge?

An **abstraction** introduces a name and contract to hide meaningful shared details. A **wrong abstraction** draws a boundary around parts that do not share one responsibility or change for different reasons. It creates the illusion of reuse while forcing unrelated consumers to depend on the same block of logic.

### 3.1. Easily observable symptoms

1. **Too many mode flags:** **isLoyalty**, **isCampaign**, **roundDown**, **skipIfCoupon**… forcing callers to know valid combinations.
2. **Optional parameters used by only one branch:** caller A passes **undefined** for data meant for caller B.
3. **Caller-identity branching:** if **source === "invoice"** do one thing, if **source === "checkout"** do another.
4. **Generic names hiding multiple contracts:** **processData**, **applyRules**, **CommonDiscountEngine**, **UniversalValidator**.
5. **An isolated change breaks another domain's tests:** updating member discounts requires updating weekend campaign expectations.
6. **Convoluted exception explanations:** "policy A works like B, except for condition X, while B differs at Y, and Z must ignore flag K."
7. **Circular dependencies or bloated shared modules:** multiple domains import a **shared** package packed with domain-specific knowledge of every other domain.
8. **Callers must supply domain facts:** to compute a discount, callers pass rates, thresholds, and rounding modes instead of calling the owning policy.

One or two symptoms alone do not prove failure. A genuinely general-purpose library can legitimately accept many options. What to verify is whether **those options belong to a stable, clearly owned contract or merely patch over diverging policies**.

### 3.2. Diagram of how dependencies go wrong

~~~mermaid
flowchart TD
    Loyalty["Member discount"] --> Shared["CommonDiscountEngine: many flags"]
    Campaign["Weekend campaign"] --> Shared
    Shared --> LRules["Loyalty-specific branch"]
    Shared --> CRules["Campaign-specific branch"]
    Shared --> MFlags["Modes and optional parameters"]
~~~

At first glance, all rules live in one place. Yet two independent flows now depend on one function carrying knowledge of **both**. Every policy edit requires verifying a larger shared branch set. From a maintainability perspective, this often signals **low cohesion** and **unnecessary coupling**.

## 4. Running scenario: two policies that both discount 10%

Consider a commerce app with two independent programs:

- **Loyalty Gold:** 10% off the item subtotal for Gold customers, decided by the loyalty program team.
- **Weekend Campaign:** 10% off the item subtotal when the weekend campaign is active, decided by the marketing team.

In this example, money is **integer cents**, excluding tax and shipping; inputs are validated before calling. We examine **two independent calculations**, without deciding yet whether both programs stack on the same order. Stacking rules must be defined separately, never inferred from the discount formulas themselves.

### 4.1. Initial state: two similar functions

~~~ts
type CustomerTier = "regular" | "gold";

function calculateLoyaltyDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  return tier === "gold"
    ? Math.round(subtotalCents * 10 / 100)
    : 0;
}

function calculateWeekendDiscountCents(
  subtotalCents: number,
  campaignActive: boolean
): number {
  return campaignActive
    ? Math.round(subtotalCents * 10 / 100)
    : 0;
}
~~~

Both functions end with nearly identical expressions. A line-based duplicate detector might suggest merging them. Yet **applicability conditions** and **reasons to change** already differ: the first belongs to membership policy, the second to a campaign. Matching rates **today** are not evidence of a shared rule.

**Point to verify:** Does the business genuinely have a **unified "all promos are 10% with identical rounding" policy**, or are these two independent decisions that coincidentally share a number?

### 4.2. Why two copies are not automatically design debt

Keeping two functions carries some cost: repeated code, repeated percentage tests, and two places to edit if a shared technical rule changes. Yet it brings a major benefit: each policy is **named after its intent**, tested independently, and changeable without dragging the other along.

An "intentional copy" does not mean ignoring code quality. Both functions still need tests and clear contracts. If the team finds both share a **formally mandated monetary rounding rule**, you might extract **the genuinely shared currency operation**, without merging discount eligibility conditions.

## 5. How applying DRY prematurely creates a wrong abstraction

Suppose the team rushes to merge the calculations into one function and packs every policy's inputs into an object:

~~~ts
type DiscountKind = "loyalty" | "weekend";

type DiscountOptions = {
  kind: DiscountKind;
  subtotalCents: number;
  tier?: CustomerTier;
  campaignActive?: boolean;
  percent: number;
  minSubtotalCents?: number;
  roundDown?: boolean;
};

function calculateSharedDiscountCents(
  options: DiscountOptions
): number {
  if (options.kind === "loyalty" && options.tier !== "gold") {
    return 0;
  }

  if (
    options.kind === "weekend" &&
    options.campaignActive !== true
  ) {
    return 0;
  }

  if (
    options.minSubtotalCents !== undefined &&
    options.subtotalCents < options.minSubtotalCents
  ) {
    return 0;
  }

  const amount = options.subtotalCents * options.percent / 100;
  return options.roundDown
    ? Math.floor(amount)
    : Math.round(amount);
}

const goldDiscount = calculateSharedDiscountCents({
  kind: "loyalty",
  subtotalCents: 3_055,
  tier: "gold",
  percent: 10
});

const weekendDiscount = calculateSharedDiscountCents({
  kind: "weekend",
  subtotalCents: 3_055,
  campaignActive: true,
  percent: 10
});
~~~

This version initially produces the same results as the two earlier functions, yet introduces clear design weaknesses:

| Symptom | Specific problem |
| --- | --- |
| **kind** selects branch | Shared function knows about two distinct domains; adding a third program forces editing it |
| **tier?**, **campaignActive?** | Invalid combinations like **kind=weekend** without **campaignActive** remain type-legal |
| **percent** passed by callers | Call sites can pass wrong rates; the policy lacks a clear owner |
| **minSubtotalCents?** and **roundDown?** | Parameters exist to patch over business differences, not because they form one unified contract |
| Multiple mode conditionals | Editing one domain forces reading, testing, and reviewing another domain's branch |
| Overly generic function name | **calculateSharedDiscountCents** does not say which discount policy applies |

This is an **intentionally flawed abstraction**, not a recommended implementation. Notice that any caller passing **percent: 50** gets a 50% discount even if Gold policy only permits 10%. Pushing policy identity and rates outward weakens governance of business decisions.

### 5.1. An options object is not always wrong

A general-purpose API with a stable contract—such as **roundDecimal(value, mode)** with well-defined modes and thorough tests—can validly take option parameters. The problem here is that **flags represent rules owned by different stakeholders**, while the shared helper lacks one cohesive responsibility.

A helpful litmus test: can an API user describe the shared function with **one coherent rule**, or only as "it does A or B or C depending on flags"?

### 5.2. Divergence rarely shows up immediately

Early on, both calls return the right answers, so tests stay green. A wrong abstraction seldom causes immediate bugs; it creates **change risk**. That is why you must evaluate it against independent change scenarios, not just current output equality.

## 6. When business rules diverge, the abstraction bloats

Later, the two teams submit new requirements:

1. **Loyalty Gold:** increase rate to **12%**, still rounded to nearest cent.
2. **Weekend Campaign:** keep **10%**, but apply only for subtotals of **3,000 cents or more**, and **round down**.

These are **two separate functional changes**, not refactoring. Living inside one shared function, **percent**, **minSubtotalCents**, and **roundDown** seem to handle each request while causing parameters to interact across many combinations.

If a future rule adds "Gold applies only without coupons," the shared function might gain **hasCoupon** and **allowStacking**, or yet another mode. A small domain A change expands domain B's API. This is **change coupling**.

### 6.1. Combinations grow without business meaning

Suppose the function has three independent booleans—**roundDown**, **hasCoupon**, **campaignActive**: technically there are \(2^3 = 8\) combinations of those three flags, not counting **kind**, rate, and threshold. Not all eight make sense for any policy. Invalid combinations become states that the API forces readers and testers to consider.

**The number eight here simply illustrates combinatorial space**, not a claim every project writes eight separate test branches. A better design prevents meaningless or invalid states right in the contract.

### 6.2. Signals in maintenance history

When opening a PR to adjust the loyalty policy, reviewers must ask: "Does this change affect the weekend campaign?" If yes, the risk stems from coupling introduced by the abstraction; if no, why do both share a function holding each other's rules? Verify this with real diffs and tests, not guesswork.

## 7. Redesigning around meaning: split policies, share only what is truly shared

Given two independent reasons to change, we can restore two policy functions. In this **post-requirement-approval version**, each function has its own contract and formula:

~~~ts
type CustomerTier = "regular" | "gold";

function assertSubtotalCents(subtotalCents: number): void {
  if (
    !Number.isSafeInteger(subtotalCents) ||
    subtotalCents < 0 ||
    subtotalCents > 1_000_000_000
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function calculateLoyaltyDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  assertSubtotalCents(subtotalCents);
  if (tier !== "gold") return 0;
  return Math.round(subtotalCents * 12 / 100);
}

function calculateWeekendDiscountCents(
  subtotalCents: number,
  campaignActive: boolean
): number {
  assertSubtotalCents(subtotalCents);
  if (!campaignActive || subtotalCents < 3_000) return 0;
  return Math.floor(subtotalCents * 10 / 100);
}
~~~

This snippet represents **a new stage** after the 10% functions in Section 4, not concurrent edits in the same file. The **0 to 1,000,000,000 cents** subtotal cap is an illustrative technical guard keeping arithmetic within safe integer bounds here. Production apps should base constraints on real contracts and currencies rather than copying this cap blindly.

Key points:

- Gold and Weekend policies have **their own names and owners**, without callers passing **kind**, **percent**, or **roundDown**.
- Both can share **assertSubtotalCents** if they share **the exact same input-amount contract**—an example of sharing **truly common technical knowledge** without mixing promotion rules.
- If one policy later accepts different currencies or conditions, revisit input validation too; never force domains onto one validator if requirements diverge.
- Function names state the decision clearly. A maintainer updating the weekend threshold can jump straight to the right place without wading through loyalty branches.

### 7.1. Keep coordination at the right level

The two functions above calculate **two separate hypothetical discounts**. When an order qualifies for both Gold and Weekend, the app needs a **discount combination policy** defining whether they stack, take the maximum, apply in a set order, or cap total discount. Combination rules must never emerge implicitly inside a helper summing both discounts.

For instance, if business specifies "take only the larger discount," the component owning combination calls both functions and takes the max. Yet that is a **third decision with its own name and tests**; it does not prove the two underlying policies belong in one function.

### 7.2. Dependency diagram after splitting

~~~mermaid
flowchart TD
    L["LoyaltyPolicy"] --> LV["assertSubtotalCents: input contract"]
    C["WeekendCampaignPolicy"] --> LV
    L --> LR["Gold 12% rule"]
    C --> CR["Weekend 10%, threshold & rounding"]
    O["Discount combination policy (if any)"] --> L
    O --> C
~~~

Shared dependencies remain only where **genuinely verified as shared**. Decisions with separate reasons to change no longer pass through a combined conditional block.

## 8. When IS abstraction genuinely warranted?

Do not take this lesson as "always keep two copies." Duplicating **the same knowledge** remains costly.

### 8.1. Example of duplication worth consolidating

Suppose both checkout and the order summary page independently define one policy: "Free shipping when pre-discount subtotal is at least 10,000 cents." If one updates to 12,000 while the other stays at 10,000, users see two different amounts for the exact same rule. That is a strong candidate to centralize:

~~~ts
function calculateShippingFeeCents(subtotalCents: number): number {
  if (!Number.isSafeInteger(subtotalCents) || subtotalCents < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
  return subtotalCents >= 10_000 ? 0 : 500;
}
~~~

Consumers of **the same shipping policy** should call one owning source (or read the recorded figure, per contract). Still, if one consumer needs an **estimated** fee while another needs the **fee recorded when the order was placed**, they need different data and lifecycles; do not blindly recalculate with the same function at every point in time.

### 8.2. Same contract, not just same algorithm

A shared abstraction is usually justified when:

1. Both places express **one rule** changed by one owner.
2. They share **invariants and input/output contracts**, needing no domain-specific flags.
3. When the rule changes, **every call site needs the exact same update**.
4. The abstraction's name and contract can be explained **without naming its consumers**.
5. The shared part can be tested independently without pulling in unrelated domain dependencies.

For example, **normalizeIsoCountryCode** can be shared broadly if all callers follow one country-code standard. Yet a rule validating a **billing address** is not automatically the same rule validating a **shipping address**, even if both currently match the same regex.

### 8.3. Intentional duplication is a valid design choice

Accepting two similar snippets is reasonable while change patterns are not yet clear. Document **why they are independent**, name them for their domain, and back them with tests. This is not neglecting design—it is **deferring an abstraction until evidence suffices**.

The **"AHA" (Avoid Hasty Abstractions)** heuristic is helpful here: do not rush to merge upon seeing duplication; observe usage examples and change directions first. It is a contextual reminder, **not a rule requiring a fixed number of copies before extracting**.

## 9. Choosing between duplication and abstraction with a decision framework

Examine a concrete change and ask:

| Question | Favors keeping separate | Favors sharing |
| --- | --- | --- |
| Who decides changes? | Two independent teams/stakeholders | Same policy or same owner |
| Expected effect when A changes | B must stay unchanged | B must update together |
| Input/output contract | Different conditions, errors, rounding, valid ranges | One clear contract fits all callers |
| Is a shared name meaningful? | Only fits **processCommon** or needs modes | Has a genuine domain or algorithmic name |
| Change history | A/B change for separate reasons with exception branches | Edited together for one requirement, past drift bugs |
| Testing cost | Sharing forces combinatorial flag testing | Sharing eliminates duplicate tests of the same contract |
| Module dependencies | Two domains dragged into a shared package holding each other's rules | One policy-owning module used by consumers |

Not every cell must point the same way to decide. For instance, two adapters may share a standard JSON parsing library even though each owns its own schema. Avoid letting **the shared part dictate each adapter's own business rules**.

### 9.1. A conceptual cost model, not a rigid formula

Think of maintenance cost as:

\[
\text{Maintenance cost} \approx
\text{comprehension cost}
+ \text{edit cost}
+ \text{testing cost}
+ \text{regression bug cost}.
\]

With duplication of **one rule**, costs rise from keeping copies synchronized. With a **wrong abstraction**, costs rise from understanding convoluted branches, coordinating multiple owners, and testing unrelated consumers. This framing prompts better questions; **design quality can never be deduced solely from line or function counts**.

## 10. Testing to separate refactoring from policy changes

### 10.1. Policy-specific tests

For the post-change version in Section 7, simple tests verify the two distinct requirements:

~~~ts
import assert from "node:assert/strict";

assert.equal(calculateLoyaltyDiscountCents(3_055, "gold"), 367);
assert.equal(calculateLoyaltyDiscountCents(3_055, "regular"), 0);
assert.equal(calculateLoyaltyDiscountCents(2_500, "gold"), 300);

assert.equal(calculateWeekendDiscountCents(2_999, true), 0);
assert.equal(calculateWeekendDiscountCents(3_055, true), 305);
assert.equal(calculateWeekendDiscountCents(3_055, false), 0);

assert.throws(
  () => calculateLoyaltyDiscountCents(-1, "gold"),
  /INVALID_SUBTOTAL/
);
~~~

At subtotal **3,055 cents**, Gold deducts **367 cents** (12% rounded to nearest), while Weekend deducts **305 cents** (10% rounded down). These are two independent expectations tested separately. At **2,999 cents**, Weekend does not apply even when the campaign is active.

These tests illustrate just a few cases; production systems must cover edge conditions, currency contracts, value caps, and stacking rules. Tests for one policy **should never need to know internal modes/flags of another policy**.

### 10.2. Testing an un-abstraction without changing behavior

Suppose you want to **unwind a bloated shared function** back into two policies. That can be pure refactoring as long as every caller's current outputs remain unchanged:

1. Write **characterization tests** for every caller using the shared function.
2. List parameter combinations actually passed by callers, including errors and edge cases.
3. Create separate policy functions **preserving current behavior**, migrate callers one by one, and run tests.
4. Delete the shared function only once zero callers remain and compatibility is verified.
5. Apply changes like Gold 10% → 12% or weekend thresholds as **separate business changes** with new expectation tests.

Never use structural cleanup as an excuse to "fix" rounding, thresholds, or discount order without confirmed requirements.

### 10.3. Tests at integration boundaries

When other modules call the shared function, passing unit tests alone may not suffice. Check:

- Do consumers still invoke the right policy under its new name and signature?
- Did JSON payloads, APIs, schemas, event names, or public package versions change?
- Are callers still passing legacy **percent**, **mode**, or enums from config?
- Do persistence or caching layers rely on values shaped by the old abstraction?
- Could rollbacks or retries re-invoke the policy and yield different results?

If refactoring alters a public API, plan a compatibility strategy; **never treat renames or signature changes as purely internal without checking consumers**.

## 11. Unwinding a wrong abstraction safely

When evidence shows an abstraction entangles independent policies, follow a controlled sequence:

### Step 1. Identify consumers and responsibilities

List current callers, who owns each caller's business flow, passed arguments, and rules actually needed. Never infer "intent" from mode names alone; check specs, tests, and execution paths.

### Step 2. Restore separate contracts per decision

Replace a multi-parameter **calculateSharedDiscountCents** with clearly named APIs such as **calculateLoyaltyDiscountCents** and **calculateWeekendDiscountCents**. Each API should take **only its relevant data**, without requiring options belonging to other domains.

### Step 3. Keep current behavior via a transitional adapter if needed

If many callers cannot migrate simultaneously, leave a temporary adapter forwarding old modes to the new policies. Treat this adapter as a **time-bounded compatibility layer**, never a place to keep adding business rules. Track migration until consumers are off it.

### Step 4. Migrate callers one by one and run tests

Move one flow at a time, verifying outputs and errors. Where callers pass invalid or missing parameters, confirm legacy behavior before replacing it with new exceptions. Never alter contracts silently inside a PR labeled "refactor."

### Step 5. Remove shared parts no longer genuinely shared

Once callers have migrated and no public dependencies remain, **Inline Function** or remove the old catch-all function to eliminate extra indirection. Keep genuinely shared pieces such as cent-value validation if policy contracts truly match.

### Step 6. Re-inspect dependency directions and edit history

Check whether updating Gold policy still requires reading, touching, or running weekend-specific branches. If a single change still ripples across unrelated modules, investigate **decision ownership**, not merely helper counts.

### 11.1. You don't always have to split completely

Sometimes an abstraction went wrong because it missed a **real concept**, not because everything had to be isolated. For example, discount types might genuinely conform to a stable **DiscountRule** managed by one unified engine. Then polymorphism, strategy, or policy data can work cleanly, provided that:

- Each rule is describable by a clear contract.
- Invalid states are prevented.
- Adding a policy does not force sweeping edits across unrelated policies.
- The engine does not need deep knowledge of each domain's internals.

Avoid turning one flag-heavy function into **a dozen single-method classes** solely to look object-oriented. Weigh class count, dependencies, and navigation overhead too.

## 12. Verifying with change history, metrics, and maintainer feedback

Clone counts or duplication percentages help prioritize inspection, yet cannot settle decisions alone. Combine signals:

| Signal / measurement | What can it indicate? | Limitations to note |
| --- | --- | --- |
| Number of similar code blocks | Areas worth checking for duplication | Syntactic match does not guarantee shared meaning |
| Co-edited in PRs/commits | Multiple places may serve one requirement | One PR may bundle unrelated changes |
| Flags and optional parameters count | Does a shared API carry modes and invalid states? | A truly generic library may legitimately need config |
| Source/mode branch count | Does the shared function know too much about callers? | A clearly scoped dispatcher can be valid |
| Tests touched per policy edit | Is there unnecessary cross-domain change? | End-to-end integration tests may legitimately need updates |
| Bugs from rule drift | Did knowledge duplication cause missed-edit bugs? | Bugs can also stem from misunderstood requirements |
| Reading and review effort | Can maintainers quickly locate policy ownership? | Depends on codebase familiarity and tooling |

### 12.1. Illustrative evaluation scenario

Pick a requirement such as "Change Gold from 10% to 12%, leave weekend unchanged," then observe:

- How many places must you open to find where the formula is defined?
- Which files must change for **that single reason**?
- Are you forced to alter mode parameters or touch weekend branches?
- Which test proves weekend stayed unchanged? Which proves Gold updated?
- Afterward, did bugs arise from coupling or missing checks?

For instance, a team might observe it took 90 minutes to untangle shared branches before splitting and 35 minutes afterward. That is purely an **illustrative scenario**, not empirical study data. Observe a representative batch of changes before concluding splitting policies always saves time.

## 13. Connections to other code smells

| Code smell | What a wrong abstraction can create or hide | Verification question |
| --- | --- | --- |
| **Duplicate Code** | Eliminating every copy can accidentally merge two independent rules | Do copies share one knowledge source and need synchronized updates? |
| **Long Method** | Shared function accumulates mode branches, conditions, and exceptions | Does it hold multiple policies worth splitting? |
| **Large Class** | **CommonService** or **DiscountManager** accumulates unrelated responsibilities | Do methods/fields share the same reason to change? |
| **Feature Envy** | Shared helper inspects deep data from multiple domains to branch | Should behavior live on the policy or data-owning object? |
| **Shotgun Surgery** | Editing an abstraction forces updating many callers/configs; or real duplication scatters edits | Is decision ownership scattered, or is unneeded coupling amplifying edits? |

These relationships are **hypotheses**, not automatic causal chains. A function with multiple branches might still be a cohesive **state machine**. Separate branches belonging to one business lifecycle from branches forced together across unrelated domains.

### 13.1. Better naming cannot rescue a wrong abstraction

Renaming **CommonDiscountEngine** to **FlexibleDiscountPolicyProcessor** does not erase coupling between loyalty and weekend campaigns. The problem lies in **who decides conditions, rates, and rounding**, not how many words appear in the name.

### 13.2. Avoid shifting design debt elsewhere

If after splitting policies every caller still computes **percent**, chooses thresholds, and handles rounding itself, you merely pushed duplication out to callers. A boundary works well when **the decision maker** sits in its responsible module and consumers receive results via a clear contract.

## 14. Common misconceptions

**"Two identical snippets violate DRY."** Not necessarily. If they express two independent pieces of knowledge, that is merely syntactic overlap. DRY matters when the same knowledge must stay synchronized across multiple places.

**"Wait for three copies before extracting."** There is no universal number. Two copies of a critical rule may warrant immediate consolidation; five similar-looking snippets from five independent policies may belong apart.

**"Having a shared helper always lowers maintenance."** Not always. A helper stuffed with modes increases coupling and combinatorial testing; contractless wrappers merely add indirection.

**"If there are many flags, just use the Strategy Pattern."** Strategy fits a genuinely shared family of algorithms. If policies share no responsibility, swapping `if` statements for classes leaves conceptual coupling intact.

**"Keeping two copies means neglecting code quality."** Keeping intentional duplication backed by tests and a clear rationale is a deliberate design choice. What hurts quality is ambiguous ownership, buggy rules, and hard-to-change code.

**"All technical utilities should be copied instead of shared."** Incorrect. Utilities with genuinely shared contracts—like safe-integer validation, standard format parsers, or data encoding—can be worth sharing. The difference is that **they do not dictate domain-specific business policies**.

## 15. Analysis exercises and solution hints

### Exercise 1. Should two identical copies be merged?

A system has two functions:

~~~ts
function calculateMemberGiftCents(totalCents: number): number {
  return Math.floor(totalCents * 5 / 100);
}

function calculatePartnerCommissionCents(totalCents: number): number {
  return Math.floor(totalCents * 5 / 100);
}
~~~

**Question:** Should you create a shared **calculateFivePercent(total)**?

**Hint:** Insufficient evidence. Member gifts and partner commissions have different **decision owners** and **reasons to change**. Both happening to be 5% does not make them one policy. Keep two functions with separate tests. If a formal shared technical rule governs monetary allocation and rounding for both, evaluate whether the **verified shared part** is worth extracting.

### Exercise 2. When should code be shared?

Checkout and the admin panel both check a **10,000-cent** free-shipping threshold independently. A requirement raises the threshold to **12,000 cents**; checkout updates, while the admin panel is missed.

**Hint:** This is evidence of **the same knowledge defined in multiple places**, assuming both express **one current shipping policy**. Centralize the decision source or read recorded results per contract. Distinguish current fees from historical fees on past orders to avoid corrupting old records.

### Exercise 3. Spotting signs of a wrong abstraction

~~~ts
function formatDocument(
  data: unknown,
  isInvoice: boolean,
  includeTax: boolean,
  hasDeliveryAddress: boolean,
  useLegacyTemplate: boolean
): string {
  // Multiple branches based on document type and options.
  return "";
}
~~~

**Question:** Do these flags prove the function must be split?

**Hint:** Not yet. Investigate whether this is a **formatter under a shared contract** with valid configuration options, or whether it merges **invoices and delivery slips** that have independent requirements and change cadences. Check tests, callers, each flag's semantics, invalid states, and PR history. If the two document types have independent responsibilities, split formatters by type; if they share a pipeline with valid config variants, use a clearer option model that prevents invalid combinations.

### Exercise 4. Unwinding an abstraction without changing behavior

A shared function has three callers: two round to nearest and one always rounds down. The team wants to split policies per caller.

**Hint:** Write characterization tests for current outputs at all three consumers; classify which parameters each actually uses; introduce separate APIs returning identical current outputs; migrate callers incrementally while preserving compatibility if external consumers exist; run tests after every step. Do not alter rates or rounding modes in the same refactoring PR.

### Exercise 5. Writing tests that guard independence

New requirement: Gold rises from 10% to 12%; weekend stays 10%, applies only from 3,000 cents, and rounds down. At subtotal **3,055 cents**, what are the discount amounts?

**Hint:** Gold discounts **367 cents** (12% rounded to nearest); weekend discounts **305 cents** (10% rounded down). Test **both policies separately**, including below-threshold and ineligible cases. A bug in the Gold policy should never break weekend policy expectations.

### Exercise 6. When a shared module grows too large

A team maintains a **shared-business-utils** package holding commission math, refund logic, shipping-label formatting, and voucher-expiration checks. Each new feature adds another **source** parameter or helper.

**Hint:** Identify who owns each decision; assess cohesion and co-changing files. Move rules back to their respective domain modules, keeping only genuinely shared technical algorithms. Even in a small system that does not need many packages, enforce boundaries so a **refund** change does not force unnecessary edits to **shipping** or **vouchers**.

## 16. Summary

**DRY is not a contest to delete as many matching lines as possible.** Duplication worth fixing occurs when **the same business knowledge or rule** is maintained in multiple places and risks drifting apart. Two snippets that share syntax yet have **independent reasons to change** may belong apart.

Wrong abstractions from premature DRY reveal themselves through **modes, flags, caller-specific optional parameters, exception branches, cross-domain test failures, and unclear ownership**. Verify using real requirements, change history, dependency flows, and tests; then choose intentional duplication, **Extract Function** for genuinely shared logic, **Inline Function** to remove bad indirection, or split policies along true responsibility boundaries. Success is not fewer lines, but **a change touching only the exact decision it needs to change, with clear and safely tested behavior**.
