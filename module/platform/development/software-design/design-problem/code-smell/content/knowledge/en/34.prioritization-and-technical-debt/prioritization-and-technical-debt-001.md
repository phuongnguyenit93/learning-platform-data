# Prioritizing Smells by Impact on Ongoing Work

During a sprint, a team is implementing a refund feature. While tracing the processing flow, developers discover a method over 150 lines long, a refund-eligibility check duplicated in three places, a service that both queries data and calls the payment gateway, and a test suite that has to boot the entire application just to test a small branch. All of these deserve attention, but the team cannot refactor everything at once while staying on schedule and controlling risk.

What needs to be decided is **which signal is directly affecting the current work and needs to be addressed first**. A Long Method that is blocking the addition of a refund branch may need to be extracted immediately. A Large Class in a rarely changed reporting module can wait. Duplicate Code in the refund-amount calculation rule may need high priority if the two copies are already producing different results. A smell that is not yet causing impact may only need to be recorded and monitored.

This lesson belongs to the **Prioritization and Technical Debt** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** course. The course helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks around responsibility and maintainability; learners verify with context, tests, and metrics, then choose appropriate refactoring techniques instead of making mechanical fixes. The focus of this lesson is **prioritizing work based on impact on ongoing work, cost of delay, and evidence**, rather than on the smell's name or a single metric.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish identifying a code smell from deciding its remediation priority.
2. Evaluate a signal by its impact on features, user-facing defects, testability, rate of change, and deployment risk.
3. Use the context of ongoing work to identify which smell is obstructing the flow of change.
4. Estimate the cost of delay and the "interest" that technical debt continues to generate.
5. Weigh the certainty of evidence, blast radius, and refactoring cost.
6. Choose among fixing immediately, mitigating risk temporarily, scheduling, or monitoring.
7. Limit refactoring scope to avoid turning a small change into an uncontrolled cleanup effort.
8. Present prioritization decisions using facts, impact, and revisit conditions.

## 2. Code Smells Are Signals, Not Priority Rankings

A code smell suggests that code structure may increase the cost of change or the risk of defects. By itself, it does not tell you:

- Whether users are currently affected.
- Whether the current feature is blocked.
- Whether a bug is likely to occur in the flow being modified or is only a hypothesis.
- Whether refactoring might introduce unintended behavior changes.
- Whether it is worth interrupting current work to fix it right away.

A Long Method in the payment-processing path may be riskier than a Large Class in a rarely changed internal tool. However, if the long method is well covered, unrelated to the feature in progress, and risky to refactor, deferring it can be reasonable.

### 2.1. Four Questions Before Prioritizing

1. **What is the impact?** How are users, data, reliability, security, operations, or development speed affected?
2. **Where does the impact appear?** Is it on the current work path, a frequently used flow, or only a rare branch?
3. **What is the evidence?** Which tests, production defects, modification history, result discrepancies, or metrics confirm it?
4. **What should we do about it now?** Fix now, contain, schedule, or monitor?

### 2.2. Do Not Rank by Smell Name

There is no rule stating that:

- Long Method must always be fixed before Large Class.
- Duplicate Code is always more severe than Feature Envy.
- Shotgun Surgery always requires immediate refactoring.
- The class with the most lines must receive the highest priority.

A small piece of Duplicate Code inside a refund-calculation formula can cause real monetary discrepancies. A very long method used only to export a report once per quarter may be less urgent. **Context and consequences determine the order.**

## 3. Identify the Ongoing Work

Prioritization must be tied to a concrete goal, such as:

- Adding a partial-refund flow.
- Fixing a bug where paid orders cannot be cancelled.
- Replacing a shipping provider.
- Improving response time on the transaction-history page.
- Upgrading a framework or database version.

For each goal, specify:

| Question | Example in the Refund Feature |
| --- | --- |
| What behavior is about to change? | Calculating the refundable amount |
| Which modules will be edited? | RefundService, BillingAdapter |
| Which rules may be affected? | Captured amount, non-refundable fees, previous refunds |
| Which tests currently protect it? | Refund policy unit tests, payment provider integration tests |
| Which boundaries are getting in the way? | RefundService mixes validation, queries, and provider calls |
| What could happen if left unaddressed? | Inconsistent formula copies or hard-to-locate defects |

Without knowing which behavior the current work modifies, it is easy to prioritize a smell simply because it is easy to spot or easy to refactor.

