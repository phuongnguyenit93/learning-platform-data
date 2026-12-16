# Preventing Double Clicks, Concurrent Actions, and Stale State Updates

Slack notifications can contain buttons for on-call responders to acknowledge an incident, change incident status, request a job rerun, or mark an issue as resolved. In a channel with multiple viewers, two people may click almost simultaneously; one person may also click twice because the UI has not responded yet. Additionally, a message might have already been updated in Slack while someone is still interacting with a stale view.

In the `SUPPORT_NOTIFICATION_SLACK` system, every click must be treated as a command that can be delivered multiple times, compete with other commands, and depend on a specific state version. Prevent double clicks with idempotency, protect state transitions with compare-and-set/optimistic locking, and render/publish only the latest snapshot. Updating buttons in Slack makes the UI clearer, but the database remains the source of truth that decides whether an operation is accepted.

## 1. Why can a button be clicked multiple times?

Common situations:

- A user clicks twice because Slack has not displayed feedback yet.
- Two on-call engineers click "Acknowledge" on an incident at the same time.
- One person clicks "Resolve" right as another clicks "Acknowledge".
- Slack or an intermediary resends the same interaction request after a transport error.
- A user has the channel open on multiple devices and interacts with two different renders.
- The message was updated, yet one client still displays buttons from the old version.
- The worker processes commands slowly; the user assumes the first click was lost and clicks again.

If every request calls `chat.update` directly or executes business side effects, the system may process the same action multiple times, overwrite newer state, or revert the message to an older state. Simply disabling buttons after processing finishes is not enough to stop requests sent almost simultaneously.

## 2. Distinguishing duplicate requests, duplicate actions, and stale actions

Three cases must be handled separately:

| Case | Example | How to detect and handle |
|---|---|---|
| Duplicate request delivery | The exact same interaction payload is resent | Idempotency key at intake layer; return stored outcome |
| Duplicate business action | User clicks an already-used acknowledge button again | Single-use action token or completed state transition; return idempotent result |
| Stale action | Button on an old message carries version 4, but incident is already at version 6 | Compare expected version; reject stale action and return latest state |

A replayed request may share identical interaction data; a user's repeated click may generate a new interaction with a different timestamp. Thus, deduplicating only by request timestamp is insufficient. Conversely, checking only `ACKNOWLEDGED` status is not enough to distinguish a replayed request from a new action that is no longer valid.

A solid design uses multiple layers: an idempotency key to eliminate duplicate deliveries, a single-use action token to prevent button reuse, and optimistic locking/state machine enforcement to protect business logic from concurrent or stale operations.

## 3. Understanding Slack Block Kit interaction data

When a user clicks a button in Block Kit, Slack sends an interaction payload to the application's Request URL. For `block_actions`, the payload typically includes fields such as:

| Field | Meaning |
|---|---|
| `type` | Interaction type, usually `block_actions` for button operations |
| `team.id` | Workspace sending the interaction |
| `user.id` | Slack user performing the action |
| `channel.id` | Channel containing the message, if present |
| `container.message_ts` or corresponding message timestamp | Identifier of the message the user interacted with |
| `actions[].action_id` | Action type identifier declared by the application |
| `actions[].block_id` | Block identifier containing the action |
| `actions[].value` | Value attached to the element by the application at render time |
| `actions[].action_ts` | Timestamp when Slack recorded the action |
| `trigger_id` | Short-lived token for certain follow-up interactive operations |

Do not treat these fields as verified business state. `value` and `action_id` are data sent to the UI by the app and echoed back; the backend must still verify that the action exists, belongs to the right message/incident, is not expired, and that the user is authorized to perform it.

`trigger_id` has a short lifespan and is reserved for Slack interaction flows like opening a modal. Never store it as a long-term idempotency identifier and never rely on it to process background work after acknowledging the request.

## 4. Verifying the request before processing the action

The Request URL receiving interactions must verify the Slack signature before trusting the payload. Using the signing secret, Slack computes a signature from the timestamp and raw request body. The backend needs to:

1. Read the raw body completely intact before parsing form data or JSON.
2. Extract `X-Slack-Request-Timestamp` and `X-Slack-Signature` from headers.
3. Compute the signature per Slack's specification using the right app's signing secret.
4. Compare signatures using a constant-time comparison.
5. Reject requests with timestamps that are too old per the app's configured replay window.
6. Only parse and process the payload after the signature is valid.

