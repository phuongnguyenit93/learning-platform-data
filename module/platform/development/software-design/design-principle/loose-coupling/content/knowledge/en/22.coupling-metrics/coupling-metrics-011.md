# Choosing Improvement Targets Based on Risk Rather Than Optimizing a Number

**Chapter:** Coupling Metrics  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

When evaluating coupling, development teams often look at numbers such as CBO, fan-in, fan-out, dependency counts, or cycle counts in a dependency graph. These metrics help pinpoint places worth inspecting, yet they cannot by themselves tell you where to refactor first. A class with high CBO may be a sound orchestrator, whereas a class depending on just three types can pose major risk if all three are volatile SDKs sitting on the payment path without a stable error contract.

If you set a blanket target like "reduce CBO below 10" for every class, teams might split classes in ways that inflate abstractions, route dependencies behind a massive facade, or use `Object` to hide types. Metric reports look nicer while cost of change and operational risk fail to drop. Coupling improvements must start from concrete risk: what could change, how likely change is, who is impacted, how hard detection/recovery is, and which measure reduces risk most effectively.

This lesson explains how to combine structural metrics with change history, ownership, runtime traces, incidents, and contract tests to select improvement targets. The focus is prioritizing hotspots by risk and desired outcomes rather than optimizing a standalone number. That aligns with the goal of `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`: reducing cascading impact when implementations change while preserving clear collaboration contracts.

## 1. Metrics Are Signals for Investigation, Not End Goals

Coupling metrics describe different perspectives:

- **CBO/distinct type count:** how many other types or classes a class references under chosen counting rules;
- **fan-out/Ce:** how many components a package or module depends on;
- **fan-in/Ca:** how many components depend on a package or module;
- **instability:** ratio of outgoing dependencies to total incoming/outgoing dependencies under a measurement model;
- **dependency cycles:** groups of packages/modules forming circular dependencies.

These numbers describe static structure. They do not directly measure how likely a dependency is to change, failure probability, criticality of business flows, recovery duration, or how many consumers are genuinely affected.

For example, a class with 14 dependencies through small, stable ports backed by contract tests can be easier to change than a class with 4 direct dependencies on a payment SDK, a shared database, global configuration, and an unowned service. Counts do not capture full semantics and operational coupling.

Therefore, use metrics to find where to ask questions. Improvement targets must describe a risk to reduce or a change capability to improve, such as:

- swapping a payment SDK without editing application/domain layers;
- changing persistence schemas without changing API responses;
- adding a new event consumer without editing the producer;
- preventing an optional dependency from breaking the core business flow;
- eliminating a package cycle forcing coordinated builds and releases;
- reducing the number of modules edited together when updating a rule.

## 2. Defining Coupling Risk

Coupling becomes risky when a change or failure in one component is likely to propagate to another, causing significant cost or impact. A helpful analysis considers four factors:

1. **Likelihood:** does the dependency or contract frequently change, fail, or get replaced?
2. **Impact:** if change occurs, how many consumers, business flows, or data assets are affected?
3. **Detectability and recoverability:** are failures caught early by tests/monitoring; is rollback or recovery difficult?
4. **Coordination cost:** how many teams, modules, releases, or migrations must participate together?

A dependency may change infrequently yet still carry high risk if the impact of a single change is massive and lacks safe recovery. Conversely, a frequently changing dependency with a stable contract, isolated adapter, and thorough tests may carry lower risk.

### 2.1. Assessing Likelihood

Evidence helping evaluate likelihood of change or failure:

- how often the dependency/API/schema changed over a period;
- release cadence of the library or provider;
- history of breaking changes;
- pull requests frequently editing modules together;
- frequency of errors, timeouts, or incidents on the dependency;
- changes in vendor ownership or roadmap;
- configuration or feature flags adjusted frequently.

Do not treat commit counts as an absolute proxy for probability. A module with many commits from formatting or minor refactors is not necessarily riskier than one with few commits holding critical payment logic. Inspect change types and context.

