# Distinguishing Application Schedulers from `chat.scheduleMessage`

## 1. Two Places That Can Own the Send Time

A notification system may need to send a message immediately, send at a specific time, or repeat on a schedule. For example: reminding the operations team before a maintenance window, sending a morning report, notifying when a request is about to expire, or sending task results after completion. There are two common ways to defer delivery to Slack:

- **Application scheduler:** the Java/Spring application stores the schedule and decides on its own when to run the job. When due, a worker calls the Slack Web API or an Incoming Webhook to send the message.
- **Slack `chat.scheduleMessage`:** the application submits a scheduling request ahead of time via the Slack Web API. Slack stores the schedule and is responsible for posting the message at the specified time.

These two approaches do not differ only in where the timer runs. They differ in data control, business conditions, durability, retry capability, cancellation capability, and how results are tracked. Choosing the right owner for the schedule helps avoid sending stale notifications, losing schedules when the application restarts, or creating duplicate schedules.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit to deliver notifications to the right channel or recipient. The scheduler is the part that decides the timing; the sender/adapter remains responsible for routing, protecting credentials, handling rate limits, and recording delivery results.

## 2. How Does an Application Scheduler Work?

An application scheduler keeps schedules on the enterprise system side. When a schedule becomes due, the scheduler wakes a worker or enqueues a job. The worker loads the latest business data, checks sending conditions, and calls the appropriate transport.

Example of a report sent every morning:

1. An administrator creates a `DAILY_REPORT` schedule with a time zone and send time.
2. The application stores the schedule in the database.
3. The scheduler finds due runs and creates a notification job.
4. The worker verifies the tenant, recipient, and report state.
5. The renderer builds the content from current data.
6. The Slack adapter sends via `chat.postMessage` or an Incoming Webhook.
7. The delivery tracker records the result, retry, or error.

With Spring, `@Scheduled` can be used to trigger a poller or periodic task:

```java
@Component
public class NotificationSchedulePoller {
    private final DueNotificationService dueNotifications;

    public NotificationSchedulePoller(DueNotificationService dueNotifications) {
        this.dueNotifications = dueNotifications;
    }

    @Scheduled(fixedDelayString = "PT10S")
    public void dispatchDueSchedules() {
        dueNotifications.claimAndDispatchDue();
    }
}
```

This is a poller example, not a complete schedule storage system. `@Scheduled` only triggers the method within the running process; it does not persist missed runs on its own, does not provide distributed locking, and does not guarantee jobs survive after the process stops. Production applications need durable schedule storage, atomic job claiming, and post-restart recovery rules.

## 3. How Does `chat.scheduleMessage` Work?

`chat.scheduleMessage` is a Slack Web API method used to ask Slack to post a message at a future time. The application provides the target channel, the `post_at` timestamp, and the message content. When Slack accepts the request, Slack returns schedule details including `scheduled_message_id`.

Example request JSON:

```json
{
  "channel": "C012ABCDEF",
  "post_at": 1797152400,
  "text": "Schedule reminder: maintenance window starts in 15 minutes.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Maintenance Reminder*\nThe maintenance window is scheduled to start in 15 minutes."
      }
    }
  ]
}
```

The channel ID and timestamp in the example are illustrative data. `post_at` is a Unix timestamp in seconds, not milliseconds. The application must convert the chosen time to an `Instant` and use `toEpochMilli() / 1000` or `getEpochSecond()` to produce the proper value.

Once Slack confirms scheduling, the application does not need to keep a worker running continuously until the send time. Slack owns the waiting and posting of the message. However, the application should still store the schedule internally with `scheduled_message_id`, notification ID, tenant, workspace, channel, expected time, and status so it can manage, cancel, and reconcile it.

`chat.scheduleMessage` is a Web API method; Incoming Webhooks have no equivalent scheduling field. If you want to use a webhook, the application must wait until the target send time and then POST the payload to the webhook URL.

## 4. Submitting a Schedule with the Slack SDK for Java

