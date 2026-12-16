# Correlating Metrics with Modification Time, Testing, and Diagnosis

A module with many dependencies is not necessarily hard to change. A module with few dependencies is not necessarily independent if it shares data, relies on implicit execution ordering, or requires multiple teams to coordinate on every edit. Structural metrics reveal one part of the dependency graph; modification time, testing scope, and diagnosis time reveal how those dependencies affect day-to-day work.

**Correlating coupling metrics with modification time, testing, and diagnosis** combines architectural numbers with evidence from the change and operational lifecycles. Instead of concluding a module is tightly coupled merely because it has many imports, you check how long changes there take, how many components they spread to, which tests must run, how long failures take to detect and isolate, and whether multiple owners or synchronized deployments are required.

For modules aiming at loosely coupled design, measurement must serve a concrete decision: which boundaries cause changes to propagate, which boundaries need protection, and whether changeability genuinely improved after refactoring. No single metric proves good or bad coupling. Read metrics together, compare equivalent changes, and verify with real examples.

## 1. Why Correlate Multiple Metric Groups?

There are three main evidence groups:

1. **Structural metrics** show who a component depends on, who depends on it, and whether the graph contains cycles.
2. **Change and testing metrics** show whether a change spreads widely, stretches feedback loops, or forces a large regression scope.
3. **Diagnosis and operational metrics** show whether, when failures occur, the system makes it easy to pinpoint the failing component and bound impact.

For example, a `Pricing` module has high fan-in because many consumers call the pricing API. High fan-in can be completely reasonable if the API is stable, contract tests protect consumers, and implementations change without editing callers. Conversely, a module with only two dependencies where both access the same mutable state and must deploy in strict order can create massive operational coupling.

| Evidence Group | Question to Answer | Example Metrics |
|---|---|---|
| Structural | How are dependencies connected? | Fan-in, fan-out, CBO, cycles, shared data access |
| Change | How many places must a requirement touch and how long does it take? | Change lead time, active time, change amplification, touched modules/owners |
| Testing | Is regression scope and feedback broad or slow? | Test scope, test duration, flaky rate, contract failures, escaped defects |
| Diagnosis | When a failure occurs, how long does finding the owner and root cause take? | Time to detect, time to isolate, MTTR, trace fan-out, alert fan-out |
| Release | Can components release independently? | Simultaneous deployments, release blocking, rollback coordination |

The goal is linking structure to consequences. If dependency counts grow while modification time, test scope, and diagnosis stay steady, there is no evidence forcing a refactoring solely to lower the numbers. If structural numbers look small yet every change modifies multiple modules, that is a signal to hunt for hidden coupling.

## 2. Measuring Dependency Structure

Structural metrics are a starting point for locating areas to investigate. They describe the source-code or module dependency graph, not directly the cost of change.

### Fan-in and Fan-out

- **Fan-in** is the number of components depending on a component.
- **Fan-out** is the number of components a component depends on.

A module with high fan-in may be a shared abstraction, or a change point with a large blast radius. A module with high fan-out may be coordinating too many capabilities or knowing too many external details.

Example:

~~~text
       Order ----+
       Checkout -+----> Pricing Contract
       Catalog --+
       Report ---+

       Checkout ----> Payment
       Checkout ----> Inventory
       Checkout ----> Customer
       Checkout ----> Promotion
~~~

`Pricing Contract` has high fan-in because many consumers need pricing. `Checkout` has high fan-out because it orchestrates many dependencies. Both must be evaluated against responsibilities, contracts, and change frequency.

### Afferent and Efferent Coupling

In some module/package measurement models:

- **Ca (afferent coupling)**: number of external modules depending on the examined module.
- **Ce (efferent coupling)**: number of external modules the examined module depends on.

A common reference metric is instability:

\[
I = \frac{Ce}{Ca + Ce}
\]

If both Ca and Ce are 0, the metric is undefined and must be handled separately in reports. I near 0 indicates the module has many consumers depending on it relative to outgoing dependencies; I near 1 indicates the module depends on more external modules than consumers depend on it.

Instability is not a quality score. A core domain module can have high Ca and require a very stable contract. An edge adapter can have high Ce yet remain well isolated. Read the metric alongside the module's role and actual cost of change.

### CBO, Dependency Cycles, and Shared Data

Some tools measure **Coupling Between Objects (CBO)** or the number of types a class directly depends on. This metric helps find classes knowing too many distinct types, though it does not capture semantic or ownership coupling.

