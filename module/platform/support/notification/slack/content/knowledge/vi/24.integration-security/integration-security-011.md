# TLS, proxy, giới hạn đầu vào và quyền truy cập endpoint tương tác

Slack notification service không chỉ gửi message ra ngoài. Ứng dụng Java/Spring còn có thể nhận Events API, interactive components, slash commands, options requests hoặc view submissions. Các endpoint này nằm trên đường đi của hành động từ người dùng tới hệ thống nghiệp vụ. Nếu endpoint không xác minh nguồn gửi, proxy làm thay đổi request body, hoặc ứng dụng tin dữ liệu do client cung cấp, kẻ tấn công có thể giả mạo thao tác, truy cập nhầm workspace hoặc làm cạn tài nguyên.

Bảo vệ endpoint cần nhiều lớp phối hợp: TLS cho đường truyền, proxy được cấu hình đúng, xác minh Slack request signature trên body nguyên bản, chống replay, giới hạn kích thước và tốc độ request, kiểm tra workspace/user/channel/action, cùng cơ chế ACK nhanh và xử lý bất đồng bộ. Mỗi lớp giải quyết một rủi ro riêng; HTTPS không thay thế signature verification, còn chữ ký hợp lệ cũng không chứng minh người dùng có quyền thực hiện mọi thao tác trong ứng dụng.

Bài học này tập trung vào cách triển khai các lớp bảo vệ đó cho Slack integration bằng Java/Spring, bao gồm Events API HTTP, interactive endpoint, slash command và một số lưu ý khi dùng Socket Mode.

## 1. Xác định bề mặt tấn công của Slack integration

Một Slack app có thể có nhiều endpoint hoặc luồng kết nối:

| Bề mặt | Dữ liệu nhận | Rủi ro chính |
|---|---|---|
| Events API Request URL | JSON event callback, URL verification | Giả mạo event, replay, body lớn, xử lý chậm |
| Interactivity Request URL | Button/select action, block action, view submission | Người dùng trái quyền kích hoạt thao tác, payload giả, replay |
| Slash command URL | Form-urlencoded command, text, user/channel | Command injection, giả mạo command, lạm dụng tài nguyên |
| Options request | Giá trị tìm kiếm hoặc lựa chọn động | Enumeration, truy vấn tốn kém, dữ liệu đầu vào không tin cậy |
| OAuth callback | Authorization code và state | CSRF, code injection, cài nhầm workspace |
| Incoming Web API sender | Request outbound tới Slack | Token lộ, proxy/TLS sai, SSRF nếu URL không được kiểm soát |
| Socket Mode connection | WebSocket envelope | Token app-level lộ, kết nối không an toàn, ACK trễ |

Một endpoint nhận nhiều loại payload phải phân biệt loại request sau khi xác minh chữ ký. Không giả định mọi request đều là JSON. Events API thường gửi JSON; interactive components và slash commands thường gửi application/x-www-form-urlencoded.

Hãy lập danh sách endpoint thực sự được bật trong app settings. Endpoint không sử dụng nên tắt hoặc không đăng ký. Mỗi endpoint cần có owner, mục đích, loại payload, authentication method, giới hạn tài nguyên và chính sách xử lý lỗi.

## 2. TLS cho endpoint nhận request từ Slack

Slack gửi request tới Request URL qua HTTPS. Endpoint công khai phải có chứng chỉ TLS hợp lệ, hostname khớp URL đã cấu hình và chuỗi chứng chỉ được client tin cậy.

Các nguyên tắc:

- Chỉ công bố HTTPS URL; không dùng HTTP endpoint để nhận Slack payload.
- Dùng TLS 1.2 trở lên và cấu hình cipher suite theo tiêu chuẩn của nền tảng triển khai.
- Gia hạn chứng chỉ tự động và theo dõi ngày hết hạn.
- Tắt giao thức TLS cũ không còn được hỗ trợ.
- Không chuyển request chứa payload hoặc credential qua kết nối nội bộ không được bảo vệ nếu mạng đó không đáng tin cậy.
- Không redirect POST từ HTTP sang HTTPS để sửa cấu hình sai; cập nhật trực tiếp Request URL thành HTTPS.
- Hạn chế truy cập trực tiếp vào ứng dụng phía sau reverse proxy nếu thiết kế yêu cầu mọi request đi qua lớp biên.

Một kiến trúc thường gặp:

~~~text
Slack
  |
  | HTTPS + Slack signature
  v
Load balancer / reverse proxy
  |
  | TLS nội bộ hoặc private network được kiểm soát
  v
Spring Boot application
  |
  +--> Signature verification
  +--> Input validation
  +--> Authorization
  +--> Durable event/outbox
~~~

