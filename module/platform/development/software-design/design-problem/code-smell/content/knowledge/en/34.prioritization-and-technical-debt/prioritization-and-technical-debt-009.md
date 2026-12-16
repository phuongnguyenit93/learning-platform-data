# Tracking Effectiveness Through Real Change Work After Remediation

A team just refactored its shipping-fee module because the same free-shipping rule was duplicated across three checkout flows. Class count dropped, directory layout looked tidier, and static analysis reports improved. Yet two months later, when adding a new shipping zone, engineers still searched multiple places, edited several branches, and asked a veteran familiar with the old system to explain the fee calculation order. Refactoring altered code appearance without proving maintenance actually got easier.

Another team tracked each change request before and after refactoring. They compared completion times for similar requests, modules needing comprehension/edits, review rounds, regressions, and rework. Across several real changes, adding a shipping zone became concentrated in one policy, tests verified contracts clearly, and follow-up fixes dropped. The team had evidence to decide whether to invest further or stop.

**"Tracking Effectiveness Through Real Change Work After Remediation"** belongs to the **Prioritization and Technical Debt** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches identifying code smells—*Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*—to expose responsibility and maintainability risks, then verifying with context, tests, and metrics before selecting suitable refactorings.

**After this lesson**, learners can establish pre-refactoring baselines; track real post-refactoring changes; pick metrics reflecting effort, change surface, rework, and regressions; compare equivalent requests; identify confounding factors; and use outcomes to decide whether to continue, adjust, or stop investing in a technical debt area.

## 1. Why Measure Real Change Work?

Refactoring aims to make the next change safer and less costly. Therefore, the central question is not "are there fewer lines after refactoring?" but:

- When a new requirement arrives, how long do engineers take to understand and complete it?
- How many parts of the system must be read, edited, or verified?
- How many people or teams must get involved to explain and review?
- Is rework needed due to missed callers, rules, or side effects?
- Do changes trigger regressions, rollbacks, hotfixes, or incidents?
- Does subsequent work land cleanly in the proper responsibility owner?

Refactoring is valuable when it **cuts cost and risk for likely future changes** while preserving behavior. Not every change gets faster: an infrequent edit might take extra steps because policy checks grew stricter. Look at both efficiency gains and quality-assurance costs.

### Do Not Use Code Appearance as a Proxy for Results

These signals can aid investigation yet never prove better maintainability by themselves:

- Fewer lines of code.
- More or fewer classes/methods.
- Files touched in the refactoring commit.
- Complexity score of a single method.
- Higher test count.
- Tickets closed in a sprint.

For example, splitting an 800-line class into 20 small classes shrinks individual files while raising dependency wiring and places to read. Adding tests may raise test counts without checking risky behaviors. Measure **the work of people making changes**, not just the shape of artifacts.

## 2. Unit of Measurement: An Observable Change Request

To compare before and after, define a work unit with clear inputs and outputs. Examples:

- Adding a new shipping zone.
- Adjusting the free-shipping threshold.
- Changing a customer-tier discount rate.
- Adding an order status.
- Updating tax calculation for one transaction type.
- Adding a payment provider.
- Fixing a bug caused by inconsistent rule application.

Each unit should link to an issue/ticket, pull request, commits, test runs, and incidents/hotfixes if any. Avoid bundling a multi-goal major upgrade into one observation, because you cannot isolate what caused any difference.

### Defining Start and End Points

A pragmatic definition:

- **Start:** when the engineer begins investigating or implementing the change, logged in the issue/engineering log.
- **End:** when the change merges with all mandatory checks passing.
- **Elapsed time:** calendar time from start to finish, including review/CI waits.
- **Active effort:** time actually spent reading, coding, testing, reviewing, and fixing.
- **Waiting time:** time spent waiting on reviewers, pipelines, product decisions, or external dependencies.

These three durations answer different questions. Elapsed time reflects delivery speed through the pipeline; active effort reflects engineering work; waiting time exposes workflow bottlenecks. Never collapse them into one number.

## 3. Establishing a Baseline Before Refactoring

A baseline is a methodical snapshot of how work flowed prior to architectural changes. If measurement starts only afterward, you cannot know what improved or worsened relative to before.

### 3.1. Pick a Relevant Scope

