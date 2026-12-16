# Deciding to Keep Code As-Is When Cost or Risk Outweighs Current Benefit

> **Chapter:** Prioritization and Technical Debt  
> **Focus:** Identifying a code smell does not mean refactoring immediately. Sometimes modifying a stable module costs more effort, creates more regression risk, or disrupts the roadmap more than any immediate maintainability gain it could yield. This lesson guides evaluating **fix cost, defect probability and impact, change frequency, blast radius, testability, remaining lifetime, and future option value**—so you can deliberately decide to keep code as-is, mitigate risk, and set revisit conditions. "Not refactoring yet" is an engineering decision requiring evidence, an owner, and triggers—not ignoring the issue.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **detecting a smell does not automatically lead to refactoring**.
2. Weigh expected benefit against implementation, testing, migration, operational costs, and regression risk.
3. Evaluate a smell by change frequency, blast radius, defect history, module criticality, and remaining lifetime.
4. Distinguish **deliberate keeping as-is**, **conditional deferral**, **accepting technical debt**, and **unowned neglect**.
5. Choose risk-mitigation measures when deferring refactoring: characterization tests, monitoring, documentation, boundary protection, ownership, and change limits.
6. Document decisions with concrete evidence, options, trade-offs, owner, review date, and triggers.
7. Revisit decisions when churn, incidents, roadmap, dependencies, or cost of change shift.

## 1. Code Smells Are Signals to Evaluate, Not Commands to Refactor

A class with multiple responsibilities, a long method, or two similar snippets can raise the cost of change. Yet that cost is not identical across all modules.

Consider two cases:

- A `LegacyCsvExporter` that is long and hard to read, yet runs only once per quarter to generate archive files for a retiring system. It has output tests, rarely changes, and sits outside critical transaction paths.
- A shorter `EnrollmentPolicy` edited weekly that governs registration eligibility and has copies across API, worker, and admin tool. A small discrepancy can create invalid enrollments.

Looking only at LOC or warning counts easily misprioritizes. The first case has a clear smell yet low immediate refactoring benefit; the second demands priority even if its metrics look unremarkable.

**Deciding to keep code as-is** means the team confirmed the smell and understands the risk; compared fixing versus not fixing; recorded why keeping it fits current context; selected mitigations; and assigned an owner plus a revisit time/condition.

It does not mean declaring the code perfect or granting permanent immunity.

## 2. Four Distinct Decisions

| Decision | Meaning | What Is Required |
| --- | --- | --- |
| **Deliberate keep as-is** | Smell understood, yet current fix benefit is lower than cost/risk. | Evidence, rationale, mitigations, and triggers. |
| **Planned deferral** | Refactoring is beneficial, yet not top priority right now. | Owner, backlog item, prioritization criteria, and revisit timing. |
| **Accept technical debt** | Team accepts added cost/risk to achieve another goal. | Debt description, scope, impact, owner, and repayment/review strategy. |
| **Uncontrolled neglect** | Finding unexamined, no owner, no plan. | Not a defensible engineering decision. |

A decision that makes sense this quarter may stop making sense once the product scales. What matters is recording **the context that makes the decision valid at that point in time**.

## 3. Comparing Costs and Benefits

Do not ask only "Will refactoring make the code prettier?" Ask "Which cost or risk will this change reduce, over what horizon, and is it worth the transition cost?"

### 3.1. Refactoring Costs

Account for far more than coding time:

- **Discovery:** understanding legacy behavior, callers, data flow, hidden dependencies, and invariants.
- **Implementation:** splitting modules, changing APIs, moving data, or updating consumers.
- **Verification:** characterization, regression, contract, integration, and performance tests.
- **Migration:** data moves, backfills, versioning, compatibility, or dual-read/write.
- **Deployment:** rollouts, feature flags, rollback plans, cross-service/team coordination.
- **Operational risk:** incidents, latency, resource usage, data inconsistency, and recoverability.
- **Opportunity cost:** engineering capacity unavailable for features, security, reliability, or other customer goals.

