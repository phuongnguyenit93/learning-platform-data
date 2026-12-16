# Uploading Reports with Upload V2 and Sharing to the Right Channel

This hands-on exercise belongs to the `SUPPORT_NOTIFICATION_SLACK` module and focuses on building a complete flow in a Java/Spring application: generating a delivery report, requesting an upload URL from Slack, transferring the file bytes, and completing the upload to share it to the right channel. You will use the Slack Web API with the External File Upload V2 workflow, then verify outcomes, handle errors, and ensure files are never sent to the wrong workspace or channel.

The V2 workflow has three distinct steps:

1. Call `files.getUploadURLExternal` to obtain a temporary upload URL and a file ID.
2. POST the file contents to the upload URL returned by Slack.
3. Call `files.completeUploadExternal` to finalize the file and share it into the selected conversation.

Successfully uploading bytes does not mean the file has been shared in the channel. The complete step is what attaches the file to a Slack conversation. The application must mark the report as shared only when the complete API call returns success.

## Practice Objectives

After the exercise, you will be able to:

- Generate a CSV report from filtered notification data.
- Identify the right Slack installation per tenant/workspace.
- Select a channel using a channel ID from a configured route.
- Verify bot scopes and channel access before uploading.
- Call `files.getUploadURLExternal` with the filename and size in bytes.
- Upload file contents to the temporary URL without attaching the bot token.
- Call `files.completeUploadExternal` with the exact file ID and channel ID.
- Handle errors at each step without falsely marking success or creating uncontrolled duplicate files.
- Test the full flow using a mock HTTP server and a test workspace.

## Problem Context

A notification service sends operational alerts to Slack. The on-call team wants a daily CSV report showing sent notifications, retry counts, errors by category, and processing duration. The report must be shared in the operations channel of the correct tenant.

Example of two tenants sharing the same route key across different workspaces:

| Tenant | Installation | Team ID | Route key | Channel ID |
| --- | --- | --- | --- | --- |
| tenant-a | install-a | T_A | daily-delivery-report | C_A_REPORTS |
| tenant-b | install-b | T_B | daily-delivery-report | C_B_REPORTS |

Both use the `daily-delivery-report` route key, yet `tenant-a`'s file must be shared in `C_A_REPORTS` and `tenant-b`'s file must be shared in `C_B_REPORTS`. Do not select channels by display name, do not use a global default token, and do not accept an arbitrary channel ID from a user request.

## Prerequisites

You need:

- A Spring Boot application configured with a Slack Web API client.
- A Slack app installed in a test workspace.
- The installation's bot token retrieved from a secret store or installation store.
- The `files:write` bot scope granted and the installation reinstalled if the scope was just added.
- Bot access to the target channel; for private channels, the bot must be invited to the channel.
- A route store mapping tenant and route key to installation and channel ID.
- A synthetic delivery dataset or test database to generate the report.
- A dedicated temporary directory to write the file before uploading.

Use only test workspaces and channels in this exercise. Never upload reports containing real customer data. Never write bot tokens, upload URLs, or response URLs to logs.

## Upload V2 Flow Diagram

```mermaid
sequenceDiagram
    participant App as Spring service
    participant Store as Installation and route store
    participant Slack as Slack Web API
    participant Upload as Slack upload URL
    participant Channel as Target channel

    App->>Store: Resolve tenant and route
    Store-->>App: Installation, token reference, channel ID
    App->>App: Generate and sanitize CSV
    App->>Slack: files.getUploadURLExternal
    Slack-->>App: upload_url and file_id
    App->>Upload: POST raw file bytes
    Upload-->>App: HTTP success
    App->>Slack: files.completeUploadExternal
    Slack->>Channel: Share file
    Slack-->>App: ok=true and file metadata
    App->>App: Persist SHARED result
```

Do not send the bot token to the upload URL. The token is only used when calling the Slack Web API. The upload URL is a temporary capability URL issued by Slack for that specific upload; anyone holding the URL can perform the corresponding upload step, so protect it like sensitive data.

## Step 1: Resolving the Installation and Target Channel

