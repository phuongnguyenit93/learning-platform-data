# Distinguishing Ordering Dependencies from Real-Time Dependencies

A worker must connect to the database before reading data. A reservation must be confirmed before it expires. Both situations involve time, yet they create two distinct kinds of dependencies.

An **ordering dependency** occurs when an operation is valid only after another operation has completed or the system has reached a particular state. What matters is the before–after relationship, not how long to wait.

A **timing dependency** occurs when correctness also depends on a point in time, a duration, a deadline, an expiration window, or an execution cadence. An operation can follow the exact right order and still fail if executed too late or too early.

In loose-coupling design, these two kinds must be distinguished to pick the right solution. Ordering dependencies typically call for state models, readiness contracts, and explicit coordination. Timing dependencies require explicit deadlines, clocks, timeouts, expirations, retries, or freshness checks. Using a fixed wait duration to address both usually creates fragile coupling.

## 1. Two Dependency Types Answer Two Different Questions

Consider two examples:

- The application must load configuration before starting a worker. Whether the worker runs immediately after configuration is ready or one minute later does not matter, as long as configuration loaded successfully.
- A reservation is valid for only 10 minutes. Confirming after that window is invalid, even if every prior step completed in the right order.

The first example is an ordering dependency. The second is a timing dependency.

| Criterion | Ordering dependency | Timing dependency |
|---|---|---|
| Primary question | What must happen before what? | When or within what duration must it happen? |
| Validity condition | A prior state or step has completed | A timestamp, deadline, duration, or frequency is satisfied |
| Example | Connect to database before querying | Complete payment before the reservation expires |
| Common failure | Invoking an operation before its dependency is ready | Expiration, invalid tokens, retrying too early |
| How to express | State, readiness, workflows, before–after relations | Deadlines, expirations, clocks, timeouts, rate limits |
| How to test | Reorder steps or skip setup | Control the clock and advance time past boundaries |

Both kinds can appear in the same workflow. For example, stock must be reserved before payment (ordering dependency), and payment must complete before the reservation expires (timing dependency). Contracts should express both rather than collapsing them into a vague instruction like "execute quickly after reserving stock".

In some literature, the term temporal coupling is used broadly for any dependency on sequence or timing. This lesson separates ordering relationships from real-time constraints to make analysis and testing more precise.

## 2. Ordering Dependencies: The Condition Is an Achieved State

An operation has an ordering dependency when it relies on the outcome or state produced by an earlier operation.

For example, a worker needs a connected database and an initialized schema:

~~~ts
async function startApplication(): Promise<void> {
  await database.connect();
  await database.migrate();

  await reportWorker.start();
  await httpServer.listen(8080);
}
~~~

`reportWorker.start()` is called only after `connect()` and `migrate()` finish. This relationship holds whether the database takes 100 milliseconds or 20 seconds to start. There is no requirement that the worker wait a specific duration; it needs a specific condition: database readiness.

If `await` is omitted, or steps are launched concurrently without respecting dependencies, the worker may run queries before the schema exists:

~~~ts
async function startApplication(): Promise<void> {
  void database.connect();
  void database.migrate();

  await reportWorker.start();
}
~~~

This snippet does not enforce order. It merely starts the operations and moves on. The fact that the app sometimes works may just be due to a fast dev machine or a pre-existing database schema.

### Expressing Order with Explicit Contracts

Make readiness part of the API:

~~~ts
interface StartableService {
  start(): Promise<void>;
}
~~~

The contract of `start()` must clarify that the Promise resolves only when the component can accept work. If `start()` only kicks off background initialization and returns immediately, consumers still need an explicit readiness contract:

~~~ts
interface BackgroundWorker {
  start(): Promise<void>;
  ready(): Promise<void>;
}
~~~

Consumers wait for the condition they actually require:

~~~ts
await worker.start();
await worker.ready();
await scheduler.start();
~~~

Thus, ordering is expressed via completion outcomes or readiness rather than guessing startup speed.

## 3. Fixed Waits Do Not Prove Ordering Is Satisfied

A common workaround is pausing for a fixed interval before continuing:

~~~ts
await database.connect();
await new Promise(resolve => setTimeout(resolve, 1000));
await reportWorker.start();
~~~

One second proves neither that the database nor that a background service is ready. If the service starts in 100 milliseconds, the application wastes time. If it takes 2 seconds, the failure still happens. Outcomes depend on machine load, network conditions, environment, and scheduling.

Distinguish between:

- **Waiting for state:** proceed once the required condition is confirmed.
- **Waiting for duration:** proceed after a time interval elapses, regardless of actual state.

Waiting for a duration is appropriate when elapsed time itself is a business or technical requirement, such as waiting before a backoff retry. It is never a reliable substitute for readiness.

If no direct readiness signal exists, bounded health checks or polling can check the specific condition. Even then, consumers still check state, and a deadline plus failure policy are needed if the state is never reached.

## 4. Real-Time Dependencies: The Condition Is a Point or Interval in Time

An operation has a timing dependency when correctness depends on execution timestamp, elapsed duration, or validity window.

Common examples:

- Reservations expire after a period of time.
- Auth tokens are valid only until an expiration timestamp.
- Requests must complete before a deadline.
- An API limits calls per minute.
- Cached entries are fresh only within a TTL window.
- Retries must wait for backoff before attempting again.
- Sessions expire automatically after inactivity.
- Control systems must respond within a time bound.

For example, a reservation contract might state:

~~~ts
type Reservation = Readonly<{
  id: string;
  orderId: string;
  expiresAtEpochMs: number;
}>;

interface ReservationService {
  confirm(reservationId: string): Promise<void>;
}
~~~

`confirm()` is valid only while the reservation has not expired. The reservation owner defines the expiration timestamp and checks it authoritatively during confirmation.

This condition differs from calling `confirm()` after `reserve()`. Even when the call order is correct, the consumer can still confirm too late.

## 5. One Workflow Can Contain Both Ordering and Deadlines

Consider an order placement flow:

1. Create order in pending state.
2. Reserve stock in Inventory.
3. Capture funds via Payment.
4. Confirm the order.
5. If payment is declined, release stock.

Ordering relationships:
- The order cannot be confirmed before stock reservation succeeds.
- The order cannot be marked paid before a valid payment outcome is received.
- If payment is declined, the reservation release must be requested.

Timing constraints:
- The reservation is valid only for a limited window.
- The payment gateway has a response deadline.
- Retry requests must follow backoff.
- A callback outcome may arrive after the workflow has already transitioned to another state.

Diagram:

~~~text
ORDER_CREATED
     |
     v
INVENTORY_RESERVED --------- reservation expiresAt
     |
     v
PAYMENT_REQUESTED
     |
     +---- accepted before expiry ----> ORDER_CONFIRMED
     |
     +---- declined ------------------> RELEASE_REQUESTED
     |
     +---- pending/timeout -----------> CHECK_PAYMENT_STATUS
~~~

Modeling sequence alone may ignore reservation expiration. Checking timing alone may allow confirming an order without a reservation. Both state and deadlines must be enforced.

## 6. Identifying Hidden Ordering Dependencies

Ordering dependencies are often hidden in initialization routines, API usage conventions, or call sequences memorized by developers.

Warning signs:

**Methods that only work after another call.** For example, `send()` is valid only after `connect()`, `commit()` only after `begin()`, or `publish()` only after `initialize()`.

**Consumers must memorize a special sequence.** Docs instruct "call A before B, then call C", yet the API neither expresses nor enforces that state.

**A shared `isReady` flag.** Multiple places read and mutate a flag without synchronization rules or reliable completion signals.

**Tests require sleeps to pass reliably.** If a test stabilizes only after waiting 500 ms, the system likely relies on an unawaited preparatory step.

**Machine-speed-dependent failures.** Passing on a developer laptop while failing in CI or production because a component has not finished an earlier step.

**Fire-and-forget calls before dependent operations.** Ignored Promises or untracked background tasks leave consumers unaware of when it is safe to proceed.

When you spot these signs, identify the exact state or outcome required by the next step. Then express it through a readiness Promise, state machine, event, transaction, or stateful API.

