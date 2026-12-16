# Building Notifications with an Acknowledge Button and Actor Permission Verification

In this hands-on exercise, you will build a Slack incident notification workflow. A Java/Spring application sends a Block Kit message to an operations channel with an "Acknowledge" button. When an engineer clicks the button, Slack sends an interaction payload to the backend. The backend authenticates the request, identifies the exact workspace and actor, checks internal permissions to claim the incident, and only then permits the claim. If the user lacks permission, the incident retains its status and the user receives a private response. If multiple users click almost simultaneously, only one succeeds in claiming.

This exercise integrates the Slack Web API, Block Kit, Interactivity, Signing Secret verification, installation-based routing, authorization checks, transactions, idempotency, ACKing within Slack's deadline, and updating the message afterward. The goal is to route alerts to the right responders without letting a button click become a bypass around application authorization.

    flowchart TD
        A[Incident created] --> B[Resolve active Slack installation]
        B --> C[Post Block Kit message with button]
        C --> D[Slack user clicks button]
        D --> E[Verify Slack signature]
        E --> F[Resolve workspace and actor]
        F --> G[Check internal permission]
        G --> H{Authorized and incident open?}
        H -->|No| I[Persist rejection / already claimed]
        H -->|Yes| J[Atomic claim + outbox]
        I --> K[ACK within Slack deadline]
        J --> K
        K --> L[Worker sends follow-up]
        L --> M[Update original message or ephemeral response]

## 1. Expected Behavior

Suppose the support system is tracking incident `INC-2081` for the `payments-api` service. The incident has severity `SEV-2` and needs an on-call responder to acknowledge it. The application sends a notification to `#support-on-call` with an "Acknowledge" button.

When someone clicks the button:

- The backend verifies the payload genuinely came from Slack using the Signing Secret.
- The backend identifies the installation/workspace the message belongs to.
- The backend extracts the Slack user ID from the verified payload.
- The backend maps the Slack user to an internal principal of the matching tenant.
- The backend verifies the user has the `INCIDENT_ACKNOWLEDGE` permission and the incident is still `OPEN`.
- If authorized, the backend claims the incident inside a transaction and writes an outbox item to update the message.
- If unauthorized or the incident is already claimed by someone else, the backend leaves the owner unchanged and sends a private response.
- A worker updates the original message to display the responder and remove the button.

The expected outcome is that the message in Slack reflects the real state in the incident system. The button merely initiates a request; authorization is decided by the backend.

## 2. Lab Scope and Assumptions

Use:

- Java 17 or higher and Spring Boot.
- The Slack Java SDK to call the Web API.
- A Slack app installed in a test workspace.
- A bot token with the `chat:write` scope.
- Interactivity enabled with the Request URL pointing to the application's HTTPS endpoint.
- The Signing Secret stored in a secret manager or secure configuration.
- A database with tables for incidents, Slack identities, responder permissions, and outbox.

The lab sends messages to a configured operations channel. The bot must be a member of that channel. In multi-tenant deployments, each tenant has its own Slack installation; never use a single global bot token across all workspaces.

To keep the flow testable, the example uses the database as the permission source. If your organization manages on-call schedules in another service, sync required permissions into a fast-lookup store or design an asynchronous authorization step with a clear pending state. Do not chain multiple slow network calls inside the interaction handler.

## 3. Preparing the Slack App

In your development Slack app:

1. Enable the bot user.
2. Add the `chat:write` bot token scope.
3. Install the app into the test workspace and authorize the scope.
4. Invite the bot to the `#support-on-call` channel.
5. Enable **Interactivity & Shortcuts**.
6. Set the Request URL to your application's `/slack/interactions` endpoint.
7. Copy the Signing Secret and store it in a secret manager.
8. Run the application behind HTTPS or an HTTPS development tunnel.

Never commit the bot token or Signing Secret to source control. Never use production tokens in this hands-on exercise. If scopes change, reinstall or reauthorize the app per Slack's workflow and verify the token for the corresponding installation.

