# Distinguishing a Valid Signature from Permission to Execute a Business Action

A validly signed Slack request proves that the request was created using the application's Signing Secret and that its content was not altered after signing. It does not prove that the acting user has permission to perform every action the payload requests. These are two separate security decisions: **authenticating that the request came from Slack** and **authorizing what the actor is allowed to do in your system**.

For example, a member clicks a button in a Slack app message. A valid callback signature proves Slack sent that callback and the payload is intact. However, the application must still check whether the clicker has permission to close the incident, whether the incident belongs to their workspace/tenant, whether the current state allows closing, and whether the operation requires additional approval.

In the `SUPPORT_NOTIFICATION_SLACK` module, treat the Slack signature as the ingress authentication layer. Afterward, the server must independently resolve the installation, workspace, actor, resource, and action, then enforce business policy. Never let a valid signature become implicit administrative privilege.

## 1. Request Authentication and Business Authorization Answer Different Questions

Two questions must be answered independently:

- **Authentication / request verification:** Did the request genuinely originate from the configured Slack app, and is the body intact?
- **Authorization:** Is the authenticated actor or business context allowed to perform this action on this resource?

For example, a Slack interaction sends a payload containing user `U123`, channel `C456`, action `close_incident`, and value `INC-9001`. If the signature is valid, the application can trust that Slack sent that exact payload. However, `U123` might just be a regular member who is not on the incident on-call team and lacks permission to close incident `INC-9001`.

| Check | What It Proves | What It Does Not Prove |
|---|---|---|
| Valid Slack request signature | Request was signed with the matching Signing Secret; raw body was unaltered after signing | User has admin privileges or permission to run the business action |
| Fresh request timestamp | Request lies within the accepted time window | Request has never been sent or processed before |
| `team_id` / `enterprise_id` matches installation | Request belongs to a configured installation/workspace | Actor has permissions across every resource in the workspace |
| Granted OAuth scopes | Slack app has capability to call certain API methods | Button clicker is allowed to ask the app to perform the action |
| Actor holds required role in database | Actor has permission under application policy | Slack app holds sufficient OAuth scopes to execute outbound operations |
| Channel is in allowlist | Route is permitted by the application | Message content or business action is always valid |

Do not collapse everything into a single boolean `isValid`. Keep separate steps and outcomes for accurate logging, testing, and error handling.

## 2. What Does the Slack Signature Protect?

For HTTP Request URLs, Slack sends headers such as:

- `X-Slack-Signature`: the HMAC signature of the request.
- `X-Slack-Request-Timestamp`: Unix timestamp used in the signing string.
- `X-Slack-Retry-Num` and `X-Slack-Retry-Reason`: metadata when Slack retries an event, if applicable.

The Signing Secret is generated for the Slack app. The application retrieves the secret from a secret manager or protected configuration, then computes the signature over the raw request body and timestamp. Standard Slack computation:

1. Construct the base string `v0:{timestamp}:{raw_body}`.
2. Compute HMAC-SHA256 using the Signing Secret.
3. Encode the digest as a hexadecimal string.
4. Prepend `v0=` to form the expected signature.
5. Compare against `X-Slack-Signature` in constant time.

The signature protects request integrity and authenticates the source via a shared secret. If an attacker alters `user_id`, `channel_id`, `action_id`, or body content, the signature will no longer match.

However, signatures do not encrypt payloads. Request bodies can still be read by intermediate systems or logs if infrastructure handles them improperly. Using HTTPS, controlling logs, and protecting data remain necessary.

Nor is the Signing Secret a Bot Token. The Signing Secret verifies inbound requests; the Bot Token calls the outbound Slack Web API. App-level tokens govern app-level capabilities such as opening Socket Mode connections. Incoming Webhook URLs are credentials for a specific sending destination. Do not substitute these credential types for one another.

## 3. Verify on the Raw Body Before Parsing or Modifying Data

Signatures are computed over the raw body. If the application parses JSON and re-serializes it, field ordering, whitespace, escaping, or encoding may change and yield a different byte sequence. Therefore, verify the signature before transforming the body.

Safe HTTP workflow:

1. Limit the request body size.
2. Read the raw bytes exactly once.
3. Verify the request timestamp is parseable and within the accepted time window.
4. Compute HMAC from the received raw body and timestamp.
5. Compare signatures using constant-time comparison.
6. Only after verification succeeds, parse the JSON/form payload and read business fields.

Do not log the raw body or full signature when a request fails. Diagnostics can record generic reasons such as `invalid_signature`, `stale_timestamp`, or `malformed_request`, alongside an internal correlation ID.

### Java HMAC Verification Example

The example below uses JDK `Mac` and `MessageDigest`. The Signing Secret is injected from a secret store; never hardcode it in source code.

~~~java
public final class SlackSignatureVerifier {
    private static final String VERSION = "v0";
    private static final Duration MAX_CLOCK_SKEW = Duration.ofMinutes(5);

    private final SecretProvider secretProvider;
    private final Clock clock;

    public SlackSignatureVerifier(
            SecretProvider secretProvider,
            Clock clock) {
        this.secretProvider = secretProvider;
        this.clock = clock;
    }

    public boolean isValid(
            byte[] rawBody,
            String timestampHeader,
            String signatureHeader) {
        if (rawBody == null
                || timestampHeader == null
                || signatureHeader == null) {
            return false;
        }

        final long requestEpochSeconds;
        try {
            requestEpochSeconds = Long.parseLong(timestampHeader);
        } catch (NumberFormatException exception) {
            return false;
        }

        final Instant requestTime;
        try {
            requestTime = Instant.ofEpochSecond(requestEpochSeconds);
        } catch (DateTimeException exception) {
            return false;
        }
        Duration age = Duration.between(requestTime, clock.instant()).abs();

        if (age.compareTo(MAX_CLOCK_SKEW) > 0) {
            return false;
        }

        if (!signatureHeader.startsWith(VERSION + "=")) {
            return false;
        }

        byte[] expected = calculateSignature(
                secretProvider.currentSigningSecret(),
                timestampHeader,
                rawBody);

        byte[] received = signatureHeader.getBytes(StandardCharsets.US_ASCII);
        if (received.length != expected.length) {
            return false;
        }
        return MessageDigest.isEqual(expected, received);
    }

    private byte[] calculateSignature(
            String signingSecret,
            String timestamp,
            byte[] rawBody) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            SecretKeySpec key = new SecretKeySpec(
                    signingSecret.getBytes(StandardCharsets.UTF_8),
                    "HmacSHA256");
            mac.init(key);

            mac.update((VERSION + ":" + timestamp + ":")
                    .getBytes(StandardCharsets.UTF_8));
            byte[] digest = mac.doFinal(rawBody);

            String expected = VERSION + "=" + HexFormat.of().formatHex(digest);
            return expected.getBytes(StandardCharsets.US_ASCII);
        } catch (GeneralSecurityException exception) {
            throw new IllegalStateException(
                    "Could not calculate Slack request signature",
                    exception);
        }
    }
}
~~~

This is a skeleton example; import `Mac`, `SecretKeySpec`, `MessageDigest`, `HexFormat`, `StandardCharsets`, `GeneralSecurityException`, `DateTimeException`, `Clock`, `Duration`, `Instant`, and related types. `HexFormat` was introduced in Java 17. If the project uses an older Java version, replace it with an appropriate hexadecimal encoder.

The five-minute window rejects stale requests per Slack's verification guidelines. Server clocks must be synchronized with NTP. Do not widen the window just to hide clock drift errors.

Constant-time comparison is only meaningful when both values have been normalized to the proper format. This example compares `v0=`-prefixed ASCII strings. Do not use `String.equals()` for signatures. Also bound header lengths to prevent malformed requests from consuming resources.

## 4. Replay Protection: Fresh Timestamps Do Not Replace Idempotency

A validly signed request can be resent within the five-minute window if someone captures the signed request. Timestamps only limit stale replays; they do not prove a request has never been processed.

For Events API, use `event_id` as the deduplication key. For slash commands or interactive callbacks, payloads do not necessarily have an identical `event_id`; choose an idempotency key suited to the interaction type, such as `action_ts` for block actions or a previously server-issued operation ID. Do not use the request timestamp as an idempotency key.

Required mechanisms:

- Database unique constraint on the processing key.
- Retention period for deduplication records matching the retry/replay window and business needs.
- Conditional state transitions so completed actions are not re-executed.
- Separate delivery/outbox records for actions with external side effects.
- Do not store nonces solely in a single pod's memory.

