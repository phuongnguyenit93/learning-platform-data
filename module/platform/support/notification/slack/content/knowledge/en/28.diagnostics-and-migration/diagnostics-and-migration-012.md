# Migrating `files.upload` to the external upload flow and regression testing

Slack retired the **files.upload** API on November 12, 2025. Java/Spring applications still calling this method must migrate to the new upload flow consisting of **files.getUploadURLExternal**, an HTTP `POST` uploading bytes to the issued URL, and **files.completeUploadExternal**. The Java Slack SDK provides the **FilesUploadV2Request/filesUploadV2** helper to execute that sequence; when step-by-step control is required, the application can call the individual APIs and manage its own upload sessions.

Migration must preserve the behaviors users depend on: filename and file contents, target channel, parent thread, comment/Block Kit content, file privacy, and return values for callers. Regression testing must verify both happy paths and failures at every stage—especially cases where Slack received the bytes or completed the upload while the application lost the response.

## 1. Why must `files.upload` be retired?

**files.upload** was a legacy API accepting files via a single multipart request. Slack transitioned to an asynchronous upload workflow to handle files more reliably, especially large files. Newly created apps could no longer use the legacy method starting in 2024, and it was retired on November 12, 2025. Therefore, in 2026 you must not retain **files.upload** as a production fallback.

The new flow splits responsibilities into three stages:

1. **Request an upload URL:** call **files.getUploadURLExternal** with filename and byte length; Slack returns **upload_url** and **file_id**.
2. **Upload bytes:** send file contents via HTTP `POST` to **upload_url**.
3. **Finalize and share:** call **files.completeUploadExternal** with **file_id**, title, and target channel/thread info.

Slack processes files asynchronously. A successful byte `POST` does not mean the file has been shared into the channel. Only the completion stage finalizes the upload and shares it per the supplied parameters.

## 2. Compare legacy `files.upload` with the new external upload flow

| Legacy behavior | New flow |
|---|---|
| **files.upload** | **files.getUploadURLExternal** + upload bytes + **files.completeUploadExternal** |
| **file** or **content** | **filename** and **length** when requesting URL, then send bytes |
| **channels** | **channel_id** for one channel or **channels** for multiple targets at completion |
| **thread_ts** | Still passed at completion; use the parent message timestamp |
| **initial_comment** | Passed at completion |
| **title** | Passed alongside the file ID at completion |
| Response contains **file** | Completion response contains **files** array |
| Single request performs all steps | Upload ticket, data transfer, and finalization are three distinct operations |

When migrating, do not merely swap method names. Move error checking and retry logic to each individual stage, because each stage has its own response contract, timeouts, and recoverability.

## 3. Complete external upload sequence

~~~mermaid
sequenceDiagram
    participant App as Java/Spring
    participant API as Slack Web API
    participant Edge as Slack upload service
    participant Channel as Slack channel/thread

    App->>API: files.getUploadURLExternal(filename, length)
    API-->>App: upload_url, file_id
    App->>Edge: POST raw file bytes
    Edge-->>App: HTTP 200
    App->>API: files.completeUploadExternal(files, channel_id, thread_ts)
    API->>Channel: Finalize and share file
    API-->>App: ok=true, files[]
~~~

Order matters:

- You cannot upload bytes before receiving **upload_url** and **file_id**.
- You must not skip completion after bytes upload successfully.
- You must not treat HTTP 200 from the upload endpoint as proof the file appeared in the channel.
- You must not call complete multiple times for the same upload session; Slack specifies completion may only be called once.

If you omit **files.completeUploadExternal**, the uploaded file and metadata are discarded. If you omit **channel_id** or **channels**, the file stays private and is not shared into any conversation.

## 4. Prepare scopes and destinations

The application needs the **files:write** scope to upload files. The token may be a bot token or a user token granted the appropriate scope. Before sharing into a channel:

- Verify the channel ID belongs to the right workspace/installation.
- Ensure the bot/user owning the token has access to the conversation.
- For channels requiring membership, invite the bot into the channel before uploading.
- Check workspace policies on allowed file types, file sizes, and Slack Connect sharing.
- If you need to read metadata or reconcile files after an unclear response, consider the **files:read** scope.

Errors like **missing_scope**, **not_in_channel**, **channel_not_found**, **file_type_not_allowed**, or **file_upload_size_restricted** must be classified separately. Never infinitely retry permission or policy failures; fix scopes, membership, destination, or file limits before resending.

## 5. Step 1: request an upload URL and file ID

Call **files.getUploadURLExternal** with:

| Parameter | Required | Meaning |
|---|---|---|
| **filename** | Yes | Filename displayed in Slack |
| **length** | Yes | File size in bytes |
| **alt_txt** | No | Image description for screen readers |
| **snippet_type** | No | Syntax highlighting hint for snippets |

HTTP example:

~~~bash
curl --request POST \
  --url https://slack.com/api/files.getUploadURLExternal \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form "filename=incident-report.pdf" \
  --form "length=24576"
~~~

Successful response shape:

~~~json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/opaque-upload-ticket",
  "file_id": "F012AB3CDE4"
}
~~~

**length** must be the exact byte length, not character count or an estimate. For local files, use **Files.size(path)** or **File.length()**. For streams of unknown length, spool to a temporary file or bounded storage to determine exact length before calling the API; never pass an estimated size.

Verify **ok**, **upload_url**, and **file_id** before proceeding. Never log the upload URL: this URL is a capability ticket authorizing upload for that file and must be protected as sensitive data. Never place it in metric labels or exception messages.

## 6. Step 2: POST file contents to the upload URL

After receiving the upload URL, send bytes via HTTP `POST`. Raw binary example:

~~~bash
curl --request POST \
  --url "$SLACK_UPLOAD_URL" \
  --header "Content-Type: application/octet-stream" \
  --data-binary "@incident-report.pdf"
~~~

Slack also supports multipart form encoding for the byte upload step. Sending raw bytes is usually simpler and avoids confusing multipart envelope overhead with the file size declared in step 1.

Key requirements:

- Check the HTTP status of the upload endpoint; Slack returns HTTP 200 when bytes are accepted.
- Send exact file bytes, never JSON metadata, in this step.
- Do not attach the bot token to the upload URL request; the Web API bearer token is used in step 1 and step 3 only.
- Never write the upload URL into logs, traces, error reports, or dashboards.
- Close streams and HTTP response bodies after sending.

The upload URL is a dedicated endpoint returned by Slack. Never construct it manually, alter its host/path, or send Web API tokens to hosts outside Slack's specified authentication flow.

## 7. Step 3: finalize and share the file

Once the upload endpoint succeeds, call **files.completeUploadExternal** with a **files** array containing IDs and titles. Common sharing parameters:

| Parameter | Meaning |
|---|---|
| **files** | List of file IDs and corresponding titles |
| **channel_id** | Target channel ID when sharing to a single channel |
| **channels** | Comma-separated list of channel/user IDs |
| **thread_ts** | Parent message timestamp to share the file into a thread |
| **initial_comment** | Introductory message text accompanying the file |
| **blocks** | Block Kit JSON for the share message |

HTTP example:

~~~bash
curl --request POST \
  --url https://slack.com/api/files.completeUploadExternal \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form 'files=[{"id":"F012AB3CDE4","title":"Incident report"}]' \
  --form "channel_id=C0123456789" \
  --form "initial_comment=Incident report attached"
~~~

A successful response has **ok: true** and a **files** array. Always check **ok** instead of HTTP status alone, since the Slack Web API can return HTTP 200 with **ok: false** and an error code.

If neither **channel_id** nor **channels** is passed, the file stays hosted in Slack privately without being shared into any conversation. If channel members must see it, complete with the exact target destination.

## 8. Preserve channel, thread, and introductory content

