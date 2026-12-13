# OAuth v2, redirect URI, state và bước trao đổi authorization code

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring cần cài Slack app vào workspace để lấy bot token và gửi cảnh báo bằng Slack Web API. Với một workspace nội bộ, token có thể được cấu hình sẵn qua secret manager. Khi người dùng ở nhiều workspace tự cài cùng một app, backend cần một OAuth installation flow để Slack xác nhận quyền, trả authorization code và cho phép backend đổi code lấy credential của installation tương ứng.

OAuth v2 gồm hai chặng chính: chuyển người cài đặt tới Slack để cấp quyền, sau đó nhận callback và đổi authorization code lấy token ở backend. `redirect_uri` xác định nơi Slack trả callback; `state` liên kết callback với phiên cài đặt đã khởi tạo và chống CSRF. Backend chỉ lưu installation sau khi đã xác minh callback, đổi code thành công và kiểm tra workspace context.

## Luồng OAuth v2 tổng quan

Các endpoint chính:

| Endpoint | Phương thức | Vai trò |
| --- | --- | --- |
| `https://slack.com/oauth/v2/authorize` | Trình duyệt điều hướng bằng GET | Hiển thị màn hình Slack để người dùng xác nhận cài app và scopes |
| Redirect URI đã đăng ký | Slack gọi bằng redirect sau khi người dùng đồng ý hoặc từ chối | Backend nhận `code`/`state` hoặc thông tin lỗi OAuth |
| `https://slack.com/api/oauth.v2.access` | Backend gửi POST | Đổi authorization code lấy access token và installation metadata |

Sơ đồ quy trình:

```text
Quản trị viên / người cài app
          |
          | 1. Bắt đầu cài đặt
          v
Ứng dụng Java/Spring
  - tạo state ngẫu nhiên
  - lưu state + session/tenant + expiry
          |
          | 2. Redirect tới oauth/v2/authorize
          v
Slack OAuth
  - xác thực người dùng
  - hiển thị workspace và scopes
  - người dùng Allow hoặc Cancel
          |
          | 3. Redirect về redirect_uri
          |    code + state, hoặc error + state
          v
Backend callback
  - xác minh và consume state một lần
  - kiểm tra session/tenant
  - xử lý từ chối nếu có
          |
          | 4. POST oauth.v2.access
          |    client_id + client_secret + code + redirect_uri
          v
Slack OAuth API
          |
          | 5. access_token + scopes + team/enterprise context
          v
Backend
  - kiểm tra response
  - mã hóa credential
  - lưu installation
  - kích hoạt route sau khi commit
```

Điểm quan trọng là authorization code được trao đổi ở backend. Browser không được nhận `client_secret`, bot token hoặc refresh token. Không xem việc người dùng quay lại redirect URI là bằng chứng cài đặt thành công; chỉ response hợp lệ từ `oauth.v2.access` mới cung cấp credential để tạo installation.

## Chuẩn bị Slack app trước khi triển khai OAuth

Trong Slack API app configuration, cần:

1. Xác định app sẽ phục vụ một workspace hay được phân phối để cài ở nhiều workspace.
2. Khai báo OAuth Redirect URLs chính xác, ví dụ `https://notify.example.com/integrations/slack/oauth/callback`.
3. Chọn bot scopes tối thiểu cho các chức năng thực tế, chẳng hạn `chat:write` để gửi message.
4. Bật Incoming Webhooks hoặc Event Subscriptions chỉ khi sản phẩm cần các chức năng đó.
5. Lưu Client ID và Client Secret trong secret manager của backend.
6. Cấu hình app distribution/approval theo chính sách Slack và tổ chức nếu app được cài ngoài workspace phát triển.

Client ID là định danh app và có thể xuất hiện trong URL authorize. Client Secret là credential bí mật, chỉ backend được phép đọc. Signing Secret dùng để xác minh request từ Slack ở Events API/interactivity; nó không thay thế Client Secret trong OAuth code exchange.

Scopes được yêu cầu trong URL authorize phải tương ứng với chức năng đã triển khai. `scope` dành cho bot scopes; `user_scope` dành cho user token scopes khi thật sự cần thao tác dưới danh nghĩa người dùng. Không yêu cầu user scopes chỉ để gửi cảnh báo bằng bot token.

