# Giả lập mất phản hồi sau khi máy chủ tiếp nhận để kiểm tra khả năng gửi lặp

Khi ứng dụng Java/Spring gửi Slack message, có thể xảy ra tình huống Slack đã nhận và tạo message nhưng response không tới được ứng dụng. Ví dụ, Slack xử lý `chat.postMessage`, sau đó kết nối TCP bị ngắt trước khi client đọc được JSON `ok: true`. Ở phía ứng dụng, request chỉ có vẻ như timeout hoặc lỗi kết nối; ứng dụng không biết message đã xuất hiện trong channel hay chưa.

Nếu retry vô điều kiện, cùng một notification có thể được đăng hai lần. Đây là một trong những tình huống quan trọng nhất cần mô phỏng khi kiểm thử delivery reliability: **server đã commit side effect, client mất response**. Bài này hướng dẫn dựng HTTP test server ghi nhận request như đã được Slack chấp nhận rồi chủ động đóng socket, đo số message thực sự được tiếp nhận, kiểm tra retry policy và xác nhận cách ứng dụng xử lý trạng thái `UNKNOWN`.

## 1. Hiểu ranh giới lỗi: request đã được nhận nhưng response bị mất

Một lần gửi Slack Web API có thể diễn ra theo trình tự:

1. Worker lấy notification job và gửi HTTP POST tới `chat.postMessage`.
2. Slack nhận request, xác thực token, kiểm tra payload và tạo message trong channel.
3. Slack tạo response JSON chứa `ok: true`, `channel` và `ts`.
4. Kết nối mạng bị đóng hoặc response bị mất trước khi ứng dụng nhận đủ dữ liệu.
5. HTTP client ném timeout/connection exception dù side effect trên Slack đã xảy ra.
6. Retry worker gửi lại request và Slack có thể tạo message thứ hai.

```mermaid
sequenceDiagram
    participant W as Java worker
    participant S as Slack/API test server
    participant C as Channel/message store
    W->>S: POST chat.postMessage (eventId=evt-42)
    S->>C: Tạo message
    C-->>S: Đã ghi nhận message
    S--xW: Response bị mất / socket bị đóng
    W->>W: Kết quả UNKNOWN
    Note over W,S: Nếu retry mù quáng:
    W->>S: POST lại eventId=evt-42
    S->>C: Có thể tạo message thứ hai
    C-->>S: Message duplicate
    S-->>W: ok=true
```

Điểm quan trọng là client không thể suy ra “Slack chưa nhận request” chỉ từ việc không nhận được response. Lỗi kết nối trước khi gửi request và lỗi sau khi server đã nhận body có ý nghĩa khác nhau, dù một số HTTP client biểu diễn chúng bằng exception tương tự.

Với `SUPPORT_NOTIFICATION_SLACK`, kiểm thử cần phân biệt ít nhất ba số liệu:

- **Attempt count:** số lần ứng dụng gửi request.
- **Accepted count:** số side effect mà server test ghi nhận đã tiếp nhận.
- **Confirmed count:** số lần ứng dụng nhận response thành công và ghi nhận `SENT`.

Trong kịch bản mất response sau khi server tiếp nhận, `accepted count` có thể bằng 1 trong khi `confirmed count` bằng 0. Sự chênh lệch này là bằng chứng trạng thái giao hàng chưa xác định.

## 2. Vì sao mock response 500 đơn thuần chưa đủ?

Một test chỉ trả HTTP `500` thường mô phỏng server trả lỗi rõ ràng. Nó không nhất thiết chứng minh side effect đã được commit trước khi lỗi xảy ra. Nếu test server không ghi nhận message trước khi trả lỗi, test có thể bỏ sót nguy cơ duplicate.

Test cần có một điểm commit giả lập:

1. Đọc đầy đủ request body.
2. Ghi notification vào một message ledger trong test fixture, đại diện cho việc Slack đã tạo message.
3. Sau khi ghi ledger, đóng socket mà không gửi HTTP response.
4. Để HTTP client quan sát lỗi kết nối hoặc timeout.
5. Kiểm tra ledger vẫn có message dù client không nhận được response.

