# Running Multiple Instances with Shared Leases, Rate Limiters, and Token Stores

## 1. Why Design for Multiple Instances?

When a Slack notification sender runs as a single process, some components can live in memory: an internal queue, a rate limit counter, a token cache, or a flag marking a worker as active. When running multiple instances behind a load balancer or scaling replicas in Kubernetes, each process has its own private memory. If each instance makes decisions independently, the same notification may be sent multiple times, multiple workers may refresh the same token concurrently, or total traffic to Slack may exceed limits even though each instance stays below its local threshold.

In the SUPPORT_NOTIFICATION_SLACK module, the Java/Spring application sends notifications using Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit. When scaling horizontally, instances must coordinate through shared state: job queue/outbox, processing leases, rate limiters, and credential/token stores. This state needs an authoritative source of truth, atomic operations, and recovery mechanisms for process crashes or network partitions.

The goal is not to make every instance share one JVM heap. The goal is to let each instance process independently while obeying shared distributed state, enabling horizontal scaling without losing control over delivery.

## 2. Overall Architecture

A typical deployment includes these components:

- API instances receive notification creation requests, authenticate callers, and persist to an outbox or durable queue.
- Worker instances claim jobs using leases, render content, and invoke Slack transports.
- Shared database stores notification state, leases, attempts, installation metadata, and audits.
- Redis or a shared rate-limiting service coordinates quotas across workers.
- Secret manager or encrypted token store holds credentials per app/workspace/installation.
- Slack API/Incoming Webhook is an external service; it does not participate in the application's database transactions.
- Observability collects metrics, traces, and logs from all replicas.

~~~mermaid
flowchart LR
    C[Application callers] --> LB[Load balancer]
    LB --> API1[Spring API instance A]
    LB --> API2[Spring API instance B]
    API1 --> DB[(Shared database / outbox)]
    API2 --> DB
    DB --> W1[Worker instance A]
    DB --> W2[Worker instance B]
    W1 --> RL[(Distributed rate limiter)]
    W2 --> RL
    W1 --> TS[(Shared token store)]
    W2 --> TS
    TS --> SM[Secret manager / KMS]
    W1 --> SL[Slack Web API or webhook]
    W2 --> SL
    API1 --> OBS[Metrics / traces / logs]
    API2 --> OBS
    W1 --> OBS
    W2 --> OBS
~~~

API and workers can run in the same Spring Boot deployment or as separate deployments. Even when colocated, separate thread pools, readiness, and resource limits. Scaling replicas only adds processing capacity; it does not create distributed coordination by itself.

## 3. State That Must Not Live Solely in Instance Memory

The following state must be shared or synchronized:

| State | Risk If Stored Locally Only | Suitable Storage |
|---|---|---|
| Notification/job state | Other instances do not know if a job was claimed or completed. | Database or broker with matching semantics. |
| Lease owner and expiry | Multiple workers can pick up the same job. | Database transaction or distributed lease service. |
| Rate limit state | Aggregate traffic across replicas exceeds Slack quotas. | Redis atomic script or shared rate limiter. |
| OAuth tokens and refresh tokens | Instances use stale tokens or refresh concurrently. | Secret manager and shared token metadata store. |
| Token version/cache invalidation | Instances keep using rotated/revoked credentials. | Version in store plus invalidation events. |
| Retry schedule | Retry jobs are lost on process restart. | Durable `available_at` column or delayed queue. |
| Idempotency record | Duplicate callbacks/jobs trigger repeated side effects. | Unique constraint or shared idempotency store. |

Local caches remain useful for reducing latency, but only as copies with TTLs/versions. Never use a local cache as the source of truth for leases, quotas, or credential status.

## 4. Choosing an Authoritative Source of Truth

Before writing code, decide which component owns each piece of state:

- The database owns business notification state, leases, attempts, retry schedules, and delivery results.
- The shared rate limiter owns token buckets/quota windows and next-allowed send timestamps.
- The token store/secret manager owns the active credential version.
- Per-instance caches hold only evictable, reloadable copies.

Avoid storing part of a lease in Redis and part in the database while letting both decide job ownership. If you choose DB leases, the DB is authoritative for claim/renew/release. If you choose Redis leases, design durability, failover, fencing, and synchronization with job state carefully. Never let two independent systems both claim ownership of a job.

For most Spring Boot applications with a queue/outbox in a relational database, DB-backed leases are a straightforward starting point. You can use Redis for rate limiting because token bucket updates require high speed and atomicity; these two kinds of state have different requirements.

## 5. Notification and Attempt State Model

A notification can move through these internal states:

~~~text
PENDING
  -> PROCESSING
  -> ACCEPTED

PENDING
  -> PROCESSING
  -> RETRY_SCHEDULED
  -> PROCESSING

PROCESSING
  -> FAILED_PERMANENT

PROCESSING
  -> UNKNOWN
  -> RECONCILIATION_REQUIRED
~~~

State names are application conventions. ACCEPTED means the Slack transport confirmed acceptance of the request based on the response received by the app; it does not prove a user read the message. UNKNOWN is used when a request may have reached Slack while the client timed out or lost the response, preventing a definitive send conclusion.

Separate notifications/jobs from delivery attempts. The notification record holds the target, content or content reference, destination key, expiration, and overall status. Attempt records hold the attempt number, transport, start/end timestamps, response category, and trace reference. This separation ensures retries never overwrite previous attempt history.

## 6. Why Use Leases Instead of Indefinite Locks?

Workers can die from OOM, node restarts, deployment rollouts, or database disconnects. Simply marking a job PROCESSING without an expiry leaves the job stuck forever. A lease ties processing ownership to a time window: a worker claims a job until expiration; if the worker dies and fails to renew, another worker can reclaim it after expiry.

A lease needs at minimum:

- A unique owner ID for the instance/process or worker execution.
- An expiration timestamp evaluated by the shared store's clock.
- A monotonically increasing version/fencing token issued on each lease grant.
- Explicit rules for renew, release, and reclaim.
- Every state update must verify the owner/version is still valid.

Leases do not guarantee exactly-once delivery for external HTTP requests. They only coordinate job ownership inside the application.

## 7. Database Schema for Jobs and Leases

Simple PostgreSQL schema example:

~~~sql
CREATE TABLE slack_notification_job (
    id                  UUID PRIMARY KEY,
    installation_id     UUID NOT NULL,
    destination_key     VARCHAR(120) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    payload_ref         VARCHAR(240) NOT NULL,
    claim_count         INTEGER NOT NULL DEFAULT 0,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    available_at        TIMESTAMPTZ NOT NULL,
    lease_owner         VARCHAR(160),
    lease_until         TIMESTAMPTZ,
    lease_version       BIGINT NOT NULL DEFAULT 0,
    last_error_category VARCHAR(64),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_slack_job_ready
    ON slack_notification_job (available_at, created_at)
    WHERE status IN ('PENDING', 'RETRY_SCHEDULED');

CREATE INDEX idx_slack_job_expired_lease
    ON slack_notification_job (lease_until)
    WHERE status = 'PROCESSING';
~~~

Illustrative schemas must be tailored to your retention, partitioning, and query patterns. Never store bot tokens or webhook URLs in payload_ref; it is only a reference to securely managed content. If payloads contain sensitive data, encrypt them or reference an appropriate data store.

Embedding lease fields on the job row allows claiming and state transitions in one transaction. Larger systems may split out a separate lease table, provided job claiming and lease creation remain atomic.

## 8. Atomic Job Claiming with SKIP LOCKED

With PostgreSQL, multiple workers can pick distinct jobs using SELECT FOR UPDATE SKIP LOCKED inside a transaction. A worker locks its selected rows; other workers skip locked rows instead of blocking and claiming the same job.

Example claiming one job:

~~~sql
WITH candidate AS (
    SELECT id
    FROM slack_notification_job
    WHERE status IN ('PENDING', 'RETRY_SCHEDULED')
      AND available_at <= now()
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY available_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification_job AS job
SET status = 'PROCESSING',
    lease_owner = :owner_id,
    lease_until = now() + INTERVAL '30 seconds',
    lease_version = lease_version + 1,
    claim_count = claim_count + 1,
    updated_at = now()
FROM candidate
WHERE job.id = candidate.id
RETURNING job.*;
~~~

Keep transactions short: claim, read needed data, and commit. Never hold row locks while calling Slack over the network. HTTP calls can take seconds or time out; keeping transactions open during network I/O increases lock contention and ties up database connections needlessly.

In some designs, expired-lease PROCESSING jobs are reclaimed via a dedicated statement. Check lease expiry and increment lease_version atomically in the same reclaim operation:

~~~sql
WITH expired AS (
    SELECT id
    FROM slack_notification_job
    WHERE status = 'PROCESSING'
      AND lease_until < now()
    ORDER BY lease_until
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification_job AS job
SET lease_owner = :new_owner_id,
    lease_until = now() + INTERVAL '30 seconds',
    lease_version = lease_version + 1,
    claim_count = claim_count + 1,
    updated_at = now()
FROM expired
WHERE job.id = expired.id
RETURNING job.*;
~~~

claim_count tracks how many times a worker acquired processing ownership; attempt_count increments only when an actual Slack call begins. Separating both counters distinguishes a worker crash before dispatch from an executed send attempt.

## 9. Heartbeats and Lease Renewal

If a delivery may take longer than the lease duration, the worker must renew before expiry. Heartbeats must only update if the worker is still the owner and the version matches:

~~~sql
UPDATE slack_notification_job
SET lease_until = now() + INTERVAL '30 seconds',
    updated_at = now()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :owner_id
  AND lease_version = :lease_version
  AND lease_until > now();
~~~

If 0 rows are updated, the worker has lost its lease or the lease expired. The worker must stop further processing steps that could interfere with a new owner. Never renew without checking owner/version, as that would let an old worker steal back a job after ownership transferred.

Pick lease durations from job p99 latency and acceptable interruption windows. Heartbeats should run safely below expiry—for instance, every 1/3 of the lease duration—while avoiding excessive update churn. This is an operational parameter tuned via metrics, not a universal constant.

## 10. Fencing Tokens Prevent Stale Workers from Overwriting New State

A lease may expire while worker A experiences a GC pause or network disconnect. Worker B reclaims the job with a new lease_version. Later, worker A wakes up and tries to write its outcome. If updates only check job ID, A can overwrite B's state.

A fencing token is a version number incremented on every lease grant. Every result write must predicate on owner and version:

~~~sql
UPDATE slack_notification_job
SET status = 'ACCEPTED',
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :owner_id
  AND lease_version = :lease_version
  AND lease_until > now();
~~~

If the update affects 0 rows, the worker no longer holds authority to update the job. Log/emit a metric for the stale worker event and do not overwrite newer state.

Fencing tokens only protect resources that validate the token. Slack's API has no knowledge of your application's lease_version, so it cannot block an old worker whose HTTP request already left after lease expiry. Combine bounded timeouts, pre-dispatch lease checks, internal idempotency, and UNKNOWN states when external outcomes are uncertain.

## 11. Handling Timeouts, Stale Workers, and Duplicate Send Risks

Sending messages is an external side effect outside the database. There is a failure window internal transactions alone cannot close:

1. Worker A sends a request to Slack.
2. Slack may have received and posted the message.
3. The response is lost or worker A stops before saving the outcome.
4. The lease expires; worker B reclaims the job.
5. Worker B does not know whether the prior message was created.

If B immediately resends, recipients may see two messages. Therefore, never claim exactly-once delivery solely from leases or unique constraints.

Practical design:

- Persist DISPATCH_STARTED before invoking the transport.
- Record the attempt ID and lease version.
- Configure reasonable HTTP connect/read timeouts.
- On a successful response, update to ACCEPTED using current owner/version.
- On a definite non-send error, classify as retryable or permanent.
- On timeout after the request may have reached Slack, mark UNKNOWN and run transport-supported reconciliation.
- Only retry UNKNOWN under policies that have evaluated duplicate risk and business impact.

For Incoming Webhooks and chat.postMessage, there is no universal general-purpose idempotency key for Slack to deduplicate every retried request. If the business cannot tolerate duplicates, consider embedding a notification reference in messages for reconciliation, or using an update workflow once a response timestamp is stored.

## 12. Leases and Graceful Shutdown During Deployments

During Kubernetes rollouts or SIGTERM, workers should stop claiming new jobs, finish in-flight work within the grace period, and release leases if possible. If unable to finish, let leases expire so other workers reclaim them.

Shutdown flow:

1. Flip readiness to false to stop receiving unnecessary new traffic/requests.
2. Stop pollers/consumers from claiming new jobs.
3. Let active attempts complete within the grace period.
4. Renew leases only while the worker is still actively processing and can finish safely.
5. If forced to stop, record appropriate state and conditionally release leases on owner/version.
6. Close Slack clients, executors, and database pools after workers have stopped.
7. If killed abruptly, lease expiration enables recovery.

Never release a lease on a job with an in-flight HTTP request whose outcome is unknown and immediately let another worker resend without marking UNKNOWN. Graceful shutdown lowers this probability, though it cannot eliminate crashes or node failures.

## 13. Rate Limits Must Be Shared Across Instances

If 5 worker replicas each limit themselves to 1 request/second, aggregate traffic can reach 5 requests/second. When quotas apply per workspace/app/method or channel, local limits fail to protect shared quotas.

Place a distributed rate limiter ahead of the transport. Every instance queries the same quota coordinator before calling Slack. Keys should match the real scope, potentially including:

- Slack app or installation.
- Workspace/team.
- Web API method.
- Channel when a method has per-channel limits.
- Transport type, if webhook and Web API policies differ.

Do not assume a single global bucket fits all APIs. Slack enforces rate limit tiers per method and workspace; certain message posting methods carry channel-specific pacing limits. Configure policies from current Slack documentation and observed responses.

## 14. Choosing a Distributed Rate Limiter Algorithm

Common choices:

| Algorithm | Characteristics | Best Suited When |
|---|---|---|
| Fixed window | Counts requests within fixed time windows. | Simple policies that tolerate boundary bursts. |
| Sliding window | Tracks traffic over a rolling window. | Smoother distribution than fixed windows needed. |
| Token bucket | Tokens replenish at a steady rate; requests consume tokens. | Controlling average rate plus bounded bursts. |
| Leaky bucket | Smooths output into a constant drain rate. | Shaping traffic into an even stream. |
| Semaphore/concurrency limit | Caps simultaneous in-flight requests. | Protecting connection pools or downstream concurrency; does not replace time-based rate limits. |

Token bucket is a practical starting point for senders. You can enforce workspace/method buckets and channel buckets concurrently. A request proceeds only when all relevant buckets grant permits. If a bucket lacks tokens, compute the retry time and return the job to the schedule rather than sleeping the worker thread.

## 15. Atomic Token Bucket Updates with Redis

With Redis, reading tokens, calculating refills, making the permit decision, and writing back state must be atomic. Splitting into multiple GET and SET commands lets two instances read the same available token and both send.

Use a Redis Lua script to execute the entire step atomically. Redis executes scripts atomically on the server; workers sharing a key are serialized at the update point.

Data model:

~~~text
key: slack:rate:{app}:{team}:{method}:{channel}
fields:
  tokens
  updated_at_ms
TTL: long enough to retain bucket state across idle periods
~~~

The script should obtain time from the Redis server via TIME so JVMs do not need tightly synchronized clocks for bucket math. Core formula:

~~~text
elapsed = max(0, now - updated_at)
tokens = min(capacity, tokens + elapsed * refill_rate)
if tokens >= request_cost:
    tokens = tokens - request_cost
    allowed = true
else:
    wait = (request_cost - tokens) / refill_rate
    allowed = false
store tokens and updated_at
~~~

This is an illustrative algorithm; production scripts must validate inputs, initialize missing keys, manage TTLs, and handle time units precisely. When a request requires multiple buckets, a Lua script can check and consume all buckets atomically if keys share the same Redis Cluster hash slot. If multi-key atomicity is unavailable, use a central limiter or controlled reservation/compensation.

## 16. Handling HTTP 429 and Shared Retry-After

When Slack returns HTTP 429, read the Retry-After header and update the next-allowed timestamp in the shared limiter. All instances must observe that timestamp; if only the instance that received 429 backs off, others will keep sending and prolong the rate limit.

Flow:

1. Classify the response as rate-limited.
2. Parse Retry-After in seconds from Slack's response.
3. Update the shared cooldown for the corresponding rate-limit key.
4. Compute available_at for the job.
5. Transition the job to RETRY_SCHEDULED or deferred state.
6. Other workers acquiring quota read the shared cooldown before dispatching.
7. After the cooldown expires, retry with appropriate jitter to prevent a thundering herd.

If Retry-After is missing or invalid, apply bounded backoff per method policy; never tight-loop retry. Never block worker threads with Thread.sleep during long waits. Store available_at so workers stay free for other jobs.

## 17. Coordinating Multiple Buckets and Avoiding Head-of-Line Blocking

A workspace may contain many channels. If all sends share one small bucket, one throttled channel blocks every other channel. Conversely, using only channel buckets allows total workspace traffic to exceed the workspace quota.

A sound design enforces both:

- Method/workspace bucket to protect aggregate quota.
- Channel bucket to enforce per-channel pacing.
- Method/workspace cooldown when Slack returns corresponding 429s.
- Channel cooldown when policies/responses indicate channel scope.
- Partitioned queues or destination-aware scheduling so one channel does not starve others.

Define clearly which buckets are checked for each method/transport. Never apply a single-channel cooldown across the entire workspace unless Slack responses/policies dictate it. Conversely, never ignore a broader cooldown just because a channel bucket has tokens.

## 18. Behavior When Redis or the Rate Limiter Is Unavailable

When the shared rate limiter loses connectivity, senders need an explicit policy:

- **Fail closed:** pause dispatching because shared quota cannot be verified. Best when exceeding rate limits has severe impact or duplicate/noisy sends are high-risk.
- **Bounded fail open:** fall back briefly to a local emergency limiter set well below expected quota. Best when availability outweighs a quantified quota risk.
- **Queue and defer:** hold jobs in the database and wait for limiter recovery. Often the safest option for non-instant notifications.

Never let every replica fall back to full local quota when Redis drops; that turns a limiter outage into a fleet-wide burst. Use circuit breakers, short timeouts, alerts, and one consistent policy. When Redis recovers, do not flood the backlog; resume dispatching at bucket rates.

## 19. Shared Token Store by Installation

A shared token store lets every instance retrieve the right credentials for a given installation. This does not mean storing all tokens in plaintext inside one Redis hash.

Installation metadata can include:

| Field | Meaning |
|---|---|
| installation_id | Internal key of the installation. |
| app_id | Installed Slack app. |
| team_id / enterprise_id | Workspace or enterprise context. |
| token_type | BOT, USER, or another internal credential type. |
| secret_ref | Reference to secret manager or ciphertext record. |
| token_version | Currently active credential version. |
| scopes | Granted scopes, non-sensitive metadata. |
| expires_at | Access token expiration time, if applicable. |
| status | ACTIVE, REAUTH_REQUIRED, REVOKED, DISABLED. |
| updated_at | Last update timestamp. |

Every API call must resolve the installation from an authenticated tenant/workspace context. Never accept an arbitrary installation ID from a caller request and look up its token. Verify status and scopes before creating clients or calling methods.

## 20. Encrypting Tokens and Versioned Local Caches

If tokens are stored in the database, use envelope encryption or an organization-approved encryption scheme. Encryption keys live in KMS/secret manager; the database stores ciphertext and metadata. If using a secret manager per installation, the database stores only secret references.

Instances can cache tokens to avoid hitting the secret store on every request, provided the cache enforces:

- Short TTLs aligned with the token lifecycle.
- token_version paired with the cached entry.
- Invalidation on token rotation, revocation, or status changes.
- Never logging token values or placing them in metrics.
- Bypassing cache whenever version/status cannot be verified after a critical revocation event.

On credential changes, broadcast invalidation events via pub/sub or a message bus. Pub/sub can drop messages when subscribers are offline; therefore TTL/version checks remain essential as a backstop.

## 21. Token Refresh Requires a Shared Lease or Lock

When Slack token rotation is enabled, multiple workers must not refresh the same installation simultaneously. Using the same refresh token concurrently lets one worker invalidate the token while another tries to use the old value.

Use a per-installation refresh lease:

1. Read token version and expires_at.
2. If the access token has sufficient remaining validity, use it.
3. If refresh is needed, claim an installation refresh lease via atomic update/lock.
4. The lease-holding worker reads the latest refresh token.
5. Call the OAuth refresh endpoint.
6. Persist the new access token, refresh token, expires_at, and new version in a single transaction.
7. Publish an invalidation event.
8. Release the lease.
9. Workers not holding the lease wait or re-read the new version instead of refreshing in parallel.

If the lease expires while a refresh request is in flight, fencing/version checks must stop the stale worker from overwriting a newer token version. If the refresh outcome is unknown due to timeout, never blindly retry with the old refresh token; mark for reconciliation or reauthorization per policy.

## 22. Separating Token Store and Rate Limiter Purposes

Both systems are shared across instances, yet they have different requirements:

| Criterion | Token Store | Rate Limiter |
|---|---|---|
| Data | Credentials and installation metadata. | Token buckets, cooldowns, and quota state. |
| Sensitivity | Very high; holds or references secrets. | Usually holds no credentials, though contains workspace/channel metadata. |
| Durability | Must be durable and backed up securely. | Can use Redis; define behavior if state is lost. |
| Caching | Versioned cache with TTL and invalidation. | Never rely on local cache to grant quota. |
| Access Control | Strictly scoped per workload. | Only workers/limiters can update keys. |
| Rotation | Follows OAuth/credential lifecycle. | Refills, cooldowns, and expirations per policy. |

Separate Redis keyspaces and permissions whenever possible. Token stores prioritize confidentiality and durability; rate limiters prioritize atomic updates, low latency, and clear failover policies.

## 23. Java/Spring Lease-Coordinated Worker Example

Architectural service example; repositories must implement claims using database transactions and atomic statements:

~~~java
@Component
public class SlackJobWorker {
    private final SlackJobRepository jobs;
    private final DistributedRateLimiter limiter;
    private final SlackCredentialResolver credentials;
    private final SlackTransport transport;

    public void pollOnce(String instanceId) {
        jobs.claimNext(instanceId, Duration.ofSeconds(30))
            .ifPresent(job -> process(instanceId, job));
    }

    private void process(String instanceId, ClaimedSlackJob job) {
        LeaseToken lease = job.leaseToken();

        try {
            if (!jobs.renewIfOwner(job.id(), lease, Duration.ofSeconds(30))) {
                return;
            }

            RateLimitDecision decision =
                limiter.acquire(job.rateLimitKeys());

            if (!decision.allowed()) {
                jobs.deferIfOwner(
                    job.id(), lease, decision.retryAt());
                return;
            }

            SlackCredential credential =
                credentials.resolve(job.installationId());

            if (!jobs.markDispatchStarted(job.id(), lease)) {
                return;
            }

            SlackSendResult result =
                transport.send(job.command(), credential);

            jobs.completeIfOwner(job.id(), lease, result);
        } catch (KnownTransientFailure ex) {
            jobs.retryIfOwner(job.id(), lease, ex.retryAt());
        } catch (UnknownDeliveryOutcome ex) {
            jobs.markUnknownIfOwner(job.id(), lease);
        } catch (Exception ex) {
            jobs.failOrClassifyIfOwner(job.id(), lease, ex);
        }
    }
}
~~~

Repository methods must verify lease owner and fencing version inside update statements. Never catch generic exceptions and blindly retry everything; classify auth, missing-scope, rate-limit, timeout, and payload errors per policy. Specifically, a post-dispatch timeout may be UNKNOWN rather than a safely retryable transient failure.

## 24. Kubernetes Deployment and Multi-Replica Rollouts

When running on Kubernetes:

- Use Deployment replicas for API and workers; consider separating the worker Deployment to scale independently.
- Configure resource requests/limits and thread pools appropriately so one instance does not over-claim jobs.
- Transition readiness to false before shutdown; do not fail liveness merely for transient Slack errors.
- Set `terminationGracePeriodSeconds` large enough for workers to stop claiming and finish active attempts.
- Inject secrets from external secret providers or workload identities; never bake them into images.
- Keep database migrations backward-compatible during rolling deployments; never break old pods' reads mid-rollout.
- Rate limiters and token store endpoints are shared services; configure separate timeouts, pools, and retries.
- Monitor replica counts, active leases, expired leases, queue age, and 429s.
- Do not use pod name as installation identity; use a unique process-execution owner ID and store-issued lease versions.

Scale workers by backlog and queue latency, not CPU alone. Slack quota may be the primary ceiling; adding replicas while the limiter is deferring every job adds contention without increasing throughput.

## 25. Clocks, Network Partitions, and Failover

Leases, token expirations, Retry-After, and distributed limiters depend on time. Use timestamps provided by the database/Redis server for lease comparisons and bucket refills so JVM clock skew does not interfere. Sync NTP for log timestamps and inbound timestamp verification.

During a network partition:

- Workers unable to reach the lease store must stop claiming new jobs.
- Workers losing connectivity after dispatch must record UNKNOWN if unsure whether Slack received the message.
- Unreachable Redis limiters must follow the chosen failure policy—never fall back to unlimited quotas.
- Unreachable token stores must not fetch credentials from unverified sources or expired/revoked caches.
- After failover, inspect expired leases, incomplete refresh operations, and queue backlogs before raising worker concurrency.

An expired lease does not prove the prior worker died; it only permits a new owner to take over per policy. Fencing tokens and conditional updates protect internal state, but cannot recall an HTTP request already sent to Slack.

## 26. Observability for Distributed Coordination

Track shared metrics to catch coordination bugs:

| Metric | Meaning |
|---|---|
| slack.jobs.claimed | Count of claimed jobs. |
| slack.jobs.lease_renew_failed | Count of failed lease renewals. |
| slack.jobs.lease_expired | Count of expired leases. |
| slack.jobs.stale_write_rejected | Updates rejected due to invalid fencing token/owner. |
| slack.rate_limit.allowed | Limiter permits granted. |
| slack.rate_limit.deferred | Limiter deferrals. |
| slack.rate_limit.backend_unavailable | Times shared limiter was unreachable. |
| slack.token.refresh_lock_wait | Wait time for refresh lease. |
| slack.token.refresh_failed | Count of failed token refreshes. |
| slack.token.cache_version_mismatch | Times cache detected a stale version. |
| slack.delivery.unknown | Deliveries with uncertain outcomes. |

Keep metric tags low-cardinality. Never use job IDs, installation IDs, channel IDs, or token versions as tags if values can grow large. Put investigation IDs into structured logs or controlled traces.

Logs should include instance ID, internal job ID, lease version, attempt, rate-limit decision, installation reference, transport, and outcome. Never log tokens, webhook URLs, or sensitive message content.

## 27. Multi-Instance Testing

Key test cases:

- Two workers concurrently claiming from the same queue receive distinct jobs.
- Worker A holds a lease; worker B cannot claim that job before expiry.
- Worker A dies; after expiry, worker B reclaims the job.
- Worker A wakes up after B reclaims; updates with the old lease version are rejected.
- Failed heartbeats cause the worker to halt processing or refrain from writing results.
- Multiple instances acquiring from the limiter never exceed the configured token bucket.
- HTTP 429 from one worker updates shared cooldown and other workers defer too.
- Unavailable Redis limiter triggers the right fail-closed/fail-open policy.
- Two instances refreshing the same installation yield only one refresh owner.
- New token version published; other instances' caches invalidate or expire on TTL.
- Revoked token stops stale cache usage within policy limits.
- Rolling shutdown halts new claims and allows lease recovery if killed.
- Post-dispatch timeouts produce UNKNOWN rather than blind retries.

Use integration tests against real databases/Redis or Testcontainers to validate transactions, Lua scripts, unique constraints, and concurrency. Pure mocks cannot prove distributed atomicity.

## 28. Production Checklist

- [ ] Job state and retry schedules are durably persisted, not just held in JVM memory.
- [ ] Lease claim/renew/release operations are atomic.
- [ ] Leases carry owner, expiry, and fencing version.
- [ ] Every job update checks owner/version; stale writes are rejected.
- [ ] HTTP calls never run inside transactions holding row locks.
- [ ] Post-dispatch timeouts transition to UNKNOWN with a reconciliation policy.
- [ ] Shared rate limiters match exact app/workspace/method/channel scopes.
- [ ] Required buckets update atomically.
- [ ] HTTP 429 and Retry-After update shared cooldowns.
- [ ] Workers defer jobs rather than sleeping threads for long waits.
- [ ] Redis/backend limiters have explicit failure policies, timeouts, and alerts.
- [ ] Token stores map credentials by app/workspace/installation.
- [ ] Tokens are encrypted or referenced via secret manager; never stored casually in plaintext.
- [ ] Token caches enforce TTLs/versions/invalidation and never log secrets.
- [ ] Token refreshes are guarded by leases/locks and updated atomically.
- [ ] Shutdowns stop new claims, drain attempts, and conditionally release leases.
- [ ] Metrics exist for lease expirations, stale writes, limiter deferrals, token refreshes, and UNKNOWN outcomes.
- [ ] Integration tests cover multiple workers, concurrency, failover, and rolling shutdowns.

## 29. Key Principles to Remember

Across multiple instances, leases coordinate job ownership, fencing versions stop stale workers from overwriting state, distributed rate limiters enforce quotas across replicas, and shared token stores supply per-installation credentials while synchronizing refreshes and rotations. All such state requires an authoritative store, atomic operations, and recovery rules for instance or network failures.

Leases do not guarantee exactly-once Slack API calls. A request may reach Slack before a worker loses its lease or times out; rely on attempt records, UNKNOWN states, and reconciliation instead of blind retries. Rate limiters must be shared across all workers at real quota scopes, obey Retry-After, and define failure policies if the limiter backend disconnects. Token stores need encryption, versioning, cache invalidation, and refresh leases. Combining DB-backed job state, fenced leases, distributed limiters, secure token stores, and concurrency tests lets Java/Spring scale horizontally while keeping duplicates, rate limits, and credential lifecycles under control.
