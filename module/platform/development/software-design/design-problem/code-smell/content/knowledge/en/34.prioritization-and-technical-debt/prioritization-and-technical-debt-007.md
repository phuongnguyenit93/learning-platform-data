# Recording Technical Debt with Concrete Evidence and Consequences

**Technical debt** is the future cost or risk incurred by a technical choice that makes changing, operating, or verifying a system harder. A choice may be made deliberately to ship early; it can also result from missing knowledge, time pressure, or a design that has outlived its fit. Regardless of origin, to decide whether to address it, the team must document **current evidence, likely consequences, and the costs of options**.

A code smell such as Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery is **a signal to investigate**, not automatically debt requiring immediate repayment. A long yet stable method with strong tests and a single reason to change may carry negligible risk. Conversely, a short tax rule duplicated across multiple places and frequently drifting can create major debt.

Within the **Prioritization and Technical Debt** chapter of the Code Smell course, this lesson shows how to turn vague remarks like "hard-to-maintain code" into a reviewable record: location, observation, evidence, impact scenario, exposure, fix cost, owner, and done criteria. From there, the team can select an appropriate refactoring, prioritize work, and defer deliberately when warranted.

After this lesson, you will be able to:

- Distinguish code smells, technical debt, bugs, and accepted trade-offs.
- Write debt records grounded in verifiable observations rather than gut feelings.
- Describe impact via a concrete change, operational, or testing scenario.
- Use revision history, tests, dependency graphs, metrics, and incident data as evidence.
- Estimate remediation cost and the "interest" paid when keeping the current design.
- Prioritize debt by risk, change frequency, impact, evidence confidence, and effort.
- Choose an action: refactor, add tests/guardrails, replace, accept temporarily, or retire obsolete debt.

## 1. Distinguishing Code Smells, Technical Debt, and Bugs

Three concepts are related yet not synonymous.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Code smell** | Structural signal in code hinting at potential cohesion, coupling, or changeability issues | One method performs validation, pricing, invoice rendering, and email sending |
| **Technical debt** | Future cost/risk from a technical decision or state that degrades changeability/operability | Three modules duplicate a tax formula; every rule edit updates and tests all three |
| **Bug** | Actual behavior failing to satisfy defined requirements or contracts | Tax formula rounds incorrectly relative to approved regulation |

A smell can produce debt, yet only when **consequences are concrete enough**. Debt can also exist without an obvious smell inside a single code snippet: e.g., an end-of-life library dependency, an irreproducible build environment, or missing observability on the payment flow.

A bug can be a symptom of debt, yet not every bug stems from bad structure. A misconfigured setting can be fixed directly without opening architectural debt.

### 1.1. Look at Consequences Instead of Labels

**Weak record**

"OrderService is a Large Class. Needs refactoring to be clean."

Provides no evidence of which part lacks cohesion, who is affected, or which change is costly.

**Actionable record**

"In the last 5 tax-change PRs, the team had to edit the order-total function and two reporting helpers because the same rounding rule is implemented separately. Twice reviews caught mismatched results on boundary amounts. Proposal: consolidate the rule into one `TaxPolicy`, add characterization tests for boundary tiers, and keep consumers calling via one contract."

The second record states **observation, consequence, and direction**. It still needs evidence checks and estimates, yet gives the team something concrete to review.

### 1.2. Trade-Offs Are Not Necessarily Bad Debt

Teams sometimes pick a simple solution to validate a market hypothesis or ship a time-boxed feature. When the choice is well understood, bounded in scope, and paired with a revisit plan, it can be a sound trade-off.

Example: using a temporary adapter for a payment provider during a pilot. It becomes trackable debt if the adapter spreads beyond its intended scope, lacks contract tests, or raises provider-swap costs before the replacement plan executes.

**Do not label all imperfect code as debt.** Point to the decision, future cost, and why it merits tracking.

## 2. What Questions Does a Good Debt Record Answer?

A useful record answers six questions:

1. **Where?** Which module, file, method, dependency, or operational process is involved?
2. **What was observed?** What can be verified via code, tests, change history, or operational data?
3. **Why could this be a problem?** What is the hypothesis about coupling, low cohesion, duplicated policy, or missing controls?
4. **When does it hurt?** Which concrete change, incident, or operation becomes slow, error-prone, or hard to recover from?
5. **What are costs on both sides?** What does keeping it cost; what effort and risk does fixing it require?
6. **How do we know enough is done?** Which verification criteria must pass?

