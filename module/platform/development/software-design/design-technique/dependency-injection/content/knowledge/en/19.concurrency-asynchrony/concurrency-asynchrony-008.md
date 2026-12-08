# Keeping Resources Alive Long Enough While Closing on Time in Async Processing

## Learning objectives

After this lesson, you will be able to:

- Identify the **point of last use** of a resource when work moves to another thread or returns a `CompletionStage`.
- Explain why closing a resource as soon as the **method returns** can be premature, while forgetting to close it when work finishes causes leaks.
- Clearly separate **long-lived objects** (services, factories, shared executors/clients) from **short-lived resources** (sessions, streams, transaction handles) using constructor injection and a composition root.
- Choose between two patterns: **opening/closing inside the async task** and **closing after the operation's completion stage genuinely finishes**.
- Correctly interpret **completion, timeouts, cancellation, errors, and shutdown**, without confusing stopping waiting with stopping the task.
- Test resource lifecycles in plain Java using a **controllable executor** and fake factory, without relying on `Thread.sleep(...)`.

This lesson belongs to the **Concurrency and Asynchrony** chapter of the **Dependency Injection (DI)** and **Inversion of Control (IoC)** module. We continue separating *using* dependencies from *creating and wiring* them through constructor injection, composition root, scope, and lifecycle. Under async processing, it becomes even more critical that **the resource owner knows when the work using that resource truly finishes**.

## 1. Time boundaries shift under asynchrony

In synchronous code, `try-with-resources` usually marks the resource usage window accurately:

```java
// Synchronous conceptual example.
try (ReceiptSession session = factory.open("req-01")) {
    session.send("a@example.com", "Order paid");
} // send() has already returned; Java calls close() here.
```

If `send(...)` is synchronous and uses the session only during that call, closing right after `send(...)` fits. However, when work is **scheduled to run later**, the caller's `try` block can exit **before** the task even starts.

### Counterexample: closing immediately after scheduling

```java
// Wrong: condensed illustration, not a standalone Java file.
CompletionStage<Void> sendLater(ReceiptRequest request) {
    try (ReceiptSession session = factory.open(request.requestId)) {
        return CompletableFuture.runAsync(
                () -> session.send(request.recipient, request.message),
                executor);
    } // session.close() runs right as the future is RETURNED, without waiting for the task.
}
```

Suppose `executor` does not run the task immediately. The caller opens the session, queues the task, exits `try`, and **closes the session**. Moments later the worker calls `session.send(...)` on a closed object, triggering `IllegalStateException` or I/O errors.

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as Async service
    participant W as Worker thread
    participant R as ReceiptSession
    C->>S: sendLater(request)
    S->>R: factory.open()
    S->>W: schedule task
    S->>R: close() too early
    S-->>C: return future
    W->>R: send(...) later
    Note over W,R: Session already closed: error or invalid behavior