Thứ tự này rất quan trọng. Nếu socket bị đóng trước khi fixture ghi ledger, test chỉ mô phỏng request chưa được tiếp nhận. Nếu trả HTTP 500 sau khi ghi ledger, client nhận được response rõ ràng và có thể phân loại khác với trường hợp không có response.

## 3. Mô hình test server và message ledger

Có thể dùng OkHttp `MockWebServer` làm HTTP server giả. Một `Dispatcher` đọc request, lưu payload vào ledger rồi trả về `SocketPolicy.DISCONNECT_AFTER_REQUEST`. Chính sách này đóng kết nối sau khi request đã được đọc, trước khi response được ghi cho client.

Trong test, ledger đại diện cho nơi Slack lưu message. Nó không phải database thật của Slack; nó là điểm commit có thể quan sát để tái tạo lỗi xảy ra sau khi server nhận request.

Ví dụ Gradle:

```kotlin
dependencies {
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

Hãy quản lý version MockWebServer đồng bộ với OkHttp version mà dự án đang sử dụng; nếu dự án dùng version catalog hoặc dependency platform, khai báo qua catalog thay vì hard-code nhiều nơi.

Một bản ghi message được chấp nhận trong fixture:

```java
record AcceptedSlackMessage(
    String channel,
    String eventId,
    String payload
) {}
```

`eventId` là mã tham chiếu nghiệp vụ ổn định do test tạo. Nó giúp nhận diện hai message có cùng ý định gửi; không giả định Slack tự deduplicate dựa trên field này.

## 4. Dựng server nhận request rồi đóng kết nối

Dispatcher sau đây mô phỏng Slack đã tiếp nhận `chat.postMessage`. Nó ghi request vào ledger trước khi trả response có socket policy đóng kết nối:

```java
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

final class AcceptThenDropDispatcher extends Dispatcher {
    private final List<AcceptedSlackMessage> accepted =
        new CopyOnWriteArrayList<>();

    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if (!"POST".equals(request.getMethod())
            || request.getPath() == null
            || !request.getPath().startsWith("/api/chat.postMessage")) {
            return new MockResponse().setResponseCode(404);
        }

        String payload = request.getBody().readUtf8();
        String channel = readJsonField(payload, "channel");
        String eventId = readEventId(payload);

        // Điểm commit giả lập: server đã tạo message trước khi mất response.
        accepted.add(new AcceptedSlackMessage(channel, eventId, payload));

        // Đóng socket sau khi request đã được dispatch, không gửi response về client.
        return new MockResponse()
            .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST);
    }

    List<AcceptedSlackMessage> acceptedMessages() {
        return List.copyOf(accepted);
    }

    private String readJsonField(String json, String field) {
        try {
            return new com.fasterxml.jackson.databind.ObjectMapper()
                .readTree(json).path(field).asText();
        } catch (Exception exception) {
            throw new IllegalArgumentException("Invalid test payload", exception);
        }
    }

    private String readEventId(String json) {
        try {
            return new com.fasterxml.jackson.databind.ObjectMapper()
                .readTree(json)
                .path("metadata")
                .path("event_payload")
                .path("event_id")
                .asText();
        } catch (Exception exception) {
            throw new IllegalArgumentException("Invalid test payload", exception);
        }
    }
}
```

Đoạn code là fixture minh họa. Trong test thực tế, nên inject một `ObjectMapper` dùng chung thay vì tạo mapper cho từng request, và có thể parse payload thành DTO. Ví dụ dùng trường `metadata.event_payload.event_id` để lưu correlation reference theo cấu trúc message metadata của Slack; nếu ứng dụng không dùng message metadata, có thể trích reference từ nội dung test. Mục tiêu của fixture là ghi nhận side effect trước khi đóng socket.

## 5. Trỏ Slack HTTP adapter tới test server

Không để test gọi workspace Slack thật. Adapter cần cho phép cấu hình base URL trong test để gửi request tới `MockWebServer`.

Ví dụ client tối giản dùng Spring `WebClient`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

final class SlackHttpTestClient {
    private final WebClient webClient;
    private final String botToken;

    SlackHttpTestClient(String baseUrl, String botToken) {
        this.webClient = WebClient.builder()
            .baseUrl(baseUrl)
            .build();
        this.botToken = botToken;
    }

    Mono<String> postMessage(String payloadJson) {
        return webClient.post()
            .uri("/api/chat.postMessage")
            .headers(headers -> headers.setBearerAuth(botToken))
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payloadJson)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

Trong production, Slack Web API base URL là `https://slack.com/api`; test thay base URL bằng `server.url("/").toString()`. Nếu dùng Slack Java SDK `MethodsClient`, hãy đặt một HTTP transport có thể cấu hình endpoint trong test hoặc bọc SDK bằng adapter interface để test service delivery mà không thay đổi business code.

