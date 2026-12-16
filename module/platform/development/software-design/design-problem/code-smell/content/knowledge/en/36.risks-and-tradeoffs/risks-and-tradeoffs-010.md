# Distinguishing Verified Risks from Assumptions to Monitor

During a refactoring pass, a team notices OrderService has many branches, changes frequently, and depends directly on a payment SDK. One developer concludes the class has too many responsibilities and proposes splitting it into three services immediately. Another reviewer argues the module changes often only because new promotional campaigns are rolling out. Both interpretations sound plausible, yet for now both remain hypotheses.

Diagnosing code smells requires distinguishing **what has been proven by evidence** from **what is being speculated**. Metrics, commit history, test failures, and dependency graphs supply signals; they do not explain root causes by themselves. Treating assumptions as established facts too early can lead teams to pick the wrong refactoring, build needless abstractions, or delay addressing a critical risk.

This lesson belongs to the **Risks and Trade-offs** chapter of the Code Smell module. You will learn how to record evidence, formulate hypotheses, assess confidence, seek confirmation or refutation, and track what cannot yet be verified. The goal is making explainable decisions that can be updated as new data arrives.

**A plausible hypothesis is not yet a confirmed risk.** Explicitly state evidence sources, their limitations, and what conditions would change the decision.

## Learning Objectives

After this lesson, you can:

1. Distinguish observation, evidence, hypothesis, assumption, and conclusion.
2. Evaluate the quality and limitations of metrics, history, tests, and code reviews.
3. Identify what evidence can confirm or refute a smell hypothesis.
4. Express confidence qualitatively without inventing false precision.
5. Track unverified assumptions with an owner, due date, and trigger.
6. Choose proportionate actions: refactor, investigate, monitor, or accept.
7. Update decisions as new evidence emerges.

## 1. Five Concepts to Keep Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| Observation | What is directly observed | File appeared in 18 pull requests over 90 days |
| Evidence | Data relevant to the question being investigated | Those pull requests modified the same discount logic |
| Hypothesis | An explanation that could be true or false | Discount policy is scattered across multiple modules |
| Assumption | Something temporarily accepted without verification | All modules must always follow the same discount rule |
| Conclusion | Judgment reached after weighing evidence and alternatives | Semantic duplication exists and warrants addressing |

An observation does not automatically become strong evidence. For example, a file changing 18 times is an observation; if those edits were formatting or regenerated output, they do not prove design-driven churn.

### 1.1. Write Testable Hypotheses

Weak hypothesis:

> OrderService is too large and should be split.

Testable hypothesis:

> OrderService changes for three independent request groups: pricing policy, provider integration, and persistence. Provider changes frequently break pricing tests. If we separate the adapter from the use case, changing providers will no longer require editing pricing policy and pricing tests will remain unaffected.

The second hypothesis states a mechanism, evidence to look for, and an observable post-refactoring outcome.

### 1.2. Separate Symptoms from Causes

- High complexity is a measurable symptom.
- Tests mocking many helpers are a symptom of coupling or hard-to-test boundaries.
- Multiple files changing together is co-change.
- Misplaced ownership or scattered policies may be the cause.

Do not call a symptom the root cause until you have traced it.

## 2. Evidence Varies in Quality

No single data source answers every question.

| Source | What It Can Support | Limitations |
| --- | --- | --- |
| Source code | Responsibilities, dependencies, data access, control flow | Does not always reveal history or domain intent |
| Static analysis | Complexity, duplication, cycles, suspicious patterns | Rules have false positives and miss full semantics |
| Git/PR history | Churn, co-change, change reasons | Commit messages may lack or misstate context |
| Tests | Protected behavior and failure paths | Tests may be missing, brittle, or mirror implementation |
| Defect/incident records | Consequences that already occurred | Biased toward discovered and logged bugs |
| Reviews/interviews | Intent, ownership, pain points | Personal perceptions need cross-checking |
| Production telemetry | Runtime frequency and impact | Does not directly prove code structure is the cause |

### 2.1. Direct vs. Indirect Evidence

A test reproducing an error on provider timeout and showing the use case saved an invalid order status is direct evidence of a behavior regression.

A high complexity metric is indirect evidence about understandability/testability. It helps decide where to inspect, yet still requires code context and behavioral evidence.

### 2.2. Disconfirming Evidence Matters Too

If a hypothesis claims pricing changes independently of providers, yet history shows every pricing change accompanies a domain-mandated policy shift, the original hypothesis may be wrong.

Actively seek evidence that could refute your claim. Looking only for supporting evidence invites confirmation bias.

