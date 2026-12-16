# Evaluating Observability, Diagnostics, and Operational Costs After Decoupling

## Lesson Objectives

Splitting components enables each part to change and deploy more independently, yet new boundaries also increase the number of points that must be observed. A call that previously passed through a few methods in the same process can become an HTTP call, message, or event across multiple modules. When an error occurs, the team needs to know which components the request traversed, which component is responsible, what data was passed, and where it slowed down or failed.

Loose Coupling therefore carries an operational cost that must be evaluated. As the number of adapters, services, queues, or processes grows, the system typically needs structured logging, metrics, distributed tracing, correlation IDs, health checks, alerting, runbooks, and clearer deployment/rollback procedures. Without commensurate investment, decoupling can make bugs harder to reproduce and diagnose, even though source-code dependencies were reduced.

This lesson focuses on evaluating observability, diagnostics, and operational costs after decoupling components in software design. After this lesson, you will be able to:

- Identify operational costs arising when a collaboration flow crosses multiple boundaries.
- Choose logging, metrics, tracing, and correlation suited to the types of questions that need answering.
- Propagate context across HTTP, messages, and asynchronous workflows without leaking implementation into the domain.
- Design errors, timeouts, retries, idempotency, and dead-letter handling to be diagnosable.
- Evaluate health checks, SLIs/SLOs, dashboards, alerts, and runbooks.
- Compare the benefits of independent change against infrastructure, observability, and on-call costs.
- Decide when to keep a modular monolith, when to split into processes/services, and when to consolidate back.

## 1. What Does Decoupling Change in Operations?

When components still live inside a single process, a use case can call collaborators directly. Stack traces usually show the call path, debuggers can inspect state within the same process, and errors usually appear in the same log context.

After splitting into independent adapters, workers, services, or processes, a request's path can cross many boundaries:

```mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> O[Order Service]
    O --> Q[Message Broker]
    Q --> P[Payment Worker]
    P --> V[Payment Provider]
    Q --> N[Notification Worker]
    N --> E[Email Provider]
```

Each boundary can introduce network latency, timeouts, queue delays, serialization, authentication, retries, and distinct failures. A request can partially complete: the order is saved yet payment is not confirmed; payment succeeds yet notification is not sent; a message is processed yet the acknowledgement is lost.

### 1.1. Costs That Commonly Increase

| Cost | Why does it increase after decoupling? | Operational question to answer |
|---|---|---|
| Observability | A flow traverses multiple processes and infrastructure | Where is the request right now and which components has it passed through? |
| Diagnostics | Stack traces no longer cover the entire flow | Where did the first error occur, and are later errors consequences or causes? |
| Context propagation | Logs and traces must be stitched across HTTP/messages | Do these records belong to the same request? |
| Infrastructure | Adds brokers, network endpoints, secrets, and deployment units | Which component is running out of resources or unavailable? |
| Reliability | Introduces timeouts, retries, duplicate delivery, and partial failures | Can the action be safely repeated? |
| Release | Multiple components have independent versions and deployment schedules | Can one side be rolled back without breaking the contract? |
| Ownership | Multiple teams may own different segments of the flow | Who receives the alert and is responsible for recovery? |
| Security | Data and identity cross multiple boundaries | Do logs/traces inadvertently contain secrets or sensitive data? |

Costs are not merely monitoring tool invoices. They also include instrumentation design time, storage capacity, on-call skills, incident investigation time, and effort spent maintaining contracts between components.

### 1.2. Not Every Split Carries the Same Cost

Splitting interfaces or packages within a modular monolith typically adds no network hops. Splitting modules into separate processes adds network, deployment, observability, and failure boundaries. Splitting a use case across multiple event consumers further adds eventual consistency, retries, duplicate handling, and broker operations.

Therefore, when talking about "decoupling", specify at which level the split occurs:

- **Code boundary:** packages, classes, interfaces, or modules within the same process.
- **Deployment boundary:** modules that can be built/released/deployed separately, potentially on shared runtime infrastructure.
- **Process boundary:** components running in different processes or containers.
- **Network boundary:** collaboration over HTTP/RPC or network protocols.
- **Asynchronous boundary:** collaboration via queues, event streams, or job schedulers.

Observability and operational costs rise sharpest when process, network, or asynchronous boundaries appear. Do not equate using interfaces with having to deploy microservices.

## 2. Start from Operational Questions, Not Tools

