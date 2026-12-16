# Mention Policies Based on Urgency and Handling Accountability

A Slack notification can be sent to the right channel and still fail to reach the person who needs to act. If every alert uses `@here`, `@channel`, or mentions the same group, on-call responders suffer from noise over non-urgent updates and start ignoring critical alerts. Conversely, if no one is mentioned during an incident needing urgent response, the message can sit unnoticed in a channel with nobody taking ownership.

In `SUPPORT_NOTIFICATION_SLACK`, mention policy must combine **urgency**, **service-owning team**, **active on-call role**, and **expected action**. A mention is an attention signal; it does not replace routing to the right channel, tracking incidents, acknowledging alerts, or escalation. The goal is to page the exact accountable people at the right time, using the smallest scope needed to resolve the issue.

## 1. Distinguishing Routing from Mentions

Routing decides where a message is posted. Mentioning decides who needs Slack's attention notification within that message.

| Decision | Question | Example |
| --- | --- | --- |
| Routing | Which channel does the notification belong in? | `payment-api` production goes to `#payments-alerts` |
| Mention | Who needs to react or monitor? | Payments on-call group is mentioned when severity is `CRITICAL` |
| Escalation | If recipients do not acknowledge, what happens next? | After timeout, escalate to incident commander or platform on-call |

Never use mentions to compensate for wrong routing. A database alert for `inventory-api` accidentally posted to the Payments channel is still a routing bug, even if it mentions the Platform group. Similarly, do not mention an entire channel just to make sure someone sees it; identify the accountable group and escalation path instead.

## 2. Standardizing Severity and Expected Action

Before deciding mentions, define severity consistently. Severity reflects impact and required response urgency, not merely exception class or error log frequency.

| Severity | Meaning | Expected action |
| --- | --- | --- |
| `INFO` | Informational event, no immediate action needed | Record or include in digest; no mention |
| `WARN` | Signs of anomaly, not yet requiring immediate on-call action | Owning team monitors in channel; mention only if explicit action is required |
| `ERROR` | Feature or service failing, owner needs to investigate | Mention service-owning group or appropriate support group |
| `CRITICAL` | Major impact, service outage, data loss, or severe SLA risk | Mention active on-call and incident commander if process requires |

Do not raise severity solely because the same error repeats many times. Frequency can be an escalation signal, but classification must weigh user impact, scope, duration, and recoverability. Severity escalation rules must be explicit so a burst of log noise does not wake the entire organization.

## 3. Mention Matrix by Severity and Accountability

A sample matrix for a Java/Spring application:

| Severity | Channel | Mention target | Condition |
| --- | --- | --- | --- |
| `INFO` | Info or digest channel | No mention | Event recorded, no action needed |
| `WARN` | Owning team's channel | No mention by default | Mention owner group only if review before a concrete deadline is required |
| `ERROR` | Service alert channel | Service-owning user group | Error impacts functionality and needs investigation during business hours or per SLA |
| `CRITICAL` | Service incident channel or incident command | On-call user group; optionally incident commander | Immediate response needed with runbook or concrete action steps |

Responsibility examples:

- `payment-api`: Payments team owns the service; Payments On-call handles active rotation.
- Shared database: Database/Platform team owns infrastructure; affected service teams are notified per impact scope.
- Deployment: service owners verify releases; Release/Platform joins only when pipeline or platform fails.
- Security: route to Security Incident channel and group per dedicated workflow; avoid mentioning broad engineering channels prematurely.

The matrix must be approved by service owners and on-call teams. Channel and group names in examples describe roles; production configs must use verified Slack IDs.

## 4. Choosing the Right Target: Individual, User Group, or Channel

Slack supports several mention formats in message content:

| Target | Syntax in message | When to use |
| --- | --- | --- |
| Single user | `<@U01234567>` | Specific person holding active responsibility with clear accountability |
| Slack user group | `<!subteam^S01234567>` | On-call or owning group with rotating schedules |
| Active users in channel | `<!here>` | Only when online channel members need immediate attention and policy allows |
| All channel members | `<!channel>` | Only for events truly affecting the whole channel and approved |
| Everyone in `#general` | `<!everyone>` | Special workspace-wide announcements; rarely appropriate for service alerts |

Prefer user groups for on-call roles because membership rotates on schedule. Mention a specific individual only when the system knows that person holds active responsibility at send time, such as an assigned incident commander. Never build mentions from display names or emails; resolve user IDs or user group IDs from verified Slack configuration/data.