For example, two identical requests arrive at two instances simultaneously. Both pass signature verification. If the application checks only a `ConcurrentHashMap`, each pod has its own map and both may execute the action. A database unique constraint provides a shared safeguard.

A valid signature is not an idempotency key. Replay protection and duplicate-processing protection must be designed separately.

## 5. Resolve the Correct Slack Installation Before Deciding Permissions

An application can be installed across multiple workspaces or Enterprise Grids. Do not read `team_id` from a payload and arbitrarily use it to pick any token in the system.

Resolve the installation from verified information and cross-check against internal configuration:

- `api_app_id` must match the Slack app the endpoint serves.
- `team_id` must map to a persisted installation.
- For Enterprise Grid, verify `enterprise_id` and workspace/organization relationships per the installation model.
- The token must belong to the right installation and Slack app.
- The installation must still be active; revoked tokens or uninstalled installations must be blocked.
- If a payload lacks a field depending on the event type, apply resolution rules specific to that event type; never guess the tenant.

Example resolver:

~~~java
public interface SlackInstallationResolver {
    Optional<SlackInstallation> resolve(
            String apiAppId,
            String enterpriseId,
            String teamId);
}

public record SlackInstallation(
        String installationId,
        String apiAppId,
        String enterpriseId,
        String teamId,
        String tenantId,
        String botUserId,
        Set<String> grantedBotScopes,
        InstallationStatus status) {

    public boolean isActive() {
        return status == InstallationStatus.ACTIVE;
    }
}
~~~

Never use a token taken from a request body, query parameter, or form field to call the Slack API. Inbound requests must not be allowed to choose outbound credentials. Tokens must be fetched from the authenticated installation and stored in a secret store or encrypted credential store.

If `api_app_id` or workspace mapping mismatches, halt before running any business action. Record safe diagnostics and do not try tokens from other workspaces.

## 6. App OAuth Scopes Are Not User Permissions

OAuth scopes describe which API capabilities Slack grants to the Slack app. For instance, `chat:write` allows the app to send messages within granted permissions. That scope does not turn every workspace member into someone authorized to ask the app to send confidential data or close an incident.

There are three distinct permission layers:

| Permission Layer | Example | Where Checked |
|---|---|---|
| Slack app capability | App has `chat:write` or required event-reading scopes | Installation record and Slack API responses |
| Slack workspace context | Bot is in the channel, app is installed in the right workspace | Slack installation, membership, and API |
| Business authorization | Actor is incident commander and allowed to close the specific incident | Application database/authorization service |

For instance, a bot token has `chat:write` and the bot is present in `#incident-ops`. That permits the app to post messages to the channel per Slack-granted capabilities. It does not prove the user clicking the Resolve button has permission to close the incident.

Conversely, if the actor has business permission but the app lacks an OAuth scope or the bot is not in the channel, the outbound operation can still fail. Both conditions are required: the actor is permitted under application policy and the app holds the necessary Slack capabilities.

Do not trust scopes sent by a client or a self-declared field in the payload. Persist granted scopes from the OAuth installation flow and update them through reauthorization workflows. When Slack returns `missing_scope`, treat it as an app capability error; never elevate an actor's permissions to fix it.

## 7. Authenticate the Actor Before Checking Business Permissions

After verifying the signature and resolving the installation, identify the actor from the Slack fields corresponding to the payload type:

- Slash command: `user_id`, `team_id`, `channel_id`.
- Block action: `user.id`, `team.id`, container/message details.
- View submission: `user.id`, `team.id`, view metadata.
- Events API: user/actor resides inside the `event` object depending on event type.
- Shortcut: actor and context reside in the callback payload.

Not every event has a human actor. Some events are generated by the system, bots, or workspace changes. For events without an actor, policy must allow the specific system event type rather than fabricating a user.

Map the Slack user ID to an application identity:

~~~java
public interface ActorDirectory {
    Optional<BusinessActor> findActiveActor(
            String tenantId,
            String slackUserId);
}

public record BusinessActor(
        String actorId,
        String tenantId,
        Set<String> roles,
        boolean active) {
}
~~~

