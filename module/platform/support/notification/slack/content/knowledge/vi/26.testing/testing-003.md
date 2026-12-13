# Kiểm tra webhook HTTP 200 với body ok và các mã lỗi văn bản

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo bằng Slack Incoming Webhooks. Khác với Slack Web API, webhook thành công thường trả về HTTP `200 OK` cùng response body dạng văn bản thuần `ok`. Vì vậy, bài kiểm thử cần xác minh cả status code và body. Chỉ kiểm tra HTTP `200` là chưa đủ để kết luận Slack đã chấp nhận message.

Các response lỗi của Incoming Webhooks thường cũng là văn bản ngắn, ví dụ `invalid_payload`, `action_prohibited` hoặc `channel_is_archived`. Chúng không nhất thiết là JSON có trường `ok` và `error`. Adapter cần đọc response body như text, phân loại theo status và mã lỗi đã biết, rồi đưa ra kết quả gửi phù hợp. Đây là hợp đồng khác với Slack Web API, vốn thường trả JSON như `{"ok":true}` hoặc `{"ok":false,"error":"..."}`.

## Hợp đồng response của Incoming Webhooks

Khi payload hợp lệ và Slack chấp nhận webhook, response điển hình là:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

ok
```

Ứng dụng nên coi request là thành công khi thỏa mãn đồng thời:

1. HTTP status bằng `200`.
2. Body sau khi bỏ whitespace ở hai đầu bằng chính xác `ok`.

Body là text, không phải JSON. Không parse `ok` như JSON boolean và không yêu cầu response có cấu trúc `{"ok":true}`. Có thể `trim()` body để bỏ newline cuối response, nhưng không nên dùng phép so khớp chứa chuỗi như `body.contains("ok")`, vì body HTML của proxy hoặc thông báo lỗi có thể chứa các ký tự đó.

Ví dụ bảng phân biệt:

| HTTP status | Body | Kết quả nên ghi nhận |
| ---: | --- | --- |
| `200` | `ok` | Thành công |
| `200` | `ok\n` | Thành công sau khi trim whitespace |
| `200` | `invalid_payload` | Không thành công; response không đúng hợp đồng thành công |
| `200` | `{"ok":true}` | Không thành công theo hợp đồng Incoming Webhook; có thể nhầm response Web API hoặc proxy |
| `200` | Rỗng | Không xác định; không đánh dấu `SENT` |
| `200` | HTML hoặc text khác | Response bất thường; kiểm tra proxy/gateway và không đánh dấu thành công |
| `400` | `invalid_payload` | Payload bị từ chối; lỗi cố định cho tới khi sửa nội dung |
| `403` | `action_prohibited` | Bị policy/quyền từ chối; cần kiểm tra cấu hình |
| `404` | `channel_not_found` hoặc lỗi endpoint | Đích hoặc webhook không còn hợp lệ; cần đối soát cấu hình |
| `410` | `channel_is_archived` | Channel đã archive; cần route khác hoặc thao tác quản trị |
| `429` | Text lỗi, có thể kèm `Retry-After` | Rate limit; lập lịch thử lại theo header |
| `5xx` | Text lỗi hoặc body rỗng | Lỗi máy chủ; retry có giới hạn và đánh giá nguy cơ gửi trùng |

Các mã và status trên là những trường hợp thường gặp để xây test. Không coi bảng này là danh sách mọi response Slack có thể trả về. Hãy giữ status, mã lỗi đã chuẩn hóa và request context đã làm sạch để cập nhật taxonomy khi cần.

## Không dùng parser của Web API cho Incoming Webhooks

Hai cơ chế gửi có response contract khác nhau:

| Cơ chế | Response thành công điển hình | Cách kiểm tra |
| --- | --- | --- |
| Incoming Webhook | HTTP `200`, body text `ok` | So sánh status và body text |
| Slack Web API | HTTP `200`, JSON `{"ok":true,...}` | Parse JSON và kiểm tra `ok == true` |

Nếu dùng chung một parser JSON cho cả hai, webhook thành công có thể bị báo lỗi parse. Ngược lại, nếu adapter chỉ kiểm tra HTTP `200`, Web API response `{"ok":false,"error":"missing_scope"}` có thể bị hiểu nhầm là gửi thành công.

Hãy tách adapter theo delivery mode hoặc dùng một lớp response mapper có contract riêng. Tên operation trong metrics/log cũng nên phân biệt `incoming_webhook` với `chat.postMessage`.

## Các mã lỗi văn bản cần phân loại

Incoming Webhooks có thể trả body là một mã lỗi văn bản. Một số mã thường gặp:

| Body/error code | Ý nghĩa thực tế cần điều tra | Hướng xử lý |
| --- | --- | --- |
| `invalid_payload` | JSON hoặc cấu trúc payload không hợp lệ | Kiểm tra JSON, Block Kit schema, kiểu dữ liệu và kích thước |
| `no_text` | Message thiếu nội dung text hợp lệ theo yêu cầu webhook | Bổ sung `text` hoặc nội dung block phù hợp |
| `channel_not_found` | Đích channel không còn được tìm thấy trong ngữ cảnh webhook | Kiểm tra webhook config, workspace và channel mapping |
| `channel_is_archived` | Channel đã bị archive | Chọn channel còn hoạt động hoặc cập nhật route sau khi được phê duyệt |
| `action_prohibited` | Slack hoặc quản trị workspace không cho phép thao tác | Kiểm tra policy, quyền app và giới hạn của workspace |
| `posting_to_general_channel_denied` | Policy ngăn gửi vào channel General | Chọn đích khác theo route policy |
| `no_active_hooks` / `no_service` | Webhook/service không còn hoạt động | Kiểm tra installation và trạng thái webhook |
| `invalid_token` | Thông tin webhook/token không còn hợp lệ | Thu hồi/cấp lại credential qua quy trình quản trị |
| `too_many_attachments` / `too_many_links` | Payload vượt giới hạn nội dung tương ứng | Giảm attachment/link và kiểm tra schema hiện hành |
| `msg_too_long` | Nội dung vượt giới hạn | Rút gọn text, chuyển chi tiết sang hệ thống log/runbook |

Mã lỗi có thể thay đổi theo endpoint, trạng thái workspace và chính sách Slack. Không tự suy ra mọi mã đều gắn cố định với một HTTP status nếu chưa xác minh response thực tế. Adapter nên dùng status làm nhóm phân loại chính, body code làm chi tiết có allowlist và đưa mã lạ về `unknown`.

## Thiết kế response mapper

Tách việc gửi HTTP khỏi việc diễn giải kết quả. Adapter trả về status, body text và header cần thiết; mapper chuyển thành kết quả nội bộ. Không đưa toàn bộ body tùy ý vào metric label hoặc log.

Ví dụ kiểu dữ liệu:

```java
public enum WebhookOutcome {
    ACCEPTED,
    RATE_LIMITED,
    PERMANENT_REJECTION,
    TRANSIENT_FAILURE,
    OUTCOME_UNKNOWN
}

