# Titles, Summaries, Severity Levels, and Next Actions

## 1. Goal of a Good Slack Notification

A useful Slack notification must help recipients quickly understand what happened, how severe the impact is, and what they need to do next. Readers often view messages among many other conversations, possibly on mobile or while simply skimming a channel. If the title is vague, the summary is verbose, severity is inconsistent, or there is no clear action, recipients will have to investigate on their own before even knowing whether the notification concerns them.

For a Java/Spring system sending operational alerts, task results, and business updates, content needs to be designed around the decision the recipient must make. A production error alert needs to indicate which service is affected and who needs to take ownership. A successful task may only need status, key metrics, and a link to the results. A business request needs to state the owner, deadline, and pending action.

In the `SUPPORT_NOTIFICATION_SLACK` module, Incoming Webhooks, Slack Web API, Slack SDK, and Block Kit are content delivery mechanisms. They do not decide whether a message is clear. The application must normalize the title, summary, severity, and next action before the renderer transforms them into `text` or `blocks`.

## 2. Four Questions a Message Must Answer

Before designing the layout, identify four questions:

1. **What happened?** A short title naming the event, target, and status.
2. **Why should the recipient care?** The summary states the impact, scope, or notable result.
3. **How urgent is it?** Severity reflects impact and required response time, not the message author's emotion.
4. **Who needs to do what next and when?** The action must have a concrete verb, an accountable owner, and a deadline if applicable.

A message does not necessarily need many blocks. If the event is purely informational, a title and a one-sentence summary may suffice. If investigation is required, add data fields and links to a dashboard, runbook, or source record.

## 3. Writing Specific and Scannable Titles

The title is usually the first part recipients read. It needs to distinguish this event from other messages in the same channel. A good title typically combines:

- Event type or target: report export job, payment service, support request.
- Status: failed, completed, pending, recovered.
- Short identifier when needed: `EXP-8241`, `INC-2058`.

Examples:

| Vague title | More specific title |
| --- | --- |
| An error occurred | `report-service` failed to export report `EXP-8241` |
| Job failed | Customer sync job failed in production |
| System alert | Payment error rate exceeded threshold over 10 minutes |
| Completed | November revenue report is ready |
| Action needed | Request `CS-2048` has 30 minutes left before SLA breach |

Avoid putting entire stack traces, payloads, or long explanations in the title. Do not use a severity-only title such as `[ERROR]` because it does not tell where the error occurred. Severity can be a prefix, but it must accompany a specific event.

A scannable convention is:

```text
[SEVERITY] Target + event + status
```

For example: `[ERROR] payment-service failed to process transaction`. Keep a consistent order within the same module so recipients quickly recognize the message type.

## 4. Summary: State Facts and Impact

The summary answers “what happened and what is the impact?”. Write it from observed data, avoiding speculation about root causes without evidence.

A helpful summary typically includes:

- **Event:** the action or state that occurred.
- **Target:** the related service, job, record, or dataset.
- **Scope:** number of records, requests, tenants, or regions affected if allowed to share.
- **Impact:** which users or workflows are being affected.
- **Timestamp:** when it occurred or the measurement window, including timezone when needed.

Poor example:

```text
Processing job failed. Please check.
```

Better example:

```text
Job EXP-8241 stopped after processing 8,200/10,000 records. The remaining 1,800 records have not been exported; the report is not yet ready for the finance team.
```

The summary should not assert a root cause if the system only recorded a symptom. Write “database connection timed out” when logs confirm a timeout; do not write “database overloaded” without supporting metrics. Clearly distinguish facts, hypotheses, and investigation directions.

## 5. Building a Consistent Severity System

Severity indicates the level of impact and response priority. It should not be chosen arbitrarily by each service or developer. Define shared criteria and apply them consistently across all notification types.

A reference scale:

| Severity | When to use | Response expectation |
| --- | --- | --- |
| `INFO` | Normal events, successful outcomes, or updates requiring no intervention. | Read when convenient; no need to wake on-call. |
| `NOTICE` | Notable changes or events to monitor without severe impact. | Relevant team reviews during normal workflow. |
| `WARNING` | Signs of anomaly, increased risk, or action needed before becoming an incident. | Owner checks within the defined timeframe. |
| `ERROR` | A feature or job has failed and needs investigation or recovery. | Service-owning team acknowledges and handles per SLA. |
| `CRITICAL` | Severe incident with major ongoing impact, risk of data loss, or widespread outage. | Trigger the defined incident/on-call process. |

This is a reference taxonomy; an organization may use four levels or different names, but must publish the criteria and corresponding actions. Avoid creating too many overlapping levels that leave senders unsure which level to pick.

Severity must reflect impact, not how annoying an error looks. An exception in a staging test job is not automatically `CRITICAL`; a payment failure affecting many users may require a high level even if the log is only one line.

## 6. Distinguishing Severity, Priority, and Status

These three concepts are often conflated:

- **Severity:** how serious the impact is.
- **Priority:** the order in which work should be handled relative to other work, which may depend on deadlines and resources.
- **Status:** the current state of the event or work item, e.g., `OPEN`, `INVESTIGATING`, `MITIGATED`, `RESOLVED`.

For example, an alert may have `WARNING` severity, high priority because an SLA deadline is approaching, and status `OPEN`. A `CRITICAL` incident may have transitioned to `MITIGATED` while still requiring monitoring. Do not change severity to `SUCCESS` when an incident recovers; keep the historical impact level and update the status.

Display these fields separately when they are meaningful to recipients:

```text
Severity: ERROR
Status: INVESTIGATING
Priority: P1
```

Do not use color or emoji as the sole signal. Write severity in text so the message remains clear across different clients, themes, or assistive technologies.

## 7. Tying Severity to Measurable Criteria

To reduce disagreement, define criteria based on impact and scope. For example:

| Criterion | Evaluation question |
| --- | --- |
| User scope | How many users or customers are affected? |
| Functional level | Is a secondary feature failing or is a core business flow stopped? |
| Data | Is there risk of data loss, corruption, or exposure? |
| Recoverability | Is there a safe workaround or can the system self-recover? |
| Duration | Is the impact ongoing or a transient glitch that already recovered? |
| Obligations | Is an SLA, deadline, or legal/contractual requirement violated? |

Example policy:

- `WARNING`: error rate increased but remains below disruption threshold; workaround exists and no widespread impact confirmed.
- `ERROR`: a critical job failed and needs an owner to handle before downstream workflows are affected.
- `CRITICAL`: a core service is down, data is at risk of loss, or major impact is ongoing.

Specific numeric thresholds should be defined according to SLOs, SLAs, and product characteristics. Do not copy a single generic percentage threshold across all services.

## 8. Writing Next Actions with Concrete Verbs

The action section needs to tell recipients what to do. Phrases like “Please check”, “Attention needed”, or “Monitor further” are usually not clear enough without saying what to check, where, and who is accountable.

Use the structure:

```text
Action: [verb] [target] at [link/system]
Owner: [team or role]
Deadline: [timestamp or SLA]
```

Examples:

| Generic phrasing | Clear action |
| --- | --- |
| Check error | Open the `report-service` dashboard, inspect the `EXPORT_TIMEOUT` error group, and identify unprocessed records. |
| Monitor system | On-call team monitors payment error rate for the next 10 minutes. |
| Handle request | Customer Operations picks up ticket `CS-2048` and updates the assignee before 16:00 UTC. |
| Rerun job | After verifying input data, rerun `EXP-8241` following the report export runbook. |

Do not suggest destructive actions such as deleting data or rerunning jobs that could create duplicate transactions without verification conditions. For risky actions, state pre-check steps clearly and link to an approved runbook.

## 9. Specifying Accountable Owners and Deadlines

A message sent to a channel does not guarantee someone will take ownership. If action is needed, state the accountable role or team. Verified users or user groups can be mentioned, but there is no need to mention every member in the channel.

Example:

```text
Owner: platform-oncall team
Response SLA: within 15 minutes
Action: verify health checks and check the DB connection runbook.
```

Deadlines should have a specific timestamp or clear duration. If using relative time such as “within 15 minutes”, the system should measure from occurrence time or send time under a clear convention. For teams across multiple time zones, display UTC or an agreed timezone.

Mentioning `<!channel>` or `<!here>` should be reserved for cases that truly require broad mobilization. If a specific team is responsible, mention that group's ID or state the team name per convention. If no response is needed, do not fabricate a fake action just to make the message look urgent.

## 10. Designing Information Order in a Message

Readers usually scan top-down. Put the most important information first and supporting details later.

A recommended layout:

1. **Title:** event and status.
2. **Summary:** what happened, impact, and scope.
3. **Severity/status:** current level and state.
4. **Key fields:** service, environment, job ID, time, metrics.
5. **Action:** what to do, owner, deadline.
6. **Links:** dashboard, runbook, or source record.
7. **Traceability:** event ID, correlation ID, or reference code.

Not every message needs to display every field. For `INFO`, owner and deadline can be omitted. For `CRITICAL`, action and on-call owner need to appear early. For successful results, metrics and output download links may matter more than severity.

## 11. Operational Alert Content Template

An operational alert should help on-call decide whether immediate investigation is needed and where to start.

```text
[CRITICAL] payment-service failed to process transactions

Summary: Transaction failure rate reached 38% over the last 5 minutes. New payment flow is affected in production.

Severity: CRITICAL
Status: OPEN
Service: payment-service
Environment: production
Started: 09:15 UTC
Scope: payment API

Action: platform-oncall team inspect the payment dashboard and gateway error runbook immediately.
Response SLA: per P1 incident process.
Dashboard: https://internal.example/observability/payment
Runbook: https://internal.example/runbooks/payment-failure
Correlation ID: corr-72ab19
```

If the root cause is not yet confirmed, describe only symptoms and impact. As more evidence arrives, update the message or thread with investigation findings. Do not put full stack traces or tokens into Slack.

## 12. Task Result Content Template

Task result notifications usually do not need broadcast mentions. Recipients need to know which task, what outcome, key numbers, and where to retrieve outputs.

```text
[SUCCESS] November revenue report is ready

Summary: Job EXP-8241 processed 10,000/10,000 records in 42 seconds; 0 failed records.

Status: COMPLETED
Environment: production
Completed at: 09:42 UTC

Action: Open the results page to view and download the report.
Results: https://internal.example/exports/EXP-8241
Event ID: evt-91d8f0
```

If a task fails, state processed and remaining record counts, a safe error code, retryability, and preconditions before retrying. Do not write “retry immediately” if the task is not idempotent or risks creating duplicate data.

## 13. Business Update Content Template

Business notifications need to state the target, change, workflow impact, and who needs to act.

```text
[ACTION REQUIRED] Support ticket CS-2048 approaching SLA breach

Summary: Ticket is unassigned with 30 minutes remaining before committed response deadline.

Severity: WARNING
Status: UNASSIGNED
Assigned team: Customer Operations
SLA deadline: 16:00 UTC

Action: Pick up ticket CS-2048, assign an owner, and update the response plan.
Ticket: https://internal.example/support/CS-2048
```

Only include customer information or ticket details in approved channels. If a channel has external members, use a data-minimized summary or direct recipients to the business system with access control.

## 14. Converting Content to Block Kit

Block Kit helps separate headers, data fields, and actions. Even when using blocks, the message-level `text` field should still contain a standalone summary meaningful when the visual layout is not rendered.

