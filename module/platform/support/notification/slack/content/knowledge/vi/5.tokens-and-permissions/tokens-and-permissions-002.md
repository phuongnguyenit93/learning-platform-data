# Phân biệt OAuth client secret, signing secret và webhook URL

Trong hệ thống thông báo Slack cho ứng dụng Java/Spring, có nhiều chuỗi bí mật xuất hiện ở các giai đoạn khác nhau của tích hợp. `OAuth client secret`, `signing secret` và `Incoming Webhook URL` đều phải được bảo vệ, nhưng chúng thực hiện ba nhiệm vụ khác nhau: xác thực ứng dụng trong quy trình OAuth, xác minh request gửi từ Slack tới ứng dụng và cho phép ứng dụng đăng thông báo tới một cuộc trò chuyện đã cấu hình.

Nhầm lẫn giữa các giá trị này có thể làm hỏng OAuth, khiến endpoint nhận request chấp nhận payload giả mạo hoặc làm lộ quyền gửi tin nhắn. Khi triển khai dịch vụ `SUPPORT_NOTIFICATION_SLACK`, cần đặt tên, lưu trữ, sử dụng và xoay vòng từng bí mật theo đúng mục đích. Bối cảnh sử dụng gồm Incoming Webhooks, Slack Web API, Slack SDK và Block Kit; việc chọn cách gửi không làm thay đổi nguyên tắc bảo vệ credential.

## 1. Nhìn nhanh sự khác nhau

| Giá trị | Dùng để làm gì? | Ai giữ và sử dụng? | Nếu bị lộ |
|---|---|---|---|
| OAuth client secret | Chứng minh danh tính ứng dụng khi thực hiện bước OAuth ở phía server, chẳng hạn đổi authorization code lấy token | Backend thực hiện OAuth | Kẻ khác có thể giả danh ứng dụng trong các bước OAuth mà họ có đủ điều kiện thực hiện |
| Signing secret | Tạo và kiểm tra chữ ký HMAC của HTTP request Slack gửi tới ứng dụng | Backend nhận Events API, slash command hoặc interaction qua HTTP | Kẻ khác có thể tạo request giả mạo có chữ ký hợp lệ |
| Incoming Webhook URL | Cho phép POST nội dung thông báo tới cuộc trò chuyện Slack được gắn với webhook | Backend gửi thông báo | Kẻ khác có thể đăng nội dung không mong muốn vào đích nhận của webhook |

Ba giá trị này không thay thế cho nhau. Client secret không xác minh chữ ký request; signing secret không cấp quyền gửi tin nhắn; webhook URL không dùng để đổi OAuth code hoặc gọi các phương thức Web API cần bot token.

## 2. OAuth client secret: xác thực ứng dụng trong quy trình OAuth

### Vai trò

Slack app có `client_id` để nhận diện ứng dụng và `client_secret` để chứng minh ứng dụng trong các bước OAuth được thực hiện ở backend. Ví dụ, sau khi người quản trị hoặc người dùng chấp thuận quyền, Slack chuyển authorization code về redirect URI đã đăng ký. Backend dùng thông tin OAuth của app, bao gồm client ID và client secret, để gửi yêu cầu tới OAuth endpoint của Slack và đổi code lấy access token cùng thông tin cài đặt.

Client secret đại diện cho ứng dụng, không đại diện cho một workspace cụ thể và không phải token dùng để gọi `chat.postMessage`. Token được cấp sau OAuth mới là credential được dùng cho các API tương ứng. Với ứng dụng hỗ trợ nhiều workspace, backend lưu thông tin installation và token theo từng installation; client secret vẫn thuộc cấu hình của Slack app.

### Luồng OAuth khái quát

```mermaid
sequenceDiagram
    participant Admin as Người cài đặt Slack app
    participant Slack
    participant Backend as Java/Spring backend
    Admin->>Slack: Chấp thuận scopes và cài app
    Slack->>Backend: Redirect về URI kèm authorization code và state
    Backend->>Backend: Kiểm tra state và redirect context
    Backend->>Slack: Đổi code qua OAuth endpoint bằng client credentials
    Slack-->>Backend: Access token và installation metadata
    Backend->>Backend: Lưu token theo installation trong kho bảo mật
```

