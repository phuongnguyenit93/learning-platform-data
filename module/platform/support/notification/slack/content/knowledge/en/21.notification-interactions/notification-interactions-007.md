# Verifying Actor Permissions Before Modifying Business Data

A Block Kit button such as **Close ticket**, **Approve refund**, or **Mark incident as Resolved** can trigger a critical change in the system. The fact that a user can see and click a button does not prove they are authorized to perform that operation. The application must verify the request truly came from Slack, identify the right person and workspace, and then check permissions on the current business record before updating the database.

This lesson belongs to the **Notification Interactions** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery failures, and testing. The focus here is securing operations triggered from Slack, distinguishing request origin authentication from actor authorization, checking per-resource permissions, and preventing cross-workspace, stale-state, or replayed operations.

After this lesson, you will be able to:

- Verify Slack signatures using the Signing Secret before parsing interaction payloads.
- Distinguish request authenticity/integrity from the acting user's business permissions.
- Map `api_app_id`, workspace or enterprise, and `user.id` to an installation, tenant, and internal account.
- Treat `action_id`, `value`, `private_metadata`, channel, and resource IDs as untrusted inputs requiring validation.
- Enforce object-level authorization and validate state transitions inside a transaction.
- Prevent double clicks, replays, and race conditions using idempotency and optimistic locking.
- Acknowledge interactions within Slack's time limit while ensuring commands are durably persisted.
- Integrate a secure flow into Spring Boot and test rejection cases.

## 1. Clicking a button is not permission to modify data

Suppose a bot posts a message to `#support` with a **Close ticket** button. An employee sees the message and clicks the button. Slack sends an interaction payload to the application's Request URL. The payload identifies who clicked, the workspace, the button's location, and the triggered action.

The application must never immediately extract `ticket_id` from `value` and set `status='CLOSED'`. It must verify in order:

1. The request is signed with the right Slack app's Signing Secret and is not too old.
2. `api_app_id` belongs to the app handled by the endpoint.
3. The workspace or enterprise in the payload matches a stored installation.
4. `user.id` maps to a valid actor in that tenant.
5. `action_id` is an operation permitted by the application.
6. The ticket exists in the right tenant and is still in a state that allows closing.
7. The actor has permission to close that ticket per role, assignment, or business policy.
8. The record is updated atomically, without being modified by another operation during validation.

Only when all required conditions hold does the application perform the mutation. If any step fails, do not modify business data.

## 2. Distinguishing request authentication from actor authorization

There are two distinct questions:

| Check | Question | Mechanism |
|---|---|---|
| Request authentication (authentication of origin) | Was the request genuinely sent by Slack and unmodified in transit? | `X-Slack-Signature`, `X-Slack-Request-Timestamp`, and Signing Secret |
| Business authorization | Which user is acting, and are they authorized for this record and action? | `user.id`, workspace/enterprise, internal account, roles, assignment, policy, and data state |

A valid signature only proves the request matches the signature Slack generated. It does not prove the clicker is an administrator, ticket owner, or on-call responder. A regular employee can produce a valid interaction simply by clicking a button they happen to see.

Similarly, verifying a user ID belongs to a workspace does not mean that person can modify every ticket in the workspace. You must enforce object-level authorization for each resource and each action.

Never use legacy verification tokens instead of the Signing Secret. Slack recommends verifying requests using HMAC signatures; the `token` field in some payloads is a deprecated verification token mechanism.

## 3. Secure interaction processing flow

A Block Kit request passes through the following layers:

```text
Slack interaction POST
          |
          v
Read raw request body + headers
          |
          v
Verify timestamp and HMAC signature
          |
          v
Parse form field `payload` as JSON
          |
          v
Validate app + installation context
          |
          v
Resolve actor from workspace + user ID
          |
          v
Allowlist action and parse target reference
          |
          v
Load resource in the same tenant
          |
          v
Authorize actor + check current state
          |
          v
Commit business mutation atomically
          |
          v
ACK Slack / show result
```