Other structural signals:
- Dependency cycles between packages or modules.
- Multiple modules importing internal packages of the same owner.
- Multiple components writing to the same table or mutable object.
- A public interface exposing multiple SDK/ORM types.
- A schema change forcing multiple consumers to update together.

Distinguish permitted dependencies through public contracts from dependencies on implementations. Two imports may carry equal weight in a graph yet vastly different risk of change.

## 3. Measuring Modification Time

Modification time shows how long a change request takes from start to integrated or released result. It is primary evidence of coupling cost.

Useful metrics:

- **Change lead time:** time from when change work starts or is accepted per team definition until the change is released.
- **Active implementation time:** time genuinely spent on analysis, coding, and review.
- **Waiting/coordination time:** time spent waiting on other owners, contract decisions, environments, or deployment schedules.
- **Change amplification:** number of modules, packages, repositories, or services requiring edits for one requirement.
- **Rework rate:** share of work requiring rework because changes spilled over to consumers or contracts were unclear.
- **Parallel release dependency:** number of components needing synchronized release for a change to take effect.

Start and end milestones must be defined consistently. If one team measures from ticket creation and another from first commit, figures are not directly comparable.

### Change Amplification

You can start with a simple count:

\[
A = \text{number of modules that must change to fulfill one requirement}
\]

For example, if a pricing rule change requires editing `Pricing`, `Order`, `Checkout`, `Report`, and two consumer APIs, the number of touched modules is 5 if those consumer APIs sit in two separate modules. That number alone does not say whether the change is bad; you need to know whether those modules genuinely needed contract updates or merely updated tests/adapters.

Classify edits:
- Modules changing implementation.
- Consumers changing due to contract changes.
- Modules updating only tests or fixtures.
- Modules forced to change due to accessing internal details.
- Modules changing for data migrations or rollouts.

Classification separates reasonable change scope from propagating coupling.

### Example of Time and Scope

A previous change required:
- 2 days to identify impacted consumers.
- 3 days to modify 4 modules.
- 2 days waiting for other teams to confirm the API.
- 1 day for ordered deployment.

After establishing a stable Pricing contract and moving consumers to adapters, an equivalent change might require:
- Half a day modifying the implementation.
- One day for review and running contract tests.
- Zero consumer edits or synchronized deployments.

This is stronger evidence than merely reporting that import counts between modules dropped. Still, compare changes of equivalent complexity and risk.

## 4. Measuring Testing Scope and Cost

Coupling often surfaces through the testing scope required to change a component safely. If modifying one small module forces running the entire system, waiting on multiple environments, or fixing scores of consumer tests, investigate why boundaries fail to protect contracts.

Signals to observe:

- Number of modules or packages with affected tests.
- Number of tests that must run for a change.
- Feedback time from fastest tests until required suites finish.
- Waiting time for integration environments or test data.
- Flaky test rate and rerun counts.
- Contract errors caught prior to merge.
- Compatibility errors discovered after deployment.
- Number of consumers needing fixture or mock updates after internal changes.

### Distinguishing Test Scope and Test Duration

A large test suite can run fast via parallelization; a small test suite can be slow waiting on external systems. Measure all four:
- **Scope:** how many tests/modules/services are triggered.
- **Duration:** how long feedback takes.
- **Stability:** whether tests give consistent results.
- **Diagnostic quality:** when failing, whether it pinpoints the violated contract or component.

For instance, an internal `Inventory` change breaks 25 consumer tests because all of them mock `InventoryEntity`. That signals internal types leaked across the boundary. If consumer tests depend only on `InventoryPort` and stay green when entity schemas change, the test scope reflects a healthier contract.

### Distinguishing Justified Broad Testing from Coupling-Induced Broad Testing

A change can legitimately impact many modules—for instance, a tax rule change affecting pricing, invoicing, and reporting. Broad testing is necessary there.

Conversely, if renaming an internal column in `Pricing` breaks `Order`, `Checkout`, and `Reporting` tests, broad test scope likely signals implementation leakage.

Inspect why tests failed:
- Did the public contract actually change?
- Do consumers depend on internal types or schemas?
- Do test fixtures simulate provider internals incorrectly?
- Do tests share database state?
- Is an integration test verifying a necessary cross-domain workflow?

Do not aim to cut test counts at all costs. Aim to select the right tests based on contracts and risk.

## 5. Measuring Diagnosis Time and Fault Isolation