## 3. Check Alternative Explanations

A single signal often admits multiple explanations.

For example, high churn may stem from:

- the module currently being the focus of feature delivery;
- rapidly evolving business requirements;
- a team migrating data;
- generated code being regenerated regularly;
- recurring bugs due to coupling or duplication;
- an unstable API forcing edits across many callers.

Before concluding, write down at least one plausible alternative explanation and how to tell them apart.

| Signal | Smell Hypothesis | Alternative Explanation | How to Distinguish |
| --- | --- | --- | --- |
| High churn | Shotgun Surgery | Cross-cutting feature rollout | Classify the reason behind each diff |
| High complexity | Long Method | Grammar-driven parser | Compare against grammar and production tests |
| Duplicate blocks | Duplicate Code | Two independent policies | Compare invariants and owners |
| Many dependencies | Large Class | Application orchestrator | Check whether methods belong to one workflow |
| Brittle tests | Implementation coupling | Contract genuinely requires interaction | Identify boundaries and side-effect consequences |

You do not have to prove every alternative false. Gather enough evidence to make a sound decision proportionate to current risk.

## 4. Assessing Confidence

Qualitative tiers work well:

- **Uncertain:** initial signals only; lacking context or data.
- **Plausible / Supported:** multiple sources align, though significant alternative explanations remain.
- **Confirmed:** behavior/code/history align with the hypothesis and main alternatives have been checked.
- **Refuted:** evidence shows the hypothesis does not explain the issue accurately.

This is communication vocabulary, not statistical probability. Do not write "93% confidence" without a calibrated model and supporting data.

### 4.1. Confidence Attaches to a Specific Claim

You can have high confidence that a method has 22 branches because a tool measured it directly. Yet confidence in the conclusion "the method has too many responsibilities" may be low before reading domain context.

Do not collapse everything into a single confidence label for an entire module.

### 4.2. Record Unknowns

Examples:

- Unknown whether external consumers outside the repository rely on the old JSON field.
- Unverified whether timeout retries can double-charge.
- Unknown whether two discount formulas share an owner or only syntax.
- No tests exist yet for historical database records missing a field.

Writing unknowns explicitly guides the team's next evidence-gathering step.

## 5. Risk Register for Code Smells

A concise risk record can include:

| Field | Content |
| --- | --- |
| Area | Module, class, method, or boundary |
| Observation | What was observed |
| Hypothesis | Suspected smell or failure mechanism |
| Evidence | Verifiable links/tests/metrics/commits |
| Confidence | Uncertain, plausible, confirmed, refuted |
| Impact | Consequence if the hypothesis holds |
| Likelihood | Probability based on evidence |
| Unknowns | Unverified facts |
| Owner | Person/team tracking |
| Next action | Test, inspect, monitor, refactor, or accept |
| Trigger/date | When to revisit or act |

### 5.1. Example Risk Record

| Field | Illustrative Value |
| --- | --- |
| Area | CheckoutService payment flow |
| Observation | High complexity; provider and pricing edits frequently touch the same file |
| Hypothesis | Provider mapping and pricing policy are mixed |
| Evidence | 6 representative PRs; 2 pricing tests changed when provider changed |
| Confidence | Plausible |
| Impact | Changing providers may cause pricing regressions |
| Unknowns | Consumers outside the module not yet identified |
| Owner | Checkout team |
| Next action | Add pricing contract tests, trace provider adapter |
| Trigger | Review before next SDK upgrade |

Numbers are illustrative. In real projects, link to specific PRs, test runs, and issues so reviewers can verify.

## 6. Match Actions to Evidence Strength

Not every hypothesis warrants immediate refactoring.

| Status | Appropriate Action |
| --- | --- |
| Uncertain, low impact | Log and monitor |
| Uncertain, high impact | Gather evidence before large changes |
| Plausible, easy to verify | Write tests or run a small experiment |
| Confirmed, significant risk | Plan an owner-backed refactoring slice |
| Refuted | Close hypothesis, keep rationale |
| Cannot fix immediately | Accept risk with time bound and trigger |

### 6.1. High Impact with Weak Evidence

For example, you suspect payment retries could double-charge, yet no incident has occurred. You should neither wait for an incident nor rewrite the entire payment workflow on a hunch.

Check the idempotency contract, read provider documentation, write sandbox retry integration tests, and inspect request keys. This investigative action costs far less than a major rewrite.

### 6.2. Strong Evidence with Low Impact

A formatter has confirmed duplicate code, yet lives only inside a stable internal tool. Put it in the backlog rather than squeezing it into a high-risk release.

