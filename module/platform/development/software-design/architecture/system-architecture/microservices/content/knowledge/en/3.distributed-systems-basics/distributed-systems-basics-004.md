# Meaning and Limits of Timeouts, Retries, and Cancellation Signals in Microservices

## Learning Objectives

When one service calls another over the network, three independent questions arise that are frequently conflated: **How long do we wait for a response?**, **when no response arrives, should we try again?**, and **when the caller no longer needs the result, how do we ask the task to stop?** Timeouts, retries, and cancellation signals are the three mechanisms that answer those three questions.

After this lesson, learners should be able to:

1. Clearly distinguish a **timeout as a wait limit** from **failure of the business operation**; understand that lack of response does not prove the operation was not executed.
2. Establish an overall deadline and allocate time across calls, retries, queue processing, and returning results, rather than summing arbitrary timeouts.
3. Decide whether to retry based on **error type, repeatability safety, time budget, and load conditions**.
4. Explain why retries require idempotency, backoff, jitter, maximum attempt limits, and should usually be owned by a single clearly responsible layer.
5. Understand cancellation as a **signal requesting work to stop**, not a guarantee that the work stopped or that business effects were reversed.
6. Design and observe tricky scenarios: server succeeds after client timeout, retries causing duplicates, user cancelling during payment, and cancel commands arriving after task completion.

**Context:** These principles apply to HTTP/REST, gRPC, internal RPC, asynchronous tasks, message brokers, databases, and background jobs. Examples use microservices with Order, Inventory, and Payment, though the logic does not depend on any specific framework.

## 1. Why Do These Three Mechanisms Belong Together?

In an in-process function call, an error is usually observed immediately within the same process. In distributed systems, a client can observe **no response** even when the server never received the request, is still processing it, has already committed, or returned a result whose response packet was lost.

Consider Order sending a **create payment transaction** request to Payment:

1. Order sends a request for order code `O-101`.
2. Payment receives the request, persists the transaction, and calls the payment gateway.
3. Payment records success.
4. The response back to Order is delayed or the connection drops.
5. Order's wait timer expires.

At step 5, Order only knows it **did not receive confirmation on time**. Order does not know for certain whether Payment finished. If Order retries with a new transaction-creation request lacking a deduplication key, the customer may be charged twice.

~~~mermaid
sequenceDiagram
    participant O as Order (client)
    participant N as Network
    participant P as Payment (server)
    O->>N: Request O-101
    N->>P: Request O-101
    P->>P: Record payment succeeded
    P-->>N: Success result
    Note over N: Response arrives late or is lost
    Note over O: Timeout: result not yet received
    O->>N: Retry same operation?
    Note over O,P: Requires idempotency and reconciliation capability
~~~

**Foundational Principle:** Timeouts address **observability of a result within a time limit**; retries address **issuing additional execution or transmission attempts**; cancellation addresses **intent to halt work that is no longer useful**. None of these mechanisms automatically guarantees business state correctness.

### Comparison Table

| Concept | What It Asserts | What It Does Not Assert | Primary Risk |
|---|---|---|---|
| Timeout | The waiter exceeded a time threshold | Server definitely did not run, rolled back, or stopped working | Ambiguous outcome, wasted work still running |
| Retry | Client or infra re-sends/re-executes the request | First attempt was not processed or next attempt creates no side effects | Duplicate side effects, load storms, added latency |
| Cancellation signal | One side signals it no longer wants the task to continue | Receiver saw the signal, can stop, or undid its work | Race condition with commit, unreleased resources |
| Deadline | End boundary of the time budget allocated to an operation | Every subtask received and honored the deadline | Tasks running past deadline, misallocated budget |
| Idempotency | Repeating the same operation with the same ID produces no unintended extra business effect | Request will not be transmitted or handler code executed multiple times | Wrong identifier, lost dedup records, in-flight states |

Treat these as a coordinated set of decisions. A sensible timeout paired with infinite retries still overloads the system; retries with backoff but without idempotency still corrupt data; fast cancellation without business state management still leaves unreconciled payments or reservations.

## 2. What Is a Timeout and Which Segment Does It Measure?

A **timeout** is the maximum duration allocated to a phase or wait operation. When exceeded, the waiting party typically returns an error or stops waiting. A timeout is an **observer-side rule**, not an event proving the other side failed.

Timeouts have different scopes:

| Type | What Segment It Bounds | Example | Misconception to Avoid |
|---|---|---|---|
| Connect timeout | Time to establish connection to target | TCP connect to Inventory | Does not bound total request processing time |
| TLS/handshake timeout | Time to establish encrypted channel | TLS handshake with Payment | Does not replace request deadline |
| Response/request timeout | Time waiting for response or request completion per library contract | Order calling inventory API | Do not infer server cancelled the transaction |
| Read/idle timeout | Wait interval for next bytes on connection | Reading body or stream | May reset on partial incoming data; not a total bound |
| Queue wait timeout | Time spent queued before processing | Task waiting for worker | Does not guarantee task was removed from queue |
| Server processing timeout | Processing time limit inside server | Payment querying database | May fail to interrupt uncooperative I/O |
| Database/query timeout | Statement execution or data wait time | Inventory query | Does not mean the entire HTTP request was cancelled |
| Overall deadline | Budget from start until result is needed | Create order within 2 seconds | Does not auto-propagate across services unless transmitted and enforced |

