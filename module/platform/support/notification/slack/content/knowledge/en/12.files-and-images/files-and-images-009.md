# External Image or Link Access Permissions and Data Exposure Risks

## Images and Links in Slack Can Expand Data Scope

Slack notifications often include screenshots, charts, attachments, or links to tickets, dashboards, and internal documents. These elements help recipients act faster, yet they can also expose data if the resource's access permissions do not match the channel's audience.

When designing a Java/Spring system, evaluate three separate layers:

1. **Slack message visibility:** who can read the channel, thread, or message where the notification is posted.
2. **Source resource visibility:** who can open the image, file, or web page referenced by the message.
3. **Outbound data:** what content appears in URLs, previews, images, metadata, or requests to external services.

Being able to read a message does not automatically grant permission to view the underlying resource. Conversely, a public URL can let people outside the channel view content even if they cannot access the Slack workspace. Permissions must be designed on both sides.

```mermaid
flowchart TD
    A[Java/Spring app builds notification] --> B[Slack channel or DM]
    B --> C[Recipient reads message]
    C --> D{Open image or link?}
    D --> E[Slack or client fetches image/preview]
    D --> F[Browser opens source system]
    E --> G[Check resource reachability]
    F --> H[Authenticate and authorize at source system]
    G --> I[Display or deny]
    H --> I
```

For a Java/Spring Slack notification module, the core rule is to send only content that the audience is authorized to view, and never turn a URL into an unintended bearer credential.

## Distinguishing Public URLs, Authenticated URLs, and Temporary Signed URLs

Not all URLs follow the same permission model. Before placing a URL into `text`, Block Kit, or file metadata, classify the resource and how the source system enforces access control.

| URL type | Access mechanism | Risk when posted in Slack |
|---|---|---|
| Public URL | Anyone with the URL can access it | Content can be viewed or reshared outside the workspace |
| Login-required URL | Users must authenticate and be authorized by the source system | Channel members can see the link yet still lack permission to open the resource |
| Temporary signed URL | Anyone holding the URL can access it within the signed window and scope | The URL acts as a bearer credential; recipients or logs can use it until expiration or revocation |
| Organizational sharing portal URL | Provider checks identity, tenant, or sharing permissions | Must verify external audiences, guests, and provider sharing policies |

### Public URLs

Public URLs are appropriate for documents or images approved for broad public release, such as product logos, non-sensitive guide graphics, or public status pages. Never use public URLs for ticket screenshots, internal dashboards, customer data, or screens containing tokens.

If a storage bucket or CDN permits anonymous access, anyone possessing the URL can view the resource. Posting the URL only in a private channel does not make the URL private. Recipients can forward, copy, or repost the URL elsewhere.

### Login-Required URLs

For ticket pages or internal dashboards, use application URLs that require authentication and enforce object-level authorization. Slack merely provides the navigation link. When a user opens the link, the source system must validate their session and evaluate access permissions for their current account.

Never treat membership in a Slack channel as proof of authorization in a ticketing system. Slack user IDs and internal accounts must be mapped explicitly if the workflow personalizes links or enforces actions.

### Signed URLs Are Bearer Credentials

Signed URLs typically embed a signature, an expiration timestamp, and sometimes permission parameters. Anyone holding the URL can use it within the signed constraints without logging in again. Therefore, temporary signed URLs must be protected like secrets throughout their validity window.

Do not post long-lived signed URLs into crowded channels, public channels, or Slack Connect if the resource is not cleared for the entire audience. Limit URL lifetimes and permissions, while remembering that short lifetimes do not stop an authorized recipient from copying the content while the URL is active.

Never write full signed URLs to application logs, tracing, APM, analytics, support tickets, or CI/CD output. For diagnostics, log only the resource name, non-sensitive reference ID, HTTP status, and sanitized expiration timestamp; strip the query string containing the signature.

## External Image Access Permissions

