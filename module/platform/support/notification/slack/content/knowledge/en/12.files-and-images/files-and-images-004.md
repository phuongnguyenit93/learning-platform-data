# Sending File Data to the Upload URL and Verifying Each Step

Slack uses a three-step file upload workflow. First, the application calls `files.getUploadURLExternal` to obtain an upload URL and `file_id`; next, it sends the file bytes directly to that URL; finally, it calls `files.completeUploadExternal` to finalize the upload and share the file into a conversation. Each step produces its own response and must be verified before proceeding to the next step.

This lesson belongs to the **Files and Images** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—including channel or thread routing, token protection, rate limit handling, retries, delivery failures, and testing. The focus here is transferring file data to the upload URL, verifying the outcome of each step, and handling incomplete uploads.

After this lesson, you will be able to:

- Describe the exact three-step sequence of external file uploads.
- Obtain an upload URL and file ID using `files.getUploadURLExternal`.
- Send file bytes via HTTP POST to the upload URL and verify the HTTP status.
- Finalize and share files using `files.completeUploadExternal`.
- Distinguish between a successful byte upload and a finalized, shared file.
- Handle per-stage errors without leaking tokens or creating hard-to-reconcile file states.

## 1. Why Does Slack Use a Three-Step Upload Workflow?

Files can be much larger than a typical JSON message. The external upload workflow separates upload authorization, data transfer, and share finalization into distinct steps. This allows the application to stream file bytes to an upload service while the Web API manages metadata and destination conversations.

The current workflow consists of:

1. **Request an upload URL:** call `files.getUploadURLExternal` with the filename and byte size. Slack returns `upload_url` and `file_id`.
2. **Transfer data:** send an HTTP POST containing the file content directly to `upload_url`. You can send raw bytes or multipart form data. Check the HTTP status of this request.
3. **Finalize upload:** call `files.completeUploadExternal` with `file_id` and optional channel or thread sharing details. Slack finishes processing and returns file information.

If the third step is not called, the upload is canceled and the file along with its metadata is discarded. Therefore, HTTP 200 on the byte transfer step only proves that data was received by the upload endpoint; it does not prove that the file has been finalized or shared in the channel.

```text
files.getUploadURLExternal
        |
        | upload_url + file_id
        v
POST bytes to upload_url
        |
        | HTTP 200
        v
files.completeUploadExternal
        |
        | ok: true + files[]
        v
File finalized and shared
```

This is the Files API flow. Do not send file bytes in `chat.postMessage`, do not embed files into `blocks` as if blocks were storage, and do not use the legacy `files.upload` endpoint. Slack has retired the `files.upload` endpoint; applications should use `files.getUploadURLExternal` and `files.completeUploadExternal`.

## 2. Permissions and Data to Prepare

The two Web API methods `files.getUploadURLExternal` and `files.completeUploadExternal` require the `files:write` scope on a bot token or user token. For automated notification systems, a bot token is usually appropriate because files are uploaded under the application's bot identity.

Before uploading, the application needs:

| Data | Purpose |
|---|---|
| Bot token with `files:write` | Authenticates both Web API calls |
| `filename` | Filename Slack will associate with the upload |
| `length` | File size in bytes |
| File content | Actual bytes sent to the upload URL |
| `file_id` | Upload identifier issued by Slack in the first step |
| `channel_id` or `channels` | Conversation that will receive the file after finalization |
| `thread_ts` (optional) | Timestamp of the parent message if the file is shared as a thread reply |
| `initial_comment` (optional) | Message introducing the file in the conversation |

The `files:write` scope does not mean the bot can share files into any conversation. The bot still needs access to the destination; if a channel requires membership, the bot must be invited to the channel. Workspaces may also restrict uploads, file types, file sizes, or storage capacity.

Validate the file before requesting an upload URL:

- The file must exist, have a size greater than 0, and stay within application limits.
- The filename should be clear and free of local machine paths or unnecessary characters.
- The file type must be permitted by the workspace.
- Log files, reports, or images must be inspected to strip tokens, passwords, cookies, customer data, and unnecessary personal information.
- The destination must be resolved from controlled configuration or routing policy.

Example Spring configuration:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-reports: ${SLACK_CHANNEL_SUPPORT_REPORTS}
```

Never place the bot token in committed configuration files. The upload URL returned by Slack should also be treated as sensitive data during file transfer: do not write the full URL to logs, exceptions, or telemetry.

## 3. Step 1: Obtaining the Upload URL and File ID

Call `files.getUploadURLExternal` via HTTP POST to the Slack Web API. The request requires `filename` and `length`; `length` is the actual byte count of the file, not character count or line count.

Example HTTP request:

```http
POST https://slack.com/api/files.getUploadURLExternal
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/x-www-form-urlencoded

