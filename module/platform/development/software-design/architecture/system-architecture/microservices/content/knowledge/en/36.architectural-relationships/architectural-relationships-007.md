# Serverless for Deploying Selected System Capabilities

## 1. What Is Serverless and What Problems Does It Solve?

**Serverless** is a deployment model where development teams focus on application logic and service contracts while the cloud platform manages most provisioning, operations, and scaling of execution infrastructure. "Serverless" does not mean applications run without servers; it means development teams do not directly manage server lifecycles for every workload as in traditional models.

Serverless commonly appears in two service categories:
- **Function as a Service (FaaS):** executes a function or handler upon HTTP requests, messages, events, schedules, or other triggers.
- **Managed serverless services:** data, messaging, API, workflow, or compute services that provision/scale automatically on demand and reduce infrastructure operations.

For example, in an e-commerce system:
- Core checkout and order APIs may continue running on Kubernetes or container services because they require predictable latency, persistent connections, and long-lived runtimes.
- Product image processing can run as a function triggered when an object is uploaded.
- Confirmation emails can be triggered by the `OrderCreated` event.
- Periodic report generation can use scheduled functions or workflows.
- Partner webhooks can be handled by a serverless endpoint backed by authentication, idempotency, and a durable queue.

Serverless shines when workloads are event-driven, have variable traffic, involve short-lived tasks, or benefit from minimal infrastructure management. It also brings distinct constraints: cold starts, timeouts, runtime limits, concurrency caps, quotas, per-request/duration billing, distributed observability, and vendor lock-in.

**Nothing requires migrating an entire system to serverless.** An architecture can combine containers, Kubernetes, managed databases, queues, and FaaS based on each capability's traits. The design question is: which components benefit from event-driven/managed execution, and which require stable runtimes, long-lived connections, tight latency control, or specialized resources?

After this lesson, learners will be able to:
1. Explain serverless, FaaS, BaaS, and managed serverless services.
2. Compare serverless with VMs, containers, and Kubernetes by workload.
3. Design function handlers with triggers, contracts, idempotency, and execution bounds.
4. Integrate serverless into microservices via APIs, events, queues, and workflows.
5. Manage cold starts, concurrency, retries, dead-letter queues, and duplicate delivery.
6. Secure IAM, secrets, networking, input validation, and data.
7. Measure latency, errors, invocations, duration, concurrency, and cost.
8. Establish criteria for choosing serverless per capability rather than chasing trends.

## 2. Components in a Serverless Ecosystem

### 2.1. Function as a Service

FaaS deploys functions or handlers invoked by the platform upon triggers. Developers typically supply code, runtime, configuration, permissions, and resource limits; the platform initializes execution environments, scales, and reclaims resources as a managed service.

A function typically includes:
- **Trigger:** HTTP request, queue message, object event, schedule, stream record, or event bus.
- **Handler:** entry point processing the event.
- **Runtime:** Java, Node.js, Python, .NET, or supported runtimes.
- **Configuration:** memory, platform-allocated CPU, timeout, concurrency, environment variables.
- **Identity/permissions:** rights to read secrets, write objects, publish events, or call APIs.
- **Observability:** logs, metrics, traces, invocation IDs.
- **Deployment artifact:** package, container image, or bundle.

### 2.2. Backend as a Service and Managed Services

BaaS provides ready-made backend capabilities such as authentication, object storage, databases, push notifications, or APIs. Managed serverless services can deliver databases, queues, workflows, API gateways, or event buses without requiring application teams to manage full servers.

Not every managed service is FaaS. A managed database is still a database; an event bus is still an event bus. "Serverless" describes how the platform provisions, bills, and operates the resource—it does not eliminate responsibility for schemas, data, access permissions, and consistency.

### 2.3. Event Sources and Event Routers

Event sources emit events; routers/buses select targets via rules; functions or consumer services process them. Examples:
- Object storage emits an event when a new file is created.
- An event bus receives `OrderCreated`.
- Rules filter events by type and metadata.
- Functions send emails or update read models.

Distinguish **event notifications** from **durable event logs/queues**. An object-created notification may merely signal "a new file exists"; if a consumer drops the event without retry/replay, the system needs reconciliation or object-state scanning.

## 3. Serverless in the Overall Architecture

A system can combine multiple runtime types:

~~~mermaid
flowchart TD
    C[Web / Mobile] --> G[API Gateway]
    G --> K[Core services on containers]
    K --> DB[(Operational database)]
    K --> EB[Event bus / Queue]
    EB --> F1[Serverless function: notifications]
    EB --> F2[Serverless function: image processing]
    S[Object storage upload] --> F2
    T[Scheduled trigger] --> WF[Serverless workflow]
    WF --> R[Reporting / export workers]
    F1 --> P[Email / SMS provider]
    F2 --> O[Processed object storage]
    R --> W[(Analytics store)]
~~~

This diagram is conceptual. Core services can run on Kubernetes, container platforms, or serverless containers depending on needs. Serverless functions handle well-bounded event-driven tasks. Databases and event buses may be managed services while still requiring ownership, backups, retention, and DR.

### 3.1. Serverless Is a Capability-Level Choice

A capability is a clearly bounded business or technical responsibility, such as:
- Transforming images after upload.
- Sending notifications after an order is confirmed.
- Calculating loyalty points upon transaction events.
- Receiving partner webhooks.
- Aggregating metrics on a schedule.
- Cleaning up temporary files per lifecycle policies.

You do not need to split every small operation into a separate function. Fragmenting too finely multiplies deployments, IAM policies, traces, queues, and event contracts. Choose boundaries by ownership, change rate, scaling, timeouts, and blast radius.

### 3.2. What Should Remain a Continuously Running Service?

The following workloads often fit long-lived containers/services:
- HTTP APIs needing consistent latency under steady high traffic.
- Long-lived WebSockets or streaming connections.
- Continuous stream consumers holding local state or long-lived connection pools.
- Tasks needing native libraries, custom runtimes, or durations exceeding FaaS limits.
- Workloads where continuous high-concurrency serverless execution costs too much.
- Components needing fine-grained networking, kernel/runtime control, or specialized hardware.

These are tendencies, not rigid rules. Serverless containers or managed services can satisfy many cases; benchmark on your actual platform.

## 4. Comparing Serverless, VMs, Containers, and Kubernetes

