# Cấu hình bean cho Slack client và adapter gửi thông báo

Trong ứng dụng Java/Spring, phần nghiệp vụ không nên tự tạo Slack client hoặc tự gọi Slack Web API ở nhiều nơi. Hãy cấu hình client một lần trong Spring context, sau đó cung cấp một adapter gửi thông báo thông qua interface của ứng dụng. Cách tổ chức này giúp quản lý bot token tập trung, kiểm thử phần nghiệp vụ độc lập với Slack và thay đổi cách gửi mà không phải sửa các service đang phát sinh sự kiện.

Với `SUPPORT_NOTIFICATION_SLACK`, adapter có thể dùng Slack Java SDK để gửi thông điệp tới channel đã được định tuyến. Spring quản lý vòng đời bean; cấu hình runtime cung cấp credential; adapter chuyển request nghiệp vụ thành lệnh `chat.postMessage` và chuyển lỗi Slack thành lỗi của ứng dụng.

## 1. Tách cấu hình, client và adapter

Một cách chia trách nhiệm rõ ràng gồm ba phần:

| Thành phần | Trách nhiệm |
| --- | --- |
| `SlackProperties` | Đọc và kiểm tra cấu hình Slack từ application properties hoặc environment |
| `SlackClientConfiguration` | Tạo bean `MethodsClient` dùng để gọi Slack Web API |
| `SlackNotificationAdapter` | Triển khai interface gửi thông báo của ứng dụng, tạo request và xử lý response |

Luồng gửi có thể hình dung như sau:

```mermaid
flowchart LR
    A[Business service] --> B[NotificationSender]
    B --> C[SlackNotificationAdapter]
    C --> D[MethodsClient bean]
    D --> E[Slack Web API]
    E --> F[Slack channel]
    G[Environment / Secret Manager] --> H[SlackProperties]
    H --> D
```

Business service chỉ biết interface `NotificationSender` và dữ liệu thông báo. Nó không cần biết bot token, Slack SDK hoặc cách xây dựng request. Adapter là ranh giới tích hợp bên ngoài và chịu trách nhiệm chuyển đổi giữa mô hình ứng dụng với API của Slack.

## 2. Khai báo cấu hình runtime

Không hard-code bot token trong Java, `application.yml` hoặc file được commit. Đặt placeholder trong cấu hình Spring và nạp giá trị thật từ environment hoặc secret manager của nền tảng triển khai.

Ví dụ `application.yml`:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  default-channel: ${SLACK_DEFAULT_CHANNEL:}
```

`SLACK_BOT_TOKEN` là bot token của Slack app đã được cài đặt vào workspace và được cấp scope cần thiết, ví dụ `chat:write` cho việc đăng thông điệp. `SLACK_DEFAULT_CHANNEL` chỉ là cấu hình tùy chọn; trong hệ thống có định tuyến theo sự kiện, channel ID nên được cung cấp trong đối tượng thông báo sau khi resolver chọn đích.

Tạo class cấu hình có kiểm tra đầu vào:

```java
package com.example.notification.slack;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
    @NotBlank String botToken,
    String defaultChannel
) {}
```

Với Spring Boot 3, ví dụ sử dụng `jakarta.validation`. Nếu dự án chưa có validation starter, thêm dependency validation tương ứng hoặc tự kiểm tra cấu hình khi khởi động. `@NotBlank` giúp ứng dụng thất bại sớm khi thiếu bot token thay vì đợi tới lần gửi đầu tiên mới phát hiện.

Nếu tổ chức dùng secret manager, tích hợp secret manager vào cấu hình Spring để giá trị `SLACK_BOT_TOKEN` được cung cấp khi ứng dụng khởi động. Không in toàn bộ `SlackProperties` ra log vì đối tượng có chứa credential.

## 3. Tạo bean `MethodsClient`

Slack Java SDK cung cấp `Slack` để tạo client cho Web API. Bean `MethodsClient` có thể được khai báo trong một lớp `@Configuration`:

```java
package com.example.notification.slack;

