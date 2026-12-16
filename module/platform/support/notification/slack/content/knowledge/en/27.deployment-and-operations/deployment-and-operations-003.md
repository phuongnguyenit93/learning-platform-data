# Estimating Throughput by Workspace, Channel, and Slack Load Capacity

## Slack Throughput Is Constrained at Multiple Layers

When designing a notification service, the application's worker count or requests per second is not the actual delivery throughput. Slack enforces limits by method and workspace; posting messages also carries per-channel pacing guidance. Meanwhile, the application has its own limits on queues, workers, HTTP connections, databases, and retry processing.

Therefore, estimate throughput layer by layer and choose the smallest limit as the operational ceiling. A Spring Boot cluster may handle thousands of requests per second yet should still emit messages to a single channel at the sustainable pace Slack allows.

Three questions must be answered:

1. **How many messages per second or per minute does each channel need to receive?**
2. **Does the total request count for a given Slack method within a workspace/app stay within current quotas?**
3. **Can the application queue, throttle, retry, and drain backlogs without losing ordering or creating duplicate messages?**

```mermaid
flowchart TD
    A[Business events] --> B[Fan-out and destination routing]
    B --> C[Per-workspace/channel queue]
    C --> D[Distributed channel limiter]
    D --> E[Workspace/method limiter]
    E --> F[Workers and HTTP connection pool]
    F --> G[Slack Web API or Incoming Webhook]
    G --> H[Response: accepted / 429 / error / unknown]
    H --> I[Evidence, metrics, and retry schedule]
```

With `SUPPORT_NOTIFICATION_SLACK`, the goal is not to push requests as fast as possible. The goal is to maintain a steady delivery rate, respect Slack limits, prioritize the right alerts, and keep backlog latency within business-acceptable bounds.

## Distinguishing Per-Channel Limits from Workspace/Method Quotas

### Message Posting Rate to a Single Channel

Slack publishes general guidance that applications should limit posting messages to a single channel to roughly **one message per second**. Short bursts may be tolerated, but bursts should not be treated as sustainable throughput or a guaranteed quota. When capacity planning, use roughly one message/second/channel as a conservative baseline for posting messages and verify current Slack documentation for the specific method/transport in use.

This limit applies to the target channel. If a channel receives traffic from multiple event sources or multiple services, total traffic from all sources must be throttled collectively. Each JVM independently limiting itself to one message/second can still exceed the threshold when running multiple instances.

### Rate Limits by Method and Workspace

The Slack Web API enforces rate limits per method. Each method has its own tier/conditions; quotas can vary by app type, app distribution model, and current Slack policies. Do not take the limit of `chat.postMessage` and assume it applies to `conversations.history`, `files.*`, or other methods.

When multiple workers call the same method for the same workspace, they must share a limiter bucket matching Slack's defined scope. Do not assume each channel has an independent Web API quota or that each application instance gets its own quota.

Slack may return HTTP `429 Too Many Requests` with a `Retry-After` header. This value indicates how long to wait before retrying the rate-limited request. Actual Slack responses are the operational source of truth; internal limiters must never override `Retry-After` just because local configuration estimates remaining quota.

### Limits of the Application Itself

Even when Slack has remaining quota, the application may still be bottlenecked by:

- Active worker count and queue pull speed.
- HTTP connection pool, timeouts, and DNS/TLS handshakes.
- Database throughput when recording attempts, evidence, and delivery states.
- Redis or the distributed limiter store.
- CPU/memory for rendering Block Kit, attaching files, or encrypting payloads.
- Source service speed and latency when fetching message data.

Useful throughput is end-to-end throughput accepted by Slack and durably recorded by the application, not the number of tasks started by the executor.

## Throughput Modeling

### Computing Input Traffic from Business Events

Let:

- `E`: average number of business events per second in a workspace.
- `F`: average number of Slack messages generated per event after fan-out.
- `M`: average total message requests per second.

