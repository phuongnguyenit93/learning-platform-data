# Reverting or Adjusting Course When Evidence Refutes the Hypothesis

A team refactors the shipping fee module under the hypothesis: "Consolidating all shipping rules into one `ShippingPolicy` will reduce edit sites and make adding delivery zones faster." After implementation, policy unit tests are all green, yet the next two real feature changes still require editing multiple adapters, adding mappings at each caller, and maintaining complex fixtures. Reviews also reveal the new policy owns both carrier selection and invoice fee formatting, even though those decisions have different owners.

The team could keep adding abstractions to force the new design to work, yet current evidence does not support the initial hypothesis. What is needed is to stop expanding, identify which part of the hypothesis is wrong, and choose a verifiable course: fix an implementation bug, narrow policy scope, move a subset of responsibilities back to the right owner, disable the rollout, or revert the refactor.

The lesson **"Reverting or Adjusting Course When Evidence Refutes the Hypothesis"** belongs to the **Refactoring Workflow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to spot responsibility and maintainability risks, then verify with context, tests, and metrics before picking an appropriate refactoring technique.

**After this lesson**, learners can write testable refactoring hypotheses; distinguish wrong hypotheses, implementation bugs, and insufficient evidence; set stop conditions before editing; choose among forward-fix, pivot, disable, and revert; preserve data, others' work, and active contracts; and record outcomes to guide subsequent decisions.

## 1. Refactoring Is a Hypothesis, Not a Promise

When starting a refactor, the team usually holds a claim about why maintenance costs are high:

- "The same rule is implemented in multiple places."
- "One class changes for multiple independent reasons."
- "One method is so long that editors miss branches."
- "One module depends on another object's data more than its own."
- "A call chain forces callers to understand internal structure."

This claim is a **causal hypothesis**. Refactoring is an intervention changing structure to achieve a predicted reduction in cost or risk.

A good hypothesis connects three parts:

1. **Observed problem:** What real change work is slow or error-prone?
2. **Suspected cause:** Which structure generates that cost?
3. **Expected outcome:** After refactoring, what evidence will change?

Example:

> Because three checkout flows compute the free-shipping threshold independently, changing the threshold requires editing multiple places and risks inconsistency. Moving the decision into a `ShippingPolicy` with a small contract means future threshold changes will update only the policy and its tests; consumers will receive identical results. We will verify this via subsequent shipping change requests, decision-site counts, change surface, rework, and regressions.

This hypothesis can be refuted. Perhaps the three flows actually enforce three distinct contractual terms; perhaps the shared policy requires too much context; or perhaps the main cost lies in integration contracts rather than duplicate rules.

**The goal is not to prove the initial refactoring decision right. The goal is finding the structure that fits current evidence.**

## 2. Write Success Criteria Before Editing

If evaluated only after finishing, teams tend to pick criteria convenient to whatever they ended up building. Write criteria before refactoring or before each intervention phase.

A hypothesis record can include:

| Field | Question to answer |
| --- | --- |
| Problem statement | What real work is costing time or causing defects? |
| Current evidence | Which tickets, PRs, tests, incidents, or reviews show the problem? |
| Root-cause hypothesis | Which structure is suspected as the cause? |
| Proposed change | Which responsibilities will be moved, split, or consolidated? |
| Expected outcome | How is maintenance work predicted to change? |
| Measures | Will we measure time, change surface, rework, regressions, or another metric? |
| Guardrails | Which behaviors, APIs, data, and performance must be preserved? |
| Stop conditions | What evidence would make the team stop or pivot? |
| Rollback/pivot plan | How can we disable, revert, or fall back to a smaller design? |

### Example criteria

- One rule has a single decision owner.
- Callers do not recompute the rule themselves.
- Changing thresholds does not require editing multiple implementations.
- Tests verify boundary cases and critical consumers.
- No increase in related regressions or incidents.
- Active effort for comparable changes decreases across a suitable observation window.

Do not set a goal that "every metric must go down." A refactor can increase test count or lines of code by clarifying contracts while still reducing risk. Metrics must reflect the goal of the change.

## 3. Distinguish Three Situations Before Deciding

When results fall short of expectations, do not immediately conclude the entire refactor direction was wrong. Classify the issue first.

