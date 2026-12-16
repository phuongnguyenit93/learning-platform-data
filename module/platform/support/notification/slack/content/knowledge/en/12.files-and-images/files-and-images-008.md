# Managing File Size, Streaming, Temporary Files, and Inter-Step Upload Errors

## 1. Why Does File Upload Require a Dedicated Workflow?

An alert sometimes needs an accompanying report, screenshot, sanitized log, or output file so recipients can investigate. Sending a text message via the Slack Web API or Incoming Webhooks does not upload a file. Files have their own authorization, data transfer, and completion flow; if any step fails, the application must know which state the file is in so it can resume or clean up safely.

In Java/Spring applications, common pitfalls include reading entire files into RAM, not knowing the exact byte count before requesting an upload URL, leaving temporary files around too long, creating duplicate uploads on retry, or marking delivery successful even though the file was never shared to the channel. These problems become especially likely with large files, concurrent requests, or workers running across multiple instances.

In the `SUPPORT_NOTIFICATION_SLACK` module, the application sends notifications using Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit. File uploads require the Slack Files API. The modern workflow uses `files.getUploadURLExternal`, transfers bytes to the issued upload URL, and calls `files.completeUploadExternal` to finalize and optionally share the file to a channel or thread. Size, streaming, temporary files, and per-step state must all be managed explicitly.

## 2. File Upload Flow via the Slack Files API

Uploading via the external upload flow consists of three stages:

1. **Request URL and file ID:** call `files.getUploadURLExternal` with the filename and exact length in bytes. Slack returns `upload_url` and `file_id`.
2. **Transfer file content:** send the file bytes via HTTP POST to `upload_url`. This is a dedicated upload endpoint returned by Slack; the request body carries the file contents, typically with `Content-Type: application/octet-stream`.
3. **Finalize upload:** call `files.completeUploadExternal` with `file_id` and completion details. To share the file, provide `channel_id`; optionally add `initial_comment` and `thread_ts` to post the file with a message or inside a thread.

```mermaid
sequenceDiagram
    participant App as Spring application
    participant API as Slack Web API
    participant Store as Slack upload endpoint
    participant Channel as Slack conversation
    App->>App: Validate and stage file
    App->>API: files.getUploadURLExternal(filename, length)
    API-->>App: upload_url, file_id
    App->>Store: POST file bytes
    Store-->>App: Upload accepted
    App->>API: files.completeUploadExternal(file_id, channel_id, ...)
    API-->>App: Completed file metadata
    API->>Channel: Share file (if channel_id supplied)
```

Successful byte transfer alone does not mean the file has been shared. The `files.completeUploadExternal` step finalizes the workflow; when `channel_id` is supplied, Slack shares the file into the target conversation according to the app's permissions. Therefore, the application must mark delivery successful only after the completion step returns a valid result.

Incoming Webhooks only post messages to their linked channel; a webhook URL does not replace the Slack Files API and cannot perform file uploads. If a message needs a file attachment, use the Files API and then either send a separate message or include `initial_comment` during completion.

## 3. Determining File Size and Upload Limits

`files.getUploadURLExternal` requires `length`, the content size in bytes. Do not pass character counts, line counts, or estimated sizes. For files created on disk, obtain the size using `Files.size(path)`. For input streams of unknown length, count the actual bytes first before requesting an upload URL.

Slack enforces file and storage limits depending on workspace type, service plan, and administrative policy. Do not hardcode a single fixed limit in logic without checking current workspace documentation and constraints. Applications should define their own `maxUploadBytes`, less than or equal to the permitted limit, to control resources before transferring files.

Key principles:

- Check metadata size up front to reject obviously oversized files early.
- Never blindly trust `Content-Length` or client-declared sizes; still count actual bytes while streaming.
- Check total size when handling multiple files, not just individual file limits.
- Reserve disk space for temporary files while bounding concurrent uploads.
- Reject empty files if business rules forbid them; if Slack or a file type enforces a minimum size, validate against the API contract.
- Store sizes in a sufficiently wide integer type; do not downcast to `int` if the system permits large files.