When replacing **files.upload**, verify routing mappings:

- For one channel, pass **channel_id** as a single channel ID.
- For multiple channels, pass **channels** in the API-supported format.
- For threads, pass the parent message's **thread_ts**, never a reply's timestamp.
- When passing **thread_ts**, target only one channel.
- If **initial_comment** is present, **blocks** is ignored; pick one way to provide introductory content.

Never forward arbitrary channel names from legacy code to the new API when routes already have channel IDs. Preserve verified channel IDs and workspace mappings. When sharing into a thread, verify the parent timestamp belongs to that channel; never reuse **thread_ts** across channels.

For Block Kit content, serialize blocks per schema and pass them in the completion request. Never supply both **initial_comment** and **blocks** expecting Slack to combine them; per the API contract, providing **initial_comment** causes **blocks** to be ignored.

## 9. Java Slack SDK: prefer `FilesUploadV2Request`

The Java Slack SDK offers **FilesUploadV2Request** to wrap the new upload sequence. It handles requesting the URL, uploading bytes, and completing the upload, reducing boilerplate and preventing forgotten completion calls.

Single-file example:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.request.files.FilesUploadV2Request;
import com.slack.api.methods.response.files.FilesUploadV2Response;

import java.io.File;

public class SlackFileSender {
    private final MethodsClient methods;

    public SlackFileSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public FilesUploadV2Response upload(
            File file,
            String channelId,
            String parentThreadTs) throws Exception {

        if (!file.isFile() || !file.canRead() || file.length() <= 0) {
            throw new IllegalArgumentException("File is missing, unreadable, or empty");
        }

        FilesUploadV2Request request = FilesUploadV2Request.builder()
            .file(file)
            .filename(file.getName())
            .title(file.getName())
            .channel(channelId)
            .threadTs(parentThreadTs)
            .initialComment("Report attached.")
            .build();

        FilesUploadV2Response response = methods.filesUploadV2(request);
        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack file upload failed: " + response.getError()
            );
        }
        return response;
    }
}
~~~

**parentThreadTs** can be **null** when sharing into a channel rather than a thread. Verify **isOk()** and error codes on the response. In production code, never put tokens, upload URLs, or file contents into exception messages. Depending on your pinned SDK version, check constructors/builders and response models in that version's Javadoc.

Pin **com.slack.api:slack-api-client** at the exact same Java Slack SDK version as the rest of your application. Never mix mismatched versions across **slack-api-model**, **slack-api-client**, and Bolt.

## 10. When should you call each API directly instead of the helper?

**FilesUploadV2Request** is the default choice when you simply need to upload a file and share it to a destination. Manage the three steps directly when you need to:

- Upload files through a custom HTTP client or storage adapter.
- Persist stage-by-stage state to recover across process restarts.
- Apply distinct retry/backoff policies to metadata APIs vs. byte transfers.
- Batch multiple files under custom rate limits.
- Audit **file_id**, channel, and thread routing in detail.
- Stream from intermediate storage unsupported by the helper.

When implementing manually, decompose **SlackFileUploadService** into clear operations such as **requestUploadUrl**, **transferBytes**, and **completeUpload**. Never cram all logic into controllers; controllers should only validate requests and enqueue jobs.

## 11. Data model for upload sessions

When uploads require retries or cross-process crash recovery, persist upload session state durably:

| Field | Purpose |
|---|---|
| **upload_job_id** | Internal ID of the upload job |
| **notification_id** | Associated business notification |
| **file_name** | Validated filename |
| **file_size_bytes** | Exact byte size |
| **content_sha256** | Internal hash verifying bytes remain unchanged |
| **file_id** | Slack-returned ID from requesting the upload URL |
| **upload_stage** | `REQUESTED`, `BYTES_UPLOADED`, `COMPLETED`, `FAILED`, or `UNKNOWN` |
| **destination_channel_id** | Verified target channel |
| **thread_ts** | Parent message timestamp, if any |
| **attempt_count** | Attempt counter per stage |
| **created_at / updated_at** | Creation and update timestamps |