public record RawWebhookResponse(
    int status,
    String body,
    String retryAfter
) {}

public record WebhookResult(
    WebhookOutcome outcome,
    String errorCode,
    Duration retryDelay
) {}
```

Mapper có thể áp dụng quy tắc:

```java
public WebhookResult classify(RawWebhookResponse response) {
    String body = response.body() == null ? "" : response.body().trim();
    int status = response.status();

    if (status == 200 && "ok".equals(body)) {
        return new WebhookResult(WebhookOutcome.ACCEPTED, null, null);
    }

    if (status == 429) {
        return new WebhookResult(
            WebhookOutcome.RATE_LIMITED,
            "rate_limited",
            parseRetryAfter(response.retryAfter()));
    }

    if (status >= 500) {
        return new WebhookResult(
            WebhookOutcome.TRANSIENT_FAILURE,
            "server_error",
            null);
    }

    if (status >= 400 && status < 500) {
        return new WebhookResult(
            WebhookOutcome.PERMANENT_REJECTION,
            safeWebhookError(body, status),
            null);
    }

    return new WebhookResult(
        WebhookOutcome.OUTCOME_UNKNOWN,
        "unexpected_response",
        null);
}
```

`safeWebhookError` chỉ trả về mã thuộc allowlist, chẳng hạn `invalid_payload`, `no_text`, `channel_not_found`, `channel_is_archived` hoặc `action_prohibited`; nếu body không nhận diện được, trả `http_400`, `http_403` hoặc `http_404` theo status. Không trả nguyên văn body tùy ý vì proxy có thể trả HTML, hostname nội bộ hoặc dữ liệu không mong muốn.

`parseRetryAfter` cần xử lý header theo định dạng mà HTTP client nhận được. Thông thường `Retry-After` là số giây; có thể hỗ trợ thêm HTTP-date nếu transport hoặc gateway sử dụng dạng đó. Nếu header thiếu hoặc không hợp lệ, dùng backoff có giới hạn theo policy. Không retry sớm hơn thời gian Slack yêu cầu.

Điểm cần nhớ: HTTP `200` nhưng body khác `ok` không phải thành công. Do Slack có thể đã nhận request trước khi response bị biến đổi hoặc lỗi, trường hợp response bất thường nên được xem là `OUTCOME_UNKNOWN` để đối soát hoặc áp dụng chính sách duplicate; không tự động gửi lại vô hạn.

## Gửi webhook bằng Spring `RestClient`

`RestClient` trong Spring Framework 6.1+ cho phép đọc trực tiếp status, headers và body trong `exchange`. Cách này hữu ích vì adapter cần kiểm tra cả response thành công lẫn response lỗi dạng text thay vì chỉ nhận body khi HTTP status là 2xx.

Ví dụ:

```java
public final class SlackWebhookClient {
    private final RestClient restClient;