## 4. Minimum Data Model

Create these tables or equivalent entities:

| Entity | Key fields | Purpose |
|---|---|---|
| `slack_installation` | `installation_id`, `tenant_id`, `team_id`, `bot_token_secret_ref`, `status` | Links a tenant to a Slack workspace and credentials |
| `slack_user_identity` | `installation_id`, `team_id`, `slack_user_id`, `principal_id`, `status` | Maps a Slack user to an internal account |
| `incident` | `incident_id`, `tenant_id`, `status`, `severity`, `title`, `service_name`, `acknowledged_by`, `acknowledged_at`, `version` | Business state and responder |
| `incident_permission` | `principal_id`, `tenant_id`, `permission`, `valid_until`, `enabled` | Actor's permissions |
| `slack_message_reference` | `incident_id`, `installation_id`, `channel_id`, `message_ts` | Original message to update |
| `interaction_inbox` | `interaction_key`, `installation_id`, `slack_user_id`, `action_id`, `received_at`, `outcome` | Records accepted actions |
| `notification_outbox` | `job_id`, `interaction_key`, `job_type`, `payload_ref`, `status` | Follow-up work after ACK |

Data rules:

- A Slack user ID is meaningful only within a workspace context; map it together with installation/team.
- The incident must belong to the tenant matching the resolved installation.
- Permissions must be tied to tenant and principal, not inferred merely from channel membership.
- The message reference stores the channel ID and message timestamp returned by Slack.
- Bot tokens are stored only as secret references, never in plaintext inside `incident` or `outbox`.
- `interaction_key` has a unique constraint to prevent accepting the same request multiple times.

Example incident states:

    OPEN
      -> ACKNOWLEDGED
      -> IN_PROGRESS
      -> RESOLVED

Allow claiming only from `OPEN` in this lab. If an incident is already `ACKNOWLEDGED` or `RESOLVED`, a new action must never overwrite the previous owner.

## 5. Building the Block Kit Message with a Button

The notification should include fallback text for notification previews and blocks for the interactive UI. The button has a stable `action_id` so the backend can distinguish action types. `value` only carries the incident reference key, not proof of authorization.

Block Kit payload example:

    {
      "channel": "C_SUPPORT_ON_CALL",
      "text": "Incident INC-2081 SEV-2 needs an owner.",
      "blocks": [
        {
          "type": "section",
          "block_id": "incident_summary",
          "text": {
            "type": "mrkdwn",
            "text": "*Incident INC-2081*\n*Service:* payments-api\n*Severity:* SEV-2\n*Status:* OPEN"
          }
        },
        {
          "type": "actions",
          "block_id": "incident_actions",
          "elements": [
            {
              "type": "button",
              "action_id": "acknowledge_incident",
              "text": {
                "type": "plain_text",
                "text": "Acknowledge"
              },
              "style": "primary",
              "value": "INC-2081"
            }
          ]
        }
      ]
    }

In the example, the channel ID is configuration resolved from the Slack installation; do not hardcode channel names in a production sender. `action_id` dispatches the handler. `value` is the incident reference for the backend to look up the record, while the backend must still check which tenant owns the incident and what permissions the user holds.

Do not put bot tokens, sensitive customer data, or unnecessary internal details into the button `value`. Do not treat `block_id` or `action_id` as secrets; users can inspect these values in the payload.

## 6. Sending the Message with the Slack Java SDK