With the Slack Java SDK, you can call the method asynchronously or synchronously. Synchronous example:

```java
long postAt = scheduledAt.getEpochSecond();

ChatScheduleMessageResponse response = slack.methods(botToken)
    .chatScheduleMessage(request -> request
        .channel(channelId)
        .postAt(postAt)
        .text("Schedule reminder: maintenance window starts in 15 minutes.")
    );

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}

String scheduledMessageId = response.getScheduledMessageId();
```

Response and builder names must match the Slack SDK version in use. In real implementations, check `ok` and store `scheduled_message_id`, the channel, and the time accepted by Slack. Do not treat successful schedule creation as proof that the message has been posted; it is only confirmation that Slack accepted the scheduling request.

If using `AsyncMethodsClient`, handle the `CompletableFuture` and persist the result after the future completes. Rate limits still apply to the scheduling method. When receiving HTTP 429, respect `Retry-After`; do not create another schedule while it is undetermined whether the previous request was accepted by Slack.

## 5. Comparing Responsibilities Between the Two Approaches

| Criterion | Application Scheduler | Slack `chat.scheduleMessage` |
| --- | --- | --- |
| Who holds the timer? | The application, scheduler, or queue. | Slack. |
| Who decides to send when due? | The application worker checks conditions and sends. | Slack posts the previously accepted message. |
| When is content generated? | Can be pre-built or rendered at dispatch time. | Content is sent when creating the schedule; changes require updating/cancelling and recreating a schedule per API capabilities. |
| Dynamic business conditions | Easy to check right before sending. | Slack does not know conditions inside the application's database. |
| Recurring schedules | Can support cron, calendar, and recurrence. | The method schedules a single send; the application must create separate scheduled entries if recurrence is needed. |
| Changing recipient/channel | The application can reroute according to policy before dispatch. | A created schedule is bound to the chosen channel; must cancel and create a new schedule to change the destination. |
| Cancelling a schedule | Mark cancelled in the database/queue and prevent worker dispatch. | Use the Slack API to delete the scheduled message if the schedule can still be cancelled. |
| Behavior when the app is offline | Depends on the application's scheduler and queue infrastructure. | Slack still holds the accepted schedule. |
| Retry and audit | The application has full control per delivery state. | The application manages schedule creation/cancellation; Slack manages posting time. |
| Transport | Can use Web API or Incoming Webhook. | Slack Web API. |

Neither approach is better in every case. If content must reflect the latest data and conditions at send time, an application scheduler is usually a better fit. If the message is already finalized, only needs to be posted once at a fixed time, and you want Slack to hold the schedule itself, `chat.scheduleMessage` can be simpler.

## 6. Choosing an Application Scheduler When Schedules Are Coupled to Business Logic

An application scheduler fits when the send decision depends on data only your system knows:

- Sending a reminder if a ticket is still in `OPEN` state before its SLA deadline.
- Sending a report with metrics computed at send time.
- Sending only if the task has not been cancelled or completed.
- Selecting recipients based on the current on-call shift, tenant, or latest assignment.
- Repeating by working calendar, holidays, time zones, or internal calendar rules.
- Sending across multiple channels such as Slack, email, and partner webhooks.
- Needing per-run audit, custom retry policies, or handling of undetermined outcomes.

For example, a ticket is scheduled for a reminder after 30 minutes if no one has claimed it yet. When due, the worker must read the current ticket state. If the ticket has already been claimed, skip the notification. If it is still unassigned, the worker builds fresh content and sends it to the current owning team.

If you created `chat.scheduleMessage` as soon as the ticket opened, Slack would send the scheduled content even if the ticket were claimed afterward, unless the application cancelled the schedule in time. With such dynamic conditions, letting the application retain the decision at dispatch time is usually clearer.

## 7. Choosing `chat.scheduleMessage` When Content Is Already Fixed

Slack scheduling fits when:

- The message is a one-time notification with already finalized content.
- The target channel is known and does not depend on future business state.
- You want Slack to keep the schedule even if the application goes temporarily offline.
- There is no need to recompute content or choose recipients at send time.
- You want administrators to be able to manage scheduled messages in Slack according to workspace capabilities.

