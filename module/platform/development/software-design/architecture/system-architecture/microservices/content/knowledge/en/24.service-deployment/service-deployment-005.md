# Stopping Incoming Requests and Completing In-Flight Work Before Shutdown

> **Topic:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Group:** Service Deployment  
> **Focus:** Graceful shutdown, connection draining, stopping new work intake, awaiting active work completion, saving checkpoints, and releasing resources within allowed time budgets.

## 1. Problem Statement: A Process Must Stop While Users Are Still Actively Using the Service

During rolling deployments, autoscaling scale-in, host maintenance, or termination signals, an instance often still has active HTTP requests, messages, jobs, or transactions in progress. If the process terminates abruptly, those requests can drop connections, roll back transactions, leave received events unfinished, or finish external work without persisting the outcome.

Consider a Checkout service processing an order:

~~~text
Client
  |
  | POST /orders
  v
Load Balancer / Gateway
  |
  v
Checkout Pod A
  |
  +--> Check inventory
  +--> Send payment request
  +--> Save order status
  +--> Emit OrderCreated event
~~~

Right while Pod A awaits Payment, Kubernetes decides to replace Pod A with a new version. If the process is force-killed immediately, the client may see an error even though Payment already recorded the transaction. Retrying from the client risks double-charging. Meanwhile, another consumer might have received an event without committing its checkpoint.

**Graceful shutdown** is the deliberate progression of an instance from serving to stopped: **rejecting new work, giving active work a chance to finish, handing off or persisting unfinished state, closing resources, and only then exiting**.

This capability does not guarantee every request finishes in all circumstances. Power loss, OOM kills, node crashes, `kill -9`, or exhausted termination deadlines can still cut processes short. Therefore, graceful shutdown must pair with idempotency, transactions, retries, and crash-recovery mechanisms.

## 2. Distinguishing Easily Confused Terms

| Term | Meaning | Example |
|---|---|---|
| Graceful shutdown | Controlled stop prioritizing completion of active work | Server stops accepting requests and waits for current ones |
| Graceful termination | Instance termination orchestrated by platform/ops | Kubernetes replacing Pods during a rollout |
| Connection draining | Stopping new connections/requests to an instance while existing ones wind down | LB stops routing new requests to a shutting-down Pod |
| Quiescing | Moving a component into a state that accepts no additional new work | Worker stops claiming new jobs |
| In-flight work | Work already accepted that has not reached a durable completion boundary | Request writing to DB or message mid-processing |
| Readiness | Should this instance receive new traffic? | Readiness=false while draining |
| Liveness | Is the process alive enough not to be considered hung? | During normal drain, liveness may stay true |
| Drain deadline | Maximum time limit allocated for finishing and cleanup | Wait 45 seconds before applying timeout policy |
| Forced termination | Terminating after budget exhaustion or failure | SIGKILL after exceeding grace period |
| Checkpoint / ack | Recording completed work per contract | Committing consumer offset after DB commit |

**"Stopping new work" does not mean "aborting all current work immediately."** Conversely, letting active work run indefinitely is not safe graceful shutdown either: rollouts can stall for hours, operators lose control over replica counts, and orchestrators will eventually force-kill.

Distinguish **stopping at the routing layer** from **stopping acceptance inside the process itself**. A load balancer may continue forwarding requests to a Pod for seconds after readiness flips due to propagation delays or existing HTTP keep-alive connections. Servers need internal policies for these "late-arriving" requests rather than relying solely on the orchestrator.

## 3. Goals and Limits of Graceful Shutdown

A well-designed shutdown mechanism aims to:

1. **Accept no new work** once draining begins, except internal calls needed to wrap up active work.
2. **Let accepted work finish** within a bounded deadline and return success only when contracted outcomes are met.
3. **Avoid losing data** if work cannot finish in time: messages redeliver, jobs re-lease, or transactions roll back safely.
4. **Prevent duplicate side effects** when clients, gateways, or consumers retry.
5. **Release resources in dependency order**, never closing databases/brokers before workers finish using them.
6. **Maintain observability**: track remaining requests, messages, jobs, and pending cleanup steps.
7. **Exit within the termination budget** so rollouts and scale-downs operate predictably.

You cannot promise "zero dropped requests" with a shutdown hook alone. Users close browsers, networks drop, or processes die suddenly. The accurate goal is **minimizing avoidable disruption and ensuring correctness when unavoidable interruptions still occur**.

### 3.1. Two Complementary Layers of Protection

**Layer 1 — Graceful path:** shift traffic elsewhere, reject new work, drain remaining tasks, close resources.

**Layer 2 — Crash recovery:** transactions, idempotency keys, durable queues, leases, checkpoints, outboxes, bounded retries, and reconciliation to handle uncontrolled termination.

With only Layer 1, a power outage can still double-charge payments. With only Layer 2, routine rollouts cause unnecessary client errors.

## 4. Instance Lifecycle State Machine

Illustrative state machine:

~~~text
STARTING
  |
  | Load configs, connect dependencies, warm up
  v
READY / SERVING
  |
  | Receive termination signal or drain command
  v
DRAINING
  |
  +-- Report not ready for new traffic
  +-- Close in-process new-work gates
  +-- Stop polling/claiming new messages and jobs
  +-- Await in-flight work up to bounded timeout
  +-- Commit checkpoints/acks/lease releases after commits
  |
  +----> Budget exhausted: execute safe timeout policy
  |
  v
STOPPING
  |
  +-- Close consumers, connections, pools, telemetry
  +-- Finish cleanup within remaining budget
  v
TERMINATED
~~~

**READY / SERVING:** health/readiness permits traffic; workers may claim new work.

