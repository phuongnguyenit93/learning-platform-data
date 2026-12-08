# Synchronous, Asynchronous, and Timing Requirements in Contracts

## Learning Objectives

After this lesson, you will be able to:

- Read Java signatures to distinguish **synchronous** and **asynchronous** contracts, while spotting timing guarantees that signatures do not express.
- State clearly what it means when a call **returns**, a task **completes**, a request is **accepted**, and an external effect actually **occurs**.
- Define error reporting, timeouts, deadlines, cancellation, and retries in contracts between consumers and dependencies.
- Use **constructor injection**, a **composition root**, and pure Java to swap implementations without altering contract meaning.
- Write deterministic asynchronous tests using `CompletableFuture`, without relying on `Thread.sleep(...)` or arbitrary execution timing.

This lesson belongs to the **Dependency Contracts** chapter under **Dependency Injection (DI)** and **Inversion of Control (IoC)**. DI separates *using* a dependency from *creating and wiring* it, yet swapping implementations safely works only when substitutable implementations uphold **the same behavioral and timing contract**.

## 1. Dependency Contracts Are More Than Method Names

An interface defines the set of methods a consumer can invoke. However, what the consumer needs to know usually goes beyond parameter and return types:

| Contract element | Question to answer |
| --- | --- |
| **Inputs / outputs** | What are valid argument conditions? What do returned values mean? |
| **Completion** | When the method returns, is the work done or merely scheduled? When a future completes, what is guaranteed? |
| **Timing** | Are there wait limits, business deadlines, or latency commitments? |
| **Failures** | Which errors surface immediately upon calling? Which arrive through the future? Can partial results occur? |
| **Cancellation / timeout** | Does stopping waiting stop background work? Can background work still cause side effects? |
| **Retries** | Is calling again safe? Are deduplication or idempotency keys required? |
| **Concurrency / lifecycle** | Can it be called from multiple threads? Can the dependency still run after the consumer returns? Who closes resources? |

For example, the exact same signature `send(String recipient, String message)` can mean very different things: sent over the network before returning, merely enqueued, or spawned onto a background thread before returning. If unstated, the consumer can misinterpret the actual task state.

**Principle:** a contract must describe what *has definitely happened* at every observable milestone. Which threads or libraries an implementation uses is an internal detail, unless it directly affects how the consumer must invoke it.

## 2. How Do Synchronous and Asynchronous Contracts Differ?

### 2.1. Synchronous Contracts

```java
interface TaxCalculator {
    long calculateTax(long taxableAmountVnd);
}
```

A synchronous contract like the one above can stipulate: **before `calculateTax(...)` returns normally, the tax value has been computed**. If inputs are invalid, the method can throw an exception immediately during the call. The consumer receives the direct result and continues processing.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant D as TaxCalculator
    C->>D: calculateTax(amount)
    Note over C,D: Consumer waits for call completion
    D-->>C: tax or exception
    Note over C: Result is available to continue
```

Not every synchronous method is fast. It can still block the thread if the implementation performs I/O or waits on a lock. Thus, **a direct return type does not prove low latency**; add timing commitments when that matters.

### 2.2. Asynchronous Contracts

```java
import java.util.concurrent.CompletionStage;

interface NotificationGateway {
    CompletionStage<DeliveryAck> submitAsync(NotificationRequest request);
}
```

Here, the call returns a `CompletionStage` representing **a result that will arrive later**. The consumer can attach downstream steps via `thenApply`, `thenCompose`, or handle failures via `exceptionally`/`handle`, without blocking immediately at the call site.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant D as NotificationGateway
    C->>D: submitAsync(request)
    D-->>C: CompletionStage<DeliveryAck>
    Note over C: Consumer can continue other work
    D-->>C: stage completes normally or exceptionally
    Note over C: Downstream logic receives result when ready
```

**Returning a future is not enough to call a method "non-blocking" in all cases.** The implementation might still block before returning the future; the consumer might also block itself by calling `get()` or `join()`. The contract must clarify what runs before returning and whether the method is allowed to perform blocking I/O on the calling thread.

### 2.3. Comparison Table

