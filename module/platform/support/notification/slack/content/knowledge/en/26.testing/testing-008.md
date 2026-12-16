# Testing multi-step uploads, timeouts, and file completion errors

## 1. Why must file uploads be tested step by step?

When sending a file to Slack via the Web API, the application does not make a single request. The modern upload flow consists of three distinct steps:

1. Call `files.getUploadURLExternal` to request an upload URL and `file_id`.
2. Send the file bytes to the upload URL returned by Slack.
3. Call `files.completeUploadExternal` to finalize the file and, if needed, share it into a conversation.

A failure at any step can leave a file incomplete, unshared, or leave the application unaware of the final outcome. Testing only the case where all three steps succeed allows timeouts and retries to leave orphaned files, repeat uploads, or trigger duplicate shares.

For `SUPPORT_NOTIFICATION_SLACK`, tests must verify API call ordering, byte integrity, per-stage error handling, and delivery state persistence. Never mark a file as sent merely because the byte-upload step returned success; Slack only finishes the flow after `files.completeUploadExternal` succeeds.

## 2. Contract of the v2 upload flow

Legacy `files.upload` has been replaced by the external upload workflow. Do not build new upload flows on the deprecated method. The v2 workflow defines these roles:

| Step | Slack API/endpoint | Main inputs | Result to persist |
|---|---|---|---|
| Request URL | `files.getUploadURLExternal` | `filename`, `length` in bytes | `upload_url`, `file_id` |
| Upload bytes | HTTP request to `upload_url` | File content | HTTP outcome of upload |
| Complete/share | `files.completeUploadExternal` | `files` containing `file_id`, optional `channel_id`, `initial_comment` | `ok`, file metadata, and sharing state |

`upload_url` is a URL issued by Slack for that specific upload. Use the returned URL verbatim without assembling hostnames or paths yourself. This URL may carry temporary authorization; never log it or return it to clients.

The bot token is used when calling the Slack Web API for requesting the URL and completing the file. The upload URL is a separate endpoint returned in the response; do not automatically attach the bot token to the byte-upload request. Keep the HTTP client carrying the Authorization header separate from the upload HTTP client to avoid leaking the token to another host.

## 3. Request and response of `files.getUploadURLExternal`

The request requires the filename and file size in bytes:

```http
POST https://slack.com/api/files.getUploadURLExternal
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "filename": "incident-report.pdf",
  "length": 48231
}
```

A successful response looks like:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/example-upload-token",
  "file_id": "F012ABCDEF"
}
```

Points to verify:

- `ok` must be boolean `true`.
- `upload_url` must exist and be a valid HTTPS URL.
- `file_id` must exist and be non-empty.
- `length` sent must equal the exact number of bytes to be uploaded, not the character length of the filename or text content.
- `filename` must be sanitized and contain no machine file paths or sensitive data.

If the response has `ok: false`, do not proceed to upload. Record the normalized error code and handle by error category. If the HTTP request times out and it is unknown whether Slack created an upload slot, store an unknown state for reconciliation or create a new attempt per policy; do not assume Slack did not process the request.

## 4. Uploading bytes to `upload_url`

After receiving the URL, the application posts the file content to that URL per Slack's upload contract. A cURL example typically uses the multipart field `file`:

```bash
curl -X POST \
  -F "file=@incident-report.pdf" \
  "${UPLOAD_URL}"
```

The byte-upload request differs from Web API requests: do not send a JSON `channel`, do not call `/api/files.upload`, and do not attach the bot token to the upload URL headers unless that specific endpoint's contract explicitly requires it. Follow the exact contract returned by Slack and preserve the file bytes intact.

When testing, verify:

- The request targets the exact `upload_url` returned in step 1.
- The form contains the `file` field and expected filename.
- The byte payload matches the source file.
- Actual byte size matches the registered `length`.
- No Authorization header containing the bot token is present on the upload request.
- Upload is considered successful only when the upload endpoint's HTTP status and response body indicate success per the current contract.

Do not call `files.completeUploadExternal` unless upload success has been confirmed.

### Example upload adapter with Spring `WebClient`

For small files already in memory, an adapter can send the multipart `file` field as follows:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.http.client.MultipartBodyBuilder;

public final class WebClientFileBytesUploader implements FileBytesUploader {
    private final WebClient uploadClient;

    public WebClientFileBytesUploader(WebClient uploadClient) {
        this.uploadClient = uploadClient;
    }

    @Override
    public UploadResult upload(String uploadUrl, String filename, byte[] bytes) {
        URI uri = URI.create(uploadUrl);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Slack upload URL must use HTTPS");
        }

        ByteArrayResource filePart = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return filename;
            }
        };

        MultipartBodyBuilder multipart = new MultipartBodyBuilder();
        multipart.part("file", filePart)
            .contentType(MediaType.APPLICATION_OCTET_STREAM);

        ResponseEntity<String> response = uploadClient.post()
            .uri(uri)
            .contentType(MediaType.MULTIPART_FORM_DATA)
            .body(BodyInserters.fromMultipartData(multipart.build()))
            .exchangeToMono(clientResponse -> clientResponse.toEntity(String.class))
            .block(Duration.ofSeconds(30));

        if (response == null) {
            throw new UploadTimeoutException("upload_response_missing");
        }
        return new UploadResult(
            response.getStatusCode().value(),
            response.getStatusCode().is2xxSuccessful()
        );
    }
}
```