TLS bảo vệ tính bí mật và toàn vẹn của dữ liệu trên đường truyền. Nó không xác thực rằng một POST thực sự do Slack gửi. Kẻ tấn công vẫn có thể gọi một HTTPS endpoint công khai bằng công cụ tùy ý; vì vậy ứng dụng phải xác minh Slack signature.

### 2.1. TLS termination tại load balancer

Trong nhiều hệ thống, TLS kết thúc ở load balancer hoặc ingress controller. Proxy chuyển tiếp request HTTP tới Spring Boot trong private network. Cách làm này có thể phù hợp nếu network boundary được kiểm soát.

Cần bảo đảm:

- Chỉ proxy được phép kết nối tới port của ứng dụng.
- Backend không công khai trực tiếp ra Internet.
- Nếu network nội bộ không đáng tin cậy hoặc đi qua nhiều vùng mạng, dùng TLS/mTLS giữa proxy và backend.
- Proxy giữ nguyên request body byte-for-byte để signature verification còn hợp lệ.
- Không thay đổi content encoding, newline, charset hoặc serialize lại JSON trước khi ứng dụng xác minh.
- Header xác định scheme/client IP chỉ được tin từ proxy đã được allowlist.

Nếu proxy giải nén, chuẩn hóa hoặc viết lại body, chữ ký tính trên body mà Slack gửi sẽ không khớp với body ứng dụng nhận. Cấu hình proxy phải giữ nguyên body và không áp dụng middleware chỉnh sửa payload trước signature verifier.

## 3. Cấu hình reverse proxy và header tin cậy

Proxy có thể thêm các header như X-Forwarded-For, X-Forwarded-Proto và X-Forwarded-Host. Các header này có thể bị caller tự gửi nếu proxy không xóa giá trị đầu vào rồi ghi lại giá trị đáng tin cậy.

Ví dụ Nginx tối giản:

~~~nginx
server {
    listen 443 ssl;
    server_name slack-hooks.example.internal;

    client_max_body_size 256k;
    client_body_timeout 10s;

    location /slack/ {
        proxy_pass http://notification-service;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 5s;

        proxy_request_buffering on;
    }
}
~~~

Đây là ví dụ cấu hình, không phải cấu hình dùng nguyên xi cho mọi hạ tầng. Giới hạn 256 KiB và timeout cần được chọn theo payload, proxy và SLA thực tế. Nếu có nhiều proxy hop, cấu hình X-Forwarded-For phải phản ánh đúng chuỗi proxy đáng tin; không dùng cơ chế nối header đầu vào một cách mù quáng nếu giá trị ban đầu chưa được làm sạch.

Trong Spring Boot, chỉ bật xử lý forwarded headers khi ứng dụng nằm sau proxy đã xác định. Không tin X-Forwarded-For từ Internet để quyết định quyền truy cập hoặc giới hạn rate theo IP. Kẻ gọi trực tiếp có thể tự đặt header này.

IP allowlist có thể là lớp giảm bề mặt tấn công nếu tổ chức quản lý được dải IP Slack cập nhật, nhưng không thay signature verification. Địa chỉ nguồn có thể thay đổi và proxy có thể che địa chỉ gốc. Chữ ký Slack là cơ chế xác minh request cần được thực hiện ở ứng dụng.

## 4. Xác minh Slack request signature trên raw body

Slack gửi các header:

- X-Slack-Request-Timestamp
- X-Slack-Signature

Ứng dụng tạo signing base theo định dạng:

~~~text
v0:{timestamp}:{raw_request_body}
~~~

Sau đó tính HMAC-SHA256 bằng Signing Secret của Slack và so sánh với signature nhận được. Body phải là byte gốc của request trước khi parse JSON, decode form, chuẩn hóa khoảng trắng hoặc serialize lại.

Quy trình:

1. Đọc raw body trong giới hạn kích thước.
2. Lấy timestamp và signature từ header.
3. Kiểm tra định dạng timestamp và signature.
4. Từ chối timestamp quá cũ hoặc nằm quá xa trong tương lai; Slack khuyến nghị cửa sổ 5 phút để chống replay.
5. Tạo signing base bằng đúng raw body.
6. Tính HMAC-SHA256.
7. So sánh bằng constant-time comparison.
8. Chỉ sau khi hợp lệ mới parse và xử lý payload.

Không dùng user_id, team_id, channel_id hay nội dung message từ request chưa được xác minh để thực hiện nghiệp vụ.

### 4.1. Ví dụ verifier bằng Java