Không ghi `botToken` thật trong test. Dùng chuỗi giả như `xoxb-test-token`; test server không xác minh token vì mục tiêu của bài là kiểm tra ranh giới response loss, không phải kiểm thử OAuth.

## 6. Kiểm tra server đã nhận message dù client thấy lỗi

Test đầu tiên chứng minh kịch bản cốt lõi: request được ghi vào ledger, nhưng client không nhận được response thành công.

```java
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

class SlackResponseLossTest {
    @Test
    void serverAcceptsMessageButClientLosesResponse() throws Exception {
        MockWebServer server = new MockWebServer();
        AcceptThenDropDispatcher dispatcher = new AcceptThenDropDispatcher();
        server.setDispatcher(dispatcher);
        server.start();

        try {
            SlackHttpTestClient client = new SlackHttpTestClient(
                server.url("/").toString(),
                "xoxb-test-token"
            );

            String payload = """
                {"channel":"C_TEST","text":"Disk pressure","metadata":{"event_type":"support_notification","event_payload":{"event_id":"evt-42"}}}
                """;

            assertThrows(RuntimeException.class,
                () -> client.postMessage(payload).block(Duration.ofSeconds(3)));

            assertEquals(1, dispatcher.acceptedMessages().size());
            assertEquals("evt-42", dispatcher.acceptedMessages().get(0).eventId());
        } finally {
            server.shutdown();
        }
    }
}
```

Kiểu exception cụ thể tùy HTTP connector và phiên bản Spring/Reactor; test chỉ khẳng định client không nhận được response thành công. Không bắt buộc phải kiểm tra một exception class duy nhất nếu transport có thể wrap lỗi socket theo nhiều kiểu.

Kết quả mong đợi:

- Client nhận lỗi kết nối/response bị đóng.
- Ledger của test server có một message `evt-42`.
- Ứng dụng không được tự kết luận rằng Slack chưa tạo message.

Đây là test quan trọng hơn việc chỉ mock `WebClient` ném exception, vì nó chứng minh side effect đã xảy ra trước khi response bị mất.

## 7. Chứng minh retry mù quáng tạo duplicate

Tiếp theo, thử gửi lại cùng payload khi lần đầu kết thúc bằng lỗi không có response. Vì fixture ghi mỗi request thành một message, hai lần POST tạo hai bản ghi:

```java
@Test
void blindRetryCanCreateDuplicateMessage() throws Exception {
    MockWebServer server = new MockWebServer();
    AcceptThenDropDispatcher dispatcher = new AcceptThenDropDispatcher();
    server.setDispatcher(dispatcher);
    server.start();

    try {
        SlackHttpTestClient client = new SlackHttpTestClient(
            server.url("/").toString(), "xoxb-test-token");
        String payload = """
            {"channel":"C_TEST","text":"Disk pressure","metadata":{"event_type":"support_notification","event_payload":{"event_id":"evt-42"}}}
            """;

        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                client.postMessage(payload).block(Duration.ofSeconds(3));
            } catch (RuntimeException expectedForThisFixture) {
                // Fixture luôn đóng socket sau khi đã ghi nhận message.
            }
        }

        assertEquals(2, dispatcher.acceptedMessages().size());
        assertTrue(dispatcher.acceptedMessages().stream()
            .allMatch(message -> "evt-42".equals(message.eventId())));
    } finally {
        server.shutdown();
    }
}
```

