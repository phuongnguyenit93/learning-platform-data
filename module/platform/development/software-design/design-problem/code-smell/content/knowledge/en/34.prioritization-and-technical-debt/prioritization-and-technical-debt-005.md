# Estimating Blast Radius, Effort, and Confidence of a Change

A team discovers three issues in an ordering system: a cancellation-fee formula duplicated across four channels; a long reporting function with only one caller; and a large service imported by eight modules while lacking tests. All three matter, yet the team cannot fix them all at once. Picking only the issue with the most lines or ugliest code may fail to reduce real risk.

To prioritize well, estimate at least three things: **impact and blast radius** if a change goes wrong or is skipped; **effort** to fix and ship the change into production; and **confidence** in current evidence and estimates. Place these alongside **urgency**, cost of delay, and the consequences of carrying existing technical debt.

Numbers help teams discuss transparently, without turning decisions into absolute mathematical truth. A high score can justify prioritizing investigation; a low score does not mean an issue is safe to ignore. Especially when impact/blast radius is large yet confidence is low, the right next step is often a small discovery activity to reduce uncertainty before committing to refactoring.

This lesson belongs to the **Prioritization and Technical Debt** chapter of **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. The module covers identifying **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, verifying with context, tests, and metrics, then selecting appropriate refactoring techniques. This lesson focuses on estimating scope, effort, and confidence to choose valuable, controllable changes.

## 1. Why Estimate Before Refactoring?

Refactoring is often defined as changing internal structure without altering observable behavior. Yet refactoring in a real codebase can still:

- Affect multiple callers or modules.
- Unexpectedly alter validation order, exceptions, or side effects.
- Touch stored data, schemas, events, or published APIs.
- Require extensive testing, migrations, release coordination, and post-deploy monitoring.
- Carry high risk due to missing tests or unclear rule ownership.
- Deliver long-term maintainability benefits while consuming capacity needed for other features.

Estimating helps answer:

1. If left unfixed now, who could suffer consequences and how severe are they?
2. Which components and contracts are impacted if we fix it?
3. How much effort is required to understand, modify, test, deploy, and observe?
4. Which assumptions are verified, and what remains unknown?
5. Can work be split into small, rollback-safe steps yielding early evidence?

**Prioritization is not ranking the ugliest code.** It is allocating engineering time to cut risk, support product goals, and make the system easier to change.

## 2. Distinguishing Impact Scope from Code Size

A 300-line function called by a single internal job may have a narrow change scope. An 8-line helper used in payments, refunds, reconciliation, and partner APIs can have a huge blast radius.

| Observation | What It Tells You | Insufficient to Conclude |
| --- | --- | --- |
| Line count | Textual size | Risk level or consumer count |
| Classes/files changed | Expected diff breadth | Number of affected behaviors |
| Direct callers | Visible dependency breadth | Indirect or external consumers |
| Dependent modules | Internal integration scope | Severity of failure |
| API/event consumers | External contract scope | Whether all consumers are active |
| Affected tables/data | Data scope | Ownership and rollback feasibility |
| People/teams needing alignment | Coordination scope | Exact technical effort |

### 2.1. Impact and Blast Radius Are Two Related Lenses

- **Impact** describes consequences if the change breaks or the current issue persists: lost money, corrupted data, contract breaches, disrupted workflows, or slowed delivery.
- **Blast radius** describes the breadth of components, users, tenants, workflows, and systems potentially affected.

For instance, a refund-fee rounding bug might sit inside one function yet affect every transaction across four channels. A bug in an internal tool might affect fewer users yet halt end-of-day reconciliation. Consider both severity and breadth.

## 3. Mapping Blast Radius

Before estimating, trace the boundaries a change may touch:

~~~text
                 Cancellation-fee policy change
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
        Customer API   Support Tool   Partner API
             |             |             |
             +-------------+-------------+
                           |
                           v
                  Cancellation Policy
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
         Refund DB      Audit Event   Reconciliation
~~~

This diagram does not claim every system has these components. It illustrates questions to check:

- Who calls the logic directly and indirectly?
- Are there shared jobs, queue consumers, webhooks, batches, or CLIs?
- Which APIs, SDKs, event schemas, or file exports do external consumers rely on?
- Are there multiple tenants, countries, currencies, or policy versions?
- Which data is read/written and who owns its invariants?
- Does the change affect authorization, privacy, or auditing?
- If rollout fails, can code simply roll back or must written data also be fixed?
- Are there consumers outside the repository or absent from the call graph?

### 3.1. Scope Layers to Document

| Layer | Examples | How to Verify |
| --- | --- | --- |
| **Function/class** | Callers, subclasses, shared helpers | Symbol search, IDE references, call graph |
| **Module/package** | Imports, public exports, dependency injection | Dependency graph, package exports, architecture tests |
| **Workflow** | Checkout, cancellation, settlement, notification | Use cases, sequence diagrams, integration tests |
| **Data** | Tables, indexes, event logs, caches, migrations | Repositories, SQL, schemas, data owners |
| **Contract** | REST, SDK, events, CSV, webhooks | API specs, consumer contracts, version history |
| **Runtime** | Workers, scheduled jobs, deployment units | Configuration, job registry, deployment manifests |
| **Organization** | Owners, reviewers, consumer teams | CODEOWNERS, review history, decision records |

Do not stop at callers inside source code. Off-repo consumers, historical data, and scheduled jobs can make scope far wider than a static call graph.

## 4. Assessing Impact Severity

For consistent discussion, a team can use a relative 1–5 scale. Example:

| Score | Impact Level | Example |
| ---: | --- | --- |
| **1** | Minor | Hard to read in an internal tool; easy workaround |
| **2** | Low | Slows a small team or requires occasional manual correction |
| **3** | Medium | Slows releases or causes errors in a recoverable workflow |
| **4** | High | Can miscalculate money/data, break consumer contracts, or impact multiple channels |
| **5** | Very high | Can cause severe data loss, outage of a core capability, or security risk |

Scores must rest on described consequences, not on feeling that code is very ugly. The same smell can have vastly different impact depending on where it lives.

### 4.1. Assessing Blast Radius

Another 1–5 scale can describe breadth:

| Score | Illustrative Breadth |
| ---: | --- |
| **1** | One function or one caller, no external contracts |
| **2** | One class or module, known and bounded consumers |
| **3** | One workflow or a few modules within the same application |
| **4** | Multiple channels, multiple teams, or multiple tenants |
| **5** | External consumers, multiple systems, or broadly shared data |

This is a team convention, not an industry standard. List key consumers alongside the score so reviewers see why that rating was chosen.

## 5. Estimating Full Effort

**Effort** is not just coding hours. A realistic estimate covers:

1. Reading code, tracing callers, verifying rules and owners.
2. Writing characterization tests or filling missing test coverage.
3. Modifying the implementation and required adapters.
4. Updating contracts, schemas, migrations, or fixtures if genuinely needed.
5. Running unit, integration, contract, and regression tests.
6. Code review, aligning with consumers/owners, and addressing feedback.
7. Rollout, observing metrics/logs, and preparing rollback.
8. Updating operational docs or migration guides.

### 5.1. Break Effort Down by Work Category

| Category | Question |
| --- | --- |
| **Discovery** | Do we need to uncover unknown consumers, owners, or semantics? |
| **Test** | Are tests sufficient to lock behavior before editing? |
| **Implementation** | Is the edit local or cross-module? |
| **Compatibility** | Must old APIs/events/schemas be preserved? |
| **Migration** | Do legacy data or consumers require version migration? |
| **Coordination** | Do other teams need to review or release in sync? |
| **Rollout** | Are feature flags, canary releases, monitoring, or rollback needed? |

Estimating implementation alone causes under-commitment. A 2-hour code refactoring can take days when consumer alignment and migrations are involved.

### 5.2. Use Estimate Ranges Under Uncertainty

Instead of writing "3 days" when consumer count is unknown, write:

- **Optimistic:** 1 day if only the three known internal callers exist.
- **Likely:** 2–3 days if contract tests and per-adapter migration are needed.
- **Pessimistic:** 5 days if external consumers or migrations surface.

Ranges are not promises. They expose assumptions and show what could expand the work. When new evidence arrives, update scope and estimates rather than defending stale numbers.

## 6. Assessing Confidence and Uncertainty

