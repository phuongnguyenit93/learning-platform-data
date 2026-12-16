# Protecting `response_url`, Upload URLs, and Time-Limited Access Links

## URLs Can Be Credentials, Not Just Addresses

In Slack integrations, certain URLs carry authorization to perform actions simply because the holder knows their value. For example, `response_url` in an interaction payload allows the application to send responses tied to that interaction; an upload URL issued by Slack for file uploads allows pushing bytes to a specific upload resource; a storage system's signed URL can permit reading or downloading a file for a limited period.

These URLs function as **capability URLs** or bearer credentials. Anyone possessing a valid URL can exercise the authority it represents within its granted lifetime and scope. Therefore, protecting them requires controls similar to token protection: accept them only from trusted sources, bound their scope, use them solely for their intended purpose, avoid logging/forwarding, and let them expire or revoke them when no longer needed.

In a Java/Spring application sending Slack notifications, distinguish three URL types:

| URL Type | What Is It Used For? | Stable Identifier to Persist |
|---|---|---|
| `response_url` | Sending a response to a Slack interaction | Usually does not need long-term storage; use `channel`/`ts` and installation for follow-up actions |
| Upload URL from `files.getUploadURLExternal` | Uploading file bytes to Slack | Slack `file_id` after upload completes |
| Signed access URL | Granting access to a source resource for a bounded duration | Resource ID and permission metadata; never use signed URLs as resource identifiers |

```mermaid
flowchart TD
    A[Verified Slack interaction] --> B[response_url capability]
    C[Slack files.getUploadURLExternal] --> D[Temporary Upload URL]
    E[Source storage system] --> F[Signed access URL]
    B --> G[Send interaction response only]
    D --> H[Upload bytes then complete upload]
    F --> I[Access resource per TTL and scope]
    G --> J[Redact, restrict access and lifetime]
    H --> J
    I --> J
```

Do not treat these three URLs as interchangeable paths. `response_url` is not a file upload endpoint; an upload URL is not a webhook for posting messages; a signed URL is not a Slack token and does not prove the link opener holds business permissions.

## `response_url` Is a Capability Bound to an Interaction

Slack may include `response_url` in payloads for certain interactions such as button actions or slash commands. The application can POST responses to this URL to reply to the user or update message display according to Slack-supported options.

Key properties:

- The URL is issued by Slack for a specific interaction, not a fixed application endpoint.
- It carries permission to respond within that interaction's context; no bot token needs to be embedded in the URL.
- It has an expiration time and usage limits defined by Slack; never assume indefinite usability.
- It should only be used for responses related to the received interaction.
- Not every payload type or surface provides a `response_url`.

Treat the entire URL, including path and query string, as a secret. Never write it into logs, traces, metrics, exception messages, analytics, or support tickets. Never place it in Block Kit payloads, text messages, browser URLs, or responses returned to clients.

### Only Accept `response_url` from Verified Payloads

The backend should only use `response_url` after:

1. Receiving the raw request body and signature headers.
2. Verifying `X-Slack-Signature` and timestamp using the right Slack app's Signing Secret.
3. Parsing the interaction payload.
4. Checking `api_app_id`, workspace/enterprise context, and interaction type.
5. Confirming the URL is present and appropriate for the response being sent.

Never accept a `response_url` submitted by a browser, internal form, or client API and POST to it. If the backend calls arbitrary URLs from user data, the endpoint can become an SSRF proxy or be abused to send requests to external services.

### Validate the Target URL Before Sending

Even when the payload has a valid signature, still apply outbound request policy:

- Allow only the `https` scheme.
- Accept only hostnames belonging to a Slack allowlist configured for response endpoints.
- Reject URLs with user-info, unusual ports, or unnecessary fragments.
- Never append paths, modify query parameters, or reconstruct the URL from parts.
- Disable automatic redirects or validate each redirect against the same allowlist.
- Set connection and response timeouts; bound response size.
- Do not send internal system cookies or credentials with the request.

The allowlist must check exact hostnames or carefully designed domain rules. Do not use loose string checks like `host.endsWith("slack.com")`, because spoofed names can end with the same string. Disallow `http`, loopback IPs, private IPs, and internal hostnames.

### Using `response_url` for Its Intended Purpose

Some responses can use `response_type`, `replace_original`, or `delete_original` depending on the interaction type and Slack-supported behavior. Send only fields matching the response contract; never assume every interaction permits every operation.

Example JSON response body:

```json
{
  "response_type": "ephemeral",
  "text": "Request received. The system is checking the ticket."
}
```