## `redirect_uri` phải khớp với cấu hình đã đăng ký

`redirect_uri` là URL callback mà Slack sẽ chuyển trình duyệt về sau khi người dùng xử lý màn hình cấp quyền. URL này cần được đăng ký trong Slack app và phải khớp chính xác với URL dùng trong OAuth flow.

Ví dụ:

```text
https://notify.example.com/integrations/slack/oauth/callback
```

Các khác biệt nhỏ cũng có thể làm flow thất bại:

- `http` và `https` khác nhau.
- Hostname, subdomain hoặc port khác nhau.
- Path callback khác nhau.
- Dấu `/` cuối URL khác nhau.
- URL được encode hoặc normalize không nhất quán.

Nếu gửi `redirect_uri` trong request authorize, hãy gửi đúng cùng giá trị trong request `oauth.v2.access`. Nếu không chỉ định ở authorize, Slack áp dụng redirect URL đã cấu hình theo quy tắc của endpoint; để tránh mơ hồ, ứng dụng nên chọn một redirect URI cố định, đã đăng ký và sử dụng nhất quán trong cả hai chặng.

Không lấy redirect URI trực tiếp từ query parameter do người dùng cung cấp. Dùng một giá trị allowlist từ cấu hình server để ngăn open redirect và tránh gửi authorization code tới host không tin cậy. Production nên dùng HTTPS với chứng chỉ hợp lệ. Môi trường local development có thể dùng redirect URI được Slack cho phép và đăng ký riêng; không dùng URL local làm cấu hình production.

## Tạo `state` ngẫu nhiên để chống CSRF

`state` là giá trị do ứng dụng tạo trước khi chuyển người dùng sang Slack. Slack trả nguyên giá trị đó về callback để backend chứng minh callback thuộc đúng flow mà ứng dụng đã khởi tạo.

Một `state` an toàn cần:

- Được sinh bằng bộ tạo số ngẫu nhiên mật mã, không dùng timestamp, counter hoặc `Math.random()`.
- Có entropy đủ lớn; ví dụ 32 byte ngẫu nhiên rồi encode Base64 URL-safe không padding.
- Có thời hạn ngắn, thường vài phút theo chính sách ứng dụng.
- Chỉ sử dụng một lần và được consume atomically.
- Gắn với session đăng nhập và tenant nội bộ đã được xác thực.
- Không chứa access token, Client Secret, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm.

Ví dụ Java:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OAuthStateGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public String generate() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }
}
```

Sau khi sinh state, lưu bản ghi server-side trước khi redirect:

```text
state_hash       = SHA-256(state)
session_id       = phiên đăng nhập bắt đầu cài đặt
tenant_id        = tenant đã được xác thực
redirect_uri     = callback URI cố định
requested_scopes = bot scopes đã chọn
expires_at       = thời điểm hết hạn
status           = PENDING
```

Có thể lưu hash của state thay vì giá trị gốc để giảm tác động nếu kho state bị đọc trái phép. Khi callback đến, hash giá trị nhận được và tìm bản ghi tương ứng. Bản ghi phải được kiểm tra session/tenant, thời hạn và trạng thái chưa dùng; thao tác chuyển `PENDING` sang `CONSUMED` cần atomic để callback gửi lặp không được xử lý hai lần.

Với nhiều instance Spring Boot, state store phải dùng kho chia sẻ như database hoặc Redis có TTL và thao tác consume nguyên tử. Không chỉ lưu trong memory của một node vì callback có thể được load balancer chuyển sang node khác.

## Tạo URL authorize an toàn

Slack OAuth v2 authorize endpoint nhận các tham số như:

| Tham số | Ý nghĩa |
| --- | --- |
| `client_id` | Client ID của Slack app |
| `scope` | Danh sách bot scopes, phân tách bằng dấu phẩy |
| `user_scope` | Danh sách user scopes nếu app thực sự cần |
| `redirect_uri` | Callback URI đã đăng ký và được dùng nhất quán khi đổi code |
| `state` | Giá trị ngẫu nhiên dùng một lần do backend tạo |
| `team` | Tham số tùy chọn để gợi ý/preselect workspace trong một số flow; không phải bằng chứng xác thực tenant |

Không nối query string bằng phép ghép chuỗi thủ công. Dùng URI builder để encode giá trị đúng cách:

```java
String authorizeUrl = UriComponentsBuilder
    .fromUriString("https://slack.com/oauth/v2/authorize")
    .queryParam("client_id", slackOAuthProperties.clientId())
    .queryParam("scope", String.join(",", botScopes))
    .queryParam("redirect_uri", slackOAuthProperties.redirectUri())
    .queryParam("state", state)
    .build()
    .encode()
    .toUriString();
