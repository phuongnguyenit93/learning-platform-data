# Combining Comprehensibility, Change Frequency, and Failure Impact

Not every piece of code with a bad smell is worth refactoring right away. A long method in a rarely used internal tool may carry less risk than a short fee-calculation snippet called thousands of times a day that could miscalculate money. Conversely, a very readable class on a critical payment path still requires strict control.

To prioritize well, evaluate three dimensions together:

1. **Comprehensibility:** how much effort does the team spend understanding the code's behavior, conditions, and effects?
2. **Change frequency:** how often is that code area actually modified due to real requirements?
3. **Failure impact:** if the code fails, who is affected, how large is the damage, and can it be recovered?

These three dimensions shift the discussion from "this file looks ugly" to **evidence-backed risk and cost of change**. Scores help compare options, but they do not replace domain understanding, severity assessment, and engineering judgment.

This lesson belongs to the **Prioritization and Technical Debt** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module guides learners in identifying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verifying them with context, tests, and metrics, and choosing appropriate refactorings. This lesson helps decide **which smell to address first, why, and with what evidence**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why line count, complexity, or code age are insufficient to decide refactoring priority.
- Evaluate comprehensibility using observable signals rather than gut feeling.
- Estimate change frequency from tickets, pull requests, commits, and change coupling.
- Assess failure impact by blast radius, damage, detectability, and recoverability.
- Distinguish business risk from maintenance cost and cost of delay.
- Use defined rating scales, a priority matrix, and urgent-handling thresholds.
- Recognize when a composite score hides a critical risk.
- Estimate effort, uncertainty, and opportunity cost before planning.
- Link specific smells to corresponding evidence and refactoring techniques.
- Track post-change outcomes using defect rate, change lead time, regressions, and test feedback.
- Manage intentional technical debt with clear owners, rationale, and repayment conditions.

## 2. Why Combine All Three Dimensions?

Consider three scenarios:

- A 150-line function in an internal tool that rarely changes, is easy to test, and can be re-run by an operator if it fails.
- A 12-line function calculating payment totals, edited constantly due to pricing policies and capable of undercharging or overcharging.
- A large class handling annual reports that rarely changes, yet contains logic storing irreplaceable historical data.

Ranking by size alone puts the 150-line function first. Ranking by churn alone puts the pricing function first. Looking only at impact puts the historical report first. Combining all three dimensions explains **change pain, exposure, and consequence**.

### 2.1. Three Dimensions Answer Three Different Questions

| Dimension | Question | Suggested Evidence |
| --- | --- | --- |
| Comprehensibility (C) | How long does it take to understand accurately and edit safely? | Branches, hidden invariants, reviewer questions, onboarding time |
| Change frequency (F) | How often does this code area actually change due to requirements? | Classified tickets, PRs, commits, change coupling |
| Failure impact (I) | What happens if behavior is wrong? | Customer impact, money/data loss, security, outage, compliance |

No dimension replaces the others. Hard-to-understand code that is never called may be low priority. Frequently changing code that is crystal clear may need better tests rather than structural refactoring. Rarely changing code with severe consequences still demands safeguards.

### 2.2. Do Not Equate Code Smells with Priority

A code smell is **a structural signal that may cause difficulty**. Priority is a time-allocation decision based on impact. Having a smell does not automatically mean fixing it now; seeing no obvious smell does not mean code is risk-free.

## 3. Assessing Comprehensibility

Difficulty to understand is not just "many lines" or "many ifs." Check whether an engineer can quickly and accurately answer these questions:

- What inputs does this method take and what outputs does it return?
- Which conditions alter its behavior?
- Which invariants must always hold?
- Which data does it read or write?
- Which side effects occur and in what order?
- Who calls it, and who depends on the result?
- If one rule changes, which tests need updating?
- Are there implicit states or edge cases not expressed clearly?

### 3.1. Observable Signals

| Signal | Potential Impact |
| --- | --- |
| Deeply nested branches, multiple abstraction layers | Hard to trace execution paths and conditions |
| Vague variable/method names | Readers must infer intent |
| Multiple boolean or string flags | Callers easily pass the wrong mode |
| Potentially conflicting states | Hard to know which combinations are valid |
| Hidden dependencies via globals or singletons | Hard to locate data sources and side effects |
| Multiple classes implementing the same policy | Hard to tell which place is authoritative |
| Oversized test setup | Contract or responsibility may be too broad |
| Small edit requires reading many modules | Ownership or boundaries may be unclear |
| Reviewers repeatedly ask about the same rule | Rule is not clearly expressed in code/tests |
| Old bugs reappear after every change | Invariants or regression tests may be missing |

### 3.2. Comprehensibility Scale from 1 to 5