```

**The bug is not `try-with-resources` itself.** The bug is that **the lexical scope of the `try` block fails to cover the actual usage window**.

### Four milestones to distinguish

| Milestone | Meaning | Safe to close the resource yet? |
| --- | --- | --- |
| **Session created** | Factory returned a valid handle | No, if the task still needs the handle. |
| **Scheduled** | Executor accepted the task; caller may hold a future | **No**, because the task may not have started yet. |
| **Work using session finished** | No further read/write steps touch the session | Can close per ownership contract. |
| **Session closed** | Handle released or returned to pool per contract | The future returned to the caller may complete after this step. |

A completed future **does not automatically prove the resource was closed**, unless the contract and implementation explicitly ensure it. Conversely, when a caller stops waiting due to a timeout, background work may still be running and still need the resource.

## 2. Scope, ownership, and completion are three separate questions

Before writing code, classify three kinds of objects:

1. **Shared service/factory:** lives across many requests, chosen and wired at the composition root. It provides *the ability to open sessions* rather than holding a single specific session.
2. **Per-request data:** such as `requestId`, `recipient`, and notification content. It must travel with the async work as suitable data, not reside in a singleton's `currentRequest` field.
3. **Short-lived session:** an object whose lifetime begins when `open()` is called and ends when **the designated owner** calls `close()`.

| Question | Must be answered clearly | Typical mistake |
| --- | --- | --- |
| **Who creates?** | Factory, pool, composition root, or framework? | Consumer arbitrarily `new`s infrastructure clients. |
| **Who uses?** | Which thread/task still needs the session? | Caller closes session before the worker runs. |
| **Who owns?** | Which party is responsible for calling `close()`? | One request closes an application-wide shared client. |
| **When is it done?** | After final I/O, after queue acceptance, or after target confirmation? | Closing on "Accepted" even though transport still holds the handle. |
| **What is the scope?** | One request, one operation, or application-wide? | Singleton retains a previous request's session/transaction. |

**The completion milestone must match last use.** If a library completes a stage upon queueing work yet keeps using the stream to write bytes afterward, you must not close the stream based on that "accepted" stage. Track the stage or contract representing **when the operation actually stops using the resource**.

## 3. Simplest pattern: open the resource inside the async task

When operations on the session are **synchronous inside the worker**, let the worker open, use, and close the session itself:

```java
return CompletableFuture.supplyAsync(() -> {
    try (ReceiptSession session = factory.open(request.requestId)) {
        session.send(request.recipient, request.message);
        return "SEND_COMPLETED";
    }
}, executor);
```

The execution order is:

```text
Caller invokes service
    -> executor accepts task
    -> service returns future to caller
Worker starts task
    -> factory.open()
    -> session.send(...)
    -> session.close()
    -> task returns result or error
    -> future completes
```

Benefits:

- If the task **has not started**, the session **has not been opened**; no prematurely opened session sits idle while queued.
- When `send(...)` throws an exception, `try-with-resources` still calls `close()`. If `close()` also throws, Java keeps the primary exception and attaches the close error as suppressed per standard rules.
- The session belongs to **a single task execution**, not a field on a shared service.
- The executor is **injected**, not created and `shutdown()` by the service itself.

With `CompletableFuture.supplyAsync`, if the executor **rejects the task upon submission** (e.g., `RejectedExecutionException`), the scheduling call throws **before returning a future**. Because no session was opened, this path leaks nothing. Document both submission-time failures and future-completion failures.

### Dependency and timeline diagram

```mermaid
flowchart LR
    M["Main / composition root"] -->|creates and injects| S["AsyncReceiptService"]
    S -->|stable field| F["ReceiptSessionFactory"]
    S -->|stable field| E["Executor"]
    R["ReceiptRequest per operation"] -.->|method parameter| S
    F -.->|open() inside worker| X["ReceiptSession per task"]
    X -->|send then close| OUT["Operation outcome"]
