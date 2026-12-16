# Testing Slow, Failing, or Unavailable Dependencies

A service may work properly when all dependencies respond quickly and reliably, yet fail when an external service becomes slow, returns errors, or is temporarily unreachable. These situations are often hard to catch with unit tests that only check the happy path. Without testing failure modes, a system can hold requests too long, retry infinitely, exhaust thread/connection pools, or let an auxiliary feature disrupt the primary business flow.

Testing dependency failures must verify how a component reacts when collaboration does not go as expected: timeouts are bounded, errors are classified accurately, retries are safe, circuit breakers and bulkheads engage, fallbacks preserve semantics, state is not corrupted, and the system recovers once the dependency returns. The goal is proving faults stay contained within expected boundaries while unrelated features keep operating.

In the loose coupling software design module, independent testability comes from clear contracts and dependencies injected across boundaries. A dependency can be replaced with a fake, stub, or fault-injection proxy to produce controlled slowdowns and errors. After this lesson, you will be able to:

- Classify dependency states: slow, timed out, transient error, permanent error, and unavailable.
- Design test doubles capable of controlling response latency and error outcomes.
- Test timeouts, deadlines, retries, circuit breakers, bulkheads, and fallbacks.
- Verify dependency failures do not corrupt business state or unrelated features.
- Test recovery, idempotency, and handling of unknown outcomes.
- Choose appropriate unit, integration, contract, load, and fault-injection tests.

## 1. Why Dependency Failures Must Be Tested

Suppose `CheckoutService` calls `InventoryGateway` to reserve items. Typical unit tests might use a fake that always returns "in stock." That test proves the happy path, but reveals nothing about how the system behaves when inventory slows down or goes offline.

Common failure modes:

| Situation | What can happen | What must be tested |
|---|---|---|
| Slow dependency response | Requests hold threads and connections long | Bounded timeouts/deadlines; caller stops waiting on time |
| Dependency timeout | Unknown whether server-side operation completed | Unknown status, idempotency, and reconciliation |
| Dependency returns 5xx | Transient glitch or prolonged outage | Bounded retries, backoff, and circuit breakers |
| Dependency returns 4xx business error | Invalid request or unauthorized | Do not retry errors that cannot self-heal |
| DNS/connect failure | Connection cannot be established | Fail fast, accurate error reporting, and resource release |
| Dependency overloaded | Queues and pools grow, new requests stall | Backpressure, bulkheads, and controlled rejection |
| Dependency recovers | System must return to normal operation | Circuit half-open, backlog retries, and no duplicate side effects |

A test checking merely "an exception was thrown" is insufficient. Verify wait durations, call counts, data state, released resources, and impact on other flows.

## 2. Defining the Contract When a Dependency Fails

Before writing tests, define what callers are permitted to expect. For example, `InventoryGateway` has the contract:

```java
interface InventoryGateway {
    ReservationResult reserve(ReservationRequest request);
}
```

The contract might distinguish:

- `Reserved`: stock reservation confirmed.
- `InsufficientStock`: business rejection due to lack of stock.
- `InventoryUnavailable`: unable to confirm because the dependency is unavailable.
- `ReservationOutcomeUnknown`: the request may have been processed, yet the caller did not receive a definitive result.

This distinction matters. Insufficient stock is a business outcome; inability to connect to inventory is an infrastructure failure; a timeout after sending the command can be an unknown state. Collapsing all of them into one generic exception makes callers retry wrongly or report inaccurate results.

Contracts should also specify:

- Maximum wait duration or propagated deadline.
- Which errors are retryable and retry limits.
- Whether requests carry idempotency keys.
- How callers can look up outcomes after timeouts.
- Whether failures guarantee no side effects occurred.
- Which features may fall back and which must halt safely.

## 3. Using Dependency Injection to Control Test Scenarios

A service instantiating concrete clients internally is hard to control in tests:

```java
final class CheckoutService {
    private final InventoryHttpClient inventory = new InventoryHttpClient();

    CheckoutResult checkout(Order order) {
        return inventory.reserve(toRequest(order));
    }
}
```

Callers cannot swap out the client to simulate timeouts or errors without touching real networks. Inject an abstraction instead:

```java
final class CheckoutService {
    private final InventoryGateway inventory;

    CheckoutService(InventoryGateway inventory) {
        this.inventory = Objects.requireNonNull(inventory);
    }

    CheckoutResult checkout(Order order) {
        ReservationResult result = inventory.reserve(toRequest(order));
        return mapResult(result);
    }
}
```

