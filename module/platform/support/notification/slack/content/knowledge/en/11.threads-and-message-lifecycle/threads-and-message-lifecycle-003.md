# Storing Timestamps as Strings to Avoid Precision Loss

Slack represents a message timestamp as a string containing a seconds part and a fractional part, such as `1712345678.000200`. This value appears in Web API responses and in fields like `ts`, `thread_ts`, or `event_ts` across related payloads. Although it looks like a floating-point number, a Slack timestamp is an identifier that must be preserved verbatim when stored and sent back to the API.

In a Java/Spring application, store Slack timestamps as `String`—never parse them into `double`, `float`, or any floating-point numeric type. Those types can round the fractional part and alter the original string. If you need chronological comparison, you can parse a copy into `BigDecimal` for exact comparison, while keeping the original string as the identifier value and passing that exact string to the Slack API.

## 1. Slack timestamps are string identifiers

When posting a message via `chat.postMessage`, Slack returns `ts` in the response. Example:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000200",
  "message": {
    "type": "message",
    "ts": "1712345678.000200",
    "text": "Deployment has completed."
  }
}
```

`ts` is not an integer epoch seconds value. The part after the decimal point is significant and must be preserved. Do not strip the fractional part, do not round it, and do not generate a timestamp from the application's clock as a substitute for the value returned by Slack.

Common fields:

- `ts`: timestamp of a message.
- `thread_ts`: timestamp of the root message to which a reply belongs; for a root message, this value is typically the root message's own `ts`.
- `event_ts`: timestamp attached to the event in certain event payloads.
- `message.ts`: timestamp of the message described inside an event or response.

These fields can share the same format without necessarily carrying the same meaning. Read the exact field defined by the schema of the method or event you are handling. In particular, do not use `event_ts` in place of `message.ts` when referencing a specific message.

## 2. Why not use `double` or `float`?

Java `double` and `float` store floating-point numbers in binary format. Many decimal numbers cannot be represented exactly in this format. When parsing `1712345678.000200` into a `double`, the value may be stored only approximately; when converted back to a string, the fractional digits can change or lose trailing zeros.

Illustrative error example:

```java
String slackTs = "1712345678.000200";

double parsed = Double.parseDouble(slackTs);
String changed = Double.toString(parsed);

// changed may no longer preserve the original representation.
// Do not use changed as thread_ts or a message timestamp sent back to Slack.
```

Even if an approximation is accurate enough to display time, it is unsuitable for preserving an identifier. When the application sends an altered string as `thread_ts`, Slack may fail to find the root message or the operation may not land in the intended thread.

Avoid using the following types to store Slack timestamps:

- `double` or `float`: risk rounding the fractional part.
- `long` or `int`: keep only the integer part, losing the fractional part.
- `Date` or `Timestamp` as the sole identifier: can apply timezone/resolution conversions and do not preserve Slack's raw string.
- JavaScript `Number` in a frontend or intermediary service: also an IEEE-754 floating-point type.

## 3. Storing timestamps as `String` in Java

Preserve the string type end-to-end from receiving the response through the persistence layer and when building subsequent requests.

Example of a message reference model:

```java
public record SlackMessageRef(
        String workspaceId,
        String channelId,
        String messageTs,
        String threadRootTs) {
}
```

After sending a message:

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("Deployment has completed."));

if (!response.isOk()) {
    throw new SlackDeliveryException("Slack message failed: " + response.getError());
}

String messageTs = response.getTs();
SlackMessageRef ref = new SlackMessageRef(
    workspaceId,
    channelId,
    messageTs,
    null
);
```

`response.getTs()` returns the timestamp from the SDK response as a string. Do not convert it to a number before writing to the database. If using a different model or SDK version, check the data type of the `ts` field; keep it as a string when serializing or mapping.

### Sending a reply to a thread

When creating a reply, pass the root timestamp via `thread_ts`:

```java
String parentTs = storedMessageRef.messageTs();

ChatPostMessageResponse reply = methods.chatPostMessage(req -> req
    .channel(storedMessageRef.channelId())
    .threadTs(parentTs)
    .text("Completed the next verification step."));
```

`parentTs` must be the intact Slack string stored from the right channel. Do not use another reply's timestamp or a timestamp from a different channel. For replies inside an existing thread, `thread_ts` is normally the root message's timestamp, not the most recent reply's timestamp.

## 4. Database column design

Store timestamps in a string column of sufficient length, such as `VARCHAR(32)`. Also store the workspace and channel to scope the message accurately. A timestamp alone does not provide enough context to locate a message in a multi-workspace system.

Example SQL schema:

```sql
CREATE TABLE slack_message_reference (
    workspace_id   VARCHAR(64) NOT NULL,
    channel_id     VARCHAR(64) NOT NULL,
    message_ts     VARCHAR(32) NOT NULL,
    thread_root_ts VARCHAR(32),
    created_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (workspace_id, channel_id, message_ts)
);
```

In this schema:

- `workspace_id` identifies the workspace or team installation.
- `channel_id` identifies the conversation containing the message.
- `message_ts` preserves the message's `ts`.
- `thread_root_ts` preserves the root `thread_ts` if the message is a reply; for a root message, it can be `NULL` or store `message_ts` itself according to a consistent application convention.
- `created_at` is the time the system saved the record; a database timestamp type can be used here because it is internal time, not a Slack identifier.

The composite primary key prevents mixing up messages across workspaces/channels and supports thread lookups. If the system stores events, store `event_id` in a separate field to deduplicate events; do not use `ts` or `event_ts` as a replacement for an event ID.

### Mapping with JPA

The entity can map timestamps as `String`:

```java
@Entity
@Table(name = "slack_message_reference")
public class SlackMessageReference {
    @EmbeddedId
    private SlackMessageReferenceId id;

    @Column(name = "thread_root_ts", length = 32)
    private String threadRootTs;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;
}
```

The fields in the embedded ID correspond to `workspace_id`, `channel_id`, and `message_ts`; `message_ts` must be a `String`. `createdAt` is the recording time in the system and can be `Instant`, since it is not sent back to Slack as `ts` or `thread_ts`.

## 5. Serializing and passing timestamps via JSON

When storing or exchanging internally, keep timestamps as JSON strings:

```json
{
  "workspaceId": "T0123456789",
  "channelId": "C0123456789",
  "messageTs": "1712345678.000200",
  "threadRootTs": "1712345600.000100"
}
```

Do not serialize them as JSON numbers like this:

```json
{
  "messageTs": 1712345678.0002
}
```

A JavaScript frontend reading a JSON number will put the value into a `Number` and may alter its representation. Keeping it as a JSON string ensures every layer preserves the original string. When using Jackson in Java, a `String` field is serialized as a JSON string without requiring a custom number serializer.

## 6. Comparing chronological order without losing precision

Identifiers must remain strings, yet applications sometimes need to compare two timestamps to sort or determine which message arrived first. Do not compare using `double` and do not rely on lexicographical string order if formatting or length might vary.

You can use `BigDecimal` for exact comparison:

```java
public static int compareSlackTimestamps(String left, String right) {
    return new BigDecimal(left).compareTo(new BigDecimal(right));
}
```

`BigDecimal` represents decimals exactly without binary precision errors like `double`. However, only use the parsed value for comparison; retain the original `left` or `right` strings for persistence and API calls. `BigDecimal.compareTo()` treats `1.0` and `1.00` as numerically equal, whereas identifier strings can differ in representation. Therefore, numeric comparison and identifier comparison are two distinct concerns.

If you need to display a timestamp in UTC time, write a separate conversion function, validate the format, and preserve the original string. Do not overwrite the `messageTs` field with a string formatted in a local timezone. You can store an additional `Instant`/`TIMESTAMP` column for reporting, while keeping the Slack string column as the source for API calls.

## 7. Validating format before persistence

You should not accept an arbitrary string and use it directly as `thread_ts`. You can validate the basic shape and length of a Slack timestamp before saving or calling the API:

```java
private static final Pattern SLACK_TS_PATTERN =
    Pattern.compile("^[0-9]+\\.[0-9]+$");

public static String requireSlackTimestamp(String value) {
    if (value == null || value.length() > 32
            || !SLACK_TS_PATTERN.matcher(value).matches()) {
        throw new IllegalArgumentException("Invalid Slack timestamp format");
    }
    return value;
}
```

This is a minimal format check; it does not verify that the message exists or which channel it belongs to. After validating the string, the application must still bind the timestamp to a verified `workspace_id` and `channel_id`. Do not accept client-supplied timestamps while bypassing access checks for the root message.

Do not normalize the string by parsing and reformatting—such as stripping trailing zeros, changing decimal places, or converting to epoch milliseconds. The goal is to preserve the exact value Slack returned.

## 8. Using timestamps in threads and message lifecycles

Timestamps are used across many message operations:

| Operation | Field to use | Note |
|---|---|---|
| Send a new message | Response returns `ts` | Store the raw string with workspace and channel |
| Send a reply to a thread | `thread_ts` | Use the thread's root message timestamp |
| Update a message | `ts` in the `chat.update` request | Use the timestamp of the message to update |
| Delete a message | `ts` in the `chat.delete` request | Requires the matching channel, timestamp, and permissions |
| Read thread replies | Root message's `ts` in `conversations.replies` | Do not substitute the last reply's timestamp |
| Receive events | `ts`, `thread_ts`, `event_ts` depending on payload | Read each field's semantics accurately and store as a string |