## 4. An Evaluation Framework for Reviews

Assess each signal across six dimensions. You do not need to turn everything into a precise numeric score; the goal is to clarify reasoning and compare candidates.

| Dimension | Question | Evidence |
| --- | --- | --- |
| **Impact** | If a defect occurs, what is the consequence? | Incorrect money, data loss, outage, poor experience |
| **Exposure** | How many users/flows are affected and how often? | Traffic, use-case frequency, number of tenants |
| **Work relevance** | Is the smell on the code path currently changing? | Planned diff, call graph, related tests |
| **Cost of delay** | How much effort/risk does each further delay create? | Rework, conflicts, bugs, review time |
| **Evidence confidence** | How certain are we that the problem exists? | Failing tests, incidents, history, metrics, mere suspicion |
| **Fix cost and risk** | How wide a scope does refactoring need and what regressions could it cause? | Consumer count, migrations, test coverage, rollback |

### 4.1. Impact Is Not Just Bug Count

A smell can affect:

- **Correctness:** calculating wrong amounts, wrong state, or wrong permissions.
- **Availability:** making a frequently used flow fragile when dependencies change.
- **Security and privacy:** sensitive data being read or written across inappropriate boundaries.
- **Verifiability:** tests cannot verify an important invariant.
- **Rate of change:** every new requirement forces edits across multiple modules or multiple copies.
- **Operability:** errors are hard to observe, recover from, or attribute to an owner.

Do not treat all impacts as equal. Payment discrepancies or data loss are usually more severe than tests being a few seconds slower; however, persistently slow tests can accumulate into significant cost if they impede every feedback loop for the team.

### 4.2. Exposure Helps Distinguish Risk

A defect may be very severe yet affect only a rare, controlled operation. A less severe defect may occur on every request. Look at both consequence and likelihood of user encounter, rather than relying on either dimension alone.

### 4.3. Relevance to Current Work Can Change the Order

A medium-impact smell located in the exact code the team is currently editing may be addressed at low cost right now. The same smell in an unrelated module may require a separate change set and broader testing.

## 5. Action Categories: Fix Now, Mitigate, Schedule, Monitor

Instead of only slapping on P1/P2 labels, choose a meaningful action:

| Action | When Appropriate | Example |
| --- | --- | --- |
| **Fix now** | Currently causing severe defects, blocking work, or raising unacceptable risk | Two refund-calculation branches produce different results |
| **Mitigate temporarily** | Risk must be controlled immediately, but full refactoring is unsafe or too broad | Add characterization tests, lock down an erroneous write path |
| **Schedule** | Has recurring impact and clear evidence, but does not block the current goal | Split a Large Class that frequently changes along two policy groups |
| **Monitor** | Low impact, weak evidence, or not on the path of change | A long helper that rarely changes and has stable tests |

### 5.1. Fixing Now Does Not Mean a Large Refactoring

If one copy of a refund rule causes discrepancies, the initial steps can be:

1. Confirm the right policy with tests.
2. Fix the calculation path producing the wrong result.
3. Add assertions to prevent the two branches from diverging.
4. Record the module consolidation work to schedule if needed.

Sometimes the smallest action reduces risk faster than a major architectural overhaul.

### 5.2. Mitigation Is Not Hiding the Problem

A workaround is only worthwhile when it has:

- An accountable owner.
- An applicability scope.
- An expiration or revisit condition.
- Tests/metrics proving it controls the risk.
- A removal plan once the workaround is no longer needed.

Do not let a feature flag or temporary duplicate guard silently become a permanent solution.

## 6. Technical Debt and the "Interest" of Deferral

Technical debt is the future cost arising from a design or implementation choice that increases change effort, risk, or operational overhead. A code smell can be part of technical debt, but not every smell creates debt worth prioritizing.

You can think of it as:

- **Principal:** the effort required to improve the structure or remove the workaround.
- **Interest:** the extra effort/risk paid every time development continues on top of that structure.

For example, an eligibility rule is duplicated across three modules. Principal is the effort to consolidate the rule and migrate consumers. Interest is having to update three places, write extra tests, review differences, and fix bugs caused by forgetting one place each time the condition changes.

### 6.1. High-Interest Debt

- A small change frequently touches multiple modules.
- Copies have already started producing different results.
- Tests cannot isolate a rule, so editing one spot requires running a very wide suite.
- Production incidents recur due to the same unclear boundary.
- Every release requires cross-team coordination just to change one policy.