Example payload:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] Job EXP-8241 failed in production. Processed 8,200/10,000 records. report-operations team needs to review the error list.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Report export job failed"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Severity*\nERROR" },
        { "type": "mrkdwn", "text": "*Status*\nOPEN" },
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Task*\nEXP-8241" },
        { "type": "mrkdwn", "text": "*Processed*\n8,200/10,000" },
        { "type": "mrkdwn", "text": "*Duration*\n42 seconds" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Impact:* Report is not ready. Remaining 1,800 records have not been exported."
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Action:* report-operations team review error list before deciding to rerun."
      },
      "accessory": {
        "type": "button",
        "text": {
          "type": "plain_text",
          "text": "Open details"
        },
        "url": "https://internal.example/exports/EXP-8241",
        "action_id": "open_export_details"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Event: evt-91d8f0 | Correlation: corr-a18d2c"
        }
      ]
    }
  ]
}
```

IDs and URLs in the example are dummy data. In real applications, channels must be selected by a resolver per tenant and installation; URLs must be constructed from trusted systems. The button only opens the details page, while permission to view data must be enforced at the destination page.

## 15. Neutral Content Data Model in Java

Content should be normalized before the renderer converts it to a Slack payload. A simple application model might look like this:

```java
public record NotificationContent(
    String title,
    String summary,
    Severity severity,
    NotificationStatus status,
    List<ContentField> fields,
    NextAction nextAction,
    List<NotificationLink> links,
    Instant occurredAt,
    String eventId,
    String correlationId
) {}

public enum Severity {
    INFO, NOTICE, WARNING, ERROR, CRITICAL
}

public record ContentField(String label, String value) {}