To evaluate refactoring a shipping-policy module, select requests that genuinely modify shipping rules. Do not lump every checkout, logging, UI, and database migration ticket together just because they share a repository.

Record clearly:

- Module or capability addressed.
- Observed code smells and risks.
- Expected types of changes.
- Engineering teams and dependencies involved.
- Time window of baseline collection.
- Criteria for treating a request as comparable.

### 3.2. Collect Completed Changes

Gather several recent changes of the same work category. For each change, record:

| Data Field | Meaning |
| --- | --- |
| Change ID | Issue or PR identifier. |
| Change type | E.g., add policy, update rule, add caller, swap adapter. |
| Complexity/context | Scope, rule count, external dependencies, unknowns. |
| Start/end | Investigation start and merge timestamps. |
| Active effort | Time engineers spent actively working, if trackable. |
| Change surface | Modules, boundaries, or policies read/edited/verified. |
| Review | Rounds of substantive design/code/test feedback (excluding minor nits). |
| Rework | Extra work from missed cases or misunderstood requirements. |
| Regression | Defects discovered post-merge linked to the change. |
| Evidence | PRs, tests, incidents, follow-up tickets, or review notes. |

If historical data lacks active effort, never infer it from commit counts. Start recording active effort moving forward and rely on clearly defined elapsed time for past history.

### 3.3. A Baseline Is Not One Outlier Ticket

An urgent hotfix, huge migration, or newly onboarded engineer can skew measurements sharply. Gather multiple observations and annotate outliers. Medians usually outperform means when distributions have long tails; still keep min/max or percentiles so tails stay visible.

## 4. Metrics Worth Tracking

Do not track every possible metric. Pick a small set tied directly to the problems refactoring aimed to solve.

| Metric | How to Read It | Caution |
| --- | --- | --- |
| **Time to change** | Duration from starting work to merge. | Separate elapsed, active, and waiting time. |
| **Active engineering effort** | Effort spent reading, coding, testing, and fixing. | Record consistently; do not fake precision if estimated. |
| **Change surface** | Modules/boundaries needing comprehension, edits, or checks. | Do not count files blindly; one file can hold multiple responsibilities. |
| **Review rounds** | Feedback cycles requesting design/code/test changes. | Style or wording comments are not rework. |
| **Rework effort** | Redo work from missed spots, wrong assumptions, or misunderstood impact. | Separate rework from legitimate newly added requirements. |
| **Change failure rate** | Share of changes causing rollbacks, hotfixes, or incidents. | Define observation window and causal link clearly. |
| **Escaped defects** | Bugs linked to the change found post-merge or by users. | Detection depends on monitoring and test coverage. |
| **Follow-up fixes** | Patch PRs/tickets compensating for the same change. | Could reflect new discoveries or new scope; classify carefully. |
| **Co-change spread** | Modules forced to change together for one request type. | Co-change is a signal, not automatic proof of wrong boundaries. |
| **Onboarding/explanation effort** | Time needed for others to explain or assist completion. | Log qualitatively; avoid turning into personal grading. |

### 4.1. Time to Change

Measure real completion time, never story points as a proxy. Story points are internal planning aids that vary across teams and are not universal effort units.

You can report:
- Median elapsed days.
- Median active hours.
- Median waiting hours.
- P75 elapsed time to see the slower tail of requests.

### 4.2. Change Surface

Do not merely count touched files. One PR may alter 15 generated or snapshot files for a single business decision. Another PR edits two files yet requires understanding three policies and four callers.

Record two dimensions:

1. **Implementation surface:** modules/boundaries actually edited.
2. **Understanding/verification surface:** modules, callers, rules, and side effects read or checked for confidence.

For instance, after consolidating rules into `ShippingPolicy`, adding a zone might edit only policy config and tests. Callers still need verification, yet no longer re-implement the rule.

### 4.3. Rework

Rework is follow-up work fixing a change already considered done due to gaps in understanding, implementation, tests, or review. Examples:

- Patching a forgotten caller.
- Fixing a rule in a second checkout flow that diverged from the edited one.
- Fixing a regression from altered fee calculation order.
- Adding compatibility or migration skipped in the initial PR.

Do not count every subsequent change as rework. If product adds a new requirement after PR completion, that is new scope; if the initial PR misread acceptance criteria, that is rework.

