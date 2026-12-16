# Slack Connect and notification audience visibility

## 1. What is Slack Connect?

**Slack Connect** enables organizations to communicate with one another inside a shared channel or in direct messages with external people. Participants continue using their own organization's workspace; joining via Slack Connect does not make them members with access to the partner's entire workspace.

In a Slack Connect channel, members from participating organizations can collaborate in a shared space. For example, a service provider's support team and a customer's engineering team can coordinate incident handling inside a shared channel. Each organization continues to manage its own users, policies, and workspace settings.

For a Java/Spring notification system, the key point is that **the destination channel determines who can potentially view the content**. If the application sends internal alerts to a Slack Connect channel, external members with access to that channel can read those alerts as well. Therefore, Slack Connect must be treated as a data-sharing boundary with another organization, not simply an internal channel with a few extra members.

Slack Connect does not automatically open access to the entire partner organization. External users must join the shared conversation or channel according to the invitation and approval workflow governing the workspace. Their access is scoped to the conversations they have joined and the policies of the participating organizations.

## 2. Distinguishing conversation types and participants

Different channel and conversation types have different visibility scopes. Never infer the audience solely from a channel's name or whether the channel is searchable.

| Type | Who can view content? | Implications for sending notifications |
|---|---|---|
| Internal public channel | Workspace members who can access and discover the channel per workspace policy | Suitable for internal information multiple teams should follow; public does not mean public on the Internet |
| Internal private channel | Members invited to the channel | Used for restricted groups; not every workspace member can read it |
| Slack Connect shared channel | Authorized members of participating workspaces in the channel | Content is visible to both internal staff and people from partner organizations |
| Internal DM | Participants in the conversation | Suitable for direct exchanges with a specific recipient scope |
| External DM via Slack Connect | Participants from the involved organizations | Content is shared directly with partners; do not use for internal-only information |

**Slack Connect and guest accounts are two different models.** With a guest, an external account is provisioned within the host workspace and granted access only to permitted channels. With Slack Connect, external users remain in their own organization's workspace and join a shared channel together. When auditing access, identify which model is actually in use.

A channel's scope can change over time—for instance, being shared with an additional organization or having new members invited. Consequently, the actual recipient list must be managed and reviewed periodically; never treat channel configuration at deployment time as immutable.

## 3. Who can see a notification?

When an application posts a message to Slack, the scope of who can view the content depends primarily on the target conversation and user membership in that conversation.

### 3.1 Messages in a channel

A message posted to a channel appears in that channel's conversation stream. Members with access can read the message subject to workspace permissions and policies. If it is a Slack Connect channel, participants from connected organizations can see the message too.

This applies to all content sent by the application, including:

- Text in the `text` field.
- Block Kit blocks such as section, context, fields, and buttons.
- Files or images shared directly into the channel.
- Reply content in threads and updates broadcast to the main stream.
- Links, titles, previews, or contextual metadata displayed alongside the message.

Do not assume only the main text carries sharing risk. A button can contain an internal URL; a context block can reveal a customer name; an attached file can hold logs or transaction data. Every component posted into a channel must be evaluated against the same audience scope.

### 3.2 Messages in a thread

A thread keeps replies attached to a root message. Replies in a thread share the same viewer scope as the channel containing the thread. Putting content inside a thread does not turn it into a private exchange between the reply sender and the root message creator.

The `reply_broadcast` parameter in `chat.postMessage` can make a reply also appear in the main channel stream. Broadcasting changes how a message is displayed and draws attention; it does not narrow or expand the list of members authorized to access the channel. If the channel is shared via Slack Connect, broadcast replies are still visible to external participants.

### 3.3 Mentions and push notifications

Mentioning a person or group draws the recipient's attention, but mentions do not grant access to users who are not in the conversation. Conversely, anyone with channel access can read the message even if they were not mentioned.

Whether a member receives a push notification also depends on active status, notification preferences, Do Not Disturb mode, muted channels, and Slack mention rules. Thus:

- **Having view access** does not guarantee receiving a push notification.
- **Being mentioned** does not guarantee the person has read or acted on the event.
- **Not being mentioned** does not keep content private from someone who is already a channel member.

Do not use mentions as an access-control or security mechanism. Access must be enforced at the conversation and data-policy level.

## 4. Data that can be exposed via Slack Connect

When posting messages to a shared channel, the application must assume external participants can view the message content and related items in the channel per their access rights. Commonly overlooked data types include:

| Component | Sharing risk | Mitigation |
|---|---|---|
| Service name, environment, version | Can reveal system architecture or internal deployment details | Share only information the partner needs; use appropriate names or identifiers |
| Error messages and stack traces | Can contain file paths, class names, queries, hostnames, or input data | Sanitize and summarize; never send raw stack traces to partner channels |
| Request/response payloads | Can contain personal data, tokens, or business data | Never send raw payloads; extract only approved fields |
| Correlation ID, trace ID, incident ID | Can enable lookups against internal systems if links are unprotected | Use opaque non-secret IDs; protect target dashboards and logs with separate authentication |
| URLs in messages or buttons | Can point to internal systems or broadly shared resources | Check URL access controls; avoid links with tokens in query strings |
| Attached files, screenshots, and logs | Can contain far more data than visible message text | Inspect content, metadata, and access permissions before uploading |