For example: the application has finalized the announcement “Training session starts at 14:00” and needs to post it to the `training-announcements` channel before start time. If the schedule and content do not change with dynamic data, a one-time scheduled message can be created.

Verify scheduling time limits, rate limits, and `chat.scheduleMessage` constraints in current Slack documentation. Do not assume the method allows scheduling indefinitely or accepts every message/block type. Also do not rely on bursts or quotas not guaranteed by Slack.

## 8. One-Time Schedules vs. Recurring Schedules

`chat.scheduleMessage` schedules one message for a specific point in time. It does not replace a general recurrence engine like cron. If you need to send daily, weekly, or on the last business day of the month, the application must create each send occurrence.

With an application scheduler, store the recurrence rule and compute the next run after each execution. For example:

```text
scheduleId: daily-ops-summary
timezone: Asia/Ho_Chi_Minh
rule: every day at 08:30
nextRunAt: 2026-12-14T01:30:00Z
```

If you want to combine with Slack scheduling, the application can maintain the recurrence and only create Slack schedules for each upcoming run within a short window. This approach still requires updating/cancelling previously created Slack schedules when the recurrence rule changes.

With time-zone-based recurrence, explicitly handle daylight saving time (DST) if the time zone observes it. A local wall-clock time may not exist or may occur twice when clocks shift. Store an IANA time zone such as `Asia/Ho_Chi_Minh` alongside the schedule rule; store each computed run as a UTC `Instant` so workers process it accurately.

## 9. Static Content vs. Dynamic Content

This is one of the most important criteria when choosing a scheduling approach.

**Static content:** fully known at schedule creation time, for example an approved maintenance announcement with fixed time, channel, and instructions. It can be scheduled directly with Slack.

**Dynamic content:** requires the latest data at send time, for example open ticket count, incident status, on-call roster, or report results. Let the application scheduler fire on time, load the data, and render the message right before sending.

If using Slack scheduling for dynamic content, the application must update or cancel the schedule whenever the underlying data changes. Without this synchronization flow, Slack may post an outdated snapshot.

Do not place long-lived sensitive data into a Slack schedule if recipients or channel permissions may change before send time. Re-checking tenant, workspace, destination, and data classification right before dispatch is an advantage of an application scheduler.

## 10. Cancelling and Modifying Schedules

### 10.1. Cancelling a Schedule on the Application Side

With an application scheduler, cancellation updates the schedule or job state in the database. Workers may only claim records that are still valid. Conditional updates are needed to prevent a worker that already claimed the job from sending the message while the user is cancelling.

Possible states to use:

```text
SCHEDULED -> CLAIMED -> DISPATCHED -> SENT
     |          |
     v          v
  CANCELLED   CANCEL_REQUESTED
```

If the job is already `CLAIMED`, cancellation must be re-checked right before calling Slack. Once the request has been sent, recalling the message cannot be guaranteed merely by changing job status.

### 10.2. Cancelling a Schedule Held by Slack

With `chat.scheduleMessage`, store the `scheduled_message_id` returned by Slack. You can use `chat.deleteScheduledMessage` to cancel an existing scheduled message. Parameters typically include the channel and scheduled message ID.

SDK example:

```java
ChatDeleteScheduledMessageResponse response = slack.methods(botToken)
    .chatDeleteScheduledMessage(request -> request
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId)
    );

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}
```

Response/builder names must match the SDK version. Cancellation must have its result checked; do not mark `CANCELLED` merely because the API was called. If the send time has already arrived and Slack has posted the message, deleting the scheduled message may no longer apply. In that case, handle the posted message through a separate workflow if business rules allow.

## 11. Tracking Scheduled Messages in Slack

Slack provides `chat.scheduledMessages.list` to list scheduled messages in a channel according to supported permissions and API scope. It can be used to reconcile the list of schedules created by the app or check state when the database and Slack are out of sync.