Observability is valuable when it helps answer concrete questions about internal system state from external outputs. Before adding logs, metrics, or traces, identify what the on-call team needs to know.

### 2.1. Key Question Categories

- **Availability:** Is the component serving requests?
- **Latency:** How long are users waiting? On which hop is time spent?
- **Traffic:** How many requests, messages, or jobs are flowing through?
- **Errors:** At what rate do errors occur, of what types, and which flows are affected?
- **Saturation:** Are thread pools, connection pools, queues, or CPU nearing capacity?
- **Correctness:** Was any request processed twice, missing state, or failing to reach a final outcome?
- **Ownership:** Who should be alerted and has authority to restore that component?
- **Change safety:** Did a new version increase errors or latency compared to the previous version?

### 2.2. Choosing Signals by Question

| Signal | Answers best | Should not replace |
|---|---|---|
| Logs | Specific events, errors, context, and processing details | Aggregated metrics or end-to-end timelines |
| Metrics | Trends, rates, percentiles, saturation, and alerts | Details of a single request |
| Traces | Path and timing of one request across multiple hops | Storing all business events or audit records |
| Profiles | CPU, memory allocation, or hotspots inside a process | Tracking dependencies across processes |
| Health checks | Liveness and readiness per defined criteria | Proof that all business workflows are correct |
| Audit events | Who performed which business action and when | Arbitrary debug logs or high-cardinality metrics |

A system may need multiple complementary signals. For example, metrics indicate payment failure rates rising; traces pinpoint the payment adapter waiting long on the provider; structured logs record sanitized error types and response codes; audit records preserve business outcomes needed for reconciliation.

## 3. Structured Logging Across Boundaries

Logs are useful when they can be filtered, grouped, and linked by stable fields. Free-text logs like `"payment failed"` are human-readable yet hard to aggregate if every service formats them differently.

### 3.1. Use Meaningful Fields

A log record for payment processing might include:

```json
{
  "timestamp": "2026-12-11T10:15:30.120Z",
  "level": "ERROR",
  "service.name": "payment-worker",
  "event.name": "payment.authorization.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "correlation_id": "order-flow-8f21",
  "order_id": "ord-1042",
  "provider": "primary",
  "error.type": "ProviderTimeout",
  "retry.attempt": 2
}
```

These fields help locate all logs related to a trace, an order, or an error type. Sample values only illustrate structure; production must use safely generated real IDs and comply with data policies.

### 3.2. Standardize Field Names and Meanings

If the order service logs `requestId`, the payment worker logs `correlation`, and notification logs `flow`, searching across services becomes harder. Define a shared logging schema or semantic convention across the organization.

Commonly useful fields:

- `service.name`, `service.version`, `deployment.environment`;
- `trace_id`, `span_id`, `correlation_id`;
- `event.name`, `operation.name`, `outcome`;
- `error.type`, `error.code`;
- `tenant.id` or approved business identifiers;
- `messaging.destination`, `messaging.operation`, `retry.attempt`.

Not every line needs every field. Keep the schema consistent and include only data useful for operational questions.

### 3.3. Log Events at Boundaries

Meaningful checkpoints usually include:

- receiving a request or message;
- authentication and authorization;
- starting/completing a use case;
- calling an external provider;
- publishing an event;
- acknowledging or rejecting a message;
- retrying or routing to a dead-letter queue;
- significant business state transitions.

There is no need to log every method call. Overly verbose logging increases storage costs, investigation noise, and data exposure risks.

### 3.4. Log Errors Once Where Sufficient Context Exists

An exception can be logged at the adapter, application service, message listener, and global handler. If every layer logs the same stack trace, one failure creates multiple duplicate records.

Decide which layer is responsible for final error logging, and have lower layers only enrich context or return structured errors. At a message processing boundary, the place deciding retry/acknowledgement usually has enough context to log the final outcome.

### 3.5. Do Not Log Secrets or Sensitive Data

Never log passwords, access tokens, authorization headers, private keys, session cookies, or payloads containing unnecessary personal data. For business data, log only approved identifiers or projections.

Splitting services causes data to appear across more log sinks. Define retention, access control, masking, redaction, and data deletion procedures aligned with system policies.

## 4. Metrics: Measuring Individual Components and End-to-End Flows

Metrics are timestamped numeric series with labels, well-suited for trend observation and alerting. When decoupled, each service should have a baseline set of metrics plus metrics reflecting end-to-end workflows.

### 4.1. RED and USE

Two common approaches:

- **RED:** Rate, Errors, Duration for request-handling services.
- **USE:** Utilization, Saturation, Errors for resources/infrastructure.

Example for a payment worker:

| Metric | Meaning |
|---|---|
| `payment_requests_total` | Total payment requests received, broken down by outcome/provider type |
| `payment_request_duration_seconds` | Payment processing duration |
| `payment_failures_total` | Failure counts by error category |
| `queue_consumer_lag` | Message processing lag relative to production rate |
| `worker_active_tasks` | Number of currently running tasks |
| `worker_pool_saturation` | Pool utilization or concurrency limit usage |

### 4.2. Measure Latency Percentiles

Averages can hide a group of very slow requests. Track p50, p90, p95, or p99 depending on service requirements and request volume.

For example, a 120 ms p50 alongside an 8-second p99 can show that most requests are fast while some suffer delays from retries, providers, or queue backlogs.

### 4.3. Measure Business Outcomes Too

HTTP 200 does not guarantee a workflow completed. For asynchronous flows, you may need to measure:

- orders received;
- payments confirmed;
- workflows pending past deadline;
- dead-lettered messages;
- duration from `OrderPlaced` to `PaymentConfirmed`;
- workflows cancelled or requiring manual intervention.

Business metrics should be defined alongside their owners and semantics. Do not use a technical metric such as messages acknowledged to represent orders successfully paid.

### 4.4. Avoid Cardinality Explosion

Never put `order_id`, `user_id`, `trace_id`, emails, or full URLs into metric labels. Each distinct value creates a new time series, driving up storage costs and potentially overloading the metrics system.

Detailed identifiers belong in controlled logs/traces. Metrics should use bounded-value labels such as `provider`, `result`, `region`, or `operation`.

## 5. Distributed Tracing: Connecting a Flow Across Processes

A trace represents a unit of work across multiple services or components. Each span records an operation and parent-child relationships, revealing timing, errors, and execution paths.

### 5.1. Example of a Trace

```mermaid
flowchart TD
    A[HTTP POST /orders] --> B[OrderService.create]
    B --> C[Publish OrderPlaced]
    C --> D[PaymentWorker.consume]
    D --> E[PaymentProvider.authorize]
    D --> F[Publish PaymentAuthorized]
    F --> G[NotificationWorker.consume]
    G --> H[EmailProvider.send]
```

Traces help identify where time goes—for example, `PaymentProvider.authorize` accounting for most latency or `NotificationWorker` only picking up the message after a queue delay.

### 5.2. Trace Context Must Propagate Across Boundaries

Over HTTP, tracing instrumentation typically propagates trace context via standard headers such as W3C Trace Context (`traceparent`, and optionally `tracestate`). Over message brokers, producers must write context into message headers/metadata and consumers must continue the trace from that context.

```text
HTTP request
  traceparent: 00-<trace-id>-<parent-span-id>-01

Message metadata
  traceparent: 00-<trace-id>-<producer-span-id>-01
```

Do not invent a custom trace format if the platform already supports a compatible standard. If trace context is lost during publish/consume, the trace breaks into disconnected fragments.

### 5.3. Traces Do Not Replace Business Correlation IDs

A trace ID serves to observe a single execution path and can change when a workflow spans long durations or is resumed by a new job. Business correlation IDs such as `order_id` or `workflow_id` help locate actions belonging to the same business entity over time.

The two IDs serve different purposes:

- Trace ID: links spans of a single execution.
- Correlation/workflow ID: links related business activities across multiple executions.

Do not use one single ID to replace everything. Choose stable, non-sensitive identifiers with controlled access.

### 5.4. Do Not Turn Traces into a Business Database

Traces are subject to sampling and retention under observability policies. They do not guarantee every transaction is stored. Events required for auditing, reconciliation, or proving business state must be persisted via proper business/audit mechanisms.

## 6. Context Propagation Across HTTP, Events, and Queues

Decoupling turns context propagation into part of the collaboration contract. Context may include trace context, correlation IDs, tenant context, locale, or deadlines. Only propagate what consumers genuinely need.

### 6.1. HTTP Boundaries

A client can pass trace context automatically via instrumentation. Business headers such as idempotency keys or correlation IDs need explicit contracts and validation.

Do not forward all HTTP request headers to downstream services. Some headers hold credentials, cookies, or irrelevant data. Allowlist and translate context at adapters.

### 6.2. Message Boundaries

A message envelope might contain:

```json
{
  "messageId": "msg-701",
  "messageType": "OrderPlaced",
  "schemaVersion": 2,
  "occurredAt": "2026-12-11T10:15:30Z",
  "correlationId": "order-flow-8f21",
  "causationId": "cmd-118",
  "traceparent": "00-<trace-id>-<span-id>-01",
  "payload": {
    "orderId": "ord-1042"
  }
}
```

The envelope separates operational metadata and causality from the business payload. Avoid stuffing every tracing field into domain events if they are not part of business semantics; adapters can map metadata into broker headers.

### 6.3. Context Propagation in Code

Illustrative example of a context abstraction:

```java
public record ProcessingContext(
    String correlationId,
    Instant deadline,
    TraceContext traceContext
) {}

public interface PaymentPort {
    PaymentResult authorize(PaymentCommand command, ProcessingContext context);
}
```

Context is passed explicitly across boundaries when consumers need it. Avoid relying on `ThreadLocal` or static global context as the sole way to propagate data across asynchronous executors, since context may be dropped or leak between tasks if improperly managed.

In applications using tracing frameworks, prefer context propagation supported by instrumentation and executor/broker integrations. If propagating manually, verify thread switches, async callbacks, and message consumers.

## 7. Diagnosing Failures Under Partial Failure

Within one process, an exception typically unwinds the stack back to the caller. Across networks or queues, each side may have committed part of the work before the other failed.

For example:

1. Order service saves the order.
2. `OrderPlaced` message is published.
3. Payment worker calls the provider and payment succeeds.
4. Worker crashes before writing the acknowledgement.
5. Broker redelivers the message.
6. Payment worker receives the same message again.

Without idempotency, the system could charge twice. Individual logs might show two valid processing attempts; correlation IDs, message IDs, and idempotency records are needed to see that it was one redelivered workflow.

### 7.1. Distinguish Root Failures from Consequential Failures

A database outage can cause repository timeouts, service retries, worker queue backlogs, and API gateway timeouts. Many alerts fire, yet the root cause is a single dependency.

Investigate in order:

1. Identify when and where errors started.
2. Find the first service/operation showing a substantive error in traces/logs.
3. Compare dependency health, latency, and saturation at that same timestamp.
4. Determine whether subsequent errors are retries, cascading timeouts, or backlog fallout.
5. Check whether any data or side effects committed before the failure occurred.

### 7.2. Errors Must Be Categorized

Distinguish transient errors, permanent errors, invalid inputs, authorization errors, business rejections, and system errors. Never retry every exception blindly.

| Error category | Example | Typically suitable handling |
|---|---|---|
| Transient | Network reset, provider temporarily unavailable | Bounded retries with backoff if operation is safe |
| Permanent | Invalid schema, missing required field | Reject/quarantine and investigate producer |
| Business rejection | Card declined, insufficient limit | Return business outcome, do not retry blindly |
| Authorization | Expired token or permission denied | Refresh/reauth per contract or fail explicitly |
| Configuration | Wrong endpoint, missing secret | Alert operations, avoid continuous retries |
| Capacity | Pool full, queue backlog | Throttle load/scale resources and inspect downstream |

### 7.3. Timeouts, Retries, and Backoff

Every network call should have a finite timeout. Retries need bounds, exponential backoff, and jitter where appropriate. If all workers retry simultaneously, downstream systems can suffer heavier overload.

Do not retry when:

- the error is a business rejection;
- the request is invalid;
- the operation is non-idempotent without duplicate protection;
- the workflow deadline has expired;
- configuration errors will not self-heal.

### 7.4. Idempotency and Deduplication

An operation can be resent due to timeouts or lost acknowledgements. A stable idempotency key for the same intent lets providers/consumers recognize repeats. For messages, message IDs or business operation IDs can record processed status.

Recording idempotency and applying side effects require an aligned transaction/consistency strategy. Marking processed before committing a side effect risks losing work on crash; marking after commit without protection risks repeating side effects on message redelivery.

### 7.5. Dead-Letter Queues and Poison Messages

Messages that fail repeatedly can be routed to a dead-letter queue (DLQ). Metrics, alerts, and runbooks are needed to handle DLQs. A DLQ does not resolve errors by itself; it holds messages for investigation and a policy-driven decision to replay, fix data, or discard.

## 8. Health Checks: Liveness, Readiness, and Dependencies

Health endpoints support orchestrators and operations, yet distinctions matter:

- **Liveness:** the process is alive and not deadlocked to the point of needing a restart.
- **Readiness:** the instance can accept new traffic under defined serving conditions.
- **Dependency health:** status of databases, brokers, or external providers.

### 8.1. Do Not Turn Every Dependency Outage into a Liveness Failure

If a database is temporarily unavailable, liveness checks should not automatically report the process dead and trigger continuous orchestrator restarts. That can create a restart storm when restarting cannot fix the dependency.

Readiness can indicate the instance should stop taking traffic if use cases cannot be served while the database is down. Consider endpoint types carefully: health checks should not mark an entire service unready just because an optional dependency is failing.

### 8.2. Readiness Based on Actual Serving Capability

If a service has both a cache-read endpoint and a database-write endpoint, a dependency outage affects them differently. A simple binary health check may not reflect this accurately. Separate dependency statuses in an authenticated internal diagnostics endpoint while basing readiness on traffic-serving policy.

### 8.3. Do Not Expose Internal Information Publicly

Public health endpoints must not leak hostnames, connection strings, secrets, stack traces, or network topology. Detailed diagnostics require authentication and restricted access.

## 9. SLIs, SLOs, and Alerting

When a flow is split across multiple services, each team may optimize its own metrics while users care about end-to-end results. Combine component SLIs/SLOs with workflow SLIs/SLOs.

### 9.1. SLIs and SLOs

- **SLI (Service Level Indicator):** a measurement of service quality, such as request success rate or p95 latency.
- **SLO (Service Level Objective):** a quality target over a time window, such as 99.9% of valid requests completing within agreed bounds.
- **Error budget:** the permissible amount of errors/unavailability under the SLO in that window.

SLOs should be grounded in user needs and measurability, not merely whatever metrics tools happen to collect easily.

### 9.2. End-to-End SLOs for Asynchronous Workflows

For an order-payment flow, you might measure:

- proportion of orders whose payment is processed within the target window;
- proportion of workflows entering a manual-intervention state;
- p95 time from order accepted to payment outcome;
- number of workflows pending past threshold.

The order service's HTTP response may be fast while the payment workflow sits stuck in a queue. Gateway metrics alone cannot represent end-to-end SLOs.

### 9.3. Alert on Symptoms and Impact

An alert is useful when it demands a concrete action. For example:

- payment failure rate exceeding threshold over a sustained window;
- rising queue lag and increasing overdue workflows;
- high error budget burn rate;
- new messages or abnormal spikes in the DLQ;
- near-exhausted connection pools alongside rising latency.

Avoid alerting on every single error or retry. Excessive alerts degrade response quality and cause alert fatigue.

### 9.4. Every Alert Needs an Owner

Every alert should specify the owning team/service, severity level, relevant dashboard, and first step in the runbook. An alert without an owner or actionable next step usually creates only noise.

## 10. Dashboards and Runbooks for Distributed Flows

Good dashboards help spot scope and trends. Runbooks guide on-call responders through controlled investigation and recovery steps.

### 10.1. Service Dashboards

Each service should include at minimum:

- traffic/rate;
- error rates by error category;
- p50/p95/p99 latencies;
- thread/connection pool saturation;
- dependency latency and failures;
- version/deployment markers;
- queue depth/consumer lag if processing messages.

### 10.2. Workflow Dashboards

An end-to-end dashboard can display:

- workflow counts in each state;
- wait times between steps;
- retry and DLQ counts;
- completion/failure rates;
- workflows needing manual intervention;
- links to query logs/traces by correlation ID.

### 10.3. Runbooks Should Be Concrete

A runbook for a payment worker might answer:

1. Which alert triggered and what is the user impact?
2. Which dashboards and queries should be opened?
3. How to search traces by `order_id` or correlation ID?
4. How to determine whether the provider, broker, or worker is the cause?
5. When to pause consumers, scale workers, or switch providers?
6. Can messages be replayed and what are the idempotency conditions?
7. Who approves actions with side effects or data impact?
8. What criteria confirm the system has recovered?

Runbooks must be tested periodically. Guides never rehearsed can quickly go stale as topology or tools evolve.

## 11. Infrastructure and Observability Data Costs

Observability costs have multiple components:

- log ingestion and storage;
- metric time series and cardinality;
- trace volume, sampling, and retention;
- network egress between services or to telemetry backends;
- agents/collectors and compute resources to run them;
- licenses or managed service fees;
- effort to build and maintain instrumentation, dashboards, alerts, and runbooks;
- on-call time, incident response, and training.