### 3.2. Expected Benefits

Benefits can include cutting edit time and files touched; reducing defects, regressions, and incidents; improving testability and swappability; lowering onboarding/review cost; unlocking roadmap delivery; and reducing security, data, or compliance risk.

Not every benefit translates cleanly into dollars. Use estimates with explicit assumptions and uncertainty ranges rather than inventing false precision.

### 3.3. Practical Comparison Framework

| Factor | Question | Suggested Evidence |
| --- | --- | --- |
| Change frequency | How often does the module change and why? | 3–6 months of PRs/commits, roadmap. |
| Cost of change | How many files, reviews, and tests does each edit require? | Cycle time, PR size, review notes. |
| Defect history | Is the smell linked to real incidents/regressions? | Bugs, rollbacks, support tickets. |
| Blast radius | How many users/data/systems suffer if broken? | Dependency graph, criticality, impact analysis. |
| Testability | Can old behavior be verified reliably? | Behavior coverage, test reliability. |
| Refactor cost | How many consumers/data contracts must change? | Spike, dependency inventory, migration plan. |
| Lifetime | How long will the module stay alive and used? | Sunset plan, product roadmap. |
| Reversibility | Can it roll back or migrate incrementally? | Feature flags, adapters, expand/contract plan. |
| Alternative | Is there a cheaper way to cut risk? | Tests, monitoring, boundaries, documentation. |

## 4. Structured Risk Estimation

Risk is typically examined through **likelihood** and **impact**. This is a prioritization lens, not a precise probability calculation when data is sparse.

### 4.1. Likelihood and Impact Matrix

| Likelihood | Low Impact | Medium Impact | High/Critical Impact |
| --- | --- | --- | --- |
| Low | Monitor | Record | Consider protective safeguards |
| Medium | Monitor periodically | Schedule | Prioritize mitigation |
| High | Schedule | Prioritize fixing | Handle urgently per risk policy |

Never use "rarely changes" to keep code as-is when failure consequences are catastrophic. Rarely executed code governing access control or data migrations can still require strict safeguards.

### 4.2. Distinguish Risk from Certainty

"This method could cause bugs" is a vague claim. "Across the last three edits, every eligibility update had to touch three copies; once this caused invalid enrollment permissions" is concrete evidence.

When data is missing, label it a hypothesis and plan verification: review callers, add logging, write tests, run a spike, or observe the next change.

### 4.3. Risk Exposure Is Not an Absolute Number

\[
\text{Risk score} = \text{Likelihood band} \times \text{Impact band}
\]

For example, likelihood and impact each range from 1 to 5. A score of 16 does not mean risk is literally twice 8; it simply orders items within one rubric. Record band descriptions and evidence alongside any number—never the number alone.

## 5. Change Frequency and Remaining Lifetime

A smell usually warrants action when sitting in code that changes continuously. Conversely, code that rarely changes may stay untouched if no major risk exists.

### 5.1. Hotspots Matter More Than Line Count Alone

Combine churn, complexity, defect history, change coupling, and criticality. A high-complexity yet unchanging method may rank below a high-churn, bug-prone module even if the latter's complexity metric looks moderate.

### 5.2. Sunset Horizon

If a module retires in one month, a large refactoring unlikely pays back its cost. Still, handle data export, security patches, auditing, rollback, support, and migration.

"Retiring soon" is valid rationale only with a **credible sunset plan**, owner, timeline, and fallback if retirement slips. If the legacy system lingers two more years, revisit the decision.

### 5.3. New Code vs. Legacy Code

Avoid compounding old debt when adding features. You can leave legacy intact behind an adapter/contract while writing new code inside clean boundaries. That shrinks blast radius and creates a gradual exit path.

## 6. Example 1: Keeping a Rarely Changed Long Method