### 6.3. Do Not Substitute Confidence for Impact

A security bug with moderate evidence yet severe consequences still requires rapid attention. Low confidence may warrant parallel containment and investigation rather than dismissal.

## 7. Designing Experiments to Test Hypotheses

A good experiment gathers information in a small scope without committing to a full refactor.

Example hypothesis: changing payment providers forces modifying pricing logic.

Experiment:

1. Pick a simulated provider change or adapter test.
2. Record which files/modules must change.
3. Run pricing contract tests.
4. Observe dependencies and test failures.
5. Prototype a port/adapter on a test branch if helpful.
6. Compare caller counts and affected code regions.
7. Document findings and limitations.

Experiments do not always need to be merged. A time-boxed spike reduces uncertainty, provided you clearly note what was tested and what was not.

### 7.1. Characterization Tests Are Evidence of Behavior

Tests verify current outputs, yet do not prove those outputs are business-correct. Confirm expectations against contracts, acceptance criteria, or domain owners.

### 7.2. Never Let Experiments Cause Production Side Effects

Never test real charges, send real emails, or run destructive migrations just to check a hypothesis. Use sandboxes, fakes, fixtures, or controlled test environments.

## 8. Tracking Unverified Assumptions

An assumption record needs:

- a specific question;
- why it matters;
- an owner accountable for verification;
- data sources to check;
- a review date or event;
- a trigger prompting earlier action.

Example:

> Assumption: no clients outside the repository use the display_name field.
>
> Unknown: API gateway logs retain only 30 days; older SDKs not yet audited.
>
> Owner: API team.
>
> Validation: consumer inventory and contract tests.
>
> Trigger: before releasing a new API version.
>
> If unverified: retain the old field throughout the compatibility window.

Never write "probably fine" and leave it open-ended.

### 8.1. Monitoring Can Be the Right Action

When risk depends on runtime behavior, adding metrics or alerts produces evidence. For instance, track legacy-field fallback rates or payment retries sharing an idempotency key.

Telemetry must avoid logging secrets, personal data, or sensitive payloads. Collect only what is needed to answer the question.

### 8.2. Triggers Must Lead to Decisions

Good triggers look like:

- If legacy fallbacks still appear after the scheduled rollout date, do not delete the old field.
- If payment retries fail to reuse the same idempotency key, halt rollout and investigate.
- If defects of the same class recur in the module, raise refactoring priority.
- If consumer adoption meets criteria with zero parse errors, enter the contract phase.

Vague triggers like "monitor further" never specify when to act.

## 9. Running Example: Should CustomerProfile Be Split?

CustomerProfile has 35 methods, 12 dependencies, and high churn. One developer considers it a Large Class. Another considers it a sensible facade for customer use cases.

### 9.1. Observations

- Static analyzer reports high method and dependency counts.
- Git shows many PRs touching the class.
- Several tests instantiate many fake collaborators.

### 9.2. Hypotheses

- H1: the class holds multiple independent responsibilities.
- H2: the class is an application facade orchestrating a single customer workflow.
- H3: high churn stems from ongoing new customer feature delivery.

### 9.3. Evidence to Gather

- Group methods by domain capability and reason for change.
- Inspect recent PR diffs.
- Check which methods share data and collaborators.
- Check whether callers invoke multiple method groups together.
- Inspect tests to see whether complex setup stems from boundaries or class design.

### 9.4. Conditional Conclusions

If method groups have distinct owners and lifecycles, H1 gains support; extract one responsibility first. If the class mainly orchestrates one workflow and dependencies are injected across clear boundaries, H2 may hold; keep the facade and improve test fixtures. If churn reflects only feature growth, H3 may explain the data; monitor trends.

Never decide solely from 35 methods or 12 dependencies.

## 10. Recording Decisions and Updating with New Evidence

A decision record should answer:

1. What was decided: refactor, monitor, accept, or reject the hypothesis?
2. Which evidence supports it?
3. Which alternatives were considered?
4. Which unknowns remain?
5. What is the risk if the decision is wrong?
6. Who is the owner and when is the review?
7. What condition would reverse the decision?

Example:

> Decision: do not split CustomerProfile in this release.
>
> Rationale: most methods coordinate customer onboarding; current churn stems mainly from one feature rollout.
>
> Evidence: PR history, caller graph, and integration tests.
>
> Unknown: the notification group may have an independent lifecycle.
>
> Trigger: if notification changes continue forcing edits to the onboarding flow over the next two releases, evaluate Extract Class.
>
> Owner: Customer team.

### 10.1. Decisions Are Not Permanent Commitments

