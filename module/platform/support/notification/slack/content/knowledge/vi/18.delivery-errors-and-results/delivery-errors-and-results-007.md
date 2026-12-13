# `ratelimited`, HTTP 429 và lỗi dịch vụ Slack tạm thời

Khi ứng dụng Java/Spring gửi thông báo qua Slack Web API hoặc Incoming Webhooks, Slack có thể từ chối request vì ứng dụng gửi quá nhanh hoặc tạm thời không xử lý được request. Hai nhóm tình huống cần được phân biệt: **rate limit** báo rằng ứng dụng cần giảm tốc độ và chờ theo chỉ dẫn của Slack; **lỗi dịch vụ tạm thời** cho biết request có thể thất bại do sự cố phía Slack hoặc đường truyền.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, không retry ngay khi nhận lỗi. Hãy đọc HTTP status, response body và header `Retry-After`, xác định loại lỗi, rồi lên lịch gửi lại bằng queue/outbox. Cách xử lý đúng giúp tuân thủ giới hạn Slack, tránh retry storm và giảm nguy cơ tạo thông báo trùng.

## 1. Phân biệt rate limit và lỗi dịch vụ tạm thời

Rate limit là cơ chế bảo vệ dịch vụ khi ứng dụng gọi API vượt tốc độ hoặc hạn mức được áp dụng. Lỗi dịch vụ tạm thời thường xuất hiện khi Slack hoặc thành phần trung gian gặp vấn đề và có thể phục hồi sau một khoảng thời gian.

| Nhóm lỗi | Dấu hiệu thường gặp | Ý nghĩa | Hướng xử lý |
| --- | --- | --- | --- |
| Rate limited | HTTP `429`, body có thể chứa `ratelimited` | Slack yêu cầu giảm tốc độ và chờ | Đọc `Retry-After`, tạm hoãn các request thuộc phạm vi giới hạn |
| Lỗi dịch vụ tạm thời | HTTP `5xx`, ví dụ `500`, `502`, `503`, `504` | Slack hoặc gateway chưa xử lý được request | Retry có giới hạn bằng exponential backoff và jitter |
| Lỗi mạng/timeout | Không nhận được response, connection reset hoặc timeout | Không biết chắc Slack đã nhận request hay chưa | Đánh dấu `UNKNOWN` nếu kết quả không xác định; đánh giá nguy cơ duplicate |
| Lỗi cấu hình/quyền | `invalid_auth`, `token_revoked`, `missing_scope`, `channel_not_found` | Request không thể thành công nếu chưa sửa nguyên nhân | Không retry tự động liên tục; sửa token, scope hoặc route |

HTTP `429` và mã lỗi `ratelimited` thường đi cùng nhau trong phản hồi rate limit của Slack Web API. HTTP status cho biết request bị giới hạn; body cung cấp mã lỗi để ghi nhận và chẩn đoán. Không nhầm `ratelimited` với mã HTTP: nó là nội dung lỗi trong response body.

Lỗi `5xx` không phải rate limit. Không dùng `Retry-After` như điều kiện duy nhất cho mọi lỗi dịch vụ; với `5xx`, ứng dụng thường cần backoff riêng, trừ khi response có chỉ dẫn retry cụ thể mà hợp đồng endpoint yêu cầu tuân thủ.

## 2. Hiểu phạm vi áp dụng của Slack rate limit

Không có một con số giới hạn duy nhất áp dụng cho mọi Slack API. Giới hạn có thể phụ thuộc phương thức Web API, workspace, loại ứng dụng và hành động gửi message. Với các phương thức đăng message, còn có giới hạn theo channel và giới hạn tổng thể của workspace.

Vì vậy, không nên thiết kế một bộ đếm toàn cục duy nhất cho tất cả request Slack. Hãy xác định bucket điều tiết phù hợp với thao tác đang gọi:

| Loại request | Khóa điều tiết nên theo dõi |
| --- | --- |
| Slack Web API thông thường | `teamId + apiMethod` |
| Đăng message như `chat.postMessage` | `teamId + apiMethod + channelId`, đồng thời theo dõi hạn mức workspace nếu cần |
| Incoming Webhook | Webhook configuration/channel đích và workspace sở hữu webhook |
| Nhiều workspace | Mỗi workspace/installation có trạng thái rate limit riêng |