### 2.2. Assessing Impact

Evaluate impact by what can be affected:

- direct and indirect consumers;
- dependent business workflows;
- criticality of data or transactions;
- scope of affected users and regions;
- potential violations of security, correctness, or consistency;
- external systems requiring coordination;
- potential downtime or data loss.

High fan-in may signal many consumers, yet verify which consumers are active and how critical they are. A package referenced by internal test modules or tooling does not carry the same impact as an API on the revenue collection path.

### 2.3. Assessing Detectability and Recoverability

Two changes with identical potential impact carry different real risk if one has stronger testing and rollback.

Examine:

- whether unit/contract/integration tests cover the contract;
- whether monitoring tracks error rates, latency, and workflow states;
- whether correlation IDs and traces pinpoint failure scope;
- whether independent rollback is possible or multiple modules must release together;
- whether migrated data can be restored or backfilled;
- whether idempotency, bounded retries, and reconciliation exist;
- whether older consumers can keep running during transitions.

Weak detectability or recoverability amplifies change risk even when structural metrics stay constant.

### 2.4. Assessing Coordination Cost

A minor change requiring multiple teams to synchronize release schedules may signal unstable contracts or unclear ownership. Track modules/teams requiring edits, versions needing joint release, and migrations needing coordination.

Not all coordination is problematic. Changing a core business rule may legitimately require multiple modules to update together. Risk lies in unnecessary coordination due to leaked implementations or contracts lacking compatibility strategies.

## 3. Prioritizing by Risk Instead of Ranking by Metrics

A straightforward way to structure discussion is rating likelihood and impact qualitatively—for example, low, medium, high. Add detectability/recoverability and coordination cost to justify priorities.

| Likelihood | Low Impact | Medium Impact | High Impact |
|---|---|---|---|
| Low | Monitor | Address opportunistically | Plan mitigation |
| Medium | Monitor or minor fix | Prioritize per capacity | High priority |
| High | Fix if low cost | High priority | Address early with mitigation plan |

This matrix is only a discussion aid. It is not a precise probability model and does not replace organizational risk management processes. When risk touches safety, security, legal, or financial compliance, apply corresponding domain criteria and owners.

### 3.1. An Optional Scoring Scale

If a team needs to compare many hotspots, a 1–5 scale for likelihood and impact can be used:

\[
RiskIndex = Likelihood \times Impact
\]

For example:

| Score | Likelihood | Impact |
|---:|---|---|
| 1 | Rare | Confined to a non-critical component |
| 2 | Uncommon | A secondary flow with clear workaround |
| 3 | Possible | One module or one consumer group affected |
| 4 | Frequent | Multiple consumers or key business flows affected |
| 5 | Very frequent or recurring | Can cause major outage, data corruption, or core transaction impact |

This multiplicative index helps order discussions, yet has limitations:

- levels 1–5 are ordinal ranks, not exact measured probabilities or losses;
- two risks with the same product can differ completely in nature;
- an extreme impact should not be deprioritized solely due to low likelihood;
- lack of data does not mean low likelihood;
- do not arbitrarily combine scores and present them as scientific metrics.

Record both the rationale and confidence level of every assessment. Without sufficient evidence, mark `unknown` or `low confidence` and plan data collection instead of assigning a low score.

### 3.2. Factoring in Improvement Cost and Risk Reduction

After assessing risk, examine the cost and expected risk reduction of candidate options. A high-risk hotspot might require a large migration, whereas a small adapter tweak might eliminate most of the impact.

Compare qualitatively:

| Option | Risk Reduced | Cost | Notes |
|---|---|---|---|
| Add contract tests | Increases early detection of breaking changes | Low–medium | Does not remove coupling itself |
| Wrap SDK in an adapter | Bounds changes to one boundary | Medium | Requires clear error/data mapping |
| Version the API | Avoids forcing lockstep consumer releases | Medium–high | Requires operating multiple versions temporarily |
| Extract a service | Can establish ownership/deployment boundaries | High | Can increase distributed/operational coupling |
| Remove unused dependency | Eliminates real coupling | Low | Must verify zero remaining consumers |

