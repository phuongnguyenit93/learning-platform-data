# Updating Application Messages with `chat.update`

## 1. Why update a sent message?

In a notification system, not every event reaches its final outcome the moment it is triggered. A background job may start, continue processing, complete, or fail. An operational incident may be detected, under investigation, mitigated, and then resolved. If the application posts a new message every time the state changes, the channel fills up with scattered posts and recipients struggle to tell which message shows the current status.

The Slack Web API provides `chat.update` so an application can edit a message it previously posted. Instead of posting a new message for every change, the application updates the original message's content, keeping the same position in the channel or thread. This fits progress notifications, job statuses, and incident lifecycles.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses Incoming Webhooks, the Web API, the Slack SDK, and Block Kit to deliver information to the right recipients. `chat.update` belongs to the Slack Web API; it requires an appropriate token, a channel ID, and the timestamp of the message to update. Updates must target a message that the current credentials have permission to modify.

## 2. How does `chat.update` work?

The `chat.update` method identifies the message to edit using two values:

- `channel`: the channel ID containing the message.
- `ts`: the timestamp of the exact message to update.

The request then provides the new content, typically `text` and/or `blocks`. Slack updates the message in place within the conversation and returns the operation result.

Example request:

```json
{
  "channel": "C012ABCDEF",
  "ts": "1734081300.000200",
  "text": "[SUCCESS] Job EXP-8241 has completed.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Job EXP-8241 has completed*\nProcessed 10,000/10,000 records."
      }
    }
  ]
}
```

The channel and timestamp values above are examples only. `ts` is the string returned by Slack when the message was created; store it as a raw string without converting to a floating-point number, which could lose precision.

`chat.update` is not an operation that searches for messages by content. The application must retain the message reference from the initial post or have a reliable lookup mechanism before updating.

## 3. Storing `channel` and `ts` when creating a message

When posting a message with `chat.postMessage`, Slack returns the channel and timestamp of the newly created message. The application must persist this pair alongside the business identifier so subsequent updates target the right message.

An internal reference record can include:

| Field | Meaning |
| --- | --- |
| `eventId` or `subjectId` | The event, job, or incident represented by the message. |
| `tenantId` | The tenant owning the event. |
| `installationId` | The Slack app installation used to send the message. |
| `teamId` | Verified workspace. |
| `channelId` | Channel containing the message. |
| `messageTs` | Timestamp of the message to update. |
| `threadRootTs` | Root message timestamp if the message is inside a thread. |
| `status` | Message synchronization status in the application. |
| `version` | State version to guard against stale or concurrent updates. |

Example posting a parent message using the Slack SDK:

```java
ChatPostMessageResponse response = slack.methods(botToken)
    .chatPostMessage(request -> request
        .channel(channelId)
        .text("Job EXP-8241 is currently processing.")
    );

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

String messageTs = response.getTs();
String postedChannelId = response.getChannel();

messageReferenceRepository.save(new SlackMessageReference(
    eventId,
    tenantId,
    installationId,
    teamId,
    postedChannelId,
    messageTs,
    null,
    1
));
```

This illustrates the reference persistence flow. In production implementations, persist the reference durably with appropriate transactions/outbox patterns, check `response.isOk()`, and handle scenarios where Slack accepted the message but the application failed to write to the database due to a timeout or process crash.

Do not store the timestamp in an in-memory variable on a single instance if workers can run across multiple instances or restart. All workers must read from the same durable message reference store.

## 4. Updating messages with the Slack SDK for Java

Once you have `channelId` and `messageTs`, the adapter can call `chat.update`. Example:

```java
public SendResult updateTaskMessage(
        String channelId,
        String messageTs,
        String fallbackText,
        List<LayoutBlock> blocks) {

    ChatUpdateResponse response = slack.methods(botToken)
        .chatUpdate(request -> request
            .channel(channelId)
            .ts(messageTs)
            .text(fallbackText)
            .blocks(blocks)
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }

    return SendResult.sent(response.getChannel(), response.getTs());
}
```

Response and builder names must match the Slack SDK version declared in your project. The essence of the request is passing the channel, the timestamp of the message to update, fallback `text`, and the new list of blocks. Never pass `thread_ts` instead of `ts`: `thread_ts` is used to post a reply into a thread; `ts` identifies the specific message to modify.