### 2.1. Recommended Fields

| Field | What to Record |
| --- | --- |
| ID and title | Short name describing consequence; e.g., "Tax formula duplicated between checkout and reporting" |
| Scope | Affected modules/files/APIs/flows |
| Smell or debt type | Duplicate Code, Shotgun Surgery, dependency risk, test gap... |
| Context | Why the current design exists; constraints behind the decision |
| Evidence | PRs, tests, metrics, traces, incidents, or reproduction steps |
| Consequence | Which changes incur extra work, defects, or operational risk |
| Exposure | Change frequency, consumer count, flow criticality |
| Confidence | Certainty of evidence and which parts remain hypotheses |
| Options | Refactor, guardrails, replace, defer, or accept |
| Effort and risk | Range estimate, dependencies, rollout/migration |
| Owner | Person/team accountable for verification and decision |
| Done criteria | Tests, metrics, or behavior required after remediation |
| Review trigger | Revisit date or event forcing early re-evaluation |

Not every project needs a heavyweight debt-management system. An issue tracker with clear fields beats a giant spreadsheet nobody updates.

### 2.2. Separate Facts from Hypotheses

A debt record can include:

- **Fact:** the tax calculation is called from checkout and reporting; two files hold separate formulas.
- **Observation:** across three recent PRs, both files were edited together when rounding changed.
- **Hypothesis:** duplication may cause one consumer to be missed in a future change.
- **Impact scenario:** tax-rate edits require updating two places and risk two reports showing different totals.
- **Unknown:** no data yet on actual incidents or extra hours spent.

Keeping these explicit prevents reviewers from mistaking a hypothesis for a proven incident.

## 3. Gathering Evidence from Code Smells and Context

Never diagnose solely by smell name or line count. Evidence must tie to **behavior, change history, and how the system is used**.

### 3.1. Evidence in Source Code

You can record:

- One method handles multiple task groups with distinct reasons to change.
- One business rule is implemented in multiple locations.
- One module accesses internal fields/repositories of another module directly.
- One class depends on multiple collaborators not serving a unified responsibility.
- One policy change forces edits across multiple unrelated files.
- A piece of code cannot change independently due to cyclic dependencies or shared mutable state.

When noting location, point to specific methods/contracts and describe the affected logic. "This file is too big" is a preliminary signal; "Method A computes fees, writes DB, and emits events; those three parts change for three separate request groups" is verifiable evidence.

### 3.2. Evidence from Git and Work History

Commit/PR history can show:

- Which files or methods are frequently modified together.
- Which request types force a module open.
- Whether PRs routinely touch multiple modules for one duplicated rule.
- Whether review duration or rework rounds increase in a specific area.
- Whether bug fixes cluster around the same policy or boundary.

Read issue/PR contents rather than just counting commits. A file with 30 commits may hold one cohesive responsibility evolving rapidly with product growth. A file with few commits yet holding critical security logic can still carry high risk.

### 3.3. Evidence from Tests

Useful signals:

- Small edits break or force edits to many unrelated tests.
- Testing a pure policy requires booting the entire app or multiple adapters.
- Missing tests for boundary cases that previously caused defects.
- Flaky tests forcing teams to rerun or ignore failures.
- Refactoring cannot complete safely because old behavior cannot be observed.
- Integration tests fail to catch one module reading internal data of another.

Coverage percentage cannot prove a test suite is healthy. Ask **which rules, boundaries, and failure modes** tests protect.

### 3.4. Evidence from Metrics and Operations

Metrics help locate trouble spots:

| Source | Signals to Inspect | Question to Answer |
| --- | --- | --- |
| Static analysis | Cyclomatic complexity, coupling, duplication, dependency cycles | Are areas hard to change or overly coupled? |
| Git analytics | Churn, co-change, files per PR | How far does a single business change spread? |
| CI | Build/test duration, flaky rate, rerun count | Where do design/tests slow feedback? |
| Incident tracker | Defect frequency, severity, repeated failure modes | Has the risk already materialized? |
| Observability | Latency, error rate, retries, timeouts | Is there measurable operational impact? |
| Delivery data | Lead time, review delays, rollbacks | Does this code area slow delivery? |

Metrics are only signals. High complexity by itself does not prove a method needs splitting; inspect branches, invariants, tests, and reasons to change.