Do not authenticate by checking only `team.id`, `user.id`, or a secret field inside the payload. Never log the raw body, signing secret, `response_url`, or interaction tokens because payloads may contain sensitive data.

Skeleton controller example:

```java
@RestController
@RequestMapping("/slack/interactions")
public class SlackInteractionController {
    private final SlackRequestVerifier verifier;
    private final SlackInteractionParser parser;
    private final InteractionInbox inbox;

    public SlackInteractionController(
        SlackRequestVerifier verifier,
        SlackInteractionParser parser,
        InteractionInbox inbox
    ) {
        this.verifier = verifier;
        this.parser = parser;
        this.inbox = inbox;
    }

    @PostMapping(consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> handle(
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature,
        @RequestBody String rawBody
    ) {
        verifier.verify(timestamp, signature, rawBody);
        SlackInteractionPayload payload = parser.parseFormPayload(rawBody);
        inbox.acceptIfAbsent(payload);
        return ResponseEntity.ok().build();
    }
}
```

`parseFormPayload` must decode the `payload` field from form-urlencoded data using the proper encoding; do not parse the entire raw body as JSON. `SlackRequestVerifier` must validate the timestamp, HMAC, and constant-time equality. This is an architectural example, not a replacement for a signature verification implementation tested against Slack's signing secret.

## 5. Acknowledge Slack quickly, process business logic afterward

Slack requires the endpoint to respond to interactions within a short time window (typically 3 seconds). If the controller makes complex database calls, updates multiple services, or waits on other Slack APIs before returning a response, Slack may consider the request timed out and the user will miss timely interactive feedback.

A suitable flow:

1. Verify signature and timestamp.
2. Parse minimal payload and validate structure.
3. Persist the command into a durable interaction inbox in a short transaction with a unique idempotency key.
4. Return HTTP 200/acknowledgement to Slack immediately after persistence succeeds.
5. Worker processes the command asynchronously, verifying permissions, action token, and version.
6. Worker writes business changes and an outbox update in the same transaction.
7. Publisher updates the Slack message after commit.

If the command cannot be durably persisted, do not return success as if the command were accepted. Design the endpoint and database infrastructure so intake completes well within Slack's deadline. Never use in-memory `@Async` as the sole store for actions after returning 200; a process restart can lose the work.

For actions needing an immediate response, you can return an appropriate interaction response within Slack's constraints, without waiting on long tasks. When processing in the background, update the original message or send a response per design after the outcome commits.

## 6. Building an idempotency key for interactions

An idempotency key helps detect redeliveries of the exact same interaction. A key can be constructed from stable payload fields, for example:

```text
teamId | userId | messageTs | actionTs | actionId
```

This normalized string can be hashed into a short key. `action_ts` distinguishes two different clicks by the same user; when the same payload is resent, these fields remain unchanged. If Slack or the transport provides a reliable request identifier in a specific environment, you can include it in the key.

Example inbox table:

```sql
CREATE TABLE slack_interaction_inbox (
    id UUID PRIMARY KEY,
    idempotency_key VARCHAR(160) NOT NULL UNIQUE,
    team_id VARCHAR(80) NOT NULL,
    user_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80),
    message_ts VARCHAR(40),
    action_id VARCHAR(120) NOT NULL,
    action_ts VARCHAR(40),
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    processed_at TIMESTAMPTZ,
    result JSONB
);
```

`payload` in the inbox table should store a normalized DTO containing allowlisted fields needed for processing—do not store the full raw body if the payload includes `response_url`, profile details, or unnecessary data. You can store a hash of the raw body for reconciliation instead of the entire request.

Insert request using insert-if-absent:

```sql
INSERT INTO slack_interaction_inbox (
    id, idempotency_key, team_id, user_id, channel_id,
    message_ts, action_id, action_ts, payload
)
VALUES (
    :id, :idempotency_key, :team_id, :user_id, :channel_id,
    :message_ts, :action_id, :action_ts, CAST(:payload AS JSONB)
)
ON CONFLICT (idempotency_key) DO NOTHING;
```

