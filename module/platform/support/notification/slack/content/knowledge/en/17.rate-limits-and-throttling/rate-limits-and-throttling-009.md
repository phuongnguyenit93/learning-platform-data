# Cross-Checking Current Limits by Method and App Distribution Type

Slack does not apply a single requests-per-minute number to the entire Web API. Each method has its own rate limit tier, calculated per app and workspace; some methods also have special rules per channel or per user. Furthermore, the two conversation-history reading methods—`conversations.history` and `conversations.replies`—also depend on whether the app is installed internally, installed outside the organization as unlisted, or approved on the Slack Marketplace.

This lesson belongs to the **Rate Limits and Throttling** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module covers building a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit, including routing to channels or threads, token protection, rate limiting, retries, delivery failures, and testing. The focus here is on cross-checking current limits per method, installation type, and app distribution model so you can design appropriate API call schedules, avoid HTTP 429s, and avoid confusing history-reading limits with message-posting limits.

This content was cross-checked against Slack Developer Docs on **December 13, 2026**. Rate limits are subject to change; before releasing or tuning production load, re-verify the method's Facts section and the official Rate limits page.

After this lesson, you will be able to:

- Explain Tier 1 through Tier 4 and Special rate limits.
- Identify how Slack classifies internal, unlisted, and Marketplace apps per installation.
- Accurately determine limits for `conversations.history` and `conversations.replies` based on app type and installation date.
- Cross-check tiers for commonly used methods in a Slack notification system.
- Distinguish limits per method, workspace, channel, and user.
- Handle HTTP 429 according to `Retry-After`, pagination, and Slack Java SDK queues.
- Design throttlers in Java/Spring matching the exact rate-limit scopes.

## 1. What Scope Are Rate Limits Calculated On?

For the Web API, Slack evaluates requests per **API method, workspace/team, and app**. The typical rate limit window is one minute. Consequently, the same app can call `users.list` and `conversations.list` in the same workspace under two separate method quotas. If one method is limited in workspace A, the app's other methods in workspace A can still operate; the same method in workspace B is also not automatically blocked.

You can model a standard rate limit key as:

```text
rate_limit_key = (api_app_id, workspace_id, method_name)
```

Slack explicitly states that when an app exceeds a method's limit, the HTTP `429 Too Many Requests` response includes a `Retry-After` header specifying how many seconds to wait before retrying that method. The wait window applies to all tokens issued to that app in the corresponding workspace; switching from a bot token to a user token of the same app does not create a new bucket.

Some methods carry extra special scopes. `chat.postMessage` is throttled per channel and also has an aggregate workspace-level limit. `users.profile.set` has per-user and per-token limits. Therefore, do not lump all requests into one global counter.

## 2. Meaning of Web API Rate Limit Tiers

Slack publishes four standard tiers and a Special tier:

| Tier | Slack published baseline | How to interpret |
|---|---:|---|
| Tier 1 | 1+ request/minute | For low-limit methods; call selectively |
| Tier 2 | 20+ requests/minute | Suitable for routine listing or lookup operations |
| Tier 3 | 50+ requests/minute | Higher limit, common for paginated methods |
| Tier 4 | 100+ requests/minute | Highest baseline quota among the four tiers |
| Special | Varies by method | Custom rules such as per-channel, per-user, or workspace total |

The `+` sign is important: this is the baseline published by Slack, not a promise that every method has a fixed ceiling equal to that exact number. Some methods allow brief bursts; Slack does not publish every exact burst threshold and may adjust throttling behavior. Do not design an application assuming it will always achieve burst throughput.

Slack recommends designing for roughly one request per second for a specific API call. Higher temporary bursts may occur, but there is no guarantee every message in a burst will be persisted or displayed. Tiers are also identical across all Slack plans; workspaces on Free, Pro, Business+, or Enterprise Grid do not automatically receive higher Web API tiers.

The Facts section on each method's reference page is the authoritative source for its specific tier. Re-check when upgrading integration versions, expanding workspace counts, or adding a new API flow.

## 3. Distinguishing Internal, Unlisted, and Marketplace Apps

Slack classifies apps by where they are installed, not merely by whether the distribution toggle is enabled in the dashboard:

| Installation type | Definition | Impact on history rate limits |
|---|---|---|
| Internal app | App installed in the same workspace or Enterprise org where it was created. An app with distribution disabled is always internal; an app with distribution enabled but installed in its home org is also internal. | `conversations.history` and `conversations.replies` retain Tier 3 |
| Unlisted app | App installed in a workspace or org different from where it was created, but not yet reviewed/listed on the Slack Marketplace. | For installations after May 29, 2025, both history methods drop to Tier 1 and at most 15 messages/request |
| Marketplace app | App that has passed review and been approved for listing on the Slack Marketplace. | Both history methods retain Tier 3 |

The same app can be internal in its home workspace and unlisted in a customer workspace. Therefore, do not store a single `isInternal` flag at the codebase level and apply it to every installation. Determine the installation type per workspace being called.

An app approved on the Marketplace retains Tier 3 for both history methods even if its listing is later hidden. Slack recommends the Marketplace as the proper channel for commercially distributed apps; unlisted distribution suits pilots or early testing.

## 4. Special Limits for `conversations.history` and `conversations.replies`

This is the most significant difference by app distribution type. For internal and Marketplace apps, both methods are Tier 3. For unlisted apps installed outside their org after May 29, 2025, they are Tier 1 and return at most 15 messages per request.

| App type at target workspace | `conversations.history` | `conversations.replies` |
|---|---|---|
| Internal app | Tier 3, 50+ requests/minute; max 999 messages/request | Tier 3, 50+ requests/minute; max 1,000 messages/request |
| Marketplace-approved app | Tier 3, 50+ requests/minute; max 999 messages/request | Tier 3, 50+ requests/minute; max 1,000 messages/request |
| Unlisted app installed before May 29, 2025 | Retains Tier 3 per current installation rules | Retains Tier 3 per current installation rules |
| Unlisted app installed after May 29, 2025 | Tier 1: 1 request/minute; default and max `limit` is 15 | Tier 1: 1 request/minute; default and max `limit` is 15 |

For unlisted installations, the rule applies to apps created after May 29, 2025, or older apps newly installed in an external workspace after that date. Prior unlisted installations, internal apps, and Marketplace apps retain Tier 3 per current reference pages. Evaluate per installation: one app can have customers restricted to Tier 1 while its home workspace stays at Tier 3.

The `limit` parameter is the maximum number of messages in a single response, whereas the rate limit is how many calls are allowed in a time window. These two limits are distinct. For example, if a thread has about 1,000 messages:

- With `limit=1000` on a Tier 3 installation, one request can return the whole thread if query conditions match.
- With an unlisted installation capped at `limit=15`, at least `ceil(1,000 / 15) = 67` requests are needed to fetch all data. At one request/minute, collection can take over an hour and depends on pagination, newly arriving messages, and other limits.

You cannot work around Tier 1 by raising `limit` to 100 or 1,000; Slack still returns at most 15. Nor should you issue multiple tokens for the same app and workspace to evade limits, because buckets apply per app/workspace/method rather than per token.

## 5. Tier Reference Table for Commonly Used Methods

The table below summarizes methods commonly used in Slack notification systems. Tiers are baselines; for `conversations.history` and `conversations.replies`, also apply the installation rules from the previous section.

| Method | Current rate limit | Role in notification system |
|---|---|---|
| `conversations.list` | Tier 2: 20+ requests/minute | Discover and list channels; paginate and cache needed lists |
| `users.list` | Tier 2: 20+ requests/minute | List members; omitting pagination may incur stricter limits |
| `users.lookupByEmail` | Tier 3: 50+ requests/minute | Map emails to Slack user IDs |
| `conversations.open` | Tier 3: 50+ requests/minute | Open or resume a DM before sending |
| `conversations.history` | Tier 3 or Tier 1 depending on installation type | Read channel/DM history for reconciliation or sync |
| `conversations.replies` | Tier 3 or Tier 1 depending on installation type | Read threads and replies |
| `conversations.members` | Tier 4: 100+ requests/minute | Fetch conversation member lists |
| `chat.update` | Tier 3: 50+ requests/minute | Update messages managed by the app |
| `chat.delete` | Tier 3: 50+ requests/minute | Delete messages the token is authorized to manage |
| `reactions.add` | Tier 3: 50+ requests/minute | Add reactions to messages |
| `files.list` | Tier 3: 50+ requests/minute | List files by filter |
| `files.getUploadURLExternal` | Tier 4: 100+ requests/minute | Request an upload URL and file ID |
| `files.completeUploadExternal` | Tier 4: 100+ requests/minute | Complete and share uploaded files |
| `chat.postMessage` | Special | Send messages; subject to per-channel and workspace limits |

