# Timeout After Slack Acceptance and Ambiguous Delivery Outcomes

## 1. Why does a timeout not mean a send failure?

When a Java/Spring application sends a notification to Slack, the client waits for a response to know whether the request was processed. However, requests and responses travel across the network independently in two directions. Slack may have already received and persisted the message, while the response is lost on the way back due to a dropped connection, proxy timeout, process restart, or client read timeout.

In this situation, the application only knows that it did not receive a result in time. It does not know for sure whether Slack posted the message. If it retries immediately, recipients may see two identical messages. If it marks the delivery as failed and gives up, the application may lose a notification that never actually reached Slack.

This is an **ambiguous delivery outcome** state. A reliable notification system must store this state separately, perform reconciliation when possible, and apply an appropriate retry policy.

In the `SUPPORT_NOTIFICATION_SLACK` module, the application uses Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit to send alerts to the right recipients. Timeouts can occur on any transport. Handling must clearly distinguish requests that were definitely not sent, responses confirming success, responses confirming errors, and cases where it cannot be known whether Slack accepted the request.

## 2. What happens during a timed-out send attempt?

A `chat.postMessage` call can proceed in the following sequence:

1. The worker reads the notification from the Outbox and builds the request.
2. The HTTP client opens a connection to Slack and sends the request body.
3. Slack receives the request, validates the token, checks the channel, and processes the message.
4. Slack persists the message and generates the timestamp `ts`.
5. Slack sends the success response back to the application.
6. The connection breaks before the application reads the response; the client reports a read timeout.

At the final step, the message may already appear in the channel even though the application records an exception. The application does not have `ts` because the response containing the timestamp never reached the client. The absence of a timestamp in the database does not prove the message does not exist.

```mermaid
sequenceDiagram
    participant W as Spring worker
    participant S as Slack Web API
    W->>S: chat.postMessage(channel, text)
    S->>S: Validate and persist message
    S-->>W: Success response with ts
    Note over W: Response lost before client receives it
    W--xS: Client reports read timeout
    Note over W: Delivery outcome = UNKNOWN
```

Timeouts can also occur before Slack receives the request, such as a connection error during TCP setup. However, many HTTP clients cannot prove exactly how far the request body was transmitted when an error occurs. Therefore, unless there is definite evidence that the request never left the client, treat it conservatively as an ambiguous outcome.

## 3. Distinguishing types of delivery outcomes

Do not lump every exception into `FAILED`. At a minimum, distinguish the following cases:

| Outcome | What the application knows | State to record |
| --- | --- | --- |
| Slack returns `ok: true` with `ts` | Slack confirmed the message was created. | `CONFIRMED_SENT` |
| Slack returns response `ok: false` | Slack returned a specific error result for the request. | `REJECTED` or corresponding configuration error |
| Slack returns HTTP 429 with `Retry-After` | Request was rate-limited; Slack indicated how long to wait. | `RETRY_WAIT` |
| Connection error definitely occurred before sending the request | Evidence exists that the request was not transmitted. | `NOT_SENT` or `RETRY_WAIT` |
| Read timeout after request dispatch | Unknown whether Slack persisted the message. | `UNKNOWN` |
| Process stopped after sending but before saving response | Slack may have processed it; local state was not updated. | `UNKNOWN` upon recovery |

A successful HTTP status is not enough to conclude the Slack API accepted the business operation. With the Web API, check the `ok` field in the JSON response. Conversely, if no response was received, you cannot infer `ok: false`.

For HTTP 429, read `Retry-After` and schedule a retry after that duration. For timeouts or connection drops after the request may have been sent, transition to `UNKNOWN` and reconcile before retrying.

## 4. Why cannot exactly-once be guaranteed by default?

The application and Slack are two independent systems. The application stores delivery state in its own database, while Slack stores messages in Slack's system. There is no shared distributed transaction spanning both operations.

