# Gửi thông báo tác vụ bằng Incoming Webhook từ ứng dụng Java

Trong bài thực hành này, bạn sẽ xây dựng một luồng thông báo cho ứng dụng Java/Spring: khi một tác vụ nền hoàn tất hoặc thất bại, ứng dụng tạo message và gửi tới Slack bằng Incoming Webhook. Bài tập kết hợp cấu hình Slack app, bảo vệ webhook URL, tạo payload JSON, tích hợp Spring, xử lý kết quả gửi và kiểm thử mà không cần gọi workspace production.

Mục tiêu là tạo một thông báo có cấu trúc, dễ đọc và có thể vận hành được. Bạn sẽ phân biệt gửi thành công, bị Slack từ chối, bị rate limit và kết quả không xác định do timeout hoặc mất kết nối. Không giả định rằng mọi lỗi mạng đều có thể retry an toàn: Slack có thể đã nhận message trước khi response bị mất.

## 1. Kết quả cần đạt

Sau bài tập, ứng dụng cần:

- Gửi thông báo khi một job hoàn tất hoặc thất bại.
- Dùng Incoming Webhook đã gắn với channel cấu hình trong Slack app.
- Lưu webhook URL trong environment/secret manager, không hard-code hoặc ghi log.
- Tạo payload JSON có fallback text và Block Kit blocks.
- Hiển thị job name, job ID, môi trường, trạng thái, thời lượng và thông tin lỗi đã rút gọn.
- Dùng plain_text cho dữ liệu do job hoặc người dùng cung cấp.
- Đặt timeout cho HTTP client và phân loại kết quả gửi.
- Tuân thủ Retry-After khi Slack trả HTTP 429.
- Đưa lỗi payload/cấu hình vào trạng thái cần xử lý, không retry vô hạn.
- Đánh dấu UNKNOWN nếu request có thể đã được Slack tiếp nhận nhưng response không tới ứng dụng.
- Có unit test và integration test với HTTP server giả.

Sản phẩm cuối cùng là một module gửi thông báo có thể gọi từ job service, cùng test chứng minh payload và hành vi lỗi.

## 2. Kịch bản nghiệp vụ

Giả sử ứng dụng có tác vụ nền tên là report-export. Khi job chạy xong, người vận hành cần nhận thông báo:

~~~text
Tác vụ hoàn tất
Job: report-export
Job ID: job-8421
Môi trường: staging
Trạng thái: SUCCEEDED
Thời lượng: 18.4 giây
~~~

Nếu job thất bại, message cần có mã lỗi ngắn và link runbook nội bộ nếu link đó được tạo từ cấu hình đáng tin cậy. Không gửi toàn bộ stack trace, secret hoặc dữ liệu đầu vào của job lên Slack.

Trong phạm vi bài tập, Incoming Webhook đã được cấu hình cho một channel đích. Ứng dụng không chọn channel bằng field trong payload; destination được quyết định khi tạo/cài webhook trong Slack app.

## 3. Chuẩn bị Slack app và Incoming Webhook

Thực hiện trên workspace thử nghiệm:

1. Mở Slack API Apps và tạo một Slack app cho môi trường development.
2. Vào phần Incoming Webhooks và bật tính năng này.
3. Chọn Add New Webhook to Workspace.
4. Chọn channel thử nghiệm dành cho thông báo tác vụ.
5. Cho phép cài app và sao chép webhook URL được cấp.
6. Đưa URL vào secret manager hoặc biến môi trường của ứng dụng.
7. Gửi thử một payload đơn giản từ môi trường local để xác nhận webhook hoạt động.

Webhook URL là credential bí mật. Người có URL có thể gửi message tới channel đã gắn với webhook. Không đưa URL vào Git, screenshot, ticket, log, exception message hoặc Slack message khác. Nếu URL bị lộ, thu hồi webhook trong Slack app và tạo URL mới.

Không dùng webhook production trong bài thực hành. Tạo một app và channel thử nghiệm riêng để tránh làm nhiễu channel vận hành.

## 4. Tạo project Spring Boot

Tạo ứng dụng Spring Boot 3.2 trở lên với Java 17 trở lên. Bài tập dùng Spring RestClient (Spring Framework 6.1+) để POST JSON tới webhook URL; nếu dự án đang dùng Slack Java SDK hoặc một HTTP client khác, có thể bọc cùng hợp đồng sender sau.