Separate the sender into a service accepting the resolved installation and destination. Structure example:

    @Service
    public class IncidentSlackNotifier {
        private final SlackMethodsClientFactory clientFactory;
        private final SlackInstallationService installations;
        private final IncidentDestinationResolver destinations;

        public SlackMessageReference notifyIncident(Incident incident) {
            SlackInstallation installation =
                installations.requireActiveForTenant(incident.tenantId());
            SlackDestination destination =
                destinations.requireEnabled(
                    installation.id(), "support-on-call");

            MethodsClient methods =
                clientFactory.forInstallation(installation.id());

            ChatPostMessageResponse response = methods.chatPostMessage(request ->
                request
                    .channel(destination.channelId())
                    .text("Incident " + incident.id() + " needs an owner.")
                    .blocks(buildIncidentBlocks(incident))
            );

            if (!response.isOk()) {
                throw new SlackNotificationException(response.getError());
            }

            return new SlackMessageReference(
                incident.id(),
                installation.id(),
                response.getChannel(),
                response.getTs()
            );
        }
    }

This is a skeleton; block builder types and factories must match your Slack Java SDK version. `buildIncidentBlocks` creates `SectionBlock` and `ActionsBlock` matching the earlier payload. Save `channel` and `ts` from a successful response so the worker can update the exact message later.

If the Slack API times out after potentially receiving the message, do not create a new message right away. Record `UNKNOWN` and reconcile before retrying to avoid duplicate notifications for the same incident.

## 7. Payload Slack Sends When a User Clicks the Button

For Block Kit buttons, Slack sends a form-encoded interaction payload. The `payload` form field contains JSON. Important fields include:

| Field | Meaning | Usage |
|---|---|---|
| `type` | Interaction type, e.g. `block_actions` | Dispatch only supported actions |
| `team.id` | Workspace context | Resolve installation |
| `user.id` | Slack user who clicked | Map to internal principal |
| `channel.id` | Channel containing the message | Verify message reference |
| `message.ts` | Timestamp of the original message containing the button | Used to update that exact message |
| `actions[].action_id` | Button ID | Select handler |
| `actions[].value` | Value returned by the button | Extract incident reference, then validate |
| `actions[].action_ts` | Action timestamp | Audit logging / request deduplication |
| `response_url` | URL for sending follow-up responses | Treat as a capability secret, never log |

The payload may also contain `container`, `trigger_id`, and message metadata. Not every field is needed for this lab. Accept only payloads containing `team`, `user`, `channel`, message reference, and a supported action ID.

The user ID in the payload is protected by Slack's request signature, which only proves Slack sent the payload. It does not prove the user is authorized to claim the incident under your application's business rules.

## 8. Verifying the Slack Signature Before Parsing the Payload

The backend must verify `X-Slack-Signature` and `X-Slack-Request-Timestamp` over the raw request body. Never parse JSON and re-serialize it before checking the signature because the body bytes may change.

Verification flow:

1. Read the raw body intact.
2. Extract timestamp and signature from the HTTP headers.
3. Reject overly old timestamps using a replay-protection window, typically around 5 minutes.
4. Construct the base string in the format `v0:{timestamp}:{rawBody}`.
5. Compute HMAC-SHA256 using the Signing Secret.
6. Compare signatures using constant-time comparison.
7. Only when valid, decode the `payload` form field and parse JSON.

Do not use legacy verification tokens in the payload as the primary authentication mechanism. Never write the Signing Secret, signature, or full raw payload to logs.

## 9. Spring Controller Receiving Interactions

Slack sends form content type `application/x-www-form-urlencoded`. The controller must preserve the raw body so the verifier uses the exact bytes. Once the signature passes, the parser extracts the `payload` value and parses JSON into a DTO.

Controller structure example:

    @RestController
    @RequestMapping("/slack")
    public class SlackInteractionController {
        private final SlackSignatureVerifier signatureVerifier;
        private final SlackInteractionParser parser;
        private final SlackInteractionIngress ingress;

        @PostMapping(
            path = "/interactions",
            consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
        )
        public ResponseEntity<Void> receive(
            @RequestBody String rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
        ) {
            if (!signatureVerifier.verify(rawBody, timestamp, signature)) {
                return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
            }

            SlackInteractionPayload payload =
                parser.parseFormPayload(rawBody);
            ingress.accept(payload);
            return ResponseEntity.ok().build();
        }
    }