Coupling does not just make changes harder; it makes failures harder to locate. A request may traverse multiple services, queues, and adapter layers. Without correlation IDs, traces, and clear ownership, operations must hunt through fragmented logs.

Useful metrics:

- **Time to detect:** from when the error starts until the system or operator notices.
- **Time to isolate:** from detection until the failing component or boundary is identified.
- **MTTR (Mean Time to Restore/Recover):** average time to restore service per the organization's operational definition.
- **Alert fan-out:** number of teams or services receiving alerts for a single incident.
- **Trace fan-out:** number of spans or dependency hops inspected to understand one request.
- **Unknown ownership rate:** share of incidents lacking a clear accountable team or component.
- **Cross-service diagnosis count:** number of services investigated before finding root cause.

A service with many dependencies can still be easy to diagnose if every boundary carries trace context, error classification, and clear ownership. Conversely, a monolith can be hard to diagnose if modules share logs without correlation or mutate shared state.

### Using Traces to Spot Actual Dependency Paths

A distributed trace may show:

~~~text
HTTP request
  |
  +-- Checkout (120 ms)
       |
       +-- Pricing (20 ms)
       |
       +-- Inventory (timeout 2 s)
       |     |
       |     +-- Stock database (1.8 s)
       |
       +-- Payment (80 ms)
~~~

If a request slows down due to an `Inventory` timeout, the trace reveals which dependency dominates latency. Also inspect:
- Is `Inventory` being called too many times?
- Does `Checkout` have overlapping retries?
- Does the contract specify clear timeouts/deadlines?
- Can a pending state or async workflow be returned?
- Does the fault belong to `Inventory`, the database, or how the consumer uses the API?

Do not infer that dependencies must be deleted just because a trace has many hops. Separate necessary hops from chatty communication, retry loops, and dependencies lacking fallbacks.

## 6. Correlation Matrix: Which Metrics Accompany Which Symptoms?

The table below links structural signals with change, testing, and diagnosis evidence.

| Structural Metric | Change Symptoms | Testing Symptoms | Diagnosis Symptoms | Investigation Direction |
|---|---|---|---|---|
| High fan-in | Small change affects many consumers | Many contract tests need updates | One fault ripples across many flows | Check contract stability and compatibility |
| High fan-out | Editing one use case requires many owners | Broad integration suites, many fixtures | Traces show many dependency hops | Review orchestration and cohesion |
| High CBO | One class edit drags many other types | Unit tests require extensive mocks | Stack traces span many abstractions | Split responsibilities and ports by capability |
| Dependency cycle | Changes require grouped build/deploy | Test setup struggles to isolate modules | Incident ownership is unclear | Break cycles and clarify owners |
| Shared database writes | Migrations force edits across services | Integration tests share state | Hard to tell who wrote bad data | Return write authority to owner |
| Leaked SDK types | SDK upgrades ripple across packages | Consumer tests break on vendor types | Error handling is scattered | Wrap SDK in adapter and map errors |
| Temporal dependency | Ordered deployments or startups required | Tests sleep or flake | Timeouts and races hard to reproduce | Publish readiness, deadlines, and clocks |
| Shared mutable state | Editing one place causes side effects elsewhere | Tests depend on execution order | Bugs fail to reproduce reliably | Encapsulate state and ownership |

This table is a hypothesis-generation tool, not an automatic verdict. A symptom can have multiple causes. For instance, flaky tests can stem from shared test data, schedulers, or environments rather than architectural coupling.

## 7. Reading Metric Combinations Instead of Single Numbers

Certain combinations offer clearer signals:

**High fan-in + long modification time + many consumers forced to edit.** The central module's contract may be unstable or exposing implementations. Inspect which consumers genuinely need edits and whether a compatibility layer helps.

**High fan-in + frequent implementation changes + stable consumer tests.** The boundary may be working properly: many consumers share a stable contract while the owner evolves the implementation. Do not shrink fan-in just because the count is high.

**High fan-out + high change amplification + long wait on multiple owners.** The use case may coordinate too many capabilities or business boundaries may be misaligned. Consider workflow orchestration, events, or splitting capabilities.

**Low CBO + high diagnosis time + many ownerless incidents.** Coupling may hide in shared state, configuration, event semantics, or runtime dependencies invisible to import graphs.

**Large test scope + rising test duration + frequent post-deploy contract bugs.** Contract tests may be missing or consumers rely on internal details. Check which tests protect public behavior versus locking down implementation.

