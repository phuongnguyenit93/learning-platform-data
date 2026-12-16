# Obtaining an Upload URL with files.getUploadURLExternal

To upload a file from a Java/Spring application to Slack, use the three-step asynchronous upload workflow: call **files.getUploadURLExternal** to obtain an upload URL and file ID, send the file bytes to that URL, and then call **files.completeUploadExternal** to finalize and share the file. The first step only allocates credentials for the upload attempt; it neither uploads the file nor makes the file appear in a channel.

This workflow fits cases where the application needs to send reports, dashboard images, sanitized logs, or processing output files to Slack. It separates binary data transfer from the Web API and enables Slack to process files asynchronously. With the Java Slack SDK, you can invoke each step individually for granular control or use the **filesUploadV2** convenience utility so the SDK executes the whole flow.

## 1. Why Is the New Upload Workflow Needed?

The legacy **files.upload** API was discontinued on November 12, 2025. New and maintained applications must use **files.getUploadURLExternal** together with **files.completeUploadExternal**. Do not build new integrations on top of `files.upload` or outdated SDK examples that still call it.

The new workflow splits into three operations:

1. **Request an upload URL:** send the filename and byte size to Slack. Slack returns **upload_url** and **file_id**.
2. **Transfer data:** send the file bytes via HTTP POST to `upload_url`. You can send raw bytes or multipart form data.
3. **Finalize:** send `file_id` to **files.completeUploadExternal**, along with the target channel if you want to share the file in a conversation.

~~~mermaid
sequenceDiagram
    participant App as Java/Spring
    participant API as Slack Web API
    participant Store as Slack File Upload
    participant Channel as Slack channel
    App->>API: files.getUploadURLExternal(filename, length)
    API-->>App: upload_url, file_id
    App->>Store: POST file bytes to upload_url
    Store-->>App: HTTP 200
    App->>API: files.completeUploadExternal(file_id, channel_id)
    API-->>App: ok, files[]
    API-->>Channel: Share file
~~~

Slack processes files via an asynchronous job, which may scan the file before making it available to users. The application does not need to wait for that processing job to finish before calling **files.completeUploadExternal**; Slack completes the sharing operation only when the upload and processing are ready. If the completion step is skipped, the file and its associated metadata are discarded.

## 2. Preparing the Slack App and Permissions

Under **OAuth & Permissions** in your Slack app, add the **files:write** scope for the token type used by the backend. This scope permits uploading files and also deleting files. If you only need to send files, do not add **files:read** unless the application must call read APIs such as **files.info** or **files.list**.

Prerequisites before uploading:

- The Slack app is installed in the target workspace.
- The bot token or user token belongs to the workspace that will receive the file.
- The token has the **files:write** scope.
- If sharing to a channel, the token identity has access to that channel; for a bot, invite the bot to the channel.
- The workspace permits uploading the expected file type and file size.
- The application resolves the target channel ID or thread through controlled configuration/routing.

| Scope or permission | When needed |
|---|---|
| **files:write** | Request upload URLs and finalize uploads |
| **files:read** | Only when reading file metadata or listing files via read APIs |
| Channel membership | When sharing files into a channel where the bot/user requires access |
| **chat:write.customize** | Only when customizing the username or icon of the file share message |

You do not need the **chat:write** scope as a substitute for **files:write** in the file upload workflow. If the application also posts standalone messages using **chat.postMessage**, that feature may require its own scope.

## 3. Determining the Exact Filename and Size

The **files.getUploadURLExternal** method requires two parameters:

- **filename:** the filename Slack will associate with the uploaded file.
- **length:** the file size in bytes, not the number of characters or lines.

In Java, obtain the size using **Files.size(path)**. Do not use the filename string length, text character count, or an estimated byte count. For files generated immediately before upload, measure the size after writing finishes and ensure the content is not modified during transfer.

Example:

~~~java
Path path = Path.of("build/reports/notification-summary.pdf");
String filename = path.getFileName().toString();
long length = Files.size(path);

if (length <= 0) {
    throw new IllegalArgumentException("File must not be empty");
}
~~~