`<!here>` and `<!channel>` have wide blast radii and interrupt many people. Never use them as a fallback when a user group cannot be found. If an accountable recipient cannot be resolved, log incomplete ownership/routing and follow defined operational fallback procedures.

## 5. Storing Group and User IDs in Configuration

Do not construct mentions from display names like `@payments-oncall`. Slack may not resolve that string into an active notification mention. Store verified IDs in managed configuration:

```yaml
slack:
  mention-policy:
    defaults:
      allow-broad-mentions: false
      mention-info: false
    owners:
      payment-api:
        owner-user-group-id: S_PAYMENTS_OWNERS
        oncall-user-group-id: S_PAYMENTS_ONCALL
      inventory-api:
        owner-user-group-id: S_INVENTORY_OWNERS
        oncall-user-group-id: S_INVENTORY_ONCALL
      platform-database:
        owner-user-group-id: S_DATABASE_OWNERS
        oncall-user-group-id: S_PLATFORM_ONCALL
```

Values like `S_...` are placeholders, not real Slack IDs. In a workspace, user group IDs typically start with `S`; user IDs typically start with `U` or Slack-assigned ID formats. Obtain IDs via Slack admin/configuration or appropriate APIs, then verify the bot can post to the channel and the workspace permits mentioning those groups.

Validate configuration at startup:

- IDs are non-empty and match expected format.
- Each service has owner and on-call groups aligned with policy.
- No `CRITICAL` rule points to a missing user group.
- Broad mentions are disabled by default; enabled only through explicitly approved rules.
- Changes to owner/on-call groups have an accountable owner and version history.

If the application supports multiple workspaces, never reuse one workspace's IDs in another workspace. Store mappings scoped by `teamId`/installation and pick IDs from the target workspace before building messages.

## 6. Building Mentions Safely in Java

Construct mention syntax from validated IDs, never from free-form text supplied by event producers:

```java
public final class SlackMentions {
    private SlackMentions() {}

    public static String user(String userId) {
        requireSlackId(userId, 'U');
        return "<@" + userId + ">";
    }

    public static String userGroup(String userGroupId) {
        requireSlackId(userGroupId, 'S');
        return "<!subteam^" + userGroupId + ">";
    }

    private static void requireSlackId(String id, char expectedPrefix) {
        if (id == null || id.isBlank() || id.charAt(0) != expectedPrefix) {
            throw new IllegalArgumentException("Invalid Slack recipient ID");
        }
    }
}
```

The prefix check above is minimal for illustration. In production, validate the full ID format against Slack specifications and accept IDs only from vetted configs or installation stores. Never let event payloads supply raw `<@...>` strings to inject arbitrary mentions.

When assembling a message, separate content and mention construction:

```java
String text = SlackMentions.userGroup(oncallGroupId)
    + " *CRITICAL: payment-api lost database connectivity.*\n"
    + "Environment: `prod`\n"
    + "Incident: `INC-4821`\n"
    + "Action: check runbook and acknowledge incident.\n"
    + "Runbook: <https://docs.example.com/runbooks/payment|Open runbook>";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(text)
    .mrkdwn(true)
    .unfurlLinks(false)
    .unfurlMedia(false)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

In the Slack Java SDK, builder method names vary by version. In Block Kit, mentions must reside inside text objects supporting `mrkdwn`; `plain_text` does not parse mention syntax. Top-level `text` should also contain a clear summary for notification previews and screen readers.

## 7. Deciding Mentions via Policy, Not Scattered Service Branches

Do not scatter `if (severity == CRITICAL)` conditionals across business services. Build a policy resolver accepting a normalized event and ownership metadata, returning an authorized recipient list.

Model example:

```java
enum Severity {
    INFO, WARN, ERROR, CRITICAL
}

record NotificationEvent(
    String eventId,
    String service,
    String environment,
    String eventType,
    Severity severity,
    boolean requiresAction,
    String incidentId
) {}

record ServiceOwnership(
    String ownerUserGroupId,
    String oncallUserGroupId
) {}