In production, the composition root supplies the HTTP adapter. In unit tests, the test supplies a controllable fake. Because the contract is the shared boundary, tests do not need to know the concrete SDK or HTTP client.

Dependency injection does not automatically improve tests if the service still depends on concrete types or if fakes fail to model true semantics. What matters is an abstraction reflecting caller needs and allowing implementations to be swapped without altering expected behavior.

## 4. Building Fakes That Control Outcomes and Latency

A simple fake can configure outcomes to exercise each branch:

```java
final class ControllableInventoryGateway implements InventoryGateway {
    private ReservationResult nextResult;
    private RuntimeException nextFailure;
    private int callCount;

    void returnNext(ReservationResult result) {
        this.nextResult = result;
        this.nextFailure = null;
    }

    void failNext(RuntimeException failure) {
        this.nextFailure = failure;
        this.nextResult = null;
    }

    int callCount() {
        return callCount;
    }

    @Override
    public ReservationResult reserve(ReservationRequest request) {
        callCount++;
        if (nextFailure != null) throw nextFailure;
        return nextResult;
    }
}
```

This fake works well for immediate errors and asserting call counts. To test wait times, build an asynchronous fake returning an incomplete `CompletableFuture`, or use latches/barriers so the test controls the exact moment of response.

Avoid relying on long `Thread.sleep()` calls in unit tests to simulate slow dependencies. Sleeps make tests slow and flaky under machine load. Prefer fake clocks/schedulers, futures controllable from the test, or a test server with controllable response delays. When testing real HTTP client timeouts, use integration tests with short timeouts, safe margins, and avoid overly tight timing assertions.

## 5. Testing Slow Dependencies and Timeouts

A slow dependency can be dangerous even when it eventually succeeds. If the caller waits past its deadline, resources stay occupied and users receive responses too late.

Tests should verify:

- Requests finish within the defined deadline.
- Callers stop waiting after timeout.
- Cancellation propagates to the dependency if the client supports it.
- Threads, connections, and permits are released after timeout.
- No retries exceed the time budget.
- Late-arriving results do not overwrite state already handled on timeout.

Example with an asynchronous gateway:

```java
interface AsyncInventoryGateway {
    CompletionStage<ReservationResult> reserve(ReservationRequest request);
}

final class CheckoutService {
    private final AsyncInventoryGateway inventory;
    private final Duration timeout;

    CheckoutService(AsyncInventoryGateway inventory, Duration timeout) {
        this.inventory = inventory;
        this.timeout = timeout;
    }

    CompletionStage<ReservationResult> reserveWithTimeout(ReservationRequest request) {
        return inventory.reserve(request)
            .toCompletableFuture()
            .orTimeout(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

Unit tests can leave the future incomplete, verify timeout emission, and then complete the future late to verify late results cause no unintended side effects. Note that `orTimeout` changes the future's state; whether the underlying network request actually cancels depends on the client implementation and must be tested separately.

## 6. Coordinating Timeouts with Overall Deadlines

A request may call multiple dependencies. If each step uses an independent timeout as long as the overall request timeout, total duration can exceed the deadline.

For example, checkout has a 1.5-second deadline across inventory, pricing, and payment. Tests should verify remaining time propagates downward to subsequent steps instead of resetting a fresh budget at every step.

| Step | Illustrative budget | What to verify |
|---|---:|---|
| Inventory | 400 ms | Does not wait beyond allocated deadline slice |
| Pricing | 300 ms | Receives remaining time, does not reset to 1.5 seconds |
| Payment | Remaining slice | Does not start once deadline has expired |
| Response/cleanup | Reserve buffer | Time remains to release resources and return result |

In tests, use a fake clock or controllable deadline object to assert the budget shrinks across calls. Do not merely measure wall-clock runtime of the whole test; inspect the timeout/deadline arguments the caller passes to dependencies.

## 7. Testing Error Classification and Retry Policies

Retries should apply only to likely transient errors and operations safe to repeat. A test matrix might cover:

| Dependency outcome | Retry? | Assertions needed |
|---|---|---|
| Connection reset | Possible, within limits | Call count stays within config; backoff applied |
| HTTP 503 | Possible, per policy | Bounded retries stopping on success or budget exhaustion |
| HTTP 429 | Per `Retry-After`/rate limit | Never retries earlier than policy allows |
| HTTP 400 / validation | No | Called once only; error mapped to validation |
| HTTP 401/403 | No blind retries | Reports auth/permission error; no retry storm |
| Insufficient stock | No | Returns business result; not treated as infrastructure failure |
| Timeout with unknown outcome | Do not retry without idempotency | Looks up status or reuses same idempotency key |

Example test capping retries:

```java
@Test
void retriesTemporaryFailureOnlyWithinConfiguredLimit() {
    ControllableInventoryGateway gateway = new ControllableInventoryGateway();
    gateway.failWithSequence(
        new TransientDependencyException(),
        new TransientDependencyException(),
        new ReservationAccepted()
    );
    CheckoutService service = serviceWithRetry(gateway, 3);

    ReservationResult result = service.reserve(request());

    assertInstanceOf(ReservationAccepted.class, result);
    assertEquals(3, gateway.callCount());
}
```

Tests must also check exhaustion of attempts: the service returns an appropriate error, stops retrying, and never leaves orders in a false-success state.

## 8. Testing Idempotency When Outcomes Are Unknown

A timeout does not prove the server never executed the operation. For example, inventory may have reserved stock while the response was lost. If the caller sends a new command with a different ID, items can be reserved twice.

For operations with side effects, use a stable idempotency key or command ID across retries. Tests should verify:

- Retrying with the same key creates no additional reservations/payments.
- Same key and same payload return an equivalent outcome.
- Same key with a different payload is rejected or handled per contract.
- Callers can query the outcome of a command whose status is unclear.
- When outcomes cannot be confirmed, the system preserves `PENDING`/`UNKNOWN` rather than reporting definitive failure or fake success.

Do not test solely by counting HTTP requests. A retry can send multiple network requests yet produce only one business side effect when idempotency works. Conversely, a single request can already commit a side effect before the client times out.

## 9. Testing Circuit Breakers

Circuit breakers protect callers from repeatedly calling a dependency while it is failing. Tests must verify states and transitions:

- **Closed:** requests flow to the dependency; errors are tracked.
- **Open:** once threshold is reached, new calls fail fast or take fallback without invoking the dependency.
- **Half-open:** after cooldown, only a bounded number of probe calls are allowed.
- **Recovery:** successful probes return the circuit to closed; failed probes reopen it.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure threshold reached
    Open --> HalfOpen: open duration elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
```