Do not pick an option purely because it drops metrics the most. Pick the option that mitigates important risk at acceptable cost and complexity.

## 4. Combining Multiple Sources of Evidence

To select the right targets, combine structural figures with change, runtime, and ownership evidence.

| Evidence Source | Question to Answer | Example Signals |
|---|---|---|
| Static metrics | Which dependencies are numerous or oddly directed? | CBO, Ca/Ce, cycles, package fan-out |
| Change history | Which modules frequently change together? | Co-change across pull requests/commits |
| Release history | Do changes force lockstep releases? | Coordinated releases, compatibility incidents |
| Ownership | Who owns contracts and implementations? | Missing owners, multiple teams editing one schema |
| Runtime traces | Which dependencies sit on the critical path? | Synchronous fan-out, latency, timeouts |
| Incident history | Has coupling already caused real impact? | Cascade failures, data inconsistency, rollbacks |
| Test coverage | Are breaking changes caught before production? | Contract tests, adapter tests, consumer verification |
| Operational data | Can issues be detected and recovered? | SLOs, alerts, DLQs, reconciliation time |

### 4.1. Change Coupling

If every schema change in module A forces edits in B, C, and D, investigate. Modules may share a database table, share internal DTOs, or rely on unpublished semantics.

Co-change analysis finds pairs of files/modules that often change together. Yet correlation does not prove causality. A business requirement may intentionally update several components. Read pull requests and change rationale before concluding coupling is unwanted.

### 4.2. Runtime Coupling

A module may have few static dependencies yet make synchronous calls to multiple services per request through a gateway. Traces reveal which dependencies lie on the execution path, actual fan-out, latency, and errors. This uncovers availability coupling invisible to CBO.

### 4.3. Ownership and Release Coupling

If a contract has many consumers without an owner, changes stall or trigger unexpected breakages. If multiple services must release together due to shared classes or database schemas, consider splitting contracts or designing compatible migrations.

## 5. Example: Choosing Between a High-CBO Class and a Low-CBO Class

Suppose static analysis flags two hotspots:

| Characteristic | `OrderWorkflowService` | `LegacyPaymentManager` |
|---|---:|---:|
| CBO under current tool | 16 | 5 |
| Dependency types | 12 internal ports, 4 platform types | 3 SDK types, 1 shared config, 1 repository |
| Change frequency | Low | High |
| Impacted consumers | One primary use case | Checkout, refund, reconciliation, and batch |
| Runtime importance | Core orchestration, well tested | Sits on critical payment path |
| Test boundary | Contract tests for ports | Mostly mocks SDK, few adapter tests |
| Release coordination | Independently releasable | Often requires coordination with provider integration |

`OrderWorkflowService` has higher CBO, yet its dependencies are stable ports with clear ownership and protective tests. It may be an intentional orchestrator. `LegacyPaymentManager` has lower CBO yet depends directly on SDK types, global config, and a shared repository; multiple critical flows suffer when it changes.

In this situation, a sensible priority is isolating SDK and configuration inside a payment adapter, standardizing the error contract, and adding contract/integration tests for `LegacyPaymentManager`. There is no need to split `OrderWorkflowService` just to drive CBO down from 16 to an arbitrary threshold.

### 5.1. Describing Risk-Based Targets

An inadequate target:

> Reduce `LegacyPaymentManager` CBO from 5 to 3.

A better target:

> When upgrading or swapping the payment SDK, only the payment adapter and provider configuration need edits; checkout, refund, and reconciliation continue using the application-owned payment contract. Declined, temporarily unavailable, and unknown-outcome errors preserve consistent semantics.

The second target describes the outcome callers need, acceptable change scope, and behaviors to protect. CBO can still be watched as a secondary signal, not the sole success criterion.

## 6. Choosing Improvements by Root Cause of Risk

