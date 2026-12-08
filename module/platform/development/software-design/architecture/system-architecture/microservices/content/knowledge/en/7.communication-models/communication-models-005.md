# Direct Interactive User Flows and Background Jobs

> **Topic:** Software Design Architecture System Architecture Microservices  
> **Knowledge branch:** Communication Models  
> **Focus:** Separating user experiences that need immediate responses from work that can run later, while preserving business correctness, progress tracking, failure handling, and reliable operations in distributed architecture.

## 1. The Problem: Every Operation Has Two Kinds of Time

A user clicks a button to achieve a goal: submit a form, buy an item, generate a report, upload a video, or import data. They need to know **whether the system has accepted the request**, **whether the result has finished**, and **what to do next**. These three questions do not always need to be answered inside a single HTTP request.

Some behaviors require immediate results so the user can proceed: logging in, viewing prices, checking balances, validating input, reading product lists. Others take a long time, depend on external systems, or can run later: video transcoding, generating large reports, sending thousands of emails, data imports, rebuilding search indexes, image processing, syncing partner data.

Holding the user’s connection open throughout long-running work causes timeouts, ties up connections/threads, complicates retries, and makes the application feel “frozen”. Pushing everything to the background without a state model makes users mistake “request submitted” for “succeeded”.

The goal of design is choosing the right **boundary between direct interaction and background processing**, then clearly defining contracts, states, notifications, errors, and business ownership.

### Learning objectives

After this lesson, learners will be able to:

- Distinguish synchronous request–response flows, asynchronous jobs, event-driven reactions, and long-running workflows.
- Identify actions needing immediate feedback, actions suited for background execution, and conditions where splitting is inappropriate.
- Design APIs for job creation, status lookup, progress tracking, result retrieval, retries, and cancellation.
- Use queues/workers to bound load, tolerate failures, prevent lost requests, handle duplicates, and observe the system.
- Recognize consistency, transaction, ordering, security, and user-experience issues in distributed processing.
- Choose polling, push notifications, webhooks, orchestration, or choreography suited to each context.

## 2. Separating the Two Flows by Responsibility and Expectation

### 2.1. Interactive flow

This is the journey where the user is **waiting for a response** to make a decision or perform the next action. It typically starts from a web/mobile/API client, goes through a gateway/BFF/application service, and returns an HTTP response or equivalent message.

Examples:

- Logging in and receiving authentication results.
- Viewing the shopping cart with current prices.
- Validating a promo code to display immediately.
- Clicking “Save draft” and needing confirmation that data was saved.
- Checking access permissions before opening a document.

The defining trait is not “running fast” under some absolute threshold, but that **the user needs the result within the same interaction loop**. The flow can be synchronous via HTTP/gRPC, provided it has reasonable time bounds and clear failure feedback.

### 2.2. Background job

A background job is an operation that does not need to keep the user’s direct wait loop open until completion. It may be triggered by a user, a business event, a schedule, a system task, or a workflow step.

Examples:

- Transcoding video into multiple resolutions.
- Generating Excel/PDF reports from large datasets.
- Importing a CSV file with hundreds of thousands of rows.
- Sending notifications after a transaction has been recorded.
- End-of-day payment reconciliation.
- Generating thumbnails after a user uploads images.

A background job usually needs an **identifier**, **status**, **execution mechanism**, **failure handling**, and **traceability**. “Running on another thread inside the web server” is rarely a reliable background job design: if the process restarts, the work can vanish.

### 2.3. Hybrid flow

Many processes need part of the work done immediately and the rest later:

1. Receive and validate input.
2. Authenticate the user, permissions, and quota.
3. Durably persist the request.
4. Immediately return an acceptance response with a tracking ID.
5. Let workers finish the work and update state.
6. Allow the user to check results or receive a notification.

For example, a user requests a report export. The API confirms the request is valid and the job was created; a few minutes later the file is ready for download. “Request accepted” is **different** from “Report generated successfully”.

## 3. Criteria for Choosing Synchronous vs. Asynchronous

Do not choose async merely because a task sounds complex. Evaluate whether the user must wait, latency levels, correctness, and the impact of deferred execution.

| Criterion | Favors synchronous response | Favors background job |
| --- | --- | --- |
| User expectation | Needs immediate decision before next action | Can leave the screen and check results later |
| Execution time | Predictable, fits within latency budget | Long or highly variable by data/load |
| External dependencies | Few, with clear SLAs and timeouts | Many external APIs, prone to delays, needing retries |
| Processing volume | Small, bounded resources | Batch, CPU/GPU intensive, bulk import/export |
| Necessity | Result immediately determines validity | Can be deferred after a recording step |
| Failure model | Errors can be returned in the same request | Needs persisted state, recovery, and notification |
| High load | Served via synchronous capacity | Can buffer with queues and bounded workers |
| Cancellability | Usually short requests | May request cancellation or stop at checkpoints |

A very fast task that does not affect immediate feedback, such as updating analytics, can run in the background. A fairly slow task that is a legal or business precondition to accept a transaction may require waiting for confirmation or showing a pending state rather than promising success.

### 3.1. Decision questions

- Which facts must the user see **before proceeding**?
- How does a delay of 1–5 seconds, 30 seconds, or several minutes affect user experience?
- Does the system commit firmly that the job is persisted and will be attempted?
- If the job fails after the API responded, who finds out and who handles it?
- Can the user resubmit the same request? How do you avoid creating duplicate jobs or invoices?
- If a background step takes hours, will the input data still be valid?
- Should cancellation or modification be allowed while running?
- Are execution ordering, rate limits, or deadlines required?

