# Alerting When Slack Fails Without Depending Solely on Slack

A notification system cannot rely only on Slack to report that Slack is experiencing an outage. If the Slack API is disrupted, a bot token is revoked, a webhook is disabled, or the sender cannot reach Slack, alerts about Slack delivery failures can get stuck inside that very same Slack queue. Operations would then have no idea the system has lost its ability to notify.

The solution is an independent (out-of-band) alerting path. The application still uses Slack for day-to-day notifications, yet signals about integration failures, backlogs, inability to send, or missing telemetry must travel over a separate channel such as an on-call platform, email, SMS, voice, or an incident management system. The backup path needs its own credentials, infrastructure, and verification mechanism so it does not share a single point of failure with Slack.

    flowchart TD
        A[Slack notification service] --> B[Metrics / logs / traces]
        B --> C[Independent monitoring]
        C --> D{Slack delivery healthy?}
        D -->|Yes| E[Normal alerts to Slack]
        D -->|No| F[Out-of-band alert policy]
        F --> G[Pager / incident platform]
        F --> H[Email / SMS / voice]
        F --> I[Operations dashboard]
        E --> J[Slack API / Webhook]
        J --> K[Delivery result]
        K --> B
        G --> L[On-call response]
        H --> L
        I --> L

## 1. Why can't Slack be used to alert that Slack is down?

This is a circular dependency. If the Slack-sending component is the only component emitting alerts, a failure in that component can silence alerts about the failure itself. Examples:

- Slack Web API repeatedly returns HTTP 429; workers defer all deliveries while rate-limit alerts sit in the same queue.
- Bot token is revoked; every chat.postMessage call fails, including the message “Slack integration is down.”
- Incoming Webhook URL is deleted; the sender cannot post to the channel to report the broken webhook.
- DNS, proxy, or application egress networking fails; the app cannot connect to Slack yet can still emit internal metrics.
- Notification queue fills up or the worker pool hangs; the Slack pipeline itself can no longer process new alerts.
- Telemetry system loses data; no fresh metrics arrive to fire alerts if rules only check send-error conditions.

You do not need to remove Slack from alerting altogether. Slack remains a useful channel for routine operational notices. What is essential is a sufficiently independent secondary channel to report when Slack or the Slack delivery path is no longer reliable.

## 2. Designing two clearly scoped notification paths

Separate business notifications from platform health alerts:

| Path | Content | Primary channel | When primary channel fails |
|---|---|---|---|
| Business notification | Payment failed, deployment, job status, product events | Slack | Per business policy: retry, digest, queue, or approved fallback recipient |
| Platform/operations alert | Slack API errors, dead workers, queue backlog, token revoked, telemetry loss | Independent on-call/incident platform | Optionally add email/SMS/voice or other escalation |

The operations alert path should be driven by a monitoring system that observes the notification service from the outside. Never compute and dispatch all health signals solely inside the same failing process.

A common architecture is:

- Notification service exposes metrics, logs, and traces.
- Prometheus, OpenTelemetry Collector, or a monitoring platform collects data independently.
- Alert evaluator detects error conditions.
- Alertmanager or incident platform dispatches alerts via integrations independent of Slack.
- On-call responders receive the alert and access dashboards/logs to investigate.

A copy of the alert can also go to Slack when Slack is healthy, but the Slack copy is purely supplemental. Alert state and handling history must live in the monitoring/incident platform.

## 3. Choosing a genuinely independent backup channel

A backup channel is only useful if it does not share the same failure modes as Slack. Evaluate across provider, credentials, network path, runtime, and recipients.

| Backup channel | Strengths | Dependencies to verify |
|---|---|---|
| Incident/on-call platform | Supports escalation, acknowledgement, on-call schedules, and audit | Integration token, provider, routing, and egress network |
| Email | Good for alerts with context and investigation links | SMTP/API provider, domain, spam filtering, and mailbox availability |
| SMS | Reaches responders when chat apps are unavailable | SMS provider, phone numbers, country coverage, and cost |
| Voice call | Useful for critical incidents needing escalation | Telephony provider, number roster, and confirmation workflow |
| Monitoring dashboard | Shows status, backlog, and history | Operators must actively check it; does not replace paging |
| Another chat channel | Convenient collaboration if provider is independent | Avoid sharing the same workspace, token, egress, or identity provider if reducing correlated failures |