**Example:** Having a 200 ms connect timeout and an 800 ms request timeout does not guarantee total system time is always at most 1 second. How libraries calculate timeouts, queueing, DNS, retries, server processing, middleware, and pre/post-call steps can make actual duration differ substantially. Always verify the **exact scope** in your client/server library and enforce an overall budget at the business layer.

### A Timeout Is Not a Conclusion About State

After a timeout, at least four possibilities exist:

- The request was never sent or never reached the server.
- The request arrived but has not yet executed.
- The request is executing and may finish after the timeout.
- The request already finished, but the response did not reach the client in time.

Because a timeout error alone cannot fully distinguish these cases, operations with side effects must support **status-lookup identifiers**, idempotency, or reconciliation. Never arbitrarily transition a business entity to permanent `FAILED` merely because a network call timed out.

### What Data Should Timeout Values Be Based On?

Start from the **user-acceptable budget**, SLOs, typical latency, and tail latency (p95/p99). Also factor in network RTT, proxies, regions, peak load, queues, and dependency durations. Overly short timeouts cause false errors and retries; overly long timeouts pin threads, connections, queues, and resources after the system can no longer meet the request.

For instance, if Inventory's p99 is around 180 ms under normal conditions, setting a 100 ms request timeout will trigger frequent errors. Setting 30 seconds for an API whose user expects completion within 2 seconds makes no sense either. Numbers must be load-tested and tuned against actual targets, not copied from library defaults.

## 3. Overall Deadlines and Time Budgets

**Per-call timeout** answers: "How long may a single attempt wait?"  
**Overall deadline** answers: "Until what point is this operation's result still valuable?"

Suppose a user request has a **2,000 ms total budget**, covering authentication, Order processing, Inventory/Payment calls, network latency, and response delivery. If you simply set every dependency timeout to 2,000 ms and make two sequential calls, total latency can far exceed user expectations.

An illustrative allocation:

| Work Item | Planned Budget |
|---|---:|
| Auth, input validation, initial processing | 150 ms |
| Inventory (including up to two attempts if time remains) | 500 ms |
| Payment (or creating async continuation state) | 900 ms |
| Persisting Order state and preparing response | 150 ms |
| Network, queue, and jitter reserve | 300 ms |
| **Total** | **2,000 ms** |

Do not treat this table as fixed timeouts for all systems. Sequential, parallel, and asynchronous tasks consume budget differently; reserve time especially must be measured from real traffic.

### Computing Remaining Time

Use an in-process monotonic clock to measure elapsed time, such as **`System.nanoTime()`** in Java:

**remaining = totalBudget − elapsed**

Before each attempt, allocate only **`perAttemptTimeout <= remaining`**; before each backoff sleep, check whether enough time remains to retry and finish useful work. Near the deadline, prefer returning an appropriate status or intentionally transitioning to background processing instead of launching a doomed call.

Across multiple services, a **deadline or remaining budget** can be propagated via metadata/internal contracts (gRPC natively supports deadlines; HTTP may require explicit conventions). When passing absolute timestamps across machines, account for clock skew; never blindly trust budgets sent by untrusted external clients. Receiving layers should enforce a local maximum cap and subtract already-consumed processing overhead.

### Relationship Between Deadlines and Cancellation

When a deadline expires, the caller usually raises a timeout and may send a cancellation signal downstream. However, one layer hitting its deadline **does not guarantee** subtasks, database queries, emitted messages, or third-party transactions stop. To genuinely cut wasted work, each layer must **receive, propagate, and honor cancellation signals** at appropriate checkpoints.

## 4. Retries Are a Conditional Policy, Not a Reflex for Every Error

Retries help when errors are likely **transient**: brief connection drops, server version rollovers, an unresponsive instance, or a gateway returning 503 during a brief blip. Retries can reduce user-facing errors when another healthy instance exists or the fault clears quickly.

However, retries also generate **extra traffic and side effects**, slowing an already overloaded system further. Each retry also consumes deadline budget; permanent errors never vanish on repetition.

### Four Questions Before Retrying

1. **Is there reason to believe the error is transient?** Validation errors, bad credentials, missing permissions, or domain rule violations will not be solved by retrying.
2. **Is repeating the operation safe?** Read-only GETs usually have fewer side effects than transaction-creating POSTs, though actual semantics and server contracts govern safety. An HTTP method alone cannot substitute for understanding business behavior.
3. **Are budget and capacity sufficient?** Retries require attempt caps, backoff/jitter, deadlines, and load controls.
4. **Which layer owns retrying?** If client, gateway, service, and SDK all retry independently, execution counts multiply unintendedly.

### Illustrative Decision Table for HTTP

