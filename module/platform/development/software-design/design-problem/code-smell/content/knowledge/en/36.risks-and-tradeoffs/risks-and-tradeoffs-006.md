# Measuring Performance When Structural Changes May Affect Critical Paths

## Lesson Objectives

Refactoring reorganizes code so that it is easier to read, test, and change. However, a structural change can also affect critical paths: adding an abstraction call, increasing query counts, allocating more objects, losing cache locality, altering processing order, or introducing a sequential step into a flow that could run concurrently.

Two implementations producing identical output can still have different execution costs. Passing functional tests does not prove that latency, throughput, memory, or load capacity remained unchanged. When a change can impact performance, the team must measure before and after using the same workload, environment, and methodology.

The lesson **"Measuring Performance When Structural Changes May Affect Critical Paths"** explains how to identify critical paths, choose appropriate metrics, build reproducible benchmarks, profile root causes, and weigh trade-offs between structure and performance. The goal is evidence-based decision-making rather than optimizing by intuition or a lucky single run.

This content belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover responsibility and maintainability risks. Performance measurement adds evidence when selecting refactoring techniques: responsibilities can be separated while keeping critical paths within acceptable bounds, or designs adjusted when runtime costs rise significantly.

After this lesson, you can:

- Identify critical paths and representative workloads before making structural changes.
- Distinguish latency, throughput, error rate, resource usage, and per-request cost.
- Select p50, p95, p99, throughput, and CPU, memory, allocation, or query metrics aligned with goals.
- Establish baselines and compare before/after under equivalent conditions.
- Distinguish microbenchmarks from use-case or system-level performance measurement.
- Use profilers, traces, and flame graphs to locate where time is spent.
- Recognize how warm-up, JIT, caches, GC, concurrency, and test data can skew results.
- Evaluate trade-offs across abstraction, coupling, maintainability, and runtime cost.
- Set acceptance thresholds, stop conditions, and rollback plans.
- Write performance reports documenting methodology, results, variance, and limitations.

## 1. Why Does Refactoring Require Performance Measurement?

Refactoring is expected to preserve observable behavior. Still, identical business results can be produced via execution paths with very different costs.

For example, a method previously accessed in-memory data directly. After splitting into multiple services, each step queries a repository or makes a network call. Output remains correct, yet a single request jumps from one query to many.

Structural changes that can affect runtime include:

- Extract Method introduces a call boundary; usually tiny, yet noticeable in hot tight loops or when the runtime cannot inline.
- Extract Class can increase object allocations or indirection.
- Dependency Injection can add lookups or proxies if wiring sits on the hot path.
- Move Method can change data passed around, read counts, or cache locality.
- Splitting modules can turn internal calls into RPCs or messages.
- Replacing Duplicate Code with an abstraction can add dispatch, allocation, or lookups.
- Splitting a Long Method into a pipeline can create intermediate collections or extra passes.
- Replacing local cache with a shared service can raise contention.
- Replacing sequential steps with async/events can boost throughput while increasing single-transaction latency or consistency lag.

Not every cost matters. A few nanoseconds on a cold path are rarely worth warping design. One extra database query on a high-traffic endpoint can matter greatly.

**Measure performance to understand the impact of changes on workloads that actually matter, not to prove that every abstraction is free.**

## 2. Identify the Critical Path Before Measuring

A critical path is an execution path with significant impact on system performance goals. It may be:

- An HTTP request from receipt to response.
- An enrollment confirmation flow calling a payment gateway.
- A job processing thousands of records.
- A consumer processing messages from a queue.
- A reporting page aggregating multiple datasets.
- A computation loop called millions of times.
- A startup path affecting readiness to serve traffic.

Start with product/operational questions:

1. What are users or downstream systems waiting on?
2. Which processing segment consumes the bulk of the time?
3. Which path has high frequency or heavy load?
4. Which metrics carry SLOs/SLAs or operational thresholds?
5. Does the planned refactor touch that path?
6. If it slows down, what is the impact on users, cost, or backlog?

### Path Example

~~~mermaid
flowchart LR
    A["HTTP Request"] --> B["Controller"]
    B --> C["Enrollment Use Case"]
    C --> D["Load Enrollment"]
    C --> E["Eligibility Policy"]
    C --> F["Payment Gateway"]
    C --> G["Save State"]
    G --> H["Publish Event"]
    H --> I["HTTP Response"]
~~~

