# Classifying Errors by Method, Workspace, and Error Code with Controlled Cardinality

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can send notifications across multiple Slack Web API methods, multiple workspace installations, and multiple routes. When a delivery fails, the operations team needs to know which method errors are concentrated on, which workspaces are impacted, and what error code Slack returned. Metrics reveal trends and trigger fast alerts; logs and traces provide the details to investigate individual notifications.

Telemetry design must balance two requirements: useful classification and bounded cardinality. Putting every `team_id`, `channel_id`, `notification_id`, message text, or exception message into metric labels can cause the number of time series to grow rapidly, driving up storage and query costs and even overloading the metrics system. Therefore, use metric labels with small, normalized sets of values; put specific identifiers into controlled logs or traces.

## Distinguishing metrics, logs, and traces

The three telemetry types answer different questions:

| Type | Primary question | Suitable data |
| --- | --- | --- |
| Metrics | Are errors rising? Which method fails most? What are success rates and latencies? | Counters, gauges, histograms with bounded-cardinality labels |
| Logs | Which specific notification failed and why? | Sanitized notification reference, workspace reference, route key, error code, attempt, and correlation ID |
| Traces | Which components did a send pass through and where was time spent? | Spans per operation, installation reference, and trace context; no credentials or sensitive payloads |

Do not use metrics as a per-event store. For example, `slack_delivery_failures_total` should count failures by method and error group; logs should record the specific notification ID. A metric with a `notification_id` label creates a new time series for almost every send and defeats the aggregation benefits of metrics.

## Choosing operationally valuable classification dimensions

For Slack deliveries, the three core dimensions here are method, workspace, and error code. However, you must define how each dimension is represented:

| Dimension | Values to use in metrics | Values to keep in logs/traces |
| --- | --- | --- |
| Method | Method name from an allowlist such as `chat.postMessage`, `chat.update`, `chat.scheduleMessage`, `files.upload`, or `incoming_webhook` | Actual method name, operation name, and sanitized endpoint host |
| Workspace | Bounded group such as `single_workspace`, `multi_workspace`, `enterprise_install`, `unknown`; or an explicitly bounded set of workspaces | `team_id`, `enterprise_id`, installation reference where policy permits |
| Error code | Normalized error code from an allowlist such as `invalid_auth`, `missing_scope`, `not_in_channel`, `channel_not_found`, `rate_limited`, `timeout`, `network`, `server_error`, `unknown` | Sanitized raw Slack error code, exception class, and HTTP status |

If an organization has only a few fixed workspaces, you may consider including a bounded workspace label in metrics after evaluating count and lifecycle. For multi-tenant SaaS or workspaces that can be installed and uninstalled continuously, avoid using `team_id` directly as a default label. Instead, use logs/traces to filter for a specific workspace; aggregate metrics can break down by installation type, tenant tier, or operational region with a bounded value set.

`method` also needs an allowlist. Do not use full URLs, dynamic paths, or externally supplied operation names as labels. Any unrecognized method should map to `unknown` or `other`, while recording the sanitized original name in logs for investigation.

## What is cardinality and why does it grow quickly?

Cardinality is the number of distinct label-value combinations a metric can produce. Each label combination typically creates a separate time series. If a metric has 6 methods, 40 workspaces, 12 error codes, and 5 delivery modes, the theoretical number of combinations can reach:

\[
6 \times 40 \times 12 \times 5 = 14{,}400
\]

That example is before adding route, status, region, or instance. If `workspace` grows from 40 to 20,000 and `notification_id` is nearly unique, time-series counts can explode.

High cardinality causes:

- High RAM and storage usage on the metrics backend.
- Increased ingest, indexing, and query costs.
- Slow dashboards and heavy alert evaluation.
- Instability during sudden tenant/workspace growth.
- Risk of placing identifiers or sensitive data where they do not belong.

Not every multi-valued label is forbidden. Evaluate the maximum number of values, rate of churn, and the number of metrics multiplied by that label. A dimension with 20 values may be reasonable; a dimension holding millions of notification IDs is generally inappropriate.