Not every hotspot needs the same technique. Identify root causes before selecting solutions.

| Root Cause | Symptoms | Suitable Improvement Direction |
|---|---|---|
| Concrete implementation leakage | Application imports SDK/JPA/framework classes | Ports, adapters, application-owned types |
| Overly broad contract | Callers must know unnecessary methods/types | Interface segregation, capability facades |
| Shared database/schema coupling | Multiple modules read/write same tables or columns | Data ownership, API/event contracts, compatible migrations |
| Temporal coupling | Callers must invoke steps in implicit order | Workflows/state machines, APIs expressing explicit states |
| Availability coupling | Optional dependency breaks core requests | Async events, timeouts, bounded fallbacks, bulkheads |
| Dependency graph cycles | Packages/modules form circular dependencies | Move abstractions to proper owners, refine module boundaries |
| Semantic coupling | Shared enums/formats/configs interpreted via hidden conventions | Publish schemas/contracts, standardize semantics and owners |
| Weak detectability | Breaking changes caught only in production | Contract tests, compatibility checks, observability |
| Unclear ownership | Multiple teams edit same contract with no decider | Assign owner, version policy, and change process |

One solution may address multiple causes, yet specify clearly which risk it mitigates. For example, making a dependency event-driven can reduce availability coupling while increasing eventual consistency and operational burden. Evaluate trade-offs holistically instead of treating one technique as a default answer.

## 7. Setting Verifiable Improvement Targets

A good target states desired behavior or changeability, verification evidence, and boundaries not to violate.

### 7.1. Write Outcomes First, Metrics Second

Example targets:

- Swap the implementation of `CustomerRepository` without modifying domain/application tests.
- Change JPA entities or column names while keeping API responses unchanged.
- Add a new consumer for `OrderConfirmed` without the producer importing consumer types.
- When the notification provider fails, confirmed orders retain valid state and notifications retry independently.
- Upgrading the payment SDK keeps SDK types out of application/domain packages.
- Remove the dependency cycle between two packages so builds/tests run independently along boundaries.

These targets can be verified via contract tests, architecture tests, integration tests, and real upgrade changes.

### 7.2. Pick Supporting Metrics

After defining outcomes, select a few relevant supporting metrics:

- modules requiring edits during an SDK upgrade;
- consumers forced to release simultaneously;
- failing contract tests;
- concrete dependencies outside adapters;
- package cycles;
- request failure rate caused by optional dependencies;
- time to detect and recover incidents;
- workflows stuck pending past deadlines.

Do not collect every metric. Pick metrics that respond to the outcome and have reliable data.

### 7.3. Set Guardrails

Refactoring should not reduce one coupling type by creating another severe risk. Guardrails may include:

- API behavior and error semantics stay unchanged in pure refactorings;
- latency stays within budget;
- no new brokers/services introduced without operational justification;
- no sensitive data placed into events or logs;
- no breaking backward compatibility for supported consumers;
- rollback or migration plan exists;
- critical tests remain runnable at corresponding boundaries.

## 8. Building and Prioritizing a Hotspot Backlog

A coupling improvement backlog should record evidence and decisions rather than simply listing high-metric classes.

Example:

| Hotspot | Evidence | Primary Risk | Proposed Action | Priority |
|---|---|---|---|---|
| Payment adapter boundary | SDK types appear in application; multiple SDK upgrade incidents | Swapping provider breaks multiple consumers | Create port, error contract, and adapter tests | High |
| Shared customer table | Three modules write status column; migrations require lockstep releases | Data/schema coupling | Assign owner and API/migration transition | High |
| Order workflow | High CBO yet stable ports and thorough tests | Responsibilities may be broad, no risk evidence yet | Monitor, review cohesion | Medium/low |
| Notification consumer | Email timeouts slow order placement requests | Availability coupling | Publish post-commit event, isolate retries | Medium/high |
| Utility formatter | Low CBO, rare edits, zero incidents | Low risk | Do not prioritize | Low |

### 8.1. Pick a Small, Completable Slice

