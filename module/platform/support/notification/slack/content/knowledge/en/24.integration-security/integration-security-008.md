# Redacting Sensitive Data in Logs, Stubs, Images, and Report Files

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application collects logs for troubleshooting, uses stubs to test the Slack API, captures UI screenshots to share incidents, and generates report files for operations teams. These artifacts are often retained longer than a single Slack delivery and may travel through CI, tickets, emails, or document repositories. If they contain bot tokens, webhook URLs, customer details, personal data, or unfiltered production content, the leak scope extends far beyond the original Slack channel.

Data masking must happen before writing logs, saving fixtures, capturing/exporting images, or generating reports. Do not wait until uploading to Slack to try scrubbing secrets. Each artifact type carries distinct structures and risks: logs have nested fields and stack traces; stubs have sample requests/responses; images have pixels, metadata, and hidden layers; report files have hidden sheets, comments, document properties, or leftover data inside object models.

## Classifying Data Before Creating Artifacts

Before designing a sanitizer, identify what data can appear and who is allowed to view it. A practical policy should distinguish at least these categories:

| Data Category | Examples in Slack Systems | Default Handling |
| --- | --- | --- |
| Credentials | Bot tokens, user tokens, Client Secrets, signing secrets, refresh tokens, Incoming Webhook URLs, `response_url` | Strip completely; do not merely partially mask unless a clear business need exists |
| Session authentication data | Cookies, session IDs, OAuth `code`, OAuth `state`, `Authorization` headers | Strip or replace with non-reusable markers |
| Personal data | Emails, phone numbers, names, addresses, personally linkable user IDs | Mask or pseudonymize by purpose; restrict access permissions |
| Customer/tenant data | Customer names, internal tenant IDs, workspace mappings | Replace with synthetic IDs or pseudonyms when real identification is unnecessary |
| Operational data | Channel IDs, incident IDs, release IDs, HTTP statuses, Slack error codes | Retain if needed for diagnostics and permitted by policy |
| System internals | Internal hostnames, IPs, stack traces, SQL, file paths, configs | Filter selectively; strip topology, secrets, or unnecessary details |
| Message content | Text, Block Kit fields, files, dashboard screenshots | Keep only what recipients need to act; inspect hidden data and metadata |

A non-credential value can still be sensitive data. For instance, a channel ID does not itself grant Slack API access, yet can reveal workspace structure; an incident ID can lead to customer records when looked up in another system. Apply classification according to context and organizational policy.

## Designing a Shared Sanitization Pipeline

Instead of writing ad-hoc replacement expressions everywhere, maintain a shared sanitization pipeline with policies per artifact type:

```text
Data source
     |
     v
Classify fields and sensitivity
     |
     v
Select allowlist of exportable data
     |
     v
Sanitize / mask / pseudonymize
     |
     +--> Logger / trace exporter
     +--> Test stub / fixture
     +--> Sanitized image
     +--> Report file / Slack attachment
     |
     v
Check markers and review output
     |
     v
Store per access control and retention policy
```

Key principles:

- **Allowlist first, redaction second:** include only required fields in artifacts. Regex redaction is an extra defense layer, never the sole mechanism deciding what data may leave.
- **Sanitize at the export boundary:** create dedicated sanitized views for logs, tests, images, or reports; never mutate original business records just for sharing.
- **Preserve diagnostic structure:** keep error codes, HTTP statuses, route keys, or synthetic correlation IDs when non-sensitive and helpful for tracing.
- **Use consistent markers:** replace data with `[REDACTED_TOKEN]`, `[REDACTED_EMAIL]`, or stable pseudonyms so readers understand why a value is masked.
- **Inspect output after generation:** artifacts can contain metadata, hidden fields, or leftover data outside visible areas.
- **Never write unsanitized copies to shared places:** if raw data is needed for investigation, store it separately in a tightly permissioned system with short retention per policy.

Do not apply one generic sanitizer to all data types without considering context. For instance, stripping all IDs from logs may make it impossible to correlate events from the same request; yet leaving customer emails intact in screenshots is unnecessary. Policies should specify which fields stay, which are masked, and each artifact's purpose.