If the file is empty, stop before calling Slack. The API may return a missing-argument error when **length** is 0. You should also verify the file type, extension, and maximum size permitted by workspace policy before requesting an upload URL.

Filenames should be descriptive and free of sensitive data. For example, **payment-report-2026-12-13.pdf** is more helpful than **tmp-8271.bin**. Never put tokens, email addresses, account numbers, or personal data in the filename.

## 4. Calling files.getUploadURLExternal

This is the upload allocation step. Send a POST request to the endpoint:

~~~text
https://slack.com/api/files.getUploadURLExternal
~~~

The request requires an `Authorization` header carrying a token with the **files:write** scope, along with **filename** and **length**. Example using `curl`:

~~~bash
curl --location 'https://slack.com/api/files.getUploadURLExternal' \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form 'filename="notification-summary.pdf"' \
  --form 'length="184320"'
~~~

In the example, **184320** is an illustrative byte count. The application must substitute the actual size of the file. Never record real tokens in scripts or terminal history.

A successful response looks like:

~~~json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/REDACTED_UPLOAD_TICKET",
  "file_id": "F012AB3CDE4"
}
~~~

Two fields must be retained:

- **upload_url** is the URL that receives the file data in the next step.
- **file_id** is the ID that must be passed to **files.completeUploadExternal**.

Proceed only when **ok** is true and both values are present. HTTP 200 does not automatically mean the API call succeeded; the Web API can return JSON with **ok: false** and an **error** field. Check both the HTTP status code and the response body.

### Optional Parameters

| Parameter | Meaning |
|---|---|
| **alt_txt** | Image description for screen readers; limited to 1,000 characters |
| **snippet_type** | Syntax highlighting hint for snippets, such as **python** |

Send **alt_txt** only when the file is an image and the application has a suitable description. The description should convey the key information in the image rather than just stating "dashboard image". **snippet_type** is intended for snippet content; snippets have separate constraints and are not suitable for uploading large reports or binary files.

## 5. Sending Bytes to upload_url

After receiving the upload URL, send the file data via HTTP POST directly to that URL. Slack accepts raw bytes or multipart form data. Example with raw bytes:

~~~bash
curl --location 'https://files.slack.com/upload/v1/REDACTED_UPLOAD_TICKET' \
  --header 'Content-Type: application/octet-stream' \
  --data-binary '@build/reports/notification-summary.pdf'
~~~

A successful response is typically HTTP 200 with a confirmation body such as **OK - 184320**. Check the HTTP status code of the file transfer step. If the status is anything other than 200, treat the upload as failed and do not call the complete step assuming the file was uploaded completely.

An important security point: the data upload request to **upload_url** does not need the bot token resent. The URL issued by Slack already embeds the authorization for this upload. Do not add an `Authorization` header containing the bot token to the file transfer request; do not write the full upload URL to logs, exceptions, or metrics because this URL grants upload capability.

## 6. Calling files.completeUploadExternal to Finalize

Once the upload URL returns HTTP 200, call **files.completeUploadExternal** using a token with the **files:write** scope. The **files** field is an array containing the file ID and an optional title. To share the file in a channel, pass **channel_id**. You can also include **initial_comment** to introduce the file to recipients.

Example `curl` command:

~~~bash
curl --location 'https://slack.com/api/files.completeUploadExternal' \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form 'files=[{"id":"F012AB3CDE4","title":"Notification report"}]' \
  --form 'channel_id="C0123AB4CDE"' \
  --form 'initial_comment="Summary report is ready."'
~~~

If **channel_id** is omitted, the file is uploaded but stays private and does not appear in any channel. This is an important distinction between "file uploaded to Slack" and "file shared with recipients".

A successful response includes **ok: true** and a **files** array containing the finalized file. Check this response before marking the notification as delivered.

~~~json
{
  "ok": true,
  "files": [
    {
      "id": "F012AB3CDE4",
      "title": "Notification report"
    }
  ]
}
~~~

The **files.completeUploadExternal** method must be called only once per upload ticket. If it is not called, the file and its metadata are discarded. Do not call complete repeatedly as a routine retry mechanism; when a timeout occurs on the complete step, record an unknown status and reconcile the file before initiating a new upload.

### Sharing into a Thread

