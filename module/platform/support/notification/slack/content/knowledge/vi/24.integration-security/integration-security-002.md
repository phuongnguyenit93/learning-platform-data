# Không đưa bí mật vào mã nguồn, payload hiển thị hoặc nhật ký

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring dùng Slack Incoming Webhooks, Slack Web API, Slack Java SDK và Block Kit để gửi thông báo. Các tích hợp này cần credential để xác thực, nhưng message có thể được đăng vào channel mà nhiều thành viên nhìn thấy, còn log và trace có thể được nhiều hệ thống vận hành thu thập. Nếu đưa token vào source code, nhúng credential trong Block Kit hoặc ghi request đầy đủ vào log, một thông báo bình thường có thể trở thành đường rò rỉ quyền truy cập Slack.

Nguyên tắc cốt lõi: **bí mật chỉ được truyền qua kênh quản lý credential, chỉ được đọc bởi thành phần cần dùng và không được đưa vào nội dung message hay telemetry**. Payload Slack nên chứa thông tin nghiệp vụ tối thiểu và ID tham chiếu không nhạy cảm. Log nên ghi kết quả, route, mã lỗi và correlation ID đã làm sạch, không ghi token, webhook URL, authorization code hoặc toàn bộ request/response.

## Nhận diện dữ liệu nào là bí mật

Không phải mọi ID Slack đều là credential. Cần phân loại đúng để bảo vệ mạnh những giá trị có thể cấp quyền hoặc giả mạo request, đồng thời vẫn cho phép log metadata vận hành cần thiết.

| Dữ liệu | Phân loại | Vì sao cần bảo vệ |
| --- | --- | --- |
| Bot access token | Bí mật xác thực | Có thể gọi Web API trong phạm vi scope được cấp |
| User access token | Bí mật xác thực | Có thể thực hiện thao tác dưới danh nghĩa người dùng theo scope được cấp |
| Refresh token | Bí mật xác thực có vòng đời | Có thể dùng để lấy access token mới khi token rotation được bật |
| Slack app Client Secret | Bí mật ứng dụng | Dùng trong OAuth token exchange ở backend |
| Signing Secret | Bí mật xác minh request | Dùng xác minh chữ ký Events API, interactivity và request từ Slack |
| Incoming Webhook URL | Bí mật dạng capability URL | Người có URL có thể gửi message tới đích webhook được gắn với URL đó |
| Interaction `response_url` | URL capability có thời hạn | Có thể cho phép phản hồi/cập nhật message theo quyền và giới hạn Slack quy định |
| OAuth authorization `code` | Mã trao đổi nhạy cảm, dùng ngắn hạn | Có thể đổi lấy credential nếu flow hợp lệ |
| OAuth `state` | Dữ liệu chống CSRF nhạy cảm theo phiên | Dùng liên kết callback với flow khởi tạo; không phải access token nhưng không nên log |
| `Authorization` / `Proxy-Authorization` header | Bí mật xác thực | Chứa token hoặc credential proxy |
| Team ID, channel ID, user ID, app ID | Metadata định danh, thường không phải secret | Không tự cấp quyền nhưng vẫn có thể là dữ liệu nội bộ cần hạn chế công khai |
| Nội dung sự cố, email, customer ID, log đính kèm | Dữ liệu nghiệp vụ có thể nhạy cảm | Có thể tiết lộ thông tin vận hành hoặc dữ liệu cá nhân dù không phải credential |

Phân biệt “không phải secret” với “được phép công khai”. Channel ID thường không thể tự xác thực một request, nhưng vẫn cần kiểm soát theo tenant và chính sách dữ liệu. Nội dung log có thể không chứa token nhưng vẫn tiết lộ tên khách hàng, địa chỉ IP, stack trace hoặc chi tiết lỗ hổng.

## Những nơi tuyệt đối không đặt credential

Không hard-code bot token, user token, Client Secret, signing secret hoặc webhook URL trong:

- Java source, test fixture, resource file hoặc `application.yml` chứa giá trị thật.
- File `.env`, script chạy local hoặc cấu hình IDE được commit vào Git.
- Dockerfile, image layer, build argument hoặc artifact đóng gói.
- Helm values, manifest Kubernetes hoặc file cấu hình triển khai công khai.
- Frontend JavaScript, mobile app, HTML, URL query string hoặc source map.
- Block Kit `text`, `fields`, `context`, `button.value`, `button.url`, metadata hoặc file attachment.
- Log, exception message, trace span, metric label, audit record hay crash report.

Ví dụ cấu hình sai:

```yaml
notification:
  slack:
    bot-token: "xoxb-real-token-would-be-here"
    webhook-url: "https://hooks.slack.com/services/real-secret-path"
```

Không commit giá trị thật kể cả khi repository là private. Repo có thể được clone, backup, mirror, đưa vào CI hoặc chia sẻ với nhiều nhóm; Git history cũng giữ lại nội dung cũ sau khi file hiện tại đã được sửa.

## Đưa secret ra khỏi source code

Với ứng dụng Spring Boot, file cấu hình chỉ nên tham chiếu tên secret do môi trường triển khai cung cấp:

```yaml
notification:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    signing-secret: ${SLACK_SIGNING_SECRET}
    client-secret: ${SLACK_CLIENT_SECRET}
```

Đây là placeholder, không phải giá trị credential. Trong production, cấp các giá trị từ secret manager hoặc cơ chế secret injection được nền tảng hỗ trợ. Biến môi trường có thể là một cách chuyển secret vào process, nhưng cần hiểu rằng quyền đọc process environment, diagnostic dump hoặc cấu hình container có thể làm lộ giá trị. Với môi trường có secret manager/workload identity, ưu tiên lấy secret qua cơ chế được quản lý, giới hạn quyền và audit.

Một cấu hình type-safe có thể bind các giá trị cần thiết:

```java
@ConfigurationProperties(prefix = "notification.slack")
public class SlackCredentialProperties {
    private String botToken;
    private String signingSecret;
    private String clientSecret;

    public void setBotToken(String botToken) {
        this.botToken = botToken;
    }

    public void setSigningSecret(String signingSecret) {
        this.signingSecret = signingSecret;
    }

    public void setClientSecret(String clientSecret) {
        this.clientSecret = clientSecret;
    }

    public String botToken() {
        return botToken;
    }

    public String signingSecret() {
        return signingSecret;
    }

    public String clientSecret() {
        return clientSecret;
    }

    // Không tạo toString() chứa các trường credential.
}
```

Không dùng Lombok `@Data` hoặc record có `toString()` mặc định cho object chứa secret nếu object đó có thể bị log/debug tự động. `toString()` sinh tự động thường in toàn bộ field. Nếu buộc phải dùng record, không log record đó và cân nhắc một kiểu wrapper có `toString()` đã redaction. Không serialize credential properties ra endpoint actuator, API quản trị hoặc error response.

## Bảo vệ secret trong build và deployment

Secret cần được bảo vệ xuyên suốt pipeline, không chỉ trong code:

| Vị trí | Thực hành an toàn |
| --- | --- |
| Git | Chỉ commit placeholder; bật secret scanning; không coi `.gitignore` là biện pháp thay thế kiểm soát secret |
| CI/CD | Dùng secret store của pipeline; mask output; hạn chế quyền đọc theo job; không in environment hoặc command line chứa secret |
| Docker build | Không truyền secret bằng `ARG`/`ENV` để đóng vào image layer; dùng secret mount của build system khi build thực sự cần credential |
| Container runtime | Inject từ secret manager/orchestrator; giới hạn service account và quyền đọc |
| Kubernetes | Hạn chế RBAC, bật encryption at rest cho Secret và cân nhắc External Secrets/CSI hoặc workload identity |
| Local development | Dùng credential dev riêng; lưu ngoài repository và không chia sẻ qua chat/ticket |
| Backup/log archive | Áp dụng retention, encryption và quyền truy cập phù hợp; loại bỏ credential khỏi bản sao telemetry |

