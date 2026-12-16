# `reply_broadcast` and Its Impact on Visibility

## 1. Thread replies and channel visibility

Slack allows an application to post a reply inside a thread using the `chat.postMessage` method and the `thread_ts` field. By default, a reply stays inside the parent message's thread. When you need to bring an update from the thread out to the main channel stream, the application can use the `reply_broadcast` field.

`reply_broadcast` is a Boolean value:

- `false` or omitted: the reply is posted in the thread and is not broadcast to the main channel stream.
- `true`: the reply remains part of the parent message's thread while also being displayed in the main channel stream.

This is a choice about visibility and prominence for a reply. It does not create a new parent message, does not detach the reply from its thread, and does not change the list of members who have permission to view the channel.

In the `SUPPORT_NOTIFICATION_SLACK` system, this field helps control how much information appears in the channel. Detailed updates can stay inside the thread, while major milestones such as confirming service recovery can be broadcast so channel followers notice them easily.

## 2. Distinguishing `thread_ts`, `ts`, and `reply_broadcast`

The three fields serve distinct roles:

| Field | Meaning | How it is used |
|---|---|---|
| `ts` | Timestamp identifying a message issued by Slack | Saved from the response after a successful send; each reply has its own `ts` |
| `thread_ts` | `ts` of the parent message that a reply belongs to | Used to post the reply into the right thread |
| `reply_broadcast` | Controls whether the reply is also posted to the main channel stream | Only meaningful when sending a reply with `thread_ts` |

For example, an incident has a parent message with `ts = "1733834700.000200"`. A reply updating the root cause has its own `ts` and `thread_ts` pointing to the parent message. A subsequent reply can use the same `thread_ts` with `reply_broadcast` set to `true` to announce the recovery milestone to the channel.

Always keep `thread_ts` set to the parent message's `ts`. Never use the most recent reply's `ts` to start a new thread or to broadcast a subsequent reply into the wrong context.

## 3. Default reply behavior: do not broadcast

When there is no need to push every update into the main channel, send the reply with `thread_ts` and omit `reply_broadcast` or set it to `false`.

Example request:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1733834700.000200",
  "text": "Engineering is checking connectivity to the payment gateway.",
  "reply_broadcast": false
}
```

The reply appears inside the original alert's thread. Readers can open the thread to follow progress; the channel does not have to display every update as a prominent message in the main feed.

Cases suited for non-broadcast replies:

- Recording an internal investigation step or intermediate observation.
- Posting regular progress updates while an incident is still in progress.
- Correcting a detail in the thread without interrupting the channel.
- Adding technical context that only people following the thread need to read.
- Logging minor milestones during remediation.

Do not broadcast every reply just to ensure history is preserved. The thread already retains all replies; broadcasting only changes how the reply appears in the channel.

## 4. Broadcasting a reply to the channel stream

When a reply contains information that many channel members need to see, set `reply_broadcast` to `true` alongside the parent message's `thread_ts`.

Example:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1733834700.000200",
  "text": "billing-api has been restored. Error rates have returned to normal and the team continues monitoring.",
  "reply_broadcast": true
}
```

The reply stays inside the thread to preserve incident history while also appearing in the main channel stream for better visibility. This is suitable for broadly relevant updates, such as:

- Confirming that a service has recovered.
- Announcing that the scope of impact has been clearly identified.
- Updating that the incident is mitigated and a workaround is in place.
- Highlighting an important milestone that channel followers need to know immediately.
- Sharing the final outcome or a status requiring handoff.

Broadcasting does not mean every member is guaranteed to receive a push notification. Whether Slack sends push notifications depends on notification settings, mute status, Do Not Disturb mode, mentions, and client behavior. Treat broadcast as surfacing content to the main stream to increase visibility, not as a mechanism guaranteeing recipient read confirmation.

## 5. Impact on channel noise

A channel is where many members monitor events and coordinate. If every reply is broadcast, minor updates can flood the main stream, making new alerts harder to spot.

A simple policy can group updates into three categories:

| Update type | Recommended delivery | Reason |
|---|---|---|
| Investigation details, summarized logs, root-cause hypotheses | Non-broadcast reply | Only people actively following the thread need frequent updates |
| Status changes affecting the team, e.g., mitigated | Consider broadcasting | Key milestone that should be visible in the channel |
| Recovery confirmation or incident closure | Usually broadcast once | Helps the channel see the outcome and conclude the alert lifecycle |

These are reference guidelines. Each team should agree on broadcast criteria based on severity, channel audience, and update frequency. For high-traffic channels, broadcast less frequently and keep detailed information inside the thread.

Do not use `reply_broadcast` as a substitute for event classification or channel routing. If content is meant only for a small group, send it to the appropriate channel instead of broadcasting it into a wide channel.