**Confidence** indicates how much the team trusts its evidence, scope, and estimate. It is not a precise statistical probability unless backed by statistical data.

| Score | Confidence Level | Typical Evidence |
| ---: | --- | --- |
| **1** | Very low | Only a hypothesis; callers, owners, and rules unknown |
| **2** | Low | Read part of the code; unknown consumers or behavior remain |
| **3** | Medium | Main callers identified and some tests exist, yet assumptions remain |
| **4** | High | Key dependencies, owners, contracts, and tests verified |
| **5** | Very high | Call graph/consumer inventory, reliable tests, and supporting change history exist |

Do not confuse confidence with impact. A change can have very high impact yet low confidence. That calls for early investigation—not automatic neglect or reckless large edits.

### 6.1. Separate Knowns, Assumptions, and Open Questions

| Category | Example |
| --- | --- |
| **Known** | Four adapters in the repo call the same fee function |
| **Known** | Three adapters have different response contracts |
| **Assumption** | No external SDK consumers call the internal function directly |
| **Unknown** | Does the reconciliation job recompute fees or read stored snapshots? |
| **Needs verification** | Business owner confirms three channels share the same policy |

An explicit list of assumptions beats an unexplained confidence score.

## 7. Resolving Uncertainty with Discovery Activities

When evidence is missing, do not pad estimates with arbitrary buffers. Identify the **most valuable question** and design a small activity to answer it.

| Unknown | Discovery Activity | Expected Output |
| --- | --- | --- |
| How many consumers exist? | Search symbols, event topics, API usage, job registry | Consumer inventory |
| Do formulas share semantics? | Compare inputs, units, rounding, validation, owners | Policy comparison table |
| Does the change break APIs? | Inspect schemas/specs and consumer contract tests | List of fields/errors to preserve |
| Are tests sufficient? | Run existing tests, analyze branches and failure history | Test gap list |
| Is data migration needed? | Check schemas and persisted records | Migration/rollback assessment |
| Is rollout safe? | Check feature flags, telemetry, rollback paths | Rollout plan |

A **spike** or discovery task should have a strict timebox and explicit output. Example: "In half a day, list every caller and contract of the cancellation-fee policy; output is a dependency map and assumptions to confirm with the owner." Never use "spike" as an excuse for an unbounded task.

## 8. A Transparent Prioritization Model

A team can use relative scores to sort candidates. Illustrative model used in this lesson:

\[
P = \frac{I \times B \times U \times C}{E}
\]

Where:

- \(I\): impact if the issue occurs or persists, from 1 to 5.
- \(B\): blast radius / consumer breadth, from 1 to 5.
- \(U\): urgency / cost of delay, from 1 to 5.
- \(C\): confidence in evidence and estimates, from 1 to 5.
- \(E\): relative effort, from 1 to 5.

Score \(P\) is strictly an **internal conversation tool**. The scales are ordinal, and multiplication does not produce probabilities or exact economic value. Teams must document rationale, risks, and assumptions alongside scores.

### 8.1. Why Include Confidence in the Model?

If impact and urgency are high yet it is unclear whether a change fixes the right root cause, implementation priority can get inflated. Low confidence lowers implementation priority in this model while signaling the need for a separate discovery task.

Never use low confidence to dismiss a critical risk. With high impact and low confidence, the right decision may be **prioritizing investigation**, because the cost of ignorance can be high.

### 8.2. Example Comparing Three Candidates

Suppose a team has three items:

| Candidate | Impact I | Blast Radius B | Urgency U | Confidence C | Effort E |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A. Consolidate cancellation-fee policy duplicated across four channels** | 4 | 4 | 4 | 5 | 3 |
| **B. Split a reporting helper with only one caller** | 2 | 1 | 2 | 4 | 1 |
| **C. Investigate large service with eight dependent modules and missing tests** | 5 | 5 | 3 | 2 | 5 |

Computing scores:

- A: \(4 \times 4 \times 4 \times 5 / 3 = 106.7\).
- B: \(2 \times 1 \times 2 \times 4 / 1 = 16\).
- C: \(5 \times 5 \times 3 \times 2 / 5 = 30\).

