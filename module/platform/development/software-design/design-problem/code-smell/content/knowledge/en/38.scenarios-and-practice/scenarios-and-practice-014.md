# Explaining a Decision to Keep a Smell Based on Context and Risk

## Learning Objectives

After this lesson, you will be able to:

- Explain why a code smell is a signal requiring evaluation, not a mandatory bug fix.
- Distinguish a deliberate decision to keep code as-is from ignoring a problem or deferring without an owner.
- Evaluate a smell across impact, likelihood, blast radius, change frequency, detectability, and fix cost.
- Interpret structure in the context of module role, domain semantics, lifecycle, transactions, generated code, and roadmap.
- Identify cases where a superficial signal exists while real risk is low or well controlled.
- Look for counter-evidence before proposing a refactoring.
- Choose among keeping as-is, keeping with mitigations, accepting time-bounded debt, investigating further, or refactoring.
- Document decisions using verifiable reasoning: context, evidence, trade-offs, owner, revisit triggers, and reversal conditions.
- Defend a decision to keep code in code review without turning it into a permanent exemption.
- Revisit decisions when callers, change frequency, impact, or constraints shift.

## 1. A Code Smell Is Not a Mandatory Refactoring Order

A code smell is a signal that a structure may make code harder to understand, test, or modify. Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery all warrant attention, yet the smell name alone does not describe actual risk in a concrete system.

A long method inside a stable parser can be clearer than dozens of tiny methods split per token. A class with many collaborators may be an application orchestrator with a clear coordination role. Two similar-looking snippets may belong to bounded contexts with distinct semantics. A method reading data from another object may be making a decision spanning multiple aggregates.

Therefore, the technical question is not only:

- Is there a smell?

It is also:

- What cost or risk does this smell pose in the current system?
- In which flow can that risk materialize?
- Does this code change frequently?
- What is the consequence if something goes wrong?
- What safeguards currently control the risk?
- Could refactoring introduce a larger new risk?
- What would make keeping it as-is unreasonable?

**Keeping a smell can be a sound engineering decision when backed by context, evidence, controls, and clear revisit conditions.** It is not a claim that the code is perfect; it is a decision about acceptable risk right now.

## 2. Distinguishing Four Frequently Confused States

| State | Meaning | Example |
| --- | --- | --- |
| **Deliberate keep** | Evaluated and found current refactor benefit is lower than cost/risk | Parser has a long method, yet grammar is stable, pure, and thoroughly tested |
| **Keep with mitigations** | Not refactored yet, yet guarded by added tests, monitoring, guards, or edit constraints | Legacy adapter kept during migration with contract tests and an owner |
| **Time-bounded accepted debt** | Risk persists with an assigned owner and explicit revisit trigger | Keep duplicated rule until both consumers finish migration |
| **Unmanaged neglect** | No evaluation, owner, safeguards, or trigger | Warning sitting for releases while nobody knows what it means |

Only the first two or three states reflect responsible engineering decisions. Unmanaged neglect does not become a valid decision merely because the code has existed for years.

### 2.1. Keeping As-Is Does Not Mean Exempt Forever

A reasoned exception must specify:

- Which exact code is kept.
- Which smell or risk was identified.
- Why it is not being refactored now.
- What evidence supports the decision.
- What mitigations control the risk.
- Who owns the decision.
- When or under what conditions it must be revisited.

Never write a blanket comment like "legacy, do not touch." Legacy is context, not evidence.

## 3. Evaluating by Risk Rather Than Metric Prominence

A smell can score very high on metrics while carrying low impact; a subtle issue can cause major damage if it sits on a payment, authorization, or data-migration path.

A pragmatic evaluation examines at least six dimensions:

### 3.1. Impact If a Failure Occurs

- Can it cause data loss or corruption?
- Can it create duplicate transactions or financial loss?
- Can it bypass authorization checks?
- Can it disrupt service availability or breach SLAs?
- Can it distort historical records, audits, or reports?

### 3.2. Likelihood of Occurrence

