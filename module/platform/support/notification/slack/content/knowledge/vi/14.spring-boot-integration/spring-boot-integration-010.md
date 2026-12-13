# Profile phát triển, kiểm thử và production với đích gửi tách biệt

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring thường chạy ở nhiều môi trường: phát triển trên máy lập trình viên, kiểm thử tự động hoặc staging, và production. Mỗi môi trường phải gửi cảnh báo tới đúng Slack workspace và channel của nó. Nếu cùng dùng một bot token hoặc channel ID cho mọi môi trường, log thử nghiệm có thể xuất hiện trong channel production, còn cảnh báo thật có thể bị gửi nhầm vào nơi ít người theo dõi.

Spring Boot Profiles cho phép nạp cấu hình riêng theo môi trường. Kết hợp profile với `@ConfigurationProperties`, ứng dụng có thể quản lý bot token, team ID, channel ID và Incoming Webhook URL theo từng môi trường, đồng thời kiểm tra cấu hình trước khi gửi. Thiết kế cần fail closed: khi profile hoặc route không rõ ràng, ứng dụng không tự chọn một đích thay thế.

## Mục tiêu tách biệt giữa các môi trường

Mỗi môi trường nên có Slack installation và đích nhận riêng, phù hợp với chính sách vận hành:

| Môi trường | Mục đích | Đích Slack gợi ý | Hành vi gửi |
| --- | --- | --- | --- |
| `dev` | Phát triển tính năng và debug | Workspace/channel dành cho nhóm phát triển | Có thể bật gửi để kiểm tra thủ công; dữ liệu phải là dữ liệu thử nghiệm |
| `test` | Unit test và integration test | Mặc định dùng mock; nếu cần kiểm thử thật thì dùng workspace/channel thử nghiệm riêng | Không gửi Slack thật trong unit test; integration test bật có kiểm soát |
| `prod` | Cảnh báo vận hành thật | Workspace/channel production do nhóm vận hành quản lý | Chỉ bật với credential và route production đã xác minh |

Tách riêng ít nhất các giá trị sau:

- Bot token hoặc installation credential.
- Team ID và channel ID cho Web API.
- Incoming Webhook URL nếu dùng webhook.
- Route key và chính sách bật/tắt gửi.
- Signing secret nếu ứng dụng nhận Events API hoặc interactivity.

Không dùng một tên channel như `#alerts` làm định danh xuyên môi trường. Tên channel có thể trùng hoặc đổi; channel ID cùng workspace context mới xác định đích gửi. Với Web API, token phải thuộc đúng installation của workspace đích. Với Incoming Webhook, mỗi URL được gắn với một đích nhận cụ thể.

## Cấu hình chung trong `application.yml`

File chung chỉ chứa thiết lập không nhạy cảm và mặc định an toàn. Ví dụ:

```yaml
spring:
  application:
    name: support-notification

notification:
  slack:
    enabled: false
    delivery-mode: web-api
```

Mặc định `enabled: false` giúp ứng dụng không gửi Slack khi chưa chọn profile môi trường. Không khai báo channel production làm fallback trong file chung. Nếu profile không được kích hoạt hoặc cấu hình đích thiếu, sender phải từ chối gửi.

## Cấu hình riêng cho development

Tạo `application-dev.yml` để bind credential và route dành riêng cho phát triển:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: web-api
    bot-token: ${SLACK_DEV_BOT_TOKEN}
    destinations:
      alerts:
        team-id: ${SLACK_DEV_TEAM_ID}
        channel-id: ${SLACK_DEV_ALERTS_CHANNEL_ID}
```

Khi chạy local, đặt biến môi trường `SLACK_DEV_BOT_TOKEN`, `SLACK_DEV_TEAM_ID` và `SLACK_DEV_ALERTS_CHANNEL_ID` trong môi trường phát triển hoặc secret store cục bộ được bảo vệ. Không commit giá trị token thật vào repository.

Nếu dùng Incoming Webhook trong dev, có thể đổi mode và dùng URL riêng:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: incoming-webhook
    destinations:
      alerts:
        webhook-url: ${SLACK_DEV_WEBHOOK_URL}
```