By implementation score, A ranks first. B has low effort yet low impact and narrow scope. C has huge impact and blast radius, yet low confidence and unclear effort; **do not launch a massive refactoring based on assumptions**. Create a discovery task for C to uncover owners, dependencies, test gaps, and failure modes.

### 8.3. Separating Discovery Work

A sensible plan could be:

1. Start A because evidence on the policy and four consumers is solid.
2. Run a timeboxed discovery task for C in parallel or before committing to large implementation.
3. Keep B in the backlog unless other benefits arise or upcoming work touches it.
4. After discovery, re-score C with updated confidence and effort.

Scores do not dictate execution order on their own when items have dependencies or different risk profiles. For instance, if B is a prerequisite for A, dependencies override score order.

## 9. Distinguish Refactoring Priority from Investigation Priority

An unclear problem should not jump straight into implementation. There are two types of work:

| Type | Goal | Deliverable |
| --- | --- | --- |
| **Discovery/investigation** | Reduce uncertainty and confirm root cause | Dependency map, test gaps, owners, estimates, and decision |
| **Implementation/refactoring** | Change understood structure or behavior | Small diffs, tests, migrations, and rollout plan |

Example:

- "Large service causes coupling across eight modules" is a hypothesis.
- "Identified three modules importing internal entities, two jobs recomputing fees, and one external consumer using the legacy response" is concrete evidence.
- "In one day, write contract tests and trial-migrate one caller" is discovery/vertical slice.
- "Migrate all eight modules, change API, and run data migration" is large implementation needing its own estimate.

**Do not cram discovery, refactoring, and business changes into one ticket** if doing so makes scope and acceptance criteria impossible to evaluate.

## 10. Technical Debt: Principal, Interest, and Cost of Delay

**Technical debt** is the consequence of an engineering choice that adds cost or risk to future work. Some debt is taken on intentionally to ship early; some accumulates through time pressure, missing knowledge, or shifting requirements.

Using the loan analogy:

- **Principal:** effort needed to fix the current design or code.
- **Interest:** recurring cost paid every time the team works around the issue.

For example, three copies of a fee policy may take only two days to consolidate. Yet every policy change forces the team to locate all three, review three times, and risk missing one channel. That recurring overhead is debt "interest."

### 10.1. Signs Debt Interest Is Rising

- The same change must be applied in multiple places.
- Review duration grows as reviewers compare copies.
- Bugs recur in a consumer that got overlooked.
- Test setups grow increasingly complex or flaky.
- New modules need workarounds to use legacy logic.
- Releases require coordinating multiple teams or versions.
- Onboarding slows because rules lack clear owners.
- Incidents and hotfixes cluster around the same hotspot.

### 10.2. Not All Debt Needs Immediate Repayment

Keeping an older abstraction can make sense if it is stable, rarely changes, and migration cost is high. A smell on a code path scheduled for deletion may not justify refactoring. Conversely, small Duplicate Code in fees, authorization, or billing may merit high priority because mismatch consequences are severe.

Ask:

1. Is the debt actively generating recurring cost?
2. Will upcoming product work touch this area?
3. If we wait a quarter, will scope or cost grow?
4. Can we chip away at debt in a small step inside ongoing product work?
5. Will repaying it measurably cut risk or speed up upcoming changes?

## 11. Assessing Cost of Delay in Context

**Cost of delay** is the cost or missed opportunity from postponing a change. It can include:

- Monetary or data losses/discrepancies if bugs continue.
- Support and manual-remediation costs.
- Features or releases delayed by coupling.
- Missed product opportunities from inability to iterate quickly.
- Contractual, audit, or operational risks.
- Growing coordination costs as consumers or teams multiply.

You cannot always convert it to dollars. Relative bands such as low/medium/high or 1–5 work well as long as evidence is stated.

### 11.1. Examples

| Issue | If Deferred | Relative Cost of Delay |
| --- | --- | --- |
| Duplicated refund-fee policy across four channels, threshold change coming next sprint | One channel may use stale policy; repeated tests and reviews | High |
| Long Method in a rarely changed report with a single internal owner | Remains hard to read, yet blocks no roadmap work | Low |
| Large service on checkout flow, frequent releases, missing tests | Every checkout edit increases regression risk and review time | High |
| Unclear class name causing neither confusion nor bugs | Cost is mainly aesthetic | Low |