Ví dụ sau minh họa lõi kiểm tra signature. Signing Secret phải được inject từ secret manager; không hard-code trong source code.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackSignatureVerifier {
    private static final Duration MAX_CLOCK_SKEW =
        Duration.ofMinutes(5);

    private final byte[] signingSecret;
    private final Clock clock;

    public SlackSignatureVerifier(
            String signingSecret,
            Clock clock
    ) {
        this.signingSecret =
            signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(
            String timestampHeader,
            String signatureHeader,
            byte[] rawBody
    ) {
        if (timestampHeader == null
                || signatureHeader == null
                || rawBody == null
                || !timestampHeader.matches("[0-9]{1,12}")
                || !signatureHeader.matches("v0=[0-9a-f]{64}")) {
            return false;
        }

        final long requestEpochSeconds;
        try {
            requestEpochSeconds = Long.parseLong(timestampHeader);
        } catch (NumberFormatException ex) {
            return false;
        }

        Instant requestTime =
            Instant.ofEpochSecond(requestEpochSeconds);
        Duration skew = Duration.between(requestTime, clock.instant());

        if (skew.abs().compareTo(MAX_CLOCK_SKEW) > 0) {
            return false;
        }

        try {
            byte[] prefix = (
                "v0:" + timestampHeader + ":"
            ).getBytes(StandardCharsets.UTF_8);

            byte[] signingBase = new byte[prefix.length + rawBody.length];
            System.arraycopy(prefix, 0, signingBase, 0, prefix.length);
            System.arraycopy(
                rawBody, 0, signingBase, prefix.length, rawBody.length
            );

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));

            String expected = "v0=" +
                HexFormat.of().formatHex(mac.doFinal(signingBase));

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signatureHeader.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (Exception ex) {
            return false;
        }
    }
}
~~~

Đây là code minh họa; trong production cần quản lý lỗi cấu hình Signing Secret rõ ràng, không nuốt mọi exception thành lỗi signature chung mà không có metric/log an toàn. Không log secret, raw body hoặc signature đầy đủ.

Dùng Clock để kiểm thử timestamp. Máy chủ cần đồng bộ thời gian qua NTP hoặc dịch vụ time sync của nền tảng triển khai; clock lệch có thể làm request hợp lệ bị từ chối hoặc cửa sổ chống replay mất hiệu lực.

### 4.2. So sánh constant-time

Không dùng String.equals() cho phép so sánh signature nếu có thể dùng MessageDigest.isEqual trên byte array. Constant-time comparison giảm rò rỉ thông tin qua thời gian so sánh.

Verifier phải từ chối:

- Thiếu timestamp.
- Thiếu signature.
- Signature không có prefix/format hợp lệ.
- Timestamp không parse được.
- Timestamp quá cũ hoặc quá xa trong tương lai.
- HMAC không khớp.
- Signing Secret không được cấu hình.

Nếu secret bị thiếu, đó là lỗi cấu hình server và nên phát cảnh báo; không coi request là hợp lệ để tránh làm endpoint fail-open.

## 5. Giữ nguyên raw body trong Spring

Không deserialize payload trước khi xác minh chữ ký. Ví dụ controller có thể nhận byte[]:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackRequestController {
    private final SlackSignatureVerifier verifier;
    private final SlackRequestProcessor processor;

    public SlackRequestController(
            SlackSignatureVerifier verifier,
            SlackRequestProcessor processor
    ) {
        this.verifier = verifier;
        this.processor = processor;
    }

    @PostMapping(
        value = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<Void> events(
            @RequestHeader("X-Slack-Request-Timestamp")
            String timestamp,
            @RequestHeader("X-Slack-Signature")
            String signature,
            @RequestBody byte[] rawBody
    ) {
        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .build();
        }

        processor.acceptVerifiedEventsPayload(rawBody);
        return ResponseEntity.ok().build();
    }
}
~~~

SlackRequestProcessor chỉ được parse payload sau khi signature hợp lệ. Controller này là khung minh họa; cần thêm giới hạn body ở proxy và ứng dụng, xử lý lỗi parse, durable persistence và ACK deadline.

Nếu một filter, logging middleware hoặc request wrapper đọc body trước controller, hãy bảo đảm nó cache đúng byte gốc và không thay đổi nội dung. Không dùng getParameterMap() hoặc parse form trước khi verifier nhận raw body.

Với endpoint interactivity/slash command, body thường là form-urlencoded. Vẫn xác minh chữ ký trên toàn bộ raw form body trước, rồi mới decode trường payload hoặc các tham số command.

## 6. Phân biệt payload JSON và form-urlencoded

Events API thường gửi JSON event callback. Interactivity và slash commands thường gửi form-urlencoded.

Ví dụ interactive request có body:

~~~text
payload=%7B%22type%22%3A%22block_actions%22%2C%22user%22%3A...
~~~

Chữ ký Slack được tính trên raw body dạng URL-encoded đó, không phải JSON đã decode từ trường payload.

Trình tự đúng:

~~~text
HTTP request bytes
       |
       v
Enforce body size limit
       |
       v
Verify timestamp + Slack signature
       |
       v
Check content type / endpoint type
       |
       +--> application/json
       |       |
       |       v
       |    Parse Events API JSON
       |
       +--> application/x-www-form-urlencoded
               |
               v
            Parse form fields
               |
               v
            Decode payload JSON if present
               |
               v
            Validate schema and authorize action