Trong luồng này, client secret chỉ được gửi từ backend tới Slack qua kết nối HTTPS. Không nhúng secret vào JavaScript frontend, ứng dụng di động, trang HTML, URL redirect hoặc tham số mà trình duyệt có thể đọc. Không ghi nó vào log khi OAuth thất bại.

### Những điều cần bảo vệ

- Giữ client secret trong secret manager hoặc hệ thống quản lý bí mật tương đương; ứng dụng chỉ đọc secret khi cần.
- Không commit secret vào `application.yml`, Docker image, script triển khai hoặc repository. Có thể commit tên biến môi trường hay tham chiếu secret, không commit giá trị thật.
- Dùng `state` ngẫu nhiên, khó đoán và gắn với phiên khởi tạo OAuth để chống request giả mạo kiểu CSRF.
- Chỉ chấp nhận redirect URI đã đăng ký và kiểm tra callback đúng luồng cài đặt đang chờ.
- Chỉ thực hiện đổi authorization code ở backend; không chuyển client secret xuống client.
- Giới hạn quyền đọc secret cho service và nhân sự vận hành thực sự cần thiết.

Client secret có thể cần được thay khi quản trị viên xoay vòng thông tin xác thực của app hoặc khi nghi ngờ bị lộ. Việc thay đổi phải được triển khai đồng bộ với backend đang chạy để quy trình OAuth không bị gián đoạn. Nếu ứng dụng dùng refresh token, xử lý refresh token theo cơ chế OAuth tương ứng và lưu token mới an toàn; không dùng client secret thay cho refresh token.

## 3. Signing secret: xác minh request HTTP đến từ Slack

### Vai trò

Signing secret được Slack cấp cho app để backend xác minh rằng một HTTP request thực sự được Slack ký. Đây là cơ chế bảo vệ chiều giao tiếp từ Slack vào ứng dụng, thường dùng với Events API, slash commands và Block Kit interactivity khi app nhận request qua HTTP endpoint.

Slack gửi các header như `X-Slack-Request-Timestamp` và `X-Slack-Signature`. Backend dùng signing secret để tính HMAC-SHA256 trên chuỗi cơ sở có dạng:

```text
v0:{timestamp}:{raw_request_body}
```

Sau đó backend so sánh chữ ký tự tính với giá trị trong `X-Slack-Signature`. Phần body phải là nội dung thô nhận được trên HTTP request. Nếu parse JSON hoặc form body rồi serialize lại trước khi tính chữ ký, khoảng trắng, thứ tự trường hay cách mã hóa có thể thay đổi và làm chữ ký không còn khớp.

### Các bước xác minh

1. Lấy nguyên văn timestamp và signature từ header.
2. Kiểm tra timestamp hợp lệ và nằm trong khoảng thời gian cho phép. Slack khuyến nghị giới hạn khoảng chênh lệch khoảng năm phút để giảm nguy cơ replay.
3. Đọc nguyên vẹn raw request body.
4. Tạo chuỗi `v0:{timestamp}:{raw_body}` và tính HMAC-SHA256 bằng signing secret.
5. Thêm tiền tố `v0=` vào kết quả hex và so sánh với signature nhận được bằng phép so sánh constant-time.
6. Chỉ parse payload và chuyển tới handler sau khi chữ ký hợp lệ.

