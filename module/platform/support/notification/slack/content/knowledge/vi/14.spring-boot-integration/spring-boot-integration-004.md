# Validation cấu hình và phát hiện thiếu quyền, thiếu đích gửi

Một tích hợp Slack trong ứng dụng Java/Spring có thể khởi động thành công nhưng vẫn không gửi được thông báo. Nguyên nhân thường nằm ở cấu hình thiếu token hoặc webhook URL, channel ID sai, bot chưa được mời vào channel, OAuth scope chưa được cấp hoặc credential đã bị thu hồi.

Để phát hiện các lỗi này sớm, cần kiểm tra ở nhiều thời điểm: khi ứng dụng bind cấu hình, trước khi chọn đích gửi và khi Slack trả kết quả từ API. Mỗi lớp kiểm tra có nhiệm vụ khác nhau. Bean Validation phát hiện cấu hình cục bộ thiếu hoặc sai định dạng; Slack API xác nhận credential và quyền thực tế; xử lý response tại thời điểm gửi phát hiện các thay đổi về membership, channel và quyền sau khi ứng dụng đã chạy.

Bài học này đặt trong phạm vi hệ thống thông báo Slack cho Java/Spring dùng Incoming Webhooks, Web API, Slack SDK và Block Kit. Mục tiêu là làm cho lỗi cấu hình, thiếu quyền và thiếu đích gửi được phát hiện rõ ràng, có thể truy vết và không gây retry hoặc cảnh báo sai.

## 1. Phân biệt ba lớp validation

Không có một phép kiểm tra duy nhất chứng minh toàn bộ tích hợp Slack sẵn sàng. Hãy tách thành ba lớp:

| Lớp | Kiểm tra điều gì? | Ví dụ lỗi phát hiện được |
|---|---|---|
| Cấu hình cục bộ | Giá trị cấu hình có hiện diện và đúng cấu trúc không? | Thiếu bot token, webhook URL rỗng, mode không hợp lệ |
| Kiểm tra với Slack | Credential thuộc workspace nào, app có được cài và có quyền cần thiết không? | Token bị thu hồi, sai workspace, thiếu scope |
| Kiểm tra lúc gửi | Đích cụ thể có còn tồn tại và bot có thể gửi vào đó không? | Channel ID sai, bot chưa tham gia, channel archived |

Các lớp này bổ sung cho nhau:

- Một token không rỗng vẫn có thể không hợp lệ.
- `auth.test` thành công chỉ xác nhận token có thể xác thực và cho biết danh tính/workspace; nó không chứng minh token có `chat:write`.
- Một app có `chat:write` vẫn có thể không gửi được vào channel riêng tư nếu bot chưa được mời.
- Channel ID đúng về cú pháp vẫn có thể thuộc workspace khác hoặc channel đã bị xóa.
- Webhook URL hợp lệ về định dạng vẫn có thể đã bị thu hồi.

Vì vậy, không đánh dấu tích hợp là sẵn sàng chỉ vì Spring đã bind được properties hoặc vì token có giá trị.

## 2. Tổ chức cấu hình theo phương thức gửi

Ứng dụng có thể dùng Web API hoặc Incoming Webhooks. Hai cơ chế này cần credential và đích gửi khác nhau.

| Cấu hình | Web API | Incoming Webhooks |
|---|---|---|
| Credential | Bot token | Webhook URL |
| Quyền chính | Bot scope như `chat:write` | Scope `incoming-webhook` khi cài app |
| Đích gửi | Channel/conversation ID truyền trong request | Channel đã chọn khi tạo webhook |
| Định tuyến nhiều channel | Có thể dùng cùng bot token với các channel bot được phép truy cập | Thường cần webhook riêng cho từng channel |
| Kiểm tra token | `auth.test` và API call theo chức năng | Không có bot token trong luồng gửi webhook |
| Kiểm tra đích | Xác minh channel ID và membership | Đối chiếu URL với channel đã liên kết |

