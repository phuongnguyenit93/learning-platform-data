# Choosing a Report Link, Image Block, or Slack-Hosted File

A Slack notification can direct recipients to a report in your system, display an image inline in a message, or share a file that users can open and download within Slack. These three approaches serve different purposes. Choosing the right one helps recipients view the information they need, preserves appropriate access controls, and avoids exposing sensitive data in a public URL.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application sends notifications using Incoming Webhooks or the Slack Web API, optionally formatting them with Block Kit and routing them to a channel or thread. Incoming Webhooks are suitable for one-way message delivery, whereas uploading files to Slack requires the Web API. This article guides you in choosing between a report link, an image block, or a Slack-hosted file, and explains how to prepare URLs, share files, enforce permissions, and test.

## 1. Choosing a Sharing Approach Based on Goal

Before building a payload, identify what recipients need to do with the content:

| Need | Suitable approach | Main benefit |
|---|---|---|
| Open a dashboard, report, or detail page in the system | Report link | Data remains managed in the source application with existing access controls applied |
| Quickly view a chart, illustration, or diagram in a message | Block Kit image block | Recipients see the image directly inside Slack |
| Share a PDF, CSV, log bundle, original image, or downloadable document | File uploaded and shared in Slack | File retains metadata and access control tied to the Slack workspace/channel |
| Share large content or content requiring version control at the source | Link to report or document repository | Avoids creating multiple copies of the file |
| Share a file only with an authorized group in a channel | Upload and share the file to an authorized channel | Slack controls file visibility based on workspace and channel permissions |

You can combine approaches. For example, an alert message may include a small chart image for a quick glance, a link to the detailed dashboard, and an attached CSV file for analysis. However, each part should have a clear purpose; do not send an image, a file, and multiple URLs if recipients only need a single path.

A quick decision guide:

- If the report already exists in an internal application and recipients need the latest data, send a link to the report.
- If an image is the primary content to view immediately in the channel, use an image block.
- If recipients need to keep, download, or forward a document, upload the file to Slack.
- If the data is intended only for a specific group, enforce access control in both the source system and Slack; never turn a private URL into a public URL just for display convenience.

## 2. Sending a Report Link

Links are a good choice when the content already lives in an application such as a monitoring dashboard, ticketing system, deployment page, or reporting portal. The Slack message only needs to provide brief context, an event ID, and a URL that recipients are authorized to open.

Example using a `mrkdwn` link:

~~~java
String text = "*Deployment report is ready*\n"
        + "Service: billing-api\n"
        + "Environment: production\n"
        + "<https://reports.example.invalid/deployments/dep-4821|Open deployment report>";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

if (!response.isOk()) {
    throw new SlackMessageException(response.getError());
}
~~~

The domain `example.invalid` is for illustration only. In production, the backend should build URLs from configured routes or validated resource IDs, rather than concatenating arbitrary hostnames from external requests.

A good link should:

- Use HTTPS.
- Point to a specific resource rather than a generic home page.
- Enforce access control appropriate for the recipients.
- Have an expiration if it is a temporary signed URL.
- Never contain access tokens, API keys, session cookies, or secret data in the query string.
- Have a clear label, such as "Open report", instead of displaying a raw long URL.

### Internal Links and Access Control

If the report is behind authentication, recipients must have an account and matching permissions in the source system. Sending a message to a Slack channel does not automatically grant permission to view the report. The backend should not issue a long-lived or overly broad signed URL just so every Slack member can open it.

If using signed URLs, restrict the resource, expiration, and access permissions. Avoid writing full signed URLs to logs, audit records, or tracking systems with broad readership. When a URL expires, recipients can reopen the report from the application to obtain a fresh link.

### Controlling Previews and Unfurling

Slack may generate a preview when a message contains a URL. Previews are useful for public links or data cleared for display. For internal reports or URLs containing sensitive information, consider disabling unfurling to prevent unintended content exposure.

Example:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text("Access audit report: <https://portal.example.invalid/reports/access-4821|Open report>")
        .unfurlLinks(false)
        .unfurlMedia(false));
~~~

Builder method names may vary depending on the Slack Java SDK version your project uses. Both options control link and media previews; verify the request type in your active dependency.

Do not rely on disabling previews to protect data. Access control must be enforced at the system storing the report; disabling unfurling only controls how Slack renders the message.

## 3. Displaying Images with a Block Kit Image Block

An image block is suitable when a visual helps recipients understand status quickly without opening another page. Examples include:

- Error rate or latency trend charts.
- Shareable UI screenshots.
- Architecture or processing flow diagrams.
- Deployment status graphics.

A basic image block includes `image_url` and `alt_text`:

~~~json
{
  "text": "API latency chart over the last 30 minutes.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*API latency spike on billing-api*"
      }
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.invalid/charts/billing-latency.png",
      "alt_text": "billing-api latency chart over the last 30 minutes"
    }
  ]
}
~~~

`image_url` must be a URL that Slack can reach to fetch the image. A `localhost` address, a URL reachable only inside a private network, or a URL requiring a user browser login cookie is usually unsuitable. If the image requires confidentiality, consider uploading and sharing it as a file in Slack or using an image service with an access mechanism suitable for Slack.

`alt_text` describes the image for users relying on assistive technology and for cases where the image fails to render. Do not leave `alt_text` empty or simply write "image"; describe its meaning, such as "Error rate increased from 0.2% to 4.8% over 10 minutes".

### Building an Image Block in Java

You can construct the payload as a DTO or `Map` and let Jackson serialize it:

~~~java
Map<String, Object> imageBlock = Map.of(
        "type", "image",
        "image_url", chartUrl,
        "alt_text", "billing-api latency chart over the last 30 minutes"
);

Map<String, Object> payload = Map.of(
        "text", "billing-api latency chart.",
        "blocks", List.of(imageBlock)
);
~~~

When using the Slack Java SDK, you can build Block Kit payloads using the SDK's model builders or JSON objects matching your project's API client. Class and builder names depend on your dependency version. Regardless of the approach, validate the payload against the Block Kit schema before sending.

### Image URLs and Security

Do not put private image URLs containing access tokens or unrestricted signatures into messages. If a temporary URL is necessary, restrict its lifetime and download permissions, and avoid logging the URL. Keep in mind that Slack may fetch the image at a different time than when the message is sent; a URL that expires too quickly may prevent the image from rendering for recipients who open the message later.

Do not use URLs from untrusted input as `image_url`. The backend should select images from configured storage or services, validating the HTTPS scheme, allowed hostname, content type, and size before including them in the payload. This reduces the risk of server-side request forgery and loading unintended content.

If an image is only one part of a larger report, send the report link and optionally include a preview image. If an image contains personal data or operational secrets, share it only in approved channels and verify that Slack's image retrieval mechanism does not expose the content externally.

## 4. Uploading and Sharing Slack-Hosted Files

When recipients need to download a file, retain a copy in Slack, or view a document within the Slack interface, use the Slack Web API to upload the file. Incoming Webhooks only send messages; they do not replace the file upload API.

Slack's modern file upload flow uses a three-step external upload process:

1. Call `files.getUploadURLExternal` to obtain a temporary upload URL and a file ID.
2. Send the file's binary content to the provided URL.
3. Call `files.completeUploadExternal` to finalize the upload and optionally share the file to a channel.

A file that has not been finalized in the final step may not appear as a shared file in Slack. Do not stop after receiving the upload URL or after transferring the bytes; you must complete the workflow.

### Step 1: Obtain the Upload URL and File ID

The backend calls the `files.getUploadURLExternal` Web API using a bot token granted the appropriate scopes. The request requires the filename and content size in bytes.

Conceptual payload example:

~~~json
{
  "filename": "incident-INC-4821-summary.pdf",
  "length": 48210
}
~~~

Slack returns a temporary upload URL and a file ID. Keep both values in the memory of the upload task; do not log the upload URL because it is a temporary URL capable of accepting data uploads.

### Step 2: Transfer Bytes to the Upload URL

Send the file content via HTTP POST to the upload URL returned by Slack. The body consists of the raw file bytes, not JSON containing a file path. Use a `Content-Type` matching the content type, or `application/octet-stream` if the client does not specify a concrete type.

Example with `WebClient`:

~~~java
webClient.post()
        .uri(uploadUrl)
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .contentLength(fileBytes.length)
        .bodyValue(fileBytes)
        .retrieve()
        .toBodilessEntity()
        .block();
~~~

This is a simple synchronous example. In reactive applications, compose the `Mono` instead of calling `block`. For large files, stream the content rather than reading the entire file into a byte array. Check the response from the upload URL before proceeding; if the byte transfer fails, do not call the complete step as if the upload succeeded.

The upload URL is a Slack-issued destination, not a user-supplied URL. Do not allow external clients to specify arbitrary upload URLs or hostnames.

### Step 3: Finalize the Upload and Share the File