New evidence can raise or lower confidence. Update the record rather than silently shifting rationale. A sound decision at one point may need revision when consumers, defects, or workloads change.

## 11. Mistakes When Assessing Risks

- Turning metrics directly into causal conclusions.
- Seeking only evidence confirming an initial hypothesis.
- Using fabricated percentage confidence scores.
- Ignoring alternative explanations.
- Confusing bugs already seen with all possible risks.
- Waiting for an incident despite massive potential impact.
- Running a large refactor to test an unclear assumption.
- Monitoring without an owner, deadline, or trigger.
- Recording decisions without updating them when evidence changes.
- Logging sensitive payloads to gather evidence.

## 12. Review Checklist

- Are observations separated from interpretations?
- Does the hypothesis describe a falsifiable mechanism?
- Does evidence cite specific sources with documented limitations?
- Are plausible alternative explanations considered?
- Was disconfirming evidence sought?
- Does confidence attach to specific claims rather than an entire module?
- Are impact and likelihood assessed separately?
- Do unknowns have owners and verification methods?
- Is the next action proportionate to evidence strength?
- Do triggers/dates lead to concrete decisions?
- Are experiments safe without production side effects?
- Can decision records be updated as new data arrives?

## 13. Case Exercises

### Exercise A — High Complexity

A method has complexity 24. A reviewer concludes Extract Method is mandatory.

**Analysis direction:** The metric is an observation. Read control flow, domain rules, callers, and tests. A hypothesis should identify which segment has an independent responsibility and how readability/testability will be verified post-extraction.

### Exercise B — High Churn

A file appears in 30 commits. The team diagnoses Shotgun Surgery.

**Analysis direction:** Classify diffs and reasons for change. If commits belong to a cross-cutting feature, churn alone does not prove the smell. Check whether a single business change forces editing many modules.

### Exercise C — Duplicate Code

Two validation blocks look alike. The team wants to build a shared validator.

**Analysis direction:** Compare invariants, error contracts, owners, and lifecycles. If they share only syntax while policies differ, a shared abstraction can create coupling.

### Exercise D — Brittle Tests

After refactoring, 20 private-helper tests fail. The team blames the tests.

**Analysis direction:** Check the before/after behavioral contract. Preserve assertions on committed side effects; rewrite assertions locked to private implementation if behavior stays right.

### Exercise E — Payment Retries

No duplicate-charge incident has occurred, yet the team suspects retries lack idempotency.

**Analysis direction:** High impact despite weak evidence. Read provider contracts, inspect request keys, and write sandbox retry tests before changing workflows.

### Exercise F — Consumers Outside the Repository

A team believes no client uses an old JSON field because code search finds nothing.

**Analysis direction:** Internal search does not prove absence of external consumers. Check API gateway/SDK inventories, maintain compatibility windows or versioning.

### Exercise G — Churn from Generated Code

A file changes every time a generator runs.

**Analysis direction:** Separate mechanical churn from behavioral changes. Inspect source schemas/generators and never manually refactor generated output.

### Exercise H — Zero Defects, High Impact

An authorization module has low churn and no incidents, yet a bug could grant wrong permissions.

**Analysis direction:** Never infer safety from zero defect history. Assess impact, threat models, and contract tests; gather evidence proactively.

### Exercise I — Refuted Hypothesis

A team suspected CustomerProfile held multiple responsibilities. Caller graphs and PR history show methods serve the same onboarding workflow.

**Analysis direction:** Mark the hypothesis refuted or lower confidence; keep the facade if boundaries make sense. Do not force Extract Class solely because of metrics.

### Exercise J — Monitoring Without a Trigger

A team adds a legacy-fallback dashboard without defining when to remove compatibility code.

**Analysis direction:** Define adoption criteria, error rates, observation windows, owners, and review dates. Monitoring must connect to decisions.

## Conclusion

Diagnosing code smells is an updatable reasoning process. Metrics, source code, history, tests, and telemetry supply different pieces of evidence; every source has limits. Separate observations, hypotheses, assumptions, and conclusions while seeking alternative explanations and disconfirming evidence.

Document per-claim confidence, impact, unknowns, owners, and triggers. When evidence is weak, choose small-scope experiments or monitoring; when risk is confirmed, plan a tested refactoring slice with clear done criteria. When a hypothesis is refuted, preserve the rationale to avoid repeating the same investigation.

**Trustworthy engineering decisions do not pretend to know everything for certain. They make clear what is known, what remains unknown, why the chosen action fits, and what evidence would prompt the team to revise its decision.**