## 7. Identifying Hidden Real-Time Dependencies

Timing dependencies typically appear when code relies on clocks, timers, expiration limits, or speed assumptions.

Warning signs:

- Using `setTimeout` or `sleep` to "wait for the system to settle".
- Comparing `Date.now()` directly across modules with inconsistent thresholds.
- Each consumer calculating TTL or expiration differently.
- Fixed retries without distinguishing transient vs. business errors.
- Flaky tests failing intermittently due to timing or scheduler jitter.
- Treating timestamps from multiple machines as strictly synchronized.
- Assuming an API will respond within some duration without explicit timeouts or deadlines.
- Relying on cache age or recent data without verifying freshness.

Determine whether timing is a domain rule or an implementation detail. For example, "a reservation expires after 10 minutes" is a business rule; "wait 10 seconds for the database to start" is usually a brittle implementation of a readiness condition.

## 8. Distinguishing Timeout from Deadline and Cancellation

These terms are related yet not synonymous:

- **Timeout:** the maximum wait duration a caller is willing to wait for a result.
- **Deadline:** the absolute cutoff time by which an operation or workflow may complete.
- **Cancellation:** a request to stop in-progress work.
- **Expiry:** the time at which a resource, token, or reservation becomes invalid.

For instance, a client waits up to 5 seconds for payment before timing out. That does not prove the transaction failed. The provider may have processed it, with the response delayed or lost over the network. The consumer must not blindly create a brand-new transaction as if the first never happened.

A solid contract should clarify:
- Does a timeout only stop waiting, or does it also ask the provider to cancel work?
- Does the provider support cancellation?
- When the outcome is unknown, which identifier lets the consumer query status?
- Do retries reuse the same idempotency key?
- When does the deadline clock start, and who decides it?

Example timeout wrapper using `AbortSignal`:

~~~ts
async function callWithTimeout<T>(
  operation: (signal: AbortSignal) => Promise<T>,
  timeoutMs: number
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await operation(controller.signal);
  } finally {
    clearTimeout(timer);
  }
}
~~~

This requires `operation` to honor `AbortSignal`. If the provider ignores the signal, work may continue even after the caller stops waiting. For side effects like payments or messaging, handle indeterminate outcomes and safe idempotency.

## 9. Injecting a Clock Instead of Reading Time Arbitrarily

When business logic depends on time, calling `Date.now()` directly across modules hurts testability and risks inconsistent time interpretation. Inject a clock abstraction instead:

~~~ts
interface Clock {
  nowEpochMs(): number;
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}

class ReservationPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(expiresAtEpochMs: number): boolean {
    return this.clock.nowEpochMs() >= expiresAtEpochMs;
  }
}
~~~

In production, the composition root provides `SystemClock`. In tests, a controllable fake clock can be injected:

~~~ts
class FakeClock implements Clock {
  constructor(private currentTime: number) {}

  nowEpochMs(): number {
    return this.currentTime;
  }

  advanceBy(milliseconds: number): void {
    this.currentTime += milliseconds;
  }
}
~~~

Test:

~~~ts
const clock = new FakeClock(1_000);
const policy = new ReservationPolicy(clock);

expect(policy.isExpired(2_000)).toBe(false);

clock.advanceBy(1_000);

expect(policy.isExpired(2_000)).toBe(true);
~~~

An injected clock lets tests check before-boundary, at-boundary, and after-boundary moments without waiting in real time. It also makes clear which component owns time interpretation.

For measuring elapsed durations within a single process, use a monotonic clock rather than a wall clock that can be adjusted by NTP or operators. Wall clocks suit business timestamps like expiration dates; monotonic clocks suit elapsed time measurements. Never use calendar timestamps to measure elapsed time when the system clock can jump.

## 10. Time in Distributed Systems

Across multiple machines, node clocks can drift apart. One machine may consider a token valid while another treats it as expired. Event timestamps also fail to guarantee true causal ordering if clocks are unsynchronized.

Useful practices:

- Let the authoritative owner of expiration or final state evaluate time conditions.
- Pass explicit deadlines or expiration timestamps in contracts when consumers need them.
- Use UTC or epoch time for exchanged timestamps; store business timezones separately when local calendar rules apply.
- Do not treat timestamps from different machines as absolute proof of event order.
- Use versions, sequence numbers, or proper coordination mechanisms when causal order matters.
- For distributed leases, consider fencing tokens or versions to stop an expired leaseholder from continuing to write data.
- Handle late callbacks and messages by checking current state, idempotency, and correlation IDs.

For example, a worker acquires a 30-second lease to process a job. After the lease expires, another worker may be granted permission. The first worker might keep running due to a pause or slow network. Checking a local clock alone cannot protect data; the owner must validate the lease and may use monotonically increasing fencing tokens to reject stale worker writes.

## 11. Retries and Backoff: Time as Policy, Not Guesswork

Retries often require a waiting interval. This is an intentional timing dependency when the policy is explicitly published.

Example exponential backoff:

~~~ts
function retryDelayMs(attempt: number): number {
  const baseDelay = 250;
  const maximumDelay = 10_000;
  return Math.min(baseDelay * 2 ** attempt, maximumDelay);
}
~~~

In production systems, add jitter so multiple clients do not retry simultaneously. Limit maximum attempts, total elapsed duration, and retryable error categories.

Do not retry:
- Input or business validation errors that waiting cannot fix.
- Non-idempotent operations when the previous outcome is unknown.
- Requests past their overall deadline.
- Cases where retries would worsen overload on a struggling system.

Retry policy belongs in the component owning communication or workflow orchestration rather than letting every consumer invent its own delay. When retries are part of the contract, document attempt counts, backoff, jitter, deadlines, and exhaustion handling.

## 12. Testing Ordering and Timing Dependencies Separately

A test suite can fail misleadingly if it conflates these two conditions. Design tests to isolate the exact cause.

### Ordering Tests

- Invoke a subsequent operation before its dependency is ready and assert it is rejected or blocked.
- Verify `start()` or `ready()` completes only once actual readiness is achieved.
- Reorder initialization steps to uncover hidden dependencies.
- Verify a downstream step runs only after the prior step succeeds.
- Verify preparatory failures do not leave workers running in a broken state.

### Timing Tests

- Test immediately before the deadline.
- Test exactly at the deadline per published inclusive/exclusive rules.
- Test immediately after the deadline.
- Drive a fake clock instead of waiting in real time.
- Test timeouts and cancellation separately.
- Test retry/backoff schedules and overall duration limits.
- Test stale caches or expired leases.

Example ordering test:

~~~ts
it("starts the worker only after the database is ready", async () => {
  const calls: string[] = [];

  const database = {
    async connect() {
      calls.push("database-ready");
    }
  };

  const worker = {
    async start() {
      calls.push("worker-started");
    }
  };

  await database.connect();
  await worker.start();

  expect(calls).toEqual([
    "database-ready",
    "worker-started"
  ]);
});
~~~

Timing tests should advance a `FakeClock` deterministically, as in the `ReservationPolicy` example above. Never use `sleep(1000)` to wait for a deadline to pass.

## 13. Designing to Reduce Temporal Coupling

Implicit temporal dependencies can be reduced in several ways:

**Represent state explicitly.** Instead of forcing consumers to remember to call `initialize()` first, expose a readiness Promise or an API only obtainable once ready.

**Use deliberate orchestration.** Application services or workflow coordinators manage step ordering explicitly rather than scattering sequence logic across callbacks.

**Publish deadlines and expirations.** Include timestamps in commands or results whenever they affect consumer decisions. Document the time source and boundary rules.

**Inject clocks and schedulers.** Business logic should not read global clocks or spawn ad-hoc timers. Clocks and schedulers should be swappable in tests.

**Use events or queues where suitable.** Consumers subscribe to readiness events or process messages instead of tight polling or fixed sleeps. Events need clear contracts for duplicates, ordering, and latency.

**Design idempotent operations.** When retries or delayed messages happen, repeated invocations produce no unintended side effects.

**Keep authority at the owner.** The provider owning a reservation, token, or lease performs final validity checks. Consumers must not infer from a stale snapshot that a resource is still valid.

