# Wait Time Limits and Cancellation Mechanisms

A component that depends on a database, network service, message broker, or background task can become slow, hang, or stop responding. If the caller waits indefinitely, threads, connections, memory, and processing slots can remain occupied until the system can no longer serve new requests. A fault in one dependency then spreads to other components even when those components are healthy.

A **timeout** sets a limit on how long an operation is allowed to wait. **Cancellation** propagates a signal telling work that it is no longer needed and should stop safely. These two mechanisms work together to bound resource hold times, reduce cascading effects, and isolate faults from slow dependencies.

In loose coupling design, timeouts and cancellation must be reflected in collaboration contracts, propagated across boundaries, and tied to resource lifecycles. Callers need to know how long an operation may take, what a timeout outcome means, and whether cancellation actually stops work on the remote side or merely stops waiting on the caller side.

After this lesson, learners can distinguish timeouts from cancellation, configure deadlines and timeouts at wait points, propagate time budgets across multiple components, implement cooperative cancellation, handle resources and safe retries, and test behavior when dependencies are slow or unresponsive.

## 1. Why Unbounded Waiting Propagates Faults

Suppose an API receives an order request and sequentially calls inventory, payment, and shipping. If the inventory service hangs, the request holds a thread and may hold connections or intermediate data while waiting. As request volume grows, worker threads are exhausted. Requests unrelated to inventory must also wait because the server has run out of workers.

A chain reaction can unfold:

1. A dependency responds slowly or stops responding.
2. Callers hold threads, connections, or processing slots longer than expected.
3. Request queues grow and latency spreads to other requests.
4. Retries from clients or other services increase load on the failing dependency.
5. Pools exhaust, timeouts appear across multiple layers, and the failure spreads.

This is a form of *cascading failure*. Timeouts bound wait time at each boundary; cancellation helps stop unnecessary work and release resources. Bulkheads, concurrency limits, and circuit breakers can supplement isolation, but they do not replace timeouts and cancellation.

## 2. Distinguishing Timeouts, Deadlines, and Cancellation

These three concepts are related but carry distinct meanings:

- **Timeout:** the maximum duration an operation is allowed to wait or run before the system treats it as overdue. Timeouts are typically configured at a specific boundary, such as an HTTP connection or database query.
- **Deadline:** the final point in time at which the entire piece of work still has value. A deadline can be propagated across multiple components so each step uses the remaining time budget.
- **Cancellation:** a signal asking work to stop because the caller no longer needs the result, the deadline has expired, the user cancelled, the request was aborted, or the application is shutting down.

For example, a request has an overall deadline of 2 seconds. It spends 200 ms acquiring a connection, 500 ms calling the customer service, and leaves the rest for business processing. If each step independently sets a 2-second timeout, total time can far exceed 2 seconds. Propagating the deadline or remaining budget lets downstream steps know how much time actually remains.

A timeout is a time limit; cancellation is a mechanism to notify and request stopping. When a timeout fires, the runtime or library may emit a cancellation signal, but that does not guarantee all underlying work stops immediately.

## 3. Setting Timeouts at Every Potential Wait Point

A system has many distinct wait points. Setting a timeout only on an HTTP client is insufficient if a request also waits on a connection pool, lock, or database.

| Wait point | Timeout to consider | What to control |
|---|---|---|
| Acquiring connection from pool | Pool acquisition timeout | Prevent requests from queueing forever when pool is exhausted |
| Establishing TCP/TLS connection | Connect timeout | Bound network handshake time |
| Waiting for HTTP response | Request/response timeout | Bound time to receive response per client contract |
| Reading streaming data | Read/idle timeout | Detect stalled streams making no progress |
| Database query | Query/statement timeout | Limit long-running queries |
| Waiting on lock | Lock acquisition timeout | Avoid holding a worker while waiting on a lock |
| Waiting on queue or future | Poll/join timeout | Never wait indefinitely on another task |
| Multi-step business operation | Overall deadline | Bound total duration of the entire use case |

