# Maintaining Changeable Design Without Making Zero Warnings the Goal

A development team sets a goal to bring their quality dashboard down to zero warnings. Within a few sprints, they clear hundreds of findings by splitting methods, adding suppressions, and tweaking analyzer rules. The dashboard turns green, yet a month later the team spends days adding a new payment method: fee logic is scattered across multiple places, tests are slow, and a small change forces edits across dozens of modules. Some warnings vanished; the cost of change remained.

The problem lies in how success was defined. **The goal of design maintenance is keeping the system understandable, verifiable, and safely changeable as needed**—not driving every metric to zero or silencing every tool alert. A warning may be a false positive, an accepted trade-off, or a low-priority minor issue. Conversely, a design hard to change might violate no static rules at all.

Changeable design is sustained through repeated decisions: reviewing the right risks, fixing new issues before they accumulate, monitoring evidenced hotspots, documenting exceptions explicitly, keeping tests and architectural boundaries useful, and periodically revisiting technical debt. Teams need a feedback loop strong enough to spot design degradation without turning metrics into targets people game.

This lesson belongs to the **Review and Maintenance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** to detect responsibility and maintainability risks; verify them with context, tests, and metrics, then pick appropriate refactoring techniques. This lesson focuses on **maintaining changeable design without making zero warnings the goal**, building sustainable practices for code review, quality gates, warning lifecycles, technical debt, and maintenance cadence.

## Learning Objectives

After this lesson, you can:

1. Explain why zero warnings or a single metric score is not a design goal.
2. Distinguish findings, risks, defects, false positives, and accepted trade-offs.
3. Prioritize alerts by impact, likelihood, change frequency, evidence, and effort.
4. Establish baselines and quality gates that prevent degradation without forcing whole-legacy cleanup at once.
5. Manage suppressions/waivers with justification, owners, scope, and review dates.
6. Integrate code smells, testability, and change impact into code reviews.
7. Sustain architectural boundaries, tests, observability, and ownership.
8. Track technical debt by cost and risk of change.
9. Establish a maintenance cadence aligned with releases, incidents, and roadmaps.
10. Measure success by actual changeability rather than cleared warning counts.

## 1. The Goal of Maintenance Is Safe Changeability

A system can carry many warnings yet remain easy to change if findings are triaged, risk boundaries are understood, and critical flows have tests. A system with a green dashboard can still be hard to change if:

- A business rule is copied across multiple modules.
- A class carries multiple reasons to change.
- Callers depend on internal details.
- Tests cover only happy paths.
- Modules have dependency cycles.
- Nobody knows who owns a capability.
- Recurring incidents never feed back into design.

Define goals using practical questions:

- Can the team add a typical capability in reasonable time?
- Does a change have a predictable blast radius?
- Do tests run fast and catch critical regressions?
- Do reviewers understand the rationale and risks of diffs?
- Can failures be isolated, rolled back, or reconciled?
- Do modules have clear enough owners and boundaries?

### 1.1. Quality Is a Set of Signals

| Dimension | Trackable Signals | Key Question |
| --- | --- | --- |
| Understandability | Review time, complexity, onboarding questions | Can newcomers trace flows and responsibilities? |
| Changeability | Change lead time, files changed per feature, rework | How many places does one requirement usually touch? |
| Reliability | Escaped defects, rollbacks, incident recurrence | Do changes trigger recurring bugs? |
| Verifiability | Test runtime, flaky rate, mutation findings | Are tests trustworthy and useful? |
| Architecture | Dependency cycles, boundary violations | Do modules depend in intended directions? |
| Ownership | Unowned components, review routing | Who understands and owns this part? |
| Operations | Alert noise, recovery time, observability gaps | When failures happen, can the team find root causes? |

No single number represents overall quality. Read signals together in product context.

### 1.2. Example: Two Modules, Two Different Outcomes

| Indicator | Module A | Module B |
| --- | ---: | ---: |
| Static findings | 18 | 0 |
| Change requests per quarter | 3 | 24 |
| Change-related defects | 0 | 5 |
| Median files touched per change | 2 | 11 |
| Test runtime | 40 seconds | 18 minutes |
| Clear owner | Yes | No |

Module A has findings yet little observed risk. Module B triggers zero analyzer warnings yet shows costly changes and recurring defects. Optimizing solely for finding counts leads the team to prioritize the wrong module.

## 2. Triaging Warnings Before Acting

A tool finding does not automatically become a refactoring task. Before deciding, classify it:

| Category | Meaning | Handling Direction |
| --- | --- | --- |
| **Confirmed risk** | Evidence shows design increases cost or defect risk | Create an improvement task with owner and success criteria |
| **Defect** | Behavior violates contracts or requirements | Fix via bugfix workflow |
| **False positive** | Rule misapplied or lacks context | Adjust rule/exclusion with justification |
| **Accepted trade-off** | Risk exists yet current benefits outweigh costs | Log waiver and review date |
| **Informational** | Useful finding to observe, no action needed yet | Watch trends |
| **Unknown** | Insufficient evidence to conclude | Investigate or ask owner |

Do not lump everything under one "ignored" status. Without distinction, the team cannot tell which findings were evaluated, which were forgotten, and which need revisiting.

### 2.1. Findings Require Evidence

Suppose an analyzer flags a method for high Cognitive Complexity. Before creating a task:

1. Read the method and its callers.
2. Check whether it mixes multiple policies/decisions or merely holds simple branches.
3. Check whether it suffers churn, defects, or review pain.
4. Inspect test coverage across key branches.
5. Identify the owner of the logic.
6. Record the smell hypothesis and impact if left unchanged.

If no meaningful risk is found, accepting the finding is valid. If multiple reasons to change, broad caller coupling, and recurring bugs exist, the finding has solid grounds for priority.

### 2.2. Do Not Equate Smells with Bugs

Code smells are design signals. They do not prove incorrect behavior. A **Large Class** can be cohesive within a domain boundary; **Duplicate Code** can preserve independent policies; a **Long Method** can express a clear linear algorithm.

Conversely, bugs can hide inside short, well-structured code. Separating design improvements from bugfixes helps pick the right tests, approvers, and release plans.

## 3. Prioritize by Risk, Not Finding Counts

A practical prioritization combines five factors:

1. **Impact**: if it causes failure, how severely are users, data, or operations affected?
2. **Likelihood**: is it likely to trigger bugs or impede changes?
3. **Exposure**: is the code modified often or on critical paths?
4. **Evidence**: are there defects, incidents, churn, co-change, test friction, or review feedback?
5. **Effort/cost**: can fixes be made safely in a small scope?

### 3.1. Qualitative Priority Table

| Level | Signals | Action |
| --- | --- | --- |
| P0 / Immediate | Security risk, data loss, duplicate payments, or active incident | Handle as incident/bugfix; do not wait for cleanup |
| P1 / High | Frequently changed hotspot, recurring defects, high impact | Schedule soon with tests and owner |
| P2 / Planned | Confirmed smell raising change cost without major outages | Bundle with feature work or maintenance windows |
| P3 / Observe | Low impact, low churn, no evidenced pain yet | Monitor trend; no refactor needed yet |
| Accepted | Understood and approved trade-off | Record rationale, owner, expiry/review date |

Avoid fake numerical precision. If using a risk score, publish the formula, data sources, and limits; domain review remains essential.

### 3.2. Prioritization Examples

| Finding | Impact | Exposure | Evidence | Decision |
| --- | --- | --- | --- | --- |
| Long method in rarely changed internal report | Low | Low | No defects | P3 / Observe |
| Tax rule copied in checkout and refund | High | High | Rounding discrepancy occurred | P1 / High |
| Large class in generated client | Low | Low | Generated source | False positive/exclude |
| Dependency cycle between Billing and Order | Medium-High | High | Features frequently touch both | P1/P2 depending on roadmap |
| Notification retry can send duplicates | Medium | High | Repeated support tickets | Bugfix/reliability task |

### 3.3. Prioritize Investigation Before Prioritizing Fixes

High impact with low confidence may warrant an investigation task first. For instance, a payment service has many dependencies yet it is unclear which ones actually cause risk. Timebox mapping callers, failure modes, and test coverage before deciding.

Investigations also require concrete outputs: dependency diagrams, reproductions, decision records, or false-positive conclusions. Never leave "investigate architecture" as an open-ended task.

## 4. Baselines and Quality Gates for Existing Codebases

Long-lived repositories often carry historical findings. Enabling strict rules repo-wide overnight creates massive noise, prompting teams to ignore gates or mass-suppress warnings.

A **baseline** snapshots state at a specific commit/version. From there, teams set quality gates preventing new findings or metric regressions.

### 4.1. The Ratchet Strategy

A phased approach:

1. Scan the codebase and save the baseline.
2. Triage existing findings by owner and risk.
3. Enforce gates on new code and modified lines.
4. Block increases in severe findings.
5. Pick legacy hotspots to pay down incrementally alongside roadmap work.
6. Lower the baseline after each verified improvement.

This is a **ratchet**: quality improves step by step without slipping backward from new code.

