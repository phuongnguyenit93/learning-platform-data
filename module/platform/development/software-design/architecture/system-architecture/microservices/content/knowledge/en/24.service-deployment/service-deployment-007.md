# Managing Jobs, Scheduled Tasks, and Preventing Duplicate Execution in Microservices

## Lesson Objectives

After this lesson, learners can distinguish between **scheduling**, **execution coordination**, and **business side-effect control**; identify why a job executes multiple times across multi-instance deployments; choose among Spring Boot Scheduler, distributed locks, Kubernetes CronJobs, Quartz, or queue-based systems; design idempotency, leases, retries, and failure recovery; and organize observability, releases, and testing so jobs remain safe as the system scales.

## 1. Jobs and Scheduled Tasks in Microservices Architecture

A **job** is work that runs outside the lifecycle of an HTTP request, often taking substantial time, requiring scheduling, or running in the background. A **scheduled/recurring task** is a job triggered by an interval or a defined schedule.

Familiar examples in an e-commerce system:

- Daily at 02:00 UTC, reconcile payments with providers.
- Every 15 minutes, aggregate transaction metrics for reporting.
- Hourly, purge expired temporary records.
- Nightly, generate periodic invoices, send notifications, or bill subscriptions.
- Periodically scan unpublished outbox events.
- Run maintenance, backfills, or batch data-repair jobs.

These tasks can be triggered by cron, admin APIs, database-stored schedules, message brokers, or workflow engines. A given job may be retried after failures, caught up after downtime, or triggered manually for data recovery.

**Core problem:** In microservices, a service typically runs multiple Pods/instances for load and fault tolerance. If every instance independently runs the same schedule, a single scheduled tick turns into multiple executions. Furthermore, even when only one instance claims the job, network faults and retries can still cause the same business effect to happen multiple times.

~~~text
           02:00 UTC — Scheduled job due
                          |
          +---------------+---------------+
          |               |               |
      Order v1 / A    Order v1 / B    Order v1 / C
      @Scheduled      @Scheduled      @Scheduled
          |               |               |
          +---------------+---------------+
                          |
                 All process day D
             (risk of running 3 times)
~~~

Never conflate these three distinct events:

1. **A schedule trigger:** the system determines a scheduled time is due.
2. **An execution claim/lease:** a worker acquires the right to process a job or partition of work.
3. **A business effect:** creating an invoice, charging a card, sending an email, transitioning state, or updating records.

Reducing duplicate triggers helps, yet that alone never guarantees business effects are not duplicated.

## 2. Common Causes of Duplicate Job Execution

### 2.1 Multiple Instances Running the Same Scheduler

In Spring Boot, methods annotated with `@Scheduled` register inside **each Spring process**. Three Pods carrying the scheduler bean will all invoke the method when the schedule fires. The annotation itself provides no distributed lock.

### 2.2 Rolling Deployments and Overlapping Versions

During deployment, old and new instances coexist. If both have schedulers enabled, the same schedule fires on both groups. New replicas becoming Ready does not imply old replicas have finished running active jobs.

### 2.3 Retries Caused by Timeouts or Lost Responses

A worker sends a request to the Payment API; the provider processes it successfully, yet the response times out. Uncertain of the outcome, the worker retries, risking a duplicate charge.

### 2.4 Next Period Starts Before the Prior Run Finishes

A task takes 20 minutes to run yet triggers every 15 minutes. With multiple workers or asynchronous execution, two runs can process overlapping datasets concurrently.

### 2.5 Schedulers Operating with At-Least-Once Semantics

Some schedulers/controllers or queues recreate runs to recover from failures. For instance, Kubernetes CronJobs do not guarantee creating **exactly one** Job per scheduled tick across all failure modes; occasionally multiple Jobs or zero Jobs can occur. Idempotent job design remains mandatory.

### 2.6 Operators Running Catch-Ups or Manual Triggers

A missed schedule from maintenance is re-run, while an operator also triggers the job via an admin API. Without a business key and coordination, both requests can process the same period simultaneously.