Kubernetes Secret thường được biểu diễn dưới dạng Base64 trong manifest; Base64 không phải mã hóa. Không đưa giá trị secret vào Git chỉ vì nó được encode. Docker image đã build cũng cần được kiểm tra để bảo đảm credential không nằm trong layer, build history hoặc file cấu hình bên trong.

Nếu secret từng xuất hiện trong Git, xóa dòng ở commit mới là chưa đủ. Cần revoke/rotate credential ngay, đánh giá phạm vi truy cập, xử lý lịch sử repository theo quy trình tổ chức và rà soát các bản mirror/cache. Xóa history không thay thế việc thu hồi credential đã lộ.

## Payload Slack là nội dung có thể được người khác nhìn thấy

Message gửi vào channel có thể được thành viên, người có quyền đọc lịch sử hoặc hệ thống tích hợp nhìn thấy. Hãy xem toàn bộ payload là nội dung có thể bị hiển thị hoặc lưu lại, kể cả trường không xuất hiện trực tiếp trên giao diện.

Không đặt secret vào các vị trí sau:

- `text`, `mrkdwn`, `fields`, `context` và `initial_comment`.
- Button `value`, `action_id` hoặc `url`.
- Block `metadata`, `alt_text`, accessory hoặc dữ liệu cấu trúc phụ.
- File name, nội dung file, snippet, ảnh chụp màn hình hoặc log đính kèm.
- Link có query string chứa API key, signed URL, session token hoặc credential.

Trường `button.value` không phải nơi lưu bí mật chỉ vì nó không hiển thị như văn bản chính. Interaction payload sẽ gửi giá trị này về backend và người có quyền đọc message/payload có thể tiếp cận dữ liệu liên quan. `metadata` cũng không phải kho secret; nó có thể được API hoặc event truy xuất.

Ví dụ payload sai:

```json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Deployment token: xoxb-real-token-would-be-here"
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "action_id": "retry_deploy",
          "value": "api_key=real-secret-would-be-here",
          "text": {
            "type": "plain_text",
            "text": "Retry"
          }
        }
      ]
    }
  ]
}
```

Payload an toàn hơn chỉ chứa mã tham chiếu không nhạy cảm:

```json
{
  "text": "Deployment thất bại cho release REL-2048.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Release REL-2048*\nDeployment thất bại. Xem chi tiết trong hệ thống triển khai đã xác thực."
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "action_id": "deployment_retry",
          "value": "REL-2048",
          "text": {
            "type": "plain_text",
            "text": "Mở release"
          }
        }
      ]
    }
  ]
}
```

Backend vẫn phải xác thực user, tenant, quyền và trạng thái release trước khi xử lý `action_id`. ID tham chiếu không phải credential và cũng không phải bằng chứng ủy quyền. Nếu message cần link tới hệ thống nội bộ, dùng URL không chứa token trong query string và yêu cầu đăng nhập/authorization ở hệ thống đích.

## Lọc dữ liệu nghiệp vụ trước khi đăng message

Ngoài credential, payload có thể vô tình chứa dữ liệu nhạy cảm từ log hoặc exception. Trước khi render Block Kit, áp dụng một bước chuẩn hóa và redaction:

1. Chọn trường cần thiết cho người nhận xử lý sự cố.
2. Loại bỏ password, API key, access token, refresh token, cookie, authorization header và secret config.
3. Che dữ liệu cá nhân hoặc customer identifier theo chính sách dữ liệu.
4. Giới hạn độ dài log excerpt và stack trace; không đính kèm toàn bộ log mặc định.
5. Đặt link tới log viewer đã xác thực thay vì copy nội dung nhạy cảm vào Slack.
6. Kiểm tra filename, title, alt text và URL trước khi upload hoặc đăng.

Không dựa vào regex đơn lẻ để làm sạch mọi secret. Secret có thể có định dạng khác nhau, bị encode hoặc nằm trong cấu trúc lồng nhau. Tốt hơn là thiết kế allowlist trường được phép xuất hiện trong message và chỉ dùng redaction như lớp phòng vệ bổ sung.

Ví dụ DTO dành riêng cho thông báo:

```java
public record DeploymentAlertView(
    String releaseId,
    String serviceName,
    String environment,
    String sanitizedSummary,
    URI authenticatedRunbookUri
) {}
```

Không truyền trực tiếp toàn bộ `Environment`, `HttpRequest`, exception object hoặc cấu hình ứng dụng vào template Slack. Tạo view model chỉ có các trường được duyệt để hiển thị.

## Không ghi credential vào log, trace hoặc metric

Các lỗi rò rỉ thường xuất hiện ở telemetry hơn là ở câu lệnh log nghiệp vụ. Ví dụ:

- HTTP client wire logging ghi toàn bộ request headers, gồm `Authorization`.
- Debug logging in URI đầy đủ của Incoming Webhook, trong đó path có secret.
- Exception message chứa request URL hoặc form body của OAuth.
- Trace span ghi `http.url`, query string, request header hoặc body.
- Controller log toàn bộ interaction payload chứa `response_url`.
- `toString()` của object properties in bot token hoặc Client Secret.
- Metric label vô tình chứa URL hoặc token.

Hãy dùng allowlist logging. Chỉ ghi trường cần thiết như:

```text
event=slack_delivery
notification_id=NTF-2048
route=production-critical
workspace_id=T0123456789
http_status=200
slack_ok=true
duration_ms=184
attempt=1
```

Không ghi `Authorization`, `Proxy-Authorization`, bot token, Client Secret, signing secret, refresh token, webhook URL đầy đủ, `response_url`, OAuth `code`, OAuth `state` hoặc raw request/response body. Với webhook, nếu cần nhận diện đích, log một `webhook_config_id` nội bộ thay vì URL.

Ví dụ log an toàn trong Java:

```java
log.info(
    "Slack delivery completed: notificationId={}, route={}, status={}, durationMs={}",
    notification.id(),
    route.key(),
    deliveryResult.status(),
    deliveryResult.duration().toMillis());
```

Tránh các dạng sau:

```java
log.debug("Slack properties: {}", slackProperties);
log.debug("Request headers: {}", request.headers());
log.error("Webhook call failed: " + webhookUrl, exception);
log.info("OAuth response: {}", oauthResponse);
```

Ngay cả khi logger hiện tại đã mask một số field, không nên dựa vào formatter mặc định. Redaction phải được kiểm tra ở application logger, HTTP client, reverse proxy, tracing agent, APM và nơi lưu log tập trung.

## Làm sạch exception và HTTP diagnostics

Khi Slack API trả lỗi, log mã lỗi như `missing_scope`, `not_in_channel`, `invalid_auth` hoặc HTTP status cùng correlation ID. Không log toàn bộ response nếu response có thể chứa URL, payload hoặc thông tin nhạy cảm.

Một exception nội bộ có thể giữ cause để debug nhưng chỉ expose thông điệp đã làm sạch:

```java
try {
    return slackSender.send(route, message);
} catch (SlackDeliveryException e) {
    log.warn(
        "Slack delivery failed: notificationId={}, route={}, errorCode={}",
        notification.id(),
        route.key(),
        e.safeErrorCode());
    throw new NotificationDeliveryException(
        "Slack delivery failed", e);
}
```

Không nối secret vào exception message. Nếu cần lưu raw response để điều tra, chỉ lưu sau khi lọc dữ liệu, mã hóa và giới hạn quyền/retention; mặc định nên lưu error code, HTTP status và request ID nếu Slack trả về.

Với OAuth, cấu hình reverse proxy và access log để redact query parameter `code` và `state`. Với Slack interactivity, không log raw body chứa `response_url` hoặc giá trị button. Với HTTP client, tắt wire logging ở production hoặc cấu hình mask header/body một cách có kiểm chứng.

## Tách quyền và giới hạn phạm vi secret

Không phải service nào cũng cần mọi credential. Tách quyền theo chức năng:

| Thành phần | Credential cần truy cập | Không nên được cấp |
| --- | --- | --- |
| Slack sender | Bot token của installation cần gửi | Client Secret nếu không làm OAuth; signing secret nếu không nhận request Slack |
| OAuth callback service | Client Secret và kho installation credential | Quyền đọc tất cả dữ liệu nghiệp vụ không liên quan |
| Interaction endpoint | Signing Secret và cơ chế truy cập nghiệp vụ cần thiết | Bot token nếu endpoint chỉ ACK/đẩy job và worker riêng thực hiện update |
| Worker cập nhật message | Bot token theo installation | Client Secret nếu không refresh/install |
| Build pipeline | Quyền lấy dependency và build artifact | Bot token production hoặc webhook URL nếu build không cần gọi Slack |
| Developer local | Credential dev/test được giới hạn | Credential production mặc định |

Với nhiều workspace, lấy token theo installation đã xác thực và tenant context. Không dùng một biến môi trường token toàn cục cho mọi tenant nếu mỗi installation có credential riêng. Mã hóa token khi lưu database, giới hạn quyền decrypt và ghi audit khi đọc/refresh credential.

Dùng OAuth scopes tối thiểu. Nếu chỉ gửi message, chỉ yêu cầu quyền gửi phù hợp; không xin quyền đọc toàn bộ conversation hoặc upload file nếu chức năng không cần. Scope rộng làm tăng tác động khi token bị lộ.

## Rotation và thu hồi khi secret có nguy cơ bị lộ

Credential cần có vòng đời rõ ràng:

- Lưu ngày tạo, installation, secret version và thời điểm cập nhật.
- Có quy trình rotate bot/user token theo cơ chế OAuth mà app đang bật; không giả định mọi token đều có cùng expiry.
- Nếu token rotation được bật, cập nhật access token và refresh token mới một cách atomic.
- Khi webhook URL bị lộ, vô hiệu hóa/revoke webhook theo khả năng quản trị Slack app rồi tạo/cấp lại URL.
- Khi Client Secret hoặc signing secret bị lộ, thực hiện quy trình rotate trong Slack app và triển khai secret mới đồng bộ.
- Khi app bị uninstall hoặc token bị revoke, đánh dấu installation inactive và ngừng retry bằng credential cũ.

Nếu nghi ngờ credential đã lọt vào source, payload hoặc log:

1. Thu hồi hoặc rotate credential bị lộ ngay theo loại credential.
2. Vô hiệu hóa route/installation bị ảnh hưởng trong thời gian xử lý.
3. Kiểm tra audit log và lịch sử sử dụng để xác định phạm vi truy cập.
4. Tìm credential trong Git history, CI artifacts, container images, log, traces, ticket và backup.
5. Xóa hoặc hạn chế quyền truy cập các bản sao theo quy trình tổ chức; nhớ rằng bản sao có thể tồn tại ở nhiều nơi.
6. Cập nhật secret store, restart/refresh client cache và xác minh sender dùng credential mới.
7. Ghi lại sự cố bảo mật và cải thiện secret scanning/redaction để tránh tái diễn.

Không chỉ xóa dòng log hoặc commit chứa token rồi tiếp tục dùng credential cũ. Khi một secret đã lộ, cần coi nó có thể đã bị sao chép.

## Kiểm thử để phát hiện rò rỉ secret

Kiểm thử bảo mật nên xác minh cả payload được gửi và mọi kênh quan sát. Dùng secret giả có marker duy nhất trong test, không dùng credential thật:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Bot token được bind từ secret provider | Token không xuất hiện trong source, config commit hoặc response API |
| Log properties object | Không có giá trị credential trong output |
| HTTP client debug/wire logging | Authorization header và webhook URL không bị ghi |
| OAuth callback | `code` và `state` bị redact khỏi access log/tracing |
| Interaction payload | `response_url` và dữ liệu button không xuất hiện trong log raw |
| Block Kit render | Payload không chứa token, password, cookie hoặc API key test marker |
| Button value | Chỉ chứa ID tham chiếu không nhạy cảm; backend vẫn kiểm tra quyền |
| File/log attachment | Secret test marker được loại bỏ trước upload |
| Exception path | Exception message và log chỉ có error code đã làm sạch |
| Trace/metric export | Không có token, URL capability hoặc nội dung message nhạy cảm |
| Git/CI scan | Secret scanner phát hiện fixture cố ý chứa marker và pipeline xử lý theo policy |
| Rotation | Sender dùng credential version mới; credential cũ không còn được sử dụng |

