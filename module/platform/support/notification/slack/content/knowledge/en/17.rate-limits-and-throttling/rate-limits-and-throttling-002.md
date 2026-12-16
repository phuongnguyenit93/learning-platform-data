# Differences Between Message Posting Limits and History or Reply Reading Limits

Slack applies different rate limit mechanisms for posting messages and reading conversation data. Posting messages via `chat.postMessage` or an Incoming Webhook is subject to special posting limits, typically around one message per second per channel, along with an overall workspace-level limit. Meanwhile, `conversations.history` and `conversations.replies` are data-reading Web APIs governed by per-method rate limit tiers and may be restricted much more tightly depending on the type of Slack app.

This distinction is critical when building the `SUPPORT_NOTIFICATION_SLACK` system in Java/Spring. A service can post alerts smoothly yet still get rate-limited when repeatedly reading history to find new messages or fetch thread contents. Conversely, reducing read frequency does not automatically fix sending too many messages to the same channel. Sending and reading flows must be designed with separate throttlers.

## 1. First, Distinguish Sending APIs from Reading APIs

Methods with similar-sounding names perform very different tasks:

| Method | Action | Primary limit type |
|---|---|---|
| `chat.postMessage` | Post a new message to a channel, DM, or thread | Special posting limit per channel and workspace |
| Incoming Webhook | Post a message to the channel bound to the webhook | Per-channel posting limit |
| `conversations.history` | Read a slice of a conversation's message history | Web API tier per method/workspace/app |
| `conversations.replies` | Read the parent message and replies in a thread | Web API tier per method/workspace/app |
| `chat.update` | Update a previously sent message | Update method's tier |

The most common point of confusion is the word "reply" in `conversations.replies`. This method is for **reading** a thread. To **send** a reply to a thread, the application still calls `chat.postMessage` and passes `thread_ts`. Thus, posting a reply to a thread still consumes the channel's message-posting limit; calling `conversations.replies` to load a thread consumes that method's read limit.

Example of two operations with different meanings:

~~~java
// Send a new reply into a thread: this is a message-posting operation.
ChatPostMessageResponse sent = methods.chatPostMessage(request -> request
        .channel(channelId)
        .threadTs(parentMessageTs)
        .text("Database connection recovered."));

// Read thread contents: this is a read API call.
ConversationsRepliesResponse thread = methods.conversationsReplies(request -> request
        .channel(channelId)
        .ts(parentMessageTs)
        .limit(100));
~~~

Do not substitute a send call for a read call or vice versa. The two operations have different purposes, permissions, and rate limits.

## 2. Message Posting Limits: Per Channel and Workspace

Slack describes a special posting limit: normally an app can post roughly **one message per second per channel**. This rule applies to `chat.postMessage`, Incoming Webhooks, and other message-posting methods. Slack allows some short bursts, but if you exceed the rate for an extended period, the app will be rate-limited. Bursts are not a guarantee that every message will be persisted or displayed.

In addition to per-channel limits, Slack maintains an overall workspace-level limit. The `chat.postMessage` documentation describes the workspace-wide limit as a few hundred messages per minute; do not assume a fixed number is a guaranteed quota for every workspace or at all times.

Examples:

- An application sends 10 alerts in rapid succession to `#ops-alerts`. Even though each request is valid, the burst into a single channel can exceed the posting limit.
- An application sends alerts to 10 different channels. Each channel has its own limit, but the combined volume can still hit the workspace-wide limit.
- An application sends replies into a thread in `#ops-alerts`. These are still messages posted in that channel, not a separate quota exclusively for threads.
- An application sends via an Incoming Webhook. Not using `chat.postMessage` does not bypass message-posting limits.

Therefore, you should not create a single global semaphore and assume throttling is handled properly. The sending throttler needs to track at least the target channel and workspace, and handle the aggregate limit when traffic is high.

## 3. Reading Limits: Web API Rate Limit Tiers

Most Web API methods are categorized into tiers. Tiers are enforced per **method, workspace/team, and app**. A general summary from the Slack documentation:

| Tier | Published access baseline | Notes |
|---|---:|---|
| Tier 1 | 1+ request/minute | For strictly limited methods; may allow small bursts |
| Tier 2 | 20+ requests/minute | May allow short bursts |
| Tier 3 | 50+ requests/minute | Common for paginated collection-reading methods |
| Tier 4 | 100+ requests/minute | Higher access level, may still have bursts |
| Special | Varies by method | Has custom rules, such as message posting |

The levels above are minimum thresholds published by Slack for each tier, not a promise that every app always gets that exact request count. Slack may adjust limits and burst behavior. Check the Rate Limits section on each method's reference page before setting production configurations.

`conversations.history` and `conversations.replies` are normally classified as Tier 3. However, you cannot conclude that every app can call these two methods 50+ times per minute: Slack has an exception for commercial apps distributed outside the Slack Marketplace.

## 4. Exception for Commercial Apps Outside the Slack Marketplace

Slack has implemented lower limits on `conversations.history` and `conversations.replies` for commercial apps distributed outside the Marketplace, also known as unlisted apps. For installations within scope of the change, the limit is lowered from Tier 3 to Tier 1:

- At most one request per minute per method per workspace for the app.
- The default and maximum `limit` is 15 messages per request.
- Passing `limit=100` does not increase the result count: Slack still returns at most 15 messages in this restricted group.

Internal customer-built apps and Slack Marketplace-approved apps are not subject to this lowered limit; Slack documentation states they retain Tier 3 and higher result-count limits. For custom/internal apps, the FAQ documentation mentions 50+ requests/minute and up to 1,000 messages per request.

It is important to distinguish app and installation types:

| Application type | How it applies to history/replies |
|---|---|
| Internal customer-built app within the organization's own workspace/org | New unlisted-app limits do not apply |
| Slack Marketplace-approved app | Retains Tier 3 |
| Commercial unlisted app within policy scope | Tier 1, one request/minute and at most 15 messages/request |
| App with legacy installations or transitional distribution status | Check announcements and policies applicable to the specific installation |

**Note on identifying legacy installations:** Slack documentation has varying transition descriptions across the changelog, FAQ, and per-method reference pages regarding whether unlisted installations created prior to May 29, 2025 remain exempt and the exact rollout timeline. Do not assume an exemption based solely on the app installation date. Verify the app type, specific installation, and official Slack notices received. When unconfirmed, design reading flows conservatively at one request/minute and 15 messages/request to avoid relying on a higher quota.

These limits target the two conversation-reading methods and do not mean `chat.postMessage` is also moved to Tier 1. The message-posting flow still follows the special posting limit.

## 5. Why Do History and Replies Have Separate Limits?

`conversations.history` can read many messages in a conversation. `conversations.replies` can retrieve the entire content of a thread. If an app calls these two methods continuously across many channels, it can harvest a large volume of conversation content, including internal or sensitive data.

Slack limits these two methods to reduce bulk conversation data harvesting by apps not approved on the Marketplace. Thus, reading limits are not just for keeping API infrastructure stable; they also relate to protecting workspace data.

Before using history to build a feature, ask what the application actually needs:

- The entire channel history?
- Only new messages since the last sync?
- A specific thread that a user is currently handling?
- A business state already stored in the application's database?
- A notification of a new event pushed by Slack to the app?

Many use cases only need a small piece of context. Do not download the entire channel history if the application only needs to know that an incident was just created or a thread just received a reply.

## 6. Pagination: Every Page Is a Request

Both `conversations.history` and `conversations.replies` support cursor-based pagination. Each API call to fetch the next page is still a request and consumes the corresponding method's quota.

Example of reading history with a cursor:

~~~java
ConversationsHistoryResponse page1 = methods.conversationsHistory(request -> request
        .channel(channelId)
        .limit(100));

String nextCursor = page1.getResponseMetadata() == null
        ? null
        : page1.getResponseMetadata().getNextCursor();

if (nextCursor != null && !nextCursor.isBlank()) {
    ConversationsHistoryResponse page2 = methods.conversationsHistory(request -> request
            .channel(channelId)
            .limit(100)
            .cursor(nextCursor));
}
~~~

For apps limited to 15 messages/request, set `limit` to no more than 15 and plan the number of pages needed in advance. If you need to read 60 messages, at least four requests are required; at one request/minute, fetching all data can take several minutes. Do not call all pages concurrently with `CompletableFuture.allOf`, as that does not increase the quota.