This is a skeleton. `parser.parseFormPayload` must properly decode the `payload` form field rather than parsing the entire raw form body as JSON. The signature verifier must run before the parser. If your framework or a filter already reads the body, use a request wrapper/body-caching mechanism so the verifier receives the exact raw bytes.

If ingress fails to persist the interaction or outbox item, do not return a success ACK. Keep transactions short and bounded by timeouts so the handler responds within Slack's deadline.

## 10. Identifying the Installation and Tenant from the Workspace

After validating the payload, resolve the installation using the `team` ID in the payload and the backend-managed Slack app ID. Never take the tenant ID from the button `value` or any client-supplied field.

Example:

    SlackInstallation installation =
        installationRepository
            .findActiveByAppAndTeam(slackAppId, payload.team().id())
            .orElseThrow(UnknownSlackInstallationException::new);

    if (!installation.isActive()) {
        throw new InactiveSlackInstallationException();
    }

Depending on Slack Enterprise Grid and installation types, retain enterprise and team context according to app configuration. Never key installations by workspace name. If a unique installation cannot be found, halt processing and record a security/diagnostic event; never fall back to the first token in the registry.

After resolving the installation, check whether the incident ID from the action value belongs to that installation's tenant. A user in workspace A must not be able to claim an incident belonging to tenant B by altering the value.

## 11. Mapping the Slack User to an Internal Account

The backend uses `user.id` from the verified payload to look up the identity mapping. The mapping should include installation/team context:

    Optional<SlackUserIdentity> identity =
        slackUserIdentityRepository
            .findActive(
                installation.id(),
                payload.team().id(),
                payload.user().id()
            );

If no mapping exists, the actor has not been linked to an internal account. Do not auto-provision a privileged principal from the Slack display name or email in the payload. Require the user to complete a verified account-linking workflow.

Once you have the principal ID, verify the principal's tenant matches the installation's and incident's tenant. Being a member of a Slack channel does not automatically grant permission to claim incidents.

## 12. Verifying Permission Before Claiming

In this lab, only principals with the `INCIDENT_ACKNOWLEDGE` permission for that tenant and incident may acknowledge it. Permissions can originate from:

- Active responder/on-call roles.
- Explicit assignments for a service or incident.
- Authorized operations groups in the internal system.
- Severity-based escalation rules.

Service example:

    @Service
    public class IncidentAuthorizationService {
        private final IncidentPermissionRepository permissions;

        public boolean canAcknowledge(
            String tenantId,
            String principalId,
            Incident incident
        ) {
            if (!tenantId.equals(incident.tenantId())) {
                return false;
            }

            return permissions.existsActivePermission(
                tenantId,
                principalId,
                "INCIDENT_ACKNOWLEDGE",
                incident.serviceName()
            );
        }
    }

This snippet illustrates querying internal permissions. Never merely check whether the user is in the channel. Never treat button `value`, `action_id`, or `block_id` as proof of permission. For systems with schedule-based permissions, verify the on-call shift is active at claim time.

## 13. Executing Authorization and Claim Inside a Transaction

Do not split the permission check and incident update into two unprotected operations. If two people click simultaneously, both could read `OPEN` and believe they succeeded in claiming.

The transaction must:

1. Load the incident by incident ID and tenant ID.
2. Verify the installation is active.
3. Map the Slack user to a principal.
4. Check the `INCIDENT_ACKNOWLEDGE` permission.
5. Verify the incident is still `OPEN`.
6. Execute a conditional update `OPEN -> ACKNOWLEDGED`.
7. Record the responder and claim timestamp.
8. Write an audit record.
9. Create an outbox job to update the Slack message.
10. Commit before sending the interaction ACK.

Conditional update example:

    int updated = jdbcTemplate.update("""
        UPDATE incident
           SET status = 'ACKNOWLEDGED',
               acknowledged_by = ?,
               acknowledged_at = CURRENT_TIMESTAMP,
               version = version + 1
         WHERE incident_id = ?
           AND tenant_id = ?
           AND status = 'OPEN'
        """,
        principalId,
        incidentId,
        tenantId
    );