| Criterion | VM | Self-Managed Container | Kubernetes | Serverless FaaS |
| --- | --- | --- | --- | --- |
| Deployment unit | Virtual machine/OS | Container | Pod/workload | Function/handler |
| Host management | Operations team | Operations or managed platform | Platform/SRE | Mostly managed by provider |
| Scaling | VM/ASG | Replicas/orchestrator | HPA/cluster autoscaler | Per invocation/concurrency |
| Execution duration | Long-running | Long-running or jobs | Long-running or jobs | Typically capped per invocation |
| Networking | Broad control | Platform-dependent | Controlled via services/network policies | Subject to provider integrations and limits |
| Connection reuse | Explicit | Explicit | Explicit | Possible within execution environment, not guaranteed long-term |
| Cold start | VM/app boot | Container startup | Scheduling/image/startup | Occurs when initializing execution environments |
| Billing | Typically per resource/time | Per node/container | Per cluster/node/resource | Typically per invocation, duration, and resources |
| Best suited for | Specialized/legacy workloads | Packaged services | Multi-workload platforms | Event-driven, bursty, short tasks |

Kubernetes autoscales pods yet still requires managing clusters, node capacity, scheduling, upgrades, and networking. FaaS removes that burden while introducing execution limits, concurrency caps, packaging limits, and provider integrations.

### 4.1. Realistic Cost Comparison

Do not compare "serverless pays per request" against "Kubernetes always pays all day" simplistically. A serverless workload must account for:
- Invocation/request counts.
- Execution duration and memory/CPU allocation.
- Provisioned concurrency/minimum instances if used.
- API gateways, event buses, logs, traces, and network egress.
- Retries, duplicates, and failed invocations.
- Data stores and connection overhead.
- Cold starts or provisioned capacity.

Containers must account for idle node capacity, autoscaling buffers, licensing, control planes, operations, patching, and SRE effort. A workload running steadily at 80% capacity may be cheaper on containers; a job running a few seconds per hour may fit serverless better.

Calculate total cost of ownership (TCO), not just raw compute pricing.

## 5. Selecting Capabilities Suitable for Serverless

An initial assessment can use these questions:

| Question | If Answer Is "Yes" | Impact on Choice |
| --- | --- | --- |
| Is the work triggered by an explicit event? | Yes | FaaS often fits well |
| Is processing duration within platform limits? | Yes | FaaS is feasible |
| Is the workload bursty or uneven? | Yes | Auto-scaling helps |
| Can duplicates/idempotency be handled? | Yes | Easier to run event-driven |
| Are long-lived connections/sessions required? | Yes | Consider containers/services |
| Is very steady latency with low cold starts required? | Yes | Consider provisioned capacity or containers |
| Are special runtimes/kernels/libraries needed? | Yes | Check FaaS limits or use containers |
| Is traffic high, steady, and continuous? | Yes | Compare TCO against containers |
| Does work run longer than invocation limits? | Yes | Break into workflow/queue steps or long-lived workers |
| Is cloud provider dependency acceptable? | Yes | Evaluate lock-in and portability |

No single score fits every organization. Evaluate latency, throughput, cost, operational burden, security, and recoverability.

### 5.1. Example Capability Matrix

| Capability | Potential Fit | Rationale and Notes |
| --- | --- | --- |
| Image thumbnails after upload | Function | Clear trigger, isolated workload; watch size and duration limits |
| Sending emails after `OrderCreated` | Function/queue worker | Asynchronous, retries and DLQ; requires idempotency |
| Steady-traffic REST checkout API | Container or serverless container | Needs predictable latency and connection behavior |
| Long-lived WebSocket chat | Container/managed realtime | Persistent connections mismatch short invocations |
| Nightly batch reports | Scheduled function/workflow/batch | Needs checkpoints if long-running |
| Partner webhooks | API gateway + function/queue | Fast ACK, durable processing via queue |
| Continuous stream processing | Managed stream processing/containers | State, ordering, throughput, and checkpoints |
| Cleaning expired files | Scheduled function + object lifecycle | Prefer built-in lifecycle policies when sufficient |
| Payment authorization | Core service/managed integration | Correctness, idempotency, and auditing are critical |
| Large ML inference | Managed inference/containers | Model loading, GPU, warm capacity, and latency |

This table is a starting guide. Payment can run on serverless under a suitable design, yet transaction, timeout, reconciliation, and security requirements remain unchanged.

## 6. Designing Function Handlers

A good handler has a focused responsibility and a complete contract:
1. Receive events/requests conforming to a defined schema.
2. Verify source identity and permissions.
3. Validate version/schema.
4. Validate payload and size.
5. Check idempotency/deduplication.
6. Execute one bounded business step.
7. Durably persist state or emit follow-up events.
8. Return outcome/ACK matching trigger semantics.
9. Emit logs/metrics/traces with correlation.
10. Classify errors as retryable vs. permanent.

Pseudocode:

~~~text
handler(event, context):
    validateEventEnvelope(event)
    identity = authenticateEventSource(event.source)
    tenant = resolveTrustedTenant(event, identity)
    if alreadyProcessed(event.id, tenant):
        return success

    result = executeBoundedBusinessStep(event, tenant)

    persistResultAndOutbox(result)
    markProcessed(event.id, tenant)
    return success
~~~

This illustrates the logic. In practice, deduplication and business state persistence must share a transaction or atomic mechanism. Never mark an event processed before its side effect is durable; if the process dies between steps, the event's work can be lost.

### 6.1. Functions Must Be Stateless Across Execution Environments

Execution environments may be reused, yet providers can spin up new ones or reclaim existing ones at any time. Never store unique business state in global variables, local files, or memory across invocations.

Safe to reuse:
- HTTP clients.
- Database clients/pools where supported properly by platform and runtime.
- Immutable configuration.
- Connection managers.
- Compiled regexes/serializers.

Never assume:
- The same instance will handle the next invocation.
- Global variables act as durable storage.
- Temporary filesystems persist indefinitely.
- Scheduled functions execute strictly once.
- An event will never be redelivered.

## 7. Triggers and Event Sources

### 7.1. HTTP/API Triggers

Functions can sit behind an API Gateway or HTTP endpoint. Specify:
- Authentication/authorization.
- Request size limits.
- Rate limits/quotas.
- Gateway and function timeouts.
- CORS if accessed by browsers.
- Response contracts.
- Streaming support.
- Caller/gateway retry behavior.