## Designing a taxonomy for method

Normalize methods into an enum or fixed list in code. For example:

```java
public enum SlackOperation {
    CHAT_POST_MESSAGE("chat.postMessage"),
    CHAT_UPDATE("chat.update"),
    CHAT_DELETE("chat.delete"),
    CHAT_SCHEDULE_MESSAGE("chat.scheduleMessage"),
    CHAT_DELETE_SCHEDULED_MESSAGE("chat.deleteScheduledMessage"),
    SCHEDULED_MESSAGES_LIST("chat.scheduledMessages.list"),
    FILES_UPLOAD("files.upload"),
    INCOMING_WEBHOOK("incoming_webhook"),
    OTHER("other");

    private final String metricValue;

    SlackOperation(String metricValue) {
        this.metricValue = metricValue;
    }

    public String metricValue() {
        return metricValue;
    }
}
```

The list should reflect operations the application actually uses. If the Slack API or SDK changes, update the taxonomy through code review. Do not automatically extract method strings from request URLs because URLs may contain dynamic paths or sensitive data.

For Incoming Webhooks, there is no Web API method like `chat.postMessage`; use an internal operation value `incoming_webhook` to compare delivery modes. Do not collapse all requests into `slack_api` if you need to distinguish Web API from webhooks.

## Normalizing error codes

Slack can return error codes in JSON `error`, HTTP status, or transport exceptions. Create a finite internal taxonomy:

| Group | Suggested metric error code | Source example |
| --- | --- | --- |
| Authentication | `invalid_auth` | Wrong, revoked, or invalid token |
| Authorization | `missing_scope`, `not_in_channel` | Missing scope or bot has not joined the channel |
| Routing | `channel_not_found`, `team_mismatch` | Wrong channel ID or installation mismatch |
| Payload | `invalid_payload`, `no_text` | Invalid payload or missing content |
| Rate limit | `rate_limited` | HTTP `429`, `Retry-After` |
| Timeout | `connect_timeout`, `response_timeout` | Connection setup or response wait timed out |
| Network | `dns_failure`, `tls_failure`, `proxy_failure`, `network_error` | Failure before or during transport |
| Server | `server_error` | HTTP `5xx` from Slack or proxy after classification |
| Other | `unknown` | Error not recognized by the taxonomy |

Do not put raw exception messages or response bodies into labels. An exception can contain URLs, headers, or dynamic text; used as a label, each distinct string can create a new series. Map Slack error codes and exceptions to a finite taxonomy before recording metrics.

Mapper example:

```java
public String normalizeError(String slackError, Throwable cause, int httpStatus) {
    if (slackError != null) {
        return switch (slackError) {
            case "invalid_auth", "token_revoked" -> "invalid_auth";
            case "missing_scope" -> "missing_scope";
            case "not_in_channel" -> "not_in_channel";
            case "channel_not_found" -> "channel_not_found";
            case "invalid_payload", "no_text" -> "invalid_payload";
            default -> httpStatus == 429 ? "rate_limited" : "unknown";
        };
    }

    if (hasCause(cause, UnknownHostException.class)) return "dns_failure";
    if (hasCause(cause, SSLException.class)) return "tls_failure";
    if (hasCause(cause, HttpConnectTimeoutException.class)) return "connect_timeout";
    if (hasCause(cause, SocketTimeoutException.class)) return "response_timeout";
    if (httpStatus == 429) return "rate_limited";
    if (httpStatus >= 500) return "server_error";
    return "unknown";
}
```

`hasCause` is a helper traversing the cause chain. Metric error codes must be reviewed to keep the value set bounded. You can store the raw Slack error in structured logs after sanitization, without automatically adding every new value to metric labels. If you need to analyze a new error, deliberately update the taxonomy.

## Designing the workspace dimension without exploding metrics

Workspace is a useful dimension for determining blast radius, yet `team_id` can grow with tenant count and change over time. Choose one of the following strategies:

| Strategy | When appropriate | Trade-off |
| --- | --- | --- |
| No workspace label in metrics | SaaS or large/unbounded workspace count | Metrics cannot drill down per workspace; use logs/traces for investigation |
| Workspace class | Bounded groups like `internal`, `customer`, `enterprise`, `test` | Only shows workspace group, not the specific tenant |
| Bounded region/tier | Need to track operational regions or service tiers | Requires a stable taxonomy and bounded value count |
| Fixed workspace allowlist | A few internal workspaces need dedicated dashboards | Must maintain the list; map non-allowlisted workspaces to `other` |
| Per-installation metrics | Only when installation count is strictly bounded and budgeted | Must monitor total series and remove/expire when an installation is removed |

A typical configuration for a multi-tenant product uses metric labels `method`, `workspace_class`, `error_code`, `delivery_mode`; logs include permitted `team_id`, `installation_id`, or `tenant_ref`. When support needs to look up a workspace, query logs by `team_id` or trace reference instead of creating dedicated metric series for every workspace.

Do not hash `team_id` thinking it turns high cardinality into low cardinality. Hashing only obfuscates values; it does not reduce the number of unique values. If you need a workspace label, bound it with an allowlist or real grouping.

## Metrics example with Micrometer in Spring Boot

Spring Boot Actuator and Micrometer can create Counters, Timers, and Gauges. Create metrics with stable names using normalized tag values:

```java
@Component
public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSuccess(String method, String workspaceClass, Duration duration) {
        Tags tags = Tags.of(
            "method", safeMethod(method),
            "workspace_class", safeWorkspaceClass(workspaceClass),
            "result", "success");

        Counter.builder("slack.delivery.requests")
            .description("Number of Slack delivery attempts")
            .tags(tags)
            .register(registry)
            .increment();

        Timer.builder("slack.delivery.duration")
            .description("Time spent sending a Slack notification")
            .tags(tags)
            .register(registry)
            .record(duration);
    }

    public void recordFailure(
            String method,
            String workspaceClass,
            String errorCode) {
        Counter.builder("slack.delivery.errors")
            .description("Number of failed Slack delivery attempts")
            .tags(
                "method", safeMethod(method),
                "workspace_class", safeWorkspaceClass(workspaceClass),
                "error_code", safeErrorCode(errorCode))
            .register(registry)
            .increment();
    }
}
```

`safeMethod`, `safeWorkspaceClass`, and `safeErrorCode` must map inputs to allowed sets, such as `other` or `unknown` when unrecognized. Never pass arbitrary strings from requests directly through. Micrometer metric names are converted according to the backend registry; maintain consistent naming across the entire service.

In high-throughput systems, create Meters/Counters/Timers once or cache by bounded tag combinations rather than registering a new meter on every send. Because tags have bounded cardinality, caching is safer; still ensure input values are normalized before cache lookup.

## Guarding cardinality with `MeterFilter`

Micrometer supports `MeterFilter` to limit or reject meters with invalid tags. Filters can serve as a defensive layer:

```java
@Bean
MeterFilter slackTagGuard() {
    Set<String> allowedMethods = Set.of(
        "chat.postMessage",
        "chat.update",
        "chat.scheduleMessage",
        "chat.deleteScheduledMessage",
        "incoming_webhook",
        "other");

    return MeterFilter.replaceTagValues(
        "slack.delivery.errors",
        "method",
        value -> allowedMethods.contains(value) ? value : "other",
        "other");
}
```

This example follows the Micrometer API; verify the overload matching your version. You can create similar filters for `workspace_class` and `error_code`. Filters are only a last line of defense, not a replacement for normalization in code. For other meter names like `slack.delivery.requests` and `slack.delivery.duration`, apply corresponding filters or use a unified convention across all Slack meters.

Do not set `maximumAllowableTags` overly high and treat that as complete cardinality control. Set a realistic budget, monitor meter counts, and reject/normalize values outside the list.

## Logs: storing specific workspaces without turning them into metric labels