| Score C | Description | Observed Example |
| ---: | --- | --- |
| **1 — Clear** | Names and structure express intent; little context to keep in mind | Small pure function, clear inputs/outputs |
| **2 — Fairly clear** | A few conditions, easy to follow | Small policy, focused tests |
| **3 — Moderate** | Need to read callers or several tests to understand fully | Several branches and dependencies to look up |
| **4 — Difficult** | Scattered invariants/side effects; edits easily miss cases | Many flags, multiple modules defining policy |
| **5 — Very difficult** | Even owners struggle to predict behavior or impact | Conflicting state, hidden dependencies, tests cannot isolate |

This is a reference scale so the team shares a vocabulary. A C score should not be assigned by one person without concrete examples.

### 3.3. Use Comprehension and Fix Time as Evidence

You can record:

- Time from picking up a ticket until the developer can explain the main flow.
- Number of times the developer had to ask the owner or search docs outside code.
- Number of files/modules read before locating the rule.
- Number of review rounds caused by misunderstanding behavior.
- Number of changes rolled back or patched due to missed branches.

These numbers require context. A complex ticket may take time even when code is clear; do not blame every investigation minute on code smells.

### 3.4. Do Not Use Cyclomatic Complexity as the Sole Comprehensibility Score

Cyclomatic complexity counts independent control-flow paths under a specific measurement rule. It helps identify methods needing branch tests, but it does not measure naming quality, domain meaning, hidden dependencies, change coupling, newcomer comprehension, or failure consequences.

A method with many branches where each branch is clearly named, well tested, and belongs to one policy can be easier to understand than a short method packed with implicit side effects.

## 4. Assessing Change Frequency

Change frequency must be measured by **reasons for change**, not raw commit counts.

A file with 30 commits in a month might result from:

- One large feature split into small commits.
- Renaming or formatting.
- Regenerated code updates.
- A business policy changing continuously.
- Recurring bugs caused by hard-to-understand behavior.
- Multiple teams editing the same file for unrelated goals.

Only changes genuinely tied to policy and responsibility reveal change pressure. Raw commit counts can mislead.

### 4.1. Sources of Evidence

- Completed tickets/issues.
- Pull requests and review discussions.
- Commit history and actual diffs.
- Hotfixes, rollbacks, and incidents.
- Change coupling: files frequently modified together in one ticket.
- Number of consumers and owners needing coordination.
- Release schedule and anticipated change requests.

### 4.2. Categorizing Reasons for Change

| Change Group | Example | Meaning When Scoring F |
| --- | --- | --- |
| Business policy | Tax rates, refund eligibility | Genuine change in domain rules |
| Workflow | Confirmation, completion, cancellation sequence | May be an independent axis of change |
| Integration | Provider API changes, timeout behavior | Adapter experiences change pressure |
| Data/schema | Adding columns, migrations, mappings | Persistence boundary changing |
| Presentation | PDF template updates, locale, text | Renderer/template changing |
| Refactor-only | Renaming, extracting methods, formatting | Not necessarily a business requirement |
| Generated/vendor | Regenerating files or bumping dependencies | Does not directly reflect logic change pressure |

### 4.3. Frequency Scale from 1 to 5

Choose an observation window matching the product cycle, such as 6 or 12 months. Use the same window when comparing candidates.

| Score F | Relative Description | Example |
| ---: | --- | --- |
| **1 — Rare** | Almost no meaningful changes in the window | One minor change per year |
| **2 — Occasional** | Changes in a few batches or releases | A few times a year |
| **3 — Steady** | Monthly or per-feature-cycle changes | Several tickets per quarter |
| **4 — Frequent** | Changes in almost every sprint or week | Many related PRs |
| **5 — Continuous** | Almost weekly/daily edits for multiple reasons | High-churn business hotspot |

These are qualitative examples, not universal thresholds. A team releasing daily and a team releasing quarterly should not use identical commit thresholds.

### 4.4. Normalize Before Comparing

- Use the same observation time window.
- Exclude generated, vendor, and formatting commits that do not reflect logic changes.
- Classify changes by ticket/reason.
- Count meaningful changes, not just commit counts.
- Account for active weeks/modules if a project is new or had freeze periods.
- Separate edits to one file from edits to one policy across multiple files.

### 4.5. Change Coupling Can Matter More Than Single-File Churn

If every tax-policy change requires editing CheckoutService, InvoiceRenderer, and ReportExporter, that may indicate Duplicate Code or Shotgun Surgery. If one class keeps changing for taxes, PDFs, and emails, that may be Divergent Change.

A high-churn module that simply coordinates a single stable workflow may still be reasonable. Read diffs and tickets to tell whether changes share one responsibility.

## 5. Assessing Failure Impact