Các khóa trên là mô hình triển khai để tách luồng điều tiết; phạm vi giới hạn chính xác vẫn do Slack xác định cho từng API. Khi nhận 429, ghi lại workspace, phương thức, channel nếu có và `Retry-After` để điều chỉnh đúng bucket. Không để một channel bị giới hạn làm dừng mọi loại thông báo ở các workspace khác.

Với `chat.postMessage`, Slack công bố hướng dẫn giới hạn tốc độ đăng message theo channel và có thể áp dụng giới hạn rộng hơn ở workspace. Hãy dùng rate limit response thực tế và tài liệu của phương thức đang gọi làm nguồn điều khiển; không hard-code một con số duy nhất như bảo đảm cho mọi workspace.

## 3. Đọc HTTP 429 và header `Retry-After`

Khi Slack Web API trả HTTP `429 Too Many Requests`, response có thể chứa header `Retry-After` biểu thị số giây cần chờ trước khi thử lại. Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
```

Body Web API có thể có dạng JSON với `ok: false` và `error: "ratelimited"`. Với Incoming Webhooks, body là văn bản thuần và nội dung lỗi có thể khác Web API. Luôn đọc response theo đúng hợp đồng của phương thức gửi.

Nếu `Retry-After: 30`, không gửi lại request thuộc bucket bị giới hạn trước khi đủ 30 giây. Có thể cộng thêm jitter dương nhỏ để nhiều worker không cùng thức dậy ở đúng thời điểm đó:

\[
delay = retryAfter + random(0, extraJitter)
\]

Không trừ jitter khỏi `Retry-After`, không cắt ngắn giá trị này theo `maxDelay`, và không dùng backoff ngắn hơn chỉ vì ứng dụng đang có deadline. Nếu thời gian chờ vượt deadline của thông báo, đánh dấu hết hạn hoặc chuyển xử lý thủ công; không vi phạm thời gian Slack yêu cầu.

Nếu response 429 không có `Retry-After` do proxy hoặc lớp trung gian làm mất header, ghi nhận bất thường và dùng fallback thận trọng có backoff. Không retry ngay lập tức. Đồng thời kiểm tra đường truyền/proxy để bảo đảm header được chuyển tiếp đầy đủ.

## 4. Phân biệt phản hồi Web API và Incoming Webhooks

Hai cơ chế gửi có định dạng response khác nhau:

| Cơ chế | Thành công | Khi bị giới hạn hoặc lỗi |
| --- | --- | --- |
| Slack Web API | Thường là JSON có `ok: true`; các trường như `channel`, `ts` có thể xuất hiện | Đọc HTTP status, JSON `ok`/`error` và header `Retry-After` |
| Incoming Webhooks | Thường là HTTP `200` với body văn bản `ok` | Đọc HTTP status, body văn bản và header nếu có; không parse body như JSON Web API |

Với Web API, không coi HTTP 2xx là thành công nếu JSON trả `ok: false`. Với Incoming Webhooks, chỉ coi HTTP `200` cùng body `ok` là bằng chứng thành công theo hợp đồng webhook. Một response 429 cần được phân loại trước logic xử lý thành công, bất kể body có dạng gì.

Nếu Slack Java SDK không để lộ header `Retry-After` qua response/exception trong phiên bản đang dùng, cần kiểm tra API của phiên bản đó hoặc cấu hình HTTP transport/interceptor để lấy được status và header. Không bỏ qua header chỉ vì lớp adapter hiện tại chỉ trả về mã lỗi body.

## 5. Lưu kết quả gửi thành một kiểu nội bộ

Tầng điều phối không nên phụ thuộc trực tiếp vào nhiều loại exception của HTTP client. Adapter có thể chuyển response thành một cấu trúc nội bộ gồm status, mã lỗi, retry-after và loại kết quả:

```java
record SlackSendResult(
    int httpStatus,
    boolean apiOk,
    String errorCode,
    Duration retryAfter,
    String responseId
) {}