### 11.1. Trace Sampling

Retaining every trace can be expensive in high-traffic systems. Sampling reduces volume, yet important slow/errored traces must still have a chance of being captured.

Head-based sampling decides early by percentage, while tail-based sampling retains traces based on outcomes after collection. Tail-based sampling requires additional collectors/buffering and has its own operational overhead.

Do not use sampling as a substitute for audit records. Transactions requiring complete evidence must be recorded by an appropriate storage system.

### 11.2. Purpose-Driven Retention

Not all telemetry needs the same retention window. Debug logs can have short retention; aggregated metrics can be kept longer for trends; audit records follow legal/business retention mandates. Policies must balance cost, incident investigation, privacy, and compliance.

### 11.3. Cardinality and Payload Costs

High-cardinality metric labels multiply time series. Overly large log payloads inflate ingestion/storage and slow down queries. Traces packed with excessive attributes strain backend resources.

Record only data needed for observability questions. Put large payloads into object storage or an appropriate audit store if needed rather than stuffing entire payloads into spans/logs.

### 11.4. Tooling Costs Are Not the Whole Cost

An expensive observability platform does not automatically produce diagnosability if services fail to propagate trace context, fields are inconsistent, or ownership is absent. Conversely, a small, purposeful set of signals can outperform a system collecting everything indiscriminately.

## 12. Weighing Benefits and Costs When Decoupling

Decoupling decisions should weigh benefits in changeability, ownership, deployment, and substitutability against new operational costs.

| Criterion | Potential benefits | Incurred costs/risks |
|---|---|---|
| Implementation swaps | Adapters/providers can change independently | Must track contracts and compatibility |
| Independent releases | One component can deploy on its own | Version skew and rollout coordination |
| Independent scaling | Add resources to specific bottlenecks | Infrastructure, capacity planning, and networking |
| Failure isolation | Clearer failure boundaries | Timeouts, retries, circuit breakers, and partial failures |
| Ownership | Teams clearly own capabilities | On-call, escalation, and cross-team coordination |
| Testability | Consumers tested with fakes/contracts | Requires integration, contract, and environment tests |
| Observability | Can measure per hop | Trace propagation, storage, and dashboards |
| Security | Boundaries can apply distinct policies | Identities, secrets, network policies, and auditing in many places |

### 12.1. Calculating Total Cost of Ownership

Do not compare only server bills before and after. Total cost of ownership can include:

\[
TCO = C_{build} + C_{runtime} + C_{observability} + C_{operations} + C_{change}
\]

Where:

- `C_build`: development, migration, and automation time;
- `C_runtime`: compute, storage, network, brokers, and managed services;
- `C_observability`: ingestion, retention, querying, and telemetry pipelines;
- `C_operations`: on-call, incidents, runbooks, security, and maintenance;
- `C_change`: coordination, versioning, compatibility, and release effort.

This is a mental framework, not a rigid accounting formula. Components can overlap and should be estimated using real organizational data.

### 12.2. Comparing Marginal Benefits

Ask: does splitting one more boundary yield sufficient new benefits compared to the added operational cost? If a module rarely changes independently, does not need separate scaling, and has no separate ownership, moving it to another process may not be worth it.

Conversely, if a capability has distinct scaling demands, a dedicated owning team, and needs frequent independent releases, a dedicated boundary can deliver enough value to justify telemetry and on-call costs.

## 13. Modular Monoliths, Distributed Services, and the Right Level of Separation

Loose Coupling does not mean splitting every module into a service. A modular monolith can keep modules separated at compile time, enforce dependency directions, and use internal interfaces while still benefiting from a single process and single deployment unit.

### 13.1. Modular Monolith

Operational advantages:

- fewer network hops and fewer distributed failure modes;
- easier stack/process-level tracing;
- simpler deployments and rollbacks;
- less telemetry and broker infrastructure;
- simpler transaction boundaries when sharing a database/process.

Remaining costs:

- module boundaries must be enforced in source/builds;
- scaling and releases usually apply to the whole application;
- resource or process failures can affect multiple modules;
- module ownership and changes still require governance.

### 13.2. Distributed Services

Potential advantages:

- independent deployment, scaling, and ownership;
- clear failure boundaries and resource isolation;
- freedom to pick different technologies or runtimes as needed.

Additional costs:

- network, timeouts, retries, and partial failures;
- cross-process trace/log correlation;
- contract/versioning and rollout compatibility;
- multiple pipelines, secrets, alerts, dashboards, and runbooks;
- harder end-to-end testing and environment bug reproduction.

### 13.3. Choose Boundaries Based on Real Needs

Split processes when clear reasons exist such as ownership, scaling, isolation, security, or release autonomy. If you only need implementation swapping, start with interfaces/ports, adapters, and a composition root inside the same process.

## 14. Designing Contracts to Be Operable

Contracts between components must describe both normal behavior and failure behavior. An interface with only method signatures is often insufficient for operators to understand timeouts, retries, consistency, and side effects.

### 14.1. Contracts Should Clarify

- timeouts and deadlines;
- retryable vs. non-retryable error categories;
- idempotency keys or duplicate semantics;
- consistency and intermediate states;
- ordering if messages are ordered;
- correlation/trace context to propagate;
- metrics/log events emitted;
- ownership and handling when dependencies are unavailable.

### 14.2. Intermediate States Must Carry Meaning

In asynchronous workflows, `PENDING`, `PROCESSING`, `SUCCEEDED`, `FAILED`, or `MANUAL_REVIEW` need clear definitions. If a service marks `FAILED` on timeout while the provider actually succeeded, retries can cause duplicates.

Designing state machines and reconciliation processes helps operations decide the next step when outcomes cannot be determined from a single response.

### 14.3. Contract Versioning

Consumers and providers can be deployed at different times. Contract changes need compatibility strategies such as additive fields, clear defaults, versioned events, or dual-read/dual-write during migrations. Telemetry should record service versions and schema versions to investigate incidents occurring only under specific version pairings.

## 15. Investigation Scenario: Payment Succeeded Yet Order Remains Pending

Suppose a customer sees their order in `PAYMENT_PENDING` status even though their bank was charged.

### 15.1. Needed Observability Signals

- `order_id` or workflow ID to look up business state;
- trace ID for that specific invocation;
- message ID and causation ID;
- provider transaction reference;
- payment worker version and order service version;
- timestamps for publish, consume, provider response, and acknowledge;
- retry count and DLQ status.

### 15.2. Diagnostic Procedure

1. Look up the order record to confirm current status and last update time.
2. Search for the `OrderPlaced` message by correlation ID or order ID.
3. Check whether the consumer received the message and its delivery count.
4. Locate traces/logs for provider authorization and the provider transaction reference.
5. Check whether the payment result was persisted or only received in the response.
6. Check whether `PaymentAuthorized` was published and acknowledged by the broker.
7. Check whether the order consumer received the event, hit schema/version errors, or was retried.
8. Reconcile the provider transaction before replaying or triggering compensation.

### 15.3. Safe Resolution

Do not replay messages or call authorize again based solely on pending status. First verify the idempotency key and transaction status at the provider. A reconciliation job or audited status update may be required.

This incident illustrates why separating payment and order requires additional context, state transitions, idempotency, logs/traces, and operational procedures. The interface between the two services is only part of the contract.

## 16. Managing Changes, Deployments, and Rollbacks

When components are deployed independently, multiple versions may run simultaneously. Observability must link errors back to versions and deployment events.

### 16.1. Tag Telemetry with Versions

Record `service.version`, image/build identifiers, and environments to compare before/after releases. Avoid uncontrolled high-cardinality labels like long commit messages or full command lines.

### 16.2. Canary and Progressive Delivery

Route a small percentage of traffic to the new version and monitor error rates, latencies, and business outcomes before expanding. For message consumers, rollouts must account for schema compatibility and the ability to process messages emitted by older producer versions.

### 16.3. Rollbacks Do Not Always Reverse Data

Rolling back a binary may not undo schema migrations, published events, or external side effects. Design expand/contract migrations, backward-compatible schemas, and compensation/reconciliation procedures.

### 16.4. Post-Deploy Observation

After a release, check:

- error rates and latency against baseline;
- queue lag, retries, and DLQs;
- business workflow completion;
- dependency failures and saturation;
- whether log/trace context still stitches properly;
- whether alerts fire accurately to the right owners.

## 17. Process for Evaluating Observability and Operational Costs Before Splitting

### Step 1: Define the Proposed Boundary

Specify whether splitting packages, modules, processes, network services, or asynchronous consumers. Each boundary type carries different costs.

### Step 2: Map the Collaboration Flow and Failure Points

List hops, stores, brokers, providers, and commit points. Identify cases where part finishes while the next step fails.