Test này cố ý mô phỏng retry không an toàn. Hai request có cùng `eventId`, nhưng fixture vẫn ghi hai message vì server không có cơ chế deduplication. Đây là kết quả cần thấy: một mã event ổn định trong payload giúp con người và hệ thống đối soát nhận diện duplicate, nhưng tự nó không làm Slack chỉ tạo một message.

Trong test thực tế, không nuốt mọi `RuntimeException` một cách rộng rãi nếu test cần phát hiện lỗi ngoài dự kiến. Hãy lọc exception transport mà adapter của dự án chuẩn hóa thành `DeliveryOutcome.UNKNOWN`; để các lỗi lập trình hoặc lỗi payload làm test thất bại.

## 8. Mô phỏng response bị trì hoãn vượt quá read timeout

Không phải response loss nào cũng là socket reset. Một tình huống khác là server đã ghi message nhưng giữ response lâu hơn timeout của client. Khi đó client hết thời gian chờ trong khi server có thể vẫn tiếp tục và cuối cùng ghi response.

Với `MockWebServer`, có thể đặt delay cho header hoặc body. Dispatcher vẫn ghi ledger trước khi trả `MockResponse`:

```java
return new MockResponse()
    .setHeadersDelay(5, TimeUnit.SECONDS)
    .setResponseCode(200)
    .setHeader("Content-Type", "application/json")
    .setBody("{\"ok\":true,\"channel\":\"C_TEST\",\"ts\":\"1700000000.000001\"}");
```

Đặt response timeout của WebClient ngắn hơn 5 giây trong test. Khi client timeout, kiểm tra ledger đã có message. Nếu test client tự hủy request khi timeout, fixture vẫn cần giữ bản ghi đã commit trước khi delay response. Điều này mô phỏng trường hợp server tiếp nhận xong nhưng phản hồi chậm hơn deadline của ứng dụng.

Nên có hai test riêng:

- **Socket reset sau khi accept:** server đóng kết nối ngay sau điểm commit.
- **Response chậm sau khi accept:** server giữ response quá read timeout.

Hai trường hợp đều tạo kết quả chưa xác định ở client, nhưng giúp phát hiện khác biệt trong cách HTTP connector xử lý connection close và timeout.

## 9. Phân loại lỗi trước khi quyết định retry

Không phải mọi exception đều có nghĩa Slack chưa nhận message. Sender nên trả một kết quả nội bộ thể hiện điều ứng dụng thực sự biết:

| Kết quả | Bằng chứng | Hướng xử lý |
| --- | --- | --- |
| `CONFIRMED_SENT` | Nhận response hợp lệ, Web API `ok: true` và có `channel`/`ts` cần thiết | Lưu `SENT`, lưu message ID |
| `REJECTED_RATE_LIMIT` | Nhận HTTP 429 và mã `ratelimited`/`Retry-After` | Lên lịch retry sau thời điểm Slack yêu cầu |
| `REJECTED_PERMANENT` | Nhận lỗi xác thực, scope, channel hoặc payload rõ ràng | Dừng retry và sửa nguyên nhân |
| `NOT_SENT` | Có bằng chứng request chưa rời client hoặc chưa tới server | Có thể retry theo policy |
| `UNKNOWN` | Request có thể đã tới server nhưng response không được nhận đầy đủ | Đối soát hoặc áp dụng chính sách duplicate có chủ đích |

HTTP client đôi khi không cho biết chính xác bao nhiêu bytes đã được gửi hoặc server đã xử lý tới bước nào. Nếu không thể chứng minh request chưa được tiếp nhận, hãy phân loại thận trọng thành `UNKNOWN`. Không biến mọi `WebClientRequestException`, timeout hoặc connection reset thành `NOT_SENT`.

Với HTTP 429, ứng dụng nhận được response rate limit rõ ràng và phải tuân thủ `Retry-After`. Với timeout sau khi gửi `chat.postMessage`, không có response xác nhận nên không thể suy ra kết quả chỉ từ exception.