Ví dụ Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

Quản lý phiên bản MockWebServer đồng bộ với OkHttp version của dự án. Nếu dùng Spring Boot dependency management hoặc version catalog, hãy khai báo version tại một nơi duy nhất.

Tạo các package:

~~~text
com.example.supportnotification
  config/
  job/
  slack/
  notification/
~~~

Trong đó:

- config chứa cấu hình webhook và HTTP client.
- job phát sinh sự kiện hoàn tất/thất bại.
- slack tạo payload và gửi HTTP.
- notification điều phối outbox, attempt và kết quả delivery.

## 5. Cấu hình webhook URL bên ngoài source code

Khai báo cấu hình:

~~~yaml
slack:
  webhook:
    url: ${SLACK_WEBHOOK_URL}
    connect-timeout: 3s
    read-timeout: 5s
~~~

Ở máy local, đặt biến môi trường SLACK_WEBHOOK_URL bằng webhook URL của workspace thử nghiệm. Trên production, lấy secret từ secret manager của nền tảng triển khai.

Bind cấu hình bằng record:

~~~java
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.net.URI;
import java.time.Duration;

@Validated
@ConfigurationProperties(prefix = "slack.webhook")
public record SlackWebhookProperties(
    @NotNull URI url,
    @NotNull Duration connectTimeout,
    @NotNull Duration readTimeout
) {}
~~~

Đăng ký properties và HTTP client:

~~~java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import java.net.http.HttpClient;

@Configuration
@EnableConfigurationProperties(SlackWebhookProperties.class)
public class SlackWebhookConfiguration {

    @Bean
    RestClient slackWebhookRestClient(SlackWebhookProperties properties) {
        HttpClient httpClient = HttpClient.newBuilder()
            .connectTimeout(properties.connectTimeout())
            .build();

        JdkClientHttpRequestFactory requestFactory =
            new JdkClientHttpRequestFactory(httpClient);
        requestFactory.setReadTimeout(properties.readTimeout());

        return RestClient.builder()
            .requestFactory(requestFactory)
            .build();
    }
}
~~~

Trong production, kiểm tra URL dùng HTTPS và hostname thuộc domain webhook Slack được phép. Không in properties object ra log vì nó chứa URL bí mật. Với integration test, inject URL của MockWebServer qua test configuration riêng.

## 6. Định nghĩa event của tác vụ

Tạo một event nội bộ thể hiện kết quả job:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record JobFinishedEvent(
    @NotBlank @Size(max = 120) String jobName,
    @NotBlank @Size(max = 120) String jobId,
    @NotBlank @Size(max = 30) String environment,
    @NotBlank @Size(max = 20) String status,
    long durationMillis,
    @Size(max = 1000) String failureSummary
) {}
~~~

Giới hạn độ dài ngay ở biên tiếp nhận event. Không dùng field failureSummary để truyền stack trace đầy đủ. Nếu cần điều tra, message nên có mã lỗi hoặc link tới hệ thống log nội bộ có authentication.

## 7. Tạo payload có Block Kit

Incoming Webhooks nhận JSON message payload. Có thể gửi fallback text cùng Block Kit blocks để message dễ đọc trên desktop và mobile.

Trong bài này:

- Header và nhãn do ứng dụng tạo.
- Các giá trị jobName, jobId, environment và failureSummary được xem là dữ liệu không tin cậy.
- Dùng plain_text cho các trường động để tránh diễn giải Slack mrkdwn hoặc mention markup.
- Fallback text được đặt mrkdwn=false.

Ví dụ factory:

~~~java
import java.util.List;
import java.util.Map;

public class JobSlackPayloadFactory {