Timeouts must reflect operation characteristics and system SLOs. Setting them too short rejects normal operations; setting them too long holds resources when dependencies fail. Measure actual latency, high percentiles, and caller budgets to select appropriate values.

## 4. Propagating Deadlines Instead of Resetting Timeouts at Each Layer

If each service sets its own timeout without accounting for time already spent, a request can stretch to the sum of timeouts across every layer. Deadlines bound end-to-end duration.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    C->>A: Request (deadline 2s)
    A->>O: Command (1.8s remaining)
    O->>I: Reserve (1.2s remaining)
    I-->>O: Result
    O->>P: Charge (0.7s remaining)
    P-->>O: Result or timeout
    O-->>A: Result within deadline
    A-->>C: Response
```

The diagram illustrates a decreasing time budget across steps. Real timing must account for queueing, serialization, network overhead, and internal processing.

A component should:

1. Receive the deadline or remaining budget from the caller.
2. Compute remaining time before starting any potentially blocking operation.
3. Refuse to start a new step if the budget is exhausted or insufficient for that step.
4. Propagate remaining budget downstream instead of granting the full initial timeout again.
5. Reserve part of the budget for cleanup and returning a result if needed.

Within a single process, use a monotonic clock to measure elapsed time, since system wall clocks can jump or be adjusted. When propagating deadlines across machines, use a protocol format with clear conventions for clocks and skew; another option is passing remaining duration and subtracting processing time at each hop. Never assume wall clocks across machines are perfectly synchronized.

## 5. Java Example: Overall Deadline and HTTP Timeout

The following example uses `System.nanoTime()` to track remaining time inside one process. This is a monotonic value, not a timestamp to send directly across machines.

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    Duration remaining() {
        long nanos = endNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new DeadlineExceededException();
        }
        return Duration.ofNanos(nanos);
    }

    long remainingNanos() {
        return remaining().toNanos();
    }
}
```

An HTTP adapter can use the remaining budget:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(deadline.remaining())
    .GET()
    .build();

HttpResponse<String> response = httpClient.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
```

`HttpClient` also supports `connectTimeout` in client configuration. Connect timeout and request timeout control different phases; both must be chosen within the overall budget. If using asynchronous APIs, callers can stop waiting when the deadline expires, but you must check the HTTP client's cancellation contract to know whether the underlying I/O operation is actually aborted.

## 6. Cancellation Is Cooperative, Not Forceful Magic

Many runtimes use *cooperative cancellation*. A task receives a token or interruption signal, checks the signal at suitable points, and stops proactively.

```mermaid
flowchart TD
    A[Caller starts work] --> B[Pass cancellation token]
    B --> C[Execute processing step]
    C --> D{Cancelled or deadline expired?}
    D -- No --> E[Continue to next step]
    E --> C
    D -- Yes --> F[Stop accepting new work]
    F --> G[Clean up resources]
    G --> H[Return cancelled/timeout status]
```

Cooperative cancellation has several characteristics:

- It requires tasks to stop at points where the signal is checked or inside cancellation-aware APIs.
- It cannot automatically stop code running an infinite loop that never checks the signal.
- It must not skip cleanup or leave transactions in an indeterminate state.
- A network call already sent may still be processed by the server even if the client stopped waiting.
- Cancelling a `Future` or wrapper does not necessarily cancel the real work underneath; understand the specific library's semantics.

Therefore, cancellation must be designed end-to-end: the caller emits the signal, services pass it down, adapters translate it into cancellation mechanisms supported by dependencies, and each component releases resources it owns.

## 7. .NET Example: Propagating CancellationToken Across Layers

In .NET, `CancellationToken` is commonly passed from the request boundary through application services to repositories or HTTP clients.

```csharp
public sealed class OrderService
{
    private readonly InventoryClient inventory;

    public OrderService(InventoryClient inventory)
    {
        this.inventory = inventory;
    }