These are illustrative relative ratings. The same smell can have a very different cost of delay if roadmap, traffic, or workflow criticality changes.

## 12. Distinguish Pure Refactoring from Behavior Changes

Before estimating, classify the goal:

| Change Type | Goal | Example | Must Protect |
| --- | --- | --- | --- |
| **Behavior-preserving refactor** | Restructure while preserving observable behavior | Extract policy, replace duplicated logic with one implementation | Outputs, errors, ordering, side effects, contracts |
| **Behavior change** | Modify business rules | Change fee threshold or waiver order | New requirements, acceptance criteria, migration |
| **Boundary/contract change** | Alter API, event, or schema | Change partner response field | Versioning, consumer migration, compatibility |
| **Data migration** | Change stored structure/values | Backfill columns or migrate states | Backups, idempotency, rollback/forward recovery |

If one task both consolidates a policy and changes the fee threshold, it is hard to tell which tests guard the refactoring and which verify the new rule. Split them or state separate objectives and acceptance criteria.

### 12.1. Cancellation-Fee Policy Example

Before refactoring, four adapters share an identical formula. The business owner confirmed identical units, thresholds, and rounding. Planned changes:

- Create one internal policy.
- Keep the four public methods/DTOs unchanged.
- Migrate adapters to the new policy one by one.
- Add policy unit tests and contract tests.

This is a behavior-preserving refactoring under verified assumptions. Changing the fee from 5% to 6% at the same time is a behavior change requiring a separate product decision.

## 13. Estimating Blast Radius and Effort for a Concrete Change

Use an impact table:

| Component | Current State | Planned Change | Verification Method |
| --- | --- | --- | --- |
| Customer API | Computes fee itself, returns `cancellationFeeVnd` | Call policy, preserve response | Contract test |
| Support Tool | Computes fee itself, returns `fee` | Call policy, preserve response | Contract test |
| Partner API | Computes fee itself, returns `feeVnd` | Call policy, preserve response | Partner fixtures/contract |
| Reconciliation job | Unclear whether fees are recomputed | No commitment before discovery | Search job, inspect snapshots |
| Cancellation policy | No single owner | Add internal policy | Unit tests and owner review |
| Persistence/events | Unchanged per assumed scope | Unchanged | Existing regression/integration tests |

The table clarifies **what changes, what stays intact, and what remains unknown**. It sharpens effort estimates and prevents scope creep.

### 13.1. Estimating Effort by Work Package

Illustrative rough estimate for the four verified adapters:

| Task | Illustrative Estimate |
| --- | ---: |
| Characterization/contract tests for four adapters | 0.5–1 day |
| Create policy and unit tests | 0.5 day |
| Migrate four adapters slice by slice | 0.5–1 day |
| Review, regression testing, and feedback fixes | 0.5–1 day |
| Rollout/observation if needed | 0.5 day |
| **Total** | **2.5–4 days** |

This is an illustrative estimate, not a forecast for a real repository. It assumes no unknown external consumers, no schema changes, and no data migration. If discovery reveals a fifth job or divergent semantics, update scope immediately.

## 14. Prioritize by Risk, Not Score Alone

A low-scoring item may still need immediate action if:

- It is a prerequisite for a critical change.
- It carries a security or data-loss risk requiring immediate containment.
- A fixed contractual or release deadline applies.
- A low-probability failure mode has catastrophic consequences.
- Small work unblocks multiple teams.

Therefore, after scoring, apply **risk gates**:

| Question | Action |
| --- | --- |
| Ongoing risk of data loss or transaction corruption? | Evaluate immediate mitigation and owner right away |
| Authorization/tenant-isolation gap? | Follow the organization's security process |
| Contractual API/compliance deadline? | Record date and affected consumers |
| Mandatory dependency? | Order by prerequisites |
| Can it roll back? | If not, increase verification rigor and rollout planning |
| Low confidence yet high impact? | Prioritize discovery before implementation |

Never let a scoring formula override real safety constraints or hard deadlines.

## 15. Slicing Large Changes into Verifiable Steps

When blast radius is large, lower risk with reviewable slices:

~~~text
1. Build consumer inventory and baseline
                 |
                 v