Slack Connect does not grant external users access to internal systems mentioned in a message. However, resource names, paths, link previews, and file contents can still leak even if they cannot open the target system. Never rely on a URL returning an access-denied error to consider the URL itself safe.

Retention, data export, compliance, and message deletion policies may depend on the configurations and policies of each participating organization. Do not assume deleting a message in the UI removes every copy, export, or record retained under another organization's policies. For sensitive content, follow your organization's data-sharing and retention rules before sending.

## 5. Designing routing policies by audience scope

Applications should classify content before choosing a channel. Routing solely by event type—such as sending every alert to `#alerts`—can leak internal data into a shared channel.

One design pattern is tagging events with classification labels and declaring which data classes each destination is permitted to receive. For example:

| Information type | Suitable destination | Notes |
|---|---|---|
| Internal infrastructure alerts, security info, stack traces | Internal channel with controlled membership | Never route to Slack Connect |
| Service status customers need to know | Approved Slack Connect channel | Send only approved status and impact details |
| Joint incident progress between two organizations | Incident thread in a Slack Connect channel | Keep internal investigation notes out of replies |
| Internal deployment reports | Internal deployment channel | Share external summaries only when clearly needed |

For instance, when `billing-api` detects a payment error, the system can produce two distinct messages for different purposes:

1. A full technical alert sent to the on-call team's internal channel, including trace ID and controlled log links.
2. A sanitized update sent to the customer's Slack Connect channel, stating only the affected service, timestamp, confirmed impact, and next update time.

Both messages may reference the same internal `incident_id`, but verbatim content should not be reused. Partner-facing messages should be built from a curated data model rather than merely stripping a few sensitive lines from a stack trace.

### Example destination and data classification configuration

An illustrative configuration can explicitly declare destinations and allowed data classes:

```yaml
slack:
  destinations:
    internal-alerts:
      channel-id: ${SLACK_INTERNAL_ALERTS_CHANNEL}
      audience: INTERNAL
      allowed-data-classes:
        - OPERATIONAL
        - CONFIDENTIAL

    customer-shared:
      channel-id: ${SLACK_CUSTOMER_SHARED_CHANNEL}
      audience: EXTERNAL_SHARED
      allowed-data-classes:
        - APPROVED_EXTERNAL
```

This is an application-defined configuration structure, not a Slack configuration schema. Environment variables merely illustrate injecting channel IDs; actual values must be managed per environment and access control rules. Never store webhook URLs or tokens directly in configuration files committed to Git.

Before sending, the notification service can enforce policy conceptually:

```java
public void notify(SlackEvent event, SlackDestination destination) {
    if (!destination.allowedDataClasses().contains(event.dataClass())) {
        throw new IllegalArgumentException(
            "Event data class is not allowed for this Slack destination"
        );
    }

    String safeMessage = messageSanitizer.renderFor(
        event,
        destination.audience()
    );

    slackSender.send(destination.channelId(), safeMessage);
}
```

This snippet only illustrates the policy check point; types `SlackEvent`, `SlackDestination`, `messageSanitizer`, and `slackSender` are application-defined components. In real implementations, verify data classification, recipient organization identity, channel approval status, block contents, URLs, and attachments before calling the Slack API.

## 6. Controlling Slack Connect permissions and configuration

Slack Connect can be subject to controls from multiple organizations. Having a valid token and a successful API call does not prove the content is appropriate to share with a partner. Governance processes should clarify:

- **Who is invited:** identify channel owners, partner organizations, and approvers for sharing.
- **Purpose of sharing:** whether the channel serves support, a project, or a specific business exchange; avoid reusing one shared channel across unrelated relationships.
- **Current members:** review participants from both sides and revoke access when they no longer need it.
- **Permitted apps:** confirm whether the Slack app or bot is allowed to be installed, join the channel, and post content in the shared channel under participating organizations' policies.
- **Permitted data:** agree on which information, files, and links can be shared; apply an approval workflow for sensitive data.
- **Retention and compliance:** understand retention, data export, auditing, and deletion request handling across stakeholders.

App installation permissions and message-posting permissions are two layers to evaluate separately. The bot token must have the proper scopes, the bot must be granted conversation access per Slack requirements, and the app must comply with workspace policies. A bot able to post to internal channels is not necessarily permitted to post to every Slack Connect channel.

Do not rely on inspecting channel names to determine the audience. Names like `#customer-support` or `#partner-alerts` can change or overlap across conventions. Manage channel IDs alongside metadata covering owner, partner organization, audience, and allowed data classifications. Whenever channel sharing status or membership changes, update the corresponding metadata through governance workflows.

