# Đọc token, webhook URL từ biến môi trường hoặc kho bí mật

Ứng dụng Java/Spring cần credential để gửi thông báo và nhận sự kiện từ Slack. Các giá trị như Bot Token, Incoming Webhook URL, Signing Secret và App-level Token đều phải được cấp từ cấu hình bên ngoài ứng dụng, chẳng hạn biến môi trường, secret được mount vào container hoặc dịch vụ quản lý bí mật. Không đặt giá trị thật trong mã nguồn, `application.yml`, file profile được commit hay Docker image.

Spring Boot hỗ trợ bind biến môi trường và các nguồn cấu hình bên ngoài vào `@ConfigurationProperties`. Với secret store, có thể dùng tích hợp của nền tảng hoặc Spring Cloud Vault để nạp bí mật lúc khởi động. Thiết kế tốt cần phân biệt loại credential, chỉ yêu cầu secret mà tính năng đang bật cần dùng, kiểm tra cấu hình sớm và tránh làm lộ giá trị trong log, exception hoặc endpoint quản trị.

## 1. Phân biệt các loại credential Slack

Không gom mọi bí mật vào một biến `SLACK_TOKEN`. Mỗi credential có mục đích và phạm vi khác nhau:

| Credential | Dùng để làm gì? | Ví dụ tên biến môi trường | Khi nào cần? |
|---|---|---|---|
| Bot Token | Gọi Slack Web API với quyền của bot trong installation | `SLACK_BOT_TOKEN` | Gửi message bằng `chat.postMessage`, upload file hoặc gọi method cần bot token |
| Incoming Webhook URL | Gửi payload một chiều đến channel đã cấu hình | `SLACK_WEBHOOK_URL` | Gửi thông báo bằng Incoming Webhooks |
| Signing Secret | Xác minh chữ ký request HTTP do Slack gửi đến | `SLACK_SIGNING_SECRET` | Nhận Events API hoặc interaction qua HTTP |
| App-level Token | Mở kết nối Socket Mode | `SLACK_APP_TOKEN` | Nhận event qua WebSocket khi dùng Socket Mode; cần scope `connections:write` |
| OAuth Client Secret | Tham gia quy trình OAuth installation | `SLACK_CLIENT_SECRET` | Chỉ khi ứng dụng triển khai OAuth flow |

Bot Token thường có tiền tố `xoxb-`, App-level Token thường có tiền tố `xapp-`; Signing Secret và Webhook URL không nên được nhận diện chỉ bằng tiền tố. Tiền tố chỉ giúp người vận hành nhận biết loại giá trị, không thay thế việc đặt tên cấu hình rõ ràng.

Các credential không thể thay thế cho nhau. Bot Token dùng để gọi Web API; Webhook URL là đích gửi đã được Slack cấu hình; Signing Secret dùng xác minh nguồn request đến; App-level Token dùng mở Socket Mode. Nếu ứng dụng chỉ gửi Incoming Webhook, không cần cấp Bot Token hoặc Signing Secret chỉ để gửi message.

## 2. Đưa cấu hình không nhạy cảm vào `application.yml`

File cấu hình trong repository chỉ nên khai báo hành vi của ứng dụng, tên property và cờ bật/tắt tính năng. Không điền giá trị credential thật.

Ví dụ:

```yaml
slack:
  enabled: true
  delivery-mode: WEBHOOK
  http-events-enabled: false
  socket-mode-enabled: false
```

Khi chạy production bằng Web API và nhận Events API qua HTTP, cấu hình có thể là:

```yaml
slack:
  enabled: true
  delivery-mode: WEB_API
  http-events-enabled: true
  socket-mode-enabled: false
```

Các secret được cung cấp riêng từ môi trường chạy. Nếu dùng profile `application-dev.yml`, `application-staging.yml` và `application-prod.yml`, các file này có thể chọn `delivery-mode`, timeout hoặc cờ tính năng, nhưng không chứa token hay webhook URL thật.

Không tạo một giá trị mặc định giả có vẻ hợp lệ cho token hoặc URL. Cấu hình placeholder có thể khiến ứng dụng khởi động rồi chỉ thất bại khi gửi thông báo. Hãy để secret thiếu được phát hiện trong bước kiểm tra cấu hình trước khi bật tính năng.

## 3. Đọc secret từ biến môi trường