For long commands, endpoints should persist a durable job and return `202` rather than holding HTTP connections open until completion.

### 7.2. Queue Triggers

Queues decouple producers from consumers and absorb bursts. Configure:
- Visibility/ack timeouts.
- Max receive/delivery attempts.
- Retries/backoff.
- Dead-letter queues.
- Batch size and partial-batch failure behavior.
- Concurrency caps.
- Message retention.
- Idempotency and ordering.

If a batch of 10 messages has 9 successes and 1 failure, retry behavior depends on the platform: it may replay the whole batch or only failed items if partial batch responses are enabled. Consumers must tolerate duplicates.

### 7.3. Object Storage Triggers

File uploads can trigger functions:
- Verify object keys, tenant ownership, and metadata.
- Validate actual size and content type.
- Scan for malware or verify file formats when needed.
- Handle object versions/generations to avoid misprocessing overwrites.
- Write outputs to a separate prefix/bucket and guard against trigger loops.
- Ensure idempotency per object version/event ID.

Do not trust a `.jpg` extension as proof of a valid image. Never let a function fetch arbitrary URLs from metadata without SSRF controls.

### 7.4. Schedule Triggers

Scheduled functions suit short periodic tasks or workflow triggers. Schedulers can deliver events late, twice, or retry per provider semantics. Ensure:
- Idempotency keyed by business date/window.
- Explicit timezones.
- Daylight-saving handling if schedules use local time.
- Locks/leases or unique constraints to prevent concurrent runs.
- Catch-up policies after downtime.
- Timeouts and checkpoints for longer jobs.

### 7.5. Stream Triggers

Stream processors read records continuously and must manage partitions, ordering, offsets/checkpoints, retries, and poison messages. One failing record can stall a partition or replay subsequent records. Establish error isolation policies, DLQs/quarantine, checkpointing after durable processing, and concurrency limits.

## 8. Event Envelopes and Schema Compatibility

Events should share a consistent envelope:

~~~json
{
  "eventId": "evt-7f31",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-12T09:00:00Z",
  "producer": "order-service",
  "tenantId": "tenant-42",
  "correlationId": "corr-123",
  "aggregateId": "order-1001",
  "aggregateVersion": 7,
  "data": {
    "orderId": "order-1001",
    "currency": "VND",
    "totalAmount": "1250000.00"
  }
}
~~~

This payload is illustrative, not a mandatory schema. Include:
- Unique event ID.
- Event type and schema version.
- Trusted producer identity.
- Tenant scope if multi-tenant.
- Correlation/causation IDs.
- Aggregate ID/version if ordering matters.
- Timestamps with clear source and timezone.
- Minimal payload needed by consumers.

Prefer additive schema changes and tolerant consumers where appropriate. Never change a field's meaning under the same version. Schema registries can enforce compatibility, though they cannot validate business semantics on their own.

## 9. At-Least-Once Delivery and Idempotency

Most event sources provide at-least-once delivery: the same event can execute multiple times due to timeouts, crashes, or lost ACKs. FaaS does not automatically give consumers end-to-end exactly-once execution.

For example, `OrderCreated` is delivered twice:
- If the function sends email directly twice, the customer gets two emails.
- If the function adds loyalty points twice, balances break.
- If the function generates invoices twice, duplicate billing occurs.

Remedies:
1. Choose an idempotency key such as `eventId` or a business operation ID.
2. Persist processed status in a durable store.
3. Enforce unique key constraints in the database against races.
4. Perform side effects and mark processed via transactions/outboxes or appropriate protocols.
5. Pass idempotency keys to external providers when supported.
6. Retain deduplication records long enough to cover retry/replay windows.
7. Reconcile when it is unknown whether external side effects executed.

Example table:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumers can insert with conflict handling inside the same transaction as state updates. If side effects happen outside the database, use outboxes/sagas and operation state tracking; a local transaction cannot commit atomically with an email provider or payment API.

### 9.1. Business-Key Idempotency

Event IDs deduplicate individual messages. Yet two distinct event IDs can represent the same business intent—such as a client sending two order-creation commands with different correlation IDs due to broken retries. Where needed, enforce API command idempotency keys, unique constraints per tenant/operation, and request fingerprints.

## 10. Retries, Backoff, and Dead-Letter Queues

Transient failures can be retried. Permanent errors such as invalid schemas or denied permissions must not retry indefinitely.

Classification:
- **Transient:** network timeouts, rate limits, temporary dependency outages.
- **Permanent:** invalid schemas, business rejections, unsupported event versions.
- **Unknown outcome:** provider request may have succeeded while the response was lost.
- **Poison message:** a record that consistently crashes/throws exceptions or exhausts resources.

Retry policies need:
- Max attempts or max retry window.
- Exponential backoff and jitter.
- Retry budgets.
- Visibility/ack timeouts longer than processing time plus buffer.
- Distinguishing item-level vs. batch-level errors.
- DLQs/quarantine past thresholds.
- Alerts and controlled redrive tooling.

### 10.1. DLQs Are Not Trash Cans

DLQs hold failed messages for investigation and recovery. Require:
- Queue and DLQ ownership.
- Depth and age metrics.
- Alerts on poison messages or growing backlogs.
- Procedures to inspect errors, fix root causes, and redrive.
- Idempotency verification before replay.
- Batch rate limits during redrive to avoid overloading consumers.
- Retention and protection for sensitive data.

Never redrive millions of messages into an unhealthy consumer without rate limiting. Never purge a DLQ merely to zero out dashboards.

## 11. Timeouts, Execution Duration, and Deadlines

FaaS imposes per-invocation time limits depending on provider, runtime, and tier. Verify current limits and configure explicit timeouts.

A function should:
- Use an internal deadline shorter than the platform timeout with a safety margin.
- Set per-dependency timeouts shorter than remaining time.
- Stop accepting new work as deadlines approach.
- Save checkpoints if work can be split into steps.
- Avoid holding DB transactions open while waiting on external HTTP.
- Offload long tasks to workflows, queues, or batch workers.
- Never assume a function timeout rolled back external side effects.

Example 30-second timeout budget:
- 2 seconds for startup/parsing/validation.
- 5 seconds for database work.
- 8 seconds for provider API calls.
- 5 seconds for persisting results/outbox.
- Remaining margin for bounded retries, cleanup, and response.