## 3. Identifying the Right Deduplication Unit: Job Name and Business Key

Deduplication must bind to the **business identity** of the run, not merely a method name or a random timestamp.

Example daily reporting job:

~~~text
job_name       = daily-settlement
business_key   = 2026-11-11
run_id         = 97c... (a single execution attempt)
~~~

**job_name + business_key** represents one logical outcome to produce, while **run_id** distinguishes individual execution attempts. One business key can have multiple attempts across retries; the final outcome must satisfy idempotency rules.

Example business keys:

| Task | Suitable Business Key |
| --- | --- |
| Daily transaction settlement | Business date + currency or tenant |
| Monthly subscription billing | Subscription ID + billing period |
| Expiration notification | Recipient + business event + notification type |
| Sales report export | Tenant ID + reporting period + report type |
| Expired object deletion | Object ID + action type |
| Batch data sync | Dataset + offset/checkpoint range |

A business key must be stable enough for a retry to recognize the exact prior work. If a job is intended to regenerate a report under a new definition version, include the report definition version in the key or model explicit rerun states rather than erasing prior history.

## 4. Common Deployment Patterns

| Pattern | How It Works | Suitable When | Key Considerations |
| --- | --- | --- | --- |
| Spring `@Scheduled` on one instance | Scheduler runs inside the app | Exercises, single-instance services, non-critical tasks | Scaling out to multiple instances triggers duplicates |
| Spring `@Scheduled` + distributed lock | All instances trigger; one wins the lock | Simple jobs inside multi-replica apps | Lease expiration, crashes, lock duration, and idempotency |
| Kubernetes CronJob | Control plane spawns a Kubernetes Job on cron | Independent jobs packaged in their own container on K8s | `ConcurrencyPolicy` does not guarantee exactly-once |
| Quartz clustered | Nodes coordinate via a shared job store | Complex schedules, dynamic triggers, misfire handling | Requires proper clustering, persistence, and recovery config |
| Scheduler + queue + worker | Scheduler creates work items; workers pull from queue | High volume, work sharding, controlled retries | At-least-once delivery, dedup, and idempotent consumers |
| Workflow engine | Orchestrates multi-step flows, state, and compensation | Long multi-service processes needing full traceability | Operational complexity and state modeling |

No single choice is universally optimal. For simple tasks, pick the mechanism with the fewest moving parts that still meets reliability needs. For tasks lasting hours or needing thousands of workers, decouple scheduling from execution and split work into queued items.

## 5. Spring Boot @Scheduled: Understanding Actual Behavior

Simple scheduling example:

~~~java
@Configuration
@EnableScheduling
public class SchedulingConfiguration {
}

@Component
public class CleanupScheduler {
    private final CleanupService cleanupService;

    public CleanupScheduler(CleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @Scheduled(cron = "0 0 2 * * *", zone = "UTC")
    public void cleanExpiredRecords() {
        cleanupService.deleteExpiredRecords();
    }
}
~~~

In Spring cron expressions, the string above has **six fields** (second, minute, hour, day of month, month, day of week), firing daily at 02:00 UTC. Linux cron and Kubernetes CronJob use **five fields**, so never copy expressions between schedulers without checking syntax.

With Spring `@Scheduled`, understand that:

- Each application context registers its own scheduler; scaling from 1 to 3 Pods does not merge them into one scheduler.
- `@Scheduled` is not a distributed lock, does not record durable executions, and does not solve retries.
- `fixedDelay`, `fixedRate`, and `cron` follow different timing semantics; altering thread pools or using async execution can allow overlapping runs.
- Long jobs need timeouts, progress reporting, and shutdown rules; never rely solely on the JVM receiving `SIGTERM` to assume work finished.

You can disable jobs via configuration on regular instances and enable the scheduler only on a dedicated single-replica deployment. This reduces replica-driven duplicates, yet a single-instance scheduler becomes a single point of failure without failover; idempotency is still required.

## 6. Distributed Locks: Allowing Only One Worker Authority at a Time

A **distributed lock** lets multiple instances contend while granting ownership to at most one instance for a time window. Locks typically live in a shared store such as a database or Redis.

For jobs running inside Spring Boot, you can use ShedLock with JDBC:

~~~java
@Configuration
@EnableScheduling
@EnableSchedulerLock(defaultLockAtMostFor = "PT45M")
public class JobSchedulingConfig {

