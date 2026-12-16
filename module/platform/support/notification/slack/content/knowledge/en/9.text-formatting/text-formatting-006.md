# Controlling @here, @channel, @everyone and Avoiding Unintended Mass Notifications

Broadcast mentions in Slack can notify many people simultaneously. When a Java/Spring application sends messages via the Web API or an Incoming Webhook, an ill-timed mention string can wake up an entire channel or workspace, causing disruption and leading recipients to ignore critical alerts. Therefore, the backend must strictly govern when `@here`, `@channel`, or `@everyone` are permitted, who can trigger them, and which data may generate mentions.

In the `SUPPORT_NOTIFICATION_SLACK` module, message content may come from system events, tickets, logs, or user data. Never concatenate these inputs directly into a `mrkdwn` string without sanitization. This guide explains the scope of each mention, the Slack syntax used in APIs, protecting dynamic content, designing allowlists, and testing to prevent unintended mass notifications.

## 1. Distinguishing the Scope of the Three Mentions

The three mentions have different recipient scopes:

| Mention | Notification Scope | When It May Be Used |
|---|---|---|
| `@here` | Active members in the channel | Immediate attention needed from people currently active in the channel |
| `@channel` | All members of the channel | Incident affects the whole channel and every member needs to know |
| `@everyone` | Members in the `#general` channel | Announcement truly applies workspace-wide and every member needs to receive it |

`@here` and `@channel` apply to the channel where the message is posted. `@everyone` has a special scope dedicated to the `#general` channel; do not use it as a substitute for `@channel` in other channels.

A mention is a notification request, not proof that every recipient has read the message. Users may have Do Not Disturb enabled, custom notification settings, or may not receive push notifications due to their device or preferences. Do not use mentions as a substitute for acknowledgment tracking or incident escalation workflows.

An alert relevant only to an on-call team does not need to wake up the entire channel. Choose the specific assignee or assigned group if the workspace has an appropriate group mention mechanism. Otherwise, post to the operations channel and let the responsible person monitor it according to the on-call schedule.

## 2. Mention Syntax in API-Sent Messages

In message content sent by an application via Slack APIs, special mentions are represented using dedicated syntax:

| Mention Displayed in Slack | Syntax Sent in Message |
|---|---|
| `@here` | `<!here>` |
| `@channel` | `<!channel>` |
| `@everyone` | `<!everyone>` |

Example of sending an intentional alert to active members in a channel:

~~~java
String text = "<!here> [HIGH] payment-service cannot connect to database. "
        + "Incident ID: INC-4821.";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

if (!response.isOk()) {
    throw new SlackMessageException(response.getError());
}
~~~

Slack interprets these special mention tokens when processing the message. Thus, sending `<!here>` in the payload can create a real mention and trigger notifications to eligible members. This behavior directly impacts users and should not be added to messages merely to make a title stand out.

In regular prose, literal `@here` or `@channel` text used to describe mentions does not mean the application has created a special mention. However, when building a formatter, do not rely on how a string renders to guarantee safety. Proactively control special mention tokens and escape dynamic data that might contain this syntax.

With Block Kit, a text field of type `mrkdwn` can interpret special mentions. A `plain_text` field renders plain text, suitable for user data or values not needing Slack formatting. Choose the right text object type for each part of the message.

## 3. Designing a Policy Before Sending Broadcast Mentions

A sender should not unilaterally decide to send `@channel` simply because a message has high severity. Establish a centralized policy to determine which mentions are allowed based on event type, channel, environment, and trigger permissions.

A baseline policy might include:

- Default to no broadcast mentions.
- Allow `@here` only for specific alert types requiring immediate attention from active members.
- Allow `@channel` only when an incident affects every member of the channel and explicit approval conditions are met.
- Allow `@everyone` only for workspace-level announcements in `#general`, subject to governance policy.
- Disallow external data, ticket titles, log messages, or user names from choosing mentions.
- Deduplicate repeated alerts and enforce rate limits so one incident does not repeatedly wake up the same group.

For example, policy can be defined by notification type:

| Event Type | Default Mention | Rationale |
|---|---|---|
| Successful deployment | No mention | Informational tracking, no need to wake recipients |
| New ticket | No mention or mention assignee | Only the handler needs to take action |
| Self-recovering error alert | No mention | Logged for visibility, avoids noise |
| High-severity incident needing immediate response | May use `@here` if channel and on-call schedule match | Needs active responders to pick it up |
| Incident affecting all channel members | Use `@channel` only when permitted by policy | Every member in the channel needs to know |
| Workspace-wide announcement | Use `@everyone` only in `#general` when approved | Scope of impact is genuinely workspace-wide |

Severity is a signal for evaluating policy, not an automatic license to send mentions. An incident may have high severity while affecting only one service and a small team. In that case, mentioning the entire channel increases noise without speeding up resolution.

## 4. Do Not Pass Dynamic Data Directly into mrkdwn

A common vulnerability is concatenating untrusted data into a message with `mrkdwn` enabled. For instance, a ticket title, log line, or description field might contain `<!channel>`. If the backend inserts that string verbatim into the message, Slack can interpret it as a special mention.

Unsafe example:

~~~java
String text = "New ticket: " + ticket.getTitle();
methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));
~~~

If the title comes from a user and contains special mention syntax, the application can accidentally trigger mass notifications. Furthermore, data containing `<`, `>`, or `&` can distort how Slack parses markup.

There are two safer approaches:

1. Use Block Kit `plain_text` for fields displaying dynamic data when `mrkdwn` is unnecessary.
2. If data must be placed in `mrkdwn`, escape Slack's special characters before inserting into the template.

Basic escape helper:

~~~java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {
    }

    public static String escape(String value) {
        if (value == null) {
            return "";
        }

        return value
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }
}
~~~

Replacement order matters: escape `&` first, then `<` and `>`. If `&` is replaced last, newly created `&lt;` sequences could become `&amp;lt;`.

Usage example:

~~~java
String safeTitle = SlackMrkdwnEscaper.escape(ticket.getTitle());

String text = "*New ticket*\n"
        + "Title: " + safeTitle;

methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));
~~~

This function is a safeguard for dynamic data entering `mrkdwn`; it is not an all-purpose filter for every data type or every Block Kit context. For content needing no formatting, prefer `plain_text` rather than escaping and embedding into `mrkdwn`.

Do not escape an entire template that intentionally contains mentions. Separate policy-approved tokens from escaped dynamic text. For example, the application can build a message by combining an allowlisted mention constant with an escaped incident description. Never let user data determine the mention constant value.

## 5. Using Block Kit plain_text for Untrusted Content

When a message has multiple dynamic fields, Block Kit helps cleanly separate plain text from formatted content.

Example:

~~~json
{
  "text": "New ticket created: TCK-2841",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "New ticket"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Ticket ID: TCK-2841"
        },
        {
          "type": "plain_text",
          "text": "Title: <!channel> check payment"
        }
      ]
    }
  ]
}
~~~

`plain_text` fields render content as literal text without interpreting `mrkdwn` syntax inside the value. At the message level, the fallback `text` field must also be controlled separately; do not pass raw untrusted data into fallback text if it could be parsed as `mrkdwn`.

If part of the message needs emphasis using `mrkdwn`, keep only application-controlled prose in the template. All dynamic values such as customer names, ticket titles, error descriptions, and comment bodies must be escaped before being placed into `mrkdwn`.

## 6. Building a Mention Allowlist in Java

A clean implementation models mention types with an enum and maps only permitted values to special tokens. Never accept raw `<!channel>` strings from a request.

~~~java
public enum SlackBroadcastMention {
    NONE,
    HERE,
    CHANNEL,
    EVERYONE
}
~~~

The formatter can pick the token from the enum:

~~~java
public final class SlackMentionFormatter {
    private SlackMentionFormatter() {
    }

    public static String tokenFor(SlackBroadcastMention mention) {
        return switch (mention) {
            case NONE -> "";
            case HERE -> "<!here>";
            case CHANNEL -> "<!channel>";
            case EVERYONE -> "<!everyone>";
        };
    }
}
~~~