- Have similar bugs happened before?
- Are trigger conditions easy to hit?
- Are there many hard-to-reason-about branches or states?
- Do current tests cover critical cases?
- Does the code change often?

### 3.3. Blast Radius

- One method or multiple modules?
- One request or multiple tenants?
- Are external repository consumers affected?
- Can a discrepancy propagate through events, background jobs, or persisted data?

### 3.4. Change Frequency

Complex yet stable code can cost less than simple code edited daily.

Inspect change history by change type rather than raw commit counts. Generated code, formatting sweeps, and merges inflate churn without reflecting maintenance risk.

### 3.5. Detectability and Recovery

- Do tests catch defects before release?
- Does monitoring detect production failures?
- Is rollback or forward-fix available?
- Can data be reconciled and repaired?
- Is there a sufficient audit trail for investigation?

Low detectability increases risk even when failure likelihood seems modest.

### 3.6. Refactoring Cost and Risk

- Does it require API, schema, or event changes?
- Must multiple consumers migrate?
- Does it alter transactions, locking, or lifecycles?
- Is the baseline test suite strong enough?
- Could refactoring introduce dependency cycles or flawed abstractions?
- Is there a safe release window?

Refactoring is itself a risky change. Never assume eliminating a smell automatically reduces total risk.

## 4. Decision Matrix: Keep vs. Refactor

The table below is a discussion aid, not an absolute scoring formula.

| Context | Current Risk | Refactor Cost | Typically Reasonable Direction |
| --- | --- | --- | --- |
| Stable code, few callers, solid tests | Low | Medium/High | Keep as-is; record short rationale |
| Stable code, high failure consequence | Medium/High | High | Keep with mitigations; boost verification and plan ahead |
| Frequently changed code; smell causes test friction | Rising | Medium | Prioritize slice-by-slice refactoring |
| Metric warning only; no observed impact | Unclear | Unclear | Investigate or monitor |
| Shared abstraction risks distorting semantics | High if merged | Medium/High | Keep separate and document differences |
| Generated code contains long methods | Usually low in generated output | High if edited directly | Fix generator if evidence warrants; never hand-edit output |
| Legacy public API with many consumers | Depends on compatibility | High | Keep temporarily with adapters/versioning and migration plan |
| Reproducible security flaw or data corruption | High | Varies | Contain or fix immediately; never use smell rationale to delay |

### 4.1. Pairing Confidence with Risk

Record confidence in the evidence separately:

- **High:** confirmed by reproduction, tests, incidents, or contract violations.
- **Medium:** multiple signals align, yet not fully reproduced.
- **Low:** only metrics or unverified opinions exist.

High-consequence risk with low confidence calls for investigation or containment, not dismissal. Low risk with low confidence can be monitored given concrete triggers.

### 4.2. Do Not Turn the Matrix into Pseudo-Precision

You can rate impact and likelihood 1 to 5 for relative comparison, yet never claim a 20-point item is strictly twice as risky as a 10-point item. Keep qualitative explanations, assumptions, and source evidence intact.

## 5. Scenario 1: Keeping a Long Method in a Stable Parser

An internal library parses a file format with a fixed grammar. `parseRecord()` is long because it reads tokens, identifies record types, checks field ordering, and constructs results. Static analysis warns that the method exceeds line and complexity thresholds.

### 5.1. Why Does the Signal Appear?

- The grammar has many record-type branches.
- All branches belong to one record-parsing algorithm.
- Execution order matters: header tokens must be read before payloads.
- The parser touches no database, network, or clock.
- Inputs are passed directly and outputs are immutable records.

### 5.2. Evidence Supporting Keeping As-Is

- The grammar is versioned and rarely changes.
- Every record type has valid and invalid test fixtures.
- Property tests verify parser invariants.
- Fuzz tests run over bounded inputs and catch crashes.
- The method follows a linear grammar-phase structure; variables and comments map to production rules.
- History shows zero bugs from missed branches in the inspected window.
- No caller needs external dependencies to test the parser.