After uploading the bytes successfully, call `files.completeUploadExternal` with the file ID. To share the file into a channel, pass a validated channel ID and an optional initial comment.

Conceptual payload example:

~~~json
{
  "files": [
    {
      "id": "F1234567890",
      "title": "Incident INC-4821 Summary"
    }
  ],
  "channel_id": "C1234567890",
  "initial_comment": "The incident summary is ready."
}
~~~

Slack returns file metadata upon completion. Store the file ID and the Slack-provided permalink if the application needs to reference the file later. Do not construct a permalink from the file ID or guess URL patterns.

Some sharing options or request fields may depend on the API and SDK version. Verify the current schema of `files.completeUploadExternal` before using additional parameters. For private files, share only into approved channels; do not create a public link unless explicitly permitted by business requirements and security policy.

### Example Java Service Organization

You can isolate the upload workflow into a dedicated service to manage the three steps and avoid mixing file logic with message-sending logic:

~~~java
public interface SlackFileUploader {
    SlackFileReference uploadAndShare(
            String workspaceId,
            String channelId,
            String filename,
            byte[] content,
            String title,
            String initialComment);
}
~~~

`SlackFileReference` is an internal data type that can hold the file ID, title, and permalink returned by Slack. The implementation should:

- Select the bot token matching the workspace installation.
- Verify `files:write` and channel access permissions.
- Call `files.getUploadURLExternal` with the filename and content length.
- POST the bytes to the upload URL.
- Verify the byte transfer result.
- Call `files.completeUploadExternal` to finalize and share.
- Persist the file ID/permalink and upload status.
- Handle errors per stage without logging credentials or the upload URL.

Do not call legacy upload methods if they have been deprecated or retired by Slack in your deployment environment. Use the current external upload flow and verify whether your project's Slack Java SDK version exposes the corresponding methods.

## 5. Required OAuth Permissions for Files

Uploading and sharing files requires the appropriate scopes on the bot token. The standard scope for file write operations is `files:write`. If the backend needs to read file metadata or file contents via the API, an appropriate read scope such as `files:read` may also be needed depending on the specific methods used.

In addition to scopes, the bot needs access to the target channel. Having a token with `files:write` does not mean the bot is allowed to share into every private channel in the workspace. Invite the bot to approved channels and store the channel IDs in routing configuration.

| Operation | What to verify |
|---|---|
| Upload file | Bot token and `files:write` scope |
| Share file to channel | File write scope, valid channel ID, and channel access permission |
| Read file metadata | Read scope matching the called API method |
| Send message with file link | Appropriate messaging permission, usually `chat:write` |
| Display image via external URL | Slack can reach the URL and the content is approved for sharing |

If you both upload a file and send a separate message containing a link or Block Kit layout, you may need both file and messaging permissions. Do not request file read scopes if the application only uploads and shares files without reading metadata afterward.

When adding scopes, update the Slack app configuration and have the workspace reinstall/reauthorize so the new permissions take effect. Verify the actual scopes on the installation before enabling the feature.

## 6. Choosing File Links, Permalinks, or Private URLs

Slack can return multiple URLs in file metadata. Distinguish between them:

- `permalink`: link to the file's page in Slack. Anyone opening it must be authenticated and have access to the corresponding file/channel.
- `url_private`: URL for downloading private content through Slack's authentication mechanism, typically requiring a valid bearer token when called from the backend.
- `permalink_public`: public link available only when the file is publicly shared via Slack's mechanism; do not enable without explicit justification and approval.

Prefer `permalink` when you want recipients to open the file inside Slack. Do not put `url_private` into `image_url` or a public link expecting Slack or users to automatically have download access. When the backend needs to download private content, call the appropriate endpoint with a protected token and enforce access controls.

Do not enable public sharing merely as a workaround when recipients cannot open a file. Instead, check that recipients belong to the right workspace/channel and that the app shared the file to the right destination. If a document must be accessed outside the workspace, use a document storage and sharing system with an approved access policy.

## 7. Sharing Files in Channels or Thread Context

When you complete an upload and share the file with a channel ID, Slack creates the shared item in that channel according to the API's behavior. If the application needs to associate the file with a specific discussion, store the channel ID, file ID, and message/thread metadata if provided by the response.

For thread-based workflows, a controllable pattern is:

1. Post the parent incident message and save both the channel and `ts`.
2. Upload the file and share it to the validated channel.
3. Post a reply in the parent thread using `chat.postMessage` with the parent message's `thread_ts`, including the permalink of the newly uploaded file.
4. Persist the link between the incident, file ID, and message/thread.