Write an explicit decision for each use case: **when input is accepted, what the immediate reply promises, when final outcome is confirmed, and who owns failure handling**.

## 4. Common Communication Patterns

### 4.1. Synchronous request–response

~~~text
User             Web/API          Domain service
  |                 |                    |
  |-- request ----->|-- process -------->|
  |                 |<--- result --------|
  |<-- response ----|                    |
~~~

Used for short operations needing immediate data. Set timeouts aligned with the end-to-end latency budget; the system can return an error or temporary state when dependencies are too slow.

**Common mistake:** assuming “setting a 30-second timeout” solves a 5-minute task. A timeout only bounds wait time; it does not tell you whether downstream work executed.

### 4.2. Accept request → create job → background processing

~~~text
User             API             DB/Outbox         Queue            Worker
  |               |                 |                |                |
  |-- create ---->|                 |                |                |
  |               |-- save job ---->|                |                |
  |<-- 202 + id --|                 |                |                |
  |               |                 |-- publish job->|                |
  |               |                 |                |-- deliver ---->|
  |               |                 |                |                |-- run
  |               |                 |<------- update status ----------|
  |-- GET status ------------------>|                |                |
  |<-- RUNNING / SUCCEEDED ---------|                |                |
~~~

Work is durably recorded before replying “accepted”. The queue decouples request ingestion pace from processing pace. Users do not hold connections open for the duration of execution.

### 4.3. Event-driven post-processing

~~~text
Order service --(OrderPlaced)--> Event broker
                                  |          |
                                  v          v
                          Email consumer   Analytics consumer
~~~

An event is a **fact that occurred**. Independent consumers can send notifications, update indexes, or record analytics. This flow works well when the publisher does not need to wait on each subscriber before announcing business outcomes.

However, do not turn mandatory steps for deciding order validity into unmonitored “fire-and-forget”. Separate core decision logic from deferrable side effects.

### 4.4. Long-running multi-step workflows

~~~text
[Place order]
     |
[Reserve stock] -- failure --> [Cancel/release]
     |
[Payment] -------- failure --> [Release stock]
     |
[Prepare shipment] -- error --> [Exception handling]
     |
[Completed]
~~~

This is not merely a single long-running job. It involves multiple actors, deadlines, compensating actions, and business states. A **process manager, saga, or workflow engine** may be needed. Individual steps can be executed by workers, yet the overall workflow must have a clear owner tracking progress and final outcomes.

## 5. Distinguishing Command, Job, and Event

Three concepts often appear together in asynchronous architectures with distinct meanings.

| Concept | Example | Semantics |
| --- | --- | --- |
| **Command** | GenerateMonthlyReport | Requests a party to perform an action; can be rejected |
| **Job/task** | ReportJob #581, status QUEUED | Work record to be executed and tracked |
| **Domain event** | MonthlyReportGenerated | Business fact that has occurred |
| **Integration event** | ReportReadyV1 | Contract publishing useful facts to other systems |
| **Scheduled trigger** | 01:00 daily | Time condition to create a command/job, not an outcome yet |

A GenerateMonthlyReport request can create a job; a worker executes it; upon completion, the system records a ReportGenerated event. Do not call a job an already-occurred event, because that confuses consumers between “requested” and “completed”.

A queue can carry commands, event notifications, or job triggers. **Message structure and business semantics** determine handling—not whether you use RabbitMQ, Kafka, SQS, or a database queue.

## 6. Designing an API to Create Background Jobs

Consider a “Revenue Report Export” feature. The user picks a date range and clicks “Generate Report”. Execution can take from seconds to several minutes.

### 6.1. Acceptance response

~~~http
POST /v1/report-jobs
Authorization: Bearer <token>
Idempotency-Key: 12f6a1a3-req-001
Content-Type: application/json

{
  "reportType": "revenue",
  "from": "2026-10-01",
  "to": "2026-10-31",
  "format": "csv"
}
~~~

If the request is valid and the job is durably persisted, the API can return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-8b72
Content-Type: application/json

{
  "jobId": "job-8b72",
  "status": "QUEUED",
  "statusUrl": "/v1/report-jobs/job-8b72",
  "submittedAt": "2026-11-11T08:30:00Z"
}
~~~

HTTP 202 means **the request was accepted for processing**, not that processing finished. Before returning 202, confirm sufficient information was saved to recover or dispatch the work later; if you only call an unreliable enqueue function, clarify the semantics of that operation.

If the request is invalid, return an appropriate synchronous error (e.g., 400/422 per contract). If unauthorized, return 403; if over quota, return 429 or an appropriate business error. Never create a job for input guaranteed to fail just to let a worker report the error later.

### 6.2. Querying status

~~~http
GET /v1/report-jobs/job-8b72

HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job-8b72",
  "status": "RUNNING",
  "phase": "aggregating",
  "progress": {
    "processed": 7200,
    "estimatedTotal": 12000
  },
  "createdAt": "2026-11-11T08:30:00Z",
  "startedAt": "2026-11-11T08:30:05Z",
  "updatedAt": "2026-11-11T08:30:22Z"
}
~~~

When completed:

~~~json
{
  "jobId": "job-8b72",
  "status": "SUCCEEDED",
  "result": {
    "downloadUrl": "/v1/report-jobs/job-8b72/download",
    "expiresAt": "2026-11-18T08:30:00Z"
  },
  "finishedAt": "2026-11-11T08:31:47Z"
}
~~~

Result files can reside in object storage and be downloaded via an authorized endpoint or a short-lived signed URL. Avoid exposing guessable public URLs without authentication.

### 6.3. Error reporting