    public async Task<Reservation> ReserveAsync(
        ReserveCommand command,
        CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();

        return await inventory.ReserveAsync(
            command.Sku,
            command.Quantity,
            cancellationToken);
    }
}
```

The HTTP adapter passes the token down to the network API:

```csharp
public async Task<Reservation> ReserveAsync(
    string sku,
    int quantity,
    CancellationToken cancellationToken)
{
    using var response = await httpClient.PostAsJsonAsync(
        "/reservations",
        new { sku, quantity },
        cancellationToken);

    response.EnsureSuccessStatusCode();
    return await response.Content.ReadFromJsonAsync<Reservation>(
        cancellationToken: cancellationToken)
        ?? throw new InvalidOperationException("Empty response");
}
```

The token flows across abstractions rather than services creating unrelated tokens. When the caller cancels the request, token-aware operations can stop early and `using` still disposes the response.

## 8. Distinguishing System Timeouts from Caller Cancellation

Not every stop condition carries the same business meaning.

| Cause | Meaning | Typically appropriate behavior |
|---|---|---|
| Request deadline expired | System did not finish within budget | Return timeout error or unknown status; clean up and record metric |
| User clicked cancel | Caller no longer needs the result | Stop cancellable work, avoid automatic retries |
| Client disconnected | No channel left to return result | Cancel work that has no remaining value if contract allows |
| Application shutdown | Process is stopping | Stop accepting new work, complete or cancel tasks within grace period |
| Operator cancelled workflow | Operational decision | Record actor/reason, run compensation if business requires |
| Internal dependency timeout | A step failed to finish on time | Classify error, consider bounded retry and idempotency |

Explicitly classify `Timeout`, `CancelledByCaller`, `Shutdown`, and dependency errors. Collapsing them all into one generic error can cause the system to retry an operation the user intentionally cancelled or ignore a shutdown signal.

## 9. Example Distinguishing Timeout and Cancellation in .NET

A caller token can be linked with a dedicated timeout token to classify the cause:

```csharp
using var timeoutCts = new CancellationTokenSource(
    TimeSpan.FromSeconds(2));
using var linkedCts = CancellationTokenSource.CreateLinkedTokenSource(
    requestAborted,
    timeoutCts.Token);