Avoid storing **upload_url** long-term unless required. If you must retain the URL briefly for within-session transfer retries, guard it as a secret and never log it. Persist **file_id** for reconciliation without confusing it with internal notification IDs.

**content_sha256** helps verify a temporary file was not modified between computing **length** and sending bytes. If the file changed after requesting the upload URL, length or contents may mismatch; start a fresh upload session instead of reusing stale metadata.

## 12. Control file size, filenames, and streaming

Before requesting an upload URL:

1. Verify the file exists and is readable.
2. Verify file size is greater than 0 and within application/workspace limits.
3. Validate filename, extension, and content type.
4. Compute exact byte length.
5. Keep temporary files immutable until upload completes.
6. Avoid loading entire files onto the JVM heap when streaming is feasible.

For large files, prefer **File/Path** or streaming to avoid allocating huge duplicate byte arrays on the heap. Tune timeouts, connection pools, and upload caps to actual workloads. Never raise timeouts indefinitely to accommodate unbounded files.

When generating content dynamically, write to a restricted-permission temporary file, measure size, upload, and delete per lifecycle rules. If retries are needed, keep the source immutable until reaching a terminal state.

## 13. Per-stage failures and handling

| Stage | Example errors | Handling approach |
|---|---|---|
| **getUploadURLExternal** | `missing_scope`, `invalid_auth`, `file_upload_size_restricted`, 429 | Fix credentials/policy or retry per `Retry-After` |
| Byte upload | HTTP 4xx/5xx, timeout, connection reset | Record upload stage; never call complete unless bytes were confirmed |
| **completeUploadExternal** | `file_not_found`, `not_in_channel`, `channel_not_found`, `invalid_blocks`, 429 | Classify permission, destination, payload, or rate-limit failure |
| Complete timeout | Unclear whether Slack finalized | Mark `UNKNOWN` and reconcile by `file_id` before starting another upload |
| File processing | File not yet visible immediately | Allow Slack time to finish processing/scanning; do not re-upload merely because metadata lags |

Do not rely on HTTP status alone. For both Web API methods, inspect JSON responses and **ok**. For the upload URL endpoint, check the HTTP status of the byte transfer. Record **http_status**, Slack **error**, stage, and internal correlation ID separately.

## 14. Safe retries and limits of exactly-once

The three stages carry different retry semantics:

- If **getUploadURLExternal** returns a clear error before creating a session, retry per error category.
- If the byte upload fails clearly, do not call complete. Depending on the HTTP response and whether byte receipt is known, decide whether to retry the transfer or start a fresh session.
- If complete returns **ok: true**, mark the upload completed once.
- If complete times out or drops the connection, you cannot assume Slack failed to finalize. Never blindly call complete a second time, as the API contract allows calling it only once.

When completion has an indeterminate outcome:

1. Persist **file_id**, attempt ID, and status **UNKNOWN**.
2. If **files:read** is granted, call **files.info** to inspect observable file metadata and share status.
3. Cross-check expected channel/thread against metadata or the conversation per operational procedures.
4. Create a new upload session only after confirming the prior session remained incomplete or was discarded.
5. If indeterminate, route to a reconciliation queue instead of auto-retrying in a loop.

Never promise exactly-once uploads based solely on an outbox. Database and Slack do not share a transaction; timeouts after Slack finalized can still create duplicate files if workers restart from scratch.

## 15. Recommended state machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> URL_REQUESTED: get upload URL ok
    URL_REQUESTED --> BYTES_UPLOADED: upload HTTP 200
    BYTES_UPLOADED --> COMPLETING: call complete
    COMPLETING --> COMPLETED: Slack ok true
    PENDING --> RETRY_WAIT: retryable URL error
    URL_REQUESTED --> RETRY_WAIT: transfer failed safely
    BYTES_UPLOADED --> UNKNOWN: complete outcome unclear
    COMPLETING --> UNKNOWN: timeout or lost response
    RETRY_WAIT --> PENDING: retry due
    UNKNOWN --> COMPLETED: reconciliation confirms share
    UNKNOWN --> PENDING: prior session confirmed incomplete
    PENDING --> FAILED: permanent error
    COMPLETED --> [*]
    FAILED --> [*]