**DRAINING:** instance stays alive to finish prior requests yet refuses new workload. Metrics/logs must reflect this state and return appropriate responses if late requests arrive.

**STOPPING:** application releases resources after dependent components stop or reach deadlines.

**TERMINATED:** process exits. No unmanaged background threads should linger and keep the JVM alive unexpectedly.

### 4.1. Necessary Conditions Before Exiting

Do not count HTTP requests alone:

~~~text
safeToStop =
    HTTP in-flight = 0
AND message handlers in-flight = 0
AND leased jobs completed or handed off safely
AND transactions / checkpoints in valid state
AND essential cleanup finished
~~~

Exact criteria depend on application type. A pure HTTP API has no message consumers; a pure Kafka worker needs no HTTP connection draining. Tailor criteria per workload to avoid meaningless waits.

### 4.2. Define What "Work Completed" Means

Examples of completion boundaries:

- HTTP read: response processed and finished per web server semantics; socket close must be interpreted within network error context.
- HTTP order write: order transaction committed and response properly constructed.
- Event consumer: durable side effect or deduplication marker committed, followed by ack/checkpoint per contract.
- Outbox publisher: broker confirmed event per required durability; outbox status updated safely.
- Batch job: checkpoint durable enough to resume, or entire job finished and persisted.
- Saga: business transition committed; pending next steps durably recorded.

Returning HTTP 200 before transaction commit or acking messages before saving results breaks completion boundaries and complicates shutdown recovery.

## 5. Receiving and Propagating Shutdown Signals

In Linux/container environments, processes typically receive `SIGTERM` for controlled shutdown. If they do not exit within the grace period, the runtime sends `SIGKILL` or forcibly terminates the process.

Design sequence:

1. Orchestrator or controller decides to retire an instance.
2. Routing status updates: instance should no longer receive new requests.
3. Application transitions to DRAINING and closes new-work intake.
4. Accepted requests/jobs/messages finish or enter recoverable states.
5. Close consumers, schedulers, producers, DB/client pools, and other resources in dependency order.
6. Flush telemetry with a bounded timeout, log shutdown event, and exit.
7. If budget expires, runtime force-kills; system recovers unfinished work via durable mechanisms.

**Never assume the entire flow is synchronous.** EndpointSlice, service mesh, ingress controllers, external LBs, and clients holding old connections observe changes at different times. Draining budgets must account for routing propagation latency.

### 5.1. SIGTERM, SIGINT, and SIGKILL

- `SIGTERM`: signal asking the process to stop; app can catch it to initiate shutdown.
- `SIGINT`: typically triggered by Ctrl+C; often handled similarly by runtimes/apps.
- `SIGKILL`: process has zero opportunity to run shutdown hooks or close transactions in app code.

On the JVM, shutdown hooks run during normal runtime-supported terminations, not on forced kills or host power loss. Never rely on shutdown hooks as an exactly-once guarantee for business side effects.

### 5.2. Shutdown Triggers Should Be Idempotent

Signals can arrive repeatedly via multiple paths: `SIGTERM`, admin endpoints, actuator lifecycle, or orchestrators. `beginDrain` should perform a **one-way state transition** safely callable multiple times without spawning competing pool closures or cleanup threads.

Example:

~~~text
if transition READY -> DRAINING succeeds:
    start drain procedure
else:
    return current drain status
~~~

Never reopen READY on the same process just because an admin changed their mind after resources began closing. To cancel a rollout, orchestrate instances at the deployment level rather than trying to resurrect a terminating process.

## 6. Connection Draining at Gateways, Ingress, and Load Balancers

### 6.1. Expected Flow

~~~text
                      Before drain             During drain

Client  ------> LB ---> Pod A (ready)      LB -X-> Pod A (not ready)
                  \--> Pod B (ready)        \-----> Pod B (ready)

                                  Pod A
                            +----------------+
                            | in-flight = 12 |
                            | accepting = no |
                            | finish requests|
                            +----------------+
~~~

The load balancer must stop picking Pod A for **new requests**. However, existing connections come in several forms:

- HTTP/1.1 keep-alive: one TCP connection carries sequential requests over time.
- HTTP/2 and gRPC: one connection multiplexes concurrent streams.
- WebSocket: connections can remain open for hours.
- Server-Sent Events (SSE): long-lived response streams.
- Long polling: requests intentionally wait for extended durations.

Removing an endpoint from routing tables does not automatically sever open connections immediately. Verify exact behavior for your web server, ingress/LB, service mesh, and protocol.

### 6.2. New Requests Arriving While Already Draining

Two categories exist:

**Accepted before drain:** prioritize completing within deadline; never abort mid-transaction solely because readiness changed.

**Started after drain:** should route elsewhere via LB. If one still reaches a draining Pod, the server can fast-reject with an appropriate status—e.g., `503 Service Unavailable` with `Retry-After` if policy permits—or follow container graceful handling. Never encourage clients to blindly retry non-idempotent POSTs without an idempotency key.

If all replicas drain simultaneously leaving zero available targets, new requests have nowhere to go. Thus deployment strategy and minimum availability matter just as much as shutdown hooks.

### 6.3. HTTP/2, gRPC, and WebSockets

**HTTP/2/gRPC:** draining can send `GOAWAY` frames telling clients to open new connections instead of starting new streams on the old connection, while letting active streams complete within limits. Exact behavior depends on server/framework; test with real clients.

**WebSocket:** send an application-level "server maintenance imminent" message and a clean close frame so clients reconnect; you cannot wait indefinitely for every socket. Clients need reconnect backoff/jitter and subscription recovery.