Spring Boot hỗ trợ relaxed binding: biến môi trường viết hoa, dùng dấu gạch dưới có thể ánh xạ vào property dạng dấu chấm và kebab-case. Ví dụ:

| Biến môi trường | Property Spring |
|---|---|
| `SLACK_BOT_TOKEN` | `slack.bot-token` |
| `SLACK_WEBHOOK_URL` | `slack.webhook-url` |
| `SLACK_SIGNING_SECRET` | `slack.signing-secret` |
| `SLACK_APP_TOKEN` | `slack.app-token` |
| `SLACK_ENABLED` | `slack.enabled` |
| `SLACK_DELIVERY_MODE` | `slack.delivery-mode` |

Không cần ghi các secret vào YAML bằng placeholder nếu nền tảng đã inject biến môi trường tương ứng. Spring Boot có thể bind trực tiếp các biến này vào `@ConfigurationProperties`.

Ví dụ đặt biến trong cấu hình chạy local/IDE:

```text
SLACK_ENABLED=true
SLACK_DELIVERY_MODE=WEB_API
SLACK_BOT_TOKEN=<secret lấy từ Slack app installation>
SLACK_HTTP_EVENTS_ENABLED=true
SLACK_SIGNING_SECRET=<Signing Secret của Slack app>
SLACK_SOCKET_MODE_ENABLED=false
```

Các chuỗi trong dấu `<...>` chỉ là chỗ giữ chỗ, không phải giá trị dùng được. Không đưa giá trị thật vào tài liệu, ảnh chụp màn hình, script được commit hoặc lệnh được lưu trong lịch sử shell dùng chung.

### Ưu điểm và giới hạn của biến môi trường

Biến môi trường dễ tích hợp với Docker, Kubernetes, CI/CD và hầu hết nền tảng cloud. Quyền cấp biến có thể gắn với deployment hoặc service account. Tuy nhiên, biến môi trường vẫn tồn tại trong môi trường tiến trình; người có quyền truy cập máy/container hoặc công cụ chẩn đoán có thể đọc được chúng. Dump tiến trình, crash report hoặc lệnh debug in toàn bộ environment cũng có thể làm lộ secret.

Với môi trường production, nên dùng secret manager hoặc cơ chế mount secret có kiểm soát nếu nền tảng hỗ trợ. Biến môi trường vẫn phù hợp cho một số deployment, nhưng cần giới hạn quyền truy cập runtime và tránh in toàn bộ cấu hình khi debug.

## 4. Bind cấu hình bằng `@ConfigurationProperties`

Không gọi `System.getenv()` rải rác trong nhiều service. Hãy gom cấu hình Slack vào một object có kiểu dữ liệu để dễ kiểm tra, kiểm thử và thay đổi theo môi trường.

Ví dụ với Spring Boot 3 và Java record:

```java
package com.example.notification.slack.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
        boolean enabled,
        DeliveryMode deliveryMode,
        String webhookUrl,
        String botToken,
        boolean httpEventsEnabled,
        String signingSecret,
        boolean socketModeEnabled,
        String appToken) {

    public enum DeliveryMode {
        WEBHOOK,
        WEB_API
    }

    public void validate() {
        if (!enabled) {
            return;
        }

        if (deliveryMode == null) {
            throw new IllegalStateException(
                "slack.delivery-mode must be configured when Slack is enabled");
        }

        if (deliveryMode == DeliveryMode.WEBHOOK) {
            require(webhookUrl, "SLACK_WEBHOOK_URL");
        }

        if (deliveryMode == DeliveryMode.WEB_API) {
            require(botToken, "SLACK_BOT_TOKEN");
        }

        if (httpEventsEnabled) {
            require(signingSecret, "SLACK_SIGNING_SECRET");
        }

        if (socketModeEnabled) {
            require(appToken, "SLACK_APP_TOKEN");
        }
    }

    private static void require(String value, String propertyName) {
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Required Slack secret is missing: " + propertyName);
        }
    }
}
```

Đăng ký record bằng `@ConfigurationPropertiesScan` trên class ứng dụng:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class NotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(NotificationApplication.class, args);
    }
}
```

Sau đó kiểm tra cấu hình khi khởi động:

```java
@Configuration
class SlackStartupConfiguration {