This snippet illustrates small files; imports can be optimized by your IDE for your Spring version. In configuration, `uploadClient` must be a separate WebClient without any filter automatically injecting `Authorization: Bearer ...`. Use a repeatable `Resource`/stream for large files to avoid holding the entire content on the heap. `UploadTimeoutException` is an application exception; if a timeout occurs after sending the request, the state must become `UPLOAD_UNKNOWN`.

## 5. Completing the file with `files.completeUploadExternal`

After the byte upload succeeds, call the completion API using the `file_id` from the first step. To share into a channel, pass a `channel_id` permitted by the resolver:

```http
POST https://slack.com/api/files.completeUploadExternal
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "files": [
    {
      "id": "F012ABCDEF",
      "title": "Incident Report"
    }
  ],
  "channel_id": "C012ABCDEF",
  "initial_comment": "The investigation report is ready."
}
```

`files` is a list of uploaded files, each referencing `id` and optionally `title`. Multiple files can be completed in one request per the method contract. `channel_id` and `initial_comment` are used when sharing the file into a conversation with a comment.

Abbreviated success response example:

```json
{
  "ok": true,
  "files": [
    {
      "id": "F012ABCDEF",
      "name": "incident-report.pdf",
      "title": "Incident Report",
      "size": 48231
    }
  ]
}
```

Transition the delivery to `COMPLETED` or `SHARED` only after verifying `ok: true` and that the file ID in the response matches the file being processed. If no conversation is specified, the file may be completed in a private state per Slack behavior; do not assume the file automatically appears in a channel.

### Example completion request with WebClient

The Web API part can use a client pinned to Slack's base URL that attaches the bot token:

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public JsonNode completeUpload(
        WebClient slackApiClient,
        String botToken,
        String fileId,
        String title,
        String channelId,
        String initialComment) {

    Map<String, Object> file = Map.of("id", fileId, "title", title);
    Map<String, Object> body = new LinkedHashMap<>();
    body.put("files", List.of(file));
    if (channelId != null && !channelId.isBlank()) {
        body.put("channel_id", channelId);
    }
    if (initialComment != null && !initialComment.isBlank()) {
        body.put("initial_comment", initialComment);
    }

    JsonNode response = slackApiClient.post()
        .uri("/files.completeUploadExternal")
        .headers(headers -> headers.setBearerAuth(botToken))
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(body)
        .retrieve()
        .bodyToMono(JsonNode.class)
        .block(Duration.ofSeconds(15));

    if (response == null || !response.path("ok").asBoolean(false)) {
        String error = response == null ? "empty_response"
            : response.path("error").asText("unknown_error");
        throw new SlackApiRejectedException(error);
    }
    return response;
}
```

This illustrative method belongs inside a class configuring `slackApiClient` with base URL `https://slack.com/api`. `SlackApiRejectedException` is an application exception. Production code must distinguish HTTP 429/5xx, timeouts, and `ok: false` responses rather than folding all failures into one retryable exception. Never use a client with a bearer-token filter to send requests to `upload_url`.

## 6. Distinguishing three types of outcomes

Do not collapse the state of all three steps into a single `uploaded` flag:

| State | Meaning | Shared in channel yet? |
|---|---|---|
| `URL_RESERVED` | Slack issued `file_id` and `upload_url` | No |
| `BYTES_UPLOADED` | Upload endpoint confirmed receiving bytes | No |
| `COMPLETED_PRIVATE` | Slack finalized the file without attaching a channel | Does not mean shared in a channel |
| `SHARED` | Slack finalized the file and accepted sharing into the channel | Yes, per response/API contract |
| `UNKNOWN` | Timeout/lost response left a step's outcome uncertain | Must not be assumed |
| `FAILED` | Step explicitly failed and current attempt cannot proceed | No |

If your product only needs private file uploads, the terminal state may differ from `SHARED`. Use state names that accurately reflect the use case. Never mark `SHARED` merely because the byte-upload step returned `ok: true`.

## 7. State machine for multi-step uploads

An application state machine can represent each stage:

```mermaid
stateDiagram-v2
    [*] --> REQUESTING_URL
    REQUESTING_URL --> URL_RESERVED: getUploadURLExternal ok
    REQUESTING_URL --> FAILED: API reject
    REQUESTING_URL --> UNKNOWN: timeout
    URL_RESERVED --> UPLOADING: start upload
    UPLOADING --> BYTES_UPLOADED: upload confirmed
    UPLOADING --> FAILED: definite upload error
    UPLOADING --> UPLOAD_UNKNOWN: timeout / connection lost
    UPLOAD_UNKNOWN --> BYTES_UPLOADED: reconcile upload success
    UPLOAD_UNKNOWN --> UPLOADING: retry same upload if still valid
    BYTES_UPLOADED --> COMPLETING: call completeUploadExternal
    COMPLETING --> SHARED: ok and channel share confirmed
    COMPLETING --> COMPLETED_PRIVATE: ok without channel
    COMPLETING --> COMPLETION_REJECTED: definitive API error
    COMPLETING --> COMPLETION_UNKNOWN: timeout
    COMPLETION_UNKNOWN --> SHARED: reconcile share exists
    COMPLETION_UNKNOWN --> COMPLETED_PRIVATE: reconcile private file
    COMPLETION_UNKNOWN --> COMPLETING: retry only when safe
```

A production state machine may also include `CANCELLED`, `QUARANTINED`, or `CLEANUP_PENDING`. Every state transition should be persisted durably along with timestamp, attempt number, and error code. Never use one step's state to assume the next step succeeded.

## 8. Persisting attempts and per-file state

For file uploads, store one record per file and one attempt record per stage or try. Minimal schema example:

```sql
CREATE TABLE slack_file_upload (
    upload_id          UUID PRIMARY KEY,
    delivery_id        UUID NOT NULL,
    workspace_id       VARCHAR(80) NOT NULL,
    channel_id         VARCHAR(80),
    filename           VARCHAR(255) NOT NULL,
    content_length     BIGINT NOT NULL,
    content_sha256     VARCHAR(64) NOT NULL,
    slack_file_id      VARCHAR(80),
    status             VARCHAR(32) NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL,
    updated_at         TIMESTAMPTZ NOT NULL,
    completed_at       TIMESTAMPTZ,
    shared_at          TIMESTAMPTZ,
    last_error_code    VARCHAR(120)
);

CREATE TABLE slack_file_upload_attempt (
    attempt_id         UUID PRIMARY KEY,
    upload_id          UUID NOT NULL REFERENCES slack_file_upload(upload_id),
    stage              VARCHAR(32) NOT NULL,
    attempt_number     INTEGER NOT NULL,
    started_at         TIMESTAMPTZ NOT NULL,
    finished_at        TIMESTAMPTZ,
    outcome            VARCHAR(32),
    http_status        INTEGER,
    slack_error_code   VARCHAR(120)
);
```

Do not store `upload_url` long-term unless immediately required for reconciliation; it is a temporary URL that may carry upload authorization. If temporary storage is unavoidable, encrypt it at rest, restrict read access, and enforce a TTL/deletion upon completion. Never store bot tokens in upload tables.

Persisting `content_length` and a hash like SHA-256 lets you verify file integrity before uploading and across retries. For large files, compute hashes via streaming instead of loading everything into memory.

## 9. Testing API call ordering

Happy-path tests must confirm the exact sequence:

1. Call `files.getUploadURLExternal` with filename and length.
2. Extract `upload_url` and `file_id` from the response.
3. Upload the exact bytes to that URL.
4. Only after upload succeeds, call `files.completeUploadExternal`.
5. Complete request contains the exact `file_id`, title, and channel if sharing.
6. Complete response has `ok: true` and matching file ID.
7. Delivery persists the final state and file reference.

Verify the invocation count of each stage. On the happy path, each file has one URL request, one successful upload, and one completion call. If upload fails, completion count must be 0. If URL reservation fails, neither upload nor completion may be called.

## 10. Creating test doubles for the three stages

Decoupling orchestration from the HTTP client lets unit tests run without real Slack:

```java
public interface SlackFileApi {
    UploadSlot requestUploadUrl(String filename, long length);
    CompletedFile completeUpload(String fileId, String title,
                                 String channelId, String initialComment);
}

public interface FileBytesUploader {
    UploadResult upload(String uploadUrl, String filename, byte[] bytes);
}

public record UploadSlot(String fileId, String uploadUrl) {}
public record UploadResult(int httpStatus, boolean successful) {}
public record CompletedFile(String fileId, boolean shared) {}
```

These interfaces and records are application abstractions, not built-in Slack SDK classes. Unit tests can mock `SlackFileApi` and `FileBytesUploader` to simulate success, failures, or timeouts at the exact stage desired.

The orchestrator must remain responsible for transitioning state after each step and recording attempts. Never let test doubles mutate state in place of production code; doing so prevents tests from verifying real orchestration.

## 11. Java orchestrator example

A synchronous skeleton illustrating the sequence:

```java
public class SlackFileUploadService {
    private final SlackFileApi slackFileApi;
    private final FileBytesUploader uploader;
    private final FileUploadRepository repository;

    public SlackFileUploadService(
            SlackFileApi slackFileApi,
            FileBytesUploader uploader,
            FileUploadRepository repository) {
        this.slackFileApi = slackFileApi;
        this.uploader = uploader;
        this.repository = repository;
    }

    public CompletedFile uploadAndShare(
            UUID uploadId,
            String filename,
            byte[] bytes,
            String channelId,
            String comment) {

        repository.markRequestingUrl(uploadId);
        UploadSlot slot = slackFileApi.requestUploadUrl(filename, bytes.length);
        repository.recordFileId(uploadId, slot.fileId());
        repository.markUrlReserved(uploadId);

        repository.markUploading(uploadId);
        UploadResult upload = uploader.upload(slot.uploadUrl(), filename, bytes);
        if (!upload.successful()) {
            repository.markUploadFailed(uploadId, upload.httpStatus());
            throw new FileUploadFailedException("upload_stage_failed");
        }
        repository.markBytesUploaded(uploadId);

        repository.markCompleting(uploadId);
        try {
            CompletedFile completed = slackFileApi.completeUpload(
                slot.fileId(), filename, channelId, comment
            );
            repository.markCompleted(uploadId, completed.shared());
            return completed;
        } catch (SlackApiRejectedException rejected) {
            repository.markCompletionRejected(uploadId, rejected.getCode());
            throw rejected;
        } catch (CompletionUnknownException unknown) {
            repository.markCompletionUnknown(uploadId, unknown.getMessage());
            throw unknown;
        }
    }
}
```

`FileUploadRepository` and the exceptions are application-defined components. This abbreviated code shows stage sequencing without yet adding transactions, retries, timeouts, or unknown outcomes. In production, each API call must record an attempt and classify exceptions before deciding state transitions.

Do not hold a database transaction open across the three network requests. Each state transition should commit separately so a process restart can resume from the latest confirmed step.

## 12. Testing the happy path with Mockito

JUnit 5 and Mockito example verifying stage ordering at the orchestration level:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.mockito.Mockito;

class SlackFileUploadServiceTest {
    @Test
    void uploadsBytesBeforeCompletingFile() {
        SlackFileApi api = Mockito.mock(SlackFileApi.class);
        FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
        FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

        when(api.requestUploadUrl("report.pdf", 4))
            .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
        when(uploader.upload(
                "https://files.slack.test/upload/abc", "report.pdf", new byte[]{1, 2, 3, 4}))
            .thenReturn(new UploadResult(200, true));
        when(api.completeUpload("F123", "report.pdf", "C123", "Report ready"))
            .thenReturn(new CompletedFile("F123", true));

        SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);
        CompletedFile result = service.uploadAndShare(
            UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
        );

        assertEquals("F123", result.fileId());
        assertEquals(true, result.shared());

