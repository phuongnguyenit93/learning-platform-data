# files:write and Conditions for Sharing Files into Conversations

A Slack app can upload files to a workspace and share them into channels or conversations using the Slack Web API. The `files:write` permission allows the app to perform file write operations, but having this scope alone does not guarantee that a file can be shared everywhere. The application must also use the correct installation, have access to the target conversation, and complete the upload workflow before the file appears in the conversation.

With the current API, the upload workflow consists of three stages: requesting an upload URL and file ID, sending the file bytes to that URL, and calling `files.completeUploadExternal` to finalize and specify where to share. As of November 12, 2025, Slack has sunset the legacy `files.upload` method; new applications must use this external upload flow.

## 1. What Permissions Does `files:write` Grant?

`files:write` is an OAuth scope used to upload, edit, and delete files managed by a Slack app. This scope is supported for both bot tokens and user tokens. For modern Slack apps, `files:write` replaces the legacy scopes `files:write:user` and `files:write:bot`.

Related methods include:

| Method | Purpose | Primary scope |
|---|---|---|
| `files.getUploadURLExternal` | Request a temporary upload URL and file ID | `files:write` |
| `files.completeUploadExternal` | Finalize upload and optionally share file to a conversation | `files:write` |
| `files.delete` | Delete a file subject to API permissions and conditions | `files:write` |
| `files.info` | Read file metadata | `files:read` |
| `files.list` | List files using supported filters | `files:read` |

If the application only needs to upload and share files, `files:write` is usually sufficient. Only add `files:read` when you need to read metadata, list, or download shared files. Do not request read permissions simply because the application performs uploads.

A scope is an app/token-level permission, whereas the ability to share into a specific conversation depends on conversation access permissions. `files:write` does not make the bot a member of every channel and does not bypass workspace privacy policies.

## 2. Distinguishing File Upload from File Sharing

Uploading and sharing are two distinct logical steps:

- **Upload:** transferring the byte content to Slack's file service. Slack returns a file ID to identify the file in the workspace.
- **Share:** finalizing the upload and specifying the destination conversation. This is when Slack associates the file with the channel or conversation the application wants to share it into.

If neither `channel_id` nor `channels` is passed when calling `files.completeUploadExternal`, the file remains private and is not shared into any channel. Receiving HTTP 200 from the upload URL only confirms that the bytes were received; it does not mean the file has appeared in the conversation.

```mermaid
flowchart TD
    A[Java/Spring application has file] --> B[files.getUploadURLExternal]
    B --> C[Receive upload_url and file_id]
    C --> D[POST bytes to upload_url]
    D --> E{HTTP upload succeeded?}
    E -->|No| F[Record upload error]
    E -->|Yes| G[files.completeUploadExternal]
    G --> H{Valid share target provided?}
    H -->|No| I[File remains private]
    H -->|Yes| J[File shared to conversation]
```

If the `files.completeUploadExternal` step is skipped, the upload and its associated metadata are discarded; Slack does not treat the file as a completed file ready for sharing.

## 3. Conditions for an App to Share Files into a Conversation

Before uploading, determine the destination and verify the following conditions:

1. The Slack app is installed in the exact workspace containing the conversation.
2. The token belongs to that installation and holds the `files:write` scope.
3. The bot user or user token owner has access to the target conversation. The API may return `no_permission` if the app is not a member of the conversation where the file is being posted. For private channels, the bot must be added to the channel; installing the app in the workspace does not automatically add the bot to all private channels.
4. The workspace and channel allow file sharing under administrative policies, file type rules, and size limits.
5. The actor does not belong to a group restricted from uploading/sharing by Slack; for example, external guests may be denied.
6. The channel ID or target list has been validated and allowlisted by the application; never accept arbitrary channels from clients.

When permissions or membership are missing, the API may return errors such as `no_permission`, `not_in_channel`, `channel_not_found`, `posting_to_channel_denied`, or `missing_scope`. Do not try to resolve these errors with repeated retries; fix the installation, scope, membership, or workspace policy instead.