Then:

\[
M = E \times F
\]

If each event produces one message to one channel, `F = 1`. If an incident is sent to the on-call channel, service-owner channel, and management channel, `F = 3`. Account for fan-out before comparing against quotas; event count does not equal Slack request count.

For multiple workspaces, calculate separately per workspace and per channel. One event can produce messages across multiple workspaces, so destination routing must determine the corresponding buckets before sending.

### Per-Channel Limit

For channel `i`, let:

- `λᵢ`: arrival rate of messages for channel i (messages/second).
- `μᵢ`: configured sustainable send rate for channel i.
- `Cᵢ`: planning limit per Slack guidance for that channel.

Choose:

\[
\mu_i \leq C_i
\]

For regular message posting, you can start with `Cᵢ ≈ 1 message/second/channel` as a planning baseline, then lower it for headroom. Do not use short burst tolerance as `Cᵢ` in capacity planning.

### Aggregate Limit by Workspace and Method

Let `W` be the method's request throughput ceiling in a workspace under current quotas, normalized to requests/second over the relevant measurement window. Let `A` be application processing capacity and `H` be infrastructure/HTTP capacity.

For a workspace with multiple channels, total throughput cannot exceed:

\[
T_{workspace} \leq \min\left(\sum_i \mu_i,\ W,\ A,\ H\right)
\]

This is a capacity planning model. `W` is not a universal constant across all Slack methods; obtain quotas from current documentation and observe `429`s in the real workspace/app. If a method uses a per-minute quota window rather than a steady rate, the limiter must model that window accurately rather than simply converting it to requests/second and allowing arbitrary bursts.

For an individual channel:

\[
T_{channel_i} \leq \min(\mu_i,\ W_{remaining},\ A_{remaining})
\]

`W_remaining` and `A_remaining` are the quota/capacity remaining after other channels share the budget. This explains why a single channel can stay below its own limit and still receive 429s because the workspace/method bucket is exhausted.

### Do Not Confuse Concurrency with Throughput

Concurrency is the number of in-flight requests; throughput is the number of completed requests per unit of time. Increasing worker count does not increase Slack's quota. Raising concurrency too high causes bursts, more 429s, more retries, and a larger backlog.

Little's Law helps estimate in-flight request count:

\[
L = \lambda \times R
\]

Where `L` is the average number of in-flight requests, `λ` is throughput, and `R` is average processing time. For instance, if the app sends a steady 4 requests/second and average response time is 0.25 seconds, roughly one request is awaiting a response at any time. This figure sizes the connection pool/workers—it is not a license to send 4 requests/second to Slack.

## Example Throughput Calculation for One Workspace

Suppose the Support workspace has 8 channels receiving alerts. Expected traffic:

| Channel | Average Messages | Arrival Rate |
|---|---:|---:|
| `#support-critical` | 90/minute | 1.50 msg/s |
| `#support-oncall` | 36/minute | 0.60 msg/s |
| `#support-billing` | 18/minute | 0.30 msg/s |
| `#support-platform` | 24/minute | 0.40 msg/s |
| Remaining 4 channels | 12/minute each | 0.20 msg/s each |

Total traffic is:

\[
M = 1.50 + 0.60 + 0.30 + 0.40 + 4(0.20) = 3.60\ msg/s
\]

Against a one message/second/channel baseline, `#support-critical` receives 1.50 msg/s, exceeding the planning pace. This channel needs grouping, digests, rate reduction, or event filtering before sending. The remaining channels sit below the per-channel baseline, but the aggregate 3.60 msg/s must still be checked against the workspace/method quota and application capacity.

Suppose the workspace/method quota verified by the team for that environment allows up to 3 requests/second under the planning model, while application capacity is 10 requests/second. The overall ceiling is then:

\[
T_{workspace} \leq \min(\sum_i \mu_i, 3, 10)
\]