Suppose Slack persisted the message, but the response was lost. The application cannot commit `SENT` because it has not received confirmation. If it retries, a second message may be created. If it does not retry, it may miss the case where Slack never received the request. This is the gap between the actual state in Slack and the state observed by the application.

Therefore, delivery semantics must be explicitly chosen and described:

- **At-most-once:** avoid duplicate sends by not retrying when the outcome is unknown. In exchange, some notifications may not appear if the request never actually reached Slack.
- **At-least-once:** retry to increase the likelihood that a message eventually appears. In exchange, duplicate messages may appear when the first attempt was already accepted by Slack.
- **Visually effectively-once:** cannot be achieved by default with just an HTTP call and an Outbox table. It requires reconciliation mechanisms, stable identifiers, and application-level duplicate mitigation; even then, API limits and failure windows must be understood.

For critical alerts, many systems prefer at-least-once accompanied by duplicate detection. For lower-priority informational notifications, at-most-once may be more appropriate. The policy must be based on the impact of missing a message versus recipients seeing duplicate messages.

## 5. Persisting delivery state before and after calling Slack

Outbox ensures the notification event is not lost between the business transaction and the sending worker. However, Outbox alone is not enough to handle timeouts after Slack acceptance. A delivery/attempt record is needed to track each outbound call.

A reference data model:

| Field | Purpose |
| --- | --- |
| `notificationId` | Stable ID of the notification within the application. |
| `tenantId` | Tenant that owns the notification. |
| `installationId` and `teamId` | Verified Slack installation/workspace. |
| `destinationId` and `channelId` | Target selected by the router. |
| `transport` | `WEB_API` or `INCOMING_WEBHOOK`. |
| `attemptId` and `attemptNumber` | Identifies a specific dispatch attempt. |
| `payloadHash` | Hash of canonicalized content for matching on retries. |
| `state` | Current state of the delivery. |
| `messageTs` | Timestamp returned by Slack if confirmed or found during reconciliation. |
| `dispatchedAt`, `lastCheckedAt` | Time of dispatch and most recent reconciliation check. |
| `lastErrorCode` | Normalized error code, containing no secrets. |

Before calling Slack, the worker records `attemptId`, `attemptNumber`, `payloadHash`, and transitions state to `IN_FLIGHT`. After receiving a success response, it saves `messageTs` and transitions to `CONFIRMED_SENT`. If it receives an explicit error response, it classifies the error. If a timeout occurs after dispatch or recovery finds an abandoned attempt, it transitions to `UNKNOWN`.

Do not store bot tokens, webhook URLs, or upload URLs in the delivery record. Only store references to a secret manager. A payload hash helps identify content, but does not replace `notificationId`: two different notifications can have identical content.

## 6. State machine for ambiguous outcomes

A clear state machine prevents workers from retrying arbitrarily:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: claim attempt
    IN_FLIGHT --> CONFIRMED_SENT: success response
    IN_FLIGHT --> REJECTED: definitive API error
    IN_FLIGHT --> RETRY_WAIT: known retryable response
    IN_FLIGHT --> UNKNOWN: timeout / lost response
    UNKNOWN --> RECONCILING: start lookup
    RECONCILING --> CONFIRMED_SENT: matching message found
    RECONCILING --> RETRY_WAIT: absence verified and policy allows retry
    RECONCILING --> MANUAL_REVIEW: cannot establish outcome
    RETRY_WAIT --> IN_FLIGHT: retry due