For text-only messages, you can send `text` without `blocks`. If the previous message had blocks and you want to keep or change the layout, send the desired list of blocks in the update request. Build the new payload representing the full state the application wants to display rather than assuming Slack will merge old fields with new ones.

## 5. Understanding `text` and `blocks` replacement

When updating a message, decide explicitly on both the text content and the layout. Content fields in the update request set the new content of the message. If you omit `text` or `blocks`, the corresponding existing content may be removed according to the method's rules. Therefore, when a message uses Block Kit, include both the fallback `text` and the new `blocks` list on every update.

For example, suppose the current message has a header, fields, and a button. If the application only sends a new `text` in the update request without resending blocks, the old block layout may be cleared. If you intend to turn the message into plain text, that may be desired; if you want to preserve the layout, you must re-render the blocks.

A practical rule is to treat every update as producing the **next complete display state**:

1. Compute the new business state from the authoritative data source.
2. Render fallback `text` for that state.
3. Render all required `blocks`, or explicitly decide the message will be plain text.
4. Send an update request containing all desired content fields.
5. Check the response and record the synchronized version.

Do not use Slack messages as the sole source of business state. The database or source system remains the source of truth; Slack only reflects a presentation of that state.

## 6. Updating root messages and messages inside a thread

A thread can contain a root message and multiple replies. Slack assigns a distinct timestamp to each message. To update the root message, use the root message's timestamp. To update a reply, use that reply's timestamp. In both cases, pass the channel ID containing the message.

| Target | `channel` | `ts` in `chat.update` |
| --- | --- | --- |
| Update a standalone message | Channel containing the message | That message's timestamp. |
| Update a thread's root message | Channel containing the thread | The root message's timestamp. |
| Update a reply inside a thread | Channel containing the thread | The timestamp of the reply to edit. |
| Add a new reply to a thread | Use `chat.postMessage` | Pass `thread_ts` as the root message's timestamp; do not use `chat.update`. |

For example, the application posts the root message "Job started" and saves `rootTs`. When the job reaches a new milestone, the application can update the root message using `ts=rootTs`. If it wants to keep a history of each milestone, it can post replies via `chat.postMessage` with `thread_ts=rootTs`. If a specific reply needs editing, use that reply's own timestamp with `chat.update`.

`chat.update` does not move a message to a different channel or convert a message into a reply of another thread. If you need to post in another channel or thread, create a new message at the proper destination and manage the relationship between the old and new messages in the application.

## 7. Choosing between updating vs. posting a new reply

Both approaches are useful, serving different purposes.

**Updating an existing message** is suitable when recipients only need to see the latest state, such as job progress or the current status of an incident. The channel stays uncluttered with fewer messages, though the detailed history of each intermediate change is no longer visible in that message's content.

**Posting a new reply in a thread** is suitable when milestones need to be preserved—such as starting investigation, identifying root cause, applying mitigation, and recovery. Replies retain the chronological timeline while the channel still holds a single root topic.

You can combine both: update the root message to show the current status while posting replies for milestones that need a historical record or require recipient responses. Avoid both updating and posting replies on every heartbeat or percentage tick, as that still creates noise.

| Scenario | Suitable approach |
| --- | --- |
| Report export job running, only latest status needed | Update the root message at meaningful progress milestones. |
| Production incident with multiple steps and owners | Keep the root message, post replies for key milestones; update root title/status if helpful. |
| Job succeeded or failed | Update status message or post outcome reply depending on history requirements. |
| Need to send content to a different channel | Create a new message in the routed target channel. |

## 8. Permissions and prerequisites for updating messages

`chat.update` requires a token authorized to call the method, and the message must be within the scope the credentials are permitted to edit. In the standard bot model, a bot can update messages posted by that bot itself. A bot cannot arbitrarily edit messages sent by other users simply because it has permission to post in the channel.

Conditions to verify:

- The token belongs to the right workspace/installation containing the message.
- The token has the appropriate scope, typically `chat:write` for message write operations.
- The bot has access to the channel and the message to modify.
- `channel` and `ts` refer to the same message and were not mixed from two separate records.
- The message is not of a type or state that Slack disallows updating, such as an ephemeral message.

