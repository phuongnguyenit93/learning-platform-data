# Thread reply becomes a new message due to wrong channel, `ts`, or `thread_ts`

When an application intends to reply inside a Slack thread yet the message appears as a new top-level message in the channel, the root cause usually lies in the message reference sent to `chat.postMessage`. A thread reply requires a matching pair of `channel` and `thread_ts`: the channel ID must be the channel containing the parent message, and `thread_ts` must be the timestamp of the original (root) message. If `thread_ts` is omitted, a different message's timestamp is supplied, or a timestamp is paired with the wrong channel, Slack may create a top-level message or reject the request.

Never treat `ts`, `thread_ts`, `event_ts`, and `event_id` as interchangeable names for the same value. `ts` identifies a specific message; `thread_ts` points to the thread's root message; `event_ts` is the event timestamp; `event_id` identifies an event callback. The application should store strongly typed message references, preserve timestamps as exact strings, and validate channel/thread context before sending.

    flowchart TD
        A[Need to send thread reply] --> B[Resolve parent message reference]
        B --> C[Load channel_id and root_ts]
        C --> D{Both values valid?}
        D -->|No| E[Stop: invalid thread target]
        D -->|Yes| F[chat.postMessage with channel + thread_ts]
        F --> G{Slack response}
        G -->|Reply| H[Store reply ts and root thread_ts]
        G -->|Top-level or error| I[Inspect request fields and response]
        I --> J[Fix mapping and run regression test]

## 1. How Slack identifies a thread reply

Slack uses message timestamps to identify messages within a channel. A top-level message has its own `ts`. Once that message becomes the root of a thread, replies reference that timestamp via the `thread_ts` field.

Example root message:

    {
      "channel": "C_SUPPORT",
      "ts": "1712345678.000100",
      "text": "Incident INC-2081 needs attention."
    }

Reply inside the thread:

    {
      "channel": "C_SUPPORT",
      "ts": "1712345690.000200",
      "thread_ts": "1712345678.000100",
      "text": "I am investigating."
    }

In this example:

- `channel` identifies the conversation containing the message.
- `ts` of the root message is `1712345678.000100`.
- `thread_ts` of the reply is also `1712345678.000100`, pointing back to the root message.
- `ts` of the reply is `1712345690.000200`, identifying the newly created reply itself.

When calling `chat.postMessage` to reply to a thread, pass the root message's channel ID and set `thread_ts` to the root timestamp. Never pick the timestamp of an arbitrary message in the channel.

## 2. Distinguish `ts`, `thread_ts`, `event_ts`, and `event_id`

These fields look similar yet carry distinct meanings:

| Field | Meaning | Use as `thread_ts`? |
|---|---|---|
| `message.ts` | Timestamp identifying a specific message | Yes, if that message is a top-level/root message |
| `message.thread_ts` | Root timestamp of the thread a reply belongs to | Yes; this is the value to use when handling an existing thread reply |
| `event_ts` | Timestamp related to when the event was emitted | No |
| `event_id` | ID of the event callback | No |
| `response.ts` | Timestamp of the message just created by an API call | Only as root if that response created a top-level message; if the response was a reply, it is the reply's timestamp |
| `message_ts` in interaction container | Message timestamp attached to an interaction context | Use only after verifying whether that message is a root or a reply |

A common mistake is copying `event_ts` or the latest reply's timestamp into `thread_ts`. That value may not be the root message. Another mistake is using the previous reply's `response.ts` as the root for the next reply; Slack threads are not arbitrarily nested trees. Keep the same root `thread_ts` throughout the entire conversation.

## 3. Rules for resolving the root timestamp from a message

When receiving a message object from the Events API or Web API, determine the root timestamp using these rules:

1. If the message has a non-empty `thread_ts`, the message is already a thread reply; the root timestamp is `thread_ts`.
2. If the message has no `thread_ts`, the message is top-level; the root timestamp is `ts`.
3. If both are missing, the thread target cannot be determined; mark the reference invalid and do not send as a reply.

Example helper:

    public String resolveRootTs(SlackMessage message) {
        if (message.threadTs() != null && !message.threadTs().isBlank()) {
            return message.threadTs();
        }
        if (message.ts() != null && !message.ts().isBlank()) {
            return message.ts();
        }
        throw new MissingMessageReferenceException();
    }