### Step 3: Identify Diagnostic Questions

For example: locating a single request, measuring queue delay, distinguishing provider timeouts from worker saturation, or finding stuck pending workflows.

### Step 4: Design Minimal Telemetry

Select required log fields, metrics, trace context, business correlation IDs, and health checks. Do not collect data without a purpose.

### Step 5: Define Errors and Recovery

Select timeouts, retry policies, idempotency, DLQs, compensation, and reconciliation. Assign who handles non-self-healing cases.

### Step 6: Estimate Operational Costs

Estimate infrastructure, ingest/retention, dashboard/alert/runbook effort, on-call load, and coordination. Use traffic and incident history where available.

### Step 7: Compare Against Less-Split Alternatives

Evaluate a modular monolith, internal adapters, or async boundaries before creating new processes. Weigh practical independence benefits against new failure modes and costs.

### Step 8: Assign Ownership and Rehearse

Assign owners for services, alerts, dashboards, runbooks, and dependencies. Conduct appropriate game days or failure exercises before relying on the new setup in production.

### Step 9: Monitor Post-Deployment

Measure incident rates, mean time to detect/restore, telemetry costs, release effort, and coordination frequency. Adjust boundaries if costs exceed benefits.

## 18. Common Mistakes

- **Splitting services without propagating trace context:** each service has isolated logs, making a workflow impossible to stitch together.
- **Relying solely on trace IDs:** cannot track long-lived business workflows spanning multiple executions.
- **Logging payloads or secrets:** increases data risk and storage costs.
- **Using unique identifiers as metric labels:** causes cardinality explosion.
- **Measuring only HTTP status:** asynchronous workflows may still be incomplete even when APIs return 202/200.
- **Retrying every error:** amplifies load, repeats side effects, or prolongs permanent errors.
- **Lacking idempotency:** redeliveries or timeouts create duplicate operations.
- **Using liveness for every dependency:** dependency outages trigger restart storms.
- **Alerts without owners/runbooks:** on-call responders see errors without knowing next steps.
- **Ignoring queue lag and intermediate states:** work hangs silently while request metrics look normal.
- **Treating DLQs as indefinite error storage:** messages are never processed, replayed, or closed per policy.
- **Omitting versions from telemetry:** hard to correlate bugs with rollouts or schema mismatches.
- **Rolling back without considering side effects/schemas:** older binaries cannot read newer data or undo external transactions.
- **Replacing operational design with observability tools:** dashboards exist without semantics, ownership, or recovery procedures.
- **Splitting processes just to appear independent:** benefits fail to offset network, on-call, and telemetry costs.
- **Measuring everything:** lots of data fails to answer operational questions while increasing cost and noise.

## 19. Self-Assessment Checklist

- [ ] Are the split boundary types and new failure modes identified?
- [ ] Does each service have clear owner, version, and environment metadata?
- [ ] Are logs structured with consistent correlation fields?
- [ ] Is trace context propagated across HTTP and message boundaries?
- [ ] Are there business correlation/workflow IDs for long-lived flows?
- [ ] Do metrics cover traffic, errors, latency, and saturation?
- [ ] Do workflow metrics measure final outcomes and completion time?
- [ ] Is metric label cardinality controlled?
- [ ] Do timeouts, retries, backoff, idempotency, and DLQs have clear semantics?
- [ ] Do health checks distinguish liveness, readiness, and dependency health?
- [ ] Do SLIs/SLOs reflect end-to-end experience and outcomes?
- [ ] Do alerts have owners, severity, dashboards, and runbooks?
- [ ] Are retention, sampling, redaction, and access control defined?
- [ ] Is there reconciliation for partial failures?
- [ ] Do releases/rollbacks account for version skew and data migrations?
- [ ] Have costs been compared against a modular monolith or fewer boundaries?
- [ ] Have failure scenarios been rehearsed and recovery procedures verified?

## 20. Conclusion

Decoupling reduces deployment dependencies and can increase component autonomy, yet also introduces additional boundaries requiring observation and operation. When flows traverse multiple processes or networks, teams need commensurate structured logging, metrics, tracing, context propagation, partial-failure handling, health checks, SLOs, alerts, and runbooks. Measure business outcomes too, govern telemetry data, and assign recovery owners. Before splitting further, compare benefits in changeability, scaling, and ownership against infrastructure, diagnostic, and on-call costs. The right level of separation delivers verifiable independence benefits while remaining operable within the team's capacity.
