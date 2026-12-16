# Micrometer, Tracing, and Structured Logging in Spring Boot

## 1. Why observe a Slack notification system?

A Slack sending system can encounter many different states: notifications sitting in the queue too long, workers failing to obtain credentials, rate limiters delaying requests, Slack returning HTTP 429, APIs returning ok=false, requests timing out after being sent, or messages being accepted by Slack before the application persists the result. Looking only at logs from individual services makes it hard to determine where an issue started and how many notifications are affected.

Observability answers three groups of questions:

- **Metrics:** how is the system performing? Is the queue growing or shrinking, how many sends succeeded, how many retries occurred, and what is the latency?
- **Traces:** which components did a notification pass through, where was time spent, and which request caused the delay?
- **Logs:** which specific event occurred, for which notification/attempt, with which Slack error, and handled by which worker?

In the SUPPORT_NOTIFICATION_SLACK module, a Java/Spring application uses Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit to deliver notifications to the right channel or thread. Metrics, tracing, and structured logging must be designed around the notification lifecycle, destination resolver, rate limiter, transport adapter, and delivery tracker. The goal is rapid investigation without leaking tokens, webhook URLs, or private content, and without creating excessive cardinality.

## 2. Three complementary signals

Metrics, traces, and logs address different questions:

| Signal | Observation unit | Example question | When useful |
| --- | --- | --- | --- |
| Metrics | Aggregated over time | Is the 429 rate rising? Is the queue backing up? | Trend detection, dashboards, and alerting. |
| Traces | A single execution or related flow | At which step did this notification spend 8 seconds? | Finding bottlenecks across services/workers. |
| Structured logs | A contextualized event | For which attempt did Slack return missing_scope? | Detailed investigation and operational auditing. |

Do not rely on just one signal. Metrics can show rising error rates without naming which specific notification failed. Traces show spans yet do not replace durable audit records. Logs carry details, yet without consistent fields they are hard to query and aggregate.

For example: a dashboard shows slack.notification.send p95 latency climbing. A trace reveals the time was spent in the rate limiter rather than the HTTP call. The matching log records deferred with retry_at and reason rate_limited. Together, the three signals tell a verifiable story.

## 3. Observability components in Spring Boot

With Spring Boot 3.x, the Micrometer ecosystem typically includes:

- **Micrometer Observation:** a unified API to instrument an operation; can generate both metrics and tracing from the same observation when corresponding handlers are configured.
- **Micrometer Metrics:** MeterRegistry, Counter, Timer, Gauge, DistributionSummary, and other meters.
- **Micrometer Tracing:** an abstraction for spans and trace context; can use the OpenTelemetry bridge.
- **Spring Boot Actuator:** health, metrics, and operational endpoints.
- **Micrometer registry/exporter:** pushes or exposes metrics for Prometheus and corresponding monitoring systems.
- **Logging framework:** SLF4J API with Logback commonly used in Spring Boot; structured encoders/formats make logs queryable by field.

There is no need to hand-instrument every method. Start with key business boundaries: receiving notifications, enqueueing, claiming, resolving destinations, waiting on rate limits, calling Slack, handling responses, and updating delivery state.

## 4. Declaring dependencies and basic configuration