### 5.3. Counter-Evidence to Look For

- Do multiple branches change for unrelated reasons?
- Could parsing sub-parts be reused independently elsewhere?
- Does one branch perform side effects or separate validation?
- Do tests genuinely cover malformed inputs and boundaries?
- Is the grammar about to expand or add multiple new versions?
- Does the method mix parsing with persistence or error reporting?

### 5.4. Decision

Keeping the method can be reasonable when phases belong to one algorithm, the code reads cleanly alongside the grammar, and the safety net is strong. Improve variable names, add production-rule comments, or extract token tables if that aids readers without fragmenting flow.

Do not split every branch into a class solely to lower complexity scores. If the grammar evolves rapidly or multiple formats need distinct parsers, re-evaluate the structure.

### 5.5. Sample Decision Record

~~~text
Decision: Keep parseRecord() as one method for now
Smell: Long Method / high cyclomatic complexity
Context: Stable versioned file grammar; parser is pure
Evidence:
- Fixtures cover valid and malformed record types
- Property tests check parser invariants
- No external dependency or side effect
- Change history shows low, focused change frequency
Risk accepted:
- A new grammar branch may increase method complexity
Mitigation:
- Keep grammar-linked test fixtures
- Review every new record type against the parser contract
Owner: Format library maintainer
Revisit trigger:
- A second grammar version is introduced
- A branch requires external I/O
- A defect is traced to branch interaction
~~~

This is a conditional decision. Once a trigger fires, the team re-evaluates; do not wait for a major incident.

## 6. Scenario 2: Keeping a Large Class as an Application Orchestrator

An `OrderWorkflowService` holds many dependencies: repository, inventory gateway, payment gateway, shipping adapter, event publisher, and clock. Static analysis flags high fan-out and many methods.

### 6.1. Context

This class orchestrates the order placement use case:

1. Validate request and permissions.
2. Create inventory reservation.
3. Confirm payment.
4. Finalize order.
5. Write outbox event.
6. Return result to caller.

Domain decisions like pricing, eligibility, and reservation rules reside in separate collaborators. `OrderWorkflowService` owns orchestration and transaction boundaries.

### 6.2. Evidence Supporting Keeping As-Is

- Public methods map cleanly to explicit use cases.
- The class holds no duplicated business rules.
- Dependencies are injected and each collaborator owns a clear contract.
- The transaction boundary must span coordinated steps.
- Component tests verify call ordering and use-case outcomes.
- Domain entities do not depend backwards on the application service.
- Splitting the class would introduce another coordinator merely forwarding calls without new ownership.

### 6.3. Evidence Suggesting It Exceeded Its Role

- One group of methods builds PDFs and sends emails with an independent lifecycle.
- Another group computes discounts and taxes with embedded business rules.
- Dependencies serve only one rare branch while the constructor initializes all of them.
- Document template edits frequently break order workflow tests.
- The class changes for multiple reasons and multiple teams edit it simultaneously.

### 6.4. Decision

Keeping a high-fan-out application orchestrator can be justified if its dependencies belong to one use case and the class solely coordinates contracts. However, once it starts owning policies, rendering, or persistence logic, extract those responsibilities.

Never use dependency count as the sole criterion. Read methods, ownership, lifecycles, and test setups.

### 6.5. Mitigations When Keeping

- Name methods after use cases, not vague operations.
- Keep business policies in collaborators with clear contracts.
- Protect orchestration with component tests.
- Protect transaction/outbox boundaries with integration tests.
- Monitor change fan-out and independently changing method groups.
- Never add new collaborators merely to forward one call.

## 7. Scenario 3: Keeping Feature Envy in an Application Policy

An `evaluateRenewal()` method reads `Subscription`, `TenantBillingConfig`, and `AccountStatus`. Counting getters raises Feature Envy suspicions because it reads heavily from `Subscription`.

Yet renewal decisions depend on three concepts:

- Subscription state.
- Tenant billing configuration.
- Account status and payment limits.