    public Map<String, Object> create(JobFinishedEvent event) {
        String statusLabel = "FAILED".equals(event.status())
            ? "Tác vụ thất bại"
            : "Tác vụ hoàn tất";

        String summary = "Job: " + oneLine(event.jobName())
            + " | ID: " + oneLine(event.jobId())
            + " | Status: " + oneLine(event.status());

        List<Map<String, Object>> blocks = List.of(
            Map.of(
                "type", "header",
                "text", Map.of(
                    "type", "plain_text",
                    "text", statusLabel
                )
            ),
            Map.of(
                "type", "section",
                "fields", List.of(
                    plainField("Job", event.jobName()),
                    plainField("Job ID", event.jobId()),
                    plainField("Môi trường", event.environment()),
                    plainField("Trạng thái", event.status()),
                    plainField("Thời lượng", event.durationMillis() + " ms")
                )
            ),
            Map.of(
                "type", "section",
                "text", Map.of(
                    "type", "plain_text",
                    "text", "Chi tiết: " + oneLine(event.failureSummary())
                )
            )
        );

        return Map.of(
            "text", summary,
            "mrkdwn", false,
            "blocks", blocks
        );
    }

    private Map<String, Object> plainField(String label, String value) {
        return Map.of(
            "type", "plain_text",
            "text", label + ": " + oneLine(value)
        );
    }

    private String oneLine(String value) {
        if (value == null || value.isBlank()) {
            return "(không có)";
        }
        String normalized = value
            .replace('\r', ' ')
            .replace('\n', ' ')
            .trim();
        return normalized.length() <= 500
            ? normalized
            : normalized.substring(0, 497) + "...";
    }
}
~~~

Factory trên minh họa payload gọn cho một job. Trong ứng dụng thật, có thể bỏ block Chi tiết khi job thành công và chỉ thêm link runbook từ cấu hình đã xác thực khi job thất bại. Không nhận URL button hoặc mention markup trực tiếp từ JobFinishedEvent.

Kiểm tra giới hạn Block Kit của Slack khi tăng số lượng field hoặc độ dài message. Không nhồi toàn bộ log vào một block; hãy gửi summary và tham chiếu tới log viewer.

## 8. Viết sender cho Incoming Webhook

Incoming Webhook là một HTTP POST tới URL bí mật. Slack thường trả HTTP 200 cùng body plain text ok khi message được chấp nhận. Với lỗi, response có thể là status HTTP khác và một mã text ngắn.

Sender cần phân biệt bốn kết quả:

- SENT: nhận xác nhận HTTP 200 và body ok.
- RETRY_AFTER: Slack trả 429; chờ Retry-After.
- REJECTED: Slack trả lỗi request/cấu hình rõ ràng, không retry nguyên payload.
- UNKNOWN: không nhận được response chắc chắn, ví dụ timeout hoặc socket reset sau khi gửi.

Định nghĩa kết quả:

~~~java
import java.time.Duration;

public record WebhookDeliveryResult(
    State state,
    String errorCode,
    Duration retryAfter
) {
    public enum State {
        SENT,
        RETRY_AFTER,
        REJECTED,
        UNKNOWN
    }

    public static WebhookDeliveryResult sent() {
        return new WebhookDeliveryResult(State.SENT, null, null);
    }

    public static WebhookDeliveryResult retryAfter(Duration delay) {
        return new WebhookDeliveryResult(State.RETRY_AFTER, "rate_limited", delay);
    }

    public static WebhookDeliveryResult rejected(String code) {
        return new WebhookDeliveryResult(State.REJECTED, code, null);
    }

    public static WebhookDeliveryResult unknown(String code) {
        return new WebhookDeliveryResult(State.UNKNOWN, code, null);
    }
}
~~~

Sender:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

@Component
public class SlackIncomingWebhookSender {
    private final RestClient restClient;
    private final SlackWebhookProperties properties;

    public SlackIncomingWebhookSender(
        RestClient slackWebhookRestClient,
        SlackWebhookProperties properties
    ) {
        this.restClient = slackWebhookRestClient;
        this.properties = properties;
    }