First, obtain the tenant ID and route key from an authenticated business context. The route resolver must return the active installation, team ID, and configured channel ID.

Illustrative internal models:

```java
public record SlackDestination(
    String tenantId,
    String installationId,
    String teamId,
    String channelId,
    String botToken
) {}

public interface SlackRouteResolver {
    SlackDestination resolve(String tenantId, String routeKey);
}
```

In a real implementation, you do not necessarily return the raw bot token out of the credential provider. You can return an installation reference and ask a `SlackClientProvider` for the client or token right at send time. What is mandatory is that the caller never supplies a token or channel ID to choose the destination.

Resolution procedure:

1. Authenticate the tenant from the session or internal event.
2. Look up the route key in the route store scoped to that tenant.
3. Find the corresponding installation and confirm its status is `ACTIVE`.
4. Verify the route's team ID matches the installation context.
5. Retrieve the stored channel ID rather than looking it up by channel name at send time.
6. Verify the bot has the `files:write` scope and permission to access the channel.
7. If the installation is revoked or the route is unconfigured, stop before requesting an upload URL.

Route service example:

```java
public SlackDestination resolveReportDestination(
        AuthenticatedTenant tenant,
        String routeKey) {

    SlackRoute route = routeStore.findByTenantAndKey(
            tenant.id(), routeKey)
        .orElseThrow(() -> new SlackRouteMissingException(routeKey));

    SlackInstallation installation = installationStore
        .findActive(route.installationId())
        .orElseThrow(SlackInstallationMissingException::new);

    if (!installation.matchesTeam(route.teamId())) {
        throw new SlackRouteMismatchException();
    }

    installation.requireScope("files:write");

    return destinationFactory.create(tenant, route, installation);
}
```

This illustrates internal interfaces. Check actual channel membership and permissions against installation/Slack data; do not assume the `files:write` scope automatically makes the bot a member of every channel.

## Step 2: Generating a Sanitized CSV Report

The practice report contains these columns:

- `notification_ref`
- `route_key`
- `delivery_method`
- `result`
- `error_category`
- `attempt_count`
- `duration_ms`
- `created_at`

Never export bot tokens, webhook URLs, full message bodies, recipient emails, customer data, or raw exceptions. Use generated notification references for reporting purposes.

DTO example:

```java
public record DeliveryReportRow(
    String notificationRef,
    String routeKey,
    String deliveryMethod,
    String result,
    String errorCategory,
    int attemptCount,
    long durationMs,
    Instant createdAt
) {}
```

Example generating a CSV with Apache Commons CSV:

```java
public Path generateReport(
        List<DeliveryReportRow> rows,
        Path reportDirectory,
        Clock clock) throws IOException {

    Files.createDirectories(reportDirectory);

    String fileName = "slack-delivery-" +
        DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss")
            .withZone(ZoneOffset.UTC)
            .format(clock.instant()) +
        ".csv";

    Path report = reportDirectory.resolve(fileName);

    CSVFormat format = CSVFormat.DEFAULT.builder()
        .setHeader(
            "notification_ref",
            "route_key",
            "delivery_method",
            "result",
            "error_category",
            "attempt_count",
            "duration_ms",
            "created_at")
        .get();

    try (Writer writer = Files.newBufferedWriter(
            report, StandardCharsets.UTF_8);
         CSVPrinter csv = new CSVPrinter(writer, format)) {

        for (DeliveryReportRow row : rows) {
            csv.printRecord(
                row.notificationRef(),
                row.routeKey(),
                row.deliveryMethod(),
                row.result(),
                row.errorCategory(),
                row.attemptCount(),
                row.durationMs(),
                row.createdAt());
        }
    }

    return report;
}
```

This is a simplified example; configure an Apache Commons CSV version matching your project. If the CSV will be opened in spreadsheets, sanitize cells that could start with `=`, `+`, `-`, or `@` against formula injection. Export only allowlisted fields. If tenant or user references need pseudonymization, do so before constructing the DTO.

### Validating the File Before Upload

Before requesting a URL:

- The file exists and is a regular file.
- Its size is greater than 0 and within current product/Slack limits.
- The filename contains no path traversal, tokens, or personal data.
- The MIME type and extension match the content.
- The writer has been closed and flushed completely.
- A SHA-256 hash is computed if artifact reconciliation is needed.
- The file resides in a temporary directory with restricted permissions.

The size sent to Slack is in bytes, not character count or CSV line count. Use `Files.size(path)`. Do not use `String.length()` to compute file length because UTF-8 can use multiple bytes per character.

```java
long fileLength = Files.size(reportPath);
if (fileLength <= 0) {
    throw new EmptyReportException();
}
if (fileLength > configuredMaxBytes) {
    throw new ReportTooLargeException(fileLength);
}

String filename = reportPath.getFileName().toString();
String sha256 = sha256Hex(reportPath);
```

`configuredMaxBytes` is an internal limit set by the product based on current Slack API rules and supported file types. Do not hardcode a single limit for every file type if Slack policies change.

## Step 3: Requesting an Upload URL via files.getUploadURLExternal

Call the Slack Web API with `filename` and `length`:

```json
{
  "filename": "slack-delivery-20261213-090000.csv",
  "length": 18432
}
```

The request must use the resolved installation's bot token:

- HTTP method: `POST`.
- Endpoint: `https://slack.com/api/files.getUploadURLExternal`
- `Authorization` header: Bearer token of the installation.
- `Content-Type`: `application/json`.
- Body contains `filename` and `length` in bytes.

A successful response has a structure similar to:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/temporary-capability",
  "file_id": "F0123456789"
}
```

The URL value in the example is a placeholder only. Never store or print the real URL in logs. Extract both `upload_url` and `file_id` from the response; if `ok=false` or either field is missing, stop the workflow and classify the error.

Example API call using Java `HttpClient` and Jackson:

```java
public JsonNode postSlackApi(
        String method,
        Object requestBody,
        String botToken) throws IOException, InterruptedException {

    String json = objectMapper.writeValueAsString(requestBody);

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://slack.com/api/" + method))
        .timeout(Duration.ofSeconds(10))
        .header("Authorization", "Bearer " + botToken)
        .header("Content-Type", "application/json; charset=utf-8")
        .POST(HttpRequest.BodyPublishers.ofString(
            json, StandardCharsets.UTF_8))
        .build();

    HttpResponse<String> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

    if (response.statusCode() == 429) {
        throw new SlackRateLimitedException(
            response.headers().firstValue("Retry-After").orElse(null));
    }

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new SlackHttpException(response.statusCode());
    }

    JsonNode body = objectMapper.readTree(response.body());
    if (!body.path("ok").asBoolean(false)) {
        throw new SlackApiException(
            safeSlackError(body.path("error").asText("unknown")));
    }

    return body;
}
```

This example demonstrates calling the Web API. In a real application, you can use the Slack Java SDK's `MethodsClient` for API methods or `WebClient` according to your project's conventions. Always verify both the HTTP status and the JSON `ok` field; the Slack Web API can return HTTP 200 with `ok=false`. The method name must be an internal constant, never taken from external input.

Extract the returned data:

```java
JsonNode uploadRequest = postSlackApi(
    "files.getUploadURLExternal",
    Map.of(
        "filename", filename,
        "length", fileLength),
    botToken);

String uploadUrl = uploadRequest.path("upload_url").asText(null);
String fileId = uploadRequest.path("file_id").asText(null);