Model/accessor names depend on how the application parses Slack payloads. The key rule is prioritizing `thread_ts` when a message is already inside a thread, and using `ts` as root only when the message is top-level. Never overwrite an existing root with a reply's timestamp.

If a payload includes a root object or another message reference field provided by a specific API, verify the exact payload schema against `thread_ts`. Never infer the root solely from field position or internal variable names.

## 4. `chat.postMessage` must include both `channel` and `thread_ts`

Example sending a reply with the Slack Java SDK:

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request
            .channel(parentChannelId)
            .threadTs(rootThreadTs)
            .text("I have acknowledged the incident and am investigating.")
    );

Both values must originate from the same parent message reference:

- `parentChannelId`: the channel ID containing the root message.
- `rootThreadTs`: the `ts` of the root message or the `thread_ts` resolved from a reply.

Never pair a channel taken from one delivery record with a timestamp taken from a message in another channel. Also never send `thread_ts` as an empty string, a stringified `"null"`, or a timestamp whose format has been altered.

If you intend to post a top-level message, explicitly omit `thread_ts`. If you intend to post a thread reply yet cannot resolve the root, fail with a configuration/reference error; never silently drop `thread_ts`, as doing so turns a routing bug into a stray top-level message in the channel.

## 5. Why do replies appear as new messages?

Inspect the following causes:

| Cause | What happens | Remediation |
|---|---|---|
| `thread_ts` omitted | `chat.postMessage` creates a top-level message | Supply the verified root timestamp |
| `thread_ts` is empty or null | SDK omits the field or Slack ignores it | Validate before calling; disallow empty thread targets |
| `event_ts` used | Value does not identify the root message | Use `message.ts` or `message.thread_ts` depending on message type |
| Latest reply's `ts` used | Timestamp is not the thread root | Extract `thread_ts` from replies and preserve the root throughout |
| Different channel ID used | `channel`/thread pair are not in the same conversation | Obtain the channel ID from the same message reference |
| Channel name used instead of ID | Resolver may pick the wrong channel or workspace | Store verified channel IDs |
| Mapping overwrites with `response.ts` | Reply timestamp gets saved as parent/root timestamp | Separate `root_ts` and `last_reply_ts` in the schema |
| Automatic fallback on bad reference | Sender drops `thread_ts` and posts top-level | Transition delivery to `BLOCKED_INVALID_THREAD_REFERENCE` |

Another source of confusion is `reply_broadcast`. When `reply_broadcast: true` is set, the thread reply is also broadcast to the channel timeline. The message still belongs to the thread, yet users see it in the main channel as a prominent update. This is not the same as a true top-level message.

## 6. Distinguish broadcast replies from top-level messages

Slack allows broadcasting a thread reply to the channel using `reply_broadcast`. Depending on the Slack client UI, the reply can appear in the channel feed while still belonging to the thread.

| Configuration | Outcome |
|---|---|
| `thread_ts` set, `reply_broadcast` disabled | Reply stays inside the thread |
| `thread_ts` set, `reply_broadcast: true` | Reply belongs to the thread and is broadcast to the channel |
| No `thread_ts` | New top-level message |

If a user reports that "the reply appeared outside the thread," inspect both message metadata and the UI. Never jump to conclusions solely from seeing the message in the channel timeline. Confirm whether the response/event contains `thread_ts` pointing to the root.

If broadcasting is not wanted, leave `reply_broadcast` off. In the Java SDK, set this flag only when business requirements call for surfacing the reply in the channel feed. Never enable it globally in a shared sender across all recipients.

## 7. Validate the channel and timestamp pair

A channel ID and root timestamp form a paired reference. A message timestamp is meaningful only within its conversation context; never treat `ts` as a global lookup key across workspaces.

An internal reference should store:

| Field | Example | Notes |
|---|---|---|
| `workspace_id` | `T_ACME` | Verified workspace |
| `channel_id` | `C_SUPPORT` | Channel containing the root message |
| `root_ts` | `1712345678.000100` | Root timestamp |
| `last_reply_ts` | `1712345690.000200` | Latest reply, for display/reconciliation only |
| `installation_id` | `inst-acme` | Installation used to send |
| `message_kind` | `THREAD_ROOT` | Reference classification |