For stable tests, inject a fake clock or scheduler to advance time instead of sleeping through real open durations. Verify probe counts in half-open stay within bounds and business errors like "insufficient stock" are not miscounted as infrastructure faults.

## 10. Testing Bulkheads and Bounded Resources

Bulkheads limit concurrent requests or split pools by dependency/workload. Tests should force one group to consume its full capacity and verify other groups keep working.

For example, the system uses separate pools for recommendation and checkout:

```mermaid
flowchart TD
    App[Application] --> RB[Recommendation bulkhead]
    App --> CB[Checkout bulkhead]
    RB --> Slow[Slow recommendation]
    CB --> Pay[Payment service]
```

Test scenario:

1. Configure the recommendation bulkhead to permit only one concurrent call.
2. Hold the first call incomplete to occupy the permit.
3. Send a second recommendation call and verify it rejects or waits per policy.
4. Send a checkout operation through its separate bulkhead.
5. Verify checkout finishes within deadline despite recommendation being blocked.
6. Release the first call and verify the permit returns.

Beyond business outcomes, assert active counts, queue depth, rejection counts, and that permits/connections release after exceptions or cancellation. Tests should also catch resource leaks if an error branch omits releasing.

## 11. Testing Fallbacks and Graceful Degradation

Fallbacks are valid only when the substitute result preserves safe semantics. For instance, if recommendations fail, the page can render without suggestions. If the payment provider is silent, transactions cannot be assumed successful.

| Dependency | Potentially suitable fallback | Dangerous fallback |
|---|---|---|
| Recommendation | Empty suggestion list or recent cache | Inventing fake products and showing them as real |
| Currency display rate | Display base price or note rate unavailable | Silently using unbounded stale exchange rates |
| Payment | Keep pending/unknown status and allow reconciliation | Marking paid without confirmation |
| Inventory | Report unable to confirm or route to manual review | Assuming in stock and confirming order definitively |
| Analytics | Write event to queue for later processing | Blocking checkout until analytics recovers |

Tests should verify fallbacks trigger on the right errors, never mask unrelated errors, and never emit unauthorized side effects. Also check metrics/logs recording fallback activations so operations teams know the system is degraded.

## 12. Testing Unavailable Dependencies at Startup

Dependencies may be unreachable when an application boots. Distinguish:

- **Invalid configuration:** malformed URL, non-positive timeout, missing credential reference. Detect early and generally fail startup.
- **Temporarily unavailable dependency:** database or API booting or under maintenance. App can do bounded retries or withhold readiness traffic until ready.
- **Optional dependency:** auxiliary feature unavailable does not prevent core functionality from running.

