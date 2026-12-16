# Mentioning Users, User Groups, and Channels by Identifier

## 1. Why Mention by ID?

In a Slack notification, simply posting a message to a channel is sometimes not enough. Recipients need to know who is responsible, which group needs to take ownership, or which channel holds the related discussion. Mentions create direct links to users, user groups, or channels in Slack and can trigger notifications according to each recipient's settings.

Do not build mentions by concatenating `@` with a display name or username. Names can change, are not unique, or may no longer be used by Slack as identifiers. Slack provides ID-based mention syntax to reliably reference the right object in a workspace.

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can build messages using the Slack Web API, Slack SDK, Incoming Webhooks, and Block Kit. The business layer should provide a meaningful recipient key, while the routing component looks up verified Slack IDs and produces the appropriate mention syntax. This ensures notifications reach the right person, group, and channel without leaking data or causing noise.

## 2. Common Mention Forms

Slack supports the following primary reference forms inside `mrkdwn`-parsed content:

| Target | Syntax | Meaning |
| --- | --- | --- |
| User | `<@U012ABCDEF>` | Mentions a Slack member by user ID. |
| User group | `<!subteam^S012ABCDEF>` | Mentions a user group by group ID. |
| Channel | `<#C012ABCDEF>` | Creates a link to a channel by channel ID. |
| Active members | `<!here>` | Broadcasts to active members in the channel, subject to Slack behavior and policy. |
| Channel members | `<!channel>` | Broadcasts to members of the channel. |
| Workspace members | `<!everyone>` | Workspace-level broadcast where Slack permits, typically tied to `#general`. |

The IDs in the table are illustrative examples. Retrieve real IDs from the corresponding workspace and installation; never fabricate IDs from user names or channel names.

## 3. Mentioning a User by User ID

To mention a member, use the syntax:

```text
<@USER_ID>
```

Example:

```text
<@U012ABCDEF> please check report export job EXP-8241.
```

Slack resolves the ID to the corresponding user and renders the mention in the message. This still references the right user even if they change their display name. A string like `@minh.nguyen` is just name-based text; do not rely on it to identify a recipient or guarantee that Slack creates a proper mention.

The application should maintain a verified mapping between internal accounts and Slack user IDs. The mapping should be scoped to tenant, Slack installation, and workspace:

| Internal Field | Meaning |
| --- | --- |
| `tenantId` | Tenant owning the account or event. |
| `installationId` | Slack app installation being used. |
| `teamId` | Workspace containing the user. |
| `internalUserId` | User identifier in the application. |
| `slackUserId` | User ID assigned by Slack. |
| `status` | Link status, e.g., `ACTIVE`, `PENDING`, or `REVOKED`. |

Before generating a mention, verify the mapping is active and belongs to the same workspace as the token. If a user mapping belongs to a different workspace, do not reuse that ID merely because the same person has accounts in multiple workspaces. If the mapping is missing or revoked, the router should return a routing error or select a tenant-configured fallback, such as the owning team's channel.

Mentioning someone in a channel is not the same as sending a DM. A mention only references the user inside the posted message; to send a direct message, the application must open or locate the appropriate DM conversation and send the message to that conversation ID. Do not assume passing a user ID into the `channel` field of `chat.postMessage` always replaces the DM-opening flow.

## 4. Mentioning a User Group by User Group ID

A Slack user group represents a set of members, such as an on-call operations team, L2 support, or payment operations. Mentioning a user group notifies the responsible group without listing individuals.

User group mention syntax:

```text
<!subteam^USER_GROUP_ID>
```

Example:

```text
<!subteam^S012ABCDEF> please acknowledge the payment-service alert.
```

User group IDs usually start with `S...`, but the application should treat IDs as Slack-issued identifiers and verify them against workspace data rather than only checking the prefix. You can look up user groups via the appropriate Slack Web API method, such as `usergroups.list`, and store a `recipientKey` to group ID mapping scoped to the installation.

Example mapping:

| `recipientKey` | Verified User Group ID | Purpose |
| --- | --- | --- |
| `platform-oncall` | `S012PLATFORM` | Platform on-call operations group. |
| `payment-operations` | `S012PAYMENTS` | Payment incident response group. |
| `customer-support-l2` | `S012SUPPORTL2` | Level 2 support group. |

The IDs above are dummy data. In a real application, do not use the group handle or name as the primary key because they can change. Check that the user group still exists, is enabled, and belongs to the right workspace before using it.

Mentioning a user group can notify its members according to Slack behavior and each person's notification preferences. Do not mention a group for every event merely because a group ID is available. Restrict mentions by event type, severity, and team ownership; if an event is purely informational, post the content without a mention.

## 5. Referencing a Channel by Channel ID

To create a link to a channel inside message content, use the syntax:

```text
<#CHANNEL_ID>
```

Example:

```text
Please follow the discussion in <#C012ABCDEF>.
```

Slack resolves the channel ID into a channel link and displays the corresponding channel name. This is more durable than typing `#platform-operations` as plain text, because channel names can change.