Do not store a single generic `ts` field used for both root and replies. Explicit field names prevent code from accidentally overwriting the root timestamp with the latest message's timestamp.

If a message reference originates from Slack Connect or Enterprise Grid, also retain the appropriate team/enterprise context. Never use a channel ID from workspace A with an installation token from workspace B merely because the message text or channel name looks identical.

## 8. Extract the right reference from the Events API

The Events API delivers `message` events for both top-level messages and thread replies. Inspect `channel` and the message fields:

- Top-level message: typically has `message.ts` and no `message.thread_ts`.
- Thread reply: has the reply's `message.ts` and the root's `message.thread_ts`.

Example reply message payload:

    {
      "type": "event_callback",
      "team_id": "T_ACME",
      "event_id": "Ev123",
      "event": {
        "type": "message",
        "channel": "C_SUPPORT",
        "ts": "1712345690.000200",
        "thread_ts": "1712345678.000100",
        "text": "I am investigating."
      }
    }

In this example, if the application wants to reply further in the thread, use channel `C_SUPPORT` and root timestamp `1712345678.000100`. Never use `event_id`, the event delivery timestamp, or the reply's `ts` as the root.

Slack defines many `message` event subtypes such as `message_changed`, `message_deleted`, or `bot_message`. Do not handle every event as a new replyable message. Check the subtype, message object, and business permissions before creating a delivery. For edit events, the payload may nest the original message inside `message`; extract references from the actual message object per schema.

## 9. Extract the right reference from interaction payloads

Buttons or select menus in Block Kit send interaction payloads containing message context, container metadata, and action data. Never assume `container.message_ts` is always the root timestamp when an action is clicked on a thread reply.

Procedure:

1. Verify the Slack request signature before parsing the payload.
2. Extract the channel ID from the message/container context per the interaction schema.
3. Check whether the message object carries `thread_ts`.
4. If the action occurred on a thread reply, take the root from `message.thread_ts`.
5. If the action occurred on a top-level message, use `message.ts`.
6. Persist the channel/root timestamp pair before handing off work to a worker.

A helper should accept a resolved reference object rather than two loose strings from unrelated sources:

    public record SlackThreadRef(
        String workspaceId,
        String channelId,
        String rootTs
    ) {}

    public SlackThreadRef fromMessage(
        String workspaceId,
        String channelId,
        SlackMessage message
    ) {
        return new SlackThreadRef(
            workspaceId,
            channelId,
            resolveRootTs(message)
        );
    }

If an interaction payload lacks sufficient fields, verify via the Web API using a known reference or fail as unroutable. Never guess the root from message text, user ID, or action timestamp.

## 10. Inspect threads via `conversations.replies`

When suspecting a wrong `thread_ts`, call `conversations.replies` with the channel ID and root timestamp to verify the thread. This method returns the root message and its replies permitted by the token's scopes and membership.

Slack Java SDK example:

    ConversationsRepliesResponse replies = methods.conversationsReplies(request ->
        request
            .channel(channelId)
            .ts(rootThreadTs)
            .limit(100)
    );

    if (!replies.isOk()) {
        throw new SlackThreadLookupException(replies.getError());
    }

    SlackMessage root = replies.getMessages().get(0);

This is an illustrative snippet; verify response types and pagination in your SDK version. Do not assume `messages.get(0)` is always the root if custom sorting/filtering is applied; locate the message whose `ts` equals the root timestamp. If the thread spans many replies, handle cursor pagination as needed.

If the API returns `channel_not_found`, `thread_not_found`, `message_not_found`, or permission errors, classify them per the actual response. Never swap `thread_ts` for the nearest timestamp just to make the call succeed. Verify channel, workspace, membership, and source timestamp first.

## 11. Save the message reference immediately when creating a root message

When the application posts a top-level message via `chat.postMessage`, the success response returns `channel` and `ts` for the new message. Persist those two values as the thread root reference before processing follow-ups.

Example:

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request
            .channel(channelId)
            .text("Incident INC-2081 opened.")
    );

    if (!response.isOk()) {
        throw new SlackSendException(response.getError());
    }

    SlackThreadRef ref = new SlackThreadRef(
        workspaceId,
        response.getChannel(),
        response.getTs()
    );
    threadReferenceRepository.save(ref);