Moving the whole method into `Subscription` forces the entity to know tenant configuration and account policies, introducing reverse coupling.

### 7.1. Evidence for Keeping the Policy Separate

- The method is a use-case decision linking multiple owners.
- `Subscription` does not own billing calendars or account statuses.
- The policy receives explicit inputs without touching global state.
- Policy tests build data for the three concepts without spinning up persistence.
- Rules have distinct business owners and versions.
- `Subscription` retains only invariants governing subscription lifecycle.

### 7.2. Further Checks

- Is the method actually reading excessive fields just to compute a `Subscription`-only decision?
- Could part of the rule belong in a dedicated `SubscriptionPolicy`?
- Does the policy know persistence or HTTP details?
- Could inputs be replaced by clearer value objects?
- Which callers invoke the policy?

### 7.3. Decision

Keeping `evaluateRenewal()` in an application/domain policy fits when it coordinates multiple owners. This is not a free pass for all Feature Envy: if the decision relies primarily on `Subscription` without needing external context, Move Method makes sense.

## 8. Scenario 4: Keeping Duplicate Code Across Two Bounded Contexts

A system has two modules:

- Fraud screening evaluates transaction risk before allowing continuation.
- Credit review evaluates credit limit eligibility.

Both contain nearly identical address normalization logic. However, fraud screening must retain raw inputs for audit reconciliation, whereas credit review uses normalized addresses for matching.

### 8.1. Why Not Merge Yet?

- The two contexts serve different purposes.
- One side preserves input evidence; the other produces a canonical representation.
- Normalization rules may diverge under separate compliance mandates.
- A shared abstraction could force coordinated releases.
- Returning a unified output risks stripping raw data fraud needs.

### 8.2. What Can Be Shared?

You can share a pure library for stable technical operations, such as parsing country codes under a confirmed standard. Yet deciding which fields to normalize, how raw values are stored, and which representation to use remains owned by each bounded context.

### 8.3. Decision

Keep policies separate and document similarities and differences. If a shared technical standard is confirmed, extract just that piece under a narrow contract. Never build an `AddressUtils` taking `fraudMode`, `creditMode`, and `auditMode` flags to cram two semantics into one helper.

## 9. When Does Keeping As-Is Become Dangerous?

A once-sound exception can grow stale. Revisit immediately when you observe:

- Code starts changing more frequently.
- A smell triggers recurring bugs.
- Tests no longer cover critical branches.
- A new dependency alters lifecycles or transactions.
- A module gains additional consumers.
- Team ownership changes.
- Generated code is no longer produced by a controlled generator.
- A public API is about to expand.
- The system moves to multi-tenancy or higher concurrency.
- SLO, security, or compliance requirements change.
- Current mitigations stop working.
- Workaround costs outpace refactoring costs.

### 9.1. Triggers Should Be Measurable or Observable

Never write "revisit when needed." Specify concrete triggers:

- When the parser adds a second grammar version.
- When a defect is traced to parser branch interaction.
- When the service adds two more independent use cases.
- When one policy change requires editing three or more modules.
- When flaky test rates exceed team thresholds for two consecutive weeks.
- Before a public API is opened to external consumers.
- Before a dependency reaches end of support.
- When transaction boundaries change.

Concrete triggers ensure decisions are revisited on time.

## 10. What Mitigations Does a Keep Decision Require?

Different smells call for different mitigations.

| Smell Kept | Mitigation | Ongoing Evidence |
| --- | --- | --- |
| Long Method in parser | Grammar-linked tests, property/fuzz tests, clear phase names | Test reports, defect history |
| Large Class orchestrator | Separate policies, component/integration tests, clear owner | Dependency graph, change history |
| Duplicate Code with differing semantics | Distinct policy names, per-context contract tests, differences documented | Boundary tests, ADR/decision note |
| Intentional Feature Envy | Policy takes explicit inputs, no global/persistence access | Unit tests, dependency review |
| Temporary Shotgun Surgery | Change checklist, synchronized tests, policy owner, merge trigger | PR history, incident tracking |
| Long generated code | Fix generator, pin versions, reproducible generation | Generator tests, generated diffs |
| Hard-to-drop legacy API | Adapters, deprecation, consumer inventory, telemetry | Usage reports, contract tests |