enum DeliveryFailureKind {
    ACCEPTED,
    RATE_LIMITED,
    TEMPORARY_SERVICE_FAILURE,
    PERMANENT_FAILURE,
    UNKNOWN
}
```

Hàm phân loại cần ưu tiên HTTP 429 và mã lỗi `ratelimited`:

```java
DeliveryFailureKind classify(SlackSendResult result) {
    if (result.httpStatus() == 429
        || "ratelimited".equals(result.errorCode())) {
        return DeliveryFailureKind.RATE_LIMITED;
    }

    if (result.httpStatus() >= 500 && result.httpStatus() <= 599) {
        return DeliveryFailureKind.TEMPORARY_SERVICE_FAILURE;
    }

    if (result.httpStatus() >= 200 && result.httpStatus() < 300
        && result.apiOk()) {
        return DeliveryFailureKind.ACCEPTED;
    }

    if (result.httpStatus() >= 400 || !result.apiOk()) {
        return DeliveryFailureKind.PERMANENT_FAILURE;
    }

    return DeliveryFailureKind.UNKNOWN;
}
```

Đây là khung phân loại đơn giản. Trong ứng dụng thực tế, cần phân biệt response thành công của Web API với Incoming Webhooks, vì webhook không có trường JSON `apiOk`. Với lỗi timeout hoặc lỗi kết nối không có response, tạo kết quả `UNKNOWN` riêng thay vì giả lập một status HTTP. Có thể bổ sung danh sách lỗi tạm thời cụ thể nếu Slack endpoint có hợp đồng riêng.

Không ghi access token, webhook URL hoặc toàn bộ payload vào `errorCode` hay `responseId`. Chỉ lưu mã lỗi đã chuẩn hóa và định danh response an toàn nếu API cung cấp.

## 6. Lên lịch retry theo từng nhóm lỗi

Rate limit và lỗi dịch vụ tạm thời cần lịch retry khác nhau:

| Kết quả | Lịch xử lý |
| --- | --- |
| HTTP 429 / `ratelimited` có `Retry-After` | Dùng `Retry-After` làm thời gian chờ tối thiểu; cộng jitter dương nếu cần |
| HTTP 429 thiếu header | Backoff thận trọng, ghi metric header bị thiếu và kiểm tra proxy/transport |
| HTTP 500/502/503/504 | Exponential backoff với full jitter và mức trần |
| Lỗi mạng trước khi kết nối được | Retry có giới hạn theo backoff; xác định request chưa được gửi nếu client có bằng chứng |
| Timeout sau khi body đã gửi | Đánh dấu `UNKNOWN` nếu không xác định được Slack đã xử lý hay chưa; xét duplicate trước khi retry |
| Lỗi token/scope/channel/payload | Không retry cùng request; sửa cấu hình hoặc dữ liệu trước |

Ví dụ exponential backoff với full jitter cho lỗi dịch vụ:

\[
cap_n = \min(maxDelay, baseDelay \times 2^{n-1})
\]

\[
delay_n = random(0, cap_n)
\]

Nếu một request bị rate limit, `Retry-After` là thời gian chờ tối thiểu và được ưu tiên hơn công thức backoff. Không cộng hai chính sách theo cách khiến request gửi sớm hơn header. Với 5xx, dùng backoff có giới hạn để giảm tải trong lúc Slack phục hồi.

## 7. Không chặn thread để chờ retry

Không dùng `Thread.sleep()` trong controller, transaction hoặc worker thread đang giữ tài nguyên database để chờ `Retry-After`. Hãy lưu thời điểm thử lại và nhả worker:

```sql
UPDATE notification_job
SET status = 'RETRY_WAIT',
    next_attempt_at = :retry_at,
    last_http_status = :http_status,
    last_error_code = :error_code,
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token;
```

Worker khác chỉ claim lại khi `next_attempt_at <= now()` và lease/state cho phép. Các cập nhật phải kiểm tra claim ID hoặc version để worker cũ không ghi đè trạng thái của worker mới.

Nếu có nhiều worker cùng gửi tới một workspace hoặc channel, lưu cooldown ở nơi dùng chung như database hoặc Redis. Khi một worker nhận 429, các worker khác cùng bucket cũng phải biết thời điểm được phép gửi tiếp; nếu mỗi worker chỉ giữ `Retry-After` trong bộ nhớ riêng, các replica còn lại có thể tiếp tục gửi và kéo dài rate limit.

## 8. Dùng cooldown chung và điều tiết chủ động

Retry xử lý sau khi Slack đã từ chối request. Để giảm số lần nhận 429, nên kết hợp throttling chủ động trước khi gửi.

Một bucket có thể lưu:

| Trường | Mục đích |
| --- | --- |
| `bucket_key` | Workspace + API method + channel hoặc phạm vi giới hạn phù hợp |
| `not_before` | Thời điểm sớm nhất được phép gửi tiếp sau 429 |
| `tokens` / `last_refill_at` | Trạng thái token bucket nếu dùng rate limiter chủ động |
| `updated_at` | Thời điểm cooldown được cập nhật |

Khi nhận 429, cập nhật `not_before = max(not_before, now + retryAfter)` một cách atomic. Mọi worker kiểm tra cooldown trước khi claim hoặc gửi request thuộc bucket. Khi `not_before` còn ở tương lai, worker để job chờ thay vì gửi rồi tiếp tục nhận 429.

Rate limiter chủ động có thể dùng token bucket hoặc leaky bucket. Token bucket cho phép burst nhỏ trong giới hạn dung lượng; leaky bucket phát request với tốc độ ổn định. Cần chọn cấu hình dựa trên hành vi API và SLA của thông báo. Không xem bộ điều tiết phía ứng dụng là bản sao chính xác của giới hạn Slack; response 429 vẫn là nguồn tín hiệu cần tuân thủ.

Với cảnh báo `CRITICAL`, có thể ưu tiên job trong hàng đợi nhưng không được bỏ qua `Retry-After` của bucket bị giới hạn. Ưu tiên ảnh hưởng thứ tự job; nó không cấp quyền vượt qua rate limit.

## 9. Xử lý lỗi dịch vụ tạm thời và circuit breaker

Khi Slack trả HTTP 5xx, có thể thử lại sau một khoảng chờ tăng dần. Tuy nhiên, nếu toàn bộ request đều lỗi, tiếp tục gửi từ mọi worker sẽ tăng tải lên một dependency đang suy giảm.

Circuit breaker có thể bổ sung ba trạng thái:

- `CLOSED`: request được phép đi qua; theo dõi tỷ lệ lỗi.
- `OPEN`: tạm ngừng gọi Slack trong một khoảng thời gian và đưa job vào retry queue.
- `HALF_OPEN`: cho một số request thử nghiệm; nếu thành công thì đóng circuit, nếu thất bại thì mở lại.

Circuit breaker và rate limiter giải quyết hai vấn đề khác nhau. Rate limiter kiểm soát tốc độ request; circuit breaker giảm request khi dependency có dấu hiệu lỗi liên tục. Với 429, cập nhật cooldown theo `Retry-After`; không chỉ dựa vào circuit breaker. Với 5xx liên tiếp, circuit breaker có thể ngăn retry storm trong khi backoff tiếp tục quản lý từng job.

Không mở circuit cho lỗi cấu hình vĩnh viễn như `missing_scope` rồi tự động thử lại sau vài giây. Hãy đánh dấu lỗi cấu hình, thông báo đội vận hành và chỉ khôi phục sau khi token, scope hoặc route đã được sửa.

## 10. Timeout và khả năng gửi trùng

HTTP 429 là phản hồi rõ ràng rằng request bị rate limit. Ngược lại, timeout có thể xảy ra sau khi Slack đã nhận và xử lý request nhưng response không về được ứng dụng.

Đối với `chat.postMessage`, retry một request timeout có thể tạo message thứ hai. Slack không tự loại trùng chỉ vì payload chứa `eventId` do ứng dụng đặt. Vì vậy:

- Lưu `eventId` ổn định cho mỗi notification job.
- Lưu attempt, thời điểm gửi, channel và `ts` khi nhận được response thành công.
- Khi timeout sau khi gửi, đánh dấu `UNKNOWN` và đối soát theo chính sách trước khi retry nếu duplicate gây hậu quả lớn.
- Nếu chấp nhận retry, đưa event ID hoặc mã incident vào nội dung để nhận diện bản gửi lặp.
- Với `chat.update` cùng message gốc, retry snapshot mới nhất; không gửi lại snapshot cũ nếu đã có version mới hơn.

Transactional outbox bảo đảm ý định gửi còn tồn tại sau process restart, nhưng không cung cấp exactly-once delivery giữa database và Slack. Cần thiết kế chấp nhận at-least-once attempt hoặc có bước đối soát khi kết quả chưa xác định.

## 11. Ví dụ adapter đọc status, body và `Retry-After` bằng Spring WebClient

`exchangeToMono` cho phép adapter đọc response headers và body trước khi phân loại. Ví dụ sau minh họa cách lấy status, body và header từ Slack Web API:

```java
record SlackHttpResponse(
    int status,
    String body,
    String retryAfter
) {}