    @Bean
    public LockProvider lockProvider(DataSource dataSource) {
        return new JdbcTemplateLockProvider(
            JdbcTemplateLockProvider.Configuration.builder()
                .withJdbcTemplate(new JdbcTemplate(dataSource))
                .usingDbTime()
                .build()
        );
    }
}
~~~

~~~java
@Component
public class DailyReconciliationJob {
    private final ReconciliationService service;

    public DailyReconciliationJob(ReconciliationService service) {
        this.service = service;
    }

    @Scheduled(cron = "0 0 2 * * *", zone = "UTC")
    @SchedulerLock(
        name = "daily-reconciliation",
        lockAtMostFor = "PT45M",
        lockAtLeastFor = "PT1M"
    )
    public void execute() {
        service.reconcileDuePeriods();
    }
}
~~~

This example requires a compatible ShedLock dependency for your Spring version, enabling the lock provider config, and creating the JDBC lock table per the library's schema. `@SchedulerLock` has no effect unless lock execution is properly wired in the app.

**lockAtMostFor** bounds how long the lock stays held if a worker crashes; it must exceed valid maximum runtime unless leases are safely renewed. **lockAtLeastFor** prevents back-to-back runs across clock skew or ultra-short jobs; it does not replace idempotency.

Choosing **usingDbTime()** anchors lock timestamps to the database clock instead of per-JVM clocks in supported JDBC setups. A consistent clock eliminates one class of bugs, though not all risks.

### Important Limitation of Lease Locks

Suppose worker A wins a 15-minute lock. After 15 minutes, A stalls on a network call without dying; the lock expires and worker B claims execution. If A wakes up, **A and B can run concurrently**. Lease-based locks reduce concurrent execution, not guarantee absolute side-effect exclusion.

Complementary measures:

- Use monotonically increasing **fencing tokens** and make storage reject stale tokens.
- Guard state changes with conditional SQL or `UNIQUE` constraints on business keys.
- Pass idempotency keys when calling external APIs that support them.
- Maintain heartbeats and lease extensions when supported, paired with timeouts to stop runaway hung jobs.
- Break tasks into small work units so crashed workers can resume cleanly.

A lock keyed solely by job name is too coarse if independent tenants or dates can run in parallel. Lock by **job_name + business_key** or partition, provided each lock still protects all conflicting resources.

## 7. Kubernetes CronJob: Orchestrating as a Dedicated Resource

On Kubernetes, `CronJob` is a natural fit when a task can run as a standalone container rather than embedding schedulers inside every service replica.

Example configuration:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconciliation
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 3
      activeDeadlineSeconds: 1800
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconciliation
              image: registry.example.com/billing-worker:1.0.0
              args: ["--job=daily-reconciliation"]
              resources:
                requests:
                  cpu: "100m"
                  memory: "256Mi"
                limits:
                  cpu: "1000m"
                  memory: "1Gi"
~~~

Field meanings:

- **schedule:** 5-field Kubernetes cron; runs at 02:00 UTC.
- **timeZone:** specifies schedule timezone; requires a Kubernetes version supporting this field.
- **concurrencyPolicy: Forbid:** skips spawning a new run if the controller sees a prior Job from **this exact CronJob** still active. Skipped ticks may not run on schedule.
- **Replace:** replaces the running Job, risking mid-flight interruption; unsafe for operations that cannot be aborted cleanly.
- **Allow:** allows overlapping runs; use only when jobs are independent or guarded against conflict.
- **startingDeadlineSeconds:** grace window to start after a missed tick due to controller lag/outage; not a "business retry" setting.
- **backoffLimit:** Job-level Pod failure retry cap; retries mean the same task can re-execute.
- **activeDeadlineSeconds:** total active Job runtime cap; expiry can terminate the running process.
- **ttlSecondsAfterFinished:** cleans up finished Job/Pod objects after TTL, unrelated to business data retention.

**Understanding Forbid accurately:** it regulates concurrency only among Jobs owned by **the same CronJob**. It does not block another CronJob, an external cron, or manual invocations from triggering the same business work. Kubernetes CronJob also does not promise strictly one Job creation per schedule tick. For high-value side effects, enforce business keys and idempotency in the processing layer.

If a job overruns its period and triggers skips, decide the **catch-up** policy explicitly at design time instead of assuming the next run automatically covers missing periods.

## 8. Decoupling Scheduling and Execution via Queues

When processing millions of records, a single scheduler should not shoulder all data itself. Common architecture:

~~~text
Scheduler
   |
   | create work items: (jobName, businessKey, partition)
   v
Durable job store / outbox
   |
   v
Message broker / queue
   |
   +------------+-------------+
   |            |             |
 Worker A     Worker B      Worker C
   |            |             |
   +------------+-------------+
                |
        Business DB / APIs
~~~

The scheduler only decides **which period needs processing** and records durable work. Workers claim partitions, save checkpoints, retry failing items, and mark completion. Queues enable horizontal scale-out, though most brokers provide at-least-once delivery: if a worker finishes before acking, the message redelivers.

Designs should include:

- Work items carrying stable business keys and explicit partition IDs.
- Durable per-partition state so entire batches never need full restarts.
- Idempotent consumers recording processed event/message IDs where appropriate.
- Concurrency caps, API rate limits, in-flight bounds, and backpressure.
- Retries with exponential backoff + jitter; dead-letter queues for non-retryable failures.
- Mechanisms for stuck jobs, checkpoints, and crash recovery.
- Aggregated tracking to know when "period D is complete" across multiple workers.

If registering jobs in a database before publishing messages, address **dual-write**: the DB commits yet publishing fails. Transactional outboxes or reliable dispatch/reconciliation prevent lost work across this failure gap.

## 9. Idempotency: Preventing Duplicate Effects Even When Triggers Repeat

**Idempotent** means executing the same logical request multiple times produces the exact same desired state as executing it once. This is foundational because distributed systems can never guarantee a job "will never run twice."

Example: a monthly subscription billing job must avoid creating two invoices for the same subscription and period.

~~~sql
CREATE TABLE invoice (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subscription_id BIGINT NOT NULL,
    period_start DATE NOT NULL,
    amount_cents BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_invoice_subscription_period
        UNIQUE (subscription_id, period_start)
);
~~~

When two workers race to create an invoice:

~~~sql
INSERT INTO invoice (
    subscription_id, period_start, amount_cents
)
VALUES (
    :subscription_id, :period_start, :amount_cents
)
ON CONFLICT (subscription_id, period_start) DO NOTHING;
~~~

The `UNIQUE` constraint protects the database **even when both workers pass a pre-INSERT SELECT check**. Decide how to handle an existing row: read and return the prior record, verify matching values, or raise an error if the same key carries conflicting payloads. Never silently ignore critical mismatches.

For external API payments, internal table `UNIQUE` constraints cannot stop the provider from receiving two requests. Pass a **provider idempotency key**—for example, deterministically derived from subscription and billing period. On response timeout, query status by key before issuing a new command.

**Idempotency keys must remain stable across retries.** Never generate a fresh UUID on each retry for the same payment, or the external system will treat them as distinct operations.

### Distinguishing Three Deduplication Layers

| Mechanism | Protects Against | Does Not Guarantee |
| --- | --- | --- |
| Distributed lock | Concurrent execution by two workers at the same time | Preventing duplicate effects after crashes/lease expiry |
| Job run dedup by business key | Creating multiple logical job records for the same period | External non-DB effects executing only once |
| Idempotent business operation | Same logical request creating duplicated effects | Triggering strictly on schedule |

Reliable designs combine layers rather than treating them as mutually exclusive.

## 10. Using a `job_run` Table to Track Progress and Claim Work

Important jobs need durable state rather than merely logging "started" and "finished":

~~~sql
CREATE TABLE job_run (
    job_name VARCHAR(100) NOT NULL,
    business_key VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    owner_id VARCHAR(100),
    lease_until TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_name, business_key)
);
~~~

