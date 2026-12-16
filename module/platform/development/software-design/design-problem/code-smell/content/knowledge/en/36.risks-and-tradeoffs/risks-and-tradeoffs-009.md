# Comparing Local Benefits Against Caller and Module-Wide Costs

> **Chapter:** Risks and Trade-offs  
> **Focus:** A change can make the current class or function shorter, faster, or easier to test while simultaneously shifting complexity to callers, increasing inter-module coupling, altering error semantics, or complicating migrations. This lesson guides evaluating refactors across multiple levels—implementation, API contract, consumer, module, and system; identifying shifted externalities; weighing local gains against total lifecycle costs; and selecting balanced options rather than optimizing a single isolated metric.

## Learning Objectives

After this lesson, you can:

1. Distinguish **local improvements** from genuine improvements for callers and entire modules.
2. Identify externalities created by a change: coupling, complexity, latency, error handling, data ownership, migration, and operational burden.
3. Evaluate APIs by caller count/difficulty, semantics, compatibility, and evolvability.
4. Use dependency graphs, call sites, contract tests, change history, and runtime evidence to verify trade-offs.
5. Compare options using lifecycle cost, blast radius, reversibility, and ownership.
6. Detect local optimizations such as overly generic helpers, overly flexible APIs, latency-masking caches, or abstractions pushing decisions onto consumers.
7. Document refactoring decisions alongside benefits, costs, impacted parties, and revisit triggers.

## 1. Why Local Benefits Can Create System-Wide Costs

When refactoring, developers often focus on the code currently open: fewer lines in a method, fewer fields in a class, faster tests, or lower complexity. Those gains can be real, yet they do not tell the whole story.

For instance, an internal method is shortened by exposing ten optional parameters to callers. The implementation looks cleaner, yet every consumer must understand parameter combinations, pick defaults, and handle invalid states.

Another example: a report module is sped up with a local cache. Single-request latency drops, yet the system now must handle invalidation, stale data, memory caps, cache stampedes, and cross-instance consistency.

**Local optimization** improves one component on one criterion. **System-level improvement** lowers total cost and risk across affected parties and components over the full lifecycle.

Not every externality is bad. An adapter may add lines inside the current module while lowering coupling across dozens of consumers. Assess where costs land and who receives the benefit.

## 2. Four Perspectives When Evaluating a Change

| Perspective | Core Question | Evidence |
| --- | --- | --- |
| **Implementation** | Is internal code simpler and more accurate? | Complexity, tests, duplication, invariants. |
| **Caller/API** | What extra work or knowledge must consumers take on? | Call sites, signatures, error handling, contract tests. |
| **Module** | Do ownership, cohesion, and dependencies improve? | Import graph, change coupling, responsibility, public surface. |
| **System/operations** | Do runtime, deployment, and operations incur added costs? | Latency, throughput, failure rates, resource usage, rollout, alerts. |

A refactor can improve one perspective while worsening another. Reviews should state trade-offs explicitly rather than concluding from one metric.

## 3. Identify Who Bears the Cost

Before choosing an option, list everyone affected: direct callers; indirect consumers via APIs/events/jobs/shared libraries; modules owning data or business policies; operations and support teams; developers who test/debug/migrate; and end users experiencing latency, errors, or stale data.

### 3.1. Callers Are Not Only Call Sites in the Same Repository

Callers may be frontend/mobile clients, other services, scheduled jobs, message consumers, third-party plugins/SDKs, operational scripts, or data pipelines. Searching references inside one folder can miss external contracts. Verify API/event schemas, deployment topology, and integration docs before altering public behavior.

### 3.2. Impact Matrix

| Stakeholder | Before Change | After Change | Cost/Benefit |
| --- | --- | --- | --- |
| Implementation owner | Complex logic in one method. | Logic split into policy and adapter. | Easier to test; extra wiring. |
| API caller | Calls a simple operation. | Must pass multiple options. | Caller becomes more complex. |
| Module consumer | Depends on concrete repository. | Depends on stable contract. | Lower coupling. |
| Operations | One request/one read. | Cache and invalidation. | Lower latency; higher operational complexity. |
| Migration team | No compatibility layer. | Adapter supports both contracts. | Safer gradual transition; adapter has a lifespan. |

