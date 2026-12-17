# Testing Completion, Failure, and Cancellation of Asynchronous Tasks

Asynchronous tasks are often queued or executed on an executor so the caller does not have to wait for the entire job to finish. The caller may receive a `Future`, `CompletionStage`, job ID, or message acknowledgment before the final result is ready. Therefore, testing cannot stop at the question "did the method return the right value?". We also need to confirm that the task transitions states properly, errors preserve their semantics, cancellation requests follow the contract, and resources are released.

In Test-Driven Development (TDD), describe the task lifecycle with observable states and write tests for each significant transition. A good test distinguishes successful completion, failure, cancellation before execution, and cancellation while running. It also tests race scenarios such as a task completing right as the caller sends a cancellation request.

Examples in this article use Java and JUnit 5. The principles apply to worker queues, background jobs, `CompletableFuture`, scheduled tasks, and message consumers.

## 1. Defining What It Means for a Task to Complete

An asynchronous task can have several distinct milestones:

- **Accepted:** the system has received the request and assigned an identifier.
- **Scheduled:** the task has been placed onto an executor or queue.
- **Started:** a worker has picked up the task and begun processing.
- **Processing finished:** the main logic has produced a result or an error.
- **Result persisted:** the status and result have been saved with appropriate durability.
- **Message acknowledged:** the broker or caller is notified that the work was handled per the contract.

These milestones are not synonymous. For instance, an API returning `202 Accepted` only confirms the request was accepted; it does not mean the report is finished. A `CompletableFuture` completing in memory does not prove the result was durably saved across a process restart either.

Before writing tests, define precisely what counts as `COMPLETED`. For a pure computation task, completion may mean the future holds a value. For a data-writing job, completion may only be published after the database transaction commits. For a message consumer, define the relationship between business commit and ACK.

## 2. Modeling the Lifecycle with Explicit States

A common model includes:

| State | Meaning | Is terminal state? |
|---|---|---|
| `QUEUED` | Accepted and waiting for a worker. | No |
| `RUNNING` | Worker is executing. | No |
| `CANCEL_REQUESTED` | Cancellation requested, worker has not yet confirmed stopping. | No |
| `SUCCEEDED` | Work finished with a successful outcome. | Yes |
| `FAILED` | Work ended due to an error. | Yes |
| `CANCELLED` | Cancellation confirmed per the contract. | Yes |

Illustrative state transition diagram:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker picks up task
    QUEUED --> CANCELLED: cancelled before running
    RUNNING --> SUCCEEDED: successful result
    RUNNING --> FAILED: unrecoverable error
    RUNNING --> CANCEL_REQUESTED: caller requests cancellation
    CANCEL_REQUESTED --> CANCELLED: worker stops and confirms
    CANCEL_REQUESTED --> SUCCEEDED: completion wins the race
    CANCEL_REQUESTED --> FAILED: error occurs before stopping
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Final state transitions must be clearly defined. If a cancellation request arrives right as the task has finished, the system may keep `SUCCEEDED` and return the existing result. If the worker received the cancellation request but is still cleaning up, the state should remain `CANCEL_REQUESTED` until stopping is confirmed. Do not publish `CANCELLED` merely because the API received a cancel command.

A task already in a terminal state should not transition back to `RUNNING` or to another terminal state. To run again, create a new execution or a new attempt according to the chosen model.

## 3. Distinguishing Completion, Failure, and Cancellation

These three outcomes carry different meanings, and callers may need to handle them differently:

| Outcome | Meaning | Example response to caller |
|---|---|---|
| `SUCCEEDED` | Task completed per contract with a result. | Return result, resource ID, or download link. |
| `FAILED` | Task stopped due to an error. | Return stable error code, retryability info, or support prompt. |
| `CANCELLED` | Task stopped on cancel request without continuing side effects in the defined scope. | Return cancelled status, optionally with timestamp and reason. |

Do not represent every unsuccessful outcome with a `null` value. `null` does not tell whether the task was cancelled, failed at a provider, had invalid input, or is not ready yet. Use explicit states or result types so callers do not have to guess.

