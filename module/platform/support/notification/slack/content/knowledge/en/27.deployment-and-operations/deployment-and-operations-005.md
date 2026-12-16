# Application Health Checks and Bounded Slack Dependency Checks

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application receives requests or business events, stores notifications in an outbox/queue, and sends them to Slack using Incoming Webhooks or the Slack Web API. When running multiple instances, Kubernetes and monitoring systems need to know whether the process is alive, able to accept new work, and whether external dependencies are experiencing outages.

Health checks must separate the health of the application itself from the health of Slack. Calling Slack on every Kubernetes readiness or liveness probe can cause a slow workspace to mark healthy pods unhealthy, restart them, or pull them out of service even when they can still receive and store notifications in the outbox. When all pods continuously probe Slack at once, the health checks themselves generate extra requests, consume rate limits, and add noise during a Slack incident.

A proper design combines the three application probes—liveness, readiness, and startup—with a separate Slack dependency check that has bounded timeouts, cadence, and concurrency. The health endpoint reads a recently refreshed probe snapshot; it never calls Slack synchronously on each endpoint request.

## Distinguishing Liveness, Readiness, and Startup

The three probes serve different questions:

| Probe | Question | What Does Kubernetes Usually Do on Failure? | What Should It Check? |
|---|---|---|---|
| Liveness | Is the process alive and able to continue running? | Restarts the container | Severe internal failures such as deadlocks or unrecoverable process state |
| Readiness | Can this instance accept more traffic/new work? | Temporarily removes the pod from Service endpoints | Required internal dependencies to accept and persist work, drain state, ingestion capacity |
| Startup | Has the app started enough for other probes to begin? | Continues waiting for startup; restarts if threshold exceeded | Startup duration, configuration, migrations, and required bootstrap |

Do not include every dependency in liveness. If the database or Slack temporarily loses connectivity, restarting the process usually does not fix the root cause; failing liveness triggers restart loops and adds load while dependencies are recovering.

Readiness must also align with the application's contract. For a sender backed by a transactional outbox, if the database is healthy and the app can accept and durably store notifications, a Slack outage generally does not strip the app's ability to accept work. Pods can stay ready to ingest notifications while workers hold the backlog and retry later. If an application sends synchronously without durable storage, Slack may be a hard dependency for that request; in that case, reject the specific request or reflect readiness per service policy, but never turn Slack failures into liveness failures.

## Health Model for a Slack Notification Service

A common model:

```text
Kubernetes / Load balancer
       |
       +--> /actuator/health/liveness
       |       `-- process/JVM state
       |
       +--> /actuator/health/readiness
       |       |-- readinessState
       |       |-- database (if required to persist outbox)
       |       `-- broker (if required to receive events)
       |
       +--> /actuator/health/startup or liveness for startupProbe
       |
       `--> /actuator/health/slack (monitored separately, never used as liveness)
                `-- snapshot of the latest Slack check

Probe scheduler (rate-limited cadence)
       |
       +--> Slack Web API auth.test
       `--> controlled canary delivery (if end-to-end verification is needed)
```

`/actuator/health/slack` only reflects the most recently measured dependency state. If no snapshot exists yet, the snapshot is stale, or the probe failed, the endpoint can report `UNKNOWN`/`DOWN` per policy. This does not automatically fail readiness or liveness unless operators intentionally include that health contributor in those groups.

## Which Dependencies Belong in Readiness?

Select dependencies based on the ability to fulfill the work-acceptance contract:

| Dependency | Include in Readiness? | Reason |
|---|---|---|
| Outbox database | Usually yes, if the app must persist notifications before returning accepted | If the DB cannot write, the app cannot guarantee request retention |
| Message broker | Yes, if the app consumes events directly with no alternative buffering | Unable to receive events means the instance cannot perform its consumer role |
| Secret/config provider | Include in startup or readiness if credentials/config are mandatory and lack valid cache | Cannot send without required config; avoid calling secret manager on every probe |
| Redis/shared rate limiter | Architecture-dependent; may be required if every send must obey distributed limits | If Redis fails, you may pause sending while still accepting/saving to outbox |
| Slack Web API | Usually excluded from readiness for pods with a durable outbox | A Slack outage should grow the backlog, not eject every pod from Service |
| Incoming Webhook | Usually monitored separately like Slack API | No side-effect-free ping exists; test sends create real messages |
| On-call/paging system | Depends on the app's role | May be an auxiliary channel that does not block notification ingestion |

Do not mark readiness `DOWN` simply because one route or workspace has a credential error. In multi-workspace setups, one revoked installation does not prevent the rest of the service from accepting work. That specific route can transition to `BLOCKED`/`NEEDS_REAUTH` while other tenants keep running.

## Configuring Spring Boot Actuator

Spring Boot Actuator supports health groups for liveness and readiness. Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
        slack:
          include: slackDependency
```