The application should store at minimum:

| Field | Meaning |
| --- | --- |
| `notificationId` | Stable notification ID in the application. |
| `tenantId` and `installationId` | Context owning the schedule. |
| `teamId` and `channelId` | Target workspace and channel. |
| `scheduledMessageId` | Schedule ID returned by Slack. |
| `postAt` | Scheduled posting time in Slack, Unix seconds or internal `Instant`. |
| `state` | `SCHEDULED`, `CANCELLED`, `POSTED`, `UNKNOWN`... |
| `payloadHash` | Fingerprint of the scheduled content, without storing secrets. |
| `createdAt`, `updatedAt` | Record creation and update timestamps. |

`scheduled_message_id` is not the `ts` timestamp of the posted message. When Slack actually posts the message, the message receives its own timestamp. If you need to update the message after posting, the application needs to obtain/store `ts` via the appropriate response/event/history; do not use `scheduled_message_id` as `ts` for `chat.update`.

## 12. Scheduling to Threads and Special Requirements

Do not assume every feature of `chat.postMessage` works identically with `chat.scheduleMessage`. If you want to post into a thread, check current method documentation and SDK version to confirm `thread_ts` support and related conditions.

If the current scheduling flow does not support the exact reply behavior needed, use an application scheduler: at send time, the worker calls `chat.postMessage` with the verified `channel` and `thread_ts`. This also fits when you need to verify the thread is still valid, the incident is still open, or the recipients are still right.

When scheduling for a thread, store the channel ID and parent timestamp separately. Do not confuse a reply's timestamp with the thread's parent timestamp. If the thread is deleted or the channel becomes inaccessible before send time, the worker must classify the error and must not reroute the message to another channel on its own.

## 13. Using Incoming Webhooks with an Application Scheduler

Incoming Webhooks do not provide an API to post a message at a future time. If the system uses webhooks, the application scheduler must hold the job and make an HTTP POST to the webhook URL when due.

Typical flow:

1. Store the schedule along with tenant, webhook destination reference, and UTC time.
2. When due, the worker claims the job and checks that the schedule has not been cancelled.
3. Read the latest business content if the message has dynamic data.
4. Retrieve the webhook URL from the secret manager.
5. POST the payload and inspect the HTTP status/response body per the Incoming Webhooks contract.
6. Persist the delivery result; classify 429, auth/configuration errors, and undetermined timeouts.

A webhook URL is a secret and is bound to a specific channel. Do not store the URL in plaintext in schedule records or logs; store only `credentialRef`. If multiple schedules target the same channel, they must still share channel pacing and the rate limit coordinator.

## 14. Handling Rate Limits, Retries, and Undetermined Outcomes

Creating a scheduled message is also a Web API call and is subject to the method's rate limits. When Slack returns HTTP 429, respect `Retry-After`. If the application coordinates retries itself, store `retryAt` and do not create a second schedule while it is undetermined whether the previous request was accepted by Slack.

There are two distinct failure phases:

- **Creating the schedule:** the application calls `chat.scheduleMessage`. If the response confirms success, store `scheduled_message_id`. If it times out after the request was dispatched, the schedule may have been created while the response was lost; the state must be `UNKNOWN` and reconciled before creating another schedule.
- **Posting the message at due time:** once Slack holds the schedule, Slack is responsible for posting. The application can track it via appropriate history/events, but should not assume it receives a direct callback just because the time has arrived.

With an application scheduler, a timeout after `chat.postMessage` can also have an undetermined outcome. Use a stable notification ID, a reconcilable marker, and the `UNKNOWN` delivery state just like normal message-sending flows. Do not retry blindly because doing so can create duplicates.

## 15. Avoiding Duplicate Schedules When Multiple Worker Instances Run

A scheduler running across multiple instances may read the same due schedule simultaneously. Without atomic claiming, both workers can call `chat.scheduleMessage` and create two Slack schedules.

Required safeguards:

- Use a unique key for each run, such as `scheduleId + occurrenceAt`.
- Claim jobs via a short transaction, optimistic locking, lease, or suitable atomic mechanism.
- Persist `CREATING_SLACK_SCHEDULE` state before calling the API.
- Store `scheduled_message_id` immediately upon receiving the response.
- If a timeout occurs during schedule creation, transition to `UNKNOWN` and reconcile before recreating.
- Use a lock/partition key per schedule so two workers never process the same occurrence concurrently.
- Keep separate state per destination if one schedule sends to multiple channels.

Do not use an in-memory JVM boolean variable as the sole lock. Such a variable cannot coordinate across multiple instances and is lost when the process restarts.

## 16. Data Model and State Machine for Schedules

An application schedule record may include:

| Field | Contents |
| --- | --- |
| `scheduleId` | Schedule identifier. |
| `notificationId` | Notification or template identifier. |
| `tenantId` | Tenant owning the schedule. |
| `recipientKey` | Logical recipient. |
| `scheduledAt` | Target time as an `Instant`. |
| `timezone` | IANA time zone used to compute local schedule time. |
| `recurrenceRule` | Recurrence rule, if any. |
| `transport` | `WEB_API`, `SLACK_SCHEDULE`, or `INCOMING_WEBHOOK`. |
| `installationId` | Slack installation used to send/schedule. |
| `destinationId` | Approved destination. |
| `scheduledMessageId` | Slack reference if scheduled in Slack. |
| `state` and `version` | State along with version for concurrency control. |

Simple state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: worker claims due occurrence
    CLAIMED --> DISPATCHING: validate and send/schedule
    DISPATCHING --> SENT: app dispatched and confirmed
    DISPATCHING --> SLACK_SCHEDULED: Slack accepted schedule
    DISPATCHING --> UNKNOWN: timeout after dispatch
    DISPATCHING --> RETRY_WAIT: known retryable error
    CLAIMED --> CANCELLED: cancelled before dispatch
    PENDING --> CANCELLED: cancelled before due
    SLACK_SCHEDULED --> CANCELLED: Slack schedule deleted
    SLACK_SCHEDULED --> POSTED: Slack posted at due time
    UNKNOWN --> RECONCILING: inspect app/Slack state
    RECONCILING --> SLACK_SCHEDULED: scheduled message found
    RECONCILING --> RETRY_WAIT: absence verified and retry allowed
```

States may be tailored to the system. What matters is distinguishing “application sent the schedule creation request”, “Slack accepted the schedule”, “Slack posted the message”, and “message delivery has been confirmed”. These are distinct milestones.

## 17. Example Spring Scheduler Checking Conditions Before Sending

For a reminder that depends on ticket state, the worker should check current data when due:

```java
@Service
public class TicketReminderDispatcher {
    private final TicketRepository tickets;
    private final NotificationSender sender;
    private final ScheduleRepository schedules;

