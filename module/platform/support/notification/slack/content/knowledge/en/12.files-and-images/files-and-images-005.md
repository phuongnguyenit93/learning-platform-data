# Finalizing, Titling, and Sharing with `files.completeUploadExternal`

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can send filtered log files, reports, chart images, or runbook documents to Slack alongside alerts. In the modern upload flow, Slack separates transferring the file bytes from finalizing and sharing the file. The application obtains a temporary upload URL using `files.getUploadURLExternal`, sends the file content to that URL, and then calls `files.completeUploadExternal` to finalize the file and optionally share it into a channel or thread.

`files.completeUploadExternal` is the closing step of the workflow. It accepts a list of uploaded file IDs, lets you set the display title, and can share the files to a conversation. If you only upload the bytes without calling the complete step, the file is not finalized for use as a shared Slack file. Therefore, the application must manage state across all three steps and never treat a byte upload success as completion of the entire workflow.

## The Three-Step External Upload Workflow

Basic flow:

```text
Java/Spring application
       |
       | 1. files.getUploadURLExternal(filename, length)
       v
Slack Web API ----------------------> upload_url + file_id
       |
       | 2. POST file bytes to upload_url
       v
Slack file upload service
       |
       | 3. files.completeUploadExternal(files, channel_id, ...)
       v
Slack conversation / file storage
```

| Step | API / target | Key data | Result to store |
| --- | --- | --- | --- |
| 1. Request upload URL | `files.getUploadURLExternal` via Slack Web API | Filename and size in bytes | `upload_url`, `file_id` |
| 2. Upload bytes | HTTP `POST` to the `upload_url` returned by Slack | File content, commonly sent as multipart with a part named `file` | HTTP response from the upload service |
| 3. Finalize and share | `files.completeUploadExternal` via Slack Web API | `file_id`, title, and optional conversation/thread | Response confirming the file is complete and file metadata |

The Web API methods require a valid bot token and the `files:write` scope. To share a file into a channel, the app must also have access to the destination conversation under workspace policy; for private channels, the bot typically needs to be invited into the channel. If you need to read or look up files later, grant the appropriate read scope instead of assuming `files:write` covers all read operations.

## Step 1: Requesting the Upload URL and File ID

Before calling the API, the application needs the filename and the exact byte size of the content to upload. `length` is the byte count, not the character count. For a file on disk, use `Files.size(path)`; for in-memory content, use `byte[].length`.

Example using the Slack Java SDK:

```java
long fileLength = Files.size(path);
String filename = path.getFileName().toString();

FilesGetUploadURLExternalResponse uploadInfo = methods.filesGetUploadURLExternal(request -> request
    .filename(filename)
    .length(fileLength));

if (!uploadInfo.isOk()) {
    throw new SlackFileUploadException(uploadInfo.getError());
}

String uploadUrl = uploadInfo.getUploadUrl();
String fileId = uploadInfo.getFileId();
```

Slack returns `upload_url` and `file_id`. `upload_url` is a temporary URL for transferring the file content; `file_id` is the ID used in the complete step. Keep both in the upload task's memory or a protected temporary state store. Never write the upload URL to logs, because it is a capability URL allowing content to be sent to the allocated upload session.

The filename should be normalized before calling the API: strip client machine paths, control characters, and empty names, and enforce length limits per application requirements. Never allow a user-supplied filename to construct arbitrary file read paths on the server.

## Step 2: Uploading Bytes to the Issued URL

After receiving `upload_url`, send the file content to that URL via HTTP `POST`. In the common multipart upload approach, the file part is named `file`. This is the upload endpoint returned by Slack, not the `files.completeUploadExternal` endpoint.

Example using Spring `RestTemplate` to send a file as a byte array:

```java
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestTemplate;

public void uploadBytes(
        RestTemplate restTemplate,
        String uploadUrl,
        byte[] fileBytes,
        String filename) {

    ByteArrayResource resource = new ByteArrayResource(fileBytes) {
        @Override
        public String getFilename() {
            return filename;
        }
    };

    MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
    form.add("file", resource);

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.MULTIPART_FORM_DATA);

    ResponseEntity<String> response = restTemplate.postForEntity(
        uploadUrl,
        new HttpEntity<>(form, headers),
        String.class);

    if (!response.getStatusCode().is2xxSuccessful()) {
        throw new SlackFileUploadException(
            "File bytes upload failed with HTTP " + response.getStatusCode().value());
    }
}
```

Spring generates the multipart boundary and sends the file part. This example uses `byte[]` for illustration; for large files, avoid loading the entire content onto the heap. Use `FileSystemResource`, `InputStreamResource`, or a streaming-capable HTTP client suitable for your Spring version. Set upload timeouts, enforce file size limits, and close streams properly.