For threads, `conversations.replies` requires `channel` and `ts`. `ts` must be the timestamp of the parent message or a valid message in the thread. The response may include `has_more` and `response_metadata.next_cursor`; if more pages exist, subsequent calls also consume `conversations.replies` read quota.

Setting a larger `limit` does not reduce the number of requests if the actual response is capped by the app's policy. Conversely, setting the limit too small can force the application to paginate more times than necessary.

## 7. Example Design with Two Separate Throttling Streams

A notification service should have two independent processing streams:

~~~mermaid
flowchart TB
    E[Business event] --> SQ[Send queue]
    SQ --> SR[Sender throttle]
    SR --> POST[chat.postMessage / Incoming Webhook]
    POST --> SC[Per-channel and workspace posting limits]

    REQ[Need conversation context] --> RQ[Read queue]
    RQ --> RR[Read method limiter]
    RR --> HIST[conversations.history]
    RR --> REPL[conversations.replies]
    HIST --> RC[Per-method, per-workspace, per-app tiers]
    REPL --> RC
~~~

The send stream needs to be throttled by channel and workspace. The read stream needs to be throttled separately by method and workspace/app. Do not use a single shared counter for all APIs, because reading history does not consume the same bucket as posting a message.

Example internal quota configuration:

| Throttle key | Applies to | State to track |
|---|---|---|
| post:{workspace}:{channel} | Posting messages to a channel | Next eligible send timestamp |
| post-workspace:{workspace} | Total messages sent in the workspace | Message count in the time window |
| history:{workspace}:{app} | Reading history | Next call timestamp, app tier |
| replies:{workspace}:{app} | Reading threads | Next call timestamp, app tier |

The keys above are suggested internal design keys, not published Slack bucket names. You can use Redis or a scheduled queue to share state across multiple instances. For a single-instance application with low traffic, a local scheduler may suffice, but you must switch to shared coordination when scaling horizontally.

## 8. Handling HTTP 429 and Retry-After

When exceeding rate limits on Slack's HTTP-based APIs, the response is typically `HTTP 429 Too Many Requests` with a `Retry-After` header containing the number of seconds to wait before retrying.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

The application needs to:

1. Read `Retry-After` from the response.
2. Calculate the earliest retry timestamp.
3. Put the request into a waiting queue instead of calling again immediately.
4. After the wait time, retry under a bounded retry policy.
5. Record the method, workspace, channel (if posting a message), wait duration, and retry count.

According to Slack documentation, when a method is rate-limited in a workspace, subsequent calls to **the same method on that workspace** are restricted for the indicated duration. Other methods in that workspace and the same method in other workspaces are not automatically blocked by that response. Therefore, do not halt the entire Slack integration just because a history call returned 429.

For message posting, respect the retry time returned by Slack and continue throttling per channel. If you simply wait until the pause ends and flush the entire queue at once, the application may immediately hit the limit again.

Do not retry infinitely. Use a maximum attempt count, backoff, and jitter for transient errors without `Retry-After`. Missing scopes, revoked tokens, non-existent channels, or invalid payloads must have their root cause fixed before resending.

## 9. Throttling Outbound Messages in Java/Spring

When using the Slack Java SDK, distinguish between two clients:

- `MethodsClient` is the synchronous client. According to the Java Slack SDK guide, this client sends requests immediately and does not proactively queue them for rate-limit throttling.
- `AsyncMethodsClient` has an internal queue and provides better rate-limit tracking. It can delay requests to avoid exceeding limits and automatically retries HTTP 429 responses by default.

Example of creating an async client:

~~~java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);

AsyncMethodsClient methods = slack.methodsAsync(botToken);

CompletableFuture<ChatPostMessageResponse> result =
        methods.chatPostMessage(request -> request
                .channel(channelId)
                .text("Database connection recovered."));
~~~

For high-volume message-sending flows, the async client helps queue requests rather than firing all of them at once. However, the queue inside the SDK does not replace an application's outbox or durable queue design. If the JVM stops, unprocessed work in the in-memory queue can be lost.

If you want to manage HTTP 429 yourself instead of letting the SDK retry, you can enable `rejectRateLimitedCalls` in `MethodsConfig` before creating the client:

~~~java
SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
AsyncMethodsClient methods = slack.methodsAsync(botToken);
~~~