If a refactor only extracts Eligibility Policy and that policy runs on every request, measure use-case latency and the policy's CPU time. If a refactor alters event publishing or transactions, measure both request latency and queue lag/processing delay.

### Do Not Measure Only the Edited Method

One method can become faster while the whole request slows down because callers allocate extra objects, run more queries, or serialize more data. Conversely, an individual method slightly slower might reduce total operations or contention overall.

Measure at least one level matching your objective:

- Method/function.
- Use case or endpoint.
- Worker/job.
- System or service boundary.

## 3. Choose a Representative Workload

Benchmarks are only meaningful if the workload resembles the conditions the system must serve.

Document:

- Data sizes and distributions.
- Request mix by type.
- Cache hit/miss ratios.
- Concurrency levels.
- Error/retry frequencies.
- Payload sizes.
- Consumer or worker counts.
- Warm/cold starts.
- Batch lengths.
- Rare but expensive edge cases.

Example for an enrollment endpoint:

| Workload | Data | Illustrative Share | Why Measure |
| --- | --- | ---: | --- |
| Successful lookup | Enrollment exists, cache hit | 60% | Common path |
| Cache miss lookup | Must read database | 20% | Measures origin data cost |
| Ineligible | Policy returns rejection | 10% | Covers business branch |
| Large tenant | Many related records | 8% | Detects scaling cost |
| Slow dependency | High gateway/repository latency | 2% | Tests tail latency and timeouts |

Percentages are illustrative. Derive distributions from valid telemetry or product requirements rather than treating examples as real traffic.

### Average Workloads Can Hide Worst Cases

A benchmark using 10 records may miss an \(O(n^2)\) algorithm when data scales to 100,000 records. A benchmark hitting only warm cache misses slow cache-miss queries.

Test multiple data sizes when complexity grows with input. Clarify which workload represents common traffic and which represents limits or reasonable worst cases.

## 4. Choose Metrics to Match the Question

No single metric captures all aspects of performance.

| Metric | Meaning | Useful When |
| --- | --- | --- |
| Latency | Time to complete a single operation | Measuring one request/job experience |
| Throughput | Operations completed per unit time | Assessing processing capacity |
| Error rate | Percentage of failed or timed-out operations | Checking whether performance issues trigger errors |
| CPU usage/time | Processing resources or CPU time consumed | Finding compute costs |
| Memory/heap | Memory utilized | Detecting allocation or retention |
| Allocation rate | Rate of object/byte creation | Assessing allocation pressure and GC |
| GC pause/time | Garbage collection cost | Managed-memory runtimes |
| I/O wait | Time waiting on I/O | Database, files, network |
| Query count | Queries per use case | Catching N+1 or redundant queries |
| Queue lag | Delay between message creation and processing | Async/event processing |
| Lock/contention | Time spent waiting on locks/shared resources | Concurrency and shared caches |

Pick 2–5 primary metrics tied directly to the risk. Other metrics serve to diagnose root causes.

### Latency Is Not Throughput

- Latency answers: how long does one request take?
- Throughput answers: how many requests does the system complete in a given time window?

A system can raise throughput by running more requests concurrently while worsening tail latency via contention. Measure both whenever changes touch concurrency.

## 5. Use Percentiles Instead of Only Averages

Latency typically follows a skewed distribution. A handful of very slow requests can be hidden by many fast ones.

- **p50:** half of requests finish at or below this duration.
- **p95:** 95% of requests finish within this duration; the remaining 5% are slower.
- **p99:** 99% of requests finish within this duration; the remaining 1% are slower.

Example:

| Version | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Before refactor | 42 ms | 110 ms | 240 ms |
| After refactor | 40 ms | 165 ms | 410 ms |

p50 improved while p95/p99 degraded substantially. This may indicate most requests stayed unchanged while a subset hit contention, cache misses, or slow paths.

These figures are illustrative. In real reports, record request count, collection duration, percentile calculation method, and environment stability.

### Percentiles Are Not Arithmetic Means of Batches

When combining percentiles across groups, do not simply average each group's p95 to derive overall p95. Compute percentiles over raw samples or use properly mergeable histograms.

## 6. Establish a Baseline Before Changing Code

A baseline is the measurement of the current implementation under defined conditions. It enables post-refactor comparison.

A minimal baseline records:

- Commit SHA and branch.
- Runtime/compiler/dependency versions.
- Build configuration and feature flags.
- Hardware/container resource limits.
- Dataset and seed.
- Workload and concurrency.
- Warm-up and measurement duration.
- Benchmark/test command.
- Iteration count and individual run results.
- p50/p95/p99 or relevant metrics.
- CPU/memory/query count where relevant.
- Known issues or environmental variance.