Đừng bắt ứng dụng cấu hình cả hai loại credential nếu chỉ sử dụng một phương thức. Có thể dùng một thuộc tính `mode` để chọn transport và chỉ validate các trường thuộc transport đó.

Ví dụ `application.yml`:

~~~yaml
app:
  slack:
    mode: WEB_API
    web-api:
      bot-token: ${SLACK_BOT_TOKEN:}
      default-channel-id: ${SLACK_ALERT_CHANNEL_ID:}
    incoming-webhook:
      url: ${SLACK_INCOMING_WEBHOOK_URL:}
~~~

Trong ví dụ, mode là `WEB_API`, nên bot token và channel ID phải có giá trị. Webhook URL có thể để trống. Khi chuyển mode sang `INCOMING_WEBHOOK`, URL webhook phải được cấu hình và các trường Web API không còn bắt buộc.

Các placeholder có giá trị mặc định rỗng giúp Spring khởi động quá trình binding và để Bean Validation đưa ra lỗi có chủ đích. Token và URL thật phải được cấp từ secret manager, biến môi trường hoặc nền tảng quản lý cấu hình an toàn; không commit credential vào repository.

## 3. Dùng ConfigurationProperties và Bean Validation

Spring Boot hỗ trợ gom cấu hình vào một class thay vì đọc rải rác bằng `@Value`. Kết hợp `@ConfigurationProperties`, `@Validated` và Jakarta Bean Validation để fail-fast khi cấu hình cục bộ không hợp lệ.

Với Spring Boot 3 và Java 17, có thể dùng record:

~~~java
package com.example.notification.slack.config;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import org.springframework.util.StringUtils;

import java.net.URI;

@ConfigurationProperties(prefix = "app.slack")
@Validated
public record SlackProperties(
        @NotNull DeliveryMode mode,
        WebApi webApi,
        IncomingWebhook incomingWebhook
) {
    public enum DeliveryMode {
        WEB_API,
        INCOMING_WEBHOOK
    }

    public record WebApi(
            String botToken,
            String defaultChannelId
    ) {}

    public record IncomingWebhook(
            String url
    ) {}

    @AssertTrue(message =
        "Cấu hình Slack không đầy đủ cho phương thức gửi đã chọn")
    public boolean isSelectedTransportConfigured() {
        if (mode == null) {
            return true;
        }

        if (mode == DeliveryMode.WEB_API) {
            return webApi != null
                && StringUtils.hasText(webApi.botToken())
                && isConversationId(webApi.defaultChannelId());
        }

        return incomingWebhook != null
            && isSlackWebhookUrl(incomingWebhook.url());
    }

    private static boolean isConversationId(String value) {
        return StringUtils.hasText(value)
            && value.matches("[A-Z0-9]+");
    }

    private static boolean isSlackWebhookUrl(String value) {
        if (!StringUtils.hasText(value)) {
            return false;
        }

        try {
            URI uri = URI.create(value.trim());
            return "https".equalsIgnoreCase(uri.getScheme())
                && "hooks.slack.com".equalsIgnoreCase(uri.getHost())
                && uri.getPath() != null
                && uri.getPath().startsWith("/services/");
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }
}
~~~

Đăng ký properties bằng `@ConfigurationPropertiesScan` trên class ứng dụng hoặc `@EnableConfigurationProperties(SlackProperties.class)` trong một class cấu hình:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class NotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            NotificationApplication.class,
            args
        );
    }
}
~~~

Cần thêm dependency validation nếu dự án chưa có:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

Ví dụ trên minh họa kiểm tra theo transport được chọn. `isConversationId` chỉ là kiểm tra định dạng sơ bộ theo hợp đồng cấu hình của ứng dụng; Slack API mới là nơi xác nhận ID có tồn tại và có thể truy cập. Không dùng biểu thức kiểm tra này để khẳng định một channel đang hoạt động.