### Public Channels and Private Channels

For public channels, the app still needs a valid installation and conversation access as required by the method; do not assume `files:write` permits posting to every public channel. For private channels, the bot must be a member of the channel to access and share files there. Someone authorized to invite bots must add the bot user to the channel according to workspace policy.

Do not infer access permissions from the fact that a user can see a channel in the Slack client. A bot token and a user token represent different identities; permissions of the currently logged-in member are not automatically inherited by the bot.

### Direct Messages and User Conversations

The `channels` parameter of `files.completeUploadExternal` can accept a list of channel IDs or user IDs per the API reference. When sharing to a user, verify the exact user/conversation that the token is authorized to access and test in a sandbox workspace. Do not broadcast sensitive files to multiple targets simply because the API accepts a list of IDs.

## 4. Current External Upload Workflow

### Step 1: Request an Upload URL

Call `files.getUploadURLExternal` with two required parameters:

- `filename`: the display filename.
- `length`: the file size in bytes, not characters or kilobytes.

You can also pass `alt_txt` to describe an image for screen readers. For snippets, you can use `snippet_type` to declare the syntax language when appropriate.

A successful response contains:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/EXAMPLE_TICKET",
  "file_id": "F0123456789"
}
```

`upload_url` is a temporary URL for sending bytes. Treat this URL as sensitive information during the upload window: do not write the full URL to logs, traces, or exceptions.

### Step 2: Send Bytes to the Upload URL

Send an HTTP POST to the `upload_url` you received. Slack supports sending raw bytes or multipart form data. For raw bytes, use `Content-Type: application/octet-stream` with the file contents as the body. Do not call a Slack Web API endpoint in this step, and do not attach the bot token to the upload URL request; authorization was already established when requesting the upload URL.

Slack processes the file via an asynchronous job handler. Check the HTTP status of the upload request: an HTTP 200 response indicates the content was received successfully; any other status must be treated as an upload failure.

### Step 3: Finalize and Share

Call `files.completeUploadExternal` with the `files` array containing the file ID obtained in Step 1 and an optional title. To share, pass `channel_id` or `channels`. You can add `initial_comment` to introduce the file in the conversation.

You do not need to wait a fixed interval for Slack to finish processing the file before calling complete. Call `files.completeUploadExternal` right after the byte upload succeeds; the method handles waiting for file processing tasks to finish. If you do not call this method, the file and its metadata are discarded.

`files.completeUploadExternal` must be called only once per upload. Design upload state tracking to avoid duplicate completion calls during retries or response timeouts.

## 5. Sharing Files to One Channel, Multiple Channels, or a Thread

`files.completeUploadExternal` provides routing parameters:

| Parameter | Usage | Notes |
|---|---|---|
| `channel_id` | Share the file into a single channel | If omitted, the file remains private |
| `channels` | Comma-separated list of channel IDs or user IDs | Maximum of 100 destinations per request |
| `thread_ts` | Share the file as a reply in a thread | Must use the parent message timestamp and specify a single channel |
| `initial_comment` | Message introducing the file in the conversation | If `initial_comment` is present, the `blocks` field is ignored |
| `blocks` | JSON array of rich text blocks, passed as a URL-encoded string | Used only when `initial_comment` is not provided |

The method also offers `username`, `icon_url`, and `icon_emoji` options to customize the display identity of the share message; these fields require the `chat:write.customize` scope. Request that scope only if the product genuinely needs custom identity and workspace policy permits it.

When sharing into a thread, `thread_ts` must be the `ts` of the parent/root message, not the timestamp of a reply. Use only a single channel for thread operations; do not combine a thread request with a multi-channel list. Slack timestamps should be preserved intact as strings.

Example of sharing a file to a channel with an introductory comment:

```json
{
  "files": [
    {"id": "F0123456789", "title": "deployment-report.pdf"}
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Production deployment report is ready."
}
```

Example of sharing a file into a thread:

```json
{
  "files": [
    {"id": "F0123456789", "title": "incident-log.txt"}
  ],
  "channel_id": "C0123456789",
  "thread_ts": "1712345678.000200",
  "initial_comment": "Filtered logs for further investigation."
}
```

If you need to share one file across multiple channels, use `channels` with allowlisted IDs and verify access permissions for each destination. Do not use a multi-channel list when replying in a thread.

## 6. Private Files and Read Permissions After Upload

If `channel_id` is not specified when completing the upload, the file remains private. Merely possessing a file ID does not mean every workspace member can view the file. Reading the file depends on its sharing status and the user/app's permissions.

`files:write` does not imply `files:read`. If the application needs to fetch metadata or read/download a file after sharing, consider the `files:read` scope and corresponding methods such as `files.info`. A bot token can only access file information in conversations the bot has been added to and has visibility into.

Do not call `files.sharedPublicURL` or create public links just to make files easier to access. Enable public sharing only when explicitly permitted by business needs and data policy. For internal files, keep sharing scoped to approved conversations.

## 7. Java/Spring Integration Example with the Slack SDK

The following example illustrates uploading a file from a local path and sharing it to a channel. Model/request builder names may vary slightly depending on the `slack-api-client` version in use; check against your pinned dependency.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.files.FilesGetUploadURLExternalResponse;
import com.slack.api.methods.response.files.FilesCompleteUploadExternalResponse;
import com.slack.api.methods.request.files.FilesCompleteUploadExternalRequest;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class SlackFileUploader {
    private final MethodsClient methods;
    private final HttpClient http = HttpClient.newHttpClient();

    public SlackFileUploader(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String uploadAndShare(
            Path path,
            String channelId,
            String title,
            String comment) throws Exception {

        String filename = path.getFileName().toString();
        long fileLength = Files.size(path);

        FilesGetUploadURLExternalResponse ticket =
            methods.filesGetUploadURLExternal(req -> req
                .filename(filename)
                .length(Math.toIntExact(fileLength)));

        if (!ticket.isOk()) {
            throw new IllegalStateException(
                "Cannot get Slack upload URL: " + ticket.getError());
        }

        HttpRequest uploadRequest = HttpRequest.newBuilder()
            .uri(URI.create(ticket.getUploadUrl()))
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofFile(path))
            .build();

        HttpResponse<String> uploadResponse = http.send(
            uploadRequest, HttpResponse.BodyHandlers.ofString());

        if (uploadResponse.statusCode() != 200) {
            throw new IllegalStateException(
                "Slack file bytes upload failed with HTTP "
                    + uploadResponse.statusCode());
        }

        FilesCompleteUploadExternalResponse completed =
            methods.filesCompleteUploadExternal(req -> req
                .files(List.of(
                    new FilesCompleteUploadExternalRequest.FileDetails(
                        ticket.getFileId(), title)))
                .channelId(channelId)
                .initialComment(comment));

        if (!completed.isOk()) {
            throw new IllegalStateException(
                "Cannot complete Slack file upload: " + completed.getError());
        }

        return completed.getFiles().get(0).getId();
    }
}
```

In this example, `MethodsClient` already holds the bot token to call the two Web API methods. The request sending bytes to `upload_url` carries only the file content and `Content-Type`; do not attach the bot token to the upload URL. `Math.toIntExact` catches file lengths that exceed the integer range accepted by the request builder.

This is an integration skeleton that should be adapted to your SDK version and application policies. In production, add timeouts, size limits, file type validation, `InterruptedException` handling, error classification, and per-stage state persistence. Do not log `ticket.getUploadUrl()` or the bot token. Do not expose local file paths or sensitive content in exceptions.

For large files, avoid loading the entire content into a `byte[]` unnecessarily; `BodyPublishers.ofFile(path)` lets the HTTP client stream the file from its path. The `length` sent to Slack must still be the exact byte count of the file.

## 8. Stage-by-Stage Error Handling

Errors can occur when requesting the URL, sending bytes, or completing the share. Record the stage and error code to handle each properly.

| Stage | Error / symptom | Possible cause | How to handle |
|---|---|---|---|
| Request upload URL | `missing_scope` | Token lacks `files:write` | Grant the proper scope, reinstall the app, and use the new token |
| Request upload URL | `file_uploads_disabled` | Workspace has disabled uploads | Consult workspace admin or choose an approved sharing flow |
| Request upload URL | `file_upload_size_restricted` | File exceeds workspace limit | Reduce size or use approved storage |
| Request upload URL | `file_type_not_allowed` | File type is blocked by policy | Check MIME/type and workspace allowlist |
| Send bytes | Non-200 HTTP status | Expired URL, invalid body, or upload service issue | Record the upload attempt and request a new URL per retry policy |
| Finalize | `file_not_found` | File ID is invalid or upload was not completed | Check the upload step outcome and ticket/file ID |
| Finalize | `not_in_channel` | Bot/user token owner is not a member of the conversation | Add the bot to the channel or choose a valid destination |
| Finalize | `no_permission` / `posting_to_channel_denied` | Token or policy disallows sharing | Verify installation, permissions, and workspace policy |
| Finalize | `channels_limit_exceeded` | List exceeds 100 destinations | Split into controlled share batches or reduce destination count |
| Any Web API stage | HTTP 429 / `ratelimited` | Rate limit exceeded | Respect `Retry-After`, apply backoff, and bound retries |

Some workspaces only allow images, block specific file extensions, or disable uploads over Slack Connect. External guests may also be denied upload/share privileges. These errors reflect permission or policy restrictions, not transient network issues that retries can fix.

## 9. Retries, Upload State, and Avoiding Duplicate Shares

Because the upload flow involves multiple operations, internal state should be persisted. Example states:

```text
NEW
  -> URL_ISSUED
  -> BYTES_UPLOADED
  -> SHARE_COMPLETED

Failure at any step -> FAILED or UNKNOWN for reconciliation
```

Store an internal correlation ID, filename, size, target workspace/channel, Slack file ID, and per-stage status. Do not store the upload URL or token in logs; if you must store the URL temporarily to resume a job, protect it like a secret and give it a short expiration.

Retry guidelines:

1. If `files.getUploadURLExternal` is rate-limited, wait according to `Retry-After` and request a new ticket per policy.
2. If POSTing bytes fails, do not call complete as if the upload succeeded. Determine whether the ticket is still usable or a new URL is required.
3. If the byte upload succeeded but the `files.completeUploadExternal` response timed out, the state may be ambiguous. Do not call complete indefinitely since it is meant to be called once; reconcile using the file ID and `files.info` if the token has `files:read`, or follow an internal incident reconciliation procedure.
4. Mark `SHARE_COMPLETED` only when the complete response confirms success.
5. If the same file must go to multiple channels, decide explicitly whether to use `channels` in one complete call or run separate sharing steps as supported by the API; avoid creating redundant uploads.

Do not treat HTTP 200 on the byte POST step as `SHARE_COMPLETED`. Only the complete step confirms finalization and sharing to the requested destinations.

## 10. Sharing Files in Threads and Linking to Messages

When you want the file to appear as a thread reply, pass `thread_ts` to `files.completeUploadExternal` alongside `channel_id`. The timestamp must be the `ts` string of the parent message in the same channel. Do not pass the timestamp of the latest reply, and do not specify multiple channels in a thread operation.

The response from `files.completeUploadExternal` returns details of the finalized file, but you should not assume it always returns a message `ts` usable for `chat.update`. If the business flow needs a message that can be updated or tracked by timestamp, post a separate message via `chat.postMessage` after the file is shared and save `channel` and `ts` from that response.

When using `initial_comment`, it introduces the file in the conversation. If you need a rich layout, the API offers a `blocks` parameter; however, when `initial_comment` is provided, `blocks` is ignored. Choose one or the other depending on presentation requirements.

## 11. File and User Data Security

Files may contain logs, screenshots, reports, customer data, or credentials. Before sharing, the application should:

- Verify that the requester is authorized to share the file and post to the target conversation.
- Allowlist channel IDs by notification type and environment.
- Validate file type, size, and data policies; do not rely solely on filename extensions to conclude content is safe.
- Scrub tokens, passwords, secrets, and unnecessary personal data from logs or attachments.
- Avoid exposing files via public URLs without explicit approval.
- Protect bot tokens, upload URLs, and sensitive metadata; never write them to logs or telemetry.
- Review channel membership, especially for private channels and Slack Connect.
- Enforce retention limits and file deletion workflows according to organizational data policies.

Slack scans files before making them available to users. Processing time may scale with file size; applications should monitor status and handle uploads asynchronously rather than assuming every file is available instantaneously. Platform scanning does not replace data inspection and authorization checks on the application side.

### Sharing Image Files and Alternative Text

For images, you can pass `alt_txt` when requesting the upload URL to provide a description for screen readers. Per the API reference, the description has a limit of 1,000 characters. Provide meaningful descriptions rather than repeating the filename or leaving it blank when the image conveys essential information.

## 12. Testing

Tests must distinguish between a successful byte upload and a successful file share.

- **Scope:** tokens lacking `files:write` must receive a clear error; the app must not request scopes beyond its needs.
- **Length:** `length` must equal the exact byte count, including for Unicode or binary files.
- **Upload bytes:** POST to the exact URL using the proper HTTP method and content type; verify HTTP 200.
- **Completion:** call `files.completeUploadExternal` only after a successful upload, and only once per ticket.
- **Channel share:** the file appears in the configured target channel.
- **Private channel:** an uninvited bot must be rejected; after adding the bot and granting permissions, retest in a sandbox.
- **No destination passed:** completing an upload without a channel leaves the file private.
- **Thread:** using a valid parent `ts` ensures the file lands in the right thread.
- **Multiple destinations:** test the 100-channel/user ID limit and verify permissions on each target.
- **Policy:** simulate blocked file types, disabled uploads, oversized files, and Slack Connect upload restrictions.
- **Retry:** simulate HTTP 429, timeout after byte upload, and timeout during completion; verify no duplicate shares occur.
- **Security:** verify tokens, upload URLs, file contents, and local paths never appear in logs.
- **Accessibility:** images carry meaningful `alt_txt` and file introduction comments are clear.

In unit tests, mock `MethodsClient` and the HTTP client to verify the three-stage order, file ID, channel ID, thread timestamp, and state transitions. In integration tests, use a sandbox workspace/channel; never test with sensitive files or spam production channels.

## 13. Key Takeaways

`files:write` permits an app to upload and manipulate files, but sharing still depends on installation, membership, conversation access, and workspace policies. The current standard flow is `files.getUploadURLExternal` → POST bytes → `files.completeUploadExternal`. Omitting the channel during completion leaves the file private; passing `channel_id` or `channels` shares it into conversations.

With Java/Spring, retain the file ID and per-step status, verify exact byte lengths, protect upload URLs and tokens, finalize only after upload succeeds, use the parent `thread_ts` for threads, and never blindly retry completion. These practices ensure files reach the right conversations while avoiding duplicate shares and data leaks.

## References

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: files:write scope](https://docs.slack.dev/reference/scopes/files.write/)
- [Slack: files:read scope](https://docs.slack.dev/reference/scopes/files.read/)
- [Slack: files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: files.upload deprecation and sunset](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
- [Slack Java SDK: Releases](https://github.com/slackapi/java-slack-sdk/releases)