Failure impact asks: **if behavior is wrong, who is affected and what cannot be easily recovered?**

Do not ask only "does this bug happen often?" Evaluate the damage when it occurs.

### 5.1. Types of Consequences

- **Financial:** undercharging, overcharging, wrong refunds, lost revenue.
- **Data:** losing, duplicating, corrupting, or overwriting irreplaceable data.
- **Security/privacy:** data exposure, cross-tenant access, authorization bypass.
- **Operations:** downtime, queue backlogs, inability to process orders.
- **Customer:** wrong delivery, wrong notification, unrecoverable experience.
- **Legal/compliance:** violating retention windows, audits, or regulations.
- **Safety:** errors posing hazards in domains with physical impact.

### 5.2. Impact Scale from 1 to 5

| Score I | Description | Example |
| ---: | --- | --- |
| **1 — Very low** | Internal impact, easy to fix, no data loss | Misaligned label on admin page |
| **2 — Low** | Small group affected, easy workaround | Secondary report loads slowly |
| **3 — Medium** | A customer segment or workflow disrupted | Some orders require manual handling |
| **4 — High** | Significant financial/data damage or broad outage | Wrong billing across many orders |
| **5 — Critical** | Security, safety, legal risk, or hard-to-recover data loss | Sensitive data exposure or source data destruction |

Score I reflects **severity if wrong**, not probability of failure. Probability and exposure must be evaluated separately for overall risk assessment.

### 5.3. Evaluate Detectability and Recoverability

Two bugs with similar severity can differ markedly:

- One is caught by tests before deployment.
- One is discovered only after customers are charged.
- One can be rolled back easily.
- One overwrites data with no backup or audit trail.

Separately record pre-user detectability, blast radius, rollback/compensation capability, data recoverability, time to detect and recover, and audit/logging for investigation. You do not have to cram everything into one score; separate columns make decisions clearer.

## 6. Scoring to Support Prioritization

A simple way to compare candidates is scoring the three dimensions from 1 to 5:

\[
\text{Priority Signal} = C \times F \times I
\]

Where C is comprehensibility difficulty, F is meaningful change frequency, and I is failure impact.

Scores range from 1 to 125. This is a **relative sorting signal**, not a bug probability, monetary loss, or a guarantee that 100 is twice as dangerous as 50.

### 6.1. Comparison Example

| Candidate | C | F | I | C × F × I |
| --- | ---: | ---: | ---: | ---: |
| TaxCalculator | 4 | 5 | 5 | **100** |
| OrderCancellation | 3 | 4 | 5 | **60** |
| AdminCsvExport | 5 | 1 | 2 | **10** |
| NotificationTemplate | 2 | 4 | 2 | **16** |
| HistoricalLedgerImport | 3 | 1 | 5 | **15** |

TaxCalculator scores high because it is hard to understand, changes constantly, and mistakes carry severe consequences. AdminCsvExport is very hard to read but rarely changes and has low impact. HistoricalLedgerImport rarely changes yet has high impact if historical data is corrupted; do not ignore it simply because the product score is small.

### 6.2. Limits of Multiplication

Multiplication allows one low dimension to pull the overall score down. That helps surface hotspots with all three problems, yet can mask critical risks:

- A rarely executed flow that could leak data.
- A one-off migration that could destroy data.
- A rarely edited billing component whose errors cause major loss.
- Safety/compliance logic that must not fail despite low change frequency.

Therefore, **never use a composite score to downgrade a critical risk**.

### 6.3. Apply Urgent Thresholds Before Ranking

Define mandatory gates per organizational policy, for example:

- Confirmed security vulnerability or authorization bypass: handle via the security process.
- Irreversible data loss/corruption risk: prioritize immediate mitigation and data controls.
- Ongoing monetary discrepancy or compliance violation: prioritize damage containment before long-term refactoring.
- Recurring incidents on a critical path: add guardrails/tests and ownership before accepting more risky features.

These thresholds are governance rules, not a `C × F × I` number.

Example encoding the signal so everyone calculates consistently:

~~~typescript
type RefactoringEvidence = Readonly<{
  comprehensibility: number;
  changeFrequency: number;
  failureImpact: number;
  criticalRisk: boolean;
}>;

type Priority =
  | Readonly<{ kind: "URGENT_REVIEW" }>
  | Readonly<{ kind: "RANKED"; score: number }>;

function priorityOf(evidence: RefactoringEvidence): Priority {
  const scores = [
    evidence.comprehensibility,
    evidence.changeFrequency,
    evidence.failureImpact
  ];

  if (scores.some(score => !Number.isInteger(score) || score < 1 || score > 5)) {
    throw new Error("Scores must be integers from 1 to 5");
  }

  if (evidence.criticalRisk) {
    return { kind: "URGENT_REVIEW" };
  }

  return {
    kind: "RANKED",
    score: evidence.comprehensibility *
      evidence.changeFrequency *
      evidence.failureImpact
  };
}
~~~