Even if the sum of per-channel pacing allows higher rates, the workspace/method bucket caps it at 3 requests/second. The number 3 here is an illustrative assumption, not a universal quota published by Slack. In a real deployment, substitute the verified method/app/workspace quota.

## Estimating Backlog and Drain Time

When arrival rate exceeds send rate, the queue grows. Let:

- `λ`: message arrival rate (messages/second).
- `μ`: sustainable accepted send rate (messages/second).
- `B`: number of queued messages.

If `λ > μ`, backlog grows by roughly:

\[
\Delta B = (\lambda - \mu) \times t
\]

If event sources stop and the app only drains the backlog, the theoretical minimum time is:

\[
t_{drain} = \frac{B}{\mu}
\]

If new traffic keeps arriving while draining and `μ > λ`, the time to drain the backlog to 0 is approximately:

\[
t_{drain} = \frac{B}{\mu - \lambda}
\]

For example, suppose 1,200 messages are queued. Slack pacing and workspace quota allow 4 msg/s, while 1 msg/s of new traffic keeps arriving during the drain. The net drain rate is 3 msg/s, so:

\[
t_{drain} = \frac{1200}{4 - 1} = 400\ seconds
\]

That is roughly 6 minutes and 40 seconds in an ideal model. In practice, add time for retries, permanent errors, payload rendering, database work, and quota fluctuations. If `μ ≤ λ`, the backlog cannot drain on its own; you must reduce events, coalesce messages, or increase approved destination channels.

### Queue Latency SLOs

Do not just aim for "queue loses no messages." Define maximum latency from event occurrence to Slack acceptance by notification tier. For example:

| Level | Illustrative Target | Policy When Backlog Grows |
|---|---|---|
| Critical | Send within seconds if quota permits | High priority, deduplicate, never bypass limiter |
| High | Within roughly one minute | Prioritized after Critical, preserve entity ordering if needed |
| Normal | Within a few minutes | Group by ticket/channel |
| Digest | On configured schedule | Aggregate into one message instead of emitting each event |

These are illustrative internal SLOs, not commitments from Slack. When the limiter forces a wait, queue age metrics must show how delayed alerts are. Do not dump the entire backlog at once when quota reopens if doing so triggers another burst and 429s.

## Designing Limiters by Workspace and Channel

### Two Limiter Layers Must Coordinate

A practical design uses at least two limiters:

1. **Channel limiter:** paces messages into each channel to maintain a sustainable cadence.
2. **Workspace/method limiter:** paces total requests for a method in a workspace per Slack quota.

Before sending, a worker must hold permits at both layers. If it acquires the channel permit first and then waits a long time for the workspace permit, avoid holding permits or worker slots idle during the wait. A scheduler can compute `next_attempt_at` and only pick up work when both buckets are expected to be ready.

Limiter keys must reflect the exact sharing scope:

```text
workspace:{workspaceId}:method:chat.postMessage
workspace:{workspaceId}:channel:{channelId}:message-post
```

If an app serves multiple workspaces, each workspace gets its own bucket. If multiple instances or services send to the same workspace/channel, they must share buckets or route through a central dispatcher.

### Distributed Limiter

A limiter living only in JVM memory is insufficient for multi-replica deployments. For instance, 4 pods each configured at one message/second/channel can send concurrently, producing 4 messages/second into one channel.

Use Redis with token bucket, leaky bucket, or sliding window algorithms. For a sliding window, an atomic operation needs to:

1. Remove timestamps outside the window.
2. Count permits already issued within the window.
3. If quota remains, add the new timestamp and issue a permit.
4. If quota is exhausted, return the earliest time to retry.

Do not split `GET` and `SET` into two non-atomic operations, as multiple workers will read available quota simultaneously. For per-minute method quotas, pick an algorithm matching the actual rule rather than an arbitrary token bucket if the bucket allows bursts beyond what Slack tolerates.

### Channel Fairness and Priority