        InOrder order = inOrder(api, uploader);
        order.verify(api).requestUploadUrl("report.pdf", 4);
        order.verify(uploader).upload(
            "https://files.slack.test/upload/abc", "report.pdf", new byte[]{1, 2, 3, 4}
        );
        order.verify(api).completeUpload("F123", "report.pdf", "C123", "Report ready");
        verify(repository).markBytesUploaded(Mockito.any());
    }
}
```

This is an illustrative example; add `UUID` imports, repository method declarations, and exceptions matching your project packages. The test confirms orchestration executes all three stages in order. Separate tests should verify state transitions and actual request contents at the HTTP adapter.

## 13. Testing upload URL reservation failures

When `files.getUploadURLExternal` returns `ok: false` or an explicit HTTP error:

- Record stage `REQUEST_URL` along with the error code.
- Do not call the upload endpoint.
- Do not call `files.completeUploadExternal`.
- Do not persist a fake `file_id` or empty `upload_url`.
- Classify configuration, scope, file-length, or transient errors.

Tests to include:

| Scenario | Expected result |
|---|---|
| `ok: false`, `missing_scope` | Stop, permission-error state, no upload |
| `ok: false`, invalid parameter error | Stop, do not retry unchanged payload |
| HTTP 429 | Respect `Retry-After` before retrying per policy |
| HTTP 5xx | Bounded retry per policy |
| Timeout, unknown whether Slack created slot | `REQUEST_URL_UNKNOWN`, do not assume `file_id` exists |
| Response `ok: true` but missing `file_id` or `upload_url` | Response contract error, no upload |

If this step times out, Slack may have created a file slot while the response was lost. A new try may allocate another slot. Record the old attempt as `UNKNOWN`, avoid overwriting data, and avoid marking a permanent failure without reconciliation. If there is no way to look up the slot because `file_id` was never received, a new attempt can be started per retry policy, accepting potential orphan upload slots and backing them with appropriate cleanup/retention procedures.

## 14. Testing byte-upload errors

Byte uploads can fail due to timeouts, connection resets, non-success HTTP statuses, file size mismatches, or an expired/invalid upload URL.

Verify:

- Complete is never called if upload is not confirmed.
- `file_id` is not altered within the same attempt merely because upload failed.
- File is not recorded as `SHARED` or `COMPLETED`.
- HTTP status and normalized error category are persisted.
- Upload URL and file bytes are not logged.
- Retries adhere to the upload endpoint's capabilities and URL lifetime; no infinite loop.

If the upload times out, the server may have received all bytes while the response was lost. This is `UPLOAD_UNKNOWN`, not a guaranteed `UPLOAD_FAILED`. If the URL remains valid and the endpoint contract permits resending the same content, you can retry uploading with the same `file_id` and bytes; if unverifiable, initiate a new attempt under cleanup and reconciliation procedures. Never call complete until upload success is evidenced.

## 15. Testing `files.completeUploadExternal` errors

This step determines whether the file is finalized and shared. Cases to test:

| Scenario | Expected behavior |
|---|---|
| `ok: true`, matching file ID | Transition to `COMPLETED` or `SHARED` per channel |
| `ok: false`, `not_in_channel` | Record channel-permission error; do not mark shared |
| `ok: false`, `missing_scope` | Record scope error; require installation fix |
| `ok: false`, invalid file ID | Stop attempt and investigate upload state |
| HTTP 429 | Wait per `Retry-After`; evaluate completion semantics before retrying |
| HTTP 5xx | Record outcome; if unclear whether Slack completed, reconcile before retrying |
| Timeout after sending request | `COMPLETION_UNKNOWN`; no blind repeat call |
| Response `ok: true` but file missing from expected results | Do not confirm shared; reconcile file metadata |

Do not treat a successful byte upload as sufficient to report the file as shared. When completion returns an error, preserve the uploaded-but-incomplete state so processing can resume without re-uploading bytes when unnecessary.

## 16. Timeouts and unknown outcomes

Timeouts differ from explicit rejections. When a client times out, the application does not know how far Slack processed the request. For multi-step uploads, identify which stage timed out:

| Stage | Risk when response is lost | Handling direction |
|---|---|---|
| `getUploadURLExternal` | Slack may have created a slot while application lacks `file_id` | Record `REQUEST_URL_UNKNOWN`; bounded retry and monitor orphan slots |
| Upload bytes | Slack may have received partial or full bytes | Record `UPLOAD_UNKNOWN`; verify/retry same slot if contract allows |
| `completeUploadExternal` | File may have been finalized/shared while response was lost | Record `COMPLETION_UNKNOWN`; inspect file/share before calling again |

Never turn all timeouts into `FAILED` and never turn them into `RETRY_NOW`. Use `UNKNOWN` states to indicate the application needs reconciliation.

## 17. Reconciling after completion timeouts

When `files.completeUploadExternal` times out, Slack may have finalized and shared the file into the channel. Calling it again immediately can fail because completion already occurred or complicate delivery state.

Reconciliation workflow:

1. Preserve `file_id`, `channel_id`, attempt ID, and `COMPLETION_UNKNOWN` state.
2. Call `files.info` with `file_id` if the token has suitable permissions to read file metadata.
3. Check whether the file exists, metadata matches, and share entries include the target channel.
4. If confirmed shared to the right channel, update to `SHARED` and persist metadata.
5. If the file is finalized but not shared to the target channel, do not assume the old complete call can simply rerun; pick the next action according to the API contract and file permissions.
6. If the file is not found or the result remains inconclusive, keep an unknown state and route to a bounded retry/reconciliation queue.

`files.info` is one metadata reconciliation source; share schemas can vary by conversation type and access rights. Without enough evidence to confirm the channel, you may need to reconcile against message/file events or conversation history depending on architecture. Never infer success solely because `file_id` exists.

## 18. Testing that complete is never called when upload fails

This is a critical invariant: Slack must not be asked to complete a file when the application has not confirmed byte upload succeeded.

Test example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void doesNotCompleteWhenBytesUploadFails() {
    SlackFileApi api = Mockito.mock(SlackFileApi.class);
    FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
    FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

    when(api.requestUploadUrl("report.pdf", 4))
        .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
    when(uploader.upload(Mockito.anyString(), Mockito.anyString(), Mockito.any()))
        .thenReturn(new UploadResult(500, false));

    SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);

    assertThrows(FileUploadFailedException.class, () -> service.uploadAndShare(
        UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
    ));

    verify(api, never()).completeUpload(Mockito.anyString(), Mockito.anyString(),
        Mockito.anyString(), Mockito.anyString());
    verify(repository).markUploadFailed(Mockito.any(), Mockito.eq(500));
}
```