~~~

Không dùng cùng một parser tùy tiện cho mọi endpoint. Mỗi URL nên khai báo content type được phép và loại payload dự kiến. Từ chối content type không phù hợp, body rỗng bất thường hoặc payload có cấu trúc không hợp lệ.

## 7. Chống replay và chống xử lý trùng

Timestamp trong Slack signature giúp từ chối request cũ hơn cửa sổ cho phép. Tuy nhiên, request hợp lệ vẫn có thể được gửi lại trong cửa sổ đó, hoặc Slack có thể retry delivery.

Chống replay và idempotency giải quyết hai vấn đề khác nhau:

- **Timestamp check**: hạn chế request cũ bị phát lại.
- **Event/action idempotency**: ngăn cùng một thao tác tạo side effect nhiều lần.

Với Events API, dùng event_id làm khóa delivery idempotency. Với interactive actions, lưu một action receipt theo các trường định danh phù hợp như workspace, user, action ID, message timestamp và action payload identifier nếu có. Không chỉ dựa vào timestamp để chống duplicate.

Ví dụ bảng receipt:

~~~sql
CREATE TABLE slack_interaction_receipt (
    receipt_id BIGSERIAL PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    user_id VARCHAR(32),
    action_id VARCHAR(128),
    message_ts VARCHAR(32),
    request_fingerprint VARCHAR(128) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    processing_status VARCHAR(24) NOT NULL,
    UNIQUE (workspace_id, request_fingerprint)
);
~~~

request_fingerprint nên được tạo từ định danh ổn định của thao tác, không dùng raw body làm khóa duy nhất nếu body có field biến động giữa các lần retry. Với action nghiệp vụ, có thể thêm business idempotency key theo resource và state version.

Lưu receipt và outbox trong cùng transaction trước khi ACK nếu xử lý bất đồng bộ. Không thực hiện side effect hai lần chỉ vì Slack gửi lại request hoặc người dùng double-click button.

## 8. Giới hạn kích thước request và thời gian xử lý

Endpoint công khai có thể bị gửi body rất lớn, form có nhiều field, JSON lồng sâu hoặc request gửi chậm để giữ connection. Giới hạn cần áp dụng ở proxy và application.

Cần xác định:

- Maximum request body bytes theo endpoint.
- Maximum JSON nesting depth nếu parser hỗ trợ.
- Maximum string length cho text, action value và metadata.
- Maximum số blocks, actions, options và selected values mà ứng dụng chấp nhận.
- Maximum số file/reference được xử lý từ một request.
- Read timeout và request timeout.
- Giới hạn số request đồng thời và queue capacity.

Ví dụ Nginx ở mục proxy đặt client_max_body_size 256k chỉ là mức khởi đầu minh họa. Chọn giới hạn theo payload thực tế và tài liệu Slack; không copy con số mà không đo. Có thể dùng giới hạn khác nhau cho Events API, interactivity và upload endpoint nếu kiến trúc có các loại request riêng.

Không chỉ tin Content-Length: request có thể dùng chunked transfer. Proxy và server phải thực thi giới hạn khi đọc stream, dừng sớm khi vượt ngưỡng và không buffer body không giới hạn vào memory.

### 8.1. Giới hạn ở tầng ứng dụng

Có thể dùng filter đọc body qua bounded stream hoặc giới hạn tại servlet container. Ví dụ logic:

~~~java
public final class RequestBodyLimit {
    private final long maxBytes;

    public RequestBodyLimit(long maxBytes) {
        this.maxBytes = maxBytes;
    }

    public void validateContentLength(long contentLength) {
        if (contentLength > maxBytes) {
            throw new RequestTooLargeException();
        }
    }
}
~~~

Đoạn code trên chỉ kiểm tra header Content-Length, không đủ để bảo vệ chunked request. Production cần thêm bounded stream hoặc container/proxy limit để đếm số byte thực tế đã đọc. Khi vượt giới hạn, trả HTTP 413 và ghi metric; không tiếp tục parse phần body còn lại.

Đặt giới hạn parser và schema validation sau signature verification. Ở lớp biên vẫn cần giới hạn bytes trước verifier để tránh tiêu thụ memory/CPU quá mức.

## 9. Kiểm tra content type, schema và trường dữ liệu

Sau khi xác minh signature, kiểm tra content type theo endpoint:

| Endpoint | Content type dự kiến |
|---|---|
| Events API | application/json |
| Interactivity | application/x-www-form-urlencoded |
| Slash commands | application/x-www-form-urlencoded |
| OAuth callback | Query parameters theo redirect flow |
| Endpoint nội bộ riêng | Chỉ content type được thiết kế và cho phép |

Không chấp nhận text/plain, XML hoặc content type tùy ý nếu endpoint không hỗ trợ.