Sample template:

~~~text
Baseline:
  Commit: abc1234
  Runtime: Node.js version pinned in CI
  Build: production mode
  Dataset: enrollment-seed-v3
  Workload: 70% lookup, 20% cache miss, 10% policy reject
  Concurrency: 40 clients
  Warm-up: 2 minutes
  Measurement: 8 minutes
  Runs: 5

Metrics:
  p50 latency:
  p95 latency:
  p99 latency:
  throughput:
  error rate:
  CPU:
  memory:
  query/request:

Environment:
  runner/container:
  database:
  cache:
  network:
  notes:
~~~

Never record credentials, tokens, or real personal data in benchmark artifacts. Use synthetic or properly sanitized datasets per data policy.

## 7. Design Fair Before/After Comparisons

Meaningful comparisons hold conditions constant:

- Same hardware or runner type.
- Same CPU/memory limits.
- Same runtime and compiler flags.
- Same database schema, indexes, and dataset.
- Same cache state, or measure warm/cold separately.
- Same request mix and concurrency.
- Same warm-up iterations.
- Same measurement duration.
- Same percentile calculation method.
- Same load on external dependencies.

If you upgrade the runtime version alongside refactoring, you cannot attribute differences solely to the refactor. Isolate variables or explicitly document multi-variable comparisons.

### Run Interleaved Pairs When Possible

One way to reduce environmental drift:

1. Run baseline A.
2. Run candidate B.
3. Re-run A if the environment may drift.
4. Repeat the A/B sequence multiple times.
5. Compare distributions and variance, not just single numbers.

If the environment is shared with background traffic, run benchmarks during quiet windows or in isolated environments. Note uncontrolled factors.

## 8. Warm-Up, JIT, Caches, and Garbage Collection

First-run measurements often differ from subsequent runs.

### Warm-Up

JIT-compiled runtimes optimize code after repeated executions. Class loading, connection pools, and lazy initialization can also slow initial calls.

Separate:

- Startup/cold-start latency.
- Warm-up period.
- Steady-state measurement.

If the goal is startup speed, do not discard cold start. If the goal is steady-state requests, warm up long enough for the system to stabilize.

### Cache

Measure warm and cold caches separately if caching matters significantly. Never compare a warm version A against a freshly restarted version B.

### Garbage Collection

High allocation rates can trigger more frequent GC or longer pauses. Track allocation rate, heap, and GC time when suspecting a refactor creates extra intermediate objects.

### Connection Pools

Connection counts, pool warm-up, and database limits can alter outcomes. Ensure both versions use identical pool configuration and state.

## 9. Microbenchmarks vs. Use-Case Benchmarks

### Microbenchmarks

Measure a small function or operation:

- Parsers.
- Mapping.
- Computations.
- Collection traversals.
- Single-object serialization.

Microbenchmarks help compare two algorithms under narrow conditions. Yet they can be skewed by JIT, dead-code elimination, constant folding, allocation patterns, and harness overhead.

Do not conclude an endpoint is faster solely because a helper microbenchmark improved by 20%.

### Use-Case Benchmarks

Measure an end-to-end flow from entry point to outcome:

- HTTP endpoint.
- Enrollment confirmation use case.
- Batch job.
- Message consumer.
- Reporting query.

This reflects interactions across code, database, cache, network, and serialization. In exchange, isolating root causes is harder; traces/profiles are needed to analyze.

### When to Use Both?

When suspecting a compute function is a hotspot:

1. Use-case benchmark confirms user-facing impact.
2. Profile pinpoints where time is spent.
3. Microbenchmark compares implementations if time is inside the helper.
4. Re-measure the use case after choosing an option.

## 10. Use Profilers to Find Root Causes

Profilers collect evidence showing where CPU or execution time goes. They answer "why is it slow?" once benchmarks reveal a difference.

Common profiling types:

- **CPU sampling:** samples call stacks to locate CPU-intensive functions.
- **Instrumentation profiling:** times every function; can add substantial overhead.
- **Allocation profiling:** identifies where objects are heavily allocated.
- **Heap profiling:** inspects retained objects and reference paths.
- **I/O tracing:** monitors queries, network, and file operations.
- **Lock profiling:** identifies contention and lock wait times.