Ranh giới lỗi tương tự cũng tồn tại với Incoming Webhooks. Webhook có thể đã đăng message và chuẩn bị trả HTTP `200` cùng body `ok`, nhưng kết nối bị ngắt trước khi ứng dụng đọc được response. Retry cùng webhook request có thể đăng thêm message. Webhook thường không trả `channel` và `ts` như `chat.postMessage`, nên ứng dụng có ít thông tin hơn để đối soát tự động. Hãy kiểm thử cả hai adapter nếu sản phẩm hỗ trợ cả Web API và Incoming Webhooks.

Với `chat.update`, nếu ứng dụng đã biết `channel` và `ts`, gửi lại cùng snapshot cập nhật thường không tạo message mới như `chat.postMessage`, nhưng publisher vẫn phải tuần tự hóa theo message key để snapshot cũ không ghi đè trạng thái mới. Đừng áp dụng cùng một retry policy cho `postMessage`, Incoming Webhook và `update` mà không xét side effect của từng API.

## 10. Lưu trạng thái `UNKNOWN` trong notification job

State machine gửi message nên biểu diễn được kết quả chưa xác định:

```text
QUEUED -> SENDING -> SENT
                  -> RETRY_WAIT
                  -> FAILED
                  -> UNKNOWN -> RECONCILING
                            -> SENT
                            -> RETRY_WAIT
                            -> MANUAL_REVIEW
```

Ý nghĩa:

- `QUEUED`: notification đang chờ worker.
- `SENDING`: worker đã claim và bắt đầu gửi.
- `SENT`: Slack trả xác nhận thành công và ứng dụng đã lưu kết quả.
- `RETRY_WAIT`: có lỗi đã phân loại là retry an toàn hoặc đã có chỉ dẫn retry.
- `FAILED`: lỗi vĩnh viễn hoặc hết retry budget.
- `UNKNOWN`: request có thể đã tạo side effect nhưng ứng dụng chưa có response xác nhận.
- `RECONCILING`: đang đối soát message hoặc kiểm tra bằng chứng delivery.
- `MANUAL_REVIEW`: không đủ bằng chứng để tự quyết định mà không có nguy cơ duplicate.

Không chuyển `UNKNOWN` thẳng về `QUEUED` chỉ vì lease worker hết hạn. Worker mới cần biết worker cũ có thể đã gửi request trước khi process dừng. Lease hết hạn cho phép tiếp quản job, nhưng không chứng minh side effect chưa xảy ra.

Ví dụ bảng lưu attempt:

```sql
CREATE TABLE notification_delivery_attempt (
    id UUID PRIMARY KEY,
    notification_id UUID NOT NULL,
    attempt_number INTEGER NOT NULL,
    request_started_at TIMESTAMPTZ NOT NULL,
    request_finished_at TIMESTAMPTZ,
    outcome VARCHAR(32) NOT NULL,
    http_status INTEGER,
    error_code VARCHAR(120),
    slack_channel_id VARCHAR(80),
    slack_message_ts VARCHAR(40),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (notification_id, attempt_number)
);
```

Lưu attempt riêng giúp điều tra lịch sử gửi và không ghi đè thông tin lỗi cũ bằng lần thử mới. Không lưu bot token, Authorization header hoặc toàn bộ payload nhạy cảm.

## 11. Kiểm thử chính sách không retry mù quáng

Với một notification đã rơi vào `UNKNOWN`, policy có thể chọn đối soát hoặc chuyển người vận hành xác nhận trước khi gửi lại. Test cần xác nhận sender không tự động gửi request thứ hai chỉ vì nhận exception:

```java
@Test
void ambiguousResponseMovesJobToUnknownWithoutBlindRetry() throws Exception {
    MockWebServer server = new MockWebServer();
    AcceptThenDropDispatcher dispatcher = new AcceptThenDropDispatcher();
    server.setDispatcher(dispatcher);
    server.start();

    try {
        SlackHttpTestClient client = new SlackHttpTestClient(
            server.url("/").toString(), "xoxb-test-token");
        FakeNotificationRepository repository = new FakeNotificationRepository();
        SlackNotificationWorker worker = new SlackNotificationWorker(client, repository);

        worker.deliver(job("evt-42", "C_TEST"));

        assertEquals(NotificationStatus.UNKNOWN,
            repository.find("evt-42").orElseThrow().status());
        assertEquals(1, dispatcher.acceptedMessages().size());
        assertEquals(1, repository.attemptCount("evt-42"));
    } finally {
        server.shutdown();
    }
}
```