Example configuration:

```yaml
slack:
  files:
    max-upload-bytes: 52428800
    staging-directory: ${SLACK_UPLOAD_TEMP_DIR}
    buffer-size-bytes: 65536
    max-concurrent-uploads: 4
```

These values are illustrative application settings: a 50 MiB cap, a 64 KiB buffer, and at most four concurrent uploads. Tune them based on actual Slack limits, disk capacity, and system load. Never put tokens or upload URLs in committed configuration files.

## 4. Why Stream Instead of Reading the Entire File into RAM?

The following snippet looks simple, but it does not scale to large files:

```java
byte[] content = Files.readAllBytes(path);
```

`readAllBytes` loads the entire file into heap memory. Under concurrent uploads, memory demand grows near the combined size of all active files, before counting extra copies made by HTTP clients, serializers, or frameworks. This can trigger GC pressure or `OutOfMemoryError`.

Streaming breaks the file into small chunks and processes them sequentially. Memory used for transfer then depends primarily on buffer size and concurrency rather than total file size. For example, with a 64 KiB buffer and four concurrent streams, application buffer overhead is only about 256 KiB, excluding internal framework and HTTP client buffers.

Java's `InputStream`, `OutputStream`, `Files.newInputStream`, `Files.newOutputStream`, and file-backed HTTP body publishers all support streaming. In Spring, you can use `DataBuffer`/`DataBufferUtils` for reactive transfers. Pick one consistent approach, bound concurrency, and ensure streams are closed on success, failure, or request cancellation.

## 5. Temporary Files for Measuring Length and Supporting Retries

A stream arriving from an HTTP request may not support rereading. Meanwhile, Slack requires the length before issuing an upload URL, and retries often need to replay the exact same payload. A practical pattern is staging the input stream into a temporary file first:

1. Create a temporary file in a dedicated application staging directory.
2. Read the input in small buffers.
3. Count actual bytes while aborting immediately if the limit is exceeded.
4. Optionally compute SHA-256 in the same pass to identify content.
5. Close the file and read the exact size from the filesystem.
6. Upload the temporary file using a stream that can be reread on retry.

Example size-bounded staging method:

```java
public record StagedFile(Path path, long length, String sha256) {}

public StagedFile stage(
        InputStream input,
        Path tempDirectory,
        long maxBytes) throws IOException, NoSuchAlgorithmException {

    Path tempFile = Files.createTempFile(tempDirectory, "slack-upload-", ".bin");
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    long total = 0;
    boolean complete = false;

    try {
        try (OutputStream output = Files.newOutputStream(
                tempFile, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) {
                if (total > maxBytes - read) {
                    throw new FileTooLargeException(maxBytes);
                }
                total += read;
                digest.update(buffer, 0, read);
                output.write(buffer, 0, read);
            }
        }
        complete = true;
    } finally {
        if (!complete) {
            Files.deleteIfExists(tempFile);
        }
    }

    return new StagedFile(
        tempFile,
        total,
        HexFormat.of().formatHex(digest.digest())
    );
}
```

This is an illustrative example; `FileTooLargeException` is an application-defined exception. The caller must own temporary file lifecycle and delete it after upload completion or job cancellation. If the staging method does not own the `InputStream`, the caller must close the input stream in a `try-with-resources` block at the call site.

Comparing `total > maxBytes - read` prevents integer overflow when accumulating byte counts. Never use client-supplied filenames directly as storage paths; temporary filenames are generated randomly by the system.

## 6. Securing the Staging Directory and Temporary File Lifecycle

Temporary files may hold internal reports, customer records, or sensitive logs. Treat the staging directory as protected data storage:

- Place the staging directory outside the web root and never serve temporary files over HTTP.
- Grant read/write permissions only to the application service account using ACLs or OS permissions suited to your deployment environment.
- Generate random filenames; never construct paths from user-supplied names.
- Monitor remaining disk space and enforce total staging quota limits.
- Close file handles before uploading or deleting; this is especially important on Windows.
- Delete files when jobs finish, fail permanently, or are canceled.
- Run a periodic stale-file cleanup task to handle cases where a process is killed before `finally` runs.
- Never write file contents, upload URLs, or tokens to logs.

Do not delete a temporary file immediately when a worker starts uploading if the HTTP client is still reading from it. Delete the file only after the upload request finishes and the completion step has been handled per policy. For asynchronous workers, persist job metadata and keep the temporary file intact until the worker truly finishes.

If jobs can run across multiple hosts or sit on a shared queue, a local file path may not exist on another worker. In that case, store files in object storage or a shared volume with proper access controls; the queue passes only the object reference, size, checksum, and required metadata.

## 7. Requesting the Upload URL and Streaming the File

Once staging finishes, the application has a safe filename and exact byte length. Call the Slack Web API using a bot token with the `files:write` scope to request an upload URL. Do not use an Incoming Webhook for this step.

Example Slack SDK call logic:

```java
FilesGetUploadURLExternalResponse allocation = methods
    .filesGetUploadURLExternal(request -> request
        .filename(safeFileName)
        .length(stagedFile.length())
    );

if (!allocation.isOk()) {
    throw new SlackUploadException(allocation.getError());
}

String uploadUrl = allocation.getUploadUrl();
String fileId = allocation.getFileId();
```

Response types and builders must match your active Slack SDK version. `uploadUrl` is the Slack-issued upload URL; `fileId` is the identifier needed to finalize later. Treat the upload URL as a temporary credential: never write it to logs, traces, or public exceptions.

Next, transfer the file bytes to the upload URL. With Java's `HttpClient`, `BodyPublishers.ofFile(path)` streams content from disk during transmission instead of loading the whole file into a `byte[]`:

```java
HttpRequest uploadRequest = HttpRequest.newBuilder(URI.create(uploadUrl))
    .header("Content-Type", "application/octet-stream")
    .POST(HttpRequest.BodyPublishers.ofFile(stagedFile.path()))
    .build();

HttpResponse<String> uploadResponse = httpClient.send(
    uploadRequest,
    HttpResponse.BodyHandlers.ofString()
);

if (uploadResponse.statusCode() < 200 || uploadResponse.statusCode() >= 300) {
    throw new SlackBinaryUploadException(uploadResponse.statusCode());
}
```

Requests sent to the upload URL are not ordinary Web API requests. Do not add the bot token to the `Authorization` header of the upload request unless a specific endpoint contract requires it; the upload URL was already issued by Slack to accept bytes. In particular, never forward a bot token to a different host merely because a URL appeared in an API response.

In production, set timeouts suited to file size and network throughput, cap concurrent uploads, and keep full URLs out of error messages. For very large files or reactive clients, you can use Spring `WebClient` with `DataBufferUtils.read(path, ...)` to emit buffers sequentially; make sure buffers are properly released if requests are canceled.

## 8. Finalizing the Upload and Sharing into a Channel or Thread

After the upload endpoint accepts the bytes, call `files.completeUploadExternal` with `file_id`. Conceptual payload example:

```json
{
  "files": [
    {
      "id": "F012ABCDEF",
      "title": "Task Processing Report EXP-8241"
    }
  ],
  "channel_id": "C012ABCDEF",
  "initial_comment": "Task result report is ready.",
  "thread_ts": "1734081300.000200"
}
```

The `file_id`, channel ID, and timestamp above are illustrative. `channel_id` selects where to share; if the file should appear in a thread, supply the `thread_ts` of the parent message in that same channel. `initial_comment` is the accompanying message. If no destination channel is provided, the file may finalize without being shared to the intended channel.