**Lower dependency count + unchanged modification time.** Refactoring may merely have relocated dependencies or added abstractions without reducing consumer coordination. Re-evaluate using change data.

## 8. Establishing a Baseline Before Refactoring

To know whether refactoring improved things, record the state prior to change.

A practical baseline might gather:
- Fan-in/fan-out or Ca/Ce for target modules.
- Dependency cycles and shared data accesses.
- Modules/files/owners touched in recent changes.
- Median and p75/p90 change lead time by change category.
- Test feedback time and flaky rate.
- Affected consumer contract tests.
- Time to isolate and MTTR for related incidents.
- Simultaneous deployments or dependency rollout waits.

Do not attempt to collect every metric across the entire codebase at once. Pick an area with clear symptoms, pick representative change categories, and gather enough data to compare.

### Normalizing Data

Comparing two changes makes sense only when they are roughly equivalent. Record:
- Business complexity.
- Number of requirements and acceptance criteria.
- Risk level or security requirements.
- Number of actually affected consumers.
- Number of participating teams.
- Whether the change requires data migration.
- Whether the change depends on release windows or external approvals.

A major migration will take longer than a small copy tweak even with healthy coupling. Failing to adjust for complexity makes teams misattribute every time difference to architecture.

## 9. Designing Before-and-After Measurements

A useful measurement plan includes:
1. **Scope:** which module or boundary is evaluated.
2. **Hypothesis:** which coupling type is believed to inflate cost.
3. **Primary metrics:** e.g., consumers needing edits or time to isolate.
4. **Guardrail metrics:** e.g., defect rate, latency, test reliability, or data consistency.
5. **Observation window:** enough equivalent changes before and after refactoring.
6. **Comparison conditions:** identical definitions, tooling, and measurement procedures.

Example hypothesis:

> If `Order` depends only on `InventoryPort` instead of the internal `InventoryRepository`, inventory schema changes will not require editing `Order` or expanding `Order`'s contract test scope.

Primary metrics:
- Inventory schema changes requiring edits to `Order`.
- Number of affected consumer tests.
- Time from schema change until releasability.

Guardrail metrics:
- Inventory behavior tests remain green.
- `Order` contract tests remain green.
- No rise in stock errors or reservation mismatches.
- Latency and error rates of the reserve flow do not degrade.

After refactoring, observe multiple real schema or implementation changes. A single successful deployment is insufficient to conclude boundaries are stable.

## 10. Consolidated Example: Pricing Module with Multiple Consumers

Suppose `Pricing` is called by `Checkout`, `Catalog`, `Promotion`, and `Reporting`. Before refactoring, consumers import `PriceEntity` and call `PricingRepository` to compute prices themselves.

Initial evidence:

| Evidence | Before Refactoring |
|---|---|
| Consumers depending on internal entity/repository | 4 modules |
| Modules touched when pricing schema changes | 4 |
| Independent contract tests | None yet |
| Tests needed for confidence | Full integration suite |
| Time to identify impacted consumers | 1–2 days |
| Teams needing coordination | 3 |

The team creates a `PricingQuery` contract returning `PriceQuote` with currency, amount, applied rules, and necessary version. `Pricing` retains ownership of pricing calculation; consumers do not import entities or repositories. Adapters and contract tests verify semantics.

After several implementation changes:

| Evidence | After Refactoring |
|---|---|
| Consumers depending on internal entity/repository | 0 |
| Consumer modules needing edits on internal schema changes | 0 across observed changes |
| Independent contract tests | Yes |
| Tests needed | Pricing tests and relevant contract suites |
| Time to identify impacted consumers | Minutes via catalog/CI |
| Teams needing coordination | 1 owner, unless contract changes |

This is an illustrative example, not benchmark data. What matters is that post-refactoring metrics come from real changes under identical measurement rules. If contract semantics change, consumers may still require edits; the aim is preventing propagation when internal implementations change.

## 11. Correlating Modification Time with Testing Time

Total duration of a change can be decomposed into components:

\[
T_{total} = T_{analysis} + T_{implementation} + T_{review} + T_{test} + T_{coordination} + T_{release}
\]

This is a simple analytical model; in practice several phases run in parallel or overlap. Even so, tracking each component highlights where time goes.