## 4. Recording Smells via Concrete Scenarios

Different smells manifest differently. A debt record should explain **the path from structure to consequence**.

| Smell | Observable Finding | Consequence to Verify |
| --- | --- | --- |
| Long Method | One method validates input, calculates price, renders output, and sends notifications | Editing one policy may regress other parts; hard to test independently |
| Large Class | Multiple method/field groups with different owners and change cadences | Multiple teams review one class; unrelated edits cause conflicts |
| Duplicate Code | Same business rule appears in multiple places | Copies may diverge; every edit requires finding and updating all spots |
| Feature Envy | Method reads deeply from another object and makes decisions on its behalf | Rule sits in the wrong place; data-model changes ripple across callers |
| Shotgun Surgery | One small change forces edits across many files/modules | Raises effort, missed-edit risk, and review/test overhead |
| Data Clumps | A group of fields travels together across many methods | Validation and semantics may be duplicated or inconsistent |
| Message Chains | Callers drill deeply through objects to fetch internal data | Consumers couple to internal structure; internal edits propagate |
| Dead Code | Branch or method has no callers per current evidence | Expands code surface to read/test, though careless deletion may break reflection/plugins |

Never write "smell = debt" as an automatic conclusion. A smell may only prompt investigation; the record must state consequences and exposure.

## 5. End-to-End Example: Duplicated Tax Formula

Suppose a commerce system has `CheckoutPricingService` and `RevenueReportBuilder`. Both compute an 8% tax with half-up rounding. A request to change rounding rules must update both.

### 5.1. Illustrative Code Before Handling

```ts
function checkoutTaxMinor(taxableMinor: number): number {
  return Math.floor((taxableMinor * 8 + 50) / 100);
}

function reportTaxMinor(taxableMinor: number): number {
  return Math.floor((taxableMinor * 8 + 50) / 100);
}
```

Both functions look identical, yet that is insufficient to conclude they are a single duplicated policy. Verify:

- Do both share the exact meaning of taxable base?
- Do both share currency/minor units and rounding rules?
- Should reporting reproduce the tax recorded on the finalized order or recalculate under current policy?
- Do both share the same rule version and effective dates?

If reports must display **the tax recorded at transaction time**, calling current policy to recompute can be a domain bug. In that case, the solution may be storing a snapshot of the tax breakdown rather than merely merging two functions.

### 5.2. Sample Debt Record

```yaml
id: DEBT-042
title: Tax formula implemented separately in checkout and reporting
category:
  - Duplicate Code
  - Change Propagation Risk
scope:
  - CheckoutPricingService
  - RevenueReportBuilder
context: >
  The two flows were built at different times. Both currently apply
  8% tax and half-up rounding, yet no published contract confirms they
  must follow the same policy over time.
evidence:
  facts:
    - Both functions currently contain identical tax expressions.
    - The most recent rounding change required editing both files.
  observations:
    - The rounding PR touched both checkout and reporting.
  hypotheses:
    - A future change could miss updating one consumer.
  unknowns:
    - Should reporting recalculate using current policy or read finalized tax snapshots?
impact:
  scenario: >
    When tax or rounding rules change, the two flows may produce
    different totals if one is updated and the other missed.
  consequence:
    - Reports and checkout may fail to reconcile.
    - Reviewers must inspect the same policy in multiple places.
confidence: medium
priority: needs-triage
owner: team-commerce
options:
  - Verify semantics of reporting and transaction snapshots.
  - If same policy: publish shared TaxPolicy and add contract tests.
  - If different semantics: name and test the two rules separately.
acceptance_criteria:
  - Checkout and reporting semantics confirmed by the business owner.
  - Rounding boundary tests protect each contract.
  - Policy changes have one clear point of ownership.
review_trigger:
  - Before the next tax policy change.
```

This is an illustrative record. `confidence: medium` and `priority: needs-triage` indicate insufficient evidence to refactor immediately. A good debt record can end with **a verification question** rather than starting straight with a coding task.

## 6. Describing Consequences via Testable Impact

"Hard-to-maintain code" does not show severity. Write a scenario following this pattern:

**When [change or condition occurs], [who/which flow] must [do what extra work], resulting in [observable cost/risk].**

Examples:

- When Finance updates rounding rules, developers must hunt for the formula across checkout, exports, and reporting; missing one breaks total reconciliation.
- When adding an order status, controller, email handler, and reporting each check their own enum; one consumer may fail to handle the new status.
- When Inventory changes schema, Checkout imports its internal repository and breaks even though the public API did not change.
- When a long method lacks characterization tests, the team cannot tell legacy behavior apart from regressions after extracting policy.

### 6.1. Categorizing Consequences

| Impact Group | Example | Suitable Evidence |
| --- | --- | --- |
| Cost of change | Many files edited, slow reviews | PR history, time tracking |
| Correctness risk | Policy copies diverge | Differential tests, incidents, reconciliation |
| Operational risk | Hard retries/rollbacks, missing idempotency | Traces, logs, incident reports |
| Delivery risk | Slow/flaky builds and tests | CI metrics |
| Security/data risk | Scattered access checks or validation | Security reviews, audits, tests |
| Onboarding risk | Hard to locate owners and processing flows | Onboarding observations, support questions |

### 6.2. State Actual Impact Separately from Potential Impact

Example:

- **Observed:** PR-123 edited two files and required an extra review round to cross-check outputs.
- **Potential:** the next policy edit could miss reporting.

Do not write "caused mismatched reports" without an incident or test proving it. Precise wording builds credibility for the record.

## 7. Estimating Principal and Interest of Technical Debt

The debt metaphor has two components:

- **Principal:** effort needed to address the root cause and verify the solution.
- **Interest:** recurring effort or risk paid while working on the current design.

No universal formula fits all debt. Choose an estimation method matching available team data and state assumptions explicitly.

### 7.1. Estimating Interest via Recurring Effort

Hypothetical example:

- Last quarter saw 6 tax-policy changes.
- Each time, the team spent ~45 extra minutes locating and reconciling two implementations.
- Directly observed overhead is \(6 \times 45 = 270\) minutes, or 4.5 hours per quarter.
- Consolidating the policy and writing tests is estimated at 6 hours.

If a similar pace continues, saved lookup/reconciliation effort offsets 6 hours after roughly \(6 / 0.75 = 8\) changes. This is only a **simple break-even check**: it excludes bug risk, rollout, reviews, upkeep of the new abstraction, and the chance that change frequency drops.

### 7.2. Estimating Interest via Risk

When incident data exists, you can consider:

\[
\text{Expected loss} \approx
\text{Probability of event} \times
\text{Impact if it occurs}
\]

For instance, if history shows a mismatch occurs roughly once in 20 changes and costs 4 hours to investigate/fix, expected effort under a simple model is 0.2 hours per change. This is not a firm forecast; small samples, severity, and operating conditions shift.

For critical risks such as data loss, security exposure, or compliance breaches, never reduce them to hours and weigh them like routine maintenance costs. Mandatory organizational policy/risk tolerance may govern handling.

### 7.3. Express Estimates as Ranges with Assumptions

| Estimate | Example |
| --- | --- |
| Remediation effort | 1–2 developer days, excluding migration |
| Frequency | Roughly 1–3 related PRs/month over the last 3 months |
| Extra effort | 30–60 minutes of cross-checking per PR |
| Confidence | Low because time-tracking data is incomplete |
| Risk | Could miss a consumer; no confirmed incidents yet |

Range estimates are more honest than fabricated point precision. If data is missing, write `unknown` and suggest a lightweight way to measure it.

## 8. Prioritizing Debt: Impact, Exposure, Confidence, and Effort

Do not sort debt solely by line count, complexity, or smell count. Rarely changed code can stay untouched; a short snippet in payments or authentication can merit top priority due to severe consequences.

### 8.1. Four Core Factors

1. **Impact:** if the issue triggers, how severely are customers, data, revenue, operations, or delivery hit?
2. **Exposure:** how frequently is the path executed/modified; how many consumers depend on it?
3. **Confidence:** how strong is the evidence—incidents/measurements or just a hypothesis?
4. **Effort and risk:** what are fix cost, migration, regression risk, and upkeep of a new abstraction?

Add urgency when relevant: deadlines, audits, security obligations, releases, or upcoming product changes.

### 8.2. Qualitative Triage Matrix

| Impact | Exposure | Typically Appropriate Direction |
| --- | --- | --- |
| High | High | Prioritize fixing; define temporary guardrails if full refactoring cannot happen yet |
| High | Low | Evaluate severity and trigger conditions; may require handling under risk policy |
| Low | High | Look for quick wins or incremental fixes if accumulated interest is sizable |
| Low | Low | Monitor, accept, or retire from backlog if no longer relevant |