Not every timing dependency can be eliminated. Payment deadlines and token lifetimes are real requirements. The aim is to make them explicit, owned, and testable rather than relying on undocumented assumptions.

## 14. Combined Example: Cache Readiness and Data Freshness

An API needs a populated cache before serving traffic. This is an ordering dependency: the cache must reach `ready` before the API opens traffic.

Cached data is also considered fresh for only 60 seconds. This is a timing dependency: consumers need to know when the snapshot was refreshed.

The two contracts can be separated:

~~~ts
type CacheSnapshot = Readonly<{
  values: Readonly<Record<string, string>>;
  loadedAtEpochMs: number;
}>;

interface CacheLifecycle {
  start(): Promise<void>;
  ready(): Promise<void>;
}

interface CacheQueries {
  getSnapshot(): CacheSnapshot;
}

interface Clock {
  nowEpochMs(): number;
}
~~~

Startup enforces ordering:

~~~ts
await cache.start();
await cache.ready();
await apiServer.listen(8080);
~~~

Consumers check freshness:

~~~ts
function isFresh(
  snapshot: CacheSnapshot,
  clock: Clock,
  maxAgeMs: number
): boolean {
  const age = clock.nowEpochMs() - snapshot.loadedAtEpochMs;
  return age >= 0 && age <= maxAgeMs;
}
~~~

Here, the API does not wait an arbitrary fixed duration after starting the cache. It awaits the `ready` signal. When reading data, it evaluates freshness against timestamps and TTL policy. If the cache is stale, the system can refresh, query the authoritative source, or return an appropriate status per contract.

This example shows how both dependencies can be modeled cleanly: readiness governs **when work may begin**, while freshness governs **whether data remains valid at usage time**.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using `sleep` instead of readiness | Wastes time when fast, still fails when slow | Wait on state or a readiness Promise |
| Assuming right order is enough | Can still violate expirations or deadlines | Check both state and time boundaries |
| Treating timeout as failure | May retry an already-completed operation | Query status and use idempotency |
| Using wall clock to measure duration | Clock adjustments corrupt measurements | Use monotonic clocks for elapsed time |
| Each module computing TTL independently | Inconsistent expiration rules | Centralize policy and time source at the owner |
| Using node timestamps as global order | Clock skew breaks causal reasoning | Use sequences/versions or coordination |
| Retrying all errors with fixed waits | Increases load and duplicates side effects | Classify errors, apply backoff, jitter, and deadlines |
| Testing against real time | Slow and flaky tests | Inject `FakeClock` and fake schedulers |
| Ignoring late results | Stale state overwrites newer state | Check version, correlation, and current state |

## 16. Review Checklist

Whenever a component depends on an earlier step or a point in time, ask:

- [ ] Is the prerequisite completing a prior step or meeting a time limit?
- [ ] If only ordering is needed, is state or readiness represented explicitly?
- [ ] Does the API resolve only when work is genuinely ready, or as soon as background tasks start?
- [ ] Is any fixed wait duration standing in for a readiness signal?
- [ ] Are deadlines, expirations, TTLs, or freshness clearly defined and owned?
- [ ] Is timeout being confused with cancellation or definite failure?
- [ ] Are duplicate requests, delayed callbacks, and unknown outcomes handled?
- [ ] Is wall clock or monotonic clock appropriate for each calculation?
- [ ] Does distributed code account for clock skew and owner authority?
- [ ] Can tests control ordering and time independently?
- [ ] Do retries have explicit limits, backoff, and deadlines?

## Conclusion

Ordering dependencies state that a step must happen after a prior state or task completes. Real-time dependencies state that an operation must satisfy a timestamp, duration, deadline, expiration, or rate. One workflow often needs both: right order yet past expiration, or within the time limit yet not ready. Express ordering through readiness, state machines, and orchestration; express timing through owned deadlines, clocks, timeouts, expirations, and retry policies. Avoid fixed sleeps that hide uncertain states, inject clocks for deterministic testing, and verify both dimensions independently. This eliminates hidden coupling to environment speed and makes collaboration contracts clearer, more predictable, and easier to replace.