Example state transitions:

~~~text
PENDING -> RUNNING -> SUCCEEDED
             |
             +----> RETRY -> RUNNING -> SUCCEEDED
             |
             +----> FAILED (needs intervention or explicit policy)
~~~

Registering a logical job run safely:

~~~sql
INSERT INTO job_run (job_name, business_key, status)
VALUES (:job_name, :business_key, 'PENDING')
ON CONFLICT (job_name, business_key) DO NOTHING;
~~~

**The INSERT above only registers the job record**; it does not grant execution ownership. Workers must claim atomically, e.g., in PostgreSQL:

~~~sql
UPDATE job_run
SET status = 'RUNNING',
    owner_id = :owner_id,
    lease_until = now() + INTERVAL '15 minutes',
    attempt_count = attempt_count + 1,
    started_at = now(),
    updated_at = now()
WHERE job_name = :job_name
  AND business_key = :business_key
  AND (
    status IN ('PENDING', 'RETRY')
    OR (status = 'RUNNING' AND lease_until < now())
  )
RETURNING attempt_count;
~~~

If zero rows return, the worker failed to claim the job on that pass. If one row returns, the worker holds the database claim. This example uses database time to avoid clock skew; add appropriate heartbeats, timeouts, and recovery.

Upon completion, only the current owner (`owner_id`/attempt token) may transition the row to `SUCCEEDED`. Still, **checking ownership on the status table does not stop a stalled old worker from sending external side effects** after its lease expired. Non-idempotent writes require fencing tokens at write targets or business-level idempotency.