    public SlackWebhookClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public RawWebhookResponse post(URI webhookUri, Map<String, Object> payload) {
        return restClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .exchange((request, response) -> {
                String body = StreamUtils.copyToString(
                    response.getBody(), StandardCharsets.UTF_8);
                return new RawWebhookResponse(
                    response.getStatusCode().value(),
                    body,
                    response.getHeaders().getFirst(HttpHeaders.RETRY_AFTER));
            });
    }
}
```

Ví dụ sử dụng:

```java
Map<String, Object> payload = Map.of(
    "text", "Cảnh báo: payment-api đang có tỷ lệ lỗi cao.");

RawWebhookResponse raw = webhookClient.post(webhookUri, payload);
WebhookResult result = responseMapper.classify(raw);

switch (result.outcome()) {
    case ACCEPTED -> notificationRepository.markSent(notificationId);
    case RATE_LIMITED -> notificationRepository.reschedule(
        notificationId, clock.instant().plus(result.retryDelay()));
    case PERMANENT_REJECTION -> notificationRepository.markFailed(
        notificationId, result.errorCode());
    case TRANSIENT_FAILURE -> retryPolicy.reschedule(notificationId);
    case OUTCOME_UNKNOWN -> reconciliationService.markForReview(notificationId);
}
```

Các class repository và policy trong ví dụ là thành phần nội bộ. Cấu hình connect/read timeout hữu hạn trên HTTP transport được `RestClient` sử dụng. `exchange` cho phép adapter tự xử lý status; không phụ thuộc vào default exception handler để phân biệt body văn bản của Slack.

Incoming Webhook URL là credential dạng URL. Không log `webhookUri`, không đưa URI vào exception message và không bật HTTP wire logging chứa request URL. Dùng ID cấu hình webhook nội bộ để ghi nhận đích gửi. Trong production, cần bảo vệ TLS và không tự động follow redirect sang host không được kiểm soát.

## Xử lý `Retry-After` và rate limit

Khi Slack trả HTTP `429`, adapter phải đọc `Retry-After` và chuyển notification về trạng thái chờ. Không giữ worker thread bằng `Thread.sleep`; lưu `next_attempt_at` để worker lấy lại khi tới hạn.

Ví dụ quy tắc:

\[
nextAttemptAt = now + RetryAfter + positiveJitter
\]

Jitter chỉ được cộng sau thời gian Slack yêu cầu, không được trừ để gửi sớm. Với nhiều instance, cooldown nên được lưu ở shared rate limiter để mọi worker cùng tôn trọng. Nếu `Retry-After` không có hoặc parse lỗi, dùng exponential backoff có giới hạn và ghi nhận `retry_after_missing` bằng mã nội bộ bounded.

Không coi mọi mã body có chữ `rate` là HTTP `429`. Ưu tiên status code và header thực tế; body code chỉ là chi tiết bổ sung. Nếu webhook trả response khác thường, không suy ra retry policy chỉ từ một substring.

## Retry lỗi 4xx, 5xx và timeout

Không retry mọi lỗi theo cùng một chính sách:

| Tình huống | Retry? | Lý do |
| --- | --- | --- |
| `400 invalid_payload` | Không retry nguyên payload | Cần sửa JSON/Block Kit hoặc nội dung |
| `403 action_prohibited` | Không retry liên tục | Cần kiểm tra policy/quyền workspace |
| `404` hoặc `410` | Không retry nguyên route | Kiểm tra webhook, channel và trạng thái archive |
| `429` | Có, sau `Retry-After` | Slack yêu cầu chờ |
| `5xx` | Có thể retry có giới hạn | Lỗi tạm thời; request có thể đã được xử lý trước khi response lỗi |
| DNS/connect failure | Có thể retry với backoff | Thường request chưa tới endpoint, nhưng phải xác định transport stage |
| Read timeout sau khi gửi | Chỉ retry theo chính sách kết quả chưa xác định | Slack có thể đã đăng message nhưng response bị mất |
| HTTP `200` body khác `ok` | Không tự động retry mù quáng | Có thể là proxy/body bất thường sau khi Slack đã xử lý |

Slack Incoming Webhooks không cung cấp idempotency key tổng quát để bảo đảm một message chỉ được đăng một lần. Nếu timeout hoặc lỗi server khiến kết quả không chắc chắn, retry có thể tạo duplicate. Hãy lưu notification ID/correlation ID, attempt, thời điểm và outcome; quyết định retry theo mức độ quan trọng của cảnh báo và mức chấp nhận duplicate.

## Unit test cho response mapper

Mapper là logic thuần, nên kiểm tra bằng unit test không cần gọi Slack thật. Các trường hợp tối thiểu:

```java
class WebhookResponseMapperTest {
    private final WebhookResponseMapper mapper = new WebhookResponseMapper();

