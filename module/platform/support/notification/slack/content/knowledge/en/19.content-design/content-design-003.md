# Templates for Alerts, Task Results, Reports, and State Changes

## 1. Why Design Notification Templates?

A Slack notification system typically sends several types of content: incident alerts, background job results, periodic reports, and state updates. If every service concatenates message strings on its own, content easily misses key fields, reads poorly on mobile, becomes hard to test, and stays inconsistent across teams.

Templates standardize presentation while preserving each event's data. For `SUPPORT_NOTIFICATION_SLACK`, the goal is for recipients to quickly answer four questions:

1. What happened?
2. What is the current severity or outcome?
3. What is the scope of impact and where are the key details?
4. What should recipients do next?

A good template has a stable information order, clear labels, actionable data, and just enough content. Slack Block Kit provides components such as `header`, `section`, `fields`, `context`, and `actions` to structure messages. Not every notification needs every component; add a component only when it helps recipients understand or act faster.

## 2. Four Main Template Categories

Start with four categories based on the purpose of the message:

| Category | Question recipients need answered | Core information |
|---|---|---|
| Alert | Is there an issue needing immediate attention? | Service name, severity, environment, symptom, impact, timestamp, and investigation link |
| Task result | What was the outcome of the job run? | Task name, status, duration, processed counts, errors, and results link |
| Report | What are the trends or results over a time period? | Reporting period, scope, key metrics, notable changes, and full report source |
| State change | What state did it transition from and to? | Previous/new state, timestamp, actor, reason, and next step |

Do not use one generic template and only swap the title across all four categories. Alerts must highlight urgency and immediate action; task results must state completion or failure clearly; reports must show scope and trends; state changes must clarify the transition and actor.

## 3. Shared Layout Framework

A common baseline structure can be shared across templates:

1. **Title:** describes the event or target, short and contextual.
2. **Summary:** one or two sentences stating what happened and the current outcome.
3. **Key details:** labeled fields prioritizing values recipients need to decide.
4. **Actions or links:** dashboard, runbook, job page, report, or incident.
5. **Secondary context:** timestamp, originating source, reference ID, or environment.

In Block Kit, this framework typically maps as follows:

| Content role | Suggested Block Kit element |
|---|---|
| Title | `header` with `plain_text`, or `section` if formatting is needed |
| Summary | `section` with `mrkdwn` |
| Key details | `section.fields` or separate sections |
| Actions | `actions` with URL buttons or interactive buttons |
| Secondary context | `context` with `plain_text` or `mrkdwn` |

Messages with `blocks` should include a top-level `text` field containing a helpful summary. This serves as fallback content for notifications or clients that do not render full blocks and supports accessibility. Never leave `text` as a generic word like `Notification`.

## 4. Alert Template

Alerts usually appear when the system detects a condition needing attention. Recipients must recognize severity, affected service, and immediate next steps without reading a long log snippet.

An alert should include:

- Affected service or component name.
- Severity per organization-wide convention.
- Environment and region when meaningful.
- Symptom or trigger condition, with metrics and thresholds if available.
- Detection time and duration if known.
- Verified impact; if unknown, state clearly that it is being assessed.
- One primary action such as opening a dashboard or runbook.

Block Kit payload example:

```json
{
  "channel": "C012ABCDEF",
  "text": "SEV-2: billing-api has elevated transaction failure rate in production. Open the billing dashboard to investigate.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API: elevated error rate"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*SEV-2* — transaction failure rate exceeded warning threshold. Team is investigating root cause."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Service*\nbilling-api"
        },
        {
          "type": "mrkdwn",
          "text": "*Environment*\nproduction"
        },
        {
          "type": "mrkdwn",
          "text": "*Error rate*\n8.4% (threshold 5%)"
        },
        {
          "type": "mrkdwn",
          "text": "*Detected at*\n2026-12-13 10:15 UTC"
        }
      ]
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Open dashboard"
          },
          "url": "https://monitoring.example.com/d/billing",
          "action_id": "open_billing_dashboard"
        },
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Open runbook"
          },
          "url": "https://wiki.example.com/runbooks/billing-errors",
          "action_id": "open_billing_runbook"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Source: Support Notification · Incident: inc-7f21"
        }
      ]
    }
  ]
}
```