Failures must also be classified. Invalid input is usually a terminal error; transient connection errors may be retried; programming bugs such as invariant violations usually need reporting and investigation. Do not automatically turn every `FAILED` into infinite retries.

## 4. Cancellation Contracts Must Specify What Is Guaranteed

Task cancellation does not always mean stopping instantaneously. When a caller requests cancellation, the system needs to know:

- Is the task still queued, or is it already running?
- Can the worker observe the cancellation request?
- At which points can the work stop safely?
- Which side effects have already occurred, and is compensation required?
- Does the API return "cancellation requested" or "cancelled"?
- If the task finishes concurrently with a cancel request, which outcome wins?
- Can work be partially cancelled, or only as a whole?

A `cancel()` API may only confirm that the request was submitted. For long-running jobs, callers should query status to see whether the worker has stopped. If the work already submitted a payment or emitted an irrevocable message, `CANCELLED` should not be used to hide completed side effects. A compensating state like `COMPENSATION_REQUIRED` or a distinct business outcome may be necessary.

## 5. Testing Successful `CompletableFuture` Completion

`CompletableFuture` lets you build an asynchronous pipeline and observe the outcome upon completion. Tests should not use `Thread.sleep` to guess when work finishes. For logic under test, use a controllable executor to decide when the runnable executes.

A simple `ManualExecutor` holds tasks in a queue until the test calls `runNext()`:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    void runNext() {
        Runnable task = tasks.remove();
        task.run();
    }

    int queuedTaskCount() {
        return tasks.size();
    }
}
```

Tests can verify that the future is not done before the executor runs and holds the result after the runnable executes:

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AsyncCalculationTest {

    @Test
    void completesWithValueAfterExecutorRunsTask() {
        ManualExecutor executor = new ManualExecutor();

        CompletableFuture<String> result = CompletableFuture.supplyAsync(
            () -> "report-ready",
            executor
        );

        assertFalse(result.isDone());
        assertEquals(1, executor.queuedTaskCount());

        executor.runNext();

        assertTrue(result.isDone());
        assertEquals("report-ready", result.join());
    }
}
```

The test executor runs work synchronously on demand while preserving the boundary between "scheduled" and "executed". This allows checking order and state without depending on CPU speed or arbitrary wait times.

For an integration test that must exercise real threads, use `CountDownLatch`, `Future.get(timeout, unit)`, or another synchronization mechanism with a finite timeout. Never let a test wait indefinitely.

## 6. Testing `CompletableFuture` Failures