    @Bean
    ApplicationRunner validateSlackProperties(SlackProperties properties) {
        return args -> properties.validate();
    }
}
```

Ví dụ này minh họa cách kiểm tra có điều kiện: nếu chỉ dùng Incoming Webhook thì cần `SLACK_WEBHOOK_URL`; nếu dùng Web API thì cần Bot Token; nếu bật HTTP Events API thì cần Signing Secret; nếu bật Socket Mode thì cần App-level Token. Nếu ứng dụng có nhiều luồng đồng thời, hãy mở rộng validator theo từng tính năng. Không bắt buộc mọi secret phải tồn tại trong mọi môi trường.

Trong hệ thống cần fail-fast trước khi tạo client phụ thuộc token, có thể chuyển kiểm tra vào constructor/validator của configuration properties hoặc một bean validation chuyên biệt chạy trong giai đoạn khởi tạo. Điều quan trọng là không để một secret bắt buộc bị thiếu rồi chỉ phát hiện khi có sự kiện thật.

## 5. Ví dụ `application.yml` và tên biến môi trường

File YAML có thể giữ các cờ và chế độ hoạt động; secret được inject qua biến môi trường:

```yaml
slack:
  enabled: ${SLACK_ENABLED:false}
  delivery-mode: ${SLACK_DELIVERY_MODE:WEBHOOK}
  http-events-enabled: ${SLACK_HTTP_EVENTS_ENABLED:false}
  socket-mode-enabled: ${SLACK_SOCKET_MODE_ENABLED:false}
  webhook-url: ${SLACK_WEBHOOK_URL:}
  bot-token: ${SLACK_BOT_TOKEN:}
  signing-secret: ${SLACK_SIGNING_SECRET:}
  app-token: ${SLACK_APP_TOKEN:}
```

Các mặc định rỗng ở đây chỉ giúp ứng dụng bind được cấu hình khi tính năng Slack tắt. Validator sẽ từ chối khởi động nếu Slack được bật mà credential tương ứng chưa có. Không dùng mặc định rỗng như cách che giấu lỗi cấu hình trong production.

Ví dụ, deployment chỉ gửi webhook cần đặt `SLACK_ENABLED=true`, `SLACK_DELIVERY_MODE=WEBHOOK` và `SLACK_WEBHOOK_URL`. Không cần đặt `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET` hoặc `SLACK_APP_TOKEN` nếu các tính năng liên quan đã tắt.

## 6. Nạp secret từ file mount bằng Spring Config Data

Một lựa chọn khác là để nền tảng mount từng secret thành file trong container. Spring Boot hỗ trợ `configtree:` để đọc file trong một thư mục như một nguồn property.

Khai báo trong `application.yml`:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"

slack:
  enabled: true
  delivery-mode: WEB_API
  http-events-enabled: true
  socket-mode-enabled: false
```

Thư mục mount có thể có các file:

```text
/run/secrets/
  slack.bot-token
  slack.signing-secret
```

Tên file trở thành key cấu hình; nội dung file là value. Ví dụ, file `slack.bot-token` được bind vào `slack.bot-token`. Nhờ vậy, code vẫn dùng cùng `SlackProperties`, dù secret đến từ file mount hay biến môi trường.

`optional:` chỉ làm cho việc import thư mục không tồn tại không gây lỗi ngay tại bước nạp config. Nó không có nghĩa secret bắt buộc có thể bị bỏ qua. Validator vẫn phải fail-fast nếu tính năng đang bật mà file chứa secret cần thiết không được mount.

File secret cần có quyền đọc tối thiểu cho user chạy ứng dụng. Không tạo bản sao file secret vào thư mục làm việc, image layer, log hoặc artifact. Nếu nền tảng hỗ trợ tmpfs hoặc cơ chế mount secret an toàn, hãy dùng theo hướng dẫn của nền tảng.

## 7. Dùng secret manager hoặc Vault

Với hệ thống production, secret manager tập trung giúp kiểm soát quyền truy cập, audit, xoay vòng và phân phối credential theo workload. Các lựa chọn phổ biến gồm HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager hoặc secret store của nền tảng triển khai.

Spring Cloud Vault có thể tích hợp Vault vào Spring Boot thông qua Config Data. Ví dụ cấu hình ở mức khái niệm:

```yaml
spring:
  config:
    import: "vault://"
```