### 6.2. Low-Interest or Unproven Debt

- Old code that is stable and rarely changes.
- A long method with one clear responsibility and good tests.
- An unattractive abstraction that has not yet caused observable change cost.
- A rarely used module not on the roadmap and with a safe replacement path.

Do not use "old" or "ugly" as a proxy for debt interest. Look for costs actually paid in real work.

## 7. Example: Choosing Which Smell to Address While Implementing Refunds

The team is adding partial refunds. During exploration, four issues surface:

| Signal | Initial Observation |
| --- | --- |
| **Long Method** in RefundService | The method checks permissions, computes amounts, calls the provider, updates state, and emits events |
| **Duplicate Code** | The refundable-amount formula appears in both RefundService and AdminRefundController |
| **Feature Envy** | RefundService reads deeply into payment attempts to infer payment state itself |
| **Test setup friction** | Unit tests for the calculation must spin up both a database and a fake provider |

Do not tackle all four with one big refactoring. Ask how each issue affects the feature currently in progress.

### 7.1. Duplicate Code May Be the First Priority

If the two copies calculate different refundable amounts, the direct risk is refunding more than captured or rejecting a valid amount. It affects real money and sits directly on the flow being changed. The team may need to verify the policy and consolidate it into one domain function before adding partial refunds.

### 7.2. Long Method Can Be Handled Within Use-Case Scope

If the method mixes validation, calculation, and I/O in a way that prevents the team from safely adding a partial-refund branch, extract just enough pure policy and orchestration steps. There is no need to migrate all of RefundService to a new architecture.

### 7.3. Feature Envy Needs Ownership Verification

RefundService reads deeply into PaymentAttempt to derive total captured money. Perhaps the rule belongs on the Payment aggregate, or Billing exposes a query model. Without clear evidence, find the owner and test invariants before applying Move Method.

### 7.4. Test Setup Friction Can Be Leverage

Extracting the pure refund calculation enables fast unit tests across many combinations of amount/currency/previous refunds. It can support both items above, but prioritize it only if current tests are blocking the ability to verify policy.

### 7.5. Example: Fixing a Critical Duplicate with Small Scope

The two callers below calculate the refundable amount in two different ways:

~~~ts
type PaymentSnapshot = Readonly<{
  capturedCents: number;
  refundedCents: number;
  nonRefundableFeeCents: number;
}>;

function refundFromCustomerApi(payment: PaymentSnapshot): number {
  return Math.max(0, payment.capturedCents - payment.refundedCents);
}

function refundFromAdminTool(payment: PaymentSnapshot): number {
  return Math.max(
    0,
    payment.capturedCents -
      payment.refundedCents -
      payment.nonRefundableFeeCents
  );
}
~~~

If both endpoints must follow the same policy, these copies have diverged and can cause over-refunding. Once the business owner confirms that non-refundable fees must be deducted in both flows, the calculation can be consolidated:

~~~ts
type RefundableAmountInput = Readonly<{
  capturedCents: number;
  refundedCents: number;
  nonRefundableFeeCents: number;
}>;

function calculateRefundableCents(input: RefundableAmountInput): number {
  const values = [
    input.capturedCents,
    input.refundedCents,
    input.nonRefundableFeeCents
  ];
  if (values.some(value => !Number.isSafeInteger(value) || value < 0)) {
    throw new Error("INVALID_REFUND_AMOUNT_INPUT");
  }
  if (input.refundedCents > input.capturedCents) {
    throw new Error("REFUNDED_EXCEEDS_CAPTURED");
  }
  return Math.max(
    0,
    input.capturedCents -
      input.refundedCents -
      input.nonRefundableFeeCents
  );
}
~~~

Small tests protecting the policy:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  calculateRefundableCents({
    capturedCents: 10_000,
    refundedCents: 2_000,
    nonRefundableFeeCents: 500
  }),
  7_500
);
assert.throws(
  () => calculateRefundableCents({
    capturedCents: 10_000,
    refundedCents: 11_000,
    nonRefundableFeeCents: 0
  }),
  /REFUNDED_EXCEEDS_CAPTURED/
);
~~~

This is an example of a **small-scope, high-impact refactoring**: fixing a shared policy, adding boundary tests, and migrating two callers. If the two flows genuinely have different fee policies, do not force them into the same function; instead, name and test each policy separately.