When this option is enabled, calls receiving HTTP 429 complete exceptionally. The application can inspect the response and `Retry-After` header to reschedule. This option adjusts how the async methods client handles HTTP 429; it does not turn HTTP 200 API errors with `ok=false` into rate-limit exceptions.

Whether using SDK auto-retry or self-managed retries, only one layer should own the retry policy. Avoid having the SDK, `WebClient`, and workers all retry independently, causing request volume to grow exponentially.

## 10. Coordinating Rate Limits Across Multiple JVMs

By default, the Slack Java SDK's metrics datastore uses in-JVM memory. If the application runs multiple pods, each pod only sees traffic generated by that pod itself. A local throttler can therefore underestimate the app's total traffic to a workspace.

The Slack Java SDK supports several configuration options:

- Use `MemoryMetricsDatastore(numberOfNodes)` when the number of nodes running the same app is known and fixed, so the SDK accounts for multi-node scale as configured.
- Use `RedisMetricsDatastore` to aggregate metrics across a shared Redis datastore among nodes.
- Use the same executor/configuration appropriately for API clients of the same Slack app to share metrics per the SDK design.

Example Redis configuration:

~~~java
SlackConfig config = new SlackConfig();

JedisPool jedisPool = new JedisPool("redis-host", 6379);
config.getMethodsConfig().setMetricsDatastore(
        new RedisMetricsDatastore("slack-rate-limit", jedisPool));

Slack slack = Slack.getInstance(config);
AsyncMethodsClient methods = slack.methodsAsync(botToken);
~~~

This is a conceptual example; you must configure pooling, timeouts, authentication, and the Redis client lifecycle according to your deployment environment. A Redis datastore lets nodes share throttling metrics. It does not replace a durable queue, idempotency, or handling uncertain send outcomes.

If not using a shared datastore, build a dedicated distributed limiter or cap the number of nodes and allocate quotas deliberately. Do not let each instance assume it owns the entire workspace quota.

## 11. Throttling Incoming Webhooks

Incoming Webhooks are also subject to message-posting limits of roughly one message per second per channel. Because a webhook URL is typically bound to a fixed channel, the application can use a destination key to identify the corresponding throttle bucket.

A simple design:

1. Receive business event and persist to send queue/outbox.
2. Resolve the configured webhook destination.
3. Wait until the channel's bucket allows sending.
4. POST the JSON payload.
5. Process the HTTP response; if 429, read `Retry-After`.
6. Record the send result and schedule a retry for transient errors.

Incoming Webhooks do not use `AsyncMethodsClient`, as that client is for Slack Web API methods. If sending webhooks with Spring `WebClient`, the application must build its own queue/throttle and manage retries. Do not assume that switching from the Web API to webhooks eliminates rate limits.

## 12. Reducing History and Replies Read Calls

For apps limited to one request/minute and 15 messages/request, continuous polling is unsuitable. Design around minimal data requirements:

- Use the Events API to receive new messages/replies via push instead of continuously polling history.
- Persist received events in the database and use internal state to display the latest information.
- Call `conversations.replies` only when a user or use case genuinely needs thread contents.
- Use `oldest`, `latest`, and `cursor` to read a narrow data window or paginate in a controlled way.
- Store synced cursors and timestamps to avoid re-reading the same history segment.
- Coalesce read requests for the same workspace/method when possible instead of multiple workers loading the same thread simultaneously.
- Cache read results for a duration matching the freshness required by the business.

The Events API also has its own limits; it is not an unlimited bypass. However, receiving new events is usually much more efficient than repeatedly re-downloading entire channel histories to detect changes.

Do not store more conversation history than required and permitted by access scopes. The low rate limits on history and replies are a strong reason to design the application around specific context and minimal data.

## 13. Illustrative Scenarios

### Scenario A: Sending 30 Alerts to One Channel

A monitoring system detects 30 errors in the same minute and wants to send 30 messages to `#ops-alerts`. Firing them simultaneously can hit the per-channel limit. Similar errors should be aggregated into a summary message, or individual alerts queued to be sent at an appropriate pace. If updates belong to the same incident, you can send one parent message and add replies in a thread, but each reply is still a message posted in the channel and must be throttled.