This response informs the user that the command was received. Only send "Ticket accepted for processing" after the source system successfully commits the ticket acceptance operation. Technical acknowledgement and business outcome remain two distinct states.

If a message needs updating after an interaction takes longer to process than `response_url` remains valid, use the Slack Web API with the appropriate installation/token and persisted `channel`/`ts`. Never retain capability URLs for long-running workflows.

## Do Not Store `response_url` as a Long-Lived Credential

Typically, `response_url` is used immediately in the request handler or a short scheduled task within Slack's limits. If sending the response must be handed off to a worker, consider whether a command can be saved and the Web API used afterward instead.

If a workflow genuinely requires temporarily retaining `response_url`:

- Store it encrypted in a datastore with restricted access permissions.
- Attach an expiration aligned with Slack's limits and set a shorter internal TTL.
- Store only alongside the interaction ID and required response state.
- Do not place the URL in public message queues, dead-letter dashboards, or unprotected logs.
- Delete or invalidate the stored record after successful delivery, expiration, or cancellation.
- Never reuse one interaction's URL to respond to another interaction.

Avoid using the database to store temporary URLs if the queue or command can be designed around internal state that later calls the Web API using a stored installation. Fewer places holding capability URLs mean smaller exposure surfaces.

## Upload URLs from Slack External File Upload

Slack's modern file upload flow uses separate steps:

1. Call `files.getUploadURLExternal` with the filename and size to upload.
2. Receive `upload_url` and `file_id`.
3. Send the file bytes to the exact `upload_url` using the HTTP method, content type, and rules specified by Slack.
4. Call `files.completeUploadExternal` with `file_id` and required sharing metadata to finalize the workflow.
5. Persist `file_id` alongside the workspace, channel/message, and source resource if the upload succeeds.

`upload_url` is a temporary URL issued by Slack for a single specific upload. Treat this URL as a write-capable secret. Never send the bot token or Web API `Authorization` header to the upload endpoint unless the method documentation explicitly requires it; upload URLs typically already embed the required authorization.

Never construct upload URLs from `file_id`, store URLs for reuse across uploads, or put URLs into Slack messages. Use the exact URL returned from the verified response and send bytes per the current API contract.

### Do Not Confuse `upload_url` with `file_id`

| Value | Role | How to Manage |
|---|---|---|
| `upload_url` | Temporary capability URL to transfer file bytes | Use immediately, protect like a secret, never use as a long-term identifier |
| `file_id` | Slack ID of the file after creation/completion | Store as a workspace-scoped resource reference |
| `permalink` or private file URL | Link to the file in Slack | May require Slack permissions; does not replace file ID or access checks |
| Source resource ID | File ID in the source system | Used to link the Slack file to the original document |

Successfully uploading bytes does not mean the file has been finalized and shared to a channel. Only mark `SHARED` after `files.completeUploadExternal` succeeds and the response confirms completion. If byte upload succeeds while completion fails, record an intermediate state for follow-up; never blindly re-upload the file.

### Protecting Upload URLs in Java/Spring

Required measures:

- Accept the URL directly from Slack's response after verifying `ok=true`.
- Verify HTTPS scheme and that the hostname is in an upload-domain allowlist configured per current Slack documentation.
- Reject upload URLs from user requests or untrusted file metadata.
- Do not automatically follow redirects to disallowed hostnames.
- Never log the URL in logs, traces, or exceptions; redact query strings.
- Do not persist the URL in long-lived entities; if short-term recovery is needed, encrypt and set a TTL.
- Bound file size, content type, and upload duration.
- Generate safe filenames; never use user-entered paths to write arbitrary files onto the server.
- Clean up local temporary files after upload or failure per defined retention.

Abbreviated Java API call flow example:

```java
ExternalUploadTarget target = slackGateway.getUploadUrl(
    safeFileName,
    fileSize
);

uploadUrlPolicy.validate(target.uploadUrl());
uploadClient.uploadBytes(target.uploadUrl(), fileBytes, contentType);

CompleteUploadResult completed = slackGateway.completeUpload(
    target.fileId(),
    channelId,
    initialComment
);

if (!completed.ok()) {
    deliveryRepository.markUploadNeedsCompletion(deliveryId, target.fileId());
    return;
}

deliveryRepository.markFileShared(deliveryId, target.fileId());
```

`uploadClient` should be a dedicated HTTP client with tailored egress, timeout, redirect, and logging policies. Do not reuse a client that automatically attaches a bot token to every host if it could send tokens to upload domains. `target.uploadUrl()` must never appear in logs or exception text.