This is only syntax mapping. Before using it, a service must check policy and channel context. For instance, disallow `EVERYONE` if the target channel is not `#general`; likewise disallow `CHANNEL` if the event type is not on the approved list.

Policy logic can be encapsulated in a service:

~~~java
public class SlackMentionPolicy {
    private final SlackDestinationRegistry destinations;

    public SlackMentionPolicy(SlackDestinationRegistry destinations) {
        this.destinations = destinations;
    }

    public SlackBroadcastMention resolve(
            NotificationType type,
            String destinationKey,
            String channelId,
            boolean approvalRecorded) {

        if (!approvalRecorded || !destinations.matches(destinationKey, channelId)) {
            return SlackBroadcastMention.NONE;
        }

        if (type == NotificationType.CRITICAL_INCIDENT
                && "OPS".equals(destinationKey)) {
            return SlackBroadcastMention.HERE;
        }

        if (type == NotificationType.WORKSPACE_ANNOUNCEMENT
                && "GENERAL".equals(destinationKey)) {
            return destinations.isConfiguredGeneralChannel(channelId)
                    ? SlackBroadcastMention.EVERYONE
                    : SlackBroadcastMention.NONE;
        }

        return SlackBroadcastMention.NONE;
    }
}
~~~

`NotificationType` and `SlackDestinationRegistry` are illustrative internal types. The registry must verify that `channelId` matches the configured `destinationKey`. The `approvalRecorded` flag must come from a verified server-side approval workflow, never directly from a boolean in a user request. The registry must also identify `#general` using a stored channel ID, not an arbitrary channel name supplied by the caller. `OPS` and `GENERAL` are application configuration keys, not Slack IDs.

When the policy returns `NONE`, the formatter adds no mention. When it returns `HERE` or `CHANNEL`, the sender should record the reason, event type, and approving person or process. When `EVERYONE` is chosen, perform a dedicated check for the `#general` destination and corresponding administrative privilege.

## 7. Checking Permissions and Workspace Policies

Whether `@here`, `@channel`, and `@everyone` work can be affected by workspace or Enterprise Grid settings. Administrators may restrict which members are allowed to use broadcast mentions. The app must also have permission to post to the target channel, and the bot must have channel access per Slack policy.

Consequently, a request with valid mention syntax can still fail to produce the expected effect if the app is not allowed to post or the workspace enforces restrictions. Do not treat the bot having the `chat:write` scope as proof that every broadcast mention is allowed in every channel.

Before enabling the feature, verify:

- The app is installed in the right workspace and has appropriate posting scopes.
- The bot has been invited to the target channel if the channel requires membership.
- The workspace allows the app or sender to use the corresponding mention.
- Internal governance defines who can approve broadcast mentions.
- The `#general` channel is identified by a configured channel ID when using `@everyone`.
- A safe fallback exists if Slack rejects the message or policy denies the mention.

Never automatically retry sending a message with a broader mention when Slack rejects the initial mention. Fallbacks should narrow notification scope—for example, sending the message without a mention and alerting an operator to review.

## 8. Reducing Noise and Avoiding Repeated Mentions

Even when mentions are authorized, excessive frequency degrades a channel's signal-to-noise ratio. Treat a mention as an escalation action with a real cost to recipients.

Operational safeguards:

- **Deduplicate:** the same incident or event should trigger at most one mention within a defined window.
- **Cooldown:** after `@here` is sent for an incident, subsequent updates are posted in the thread without re-pinging the channel.
- **Escalation:** widen scope from assignee to `@here` or `@channel` only when response conditions are unmet and explicit policy permits.
- **Aggregation:** combine multiple errors sharing a root cause into one summary message.
- **Quiet hours:** respect on-call rotations and organizational notification policies; do not use `@channel` to bypass on-call schedules.
- **Clear ownership:** messages state the responsible person or team and the next action so mentioned recipients know what to do.

For example, when an incident is opened, the system can post one root message with `@here` if policy permits. Subsequent status updates go into the root thread without repeating mentions. Re-evaluate the policy only if incident severity escalates and broader mobilization is needed.