This test verifies the stop condition at the upload stage. In production, `UploadResult` should also carry an error category and retryability rather than relying solely on an integer status.

## 19. Testing completion errors and never marking shared

When completion is explicitly rejected, bytes were uploaded yet the file is not confirmed complete. Tests must prove the application records the error at the right stage and never transitions to `SHARED`:

```java
@Test
void recordsCompletionRejectionWithoutMarkingFileShared() {
    SlackFileApi api = Mockito.mock(SlackFileApi.class);
    FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
    FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

    when(api.requestUploadUrl("report.pdf", 4))
        .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
    when(uploader.upload(Mockito.anyString(), Mockito.anyString(), Mockito.any()))
        .thenReturn(new UploadResult(200, true));
    when(api.completeUpload("F123", "report.pdf", "C123", "Report ready"))
        .thenThrow(new SlackApiRejectedException("not_in_channel"));

    SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);

    assertThrows(SlackApiRejectedException.class, () -> service.uploadAndShare(
        UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
    ));

    verify(repository).markBytesUploaded(Mockito.any());
    verify(repository).markCompletionRejected(Mockito.any(), Mockito.eq("not_in_channel"));
    verify(repository, never()).markCompleted(Mockito.any(), Mockito.anyBoolean());
}
```

`SlackApiRejectedException` in the example has a `getCode()` accessor and a constructor taking the error code; implement to match your codebase. `FileUploadRepository` needs `markCompletionRejected` and `markCompletionUnknown` methods to record distinct outcomes.

## 20. Testing timeouts after completion has been sent

Timeouts in the final step require dedicated tests because Slack may already have completed and shared the file. Simulate `CompletionUnknownException` and assert the service keeps a reconciliation-needed state:

```java
@Test
void recordsUnknownWhenCompletionResponseTimesOut() {
    SlackFileApi api = Mockito.mock(SlackFileApi.class);
    FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
    FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

    when(api.requestUploadUrl("report.pdf", 4))
        .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
    when(uploader.upload(Mockito.anyString(), Mockito.anyString(), Mockito.any()))
        .thenReturn(new UploadResult(200, true));
    when(api.completeUpload("F123", "report.pdf", "C123", "Report ready"))
        .thenThrow(new CompletionUnknownException("complete_response_timeout"));

    SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);

    assertThrows(CompletionUnknownException.class, () -> service.uploadAndShare(
        UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
    ));

    verify(repository).markCompletionUnknown(Mockito.any(),
        Mockito.eq("complete_response_timeout"));
    verify(repository, never()).markCompleted(Mockito.any(), Mockito.anyBoolean());
}
```

The test must ensure the delivery is not marked permanently failed and does not automatically call complete again. A reconciliation worker will inspect `file_id` and share status before deciding the next step.

## 19. Testing HTTP contracts with MockWebServer or WireMock

Unit tests using mocked interfaces do not prove the HTTP adapter serializes requests accurately. Add contract tests with a mock HTTP server covering all three endpoints.

Mock server setup:

- Route `/api/files.getUploadURLExternal` returns JSON `ok: true`, upload URL, and file ID.
- Upload URL route accepts multipart form field `file`, verifying filename and bytes.
- Route `/api/files.completeUploadExternal` checks `files[0].id`, title, channel, and initial comment, then returns the completion response.

Key assertions:

1. Web API requests carry the Bearer token and JSON content type.
2. `length` equals the exact byte count.
3. Upload request targets the URL returned in the response, not a manually assembled endpoint.
4. Upload multipart contains the exact bytes and filename.
5. Upload request does not carry the bot's Authorization header.
6. Complete request contains the exact `file_id` received from step 1.
7. Complete request is sent only after upload success.
8. Slack API responses with `ok: false` are classified accurately even on HTTP 200.
9. HTTP timeouts map to the stage-appropriate `UNKNOWN` state.

Since the upload URL can have a different host than the Slack Web API, MockWebServer can use the mock server's base URL in tests. Never hardcode test hosts into production code; pass the URL from the API response.

## 20. Testing bytes and file metadata

Do not check only file IDs. A file can upload cleanly yet carry corrupted bytes or mismatched metadata.

Tests should cover:

- Byte length in the URL request equals exact `byte[].length` or computed stream size.
- Pre-upload SHA-256 hash matches the hash of transmitted bytes.
- Empty files are handled per explicit policy; never accidentally send negative or missing length.
- Filenames contain no path traversal such as `../../secret.txt`.
- Unicode filenames preserve proper encoding.
- MIME type matches content or comes from a trusted source.
- Sizes exceeding application limits are rejected before requesting an upload URL.
- Content is not mutated between computing length/hash and uploading.
- When sourced from streams, test proper stream closing and mid-read errors.

For large files, avoid holding all bytes on the heap. Use controlled temporary files or repeatable streams, computing length/hash during preparation and reusing the exact same source for upload retries.

## 21. Testing bounded timeouts