```

State meanings:

- `PENDING`: notification has been saved and is waiting for a worker.
- `IN_FLIGHT`: an attempt is currently executing.
- `CONFIRMED_SENT`: Slack confirmed success or reconciliation found a matching message.
- `REJECTED`: Slack returned a definitive error requiring fixes to data, permissions, or configuration.
- `RETRY_WAIT`: known to be retryable with a scheduled next retry time.
- `UNKNOWN`: request may have been accepted by Slack, but the application does not have the outcome.
- `RECONCILING`: searching for the corresponding message in Slack.
- `MANUAL_REVIEW`: insufficient evidence to safely decide whether to resend automatically.

State transitions should be updated conditionally in the database, such as compare-and-set on `attemptId` or version. This prevents a stale worker from overwriting a state already confirmed by another worker.

## 7. Embedding a stable identifier in notification content

To reconcile a message after a timeout, the application needs a unique identifying marker. You can place `notificationId` or a shortened reference code in a Block Kit context block or at the end of the fallback text.

Example:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] Task EXP-8241 failed. Notification reference: ntf-7f2a91.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Report export task failed*\nProcessed 8,200/10,000 records."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Notification ID: ntf-7f2a91"
        }
      ]
    }
  ]
}
```

The ID must remain stable across retries of the same notification and must not be reused for another event. Do not put personal information or secret data in the marker. If you prefer not to display a technical ID, you can use a short reference code that can be looked up internally; it still must be discoverable in message history.

The Slack Web API supports message metadata in certain flows, but use it only when the app, scopes, and API version fit. Do not assume metadata acts as an idempotency mechanism or can be queried without the corresponding permissions. A visible marker in the content is often easier to reconcile when metadata infrastructure is not in place.

## 8. Reconciling messages with the Slack Web API

With `chat.postMessage`, if a timeout prevents the application from receiving `ts`, one way to reconcile is to read channel history and look for the message containing the stable marker. You can use an appropriate conversation-reading method, such as `conversations.history`, and if the notification is in a thread, check `conversations.replies`.

Reconciliation workflow:

1. Identify the exact installation, workspace, and channel used in the attempt.
2. Take a time window around `dispatchedAt`, adding a safety margin for clock skew.
3. Read messages in the channel using pagination; do not check only the first page.
4. Match the `notificationId` marker, author bot/user ID, event type, and content/hash as appropriate.
5. If exactly one message is found, save `channel` and `ts`, and transition the delivery to `CONFIRMED_SENT`.
6. If multiple matching messages are found, record a duplicate and choose a canonical message per policy; stop retrying.
7. If not found, only conclude it was not sent when the query scope is complete, read permissions are valid, and the reconciliation policy allows it.

Reconciliation requires OAuth scopes for reading history appropriate to the channel type, along with conversation access permissions. The bot typically needs to be a member of the channel to read its history; private channels require corresponding access. Do not add broad read scopes unnecessarily if the product does not need them. If the app only has `chat:write`, it may lack permission to self-verify whether a message was created.

Not finding a message in a single response is not always definite proof that the message does not exist. The query may be incomplete, missing permissions, targeting the wrong channel/workspace, not paginated to the end, or the message may be inside a thread. When a complete search scope cannot be proven, keep `UNKNOWN` or transition to `MANUAL_REVIEW` rather than automatically resending.

## 9. Reconciling when using Incoming Webhooks

Incoming Webhooks behave differently from the Web API. When receiving a valid request, a webhook typically returns plain-text `ok`; the response does not provide a message timestamp `ts` like `chat.postMessage`. Therefore, if a client times out after the webhook may have received the request, the application likewise does not know for sure whether the message appeared and has no `ts` to save.

To support reconciliation, you can:

- Include a stable `notificationId` in the fallback text or a context block.
- Persist the workspace, the channel bound to the webhook, and the dispatch timestamp.
- If the app has a bot token with appropriate history-read scopes, use the Web API to search for the marker in the target channel.
- If read permissions are unavailable, apply at-most-once, at-least-once, or escalate to operator inspection depending on criticality.

Do not pass a webhook URL to `auth.test`; a webhook URL is not a Web API token. Likewise, a missing `ok` response alone cannot prove the message was definitely not created. If the system frequently needs to update messages, capture timestamps, or reconcile automatically, consider using the Web API from the start.