Here, `response.getTs()` is the top-level message's timestamp and therefore serves as the root. When an API call posts a reply, `response.getTs()` is the new reply's timestamp; when saving a reply result, keep the existing root timestamp and store `response.getTs()` in a separate field such as `last_reply_ts` or `reply_ts`.

Never create a thread reference from a failed send or an indeterminate timeout. On a timeout where Slack may have received the message, transition to `UNKNOWN` and reconcile before creating another root message; otherwise you risk spawning two separate threads for the same incident.

## 12. Java models separating root timestamp and reply timestamp

Explicit models prevent mix-ups:

    public record SlackThreadReference(
        String installationId,
        String workspaceId,
        String channelId,
        String rootTs
    ) {}

    public record SlackReplyResult(
        String channelId,
        String replyTs,
        String rootTs
    ) {}

The sender accepts a resolved `SlackThreadReference` and never picks arbitrary timestamps from payloads:

    public SlackReplyResult reply(
        SlackThreadReference thread,
        String text
    ) {
        ChatPostMessageResponse response = methodsFor(thread.installationId())
            .chatPostMessage(request -> request
                .channel(thread.channelId())
                .threadTs(thread.rootTs())
                .text(text)
            );

        if (!response.isOk()) {
            throw new SlackSendException(response.getError());
        }

        return new SlackReplyResult(
            response.getChannel(),
            response.getTs(),
            thread.rootTs()
        );
    }

Model and method names are examples; adapt them to your project and Slack Java SDK version. The sender must verify that the installation is active, the token belongs to the right workspace, and the destination is allowed before calling the API. Never let business callers pass an unrelated channel ID and root timestamp.

## 13. Never convert timestamps through floating-point numbers

Slack message timestamps are formatted as strings containing integer seconds and fractional parts. Preserve the exact string received from Slack.

Never do this:

    double ts = Double.parseDouble(messageTs);
    String threadTs = String.valueOf(ts);

Converting through `double` can lose precision or alter formatting. A timestamp mangled from `"1712345678.000100"` into `"1.7123456780001E9"` is no longer a valid reference string to pass back to the API.

Best practices:

- Use `String` for `ts`, `thread_ts`, `root_ts`, and `reply_ts`.
- Store in the database as adequately sized string columns, never `FLOAT`/`DOUBLE`.
- Never trim or normalize trailing zeros or decimal places.
- Never convert to epoch milliseconds and reconstruct.
- Validate format at ingestion boundaries while preserving the exact validated original string.

Simple validator example:

    private static final Pattern SLACK_TS =
        Pattern.compile("^[0-9]+\\.[0-9]+$");

    public String validateSlackTs(String value) {
        if (value == null || !SLACK_TS.matcher(value).matches()) {
            throw new InvalidSlackTimestampException();
        }
        return value;
    }

This regex checks basic shape only; it does not replace verifying that the timestamp exists in the channel. Never use a validator to synthesize timestamps or trust unvalidated client-supplied values.

## 14. Classify errors when sending thread replies

Responses and HTTP status codes distinguish reference errors from transient errors:

| Error or symptom | Possible cause | Action |
|---|---|---|
| `thread_not_found` | Root timestamp does not exist or is not a valid thread target in the channel | Verify root `ts`, channel, and message lifecycle |
| `channel_not_found` | Wrong channel ID, token from another workspace, or bot cannot see the channel | Check installation, workspace, and membership |
| `message_not_found` | Parent message was deleted or reference is no longer valid per method | Check message history and handling policy |
| `not_in_channel` | Bot is not a member of the channel | Invite bot to channel per policy |
| `invalid_ts` or similar timestamp error | Malformed timestamp or invalid value | Preserve original string timestamps and verify source |
| `missing_scope` | Token lacks required scope for the method | Grant minimum scope and reauthorize installation |
| HTTP 429 | Rate limit | Honor `Retry-After` and schedule retry |
| HTTP 5xx/timeout | Transient Slack or network error | Bounded retry; reconcile state if outcome is unclear |

Exact error codes vary by Slack method and privacy context. Never lump every failure into "thread does not exist." Log the response error, HTTP status, Slack request ID if available, and the internal reference used; never log tokens or unnecessary private content.