Mitigations must genuinely lower risk. A long comment explaining why bad code exists never substitutes for tests, monitoring, or ownership.

## 11. Writing a Verifiable Keep Decision

A concise decision record should answer:

1. Which smell was identified?
2. What is the exact scope?
3. Why does the structure exist?
4. What evidence shows current risk is low or controlled?
5. What are the costs and risks of refactoring?
6. Which mitigations are applied?
7. Who owns the decision?
8. Which trigger requires revisiting?
9. What is the next review date or milestone?

### 11.1. Decision Record Template

~~~text
Decision ID: DESIGN-KEEP-014
Status: Accepted with conditions
Scope: Parser.parseRecord()
Smell: Long Method / high cyclomatic complexity

Context:
- One method implements phases of a stable, versioned grammar.
- No I/O or mutable shared state is used.
- The parser is called by two import workflows.

Evidence:
- Unit fixtures cover valid and malformed record types.
- Property tests check ordering and parser invariants.
- Recent history shows low change frequency.
- No defect has been traced to branch interaction in the review window.

Trade-off:
- Extracting every branch would create many small parser objects
  without an independent lifecycle or reuse boundary.
- The method remains longer than the team's default analyzer threshold.

Mitigation:
- Keep grammar-linked test cases.
- Require a fixture for every new record type.
- Review branch complexity when the grammar changes.

Owner:
- Format library maintainer.

Revisit triggers:
- A second grammar version is added.
- Parsing requires external I/O.
- A defect is traced to branch interaction.
- The method becomes difficult to modify in a supported change.

Next review:
- Before the next grammar extension.
~~~

A decision record need not be as long as an RFC when risk is low. What matters is enough specificity for another engineer to review and follow the reasoning.

### 11.2. Distinguishing Accepted from Deferred

- **Accepted:** evaluated; current risk sits within team tolerance and no scheduled refactor is needed.
- **Accepted with conditions:** kept with active mitigations and revisit triggers.
- **Deferred:** known to need improvement, awaiting capacity or dependencies; requires an owner and review milestone.
- **Unknown:** insufficient evidence; needs investigation—never mark as accepted.

Never use "accepted" to disguise something nobody actually evaluated.

## 12. How to Record Decisions in Code Review

### 12.1. Comment on a Kept Long Method

> `parseRecord()` exceeds the analyzer's complexity threshold. In this review, branches mirror grammar production rules, the method has no I/O, and test fixtures cover valid and invalid record types. Splitting individual branches creates no independent boundary right now. We agreed to keep the method, require fixtures for every grammar extension, and revisit if a second version arrives or branch interactions cause defects.

### 12.2. Comment on a Kept Large Class

> `OrderWorkflowService` has high fan-out, yet its public methods orchestrate a single use case and business policies already reside in separate collaborators. Component tests verify reserve, charge, and commit order. Keeping the class as a coordinator; if document generation or notifications become independent workflows, evaluate extracting separate adapters or use cases.

### 12.3. Comment on Kept Duplicate Code

> Both address-normalization blocks look alike, yet fraud needs raw inputs preserved for auditing while credit uses normalized representations for matching. There is currently no evidence both contracts must unify. Keeping policies separate and sharing only the country-code parser under a common technical contract.

### 12.4. Comments to Avoid

- "Legacy, do not fix."
- "Complexity is high, just leave it."
- "This code has run for years so it's safe."
- "No bugs yet, so no tests needed."
- "Nobody understands this part, don't touch it."

These lack scope, evidence, mitigations, and triggers.

## 13. Workflow for Reviewing a Keep Decision

### Step 1 — Confirm the Smell and Scope

Do not just name the smell. Point to the exact method, class, module, and behavior.

### Step 2 — Verify Context