When a supplier throws an exception, `CompletableFuture` completes exceptionally. Calling `join()` throws `CompletionException`, whereas `get()` normally throws `ExecutionException` with the root cause in `getCause()`.

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AsyncFailureTest {

    @Test
    void preservesCauseWhenTaskFails() {
        ManualExecutor executor = new ManualExecutor();
        CompletableFuture<String> result = CompletableFuture.supplyAsync(
            () -> {
                throw new IllegalStateException("source unavailable");
            },
            executor
        );

        executor.runNext();

        CompletionException error = assertThrows(
            CompletionException.class,
            result::join
        );
        assertEquals(IllegalStateException.class, error.getCause().getClass());
        assertEquals("source unavailable", error.getCause().getMessage());
    }
}
```

The test inspects the exception type and cause rather than merely confirming some arbitrary exception occurred. If callers need to handle a domain error, the adapter or use case can translate infrastructure exceptions into stable error types before completing the future.

Avoid using `exceptionally(error -> null)` just to make a pipeline error-free. That turns a failure into a fake success with `null`, leaving callers unable to distinguish missing data from a processing failure. If recovery is intended, return a meaningful fallback value or a result type that makes the status explicit.

## 7. Understanding `handle`, `exceptionally`, and `whenComplete`

`CompletableFuture` stages have distinct semantics:

- `thenApply` runs when the previous stage succeeds and transforms the value.
- `thenCompose` chains another asynchronous operation, avoiding nested futures.
- `exceptionally` recovers from an error by providing a fallback value.
- `handle` receives either the value or the error and produces a new result.
- `whenComplete` observes the result or error for recording/logging; it normally preserves the previous outcome if the callback itself does not throw.

Example testing a transformation stage:

```java
@Test
void mapsSuccessfulValueToSummary() {
    ManualExecutor executor = new ManualExecutor();
    CompletableFuture<Integer> count = CompletableFuture.supplyAsync(
        () -> 3,
        executor
    );
    CompletableFuture<String> summary = count.thenApply(
        value -> "processed=" + value
    );

    executor.runNext();

    assertEquals("processed=3", summary.join());
}
```

Tests should pay attention to which stage runs on which executor. Methods without the `Async` suffix may run callbacks on the thread completing the preceding stage or on the calling thread if already complete. With `thenApplyAsync`, you can specify an explicit executor to avoid relying on the common pool and keep tests controllable.

If using `handle` to convert errors into values, define which errors are recoverable and which must keep propagating. Do not swallow unexpected errors just so the caller receives a generic status string.

## 8. Distinguishing Cancelling a Future from Stopping Running Work

This is an important distinction in Java:

- `CompletableFuture.cancel(...)` transitions the future to the cancelled state per the `CompletableFuture` contract. Its `mayInterruptIfRunning` parameter does not interrupt a running computation; it does not guarantee an already-started supplier will stop.
- `Future.cancel(true)` on a task returned by `ExecutorService.submit` can request an interrupt on the executing thread. The task must cooperate by responding to interrupts or checking the interrupt flag.
- Even when an interrupt is delivered successfully, not every library or I/O operation stops immediately. Timeouts, dedicated cancel APIs, or resource-closing mechanisms may be needed.

Thus, testing `future.isCancelled()` only proves the future was marked cancelled. It does not prove background code stopped, stopped writing data, or released resources.

## 9. Testing the Cancellation State of a Standalone Future

For a manually created `CompletableFuture`, you can test the cancellation contract of the future itself:

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FutureCancellationTest {

    @Test
    void marksFutureCancelledAndRejectsJoin() {
        CompletableFuture<String> result = new CompletableFuture<>();

        assertTrue(result.cancel(false));

        assertTrue(result.isCancelled());
        assertThrows(CancellationException.class, result::join);
    }
}
```

This test does not run a worker. It only checks the future's state and what callers observe when reading a cancelled future. To test that work actually stops, write a separate test with an executor and a task that responds to interrupts.

## 10. Cancelling Running Tasks via Controlled Interruption

A task submitted via `ExecutorService.submit` returns a `Future`. Calling `cancel(true)` requests that the executor interrupt the executing thread if the task is running. The task must honor interruption and clean up resources in `finally`.

Example of a cooperative cancellable task:

```java
void processUntilInterrupted() {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            processOneChunk();
        }
    } finally {
        releaseResources();
    }
}
```

If a method calls an API that throws `InterruptedException`, it should usually propagate the exception so the orchestration layer handles it. If it cannot propagate, restore the interrupt flag via `Thread.currentThread().interrupt()` before exiting. Do not catch `InterruptedException` and continue looping as if no cancellation was requested.

An integration test can use latches to confirm the task started, issue cancel, and wait for cleanup to complete:

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertTrue;

class InterruptibleTaskTest {

    @Test
    void cancellationInterruptsWorkerAndRunsCleanup() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch stopped = new CountDownLatch(1);