## Masking Data in Java/Spring Application Logs

Logs should be structured and record only operational fields. Avoid logging raw requests, responses, DTOs, or Slack configurations since they may contain `Authorization`, webhook URLs, `response_url`, payloads, or customer information.

Safe structured logging example:

```java
log.info(
    "Slack delivery result: notificationId={}, route={}, team={}, status={}, errorCode={}, durationMs={}",
    notificationId,
    routeKey,
    safeTeamReference,
    httpStatus,
    safeSlackErrorCode,
    duration.toMillis());
```

Examples to avoid:

```java
log.debug("Slack request: {}", request);
log.debug("Slack response: {}", response);
log.info("Properties: {}", slackProperties);
log.error("Webhook failed for URL " + webhookUrl, exception);
```

Even if the current API response contains no tokens, a newer SDK or transport version might include headers, URLs, or bodies inside exceptions. Never assume a DTO's `toString()` is always safe.

### Using Allowlist DTOs for Logging

Create a dedicated object containing only approved fields:

```java
public record SlackDeliveryLogView(
    String notificationRef,
    String routeKey,
    String deliveryMode,
    int httpStatus,
    String slackErrorCode,
    long durationMs,
    int attempt
) {}
```

Do not include bot tokens, webhook URLs, full message bodies, emails, or exception objects in this DTO. When correlation is required, use internal IDs carrying no access privileges. When linking to a real tenant is needed, log only policy-permitted tenant references.

### Sanitizing Exceptions and Stack Traces

Stack traces are useful to developers yet can contain SQL, URLs, request bodies, file paths, or input data. Not every exception is safe to log verbatim.

Recommended practices:

1. Classify exceptions into stable categories such as `DNS_FAILURE`, `TLS_FAILURE`, `RATE_LIMITED`, `INVALID_AUTH`, or `INVALID_PAYLOAD`.
2. Log the exception class, sanitized error code, and correlation ID.
3. Record full stack traces only in a permission-restricted internal sink if policy allows.
4. Redact URL paths/queries, headers, and sensitive values before exporting to centralized logging.
5. Avoid posting verbatim exception messages into Slack channels or public tickets.

Example mapping errors to diagnostic codes:

```java
public record SafeFailure(String code, String category) {}

public SafeFailure classify(Throwable error) {
    if (hasCause(error, UnknownHostException.class)) {
        return new SafeFailure("DNS_LOOKUP_FAILED", "NETWORK");
    }
    if (hasCause(error, SSLException.class)) {
        return new SafeFailure("TLS_HANDSHAKE_FAILED", "TLS");
    }
    if (hasCause(error, SocketTimeoutException.class)) {
        return new SafeFailure("RESPONSE_TIMEOUT", "NETWORK");
    }
    return new SafeFailure("SLACK_DELIVERY_FAILED", "INTEGRATION");
}
```

`hasCause` is an internal helper that walks the cause chain. General error codes should stay stable and exclude server-supplied messages. If stack traces are needed for debugging, separate sinks and permissions rather than sending everything to Slack.

### Protecting MDC and Trace Context

Mapped Diagnostic Context (MDC) and tracing baggage are often automatically attached to every log/span. Do not place emails, access tokens, webhook URLs, raw channel messages, or personal data into MDC merely for convenient tracing. Include only approved correlation IDs, notification references, route keys, or installation references.

Check OpenTelemetry/APM configuration so sensitive HTTP headers and bodies are not captured automatically. If storing `http.url`, strip query strings and paths containing webhook capabilities. Never use tokens or customer IDs as metric labels since they risk leakage and high cardinality.

## Masking Data in Stubs, Mock Servers, and Test Fixtures

Stubs and fixtures are commonly committed to repositories for repeatable tests. Thus, they must use synthetic data rather than verbatim copies of production requests/responses. This applies to WireMock mappings, MockWebServer recordings, Postman collections, JSON fixtures, snapshot tests, and HTTP recording cassettes.

Safe Slack Web API stub example:

```json
{
  "ok": false,
  "error": "channel_not_found",
  "response_metadata": {
    "messages": ["[REDACTED_INTERNAL_DETAIL]"]
  }
}
```