When investigating a specific workspace, structured logs can include `team_id` or an installation reference per policy. This is per-event data, so it does not create separate time series like metric labels. Still, logs require access control, retention, and redaction.

JSON log example:

```json
{
  "event": "slack_delivery_failed",
  "notification_ref": "NTF-2048",
  "team_id": "T0123456789",
  "installation_ref": "INS-73A1",
  "method": "chat.postMessage",
  "error_code": "missing_scope",
  "http_status": 200,
  "attempt": 1,
  "correlation_id": "corr-7d91"
}
```

Do not log bot tokens, authorization headers, webhook URLs, full message bodies, or raw responses if they might contain sensitive data. `team_id` is not a credential, yet it remains internal metadata; retain it only when operators need it and are authorized. If policy requires anonymization, use a tenant pseudonym reversible only in a separate, access-restricted system.

Avoid placing notification IDs or workspace IDs into metric labels merely because they are already in the log context. The two telemetry systems have different purposes and cost profiles.

## Traces and linking from aggregate metrics to a specific send

Traces follow a notification's path through the outbox, worker, limiter, HTTP client, and Slack response. A trace may contain spans such as:

```text
notification.process
  |-- notification.claim
  |-- slack.rate_limit.acquire
  |-- slack.api.chat.postMessage
  |-- notification.persist_result
```

Span attributes can include `slack.method`, `slack.workspace_class`, `slack.error_code`, `http.response.status_code`, and policy-approved installation references. Do not attach tokens, webhook URLs, raw message text, user emails, or customer payloads to span attributes.

To jump from aggregate metrics to a specific trace, use exemplars if your metrics backend supports them. An exemplar attaches a sample trace ID to a bucket/counter observation without making trace IDs a label on every time series. When the backend does not support exemplars, log the correlation ID and search traces by ID in the observability system.

## Dashboards by method, workspace class, and error code

An operations dashboard should combine overview charts with bounded drill-downs:

1. Total delivery attempts and success/error ratios over time.
2. Error rate by method to spot failures concentrated on `chat.postMessage`, `chat.update`, or webhooks.
3. Error rate by workspace class/installation type to identify affected cohorts.
4. Top error codes from the fixed taxonomy.
5. p50/p95/p99 latency by method and delivery mode.
6. HTTP `429` counts, retry counts, and cooldown durations.
7. Backlog, oldest waiting notification age, and expired notification counts.

Do not create a default dashboard with one panel per `team_id` if workspace count is unbounded. When drill-down is needed, link to a log explorer with controlled workspace reference filters.

## Alerting based on rates and impact

Do not alert just because a single `channel_not_found` error occurred in a test workspace. Use ratios, minimum volumes, and sustained durations to reduce false positives:

| Signal | Suggested alert condition | Action |
| --- | --- | --- |
| Service-wide delivery failure rate | Exceeds threshold over a sustained window with sufficient requests | Check Slack status, credentials, proxy, and rate limiter |
| `invalid_auth` rising | Repeated errors on production installations | Pause affected routes, check revocation/rotation |
| `missing_scope` or `not_in_channel` | Rising by method or workspace class | Check app scopes, reinstall, and channel membership |
| `429` rising | High rate-limit ratio or prolonged cooldown | Check shared limiter and retry distribution |
| p95 latency rising | Exceeds delivery SLO across multiple windows | Check network, Slack API, and backlog |
| Backlog age rising | Notifications waiting past SLA | Check workers, Redis/database, and credential errors |
| `unknown` errors rising | Abnormally elevated compared to baseline | Pull sample logs/traces, update taxonomy after investigation |

Exact thresholds must be grounded in SLOs and real traffic. Use `for` durations or multi-window alerts to avoid reacting to brief spikes. Distinguish internal sender alerts from the Slack messages the sender is trying to deliver; if Slack delivery itself is down, you need a backup alerting channel outside Slack.

## Cardinality budgets and review rules

Set a budget for each metric family before adding labels. A simple review checklist can ask:

- Does the label have a finite set of values or can it receive arbitrary inputs?
- What is the expected maximum value count and how does it scale as tenants are added?
- Can it be replaced by a class, tier, or `other`?
- Can the detailed information live in logs/traces instead of metrics?
- Could the label contain PII, credentials, URLs, or message text?
- When an installation is removed, how long are stale series retained in the backend?

Illustrative budget example:

| Label | Target maximum values | Control mechanism |
| --- | ---: | --- |
| `method` | 10 | Enum/allowlist in code |
| `workspace_class` | 5 | Fixed configuration enum |
| `error_code` | 20 | Internal taxonomy, unknown fallback |
| `delivery_mode` | 2 | `web_api`, `incoming_webhook` |
| `result` | 3 | `success`, `failure`, `deferred` |

This budget is only a starting example; compute total series across the entire metric family, instance count, and histogram buckets. Histograms create multiple series per tag combination; therefore, a Timer's cardinality is typically higher than a Counter with the same labels. Do not merely count label names—calculate actual values and buckets.

Whenever adding a new dimension, update taxonomy docs, dashboards, and alert rules; run load tests or inspect registry meter counts. Do not add `channel_id`, `notification_id`, `user_id`, `message_ts`, exception messages, or URLs to metric labels.

## Testing normalization and cardinality

Write tests for the taxonomy to ensure unexpected inputs always map to bounded values:

```java
@Test
void unknownMethodMapsToOther() {
    assertThat(metricTags.safeMethod("custom/" + UUID.randomUUID()))
        .isEqualTo("other");
}

@Test
void unknownSlackErrorMapsToUnknown() {
    assertThat(metricTags.safeErrorCode("error-" + UUID.randomUUID()))
        .isEqualTo("unknown");
}
```

Beyond unit tests, use `SimpleMeterRegistry` to feed many distinct inputs and verify that meter/time-series counts do not grow with arbitrary notification or workspace IDs. For example, sending 10,000 non-allowlisted team IDs must produce only the same bounded label combinations as before.

| Scenario | Expected result |
| --- | --- |
| Allowlisted method | Preserves standard value in metric |
| Arbitrary method from input | Maps to `other` |
| Slack error in taxonomy | Preserves normalized error code |
| Error message contains UUID/URL | Not used as label; maps to `unknown` or error group |
| 10,000 distinct workspace IDs | Does not create 10,000 workspace labels when using workspace class |
| Notification ID changes on every send | Does not affect metric series count |
| `team_id` in structured log | Queryable with permissions; does not automatically become a metric tag |
| Histogram by method | Series and bucket counts stay within budget |
| Redis/Slack outage | Metrics still record errors using bounded taxonomy; backup alerts fire |
| New error code appears | Sanitized code is logged; metric uses `unknown` until taxonomy review |

## Implementation principles

- Use a method allowlist and a fixed error code taxonomy.
- Include a workspace label in metrics only when workspaces are strictly bounded; for SaaS, prefer workspace class/tier.
- Put `team_id`, installation references, and notification references into access-controlled logs/traces instead of metric labels.
- Never use message text, URLs, tokens, user IDs, channel IDs, or exception messages as labels.
- Calculate cardinality across label combinations and histogram buckets, not individual labels in isolation.
- Normalize inputs before registering Meters; map unknown values to `other`/`unknown`.
- Use Micrometer Counter, Timer, and `MeterFilter` for measurement and defense.
- Link metrics to logs/traces via correlation IDs or exemplars without creating per-request series.
- Design dashboards and alerts around ratios, latency, backlog, and impact.
- Review budgets whenever adding a new method, error code, workspace class, or dimension.

Classifying errors by method, workspace, and error code helps operations teams quickly pinpoint the scope and cause of Slack delivery incidents. When metrics use only cardinality-controlled labels while detailed identifiers reside in protected logs and traces, a Java/Spring application can observe both single-workspace and multi-workspace setups well without bloating telemetry per notification or tenant.