```

Nếu dùng `user_scope`, thêm tham số riêng thay vì gộp chung vào `scope`. Chỉ thêm `team` khi sản phẩm muốn gợi ý workspace; backend vẫn phải lấy team/enterprise context từ response OAuth đã xác thực. Không tin workspace ID từ query string authorize như một ràng buộc bảo mật.

Controller có thể trả redirect:

```java
return ResponseEntity.status(HttpStatus.FOUND)
    .location(URI.create(authorizeUrl))
    .build();
```

Chỉ tạo URL từ endpoint cố định `https://slack.com/oauth/v2/authorize`. Không cho request bên ngoài thay host hoặc scheme của authorize endpoint. Không log toàn bộ URL nếu URL có `state`; có thể log một correlation ID nội bộ thay thế.

## Nhận callback: xác minh state trước khi dùng code

Slack chuyển trình duyệt về redirect URI. Callback có thể chứa `code` và `state` khi người dùng chấp thuận, hoặc `error` và `state` khi người dùng từ chối hay flow thất bại.

Backend cần thực hiện theo thứ tự:

1. Kiểm tra callback đi tới đúng route HTTPS đã đăng ký.
2. Đọc `state` và tìm state record server-side.
3. Kiểm tra state tồn tại, chưa hết hạn, chưa được dùng và khớp session/tenant.
4. Consume state một lần bằng thao tác atomic.
5. Nếu có `error`, ghi nhận người dùng từ chối/hủy flow và kết thúc an toàn.
6. Nếu không có `error`, kiểm tra `code` không rỗng rồi mới gọi token exchange.
7. Không render authorization code hoặc token vào HTML, URL redirect tiếp theo hay log.

Không trao đổi code trước khi xác minh state. Nếu state không hợp lệ, hết hạn hoặc đã consume, từ chối callback và không lưu bất kỳ credential nào. Nếu người dùng từ chối, backend nên hiển thị thông báo có kiểm soát và cho phép bắt đầu flow mới; không tạo installation rỗng.

Ví dụ controller rút gọn:

```java
@GetMapping("/integrations/slack/oauth/callback")
public ResponseEntity<String> callback(
        @RequestParam String state,
        @RequestParam(required = false) String code,
        @RequestParam(required = false) String error,
        HttpSession session) {

    PendingOAuthState pending = stateStore.consumeOnce(
        state,
        session.getId(),
        clock.instant());

    if (error != null) {
        return ResponseEntity.badRequest().body("Slack authorization was not completed.");
    }

    if (code == null || code.isBlank()) {
        return ResponseEntity.badRequest().body("Missing authorization code.");
    }

    SlackOAuthInstallation result = oauthClient.exchange(
        code,
        pending.redirectUri());

    installationService.activate(pending.tenantId(), result);
    return ResponseEntity.ok("Slack workspace connected.");
}
```

`stateStore.consumeOnce` phải tự kiểm tra hash, expiry, session binding và chuyển trạng thái atomic. Trong triển khai thực tế, xử lý cả trường hợp session cookie không còn, callback bị gửi lặp và lỗi từ Slack. Phản hồi cho trình duyệt chỉ nên hiển thị trạng thái kết nối; không trả access token hoặc toàn bộ OAuth response.

## Trao đổi authorization code bằng `oauth.v2.access`

Sau khi xác minh callback, backend gửi POST tới `https://slack.com/api/oauth.v2.access`. Các tham số quan trọng:

- `client_id`: Client ID của app.
- `client_secret`: Client Secret chỉ backend được đọc.
- `code`: authorization code nhận từ callback.
- `redirect_uri`: đúng callback URI đã dùng trong authorize request nếu flow đã chỉ định URI đó.

Gửi dữ liệu dạng `application/x-www-form-urlencoded`. Không gọi endpoint này từ browser JavaScript và không đưa Client Secret vào frontend.