Signature verification steps must occur before parsing or trusting the payload. Authorization steps must occur before mutation. For long-running operations, you can persist a durable command and acknowledge; the worker re-verifies permissions and state right before updating.

## 4. Verifying the Slack Signing Secret on the raw request body

Slack sends `X-Slack-Signature` and `X-Slack-Request-Timestamp` in HTTP headers. The signature is generated from the string:

```text
v0:{timestamp}:{raw_request_body}
```

Slack then computes HMAC-SHA256 using the app's Signing Secret and prepends `v0=` to the hex digest string. The application must recompute the signature from the exact raw body received and compare it against the header. Do not deserialize JSON, decode form data, reorder parameters, normalize whitespace, or convert newlines before computing the signature.

Slack recommends rejecting requests whose timestamp differs by more than five minutes from the server clock to reduce replay risk. Compare signatures using a constant-time function such as `MessageDigest.isEqual`, never standard string comparison that may short-circuit on differing bytes.

Java 17 verifier example:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackRequestVerifier {
    private static final long MAX_CLOCK_SKEW_SECONDS = 5 * 60;
    private final byte[] signingSecret;
    private final Clock clock;

    public SlackRequestVerifier(String signingSecret, Clock clock) {
        if (signingSecret == null || signingSecret.isBlank()) {
            throw new IllegalArgumentException("Slack signing secret is required");
        }
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(
            byte[] rawBody,
            String timestampHeader,
            String signatureHeader) {

        if (rawBody == null || timestampHeader == null || signatureHeader == null) {
            return false;
        }

        final long requestTimestamp;
        try {
            requestTimestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException invalidTimestamp) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (requestTimestamp < now - MAX_CLOCK_SKEW_SECONDS
                || requestTimestamp > now + MAX_CLOCK_SKEW_SECONDS) {
            return false;
        }

        try {
            byte[] prefix = ("v0:" + timestampHeader + ":")
                    .getBytes(StandardCharsets.US_ASCII);
            byte[] baseString = new byte[prefix.length + rawBody.length];
            System.arraycopy(prefix, 0, baseString, 0, prefix.length);
            System.arraycopy(rawBody, 0, baseString, prefix.length, rawBody.length);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(baseString);

            String expected = "v0=" + HexFormat.of().formatHex(digest);
            byte[] expectedBytes = expected.getBytes(StandardCharsets.US_ASCII);
            byte[] receivedBytes = signatureHeader.getBytes(StandardCharsets.US_ASCII);
            if (receivedBytes.length != expectedBytes.length) {
                return false;
            }
            return MessageDigest.isEqual(expectedBytes, receivedBytes);
        } catch (Exception cryptoFailure) {
            throw new IllegalStateException(
                    "Could not verify Slack request signature", cryptoFailure);
        }
    }
}
```

The Signing Secret must be loaded from a secret manager or environment variable, never committed to source code. `Clock` is injected to test timestamps without relying on the real clock. The snippet assumes UTF-8 request bodies per Slack; enforce a body size limit before reading the entire payload so oversized requests do not exhaust memory.

`MessageDigest.isEqual` is an appropriate constant-time byte comparison for digests. Never write raw bodies or signatures to production logs because payloads can contain `response_url`, `trigger_id`, and user data.

## 5. Reading the payload after verifying the signature

The Interaction Request URL receives an HTTP POST formatted as `application/x-www-form-urlencoded`. The body contains a `payload` field whose value is JSON. Therefore, the right order is:

1. Read the raw body bytes intact.
2. Verify the signature against those exact bytes.
3. Decode the form body.
4. Extract the `payload` value and parse JSON.
5. Check the payload type such as `block_actions`, `view_submission`, or `view_closed`.

Do not use `@RequestBody SomeDto` to deserialize directly before the verifier receives the raw body. Once the framework consumes the body and re-serializes a DTO, the signed string may no longer match the original.

Example helper for extracting form parameters after verification:

```java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

public final class SlackFormParser {
    private SlackFormParser() {}

    public static Map<String, String> parse(String rawBody) {
        Map<String, String> values = new HashMap<>();
        for (String pair : rawBody.split("&")) {
            int separator = pair.indexOf('=');
            String rawKey = separator < 0 ? pair : pair.substring(0, separator);
            String rawValue = separator < 0 ? "" : pair.substring(separator + 1);
            String key = URLDecoder.decode(rawKey, StandardCharsets.UTF_8);
            String value = URLDecoder.decode(rawValue, StandardCharsets.UTF_8);
            if (values.putIfAbsent(key, value) != null) {
                throw new IllegalArgumentException("Duplicate form field: " + key);
            }
        }
        return values;
    }
}
```

For interactivity payloads, take `form.get("payload")` and parse JSON with Jackson. If the application receives slash commands at another endpoint, slash command payloads consist of individual form fields such as `team_id`, `user_id`, and `command`, not the Block Kit JSON `payload` structure. Each endpoint needs its own parser, yet all must verify the signature on the raw body first.

## 6. Checking app, workspace, and enterprise installation

Once the signature is valid, verify the request belongs to the right app and installation:

- `api_app_id` must match the app ID configured for the endpoint.
- `team.id` identifies the workspace where the user interacted if present in the payload.
- `enterprise.id` provides Enterprise Grid context when present.
- `user.id` is the Slack user who performed the interaction.
- `channel.id`, `container`, or `view` provides the interaction location depending on payload type.

In some org-installed contexts, `team` may be `null`. In that case, do not pick a workspace from a default value. Resolve the installation using `enterprise.id` together with server-stored resource context. If a single tenant/workspace cannot be uniquely identified, reject the operation and require an explicit context.

Context mapping example:

```java
public record SlackInstallationContext(
        String apiAppId,
        String workspaceId,
        String enterpriseId,
        String botTokenReference) {
}

public record SlackActor(
        String workspaceId,
        String slackUserId,
        String internalUserId) {
}
```

`botTokenReference` is only a secret lookup key, never a token to return in payloads or logs. The token is retrieved from the installation store by workspace after the context is verified.

Never use `team_domain`, `team_name`, `user_name`, or display email as security identifiers. Those values can change or lack uniqueness. Use Slack IDs combined with stored installations. With Slack Connect, an acting user may come from another organization; verify that the actor has an authorized account/role in the business tenant rather than inferring permission just because they can see a shared channel.

## 7. Resolving the actor and checking permissions in the business system

After identifying the workspace, map `(workspace_id, slack_user_id)` to an internal account. Accounts can be deactivated, leave a team, or lose roles after a message was sent. Therefore, never cache permissions at button render time and reuse them when the user clicks.

Authorization must check both the action and the object. For example:

| Action | Actor condition | Resource condition |
|---|---|---|
| `ticket.close` | Has ticket-handling permission or is the valid assignee | Ticket belongs to workspace, is unclosed, and allows transition to Closed |
| `ticket.reassign` | Has dispatcher or supervisor role | New assignee belongs to a valid queue/workspace |
| `refund.approve` | Has approval permission and is within limit | Refund belongs to tenant and is still in Pending state |
| `incident.resolve` | Is current on-call or incident commander | Incident matches workspace and not yet resolved by someone else |
| `deployment.rollback` | Has release/operations permission per policy | Deployment belongs to a service the actor owns and version is current |

Buttons should only be shown to users expected to have permission for better UX. However, hiding buttons does not replace server-side checks. Messages can persist long after roles change; users may click an old button or replay a saved payload.

When an actor lacks permission, never leak sensitive resource details. If a ticket does not belong to the actor's workspace, return a generic message such as "You cannot perform this action" instead of confirming the ticket exists in another tenant.

## 8. Never trust `action_id`, `value`, or `private_metadata` as authorization

`action_id` identifies the interactive component created by the application. Use an allowlist to map action IDs to known handlers:

```java
switch (action.actionId()) {
    case "ticket_close" -> ticketActionHandler.close(...);
    case "ticket_reassign" -> ticketActionHandler.reassign(...);
    case "incident_acknowledge" -> incidentActionHandler.acknowledge(...);
    default -> throw new UnsupportedInteractionException();
}
```

Never use reflection to invoke methods from arbitrary `action_id` strings. Never concatenate `action_id` directly into SQL, class names, or URLs.

`value` is data placed by the app in an interactive component and sent back in the payload. This value can carry a resource reference or user-selected option, but it is not authorization proof. For example, `value="ticket:SUP-2041"` only helps the server locate the ticket; the server must still load the ticket from the database and verify tenant, owner, role, and state.

Avoid putting authoritative decision data in `value`, such as:

- `is_admin=true`.
- `approved_by=U123`.
- `amount=500000000` without reloading the refund amount from the database.
- `workspace_id` or `channel_id` that a client could echo back unchecked.
- `skip_authorization=true` or any policy-bypass flag.

`private_metadata` in modals is also neither a secret area nor authorization proof. It can hold an opaque server-side reference; upon receipt, look up that reference in the database and verify actor, workspace, expiration, and state. Never embed tokens, admin rights, or sensitive data into metadata.

`view.hash` helps control updating the right version of a view in Slack; it does not replace optimistic locking on business records. `trigger_id` is only a short-lived code for opening modals; it does not prove the actor is authorized to approve a transaction.

## 9. Verifying message and resource context

If a button lives on a channel message, the payload may contain `channel`, `message`, `container`, and `user`. Never rely solely on channel ID to identify the resource. The message may have been updated, moved in context, or created by an older app version.

A safe approach is saving a server-side mapping when creating the message:

```text
slack_message_reference
  workspace_id
  channel_id
  message_ts
  resource_type
  resource_id
  allowed_action_set
  created_by_app_id
  expires_at
```

When receiving an action, use `(workspace_id, channel_id, message_ts)` or an opaque reference to look up the mapping. Then verify:

- The mapping belongs to the right app installation.
- The resource still exists in the same workspace/tenant.
- `action_id` is in the message's `allowed_action_set`.
- The message reference is not expired or revoked.
- The current actor has permission on the resource at the time of the operation.

If the payload comes from a modal, `view.id`, `callback_id`, and `private_metadata` help identify the view/flow. You still must verify the user and workspace against the installation. `state.values` holds input entered in input blocks; validate types, ranges, and business constraints just like any other form.

## 10. Checking state transitions inside the same transaction

Even when the actor is authorized, the resource state may have changed since the bot posted the message. For example, two people click **Approve** on a refund at the same time. If both requests merely read `PENDING` state and then update independently, the system could execute the same action twice.

Verify the state transition and write the mutation within the same database transaction. Use optimistic locking or a conditional update statement:

```sql
UPDATE support_ticket
SET status = 'CLOSED',
    closed_by = :actor_id,
    closed_at = now(),
    version = version + 1
WHERE id = :ticket_id
  AND workspace_id = :workspace_id
  AND status IN ('OPEN', 'WAITING_FOR_CUSTOMER')
  AND version = :expected_version;
```

If the updated row count is 0, the state changed, the version is stale, or the ticket does not belong to the tenant. Never run a second `UPDATE` stripping away the conditions just to "force completion." Reload and return an appropriate conflict result.

With JPA, you can use `@Version`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class SupportTicket {
    @Id
    private String id;

    private String workspaceId;
    private String assigneeUserId;
    private String status;
    private String closedBy;

    @Version
    private long version;

    public void close(String actorId) {
        if (!"OPEN".equals(status)
                && !"WAITING_FOR_CUSTOMER".equals(status)) {
            throw new IllegalStateException("Ticket cannot be closed from current state");
        }
        this.status = "CLOSED";
        this.closedBy = actorId;
    }
}
```

The repository must load the entity by both resource ID and workspace ID. When the transaction commits, JPA checks the version; if another request already updated it, the current transaction receives an optimistic locking exception and does not overwrite the newer change.

A policy can check permissions by role and relationship to the ticket:

```java
import org.springframework.stereotype.Component;
import org.springframework.security.access.AccessDeniedException;

@Component
public class TicketAuthorization {
    private final RoleRepository roles;

    public TicketAuthorization(RoleRepository roles) {
        this.roles = roles;
    }

    public void requireCanClose(SlackActor actor, SupportTicket ticket) {
        if (!actor.workspaceId().equals(ticket.getWorkspaceId())) {
            throw new ResourceNotFoundException();
        }

        boolean supervisor = roles.hasPermission(
                actor.workspaceId(), actor.internalUserId(), "ticket.close.any");
        boolean assignee = actor.internalUserId().equals(ticket.getAssigneeUserId());

        if (!supervisor && !assignee) {
            throw new AccessDeniedException("Not allowed to close this ticket");
        }
    }
}
```

`RoleRepository.hasPermission` must read permissions from an authoritative internal store within the same tenant. If business rules dictate that an assignee can only close tickets in certain queues or statuses, add those conditions to the policy; never infer permission from the actor being able to view the channel containing the message.

## 11. Enforcing authorization in the service layer

The controller only verifies signatures, parses payloads, and builds actor context. The business service is where permissions are checked and data is updated. That way, actions from Slack, REST APIs, or other UIs share the same policy.

Example service for closing a ticket:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TicketActionService {
    private final TicketRepository tickets;
    private final TicketAuthorization authorization;

    public TicketActionService(
            TicketRepository tickets,
            TicketAuthorization authorization) {
        this.tickets = tickets;
        this.authorization = authorization;
    }

    @Transactional
    public void closeTicket(
            SlackActor actor,
            String ticketId,
            long expectedVersion) {

        SupportTicket ticket = tickets
                .findByIdAndWorkspaceId(ticketId, actor.workspaceId())
                .orElseThrow(ResourceNotFoundException::new);

        authorization.requireCanClose(actor, ticket);

        if (ticket.getVersion() != expectedVersion) {
            throw new StaleInteractionException();
        }

        ticket.close(actor.internalUserId());
    }
}
```

`TicketAuthorization.requireCanClose` should read roles/assignments from an authoritative data source and throw an error if the actor is invalid. Never take roles from `value`, `private_metadata`, display names, or button text. `expectedVersion` detects stale messages; the entity's state transition must still check the current state.

Never call the Slack Web API, payment systems, or external services while a database transaction holds locks. If an operation needs external side effects, commit a command/outbox record in the same transaction, then let a worker execute the side effect with idempotency and reconciliation.

## 12. Idempotency and preventing replayed operations

Slack signatures include a timestamp and time window to reduce replay, but they do not replace idempotency. A valid request can be resent within the allowed window; users can also double-click or click an old message again.

Combine multiple layers:

1. Compute a fingerprint from the raw body or an interaction request identifier to detect identical re-deliveries of the same payload.
2. Persist the request fingerprint with a unique constraint per app/workspace so the same payload is never processed twice.
3. For block actions, `action_ts` combined with `api_app_id`, workspace, user, and action ID can help identify a click event.
4. Build a business command idempotency key from resource, action, and source version/state.
5. Use conditional updates or optimistic locking so a second click cannot re-run an already completed state transition.

Example inbox table:

```sql
CREATE TABLE slack_interaction_inbox (
    id                  UUID PRIMARY KEY,
    app_id              VARCHAR(32) NOT NULL,
    installation_key    VARCHAR(120) NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    action_key          VARCHAR(160),
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    status              VARCHAR(16) NOT NULL DEFAULT 'RECEIVED',
    CONSTRAINT uq_slack_interaction_request
        UNIQUE (app_id, installation_key, request_fingerprint)
);
```

The fingerprint can be a SHA-256 hash of the raw body; it is only for identifying identical requests, not an authentication signature. If the exact same payload arrives again, return an appropriate acknowledgment without running the mutation a second time. `action_ts` can help identify a click in `block_actions` payloads; for other payload types, choose appropriate identifiers and always enforce business idempotency at the database layer.

Never use the timestamp header as the sole idempotency key: multiple distinct interactions can occur in the same second, and the same request can be replayed with the same timestamp. Also do not rely solely on disabling buttons after click; clients may not update in time or a user may click from another message.

## 13. Acknowledging within 3 seconds and asynchronous processing

Slack requires apps to return HTTP 200 to acknowledge a valid interaction within 3 seconds. `trigger_id` used to open modals also expires after 3 seconds and is single-use. Therefore, handlers should never wait on long workflows, multi-service queries, or potentially slow external API calls.

There are two approaches:

| Approach | When appropriate | Flow |
|---|---|---|
| Short synchronous processing | Fast database mutation guaranteed to finish within ACK deadline | Verify → authorize → transaction mutation → return HTTP 200 |
| Persist command then background process | Requires multiple steps, external service calls, or may exceed 3 seconds | Verify → validate context → persist inbox command → ACK 200 → worker re-authorizes → mutation |

In asynchronous mode, acknowledge only after the command has been durably persisted. Never return HTTP 200 and then try to enqueue the command; if enqueueing fails, the user's action was ACKed while the system has no job to run.

The worker must re-verify permissions right before mutation. Between request receipt and worker execution, the user may have had their role revoked, the ticket may have been closed by someone else, or the workspace installation may have been deactivated. Context verified at intake does not freeze future business permissions.

If the actor is unauthorized, the request is still a valid interaction from Slack. ACK on time and show an appropriate denial notice, such as a response body/ephemeral response depending on interaction type. Do not return a timeout error just because the user lacks permission; that is a business outcome that needs clear explanation.

## 14. Handling `response_url` and `trigger_id` as sensitive capabilities

Some interaction payloads include `response_url`, which can be used to send response messages back to the interaction location. Slack allows using this URL up to five times within 30 minutes; this response path can bypass normal channel posting permissions because it is tied to the original interaction.

Thus, `response_url` is a bearer capability: whoever holds the URL can exercise the response capability it represents within its limits. Never log the URL, send it to analytics, return it to another frontend, or store it longer than needed. If needed asynchronously, encrypt it at rest with a short TTL; or use the Slack Web API with an installation-stored token to send results.

`trigger_id` is likewise a short-lived, single-use value for opening modals. It is not user identity and does not prove business permissions. Never store or reuse a trigger ID like a session token.

## 15. Spring Boot controller pattern

The controller example below shows the order: read raw body, verify signature, parse form, parse interaction payload, verify app ID, then delegate to a service. DTOs and `InteractionCommandService` are illustrative application types.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SlackInteractionController {
    private final SlackRequestVerifier verifier;
    private final ObjectMapper objectMapper;
    private final InteractionCommandFactory commandFactory;
    private final InteractionCommandService commands;
    private final String expectedAppId;

    public SlackInteractionController(
            SlackRequestVerifier verifier,
            ObjectMapper objectMapper,
            InteractionCommandFactory commandFactory,
            InteractionCommandService commands,
            SlackAppProperties properties) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.commandFactory = commandFactory;
        this.commands = commands;
        this.expectedAppId = properties.appId();
    }

    @PostMapping(
            path = "/slack/interactions",
            consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> receive(HttpServletRequest request)
            throws IOException {

        byte[] rawBody = request.getInputStream().readNBytes(256 * 1024 + 1);
        if (rawBody.length > 256 * 1024) {
            return ResponseEntity.status(413).build();
        }

        String timestamp = request.getHeader("X-Slack-Request-Timestamp");
        String signature = request.getHeader("X-Slack-Signature");
        if (!verifier.isValid(rawBody, timestamp, signature)) {
            return ResponseEntity.status(401).build();
        }

        String rawText = new String(rawBody, StandardCharsets.UTF_8);
        Map<String, String> form = SlackFormParser.parse(rawText);
        String payloadJson = form.get("payload");
        if (payloadJson == null || payloadJson.isBlank()) {
            return ResponseEntity.badRequest().build();
        }

        SlackInteractionPayload payload = objectMapper.readValue(
                payloadJson, SlackInteractionPayload.class);

        if (!expectedAppId.equals(payload.apiAppId())) {
            return ResponseEntity.status(403).build();
        }

        // Map to an allowlisted command; do not persist the full Slack payload.
        // The worker performs final authorization and state checks before mutation.
        CapturedInteraction command = commandFactory.fromVerifiedPayload(payload);
        commands.acceptVerifiedPayload(command, fingerprint(rawBody));

        return ResponseEntity.ok().build();
    }

    private String fingerprint(byte[] rawBody) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(rawBody);
            return java.util.HexFormat.of().formatHex(digest);
        } catch (java.security.NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable", impossible);
        }
    }
}
```

This is an implementation skeleton for the asynchronous flow: `acceptVerifiedPayload` must durably persist the inbox command inside a transaction before the controller returns HTTP 200. The worker must not treat a verified payload as an authorized command; it still must resolve installation, actor, resource, and policy before modifying data.

In production, enforce body limits at the reverse proxy and servlet container layers, validate Content-Type, handle parse errors, and return safe responses. `readNBytes` in the example also caps bytes read into application memory. `acceptVerifiedPayload` should resolve a stable installation key and persist only allowlisted fields needed for the command plus fingerprint; do not store the raw body, `response_url`, or `trigger_id` by default. If the request is valid yet the actor lacks permission, the worker saves a `DENIED` outcome and sends an appropriate response. If the fingerprint already exists, do not enqueue the mutation twice.

`InteractionCommandFactory` extracts only necessary fields such as app ID, workspace/enterprise reference, user ID, action ID, resource reference, expected version, and action timestamp. It does not copy `response_url`, `trigger_id`, tokens, or the entire JSON payload into the inbox.

## 16. Permission check and mutation pattern

Example worker handling a command:

```java
public void handle(CapturedInteraction interaction) {
    SlackInstallationContext installation = installations.resolve(
            interaction.apiAppId(),
            interaction.teamId(),
            interaction.enterpriseId(),
            interaction.resourceContext());

    SlackActor actor = actors.resolve(
            installation.workspaceId(), interaction.userId());

    switch (interaction.actionId()) {
        case "ticket_close" -> ticketActions.closeTicket(
                actor,
                interaction.ticketReference(),
                interaction.expectedVersion());
        case "refund_approve" -> refundActions.approve(
                actor,
                interaction.refundReference(),
                interaction.expectedVersion());
        default -> throw new UnsupportedInteractionException();
    }
}
```

`CapturedInteraction` contains only parsed, length-bounded values; references must still be looked up in the database. `installation.resolve` must not accept a client-sent workspace if it does not match a stored installation. Each business service executes its own authorization and mutation inside a transaction. No single generic `isAdmin` function suffices as a substitute for per-resource permissions.

## 17. Common security mistakes

**Checking only the signature and updating data.** A signature authenticates the request origin, not the actor's permissions. Always verify roles and permissions on the resource.

**Trusting the button's `value`.** `value` is an input identifying a target or choice; always reload the resource and verify tenant, state, and permissions.

**Using username or email as identity.** Use `team.id`/`enterprise.id` and `user.id`, then map to a verified internal account.

**Assuming a hidden button cannot be invoked.** Old messages can still be interacted with; the server must check permissions at action time.

**Checking roles only at the workspace level.** A user may hold a general role yet lack permission on a specific ticket, refund, or incident. Enforce object-level authorization.

**Omitting tenant checks.** Always load resources by both ID and workspace/tenant; never allow cross-workspace access to an ID via a button.

**Skipping current-state validation.** A closed ticket or already-approved refund must not be re-executed just because an old button still exists.

**Failing to prevent double clicks or replays.** Use request fingerprints, business idempotency keys, unique constraints, and optimistic locking.

**Parsing the body before verifying.** Decoding/re-serializing can alter the raw body and break verification. Verify first, parse later.

**Logging full payloads.** Payloads can contain `response_url`, `trigger_id`, and user data. Log only sanitized IDs, action ID, and policy outcomes.

**ACKing before saving the command.** If queueing fails after returning 200, the action can be lost. Persist durably before ACKing in async flows.

## 18. Testing authorization and interactions

Unit tests should focus on the verifier, context resolver, authorization policies, and business services. Integration tests should use a database to verify transactions, unique constraints, and optimistic locking.

| Scenario | Expected result |
|---|---|
| Valid signature, fresh timestamp | Payload proceeds to processing |
| Invalid signature or tampered body | HTTP 401, not parsed or enqueued |
| Timestamp skewed over 5 minutes | Request rejected |
| Missing signature/timestamp headers | Request rejected |
| Wrong `api_app_id` | Command not processed |
| `team.id` not in installation | Context rejected |
| Org-installed payload missing `team` and enterprise context unresolved | Fail closed, no mutation |
| User cannot be mapped in tenant | Actor rejected |
| User deactivated or role revoked | Operation denied |
| Valid actor lacking permission on ticket | Ticket not updated |
| Ticket belongs to another workspace | Resource neither disclosed nor modified |
| `action_id` not in allowlist | Action rejected |
| `value` has fake or invalid ticket ID | No valid resource found; no mutation |
| `private_metadata` is stale | Expired or actor-mismatched reference rejected |
| Two requests with same fingerprint | Only one command processed |
| Two actors approve the same refund simultaneously | Only one state transition succeeds |
| Version changed | Conflict/stale action returned, no overwrite |
| Command saved, then worker runs after role revoked | Worker re-authorizes and denies |
| Queue/database error before ACK | No success 200 returned |
| Long-running handler | Command persisted then ACK within 3 seconds; worker continues |
| Log inspection | No signing secret, token, response URL, or raw payload |

Verifier tests should generate an HMAC from a fixed body, then flip a single byte to verify the signature becomes invalid. Timestamp tests should use `Clock.fixed`. Race condition tests should run two concurrent transactions on the same resource to prove only one update can succeed.

## 19. Complete flow example: approving a refund

A bot posts a message in an operations channel with an **Approve refund** button. When an employee clicks, Slack sends a `block_actions` payload containing app ID, workspace, user, container, and action. The endpoint reads the raw body, verifies the timestamp and HMAC signature, parses `payload`, saves the interaction command with a unique fingerprint, and ACKs within three seconds.

The worker resolves the installation by app/workspace, maps `user.id` to an internal account, and loads the refund from the database by both refund ID and tenant. The authorization service verifies the actor holds the approval role and the refund falls within their authorized limit. The service confirms the refund is still `PENDING`, its version is unchanged, and no approval record exists yet.

Within one transaction, the system writes the approval, transitions the refund to `APPROVED`, and writes an outbox event to send the result. A unique constraint on approvals and optimistic locking prevent two clicks from creating two approvals. If another employee already approved it first, the later click receives "Refund has already been handled by another operation" and performs no additional mutation.

If the clicker lacks permission, the command is marked `DENIED`; the bot sends an appropriate private notice. If the payload workspace does not match the refund's tenant, the operation is rejected without leaking refund details. A valid signature never relaxes these checks.

## References

- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack: `block_actions` payload](https://docs.slack.dev/reference/interaction-payloads/block_actions-payload/)
- [Slack: View interaction payloads](https://docs.slack.dev/reference/interaction-payloads/view-interactions-payload/)
- [Slack: Interaction payloads](https://docs.slack.dev/reference/interaction-payloads/)
- [Slack Java SDK: Interactive components](https://docs.slack.dev/tools/java-slack-sdk/guides/interactive-components/)
- [Slack Java SDK: Modals](https://docs.slack.dev/tools/java-slack-sdk/guides/modals/)
- [Spring Security: Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html)
- [Java: `Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html)
- [Java: `MessageDigest.isEqual`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html)

## Conclusion

Before modifying business data from a Slack interaction, the application must verify the signature on the raw request body, validate the app and installation, identify the actor by Slack user ID, and check permissions against the exact resource and current state. `action_id`, `value`, `private_metadata`, `trigger_id`, and channel context only support routing; they never grant business authorization. Execute authorization and state transitions inside a transaction, use idempotency and optimistic locking to prevent duplicate operations, and persist commands durably before ACKing when asynchronous handling is needed. A valid signature is the starting point of a trusted flow, never a reason to skip authorization.