| Criterion | Synchronous | Asynchronous |
| --- | --- | --- |
| Return value | Final outcome of the call or an exception | An object representing a future result |
| After method returns | Work per synchronous contract is finished | Work may still be queued or running |
| Primary error reporting | Throws exception at call site | Usually completes stage exceptionally; input validation errors may surface immediately |
| Chaining steps | Sequential calls in the same control flow | `thenApply`, `thenCompose`, `handle`, `allOf`, etc. |
| Waiting for result | Caller waits directly | Can avoid waiting; or explicitly wait at a boundary needing the result |
| Extra concerns | Thread-blocking latency | Execution threads, completion milestones, timeouts, in-flight tasks, resource lifecycles |

There is no rule that "asynchronous is always faster." Async adds scheduling and coordination overhead; it is helpful when awaiting I/O, handling concurrent tasks, or avoiding blocking request threads during waits.

## 3. Most Important: Define **What Completion Means**

Consider sending a notification; there are at least three milestones:

1. **Submitted:** the application calls `submitAsync(...)` and receives a future.
2. **Accepted:** the gateway confirms it has accepted the request for processing.
3. **Delivered:** the target system confirms the notification was delivered according to agreed criteria.

```mermaid
flowchart LR
    S["Submitted<br/>request sent"] --> A["Accepted<br/>request accepted"]
    A --> D["Delivered<br/>delivered"]
    A --> F["Delivery failed<br/>delivery failed"]
```

If the interface returns `CompletionStage<DeliveryAck>` and documentation stipulates **the stage completes when the gateway accepts the request**, the consumer may only conclude **Accepted**. It cannot conclude **Delivered**, because actual delivery may happen later or fail.

Swapping an email implementation for a message queue implementation while keeping the same interface is valid **only if both preserve the same meaning of completion**. For example, if the old implementation completed after delivering to the recipient while the new one completes as soon as it enqueues the message, the consumer might report "delivered" prematurely even though the Java signature did not change.

When final delivery tracking is needed, design **a different contract**: status lookup callbacks/events, status queries, or a stage explicitly committed to waiting until Delivered. Do not treat the name `sendAsync` as an implicit guarantee that the notification reached the recipient.

## 4. Contract Specification for the Order Confirmation Example

Let's pick a right-sized scope for learning DI with pure Java:

> `NotificationGateway.submitAsync(request)` takes a valid request and returns `CompletionStage<DeliveryAck>`. The stage **completes normally once the notification gateway has accepted the request** (Accepted); it completes exceptionally if it cannot accept the request. The method does not perform blocking network I/O on the calling thread. Delivered status is outside this contract's scope.

Detailed rules:

| Condition | Contract commitment |
| --- | --- |
| `request == null` or required fields invalid | May be rejected with an input validation exception immediately at the call site before processing. |
| Valid request and gateway accepts | Stage completes normally with a `DeliveryAck` carrying an acceptance ID. |
| Gateway cannot accept | Stage completes *exceptionally* with the failure cause. |
| Caller has a wait limit | Caller may time out while waiting; **a timeout does not prove the gateway stopped**. |
| Same request called again | Requires explicit idempotency and deduplication rules; this demo **does not implement deduplication**. |
| Concurrent calls | Implementations must meet the documented concurrency policy; the simulated adapter prints to console and uses an executor managed by the wiring layer. |

Distinguishing **input validation rules** from **task failures** is essential: an `IllegalArgumentException` caused by blank data occurs before any async request exists; failures while the gateway processes a valid request should normally flow through the stage so the consumer handles them uniformly. When designing APIs for real projects, state precisely which error types take which path.

## 5. Complete Java Example: Constructor Injection with an Async Gateway

The following example uses an `ExecutorService` to simulate a notification acceptance gateway. It sends no real emails and calls no external services. **`Main` is the composition root**, creating the executor, choosing the implementation, and passing the gateway into the consumer via constructor.

Save everything into **`Main.java`** (JDK 8 or later):

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

final class NotificationRequest {
    final String orderId;
    final String recipient;
    final String idempotencyKey;

    NotificationRequest(String orderId, String recipient, String idempotencyKey) {
        this.orderId = requiredText(orderId, "orderId");
        this.recipient = requiredText(recipient, "recipient");
        this.idempotencyKey = requiredText(idempotencyKey, "idempotencyKey");
    }

    private static String requiredText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(field + " must not be empty");
        }
        return value;
    }
}

