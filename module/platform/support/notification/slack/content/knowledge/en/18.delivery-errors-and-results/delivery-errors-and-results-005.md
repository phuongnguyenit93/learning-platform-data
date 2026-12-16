# invalid_blocks, invalid_arguments, and content exceeding limits

When sending Block Kit via the Slack Web API or Java Slack SDK, a request can fail because of an invalid block structure, wrong method arguments, or content exceeding Slack's allowed limits. These errors commonly occur when messages are built from dynamic data such as logs, service names, incident descriptions, field lists, or buttons. They must be treated as payload/configuration errors so the data is fixed before resending, rather than network errors that can be resolved by repeated retries.

With SUPPORT_NOTIFICATION_SLACK, both Block Kit structure and API arguments must be validated before calling Slack. When receiving an error, record the method, error code, and safe diagnostic details; narrow down the payload to locate the offending block or argument; then fix the template, length limits, or data normalization. Never log bot tokens, webhook URLs, or sensitive log contents just to find the root cause.

## 1. Distinguishing the three error groups

### invalid_blocks: invalid Block Kit structure

`invalid_blocks` indicates Slack rejected the blocks array sent in the request. Causes usually lie in the schema or nesting:

- A block is missing a required field or uses the wrong data type.
- Using a block not supported on the target surface.
- Placing an element in an invalid position, such as using an input element as a message accessory.
- A text object has an incompatible `type` or is missing `text`.
- A button, select, or option is missing required fields.
- Exceeding limits on the number of blocks, elements, fields, or text length.
- `block_id`, `action_id`, options, or nested structures fail to satisfy rules for that block type.

The following JSON is syntactically valid JSON, yet violates the Block Kit schema because `button.text` must be a text object:

~~~json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "Payments are degraded."
  },
  "accessory": {
    "type": "button",
    "action_id": "ack_incident",
    "text": "Acknowledge"
  }
}
~~~

Fix `text` into the proper composition object:

~~~json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "Payments are degraded."
  },
  "accessory": {
    "type": "button",
    "action_id": "ack_incident",
    "text": {
      "type": "plain_text",
      "text": "Acknowledge"
    },
    "value": "INC-1042"
  }
}
~~~

### invalid_arguments: wrong method arguments

`invalid_arguments` usually indicates one or more parameters sent to the method do not match the contract. The error may lie outside the blocks array:

- Missing a required parameter such as `channel`, or passing a value of the wrong type.
- Passing a malformed `thread_ts` or one that does not belong to the specified conversation.
- Passing `blocks` as a JSON string instead of a block list per the model/request.
- Using the wrong boolean/string/number type for a parameter.
- Passing a resource ID incompatible with the workspace or method.
- Combining parameters that are not supported together.

For example, `chat.postMessage` requires a target conversation, and `thread_ts` must be the timestamp of the root message in that exact conversation. A completely valid Block Kit payload can still fail if the channel or thread reference is wrong.

`invalid_arguments` is a general code. Some methods return additional diagnostics in response metadata or error messages; other methods may return more specific codes such as `missing_argument`, `channel_not_found`, `invalid_blocks`, or specialized errors. Do not assume every method uses the same list of error codes.

### Content exceeding limits

Slack enforces limits at multiple levels: the whole message, individual blocks, individual text objects, and element/option lists. A payload can satisfy the schema yet still be rejected or truncated if it exceeds limits.

For example, a message with 12 fields in one section can fail even when every field has valid text. A section with a summary longer than the text limit can also be rejected even when JSON and all other fields are valid.

Therefore, check limits before sending and design truncation rules or move long content to appropriate files/links. Do not wait until Slack returns an error before sanitizing input data.

## 2. Common Block Kit limits to verify

The table below summarizes common Block Kit message limits. Limits may vary by block, element, method, and surface (message, modal, Home tab); when implementing, verify against current Slack documentation for the exact object type.

| Component | Common limit | Handling approach |
|---|---:|---|
| Blocks in a message | Max 50 blocks | Split messages by purpose or post details in a thread |
| Blocks in a modal or Home tab | Max 100 blocks | Keep views concise; paginate or split sections by flow |
| `section.text` | Max 3,000 characters | Summarize and link to detailed source |
| `section.fields` | Max 10 fields per section | Pick the most important attributes or split into another section |
| Text in each section field | Max 2,000 characters | Truncate by content rules rather than mid-critical detail |
| `header.text` | Max 150 characters | Use a short title and move details into a section |
| Elements in an `actions` block | Max 25 elements | Keep primary actions; group secondary actions into an appropriate menu |
| Elements in a `context` block | Max 10 elements | Show only essential metadata |
| Button label | Max 75 characters | Use short, clear verbs |
| `block_id` and `action_id` | Max 255 characters | Use short, stable IDs without embedding long dynamic data |
| Message text at `chat.postMessage` level | Max ~40,000 characters | Do not use fallback text to dump entire logs or reports |