Schema validation cần kiểm tra:

- Payload có type nằm trong danh sách event/action được hỗ trợ.
- Các ID có format và độ dài hợp lý.
- team_id hoặc enterprise_id có thể resolve installation.
- user.id, channel.id, message.ts đúng kiểu.
- Block/action structure không vượt giới hạn ứng dụng.
- Các field bắt buộc có mặt cho loại payload đó.
- Unknown event/action được xử lý an toàn, không gây lỗi parser toàn hệ thống.

Có thể bỏ qua field không dùng để tương thích khi Slack bổ sung field mới, nhưng không được bỏ qua kiểm tra bắt buộc về workspace, author và authorization. Phân biệt schema có field lạ với payload không hợp lệ.

Không cho phép JSON parser tự động bind payload vào domain command có side effect. Dùng DTO inbound riêng, sau đó chuyển sang command nội bộ đã validate.

## 10. Quyền truy cập endpoint: signature không thay authorization

Slack signature chứng minh request được ký bằng Signing Secret của app. Nó không chứng minh người dùng trong payload có quyền thực hiện mọi hành động trong hệ thống của bạn.

Sau signature verification, cần kiểm tra authorization theo ngữ cảnh:

1. api_app_id có đúng Slack app đang phục vụ endpoint không.
2. team_id hoặc enterprise_id có installation active không.
3. user.id có thuộc workspace/installation đó không.
4. User có quyền thực hiện hành động trong hệ thống nghiệp vụ không.
5. Channel có nằm trong allowlist hoặc phạm vi được phép không.
6. action_id có thuộc danh sách handler đã đăng ký không.
7. Resource ID trong action value có thuộc tenant/workspace hiện tại không.
8. Resource vẫn ở trạng thái cho phép thao tác không.

Ví dụ một button Resolve incident không được phép đóng incident chỉ vì payload có action_id resolve_incident. Server cần tải incident từ database, kiểm tra tenant, owner/on-call role, trạng thái hiện tại và quyền actor trước khi đổi state.

Payload Slack là dữ liệu đầu vào, không phải nguồn sự thật cho quyền truy cập.

## 11. Allowlist action_id và kiểm tra actor

Định nghĩa rõ action được hỗ trợ:

~~~java
public enum SupportedSlackAction {
    ACKNOWLEDGE_INCIDENT,
    OPEN_RUNBOOK,
    REQUEST_ESCALATION,
    RESOLVE_INCIDENT
}
~~~

Adapter ánh xạ action_id thành enum đã biết. Nếu action ID không nằm trong registry, trả response phù hợp và ghi nhận unsupported action; không phản chiếu action ID thành tên method hoặc class để gọi động.

Ví dụ policy:

~~~java
public AuthorizationDecision authorize(
        SlackInteraction interaction,
        UserPrincipal actor,
        Incident incident
) {
    if (!interaction.workspaceId().equals(incident.workspaceId())) {
        return AuthorizationDecision.deny("workspace_mismatch");
    }

    if (!incident.isOpen()) {
        return AuthorizationDecision.deny("incident_not_open");
    }

    if (!actor.hasRole("INCIDENT_RESPONDER")) {
        return AuthorizationDecision.deny("role_required");
    }

    return AuthorizationDecision.allow();
}
~~~

Các model là kiểu do ứng dụng định nghĩa. Trong production, role và ownership phải được đọc từ nguồn authorization có thẩm quyền, không tin một field role do request Slack gửi lên. Nếu người dùng đã rời workspace hoặc bị thu hồi quyền, policy phải phản ánh trạng thái hiện tại theo mức độ bảo mật của thao tác.

Với thao tác nhạy cảm như đóng incident, thay đổi cấu hình hoặc phê duyệt, có thể yêu cầu xác nhận bổ sung trong ứng dụng hoặc kiểm tra quyền hiện tại từ hệ thống nguồn.

## 12. Không tin action value, URL và response_url

Các giá trị trong button/select có thể do ứng dụng tạo ra nhưng vẫn phải xem là input không tin cậy khi quay lại server. Người dùng hoặc client có thể sửa payload hoặc gửi request giả nếu endpoint không xác minh.

Nguyên tắc:

- Chỉ truyền reference ID cần thiết trong value; không nhúng token hay dữ liệu bí mật.
- Kiểm tra resource tồn tại và thuộc đúng workspace/tenant.
- Không thực thi câu lệnh SQL, shell hoặc template từ action value.
- Không lấy URL tùy ý từ payload rồi server-side fetch.
- Không dùng URL trong message làm bằng chứng authorization.
- Escape nội dung người dùng trước khi đưa vào Slack mrkdwn.
- Dùng plain_text khi không cần formatting.