For example:
- Test duration share grows while active implementation stays flat: suites may be too broad or test environments slow.
- Coordination time grows: possibly too many owners or release dependencies.
- Analysis time grows: possibly missing contract catalogs, ownership, or traces.
- Rework grows: contract semantics may be unclear or tests fail to cover behavior.
- Release time grows: possibly ordered deployments or waiting on consumer migrations.

Do not rely solely on total lead time. Two changes with identical lead time but different root causes require different solutions.

## 12. Correlating Test Failures with Contract Changes

An internal change can break consumer tests because:
- The consumer imports internal types.
- Consumer mocks simulate implementation rather than public behavior.
- Contract tests caught a real behavior change.
- Fixtures or shared database state couple tests together.
- Contract schema versions fell out of sync.

Classify test failures:
- **Contract regression:** provider broke a published commitment.
- **Consumer migration required:** contract changed intentionally and consumers must upgrade.
- **Implementation leakage:** consumer depended on non-contract details.
- **Test coupling:** tests depend on unstable data or ordering.
- **Environment failure:** failure from environment, network, or test service.

If every test failure is labeled a regression, teams may cling to old implementations unnecessarily. If every failure is dismissed as flaky, broken contracts go unnoticed.

## 13. Correlating Diagnosis with Ownership Boundaries

Long diagnosis times can stem from several causes:
- Not knowing which service owns the data.
- Logs lacking correlation IDs across boundaries.
- Error codes failing to separate provider faults from business declines.
- Consumer retries masking the initial failure.
- Multiple modules writing to shared state.
- Alerts firing only on consumer symptoms rather than provider root cause.
- Missing owner dashboards or runbooks.

To measure and improve:
- Propagate correlation/trace IDs across requests and messages.
- Attach service/module owners in a catalog.
- Classify errors by contract.
- Track dependency latency and timeouts separately.
- Measure time from alert to component isolation.
- Record incidents requiring multi-team investigation.
- Inspect blast radius and fallback behavior.

A healthy boundary does not mean consumers never receive provider errors. It helps consumers know which error category occurred, which owner is accountable, and whether to retry, fall back, pend, or fail.

## 14. Metrics That Can Mislead

Coupling metrics are easily misoptimized when treated as standalone targets.

**Lowering import counts by creating a Shared package.** Module dependency counts may drop while everything still depends on a frequently changing intermediary package.

**Shrinking test scope by deleting tests.** Pipelines finish faster while defect risks and incident costs climb.

**Lowering change amplification by merging modules.** Touched module counts drop while modules grow larger, mixing owners and reasons to change.

**Lowering MTTR by quickly restarting services.** Services recover temporarily while root causes stay unresolved and incidents recur.

**Lowering fan-out by calling an aggregator.** Direct dependency counts drop while the aggregator absorbs logic and coupling from multiple domains.

**Lowering lead time by skipping reviews or rollouts.** Speed rises while quality and risk controls erode.

Therefore, always pair primary metrics with guardrail metrics. For instance, shrinking test duration must pair with defect rates, contract coverage, and escaped failures. Shrinking change amplification must pair with correctness, data consistency, and synchronized deployment counts.

## 15. Choosing Baselines and Trends Over Universal Thresholds

No single fan-in, CBO, or change lead time threshold fits every module. A shared domain contract can rightly have very high fan-in and stay stable. An adapter with few consumers can carry high risk if it holds credentials or executes critical side effects.

Prefer:
- Dedicated baselines per module or peer module group.
- Trends over time rather than single snapshots.
- Percentiles (p50/p75/p90) alongside averages when data is skewed.
- Comparisons grouped by change category.
- Alert thresholds to prompt investigation rather than auto-verdicts of bad architecture.
- Time-bound improvement targets with explicit owners.

When sample sizes are small, do not treat an average as strong proof. Document sample size, observation window, and major outliers.

## 16. Process for Correlating Metrics in a Review

Use this sequence when reviewing a module:

1. **Define the boundary:** document capabilities, owner, consumers, and public contracts.
2. **Collect structure:** fan-in, fan-out, Ca/Ce, cycles, CBO, and shared data accesses.
3. **Select representative changes:** gather several recent change requests and classify complexity.
4. **Measure durations:** separate analysis, implementation, review, testing, coordination, and release.
5. **Measure change amplification:** record touched modules, files, consumers, and owners.
6. **Measure testing:** test scope, duration, flaky rate, contract failures, and escaped defects.
7. **Measure diagnosis:** time to detect, time to isolate, MTTR, and involved services/teams.
8. **Correlate:** locate metric combinations showing where dependencies generate cost.
9. **Formulate hypothesis:** specify which boundary or contract needs change and expected results.
10. **Try a small slice:** refactor one capability or consumer path first.
11. **Re-measure:** apply identical definitions and equivalent change types.
12. **Decide:** continue, adjust, or stop refactoring based on evidence and guardrails.