### 4.2. What Should Gates Check?

Example quality gates:

- No new dependency cycles introduced.
- No unresolved critical/high security findings added.
- No drop in branch coverage of critical modules below agreed thresholds.
- No new duplication above internal thresholds once semantics are confirmed identical.
- No breaking public API changes without versioning/approval.
- Relevant tests pass without significant flaky-rate spikes.

Thresholds must fit the tools and repository. Gates should not block a change over minor metric bumps if justified and risks are controlled.

### 4.3. Quality Gates Do Not Replace Review

Tools do not fully understand:

- Business invariants.
- Boundaries between bounded contexts.
- Contracts with external partners.
- Data migration impacts.
- Reasons an abstraction stays independent.

Gates provide guardrails; reviewers examine semantics, scope, and trade-offs.

## 5. Managing Suppressions and Waivers Responsibly

Suppressions can be necessary for false positives, generated code, or justified trade-offs. The danger is not having suppressions; the danger is suppressions lacking owners, scope, or review dates.

### 5.1. What Does a Good Waiver Need?

- Exempted rule/finding.
- Specific file, module, or code lines.
- Technical/business rationale.
- Evidence reviewed.
- Residual risk.
- Accountable owner.
- Review date or expiration condition.
- Link to issue/decision record if applicable.

### 5.2. Waiver Example

~~~text
Rule: cognitive-complexity
Scope: src/legacy/parser/parseLegacyFormat.ts
Reason: Parser implements a documented vendor grammar; splitting now
        would obscure the state machine and does not reduce change risk.
Evidence: Contract fixtures cover all supported grammar versions.
Residual risk: New vendor version may add branches.
Owner: Integration team
Review date: 2027-03-31
Exit condition: Vendor v1 support is retired or grammar changes.
Tracking: ARCH-241
~~~

This waiver is scoped and review-conditioned. It is not a blanket license to ignore the rule repo-wide.

### 5.3. Avoiding Broad Suppressions

These patterns are typically risky:

- Disabling a rule repo-wide because one file triggered a false positive.
- Adding suppression comments without rationale.
- Excluding entire folders holding both real source and generated code.
- Omitting owners or expiration dates.
- Copying suppressions into new code without review.

Use the narrowest suppression possible and revisit whenever code changes.

### 5.4. Expired Waivers Must Be Processed

When the review date arrives:

1. Check if the finding still exists.
2. Check if initial assumptions still hold.
3. Check whether owners/teams or contracts changed.
4. Decide to remove the waiver, renew with justification, or file a remediation task.
5. Update records and quality gates.

Renewal is not automatic. Re-examine evidence.

## 6. Code Review Prevents New Smells from Accumulating

Code review should not turn into line counting or reciting every rule. Reviews focus on behavior, responsibilities, dependencies, and change cost.

### 6.1. Risk-Grouped Review Questions

| Category | Question |
| --- | --- |
| Responsibility | Does the class/function have one clear reason to change? |
| Cohesion | Do methods and state serve a single capability? |
| Dependency | Does the module depend on abstractions at the right boundaries? |
| Duplication | Does similar code genuinely share semantics/owner? |
| Change impact | Does changing one policy force edits across many places? |
| Testability | Can behavior be tested without booting the whole system? |
| Compatibility | Do API/event/data contracts change? |
| Failure behavior | Are retries, timeouts, exceptions, and side effects clear? |

### 6.2. Reviewing Long Method

Never demand extraction solely because a method crosses a line count. Ask:

- Are there blocks namable as distinct business steps?
- Are multiple abstraction levels mixed in one function?
- Do branches change for different reasons?
- Can sections be tested independently without artificial coupling?
- Does extraction preserve transactions, error mapping, and side-effect ordering?

### 6.3. Reviewing Large Class

Look for field/method clusters and reasons to change:

- Does the class hold separate dependency clusters?
- Does one feature typically touch only a slice of state?
- Do methods belong to different owners/domains?
- Would splitting clarify APIs and lifecycles?
- Would it introduce shared mutable state or circular dependencies?

### 6.4. Reviewing Duplicate Code

Look past identical blocks:

- Same rule or merely same syntax?
- Same policy owner?
- Do both places change together?
- Does one side have different precision, rounding, or authorization rules?
- Would a shared abstraction hinder independent evolution?

### 6.5. Reviewing Feature Envy and Shotgun Surgery

For Feature Envy:

- Does the method read extensive state from another object and decide on its behalf?
- Is that domain behavior or application orchestration?
- Would Move Method place behavior closer to its invariants?

For Shotgun Surgery:

- Must one change request modify the same rule across multiple modules?
- Are those edit sites duplicated policy or legitimate boundary adapters?
- Can the decision be consolidated under one owner without creating a central god module?

### 6.6. Differentiating Review Comments

A good review comment states **risk and evidence**, then proposes an option. Example:

~~~text
The discount rule is repeated in checkout and refund. The two branches
currently use the same eligibility policy, and the last policy change
required updating both. Could we put the shared decision behind the
DiscountPolicy contract and keep the amount calculation local?
~~~

This comment explains rationale and suggests a boundary. It beats "DRY this" because it does not assume every duplication should be extracted.

## 7. Designing Change Checklists for Pull Requests

Checklists should stay short and change-relevant, never forcing every PR to answer dozens of inapplicable items.

### 7.1. Minimum Checklist

- [ ] Do behavior/API/event/data contracts change?
- [ ] Are new responsibilities and dependencies clear?
- [ ] Was a business rule copied or an abstraction introduced prematurely?
- [ ] Do tests protect key behaviors and failure paths?
- [ ] Are migrations, compatibility, and rollback addressed?
- [ ] Do new suppressions/waivers have owners and review dates?
- [ ] Do any metrics/observability need updating?

### 7.2. Extended Checklist by Change Type

| Change Type | Additional Checks |
| --- | --- |
| Domain policy | Invariants, edge cases, owner approval |
| API/event | Schema compatibility, versioning, consumers |
| Database | Migration, backfill, locking, rollback |
| Async workflow | Retries, idempotency, ordering, timeouts |
| Security | Authorization, tenant isolation, audit |
| Refactor | Behavior equivalence, test baseline, scope |
| Performance | Before/after profiles, load characteristics |

Never treat checklists as tick-box bureaucracy. When answering "not applicable," reviewers should see why.

## 8. Ownership: Who Maintains Which Part of the Design?

Unowned findings linger because nobody has authority to decide. Ownership does not mean one person writes every edit; it defines who understands contracts and can accept trade-offs.

### 8.1. Ownership Map

| Component | Owner | Critical Contracts | Backup Reviewer |
| --- | --- | --- | --- |
| Billing policy | Billing team | Money, rounding, tax | Finance domain reviewer |
| Order workflow | Order team | State, idempotency, events | Platform reviewer |
| Notification | Messaging team | Delivery, retries, templates | Product operations |
| Shared auth | Identity team | Permissions, tenant isolation | Security reviewer |

Illustrative example. Real projects need concrete owners and escalation channels.

### 8.2. When Ownership Is Missing

Do not automatically dump unowned code onto a platform team. Instead:

1. Identify the domain/capability the code serves.
2. Find which team modifies that part most often.
3. Confirm who has authority over its contracts.
4. Assign a temporary owner if ownership remains unclear.
5. Track resolving ownership as maintenance work.

### 8.3. Shared Modules Need Governance

Shared modules serve multiple teams. Without governance, they become dumping grounds for abstractions and bottleneck changes.

Minimum governance:

- Public API and compatibility policy.
- Owner/reviewer routing.
- Deprecation windows.
- Versioning and release notes.
- Inbound/outbound dependency rules.
- Process for breaking changes.

## 9. Architecture Fitness Functions

An **architecture fitness function** is an automated or periodic check catching architectural drift from chosen principles. It does not prove an architecture is perfect; it detects measurable regressions.

Examples:

- Domain modules do not import infrastructure implementations.
- Module A does not import Module B's private paths.
- No dependency cycles between packages.
- Public event schemas must carry versions.
- Only the application layer invokes the payment adapter.
- Certain boundaries cannot directly query another module's database.

### 9.1. Dependency Rule Example

~~~text
Allowed:
  order.application -> order.domain
  order.application -> order.ports
  order.infrastructure -> order.ports

Forbidden:
  order.domain -> payment.infrastructure
  billing -> order.private-internals
  notification -> billing.database
~~~

Rules must reflect actual architecture. Do not invent boundaries solely to multiply packages; boundaries should correspond to ownership, contracts, or independent changeability.

### 9.2. Fitness Functions Need Owners

A broken rule can block dozens of PRs and tempt teams to turn it off. For every rule, record:

- Who owns the principle?
- Why does the rule exist?
- What exactly does it check?
- How are false positives handled?
- Who approves exceptions?
- How is the rule updated when architecture evolves?

### 9.3. Fitness Functions Do Not Replace Design Review

Tools catch wrong import directions yet cannot tell if abstractions match domain semantics. Architectural review remains essential for high-impact changes, especially shifts in ownership or data boundaries.