Each stage should have its own timeout because Web API endpoints and upload endpoints have different profiles:

- URL reservation timeout.
- Byte upload timeout.
- File completion timeout.
- Response body read timeout.
- Total workflow timeout.

An overall timeout must not cancel a stage after Slack may have performed a side effect without the application recording it. When cancellation occurs, store the attempt outcome as unknown if server progress is uncertain.

In tests, use a mock server to delay responses on each route. Assert:

1. Timeouts fire at the exact configured stage.
2. Later stages are not called when an earlier stage is unconfirmed.
3. Delivery persists an `UNKNOWN` state instead of misleading `SHARED` or `FAILED`.
4. Retries do not begin earlier than policy allows.
5. Request timeouts do not hang worker threads or leak connections indefinitely.

Do not use long `Thread.sleep` calls to induce timeouts in unit tests. Use controlled mock server delays, a fake clock for retry scheduling, and short test timeouts.

## 22. Testing file completion errors and channel permissions

Failures in the complete step commonly involve permissions or file state:

- Bot is not in the channel or lacks permission to share files.
- Token lacks `files:write` or required operation scopes.
- Channel ID does not exist or does not belong to the workspace installation.
- File ID does not belong to the upload attempt being processed.
- File is already finalized or its state is no longer eligible.
- Workspace policy disallows sharing files into conversations.

Tests must confirm the error code is persisted without containing tokens. Permission errors must not be retried verbatim. Once scopes or membership are fixed, resume at the appropriate step according to file state; do not re-upload bytes if bytes uploaded cleanly and Slack still holds a valid file ID.

Do not use a production channel to reproduce `not_in_channel` or share failures. Use a test workspace and a restricted-permission bot installation.

## 23. Testing multiple files in a single completion

Slack allows submitting a list of uploaded files in `files.completeUploadExternal` per method contract. If your product needs to share multiple files together, test these conditions:

- Each file gets its own upload slot/file ID.
- All file bytes to share uploaded successfully before calling batch completion.
- `files` array contains exact IDs and titles with no missing or duplicate IDs.
- If one file upload fails, policy determines whether to abort the batch or complete the successful subset; that decision must be explicit and tested.
- Do not mark the entire batch `SHARED` if the response does not confirm expected files.
- On batch completion timeout, reconcile each file ID and share status individually.

If business atomicity is needed, do not assume Slack completes all files like an application database transaction. Track per-file status alongside a batch ID so partial success and partial failure can be handled cleanly.

## 24. Testing cleanup of incomplete uploads

Failures between upload and completion can leave behind unshared files or slots. Establish an appropriate cleanup policy:

- Record `file_id` whenever received.
- Enforce a maximum age for incomplete uploads.
- Route files stuck in `UPLOAD_UNKNOWN` or `BYTES_UPLOADED` too long to a reconciliation queue.
- If confirmed unnecessary and API/permissions allow, call `files.delete` to remove orphan files.
- Never delete files while completion/share status remains unknown.
- Record cleanup audits and retain error codes.

Never delete a file solely because a worker restarted or a request timed out. Slack may have finalized the file while the application lost the response. Reconcile before cleanup.

## 25. Idempotency and preventing duplicate shares

File uploads have side effects across multiple steps. A database idempotency key prevents creating multiple logical deliveries, yet does not by itself make three Slack requests exactly-once.

A delivery should track:

- Stable internal `delivery_id`.
- Per-file `upload_id`.
- Per-stage call `attempt_id`.
- Slack-issued `file_id`.
- Intended `channel_id` to share.
- File hash and length.
- Per-stage state.

When retrying, resume from the last confirmed stage when the API contract permits. If completion times out, reconcile the file ID and channel share before creating a new completion attempt. Never allocate a brand-new upload slot and re-upload the entire file simply because the final step's response was lost.

## 26. Testing file security

File uploads are a data exfiltration path out of the application. Before sending:

- Verify the caller is authorized to send the file.
- Verify destination/channel is on the allowlist.
- Verify the audience is permitted to view the file.
- Validate size, file type, and content policies.
- Scan for malware if required by the system.
- Strip credentials, secrets, personal data, or restricted content.
- Sanitize filenames and never leak server directory paths to Slack.
- Never log bytes, tokens, upload URLs, or sensitive content.
- Enforce TLS and upload timeouts.

Verify that the bot token appears only on Web API requests. The upload URL must be protected like a temporary credential. When using tracing, never record this URL in span attributes.

## 27. Integration testing in a Slack test workspace

After unit tests and HTTP contract tests, run a controlled integration test:

1. Use a test Slack app/bot with the required file scopes.
2. Invite the bot into a test channel.
3. Generate a small file with non-sensitive content.
4. Request the upload URL, upload bytes, and complete/share into the test channel.
5. Verify response file ID and channel share.
6. Confirm the file renders in Slack and downloadable content matches the source hash if the workflow supports it.
7. Exercise permission errors or timeouts using a separate mock server; never induce artificial failures in production channels.
8. Delete test files if policy requires and record the cleanup outcome.