Instead of "refactor the entire payment module," pick one slice:

1. Identify one use case currently importing the SDK.
2. Write or add characterization/contract tests for current behavior.
3. Define a port and internal types needed solely by that use case.
4. Create an adapter mapping SDK requests, responses, and errors.
5. Migrate one caller to the port and run tests.
6. Monitor edited files/modules on the next SDK upgrade or contract edit.

Small slices validate the hypothesis before scaling the pattern. If adapter cost outweighs benefits and the dependency is stable, stop or adjust the target.

## 9. Evaluating Trade-Offs Before Choosing a Solution

Every decoupling technique introduces another kind of cost.

### 9.1. Creating Abstractions or Ports

**Benefits:** hides concrete implementations, enables fakes/testing and swappable adapters.  
**Costs:** extra interfaces, mappings, and wiring points; flawed abstractions if merely mirroring SDK APIs.

Create ports when they express an application need and mark a real axis of change.

### 9.2. Splitting Services or Modules

**Benefits:** clearer ownership, build, and deployment boundaries.  
**Costs:** network calls, observability, deployment, data consistency, and distributed operations.

Do not split into services merely because a class has many dependencies. An in-process module can offer a clean boundary at lower cost.

### 9.3. Using Events Instead of Synchronous Calls

**Benefits:** independent consumer processing, reduced runtime coupling, multi-subscriber support.  
**Costs:** eventual consistency, retries, duplicates, ordering, DLQs, outboxes, and workflow tracking.

Switch to events only when work can complete later and callers accept those semantics. When callers need immediate outcomes, synchronous calls behind a port may be simpler and cleaner.

### 9.4. Adding Facades

**Benefits:** exposes a narrow entry point, hides multiple internal classes.  
**Costs:** facades can become overly broad hubs and mask dependency graphs.

Facades should align with capabilities or use cases, not bundle unrelated operations into a single interface.

## 10. Monitoring Outcomes After Improvements

After refactoring, verify committed outcomes rather than looking solely at updated metrics.

### 10.1. Inspect Scope of Change

During the next dependency change, record:

- which files/modules needed edits;
- which consumers needed releases;
- which tests caught discrepancies;
- whether migrations or cross-team coordination were needed;
- time from discovery to resolution.

If the goal was isolating an SDK, an SDK upgrade touching only the adapter and configuration is stronger evidence than CBO dropping by one.

### 10.2. Verify Contracts and Replaceability

Run the shared contract suite across old/new implementations where possible. Confirm callers do not rely on internal types or out-of-contract behavior. Verify error mapping, idempotency, and edge cases.

### 10.3. Verify Runtime Behavior

If goals touch availability or latency, watch traces, error rates, timeouts, consumer lag, and workflow states. Refactorings may reduce synchronous coupling while increasing queue delay; confirm the trade-off is acceptable.

### 10.4. Update Baselines and Decisions

Record before/after metrics, measurement rules, outcomes, remaining risks, and why refactoring stops or continues. A metric increasing is not necessarily failure if boundaries and changeability improved; conversely, a metric dropping does not prove risk dropped.

## 11. Avoiding Metric Gaming and Misguided Reactions

When metrics become rigid KPIs, teams can inadvertently optimize measurements rather than design quality.

| Misguided Reaction | Why It Harms | Better Assessment |
|---|---|---|
| Splitting classes solely to cut CBO | Adds classes and mappings without reducing risk | Inspect responsibilities, contracts, and change impact |
| Stuffing dependencies into a giant facade | Hides dependency counts, creates centralized abstraction | Evaluate capabilities and facade fan-in |
| Using `Object`, `Map`, or strings to cut type counts | Weakens contracts, pushes bugs to runtime | Use explicit types matching caller semantics |
| Converting every call to events | Increases consistency and distributed ops burden | Identify which tasks can truly run asynchronously |
| Turning every module into a separate service | Increases network, deployment, and data coupling | Pick boundaries by ownership and reasons to change |
| Excluding dependencies from reports by renaming packages | Merely alters metric categorization | Publish measurement rules and inspect dependency graphs |
| Applying uniform thresholds across all class types | Ignores roles and context | Compare components with matching roles and counting rules |
| Reporting only aggregate scores | Hides which dependencies drive risk | Retain lists, sources, and rationale |