### Scenario B: Reading 200 Messages in a Thread

A worker calls `conversations.replies` with `limit=200`. For an app eligible for Tier 3, the method can return many results per current reference limits. For an unlisted app restricted to Tier 1, Slack returns at most 15 messages; pagination is required and each page is still a request. You cannot solve this by raising the limit to 200 or firing 10 concurrent requests.

### Scenario C: Posting a Message and Reading Back to Verify

After calling `chat.postMessage`, the backend receives a successful response. There is no need to immediately call `conversations.history` just to find the message that was just sent if the response already contains `channel` and `ts`. Store those two values alongside the internal event ID. Only read history or replies when the use case genuinely requires conversation data.

### Scenario D: A Worker Gets 429 on History While New Messages Need Sending

If `conversations.history` receives a 429, reschedule only the read stream for that workspace/method. The `chat.postMessage` stream must still follow its own per-channel and workspace posting limits; a 429 response from history does not mean all Slack methods in that workspace must stop.

## 14. Testing Rate Limits and Retries

Tests should cover both send and read flows, not just verify that a single HTTP request succeeds.

| Scenario | Expected outcome to verify |
|---|---|
| Sending multiple consecutive messages to the same channel | Sender queue paces requests per channel |
| Sending to multiple channels | Each channel is throttled separately while overall workspace controls still apply |
| Sending a reply using `thread_ts` | Still passes through the message-posting throttler |
| Calling `conversations.history` | Uses the method's dedicated read bucket |
| Calling `conversations.replies` | Uses the method's dedicated thread-read bucket |
| Rate-limited unlisted app | `limit` does not exceed 15 and call schedule respects the one-request/minute policy |
| Receiving HTTP 429 with `Retry-After` | Does not retry before the allowed timestamp |
| History receives 429 | Other methods and other workspaces are not mistakenly halted |
| Multiple JVMs sending simultaneously | Limiter/metrics do not count only one node's traffic |
| Worker restarts while requests are pending | Outbox/queue preserves jobs to be processed again |
| Timeout after sending a message | Outcome is marked uncertain and reconciled, avoiding blind duplicate sends |

You can use a mock HTTP server or a fake API client to produce 429 responses and `Retry-After` headers. For integration tests, use a test workspace with low traffic; do not generate large bursts on a production workspace to "test how much Slack can handle."

## 15. Pre-Deployment Checklist

- [ ] Distinguished `chat.postMessage` and Incoming Webhooks as message-posting operations.
- [ ] Distinguished `conversations.history` and `conversations.replies` as read operations.
- [ ] Replies sent via `chat.postMessage` still count toward the channel's posting limit.
- [ ] Sender throttles per channel and enforces overall workspace control.
- [ ] Reader has separate buckets per method, workspace, and app.
- [ ] Identified whether the app is internal, Marketplace-approved, or commercial unlisted.
- [ ] Confirmed actual history/replies limits for the installation and did not assume Tier 3.
- [ ] Bounded `limit` and used cursor pagination properly.
- [ ] Avoided continuous history polling when the Events API or caching satisfies the use case.
- [ ] HTTP 429 is handled according to `Retry-After`.
- [ ] Payload/authentication errors are not retried as transient errors.
- [ ] Java SDK uses `AsyncMethodsClient` or a custom queue/throttle when throttling is needed.
- [ ] When running multiple JVMs, metrics/limiters account for cluster-wide traffic.
- [ ] Incoming Webhooks have dedicated throttling when sent via `WebClient`.
- [ ] Tested sending, reading, pagination, 429s, restarts, and multiple instances.

Posting limits protect channels from being flooded with messages; history and replies reading limits control how frequently conversation data is retrieved. By separating the two streams, using each method's proper quota, respecting `Retry-After`, and reducing unnecessary polling, a Java/Spring system can send alerts at the right pace and read Slack context without causing overload or over-collecting data.

## Slack Reference Documentation

- [Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [conversations.history](https://docs.slack.dev/reference/methods/conversations.history/)
- [conversations.replies](https://docs.slack.dev/reference/methods/conversations.replies/)
- [Rate limit changes for non-Marketplace apps](https://docs.slack.dev/changelog/2025/05/29/rate-limit-changes-for-non-marketplace-apps/)
- [Using the Web API with the Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
