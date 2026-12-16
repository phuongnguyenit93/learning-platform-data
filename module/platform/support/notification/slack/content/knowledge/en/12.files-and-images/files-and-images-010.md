# Migrating Away from the Retired `files.upload`

Slack discontinued support for the `files.upload` method on November 12, 2025. Java/Spring applications still calling the legacy method must migrate to the three-step external file upload workflow: request an upload URL with `files.getUploadURLExternal`, send bytes to that URL, and finalize and share the file with `files.completeUploadExternal`. This is Slack's modern flow separating upload authorization, file data transfer, and file publication within the workspace.

In notification applications, the migration must preserve the exact sequence and state of each step. Obtaining an upload URL does not mean the file has been shared; transferring bytes successfully also does not finalize the file until `files.completeUploadExternal` is called. If the final step is skipped, the file may not appear in the channel and incomplete upload data will be purged by Slack after a period of time.

```mermaid
flowchart TD
    A[File in application] --> B[files.getUploadURLExternal]
    B --> C[upload_url and file_id]
    C --> D[POST file bytes to upload_url]
    D --> E{Upload succeeded?}
    E -->|No| F[Classify upload error]
    E -->|Yes| G[files.completeUploadExternal]
    G --> H{Slack finalized?}
    H -->|No| I[Retry complete step if appropriate]
    H -->|Yes| J[File published per share parameters]
```

## 1. Why Must `files.upload` Be Retired?

`files.upload` used to be a single-step method for sending file content to Slack, optionally with a channel and comment. Slack ended support for this method on November 12, 2025. Applications that continue calling the legacy endpoint will fail and cannot rely on retries to recover because the endpoint is discontinued.

The replacement flow separates into three independent operations:

| Step | Method or target | Responsibility |
|---|---|---|
| 1 | `files.getUploadURLExternal` | Request `upload_url` and `file_id` for a file with known name and size |
| 2 | HTTP POST to `upload_url` | Transfer file content to Slack's upload service |
| 3 | `files.completeUploadExternal` | Finalize the file, supply metadata, and optionally share to a channel |

The methods in Steps 1 and 3 are Slack Web API calls requiring appropriate tokens and scopes. The URL in Step 2 is an upload URL returned by Slack; the application sends the file to this URL according to the specified upload protocol. Never call the legacy `files.upload` endpoint at any step.

Separating steps lets Slack pre-allocate an upload target for a specific file. The application can stream bytes through an HTTP upload service without stuffing the entire file into a Web API JSON request. Afterward, the completion step confirms the file was uploaded and tells Slack how to publish it.

## 2. Preparing Scopes and File Data

A bot or user token needs the `files:write` scope to perform the upload workflow. If the application shares files into a channel, the token must also have access to the destination channel; bots usually need to be invited to private channels. Confirm that the Slack app is installed in the target workspace and that the token in use belongs to that workspace.

Before requesting an upload URL, the application needs:

- The display filename, e.g., `payment-report-2026-12.csv`.
- The file size in bytes.
- The path or stream source containing the file content.
- The content type (MIME type) if setting upload headers.
- The target channel if sharing immediately after upload.
- An accompanying comment or context if needed.

The size must be the byte count of the actual content, not the character length of the filename or text content. For files on disk, use `Files.size(path)`. For streams, determine the length upfront or stage to a temporary file with a known size before calling the API.

Example:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("reports", "payment-report.csv");
String filename = file.getFileName().toString();
long length = Files.size(file);
```

Do not assume every workspace shares the same size limits. Maximum file size, allowed file types, and storage policies may depend on workspace settings, service tier, or administrative controls. Check Slack's current limits and enforce lower internal limits if needed.

## 3. Step 1: Requesting a URL with `files.getUploadURLExternal`

Call `files.getUploadURLExternal` with `filename` and `length`. Slack returns two key values:

- `upload_url`: temporary URL used to transfer the file's bytes.
- `file_id`: ID representing the file during the upload workflow and used in the completion step.

Illustrative request:

```json
{
  "filename": "payment-report.csv",
  "length": 18432
}
```

Illustrative response:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/example-temporary-url",
  "file_id": "F0123456789"
}
```

The URL and ID in the example are not usable values. The application must use the exact values returned by Slack, never fabricating URLs or file IDs.

Example using the Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;

import java.nio.file.Files;
import java.nio.file.Path;

public class SlackUploadCoordinator {
    private final MethodsClient methods;