The tiers above do not pool into one shared quota. For instance, 20 calls to `conversations.list` do not subtract from `users.lookupByEmail`'s Tier 3 quota. However, if multiple replicas call the same method for the same workspace/app, they all draw from that method's bucket.

For methods supporting cursor pagination, published tiers apply when pagination is used. Trying to fetch entire results without paginating may subject the call to stricter throttling. `users.list` is a classic example: use `cursor` and a reasonable `limit` instead of requesting the entire directory in one response.

## 6. Special Rate Limits for Message Posting and Incoming Webhooks

`chat.postMessage` does not belong to standard Tiers 1–4. Slack classifies it as Special tier:

- Typically, an app can post roughly **one message per second per channel**.
- Beyond the per-channel limit, there is an aggregate workspace-level limit of a few hundred messages per minute.
- Slack allows short bursts, but does not guarantee all messages in a burst will be persisted or displayed.

This posting rule applies whether using `chat.postMessage`, Incoming Webhooks, or other posting methods. Incoming Webhooks also share a general limit of roughly one request per second; short bursts may be accepted, but should not be treated as sustained send capacity.

For example, if the system sends 120 alerts to `#support-alerts` within one minute, dispatching them as 120 concurrent HTTP requests can violate per-channel pacing even if the workspace still has quota on other methods. The throttler must key by channel for message-posting flows while also tracking overall workspace traffic.

Other methods with special rules:

| Method or API | Special rule |
|---|---|
| `users.profile.set` | A token cannot update a single profile more than 10 times/minute and can update at most 30 profiles/minute |
| Events API | Maximum 30,000 event deliveries per workspace/team/app per 60 minutes; exceeding triggers `app_rate_limited` |
| Incoming Webhooks | Roughly 1 request/second; brief bursts may occur |

The Events API limit governs event deliveries from Slack to the application's endpoint, not outbound Web API quotas. Do not add these 30,000 event deliveries to `chat.postMessage` or `conversations.history` counts.

## 7. Handling HTTP 429 and Retry-After

When exceeding limits on HTTP-based APIs, including Web API and Incoming Webhooks, Slack returns HTTP `429 Too Many Requests` with a `Retry-After` header. The header specifies the number of seconds to wait before retrying. Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

The application must wait at least 30 seconds before calling the rate-limited method again in that workspace. Never retry earlier than the header value; early retries only trigger additional 429s and add load.

Scoping rules:

1. Pause the rate-limited method for the corresponding app/workspace.
2. You do not need to halt all other methods of the app in that workspace.
3. The same method in other workspaces is not blocked merely because the current workspace hit 429.
4. Use `Retry-After` instead of a hardcoded wait duration.
5. You may add positive jitter after Slack's requested time so multiple workers do not wake up simultaneously; never shorten the wait below the header value.

Slack may return a `ratelimited` error in the API response body. At the HTTP layer, check status 429 and headers. For HTTP 200 responses with `ok: false`, that is typically a business error such as `missing_scope`, `not_in_channel`, or `channel_not_found`; do not treat it as a rate limit merely because the JSON reports failure.

## 8. Throttling by Method, Workspace, and Channel in Java/Spring

A throttler should mirror Slack's exact rate-limit keys. For standard methods, keys take the form `(appId, workspaceId, method)`. For message posting, add `channelId` to control the one-message/second/channel pace. If running multiple replicas, `nextAllowedAt` or `blockedUntil` state must be shared via Redis/database or a central scheduler; a `ConcurrentHashMap` in one JVM cannot throttle across a cluster.

Example key models:

```java
public record MethodRateLimitKey(
        String appId,
        String workspaceId,
        String methodName) {
}

public record MessageRateLimitKey(
        String appId,
        String workspaceId,
        String channelId) {
}
```

A repository or Redis adapter can persist eligible send times:

```java
import java.time.Duration;
import java.time.Instant;

public interface SlackRateLimitStore {
    Instant nextAllowedAt(MethodRateLimitKey key);

    void defer(MethodRateLimitKey key, Instant allowedAt);

    Instant nextMessageAt(MessageRateLimitKey key);

    void deferMessages(MessageRateLimitKey key, Instant allowedAt);
}
```

These are illustrative application interfaces, not Slack APIs. `defer` must update atomically so multiple workers do not read the same free slot and send concurrently. On HTTP 429, workers persist `allowedAt = now + Retry-After` for the exact method/workspace/app. For `chat.postMessage`, the channel throttler also maintains per-channel pacing.