    public void dispatch(TicketReminder reminder) {
        if (schedules.isCancelled(reminder.scheduleId())) {
            schedules.markCancelled(reminder.scheduleId());
            return;
        }

        Ticket ticket = tickets.findById(reminder.ticketId())
            .orElseThrow();

        if (ticket.isResolved() || ticket.isAssigned()) {
            schedules.markSkipped(reminder.scheduleId(), "NO_LONGER_APPLICABLE");
            return;
        }

        Notification notification = reminder.toNotification(ticket);
        sender.send(notification);
    }
}
```

This example illustrates checking business conditions at dispatch time. In production, `ScheduleRepository` must atomically claim jobs and protect against two workers sending concurrently. `sender.send` should return a structured delivery result or execute via an Outbox; do not hold the ticket transaction open while waiting for Slack.

## 18. Choosing an Approach by Scenario

| Scenario | Recommendation | Reason |
| --- | --- | --- |
| One-time maintenance announcement, fixed content | `chat.scheduleMessage` | Slack can hold the schedule without the app needing to stay running until that time. |
| Daily report requiring metrics computed at 08:00 | Application scheduler | Must query the latest data when due. |
| Ticket reminder if still unclaimed | Application scheduler | Must check current ticket state and owner before sending. |
| Weekly recurring notification | Application scheduler | Requires recurrence and time zone/holiday handling. |
| Send webhook at a scheduled time | Application scheduler | Incoming Webhooks have no scheduling API of their own. |
| Fixed message to a channel in the future, letting Slack hold the schedule | `chat.scheduleMessage` | Slack is responsible for posting the accepted message. |
| Reply to a thread after verifying the incident is still open | Application scheduler, then `chat.postMessage` when due | Must check conditions and thread at send time; verify thread scheduling support if planning to use Slack scheduling. |
| Schedule must be centrally managed, audited, and retried per enterprise policy | Application scheduler | The application owns the lifecycle and per-run history. |

Both approaches can be combined. For example, an application scheduler manages recurrence, checks conditions, and creates a scheduled message on Slack for the next run. When rules change, the application updates or deletes the corresponding Slack schedule.

## 19. Testing Schedules and Delivery Lifecycle

Unit tests for the application scheduler:

- Accurately compute `Instant` from time zone and recurrence rule.
- Do not dispatch cancelled or expired schedules.
- Check the latest business state before sending.
- Only one worker can claim a given occurrence.
- A worker recovering after a restart does not resend a confirmed occurrence.
- Retry according to `Retry-After` and do not blindly retry ambiguous timeouts.
- Content is rendered at the time appropriate to dynamic/static requirements.

Integration tests for `chat.scheduleMessage`:

- `post_at` is Unix seconds and falls within current Slack limits.
- Slack returns `scheduled_message_id` and the application stores the reference correctly.
- `ok: false` errors, missing scopes, wrong channels, and HTTP 429 are properly classified.
- Schedule cancellation uses the right channel and scheduled message ID.
- Timeout during schedule creation transitions to `UNKNOWN` and reconciliation does not create duplicate schedules.
- Schedules are created in the right tenant's workspace/channel.

With Incoming Webhooks, test that the worker POSTs at the right time and handles timeouts and 429s. Use a test workspace/channel; do not create many scheduled messages or intentionally exceed rate limits in production.

## 20. Pre-Deployment Checklist for Notification Scheduling

- [ ] Determine who owns the timer: the application or Slack.
- [ ] Distinguish one-time schedules from recurring schedules.
- [ ] Determine whether content is static or must be recomputed at send time.
- [ ] Application schedules are persisted durably; do not rely solely on in-memory `@Scheduled`.
- [ ] Job claiming is atomic and supports multiple instances.
- [ ] `chat.scheduleMessage` uses `post_at` Unix seconds and persists `scheduled_message_id`.
- [ ] Do not confuse `scheduled_message_id` with the `ts` timestamp of a posted message.
- [ ] Have a cancellation/rescheduling workflow and handle races with dispatching workers.
- [ ] Check Slack scopes, workspace, channel membership, and rate limits.
- [ ] Incoming Webhooks are sent by the application scheduler when due.
- [ ] Timeouts during schedule creation or message sending are handled as undetermined outcomes when appropriate.
- [ ] Recurring schedules have an IANA time zone, DST rules, and a useful expiration window.
- [ ] Have audits, metrics, delivery states, and post-restart recovery tests.

## 21. Key Principles to Remember

An application scheduler holds the schedule and makes decisions at dispatch time; it fits recurrence, dynamic content, business conditions, multiple transports, and custom audit/retry requirements. Slack `chat.scheduleMessage` hands off waiting and posting of a defined message to Slack; it fits one-time schedules, static content, and known channels. Incoming Webhooks do not schedule themselves, so they must be invoked by an application scheduler when due.

Choose based on where decision authority needs to reside. If ticket status, report data, recipients, or policies may change before send time, let the application re-check right before sending. If content is fixed and you want Slack to post even while the application is offline, `chat.scheduleMessage` can be used. In either case, persist schedules and state durably, control multi-worker execution, respect rate limits, handle undetermined timeouts, and manage cancellations cleanly.