The issued upload URL generally does not require sending the bot token in the byte transfer request; the token is used for the Slack Web API calls in the URL request and complete steps. Do not manually append the token to the query string of the upload URL. Only send requests to the HTTPS URL returned by Slack, and never let users specify this URL.

If the upload endpoint returns an error or times out, do not call complete as though the bytes were received completely. Record the task as having failed upload and handle it according to your retry policy. Upload URLs expire, so when a URL has expired or is no longer usable, request a new URL and rerun the flow with the new file ID.

## Step 3: Setting the Title and Finalizing/Sharing the File

Once the byte upload succeeds, call `files.completeUploadExternal` with the file ID obtained in Step 1. Inside `files`, you can supply `id` and `title` to set the display name in Slack. To share the file into a channel, pass `channel_id`; you can also add `initial_comment` to post an accompanying message. To attach the file to an existing thread, pass `thread_ts` of the parent message in that channel.

Example JSON Web API payload:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "payment-api Error Report - 2026-12-13"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Report with sensitive information stripped is attached.",
  "thread_ts": "1734000000.000100"
}
```

In this example, `F0123456789` is the file ID returned by Slack, `C0123456789` is the target channel ID, and `thread_ts` is the thread's root timestamp. These are illustrative values; the application must use real IDs and timestamps obtained from Slack. If sharing as a new channel message, omit `thread_ts`. If you only want to finalize the file without sharing yet, omit the conversation fields according to business intent.

With the Slack Java SDK, use `filesCompleteUploadExternal` and the file model matching your SDK version. Nested model names and builders may vary across versions, but the submitted payload must take the shape `files: [{id, title}]` along with sharing fields such as `channel_id`, `initial_comment`, and `thread_ts` when needed. After calling it, always check `isOk()` and handle `error` before marking the task complete.

Never call complete before the byte upload step has succeeded. Never blindly repeat complete after a timeout, because the first call may already have been processed by Slack. If the response is lost, reconcile the file status using an appropriate read API or business state before deciding to retry.

## Setting the Filename and Display Title

`filename` in `files.getUploadURLExternal` specifies the uploaded file's name. `title` inside the file object of `files.completeUploadExternal` is the display title shown in Slack. You can make the title friendlier than the technical filename:

| Attribute | Example | Purpose |
| --- | --- | --- |
| `filename` | `payment-api-errors-20261213.json` | Original filename during upload |
| `title` | `payment-api Errors on 2026-12-13` | Human-friendly name in the Slack UI |
| `initial_comment` | `Logs stripped of tokens and personal data.` | Context when sharing the file |

Do not include tokens, personal emails, sensitive customer IDs, or secrets in the filename, title, or comment. The title is display metadata for users permitted to view the file; it does not alter the file's contents. If the actual filename must change, rename the data before uploading.

## Sharing into a Channel or Thread

To share a file, `channel_id` must identify a valid conversation and the installation must have permission to post files there. Use configured or verified channel IDs rather than passing display names such as `#alerts` as identifiers.

To attach a file to a thread, `thread_ts` must be the timestamp of the parent message in that same channel. Do not use the `ts` of another reply if the goal is to append the file to the existing thread. If the root timestamp is missing, share the file as a new message or retrieve the thread metadata from persisted state.

| Goal | How to call complete |
| --- | --- |
| Finalize file without sharing to a conversation | Pass only `files` |
| Share into a channel | Pass `files` and `channel_id` |
| Share file with an accompanying message | Add `initial_comment` |
| Share into a thread | Pass `channel_id` and the parent message's `thread_ts` |

The bot typically must be invited to the target channel to share files. Do not assume `chat:write.public` automatically satisfies all file-sharing or membership requirements. If Slack rejects the request due to permissions, verify the `files:write` scope, installation, channel membership, and workspace policy.

## Example Service Organization in Java/Spring

Split the workflow into small steps to make testing and recovery easier. Example orchestrating service outline:

```java
public UploadedSlackFile uploadAndShare(
        Path path,
        String title,
        String channelId,
        String rootTs,
        String initialComment) throws IOException {

    long length = Files.size(path);
    String filename = path.getFileName().toString();

    UploadReservation reservation = requestUploadUrl(filename, length);
    uploadFileBytes(reservation.uploadUrl(), path, filename);

    CompleteUploadResult completed = completeUpload(
        reservation.fileId(),
        title,
        channelId,
        rootTs,
        initialComment);

    if (!completed.ok()) {
        throw new SlackFileUploadException(completed.error());
    }

    return new UploadedSlackFile(
        reservation.fileId(),
        title,
        channelId,
        rootTs);
}
```