## 4. Running Example: Optimizing a Progress Calculation API

Suppose ProgressReportModule exposes:

~~~typescript
interface ProgressReportService {
  build(courseId: string): Promise<CourseProgressReport>;
}
~~~

Internally, the service reads rows, computes completion rates, rounds, and formats reports. Extracting a calculator can clarify the implementation:

~~~typescript
class CompletionRateCalculator {
  calculate(rows: readonly LearnerProgressRow[]): number {
    const required = rows.reduce(
      (sum, row) => sum + row.requiredLessons,
      0
    );
    if (required === 0) return 0;

    const completed = rows.reduce(
      (sum, row) => sum + Math.min(row.completedLessons, row.requiredLessons),
      0
    );
    return Math.round((completed / required) * 100);
  }
}
~~~

This is a genuine local improvement if the calculator owns a clear responsibility and tests independently. Still, check whether the API and consumers must change.

### 4.1. Simplifying Implementation While Complicating Callers

~~~typescript
interface ProgressReportService {
  build(
    courseId: string,
    includeInactive?: boolean,
    useCache?: boolean,
    roundingMode?: "floor" | "round" | "ceil",
    includeDetails?: boolean,
    fallbackToSnapshot?: boolean
  ): Promise<CourseProgressReport>;
}
~~~

The method body may shrink thanks to helpers, yet callers must understand six options and valid combinations. If options alter semantics, different callers may pick conflicting settings.

### 4.2. Keeping the API Simple and Returning Policies to Owners

If rounding mode is a report policy, the service can pull it from owner-controlled config/strategy. If callers genuinely need to pick report variants, use a use-case-named request object with explicit validation:

~~~typescript
type ProgressReportRequest = Readonly<{
  courseId: string;
  view: "active-learners" | "all-learners";
}>;

interface ProgressReportService {
  build(request: ProgressReportRequest): Promise<CourseProgressReport>;
}
~~~

Not every option is wrong. Place decisions where business ownership and reasons live; avoid leaking implementation flags like useCache to callers.

## 5. API Surface and Consumer Cost

An API is a promise to callers. Adding parameters, return types, or error variants changes consumers' work.

### 5.1. Optional Parameters Create State Combinations

With n boolean options, combinations grow up to 2^n. Not all combinations are valid or tested. Six booleans yield 64 states.

An option-heavy API requires compatibility rules, invalid-combination validation, default documentation, tests for meaningful combinations, and plans for future options. If options express distinct use cases, split operations or intent-based request types.

### 5.2. Defaults Are API Decisions

Adding includeArchived = false looks convenient, yet a default can alter results expected by existing callers if prior behavior differed. Defaults must be compatible, documented, and tested.

### 5.3. Error Contracts Are Also API Surface

Changing CourseNotFound to ReportUnavailable can cause frontends to retry wrongly or show wrong messages. Turning transient errors into permanent ones affects queues. Keep statuses/codes/causes/retryability aligned with contracts, or deliberately version changes.

### 5.4. Compatibility and Expand/Contract

1. Introduce the new contract alongside the old one.
2. Add adapters translating requests/responses if needed.
3. Migrate consumers by group.
4. Measure old-contract usage and errors.
5. Announce deprecation and deadlines.
6. Remove the old contract once consumers are gone and evidence confirms.

Never leave compatibility layers around indefinitely; assign owners and removal conditions.

## 6. Cost Shifting

A change can make module A's job easier by forcing module B or callers to do extra work.

### 6.1. Returning Raw Data for Callers to Filter

A report module drops filtering logic and returns all rows. The module shrinks, yet every caller must filter, understand schemas, and handle inactive learners. One consumer forgetting the filter leaks data or computes wrong totals.

If filtering is a shared business policy, the policy-owning module should enforce it. If consumers genuinely have different needs, the contract must explicitly express capabilities and access rules.

### 6.2. Pushing Retries to Callers

A service drops retries to simplify itself. Every caller implements its own retry logic with inconsistent counts, timeouts, and backoff. The system risks retry storms and duplicate side effects.

If retries belong to adapter/use-case semantics, keep one consistent owner. If callers genuinely set deadlines, let the contract accept a deadline/budget instead of forcing every caller to implement retry algorithms.