| Situation | Signals | First action |
| --- | --- | --- |
| **Implementation bug** | Idea and boundaries seem sound, yet code has bugs, missing tests, or bad wiring. | Fix implementation in small scope and re-run tests. |
| **Wrong hypothesis/boundary** | Multiple real requests show the abstraction mismatches owners or workflows. | Narrow scope, relocate responsibilities, or choose another design. |
| **Insufficient evidence** | Sample too small, requests non-comparable, missing data, or confounding factors. | Keep changes in a safe scope, gather more evidence, or run a pilot. |

### Examples

- Policy has the right owner yet one caller still uses the old formula: likely a migration/implementation bug.
- Each delivery zone has distinct contractual terms and owners with no shared rule: the "one policy for all" hypothesis may be wrong.
- Only one ticket occurred after refactoring: insufficient data to conclude maintenance time decreased.

**Never treat "no improvement observed yet" as conclusive proof the refactor failed**, nor treat green tests as proof the hypothesis is right. Green tests only show that checked behaviors pass.

## 4. Which Evidence Should Drive Decisions?

Evidence should come from multiple cross-checkable sources:

### 4.1. Behavior and tests

- Do characterization tests still verify pre-refactor behavior?
- Do contract tests verify callers use the same policy?
- Do tests now have to mock too many collaborators after splitting?
- Where did regressions appear—from wrong rules or wrong integration?
- Do failing tests indicate concrete defects or valid contract shifts?

### 4.2. Real change work

- How many modules does a comparable requirement touch?
- How long do engineers spend locating the right owner?
- Do reviews repeatedly request extra abstractions or explanations?
- Are there follow-up fixes from missed callers or wrong assumptions?
- Do subsequent changes use the new structure or work around it via the old one?

### 4.3. History and co-change relationships

- Do newly separated files always change together?
- Does a new policy pull edits across unrelated domains?
- Were multiple commits needed to tweak the same boundary right after refactoring?
- Do owner teams agree the new module belongs under their ownership?

### 4.4. Qualitative observations

- Do engineers find edit sites faster?
- Can reviewers explain why changes are safe?
- Can new engineers grasp the contract without guidance from the refactor author?
- Is a new abstraction merely forwarding without guarding any decision?

No single source suffices. Combine tests, code reviews, PR history, incidents, and real change tasks to locate root causes.

## 5. Set Stop Conditions and Decision Thresholds

Stop conditions help teams avoid the sunk-cost fallacy: pouring more effort into a new design simply because a lot was already invested.

A stop condition does not have to be a rigid number. It can be concrete signals:

- The new policy must pull data from three unrelated domains.
- Callers must pass multiple flags to steer internal branches.
- A simple change requires editing more wrappers/adapters than before.
- Policy tests cannot run standalone without booting database, payment, or notification stacks.
- One invariant is owned by both the aggregate and the service.
- Regressions show the refactor altered behavior beyond intended scope.
- Two consecutive real requests show rules assumed to be shared actually have different owners/contracts.

### Decision matrix

| Evidence | Appropriate direction |
| --- | --- |
| Reasonable boundary, local code defect | **Forward-fix**: fix the implementation bug. |
| Overly broad boundary, yet a subset still delivers value | **Pivot**: narrow scope or transfer ownership. |
| Insufficient observations, change remains safe and contained | **Hold/pilot**: pause expansion, gather more data. |
| Rollout causes regressions and a safe path back exists | **Disable/rollback**: turn off or revert the change. |
| Contracts/data changed, reverting would lose data or break compatibility | **Forward recovery**: fix forward via controlled migration/compensation. |

Do not apply a fixed threshold like "must drop 20% after two PRs" across every system. Pick thresholds based on change frequency, risk level, and observation cost.

## 6. Distinguish Revert, Rollback, Disable, and Pivot

These terms are often used interchangeably, yet carry distinct meanings:

| Action | Meaning | When appropriate |
| --- | --- | --- |
| **Revert commit** | Create a new commit reversing a change recorded in history. | Change is merged/shared and code needs reversing. |
| **Rollback deployment** | Redeploy the previous application version. | New release causes issues and prior version remains compatible with current data. |
| **Disable feature/flag** | Turn off new behavior via config/flag. | Flag exists and the legacy path still runs safely. |
| **Pivot/refine** | Keep valuable parts, revise hypothesis or boundaries. | Evidence shows part of the design is wrong or too broad. |
| **Forward-fix** | Fix forward on the current direction or run a forward migration. | Safe return is impossible or the defect is localized. |