If a message was created via an Incoming Webhook, do not assume the webhook URL can be used to call `chat.update`. Incoming Webhooks are a posting mechanism; updating messages requires the Slack Web API with an appropriate token and permissions. If the application needs message lifecycle management, use the Web API from the start or design a mechanism to identify and manage messages via the API.

## 9. Handling responses and common errors

The Slack Web API may return HTTP 200 with the `ok` field in the JSON set to `false`. The adapter must check `isOk()` or the `ok` field and classify errors accordingly:

| Error/symptom | Possible cause | Remediation |
| --- | --- | --- |
| `message_not_found` | Incorrect channel or timestamp, message no longer exists, or token cannot access the message. | Check the reference record, workspace, and channel. |
| `cant_update_message` | Message does not belong to the authenticated bot/user or the message type cannot be updated. | Verify message owner and message type; post a new message if needed. |
| `channel_not_found` | Wrong channel ID or channel does not belong to the token's workspace. | Check channel mapping and installation. |
| `not_in_channel` | Bot is no longer in the channel or lacks required permissions. | Restore permissions/membership and retry according to policy. |
| `missing_scope` | Token has not been granted the required message-write scope. | Inspect OAuth grants and complete re-authorization if needed. |
| `invalid_ts` | Malformed timestamp or unable to resolve message. | Use the exact `ts` string returned by Slack; do not parse as a number. |
| HTTP 429 | Slack rate limit. | Respect `Retry-After`, apply backoff, and cap retries. |

Do not retry permission errors, invalid channels, or unmodifiable messages infinitely. These errors require configuration fixes or falling back to a new-message creation flow. On timeouts, note that Slack may have already applied the update even though the application did not receive a response; read back state if supported or resend the same desired state in a controlled manner.

## 10. State synchronization and handling concurrent updates

A job may be observed or updated by multiple workers almost simultaneously. For example, Worker A sends the status "Processing 80%", while Worker B has already recorded "Completed". If Worker A's request reaches Slack after Worker B's, stale content may overwrite the newer status.

To mitigate this scenario:

1. Each business event or entity has a monotonically increasing state version.
2. Before sending, the worker reads the latest state and its corresponding version.
3. Serialize updates per `messageTs` or business key, or use compare-and-set in the data store.
4. Only allow a newer version to write status to the message.
5. Once Slack confirms, save `lastSyncedVersion` to track which version has been reflected.

Slack `chat.update` should not be treated as an application-versioned compare-and-set operation. If multiple workers send concurrently, the application itself must enforce update ordering. A queue partitioned by message key or a distributed lock can help serialize related updates.

Example state data:

| `messageTs` | `version` | `status` | Meaning |
| --- | ---: | --- | --- |
| `1734081300.000200` | 1 | `RUNNING` | Initial message posted. |
| `1734081300.000200` | 2 | `RUNNING` | Significant progress updated. |
| `1734081300.000200` | 3 | `SUCCEEDED` | Latest completion status. |

If a stale worker is holding version 2 after version 3 has been recorded, that worker must discard the outdated update. Do not rely on request arrival time at Slack to determine which state is newer.

## 11. Retries, timeouts, and safe idempotency

Repeating an update request with the same `channel`, `ts`, and desired content typically converges to the same displayed state. Even so, retries must be controlled to avoid unnecessary load and prevent stale workers from overwriting newer updates.

- For HTTP 429, wait according to `Retry-After` before retrying.
- For network errors or transient server errors, use exponential backoff with jitter and a maximum retry count.
- For `missing_scope`, `cant_update_message`, or `channel_not_found`, stop automatic retries and require permission/configuration fixes.
- For `message_not_found`, verify the reference and message state; only post a new message if business policy allows.
- For timeouts where it is unclear whether Slack received the request, check internally stored state and only resend the latest version.

Log `eventId`, `messageTs`, version, attempt count, and error code for traceability. If the application decides to create a replacement message when the old message cannot be updated, mark the old reference closed and store a link to the new message so subsequent retries do not create additional messages.