Numbers are illustrative. If three sequential dependencies each have a 10-second timeout, total time can exceed 30 seconds. Allocate deadlines along the call graph.

### 11.1. API Gateway vs. Function Timeouts

Gateways often impose their own integration timeout limits. If the gateway times out before the function, the function may still finish running. Client retries can trigger duplicate side effects. Use idempotency and async operation resources for longer tasks.

## 12. Cold Starts and Warm Execution Environments

A **cold start** happens when the platform prepares a fresh execution environment before invoking the handler. Time spent may include:
- Provisioning compute/runtime.
- Starting a container or sandbox.
- Loading code/packages.
- JVM startup or class loading.
- Dependency injection and configuration.
- Establishing initial connections.
- Framework and JIT initialization.

Cold start duration depends on runtime, package size, memory/CPU, VPC/networking, provider, and configuration. Java can incur class-loading and startup overhead; native images or startup-optimized frameworks reduce it at the cost of build, compatibility, and debugging trade-offs.

### 12.1. Reducing Cold Starts

- Keep artifacts/packages small; prune unused dependencies.
- Initialize clients sensibly and reuse them across invocations in the same environment.
- Trim startup paths; avoid heavy dependency calls in static initializers.
- Allocate adequate memory/CPU for startup where billing/runtime links them.
- Use provisioned concurrency/minimum instances when latency requires it and budget allows.
- Evaluate runtimes, JVM tuning, or native compilation via benchmarks.
- Co-locate functions near event sources and datastores to lower network latency.

Never open database connections or run business side effects in static initializers. Execution environments can re-initialize, and multiple instances can spin up concurrently.

### 12.2. Warm Instances Are Not Guaranteed

A prior invocation may leave an environment warm, yet the platform can scale down or recycle it anytime. Avoid scheduled "keep-warm pings" when provider policies or costs advise against them. If strict latency is mandatory, use provisioned/minimum capacity with explicit SLAs.

## 13. Concurrency, Scaling, and Backpressure

FaaS can spin up execution environments rapidly during event bursts. While convenient, this can cause:
- Database connection storms.
- External API rate-limit errors.
- Broker partition pressure.
- Cache stampedes.
- Cost spikes.
- Downstream overload.

For instance, 1,000 messages released simultaneously from a queue can spawn hundreds of function instances. If each opens a pool of 10 DB connections, the database faces thousands of new connections.

Safeguards:
- Account/reserved concurrency or per-function concurrency caps.
- Queue-based buffering.
- Maximum batch sizes and controlled parallelism.
- Connection reuse with small pools per execution environment.
- Database proxies/poolers.
- Per-tenant and per-dependency rate limits.
- Consumer backpressure.
- Alarms on concurrent executions, throttles, and downstream pool utilization.

**Fast compute scaling does not mean dependencies scale as fast.** Set concurrency limits based on downstream capacity, not peak function concurrency.

### 13.1. Queue Depth and Oldest Message Age

Queue depth shows how many messages await processing; oldest message age shows how long the oldest item has been delayed. Both metrics are essential. A queue with 10,000 messages processed at 20,000/s recovers quickly; a queue with 50 messages waiting 2 hours may breach SLAs.

## 14. Serverless and Database Connections

Function scale-out multiplies execution environments; large pools per environment quickly exhaust DB connections. 500 concurrent invocations each holding a max pool of 10 can open up to 5,000 connections.

Solutions:
- Keep pool sizes small, matched to per-environment concurrency.
- Reuse clients/connections within environments when supported.
- Use compatible managed database proxies or connection poolers.
- Cap function concurrency.
- Configure connection acquisition timeouts.
- Avoid long-running transactions.
- Evaluate serverless/autoscaling databases while still checking max connections, warm-up, and cost.
- Monitor connection counts, wait times, DB CPU, and transaction ages.

Never store connections globally assuming environments live forever. Handle stale connections with safe reconnects. Avoid opening and tearing down pools on every single invocation if handshake overhead hurts latency; align lifecycle with provider behavior.

## 15. Serverless Java: Runtimes and Frameworks

Java works well when teams already have JVM codebases, libraries, and domain logic. Evaluate:
- Supported JDK/runtime versions on the provider.
- Handler interfaces and event models.
- Packaging formats (JAR, ZIP, container image).
- Startup and class loading.
- Reflection/dynamic proxies if compiling native images.
- Dependency injection frameworks.
- JDBC drivers and connection pooling.
- Threading models and async APIs.
- Observability agent/instrumentation compatibility.

### 15.1. Illustrative Java Handler

Function-style handler example:

~~~java
public class OrderNotificationHandler
        implements RequestHandler<OrderCreatedEvent, HandlerResult> {

    private final NotificationService notificationService =
        new NotificationService();

    @Override
    public HandlerResult handleRequest(
            OrderCreatedEvent event,
            Context context) {

        validate(event);

        notificationService.sendOrderConfirmation(event);

        return new HandlerResult(
            event.eventId(),
            "PROCESSED"
        );
    }

    private void validate(OrderCreatedEvent event) {
        if (event == null || event.eventId() == null) {
            throw new IllegalArgumentException("Invalid event");
        }
    }
}
~~~

This illustrates a common handler interface style rather than portable code across all providers. Packages/imports, DTO serialization, dependency injection, and result types depend on the runtime adapter. In production, avoid instantiating complex services manually inside handlers if DI/testing is needed; use runtime-appropriate constructors/factories, and ensure notifications are idempotent.

### 15.2. Reusing Dependencies and Lifecycle

Objects safe to initialize once per execution environment:
- Immutable JSON mappers.
- HTTP clients.
- SDK clients.
- Connection managers.
- Validated configuration.

These objects must be thread-safe if the environment executes concurrent invocations in one process. Never store request-specific mutable state in global fields. Even if a platform runs one invocation per environment today, do not rely on that as a permanent guarantee.

### 15.3. JVM Startup and Memory

Higher memory allocations may grant more CPU on some platforms, speeding up startup and execution at a higher per-ms cost. Measure cold starts, warm duration, peak memory, GC, class loading, and dependency initialization. Do not raise memory purely to speed up execution if the workload is network-bound.

## 16. Integrating Serverless with Spring Boot