filename=incident-report.txt&length=2480
```

Slack returns JSON containing `ok`, `upload_url`, and `file_id` on success:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/opaque-upload-ticket",
  "file_id": "F012ABC3456"
}
```

The application must verify:

1. The JSON response is present.
2. `ok` is `true`.
3. `upload_url` is non-empty and is an HTTPS URL returned by Slack.
4. `file_id` is non-empty.
5. The submitted size matches the exact file to be transferred in the next step.

Do not construct an upload URL from `file_id`, and do not modify the path or query of the returned URL. `upload_url` and `file_id` belong to the same upload ticket; keep them paired while processing a file.

In addition to `filename` and `length`, the API accepts `alt_txt` to describe images for screen readers and `snippet_type` for certain snippet types. `alt_txt` has a length limit; send it only when the description is helpful. These parameters do not replace the file bytes and do not change the three-step sequence.

## 4. Step 2: POSTing File Bytes to the Upload URL

After obtaining `upload_url`, send the file content directly to that URL via HTTP POST. For raw uploads, use `Content-Type: application/octet-stream` with the file bytes as the body. Slack also supports multipart form data; pick one approach and ensure the body contains the exact file.

Example using raw bytes with `curl`:

```bash
curl --location \
  --request POST \
  --header "Content-Type: application/octet-stream" \
  --data-binary "@incident-report.txt" \
  "${SLACK_UPLOAD_URL}"
```

In this request, the upload URL is the byte-receiving destination issued by Slack. Do not call `files.completeUploadExternal` instead of the data transfer step, and do not send JSON describing the file to the upload URL. The body must be the actual file bytes.

Slack returns HTTP 200 when the byte upload succeeds. An example response:

```text
HTTP/1.1 200 OK

OK - 2480
```

Check the HTTP status code. If the status is not 2xx, treat the upload step as failed and do not call the completion step as though data was transferred successfully. If your HTTP client follows redirects, ensure it only follows redirects returned by the upload endpoint if applicable; never alter the URL or forward the Slack token to another host.

Do not simply check that the request threw no exception. Confirm a successful response status and record the expected byte count transferred if the client provides it. Do not log file contents for diagnostics; logging the sanitized filename, size, `file_id`, and per-step result is sufficient in most cases.

## 5. Step 3: Finalizing the Upload and Sharing the File

Once the file bytes have uploaded successfully, call `files.completeUploadExternal` using a token with `files:write`. The `files` field is an array containing each file's `id` and optional `title`. To share into a channel, pass `channel_id` or `channels` as needed.

Example request:

```http
POST https://slack.com/api/files.completeUploadExternal
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json

{
  "files": [
    {
      "id": "F012ABC3456",
      "title": "Incident Report INC-2026-0042"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Sanitized diagnostic report is ready for the operations team."
}
```

If neither `channel_id` nor `channels` is passed, the file remains private and is not shared into a conversation. This can be useful when the application needs to finalize the upload first and decide on sharing later via a controlled workflow.

On success, Slack returns `ok: true` and the file list:

```json
{
  "ok": true,
  "files": [
    {
      "id": "F012ABC3456",
      "title": "Incident Report INC-2026-0042"
    }
  ]
}
```

Mark a file as `SHARED` or `COMPLETED` in internal systems only when the response has `ok: true` and includes the expected file. Having a `file_id` from Step 1 or HTTP 200 from Step 2 is not enough to mark completion.

The `files.completeUploadExternal` method must be called only once per upload ticket. If this method is not called, Slack cancels the upload and removes the file and its associated metadata. Therefore, persist Step 3 state separately and handle timeouts carefully; never call it blindly in a loop when you do not know whether the previous call was already processed by Slack.

## 6. Sharing Files into a Channel or Thread

`files.completeUploadExternal` can share files into conversations using `channel_id` or a `channels` list. If there is only one target channel, prefer `channel_id` for clarity. When no channel field is provided, the file remains private.

If the file is an update to an ongoing incident, you can pass `thread_ts` as the timestamp of the parent message. When using `thread_ts`, share into only a single channel. Always use the parent message's timestamp, never the timestamp of a reply in the thread.

Example payload sharing a file into a thread:

```json
{
  "files": [
    {
      "id": "F012ABC3456",
      "title": "Filtered payment-api logs"
    }
  ],
  "channel_id": "C0123456789",
  "thread_ts": "1732100000.000100",
  "initial_comment": "Attached logs with credentials removed for INC-2026-0042."
}
```