// Confirmation that the gateway accepted the request; not proof of email delivery.
final class DeliveryAck {
    final String acceptanceId;

    DeliveryAck(String acceptanceId) {
        this.acceptanceId = Objects.requireNonNull(acceptanceId, "acceptanceId");
    }
}

interface NotificationGateway {
    CompletionStage<DeliveryAck> submitAsync(NotificationRequest request);
}

// Simulated implementation: runs work on the injected executor.
final class DemoNotificationGateway implements NotificationGateway {
    private final Executor executor;

    DemoNotificationGateway(Executor executor) {
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    @Override
    public CompletionStage<DeliveryAck> submitAsync(NotificationRequest request) {
        Objects.requireNonNull(request, "request");
        return CompletableFuture.supplyAsync(() -> {
            System.out.println("[DEMO] Accepted request for " + request.orderId);
            // Acceptance ID is simulated placeholder data.
            return new DeliveryAck("accepted-" + request.orderId);
        }, executor);
    }
}

// Consumer relies on the contract; unaware of the executor or actual sending mechanism.
final class OrderConfirmationService {
    private final NotificationGateway gateway;

    OrderConfirmationService(NotificationGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    CompletionStage<String> confirmAsync(
            String orderId, String recipient, String idempotencyKey) {
        NotificationRequest request =
                new NotificationRequest(orderId, recipient, idempotencyKey);

        // Compose async step without calling get()/join() here.
        return gateway.submitAsync(request)
                .thenApply(ack -> "Accepted " + orderId
                        + ", id=" + ack.acceptanceId);
    }
}

public class Main {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            NotificationGateway gateway = new DemoNotificationGateway(executor);
            OrderConfirmationService service = new OrderConfirmationService(gateway);

            CompletionStage<String> result = service.confirmAsync(
                    "DH-42", "customer@example.com", "notify-DH-42");