## 15. Never silently fall back to a top-level message

A reference error must never cause the sender to drop `thread_ts` and resend the same text as a new message. Such fallbacks scatter notifications across the channel, create duplicates, or expose content outside a narrower thread context.

Policies should distinguish:

- `THREAD_REQUIRED`: must reply in-thread; bad references transition to `BLOCKED_INVALID_THREAD_REFERENCE`.
- `TOP_LEVEL_ALLOWED`: business rules allow posting a fresh message if the thread is gone; fallback must be explicit and audited.
- `THREAD_OPTIONAL`: can post top-level when no thread context exists, but this must be decided up front rather than inferred after an error.

Example enum:

    public enum MessagePlacement {
        TOP_LEVEL,
        THREAD_REQUIRED,
        THREAD_OPTIONAL
    }

If `THREAD_REQUIRED` is set and the root timestamp is missing, stop the delivery and require fixing the reference data. Never quietly invoke `chat.postMessage` a second time without `thread_ts`.

## 16. Check broadcast settings and channel feed display

If a reply carries the right `thread_ts` yet users still see it on the channel timeline, inspect `reply_broadcast`. Slack displays broadcast replies in the feed without breaking the thread relationship.

Cross-check:

1. Does the `chat.postMessage` response contain `message.thread_ts` or corresponding metadata?
2. Does `thread_ts` match the stored root timestamp?
3. Was `reply_broadcast` enabled in the request?
4. When opening the root thread in the Slack UI, does the reply appear in the thread replies list?

If the reply is still attached to the thread, do not alter the root timestamp just because it was broadcast. Turn off `reply_broadcast` only when product requirements want replies to stay strictly inside the thread.

## 17. Check message lifecycle: deleted or altered roots

Thread references can become invalid when the parent message is deleted or the channel is archived. Never assume a root lives forever.

Before sending a late follow-up:

- Verify the delivery is still within its useful business window.
- Confirm the installation and channel remain active.
- If needed, call `conversations.replies` with the channel/root timestamp to verify the thread.
- Classify deleted roots, archived channels, or revoked access.
- Do not automatically create a new root message unless policy allows opening a new thread/incident.

When opening a new thread is necessary, create a new reference and link it to the original incident/event via business ID. Never reuse `root_ts` from a deleted thread or another channel.

## 18. Fix legacy data that stored `ts` incorrectly

If your database stored a single shared `ts` for both roots and replies, migrate to separate fields:

| Old field | Possible meaning | New field |
|---|---|---|
| `ts` of original message | Root message timestamp | `root_ts` |
| `ts` of reply | Specific reply timestamp | `reply_ts` |
| `thread_ts` of reply | Root timestamp | `root_ts` |
| `channel name` | Display name | `channel_id` + `channel_name_snapshot` |

You cannot automatically derive the root from a reply's `ts` alone if legacy records omitted `thread_ts`. You can reconcile using `conversations.replies` where access exists, or recover from event/audit history. Records that cannot be verified should transition to `NEEDS_RECONCILIATION`.

Migration steps:

1. Add new `root_ts`, `reply_ts`, and `channel_id` columns if absent.
2. Backfill from verifiable data sources.
3. Cross-check workspace/installation context.
4. Flag records lacking sufficient information.
5. Switch senders to read the new fields.
6. Retain legacy columns during an observation period if rollback might be needed.
7. Drop legacy columns in a separate migration only after reconciliation completes.

Never run a bulk update setting `root_ts = ts` across all rows; that holds only for top-level messages and corrupts thread replies.

## 19. Handle a message mistakenly posted at top level

Slack provides no general operation to convert an already-created top-level message into a thread reply simply by editing `thread_ts`. `chat.update` updates a message's text/blocks; it does not reparent a message into another thread.

When posted mistakenly at top level:

- Keep the message if it contains audit-critical info or users have already interacted with it.
- Post a reply inside the proper thread referencing the stray message if needed to restore conversation flow.
- If the stray message is a duplicate and policy allows, an operator can delete it via `chat.delete` with exact `channel` and `ts`.
- Audit any delete/repost action; avoid auto-deleting before checking whether the message was read or received replies.
- Never retry the old top-level message as if it were a thread reply.