If the insert creates no new row, the request was already received previously. The endpoint can still acknowledge if the existing record was durably saved. There is no need to re-run the same command just because Slack or a proxy resent the request.

This idempotency key only eliminates duplicate deliveries of the same interaction. A user clicking the button again usually produces a new `action_ts`, so you also need single-use action tokens and conditional state transitions to stop repeated business operations.

## 7. Single-use action tokens and version-bound buttons

When rendering a button, the backend can generate a random, unpredictable token and store its hash in the database. The token is bound to:

- Notification/incident ID.
- Allowed action type, e.g., `ACKNOWLEDGE` or `RESOLVE`.
- Expected workspace, channel, and message.
- `expectedVersion` of the state when the button was rendered.
- Expiration time and permitted actor/group if restricted by policy.
- Whether the token has already been consumed.

Place only the opaque token into `value`; never embed bot tokens, signing secrets, personal data, or full business state in the button. Tokens need sufficient entropy, should be stored hashed when possible, and should have a short expiration matching the message lifecycle.

Block Kit example:

```java
ButtonElement acknowledgeButton = ButtonElement.builder()
    .actionId("incident_acknowledge")
    .blockId("incident_controls_v12")
    .text(PlainTextObject.builder().text("Acknowledge").build())
    .value(actionToken)
    .style("primary")
    .build();
```

`action_id` identifies the action type in code; `block_id` can reflect the block/message version; `value` carries the server-issued token. The backend does not trust `block_id` or `value` unless a valid token is found in the database. If the Slack SDK uses enums for style or different builders, adjust for the SDK version.

When re-rendering the message at a new version, generate a new action token bound to the new version. Old buttons may still sit on an open client; old tokens will be rejected as expired, already consumed, or mismatched against the current version.

## 8. Preventing double clicks with atomic token consumption

Do not check whether a token was used via a `SELECT` followed by an `UPDATE`; two workers can both read the unused state before either writes back. Consume the token using a single conditional atomic operation:

```sql
CREATE TABLE notification_action_token (
    id UUID PRIMARY KEY,
    token_hash VARCHAR(128) NOT NULL UNIQUE,
    notification_id UUID NOT NULL,
    team_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    message_ts VARCHAR(40) NOT NULL,
    action_type VARCHAR(80) NOT NULL,
    allowed_user_id VARCHAR(80),
    expected_version BIGINT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    consumed_by VARCHAR(80),
    outcome JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

UPDATE notification_action_token
SET consumed_at = clock_timestamp(),
    consumed_by = :user_id
WHERE token_hash = :token_hash
  AND team_id = :team_id
  AND channel_id = :channel_id
  AND message_ts = :message_ts
  AND action_type = :action_type
  AND (allowed_user_id IS NULL OR allowed_user_id = :user_id)
  AND consumed_at IS NULL
  AND expires_at > clock_timestamp()
  AND expected_version = :expected_version
RETURNING notification_id, action_type, expected_version;
```

Only one request can receive a row from `RETURNING`. Any competing request fails to consume the token. Token consumption and the business state change must happen in the same database transaction so a token is never consumed without recording the command if the process crashes mid-way.

If the token was already consumed, look up the saved processing outcome and return an idempotent response such as "This request has already been processed." If the token expired or the version no longer matches, return a stale/expired outcome without executing side effects.

Never use the token as the sole access control check. You must still verify the user is authorized to perform the action on that incident. A leaked or forwarded token must never let an arbitrary user close an incident.

## 9. Protecting state transitions with compare-and-set

Even with distinct action tokens, two people can click two different buttons simultaneously—for instance, one clicks acknowledge and another clicks resolve. The state machine must define which transitions are valid, and the database must enforce transitions conditionally.

An incident table might look like:

```sql
CREATE TABLE incident_notification (
    id UUID PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    acknowledged_by VARCHAR(80),
    acknowledged_at TIMESTAMPTZ,
    resolved_by VARCHAR(80),
    resolved_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

For example, acknowledge succeeds only while the incident is `OPEN` and the version matches:

```sql
UPDATE incident_notification
SET status = 'ACKNOWLEDGED',
    acknowledged_by = :user_id,
    acknowledged_at = clock_timestamp(),
    version = version + 1,
    updated_at = clock_timestamp()
WHERE id = :incident_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