### 6.3. Merging Exceptions to Reduce Classes

Collapsing multiple error types into OperationFailed trims class counts, yet callers lose the ability to distinguish not-found, forbidden, conflict, and transient failures. Implementation looks tidier while system-wide control flow grows less accurate.

## 7. Dependencies and Change Coupling

Splitting classes does not guarantee lower coupling. A new abstraction can pull many modules into depending on an overly broad shared package.

### 7.1. Count Consumers and Dependency Direction

Check which modules import which, whether new dependency cycles appear, whether infrastructure types leak publicly, whether consumers must recompile/edit on implementation changes, and whether interfaces contain unused methods.

### 7.2. Fan-In and Fan-Out

- **Fan-in:** number of consumers depending on a module/API.
- **Fan-out:** number of dependencies a module calls.

High fan-in is not inherently bad; a stable domain policy can serve many consumers. However, high fan-in APIs demand careful contract and compatibility discipline. High fan-out increases failure modes and testing costs.

### 7.3. Shared Utilities Can Become Coupling Hubs

Extracting logic into SharedUtils removes local duplication while creating an unowned shared module. Consumers couple to helper details, and minor changes ripple widely. Create shared abstractions only when semantics and reasons to change genuinely align; assign clear owners, contracts, and scope.

## 8. Runtime Trade-offs: Latency, Throughput, and Resources

| Change | Local Benefit | System-Wide Cost/Risk |
| --- | --- | --- |
| Add in-module cache | Faster requests. | Staleness, invalidation, memory, stampedes. |
| Parallelize calls | Shorter single-request latency. | Higher concurrency, downstream load, rate limits. |
| Batch requests | Fewer round trips. | Larger payloads, tail latency, coarse retry granularity. |
| Lazy loading | Avoids loading unused data. | N+1 queries and unpredictable latency. |
| Retry at multiple layers | Single faults appear self-healing. | Amplified traffic and prolonged requests. |
| Raise timeouts | Fewer caller timeout errors. | Holds connections/threads/resources longer. |

### 8.1. Measure the Right Latency Metrics

Do not measure only average latency. Check p95/p99, queue waits, downstream durations, retry counts, and resource saturation. A change can lower median latency while hurting tail latency.

### 8.2. Caches Are Consistency Contracts

Before adding a cache, define TTL/invalidation ownership, read-your-writes needs, stale-data tolerance, cache-key/tenant isolation, cache-unavailable behavior, memory caps, and eviction. If proper indexing solves the query, caching may be unnecessary overhead.

### 8.3. Parallelism Is Not Free

Calling multiple providers concurrently lowers latency when independent, yet spikes peak concurrency and load. Enforce bounded concurrency, cancellation, timeouts, and rate limits. Never parallelize across ordered steps or shared invariants.

## 9. Data Ownership and Consistency

A refactor can shrink a module by relocating data or updates elsewhere. That alters consistency models and failure modes.

### 9.1. Single Source of Truth

If the same business fact lives in two modules, clarify which module owns it, who writes it, and how synchronization works. Duplicate storage is not inherently wrong for read models/materialized views with clear contracts; however, two places must never independently decide canonical values.

### 9.2. Transaction Boundaries

Splitting one operation across two services removes atomic transactions. If the first step commits and the second fails, sagas/compensation/outbox or explicit pending states are required.

### 9.3. Eventual Consistency Must Be Understood by Callers

If an API previously returned freshly written data and refactoring switches to an asynchronously updated event-driven projection, callers must understand freshness guarantees. This is no longer an implementation detail when user-visible behavior changes.

## 10. Error Handling and Observability Are Caller Costs

When moving logic into adapters or other modules, ensure error details survive: stable error codes, cause chains, retryability/Retry-After hints, correlation/operation IDs, partial outcomes, and safe public messages.

If a new module logs errors without propagating them, callers may assume success. If every layer logs the same failure, operations get duplicate alerts. Choose boundaries with sufficient context to log while keeping caller semantics intact.

## 11. Testability: Easier for Whom?

Splitting classes can make unit tests easier while making integration tests harder if deep seams and mocks proliferate. Evaluate:

- Can callers test against contracts without knowing implementation?
- Must tests mock too many interfaces just to exercise one use case?
- Do tests still verify critical end-to-end behavior?
- Could fake implementations diverge from real adapter semantics?
- Does test setup turn into a complex wiring graph?

Aim to test at meaningful boundaries rather than maximizing unit-test or interface counts.

## 12. Trade-off Matrix for Refactoring Reviews

| Dimension | Local Improvement | Costs to Check |
| --- | --- | --- |
| Readability | Shorter methods. | Must callers learn more abstractions? |
| Reuse | One shared helper. | Are semantics truly shared; coupling hub risk? |
| API flexibility | More options. | Valid state combinations, docs, testing burden? |
| Performance | Cache/parallel/batch. | Freshness, load, memory, tail latency? |
| Error handling | Single exception type. | Did callers lose classification ability? |
| Persistence | Split repositories/services. | Did transaction/consistency semantics change? |
| Testability | More interfaces/mocks. | Is real integration behavior still verified? |
| Deployment | Split modules/services. | Versioning, network failures, observability, ownership? |
| Migration | Compatibility adapter. | How long does the adapter live; who deletes it? |

A strong review states the main benefit, where costs move, and who owns those costs.

## 13. Option Evaluation Process

1. **Describe the problem:** which smell, where, and what evidence shows current cost?
2. **Define goals:** what must improve and which behaviors must stay unchanged?
3. **List callers/owners:** direct, indirect, external, and operational.
4. **Propose multiple options:** small refactor, contract change, adapter, keep as-is, mitigation.
5. **Map impacts:** dependencies, data flows, error flows, runtime, and migration.
6. **Estimate lifecycle costs:** implementation, tests, rollout, support, and removal.
7. **Verify risks:** characterization/contract tests, spikes, benchmarks, or production evidence.
8. **Choose an option:** document accepted trade-offs and accountable owners.
9. **Set revisit triggers:** metrics, incidents, consumer growth, contract changes, or deadlines.
10. **Review post-rollout:** verify real outcomes against initial assumptions.

## 14. Review Example: Caching to Speed Up a Report Module

### Option A — In-Module Cache

The module caches reports for 5 minutes. Callers keep the existing API.

**Benefits:** simple for callers; cuts database reads.

**Costs:** module manages invalidation, tenant-aware keys, memory, stale data, stampedes, and fallbacks.

### Option B — Each Caller Caches Independently

The module stays unchanged; frontend, jobs, and API gateway cache separately.

**Benefits:** each caller picks TTLs matching its needs.

**Costs:** fragmented freshness; inconsistent invalidation; one caller shows stale reports longer than another.

### Option C — Read Model with Freshness Contract

A dedicated projection updates asynchronously; API returns generatedAt/freshness metadata.

**Benefits:** cheap queries, transparent freshness semantics, clear ownership.

**Costs:** eventual consistency, projection lag, rebuild/reconciliation, pipeline operations.

No option is universally right. Decide by freshness requirements, load, consumer count, operational capacity, and lifecycle cost.

## 15. Local-Optimization Anti-Patterns

### 15.1. Extracting Everything into SharedUtils

Local LOC drops while semantics collect inside an unowned package. Consumers depend on shared helpers and changes ripple widely.

### 15.2. APIs with Too Many Booleans/Options

Implementations look flexible while callers wrestle with combinations and defaults. Split use cases or return policies to rightful owners.

### 15.3. Forcing Callers to Reimplement Business Rules

Modules return raw data for simplicity; each consumer filters/computes differently. Policies fragment and drift apart.

### 15.4. Retrying at Every Layer

Each module adds retries for local resilience; system-wide traffic multiplies. Designate retry ownership and budgets.

### 15.5. Caches Without Freshness Contracts

Requests speed up while callers do not know how stale data can be. Define consistency and metadata.

### 15.6. Purely Forwarding Interfaces

Adds abstractions without hiding dependencies, defining contracts, or helping consumers. This is indirection, not a useful boundary.

### 15.7. Collapsing Errors into Generic Success/Failure

Shorter code prevents callers from telling expected rejections, transient failures, and partial successes apart. Preserve error semantics.

## 16. Contrast Scenarios

### A — Shorter Method, Longer Callers