Với Spring Boot 2, package validation thường dùng `javax.validation` thay vì `jakarta.validation`, và cách binding constructor có thể khác theo phiên bản. Hãy dùng đúng namespace tương ứng với phiên bản Spring Boot của dự án.

## 4. Kiểm tra cấu hình có điều kiện theo mode

Khi chỉ bật một phương thức gửi, chỉ tạo bean cần thiết cho phương thức đó. Điều này tránh lỗi do ứng dụng cố khởi tạo client Web API trong khi đang chạy Incoming Webhooks.

Ví dụ tạo MethodsClient khi mode là Web API:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
    prefix = "app.slack",
    name = "mode",
    havingValue = "WEB_API"
)
public class SlackWebApiConfiguration {

    @Bean
    MethodsClient slackMethods(
            Slack slack,
            SlackProperties properties
    ) {
        return slack.methods(
            properties.webApi().botToken()
        );
    }
}
~~~

Bean `Slack` được tạo theo cấu hình SDK chung. Bean `MethodsClient` chỉ xuất hiện khi mode là `WEB_API`. Với Incoming Webhooks, tạo webhook sender riêng dùng URL đã được validate.

Không dùng cùng một trường `token` để chứa cả bot token lẫn webhook URL. Tên cấu hình rõ ràng giúp tránh truyền nhầm credential vào HTTP client hoặc Slack SDK.

Nếu ứng dụng hỗ trợ gửi đồng thời qua cả hai transport, thay `mode` đơn bằng hai cờ `enabled` và validate từng nhóm độc lập. Khi đó cần xác định rõ thứ tự ưu tiên và hành vi fallback; không tự chuyển sang transport còn lại khi một lần gửi thất bại nếu chính sách dữ liệu chưa cho phép.

## 5. Phát hiện token sai và xác nhận workspace

Với Web API, có thể gọi `auth.test` khi ứng dụng khởi động theo chế độ kiểm tra chủ động, hoặc trong một tác vụ chẩn đoán có kiểm soát. Phương thức này giúp xác nhận token có thể xác thực và trả về thông tin như workspace/team và user/bot đang dùng.

Kết quả `auth.test` giúp phát hiện:

- Token sai định dạng hoặc không hợp lệ.
- Token đã bị thu hồi.
- Token thuộc workspace khác với workspace mà cấu hình định tuyến mong đợi.
- App/bot đang chạy dưới danh tính khác với dự kiến.

Nhưng `auth.test` không chứng minh mọi scope của app đã được cấp. Không dùng việc `auth.test` thành công để kết luận `chat:write`, `users:read` hoặc các quyền khác đều sẵn sàng.

Ví dụ kiểm tra danh tính qua Slack SDK:

~~~java
public SlackIdentity verifyCredential(
        MethodsClient methods,
        String expectedTeamId
) throws Exception {

    var response = methods.authTest(request -> request);

    if (!response.isOk()) {
        throw new SlackCredentialException(
            "Slack authentication failed: " + response.getError()
        );
    }

    if (!expectedTeamId.equals(response.getTeamId())) {
        throw new SlackCredentialException(
            "Slack token belongs to an unexpected workspace"
        );
    }

    return new SlackIdentity(
        response.getTeamId(),
        response.getUserId(),
        response.getUser()
    );
}
~~~

`SlackIdentity` và `SlackCredentialException` là kiểu dữ liệu/exception do ứng dụng định nghĩa. Trong triển khai thực tế, kiểm tra null và cách lấy trường team/user theo phiên bản Slack SDK đang dùng. Không ghi token hoặc Authorization header vào exception hay log.

Với Incoming Webhooks, không có bước `auth.test` bằng webhook URL. Cần kiểm tra cấu hình URL và thực hiện smoke test có chủ đích tới channel thử nghiệm. Không gửi một message thử vào channel production chỉ để kiểm tra lúc startup.

## 6. Phát hiện thiếu OAuth scope