try
{
    return await downstream.CallAsync(linkedCts.Token);
}
catch (OperationCanceledException) when (
    timeoutCts.IsCancellationRequested &&
    !requestAborted.IsCancellationRequested)
{
    throw new DownstreamTimeoutException();
}
```

This simplified example assumes `requestAborted` is the caller's token. If caller cancellation and timeout occur nearly simultaneously, the system must define classification precedence. In real code, preserve caller cancellation and avoid mechanically converting it into a timeout.

## 10. Cleanup When Timeouts or Cancellation Occur

Cancelling work does not mean skipping cleanup. Resources must be released according to defined ownership and lifecycles.

```java
try (InputStream input = openInput()) {
    while (true) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }
        int value = input.read();
        if (value == -1) {
            break;
        }
        process(value);
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new TaskCancelledException(ex);
}
```

`try-with-resources` guarantees the stream is closed whether the loop ends via EOF, exception, or cancellation. With Java thread interruption, code should restore the interrupt status when catching `InterruptedException` if not propagating it further; never silently swallow the signal.

For transactions, decide whether to roll back or commit based on business state. For locks, unlock inside `finally`. For subscriptions, unsubscribe. For background tasks, ensure cancelled tasks do not continue holding connections or emitting side effects.

## 11. Timeouts Do Not Prove Remote Work Did Not Happen

A timeout when calling a remote service usually produces an **unknown** outcome. The caller did not receive a response within the allotted time, yet the server may have processed and committed before the response was lost or delayed.

For example, a client sends a charge request. The payment service charges successfully, but the response times out. If the client sends a fresh request with a different transaction ID, the customer can be charged twice.

To handle this:

- Use an idempotency key or operation ID that stays stable across retries.
- Allow querying operation status by ID when the initial response is unclear.
- Design commands so repeated processing is safe.
- Retry only recoverable errors while time budget remains.
- If the outcome stays unknown, represent a `PENDING/UNKNOWN` state and provide a reconciliation workflow.

A timeout is the caller's wait limit, not proof that server-side side effects were rolled back.

## 12. Retries Must Fit Within the Deadline and Be Bounded

Retries can help overcome transient errors, but infinite or immediate retries increase load while a dependency is degraded.

A retry policy should specify:

1. Which error types are retryable, such as connection timeouts or transient service errors.
2. Which error types are non-retryable, such as invalid data or caller cancellation.
3. Maximum retry count and total time budget.
4. Exponential backoff and jitter to avoid synchronized retries across clients.
5. Idempotency or safeguards against duplicate side effects.
6. When to stop retrying once remaining deadline is insufficient for a new attempt.

Do not configure a 2-second per-attempt timeout and retry three times if the caller's overall deadline is also 2 seconds. Each attempt must use remaining budget; if insufficient, stop and return a timeout result.

User-initiated cancellation generally should not trigger retries. If an operation was already accepted for background execution and the caller merely stopped waiting, the contract must distinguish cancelling the wait from cancelling the business workflow itself.

## 13. Combining Timeouts with Bulkheads and Circuit Breakers

Timeouts limit how long a single operation waits. However, many operations can wait until their timeouts concurrently and exhaust resources before any timeout fires.

- **Bulkhead:** limits concurrent operations or isolates pools per dependency so one slow service cannot consume all application resources.
- **Circuit breaker:** temporarily stops calling a dependency when errors cross a threshold, giving the system time to recover and avoiding extra load.
- **Concurrency limit:** caps in-flight requests to a dependency.
- **Queue bound:** caps waiting work to prevent unbounded backlog growth.

These mechanisms complement timeouts and cancellation. A circuit breaker does not replace a timeout because an active call can still hang forever without a limit. A bulkhead also needs timeouts so slots are returned when operations make no progress.

## 14. Timeout and Cancellation Contracts Between Components

A good abstraction should specify how timeouts and cancellation apply. For example, a port may accept a deadline or token as parameters:

```java
interface InventoryPort {
    Reservation reserve(
        ReserveCommand command,
        Deadline deadline,
        CancellationSignal cancellation
    );
}
```

Not every system needs both parameters on every interface. A shared per-request context or framework-provided abstraction can be used. What matters is that dependencies capable of waiting receive appropriate bounds and stop signals, while consumers know what error types to expect and their cleanup responsibilities.

The contract should clarify:

- Which steps timeouts apply to and whether an overall deadline is propagated.
- Which error represents a timeout; whether remote outcomes can be unknown.
- Whether cancellation is propagated to the dependency and whether it is cooperative.
- Does the caller have authority to cancel side effects or only cancel waiting for the result?
- Which resources are cleaned up and who owns them?
- Are retries performed automatically, how many times at most, and what idempotency is required?

## 15. Testing Timeouts and Cancellation

Tests must verify outcomes as well as resource release and blast-radius containment.

1. **Single-dependency timeout:** use a fake or mock server that responds slower than the limit and verify the caller receives a timeout.
2. **Overall deadline:** simulate multiple steps to verify remaining budget decreases rather than resetting at each hop.
3. **Caller cancellation:** cancel a request and verify the token propagates to collaborators.
4. **Cooperative cancellation:** create a task that checks the token and verify it stops at a safe point.
5. **Cleanup:** verify streams, connections, locks, and subscriptions are released when timeouts/cancellation occur.
6. **Unknown remote outcome:** simulate the server committing while the response is lost; verify idempotency keys prevent duplicate side effects.
7. **Retry budget:** verify attempt counts are bounded and stop when the deadline expires.
8. **Bulkhead:** hold one dependency in a slow state and verify independent dependencies or pools keep serving.
9. **Shutdown:** verify the system stops accepting new work, cancels or awaits tasks within the grace period, and cleans up resources.

Avoid long fixed `sleep` calls in unit tests because they make tests slow and flaky. Prefer fake clocks, controllable futures, latches, simulated cancellation tokens, or test servers that actively delay/hold connections. Integration tests are where you verify real semantics of HTTP clients, database drivers, and brokers.

## 16. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Waiting indefinitely on dependencies | Threads and connections held, faults propagate | Set timeouts at every wait point that can hang |
| Each service resets the full timeout | Total time exceeds caller deadline | Propagate deadlines / remaining budget |
| Caller stops waiting without propagating cancellation | Downstream work keeps consuming resources | Propagate cancellation to adapters and supporting dependencies |
| Assuming timeout means server did not process | Retries can create duplicate side effects | Use idempotency keys and status queries |
| Swallowing interruption/cancellation | Tasks keep running when no longer needed | Preserve the signal and stop at a safe point |
| Cleanup skipped on cancellation | Leaked connections, streams, or locks | Bind cleanup to scopes/`finally` and ownership |
| Infinite or immediate retries | Overloads a failing dependency further | Bound retries, use backoff, jitter, and deadlines |
| Using one timeout for every operation type | Too short or too long in some layers | Budget per SLO and characteristics of each wait point |
| Not distinguishing caller cancellation from timeout | Semantically wrong error handling or retries | Classify cancellation causes explicitly |

## 17. Process for Designing Timeouts and Cancellation

When a use case depends on potentially blocking operations, follow these steps:

1. **Map the call chain.** Identify HTTP, database, queue, lock, future, and background tasks that can wait.
2. **Define SLOs and overall deadline.** Pick an end-to-end budget matching caller expectations.
3. **Allocate budget per step.** Track remaining time, including queueing and cleanup.
4. **Set timeouts at every boundary.** Connect, pool acquisition, request/read, query, lock, and future wait.
5. **Propagate cancellation.** Callers, services, adapters, and background tasks need a path to transmit stop signals.
6. **Define semantics.** Classify timeouts, caller cancels, shutdowns, and unknown remote outcomes.
7. **Protect side effects.** Use idempotency, operation IDs, and status queries when retries could repeat operations.
8. **Clean up resources.** Close or return leases, roll back/commit per rules, release locks, and unsubscribe.
9. **Isolate load.** Add bulkheads, concurrency limits, queue bounds, or circuit breakers when needed.
10. **Test and observe.** Monitor timeout rates, cancellation rates, latency, retries, pool saturation, and tasks still running after caller cancellation.

## 18. Self-Assessment Checklist

- Do all network, database, queue, lock, and future waits have appropriate timeouts?
- Is there an overall deadline for the use case with remaining budget propagated across layers?
- Are queueing and cleanup time accounted for in the deadline?
- Is cancellation propagated to collaborators and adapters?
- Do tasks check cancellation at safe points?
- Does cleanup execute on timeouts, exceptions, early returns, and shutdown?
- Does the contract distinguish caller cancellation from dependency timeouts?
- Can timeouts leave remote outcomes unknown, and are idempotency/status queries in place?
- Are retries bounded with backoff, jitter, and constrained by the deadline?
- Are bulkheads or concurrency limits present to prevent resource exhaustion?
- Do tests verify deadline propagation, cancellation, and cleanup?

## Conclusion

Timeouts bound how long a component is allowed to wait; deadlines cap the duration of the entire use case; cancellation propagates a stop request to work that is no longer needed. They must be designed together across collaboration boundaries: propagating remaining budgets, cancelling cooperatively, releasing resources, classifying errors, and protecting side effects when remote outcomes are unknown. Combining timeouts with bounded retries, idempotency, bulkheads, circuit breakers, and boundary tests keeps a slow dependency from consuming all resources or bringing down other components.