Spring Boot can run inside function runtimes via adapters or containers, though application context startup costs require attention. A large Spring MVC app with many beans, JPA, security, and auto-migrations can suffer sizable cold starts.

Approaches:
- Separate module/domain logic from web containers where possible.
- Build thin handlers delegating to application services.
- Never run schema migrations on every execution environment startup.
- Use externalized configuration and secret managers.
- Trim bean initialization; avoid unnecessary startup calls.
- Verify compatibility of Spring Cloud Function or adapters with your Spring Boot version.
- Benchmark JAR/JVM/native options on the real runtime.

### 16.1. Conceptual Function Bean Example

~~~java
@Bean
Function<OrderCreatedEvent, NotificationResult> notifyOrder() {
    return event -> notificationService().send(event);
}
~~~

This is conceptual and omits bean definitions and full wiring. Function discovery syntax depends on Spring Cloud Function and deployment adapters. Adding a `Function` bean alone does not guarantee portability across all FaaS providers.

### 16.2. Avoid Turning Functions into New Monoliths

If a single handler handles 20 event types and 15 dependencies, it becomes a shared bottleneck that is hard to scale and deploy independently. Split by capability or event family when boundaries are clear, without creating a separate function for every tiny method. Catalogs, ownership, permissions, and observability must track all handlers.

## 17. Serverless and Microservices: Communication Patterns

Three common integration patterns:

**Synchronous HTTP:** API Gateway → function → service/database. Fits short operations needing immediate responses. Requires timeouts, authentication, rate limits, and deadlines.

**Asynchronous event/queue:** service publishes event → bus/queue → function. Fits deferred work needing retries, DLQs, idempotency, and lag monitoring.

**Workflow orchestration:** state machines coordinate multi-step flows, timeouts, retries, branches, compensation, and callbacks. Fits processes larger than a single handler.

Do not invoke functions over HTTP just because demos look simple when message/event semantics fit better. Conversely, do not make every API event-driven when clients need synchronous results and immediate validation.

### 17.1. Contracts Between Services and Functions

Define:
- Who owns the event/API schema?
- Which side effects is the function permitted to execute?
- Are timeouts and retries managed by the caller or trigger platform?
- Who handles duplicates and out-of-order events?
- How is version compatibility maintained?
- Who owns the DLQ?
- How are traces linked from the originating request through the function and downstream?
- Where do data classification and tenant scope apply?

## 18. Workflow Orchestration and Sagas

A single function fits one bounded step. A workflow fits multi-step coordination:

~~~mermaid
flowchart TD
    A[Order accepted] --> B[Reserve inventory]
    B --> C{Reserved?}
    C -- No --> F[Mark order rejected]
    C -- Yes --> D[Authorize payment]
    D --> E{Authorized?}
    E -- Yes --> G[Confirm order]
    E -- No --> H[Release inventory]
    H --> I[Mark payment failed]
    G --> J[Publish OrderConfirmed]
~~~

This diagram illustrates a simple saga. A workflow service can manage state and retries, yet each step still requires idempotency, timeouts, and compensation. Compensation is not a physical rollback of every side effect; for instance, refunding a payment is a new transaction that can fail and require reconciliation.

### 18.1. Choosing Orchestration vs. Choreography

- **Orchestration:** a workflow/state machine coordinates ordering, timeouts, and branches. Easier end-to-end visibility, at the cost of an added orchestrator and state.
- **Choreography:** services react to one another's events. Removes the central coordinator, yet distributes flows, complicates tracing, and risks dependency cycles.

They can be combined: orchestration for core/long-running transactions, event choreography for notifications and projections. Choose by complexity and audit requirements.

## 19. Security and Least Privilege for Functions

Each function should have its own workload identity or role scoped strictly to its responsibilities:
- Notification function reads only data needed to send and calls the notification provider.
- Image function reads only from allowed input paths and writes to an output prefix.
- Report function reads only authorized datasets and writes exports with retention.
- Never share a single admin role across all functions.

Enforce:
- Least-privilege IAM per resource/action.
- Secret managers, rotation, and access audits.
- TLS for service-to-service traffic.
- Network egress controls where applicable.
- Input and schema validation.
- SSRF and redirect-abuse protections.
- Never log secrets, tokens, or unnecessary PII.
- Separate dev/test/prod identities.
- Protect event buses and function invocation permissions.
- Audit dependencies/packages and supply chains.

### 19.1. Event Source Permissions

Do not protect only HTTP endpoints. A function triggered by a queue/topic needs policies specifying which principals may publish and subscribe. If an arbitrary principal can inject a forged `PaymentAuthorized` event, consumers may trigger fraudulent side effects.

### 19.2. Tenant Isolation

In multi-tenant SaaS:
- `tenantId` must originate from a trusted identity or event producer.
- All queries must scope explicitly to the tenant.
- Cache keys and object paths include appropriate tenant scopes.
- Function roles carry no broader privileges than required.
- Logs/traces never leak cross-tenant data.
- DLQs and replay tools enforce access controls.
- Per-tenant concurrency/rate limits mitigate noisy neighbors.

Never trust a raw `tenantId` field in JSON without verifying the sender's identity.

## 20. Networking and Private Dependencies

Functions may run in public networks or private VPCs depending on the provider. When accessing private databases or APIs:
- Plan subnets, routes, security groups, and network policies.
- Account for NAT/egress mechanics and costs.
- Verify DNS and private endpoints.
- Manage IP exhaustion during scale-out.
- Use connection proxies/poolers.
- Avoid granting functions blanket access to the entire private network.
- Measure cold-start and latency impact of VPC/network interface attachment on your platform.

Placing a function inside a private network does not automatically make it secure. IAM, egress controls, secrets management, and application-layer authorization remain mandatory.

## 21. Observability for Serverless

Each invocation should capture:
- Function/service name and version.
- Invocation/request ID.
- Trigger/source.
- Correlation/trace ID.
- Duration and cold-start indicator if available.
- Outcome/error classification.
- Retry attempt and delivery count.
- Memory/CPU utilization if provided by platform.
- Tenant ID in controlled, permitted form.
- Downstream dependency spans.

### 21.1. Core Metrics