Do not use display names, emails, or usernames supplied by the payload as the primary identifier key. Workspace-scoped Slack user IDs are better suited for mapping; the application must still handle users who are deactivated, leave the workspace, or change account links.

If no active actor is found in the matching tenant, deny the business action. Passive notification events may be allowed to be recorded without an actor, provided policy explicitly defines those cases.

## 8. Check Permissions on the Exact Resource and Action

Checking a generic role alone is insufficient. Someone with the `ON_CALL` role may be allowed to manage incidents for services they own, yet lack permission to alter billing or access another tenant's incidents.

An authorization decision should evaluate at least:

1. Actor: who is making the request?
2. Tenant/workspace: which organization does the actor belong to?
3. Action: what operation is requested?
4. Resource: which object does the action target?
5. Context: resource state, severity, on-call schedule, approval rules.
6. App capability: does the Slack installation have sufficient permissions for the next Slack API step?

Service example:

~~~java
public AuthorizationDecision authorize(
        BusinessActor actor,
        Incident incident,
        IncidentAction action) {

    if (!actor.active()) {
        return AuthorizationDecision.deny("ACTOR_INACTIVE");
    }

    if (!actor.tenantId().equals(incident.tenantId())) {
        return AuthorizationDecision.deny("TENANT_MISMATCH");
    }

    if (!incident.isActionAllowed(action)) {
        return AuthorizationDecision.deny("INVALID_STATE_TRANSITION");
    }

    if (action == IncidentAction.CLOSE
            && !actor.roles().contains("INCIDENT_COMMANDER")) {
        return AuthorizationDecision.deny("ROLE_REQUIRED");
    }

    return AuthorizationDecision.allow();
}
~~~

This is an illustrative example; actual policies should reside in the service/domain layer rather than embedding all rules in controllers. Use resource data loaded from the database under the resolved tenant; do not trust `incident_id`, `tenant_id`, or statuses self-reported by the payload.

Even when an action is invoked from an internal Slack channel, do not infer that anyone posting in that channel is an admin. Channel membership can be an additional condition, but it does not replace business authorization.

## 9. Button, Modal, and Slash Command Payloads Still Contain User-Controlled Data

A valid signature proves Slack sent the callback, but many values inside the callback were originally supplied by the application or user:

- A button's `value` may contain a resource ID or string previously generated by the application.
- A modal's `private_metadata` is data the application placed into the view, yet it must still be revalidated upon submission.
- Slash command `text` is entered by the user.
- `selected_option.value` and input fields can contain user-selected or user-entered values.
- `response_url` and `trigger_id` are capability-sensitive values; never log or broadcast them.

Do not treat `value=admin` or `private_metadata` containing `approved=true` as proof that permission was granted. Users can replay an old payload or submit a valid interaction in a context that is no longer appropriate.

For high-impact actions, use server-side state:

- Persist an operation ID or approval record in the database.
- Buttons carry only a random reference or an ID containing no privileges.
- When the callback arrives, load the operation from the database and verify status, tenant, actor, expiry, and permissions.
- Mark the operation consumed within the same transaction that creates the business command.
- Do not trust an `approved` boolean or role name from the payload.

An unpredictable token/reference reduces resource guessing, yet does not replace authorization. A secret ID is not an access control mechanism.

## 10. Example Safe Block Kit Action Processing Flow

Suppose a Slack message has a Close Incident button. The callback includes the action ID and a reference value pointing to the incident. The processing flow should look like this:

~~~mermaid
sequenceDiagram
    participant Slack
    participant API as Spring callback endpoint
    participant Verifier as Signature verifier
    participant Install as Installation resolver
    participant Auth as Authorization service
    participant DB as Database
    participant Worker as Outbox worker

    Slack->>API: block_actions payload
    API->>Verifier: Verify raw body + timestamp
    Verifier-->>API: Valid signature
    API->>Install: Resolve app + workspace installation
    Install-->>API: Active installation
    API->>DB: Resolve actor and incident reference
    API->>Auth: Authorize actor/action/resource
    Auth-->>API: Allow or deny
    alt Allowed
        API->>DB: Insert idempotent command/outbox
        DB-->>API: Commit
        API-->>Slack: Acknowledge interaction
        Worker->>DB: Claim command
        Worker->>DB: Apply incident transition
    else Denied
        API-->>Slack: Safe denial response
    end