One high-burst channel must not monopolize workers and starve other channels. Partition queues by workspace/channel or priority lane, then schedule turns via weighted fair scheduling or weighted round-robin.

Priority rules must preserve these invariants:

- Critical may be processed before Normal while still obeying limiters.
- A channel must not exceed its quota to gain priority.
- Maintain a minimum quota or fairness guarantee for low-traffic channels.
- Digests and duplicate notifications can be coalesced before consuming permits.
- Ordering within the same incident/thread must be preserved if content is sequential.
- Never reroute alerts to another channel just to evade rate limits.

## Grouping and Reducing Requests Before Sending

The best throughput gains usually come from sending fewer messages rather than speeding up HTTP calls.

### Deduplication

If the same incident generates dozens of identical events, you do not have to send dozens of messages. Use a dedup key like `incident_id + notification_type + time_bucket`, then update the existing message or increment a counter in a digest.

Deduplication must have an explicit time window and business rules. Do not merge two distinct Critical alerts merely because they share the same channel or text.

### Coalescing and Digests

For rapidly repeating events like queue status or health checks, batch multiple changes into a periodic message. For example, 50 alerts for the same service within 30 seconds can become one digest reporting occurrence count, start/end times, and a dashboard link.

Do not coalesce events requiring independent action or separate audit trails. Keep source event IDs in internal metadata to trace which events were aggregated.

### Updating Messages Instead of Posting New Ones

If an alert represents the current state of the same entity, you can update the original message via `chat.update` once you have `channel` and `ts`, instead of posting a new message on every transition. However, the update method also has its own rate limit and does not remove the need for its own limiter. Only update messages owned by the app/bot and permitted by policy.

## Handling 429s and Retries in the Throughput Model

HTTP 429 signals that Slack is throttling requests. Upon receiving 429:

1. Read `Retry-After` and compute `next_attempt_at`.
2. Record the attempt and `RETRY_WAIT` status.
3. Update the limiter bucket at the matching method/workspace scope per the response.
4. Do not sleep the worker thread while waiting.
5. Return the delivery to the queue and only pick it up after the cooldown expires.
6. Apply retry budgets and dead-letter policies if errors persist.

Never use a backoff shorter than `Retry-After`. If combining exponential backoff/jitter, the final retry timestamp must be no earlier than what Slack requested. For multiple requests sharing a bucket, apply a shared cooldown so other workers do not trigger consecutive 429s.

### Distinguishing 429 from `ok:false`

The Slack Web API can return HTTP 200 with `ok:false` for method errors such as `not_in_channel`, `channel_not_found`, or `invalid_blocks`. These are not HTTP 429s. Do not trigger a workspace-wide cooldown for these configuration/permanent errors.

Minimum error classification:

| Outcome | Handling |
|---|---|
| HTTP 429 | Obey `Retry-After`, update rate limiter |
| HTTP 5xx | Bounded retry; evaluate unknown outcome if side effect may have occurred |
| Timeout/connection reset | Mark `UNKNOWN` when unsure if Slack received the request; reconcile before retrying |
| HTTP 200, `ok:false` permanent | Fix config/payload/permissions; do not retry indefinitely |
| HTTP 200, `ok:true` | Persist `channel`/`ts` evidence if provided by the method |

Retries generate additional requests and must be counted in offered load. If 20% of requests retry once, 100 business messages generate roughly 120 HTTP attempts. Capacity planning that only counts business events underestimates real load.

## Java/Spring Configuration and Scheduler Example

Configuration can declare internal limits per workspace/channel:

```yaml
slack:
  throughput:
    channel-messages-per-second: 0.8
    workspace-method:
      chat.postMessage:
        requests-per-minute: ${SLACK_CHAT_POST_MESSAGE_RPM}
    worker:
      max-in-flight: 8
    queue:
      max-age-seconds: 300
```