record MentionDecision(
    List<String> userGroupIds,
    List<String> userIds,
    boolean immediate,
    String reason
) {}
```

A simple resolver applying the matrix:

```java
MentionDecision decide(
    NotificationEvent event,
    ServiceOwnership ownership
) {
    return switch (event.severity()) {
        case INFO -> new MentionDecision(
            List.of(), List.of(), false, "Informational event"
        );
        case WARN -> event.requiresAction()
            ? new MentionDecision(
                List.of(ownership.ownerUserGroupId()),
                List.of(), false, "Owner review requested"
            )
            : new MentionDecision(
                List.of(), List.of(), false, "No immediate action"
            );
        case ERROR -> new MentionDecision(
            List.of(ownership.ownerUserGroupId()),
            List.of(), false, "Service owner investigation"
        );
        case CRITICAL -> new MentionDecision(
            List.of(ownership.oncallUserGroupId()),
            List.of(), true, "On-call response required"
        );
    };
}
```

This is an illustrative policy. Production implementations must verify IDs are non-empty before constructing decisions, factor in environment and event type, and optionally add an incident commander or specialist group. Do not automatically add both owner and on-call groups if one suffices; fan out only when workflow requires it.

Persist `reason` or `policyRuleId` with the notification record to explain why a group was mentioned. This aids auditing when recipients report noisy pings or missed pages.

## 8. Mentioning by Active On-Call Responsibility

Service owners and on-call rotations may differ. Owners carry long-term service quality responsibility; on-call responders handle active shifts. For `ERROR` during business hours, mentioning the owner group may fit. For `CRITICAL` outside hours, mentioning the on-call group is usually right.

When schedules rotate, do not hardcode individual user lists in the application. Sync user groups or active responders from your scheduling/incident management system, then store a recipient snapshot per notification event. Snapshots explain who was targeted when the alert fired even after shifts change.

If fetching active responders from an external system:

- Validate returned data and map to Slack user IDs.
- Define a clear fallback if the schedule API is unreachable.
- Never fall back to `@channel` just because an on-call lookup failed.
- Record lookup timestamp and assignment source for auditing.
- Alternatively, mention a Slack-managed on-call user group kept synced with the rotation schedule.

For major incidents, clearly distinguish the incident commander or incident lead role. This role coordinates and communicates updates while on-call engineers handle technical mitigation. Separating roles prevents everyone from getting pinged while no one coordinates.

## 9. Rules Restricting Broad Mentions

`<!here>`, `<!channel>`, and `<!everyone>` carry high blast radii. Gate them behind a policy allowlist so business services cannot invoke them directly.

A control policy might include:

- Disable broad mentions by default across all severities.
- Allow `<!here>` only in designated incident channels during critical incidents when no reliable on-call user group exists.
- Allow `<!channel>` only when an incident impacts all channel members and an owner approved it.
- Never use `<!everyone>` for routine service alerts; reserve it for workspace-wide communications workflows.
- Log `policyRuleId`, reason, and approver/role whenever a broad mention is used.

Workspace administrators can restrict who may use broad mentions. Applications must not assume including mention syntax guarantees a notification; test in a real workspace and respect administrative policies.

## 10. Avoiding Repeated Mentions and Controlling Escalation

One incident can emit many similar events. If every event mentions on-call, a team can receive dozens of pings within minutes. Separate incident-open alerts from follow-up updates:

1. When the incident opens, mention the accountable group per severity.
2. Repeated events for the same incident go into the thread or update the root message without re-mentioning by default.
3. When severity escalates, impact expands, or acknowledgement SLA expires, policy may trigger a new escalation.
4. Once acknowledged, stop repeated mentions for the same escalation stage while continuing thread status updates as needed.
5. When recovered, post a resolution notice stating impact duration.

Escalation should be driven by incident state and unacknowledged duration, not raw duplicate event count. For example, if `CRITICAL` stays unacknowledged by on-call for 5 minutes, escalate to the incident commander; then follow the runbook. A 5-minute threshold is an example—align with actual SLAs.

Never treat Slack API returning `ok: true` as proof a responder read or accepted responsibility. That only confirms Slack accepted the message. Confirming human acknowledgement requires an explicit workflow such as an interactive button, reaction event handler, or incident management integration.

## 11. Mentions in Block Kit and Notification Previews

Block Kit presents alerts cleanly, while mentions must still live inside text fields supporting Slack formatting. Example:

```java
List<LayoutBlock> blocks = List.of(
    HeaderBlock.builder()
        .text(PlainTextObject.builder().text("Critical payment incident").build())
        .build(),
    SectionBlock.builder()
        .text(MarkdownTextObject.builder().text(
            SlackMentions.userGroup(oncallGroupId)
                + " *payment-api production lost database connectivity.*"
        ).build())
        .fields(List.of(
            MarkdownTextObject.builder().text("*Severity*\nCRITICAL").build(),
            MarkdownTextObject.builder().text("*Incident*\n`INC-4821`").build()
        ))
        .build()
);

String fallback = "CRITICAL: payment-api production lost database connectivity. "
    + "Payments On-call response required. Incident INC-4821.";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallback)
    .blocks(blocks)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