Low confidence does not mean low impact. It means more data is needed before committing to a large refactoring—unless critical risk demands preventive action.

### 8.3. Scoring Is Only a Discussion Tool

A team can use small rating scales, for instance:

- Impact: 1–5.
- Exposure: 1–5.
- Confidence: 1–3.
- Effort: 1–5.

An illustrative heuristic:

\[
\text{Triage score} =
\frac{\text{Impact} \times \text{Exposure} \times \text{Confidence}}
{\text{Effort}}
\]

Scores are neither probabilities nor quality KPIs. If impact involves data loss, an average score must never bury it behind large effort. Use scores to compare similar debt items; preserve overrides for security, compliance, reliability, and hard deadlines.

### 8.4. WSJF and Cost of Delay

Where Weighted Shortest Job First (WSJF) is used, teams may consider:

\[
\text{WSJF} =
\frac{\text{Cost of Delay}}{\text{Job Size}}
\]

For debt, cost of delay can combine:

- Risk cost of postponing.
- Repeated effort imposed by current structure.
- Product opportunities delayed by difficulty of change.
- Urgency of deadlines or policies.

Skip WSJF when data is too weak or items are incomparable on the same scale. Never turn subjective estimates into mechanical rankings.

## 9. Example Debt Prioritization

Suppose a team has four debt records:

| Debt | Impact | Exposure | Confidence | Effort | Suggested Triage |
| --- | --- | --- | --- | --- | --- |
| Tax formula copied between checkout and reporting | High | High | High | Medium | Prioritize verifying semantics and consolidating if same policy |
| Admin report has a Long Method, rarely changed | Low | Low | Medium | Medium | Monitor; split only when new report work arrives |
| Payment retries lack clear idempotency | Very high | Medium | High | High | Address risk first; add guardrails and recovery design |
| Name-formatting helper duplicated on two internal screens | Low | High | Low | Low | Handle opportunistically when touching code; no separate task yet |

This order is illustrative, not a universal scorecard. Payment retries may take top priority despite high effort due to severe consequences of duplicate charges or inconsistent state. The formatting helper may be a quick win, yet should not displace higher risks simply for being easy.

### 9.1. Prioritize by Timing of Change

Debt that is not worth fixing today can become priority when:

- An upcoming feature edits that exact code area.
- A new API consumer is onboarded.
- A library or runtime nears end-of-life.
- A data migration is upcoming.
- Recurring incidents or audit findings appear.

When preparing to build a feature in an indebted area, consider **pay as you touch**: fix the debt directly obstructing the feature if scope and risk stay controlled. Avoid using it as an excuse to refactor the whole system.

## 10. Choose the Right Remediation, Not Default Big Refactoring

A debt record can lead to multiple remedies. Pick the option that removes the root cause or lowers exposure at reasonable cost.

| Action | When Appropriate | Example |
| --- | --- | --- |
| Refactor | Structure causes recurring cost, behavior must hold, and boundaries are clear enough | Extract `TaxPolicy`, Move Method |
| Add tests/characterization | Main risk is missing knowledge or inability to verify behavior | Capture rounding and error contracts before splitting |
| Guardrail | Cannot refactor yet, yet can stop debt from spreading | Architecture test forbidding internal imports |
| Encapsulate | Consumers depend on details likely to change | Replace direct repository access with public API |
| Replace/upgrade | Debt comes from outdated dependencies or platforms | Upgrade EOL library under a migration plan |
| Simplify/remove | Code or abstraction is unused | Delete dead path after verifying entrypoints |
| Accept/defer | Low interest, low exposure, or remediation cost unjustified now | Record owner and review trigger |

### 10.1. When Does Extract Class Add Value?

If a class holds multiple method groups with independent reasons to change, tests, and clear boundaries, Extract Class can lower change coupling. Yet if methods jointly protect one invariant, splitting can add coordination and state passing.

A debt record should describe **responsibility groups and painful changes**, not merely "class has 40 methods."

### 10.2. When to Consolidate Duplicate Code?

Merge only when snippets represent the same policy/meaning and must evolve together. Two similar-looking snippets in different bounded contexts or semantics may belong apart.

Merging purely on syntactic similarity creates coupling through a shared abstraction. Document evidence that they share ownership and change reasons.