This helper only illustrates separating an urgent gate from the ranking score. In a real system, `criticalRisk` must rely on criteria agreed upon by owners/security/risk functions, not an arbitrary boolean toggled by the scorer.

## 7. Three-Dimensional Priority Matrix

Use a matrix to interpret findings rather than looking only at a total score:

| Comprehensibility Difficulty | Change Frequency | Impact | Direction of Action |
| --- | --- | --- | --- |
| High | High | High | Prioritize planned refactoring with protective tests before next change |
| High | High | Low | Focus on reducing comprehension/edit time; pick small refactorings |
| High | Low | High | Create characterization tests, controls, and docs first; consider refactoring when touched |
| Low | High | High | Verify tests/guardrails, APIs, and concurrency; do not restructure without evidence |
| Low | High | Low | Keep code readable, automate tests; avoid overengineering |
| High | Low | Low | Backlog or address when an opportunity to edit arises |
| Low | Low | High | Maintain risk controls, periodic checks, and protect rarely used paths |
| Low | Low | Low | No refactoring priority needed |

An important point: **high impact may demand immediate controls even before refactoring**. For example, adding validation, authorization, backups, audits, or alerts can reduce risk faster than a restructuring effort.

~~~mermaid
flowchart TD
    A[Collect tickets, diffs, tests, and incidents] --> B[Score C: comprehensibility difficulty]
    B --> C[Score F: change frequency]
    C --> D[Score I: failure impact]
    D --> E{Critical risk present?}
    E -->|Yes| F[Mitigation / urgent handling]
    E -->|No| G[Compute C x F x I signal]
    G --> H[Estimate effort and uncertainty]
    H --> I[Pick small refactoring by root cause]
    F --> J[Re-measure and update backlog]
    I --> J
~~~

## 8. Adding Effort, Uncertainty, and Opportunity Cost

Risk scores help order investigations, but do not tell you which work fits current capacity.

Estimate separately:

- **Effort:** time and skills needed for refactoring/testing/migration.
- **Uncertainty:** how poorly behavior or dependencies are understood.
- **Opportunity cost:** which features or bug fixes get delayed.
- **Coordination cost:** number of owners/teams that must align.
- **Migration risk:** likelihood of breaking APIs, data, events, or compatibility.

Do not simply divide risk score by days and pick the highest ratio. A small change preventing a critical failure may deserve priority first; a large refactoring must be sliced into safe steps.

### 8.1. Slice Work into Small Increments

Instead of "refactor all of Billing," split into:

1. Add tests for rounding and boundaries.
2. Put calculation behind a policy with a clear contract.
3. Migrate one caller.
4. Compare old/new results on fixture data.
5. Migrate remaining callers.
6. Remove old logic after verification.

Each slice needs an observable outcome and an appropriate rollback path.

### 8.2. Prioritize Mitigation When Understanding Is Insufficient

If impact is high yet code is too hard to understand, immediate large refactoring can increase risk. First add safe logging/audits, validation or invariant checks, backups/snapshots, permission or blast-radius limits, alerts/manual reviews, or temporarily pause a risky class of changes during investigation.

Then build characterization tests and refactor incrementally. Mitigation does not replace fixing the root cause, but reduces damage in the meantime.

## 9. Case Study: Prioritizing Tax-Calculation Refactoring

A sales system exhibits these signs:

- TaxCalculator has many branches by country, item category, and effective date.
- Rounding logic is copied across invoice, checkout, and batch import.
- Tax-policy changes arrive almost every sprint.
- A recent incident miscalculated amounts on a group of orders.
- Current tests only check a few happy paths.

### 9.1. Initial Evidence

| Dimension | Evidence | Score |
| --- | --- | ---: |
| Comprehensibility | Conditions and rounding span multiple modules; reviewers must consult policy docs | 4 |
| Frequency | Multiple policy tickets within the observation window | 5 |
| Impact | Miscalculated money affects customers and reconciliation | 5 |

The priority signal is 100/125. The high score matches the evidence, though the decision still requires checking data scope, policy owner, incident history, and tests.

### 9.2. Action Plan

- Identify policy ownership and effective-date versioning.
- Build characterization tests from confirmed cases.
- Create tests for rounding, boundaries, exemptions, and jurisdictions.
- Place calculation into a policy with explicit inputs/outputs.
- Migrate consumers one by one to the policy.
- Remove copies after comparing results.
- Add tests protecting invoice/checkout/import contracts.
- Monitor discrepancies and regressions after deployment.