~~~json
{
  "jobId": "job-8b72",
  "status": "FAILED",
  "error": {
    "code": "DATA_SOURCE_UNAVAILABLE",
    "message": "Unable to retrieve report data.",
    "retryable": true
  },
  "finishedAt": "2026-11-11T08:33:10Z"
}
~~~

User-facing messages should be meaningful while avoiding leaking infrastructure details or secrets. Internal logs retain trace IDs, root causes, and stack traces; never expose sensitive details on public APIs.

### 6.4. Request immutability and idempotency

Accepted request parameters should generally be persisted with the job. If the user edits UI filters after creating a job, the current job still runs on the accepted input snapshot; new changes create a new job.

Clients may resend POSTs due to network drops. A valid **Idempotency-Key** scoped to principal, endpoint, and published lifetime can return the same job for identical request payloads, preventing duplicate reports or side effects. If the same key arrives with a different payload, return a clear conflict error instead of silently reusing it.

API idempotency and worker idempotency are **two distinct layers**: the API prevents creating duplicate jobs from client retries; the worker prevents repeating side effects across message redeliveries.

## 7. Job State Model

Status is not just for UI display; it is a coordination and observability contract.

~~~text
CREATED
   |
   v
QUEUED --------> CANCELLED
   |
   v
RUNNING -------> SUCCEEDED
   |  \
   |   +-------> FAILED (terminal)
   |
   +-----------> RETRY_WAIT ---> QUEUED
   |
   +-----------> CANCEL_REQUESTED ---> CANCELLED
~~~

Another model might merge CREATED and QUEUED, or split FAILED_RETRYABLE from FAILED_PERMANENT. State transition rules must be explicit and block illegal transitions.

| Status | Meaning to system | User-facing message |
| --- | --- | --- |
| CREATED/QUEUED | Persisted and waiting for a worker | Request received |
| RUNNING | Executing an attempt | Processing |
| RETRY_WAIT | Transient error, waiting to retry | Temporary disruption; system retrying |
| SUCCEEDED | Terminal result confirmed | Completed; ready to view/download |
| FAILED | Automatic retries exhausted or unrecoverable error | Not completed; action guidance |
| CANCEL_REQUESTED | Cancellation received; task not stopped yet | Cancelling |
| CANCELLED | Stopped per contract and aftermath handled | Cancelled |
| EXPIRED | Result or access window expired | Create a new request or contact support |

**Job** and **attempt** are not identical: a job holds stable identity and goal, while an attempt is a single worker execution. After transient errors, a job can run multiple attempts without turning into multiple business requests.

Store at minimum:

- Job ID, owner/tenant, job type, and input reference.
- Status, created/started/finished/updated timestamps.
- Attempt count, next retry time, and normalized error.
- Correlation ID, trace ID, and appropriate audit info.
- Result reference and retention/expiration policy.
- Job schema/handler version when old jobs must still run after deployments.

For progress, use processed unit counts (CSV rows, files, steps) when measurable. If total volume is unknown, display the **current phase** instead of fabricated percentages.

## 8. End-to-End Scenario: Importing a 500,000-Row CSV

Suppose an administrator uploads a CSV file containing 500,000 products. Every row must be validated and written to the catalog. This is a classic hybrid flow example.

### 8.1. User flow

1. User selects a file and clicks “Import Products”.
2. Client uploads directly to object storage via a controlled mechanism or submits via a multipart API.
3. API validates permissions, file size, file type, and quota; creates an import record with the input reference.
4. API returns the import job ID and QUEUED status.
5. UI navigates to “Import History” to watch progress without holding the POST open.
6. Worker reads the file in batches, validates each row, applies duplicate policy, and writes data.
7. Result summarizes succeeded/failed row counts, a per-row error file, and finish time.
8. User downloads the error report, fixes rows, and re-imports if needed.

### 8.2. Architecture flow

~~~text
[Admin UI]
    |
    | 1. Upload / create import
    v
[Import API] ---------> [Object Storage: input.csv]
    |
    | 2. DB transaction
    v
[Import DB: ImportJob] + [Outbox: ImportRequested]
    |
    | 3. Outbox relay
    v
[Queue: import-jobs]
    |
    v
[Import Worker Pool]
    |-- stream/chunk file reading
    |-- validate schema + business rules
    |-- batch writes / checkpoints
    |-- record per-row errors
    v
[Import DB: progress + result]
    |
    +---- [Object Storage: error-report.csv]
    |
    v
[Status API / notifications]
    |
    v
[Admin UI]
~~~

Not every small application needs all of these pieces. If import frequency is low, a database-backed job queue may suffice. Regardless of technology, the system must know how **not to lose accepted work** and **not to import duplicates unintentionally**.

### 8.3. Business decisions to confirm

- If 10% of rows have errors, import the remaining 90% or roll back the entire file?
- If the same product appears twice in one file, which row wins?
- If a file is re-imported, does it overwrite manually edited data?
- How long is an uploaded file retained, and who may download it?
- If a worker dies after writing 200,000 rows, where does it resume?
- Can the user cancel mid-run? Does cancelling delete already-imported rows or just stop the remainder?
- Can two jobs from the same tenant run concurrently if they update the same catalog?
- Will importing disrupt live product search queries serving shoppers?

These decisions drive checkpoint, transaction, and state design; they cannot be solved automatically just by adding a queue.

### 8.4. Chunked writes and checkpoints

Instead of loading all 500,000 rows into memory, the worker streams chunks, validates, writes batches, and updates checkpoints after committed steps. If an attempt fails, the worker resumes from a safe checkpoint or reprocesses chunks idempotently.

Example:

~~~text
ImportJob:
  id = import-529
  status = RUNNING
  committedRows = 200000
  errors = 417
  checkpoint = chunk-40

Attempt:
  id = attempt-3
  leasedBy = worker-7
  leaseUntil = ...
~~~

**Checkpoints must reflect committed data**, not merely “read up to row N”. Updating a checkpoint before data commits can skip rows during recovery. If data commits before the checkpoint updates and the worker crashes in between, safe idempotent rewriting is required.

## 9. Queues Are Load Buffers, Not Magic

### 9.1. Components and responsibilities

- **Producer:** creates a command/job message after the request is accepted.
- **Broker/queue:** retains and delivers messages to workers per delivery semantics.
- **Worker/consumer:** pulls work, executes, and records outcomes.
- **Job store:** holds the job’s business state and audit information.
- **Scheduler/retry manager:** makes jobs runnable again when retry time arrives.
- **Status API:** exposes authorized state for UI/clients to track.

A broker may offer built-in features, yet you should not expect the broker to store all user-facing job state for days. Job state needs a durable model aligned with product needs.

### 9.2. Load buffering and concurrency limits

If 1,000 users simultaneously request report exports, the system does not need to run 1,000 CPU-heavy jobs at once. The queue absorbs submissions; the worker pool runs only as many jobs as the database and infrastructure can sustain.

Controls needed:

- Worker concurrency by job type and actual resources.
- Queue backlog depth and oldest message age.
- Running or queued jobs per tenant/user.
- Priority/fairness so small jobs do not starve indefinitely behind huge jobs.
- Import/export throttling to protect live transactional paths.
- Backpressure: under overload, delay, reject with clear guidance, or throttle producers.

A deep queue does not magically make an under-provisioned system healthy; it turns “slow requests” into “users waiting a long time for jobs”. Measure wait time and output throughput.

### 9.3. Rough capacity math

Let:

- λ: average incoming job rate per second.
- S: average processing time of one job (seconds) on one worker.
- c: effective number of parallel workers.
- μ ≈ c/S: theoretical pool completion capacity (jobs/second).

Hypothetical example: each job averages 30 seconds with 10 workers, giving capacity around 10/30 = 0.333 jobs/second, or roughly 20 jobs/minute. If jobs arrive continuously at 1 job/second, backlog will grow; queues cannot solve this without reducing processing time, adding capacity, or changing admission policies.

This formula is a simplified estimate ignoring I/O, runtime distributions, retries, and overhead. Real capacity planning requires load testing, job size distributions, p95 queue wait, and seasonal demand analysis.

For a stable system, Little’s Law states **average jobs in system ≈ arrival rate × average time in system**. If a service accepts jobs whose wait time grows, in-flight job counts rise even when worker CPU looks underutilized due to locks or downstream limits.

### 9.4. Which queue for which workload?

| Scenario | Mechanism to consider | Notes |
| --- | --- | --- |
| Simple jobs, low load, single app | DB table + background worker or job scheduler | Needs locks/leases, retries, cleanup, and proper HA |
| Multi-worker task queue | Queue broker with ack, delay/retry, and DLQ | Design idempotency and visibility/lease timeouts |
| Reacting to domain events | Event broker/pub-sub or stream | Handle fan-out, schemas, replay, ordering |
| Periodic schedules | Scheduler + job store/queue | Prevent duplicate ticks across multiple replicas |
| Long multi-step workflows | Process manager/workflow engine | Manage state, timeouts, compensation, versioning |
| Heavy CPU/GPU compute | Dedicated worker pool | Isolation, capacity, job placement, quotas |

No single tool wins everywhere. Broker operational cost, team expertise, required semantics, and actual volume guide the choice.

## 10. Reliability: Preventing Accepted Jobs From Vanishing

### 10.1. The DB-write-then-publish problem

Suppose the API performs two operations:

~~~text
1. INSERT job status=QUEUED into database
2. publish ImportRequested message to queue
~~~

If step 1 succeeds and step 2 fails, the job remains QUEUED forever with no worker picking it up. Reversing the order causes the opposite issue: the broker delivers a message before the DB row exists, so workers cannot find the job.

Without a shared distributed transaction, you cannot assume these two operations succeed or roll back together.

### 10.2. Transactional outbox

A common approach:

~~~text
DB transaction:
  INSERT ImportJob(...)
  INSERT OutboxEvent(type="ImportRequested", payload=...)
COMMIT

Outbox relay:
  read unpublished outbox rows
  publish to broker
  mark dispatched / advance checkpoint
~~~

Both records commit atomically in the same database. The relay may stop and resume, potentially re-emitting messages; consumers must tolerate duplicates. Outboxes prevent lost work across the commit–publish gap, without creating end-to-end exactly-once guarantees.

Monitor outbox backlog, publish lag, schema errors, and permissions. For smaller systems, workers can also poll the job store directly using leases/locks without a separate broker.

### 10.3. At-least-once, duplicates, and idempotency

Many queues provide at-least-once delivery or can redeliver on timeouts/retries. Workers must handle this safely:

- Verify the job is still valid and not already SUCCEEDED/CANCELLED.
- Claim the job atomically or via a lease with fencing/versioning.
- Attach an attempt ID and perform conditional state updates.
- For side effects like charging funds or calling partners, use business idempotency keys or duplicate guards.
- Ack messages only after durable state is persisted; tolerate retries if crashing on the ack/commit boundary.
- Detect expired leases and return stalled work to a recoverable state.

Never rely on “my consumer only has one thread” to avoid duplicates: connection drops, restarts, and broker redeliveries still trigger new attempts.

### 10.4. Leases and fencing to prevent concurrent writes