Block Kit can display images via an image block or an image element in certain block types. The `image_url` field must point to an image that Slack can fetch publicly. A URL requiring login cookies, an internal VPN, or custom `Authorization` headers generally will not satisfy this rendering requirement.

Example image block:

```json
{
  "type": "image",
  "image_url": "https://cdn.example.com/public/status-chart.png",
  "alt_text": "24-hour service status chart"
}
```

This example is appropriate only if the image is genuinely cleared for public access. `alt_text` describes the content for accessibility; it does not enforce access control on the image.

### Never Place Internal Images on Public URLs Just for Slack Rendering

A common anti-pattern is uploading screenshots from an internal system to a public bucket so `image_url` can load them. This can expose customer records, email addresses, ticket IDs, account details, or operational specifics. Likewise, never disable authentication on an internal image endpoint merely so Slack can render it.

Before using an image URL, verify:

- Does the image contain personal data, business secrets, credentials, or sensitive operational details?
- Does the URL allow anonymous access?
- Is the asset stored in a public CDN/bucket or indexable location?
- Does the storage service record the URL, IP, user agent, or request info in access logs?
- Does the Slack channel's audience match the audience permitted to view the image?
- Will the image persist under CDN, Slack, or storage retention policies after the message is deleted?

If an image must not be public, choose an authenticated sharing approach—such as uploading the file to Slack and sharing it into an approved conversation, or sending a link to an internal system requiring login. Which option fits depends on data type, workspace policy, and organizational retention rules.

## Sharing Files via Slack and Conversation Permissions

To share private images or files inside Slack, consider using Slack's file upload flow rather than making source URLs public. With the modern Web API, the upload workflow typically follows:

1. Call `files.getUploadURLExternal` to obtain a temporary upload URL and file ID.
2. Send the file bytes to the upload URL returned by Slack.
3. Call `files.completeUploadExternal` to finalize and share the file into an appropriate channel or conversation.

Specific steps and schemas must follow Slack API documentation and your active SDK version. Apps generally need the `files:write` scope, and the bot needs access to the target conversation. Completing an upload without sharing it into a conversation may not deliver the expected recipient experience.