Numbers and URLs in the example are illustrative. In production, severity, thresholds, and URLs must come from authoritative sources. Do not infer impact without evidence.

### Severity Convention

Define severity at the product or organization level rather than letting each service invent labels. Example:

| Level | Meaning | Expected content |
|---|---|---|
| `SEV-1` | Critical incident, major impact or outage of core services | Verified impact, accountable person/team, and urgent action |
| `SEV-2` | Significant incident needing prompt handling by owning team | Affected component, symptoms, and investigation link |
| `SEV-3` | Issue with limited scope or mitigation already in place | Summary and monitoring steps |
| `INFO` | Operational information, no urgent response required | Event and reference link |

This is only an example. If the organization already has a severity matrix, templates must follow that matrix. Do not rely solely on color or emoji to convey severity; include explicit text labels like `SEV-2` for readability and searchability.

## 5. Task Result Template

A task result notifies that a job, batch, pipeline, or automated operation has finished. Recipients need to know whether the task completed, the counts, whether anything failed, and whether intervention is required.

Commonly needed fields:

- Task name and run identifier (`run_id`).
- Final status: `SUCCEEDED`, `PARTIAL`, `FAILED`, or normalized status.
- Start time, end time, and duration.
- Counts of processed, succeeded, skipped, and failed items.
- Representative sanitized error; do not post long stack traces to channels.
- Link to logs, artifacts, or run details page.

Successful task example:

```json
{
  "channel": "C012ABCDEF",
  "text": "Customer sync task completed: 12,480 records succeeded, 0 errors.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Customer sync completed"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Task finished with status *SUCCEEDED*."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Run ID: run-20261213-014"
        },
        {
          "type": "plain_text",
          "text": "Duration: 4m 32s"
        },
        {
          "type": "mrkdwn",
          "text": "*Succeeded*\n12,480"
        },
        {
          "type": "mrkdwn",
          "text": "*Failed*\n0"
        }
      ]
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "View run details"
          },
          "url": "https://jobs.example.com/runs/run-20261213-014",
          "action_id": "open_customer_sync_run"
        }
      ]
    }
  ]
}
```

For `PARTIAL` status, state clearly which portion succeeded and which needs handling. Do not label a run `SUCCEEDED` just because the process exited with code 0 if records were skipped or business steps remained incomplete.

## 6. Failure Result Template

Failure notifications should provide enough information to begin investigation without leaking internal data. A useful structure:

- Task name and run ID.
- Status `FAILED`.
- Failed step or error category.
- Timestamp and duration before failure.
- One-line sanitized description.
- Link to access-controlled logs.
- Next action such as checking credentials, manual retry, or contacting the owner.

Example content:

```text
Customer sync failed at step fetch-source.
Run ID: run-20261213-015
Processed: 4,200 / 12,480 records
Cause: upstream_timeout
Action: check upstream status before rerunning.
```

Do not include raw exceptions that may contain queries, emails, access tokens, internal URLs, or customer data in the message. Use stable error codes and link to permissioned detailed logs.

If the job can be rerun, state clearly whether retrying is safe. For example, an idempotent job can be rerun after upstream recovery; a non-idempotent write job requires reconciliation before rerunning.

## 7. Report Template

Reports typically aggregate events or metrics over a time window. Readers need to know the reporting period, scope, key metrics, and what changed compared to the previous period.

A Slack report should be a summary, not a copy of the full analytical report. It should include:

- Report name and reporting period, including timezone.
- Scope: services, workspaces, regions, tenants, or datasets.
- Two to five most important metrics for decision-making.
- Comparison against baseline or previous period when comparable data exists.
- Anomalies or notable trends.
- Link to full dashboard or document.

Example payload:

```json
{
  "channel": "C012ABCDEF",
  "text": "Week 50 operations report: 99.95% availability, 3 incidents, and 182 ms median latency. View dashboard for details.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Operations report — Week 50"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Scope: production · Dec 07–13, 2026 · UTC"
        }
      ]
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Availability*\n99.95%"
        },
        {
          "type": "mrkdwn",
          "text": "*Incidents*\n3"
        },
        {
          "type": "mrkdwn",
          "text": "*Median latency*\n182 ms"
        },
        {
          "type": "mrkdwn",
          "text": "*Error rate*\n0.08%"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Highlights:* availability dipped slightly vs. last week; all three incidents are closed. Monitor payment gateway latency next week."
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Open full report"
          },
          "url": "https://reports.example.com/operations/week-50",
          "action_id": "open_weekly_operations_report"
        }
      ]
    }
  ]
}
```

Metrics in the example are hypothetical data. When generating reports, specify timezone and whether interval boundaries are inclusive or exclusive. Do not compare two periods of different lengths or scopes without explanation.

## 8. State Change Template

A state change announces that an object transitioned from an old state to a new state. Objects may be incidents, deployments, tickets, payments, jobs, or subscriptions.

A state change message needs:

- Object name and reference ID.
- Previous state and new state.
- Transition timestamp, with timezone.
- Actor or system that caused the change if known.
- Reason or condition triggering the transition.
- Next step or owner if the new state requires action.

Example:

```json
{
  "channel": "C012ABCDEF",
  "text": "Incident inc-7f21 transitioned from INVESTIGATING to RESOLVED at 10:42 UTC. Service recovered; continue post-recovery monitoring.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Incident recovered"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*inc-7f21* — status changed."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Before*\nINVESTIGATING"
        },
        {
          "type": "mrkdwn",
          "text": "*After*\nRESOLVED"
        },
        {
          "type": "plain_text",
          "text": "Timestamp: 10:42 UTC"
        },
        {
          "type": "plain_text",
          "text": "Actor: incident automation"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Reason:* error rate returned below threshold during confirmation window. *Next:* continue monitoring and complete post-incident review."
      }
    }
  ]
}
```

Before/after states should come from recorded state transitions in the business system, not reconstructed from message text. If the actor is unknown, write `Automated system` or omit that field; never fabricate an actor name.

## 9. Choosing Message Update vs. Thread Reply on State Changes

A state change can be represented by updating the original message or posting a reply in its thread. Choose the approach matching the information goal:

| Representation | When appropriate | Typical API |
|---|---|---|
| Update existing message | Message represents latest state and readers only need current status | `chat.update` with stored `channel` and `ts` |
| Reply in thread | Need to keep history of each transition or investigation progression | `chat.postMessage` with root message's `thread_ts` |
| Reply and broadcast | A milestone in the thread needs visibility in the main channel stream | `chat.postMessage` with `thread_ts` and `reply_broadcast: true` |
| New message | An independent event or new incident needs its own root message | `chat.postMessage` without `thread_ts` |

`chat.update` requires an existing message reference and a token with appropriate permissions. Do not use Incoming Webhooks to update a previously sent message; webhooks are meant for posting content to a configured destination. If updates, replies, or storing `ts` are required, the Slack Web API is usually more appropriate.

Do not create a new message on every status poll if the goal is simply updating a status card. Conversely, if a full audit of each transition is needed, do not overwrite old messages in a way that erases history. Keep this decision consistent per object type.

## 10. Separating Data Contracts from Presentation

Do not let templates read large database entities directly or accept an arbitrary `Map` containing every field. Create a model containing only data permitted to appear in Slack.

Java record examples:

```java
import java.time.Instant;
import java.util.List;

public record AlertTemplateData(
    String serviceName,
    String severity,
    String environment,
    String summary,
    String impact,
    String metricLabel,
    String metricValue,
    String threshold,
    Instant detectedAt,
    String dashboardUrl,
    String runbookUrl,
    String incidentId
) {}

public record TaskResultTemplateData(
    String taskName,
    String runId,
    String status,
    Instant startedAt,
    Instant finishedAt,
    long processedCount,
    long successCount,
    long failureCount,
    String safeErrorCode,
    String detailsUrl
) {}

public record StateChangeTemplateData(
    String entityType,
    String entityId,
    String previousState,
    String currentState,
    Instant changedAt,
    String actorLabel,
    String reason,
    String nextActionUrl
) {}
```