## 10. Retry decisions after reconciliation

After an attempt transitions to `UNKNOWN`, the worker should not call again immediately. First determine whether automatic reconciliation is possible and what the impact of duplicates is.

| Reconciliation outcome | Action |
| --- | --- |
| Found exactly one message with the matching marker and author | Save `ts`, mark `CONFIRMED_SENT`, do not retry. |
| Found multiple identical messages | Mark as sent and record duplicates; stop retrying, optionally alert operations. |
| Not found after reading the full scope, with permissions and past the reconciliation wait window | Schedule retry per policy, keeping the original `notificationId` and marker. |
| Missing read scope/permissions or incomplete query | Keep `UNKNOWN` or move to `MANUAL_REVIEW`; do not treat an empty result as unsent. |
| Destination or credentials changed since the attempt | Do not silently resend using the new mapping; verify tenant and destination first. |

When retrying, generate a new `attemptId` while keeping the original `notificationId`. Use the same marker so subsequent reconciliations can find all messages created by the same notification. Do not arbitrarily change content or channel between attempts; if changes are needed, create a new notification version or explicitly record the adjustment decision.

## 11. Designing retries by error type

Retries must be based on evidence and error type:

| Error | Can we know if Slack received it? | Handling |
| --- | --- | --- |
| DNS/connect failure before sending body, clearly identified by client | Usually known that the request was not sent to Slack. | Retry with backoff. |
| Write failure mid-body | Uncertain whether Slack received the full request. | `UNKNOWN`; reconcile or apply policy. |
| Read timeout after sending request | Uncertain; Slack may have created the message. | `UNKNOWN`; do not retry blindly. |
| HTTP 429 with `Retry-After` | Response confirms rate limit. | `RETRY_WAIT` per header. |
| Slack API response `ok: false` | Explicit error response received. | Classify; fix configuration/data or retry if determined to be transient. |
| HTTP 5xx after request was sent | May be unprocessed or processed with a response error. | Treat as ambiguous if unprovable; reconcile before retrying a message-creation call. |
| Process crash after dispatch before saving result | Unknown outcome. | On recovery, detect expired `IN_FLIGHT` attempts and transition to `UNKNOWN`. |

Exponential backoff and jitter fit transient errors, but do not resolve the ambiguity of a send attempt. Backoff determines **when** to retry; reconciliation and delivery policy determine **whether** to retry.

## 12. Example state coordination in Java/Spring

The example below illustrates handling success responses, error responses, and timeouts. Specific exception types depend on the HTTP client; the key point is not converting every timeout into `FAILED`.

```java
public void dispatch(Notification notification) {
    DeliveryAttempt attempt = deliveryRepository.claimAttempt(
        notification.notificationId()
    );

    try {
        ChatPostMessageResponse response = slack.methods(botToken)
            .chatPostMessage(request -> request
                .channel(attempt.channelId())
                .text(renderer.renderFallback(notification))
                .blocks(renderer.renderBlocks(notification))
            );

        if (response.isOk()) {
            deliveryRepository.markConfirmed(
                attempt.attemptId(), response.getChannel(), response.getTs()
            );
        } else {
            deliveryRepository.markRejected(
                attempt.attemptId(), response.getError()
            );
        }
    } catch (SocketTimeoutException | HttpTimeoutException ex) {
        deliveryRepository.markUnknown(
            attempt.attemptId(), "RESPONSE_TIMEOUT"
        );
        reconciliationQueue.enqueue(notification.notificationId());
    } catch (IOException ex) {
        deliveryRepository.markUnknown(
            attempt.attemptId(), "TRANSPORT_OUTCOME_UNKNOWN"
        );
        reconciliationQueue.enqueue(notification.notificationId());
    }
}
```

