# Distinguishing App Delivery Mechanisms from Slack Users' Notification and DND Settings

In the `SUPPORT_NOTIFICATION_SLACK` module, Java/Spring applications send alerts to Slack using Incoming Webhooks or the Slack Web API. A request accepted by Slack proves only that the message was posted into the conversation according to the app's permissions. It **does not mean** every member received a push notification, heard a sound, or read the message immediately.

Slack separates posting a message from notifying individual users. The application controls content, target conversation, thread, mentions, and send timing according to system policy. Slack and user settings decide how notifications appear on desktop or mobile—or whether they are suppressed by Do Not Disturb (DND), quiet schedules, muted channels, and personal preferences.

Understanding this boundary helps design more accurate alerts: delivering to the right channel is one thing; ensuring a human notices an alert is a separate requirement that often needs dedicated on-call or paging workflows.

## Two Independent Layers: Posting Messages vs. Notifying Users

You can picture the flow as follows:

```text
Java/Spring Application
        |
        | Incoming Webhook or Web API
        v
Slack accepts and posts message to conversation
        |
        v
Slack evaluates per-member notification rules
        |
        +--> Desktop notification (if enabled and eligible)
        +--> Mobile push (if enabled and device allows)
        +--> No immediate alert (DND, mute, preferences...)
        +--> Message remains in channel/thread for later reading
```

| Layer | What the app controls | What the app cannot guarantee |
| --- | --- | --- |
| Message delivery | Payload, channel ID, thread timestamp, blocks, mention syntax, and API call timing | Whether recipients read or saw the message |
| Access rights | Tokens, OAuth scopes, installation, and permission to post to conversation | Whether users are online or devices have connectivity |
| Personal alerts | Can emit valid mention syntax or post to the right conversation | Bypassing DND, channel mutes, personal notification settings, or OS settings |
| API outcome | Determines whether Slack accepted the send operation | Confirming a push reached a device, a sound played, or a human responded |

Therefore, a `SENT` status in a Java/Spring system should mean Slack accepted the delivery per the API response. Never name states `USER_NOTIFIED`, `PUSH_DELIVERED`, or `READ` without reliable signals proving those facts.

## Incoming Webhooks and Web API Decide Where Messages Are Posted

Incoming Webhooks are tied by Slack to a configured destination inside a Slack app. The application posts `text` or `blocks` payloads to the webhook URL. Webhooks suit one-way alerts to a fixed channel; webhook URLs must be protected like secrets.

The Slack Web API uses a bot token and channel ID to select conversations at runtime. `chat.postMessage` can post new messages or thread replies via `thread_ts`. This mechanism fits when the application routes dynamically by tenant, severity, workspace, or thread.

Both mechanisms only create messages. Neither Incoming Webhooks nor `chat.postMessage` offers a general parameter letting an app force Slack to fire push notifications regardless of recipient preferences. A successful API call is never proof that any device received a notification.

Example Web API payload posting to a channel:

```json
{
  "channel": "C0123456789",
  "text": "Alert: payment-api is experiencing high error rates."
}
```

If Slack returns a success response, the app can record the message as accepted and save the returned `ts`. Do not infer that all channel members were notified.

## Mentions Can Trigger Notifications, but Cannot Bypass DND

In Slack `mrkdwn`, mention a user by user ID:

```text
<@U0123456789> please check the payment-api alert.
```

Broader mentions such as `<!here>` or `<!channel>` can be used when truly necessary to alert members in a channel. `<!everyone>` applies broadly in appropriate conversations. These syntaxes can trigger notification behavior per Slack's rules and user preferences; they are not commands forcing every device to chime.

| Syntax | Meaning | Usage consideration |
| --- | --- | --- |
| `<@USER_ID>` | Mention a single user | Mention only accountable responders or those needing to act |
| `<!here>` | Mention active channel members per Slack's definition | Can disturb the whole team; do not use for every event |
| `<!channel>` | Mention channel members | Reserve for notices genuinely needing the whole channel's attention |
| `<!everyone>` | Broad mention in supported conversations | Use only with clear operational justification |