The records above are simplified examples. Reports can have their own model with `periodStart`, `periodEnd`, `timezone`, selected metrics, and verified insights. Using typed data helps validate required fields, time formatting, and sharing permissions before rendering.

Do not pass tokens, webhook URLs, raw exceptions, stack traces, or entities with sensitive fields into template data. The template model is the data-control boundary before content leaves the application.

## 11. Separating Template Renderers from Slack Senders

Split the flow into clear steps:

1. **Event handler:** receives event and determines notification type.
2. **Data assembler:** retrieves business data, verifies it, and builds typed template data.
3. **Policy check:** verifies severity, audience, sharing rights, and allowed content.
4. **Template renderer:** produces fallback `text` and Block Kit block list.
5. **Slack sender:** selects Web API or Incoming Webhooks and sends the payload.
6. **Delivery recorder:** stores delivery outcome and message reference if Slack returns one.

```mermaid
flowchart TD
    A[Business event] --> B[Event handler]
    B --> C[Data assembler]
    C --> D[Audience and content policy]
    D --> E[Template renderer]
    E --> F[Fallback text + Block Kit]
    F --> G[Slack sender]
    G --> H[Web API / Incoming Webhook]
    H --> I[Delivery history]
```

Renderers should not call the Slack API directly. Senders should not decide business content. Separating them allows unit testing templates without network calls and changing delivery mechanisms without rewriting presentation rules.

## 12. Managing Template IDs and Versions

Every template should have a stable ID, version, and notification type. Example:

| Template ID | Version | Type |
|---|---:|---|
| `slack.alert.default` | 1 | Alert |
| `slack.task-result.success` | 1 | Task success |
| `slack.task-result.failure` | 1 | Task failure |
| `slack.report.weekly-operations` | 2 | Weekly report |
| `slack.state-change.incident` | 1 | Incident state change |

Versions help explain why two messages created at different times have different layouts. If a template changes incompatibly, increment the version and keep old metadata readable for the required audit period.

You do not need to store the full rendered JSON for every message. You can store `template_id`, `template_version`, event ID, and payload reference per retention policy. For critical notifications requiring exact reconstruction, store a sanitized payload copy or hash alongside version metadata.

Do not edit a template to silently change the meaning of a field. For example, if `duration` previously used seconds and changes to milliseconds, rename the field or bump the version so readers are not misled.

## 13. Formatting Timestamps, Numbers, and Units

Operational notifications often include timestamps and metrics. Inconsistent formatting causes recipients to miscompare values or lose track of time windows.

Rules to apply:

- Display timezone, such as `UTC` or `Asia/Ho_Chi_Minh`, especially for reports and state changes.
- Use one consistent date-time format across the system.
- Keep units adjacent to values: `182 ms`, `4.2 GB`, `8.4%`.
- Distinguish absolute counts from percentages.
- For reports, state period start/end and data scope clearly.
- If a metric has no data yet, write `No data` rather than displaying `0`.
- If impact is unverified, write `Assessing` rather than guessing.

Avoid displaying excessive decimal places unless they help decision-making. Round for quick reading without distorting thresholds or hiding an important alert.

## 14. Controlling Dynamic Content and Escaping

Dynamic content can come from service names, tenants, tickets, error codes, or comments. When inserting data into `mrkdwn`, handle special characters `&`, `<`, and `>` per Slack syntax. When building JSON, still serialize via Jackson or the Slack SDK; mrkdwn escaping and JSON serialization are separate steps.

Example helper to escape text inserted into mrkdwn:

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

Replace `&` first so newly created `&` characters are not escaped again. Apply it only to dynamic text inserted into mrkdwn; do not arbitrarily escape URLs before placing them in URL fields. Build URLs via a URI builder, validate scheme/host, and check audience permissions.