This table does not replace the schema documentation. Some objects also have dedicated limits for placeholders, option text/values, confirm dialogs, URLs, alt text, or inputs. If you use a block/element not listed here, check the limits for that specific object before release.

### Do not check only total character count

A payload can have a small total size yet exceed the limit on one specific field. For example:

- A `section.text` of 3,100 characters still exceeds the limit even if the whole message is only 4,000 characters.
- A section with 11 fields exceeds the allowed field count even if each field contains only a few words.
- An `actions` block with 26 buttons exceeds the element limit even though the JSON is tiny.
- A long `header.text` can exceed its limit even when other sections are short.

Validation must operate per block/element type, not merely measure total JSON size or total message characters.

## 3. Distinguishing Block Kit errors from delivery and permission errors

Not every error from Slack is a payload error. Classify before fixing:

| Signal | Error category | Handling approach |
|---|---|---|
| `invalid_blocks` | Block Kit schema/layout | Check block types, required fields, element placement, and limits |
| `invalid_arguments`, `missing_argument` | Method parameters | Check parameter names, types, values, and combinations |
| `msg_too_long` or corresponding content-limit error | Content exceeds limit | Truncate or split content per policy |
| `missing_scope` | Token lacks OAuth scope | Update scopes and installation/authorization flow |
| `not_in_channel`, `channel_not_found` | Permissions or destination | Check installation, channel ID, and membership |
| `invalid_auth`, `token_revoked` | Credentials | Check token/installation and OAuth flow |
| HTTP 429 | Rate limit | Honor `Retry-After` |
| HTTP 5xx or connection error | Transient error | Bounded retry with backoff |

Error code names can differ across Web API methods, Incoming Webhooks, and HTTP intermediaries. Use the actual response of the called endpoint rather than mapping every HTTP 400 to `invalid_blocks` or every 500 to a safe retry.

## 4. Reading Slack responses properly

### Slack Web API and Java Slack SDK

The Slack Web API can return HTTP 200 while the JSON contains `ok: false`. Therefore, do not check only HTTP status. With the Java Slack SDK, check `response.isOk()` and read `response.getError()` on failure.

Example:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallbackText)
    .blocks(blocks)
);

if (!response.isOk()) {
    String errorCode = response.getError();
    // Classify errorCode and log safely.
    throw new SlackDeliveryException(errorCode);
}
~~~

If the SDK version provides response metadata or detailed error messages, you may record sanitized diagnostics. Do not serialize entire requests/responses to logs if payloads contain customer information or secrets.

### Incoming Webhooks

Incoming Webhooks have a different response contract than the Web API. On success, Slack usually returns HTTP 200 with body `ok`; payload or URL errors may return different statuses/bodies. Do not look for a Web API JSON `ok` field because standard webhook responses are typically plain text.

When sending Block Kit via webhook, check HTTP status and body per the webhook contract. If an error indicates an invalid payload, fix structure/content before resending. If a timeout occurs, the outcome may be undetermined; do not mistake a timeout for a confirmed schema error.

### Useful yet safe logging

Log entries should include:

- Internal `notification_id` or correlation ID.
- Slack method or delivery type (Web API/Incoming Webhook).
- Installation ID and destination key, not tokens or webhook URLs.
- HTTP status, `ok`, and error code.
- Template version, block count, and payload size.
- Block/field type flagged by validation if determined by the application.

Never log bot tokens, signing secrets, webhook URLs, upload URLs, file contents, or full payloads when they may contain sensitive data. If payloads must be kept for investigation, use an access-controlled store with retention limits and data masking.

## 5. Procedure to isolate the offending block or argument

When receiving `invalid_blocks` or `invalid_arguments`, do not randomly edit multiple parts at once. Narrow the scope step by step:

1. Record method, error code, safe response metadata, and template version.
2. Confirm JSON serializes validly; if using SDK builders, serialize a test copy to inspect structure.
3. Check arguments outside `blocks`: channel, thread timestamp, token context, and method options.
4. Confirm the target surface supports each block/element used.
5. Check each block: `type`, required fields, data types, and element placement.
6. Check count and length limits for each field.
7. Temporarily omit optional blocks to send a minimal payload.
8. Add back blocks or groups of blocks incrementally until the error reproduces.
9. Fix the factory/template and add a regression test for the failing case.
10. Re-test using an appropriate test installation and channel.