Top-level fallback text should name the requested team/role and the reason. When displayed in notification previews or via screen readers, recipients still understand who needs to act. Test how Slack renders mentions inside blocks in a sandbox workspace; never place mentions in `plain_text` expecting Slack to notify users.

## 12. Mentions Must Accompany Concrete Actions

A mention is only helpful when recipients know what to do. Avoid messages reading only `<!subteam^...> Error!`. Provide enough context for responders to act immediately:

- **Event:** what is happening, written in plain language.
- **Impact:** affected service, environment, user group, or functionality.
- **Severity:** `WARN`, `ERROR`, or `CRITICAL` with rationale.
- **Owner:** owner, on-call, or incident commander.
- **Action:** acknowledge incident, check dashboard, follow runbook, or update ticket.
- **Links:** safe dashboard/runbook/ticket URLs containing no tokens or sensitive data.

Message example:

```text
<!subteam^S_PAYMENTS_ONCALL> *CRITICAL — payment-api production cannot connect to primary database.*

Impact: checkout is failing.
Incident: INC-4821
Action: acknowledge incident and follow database connectivity runbook.
Dashboard: <https://monitoring.example.com/incidents/INC-4821|Open dashboard>
```

The group ID in the example is a placeholder. Production content should avoid placing payment details, personal data, access tokens, or signed URLs in Slack.

## 13. Testing Mention Policies

Test both policy decisions and message payloads:

| Scenario | Expected outcome |
| --- | --- |
| `INFO` in any environment | No mention |
| `WARN` without action needed | No mention, eligible for digest |
| `WARN` requiring owner review | Mention only owner group per rule |
| `ERROR` on `payment-api` | Mention Payments owner group |
| `CRITICAL` on `payment-api` production | Mention Payments On-call group in the right incident channel |
| `CRITICAL` on shared database | Mention Database/Platform On-call; fan out to affected service owners if policy dictates |
| Missing on-call group | Do not fall back to `@channel`; flag missing ownership and use fallback workflow |
| Invalid user group ID | Validation fails before sending |
| Incident already acknowledged | Do not repeat mention for same escalation stage |
| Severity escalated from `WARN` to `CRITICAL` | Apply new policy and mention active on-call |
| Two events for same incident | Only initial open alert mentions; follow-ups grouped per policy |
| Non-allowlisted broad mention | Resolver refuses generating `<!here>`/`<!channel>`/`<!everyone>` |
| Message uses Block Kit | Mentions reside in `mrkdwn`; fallback text still conveys required action |

In unit tests, mock `MentionPolicyResolver` dependencies and verify recipient lists per case. Verify renderers never generate mentions from arbitrary strings. In integration tests, use a test Slack workspace with dedicated user groups and channels; verify Slack resolves mentions, bot permissions, and notification behavior. Never test broad mentions in live operational channels.

## 14. Monitoring Mention Quality

Mention policies should be observed to spot excessive pinging or missing accountability. Track:

- Mention counts by severity, service, channel, and user group.
- Percentage of `CRITICAL` alerts acknowledged within SLA.
- Repeated mentions for the same incident/escalation stage.
- Cases where policy failed to resolve owner/on-call groups.
- Broad mention requests, rejections, and approvals.
- Incidents escalating due to missed acknowledgement.
- Responder feedback on non-actionable or misrouted alerts.

Logs should record `eventId`, `incidentId`, `policyRuleId`, severity, route, recipient group ID, and decision reason. Never log tokens or unnecessary personal data. Periodically review service-owner mappings and on-call schedules so mentioned teams stay aligned with current operations.

## 15. Implementation Principles

- Determine severity from impact and required action.
- Separate channel routing decisions from mention decisions.
- Use user group IDs for owner/on-call groups and user IDs for specifically accountable individuals.
- Do not mention on `INFO`; restrict `WARN`; mention owners on `ERROR`; page on-call on `CRITICAL` per policy.
- Disable broad mentions by default; allow them only via allowlists and approval workflows.
- Never use display names or emails as mention identifiers; never accept arbitrary mention markup from event payloads.
- Mention only when there is an expected action, runbook, or clear intake workflow.
- Group updates for the same incident and re-mention only when severity or escalation stage changes.
- Never treat Slack response `ok: true` as human acknowledgement.
- Test recipients, Block Kit, fallback text, and notification behavior in a sandbox workspace.

A strong mention policy reaches the right accountable role without waking people who do not need to participate. When severity, ownership, and escalation are modeled centrally, a Java/Spring application can use Slack as a clear, auditable, low-noise incident coordination channel.