Inspect callers, owners, lifecycles, transactions, domain rules, tests, and relevant change history.

### Step 3 — Assess Risk

Check impact, likelihood, blast radius, detectability, change frequency, and recovery.

### Step 4 — Weigh Both Costs

Compare:

- Cost of keeping the current structure.
- Cost of refactoring.
- Migration/compatibility risks.
- Testing and operational costs.
- Risk of introducing flawed abstractions.

### Step 5 — Look for Counter-Evidence

Record what would invalidate the smell hypothesis or render the refactoring decision unsuitable.

### Step 6 — Select a Status

Keep as-is, keep with mitigations, accepted with conditions, deferred, investigate, or refactor.

### Step 7 — Assign Owner and Triggers

Never leave an exception without an accountable owner. Triggers must be observable.

### Step 8 — Verify Mitigations

Tests, monitoring, fixtures, contracts, or guards must actually exist and be maintained.

### Step 9 — Revisit When Context Changes

Do not wait for a scheduled review date if an incident or trigger fires earlier. Update the decision with new evidence.

## 14. Common Mistakes

1. **"A smell must always be refactored."** A smell is a signal requiring risk assessment.
2. **"Old code in production is safe."** Failure-triggering inputs or workloads may simply not have occurred yet.
3. **"`Legacy` is reason enough to keep it."** Specify concrete constraints and mitigations.
4. **"Zero incidents means zero risk."** Detection may be missing or traffic hasn't triggered the path.
5. **"Metrics below threshold mean good design."** Metrics miss semantics and ownership.
6. **"Metrics above threshold mean it must change."** Thresholds are investigation triggers only.
7. **"Long Methods are always hard to read."** Linear algorithms can read more clearly in one flow.
8. **"Large Classes always hold too many responsibilities."** Application orchestrators naturally coordinate many collaborators.
9. **"Feature Envy always calls for Move Method."** Cross-aggregate policies may belong in application/domain services.
10. **"Duplicate Code must always be merged."** Two bounded contexts may carry distinct semantics.
11. **"Keeping a smell ignores quality."** Sound keep decisions require evidence and mitigations.
12. **"A comment is enough mitigation."** Comments do not replace tests, monitoring, or owners.
13. **"Accepted with conditions means accepted forever."** Triggers require re-evaluation.
14. **"Deferred needs no owner."** Waiting work still requires someone tracking it.
15. **"Splitting into many classes always lowers risk."** Indirection and coupling can rise.
16. **"Small refactors carry no risk."** Changing transactions, lifecycles, or exceptions can cause regressions.
17. **"Line count alone is enough."** Inspect callers, branches, dependencies, and change history.
18. **"No structural change means no progress."** Adding tests or observability can materially reduce risk.
19. **"Wait for a bug before fixing."** High-consequence risks require containment before incidents happen.
20. **"Keep decisions do not need documentation."** Future maintainers may repeat the debate or break hidden constraints.
21. **"Every smell gets the same deadline."** Triggers and risk levels vary.
22. **"An owner has to write every line personally."** The owner is accountable for decisions and coordination, not necessarily writing all code.
23. **"With mitigations, refactoring is never needed."** Mitigations may be temporary bridges.
24. **"One review lasts the lifetime of the code."** Context and roadmaps evolve.
25. **"Accepting debt equals failure."** Deliberate trade-offs are sound engineering when costs are understood and managed.

## 15. Applied Exercises

### Scenario A — Parser with a Long Method

A parser has a 250-line method with high complexity. The grammar is versioned, the method is pure, unit/property/fuzz tests exist, churn is very low, and zero incidents have occurred.

Questions:

1. Which metric is a signal and which evidence reflects actual risk?
2. What evidence supports keeping as-is?
3. What counter-evidence should you look for?
4. What mitigations fit?
5. Which triggers require revisiting?

### Scenario B — Orchestrator with Many Dependencies

`OrderWorkflowService` has 16 dependencies yet orchestrates one transaction. Business rules live in separate policies; component tests protect call order.