**SSE/long polling:** close connections cleanly and direct clients to reconnect per protocol. Support resume cursors/`Last-Event-ID` or checkpoints when zero event loss is required.

**Streaming uploads/downloads:** for large transfers, consider duration limits, resumable transfers, and deadline-expiration policies. Never inflate termination grace periods excessively just to rescue unresumable long streams.

### 6.4. Sidecars and Co-Located Pod Dependencies

In a service mesh, the app may rely on a sidecar proxy for outbound network calls while draining. If the proxy terminates before the app finishes requests, app graceful shutdown still fails. Verify sidecar lifecycle ordering and drain timings on your exact infrastructure version; never assume automatic coordination.

## 7. Kubernetes: Pod Termination, Readiness, and Grace Periods

Kubernetes handles Pod deletion across a grace period—30 seconds by default unless configured otherwise. During termination, the Pod's endpoint transitions to stop receiving normal Service traffic, subject to propagation latency.

If a container defines a `preStop` hook, it runs before `TERM` is sent, and **hook execution time counts inside the termination grace period**. Once `preStop` finishes, the runtime sends the termination signal per container lifecycle. If the process hasn't exited after the grace period, the runtime force-kills it.

Illustrative timeline with `terminationGracePeriodSeconds = 90`:

~~~text
0s       Pod termination begins
         Endpoint routing starts updating
         preStop hook (if any) executes
         |
~5s      App receives SIGTERM (if preStop took 5s)
         |
         | Stop accepting / drain in-flight work
         |
~65s     App shutdown phase limit
         |
         | Cleanup / close resources / flush telemetry
         |
90s      Kubernetes termination grace period expires
         May be force-killed if still running
~~~

Milestones are budgeting examples; actual timing depends on hooks, processes, runtime, and orchestrator. Never allocate 90 seconds of business processing inside a 90-second budget: leave margin for propagation, multi-component shutdown, and jitter.

### 7.1. Readiness vs. Liveness

- **Readiness=false:** tells load balancers or Kubernetes Services not to pick the Pod for new traffic.
- **Liveness=false:** signals the platform to restart the container if checks fail; never turn normal draining into a liveness failure arbitrarily.
- **Startup probe:** covers slow-starting services; does not replace drain logic.

The app should reflect DRAINING in readiness or equivalent routing signals. Still, never treat readiness as the sole gate: stale routes, connection reuse, or proxies can deliver requests for a short overlap window.

### 7.2. Example Kubernetes Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: checkout
          image: example/checkout:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
~~~

This manifest is illustrative and needs resource requests/limits, container security, configs, secrets, metrics, and production deployment rules. `maxUnavailable: 0` helps keep replicas available during rollout within cluster limits; it cannot prevent downtime if dependencies or nodes fail globally.

This example assumes Actuator endpoints are enabled, health probes configured, and paths appropriately secured/restricted. Never copy paths blindly if your app uses a custom `context-path` or separate management port.

### 7.3. Should You Use a preStop Sleep?

Some deployments use `preStop` to delay `SIGTERM`, giving endpoint updates time to reach load balancers. This can reduce late requests hitting shutting-down instances where routing propagation lags noticeably.

However, sleeps carry limitations:

- They consume part of the grace period.
- Fixed durations cannot measure actual LB propagation.
- Sleeping alone neither stops message/job consumption nor handles in-flight work.
- If `preStop` hangs or runs too long, the process risks force-kill before finishing shutdown.

Use it only when measured propagation lag in your infrastructure justifies it, and budget that duration inside the termination window. The web server still needs proper shutdown lifecycle handling. Never treat `sleep 30s` as a substitute for graceful shutdown.

### 7.4. Rolling Upgrades Require Enough Capacity

While Pod A drains and the new Pod isn't ready yet, traffic shifts onto Pod B. If Pod B lacks capacity, even flawless draining triggers cascading timeouts.

Account for real readiness, `maxSurge`, `maxUnavailable`, `PodDisruptionBudget` within applicable scopes, rollout velocity, autoscaling lag, DB connection counts, and headroom. Voluntary disruptions can be bounded by PDBs, yet PDBs cannot stop every form of Pod loss.

## 8. Spring Boot: HTTP Server Graceful Shutdown

Spring Boot supports graceful shutdown on embedded web servers depending on runtime capabilities. Common configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 60s
~~~

Meaning:

- **server.shutdown=graceful:** instructs supported web servers to stop accepting new requests and let active requests finish when the application context closes.
- **spring.lifecycle.timeout-per-shutdown-phase:** timeout budget per Spring lifecycle phase; must fit inside Kubernetes termination grace period alongside other phases.

This handles part of the HTTP lifecycle, **not Kafka consumers, schedulers, custom executors, WebSocket sessions, workflows, or out-of-process transactions automatically**. Those components require explicit stop/drain handling.

Exact behavior for late-arriving requests during shutdown varies across Tomcat, Jetty, Reactor Netty, Undertow, and proxy/ingress setups. Check docs for your exact framework version and test on your target runtime.

### 8.1. Close Work Intake Before Closing Dependencies

A sensible sequence for apps running both HTTP and workers:

~~~text
Begin drain
   |
   +-- Stop accepting new HTTP business work
   +-- Stop schedulers from creating new tasks
   +-- Stop consumers from claiming/polling new messages
   |
   +-- Wait for accepted business operations
   +-- Commit transactions and checkpoints
   +-- Finish pending publisher flushes if required
   |
   +-- Close consumers and worker executors
   +-- Close HTTP/DB/broker clients and pools
   +-- Flush limited telemetry
   |
   +-- Exit
~~~