Actual notifications still depend on DND, quiet schedules, mutes, mention settings, and devices. If a user paused or disabled notifications, an app cannot ask Slack to override that choice. Also avoid injecting mentions from untrusted data: resolve user IDs from Slack or a verified directory, then format mention syntax in the application layer.

## User-Managed DND and Notification Settings

Do Not Disturb is Slack's mechanism allowing users to pause notifications. Users can enable DND manually, set a recurring DND schedule, or snooze notifications for a period. While DND is active, messages still post into channels or DMs, while Slack defers or suppresses alerts according to client behavior and settings.

Beyond DND, users can customize:

- Global notification levels, sounds, and desktop/mobile display behavior.
- Which channels notify and which channels are muted.
- Mention handling and custom highlight keywords.
- Whether thread replies trigger notifications.
- Notification schedules, active devices, and OS-level notification permissions.

Workspace admins can manage certain policies or defaults depending on plan and organization configuration. Still, alerting apps should never assume authority to override individual members' notification preferences.

Apps should respect DND and notification preferences. Never try to alter DND, unmute channels, spam broad mentions, or loop repeated sends to force attention. If an alert is genuinely urgent and demands acknowledgement, use an organization-approved on-call/escalation workflow.

## Thread Messages Do Not Guarantee Notifications for Everyone

When posting replies, the app passes `thread_ts` pointing to the root message's timestamp. Replies stay grouped inside the thread and keep the main channel cleaner. However, whether a member gets notified on a reply depends on whether they follow the thread, are mentioned, and their personal notification settings.

`reply_broadcast` can additionally display a thread reply in the main channel stream. This helps channel members see updates in the main feed, yet should not be treated as guaranteed push delivery to everyone. Broadcast only when an update matters to the entire channel; for technical progress notes, keeping replies inside the thread creates less noise.

Example posting a reply with the Slack Java SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Root cause confirmed and patch deployment is in progress."));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Here, the API confirms the reply was posted to the thread. The app still does not know which members received a push or read the reply. If a specific individual must be alerted, add a verified mention only when business logic warrants it.

## DMs and Ephemeral Messages Also Have Limitations

An application can open a DM via the appropriate conversations API and post to that conversation ID. A DM is a message destination, not a guarantee that the user is online or gets an instant push. DND and notification preferences still govern how Slack alerts on DMs.

`chat.postEphemeral` posts content visible only to one user inside a channel and does not create durable history like standard messages. Ephemeral messages fit contextual feedback or action guidance, but should not be the sole channel for critical alerts needing an audit trail. Nor should you assume ephemeral messages bypass DND or always trigger push notifications.

Choose destinations by purpose:

| Need | Suitable delivery | Limitations to keep in mind |
| --- | --- | --- |
| General alert for operations team | Channel with clear routing and accountable members | Not all members receive pushes |
| Updates on an incident | Thread on the root message | Reply alerts depend on following, mentions, and preferences |
| Requesting action from one person | DM or verified user mention | DND and personal settings still apply |
| Temporary feedback on a channel action | Ephemeral message | Does not replace persistent messages or paging systems |
| Severe incident requiring confirmation | Slack channel/DM combined with approved on-call system | Must track acknowledgement and escalation outside message posting |

## Designing Alerts for Low Noise and Clear Accountability

Do not use broad mentions for every event. A notification policy should define severity, recipients, intent, and urgency:

| Level | Suggested presentation/delivery | Mention policy |
| --- | --- | --- |
| Informational | Summary channel or digest | No mention |
| Warning | Owning team's channel with context and runbook link | Usually no broad mention; mention individual only if concrete action needed |
| Critical | Configured on-call channel stating impact and remediation steps | Mention person/on-call group per policy; trigger paging when assured acknowledgement is required |
| Recovery | Reply in incident thread or update status message | Avoid re-mentioning the whole group unless waking additional people is necessary |

A useful alert typically answers: what happened, which service/environment is affected, severity, timestamp, accountable person/team, and next step. Use Block Kit to highlight status and runbooks; never rely on emojis or colors alone.

Deduplication, cooldowns, grouping, and digests can run in the application layer before calling Slack. This lowers message and mention volume while DND stays under user control. Application quiet hours (if implemented) are an app-level sending policy; never confuse them with Slack's personal DND.