Never dump huge payloads, verbose logs, or sensitive data into `job_run`. Store keys, status, timestamps, attempts, and artifact references needed for operations.

## 11. Leases, Heartbeats, and Fencing Tokens

Imagine two workers and a 10-minute lease:

~~~text
02:00  A claims job, token = 14, lease until 02:10
02:03  A temporarily loses network connectivity without dying
02:10  Lease expires
02:11  B reclaims job, token = 15
02:12  A recovers and resumes writing
~~~

If both A and B write unchecked, the job duplicates work despite properly timed locks. This is why **a lease does not equal permanent exclusivity**.

A fencing token is a monotonically increasing ownership generation issued with each lease. Downstream stores or target systems must reject operations bearing tokens older than the latest accepted token. Logging or storing tokens in the lock table without enforcing them at the write target offers zero protection against duplicate side effects.

External systems often lack fencing support; use alternatives: idempotent operations, unique constraints, conditional updates, API idempotency keys, or reconciliation. For long jobs, lease-extending heartbeats and sensible timeouts help, yet never replace write-side protections.

## 12. Retries, Timeouts, and Failure Handling

Jobs fail due to transient faults (networks, deadlocks, rate limits), business errors (invalid data), configuration bugs, or indeterminate outcomes (response timeouts after external commits).

### Deliberate Retries

- **Retryable:** transient network faults, HTTP 429/503, deadlocks, or busy resources if operations are safe to repeat.
- **Never retry infinitely:** schema-invalid payloads, permanent permission denials, invalid business data.
- **Exponential backoff + jitter:** prevent flocks of workers from hammering a recovering dependency simultaneously.
- **Attempt caps:** past threshold, move to manual intervention, dead-letter storage, or review queues.
- **Distinguish timeouts from confirmed failures:** when side effects may have succeeded, look up or reconcile status before re-sending.

### Crashes at Different Points

| Crash Point | Risk | Mitigation |
| --- | --- | --- |
| Before claim | Work unclaimed | Another worker picks it up on next pass |
| After claim, before side effect | Job stuck `RUNNING` | Lease expires and job is reclaimed |
| After DB commit, before `SUCCEEDED` | Re-running repeats action | Unique constraints and idempotent operations |
| After external API succeeds, before ack | Re-calling external API | Idempotency keys and status lookups |
| Mid-backfill | Partial data | Checkpoints, idempotent batches, resume |
| Shutdown mid-job | Interrupted work | Graceful shutdown, lease/timeout, recovery |