Scope được cấp trong quá trình cài đặt Slack app. Việc khai báo scope trong App Manifest hoặc Dashboard chưa đủ; người cài đặt phải chấp thuận quyền và app cần được cài đặt lại khi thêm scope mới.

Các quyền thường liên quan:

| Chức năng | Quyền cần kiểm tra |
|---|---|
| Gửi message qua `chat.postMessage` | Bot scope `chat:write` |
| Tạo Incoming Webhook | Scope `incoming-webhook` và webhook được tạo cho workspace/channel |
| Mở DM bằng `conversations.open` | `im:write` |
| Đọc lịch sử DM | `im:history` |
| Đọc hồ sơ thành viên | `users:read` |
| Đọc email thành viên | `users:read.email` cùng quyền profile cần thiết |
| Upload file | `files:write` |

Không yêu cầu toàn bộ scope của bảng nếu ứng dụng chỉ gửi cảnh báo vào channel. Chọn quyền theo API thực sự được gọi.

Khi Web API trả về **`missing_scope`**, cần:

1. Xác định API method vừa thất bại.
2. Đối chiếu scope yêu cầu của method trong Slack API documentation.
3. Kiểm tra bot scopes của đúng app và đúng workspace.
4. Thêm scope còn thiếu nếu chức năng thực sự cần.
5. Reinstall app và chấp thuận quyền mới.
6. Cập nhật credential trong secret store nếu quy trình cấp lại token yêu cầu.
7. Thử lại một request có kiểm soát.

Không retry liên tục với token chưa có scope. Đây là lỗi cấu hình/quyền, không phải lỗi mạng tạm thời.

Cũng cần phân biệt `missing_scope` với `not_in_channel`. `missing_scope` cho biết token thiếu quyền API; `not_in_channel` thường cho biết bot không phải thành viên của channel đích. Thêm scope không tự động mời bot vào channel.

## 7. Phát hiện channel ID sai hoặc bot chưa có quyền truy cập

Với Web API, trường `channel` của `chat.postMessage` nên nhận conversation ID do Slack cung cấp. Không lấy tên hiển thị, `#channel-name` hoặc tên cấu hình tùy ý rồi coi đó là ID.

Một số trường hợp thường gặp:

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `channel_not_found` | ID sai, ID thuộc workspace khác, channel đã xóa hoặc app không nhìn thấy channel | Xác minh workspace, ID và quyền truy cập |
| `not_in_channel` | Bot chưa được mời vào channel | Mời bot vào channel đích theo chính sách workspace |
| `is_archived` | Channel đã được lưu trữ | Xác nhận channel cần khôi phục hay thay thế |
| `missing_scope` | Token thiếu scope của API được gọi | Bổ sung đúng scope và cài lại app |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ hoặc đã bị thu hồi | Kiểm tra installation và cập nhật secret |

`channel_not_found` không tự chứng minh channel đã bị xóa. Với channel riêng tư, bot có thể không nhìn thấy channel nếu chưa được mời. Cần xác minh bằng app/token đúng workspace và hỏi người quản lý channel khi cần.

Nếu ứng dụng đã có scope đọc metadata phù hợp, có thể dùng `conversations.info` để kiểm tra thông tin channel và trạng thái `is_archived`. Không thêm các scope đọc chỉ để chạy một phép kiểm tra nếu sản phẩm không cần chúng; quyền đọc không nên được cấp rộng hơn mục đích.

Một kiểm tra metadata thành công cũng không thay thế việc thử gửi. Channel có thể tồn tại nhưng bot vẫn không có quyền gửi. Với triển khai mới, nên có smoke test tới channel thử nghiệm do nhóm quản lý và xác nhận message thực sự được nhận.

## 8. Kiểm tra đích gửi động và routing table

Nếu ứng dụng định tuyến cảnh báo theo service, môi trường hoặc mức độ nghiêm trọng, cần validate cả cấu hình routing thay vì chỉ kiểm tra một `default-channel-id`.