## 10. Maintaining a Trustworthy Test Suite

Changeable design depends on trustworthy tests. A slow, flaky suite coupled to implementation details makes teams afraid to refactor.

### 10.1. Monitoring Test Health

| Signal | Possible Meaning | Action |
| --- | --- | --- |
| Rising flaky rate | Races, time dependencies, shared state | Isolate causes, inject clock, use deterministic fixtures |
| Rising runtime | Heavy integration setup or overly broad scope | Profile suite, parallelize safely, trim setup waste |
| Rising coverage with high escaped defects | Weak assertions or missing contract cases | Review test oracles, mutation testing, defect regressions |
| Tests needing heavy mocks | Unclear coupling or boundaries | Revisit ports, domain logic, and integration scope |
| Mass test failures on class rename | Tests coupled to implementation | Shift toward behavior/public boundaries where fitting |

### 10.2. Do Not Chase 100% Coverage Blindly

Coverage reveals unexecuted paths yet says nothing about assertion quality. Critical modules may justify deeper branch/property/contract tests than simple adapter files.

Prioritize:

- Domain invariants.
- Permission and tenant boundaries.
- Payment/financial calculations.
- State transitions.
- Retries/idempotency.
- Data migrations.
- Failure handling.

### 10.3. Flaky Tests Must Have a Lifecycle

When quarantining a flaky test:

- Log an issue and owner.
- Record failure rate/reproduction notes.
- Keep the test in an observed suite if appropriate.
- Set a remediation deadline.
- Never let quarantine become permanent storage.

Ignored flaky tests erode trust across all of CI, including reliable tests.

## 11. Observability Sustains Maintenance After Deployment

Refactoring is fully verified only when the team observes production behavior afterward.

Track per use case:

- Error rates by error category.
- p50/p95/p99 latency.
- Retries and duplicate counts.
- Pending/outbox lag.
- Reconciliation backlog.
- Resource leaks or reservation expirations.
- Consumer lag and dead-letter queues.
- Feature-specific defect/support tickets.

### 11.1. Metrics Must Tie to Hypotheses

If refactoring aimed to reduce duplicate events, track duplicate counts/deduplication. If aimed at reducing scattered-policy bugs, track recurring defect classes and edit-site counts per change request. Never cite CPU metrics to prove a cohesion improvement succeeded.

### 11.2. Logs Are Not a Dump for Everything

Record enough context to diagnose while avoiding:

- Secrets, tokens, sensitive payment data.
- Unnecessary PII.
- Massive payloads lacking retention policies.
- Duplicate logging at every layer inflating single-error counts.

Use correlation IDs, trace IDs, and appropriate domain identifiers to connect steps without leaking data.

## 12. Managing Technical Debt as a Portfolio of Decisions

Technical debt is not just ugly code. It is the future cost/risk created by a design choice, shortcut, or unresolved constraint.

A good debt item describes:

- **Location/scope**: module, class, workflow.
- **Cause**: decision or constraint creating the debt.
- **Current impact**: slow changes, defects, test friction, operational pain.
- **Cost of carrying**: likelihood and consequences.
- **Cost of remediation**: effort, migrations, compatibility.
- **Review trigger**: feature, incident, volume, or dependency change.
- **Owner**: responsible person/team.

### 12.1. Debt Register

| Debt Item | Evidence | Trigger | Owner | Next Action |
| --- | --- | --- | --- | --- |
| Tax logic duplicated | Two modules edit same rule; rounding drifted | Tax policy change | Billing | Extract policy after confirming semantics |
| High coupling in order service | Many callers and heavy test setup | Adding payment provider | Order | Separate ports/adapters per use case |
| Legacy parser waiver | Fixed vendor grammar, full tests | Vendor v2 or v1 retirement | Integration | Review waiver per release |
| Flaky notification tests | Timeouts/random failures | Worker runtime change | Messaging | Inject clock and fake broker |

### 12.2. A Debt Register Is Not an Unbounded Backlog

If the debt list only grows, the team stops reading it. Every quarter or release:

- Merge duplicate items.
- Close resolved items.
- Downgrade items lacking evidence.
- Fold needed items into feature work.
- Close intentionally accepted items.
- Keep a small set of high-risk items visible.

A debt item lacking a clear trigger, owner, or impact likely needs closing or re-investigation.

## 13. Weighing Carrying Cost vs. Remediation Cost

Not all debt is worth paying off immediately. Compare both costs:

**Cost of carrying**:

- How many extra places must every feature edit?
- How many related regressions/incidents occur?
- How badly are testing/reviews/deploys slowed?
- Are there security, data, or compliance risks?