## 7. Incoming Webhooks, Web API, and Slack Connect

The delivery method does not alter audience rules. A message sent via Incoming Webhooks or `chat.postMessage` is still visible to external participants if the target is a Slack Connect channel they have joined.

### Incoming Webhooks

An Incoming Webhook is typically bound to a single channel selected during setup. If the webhook targets a Slack Connect channel, content posted via that webhook is visible to members authorized to view that channel, including participants from partner organizations. Therefore, bind webhooks to the exact environment and audience; never share one webhook for both internal alerts and partner notifications.

A webhook URL is a secret. Anyone holding the URL can use it to post messages to the configured destination. Store the URL in a secret manager, do not write it to logs, and revoke or rotate it if exposed.

### Slack Web API and Slack SDK

With the Web API, the application typically specifies the channel when calling `chat.postMessage`. The Slack SDK provides a convenient Java client for calling the API. Either way, the routing layer must validate the destination before posting:

1. Look up the channel from approved configuration.
2. Verify the channel's audience and the event's data classification.
3. Build content tailored for that audience, including text, blocks, links, and attachments.
4. Send the message after policy checks pass.
5. Record the channel ID, delivery result, and event ID; never log tokens, webhook URLs, or sensitive content.

Do not accept a raw `channel_id` from an external request and post messages without allowlist validation. If a user can arbitrarily pick a Slack Connect channel, they could accidentally or intentionally send internal data outside the approved boundary.

## 8. Pre-send checklist for shared channels

Before every delivery to Slack Connect, review these questions:

1. Is the channel genuinely approved for communicating with the right partner organization?
2. Are the external members currently in the channel the intended recipients?
3. Does the event carry a data classification compatible with the `EXTERNAL_SHARED` audience?
4. Do text, Block Kit elements, buttons, URLs, files, and metadata contain any secrets, personal data, or internal information?
5. Do target links enforce proper authentication and authorization? Do link previews expose data?
6. Does the message require a mention or broadcast, or should it simply be a thread reply?
7. Should an audit record be saved capturing the event, destination, template version, and delivery outcome?

For sensitive data or high-impact notifications, include an approval step from the business owner or partner relationship manager before sending. Approval should be tied to specific content types and channels rather than acting as blanket permission for all future notifications.

## 9. End-to-end example: customer incident updates

Suppose a customer and a service provider share a Slack Connect channel for support coordination. `billing-api` detects a payment error in production.

**Internal side:** the notification service posts a full alert to the operations team's internal channel. Content includes severity level, trace ID, classified technical details, and a link to an internal dashboard. This channel is not shared with the customer.

**Partner side:** the system generates a separate update, such as: "Some payment transactions are experiencing processing delays. Engineering is investigating. Next update expected in 15 minutes." The message is posted to the approved Slack Connect channel and attached to the customer-facing incident thread. The update contains no stack traces, internal hostnames, payer data, or URLs to internal dashboards.

When the service recovers, the system posts a final reply to the same partner thread stating the recovery time and confirmed resolution status. Operations retains technical details inside internal systems. Both sides track the same incident while receiving only the level of detail matching their permissions and needs.

```mermaid
flowchart TD
    A[Payment error event] --> B[Notification service]
    B --> C[Classify data and audience]
    C --> D[Full alert for internal channel]
    C --> E[Sanitize content for partner]
    D --> F[Internal Slack channel]
    E --> G[Verify approved Slack Connect channel]
    G --> H[Slack Connect channel and thread]
```

## 10. Common design mistakes

- **Treating a public channel as public on the Internet:** public refers only to discoverability within a workspace under workspace policy, not open access on the Internet.
- **Treating Slack Connect as an internal channel:** participants from partner organizations in the channel can view messages, replies, and shared content there.
- **Assuming threads are private:** replies inherit the channel's viewer scope; `reply_broadcast` only changes display placement, not access rights.
- **Using mentions to control viewers:** mentions attract attention; they are not an authorization mechanism.
- **Sending the same payload internally and externally:** stack traces, dashboard links, sensitive IDs, and files may be inappropriate for external audiences.
- **Checking only the `text` field:** sensitive data can reside in blocks, button URLs, files, link previews, or metadata.
- **Believing a valid token means a channel is safe:** successful authentication does not prove a channel's audience matches the data.
- **Using channel names as policy keys:** names can change; manage channel IDs and approved audience metadata.
- **Ignoring changes in partner membership and policies:** viewer scope can evolve over the lifecycle of an integration.

When building a Slack notification system for Java/Spring, treat audience as part of the routing policy. Choose channels based on intended viewers, classify data before constructing messages, craft dedicated payloads for Slack Connect, and record delivery results. This approach enables teams to collaborate with partners while preserving internal information boundaries.