Never use a reply's timestamp as `thread_ts`. Never pass multiple channels at once when using `thread_ts`. Before finalizing, verify that the bot has permission to share files in the channel and that the conversation ID belongs to the right workspace.

`initial_comment` provides an introductory message for the file in the conversation. The method also provides a `blocks` field for structured content; if `initial_comment` is passed, `blocks` is ignored. Choose one presentation approach so you do not assume Slack will render both simultaneously. For simple notifications, `initial_comment` is usually enough; if you need a complex Block Kit layout, design the request according to the API rules and test the rendered output.

## 7. Three-Step Implementation Example with Spring RestClient

The following example uses Spring Framework 6.1+ `RestClient`. It sends authenticated Web API requests, transfers the file as raw bytes via `FileSystemResource`, and calls the completion API. A separate `RestClient` for the upload URL does not attach Slack's `Authorization` header; the upload ticket is used verbatim from the response.

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

@Service
public class SlackFileUploadService {
    private final RestClient slackApi;
    private final RestClient uploadClient;

    public SlackFileUploadService(
            RestClient.Builder builder,
            @Value("${slack.bot-token}") String botToken) {
        this.slackApi = builder.clone()
                .baseUrl("https://slack.com/api")
                .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
                .build();
        this.uploadClient = builder.clone().build();
    }

    public String uploadAndShare(
            Path file,
            String channelId,
            String title,
            String initialComment) throws IOException {

        if (!Files.isRegularFile(file) || !Files.isReadable(file)) {
            throw new IllegalArgumentException("File is missing or unreadable");
        }

        long length = Files.size(file);
        if (length <= 0) {
            throw new IllegalArgumentException("File must not be empty");
        }

        String filename = file.getFileName().toString();

        // Step 1: request an upload URL and file ID.
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("filename", filename);
        form.add("length", Long.toString(length));

        UploadUrlResponse ticket = slackApi.post()
                .uri("/files.getUploadURLExternal")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(form)
                .retrieve()
                .body(UploadUrlResponse.class);

        if (ticket == null || !ticket.ok()
                || ticket.uploadUrl() == null || ticket.uploadUrl().isBlank()
                || ticket.fileId() == null || ticket.fileId().isBlank()) {
            String error = ticket == null ? "empty_response" : ticket.error();
            throw new IllegalStateException("Could not get Slack upload URL: " + error);
        }

        // Step 2: send the file bytes to the returned URL.
        ResponseEntity<Void> uploadResponse = uploadClient.post()
                .uri(URI.create(ticket.uploadUrl()))
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(new FileSystemResource(file))
                .retrieve()
                .toBodilessEntity();

        if (!uploadResponse.getStatusCode().is2xxSuccessful()) {
            throw new IllegalStateException(
                    "Slack file byte upload failed: HTTP "
                            + uploadResponse.getStatusCode().value());
        }

        // Step 3: finalize the upload and share it in the channel.
        Map<String, Object> completionRequest = Map.of(
                "files", List.of(Map.of(
                        "id", ticket.fileId(),
                        "title", title)),
                "channel_id", channelId,
                "initial_comment", initialComment);

        CompleteUploadResponse completed = slackApi.post()
                .uri("/files.completeUploadExternal")
                .contentType(MediaType.APPLICATION_JSON)
                .body(completionRequest)
                .retrieve()
                .body(CompleteUploadResponse.class);

        if (completed == null || !completed.ok()
                || completed.files() == null || completed.files().isEmpty()) {
            String error = completed == null ? "empty_response" : completed.error();
            throw new IllegalStateException("Could not complete Slack upload: " + error);
        }

        return completed.files().get(0).id();
    }

    public record UploadUrlResponse(
            boolean ok,
            String error,
            @JsonProperty("upload_url") String uploadUrl,
            @JsonProperty("file_id") String fileId) {}

    public record CompleteUploadResponse(
            boolean ok,
            String error,
            List<UploadedFile> files) {}