If the app relies on a required broker to receive events, add its health contributor to the readiness group. Never add `slackDependency` to liveness. Only add it to readiness if the service contract strictly requires Slack availability before accepting requests and the app has no outbox/queue buffer.

With Spring Boot Actuator, endpoints typically look like:

| Endpoint | Purpose |
|---|---|
| `/actuator/health` | Aggregate status |
| `/actuator/health/liveness` | Liveness probe |
| `/actuator/health/readiness` | Readiness probe |
| `/actuator/health/slack` | Custom health group for Slack dependency |

Group and contributor names must match the real configuration. Health endpoints must be selectively exposed and protected via network policy, a separate management port, or proper authentication. Never enable `show-details: always` on publicly reachable endpoints. Never expose tokens, webhook URLs, channel lists, or raw exceptions in health details.

## Kubernetes Probes

Example Pod spec separating startup, liveness, and readiness:

```yaml
spec:
  containers:
    - name: slack-notification
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 5
        failureThreshold: 24
      livenessProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
```

The startup probe gives the application sufficient initialization time; until the startup probe succeeds, Kubernetes holds off normal liveness/readiness enforcement. The example above is only a baseline; select `failureThreshold`, `periodSeconds`, and timeouts from measured startup duration. Internal health endpoints must return quickly and must not depend on an HTTP call to Slack.

Do not configure a probe timeout vastly longer than the probe period. A health endpoint hanging while waiting on Slack causes Kubernetes to judge the pod unhealthy even while the JVM is handling other work fine.

## Do Not Run Slack Checks on Every Health Request

Kubernetes may invoke readiness multiple times per minute per pod. If every request called `auth.test`, 20 pods on a 5-second interval would generate hundreds of check requests per minute serving zero notifications.

Split the design into two parts:

1. **Probe scheduler:** proactively checks Slack at a low cadence with bounded timeouts and concurrency.
2. **Health endpoint:** reads the latest cached snapshot from memory or local cache and returns immediately.

As a result, health endpoints typically finish in a few milliseconds without issuing new Slack requests. Snapshots should include `checkedAt`, status, error category, and data age so operators know whether results are fresh or stale.

## Choosing the Right Slack Check

Not every check method proves the same thing:

| Check Method | What It Confirms | What It Does Not Confirm |
|---|---|---|
| DNS/TCP/TLS to Slack host | Network path and TLS handshake to host succeed | Valid token, channel permission, or message delivery |
| Slack Web API `auth.test` | Token is accepted and Slack returns auth context | Bot has permission to post to a specific channel or user received message |
| `chat.postMessage` to test channel | Bot can post a message into the test channel at check time | All other channels/tenants work; users received push notifications |
| Incoming Webhook canary | Specific webhook URL can post a test message to its bound destination | Other webhooks work; side-effect-free operation |
| Observing real deliveries | Actual notifications succeeded/failed | Might miss unused routes if traffic is low |

`auth.test` is lighter than posting messages, yet it is still an authenticated Web API call. Call it only on a bounded schedule. It does not prove `chat.postMessage` can post to a private channel or a channel the bot has not joined.