    @Test
    void acceptsOnlyHttp200WithPlainTextOk() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(200, "ok\n", null));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.ACCEPTED);
    }

    @Test
    void doesNotTreatJsonWebApiBodyAsWebhookSuccess() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(200, "{\"ok\":true}", null));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.OUTCOME_UNKNOWN);
    }

    @Test
    void mapsInvalidPayloadAsPermanentRejection() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(400, "invalid_payload", null));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.PERMANENT_REJECTION);
        assertThat(result.errorCode()).isEqualTo("invalid_payload");
    }

    @Test
    void mapsRateLimitAndRetryAfter() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(429, "rate_limited", "30"));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.RATE_LIMITED);
        assertThat(result.retryDelay()).isEqualTo(Duration.ofSeconds(30));
    }
}
```

Các method helper như `parseRetryAfter` và `safeWebhookError` cũng cần test với header rỗng, số âm, số quá lớn, HTTP-date không hợp lệ, body HTML, body Unicode và error code lạ. Đặt giới hạn tối đa cho retry delay theo policy để dữ liệu header bất thường không khiến notification bị hoãn vô hạn.

## Integration test HTTP bằng `MockRestServiceServer`

Unit test mapper chưa chứng minh adapter gửi đúng HTTP method, JSON payload và đọc body. Có thể dùng `MockRestServiceServer` để kiểm thử hợp đồng HTTP mà không gọi Slack thật.

Ví dụ test thành công:

```java
class SlackWebhookClientTest {
    private static final URI WEBHOOK_URI = URI.create(
        "https://hooks.slack.test/services/T_TEST/B_TEST/FAKE_SECRET");

    @Test
    void postsJsonAndReadsPlainTextOk() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SlackWebhookClient client = new SlackWebhookClient(builder.build());

