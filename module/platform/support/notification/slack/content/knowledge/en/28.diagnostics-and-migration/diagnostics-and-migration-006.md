# Images fail to load due to permissions, expired URLs, or Slack fetch restrictions

## 1. Identify the exact image mechanism being sent

A Slack message can display an image in several ways: a Block Kit `image` block using `image_url`, an image element inside another block, a link preview/unfurl, or an image file uploaded directly into Slack. These mechanisms differ in how images are fetched and how permissions work.

With `SUPPORT_NOTIFICATION_SLACK`, before troubleshooting, identify how the image is included in the message:

| Display method | Data sent | Mechanism to inspect |
|---|---|---|
| Block Kit image | `image_url`, `alt_text` | Slack/clients must be able to access the image URL |
| Link preview/unfurl | Page URL or media link in `text` | Slack must reach the link and extract metadata/media |
| Slack file | File uploaded and shared into a conversation | File permissions, channel share, and upload state |
| Plain link | URL in `text` or a `button` | The user's own access to the target page |

Do not apply link-unfurl fixes to a Block Kit `image` block. For example, enabling `unfurl_media` will not make an `image_url` requiring cookies or an expired URL accessible.

## 2. Block Kit image structure

A basic `image` block looks like:

```json
{
  "type": "image",
  "image_url": "https://cdn.example.com/alerts/latency-chart.png",
  "alt_text": "Chart showing p95 latency increase over the last 15 minutes"
}
```

When posting a message via `chat.postMessage`, the block lives inside the `blocks` array:

```json
{
  "channel": "C012ABCDEF",
  "text": "billing-api latency chart shows p95 exceeding threshold. Open the dashboard for the latest data.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Billing API:* p95 latency is exceeding threshold."
      }
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.com/alerts/latency-chart.png",
      "alt_text": "Chart of elevated p95 latency in production"
    }
  ]
}
```

`image_url` must point directly to an image resource accessible by Slack. A URL pointing to a login page, an HTML file-preview page, or an endpoint requiring a session cookie is not a valid image URL. `alt_text` must describe the image so the message remains meaningful when the image fails to display or when recipients use assistive technology.

## 3. Distinguish application access from Slack access

A URL that loads in a developer's browser is not necessarily reachable by Slack. A browser may carry:

- Login cookies for the storage provider.
- VPN or internal network routes.
- An `Authorization` header added by a proxy or browser extension.
- Corporate IP-based allowlist access.
- A previously authenticated session.

Slack's fetcher does not inherit the message creator's cookies, VPN, or login headers. For `image_url`, assume Slack fetches the URL as an external client with no user session.

Test from two vantage points: the host running the notification service and a machine/probe outside the internal network. If only a host inside the VPN can fetch it, the URL is not public. Even when an external probe can download it, verify that firewalls, WAFs, CDNs, and TLS permit requests from Slack's infrastructure.

## 4. Symptoms and root-cause categories

| Symptom | Possible cause |
|---|---|
| 401 Unauthorized | URL requires login, lacks credentials, or has an invalid signed URL |
| 403 Forbidden | ACL, token, WAF, IP restriction, or expired/revoked signed URL |
| 404 Not Found | Wrong object key, deleted file, wrong path, or object missing from CDN |
| 410 Gone | Temporary URL or resource was revoked/expired per provider semantics |
| 3xx Redirect | URL redirects to a login page, preview page, or inaccessible host |
| 200 yet image still missing | Response is HTML, wrong `Content-Type`, corrupt bytes, or unsupported client format |
| Timeout | Slow origin/CDN, firewall drop, overloaded server, or unstable connection |
| DNS/TLS error | Non-public hostname, broken DNS, expired certificate, or incomplete chain |
| 429 | CDN/WAF rate-limits crawlers or Slack fetchers |

HTTP status codes are only the first clue. Inspect the final response after redirects, `Content-Type`, byte length, and origin/CDN logs to pinpoint the cause.

## 5. Verify the URL points directly to an image

A healthy image URL typically has these properties:

- Uses HTTPS with a valid certificate.
- Returns a successful response on `GET` without cookies or `Authorization` headers.
- Final response has an `image/*` `Content-Type`.
- Body consists of actual image bytes, not an HTML or JSON error page.
- URL does not depend on a user session.
- Hostname resolves via public DNS and is reachable from the Internet.
- Does not redirect to a login screen or a JavaScript-driven preview page.