```

This diagram highlights the difference between **long-lived dependencies held by the service** and **resources created when a task actually runs**. `ReceiptSession` is never stored in a field of `AsyncReceiptService`.

## 4. Complete plain Java example

The example simulates sending confirmations to the console; it sends no emails, calls no external services, and performs no real payments. It uses **a single worker thread** so illustrative console output stays easy to follow. The same design works with a multi-worker thread pool, provided you verify concurrent safety of the factory and collaborators.

Save the entire code below into **`Main.java`** (JDK 8 or later):

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

// Immutable data for a single send operation.
final class ReceiptRequest {
    final String requestId;
    final String recipient;
    final String message;

    ReceiptRequest(String requestId, String recipient, String message) {
        this.requestId = requiredText(requestId, "requestId");
        this.recipient = requiredText(recipient, "recipient");
        this.message = requiredText(message, "message");
    }

    static String requiredText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }
}

// Stateful session, valid only before close().
interface ReceiptSession extends AutoCloseable {
    void send(String recipient, String message);

    @Override
    void close();
}

interface ReceiptSessionFactory {
    ReceiptSession open(String requestId);
}

// Simulated session: each instance has its own sequence number.
final class ConsoleReceiptSession implements ReceiptSession {
    private final int id;
    private final String requestId;
    private boolean closed;

    ConsoleReceiptSession(int id, String requestId) {
        this.id = id;
        this.requestId = requestId;
    }

    @Override
    public void send(String recipient, String message) {
        if (closed) {
            throw new IllegalStateException("Session is closed");
        }
        System.out.println("[SESSION " + id + "] SEND " + requestId
                + " => " + recipient + ": " + message);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("[SESSION " + id + "] CLOSE " + requestId);
        }
    }
}

// Shareable factory that issues a fresh session on every open().
final class ConsoleReceiptSessionFactory implements ReceiptSessionFactory {
    private final AtomicInteger nextId = new AtomicInteger();

    @Override
    public ReceiptSession open(String requestId) {
        int id = nextId.incrementAndGet();
        System.out.println("[SESSION " + id + "] OPEN " + requestId);
        return new ConsoleReceiptSession(id, requestId);
    }
}

// Consumer knows only the two stable injected dependencies.
final class AsyncReceiptService {
    private final ReceiptSessionFactory sessionFactory;
    private final Executor executor;

    AsyncReceiptService(ReceiptSessionFactory sessionFactory, Executor executor) {
        this.sessionFactory =
                Objects.requireNonNull(sessionFactory, "sessionFactory");
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    CompletionStage<String> sendAsync(ReceiptRequest request) {
        Objects.requireNonNull(request, "request");

        // Session is created ONLY AFTER the worker begins running.
        return CompletableFuture.supplyAsync(() -> {
            try (ReceiptSession session = sessionFactory.open(request.requestId)) {
                session.send(request.recipient, request.message);
                return "Simulated send completed: " + request.requestId;
            }
            // try-with-resources has already closed before the future completes.
        }, executor);
    }
}

// Composition root manages both executor and object graph.
public class Main {
    public static void main(String[] args) throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            ReceiptSessionFactory factory = new ConsoleReceiptSessionFactory();
            AsyncReceiptService service = new AsyncReceiptService(factory, worker);

            CompletableFuture<String> first = service.sendAsync(
                    new ReceiptRequest("req-01", "a@example.com", "Order DH-01")
            ).toCompletableFuture();

            CompletableFuture<String> second = service.sendAsync(
                    new ReceiptRequest("req-02", "b@example.com", "Order DH-02")
            ).toCompletableFuture();

            // Bounded wait at the demo app boundary, never blocking inside the service.
            System.out.println(first.get(3, TimeUnit.SECONDS));
            System.out.println(second.get(3, TimeUnit.SECONDS));
        } finally {
            // Main created the worker, so Main manages shutdown.
            worker.shutdown();
            if (!worker.awaitTermination(3, TimeUnit.SECONDS)) {
                worker.shutdownNow(); // Best-effort interrupt; does not guarantee stopping I/O.
            }
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Illustrative output:

```text
[SESSION 1] OPEN req-01
[SESSION 1] SEND req-01 => a@example.com: Order DH-01
[SESSION 1] CLOSE req-01
[SESSION 2] OPEN req-02
Simulated send completed: req-01
[SESSION 2] SEND req-02 => b@example.com: Order DH-02
[SESSION 2] CLOSE req-02
Simulated send completed: req-02
```

**Printed lines between the worker and caller can interleave differently**, even with one worker, because two threads write to the console concurrently. What the code guarantees is that, within *each task*, `OPEN → SEND → CLOSE` occurs in order; the task's future only completes **after** `try-with-resources` closes the session. Ordering between the caller printing task A's outcome and the worker starting task B does not need to be fixed.

### Who creates, who holds, and who closes?

| Component | Where created | Scope | Who closes? |
| --- | --- | --- | --- |
| `AsyncReceiptService` | `Main` | Reused across sends | Has no close method in this example. |
| `ReceiptSessionFactory` | `Main` | Shared across tasks | Demo factory holds no closeable resources. |
| `ExecutorService` | `Main` | Shared across many tasks | **`Main`** calls `shutdown()`/`awaitTermination()`. |
| `ReceiptRequest` | Caller per invocation | Data isolated to one task | Holds no closeable resources. |
| `ReceiptSession` | Factory, inside worker | Only within the task using it | **Worker** via `try-with-resources`. |

This is intentional ownership assignment. `AsyncReceiptService` **must never shut down a shared executor**, and `ReceiptSession` **must never close a shared factory/client** unless the contract explicitly transfers that ownership to the session.

## 5. When the dependency's API is already asynchronous

The pattern in Section 4 uses **a synchronous `send(...)` operation running on a worker**. It does not fit if the dependency itself returns a `CompletionStage`, because I/O work continues **after `sendAsync(...)` returns**.

A similar mistake:

```java
// Wrong if uploadAsync returns a stage while I/O has NOT finished.
try (AsyncUploadSession session = factory.open()) {
    return session.uploadAsync(bytes);
} // Closes right after RECEIVING the stage, potentially breaking the upload.
```

This time, merely moving the `try` block into a worker **is still not enough**: the worker can also receive the stage and exit before the upload completes. Session closing must be tied to **the true completion point defined by the upload contract**.

### Closing after completion, including failure paths

The snippet below is a **standalone API example** separate from `Main.java`. We assume:

- `uploadAsync(bytes)` returns a stage that completes **after the dependency is done using the session** for that upload.
- `AsyncUploadSession.close()` declares no checked exceptions.
- The caller of `uploadWithCleanup(...)` is granted ownership of the session and must consider the result finished **only after the close step**.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

interface AsyncUploadSession extends AutoCloseable {
    CompletionStage<String> uploadAsync(byte[] bytes);

    @Override
    void close();
}

final class AsyncUploadSupport {
    private AsyncUploadSupport() {}

    static CompletionStage<String> uploadWithCleanup(
            AsyncUploadSession session, byte[] bytes) {
        Objects.requireNonNull(session, "session");
        CompletableFuture<String> outcome = new CompletableFuture<>();
        CompletionStage<String> work;

        try {
            work = Objects.requireNonNull(
                    session.uploadAsync(bytes), "upload stage");
        } catch (RuntimeException | Error startFailure) {
            // Failures before obtaining a stage must still close the session.
            try {
                session.close();
            } catch (RuntimeException | Error closeFailure) {
                startFailure.addSuppressed(closeFailure);
            }
            outcome.completeExceptionally(startFailure);
            return outcome;
        }

        // Close only after completion truly means "session no longer in use."
        work.whenComplete((value, failure) -> {
            Throwable closeFailure = null;
            try {
                session.close();
            } catch (RuntimeException | Error closing) {
                closeFailure = closing;
            }

            if (failure != null) {
                if (closeFailure != null && closeFailure != failure) {
                    failure.addSuppressed(closeFailure);
                }
                outcome.completeExceptionally(failure);
            } else if (closeFailure != null) {
                outcome.completeExceptionally(closeFailure);
            } else {
                outcome.complete(value);
            }
        });
        return outcome;
    }
}
```