            // Bounded wait only at the demo application boundary.
            String accepted = result.toCompletableFuture()
                    .get(2, TimeUnit.SECONDS);
            System.out.println(accepted);
        } finally {
            // Main created the executor, so Main is responsible for shutting it down.
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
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
[DEMO] Accepted request for DH-42
Accepted DH-42, id=accepted-DH-42
```

Responsibilities are divided as follows:

| Component | Role | Timing and lifecycle responsibilities |
| --- | --- | --- |
| `OrderConfirmationService` | **Consumer** of `NotificationGateway` | Returns a stage to the caller and transforms results via `thenApply`; does not block, spawn threads, or shut down executors. |
| `NotificationGateway` | **Dependency contract** | Defines when the stage completes and what `DeliveryAck` means. |
| `DemoNotificationGateway` | **Provider / implementation** | Schedules work using the executor and completes the stage after simulating acceptance. |
| `Main` | **Composition root** | Creates the executor and gateway, passes the gateway into the service, waits at the entry boundary, and shuts down the executor. |

Because the executor is **injected into `DemoNotificationGateway`**, the implementation neither creates a hidden pool nor arbitrarily calls `shutdown()` on a pool owned by `Main`. This is a DI benefit even for **asynchronous execution collaborators**, not just repositories or loggers.

One detail of `CompletionStage`: callbacks like `thenApply` may execute on the thread completing the stage or the thread registering the callback, depending on completion state and implementation. If a callback runs heavy or blocking work, consider `thenApplyAsync(..., executor)` with an explicit executor policy. Do not assume every callback runs on a fresh thread.

## 6. Timing Requirements: Latency, Timeouts, Deadlines

### 6.1. Distinguish the Terms

| Term | Meaning | Example |
| --- | --- | --- |
| **Latency** | Observed time for an operation to reach a defined completion milestone. | 120 ms from `submitAsync` until Accepted. |
| **Timeout** | Maximum wait duration of a waiter; upon expiration, the waiter stops waiting or reports failure. | Caller waits at most 700 ms for an Ack. |
| **Deadline** | Hard cutoff timestamp for an entire flow or a defined step. | Must produce a result before the request expires. |
| **SLO** | Operational target measuring latency/reliability, not automatically a per-call hard guarantee. | 99% of requests Accepted within an agreed threshold. |

**A timeout is not an automatic cancellation mechanism.** In our program, `get(2, TimeUnit.SECONDS)` only bounds how long `Main` waits for the result. If 2 seconds elapse, `get` throws `TimeoutException`, yet the task submitted to the executor may still be running and complete afterward.

```java
// Illustrative code at the caller's wait boundary:
try {
    String result = stage.toCompletableFuture()
            .get(700, java.util.concurrent.TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (java.util.concurrent.TimeoutException timeout) {
    System.out.println("Timed out waiting for acceptance result");
    // Do not conclude the request was definitely canceled.
}
```

In this snippet, `stage` is a pre-existing `CompletionStage<String>`; other checked exceptions such as `InterruptedException` and `ExecutionException` must be handled or declared with `throws` according to the enclosing method context.

If you need to bound the **background work itself**, the gateway contract must support deadlines/cancellation and the implementation must enforce limits at the I/O layer. Timing out only `get(...)` on the caller side is not enough to control sockets, queues, or external sends.

### 6.2. Deadlines Across Multiple Steps

A workflow may call multiple dependencies:

```text
User sends request
    -> check inventory
    -> charge payment
    -> accept notification
    -> return response
```

Suppose the entire workflow has a **1,000 ms budget**. After the inventory step takes 400 ms, the remaining steps only have about 600 ms left, not a fresh 1,000 ms for *each* step. If every dependency sets its own 1,000 ms timeout, total duration can exceed the business deadline.

A common design pattern is passing a **deadline or remaining time budget** across call boundaries. For elapsed time *within a single process*, `System.nanoTime()` is suited for monotonic duration measurement; for deadlines propagated over a network, clearly specify the time standard, clock skew tolerances, and how the receiver recalculates remaining budget.

```java
// API idea: deadline is part of the contract if the operation must obey a limit.
interface DeadlineAwareGateway {
    CompletionStage<DeliveryAck> submitAsync(
            NotificationRequest request,
            java.time.Duration remainingBudget);
}
```

This is an **API sketch only**, without an implementation. The passed `Duration` represents remaining budget at invocation time; the dependency must define behavior when the budget is zero or already expired. Do not assume merely adding a `Duration` parameter teaches implementations how to cancel or roll back work.

### 6.3. `orTimeout` and Wait Limits

In Java 9+, `CompletableFuture.orTimeout(...)` completes **that specific future** with `TimeoutException` if it expires. It is useful for expressing timeouts inside async pipelines, yet **does not automatically stop I/O or reclaim underlying tasks**. When sharing a future among multiple consumers, note that `orTimeout` mutates the state of the target future; avoid accidentally imposing one consumer's private wait limit onto a shared result used by other consumers.

## 7. Failure, Cancellation, Retry, and Side-Effect Contracts

### 7.1. Two Error-Reporting Paths

In the example:

- `new NotificationRequest(...)` can throw an exception **immediately** if required values are missing or blank.
- `gateway.submitAsync(request)` returns a stage; failures while processing a valid request are represented by **a stage completing exceptionally**.

Consumers must handle both paths appropriately. Calling `join()` on a failed stage can throw `CompletionException` wrapping the root cause; calling `get()` typically wraps the failure in `ExecutionException`. Do not catch these wrapper exceptions and ignore the underlying cause.

Example transforming failure into a display value, **without treating failure as sent**:

```java
CompletionStage<String> view = service
        .confirmAsync("DH-42", "customer@example.com", "notify-DH-42")
        .exceptionally(error -> "Could not confirm acceptance: "
                + error.getMessage());
```

`exceptionally` converts a failure into a fallback value when business rules permit. If the caller needs to know about the failure for retries, logging, or alerting, preserve structured error information instead of replacing every failure with a fake success string.

### 7.2. Cancellation Does Not Mean Rollback

Suppose a caller loses connection after submitting a request to the gateway. The background task may have already enqueued the message even after the caller stops waiting. `CompletableFuture.cancel(...)` sets the future's canceled state, yet does not guarantee immediately halting running work or undoing side effects. In many cases, `cancel(true)` **does not interrupt** a task already scheduled via `CompletableFuture.supplyAsync(...)`.

Therefore the contract must answer: is cancellation supported, and does it mean *stop waiting*, *best-effort stop processing*, or *guarantee no side effects occurred*? The last guarantee is strong and usually cannot be promised from a cancellation flag alone.

### 7.3. Retries Must Pair with Idempotency

If a timeout occurs **after the gateway accepted** yet **before the caller received the Ack**, resending the same notification can create duplicate records. An `idempotencyKey` field helps deduplication-capable implementations recognize two requests for the same logical operation, yet **having the field alone does not create idempotency**: the provider must enforce key storage/lookup, key expiration, and returned responses.

In our Java example, `NotificationRequest.idempotencyKey` is passed to illustrate the interface, while `DemoNotificationGateway` **has no deduplication mechanism**. Do not retry calls assuming it guarantees once-only delivery.

When designing real retries, specify: which errors are retryable, retry count, backoff intervals, remaining deadline, idempotency keys, and how to handle **unknown completion status**. For operations with side effects, "retry until it works" can cause severe misbehavior.

## 8. Testing Asynchronous Contracts in Pure Java

Timing tests often become flaky when using `Thread.sleep(...)` and guessing whether work finished. We can **deterministically control completion timing** using an uncompleted `CompletableFuture`. This precisely verifies the consumer does not assume results arrive synchronously.

Save **`AsyncContractCheck.java`** alongside `Main.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;

public class AsyncContractCheck {
    static final class ControlledGateway implements NotificationGateway {
        final CompletableFuture<DeliveryAck> pending = new CompletableFuture<>();
        NotificationRequest captured;
        int calls;

        @Override
        public CompletionStage<DeliveryAck> submitAsync(NotificationRequest request) {
            captured = request;
            calls++;
            return pending;
        }
    }

    public static void main(String[] args) {
        // Success: control exactly when the Ack arrives.
        ControlledGateway acceptedGateway = new ControlledGateway();
        OrderConfirmationService service =
                new OrderConfirmationService(acceptedGateway);

        CompletionStage<String> result = service.confirmAsync(
                "DH-T1", "test@example.com", "idem-T1");

        if (acceptedGateway.calls != 1
                || !"idem-T1".equals(acceptedGateway.captured.idempotencyKey)
                || result.toCompletableFuture().isDone()) {
            throw new AssertionError("Wrong call or completed prematurely");
        }

        acceptedGateway.pending.complete(new DeliveryAck("ack-001"));
        if (!"Accepted DH-T1, id=ack-001"
                .equals(result.toCompletableFuture().join())) {
            throw new AssertionError("Consumer misinterpreted Ack");
        }

        // Failure: task error flows through the stage.
        ControlledGateway failingGateway = new ControlledGateway();
        OrderConfirmationService failingService =
                new OrderConfirmationService(failingGateway);
        CompletionStage<String> failed = failingService.confirmAsync(
                "DH-T2", "test@example.com", "idem-T2");

        failingGateway.pending.completeExceptionally(
                new IllegalStateException("gateway unavailable"));
        try {
            failed.toCompletableFuture().join();
            throw new AssertionError("Must complete exceptionally");
        } catch (CompletionException error) {
            if (!(error.getCause() instanceof IllegalStateException)) {
                throw error;
            }
        }

        System.out.println("PASS: completion and errors obey contract");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java AsyncContractCheck.java
java AsyncContractCheck
```

In this check, `OrderConfirmationService` **does not know** whether it uses `DemoNotificationGateway` or `ControlledGateway`. The wiring code selects the implementation, while the consumer relies solely on `NotificationGateway`. Two key checks:

1. While the gateway has **not completed**, the consumer's result remains **incomplete**; only after `pending.complete(...)` does the Ack appear.
2. When the gateway calls **completeExceptionally(...)**, the consumer does not turn the failure into a successful acceptance message.

This tests **completion semantics** repeatably and deterministically. It does not measure network speed, guarantee execution times of a real-world executor, or verify whether real tasks cancel on timeout; those requirements need separate integration or system tests.

## 9. Lifecycle and Scope of Asynchronous Dependencies

A call returning before background work finishes introduces **lifetimes extending beyond the method's call stack**. Therefore distinguish:

| Object | Typical lifecycle | Who is responsible? |
| --- | --- | --- |
| `OrderConfirmationService` | Reusable across many requests | Composition root or container creates and manages it. |
| `NotificationGateway` | Shareable if implementation safely supports concurrent calls | Wiring layer chooses scope; provider ensures thread safety per contract. |
| `ExecutorService` | Lives long enough to process accepted tasks | Whoever **creates** the executor (`Main` in the example) manages shutdown; injected gateways do not close shared pools. |
| `NotificationRequest` | Data belonging to a single send | Do not store request data in mutable fields of a shared service. |
| `CompletionStage` result | May outlive the method return | Consumer/caller decides callbacks and wait points; implementation decides completion. |
| Client/connection/stream | Follows resource contract: shared or opened per operation | Must be clear who owns it and when `close` is called. |

If a request ends while an async task is still running, **do not assume every request-scoped dependency remains valid**. For instance, do not close a stream in `try-with-resources` right after scheduling a background send if a later callback reads that stream. Open and close resources inside the task scope or copy needed data into independent values before leaving the request.

When propagating correlation IDs, permitted authentication info, or observability context into async work, make forwarding explicit. Do not rely on `ThreadLocal` from the calling thread if work can hop onto another executor, unless the infrastructure has verified context-propagation support.

This is also why **scope and lifecycle** management in a DI container should be learned after understanding contracts: a container can instantiate objects with the right scope, yet **cannot replace** business decisions about completion, deadlines, cancellation, and resource ownership.

## 10. Common Mistakes When Writing Timing Contracts

| Misconception | Accurate understanding |
| --- | --- |
| "A method named `Async` never blocks." | Implementations can still do blocking work before returning the future; specify explicitly. |
| "Future completion means the email reached the recipient." | Depends on the **documented completion milestone**; in this lesson it is only Accepted. |
| "Timeout cancels the work." | Timeout may only end waiting; background tasks and side effects can continue. |
| "`cancel(true)` always stops the task." | `CompletableFuture` does not guarantee interrupting running work; cancellation needs its own contract. |
| "Retries are safe because the request has `idempotencyKey`." | The implementation must **enforce** deduplication, not just accept a key string. |
| "You can call `join()` in any async method." | `join()` blocks the caller; compose stages when keeping the flow asynchronous. |
| "Once an executor is injected via constructor, the gateway can close it." | Closing belongs to the owner per contract; in this example `Main` creates and shuts down the executor. |
| "Swapping implementations without changing signatures is always safe." | Commitments around completion, errors, timeouts, concurrency, and side effects must also hold. |

## 11. Design Checklist and Applied Exercise

When adding a dependency to a consumer, answer these questions **before selecting an implementation**:

1. Does the consumer call this method for a **final result** or to **submit a processing request**?
2. At the moment the method returns, what is guaranteed to have happened?
3. If returning a future, does the stage complete at **Accepted**, **Processed**, **Delivered**, or another specific milestone?
4. Which errors surface immediately at call time, and which complete the stage exceptionally?
5. Is the timeout a **wait** limit or an **execution** limit? Is there an overall business deadline?
6. What does cancellation mean, and can side effects still happen after cancellation?
7. Are retries allowed? If so, how does the implementation handle duplicate requests?
8. How much concurrency occurs? Where do callbacks run? Who owns and closes executors or connections?
9. Can a fake implementation be written to control completion and errors in pure Java tests?

### Exercise: Switching the Notification Gateway to a Queue

A team wants to replace `DemoNotificationGateway` with `QueueNotificationGateway`. The new implementation writes a message to a queue and completes the stage; a separate worker may send the email several minutes later. Analyze:

- **Can the interface be swapped without changing it?** Yes, if both implementations uphold the contract that the stage completes at **Accepted**. Do not misrepresent that as Delivered in user-facing messages.
- **If a timeout happens while writing to the queue, is an immediate retry guaranteed safe?** No. The message may have entered the queue right before the caller missed the Ack; an idempotency mechanism and rules on retryable errors are needed.
- **Who manages the queue connection client?** The composition root/container creates and manages it under the right scope; the implementation uses the client per contract and does not close a shared client outside its ownership.
- **What if business rules require email delivery to succeed before a deadline?** A different contract is needed that reflects the **Delivered** milestone and tracks status up to the deadline, not merely waiting on queue-write Ack.

When scaling up to a DI container, we can automate creating and wiring components, yet **synchronous/asynchronous contracts and timing commitments must still be explicitly designed**. That is what lets consumers safely swap dependencies without altering business meaning.