A `.png`, `.jpg`, or `.gif` extension does not prove the response is an image. Conversely, a URL without a file extension can still return the right MIME type and image bytes. Rely on the actual HTTP response.

## 6. Test with GET rather than HEAD alone

Some object stores, CDNs, or reverse proxies treat `HEAD` differently from `GET`. Consequently, `curl -I` may return 403/405 while `GET` works, or vice versa. Test with `GET` and inspect both headers and body.

Linux/macOS example:

```bash
curl --silent --show-error --location \
  --dump-header response-headers.txt \
  --output /dev/null \
  --write-out 'status=%{http_code} type=%{content_type} bytes=%{size_download} redirects=%{num_redirects}\n' \
  "$IMAGE_URL"
```

PowerShell example:

```powershell
curl.exe --silent --show-error --location `
  --dump-header response-headers.txt `
  --output NUL `
  --write-out "status=%{http_code} type=%{content_type} bytes=%{size_download} redirects=%{num_redirects}`n" `
  "$IMAGE_URL"
```

Substitute `IMAGE_URL` with the target URL in a secure environment. If the URL query string carries signatures or tokens, disable verbose logging, avoid sharing shell history, and never paste the full URL into tickets. Header dumps can also contain sensitive metadata; store temporary test files in a restricted location and delete them afterwards.

To inspect the actual bytes, download the file to a temporary directory and verify its format using file-identification tools or an image library rather than trusting the server's `Content-Type` header alone.

## 7. Inspect the redirect chain

A URL may return a 302 redirect to another URL. Inspect the entire redirect chain and the final response:

1. What status code does the initial URL return?
2. Which hostname does `Location` point to?
3. Does the redirect require cookies or authentication?
4. Does the final host have a valid certificate?
5. Does the final response return `Content-Type: image/...` and valid image bytes?
6. Does the redirect point to a newly signed or already-expired URL?

Avoid redirecting to HTML login pages, storage preview pages, or JavaScript-required share links. If the CDN rewrites URLs after redirects, ensure the final hostname is publicly accessible and not blocked by WAF rules.

Never disable TLS verification to make a URL work. A broken certificate must be fixed at the origin/CDN; Slack can reject or fail to fetch over invalid TLS connections.

## 8. Diagnose 401 and 403

401/403 errors usually indicate permissions or signed-URL issues. Check in sequence:

- Is the object private?
- Does the URL require cookies/sessions?
- Has the signed URL expired or been revoked?
- Was the signature computed over the exact object key, HTTP method, and query parameters?
- Does the server require headers that Slack does not send?
- Does the WAF block requests lacking browser cookies or familiar user-agents?
- Does the CDN enforce IP or geo restrictions?

Never embed a Slack bot token in `image_url` or its query string to fix 401/403 errors. Block Kit images provide no mechanism to attach custom `Authorization` headers. If an image requires privacy, use Slack file sharing or an approved access design.

## 9. Diagnose expired URLs and signed URLs

Signed URLs usually include query parameters carrying a signature and an expiration timestamp. They may work immediately after creation yet fail when Slack fetches them later.

Common scenarios:

- TTL is shorter than notification queueing delays.
- A worker generates the URL early, and delivery retries occur after the URL expires.
- The URL expires before Slack or a client re-fetches the image.
- Clock skew exists between the signing host and the storage provider.
- Query string encoding/decoding breaks during URL assembly.
- The object key or HTTP method signed does not match the actual fetch request.

If using signed URLs, generate them close to send time and choose a TTL with enough margin for queue delays, retries, and fetch latency. Never assume Slack fetches the image synchronously the instant `chat.postMessage` returns success. For long-lived visual references, stable public URLs or Slack file uploads are usually more reliable than very short-lived signed URLs.

## 10. Diagnose unreachable hosts from Slack

Slack cannot fetch images from addresses reachable only on private networks. These hosts/addresses are generally unsuitable for `image_url`:

- `localhost`, `127.0.0.1`, or loopback addresses.
- Private IP ranges on internal networks.
- Hostnames resolving only on VPN or corporate DNS.
- Servers allowing connections solely from application subnets.
- Endpoints behind firewalls requiring client certificates or internal proxies.
- Storage allowing only allowlisted IPs without permitting the required external access.

Host images on object storage or a CDN with an HTTPS endpoint accessible per policy. If content cannot be exposed publicly due to security requirements, upload the file to Slack and share it into an appropriately permissioned conversation.