| Signal | Starting Policy | Explanation |
|---|---|---|
| 400, 422 due to invalid data | Do not retry verbatim | Data or rules must be fixed |
| 401, 403 | Do not retry blindly | Valid auth or permissions needed; separate token-refresh flow if applicable |
| 404 | Usually do not retry | Exceptions exist if an API has eventual resource appearance defined by contract |
| 409, 412 | Do not retry verbatim by default | May indicate version/precondition conflict; re-read state and decide |
| 429 | Retry only when policy and deadline allow | Respect `Retry-After`/rate limits; add jitter, do not amplify request storms |
| 500 | Depends on contract and idempotency | Server failure may happen after commit; do not assume 500 means zero side effects |
| 502, 503, 504 | May retry with bounds | Likely transient; consider `Retry-After`, remaining time, and load |
| Connect failure, reset | May retry if operation is safe | Not all connection errors prove server did not execute |
| Read/request timeout | Retry only if safe and budget remains | Business outcome may already be complete |
| Client cancelled / deadline expired | Stop retrying | Do not dispatch more work when the result is no longer useful |

This is a **starting policy for discussion**, not a mandatory default behavior table. Payment, email, or inventory APIs have distinct constraints; clients must follow dependency contracts and business semantics.

### Backoff, Jitter, Attempt Limits, and Retry Budgets

A common policy is **exponential backoff with jitter**:

~~~text
first attempt: send immediately
after failure 1: sleep random in [0, min(cap, base × 2^0)]
after failure 2: sleep random in [0, min(cap, base × 2^1)]
after failure 3: sleep random in [0, min(cap, base × 2^2)]
...
Stop when exceeding maxAttempts, deadline, retry budget, or hitting a non-retryable error.
~~~

**Jitter** prevents thousands of clients that failed together from retrying in lockstep at 100 ms, 200 ms, and 400 ms. **Backoff** gives the dependency room to recover; **maxAttempts** and **overall deadline** prevent unbounded elongation.

An additional safeguard is a **retry budget**: permitted retries may represent only a small fraction of baseline requests or cost over a time window. Its goal is preventing retries from becoming the main driver of overload when error rates climb. When a server returns 429 or `Retry-After`, honor the server's directive and abort retrying if the permitted retry time exceeds the deadline.

**Amplification Warning:** If three layers—client → API gateway → Order—each "try up to three times" for one logical action, the worst case produces **3 × 3 × 3 = 27 attempts at the deepest layer**. That can trigger duplicate side effects or a request flood when Payment is slow. Assign **a single layer to own retries for a specific operation**, or coordinate policies explicitly across layers.

### Related Techniques Distinct from Retries

- **Circuit breaker:** When dependency errors cross a threshold, fail fast temporarily to protect resources and avoid futile calls. Cannot fix transaction retry correctness.
- **Bulkhead/concurrency limit:** Caps concurrent threads/connections/requests per dependency so one trouble spot does not consume all resources.
- **Rate limiting and load shedding:** Rejects or trims traffic under overload. Retries must respect these signals.
- **Queue/backpressure:** Defers or bounds work; does not mean processing is finished, and queue age must be monitored.

A proper retry policy sits inside a system-wide picture of load and reliability.

## 5. Safe Retries: Idempotency and Uncertain Outcomes

**Idempotency** in a business context means receiving the same **logical request** with the same identifier creates no unintended additional side effects. The handler may receive the message and run code multiple times, yet the final business effect stays controlled.

For a payment-creation POST, the client may send:

~~~http
POST /payments
Idempotency-Key: order-O-101-charge-v1
Content-Type: application/json

{"orderId":"O-101","amount":250000,"currency":"VND"}
~~~

Payment must implement server-side enforcement rather than assuming the mere presence of a header prevents duplicates:

1. Extract the idempotency key and validate its scope (tenant, merchant, action).
2. Compute a **request fingerprint** over critical fields (e.g., `orderId`, `amount`, `currency`, beneficiary). Same key with different payload must be rejected or handled per an explicit contract.
3. Use uniqueness constraints/transactions or equivalent synchronization so two simultaneous requests cannot both create payments.
4. Persist **in-progress state and final result** keyed by the idempotency key. On duplicate arrival, return the saved outcome or in-progress status instead of initiating a new charge.
5. When interacting with external providers, pass a **provider-supported idempotent reference**, or reconcile before re-requesting a charge; uniqueness in an internal DB does not stop an external provider from charging twice.
6. Define key retention policies, post-expiration retries, state transitions, permanent failures, and re-query capabilities.

~~~mermaid
flowchart TD
    R["Receive request + Idempotency-Key"] --> F{"Key exists?"}
    F -- "No" --> U["Register key atomically / UNIQUE"]
    U --> P["Execute and persist result"]
    P --> E["Return result"]
    F -- "Yes" --> M{"Fingerprint matches?"}
    M -- "No" --> C["Reject payload conflict"]
    M -- "Yes" --> S{"Key status?"}
    S -- "Completed" --> O["Return stored result"]
    S -- "In progress" --> W["Return pending / bounded wait / query"]
~~~

**Key Distinctions:** Idempotency protects logical effects; **deduplication** typically identifies already-processed messages; **exactly-once delivery** is a guarantee of a specific transport system where available and does not automatically extend to exactly-once side effects across databases, brokers, and payment gateways.

For example, with a message broker: a consumer receives `PaymentAuthorized` twice. If each delivery transitions the Order and sends an email independently, duplicate consequences occur. The consumer needs an event key or business key, persisted processing markers, and state transition rules that apply validly only once.

### When Timeouts Happen After Commit

The sequence may look like:

~~~text
t = 0 ms      Order sends create payment, key K
t = 400 ms    Payment finishes transaction and commits
t = 500 ms    Order times out before seeing response
t = 650 ms    Order retries with same key K
t = 680 ms    Payment returns stored result for K, creates no new charge
~~~

If the first attempt is still executing, a retry must be handled as **the same in-flight operation**. If the payment provider returns an indeterminate outcome, prefer querying status by transaction reference over creating a payment with a new key.

**Distinguish technical retries from business retries:** A technical retry recovers a failed transmission/receipt attempt within the same logical operation. A user actively retrying payment after a prior transaction definitively failed is a **new business attempt**; its identifier and eligibility rules are governed by product policy.

## 6. Cancellation Signals: A Request to Stop, Not Power to Undo

A cancellation signal conveys from a caller or coordinator that a task **no longer needs to continue** or **must stop by policy**. Common signal sources include:

- User clicks Cancel.
- Client closes the connection or leaves the screen.
- Parent request hits its deadline.
- One parallel branch finishes sufficiently, making sibling branches redundant.
- Service is shutting down, overloaded, or an admin cancels a job.

An effective cancellation signal requires an **origin**, **target recipient**, **propagation path**, **checkpoints**, **acknowledgment states**, and **business rules if already committed**. Otherwise, cancelling is merely a UI state change while backend work keeps running.

### Three Distinct Meanings to Separate

1. **Stop waiting:** The client stops waiting and returns control to the user. The server may still be running.
2. **Request processing halt:** Client/middleware sends cancel or closes the stream; server, worker, DB driver, or SDK can observe the signal and cooperatively stop at supported points.
3. **Cancel business outcome:** Requires an explicitly defined transition/compensation. Cancelling the wait does **not** automatically erase a payment, issue a refund, restore stock, or roll back a committed transaction.

In many runtimes, cancellation is **cooperative**: the task checks a token/interrupt/deadline, forwards it to subcalls, closes supporting resources, and exits cleanly. CPU-bound code that never checks signals, non-cancellable I/O, already-accepted remote calls, or already-dispatched messages may not stop immediately.

### Cancellation in Java