Ví dụ:

~~~yaml
app:
  slack:
    routing:
      payment-api:
        production: C012PAYMENT
        staging: C012PAYMENTTEST
      support-api:
        production: C012SUPPORT
~~~

Khi khởi động, kiểm tra:

- Routing table không rỗng nếu nghiệp vụ yêu cầu phải có ít nhất một đích.
- Key service và environment không rỗng.
- Mỗi destination có giá trị ID.
- Không có hai key trùng nhau sau khi chuẩn hóa.
- Không có placeholder chưa được resolve.
- Đích thuộc workspace mà installation hiện tại quản lý.
- Các route bắt buộc cho production đã được khai báo.

Không tự tạo đích dự phòng khi thiếu mapping. Nếu không tìm được channel cho một cảnh báo, trả lỗi định tuyến rõ ràng và đưa sự kiện vào trạng thái chờ cấu hình.

Ví dụ service định tuyến:

~~~java
public String resolveChannel(
        String serviceName,
        String environment
) {
    String channelId = routingProperties.find(
        serviceName,
        environment
    );

    if (!StringUtils.hasText(channelId)) {
        throw new MissingSlackDestinationException(
            "No Slack destination configured for service/environment"
        );
    }

    return channelId;
}
~~~

Thông báo lỗi nên chứa service key, environment và correlation ID để vận hành truy vết; không cần ghi bot token hoặc webhook URL.

Với Incoming Webhooks, URL đã gắn với channel khi tạo. Routing table có thể ánh xạ service/environment tới một webhook key đã cấu hình, nhưng payload không thể đổi channel của webhook. Nếu không có webhook cho route yêu cầu, báo lỗi thiếu đích thay vì gửi tới URL mặc định không liên quan.

## 9. Kiểm tra quyền và đích theo từng transport

### 9.1. Web API

Trước khi gọi API:

1. Chọn installation/workspace đúng.
2. Lấy bot token từ secret store theo installation ID.
3. Resolve channel ID từ routing table.
4. Kiểm tra channel ID không rỗng và thuộc cấu hình workspace mong đợi.
5. Gọi API và phân loại response.

Ví dụ xử lý response:

~~~java
var response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(message)
);

if (!response.isOk()) {
    switch (response.getError()) {
        case "missing_scope" ->
            throw new SlackPermissionException("Missing Slack scope");
        case "not_in_channel" ->
            throw new SlackMembershipException("Bot is not in destination");
        case "channel_not_found" ->
            throw new SlackDestinationException("Slack destination not found");
        case "is_archived" ->
            throw new SlackDestinationException("Slack destination is archived");
        case "invalid_auth", "token_revoked" ->
            throw new SlackCredentialException("Slack credential is invalid");
        default ->
            throw new SlackApiException("Slack API request failed");
    }
}
~~~

Các exception trong ví dụ do ứng dụng định nghĩa. Trong code production, kiểm tra response có thể có error null và giữ mã lỗi gốc trong metadata an toàn để hỗ trợ chẩn đoán.

### 9.2. Incoming Webhooks

Với webhook:

- Kiểm tra URL có scheme HTTPS, host Slack hợp lệ và path theo dạng webhook được cấp.
- Lưu URL trong secret manager.
- Xác định route bằng webhook key, không nhận URL tùy ý từ payload hoặc request bên ngoài.
- Đối chiếu key với channel đích đã được nhóm xác nhận.
- Gửi thử nghiệm vào channel test sau khi cấu hình thay đổi.
- Phân loại response `no_service`, `no_service_id`, `invalid_payload`, `action_prohibited` và lỗi HTTP.

Webhook thường phản hồi `ok` khi nhận payload thành công, nhưng không cung cấp một API dry-run chung để chứng minh URL còn hoạt động mà không gửi message. Vì vậy, smoke test là một lần gửi thật; hãy dùng channel thử nghiệm và nội dung dễ nhận diện.