Suppose `LegacyCsvExporter.exportQuarterlyArchive()` is 180 lines long, full of encoding and quoting branches for an old partner format.

Evidence:

- Runs only quarterly.
- Partner froze the format and golden-file tests exist.
- Replacement system is scheduled in 10 weeks with a migration owner.
- Zero incidents in 18 months.
- Refactoring estimates 5–7 days because encoding logic couples to multiple legacy callers.
- A regression could corrupt archive files, yet checksums and output reconciliation already run.

The decision can be **keep until sunset**, provided no new formats/features enter the old exporter when the replacement can handle them; golden-file tests and checksums stay active; an owner monitors each quarterly run; sunset date and slip triggers are recorded; and this case is never cited to excuse unrelated Long Methods.

This is not concluding 180 lines is good. It is deciding structural edits right now do not yield benefits commensurate with cost and remaining lifespan.

## 7. Example 2: Not Keeping a Duplicated Business Rule

Three services copied `canEnroll()` logic and already returned inconsistent results. Churn is high, policy keeps evolving, and mismatches compromise enrollment permissions.

Here, the benefit of a single policy owner likely exceeds extraction cost. If migration is wide, step carefully: add characterization tests; pick domain owner and contract; migrate one consumer; compare results in parallel if appropriate; migrate remaining consumers; delete copies after verifying zero callers remain.

Keeping as-is can remain a temporary decision while contracts are clarified, provided duplication growth is blocked and an owner/revisit condition exists.

## 8. Example 3: Large Class in a Stable Yet Critical Module

A large `PaymentSettlementCoordinator` rarely changes, yet handles money and irreversible side effects. Low frequency does not prove low risk.

Before refactoring, check invariants for amount/currency/ledger/settlement ordering; transaction boundaries and idempotency; tests for timeouts after provider acceptance; audit trails and reconciliation; and swappability of adapters without altering settlement semantics.

You may defer splitting the class immediately if characterization tests and rollback strategies are missing. Yet prioritize **risk containment**: add tests, audits, monitoring, change restrictions, and a spike plan. Never cite "rarely edits" to ignore criticality.

## 9. Mitigations When Deferring Refactoring

| Mitigation | When Useful | Limitations |
| --- | --- | --- |
| Characterization tests | Legacy behavior is complex yet must be preserved. | May lock in existing bugs; expected behavior still needs confirmation. |
| Contract tests | Many consumers depend on an API/module. | Does not verify every runtime integration nuance. |
| Monitoring/alerts | Risk surfaces through metrics/logs. | Detects after impact; does not prevent failure. |
| Adapter/facade | Need to isolate legacy and keep API stable. | Adds indirection; requires a genuine boundary. |
| Feature flags | Need gradual rollout or quick rollback. | Flags need owners and cleanup dates. |
| Change freeze/scope limit | Rarely changed module with critical risk. | Can slow roadmap; unsuitable long-term everywhere. |
| Pair review/owner approval | Knowledge sits with few people. | Creates bottlenecks unless knowledge spreads. |
| Runbook/documentation | Ops needs failure modes and recovery steps. | Never substitutes for code correctness. |
| Reconciliation jobs | Side effects or data can drift. | Needs reconciliation criteria and mismatch handling. |
| Backups/rollback plan | Hard-to-reverse migrations or edits. | Backups must undergo real restore tests. |

### 9.1. Match Mitigation to Risk

- Logic regression: characterization/contract tests.
- Provider failures: timeouts, retry policies, idempotency, alerts, and reconciliation.
- Missing ownership: assign owner, review gate, and runbook.
- Exposed dependencies: add facade/adapter at boundary to cap new consumers.
- Continuous churn: prioritize refactoring backlog and block new copies.

Do not add monitoring for unobservable failure modes; do not add snapshot tests unless they assert meaningful behavior.

## 10. Future Option Value