Slack SDK example:

```java
FilesCompleteUploadExternalResponse completed = methods
    .filesCompleteUploadExternal(request -> request
        .files(List.of(
            ExternalUpload.builder()
                .id(fileId)
                .title(title)
                .build()
        ))
        .channelId(channelId)
        .initialComment("Task result report is ready.")
        .threadTs(threadRootTs)
    );

if (!completed.isOk()) {
    throw new SlackUploadCompletionException(completed.getError());
}
```

The `ExternalUpload` type and builders may vary across Slack SDK versions. If not sharing into a thread, omit `threadTs`; if no message is needed, omit `initialComment`. Record `SHARED` status only after a valid completion response confirms the file is attached to the intended destination.

## 9. State Machine for Handling Inter-Step Errors

Because uploads involve multiple independent requests, each job's state must be persisted. A reference model:

| State | Meaning | Next action |
| --- | --- | --- |
| `RECEIVED` | Upload request received. | Validate permissions, metadata, and limits. |
| `STAGING` | Writing stream to temporary file. | Count bytes, compute checksum, abort if over limit. |
| `STAGED` | Temporary file complete with exact length. | Request upload URL. |
| `URL_ALLOCATED` | Obtained `upload_url` and `file_id`. | Transfer bytes. |
| `BYTES_UPLOADED` | Upload endpoint accepted bytes. | Call completion step. |
| `COMPLETING` | Calling `files.completeUploadExternal`. | Await response and record outcome. |
| `SHARED` | File finalized and shared to requested target. | Persist metadata, clean up temporary file. |
| `RETRYABLE_FAILURE` | Transient error eligible for retry. | Schedule retry for the exact step per policy. |
| `COMPLETION_UNKNOWN` | Timeout or disconnect leaving Slack completion status unknown. | Reconcile before calling again. |
| `FAILED_FINAL` | Data, permission, or config error that cannot auto-retry. | Alert operations and clean up file per policy. |
| `CLEANUP_PENDING` | Upload finished, but temporary file could not yet be deleted. | Retry deletion via background task. |

Persist `uploadJobId`, `tenantId`, `installationId`, `teamId`, normalized filename, size, checksum, `fileId`, state, attempt count, and update timestamp. `upload_url` is time-limited sensitive data; if you must store it temporarily to resume a job, protect it like a secret and delete it once no longer needed. Never use the upload URL as a long-term identifier.

## 10. Error Handling at Each Stage

| Stage | Common errors | How to handle |
| --- | --- | --- |
| Intake / staging | File exceeds limit, interrupted stream, disk full. | Stop reading, delete partial file, return appropriate error; do not call Slack. |
| Request URL | Invalid token, missing `files:write`, rate limit, network error. | Classify error; fix permissions/secret or retry per `Retry-After` and backoff. |
| Upload bytes | Timeout, HTTP error, modified or unreadable file. | Verify staged file is intact; never call complete without confirmed upload. |
| Complete | Invalid `file_id`, wrong channel, missing permission, or transient error. | Check installation/destination; separate definite failures from ambiguous outcomes. |
| Cleanup | Open file handle, delete permission denied, abrupt process termination. | Close handles, transition to `CLEANUP_PENDING`, run stale-file cleanup job. |

Never blindly retry the same operation. For example, if requesting the upload URL clearly fails before Slack issues a `file_id`, you can retry requesting the URL per policy. If byte upload times out, the endpoint may have received part or all of the payload; treat the outcome as ambiguous, inspect job state, and start a fresh controlled upload attempt when needed. Never call `files.completeUploadExternal` unless byte transfer completion is confirmed.

If the complete step times out, Slack may already have finalized and shared the file even though the application did not receive the response. Do not immediately start a brand-new file upload and share it again. Mark `COMPLETION_UNKNOWN`, persist `file_id`, channel, and timestamp; reconcile through an appropriate file lookup API if the app has the required scope or via an operational workflow. Start a new attempt only after confirming the file was not shared or explicitly deciding to replay.