~~~

The controller only orchestrates verification and command creation. The business service executes the transition conditioned on current state to prevent race conditions. If two people click Close simultaneously, only one transaction is allowed to transition the incident from `OPEN` to `CLOSED`; the second request receives an outcome indicating it was already processed or the state is no longer valid.

Do not include sensitive details in error responses shown to unauthorized users. Return a generic message such as "You are not authorized to perform this action" and write detailed reasons to an access-controlled audit log.

## 11. Service Authorization Pattern for Slack Commands

For slash commands, after verifying the signature, parse `team_id`, `user_id`, `channel_id`, `command`, and `text`. `text` is user input, not a trusted instruction.

Example:

~~~java
public CommandResult handleCloseCommand(
        VerifiedSlackRequest request,
        String incidentReference) {

    SlackInstallation installation = installations
            .resolve(request.apiAppId(),
                    request.enterpriseId(),
                    request.teamId())
            .filter(SlackInstallation::isActive)
            .orElseThrow(UnknownInstallationException::new);

    BusinessActor actor = actorDirectory
            .findActiveActor(
                    installation.tenantId(),
                    request.userId())
            .orElseThrow(UnknownActorException::new);

    Incident incident = incidentRepository
            .findByTenantAndReference(
                    installation.tenantId(),
                    incidentReference)
            .orElseThrow(ResourceNotFoundException::new);

    AuthorizationDecision decision = authorizationService.authorize(
            actor,
            incident,
            IncidentAction.CLOSE);

    if (!decision.allowed()) {
        audit.denied(request, incident, decision.reason());
        return CommandResult.denied();
    }

    return commandService.closeIdempotently(
            request.interactionKey(),
            actor.actorId(),
            incident.id());
}
~~~

`VerifiedSlackRequest` should only be constructed after the verifier succeeds; do not allow controllers or business services to construct it from an arbitrary map. `interactionKey` must be built according to the specific payload contract and enforced by a unique constraint. Do not use command text as an idempotency key because a user can legitimately submit two identical requests at different times.

If a slash command triggers a long-running task, return ACK immediately within Slack's required deadline and push work into a queue/outbox. Before the worker executes the task, authorization may need to be rechecked if actor permissions or resource state could change while waiting.

## 12. Slack App Permissions and Application Permissions Must Be Re-Checked at Execution Time

Time may elapse between the callback and when the worker processes it. During that interval:

- The user may be removed from the on-call group.
- The incident may be closed by someone else.
- The workspace may uninstall the app or revoke the token.
- The bot may be removed from the channel.
- Roles or policies may change.
- Approvals may expire.

For critical actions, workers should revalidate mutable conditions before committing side effects. Do not rely solely on an authorization decision made several minutes earlier if the resource could have changed.

However, not every policy requires double-checking. Define which snapshots are acceptable at request receipt time and which conditions must hold at execution time. For instance, permission to view a notification can be decided on receipt; permission to close an incident should recheck incident status inside the executing transaction.

Use transactions and optimistic locking/versioning to avoid two workers applying the same transition concurrently. Authorization and state transitions should be tied to a resource version or suitable update condition.

## 13. Protecting Credentials by Role

Slack credentials have different privileges and lifecycles:

| Credential | Purpose | Protection |
|---|---|---|
| Signing Secret | Verify inbound HTTP requests | Secret manager, restricted reads, rotation |
| Bot/User OAuth Token | Call the Slack Web API | Encrypted at rest, minimal scopes, bound to installation |
| App-level Token | App-level capabilities like Socket Mode | Secret manager, minimal scopes, never sent to clients |
| Incoming Webhook URL | Send messages to a configured channel | Treat as bearer secret, do not log, rotate/revoke if leaked |
| OAuth state | Anti-CSRF in installation flow | Randomly generated, session-bound, single-use |
| `response_url` / `trigger_id` | Respond to interactions or open views within time limits | Never log, never store longer than needed |

Do not store all credentials in a generic `slack_token` column without type, installation, and metadata. You must know which app, workspace, type, scopes, and rotation state each credential belongs to.

Never send credentials down to browser or mobile clients. The backend holds tokens and makes API calls on users' behalf. When logging, completely mask tokens and webhook URLs; do not mask only a portion if the remainder could be usable.