Conceptual example of a completion request payload:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Sanitized status chart"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Aggregated chart containing no customer data."
}
```

This is an illustrative payload, not a complete specification for every API version. When sharing files, Slack enforces access controls per conversation and workspace policy. Members can view files based on Slack permissions; deleting a message containing a file link does not necessarily delete the underlying file or any downloaded copies.

### Inspecting Files Before Upload

Before sending files to Slack, the application should:

- Verify the actual MIME type and file extension; never trust user-supplied filenames.
- Enforce size, count, and allowed file type limits.
- Scan for malware or run content checks per organizational security workflows.
- Strip unnecessary metadata, such as EXIF GPS tags in photos if not needed for business purposes.
- Blur or crop out sensitive information in screenshots.
- Use filenames free of email addresses, customer names, personal identifiers, or secrets.
- Select the exact channel/DM and confirm the audience is authorized to view the file.

Do not flood alert channels with large files or repeated images when an internal link already meets the need. Uploaded files may be subject to workspace retention, export, and eDiscovery policies; account for that data lifecycle.

## Link Previews and Unfurling Can Expose Extra Content

When a message includes a URL, Slack may generate a preview (unfurl) for the link. Previews help recipients see a page title, description, or thumbnail without opening the page. However, preview content can leak extra data from the source page into the channel.

Risks to evaluate include:

- Page titles containing customer names, ticket IDs, or internal details.
- Open Graph metadata containing sensitive descriptions or preview images.
- URLs with query strings carrying tokens, emails, session IDs, or identifying data.
- Source systems recording preview fetch requests in access logs or analytics.
- Links pointing to documents shared more broadly than the channel's audience.

With `chat.postMessage`, previews can be controlled using `unfurl_links` and `unfurl_media`. For example, disabling previews when sending a sensitive link:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Open ticket in internal system: " + ticketUrl)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

Disabling unfurling prevents automatic preview rendering, but **it does not make the URL private**. Members can still copy and open the link; if the URL is public or signed, access still follows the URL itself. Never rely on preview settings as an access control mechanism.

If custom previews are needed, provide only classified, approved metadata. Never include full page contents, customer records, or sensitive details in preview descriptions.

## Risks from Query Strings, Redirects, and Access Logs

URLs can end up in many places beyond the Slack message itself:

- Browser history, clipboards, and screenshots.
- Access logs of reverse proxies, CDNs, web servers, or source systems.
- APM, distributed tracing, analytics, and error tracking tools.
- Link unfurlers, security scanners, or third-party preview systems.
- Copies in tickets, emails, documents, or other conversations.

Never put access tokens, session IDs, API keys, passwords, signed query parameters, or personal data into URLs sent to Slack. If the application needs to route to an object, use a non-sensitive reference ID and authenticate the user at the destination page.

Avoid open redirects. Never take a full URL from business data or user input and insert it straight into a button or link. Construct URLs from a trusted base URL configured in the environment and a validated path. If multiple hostnames must be supported, use an exact allowlist rather than simple substring checks.

Example helper building a URL from a configured base URL and a format-constrained ticket ID:

```java
public URI ticketUri(String ticketId, URI configuredBaseUrl) {
    if (ticketId == null || !ticketId.matches("[A-Z0-9-]{1,32}")) {
        throw new IllegalArgumentException("Invalid ticket ID");
    }
    if (!"https".equalsIgnoreCase(configuredBaseUrl.getScheme())
            || !"support.example.com".equalsIgnoreCase(configuredBaseUrl.getHost())) {
        throw new IllegalStateException("Untrusted support base URL");
    }
    return configuredBaseUrl.resolve("/tickets/" + ticketId);
}
```

This example restricts to a single fixed hostname. In multi-tenant or multi-environment systems, validate hostnames against approved configuration and prevent request data from deciding the target host.

## Slack Channel Permissions Do Not Replace Source System Permissions

A message may be posted to a public channel, private channel, DM, or Slack Connect channel. Before sharing images or links, inspect membership, guests, external members, and workspace policies. Public channels may have a wider audience than the team directly handling tickets; Slack Connect can expose content to members from external organizations.

Even in private channels, recipients can download images, copy links, or take screenshots. If a link points to an internal application, the source system must still enforce per-user authorization. If a file is shared via Slack, file access permissions must be evaluated against the conversation and workspace sharing settings.

Scenarios to avoid:

- Posting internal dashboard screenshots into a public channel simply because the bot can post there.
- Sending signed URLs for customer photos into a channel with Slack Connect guests.
- Using "anyone with the link" URLs for employee-only documents.
- Posting links to personal profiles into a group DM without verifying participants.
- Assuming that deleting a message revokes copies already downloaded or shared earlier.

Alert routing and content selection must be driven by data classification. When a channel's audience or a resource's permissions are uncertain, send only a minimal notification containing a reference ID and instruct recipients to access the source system under their own permissions.

## Designing Sharing Policies in Java/Spring

Rather than letting each service independently decide which URLs go into Slack, centralize rules in a resource-sharing policy layer. This layer can classify assets, verify audiences, choose the sharing mechanism, and decide whether to enable unfurling.

Example simple model:

```java
public enum ResourceVisibility {
    PUBLIC,
    AUTHENTICATED,
    CONFIDENTIAL
}

public record SlackResource(
    String referenceId,
    URI url,
    ResourceVisibility visibility,
    boolean containsPersonalData
) {}