Do not assume email is always independent. If both Slack and email depend on the same failing DNS resolver or egress gateway, both may lose connectivity. If SMS and voice share the same provider, both may go down together. For critical systems, choose providers and paths with independence matching operational requirements.

## 4. Signals to monitor

Do not alert only on exceptions. Some failures manifest as falling throughput, growing backlogs, or telemetry going silent.

| Group | Signal | What may be happening |
|---|---|---|
| Slack API | HTTP 5xx, timeouts, connection errors, DNS failures | Slack or network path to Slack is unavailable |
| Rate limit | HTTP 429, cooldown duration, rising retries | Sender exceeded limits or traffic spiked |
| Authentication | invalid_auth, token_revoked, missing_scope | Invalid token or installation permissions |
| Destination | channel_not_found, not_in_channel, webhook invalid | Misconfigured channel or membership |
| Worker | Consumer lag, missing worker heartbeat, executor saturation | Deliveries are not being processed |
| Queue | Depth, oldest age, outbox lag, DLQ growth | System cannot keep up with incoming rate |
| Delivery | Falling success rate, rising failure ratio, high latency | Recipients are not receiving notifications on time |
| Telemetry | Failed metrics scrapes, missing heartbeats | Monitoring has lost visibility into the system |
| Capacity | Database pool, broker storage, connection pool near full | System is about to stop accepting or processing work |

Classify errors by transport, method, workspace tier, and error class. Never use tokens, channel IDs, or message content as metric labels.

## 5. Measuring delivery success rate and latency

A fundamental metric is the delivery success ratio over a time window:

\[
SuccessRate = \frac{SuccessfulDeliveries}{EligibleDeliveries} \times 100\%
\]

EligibleDeliveries must be clearly defined. For example, a delivery suppressed because an event expired should not count as a failed send. A delivery still in PENDING is not yet a terminal outcome. Track success rate separately by transport, method, and priority.

Delivery latency should be measured from when the event was accepted by the service until Slack confirms successful send:

\[
DeliveryLatency = SentAt - AcceptedAt
\]

Track p50, p95, p99, and oldest delivery age. An aggregate success rate may look high while critical alerts are delayed; therefore, break down by priority and recipient class.

Prometheus metric examples:

    slack_delivery_attempts_total{transport="web_api",result="success"}
    slack_delivery_attempts_total{transport="web_api",result="rate_limited"}
    slack_delivery_duration_seconds_bucket{transport="web_api"}
    slack_delivery_queue_depth{priority="critical"}
    slack_delivery_oldest_age_seconds{priority="critical"}
    slack_worker_heartbeat_timestamp_seconds

These are suggested metric names. Pick bounded-cardinality labels such as transport, priority, and error class. Never attach event_id, delivery_id, channel_id, team_id, or correlation ID as labels.

## 6. Alerting by symptom and impact

Do not page on-call for every isolated HTTP 429 from Slack. Distinguish transient errors, sustained impact, and non-self-healing configuration failures.

| Level | Example condition | Response |
|---|---|---|
| Informational | A few retries succeed within limits | Record metric/log; do not page |
| Warning | 429s rising, p95 latency rising, or queue age above threshold | Send alert to independent operations channel or ticket |
| Critical | Sharp drop in success rate, oldest critical delivery breaches SLO, dead workers | Page on-call via incident platform/SMS/voice |
| Configuration failure | Token revoked, missing scope, or webhook revoked | Notify integration owner via independent channel; stop futile retries |
| Monitoring failure | Scrape/heartbeat missing longer than allowed | Alert from monitoring plane or independent watchdog |

Thresholds must be tuned against SLOs and real data. For example, you might alert when error rate exceeds 10% over 5 minutes with a minimum request volume, or when oldest critical delivery exceeds 2 minutes. These are starting points, not universal defaults for every system.

Use a `for` duration or evaluation window to reduce false positives from brief spikes. However, auth failures like a revoked token may warrant immediate alerting because retries cannot fix the root cause.

## 7. Prometheus alert rules example