Example of updating a stored message:

```java
ChatUpdateResponse response = methods.chatUpdate(req -> req
    .channel(messageRef.channelId())
    .ts(messageRef.messageTs())
    .text("Deployment status: completed."));
```

Example of reading a thread:

```java
ConversationsRepliesResponse response = methods.conversationsReplies(req -> req
    .channel(messageRef.channelId())
    .ts(messageRef.messageTs()));
```

In both examples, `messageTs()` must return the exact Slack string that was stored. Do not use the database `created_at` or system time to replace the message timestamp.

## 9. Handling migration if previously stored as numeric types

If a legacy application stored Slack timestamps as `DOUBLE`, `FLOAT`, or an approximate numeric type, some precision may already have been lost at write time. Converting the column to `VARCHAR` cannot automatically recover digits that were rounded away.

The remediation process should include:

1. Auditing the schema and identifying columns storing `ts`, `thread_ts`, or `event_ts`.
2. Taking a backup of existing data prior to migration according to your organization's database procedures.
3. If an original source storing exact strings exists in secure logs, event archives, or message copies, using that source to restore and reconcile.
4. If only rounded numeric values remain, never fabricating fractional digits. Mark records that cannot be accurately recovered and establish how to reconcile them via the Slack API or business data.
5. Adding a new string column, migrating reliable values, and updating entities and request-sending code.
6. Testing sending replies, updating, deleting, and reading threads with the restored string timestamps.
7. Dropping the old column only after all usage flows have been verified.

Do not take a `double`, format it to six decimal places, and treat it as the original timestamp. Appending zeros or rounding does not prove the value was restored accurately.

## 10. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Parsing `ts` into `double` before storing | Loses or alters fractional digits | Use `String` from response through to the database |
| Storing `ts` in `BIGINT` | Loses the part after the decimal point | Use `VARCHAR` |
| Converting `ts` to epoch milliseconds | Loses the original Slack identifier string | Store an extra display timestamp if needed, keeping raw timestamp separate |
| Using `event_ts` instead of `message.ts` | References the wrong time object | Read the right field per the event schema |
| Using a reply's timestamp as `thread_ts` | New replies may not appear in the intended root thread | Store the root timestamp and pass it for all replies |
| Not storing channel/workspace with the timestamp | Cannot scope the message accurately | Use a composite key of workspace, channel, and `ts` |
| Comparing timestamp strings lexicographically | Can sort incorrectly if formats differ | Use `BigDecimal` or an exact time comparison |
| Using timestamp to deduplicate Events API | Can miss or falsely merge events | Store `event_id` separately for idempotency |

## 11. Testing

Tests should verify that the timestamp string remains unchanged across every layer:

- Mock a Web API response where `ts` has trailing zeros, such as `1712345678.000200`, and verify the Java model preserves it.
- Serialize and deserialize JSON; verify `messageTs` remains a JSON string with its original value.
- Write to and read from the database; compare strings before and after persistence using exact string equality.
- Send a reply with the stored `thread_ts`; confirm the reply appears in the right thread and channel.
- Execute `chat.update`, `chat.delete`, or `conversations.replies` with the original timestamp in a test workspace.
- Test the `BigDecimal` comparator with timestamps very close together differing only in fractional digits.
- Reject malformed strings, overly long strings, or timestamps not belonging to a verified channel.
- Verify `event_id` is used for deduplication while `ts` is only used for message reference.
- If migrating, reconcile legacy records against an exact string source; do not mark rounded records as successfully restored.

Simple unit test example for string preservation:

```java
@Test
void preservesSlackTimestampExactly() {
    String original = "1712345678.000200";
    SlackMessageRef ref = new SlackMessageRef(
        "T0123456789", "C0123456789", original, null);

    assertEquals(original, ref.messageTs());
    assertEquals(0, new BigDecimal(original)
        .compareTo(new BigDecimal("1712345678.0002")));
}
```

This test proves the original string is preserved and `BigDecimal` compares the exact numeric value; it does not replace integration tests against a Slack workspace.

## 12. Rules to remember

Slack timestamps look like decimal numbers, but they should be treated as string identifiers. Store `ts`, `thread_ts`, and `event_ts` as `String`, preserve every character, and pass the exact string when calling the API. Persist the workspace and channel alongside the timestamp to identify the message accurately; use a separate `event_id` for deduplication.

If chronological comparison is needed, use `BigDecimal` or a controlled conversion to `Instant` for display/reporting purposes without overwriting the raw string. Avoid `double`, `float`, `long`, JSON numbers, and rounding migrations. Following these rules helps Java/Spring applications post replies to the right thread, update the right message, and avoid subtle bugs caused by precision loss.