A metric should serve as a decision-support tool. If a team can make numbers look better while callers still require lockstep edits or incidents still cascade, the metric is being misused.

## 12. Recording Improvement Decisions

For an important hotspot, save a short decision record so future teams understand the rationale and evaluation criteria.

Example template:

```text
Hotspot:
  LegacyPaymentManager

Observed evidence:
  - Provider SDK types appear in application package.
  - Checkout and refund callers change together during SDK upgrades.
  - Adapter contract tests do not cover outcome-unknown behavior.

Risk:
  A provider API change can affect several payment workflows and cause
  inconsistent retry behavior for operations whose outcome is unknown.

Target outcome:
  Provider SDK types and exceptions remain inside the payment adapter.
  Application callers use a stable payment port and error contract.

Verification:
  - Application/domain packages have no provider SDK dependency.
  - Contract tests cover decline, temporary failure and unknown outcome.
  - A provider SDK upgrade changes only adapter/configuration code.

Trade-offs and residual risks:
  - Mapping code must track provider semantics.
  - Sandbox integration tests remain necessary for provider behavior.
```

Decision records separate real outcomes from tracked metrics. They also clarify residual risks; no refactoring eliminates all coupling.

## 13. Risk-Based Improvement Target Selection Process

1. **Locate hotspots with metrics.** Use CBO, Ca/Ce, dependency cycles, or fan-out to assemble an investigation list.
2. **Inspect specific dependencies.** Classify abstraction/implementation, internal/external, stable/volatile, and owners.
3. **Collect change evidence.** Read change history, pull requests, release coordination, and incidents.
4. **Determine runtime impact.** Use traces, SLOs, failure rates, latency, and workflow states where appropriate.
5. **Assess likelihood and impact.** Note confidence; never convert missing data into low risk scores.
6. **Review detectability/recoverability.** Evaluate tests, monitoring, rollbacks, idempotency, and reconciliation.
7. **Write concrete outcomes.** Describe which callers or modules will be shielded when a specific change occurs.
8. **Compare options and costs.** Weigh ports/adapters, facades, module boundaries, events, versioning, or leaving unchanged.
9. **Pick a small slice.** Define tests, owners, guardrails, and clear completion criteria.
10. **Re-measure outcomes.** Track change scope, consumer coordination, failures, and replaceability; use structural metrics as supplementary evidence.
11. **Record residual risks.** Update decision records and backlogs as new evidence arrives.

## 14. Review Questions to Avoid Optimizing a Single Number

- Is the metric measuring a class, package, or module; what are the counting rules?
- Which specific dependency creates risk and why?
- Does that dependency change frequently or have a history of breaking changes?
- If the dependency changes or fails, which callers, data, and workflows are impacted?
- Is there evidence from change history, releases, traces, or incidents?
- Does the contract have an owner, version policy, and contract tests?
- Does the caller need immediate results or can it accept events/pending states?
- Does the option increase distributed, operational, or semantic coupling?
- Which outcome beyond metrics will prove success?
- Can a small slice be completed and safely rolled back?

## 15. Conclusion

Coupling improvement targets should stem from change risk and real-world impact. CBO, fan-in, fan-out, instability, and dependency cycles help spot hotspots, yet cannot by themselves assess dependency stability, workflow criticality, semantic coupling, recoverability, or coordination cost.

Combine metrics with change history, ownership, runtime traces, incidents, and contract tests. Then specify concrete outcomes, choose root-cause solutions, and verify via change scope, replaceability, reliability, and operational cost. Good design does not necessarily hold the lowest numbers; it lets changes happen at the right boundaries, with callers and consumers bearing only expected impact.