**Cost of remediation**:

- Refactoring and testing effort.
- Migration/backfill.
- Consumer compatibility.
- Downtime/rollout.
- Risk of introducing bugs in big changes.

### 13.1. Decision Examples

A module triggers Large Class, yet changes once a year, has solid tests, and zero defects. Carrying cost is low; refactoring may not pay off.

A tax policy is copied in three places and every change triggers regressions. Carrying cost recurs per feature with financial impact; extracting the policy is worth investing in.

### 13.2. Estimate with Data, Not Annoyance

Use:

- Number of change requests touching the module.
- Review and rework time.
- Defects/incidents by root cause.
- Test setup/runtime.
- Time spent finding owners.
- Number of affected consumers.

Estimates need not be exact; they need to be solid enough to compare options and state assumptions.

## 14. Maintenance Cadence

Design maintenance requires a steady rhythm rather than happening only once code becomes unworkable.

### 14.1. Every Pull Request

- Review new behaviors, responsibilities, and dependencies.
- Block critical architectural regressions.
- Add tests for new behaviors/failures.
- Record new waivers only when genuinely needed.
- Prevent serious new findings from accumulating.

### 14.2. Every Sprint

- Inspect high-churn hotspots.
- Review defects/incidents with smell-related root causes.
- Address a few debt items tied to active feature work.
- Review flaky tests and CI failures.

### 14.3. Every Release

- Assess migrations, compatibility, and deprecations.
- Compare quality trends against baselines.
- Review architecture fitness failures and exceptions.
- Check dashboards for noisy alerts or stale rules.

### 14.4. Every Quarter

- Review the debt register and ownership map.
- Check expiring waivers.
- Pick a few hotspots backed by strong evidence.
- Assess test health and change lead time.
- Check whether boundaries/contracts still align with the roadmap.

Exact cadence depends on team size and release pace. What matters is having reviewers, outputs, and follow-ups.

## 15. Keeping Code Reviews Focused on the Change

Good reviews require sufficient time and context. Oversized diffs or missing behavior descriptions hinder spotting design risks.

### 15.1. What PR Descriptions Should State

- Problem and before/after behavior.
- Why structural changes are needed.
- Contracts/invariants that must hold.
- Tests run and scope.
- Migrations/compatibility if applicable.
- Residual risks and rollback steps.

### 15.2. Splitting PRs by Goal

When refactoring alongside changing behavior, consider:

- Separating behavior-preserving refactoring.
- Separating bugfixes/behavior changes.
- Or keeping one PR with separated commits, tests, and explicit rationale.

Not every task must be split across multiple PRs; the goal is helping reviewers distinguish structural changes from semantic changes.

### 15.3. Review Is Not a Veto for Personal Style

Distinguish:

- **Blocking**: contract violations, verified risk, missing critical tests.
- **Suggestion**: helpful readability improvement, non-mandatory.
- **Question**: missing context needing author explanation.
- **Nit**: minor style point without behavioral impact.

This convention stops teams from turning personal taste into quality gates.

## 16. Maintaining Architecture When Organization or Ownership Shifts

Designs can erode when teams reorganize, products grow, or shared platforms appear.

Monitor:

- Which modules lost owners?
- Which capabilities are edited by multiple teams simultaneously?
- Which public APIs are treated like internal APIs?
- Which dependencies were added for convenience across wrong boundaries?
- Are common packages accumulating domain logic from multiple contexts?
- Must one team seek approvals from too many teams for minor edits?

When ownership shifts, update:

- Code owners/review routing.
- Architecture maps.
- API/event contracts.
- Runbooks and escalation paths.
- Waiver/debt owners.
- Test ownership.

An unowned module can turn into an organization-scale Large Class: everyone drops logic there because nobody knows where else it belongs.

## 17. Measuring Maintenance Effectiveness Over Time

Measure before/after and trends, not just end-of-sprint snapshots.

### 17.1. Leading Indicators

Early signals:

- New dependency cycles.
- New severe findings in changed code.
- PR rework rate after review.
- Flaky test rate.
- CI duration.
- Unowned modules.
- Overdue waivers.

### 17.2. Lagging Indicators

Downstream outcomes:

- Escaped defects.
- Incident recurrence.
- Change failure rate.
- Mean time to restore.
- Feature lead time.
- Files/modules typically touched per change request.

### 17.3. Never Optimize a Single Metric in Isolation

If a team only targets lowering changed-file counts, they may cram everything into a god module. If optimizing only coverage, they may write weak assertions. If targeting only lower complexity, they may chop methods into meaningless helpers.