    public record UploadedFile(String id, String title) {}
}
```

This example focuses on sequencing and result verification. The project must configure Jackson and HTTP message converters appropriate for its Spring version. `builder.clone()` creates separate client configurations; if your Spring version or project setup does not support this, declare two distinct `RestClient` beans. Never reuse a client carrying Slack's `Authorization` header to call the upload URL.

In production applications, add MIME type validation, size limits, file type allowlists, and domain validation for the Slack-returned upload URL. For large files, use streaming transfer supported by your HTTP client to avoid loading the entire file into RAM. If the client throws an exception on an unsuccessful status, record the error per step and never log the upload URL or file bytes.

## 8. Verifying Each Step's Result

Treat each step as an explicit state in the delivery workflow:

| Step | Success signal | Data to persist | If failed |
|---|---|---|---|
| Request URL | JSON `ok: true`, with `upload_url` and `file_id` | `file_id`, filename, size, URL request timestamp | Check token, `files:write`, parameters, and workspace limits |
| Transfer bytes | HTTP 2xx from upload URL | `file_id`, HTTP status, bytes sent if available | Stop flow; check connectivity, body, content type, and URL |
| Finalize | JSON `ok: true`, `files[]` contains expected file | File ID, title, channel, share result | Check conversation permissions, file ticket, and Slack response |

Do not collapse the three states into a single `uploaded=true` flag. An internal delivery record can use states such as:

```text
PENDING
URL_ISSUED
BYTES_UPLOADED
COMPLETED_PRIVATE
SHARED
FAILED
UNKNOWN
```

`COMPLETED_PRIVATE` means the upload is finalized but not yet shared into a channel; `SHARED` is used only when the completion step confirms the file was shared to the target destination. `UNKNOWN` is used when a timeout leaves the application unsure whether Slack processed the current step.

When calling the API, Slack may return HTTP 200 with JSON containing `ok: false`. Therefore, for both Web API methods, verify both the response body and the `ok` field; for the upload URL, check the HTTP status of the byte transfer request. These are three distinct response types.

## 9. Stage-by-Stage Error Handling

### Errors When Requesting the Upload URL

Possible errors include:

| Error | Common meaning | Resolution |
|---|---|---|
| `missing_scope` | Token lacks `files:write` | Grant the required scope, reinstall the app, and update the token |
| `invalid_auth` or `token_revoked` | Token is invalid or revoked | Check secrets and workspace installation; never log tokens |
| `missing_argument` | Missing `filename` or `length`, or invalid size | Validate file and parameters before calling the API |
| `file_type_not_allowed` | Workspace disallows the file type | Check upload policy and file format |
| `file_upload_size_restricted` | File exceeds size limits | Reduce size or use organization-approved storage |
| `file_uploads_disabled` | Workspace has disabled uploads | Contact the workspace administrator |
| `ratelimited` | Rate limit exceeded | Respect the `Retry-After` header |

Do not retry missing-scope, bad-argument, or disallowed-file-type errors before fixing the root cause. For HTTP 429, wait according to `Retry-After` and retry with bounded attempts.

### Errors During Byte Transfer

If the upload endpoint returns non-2xx or the connection drops, do not call `files.completeUploadExternal` as if the file transferred completely. Verify that the source file is still readable, that its size matches the declared `length`, and that the HTTP client sends the full body. If a timeout leaves the outcome ambiguous, mark `UNKNOWN` and follow the reconciliation workflow instead of retrying endlessly.

Do not automatically reuse an old upload URL after an error without knowing whether the ticket is still valid. When starting over, obtain a fresh upload ticket via `files.getUploadURLExternal` and track the new `file_id` separately.

### Errors During Finalization

Common errors include:

| Error | Common meaning | Resolution |
|---|---|---|
| `file_not_found` | File ID does not match an upload ticket or upload is no longer valid | Check `file_id` and the byte transfer step status |
| `channel_not_found` | `channel_id` is invalid or wrong workspace | Verify conversation ID and installation |
| `no_permission` | Bot lacks permission to share into the conversation | Check bot membership and permissions |
| `file_type_not_allowed` | Workspace policy rejects the file type | Check workspace allowlist |
| `file_uploads_except_images_disabled` | Workspace only allows image uploads | Choose an allowed format or work with an administrator |
| `file_update_failed` | Slack could not update file status | Record the error and reconcile file state before reprocessing |
| `ratelimited` | Rate limit exceeded | Respect the `Retry-After` header |

`files.completeUploadExternal` must be called only once. If the request times out, you cannot tell solely from the timeout that Slack failed to finalize. Save `file_id`, timestamp, target channel, and HTTP outcome; inspect file status via an appropriate API or escalate to an operational reconciliation workflow. Never automatically re-invoke the same operation simply because the client did not receive a response.

## 10. Retries, Idempotency, and Reconciliation

An upload involves three requests and can fail at any step. Retries must be driven by persisted state:

- If requesting the upload URL fails before a `file_id` is issued, a new ticket can be requested after handling transient errors.
- If a `file_id` exists but byte transfer fails, determine whether the ticket is still usable; if restarting, request a new ticket linked to the same internal `event_id`.
- Once bytes have been transferred successfully, proceed to finalization only after confirming a 2xx response from the upload endpoint.
- If finalization returns `ok: true`, mark completed and do not call again.
- If finalization times out, transition to `UNKNOWN` for reconciliation before retrying or creating a new upload.

Do not assume Slack provides a single cross-step idempotency key for the entire upload chain. Applications should generate an internal `event_id` or `upload_job_id` to prevent two workers from processing the same file. Use database transactions or an outbox to persist job state; locking on `event_id` prevents a single event from creating duplicate files.

If a user explicitly requests a re-upload, create a new version or upload job linked to the original record. Do not silently overwrite a previously shared file. Store enough metadata for reconciliation, without persisting upload URLs long-term or logging them.

## 11. Protecting the Upload URL and File Data

The upload URL issued by Slack exists solely to receive that file's contents. It is not a Web API URL for calling `files.completeUploadExternal`. Send only bytes to this URL and use only the file ID for the finalization step.

Safety rules:

- Never write the upload URL to logs, exceptions, traces, or tickets.
- Never attach the bot token to the byte transfer request sent to the upload URL; the token is used with authenticated Web API methods.
- Never pass the URL to clients or users who do not perform the upload.
- Only upload files from directories and data sources permitted by the application.
- Scan or sanitize logs and reports before sharing; strip credentials and unnecessary personal data.
- Restrict read access to source files and access to bot tokens.
- Share files only into conversations permitted by routing policy.
- Never enable public sharing merely as a workaround when recipients cannot access a file.

Filenames can also carry sensitive data. Avoid placing customer names, emails, account numbers, or unnecessary internal details in `filename`. Use meaningful names that do not disclose data beyond the intended audience.

## 12. Testing the Upload URL and Step-by-Step Results

Unit tests should verify request construction and state transitions. Mock Web API responses to confirm the application halts at the proper step when `ok=false`, the upload URL is empty, or the file ID is missing. Mock the HTTP upload endpoint to verify content type, body, and status handling.

Required test cases:

1. Nonexistent or unreadable file: do not call Slack.
2. Empty file: reject before requesting an upload URL.
3. Submitted `length` equals the exact actual byte count.
4. `files.getUploadURLExternal` returns `ok=false`: do not send bytes.
5. Step 1 response missing `upload_url` or `file_id`: stop and log a configuration/response error.
6. Upload URL returns HTTP 200: proceed to finalization.
7. Upload URL returns non-2xx or times out: do not mark the file finalized.
8. `files.completeUploadExternal` returns `ok=false`: do not mark the file shared.
9. Omitting `channel_id`: file is marked private, not shared.
10. Thread sharing uses the parent message's timestamp and only a single channel.
11. HTTP 429 respects `Retry-After` on Web API methods.
12. Timeout during finalization transitions to `UNKNOWN` and triggers reconciliation.
13. Two workers processing the same `event_id` do not create two upload jobs.
14. Logs contain no bot tokens, upload URLs, or file bytes.

Integration tests should use a test Slack workspace and a sandbox channel. Test at least one small valid file, one file rejected by the workspace, and one case where the bot lacks channel sharing permission. Verify both the responses of all three steps and the final file state in Slack. Never use production logs or documents containing customer data for upload tests.

## 13. Example Applied to a Support Notification System

When an incident `INC-2026-0042` is handled, a Spring service generates a diagnostic report with tokens and customer data removed. The orchestrator resolves `#incident-updates` as a channel where the operations team has access. The file service reads the size, requests an upload URL, transfers the bytes, and finalizes the upload into the channel.

Once Slack confirms completion, the application saves the file ID, title, channel ID, and internal `event_id`. A short message in the channel notes that the report is ready, the generation time, and the incident ID. If the report is an update to an ongoing incident, the completion step can include the parent message's `thread_ts` to share the file in the exact thread.

If the byte transfer step fails, the system does not post a message claiming the file was shared. If the completion step fails because the bot lacks channel permissions, the system leaves the file job in an error or reconciliation-needed state and requests a permission update. Never redirect the file to another public channel to bypass the error. Once finalized and shared successfully, the system marks `SHARED` and prevents duplicate uploads for the same `event_id`.

## References

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: `files:write` scope](https://docs.slack.dev/reference/scopes/files.write/)
- [Slack: `files.upload` deprecation](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)

## Conclusion

Slack's external file upload consists of three steps with distinct outcomes: fetching `upload_url` and `file_id`, POSTing file bytes to the upload URL, and calling `files.completeUploadExternal` to finalize and share. HTTP 200 on the byte transfer step does not mean the file has been shared; only a successful completion response lets the application mark delivery complete. Verify each step's response, persist upload state, respect `files:write` and conversation permissions, protect the upload URL, and reconcile timeouts before retrying to avoid duplicate files or inconsistent state.