Example reply referencing a file:

~~~java
ChatPostMessageResponse reply = methods.chatPostMessage(request -> request
        .channel(channelId)
        .threadTs(parentMessageTs)
        .text("Attached analysis file: <" + filePermalink + "|Open file in Slack>"));

if (!reply.isOk()) {
    throw new SlackMessageException(reply.getError());
}
~~~

This creates a clear reply in the thread with a link to the shared file. If the API or SDK you are using supports attaching files directly to a thread during the complete upload step, check its documentation and schema before using it. Do not add `thread_ts` to a request if the method does not support that field.

Do not send a file to a channel simply because it is the default channel. Obtain the destination from validated configuration and verify that the file is permitted to be shared with all members of that channel.

## 8. Choosing Content Types and File Metadata

Before uploading, determine the filename, MIME type, size, title, and description. These values help recipients understand what the file is and help storage systems manage it properly.

| File type | Examples | Notes |
|---|---|---|
| PDF | Incident reports, meeting minutes | Easy to view and download; inspect for sensitive data before sharing |
| CSV | Event lists, metrics | Avoid unnecessary personal data; check delimiters and encoding |
| PNG/JPEG | Chart images, screenshots | Use an image block if only a preview is needed; upload if the original file is required |
| ZIP | Log bundles or document archives | Inspect contents, enforce size limits, and strip secrets before packaging |
| TXT/JSON | Filtered logs, debug data | Do not upload raw logs containing tokens, cookies, or personal information |

Filenames should be meaningful, avoid confusing characters, and contain no personal data. You can construct the filename from the report type and event ID, such as `incident-INC-4821-summary.pdf`. Never use the filename to carry tokens, emails, or confidential information.

Before uploading:

- Confirm the file is an allowed type.
- Check the size against Slack limits and current workspace policies.
- Verify the MIME type and extension match the actual content.
- Strip credentials, cookies, access tokens, unnecessary personal data, and secrets from logs.
- Compute a checksum if the system needs to verify file integrity during processing.
- Limit retention at the source system if the file is only a temporary artifact.

Do not assume every workspace has the same file limits or retention policies. Handle upload errors based on actual responses and workspace configuration.

## 9. Sensitive Data and Privacy Controls

A Slack channel has diverse members, integrated apps, and varying retention policies. Before sending a file, determine who can view the content once shared. A file posted to a channel is accessible to every authorized member in that channel; never use a public channel for data meant only for an individual or a small group.

Principles to follow:

- Upload only the data recipients need to do their job.
- Redact or strip tokens, passwords, cookies, API keys, and credentials.
- Minimize personal information; mask or aggregate data whenever possible.
- Verify the channel ID and workspace before sharing.
- Do not enable public permalinks or public sharing by default.
- Never write upload URLs, bearer tokens, `url_private`, or sensitive file contents to logs.
- Apply retention and file deletion policies in accordance with organizational data governance if required.
- Handle temporary files on the server securely, restrict permissions, and delete them after the upload completes.

For screenshots, inspect the background, browser tabs, usernames, email addresses, internal URLs, and notifications that might appear outside the main area. For log bundles, filter out secrets and sensitive data before compressing.

## 10. Handling Upload and Sharing Errors

The three-step workflow can fail at each stage. Maintain explicit state so you can resume or retry the exact step that failed.

| Stage | Possible errors | Action |
|---|---|---|
| `files.getUploadURLExternal` | Token missing scope, app not properly installed, request missing `filename`/`length` | Check installation, `files:write`, and request metadata |
| POST bytes | Network error, timeout, expired upload URL, or malformed body | Obtain a new upload URL if needed and resend bytes; do not complete if upload has not succeeded |
| `files.completeUploadExternal` | Invalid file ID, upload incomplete, channel lacks access permission | Check file ID, upload status, and channel membership |
| Share succeeded but notification message failed | Slack already has the file, but the separate message failed to send | Keep the file reference and retry the message separately if appropriate |
| Timeout after complete | Unsure whether the file was finalized/shared | Reconcile file metadata or upload state before creating a new file |

Do not blindly retry the entire workflow if only one step failed. For example, if the byte upload succeeded but the complete request timed out, fetching a new upload URL and re-uploading may create duplicate files. Persist the file ID, per-step status, and internal request details for reconciliation.

Use bounded retries with backoff and jitter for transient network errors. If Slack returns HTTP 429, respect `Retry-After` when provided in the response. Errors caused by missing scopes, nonexistent channels, or invalid files require fixing the root cause before retrying.