Request fixture example using fake IDs and no tokens:

```json
{
  "channel": "C_TEST_ALERTS_001",
  "text": "Test notification for incident INC-TEST-2048"
}
```

Tokens in HTTP requests should be injected separately in test runtime and never written into fixtures. If testing authorization headers, use a fake value like `Bearer TEST_ONLY_TOKEN`, and verify that loggers/recorders strip that header.

### Do Not Use Production Data as Stubs

When reproducing a production bug, build a synthetic fixture with the same structure and error type while replacing identifying values:

- Replace emails with `user@example.test`.
- Replace customer names with `Customer Example`.
- Replace real tenants/workspaces with synthetic IDs.
- Replace tokens with fake markers incapable of authenticating.
- Replace internal URLs with test hostnames or fake routes.
- Truncate stack traces and strip sensitive queries/bodies.

Do not merely change part of a token while leaving enough intact to identify or authenticate. Never copy HAR files, cURL commands, or HTTP recordings containing `Authorization` headers, cookies, and webhook URLs into test folders.

### Sanitizers for JSON Fixtures

For structured fixtures, prefer field removal by schema over regex across the entire JSON string. For example, a sanitizer can strip sensitive keys at every nesting depth:

```java
private static final Set<String> SENSITIVE_KEYS = Set.of(
    "token", "access_token", "refresh_token", "client_secret",
    "signing_secret", "authorization", "cookie", "webhook_url",
    "response_url", "password", "api_key"
);

JsonNode sanitize(JsonNode node, ObjectMapper mapper) {
    if (node.isObject()) {
        ObjectNode output = mapper.createObjectNode();
        node.fields().forEachRemaining(entry -> {
            String key = entry.getKey();
            if (!SENSITIVE_KEYS.contains(key.toLowerCase(Locale.ROOT))) {
                output.set(key, sanitize(entry.getValue(), mapper));
            } else {
                output.put(key, "[REDACTED]");
            }
        });
        return output;
    }
    if (node.isArray()) {
        ArrayNode output = mapper.createArrayNode();
        node.forEach(value -> output.add(sanitize(value, mapper)));
        return output;
    }
    return node.deepCopy();
}
```

This is a skeleton using Jackson; add schema allowlists, handle aliases like `botToken` and `webhookUrl`, mixed-case headers, and secrets embedded inside URL strings. Do not treat the key list as exhaustive. For Slack payloads, scan text values and URLs as well; secrets can be embedded inside normally named fields.

### Controlling Recordings and Snapshots

When using request/response recording tools to generate stubs:

1. Disable recording of sensitive headers before starting capture.
2. Use synthetic test data.
3. Run a sanitizer over cassettes before committing to Git.
4. Scan the entire file post-recording, not just what is visible in the IDE.
5. Review diffs for unexpected bodies, cookies, or URLs.
6. If a real secret is found, revoke the credential and remove it from history/artifacts per procedure.

Do not use snapshot tests to store full production Slack payloads. Snapshots should reflect contracts and verified display fields without containing personal data or credentials.

## Masking Data in Screenshots and Images

Screenshots of dashboards, Slack desktop, browsers, or log viewers can capture far more data than intended: emails in screen corners, workspace names, URLs, browser tabs, notification previews, tokens in address bars, customer IDs, internal IPs, or other channels' content.

Before sharing images:

1. Capture from a demo environment or synthetic data whenever possible.
2. Close unrelated tabs, windows, and panels; hide notification previews.
3. Directly cover tokens, emails, customer data, private channels, and internal hostnames.
4. Inspect the entire image at full native resolution, not just thumbnails.
5. Flatten the image after redaction so covering layers cannot be moved or toggled off.
6. Strip unnecessary metadata such as EXIF GPS, author, device name, and sensitive timestamps.
7. Re-open the exported file to verify masked regions and metadata.

Do not use semi-transparent rectangles or light blurs for tokens and recoverable data. For sensitive data, cover with opaque regions or replace completely with solid background, then export to a flattened image. If an image contains layers, annotations, or hidden objects, flatten and verify the resulting file.

