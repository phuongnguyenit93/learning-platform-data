# `@ConfigurationProperties` cho thông tin môi trường và đích gửi

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring cần biết đang chạy ở môi trường nào, dùng Slack installation nào và gửi cảnh báo tới conversation hoặc Incoming Webhook nào. Nếu rải token, channel ID và URL webhook trong nhiều service hoặc đọc trực tiếp từ biến môi trường ở từng nơi, cấu hình rất khó kiểm tra và dễ gửi nhầm môi trường.

Spring Boot `@ConfigurationProperties` gom các giá trị liên quan thành một cấu trúc có kiểu dữ liệu, có thể bind từ YAML, biến môi trường, command-line arguments hoặc các nguồn cấu hình khác. Ứng dụng có thể validate cấu hình ngay lúc khởi động, rồi inject một object đã được kiểm tra vào route resolver và Slack sender.

## Phân biệt cấu hình môi trường, route và credential

Ba nhóm thông tin thường cần được quản lý riêng:

| Nhóm | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Môi trường chạy | `dev`, `staging`, `production` | Chọn profile và chính sách gửi tương ứng |
| Đích gửi (route) | `production-critical`, `staging-notifications`, `channel_id` | Là cấu hình nghiệp vụ; nên dùng route key ổn định và ID Slack làm định danh |
| Credential | Bot token, Incoming Webhook URL, signing secret | Là thông tin bí mật; lấy từ secret manager hoặc môi trường triển khai |

Channel ID và team ID là metadata định tuyến, không phải credential. Tên channel chỉ phục vụ hiển thị và có thể thay đổi. Bot token và Incoming Webhook URL là secret; không commit vào Git, không đưa vào log và không trả chúng về API cho người dùng.

Incoming Webhook URL được Slack gắn với một đích nhận đã cấu hình. Web API dùng bot token và channel ID để chọn conversation ở runtime. Vì vậy, cấu hình của hai cách gửi có thể có trường khác nhau, dù cả hai đều được chọn qua một route key nội bộ.

## Khai báo cấu hình trong YAML

Ví dụ dưới đây dùng Web API với một bot installation và nhiều route trong cùng workspace:

```yaml
spring:
  application:
    name: support-notification

notification:
  slack:
    delivery-mode: web-api
    bot-token: ${SLACK_BOT_TOKEN}
    destinations:
      production-critical:
        team-id: ${SLACK_TEAM_ID}
        channel-id: ${SLACK_PRODUCTION_ALERTS_CHANNEL_ID}
      staging-notifications:
        team-id: ${SLACK_TEAM_ID}
        channel-id: ${SLACK_STAGING_ALERTS_CHANNEL_ID}
```

Các giá trị `${...}` được lấy từ môi trường triển khai. Không điền token thật vào file cấu hình. Route key như `production-critical` là tên nội bộ do ứng dụng quản lý; `channel-id` mới là giá trị truyền vào `chat.postMessage`.

Nếu dùng Incoming Webhook cho một đích cố định, cấu hình có thể có dạng:

```yaml
notification:
  slack:
    delivery-mode: incoming-webhook
    destinations:
      production-critical:
        webhook-url: ${SLACK_PRODUCTION_WEBHOOK_URL}
```

Không giả định có thể đổi channel của một Incoming Webhook bằng cách truyền `channel_id` trong payload. Muốn gửi đến nhiều channel cố định, tạo và quản lý một webhook URL cho từng đích theo cấu hình Slack app; muốn chọn channel động theo ID, dùng Web API.

## Tạo lớp cấu hình có kiểu dữ liệu

`@ConfigurationProperties` cho phép bind toàn bộ nhánh `notification.slack` vào một class hoặc record. Ví dụ sau dùng Java record và Bean Validation để kiểm tra mode, token và route:

```java
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.util.Map;

@Validated
@ConfigurationProperties(prefix = "notification.slack")
public record SlackProperties(
    @NotBlank String deliveryMode,
    String botToken,
    @NotEmpty Map<String, Destination> destinations
) {
    public record Destination(
        String teamId,
        String channelId,
        String webhookUrl
    ) {}

    @AssertTrue(message = "Slack delivery configuration is incomplete")
    public boolean isDeliveryConfigurationValid() {
        if (deliveryMode == null || destinations == null || destinations.isEmpty()) {
            return false;
        }

        if ("web-api".equalsIgnoreCase(deliveryMode)) {
            return hasText(botToken) && destinations.values().stream()
                .allMatch(d -> d != null && hasText(d.teamId()) && hasText(d.channelId()));
        }

        if ("incoming-webhook".equalsIgnoreCase(deliveryMode)) {
            return destinations.values().stream()
                .allMatch(d -> d != null && isSlackWebhookUrl(d.webhookUrl()));
        }

        return false;
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    private static boolean isSlackWebhookUrl(String value) {
        if (!hasText(value)) {
            return false;
        }
        return value.startsWith("https://hooks.slack.com/");
    }
}
```

Đây là ví dụ validation ở mức cấu hình cơ bản. Trong hệ thống thật, có thể dùng validator riêng để kiểm tra URL chặt hơn, giới hạn host theo chính sách tổ chức và kiểm tra route key. Không dùng kiểm tra tiền tố chuỗi như một biện pháp bảo mật đầy đủ cho URL; nguồn secret vẫn phải đáng tin cậy.

Nếu dự án dùng Spring Boot 2, các annotation validation thường thuộc namespace `javax.validation`; Spring Boot 3 dùng `jakarta.validation`. Hãy dùng namespace tương thích với phiên bản Spring Boot và thêm dependency validation phù hợp, chẳng hạn `spring-boot-starter-validation`.

Đăng ký class cấu hình bằng cách thêm `@ConfigurationPropertiesScan` vào class ứng dụng:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class SupportNotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(SupportNotificationApplication.class, args);
    }
}
```

Hoặc đăng ký riêng bằng `@EnableConfigurationProperties(SlackProperties.class)` trên một configuration class. Khi binding hoặc validation thất bại, ứng dụng nên dừng khởi động và báo tên property thiếu/sai; không khởi động với route mặc định không rõ ràng.

## Dùng profile để tách dev, staging và production

Spring profile giúp chọn cấu hình theo môi trường. Có thể giữ các thiết lập chung trong `application.yml`, rồi đặt route khác nhau trong `application-dev.yml`, `application-staging.yml` và `application-prod.yml`. Lưu ý map properties như `destinations` có thể được merge giữa các nguồn cấu hình: file profile ghi đè entry cùng key và có thể bổ sung key mới. Nếu mỗi môi trường phải có một tập route tách biệt hoàn toàn, hãy cấu hình rõ tập route đó ở nguồn có độ ưu tiên cao hoặc dùng cấu trúc cấu hình riêng để tránh vô tình giữ lại route từ profile mặc định.

Ví dụ `application-dev.yml`:

```yaml
notification:
  slack:
    delivery-mode: web-api
    destinations:
      development:
        team-id: ${SLACK_DEV_TEAM_ID}
        channel-id: ${SLACK_DEV_CHANNEL_ID}
```

Ví dụ `application-prod.yml`:

```yaml
notification:
  slack:
    delivery-mode: web-api
    destinations:
      production-critical:
        team-id: ${SLACK_PROD_TEAM_ID}
        channel-id: ${SLACK_PROD_ALERTS_CHANNEL_ID}
```

Chọn profile khi chạy bằng biến môi trường `SPRING_PROFILES_ACTIVE=prod` hoặc thiết lập tương ứng trên nền tảng triển khai. Tên biến môi trường được bind theo quy tắc relaxed binding của Spring Boot; dùng placeholder rõ ràng trong YAML giúp người đọc biết giá trị đến từ đâu.

Không nên đưa token production vào profile file đã commit. Profile chỉ quyết định route và hành vi môi trường; credential vẫn được inject từ secret manager hoặc biến môi trường được bảo vệ. Kiểm tra kỹ active profile trong log khởi động, nhưng tuyệt đối không log toàn bộ object `SlackProperties` vì object có thể chứa secret.

## Inject properties vào route resolver

Các service nghiệp vụ nên yêu cầu một route key như `production-critical`, thay vì tự đọc tên channel hoặc URL. Route resolver tìm cấu hình tương ứng và trả về destination đã được validate:

```java
import org.springframework.stereotype.Component;