Closing the database connection pool too early breaks in-flight requests trying to persist data. Conversely, leaving schedulers running spawns endless new jobs so drain never reaches zero. Order teardown strictly by the service's dependency graph.

### 8.2. Shutdown Lifecycle in Spring

Spring manages bean lifecycles via `SmartLifecycle`, destroy methods, and context-close callbacks. Components actively pulling work should implement stop-intake and await-in-flight logic while respecting timeouts so shutdown never hangs forever.

When implementing `SmartLifecycle`, understand phase ordering and `stop(Runnable)`: for async stops, invoke the callback precisely once the component stops, otherwise the framework hits phase timeouts or closes dependent beans prematurely. Never add competing custom JVM shutdown hooks that race against Spring's lifecycle.

### 8.3. Application-State-Driven Readiness

Spring Boot Actuator exposes availability/readiness states; during shutdown, the app should stop advertising itself for traffic. Any custom readiness indicator must follow a single consistent drain state rather than mixing into liveness.

**Never let business endpoints and readiness endpoints block on the same long lock**, stalling probes during drain. Readiness must answer fast, whereas real draining can take seconds or minutes.

### 8.4. WebFlux and Asynchronous Calls

In reactive apps, a controller method can return a `Publisher` and finish executing asynchronously afterward. Tracking in-flight work by incrementing before returning the `Publisher` and decrementing in `finally` is wrong.

Attach counters/gates to the stream completion lifecycle—such as termination/cancellation signals—and distinguish response completion from committed internal work. Similarly, with Servlet async, exiting a filter does not imply async processing ended; hook proper completion listeners/callbacks.

## 9. Designing an Intake Gate and In-Flight Counter

When the framework handles graceful HTTP, you do not need a custom HTTP server. Still, at **business work** boundaries you may need a gate preventing new internal jobs once draining starts and tracking remaining operations.

### 9.1. Entry/Exit Rules

1. Allow requests/jobs to start only while state is `ACCEPTING`.
2. Increment the in-flight counter before executing work.
3. Re-check state to close the race between `enter` and `beginDrain`.
4. Decrement the counter precisely when work truly finishes (success, error, or safe cancellation).
5. On drain, close the gate and await counter reaching zero up to the deadline.

### 9.2. Java Example Using AtomicBoolean and AtomicInteger

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class WorkDrainGate {
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final AtomicInteger inFlight = new AtomicInteger();

    public WorkPermit enter() {
        if (!accepting.get()) {
            throw new RejectedExecutionException("Service is draining");
        }

        inFlight.incrementAndGet();

        // Prevent race: drain may have started after the first check.
        if (!accepting.get()) {
            inFlight.decrementAndGet();
            throw new RejectedExecutionException("Service is draining");
        }

        return new WorkPermit(this);
    }

    public void beginDrain() {
        accepting.set(false);
    }

    public boolean isAccepting() {
        return accepting.get();
    }

    public int inFlight() {
        return inFlight.get();
    }

    private void leave() {
        inFlight.decrementAndGet();
    }

    public static final class WorkPermit implements AutoCloseable {
        private final WorkDrainGate owner;
        private boolean closed;

        private WorkPermit(WorkDrainGate owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                owner.leave();
            }
        }
    }
}
~~~

Synchronous usage example:

~~~java
try (WorkDrainGate.WorkPermit ignored = gate.enter()) {
    // Validate input, run business logic, commit transaction.
    // Permit closes once work in this scope finishes.
    orderService.createOrder(command);
}
~~~

**Important example limitation:** `WorkPermit` is not thread-safe if the same instance is closed concurrently from multiple threads; ensure each permit has one owner closing it once. For async tasks, never wrap submission in `try-with-resources`, which releases the permit right after submit—close the permit inside the task's completion/cancellation callback. Where strict concurrency safety is required, guard double-close with an `AtomicBoolean`.

Never repurpose this gate as protocol authorization or retry logic; it solely represents **per-instance admission state for starting work**.

### 9.3. Bounded Drain Wait

Pseudocode:

~~~text
beginDrain()
stopAcceptingNewWork()
deadline = monotonicNow + drainBudget

while inFlight > 0 AND monotonicNow < deadline:
    wait for completion signal with bounded timeout

if inFlight == 0:
    close resources normally
else:
    record remaining work and apply safe timeout policy
    rely on durable recovery for unfinished operations
~~~

Avoid busy-spinning while waiting for `inFlight=0`; use condition variables, latches, or timed wait primitives. When the deadline hits, never call `System.exit(0)` prematurely before saving checkpoints or letting the framework close resources; coordinate shutdown phases cleanly.

## 10. How Must Kafka, RabbitMQ, and Message Queue Consumers Stop?

Stopping HTTP intake only protects client requests. Pods also run Kafka/RabbitMQ consumers or workers that keep pulling jobs even after HTTP readiness flips false, because consumer groups and brokers have independent lifecycles.

### 10.1. General Consumer Sequence

~~~text
DRAINING
   |
   +-- Stop claiming/receiving new deliveries per broker mechanism
   |
   +-- Wait for running handlers to finish
   |
   +-- Commit side effects / dedup markers
   |
   +-- Ack/commit checkpoints appropriately
   |
   +-- Close consumer / release group membership
   v
STOPPED
~~~

Crucially, **checkpoints advance only after work crosses the durability boundary**. With at-least-once delivery, messages can redeliver after crashes or rebalances; consumers must be idempotent.

### 10.2. Kafka Consumers

In Kafka, a consumer can fetch batches from `poll()` and dispatch them to worker pools. To drain:

- Stop dispatching new records to worker pools once draining starts.
- Track records handed to workers and per-partition completion status.
- Never commit offsets past any uncompleted record required by partition ordering.
- Complete side effects/transactions, then commit appropriate offsets.
- If pausing partitions, remember consumers still must poll to keep group membership; pausing and stopping polls indefinitely triggers rebalances.
- Close consumers via proper APIs/timeouts so the group reassigns partitions cleanly to other instances.

With Spring Kafka, rely on the Kafka listener container lifecycle, acknowledgment modes, and version-appropriate stop/pause support. Never call `close` arbitrarily from another thread or assume stopping the listener automatically flushes tasks offloaded to custom executors.

**Scenario example:** `poll()` receives offsets 100, 101, 102. Workers finish 101 and 102 while 100 still waits on the DB. Committing "done up to 102" contiguously risks skipping offset 100 on crash. Ensure in-order partition checkpoints or gap-safe completion tracking.

### 10.3. RabbitMQ and Acknowledgment Queues

With manual-ack brokers, typically cancel the consumer/subscription to stop new deliveries, finish active deliveries, and ack after committing side effects. If the channel/connection closes before ack, the broker requeues per its semantics. Handlers must tolerate redelivery and deduplicate.

Prefetch/concurrency caps how many messages sit in-flight during drain. Huge prefetch counts let one instance hoard messages, dragging out shutdown and delaying handoff to healthy consumers.

### 10.4. Retry Queues and Dead-Letter Queues

Transiently failing messages may use backoff retries. When an instance stops mid-retry, never keep retry state solely in RAM. Persist retry schedules or messages in a durable broker/store.

Moving a message to a DLQ does not mean the business flow finished. Maintain runbooks for inspection, controlled replay, and duplicate protection.

### 10.5. Transactional Outbox

If an API commits domain state and an outbox row in the same transaction, a separate relay can publish events even after the originating instance shuts down. Relays also need safe shutdown: never mark an outbox row "published" before broker confirmation per contract; crashing after publish but before marking can resend the event. Consumers must be idempotent.

This protects against abrupt shutdowns far better than firing in-memory events after DB commits.

## 11. Background Jobs, Schedulers, and Long-Running Tasks

Work outside HTTP/messaging also needs draining—batch imports, report generation, file syncing, emailing, cleanup, and cron jobs.

### 11.1. Stop Spawning New Jobs Once Intake Stops

Before awaiting in-flight work, halt schedulers from launching new jobs and workers from claiming new leases. If schedulers keep generating work, the in-flight counter never drops to zero.

In multi-replica systems, coordinate schedulers to prevent duplicates via distributed leases, leader election, or central schedulers. When one replica stops, another takes over only after old ownership ends or its lease expires.

### 11.2. Short Jobs vs. Long Jobs

**Short jobs:** can finish within the drain budget.

**Long jobs:** require checkpoints, safe cancellation, or handoff via durable queues/leases. You cannot expect a 45-minute job to finish inside a 60-second grace period.

Example importing 1 million rows:

~~~text
Job started
  |
  +-- Process batch 1 -> checkpoint row=10,000
  +-- Process batch 2 -> checkpoint row=20,000
  +-- ...
  +-- Drain signal
        |
        +-- Finish current bounded batch
        +-- Commit checkpoint
        +-- Release lease safely
        +-- Exit
  |
Next worker resumes from durable checkpoint
~~~

Checkpoints must match actually committed data. If a checkpoint claims row 20,000 while DB committed only to 19,500, rows go missing. If DB committed ahead of the checkpoint, replays must be idempotent.

### 11.3. Leases and Visibility Timeouts

In lease-based workers, claiming a job grants ownership for a time window. Workers renew leases while processing; during drain, they stop new claims and finish/release leases per policy.

If a process dies, lease expiration lets another worker pick up the task. However, if a stalled old worker resumes briefly (split-brain), two workers can write concurrently; use **fencing tokens/lease generations** or version checks at write targets where business correctness demands it.

Too-short visibility timeouts cause premature redelivery while work is still running. Too-long timeouts slow crash recovery. Balance with valid heartbeats, checkpoints, and idempotency.

### 11.4. Sagas Outliving Pods

Sagas should never live solely in one Pod's RAM from start to finish. Persist state machines, steps, deadlines, retry counts, correlation IDs, and compensation state durably. When a coordinator Pod stops, another picks up from committed state rather than expecting an old thread to survive.

If a payment command was sent with unknown outcome, never blindly re-issue it when a new instance boots. Reconcile/check idempotency and verify actual status to avoid duplicate side effects.

## 12. Shutdown and Transactions: Where Data Can Be Lost or Duplicated

Common failure scenarios:

| Scenario | Risk | Safeguard |
|---|---|---|
| App stops before DB commit | Request fails/rolls back; client may retry | Clear transactions, idempotency keys |
| DB commits, response never reaches client | Client unsure of outcome, retries duplicate | Idempotency/reconciliation by transaction key |
| Consumer commits DB before acking broker | Message redelivered | Idempotent consumer/deduplication |
| Consumer acks before DB commit | Message lost on crash | Ack strictly after durability boundary |
| Event published, crash before updating outbox | Event republished later | Event IDs and deduplication |
| Shutdown mid-compensation | Business state stranded | Persisted saga state and retry/reconciliation |

### 12.1. Idempotency Keys for HTTP Commands

Clients attach a stable idempotency key per logical operation—e.g., "create this order." The server persists the key, request fingerprint, and outcome or processing state per policy. If the client retries after a timeout, the backend recognizes the prior operation instead of creating a duplicate transaction.

Never hold keys solely in Pod RAM, since Pod death wipes history. Important side effects require durable storage and proper transactions/locking.

