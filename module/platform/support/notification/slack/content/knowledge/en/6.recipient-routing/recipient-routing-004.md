# `conversations.open` and Sending Direct Notifications Based on Granted Permissions

When an alert concerns only one person, the application can send the notification to that person's direct message (DM) conversation. With the Slack Web API, the clear flow is to identify the recipient's Slack user ID, call **conversations.open** to open or retrieve the DM, and then use **chat.postMessage** to post the message to the channel ID returned by Slack.

Sending DMs must be controlled at both layers: the Slack app must hold the appropriate token and OAuth scopes, and the application must enforce rules deciding who is allowed to receive which notification types. Having permission to call the API does not mean every message is appropriate to DM to every member.

## 1. Distinguishing DM, Group DM, and Channel

- **1-on-1 DM (IM)** is a direct conversation between a bot or API caller and a single Slack user.
- **Group DM (MPIM)** is a direct conversation with multiple participants. It is a shared conversation, so all participants can see the messages and the member list.
- **Channel** is where notifications are sent to an organized group monitoring a topic. Channels can be public or private.

Choose the destination based on purpose:

| Need | Appropriate destination |
|---|---|
| Alert requiring an individual to act | 1-on-1 DM |
| Private update for an assignee | 1-on-1 DM |
| Joint discussion of an incident among a small defined group | Group DM or thread in an incident channel |
| Alert that the whole on-call team should observe together | Dedicated channel |
| General announcement for multiple teams | Team channel or approved notification workflow |

Do not create a large group DM as a substitute for a notification channel. Group DMs expose member lists to everyone, are hard to manage as membership changes, and can fragment discussions across many conversations. If each person needs separate private content, open an individual DM for each person.

## 2. DM Delivery Flow via the Slack Web API

**conversations.open** opens a DM or returns an existing conversation for the specified user set. For a 1-on-1 DM, pass the recipient's Slack user ID in the **users** field. The response contains a conversation object including the DM's **id**.

Then call **chat.postMessage** with the returned channel ID. Do not pass a display name or email in the **channel** field; the API requires a conversation ID. Do not fabricate channel IDs or assume a DM ID can be derived from a user ID.

~~~mermaid
sequenceDiagram
    participant App as Java/Spring
    participant Slack as Slack Web API
    participant User as Recipient
    App->>App: Check policy and Slack user ID
    App->>Slack: conversations.open(users=userId)
    Slack-->>App: conversation.id
    App->>Slack: chat.postMessage(channel=conversation.id)
    Slack-->>App: ok, message ts
    Slack-->>User: Message in DM
~~~

**conversations.open** can return an existing DM instead of creating a new conversation. Therefore, the application should treat Slack's response as the source of truth for the channel ID rather than assuming each send creates a brand-new DM.

## 3. Preparing Recipient Identity

### Using Slack User IDs

In business data, recipients are often represented by internal accounts, roles, or on-call rotations. Before calling Slack, resolve that information to a verified Slack user ID.

Example mapping:

| Internal recipient key | Slack user ID | Purpose |
|---|---|---|
| **payment-oncall** | Slack ID of the payments on-call engineer | Critical payment alerts |
| **support-owner-42** | Slack ID of the ticket assignee | Private ticket updates |
| **incident-commander** | Slack ID of the incident commander | Notifications requiring decisions |

The keys and IDs in this table are examples. Real IDs must come from the workspace where the Slack app is installed and be stored in controlled configuration or a mapping store. Do not derive user IDs from display names, usernames, or emails.

Store mappings between internal identifiers and Slack user IDs together with the workspace/team ID. A user ID from one workspace should not be used with a token from another workspace. When a user leaves the workspace or changes roles, update the mapping per organizational provisioning workflows.

### Should You Look Up by Email?

If the system only has an email address, you can look up the Slack user via the appropriate API, but this requires a scope to read user emails—typically **users:read.email**—and expands the personal data processed by the application. Prefer synchronizing Slack user IDs through identity management workflows or storing the mapping when users link their accounts.

If email lookup is unavoidable:

- Perform it only when there is a valid business purpose and appropriate permission.
- Normalize the email and handle not-found cases or inconsistent data.
- Do not log full email addresses unnecessarily.
- Do not use unverified lookup results to send sensitive notifications.

## 4. Required OAuth Scopes and Permissions

Each Slack API method requires an appropriate token type and scopes. For a 1-on-1 DM flow, you typically need permission to open DMs (**im:write**) and permission to post messages (**chat:write**). If opening a group DM, you need the corresponding MPIM permission (**mpim:write**) along with posting permission. Check the current scope requirements for each method in Slack's documentation and declare the right set of bot token scopes or user token scopes.