`0.8 msg/s` is an example internal configuration leaving headroom below the channel baseline, not a Slack-mandated figure. `SLACK_CHAT_POST_MESSAGE_RPM` must come from the verified method quota for the active app/workspace; do not hardcode an assumed figure across all apps.

### Separating Policy from Workers

```java
public interface SlackRateLimiter {
    PermitResult acquire(String workspaceId, String channelId, String method);
}

public record PermitResult(
    boolean granted,
    Instant nextAllowedAt
) {}
```

Workers only call the API when a permit is granted. If no permit is available, record `nextAttemptAt` and return the message to the scheduler; do not call `Thread.sleep()` in the worker.

```java
public void dispatch(Delivery delivery) {
    PermitResult permit = rateLimiter.acquire(
        delivery.workspaceId(),
        delivery.channelId(),
        "chat.postMessage"
    );

    if (!permit.granted()) {
        deliveryRepository.deferUntil(delivery.id(), permit.nextAllowedAt());
        return;
    }

    slackGateway.postMessage(delivery);
}
```

The example above illustrates the interface and orchestration flow. In a real implementation, `acquire` must atomically obtain permits from both the channel and workspace/method buckets. If the first permit is granted while the second denies, roll back or design the limiter transaction properly so quota is not wasted. Do not use an in-memory implementation across multiple replicas.

### Updating the Limiter from `Retry-After`

When the adapter receives HTTP 429, it should return a structured error containing method, workspace, status, and retry timestamp. The rate limiter updates the shared cooldown for the throttled bucket. Avoid storing `Retry-After` only on the individual delivery if multiple deliveries share the throttled bucket.

Do not log Authorization headers or tokens in error context. You can log workspace ID, method, retry delay, attempt, and delivery ID per organizational data policies.

## Measuring Actual Throughput

Track these metrics by workspace, method, and channel with appropriate cardinality:

| Metric | Meaning |
|---|---|
| `slack_delivery_accepted_total` | Messages confirmed successful by Slack |
| `slack_delivery_attempt_total` | Total HTTP attempts, including retries |
| `slack_delivery_rate_limited_total` | Count of HTTP 429 responses |
| `slack_delivery_queue_depth` | Number of waiting deliveries |
| `slack_delivery_queue_oldest_age_seconds` | Age of the oldest waiting delivery |
| `slack_delivery_latency_seconds` | Time from event occurrence to Slack acceptance |
| `slack_http_request_duration_seconds` | Latency per individual HTTP request |
| `slack_delivery_unknown_total` | Deliveries where Slack side effect status is unknown |
| `slack_delivery_retry_total` | Retry count by cause |
| `slack_limiter_wait_seconds` | Permit wait duration by bucket |

Do not attach channel IDs, delivery IDs, or message `ts` values as Prometheus labels if cardinality can grow unboundedly. Use structured logs or traces for detailed lookups; metrics should use bounded labels like transport, method, result, and priority.

### Accepted Throughput vs. Attempt Throughput

Measure separately:

- **Attempt throughput:** requests per second sent by the app to Slack.
- **Accepted throughput:** messages/files/schedules per second confirmed successful by Slack per resource type.
- **Business throughput:** business events per second processed or aggregated successfully.

High attempt throughput paired with low accepted throughput usually indicates 429s, permission errors, bad payloads, or retry loops. Business throughput can be lower than accepted throughput if one event fans out to multiple messages, or higher if a digest packs multiple events into one message.

## Load Testing and Capacity Testing

### Start with a Mock Server

Use WireMock or MockWebServer to drive load against the HTTP adapter and verify application capacity without calling real Slack. You can simulate:

- Successful responses with fixed latency.
- 429s with `Retry-After`.
- 5xx, timeouts, and connection resets.
- Slow responses to observe connection pools and queues.
- Simulated error rates to measure retry amplification.

Mock servers measure internal limits and validate schedulers, but do not fully simulate Slack quotas or behavior. Do not use mock results to claim Slack will accept the same throughput.

### Controlled Staging Tests