Never assume a local database transaction rolls back side effects in external systems or another microservice's database.

## 13. Managing Schedules, Timezones, and Missed Runs

**Cron expressions** specify wall-clock schedules by timezone. **Fixed rate** triggers at regular intervals; **fixed delay** waits a fixed pause after the previous run finishes. Pick schedule types matching business semantics.

Decisions to settle upfront:

1. **Timezone:** UTC is convenient for multi-region operations. If billing follows local calendar days, explicitly specify the business timezone.
2. **Daylight Saving Time (DST):** in some timezones, certain local hours skip or occur twice. Define how skipped or repeated triggers behave.
3. **Misfire / missed schedule:** if the cluster was down at trigger time, skip, run once to catch up, or run every missed period?
4. **Overruns past interval:** skip, queue, coalesce, or run concurrently? Decide from business rules.
5. **Manual reruns:** allow re-running a past period with the same business key under RBAC, auditing, and explicit result-regeneration rules.

For daily reports, avoid computing `"yesterday"` from the clock when a worker starts. If a 02:00 schedule slips to the next day, that formula processes the wrong period.

Safer practice: have the scheduler register an explicit **business_date** in the job store; workers read `business_date` from the record rather than guessing from start time. During recovery, the scheduler scans for periods lacking `SUCCEEDED` and registers missing work items protected by unique keys.

### Catch-Up Timeline Example

~~~text
Day D        02:00  Aggregation job for period D-1 is due
               |
               +--- Scheduler goes offline
Day D+1      10:00  Scheduler recovers
               |
               +--- Query job_run / completed periods
               +--- Register missing periods with exact business_date
               +--- Workers process under rate limits
~~~

Catch-up policies must account for burst load and work relevance: month-old reminder emails might be skipped, whereas financial settlements typically require full completion.

## 14. Safe Deployment, Scaling, and Shutdown

A job working locally can break in production if instance lifecycles are ignored.

**Rolling updates:** while old and new versions coexist, both may schedule ticks. Ensure locks/job stores and business keys remain compatible across versions.

**Scale-up and autoscaling:** adding app replicas must never multiply invoices generated for one period. Separate worker deployments from API deployments if resource/scaling profiles diverge.

**Graceful shutdown:** on stop signals, instances should stop claiming new jobs, allow active runs a bounded window to finish or checkpoint, and release/expire leases per policy. Never treat termination grace periods as guarantees that all work finishes.

**Resource isolation:** heavy jobs can hog CPU, thread pools, and DB connections, degrading user-facing APIs. Use separate Pods/workers, concurrency limits, isolated pools, rate limits, and off-peak windows.

**Versioned job payloads:** when new code processes backlogged work items, payload schemas and business rules must remain compatible. Version payloads where needed and handle transitions cleanly.

**Readiness/health:** a Ready Pod only confirms it can accept work per configuration—not that scheduled jobs succeeded. Track scheduler health, pending job age, and last-success timestamps via dedicated metrics.

## 15. Observability and Operations

Every critical job should answer: which periods were due, which ran, which failed, who owns active runs, how many retries happened, whether business effects persisted, and how to recover?

Useful structured log fields:

~~~text
job_name=daily-reconciliation
business_key=2026-11-11
run_id=1cb9...
attempt=2
owner_id=worker-3
state=RUNNING
trace_id=...
started_at=...
~~~

Key metrics:

- **jobs_started_total / jobs_completed_total / jobs_failed_total:** broken down by job name and outcome.
- **job_duration_seconds:** execution duration histogram.
- **job_queue_lag_seconds:** delay from due time to worker start.
- **job_last_success_timestamp_seconds:** last successful timestamp for critical jobs.
- **job_retry_total:** retry counts and error classes.
- **job_stuck_count / job_lease_expired_total:** detects stranded work items.
- **job_duplicate_prevented_total:** duplicate attempts blocked by constraints/idempotency.
- **job_pending_count:** unprocessed backlog and catch-up health.