Có thể viết unit test capture logger để tìm marker giả trong log output, test payload serializer để quét các trường hiển thị và test interceptor để xác nhận header nhạy cảm được redacted. Secret scanning cần chạy trước merge và trong CI; false positive phải được xử lý qua allowlist có review, không tắt scanner toàn repository.

Ví dụ test đơn giản kiểm tra chuỗi payload đã render không chứa marker:

```java
@Test
void slackPayloadDoesNotContainCredentialMarker() {
    String fakeSecret = "TEST_ONLY_SECRET_MARKER_9F3A";
    String rawSummary = "Deployment failed; Authorization: " + fakeSecret;
    DeploymentAlertView view = new DeploymentAlertView(
        "REL-2048",
        "payment-api",
        "staging",
        sanitizer.sanitize(rawSummary),
        URI.create("https://internal.example/runbooks/payment-api"));

    String payload = slackPayloadRenderer.render(view);

    assertThat(payload).doesNotContain(fakeSecret);
}
```

Trong test thực tế, đưa marker giả vào nguồn log đầu vào và xác minh sanitizer loại bỏ nó; không chỉ kiểm tra một payload vốn chưa từng chứa marker. Đồng thời xác minh nội dung hữu ích như release ID và runbook link vẫn còn.

## Checklist trước khi triển khai

- [ ] Source code và file cấu hình chỉ chứa secret placeholder, không có credential thật.
- [ ] Git history, CI artifacts và container image không chứa secret.
- [ ] Secret được cấp qua secret manager hoặc injection được bảo vệ, có quyền tối thiểu.
- [ ] `toString()`, debug log và serialization không in credential properties.
- [ ] Payload Block Kit không chứa token, password, cookie, API key hoặc signed URL.
- [ ] Button `value`, metadata và `response_url` không được dùng như kho bí mật.
- [ ] Log/trace không ghi Authorization header, webhook URL, OAuth code/state hoặc raw body.
- [ ] Nội dung sự cố được lọc theo allowlist và chính sách dữ liệu.
- [ ] Token và webhook có quy trình rotate/revoke; installation được vô hiệu hóa khi credential chết.
- [ ] Secret scanning và log-redaction tests chạy trong CI.
- [ ] Developer chỉ dùng credential dev/test; production secret được giới hạn cho workload production.

## Nguyên tắc triển khai

- Coi bot/user token, refresh token, Client Secret, signing secret, Incoming Webhook URL và interaction `response_url` là dữ liệu nhạy cảm.
- Không hard-code secret trong Java, YAML, Docker image, CI config, frontend, payload hoặc log.
- Lấy credential từ secret manager hoặc kênh injection được bảo vệ; mã hóa khi lưu và giới hạn quyền đọc.
- Không log object properties có chứa secret; tránh `toString()` tự sinh in toàn bộ field.
- Chỉ đưa dữ liệu nghiệp vụ đã lọc vào Slack; dùng ID tham chiếu thay cho credential.
- Xem `button.value`, metadata, URL và file attachment là dữ liệu có thể bị truy xuất, không phải vùng bí mật.
- Dùng logging allowlist và redaction ở application, HTTP client, proxy, tracing và APM.
- Tách credential theo installation/tenant và cấp OAuth scopes tối thiểu.
- Có quy trình rotate/revoke và xử lý sự cố khi secret đã lộ.
- Kiểm thử payload, log, trace, image và Git/CI scanning bằng secret giả.

Giữ bí mật ngoài source code, payload hiển thị và nhật ký giúp bảo vệ quyền truy cập Slack cũng như dữ liệu vận hành của tổ chức. Khi credential được quản lý riêng, message chỉ chứa thông tin cần cho người nhận, còn log chỉ giữ metadata đã làm sạch, ứng dụng Java/Spring có thể vận hành và điều tra sự cố mà không biến chính hệ thống thông báo thành nguồn rò rỉ.