Do not set a single global cap of 20 requests/minute for the entire app, as that throttles Tier 3/Tier 4 methods unnecessarily while still potentially missing the Special rules for message posting. Build per-method buckets and add secondary buckets for special limits.

## 9. Integrating with the Slack Java SDK

The Slack Java SDK provides `MethodsClient` and `AsyncMethodsClient`. The async client has an internal queue and tracks rate limits to throttle requests. Under default configuration, the SDK can automatically schedule retries on HTTP 429 based on `Retry-After`.

There are two ways to organize this:

| Approach | Configuration | Retry responsibility |
|---|---|---|
| Let SDK handle 429 | `rejectRateLimitedCalls=false` (default) | SDK waits per `Retry-After` and retries; worker tracks future and manages deadlines/leases |
| Let worker handle 429 | `rejectRateLimitedCalls=true` | SDK returns rate-limit failure; worker reads `Retry-After`, saves `next_attempt_at`, and reschedules durably |

Example configuring workers to receive HTTP 429s:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

AsyncMethodsClient methods = Slack.getInstance(config)
        .methodsAsync(System.getenv("SLACK_BOT_TOKEN"));
```

When a future completes exceptionally due to 429, the application's adapter must unwrap the SDK exception, extract HTTP status and `Retry-After`, and return a rate-limited outcome to the worker. The worker persists the retry timestamp in the outbox instead of holding a thread via `Thread.sleep`.

Do not let the SDK auto-retry 429s while workers also retry the same response without a shared retry budget. If the SDK owns 429s, workers do not create new retry jobs for internal 429s handled by the SDK. If workers own 429s, enable `rejectRateLimitedCalls` and ensure HTTP clients/proxies do not auto-retry message-creating POSTs. Exact behavior should be verified against the SDK version pinned in your project.

## 10. Pagination and Reducing History Read Calls

Pagination cuts unnecessary calls and stabilizes responses. For cursor-supported methods:

1. Pick a `limit` matching the installation type and required data size.
2. Read `response_metadata.next_cursor`.
3. Fetch the next page only when genuinely needed.
4. Persist checkpoints or cursors so restarts do not re-read from the beginning.
5. Do not run multiple concurrent streams paginating the same collection if they crowd requests into the same bucket.

For `conversations.history` and `conversations.replies`, check installation type before designing synchronization. Unlisted apps restricted to 15 messages/request may be unsuitable for frequent history polling. If the goal is reacting to new messages, consider the Events API to receive push events instead of repeatedly polling history. The Events API has its own limit of 30,000 deliveries/workspace/team/app/60 minutes and emits `app_rate_limited` when exceeded.

Do not call `conversations.history` to verify messages after each send if the application already saved `channel` and `ts` from the `chat.postMessage` response. Persisting message identifiers at send time reduces history reads and lowers the risk of hitting Tier 1 on unlisted installations.

## 11. Example Request Budgeting for a Workspace

Suppose an internal support app needs the following operations in one minute:

| Method | Expected count | Tier or rule | Assessment |
|---|---:|---|---|
| `conversations.list` | 2 | Tier 2: 20+ | Headroom available; cache results to avoid repeated calls |
| `users.lookupByEmail` | 8 | Tier 3: 50+ | Headroom available; cache email/user ID mappings per policy |
| `conversations.open` | 8 | Tier 3: 50+ | Headroom available; reuse known conversation IDs when valid |
| `chat.postMessage` to one channel | 45 | Special: ~1 message/second/channel | 45 messages/minute must still be paced evenly over time, not sent as a burst |
| `files.getUploadURLExternal` | 3 | Tier 4: 100+ | Headroom on URL step; uploading bytes is a separate transfer step |
| `conversations.history` | 2 | Tier 3 internal / Tier 1 new unlisted | Internal app fits easily; new unlisted exceeds 1 request/minute |

This table illustrates budgeting, not a guarantee that every request will be accepted. Account for other workers, shared workspace methods, and bursts. With multiple replicas, combined requests across all replicas must stay within the shared budget.

For `chat.postMessage`, 45 messages/minute averages 0.75 messages/second. Yet if all 45 messages are sent within one second, the app can still violate per-channel pacing. Throttlers must space out send timestamps rather than checking only end-of-minute totals.

## 12. Testing Rate Limits by App Type and Method

Tests must cover both installation configuration and runtime behavior. You cannot test only an internal workspace and assume a customer-distributed app will have the same history quota.

| Case | Verification target |
|---|---|
| Internal app calling `conversations.history` | Method recognized as Tier 3; cursor pagination works |
| Marketplace app calling `conversations.replies` | Method recognized as Tier 3 |
| Post-May 29, 2025 unlisted installation calling history/replies | Tier 1, one request/minute and at most 15 messages/response |
| Older app newly installed in another workspace after that date | New unlisted limits apply at that installation |
| Unlisted app installed before that date | Verify limits on the existing installation; do not infer from a newer installation |
| Same app using multiple tokens in one workspace | Tokens consume the same method/app/workspace bucket |
| Same method across two different workspaces | One workspace's rate limit does not block the other |
| HTTP 429 with `Retry-After` | No retries before the time Slack requested |
| `chat.postMessage` to the same channel | Messages spaced roughly one second/channel |
| `users.list` without cursor | Verify stricter limits compared to paginated flow |
| Default `AsyncMethodsClient` | SDK handles 429s; workers do not duplicate retries |
| `rejectRateLimitedCalls=true` | Workers receive 429 failure and persist durable retry schedule |

Use a mock HTTP server to return HTTP 429 with `Retry-After`, then verify the scheduler does not send early. Use a dedicated sandbox workspace to confirm internal and unlisted installation behavior. Never create large bursts or rate-limit storms in a production workspace.

## 13. Common Design Mistakes

**Using one quota number for every method.** Each method has its own tier; `users.list` and `files.getUploadURLExternal` do not share limits. Pull tiers from each method's Facts.

**Assuming paid Slack plans grant higher tiers.** Slack publishes the same per-method tiers across plans. You cannot raise throughput by upgrading the workspace plan.

**Assuming every non-Marketplace app is Tier 1.** Internal apps retain Tier 3; only unlisted installations within the cutoff date rules are restricted.

**Evaluating distribution at the app level rather than per installation.** One app can be internal in its home workspace and unlisted in a customer workspace. Store installation type per workspace.

**Trying to raise `limit` to bypass the 15-message cap.** New unlisted installations still receive at most 15 messages per request on history/replies.

**Skipping pagination.** Omitting cursors can cause Slack to enforce stricter limits on collection endpoints.

**Limiting requests only per minute.** Message posting also has per-channel pacing; 60 messages/minute total does not mean 60 messages can be sent simultaneously.

**Retrying immediately on 429.** Always read `Retry-After`; early retries continue getting rejected.

**Opening multiple tokens to dodge rate limits.** Buckets are computed per app/workspace/method; different tokens of the same app do not create extra quotas.

**Polling history instead of using event delivery.** If you only need to know when new messages arrive, the Events API can be better suited and reduce history calls.

## 14. Official References

- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: App lifecycle & distribution](https://docs.slack.dev/app-management/distribution/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: `conversations.history`](https://docs.slack.dev/reference/methods/conversations.history/)
- [Slack: `conversations.replies`](https://docs.slack.dev/reference/methods/conversations.replies/)
- [Slack: `conversations.list`](https://docs.slack.dev/reference/methods/conversations.list/)
- [Slack: `users.list`](https://docs.slack.dev/reference/methods/users.list/)
- [Slack: `users.lookupByEmail`](https://docs.slack.dev/reference/methods/users.lookupByEmail/)
- [Slack: `conversations.members`](https://docs.slack.dev/reference/methods/conversations.members/)
- [Slack: `conversations.open`](https://docs.slack.dev/reference/methods/conversations.open/)
- [Slack: `chat.update`](https://docs.slack.dev/reference/methods/chat.update/)
- [Slack: `chat.delete`](https://docs.slack.dev/reference/methods/chat.delete/)
- [Slack: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)

## Conclusion

To throttle Slack properly, inspect rate limits by method and workspace while accounting for the app's installation type. Baseline tiers are Tier 1 at 1+, Tier 2 at 20+, Tier 3 at 50+, and Tier 4 at 100+ requests/minute; `chat.postMessage` and Incoming Webhooks carry special rules of roughly one message/second/channel. `conversations.history` and `conversations.replies` are a critical exception: new unlisted installations are lowered to one request/minute and at most 15 messages/request, whereas internal and Marketplace apps retain Tier 3. Paginate, throttle by the exact app/workspace/method key, add per-channel buckets for message posting, and honor `Retry-After` whenever Slack returns HTTP 429.