if (uploadUrl == null || fileId == null) {
    throw new SlackUploadProtocolException();
}
```

Verify that the URL uses HTTPS and that its host belongs to the upload domain allowlist published by Slack for your active environment; only use the URL just returned by the Slack API. Never use naive substring checks like `contains("slack.com")` to validate hosts. Never accept an upload URL from a user request. Because the URL is a temporary capability, never put it into logs, exceptions, tracing spans, or metric labels.

## Step 4: Uploading Bytes to the Issued URL

Once you have the upload URL, send the file contents directly to that URL. This is a file bytes upload request, not a standard Slack Web API call.

Example using JDK `HttpClient`:

```java
public void uploadBytes(URI uploadUri, Path reportPath)
        throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder()
        .uri(uploadUri)
        .timeout(Duration.ofSeconds(60))
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(reportPath))
        .build();

    HttpResponse<Void> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.discarding());

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new SlackFileBytesUploadException(response.statusCode());
    }
}
```

The upload request sends raw file bytes with `Content-Type: application/octet-stream`. Do not send `Authorization: Bearer bot-token` to the upload URL. The URL issued by Slack already carries the capability needed for the upload step; sending the bot token to the upload host is unnecessary and widens the blast radius of leaks if the URL or host behaves unexpectedly.

Verify a successful HTTP status from the upload endpoint. Do not parse the upload response as Web API JSON and do not require the body to be `{"ok":true}`. Confirming that the file is finalized and shared happens in the `completeUploadExternal` step.

If an upload URL was returned but the file bytes have not yet uploaded successfully, do not call complete. On retryable errors, evaluate whether the upload URL is still valid and whether the prior request transferred all bytes. When uncertain, start a new upload attempt per job state rather than reusing an old URL indefinitely.

## Step 5: Completing the Upload and Sharing to the Right Channel

Once the bytes have uploaded successfully, call `files.completeUploadExternal`. The `files` field holds the file ID returned in step 1. The `channel_id` field specifies the conversation where the file is shared.

JSON example:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Slack delivery report"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Daily delivery report is ready."
}
```

In production, the file ID and channel ID must come from earlier steps and a validated route resolver. Never copy example channel IDs into real configurations.

Example:

```java
Map<String, Object> fileDescriptor = Map.of(
    "id", fileId,
    "title", "Slack delivery report");

Map<String, Object> completeRequest = Map.of(
    "files", List.of(fileDescriptor),
    "channel_id", destination.channelId(),
    "initial_comment", "Daily delivery report is ready.");

JsonNode completeResponse = postSlackApi(
    "files.completeUploadExternal",
    completeRequest,
    botToken);

if (!completeResponse.path("ok").asBoolean(false)) {
    throw new SlackFileCompletionException(
        safeSlackError(completeResponse.path("error").asText("unknown")));
}
```

Record `SHARED` only after `completeUploadExternal` is confirmed successful by Slack. If `channel_id` is omitted, the upload may complete without being shared in the intended channel. If you need to share into a thread, check the `thread_ts` parameter and method contract in your Slack API version; do not assume `thread_ts` replaces `channel_id`.

If the bot lacks access to the channel or routing pointed to the wrong workspace, the complete step may be rejected. Therefore, check the destination before uploading and verify the complete response after sending. Do not treat a successful byte upload as proof that the channel received the file.

## Step 6: Coordinating the Three Steps with Persistent State

Do not keep the entire workflow inside a single long synchronous request when reports are large or run via background workers. Persist state so processing can resume or be investigated after a process restart.

Suggested state machine:

| Status | Meaning | Transition |
| --- | --- | --- |
| `REPORT_CREATED` | File created and validated | `URL_REQUESTED` |
| `URL_REQUESTED` | Slack returned upload URL and file ID | `BYTES_UPLOADED` |
| `BYTES_UPLOADED` | Upload endpoint confirmed receipt of bytes | `COMPLETING` |
| `COMPLETING` | Calling `completeUploadExternal` | `SHARED` or `COMPLETION_UNKNOWN` |
| `SHARED` | Slack confirmed file was shared | Terminal |
| `RETRYABLE_FAILURE` | Temporary error eligible for retry | Wait until `next_attempt_at` |
| `PERMANENT_FAILURE` | Route, scope, payload, or file error needing fixes | Requires intervention |
| `URL_REQUEST_UNKNOWN` | Upload URL request timed out before receiving file ID | Start a new attempt per policy; no prior file ID to complete |
| `COMPLETION_UNKNOWN` | Timeout/disconnect during complete; unsure if file was shared | Reconcile before creating a new upload |

Store minimal metadata such as report ID, tenant reference, installation ID, team ID, channel ID, file ID, hash, attempt count, and status. Never store plaintext upload URLs in business tables. If you must keep one temporarily to resume an attempt, encrypt it with a short TTL; better yet, keep the URL scoped to worker memory and persist step states.