A function accepts six flags; every caller assembles flag combinations. Local gains shifted complexity to consumers. Consider intent-based request types or separate operations.

### B — Duplicate Logic Consolidated Under Rightful Owner

Three consumers evaluate eligibility. A policy module exposes a clear contract and shared tests. Callers shed logic while the owning module intentionally assumes responsibility.

### C — Shared Helper Becomes a Hub

A helper serves 20 modules without a domain owner. Minor edits trigger broad regressions. Review cohesion and split by capability/ownership.

### D — Cache Cuts Latency, Raises Stale Reads

Median latency drops, yet stale reports appear after enrollment updates. Freshness is a contract; add invalidation/versioning or explicit stale windows.

### E — Parallelism Overloads Downstream

One request fires 10 concurrent API calls. Single-request latency falls while rate-limit errors climb. Bound concurrency and assess total system load.

### F — Repository Split Breaks Transactions

Two previously co-transactional steps now live in separate services. Address consistency/compensation; do not treat as a pure structural refactor.

### G — Generic Exception Causes Wrong Retries

Not-found and timeout both become OperationFailed. Queues retry not-found endlessly. Restore error taxonomy and retryability.

### H — New API Breaks Old Consumers

A required parameter is added to a shared SDK. Consumers deploying asynchronously fail. Use compatible defaults or versioned contracts/expand-contract.

### I — Adapter Aids Migration

An adapter adds code inside a module while stabilizing public contracts during a database migration. This can be a system-level improvement even though local LOC rises.

### J — Splitting a Microservice Just to Shrink a Class

Classes shrink while adding network hops, deployments, tracing, retries, and distributed failures. Split only when boundaries/ownership and operational readiness justify it.

### K — Lazy Loading Creates N+1

A module loads data only when accessed by callers; queries scale with rows. Measure query counts and tail latency; consider explicit batch APIs.

### L — Dropping Validation to Simplify a Module

Callers are told to validate inputs. One consumer forgets, sending bad data into core logic. Validation invariants must be guarded at an owned boundary.

### M — Over-Granular Interfaces

Consumers must mock 12 interfaces to test one use case. Check capability cohesion; group operations sharing semantics and owners when sensible.

### N — Raising Timeouts Masks Downstream Errors

Higher timeouts cut caller errors while tying up connections and backing up queues. Watch saturation and p95/p99.

### O — Async Projection Replaces Read-Your-Writes

API serves delayed projections right after command success. If callers expect immediate reads of new data, provide freshness/consistency contracts or read-your-writes paths.

### P — Clean Local Metrics, Worse Change Coupling

Complexity falls, yet every policy tweak edits an adapter, facade, and three consumers. Evaluate actual change impact, not just complexity scores.

### Q — Compatibility Adapter Lives Forever

An adapter enables gradual migration yet lacks usage metrics or a removal date. Assign an owner, deprecation signals, and removal criteria.

### R — Balanced Local Improvement

A pure calculator is extracted, API stays intact, callers add zero steps, tests get easier, and dependencies drop. This improves both local code and the module.

## 17. Self-Check Exercises

### Exercise 1 — Short Method, Complex API

A method is shortened by adding six boolean options. **Hint:** Count combinations, inspect intent and caller burden; local LOC is insufficient.

### Exercise 2 — Multiple Callers Caching Separately

Frontend and jobs use different TTLs, displaying inconsistent data. **Hint:** Establish freshness policy and ownership; avoid scattering invalidation for shared policies.

### Exercise 3 — SharedUtils

A shared helper has 20 dependent modules. **Hint:** Check semantics/ownership and change coupling; split by capability.

### Exercise 4 — Generic Error

Not-found and timeout both return OperationFailed. **Hint:** Callers lose accurate retry control; preserve error codes/causes/retryability.

### Exercise 5 — Split Transaction

Refactoring moves two repositories into two services. **Hint:** Evaluate atomicity, compensation, outbox, and partial states.

### Exercise 6 — Performance Benchmark

Local benchmark runs 30% faster while production p99 rises. **Hint:** Measure downstream load, contention, concurrency, and tail latency; local benchmarks omit system interactions.

### Exercise 7 — Public API Option

An SDK adds a required parameter. **Hint:** Identify external callers, compatibility/versioning, and rollout.