| Metric | Question Answered |
| --- | --- |
| Invocation count | How often is the workload running? |
| Success/error/throttle count | Are errors or concurrency throttles occurring? |
| Duration p50/p95/p99 | How long does the function take? |
| Cold start count/duration | Is startup impacting latency? |
| Concurrent executions | Are we nearing dependency capacity? |
| Queue depth/oldest age | Is a backlog building up? |
| Retry/DLQ count | Which events are failing processing? |
| Downstream latency | Is slowness inside the function or a dependency? |
| Memory utilization | Are invocations nearing memory limits/OOM? |
| Cost per invocation/business operation | What is the unit cost per unit of value? |

Do not attach high-cardinality fields like `eventId`, `orderId`, or `userId` to metric labels. Use access-controlled, sampled logs/traces to investigate individual invocations.

### 21.2. Trace Propagation

Propagate trace context across:
- API Gateway → function.
- Producer service → event envelope.
- Event bus → consumer function.
- Function → downstream API.
- Workflow step → next function.

Replayed events may carry old trace IDs; start a fresh span while retaining `correlationId`/`causationId` to link back to the original flow. Never treat message timestamps as processing time.

### 21.3. Business Metrics

Invocation success does not guarantee business success. Track:
- Order confirmation rate.
- Notification delivery success rate.
- Processed and ready file rate.
- Operations stuck in pending states past deadlines.
- Time from event emission to business outcome.
- Transactions requiring reconciliation.

## 22. Costs and Calculating TCO

Serverless billing typically comprises:
- Invocation count.
- Execution duration.
- Memory/CPU allocation.
- Provisioned/minimum concurrency.
- API Gateway requests.
- Event bus/queue operations.
- Log/trace ingestion and retention.
- Network egress/NAT.
- Datastore connections and I/O.
- Retries, failed invocations, DLQ/redrive.
- KMS/secret access and auxiliary services.

Simple example:
- 2 million invocations/month.
- 300 ms average duration per invocation.
- 512 MB memory allocation.
- Some invocations incur cold starts and retries.
- Beyond compute: queues, logs, gateway, and databases.

You cannot determine total cost from `2 million × 300 ms` alone. Check current provider pricing, region rates, free tiers/discounts, memory billing granularity, provisioned capacity, and network charges. Pricing varies across providers and over time; model costs using real usage telemetry.

### 22.1. Hidden Costs

- Excessive debug logging inflating ingestion/storage bills.
- Retries multiplying invocation counts.
- High function concurrency forcing database upgrades.
- NAT/egress and cross-region data transfers.
- Provisioned concurrency purchased to mitigate cold starts.
- DLQs and post-incident replays.
- Engineering effort building provider-specific adapters.
- Cost spikes from event loops or recursive triggers.

Set budgets and alerts per function, service, environment, and tenant tier. Where providers support cost allocation tags, enforce standard tagging policies such as `serviceId`, `team`, and `environment`.

## 23. Vendor Lock-In and Portability

Serverless often couples tightly to a provider's event models, IAM, workflows, database APIs, and deployment packaging. Portability has multiple levels:
- **Code portability:** Java/Python business logic can be reused.
- **Runtime portability:** handlers/runtimes can run on multiple platforms.
- **Trigger portability:** event sources, retries, and ACK semantics vary.
- **Infrastructure portability:** IAM, networking, monitoring, workflows, and data services differ substantially.
- **Operational portability:** runbooks, cost models, and failure behaviors differ.

Ways to reduce coupling:
- Keep domain logic independent of provider SDKs where practical.
- Standardize event envelopes/schemas.
- Wrap cloud-specific triggers in adapters.
- Define interfaces for clocks, identity, storage, and messaging.
- Structure Infrastructure as Code with clear modules/contracts.
- Maintain data export and provider exit plans.
- Avoid abstracting every difference away to the point of losing valuable managed capabilities.

Portability carries a cost. If an organization operates on a single provider with no migration plans, native integration may be acceptable after evaluating risks and ensuring data export/DR strategies.

## 24. Local Development and Testing

Functions are hard to test if logic is tightly coupled to runtime event objects. Separate:
- Domain/application logic.
- Event adapters.
- Provider trigger adapters.
- Persistence/messaging adapters.
- Configuration.
- Observability wrappers.

### 24.1. Test Layers

1. **Unit tests:** business logic, validation, idempotency decisions.
2. **Handler tests:** event mapping, status/ACK, error classification.
3. **Contract tests:** event schema/API compatibility.
4. **Integration tests:** databases, queues, object storage, or compatible emulators/containers.
5. **Platform integration tests:** permissions, triggers, timeouts, retries, DLQs, and networking.
6. **Load tests:** bursts, concurrency, cold/warm duration, downstream capacity.
7. **Failure tests:** duplicate events, poison messages, dependency timeouts, function timeouts, partial batches.
8. **Security tests:** forged events, cross-tenant access, SSRF, over-privileged IAM.

Local emulators do not always reproduce real cloud retries, concurrency, IAM, or cold starts accurately. Run controlled cloud-environment integration tests for critical behaviors.

### 24.2. Testing Idempotency

Test delivering the same `eventId` twice and concurrently across multiple workers. Verify only one business effect is recorded. Test crashing after calling an external provider but before saving local results; verify reconciliation or provider idempotency keys resolve the indeterminate state.

### 24.3. Testing Timeouts and Cancellation

Simulate slow dependencies, slow response streams, pool exhaustion, and caller cancellations. Verify the function halts within its deadline, releases resources, and retried events do not cause duplicate side effects.

## 25. Deployment and Versioning

Function deployments require:
- Immutable artifacts (digest/version).
- Environment-specific configuration.
- Version/alias-scoped IAM permissions where supported.
- Canary/traffic shifting.
- Rollback strategies.
- Event schema compatibility.
- Trigger mappings and permissions.
- Concurrency/reserved capacity settings.
- Logs/metrics/alarms.
- IaC and auditing.

### 25.1. Function Versions and Aliases

Some providers let you publish immutable versions and shift traffic via aliases/stages. Rollout sequence:
1. Build and test the new version.
2. Publish the artifact/version.
3. Configure alias/canary weights.
4. Shift a fraction of traffic.
5. Monitor errors, duration, cold starts, and business metrics.
6. Ramp traffic up or roll back the alias.

For event source mappings, verify how the platform routes events during rollouts; do not assume HTTP canary mechanics behave identically for queue consumers.

### 25.2. Schema and Code Rollouts