Do not use `@everyone` for marketing announcements, routine deployment updates, or periodic reports. Those belong in regular messages or dedicated channels.

## 9. Testing to Catch Unintended Mentions

Testing should focus on the formatter, policy, and actual behavior in a test workspace.

Cases to cover:

1. Normal messages contain no special mention tokens when policy returns `NONE`.
2. Only allowlisted event types generate `<!here>` or `<!channel>`.
3. `<!everyone>` is rejected if the destination is not the configured `#general` channel.
4. Ticket titles containing `<!channel>` render as plain text or escaped text without creating a mention.
5. Log content containing `<!here>`, `<!everyone>`, `<`, `>`, and `&` cannot alter application-inserted mentions.
6. Mention values from requests are rejected or ignored unless they match the allowlist enum.
7. Policy denies mentions when approval is missing or the channel is mismatched.
8. The same incident does not produce multiple mentions due to retries or duplicate events.
9. When Slack rejects a message, fallback never escalates mention scope.
10. Logs contain no tokens, webhook URLs, or sensitive message content.

Example unit test for escaping:

~~~java
@Test
void escapesSlackMrkdwnControlCharacters() {
    String input = "<!channel> & <ticket>";
    String escaped = SlackMrkdwnEscaper.escape(input);

    assertEquals("&lt;!channel&gt; &amp; &lt;ticket&gt;", escaped);
}
~~~

Policy unit tests should verify that routine deployment events always receive `NONE`, critical incidents receive `HERE` only with recorded approval, and workspace announcements receive `EVERYONE` only when the verified destination is `GENERAL`. Alongside unit tests, use a test workspace with a test channel and consenting participants to confirm display and notification behavior. Never test syntax by mentioning a production workspace.

## 10. Observability and Auditing Mentions

For every message containing a broadcast mention, store metadata for auditing:

| Field | Purpose |
|---|---|
| `event_id` | Business event identifier |
| `workspace_id` | Workspace receiving the notification |
| `channel_id` | Actual channel receiving the message |
| `mention_type` | `NONE`, `HERE`, `CHANNEL`, or `EVERYONE` |
| `policy_rule` | Rule that authorized the mention |
| `approval_reference` | Approval reference if applicable |
| `message_ts` | Timestamp returned by Slack on successful delivery |
| `created_at` | Timestamp when the application sent the request |

Do not store tokens or full sensitive bodies to audit mentions. Store the message ID, event ID, mention type, and applied rule. Restrict access to audit records according to operational policy.

Track mention counts by workspace, channel, event type, and rule. Alert on abnormal spikes in `@channel` or `@everyone`, when a single incident triggers multiple mentions, or when a broadcast message is sent from an unauthorized event type.

When investigating a misfired mention, determine which event triggered the message, which policy selected the mention, which data source contained special syntax, and which deployment modified the formatter. Document the root cause and add regression tests before re-enabling the rule.

## 11. Pre-Enablement Checklist for Broadcast Mentions

- [ ] Scopes of `@here`, `@channel`, and `@everyone` are properly distinguished.
- [ ] Special mention syntax is emitted only when policy permits.
- [ ] Messages default to no broadcast mention.
- [ ] Mentions are chosen from an enum/allowlist, never taken verbatim from requests or user input.
- [ ] Dynamic data is placed in `plain_text` or escaped before insertion into `mrkdwn`.
- [ ] Block Kit fallback `text` is also controlled.
- [ ] `@everyone` is permitted only for the configured and approved `#general` channel.
- [ ] Workspace policies and app posting permissions have been verified.
- [ ] Deduplication, cooldown, aggregation, and escalation rules are in place.
- [ ] Audit metadata is recorded for every broadcast mention.
- [ ] Inputs with special tokens, markup characters, duplicate events, and policy rejections have been tested.
- [ ] Behavior has been verified in a test workspace before enabling in production.

Broadcast mentions should be a controlled decision in the notification pipeline. By defaulting to no mention, using allowlists, escaping dynamic data, and validating channels and approvals, a Java/Spring application can alert the right responders without accidentally waking up an entire channel or workspace.