The `requestUploadUrl`, `uploadFileBytes`, and `completeUpload` methods are internal adapters wrapping the Slack SDK/HTTP client, not Slack APIs with matching signatures. In production code, persist task state after each step, such as `URL_RESERVED`, `BYTES_UPLOADED`, `COMPLETED`, `SHARED`, or `FAILED`. Separating states allows background workers to resume or reconcile tasks after a process interruption.

For large files, stream instead of calling `Files.readAllBytes`. You can offload uploads to a job queue to avoid holding user HTTP requests open too long. Enforce size, MIME type, and extension limits per application policy before requesting an upload URL.

## Security and File Data Controls

Log files and reports may contain tokens, email addresses, customer details, or sensitive operational data. Before uploading:

- Filter or mask tokens, passwords, cookies, personal data, and unnecessary information.
- Verify the upload requester's permissions and the audience of the target channel.
- Allow only file types and sizes approved by application policy.
- Use safe filenames; never use filenames to access arbitrary filesystem paths.
- Never log bot tokens, upload URLs, file contents, or URLs containing credentials.
- Store the file ID, channel ID, title, and required business status; avoid keeping the upload URL longer than the task execution window.

Sharing a file into a channel makes its content available to every authorized member of that conversation. Verify data classification and recipients before calling complete with `channel_id`. For data intended only for a small group, choose an appropriate private channel or a controlled storage mechanism.

## Step-by-Step Error Handling and Recovery

| Stage | Error signal | Action |
| --- | --- | --- |
| `files.getUploadURLExternal` | `missing_scope`, `invalid_auth`, parameter error | Check `files:write`, token, `filename`, and `length`; fix configuration before retrying |
| Upload bytes | HTTP error, timeout, or expired URL | Request a new URL when needed; re-upload exact bytes; never complete without confirmed upload success |
| `files.completeUploadExternal` | Invalid file ID, upload not ready, share permission denied | Verify file ID, upload status, channel ID, and membership; do not create a new file ID without reconciling the previous attempt |
| HTTP `429` | Slack rate limiting applied | Respect `Retry-After` and retry with bounded attempts |
| HTTP `5xx` or network error | Transient error | Backoff with jitter; check whether the request may already have been processed before resending |
| File finalized but not shared | Complete lacked channel info or share operation failed | Inspect file state and run the appropriate sharing step per the supported API/flow |

Never retry scope, token, file ID, or conversation permission errors indefinitely. On a timeout in the complete step, save `COMPLETION_UNKNOWN` state and reconcile before calling again. Use a business key such as `incidentId + artifactType + version` to prevent creating duplicate files for the same event.

## Testing the Upload and Completion Workflow

Test each step independently and the end-to-end flow in a sandbox workspace:

| Case | Expected result |
| --- | --- |
| Valid file, accurate size | Receives `upload_url` and `file_id` |
| Sent size differs from declared `length` | Upload is rejected or caught by internal validation before sending |
| Byte upload succeeds | HTTP upload returns success before completion |
| Byte upload fails | `files.completeUploadExternal` is not called |
| Complete includes title | File displays the exact title in Slack |
| Complete includes `channel_id` | File is shared to the configured channel |
| Complete includes `thread_ts` | File is attached to the right thread root in that channel |
| Bot lacks `files:write` | Web API call is rejected; no blind retries |
| Bot lacks access to target channel | Sharing fails and route reports a permission error |
| Timeout during complete step | Task enters reconciliation-needed state, avoiding duplicate files |
| Filename contains control characters or path | Validation rejects or safely normalizes it |
| File contains secret data | Content filter/check blocks it before upload |

Unit tests should mock the Web API client and HTTP upload transport to verify the three-step ordering, `length`, file ID, title, channel ID, and root timestamp. Integration tests confirm the file appears in Slack with the correct display title and share location. Never use files containing real secrets in test fixtures.

## Implementation Principles

- Follow the exact order `files.getUploadURLExternal` → upload bytes → `files.completeUploadExternal`.
- Use `length` measured in bytes and send the exact declared file content.
- Set `title` inside the file object at the complete step; do not confuse `title` with `filename`.
- Pass `channel_id` and `thread_ts` only when sharing, and verify they belong to the same conversation context.
- Use `files:write`, valid tokens, and appropriate channel membership; do not assume the upload URL replaces OAuth for the Web API.
- Never log bot tokens, upload URLs, or sensitive file contents.
- Persist state after each step and reconcile before retrying a complete call whose outcome is unknown.
- Enforce size, MIME type, filename, and audience policies in the application.

`files.completeUploadExternal` finalizes an uploaded file and can set its title, attach an introductory message, and share it into a channel or thread. When a Java/Spring application properly manages file IDs, upload URLs, root timestamps, and per-step state, delivering reports or images to Slack becomes much more reliable and avoids duplicate files or misrouted shares.