    public SlackUploadCoordinator(MethodsClient methods) {
        this.methods = methods;
    }

    public UploadTicket requestUpload(Path path) throws Exception {
        String filename = path.getFileName().toString();
        long length = Files.size(path);

        var response = methods.filesGetUploadURLExternal(request -> request
            .filename(filename)
            .length(length)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack did not issue upload URL: " + response.getError()
            );
        }

        return new UploadTicket(
            response.getUploadUrl(),
            response.getFileId(),
            filename,
            length
        );
    }

    public record UploadTicket(
        String uploadUrl,
        String fileId,
        String filename,
        long length
    ) {}
}
```

This illustrative snippet uses the Slack Java SDK; builder signatures and response types should be verified against your project's pinned dependency version. Consider this step successful only when the response has `ok: true` and non-empty `upload_url` and `file_id`.

`upload_url` is a short-lived capability URL authorizing upload. Never log the full URL or put it into exceptions, metric labels, or tickets. Do not store it longer than necessary. If persisting state so a worker can resume after a restart, protect the URL like a temporary secret and give it an expiration.

## 4. Step 2: POSTing File Content to `upload_url`

After obtaining `upload_url`, the application sends the file content via HTTP POST to that exact URL. This is a file data upload request, not a standard Web API method call. Under the multipart upload pattern, the file part uses the field name `file`:

```bash
curl -F file=@payment-report.csv "$UPLOAD_URL"
```

`UPLOAD_URL` in the example must be the URL just issued by Slack. Do not add the bot token to the `Authorization` header of the upload URL request; the token is used on Web API methods to request the URL and finalize the file. The upload URL itself carries the authorization needed for the upload operation. Avoid printing this URL to terminal logs or observability systems.

Example using Spring `RestClient` with multipart form data:

```java
import java.nio.file.Path;

import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

public class SlackFileBytesUploader {
    private final RestClient uploadClient;

    public SlackFileBytesUploader(RestClient.Builder builder) {
        this.uploadClient = builder.build();
    }

    public void upload(Path path, String uploadUrl) {
        MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
        parts.add("file", new FileSystemResource(path));

        uploadClient.post()
            .uri(uploadUrl)
            .contentType(MediaType.MULTIPART_FORM_DATA)
            .body(parts)
            .retrieve()
            .toBodilessEntity();
    }
}
```

Spring requires a matching multipart message converter; Spring Boot's default `RestClient.Builder` usually configures the necessary converters. If your application customizes converters, verify that actual requests emit proper multipart boundaries and a `file` part. For large files, prefer transferring via a `Resource` or stream rather than reading the entire file into `byte[]` to avoid increasing memory pressure.

Proceed to the completion step only when the upload endpoint returns an HTTP success status per Slack's contract. The upload response may not be Slack Web API JSON and does not necessarily contain an `ok` field; do not reuse a `chat.postMessage` response parser for this request.

If the upload fails, record the state and error category. Do not call `files.completeUploadExternal` for a file that was not completely uploaded. For timeouts, the outcome may be ambiguous; check the response or state per your workflow capabilities before resending bytes. Never post a new file message in the channel simply to mask an upload failure.

## 5. Step 3: Finalizing with `files.completeUploadExternal`

Once the byte upload succeeds, call `files.completeUploadExternal`. The request must provide the `file_id` obtained in Step 1. You can supply `title` to set the display heading, `channel_id` to share the file into a channel, and `initial_comment` to add accompanying text.

Illustrative JSON payload:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "December Payment Report"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Reconciliation report is ready for the on-call team to review."
}
```

`files` is the list of uploaded files. For a single file, the list has one element; when uploading multiple files, each entry must reference its corresponding `file_id`, and all of those files must have been uploaded successfully prior to completion. Never pass filenames in place of `id`.

Example with the Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.request.files.FilesCompleteUploadExternalRequest;

import java.util.List;

public class SlackFileCompletion {
    private final MethodsClient methods;

    public SlackFileCompletion(MethodsClient methods) {
        this.methods = methods;
    }