Do not start by migrating the whole system to microservices or rewriting the pricing engine without justification.

### 9.3. Measure Post-Refactoring Outcomes

Before and after, track how many places hold the same formula, how many files/modules change per policy update, time from ticket to review-ready PR, rounding/boundary tests with clear assertions, tax-related regressions, and ability to trace the policy version for historical orders.

The goal is not merely fewer lines or classes. The goal is observable reduction in risk and cost of change.

## 10. Case Study: Hard-to-Understand but Rarely Changed Class

A historical data import module has very unreadable code, yet:

- It runs only during an annual migration.
- There are no frequent business-change requests.
- If wrong, historical data could be lost or overwritten.
- There are no reliable snapshot or dry-run tests.

C might be 4, F is 1, and I is 5. The product score is 20.

Scoring lower than TaxCalculator does not mean it can be ignored. Severe data consequences call for verified backups and restores, dry-runs on copied data, count/checksum/mapping checks, characterization tests for parser/mapping, transactions or checkpoints for safe resume, and result audits before writing to primary data.

You can refactor the parser into pure steps and read/write adapters, without overhauling every module. **High impact dictates control rigor; low frequency shapes how refactoring is scheduled.**

## 11. Case Study: Frequent Changes but Easy to Understand

A notification template changes every week for marketing campaigns:

- Names and structure are clear.
- Previews and snapshot tests exist.
- Mistakes affect only message content, not order state.
- Fallbacks and resend capability exist.

C is low, F is high, and I is low. Do not refactor into a massive template engine solely because churn is high. Instead, improve preview workflows, template validation, reviewed snapshot tests, template versioning/rollback, or externalize content from code if non-developers need to edit it.

Sometimes the best fix is improving authoring tools or workflow rather than refactoring code.

## 12. Mapping to Specific Code Smells

| Smell | Evidence to Look For | Priority Question |
| --- | --- | --- |
| **Long Method** | Branches/side effects, comprehension time, branch bugs | Is the method on a frequently changing or critical path? |
| **Large Class** | Multiple reasons to change, multiple owners | Which method groups change independently? |
| **Duplicate Code** | Same policy in multiple places, change coupling | Does one change require editing multiple copies? |
| **Feature Envy** | Method heavily uses another object's data | Is behavior placed away from the owner of the invariant? |
| **Shotgun Surgery** | One ticket touches many modules | Which contract/ownership issue spreads changes? |
| **Divergent Change** | One class changes for many kinds of reasons | Are there multiple independent axes of change? |
| **Primitive Obsession** | String/number/boolean hiding a domain concept | Do raw types let callers pass invalid values? |
| **Dead Code** | Unused code still causing confusion | Is there evidence it is safe to delete? |
| **Data Class** | Callers manipulate data and invariants themselves | Should behavior live closer to the data it owns? |

Not every smell needs the same technique. High priority does not mean picking the largest refactoring.

### 12.1. Pick Techniques by Root Cause

| Verified Root Cause | Techniques to Consider |
| --- | --- |
| A method mixes steps at different abstraction levels | Extract Function |
| A class has two independently changing responsibility groups | Extract Class |
| A method uses data/behavior of another object | Move Method |
| Duplicated policy logic | Extract/Share Policy with clear owner |
| Repeated conditionals on state/type | Decompose Conditional or Replace Conditional with Polymorphism |
| Boolean flags hiding multiple modes | Introduce Parameter Object or split commands |
| Hidden dependencies preventing controlled tests | Inject Clock/Repository/Gateway |
| One change ripples across many modules | Clarify module API/ownership and dependency direction |

A technique is only justified if it addresses the root cause and preserves required behavior/contracts.

## 13. Technical Debt: Principal and Interest

Technical debt can be viewed as:

- **Principal:** the cost required to fix the current structure.
- **Interest:** the extra cost paid every time work touches that structure.

Interest can show up as every feature touching more files, prolonged reviews due to missing context, frequent regressions, complex/flaky test setups, one team waiting on another, bug fixes taking long investigation, or new behavior being delayed.

Old code is not automatically technical debt. If it is stable, tested, and easy to modify, maintenance cost may be low. Debt arises when **the current structure creates recurring cost or risk relative to a viable alternative**.

### 13.1. Intentional vs. Accidental Debt

| Type | Example | How to Manage |
| --- | --- | --- |
| Intentional debt | Temporarily using a simple adapter to meet a pilot integration | Record rationale, owner, repayment condition |
| Accidental debt | Logic gradually copied across modules | Classify root cause and plan coupling reduction |
| Context-drift debt | Architecture once fit, but scale/ownership shifted | Re-evaluate against current needs |
| Ignorance-driven debt | A policy was not clearly modeled yet | Clarify domain, tests, and contracts before refactoring |