If reposting into the thread, preserve idempotency keys/delivery state so repairing does not emit multiple replies if retried. Record a link between the old and new messages for traceability.

## 20. Regression tests for `channel`, `ts`, and `thread_ts`

Unit tests should verify root resolution:

- Top-level message with `ts` and no `thread_ts` -> root is `ts`.
- Thread reply with `ts` and `thread_ts` -> root is `thread_ts`.
- Second reply in the same thread still resolves the same root.
- Missing both timestamps -> reference error; no request sent.
- `event_ts` is never used instead of root.
- Timestamps remain exact strings and are never converted to numbers.

Sender tests:

- Request carries the exact channel ID and root `thread_ts`.
- `reply_broadcast` defaults to `false` unless explicitly requested.
- Invalid thread target does not trigger top-level fallback when policy is `THREAD_REQUIRED`.
- Channels belonging to another installation are rejected.
- Empty/null `thread_ts` is never sent.

Integration/contract tests:

- Mock `chat.postMessage` returning success with `channel`, `ts`, and proper thread metadata.
- Mock `thread_not_found`, `channel_not_found`, `not_in_channel`, `missing_scope`.
- Mock HTTP 429 and confirm retries preserve the same root reference.
- Mock timeout where Slack may have received the request; delivery enters `UNKNOWN` and reconciles before retry.
- Use `conversations.replies` to verify root and replies in a sandbox.

## 21. Quick diagnostic matrix

| Symptom | First check | Expected state |
|---|---|---|
| Message appears top-level | Did the request include `thread_ts`? | Valid root timestamp present |
| Reply shows in channel feed | Is `reply_broadcast` enabled? | Disabled unless broadcasting is desired |
| `thread_not_found` | Is `thread_ts` a root in that channel? | Exact root timestamp |
| `channel_not_found` | Do channel ID and installation team match? | Same workspace/context |
| Second reply starts a separate thread | Was `reply.ts` used instead of root? | All replies share the same `root_ts` |
| Reply lands in the wrong channel | Did channel ID come from the same parent reference? | Channel/root form a pair |
| Thread references broken after migration | Did backfill set `root_ts = ts` on every row? | Only top-level messages use `ts` as root |
| Message broadcast to feed | `reply_broadcast` and `thread_ts` in response | Still a reply if root matches |

## 22. End-to-end example: fixing incident reply routing

The application creates a top-level message for incident INC-2081 in channel `C_SUPPORT`. Slack returns `channel=C_SUPPORT` and `ts=1712345678.000100`. The application stores the reference with `root_ts=1712345678.000100`.

An engineer replies in the thread. The Events API emits a reply message with `ts=1712345690.000200` and `thread_ts=1712345678.000100`. A worker reads the payload, but legacy code picks `message.ts` as the timestamp to send. Consequently, `chat.postMessage` sends channel `C_SUPPORT` with `thread_ts=1712345690.000200` rather than the root. The API reports a thread reference error or behaves differently from the intended thread.

The engineering team fixes the resolver: if the message already has `thread_ts`, use that as root; use `ts` only when the message is top-level. They separate `root_ts` and `reply_ts` in the model, store timestamps as `String`, and extract the channel ID from the same message context. The sender accepts only a verified `SlackThreadReference`.

When the next reply is sent, the request includes `channel=C_SUPPORT`, `thread_ts=1712345678.000100`, and `reply_broadcast=false`. Slack returns a new `ts` for the reply; the application saves that timestamp separately while preserving the original root timestamp. Subsequent replies keep using the same root without spawning new threads.

The team also adds tests for top-level messages, thread replies, second replies, cross-channel timestamps, missing `thread_ts`, broadcasts, and timeouts. Whenever a thread-required delivery has an invalid reference, the worker transitions to `BLOCKED_INVALID_THREAD_REFERENCE` instead of stripping `thread_ts` and posting top-level. As a result, bad data is caught early and the channel stays free of stray messages.

When a thread reply shows up as a new message, inspect the actual request and verify the `channel` + `thread_ts` pair. Use the root timestamp, never the latest reply's timestamp or event timestamp; keep timestamps as strings; check `reply_broadcast`; and never fall back to top-level when business rules require a thread. These rules keep Java/Spring Slack senders aligned across the Events API, Block Kit interactions, queue workers, and retries.