    public WebhookDeliveryResult send(Map<String, Object> payload) {
        URI webhookUri = properties.url();

        try {
            return restClient.post()
                .uri(webhookUri)
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    String body = new String(
                        response.getBody().readAllBytes(),
                        StandardCharsets.UTF_8
                    ).trim();

                    if (status == 200 && "ok".equals(body)) {
                        return WebhookDeliveryResult.sent();
                    }

                    if (status == 429) {
                        return WebhookDeliveryResult.retryAfter(
                            parseRetryAfter(response.getHeaders())
                        );
                    }

                    if (status >= 500) {
                        return WebhookDeliveryResult.unknown("slack_server_error");
                    }

                    return WebhookDeliveryResult.rejected(
                        safeErrorCode(body, status)
                    );
                });
        } catch (ResourceAccessException | IOException exception) {
            // Request có thể đã tới Slack; không kết luận chắc chắn là chưa gửi.
            return WebhookDeliveryResult.unknown("transport_error");
        }
    }

    private Duration parseRetryAfter(HttpHeaders headers) {
        String value = headers.getFirst(HttpHeaders.RETRY_AFTER);
        if (value == null) {
            return Duration.ofSeconds(5);
        }
        try {
            long seconds = Long.parseLong(value.trim());
            return Duration.ofSeconds(Math.max(1, Math.min(seconds, 3600)));
        } catch (NumberFormatException exception) {
            return Duration.ofSeconds(5);
        }
    }

    private String safeErrorCode(String body, int status) {
        return switch (body) {
            case "invalid_payload",
                 "no_service",
                 "no_active_hooks",
                 "channel_is_archived",
                 "action_prohibited" -> body;
            default -> "webhook_rejected_http_" + status;
        };
    }
}
~~~

Đây là implementation thực hành. Với HTTP client hoặc Spring version khác, kiểu exception có thể khác; hãy chuẩn hóa lỗi transport ở adapter của dự án. Không ghi body lỗi tùy ý ra log vì response hoặc request context có thể chứa dữ liệu không nên lưu.

Nếu status là 5xx hoặc response bị mất, sender trả UNKNOWN theo hướng thận trọng: webhook có thể đã tạo message trước khi lỗi xảy ra. Không tự động retry ngay trong sender.

## 9. Điều phối gửi sau khi job hoàn tất

Không gọi Slack khi transaction cập nhật trạng thái job vẫn đang mở. Ghi notification intent vào outbox cùng transaction với trạng thái job, sau đó worker gửi bên ngoài transaction.

Luồng đề xuất:

~~~text
Job transaction:
  update job status
  insert notification_outbox row
  commit

Notification worker:
  claim outbox row
  create Block Kit payload
  call Incoming Webhook
  persist delivery result and attempt
~~~

Outbox nên chứa notification ID, job ID, loại sự kiện, payload snapshot hoặc dữ liệu tham chiếu, trạng thái, attempt count và next_attempt_at. Không lưu webhook URL trong outbox; worker lấy secret từ cấu hình/secret manager khi gửi.

Worker chỉ đánh dấu SENT khi nhận xác nhận thành công và đã lưu kết quả. Với RETRY_AFTER, lên lịch lần thử tiếp theo. Với REJECTED, chuyển trạng thái cần sửa payload/cấu hình. Với UNKNOWN, đưa vào luồng đối soát hoặc manual review theo chính sách của hệ thống.

Nếu bài tập hiện tại chưa có outbox, có thể bắt đầu bằng ApplicationEvent được phát sau commit. Tuy nhiên, event trong bộ nhớ có thể mất khi process dừng; phần mở rộng của bài yêu cầu thay bằng outbox bền vững.

## 10. Retry có điều kiện

Không retry tất cả lỗi bằng cùng một quy tắc:

| Kết quả | Hành động |
| --- | --- |
| HTTP 200, body ok | Đánh dấu SENT |
| HTTP 429 | Chờ Retry-After rồi thử lại trong retry budget |
| Lỗi payload 4xx | Đánh dấu REJECTED/DEAD_LETTER, sửa dữ liệu trước khi gửi lại |
| Webhook URL không hợp lệ hoặc đã bị thu hồi | Dừng retry, cập nhật secret/configuration |
| Timeout hoặc connection reset | UNKNOWN; không gửi lại mù quáng |
| HTTP 5xx | UNKNOWN hoặc policy at-least-once được phê duyệt; đánh giá nguy cơ duplicate |

Với 429, có thể dùng backoff có jitter nếu Retry-After không có hoặc không đọc được. Không retry nhanh hơn thời gian Slack chỉ định. Giới hạn số lần thử và đặt deadline cho notification để worker không giữ job vô hạn.

Incoming Webhook URL gắn với channel đã chọn khi cài app. Không đưa channel ID tùy ý vào payload với kỳ vọng chuyển destination. Nếu cần route tới nhiều channel, cấu hình một webhook/target riêng cho từng channel và chọn target key từ routing policy phía server.