public record NextAction(
    String instruction,
    String owner,
    Instant dueAt
) {}
```

This model contains no `channel`, `blocks`, `mrkdwn`, Slack user IDs, or tokens. `owner` should be a logical team/role or application-managed recipient key; the adapter converts it to a mention only if policy permits.

Before rendering, validate required fields per message type. For example, `CRITICAL` requires impact, assignee/team, and action; `INFO` may only need title, summary, and link. Do not force every notification to carry the same number of fields if doing so makes messages long and hard to read.

## 16. Rendering Titles, Severity, and Actions in Spring

The renderer should take a validated model and produce both fallback text and blocks. Example sketch:

```java
public SlackMessage render(NotificationContent content) {
    String fallback = "[" + content.severity() + "] "
        + content.title() + ". " + content.summary();

    List<LayoutBlock> blocks = new ArrayList<>();
    blocks.add(HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.title())
            .build())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.summary())
            .build())
        .fields(List.of(
            MarkdownTextObject.builder()
                .text("*Severity*\n" + content.severity())
                .build(),
            MarkdownTextObject.builder()
                .text("*Status*\n" + content.status())
                .build()
        ))
        .build());

    if (content.nextAction() != null) {
        blocks.add(SectionBlock.builder()
            .text(PlainTextObject.builder()
                .text("Action: " + content.nextAction().instruction())
                .build())
            .build());
    }

    return new SlackMessage(fallback, blocks);
}
```

This is an architectural example; builders and block types must match the project's Slack SDK version. A real renderer needs to escape untrusted data when using `mrkdwn`, check length limits, omit empty fields, and ensure the fallback contains sufficient essential content.

Do not put channel routing logic or secret reading into the renderer. The renderer only formats content; the destination resolver and transport adapter are responsible for choosing where to send and calling Slack.

## 17. Avoiding Noisy Message Patterns

A clear message can still create noise if sent at the wrong frequency or with an inappropriate severity. Common design mistakes:

- **Every exception is `CRITICAL`:** recipients lose the ability to distinguish severe incidents.
- **Title only says “Error” or “Alert”:** does not indicate which service or task is involved.
- **No impact stated:** recipients do not know which users or workflows are affected.
- **No owner:** the channel receives the message, but nobody takes accountability.
- **Mentioning the entire channel for routine info:** creates unnecessary notifications.
- **Sending every heartbeat as a message:** the channel quickly floods.
- **Repeating the same alert with no changes:** recipients struggle to spot new events.
- **Putting long logs or stack traces in messages:** obscures the required action and risks data exposure.
- **Using color/emoji instead of text:** readers or assistive technologies may miss the severity.

Group repeated alerts by incident key, update the message or thread when status changes, and emit a new message only for notable events. Severity and mentions must be policy-driven, not chosen to make a message stand out.

## 18. Keeping Content Consistent on Status Updates

If the application uses `chat.update`, the initial message can transition from `OPEN` to `INVESTIGATING`, `MITIGATED`, and then `RESOLVED`. When updating, keep the event-identifying title and change status, summary, and action accordingly.

Example:

| Status | Action content |
| --- | --- |
| `OPEN` | On-call team verify dashboard and start investigation. |
| `INVESTIGATING` | Checking gateway errors; root cause not yet confirmed. |
| `MITIGATED` | Traffic shifted to backup region; continue monitoring error rate. |
| `RESOLVED` | Error rate returned to normal threshold; complete post-incident follow-up. |

Do not alter historical severity to make an incident look milder after recovery. Both `Severity: CRITICAL` and `Status: RESOLVED` can be shown together. If detailed progression needs to be preserved, post replies in the thread instead of overwriting every milestone via `chat.update`.

## 19. Checking Content Quality Before Sending

A content validator can verify the following conditions before calling Slack:

- Title clearly states the target and status, not just an error code.
- Summary contains confirmed facts and primary impact.
- Severity belongs to a valid taxonomy and matches its criteria.
- Status reflects current state and is not used in place of severity.
- Action uses a concrete verb; when needed, includes owner and due time.
- Links belong to allowed domains and point to authenticated pages.
- Content contains no tokens, webhook URLs, full stack traces, or unauthorized data.
- Mentions only target accountable and verified users/groups.
- Fallback `text` makes sense even when blocks are not rendered.
- Message does not repeat an open alert without meaningful change.

Not every condition is mandatory for every notification type. Separate schemas can be defined for `OPERATIONAL_ALERT`, `JOB_RESULT`, and `BUSINESS_UPDATE` to validate by purpose.

## 20. Testing Content and Severity Policy

Unit tests should verify both content and classification decisions:

- Events with widespread impact are classified according to defined severity criteria.
- Test errors or self-recovered glitches are not escalated to `CRITICAL` just because an exception occurred.
- Titles contain the required target and status.
- Summaries do not assert unconfirmed root causes.
- Actions specify the right owning team and deadline.
- `INFO` does not trigger unnecessary mentions.
- `CRITICAL` includes appropriate actions and intake workflow.
- Fallback text conveys the event, severity, and next step adequately.
- Content does not exceed Slack limits and contains no secrets.
- Status updates preserve severity and event identity.

Integration tests should use a test channel to inspect actual messages on desktop and mobile. Gather feedback from recipients on scannability, action clarity, and alert frequency; adjust taxonomy and templates based on operational workflows rather than author intuition alone.

## 21. Pre-Production Template Checklist

- [ ] Title names the event, target, and status.
- [ ] Summary states confirmed facts, scope, and impact.
- [ ] Severity follows consistent criteria and is not confused with priority/status.
- [ ] Next action uses a concrete verb, with owner and deadline when needed.
- [ ] Recipients are chosen by accountability; mentions are no broader than necessary.
- [ ] Links point to dashboards, runbooks, or records with access control.
- [ ] Fallback text is understandable when Block Kit is not rendered.
- [ ] Content contains no secrets, unnecessary personal data, or long logs.
- [ ] Templates distinguish operational alerts, task results, and business updates.
- [ ] Rules exist for alert grouping, deduplication, and status updates.
- [ ] Unit tests check severity, title, summary, next action, and sensitive data.
- [ ] Integration tests verify layout and readability on real Slack clients.

## 22. Key Principles to Remember

A good Slack message starts with a specific title, followed by a fact-based summary, impact-driven severity, and a next action with an accountable owner. Distinguish severity from priority and status; apply severity levels consistently; state impact rather than just reporting errors; and write actions using verbs so recipients know what to do.

In Java/Spring, normalize content into a neutral model before rendering into `text` or Block Kit. Fallbacks must be self-explanatory, links must be safe, mentions must target the right people, and messages should be grouped or updated as state changes. When recipients can understand the event, assess urgency, and begin acting after a single scan, the notification has done its job without turning the channel into a log stream.