### 10.3. When Is Adding Tests the First Repayment Step?

If the team does not know legacy behavior well, jumping straight to Extract Method or Move Method raises risk. Characterization tests reduce uncertainty. Here, **investing in verifiability** is the first debt-repayment step before structural edits.

### 10.4. When Is a Guardrail Enough?

If a module already exposes a public API yet developers occasionally import internal paths, an architecture test stops new debt. Guardrails do not fix existing violations; open a separate migration record for existing ones if they cause impact.

## 11. Breaking Debt Repayment into Verifiable Steps

A task like "refactor all of OrderService" is usually too large to estimate and review. Split by behavior or boundary:

1. Add characterization tests for quoting, validation, and side effects.
2. Verify whether reporting uses tax snapshots or current policy.
3. Publish a `TaxPolicy` if semantics are genuinely shared.
4. Migrate one consumer to the new policy.
5. Migrate remaining consumers and delete duplicated implementations.
6. Add architecture/contract tests to prevent duplication from returning.
7. Re-measure change effort and edit scope in subsequent PRs.

Each step should be independently reviewable and rollback-safe as appropriate. If migration touches persisted data or API compatibility, include separate plans for backfills, dual-read/write, versioning, or rollbacks.

### 11.1. Definition of Done for a Debt Item

Never write just "code refactored." Completion criteria can include:

- Business owner confirmed semantics.
- Tests cover boundary and failure cases.
- Consumers depend solely on public contracts.
- No copies remain of the policy confirmed as single.
- CI enforces guardrails against specific forbidden imports/duplication where appropriate.
- Observed change impact or effort re-measured.
- Docs/records updated and owner aware of the new state.

## 12. Managing a Debt Register Without Extra Bureaucracy

A debt register lists debt items documented thoroughly enough to support decisions. It should not become a dumping ground for every TODO.

### 12.1. Owners and Review Triggers

Every item needs:

- An owner accountable for keeping the record accurate (not necessarily writing all the code).
- A clear revisit date or trigger.
- Links to PRs/incidents/tests/metrics providing evidence.
- Status: newly discovered, needs verification, prioritized, in progress, temporarily accepted, completed, or obsolete.

When debt is temporarily accepted, record **the condition that invalidates that decision**—e.g., "review before adding a third consumer" or "revisit when tax policy work begins." Review dates prevent records from lingering endlessly after everyone forgets why.

### 12.2. Status Does Not Replace Evidence

A ticket labeled P1 without a scenario or evidence remains hard to review. Conversely, a well-evidenced record marked `needs-triage` can be a very helpful note.

### 12.3. Periodic Debt Register Grooming

At each review:

- Merge records sharing a root cause while preserving distinct impact scenarios.
- Split overly broad records into items with independent owners/acceptance criteria.
- Close resolved items with verifying evidence.
- Retire obsolete items after verifying callers and runtime paths.
- Update exposure when product priorities or change frequency shift.
- Do not keep "refactor for cleanliness" tasks simply because they are old.

## 13. When Should Debt Be Accepted or Deferred?

Not all debt must be repaid right away. Acceptance makes sense when:

- Exposure is low and no changes are planned in that area.
- Remediation cost exceeds reasonable interest over remaining lifetime.
- A replacement solution will soon retire the old module.
- Evidence is insufficient to pick the right abstraction.
- A critical deadline applies and temporary guardrails contain risk.

Deferral decisions must still state:

1. **Rationale for deferring:** e.g., single consumer, zero incidents, stable code area.
2. **Residual risk:** what could still go wrong?
3. **Controls:** tests, monitoring, code ownership, or change restrictions.
4. **Review trigger:** which change, incident, or date prompts re-evaluation?
5. **Approver:** who holds authority within product/engineering scope?

### 13.1. Do Not Use "Acceptance" to Bypass Mandatory Risks

Security vulnerabilities, data-loss risks, compliance violations, or severe outage risks may require mandatory remediation under organizational policy. They cannot be down-ranked simply because a heuristic effort/impact score looks low. Escalate through the risk-owner process when required.

## 14. Common Mistakes When Recording and Prioritizing Debt

### 14.1. Naming Only the Smell

"Long Method in OrderService" states no consequence. Record the method, responsibility groups, affected changes, and evidence.

### 14.2. Treating Metrics as Automatic Conclusions