Để dùng được, dự án cần dependency Spring Cloud Vault phù hợp với phiên bản Spring Boot/Spring Cloud đang dùng, cấu hình endpoint Vault và phương thức xác thực. Không đặt Vault token, cloud access key hoặc credential bootstrap trong `application.yml`. Ưu tiên workload identity, Kubernetes auth, cloud IAM role hoặc cơ chế xác thực ngắn hạn do nền tảng cấp.

Secret manager có thể cung cấp secret trực tiếp vào Environment của Spring hoặc mount thành file. Hãy chọn một cách phân phối thống nhất và giữ nguyên tên property mà `SlackProperties` đang bind. Tài liệu của từng provider quyết định cú pháp import, authentication và cách refresh; không sao chép cấu hình của provider khác.

### Tách secret theo môi trường và ứng dụng

Không dùng cùng một Slack Bot Token hoặc Webhook URL cho development, staging và production. Mỗi môi trường nên có Slack app/installation, channel đích và secret riêng. Đặt tên secret thể hiện môi trường và mục đích, ví dụ:

```text
/notification/slack/dev/bot-token
/notification/slack/staging/bot-token
/notification/slack/prod/bot-token
/notification/slack/prod/webhook-url
/notification/slack/prod/signing-secret
```

Tên đường dẫn chỉ là quy ước minh họa. Quyền đọc cần gắn với service account của đúng môi trường; job staging không được đọc secret production. Không cấp quyền đọc toàn bộ secret store cho mọi developer hoặc workload.

## 8. Không ghi secret vào log hoặc endpoint quản trị

Một lỗi phổ biến là in toàn bộ object properties để debug. Nếu object chứa token và webhook URL, log sẽ trở thành nơi lưu credential ngoài ý muốn.

Các quy tắc cần áp dụng:

- Không gọi `log.info("Slack config: {}", properties)` nếu object có trường secret.
- Không đưa token hoặc URL vào exception message, trace attribute, metric label, audit event hoặc health detail.
- Không bật debug HTTP wire logging cho request Slack trong production nếu log có thể chứa `Authorization` header hoặc webhook URL.
- Không in toàn bộ `System.getenv()` hoặc `Environment` khi chẩn đoán.
- Không trả credential qua REST endpoint quản trị hoặc trang cấu hình.
- Che giá trị nhạy cảm trong log đã được phê duyệt; tốt nhất chỉ log tên property và trạng thái `configured/missing`.

Nếu dùng Spring Boot Actuator, chỉ expose endpoint cần thiết và bảo vệ bằng authentication/network policy. Có thể đặt rõ chế độ không hiển thị giá trị cho các endpoint cấu hình:

```yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

Không mở `/actuator/env` hoặc `/actuator/configprops` công khai để tiện debug. Dù giá trị đã được che, endpoint vẫn có thể tiết lộ tên property, cấu trúc cấu hình và thông tin vận hành; chỉ cấp quyền truy cập cho người cần thiết.

## 9. Bảo vệ CI/CD và container

Pipeline chỉ nên cấp secret cho job cần dùng. Các bước build, test và tạo image thường không cần Slack production credential. Chỉ bước deploy hoặc runtime workload được phép đọc secret của môi trường tương ứng.

Trong Docker/Kubernetes và CI/CD:

- Không dùng `ARG` hoặc `ENV` trong Dockerfile để đóng gói credential vào image.
- Không đưa secret vào build log, command line được lưu lịch sử hoặc artifact.
- Không commit `.env`, file secret YAML hoặc file cấu hình có giá trị thật.
- Dùng secret variable có masking trong CI, nhưng không xem masking là thay thế cho phân quyền.
- Ưu tiên workload identity hoặc secret volume/manager hơn credential dài hạn được lưu trong pipeline.
- Giới hạn service account chỉ đọc secret của môi trường tương ứng.
- Tách quyền đọc secret production khỏi developer workflow và job pull request không đáng tin cậy.
- Không dump toàn bộ environment khi container khởi động thất bại.

Ví dụ Compose local có thể tham chiếu biến môi trường đã được cung cấp bên ngoài:

```yaml
services:
  notification-service:
    image: example/notification-service:latest
    environment:
      SLACK_ENABLED: "true"
      SLACK_DELIVERY_MODE: "WEB_API"
      SLACK_BOT_TOKEN: ${SLACK_BOT_TOKEN}