### 4.4. Change Failures and Escaped Defects

A change may merge fast yet trigger a hotfix or incident afterward. Track related incidents over a consistent window, such as 14 or 30 days depending on product detection speed. That window is a team measurement choice, not a rigid rule.

Define explicitly:
- What counts as a failure: rollback, emergency hotfix, incident, or production bugfix?
- How are incidents linked to PRs/changes?
- If an incident stems from multiple changes, how is it attributed?
- Do pre-production bugs count as escaped defects?

## 5. Comparing Before and After Using Equivalent Changes

This is the most critical step. If the baseline contains simple tickets while the post-refactoring period contains major migrations, direct comparison misleads.

### 5.1. Group by Change Type

Comparison examples:

| Change Group | Before Refactoring | After Refactoring |
| --- | --- | --- |
| Add shipping zone | Tickets adding zone/fee rules | Tickets adding zone/fee rules |
| Adjust free-shipping threshold | Tickets changing thresholds | Tickets changing thresholds |
| Add new caller | Tickets integrating a new use case | Tickets integrating a new use case |
| Fix inconsistent-rule bugs | Tickets fixing multi-flow fee bugs | Tickets fixing multi-flow fee bugs |

Never compare a ticket changing a constant against a ticket altering a payment provider's contract.

### 5.2. Match Complexity and Context

Beyond work type, note:
- Number of rules and edge cases.
- External systems requiring integration.
- Whether schema/API/event contracts changed.
- Clarity of acceptance criteria.
- Engineer familiarity with the module.
- Concurrent changes to frameworks, CI, or review processes.

No complex statistical model is required for every team. The goal is avoiding comparing apples to oranges and crediting refactoring with the whole gap.

### 5.3. When Equivalent Groups Are Unavailable

Document limitations clearly and triangulate across multiple evidence sources:
- Fresh real changes.
- Tests and change surface.
- Implementer feedback.
- Bug and follow-up history.
- Observations from consumer teams.

You can pilot on one small capability to gather baseline data before scaling up. Never invent "before refactoring" figures from memory when data is absent.

## 6. Worked Example: `ShippingPolicy` Module

Suppose prior to refactoring, free-shipping rules and zone rate tables were duplicated across three checkout flows. The team extracted a shared policy, added contract tests, and updated callers.

The table below shows **hypothetical data illustrating how to read results**, not measurements from a real repository. The team matched five equivalent requests adding or adjusting shipping rules.

| Change ID | Before: elapsed days | After: elapsed days | Before: review rounds | After: review rounds |
| --- | ---: | ---: | ---: | ---: |
| SH-01 | 4 | 3 | 3 | 2 |
| SH-02 | 5 | 3 | 2 | 1 |
| SH-03 | 7 | 4 | 4 | 2 |
| SH-04 | 6 | 4 | 3 | 2 |
| SH-05 | 9 | 5 | 3 | 1 |

Pre-refactoring medians:
- Elapsed days: median of 4, 5, 6, 7, 9 is **6 days**.
- Review rounds: median of 2, 3, 3, 3, 4 is **3 rounds**.

Post-refactoring medians:
- Elapsed days: median of 3, 3, 4, 4, 5 is **4 days**.
- Review rounds: median of 1, 1, 2, 2, 2 is **2 rounds**.

In this hypothetical sample, median elapsed days fell from 6 to 4 (roughly a one-third reduction); median review rounds dropped from 3 to 2. That is an encouraging signal, yet does not prove refactoring was the sole cause. Examine change surface, active effort, regressions, and contextual factors before concluding.

### 6.1. Do Not Stop at Duration

Suppose the team also tracked:

| Metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Median modules edited | 3 | 1 | Rules are more centralized. |
| Median modules verified | 5 | 3 | Consumers still checked, yet comprehension scope shrank. |
| Related follow-up fixes | 4 | 1 | Fewer compensatory fixes in observed sample. |
| Related regressions | 2 | 1 | Possible improvement signal, yet sample too small for firm claims. |
| Median active effort | 10 hours | 8 hours | Active work fell in this sample. |

Small numbers like these support forming hypotheses and continuing observation—not claiming a permanent percentage improvement for all shipping changes.