You can pass **thread_ts** so the file appears as a reply in a thread. The timestamp must belong to the parent message, not to a prior reply. When using **thread_ts**, specify only one channel. If no thread is needed, pass **channel_id** so the file is shared at the channel level.

**channels** is another optional parameter for a list of receiving channels/users, but do not combine multi-channel routing with posting to a thread. Share files only to allowlisted destinations appropriate for the sensitivity of the content.

## 7. Three-Step Integration with Spring RestClient and Java HttpClient

The example below illustrates the three requests explicitly. **RestClient** calls the two Web API endpoints; **HttpClient** transfers bytes to the upload URL. The **slackApi** client is configured with base URL **https://slack.com/api**. The token is injected from a secret manager or environment variable, not hardcoded in source code.

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

@Service
public class SlackFileUploader {
    private final RestClient slackApi;
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final String botToken;

    public SlackFileUploader(
            RestClient.Builder restClientBuilder,
            ObjectMapper objectMapper,
            SlackProperties properties) {
        this.slackApi = restClientBuilder
            .baseUrl("https://slack.com/api")
            .build();
        this.httpClient = HttpClient.newHttpClient();
        this.objectMapper = objectMapper;
        this.botToken = properties.botToken();
    }

    public void uploadAndShare(
            Path path,
            String channelId,
            String title,
            String initialComment)
            throws IOException, InterruptedException {

        String filename = path.getFileName().toString();
        long length = Files.size(path);
        if (length <= 0) {
            throw new IllegalArgumentException("File must not be empty");
        }

        // Step 1: Ask Slack for an upload URL and file ID.
        MultiValueMap<String, String> ticketForm = new LinkedMultiValueMap<>();
        ticketForm.add("filename", filename);
        ticketForm.add("length", Long.toString(length));

        UploadTicket ticket = slackApi.post()
            .uri("/files.getUploadURLExternal")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(ticketForm)
            .retrieve()
            .body(UploadTicket.class);

        if (ticket == null || !ticket.ok()
                || ticket.uploadUrl() == null || ticket.fileId() == null) {
            throw new IOException("Slack did not return a valid upload ticket");
        }

        // Step 2: Send the raw file bytes. The upload URL does not need the bot token.
        HttpRequest uploadRequest = HttpRequest.newBuilder()
            .uri(URI.create(ticket.uploadUrl()))
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofFile(path))
            .build();

        HttpResponse<String> uploadResponse = httpClient.send(
            uploadRequest,
            HttpResponse.BodyHandlers.ofString()
        );
        if (uploadResponse.statusCode() != 200) {
            throw new IOException(
                "Slack file transfer failed with HTTP "
                    + uploadResponse.statusCode()
            );
        }

        // Step 3: Finalize and share the file in the selected channel.
        String filesJson = objectMapper.writeValueAsString(List.of(
            Map.of("id", ticket.fileId(), "title", title)
        ));

        MultiValueMap<String, String> completeForm = new LinkedMultiValueMap<>();
        completeForm.add("files", filesJson);
        completeForm.add("channel_id", channelId);
        if (initialComment != null && !initialComment.isBlank()) {
            completeForm.add("initial_comment", initialComment);
        }

        CompleteUploadResponse completed = slackApi.post()
            .uri("/files.completeUploadExternal")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(completeForm)
            .retrieve()
            .body(CompleteUploadResponse.class);

        if (completed == null || !completed.ok()) {
            String error = completed == null ? "empty response" : completed.error();
            throw new IOException("Slack could not complete file upload: " + error);
        }
    }

    public record UploadTicket(
        boolean ok,
        String error,
        @JsonProperty("upload_url") String uploadUrl,
        @JsonProperty("file_id") String fileId
    ) {}

    public record CompleteUploadResponse(
        boolean ok,
        String error,
        List<Map<String, Object>> files
    ) {}
}
~~~

**SlackProperties** is an application configuration class bound via **@ConfigurationProperties**. The example assumes **RestClient.Builder** and **ObjectMapper** are provided by Spring. In production, reuse a single **HttpClient** configured with appropriate timeouts rather than creating a new client for every upload.