If `updated` equals 1, the claim succeeded. If it equals 0, the incident already changed state or does not exist in that tenant. The query must live inside the same transaction as authorization, auditing, and outbox creation. Never hold the transaction open while calling the Slack API.

If using JPA, you can use optimistic locking with `@Version` or a conditional repository update. Always check the affected row count; never simply call `save` and assume the clicker became the owner.

## 14. Handling Unauthorized Users

If the user has no identity mapping or lacks permission:

- Do not modify the incident status.
- Do not record `acknowledged_by`.
- Write an `ACCESS_DENIED` audit record with actor and incident reference.
- Create a follow-up job to send a private response to the user.
- ACK the interaction within Slack's deadline.

The response should be brief and avoid leaking incident details the user is not allowed to see. For example: "You do not have permission to acknowledge this incident. Please contact the on-call responder or an administrator." If the user lacks view access for the incident, avoid repeating its title, customer data, or severity in the response.

You can use `response_url` from the interaction to send an ephemeral response. This URL is a sensitive capability: if stored in the outbox, encrypt it at rest, enforce a short TTL, restrict read access, and never log it. Another option is calling `chat.postEphemeral` with the installation's bot token and verified user/channel.

## 15. ACKing Within Slack's Deadline

Slack requires interactions to be acknowledged within roughly 3 seconds. The handler must not wait for workers to finish business follow-ups or wait on Slack follow-up API calls.

In the lab:

- Signature verification and parsing must be fast.
- Installation lookup and authorization use internal databases or caches with short timeouts.
- The claim transaction writes the incident update, audit record, and outbox job.
- The controller returns HTTP 200 after the transaction commits.
- The worker updates the Slack message after the ACK.

If authorization depends on a slow external service, do not block the request indefinitely. You can persist the action as `PENDING_AUTHORIZATION`, ACK after commit, and have a worker verify permissions before claiming. In that case, never transition the incident to `ACKNOWLEDGED` before authorization completes; users receive the outcome afterward via the worker.

An ACK means the application accepted the action at the protocol layer, not that the incident was claimed. Update the UI to "Verifying" or "Acknowledged" only once the corresponding backend state has committed.

## 16. Idempotency and Guarding Against Multiple Clicks

Slack may retry requests under network conditions, or users may click the button multiple times. Each click may carry its own action timestamp, so deduplicating by `action_ts` alone is insufficient to prevent two people from claiming an incident.

Use two layers:

- Request-level deduplication: a unique key combining workspace, user, action ID, and action timestamp or a normalized interaction fingerprint.
- Business-level concurrency: a conditional update permitting only one `OPEN -> ACKNOWLEDGED` transition.

When a duplicate request is already persisted, return ACK without reapplying side effects. When a second user clicks after the first has claimed, preserve the original owner and send a response stating "This incident has already been acknowledged by someone else."

Never rely on frontend button disabling to enforce business invariants. The button may still be visible on stale clients, or two users may click simultaneously.

## 17. Worker Updating the Original Message After Claim

After the transaction commits, the worker reads the outbox job and updates the initial message. For a top-level message, use the stored `channel_id` and `message.ts`. Never use `response.ts` from a different message or the action's timestamp.

The post-claim message state might look like:

    {
      "blocks": [
        {
          "type": "section",
          "text": {
            "type": "mrkdwn",
            "text": "*Incident INC-2081*\n*Status:* ACKNOWLEDGED\n*Owner:* responder-42"
          }
        }
      ]
    }

The worker calls `chat.update` with the original message's `channel` ID and `ts`, replacing the old blocks with the updated status blocks. On a successful update, record the message update attempt and complete the outbox job. If Slack returns 429, honor `Retry-After`; on timeout, reconcile the message before repeating.

If the original message lives inside a thread, `chat.update` still requires that exact message's `ts` and `channel` ID. `thread_ts` is used to post new replies; it does not replace the `ts` of the message being updated.