## 7. Computing Change Failure Rate and Rework Rate

Suppose in one period a team completes 20 changes in a capability, and 3 require rollbacks or hotfixes due to related regressions. The sample's change failure rate is:

\[
\text{Change failure rate} = \frac{3}{20} \times 100\% = 15\%
\]

After refactoring, the team observes 18 equivalent changes, with 1 causing a hotfix:

\[
\text{Change failure rate} = \frac{1}{18} \times 100\% \approx 5.6\%
\]

These are descriptive rates for two samples. Before attributing improvement, check:
- Were observation windows identical?
- Were risk profiles of the changes comparable?
- Did monitoring, test coverage, or release processes change?
- Were any incidents caught without being linked to a PR?
- Were any changes excluded from either sample?

Rework rate can be defined two ways:
- Share of changes having at least one follow-up fix due to gaps in the original change.
- Total rework active effort divided by total active effort across all changes.

Pick one definition and keep it consistent. Never change formulas mid-stream just to make numbers look better.

## 8. Mapping Change Surface by Responsibility

When assessing code smells, file counts often fall short. Map the responsibilities and consumers tied to one request.

Example before refactoring:

~~~mermaid
flowchart TD
    A["Request: add new zone"] --> B["Checkout API"]
    A --> C["Mobile checkout"]
    A --> D["Renewal job"]
    B --> E["Separate free-shipping rule"]
    C --> F["Separate free-shipping rule"]
    D --> G["Separate free-shipping rule"]
    E --> H["Checkout tests"]
    F --> I["Mobile tests"]
    G --> J["Renewal tests"]
~~~

After refactoring:

~~~mermaid
flowchart TD
    A["Request: add new zone"] --> B["ShippingPolicy"]
    B --> C["Checkout API"]
    B --> D["Mobile checkout"]
    B --> E["Renewal job"]
    B --> F["Policy contract tests"]
    C --> G["Integration tests"]
    D --> H["Integration tests"]
    E --> I["Integration tests"]
~~~

The diagrams illustrate shifts in ownership. Callers still need integration tests; sharing a policy does not skip verifying individual workflows. What matters is measuring how many places must **re-implement the decision**, how many places must be understood internally, and which contracts need checking.

### Distinguish Three Surfaces

- **Change surface:** where edits must actually land.
- **Verification surface:** where tests or reviews must confirm no breakage.
- **Knowledge surface:** where engineers must read to understand the decision.

Good refactoring can shrink change surface and knowledge surface while keeping verification surface wide enough. If edited files drop while production bugs rise, that is not an improvement.

## 9. Linking Metrics to Code Smells

Different smells call for different metrics. Pick metrics matching the mechanism generating overhead.

| Code Smell | Risk in Change Work | Evidence to Monitor |
| --- | --- | --- |
| **Long Method** | Small edits force reading many branches; easy to miss side effects. | Active effort to understand method, review rounds, branch-related regressions, test setup. |
| **Large Class** | Multiple reasons to change collide in one place, causing conflicts and hard reviews. | Change-type diversity, co-change, ownership spread, regressions/follow-ups. |
| **Duplicate Code** | Same rule edited in multiple spots, easy to update inconsistently or miss. | Implementations edited per change, follow-up fixes, divergent caller behavior. |
| **Feature Envy** | Changing behavior requires reading/modifying another object's data, raising coupling. | Dependency/call surface, modules touched, review explanations, co-change. |
| **Shotgun Surgery** | One small requirement forces editing many modules and PRs. | Change surface, PRs/modules involved, elapsed/active effort, missed updates. |

Columns are guidance, not rigid rules. A Large Class may cause little overhead if stable with clear ownership; a tiny class can cause Shotgun Surgery if policy is fragmented.

## 10. Designing a Change Log Schema

A change record can look like:

~~~yaml
change_id: SH-021
capability: shipping-policy
change_type: add_delivery_zone
phase: after_refactor
scope:
  rules_changed: 1
  external_dependencies: 0
  contract_changes: false
timing:
  started_at: "2026-04-03T09:00:00Z"
  merged_at: "2026-04-04T15:00:00Z"
  active_effort_hours: 5.5
  waiting_hours: 18