## 8. Illustrative Priority Matrix

The table below applies a qualitative evaluation to the refund example:

| Candidate | Impact | Work Relevance | Evidence | Fix Cost | Action |
| --- | --- | --- | --- | --- | --- |
| Duplicate Code in refund amount | High: risk of wrong money | Direct | Two branches have diverged logic | Low–medium | Fix now |
| Long Method in RefundService | Medium–high: hard to add branches and test | Direct | Multi-responsibility method, difficult tests | Medium | Extract part needed for the use case |
| Feature Envy toward PaymentAttempt | Unclear owner | Direct | Deep reads observed, invariants unconfirmed | Medium–high | Investigate, then decide |
| Test setup friction | Medium: slow feedback | Direct | Fixtures boot unused dependencies | Low–medium | Extract pure policy if it helps testing |

This matrix is not a rigid rule. If Feature Envy is exposing sensitive payment data, its impact can jump sharply. If Duplicate Code is actually two differently versioned policies, merging them can introduce wrong behavior. **Update the ranking as new evidence arrives.**

## 9. A Lightweight Scoring Approach When Comparing Many Candidates

For a large backlog, a team can use a low/medium/high scale across four dimensions:

1. **Impact:** consequence if the issue causes a defect.
2. **Exposure:** frequency or breadth of affected flows.
3. **Change pressure:** degree to which current work and roadmap touch the code area.
4. **Confidence:** certainty of the evidence.

Then place those alongside **cost/risk to fix** to choose an action. You do not have to multiply scores into a single number. If the organization needs a formula, an internal score can provide an initial sort, provided human explanation and review are preserved.

### 9.1. Example Evaluation Table

| Issue | Impact | Exposure | Change Pressure | Confidence | Fix Cost/Risk |
| --- | --- | --- | --- | --- | --- |
| Refund duplicate calculation | High | Medium | High | High | Low |
| Reporting Large Class | Low | Low | Low | Medium | High |
| Payment state Feature Envy | High | Medium | High | Low–medium | Medium–high |
| Slow search test setup | Low–medium | High for developers | Medium | High | Medium |

Refund duplicate calculation stands out due to high impact, direct relevance, clear evidence, and low fix cost. Feature Envy has high potential impact but needs owner verification before restructuring. Test setup can be improved if it slows team feedback; the reporting class gives no reason to interrupt current work.

### 9.2. Avoid False Precision

A table showing 8.4/10 does not mean risk is measured more accurately than a high/medium/low table. When scores come from subjective judgment, state the assumptions and confidence explicitly. The goal is transparent discussion, not inventing a scientific-looking number to replace judgment.

## 10. Cost of Delay

Cost of delay is the impact of waiting to address an issue or complete a change. For code smells, it can include:

- Every new condition requiring edits in multiple places.
- Longer reviews because reviewers must compare copies.
- Slow feedback due to long test runs.
- Higher probability of regressions.
- Releases requiring coordination across multiple modules or teams.
- A workaround increasing operational or support costs.

### 10.1. Ask "What Happens If We Wait One More Sprint?"

If the answer is "no work touches this area, risk is unchanged, and no users are affected," you can monitor it. If the answer is "the refund feature is about to expand, three branches will need the same formula updated, and current tests cannot detect divergence," cost of delay is rising.

### 10.2. Roadmap Changes the Value of Refactoring

A general abstraction may not be worth building when only one implementation exists. But if the roadmap confirms multiple providers will be added soon, a small seam for swapping adapters can reduce repeated cost. Conversely, do not build a plugin framework for a "might be needed in the future" possibility without evidence.

### 10.3. Do Not Confuse Cost of Delay with Deadline Pressure

Deadlines matter, but they are not the only evidence. A major refactoring right before release can increase risk. Sometimes the better action is adding tests/guards for mitigation, shipping the feature on time, and scheduling the refactoring after release.

## 11. Cost and Risk of Fixing

Even a high-impact smell may need to be split up if refactoring has a large scope:

- Many consumers depend on the public API.
- Lack of characterization tests.
- Schema or historical data requiring migration.
- Many side effects and transactions.
- Independently deployed modules.
- A change that could affect backward compatibility.

### 11.1. Choose Small, Reversible Changes

For example, when two refund formulas diverge:

1. Write tests describing valid cases.
2. Choose the official policy with the business owner.
3. Create a pure refund-calculation function.
4. Migrate one caller first.
5. Run tests and compare results.
6. Migrate the remaining caller, then delete the duplicate.

Each step is easier to review and roll back than changing multiple modules simultaneously.

### 11.2. Refactoring Can Increase Short-Term Risk

Extract Class, changing public interfaces, or shifting transaction boundaries can alter behavior when tests are missing. Do not evaluate refactoring solely by long-term benefits; account for risk in the current release and observability at deployment time.

## 12. When to Fix Immediately in the Same PR?

You can address a smell in the same PR if:

- It sits directly on the code path being changed.
- Scope is small and describable with one clear objective.
- Existing tests are sufficient or characterization tests can be added quickly.
- Refactoring makes the new logic clearer and lowers defect risk.
- It introduces no out-of-scope API/schema changes.

Example: when adding partial refunds, extract `calculateRefundableAmount` because that formula is duplicated right inside two branches of the feature.

### 12.1. Do Not Put Unrelated Cleanup in the Same PR

If you simultaneously rename an entire module, move packages, swap test frameworks, and refactor every service, reviewers cannot distinguish which behavioral changes belong to the feature. Split into small PRs or backlog items if cleanup is unnecessary for completing the current goal.

### 12.2. Keep a PR Focused on One Change Story

A PR can include refactoring that supports the feature, but reviewers need to understand:

- Which problem blocked the feature?
- Which refactoring created the needed seam?
- Which tests prove before/after behavior?
- Which part is a business change and which is purely structural?

## 13. When to Mitigate First, Then Schedule Refactoring?

Choose containment if current risk must be blocked, yet full refactoring is not safe enough:

- Add regression tests for a faulty path.
- Add guards or validation at the boundary.
- Disable a risky branch behind a feature flag.
- Temporarily route one caller to the right implementation.
- Add logging/metrics to detect divergence.
- Restrict write permissions on a table or endpoint.

Containment must have an owner and a review date. Otherwise, the workaround becomes part of new technical debt.

### 13.1. Example

RefundService has a Long Method and lacks tests. A refund release is imminent. Instead of splitting the whole module right away:

1. Add tests for the maximum refundable amount.
2. Add an idempotency-key check at the boundary.
3. Temporarily cap partial refunds according to confirmed policy.
4. Record a backlog item with an owner to separate provider interaction from calculation.

This controls risk while preserving the release goal, rather than becoming an excuse to forget the refactoring.

## 14. When to Schedule Separately?

A smell should have its own backlog item when:

- There is evidence of recurring impact, but it does not block current work.
- Refactoring scope requires multiple consumers or cross-team coordination.
- Separate testing/migration is needed.
- Long-term benefit is clear, but not enough reason to squeeze into the current PR.
- A concrete roadmap milestone makes fixing it more cost-effective.

A good backlog item does not just say "refactor Large Class." It should describe:

- Code area and owner.
- Affected behavior or changes.
- Concrete evidence and examples.
- Risks of continued deferral.
- Verifiable expected outcome.
- Criteria for closing the item.

## 15. When to Only Monitor?

Monitoring is a deliberate decision when:

- Impact is low or not yet observed.
- Evidence is only an impression from a single read.
- The module rarely changes and has adequate tests.
- Refactoring cost outweighs observable benefit.
- There is a plan to replace the module in the near term.

Record conditions that would change the decision, for example:

- If the module appears in the next three features.
- If a production defect occurs involving duplicated logic.
- If test runtime exceeds the team's agreed threshold.
- If a schema change forces multiple consumers to update.

There is no need to create tickets for every code smell. A long list of zero-impact smells with no revisit conditions can become backlog noise.

## 16. Protect WIP and Limit Refactoring

WIP (work in progress) is work the team has started but not finished. If every discovered smell triggers another refactoring effort, the team can end up:

- Constantly context-switching.
- Holding many half-finished PRs.
- Increasing merge conflicts and review time.
- Slowing down valuable features.
- Completing none of the changes.

### 16.1. A Practical Limit

Before expanding scope, ask:

1. Is this refactoring required to complete the current task?
2. Can it be handled with a smaller change?
3. If split into a separate PR, can the feature proceed safely?
4. Are tests/rollback sufficient to control risk?
5. Does the team have WIP capacity for extra work?