## 14. OAuth Installation Flow Must Also Verify State and Tenant

When a user installs the Slack app, the OAuth callback must be bound to the original installation request:

- Generate a random `state` with sufficient entropy.
- Persist `state` alongside the browser session, initiator, expected tenant, and expiration time.
- Compare `state` when the callback returns and mark it used to prevent replays.
- Verify that the returned `api_app_id`, team/enterprise, and installation match the request.
- Persist tokens and scopes bound to the right installation.
- Do not let the callback select an arbitrary tenant via an unverified query parameter.
- Handle reinstallation or scope changes with versions/updated timestamps and auditing.

If a user has permission to install the app into workspace A but lacks permission to connect workspace B to another tenant, the OAuth callback must not automatically assign the token to tenant B merely because `team_id` appears in the response. Enforce a workspace-to-tenant linking policy and verify the user performing the installation.

OAuth `state` protects the OAuth flow against CSRF; it does not replace Slack request signatures for subsequent Events API or interaction requests.

## 15. Distinguishing Signature Errors, Installation Errors, Scope Errors, and Business Authorization Errors

Do not return a generic Forbidden message for every case. Different error classes require different handling:

| Error | Examples | Action |
|---|---|---|
| Request verification | `invalid_signature`, `stale_timestamp` | Reject before parsing/business dispatch; investigate configuration or forged requests |
| Installation | `unknown_app`, `workspace_not_installed`, `installation_revoked` | Do not pick a token; require reinstallation/reauthorization |
| OAuth capability | `missing_scope`, bot not in channel | Adjust scopes/membership and reauthorize |
| Actor identity | `unknown_actor`, `actor_inactive` | Deny action; update account linkage if appropriate |
| Business authorization | `ROLE_REQUIRED`, `TENANT_MISMATCH` | Deny action and audit |
| Resource/state | `RESOURCE_NOT_FOUND`, `INVALID_STATE_TRANSITION` | Do not apply transition; inform safe status |
| Duplicate/replay | `ALREADY_ACCEPTED`, `ALREADY_PROCESSED` | ACK/return previous outcome without re-running side effects |

Do not retry signature, role, or tenant mismatch errors as network failures. Do not conflate business authorization failures with `missing_scope`; Slack scopes are app permissions, whereas business roles are actor permissions.

## 16. Audit Logs Must Record Both Allow and Deny Decisions

For business-impacting actions, audit records should answer:

- Who requested the action?
- Which Slack app/installation/workspace did the request belong to?
- What were the action and resource?
- What was the allow/deny decision and policy reason?
- What were the before/after resource versions?
- Which request/event/interaction ID is linked to the decision?
- What was the timestamp, correlation ID, and executing worker?

Do not store raw Signing Secrets, tokens, webhook URLs, or full payloads. Actor IDs and resource IDs may also be sensitive data under organizational policies; apply suitable access controls and retention.

Record example:

~~~json
{
  "decisionId": "authz-01JQ8N4M",
  "apiAppId": "A0123456789",
  "installationId": "inst-ops-prod",
  "teamId": "T0123456789",
  "actorId": "user-482",
  "action": "INCIDENT_CLOSE",
  "resourceType": "INCIDENT",
  "resourceId": "inc-9001",
  "decision": "DENY",
  "reasonCode": "ROLE_REQUIRED",
  "correlationId": "evt-01JQ8N4M",
  "decidedAt": "2026-12-13T10:20:00Z"
}
~~~

This record is illustrative internal audit data, not a Slack payload. Record stable reason codes and sanitized summaries. Do not place message contents, secrets, or unnecessary details into audits.

Auditing both allows and denies helps detect app abuse, incorrect role mappings, or users repeatedly attempting unauthorized actions. Ensure audit logs are append-only or have appropriate tamper/deletion controls.

## 17. Preventing Confused Deputy and Channel/Tenant Injection

Slack apps often hold broader permissions than any individual user. If the backend uses a bot token to execute every request without checking the actor, the app can become a confused deputy: a user abuses the app's permissions to access or modify data they are not authorized for.

Risk reduction principles:

- Resolve the tenant from the stored installation, never from user-supplied tenant IDs.
- Resolve resources by both tenant ID and resource reference.
- Send only to channels within configured routes/allowlists.
- Do not let callbacks pass arbitrary channel IDs and have the backend post sensitive data there.
- Do not use bot privileges to read data exceeding the actor's policy.
- For administrative commands, check roles and approvals server-side.
- Separate service accounts/bot tokens by environment and workspace when blast radius reduction is needed.

For instance, a user alters `channel_id` in an unpermitted input, causing the app to post customer reports to another channel. Even though the callback payload was signed by Slack, if that field originates from user-controlled input or was rendered from untrusted data, the backend must still validate the destination.

Channel allowlists should use logical keys such as `INCIDENT_ALERTS_PROD` that resolve to an admin-configured channel ID for the installation. Never use a client-sent raw channel ID as the sole routing determinant.

## 18. Testing Authentication and Authorization Independently

Do not test only valid signatures and HTTP 200 responses. Separate unit tests for the signature verifier, installation resolver, and authorization policy, then integration-test the full flow.

| Scenario | Expected Result |
|---|---|
| Valid signature, timestamp within window | Request passes verification layer |
| Body altered after signing | Invalid signature |
| Timestamp too old or too far in future | Request rejected |
| Malformed signature or missing header | Rejected safely |
| Valid signature, but `api_app_id` does not belong to endpoint | Installation rejected |
| `team_id` does not map to installation | Does not fetch another workspace's token |
| Revoked installation | No Slack API call executed |
| App lacks OAuth scope | Logs capability error, does not elevate business role |
| Actor not in directory | Denies action requiring an actor |
| Actor inactive or outside tenant | Denies action |
| Actor has role, but resource belongs to another tenant | Denies with tenant mismatch |
| Actor has permission, but resource is already closed | Does not repeat state transition |
| Tampered button value or reference to another resource | Loads resource server-side and rechecks permissions |
| Two callbacks for same action arrive concurrently | Unique idempotency key creates only one command |
| Valid request replayed within timestamp window | Deduplication/state guard prevents duplicate side effects |
| Bot has `chat:write`, but actor lacks business permission | Does not send sensitive message/action |
| Actor permitted, but bot lacks scope or is not in channel | Business allow, yet outbound delivery reports capability/destination error |
| OAuth callback has wrong or already-used state | Callback rejected |
| Audit log records decision | Contains no Signing Secret, token, or webhook URL |

Use a fake clock to test the timestamp window. Use separate test secrets and fixed raw bodies to test HMAC. Use a real database or Testcontainers for unique constraints and race conditions. Never use a production Signing Secret in unit tests.

## 19. Pre-Deployment Checklist

- [ ] Verified Slack signatures on the raw body before parsing or processing.
- [ ] Checked `X-Slack-Request-Timestamp` and bounded clock skew.
- [ ] Used HMAC-SHA256 and constant-time comparison.
- [ ] Synchronized server clocks and protected the Signing Secret.
- [ ] Understood that a valid signature only authenticates the request, never granting business permissions.
- [ ] Resolved `api_app_id`, `team_id`, and `enterprise_id` against persisted installations.
- [ ] Retrieved tokens solely from the matching installation, never from payloads.
- [ ] Distinguished Signing Secret, Bot/User Tokens, App-level Tokens, and Webhook URLs.
- [ ] Checked OAuth scopes as app capabilities.
- [ ] Resolved actors via Slack user ID and internal directory.
- [ ] Checked tenant, role, resource, action, and domain state.
- [ ] Never trusted `value`, slash command text, channel IDs, or metadata as proof of authorization.
- [ ] Used idempotency keys and state transition guards against replays.
- [ ] Revalidated critical conditions when workers execute delayed actions.
- [ ] Protected OAuth `state` and bound installations to tenants.
- [ ] Logged allow/deny audits without leaking secrets or sensitive payloads.
- [ ] Independently tested signature, installation, scope, actor, and business authorization.

A valid signature answers "Did this request come from Slack and remain intact?". Authorization answers "Is this actor allowed to perform this action on this resource within this tenant?". Keeping these two questions distinct, resolving installations and actors from verified data, and enforcing permissions server-side prevents the Slack app from becoming a bypass around business policy.

## Slack Reference Documentation

- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack API authentication](https://docs.slack.dev/authentication/)