## 11. Kiểm thử payload bằng unit test

Kiểm tra factory tạo đúng cấu trúc và giữ user content ở plain_text:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class JobSlackPayloadFactoryTest {
    private final JobSlackPayloadFactory factory = new JobSlackPayloadFactory();
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void createsPlainTextBlocksForJobSuppliedValues() throws Exception {
        JobFinishedEvent event = new JobFinishedEvent(
            "report-export <!here>",
            "job-8421",
            "staging",
            "FAILED",
            18400,
            "File not found: <@U123456>"
        );

        Map<String, Object> payload = factory.create(event);
        String json = mapper.writeValueAsString(payload);

        assertEquals(false, payload.get("mrkdwn"));
        assertTrue(json.contains("plain_text"));
        assertTrue(json.contains("report-export <!here>"));
        assertTrue(json.contains("<@U123456>"));
    }
}
~~~

Test này xác nhận dữ liệu được giữ dưới dạng text trong payload. Để xác minh hành vi Slack, có thể gửi payload thử vào channel sandbox và quan sát rằng chuỗi mention trong plain_text không tạo ping. Không chạy thử mention diện rộng trong channel thật.

## 12. Integration test với MockWebServer

Integration test cần kiểm tra request HTTP thực tế mà sender tạo ra, nhưng không gọi Slack thật.

Ví dụ test server trả success:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.time.Duration;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class SlackIncomingWebhookSenderTest {

    @Test
    void postsJsonAndRecognizesSlackSuccess() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "text/plain")
                .setBody("ok"));
            server.start();

            SlackWebhookProperties properties = new SlackWebhookProperties(
                server.url("/services/test/webhook").uri(),
                Duration.ofSeconds(2),
                Duration.ofSeconds(2)
            );

            RestClient restClient = RestClient.create();
            SlackIncomingWebhookSender sender =
                new SlackIncomingWebhookSender(restClient, properties);

            WebhookDeliveryResult result = sender.send(
                Map.of("text", "Job report-export completed", "mrkdwn", false)
            );

            assertEquals(WebhookDeliveryResult.State.SENT, result.state());

            RecordedRequest request = server.takeRequest();
            assertEquals("POST", request.getMethod());
            assertTrue(request.getHeader("Content-Type").startsWith("application/json"));
            assertTrue(request.getBody().readUtf8().contains("report-export"));
        }
    }
}
~~~

Trong test đầy đủ, hãy tạo RestClient bằng cùng request factory và timeout configuration của ứng dụng. Ví dụ trên tập trung vào payload và response. Nếu dùng constructor nhận properties, test phải inject URL của MockWebServer thay vì secret thật.

Thêm các test case:

| Test case | Mock response | Kết quả mong đợi |
| --- | --- | --- |
| Thành công | 200, body ok | SENT |
| Payload bị từ chối | 400, body invalid_payload | REJECTED |
| Rate limit | 429, Retry-After: 10 | RETRY_AFTER khoảng 10 giây |
| Slack lỗi server | 5xx | UNKNOWN |
| Socket bị đóng sau request | DISCONNECT_AFTER_REQUEST | UNKNOWN |
| Response bị delay vượt read timeout | Header/body delay | UNKNOWN |
| Thiếu webhook URL | Cấu hình không hợp lệ | Ứng dụng fail fast khi khởi động |

Đặc biệt, hãy dùng MockWebServer ghi nhận request trước khi đóng socket để chứng minh server đã nhận payload nhưng client mất response. Kiểm tra sender không tự retry trong cùng lần gọi. Điều này giúp phát hiện nguy cơ tạo message trùng.

## 13. Kiểm tra log và bảo vệ webhook URL

Thực hiện một lần gửi thành công và một lần lỗi, sau đó kiểm tra log:

- Không có webhook URL hoặc path chứa secret.
- Không có Authorization header hoặc secret khác.
- Không log toàn bộ payload nếu payload có dữ liệu khách hàng.
- Log notification ID, job ID, target key, attempt number, outcome và error code đã chuẩn hóa.
- Không log raw response body nếu chưa qua allowlist.

Ví dụ log phù hợp:

~~~text
event=slack_delivery
notification_id=ntf-82
job_id=job-8421
target=ops-staging
attempt=1
outcome=UNKNOWN
error_code=transport_error
~~~

Target là tên cấu hình nội bộ, không phải webhook URL. Khi rotate webhook URL, cập nhật secret manager và triển khai cấu hình mới; không cần ghi secret vào database notification.

## 14. Tiêu chí hoàn thành

Đánh dấu bài tập hoàn thành khi:

- Slack app thử nghiệm đã có Incoming Webhook gắn với channel đích.
- Ứng dụng đọc URL từ SLACK_WEBHOOK_URL.
- Job success/failure tạo được payload Block Kit và gửi thành công.
- Các trường động được render dưới dạng plain_text.
- Sender đặt connect/read timeout và kiểm tra HTTP status cùng response body.
- HTTP 429 được lên lịch lại theo Retry-After.
- Lỗi payload/configuration không retry vô hạn.
- Timeout hoặc socket reset được phân loại UNKNOWN.
- Outbox/attempt history giữ lại trạng thái và số lần gửi.
- Unit test payload và integration test HTTP chạy thành công.
- Log không để lộ webhook URL.

## 15. Bài mở rộng

Sau khi hoàn thành luồng cơ bản, hãy mở rộng:

1. **Nhiều destination:** tạo target key như ops-dev, ops-staging và ops-prod; mỗi key trỏ tới secret riêng. Route được chọn bằng cấu hình phía server.
2. **Thread reply:** lưu channel và timestamp của message gốc nếu đã có; chỉ gửi reply khi có thread reference hợp lệ và API hỗ trợ trường tương ứng.
3. **Outbox worker:** dùng PostgreSQL với claim nguyên tử để nhiều replica không gửi cùng outbox item đồng thời.
4. **Deduplication:** dùng unique notification key để event redelivery không tạo nhiều notification intent.
5. **Failure dashboard:** hiển thị SENT, RETRY_WAIT, REJECTED, UNKNOWN và DLQ theo target.
6. **Secret rotation:** cập nhật webhook URL mà không lưu giá trị secret vào log hoặc audit.
7. **Operational replay:** yêu cầu operator nhập reason, validate payload và ghi audit trước khi replay.

## 16. Câu hỏi tự đánh giá

1. Vì sao webhook URL phải được coi là secret?
2. Incoming Webhook lấy channel đích từ đâu? Vì sao không nên nhận channel tùy ý từ job event?
3. Vì sao Block Kit plain_text phù hợp với job name và error summary do hệ thống ngoài cung cấp?
4. Ứng dụng nên làm gì khi Slack trả HTTP 429 cùng Retry-After?
5. Vì sao timeout sau khi gửi request không chứng minh message chưa được tạo?
6. Trạng thái UNKNOWN khác FAILED như thế nào?
7. Vì sao outbox giúp tránh mất ý định gửi khi ứng dụng restart nhưng không bảo đảm exactly-once delivery?
8. Những trường nào cần ghi vào attempt history để điều tra delivery failure?

## 17. Nguyên tắc cần nhớ

- Incoming Webhook là endpoint gửi message gắn với một Slack app và channel đã cấu hình.
- Giữ webhook URL trong secret manager; không commit, in log hoặc lưu vào outbox.
- Dùng fallback text và Block Kit để thông báo tác vụ dễ đọc.
- Dùng plain_text cho dữ liệu động và giới hạn độ dài summary.
- Gửi Slack ngoài transaction nghiệp vụ; dùng outbox nếu cần độ bền khi restart.
- Chỉ đánh dấu SENT khi nhận xác nhận thành công.
- Tuân thủ Retry-After khi nhận 429.
- Phân biệt lỗi bị từ chối với kết quả UNKNOWN do response mất.
- Không retry mù quáng khi Slack có thể đã tạo message.
- Kiểm thử với HTTP server giả, gồm success, rejection, rate limit, timeout và socket reset.

Khi hoàn thành bài tập, bạn có một luồng Java/Spring gửi thông báo tác vụ qua Incoming Webhook, có cấu trúc payload rõ ràng, quản lý secret an toàn và hành vi lỗi có thể kiểm thử. Đây là nền tảng để mở rộng sang nhiều channel, thread, Block Kit tương tác và quy trình vận hành DLQ.