Integration tests should not run continuously in every unit-test suite if they depend on real credentials or workspaces. Place them under a dedicated profile, supply secrets from CI environment variables, and target only a sandbox workspace.

## 28. Minimum test matrix

| Category | Scenario | Key assertion |
|---|---|---|
| Request URL | Success | Returns `file_id`, `upload_url`; upload begins next |
| Request URL | `ok: false` | No upload, no complete |
| Request URL | Timeout | `REQUEST_URL_UNKNOWN`; do not assume file ID exists |
| Upload | Success | Bytes/hash/length match; complete is called |
| Upload | HTTP 4xx/5xx | No complete; persist stage/error |
| Upload | Timeout | `UPLOAD_UNKNOWN`; do not mark file complete |
| Complete | Success | Persist file metadata and `SHARED` when channel matches |
| Complete | `ok: false` | Do not mark shared; classify error |
| Complete | Timeout | `COMPLETION_UNKNOWN`; reconcile before retry |
| Batch | One file fails | Per-file/batch outcome matches policy |
| Cleanup | Unknown-state file | Not deleted prior to reconciliation |
| Security | Upload URL/token | Not logged and bot token not sent to upload URL |
| Idempotency | Duplicate event | Does not produce unintended extra shares |
| Metadata | File bytes | Filename, length, hash, and MIME are valid |

## 29. Stage-level observability and logging

To diagnose failures quickly, emit structured logs per stage:

```json
{
  "event": "slack_file_upload_stage_completed",
  "delivery_id": "dly-20261213-001",
  "upload_id": "upl-001",
  "attempt": 1,
  "stage": "UPLOAD_BYTES",
  "file_id": "F012ABCDEF",
  "content_length": 48231,
  "duration_ms": 735,
  "http_status": 200,
  "outcome": "success"
}
```

This is sample mock data. `file_id` may be logged in access-controlled internal logs for tracing, but never log `upload_url`, bot tokens, file bytes, or raw responses containing temporary URLs. Do not use `delivery_id`, `upload_id`, or `file_id` as high-cardinality metric tags.

Useful metrics include upload counts by stage/outcome, stage duration, timeout counts, completion-unknown counts, file size histograms, and cleaned-up file counts. Tags should consist solely of bounded values such as `stage`, `transport`, `outcome`, and `environment`.

## 30. Common mistakes

- **Calling complete before uploading bytes:** the file has not finished uploading.
- **Marking success after byte upload:** the file may still be incomplete or unshared.
- **Attaching the bot token to the upload URL:** leaks the token to a separate upload endpoint.
- **Assembling the upload URL manually:** ignores the URL issued by Slack and risks posting bytes to the wrong endpoint.
- **Setting `length` to character count:** must be exact byte length.
- **Retrying the entire workflow after a completion timeout:** can cause duplicate uploads/shares.
- **Treating timeouts as definite failures:** Slack may already have processed the request.
- **Not persisting `file_id`:** makes post-timeout reconciliation impossible.
- **Failing to distinguish private files from shared files:** completing without a channel does not mean posted to a channel.
- **Logging the upload URL:** the URL may carry temporary upload authorization.
- **Loading large files fully onto the heap:** risks memory pressure or `OutOfMemoryError`.
- **Not testing multipart bytes:** filename/field/bytes can be wrong even when requests return 2xx.
- **Cleaning up before reconciling:** can delete a file Slack already finalized when the response was lost.

## 31. Implementation principles

Test the three stages—`files.getUploadURLExternal`, byte upload, and `files.completeUploadExternal`—individually. Verify requests/responses, call ordering, byte length/hashes, and channel sharing. Each stage needs its own timeout, attempt history, and state; timeouts must yield an unknown state whenever Slack may have executed a side effect.

Never call complete without confirmed byte upload. On completion timeouts, reconcile using `file_id` and metadata/share state before retrying. Protect upload URLs and bot tokens, stream large files, never clean up unknown states, and mark `SHARED` only with evidence that Slack finalized the file in the right conversation.

## 32. References

- [Slack API: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/) — request upload URL and file ID.
- [Slack API: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/) — finalize and share uploaded files.
- [Slack API: `files.info`](https://docs.slack.dev/reference/methods/files.info/) — read file metadata for reconciliation.
- [Slack API: `files.delete`](https://docs.slack.dev/reference/methods/files.delete/) — delete files under granted permissions.
- [Slack API: Uploading files](https://docs.slack.dev/messaging/working-with-files/) — guide to uploading and sharing files.
- [Slack Java SDK](https://docs.slack.dev/tools/java-slack-sdk/) — Java SDK for the Slack Web API.