### OCR and Image Content Inspection

OCR can help catch leftover text such as emails, tokens, URLs, or IDs inside images. However, OCR cannot detect everything: small, rotated, blurry text or text inside icons and background images can be missed. Use OCR as an extra check combined with visual inspection at native resolution.

For Slack screenshots, check:

- Workspaces, channels, and usernames in the sidebar.
- Unrelated messages/threads.
- Mentions, emails, or avatars that can identify individuals.
- Browser address bars and query strings.
- Toasts, notification previews, and filenames.
- Developer tools, console, or network panels showing headers/request bodies.

For monitoring dashboards, check hostnames, IPs, tenant labels, customer IDs, query text, trace IDs, and tooltip data. Tooltips sometimes appear only on hover, so inspect every state before capturing.

### Metadata and Image Formats

PNG, JPEG, and WebP files can carry metadata or color profiles. JPEG frequently carries EXIF; PNG can carry text chunks or creation software metadata. Before distribution, strip unnecessary metadata using an appropriate export tool and verify the output file.

Do not merely rename or crop an image and assume metadata disappeared. Cropping can preserve EXIF and ancillary chunks. If an image only needs to show part of a UI, create a new raster copy from the sanitized region without retaining original layers containing sensitive data.

## Masking Data in Report Files and Attached Documents

Report files can hold data not visible on the first page or active sheet. Inspect internal structure before sending via Slack, tickets, or shared storage.

| Format | Easily Overlooked Areas | Inspection/Sanitization Method |
| --- | --- | --- |
| PDF | Author/title metadata, text layer under redaction boxes, annotations, attachments, form fields, hidden pages, or OCR layers | Perform true redaction with a redaction-capable tool, sanitize metadata, check text extraction and attachments |
| XLSX | Hidden sheets, hidden rows/columns, comments/notes, named ranges, hidden formulas, external links, pivot caches, custom properties | Remove sensitive data from the workbook model, inspect all sheets/metadata, and re-open exported file |
| CSV | Columns hidden in spreadsheets, sensitive headers, filter-hidden rows, personal data | Export an allowlist of columns and rows; never export the whole dataset and merely hide columns in UI |
| DOCX | Comments, tracked changes, hidden text, headers/footers, document properties, embedded objects | Accept/reject changes per policy, strip comments/hidden content, and inspect the package before sharing |
| JSON/XML | Nested fields, attributes, debug metadata, tokens in URLs or messages | Sanitize by schema and scan full output |
| ZIP/archives | Nested files, temp copies, debug logs, or metadata inside individual files | List and inspect every entry; package only approved files |

### PDF: True Redaction and Text Layer Inspection

Drawing a black rectangle on a PDF does not necessarily delete the underlying text. Recipients can copy text, search, open layers, or use editing tools to recover data. Use a PDF tool's true redaction feature to remove content, then sanitize metadata and attachments.

After redaction:

- Copy/paste text from covered areas to verify content is gone.
- Run text extraction across all pages.
- Check annotations, form fields, embedded files, and OCR layers.
- Inspect every page at appropriate zoom.
- Check author, title, subject, keywords, and custom metadata.

If only an image of a page needs to be shared, rasterize the sanitized page into a flat image and create a new PDF. This strips certain text/annotation layers, yet you must still inspect the raster image and metadata.

### XLSX: Inspect the Entire Workbook, Not Just the Active Sheet

A workbook can hold hidden/very hidden sheets, hidden columns or rows, comments, named ranges, and pivot caches containing stale data. Hiding a column in Excel does not remove data from the file. Build new report workbooks from export-approved columns rather than copying an entire production workbook and hiding unwanted parts.

Before sharing:

- List all worksheets and their visibility states.
- Check hidden rows/columns, comments/notes, and named ranges.
- Check formulas, external links, data connections, and pivot caches.
- Remove custom document properties and author if unneeded.
- Check images, chart data, and embedded objects.
- Re-open the exported file using an independent reader or Excel in a test environment.

### CSV: Export Only Approved Columns