        try {
            Future<?> task = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                } finally {
                    stopped.countDown();
                }
            });

            assertTrue(started.await(2, TimeUnit.SECONDS));
            assertTrue(task.cancel(true));
            assertTrue(stopped.await(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

The timeouts here are bounds to prevent the test from hanging indefinitely, not fixed waits to guess whether the task ran. The latches precisely verify the start and stop milestones. In larger suites, a shared timeout helper suited to CI run times can be used.

`Future.cancel(true)` may mark the future cancelled before the worker finishes cleanup. Therefore, the test awaits `stopped` to confirm cleanup ran. This is the difference between "cancellation accepted" and "task stopped".

## 11. Cancelling a Task While It Is Still Queued

If a task has not started yet, cancellation is usually simpler: the executor can drop the task from the queue or ensure the runnable skips its body. However, you must determine whether the task has already been dequeued by a worker.

Tests should distinguish:

- Cancelling while `QUEUED`: body does not run and produces no side effects.
- Cancelling while `RUNNING`: worker receives the signal and stops at a cooperative checkpoint.
- Cancelling after `SUCCEEDED`: does not alter the completed result.
- Cancelling after `FAILED`: does not turn an already-occurred failure into `CANCELLED`.

A fake executor can hold runnables in a queue to test the not-yet-run case. The test calls the cancel API before `runNext()` and verifies the runnable causes no side effects. If the orchestration layer cannot remove a runnable from the queue, it must check status before starting and skip cancelled work.

Do not assume `cancel(true)` always removes the item from every executor's queue. Behavior depends on the executor implementation and task wrapper. Verify the contract of the abstraction your application uses.

## 12. Handling the Race Between Completion and Cancellation

A tricky scenario occurs when a task finishes almost simultaneously with a cancellation request. Both paths may attempt to transition the state:

1. Worker computes the result and prepares to record `SUCCEEDED`.
2. Caller sends a cancellation request.
3. Worker writes the result while the cancel thread updates `CANCEL_REQUESTED`.

Without an atomic rule, the system could return `CANCELLED` to the caller even though the result was saved or side effects happened. Or the state could be overwritten from `SUCCEEDED` to `CANCELLED`.

Define an atomic state transition, such as compare-and-set or a conditional transaction:

- Only one party may transition from a non-terminal state to a terminal state.
- If the worker commits `SUCCEEDED` first, a subsequent cancellation request does not change the outcome.
- If the cancellation request is recorded first, the worker checks the signal at a safe point and stops; if the work still completes before it can stop, the contract must specify which outcome wins.
- Do not overwrite an already-confirmed terminal state.

Race tests should control ordering with latches/barriers or a fake state store, not rely on `sleep`. Check the final state, saved result, and side-effect count. Do not assert only that calling `cancel()` returns `true`.

## 13. Timeouts Differ from Cancellation

A timeout means a wait deadline expired. It does not automatically prove work has stopped. The caller may stop waiting while the worker continues running.

In Java 9 and above, `CompletableFuture` provides APIs such as:

- `orTimeout(timeout, unit)`: completes the future exceptionally with `TimeoutException` if not completed within the specified duration.
- `completeOnTimeout(value, timeout, unit)`: completes the future with a fallback value if the deadline expires.

These APIs control the future's state; they do not guarantee stopping the background computation. If work must stop, there must be a separate cancellation mechanism for the worker or outbound request.

For example, `completeOnTimeout("fallback", 1, SECONDS)` can give the caller a fallback value while the computation continues and later finishes pointlessly. If the computation has side effects, design cancellation or deadline checks inside the worker to prevent unintended continued execution.

Timeout tests should use a controllable clock or scheduler when testing timing policies. For real integration tests, use finite timeouts as safety bounds and avoid relying on fixed sleep intervals.

## 14. Do Not Swallow Errors and Do Not Confuse Errors with Cancellation

An error is the outcome of a failed execution; cancellation is a decision or request to stop. They can happen close together, but should not be conflated.

Errors typically requiring classification:

- Business errors: invalid data or unmet preconditions.
- Transient infrastructure errors: timeouts, dropped connections, or unavailable services.
- Non-retryable errors: permission denied, invalid schema, or missing configuration.
- Programming errors: violated invariants or worker bugs.
- Cancellation: task stops per cancellation request and defined policy.

If a worker receives `InterruptedException`, do not automatically record `FAILED` if the contract defines it as cancellation. Conversely, do not turn every exception into `CANCELLED` merely because the task's cancel flag is set. A genuine error might have occurred before the worker could process the cancellation request.

Preserve the cause when propagating errors across layers. When using `CompletableFuture.join()`, unwrap `CompletionException` at boundaries if callers expect the original exception type. When using `Future.get()`, inspect `ExecutionException.getCause()`. Avoid logging the same exception at every layer if it duplicates logs and obscures which layer is responsible for handling it.

## 15. Testing Cleanup on Success, Failure, or Cancellation

Asynchronous tasks often hold resources such as streams, file handles, database connections, semaphores, locks, or temporary files. Cleanup must happen on every exit path.

Example:

```java
void processFile(Path path) throws IOException {
    try (var input = Files.newInputStream(path)) {
        processChunks(input);
    } finally {
        releaseWorkerSlot();
    }
}
```

Tests should verify that the slot is returned after success, exceptions, and interruptions. You can use a fake resource counting `close()` calls or a latch signaling cleanup completion. Do not only check that the future finished; a task can report an error while still leaking a lock or worker slot.

For shared resources, cleanup requires clear ownership. A task should only close resources it opened or was delegated to close. Do not allow cancelling a single task to close an application-wide connection pool or shared executor.

## 16. Testing Retries and Execution Attempts

A failed task may be retried. In that case, distinguish a logical job from individual execution attempts:

| Concept | Meaning |
|---|---|
| Job ID | Business work identifier across multiple attempts. |
| Attempt number | Number of times a worker has tried executing the job. |
| Idempotency key | Identifies a side effect needing duplicate protection. |
| Final status | Final outcome of the job according to the retry policy. |

Tests should confirm that retries only happen for eligible errors, attempt counts do not exceed limits, and side effects are not duplicated. For instance, if the first request to a provider times out while the provider might already have processed it, the retry must reuse the same idempotency key. Do not create a new payment merely because the previous attempt did not receive a response.

If a job has been cancelled, do not continue automatic retries unless the contract defines a separate resume operation. A `CANCELLED` status should not be treated by a scheduler as `FAILED_RETRYABLE`.

## 17. Testing Durable Jobs Across Queues and Databases

For background jobs that survive restarts, in-memory state is insufficient. Systems usually persist job records with ID, state, attempt, start/end timestamps, result or error, and cancellation info.

Integration tests should verify:

- When a job is accepted, a record is created per the contract.
- Workers claim jobs via an atomic operation so two workers do not process the same job outside policy.
- Results and `SUCCEEDED` status are committed consistently.
- Errors are saved with enough type and detail for callers to investigate.
- Cancellation requests are persisted durably and observable by running workers.
- Restarted workers can recover in-flight jobs according to lease/visibility timeout policies.
- Messages are ACKed only after necessary business changes have been durably persisted.

If the database commits successfully but the ACK is lost, the message may be redelivered. Consumers must deduplicate by message ID or job ID. If ACK happens before commit, the job can be lost if the process crashes. The order of commit and ACK is part of the asynchronous processing contract.

## 18. Using Test Doubles in the Right Places

Test doubles help control dependencies that are hard to manage in tests:

| Dependency | Suitable test double or technique | What to verify |
|---|---|---|
| Executor | `ManualExecutor` or test executor | Task is queued and runs at the right moment. |
| Clock | `Clock.fixed` or controllable clock | Deadlines and start/finish timestamps. |
| State repository | Fake repository | State transitions and results are stored properly. |
| Queue/broker | Fake queue for unit tests; test broker for integration | ACK, redelivery, ordering, and deduplication. |
| External API | Stub HTTP server | Errors, timeouts, slow responses, and provider results. |
| Cancellation signal | Controllable token or latch | Worker responds to cancellation at a safe checkpoint. |

Do not mock `CompletableFuture` to simulate all its behaviors. Whenever possible, use a real manually completed future or a controllable executor. Likewise, do not use an in-memory fake queue in unit tests to conclude a real broker has identical semantics; integration tests with a real broker are required when ACK, redelivery, or visibility timeouts are significant risks.

## 19. Avoiding Flaky Asynchronous Tests

The following patterns frequently make tests unstable:

- Using `Thread.sleep(100)` and assuming the worker has finished.
- Waiting on futures with `get()` without a timeout.
- Using shared thread pools without cleaning up after tests.
- Sharing mutable variables across tests without synchronization.
- Asserting state right after submit without any mechanism confirming the worker has started.
- Catching exceptions and ignoring them to keep the suite green.
- Setting timeouts too tight for CI or too long so failures take minutes to surface.
- Failing to distinguish between future completion and worker cleanup completion.

Prefer `CountDownLatch`, `CyclicBarrier`, `Phaser`, manually completed `CompletableFuture`, or controllable executors. When a timeout is needed, choose a bound wide enough for CI environments and keep it as a safety escape hatch rather than the primary synchronization mechanism.

## 20. TDD Workflow for Asynchronous Task Lifecycles

A task can be developed in the following order:

1. **Define states:** state initial state, running state, and terminal outcomes clearly.
2. **Write success test:** task completes and returns the right result.
3. **Write failure test:** exception preserves cause and status is `FAILED`.
4. **Write cancel-before-run test:** task body produces no side effects.
5. **Write cancel-while-running test:** worker receives signal, stops cooperatively, and cleanup finishes.
6. **Write race test:** concurrent completion and cancellation produce only one valid final state.
7. **Write timeout test:** caller receives a timeout result while the system does not assume the worker stopped unless a cancellation mechanism exists.
8. **Write retry and recovery tests:** attempts, states, and idempotency follow the contract.
9. **Minimal implementation:** use an appropriate executor, future, and state store.
10. **Refactor:** extract state transition, retry, and cancellation policies when they have distinct responsibilities.
11. **Integration verification:** verify queues, databases, ACKs, and cleanup on real infrastructure.

```mermaid
flowchart TD
    A[Define lifecycle contract] --> B[Success test: RED]
    B --> C[Implement and verify SUCCEEDED]
    C --> D[Exception test: RED]
    D --> E[Implement FAILED and preserve cause]
    E --> F[Cancel before and during execution tests]
    F --> G[Implement cooperative cancellation]
    G --> H[Race, timeout, and cleanup tests]
    H --> I[Refactor state transitions]
    I --> J[Queue/database integration tests]
```

## 21. Common Mistakes When Testing Completion, Failure, and Cancellation

- **Treating accepted as completed:** API returns `202` but caller assumes the result is ready.
- **Asserting only `Future.isCancelled()`:** fails to confirm the worker actually stopped or finished cleanup.
- **Assuming `CompletableFuture.cancel(true)` interrupts threads:** background computation may keep running.
- **Swallowing `InterruptedException`:** worker does not respond to cancellation requests.
- **Conflating failure with cancellation:** caller cannot tell whether work failed or stopped on request.
- **Overwriting terminal state:** race between worker and caller flips `SUCCEEDED` to `CANCELLED`.
- **Using `Thread.sleep` for synchronization:** tests depend on machine load and thread scheduling.
- **Waiting without bounds:** tests can hang CI indefinitely.
- **Retrying cancelled jobs:** scheduler restarts work unintentionally.
- **ACKing before committing:** messages can be lost even though business changes were never saved.
- **Failing to deduplicate after redelivery:** the same side effect happens multiple times.
- **Missing cleanup on failure or cancellation:** threads, streams, locks, or worker slots leak.

## 22. Asynchronous Test Review Checklist

Before finishing, check:

- [ ] Do `QUEUED`, `RUNNING`, and terminal states have clear meanings?
- [ ] Is `COMPLETED` published at the right milestone per contract, e.g., after commit?
- [ ] Do tests cover success, exceptions, and cancellation before execution?
- [ ] Is cancellation while running tested with synchronization signals and verified cleanup?
- [ ] Is cancelling a future distinguished from stopping background computation?
- [ ] Is `InterruptedException` handled properly with the interrupt flag preserved?
- [ ] Do races among complete, fail, and cancel result in a single valid final state?
- [ ] Are timeouts distinguished from cancellation?
- [ ] Do errors preserve their cause and classify retryability?
- [ ] Are retries bounded and free of duplicate side effects?
- [ ] Do queue ACKs occur only after business results are persisted per contract?
- [ ] Are executors, threads, streams, locks, and resources cleaned up along every exit path?
- [ ] Do tests use latches, barriers, or controllable executors instead of `Thread.sleep`?
- [ ] Do all wait operations have finite timeouts to prevent hanging the suite?

Testing asynchronous tasks requires verifying the entire lifecycle rather than only the final result of a future. Clarify completion milestones, distinguish failures from cancellations, design cooperative cancellation, and protect state transitions against races. When tests control executors and synchronize with latches or barriers, teams can verify hard-to-reproduce scenarios reliably. TDD then helps build background tasks with dependable outcomes, transparent error handling, and properly scoped stopping when callers request it.