If `rowCount = 1`, the command won and the new version increments. If `rowCount = 0`, another command updated the state or the button was stale. Re-read the incident and distinguish:

- Acknowledged by someone else: return "Incident has already been claimed by ...".
- Already resolved: return "Incident has already been resolved"; do not revert back to `ACKNOWLEDGED`.
- Different version, yet status still permits the action: ask the user to refresh or issue a fresh button per policy.
- Status disallows the action: return an explicit conflict.

Never use an unconditional state assignment like `UPDATE incident SET status = :status WHERE id = :id`; that allows stale actions to overwrite newer outcomes.

## 10. Using optimistic locking with Spring Data JPA

If the application uses JPA, `@Version` helps detect two transactions updating the same entity concurrently:

```java
@Entity
public class IncidentNotification {
    @Id
    private UUID id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private IncidentStatus status;

    private String acknowledgedBy;
    private Instant acknowledgedAt;
}
```

Service updating state inside a transaction:

```java
@Transactional
public ActionResult acknowledge(
    UUID incidentId,
    long expectedVersion,
    String slackUserId
) {
    IncidentNotification incident = repository.findById(incidentId)
        .orElseThrow(IncidentNotFoundException::new);

    if (incident.getVersion() != expectedVersion) {
        return ActionResult.stale(incident.getStatus(), incident.getVersion());
    }

    if (incident.getStatus() != IncidentStatus.OPEN) {
        return ActionResult.conflict(incident.getStatus());
    }

    incident.acknowledge(slackUserId, Instant.now());
    entityManager.flush(); // Optimistic lock conflict is detected inside the transaction.
    outbox.save(IncidentMessageUpdate.from(incident));
    return ActionResult.accepted(incident.getVersion());
}
```

`@Version` is checked at JPA flush/commit time. When an `OptimisticLockException` occurs, the transaction must roll back; handle the exception outside the transaction boundary, re-read the latest state, and return the appropriate outcome. Never catch the exception and keep writing to the outbox inside a transaction already marked rollback-only.

The example uses `Instant.now()` for illustration. In production, inject a `Clock` for deterministic time testing. `expectedVersion` comes from the verified action token, never trusted from an arbitrary client-supplied string.

## 11. Handling two different actions simultaneously

Suppose an incident is `OPEN` at version 12. Two people click:

- Person A clicks `Acknowledge`, token bound to `expectedVersion = 12`.
- Person B clicks `Resolve`, token also bound to `expectedVersion = 12`.

The database allows only one transition to win if both require version 12. If A wins and transitions to `ACKNOWLEDGED`, the version increments to 13. B's request can no longer proceed with version 12. B must re-read the state and apply policy: whether `ACKNOWLEDGED -> RESOLVED` is allowed, and whether a new button or additional confirmation is required.

A state machine might specify:

| Current state | Action | Next state | Notes |
|---|---|---|---|
| `OPEN` | `ACKNOWLEDGE` | `ACKNOWLEDGED` | Only the first responder takes ownership |
| `OPEN` | `RESOLVE` | `RESOLVED` | Allowed only if workflow permits direct resolution |
| `ACKNOWLEDGED` | `ACKNOWLEDGE` | Unchanged | Idempotent; returns existing acknowledger |
| `ACKNOWLEDGED` | `RESOLVE` | `RESOLVED` | Valid with new version and proper permissions |
| `RESOLVED` | `ACKNOWLEDGE` | Unchanged | Reject stale action |
| `RESOLVED` | `RESOLVE` | Unchanged | Return already-resolved outcome |

Never rely on enum ordinal order to decide state transitions. Enforce an explicit transition table and implement it with compare-and-set or properly locked transactions.

## 12. Updating buttons after an action is accepted

After the database commits the new state, the application can call `chat.update` to:

- Replace the `Acknowledge` button with text "Claimed by @user".
- Remove buttons that are no longer valid.
- Display the `RESOLVED` status and resolution timestamp.
- Render new buttons with action tokens bound to the new version if follow-up actions remain.

Never call `chat.update` before the business transaction commits. If the Slack update fails, the business state must remain intact; an outbox publisher can retry the UI update.