## 18. Private Responses for Unauthorized Users or Late Clicks

If authorization fails or the incident is already claimed, never overwrite the public channel message to show it was "acknowledged" by an unauthorized user. Send an ephemeral response only to the acting user.

Example response payload for `response_url`:

    {
      "response_type": "ephemeral",
      "text": "You do not have permission to acknowledge this incident."
    }

For a late clicker:

    {
      "response_type": "ephemeral",
      "text": "This incident has already been acknowledged by another responder."
    }

Do not post such responses to the public channel if they leak data or cause noise. Never include `response_url` in metrics or logs. If the URL expires, you can use `chat.postEphemeral` under verified permissions and context; if both follow-up mechanisms fail, record a pending/failed state for operational visibility.

## 19. Classifying Action Outcomes

Handlers and workers should use explicit outcome statuses:

| Outcome | Meaning | Modifies incident? | Follow-up |
|---|---|---:|---|
| `CLAIMED` | User authorized and claim succeeded | Yes | Update original message |
| `ACCESS_DENIED` | User lacks permission | No | Ephemeral denial |
| `ALREADY_CLAIMED` | Incident already claimed by someone else | No | Ephemeral notice with existing owner |
| `ALREADY_HANDLED` | Incident already resolved/closed | No | Ephemeral status notice |
| `UNKNOWN_USER` | Slack user not linked to an internal principal | No | Account-linking instructions |
| `INVALID_INSTALLATION` | Workspace/app no longer active | No | Audit and ops alert |
| `INVALID_ACTION` | Unsupported action ID or payload | No | Safely record error |
| `FOLLOW_UP_RETRY` | Claim committed, but Slack update temporarily failed | Keep committed state | Retry update, do not re-claim |

Never roll back a claim just because `chat.update` temporarily failed. The business state is already committed; the worker simply retries the Slack message update.

## 20. Testing Actor Permissions

Write unit tests for the authorization service:

- A responder with permission in the matching tenant can claim.
- A user without permission is denied.
- An expired permission is denied.
- A user mapping from another workspace is denied.
- An incident belonging to another tenant is denied even if the action value has a valid incident ID.
- A disabled user or revoked identity mapping is denied.
- Membership in the Slack channel without business permission is still denied.

Example:

    @Test
    void deniesUserWithoutIncidentPermission() {
        when(permissionRepository.existsActivePermission(
            "tenant-a",
            "principal-99",
            "INCIDENT_ACKNOWLEDGE",
            "payments-api"
        )).thenReturn(false);

        boolean allowed = authorization.canAcknowledge(
            "tenant-a",
            "principal-99",
            incident
        );

        assertThat(allowed).isFalse();
    }

This is an illustrative test; construct the incident and principal fixtures in test setup. Tests must verify the service leaves incident state untouched when authorization returns `false`.

## 21. Testing Signatures and Payloads

Controller tests:

- Valid signature and timestamp within the allowed window: proceeds to parse.
- Invalid signature: HTTP 401, does not invoke ingress service.
- Overly old timestamp: rejected.
- One byte altered in raw body: invalid signature.
- Missing `payload` form field: request rejected.
- Malformed JSON payload: does not create an action job.
- Unsupported action ID: does not invoke claim service.
- Team ID with no active installation: does not invoke Slack sender.

Specifically test that the verifier receives the exact raw body, not JSON that was deserialized and re-serialized. Use a dedicated test Signing Secret and never print it to test logs.

## 22. Testing Simultaneous Clicks by Two Users

Create an `OPEN` incident and two authorized principals. Use two threads or test transactions calling claim nearly simultaneously.

Expected results:

- Only one transaction updates status from `OPEN` to `ACKNOWLEDGED`.
- `acknowledged_by` holds only one principal.
- Only one `CLAIMED_MESSAGE_UPDATE` outbox job is created.
- The losing request receives `ALREADY_CLAIMED`.
- No duplicate tickets, assignments, or business side effects are created.