Never make unbounded network calls inside constructors. Validate configuration during object construction and verify connectivity through startup checks/readiness probes with explicit timeouts and policies.

Tests should verify:

- Bad config fails startup with a helpful error.
- Unready mandatory dependencies keep readiness false or follow configured retry policy.
- Failing optional dependencies do not block core features.
- Once dependencies recover, readiness updates and normal serving resumes.
- Shutdown/cleanup still frees resources if startup fails partway.

## 13. Using Stub Servers and Fault Injection for Integration Tests

Unit-test fakes control caller logic, yet do not exercise HTTP clients, serialization, DNS, TLS, socket timeouts, or status-code mapping. Integration tests can use stub servers or test proxies to produce realistic responses.

Configurable scenarios:

- Return HTTP 200 with valid response.
- Return 4xx or 5xx.
- Delay response past timeout.
- Drop connection before sending body.
- Send malformed or truncated response bodies.
- Return 429 with `Retry-After`.
- Return success after the client already timed out to test late-response handling.

Network-level fault injection can simulate packet loss, latency, connection resets, or DNS failures. Run these scenarios only in test/staging environments or controlled scopes. Never inject network faults against real production dependencies without an operational plan and proper authorization.

## 14. Testing Recovery After Dependency Restoration

Systems must not only fail safely—they must recover cleanly. When a dependency comes back, avoid two extremes: continuing to reject every request after health returns, or sending a thundering herd of retries that knocks the dependency back down.

Recovery tests should verify:

- Circuit breakers transition from open to half-open and closed under proper conditions.
- Retry queues drain at bounded rates.
- Backoff/jitter prevent all consumers from retrying in lockstep.
- New requests succeed after dependency recovery.
- Previously unknown-outcome requests are safely reconciled or re-queried.
- Backlog replays create no duplicate side effects.
- Pools, permits, connections, and queues return to normal levels.

If the system uses dead-letter queues, test the redrive workflow: messages are validated, reprocessed under rate control, and permanent data errors are not silently bypassed.

## 15. Testing That Faults Do Not Affect Unrelated Features

This is a key check proving failure isolation. If recommendation slows down, checkout must still finish. If reporting fills its own pool, login or payment must not block on that pool.

A test can be structured as follows:

1. Use a fake recommendation dependency that holds calls pending.
2. Send product-page requests to saturate the recommendation bulkhead capacity.
3. Send checkout requests that do not depend on recommendation.
4. Verify checkout returns within deadline without waiting for recommendation.
5. Verify recommendation requests time out or fall back per policy.
6. Release the fake and verify resources return cleanly.

This test proves not only that fallback logic runs, but that resource boundaries genuinely isolate the two workloads.

## 16. Test Matrix for Dependency Failures

A matrix helps avoid testing only a few obvious cases:

| Dependency state | Expected outcome | Additional checks |
|---|---|---|
| Fast and successful | Normal flow completes | Correct outputs and side effects |
| Slow within deadline | Completes or uses fallback per threshold | Never breaches overall deadline |
| Slower than timeout | Caller ends cleanly | Resources released; late result does not corrupt state |
| Transient failure then success | Retries within bounds | Backoff, attempt count, and idempotency |
| Persistent failures | Circuit opens or fast-fails | No retry storm generated |
| Business error | Returns business outcome | Not retried like infrastructure error |
| Unreachable | Fails fast or readiness false | Accurate messages and metrics |
| Overloaded | Backpressure/rejection | Queues/pools stay bounded |
| Recovery | System returns to normal | Probes, backlog drain, and zero duplicate side effects |
| One dependency down, others healthy | Independent features continue | Bulkheads and isolated resources work |

Not every service needs every test at the same depth. Prioritize by criticality, side-effect irreversibility, SLOs, and failure impact.

## 17. Choosing the Right Test Level

| Test level | Used to verify | Good example |
|---|---|---|
| Unit test | Error classification, fallback, retry policy, and state logic | Fake gateway returning scripted timeout/5xx/4xx |
| Contract test | Adapters and implementations obey contract | Mapping provider errors to application errors |
| Integration test | HTTP client, serialization, timeouts, and real sockets in test env | Stub server delaying or resetting connections |
| Component test | Service plus resilience layer and resource pools | Circuit breaker, bulkhead, queue, and fallback together |
| Load/saturation test | System handles load and respects resource caps | Increasing concurrency until bulkhead rejects at capacity |
| Fault-injection/chaos test | Failure boundaries in realistic environments | Stopping a test dependency and observing other features |