The snippet focuses on the happy path and minimal checks. In production implementations, add handling for HTTP 429, HTTP 4xx/5xx errors, timeouts, sanitized response bodies, and per-stage state tracking. Never write **uploadUrl**, tokens, or file contents to logs. Do not allow the source file to be modified after **length** is measured and before bytes are transferred.

## 8. Using the Java Slack SDK FilesUploadV2 Utility

If you do not need manual control over each HTTP request, the Java Slack SDK provides the **filesUploadV2** utility. This utility wraps requesting the URL, transferring the file, and finalizing the upload. It suits most Spring applications that simply need to send files to a channel:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.files.FilesUploadV2Response;

import java.io.File;

MethodsClient methods = Slack.getInstance().methods(botToken);

FilesUploadV2Response response = methods.filesUploadV2(request ->
    request.file(new File("build/reports/notification-summary.pdf"))
        .filename("notification-summary.pdf")
        .title("Notification report")
        .channel(channelId)
        .initialComment("Summary report is ready.")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(
        "Slack file upload failed: " + response.getError()
    );
}
~~~

This is a convenience API in the Java Slack SDK; it still relies on the external upload URL flow underneath. Use the explicit three-step workflow when you need to observe or control each stage individually, such as transferring files via a custom HTTP client, tracking upload tickets, or integrating with a queue. Do not mix both approaches within the same upload.

## 9. Managing Upload URLs and File IDs Safely

**upload_url** is the destination dedicated to that specific data transfer. Treat it as sensitive information: retain it in memory only as long as necessary, and never write it to logs, metrics, traces, exceptions, or Slack messages. Never send this URL to frontends or file recipients.

**file_id** is the file identifier in Slack and must be retained long enough to call complete. You can persist the file ID alongside the event ID, channel ID, and upload status in the application's data store to recover the workflow if a worker stops.

A status record may include:

| Field | Purpose |
|---|---|
| **eventId** | Links the file to the business event |
| **workspaceId** | Identifies the credential's workspace |
| **channelId** | Intended sharing destination |
| **filename** | Filename submitted to Slack |
| **length** | Registered byte size |
| **fileId** | ID returned from the upload URL request step |
| **status** | requested, uploaded, completed, or failed |
| **updatedAt** | Timestamp of the latest status update |

There is no need to persist **upload_url** long-term in the database. If the application must resume a job after an interruption, design state tracking to determine whether the current ticket is still usable or a new upload must be started per Slack's workflow.

## 10. Uploading Files to a Channel or Thread

Uploading bytes does not determine who receives the file. The sharing destination is chosen during the **files.completeUploadExternal** step:

- With **channel_id**: the file is shared to that channel.
- Without **channel_id** or **channels**: the file is stored privately in Slack and does not automatically appear in a conversation.
- With **thread_ts**: the file is shared as a reply in a thread; you must use the parent message's timestamp and specify a single channel.
- With **initial_comment**: Slack posts an introductory message alongside the file.
- With **blocks**: a Block Kit layout can be used for the file share message; if **initial_comment** is also passed, the **blocks** field is ignored.

The bot must have permission to access the target channel. Do not accept arbitrary channel IDs from external requests. Map internal destination keys such as **support-reports** to configured and permitted channel IDs.

## 11. Common Errors

| Error or symptom | Possible cause | How to handle |
|---|---|---|
| **missing_scope** | Token lacks **files:write** | Grant the scope and reinstall/reauthorize the app |
| **invalid_auth** or **token_revoked** | Invalid, expired, or revoked token | Check secrets and installation; do not retry indefinitely |
| **missing_argument** | Missing filename or length, or length equals 0 | Validate filename and byte size |
| **file_type_not_allowed** | Workspace blocks the file type | Check file type policies with the admin |
| **file_upload_size_restricted** | File exceeds workspace size limit | Reduce size or use an approved storage repository |
| **file_uploads_disabled** | Workspace has disabled uploads | Coordinate with the admin or use an approved storage channel |
| **storage_limit_reached** | Workspace has reached its storage quota | Check quota and retention policies |
| Non-200 HTTP at upload URL | Byte transfer failed or invalid upload URL | Check source file, Content-Type, length, and response |
| **file_not_found** on complete | File ID has no matching completed upload | Verify file ID and the POST step outcome |
| **not_in_channel** or **no_permission** | Bot/user lacks access to the target channel | Invite the bot or choose an authorized channel |
| **ratelimited** | API called too frequently | Respect the **Retry-After** header |

