# Coordination Limits of In-JVM Memory in Multi-Instance Deployments

In-JVM memory is very useful for coordinating threads within a single Java process, but it is not a shared synchronization mechanism across multiple application instances. When a Slack notification service runs across multiple pods, containers, or servers, each instance has its own heap, static fields, locks, caches, and schedulers. One instance cannot see state held in another instance's memory. Therefore, using synchronized, ReentrantLock, ConcurrentHashMap, or AtomicInteger to throttle Slack sends only protects the scope of the currently running process.

In the SUPPORT_NOTIFICATION_SLACK module, this limitation directly affects duplicate prevention, token refresh coordination, send scheduling, and compliance with Slack's rate limits. This lesson distinguishes single-JVM synchronization from multi-instance coordination, points out common failures during scaling or restarts, and explains how to move shared state to a database, Redis, or message queue.

## 1. What Is the Scope of In-JVM Memory?

Each JVM has its own heap and memory space. Objects allocated on the heap can only be accessed by threads within that same JVM via valid references. Likewise, a static field is static only within the scope of a class loaded by one classloader of that process; it does not become a shared variable across other Java processes.

For example, if two instances run the class below:

~~~java
public final class SlackSendGuard {
    private static final AtomicInteger IN_FLIGHT = new AtomicInteger();

    private SlackSendGuard() {
    }