## 11. Retries, Rate Limits, and Avoiding Duplicate Uploads

The Slack Web API can return HTTP 429 when rate limits are exceeded. Respect the `Retry-After` header, cap retry attempts, and use backoff with jitter for transient errors. Never retry authentication, missing-scope, oversized-file, invalid-payload, or invalid-channel errors without fixing the root cause first.

An upload job can produce duplicate file records if a worker restarts at the wrong point. To reduce that risk:

- Use a unique `uploadJobId` at the application layer and persist state durably after each stage.
- Keep the staged file immutable throughout an upload attempt; never modify contents after computing length and checksum.
- Persist `file_id` immediately upon receiving the upload URL.
- Never spawn a new job merely because a worker missed a response; determine the prior stage's outcome first.
- Handle `COMPLETION_UNKNOWN` via reconciliation to avoid repeating completion or sharing a file twice.
- Lock processing on `uploadJobId` so two workers never upload the same job simultaneously.

`uploadJobId` is an internal idempotency key, not a guarantee that every Slack endpoint natively supports idempotency keys. Concurrency locking and state persistence must be managed in your application's database or queue.

## 12. Validating Files and Protecting Data

Client-supplied filenames and MIME types can be untrustworthy. Before uploading, you should:

- Normalize filenames, stripping paths, control characters, and misleading names.
- Validate file extensions alongside MIME types and content signatures when appropriate.
- Enforce a file type allowlist if the business flow only permits PDF, CSV, images, or specific formats.
- Scan for malware per system security requirements before sharing.
- Verify that the requester is authorized to send the file and the target channel is authorized to receive that data.
- Never place tokens, webhook URLs, login credentials, or unnecessary personal data in files or comments.
- Never write file contents, upload URLs, or tokens to logs and traces.

Slack files shared in a channel can be viewed or downloaded by many members. A bot's posting permission does not substitute for audience checks. For Slack Connect channels or channels with external members, apply data classification policies before sharing.

## 13. Cleanup and Recovery After Application Shutdown

A `finally` block cleans up files during normal execution, but it does not run on power loss, killed processes, or abrupt container termination. Therefore, schedule a stale staging file cleanup job:

1. Every temporary file is tracked with job metadata and creation timestamp.
2. The cleanup job finds files older than the configured retention window.
3. Before deleting, verify the job is not actively in `STAGING`, `URL_ALLOCATED`, `BYTES_UPLOADED`, or `COMPLETING`.
4. Mark `CLEANUP_PENDING`, close any open handles if possible, and delete the file.
5. Record deletion status; if deletion fails, retry on the next cleanup cycle.

Never delete a file currently being uploaded by another worker. In multi-instance environments, use leases/locks or durable job state so cleanup never touches active files. If using object storage, apply lifecycle policies under a dedicated prefix and retain objects long enough for legitimate retries.

## 14. End-to-End Processing Flow Example in Spring

An application service can coordinate the steps while dedicated adapters call the Slack Web API and the HTTP upload endpoint:

```java
public UploadedSlackFile upload(
        InputStream source,
        String originalName,
        String channelId,
        String threadRootTs) throws Exception {

    String safeName = fileNamePolicy.normalize(originalName);
    StagedFile staged = stagingService.stage(source, maxUploadBytes);

    try {
        FilesGetUploadURLExternalResponse allocation = methods
            .filesGetUploadURLExternal(request -> request
                .filename(safeName)
                .length(staged.length())
            );
        requireOk(allocation.isOk(), allocation.getError());

        binaryUploader.postFile(
            allocation.getUploadUrl(),
            staged.path()
        );

        FilesCompleteUploadExternalResponse completed = methods
            .filesCompleteUploadExternal(request -> request
                .files(List.of(ExternalUpload.builder()
                    .id(allocation.getFileId())
                    .title(safeName)
                    .build()))
                .channelId(channelId)
                .threadTs(threadRootTs)
                .initialComment("Attached file has been uploaded.")
            );
        requireOk(completed.isOk(), completed.getError());

        return UploadedSlackFile.from(completed);
    } finally {
        stagingService.deleteWhenSafe(staged.path());
    }
}
```