For fields needing no formatting, prefer `plain_text` positions supported by the schema. Never allow untrusted data to inject mention syntax like `<!channel>` or `<@U...>`.

## 15. Protecting Data by Audience

An event may be sent to both internal channels and Slack Connect channels. The two recipient groups are not necessarily authorized to see the same content.

Classify data before rendering:

| Data group | Internal channel | Partner-facing channel |
|---|---|---|
| Service name and public service status | Per policy | Per sharing policy |
| Internal incident ID | May be allowed | Share only if approved |
| Stack traces, hostnames, or internal URLs | Only teams needing access | Do not share by default |
| Emails, customer details, or payment data | Only when strictly needed and permitted | Mask or omit unless explicitly approved |
| Internal runbooks | Per access rights | Exclude from partner messages if inaccessible |
| Customer-facing impact summary | Usable | Use approved version |

Do not render an internal message and forward it verbatim to a partner channel. Create separate models or templates per audience using field allowlists and appropriate URLs. Slack channel membership does not replace pre-send data checks.

## 16. Controlling Length and Information Density

Overly long messages make scanning hard and can exceed Slack limits. Prioritize:

- Short summary at the top.
- Only the most critical metrics in fields.
- Detailed logs, record lists, and large reports in access-controlled storage.
- One labeled link to open full content.
- Limiting buttons to primary actions.
- Truncating long text at meaningful boundaries and indicating where full details live.

Slack enforces limits on block counts, element counts inside certain blocks, and text lengths. Limits vary by element and may change per platform documentation. Check current Block Kit limits during implementation, validate payloads before sending, and never rely on Slack truncating content the way you expect.

## 17. Reusing Messages and Grouping Updates

Not every event needs a new message. To reduce channel noise:

- New alerts or new incidents usually create a root message.
- Detailed updates for the same incident can be posted as thread replies.
- If only the latest state needs display, `chat.update` can update the existing message.
- Important milestones can broadcast replies using `reply_broadcast: true` per policy.
- Periodic reports should produce one message per period or defined scope, avoiding duplicates from job retries.

If using `chat.update`, store `channel_id` and `ts` of the root message. Incoming Webhooks do not provide an equivalent way to update messages; scenarios requiring updates or thread lifecycles should use the Web API.

Multiple small changes within a window can be coalesced into one update if business rules allow. Do not merge independent alerts of different urgencies to the point where recipients cannot tell them apart.

## 18. Testing Templates

Templates should be tested independently of transport. A test suite can cover:

1. Every template has the right `template_id` and version.
2. Alerts always have service, severity, environment, and timestamp; impact is not fabricated when missing.
3. Task results accurately show `SUCCEEDED`, `PARTIAL`, or `FAILED` and counts match source data.
4. Reports contain reporting period, timezone, scope, and metric units.
5. State changes accurately show before/after states and actor when known.
6. Fallback `text` conveys the main point even without blocks.
7. Button labels are `plain_text`; URLs are validated and audience-appropriate.
8. Dynamic data containing `&`, `<`, `>` does not break mrkdwn syntax.
9. Content contains no tokens, webhook URLs, raw stack traces, or non-allowlisted fields.
10. Payloads comply with current Block Kit schema and limits.
11. Messages remain readable on desktop and mobile.
12. Template changes carry clear versions and do not distort historical data semantics.

Rendered JSON can be snapshotted to compare template changes in pull requests. Snapshots do not replace schema testing; validate payloads with Block Kit Builder or appropriate validators and send test messages to a development channel.

## 19. Java Example: Selecting Renderers by Notification Type

A common renderer interface with separate implementations per message type can be used:

```java
public interface SlackTemplateRenderer<T> {
    RenderedSlackMessage render(T data);
}

public record RenderedSlackMessage(
    String templateId,
    int templateVersion,
    String fallbackText,
    java.util.List<java.util.Map<String, Object>> blocks
) {}
```

Concrete renderers:

```java
public final class AlertTemplateRenderer
        implements SlackTemplateRenderer<AlertTemplateData> {
    @Override
    public RenderedSlackMessage render(AlertTemplateData data) {
        // Validate required alert fields, escape dynamic mrkdwn,
        // build header/section/fields/actions and fallback text.
        throw new UnsupportedOperationException("Illustrative template");
    }
}

public final class TaskResultTemplateRenderer
        implements SlackTemplateRenderer<TaskResultTemplateData> {
    @Override
    public RenderedSlackMessage render(TaskResultTemplateData data) {
        // Render status, duration, counts and a safe details link.
        throw new UnsupportedOperationException("Illustrative template");
    }
}
```

The method bodies above are illustrative placeholders because blocks can be constructed using Slack Java SDK model builders or application JSON DTOs. In real code, replace the placeholders with corresponding builders and test the JSON output. Never ship `UnsupportedOperationException` in production implementations.

Once the renderer returns `RenderedSlackMessage`, the sender maps `fallbackText` and `blocks` into the Web API request or webhook payload. Delivery history records template ID/version alongside the event and send outcome for traceability.

## 20. Example Template Selection Workflow

Suppose the notification service receives these events:

| Event | Renderer | Suggested delivery |
|---|---|---|
| `PAYMENT_ERROR_THRESHOLD_EXCEEDED` | Alert renderer | Root message, subsequent updates in thread |
| `CUSTOMER_SYNC_COMPLETED` | Task result success renderer | Single result message with run link |
| `CUSTOMER_SYNC_FAILED` | Task result failure renderer | Single sanitized error message with log link |
| `WEEKLY_OPERATIONS_SUMMARY` | Report renderer | Single periodic summary message |
| `INCIDENT_STATE_CHANGED` | State change renderer | Thread reply or message update per incident policy |

```mermaid
flowchart TD
    A[Notification event] --> B{Event type}
    B -->|Alert| C[Alert renderer]
    B -->|Task result| D[Task result renderer]
    B -->|Report| E[Report renderer]
    B -->|State change| F[State change renderer]
    C --> G[Rendered message]
    D --> G
    E --> G
    F --> G
    G --> H[Audience policy + validation]
    H --> I[Slack sender]
    I --> J[Delivery history]
```

Renderer selection is based on normalized event types, not free-form message strings. If an event type is unrecognized, route it to a dead-letter queue or configuration error state; do not guess a similar template.

## 21. Common Design Mistakes

- **Using the same template for alerts, reports, and task results:** recipients cannot immediately see what matters for each type.
- **Contextless titles:** `Failed` or `Update` does not tell which service or job has an issue.
- **Missing fallback text:** block-only messages are hard to use in notifications or partial-render clients.
- **Relying on emojis or colors for severity:** text labels must state severity clearly.
- **Posting full stack traces in channels:** creates noise and risks leaking secrets; use error codes and protected log links.
- **Omitting timezone or units:** recipients can misread timestamps and metrics.
- **Showing `0` when data is unavailable:** distinguish zero values from missing data.
- **Sending internal messages to partners:** must check audience and use separate templates/field allowlists.
- **Inserting dynamic data into mrkdwn without escaping:** can break formatting or inject unintended mentions/links.
- **Putting arbitrary URLs into buttons:** verify scheme, host, and access permissions before rendering.
- **Creating a new message on every poll:** floods channels; consider threads or `chat.update`.
- **Not versioning templates:** makes historical message differences hard to explain.
- **Not validating Block Kit limits:** payloads may be rejected by Slack.

## 22. Implementation Principles

Design templates around the recipient's purpose: alerts highlight severity and action; task results present outcomes and counts; reports summarize periods and trends; state changes show before/after states and next steps. Keep data contracts separate from renderers and senders, produce helpful fallback text, use schema-appropriate text objects, and validate dynamic data and audience before sending.

Standardize template IDs/versions, format timestamps and units consistently, constrain Slack message length, and keep detailed data behind access-controlled links. Use threads or message updates when preserving context, and test both payloads and readability in Slack clients before release.
