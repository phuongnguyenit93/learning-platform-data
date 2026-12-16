# Distinguishing Slack Message Acceptance from Recipient Read or Action

In the `SUPPORT_NOTIFICATION_SLACK` system, a Java/Spring application can send alerts via Incoming Webhooks, the Slack Web API, or the Slack SDK, while using Block Kit to present content and create interactive buttons. When Slack returns a successful delivery result, that only confirms a technical step in the notification flow. It does not prove that a specific person saw, read, understood, or acted on the alert.

Clearly distinguishing these outcomes helps the application report truthful status, avoid prematurely closing incidents, and know when to remind recipients.

## 1. Three Outcome Levels to Distinguish

A notification can pass through three independent levels:

| Level | Meaning | Appropriate Evidence | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| Slack accepted | Slack received and accepted the request to post the message to the target conversation | Success response from Incoming Webhook or Web API | Recipients saw the notification or their devices displayed a push notification |
| Recipient acknowledged | A person performed an acknowledgment action defined by the application | Block Kit button, reply in thread, or user-identified acknowledgment workflow | The work has been resolved |
| Work completed | The owner completed the business action | Completion status from the processing system or controlled completion confirmation | Everyone involved has read the notification |

For example, a service detects a payment error and posts an alert to `#payment-alerts`. Slack returning success means Slack accepted the message to post into the channel. An engineer might not have Slack open, might have notifications muted, or might not be in that channel. Only when an engineer clicks **Acknowledge** does the application have evidence of acknowledgment. Only when the incident is fixed and the owner marks **Resolved** does the application have evidence of the resolution outcome.

## 2. What Does a Successful Send Response Prove?

### Incoming Webhooks

The application sends an HTTP POST to the configured webhook URL. When Slack returns HTTP `200 OK` with body `ok`, the webhook request has been accepted. This response contains no per-member read receipts, nor does it confirm their devices received a push notification.

Incoming Webhooks are typically bound to a configured channel. Therefore, verify the webhook configuration and target channel when setting up the integration; do not interpret an `ok` response as "everyone on the team received the alert".

### Slack Web API

With `chat.postMessage`, a successful response typically includes `ok: true` along with fields like `channel` and `ts` (the timestamp identifying the message). This is useful evidence to record which conversation the message was posted to and to use `ts` when linking replies in a thread.

`ok: true` is not a read status. `channel` identifies where it was posted and `ts` identifies the message; neither field indicates which members opened or acted on the content.

### Slack SDK and Block Kit

The Slack SDK provides Java classes for calling the Web API or sending webhooks. The SDK makes working with requests and responses more convenient for the application, but the meaning of responses still follows the underlying API: transport-level success is not human confirmation.

Block Kit does not automatically produce read receipts either. A message with an **Acknowledge** button is simply a message capable of interaction. Only when Slack sends an interaction event after a user action and the backend verifies and records that action does the application gain evidence of acknowledgment.

## 3. Designing Separate Notification States

Do not use a single `sent = true` flag to represent sending, reading, and handling. Name states according to the exact evidence the system holds. For example:

| State | Transition Timing | Meaning |
| --- | --- | --- |
| `PENDING` | Business event recorded | Waiting to be sent |
| `SENDING` | Worker starts sending | Request in progress |
| `SLACK_ACCEPTED` | Authoritative success response received from Slack | Slack accepted posting the message |
| `ACKNOWLEDGED` | Backend receives and verifies an acknowledgment action | A user actively acknowledged |
| `RESOLVED` | Business workflow confirms completion | Work has been completed |
| `RETRY_WAIT` | Slack returns rate limit or retryable transient error | Waiting for retry time |
| `FAILED` | Explicit rejection error or non-recoverable configuration error | Delivery failed |
| `UNKNOWN` | Connection dropped or timed out so application does not know whether Slack processed the request | Delivery outcome undetermined |

`SLACK_ACCEPTED`, `ACKNOWLEDGED`, and `RESOLVED` are three distinct states. Never automatically transition `SLACK_ACCEPTED` to `ACKNOWLEDGED` just because the API returned success. Likewise, never transition `ACKNOWLEDGED` to `RESOLVED` if the workflow has not confirmed the work is complete.

The application can persist fields such as `eventId`, `channelId`, `messageTs`, `status`, `acceptedAt`, `acknowledgedBy`, `acknowledgedAt`, and `resolvedAt`. With Incoming Webhooks, the response does not provide `messageTs` like the Web API does; when traceability is needed, store the internal event ID and include an appropriate reference ID in the notification body.

## 4. Collecting Acknowledgments with Block Kit

If the business flow needs to know who picked up an alert, create an explicit acknowledgment action. For example, Block Kit can display two buttons:

- **Acknowledge**: the user confirms they have taken ownership of the alert.
- **Resolve**: the owner confirms the work has been completed.

Each button should have a distinct `action_id` and a value linked to the internal event ID. When a user clicks a button, Slack sends an interaction payload to the application's endpoint. The backend must:

1. Verify the request signature using the Slack signing secret and check the timestamp to reject forged or replayed requests.
2. Read `action_id`, user, channel, and message details from the payload; match the event ID against the notification record.
3. Record the acknowledging user and timestamp in the database. Enforce duplicate-prevention constraints so repeated clicks do not create multiple acknowledgment records.
4. Return an ACK to Slack within the interaction timeout (typically 3 seconds), then run longer business processing in the background.

Clicking an **Acknowledge** button proves the user actively clicked it; it does not prove they read carefully or understood every detail. If handling progress confirmation is needed, define separate business steps—such as **In Progress**, **Needs Help**, and **Resolved**—with corresponding permissions and state transition rules.

Another approach is requiring the owner to reply in the alert's thread. When posting via the Web API, persist `channel` and `ts`; when handling replies, use `thread_ts` to link to the right conversation. The backend must define clearly which reply types count as acknowledgment. An arbitrary reaction or reply should not automatically mark an incident as resolved.

## 5. Handling Timeouts, Errors, and Retries

An explicit success response permits updating to `SLACK_ACCEPTED`. Cases without a clear response must be handled carefully:

- **HTTP 429**: Slack is rate-limiting. Read `Retry-After`, transition the notification to `RETRY_WAIT`, and retry after the requested interval. Do not send repeatedly in a loop.
- **Authentication, missing permission, or invalid channel error**: record the specific error in `FAILED`, fix the token, scope, or destination configuration, and only then resend.
- **Timeout or connection loss after the request may have been sent**: the result may be `UNKNOWN`. Slack might have posted the message while the response did not reach the application. Retrying immediately risks creating duplicate notifications.
- **Transient service error**: apply bounded retries with backoff and jitter. For uncertain outcomes, have a dedicated policy to verify or accept duplicate risk before resending.

A handling pattern in the Java service layer can be expressed as follows (method names illustrate an application repository layer):

```java
try {
    var response = slackClient.postMessage(request);

    if (response.isOk()) {
        notificationRepository.markSlackAccepted(
            eventId,
            response.getChannel(),
            response.getTs()
        );
    } else {
        notificationRepository.markRejected(eventId, response.getError());
    }
} catch (SocketTimeoutException ex) {
    // Insufficient evidence to confirm whether Slack posted or not.
    notificationRepository.markUnknown(eventId, ex.getMessage());
}
```

This is a Web API example; actual response types depend on the Slack SDK version in use. With Incoming Webhooks, verify the HTTP status code and response body per the webhook contract. Never mark `SLACK_ACCEPTED` merely when the application enqueues an event or begins making the HTTP call.

To reduce duplicate notifications, use a transactional outbox or durable event persistence, assign a stable `eventId` to each business event, and record each send attempt's history. Use this ID to correlate logs, alert content, and acknowledgment actions. Resending after `UNKNOWN` should follow business policy: either tolerate a duplicate alert bearing a clear reference ID, or route to a manual check step. Do not assume Incoming Webhooks automatically provide application-level idempotency keys.

## 6. Testing by Evidence Type

Tests must confirm the application transitions states based on the exact right signals:

| Scenario | Expected Outcome |
| --- | --- |
| Incoming Webhook returns `200 OK` and `ok` | Record Slack acceptance; no user acknowledgment yet |
| `chat.postMessage` returns `ok: true` | Persist channel and `ts`; status is `SLACK_ACCEPTED` |
| Nobody clicked a button or replied in thread | Do not transition to `ACKNOWLEDGED` |
| Authorized user clicks **Acknowledge** | Record user and timestamp; transition to `ACKNOWLEDGED` |
| User clicks **Resolve** with proper permissions and preconditions | Transition to `RESOLVED` |
| Slack returns HTTP 429 | Honor `Retry-After`; transition to `RETRY_WAIT` |
| Request times out after possibly reaching Slack | Transition to `UNKNOWN`; do not claim definitively sent or failed |
| Same interaction payload redelivered | Do not create duplicate acknowledgment records |

In operations, track separately the count of Slack acceptances, `UNKNOWN` notifications, active user acknowledgment rate, and time from acknowledgment to resolution. These metrics answer different questions. Do not call the Slack acceptance rate the read rate; without an explicit acknowledgment signal, read status remains unknown.

## 7. Application Principles

- Use `SLACK_ACCEPTED` for successful Slack responses and persist evidence such as channel, timestamp, or reference ID.
- Use `ACKNOWLEDGED` when the backend receives a valid acknowledgment action from a user.
- Use `RESOLVED` when the business system confirms the work is finished.
- Keep `UNKNOWN` when the send outcome cannot be determined; handle retries under a policy that accounts for duplicate potential.
- Design critical alerts with clear owners, acknowledgment deadlines, and reminder/escalation rules. Successful delivery to Slack does not replace incident intake and resolution workflows.

When Slack responses, human acknowledgments, and business outcomes are separated, a Java/Spring application can report accurately what happened, route alerts to the right channel or thread, and remind the right people when required acknowledgments are missing.