If a payload has many blocks, you can bisect the list to narrow down quickly: send the first half, then the second half, and keep splitting the failing group. This is strictly a diagnostic technique; once the block is found, still verify relationships with other blocks and display ordering.

~~~mermaid
flowchart TD
    A[Slack returns error] --> B[Read HTTP status and error code]
    B --> C{Validation or transient?}
    C -->|429 / 5xx / network| D[Appropriate retry policy]
    C -->|invalid_blocks / invalid_arguments| E[Do not retry blindly]
    E --> F[Check method arguments]
    F --> G[Validate JSON and Block Kit schema]
    G --> H[Check limits]
    H --> I[Narrow to minimal payload]
    I --> J[Fix template and add regression test]
    J --> K[Resend test]
~~~

## 6. Using builders and application-side validation

Java Slack SDK builders prevent many errors caused by JSON string concatenation, yet they do not guarantee every payload will be accepted by Slack. Builders can allow constructing a Java-typed object whose combination is invalid against the schema of a specific block or surface. Some limits are validated only when Slack receives the request.

Place validation before the sender layer:

- Check block count per surface.
- Check fields, actions elements, and context elements per block.
- Check header, section text, field text, and button label lengths.
- Check required fields and `action_id` on interactive elements.
- Check that `channel_id` and `thread_ts` are provided with the right type, workspace, and matching conversation.
- Check message-level fallback text.

Example helper counting code points and enforcing text limits:

~~~java
public final class SlackTextLimits {
    private SlackTextLimits() {}

    public static int characterCount(String value) {
        return value == null ? 0 : value.codePointCount(0, value.length());
    }

    public static void requireAtMost(
        String fieldName,
        String value,
        int maxCharacters
    ) {
        int count = characterCount(value);
        if (count > maxCharacters) {
            throw new IllegalArgumentException(
                fieldName + " exceeds " + maxCharacters + " characters"
            );
        }
    }

    public static String truncateAtCodePoint(
        String value,
        int maxCharacters
    ) {
        if (value == null) return "";
        int count = characterCount(value);
        if (count <= maxCharacters) return value;

        int end = value.offsetByCodePoints(0, maxCharacters);
        return value.substring(0, end);
    }
}
~~~

This helper illustrates how to avoid splitting surrogate pairs in Java. Configure `maxCharacters` per the exact Slack field in use; do not apply a single number across all text objects. If appending an ellipsis `…`, subtract its length from the character budget. Code-point counting should also be verified against the object's limit rules and real Unicode data.

Do not silently truncate critical content. It is better for validation to fail with the field name and limit; the message builder layer can decide to summarize semantically, drop lower-priority metadata, or move details to an access-controlled file/log store.

## 7. Handling long content while keeping essential information

An operational alert often combines summary, exception, stack trace, logs, URLs, and metadata. Do not stuff everything into a single section or fallback text. Structure content in tiers:

1. **Immediate actionable info:** service, severity, impact, incident ID, and status.
2. **Error summary:** a few meaningful lines, stripped of tokens/cookies and personal data.
3. **Actions:** verified acknowledge, runbook, or dashboard buttons.
4. **Long details:** attached log files, reports, or an access-controlled observability system.

For example, instead of putting an entire 20,000-character stack trace into `section.text`, the message can show:

~~~text
P1: payment-api is failing to process transactions.
Incident: INC-1042
Primary error: Connection timed out calling payment-provider.
Details: open the attached log in the thread or internal dashboard.
~~~

Full logs can be uploaded to the thread using the current file upload mechanism, or stored in the observability system with an access-checked link. Never expose public links to sensitive data just to bypass Block Kit limits.

If a long message must be split into multiple parts, keep clear context and ordering in each part. You can post the parent message with the summary and send details in a thread. Do not split a JSON payload arbitrarily across multiple requests without preserving block boundaries and reader experience.

## 8. JSON escaping and Slack mrkdwn are two separate layers

A string can be valid JSON yet produce unintended formatting when Slack parses `mrkdwn`. Jackson or the SDK serializer handles JSON escaping such as quotes and newlines. It does not neutralize Slack syntax such as mentions, links, or formatting.

For example, untrusted log data might contain strings resembling mention or markup syntax. If placed directly into a `MarkdownTextObject`, Slack may interpret it instead of rendering it literally. For content needing no formatting, prefer `PlainTextObject`. When using mrkdwn, escape special characters per Slack rules and build mentions/links only from verified IDs or URLs.