Alerts can be defined from sender metrics. Example:

    groups:
      - name: slack-notification-health
        rules:
          - alert: SlackDeliveryFailureRatioHigh
            expr: |
              sum(rate(slack_delivery_attempts_total{result=~"failure|timeout"}[5m]))
              /
              clamp_min(sum(rate(slack_delivery_attempts_total[5m])), 0.001)
              > 0.10
            for: 5m
            labels:
              severity: warning
              service: support-notification-slack
            annotations:
              summary: Slack delivery failure ratio is elevated
              description: Check Slack API errors, network path, credentials and queue age.

          - alert: SlackCriticalDeliveryTooOld
            expr: slack_delivery_oldest_age_seconds{priority="critical"} > 120
            for: 2m
            labels:
              severity: critical
              service: support-notification-slack
            annotations:
              summary: Critical Slack notification is waiting too long
              description: Critical delivery backlog exceeds the configured age threshold.

          - alert: SlackWorkerHeartbeatMissing
            expr: time() - slack_worker_heartbeat_timestamp_seconds > 90
            for: 1m
            labels:
              severity: critical
              service: support-notification-slack
            annotations:
              summary: Slack notification worker heartbeat is stale
              description: Verify worker health, broker connectivity and deployment state.

Metrics and thresholds in examples must match your actual instrumentation. With multiple replicas, heartbeats should identify individual workers or at least active worker counts; a single global gauge can be masked by healthy replicas hiding a dead one. Failure ratio formulas must handle zero-traffic periods and distinguish retry attempts from final deliveries so error rates are not overstated.

Alert rules only detect conditions. Configure Alertmanager or your incident platform to send notifications via integrations independent of Slack. If Alertmanager's default route still sends every alert to Slack, a Slack outage will silence this alert too.

## 8. Configuring Alertmanager with non-Slack receivers

Illustrative configuration showing an email receiver for warnings/default and a webhook receiver for an incident platform on critical alerts:

    route:
      receiver: operations-email
      group_by: [alertname, service, severity]
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 1h
      routes:
        - matchers:
            - severity="critical"
          receiver: incident-platform
          continue: false
        - matchers:
            - severity="warning"
          receiver: operations-email

    receivers:
      - name: operations-email
        email_configs:
          - to: on-call@example.com
            from: monitoring@example.com
            smarthost: smtp.example.net:587

      - name: incident-platform
        webhook_configs:
          - url: https://incident.example.net/api/alerts
            send_resolved: true

This is a skeleton configuration; endpoints, SMTP authentication, TLS, secret references, and webhook schemas must match your actual providers. Never commit SMTP passwords or API tokens to repositories. Use secret files or environment injection managed by your deployment platform.

You can add a Slack receiver to send a duplicate copy when Slack is healthy, but critical routes must have a non-Slack receiver. Avoid configuring a fallback solely from one Slack receiver to another Slack channel in the same workspace; that remains the same dependency.

## 9. Detecting when monitoring loses sight of the service

A system can stop emitting metrics without emitting an “I am dead” metric. If alerts rely solely on metrics pushed by the service itself, monitoring may never realize the service stopped.

Mitigation mechanisms:

- Prometheus target scraping and `up == 0` alerts.
- Blackbox probes checking health endpoints from an independent location.
- Periodic heartbeats from workers to a monitoring store or separate watchdog.
- Dead-man's switch: a periodic signal that must arrive; if overdue, fire an alert.
- Alerts on scrape failures, unavailable exporters, and telemetry pipeline backlogs.
- Monitoring the monitoring/alert delivery path itself with an external system.

Do not rely solely on checking `/actuator/health` of the web process. The web server can be healthy while workers are dead, consumers are paused, or queues are stalled. Maintain distinct health signals for ingress, outbox publisher, worker, broker connection, and Slack API delivery.

## 10. Health checks must not depend on sending Slack messages

Spring Boot Actuator can expose health indicators for internal components, yet health endpoints must not send a test message to Slack on every probe. Doing so generates unnecessary traffic, risks rate limits, and creates a failure loop when health checks repeatedly fail.

Separate the health signals:

| Health signal | What to check |
|---|---|
| Liveness | Process is running and main event loop/threads are not severely hung |
| Readiness | Instance can accept new work given capacity and required dependencies |
| Worker health | Consumers/workers are polling, leasing, or heartbeating on schedule |
| Queue health | Broker/database is reachable and backlog is within capacity |
| Slack integration health | Recent Slack request outcomes, auth status, 429s, and latency |
| Out-of-band health | Backup channel can send and receive confirmations via its own check mechanism |

Slack integration can be degraded while the process remains live. There is no need to restart the entire application just because the Slack API has a temporary outage; deliveries can stay queued, a circuit breaker can open, and the backup path can alert. Readiness policy should weigh whether the instance can still persist incoming events.

## 11. Circuit breakers and degraded mode when Slack fails