## 11. Testing Links, Image Blocks, and File Uploads

Decouple the formatter, URL resolver, file uploader, and Slack API client so they can be tested independently. Use a mock HTTP server for upload requests and mock the Slack SDK for API responses.

### Testing Report Links

- URLs are constructed from configured hostnames and routes.
- Only HTTPS is used in production environments.
- Links contain no access tokens or sensitive data.
- Unauthorized recipients are rejected by the source system.
- `unfurl_links` and `unfurl_media` are set appropriately for the data sensitivity.

### Testing Image Blocks

- `image_url` is an HTTPS URL reachable by Slack.
- `alt_text` accurately describes the image.
- URLs do not originate from arbitrary input or disallowed hostnames.
- Private images are not unintentionally exposed via public URLs.
- The Block Kit payload is valid and includes message-level fallback `text` where needed.

### Testing File Uploads

- `files.getUploadURLExternal` receives the exact `filename` and `length` in bytes.
- The backend extracts the file ID and upload URL accurately from the response.
- The upload request sends raw bytes rather than a JSON wrapper.
- `files.completeUploadExternal` is called only after the byte upload succeeds.
- The file is shared to the correct channel ID.
- The permalink is taken from the response, not constructed manually.
- Errors at each step update state cleanly and do not create duplicate files on retry.
- Logs do not contain upload URLs, tokens, or sensitive content.

Use a test workspace and test channel for live sharing tests. Do not upload test files to production channels, as files may persist under workspace retention policies even if the notification message is later deleted.

## 12. Monitoring and Operations

Write structured logs containing the internal event ID, workspace ID, channel ID, content type, file ID (if permitted), per-step status, and processing duration. Never log access tokens, refresh tokens, webhook URLs, upload URLs, or `url_private`.

Metrics to track:

- Number of report links sent and access errors reported.
- Number of image blocks rejected by Slack or failing to load.
- Number of file uploads started, completed, failed, and requiring reconciliation.
- Upload latency broken down by file size.
- Error counts by API stage and Slack error code.
- Number of files shared per destination.
- Retry counts and duplicate files detected.

If a file is a temporary artifact, you can persist the association between the Slack file ID and the business record for lifecycle management. Do not delete a file solely because the associated message was deleted if recipients still need the file; conversely, do not retain files indefinitely if policy requires cleanup.

## 13. Decision Examples for Three Scenarios

### Scenario A: Continuously Updated KPI Report

The dashboard updates every few minutes and recipients need to see the latest numbers. Send an authenticated link to the dashboard along with the notification timestamp. Do not repeatedly upload PDFs on every refresh since recipients can open the dashboard for the current view.

### Scenario B: Alert Chart Requiring Immediate Visibility

A latency spike chart helps the on-call engineer spot the trend immediately. Use an image block with a Slack-accessible image URL and `alt_text` describing the anomaly. Include a link to the detailed dashboard so the engineer can filter by service and time window.

### Scenario C: Incident Report Requiring Archiving and Handoff

The operations team needs a PDF or CSV to attach to the incident record. Upload the file using the external upload flow, share it to an approved channel, and send a message containing a description and permalink. Store the file ID and incident ID for future reconciliation.

## 14. Checklist Before Sharing Content

- [ ] Selected link, image block, or file based on recipient goals.
- [ ] Report links use HTTPS, enforce authentication, and contain no secrets.
- [ ] Previews/unfurling are controlled according to data sensitivity.
- [ ] Image blocks have a Slack-accessible `image_url` and meaningful `alt_text`.
- [ ] Private images are not unintentionally exposed via public URLs.
- [ ] Files are uploaded using `files.getUploadURLExternal`, byte transfer, and `files.completeUploadExternal`.
- [ ] Bot token has `files:write` and access to the target channel.
- [ ] File ID and permalink are taken from Slack's response.
- [ ] Private URLs are not treated as public URLs.
- [ ] Filename, MIME type, size, and file contents are validated.
- [ ] Credentials and personal data are scrubbed before sharing.
- [ ] Per-step retry and timeout reconciliation mechanisms are in place.
- [ ] Tested in a sandbox workspace/channel.
- [ ] Logs contain no tokens, upload URLs, or sensitive data.

Report links work best when content must remain managed in the source application; image blocks work best for immediate inline viewing; file uploads work best when recipients need a document stored in Slack. By enforcing permissions in both the source system and workspace, using the current upload API, protecting URLs, and handling each stage separately, a Java/Spring application can deliver the right content to the right recipients without leaking data or creating duplicate files.