~~~

Never reset **UNKNOWN** back to **PENDING** solely on timeout. Reconcile **file_id** first to avoid duplicates. You may simplify the state machine when using the SDK helper, yet logs and final outcomes must still distinguish definitive failures from indeterminate outcomes.

## 16. Protect credentials and upload URLs

**files.getUploadURLExternal** and **files.completeUploadExternal** use a Slack token with **files:write**. The returned upload URL is a dedicated capability ticket for posting bytes:

- Never log bot tokens, upload URLs, raw request headers, or full responses.
- Never attach the Slack bearer token when POSTing bytes to the upload URL.
- Restrict the HTTP client to send bytes only to the upload host Slack returned; never accept upload URLs from user input.
- Never put URLs or tokens in exceptions, metric tags, or tracing baggage.
- Store temporary files in access-restricted storage and delete them after completion.

If the application accepts user-supplied files, validate size, file type, filename, and permissions before uploading. Never trust client-supplied extensions alone; inspect MIME/magic bytes per policy. Slack also performs malware scanning and may reject restricted file types.

## 17. Private vs. channel-shared uploads

**files.completeUploadExternal** can finalize a file without sharing it into any channel. Omitting **channel_id/channels** keeps the file private. This may differ from legacy behavior if old code always supplied **channels**.

Confirm exact business intent:

- File saved only for the token holder: omit channel parameters.
- File visible in one channel: supply **channel_id**.
- File shared across multiple channels: supply **channels** in the API-supported format.
- File attached to a thread: supply channel and the parent message's **thread_ts**; use a single channel when threading.

Never equate upload success with sharing success. Tests must verify both the completion response and the actual target conversation.

## 18. Migrate legacy code step by step

A migration plan can follow these steps:

1. Locate all **files.upload** call sites across senders, services, and tests.
2. Document legacy usage: `file` vs. `content`, `filename`, `title`, `channels`, `thread_ts`, `initial_comment`, `filetype`, and response mappings.
3. Upgrade/pin a Java Slack SDK version supporting **FilesUploadV2Request** if using the helper.
4. Replace legacy calls with **filesUploadV2** or a three-step external upload adapter.
5. Convert **channels** to **channel/channel_id** according to destination cardinality.
6. Preserve parent **thread_ts** and comment/blocks following completion rules.
7. Update response mapping from **file** to **files**.
8. Update error classification and per-stage retry logic.
9. Add metrics for URL requests, byte transfers, completion, unknowns, and duplicates.
10. Run the regression suite and canary in a Slack test workspace.
11. Remove production code calling **files.upload** after migration verification.

Never retain legacy calls as a fallback once the method is retired. Any fallback must use a Slack-supported transport/API; if the new upload fails due to missing permissions, calling the retired API would not help anyway.

## 19. Regression testing: functional matrix