Ví dụ với Spring `WebClient`:

```java
public SlackOAuthResponse exchange(String code, String redirectUri) {
    MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
    form.add("client_id", properties.clientId());
    form.add("client_secret", properties.clientSecret());
    form.add("code", code);
    form.add("redirect_uri", redirectUri);

    SlackOAuthResponse response = webClient.post()
        .uri("https://slack.com/api/oauth.v2.access")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(form))
        .retrieve()
        .bodyToMono(SlackOAuthResponse.class)
        .block(Duration.ofSeconds(8));

    if (response == null || !response.ok()) {
        String error = response == null ? "empty_response" : response.error();
        throw new SlackOAuthException(error);
    }

    return response;
}
```

`SlackOAuthResponse` là DTO nội bộ cần ánh xạ đúng tên JSON của Slack, ví dụ dùng `@JsonProperty("access_token")`, `@JsonProperty("bot_user_id")` và `@JsonProperty("is_enterprise_install")`. Cấu hình `WebClient` phải dùng TLS verification bình thường, timeout hữu hạn và không ghi body chứa credential vào log. `retrieve()` xử lý lỗi HTTP; sau khi nhận body vẫn phải kiểm tra trường `ok`, vì Slack Web API có thể trả JSON biểu thị lỗi nghiệp vụ.

Không retry vô hạn một authorization code sau timeout. Code có thời hạn và được dùng trong bước trao đổi; nếu request có thể đã tới Slack nhưng response bị mất, không biết chắc code còn sử dụng được hay token đã được cấp. Đánh dấu flow ở trạng thái exchange outcome unknown, xử lý theo quy trình đối soát an toàn hoặc yêu cầu người dùng bắt đầu OAuth flow mới. Không ghi code vào log để thử lại thủ công.

## Kiểm tra và diễn giải OAuth response

Response thành công của OAuth v2 có thể chứa các trường như:

| Trường | Mục đích |
| --- | --- |
| `ok` | Kết quả lời gọi OAuth API |
| `access_token` | Bot access token của installation khi được cấp |
| `token_type` | Loại token |
| `scope` | Bot scopes được cấp |
| `bot_user_id` | Bot user ID trong installation |
| `app_id` | Slack app được cài |
| `team` | Team ID/name nếu installation gắn với workspace cụ thể |
| `enterprise` | Enterprise ID/name nếu có Enterprise context |
| `is_enterprise_install` | Cho biết installation thuộc kiểu enterprise install |
| `incoming_webhook` | Thông tin webhook nếu app yêu cầu và Slack cấp |
| `authed_user` | Thông tin user authorization nếu flow yêu cầu user scopes |
| token expiry/refresh fields | Có thể xuất hiện khi token rotation được bật |

Không giả định `team` luôn có giá trị. Với Enterprise Grid hoặc org-wide installation, cần lưu `enterprise_id`, `team_id` nếu có và `is_enterprise_install` theo response thực tế. Không lấy team ID từ tham số `team` trên authorize URL để thay thế dữ liệu Slack trả về.

Kiểm tra:

- `ok` phải là `true`.
- `app_id` phải khớp app mà backend đang quản lý.
- Workspace/enterprise context phải phù hợp với tenant và flow đã bắt đầu.
- Bot token phải có mặt nếu chức năng cần bot API.
- Scope được cấp phải bao gồm quyền cần thiết; lưu tập scope thực tế, không chỉ tập scope đã yêu cầu.
- `incoming_webhook` là tùy chọn; chỉ lưu nếu app cần và response có dữ liệu hợp lệ.
- Nếu token rotation bật, lưu expiry và refresh token theo schema tương ứng.

Việc OAuth thành công không có nghĩa bot tự động là thành viên của mọi channel. Trước khi gửi, vẫn cần xác minh channel ID và quyền truy cập/membership phù hợp.

## Lưu installation an toàn sau khi đổi code

Chỉ lưu installation sau khi token exchange và validation thành công. Một bản ghi có thể chứa:

```text
installation_id
app_id
tenant_id
team_id (nullable khi enterprise install phù hợp)
enterprise_id (nullable)
is_enterprise_install
bot_user_id
bot_access_token_ciphertext
granted_scopes
webhook_url_ciphertext (nếu có)
token_expires_at / refresh_token_ciphertext (nếu rotation bật)
status = ACTIVE
credential_version
installed_at / updated_at
```