Never put unbounded identifiers like `business_key`, user ID, or `run_id` into **metric labels**, which explodes cardinality. Keep them in structured logs/traces or `job_run`. Alerts should reflect business commitments—e.g., "yesterday's settlement has not reached SUCCEEDED by 05:00 UTC"—rather than merely "missing started log."

For jobs with material side effects, audit manual triggers, rerun reasons, execution timestamps, and reconciliation results. Tokens, payment details, and personal data must never appear verbatim in logs.

## 16. Testing Duplication and Recovery Scenarios

Never stop at testing one green local run. These cases directly validate safety in microservices:

| Scenario | What to Verify |
| --- | --- |
| Two instances hit schedule simultaneously | Only one wins the lock for the logical key, or both stay safe via idempotency |
| Two workers claim the same business key | Atomic claim grants ownership to at most one worker per valid window |
| Worker crashes before side effect | Job recovers cleanly after lease/timeout |
| Worker crashes after commit, before ack | Re-run produces zero extra invoices/payments |
| Lease expires while worker A is still alive | Stale worker cannot corrupt effects once B takes over |
| Retry after provider succeeded but response timed out | Unchanged idempotency key and status reconciliation |
| Schedule missed for a day | Catch-up registers exact missed period without miscomputing "yesterday" |
| Job overruns into next schedule | Concurrency/catch-up follows policy |
| Rolling deployment | Coexisting old/new schedulers never duplicate business effects |
| Manual rerun of `SUCCEEDED` period | Returns completed status or executes controlled rerun workflow |

At the integration test level, use real databases via compatible test containers to verify atomic claims, `UNIQUE` constraints, and transactions. Synchronize two threads with a barrier submitting the same business key simultaneously to assert exactly one effect occurs. Simulate crashes at critical boundaries: post-DB-commit/pre-ack, post-API-call/pre-response, and right around lease expiration.

Do not turn every variation into slow full-system E2E tests. Prove idempotency and claiming mostly at component/integration layers, reserving E2E tests selectively for critical cross-service paths.

## 17. Complete Design Example: Daily Payment Reconciliation

Suppose Billing Service runs three replicas, reconciles transactions per **UTC business day**, and must never issue adjustment commands twice.

### Division of Responsibilities

1. **Scheduler** fires at 02:00, determines the due business date, and inserts `(daily-reconciliation, business_date)` into `job_run` with a unique key.
2. **Dispatcher/worker** claims pending records with leases and attempt IDs. Small systems can use `@Scheduled` + locks; large ones push work items onto a queue.
3. **Processor** reads transactions for the `business_date` stored in `job_run`, paginates, and saves checkpoints. Every adjustment carries a unique business key.
4. **Payment provider adapter** attaches idempotency keys to side-effecting calls; on timeout, it queries or reconciles instead of blindly re-issuing mutations.
5. **Completion** flips to `SUCCEEDED` only when all partitions satisfy expectations, reconciliation data is complete, and zero unresolved errors remain.
6. **Observer** tracks pending/failed jobs, job age, prevented duplicates, and last success, backed by an RBAC-protected, audited admin rerun API.

### Example Idempotency Key for an Adjustment

~~~text
job_name:           daily-reconciliation
business_key:       2026-11-11
payment_id:         pay_123
adjustment_type:    REFUND_CORRECTION
adjustment_key:     daily-reconciliation/2026-11-11/pay_123/REFUND_CORRECTION
~~~

Every retry of the same adjustment reuses that exact **adjustment_key**. The database enforces a unique constraint on `adjustment_key`, and provider API calls pass the corresponding idempotency key if supported. If a second adjustment is legitimately required by a later business decision, assign a distinct audited business identifier—never silently generate new UUIDs on retry.

### Behavior Under Failures