Unit tests should make up the bulk because they are fast and deterministic. Integration and fault-injection tests are fewer, yet prove what fakes cannot—especially real networking and runtime configuration.

## 18. Avoiding Flaky Tests and Hollow Assertions

Common mistakes when testing dependency failures:

- Using long sleeps and expecting exact wall-clock timing, causing CI flakiness.
- Hitting the public internet or real external services in unit tests.
- Asserting only an exception without checking call counts, deadlines, state, and resource cleanup.
- Retry tests without deterministic jitter or clocks, yielding non-reproducible results.
- Testing fallbacks without verifying business-semantic correctness.
- Deeply mocking internal implementations instead of testing through ports/contracts.
- Running fault injection on shared environments without strict scope limits.
- Failing to reset fakes, clocks, circuit states, or queues between tests.

For reliable tests:

- Inject clocks, schedulers, and policies instead of hardcoding time.
- Use futures/latches or controllable stub servers instead of long sleeps.
- Assert contract-observable outcomes.
- Clean up resources in `finally`/lifecycle hooks.
- Separate fast unit tests from integration tests needing containers or sockets.
- Set test execution timeouts so hanging bugs do not stall the entire pipeline.

## 19. Comprehensive Example: Checkout When Inventory Is Slow or Unavailable

Suppose checkout must confirm inventory before capturing payment. Policy:

- Inventory responds within deadline and confirms reservation: proceed to payment.
- Inventory reports insufficient stock: return business outcome, no retry.
- Inventory temporarily unavailable: retry up to budget; if still failing, return unable-to-confirm status.
- Timeout after sending reservation request: reuse the same idempotency key or look up reservation to avoid double-reserving.
- Recommendation fails: omit recommendations; do not impact checkout.

Tests must verify each branch and final order state. In particular, never capture payment without a valid reservation result; likewise, never assume a reservation failed merely because its response timed out.

```mermaid
flowchart TD
    Start[Checkout request] --> Inv[Call Inventory with deadline]
    Inv -->|Reserved| Pay[Continue payment]
    Inv -->|Insufficient stock| Reject[Return business rejection]
    Inv -->|Transient failure| Retry{Retry budget left?}
    Retry -->|Yes| Inv
    Retry -->|No| Pending[Return unavailable / pending]
    Inv -->|Timeout unknown| Reconcile[Lookup by idempotency key]
    Reconcile --> Pay
    Reconcile --> Pending
```

In tests, use a fake inventory producing scripted sequences, a fake payment verifying payment is called only after reservation confirmation, and inspect final order state across every scenario. For the HTTP adapter, add integration tests verifying real timeouts and status-code mappings.

## 20. Process for Building a Dependency Failure Test Suite

When a component depends on an API, database, broker, or other service, follow these steps:

1. **Identify dependencies and contracts.** List success outcomes, business errors, transient errors, timeouts, and unknown states.
2. **Identify failure impact.** Which resources does the caller hold, which side effects may have occurred, and which unrelated features must continue?
3. **Create test seams.** Inject ports/clients; prepare fakes able to control outcomes, latency, and call counts.
4. **Test timeouts/deadlines.** Verify time bounds, cancellation, and cleanup.
5. **Test retries/idempotency.** Verify which errors retry, attempt caps, backoff, and absence of duplicate side effects.
6. **Test circuits/bulkheads/backpressure.** Verify calls stop when warranted and other workloads retain resources.
7. **Test fallbacks and business state.** Never report fake success or lose unknown states.
8. **Test recovery.** Once the dependency returns, circuits, queues, and new requests normalize.
9. **Test adapters with stubs/fault injection.** Verify real HTTP, serialization, network timeouts, and errors.
10. **Correlate with operations.** Match test scenarios against latency, retry, saturation, circuit state, and consumer lag metrics.

Prioritize tests for dependencies with major impact, hard-to-reverse side effects, or critical-path roles. For auxiliary features, prove faults are skipped or degraded gracefully. For mandatory features, prove the system halts safely and can recover.

## Summary

Testing slow, failing, or unavailable dependencies must verify the behavior of the entire collaboration boundary, not merely assert a single exception. Use dependency injection to swap implementations with controllable fakes, testing timeouts/deadlines, error classification, bounded retries, idempotency, circuit breakers, bulkheads, backpressure, and fallbacks. Check business state, side effects, released resources, unrelated features, and recovery capability. Unit tests should control clocks and futures rather than relying on sleeps; integration tests use stub servers or fault injection to verify real clients and networking in controlled environments. A thorough test suite proves dependency faults stay inside the designed failure boundary and the system safely resumes normal operation when the dependency recovers.