2. Write characterization/contract tests
                 |
                 v
3. Create internal policy without changing callers
                 |
                 v
4. Migrate adapter A -> run tests
                 |
                 v
5. Migrate adapter B -> run tests
                 |
                 v
6. Migrate remaining consumers
                 |
                 v
7. Monitor results and retire old code paths
~~~

Each slice needs:

- Clear objective and scope.
- Specific caller/contract.
- Tests confirming behavior.
- Failure detection signals.
- Safe rollback or roll-forward path.
- Owner review.

### 15.1. When Are Feature Flags Useful?

Feature flags help roll out by tenant or traffic when behavior changes can toggle safely. Yet flags introduce extra state and branches. They require an owner, default value, telemetry, removal deadline, and tests for both states. Do not add a flag to an internal behavior-preserving refactoring if it brings no real rollout benefit.

### 15.2. Rollback vs. Roll-Forward

- **Rollback** works when code can revert to an earlier version while data and events stay compatible.
- **Roll-forward** is needed once new data is written or events emitted that old code cannot interpret; you must fix forward or run compensating actions.

Estimates must account for backward compatibility and emitted data, not just `git revert`.

## 16. Tracking Outcomes After Prioritization

After refactoring, evaluate outcomes against original goals:

| Goal | Trackable Signal |
| --- | --- |
| Reduce Duplicate Code | Verified policy-enforcement sources |
| Reduce Shotgun Surgery | Places edited when changing one single-owner rule |
| Reduce blast radius | Exposed internal dependencies or consumers needing alignment |
| Improve testability | Stable unit/contract tests, minimal global setup |
| Reduce regressions | Recurring bugs across channels after edits |
| Lower change effort | Lead time from request to merge/release for comparable edits |
| Improve ownership | Decisions with clear owners and right-team reviews |
| Increase confidence | Verified assumptions, closed contract/test gaps |

Do not make lines-of-code reduction the primary measure. Refactoring can raise line count due to explicit types, contracts, and tests while cutting risk sharply.

### 16.1. Before-and-After Comparison

Record baseline before starting:

- Number of policy copies.
- Known consumers.
- Tests guarding each contract.
- Past changes that required multi-place edits.
- Related bugs or incidents.
- Recent review and rollout effort.

After changing, re-measure with the same scope and definitions. Without a baseline, treat the first measurement as establishing data rather than claiming an exact percentage improvement.

## 17. Common Mistakes When Prioritizing

**Picking the ugliest code by gut feel.** Line count, class names, or reviewer annoyance never replace impact and consumer inventory.

**Estimating only coding hours.** Omitting discovery, tests, migrations, coordination, rollout, and observation.

**Assigning confidence 5 because the team agrees.** Consensus does not replace evidence of callers, owners, contracts, and tests.

**Treating scores as objective truth.** 1–5 scales are ordinal; scores support relative comparison within one context.

**Letting low confidence erase a risk.** High impact with weak evidence usually demands early discovery.

**Mixing discovery and implementation in one estimate.** While consumers are unknown, implementation numbers are unreliable.

**Assuming every refactoring is behavior-preserving without tests.** Altering errors, ordering, rounding, events, or timing can change behavior.

**Ignoring external consumers.** In-repo call graphs miss SDKs, partners, jobs, or integrations.

**Counting modules without weighing severity.** One bug in a billing module can outweigh ten auxiliary modules.

**Slicing too small without standalone value.** Each slice must be reviewable, testable, and deliver evidence or rollback safety.

**Adding feature flags with no removal plan.** Long-lived flags raise complexity and create stale branches.

**Never re-measuring afterward.** The team never learns whether debt interest or change amplification actually dropped.

## 18. Practice Scenarios

### Scenario A — Policy Duplicated Across Channels

Four APIs compute the same cancellation fee independently. The owner confirmed identical thresholds, units, and rounding; a policy update is slated next sprint.

**Question:** What should be prioritized?

**Hint:** High impact and urgency, clear consumer inventory so high confidence. Prioritize contract tests and policy consolidation while preserving each channel's DTO. Estimate tests, adapters, reviews, and rollout.

### Scenario B — Large Service with Sparse Evidence