A small change today can open a safer path for a larger change tomorrow. Conversely, a big refactoring can foreclose options or inflate rollback cost.

For instance, placing a `ProgressReader` facade around a legacy repository can be cheaper than migrating all database access. It keeps new consumers on a clean contract while legacy storage swaps out gradually when needed.

Assess option value by asking: does keeping as-is make future refactoring harder; can a small boundary block new coupling; is there an incremental migration path or only big-bang; can old APIs stay during transition; does today's choice lock us into a vendor or schema?

Sometimes **skipping a full refactoring while adding a small seam** is the best move. Do not frame choices as strictly "fix everything" or "do nothing."

## 11. Technical Debt and Carrying Cost

Technical debt is future cost arising from a design/implementation choice. Some debt is taken on intentionally to deliver value early; some accumulates from time pressure or oversight.

### 11.1. Principal and Interest

- **Principal:** effort needed to fix or remove the underlying issue.
- **Interest:** cost paid whenever work touches the issue—extra tests, workarounds, reviews, incidents, onboarding, and coordination.

A module with high principal yet nearly zero interest can stay untouched for a long time. A small duplicated rule with low principal causing monthly defects may deserve immediate action.

### 11.2. Not Every Compromise Is Debt to Repay Now

Simplification makes sense when needs do not exist yet and future abstractions remain unclear. Log debt only when there is **concrete cost/risk** or an obligation to revisit. Do not build an endless backlog for every imperfect line.

### 11.3. Debt Needs an Owner

Without an owner, nobody tracks interest, triggers, or repayment plans. Owners can be teams/module stewards rather than single individuals; what matters is knowing who updates the decision.

## 12. Prioritizing Between Refactoring and Other Work

Refactoring competes with features, reliability, security, compliance, and operations. Prioritize by impact and timing, not annoyance while reading code.

### 12.1. A Simple Rubric

Score each factor 1–5 and attach evidence:

| Factor | What a High Score Means |
| --- | --- |
| Change frequency | Code area changes frequently. |
| Defect/incident impact | Failures have severe or recurring consequences. |
| Blast radius | Many consumers/data/systems affected. |
| Strategic relevance | On roadmap or core capability. |
| Cost of delay | Deferral rapidly raises cost or risk. |
| Refactor feasibility | Clear tests, boundaries, and rollout path exist. |

Avoid mechanically summing correlated factors. A critical security risk must follow policy regardless of a low composite score.

### 12.2. Weighing Against Features

Ask whether the feature depends on the smelly module; whether refactoring first cuts feature cost; whether minimal refactoring can ride alongside the feature; whether deferring constrains feature scope; and whether mandatory compliance/security deadlines apply.

Apply a bounded **boy scout rule**: improve directly related parts while editing, without expanding the PR into an untested, out-of-scope overhaul.

### 12.3. Do Not Prioritize by LOC or Warning Count

A 2,000-line module may be stable and well covered; an 80-line module may govern critical access control and change weekly. Prioritize by actual risk and cost.

## 13. When Does Keeping As-Is Stop Being Valid?

Set explicit triggers so decisions are not forgotten:

- Churn exceeds an agreed threshold in a cycle.
- Incidents/defects link back to the smell.
- New consumers or features expand blast radius.
- Migration/deprecation begins or sunset slips.
- Workaround/review cost exceeds initial estimates.
- Owning team changes or the sole expert leaves.
- Tests no longer guard invariants after edits.
- Dependencies/vendors hit EOL or security advisories.
- Volume/load growth raises performance risk.
- Roadmap shifts make refactoring cheaper.

Triggers should be measurable or event-driven. "Revisit when we have time" is not an actionable trigger.

## 14. Recording the Engineering Decision

A brief decision record tells future readers this was intentional rather than forgotten.