This is a sketch. Not every `IOException` occurs after the request has been sent; if the HTTP client provides definite evidence that the error occurred before dispatch, you can record `NOT_SENT` instead of `UNKNOWN`. Conversely, for write/read failures with an unclear boundary, keep the state unknown.

`claimAttempt` should use a short transaction or locking mechanism so only one worker sends a notification at a time. Do not hold a database transaction open while calling Slack. After sending, update the attempt by `attemptId` and version so an old worker cannot overwrite a newer state.

## 13. Recovery on process restart

A worker can stop after sending a request and before recording the response. When the application restarts, a recovery task should look for overdue `IN_FLIGHT` attempts.

Recovery workflow:

1. Find `IN_FLIGHT` attempts with `updatedAt` older than the operational timeout threshold.
2. Check that the old worker's lease has expired to avoid concurrent processing with a worker that is still running.
3. Transition the attempt to `UNKNOWN` via a conditional update.
4. Enqueue the notification into the reconciliation queue.
5. Reconcile against Slack or move to `MANUAL_REVIEW` if permissions/data are insufficient.
6. Only retry after policy allows it and the prior attempt has been classified.

Do not simply reset all `IN_FLIGHT` records back to `PENDING`. Doing so may resend messages that Slack already accepted before the process stopped. Recovery must preserve the distinction between work not yet dispatched and work with an unknown outcome.

## 14. Concurrency control and duplicate prevention

Multiple workers can read the same notification if the claim mechanism is not atomic. Use conditional state updates, optimistic locking, leases, or distributed locks to ensure at most one active attempt for a `notificationId` and destination.

Useful invariants:

- Only claim notifications in `PENDING` or due `RETRY_WAIT`.
- A notification does not have two `IN_FLIGHT` attempts simultaneously, unless designed as fan-out with separate per-destination records.
- `attemptId` is unique per dispatch.
- `notificationId` stays the same across retries of the same event.
- When reconciliation finds the message, record `messageTs` and close any pending retry attempts.
- If duplicates are detected, save references to all found messages for operational handling.

If one notification is sent to multiple channels, a separate delivery record is needed per destination. Success on channel A does not prove channel B received the message. Do not collapse all of them into a single status if independent retries are needed.

## 15. Observing and alerting on ambiguous deliveries

`UNKNOWN` is an operational state that must be monitored separately. If left unresolved for too long, the system may silently lose notifications or create duplicates when workers retry.

Metrics to track:

- Number of deliveries currently in `UNKNOWN`.
- Age of the oldest `UNKNOWN` state.
- Timeout rate by transport, workspace, and API method.
- Number of messages found during reconciliation.
- Number of duplicates detected.
- Number of deliveries moved to `MANUAL_REVIEW`.
- Retry success rate after reconciliation.
- Number of overdue notifications without a final outcome.

Logs should include `notificationId`, `attemptId`, tenant, installation, workspace, destination, transport, and normalized error code. Do not log bot tokens, webhook URLs, upload URLs, or full sensitive content. A payload hash can be used for correlation without logging the raw message.

An operational alert can trigger when the `UNKNOWN` count exceeds a threshold or persists too long. That alert should go to a channel independent of the failing Slack integration, if available, so operations still receives the signal.

## 16. Testing the "Slack accepted, response dropped" scenario

This is the most important test for this topic. Do not simulate only pre-send timeouts; simulate the exact situation where the server processed the request but the client did not receive the response.

Cases to include:

1. **Accepted then response dropped:** HTTP stub records the request, creates a simulated message, and then closes the connection before returning a response. The application must record `UNKNOWN`, reconciliation finds the marker, and transitions to `CONFIRMED_SENT` without resending.
2. **Not accepted before dispatch:** simulate a definite connect failure before sending the body. The application records `NOT_SENT` or `RETRY_WAIT` per client classification.
3. **Read timeout, marker found:** history contains the exact notification ID; worker saves `ts` and does not retry.
4. **Read timeout, marker absent with complete search:** after the reconciliation window and valid search scope, policy allows retry; retry preserves the notification ID.
5. **History permission missing:** read API returns a permission error; application does not interpret the result as "no message" and transitions to `MANUAL_REVIEW` or applies at-most-once policy.
6. **Multiple matches:** history contains two messages with the same marker; the system detects a duplicate, stops retrying, and records both references.
7. **Process crash after dispatch:** run recovery and verify overdue `IN_FLIGHT` attempts transition to `UNKNOWN`, not directly back to `PENDING`.
8. **429:** Slack returns `Retry-After`; application schedules retry per the header rather than sending to reconciliation as an ambiguous timeout.
9. **Incoming Webhook timeout:** mock webhook accepts the payload but closes the connection before responding; application uses the marker and read permissions (if available) to reconcile.

Use a mock HTTP server or transport test double to simulate the server persisting the request and then dropping the response. Integration tests against real Slack should run in a test workspace/channel and must not intentionally generate load or duplicates in production.

## 17. Operational workflow when the outcome cannot be determined

Not every integration has sufficient history-read scopes or access permissions to reconcile. When self-verification is impossible, a clear operator workflow is needed:

1. Display `notificationId`, tenant, workspace, channel, timestamp, and redacted summary content.
2. Allow an authorized operator to inspect the target channel using appropriate Slack tools.
3. Record the inspection result: message seen, message not seen, or inconclusive.
4. If seen, enter or link `ts` when possible and mark `CONFIRMED_SENT`.
5. If not seen and the operator confirms a resend is safe, create a new retry attempt with the same `notificationId`.
6. If still unclear, keep `MANUAL_REVIEW`; do not automatically delete the record or retry infinitely.

The operational UI should not expose secrets or allow users to change channels arbitrarily. Every confirmation or retry action must be audited with the actor, timestamp, and reason.

## 18. Implementation checklist

- [ ] Post-dispatch timeouts are classified as `UNKNOWN`, not automatically `FAILED`.
- [ ] Outbox and delivery attempts are durably persisted.
- [ ] Each notification has a stable ID; each attempt has its own ID.
- [ ] Messages carry a reconcilable marker without exposing sensitive data.
- [ ] Web API reconciliation checks the exact workspace, channel, author, time window, and pagination.
- [ ] The app has necessary history-read scopes; missing permissions are not interpreted as message absence.
- [ ] Incoming Webhooks are handled separately because the response does not provide message `ts`.
- [ ] At-most-once/at-least-once policy is defined by notification criticality.
- [ ] HTTP 429 is handled per `Retry-After`, separate from ambiguous timeouts.
- [ ] Recovery does not transition all `IN_FLIGHT` attempts back to `PENDING`.
- [ ] Claims/leases prevent multiple workers from concurrently sending the same notification/destination.
- [ ] `UNKNOWN`, duplicates, and `MANUAL_REVIEW` have metrics and operational workflows.
- [ ] Tests cover "Slack accepted, response dropped" for both Web API and webhooks.

## 19. Key principles to remember

A timeout only tells the application that it did not receive a response in time; it does not prove Slack failed to create the message. Once a request may have been dispatched, record the outcome as `UNKNOWN`, keep `notificationId` stable, and reconcile the message in the right workspace/channel before deciding to retry. With the Web API, you can search history for a marker if the app has appropriate scopes and read permissions; with Incoming Webhooks, the response does not provide `ts`, so reconciliation depends on markers and separate read permissions.

Distinguish errors definitely occurring before send, explicit error responses, HTTP 429, and ambiguous outcomes. Persist each attempt, recover abandoned attempts after process crashes, control concurrent workers, and choose at-most-once or at-least-once semantics based on business impact. When there is insufficient evidence to conclude, keep `MANUAL_REVIEW` instead of assuming success or retrying infinitely. This approach reduces lost alerts and limits duplicates when Slack has accepted a request whose response was lost.