## Signed URLs and Time-Limited Access Links

An application can generate signed URLs to files or document pages in a source system so recipients can open them from Slack. Signed URLs typically contain a signature and expiration; anyone holding the URL can access the signed resource scope without logging in again.

This makes signed URLs bearer capabilities too. If a channel has multiple members, anyone seeing the URL can forward it to others. Slack messages may outlive link TTLs; recipients opening them late encounter expired links.

### Prefer Authenticated Canonical Links

For tickets, incidents, or sensitive documents, the safer choice is typically a canonical link to the source application:

```text
https://support.example.com/tickets/SUP-4821
https://docs.example.com/incidents/INC-2048/runbook
```

Users sign in via SSO, and the backend enforces permissions on the object and tenant. The link grants no access merely by possession. This fits Slack channels with multiple members and long-retained messages.

Use signed URLs only when temporary unauthenticated access is genuinely needed, such as a short-lived exported file shared with an approved group of recipients. Never use signed URLs to bypass the source system's authentication flow.

### Limiting the Scope of Signed URLs

A signed URL should be maximally restricted by:

- A single specific resource, never an entire bucket or directory.
- A single required HTTP method, typically GET for downloads.
- A short lifetime suited to the task.
- Minimal permissions: read-only, disallowing upload/delete unless required.
- Appropriate Content-Disposition and Content-Type to prevent unintended browser execution.
- Checking tenant/resource owner before generating the URL.
- Supporting revocation or invalidation if the storage provider permits; otherwise, short lifetimes serve as the key boundary.

Never generate a write-enabled signed URL merely to let recipients download a file. Never grant access across a broad prefix or bucket when the recipient needs only one object.

### TTL and Message Longevity

TTL should reflect how long recipients genuinely need access, sensitivity level, and re-issuance capability. Longer TTLs widen the window during which a leaked URL can be exploited.

Consider:

| Situation | How to Choose the Link |
|---|---|
| Ticket alerts in long-lived ops channels | Canonical URL requiring login and authorization |
| Temporary file for an ongoing investigation | Short-lived, read-only signed URL bound to one file |
| Sensitive report sent to a small group | Consider an SSO portal; if a signed URL is mandatory, define strict audience and short TTL |
| Recipients need access days later | Canonical link; do not rely on expiring signed URLs |
| Message forwarded outside the channel | Never assume recipients outside the channel are permitted to use signed URLs |

Never promise users that a signed URL "can only be opened by Slack recipients" if the URL lacks identity binding. When a URL is a bearer capability, anyone forwarded the link can use it until it expires or is revoked.

## Leakage Risks via Slack, Logs, and Browsers

Sensitive URLs can leak in many places beyond message bodies:

- Slack message history and thread replies.
- Link previews/unfurls rendered or fetched by Slack.
- Application logs, reverse proxy access logs, and tracing spans.
- Error trackers recording exceptions containing request URIs.
- Browser history, clipboards, and screenshots.
- HTTP `Referer` when the landing page loads third-party resources.
- Organizational analytics, monitoring, or link scanners.
- Queue dashboards, dead-letter queues, and database backups.

### Unfurling and Link Previews

Slack may generate previews for links depending on message type, domain, and configuration. Avoid putting capability URLs in messages if unnecessary. For messages with sensitive links, disable unfurling via appropriate method options such as `unfurl_links` and `unfurl_media`; check behavior for the method used.

Disabling unfurls only curtails preview activity and display; it does not keep a URL secret if the URL remains in the message. Never rely on Slack omitting previews to protect signed URLs.

### Logging and Tracing

Never log full URLs in request lines or exceptions. Many HTTP clients and reverse proxies log full URIs including query strings by default. Configure redaction for fields such as `response_url`, `upload_url`, `X-Amz-Signature`, `X-Amz-Credential`, `token`, `sig`, `signature`, `expires`, and equivalent parameters.

Instead of logging URLs, record safe metadata:

- Capability type: `SLACK_RESPONSE`, `SLACK_UPLOAD`, or `SIGNED_RESOURCE_LINK`.
- Internal resource/delivery ID.
- Normalized host if needed for diagnostics.
- Expiration time and usage outcome.
- Correlation ID and operation status.

Do not log short hashes of URLs if those hashes can be used to correlate or probe capabilities in log systems. If fingerprints are needed for correlation, use HMAC with a dedicated logging key and restricted access.

### Referrer and Landing Pages