Gradle example for a Spring Boot application using Prometheus and OpenTelemetry tracing:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-registry-prometheus")

    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    implementation("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

Versions should be managed by your project's Spring Boot dependency management/BOM; avoid manually pinning Micrometer or OpenTelemetry versions incompatible with your Spring Boot release.

Illustrative configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  tracing:
    sampling:
      probability: 0.10

logging:
  structured:
    format:
      console: ecs
~~~

Structured logging is built into Spring Boot 3.4 and later. For older versions, use a Logback-compatible JSON encoder such as Logstash Logback Encoder with equivalent field and redaction configuration.

Sampling at 0.10 is merely an example of 10% trace sampling; choose a rate based on load, cost, and investigation needs. Do not expose all Actuator endpoints to the public network. Prometheus and operational endpoints belong on a management network or behind authentication/authorization.

## 5. Naming metrics around business semantics

Metric names should describe what is being measured, follow a consistent convention, and not depend on a specific notification. Examples:

- slack.notifications.created
- slack.notifications.enqueued
- slack.notifications.accepted
- slack.notifications.failed
- slack.notifications.deferred
- slack.notification.send
- slack.notification.queue.depth
- slack.notification.queue.age
- slack.notification.retry
- slack.notification.rate_limited

Exact names may vary per organizational standards, yet they must distinguish business milestones. Specifically, **Slack accepting a request** does not mean recipients read the message. When chat.postMessage returns ok=true or an Incoming Webhook returns a success response, metrics should describe it as accepted/sent per internal definition, never naming it misleadingly as user_delivered or read.

For counters, metrics systems often append _total automatically upon Prometheus export. Use consistent names and avoid creating two separate meters simply because one side added a _total suffix.

## 6. Key metrics for a Slack sender

| Metric | Type | Meaning |
| --- | --- | --- |
| slack.notifications.created | Counter | Notifications created. |
| slack.notifications.enqueued | Counter | Notifications persisted into the durable queue. |
| slack.notifications.accepted | Counter | Times Slack confirmed message acceptance per transport response. |
| slack.notifications.failed | Counter | Notifications ending in an error state per internal classification. |
| slack.notifications.deferred | Counter | Deferrals due to rate limits or retry schedules. |
| slack.notification.send | Timer | Time to call transport and receive a response. |
| slack.notification.queue.age | Timer/distribution | Age of a notification from enqueue until claim/dispatch. |
| slack.notification.retry | Counter | Attempts scheduled for retry. |
| slack.notification.rate_limited | Counter | HTTP 429 responses or rate-limit signals. |
| slack.notification.in_flight | Gauge | Dispatches currently executing at measurement time. |
| slack.notification.queue.depth | Gauge | Pending jobs in a controlled queue. |
| slack.interaction.ack | Timer | Time to verify, save to inbox, and ACK an interaction. |

You can add metrics for OAuth refreshes, webhook failures, event callbacks, Socket Mode reconnects, and Block Kit rendering if they are operationally important. Every metric needs a clear definition, unit, owner, and action when thresholds are breached.

## 7. Keeping metric labels low-cardinality

Labels/tags enable grouped analysis, yet every combination of values creates a time series. Never put IDs that change per notification into tags.

**Typically suitable tags:**

- transport: web_api, incoming_webhook.
- outcome: accepted, failed, deferred, unknown.
- notification_type: alert, job_result, business_update.
- severity: info, warning, error, critical.
- error_category: rate_limited, permission, authentication, timeout, invalid_request.
- method: method name from an allowlist, e.g., chat.postMessage.
- environment: dev, staging, production.

**Do not use as metric tags:**

- notification_id, event_id, attempt_id.
- team_id, channel_id, user_id if workspace/channel/user counts can grow large.
- message_ts, thread_ts, correlation ID.
- Message content, webhook URLs, or tokens.
- Unclassified arbitrary Slack error strings.

Specific IDs belong in controlled logs or traces, not in metric labels. If workspace-level breakdown is needed, use tenant tiers or an approved bounded set of segments rather than creating series per workspace.

## 8. Instrumenting metrics with Micrometer

Counters and timers can be built with MeterRegistry. Example:

~~~java
@Component
public class SlackSendMetrics {
    private final MeterRegistry registry;

    public SlackSendMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordAccepted(String transport, String notificationType) {
        Counter.builder("slack.notifications.accepted")
            .tag("transport", transport)
            .tag("notification_type", notificationType)
            .register(registry)
            .increment();
    }

    public void recordFailure(String transport, String errorCategory) {
        Counter.builder("slack.notifications.failed")
            .tag("transport", transport)
            .tag("error_category", errorCategory)
            .register(registry)
            .increment();
    }

    public void recordSendDuration(
            String transport,
            String outcome,
            Duration duration) {
        Timer.builder("slack.notification.send")
            .tag("transport", transport)
            .tag("outcome", outcome)
            .register(registry)
            .record(duration);
    }
}
~~~

Tag values passed in must come from internal enums or allowlists, never raw arbitrary strings from Slack responses. MeterRegistry caches meters by name and tags; if tags take unbounded values, series counts will grow uncontrollably.

Timers can be configured with histograms/percentiles appropriate for your metrics backend. Percentile histograms let systems like Prometheus compute quantiles across aggregated datasets; client-side percentiles behave differently and cannot always be aggregated across multiple instances.

## 9. Tracking queue depth and notification age

Queue depth shows how much work is waiting; queue age shows how long recipients have been waiting. These two metrics complement each other: a queue can be small yet hold one old stuck notification, or large while workers still drain it quickly.

For durable queues, read numbers from the queue/database or broker rather than counting objects in JVM heap alone. For example:

- queue.depth: notifications currently in waiting states.
- queue.oldest_age: elapsed time since the oldest notification was enqueued.
- queue.claimed: jobs currently leased by workers.
- queue.dead_letter: jobs moved to manual handling.
- queue.expired: notifications whose useful window elapsed before sending.

Gauges reflect values at scrape time. Using a local JVM AtomicInteger reports only one instance's view, not the shared queue total. For distributed queues, pull metrics from the broker or a controlled aggregate query.

## 10. Using Observation to instrument the send flow

Micrometer Observation places an observability boundary around a business operation. When metrics and tracing handlers are configured, a single observation emits the corresponding timer/counter and span.

Example:

~~~java
@Service
public class SlackNotificationDispatcher {
    private final ObservationRegistry observations;
    private final SlackTransport transport;

    public SlackNotificationDispatcher(
            ObservationRegistry observations,
            SlackTransport transport) {
        this.observations = observations;
        this.transport = transport;
    }

    public SlackSendResult send(SlackSendCommand command) {
        return Observation.createNotStarted(
                "slack.notification.send",
                observations)
            .lowCardinalityKeyValue(
                "transport",
                command.transport().metricName())
            .lowCardinalityKeyValue(
                "notification.type",
                command.type().metricName())
            .observe(() -> transport.send(command));
    }
}
~~~

Here metricName() is an internal method returning a bounded set of values. Never pass destination ID, notification ID, or message text as a low-cardinality key. If extra context is needed specifically for traces, use a controlled high-cardinality key that contains no sensitive data.

In practice, wrap meaningful steps with observations: notification.enqueue, notification.dispatch, slack.destination.resolve, slack.rate_limit.wait, and slack.transport.request. Avoid instrumenting every getter or trivial method, which creates excessive spans without aiding investigation.

## 11. Designing traces for the notification lifecycle

A useful trace depicts the main steps:

1. Receive notification creation request.
2. Persist to outbox or enqueue.
3. Worker claims notification.
4. Resolve tenant, installation, and destination.
5. Check rate limit.
6. Render text/Block Kit.
7. Call Slack Web API or Incoming Webhook.
8. Classify response and update delivery state.
9. Schedule retry or reconciliation if needed.

A trace can include child spans such as:

~~~text
notification.dispatch
  ├── destination.resolve
  ├── rate_limit.acquire
  ├── message.render
  ├── slack.web_api.chat_postMessage
  └── delivery.persist_result
~~~

If a notification sits in the queue for minutes or hours, do not keep a single span open for the entire wait. Create a span on enqueue and a new trace/span when a worker processes it; propagate trace context or link producer and consumer spans to trace their relationship. Traces should reflect execution time rather than turning long queue waits into giant spans.

For retries, each attempt should have its own span or child attempt span. Include the notification ID in logs to find all attempts; there is no need to turn that ID into a metric label.

## 12. Propagating trace context across executors and queues

In synchronous flows, Micrometer Observation/Tracing normally manages the current scope. When handing off to an Executor, scheduler, or message broker, ThreadLocal is not automatically guaranteed to cross threads.

For internal executors, you can use Micrometer Context Propagation:

~~~java
@Bean
ContextSnapshotFactory contextSnapshotFactory() {
    return ContextSnapshotFactory.builder().build();
}

@Bean
TaskDecorator contextPropagatingTaskDecorator(
        ContextSnapshotFactory snapshots) {
    return task -> {
        ContextSnapshot snapshot = snapshots.captureAll();
        return snapshot.wrap(task);
    };
}
~~~

Attach the TaskDecorator to the ThreadPoolTaskExecutor configured for workers. Exact APIs may vary by Micrometer Context Propagation version; check the version managed by your Spring Boot BOM.

Across brokers/outboxes, ThreadLocal does not travel with the message. To link traces, persist W3C trace context (traceparent, and tracestate when appropriate) in message metadata without storing secrets or entire context objects. Workers either create a consumer span from that context or start a new span linked to the producer span according to your system's tracing model.

Never treat trace context as an authentication mechanism. Senders must not be allowed to tamper with trace metadata to bypass tenant or permission checks.

## 13. Attributes to include and exclude on spans

Span attributes help filter and understand request paths. Use stable, non-sensitive attributes:

- messaging.system: slack or internal queue name.
- slack.transport: web_api or incoming_webhook.
- slack.method: allowlisted method.
- notification.type: business category.
- notification.severity: normalized severity.
- delivery.attempt: attempt number when needed for investigation.
- delivery.outcome: accepted, failed, deferred, unknown.
- error.category: internal error group.

Avoid putting into spans:

- Bot tokens, user tokens, app-level tokens, or Signing Secrets.
- Incoming Webhook URLs, response_url, or URLs containing secrets.
- Message text, file contents, or full user payloads.
- Emails, phone numbers, customer data, or sensitive details.
- Channel/user/workspace IDs when data policy or cardinality forbids them.

If a destination reference is needed for investigation, use a controlled internal alias, never a credential or URL. Before adding a new attribute, evaluate whether it could leak data or generate too many distinct values.

## 14. Structured logging: logging as fields instead of free-form prose

A structured log is a record with discrete fields so log backends can filter and aggregate. Example:

~~~json
{
  "@timestamp": "2026-12-13T10:15:30.125Z",
  "log.level": "INFO",
  "service.name": "support-notification-slack",
  "event.name": "slack.notification.accepted",
  "notification.id": "ntf-82a1",
  "delivery.attempt": 1,
  "slack.transport": "web_api",
  "slack.method": "chat.postMessage",
  "delivery.outcome": "accepted",
  "duration_ms": 245,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

This is an example schema; IDs and timestamps are illustrative. A log event should include a stable event name, service, environment, timestamp, outcome, and traceable internal IDs.

Fields should be consistent across services and workers. For instance, every log tied to a send should carry notification.id, delivery.attempt, installation.ref, transport, and outcome where relevant. Do not stuff an entire JSON string inside a single text message field, which makes log queries harder.

## 15. Combining MDC with notification ID and trace ID

SLF4J MDC stores log context per thread, making it easy to attach notification_id, attempt_id, or installation_ref automatically to every log within a single execution.

Example:

~~~java
public void process(QueuedNotification notification) {
    try {
        MDC.put("notification_id", notification.id());
        MDC.put("delivery_attempt", Integer.toString(notification.attempt()));

        dispatcher.dispatch(notification);
    } finally {
        MDC.remove("notification_id");
        MDC.remove("delivery_attempt");
    }
}
~~~

Always remove fields in finally. Thread pools reuse threads; failing to clean up MDC causes subsequent notifications' logs to carry the previous notification's ID.

MDC does not automatically propagate across every executor or broker. Use TaskDecorator/Micrometer Context Propagation or explicit metadata passing to restore worker context. Never copy the entire incoming request MDC blindly into background jobs if it might hold sensitive data or unrelated fields.

When Micrometer Tracing is configured properly, trace ID and span ID can be injected into log correlation per Spring Boot/logging configuration. Verify actual output rather than assuming every logging backend adds these two fields automatically.

## 16. Choosing log levels and contents by delivery outcome

Log levels should reflect required attention:

| Level | Example | Usage |
| --- | --- | --- |
| TRACE | Internal renderer details during development. | Do not enable broadly in production; must not include sensitive payloads. |
| DEBUG | Destination alias, rendered block count, transport selection. | Use selectively with redaction. |
| INFO | Notification enqueued, Slack accepted message, job completed. | Normal operational events. |
| WARN | Rate limit, retry scheduled, undetermined send outcome. | May warrant attention, not necessarily a terminal failure. |
| ERROR | Token revoked, unsendable configuration error, or retries exhausted. | Requires owner action. |

Do not log every queue poll at INFO when pollers run continuously. Avoid logging full stack traces repeatedly for an error that may retry thousands of times; record counts, error groups, and sampled/deduplicated logs where appropriate.

For HTTP 429, log error_category=rate_limited, retry_after_seconds, and method. For ok=false, log the normalized Slack error code. For post-dispatch timeouts, log outcome unknown when it is unclear whether Slack received the request; do not reflexively log failed.

## 17. Linking logs, metrics, and traces

Consistent field conventions let you pivot from a dashboard to a specific send:

- Dashboards reveal which metric crossed a threshold.
- Trace exemplars or trace IDs open a representative trace.
- Traces highlight which span was slow or failed.
- Logs sharing the same trace ID and notification ID show attempt/request details.
- Durable delivery records provide final business state and retry history.

Do not rely solely on traces to retain delivery history. Traces have sampling and separate retention; a trace might not be sampled or may expire early. The delivery tracker/outbox is the business source of truth; logs and traces are investigative signals.

You can include trace_id in logs and configure drill-down links from dashboards to your trace backend. If your metrics backend supports exemplars, configure histograms/counters to link to sample traces without turning trace IDs into labels.

## 18. Dashboards and operational alerts

Dashboards should organize into clear views:

**Ingestion health**
- Newly created notifications by type.
- Enqueue success rate.
- Notifications rejected due to validation or missing destination.

**Queue and workers**
- Queue depth and oldest age.
- Claimed/in-flight jobs.
- Worker throughput, retry backlog, and dead-letter counts.

**Slack transport**
- Accepted/failed by transport.
- Send latency p50/p95/p99.
- HTTP 429 counts and total deferred duration.
- Authentication, permission, invalid payload, and timeout errors.

**Delivery quality**
- Notifications in UNKNOWN state.
- Retry exhaustions.
- Notifications expired before sending.
- Discrepancy between created jobs and completed jobs.

Alerts should align with SLOs and concrete actions. For example: oldest queue age exceeds SLA; 429 rate rises over a window; auth error rate increases; UNKNOWN notifications exceed threshold; workers make no progress. Avoid paging on isolated single errors that require no intervention.

## 19. Sampling, retention, and cost

Trace sampling balances investigative capability with storage cost. You can sample normal successful flows at a low rate while keeping more error traces, though tail-based sampling requires collector support and proper configuration. Do not assume setting management.tracing.sampling.probability automatically retains all error traces.

Metrics are typically retained longer than detailed traces to track trends. Logs may have separate retention by data classification and audit requirements. Define:

- Retention periods for metrics, traces, application logs, and audit records.
- Role-based and tenant-based access controls.
- Policies for deleting or masking personal data.
- Cost impact of increasing histogram buckets or span counts.
- Sampling rates for normal requests, errors, and special flows.
- Retention of security/audit evidence per policy.

Never raise sampling to 100% indefinitely during an incident investigation; set a time window and owner for configuration changes.

## 20. Health checks and securing Actuator

Health endpoints tell the platform whether the application is alive and ready to accept work. For a Slack sender, distinguish:

- **Liveness:** process is alive; should not fail simply because Slack has a temporary outage when restarting will not fix it.
- **Readiness:** instance can accept new work; may depend on queue/database/credential store per policy.
- **Dependency health:** connectivity status to database, broker, secret manager, or tracing exporter.

Do not call the Slack API continuously inside health checks. A Slack outage does not necessarily mean the application needs to restart. Use dedicated metrics and alerts to signal Slack dependency degradation.

Actuator endpoints can expose environment details, metrics, and configuration. Expose only necessary endpoints, restrict to management networks, enforce authentication/authorization, and never expose env, configprops, beans, or heapdump publicly. Keep secrets and sensitive URLs out of health details.

## 21. Testing observability

Observability should be tested as part of application behavior:

- Metrics tests: a successful send increments the counter once; 429 increments the rate-limit counter; retries and failures use distinct outcomes.
- Cardinality tests: tags accept only enums/allowlists; no notification IDs or channel IDs appear in meter tags.
- Timer tests: measures exact transport send time, excluding queue wait when the metric defines send duration separately.
- Observation tests: dispatch operations create observations/spans with expected names and attributes.
- Trace propagation tests: context propagates across executors; trace context travels in queue metadata if required by design.
- MDC tests: notification ID is attached to logs and cleared when the task finishes.
- Redaction tests: bot tokens, webhook URLs, Signing Secrets, and sensitive message payloads never appear in logs/traces.
- Actuator tests: only permitted endpoints are reachable from authorized networks/roles.
- Failure tests: temporary outages of the tracing exporter or metrics backend do not stop the sender from delivering when observability is designed as best-effort.

Do not make the observability system a hard runtime dependency on the delivery path unless explicitly required. Failures emitting traces must not fail notifications; log/metric exports should be buffered and resource-bounded.

## 22. Production rollout checklist

- [ ] Metrics defined for queue, dispatch, accepted, failure, retry, and rate limits.
- [ ] Metric tags are low-cardinality and use only normalized values.
- [ ] No tokens, channel IDs, or notification IDs appear as metric labels.
- [ ] Observations/spans wrap key business boundaries.
- [ ] Trace context propagates across executors and queues as designed.
- [ ] Spans are never held open across long queue waits.
- [ ] Structured logs use consistent fields and include trace/correlation IDs where appropriate.
- [ ] MDC is cleared in finally and propagated across async boundaries in a controlled way.
- [ ] Logs/traces contain no tokens, webhook URLs, Signing Secrets, or sensitive content.
- [ ] Dashboards show queue age, latency, 429s, errors, and UNKNOWN state.
- [ ] Alerts link to SLOs, owners, and runbook actions.
- [ ] Sampling and retention fit budgets and audit requirements.
- [ ] Actuator endpoints have restricted access.
- [ ] Observability backend outages do not halt the sender.
- [ ] Tests cover metrics, tracing, context propagation, MDC, and redaction.

## 23. Key principles to remember

Micrometer Metrics show how the system is behaving; Micrometer Observation and Tracing reveal the steps a notification traveled through; structured logs provide queryable detailed events. Instrument key business boundaries, measure queue age and send latency, distinguish Slack acceptance from user reading, and keep tags low-cardinality.

In Spring Boot, pair Actuator with the appropriate registry/exporter, and configure Micrometer Tracing and structured logging matching your deployed version. Propagate trace context intentionally across executors and queues, clean up MDC after each task, never leave spans open across long waits, and keep secrets and sensitive payloads out of metrics, logs, and traces. Dashboards, alerts, and the delivery tracker should complement one another so operations can detect early, trace root causes, and restore notification flows without turning observability into a new point of failure.