Complexity, LOC, churn, or duplication percentages are only signals. Check context, tests, owners, and semantics.

### 14.3. Prioritizing by Line Count

A rarely changed 1,000-line class can carry less risk than a 15-line function handling payment authorization. Prioritize by consequence and exposure.

### 14.4. Fabricating Interest Hours Without Sources

Without time tracking, never assert "every PR wastes 3 hours." Use range estimates, ask implementers, and raise confidence through observation.

### 14.5. Packing Multiple Smells into One Huge Ticket

"Refactor all of commerce" has no clear owner or acceptance criteria. Split by root cause and verifiable boundaries.

### 14.6. Recording Principal Without Interest

A 3-day refactoring estimate fails to say why it matters. Record recurring costs/risks if left untouched and when repayment pays off.

### 14.7. Recording Interest Without Cost of Change

A recurring pain may be worth fixing, yet if the fix needs major migration and introduces new coupling, record cost and rollout risk too.

### 14.8. Assuming All Duplication Is One Policy

Two syntactically identical blocks can belong to distinct domains. Verify meaning, owner, timing, and invariants before merging.

### 14.9. Refactoring Before Understanding Behavior

Lacking characterization tests or contract evidence risks silently altering behavior. Reduce uncertainty first whenever behavior matters.

### 14.10. Missing Acceptance Criteria

Tasks get closed just because code changed, even when duplicate policies remain or boundary tests are missing. Write measurable done criteria.

### 14.11. Missing Owner or Review Date

A debt register quickly turns into a ticket graveyard. Every record needs a steward and a revisit trigger.

### 14.12. Creating Abstractions That Spawn New Debt

A `CommonManager` or forwarding interface can raise coupling. Evaluate total post-change cost, not just lines removed.

### 14.13. Failing to Measure After Remediation

If the goal was cutting change propagation, verify whether subsequent PRs touch fewer files/review rounds. If reliability was the goal, track matching incident/error rates.

### 14.14. Keeping Obsolete Records Alive

Deleted or replaced modules make old debt items worthless. Check callers and runtime paths and close them instead of letting the backlog bloat.

## 15. Case Exercises: From Observation to Prioritization Decision

### Scenario A — Long but Stable Method

A 180-line method in an internal export tool has barely changed in two years. It has complete output tests and serves a format frozen from further development.

**Question:** Should Extract Method be prioritized solely because it is a Long Method?

Hint: there is no evidence of significant interest. Note the smell if helpful, check replacement plans, and consider accepting/closing if the module is retiring soon. Never let LOC dictate priority.

### Scenario B — Duplicated Policy in a Critical Flow

Checkout and reporting hold two tax formulas. Three recent PRs edited both; a reconciliation test caught rounding divergence.

**Question:** What evidence and criteria should the debt record add?

Hint: verify semantics/tax snapshots, cite PR and test evidence, and state report-checkout mismatch impact. Acceptance criteria need one clear policy owner and tests for all consumers. Do not merge the functions before confirming they share semantics.

### Scenario C — Large Class in a Low-Exposure Area

A large class in an admin tool has multiple method groups yet only two internal users and no planned features.

**Question:** Can it be deferred?

Hint: yes, if impact/exposure are low and no mandatory risks apply. Record owner, residual risk, and a review trigger when new workflows or ownership changes occur.

### Scenario D — Payment Retries Lacking Idempotency

A payment retry endpoint can resend requests after timeouts. No incidents are confirmed yet, though the provider does not guarantee deduplicating requests.

**Question:** Does low incident confidence mean low priority?

Hint: no. Potential impact is very high. Verify provider contracts, add idempotency/guardrails, and test retries; handle under risk policy rather than an average heuristic score.

### Scenario E — Feature Envy in a Method

`OrderFormatter` reads 12 fields of `Order` to derive delivery status. However, the formatter uses those fields solely for display and owns no state transitions.

**Question:** Should Move Method put it into `Order` right away?

Hint: not necessarily. Distinguish presentation logic from domain policy. If strictly formatting, the formatter may be the right owner; if enforcing invariants/states, move policy to the domain owner. Record debt by semantics, not field counts read.

### Scenario F — Shotgun Surgery from a Schema Contract

Adding a required field to an event edits the producer, two consumers, and contract tests. No internal imports exist.

**Question:** Is this debt that must be eliminated?