Incoming Webhooks have no general, safe, message-free ping operation. Sending a request to a webhook posts content. Do not hit a webhook URL with an empty body, post dummy payloads to production channels, or rely on HTTP HEAD as proof a webhook works unless the endpoint explicitly defines a HEAD contract. Observe real deliveries or send intentional canaries to a dedicated test channel.

## Designing Probes with Timeouts, Caching, and Bounded Concurrency

Probes require independent safeguards:

- Short connect and response timeouts, e.g., 1–2 seconds depending on network/SLO.
- Infrequent check intervals, e.g., every 30–120 seconds, with jitter so pods do not fire simultaneously.
- At most one active probe per installation or probe key.
- Cap how many installations are checked per cycle; never sweep tens of thousands of workspaces at once.
- Cache results with `checkedAt` and an explicit stale threshold.
- Back off when Slack returns `429`, `5xx`, or network errors; obey `Retry-After`.
- Never retry continuously inside the health endpoint.

Example snapshot:

```java
public record SlackProbeSnapshot(
    boolean available,
    String errorCategory,
    Instant checkedAt
) {}
```

Snapshots must not store tokens, raw response bodies, webhook URLs, or message text. `errorCategory` should be a bounded enum/set such as `AUTH`, `RATE_LIMIT`, `NETWORK`, `TIMEOUT`, `SERVER`, or `UNKNOWN`.

### Scheduler Preventing Overlapping Probes

Simple example using `AtomicBoolean` to prevent two concurrent checks in the same instance:

```java
@Component
public class SlackProbeScheduler {
    private final SlackProbeClient probeClient;
    private final AtomicReference<SlackProbeSnapshot> snapshot =
        new AtomicReference<>();
    private final AtomicBoolean inFlight = new AtomicBoolean(false);
    private final Clock clock;

    public SlackProbeScheduler(SlackProbeClient probeClient, Clock clock) {
        this.probeClient = probeClient;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString = "${notification.slack.probe.fixed-delay-ms:60000}")
    public void refresh() {
        if (!inFlight.compareAndSet(false, true)) {
            return;
        }

        try {
            ProbeResult result = probeClient.authTest(Duration.ofSeconds(2));
            snapshot.set(new SlackProbeSnapshot(
                result.available(),
                result.errorCategory(),
                clock.instant()));
        } catch (Exception ex) {
            snapshot.set(new SlackProbeSnapshot(
                false,
                classifySafeCategory(ex),
                clock.instant()));
        } finally {
            inFlight.set(false);
        }
    }

    public Optional<SlackProbeSnapshot> current() {
        return Optional.ofNullable(snapshot.get());
    }
}
```

`SlackProbeClient` must enforce timeouts at the HTTP transport level rather than relying solely on the scheduler. `classifySafeCategory` returns only normalized error codes; never place exception messages or URLs in the snapshot. `fixedDelay` measures from the end of the previous run; in production, add jitter and proper retry/backoff settings.

`AtomicBoolean` only prevents overlap within one JVM. If multiple replicas probe the same installation, they can still call Slack concurrently. Stagger schedules across instances, use a shared lease/distributed scheduler, or elect a single probe leader. Do not add distributed locks needlessly if cadence and volume are tiny, but always sum request rates across all replicas when picking cadence.

### HealthIndicator Reads Only the Snapshot

The health indicator makes no network calls. It reads the cached snapshot:

```java
@Component("slackDependency")
public class SlackDependencyHealthIndicator implements HealthIndicator {
    private final SlackProbeScheduler probeScheduler;
    private final Clock clock;
    private final Duration maxAge = Duration.ofMinutes(3);

    public SlackDependencyHealthIndicator(
            SlackProbeScheduler probeScheduler,
            Clock clock) {
        this.probeScheduler = probeScheduler;
        this.clock = clock;
    }

    @Override
    public Health health() {
        Optional<SlackProbeSnapshot> current = probeScheduler.current();
        if (current.isEmpty()) {
            return Health.unknown()
                .withDetail("dependency", "slack")
                .withDetail("state", "not_checked")
                .build();
        }

        SlackProbeSnapshot snapshot = current.get();
        Duration age = Duration.between(snapshot.checkedAt(), clock.instant());
        if (age.compareTo(maxAge) > 0) {
            return Health.unknown()
                .withDetail("dependency", "slack")
                .withDetail("state", "stale")
                .build();
        }

        if (!snapshot.available()) {
            return Health.down()
                .withDetail("dependency", "slack")
                .withDetail("errorCategory", snapshot.errorCategory())
                .withDetail("checkedAt", snapshot.checkedAt())
                .build();
        }

        return Health.up()
            .withDetail("dependency", "slack")
            .withDetail("checkedAt", snapshot.checkedAt())
            .build();
    }
}
```

In real deployments, externalize `maxAge` into configuration and account for clock skew if snapshots are shared across hosts. Health details should only contain dependency, category, and timestamp. Never expose `team_id`, bot user, tokens, webhook URLs, or response bodies on widely accessible endpoints.

## Calling `auth.test` Safely

`auth.test` verifies the token and auth context of an installation. Fetch the token from the installation store/secret provider; never accept tokens from inbound requests. Example with `WebClient`:

```java
public ProbeResult authTest(String botToken, Duration timeout) {
    SlackAuthTestResponse response = webClient.post()
        .uri("https://slack.com/api/auth.test")
        .headers(headers -> headers.setBearerAuth(botToken))
        .retrieve()
        .bodyToMono(SlackAuthTestResponse.class)
        .timeout(timeout)
        .block(timeout.plusMillis(250));

    if (response == null) {
        return ProbeResult.failure("UNKNOWN");
    }
    return response.ok()
        ? ProbeResult.success()
        : ProbeResult.failure(mapSlackError(response.error()));
}
```

This is an illustrative example; `SlackAuthTestResponse` is an internal DTO mapping JSON `ok` and `error`. Configure connect timeouts, response timeouts, and connection pooling on the HTTP client. Never enable wire logging that prints `Authorization` headers. `retrieve()` can also throw exceptions on error HTTP statuses; catch and classify `429`, `5xx`, timeouts, DNS/TLS, and auth failures separately.

`auth.test` only verifies the token is accepted. If you need to verify posting permissions to a channel, run a separate canary delivery in a preconfigured test channel. Never post a new canary message every time Kubernetes polls readiness.

## Health Checks in a Multi-Workspace Model

With many workspace installations, do not probe all installations per health check. Choose a policy matching your scale:

- **Single internal workspace:** periodically probe the sole installation and cache the snapshot.
- **Fixed set of workspaces:** probe on a staggered schedule, checking one installation or small batch per cycle.
- **Multi-tenant SaaS:** probe only active installations with traffic, capping probes per cycle; use sampling or canaries for a representative set.
- **Workspaces without traffic:** no need to probe continuously just to keep status green; status can be `NOT_RECENTLY_CHECKED`.
- **Revoked installation:** mark the route/installation `NEEDS_REAUTH`; do not turn a single tenant's error into a service-wide liveness failure.

Metric labels should not contain every `team_id`. Aggregate metrics can break down by `workspace_class`, `installation_type`, or `probe_result`; logs can record installation references subject to access controls. This provides visibility without exploding label cardinality by tenant.

## Canary Delivery for End-to-End Verification

`auth.test` does not verify the entire message delivery path. When end-to-end verification is required, use a controlled synthetic canary:

1. Create a dedicated test channel without real users expecting production alerts.
2. Use a test installation/route with least-privilege permissions.
3. Send canary messages on a low cadence, e.g., every few minutes or on operational demand.
4. Use static content without mentions and without customer data.
5. Record `canary_id`, timestamp, and response result; avoid unnecessary duplicate messages.
6. Verify message appearance via an appropriate API/event if deeper confirmation is required.
7. Set dedicated timeouts, rate limits, and alerts for the canary.