| Action | Typically required scope |
|---|---|
| Open or retrieve a 1-on-1 DM via **conversations.open** | **im:write** |
| Open or retrieve a group DM via **conversations.open** | **mpim:write** |
| Post a message to a DM via **chat.postMessage** | **chat:write** |
| Look up a user by email if truly needed | **users:read.email** along with appropriate user read permissions |

For a backend sending alerts under a bot identity, prefer bot tokens and bot scopes. Do not add user scopes just because a bot scope is missing. After modifying scopes, re-run the installation/authorization workflow so the token receives the new permissions.

Scopes only authorize the app to call the API within granted boundaries. They do not replace internal policies on recipients, notification opt-in/consent, or business data access controls. If a workspace admin restricts DMs or the app is not permitted to message certain user groups, honor that policy.

## 5. Opening a DM and Sending a Message with the Slack Java SDK

Add the Slack Java SDK to the project and create a **MethodsClient** from a securely loaded bot token. The example below opens a DM with a user, checks the response, and posts a message to the conversation ID returned by Slack:

~~~java
import java.io.IOException;

import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;

public class SlackDirectMessageSender {
    private final MethodsClient methods;

    public SlackDirectMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String sendToUser(String slackUserId, String text)
            throws IOException, SlackApiException {
        if (slackUserId == null || slackUserId.isBlank()) {
            throw new IllegalArgumentException("Slack user ID is required");
        }
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Message text must not be blank");
        }

        ConversationsOpenResponse opened = methods.conversationsOpen(request ->
            request.users(slackUserId)
        );

        if (!opened.isOk()
                || opened.getChannel() == null
                || opened.getChannel().getId() == null) {
            throw new SlackDeliveryException(
                "Unable to open Slack DM: " + opened.getError()
            );
        }

        String dmChannelId = opened.getChannel().getId();
        ChatPostMessageResponse posted = methods.chatPostMessage(request ->
            request.channel(dmChannelId).text(text)
        );

        if (!posted.isOk()) {
            throw new SlackDeliveryException(
                "Unable to send Slack DM: " + posted.getError()
            );
        }

        return posted.getTs();
    }
}
~~~

**SlackDeliveryException** in the example is an application-defined runtime exception. The code assumes **MethodsClient** is already configured with a bot token and required scopes. When using Spring, inject the client via constructor rather than creating a new client per message.

The return value is the timestamp (**ts**) of the posted message. You can store the timestamp alongside the internal event ID if related updates need to be posted to the DM thread. If only sending a standalone notification, there is no need to retain extra conversation data beyond what retention policies require.

## 6. Sending Group DMs Only When Truly Necessary

**conversations.open** can also open a group DM by passing a comma-separated list of user IDs. Example invocation:

~~~java
ConversationsOpenResponse opened = methods.conversationsOpen(request ->
    request.users("U01234567,U07654321")
);
~~~

The list in the example uses placeholder IDs. For group DMs, the **mpim:write** scope and appropriate posting permissions are required. Use a group DM only when all participants need to see the same content together and sharing the participant list is appropriate.

If the goal is to send the same alert to multiple people individually, iterate over the authorized list of Slack user IDs and open a 1-on-1 DM for each person. Apply rate limiting and per-recipient error handling so one failing recipient does not lose results for the rest.

Before sending a group DM, validate the member list after normalization and deduplication. Do not accept an arbitrary list of users from a public request to open a shared conversation.

## 7. Deciding Who Should Receive DMs

Do not send a DM merely because you know a Slack user ID. The router should apply an explicit policy before calling Slack:

1. Identify the event type and severity level.
2. Find the responsible role or person in the business system.
3. Look up the Slack user ID mapping in the right workspace.
4. Check whether the recipient has enabled that notification type and is authorized to view the corresponding data.
5. Select DM, channel, or thread according to configured rules.
6. Record the routing decision using a non-sensitive event ID and destination key.

For instance, a high-severity payment alert might DM the payments on-call engineer while also posting a summary in the operations channel. Routine status notifications might only update a channel or thread to avoid excessive DMs.

Provide recipient preferences for non-urgent notifications: per-event-type toggles, quiet hours, or preferred channels. For alerts mandated by operational policy, clearly document exceptions, owners, and audit mechanisms. Do not treat a Slack OAuth scope as consent to receive all notification types.

## 8. DM Content and Sensitive Data

DMs are still content stored in the workspace and can appear in history, search, retention, or administrative tools per organizational policy. Never send tokens, passwords, full payment details, unnecessary personal information, or raw stack traces into DMs.

A useful notification typically includes:

- Short title and priority level.
- Service or component emitting the event.
- Event/correlation ID for tracing.
- Occurrence timestamp and environment.
- Summary of impact and required action.
- Link to an authenticated internal system for viewing full details.

For content containing untrusted data, use the SDK's JSON serialization and choose an appropriate format. Do not concatenate JSON strings manually. When using Block Kit, provide fallback **text** and sanitize user-supplied characters before embedding them into **mrkdwn** sections.