Never open the entire internal network firewall just so Slack can fetch an image. Use a dedicated storage area, restrict what is permitted for sharing, and enforce proper read controls.

## 11. Check DNS, TLS, and network connectivity

When an origin responds from one machine yet Slack still cannot load it, check the infrastructure layers:

- Public DNS returns reachable addresses, never private IPs.
- Both A and AAAA records (if configured) point to valid endpoints.
- Certificates are unexpired, match SANs, and include full intermediate chains.
- TLS versions/ciphers are compatible with modern clients.
- Firewalls, WAFs, and CDNs do not block external requests.
- The origin does not demand client certificates or custom headers.
- The server handles requests reliably without prematurely closing connections.

If IPv4 works while AAAA points somewhere broken, a client choosing IPv6 will fail. Fix DNS or configure endpoints consistently. Do not disable IPv6 system-wide if only a single hostname is misconfigured.

## 12. Verify MIME type and byte contents

Slack needs to receive a valid image resource. Verify:

- `Content-Type` accurately reflects the image format.
- The body is not an HTML error page, JSON payload, or login page.
- The file is not truncated mid-transfer.
- Bytes are not corrupted by incorrect gzip or proxy transformations.
- File size falls within Slack and origin infrastructure limits.
- The image format is supported by Slack on the target surface.

If a server returns `Content-Type: text/html` with status 200, the URL likely points to a preview page or a custom error page. If `Content-Type` is `application/octet-stream`, clients may behave inconsistently; configure the exact MIME type whenever possible.

Never spoof a `image/png` header when the actual bytes are PDF or HTML. The MIME type must match the underlying bytes, or recipients will see broken images or inconsistent behavior.

## 13. Separate Slack message errors from image origin errors

An `ok: true` response from `chat.postMessage` confirms Slack accepted the message. It does not confirm that an external image URL was downloaded and rendered successfully.

Investigate the two layers separately:

| Layer | Evidence | Conclusion you can draw |
|---|---|---|
| Message delivery | `chat.postMessage` returned `ok: true` with `channel` and `ts` | Slack accepted the message |
| Image fetch/render | Origin/CDN access logs, response headers, bytes, and Slack client behavior | Whether the image is accessible and renderable |

Do not retry `chat.postMessage` solely because the image failed to load. Retrying the message creates channel duplicates while the true defect remains in the image URL or origin permissions. Fix the URL or switch to a Slack file upload and update the message through the proper workflow.

## 14. Inspect origin and CDN logs

If your storage/CDN provides access logs, filter by the message send window and object key. Inspect:

- Did a request hit the object?
- Was the request method `GET` or `HEAD`?
- What status code was returned?
- Was there a redirect?
- Did a WAF rule block the user-agent or request source?
- Were response bytes and `Content-Type` right?
- Did 429, 5xx, or timeouts occur at the origin?

If no matching request appears, Slack may be unable to resolve DNS/reach the network or has not yet fetched the URL at the time of inspection. Do not conclude a URL expired solely because logs show no request. If 403 appears, cross-check ACL/WAF rules and signed-URL expiration times.

Never ask providers to open access logs containing signed-URL query strings to broad audiences. Redact query tokens before sharing logs; correlate via sanitized object keys or request IDs.

## 15. Validate URLs in Block Kit payloads before sending

The application should validate URLs before constructing messages:

- Scheme is HTTPS.
- Hostname is on the permitted storage/CDN allowlist.
- URL contains no embedded username/password.
- URL contains no unloggable secrets or tokens where disallowed.
- URL is not localhost or a private network address.
- If using signed URLs, remaining expiration time is sufficient.
- URL returns the proper MIME type and a valid image during preflight when required by the use case.

Never fetch arbitrary URLs from events or user requests for checking without SSRF protections. Any resolver must restrict hostnames, validate resolved DNS/IPs before and after redirects, block loopback/link-local/private ranges, cap redirect counts, cap response size, and enforce timeouts. Never follow redirects to hostnames outside the allowlist.

For signed URLs with query tokens, avoid putting raw URLs into logs, traces, exceptions, or metrics. Log the hostname, sanitized object reference, and expiry timestamp instead of credentials in the URL.

## 16. Java example to probe image metadata