        server.expect(requestTo(WEBHOOK_URI))
            .andExpect(method(HttpMethod.POST))
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(content().json("""
                {"text":"Test alert"}
                """))
            .andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));

        RawWebhookResponse response = client.post(
            WEBHOOK_URI,
            Map.of("text", "Test alert"));

        assertThat(response.status()).isEqualTo(200);
        assertThat(response.body().trim()).isEqualTo("ok");
        server.verify();
    }
}
```

`FAKE_SECRET` trong URI test là chuỗi giả, không phải webhook URL thật. Không in URI này vào test output khi chạy CI. Nếu version Spring Test không hỗ trợ `MockRestServiceServer.bindTo(RestClient.Builder)`, dùng `MockWebServer` hoặc WireMock phù hợp với HTTP transport đang cấu hình.

Ví dụ test lỗi `invalid_payload`:

```java
server.expect(requestTo(WEBHOOK_URI))
    .andExpect(method(HttpMethod.POST))
    .andRespond(withStatus(HttpStatus.BAD_REQUEST)
        .contentType(MediaType.TEXT_PLAIN)
        .body("invalid_payload"));

RawWebhookResponse response = client.post(WEBHOOK_URI, payload);
WebhookResult result = mapper.classify(response);

assertThat(result.outcome()).isEqualTo(WebhookOutcome.PERMANENT_REJECTION);
assertThat(result.errorCode()).isEqualTo("invalid_payload");
server.verify();
```

Tạo thêm response giả cho `403 action_prohibited`, `404 channel_not_found`, `410 channel_is_archived`, `429 rate_limited` với `Retry-After`, và `500`. Mục tiêu là chứng minh adapter không ném mất response body khi HTTP status không phải 2xx.

## Bộ ca kiểm thử cần có

| Ca kiểm thử | Response giả lập | Kết quả mong đợi |
| --- | --- | --- |
| Thành công cơ bản | `200`, body `ok` | `ACCEPTED`, lưu `SENT` |
| Body có newline | `200`, body `ok\n` | `ACCEPTED` sau trim |
| Body rỗng | `200`, body rỗng | `OUTCOME_UNKNOWN`, không đánh dấu `SENT` |
| JSON body kiểu Web API | `200`, `{"ok":true}` | Không coi là webhook success |
| Body error nhưng status 200 | `200`, `invalid_payload` | `OUTCOME_UNKNOWN`, ghi nhận response bất thường |
| Payload sai | `400`, `invalid_payload` | `PERMANENT_REJECTION` |
| Policy chặn | `403`, `action_prohibited` | `PERMANENT_REJECTION` |
| Channel không còn hợp lệ | `404`, `channel_not_found` | Lỗi route/config, không retry mù quáng |
| Channel archive | `410`, `channel_is_archived` | Lỗi đích gửi, cần route khác |
| Rate limit | `429`, header `Retry-After: 30` | `RATE_LIMITED`, lập lịch sau ít nhất 30 giây |
| Server lỗi | `500` hoặc `503` | `TRANSIENT_FAILURE`, retry giới hạn và backoff |
| Proxy trả HTML | `502`, body HTML | `server_error`/proxy failure đã chuẩn hóa; không log raw HTML |
| Unexpected redirect | `3xx` | `OUTCOME_UNKNOWN` hoặc lỗi protocol; không follow sang host tùy ý |
| Read timeout | Không đọc được response sau khi gửi | Outcome chưa xác định; xử lý duplicate theo policy |
| DNS/TLS/connect failure | Không nhận HTTP response | Phân loại transport failure riêng |
| Webhook URL sai | Response 4xx/404 hoặc lỗi endpoint | Không log URL; kiểm tra cấu hình/credential |

Ngoài status/body, test cần xác minh payload JSON được serialize đúng, header `Content-Type` là `application/json`, adapter không log URL và response body được đóng/đọc đúng theo HTTP client. Không cần gọi workspace production để kiểm tra parser.

## Phân biệt lỗi Slack với lỗi proxy hoặc gateway

Trong môi trường doanh nghiệp, proxy có thể trả HTML hoặc trang lỗi nội bộ thay cho response Slack. Một HTTP `200` từ captive portal hoặc gateway không có nghĩa Slack đã nhận message. Hãy kiểm tra body chính xác là `ok`, đồng thời dùng response headers, host đích đã cấu hình và log proxy đã làm sạch để điều tra.

Các dấu hiệu bất thường gồm:

- Body HTML thay vì `ok` hoặc mã lỗi văn bản Slack.
- `Content-Type` là `text/html` từ gateway.
- Response chứa tên proxy, reverse proxy hoặc trang xác thực.
- Redirect tới hostname không thuộc Slack.
- HTTP status không phù hợp với response body.

Không ghi nguyên body HTML hoặc URL webhook vào log. Ghi `unexpected_response`, status, content type đã chuẩn hóa và correlation ID; nếu cần raw body để điều tra, lưu trong kho hạn chế quyền sau khi redaction.

## Lưu kết quả delivery đúng nghĩa

Database của sender nên phân biệt các kết quả:

| Trạng thái nội bộ | Ý nghĩa |
| --- | --- |
| `SENT` | HTTP `200` và body text `ok` đã được xác nhận |
| `PENDING` | Lỗi tạm thời hoặc rate limit; có `next_attempt_at` |
| `FAILED` | Slack từ chối rõ ràng do payload, quyền hoặc route; cần sửa nguyên nhân |
| `OUTCOME_UNKNOWN` | Response bất thường/timeout khiến không biết chắc Slack đã nhận message hay chưa |

Không đặt `SENT` chỉ vì không có exception hoặc vì HTTP status nằm trong nhóm 2xx. Không đặt `FAILED` ngay khi read timeout nếu request có thể đã tới Slack. Khi kết quả chưa xác định, có thể đối soát hoặc áp dụng chính sách at-least-once với khả năng duplicate được ghi nhận rõ.

## Bảo vệ webhook URL trong test và telemetry

Incoming Webhook URL là credential. Dù test dùng URL giả, không nên tạo thói quen log toàn bộ URI. Trong production:

- Lấy URL từ secret store hoặc installation configuration đã mã hóa.
- Không commit webhook URL vào test fixture, YAML hoặc repository.
- Không đưa URL vào assertion failure message hoặc debug output.
- Tắt wire logging có thể ghi request target chứa path secret.
- Log `webhook_config_id`, route key và error code đã làm sạch thay cho URL.
- Khi URL bị lộ, revoke/cấp lại theo quy trình Slack và cập nhật secret store.

Mock server test nên dùng hostname giả, path giả và secret marker không có giá trị xác thực. Secret scanning trong CI vẫn cần quét test code và output artifact.

## Nguyên tắc triển khai

- Xác minh webhook thành công bằng cả HTTP `200` và body text `ok` sau khi trim.
- Không parse Incoming Webhook response như JSON của Slack Web API.
- Đọc response body text cùng status và `Retry-After`; không bỏ body khi status là lỗi.
- Dùng allowlist mã lỗi; map body lạ về `unknown`/`unexpected_response`.
- Không retry lỗi payload, policy, route hoặc credential cố định khi chưa sửa nguyên nhân.
- Với HTTP `429`, tôn trọng `Retry-After` và lập lịch lại; với `5xx`, backoff có giới hạn.
- Xem timeout và response bất thường là kết quả có thể chưa xác định; đánh giá nguy cơ duplicate.
- Dùng `RestClient.exchange` hoặc transport tương đương để kiểm tra status/body rõ ràng.
- Unit test response mapper và integration test HTTP bằng mock server; không gọi Slack production trong test tự động.
- Không log hoặc commit Incoming Webhook URL; dùng secret giả trong fixture và CI.

Kiểm tra đồng thời HTTP status và body văn bản giúp adapter Java/Spring phân biệt chính xác webhook được Slack chấp nhận với payload bị từ chối, rate limit hoặc response bất thường từ proxy. Khi response mapper có taxonomy rõ ràng, test bao phủ các status/error code và trạng thái delivery phản ánh đúng mức độ chắc chắn, hệ thống có thể retry có kiểm soát mà không đánh dấu thành công giả hoặc gửi lặp vô hạn.