Errors like **file_type_not_allowed**, **file_upload_size_restricted**, and **file_uploads_disabled** usually require changing the file or workspace configuration; retrying the same request will not resolve the root cause. When receiving HTTP 429, wait according to **Retry-After** before retrying.

## 12. Stage-by-Stage Retries and Recovery

The three steps have independent outcomes, so track their states separately:

1. **URL_REQUESTED:** Slack has issued a file ID and upload URL.
2. **BYTES_UPLOADED:** the upload endpoint returned HTTP 200.
3. **UPLOAD_COMPLETED:** **files.completeUploadExternal** returned **ok: true**.

If Step 1 fails, no ticket exists yet to transfer the file. If Step 2 fails, complete has not been called yet. If Step 3 fails, the file bytes may have been transferred, but the file is not yet shared; handle according to the response and ticket state.

Do not blindly retry the entire workflow. If a timeout occurs after Slack receives the bytes but before the client receives the response, the application may not know whether the upload completed. Record an **UNKNOWN** status for reconciliation. Do not create multiple duplicate files just because a response was lost.

Once completion is confirmed by Slack, mark it complete and do not call complete again. When you need to send a new version, start a new upload with a new file ID. Use internal event IDs and idempotency keys so workers do not process the same request multiple times.

For large files, transfer via a stream/file publisher rather than loading the entire file into heap memory. Configure timeouts based on file size and network speed; limit concurrent uploads so you do not exhaust application memory or bandwidth.

## 13. Testing the Upload Workflow

Test each step using HTTP mocks or a mock server before testing against a development workspace:

1. A valid file returns an upload URL and file ID; the application checks **ok** and both required fields.
2. **length** matches the exact byte size of the file.
3. The POST request to the upload URL uses the exact bytes and `Content-Type`.
4. Only when the upload endpoint returns HTTP 200 does the application call complete.
5. When the upload endpoint returns HTTP 4xx/5xx, the application does not mark the file as uploaded.
6. Complete passes the exact file ID, title, and channel ID.
7. Omitting the channel ID ensures the application treats the file as remaining private.
8. A bot not in the channel receives a permission error and does not retry infinitely.
9. HTTP 429 is handled according to **Retry-After**.
10. Tokens never appear in byte transfer requests, logs, or exceptions.
11. Timeouts at any step produce a reconcilable state without automatically creating duplicate files.
12. Files blocked by workspace policy produce clear error reporting.

In integration tests, use a small dummy file and a sandbox channel. Verify that the file appears with its introductory comment, can be opened, and that metadata in Slack matches the filename. Never test uploads using files containing tokens, customer data, or unsanitized production logs.

## 14. Checklist Before Shipping Uploads to Production

- [ ] Slack app has **files:write** and the token belongs to the correct workspace.
- [ ] Verified file existence, valid filename, and exact byte size.
- [ ] Called **files.getUploadURLExternal** and verified **ok**, **upload_url**, and **file_id**.
- [ ] POSTed bytes to the upload URL and verified HTTP 200.
- [ ] Called **files.completeUploadExternal** exactly once per ticket.
- [ ] Specified an allowlisted channel or thread if sharing is required.
- [ ] Understood that omitting the target channel leaves the file private.
- [ ] Upload URLs and bot tokens do not appear in logs or telemetry.
- [ ] Timeouts, concurrency limits, retries, and state reconciliation are in place.
- [ ] Tested file types, quotas, channel permissions, and rate limits.
- [ ] No longer using the legacy **files.upload** API.

The **files.getUploadURLExternal → POST file bytes → files.completeUploadExternal** workflow gives the application explicit control over URL allocation, data transfer, and file sharing. Treat upload success at the byte transfer step as an intermediate state; mark the file as shared only after the complete step returns success.

## Slack Documentation

- [Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [files.upload sunset announcement and replacement workflow](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