Important distinction: `<#CHANNEL_ID>` is a reference/link to a channel. It is not a broadcast mention and does not automatically notify all members of that channel. To post to a channel, the `channel` field of `chat.postMessage` must still be set to the target channel ID. The `<#...>` syntax in the body merely helps readers open the referenced channel.

Before generating a channel link, check that the channel belongs to the relevant workspace/installation and that recipients have access according to Slack policy. Do not link to another tenant's channel or an internal channel when a message is sent to a channel with external members.

## 6. Distinguishing Channel References from Broadcast Mentions

Two syntaxes are easily confused:

- `<#C012ABCDEF>`: creates a link to a specific channel.
- `<!channel>`: broadcasts to members of the current channel.

Similarly, `<@U012ABCDEF>` mentions one specific user, whereas `<!here>` and `<!everyone>` have broader scope. Broadcast mentions can disrupt many people and generally trigger stronger notifications than a regular channel link.

Use broadcasts only when an event demands immediate attention and operational policy allows it. For example, a severe production outage affecting the entire service might warrant `<!here>` in the incident response channel. A normal completed report job should not use `<!channel>`.

Slack may enforce restrictions by channel, workspace, sender permissions, or conversation type. Do not assume every broadcast mention is allowed everywhere. If Slack rejects or does not parse a mention as expected, inspect the response and workspace policy rather than testing multiple mention variants in production.

## 7. Mentions in `text` and Block Kit

Mentions are parsed inside Slack content that supports `mrkdwn`. With `chat.postMessage`, the `text` field generally supports this syntax. In Block Kit, use a text object with `type: "mrkdwn"` for the section requiring mentions.

Example message with a user mention in `text`:

```json
{
  "channel": "C012ABCDEF",
  "text": "<@U012ABCDEF> please check the alert for report-service."
}
```

Example mention inside a Block Kit section:

```json
{
  "channel": "C012ABCDEF",
  "text": "On-call operations team needs to check the payment-service alert.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "<!subteam^S012ABCDEF> please take ownership of the *payment-service* incident."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Follow related channel: <#C012FEDCBA>"
        }
      ]
    }
  ]
}
```

`plain_text` renders content literally and does not parse mention syntax like `mrkdwn`. If a mention is needed, place it in a field supporting `mrkdwn`; if you only need to display user-entered strings, prefer `plain_text` to avoid accidental interpretation as mentions or links.

The message-level `text` field should contain clear fallback content when the message uses blocks. If the mention is critical for assignment or triage, express it in natural language in the fallback—such as "On-call operations team needs to acknowledge the incident"—rather than relying solely on a mention token inside a block.

## 8. Building Mentions with the Slack SDK for Java

The application can construct mention syntax after looking up and verifying the ID. Example:

```java
public final class SlackMentions {
    private SlackMentions() {}

    public static String user(String slackUserId) {
        return "<@" + requireId(slackUserId) + ">";
    }

    public static String userGroup(String userGroupId) {
        return "<!subteam^" + requireId(userGroupId) + ">";
    }

    public static String channel(String channelId) {
        return "<#" + requireId(channelId) + ">";
    }

    private static String requireId(String id) {
        if (id == null || id.isBlank() || id.contains("<") || id.contains(">")) {
            throw new IllegalArgumentException("Invalid Slack identifier");
        }
        return id;
    }
}
```

The validation above is only a basic syntax guard. It does not prove the ID exists or belongs to the current workspace. Verification must happen when creating or updating mappings, and the router must check that the mapping belongs to the right installation before rendering the message.

Example sending a message with the Slack SDK:

```java
String mention = SlackMentions.user(recipient.slackUserId());
String safeSummary = escapeSlackMrkdwn(event.summary());
String message = mention + " " + safeSummary;

ChatPostMessageResponse response = slack.methods(botToken)
    .chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(message)
    );

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

`escapeSlackMrkdwn` is the application helper used to escape untrusted content before concatenating it into a message with Slack syntax. Do not escape the mention string just created by the application, because escaping `<` and `>` causes Slack to display the syntax as plain text instead of parsing it as a mention.

With Incoming Webhooks, the same mention syntax can be used in the payload's `text` field or Block Kit `mrkdwn` objects. The webhook URL only determines the target channel; it does not replace verifying user or group IDs in the message content.

## 9. Handling Input Data to Avoid Unintended Mentions

A common risk is concatenating user-entered content directly into `mrkdwn`. Users may enter strings resembling mentions, broadcasts, or Slack links. If the application puts that raw content into a message, Slack may parse it as special syntax and trigger unwanted notifications or links.

Clearly separate two kinds of content:

- **Application-generated syntax:** mentions, links, and formatting built from verified IDs according to system rules.
- **Untrusted text:** names, notes, titles, or user-entered content; must be escaped or rendered using `plain_text`.

Example basic escape helper for content inserted into `mrkdwn`:

```java
public static String escapeSlackMrkdwn(String value) {
    if (value == null) {
        return "";
    }
    return value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Escape each input text segment before combining it with mention syntax built from trusted data. Do not escape the entire message after inserting mentions, as that turns mentions into plain display strings. If data needs no formatting, use `plain_text` to avoid building `mrkdwn` from arbitrary content.

## 10. Recipient Selection Rules and Avoiding Spam

Mentions increase the chance that responsible people notice a notification, but overusing them causes recipients to ignore alerts. Define mention policies by event type and severity:

| Event Type | Appropriate Recipient | Suggested Mention Policy |
| --- | --- | --- |
| Severe production incident | On-call group or current responder | Mention the responsible group or individual; use broadcast only if mobilizing the whole channel is required. |
| Background job failure needing action | Job owner or operations team | Mention requester or owning group per mapping. |
| Normal job completion | Results tracking channel | Usually no mention needed. |
| Business update needing approval | Approver or authorized group | Mention the responsible person/group and include a record link. |
| Informational notice | Appropriate channel | Do not mention if no action is required. |

Do not use `<!channel>` or `<!everyone>` as a substitute for recipient routing. If only one team needs to act, mention that specific user group or owner. If readers only need to be pointed to another channel, use a channel link `<#...>` instead of a broadcast.

For recurring alerts, group messages by incident, post updates in threads, or apply rate limits. Do not mention the same group on every retry or every failed health check when there has been no meaningful state change.

## 11. Testing Mentions and Routing

Testing must verify both syntax and routing context:

- **User mention:** verified user ID produces the proper `<@...>` string and belongs to the installation's workspace.
- **User group mention:** group ID exists, is active, and maps to the right tenant/workspace.
- **Channel link:** referenced channel ID belongs to a valid workspace; link is not confused with a broadcast mention.
- **Broadcast policy:** `<!here>`, `<!channel>`, and `<!everyone>` appear only when event type and policy permit.
- **Plain text:** user data displays verbatim without accidentally creating mentions.
- **Mrkdwn escaping:** input strings containing `<`, `>`, or `&` do not create unintended mentions or links.
- **Tenant isolation:** tenant A's mapping cannot generate mentions for users or groups belonging to tenant B.
- **Delivery:** message is delivered to the target channel; Slack response is checked and status recorded.

Unit tests can verify mention-building helpers without calling real Slack. Integration tests should use a test workspace/channel with dedicated test user groups and accounts. Never send broadcast mentions in production channels to test syntax.

## 12. Diagnosing Mention Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `<@...>` renders as plain text | Content is in `plain_text`, was escaped, or ID is not parsed in that context. | Use a `mrkdwn`-capable field; verify syntax and ID. |
| Mention points to wrong person | Mapping uses wrong workspace or relies on name instead of ID. | Re-lookup user ID in the correct installation and update mapping. |
| User group mention does not resolve | Wrong group ID, group missing/disabled, or workspace mismatch. | Re-query user groups via Slack API and verify status. |
| Channel link cannot be opened | Wrong channel ID, channel deleted, or viewer lacks access. | Verify channel mapping and membership permissions. |
| Message triggers overly broad notifications | Broadcast mention used instead of user/group mention. | Replace with appropriate user/group mention or channel link. |
| User content creates unintended mentions | Unescaped data concatenated into `mrkdwn`. | Escape input text or use `plain_text`. |

When the Slack API returns an error, inspect `ok` and `error` along with channel, token, and payload context. Do not keep retrying with the same invalid ID or payload; fix the mapping or renderer first.

## 13. Pre-Production Checklist for Enabling Mentions

- [ ] User IDs, user group IDs, and channel IDs are retrieved from Slack and stored per installation/workspace.
- [ ] Internal mappings are tied to `tenantId`, `installationId`, and an active status.
- [ ] The router checks permissions and workspace before generating mentions.
- [ ] Mentions use ID syntax in `mrkdwn`; never constructed from display names or arbitrary usernames.
- [ ] Channel links `<#...>` are distinguished from `<!channel>` broadcasts.
- [ ] Broadcast mentions are used only when genuinely needed and allowed by policy.
- [ ] User-entered data is escaped or rendered via `plain_text`.
- [ ] Fallback `text` on block messages clearly names the person or group that needs to act.
- [ ] Unit tests cover users, user groups, channels, escaping, and tenant isolation.
- [ ] Integration tests use a test workspace/channel and never broadcast in production.

## 14. Key Principles to Remember

Use `<@USER_ID>` to mention a user, `<!subteam^USER_GROUP_ID>` to mention a user group, and `<#CHANNEL_ID>` to link to a channel. These syntaxes must be placed inside content that supports `mrkdwn`. A channel link is not a broadcast mention; `<!here>`, `<!channel>`, and `<!everyone>` have wide notification reach and must be strictly controlled.

In Java/Spring, look up and verify IDs against tenant, installation, and workspace before rendering. Separate application-generated syntax from untrusted text, escape input data or use `plain_text`, and send through the adapter. Mention only the people or groups responsible for taking action; for informational notices, simply post to the appropriate channel. This practice keeps recipients focused on actionable information and cuts down on unnecessary alert noise.