Ví dụ hàm xác minh Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackSignatureVerifier {
    private static final long MAX_AGE_SECONDS = 300;
    private final String signingSecret;

    public SlackSignatureVerifier(String signingSecret) {
        this.signingSecret = signingSecret;
    }

    public boolean isValid(String timestamp, String signature, String rawBody) {
        if (timestamp == null || signature == null || rawBody == null) {
            return false;
        }

        final long requestTime;
        try {
            requestTime = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            return false;
        }

        long now = Instant.now().getEpochSecond();
        if (requestTime < now - MAX_AGE_SECONDS
                || requestTime > now + MAX_AGE_SECONDS) {
            return false;
        }

        try {
            String baseString = "v0:" + timestamp + ":" + rawBody;
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                signingSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"
            ));
            byte[] digest = mac.doFinal(baseString.getBytes(StandardCharsets.UTF_8));
            String expected = "v0=" + HexFormat.of().formatHex(digest);

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signature.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (Exception ex) {
            return false;
        }
    }
}
```

Đây là ví dụ cốt lõi cho Java 17 trở lên. Trong ứng dụng thật, inject signing secret từ kho bí mật, không tạo verifier bằng giá trị hard-code. Controller phải chuyển raw body nguyên vẹn vào verifier trước khi parse payload. Khi xác minh thất bại, trả response phù hợp và không gọi listener nghiệp vụ.

### Timestamp không thay thế chống xử lý trùng

Giới hạn timestamp giúp chặn request cũ bị phát lại sau thời gian cho phép, nhưng không tự bảo đảm một request hợp lệ chỉ được xử lý một lần trong cửa sổ thời gian đó. Với Events API, lưu `event_id` hoặc khóa idempotency phù hợp để nhận diện delivery trùng. Với slash command hoặc interaction, thiết kế thao tác nghiệp vụ có tính idempotent khi có thể.

Signing secret không phải mật khẩu để gửi thông báo. Nó chỉ dùng để kiểm tra chữ ký request đến trong HTTP mode. Nếu ứng dụng dùng Socket Mode, Slack gửi envelope qua kết nối WebSocket đã xác thực bằng app-level token; signing secret không phải credential dùng để mở kết nối đó. Bot token vẫn được dùng riêng khi ứng dụng cần gọi Web API.

## 4. Incoming Webhook URL: credential để đăng thông báo

### Vai trò

Incoming Webhook URL là địa chỉ HTTPS bí mật mà backend gửi HTTP POST payload tới để đăng nội dung vào một cuộc trò chuyện Slack đã gắn với webhook. URL thường có dạng thuộc miền `hooks.slack.com`; toàn bộ URL phải được coi là credential vì người nắm giữ nó có thể gửi nội dung tới đích tương ứng.

Webhook URL gắn với cấu hình webhook và cuộc trò chuyện nhận. Nó không phải OAuth client secret, không phải signing secret và cũng không phải bot token. Nó cho phép gửi thông qua webhook đó; nó không cấp quyền đọc lịch sử, liệt kê channel hay gọi tùy ý các phương thức Slack Web API.

Ví dụ payload đơn giản:

```json
{
  "text": "Cảnh báo: dịch vụ thanh toán đang gặp lỗi."
}
```

Backend gửi payload JSON tới URL lấy từ secret manager. Payload có thể dùng Block Kit khi webhook và cấu hình Slack app hỗ trợ. Nội dung blocks chỉ quyết định cách hiển thị; nó không thay đổi quyền của webhook hoặc đích nhận đã gắn với URL.

### Định tuyến và quản lý

Nếu hệ thống gửi cảnh báo tới nhiều channel hoặc workspace, lưu tham chiếu secret riêng cho từng webhook đích. Không chọn webhook chỉ dựa trên tên channel; hãy gắn nó với cấu hình định tuyến rõ ràng như môi trường, workspace, channel và loại thông báo. Khi dùng Web API thay cho webhook, chọn bot token theo installation và truyền channel ID hợp lệ.

Không ghi URL đầy đủ vào log, trace, metric label, exception message, ticket hoặc ảnh chụp màn hình cấu hình. Nếu cần truy vết, log một mã destination nội bộ hoặc phần định danh đã được che, không log path chứa credential. Không gửi webhook URL trong response về frontend hay cho người dùng cuối.

Nếu URL bị lộ, hãy thu hồi hoặc xóa webhook bị ảnh hưởng trong cấu hình Slack app, tạo webhook thay thế theo quy trình quản trị, cập nhật secret manager và mapping destination, sau đó xác minh gửi tới đúng channel. Không chỉ xóa URL khỏi log rồi tiếp tục dùng credential đã lộ.

## 5. Phân biệt với các token Slack thường gặp

Ngoài ba giá trị trên, ứng dụng có thể gặp bot token, user token và app-level token. Chúng có mục đích riêng:

| Credential | Mục đích chính | Ví dụ tiền tố / lưu ý |
|---|---|---|
| OAuth client ID | Nhận diện Slack app trong OAuth; thường không phải bí mật | Có thể xuất hiện trong cấu hình client |
| OAuth client secret | Xác thực ứng dụng trong các bước OAuth phía server | Bí mật của app; không dùng làm bearer token gọi API |
| Bot token | Gọi Web API dưới danh tính bot và scopes được cấp | Thường có tiền tố `xoxb-`; lưu theo installation |
| User token | Gọi API dưới danh tính người dùng và quyền được cấp | Thường có tiền tố `xoxp-`; chỉ dùng khi use case cần |
| App-level token | Xác thực một số chức năng cấp app như Socket Mode | Thường có tiền tố `xapp-`; cần scope phù hợp, ví dụ `connections:write` cho Socket Mode |
| Signing secret | Kiểm tra chữ ký HTTP request do Slack gửi | Dùng HMAC-SHA256 với timestamp và raw body |
| Incoming Webhook URL | Đăng nội dung vào cuộc trò chuyện đã gắn với webhook | URL bí mật; chỉ gửi tới endpoint webhook |

Tiền tố chỉ là gợi ý nhận diện, không phải phương pháp xác thực. Không suy ra scopes, workspace hay quyền truy cập chỉ từ tiền tố. Luôn lưu metadata installation và quyền đã được cấp cùng token tương ứng.

## 6. Cấu hình an toàn trong ứng dụng Spring Boot

Một cấu hình có thể tham chiếu tới biến môi trường hoặc secret manager như sau:

```yaml
slack:
  oauth:
    client-id: ${SLACK_CLIENT_ID}
    client-secret: ${SLACK_CLIENT_SECRET}
  signing-secret: ${SLACK_SIGNING_SECRET}
  webhooks:
    support-alerts: ${SLACK_SUPPORT_ALERTS_WEBHOOK_URL}