### 12.2. Durable Business State Transitions

Rather than merely tracking "worker running," persist explicit states:

~~~text
RECEIVED -> PROCESSING -> COMMITTED
                    |
                    +--> RETRY_SCHEDULED
                    +--> FAILED_FINAL
                    +--> MANUAL_RECONCILIATION
~~~

After crashes or exhausted shutdown deadlines, a new instance reads durable state and chooses the safe next step. Never flip `PROCESSING` to `COMMITTED` merely because the app started returning HTTP 200.

### 12.3. Avoid Unconditionally Aborting Mid-Transaction

At drain deadline, abruptly cancelling an RPC or DB transaction can leave an ambiguous "committed or not?" state. Not all clients/systems guarantee rollback on cancellation. Define explicit policies per operation type:

- Wait briefly within cap if very close to commit and budget remains.
- Persist a state requiring reconciliation before exiting.
- Allow DB transactions to roll back cleanly if uncommitted.
- Retain idempotency keys so client retries receive the original result.
- For already-dispatched external side effects, verify status before retrying or compensating.

## 13. Calculating Shutdown Budgets from SLOs and Real Work

Setting `terminationGracePeriodSeconds=120` alone proves nothing about whether requests finish. Break down time components and keep buffer.

Illustrative budget for a Pod serving short HTTP requests and small-batch consumers:

| Component | Budget |
|---|---:|
| Endpoint/routing propagation or `preStop` if needed | 5 seconds |
| Stop intake and finish accepted requests/messages | 50 seconds |
| Commit checkpoints, close consumers/pools | 15 seconds |
| Flush telemetry / other cleanup | 10 seconds |
| Buffer for scheduler, IO, jitter | 10 seconds |
| **Total** | **90 seconds** |

When phases overlap in parallel, you do not always sum linearly, yet the critical path must stay within the real termination grace period. A 30-second `preStop` hook inside a 30-second grace period burns the whole budget before the app even gets to drain.

### 13.1. Drain Duration Depends on In-Flight Count and Capacity

Suppose at drain start there are 120 active requests, max concurrency is 20, and each takes ~2 seconds remaining:

~~~text
Ideal waves = ceil(120 / 20) = 6
Estimated drain time ≈ 6 × 2 seconds = 12 seconds
~~~

This simple estimate assumes uniform request durations and unblocked dependencies. One 40-second request, internal queues, DB locks, or retries can stretch tail latency dramatically. Budget from p99 (and remaining-time distributions), not averages.

### 13.2. Downstream Calls Must Carry Deadlines

When a Pod has 20 seconds left to drain, an HTTP client configured for 5 retries at 30-second timeouts makes no sense. Bound total operation deadlines to remaining time while ensuring cancellations/rejections leave consistent state.

For work exceeding reasonable drain budgets, design async flows with durable checkpoints or handoffs instead of stretching termination grace periods endlessly.

### 13.3. Tailoring Termination Policies by Work Type

An application may handle:

- Read-only HTTP requests: only need response completion.
- Write transactions: require safe commit or rollback.
- Streaming connections: need protocol reconnect/resume.
- Message handlers: need proper checkpoints/acks.
- Long jobs: need checkpoints/lease releases.
- Sagas: need durable state and handoff.

One deadline across all work types can under- or over-allocate. Keep a **process-wide hard cap**, while specifying timeout policies per work type.

## 14. Coordinating Readiness, Autoscaling, and Rolling Deployments

### 14.1. Avoid Pulling Too Many Replicas Simultaneously

When one Pod drains, traffic shifts to remaining replicas. If remaining replicas lack headroom or saturate the DB, clean shutdowns still trigger cascading failures.

Account for:

- `RollingUpdate` `maxSurge`/`maxUnavailable` and minimum replicas.
- New Pod readiness flipping true only after warm-up and critical dependencies are ready.
- Connection pools/CPU on remaining replicas.
- `PodDisruptionBudget` for covered voluntary disruptions.
- HPA scale-down stabilization and metric lag.
- Queue consumer group rebalances/partition ownership when workers exit.

### 14.2. New Pods Must Be Genuinely Ready

A Pod that just opened its port has not necessarily:

- Loaded configurations/secrets and verification keys.
- Warmed caches or compiled mandatory structures.
- Connected to DBs/brokers.
- Joined consumer/listener groups properly.
- Completed required migrations or compatibility checks.

Premature readiness sends traffic to unready Pods. Overly delayed readiness stalls rollouts despite healthy Pods. Base readiness on actual ability to serve, avoiding optional dependency checks that pull every Pod down during an external blip.

### 14.3. Scale-to-Zero and Specialized Workloads

A continuous queue worker may not support scale-to-zero unless a controller wakes it when messages arrive. Before removing the last replica, verify intake/wake-up recovery mechanisms exist. For services holding long-lived connections, coordinate client reconnects to surviving replicas.

## 15. Observing the Draining Process

Counting deleted Pods alone reveals nothing about shutdown smoothness. Emit structured metrics and logs.

| Signal | Meaning |
|---|---|
| `shutdown_started_total{reason}` | Shutdown starts by reason |
| `service_lifecycle_state` | `READY`, `DRAINING`, `STOPPING` as a bounded enum |
| `drain_inflight_requests` | Currently executing requests |
| `drain_inflight_messages` | Active message handlers |
| `drain_inflight_jobs` | Active leased/uncheckpointed jobs |
| `drain_duration_seconds` | Instance drain duration |
| `drain_timeout_total` | Budget expirations with remaining work |
| `shutdown_forced_termination_total` | Forced terminations if detectable |
| `queue_unacked_messages` | Received but unacked messages |
| `checkpoint_commit_failures_total` | Progress-save failures during drain |
| HTTP 5xx/503 during rollout | Error rate correlated with instance removal |
| `request_retry_total` | Retry spikes during deployments |
| `active_connections/streams` | Surviving HTTP/2, gRPC, WebSocket connections |
| `termination_reason` / `config_revision` | Correlates incidents with rollouts and Pod turnover |