Not all debt needs immediate repayment. Intentional debt, however, must be recorded with an owner and revisit conditions.

### 13.2. Estimate Interest Using History

You can compare average time to deliver similar changes, number of files/modules touched, review rounds, post-change defects, rollbacks/hotfixes, and support/operational costs.

Do not blame every delay on code. Waiting on product decisions, test environments, or external dependencies can also contribute.

## 14. Risk-Based Prioritization Differs from Picking Easy Wins

A small, easy refactoring can deliver quick progress. Yet picking only easy tasks lets teams continuously polish low-impact code while major risks persist.

Consider risk severity, path exposure, change pressure, short-term risk-reduction potential, effort and dependencies, open release/incident windows, and cost of delay.

### 14.1. Distinguish Risk Reduction from Maintainability Improvement

- **Risk reduction:** lowers error probability or impact, e.g., adding atomic updates for payments.
- **Maintainability improvement:** shortens comprehension/edit time, e.g., Extract Class on a multi-responsibility service.
- **Delivery improvement:** reduces coordination and review time, e.g., clarifying a module API.
- **Operational improvement:** speeds detection/recovery, e.g., audits/alerts.

One change can serve several goals, but state the primary goal so outcomes can be measured.

### 14.2. Prioritize by Change Windows

If a module has an upcoming feature, refactoring the relevant seam beforehand or alongside it can reduce cost. If the module has no planned changes and low risk, it can wait.

Do not refactor an entire module just because one method is about to be touched. Pick the small slice needed for the upcoming change.

## 15. Organizing a Technical Debt Backlog

A good item should contain:

| Field | Content |
| --- | --- |
| Location | Module/class/method or dependency boundary |
| Smell/signal | Long Method, Duplicate Code, change coupling... |
| Evidence | Tickets, diffs, tests, incidents, metrics |
| C | Comprehensibility score and rationale |
| F | Change frequency and observation window |
| I | Failure impact and scope |
| Guardrail | Controls required before refactoring |
| Proposal | Refactoring technique or mitigation |
| Effort/uncertainty | Estimate and unknowns |
| Owner | Accountable person/team |
| Trigger | When it must be revisited |
| Done criteria | Evidence showing the problem decreased |

Avoid items like "clean up old code" or "refactor service." They lack evidence, outcomes, and owners.

### 15.1. Done Criteria

A backlog item should not close simply because a PR merged. Specify criteria such as new tests protecting specific behavior, policy copies eliminated, hidden dependencies replaced by seams, fewer modules touched per equivalent change, preserved API/contract compatibility, no increase in defects/regressions, and owner sign-off on behavior/operations.

### 15.2. Do Not Use Scores as Individual KPIs

C/F/I scores are team discussion tools, not developer performance metrics. Turning them into KPIs incentivizes inflating scores or creating easy refactoring tasks to game points.

## 16. Practical Prioritization Process

### Step 1 — Gather Candidates from Evidence

Use code reviews, incidents, tickets, flaky tests, change coupling, and static analysis to build a list. Do not just grab the longest file.

### Step 2 — Identify Scope and Owner

Specify the method/class/module and who owns the policy. Read callers and tests to avoid misjudgment.

### Step 3 — Score C, F, I with Examples

Every score needs a one-sentence explanation and at least one source of evidence. If unknown, mark low confidence instead of guessing a confident number.

### Step 4 — Check Hard-Stop Risks

Security, data loss, safety, financial integrity, or ongoing incidents follow separate thresholds and must not be down-ranked by multiplication.

### Step 5 — Check Effort and Uncertainty

If risk is high yet behavior is poorly understood, start with tests, observability, and mitigation. Slice refactoring into small steps.

### Step 6 — Choose Techniques by Root Cause

Do not choose Extract Class solely because a class is long. Identify the smell, ownership, and which change causes pain.

### Step 7 — Set Done Criteria and Baseline

Measure change time, consumer count, assertion-backed test coverage, regressions, and incidents before editing.

### Step 8 — Refactor While Protecting Behavior

Use characterization tests, contract tests, migration/version compatibility, and a rollback plan suited to the risk level.

### Step 9 — Re-measure After Deployment

Compare baseline with outcomes. If pain did not drop or coupling increased, adjust the design.

### Step 10 — Update Backlog and Assumptions

Close items when criteria are met; record residual risks, intentional debt incurred, and revisit dates.

## 17. Example Prioritized Backlog Table