### 16.2. The Boy Scout Rule Has Limits

Making a small improvement in code you are already touching is helpful if the change is clear, tested, and does not expand risk. "Leave code better than you found it" does not mean refactoring the entire module in every PR.

## 17. Measuring Impact and Outcomes After Refactoring

Do not merely count classes split or lines removed. Measure what the refactoring was meant to improve.

| Metric | When Useful | Caution |
| --- | --- | --- |
| Modules touched per policy change | Shotgun Surgery | Do not count test/generated files as logic sharing a responsibility |
| Repeated edits to the same rule | Duplicate Code | Confirm copies share semantics |
| Time from edit to test feedback | Testability | Distinguish unit suites from integration suites |
| Review/merge time | Change friction | Also depends on PR size and reviewers |
| Regression frequency in the area | Behavioral risk | Categorize root causes |
| Bugs/incidents per use case | User impact | Do not attribute every defect to one smell |
| Module fan-in/fan-out | Dependency breadth | Many consumers are not automatically bad |
| Handling time for similar requests | Cost of change | Compare changes of equivalent scope |
| Flaky rate and test setup time | Feedback reliability | Do not optimize speed by dropping assertions |
| Percentage of workarounds past due | Accumulated technical debt | Needs owner and review date |

### 17.1. Measure Before and After on the Same Kind of Work

If before refactoring the team took two days to add a policy because three modules had to be edited, after refactoring track a comparable change. Do not compare a large feature before refactoring with a small bugfix afterward and conclude the new structure is faster.

### 17.2. Metrics Do Not Prove Causation by Themselves

Increased build time may come from a new dependency, CI runner, or cache—not necessarily a Large Class. Regressions may stem from unclear requirements rather than Duplicate Code. Combine metrics with code review, change history, and tests.

## 18. Mapping to Common Code Smells

| Smell | When Priority Increases | When Deferral Is Possible |
| --- | --- | --- |
| **Long Method** | Method is on a changing flow, error branches are hard to test, frequent bugs | Method is stable, cohesive responsibility, well tested, rarely touched |
| **Large Class** | Class has multiple reasons to change, constructor pulls many dependencies into current feature | Class rarely changes or is being replaced |
| **Duplicate Code** | Copies have diverged, critical money/auth/tax rules, current change touches multiple copies | Syntactically similar snippets with different semantics/versions |
| **Feature Envy** | Module reads owner's data deeply and enforces invariants itself | Owner is unclear or logic intentionally sits at the application boundary |
| **Shotgun Surgery** | One policy change forces edits in many places, easy to miss consumers | Multi-file changes are legitimate public contract updates |
| **Data Class** | Multiple consumers manipulate data directly and violate invariants | DTO solely transfers data across a boundary as intended |
| **Inappropriate Intimacy** | Modules access internal fields/state causing bugs or cascading migrations | Small, stable, controlled shared contract |

## 19. A Prioritization Workflow for Refinement or Review

1. **State the work goal:** the feature, bug, or operational change in progress.
2. **Note observed smells:** location, behavior, and affected consumers.
3. **Separate facts from speculation:** failing tests, incidents, diff history are evidence; "the class looks ugly" is a hypothesis.
4. **Estimate impact and exposure:** consequences and number of affected flows/users.
5. **Assess change pressure:** does current work touch this code area directly?
6. **Estimate debt interest:** how much extra effort or risk is paid per change?
7. **Review refactoring cost:** scope, consumers, migrations, tests, and rollback.
8. **Choose an action:** fix now, containment, schedule, or monitor.
9. **Bound the scope:** do only what supports the goal and controls risk.
10. **Set revisit conditions:** owner, timing, or signals that change priority.
11. **Measure results:** check behavior, test feedback, edit points, and subsequent defects.

## 20. Case Exercises and Suggested Solutions

### Exercise 1. A Long Method on the Payment Path

PaymentService has a 180-line method currently being modified to add 3-D Secure authentication. Current tests cannot test the authentication branch in isolation.

**Hint:** High investigation priority because the method sits directly on the payment flow and is actively changing. Write characterization tests for current behavior, extract just enough policy/adapter to test the authentication branch. No need to refactor every other method in PaymentService in the same PR.

### Exercise 2. A Rarely Used Large Class

ReportArchiveService is 900 lines long, but runs only once a month and is scheduled to be replaced next quarter.