`SlackNotificationWorker`, `FakeNotificationRepository` và `job(...)` là các abstraction của test suite. Worker phải chuẩn hóa lỗi transport thành `UNKNOWN`, lưu attempt và không lặp lại `chat.postMessage` trong cùng lần xử lý. Nếu hệ thống chọn chính sách at-least-once, hãy viết test riêng thể hiện duplicate là khả năng được chấp nhận và có metric/ID nhận diện.

## 12. Kiểm tra đối soát và retry có kiểm soát

Không phải hệ thống nào cũng có thể xác định tự động một message đã được Slack nhận sau khi mất response. Nếu ứng dụng có một nguồn đối soát đáng tin cậy trong phạm vi API/scopes của mình, worker có thể kiểm tra trước khi quyết định retry. Nếu không có bằng chứng rõ, chuyển `MANUAL_REVIEW` hoặc áp dụng chính sách at-least-once đã được nghiệp vụ chấp nhận.

Đối soát có thể dùng các tín hiệu:

- Mã tham chiếu ổn định `eventId` được đưa vào nội dung hoặc metadata message để người vận hành nhận diện.
- `channelId` và khoảng thời gian gửi để tìm message ứng viên nếu app có quyền đọc lịch sử channel.
- Event/response log nội bộ từ Slack nếu kiến trúc đã đăng ký nguồn xác nhận phù hợp.
- Trạng thái incident hoặc thread đã biết nếu message là cập nhật vào một message gốc có `ts`.

Các tín hiệu này không phải lúc nào cũng đủ để chứng minh duy nhất message nào thuộc attempt. Ví dụ, tìm thấy text giống nhau trong channel không chắc là message của lần gửi vừa timeout. Cần correlation ID ổn định và quy tắc đối soát rõ ràng.

Nếu quyết định retry sau đối soát, hãy lưu lý do và bằng chứng. Nếu không tìm thấy message, vẫn có thể còn eventual consistency hoặc quyền đọc bị giới hạn; không xem “không tìm thấy” là bằng chứng tuyệt đối rằng Slack chưa tạo message.

## 13. Phân biệt chiến lược at-least-once và at-most-once

Khi không có idempotency guarantee từ hệ thống nhận, ứng dụng phải chọn trade-off:

| Chiến lược | Cách xử lý `UNKNOWN` | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| At-least-once | Retry sau backoff/đối soát | Giảm nguy cơ mất thông báo | Có thể tạo message trùng |
| At-most-once | Không retry khi không biết kết quả | Giảm nguy cơ duplicate | Có thể message chưa được tạo và cảnh báo bị mất |
| Reconcile-first | Tạm giữ `UNKNOWN`, tìm bằng chứng trước khi retry | Cân bằng hai rủi ro | Phức tạp, có thể cần quyền đọc hoặc người vận hành |

Không có lựa chọn nào bảo đảm exactly-once delivery giữa database ứng dụng và Slack nếu hai hệ thống không tham gia cùng một transaction và API nhận không cung cấp idempotency contract đủ mạnh. Transactional outbox bảo đảm ý định gửi được lưu bền vững, nhưng không tự giải quyết trường hợp Slack đã commit còn response bị mất.

Với cảnh báo `CRITICAL`, tổ chức có thể ưu tiên at-least-once vì bỏ sót cảnh báo nguy hiểm hơn một message trùng. Với digest hoặc thông báo thông tin, có thể ưu tiên reconcile-first hoặc at-most-once để tránh nhiễu. Quyết định phải được cấu hình theo severity và loại notification, không ngầm áp dụng một chính sách cho tất cả.

## 14. Dùng message reference để hỗ trợ nhận diện duplicate