Suppose worker A claims a job with a 30-second lease and stalls. Worker B claims it after lease expiration and starts running. Worker A unexpectedly resumes, and both try writing results.

Use a monotonically increasing **attempt token / lease version** on claim. Only the attempt holding the current token may update job state; external side effects still need idempotency keys or locking. Leases alone do not eliminate all races once side effects cross system boundaries.

### 10.5. Classified retries

| Error type | Example | Handling strategy |
| --- | --- | --- |
| Transient | Network timeout, 503, recoverable quota limit | Bounded retry with backoff/jitter |
| Invalid data | Malformed CSV schema, missing required fields | FAILED with error report; do not retry forever |
| Business conflict | Voucher expired, command no longer valid | Determine terminal status/business resolution |
| Prolonged dependency outage | Partner offline for hours | Slow backoff, circuit breaker, alert, and runbook |
| Code bug or poison message | Repeated exception on identical payload | Cap attempts, quarantine/DLQ for investigation |

Retries with backoff and jitter prevent thousands of workers from hammering a recovering downstream service simultaneously. A DLQ is not a “forget-about-it bin”: it needs an owner, alerts, inspection tools, and safe, duplicate-protected re-drive procedures.

**Exactly-once** generally cannot be assumed for system-wide side effects; practical reliability rests on at-least-once delivery combined with idempotent/transactional logic at each boundary.

## 11. Consistency and Business Boundaries

### 11.1. What must be certain at response time

Suppose a user updates their account email and the UI promises “New email saved”. If the core change has not committed, that promise is false. Persist the email synchronously first, then enqueue a background notification email.

Similarly, when placing an order, define what qualifies as “order accepted”: price checked? stock reserved? payment confirmed? Domains differ. Some systems return “Order is being processed” with a tracking ID and confirm later once conditions pass. Never display “Order placed successfully” before the underlying business truth is complete.

### 11.2. Side effects that should not block interaction

Once a critical change is durably recorded:

- Sending confirmation emails/SMS.
- Updating search indexes.
- Pushing data to analytics.
- Generating report copies.
- Running non-blocking anomaly rules not required to accept the request.

These are strong candidates for background work. However, if delivering a legal document, regulatory notice, or fraud check is mandatory for business validity, model explicit workflow states and failure accountability.

### 11.3. Eventual consistency must be visible in UX

When data updates asynchronously across components:

- Screens may show slightly stale figures for a few seconds.
- Users may see a job finished before results appear in search indexes.
- A lagging consumer might send a notification after the user changed their mind.
- Result queries should surface version or last-updated timestamps.

Clearly represent pending states, timestamps, and sensible refresh actions. Where a flow requires read-your-writes, read directly from the write source or implement an explicit consistency guarantee.

### 11.4. Sagas and compensating actions

For multi-step flows across service boundaries, no single DB transaction can roll back the whole world.

Example: reserve seat → charge payment → issue ticket. If ticket issuance fails after payment capture, refunds, manual support, or recovery waits may be needed. This is a multi-step business process, not an infinite job retry.

Compensating actions must be defined with domain experts: whether refunds apply, deadlines, ordering, and accountability. Do not make a UI “cancel” button promise that every external side effect was instantly undone.

## 12. Designing User Experience for Background Jobs

### 12.1. Distinguish three moments

1. **Request accepted:** user has a job ID and knows how to follow up.
2. **Work in progress:** shows status, progress, or reliable estimates when measurable.
3. **Final outcome:** SUCCEEDED, FAILED, CANCELLED, or other business status; user sees clear next actions.

Avoid flipping a “Generate Report” button to “Done” when the job only entered a queue.

### 12.2. Status update mechanisms

| Mechanism | Best fit | Pros | Notes |
| --- | --- | --- | --- |
| HTTP polling | Jobs lasting seconds/minutes, low update rate | Simple, works across nearly all clients | Sensible interval, backoff, stop on terminal state |
| Long polling | Reducing empty poll responses | Responds on change or timeout | Requires connection management |
| Server-Sent Events (SSE) | One-way updates pushed to browser | Easy for progress streams | Reconnect, event IDs, authorization |
| WebSocket | Real-time bidirectional interaction | Supports rich multi-type updates | More complex connection management and scaling |
| Push notification/email | Long tasks after user left the app | Brings user back when ready | Can be delayed or blocked; does not replace job status |
| Webhook | Notifying customer systems | Automates server-to-server integration | Sign requests, retries, idempotent consumers, validate targets |

Do not default to WebSockets just to show a progress bar. For a few-minute report, polling every few seconds may suffice. Even with push mechanisms, always keep a status-read endpoint as the source of truth after disconnects.

### 12.3. Clear UI patterns

~~~text
October Revenue Report
[Processing]  Aggregated 7,200 / approx. 12,000 records

You may close this page. Your report will appear in
"Report History" once complete.

[ View History ]   [ Request Cancel ]
~~~

On success:

~~~text
[Completed] Report is ready
[ Download ]  Expires: 18/11/2026
~~~

On failure:

~~~text
[Failed] Unable to access the data source.
You can retry or contact support.
[ Retry ]   [ View Details ]
~~~

Display percentages only when well-defined. When total row counts are unknown or steps vary wildly in cost, display phases such as “received → preparing → processing → finalizing” alongside the last-updated timestamp.

### 12.4. Cancelling, pausing, and rerunning

Cancel is a command that may **not take effect immediately**:

- If QUEUED, the system may transition straight to CANCELLED when no attempt is running.
- If RUNNING, mark CANCEL_REQUESTED; the worker checks at checkpoints and stops.
- If an external non-cancellable service was already invoked, some side effects may still occur; document the contract.
- If SUCCEEDED, cancellation requests may be rejected or routed to a different business flow.