For tasks running on an `ExecutorService`, **`Future.cancel(true)`** can request interrupting the executing thread; the code must handle interruption properly:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<?> task = executor.submit(() -> {
    try {
        for (int part = 0; part < 100; part++) {
            if (Thread.currentThread().isInterrupted()) {
                return; // Cooperative stop checkpoint
            }
            processPart(part);
            Thread.sleep(20); // Example interruptible wait
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        // Clean up resources if needed; do not continue producing side effects.
    }
});

// On the coordinating thread:
task.cancel(true); // Sends cancellation request; does not guarantee remote work rolled back.
executor.shutdown();
~~~

In this example, `processPart` is an illustrative application method. If it called Payment Service and Payment already committed, interrupting only affects the local thread; Payment has no obligation to auto-rollback. Some libraries/drivers support request abortion; verify their specific semantics.

**Technical Note:** Do not assume every `Future` handles interrupts identically. For example, the `mayInterruptIfRunning` flag on `CompletableFuture.cancel` does not guarantee interrupting the executing worker thread. HTTP clients, reactive pipelines, streams, and drivers each have their own cancellation mechanisms. To trust cancellation reached a target layer, observe evidence from that layer.

### Propagating Cancellation Down a Call Chain

~~~mermaid
flowchart LR
    U["User / API client"] --> A["Gateway"]
    A --> O["Order"]
    O --> I["Inventory"]
    O --> P["Payment"]
    U -. "Cancel / deadline" .-> A
    A -. "Propagate cancel / budget" .-> O
    O -. "Propagate when supported" .-> I
    O -. "Propagate when supported" .-> P
~~~

Closing an HTTP response at the gateway does not guarantee automatic cancellation of database queries or background tasks. Each layer needs explicit mechanisms to:

- Avoid starting **unstarted** child calls once budget has expired.
- Forward deadlines/cancellations via supporting libraries.
- Invoke explicit cancel/abort APIs when work can still stop.
- Ensure locks, threads, connections, subscriptions, and resources are released.
- Classify results as **`CANCEL_REQUESTED`**, **`CANCELLED`**, **`ALREADY_COMPLETED`**, or **`UNKNOWN`**, per contract.
- Never report an operation with side effects as cancelled without confirmation.

### Race Condition: Cancelling Right at Commit Time

Suppose a user clicks **Cancel Payment** right as Payment finishes:

~~~text
t = 0       Payment begins creating transaction
t = 200 ms  User clicks Cancel
t = 210 ms  Order sends cancellation signal
t = 220 ms  Payment commits charge
t = 230 ms  Payment receives cancel signal (too late)
~~~

In this scenario, you cannot rely solely on button-click timestamps or message-send order to claim the charge did not happen. Design must specify a **point of no return**. Once past that point, options include returning **`ALREADY_COMPLETED`** or initiating a separate compensating workflow such as a refund, with its own states and confirmations.

**Cancellation is not compensation.** Cancellation attempts to prevent further work; compensation remedies the effects of completed work. A refund is a new transaction with its own policy, idempotency, and failure modes; never call it an "automatic rollback".

## 7. How Do Timeouts, Retries, and Cancellation Interact?

Three key coordination rules apply:

**Rule 1 — Deadlines terminate retry eligibility.** Once the overall deadline expires or the user cancels, do not keep retrying as if nothing changed. Only a explicitly authorized background workflow may proceed after the HTTP request ends.

**Rule 2 — Cancellation does not replace idempotency.** A cancel signal may arrive after the first attempt already caused a side effect. If retries of the old request or recovery jobs still exist, idempotency keys and reconciliation are still required.

**Rule 3 — Uncertain outcomes need explicit states.** A timeout can produce **`PENDING/UNKNOWN`** at Order. The system subsequently queries Payment by transaction reference or receives result events. Never mark business **`FAILED`** solely from a client timeout unless the contract guarantees no side effect could occur after timeout.

### Scenario Matrix

| Scenario | Appropriate Behavior | Common Mistake |
|---|---|---|
| `GET` Inventory times out, 700 ms left and backend healthy | Retry up to policy limit with backoff/jitter within budget | Infinite retries or every layer retrying independently |
| `POST` Payment times out, idempotency key `K` present | Query status or retry with same `K` per contract | Generating a new key and creating a second charge |
| Server returns 429 + `Retry-After` exceeding deadline | Stop retrying and return appropriate overload signal | Sleeping past deadline then retrying |
| User closes page while task awaits DB query | Cancel cancellable branches, release resources | Claiming database and remote tasks rolled back |
| User cancels after Payment committed | Return completed status or start refund workflow | Marking `CANCELLED` while leaving charge unreconciled |
| Message arrives twice after recovery | Deduplicate/idempotent consumer, monotonic state | Treating every event as new and re-issuing side effects |
| Dependency suffers widespread outage | Cap attempts, concurrency, and trip circuit breaker | Increasing retries and exhausting dependency further |

### Who Owns Which Responsibility?

A typical layered ownership split:

- **Client/UI:** Displays waiting states, allows users to request cancellation, and never assumes timeouts equal business failure.
- **API gateway:** Enforces request bounds, auth, rate limits, and forwards budget metadata where appropriate; avoids independently retrying mutating operations.
- **Application service:** Holds business deadlines, decides retryable operations, assigns idempotency keys, manages `UNKNOWN/PENDING` states, and triggers reconciliation.
- **Dependency client/SDK:** Implements connect/request timeouts, abort/cancel, and controlled attempt counts; avoids silent hidden retries that exceed policy.
- **Dependency server/worker:** Enforces idempotency, honors deadlines where feasible, publishes committed status, and supports status queries/reconciliation.

Responsibility boundaries must be documented in API contracts and architectural decisions so client, server, and infrastructure teams do not make conflicting assumptions.

## 8. Java Example: Overall Budget and Controlled Retries for GET

This Java 21 example uses **`java.net.http.HttpClient`** to read stock counts from Inventory. This is a `GET` assumed to produce no business side effects. The example explicitly includes **connect timeout**, **per-attempt timeout**, **overall budget**, **maximum of three attempts**, **full jitter**, and **not catching interrupts to retry**.

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class InventoryGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(200))
            .build();

    public String getInventory(URI uri, Duration totalBudget)
            throws IOException, InterruptedException {

        if (totalBudget.isNegative() || totalBudget.isZero()) {
            throw new IllegalArgumentException("totalBudget must be positive");
        }

        final long started = System.nanoTime();
        final long totalNanos = totalBudget.toNanos();
        IOException lastFailure = null;

        for (int attempt = 1; attempt <= 3; attempt++) {
            long remaining = totalNanos - (System.nanoTime() - started);
            if (remaining <= 0) {
                throw new HttpTimeoutException("Overall budget exhausted");
            }

            long perAttemptNanos = Math.min(
                    remaining,
                    Duration.ofMillis(450).toNanos()
            );
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofNanos(perAttemptNanos))
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString()
                );

                int status = response.statusCode();
                if (status == 200) {
                    return response.body();
                }

                // Example: retry only select transient gateway/server errors.
                if (status != 502 && status != 503 && status != 504) {
                    throw new IOException("HTTP " + status + ": no retry");
                }

                // Do not ignore server wait directives.
                if (response.headers().firstValue("Retry-After").isPresent()) {
                    throw new IOException(
                            "Retry-After requires a separate scheduling policy"
                    );
                }

                lastFailure = new IOException("Temporary HTTP " + status);
            } catch (HttpTimeoutException | ConnectException ex) {
                // For pure GET, retry is possible while budget remains.
                lastFailure = ex;
            }

            if (attempt == 3) {
                break;
            }

            long left = totalNanos - (System.nanoTime() - started);
            if (left <= 0) {
                break;
            }

            long upperMs = Math.min(200L, 50L * (1L << (attempt - 1)));
            long jitterMs = ThreadLocalRandom.current()
                    .nextLong(upperMs + 1);
            long delayNanos = TimeUnit.MILLISECONDS.toNanos(jitterMs);

            if (left <= delayNanos) {
                break;
            }

            // Interruptible; do not swallow cancellation signals.
            TimeUnit.NANOSECONDS.sleep(delayNanos);
        }

        if (lastFailure != null) {
            throw lastFailure;
        }
        throw new HttpTimeoutException("Request did not complete");
    }
}
~~~

**How to read the example:**