Producers may emit new event versions while older functions are still running. Follow:
- Deploy compatible consumers first.
- Add fields additively.
- Provide sensible defaults and validation.
- Switch producers only after consumers are ready.
- Remove old fields only after all old consumers retire.
- Monitor unknown event types/versions and DLQs.

## 26. Serverless Failure Modes and Responses

| Failure | Common Cause | Mitigation / Response |
| --- | --- | --- |
| Rising cold starts | Scale-out, large packages, VPC startup | Measure cold starts, trim startup, use provisioned capacity if needed |
| Throttling | Exceeding concurrency/account quotas | Queue buffering, producer rate limits, quota increases |
| DB connection exhaustion | Oversized pools per environment | Shrink pools, add proxies, cap concurrency |
| Timeouts | Slow dependencies or oversized workloads | Set deadlines, split steps, use async workflows |
| Retry storms | Multiple layers retrying simultaneously | Retry budgets, backoff, jitter, circuit breakers |
| Duplicate side effects | At-least-once delivery | Durable idempotency and reconciliation |
| Poison messages | Bad payloads/schemas or bugs | DLQ/quarantine and controlled redrive |
| Event loops | Function triggers itself or cycles | Filters, guards, idempotency, recursion limits |
| Cost spikes | Bursts, retries, log volume | Budgets/alerts, quotas, log sampling |
| Unavailable secrets | IAM/KMS/network outages | Runbooks, safe fallbacks, permission audits |
| Provider outages | Regional/control-plane issues | Multi-region/DR or degraded modes |
| Data inconsistency | Out-of-order/partial side effects | Versions, state machines, reconciliation |

### 26.1. Infinite Event Loops

A function writing an object into the same bucket that triggers it can create an infinite loop. Prevent with:
- Separate input and output prefixes.
- Event filters on object type/path.
- Metadata markers and event versions.
- Idempotency.
- Invocation/cost alarms.
- Recursive trigger guards.

### 26.2. Function Timeout After Side Effects

If a function successfully charges a payment and then times out before persisting state, retries can double-charge. Use provider idempotency, transaction state, operation IDs, and reconciliation. Never infer whether an external side effect occurred solely from function execution status.

## 27. Disaster Recovery and Availability for Serverless

Serverless reduces compute operations yet does not automatically deliver full-system DR. Verify:
- Can function source/artifacts deploy to another region?
- Are IaC and configurations replicated out-of-region?
- Can secrets and encryption keys be accessed/recovered?
- Do event buses/queues support replication or replay?
- Do databases have backups/PITR compliant with data residency?
- Is the DLQ in the same failure domain?
- Are API gateways, custom domains, certificates, and DNS planned?
- Are provider quotas sufficient in the failover region?
- Do external non-cloud dependencies accept traffic from the failover region?
- Are function URLs, event source mappings, and IAM permissions recreated?

### 27.1. RTO/RPO for Event-Driven Processing

RTO should measure until functions actively receive and process events per business SLOs—not merely when deployment status turns Active. RPO must account for published/acked events, queue retention, stream checkpoints, and database commits.

If a regional event bus fails, unreplicated messages may be lost. If queues retain messages while consumer functions are not yet deployed in the backup region, data survives yet processing stalls. Test the entire flow end-to-end.

### 27.2. Multi-Region and Data Consistency

Multi-region compute is simpler for functions than for stateful systems, yet databases, queues, object storage, and external side effects remain hard. Address:
- Single write authority.
- Preventing two regions from processing the same business event without deduplication.
- Globally unique idempotency keys where needed.
- Tenant/data partitioning if required.
- Replication lag and recovery points.
- Routing and event-source failover configuration.
- Quotas, secrets, IAM, and observability in the backup region.

## 28. Lifecycle Governance and Ownership

Every function remains an owned architectural component with clear accountability:
- Business capability and service/domain owner.
- Repository, artifact, and deployment pipeline.
- Triggers/sources and producers.
- Consumers/targets and dependencies.
- IAM roles and secret references.
- Timeouts, memory, and concurrency settings.
- Dashboards, alerts, and runbooks.
- Data classification, retention, and region.
- Cost budgets and quotas.
- Lifecycle/deprecation status.

Do not allow hundreds of orphaned functions to accumulate merely because they are fast to create. Service catalogs must link functions to owning capability services, on-call rotations, and dependent resources. A function can be a catalog component or a workload under a service depending on deployment/operational independence.

## 29. End-to-End Example: Product Image Processing

A container-based catalog system accepts product details. Original images upload to object storage. Upload events trigger a Java function:
1. Verify event source and object ownership.
2. Read object version and tenant scope.
3. Validate MIME/content type and size.
4. Read the image and generate thumbnails/previews.
5. Write outputs to a derived prefix.
6. Record processing-state metadata.
7. Emit `ImageProcessed`.
8. Catalog read model updates thumbnail URLs.

### 29.1. Failure Handling Design

- Duplicate events: unique processing key per object version.
- Corrupt files: record `REJECTED` status and safely route metadata to DLQ/quarantine.
- Storage timeouts: retry with backoff.
- Approaching function timeout: never mark partial outputs complete; keep outputs versioned/atomic per storage capabilities.
- Catalog update failures: outbox/retry events so consumers reprocess.
- Object deleted mid-processing: verify version/ETag before publishing results.
- Tenant exceeds quota: throttle or reject with error codes and audit logs.

### 29.2. When Is a Container Worker Needed?

If images/videos are huge, encoding runs long, or GPUs/native libraries are required, functions may hit runtime/memory limits. Use a queue to dispatch jobs to container workers or managed media services. A function can still perform quick validation and dispatch.

## 30. End-to-End Example: Post-Order Notification

`order-service` commits an order and an `OrderConfirmed` outbox event. The relay publishes the event. The notification function:
- Validates schema and tenant.
- Looks up valid templates/configuration.
- Checks notification idempotency.
- Calls the email provider with timeouts and provider idempotency if supported.
- Records delivery outcome.
- Retries transient errors per policy.
- Sends permanent failures to a DLQ or actionable error state.
- Exposes business metrics for delivery success and age.

Never send emails before the order reaches an eligible business state. If the provider times out, the outcome is unknown; query the provider or retry with an idempotency key to prevent duplicate emails.

## 31. Example: Serverless REST Webhook