Khi gửi message mới bằng `chat.postMessage`, response thành công cung cấp `channel` và `ts`. Nếu response bị mất, ứng dụng không có `ts` để cập nhật message đó. Có thể thêm mã tham chiếu ổn định trong nội dung:

```text
*CRITICAL — payment-api không kết nối được database*
Incident: INC-4821
Notification reference: `evt-42`
Hành động: kiểm tra runbook và xác nhận nhận sự cố.
```

Mã tham chiếu không ngăn Slack tạo duplicate, nhưng giúp người trực nhận ra hai message cùng thuộc một notification. Có thể đặt nó trong Block Kit context hoặc metadata theo API contract đang dùng. Không đưa thông tin bí mật hoặc dữ liệu cá nhân vào reference.

Nếu message đã có `channel` và `ts`, cập nhật cùng message bằng `chat.update` có thể tránh tạo message mới cho mỗi trạng thái. Tuy nhiên, trong lần post đầu tiên bị mất response, `ts` cũng bị mất; không thể giả định luôn có message ID để update. Khi cập nhật message đã biết, tuần tự hóa update theo message key và render snapshot mới nhất để tránh nội dung cũ ghi đè nội dung mới.

Không tuyên bố một field `eventId`, `metadata` hoặc `client_msg_id` tự động cung cấp exactly-once deduplication trừ khi API contract của Slack đang dùng ghi rõ bảo đảm đó. Dùng các trường này để correlation và reconciliation theo tài liệu thực tế, không thay thế trạng thái `UNKNOWN`.

## 15. Kiểm thử process crash sau khi Slack nhận request

Một biến thể khó hơn là worker nhận request thành công ở phía Slack rồi process bị kill trước khi ghi `SENT` vào database. Test cần tái hiện khoảng trống giữa remote side effect và local commit:

1. Worker claim job và ghi attempt `SENDING`.
2. Test server ghi message vào accepted ledger.
3. Fixture chặn worker ngay sau khi server ghi ledger.
4. Test giả lập process/worker dừng trước khi update trạng thái job.
5. Lease hết hạn và worker mới tiếp quản.
6. Worker mới đọc attempt cũ và thấy kết quả chưa xác định.
7. Worker không gửi lại mù quáng; chuyển `UNKNOWN` sang reconcile hoặc manual review theo policy.

Có thể dùng `CountDownLatch` trong fake server/worker để điều khiển chính xác thời điểm dừng. Không dùng `Thread.sleep()` dài để hy vọng race condition xuất hiện; barrier/latch làm test ổn định hơn.

Test cần xác nhận:

- accepted ledger có đúng một message.
- local job không bị đánh dấu `SENT` nếu không nhận response thành công.
- attempt cũ được giữ để điều tra.
- worker mới không tự động tạo attempt gửi thứ hai khi policy yêu cầu reconcile-first.
- nếu policy at-least-once được chọn, attempt thứ hai được ghi riêng và duplicate được đo đếm.

## 16. Các tình huống kiểm thử nên có

| Kịch bản | Hành vi test server | Kết quả mong đợi ở ứng dụng |
| --- | --- | --- |
| Lỗi trước khi server nhận body | Đóng kết nối trước khi dispatch/ghi ledger | `NOT_SENT` nếu transport chứng minh được; retry an toàn |
| Server nhận và commit, rồi reset socket | Ghi ledger, sau đó `DISCONNECT_AFTER_REQUEST` | `UNKNOWN`; không blind retry theo policy reconcile-first |
| Server nhận và commit, response chậm | Ghi ledger, delay headers/body quá read timeout | Client timeout; `UNKNOWN` |
| Server nhận và trả 200 đầy đủ | Ghi ledger, trả JSON `ok: true` | `SENT`, lưu channel/ts |
| Server trả 429 | Không ghi ledger, trả `Retry-After` | `RETRY_WAIT` theo thời gian header |
| Server trả lỗi payload 400 | Không ghi ledger | `FAILED` hoặc sửa payload; không retry cùng request |
| Retry mù quáng sau reset | Mỗi request ghi ledger rồi reset | Hai accepted messages; test chứng minh duplicate |
| Reconcile trước retry | Lần đầu commit nhưng mất response; reconciliation tìm thấy reference | Đánh dấu đã gửi/đã tìm thấy theo bằng chứng, không tạo message mới |
| Không thể reconcile | Lần đầu commit nhưng không có tín hiệu xác định | `MANUAL_REVIEW` hoặc policy at-least-once rõ ràng |
| Worker crash trước khi ghi kết quả | Server đã commit, database còn `SENDING` | Worker mới nhận diện attempt chưa rõ và không gửi lại vô điều kiện |
| Hai worker cùng claim một job | Cùng lúc yêu cầu gửi một notification | Lease/claim đảm bảo chỉ một worker được gửi attempt mới |
| Duplicate job từ outbox | Cùng event được phát lại | Unique event/job key ngăn tạo hai ý định gửi độc lập |