```

Đây chỉ là ví dụ cho môi trường local/dev. File `.env` chứa giá trị thật phải được giữ ngoài Git và bảo vệ quyền truy cập. Với production, dùng cơ chế secret của nền tảng thay vì phân phối file `.env` thủ công.

## 10. Xoay vòng và thu hồi credential

Credential có thể bị lộ, hết hiệu lực, thay đổi scope hoặc bị thu hồi khi app được cài lại. Cần có quy trình xoay vòng theo từng loại:

1. Tạo hoặc cấp credential mới qua Slack app/installation hoặc secret manager theo quy trình được phê duyệt.
2. Ghi giá trị mới vào đúng secret path hoặc biến môi trường của môi trường cần thay đổi.
3. Triển khai lại hoặc refresh cấu hình theo cơ chế runtime đang hỗ trợ.
4. Kiểm tra kết nối bằng smoke test tới channel sandbox hoặc đích thử nghiệm được phê duyệt.
5. Xác nhận ứng dụng dùng credential mới và không còn workload phụ thuộc giá trị cũ.
6. Thu hồi credential cũ khi đã chuyển đổi an toàn; nếu bị lộ, thu hồi khẩn cấp theo quy trình sự cố.

Không giả định thay secret trong Vault hoặc Kubernetes Secret sẽ tự động cập nhật object `@ConfigurationProperties` đang nằm trong bộ nhớ. Nhiều ứng dụng chỉ đọc cấu hình lúc khởi động. Nếu cần refresh không restart, phải thiết kế rõ cơ chế reload, cập nhật Slack client và đồng bộ giữa các instance. Nếu chưa có cơ chế đó, hãy triển khai rolling restart có kiểm soát.

Webhook URL, Bot Token, App-level Token, Signing Secret và OAuth Client Secret có vòng đời khác nhau. Thực hiện xoay vòng theo khả năng Slack và provider đang dùng; không thay một loại bằng loại khác.

## 11. Kiểm tra cấu hình khi khởi động

Ứng dụng nên fail-fast nếu Slack được bật nhưng thiếu credential bắt buộc. Ngược lại, nếu tính năng Slack tắt trong một môi trường, việc không có credential Slack không nên khiến ứng dụng không liên quan thất bại.

Một kiểm tra startup tốt cần:

- Kiểm tra delivery mode đã được khai báo.
- Kiểm tra `webhook-url` nếu gửi bằng Incoming Webhook.
- Kiểm tra `bot-token` nếu gửi bằng Slack Web API.
- Kiểm tra `signing-secret` nếu nhận HTTP Events API hoặc interaction request.
- Kiểm tra `app-token` nếu bật Socket Mode.
- Kiểm tra định dạng URL webhook là HTTPS và thuộc endpoint Slack được phép theo chính sách ứng dụng.
- Không in giá trị secret khi báo thiếu hoặc sai cấu hình.
- Không tự chuyển sang credential của môi trường khác khi cấu hình hiện tại thiếu.

Nếu ứng dụng hỗ trợ nhiều delivery mode đồng thời, validator nên kiểm tra từng tính năng bật thay vì chỉ một mode chính. Ví dụ service có thể dùng Web API để gửi message, HTTP Events API để nhận callback và Socket Mode ở môi trường dev; khi đó Bot Token, Signing Secret và App-level Token đều có thể cần.

## 12. Kiểm thử việc nạp và bảo vệ secret

Kiểm thử cấu hình không cần gửi token thật vào log hoặc test report. Có thể dùng giá trị giả không có khả năng xác thực với Slack trong unit test:

- Biến `SLACK_BOT_TOKEN` được bind vào `slack.bot-token`.
- `SLACK_WEBHOOK_URL` được bind đúng và validator yêu cầu nó khi `delivery-mode=WEBHOOK`.
- `SLACK_SIGNING_SECRET` chỉ bắt buộc khi HTTP Events API được bật.
- `SLACK_APP_TOKEN` chỉ bắt buộc khi Socket Mode được bật.
- Khi `slack.enabled=false`, ứng dụng có thể khởi động mà không có Slack secret.
- Khi Slack bật nhưng thiếu credential cần thiết, ứng dụng dừng khởi động với thông báo chỉ nêu tên property.
- Nguồn configtree hoặc secret manager bind vào cùng property như biến môi trường.
- Secret không xuất hiện trong log, exception, Actuator response, test snapshot hoặc CI artifact.
- Thay credential theo quy trình không làm ứng dụng tiếp tục dùng giá trị cũ ngoài dự kiến.

Ví dụ unit test validator:

```java
@Test
void webhookModeRequiresWebhookUrl() {
    SlackProperties properties = new SlackProperties(
        true,
        SlackProperties.DeliveryMode.WEBHOOK,
        " ",
        null,
        false,
        null,
        false,
        null
    );

    assertThrows(IllegalStateException.class, properties::validate);
}
```

Test dùng chuỗi trống thay cho credential thật. Không lưu secret thật trong test fixture hoặc test report.

## 13. Lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đặt token trong `application-prod.yml` rồi commit | Secret bị lưu trong Git và mọi bản sao repository | Thu hồi/rotate credential, xóa khỏi lịch sử theo quy trình và chuyển sang secret store |
| Dùng chung Bot Token giữa dev và production | Test có thể gửi vào workspace thật; phạm vi lộ credential lớn | Tách app/installation và secret theo môi trường |
| Dùng Bot Token thay Signing Secret | Không xác minh được request HTTP của Slack | Dùng `SLACK_SIGNING_SECRET` riêng |
| Dùng App-level Token để gọi `chat.postMessage` | Sai loại credential và sai mục đích | Dùng Bot Token có scope phù hợp |
| Gửi Incoming Webhook nhưng không có URL | Lời gọi gửi thất bại lúc runtime | Kiểm tra `SLACK_WEBHOOK_URL` khi khởi động |
| Để secret mặc định rỗng nhưng không validate | Ứng dụng khởi động rồi âm thầm bỏ thông báo hoặc lỗi muộn | Fail-fast theo tính năng đang bật |
| In object properties khi debug | Token hoặc URL xuất hiện trong log | Log trạng thái cấu hình, không log giá trị |
| Expose Actuator env/configprops công khai | Người ngoài có thể xem cấu trúc hoặc giá trị cấu hình nếu không được che | Giới hạn endpoint và đặt `show-values: never` |
| Cập nhật secret store nhưng không reload/restart | Instance vẫn dùng credential cũ | Dùng refresh có kiểm soát hoặc rolling restart |
| Cấp quyền đọc toàn bộ secret store | Một workload bị xâm nhập có thể truy cập nhiều môi trường | RBAC/least privilege theo secret path và service account |

## 14. Checklist trước khi triển khai

- [ ] Đã xác định tính năng Slack nào được bật trong môi trường.
- [ ] Mỗi credential có tên property riêng và đúng mục đích.
- [ ] Secret được cấp từ environment, configtree hoặc secret manager.
- [ ] Không có giá trị thật trong Git, image, artifact, log hoặc tài liệu.
- [ ] Secret của dev, staging và production được tách riêng.
- [ ] Service account chỉ đọc secret cần thiết.
- [ ] `@ConfigurationProperties` bind đúng kiểu và validator kiểm tra credential bắt buộc.
- [ ] HTTP Events API dùng Signing Secret; Socket Mode dùng App-level Token.
- [ ] Actuator và công cụ debug không làm lộ giá trị cấu hình.
- [ ] Có quy trình rotate, revoke và reload/restart credential.
- [ ] Smoke test gửi tới channel đúng môi trường sau khi nạp secret.

## 15. Nguyên tắc cần ghi nhớ

Spring Boot có thể đọc Slack credential từ biến môi trường, file mount qua `configtree:` hoặc secret manager tích hợp với Spring. Hãy giữ `application.yml` cho cấu hình không nhạy cảm, bind giá trị vào một `@ConfigurationProperties` duy nhất và kiểm tra theo tính năng đang bật. Bot Token, Webhook URL, Signing Secret và App-level Token phải có tên, quyền và vòng đời riêng.

Không log secret, không đưa chúng vào repository hoặc image, không expose qua Actuator và không dùng chung credential giữa các môi trường. Khi xoay vòng, xác minh ứng dụng đã dùng giá trị mới trước khi thu hồi giá trị cũ; nếu secret bị lộ, thu hồi khẩn cấp. Cách quản lý này giúp tích hợp Slack trong Java/Spring an toàn, dễ triển khai và dễ vận hành qua nhiều môi trường.