A webhook endpoint receives notifications from a payment provider:
1. API Gateway/HTTP adapter enforces request size and rate limits.
2. Verify signature and timestamp per provider spec.
3. Check replay protection and event ID.
4. Durably persist the event to a database/queue.
5. Return `2xx` after durable acceptance succeeds.
6. Workers/functions process business logic asynchronously.
7. Reconcile payment status if events arrive late or out of order.

Do not hold an HTTP webhook open across full order reconciliation when the provider expects fast ACKs. Conversely, never ACK before durably saving the event, or crashes will silently lose notifications.

## 32. Pre-Production Review Checklist

### Architecture and Triggers
- [ ] Capability has clear boundaries and an owner.
- [ ] Appropriate trigger selected: HTTP, queue, object, schedule, or stream.
- [ ] Event/API schemas and version compatibility defined.
- [ ] Sync/async behavior specified.
- [ ] Provider-specific dependencies and lock-in assessed.

### Runtime and Limits
- [ ] Supported runtime/version and packaging verified.
- [ ] Function timeouts/deadlines and dependency timeouts configured.
- [ ] Memory/CPU and maximum execution duration validated.
- [ ] Concurrency limits/reserved capacity configured.
- [ ] Cold starts benchmarked against latency requirements.
- [ ] DB connections/pooling sized for scale-out.
- [ ] Long-running work broken into workflows/steps.

### Correctness and Durability
- [ ] Handler is idempotent.
- [ ] Duplicate/out-of-order events handled.
- [ ] Retries/backoff/jitter and retry budgets configured.
- [ ] DLQ, alerts, and redrive runbook ready.
- [ ] External side effects have reconciliation.
- [ ] Durable state does not depend on local memory/filesystem.
- [ ] Cancellations/timeouts do not corrupt transaction states.

### Security
- [ ] Least-privilege IAM applied.
- [ ] Event source permissions verified.
- [ ] Secrets stored in a secret manager.
- [ ] Tenant scope and resource ownership enforced.
- [ ] Input/SSRF/redirect controls implemented.
- [ ] Logs/traces redacted.
- [ ] Network egress/private access configured properly.

### Operations and Cost
- [ ] Dashboards, metrics, traces, and alerts active.
- [ ] Cost budgets and anomaly alerts configured.
- [ ] Downstream capacity and concurrency caps aligned.
- [ ] CI/CD, artifact digests, and rollbacks tested.
- [ ] DR/backup/replay strategies documented.
- [ ] Runbooks and owner/on-call rotation assigned.
- [ ] Load, failure, and platform integration tests executed.

## 33. Practice Exercise

An e-commerce system runs Java microservices on Kubernetes. The team wants to move three capabilities to serverless:
- Generating thumbnails after image uploads.
- Sending emails when orders are confirmed.
- Aggregating daily revenue reports nightly.

Current issues:
- Workers stay running continuously while mostly idle.
- Some events are processed twice.
- The database enforces connection limits.
- The email provider occasionally times out even after sending.
- Reports sometimes run longer than 20 minutes.
- The team lacks per-capability cost dashboards.

**Task A — Architecture Selection:** decide which capabilities fit FaaS, workflows, queues, or container workers. Explain using duration, burstiness, dependencies, and TCO.

**Task B — Event Contracts:** design envelopes for `ImageUploaded`, `OrderConfirmed`, and `ReportRequested` including `eventId`, `schemaVersion`, `tenantId`, aggregate/version, and correlation.

**Task C — Idempotency:** design durable deduplication for each event; handle email provider timeouts after side effects.

**Task D — Timeouts and Concurrency:** set per-function deadlines, cap concurrency per database and provider limits, and handle the long-running report job.

**Task E — Failure Handling:** classify transient/permanent/unknown errors; configure retries, DLQs, redrive, and reconciliation.

**Task F — Security:** design IAM roles, object paths/tenant scopes, event producer authorization, and secret access.

**Task G — Observability/Cost:** pick metrics for duration, cold starts, throttling, queue age, business success, and cost per operation.

**Task H — DR:** describe recovering functions, queues, databases, secrets, API routing, and event replay if a region goes down.

A strong solution demonstrates how serverless lowers operational load or cost for each capability without sacrificing correctness, observability, or failure control.

## 34. Self-Check Questions

1. Does serverless mean there are no servers?
2. How does FaaS differ from a managed database or event bus?
3. Why shouldn't every microservice be converted into functions?
4. Which workloads typically fit FaaS well?
5. What steps make up a cold start, and what influences it?
6. Why are warm execution environments unsuitable for durable state?
7. How can at-least-once delivery cause duplicate side effects?
8. Where should idempotency keys be stored, and for how long?
9. How do retries and DLQs differ?
10. Why can rapid function scale-out exhaust database connections?
11. Which component's capacity should govern concurrency limits?
12. Does a function timeout prove an external provider did not process a request?
13. When should a workflow be used instead of one long function?
14. What are the pros/cons of serverless containers vs. FaaS?
15. How is trace context propagated across an event bus?
16. Which metrics reflect business outcomes rather than invocation success?
17. What cost components exist in serverless beyond compute?
18. How does vendor lock-in appear across triggers, IAM, workflows, and observability?
19. Why do functions need owners, runbooks, and lifecycles in a service catalog?
20. Which components beyond function code must serverless DR recover?

## 35. Key Takeaways

- **Serverless is an operational model for compute and managed services**, not a server-free system.
- **FaaS fits short, event-driven, or bursty capabilities** when runtime, concurrency, and timeout constraints align.
- A system can combine Kubernetes/containers, managed data services, queues, workflows, and functions—choose per capability.
- Functions must treat execution environments as ephemeral, never storing sole business state in memory or local filesystems.
- **At-least-once delivery demands idempotency**; retries, duplicates, and unknown side effects require explicit handling.
- Rapid concurrency scale-out can overwhelm databases and providers; apply queues, rate limits, connection pools, backpressure, and concurrency caps.
- Cold starts, execution duration, memory, timeouts, and costs must be benchmarked on the actual runtime.
- Security relies on least privilege, event-source verification, tenant scoping, secrets management, and egress controls.
- Observability must measure both invocations and business outcomes, queue age, retries, DLQs, cold starts, and cost.
- Serverless does not automatically solve DR, data consistency, or vendor lock-in; those responsibilities stay with the overall architecture and capability owners.