## 17. Đo lường duplicate và kết quả delivery

Trong test fixture, đếm riêng số lần server nhận request và số message duy nhất theo business reference:

```java
long acceptedAttempts = dispatcher.acceptedMessages().size();

long distinctEvents = dispatcher.acceptedMessages().stream()
    .map(AcceptedSlackMessage::eventId)
    .distinct()
    .count();

long duplicateAcceptances = acceptedAttempts - distinctEvents;
```

Nếu cùng event được chấp nhận hai lần, `acceptedAttempts = 2`, `distinctEvents = 1` và `duplicateAcceptances = 1`. Đây là phép đo ở fixture; production cần metric tương đương từ delivery attempt và reconciliation, không thể nhìn thấy trực tiếp database nội bộ của Slack.

Một số metric hữu ích:

- Số attempt gửi theo notification ID/event ID.
- Số response thành công đã xác nhận.
- Số kết quả `UNKNOWN` theo API method và nguyên nhân transport.
- Số duplicate được phát hiện qua correlation reference.
- Số job được reconcile thành `SENT`, retry hoặc chuyển manual review.
- Thời gian từ `UNKNOWN` tới khi được giải quyết.
- Tỷ lệ notification `CRITICAL` ở trạng thái `UNKNOWN` quá SLA.
- Số worker takeover job sau lease expiry khi attempt trước chưa rõ kết quả.

Không dùng event ID hoặc notification ID có cardinality cao làm metric label trực tiếp ở hệ thống metrics phổ thông. Đưa ID vào structured log/trace, còn metric nên nhóm theo severity, API method, outcome và service.

## 18. Nguyên tắc áp dụng

- Mô phỏng đúng thứ tự: server đọc request, ghi side effect, rồi mới đóng socket hoặc trì hoãn response.
- Đếm riêng attempt, accepted side effect và confirmed success.
- Không coi timeout/connection reset là bằng chứng Slack chưa nhận message.
- Dùng `UNKNOWN` khi request có thể đã được tiếp nhận nhưng response không tới client.
- Không tự retry `chat.postMessage` trong trạng thái `UNKNOWN` nếu chưa có policy duplicate rõ ràng.
- Dùng MockWebServer hoặc test server có điểm commit quan sát được; mock exception đơn thuần không chứng minh side effect đã xảy ra.
- Kiểm thử cả socket reset, response delay, HTTP 429, lỗi 4xx/5xx và process crash.
- Dùng event reference ổn định để correlation; không giả định reference tự tạo idempotency phía Slack.
- Chọn at-least-once, at-most-once hoặc reconcile-first theo mức độ nghiêm trọng và tác động của duplicate/mất thông báo.
- Giữ attempt history, outbox và lease state để worker phục hồi không gửi lặp mù quáng.
- Theo dõi `UNKNOWN`, duplicate rate, reconciliation latency và cảnh báo critical chưa được xác nhận.

Test mất response sau khi server tiếp nhận giúp phát hiện một lỗi mà mock HTTP 500 thông thường dễ bỏ qua: side effect đã xảy ra nhưng client không có bằng chứng. Khi test fixture ghi message trước khi ngắt kết nối, nhóm phát triển có thể đo chính xác hậu quả của retry, xác minh trạng thái `UNKNOWN` và chọn chính sách delivery phù hợp cho ứng dụng Java/Spring gửi Slack.