- **`HttpClient.connectTimeout(200 ms)`:** Bounds connection establishment per Java `HttpClient` semantics; does not replace request timeouts.
- **`HttpRequest.timeout`:** Each attempt is capped at 450 ms or remaining overall budget, whichever is smaller. Scope strictly follows Java `HttpClient` API semantics and does not assume server-side work stops.
- **`System.nanoTime()`:** Measures elapsed time in-process, avoiding dependency on adjustable wall clocks. Example budgets should be small finite `Duration`s; real applications must validate input bounds.
- **Maximum three attempts:** Includes the initial attempt. Backoff is randomized within an exponentially growing, capped window.
- **`InterruptedException` propagates:** If the thread is interrupted during a call or sleep, the retry loop aborts. The caller is responsible for handling cancellation and cleanup.
- **`Retry-After`:** The example halts and delegates to higher-layer scheduling rather than retrying prematurely. Real apps can parse `Retry-After` (seconds or HTTP-date), check deadlines, and check rate limits before scheduling.
- **Other errors:** Thrown immediately; do not assume every `IOException` or `500` is transient.

**Pattern Limitations:** This is instructional code showing a minimal policy without circuit breakers, system-wide retry budgets, metrics/tracing, test clocks, async cancellation, or cross-hop deadline propagation. When using resilience libraries or HTTP clients with built-in retries, verify you do not accidentally **stack another retry layer**. Never copy this `GET` policy verbatim to `POST` Payment.

### Sketch for Mutating POST Operations

For payment-creation `POST`, the centerpiece is passing the same **logical operation ID** across all attempts. Conceptual flow:

~~~text
operationId = generated once per business request
idempotencyKey = stable identifier bound to operationId

send POST with idempotencyKey
if definitive outcome received:
    persist outcome and finish
if timeout or connection error:
    check remaining deadline
    query status by operationId if API supports it
    if still indeterminate and policy allows:
        retry with the EXACT SAME idempotencyKey
    if still indeterminate:
        keep PENDING/UNKNOWN and enqueue for reconciliation
if user requests cancel:
    stop unnecessary attempts
    determine whether point of no return has passed
    if already committed, use separate compensation workflow (if allowed by business rules)
~~~

Correctness depends on the implementation of **Payment server** and the external provider, not Order alone. A key works only when properly validated and persisted by the server.

## 9. Message Broker and Background Job Contexts

A queued message typically has no caller sitting idle waiting for an HTTP response. Therefore, separate the **user request time limit** from the **background business lifecycle**.

For example, Order accepts a request and returns **`202 Accepted` + `orderId`**, after which the saga continues:

1. API saves Order as `PENDING` alongside an outbox record.
2. Worker publishes a stock-reservation message.
3. Inventory processes and publishes its outcome.
4. Payment executes the next step.
5. Order updates to `CONFIRMED` or `FAILED`/`CANCELLED` per business rules.
6. User reads status via `GET` or receives notifications.

An initial HTTP timeout only bounds how long the client waits for **acceptance acknowledgment**; it does not stop the background saga. Workers can have their own timeouts, broker retries, business deadlines, and stuck-state recovery mechanisms.

### Message Retries Differ from HTTP Request Retries

Brokers typically redeliver when a consumer fails to ACK or crashes. Consumers need:

- Message and business-operation IDs for safe duplicate handling.
- Distinction between transient errors and permanent data errors.
- Delayed retries, maximum retry counts, and dead-letter queues (DLQ) where appropriate.
- Monitoring of retry counts, message age, queue depth, and processing duration.
- Controlled replay/reconciliation mechanisms that avoid duplicating side effects.

**Background job cancellation** typically requires a command/event carrying the job ID plus a state machine. A `CancelRequested` command may be processed later than `JobCompleted`. Workers must enforce valid transitions; you cannot assert cancellation simply by publishing an event.

An illustrative state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Worker picks up job
    PENDING --> CANCELLED: Cancelled before start
    RUNNING --> CANCEL_REQUESTED: Cancel requested
    RUNNING --> COMPLETED: Finished processing
    RUNNING --> FAILED: Definitive failure
    CANCEL_REQUESTED --> CANCELLED: Stopped safely
    CANCEL_REQUESTED --> COMPLETED: Past point of no return
    CANCEL_REQUESTED --> FAILED: Error during handling/reconciliation
    COMPLETED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

The diagram shows common transitions; each domain must define transactions, valid transitions, and cancel-command responses. For payments, after **`COMPLETED`** there can be a separate **`REFUND_REQUESTED`/`REFUNDED`** flow; do not merge refunds into `CANCELLED`.

## 10. Observing and Investigating: Knowing Whether Timeouts, Retries, and Cancellations Truly Happened

A system should answer at least three questions: **why did we retry? what effect did retries cause? how far did cancellation actually execute?**

Telemetry should carry **correlation/trace IDs**, logical operation IDs, attempt numbers, dependency names, deadlines/remaining budgets, timeout outcomes, and business states. Never log secrets, tokens, or sensitive payment details.

### Useful Metrics and Events