Derive the idempotency key from tenant, reporting period, report type, and route key. For instance, one tenant requesting the daily delivery report for the same date and channel should have at most one active job. Use a unique constraint or insert-if-absent so two schedulers/workers never concurrently create two identical files. If an operator explicitly requests a resend, create a clear resend revision rather than deleting the old job's history.

Each attempt should have its own attempt ID while keeping the same report hash. If the response to `files.getUploadURLExternal` is lost, the application does not have a file ID to proceed; mark the attempt `URL_REQUEST_UNKNOWN` and start a new attempt per policy. If the response to `files.completeUploadExternal` is lost, retain the existing file ID in `COMPLETION_UNKNOWN` and reconcile before requesting a new URL. Do not lump these two timeout scenarios into one generic error, because their likelihood of having already shared the file differs.

Table example:

```sql
CREATE TABLE slack_report_upload (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    installation_id VARCHAR(120) NOT NULL,
    team_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    report_filename VARCHAR(255) NOT NULL,
    report_sha256 VARCHAR(64) NOT NULL,
    file_id VARCHAR(80),
    status VARCHAR(32) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, idempotency_key)
);
```

Do not store bot tokens, refresh tokens, or upload URLs in this table. Credentials are resolved separately per installation when the worker runs.

## Step 7: Handling Errors Per Stage

Each stage has distinct failures and recovery strategies:

| Stage | Example errors | Handling |
| --- | --- | --- |
| Resolve route | Tenant hasn't installed app, installation inactive, team mismatch | Stop before upload; require configuration/reauthorization |
| `getUploadURLExternal` | `invalid_auth`, `missing_scope`, `file_too_large`, or API error | Classify; fix credentials/scope/file before retrying |
| Upload bytes | Timeout, DNS/TLS, HTTP 4xx/5xx | Do not call complete without byte confirmation; assess if URL is still valid or create a new attempt |
| `completeUploadExternal` | `channel_not_found`, `not_in_channel`, `missing_scope` | Do not mark `SHARED`; fix route/membership/scope |
| Complete timeout | Unknown whether Slack already shared the file | Mark `COMPLETION_UNKNOWN`; reconcile via file ID/appropriate API or manual action |
| Local file read | File deleted, permission denied, size changed | Abort attempt and regenerate artifact from durable source |

For the Slack Web API, check both HTTP status and the JSON `ok` field. HTTP 200 with `ok=false` is still a failure. For the upload URL, check the HTTP status of the upload response; do not run a Web API JSON parser on the byte-transfer step.

### Handling 429

If the Web API returns HTTP 429, read `Retry-After` and reschedule after the specified duration. Do not retry continuously on the same thread and do not block workers with long `Thread.sleep` calls. Persist `next_attempt_at` in the database or a delayed queue.

An upload URL is a time-bounded resource; if `getUploadURLExternal` happened long ago, you may need to request a fresh URL. Never write upload URLs into logs for manual inspection.

### Handling Timeouts at the Complete Step

This scenario requires the greatest care. Slack may have completed sharing the file while the response was lost on the return path. If the application immediately requests a new upload URL and re-uploads, the channel could receive two copies of the file.

On timeout:
1. Save `COMPLETION_UNKNOWN` along with the file ID, report hash, and channel ID.
2. Do not immediately mark `SHARED` or `FAILED`.
3. If the app holds appropriate scopes and permissions, use a file-reading API such as `files.info` to verify status/sharing.
4. If automatic verification is impossible, route to a reconciliation queue or operational review.
5. Start a new upload attempt only after a decision based on actual state and duplicate policy.

Do not request `files:read` if the product does not need to read file metadata. If using `files.info` for reconciliation, evaluate the additional scope against current Slack documentation and least-privilege principles.

## Step 8: Building the Upload Orchestration Service

An orchestration service should clearly separate responsibilities: generating the artifact, resolving destination, calling the Slack API for a URL, uploading bytes, completing, and persisting results.

Pseudo implementation:

```java
public SharedReport uploadAndShare(
        AuthenticatedTenant tenant,
        String routeKey,
        Path reportPath) {

    SlackDestination destination =
        routeResolver.resolve(tenant.id(), routeKey);

    ReportMetadata report = reportInspector.inspect(reportPath);

    UploadUrlResponse uploadInfo = slackApi.getUploadUrl(
        destination.installationId(),
        report.filename(),
        report.lengthBytes());

    uploadTransport.upload(
        uploadInfo.uploadUrl(),
        reportPath);

    CompleteUploadResponse completed = slackApi.completeUpload(
        destination.installationId(),
        uploadInfo.fileId(),
        report.title(),
        destination.channelId(),
        "Delivery report is ready.");

    if (!completed.ok()) {
        throw new SlackFileCompletionException(completed.error());
    }

    return new SharedReport(
        report.id(),
        uploadInfo.fileId(),
        destination.teamId(),
        destination.channelId(),
        completed.filePermalink());
}
```

This is pseudocode illustrating responsibility boundaries; interfaces and DTOs must be implemented with your project's Slack Java SDK or HTTP client. Read `permalink` only if the actual response contains it and your DTO maps it properly. Never log tokens, upload URLs, or raw responses.

The real service should run in a background worker when files are large or retries apply. The controller merely creates the report job and returns a job reference; the worker advances the state machine and persists results.

## Step 9: Testing with a Mock Server

Do not call production Slack in unit tests. Use `MockWebServer`, WireMock, or a mock transport to verify the three stages are invoked in the proper sequence.

Key tests:

| Test case | Expected result |
| --- | --- |
| Route `tenant-a` | Picks `install-a` and channel `C_A_REPORTS` |
| Route `tenant-b` | Picks `install-b` and channel `C_B_REPORTS` |
| Team ID mismatches installation | Stops before calling Slack |
| Bot lacks `files:write` | Stops before requesting upload URL |
| Private channel without bot membership | Does not complete; reports clear membership error |
| `getUploadURLExternal` `ok=true` | Extracts exact `upload_url` and `file_id` |
| `getUploadURLExternal` `ok=false` | Does not upload bytes |
| File length | Sent value equals `Files.size(path)` in bytes |
| Upload bytes HTTP 2xx | Proceeds to call complete |
| Upload bytes HTTP error | Does not call complete |
| Upload request | No `Authorization` bearer token attached |
| Complete request | Includes `file_id` and exact resolved `channel_id` |
| Complete `ok=true` | Persists `SHARED` |
| Complete `ok=false` | Persists appropriate error, does not mark `SHARED` |
| Complete timeout | Persists `COMPLETION_UNKNOWN` and triggers reconciliation |
| `Retry-After` | Retry scheduled after Slack's requested delay |
| Report contains secret markers | Markers stripped prior to upload |
| Invalid filename | Rejected before calling Slack |

### Testing Request Ordering

A mock server can verify the sequence:

1. `POST /api/files.getUploadURLExternal`.
2. `POST` to the mocked upload URL with raw bytes.
3. `POST /api/files.completeUploadExternal`.

Assert that the first request body contains `filename` and `length`. Assert that the second request carries the exact file bytes and no bearer token. Assert that the third request contains the `file_id` and resolved `channel_id`.

### Testing Tenant Isolation

Create two mock installations, two mock tokens, and two mock channel IDs. Dispatch a job for `tenant-a` and then `tenant-b`. Assert that:
- Token A is used only for installation A's Slack API requests.
- File A is completed only into channel A.
- Token B and channel B never appear in job A.
- Changing the job's tenant ID is disallowed once the job is authenticated and persisted.

## Step 10: Observability and Security

Emit sufficient metrics and logs for operations without exposing credentials:

| Field | Loggable? | Notes |
| --- | --- | --- |
| report reference | Yes, if non-sensitive | Use internal ID |
| installation reference | Yes per policy | Never use token as identifier |
| channel ID | Per policy | Not a token, but internal metadata |
| file ID | Yes per policy | Used for reconciliation |
| file size | Yes | In bytes |
| upload duration | Yes | Histogram |
| completion result | Yes | `SHARED`/`FAILED`/`UNKNOWN` |
| upload URL | No | Temporary capability URL |
| bot token | No | Credential |
| raw report content | No | May contain sensitive data |
| raw HTTP request/response | Not by default | Persist sanitized versions only when investigating |