Use sampling profilers under realistic workloads to keep overhead low. Instrumentation helps on narrow scopes, keeping in mind measurement overhead alters timings.

### Reading Flame Graphs

Flame graphs visualize sampled stack traces:

- Horizontal axis represents sample proportion, not chronological timeline order.
- Wide blocks show stacks/functions appearing in many samples.
- Stacked blocks depict the call stack.
- A wide function may burn CPU itself or merely be a parent frame calling heavy children.

Never pick a function just because it sits at the top or looks suspiciously named. Read the call stack, sample type, and profile metadata.

~~~mermaid
flowchart TD
    A["Benchmark shows p95 increased"] --> B["Capture profile on equivalent workload"]
    B --> C{"Where is the main cost?"}
    C --> D["CPU / algorithm"]
    C --> E["Allocation / GC"]
    C --> F["Database / network"]
    C --> G["Lock / contention"]
    D --> H["Inspect algorithm and call paths"]
    E --> I["Inspect object lifetimes and allocations"]
    F --> J["Inspect query count, indexes, and round-trips"]
    G --> K["Inspect shared state and critical sections"]
~~~

## 11. Traces and Breaking Down Time by Dependency

A request often traverses multiple dependencies. Distributed traces or timing spans reveal:

- Time in application code.
- Database query durations.
- External API latencies.
- Queue publish/consume.
- Serialization/deserialization.
- Cache lookups.
- Lock waits.

Example 800 ms request:

| Span | Duration |
| --- | ---: |
| Controller/application | 45 ms |
| Enrollment repository | 60 ms |
| Eligibility policy | 8 ms |
| Payment gateway | 620 ms |
| Event publish | 25 ms |
| Other/overhead | 42 ms |

If a refactor touches only Eligibility Policy, optimizing 8 ms cannot explain or solve most of the latency. Improving CPU under high traffic may still be worthwhile, yet you should not expect major p95 request drops.

### Do Not Mechanically Sum Nested Spans

Parent spans usually include child span durations. Adding all durations double-counts time. Inspect timelines and parent-child hierarchies to separate self time from inclusive time.

### Correlation

Attach trace/request IDs to correlate the same flow across services. Avoid putting sensitive data in span attributes. Also record sampling rates and tracing overhead when comparing.

## 12. Measuring Database and I/O

Refactoring can change query patterns even when code looks cleaner.

Warning signs:

- N+1 queries after extracting methods.
- One large query replaced by many small queries.
- Lazy loading triggered inside loops.
- A repository called repeatedly.
- Transactions held open longer.
- Indexes unused due to changed predicates.
- Extra network round-trips.
- Batch sizes shrunk or grown unreasonably.

Measure:

- Query count per use case.
- Total query time and p95 query duration.
- Rows read/returned.
- Query plans.
- Connection pool waits.
- Transaction duration.
- Network round-trips.
- Cache hit ratio.

For example, listing 100 enrollments:

- Before: 1 query for enrollments + 1 query for courses.
- After extracting a mapper: 1 enrollment query + 100 course queries due to lazy loading.

Output is identical, yet query count jumps from 2 to 101. This regression is detectable via integration tests or query-count assertions, then confirmed via traces/database metrics.

## 13. Measuring Allocation, Memory, and GC

Extracting classes or building pipelines can allocate intermediate objects. That is not always bad: small short-lived objects are often cheap; yet in paths running millions of iterations, higher allocation rates can create GC pressure.

Observe:

- Bytes allocated per operation.
- Objects allocated per operation.
- Heap size and retained heap.
- GC frequency and pause duration.
- Peak memory under concurrency.
- Object lifetimes and reference retention.

Distinguish:

- **Allocation:** object creation.
- **Retention:** objects kept alive and uncollectable.
- **Leak:** unbounded memory growth because objects/references are not released properly.
- **Peak memory:** highest memory used during the workload.

High heap after a benchmark does not necessarily mean a leak; the runtime may keep allocated heap for reuse. Profile the heap and observe across multiple cycles.

## 14. Measuring Concurrency, Contention, and Throughput

A refactor can make code more sequential or increase shared state.

Examples:

- Adding a lock around a shared service.
- Moving computation into a singleton with a mutable cache.
- Merging multiple requests into one critical section.
- Increasing accesses to a connection pool.
- Replacing concurrent async calls with sequential awaits.

Measure across multiple concurrency levels:

| Concurrency | Throughput | p95 Latency | Error Rate |
| ---: | ---: | ---: | ---: |
| 1 | 40 req/s | 24 ms | 0.0% |
| 10 | 280 req/s | 48 ms | 0.1% |
| 40 | 620 req/s | 130 ms | 0.3% |
| 100 | 650 req/s | 480 ms | 1.8% |

This example shows throughput saturating at high load while p95 and error rate climb. Investigate bottlenecks such as locks, pool saturation, or downstream limits.

Never measure at a single concurrency level. If production serves concurrent requests, a sequential benchmark will miss contention.

## 15. Distinguishing Fixed Overhead from Data-Scaling Costs

A refactor may add a small constant overhead without changing asymptotic complexity; another change may make runtime grow rapidly with input size.

\[
T(n) \approx a + b n
\]

or where applicable:

\[
T(n) \approx a + b n \log n
\]

These formulas are approximate models for observing trends, not formal Big-O proofs from a few data points.

Example:

| Record Count | Before | After |
| ---: | ---: | ---: |
| 100 | 4 ms | 5 ms |
| 1,000 | 18 ms | 29 ms |
| 10,000 | 150 ms | 410 ms |

Divergence widening as data grows points to nested loops, repeated queries, or input-proportional allocations. Profile and analyze algorithms to confirm.

## 16. Evaluating Abstraction vs. Runtime Cost

Abstractions can improve maintainability while adding runtime cost. Distinguish:

- **Compile-time abstraction:** interfaces/types erased at runtime in some languages/configs.
- **Runtime dispatch:** virtual calls, dynamic dispatch, or reflection.
- **Indirection:** extra wrappers, delegates, or lookups.
- **Allocation:** creating objects, closures, collections, or contexts.
- **I/O boundaries:** turning internal calls into network/messages.
- **Synchronization:** locks, queues, or shared caches.

Do not assume interfaces are always slow or function calls are always free. Runtimes, compilers/JIT, inlining, and workloads shape the outcome.

### Optimize in the Right Places

If an abstraction clarifies domain boundaries and adds negligible cost off the hot path, it is usually acceptable. If it sits inside a million-iteration loop and profiles prove dispatch/allocation dominates, consider:

- Hoisting computation outside the loop.
- Passing prepared data instead of repeated lookups.
- Batching per-item work.
- Caching results with clear lifecycles.
- Keeping abstractions at boundaries while using efficient implementations inside hot paths.
- Choosing suitable data structures.

Never rip out abstractions everywhere just because a microbenchmark shows a tiny gap.

## 17. Refactoring Long Method Without Slowing the Path

Suppose a method processes 10,000 rows:

1. Validate each record.
2. Find applicable policy.
3. Compute result.
4. Build output object.
5. Write batch.

Splitting into multiple methods improves readability. Yet if each step builds a new collection, calls a separate repository, or serializes intermediate objects, total cost can climb.

Before refactoring:

- Benchmark the whole batch.
- Record throughput, p95 per batch, and peak memory.
- Profile repository call counts.
- Record allocations per record.
- Ensure tests cover processing order and per-record failures.

After splitting:

- Re-measure the exact same batch size.
- Verify query counts and allocations.
- Compare output, error handling, and side effects.
- If slower, profile to see whether cost comes from calls, allocations, I/O, or algorithms.

You can keep separate methods for clear responsibility while passing a prepared context or batched data to avoid repeated lookups. The final design balances understandability against measured cost.

## 18. Refactoring Large Class and Risk of Increased Chatter

Splitting a Large Class into several classes reduces responsibilities, yet can increase cross-object chatter.

For example, EnrollmentManager splits into:

- EligibilityPolicy
- PaymentCoordinator
- CertificateService
- NotificationService
- EnrollmentRepository

These can be sensible boundaries when each component owns a distinct capability. Yet if every request calls multiple services just to read a few fields, or services call back and forth, latency and coupling may rise.

Check:

- Number of collaborators on the hot path.
- Repository/API call counts.
- Whether new network calls appear.
- Whether new objects/contexts are allocated per step.
- Whether call chains deepen without benefit.
- Whether batching or passing small value objects helps.
- Whether splitting actually reduces change coupling and improves testability.

More classes do not automatically hurt performance; actual operations and where they occur are what matter.

## 19. Refactoring Duplicate Code: Abstraction or Specialization?

Merging duplicate code lowers maintenance, yet a shared abstraction can introduce dispatch or configuration overhead.

For instance, two similar formatters merge into one generic formatter with many options. If every call constructs strategies, looks up config, and converts objects, the path can pay extra cost.