This pattern highlights an important detail: **closing the resource is part of the result**. If upload succeeds yet `close()` fails, `outcome` still completes with failure. If upload fails and close also fails, the close failure is recorded as *suppressed* on the primary cause so the upload failure reason is preserved.

**Note:** `whenComplete` may run directly on whichever thread completes the stage. If `close()` blocks for a long time, this callback can block that thread too. In real systems, offloading cleanup to an appropriate executor may be necessary, while preserving the guarantee that **`outcome` completes only after cleanup** and handling cases where the executor rejects the cleanup task.

### Why not simply call `whenComplete(... close ...)` and return the original stage?

If you write:

```java
// Missing cleanup-completion guarantee if returning the original stage:
work.whenComplete((result, error) -> session.close());
return work;
```

Callers receive `work`, the **original** stage, and can observe it completing before the session-closing callback finishes. Errors thrown inside `close()` can also end up on the **new** stage returned by `whenComplete` and be silently ignored. Thus, when cleanup is part of the contract, return **the stage combined with cleanup** and make error precedence explicit.

Another option for simpler contracts is returning `work.whenComplete(...)` directly; however, when you need **explicit control and preservation of both errors**, as above, a dedicated `outcome` stage expresses the rules cleanly.

## 6. Timeout and cancellation do not mean resources are closed