    public void complete(
        String fileId,
        String title,
        String channelId,
        String initialComment
    ) throws Exception {
        var file = FilesCompleteUploadExternalRequest.FileSummary.builder()
            .id(fileId)
            .title(title)
            .build();

        var response = methods.filesCompleteUploadExternal(request -> request
            .files(List.of(file))
            .channelId(channelId)
            .initialComment(initialComment)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack did not finalize file: " + response.getError()
            );
        }
    }
}
```

The `FileSummary` type and request construction may differ across Slack Java SDK versions. Check the generated request models in your project's dependencies; the core API fields remain `files`, `channel_id`, and `initial_comment`. Mark completion only when the response contains `ok: true`.

If `channel_id` is omitted, do not assume the file will automatically appear in the notification channel. Clarify the sharing goal and pass parameters according to the API contract. To share into a private channel, the bot must have channel access. If you need to attach the file to a thread, verify that your method and SDK version support the thread parameter before using it; never add unaccepted fields on your own.

## 6. Difference Between Uploading Bytes and Sharing Files

The three steps represent three distinct states:

| State | What happened | Shared into the channel yet? |
|---|---|---|
| URL issued | Slack created an upload ticket and `file_id` | No |
| Bytes uploaded | File content was transferred to the upload service | Sharing not yet finalized |
| Complete succeeded | Slack finalized the file with metadata and share parameters | Yes, if the request specified a valid channel |

This distinction is vital when designing retries. If Step 1 succeeds and Step 2 fails, resume or issue a new upload ticket based on actual state. If Step 2 succeeds and Step 3 fails, you do not necessarily need to re-upload the file; you can retry the completion step with the same `file_id` if the upload ticket is still valid and Slack accepts it. If the ticket expired or the file upload was incomplete, restart the workflow from requesting a URL.

When `files.completeUploadExternal` succeeds, the response can include details of the finalized file. Save the file ID and necessary metadata for future reference. If the application needs a download URL or file permalink, use the fields returned by Slack or an appropriate method; never infer public URLs from a file ID.

## 7. Migrating from `files.upload` to the New Three Steps

Do not replace the legacy endpoint with a single isolated call to `files.getUploadURLExternal`. Migrate the entire flow and state model.

| Legacy approach | Modern approach |
|---|---|
| `files.upload` accepts file and sharing params in one request | `files.getUploadURLExternal` issues URL and file ID |
| Upload body attached to legacy Web API request | POST file bytes to `upload_url` |
| Legacy method finalizes and shares file | `files.completeUploadExternal` finalizes and shares |
| Single request outcome | Three separate outcomes to track individually |
| Retry entire legacy request | Per-step retry driven by persisted state |

Migration checklist:

1. Find every call site of `files.upload` in code, jobs, scripts, and internal libraries.
2. Upgrade the Slack SDK to a version supporting both external upload methods, or call the Web API via an HTTP client if the SDK lacks wrappers.
3. Verify the app holds `files:write` and access permissions to target channels.
4. Separate URL request, byte upload, and completion logic into steps with distinct outcomes.
5. Convert file sizes to bytes and verify file existence/readability before requesting a URL.
6. Never send bot tokens to the upload URL; protect the temporary URL like a secret.
7. Report success status only after `files.completeUploadExternal` returns `ok: true`.
8. Add per-step retry handling and duplicate file/message prevention.
9. Test with small files, large files, Unicode filenames, public channels, and private channels.
10. Remove `files.upload` invocation code once all callers have migrated and verify no legacy path remains.

Never keep a silent fallback to `files.upload` when the new flow fails. The legacy endpoint is discontinued; a fallback only complicates diagnostics and keeps dead code alive.

## 8. Service Organization in Java/Spring Applications

Divide responsibilities into small components:

- `SlackUploadUrlClient`: calls `files.getUploadURLExternal` and obtains `upload_url`, `file_id`.
- `SlackFileBytesUploader`: sends the file to the upload URL via an HTTP client.
- `SlackUploadCompletionClient`: calls `files.completeUploadExternal` to finalize and share.
- `SlackFileUploadService`: orchestrates the three steps and persists state.
- `FilePolicyValidator`: validates file type, size, name, and sharing permissions before uploading.

An internal interface can decouple business logic from the Slack SDK:

```java
public interface SlackFileUploadService {
    UploadedFile uploadAndShare(
        java.nio.file.Path path,
        String channelId,
        String title,
        String initialComment
    );
}