A preflight check can verify status, MIME type, and downloaded size from application-managed storage. Example using Java `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;

public final class ImageOriginProbe {
    private static final Set<String> ALLOWED_HOSTS = Set.of(
        "cdn.example.com",
        "images.example.com"
    );

    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public ImageProbeResult check(URI uri) throws Exception {
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || !ALLOWED_HOSTS.contains(uri.getHost().toLowerCase())) {
            throw new IllegalArgumentException("Image host is not allowed");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray()
        );

        String contentType = response.headers()
            .firstValue("Content-Type").orElse("");
        boolean image = contentType.toLowerCase().startsWith("image/");

        return new ImageProbeResult(
            response.statusCode(), contentType,
            response.body().length, image
        );
    }
}

public record ImageProbeResult(
    int statusCode, String contentType, int bytes, boolean imageContent
) {}
```

This is a simple probe for fixed hostnames; production implementations must cap response size, validate resolved IPs to defend against SSRF/DNS rebinding, validate actual bytes with an image decoder, and validate redirects against an allowlist. Never feed arbitrary signed URLs into a probe. If redirects must be supported, validate every `Location` target before issuing the next request.

A probe from the notification service only proves the URL is reachable from the application's network. It does not prove Slack shares the same network path or access permissions. Combine probes with CDN access logs and testing in a test Slack workspace.

## 17. When should you use a stable public URL?

Use a stable public URL when the image is non-sensitive and cleared for public access:

- Sanitized dashboard snapshots.
- Logos or product illustrations.
- Aggregate charts containing no customer data.
- Approved public communications assets.

Host images on a CDN/object store with a stable hostname, valid TLS, accurate MIME types, and clear cache policies. When replacing an image at the same URL, use versioned paths or non-sensitive version query parameters to avoid stale caches.

A public URL means anyone holding the URL can access it per host policy. Never use this approach for stack traces, internal dashboards, customer data, or authorization-gated files. Always evaluate the audience before making an asset public.

## 18. When should you use a signed URL?

Signed URLs can work when time-bounded access is required and content is cleared for sharing during that window. However, remember that Slack and clients may fetch the image later than message creation time.

If using signed URLs:

1. Generate the URL from a trusted storage provider allowing only `GET` on the specific object.
2. Choose a TTL long enough to cover queue delay, retries, and expected fetch delay.
3. Do not generate the URL too far ahead of actual delivery dispatch.
4. Never log the signed query string.
5. Never use URLs granting write/delete permissions on the object.
6. Test behavior both before and after expiration.
7. Provide a fallback when the URL expires.

A signed URL is a bearer capability: anyone holding the URL can access the resource within the signed permissions and expiration window. Treat the URL as a secret and never place raw signed URLs in audits or error messages.

## 19. When should you upload images directly to Slack?

If an image lives in private storage, requires login, or must respect Slack channel permissions, uploading it as a Slack file is usually more appropriate than embedding a private URL in Block Kit.

Workflow:

1. Verify the caller and audience are authorized to share the file.
2. Fetch file bytes from internal storage using application credentials.
3. Call `files.getUploadURLExternal` with `filename` and `length` in bytes.
4. Upload bytes to the `upload_url` Slack returned; do not send the bot token to this URL.
5. Call `files.completeUploadExternal` with `file_id` and allowlisted `channel_id`.
6. Verify the completion response and store the file reference.

The bot requires the appropriate file scope—usually `files:write`—and access to the target conversation. Check exact scopes for your token type and method. If the file contains sensitive content, verify channel membership and Slack Connect policies before sharing.

## 20. Never pass a private URL in `image_url` expecting Slack to use the bot token

A common design mistake is sending:

```json
{
  "type": "image",
  "image_url": "https://private-storage.example.com/image.png",
  "alt_text": "Internal chart"
}
```

and expecting Slack to forward the `chat.postMessage` bot token when reading storage. The bot token authenticates Slack Web API calls only. It is never automatically forwarded as a credential to external image hosts.

If the origin demands an `Authorization` header, Block Kit `image_url` has no place to configure it. Choose a public/signed URL per policy, or upload the file into Slack. Never embed credentials inside the URL like `https://user:password@host/...`.

## 21. Build fallbacks when images fail to load

The message must convey the core information even if the image breaks. Provide a text summary, `alt_text`, and a dashboard link with appropriate access controls:

```json
{
  "channel": "C012ABCDEF",
  "text": "Billing API p95 latency reached 2.4s, exceeding the 1.5s threshold. Open the dashboard to view the full chart.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Billing API:* p95 latency reached *2.4s* (threshold 1.5s)."
      },
      "accessory": {
        "type": "button",
        "text": {"type": "plain_text", "text": "Open dashboard"},
        "url": "https://monitoring.example.com/d/billing"
      }
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.com/alerts/billing-latency.png",
      "alt_text": "Chart showing p95 latency climbing to 2.4 seconds"
    }
  ]
}
```

Fallback `text` should contain the key findings rather than just saying "Image attached." Dashboard links must also fit the audience; recipients without access to an internal dashboard should not be handed an internal link as if it were a usable fallback.

## 22. Diagnose images displaying in one workspace but not another

If the same message template works in workspace A but fails in workspace B, check:

- Does workspace B have custom policies or proxies?
- Does the CDN enforce WAF rules by source address or user-agent?
- Was the URL signed for workspace A's tenant or session?
- Was the image uploaded as a Slack file in workspace A while its file reference is being reused in workspace B?
- Does workspace B's channel have permission to access the file?
- Did the URL expire before workspace B rendered it?

Slack file IDs and file sharing permissions are scoped to a Slack workspace/conversation context. Never reuse a file reference from one workspace as though it belonged to another. When targeting multiple workspaces, upload/share separately per installation per allowlist.

## 23. Diagnose stale images appearing after replacing a file

CDNs, Slack, and clients can cache images. If the URL stays identical while the bytes change, recipients may continue seeing the old image for some time.

Mitigations:

- Use versioned object paths, e.g., `latency-chart-v2.png`.
- Use non-sensitive version query parameters if the CDN cache key honors query strings.
- Configure appropriate `Cache-Control` headers at the origin/CDN.
- Avoid overly long TTLs for frequently updated images.
- Check CDN cache hit/miss behavior and purge per workflow when needed.

Never put tokens or signed credentials inside version query strings. When changing URLs, make sure new messages reference the new URL rather than inadvertently reusing an old cache key.

## 24. Test images before sending messages

Unit/contract tests for image renderers and URL validators should cover:

1. HTTPS URLs on the hostname allowlist are accepted.
2. HTTP URLs or hostnames outside the allowlist are rejected per policy.
3. Localhost/private IP URLs are rejected.
4. URLs containing explicit userinfo or credentials are rejected.
5. Redirects to hostnames outside the allowlist are blocked.
6. 401/403 responses are classified as access errors.
7. 404/410 responses are classified as missing/expired resources per provider semantics.
8. HTTP 200 with `text/html` is not treated as a valid image.
9. Truncated or undecodable image bytes are rejected.
10. Unexpired signed URLs are accepted; expired URLs are detected or trigger fallback.
11. `alt_text` and fallback `text` always carry useful content.
12. Sensitive URLs never appear in logs, traces, or exceptions.

Never let unit tests fetch live Internet URLs. Use a mock HTTP server and a controllable clock. Integration tests hitting a real CDN should run separately using non-sensitive test images and should not slow down the default suite.

## 25. End-to-end testing in a test Slack workspace

A useful E2E procedure:

1. Upload a small public PNG to test storage/CDN.
2. Check from an external network to verify HTTPS, GET 200, MIME type, and bytes.
3. Send a Block Kit image message to a test channel.
4. Verify rendering on Slack desktop and mobile if both are supported.
5. Test an auth-gated URL to confirm alerting/fallback behaves properly.
6. Test a short-lived signed URL and verify behavior before and after expiry.
7. Test a URL pointing to a private host to confirm validation rejects it.
8. Upload a private image via Slack file upload v2 and confirm it shares into the right channel.
9. Verify `alt_text` and fallback behavior when the image does not render.
10. Collect redacted origin/CDN access logs to correlate fetch requests.

Never use customer images or real incident data in test workspaces. Never test by temporarily making a bucket containing internal data public.

## 26. Test matrix by failure category

| Error category | Simulation | Expected outcome |
|---|---|---|
| Permission | Origin returns 401/403 | Diagnose permissions; do not blindly retry the message |
| Expiration | Signed URL expired | Mint a fresh URL or switch to Slack file upload |
| Missing object | Origin returns 404 | Fix object key or mark image unavailable |
| Gone | Origin returns 410 | Never reuse a revoked URL |
| Redirect | Redirects to login page | Validator detects final response is not an image |
| Network | DNS/TLS/timeout | Classify infrastructure error and alert |
| Firewall/WAF | Request blocked | Inspect rules; never open the entire internal network |
| MIME | 200 `text/html` | Do not treat URL as a valid image |
| Corrupt bytes | Content cannot be decoded | Reject or regenerate the image |
| Cache | Same URL, updated content | Use versioned URLs or update cache policy |
| Slack file | Complete/share failed | Do not mark file as shared |
| Fallback | Image unavailable | Text/alt/link still convey core information |