Do not start by setting a target like "cut fan-out by 20%" without knowing what harm fan-out causes. Start from an observable problem, such as schema edits forcing multi-consumer changes or provider failures taking too long to isolate.

## 17. Tracking Table Template

A simple tracking table can include:

| Field | Content |
|---|---|
| Module/Boundary | Component or contract being evaluated |
| Owner | Accountable person/team |
| Change ID | Identifier of representative change |
| Change type | Internal implementation, contract, schema, behavior, operational |
| Structural metrics | Fan-in, fan-out, Ca, Ce, cycles |
| Change impact | Count of touched modules/files/consumers/owners |
| Change time | Analysis, implementation, coordination, testing, release |
| Test impact | Scope, duration, flaky rate, contract failures |
| Diagnosis | Time to isolate, MTTR, trace/alert fan-out |
| Risk guardrails | Defects, latency, data consistency, rollback |
| Evidence | PR, CI run, trace, incident, or release record |
| Decision | Refactor, monitor, accept, or leave unchanged |
| Review date | Next review date |

Data must cite sources and definitions. For instance, "time to isolate = 40 minutes" must specify starting at the first alert and ending at owner/root-cause identification. Otherwise, readers cannot compare across incidents.

## 18. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using fan-in/fan-out as sole quality score | Wrongly refactoring stable shared abstractions | Correlate with change impact and contract stability |
| Comparing changes of unequal complexity | Misleading conclusions on modification time | Classify and normalize change samples |
| Measuring only total lead time | Cannot see where time is lost | Separate active, wait, test, and release times |
| Treating large test suites as bad coupling | Risks deleting necessary tests | Evaluate scope, duration, risk, and failure causes |
| Speeding up tests by dropping assertions | Faster pipelines yet rising defects | Track escaped defects and contract coverage |
| Measuring only average MTTR | Masks rare, severe incidents | Track percentiles, severity, and time to isolate |
| Counting direct dependencies while ignoring shared data | Misses hidden coupling | Inspect ownership, write paths, and runtime traces |
| Concluding from a single deployment | Insufficient evidence | Observe multiple equivalent changes |
| Setting identical thresholds for every module | Unfairly penalizes modules with distinct roles | Baseline by role and trend |
| Optimizing metrics without guardrails | Shifts cost to defects or operations | Use guardrail metrics and periodic reviews |

## 19. Review Checklist

When correlating coupling metrics with changeability, ask:

- [ ] Are module, capability, owner, and consumers clearly identified?
- [ ] Are fan-in/fan-out/Ca/Ce read in light of the module's role?
- [ ] Are there dependency cycles, shared mutable state, or shared write paths?
- [ ] Have touched modules, files, consumers, and owners been measured per change?
- [ ] Is change lead time consistently defined with wait time separated?
- [ ] Are test scope and test duration measured separately?
- [ ] Are flaky rates, contract failures, and escaped defects tracked?
- [ ] Is justified broad testing separated from broad testing caused by implementation leakage?
- [ ] Do time to detect, time to isolate, and MTTR have clear start/end definitions?
- [ ] Do traces and logs carry sufficient correlation to locate failing dependencies?
- [ ] Does the pre-refactor baseline have enough samples normalized by complexity?
- [ ] Are there explicit hypotheses and guardrail metrics for architectural changes?
- [ ] Were post-refactor metrics re-measured using identical definitions?
- [ ] Are conclusions grounded in multiple lines of evidence rather than a single number?

## Conclusion

Structural metrics show where dependencies reside; modification time, testing scope, and diagnosis time show what costs those dependencies impose. Combine fan-in/fan-out, Ca/Ce, cycles, and shared data with change amplification, lead time, test scope, flaky rates, time to isolate, and MTTR. Use consistent measurement definitions, compare equivalent changes, and keep guardrails like defect rate, latency, and data consistency. If import counts drop without improving modification, testing, and diagnosis times, revisit your refactoring hypothesis. The purpose of measurement is not optimizing a number, but locating boundaries obstructing change, verifying improvements with empirical data, and sustaining independent changeability over time.