Không đưa webhook URL production vào máy lập trình viên. Webhook URL là credential có thể gửi tin vào channel được liên kết.

## Cấu hình riêng cho test

Trong `application-test.yml`, mặc định tắt gửi thật:

```yaml
notification:
  slack:
    enabled: false
```

Unit test nên mock interface gửi Slack hoặc dùng fake adapter để xác minh route, payload và cách xử lý lỗi mà không gọi Slack. Nếu cần integration test thật, tạo profile riêng như `slack-integration-test` với bot token, workspace và channel thử nghiệm được cấp riêng. Chỉ bật profile đó trong pipeline hoặc môi trường kiểm thử có kiểm soát.

Ví dụ cấu hình integration test:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: web-api
    bot-token: ${SLACK_IT_BOT_TOKEN}
    destinations:
      alerts:
        team-id: ${SLACK_IT_TEAM_ID}
        channel-id: ${SLACK_IT_CHANNEL_ID}
```

Không dùng profile test để tham chiếu biến môi trường production. Trong CI, nếu secret integration test không được cấp, integration test phải được bỏ qua hoặc thất bại rõ ràng theo chính sách pipeline; không tự chuyển sang credential mặc định.

## Cấu hình riêng cho production

Tạo `application-prod.yml` với credential và channel production:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: web-api
    bot-token: ${SLACK_PROD_BOT_TOKEN}
    destinations:
      alerts:
        team-id: ${SLACK_PROD_TEAM_ID}
        channel-id: ${SLACK_PROD_ALERTS_CHANNEL_ID}
```

Credential production chỉ được cấp cho service account hoặc workload production. Secret manager nên kiểm soát quyền đọc, audit và luân chuyển token. Nếu dùng Incoming Webhook, thay bot token bằng `${SLACK_PROD_WEBHOOK_URL}` và chỉ lưu URL trong secret store.

Không copy nguyên `application-prod.yml` vào môi trường dev để “thử nhanh”. Nếu cần xác minh production, dùng quy trình smoke test có phê duyệt, payload vô hại và channel kiểm tra được chỉ định.

## Chọn profile khi khởi chạy

Spring Boot tự nạp file `application-{profile}.yml` khi profile tương ứng active. Có thể chọn profile qua biến môi trường:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar support-notification.jar
```

Trên môi trường production, nền tảng triển khai đặt `SPRING_PROFILES_ACTIVE=prod` và cấp đúng secret production. Không hard-code `spring.profiles.active` trong file profile-specific. Profile nên được chọn từ cấu hình deployment để người vận hành biết workload đang chạy theo môi trường nào.

Chỉ nên có một profile đại diện môi trường đang hoạt động trong một deployment, chẳng hạn `dev`, `test` hoặc `prod`. Các profile kỹ thuật bổ sung có thể được dùng nếu cần, nhưng tránh bật đồng thời `dev` và `prod` vì các nguồn cấu hình có thể ghi đè lẫn nhau.

## Hiểu độ ưu tiên và việc merge cấu hình

Spring Boot tổng hợp nhiều nguồn cấu hình theo thứ tự ưu tiên. File profile-specific thường ghi đè giá trị tương ứng trong file chung. Tuy nhiên, cấu trúc map như `destinations` có thể được merge theo key giữa các nguồn thay vì thay toàn bộ map. Nếu một profile chỉ định một phần của route, các field còn lại có thể được kế thừa từ nguồn cấu hình có độ ưu tiên thấp hơn.

Điều này tạo rủi ro khi route production và dev dùng cùng key. Ví dụ, profile production ghi đè `channel-id` nhưng bỏ sót `team-id`; ứng dụng có thể giữ lại team ID từ file chung. Vì vậy:

- Không đặt destination cụ thể trong `application.yml` nếu destination phải khác nhau theo môi trường.
- Mỗi profile gửi thật phải khai báo đầy đủ các field bắt buộc của route: team ID, channel ID và credential tương ứng.
- Dùng cùng route key như `alerts` chỉ khi tất cả field của entry đó được khai báo rõ trong từng profile.
- Kiểm tra cấu hình hiệu lực sau khi Spring merge các property source, không chỉ đọc riêng file YAML.
- Tránh kích hoạt đồng thời nhiều profile môi trường trong một workload.

Nếu cần thay thế toàn bộ danh sách route thay vì merge, có thể dùng cấu trúc cấu hình phù hợp hơn, một nguồn cấu hình duy nhất theo deployment hoặc logic chọn route được kiểm soát. Không dựa vào giả định rằng khai báo một map mới sẽ tự động xóa mọi entry của map cũ.

## Bind profile vào `@ConfigurationProperties`

Có thể dùng một lớp properties cho tất cả môi trường:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.util.Map;

@Validated
@ConfigurationProperties(prefix = "notification.slack")
public record SlackProperties(
    boolean enabled,
    String deliveryMode,
    String botToken,
    Map<String, Destination> destinations
) {
    public record Destination(
        String teamId,
        String channelId,
        String webhookUrl
    ) {}
}
```