Mã hóa token trước khi lưu database bằng KMS hoặc cơ chế encryption at rest có quản lý khóa riêng. Client Secret, bot token, refresh token và webhook URL không được ghi log, trả về browser hoặc đưa vào exception message. Tách quyền đọc installation store theo service role; chỉ sender và OAuth service cần truy cập credential.

Khi callback thành công nhưng lưu database thất bại, không báo kết nối hoàn tất. Ghi nhận lỗi với correlation ID và không ghi token để chẩn đoán. Có thể yêu cầu cài đặt lại hoặc thực hiện flow khôi phục có kiểm soát; không tạo một installation `ACTIVE` thiếu credential.

## Tổ chức lớp OAuth trong Spring Boot

Nên tách trách nhiệm để dễ kiểm thử:

| Thành phần | Trách nhiệm |
| --- | --- |
| `SlackOAuthController` | Khởi tạo redirect và nhận callback |
| `OAuthStateStore` | Lưu state, session binding, tenant, expiry và consume một lần |
| `SlackOAuthClient` | Tạo authorize URL và gọi `oauth.v2.access` |
| `SlackOAuthProperties` | Client ID, Client Secret reference, redirect URI và scopes |
| `SlackInstallationService` | Validate OAuth response, liên kết tenant và lưu installation |
| `SlackInstallationStore` | Đọc/ghi installation và credential đã mã hóa |
| `SlackClientProvider` | Cung cấp `MethodsClient` theo installation/credential version |

Ví dụ properties không chứa giá trị bí mật trực tiếp:

```yaml
slack:
  oauth:
    client-id: ${SLACK_CLIENT_ID}
    client-secret: ${SLACK_CLIENT_SECRET}
    redirect-uri: https://notify.example.com/integrations/slack/oauth/callback
    bot-scopes:
      - chat:write
      - files:write
```

Chỉ yêu cầu `files:write` nếu ứng dụng thật sự upload file. Với các scope khác, thêm theo chức năng cần thiết và quy trình review. Trong code, Client Secret nên được bind từ secret provider và không có getter được serialize ra endpoint quản trị.

## Lỗi OAuth thường gặp

| Lỗi/tình huống | Nguyên nhân có thể có | Hướng xử lý |
| --- | --- | --- |
| `redirect_uri` mismatch | URI không khớp giá trị đã đăng ký hoặc khác giữa authorize và access | So sánh scheme, host, port, path và slash; dùng một property cố định |
| `invalid_client_id` / client authentication failure | Client ID hoặc Client Secret sai, dùng nhầm app | Kiểm tra secret/config theo môi trường; không log credential |
| `invalid_code` hoặc code hết hạn/đã dùng | Callback cũ, code bị trao đổi trước đó hoặc code không thuộc flow | Bắt đầu flow mới; không replay code tùy tiện |
| `access_denied` | Người dùng từ chối cấp quyền | Hiển thị trạng thái hủy; không tạo installation |
| State không tồn tại/hết hạn | Callback không khớp flow, session mất hoặc state TTL quá ngắn | Từ chối callback và cho phép bắt đầu lại |
| State đã được consume | Callback gửi lặp hoặc request replay | Không trao đổi code lần hai; trả trạng thái flow đã xử lý |
| OAuth thành công nhưng thiếu scope | App yêu cầu sai scope hoặc người cài chưa cấp quyền mong muốn | Kiểm tra granted scopes; yêu cầu re-authorize/reinstall nếu cần |
| Không có `team` | Enterprise install hoặc response không có workspace context | Xử lý `enterprise` và `is_enterprise_install` đúng schema |
| Callback lưu installation thất bại | Database hoặc encryption service lỗi | Không báo ACTIVE; ghi lỗi đã làm sạch và phục hồi an toàn |

Không hiển thị raw Slack error hoặc query callback cho người dùng nếu có thể chứa dữ liệu nhạy cảm. Log mã lỗi, flow ID và correlation ID đã làm sạch.

## Bảo vệ callback và tránh rò rỉ authorization code