A common mistake is treating a caller timeout as reliable proof that the worker stopped:

```java
// Conceptual caller snippet; timeout only bounds waiting.
try {
    String result = future.get(500, TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (java.util.concurrent.TimeoutException timeout) {
    System.out.println("Wait timed out");
    // DO NOT conclude the worker stopped or the session closed.
}
```

Here `future` is an existing `CompletableFuture<String>`; other checked exceptions from `get(...)` still need handling or declaration in the enclosing method.

### States that can diverge

| Event | What the caller observes | Background work and resource |
| --- | --- | --- |
| `get(timeout)` returns a result | Caller receives value within bound | In Section 4's `supplyAsync` pattern, session closed before task completed. |
| `get(timeout)` throws `TimeoutException` | Caller **stops waiting** | Task may still be running; session must remain alive until last use. |
| `future.cancel(true)` | Future may enter cancelled state | `CompletableFuture` does not guarantee interrupting running work; resources do not close instantly. |
| `executor.shutdown()` | Stops accepting new tasks | Accepted tasks usually keep running; wait for finish/cleanup. |
| `executor.shutdownNow()` | Attempts to stop tasks and returns unstarted ones | Interruption is **best effort**, not guaranteeing blocking I/O ends immediately. |
| Stage completes exceptionally | Outcome represents failure | Failure **does not automatically ensure** cleanup unless placed on error paths. |

In Java, `CompletableFuture.cancel(true)` does not provide task interruption as a `FutureTask`-style guarantee. A task using a session may continue running until completion or until stopped by another mechanism. If cancellation is a business requirement, the dependency must expose a **true cancellation API** with a concrete contract and controlled side effects, rather than relying solely on flipping a future's state.

In Section 4's pattern, the session is **opened inside the task**. If the task never runs, **no session is opened early** by that task. Once the task starts, `try-with-resources` closes the session when execution leaves the block—unless the task **never finishes** (such as hanging I/O without a deadline). Therefore, configuring timeouts **at the client/I/O layer** remains essential; bounding `get(...)` at the caller does not solve every resource leak.

### Timeouts across multiple layers

Suppose an HTTP request has a 2-second deadline, while sending data to an external service can block for 30 seconds. If the caller stops waiting after 2 seconds while the worker still waits on I/O for 30 seconds, the session can remain open for that entire duration. Distinguish:

1. **Overall business deadline:** when the result still holds value for the caller.
2. **Future wait timeout:** how long the caller is willing to block/wait.
3. **Actual I/O timeout:** how socket/read/write calls are bounded.
4. **Propagated deadline/cancellation to dependencies:** if any, with what level of guarantee.

Never apply a timeout directly to a **shared future** in a way that alters the outcome seen by other consumers waiting with different budgets. Depending on the API, create separate *dependent stages* per caller and define explicitly whether cancellation signals propagate to the underlying work.

## 7. Request scope and context across thread hops

Another problem is a **resource opened outside the worker that belongs to an ending request**. For instance, a web framework may manage a per-request session or transaction. Once the endpoint returns a response, request scope closes while the background task still holds a reference to that object.

### Counterexample: retaining a request resource in an async task

```java
// Illustrates the hazard: requestSession may go out of scope before worker uses it.
CompletionStage<Void> submit(RequestSession requestSession, Executor executor) {
    return CompletableFuture.runAsync(
            () -> requestSession.save("audit record"), executor);
}
```

If the request ends and infrastructure closes `requestSession` before the lambda executes, the worker uses an expired resource. Not all frameworks share the same scope rules; read the specific framework's lifecycle contract.