| Case | Input | Assertion |
|---|---|---|
| Small file | Valid text or PDF | File finalized and shared in the right channel |
| Binary file | PNG/ZIP/PDF | Bytes arrive unaltered |
| Unicode filename | Filename with accents/Unicode characters | Filename displays accurately |
| Large file within cap | File near application limit | Streaming upload avoids abnormal heap spikes |
| Empty file | Length equals 0 | Validation rejects before calling Slack |
| Channel route | Valid channel ID | File appears in target channel |
| Thread route | Valid parent **thread_ts** | File attaches to the right thread |
| Private upload | No channel supplied | File is not shared unintentionally |
| Block Kit | Valid blocks and no `initial_comment` | Share message renders blocks |
| Comment | `initial_comment` provided | Comment appears; blocks are not expected to render |
| Missing scope | Token lacks `files:write` | Permission error classified as permanent |
| Bot not in channel | Destination requires membership | Clear membership error; no infinite retries |
| Prohibited file type | Extension or MIME blocked by policy | No infinite retry loop |
| Upload URL rate limit | API returns 429 | Honors `Retry-After` |
| Byte transfer failure | Upload endpoint returns non-200 | Does not call complete as if bytes succeeded |
| Complete failure | Slack returns `ok: false` | Records failure at completion stage |
| Complete timeout | Response lost | Transitions to `UNKNOWN` and reconciles by `file_id` |
| Duplicate delivery | Same notification redelivered | Does not spawn extra upload sessions beyond policy |

## 20. Automated tests with an HTTP mock server

For a self-managed three-step adapter, use WireMock or MockWebServer to stub:

1. Web API **files.getUploadURLExternal** returning **upload_url** and **file_id**.
2. Upload endpoint receiving `POST` and asserting raw body matches the file fixture.
3. Web API **files.completeUploadExternal** receiving exact file ID, title, channel ID, thread timestamp, and comment/blocks.
4. Complete response returning **ok: true** and the **files** array.

Key assertions:

- **length** equals the exact byte count of the fixture.
- **filename** matches the expected name.
- Bytes sent to the upload URL are byte-for-byte identical to the source file.
- Upload request sends **Content-Type: application/octet-stream** when using raw bytes.
- No Slack bearer token header appears on the upload URL request.
- Complete is invoked only after the upload endpoint succeeds.
- **thread_ts** is always the parent timestamp with the matching channel.
- Never sends both **initial_comment** and **blocks** when expecting blocks to render.
- Complete is never called twice within a single session.

When using **filesUploadV2**, unit tests can mock **MethodsClient** to verify request builders and response mapping. Add integration tests in a test workspace to validate permissions, channel membership, and real file sharing behavior.

## 21. Fault injection at every stage

Do not test only the happy path. Inject faults at every boundary:

| Fault point | Expected behavior |
|---|---|
| **getUploadURLExternal** returns 429 | Honors `Retry-After`; zero bytes uploaded |
| **getUploadURLExternal** returns `missing_scope` | Stops retries and alerts permission configuration |
| Connection drops before POSTing bytes | Records failed transfer |
| Upload endpoint returns 413/5xx | Does not call complete; classifies retryability |
| Upload returns 200 then process crashes before complete | Session incomplete; recovers using `file_id` and stage state |
| Complete returns `ok: false` | Records Slack error and triggers destination/payload fix |
| Complete times out after Slack processed it | `UNKNOWN`; never blindly calls complete a second time |
| DB update fails after complete succeeds | Reconciles by `file_id` before redrive |

Testing the last scenario is critical: Slack may have shared the file while the database failed to record **COMPLETED**. If a worker restarts from scratch, the channel receives two files. Persisting **file_id** and attempt history lets recovery determine how far the session progressed.

## 22. Regression tests for responses and metadata

Verify downstream callers are unaffected by the new response shape:

- New responses return **files[]**; drop dependencies on the single **file** field.
- For single-file uploads, extract the right element from **files**.
- For multi-file uploads, map each file ID/title to its corresponding request.
- If callers need permalinks, use returned file metadata or call **files.info** when extra details are needed and scopes permit.
- Never assume **url_private** is accessible without tokens/permissions.
- Never enable public URLs solely for testing; share files per channel policy.

If legacy code returned a single file object to callers, you can preserve the internal interface by mapping **files[0]** on single-file requests. For multi-file requests, switch cleanly to a collection rather than silently dropping extra items.

## 23. Canary and production rollout

Roll out migration in small slices:

1. Upgrade SDK and build in dev.
2. Run unit/integration tests with file fixtures.
3. Test in a test workspace with small files, binary files, and thread uploads.
4. Canary on one non-critical route/notification type.
5. Monitor per-stage success rates, durations, 429s, unknowns, and queue age.
6. Expand progressively across route groups.
7. Remove the legacy **files.upload** code path and confirm zero remaining call sites in dependencies/source.

Never dual-send files using both the legacy API and the new API. That is both non-viable post-retirement and creates duplicates. To compare outputs, use fixtures/test workspaces and inspect metadata rather than posting every file twice in production.

## 24. Recommended metrics and logs

Suggested metrics:

| Metric | Meaning |
|---|---|
| **slack_file_upload_url_requests_total** | Upload URL requests by outcome |
| **slack_file_upload_bytes_total** | Total bytes uploaded successfully |
| **slack_file_upload_transfer_duration_seconds** | Byte transfer duration |
| **slack_file_upload_complete_total** | Completion calls by outcome |
| **slack_file_upload_unknown_total** | Sessions with indeterminate complete outcome |
| **slack_file_upload_retry_total** | Retries by stage |

Use bounded tag sets such as **stage**, **outcome**, **transport**, **file_size_bucket**, and **error_category**. Never put file IDs, channel IDs, filenames, upload URLs, tokens, or exception messages into Prometheus labels.

Structured logs may record **upload_job_id**, **notification_id**, **file_id**, route key, loggable channel ID, stage, attempt number, and config version. Never log bytes, tokens, or upload URLs. If channel IDs are considered sensitive by internal policy, log the route key instead.

## 25. Remove `files.upload` and audit source code

After migration:

- Find and remove every **files.upload** call from production source code.
- Remove unused legacy models/request builders.
- Update mock servers and fixtures to stop expecting the retired endpoint.
- Remove unviable fallback configurations.
- Update runbooks and dashboards around the three stages.
- Retain tests confirming senders call **files.getUploadURLExternal** and **files.completeUploadExternal**.

You can run static searches in CI to catch legacy call sites. If the string **files.upload** appears in migration docs or negative tests asserting no call sites remain, that is not a runtime call; distinguish by context rather than banning the string blindly.

## 26. Migration completion checklist

- [ ] Zero production calls remain to **files.upload**.
- [ ] SDK version includes **FilesUploadV2Request** if using the helper.
- [ ] Upload URL requests pass exact `filename` and byte `length`.
- [ ] Byte transfers send exact bytes and verify HTTP status.
- [ ] Slack bearer token is never sent to the upload URL.
- [ ] Completion passes exact file IDs and titles.
- [ ] Channel ID and parent thread are preserved intact.
- [ ] **initial_comment** and **blocks** respect mutual-exclusion rules.
- [ ] No unintended channels passed that could leak files to the wrong audience.
- [ ] New responses map from **files[]**.
- [ ] Retries distinguish stages and honor **Retry-After**.
- [ ] Complete timeouts mark `UNKNOWN` and reconcile before redriving.
- [ ] File size, type, filename, and streams are validated.
- [ ] Secrets and upload URLs never appear in logs/metrics/traces.
- [ ] Tests cover happy paths, 429s, permissions, transfer failures, and complete timeouts.
- [ ] Canary verified in a test Slack workspace.
- [ ] Dashboards monitor URL requests, byte transfers, completions, and unknowns.

Migration succeeds once the application has zero dependency on **files.upload**, uploads files via the external upload flow, and shares them into the right channel/thread. Treat the three stages as a stateful workflow: verify bytes at transfer, finalize only after upload succeeds, and handle indeterminate completion outcomes by reconciling **file_id**. The Java Slack SDK **FilesUploadV2Request** fits typical flows; a self-managed adapter is needed only when fine-grained control over each stage is required.

## References

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: files.upload deprecation](https://docs.slack.dev/reference/methods/files.upload/)
- [Slack: files.upload retirement changelog](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
- [Java Slack SDK: FilesUploadV2Request introduction](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
- [Java Slack SDK reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