Web pages serving signed URLs should set a suitable `Referrer-Policy`, such as `no-referrer`, to avoid leaking signature-bearing URLs to third-party domains via the `Referer` header. Do not load unnecessary scripts, images, or analytics on pages displaying sensitive URLs.

Never redirect from a signed URL to an untrusted host. If transitioning to a canonical page, strip the capability from the target URL after verification and avoid keeping query signatures in redirect chains or client-side telemetry.

## Managing TTL, Revocation, and State in the Application

The application should track capability lifetimes without storing raw URLs in business tables. Example internal metadata:

| Field | Purpose |
|---|---|
| `capability_id` | Internal ID of the grant |
| `capability_type` | `SLACK_RESPONSE`, `SLACK_UPLOAD`, `SIGNED_LINK` |
| `resource_id` | Associated resource or interaction |
| `audience_policy` | Permitted recipient group |
| `expires_at` | Expiration timestamp in UTC |
| `status` | `ACTIVE`, `USED`, `EXPIRED`, `REVOKED` |
| `secret_ref` | Secret store reference if encrypted URL retention is unavoidable |
| `created_at` | Issuance timestamp |

Not every capability requires a persisted record. For immediately used `response_url`, handle it within request scope. For upload URLs, persist `file_id` and upload status; avoid saving the URL. For app-issued signed URLs, metadata or opaque token records can support revocation.

### Revocation

Revocation capability depends on the provider:

- For self-issued URLs via opaque tokens, mark the token `REVOKED` in the database and verify on every access.
- For signed URLs directly signed by object storage, individual pre-expiry revocation is typically hard without rotating credentials/policies or deleting the object. Design short TTLs and rotate keys/policies per procedure when necessary.
- For Slack's `response_url` and upload URLs, the application does not control Slack's internal revocation; use within lifetime, do not distribute them, and stop using them after expiration.

Never claim a URL is revoked merely because the application deleted its database copy if the external URL remains usable. `REVOKED` status is meaningful only when access requests pass through an application-controlled checkpoint or the provider confirms invalidation.

## Java/Spring Example: Issuing Time-Limited Access Links

Encapsulate signed URL generation in a dedicated service so TTL policy, resource scope, and auditing apply consistently. The example below illustrates interfaces without tying to a specific cloud provider:

```java
public record TemporaryResourceLink(
    URI uri,
    Instant expiresAt,
    String resourceId
) {}

public interface ResourceLinkSigner {
    TemporaryResourceLink createReadLink(
        String tenantId,
        String resourceId,
        Duration ttl
    );
}
```

Implementations should:

1. Load resource metadata from the source system using tenant and resource ID.
2. Verify actor/notification policy permits sharing the resource with the chosen Slack audience.
3. Cap TTL via server-side policy; never accept arbitrary TTLs from clients.
4. Sign GET permission on the exact object, never the entire bucket.
5. Record sanitized audit metadata and expiration.
6. Return the URL to the formatter solely within message-building scope; never write the URL to logs.

Policy example:

```java
public Duration enforceTtl(Duration requested) {
    Duration maxTtl = Duration.ofMinutes(15);
    Duration minTtl = Duration.ofMinutes(1);

    if (requested == null || requested.compareTo(minTtl) < 0) {
        return minTtl;
    }
    return requested.compareTo(maxTtl) > 0 ? maxTtl : requested;
}
```

Values of 1 and 15 minutes are purely internal policy examples, not Slack or cloud provider limits. Choose TTLs based on data, audience, and workflows; if long-term link access is required, use canonical authenticated URLs.

### Do Not Let Controllers Generate Signed URLs from User-Supplied URLs

Internal APIs should accept `resourceId`, never an arbitrary `targetUrl`. The backend looks up the object from the repository and signs a URL for that exact object. This prevents open redirects, SSRF, and signing links to out-of-tenant resources.

If the application must call external URLs to fetch files, use a hostname allowlist, enforce DNS/IP checks per egress policy, block loopback/private/link-local addresses, and inspect redirects. Never let a link in a Slack payload act as a command for the server to fetch arbitrary URLs.

## Handling Expiration and Retries

Capability URL expiration is an expected outcome, not necessarily a system bug. When a user opens an expired signed URL, the application can prompt them to return to the canonical page and sign in to generate a fresh link under current permissions.

For upload URLs:

- If the URL expires before upload starts, call `files.getUploadURLExternal` again to obtain a fresh URL for the same delivery/file metadata.
- If byte upload may have succeeded while the response was lost, check upload state and `file_id` before re-sending the entire file.
- If upload succeeded but `completeUploadExternal` failed, retry completion by `file_id` if the method permits; do not fetch a new upload URL and re-upload immediately without reconciliation.
- If completion succeeded while database persistence failed, reconcile the file by `file_id`/metadata and update local state.