~~~text
Decision: KEEP_AS_IS | DEFER | REFACTOR_NOW
Date:
Module / smell:
Context and affected callers:
Evidence:
Options considered:
Estimated refactor cost:
Expected benefit:
Likelihood and impact:
Decision rationale:
Mitigations:
Owner:
Review date:
Revisit triggers:
Related issue / PR:
~~~

### 14.1. Sample Decision Record

~~~text
Decision: KEEP_AS_IS_UNTIL_SUNSET
Module: LegacyCsvExporter
Smell: Long Method / conditional formatting
Context: Quarterly archive export; replacement migration scheduled in 10 weeks.
Evidence: Stable format, golden-file tests, no incidents in 18 months.
Options: Refactor now (estimated 5-7 days); keep with safeguards; accelerate replacement.
Rationale: Refactor cost is unlikely to be recovered before planned retirement.
Mitigations: Keep golden-file tests and checksum; restrict new formats; monitor quarterly job.
Owner: Data Platform
Review date: Before next archive run
Triggers: Migration slips beyond 10 weeks, output mismatch, new format request.
~~~

The example uses hypothetical data to show structure. In real projects, cite verified milestones and evidence.

## 15. Common Flawed Decisions

### 15.1. "It Works, So Don't Touch It"

Working today proves neither low change cost nor protected behavior. Check churn, defect history, tests, and criticality.

### 15.2. "Nobody Touches It, So Zero Risk"

Rarely edited code can still harbor critical security/data risks. Frequency is one factor, not the entire decision.

### 15.3. "We're Rewriting Soon, So No Tests Needed"

Rewrites slip or miss consumers. Existing tests define behavior to preserve during migration and catch regressions before sunset.

### 15.4. "Refactoring Always Pays Off Long-Term"

Long-term payoff depends on system lifespan, future edits, payback horizon, and new migration risks. Not every abstraction pays off.

### 15.5. "Too Expensive, Leave It Alone"

High cost must be weighed against risk exposure. If a smell corrupts permissions, money, or data, put mitigations or safer alternatives in place.

### 15.6. "We Logged Debt, So We're Done"

Tickets do not cut interest by themselves. Assign an owner, review trigger, mitigations, and track whether real costs rise.

## 16. Comparison Scenarios

### A — Long Method in a Sunsetting Exporter

Long exporter, frozen format, golden tests, replacement nearly finished. Keep until sunset, restrict edits, monitor runs.

### B — Long Method on the Payment Path

Rarely edited method performs charging, ledger writes, and booking updates; failures risk financial drift. Do not keep solely for low churn. Prioritize characterization tests, idempotency, and failure analysis.

### C — Short Duplicated Policy Changing Frequently

Three copies of an eligibility rule diverged in recent PRs. Prioritize a single owner due to high interest and defect risk.

### D — Stable, Non-Critical Large Class

Class holds internal reporting helpers, few consumers, zero defect history. Record it, watch churn, and wait for related changes rather than splitting now.

### E — Large Class Owning Sensitive Data

Class has few methods yet manages permissions, audits, and personal-data exports. Criticality is high; inspect access boundaries and audits even if full refactoring waits.

### F — Refactoring Requiring Data Migration

Splitting a module requires schema edits and backfilling huge tables. Use expand/contract migrations, compatibility adapters, and phased rollout; if rollback is unsafe, defer under controls.

### G — Module Coupled to an End-of-Life Vendor

Boundary refactoring avoids vendor lock-in. Trigger is EOL date/security advisory; value rises rapidly near that milestone.

### H — High Complexity Metrics Yet Strong Tests

Parser branches match a stable grammar, tests are thorough, and changes are rare. Keep, document rationale, and revisit if grammar expands.

### I — Weak Tests Making Refactoring Too Risky

Legacy logic lacks characterization tests. Start by adding output/contract tests and observing behavior before restructuring.

### J — Roadmap Feature Coupled to a Smell

A new feature must edit the same class in multiple spots. Perform minimal refactoring before/alongside to cut feature cost, keeping scope tight and tested.