Before merging:

- Confirm both blocks share semantics.
- Measure both representative paths.
- Check call frequencies and input sizes.
- Check whether the duplicated code sits on a hot path.

After merging:

- Re-measure each consumer.
- Inspect new branches/dispatch.
- Check if config caching or compile-time specialization helps.
- Avoid creating an overly broad generic abstraction.

Limited duplication may be acceptable when two paths differ in performance requirements and lifecycles. Decide based on cost of change and observed runtime cost.

## 20. Refactoring Feature Envy and Data Access Costs

Move Method places behavior closer to the data it owns. That often clarifies ownership, yet verify whether the data stays in the same process or transaction.

If a method moves from an application service onto a domain object and the domain object must now call a repository or remote API, the refactor couples the domain to infrastructure and increases I/O.

Before moving:

- Identify which object's fields/methods the method uses.
- Separate pure computation from data access.
- Check whether data is already fully loaded.
- Count lazy loads and extra queries.
- Check aggregate boundaries and transactions.
- Measure the path before and after.

Pure policies can move to domain objects while data loading and orchestration remain in application services. Do not push an entire workflow into an entity merely because it reads many of its fields.

## 21. Refactoring Shotgun Surgery and Inter-Module Communication Costs

Splitting modules reduces change coupling, yet if every change triggers calls across multiple services or network boundaries, runtime costs can increase.

Distinguish:

- Package split within the same process: may affect only compile-time dependencies.
- Runtime module split in the same deployment: may add serialization or dispatch.
- Separate service split: introduces network latency, retries, timeouts, and failure modes.
- Moving to events: reduces synchronous coupling while adding eventual consistency and queue lag.

Measure the right boundary after refactoring:

- End-to-end request latency.
- Network round-trip count.
- Payload sizes.
- Retry and timeout rates.
- Queue lag.
- Serialization/deserialization count.
- Per-service throughput.
- Operational and resource costs.

Never split into a microservice solely to fix an internal code smell if ownership/deployment benefits do not outweigh distributed systems costs.

## 22. Analyzing Results and Statistical Reliability

Small differences may be noise. Repeat runs and report variance.

Example:

| Run | Before p95 | After p95 |
| ---: | ---: | ---: |
| 1 | 108 ms | 112 ms |
| 2 | 115 ms | 111 ms |
| 3 | 109 ms | 114 ms |
| 4 | 112 ms | 110 ms |
| 5 | 111 ms | 113 ms |

The difference between the two groups is small compared to per-run variance. Do not conclude the refactor slowed things by 3–5 ms if measurement precision does not support it.

Record:

- Number of runs.
- Number of requests/samples.
- Median across runs.
- Per-request percentiles if raw/histogram data is available.
- Range or dispersion.
- Outliers and reasons for exclusion if any.
- Load level and environment state.
- Comparison methodology.

If the system has SLOs, evaluate against relevant thresholds and error budgets rather than looking only at mean percentage change.

### Calculating Percentage Change

For metrics where lower is better, like latency:

\[
Change\% = \frac{After - Before}{Before} \times 100
\]

Example from 100 ms to 110 ms:

\[
Change\% = \frac{110-100}{100}\times100 = 10\%
\]

For throughput, higher is usually better, so interpret the sign in the opposite direction. Always specify units and which direction is better.

## 23. Set Acceptance Thresholds Before Running

Setting thresholds after seeing results makes it easy to rationalize away a regression.

Before benchmarking, write down:

- Primary metric.
- Expected improvement if any.
- Maximum acceptable regression.
- p95/p99 constraints.
- Error rate ceiling.
- Resource ceiling.
- Mandatory workloads.
- Action plan if results land near thresholds.

Illustrative policy example:

| Metric | Acceptance Criterion |
| --- | --- |
| p95 latency | Increase no more than 5% on primary workload |
| p99 latency | Must not exceed published SLO |
| Error rate | No meaningful increase |
| Throughput | Decrease no more than agreed limit |
| Memory peak | Stays within container limit |
| Query/request | No increase without accepted justification |

These are not universal defaults. Product/operations owners must set thresholds based on actual SLOs, costs, and risks.

## 24. Deciding When Maintainability and Performance Trade Off

Possible outcomes:

| Outcome | Consideration |
| --- | --- |
| Clearer code, equivalent performance | Refactor is beneficial if tests and boundaries are solid |
| Clearer code, slight slowdown below threshold | Acceptable; document the trade-off |
| Clearer code, p99 exceeds SLO | Re-optimize hot path or adjust organization |
| Faster, yet coupling rises sharply | Assess maintenance cost and change risk |
| Better microbenchmark, endpoint unchanged | User benefit not yet proven |
| Higher throughput, worse tail latency | Check contention, queueing, and saturation |
| Performance cannot be measured reliably | Narrow claims or improve measurement methodology |

You do not always have to sacrifice design for a few percent latency. Equally, you cannot ignore an SLO-breaching regression simply because the code looks cleaner.

### Isolate the Hot Path from the Rest

A practical strategy:

- Keep boundaries/domain models clean.
- Optimize implementations inside the hot path.
- Batch I/O or precompute data.
- Avoid repeated allocations/lookups when confirmed by profiles.
- Do not leak implementation details system-wide just to optimize one path.
- Write tests/benchmarks protecting the optimization rationale.

## 25. Common Performance Measurement Mistakes

### 25.1. Measure Once and Conclude

A single run is affected by OS scheduling, caches, network, JIT, and background load. Repeat and examine distributions.

### 25.2. Measure Only Averages

Averages hide p95/p99. Choose percentiles matching user experience and SLOs.

### 25.3. Use Tiny Datasets

Tiny datasets hide fast-growing algorithms, repeated queries, and memory pressure. Use representative sizes.

### 25.4. Only Microbenchmark

A faster function does not guarantee a faster endpoint. Measure the use case.

### 25.5. Compare Different Environments

Differing CPUs, container limits, runtimes, or database states prevent causal attribution. Standardize conditions.

### 25.6. Ignore Warm-Up and Caches

Warm version A vs. cold version B creates biased comparisons. Measure cold and steady-state separately if both matter.

### 25.7. Profile Without a Baseline

Profilers find causes, yet add overhead. First confirm a problem exists and establish its scope.

### 25.8. Optimize Irrelevant Metrics

Trimming CPU in a helper will not help a request dominated by an external API. Use traces to prioritize.

### 25.9. Optimize Before Understanding the Contract

Changing batching, caching, or concurrency can alter consistency, ordering, or side effects. Protect behavior first.

### 25.10. Ignore Operational Costs

A faster design requiring a distributed cache, workers, and invalidation can raise operational complexity. Evaluate the full trade-off.

## 26. Performance Measurement Workflow for a Refactor

~~~mermaid
flowchart TD
    A["Define refactor goal"] --> B["Select critical path and workload"]
    B --> C["Choose metrics and thresholds"]
    C --> D["Record baseline on current commit"]
    D --> E["Run behavior-preserving tests"]
    E --> F["Refactor in small steps"]
    F --> G["Re-run tests and benchmarks"]
    G --> H{"Regression or threshold exceeded?"}
    H -- "No" --> I["Profile/record results and review trade-offs"]
    H -- "Yes" --> J["Profile to locate root cause"]
    J --> K["Optimize, narrow scope, or roll back"]
    K --> G
~~~

### Detailed Steps

1. **State the goal:** which smell is addressed and what structure should improve?
2. **Pick the path:** endpoint, job, consumer, or method truly impacted.
3. **Pick the workload:** data, mix, concurrency, and cache state.
4. **Pick metrics:** relevant latency/throughput/resource/query metrics.
5. **Set thresholds:** define acceptance criteria beforehand.
6. **Record baseline:** commit, environment, command, run count, and results.
7. **Protect behavior:** unit/integration/contract tests for outputs and side effects.
8. **Change incrementally:** makes attribution easier when differences appear.
9. **Re-run:** identical workload and methodology.
10. **Profile if needed:** pinpoint CPU, I/O, allocation, GC, or contention.
11. **Evaluate:** weigh against thresholds and maintainability gains.
12. **Decide:** proceed, optimize, narrow, accept trade-off, or roll back.
13. **Document report:** results, limitations, and reproduction steps.

## 27. Performance Report Template in a Pull Request

~~~text
Refactor goal:
  [...]

Code smell / structure:
  [...]

Critical path:
  [endpoint, use case, job, method]

Workload:
  Dataset:
  Request mix:
  Concurrency:
  Cache state:
  Duration:

Environment:
  Commit:
  Runtime:
  Hardware/container:
  Database/cache:
  Config:

Metrics and thresholds:
  Primary:
  Secondary:
  Acceptance threshold:

Methodology:
  Warm-up:
  Number of runs:
  Measurement window:
  Tool/command:

Baseline:
  p50:
  p95:
  p99:
  throughput:
  error rate:
  CPU/memory:
  query/request:

Candidate:
  p50:
  p95:
  p99:
  throughput:
  error rate:
  CPU/memory:
  query/request:

Profile findings:
  [...]

Behavior tests:
  [...]

Trade-offs:
  [...]

Limitations:
  [...]

Decision:
  [accept / optimize / narrow / rollback]
~~~

The report should enable reviewers to reproduce results or understand why reproduction is constrained. Never include sensitive data, secrets, or traces containing personal payloads in artifacts.

## 28. Practice Exercise: Extracting Eligibility Policy from EnrollmentManager

An enrollment system has an endpoint confirming enrollment. The team wants to extract eligibility logic out of EnrollmentManager because the class has grown large and multiple features edit it concurrently.

Hypothetical baseline in a benchmark environment:

| Metric | Before Refactor |
| --- | ---: |
| p50 latency | 38 ms |
| p95 latency | 105 ms |
| p99 latency | 230 ms |
| Throughput | 520 req/s |
| Error rate | 0.2% |
| Query/request | 3 |
| Allocation/request | 42 KB |

After refactoring, same workload and environment:

| Metric | After Refactor |
| --- | ---: |
| p50 latency | 39 ms |
| p95 latency | 109 ms |
| p99 latency | 245 ms |
| Throughput | 515 req/s |
| Error rate | 0.2% |
| Query/request | 5 |
| Allocation/request | 58 KB |

These are hypothetical numbers for practicing analysis, not benchmarks from a real repository.

### Questions

1. Calculate the percentage change for p95 and throughput.
2. What does query/request rising from 3 to 5 suggest investigating?
3. What impact could allocation/request rising by 16 KB have under high concurrency?
4. p50 rose by only 1 ms while p99 rose by 15 ms: why watch tail latency?
5. What causes could raise query counts after extracting a policy?
6. How would you use traces and profilers to locate whether added cost lies in application, database, or allocation?
7. If the endpoint SLO is p95 120 ms, does the post-refactor result breach the threshold? Is it acceptable if p99 degraded?
8. If the new abstraction reduces coupling and files edited per change, what evidence is needed to weigh the trade-off?
9. Propose a small optimization, such as batching/preloading data, while keeping the policy boundary intact.
10. After optimizing, which workloads and tests should re-run?
11. If the benchmark only had 100 requests per run, would p99 conclusions be reliable?
12. Write a review decision: accept, optimize, narrow, or roll back; state evidence and remaining unknowns.

### Reference Points

- p95 increased by approximately \((109-105)/105 \times 100 \approx 3.81\%\).
- Throughput changed by approximately \((515-520)/520 \times 100 \approx -0.96\%\).
- Higher query count may stem from the policy calling a separate repository, lazy loading, or duplicate lookups; confirm via query traces.
- Higher allocation can add GC pressure under high concurrency, though an allocation/GC profile is required rather than guessing.
- p99 reflects the slowest tail of requests; small sample sizes make this percentile unstable.
- If the p95 SLO is 120 ms, the current 109 ms remains below the hypothetical threshold; still inspect p99, error rate, and headroom.
- Necessary data can be loaded once at the application boundary and passed as a snapshot/value object to the policy, if semantics and consistency permit.
- Re-run policy unit/contract tests, query-behavior integration tests, and the endpoint benchmark under the same workload.
- Decisions must state confidence, sample counts, variance, and measured maintainability gains.

## 29. Key Takeaways

Measuring performance during refactoring is not a contest to achieve the smallest possible numbers. It is a way to verify whether structural changes harm critical paths and whether maintainability benefits justify runtime costs.

Before concluding, ask:

1. **Which path truly matters and is the workload representative?**
2. **Which metrics reflect the goal: latency, tail latency, throughput, error rate, or resources?**
3. **Were baseline and candidate measured under equivalent conditions?**
4. **Are results repeatable with enough samples to be reliable?**
5. **Do profilers/traces confirm root causes rather than mere correlation?**
6. **Does any regression breach agreed thresholds or SLOs?**
7. **Can runtime costs be reduced while preserving the new boundaries and responsibilities?**
8. **Have maintainability benefits, reliability, and operational costs been weighed together?**

Identify the critical path, measure with realistic workloads, protect behavior with tests, and compare before/after using identical methodology. **A strong refactoring decision explains both how structure improved, how performance changed, and why the trade-off is acceptable.**