Không truyền `channel` trong payload để ghi đè channel đã liên kết với webhook. Khi chuyển channel, tạo webhook mới và cập nhật mapping/secret.

## 10. Phân biệt lỗi cấu hình với lỗi tạm thời

Chính sách retry cần dựa vào nguyên nhân:

| Nhóm lỗi | Ví dụ | Có retry tự động? |
|---|---|---|
| Cấu hình thiếu | Bot token, webhook URL hoặc channel ID rỗng | Không; sửa cấu hình |
| Credential sai/thu hồi | `invalid_auth`, `token_revoked`, `no_service` | Không với credential cũ |
| Thiếu scope | `missing_scope` | Không; cấp quyền và cài lại app |
| Membership/đích không hợp lệ | `not_in_channel`, `channel_not_found`, `is_archived` | Không retry mù quáng; xác minh đích và quyền |
| Payload sai | `invalid_payload`, `no_text` | Không; sửa payload |
| Rate limit | HTTP 429, `ratelimited` | Có, theo `Retry-After` |
| Lỗi dịch vụ tạm thời | HTTP 5xx | Có giới hạn với backoff và jitter |
| Timeout không rõ kết quả | Không nhận response | Đối soát để tránh gửi trùng |

Không chuyển tất cả lỗi thành một exception chung kiểu “Slack unavailable”. Việc phân loại riêng giúp dashboard vận hành hiển thị nguyên nhân có thể hành động được.

Không đưa credential vào exception message. Nếu cần lưu response body, giới hạn độ dài và làm sạch dữ liệu trước khi ghi log.

## 11. Đặt kiểm tra ở startup, readiness và thời điểm gửi

Mỗi thời điểm kiểm tra có mục đích khác nhau.

**Startup validation:** kiểm tra cấu hình cục bộ, chẳng hạn mode, token/URL bắt buộc, routing table và format ID. Thiếu cấu hình cần thiết thì fail-fast để lỗi xuất hiện ngay trong lúc triển khai.

**Remote preflight:** có thể gọi `auth.test` để xác nhận bot token và workspace. Chạy theo cấu hình vận hành, ví dụ trong deployment smoke test hoặc một tác vụ kiểm tra có giới hạn. Không nên phụ thuộc hoàn toàn vào mạng Slack để quyết định ứng dụng có thể khởi động hay không nếu dịch vụ vẫn có thể xử lý các tác vụ khác.

**Readiness:** nếu chức năng Slack là điều kiện bắt buộc để nhận traffic nghiệp vụ, có thể đưa trạng thái credential/destination đã xác minh vào readiness. Dùng kết quả cache có thời hạn hoặc kiểm tra theo lịch; không gọi Slack liên tục mỗi lần health probe.

**Liveness:** không để liveness phụ thuộc Slack. Slack tạm thời mất kết nối không có nghĩa JVM hoặc ứng dụng bị treo; restart liên tục có thể làm tình hình tệ hơn.

**Send-time validation:** luôn xử lý response của API gửi thực tế. Membership, channel state và quyền có thể thay đổi sau lần preflight gần nhất.

Không gửi một message vào channel production ở mỗi lần ứng dụng khởi động. Nếu cần smoke test, dùng channel thử nghiệm hoặc một quy trình triển khai được kiểm soát.

## 12. Ví dụ kiểm thử cấu hình Spring Boot

Dùng `ApplicationContextRunner` hoặc `@SpringBootTest` để kiểm tra các trường hợp cấu hình. Ví dụ dưới đây minh họa kiểm tra thiếu bot token:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(SlackProperties.class)
class SlackPropertiesConfiguration {
}

class SlackPropertiesTest {

    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(SlackPropertiesConfiguration.class)
            .withPropertyValues(
                "app.slack.mode=WEB_API",
                "app.slack.web-api.default-channel-id=C012ABCDEF"
            );