Questions:

1. Is this definitely a Large Class?
2. Which dependencies belong to unrelated responsibilities?
3. Would splitting create an extra coordinator?
4. Which transaction contracts must be protected?
5. What conditions would warrant splitting the class?

### Scenario C — Feature Envy Across Aggregates

A policy reads `Subscription`, `TenantConfig`, and `AccountStatus` to decide renewals.

Questions:

1. Why could Move Method into `Subscription` be the wrong layer?
2. Who owns the decision?
3. Which inputs should become value objects?
4. Which tests verify the policy?
5. What evidence would show part of the rule belongs in the entity?

### Scenario D — Duplicate Code Between Bounded Contexts

Fraud and Credit both normalize addresses, yet one retains raw inputs for auditing.

Questions:

1. Which part can be shared?
2. Which part must stay separate?
3. Which contracts and owners need confirmation?
4. What risks arise if merged into `AddressUtils`?
5. Draft a brief decision record.

### Scenario E — Legacy API with Many Consumers

A public method has an outdated signature yet is called by multiple consumers outside the repository.

Questions:

1. What are the refactoring and compatibility costs?
2. Can adapters, deprecation, and versioning be used?
3. Which telemetry confirms consumers have migrated?
4. When can the legacy API be deleted?
5. Who is accountable for tracking?

### Scenario F — Kept Smell Causing Repeated Bugs

Duplicate Code was kept because two modules had separate release cadences. Later, three incidents occurred because one copy missed an update.

Questions:

1. How did the original context change?
2. Is the old mitigation still effective?
3. Which policy contract/versioning could help?
4. Is merging everything the only option?
5. Which triggers should have been in the decision record from the start?

### Capstone Exercise — Keep Decision Dossier

Pick a smell in a hypothetical system and complete the dossier:

| Field | What to Record |
| --- | --- |
| Smell | Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery, or other |
| Scope | File, class, method, callers, and use case |
| Context | Module role, domain, lifecycle, transaction, generated code |
| Observable facts | Code paths, tests, history, metrics, or incidents |
| Interpretation | Why this may be a smell |
| Impact | Consequences of keeping vs. refactoring |
| Likelihood | Trigger conditions and frequency |
| Blast radius | Affected consumers, tenants, data, and modules |
| Detectability | Tests, monitoring, auditing, and recovery |
| Refactor cost | Effort, migration, compatibility, and new risks |
| Counter-evidence | Reasonable arguments for keeping |
| Decision | Keep, mitigate, accept with conditions, defer, investigate, or refactor |
| Mitigation | Tests, guards, monitoring, fixtures, owner, or rollout |
| Owner | Person accountable for updating the decision |
| Revisit trigger | Observable event or threshold |
| Review date | Date or roadmap milestone |
| Residual risk | Accepted remaining risk |

Conclude with one of four statuses:

- **DELIBERATE KEEP:** evidence shows current risk is low and refactoring lacks commensurate payoff.
- **KEEP AND MITIGATE:** risk persists with explicit controls and triggers in place.
- **INVESTIGATE/DEFER WITH OWNER:** insufficient evidence or unresolved dependencies.
- **PRIORITIZE REFACTOR/CONTAINMENT:** consequence or frequency is high enough; reduce risk promptly.

Add one paragraph explaining what would make you reverse the decision. Without concrete triggers or counter-evidence, a dossier does not yet qualify as a verifiable engineering decision.

## Key Takeaways

**Not every code smell needs immediate fixing; every decision to keep one must be justified by context and risk.** Weigh impact, likelihood, blast radius, change frequency, detectability, and refactoring cost. Gather both supporting evidence and counter-evidence; pick keep, mitigate, investigate, or fix; and record an owner and revisit triggers. Stable parsers, application orchestrators, or multi-aggregate policies can retain their current structure when contracts and safety nets are solid. Once churn picks up, bugs recur, or mitigations fail, reopen the decision. **Deliberate keeping is conditional risk management, never permanent immunity.**