Do not use generic HTML escaping as if it were a JSON serializer or Slack mrkdwn sanitizer. Each layer has its own rules:

| Layer | Concern to handle | Appropriate approach |
|---|---|---|
| JSON | Quotes, backslashes, newlines, Unicode | Jackson or SDK serializer |
| Block Kit schema | Object types, required fields, nesting positions | Models/builders and schema validation |
| Slack mrkdwn | Mentions, links, formatting markers, special characters | Plain text or escaping per Slack syntax |
| Business validation | Sensitive data, URLs, permissions, business lengths | Allowlists, redaction, and domain validation |

## 9. Do not retry validation errors like transient errors

`invalid_blocks`, `invalid_arguments`, and limit-exceeded errors will not resolve themselves after a few seconds. Retrying the same payload creates extra failed requests, increases log noise, and can grow worker backlogs.

Suggested policy:

| Result | Retry? | Handling |
|---|---|---|
| `invalid_blocks` | Do not retry old payload | Move delivery to FAILED/dead-letter, fix template or data, then create a new controlled send |
| `invalid_arguments` | Do not retry old payload | Inspect method contract and parameters |
| Content exceeds limits | Do not retry old payload | Truncate/split content or move to file/link |
| `missing_scope`, `invalid_auth` | Do not retry continuously | Grant permissions or restore credentials before resending |
| `not_in_channel`, `channel_not_found` | Do not retry continuously | Fix destination/membership |
| HTTP 429 | Yes, after `Retry-After` | Backoff and retry bounds |
| HTTP 5xx or transient network error | Bounded | Exponential backoff, jitter, and handle UNKNOWN outcome on timeout |

Once a template is fixed, construct a new payload and record the new template version. Do not overwrite failed delivery history with false success; retain the error code and link the old failed send to the corrected retry.

## 10. Testing to prevent regressions

Test across three layers:

### Unit tests for factories and validators

- Each template produces the right block types and required fields.
- Sections do not exceed 3,000 characters; field text and headers are checked against their respective limits.
- Field counts, actions elements, context elements, and total blocks stay within limits.
- Vietnamese text, emojis, quotes, newlines, and Unicode characters serialize cleanly.
- Log data does not generate unintended mentions/links/markup.
- Buttons/selects have `action_id`, and options have valid `text` and `value`.
- `channel_id` and `thread_ts` are not swapped or combined from two different conversations.

### Contract/integration tests

- Send sample payloads to a test workspace using the right installation.
- Confirm Web API response `ok=true`; do not check only HTTP 200.
- Confirm Incoming Webhooks return success status/body per the webhook contract.
- Test intentionally malformed payloads to verify errors are classified as validation failures.
- Test near-limit and over-limit payloads to verify validators block them before calling Slack.

### Regression tests

When adding a new field or button, re-verify block ordering, action IDs, fallback text, and limits. Save small known-valid and known-invalid payload fixtures; use them to ensure template changes do not reintroduce past bugs.

You do not need to send every failure case to live Slack. Most validation should be tested locally; integration tests only need representative cases in a test workspace.

## 11. Checklist when receiving invalid_blocks or invalid_arguments

1. Record the method, HTTP status, `ok`, error code, and correlation ID.
2. Determine whether the error came from the Web API or an Incoming Webhook, as response contracts differ.
3. Check method parameters outside `blocks`: channel, thread timestamp, and data types.
4. Parse/serialize payloads with standard tools; never assemble JSON via string concatenation.
5. Check block types, required fields, composition objects, and element placement.
6. Check per-field limits, field/element counts, and block counts per surface.
7. Reduce the payload to a minimal sample, then add parts back one by one to isolate the fault.
8. Check dynamic data, Unicode, mrkdwn, URLs, and secret redaction.
9. Fix the factory/template and add unit/regression tests.
10. Do not retry the old payload when the failure is validation or limit-related.
11. Resend the fixed payload using the right installation and destination.
12. Keep diagnostic logs safe; never log tokens, webhook URLs, or sensitive payloads.

When Slack returns `invalid_blocks`, inspect each block's schema and limits; when it returns `invalid_arguments`, inspect the method's parameter contract; when content exceeds limits, truncate or offload details to an appropriate file/link. Builders and the Java Slack SDK reduce structural bugs yet do not replace pre-send validation. Proper error classification, payload remediation, and regression testing keep notification systems stable without wasting retries or creating noise in operational channels.