Đăng ký bằng `@ConfigurationPropertiesScan` trên class ứng dụng hoặc `@EnableConfigurationProperties(SlackProperties.class)` trong configuration class. Với ứng dụng production, bổ sung Bean Validation hoặc validator riêng để kiểm tra mode và các field bắt buộc. Ví dụ, nếu `enabled=true` và `deliveryMode=web-api`, phải có bot token và ít nhất một destination có team ID cùng channel ID. Nếu `deliveryMode=incoming-webhook`, mỗi destination phải có webhook URL hợp lệ. Khi `enabled=false`, không bắt buộc cung cấp credential gửi.

Một validator có điều kiện có thể được gọi lúc khởi động:

```java
public void validateForSending(SlackProperties properties) {
    if (!properties.enabled()) {
        return;
    }

    if ("web-api".equalsIgnoreCase(properties.deliveryMode())) {
        requireText(properties.botToken(), "notification.slack.bot-token");
        requireNonEmpty(properties.destinations(), "notification.slack.destinations");
        properties.destinations().forEach((key, destination) -> {
            requireText(destination.teamId(), "destinations." + key + ".team-id");
            requireText(destination.channelId(), "destinations." + key + ".channel-id");
        });
        return;
    }

    if ("incoming-webhook".equalsIgnoreCase(properties.deliveryMode())) {
        requireNonEmpty(properties.destinations(), "notification.slack.destinations");
        properties.destinations().forEach((key, destination) ->
            requireText(destination.webhookUrl(), "destinations." + key + ".webhook-url"));
        return;
    }

    throw new IllegalStateException("Unsupported Slack delivery mode");
}
```

`requireText` và `requireNonEmpty` là hàm kiểm tra nội bộ cần triển khai. Validator không nên đưa giá trị secret vào thông báo lỗi; chỉ nêu tên property bị thiếu. Khi cấu hình không hợp lệ, dừng khởi động hoặc giữ sender disabled thay vì tự chọn route khác.

## Route resolver không được tự fallback giữa môi trường

Service nghiệp vụ nên chọn route key đã được định nghĩa, ví dụ `alerts`. Route resolver lấy destination từ properties và từ chối key không tồn tại:

```java
public SlackProperties.Destination resolve(String routeKey) {
    if (!properties.enabled()) {
        throw new SlackNotificationsDisabledException();
    }

    SlackProperties.Destination destination = properties.destinations().get(routeKey);
    if (destination == null) {
        throw new IllegalArgumentException("Unknown Slack route: " + routeKey);
    }

    return destination;
}
```

Không tự fallback từ `alerts` sang `default-channel`, không dùng channel ID của dev khi route production thiếu và không nhận channel ID tùy ý từ request bên ngoài. Nếu có fallback nghiệp vụ, khai báo route fallback riêng theo profile, kiểm tra quyền người nhận và ghi lại lý do chuyển route.