surface:
  modules_changed:
    - shipping-policy
  modules_verified:
    - shipping-policy
    - checkout-api
    - mobile-checkout
    - renewal-worker
review:
  substantive_rounds: 2
rework:
  follow_up_fixes: 0
  effort_hours: 0
quality:
  escaped_defects: 0
  rollback_or_hotfix: false
evidence:
  issue: SH-021
  pull_request: PR-1842
  test_run: CI-9921
notes:
  - "Rule added to shared policy configuration"
  - "Consumer integration tests passed"
~~~

This is an illustrative schema. Timestamps, IDs, and numbers are hypothetical rather than real events. Store it in an issue tracker, spreadsheet, or warehouse as long as teams can trace sources.

### Avoid Heavy Manual Data-Entry Burden

Do not force engineers to fill dozens of fields on every PR. Automate available signals such as:
- Issue IDs and PR IDs.
- Creation, review, and merge timestamps.
- Files/modules changed.
- CI results.
- Linked rollbacks/hotfixes/incidents.

Enter manually only what tools cannot know: change type, complexity level, active effort if tracked, rework causes, and modules requiring comprehension. Start with just a few fields needed to answer your questions, expanding only when warranted.

## 11. Computing Metrics Consistently

A small summary script can compute medians and rates. The TypeScript example below illustrates summarizing normalized change records:

~~~ts
type ChangeRecord = Readonly<{
  elapsedDays: number;
  activeHours: number;
  reviewRounds: number;
  followUpFixes: number;
  changeFailed: boolean;
}>;

function median(values: readonly number[]): number | null {
  if (values.length === 0) return null;

  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);

  return sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function summarize(records: readonly ChangeRecord[]) {
  if (records.length === 0) {
    return null;
  }

  const failures = records.filter((item) => item.changeFailed).length;
  const followUps = records.reduce(
    (sum, item) => sum + item.followUpFixes,
    0
  );

  return {
    sampleSize: records.length,
    medianElapsedDays: median(records.map((item) => item.elapsedDays)),
    medianActiveHours: median(records.map((item) => item.activeHours)),
    medianReviewRounds: median(records.map((item) => item.reviewRounds)),
    followUpFixes: followUps,
    changeFailureRate: failures / records.length,
  };
}
~~~

This function merely aggregates numbers. It does not ensure group equivalence, diagnose incident causes, or replace data review. Always filter by capability, change type, complexity, and phase before comparing.

### Data Hygiene Rules

- Never mix hours and days.
- Never replace `null` with `0` for unrecorded fields.
- Never count unmerged tickets as completed changes.
- Never double-count one incident linked across multiple PRs.
- Always display sample size and time window alongside results.
- Document metric definitions so everyone computes identically.

## 12. Confounding Factors When Evaluating Effectiveness

Change duration can fall due to refactoring, yet can also drop because:
- Engineers became more familiar with the module.
- Acceptance criteria got clearer.
- Reviewers responded faster.
- CI got faster or test suites were optimized.
- External dependencies dropped.
- Changes were sliced smaller.
- Better tooling or documentation arrived.

Conversely, duration can rise despite helpful refactoring because:
- Later requests carried higher complexity.
- The team added tests for previously uncovered edge cases.
- New policies required migrations or compatibility layers.
- A production incident interrupted work.
- New engineers took over the module.

### Handling Confounding Factors

1. Log changes to team composition, tooling, CI, and workflows.
2. Pair changes of matching type and complexity.
3. Report active effort separately from waiting time.
4. Keep outliers and explain them—never delete them just to polish metrics.
5. Compare across multiple periods when change frequency is low.
6. Pair quantitative metrics with reviews and incident evidence.
7. Use cautious phrasing: "coincides with," "suggests," "insufficient data to conclude."

When feasible, roll out capability by capability and watch a comparable unrefactored area as a reference. Still, never delay critical bug fixes merely to run an experiment.

## 13. Read Outcomes as a Matrix, Not a Single Score

Post-refactoring examples:

| Observation | Possible Meaning | Next Action |
| --- | --- | --- |
| Duration drops, rework drops, regressions flat | Favorable signal of effectiveness. | Keep observing similar changes. |
| Duration drops yet regressions rise | Speed may have come at the expense of checks. | Review tests, verification surface, and quality gates. |
| Duration rises yet rework drops sharply | May reflect thorough upfront verification preventing patches. | Separate active/waiting time and monitor longer-term gains. |
| Edited modules drop yet verified modules stay flat | Ownership improved, yet consumers still require testing. | Keep integration tests; do not shrink checks blindly. |
| Review rounds drop yet active effort rises | Reviews smoothed out while implementation got tougher. | Analyze work types and complexity. |
| No meaningful difference | Refactoring missed the real bottleneck or sample is too small. | Ask engineers and inspect actual change surface. |

Do not collapse metrics into one composite score without clear rationale and weights. A composite score can hide faster merges accompanied by rising critical bugs.

## 14. Periodic Effectiveness Tracking

A lightweight loop can run like this:

~~~mermaid
flowchart TD
    A["Pick code smell and capability"] --> B["Define change types"]
    B --> C["Collect pre-refactoring baseline"]
    C --> D["Refactor while preserving behavior"]
    D --> E["Log subsequent real changes"]
    E --> F["Group equivalent requests"]
    F --> G["Compare effort, surface, rework, and quality"]
    G --> H{"Evidence of improvement?"}
    H -- "Yes" --> I["Keep monitoring and expand selectively"]
    H -- "Unclear" --> J["Collect more samples or inspect bottlenecks"]
    H -- "No" --> K["Adjust boundaries or stop investing"]
    I --> E
    J --> E
~~~

### Review Cadence

- **After each change:** link issue, PR, tests, and follow-ups.
- **In regular team reviews:** inspect similar changes, resulting bugs, and places needing patches.
- **After enough observations:** evaluate trends and decide whether to invest further.
- **When an incident occurs:** update the change record and see whether refactoring helped contain or recover from it.

Do not set rigid rules like "must improve in two weeks." If a capability changes only once per month, a longer horizon is needed. Sample counts and review cadence must fit real change frequency.

## 15. Prioritizing Technical Debt by Cost of Change

Tracking effectiveness helps decide which debt deserves investment next. A simple framing:

\[
\text{Expected maintenance cost}
= \text{change frequency}
\times \text{average effort per change}
\]

You can add defect probability and impact:

\[
\text{Risk-adjusted cost}
= \text{expected maintenance cost}
+ \text{incident likelihood} \times \text{incident impact}
\]

This is a discussion aid, not an exact valuation formula for all technical debt. Never fabricate numbers for frequency or probability solely to sort a list.

Examples:
- A rarely changed module where each edit risks severe payment failures.
- A module edited weekly requiring updates in four places each time.
- A legacy utility that is stable and rarely touched.

The second module carries clear compounding maintenance cost; the first carries high risk; the legacy utility may not merit priority. Weigh frequency, effort, blast radius, impact, and roadmap.

### Weigh Refactoring Cost Against Future Benefit

Refactoring itself consumes effort:
- Investigation and design.
- Code and test edits.
- Migrations or compatibility work.
- Reviews and rollout.
- Supporting consumers.

If refactoring costs 5 days yet saves only 30 minutes per quarter without meaningfully cutting risk, payoff may not cover cost. If it saves hours weekly and prevents production bugs, the investment makes sense. Use real change data to estimate rather than gut reactions to "ugly" code.

## 16. Avoid Turning Metrics into Harmful Targets

Metrics exist for learning and decisions—not individual ranking.

Do not:
- Set targets to shrink lines of code.
- Reward by PR or commit count.
- Compare engineers' active hours as individual productivity scores.
- Penalize teams for reporting incidents honestly.
- Demand every change lower elapsed time.
- Skip hard tickets to keep medians pretty.
- Count rework only when bugs reach production.
- Use mismatched observation windows for before and after.

Once metrics become targets, people optimize numbers instead of outcomes: splitting one PR into many tiny PRs, skipping tests to merge faster, or hiding investigation time. Use data to locate system bottlenecks and improve processes.

## 17. Pairing Numbers with Qualitative Feedback

Some aspects resist telemetry:
- Can newcomers find the right policy owner faster?
- Do reviewers understand why a change is safe?
- Do changes still rely on a veteran explaining hidden branches?
- Do tests pinpoint where a failure originated?
- When rules change, is the team confident all consumers were verified?

After a change, ask the implementer three short questions:

1. Which phase took longest: investigating, coding, testing, reviewing, or waiting?
2. Did you have to read or edit any unexpected places?
3. If doing this request again, what in the current structure helped or hindered?

Log answers by capability and change type—never tie them to individual performance evaluations. Qualitative notes explain why active effort dropped while elapsed time stayed flat, or why a narrow change surface still made reviews hard.

## 18. Practice Exercise: Evaluating Duplicate Code Refactoring

An app has three checkout flows sharing the same free-shipping threshold, yet each keeps its own rule copy. The team refactors by creating a shared `ShippingPolicy` with contract tests.

Hypothetical data:

| Metric | Before Refactoring | After Refactoring |
| --- | ---: | ---: |
| Add-shipping-zone change | 3 modules edited | 1 policy edited |
| Modules requiring verification | 5 | 4 |
| Median elapsed time | 6 days | 4 days |
| Median active effort | 10 hours | 8 hours |
| Median review rounds | 3 | 2 |
| Follow-up fixes in sample | 4 | 1 |
| Related regressions | 2 | 1 |

### Questions

1. Which metrics directly reflect that the rule no longer needs multi-place edits?
2. Why did modules requiring verification drop only from 5 to 4 even though edited modules dropped from 3 to 1?
3. Can we conclude refactoring cut duration by one-third? What extra evidence is needed?
4. If regressions dropped yet sample size is only five changes, how should the conclusion be phrased?
5. Which concurrent factors—reviewers, CI, or engineer experience—might have changed?
6. Which change types should the team keep measuring to confirm benefit?
7. If no zone additions are expected in the next six months, should the team keep splitting remaining helpers?

### Analysis Hints

- Edited modules dropping from 3 to 1 aligns with centralizing ownership.
- Verification surface still covers consumers because multiple flows share the policy.
- Lower median time and review rounds are favorable signals in the hypothetical sample, insufficient to prove causation alone.
- Keep tracking follow-up fixes and regressions across consistent observation windows.
- When similar changes rarely happen, lean on qualitative evidence and pilot-change checks rather than building extra abstractions.
- Do not refactor remaining small helpers without evidence of real change cost or risk.

## 19. Checklist: Measuring Post-Refactoring Outcomes Properly

1. **Is the refactoring goal tied to a concrete work type?** E.g., adding policies, editing rules, or onboarding callers.
2. **Was a baseline captured before refactoring?** Are tickets/PRs and sources traceable?
3. **Are start/end definitions consistent?** Are elapsed, active, and waiting times separated?
4. **Are before/after changes comparable?** Were work type, complexity, and dependencies logged?
5. **Is change surface measured by module/responsibility?** Are edit, verification, and comprehension surfaces separated?
6. **Is rework separated from new scope?** Were compensatory follow-up fixes tracked?
7. **Is quality tracked alongside speed?** Are regressions, escaped defects, rollbacks, and incidents linked to changes?
8. **Is sample size disclosed?** Are medians and ranges reported rather than a single average?
9. **Are outliers explained?** Were difficult tickets retained instead of dropped from the sample?
10. **Are confounding factors logged?** Did teams, reviewers, CI, tooling, scope, or workflows shift?
11. **Do metrics reflect the target code smell?** Duplicate Code checks edit points; Shotgun Surgery checks change surface.
12. **Are line, class, or PR counts treated as sole proxies?** Code shape does not prove maintenance cost.
13. **Is implementer/reviewer feedback included?** Did we note where comprehension or assistance was needed?
14. **Are metrics kept away from individual targets?** Data serves system improvement.
15. **What decision do results support?** Continue, adjust boundaries, collect more samples, or stop investing?
16. **Are conclusion limits stated clearly?** Observed signals do not prove refactoring was the sole cause.

**Conclusion:** Refactoring effectiveness must be verified through real subsequent changes. Capture a baseline before editing; track active effort and elapsed time, comprehension/edit/verification surfaces, reviews, rework, and regressions; compare equivalent requests and record confounding factors. Combine medians, sample sizes, PR/incident history, and engineer feedback as complementary evidence. Never optimize one isolated metric or turn metrics into individual targets. **A refactoring earns its keep when subsequent change work becomes demonstrably clearer, needs less rework, and ships more safely at reasonable cost.**