CSV has no mechanism to protect hidden columns. If data contains emails or customer identifiers, drop them directly in the query/export DTO. Never generate a CSV containing the full dataset and rely on filters or display formatting to hide columns.

If the CSV will be opened in spreadsheets, also handle values starting with `=`, `+`, `-`, or `@` per formula-injection policy. Formula escaping does not replace sensitive data redaction; both must be handled before sharing the file.

## Example: Building a Sanitized Report DTO

Instead of directly exporting entities or database rows, build a view model containing export-permitted fields:

```java
public record SlackDeliveryReportRow(
    String notificationRef,
    String routeKey,
    String deliveryMode,
    String result,
    String errorCategory,
    Instant createdAt,
    long durationMs
) {}
```

Do not add bot tokens, webhook URLs, full message bodies, recipient emails, or raw exceptions. If the report needs to identify a handler, use a policy-approved user alias/pseudonym instead of a real email.

Example creating CSV from an allowlist:

```java
CSVPrinter printer = new CSVPrinter(writer, CSVFormat.DEFAULT
    .withHeader("notification_ref", "route", "mode", "result", "error_category"));

for (SlackDeliveryReportRow row : rows) {
    printer.printRecord(
        row.notificationRef(),
        row.routeKey(),
        row.deliveryMode(),
        row.result(),
        row.errorCategory());
}
```

The example exports only selected columns. If a report needs additional fields, update the DTO and review data policy before adding them.

## Pseudonymization When Correlation Must Be Preserved

Sometimes you need to know multiple events belong to the same user or tenant without exposing real values. Replace IDs with scoped, stable pseudonyms:

- Use synthetic fake IDs for fixtures and demos.
- Use HMAC with a separately managed secret key when stable cross-log correlation is needed without storing original IDs.
- Do not use plain hashes for emails, phone numbers, or low-cardinality IDs; attackers can reverse them via dictionary attacks.
- Keep mappings from pseudonyms back to real values in a separate, access-restricted, audited system.

Example generating a stable reference:

```java
String pseudonym = hmacService.reference("tenant", tenantId);
```

`hmacService` must use a secret key managed outside source code. Never put the HMAC key into logs or artifacts. A pseudonym can still be linkable data, so do not automatically treat it as public data.

## Checks Before Uploading Files or Images to Slack

When sending files via the Slack Web API, inspect content before uploading and after file creation. With Incoming Webhooks, webhooks cannot act as an arbitrary file store; if files need uploading, use the appropriate API and matching scopes.

Pre-upload checklist:

1. Confirm recipients/channel are authorized to view that data class.
2. Confirm the file was generated from a sanitized DTO/dataset.
3. Scan text, metadata, hidden content, embedded objects, and attachments.
4. Check the filename contains no emails, customer names, or secrets.
5. Check file size and type against policy.
6. Record hash/version of the reviewed artifact if needed for audit.
7. Log the upload result without logging file URLs or credentials.

Never upload the raw file and post a message claiming content was redacted. The attached file itself must be the sanitized version. If multiple versions exist, delete or revoke access to older versions per Slack capabilities and retention policy.

## Retention, Access Control, and Artifact Deletion

Sanitized artifacts can still hold internal information. Enforce access controls by purpose:

- Production logs restricted to necessary operations/security teams.
- Repository fixtures and stubs use synthetic data only.
- Screenshots used in tickets have bounded audience and retention.
- Reports sent via Slack go only to channels with appropriate members.
- Temporary files, old exports, and CI artifacts have short retention per policy.
- Raw copies needed for investigation are stored separately, encrypted, audited, and expired on schedule.

Do not retain screenshots, logs, or reports indefinitely just because storage is cheap. Define owner, purpose, audience, and retention period. When an incident closes, delete or archive artifacts per organizational procedure.

## Testing Redaction and Leakage Detection

Create distinct fake markers per data class so tests can detect leaks easily, such as `FAKE_BOT_TOKEN_MARKER_01`, `person@example.test`, and `CUSTOMER_TEST_2048`. Never use real secrets as test inputs.