| Item | C | F | I | Signal | Effort | Action Direction |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Tax calculation copies | 4 | 5 | 5 | 100 | Medium | Policy owner + tests + migrate consumers |
| Order cancellation | 3 | 4 | 5 | 60 | Medium | Transition tests, atomic state change |
| Historical import | 3 | 1 | 5 | 15 | High | Backup, dry-run, checksum, parser tests |
| Admin CSV export | 5 | 1 | 2 | 10 | Medium | Backlog; refactor when touched |
| Notification template | 2 | 4 | 2 | 16 | Low | Preview/validation, no large engine needed |

The table alone does not dictate final order. Historical import scores 15 yet carries high data risk; it needs guardrails before the next run. Notification template has high frequency yet is easy to understand with low impact; workflow improvements may suffice.

## 18. Tracking Outcomes After Refactoring

Before starting, record an appropriate baseline. Afterward, measure the same way:

| Outcome | Trackable Metrics |
| --- | --- |
| Easier to understand | Investigation and review time, times owner must be asked |
| Easier to change | Lead time of comparable tickets, modules touched |
| Fewer bugs | Regressions, rollbacks, related defects |
| Better tests | Boundary cases, flakiness, feedback time |
| Lower coupling | Change coupling, internal imports, duplicate policies |
| Better operations | MTTR, early detection, audit/reconciliation |
| Less debt | Observable interest over time and coordination overhead |

### 18.1. Do Not Claim Success Solely for Reducing LOC

Refactoring may increase line count by making types/contracts explicit while reducing defects and change time. LOC, class count, and interface count are not standalone outcomes.

### 18.2. Wait for Enough Data

If a module sees only one change after refactoring, you cannot conclude lead time improved sustainably. Combine test evidence, review feedback, and subsequent changes.

### 18.3. Measure Side Effects

Refactoring can increase network calls, abstraction layers, or latency. Monitor performance, deployment risk, and operational complexity so debt is not merely shifted elsewhere.

## 19. Common Prioritization Mistakes

### Mistake 1 — Picking the Longest File

Size says too little about frequency and consequences. Use three-dimensional evidence.

### Mistake 2 — Picking the Highest-Churn File

Generated code, formatting, or one large feature can inflate churn. Categorize reasons.

### Mistake 3 — Picking Only Past Defects

An area with few past bugs may still have severe consequences and weak detectability. Assess impact and exposure.

### Mistake 4 — Using the Product Score as an Absolute Rule

A low score can mask security or data-loss risks. Enforce hard-stop thresholds.

### Mistake 5 — Scoring Without Evidence

Scores only reflect personal impressions. Anchor each score to tickets, diffs, tests, or incidents.

### Mistake 6 — Counting Every Commit as a Business Change

Formatting and generated files skew F. Categorize diffs.

### Mistake 7 — Confusing Complexity with Difficulty to Understand

Many branches are not always hard to read; few lines are not always clear. Read semantics and dependencies.

### Mistake 8 — Prioritizing a Big Refactoring Because of a High Score

High risk does not mean a big rewrite. Put guardrails and small slices in place first.

### Mistake 9 — Ignoring Effort and Uncertainty

Overly optimistic estimates can delay critical features. List unknowns and split work.

### Mistake 10 — Repaying Debt on Impulse

Technical debt needs owners, triggers, and done criteria. Without clear goals, backlogs get abandoned.

### Mistake 11 — Setting Targets to Cut LOC or Raise Test Count

Output metrics are easy to game. Measure behavior, lead time, defects, and change coupling.

### Mistake 12 — Refactoring Without Characterization Tests

You will not know which behavior to preserve. Lock down contracts before changing structure.

### Mistake 13 — Ignoring Upcoming Changes

Refactoring may be unnecessary if a module is about to be replaced; yet if a new feature will touch a risky area, a small seam first can pay off.

### Mistake 14 — Judging Impact Only by Customer Count

A bug affecting one customer yet leaking sensitive data remains critical. Examine damage type, privacy, and recoverability.

### Mistake 15 — Never Updating Scores When Context Changes

A once-stable module can become a hotspot after a new product strategy. Re-evaluate periodically instead of freezing scores forever.

## 20. Practice Exercises

### Exercise A — Choosing Between Two Smells

TaxCalculator has C=4, F=5, I=5. AdminCsvExport has C=5, F=1, I=2.

**Hint:** TaxCalculator has a higher signal; prioritize policy/tests first. CSV export can go to the backlog unless new changes or impacts arise.

### Exercise B — Rarely Changed Code with High Impact

A migration script runs only once a year but could overwrite transaction history.

**Hint:** Low F does not lower controls. Backups, dry-runs, checksums, and restore tests may be needed before structural refactoring.

### Exercise C — High Churn Due to Formatting

A file has 40 commits in a month, mostly formatting and generated code.

**Hint:** Do not score F=5 from commit count alone. Classify diffs and tickets to count meaningful changes.

### Exercise D — Long Method on the Critical Path

A long method handles payments, with many branches and incidents.