@Component
public class SlackRouteResolver {
    private final SlackProperties properties;

    public SlackRouteResolver(SlackProperties properties) {
        this.properties = properties;
    }

    public SlackProperties.Destination resolve(String routeKey) {
        SlackProperties.Destination destination =
            properties.destinations().get(routeKey);

        if (destination == null) {
            throw new IllegalArgumentException(
                "Unknown Slack route: " + routeKey);
        }

        return destination;
    }
}
```

Không fallback sang channel mặc định khi route key không tồn tại. Một route sai phải được phát hiện rõ để tránh gửi cảnh báo production vào channel staging hoặc ngược lại. Nếu có default route, hãy chọn rõ ràng trong nghiệp vụ và ghi nhận route đã chọn trong log cùng correlation ID.

Ví dụ service gửi dùng Web API:

```java
public String send(String routeKey, String text) throws IOException, SlackApiException {
    SlackProperties.Destination destination = routeResolver.resolve(routeKey);

    MethodsClient methods = installationClientProvider
        .forTeam(destination.teamId());

    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(text));

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    return response.getTs();
}
```

`installationClientProvider` là thành phần nội bộ chọn `MethodsClient` theo installation. Ví dụ này minh họa cấu hình nhiều workspace; không nên dùng một bot token duy nhất nếu mỗi workspace có credential riêng. Route key phải được xác định bởi logic nghiệp vụ đáng tin cậy, không lấy tùy ý từ request bên ngoài.

## Quản lý nhiều workspace và installation

Với ứng dụng chỉ cài trong một workspace, một bot token trong secret manager và một tập channel ID có thể đủ. Với mô hình multi-tenant hoặc Enterprise Grid, mỗi installation có thể có token, team ID và chính sách riêng. Khi đó, cấu hình tĩnh chỉ nên chứa route key, team ID và metadata cần thiết; token nên được lưu trong installation store được mã hóa và truy xuất theo installation đã xác thực.

Luồng chọn client:

1. Nghiệp vụ chọn route key đã được cho phép.
2. Route resolver lấy `team_id` và `channel_id` của route.
3. Installation provider tìm credential tương ứng với team/workspace đó.
4. Provider tạo hoặc lấy `MethodsClient` được cache an toàn cho installation.
5. Sender gọi Web API bằng channel ID của route.

Không chọn token dựa trên `team_id` do client bên ngoài tự khai báo mà không xác minh quyền sở hữu tenant. Khi app bị gỡ cài đặt hoặc token bị thu hồi, đánh dấu installation không hợp lệ và ngừng gửi cho tới khi OAuth/cài đặt lại hoàn tất.

## Quy tắc đặt tên và tổ chức route

Route key là tên nội bộ nên ổn định, có ý nghĩa nghiệp vụ và không phụ thuộc tên hiển thị channel. Ví dụ:

| Route key | Ý nghĩa | Đích cấu hình |
| --- | --- | --- |
| `production-critical` | Cảnh báo production mức nghiêm trọng | Channel ID của nhóm on-call production |
| `production-deployments` | Kết quả triển khai production | Channel ID của nhóm release |
| `staging-notifications` | Thông báo staging | Channel ID của nhóm kiểm thử |

Không dùng route key như `#alerts` nếu tên channel có thể đổi. Đổi tên channel không cần đổi channel ID; chỉ cập nhật metadata hiển thị. Nếu channel bị lưu trữ hoặc route không còn hợp lệ, vô hiệu hóa route và yêu cầu người sở hữu xác nhận đích thay thế.

Với Incoming Webhook, route key có thể trỏ tới secret reference như `SLACK_PRODUCTION_WEBHOOK_URL`; không lưu giá trị URL thật trong YAML. Với Web API, route key trỏ tới team ID và channel ID, còn installation provider cung cấp bot token. Hai loại route nên được biểu diễn rõ để không truyền nhầm webhook URL vào Web API hoặc channel ID vào webhook payload.