| Artifact | Verification Method | Expected Result |
| --- | --- | --- |
| Application logs | Capture log output and scan for fake markers | No tokens, emails, or forbidden data remain; required correlation/error codes present |
| Stack traces | Inspect log/trace sinks after redaction | No URL queries, headers, or sensitive payloads |
| JSON stubs | Recursively parse and scan keys/values | No secret fields or marker values |
| HTTP cassettes | Inspect request/response headers and bodies | No `Authorization`, cookies, webhook URLs, or production data |
| Screenshots | OCR, full-resolution visual check, and metadata inspection | No leftover sensitive text/imagery or unnecessary metadata |
| PDF | Text extraction, annotation/attachment and metadata checks | Redacted content cannot be copied/searched |
| XLSX | List sheets, hidden content, comments, and named ranges | No out-of-allowlist data |
| CSV | Inspect headers and every row | Only approved columns; no sensitive data |
| Slack attachments | Re-download test file and scan content | Uploaded file is the sanitized copy |
| CI artifacts | Scan files post-build/test | No secret markers or production fixtures |

Do not check only output strings in unit tests. Inspect actual artifacts generated by the real export libraries and packaging tools, since metadata or hidden data can be added in the final step.

Log redaction test example:

```java
@Test
void logDoesNotContainSensitiveMarkers() {
    String fakeToken = "FAKE_BOT_TOKEN_MARKER_01";
    String fakeEmail = "person@example.test";

    deliveryLogger.logFailure(
        "NTF-TEST-2048",
        "production-critical",
        "invalid_auth",
        fakeToken,
        fakeEmail);

    String output = testAppender.capturedText();
    assertThat(output).doesNotContain(fakeToken, fakeEmail);
    assertThat(output).contains("NTF-TEST-2048", "invalid_auth");
}
```

This is an illustrative structure; real tests must pass fake data through the exact code path production uses to render/log, then inspect logger appenders, encoders, and exporters where present.

## Pre-Sharing Artifact Checklist

- [ ] Artifacts are built from allowlisted fields or synthetic data.
- [ ] Bot/user tokens, webhook URLs, Client Secrets, signing secrets, and `response_url` are stripped.
- [ ] Emails, customer data, tenant identifiers, and internal hostnames are handled per policy.
- [ ] Logs and stack traces contain no raw requests/responses or unfiltered exception messages.
- [ ] Stubs, fixtures, cassettes, and snapshots are not copied directly from production.
- [ ] Images are masked with opaque regions, flattened, and inspected at native resolution.
- [ ] EXIF, author, hidden layers, and unnecessary metadata are removed.
- [ ] PDF text layers, annotations, attachments, and metadata are inspected.
- [ ] XLSX hidden sheets/rows/columns, comments, formulas, pivot caches, and external links are inspected.
- [ ] CSV exports only allowed columns and handles formula injection when needed.
- [ ] Files uploaded to Slack are sanitized copies, never originals.
- [ ] Artifact audience, access control, owner, and retention are defined.
- [ ] Redaction tests and secret scanning run in CI.

## Implementation Principles

- Classify data before writing logs, creating stubs, capturing images, or exporting reports.
- Prefer allowlists and dedicated view models per artifact; use regex redaction as an extra layer.
- Never log raw Slack requests/responses, credential properties, or unsanitized exception messages.
- Use synthetic data in stubs, mock servers, cassettes, and snapshots; never commit production recordings.
- Mask images with opaque boxes, flatten, strip metadata, and verify via OCR/native-resolution review.
- Perform true PDF redaction; inspect XLSX hidden content; export CSV from approved column lists.
- Use pseudonyms/HMAC when correlation is needed; never use plain hashes for dictionary-reversible identifiers.
- Inspect artifacts after the final export step and prior to Slack upload.
- Restrict permissions, retention, and auditing for logs, images, fixtures, and reports.
- Use fake markers to test leakage across logs, stubs, images, files, and CI artifacts.

Redacting data across logs, stubs, images, and report files preserves diagnostic detail without spreading credentials or production data. When a Java/Spring application generates each artifact from classified data, inspects both visible content and metadata/hidden layers, and limits storage permissions, the Slack notification workflow remains secure from creation through sharing.