```

Các giá trị placeholder cho phép cùng một artifact chạy ở nhiều môi trường với secret khác nhau. Trong môi trường production, nên cấp secret trực tiếp qua nền tảng quản lý bí mật hoặc cơ chế injection được kiểm soát. Không lưu file `.env` chứa secret thật trong repository, không đưa secret vào build argument hoặc image layer và không bật debug logging cho HTTP client khi nó có thể in URL hoặc header nhạy cảm.

Có thể tổ chức cấu hình thành các nhóm riêng để tránh dùng nhầm:

```java
@ConfigurationProperties(prefix = "slack")
public record SlackSecurityProperties(
    OAuth oauth,
    String signingSecret,
    Webhooks webhooks
) {
    public record OAuth(String clientId, String clientSecret) {}
    public record Webhooks(String supportAlerts) {}
}
```

Đây là ví dụ cấu trúc cấu hình, không phải nơi lưu trữ bí mật. Với hệ thống đa workspace, bot token nên được quản lý trong registry installation hoặc kho credential có khóa theo installation; không đặt một token chung trong cấu hình mặc định rồi dùng cho mọi tenant. Webhook URL cũng nên được tra cứu theo destination key thay vì chia sẻ một URL cho mọi loại thông báo.

Một số nguyên tắc vận hành cần áp dụng:

- Tách secret theo môi trường development, staging và production; không sao chép credential production sang máy cá nhân.
- Giới hạn quyền đọc secret theo service identity và vai trò vận hành; bật audit log truy cập nếu nền tảng hỗ trợ.
- Dùng TLS cho kết nối tới Slack và bảo vệ dữ liệu secret khi lưu trữ.
- Che giá trị bí mật trong log, trace, crash report và trang quản trị; không đưa chúng vào metric label.
- Có quy trình xoay vòng, thu hồi và triển khai secret mới; tránh để nhiều phiên bản ứng dụng dùng credential cũ không còn hợp lệ.
- Kiểm tra scopes tối thiểu cho bot token và chỉ bật các chức năng Slack app cần thiết.

## 7. Xoay vòng và xử lý khi bí mật bị lộ

Mỗi loại credential có vòng đời khác nhau. Không nên áp dụng cùng một thao tác xoay vòng cho cả ba.

| Credential | Khi xoay vòng hoặc bị lộ | Việc cần kiểm tra sau thay đổi |
|---|---|---|
| OAuth client secret | Tạo hoặc lấy secret mới theo quy trình quản trị app, cập nhật secret manager và triển khai backend dùng secret mới; thu hồi giá trị cũ khi việc chuyển đổi hoàn tất | Luồng cài app mới và đổi authorization code hoạt động; không làm lộ secret trong log |
| Signing secret | Thay theo quy trình bảo mật của Slack app, cập nhật backend và phối hợp thời điểm chuyển đổi để endpoint tiếp tục xác minh đúng | Request hợp lệ được chấp nhận; request giả mạo hoặc chữ ký cũ không hợp lệ bị từ chối |
| Incoming Webhook URL | Thu hồi webhook URL bị lộ, tạo URL mới, cập nhật secret và destination mapping | Thông báo tới đúng channel; URL cũ không còn được chấp nhận |

Khi nghi ngờ bị lộ, xác định chính xác loại credential trước khi xử lý. Với webhook URL, kiểm tra các tin nhắn bất thường trong channel đích. Với signing secret, rà soát request đến endpoint và kiểm tra khả năng giả mạo. Với client secret, rà soát các hoạt động OAuth và installation phát sinh bất thường. Ghi nhận thời điểm, phạm vi ảnh hưởng và các credential liên quan; sau đó thu hồi, thay mới và xác minh lại luồng tương ứng.

Không gửi credential qua chat, email hoặc ticket để nhờ người khác kiểm tra. Nếu cần chia sẻ cấu hình, gửi tên secret hoặc mã tham chiếu để người có quyền truy cập kho bí mật tự kiểm tra.

## 8. Kiểm thử để phát hiện dùng nhầm credential

Kiểm thử tích hợp cần xác nhận mỗi secret chỉ được dùng ở đúng chiều giao tiếp:

1. **OAuth:** backend đổi authorization code bằng client credentials; client secret không xuất hiện trong HTML, JavaScript, URL callback hoặc log.
2. **State:** callback thiếu hoặc sai state bị từ chối trước khi xử lý installation.
3. **Chữ ký hợp lệ:** request Slack có timestamp mới và HMAC đúng được chấp nhận.
4. **Body bị thay đổi:** thay một ký tự trong raw body làm chữ ký không hợp lệ.
5. **Timestamp cũ:** request ngoài cửa sổ thời gian cho phép bị từ chối.
6. **Replay/duplicate:** cùng event được gửi lại không tạo ra hành động nghiệp vụ trùng.
7. **Webhook đúng đích:** URL của destination A chỉ được dùng cho thông báo đã định tuyến tới A; kiểm tra channel nhận trong môi trường thử nghiệm.
8. **Webhook bị thu hồi:** lỗi gửi được ghi nhận an toàn và không retry vô hạn.
9. **Redaction:** log và trace không chứa client secret, signing secret, bot token hoặc webhook URL đầy đủ.
10. **Tách môi trường:** cấu hình staging không thể vô tình lấy secret production.

Trong unit test cho `SlackSignatureVerifier`, tạo chữ ký HMAC từ fixture bằng secret thử nghiệm rồi kiểm tra cả trường hợp hợp lệ và các trường hợp sai timestamp, body hoặc signature. Không dùng signing secret production trong test. Với webhook, mock HTTP client để kiểm tra URL được lấy từ đúng destination reference và payload được gửi đúng định dạng.

## 9. Ghi nhớ khi triển khai hệ thống thông báo

Hãy xem ba credential theo ba hướng khác nhau: OAuth client secret giúp backend chứng minh danh tính Slack app khi cài đặt hoặc cấp quyền; signing secret giúp backend xác minh request HTTP đến từ Slack; Incoming Webhook URL cho phép backend gửi thông báo tới cuộc trò chuyện đã gắn với webhook. Bot token và app-level token là các credential khác, phục vụ gọi Web API và mở kết nối Socket Mode theo quyền được cấp.

Khi tách rõ mục đích, lưu mỗi giá trị trong kho bí mật phù hợp, giới hạn quyền truy cập và kiểm thử đúng luồng, ứng dụng Java/Spring có thể gửi cảnh báo bằng Incoming Webhooks hoặc Web API, đồng thời tiếp nhận tương tác Slack an toàn mà không trộn lẫn quyền xác thực giữa các thành phần.