Với Web API, installation client provider cần bảo đảm bot token thuộc workspace tương ứng với `teamId`. Có thể kiểm tra `auth.test` trong smoke test hoặc health verification có kiểm soát rồi so sánh team ID Slack trả về với team ID cấu hình. Không coi việc cấu hình team ID trong YAML là bằng chứng token thực sự thuộc workspace đó.

## Tách profile cho Incoming Webhooks và Web API

Hai phương thức gửi có yêu cầu cấu hình khác nhau:

| Cơ chế | Cấu hình theo profile | Đích gửi |
| --- | --- | --- |
| Incoming Webhook | URL riêng cho từng môi trường và từng channel đã cấu hình | URL gắn với channel trong Slack app |
| Web API | Bot token/installation, team ID và channel ID riêng | Channel ID truyền vào `chat.postMessage` |

Không đưa webhook URL vào tham số channel của Web API. Không giả định có thể đổi đích của Incoming Webhook bằng trường `channel` trong payload. Với Web API, dùng `channel_id` đã xác minh; với webhook, chọn secret URL theo route key.

## Kiểm thử từng profile

Kiểm thử cấu hình hiệu lực trước khi triển khai:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Không active profile gửi thật | Slack sender disabled; không có route production mặc định |
| Active `dev` | Token và destination dev được bind |
| Active `test` | Sender bị disable hoặc dùng mock adapter |
| Active `slack-integration-test` | Chỉ dùng workspace và channel thử nghiệm riêng |
| Active `prod` | Token và channel production được bind từ secret/config production |
| Thiếu token khi sender enabled | Validation thất bại khi khởi động |
| Thiếu channel ID hoặc team ID | Validation thất bại; không fallback |
| Route key không tồn tại | Resolver từ chối trước khi gọi Slack |
| Hai profile môi trường cùng active | Deployment validation phát hiện cấu hình mơ hồ hoặc bị cấm |
| Token thuộc workspace khác channel route | Smoke test/installation verification báo lỗi và chặn gửi |
| Profile-specific map thiếu một field | Test cấu hình hiệu lực phát hiện field bị kế thừa ngoài ý muốn |

Có thể dùng `@ActiveProfiles("test")` cho unit test và inject mock `SlackSender`. Với integration test, chỉ dùng credential của workspace thử nghiệm; kiểm tra message đến đúng channel, rồi dọn dữ liệu test theo chính sách workspace. Không dùng production channel làm đích test.

## Checklist triển khai

- [ ] `application.yml` không chứa token, webhook URL hoặc channel production mặc định.
- [ ] Mỗi profile gửi thật có bot token/installation và destination riêng.
- [ ] `test` mặc định mock hoặc disabled; integration test có workspace riêng.
- [ ] Chỉ một profile môi trường được chọn cho mỗi deployment.
- [ ] Kiểm tra map merge và property source precedence trong cấu hình hiệu lực.
- [ ] Validation từ chối cấu hình thiếu token, team ID, channel ID hoặc webhook URL.
- [ ] Route resolver không fallback sang đích của môi trường khác.
- [ ] Secret manager phân quyền và tách biệt credential dev/test/prod.
- [ ] Smoke test xác minh token và workspace trước khi bật gửi production.
- [ ] Log chỉ ghi profile, route key và kết quả; không ghi credential hoặc payload nhạy cảm.

Tách Slack profile theo môi trường giúp ứng dụng Java/Spring gửi cảnh báo tới đúng workspace và đúng nhóm chịu trách nhiệm. Khi file chung có mặc định an toàn, từng profile khai báo đầy đủ đích gửi và credential riêng, còn route resolver từ chối mọi cấu hình mơ hồ, hệ thống sẽ giảm đáng kể nguy cơ thông báo thử nghiệm lọt vào production hoặc cảnh báo thật bị gửi sai nơi.