import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
public class SlackClientConfiguration {

    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
```

Spring tạo bean khi khởi động và inject nó vào adapter qua constructor. Nhờ đó, các service không phải tự gọi `Slack.getInstance()` hoặc tự đọc environment. Nếu ứng dụng kết nối nhiều workspace, cần thiết kế registry/client provider theo installation hoặc team ID để chọn đúng token; không dùng một bot token chung cho mọi workspace.

Trong một ứng dụng chỉ kết nối một workspace, một bean `MethodsClient` thường đủ cho các lời gọi Web API. Giữ client trong Spring context thay vì tạo mới cho từng notification. Nếu cần tùy chỉnh proxy, timeout hoặc HTTP transport, hãy kiểm tra cấu hình mà phiên bản Slack Java SDK đang dùng hỗ trợ và đặt nó tại lớp cấu hình client; tránh tạo thêm client ở mỗi lần gửi.

## 4. Định nghĩa interface gửi thông báo của ứng dụng

Không để lớp nghiệp vụ phụ thuộc trực tiếp vào `MethodsClient`. Định nghĩa một interface nhỏ theo nhu cầu của ứng dụng:

```java
package com.example.notification;

public interface NotificationSender {
    void send(NotificationMessage message);
}
```

Mô hình thông báo chứa dữ liệu cần gửi, ví dụ channel ID, nội dung và mã sự kiện để truy vết:

```java
package com.example.notification;

public record NotificationMessage(
    String eventId,
    String channelId,
    String text
) {}
```

Có thể bổ sung severity, Block Kit blocks, thread timestamp hoặc metadata theo nhu cầu. Hãy giữ mô hình này thuộc domain/application layer và không để nó phụ thuộc vào các lớp request/response của Slack SDK.

## 5. Triển khai `SlackNotificationAdapter`

Adapter nhận `MethodsClient` bằng constructor injection, chuyển `NotificationMessage` thành request `chat.postMessage` và kiểm tra cả response API. Slack Web API có thể trả response JSON với `ok: false` dù HTTP request đã được truyền thành công; vì vậy, chỉ việc không có exception chưa đủ để kết luận gửi thành công.

```java
package com.example.notification.slack;

import com.example.notification.NotificationMessage;
import com.example.notification.NotificationSender;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class SlackNotificationAdapter implements NotificationSender {

    private final MethodsClient methods;

    public SlackNotificationAdapter(MethodsClient methods) {
        this.methods = methods;
    }

    @Override
    public void send(NotificationMessage message) {
        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                .channel(message.channelId())
                .text(message.text())
            );

            if (!response.isOk()) {
                throw new SlackDeliveryException(
                    "Slack rejected notification: " + response.getError()
                );
            }
        } catch (IOException | SlackApiException exception) {
            throw new SlackDeliveryException(
                "Could not send notification to Slack",
                exception
            );
        }
    }
}
```

Exception riêng của ứng dụng:

```java
package com.example.notification.slack;

public class SlackDeliveryException extends RuntimeException {
    public SlackDeliveryException(String message) {
        super(message);
    }