### K — Sunset Slips

System slated for removal in 10 weeks slipped 6 months. Original keep rationale expired; re-evaluate interest cost and refactor incrementally.

### L — Zero Incidents Yet High Blast Radius

An access-control policy never failed yet serves many services. Use threat/risk analysis and contract tests; never wait for the first incident.

### M — Hard-to-Rollback Refactoring

Simultaneous edits to API, schema, and consumers. Consider seams/adapters and expand-contract to preserve rollback; if data cannot be protected, slice rollout further.

### N — Sole Owner Leaving the Team

Code rarely changes yet knowledge is concentrated. Prioritize docs, pairing, runbooks, and tests first; then assess refactoring.

### O — Smell Causing Zero Observable Cost

Code looks messy yet changes fast, tests easily, and causes zero defects. Log lightly or skip creating a debt item until concrete risk arises.

### P — Feature Flags Keeping Migration Safe

Refactoring can roll out by consumer cohort and revert. High reversibility lowers cost/risk and can raise priority.

### Q — Technical Debt with Climbing Interest

Every change requires workarounds and an extra review day. Despite large principal, compounding interest can justify early refactoring.

### R — Security Fix Competing with Refactoring

A smell has no security impact while a security patch faces a deadline. Prioritize security obligations without expanding patch scope; document the refactoring and schedule revisit after patching stabilizes.

## 17. Self-Check Exercises

### Exercise 1 — Ugly Code That Rarely Changes

Long exporter, quarterly run, golden tests, upcoming sunset. **Hint:** Deliberate keeping fits; needs owner, safeguards, and slip trigger.

### Exercise 2 — Short Code That Is Critical

A 20-line access policy has multiple copies. **Hint:** Prioritize by blast radius/defect impact, not LOC.

### Exercise 3 — Multi-Day Refactoring

Migration changes schemas and many consumers. **Hint:** Compare cost/benefit; evaluate expand-contract, adapters, and phased rollout; high cost does not automatically mean keep forever.

### Exercise 4 — No Tests

Legacy module is hard to refactor because behavior is unknown. **Hint:** Start with characterization tests and observation, not a sudden overhaul.

### Exercise 5 — Low-Interest Debt

Unchanging, defect-free module with messy structure. **Hint:** Skip creating debt items without concrete cost/risk; monitor if context shifts.

### Exercise 6 — High-Interest Debt

Every policy edit touches four copies and adds review days. **Hint:** Recurring cost may exceed refactoring principal; prioritize shared ownership.

### Exercise 7 — Uncertain Sunset

Retirement plan lacks dates, owners, or migration progress. **Hint:** Do not rely on "retiring soon" as rationale; verify sunset plan or re-evaluate.

### Exercise 8 — Accepting Risk

Team keeps a high-complexity parser while testing every grammar variant. **Hint:** Log accepted risk, evidence, owner, and trigger when grammar changes.

### Exercise 9 — No Incidents Yet

High-blast-radius module with zero failures so far. **Hint:** Low historical frequency does not erase impact; assess threats, criticality, and mitigations.

### Exercise 10 — Upcoming Feature

New feature touches a smelly module. **Hint:** Compare upfront/concurrent refactoring against workarounds; keep scope tight and test behavior.

### Exercise 11 — Owner Leaving

Stable code understood by only one person. **Hint:** Transfer knowledge via runbooks, tests, and ownership; revisit structure if single-person dependency persists.

### Exercise 12 — Metric Improves

Complexity drops after splitting methods, yet defects rise. **Hint:** Metrics do not capture behavior; check semantics, tests, and root causes.

### Exercise 13 — Cannot Roll Back

Refactoring alters API and schema together. **Hint:** Build compatibility layers, expand-contract, or split rollout; if data cannot be protected, defer and mitigate.

### Exercise 14 — Feature Flag