Never add `requestId`, `jobId`, `userId`, or `orderId` to metric labels due to high cardinality. Keep per-entity IDs in access-controlled logs and traces.

### 15.1. State Transition Logs

Example:

~~~json
{
  "event": "service_shutdown_transition",
  "service": "checkout",
  "instance": "checkout-7f8d",
  "fromState": "SERVING",
  "toState": "DRAINING",
  "reason": "SIGTERM",
  "inFlightHttp": 17,
  "inFlightMessages": 3,
  "drainBudgetSeconds": 60
}
~~~

At exit, log remaining counts, drain duration, and handed-off work. Never log passwords, tokens, payment payloads, or private data.

### 15.2. Tracing During Instance Shutdown

Completing requests still need traces to isolate errors across app, database, broker, or gateway. Closing telemetry SDKs before workers drops final spans. Flush exporters with a **bounded timeout** after core work stops; never hang the process endlessly trying to ship logs.

During forced shutdowns, exporters may drop final signals. Therefore never rely on logs/metrics as the sole recovery record; durable state and checkpoints are primary truth.

### 15.3. Symptoms of Poor Shutdown Behavior

- Spikes in 502/503/499 or connection resets aligned with rollouts.
- p99 request latency jumping right when Pods terminate.
- Pods routinely hitting `terminationGracePeriodSeconds`.
- Sudden spikes in message redeliveries or DLQs.
- Many jobs holding leases until timeout.
- Outbox publish backlogs growing on scale-down.
- Sagas lingering in `PROCESSING`/`PENDING` longer post-deploy.
- New Pods receiving traffic too early.
- Truncated traces missing commit/ack spans.
- Database connection exhaustion when old and new Pods overlap.

Treat these signals as initial hypotheses; cross-check deployment events, connection routing, dependency health, and traces to pinpoint root cause.

## 16. Testing Graceful Shutdown Scenarios

Do not test shutdown only while idle. Test under live load and active background work.

### 16.1. Test Cases

| Scenario | What to Observe | Expected Outcome |
|---|---|---|
| Delete Pod mid-read-request | Client latency, errors, in-flight | Accepted requests finish within budget; new ones route elsewhere |
| Stop Pod mid-DB-write | Commit/rollback, client retries | No lost state or duplicate transactions |
| Stop after Payment success, before response | Idempotency/reconciliation | Retries return prior outcome or verify status |
| SIGTERM mid-Kafka-handler | Ack/offset, redelivery | Side effects commit cleanly, replay is idempotent |
| SIGTERM with 100-message batch pulled | Remaining count, checkpoints | Never commit past unprocessed records |
| Stop Pod with long job | Lease/checkpoints | Another instance resumes safely |
| Stop mid-saga (`WAITING_FOR_PAYMENT`) | Durable state/version | Another coordinator resumes without duplicate commands |
| Stop with active WebSocket/gRPC streams | Close/reconnect, resume | Clients migrate sessions or receive recoverable errors |
| `preStop` runs longer than expected | Termination budget | Alerts fire on budget overrun |
| Slow downstream late in drain | Deadlines, fallbacks, pending effects | Does not hang forever or falsely report success |
| `SIGKILL`/OOM instead of `SIGTERM` | Post-restart recovery | Transactions/checkpoints/idempotency preserve correctness |
| Continuous rolling deployment | Error rates and capacity | Never drains all eligible replicas simultaneously |

### 16.2. Testing Under Real Traffic in a Controlled Environment

Verification workflow:

1. Generate steady load combining fast requests, slow requests, and simulated side-effecting tasks.
2. Record baseline: error rate, throughput, p95/p99, in-flight counts, and queue state.
3. Trigger a controlled rolling update or Pod deletion.
4. Timestamp Pod terminating, endpoint change, `SIGTERM`, drain start, and process exit.
5. Reconcile pre-drain accepted requests against final outcomes; check for drops/duplicates/retries.
6. Verify checkpoints, job leases, queue redeliveries, and saga states.
7. Confirm the system stabilizes once new Pods become Ready.
8. Repeat with slow dependencies, long connections, and `SIGKILL` to test crash recovery.

For Payments, money transfers, or production data, use mocks/sandboxes, isolated environments, and explicit idempotency tests to prevent unintended side effects.

### 16.3. Acceptance Questions

- How long from drain start until the Pod receives zero new routed requests?
- Did any new requests hit the instance after `readiness=false`? How were they handled?
- How many accepted requests completed, how many timed out, and why?
- Did consumers commit offsets strictly along DB durability boundaries?
- Were any jobs stranded without handoff or sagas stuck?
- Did the time budget cover p99 and cleanup, or did it routinely hit force-kill?
- Did clients retry safely with backoff?
- Did remaining capacity absorb load when a Pod left the pool?
- Did metrics/logs/traces clearly pinpoint any issues?

## 17. Common Mistakes

**"Just catch SIGTERM and sleep 30 seconds."** Sleeping proves neither that the LB stopped sending traffic, nor that workers stopped claiming jobs, nor that requests committed, nor that queues acked. Implement lifecycle states and work tracking.

**"Readiness=false means zero requests will arrive."** Endpoint/routing propagation and connection reuse create overlap windows; HTTP servers must handle late arrivals gracefully.