Reverting source code does not automatically roll back database migrations, emitted messages, captured payments, or converted data. Before choosing an action, map everything that changed outside code.

## 7. When Should You Revert Code?

Reverting is usually appropriate when:

- New changes cause significant regressions.
- The target commit/change scope is cleanly identifiable.
- The prior version remains compatible with current schemas, data, and contracts.
- No irreversible external side effects occurred.
- Tests or monitoring indicate returning restores expected behavior.
- Reverting does not erase someone else's independent work.

### Git examples

For a commit already shared on a common branch, create a revert commit:

~~~bash
# Inspect the commit and change scope before reverting.
git show --stat --oneline <commit-sha>

# Create a new commit reversing the merged change.
git revert <commit-sha>

# Run relevant checks and inspect the diff.
git diff --check
git status --short
~~~

For merge commits, identify the right mainline parent before reverting; never copy commands with default parents without understanding the commit graph.

~~~bash
# Inspect parents of the merge commit.
git show --no-patch --pretty=raw <merge-sha>

# Execute only after confirming the right parent.
git revert -m 1 <merge-sha>
~~~

Do not use `reset`/`force-push` to rewrite shared history as a default rollback mechanism. Revert leaves an audit trail and lets the team see why a change was undone.

## 8. When Reverting Is Unsafe

Some changes cannot simply be reversed:

- Database migrations that dropped or transformed data.
- New events already processed by consumers.
- New API/event contracts already adopted by clients.
- Payments/refunds already executed on external systems.
- Files already delivered to users or emails already sent.
- Background jobs that mutated data state.
- Partial rollouts used by multiple tenants under varying configurations.

In these cases, "reverting code" can leave old versions unable to parse new data or trigger duplicate side effects. Consider:

- **Expand/contract migration:** add compatible structures, switch consumers, then remove old structures.
- **Compensating action:** create a compensating business action instead of assuming past effects can be erased.
- **Forward-fix:** patch new code to handle current data.
- **Compatibility adapter:** maintain the old contract during transition.
- **Reconciliation:** reconcile internal state with providers/consumers.

If there is no safe path back, do not call the action a rollback. Record it as forward recovery and test the migration/compensation.

## 9. Pivoting Does Not Mean Throwing Away the Whole Refactor

Often evidence refutes part of a hypothesis rather than all of it. Identify **which part creates value and which part creates cost**.

Example of the new `ShippingPolicy`:
- Correctly centralizes free-shipping thresholds and zone tariffs.
- Yet contains carrier selection logic, invoice fee-line formatting, and address mapping.
- Policy tests must construct adapters and invoice renderers.
- Carrier changes force shipping policy edits even when thresholds/tariffs did not change.

A sensible pivot can:
1. Keep pure fee calculation and versioned tariffs.
2. Move carrier selection to a fulfillment policy/service.
3. Move invoice formatting to the presentation/invoice module.
4. Keep the application service orchestrating steps.
5. Rewrite contract tests to confirm each owner.

This is **narrowing boundaries**, not reverting back to the old structure as-is.

### Common pivot patterns

- **Narrow scope:** refactor just one policy or one use case.
- **Move ownership:** shift behavior to the module owning the data/invariants.
- **Replace abstraction:** drop generic frameworks in favor of concrete modules/functions.
- **Split by lifecycle:** separate queries, commands, background processes, or adapters.
- **Preserve old contracts:** add temporary adapters for consumers that cannot switch yet.
- **Change sequence:** add characterization tests first, then migrate behavior step by step.

## 10. Before/After Example: Overly Broad Policy

Initial post-refactor design:

~~~ts
type ShippingQuoteInput = Readonly<{
  address: Address;
  order: Order;
  invoiceLocale: string;
}>;

class ShippingPolicy {
  quote(input: ShippingQuoteInput): ShippingQuote {
    const zone = resolveZone(input.address);
    const fee = calculateFee(input.order, zone);
    const carrier = chooseCarrier(input.address, input.order);
    const invoiceLine = formatInvoiceFee(fee, input.invoiceLocale);

    return { fee, carrier, invoiceLine };
  }
}
~~~

This class decides fees, selects carriers, and formats invoices. Threshold changes drag in locale and carrier tests even though they are unrelated.

After pivot:

~~~ts
type ShippingInput = Readonly<{
  zone: DeliveryZone;
  amountAfterDiscountVnd: number;
}>;