public record UploadedFile(
    String fileId,
    String filename,
    String channelId,
    String title
) {}
```

The orchestrating service should not hold a database transaction open while uploading a large file. Record the job state, commit, execute HTTP requests, and update outcomes step by step. If the process stops midway, a worker can read the state to determine whether a URL was already issued or bytes were already uploaded.

## 9. State Management and Resiliency

An upload state table may contain:

| Field | Meaning |
|---|---|
| `upload_job_id` | Internal job ID |
| `event_id` | Associated business event |
| `workspace_key` | Target Slack workspace |
| `filename` | Validated filename |
| `file_size_bytes` | Content size in bytes |
| `file_id` | Slack-issued ID |
| `upload_url_secret_ref` | Reference storing temporary URL if resumption is needed |
| `status` | Current state across the three steps |
| `attempt_count` | Attempt counter per step |
| `channel_id` | Target channel if sharing |
| `completed_at` | Timestamp when Slack finalized |
| `last_error_code` | Most recent error code |

You can use states such as `PENDING`, `URL_ISSUED`, `BYTES_UPLOADED`, `COMPLETED`, `RETRY_WAIT`, `FAILED`, and `UNKNOWN`. Each state must clearly specify the next action. Never store `upload_url` in standard log columns; if persistence is strictly required for worker resumption, encrypt it or use a temporary secret store with restricted read access and a short TTL.

Example recovery flow:

| State before interruption | When worker resumes |
|---|---|
| `PENDING` | Request a new URL |
| `URL_ISSUED` | If the URL is still valid and the source file is intact, attempt upload; if expired, request a new URL |
| `BYTES_UPLOADED` | Attempt `files.completeUploadExternal` with the saved `file_id` |
| `COMPLETED` | Do not re-upload; return the completed result |
| `UNKNOWN` | Reconcile the response or inspect state before creating a new upload |

To avoid duplicate files, each `event_id` or `upload_job_id` should have a unique constraint internally. This constraint prevents workers from creating multiple jobs for the same event; Slack does not automatically make the upload workflow idempotent on that internal key.

## 10. Step-by-Step Error Handling

Do not lump every failure into "Slack upload failed". Each step has different error types and recovery paths.

| Step | Possible errors | Resolution |
|---|---|---|
| Request URL | `missing_scope`, `invalid_auth`, bad arguments, rate limit | Fix permissions or input; for 429 respect `Retry-After` |
| Upload bytes | Timeout, closed connection, expired URL, unreadable file | Check file and upload state; request a new URL if ticket expired |
| Complete | Invalid `file_id`, incomplete upload, bot lacks channel access | Check upload step, file ID, and membership; retry complete individually when appropriate |
| End-to-end | Process crash, worker reassignment, lost response | Read persisted state and resume from the last confirmed step |

Exact error codes depend on Slack's response. For Web API methods, verify both HTTP status and the `ok` field; HTTP 200 does not guarantee `ok: true`. For the upload URL, check the HTTP status from the upload service and do not attempt to parse the body as Web API JSON unless required by contract.

For HTTP 429, read the `Retry-After` header and delay for the number of seconds requested by Slack. For HTTP 5xx or transient network errors, use exponential backoff with jitter and cap attempts. Never retry authentication, missing-scope, invalid-file, or inaccessible-channel errors indefinitely.

## 11. Protecting Upload URLs and File Contents

`upload_url` is a temporary URL authorizing data uploads for a specific file. Treat it as sensitive information throughout the short lifecycle of the upload job.

- Never log the full URL or put it into metric labels.
- Never send the bot token in requests to the upload URL.
- Send only bytes of validated files to the URL returned by Slack.
- Restrict access to source files and delete temporary files per retention policy.
- Validate filename, extension, MIME type, and size; never blindly trust client-supplied metadata.
- Scan files if the system accepts content from users or external sources.
- Never share a file into a channel if recipients are not authorized to view that data.
- Never place tokens, webhook URLs, or confidential content inside `initial_comment`.

For files containing customer data, financial reports, or sensitive logs, verify channel permissions before sharing. A workspace's public channel may have a broader audience than the on-call group; never treat it as the default destination for all files.

## 12. Uploading Multiple Files in One Finalization Call

The external upload flow supports finalizing one or more files by putting uploaded files into the `files` array of `files.completeUploadExternal`. For each file, the application must request a separate URL, upload bytes to the corresponding URL, and retain its `file_id` and title.

General flow:

1. For each file, call `files.getUploadURLExternal` with filename and byte size.
2. Upload each file's content to its issued URL.
3. Only after the required uploads succeed, assemble the file list containing IDs and titles.
4. Call `files.completeUploadExternal` once with that list and appropriate sharing parameters.
5. Check the response and save metadata for each file.

Never include a file ID in the completion list if its bytes did not upload successfully. If one file in a batch fails, decide explicitly whether to finalize the successful ones or cancel/restart the whole group. Never assume multi-file operations are atomic transactions across all upload URLs; track each file's status individually.

For large files, parallel uploads should happen only within configured concurrency limits. Too many simultaneous upload requests can strain network bandwidth, memory, or service quotas. Maintain the mapping between `file_id`, filename, and job ID to avoid finalizing the wrong file.

## 13. Sharing Files to Channels and Adding Comments

`files.completeUploadExternal` can accept `channel_id` and `initial_comment` to share files with explanatory text. The comment should tell recipients what the file is about, which reporting period it covers, and what action to take.

Example:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Payment Reconciliation Report"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "December 13 report is ready. Payments team, please review transactions requiring reconciliation."
}
```