Run this test against a real database via Testcontainers if using row locks, isolation levels, or optimistic locking. Mocking the repository is not enough to prove atomic updates under race conditions.

## 23. Testing Workers and Slack API Failures

After the claim commits, the worker updates the original message:

- Slack API succeeds: outbox job becomes `COMPLETED`.
- HTTP 429: retried per `Retry-After`, preserving channel and message `ts`.
- HTTP 5xx: retried with limits and backoff.
- Token revoked: stop retrying, mark integration as needing reauthorization.
- Message deleted: do not silently post a replacement top-level message.
- Ambiguous timeout: reconcile message before retrying.
- Worker restart: remaining outbox jobs continue processing.

If the worker's message update fails, the incident stays `ACKNOWLEDGED` in the database. The UI may temporarily still show the old button; a subsequent click must receive `ALREADY_CLAIMED` and must not change the owner.

## 24. Comprehensive Test Matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Message sending | Notification created | Blocks contain button and fallback text |
| Signature | Valid signature | Payload processed |
| Signature | Invalid signature or stale timestamp | 401, no side effects |
| Installation | Matching Team ID | Resolves right bot token/destination |
| Installation | Mismatched Team ID | Rejected, no fallback token |
| Identity | Slack user has valid mapping | Retrieves right internal principal |
| Identity | Unlinked user | `UNKNOWN_USER`, no claim |
| Authorization | Has `INCIDENT_ACKNOWLEDGE` | Can claim if incident is `OPEN` |
| Authorization | Lacks permission | `ACCESS_DENIED`, incident unchanged |
| Authorization | Channel member only | Cannot automatically claim |
| State | Incident already `ACKNOWLEDGED` | `ALREADY_CLAIMED` |
| Concurrency | Two users click simultaneously | Only one claims |
| Idempotency | Same request redelivered | No repeated side effects |
| ACK | Transaction commits fast | HTTP 200 within deadline |
| Persistence | Database/outbox failure | Does not return success ACK |
| Follow-up | Slack update returns 429 | Retries per `Retry-After` |
| Follow-up | Slack update times out | Reconciles before retrying |
| Privacy | Unauthorized user | Ephemeral reply, no leaked details |

## 25. Acceptance Criteria

The exercise meets requirements when:

- The application sends a Block Kit message with an "Acknowledge" button to the configured channel.
- The button has a stable `action_id` and `value` is used solely as a reference.
- The endpoint verifies the signature over the raw body before parsing.
- The installation is resolved from a verified team/workspace.
- The Slack user ID is mapped to an internal principal.
- The backend verifies `INCIDENT_ACKNOWLEDGE` permission before claiming.
- Unauthorized users cannot modify the incident and receive a private response.
- Two concurrent clicks result in only one recorded owner.
- Interactions are ACKed within Slack's deadline after data is persisted.
- The worker updates the exact original message and removes the button after claiming.
- Follow-up failures never duplicate claims.
- Tokens, Signing Secrets, and `response_url` values never appear in logs.

## 26. Extensions

After finishing the core flow, you can extend it:

1. On-call schedule authorization: only the currently on-call or backup responder can claim.
2. Time-boxed claims: if the owner does not transition to `IN_PROGRESS` within a configured window, return the incident to the queue per policy.
3. Handoff button: the current owner can transfer the incident to another responder after permission checks.
4. Thread activity: post progress updates into the incident's thread using the stored root `thread_ts`.
5. Audit dashboard: show who clicked, authorization outcomes, claim timestamps, and handoff history.
6. Multi-workspace: install the app into two test workspaces and prove actions from workspace A cannot claim tenant B's incidents.

When extending, preserve the core principle: the Slack payload tells you who performed an action in which workspace; the business system decides what that person is authorized to do. Signature verification protects the request origin, while authorization, tenant isolation, transactions, and idempotency protect the actual action.