| Signal | Interpretation | What to Watch |
|---|---|---|
| request latency p50/p95/p99 by route/dependency | Median and tail latency distributions | Rising p99 can signal early overload |
| timeout count/rate | Frequency of wait-limit breaches | Distinguish connect, request, queue, and overall timeouts |
| retry attempts per operation | Request amplification factor | Spikes isolated to specific dependencies? |
| retry success rate | Are retries actually rescuing requests? | If most still fail, retries may be causing harm |
| retry budget used | Retry cost relative to baseline traffic | Prevents runaway retry storms |
| 429/503 and `Retry-After` | Dependency overload signals | Are clients ignoring `Retry-After`? |
| cancellation requested/observed/acknowledged | Steps of the cancellation lifecycle | Requested does not equal completed |
| pending/unknown business operations | Requests with indeterminate outcomes | Need reconciliation and backlog alerts |
| idempotency replay/conflict | Duplicate requests and payload mismatches | Protects side effects and exposes buggy clients |
| queue age, DLQ count, compensation failures | Background processing health | Stuck jobs requiring operator intervention |

When designing metrics, avoid putting **`orderId`, `paymentId`, or `customerId`** into Prometheus labels due to unbounded cardinality; keep them in structured logs and controlled traces. Aggregate metrics by service, route, error type, or dependency, then use traces/logs to drill into individual transactions.

### Example Event Sequence for One Operation

~~~text
operationId=O-101 attempt=1 dependency=payment event=request_started
operationId=O-101 attempt=1 dependency=payment event=client_timeout
operationId=O-101 event=status_unknown action=reconcile
operationId=O-101 event=payment_status_found status=SUCCEEDED
operationId=O-101 event=order_confirmed
~~~

This log shows the client timed out yet the transaction **succeeded upon reconciliation**. Looking solely at `client_timeout` and automatically rolling back the Order would put the system into an invalid state. Trace spans should show parent/child relationships, timing, and errors; business logs remain necessary because traces do not replace persisted state.

## 11. Testing Boundaries in Practice

Below are scenarios to simulate. Each test must verify **responses**, **final business state**, **side-effect count**, and **resource consumption**.

| Scenario | Setup | Expectation |
|---|---|---|
| Connect timeout | Dependency refuses/drops connection setup | Ends within budget, retries bounded |
| Response slower than per-attempt timeout | Server is slow yet still running | Client times out; do not assume server did not commit |
| Server commits then response is lost | Drop response after DB commit | Retry with same key creates no second side effect |
| Transient 503 | Fails 1–2 attempts then recovers | Can succeed within deadline with backoff |
| 429 + long `Retry-After` | Dependency advertises rate limit | Client neither storms retries nor breaches overall deadline |
| 400/403 errors | Invalid input or permissions | No retry and root cause preserved |
| Multi-layer concurrent retries | Client and gateway enable overlapping policies | Detect and eliminate attempt amplification |
| User cancels before task starts | Task still sitting in queue | No new work started, explicit cancel status |
| Cancel while task is running | Insert token/interrupt checkpoints | Task stops cooperatively, releases resources cleanly |
| Cancel arrives after commit | Delay cancel message | Returns `ALREADY_COMPLETED` or initiates intentional compensation |
| Duplicate event / lost ACK | Broker redelivers message | Consumer does not multiply side effects |
| Extended dependency outage | Continuous timeouts/503s | Retry budget, concurrency limits, and circuit breaker protect system |

### Step-by-Step Hands-On Exercise

**Step 1 — Design the contract.** Build a `GET /inventory/{sku}` endpoint and a `POST /payments` endpoint. Document error categories, timeouts/deadlines, retry conditions, idempotency keys for POST, and a payment-status query API.

**Step 2 — Inject controllable faults.** Simulate 100/300/700 ms latency, connection failures, 503, 429, and dropped responses after commit. Trace one logical operation ID across every attempt.

**Step 3 — Enforce budgets.** Give the user request a 2-second deadline. Ensure calls and backoffs never exceed remaining budget. Measure actual elapsed time and explain discrepancies versus configuration.

**Step 4 — Exercise cancellation signals.** Have the client cancel while a worker is waiting or mid-step. Compare three states: client stopped waiting, worker actually stopped, and whether business state already committed.

**Step 5 — Reconcile.** Simulate Payment charging successfully while Order times out. Verify logic does not double-charge, Order updates accurately after querying status, and an alert fires if a transaction stays `UNKNOWN` too long.

**Expected deliverables:** sequence diagrams illustrating failure paths, timeout and retry policy table, sample code with stable IDs, output logs/traces, test results, and a short ADR explaining trade-offs.

## 12. Common Misconceptions

**Misconception 1: "A timeout means the server did nothing."**  
False. A timeout primarily asserts the caller did not get an answer in time. The server may have committed or kept executing.

**Misconception 2: "Retries always make requests more reliable."**  
False. Retries can duplicate side effects and multiply load when dependencies are overloaded. They help only when recovery is plausible, operations are safe, and policies are bounded.

**Misconception 3: "GET is always safe, POST is always forbidden to retry."**  
Oversimplified. By HTTP contract, GET is expected to be safe for reads, though actual implementations must honor that contract. POST can be safely retried if the server enforces idempotency with stable operation IDs. Classify by **business semantics**, not HTTP method name alone.

**Misconception 4: "Sending an idempotency key from the client is enough."**  
False. The server must enforce uniqueness, handle in-flight requests, validate payloads, persist results, and coordinate with external side effects.