Avoid posting a generic comment like "Here is the file" if the channel receives multiple types of reports. Comments should include a reporting period or non-sensitive object identifier so recipients can look it up. If posting a file to a thread, check that the current method/SDK supports the thread parameter and verify that the channel and timestamp belong to the same conversation.

A finalized file that is not shared to a channel can have different visibility than a shared file. Clarify your goal: upload for storage in Slack, or upload and deliver to a channel. Never mark "notified" solely because file bytes were uploaded.

## 14. Testing the Migration

Do not test the migration by calling the legacy endpoint to see if it still works. Verify that the new code executes the three steps properly and holds no runtime references to `files.upload`.

Key tests:

**Unit tests for URL request step:** verify filename and byte length are passed accurately; an `ok: false` response does not produce a ready upload job.

**HTTP tests for byte upload step:** use a mock server or mock HTTP client to confirm a multipart POST with field `file`, accurate bytes, no bot token header, and HTTP errors transitioning to upload-failed status.

**Unit tests for completion step:** verify the request includes the exact `file_id`, title, channel ID, and initial comment; mark completed only when `ok: true`.

**Recovery tests:** simulate application shutdown after receiving the URL, after uploading bytes, and after Slack completes with a lost response. Verify workers resume from the proper state and avoid creating unnecessary duplicate files.

**Permission tests:** simulate missing `files:write`, invalid tokens, bots missing from the channel, and wrong channel IDs.

**Integration tests:** use a sandbox workspace, non-sensitive files, and a dedicated channel. Confirm the file appears, title/comment match, and authorized members can open the file.

| Scenario | Expected result |
|---|---|
| Small file, all three steps succeed | File is finalized and shared to the exact channel |
| File with Unicode filename | Filename is preserved as supported by API and client |
| Wrong size transmitted | Slack rejects or upload fails; job is classified clearly |
| Byte upload fails | Complete is not called for the un-uploaded file |
| Transient failure on complete | Retry only the complete step if upload ticket remains valid |
| Bot lacks channel access | Do not mark share as successful |
| HTTP 429 | Obey `Retry-After` |
| Process restarts between steps | Worker recovers from persisted state |
| One file in batch fails | Do not include failed file in completion list |

## 15. End-to-End Example: Sending a Report from a Spring Application

Suppose a reconciliation job produces `payment-report-2026-12.csv` and needs to share it to `#payments-on-call`. The job verifies file existence, checks size, validates content policy, and writes an upload job in `PENDING` state.

The worker calls `files.getUploadURLExternal` with a bot token holding `files:write`, receives `upload_url` and `file_id`, and persists `URL_ISSUED` state alongside a temporary secret reference. The worker POSTs the multipart file bytes to the URL without sending an `Authorization` header, confirms HTTP upload success, and updates state to `BYTES_UPLOADED`.

Next, the worker calls `files.completeUploadExternal` with the file ID, title "December Reconciliation Report", allowlisted channel ID, and explanatory comment. When Slack returns `ok: true`, the job transitions to `COMPLETED` and saves the file ID and needed metadata. If the complete step times out, the worker inspects job state and retries completion as permitted by the ticket; it does not blindly call `files.getUploadURLExternal` or re-upload the file.

If the channel denies bot access, Slack may reject the share completion step. Operations must verify the channel ID and membership, then replay the completion step if the file ID is still valid. If the upload URL expired before bytes were sent, request a new URL and upload according to confirmed state. If the file is no longer valid or has expired, create a new upload job under controlled workflows.

Migration is complete when all callers use the external upload flow, files are marked complete only after `files.completeUploadExternal`, retries are separated per step, and no code depends on `files.upload`. This keeps Java/Spring systems delivering files to Slack after the legacy method's retirement while providing tighter control over sharing permissions, network errors, and job recovery.