User-initiated retries must also clarify whether they **retry the same job** or **create a new job**, especially if inputs changed. Keep API and UX semantics consistent.

## 13. Security and Access Control

Background jobs outlive direct request cycles, so credentials and permissions can change while a job waits.

Safeguards required:

- **Ownership:** User A must not read User B’s job status, input, or results merely by guessing a job ID.
- **Tenant isolation:** Queues, storage, job queries, and workers must enforce tenant partitioning rather than trusting a client-supplied tenant ID.
- **Runtime authorization:** Decide whether workers re-check permissions at execution time or run with delegated creation-time authority; make this explicit for sensitive actions.
- **Sensitive data:** Avoid putting tokens, PII, file contents, or secrets into messages or logs unnecessarily.
- **File artifacts:** Expiring download URLs, authorization checks, retention limits, and cleanup.
- **Input validation:** Check file sizes, formats, antivirus if needed, decompression bombs, and malicious content.
- **Quotas/rate limits:** Bound jobs, storage, concurrency, and submission rates per user/tenant.
- **Audit trail:** Who created/cancelled/retried jobs, major state changes, and result origins.

Never embed long-lived user access tokens inside job payloads for workers to use days later. Use scoped worker identities or securely issued short-lived delegation tokens according to system policy.

## 14. Observing and Operating Both Flows Separately

Interactive and background flows need separate SLOs. A fast 202 API reply does not prove good UX if the queue backs up for 30 minutes.

### 14.1. Metrics for interactive flows

- Rate of valid requests accepted.
- End-to-end p50/p95/p99 latency.
- Error rates split by business vs. infrastructure errors.
- Time to first user feedback.
- Retry rates triggered by timeouts or dropped connections.
- Duplicate request / idempotency conflict rates.

### 14.2. Metrics for background jobs

- Queue depth and **oldest job age**.
- Queue wait time: from accepted until a worker starts.
- Processing duration and total completion time.
- Rates of SUCCEEDED, FAILED, CANCELLED, EXPIRED.
- Average retries/attempts and DLQ transfer rate.
- Job throughput per second/minute by type, and worker utilization.
- Stuck RUNNING jobs, lease expirations, and outbox backlog.
- Data accuracy / reconciliation mismatch rates, not just process crashes.
- Rate of jobs breaching user-promised deadlines.

A system with jobs stuck in “RUNNING” forever without HTTP errors is still a broken system.

### 14.3. Correlation and tracing

Propagate the correlation ID from the job-creation request into job records and messages. The interactive trace ends before the worker runs, yet span links or shared correlation IDs connect the business trail. Do not assume a single hours-long synchronous trace is the only way.

During investigation, trace the path:

~~~text
requestId -> jobId -> enqueue/outbox eventId
          -> attemptId -> workerId
          -> downstream calls -> resultId
~~~

Logs should capture IDs and statuses without dumping full payloads containing personal data. Build operations dashboards searchable by job ID to support troubleshooting.

### 14.4. SLOs must reflect user value

Illustrative examples, not default targets:

- 99% of valid report requests receive an accepted reply within 1 second.
- 95% of small reports complete within 2 minutes of acceptance.
- Jobs sitting in the queue over 10 minutes trigger an alert.
- Every job reaches a terminal state or enters an exception workflow with an assigned owner.

Segment SLOs by job size or customer tier; a 10 GB report should not share the exact same target as a 100-row report.

## 15. Design Rules for Multi-Service Call Chains

An interactive flow may traverse an API gateway, BFF, ordering, pricing, and payment. If every service waits tens of seconds before timing out, the whole request hangs or triggers cascading retries.

### 15.1. End-to-end time budgets

Set a latency budget matching the user interaction. Each downstream call receives a timeout smaller than the remaining budget via deadline propagation or equivalent mechanisms. Avoid stacking retries across multiple layers, which multiplies traffic and stretches requests.

Hypothetical example:

~~~text
Max client wait tolerance:  2,000 ms
Gateway/BFF and network:      250 ms
Business processing:          700 ms
Downstream A:                 450 ms
Downstream B:                 400 ms
Safety margin:                200 ms
~~~

This is a design-discussion budget, not a rigid formula. When a dependency exceeds budget, return an agreed error/pending status or fall back to a background branch if business rules allow.

### 15.2. BFF and API aggregation

When the UI needs data from multiple contexts, a BFF can aggregate read-only calls in parallel, use caches, or read projections. However, a BFF should not quietly orchestrate a long multi-step write flow needing a saga.

For writes, clarify which component decides the outcome and coordinates multi-service calls. If the BFF times out mid-flight, the client must know how to check an operation ID rather than blindly resending a side-effecting transaction.

### 15.3. Do not turn async into a hidden call stack

A message from A commands B; B waits for C; C waits for D; ultimately A still waits on everything to confirm business completion. The system then retains synchronous semantic dependencies despite asynchronous transport. Clarify who holds state, deadlines, and final decisions instead of merely swapping HTTP for an event bus.

## 16. Microservices Design: Work Ownership

In microservices, background work needs an **owner**. Do not build one catch-all “background-service” executing tasks for every domain and accumulating unbounded logic and data access.

Examples:

| Work item | Context owning business semantics | Shared supporting infrastructure |
| --- | --- | --- |
| Invoice generation | Billing | Queue broker, scheduler, telemetry |
| Payment reconciliation | Payments | Queue and workflow infrastructure |
| Revenue report export | Reporting/Analytics | Object storage, worker platform |
| Product image processing | Media/Catalog per domain model | Storage, compute pool |
| Event-triggered emails | Notifications | Email provider connector |
| Shipping status sync | Shipping/Fulfillment | Event bus, retry framework |