Slack's `chat.update` does not provide application-defined version compare-and-set. If two publishers send version 13 and version 14 concurrently, the version 13 request could arrive later and revert the message to an older state. Therefore, serialize updates by `teamId + channelId + messageTs` or notification ID. The publisher reads the latest snapshot from the database before sending and skips events whose version is lower than `lastPublishedVersion`.

Example outbox event:

```java
record IncidentMessageUpdate(
    UUID incidentId,
    String channelId,
    String messageTs,
    long version
) {}
```

Ordered publishing in the worker:

1. Claim the message key using queue partitioning or a distributed lease.
2. Read the latest incident state rather than rendering from a stale outbox payload.
3. If the version is less than or equal to `lastPublishedVersion`, discard the stale event.
4. Render text/blocks and action tokens from the same snapshot.
5. Call `chat.update` outside the database transaction.
6. Update `lastPublishedVersion` only if the publisher still holds the lease and the sent version matches.

If the request times out, the Slack outcome may be unknown. Retry with the latest snapshot; never retry a stale payload once the database holds a newer version.

## 13. Giving feedback to the clicker and handling stale actions

When an action was already handled earlier, feedback should clarify what happened instead of showing a generic error:

| Outcome | Appropriate feedback |
|---|---|
| Action just accepted | "Recorded that you have claimed the incident." |
| Same action token already used | "This operation was already processed earlier." |
| Someone else already acknowledged | "Incident was already claimed by @user." |
| Incident already resolved | "Incident was already resolved at ..." |
| Button belongs to an old version | "Status has changed; please check the latest update in the message." |
| User lacks permission | "You do not have permission to perform this action." |
| Token expired or invalid | "Button has expired; please use the latest message." |

Never reply "success" just because the request landed in the inbox. Distinguish `RECEIVED`, `PROCESSING`, `APPLIED`, `DUPLICATE`, `STALE`, `REJECTED`, and `FAILED`. When processing asynchronously, the message can show "Processing" and update with the final outcome after commit.

## 14. Java service for idempotent action processing

The example below illustrates transaction boundaries: consume the action token, check permissions, apply a versioned state transition, and write to the outbox in the same transaction.

```java
@Service
public class IncidentActionService {
    private final ActionTokenRepository tokens;
    private final IncidentRepository incidents;
    private final IncidentOutboxRepository outbox;
    private final IncidentAuthorization authorization;

    @Transactional
    public ActionResult apply(AcceptedSlackAction action) {
        ActionToken token = tokens.consumeIfValid(
            action.tokenHash(),
            action.teamId(),
            action.userId(),
            action.channelId(),
            action.messageTs()
        ).orElse(null);

        if (token == null) {
            return tokens.findPreviousResult(action.tokenHash())
                .orElseGet(ActionResult::invalidOrExpired);
        }

        authorization.requireCanAct(
            action.teamId(), action.userId(), token.incidentId(), token.actionType()
        );

        int changed = incidents.applyIfVersionAndStateAllow(
            token.incidentId(),
            token.expectedVersion(),
            token.actionType(),
            action.userId()
        );

        if (changed == 0) {
            ActionResult stale = ActionResult.stale(
                incidents.loadCurrentState(token.incidentId())
            );
            tokens.saveOutcome(token.id(), stale);
            return stale;
        }

        IncidentSnapshot latest = incidents.loadCurrentSnapshot(token.incidentId());
        ActionResult accepted = ActionResult.applied(latest.status(), latest.version());
        tokens.saveOutcome(token.id(), accepted);
        outbox.enqueueMessageUpdate(latest);
        return accepted;
    }
}
```

`consumeIfValid` must be an atomic operation such as `UPDATE ... WHERE consumed_at IS NULL`, and `applyIfVersionAndStateAllow` must use compare-and-set or a state-machine transaction. These run inside the same database transaction; if it rolls back, both token consumption and the business change roll back. `findPreviousResult` returns only the committed outcome of that token. When an action is stale, you can still consume the old token and save the stale result so repeated clicks receive the same reply.

In real implementations, do not re-load the entity via inconsistent separate queries if an atomic snapshot is needed. Return the state/version directly from the SQL update or read within the same transaction at an appropriate isolation level. If `authorization.requireCanAct` fails, roll back the transaction so the token is not consumed by an unauthorized user; depending on policy, record an audit entry in a separate transaction.

## 15. Protecting action permissions and data