## 12. Protecting content during updates

A message may be updated many times as state evolves. Every version of the content must still comply with data policies and the channel's access permissions. Do not introduce sensitive information into an update merely because the initial message posted successfully.

Before rendering a new state, verify:

- The referenced message's tenant and workspace still match the event.
- The channel is still permitted to receive this type of data.
- The new content does not contain tokens, webhook URLs, credentials, or unnecessary personal data.
- Mentions only target verified users/groups authorized to receive the notification.
- Links point to trusted systems with access controls.

If channel permissions change or the message needs to be routed to another destination, do not try to update using the old reference. Apply the routing flow anew, resolve an approved destination, and handle the old message according to retention policy.

## 13. Example lifecycle of a background job

Suppose a user requests report export `EXP-8241`. The application posts an initial message to the reporting channel:

```text
[RUNNING] Job EXP-8241 is currently processing.
Request received; results will be updated in this message.
```

Slack returns `channel` and `ts`. The application saves them along with `tenantId`, `installationId`, and the job ID. When the worker reaches a meaningful progress milestone, the renderer builds new content and calls `chat.update` with the same channel and timestamp. When the job completes, the application updates the message to:

```text
[SUCCESS] Job EXP-8241 has completed.
Processed 10,000/10,000 records in 42 seconds.
Open the details page to download the report.
```

If milestone history needs to be preserved, the application posts replies in the thread instead of overwriting every progress detail on the root message. When a job fails, the message can be updated to `ERROR` with a safe error code and a link to the details page. Do not post stack traces or sensitive data into the channel.

This flow maintains a single easy-to-find message for the current status. The database still stores the job history and all state transitions; Slack reflects only the latest result or selected milestones meant to be shared.

## 14. Testing `chat.update`

Unit tests should verify:

- The application stores the exact `channel` and `ts` from the `chat.postMessage` response.
- Updates use the timestamp of the target message, never substituting `thread_ts`.
- Updating the root message vs. a reply uses the respective timestamp.
- Fallback `text` and `blocks` are rendered completely for the new state.
- Omitted content fields do not inadvertently wipe layout elements meant to be preserved.
- Workers with stale versions cannot overwrite newer state.
- Permission errors and non-updatable messages are not retried infinitely.
- Retries after timeouts do not create duplicate replacement messages outside policy.

Integration tests should use a bot token and a test channel. Create a message posted by the bot, save its `ts`, update it, and verify the message shows the new content while its timestamp remains that message's reference. Separately test scenarios where the bot does not own the message, invalid channels, missing scopes, and HTTP 429 using mocks or an appropriate test environment.

## 15. Pre-production checklist for updates

- [ ] Root message is created via the Web API and the application saves `channel` and `ts`.
- [ ] Message reference is bound to the correct tenant, installation, and workspace.
- [ ] Credentials hold the message-write scope and the app has edit permission on the message.
- [ ] `chat.update` uses the `ts` of the message to edit; `thread_ts` is used only when posting new replies.
- [ ] The renderer sends complete fallback `text` and desired `blocks`.
- [ ] Concurrent updates are serialized or guarded by application-level versioning.
- [ ] Retries respect `Retry-After`, use backoff, and cap attempt counts.
- [ ] Timeouts and ambiguous outcomes are handled to avoid creating duplicate messages.
- [ ] Logs capture event ID, message timestamp, version, and status without secrets.
- [ ] Unit/integration tests cover root messages, replies, permissions, errors, and stale updates.

## 16. Principles to remember

`chat.update` modifies an existing message using its `channel` and its own `ts` timestamp. Store both values immediately after `chat.postMessage`, keep `ts` as a string, and bind the reference to the tenant and installation. For messages in a thread, update the root message with the root timestamp or update a reply with that reply's timestamp; use `thread_ts` when creating a new reply.

Each update should represent the complete desired display state, including fallback `text` and `blocks` if using Block Kit. Verify edit permissions, check the `ok` field in the response, serialize updates, and discard stale versions to prevent overwriting newer state. When timeline history is needed, post replies in the thread; when only current status is needed, update the root message. Choosing properly keeps channels readable and ensures the notification lifecycle accurately reflects business state.