Shared platform capabilities like queues, schedulers, notification gateways, and observability can be operated by a platform team. Yet **rules for “when is it complete?”, “what does failure mean?”, “who can cancel?”, and “how to compensate?”** belong to each respective business domain.

### Monolith, modular monolith, or microservices?

Reliable async flows do not require microservices:

- **Monolith:** controller creates jobs and workers run in the same codebase backed by a job table/broker, still decoupling processing lifecycles.
- **Modular monolith:** the Reporting module owns job APIs, logic, and state machines; workers can run as a separate process from the same codebase if resource isolation is needed.
- **Microservices:** the Reporting service owns jobs and data with independently deployed workers; requires integration contracts and distributed operations.

Choose service boundaries based on responsibilities, load, deployment autonomy, security, and cost. “Moving work to the background” does not mean “extracting a new microservice”.

## 17. Java/Spring Pseudocode: Safe Job Creation

The following example highlights application flow. Type and method names are illustrative, not a complete production implementation.

### 17.1. API handler and transaction

~~~java
@RestController
@RequestMapping("/v1/report-jobs")
final class ReportJobController {
    private final ReportJobApplication app;

    @PostMapping
    ResponseEntity<JobAccepted> create(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody ReportRequest input,
            Principal principal) {

        JobAccepted accepted = app.accept(
            principal.getName(), key, input);

        URI location = URI.create(
            "/v1/report-jobs/" + accepted.jobId());

        return ResponseEntity.accepted()
            .location(location)
            .body(accepted);
    }
}
~~~

~~~java
@Service
final class ReportJobApplication {
    private final JobRepository jobs;
    private final OutboxRepository outbox;
    private final JobIdempotencyRepository idempotency;

    @Transactional
    JobAccepted accept(String ownerId, String key, ReportRequest input) {
        validateRequestAndPermission(ownerId, input);

        // Requires unique constraint on (ownerId, operation, key).
        // On key collision: compare input fingerprint, return same
        // job or report conflict; create no extra side effects.
        Job existing = idempotency.findExisting(ownerId, key, input);
        if (existing != null) return JobAccepted.from(existing);

        Job job = Job.queued(ownerId, input);
        jobs.save(job);
        idempotency.save(ownerId, key, fingerprint(input), job.id());

        outbox.save(OutboxMessage.forJob("ReportRequested", job.id()));
        return JobAccepted.from(job);
    }
}
~~~

Concurrent requests sharing a key must be handled via DB constraints/transactions and conflict-recovery reads; a naive “find-then-insert” does not prevent races. Real projects require complete validation, security, DB isolation, and error mapping.

### 17.2. Worker and state handling

~~~java
final class ReportJobWorker {
    void onMessage(JobRequested msg) {
        Lease lease = jobs.tryClaim(msg.jobId());
        if (lease == null) return;  // already running, finished, or held by another worker

        try {
            ReportFile file = generator.generate(
                lease.input(), lease::checkpoint);

            jobs.completeIfLeaseCurrent(
                lease.jobId(), lease.version(), file.reference());

        } catch (TransientReportException e) {
            jobs.scheduleRetryIfLeaseCurrent(
                lease.jobId(), lease.version(), classifyRetry(e));

        } catch (InvalidReportException e) {
            jobs.failIfLeaseCurrent(
                lease.jobId(), lease.version(), "INVALID_REPORT");
        }
    }
}
~~~

Crucial point: upon receiving a message, the worker **checks current job state and lease** rather than assuming once-only delivery. If the generator has external side effects, add matching idempotency. Persisting output files and updating terminal job state also needs orphan-file cleanup or reconciliation if one succeeds before the other.

### 17.3. Status endpoint

~~~java
@GetMapping("/{jobId}")
JobStatusView status(@PathVariable String jobId, Principal user) {
    Job job = repository.findOwnedBy(jobId, user.getName())
        .orElseThrow(NotFoundException::new);
    return JobStatusView.from(job);
}
~~~

Query scoped by owner or tenant to protect other users’ jobs. Never authorize using a client-supplied ownerId; random job IDs do not replace authorization either.

## 18. Migrating a Feature From Synchronous to Background

Suppose a report export endpoint currently runs for 90 seconds before returning a file and frequently suffers gateway timeouts. A migration plan can proceed in steps:

1. **Measure the baseline:** runtime distribution, data sizes, timeout rates, user retry rates, peak requests, memory/CPU.
2. **Define the new contract:** POST job creation, GET status, GET download; state machine, error codes, artifact retention.
3. **Identify sources of truth:** which module owns input data, snapshots/versions, and results; how tenant permissions work.
4. **Durably persist jobs:** job table plus outbox or DB queue; protect against duplicate job creation via idempotency keys.
5. **Extract workers:** move heavy processing off the request path; add retries, checkpoints, concurrency limits, and backpressure.
6. **Build the UI:** status screen, refresh/polling, clear errors, job history, and later download.
7. **Verify output correctness:** compare old vs. new reports across representative datasets; validate business numbers, not just whether the file opens.
8. **Test failures:** worker restarts, duplicate messages, DB timeouts, failed result uploads, queue outages, mid-run cancellations.
9. **Roll out gradually:** migrate a subset of users or report types first; watch completion times and backlogs.
10. **Complete cutover:** update client contracts, monitor legacy consumers, and retire the synchronous endpoint only after an agreed deprecation window.