## When You Need Guaranteed Responder Receipt and Acknowledgement

Slack is a collaboration channel, not standalone proof that an on-call engineer woke up. For critical alerts, a more reliable workflow is:

1. Post the message to the verified on-call channel.
2. Trigger an incident/page in the organization's on-call system.
3. Wait for acknowledgement from the accountable responder within SLA.
4. If unacknowledged, escalate according to on-call rotation and approved policy.
5. Sync handling status back to the Slack thread so the team shares context.

In this model, Slack carries collaborative context while acknowledgement comes from the on-call platform or explicit confirmation controls. Never mark an incident acknowledged merely because `chat.postMessage` returned `ok: true`.

If an organization uses Slack alone for on-call, design an explicit acknowledgement workflow, test it on real devices and workspaces, and define fallback accountability when responders enable DND or disable push notifications. No message-sending parameter guarantees overriding all of those settings.

## Example: Purposeful Message Design with Mentions

The following example builds a mention from a verified user ID and escapes dynamic text before assembling `mrkdwn`:

```java
String trustedMention = "<@" + validatedOnCallUserId + ">";
String safeService = SlackMrkdwnEscaper.escape(serviceName);
String safeSummary = SlackMrkdwnEscaper.escape(summary);

String text = trustedMention
    + " please check alert for *" + safeService + "*\n"
    + safeSummary
    + "\nRunbook: " + trustedRunbookUrl;

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(onCallChannelId)
    .text(text));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

This demonstrates message construction, not guaranteed push delivery. `validatedOnCallUserId`, `onCallChannelId`, and `trustedRunbookUrl` must come from verified configuration or directories. Never read mention markup or URLs directly from untrusted input. If the user has DND active, Slack may still defer the notification.

## Testing Content and Notification Behavior

Separate API delivery testing from notification behavior testing:

| Scenario | What the app can verify | What must not be concluded |
| --- | --- | --- |
| `chat.postMessage` returns `ok: true` | Message accepted by Slack | Every channel member received a push |
| Message contains valid `<@USER_ID>` | Payload mentions the right user ID | The user definitely heard a chime |
| User has DND enabled | Message may still appear in conversation | App can force Slack to ignore DND |
| Channel is muted | API may still post if permissions allow | Members are alerted as if unmuted |
| Thread reply | Reply attaches to right `thread_ts` | All channel members receive alerts |
| `reply_broadcast` enabled | Reply also surfaces in channel per Slack behavior | Broadcast guarantees pushes to everyone |
| `chat.postEphemeral` succeeds | Ephemeral text sent to user in channel | Content is persisted like normal messages or bypasses DND |
| On-call system logs acknowledgement | Verified acknowledgement per on-call workflow | Slack response alone proves responder took ownership |

Unit tests verify routes, mention formatting, thread timestamps, severity levels, and anti-spam rules. Integration tests confirm messages land in the right channel/thread of a test workspace. DND, mute, and push behavior should be tested manually in a test workspace using controlled accounts and devices; never treat API send success as device notification state.

## Implementation Principles

- Treat `ok: true` as Slack accepting the message, not as a user receiving or reading a notification.
- Separate app delivery config from individual members' DND, mute, and notification preferences.
- Use direct mentions or deliberate broad mentions; avoid overusing `<!here>`, `<!channel>`, or `<!everyone>`.
- Never attempt to alter or bypass DND or personal notification choices.
- Use threads to group incident updates; broadcast replies only when the whole channel needs visibility.
- DMs and ephemeral messages remain subject to notification limits; ephemeral messages do not replace durable history.
- Apply deduplication, grouping, cooldowns, and digests to reduce noise.
- For alerts requiring assured acknowledgement, integrate dedicated on-call/paging and escalation systems.
- Measure API delivery, acknowledgement, and resolution as distinct signals.

Distinguishing application delivery mechanisms from Slack users' notification and DND settings helps Java/Spring systems set accurate expectations. The application is responsible for sending well-structured content to the right conversation with appropriate mentions; Slack and its users decide how notifications are surfaced. When guaranteed responder intake is required, build explicit acknowledgement and escalation rather than treating a successful send response as proof someone woke up.