When Slack repeatedly times out or returns 5xx, continuing to call at high rates increases load, produces more errors, and ties up workers. A circuit breaker temporarily halts requests to the failing dependency.

Common states:

- CLOSED: requests flow through normal rate limiters.
- OPEN: temporarily blocks requests during cooldown; deliveries are rescheduled.
- HALF_OPEN: allows a limited number of probe requests to check whether the dependency has recovered.

When the breaker opens:

1. Stop calling Slack for every new delivery.
2. Persist deliveries durably and set `nextAttemptAt` per policy.
3. Keep queues bounded and apply backpressure/coalescing if needed.
4. Send a degraded-status alert via a non-Slack channel.
5. Run bounded probes when entering half-open.
6. Once Slack recovers, drain the backlog through the rate limiter without creating a burst.

Do not open a circuit solely on a single 429 without considering rate-limit scope and `Retry-After`. 429s usually require cooldown scoped to the method/workspace/channel defined by policy; a global circuit breaker can halt unrelated traffic that is not rate-limited. Distinguish rate limiters from circuit breakers: limiters protect quotas; breakers avoid hammering a failing dependency.

## 12. Preventing alert storms and self-alerting loops

When Slack goes down, thousands of deliveries can fail simultaneously. If each failure triggers a new email/SMS, the backup channel will flood and responders will struggle to spot the primary incident.

Safeguards:

- Group alerts by service, workspace tier, error class, and incident fingerprint.
- Deduplicate identical errors within a time window.
- Emit notifications only on state transitions like `HEALTHY -> DEGRADED` and `DEGRADED -> RECOVERED`.
- Use repeat intervals for bounded reminders while an incident remains open.
- Roll up failed delivery counts and queue age into one summary alert.
- Cap SMS/voice pages and use escalation policies.
- Never fire a new alert each time a retry fails for the same delivery.

In particular, never let an out-of-band alert that fails to send spawn another out-of-band alert in an infinite loop. Store alert state in the incident platform and update the open incident rather than creating a new incident per attempt.

## 13. Setting thresholds and SLOs by criticality

Not every Slack notification shares the same delivery requirement. Critical alerts may need delivery within minutes; digests can tolerate longer delays. Tier SLOs:

| Tier | Illustrative internal SLO | On breach |
|---|---|---|
| Critical | 99% of deliveries confirmed by Slack within 60 seconds | Page on-call via independent incident platform |
| High | 99% within 5 minutes | Warning/incident depending on impact |
| Normal | 95% within 15 minutes | Monitor queue and alert if backlog persists |
| Digest/informational | Within the defined aggregation window | May defer or coalesce under overload |

These numbers are illustrative to show tiering; set real targets from business requirements, Slack quotas, and operational data. Never let one blended SLO hide delayed critical deliveries.

Track error budgets and degraded duration. If the Slack delivery path fails while deliveries are durably persisted, latency SLOs are still impacted even without data loss. If the system cannot persist events, severity is higher because notifications risk being lost.

## 14. What should an out-of-band alert contain?

Alerts sent over SMS, email, or an incident platform must be concise enough for responders to grasp the state and know where to investigate. There is no need to copy full Slack payloads.

Recommended details:

- Service name and environment.
- Status: degraded, unavailable, or recovered.
- Symptoms: failure rate, HTTP status/error class, queue age, or worker heartbeat.
- Start time and duration.
- Impact scope: which notification types are delayed or failing.
- Internal correlation/incident reference if applicable.
- Authenticated links to dashboards, logs, and runbooks.
- First recommended action or owning integration team.

Never send bot tokens, webhook URLs, Signing Secrets, raw Authorization headers, or customer message contents over the backup channel. Include channel IDs/user IDs only when truly necessary and permitted by data policy.

Example alert content:

    Title: CRITICAL - Slack notification delivery degraded (production)
    Started: 2026-12-13 10:15 UTC
    Symptoms: Slack Web API timeout rate 42% over 5 minutes
    Impact: Critical notification queue oldest age is 4m 20s
    State: Circuit breaker OPEN
    Next action: Check Slack API status, egress connectivity and worker dashboard
    Runbook: https://ops.example.net/runbooks/slack-delivery

Values and URLs above are synthetic. Runbook links should require authentication and never embed secrets in query strings.

## 15. Securing the backup channel

Non-Slack channels can carry sensitive operational details, so they also need security and access controls.