Combine metrics with review outcomes to avoid Goodhart's Law: once a metric becomes the sole target, it stops being a reliable measure.

## 18. Example: Maintaining Design Through a New Feature

Suppose the team needs to add an e-wallet payment method.

### Before Coding

- Identify the Payment capability and owner.
- Read existing provider contracts.
- Check whether payment logic is duplicated across Order, Subscription, and Refund.
- Check idempotency, timeouts, and reconciliation.
- Check existing tests and architectural boundaries.

### In the Pull Request

- Reuse the existing payment port if semantics fit.
- Avoid scattering provider conditionals across every caller.
- Test success, decline, timeout, and duplicates.
- Emit metrics/traces for provider outcomes.
- If current abstractions cannot represent wallet flows, propose an explicit contract change.

### Post-Release

- Monitor timeouts, duplicates, and reconciliation backlog.
- Check whether the feature forced multi-module edits.
- Check new waivers and the dependency graph.
- Log debt if future migration is needed.

### Review After Several Changes

If every new provider forces edits to the same cluster of files and grows branches, separating strategies/adapters or capability boundaries may be warranted. If providers genuinely differ in semantics, never force them behind an overly generic interface just to hide branches.

## 19. Traps in Design Maintenance

### Trap A — Making Zero Warnings the Goal

Teams may delete findings without impact, add suppressions, or invent abstractions just to satisfy metrics. Aim to lower risk and raise changeability.

### Trap B — Treating Every Warning as Debt to Fix

False positives, generated code, and intentional trade-offs can be valid. Triage before acting.

### Trap C — Ignoring Warnings Because Volume Is High

High noise does not mean every finding is useless. Filter by severity, owner, changed code, and evidence; tune tool configs if needed.

### Trap D — Disabling Rules Repo-Wide

One local false positive does not justify disabling a shared guardrail. Use narrow suppressions with review dates.

### Trap E — Waivers Without Expiration

Exceptions can linger forever even after assumptions shift. Require owners and revisit triggers.

### Trap F — Refactoring Every Code Smell on Sight

Out-of-scope edits raise regression risk and hurt PR reviewability. Log debt, prioritize by impact, and attach to relevant features.

### Trap G — Counting Lines to Measure Maintainability

Low LOC does not guarantee good cohesion or coupling. Evaluate responsibilities, dependencies, and change history.

### Trap H — Using Test Coverage as Certification

Coverage does not prove assertions are accurate. Inspect branches, mutations, contracts, and defects.

### Trap I — Neglecting Flaky Tests

Untrusted CI makes people ignore failures. Quarantine must carry owners and deadlines.

### Trap J — Ignoring Architectural Drift

Boundaries erode gradually through convenient imports. Fitness functions and review ownership catch drift early.

### Trap K — Bloated Technical Debt Registers

Lists lacking owners/triggers become note graveyards. Periodically merge, close, and reprioritize.

### Trap L — Never Re-Measuring After Refactoring

Without checking change lead time, defects, and dependencies post-fix, teams never know if the issue improved.

### Trap M — One Shared Abstraction Across All Domains

Reducing duplication by merging distinct policies makes independent evolution harder. Shared abstractions require shared semantics and owners.

### Trap N — Maintaining Only in "Spare Time"

Without cadence or budget, debt waits until incidents strike. Tie maintenance to features, sprints, and releases.

### Trap O — Failing to Update Ownership After Reorganizations

Stale code owners slow reviews and leave contract decisions stranded. Maintain ownership maps alongside team structures.

## 20. Decision Exercise: Fix, Monitor, or Accept?

For each scenario, choose **FIX NOW, PLAN, OBSERVE, ACCEPT, or INVESTIGATE**, and state evidence, owner, and review trigger.

### Scenario A — Long Method in a Rarely Changed Module

A 120-line method with moderate complexity, zero defects, rare edits, and clear tests.

**Hint:** OBSERVE. Log a finding if useful, yet no reason to prioritize refactoring. Revisit if new features make the method change frequently.

### Scenario B — Duplicate Tax Policy Causing Money Mismatches

Two modules copied the same policy; the latest change caused rounding mismatches between invoices and refunds.

**Hint:** FIX NOW/PLAN HIGH. Confirm contract, add regression tests, extract an owned policy, and audit historical data.

### Scenario C — Generated Class with Hundreds of Methods

Analyzer flags Large Class, yet the file is schema-generated.

**Hint:** FALSE POSITIVE/ACCEPT with narrow exclusion. Monitor the schema/generator rather than editing generated files.

### Scenario D — New Dependency Cycle