A Slack signature proves the request was signed by the corresponding Slack app, not that the user is authorized to perform every domain action. The backend must verify:

- `team.id` belongs to the configured workspace/installation.
- `user.id` is a valid user with the right role for the incident/service.
- Channel and message timestamp match the stored notification/incident.
- The action token exists, is unused, is not expired, and matches the action type.
- The version in the token matches the expected state.
- The action is permitted in the current state machine.

Never trust `user_name`, display name, or button label to decide permissions. Use the Slack user ID and managed role mappings. If an on-call user group is permitted to acknowledge, the backend must verify membership or permissions against synchronized data with clear expiration.

Never put sensitive information in `value`; users could inspect payloads through debugging tools or logs if the system logs improperly. `response_url` is also a capability URL for responding to messages; never log it and never store it longer than needed.

## 16. Testing double clicks, concurrency, and stale state

Tests must force requests to execute concurrently rather than just calling the service sequentially:

| Scenario | Expected result |
|---|---|
| Same interaction payload received twice | One inbox command; the second request gets an idempotent outcome |
| Same action token clicked/resent twice | Token consumed once and side effect applied once |
| Two people acknowledge the same version | One wins; the other receives an already-acknowledged outcome |
| Simultaneous acknowledge and resolve | State machine/CAS accepts only a valid transition for the version |
| Stale button with expected version 12, DB at version 14 | Action rejected as stale; no business mutation |
| Expired token | Action not executed |
| Unauthorized user | Token not consumed successfully and incident unchanged |
| Invalid signature or stale timestamp | Rejected before parsing/saving command |
| DB inbox write succeeds, then process restarts | Worker resumes processing pending command |
| Slack update version 13 arrives after version 14 | Publisher drops stale snapshot; final message stays at latest version |
| Slack `chat.update` times out | Retries latest snapshot and tracks uncertain outcome |
| Action applied, but user response was lost | Replay returns stored outcome without repeating side effects |

In unit tests, use a fixed `Clock` and mock the Slack adapter. In integration tests, use PostgreSQL/Testcontainers to verify unique constraints, atomic token consumption, and optimistic locking. Have two test threads wait on a barrier and apply an action simultaneously to prove only one transaction wins. Test the publisher with two out-of-order version events and verify the older version is skipped.

## 17. Metrics and auditing

Monitor interaction quality:

- Interactions received, duplicate requests, and reused action tokens.
- Rates of `APPLIED`, `DUPLICATE`, `STALE`, `REJECTED`, and `FAILED` actions.
- Optimistic lock conflicts and rejected state transitions.
- Latency from Slack sending the interaction to the endpoint acknowledging.
- Latency from acknowledgment to worker completing business logic.
- Outbox update retries and count of stale versions skipped by the publisher.
- Requests with invalid signatures or out-of-window timestamps.

Audit records should store `teamId`, `userId`, `incidentId`, `actionId`, action token ID (never raw token), expected version, resulting version, timestamp, and outcome. Never log signing secrets, bot tokens, raw payloads, or response URLs. Metrics should be grouped by action type and service, avoiding high-cardinality labels like user ID or incident ID.

## 18. Implementation principles

- Verify the Slack signature on the raw request body before trusting the payload.
- Acknowledge interactions within Slack's deadline; persist commands durably before returning success.
- Deduplicate deliveries using idempotency keys and unique constraints.
- Use opaque, single-use action tokens bound to message, actor, action, and expected version.
- Check user permissions on the backend; never trust `value`, display name, or client markup.
- Guard state transitions with a state machine and compare-and-set/optimistic locking.
- Return idempotent outcomes for already-processed actions; report stale when buttons belong to old versions.
- Write business changes and outbox updates in the same transaction; call Slack outside the transaction.
- Serialize `chat.update` by message key and publish only the latest snapshot.
- Test concurrent clicks by two users, repeated clicks, stale buttons, timeouts, and worker restarts against a real database.
- Monitor duplicates, stale actions, lock conflicts, acknowledgment latency, and outbox backlog.

When every button carries a time-limited action capability bound to a specific version, the backend can consistently reject duplicate or stale operations. Idempotency, atomic state transitions, and ordered publishing keep Slack messages aligned with committed state—even when multiple people interact or multiple workers process concurrently.