Mono<SlackHttpResponse> postMessage(String botToken, String payloadJson) {
    return webClient.post()
        .uri("https://slack.com/api/chat.postMessage")
        .headers(headers -> headers.setBearerAuth(botToken))
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(payloadJson)
        .exchangeToMono(response -> response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .map(body -> new SlackHttpResponse(
                response.statusCode().value(),
                body,
                response.headers().asHttpHeaders()
                    .getFirst(HttpHeaders.RETRY_AFTER)
            ))
        );
}
```

Sau khi nhận response, parse JSON Web API để lấy `ok` và `error`, nhưng vẫn giữ HTTP status và `Retry-After`. Nếu gọi Incoming Webhooks, dùng URL webhook làm đích POST và đọc body văn bản; không dùng logic parse JSON Web API.

Trong code production, cấu hình connection timeout, response timeout, connection pool và giới hạn kích thước body. Không ghi `botToken`, Authorization header hoặc webhook URL vào log. Nếu dùng Slack Java SDK thay cho WebClient trực tiếp, hãy bảo đảm lớp adapter vẫn lấy được header rate limit từ HTTP response bằng API/transport tương thích với phiên bản SDK.

## 12. Ví dụ quyết định lịch retry trong worker

Tầng gửi có thể chuyển kết quả thành lịch retry mà không chặn thread:

```java
void handleRateLimit(
    NotificationJob job,
    Duration retryAfter,
    Instant now
) {
    Duration positiveJitter = Duration.ofMillis(
        ThreadLocalRandom.current().nextLong(0, 1001)
    );

    Instant retryAt = now.plus(retryAfter).plus(positiveJitter);

    if (!retryAt.plus(job.requestTimeout()).isBefore(job.deadlineAt())) {
        repository.markExpiredIfOwned(job, "RATE_LIMIT_DEADLINE_EXCEEDED");
        return;
    }

    repository.scheduleRetryIfOwned(
        job,
        retryAt,
        429,
        "ratelimited"
    );
    cooldownStore.extend(job.rateLimitBucket(), retryAt);
}
```

Ví dụ giả định `retryAfter` đã được parse và xác thực từ header, `cooldownStore.extend` cập nhật `not_before` theo phép lấy max một cách atomic, và repository kiểm tra lease owner/fencing token. Trong code thật, cần kiểm tra overflow, deadline và trường hợp thiếu header. Nếu job hết hạn trước thời điểm Slack cho phép retry, chuyển sang `EXPIRED` hoặc quy trình xử lý thủ công; không gửi sớm hơn.

## 13. Kiểm thử HTTP 429 và lỗi dịch vụ

Kiểm thử nên mô phỏng cả status, body và header, không chỉ kiểm tra một mã lỗi:

| Tình huống | Response giả lập | Kết quả mong đợi |
| --- | --- | --- |
| Rate limit Web API | HTTP `429`, `Retry-After: 30`, JSON `error: ratelimited` | Ghi cooldown ít nhất 30 giây; job chuyển `RETRY_WAIT` |
| Rate limit webhook | HTTP `429`, body văn bản lỗi | Không parse như JSON; áp dụng `Retry-After` nếu có |
| Header bị thiếu | HTTP `429`, không có `Retry-After` | Dùng fallback backoff thận trọng và ghi metric |
| Header không hợp lệ | HTTP `429`, `Retry-After` không parse được | Không retry ngay; ghi bất thường và dùng fallback an toàn |
| Slack service error | HTTP `503` | Backoff có jitter và giới hạn số lần thử |
| Gateway timeout | HTTP `504` hoặc client timeout | Xử lý như lỗi tạm thời/kết quả chưa xác định tùy bằng chứng request |
| Token bị thu hồi | Web API `ok: false`, `error: invalid_auth` hoặc `token_revoked` | Không retry liên tục; báo lỗi cấu hình |
| Thiếu scope | `missing_scope` | Không retry cho tới khi cấp quyền đúng |
| Channel sai | `channel_not_found` hoặc `not_in_channel` | Sửa route/membership |
| Nhiều worker cùng bucket | Một worker nhận 429 | Worker khác cùng bucket tôn trọng cooldown dùng chung |
| Timeout sau `chat.postMessage` | Không nhận response | Đánh dấu `UNKNOWN`, kiểm tra nguy cơ duplicate |

Trong unit test, dùng `Clock` cố định để kiểm tra `retryAt`, deadline và jitter có thể điều khiển. Trong integration test, dùng mock HTTP server để trả 429/5xx và xác nhận WebClient đọc đúng `Retry-After`. Dùng database thật hoặc Testcontainers để kiểm tra cooldown atomic, lease và cập nhật retry của nhiều worker. Không cần gửi request liên tục tới workspace production để kiểm thử rate limit.

## 14. Metrics và vận hành

Theo dõi các chỉ số sau theo workspace, API method và channel:

- Số response HTTP 429 và số body error `ratelimited`.
- Phân bố giá trị `Retry-After` và thời gian cooldown còn lại.
- Số request bị hoãn bởi limiter chủ động trước khi gọi Slack.
- Số response 5xx theo status và API method.
- Số job `RETRY_WAIT`, `UNKNOWN`, `EXPIRED` và `DEAD`.
- Số lần circuit breaker chuyển `OPEN`/`HALF_OPEN`.
- Độ trễ từ lúc tạo notification tới lúc Slack chấp nhận.
- Số timeout có nguy cơ tạo duplicate và số lần cần đối soát.

Log nên chứa `eventId`, `workspaceId`, `apiMethod`, `channelId` nếu có, HTTP status, error code, `Retry-After`, attempt và `nextAttemptAt`. Không ghi bot token, webhook URL hoặc nội dung nhạy cảm. Nếu một workspace liên tục bị 429, kiểm tra burst, số worker đồng thời, grouping/digest và bucket key trước khi tăng số worker.

## 15. Nguyên tắc áp dụng

- Xem HTTP 429 và `ratelimited` là tín hiệu rate limit; phân biệt với lỗi dịch vụ 5xx.
- Đọc và tuân thủ `Retry-After`; chỉ cộng jitter dương, không gửi sớm hơn thời điểm Slack cho phép.
- Điều tiết theo phạm vi phù hợp như workspace, API method và channel; chia trạng thái giữa các replica.
- Dùng exponential backoff và jitter cho lỗi dịch vụ tạm thời.
- Không retry lỗi token, scope, route hoặc payload chưa được sửa.
- Lên lịch retry qua queue/outbox; không giữ thread hoặc database lock trong lúc chờ.
- Kết hợp cooldown chung, token bucket/leaky bucket và circuit breaker theo đúng vai trò.
- Xử lý timeout như kết quả có thể chưa xác định; cân nhắc duplicate của `chat.postMessage`.
- Theo dõi 429, 5xx, cooldown, backlog và deadline bằng metrics có thể hành động.

`ratelimited` và HTTP 429 yêu cầu ứng dụng giảm tốc độ, đọc `Retry-After` và điều phối cooldown cho đúng phạm vi. Lỗi dịch vụ tạm thời cần backoff có giới hạn để tránh tạo thêm tải. Khi kết hợp điều tiết chủ động, retry bất đồng bộ và theo dõi kết quả chưa xác định, ứng dụng Java/Spring có thể phục hồi tốt hơn trước rate limit và sự cố Slack mà không làm channel nhận thông báo trùng hoặc dồn dập.