type ShippingQuote = Readonly<{
  feeVnd: number;
  tariffVersion: string;
}>;

function quoteShipping(
  input: ShippingInput,
  tariff: ShippingTariff
): ShippingQuote {
  const feeVnd =
    input.amountAfterDiscountVnd >= tariff.freeThresholdVnd
      ? 0
      : tariff.feeByZone[input.zone];

  return {
    feeVnd,
    tariffVersion: tariff.version,
  };
}

function chooseCarrier(
  address: Address,
  parcel: ParcelFacts,
  carrierPolicy: CarrierPolicy
): Carrier {
  return carrierPolicy.choose(address, parcel);
}

function formatInvoiceShippingLine(
  quote: ShippingQuote,
  locale: string
): string {
  return invoiceFormatter.shippingLine(quote.feeVnd, locale);
}
~~~

This example assumes the supporting types/dependencies are defined in their respective modules. The pivot separates **fee decision**, **carrier selection**, and **invoice formatting**. If in reality all three decisions share the same owner and always change together, keeping them close may be appropriate; never apply this layout mechanically.

## 11. Preserve Existing Behavior and Work When Changing Course

When deciding to revert or pivot, protect what is already right:

- Characterization tests capturing pre-refactor behavior.
- Independent bugfixes landed during the same timeframe.
- Others' edits on shared branches.
- Migrations or contracts already adopted by consumers.
- Production data and external side effects.
- Valuable new observability, dashboards, or alerts.
- Domain documentation and decisions uncovered along the way.

Never revert an entire commit series if only one part caused trouble. Inspect each commit and its dependencies; you may need reverse-order reverts, cherry-picking bugfixes back, or isolated patches.

### Change map

| Component | Questions before reverting |
| --- | --- |
| Source code | Which commits belong to the refactor, and which hold independent bugfixes? |
| Database | Are migrations reversible and is data preserved? |
| API/events | Which consumers already depend on the new contract? |
| Queues/jobs | Are jobs currently running or messages already published? |
| External providers | Have payments/refunds/emails/side effects already executed? |
| Config/feature flags | Can it be disabled safely across all tenants? |
| Tests | Which tests describe old behavior and which guard new bugfixes? |

## 12. Slice Changes to Stay Reversible

Large refactors in one commit make isolating the regression-causing piece difficult. Slice into independently reviewable and revertible steps:

1. Add characterization tests.
2. Create new policy/module without switching callers yet.
3. Switch one caller and verify contracts.
4. Switch remaining callers incrementally.
5. Remove old implementation when no consumers remain.
6. Monitor real changes after merge.

Each step should keep code runnable with meaningful tests. Avoid intermediate commits where two implementations both run with no mechanism defining ownership.

### Feature flags and rollouts

When changes can be toggled, flags bound the blast radius. Yet flags do not replace compatibility:

- Old and new code paths must both understand the schema/data during rollout.
- Flags should be selected at boundaries, not scattered as booleans across the domain.
- You must know which tenants/traffic use which version.
- Have a removal date or condition to avoid maintaining two paths forever.
- Never run two paths concurrently that trigger non-idempotent side effects.

## 13. Use Tests to Decide Fix, Pivot, or Revert

Tests are part of the evidence, provided you understand **what the test actually proves**.

| Test result | Possible interpretation | Direction |
| --- | --- | --- |
| Characterization tests fail after refactor | Old behavior was unintentionally altered. | Fix or revert the behavior-changing part. |
| New unit tests pass, integration fails | Isolated policy works, module contract fails. | Investigate wiring/ownership; consider pivoting boundary. |
| Tests need excessive mocks/dependencies | Abstraction may bundle too many responsibilities. | Review cohesion and dependencies. |
| Flaky timing test | Likely concurrency/test-harness issue. | Investigate before blaming design. |
| Missing tests for risky behavior | Evidence insufficient. | Add characterization/contract tests before expanding. |
| Old tests fail due to intentional contract change | Tests may need updating per approved decision. | Verify acceptance criteria and compatibility before editing tests. |

### Example test protecting behavior during a pivot

~~~ts
import { expect, it } from "vitest";