**Hint:** Not enough reason to fix immediately solely due to line count. Check current risks, defects, and operational cost. If the module is about to be retired, a large refactoring may not pay back its cost.

### Exercise 3. Duplicate Code Causing Wrong Amounts

Two modules compute the refund amount; one subtracts fees, the other does not. The current ticket adds partial refunds.

**Hint:** High priority. Confirm the official policy with the owner, write tests for fee/previous-refund cases, consolidate rules with the same semantics, and migrate callers one by one.

### Exercise 4. Feature Envy with Unclear Owner

RefundService reads many fields of PaymentAttempt to decide whether a refund is allowed. No documentation specifies whether Billing or Orders owns this condition.

**Hint:** Do not Move Method immediately. Investigate invariants and ownership, inspect change history and callers. You can introduce a query contract while verifying, but do not transfer responsibility based solely on the number of fields read.

### Exercise 5. Slow Tests with an Upcoming Release

A unit test boots a database container and takes 40 seconds, but the release is one day away.

**Hint:** If the test blocks feedback on the current change, extract a pure policy or small component test within safe scope. Do not replace all integration tests with fakes when transactions must be proven. Schedule suite optimization after release if current risk is acceptable.

### Exercise 6. A PR Touching Many Files

Adding a currency field to an API requires updating DTOs, mappers, client types, contract tests, and docs.

**Hint:** Do not label this Shotgun Surgery just because many files change. This can be a legitimate contract change. Prioritize checking versioning and consumer compatibility.

### Exercise 7. Time-Bounded Workaround

The team discovers an export branch that could emit duplicate events. The release must ship today; refactoring the outbox consumer spans multiple modules.

**Hint:** Containment can be adding an idempotency guard and metrics, along with duplicate-delivery tests. Log the consumer refactoring in the backlog with an owner and review date; do not treat the temporary guard as cleared debt.

### Exercise 8. A Smell with Weak Evidence

A developer claims CustomerService is a Large Class because it has 30 methods, yet history shows those methods change together and tests are stable.

**Hint:** Insufficient evidence. Examine reasons for change, cohesion, and dependencies. A class may be large in method count without having multiple independent responsibilities.

### Exercise 9. High-Interest Technical Debt

An authorization rule is copied across five endpoints. Whenever policy changes, the team must edit multiple places and once missed one.

**Hint:** High priority due to authorization risk and repeated cost. Identify the policy owner, create a single check with a contract, test all endpoints, and migrate consumers one by one. Enforce authorization on the server, not merely by hiding UI elements.

### Exercise 10. A Backlog of 40 Smells

The team has a list of 40 code smells from static analysis and wants to fix them ordered by line count.

**Hint:** Triage by use case, impact, exposure, change pressure, evidence, and fix risk. Static analysis helps find candidates; it does not rank them automatically. Pick a few issues with real impact, and monitor or group the rest into targeted initiatives.

## 21. Prioritization Decision Checklist

Before pulling a refactoring into current work, ask:

1. Does this smell directly affect the behavior being changed?
2. What is the consequence of not fixing it: corrupted data, user-facing errors, security risk, or merely extra effort?
3. How often is the affected flow executed and how many consumers does it have?
4. Is there evidence from tests, incidents, PR history, metrics, or duplicated logic?
5. What extra cost or risk does each deferral create?
6. What is the smallest refactoring that reduces risk?
7. Are the cost and regression risk proportional to the benefit?
8. Can we contain first and schedule structural work later?
9. If deferred, are the owner and revisit condition clear?
10. Which behavior or metric will measure the outcome after refactoring?

## 22. Summary

Not every code smell needs immediate fixing. Priority depends on **impact, exposure, relevance to current work, cost of delay, certainty of evidence, and cost/risk of fixing**. Duplicate Code in a refund formula may need fixing before a rarely changed Large Class; a Long Method blocking a new feature may need targeted extraction, while an unimpactful smell can be monitored.

View technical debt as a cost with principal and interest: principal is the refactoring effort, and interest is the cost/risk paid each time work continues on it. Choose the right action—fix now, mitigate, schedule, or monitor—and bound scope to the goal. Do not let line counts, smell names, or false-precision scores substitute for evidence.

A sound prioritization decision explains **why this issue needs attention now, which risk will decrease, what stays out of scope, and what conditions will trigger a revisit**. That approach improves maintainability while protecting the schedule and safety of ongoing work.