    public SlackDeliveryException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Các package và tên lớp minh họa cần được điều chỉnh theo cấu trúc dự án. `MethodsClient.chatPostMessage` trong Slack Java SDK có thể phát sinh `IOException` hoặc `SlackApiException`; response cũng cần được kiểm tra `isOk()`. Không đưa bot token hoặc toàn bộ request có credential vào exception message.

## 6. Dùng adapter từ service nghiệp vụ

Service nghiệp vụ chỉ inject interface:

```java
package com.example.payment;

import com.example.notification.NotificationMessage;
import com.example.notification.NotificationSender;
import org.springframework.stereotype.Service;

@Service
public class PaymentAlertService {

    private final NotificationSender notificationSender;

    public PaymentAlertService(NotificationSender notificationSender) {
        this.notificationSender = notificationSender;
    }

    public void reportFailure(String eventId, String channelId, String paymentRef) {
        String text = "Thanh toán thất bại. Mã tham chiếu: " + paymentRef;
        notificationSender.send(new NotificationMessage(eventId, channelId, text));
    }
}
```

Trong ứng dụng thực tế, `channelId` nên đến từ bộ định tuyến đã kiểm tra loại sự kiện, môi trường và severity. Không nhận channel tùy ý từ request public rồi gửi trực tiếp tới Slack. Nếu `paymentRef` có thể là dữ liệu nhạy cảm, hãy mask hoặc thay bằng mã tra cứu nội bộ trước khi đưa vào message.

Việc inject interface cũng cho phép thay adapter trong kiểm thử hoặc chạy local. Ví dụ, một implementation giả có thể ghi thông báo vào bộ nhớ kiểm thử thay vì gọi Slack thật.

## 7. Cấu hình mặc định và định tuyến channel

Nếu hệ thống chỉ gửi một loại thông báo tới một channel, có thể dùng `defaultChannel` làm giá trị dự phòng. Tuy nhiên, với hệ thống có nhiều nhóm nhận, nên tách chọn đích khỏi adapter:

```java
public interface NotificationRouteResolver {
    String resolveChannel(NotificationEvent event);
}
```

Service điều phối chọn channel rồi mới gọi `NotificationSender`. Adapter chỉ nhận channel ID đã được chọn. Cách này tránh để adapter chứa logic nghiệp vụ về môi trường, severity hoặc quyền sở hữu dịch vụ.

Nếu dùng `defaultChannel`, kiểm tra giá trị không rỗng trước khi gửi và không âm thầm dùng channel mặc định cho cảnh báo production khi resolver thất bại. Trường hợp không có route nên trở thành lỗi `UNROUTED` có thể quan sát và xử lý theo chính sách riêng.

## 8. Kiểm thử bean và adapter mà không gửi Slack thật

Có thể kiểm thử cấu hình bằng Spring context test và kiểm thử adapter bằng mock `MethodsClient`. Ví dụ với Mockito:

```java
@ExtendWith(MockitoExtension.class)
class SlackNotificationAdapterTest {

    @Mock
    MethodsClient methods;

    @Test
    void rejectsApiResponseWhenSlackReturnsNotOk() throws Exception {
        ChatPostMessageResponse response = new ChatPostMessageResponse();
        response.setOk(false);
        response.setError("channel_not_found");

        when(methods.chatPostMessage(any(Function.class))).thenReturn(response);

        SlackNotificationAdapter adapter = new SlackNotificationAdapter(methods);
        NotificationMessage message = new NotificationMessage(
            "evt-100", "C_INVALID", "Test notification"
        );

        assertThrows(SlackDeliveryException.class, () -> adapter.send(message));
    }
}
```

Đoạn Mockito trên minh họa cách kiểm tra nhánh API trả `ok: false`; kiểu generic của `Function` và khả năng setter của response phụ thuộc phiên bản Slack SDK, nên có thể cần điều chỉnh theo model thực tế hoặc dùng builder/constructor được SDK cung cấp. Ngoài ra, kiểm thử response thành công, `IOException`, `SlackApiException` và xác nhận request dùng đúng channel/text.

Kiểm thử cấu hình nên xác nhận:

- Thiếu `SLACK_BOT_TOKEN` khiến Spring context không khởi động thành công.
- Có token hợp lệ thì `MethodsClient` được tạo và inject vào adapter.
- Không có bean `NotificationSender` trùng gây ambiguous injection ngoài dự kiến.
- Adapter không gọi Slack khi kiểm thử chỉ dùng implementation giả.
- Log và exception không chứa token hoặc webhook URL.

Kiểm thử tích hợp cần dùng workspace thử nghiệm, bot token riêng và channel không phải channel vận hành. Kiểm tra quyền `chat:write`, bot đã tham gia channel và response `channel`/`ts` nếu ứng dụng cần lưu định danh message.

## 9. Phân biệt lỗi gửi với lỗi nghiệp vụ

Adapter nên chuyển lỗi tích hợp thành `SlackDeliveryException`, nhưng không nên tự quyết định trạng thái nghiệp vụ của tác vụ. Ví dụ, Slack từ chối message do `channel_not_found` không có nghĩa thanh toán thất bại thêm lần nữa; nó có nghĩa bước thông báo không gửi được.

Nên theo dõi hai trạng thái riêng:

| Trạng thái | Ví dụ |
| --- | --- |
| Kết quả nghiệp vụ | `PAYMENT_FAILED`, `DEPLOYMENT_SUCCEEDED` |
| Kết quả gửi Slack | `PENDING`, `SLACK_ACCEPTED`, `RETRY_WAIT`, `REJECTED`, `UNKNOWN` |

Với `429`, worker gửi nên đọc `Retry-After` và lên lịch retry sau khoảng thời gian Slack chỉ định. Với lỗi cấu hình như thiếu scope hoặc channel không hợp lệ, không retry vô hạn. Với timeout, kết quả có thể chưa xác định; cần dùng event ID, outbox và chính sách chống gửi trùng. Những chính sách này phù hợp đặt ở notification service hoặc publisher, không nên bị ẩn trong một adapter đồng bộ đơn giản.

Nếu phương thức `send` được gọi trực tiếp trong luồng request của người dùng, lỗi Slack có thể ảnh hưởng latency hoặc response của nghiệp vụ. Với cảnh báo không cần gửi đồng bộ, hãy ghi notification event vào transactional outbox/queue rồi để worker gọi adapter. Khi đó, service nghiệp vụ không phải chờ Slack và có thể theo dõi retry độc lập.

## 10. Bảo vệ credential và vòng đời bean

Bot token là credential có thể đăng thông điệp theo quyền đã cấp. Cần áp dụng các nguyên tắc sau:

- Nạp token từ secret manager hoặc environment được bảo vệ; không commit token vào Git.
- Không ghi `SlackProperties`, `MethodsClient` hoặc request có token ra log.
- Chỉ cấp scope cần thiết cho các phương thức API mà ứng dụng sử dụng.
- Cấu hình token theo workspace/installation nếu ứng dụng hỗ trợ nhiều workspace.
- Có quy trình thu hồi và xoay vòng token; sau khi cập nhật secret, bảo đảm client được tạo lại hoặc được cập nhật theo cơ chế cấu hình mà ứng dụng hỗ trợ.
- Không tạo client mới cho mỗi message; để Spring quản lý bean và vòng đời tích hợp.

Bean `MethodsClient` được cấu hình từ token lúc khởi động. Nếu token đổi trong runtime, chỉ thay secret trong environment chưa chắc làm bean hiện tại tự nhận giá trị mới. Cần có cơ chế refresh/recreate client rõ ràng hoặc rolling restart theo quy trình triển khai.

## 11. Khi nào nên tách nhiều adapter?

Incoming Webhooks và Slack Web API có cơ chế xác thực, response và khả năng định tuyến khác nhau. Nếu ứng dụng dùng cả hai, có thể định nghĩa chung interface `NotificationSender` nhưng triển khai adapter riêng:

| Adapter | Phù hợp khi |
| --- | --- |
| `SlackWebApiNotificationAdapter` | Cần định tuyến động, lưu `channel`/`ts`, tạo thread hoặc cập nhật message |
| `SlackWebhookNotificationAdapter` | Đích gửi cố định, chỉ cần POST payload tới webhook URL |

Không nên nhồi cả hai cơ chế vào một class với nhiều nhánh kiểm tra cấu hình. Một interface chung giúp lớp nghiệp vụ không phụ thuộc phương thức vận chuyển, trong khi từng adapter vẫn xử lý đúng response, lỗi và credential riêng. Nếu hai adapter cùng là bean `NotificationSender`, hãy chọn implementation bằng `@Qualifier`, `@Primary` hoặc cấu hình có điều kiện để tránh lỗi nhiều bean cùng kiểu.

## 12. Checklist tích hợp

- [ ] `SlackProperties` bind được prefix cấu hình và kiểm tra token bắt buộc.
- [ ] Bot token được nạp từ secret manager hoặc environment, không lưu trong source control.
- [ ] `MethodsClient` được tạo thành Spring bean và inject qua constructor.
- [ ] Adapter triển khai interface của ứng dụng và kiểm tra `response.isOk()`.
- [ ] Lỗi `IOException`, `SlackApiException` và API-level error được chuyển thành lỗi tích hợp rõ ràng.
- [ ] Channel ID được resolver chọn và xác minh trước khi gửi.
- [ ] Trạng thái nghiệp vụ tách biệt với trạng thái gửi Slack.
- [ ] Retry, rate limit, timeout và outbox được xử lý ở tầng điều phối phù hợp.
- [ ] Unit test dùng mock; integration test dùng workspace/channel thử nghiệm.
- [ ] Log không chứa bot token, signing secret hoặc Incoming Webhook URL.

Khi cấu hình `MethodsClient` thành bean và đặt lời gọi Slack sau một adapter triển khai interface ứng dụng, Spring Boot quản lý được credential và vòng đời client, còn phần nghiệp vụ giữ được sự độc lập với Slack SDK. Thiết kế này tạo điểm tập trung để kiểm thử, định tuyến, quan sát lỗi và mở rộng sang Incoming Webhooks khi cần.