## Bảo vệ secret và tránh rò rỉ cấu hình

Các giá trị sau phải được coi là bí mật:

- Bot token OAuth của Slack app.
- Incoming Webhook URL.
- Signing secret dùng để xác minh request từ Slack khi bật Events API hoặc interactivity.

Lưu các giá trị này trong secret manager hoặc secret store của nền tảng triển khai. Cấp quyền đọc secret theo service account tối thiểu cần thiết; tách secret giữa dev, staging và production; có quy trình luân chuyển và thu hồi khi nghi ngờ bị lộ.

Không log `SlackProperties`, không đưa token vào exception, metric label, trace attribute hoặc actuator endpoint. Khi log cấu hình, chỉ ghi mode, profile, route key và metadata không nhạy cảm. Nếu có endpoint hiển thị cấu hình runtime, phải loại bỏ toàn bộ credential trước khi trả response.

Không nhận webhook URL từ request của người dùng. Chỉ dùng URL được quản trị viên cấu hình trong secret store để tránh biến ứng dụng thành proxy gửi HTTP tới địa chỉ tùy ý. Tương tự, không cho người dùng gửi channel ID tùy ý rồi bỏ qua kiểm tra tenant, route allowlist và quyền người nhận.

## Kiểm thử binding và validation

`@ConfigurationProperties` có thể kiểm tra bằng `ApplicationContextRunner` hoặc `@SpringBootTest` với property test. Kiểm tra các trường hợp:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `delivery-mode=web-api`, bot token và route hợp lệ | Context khởi động thành công |
| Thiếu bot token ở mode Web API | Validation thất bại khi khởi động |
| Route Web API thiếu team ID hoặc channel ID | Validation thất bại, không gửi bằng default route ngầm định |
| `delivery-mode=incoming-webhook`, URL webhook hợp lệ | Context khởi động thành công |
| Incoming Webhook thiếu URL | Validation thất bại khi khởi động |
| Delivery mode không được hỗ trợ | Validation thất bại |
| Route key không tồn tại | Route resolver từ chối rõ ràng |
| Profile production đang active | Giá trị profile ghi đè entry cùng key; kiểm tra tập route hiệu lực sau khi merge |
| Secret không được cấp ở runtime | Ứng dụng báo property thiếu mà không in giá trị secret |
| Multi-tenant chọn nhầm installation | Provider từ chối token không thuộc workspace của route |

Unit test cho route resolver nên kiểm tra route hợp lệ, route không tồn tại và không có fallback ngoài ý muốn. Integration test có thể dùng Slack workspace thử nghiệm để xác minh channel ID và token thực sự khớp. Không dùng token production trong test hoặc log.

## Nguyên tắc triển khai

- Gom cấu hình Slack vào `@ConfigurationProperties` có kiểu dữ liệu và validation.
- Dùng profile để tách route dev, staging và production.
- Dùng route key nội bộ ổn định; truyền channel ID cho Web API và webhook URL cho Incoming Webhook theo đúng cơ chế.
- Lấy bot token, webhook URL và signing secret từ secret manager hoặc môi trường triển khai được bảo vệ.
- Không log object cấu hình có chứa secret hoặc đưa credential vào endpoint quan sát.
- Với nhiều workspace, gắn route với team/installation và lấy token từ installation store.
- Từ chối route không tồn tại; không tự chuyển sang channel mặc định.
- Validate cấu hình khi khởi động và kiểm thử cả binding, route resolution lẫn quyền Slack thực tế.

`@ConfigurationProperties` tạo một ranh giới cấu hình rõ ràng giữa môi trường, đích gửi và credential. Khi route key được ánh xạ tới đúng team/channel hoặc webhook secret, cấu hình được validate lúc khởi động và secret được quản lý riêng, ứng dụng Java/Spring sẽ giảm nguy cơ gửi nhầm workspace và dễ vận hành qua nhiều môi trường.