To preserve compatibility, you can keep the legacy synchronous endpoint for small jobs during transition or return clear guidance/redirects in a new API version. Never abruptly change an existing endpoint from returning a file to returning a job ID without managing client contracts.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Returning “success” as soon as a message is sent | Users misunderstand business outcomes | Distinguish accepted, running, succeeded |
| Spawning an in-process background thread and forgetting it | Restarts lose jobs; no retries or status | Use durable job stores/queues and supervised workers |
| Using a queue without persisting job state | No visibility into who is waiting, errors, or result location | Model job ID, status, attempts, and artifacts |
| Writing DB and publishing separately with no recovery | Jobs exist that never run, or messages lack data | Outbox/DB queue and reconciliation |
| Assuming every message is delivered only once | Duplicate side effects, lost money or corrupted data | Idempotency, atomic claims, leases/fencing |
| Retrying every error indefinitely | Poison jobs clog queues, overload downstream | Classify errors, cap attempts, DLQs, and owners |
| Showing fabricated 0–100% estimates | Erodes trust when jobs stall at 99% | Report processed units or actual phases |
| Conflating jobs and attempts | Users see multiple tasks for one request | Stable job ID; separate attempts for operations |
| No load-limiting mechanism | Unbounded queues, DB/worker overload | Quotas, concurrency limits, admission control, backpressure |
| Monitoring only 202 API latency | Misses background wait times and silent failures | Track SLOs for queue wait, completion time, and failure rate |
| Allowing guessable job IDs to view results | Cross-user/tenant data leaks | Enforce authorization on status, download, and cancel |
| Dumping all domain jobs into one catch-all service | Muddy ownership, cross-domain data coupling | Each domain owns semantics; share infrastructure |
| Turning a mandatory confirmation step into fire-and-forget | Broken business state, hard to compensate | Model invariants, pending states, and workflows |
| Ignoring deadlines, cancellation, and retention | Orphaned jobs, rising storage costs | Define clear lifecycle, cleanup, policies, and runbooks |

## 20. Practice Exercise

**Scenario:** A course management application lets instructors: (a) view student rosters, (b) create quizzes, (c) import 100,000 grades from CSV, (d) email results to each student, and (e) export a summary PDF report.

**Tasks:**

1. Classify each action as interactive, background, or hybrid and explain why.
2. Design the job creation API for grade import, including request, 202 response, and status endpoint.
3. Draw a minimal state machine for an import job: QUEUED, RUNNING, RETRY_WAIT, SUCCEEDED, FAILED, CANCELLED.
4. Propose authorization checks so an instructor in class A cannot read class B’s reports.
5. Suppose a worker dies after importing 60,000 rows: describe checkpoints and duplicate protection.
6. With 20 workers averaging 40 seconds per import job, estimate simple peak capacity in jobs/minute; explain why I/O and job size distributions must still be measured.
7. Design user feedback when an import finishes with 350 invalid rows.
8. If emails must go out as soon as new grades exist, define event emission conditions and safe send timing.
9. Define a metric suite covering job-creation API latency, queue wait, job duration, backlog, and failure rate.
10. Propose at least three failure scenarios to test prior to rollout.

### Solution hints

- Viewing rosters and creating small quizzes are usually interactive; saving a quiz needs immediate write confirmation.
- Bulk grade imports and PDF exports work well as background jobs with status tracking and downloadable results.
- Emailing is a side effect handled after grades are durably committed; if grades require review before release, the workflow needs an “approved” state.
- An import can partially succeed, e.g., SUCCEEDED_WITH_ERRORS, **if** business policy allows it. Publish that contract clearly; if the rule is all-or-nothing, choose a different data staging strategy.
- Theoretical capacity of 20 workers at 40 seconds/job is 0.5 jobs/second, roughly 30 jobs/minute. Real throughput is usually lower due to I/O, locks, retries, and varying file sizes.

## 21. Checklist for Designing Real Features

**Before choosing a communication model**

- [ ] Identified what the user must know immediately vs. what can finish later.
- [ ] Defined accepted, pending, succeeded, and failed meanings in business terms.
- [ ] Defined user-experience SLOs and interaction time bounds.
- [ ] Compared direct processing, background jobs, event reactions, and long-running workflows.

**Before going to production**

- [ ] Defined job ID, state machine, owner/tenant, and result retention policy.
- [ ] Accepted requests are durably persisted, with handling for publish failures.
- [ ] Producers and consumers implement appropriate retry/idempotency strategies.
- [ ] Workers enforce claims/leases, timeouts, and concurrency limits.
- [ ] Stop, cancellation, retry, and recovery mechanisms match business rules.
- [ ] UI/API surfaces progress, errors, and final outcomes.
- [ ] Access control protects inputs, outputs, and sensitive data.
- [ ] Monitoring tracks queue age, completion time, stuck jobs, DLQs, and data correctness.
- [ ] Tested crashes, duplicate deliveries, outages, and migration compatibility.
- [ ] Assigned on-call ownership and runbooks for stuck jobs.

## 22. Summary

Good design is not merely reducing spinner time on screen. The system must accurately answer **what happened**, **what is still pending**, and **who is accountable if work fails to complete**. Interactive flows focus on immediate decisions and latency; background jobs focus on durable execution, throughput capacity, idempotency, retries, state, and observability.

Across monoliths, modular monoliths, or microservices, the same principles apply: accept requests reliably, give users an identifier and status, offload heavy work via workers/queues when warranted, and declare completion only once business outcomes are genuinely confirmed.

When the boundary between direct interaction and background work is modeled cleanly, applications both feel faster and operate more reliably—while avoiding costly confusion between **accepted**, **processing**, and **succeeded**.