**Misconception 5: "Cancelling a Future cancels the request to Payment."**  
False. Local cancellation/interruption does not guarantee remote execution stops; even if the remote receives a signal, commit may already have happened.

**Misconception 6: "Cancelling a request equals a rollback."**  
False. You must know which transactions have not committed, storage rollback mechanics, and which external side effects require compensation.

**Misconception 7: "Having each service set a 2-second timeout is enough."**  
False. Sequential calls, queues, and backoffs can push end-to-end duration well beyond 2 seconds. You need an overall deadline and budget propagation.

**Misconception 8: "Set ultra-short timeouts to fail fast."**  
False. Ultra-short timeouts cause false timeouts, increase retries, and can amplify load. Proper fail-fast relies on measurements and overload policies.

**Misconception 9: "Message brokers guarantee exactly-once payment."**  
False. Broker delivery semantics, database commits, and external provider side effects are distinct transaction boundaries. Consumer idempotency and reconciliation remain mandatory.

**Misconception 10: "When a user clicks Cancel, the UI can immediately report cancellation succeeded."**  
Insufficient. The UI can report **cancellation request received**, then update once the backend confirms `CANCELLED` or returns `TOO_LATE`/`ALREADY_COMPLETED`.

## 13. Review Questions

1. Why does a timeout error from the Payment API not prove payment failed? Name at least three states the server might be in.
2. How do connect timeout, response timeout, and overall deadline differ? Give an example where one timeout type fails to bound end-to-end latency.
3. If the frontend needs a result in 2 seconds and Order calls two sequential dependencies, how do you allocate and propagate remaining budget?
4. Why are 503s often candidates for retry, whereas retrying 400 or 403 verbatim is usually futile?
5. If client, gateway, and Order each allow three attempts, how can attempts reaching the deepest dependency multiply?
6. What two distinct problems do exponential backoff and jitter solve? What happens if all clients retry on the exact same cadence?
7. When a POST times out after commit, what roles do idempotency keys and status queries play? What happens if each retry generates a new key?
8. Distinguish **cancel requested**, **cancel acknowledged**, **cancel completed**, and **business compensated**.
9. Why cannot calling `Future.cancel(true)` serve as proof that a remote payment rolled back?
10. How can a redelivered event after a worker ACK failure cause duplicate side effects? What must the consumer persist to detect it?
11. When a user cancels right around Payment commit, what state machine prevents Order from reporting incorrect state?
12. Which metrics, traces, and business states help determine whether retries are saving the system or pushing it into overload?

## 14. Checklist for Applying to a Microservices Flow

Before deploying timeouts/retries/cancellation for a business flow, document:

- [ ] **Overall deadline:** How long will users or the business wait in total, and who enforces it?
- [ ] **Layered timeouts:** What parts do connect, request, queue, database, and worker timeouts measure?
- [ ] **Budget propagation:** Does every hop receive and honor remaining budget?
- [ ] **Retry owner:** Who is allowed to retry, up to how many attempts, and on which error types?
- [ ] **Load protection:** Are backoff, jitter, `Retry-After`, retry budgets, and concurrency limits in place?
- [ ] **Idempotency:** How are stable operation IDs, uniqueness, concurrent duplicates, and cached responses guaranteed?
- [ ] **Unknown outcomes:** How are timeouts after commit detected and reconciled?
- [ ] **Cancellation:** Which layers does the signal traverse, where does it stop, and who acknowledges it?
- [ ] **Point of no return:** Once committed, what state or compensation does cancellation trigger?
- [ ] **Background tasks:** How does HTTP request expiration affect background sagas/jobs?
- [ ] **Observability:** Are attempts, timeout types, request/deadline IDs, cancellation states, side effects, and reconciliation outcomes visible?
- [ ] **Failure testing:** Have timeout-after-commit, lost responses, 429, 503, cancel-after-commit, and duplicate messages been tested?

## 15. Connections to Other Microservices Topics

- **Service communication and API contracts:** Retries, timeouts, and cancellation are part of the communication contract; they cannot be chosen independently of REST/gRPC/events.
- **Data ownership and transactions:** Timeouts after commit create uncertain states; idempotency, outbox, and transaction boundaries protect business invariants.
- **Sagas and eventual consistency:** Mid-saga cancellation may require compensation, reconciliation, and observable intermediate states.
- **Resilience:** Circuit breakers, bulkheads, rate limits, and backpressure limit retry damage when dependencies destabilize.
- **Observability:** Traces, metrics, logs, and business states provide evidence distinguishing network faults from delayed successes.
- **Capacity planning and SLOs:** Timeouts and retries directly impact tail latency, resource usage, cost, and error budgets.
- **Security:** Deadlines/IDs and cancel signals must be authenticated and bounded; prevent external clients from imposing arbitrary deadlines or cancelling others' jobs.

**Conclusion:** Timeouts **bound waiting**, retries **recover select transient faults**, and cancellation **stops unneeded work where supported**. All three have boundaries in a distributed world: outcomes can remain ambiguous, side effects may have occurred, and cancellations may arrive too late. Sound architecture combines **deadlines + conditional retries + idempotency + cooperative cancellation + business state + reconciliation + observability**, validated against real failure scenarios.