Safer designs typically follow these rules:

- **Capture needed data** into an immutable DTO before leaving the request, such as `requestId`, `orderId`, and validated payload; never retain raw HTTP requests or open sessions.
- **Open fresh properly scoped resources inside the worker** via an injected factory, or open/close them within the background job's explicit lifecycle.
- Do not rely implicitly on the HTTP thread's `ThreadLocal`. When using another executor, transferable context such as trace/correlation IDs, locale, or permitted auth metadata must have designed propagation and timely cleanup.
- Do not routinely attach sensitive context to tasks outliving the request; transfer only data strictly needed and authorized.

The `AsyncReceiptService` example applies the first rule: `ReceiptRequest` has `final` fields created per call; the service has no `currentRecipient` or `currentRequest` fields overwritten by concurrent tasks.

## 8. Thread safety and scope are not the same concern

In `Main.java`:

- `ConsoleReceiptSessionFactory` can be shared; `AtomicInteger` assigns incrementing IDs atomically.
- Each `ConsoleReceiptSession` is a **separate instance**, used by only one task in the demo.
- `AsyncReceiptService` holds two `final` references and stores no per-request data in fields.
- The executor can run multiple tasks concurrently if switched to a thread pool.

That **does not mean** every substitute implementation is thread-safe. A factory storing a mutable `ArrayList` updated without synchronization does not magically become thread-safe by constructor injection. A shared client with unprotected session state can likewise fail.

| Concept | The right question | Example |
| --- | --- | --- |
| **Scope** | How many instances are shared among how many tasks? | One shared factory, one session per task. |
| **Thread safety** | If multiple threads call the same instance, is state protected? | `AtomicInteger` makes ID increments atomic. |
| **Ownership** | Who is allowed to close the instance/resource? | Task closes its own session; `Main` closes the executor. |
| **Completion semantics** | When a stage completes, which work has truly ended? | The `supplyAsync` pattern completes after the `try-with-resources` block. |
| **Business correctness** | Are retries, duplicates, and side effects controlled? | Do not blindly resend after a timeout. |

In particular, **thread safety does not guarantee proper business scope**. An `AtomicReference<String> currentUser` field is safe at the atomic-operation level yet can still mix two users if held on a shared singleton. Passing per-task data via parameters/DTOs is a separate design decision from synchronization.

## 9. Lifecycle testing without sleep or timing dependencies

To verify a resource is **opened after the task starts and closed before the future completes**, we use a fake `Executor` that merely **queues `Runnable`s**. The test explicitly calls `runNext()` to control when the task runs.

The test also checks:

1. No session is **opened yet** when `sendAsync(...)` returns the future.
2. The session is **closed exactly once** on the success path.
3. The session is still **closed when `send(...)` throws**.
4. When the executor **rejects scheduling**, the factory is never called and no session is opened prematurely.