Bounded metrics can include:
- `slack.file_upload.requests` by `result` and `workspace_class`.
- `slack.file_upload.bytes` by delivery mode.
- `slack.file_upload.duration`.
- `slack.file_share.errors` by `error_category`.
- `slack.file_share.completion_unknown`.
- `slack.file_share.retry_count`.

Do not use team ID, file ID, or report ID as unbounded metric labels. Place specific identifiers into access-controlled structured logs.

## Exercise Deliverables

Implement an internal endpoint or one-shot command to generate and share the daily delivery report.

Inputs:
- authenticated tenant ID.
- route key `daily-delivery-report`.
- reporting time range.
- CSV format.

Outputs:
- report reference.
- Slack-issued file ID.
- resolved team ID and channel ID.
- final status `SHARED`, `RETRYABLE_FAILURE`, `PERMANENT_FAILURE`, or `COMPLETION_UNKNOWN`.
- completion timestamp and uploaded byte count.

Requirements:
1. Build the CSV strictly from allowlisted fields.
2. Resolve the installation and channel per tenant.
3. Validate the `files:write` scope and channel access.
4. Call `files.getUploadURLExternal` with length in bytes.
5. Upload raw bytes to the issued URL.
6. Call `files.completeUploadExternal` with the file ID and channel ID.
7. Mark `SHARED` only after the complete response returns `ok=true`.
8. Persist step states so execution can recover after restarts.
9. Never log tokens, upload URLs, or file contents.
10. Write unit/integration tests for success, upload failures, completion failures, and cross-tenant routing.

## Acceptance Criteria

| Criterion | Passing condition |
| --- | --- |
| Report | CSV opens cleanly, has expected headers, and omits prohibited data |
| Routing | Tenant maps to the exact installation, team, and channel |
| Scope | Missing `files:write` stops the job before uploading |
| Upload URL | Calls `files.getUploadURLExternal` properly with filename and byte length |
| Bytes upload | Sends exact file content to upload URL over HTTPS |
| Credential boundary | Never sends the bot token to the upload URL |
| Complete | Calls `files.completeUploadExternal` with the exact file ID and channel ID |
| State | `SHARED` is persisted only after complete `ok=true` |
| Retry | 429 honors `Retry-After`; complete timeout moves to `UNKNOWN` |
| Isolation | Tenant A's file cannot be shared into Tenant B's channel |
| Observability | Bounded metrics/logs without secrets or raw reports |
| Testing | Mock coverage for all three stages and cross-tenant tests |

## Extension Suggestions

After finishing the single-file flow, you can extend it:
- Upload multiple files in one complete call if the API contract allows and each file ID has been uploaded.
- Share the file into a thread if the method supports `thread_ts` and the route has a valid root message timestamp.
- Run scheduled reports using a durable scheduler or job queue.
- Store a report hash to avoid regenerating identical reports on duplicate job deliveries.
- Create a canary in a test channel to verify end-to-end behavior without cluttering production channels.
- Apply retention policies to temporary files and post-upload artifacts.

## Implementation Principles

- Use the External File Upload V2 workflow: get upload URL, upload bytes, complete upload.
- Resolve the exact installation and channel ID from a tenant-scoped route.
- Grant minimal `files:write` scope and confirm bot access to the target channel.
- Measure `length` as the byte size of the closed file, not character count.
- Upload raw bytes over HTTPS to the URL Slack returns; never send the bot token to that URL.
- Call `completeUploadExternal` with the file ID and channel ID to share the file.
- Record `SHARED` only when the complete response confirms `ok=true`.
- Persist step state; distinguish upload errors from uncertain completion outcomes.
- Never retry blindly after a complete timeout because duplicate files can be created.
- Keep upload URLs, bot tokens, and report contents out of logs and telemetry.
- Test the three-request sequence, byte length, channel permissions, and tenant isolation.

The exercise is complete once a report is generated from safe data, uploaded via V2, and appears in the exact channel of the corresponding workspace. All three API steps must be tested independently; shared status is confirmed only after the complete step.