Authorization code xuất hiện trong query string của callback. Một số access log, reverse proxy, tracing agent hoặc analytics middleware có thể ghi URL đầy đủ. Cấu hình redaction cho query parameters `code` và `state` ở ingress, application logs và tracing.

Các biện pháp bổ sung:

- Chỉ nhận callback qua HTTPS ở production.
- Không đưa `code` hoặc `state` vào trang HTML, analytics, URL redirect khác hay frontend logs.
- Dùng state một lần và gắn với session/tenant đã xác thực.
- Cấu hình cookie session `Secure`, `HttpOnly` và `SameSite` phù hợp với flow.
- Không cho phép redirect sau cài đặt tới URL tùy ý từ query parameter; dùng return path allowlist.
- Giới hạn kích thước và validate callback parameters.
- Không bật CORS rộng cho callback OAuth; đây là endpoint server-side browser redirect.
- Bảo vệ Client Secret và signing secret trong secret manager.

Nếu dùng reverse proxy, đảm bảo proxy chuyển đúng scheme/host nội bộ và ứng dụng vẫn sử dụng redirect URI public đã đăng ký, không tự tạo URI từ header `Host` không tin cậy.

## Kiểm thử OAuth v2 end-to-end

Kiểm thử cả thành công, từ chối và callback bị giả mạo:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Bắt đầu OAuth | State ngẫu nhiên được lưu trước redirect |
| Authorize URL | Có client ID, bot scopes, redirect URI và state được encode đúng |
| Redirect URI sai một ký tự | Test phát hiện cấu hình mismatch trước khi triển khai |
| Callback state hợp lệ | State được consume một lần và gắn đúng session/tenant |
| Callback state sai hoặc hết hạn | Từ chối, không gọi `oauth.v2.access` |
| Callback state đã dùng | Từ chối replay, không trao đổi code lần hai |
| Người dùng từ chối | Flow kết thúc an toàn, không tạo installation |
| Code hợp lệ | Backend POST form tới `oauth.v2.access` và kiểm tra `ok` |
| Slack trả `ok=false` | Không lưu installation ACTIVE |
| OAuth response có team context | Lưu đúng `team_id` và scopes được cấp |
| Enterprise installation | Lưu `enterprise_id` và cờ install theo response; không ép team ID |
| OAuth response có Incoming Webhook | Lưu URL mã hóa và channel metadata nếu chức năng dùng webhook |
| Client Secret bị thiếu | Flow thất bại an toàn, không lộ secret |
| Callback bị gửi hai lần | Chỉ một lần consume state và một lần xử lý code |
| Token exchange timeout | Không retry mù quáng; đánh dấu outcome cần xử lý hoặc yêu cầu flow mới |
| Reverse proxy access log | Không ghi `code`, `state` hoặc token |

Unit test dùng mock `SlackOAuthClient`, state store và installation store. Integration test dùng Slack app/workspace thử nghiệm để xác minh redirect URI, consent screen, callback, scopes và token exchange thực tế. Không dùng Client Secret hoặc token production trong test.

## Nguyên tắc triển khai

- Dùng OAuth v2 authorize endpoint và `oauth.v2.access` cho flow cài Slack app.
- Đăng ký redirect URI chính xác và dùng cùng giá trị ở bước authorize/access.
- Sinh `state` bằng `SecureRandom`, lưu server-side, gắn session/tenant, đặt TTL và consume atomic một lần.
- Xác minh state trước khi xử lý `code`; xử lý `error` khi người dùng từ chối.
- Chỉ trao đổi authorization code ở backend qua POST form; giữ Client Secret ngoài browser.
- Kiểm tra `ok`, app ID, team/enterprise context và scopes thực tế trước khi tạo installation.
- Mã hóa access token, refresh token và webhook URL; không log callback query hoặc credential.
- Xử lý callback lặp, code hết hạn, timeout exchange và database failure như các trạng thái riêng.
- Kiểm thử OAuth với workspace thử nghiệm và redaction ở cả proxy lẫn application logs.

OAuth v2 tạo ra ranh giới tin cậy giữa Slack workspace và ứng dụng Java/Spring. Khi redirect URI được cố định, state được xác minh một lần và authorization code chỉ được đổi ở backend, hệ thống có thể liên kết đúng tenant với installation, lưu credential an toàn và chọn đúng token cho các lần gửi Slack tiếp theo.