Save **`AsyncResourceCheck.java`** next to `Main.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public class AsyncResourceCheck {
    static final class ManualExecutor implements Executor {
        final Queue<Runnable> queued = new ArrayDeque<>();
        boolean reject;

        @Override
        public void execute(Runnable command) {
            if (reject) {
                throw new RejectedExecutionException("no capacity");
            }
            queued.add(command);
        }

        void runNext() {
            queued.remove().run(); // Runs deterministically on the test thread.
        }
    }

    static final class RecordingSession implements ReceiptSession {
        final String requestId;
        final boolean failOnSend;
        int sends;
        int closes;
        String lastRecipient;

        RecordingSession(String requestId, boolean failOnSend) {
            this.requestId = requestId;
            this.failOnSend = failOnSend;
        }

        @Override
        public void send(String recipient, String message) {
            if (closes != 0) {
                throw new IllegalStateException("use after close");
            }
            sends++;
            lastRecipient = recipient;
            if (failOnSend) {
                throw new IllegalStateException("simulated send failure");
            }
        }

        @Override
        public void close() {
            closes++;
        }
    }

    static final class RecordingFactory implements ReceiptSessionFactory {
        final List<RecordingSession> sessions = new ArrayList<>();
        boolean failNext;

        @Override
        public ReceiptSession open(String requestId) {
            RecordingSession session =
                    new RecordingSession(requestId, failNext);
            failNext = false;
            sessions.add(session);
            return session;
        }
    }

    public static void main(String[] args) {
        ManualExecutor executor = new ManualExecutor();
        RecordingFactory factory = new RecordingFactory();
        AsyncReceiptService service = new AsyncReceiptService(factory, executor);

        // 1. Scheduled but not yet executed: session must not be opened.
        CompletableFuture<String> success = service.sendAsync(
                new ReceiptRequest("req-ok", "a@example.com", "Hello"))
                .toCompletableFuture();

        if (success.isDone() || !factory.sessions.isEmpty()
                || executor.queued.size() != 1) {
            throw new AssertionError("Session opened too early");
        }

        executor.runNext();
        if (!"Simulated send completed: req-ok".equals(success.join())
                || factory.sessions.size() != 1) {
            throw new AssertionError("Incorrect success result");
        }
        RecordingSession first = factory.sessions.get(0);
        if (first.sends != 1 || first.closes != 1
                || !"req-ok".equals(first.requestId)
                || !"a@example.com".equals(first.lastRecipient)) {
            throw new AssertionError("Session not sent/closed at right time");
        }

        // 2. Exception in send: try-with-resources still calls close().
        factory.failNext = true;
        CompletableFuture<String> failed = service.sendAsync(
                new ReceiptRequest("req-fail", "b@example.com", "Fail"))
                .toCompletableFuture();

        if (failed.isDone() || factory.sessions.size() != 1) {
            throw new AssertionError("Failing task ran too early");
        }
        executor.runNext();
        try {
            failed.join();
            throw new AssertionError("Future must complete exceptionally");
        } catch (CompletionException error) {
            if (!(error.getCause() instanceof IllegalStateException)) {
                throw error;
            }
        }

        RecordingSession second = factory.sessions.get(1);
        if (second.sends != 1 || second.closes != 1
                || !"req-fail".equals(second.requestId)) {
            throw new AssertionError("Session must close on failure path");
        }

        // 3. Executor rejects before worker runs: no new session opened.
        executor.reject = true;
        try {
            service.sendAsync(
                    new ReceiptRequest("req-reject", "c@example.com", "Retry"));
            throw new AssertionError("Scheduling should have been rejected");
        } catch (RejectedExecutionException expected) {
            // No open() call for rejected task.
        }
        if (factory.sessions.size() != 2 || !executor.queued.isEmpty()) {
            throw new AssertionError("Session or task leaked on rejection");
        }

        System.out.println("PASS: opened on time, closed on time, and error-handled");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java AsyncResourceCheck.java
java AsyncResourceCheck
```

This test **does not run real multithreading**: `ManualExecutor` intentionally runs tasks on the test thread to control exact ordering. It proves **lifecycle and future states under the demo contract**, not thread safety across arbitrary implementations. To evaluate races, throughput, or shutdown during hanging I/O, dedicated tests are required.

### When testing a `CompletionStage` pattern with real async I/O

For `AsyncUploadSession` in Section 5, build a fake whose `uploadAsync(...)` returns an **incomplete `CompletableFuture<String>`**. Verify:

- After receiving the stage, `close()` **has not been called yet**.
- After the test calls `pending.complete("OK")`, the session closes and the `outcome` stage returns the result.
- After `pending.completeExceptionally(error)`, the session still closes and the primary error propagates.
- If `session.uploadAsync(...)` throws immediately, the session closes without waiting for any callback.
- If `close()` throws, verify error precedence and suppressed exceptions.

This tests **completion milestones** without real wall-clock waiting or external services.

## 10. Common misconceptions