**Hint:** Assess C/F/I, add characterization/contract tests, and separate policy/side effects by responsibility. Do not just Extract Function if ownership remains mixed.

### Exercise E — Large Class That Is Stable

A 900-line class in a legacy system rarely changes, has thorough tests, and has owners who understand it.

**Hint:** Size is an investigation signal. If C/F/I are low, no immediate refactoring may be needed; keep tests and revisit when changes arrive.

### Exercise F — Duplicate Code in Three Places

The same fee formula is copied across checkout, invoice, and reporting; every change edits all three.

**Hint:** High F and change coupling. Verify semantics/versioning, create an owned policy, and migrate consumers.

### Exercise G — Feature Envy with Low Impact

A formatter reads many DTO fields but only builds an internal label and rarely changes.

**Hint:** Can be improved opportunistically when touched; not necessarily high priority without pain or risk.

### Exercise H — Shotgun Surgery Delaying Releases

Every order-status change requires editing six modules and multiple review rounds.

**Hint:** High C/F. Identify transition ownership, public contracts, and duplicate conditionals; measure modules touched after refactoring.

### Exercise I — Security Risk with a Low Composite Score

A moderately hard-to-read path rarely changes, yet could bypass tenant authorization.

**Hint:** Hard-stop security review/mitigation. Never let low `C×F×I` delay remediation.

### Exercise J — Big Refactoring vs. Small Mitigation

A hard-to-read import job risks data loss; a rewrite takes six weeks, while backup/dry-run takes one day.

**Hint:** Cut risk right away with backups, dry-runs, and verification; follow up incrementally with characterization/refactoring.

### Exercise K — Expected Increase in Change Frequency

A module rarely changes today, yet the roadmap shows three dependent features next quarter.

**Hint:** Record both history and expected change pressure. Prepare seams/tests right where changes will land, rather than refactoring the whole module.

### Exercise L — High Score with Unclear Effort

A service has C=5, F=4, I=4, yet nobody understands its external dependencies.

**Hint:** First time-box discovery, trace callers, write characterization tests, and add observability. Do not commit to a rewrite estimate while uncertainty is high.

### Exercise M — Intentional Technical Debt

The team temporarily keeps a duplicate adapter to ship a pilot release, with an owner and post-pilot review date.

**Hint:** This is intentional debt if rationale, risk, trigger, and done criteria are clearly documented. Re-evaluate when the trigger arrives.

### Exercise N — Measuring Refactoring Outcomes

After Extract Class, line count rises 15%, files edited per change drop from 8 to 3, test regressions decrease, and reviews speed up.

**Hint:** This can be an improvement despite higher LOC. Observe enough subsequent changes and verify no new costs like a tangled dependency graph were introduced.

## 21. Prioritization Decision Checklist

- [ ] I identified the exact method/class/module and affected callers.
- [ ] I have concrete evidence for comprehensibility difficulty.
- [ ] I reviewed tickets, PRs, diffs, and change history within the same observation window.
- [ ] I excluded generated/format-only changes from business change frequency.
- [ ] I evaluated failure impact across financial, data, security, operational, customer, and compliance dimensions.
- [ ] I recorded exposure, blast radius, detectability, and recoverability separately where needed.
- [ ] I did not use LOC or cyclomatic complexity as the sole score.
- [ ] Each C/F/I score includes an explanation and confidence level.
- [ ] Critical risks have a hard-stop path independent of composite score.
- [ ] I evaluated effort, uncertainty, coordination, and opportunity cost separately.
- [ ] I chose techniques based on verified root causes.
- [ ] I have appropriate characterization/contract tests before refactoring.
- [ ] I sliced work into small steps with a rollback/migration plan.
- [ ] I documented owner, trigger, and done criteria for technical debt.
- [ ] I measured baseline and post-change outcomes using behavior/lead time/defects/coupling.
- [ ] I did not use scores as individual KPIs.
- [ ] I update priorities when roadmap, incidents, or ownership change.
- [ ] I can explain with evidence why this item comes before another.

## 22. Conclusion

**Refactoring prioritization must combine comprehensibility, change frequency, and failure impact.** Comprehensibility reveals comprehension and edit cost; frequency reveals ongoing change pressure; impact reveals the damage if behavior goes wrong. Ticket/PR history, callers, tests, incidents, and operational data turn these three dimensions into an evidence-based assessment.

You can use `C × F × I` for relative comparison, provided critical risks—such as security, data loss, financial integrity, and safety—are checked separately. Then weigh effort, uncertainty, and opportunity cost; choose mitigation or small root-cause refactorings. Success is measured by **fewer bugs, narrower change propagation, shorter comprehension/edit times, and stronger behavior protection**, not merely lines of code deleted.