**"Close the DataSource immediately upon SIGTERM."** In-flight requests still needing the DB will fail. Close work intake first, await completion, then close dependencies in order.

**"HTTP graceful shutdown handles Kafka consumers too."** Listeners/workers have separate lifecycles. Explicitly stop polling/claiming and ack/checkpoint after commits.

**"Stopping a consumer means committing the current offset."** If batches were polled but unfinished, committing past durability boundaries drops messages.

**"Maximizing grace periods is always safest."** Rollouts stall, old Pods hog resources, and unbounded jobs never finish. Long jobs need checkpoints and resume.

**"Clients can safely retry any request after connection reset."** Side-effecting POSTs may already have succeeded. Require idempotency keys, deduplication, and reconciliation.

**"Shutdown hooks always run."** `SIGKILL`, OOMs, node crashes, and power loss skip hooks entirely. Design recovery from durable state.

**"In-flight hits zero when the controller method returns."** In Servlet async, WebFlux, gRPC streaming, and background futures, work outlives method return. Track real completion boundaries.

**"New Pod Ready guarantees sufficient capacity."** Readiness measures neither full headroom nor DB quotas. Rollouts can intensify pressure on shared dependencies.

**"Logging 'job finished' suffices for recovery."** Logs do not replace transactions/checkpoints. Persist durable state and verify correctness.

**"Shutting down proxies/sidecars simultaneously is harmless."** Proxies can drop connections before the app finishes responding. Test shutdown ordering in real environments.

## 18. Case Study Exercise: Checkout Rolling Deployment

A system runs 5 Checkout replicas handling ~800 requests/second. Typical requests take 250 ms, while some wait up to 8 seconds on Payment. Checkout also runs a Kafka listener processing `OrderCreated`; each handler takes up to 3 seconds and commits to DB before acking.

Kubernetes sets `terminationGracePeriodSeconds=30`. The app has a single shutdown hook calling `System.exit(0)` immediately upon `SIGTERM`. The Gateway uses HTTP keep-alive; clients automatically retry `POST /orders` on connection reset.

During a new release, some users experience timeouts and duplicate orders appear.

**Questions:**

1. Why does the current shutdown hook prevent in-flight requests from finishing?
2. Why can a Pod removed from endpoints still receive requests briefly?
3. With 8-second Payment requests, how should HTTP graceful shutdown and termination budgets be adjusted?
4. In what order should the Kafka listener stop pulling records, commit checkpoints, and close?
5. Why might a reset request have already created an order? Where do idempotency keys belong?
6. Should the listener be separated from Checkout API into its own workload? Which criteria guide that decision?
7. With only 4 replicas left serving, are CPU and DB connections sufficient for 800 requests/second?
8. Which metrics confirm the rollout is safe?

**Solution Guidance:**

- Transition Pods from `SERVING` to `DRAINING`, cut new routing, and gate new work in-process.
- Configure web server graceful shutdown ensuring the grace period covers p99 request durations, cleanup, and propagation.
- Stop Kafka listener/claiming first; finish handlers, commit DB, and ack/checkpoint properly; crashes still rely on idempotent redelivery.
- Persist idempotency keys for order creation and reconcile Payment status when outcomes are indeterminate.
- Ensure rollout headroom; measure in-flight counts, drain duration, forced terminations, 5xx rates, consumer redeliveries, and duplicate orders.
- If HTTP and workers diverge in lifecycle/capacity needs, consider splitting deployments and resource policies based on real operational drivers.

## 19. Graceful Shutdown Design Checklist

1. Inventory all work intake channels: HTTP, gRPC, WebSockets, Kafka, RabbitMQ, schedulers, lease-based jobs.
2. Know what signals the orchestrator sends, when, and the hard process timeout.
3. Implement state machine `STARTING → SERVING → DRAINING → STOPPING → TERMINATED`.
4. Reflect `DRAINING` in readiness/routing and handle late-arriving requests cleanly.
5. Stop **spawning/claiming/polling new work** before awaiting in-flight tasks.
6. Count active work to true completion boundaries, including async/streaming paths.
7. Set drain deadlines from measured p99, `preStop`, shutdown phases, and cleanup.
8. Coordinate HTTP servers, message consumers, job schedulers, executors, and dependency pools.
9. Ensure acks/offsets/checkpoints advance strictly after durable side effects commit.
10. Design idempotency, outboxes, replays, and job leases for crashes or force-kills.
11. Persist saga state and enable continuation/compensation when coordinators exit.
12. Maintain headroom across remaining replicas and new Pods throughout rollouts.
13. Monitor in-flight counts, drain durations, errors, redeliveries, forced terminations, and work completeness.
14. Test `SIGTERM` under load, long requests, streaming, failing dependencies, and `SIGKILL`.
15. Maintain recovery runbooks: querying durable state, reconciling side effects, and conditional retries.

## 20. Key Takeaways

- **Graceful shutdown is a controlled serving handoff:** stop taking new work, finish or durably save active work, then close resources.
- **Connection draining, readiness, and application shutdown are coordinated layers**—none protects every request alone.
- **Termination grace periods are finite**, requiring explicit completion boundaries, deadlines, and durable-state fallbacks per work type.
- **HTTP requests, message consumers, background jobs, and sagas stop differently.** Shut down work intake before closing dependencies they rely on.
- **Post-commit acks/checkpoints, idempotency, and reconciliation** prevent lost or duplicated results when processes die mid-flight.
- **Safe rollouts need replica/capacity headroom and load testing**, not merely exiting with code 0.
- **A system is truly fault-tolerant when it stays correct across both controlled shutdowns and unexpected crashes.**