    @Test
    void missingBotTokenFailsValidation() {
        contextRunner.run(context -> {
            assertThat(context).hasFailed();
        });
    }
}
~~~

`SlackPropertiesConfiguration` trong ví dụ là cấu hình đăng ký `SlackProperties` bằng `@EnableConfigurationProperties`. Test cần nạp Bean Validation và cấu hình Spring tương ứng với ứng dụng thật. Có thể bổ sung các trường hợp:

| Test case | Giá trị đầu vào | Kết quả mong đợi |
|---|---|---|
| Thiếu mode | Không khai báo mode | Context validation thất bại |
| Web API thiếu token | Token rỗng | Context validation thất bại |
| Web API thiếu channel | Channel ID rỗng | Context validation thất bại |
| Webhook URL sai host | URL trỏ tới host khác | Context validation thất bại |
| Webhook URL không dùng HTTPS | Scheme HTTP | Context validation thất bại |
| Webhook mode hợp lệ | URL đúng định dạng | Cấu hình cục bộ hợp lệ |
| Web API hợp lệ | Token và channel ID có giá trị | Cấu hình cục bộ hợp lệ |

Các unit test trên chỉ xác minh validation cục bộ. Chúng không chứng minh token còn hiệu lực, scope đã được cấp hoặc channel có thể nhận message. Những trường hợp đó cần integration test có kiểm soát với Slack test workspace.

## 13. Checklist chẩn đoán khi gửi thất bại

Khi một cảnh báo không đến Slack, kiểm tra theo thứ tự:

1. Mode đang chạy là `WEB_API` hay `INCOMING_WEBHOOK`?
2. Credential tương ứng đã được bind từ secret store chưa?
3. Với Web API, `auth.test` có xác nhận đúng workspace và bot user không?
4. App đã được cài lại sau khi thêm scope chưa?
5. API method đang gọi cần scope nào?
6. Channel ID có được lấy từ cấu hình của đúng workspace không?
7. Bot đã tham gia channel riêng tư hoặc channel đích chưa?
8. Channel có bị archived hoặc xóa không?
9. Với Incoming Webhooks, URL có còn hoạt động và gắn với đúng channel không?
10. Response là lỗi quyền, lỗi payload, rate limit hay lỗi mạng?
11. Log có correlation ID, API method và mã lỗi nhưng không chứa secret không?
12. Retry có tôn trọng `Retry-After` và tránh tạo message trùng không?

Một báo cáo lỗi vận hành tốt nên ghi: installation/workspace ID, service key, environment, destination key, API method, Slack error code, HTTP status và correlation ID. Không ghi bot token, webhook URL, Signing Secret hoặc Authorization header.

## 14. Nguyên tắc triển khai

Validate cấu hình cục bộ ngay khi Spring bind properties; kiểm tra credential và workspace bằng preflight có kiểm soát; xác minh quyền và đích thông qua cấu hình app, membership và response thực tế khi gửi. Giữ riêng lỗi `missing_scope`, `not_in_channel`, `channel_not_found`, `is_archived` và lỗi credential để người vận hành biết cần sửa điều gì.

Với Web API, bot token, OAuth scope và channel ID phải thuộc cùng installation/workspace. Với Incoming Webhooks, URL phải được quản lý như secret và đã gắn với channel được xác nhận. Không tự fallback sang channel khác khi thiếu mapping, không retry lỗi cấu hình và không dùng `auth.test` như bằng chứng rằng mọi quyền đã được cấp.

Cách tổ chức này giúp ứng dụng Java/Spring phát hiện sớm cấu hình thiếu, phân biệt lỗi quyền với lỗi đích gửi và duy trì luồng thông báo có thể vận hành, kiểm tra và truy vết.

## 15. Tài liệu tham khảo chính thức

- [Spring Boot Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot Validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Slack auth.test](https://docs.slack.dev/reference/methods/auth.test/)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack conversations.info](https://docs.slack.dev/reference/methods/conversations.info/)
- [Slack OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