- Store API keys, SMTP credentials, and SMS provider secrets in a secret manager.
- Restrict service accounts to send only to approved on-call groups.
- Enforce TLS and authenticate webhook receivers.
- Verify webhook signatures from monitoring providers when supported.
- Never allow arbitrary business events to trigger SMS/voice; only defined alert severities may page.
- Mask personal data and customer payload contents.
- Audit recipients, escalations, and acknowledgement statuses.
- Set rate caps and budgets for SMS/voice to prevent runaway costs.
- Rotate credentials and verify destinations whenever on-call rosters change.

Never put incident platform webhook URLs or API keys inside Slack messages. Never share one secret across both Slack and out-of-band integrations; separate credentials and access controls.

## 16. Testing whether the backup path works

Having an email/SMS config in a repository does not prove the backup path actually works. Periodically verify end-to-end delivery from the monitoring plane to the intended recipients and confirm status.

Verification methods:

- Periodic synthetic alerts clearly marked as tests sent to a test receiver.
- Testing incident platform webhook endpoints and verifying acknowledgements.
- Probing SMTP/API provider health appropriately.
- Dead-man's switch: an independent watchdog detecting missing heartbeats.
- Failover drills: simulating Slack API failures and confirming alerts travel the alternate path.
- Testing escalation when the primary responder does not acknowledge.

Do not send synthetic alerts to production on-call responders too frequently. Use a test receiver or an agreed test schedule. Ensure tests do not open real production incidents or trigger unintended voice calls.

## 17. Runbook when Slack notifications are disrupted

When receiving an out-of-band alert, responders need an ordered checklist to restore service and protect the backlog.

1. **Identify scope:** all workspaces, a single installation, a method, or a channel.
2. **Check Slack status:** see whether Slack has a public incident affecting APIs.
3. **Check network path:** DNS, proxy, TLS, egress firewall, and timeouts from workers to Slack.
4. **Check credentials:** revoked token, missing scopes, uninstalled app, or revoked webhook.
5. **Check queue/workers:** backlog, oldest age, consumer lag, executor saturation, and database/outbox.
6. **Check limiters/breakers:** Retry-After, cooldowns, circuit state, and concurrency.
7. **Controlled recovery:** fix root cause, run successful probe, close breaker, and drain backlog within rate limits.
8. **Reconcile:** inspect `UNKNOWN` entries to avoid duplicates and verify critical deliveries.
9. **Close incident:** record start/end times, root cause, impact, and preventive actions.

Never wipe the queue or reset delivery statuses just to make dashboards green. Preserve the audit trail and reconcile messages that Slack may have already received before retrying.

## 18. Testing Slack failure and failover scenarios

Tests must prove the system still detects and reports outages when Slack cannot receive messages.

**Slack API outage:** mock timeouts/5xx over an interval; verify deliveries are retried/deferred and a single out-of-band alert fires per grouping policy.

**Authentication failure:** return `invalid_auth` or `token_revoked`; verify automatic retries stop or enter a blocked state, and the owner receives a non-Slack alert.

**Rate limit:** return 429 with `Retry-After`; verify the sender honors cooldowns, does not page per attempt, and alerts when backlog/latency breaches thresholds.

**Worker failure:** stop consumers or let heartbeats go stale; independent monitoring detects inactive workers.

**Queue/storage failure:** simulate broker or database unavailability; verify ingress does not ACK unpersisted work and the monitoring plane still reports the failure.

**Telemetry failure:** cut off scrapes or exporters; verify `up == 0`/dead-man's switch alerts detect missing data.

**Out-of-band failure:** break the email/incident platform integration in a test environment; verify a watchdog or secondary receiver catches it without causing an alert storm loop.

| Scenario | Expected result |
|---|---|
| Prolonged Slack API timeouts | Alert travels via independent incident platform/email |
| Bot token revoked | Configuration alert sent outside Slack; no infinite retries |
| Short burst of HTTP 429s | `Retry-After` respected; no page per request |
| Worker dead while web process alive | Worker heartbeat alert fires |
| Queue age breaches critical SLO | On-call paged via backup path |
| Metrics scrapes stop | Monitoring detects missing target/heartbeat |
| Slack recovers | Breaker moves half-open/closed and backlog drains within limits |
| Non-Slack alert receiver fails | Independent watchdog/secondary receiver detects it |
| Same incident keeps producing errors | Alerts are grouped/deduplicated without creating a storm |