A PR introduces a cycle between Order and Billing. No bugs yet, though builds/tests are cross-coupled.

**Hint:** Block or require INVESTIGATE before merge if violating architecture rules. Find the right port/event boundary.

### Scenario E — Expired Waiver

A suppression created for a vendor adapter three months ago remains, though the vendor retired the old version.

**Hint:** Review immediately. Remove the waiver and refactor/remove the adapter if no consumers remain.

### Scenario F — Slight Drop in Coverage

A PR deletes redundant snapshot tests; branch coverage drops 1%, yet contract tests still protect critical behavior.

**Hint:** Evaluate test substance, not just percentages. Without lost protection, accepting with documented rationale is valid.

### Scenario G — Feature Envy in an Application Service

A service reads many aggregate fields to coordinate repository, events, and provider calls.

**Hint:** INVESTIGATE. This may be proper orchestration; identify domain decisions truly belonging to the aggregate before applying Move Method.

### Scenario H — Shotgun Surgery Across Multiple Adapters

A provider API change touches three mapping adapters, yet each adapter has its own schema.

**Hint:** May be valid boundaries rather than a smell. Check whether policy logic is duplicated or merely per-contract mapping.

### Scenario I — Flaky Test Quarantined Indefinitely

A payment integration test has failed randomly for six months with no owner.

**Hint:** Assign owner and deadline; determine test instability vs. product race condition. Never leave quarantine permanent.

### Scenario J — Zero Warnings Yet Rising Change Lead Time

The dashboard is green, yet every feature touches many modules and reviews drag on.

**Hint:** Investigate dependencies, cohesion, ownership, and co-change. Static warnings alone do not reflect overall changeability.

### Scenario K — Waiver for a Complex Parser

A parser has many branches, yet the grammar is fixed, test fixtures are thorough, and it never changes.

**Hint:** ACCEPT with expiration/trigger. Revisit if grammar changes or a new vendor version arrives.

### Scenario L — Large Class in Payment Orchestration

A large class with many dependencies, yet every method serves a single orchestration workflow with clear transaction and failure handling.

**Hint:** Do not split solely by LOC. Examine cohesion, reasons to change, collaborator lifecycles, and testability.

## 21. Sample Operating Record for Design Maintenance

~~~text
Review period:
- Sprint/release:
- Repository/module:
- Participants:

Signals:
- New findings:
- Confirmed risks:
- Defects/incidents:
- Change hotspots:
- Test health:
- Architecture violations:

Decisions:
- FIX NOW:
- PLAN:
- OBSERVE:
- ACCEPT:
- INVESTIGATE:

Waivers:
- Rule/scope:
- Reason/evidence:
- Owner:
- Review date:
- Exit condition:

Debt:
- Item:
- Impact/cost:
- Trigger:
- Owner:

Success criteria:
- Behavior/risk to improve:
- Metric/evidence:
- Review date:
- Remaining trade-offs:
~~~

## 22. Design Maintenance Checklist

- [ ] Is the goal improving changeability/reliability rather than zero warnings?
- [ ] Are findings triaged before creating tasks?
- [ ] Is prioritization based on impact, exposure, evidence, and effort?
- [ ] Do baselines separate legacy findings from new regressions?
- [ ] Do quality gates protect changed code and critical architecture rules?
- [ ] Do suppressions have narrow scope, rationale, owner, and review date?
- [ ] Do code reviews inspect responsibilities, dependencies, contracts, and failure behavior?
- [ ] Do PR checklists match change types without becoming bureaucratic theater?
- [ ] Does every critical module have an owner and backup reviewer?
- [ ] Do architecture fitness functions have rationales and maintainers?
- [ ] Is test health tracked across flaky rate, runtime, and assertion quality?
- [ ] Can observability confirm refactorings post-deployment?
- [ ] Do technical debt items include evidence, cost, triggers, and owners?
- [ ] Is the debt register pruned and reprioritized periodically?
- [ ] Does maintenance follow a cadence across sprints/releases/quarters?
- [ ] Is success evaluated via defects, change lead time, impact, and testability?
- [ ] Can accepted trade-offs be revisited when context shifts?

**Takeaway:** Design maintenance is not a campaign to erase every warning. Triage findings, prioritize evidenced risks, prevent new code from degrading quality, and address legacy hotspots based on real cost. Quality gates, waivers, code reviews, ownership, test health, and debt registers work only when owned and reviewed on a clear cadence. Measure outcomes by the ability to add features, isolate failures, and change safely; keeping a justified warning is sometimes a wiser decision than refactoring solely to turn a dashboard green.