## 9. Errors When Opening a DM or Sending Directly

The two steps—opening the conversation and posting the message—can fail independently. Record which step failed to address the root cause properly.

| Error or situation | Possible cause | Resolution |
|---|---|---|
| **missing_scope** when opening DM | Missing IM/MPIM open scope | Check token type, add required scope, and reinstall the app |
| User not found or not visible | Wrong Slack user ID, user in another workspace, or app lacks lookup access | Verify workspace and recipient mapping |
| Unable to open DM due to workspace policy | App or action is restricted | Check admin policies and recipient rules |
| **not_allowed_token_type** | Method rejects the token type being used | Use the token type required by the method |
| **channel_not_found** when posting | Channel ID from response is invalid or inaccessible to the token | Inspect **conversations.open** response, workspace, and permissions |
| **missing_scope** when posting | Missing **chat:write** | Grant the right scope and reinstall the app |
| HTTP 429 | Rate limit | Honor **Retry-After** before retrying |
| HTTP 5xx or network error | Temporary Slack or connectivity issue | Bounded retry with backoff |

With the Web API, inspect both the HTTP status and the **ok** and **error** fields in JSON. Do not treat HTTP 200 as delivery success if **ok** is false. Do not log raw tokens, DM contents, or sensitive responses.

## 10. Retries, Deduplication, and Rate Limiting

Opening a DM and posting a message are two separate requests. If **conversations.open** succeeds but **chat.postMessage** times out, Slack may have already received the message even though the application received no response. Retrying immediately can produce duplicate messages.

A resilient delivery pipeline should:

- Assign a stable **eventId** to each notification.
- Persist status keyed by event ID and recipient ID.
- Record DM-open results separately from message-post results.
- Cap retry attempts and use exponential backoff with jitter for transient errors.
- Honor **Retry-After** when Slack returns HTTP 429.
- Never continuously retry permission errors, nonexistent users, or revoked tokens.
- Track terminal/intermediate states such as sent, retrying, failed, or manual review needed.

When notifying multiple users, bound concurrency and rate-limit per workspace/API category. One recipient's failure should be recorded independently; do not re-send to everyone just because one DM failed. Consider consolidating repeated updates into a thread or channel rather than sending consecutive DMs.

## 11. Fallback Options When a DM Cannot Be Delivered

A DM may be unsuitable if the user ID is unmapped, the user is no longer in the workspace, the app lacks permissions, or organizational policy prohibits it. In such cases, the application needs a predefined fallback rule:

- Route the alert to an approved operational channel.
- Enqueue the notification to be processed after the mapping or permissions are fixed.
- Record the event in the internal system and notify the responsible team via an independent backup channel.

Do not automatically divert a private message to a broader channel. Before falling back, evaluate content sensitivity and the permissions of the new recipients. If no safe fallback destination exists, mark it failed and require intervention instead of leaking data.

## 12. Testing the DM Flow

Test most logic using mocks or simulated HTTP clients, then verify a minimal flow in a development workspace:

1. **conversations.open** returns an existing DM; the application uses the exact channel ID from the response.
2. Slack opens a new DM; the application posts the message to the returned conversation ID.
3. Slack returns **ok: false** when opening the DM; the application does not call **chat.postMessage**.
4. Opening the DM succeeds but posting fails; status records the exact failing step.
5. Recipient ID is wrong or belongs to another workspace; the application does not message the wrong person.
6. Missing **im:write** or **chat:write**; permission error is classified without infinite retries.
7. HTTP 429 includes **Retry-After**; the worker waits the specified duration.
8. Timeout after posting; status supports reconciliation to minimize duplicate messages.
9. Sending to multiple recipients; one failure does not discard results for other recipients.
10. Logs contain no tokens, full emails, or sensitive content.

Integration tests should use dedicated test users, sandbox channels/workspaces, and synthetic content. Never send test messages to real employees or production workspaces without approval.

## 13. DM Routing and Delivery Checklist

- [ ] Determined whether 1-on-1 DM, group DM, or channel is the right destination.
- [ ] Recipient is mapped to a Slack user ID in the right workspace.
- [ ] Checked notification preferences/policies and data access permissions.
- [ ] Token has the appropriate DM-open scope (**im:write** or **mpim:write**).
- [ ] Token has **chat:write** to post messages.
- [ ] Application calls **conversations.open** and reads the channel ID from the response.
- [ ] Application checks **ok** before calling **chat.postMessage**.
- [ ] Retries are bounded, honor **Retry-After**, and include deduplication.
- [ ] Fallbacks do not expose content to a broader audience.
- [ ] Tested in a sandbox workspace with no secrets logged.

By following these steps, a Java/Spring application can deliver direct notifications to the right recipients via the Slack Web API while keeping identity, permissions, content, and failure scenarios under control.