response_url trong interaction payload là một capability URL có thể cho phép phản hồi vào message. Xem nó như secret: không log, không lưu lâu hơn cần thiết và không chuyển cho client không đáng tin. Nếu ứng dụng phải gọi URL này, chỉ chấp nhận scheme HTTPS và hostname Slack được cấu hình rõ; tắt redirect hoặc kiểm tra từng redirect để tránh SSRF. Khi có thể, dùng Slack Web API client với credential đã quản lý thay vì fetch URL tùy ý.

## 13. Bảo vệ OAuth callback và state

OAuth callback có thể mang authorization code và state. Dù callback không phải interactive action, nó cũng là endpoint công khai quan trọng.

Cần:

- Tạo state ngẫu nhiên, đủ entropy và gắn với phiên cài đặt.
- Lưu state server-side hoặc ký/mã hóa theo thiết kế an toàn.
- Kiểm tra state đúng một lần và hết hạn nhanh.
- Ràng buộc callback với redirect URI đã đăng ký.
- Không chấp nhận redirect URI do request tùy ý cung cấp.
- Đổi authorization code ở backend, không gửi client secret ra browser.
- Lưu installation và token theo workspace/Enterprise identity sau khi xác minh.
- Chống dùng lại code/state.

Nếu ứng dụng có web UI riêng dùng cookie session, áp dụng CSRF protection cho các thao tác browser-originated. Slack signature bảo vệ request do Slack gửi; nó không thay CSRF token cho form của website riêng.

## 14. Rate limiting và kiểm soát tài nguyên

Endpoint Slack công khai có thể bị flood bằng request giả, request signature sai hoặc request hợp lệ lặp lại. Áp dụng giới hạn theo nhiều chiều:

| Khóa giới hạn | Mục đích |
|---|---|
| IP nguồn đã xác minh qua proxy | Giảm flood từ một nguồn |
| Workspace/installation | Ngăn một tenant chiếm toàn bộ tài nguyên |
| User ID | Hạn chế spam interaction từ một người dùng |
| Action ID/command | Hạn chế thao tác tốn kém |
| Global concurrency | Bảo vệ thread, connection pool và CPU |
| Queue capacity | Ngăn backlog không giới hạn |

IP chỉ là tín hiệu phụ vì nhiều người dùng có thể dùng chung NAT và header forwarding có thể bị giả nếu proxy không được tin cậy. Với request signature sai, có thể áp dụng giới hạn ở edge trước khi chạy HMAC; với request hợp lệ, dùng workspace/user/action quota.

Rate limiter nên phân biệt:

- Signature invalid: từ chối, ghi metric, không parse payload sâu.
- Request hợp lệ nhưng vượt quota: trả response theo semantics endpoint và chính sách retry.
- Request hợp lệ, đã lưu bền vững: ACK nhanh rồi xử lý async.
- Một action lặp lại: trả kết quả idempotent, không tạo side effect mới.

Không dùng một giới hạn toàn cục quá thấp làm mất sự kiện của mọi workspace. Cần quota theo tenant và global circuit breaker.

## 15. ACK nhanh và xử lý bất đồng bộ

Slack yêu cầu endpoint tương tác phản hồi nhanh; nhiều request tương tác cần được acknowledge trong khoảng 3 giây. Events API cũng yêu cầu endpoint phản hồi trong thời hạn ngắn. Không thực hiện truy vấn nghiệp vụ dài, gọi hệ thống ngoài hoặc gửi message Slack tiếp theo trước khi ACK nếu có thể làm trễ.

Một pipeline phù hợp:

~~~text
Receive HTTP request
        |
        v
Enforce byte/time limits
        |
        v
Verify Slack signature
        |
        v
Validate app/workspace + payload shape
        |
        v
Persist receipt and outbox
        |
        v
Return 2xx / interaction ACK
        |
        v
Async worker
        |
        v
Authorize actor and current resource state
        |
        v
Execute business action
        |
        v
Send follow-up via Web API if needed
~~~

Với thao tác cần trả kết quả đồng bộ như mở modal, ACK có thể chứa response phù hợp với Slack interaction protocol. Không ACK rỗng rồi kỳ vọng modal tự mở sau đó. Với nghiệp vụ dài, ACK trước và cập nhật qua Web API hoặc response mechanism phù hợp sau khi xử lý.

Nếu không thể ghi durable receipt/outbox, không trả ACK thành công rồi bỏ mất công việc. Ghi lỗi vận hành và áp dụng response/retry policy phù hợp với loại endpoint. Dedupe vẫn cần thiết vì delivery có thể lặp.

## 16. Timeout, connection pool và queue

Bảo vệ endpoint còn là bảo vệ tài nguyên của ứng dụng:

- Đặt connection timeout và read timeout ở reverse proxy.
- Giới hạn số request đồng thời theo năng lực worker.
- Không để thread servlet chờ Slack Web API call dài.
- Dùng bounded queue, không dùng queue vô hạn.
- Có backpressure khi queue gần đầy.
- Tách pool cho ingress và worker nếu tải khác nhau.
- Hạn chế số lần retry và thời gian retry.
- Có circuit breaker cho dependency nội bộ.
- Giới hạn kích thước log và không log raw body.