it("grants free shipping at the exact post-discount threshold", () => {
  const tariff: ShippingTariff = {
    version: "tariff-v2",
    freeThresholdVnd: 600_000,
    feeByZone: {
      city: 25_000,
      remote: 45_000,
    },
  };

  expect(quoteShipping({
    zone: "remote",
    amountAfterDiscountVnd: 600_000,
  }, tariff)).toEqual({
    feeVnd: 0,
    tariffVersion: "tariff-v2",
  });

  expect(quoteShipping({
    zone: "remote",
    amountAfterDiscountVnd: 599_999,
  }, tariff)).toEqual({
    feeVnd: 45_000,
    tariffVersion: "tariff-v2",
  });
});
~~~

This test protects the shipping quote boundary. It does not prove carrier selection or invoice rendering; those contracts need tests at their respective owners.

## 14. Evaluate Metrics When Evidence Contradicts the Hypothesis

When outcomes miss predictions, inspect concrete metrics:

- **Time to change:** Did it decrease for comparable changes?
- **Active effort:** Did understanding/editing time rise because of tracing abstractions?
- **Change surface:** Are fewer modules edited, or does the new policy drag in extra consumers?
- **Verification surface:** Do tests miss consumers or become overly heavy?
- **Rework:** Are there follow-up fixes caused by the new boundary?
- **Regressions/incidents:** Were failures caused by shifted ownership or side effects?
- **Review rounds:** Do reviewers repeatedly ask for explanations or design tweaks?
- **Co-change:** Do separated modules still always change together?

Never treat a single metric as a verdict. For instance, edited module count rising because an API contract genuinely changed can be reasonable; edited module count dropping while regressions climb is a bad sign.

### Comparing comparable changes

- Same type of change.
- Same complexity level.
- Same observation window.
- Record sample size explicitly.
- Separate elapsed, active, and waiting time.
- Keep outliers and explain them.
- Note changes in reviewers, tooling, CI, or team makeup.

If only one request occurred after refactoring, call the result an **early signal**, not a firm conclusion.

## 15. Example Decision from Evidence

Suppose a team aims to reduce Duplicate Code via a shared `PricingRulesService` for discount, shipping, and tax. Across two comparable changes, the team observes:

| Evidence | Observed result |
| --- | --- |
| Shipping threshold implementations | Dropped from 3 to 1. |
| Change surface when adding a zone | Dropped from 3 modules to 2. |
| Active effort | Rose from 6 to 9 hours. |
| Review rounds | Rose from 1 to 3. |
| Test setup | Needed mocks for campaigns, tax config, and carrier provider even for shipping-only edits. |
| Follow-up | One PR split carrier selection back out after review. |
| Regressions | None during observation window. |

### Interpretation

Evidence partly supports the hypothesis: shipping thresholds now have one owner instead of three implementations. Yet bundling discount, shipping, and tax into one service made testing and review heavier. Zero regressions does not mean the design is optimal; active effort and test setup point to new costs.

### Sensible decision

- Keep centralized shipping thresholds.
- Pivot to separate discount and tax if they have distinct owners/reasons to change.
- Move carrier selection out of pricing policy.
- Do not revert everything because the shipping consolidation proved valuable.
- Continue tracking shipping and pricing changes to verify post-pivot costs.

This is a hypothetical example. Real decisions must rest on your project's code, contracts, and data.

## 16. Record Decisions to Avoid Repeating Wrong Hypotheses

A brief decision record helps the team understand why an earlier direction stopped:

~~~yaml
decision_id: REF-024
capability: order-pricing
hypothesis:
  statement: "One PricingRulesService will reduce edit sites when changing pricing rules."
  expected_signal:
    - "One owner per policy"
    - "Reduced change surface"
    - "Policy tests run standalone"
observations:
  comparable_changes: 2
  active_effort_hours:
    before_median: 6
    after_median: 9
  review_rounds:
    before_median: 1
    after_median: 3
  regression_count: 0
  qualitative:
    - "Shipping tests had to mock tax and carrier"
    - "Carrier selection has a separate owner"
decision:
  action: pivot
  keep:
    - "Shared shipping threshold policy"
  change:
    - "Move carrier selection to fulfillment"
    - "Separate discount and tax ownership"
  reason: "Hypothesis partly supported; shared service boundary too broad"
follow_up:
  - "Re-run comparable change measurements"
  - "Review policy contract tests"
~~~

This is an illustrative format, not real measurements. You do not need a long decision record; what matters is storing the hypothesis, evidence, decision, and revisit criteria.

## 17. When Should You Stop Investing Altogether?

Not every smell is worth refactoring right now. You may stop or defer when:

- The capability rarely changes and poses no significant risk.
- Refactoring cost exceeds expected maintenance savings.
- Insufficient tests or domain knowledge exist to change safely.
- An upcoming major migration will soon replace the current boundaries anyway.
- Evidence shows the bottleneck lies in review process, missing ownership, or CI environment rather than code structure.
- The new design fails to reduce cost across multiple comparable changes.
- The team cannot define a meaningful measurement within a reasonable timeframe.

Stopping does not mean ignoring risk. Document reasons, impact, triggers to revisit, and small risk mitigations such as adding tests, documentation, or lightweight guardrails.

### Opportunity cost

Time spent refactoring is time not spent on features, reliability, or other technical debt. If an edit no longer solves a real bottleneck, redirect effort toward higher-impact problems.

## 18. Practice Exercise: Refactoring a Long Method When Evidence Contradicts Splitting

An order confirmation method is around 180 lines long. Treating it as a Long Method, the team splits it into eight small helpers. Afterward:
- Callers must pass the same context object across many helpers.
- Tests for individual helpers are hard to understand without knowing call order.
- A bug still occurred because the third helper assumed the second had normalized data.
- Reviews require the team to explain control flow across eight methods.
- No business change became faster across the next two tickets.

### Questions

1. Which observations suggest the refactor did not achieve its goal?
2. Does this prove the original long method was better?
3. Could this be an implementation error, wrong boundary, or insufficient tests?
4. Which invariants and processing orders should the team re-check?
5. Could some helpers be merged into fewer, more meaningful steps?
6. When should you revert the new helpers and return to the prior structure?
7. When should you keep valuable steps while changing the API/context object?
8. What evidence should be gathered on the next ticket?

### Analysis hints

Do not conclude from helper count alone. Map out the workflow:
- Parse and validate command.
- Calculate pricing.
- Check inventory.
- Reserve.
- Charge.
- Persist.
- Publish event.

If steps belong to one use case with clear preconditions/side effects, keeping functions aligned with **business steps** and a readable orchestrator can work well. If the eight helpers were split strictly by line count and share implicit state, consolidate them or turn the context into explicit inputs and outputs.

You can revert helper splitting if it hurts clarity without benefit; keep characterization tests and independent bugfixes. Then test a smaller refactor and measure subsequent change work.

## 19. Checklist Before Reverting or Adjusting Course

1. **What was the initial hypothesis?** Are the problem, cause, and expected outcome written down?
2. **Which evidence supports or refutes it?** Are there PRs, tests, incidents, and real change tasks?
3. **Did we separate implementation bugs from wrong hypotheses?** Is there a localized defect we can fix?
4. **Is the observation sample sufficient?** Are changes comparable within the same window?
5. **Are there confounding factors?** Did team makeup, scope, CI, reviewers, dependencies, or policies shift?
6. **Were stop conditions met?** Are multiple independent signals pointing the same way rather than one metric?
7. **Which parts of the refactor retain value?** Can we keep policies/tests/bugfixes while dropping overly broad abstractions?
8. **Is reverting safe for data/schemas?** Are migrations, events, consumers, or production data involved?
9. **Are there irreversible external side effects?** Payments, emails, webhooks, or executed jobs?
10. **Are someone else's edits in the same commit/branch?** Have independent edits been separated before reverting?
11. **Are feature flags/rollbacks compatible?** Do both old and new paths understand the current schema?
12. **If reverting is impossible, what is forward recovery?** Migrations, compensations, adapters, or reconciliation?
13. **Which tests protect behavior after changing course?** Characterization, contract, integration, and regression?
14. **Which metrics will be tracked next?** Change surface, active effort, rework, failure rate?
15. **Is the decision recorded?** Saved evidence, rationale, retained parts, and revisit triggers?
16. **Can we stop investing?** Do expected benefits outweigh costs and opportunity cost?

**Conclusion:** Refactoring is a hypothesis about how to cut change cost and risk. When tests, history, reviews, or real feature work refute the hypothesis, distinguish implementation bugs from wrong boundaries and insufficient data. Fix forward when defects are local; pivot when only part of the design adds value; disable or revert when regressions have a safe path back; use forward recovery when data, contracts, or side effects cannot be reversed. Preserve bugfixes and independent work, protect behavior with tests, record rationale, and re-measure comparable changes. **Stopping or pivoting at the right moment is part of responsible refactoring, not a failure of whoever proposed the original direction.**