### Exercise 8 — Raw Data

A module drops filtering so callers filter themselves. **Hint:** Identify business policy ownership and risks of consumers omitting filters.

### Exercise 9 — Parallel Calls

Requests speed up while downstream throttling increases. **Hint:** Bounded concurrency, budgets, and load tests.

### Exercise 10 — Lazy Loading

Code runs fewer initial queries yet triggers N+1. **Hint:** Measure query counts, batch semantics, and tail latency.

### Exercise 11 — Interface Proliferation

Tests must mock 12 interfaces. **Hint:** Evaluate capability cohesion; test contracts rather than mocking implementation graphs.

### Exercise 12 — Compatibility Adapter

An adapter increases LOC yet enables zero-downtime consumer migration. **Hint:** Can be a system-level win; record owner and removal trigger.

### Exercise 13 — Increased Timeouts

Fewer requests time out yet the connection pool exhausts. **Hint:** Evaluate resource occupancy, queue waits, and downstream saturation.

### Exercise 14 — Eventual Consistency

Commands succeed yet read models lag by seconds. **Hint:** Callers need freshness contracts; add versions/timestamps or read-your-writes strategies.

### Exercise 15 — Duplicate Policy

Three consumers share a rule, yet one requires a valid variant. **Hint:** Separate shared invariants from specialized policies; avoid forcing overly broad abstractions.

### Exercise 16 — Microservice Split

Classes shrink while adding deploys/observability/networking. **Hint:** Calculate total lifecycle cost and operational ownership before splitting.

### Exercise 17 — Pretty Metrics, Heavier Callers

Complexity drops while every consumer must pass 8 arguments. **Hint:** Assess API surface and policy ownership; do not conclude from local metrics alone.

### Exercise 18 — Comprehensive Local Win

A pure calculator is extracted, the API remains unchanged, dependencies shrink, and testing simplifies. **Hint:** Multi-level improvement; record baseline/after evidence to confirm.

## 18. Trade-off Review Template

~~~text
Change / refactor:
Local benefit:
Affected callers / consumers:
Module owners:
API or behavior changes:
Dependency impact:
Runtime / data / operational impact:
Cost shifted to:
Lifecycle cost:
Alternatives considered:
Evidence / tests / measurements:
Accepted trade-offs:
Mitigations:
Owner:
Revisit trigger:
~~~

### 18.1. Pre-Approval Checklist

- [ ] Is the local benefit described concretely?
- [ ] Are direct, indirect, and external callers listed?
- [ ] Do API/error/data semantics change?
- [ ] Is complexity shifted to callers/other modules?
- [ ] Have dependency direction, fan-in/fan-out, and change coupling been examined?
- [ ] Are latency, throughput, resources, consistency, and failure modes checked where relevant?
- [ ] Do migration/compatibility/rollback have an owner?
- [ ] Do tests verify contracts at the right boundaries?
- [ ] Is total lifecycle cost reasonable relative to benefits?
- [ ] Are trade-offs, mitigations, and triggers explicitly documented?

## 19. Takeaways

- **Do not optimize only the file you are editing.** Trace callers, module consumers, and operations.
- **Local gains can shift costs outward:** options, retries, filtering, error handling, cache invalidation, and migration.
- **APIs are consumer contracts.** Parameters, defaults, error types, freshness, and compatibility all impact callers.
- **Dependencies and ownership matter more than file counts.** Ownerless shared helpers become coupling hubs.
- **Runtime changes create externalities:** caches, parallelism, timeouts, batching, and lazy loading affect load, freshness, and tail latency.
- **Splitting modules can alter consistency and transaction semantics.** Document partial failures and recovery.
- **Measure at the system level:** call sites, change impact, contract tests, p95/p99, resource usage, and operational burden.
- **Choose options by lifecycle cost.** An adapter adding local lines can still reduce total cost.
- **Document trade-offs and triggers.** Reviewers need to know who absorbs costs and when decisions will be revisited.

Before approving a refactor, ask: **"Who benefits and who takes on extra work?", "Did complexity disappear or merely shift to callers/other modules?", "Did contracts, consistency, or operations change?"**. A good change clarifies decision ownership and lowers total cost of change rather than just making one corner of code look simpler.