A 1,500-line class is imported by eight modules. Tests are missing, and it is unknown which module calls which method or whether external consumers exist.

**Question:** Should we estimate one week to split the class right now?

**Hint:** Not yet. Run a timeboxed discovery task: group methods by capability, map dependencies, identify public contracts and test gaps. Then pick an owned slice and re-estimate.

### Scenario C — Long Method in a Rarely Changed Job

A reporting job has a 250-line function running internally once a month with few bugs and no roadmap work.

**Question:** Should it rank above the cancellation-fee policy?

**Hint:** Not based on length alone. Compare impact, urgency, consumers, change frequency, and cost of delay. Log the debt and wait until the job changes.

### Scenario D — Small Helper with High Risk

A 6-line helper checking tenant access is used across every endpoint. Tests do not cover tenant-mismatch cases.

**Question:** Does small size mean low effort/priority?

**Hint:** No. Blast radius and security impact are high. Prioritize verifying semantics, adding tests, and following the appropriate security process.

### Scenario E — Low Confidence, Tight Deadline

A partner API may deprecate an old version in 30 days, yet the team does not know which consumers still call it.

**Question:** How should implementation be scored?

**Hint:** Do not guess. Prioritize discovery immediately: telemetry, partner inventory, contracts, and owners. Once data is clear, estimate migration and rollout.

### Scenario F — High Score with a Prerequisite

Policy refactoring scores high, yet the shared test harness must be fixed first to test all four adapters.

**Question:** Should the policy change start first?

**Hint:** Order by dependencies. Complete a minimal test-harness step first, then migrate the policy; include the prerequisite in effort.

### Scenario G — Technical Debt with Rising Interest

A duplicated rule has caused zero incidents, yet twice a month edits must update three copies and undergo repeated reviews.

**Question:** What evidence supports prioritizing it?

**Hint:** Commit history, review effort, rule-divergence frequency, edit time, and roadmap. Recurring debt interest can justify consolidation even before an incident occurs.

### Scenario H — Refactoring with Hard-to-Rollback Migration

A module changes schema and event version simultaneously. New code works, yet legacy consumers cannot parse the new event.

**Question:** What did the estimate miss?

**Hint:** Consumer compatibility, dual-read/write or versioned events, ordered rollout, already-emitted data, and a roll-forward plan—not merely code-migration effort.

## 19. Change Estimation and Prioritization Checklist

1. **Problem statement:** Which smell or debt is being addressed? Are there concrete examples and an owner?
2. **Behavior:** Is this a behavior-preserving refactoring, rule change, or contract/data change?
3. **Impact:** What happens if a bug occurs or debt persists?
4. **Blast radius:** Which callers, modules, workflows, tenants, data, jobs, and external consumers are affected?
5. **Urgency:** Is there a concrete deadline, roadmap item, incident, or cost of delay?
6. **Confidence:** What is verified? Which assumptions and unknowns remain?
7. **Discovery:** Is there a timeboxed activity to cut uncertainty before estimating implementation?
8. **Effort:** Does the estimate include discovery, tests, implementation, migration, reviews, coordination, and rollout?
9. **Risk gates:** Do critical data, security, contractual, or failure modes require special handling?
10. **Dependencies:** What are prerequisites? Can work be split into independent slices?
11. **Compatibility:** Which APIs, DTOs, events, errors, ordering, and consumers must remain compatible?
12. **Rollback:** Can it revert cleanly? If data/events changed, is roll-forward or compensation needed?
13. **Evidence:** Do tests, metrics, history, or incidents back up the ratings?
14. **Outcome:** What will be measured afterward to confirm blast radius, effort, or debt interest decreased?

## Key Takeaways

- **Impact** describes consequences; **blast radius** describes affected breadth; file size represents neither.
- **Effort** must include discovery, testing, implementation, migration, coordination, rollout, and monitoring—not just coding hours.
- **Confidence** reflects the quality of evidence and assumptions; high impact with low confidence usually calls for early discovery.
- **Priority scores are conversation tools**, not mathematical truth. Combine them with risk gates, dependencies, and cost of delay to decide.
- **Technical debt has principal and interest**: prioritize when recurring cost, risk, or upcoming changes are large enough; re-measure outcomes afterward.