## 19. Spring example: emitting health signals to the monitoring plane

The notification service should expose metrics and health state; a separate system evaluates rules and sends alerts. Example using Micrometer:

    @Component
    public class SlackDeliveryMetrics {
        private final Counter attempts;
        private final Counter successes;
        private final Counter failures;
        private final AtomicLong oldestCriticalAge = new AtomicLong();
        private final AtomicLong workerHeartbeatEpochSeconds = new AtomicLong();

        public SlackDeliveryMetrics(MeterRegistry registry) {
            this.attempts = registry.counter(
                "slack.delivery.attempts", "transport", "web_api");
            this.successes = registry.counter(
                "slack.delivery.successes", "transport", "web_api");
            this.failures = registry.counter(
                "slack.delivery.failures", "transport", "web_api");

            Gauge.builder("slack.delivery.oldest.critical.age", oldestCriticalAge, AtomicLong::get)
                .register(registry);
            Gauge.builder("slack.worker.heartbeat.timestamp", workerHeartbeatEpochSeconds, AtomicLong::get)
                .register(registry);
        }

        public void recordAttempt() { attempts.increment(); }
        public void recordSuccess() { successes.increment(); }
        public void recordFailure() { failures.increment(); }
        public void updateOldestCriticalAge(long seconds) { oldestCriticalAge.set(seconds); }
        public void heartbeat() {
            workerHeartbeatEpochSeconds.set(Instant.now().getEpochSecond());
        }
    }

This snippet is abbreviated to illustrate instrumentation; production needs Micrometer/Prometheus naming conventions, gauge lifecycle management, and separation of attempts from delivery outcomes. Avoid dynamic tags by event/channel. Worker heartbeats must be updated by actual workers, not only the web process.

An external alert evaluator scrapes metrics and routes alerts to the incident platform/email. When Slack fails, metrics remain exposed via the monitoring endpoint; never call Slack from `recordFailure()` to report errors. Alert dispatch is handled by the independent monitoring plane.

## 20. Recovery workflow and verifying restoration

When Slack returns, do not close the incident based on a single successful probe. Verify these conditions:

- Web API probe succeeds with appropriate credentials and scopes.
- Critical Incoming Webhook destinations are verified if used.
- Error rates and latencies return to normal thresholds over an observation window.
- Worker consumers are active and queue age is shrinking.
- No overdue critical backlog remains unprocessed.
- `UNKNOWN` deliveries have been reconciled or assigned handling decisions.
- Rate limiters and circuit breakers have returned to normal states.

Send a recovery notification via the incident platform/email so responders know Slack is operational again. Afterward, you can post a summary to Slack once the channel is back, yet never treat a Slack recovery message as the sole proof that the incident is closed.

If some workspaces remain broken while others are healthy, resolve alerts only for the recovered scope. Global status can stay `DEGRADED` until critical installations are verified.

## 21. Summary example: Slack API outage during peak hours

During peak traffic, the sender starts receiving timeouts and HTTP 5xx responses from Slack. Workers record metrics for failure rate, latency, and oldest critical delivery age. Prometheus scrapes metrics independently of Slack and detects the failure ratio exceeding threshold for 5 minutes. Alertmanager routes a critical alert to the incident platform via the configured integration; on-call gets paged and opens the dashboard.

The notification service opens the circuit breaker for the affected request group, keeps deliveries in the outbox, and continues accepting events within storage limits. Duplicate events are coalesced per policy; critical deliveries retain priority. No worker tries to send extra “Slack is down” messages into Slack.

The responder inspects Slack status, egress networking, and logs by correlation ID. They trace the fault to outbound connectivity on one worker cluster, restore the proxy, and run a bounded probe. The circuit breaker enters half-open, several test requests succeed, and then it closes. The scheduler drains the backlog under rate limits, inspects `UNKNOWN` deliveries to prevent duplicates, and confirms critical queue age drops.

The monitoring plane sends a recovery notification through the incident platform. Once Slack stays stable long enough, the service can post a recovery summary to the operations channel. Alert history, retries, and degraded duration remain in the monitoring/incident platform for post-incident review.

A reliable Slack notification system must be able to report when the Slack integration or delivery pipeline itself is broken. Separate operations alerts from business notifications, monitor from outside, choose independent receivers, group alerts to avoid storms, and run failover drills periodically. That way, Slack remains the primary channel under normal conditions while operations still gets the critical signals it needs whenever Slack stops working.