public record SlackShareDecision(
    boolean allowed,
    boolean unfurlLinks,
    String reason
) {}
```

Policies can apply as follows:

- `PUBLIC`: share only when the hostname is on an approved list and the content is cleared for public release.
- `AUTHENTICATED`: share a link to the source application requiring login; never attach credentials to the URL; consider disabling unfurling.
- `CONFIDENTIAL`: never generate public URLs or signed URLs in messages; use a controlled sharing channel, such as uploading files into an approved conversation or sending only a reference ID to the source system.
- `containsPersonalData`: require audience and data classification checks before sending; never place personal data into titles, previews, or filenames unnecessarily.

This is an illustrative model; production policies must reflect organizational data classification and compliance requirements. Do not make an `allowed` boolean the sole output if the application needs to record reasons, approvers, or expiration conditions.

### Example Creating an Internal-Link-Only Notification

```java
public String formatTicketAlert(SupportTicket ticket) {
    String ticketId = validateTicketId(ticket.id());
    URI link = ticketUrlFactory.forTicket(ticketId);

    return "*Ticket " + ticketId + " requires attention*\n"
        + "Severity: " + ticket.severity() + "\n"
        + "Open in support portal: " + link;
}
```

In this example, the URL is built by a factory with a configured base URL. The ticket page must require login and enforce object-level authorization. If the ticket contains personal data, do not embed customer titles or conversation excerpts in the Slack message without verifying the audience.

## Handling Exposed Links or Images

If a public URL or signed URL is discovered to contain unauthorized data, treat it as a data/credential incident per organizational procedure:

1. Identify the resource, channel, audience, send time, and URL type shared.
2. For signed URLs, revoke or disable access if supported by the provider; otherwise, shorten lifetimes or rotate signing keys/policies per procedure.
3. For public URLs, remove public access, revoke the share link, or move the resource to authenticated storage.
4. Delete or update the Slack message if appropriate, without assuming this removes copies recipients already downloaded or saved.
5. Audit logs, tracing, CDNs, analytics, tickets, and other places where the URL may have been copied; redact or handle per incident response policy.
6. Assess exposed data, potential viewers, and internal/regulatory notification obligations.
7. Fix formatter, audience, or resource-sharing rules to prevent recurrence.

Never repost the exposed URL inside incident reports. Use reference IDs and redacted values when communicating with responders.

## Sharing Method Selection Matrix

| Content type | Sharing approach to consider | Key conditions |
|---|---|---|
| Logo or public graphic | Block Kit image with public HTTPS URL | Confirm image has no sensitive data and is approved for publication |
| Internal dashboard | Link to login-required application | Enforce per-user authorization and consider disabling unfurling |
| Ticket screenshot with personal data | Avoid public URLs; redact data or share via approved mechanisms | Channel audience must be authorized; sanitize content before upload |
| Internal document in controlled repository | Provider link with organizational authentication | Verify guests, Slack Connect, and repository sharing permissions |
| File needed directly inside Slack | Slack file upload shared into appropriate conversation | Scopes, app permissions, file inspection, and workspace retention |
| Highly sensitive resource | Send only reference ID and require access via source system | Never send content or bearer URLs to Slack |

## Checklist Before Sending Images or Links

- [ ] Classified data in the image, file, destination page, and preview metadata.
- [ ] Verified the actual audience of the channel, DM, or Slack Connect channel.
- [ ] Public URLs are used only for assets approved for broad public release.
- [ ] Login-required URLs are protected by authentication and authorization at the source system.
- [ ] Signed URLs are treated as secrets; never placed in broad channels or logs.
- [ ] Public image URLs contain no internal screenshots or personal data.
- [ ] Files are checked for MIME type, size, malware, and metadata before upload.
- [ ] Unfurling is disabled when previews might leak data; understood that disabling unfurl does not protect the URL itself.
- [ ] Links are built from trusted base URLs; no open redirects or credentials in query strings.
- [ ] Procedures exist for revoking links, handling data exposure, and auditing copies during incidents.

## Conclusion

External images and links can push data beyond the readers of a Slack message. Channel permissions, source resource permissions, and data inside URLs or previews must all be evaluated independently. Use public `image_url` values only for truly public images; for private images, consider sharing files through Slack or linking to an authenticated source system. Treat signed URLs as bearer credentials, control unfurling, keep credentials out of query strings, and verify audiences before sending. If exposure occurs, revoke access, address copies, and update sharing policies in the Java/Spring application.