A canary is a real message with side effects. Never use production channels or `@here`/`@channel` mentions for synthetic tests. For Incoming Webhooks, this is a much more meaningful delivery test than a fake ping request, provided you accept canary messages posting to the test destination.

A successful canary proves that specific route/installation worked at that moment. It does not prove every workspace, channel, user, or push device works. Do not interpret it as "users received the notification."

## Circuit Breakers and Handling Slack Outages

Health checks must not trigger retry storms. When Slack returns `429`, obey `Retry-After`; on `5xx` or network errors, apply backoff and circuit breakers on the delivery path where appropriate. A circuit breaker shields workers from hammering a failing dependency; it does not need to fail pod liveness.

With an outbox:

- Continue accepting and persisting notifications while the database/broker is healthy.
- Pause deliveries per cooldown or circuit breaker state.
- Persist backlogs and `next_attempt_at` durably.
- Set backlog/retention limits and alert when notification age exceeds SLAs.
- As Slack recovers, transition the circuit through half-open and cap probe request concurrency.

For synchronous delivery without an outbox, return appropriate errors to callers when Slack is unavailable; never pretend delivery succeeded. You can flip readiness to `REFUSING_TRAFFIC` if the service cannot meet its request contract, while weighing the impact of taking all replicas out of rotation and avoiding restart loops.

## Preventing Health Checks from Exposing Credentials or Topology

Health endpoints are frequently scraped by monitoring agents and kubelets. Return only necessary data:

```json
{
  "status": "DOWN",
  "components": {
    "slackDependency": {
      "status": "DOWN",
      "details": {
        "dependency": "slack",
        "errorCategory": "AUTH",
        "checkedAt": "2026-12-13T12:30:00Z"
      }
    }
  }
}
```

This is a sanitized example payload. Never return `bot_token`, webhook URLs, signing secrets, raw OAuth responses, channel lists, tenant names, exception messages, or notification contents. Use `show-details: never` on public endpoints and expose detailed health groups only on administrative networks if needed.

Do not return HTTP `200` for every condition if the kubelet relies on status codes for probe decisions. Spring Actuator maps health statuses to HTTP codes by default; verify mappings if using custom statuses. Avoid poorly configured custom statuses that make groups return unexpected codes.

## Metrics and Alerts for Health/Dependencies

Health endpoints show current state; metrics reveal trends. Track:

| Metric | Meaning |
|---|---|
| `slack_dependency_probe_total` | Total probes by bounded result/category |
| `slack_dependency_probe_duration` | Latency of `auth.test` or canary |
| `slack_dependency_last_success_timestamp` | Timestamp of last successful probe |
| `slack_dependency_snapshot_age` | Age of current snapshot |
| `slack_delivery_errors_total` | Actual delivery errors by method/error class |
| `slack_delivery_backlog` | Number of waiting notifications |
| `slack_delivery_oldest_pending_age` | Age of oldest pending notification |
| `slack_rate_limit_total` | Count of `429` responses received |

Keep labels bounded, such as `probe_type`, `result`, `error_category`, and `workspace_class`. Do not use bot tokens, webhook URLs, notification IDs, or individual team IDs as metric labels.

Alerts should distinguish dependency outages from dead applications:

- Slack probe fails while DB/outbox is healthy: alert on dependency and backlog; do not restart pods.
- Readiness fails because required database cannot write: alert that app cannot durably accept work.
- Liveness fails: investigate JVM/process, deadlocks, or unrecoverable internal errors.
- Canary fails while `auth.test` passes: inspect channel permissions, routing, and posting capability.
- Stale snapshot: inspect scheduler/credential provider; do not assume a Slack outage if probes stopped running.

If Slack is the sole notification channel, Slack outage alerts cannot rely solely on Slack. Maintain an out-of-band alerting path such as PagerDuty, ops email, monitoring dashboards, or an independent alert manager.

## Testing Health Checks

Tests must prove endpoints do not call Slack directly and Slack outages do not trigger unwanted pod restarts:

| Scenario | Expected Result |
|---|---|
| JVM healthy, DB healthy, Slack healthy | Liveness and readiness UP; Slack snapshot UP |
| Slack `auth.test` times out | Slack health DOWN/UNKNOWN per policy; liveness stays UP |
| Slack returns `invalid_auth` | Records AUTH category; installation route marked needs-reauth; no token leaked |
| Slack returns `429` | Probe deferred per `Retry-After`; no tight retry loop |
| Slack `5xx` | Snapshot fails or goes stale; app still accepts into outbox |
| Outbox database down | Readiness DOWN if unable to accept and persist durably; liveness stays UP |
| Broker down | Readiness reflects consumer role and buffering architecture |
| Snapshot missing | Slack health UNKNOWN; endpoint returns quickly |
| Snapshot stale | Slack health UNKNOWN/stale; health request does not call Slack |
| Concurrent readiness requests | Generates zero additional Slack API calls |
| Overlapping probe ticks | Atomic guard or scheduler prevents overlap within instance |
| Multiple replicas | Aggregate probe rate stays within budget; jitter/coordination applied as needed |
| One workspace revoked | Only that route/installation affected; other tenants continue running |
| Incoming Webhook canary | Sent only to test channel, at bounded cadence, with no mentions |
| Health endpoint accessed outside admin network | Exposes no details, credentials, or tenant metadata |

Unit tests for `HealthIndicator` use a fake clock to verify fresh, stale, success, and failure snapshots. Scheduler tests use a mock probe client to verify timeouts, backoff, and non-overlap. Spring Boot integration tests verify `/actuator/health/liveness`, `/readiness`, and `/slack` return expected status groups. Kubernetes staging tests should verify startup probes do not kill slow startups and Slack outages do not eject all pods from Service.

## Pre-Deployment Checklist

- [ ] Liveness checks only process health and unrecoverable internal failures.
- [ ] Readiness reflects capacity to accept and persist work per the service contract.
- [ ] Startup probe has a budget matching real startup time.
- [ ] Slack dependency is monitored separately; health requests never call Slack directly.
- [ ] `auth.test` has timeouts, cadence, jitter, and concurrency limits.
- [ ] Incoming Webhooks are checked only via intentional deliveries/canaries, never fake pings.
- [ ] Snapshots have explicit timestamps and stale policies.
- [ ] A single failing workspace does not drop global readiness in multi-workspace services.
- [ ] Health endpoints expose no tokens, webhook URLs, raw errors, or tenant metadata.
- [ ] `429`, `5xx`, timeouts, and circuit breakers have explicit policies.
- [ ] Backlog and oldest pending age are monitored.
- [ ] Fallback alerting channel exists when Slack is unavailable.

## Implementation Principles

- Separate liveness, readiness, and startup according to the exact question each probe answers.
- Keep Slack out of liveness; with a durable outbox, typically keep Slack out of readiness too.
- Include database/broker in readiness when they are mandatory dependencies to accept or persist work.
- Probe Slack on a bounded schedule; health endpoints only read cached snapshots.
- Use `auth.test` to check token/auth context, not as proof of posting access to every channel.
- For Incoming Webhooks, use test-channel canaries or observe real deliveries; never emit messages per probe.
- Enforce timeouts, jitter, concurrency limits, cache freshness, and backoff.
- Across many workspaces, probe via sampling/staggered schedules and isolate failures per installation.
- Never return credentials or internal data in Actuator details.
- Monitor probes, deliveries, rate limits, and backlogs; maintain Slack-independent alerting.
- Test outages, stale snapshots, multiple replicas, and Kubernetes probe behavior.

Application health checks and bounded Slack dependency checks separate healthy processes from Slack service disruptions. When liveness/readiness accurately reflect application capabilities and Slack is monitored separately via low-cadence, bounded-timeout probes, Java/Spring systems avoid cascading restarts, probe storms, and mistaking a single workspace error for total service failure.