For `response_url`, if the response call fails because the URL expired, fall back to the Web API using the stored installation and message reference if the operation remains valid. Never retry expired URLs indefinitely.

For signed links, never auto-renew merely because a recipient clicked an old link. Issuing a new link requires checking permissions and audience at issuance time; the resource's owner or sensitivity may have changed since the Slack message was sent.

## Testing Capability URL Protection

Tests should verify not only successful requests, but also leak paths and post-expiry behavior.

| Scenario | Expected Result |
|---|---|
| Interaction payload has valid signature and valid `response_url` | Backend sends response to the exact URL per policy |
| Payload has invalid signature yet carries `response_url` | Does not call URL and does not save capability |
| `response_url` points to non-allowlisted host | Rejects outbound request |
| `response_url` has user-info or HTTP scheme | Rejects URL |
| HTTP client receives redirect to non-allowlisted host | Does not follow redirect |
| HTTP client exception includes query signature | Logs are redacted, URL is not leaked |
| Upload URL returned by Slack | Upload client uses URL intact without logging or adding bot token |
| Upload URL expires | Obtains new URL per workflow and keeps upload state clear |
| Byte upload succeeds yet completion fails | Records completion-needed state; does not mark file shared |
| File ID exists while upload URL is lost | Uses `file_id` to resume/reconcile if API supports |
| Signed URL grants GET on one object only | PUT/DELETE and other objects are rejected |
| Signed URL expires | Access denied; canonical flow can re-issue after permission check |
| Signed URL forwarded outside audience | System does not assume Slack membership protects URL; applies chosen policy |
| Message contains sensitive link | Unfurl disabled where appropriate; URL remains absent from logs |
| Landing page loads third-party analytics | Referrer policy prevents leaking query signatures |
| User requests overly long TTL | Server enforces max TTL policy or rejects |
| Resource permissions revoked after link issued | Link is revoked if system controls it; otherwise TTL/policy clearly documented |

Unit tests use a fake clock to verify expiry and TTLs. Test HTTP clients with mock servers to verify redirects, host validation, timeouts, and redaction. Never use production response URLs, upload URLs, or signed URLs in fixtures or test logs.

## Pre-Release Checklist

- [ ] `response_url` is used solely from signature-verified interaction payloads.
- [ ] Client-supplied capability URLs are never accepted for arbitrary backend POST/fetch.
- [ ] Outbound URLs are checked for HTTPS, hostname allowlist, ports, and redirects.
- [ ] `response_url` is used within Slack's allowed lifetime and not stored long-term.
- [ ] For delayed responses, prefer the Web API using stored installation and `channel`/`ts`.
- [ ] Upload URLs are used only for the matching file's bytes; bot tokens are not attached unless required by API.
- [ ] `file_id` is stored; upload URLs are never used as resource identifiers.
- [ ] Upload and `completeUploadExternal` maintain separate states; `SHARED` is not marked prematurely.
- [ ] Signed URLs are scoped to the exact resource, method, audience, and TTL.
- [ ] Channel links are treated as forwardable; Slack membership is never relied on to protect bearer URLs.
- [ ] Canonical URLs requiring SSO/object-level authorization are preferred for sensitive or long-lived resources.
- [ ] Unfurling, logs, traces, proxy logs, error trackers, and analytics are checked for redaction.
- [ ] Signed URL pages apply appropriate `Referrer-Policy` and avoid unnecessary third-party assets.
- [ ] Mechanisms exist to revoke or bound impact if a capability leaks.
- [ ] Post-expiry retries reconcile side effects; never blindly re-upload or resend.
- [ ] Unit/integration tests cover host validation, TTL, redirects, logging, and expiry.

## Conclusion

`response_url`, Slack upload URLs, and signed access URLs can all carry authority to access or act, so they must be protected like credentials. Use `response_url` only from verified interactions within Slack's lifetime; use upload URLs for a single upload flow and persist `file_id`; for source resources, prefer canonical URLs with SSO and permission checks, issuing signed URLs only when temporary access is truly necessary. Constrain URLs by host, resource, method, audience, and TTL; block arbitrary redirects; redact query strings from logs, traces, and analytics; and handle expiry/retries through reconciliation. This design minimizes the risk of leaking access privileges via Slack messages, file uploads, browsers, or application observability systems.