    public static boolean tryEnter(int limit) {
        while (true) {
            int current = IN_FLIGHT.get();
            if (current >= limit) {
                return false;
            }
            if (IN_FLIGHT.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    public static void leave() {
        IN_FLIGHT.decrementAndGet();
    }
}
~~~

Each JVM has its own IN_FLIGHT variable. If the limit is 10 and the application runs three instances, each instance can allow up to 10 concurrent calls. Total concurrent calls can reach 30. AtomicInteger ensures safe increments/reads across threads within the same JVM; it does not create a cluster-wide counter.

Callers must call leave only after tryEnter returns true and must place the leave call inside a finally block once work completes. Without accurate acquire/release pairing, the local counter can drift and reject or allow more calls than intended.

All of the following mechanisms are process-local when created solely inside the application:

| Mechanism | Protection Scope | What It Does Not Guarantee |
|---|---|---|
| synchronized | Threads locking on the same monitor inside one JVM | Locking threads in other JVMs |
| ReentrantLock | Threads using the same lock instance inside one JVM | Synchronization across containers |
| AtomicInteger / AtomicLong | Atomic updates on a heap variable | Cluster-wide counter |
| ConcurrentHashMap | Safe concurrent map access within one JVM | Map shared across instances |
| static field | Class instances within the same classloader scope | Shared state across multiple processes |
| ScheduledExecutorService | Schedules for the process owning the scheduler | A single schedule for the entire cluster |
| In-memory BlockingQueue | Producer/consumer inside one JVM | Durable queue or sharing across restarts |

An important exception is libraries that provide adapters persisting state to external systems. In such cases, distributed coordination comes from the database, Redis, queue, or coordination service used by the adapter, not from the Java object itself.

## 2. Why Is Single-JVM Synchronization Still Useful?

Within a single instance, multiple requests or workers may send notifications concurrently. If all update the same object or access a non-thread-safe resource simultaneously, race conditions can occur. Java primitives solve that category of problem.

Example using ConcurrentHashMap and compute to update send counts within one JVM:

~~~java
public class LocalSendCounter {
    private final ConcurrentHashMap<String, AtomicInteger> counters =
            new ConcurrentHashMap<>();

    public int increment(String destinationKey) {
        return counters.computeIfAbsent(
                destinationKey,
                key -> new AtomicInteger()
        ).incrementAndGet();
    }

    public int current(String destinationKey) {
        AtomicInteger counter = counters.get(destinationKey);
        return counter == null ? 0 : counter.get();
    }
}
~~~

This suits fast in-instance statistics, exposing local metrics, or supporting logic that does not require cluster-wide consistency. If destinationKey can grow unbounded, the map can also grow indefinitely; bound the key set or apply an eviction/cleanup policy.

Another example is limiting concurrent Slack requests within a single instance:

~~~java
public class LocalSlackConcurrencyLimiter {
    private final Semaphore permits;

    public LocalSlackConcurrencyLimiter(int maxConcurrentCalls) {
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public boolean tryAcquire() {
        return permits.tryAcquire();
    }

    public void release() {
        permits.release();
    }
}
~~~

The caller must release the permit in a finally block after the call completes:

~~~java
if (!limiter.tryAcquire()) {
    throw new SlackCapacityException("Local Slack capacity reached");
}

try {
    return slackSender.send(notification);
} finally {
    limiter.release();
}
~~~

This Semaphore limits concurrent calls running in one JVM. If the system has four instances, each instance can grant the same number of permits. Never interpret a local limit as a workspace-wide Slack limit.

In-JVM synchronization remains necessary even when running multiple instances: each instance must protect its own local objects. However, state governing shared send permission, cluster-wide processing order, or total workspace Slack requests must be managed in a shared store.

## 3. What Happens When Scaling Out Instances?

Suppose a Spring Boot service initially runs one instance. A local counter limiting 5 messages per second works as expected. When autoscaling scales out to four instances, each instance still holds its own counter and can emit 5 messages per second. Total throughput can rise to around 20 messages per second if load is evenly distributed.

~~~mermaid
flowchart TB
    Q[Notification events] --> LB[Load balancer / queue consumers]
    LB --> A[Instance A<br/>Local counter = 5/s]
    LB --> B[Instance B<br/>Local counter = 5/s]
    LB --> C[Instance C<br/>Local counter = 5/s]
    A --> S[Slack API]
    B --> S
    C --> S
    S --> R[Workspace rate limits]
~~~

The issue is not limited to rate limits. Each instance can also:

- Run the same scheduled job and send duplicate copies of a notification.
- Simultaneously notice an access token is nearing expiry and refresh the same refresh token concurrently.
- Simultaneously process an event redelivered by a queue or retry simultaneously after timeouts.
- Receive the same incident and post two root messages instead of one.
- Hold stale or divergent caches of updated installations, channel mappings, or permissions.
- Hold delivery state in RAM and lose it when a container restarts.

Sticky sessions at the load balancer do not solve these problems. Requests can be routed to another instance when an old instance is replaced, fails, or becomes unavailable. Sticky sessions also do not synchronize schedulers, workers, queues, or token refreshes.

## 4. Restarts and Deployments Also Wipe Local State

JVM memory is not a place to store state that must survive across process lifecycles. When a JVM stops or a container is replaced:

- Atomic counters reset to initial values.
- Locks and semaphores vanish.
- Local caches lose data not persisted elsewhere.
- Pending scheduled tasks may be dropped.
- Messages sitting in in-memory queues may be lost.
- Markers indicating an event was already processed can disappear.

For example, an instance successfully sends a message to Slack but restarts before saving the result to the database. Upon startup, another instance reads the still-pending event and sends a second message. This is a boundary failure between an external system and internal storage; an in-JVM lock cannot create an atomic transaction spanning Slack and the database.

For operational notifications, state that must survive restarts typically includes event ID, workspace, destination, delivery status, attempt count, retry timestamp, message channel/ts if available, and sanitized error details. Persist these in a database or durable queuing system.

## 5. Distinguishing Four Coordination Problems

Not every problem requires a distributed lock. First, determine what the system needs to coordinate:

| Problem | Question | Typically Suitable Mechanism |
|---|---|---|
| Thread safety | Which threads in one JVM mutate the same object? | synchronized, Lock, atomics, concurrent collections |
| Avoiding duplicate event processing | Can two workers process the same event? | Unique constraints, idempotency keys, queue acknowledgements |
| Only one worker executes a task at a time | Can multiple instances refresh the same installation or run the same job? | Database locks, distributed leases/locks, leader election |
| Cluster-wide rate limiting | Do combined requests across all instances exceed thresholds? | Distributed rate limiters, queue pacing, or database reservations |

A distributed lock does not automatically solve rate limits, idempotency, and durability all at once. Conversely, a unique constraint does not pace outgoing send rates. Pick the mechanism based on the invariant you need to protect.

## 6. Using a Database as a Shared Source of Truth

A database fits when the application already maintains business storage and needs consistency, auditing, or status querying. For example, an outbox table can store each notification to send:

~~~sql
CREATE TABLE slack_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    destination_key VARCHAR(50) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    lease_owner VARCHAR(100),
    lease_until TIMESTAMP,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, event_id, destination_key)
);
~~~

The unique constraint prevents the application from creating multiple outbox records for the same event, workspace, and destination under this rule. If a valid event needs to send multiple distinct message types to the same destination, include the message type in the unique key so legitimate notifications are not dropped.

Work can be claimed using transactions and row locking. Conceptual SQL example with a database supporting SELECT FOR UPDATE SKIP LOCKED:

~~~sql
BEGIN;

SELECT id
FROM slack_outbox
WHERE status IN ('PENDING', 'RETRY')
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
ORDER BY created_at
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- Update the selected row to SENDING and set lease_owner/lease_until.

COMMIT;
~~~

Exact syntax and how the selected ID is returned depend on the database engine. SKIP LOCKED allows multiple workers to claim different rows without waiting on each other for the same row. Transactions should be held only long enough to claim and update status; never hold row locks while calling Slack over the network.

After claiming, the worker sends the message to Slack outside the transaction. If Slack succeeds, the worker stores channel/ts and transitions status to SENT in a subsequent transaction. On transient errors, increment attempts and set next_attempt_at. If a worker dies, the lease can expire so work can be reclaimed; uncertain send outcomes must be handled separately to avoid creating duplicates.

## 7. Using Database Locks for Per-Installation Tasks

Some tasks require a single coordinating worker per installation, such as refresh token rotation. Row locks or leases in the database keyed by workspace/installation can be used.

For example, an installation table can hold a version and lease expiration:

~~~sql
CREATE TABLE slack_installation (
    workspace_id VARCHAR(32) PRIMARY KEY,
    bot_access_token_encrypted TEXT,
    refresh_token_encrypted TEXT,
    access_token_expires_at TIMESTAMP,
    lock_owner VARCHAR(100),
    lock_until TIMESTAMP,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

General flow:

1. Worker reads the installation and notices the access token is about to expire.
2. Worker starts a transaction and locks the installation row.
3. Worker re-checks expires_at and status after acquiring the lock.
4. If refresh is still needed, worker records lease/version or transitions status to REFRESHING and commits.
5. Worker executes the OAuth refresh outside the transaction.
6. Worker updates the access token, refresh token, expiration, and version in a new transaction.
7. Other workers read the latest record instead of using stale cached tokens.

Avoid holding database transactions and row locks across HTTP calls whenever possible. A slow Slack request can hold locks for extended periods, degrading throughput and causing deadlocks or timeouts. With leases, enforce an expiration, unique owner identifier, and ownership checks before writing results.

When refresh tokens rotate, update the new access token and new refresh token as one atomic unit. Use optimistic versioning or a WHERE version = :expectedVersion clause so a stale instance cannot overwrite newer credentials.

## 8. Using Redis or Distributed Coordination Services

Redis can provide shared state with low latency. Applications commonly use Redis for distributed locks, counters, token buckets, cooldowns, or installation caching. Use atomic Redis-side operations; a read-compute-in-Java-write-back pattern can lose updates under concurrency across instances.

### Distributed Locks with Leases

A Redis lock is typically created via a conditional atomic operation such as SET key owner NX PX ttl. owner is a unique random value for that lock acquisition, and ttl is the lease duration. If the key already exists, another instance cannot acquire the lock yet.

Conceptual command example:

~~~text
SET slack:refresh:workspace:T123 owner-token NX PX 30000
~~~

When releasing, never blindly delete the key with DEL. The old lease may have expired and another instance may have acquired a new lock. Deleting blindly as the old owner would accidentally delete the new owner's lock. Use a Lua script or equivalent primitive to delete only if the stored owner value still matches your token.

Leases can expire while a worker pauses due to GC pauses, network delays, or long tasks. When that happens, a second worker can acquire the lock while the first worker continues executing. For critical writes, use a monotonically increasing fencing token or version checked at the target system to reject stale owners. Locks only reduce concurrency; they do not prove a writing worker is still the latest owner.

### Distributed Rate Limiters

If three instances send messages to one workspace simultaneously, the limiter must count or issue permits against shared state. You can use Redis Lua scripts to atomically update token buckets/sliding windows, or use an operations-tested distributed rate limiter library.

Do not use standalone INCR without time-window policies, TTLs, and error handling. Fixed windows can allow bursts across window boundaries. Token buckets permit controlled bursts; sliding windows distribute requests more evenly at the cost of extra state. Pick an algorithm matching traffic patterns and Slack's enforced limits.

Rate limits should be partitioned by appropriate keys such as workspace and API method. Do not assume one global limit covers all API methods or all workspaces. When Slack returns HTTP 429, the Retry-After header indicates the wait interval to honor; update shared limiter state so all instances pause that rate-limited scope together, rather than only the instance that received the 429.

## 9. Using Message Queues to Coordinate Delivery

Durable queues decouple business events from Slack calls. Multiple instances can act as consumers, while the broker distributes each message per queue semantics. Some brokers support partitioning by key so messages for the same workspace or destination are processed sequentially within a partition.

Reference flow:

~~~mermaid
flowchart LR
    E[Business event] --> O[Database outbox]
    O --> P[Outbox publisher]
    P --> Q[Durable queue]
    Q --> W1[Slack worker A]
    Q --> W2[Slack worker B]
    Q --> W3[Slack worker C]
    W1 --> API[Slack Web API]
    W2 --> API
    W3 --> API
    API --> R[Persist response and status]
~~~

Queues help:

- Preserve work across worker restarts.
- Cap consumer concurrency or consumption rates.
- Support retries and dead-letter queues.
- Partition by workspace/destination to control ordering.
- Isolate Slack delivery from primary business requests.

Queues do not automatically guarantee each message is processed exactly once on Slack's side. A broker may redeliver if a consumer dies after Slack created the message but before acknowledging the queue. Workers need idempotency and delivery status tracking for reconciliation. If the Slack API does not provide an idempotency key for a specific operation, do not assume retries will automatically deduplicate messages.

For notifications belonging to the same incident, you can partition by workspace + incident ID to keep updates ordered. For rate limits per workspace + method, a shared pacing mechanism across the consumer group is still required; partitioning by incident alone is not enough when multiple distinct incidents call the same method simultaneously.

## 10. Coordinating Token Refreshes Across Multiple Instances

Token rotation is a classic case where local locks are insufficient. Suppose two instances read an installation and see the access token is about to expire. Both might use the same refresh token. If one refresh succeeds and Slack returns a new refresh token, the second call may use the old refresh token and fail. Worse, one worker might overwrite fresh credentials with stale data.

A safe workflow requires:

1. Storing tokens per installation/workspace in a shared store.
2. Storing expires_at, version, and refresh state.
3. Using a distributed lock or conditional claim so only one worker refreshes an installation at a time.
4. Once authorized to proceed, re-reading the latest version and token.
5. Calling Slack OAuth refresh.
6. Writing the new access token, new refresh token, expires_at, and incremented version in a conditional update.
7. If the lease expired or version changed, refusing to overwrite newer data.
8. Having other workers re-read the installation after the refresh completes.

Never log access tokens or refresh tokens. If a refresh token is rejected, distinguish revoked or expired tokens from transient network errors; never infinitely loop on the same refresh token.

## 11. Coordinating Rate Limits and Slack Retries Cluster-Wide

Each instance may have its own retry policy, yet if all retry immediately after an error, they can generate an even larger wave of requests. A transient Slack error or rate limit can escalate into a retry storm.

Maintain a shared queue or limiter keyed by workspace and API method. On receiving HTTP 429:

1. Read Retry-After from the response.
2. Compute the earliest allowed resend timestamp.
3. Record that timestamp in the shared limiter or queue state.
4. Other instances inspect the same shared state before issuing new requests within the limited scope.
5. Schedule retries after the wait interval, adding jitter where appropriate to avoid all workers waking at once.

For network errors or 5xx responses, retry with exponential backoff, jitter, and a maximum attempt count. Do not retry missing-scope, revoked-token, nonexistent-channel, or invalid-payload errors before fixing the root cause.

Not every error is safe to resend. If a `chat.postMessage` request times out, Slack may have created the message while the response failed to reach the backend. Mark the outcome as UNKNOWN, preserve the event ID, and run reconciliation; blind retries can produce a second message. For explicit rate-limit responses indicating the request was rejected due to limits, follow the API client's retry policy.

## 12. Avoiding Duplicate Scheduled Job Execution Across Instances

A `@Scheduled` annotation in Spring runs on each application's own scheduler. If three instances are running, all three can execute the same report-sending schedule. Adding `synchronized` inside the method does not stop other instances from running at the same time.

Options include:

- Running a dedicated scheduler deployment with controlled replica count if the task genuinely needs only one runner.
- Using a distributed scheduler or job store with shared claiming/locking.
- Using a database/Redis lease so only one instance executes the work.
- Emitting the scheduled run as a single event into a queue and letting partitioned consumers process it.
- Adding a unique constraint/idempotency key per reporting period to prevent generating the same notification twice.

An idempotency key for periodic reports can combine workspace + report type + date/period. If the job re-runs after a restart, the database detects that the period's record was already created or sent. Explicitly decide whether a job may resend when the prior outcome was unknown or must route to reconciliation.

## 13. When Are Distributed Locks Unnecessary?

Distributed locks add complexity and introduce their own failure modes. Do not apply them to every piece of code.

Local synchronization alone suffices when:

- Objects are accessed only by threads within the same instance.
- State is purely a performance cache whose loss does not affect correctness.
- Each instance handles independent keys with no shared resource to protect.
- There is no need to cap combined requests across the entire workspace.
- An operation is safely repeatable and the database already enforces unique constraints or idempotency.

Consider database constraints or queues before locks if the goal is preventing duplicate events. Consider a distributed rate limiter if the goal is capping cluster-wide throughput. Use distributed locks when you truly need a single owner executing a task over a period of time, such as refreshing an installation or running an exclusive job.

## 14. Coordination Design by Component of the Slack Service

| Component | Can Remain Local to JVM | Should Be Stored or Coordinated Outside JVM |
|---|---|---|
| Slack SDK client and HTTP connection pool | Instance client object and connection pool | Installation configs/tokens managed centrally; never use client objects as coordination state |
| Block Kit formatters | Stateless formatters, immutable templates | Template versions if centralized rollout/control is needed |
| Channel mapping | Local TTL cache for speed | Authoritative mappings, permissions, and versions in database/config store |
| Token cache | Local TTL access token cache if paired with proper invalidation | Tokens/refresh tokens, expires_at, and installation version in secret store/database |
| Notification sending | Local semaphore to bound per-instance concurrency | Outbox/queue, idempotency, and per-workspace/method rate limits |
| Thread metadata | Short-lived local cache if correctness is unaffected | channel, message ts, root thread ts, and event links in database |
| Scheduled reports | Local formatters and calculation logic | Shared job claims, schedules, idempotency keys, and delivery states |
| Metrics | Local counters aggregated by exporters | Never use local counters to enforce cluster-wide quotas |

In particular, local token caches require an invalidation mechanism. If one instance refreshes a token and persists the new credential, other instances might continue using stale cached access tokens. Use installation versions, pub/sub invalidation, or short TTLs combined with re-reading the shared store upon authentication errors. Never let caches mask a revoked token state.

## 15. Reference Architecture for Multi-Instance Deployments

For a horizontally scalable Slack notification system, an architecture can include:

- Business APIs writing domain events and outbox rows in the same transaction.
- Publishers forwarding outbox records to a durable queue.
- Workers running across multiple instances, consuming messages partitioned by workspace/destination.
- An installation store holding tokens, scopes, expires_at, and versions.
- Distributed locks or conditional claims coordinating token refreshes and exclusive jobs.
- A distributed rate limiter pacing requests per workspace and method.
- Slack senders calling the Web API/Slack SDK and returning channel/ts responses.
- A persistence layer recording SENT, RETRY, FAILED, or UNKNOWN statuses.
- A dead-letter queue holding failed messages requiring intervention.

~~~mermaid
flowchart TB
    APP[Spring business services] --> DB[(Database<br/>business data + outbox)]
    DB --> PUB[Outbox publisher]
    PUB --> MQ[(Durable message queue)]
    MQ --> W[Slack workers<br/>multiple JVMs]
    W --> INST[(Installation store<br/>tokens + versions)]
    W --> RL[(Distributed rate limiter)]
    W --> SLACK[Slack Web API]
    SLACK --> W
    W --> DB
    W --> DLQ[(Dead-letter queue)]
~~~

Not every module needs Redis, queues, and distributed locks on day one. Start from actual requirements: a single instance can use local concurrency control; when scaling to multiple instances, move shared state to a database or queue; add distributed locks or rate limiters only when specific coordination problems arise.

## 16. Testing Multi-Instance Behavior

Unit tests inside one JVM do not prove the system coordinates properly across multiple instances. Test with at least two workers/processes concurrently accessing shared state.

Scenarios to cover:

1. Two instances receive the same event: only one valid outbox record is created via idempotency key.
2. Two workers claim from the queue simultaneously: one job cannot be owned by two workers under the same lease.
3. Lease expires while the old worker is still running: old worker cannot commit results after a new owner takes over, enforced via version/fencing.
4. Two instances refresh the same installation simultaneously: only one refresh commits; the other worker reads the new token.
5. Instance A receives 429: Instance B also honors the shared retry time.
6. Scaling from one to multiple instances: total requests do not exceed configured rate-limiter policies.
7. Scheduler runs across multiple replicas: one reporting period does not spawn unintended duplicate events.
8. Worker restarts after Slack accepted a message but before saving the response: event moves to reconciliation, without blind retries.
9. Redis/database temporarily unavailable: system fails closed for operations requiring coordination or buffers into the queue, never silently falling back to a local limiter and blowing past quotas.
10. Stale instance token caches are invalidated after refresh or reinstall.
11. Queue redelivers a message after a consumer disconnects: handler is idempotent and delivery state is checked.
12. Metrics reflect combined traffic across all instances, not individual JVMs in isolation.

Use Testcontainers for Redis, databases, or brokers to test real mechanisms. Unit tests with mocked locks cannot verify lease behavior, atomic scripts, transaction isolation, or broker redelivery.

## 17. Pre-Scaling Checklist for Slack Services

- [ ] Clearly identified which state only needs single-JVM thread safety and which must be shared cluster-wide.
- [ ] No static fields, AtomicInteger, or local ConcurrentHashMap used to claim workspace-wide quotas.
- [ ] Outgoing Slack events have IDs/idempotency keys and matching unique constraints.
- [ ] Queue/outbox persists work that must survive restarts.
- [ ] Scheduled jobs have claiming or idempotency mechanisms to avoid duplicate runs.
- [ ] Token rotation is coordinated per installation; new tokens are persisted atomically.
- [ ] Token caches have versioning or invalidation across instances.
- [ ] Rate limiters use shared state per workspace/API method when cluster-wide caps are required.
- [ ] HTTP 429s are handled per Retry-After with wait intervals shared across workers.
- [ ] Distributed locks include owner tokens, leases, owner-checked releases, and fencing/versioning when needed.
- [ ] Database locks are never held while waiting on Slack HTTP requests.
- [ ] Timeouts after send operations are handled as unknown outcomes when Slack may have received the message.
- [ ] Concurrency tested across multiple processes, restarts, expired leases, and redeliveries.
- [ ] Metrics and logs aggregate by workspace/destination without exposing tokens or webhook URLs.

JVM memory is the right tool for synchronizing threads within one instance. Once a Slack service runs across multiple instances, every assumption about a single lock, counter, cache, or scheduler must be reconsidered. Keep local synchronization for local data, use databases or queues for durable state and idempotency, and add distributed locks or rate limiters when cluster-wide coordination is required. This separation keeps the Java Slack SDK reliable through scaling, restarts, and high-concurrency notification delivery.