## 27. Observability for image delivery

Emit metrics by failure category without attaching URLs or object IDs as labels:

| Metric | Purpose |
|---|---|
| `slack.image.preflight.duration` | Duration of pre-send URL validation |
| `slack.image.preflight.failures` | Failures grouped by `permission`, `expired`, `network`, `mime`, `invalid_url` |
| `slack.image.url.expired` | Count of signed URLs expired before use |
| `slack.image.file_upload.duration` | Duration of image uploads to Slack |
| `slack.image.file_upload.failures` | File upload/completion failure counts |
| `slack.image.fallback.used` | Times the renderer fell back without an image |

Logs may include destination key, workspace alias, status code, allowlisted hostname, request ID, and correlation ID. Never log signed query strings, `Authorization` headers, raw file bytes, or URLs containing secrets.

A successful `chat.postMessage` does not prove the image fetch succeeded. Unless Slack provides a fetch/render callback for your use case, combine preflight checks, origin/CDN logs, and E2E checks rather than emitting an unverified "Slack image rendered" metric.

## 28. Incident response workflow

When users report images are missing:

1. Retrieve `channel`, `ts`, and image display method from the delivery record.
2. Confirm whether the payload used `image_url`, unfurling, or a Slack file.
3. Verify the message API returned `ok: true`.
4. Test the URL from an external network without an authenticated browser session.
5. Record status, final redirect target, `Content-Type`, and byte size.
6. Check signed-URL expiry, ACLs, WAF, DNS, TLS, and origin logs.
7. If the image is private, switch to Slack file upload and share per channel policy.
8. Send a corrected/updated message with valid fallback text and links.
9. Document root cause, policy gaps, and remediation in the incident record.

Never resend the exact same message repeatedly just because the image failed to load. If the text message was already accepted by Slack, fix the image component or send a controlled update to avoid spamming the channel.

## 29. Common pitfalls

- **URL loads on laptop but not in Slack:** the laptop has cookies, VPN, or IP privileges.
- **Using a preview page instead of the raw image URL:** final response is HTML rather than image bytes.
- **Short signed-URL TTL:** URL expires before Slack fetches it.
- **Attaching a bot token to the image URL:** bot tokens are not used as credentials for external image origins.
- **Using private hostnames/IPs:** Slack has no network route to internal hosts.
- **Ignoring redirects:** the final URL may be a login page or a WAF-blocked CDN.
- **Checking only `HEAD`:** origins may handle `HEAD` differently from `GET`.
- **Checking only HTTP 200:** the body may be HTML or a corrupt image.
- **Disabling TLS verification:** masks certificate errors instead of fixing the origin.
- **Enabling `unfurl_media` to fix Block Kit images:** those are separate mechanisms.
- **Retrying `chat.postMessage` on image failure:** creates duplicate messages without fixing the origin.
- **Making an internal bucket public:** exposes far more objects than intended.
- **Omitting `alt_text`/fallback:** messages lose vital context when images fail to render.
- **Reusing file IDs across workspaces:** file references and permissions do not automatically transfer across installations.

## 30. Implementation principles

For Block Kit `image_url`, use a direct HTTPS URL accessible without cookies or login headers that returns valid image MIME types and bytes. Verify `GET`, redirects, expiry, DNS, TLS, WAF, and origin logs from an external vantage point. Signed URLs must carry sufficient TTL headroom and be guarded like secrets; never embed bot tokens into image URLs.

If an image is private or Slack cannot reach the origin, use external file upload v2 and share it into allowlisted channels. Separate message delivery errors from image fetch errors, never blindly retry messages, and always include fallback `text` and `alt_text` so alerts remain useful when images fail to load.

## 31. References

- [Slack API: Block Kit image block](https://docs.slack.dev/reference/block-kit/blocks/image-block/) — `image_url` and `alt_text` fields.
- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — posting messages with blocks.
- [Slack API: Uploading files](https://docs.slack.dev/messaging/working-with-files/) — uploading and sharing files in Slack.
- [Slack API: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/) — obtaining a file upload URL.
- [Slack API: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/) — finalizing and sharing files.