Consumers can switch in cohorts and roll back. **Hint:** Higher reversibility makes refactoring safer; flags need owners and cleanup dates.

### Exercise 15 — Analyzer Warning Only

Tool flags Large Class with no evidence of multiple reasons to change. **Hint:** Inspect cohesion, callers, churn, and invariants before deciding.

### Exercise 16 — Orphaned Debt Ticket

Debt item sat two years untouched. **Hint:** Assign owner, review date, and triggers—or close if real risk/cost vanished.

### Exercise 17 — Security Deadline

Refactoring helps, yet a security patch must ship immediately. **Hint:** Prioritize security obligation without widening patch scope; record decision and post-patch revisit date.

### Exercise 18 — Unclear Long-Term Benefit

Team wants a generic abstraction for hypothetical variants. **Hint:** Avoid speculative refactoring; wait for real consumers/requirements or build a small seam valuable today.

## 18. Decision Record Template and Checklist

| Field | What to Record |
| --- | --- |
| **Smell/module** | Finding, location, and affected scope. |
| **Evidence** | Churn, PRs, incidents, callers, tests, metrics, and roadmap. |
| **Options** | Refactor now, split incrementally, keep as-is, other mitigations. |
| **Cost** | Implementation, verification, migration, deployment, opportunity cost. |
| **Benefit** | Which change cost, defects, coupling, or risks drop? |
| **Risk** | Likelihood, impact, blast radius, and uncertainty. |
| **Decision** | Keep, defer, refactor now; concrete rationale. |
| **Mitigation** | Tests, monitoring, adapters, scope limits, runbooks. |
| **Owner** | Accountable team/individual tracking it. |
| **Review date** | Revisit date. |
| **Trigger** | Event/metric reopening the decision. |
| **Related work** | Issues, PRs, ADRs, migrations, or sunset plans. |

### 18.1. Checklist Before Keeping Code As-Is

- [ ] Smell, callers, and context verified?
- [ ] Metric signals separated from real risks?
- [ ] Cost of edits, tests, migrations, and rollout estimated?
- [ ] Likelihood, impact, criticality, and blast radius evaluated?
- [ ] Churn, defect history, and remaining lifespan reviewed?
- [ ] Incremental refactoring compared against cheaper mitigations?
- [ ] Appropriate tests/monitoring/boundaries protecting against risk?
- [ ] Owner, review date, and measurable triggers recorded?
- [ ] Sunset/roadmap assumptions backed by evidence and accountability?
- [ ] Plan in place to revisit if cost or risk shifts?

## 19. Key Takeaways

- **Smells are signals, not orders to refactor.** Decisions depend on context, cost, and risk.
- **Compare full costs:** discovery, implementation, tests, migration, deployment, operational risk, and opportunity cost.
- **Assess expected benefits:** change frequency, defect history, blast radius, criticality, roadmap, and remaining lifetime.
- **Deliberately keeping code as-is differs from neglect.** It needs evidence, rationale, mitigations, owner, review date, and triggers.
- **Low frequency does not erase criticality.** Access control, money, or data code may require strong safeguards despite rare edits.
- **Mitigate when deferring refactoring:** characterization/contract tests, monitoring, adapters, runbooks, change limits, and reconciliation.
- **Preserve future option value:** small seams, compatibility layers, and phased rollouts often beat big overhauls or total inaction.
- **Watch technical debt interest.** Recurring workarounds, reviews, and defects can invalidate a keep-as-is decision.
- **Revisit when context changes:** incidents, churn, roadmap, sunset slips, ownership, or dependency shifts.

Before leaving a code smell untouched, ask: **"If unfixed, what concrete cost or risk arises and who bears it?", "Is there a cheaper way to control risk?", "What event invalidates this decision?"**. When answered and documented, keeping code as-is can be a responsible engineering choice; without evidence, owner, or triggers, it is merely neglected debt.