| False claim | Accurate understanding |
| --- | --- |
| "Returning from the method means the task is done." | An async method can return a future before the worker even starts. |
| "Wrapping the caller in `try-with-resources` is always safe." | It must span **the entire time the session is used**, not just scheduling time. |
| "Once the future times out, the session is released." | Timeout may only stop waiting; the worker can still be running and need the session. |
| "`cancel(true)` always interrupts the worker." | `CompletableFuture` does not guarantee interrupting scheduled work. |
| "`whenComplete(... close ...)` returning the original future suffices." | Callers can observe the original future complete before cleanup; cleanup errors can be lost. |
| "A singleton bean can hold a request session for later." | The session may go out of scope when the request ends; use snapshot data and properly scoped resources. |
| "Injecting an Executor grants the service permission to shut it down." | Closing belongs to the owner, typically the composition root or container. |
| "A factory always returns a brand-new session." | Must be specified in the contract; it could lease a handle from a pool. |
| "Thread-safe means request data cannot mix." | Thread safety does not replace picking the right scope and avoiding per-request state in singletons. |
| "Task success means the external system received/delivered data." | Clearly define **Accepted**, **Processed**, or **Delivered** milestones in the contract. |

## 11. Workflow for choosing a lifecycle pattern

When designing an async operation with resource dependencies, follow these steps in order:

1. **Identify last use:** is the resource needed until method return, until the task finishes, or until a library-returned stage completes?
2. **Inspect dependency signatures/contracts:** synchronous `send()` or async `sendAsync()`? Which milestone does the future represent?
3. **Choose where to open resources:** can it open **inside the worker**? If so, that is usually the simplest option with minimal leak risk before execution.
4. **Choose where to close:** `try-with-resources` inside the task, or a callback/finalizer tied to **true completion** of the operation.
5. **Define failure paths:** if opening fails, scheduling is rejected, I/O fails, or `close()` throws, what outcome is reported? Who cleans up?
6. **Define cancellation/timeouts:** how does a caller stopping waiting affect background work? Are there I/O stop mechanisms and dependency deadlines?
7. **Protect request data:** pass required DTOs/snapshots; never retain request sessions or implicit `ThreadLocal`s past their lifetime.
8. **Identify executor/client owners:** the creator shuts down shared resources; consumers close only resources whose ownership was transferred to them.
9. **Check sharing/concurrency:** are the factory and client safe when called concurrently from multiple threads? Is each session confined to one task or accidentally shared?
10. **Write completion-controlled tests:** avoid sleeping; check open counts, close counts, completion timing, and all failure branches.

### Applied exercise: exporting a file in a background job

An API receives a report-export request. The endpoint returns a job ID immediately; a worker must read data, write a stream to storage, and update job status. The storage stream must be closed. The job can outlive the HTTP request.

Analyze:

1. **May we open the stream inside the endpoint and pass it to the worker?** Usually no, because the resource could be closed when the HTTP request ends or before the worker runs. Pass data/job ID instead, letting the worker open the stream in the right scope.
2. **If the worker receives a future upon merely enqueueing the upload, can it close the stream yet?** Not necessarily. Find the stage confirming no I/O operations still use the stream and close only after that milestone.
3. **When the HTTP client disconnects or times out, should we immediately delete the job and close the stream?** Only if there is an explicit cancellation contract and you are sure the worker has stopped using the resource; a client stopping waiting does not cancel the job automatically.
4. **What if storage upload succeeds yet updating job status fails?** Partial side effects risk occurring; you need idempotency/progress states/reconciliation rather than blindly re-running the entire upload.
5. **Who closes the shared storage client and who closes each job's stream?** The composition root/container manages the shared client; the worker or per-job session owner closes the stream per contract.
6. **How to test?** Fake factory/stream and controllable stages verifying the stream is not closed before last use, closes on success and failure, and is never opened when the executor rejects the task.

When scaling to a DI container, you can delegate instantiating services, factories, and executors to the framework. However, **a container cannot infer the point of last use of a resource held by an asynchronous task**. Design **scope, ownership, and completion semantics** properly right from plain Java: **open when needed, keep alive until last use, and close along every valid exit path**.