This is an outline showing processing order; `StagedFile`, `stagingService`, `binaryUploader`, `requireOk`, and `UploadedSlackFile` are application-defined components. In production, do not rely solely on `finally` to decide file deletion if the completion step yields an ambiguous result. Persist job state first, handle `COMPLETION_UNKNOWN`, and delete only once a safe disposition is reached.

If the service runs asynchronously, never retain a web request's `InputStream` after the HTTP response finishes. Stage the file first, persist the job, and pass a file reference to the worker. If the worker runs on a different instance, store the file in storage accessible to that worker.

## 15. Testing Size, Streaming, and Inter-Step Errors

Unit tests should cover:

- Small files, files right at the threshold, and files exceeding `maxUploadBytes`.
- Normally terminating streams, streams throwing `IOException` mid-read, and streams of unknown initial length.
- Counted size matching `Files.size` after staging.
- Upload payload transferred via streaming without calling `readAllBytes` for large files.
- Normalized filenames preventing path traversal.
- Temporary files deleted when staging fails or jobs finish safely.
- `files.getUploadURLExternal` failure preventing upload or complete calls.
- Byte upload failure preventing complete calls.
- Explicit complete failures classified accurately; timeouts routed to `COMPLETION_UNKNOWN`.
- Retries not letting multiple workers process the same `uploadJobId`.
- Cleanup never deleting a file currently being uploaded.

Integration tests should use a sandbox workspace and channel, dummy files without real customer data, and credentials with minimal required scopes. Verify that the file appears in the exact channel after the complete step, and verify `thread_ts` when sharing to a thread. Simulate HTTP 429, network errors, permission errors, and timeouts with HTTP stubs so tests do not depend on real Slack outages.

## 16. Pre-Deployment Checklist for File Uploads

- [ ] App has `files:write` scope and credentials belong to the exact workspace.
- [ ] Flow uses `files.getUploadURLExternal`, byte upload, and `files.completeUploadExternal`.
- [ ] Size is measured in exact bytes and validated against application limits.
- [ ] Streams are read in bounded buffers without loading entire large files onto the heap.
- [ ] Temporary files live in a dedicated directory with restricted permissions and quotas.
- [ ] Upload URLs are treated as temporary secrets; never logged and never sent with the bot token to the upload endpoint.
- [ ] Staged files remain intact across retries and accessible to required workers.
- [ ] Per-step status and `file_id` are persisted durably.
- [ ] Timeouts during upload/complete are classified as unknown outcomes and reconciled.
- [ ] Retries are bounded, respect `Retry-After`, and avoid duplicate shared files.
- [ ] Cleanup handles process crashes and never deletes active files.
- [ ] Target channel/thread has passed permission and data policy checks.

## 17. Key Takeaways

Uploading files to Slack is a multi-stage workflow: request `upload_url` and `file_id` via `files.getUploadURLExternal`, stream bytes, and call `files.completeUploadExternal` to finalize and share to a channel or thread. The `length` parameter must be the exact byte count; for streams of unknown length, stage to a size-bounded temporary file before requesting the URL.

In Java/Spring, use small buffers, secure temporary files, streaming upload bodies, and concurrency limits. Persist state after every stage to handle errors, timeouts, and retries without creating duplicate files. Delete temporary files after jobs finish safely and run background cleanup for process crashes. Mark success only after Slack confirms completion; verify permissions, channels, and data before sharing so files reach the right recipients without leaking information.