## 6. `reply_broadcast` does not alter access permissions

Broadcasting only affects how a reply is displayed. It does not change the audience or access control:

- A reply in a thread has the same viewer scope as the channel containing the thread.
- Broadcasting a reply to a channel does not make the channel more public or more private.
- Non-members of a private channel are not granted access simply because a reply was broadcast.
- If the channel is a Slack Connect channel, partner members with channel access can still view broadcast replies.
- Mentions are not an access-control mechanism and do not guarantee the mentioned user has read the message.

Therefore, verify data sensitivity and audience before sending a reply, even when `reply_broadcast` is `false`. A non-broadcast reply can still be opened and read by any channel member. Do not place confidential information in a thread assuming only the sender and parent message creator can see it.

## 7. Combining broadcast with mentions

Mentions such as `<@U012ABCDEF>` draw a specific user's attention; `<!here>` or `<!channel>` notify a broader group according to Slack's rules. `reply_broadcast` separately determines whether the reply appears in the channel stream.

These two mechanisms are independent:

| Combination | Behavior |
|---|---|
| No broadcast, no mention | Reply stays in thread; no recipients are actively pinged |
| No broadcast, with mention | Reply stays in thread with a mention; mentioned users may receive notifications depending on settings |
| Broadcast, no mention | Reply appears in the main stream; no specific users are pinged |
| Broadcast, with mention | Reply appears in the main stream with a mention; evaluate disruption level carefully |

Only use mentions when a user or group genuinely needs to take action. Do not pair `reply_broadcast: true` with `<!channel>` by default; combining both can cause significant disruption.

## 8. Sending `reply_broadcast` with Java/Spring

When calling the Slack Web API directly, add the `reply_broadcast` field to your request DTO and map the exact JSON name with Jackson.

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record SlackReplyRequest(
    String channel,
    @JsonProperty("thread_ts") String threadTs,
    String text,
    @JsonProperty("reply_broadcast") Boolean replyBroadcast
) {}
```

Using `Boolean` instead of `boolean` allows omitting the field altogether when its value is `null`. With `@JsonInclude(NON_NULL)`, the application can pass `null` to let Slack apply its default. If you want the policy to be explicit and easily observable, pass `false` or `true` explicitly.

Example creating a non-broadcast reply:

```java
SlackReplyRequest internalUpdate = new SlackReplyRequest(
    "C012ABCDEF",
    rootTs,
    "Investigating timeout errors from the payment gateway.",
    false
);
```

Example creating a broadcast reply:

```java
SlackReplyRequest recoveryUpdate = new SlackReplyRequest(
    "C012ABCDEF",
    rootTs,
    "Service has recovered and error rates have returned to normal.",
    true
);
```

Then send the DTO via an HTTP client such as `RestClient` or use the Slack Java SDK. With the SDK, set the corresponding property on the `chat.postMessage` request; either way, the payload must contain the parent message's `thread_ts` and the broadcast flag according to policy.

Corresponding JSON for a broadcast reply:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1733834700.000200",
  "text": "Service has recovered and error rates have returned to normal.",
  "reply_broadcast": true
}
```

Do not pass `reply_broadcast: true` on a parent message that has no `thread_ts` expecting it to become a special announcement. This field is for thread replies; for top-level messages, send a standard message.

## 9. Storing broadcast policy in the notification service

Every call site should not decide `reply_broadcast` independently. The notification service can define update types and visibility policy centrally.

Example enum:

```java
public enum IncidentUpdateType {
    INVESTIGATION_NOTE,
    MITIGATION_STARTED,
    SERVICE_RECOVERED,
    INCIDENT_CLOSED
}
```

Illustrative policy:

```java
public boolean shouldBroadcast(IncidentUpdateType type) {
    return switch (type) {
        case SERVICE_RECOVERED, INCIDENT_CLOSED -> true;
        case INVESTIGATION_NOTE, MITIGATION_STARTED -> false;
    };
}
```

This rule ensures workers send the same update category consistently. In real systems, you can factor in severity, audience, channel policy, or team configuration. However, do not allow arbitrary input from an external request to decide broadcasting if the caller is not authorized to override notification policy.

An event model can include:

| Field | Purpose |
|---|---|
| `incident_id` | Internal incident identifier |
| `update_type` | Update category used to select policy |
| `channel_id` | Routed and approved channel |
| `root_ts` | Timestamp of the thread's parent message |
| `broadcast` | Evaluated output of the visibility policy |
| `text` / `blocks` | Reply content |

Keep `root_ts` and `channel_id` in the event data or reference store before workers send replies. Without the parent message, the target thread for broadcasting cannot be determined.

## 10. Incident lifecycle with selective reply broadcasting

For example, a `billing-api` incident can have the following updates:

1. The notification service posts the initial alert to `#billing-ops` and stores `channel_id` along with `root_ts`.
2. A worker sends the reply "Checking payment gateway connectivity" with `reply_broadcast: false`.
3. Once root cause is identified and remediation starts, the worker continues posting replies in the thread; it broadcasts only if the whole channel needs visibility into that milestone.
4. When service recovery is confirmed, the worker sends a reply with `reply_broadcast: true`.
5. When the incident is closed, a final reply can be posted and broadcast if explicit confirmation of lifecycle completion is needed.

```mermaid
flowchart TD
    A[Send initial alert] --> B[Store channel_id and root_ts]
    B --> C[Investigation reply: broadcast false]
    C --> D[Remediation reply]
    D --> E{Does whole channel need update?}
    E -->|No| F[Reply in thread]
    E -->|Yes| G[Reply with broadcast true]
    F --> H[Confirm recovery]
    G --> H
    H --> I[Broadcast outcome if needed]
```

In this model, the thread stores the full timeline while the channel receives only selected milestones. Channel followers can see that the incident has recovered without reading through numerous investigation updates.

## 11. Handling retries and avoiding duplicate broadcasts

A delivery failure can trigger retries. For broadcast replies, duplicate sends can cause the same information to appear multiple times in the channel, creating far more noise than normal replies.

The application should:

- Attach a unique `event_id` to each incident update.
- Persist delivery status per event, such as `PENDING`, `SENT`, `RETRY_WAIT`, `FAILED`.
- Store `channel_id`, `root_ts`, `reply_ts`, and send timestamp once Slack confirms success.
- Avoid creating a new broadcast if the previous attempt had an indeterminate outcome without reconciling first.
- Respect `Retry-After` when Slack returns HTTP 429; use backoff and limit retry attempts for transient errors.
- Avoid infinite automatic retry loops for configuration errors such as `missing_scope`, `not_in_channel`, or `invalid_auth`.

Do not assume Slack will automatically deduplicate messages based on an application-assigned `event_id`. Deduplication must be managed at the notification service or queue layer. On timeouts, the request may already have been processed by Slack; record an `UNKNOWN` or equivalent state to reconcile before resending a broadcast reply.

## 12. Testing broadcast behavior

Tests should verify both thread content and channel visibility behavior:

1. Post a parent message and save `root_ts`.
2. Send a reply with `reply_broadcast: false`; verify the reply is in the thread and not broadcast to the main stream.
3. Send another reply with `reply_broadcast: true`; verify the reply remains in the thread while also appearing in the main channel stream.
4. Confirm `thread_ts` always points to the parent message, not to a preceding reply.
5. Verify parent messages do not use `reply_broadcast` as a substitute for replies.
6. Verify mentions and broadcasts remain independent to avoid unintended broad mentions.
7. Check the channel's audience, especially if the channel includes Slack Connect members.
8. Simulate timeouts and retries to confirm duplicate broadcasts are not created.
9. Verify logs and metrics do not contain tokens or sensitive data.

In a test workspace, use a dedicated channel and a simulated incident. Observe both the channel timeline and the thread to distinguish the two behaviors. Notification preferences on test accounts can alter push notification delivery; therefore, broadcast testing should focus on message display state and test notification delivery separately if required by the product.

## 13. Common mistakes

- **Broadcasting every reply:** quickly floods the channel with updates; only broadcast milestones of broad value.
- **Assuming broadcast creates a new parent message:** the reply still belongs to the original thread.
- **Using the previous reply's `ts` as `thread_ts`:** references the wrong thread; always keep the parent message's `root_ts`.
- **Assuming broadcast sends push notifications to all members:** push behavior depends on user settings and status; broadcast only surfaces the reply in the channel stream.
- **Treating threads as private:** non-broadcast replies share the same audience as the channel.
- **Using broadcast to grant permissions:** `reply_broadcast` does not alter membership or ACLs.
- **Confusing mentions with broadcast:** mentions notify named recipients; broadcast controls where a reply is displayed.
- **Letting external clients toggle broadcast arbitrarily:** can cause channel noise or expose details to a wide channel; enforce policy server-side.
- **Blindly retrying after timeouts:** can produce duplicate broadcast replies; use event IDs and state reconciliation.
- **Using `reply_broadcast` on parent messages:** this field applies to replies with `thread_ts`, not as a prominence flag for top-level messages.

## 14. Selection principles

Use non-broadcast replies for detailed or frequent updates during incident handling. Use `reply_broadcast: true` when a milestone in a thread needs to be visible in the main channel stream, such as a mitigation notice or recovery confirmation. Keep the parent message's `thread_ts` unchanged, keep broadcast distinct from mentions and access permissions, and enforce policy in the notification service to control channel noise and prevent duplicate sends.