When verifying real limits, use a staging Slack app/workspace with test channels, least-privilege credentials, and non-sensitive content. Ramp load in small steps, watch for 429s, and stop upon hitting predefined safety thresholds.

Do not run large burst load tests against a production workspace. Do not spread traffic across multiple real channels to evade quotas or spam users. The goal is to measure behavior within permitted bounds, not to bypass Slack limits.

### Capacity Testing Steps

1. Measure baseline with one channel and one worker.
2. Increase workers while keeping the limiter constant to confirm throughput does not exceed the bucket.
3. Add channels within the same workspace to observe aggregate method/workspace quota.
4. Add a second workspace to verify buckets isolate contexts properly.
5. Inject input bursts and measure queue depth, oldest age, and drain time.
6. Simulate 429s and verify all workers sharing the bucket obey `Retry-After`.
7. Simulate timeouts after requests reach the server and verify `UNKNOWN`/reconciliation.
8. Verify priority/fairness so low-traffic channels do not starve.
9. Confirm zero duplicate messages when workers restart or retry.

## Operational Runbook When Throughput Overloads

When queues grow or 429s rise, inspect in order:

1. Identify the affected workspace, method, and channel.
2. Compare arrival rate with accepted throughput and attempt throughput.
3. Check `Retry-After` and limiter cooldowns.
4. Identify hot channels caused by fan-out, duplicate events, or alert storms.
5. Inspect queue age, retry amplification, and worker saturation.
6. Apply dedup/coalescing/digests or reduce frequency for lower-priority notifications.
7. Keep Critical alerts in the priority lane without exceeding quotas.
8. Estimate backlog drain time and communicate affected SLAs.
9. After load subsides, drain gradually so you do not trigger a second burst.

Do not immediately bump worker counts when queues lengthen. If the bottleneck is Slack quota, adding workers only causes more requests to wait or hit 429s. Increase workers only when metrics prove the bottleneck is application capacity and Slack quota headroom exists.

## Pre-Release Checklist

- [ ] Arrival rate is calculated from business events multiplied by average fan-out messages.
- [ ] Traffic is analyzed per workspace and per channel.
- [ ] Channel limiter uses a conservative baseline of ~1 message/second/channel for planning and is verified against current docs.
- [ ] Workspace/method quotas match the exact method, app distribution, and current Slack policies.
- [ ] Multiple replicas share a distributed limiter; not just JVM-local counters.
- [ ] HTTP 429 updates bucket-scoped cooldowns and obeys `Retry-After`.
- [ ] `ok:false` is distinguished from HTTP 429.
- [ ] Retry attempts are included in offered load and governed by a retry budget.
- [ ] Queues enforce appropriate priority/fairness, dedup, and coalescing.
- [ ] Formulas/estimates exist for backlog and drain time based on arrival/accepted rates.
- [ ] Metrics cover accepted throughput, attempt throughput, queue age, 429s, and unknowns.
- [ ] High-cardinality IDs are excluded from metric labels.
- [ ] Primary load tests run against mock servers; staging tests are bounded and isolated.
- [ ] Load tests do not disrupt production workspaces or attempt to circumvent Slack quotas.
- [ ] Runbooks clearly explain how to shed load and drain backlogs safely.

## Conclusion

Estimating Slack throughput requires combining per-channel message posting limits, per-method/workspace rate limits, and the application's own processing capacity. Use roughly one message per second per channel as a conservative planning baseline for posting messages, while verifying method/app/workspace quotas from current Slack documentation and responses; never treat bursts as sustainable throughput. Calculate total messages from event rate and fan-out, take the lowest limit as your ceiling, and estimate queue/backlog behavior using arrival and accepted rates. In Java/Spring, pair channel limiters with workspace/method limiters shared across replicas, obey `Retry-After`, coalesce events, and measure attempt throughput separately from accepted throughput. Load test against mock servers first, then validate only on controlled staging workspaces.