Hint: not automatically. A public contract update legitimately propagates to valid consumers. Record debt only if versioning, compatibility, or ownership makes changes harder to control than necessary.

### Scenario G — Test Gaps Making Refactoring Risky

A Long Method handles refunds with side effects to DB and payment provider. Rollback and duplicate-request tests do not exist.

**Question:** Must Extract Class be the first step?

Hint: usually document failure modes, characterization/contract tests in a sandbox, and idempotency first. Testability and behavioral evidence are part of the debt; refactor structure once contracts are understood.

### Scenario H — Duplication Across Two Bounded Contexts

Two modules share a `normalizeAddress` function, yet one processes shipping addresses and the other processes billing addresses under different legal rules.

**Question:** Should they be merged into a shared utility?

Hint: only if semantics truly match and ownership is shared. If contexts or lifecycles differ, keeping them separate can be right despite identical code.

### Scenario I — Debt Repaid Yet Ticket Still Open

A PR moved the policy, deleted duplicates, and added contract tests. Yet the debt ticket remains `in progress`.

**Question:** What must be checked before closing?

Hint: verify against acceptance criteria, test evidence, consumer migration, and guardrails. If met, link PR/tests, update status, and close. No need to keep tickets open reminding about deleted legacy code.

### Scenario J — High-Effort Debt in a Retiring Module

A module has many smells and weak tests, yet product decided to retire it in two months. Only one minor maintenance change remains.

**Question:** Should a comprehensive refactoring be funded?

Hint: usually no. Assess risk of the final edit, add minimal tests/guardrails, and focus on retirement. Document deferral with the retirement date/trigger.

### Scenario K — Bad Metrics While the Team Sees No Issues

Static analysis reports high complexity, yet the module has a stable contract, strong tests, and rare changes.

**Question:** Are the metrics wrong?

Hint: metrics measure one structural property, not total risk. Keep findings as signals; without impact/exposure, do not open refactoring tasks just to polish dashboards.

### Scenario L — Quick-Win Refactoring That Failed to Cut Interest

The team split one large class into five small classes, yet every change still edits all five because they share mutable context and the same policy.

**Question:** Why wasn't the debt paid off?

Hint: LOC/class size dropped while change coupling stayed high. Re-examine ownership, invariants, and dependencies; acceptance criteria should measure change scope or boundary tests, not class count.

## 16. Review Checklist: Does the Debt Record Have Sufficient Evidence and Consequences?

### A. Identification and Context

- Does the record name a specific code smell or debt category?
- Are location, modules, callers, and owners of relevant policies/data stated?
- Does it distinguish smells, bugs, and accepted trade-offs?
- Are original decision context and remaining constraints captured?

### B. Evidence

- Can facts be verified from code, tests, PRs, metrics, or incidents?
- Are observations separated from hypotheses and unknowns?
- Was change history read for substance rather than just commit/file counts?
- Does test evidence cite specific behaviors or failure modes?
- Are metrics treated as signals rather than automatic conclusions?

### C. Consequences and Costs

- Is there a concrete scenario showing who is affected and when?
- Is observed impact separated from potential risk?
- Are remediation principal/effort and status-quo interest estimated separately?
- Do estimates include ranges, data sources, and confidence?
- Are security/data-loss/compliance risks handled per mandatory policy?

### D. Prioritization and Options

- Are impact, exposure, confidence, urgency, and effort weighed?
- Were pay-as-you-touch or guardrails considered when refactoring is not feasible yet?
- Do options address root causes instead of mere renaming/file splitting?
- Was risk of introducing new abstractions, coupling, or migration debt evaluated?
- Do defer/accept decisions have an owner and revisit trigger?

### E. Completion and Maintenance

- Do acceptance criteria specify verifiable tests/metrics/behaviors?
- Are test baselines and preserved behaviors protected?
- Are consumer migrations and removal of old implementations confirmed?
- Does post-remediation evidence confirm interest or risk decreased?
- Is the debt register updated with owners and pruned of obsolete records?

**Key takeaway:** Technical debt can only be prioritized well when the team documents **concrete evidence and consequences**. Code smells point to where to investigate; history, tests, metrics, and context show whether the issue truly creates cost or risk. Separate knowns, hypotheses, and unknowns; estimate both principal and interest; pick actions by impact and exposure; and define criteria proving the debt actually fell. The goal is investing in changes that make the system safer and easier to evolve—not erasing every sign of imperfect code.