- Scheduler down at 02:00: on recovery, finds missing `business_date` runs without `SUCCEEDED` and registers catch-ups.
- Two instances register simultaneously: unique key in `job_run` deduplicates.
- Worker dies mid-run: lease expires; another worker resumes from the checkpoint.
- Worker retries payment adjustment: unique keys and provider idempotency prevent double effects.
- Reconciliation mismatch found: job moves to `FAILED`/`NEEDS_REVIEW` preserving evidence; never mark `SUCCEEDED` merely because the loop finished.
- Operator triggers rerun: targets the same business key, logs rationale, and obeys policies for completed or resolved errors.

## 18. Common Mistakes

**"@Scheduled alone is enough."** It schedules locally per instance without distributed coordination.

**"Kubernetes Forbid guarantees once-only execution."** `Forbid` only prevents overlap within one CronJob; it never provides exactly-once business effects.

**"A distributed lock solves everything."** Leases can expire while stalled workers remain alive. Protect writes or enforce idempotency.

**"Checking SELECT before INSERT prevents duplicates."** Two workers can both see "missing" and both `INSERT`. Use `UNIQUE` constraints and atomic DB operations.

**"Retry with a fresh request ID so it goes through."** For payments or notifications, changing keys per retry turns one logical action into multiple real side effects.

**"The job runs at 02:00 so always process yesterday."** Delayed or catch-up runs computing from current wall-clock time pick the wrong period.

**"If the Pod stops, the job rolls back automatically."** Side effects committed to other databases or external APIs do not undo themselves.

**"Logging started/finished is enough."** You need business keys, durable state, attempts, owners, timestamps, and recovery tooling.

**"Set a huge lock TTL to prevent double execution."** Overly long TTLs delay crash recovery; overly short TTLs risk overlaps. Balance runtime, heartbeats, and write safety.

**"One global lock for all tenants."** Overly broad locks crush throughput; scope locks to the true conflict boundary.

## 19. Production-Readiness Checklist for Jobs

- [ ] Defined unique business units and business keys stable across retries.
- [ ] Clarified ownership: who schedules, claims, executes, and confirms completion.
- [ ] Multiple instances or rolling deployments cannot duplicate business effects.
- [ ] `UNIQUE` constraints or idempotency guard critical write targets.
- [ ] Leases/heartbeats/fencing or equivalents protect against stalled live workers.
- [ ] Jobs enforce timeouts, retry caps, backoff, and non-retryable error paths.
- [ ] Policies exist for catch-up, overlap, timezones, DST, and manual reruns.
- [ ] Large or long jobs use batching and checkpoints.
- [ ] Resource usage and concurrency do not degrade critical HTTP services.
- [ ] Durable state, logs/traces/metrics, late-run alerts, and recovery runbooks exist.
- [ ] Tested post-commit crashes, post-timeout retries, and concurrent workers.
- [ ] Operational runbooks cover failed periods or external side effects with unknown outcomes.

## 20. Practice Exercise

Design a **monthly subscription invoicing job** for a system comprising Subscription Service, Billing Service, and Payment Provider. Billing Service runs four replicas on Kubernetes; the payment provider may time out after accepting a charge.

Specify: (1) business key per invoice; (2) `job_run` status table and corresponding `UNIQUE` constraints; (3) Spring `@Scheduled` + locks vs. CronJob + queues; (4) handling two workers claiming the same period; (5) idempotency keys passed to the provider; (6) retry/reconciliation flow when payment outcome is unknown; (7) catch-up after three days of downtime; and (8) metrics distinguishing delayed, failed, and completed jobs.

A strong design must handle both a worker crashing **after creating an invoice yet before writing SUCCEEDED**, and a stale worker resuming **after its lease expired**. Those are the two acid tests of whether a system truly prevents duplicate business effects.

## Conclusion

Managing scheduled jobs in microservices goes beyond firing cron on time. Systems must coordinate across instances, identify units by business keys, persist durable state, recover from crashes, and guard business effects against retries and expired leases. Spring `@Scheduled`, ShedLock, Kubernetes CronJobs, Quartz, and message queues address different slices of the problem; **idempotency at the point of effect** is what makes repeatable execution safe in distributed environments.