Nếu queue đầy, hệ thống cần có hành vi rõ: từ chối trước ACK nếu chưa persist được; hoặc ghi durable backlog ở tầng khác rồi ACK. Không âm thầm drop event.

## 17. Cấu hình Spring Security cho endpoint Slack

Slack endpoint thường là server-to-server webhook, không phải browser form có session cookie. Có thể cấu hình một security chain riêng cho các URL này, nhưng vẫn cần signature verification ở application layer.

Ví dụ minh họa:

~~~java
@Bean
@Order(1)
SecurityFilterChain slackWebhookSecurity(HttpSecurity http)
        throws Exception {
    return http
        .securityMatcher("/slack/**")
        .csrf(csrf -> csrf.disable())
        .sessionManagement(session ->
            session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            )
        )
        .authorizeHttpRequests(auth ->
            auth.anyRequest().permitAll()
        )
        .build();
}
~~~

Đây chỉ là cấu hình filter chain cho endpoint server-to-server. permitAll không có nghĩa payload được tin cậy: controller/filter bắt buộc xác minh Slack signature, workspace, action và authorization trước side effect.

Nếu cùng ứng dụng có browser UI hoặc endpoint dùng cookie session, không tắt CSRF toàn cục. Chỉ giới hạn ngoại lệ ở đúng Slack webhook path; các form browser vẫn phải có CSRF protection. Không để URL /slack/** vô tình match các API quản trị khác.

Có thể dùng Spring Security custom filter để xác minh signature trước controller. Nếu làm vậy, phải bảo đảm filter có raw body byte gốc, body size đã giới hạn và request wrapper cho phép controller đọc lại đúng payload.

## 18. Socket Mode và proxy

Socket Mode dùng kết nối WebSocket outbound từ app tới Slack, do đó không cần public Request URL cho event delivery. Tuy nhiên, nó không loại bỏ yêu cầu bảo vệ kết nối:

- Dùng wss:// và xác minh TLS certificate.
- App-level token có scope phù hợp phải được lưu trong secret manager.
- Proxy outbound chỉ cho phép destination Slack cần thiết.
- Không log WebSocket URL hoặc token chứa trong URL.
- ACK envelope nhanh theo SDK.
- Persist event trước ACK nếu cần đảm bảo xử lý sau restart.
- Dedupe event theo event_id.
- Giới hạn queue và concurrency của handler.

Nếu dùng HTTP proxy cho WebSocket, kiểm tra hỗ trợ Upgrade headers, idle timeout và reconnect behavior. Không mở inbound port công khai chỉ để nhận Socket Mode event.

## 19. Logging, audit và giám sát bảo mật

Log phải đủ để điều tra mà không làm lộ secret hoặc payload riêng tư.

Nên ghi:

- Request ID/correlation ID.
- Endpoint type.
- Kết quả signature verification.
- Workspace/installation ID đã resolve.
- Event ID hoặc interaction receipt ID.
- User/action ID đã làm sạch.
- Authorization decision và reason code.
- Body size và processing latency.
- ACK latency.
- Rate-limit decision.
- Queue/outbox status.

Không ghi:

- Signing Secret.
- Bot/user/app-level token.
- Incoming Webhook URL.
- OAuth authorization code hoặc refresh token.
- response_url đầy đủ.
- Raw request body chứa nội dung riêng tư.
- Authorization header.
- Payload có dữ liệu cá nhân không cần thiết.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| slack_signature_valid_total | Request có signature hợp lệ |
| slack_signature_invalid_total | Request bị từ chối do signature |
| slack_replay_rejected_total | Request timestamp ngoài cửa sổ |
| slack_request_body_rejected_total | Body vượt giới hạn |
| slack_interaction_unauthorized_total | Actor/action không đủ quyền |
| slack_interaction_duplicate_total | Interaction đã được xử lý |
| slack_endpoint_ack_latency_seconds | Thời gian tới ACK |
| slack_endpoint_rate_limited_total | Request bị rate limit |
| slack_endpoint_queue_depth | Số job đang chờ |
| slack_endpoint_parse_failure_total | Payload không parse/validate được |

Không dùng raw user ID, channel ID hoặc token làm label có cardinality cao. Dùng log/audit store để tra cứu theo ID khi có quyền.

## 20. Kiểm thử TLS, proxy và signature verification

Các test bảo mật nên kiểm tra cả trường hợp hợp lệ và bị từ chối.

| Tình huống | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| HTTPS hợp lệ | Cert đúng hostname, chain hợp lệ | Request đi qua TLS |
| HTTP URL | Request URL cấu hình là HTTP | Không được bật endpoint |
| Signature đúng | Raw body và secret khớp | Pass |
| Signature sai | Thay một byte body | 401/403, không side effect |
| Body bị proxy viết lại | Whitespace/encoding đổi | Signature fail và phát hiện cấu hình proxy |
| Timestamp cũ | Cũ hơn cửa sổ cho phép | Reject replay |
| Timestamp tương lai | Lệch quá giới hạn | Reject |
| Thiếu header | Không có timestamp/signature | Reject |
| Content type sai | JSON gửi tới form endpoint | Reject |
| Body quá lớn | Vượt giới hạn | 413, không parse |
| Chunked body quá lớn | Không có Content-Length, stream vượt ngưỡng | Dừng đọc |
| Header forwarding giả | Caller tự đặt X-Forwarded-For | Không được coi là IP tin cậy |
| Proxy bypass | Gọi trực tiếp backend từ Internet | Network policy chặn |
| Signing Secret thiếu | Cấu hình server không có secret | Fail closed, cảnh báo |
| Request duplicate | Cùng event/action ID | Không chạy side effect lần hai |

Dùng Clock.fixed để kiểm tra timestamp boundary. Tạo signature test bằng signing secret giả lập; không dùng secret production trong fixture.

### 20.1. Kiểm thử authorization của interaction

Các test cần bao gồm:

- Workspace hợp lệ nhưng user không có role.
- User hợp lệ nhưng channel không nằm trong allowlist.
- Action ID không được đăng ký.
- Resource ID thuộc workspace khác.
- Incident đã đóng nhưng button cũ vẫn được click.
- User đã bị gỡ khỏi workspace.
- Cùng action được gửi hai lần.
- Action value bị sửa.
- Payload có URL ngoài allowlist.
- Request signature đúng nhưng authorization bị từ chối.

Test quan trọng: signature hợp lệ nhưng actor không có quyền vẫn phải bị từ chối. Điều này chứng minh authentication và authorization được kiểm tra riêng.

## 21. Checklist trước khi mở endpoint tương tác

- [ ] Tất cả Request URL dùng HTTPS với chứng chỉ hợp lệ.
- [ ] TLS termination và proxy trust boundary được tài liệu hóa.
- [ ] Backend chỉ nhận traffic từ proxy được tin cậy.
- [ ] Proxy giữ nguyên raw request body.
- [ ] Header forwarding chỉ được tin từ proxy đã allowlist.
- [ ] Raw body được giới hạn byte trước khi parse.
- [ ] Signature HMAC-SHA256 được xác minh trước mọi side effect.
- [ ] Timestamp được kiểm tra trong cửa sổ chống replay.
- [ ] Signature được so sánh constant-time.
- [ ] Signing Secret lấy từ secret manager và có quy trình rotation.
- [ ] Content type được kiểm tra theo endpoint.
- [ ] JSON/form payload được parse sau signature verification.
- [ ] Workspace/Enterprise installation được xác minh.
- [ ] User, channel, action ID và resource được authorize server-side.
- [ ] Action value và URL được coi là dữ liệu không tin cậy.
- [ ] Có idempotency receipt cho event và interaction.
- [ ] Có rate limit theo IP tin cậy, workspace, user và action.
- [ ] ACK được gửi đúng hạn; xử lý dài chạy async.
- [ ] Queue có giới hạn và backpressure.
- [ ] Không log token, signature secret, webhook URL hoặc raw body nhạy cảm.
- [ ] Có metric signature failure, replay, body reject, unauthorized và ACK latency.
- [ ] Có test proxy, signature, body limit, replay và authorization.

## 22. Nguyên tắc áp dụng

Bảo vệ Slack integration bắt đầu từ TLS và ranh giới proxy, nhưng không dừng ở đó. Reverse proxy phải giữ nguyên raw body, chỉ tin header forwarding từ proxy được kiểm soát và giới hạn bytes/timeout trước khi request đi sâu vào ứng dụng. Spring endpoint phải xác minh HMAC signature trên raw body, kiểm tra timestamp để chống replay rồi mới parse JSON hoặc form-urlencoded.

Signature hợp lệ chỉ xác thực request đến từ Slack app; server vẫn phải kiểm tra workspace, user, channel, action ID, resource ownership và trạng thái nghiệp vụ. Giới hạn rate/concurrency, lưu receipt/outbox bền vững và ACK nhanh để xử lý bất đồng bộ. Giữ Signing Secret, token, webhook URL và response_url ngoài log; kiểm thử cả request hợp lệ lẫn request bị từ chối.

## 23. Tài liệu tham khảo chính thức

- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack slash commands](https://docs.slack.dev/interactivity/implementing-slash-commands/)
- [Slack Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack OAuth and scopes](https://docs.slack.dev/authentication/)
- [Spring Security](https://docs.spring.io/spring-security/reference/)
- [Spring Boot web server configuration](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
