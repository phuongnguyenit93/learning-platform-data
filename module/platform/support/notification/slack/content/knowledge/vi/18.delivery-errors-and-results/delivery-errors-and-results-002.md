# `invalid_auth`, `token_revoked`, `account_inactive` và token không hợp lệ

Khi Slack từ chối một lời gọi Web API vì credential, hệ thống thông báo có thể ngừng gửi hàng loạt dù worker, queue và nội dung message vẫn hoạt động bình thường. Cách khắc phục phụ thuộc vào loại token, trạng thái installation và nguyên nhân xác thực. `invalid_auth`, `token_revoked` và `account_inactive` có ý nghĩa khác nhau; không thể gom tất cả thành một lỗi “token hết hạn” rồi tự động retry hoặc yêu cầu người dùng cài lại app.

Bài học này thuộc chương **Lỗi và kết quả gửi** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là nhận diện credential lỗi, kiểm tra đúng installation, phân biệt token hết hạn với token bị thu hồi, khôi phục an toàn và cập nhật trạng thái delivery để không gửi lặp hoặc làm mất cảnh báo.

Sau bài học, bạn có thể:

- Phân biệt `invalid_auth`, `token_revoked`, `account_inactive`, `token_expired` và `not_authed`.
- Hiểu vì sao `invalid_auth` không luôn có nghĩa token đã bị thu hồi.
- Dùng `auth.test` để kiểm tra token và đối chiếu danh tính workspace/app.
- Phân biệt bot token, user token, app-level token và refresh token.
- Xử lý access token hết hạn khi bật token rotation.
- Theo dõi `tokens_revoked` và `app_uninstalled` để cập nhật installation store.
- Thiết kế trạng thái credential và chính sách ngừng gửi/re-authorize trong Java/Spring.
- Kiểm thử lỗi xác thực mà không để lộ token hoặc vô tình thu hồi installation.

## 1. Vì sao phải phân loại lỗi xác thực?

Một request `chat.postMessage` có thể thất bại vì token bị cắt khi copy, secret của môi trường staging bị dùng nhầm, token thuộc workspace khác, access token đã hết hạn, người cài app bị xóa hoặc app đã bị gỡ khỏi workspace. Các tình huống này có cách khôi phục khác nhau.

Ví dụ:

- Nếu secret bị thiếu ký tự, cần sửa secret store hoặc deploy configuration.
- Nếu token hợp lệ nhưng thuộc workspace khác, cần chọn đúng installation cho recipient.
- Nếu access token có rotation đã hết hạn, cần dùng refresh token hiện hành.
- Nếu token đã bị revoke, refresh token cũ có thể không còn dùng được; cần reauthorize theo loại token và trạng thái installation.
- Nếu workspace hoặc user đã bị xóa, không thể khôi phục chỉ bằng cách gửi lại request.

Retry một token sai không làm token trở nên hợp lệ. Retry vô hạn còn làm tăng log noise, tiêu thụ rate limit và che khuất lỗi cấu hình thực sự. Worker cần dừng delivery theo installation bị lỗi, đánh dấu trạng thái rõ ràng và phát cảnh báo vận hành có kiểm soát.

## 2. Phân biệt các lỗi xác thực thường gặp

Slack Web API trả lỗi trong trường `error` của response. Nhiều method trả HTTP 200 nhưng `ok:false`, vì vậy phải đọc cả `ok` và `error`; chỉ kiểm tra HTTP status là không đủ.

| Error | Ý nghĩa theo Slack | Cách xử lý ban đầu |
|---|---|---|
| `invalid_auth` | Credential không hợp lệ hoặc Slack không thể xác thực request; có thể liên quan tới token hoặc IP bị giới hạn | Kiểm tra token nguồn, loại token, secret, installation và IP allowlist; chưa kết luận phải cài lại app |
| `token_revoked` | Token gắn với user/workspace đã bị xóa hoặc app đã bị gỡ trong trường hợp user token | Đánh dấu authorization tương ứng bị revoke; kiểm tra installation và yêu cầu OAuth lại khi cần |
| `account_inactive` | Bot token thuộc user hoặc workspace đã bị xóa | Chặn credential; đưa installation sang `NEEDS_REVIEW` và xác minh workspace/app lifecycle |
| `token_expired` | Access token đã hết hạn | Nếu bật token rotation, refresh bằng refresh token hiện hành; nếu không, xác minh loại credential và quy trình cấp lại |
| `not_authed` | Request không có authentication token | Kiểm tra header Authorization, cấu hình client và secret injection |
| `not_allowed_token_type` | Loại token không được phép gọi method đó | Dùng đúng bot/user/app-level token theo tài liệu method |
| `missing_scope` | Token hợp lệ nhưng thiếu OAuth scope cần thiết | Bổ sung scope và thực hiện lại quy trình cài đặt/ủy quyền phù hợp |
| `team_access_not_granted` | Token không được cấp quyền truy cập workspace đang yêu cầu | Resolve đúng installation hoặc xin quyền workspace tương ứng |

Slack mô tả `invalid_auth` là lỗi xác thực credential; trên một số method, lỗi này cũng có thể xuất hiện khi request đến từ IP không được phép. `auth.test` là method chẩn đoán hữu ích vì nó kiểm tra authentication và trả về danh tính của token. <https://docs.slack.dev/reference/methods/auth.test/>

Không xem bảng trên là một phép ánh xạ một-một giữa error code và một nguyên nhân duy nhất. Một số lỗi có thể được trả về theo token type, method và trạng thái installation. Hãy lưu error code gốc cùng ngữ cảnh request đã làm sạch để điều tra.

### Incoming Webhook có contract lỗi riêng

Incoming Webhook URL là một private URL gắn với app và channel đã chọn; nó không phải OAuth access token và không gửi `Authorization: Bearer ...`. Vì vậy, `auth.test` không kiểm tra được webhook URL. Khi gửi webhook, hãy đọc cả HTTP status và plain-text response body.

| Webhook response | Ý nghĩa | Hành động |
|---|---|---|
| HTTP 200, body `ok` | Gửi thành công | Đánh dấu delivery `SENT` |
| `invalid_token` | URL/credential webhook hết hạn, sai hoặc thiếu | Kiểm tra secret store và cấp lại webhook qua app installation nếu cần |
| `no_active_hooks` | Webhook đã bị tắt | Dừng gửi qua URL này; cần cấu hình lại webhook |
| `no_service` | Webhook bị tắt, xóa hoặc không hợp lệ | Ngừng retry URL cũ; kiểm tra installation và tạo lại khi được phép |
| `team_disabled` | Workspace không còn hoạt động | Chặn delivery tới workspace đó và xác minh lifecycle |
| `action_prohibited` | Chính sách quản trị chặn việc đăng message | Không retry cho tới khi policy thay đổi |
| `invalid_payload` | JSON/payload không hợp lệ | Sửa payload trước khi gửi lại |
| `channel_not_found` hoặc `channel_is_archived` | Destination không còn dùng được | Sửa route hoặc chọn channel hợp lệ |

Slack có thể trả HTTP 400, 403, 404 hoặc 410 cho webhook failure. Không phân loại webhook `invalid_token` thành Web API `invalid_auth`; chúng thuộc hai contract khác nhau. Slack IP allowlisting cho OAuth token áp dụng Web API và SCIM, không áp dụng Incoming Webhooks. <https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/> <https://docs.slack.dev/concepts/security/>

Ví dụ đọc response với Slack Java SDK:

```java
import com.slack.api.Slack;
import com.slack.api.webhook.Payload;
import com.slack.api.webhook.WebhookResponse;
import java.io.IOException;

public WebhookDeliveryResult sendWebhook(String webhookUrl, String text)
        throws IOException {
    WebhookResponse response = Slack.getInstance().send(
            webhookUrl,
            Payload.builder().text(text).build());

    if (response.getCode() == 200 && "ok".equals(response.getBody())) {
        return WebhookDeliveryResult.sent();
    }

    return WebhookDeliveryResult.failed(
            response.getCode(), response.getBody());
}
```

`WebhookDeliveryResult` là kiểu kết quả domain của ứng dụng. Khi response không thành công, phân loại body/status theo bảng trên; không đưa `webhookUrl` vào exception hoặc log. `IOException` có thể là lỗi kết nối chưa rõ request đã tới Slack hay chưa, nên không mặc định retry POST nếu không biết webhook đã tạo message chưa.

## 3. `invalid_auth`: lỗi xác thực, chưa đủ bằng chứng để kết luận token bị revoke

`invalid_auth` là tín hiệu Slack không thể xác thực request. Các nguyên nhân thường cần kiểm tra:

1. Secret trong environment hoặc secret manager bị thiếu, sai, cắt ngắn hoặc chứa newline/space ngoài ý muốn.
2. Ứng dụng đang dùng token của app khác hoặc token từ môi trường khác.
3. Token thuộc workspace/installation khác với workspace đang gửi.
4. Token không đúng loại cho method đang gọi, ví dụ dùng app-level token để gọi method cần bot token.
5. Token đã bị revoke, bị thay thế hoặc không còn được Slack chấp nhận.
6. Request bị gửi từ IP không nằm trong cấu hình allowlist của app/tổ chức.
7. Header Authorization sai định dạng, chẳng hạn thiếu `Bearer ` hoặc client không gắn header vào request.

Nhận diện token kind từ installation metadata và cách ứng dụng đã cấp credential; không dựa duy nhất vào prefix. Bot token thường có dạng `xoxb-`, user token thường có dạng `xoxp-`, app-level token thường có dạng `xapp-`. Khi bật token rotation, access token có thể có prefix `xoxe.` đứng trước token kind, ví dụ `xoxe.xoxb-...` hoặc `xoxe.xapp-...`. Không hard-code phép kiểm tra `startsWith("xoxb-")` làm nguồn quyết định quyền.

### Quy trình chẩn đoán

Khi nhận `invalid_auth`, thực hiện theo thứ tự:

- Xác định chính xác app ID, installation ID, workspace ID và loại token mà sender đã chọn.
- Kiểm tra secret có tồn tại, đúng secret version và không bị cắt khi inject vào process. Không in giá trị token ra log để so sánh.
- Kiểm tra request có gửi `Authorization: Bearer ...` hay SDK đang dùng token khác với token dự kiến.
- Kiểm tra IP egress thực tế của worker và cấu hình IP allowlist nếu app đang dùng giới hạn này.
- Gọi `auth.test` bằng credential đang được điều tra để kiểm tra authentication và danh tính.
- Nếu token hợp lệ nhưng identity khác installation mong đợi, dừng gửi và sửa mapping; không dùng token đó cho tenant hiện tại.
- Chỉ chuyển sang quy trình refresh hoặc reauthorization khi đã phân loại được trạng thái token.

`invalid_auth` không phải lý do để tự động gọi `auth.revoke`, `apps.uninstall` hoặc xóa installation record. Các thao tác này có thể làm credential hiện có mất hiệu lực và khiến việc khôi phục khó hơn.

## 4. Dùng `auth.test` để xác minh token và installation

Slack `auth.test` kiểm tra authentication và trả về thông tin về danh tính đang được token đại diện. Method này không yêu cầu OAuth scope. Với token hợp lệ, response có thể chứa:

- `team_id`: workspace hiện tại.
- `enterprise_id`: Enterprise organization nếu workspace thuộc org.
- `user_id`: user được đại diện bởi user token hoặc bot user.
- `bot_id`: bot identity nếu token là bot token.
- `url`, `team`, `user`: thông tin định danh bổ sung.

Với token không hợp lệ, response tiêu biểu là:

```json
{
  "ok": false,
  "error": "invalid_auth"
}
```

Ví dụ thành công của bot token:

```json
{
  "ok": true,
  "url": "https://example.slack.com/",
  "team": "Example Workspace",
  "user": "bot",
  "team_id": "T12345678",
  "user_id": "U12345678",
  "bot_id": "B12345678"
}
```

Sau khi `auth.test` trả `ok:true`, đối chiếu `team_id` và `enterprise_id` với installation record. Một token có thể hoàn toàn hợp lệ nhưng thuộc workspace khác; trong hệ thống multi-tenant, đó vẫn là lỗi nghiêm trọng vì có nguy cơ gửi dữ liệu sai tổ chức.

Không gọi `auth.test` trước mọi message. Dùng nó sau OAuth installation, sau khi phát hiện lỗi xác thực, trong health check có tần suất hợp lý hoặc sau khi refresh token. Method có rate limit riêng; kiểm tra quá thường xuyên sẽ tạo thêm traffic mà không cải thiện độ tin cậy.

### Ví dụ kiểm tra bằng Slack Java SDK

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.auth.AuthTestResponse;
import java.io.IOException;
import com.slack.api.methods.SlackApiException;

public class SlackCredentialProbe {
    private final MethodsClient methods;

    public SlackCredentialProbe(MethodsClient methods) {
        this.methods = methods;
    }

    public AuthIdentity verify() throws IOException, SlackApiException {
        AuthTestResponse response = methods.authTest(req -> req.build());

        if (!response.isOk()) {
            throw new SlackCredentialException(response.getError());
        }

        return new AuthIdentity(
                response.getTeamId(),
                response.getEnterpriseId(),
                response.getUserId(),
                response.getBotId());
    }
}

public record AuthIdentity(
        String teamId,
        String enterpriseId,
        String userId,
        String botId) {
}
```

`MethodsClient` phải được tạo bằng token cần kiểm tra. `AuthIdentity` chỉ giữ ID và không giữ lại access token. Khi `response.isOk()` là false, lưu error code và installation reference; không lưu response object nếu object đó có thể chứa request context hoặc credential.

## 5. `token_revoked`: authorization đã bị thu hồi

Slack mô tả `token_revoked` là token gắn với user/workspace đã bị xóa hoặc app đã bị gỡ khi sử dụng user token. Đây là trạng thái khác với `token_expired`.

Những nguyên nhân có thể dẫn tới token bị revoke gồm:

- Người dùng hoặc quản trị viên thu hồi authorization.
- Người dùng gỡ app hoặc gỡ kết nối Sign in with Slack.
- Workspace hoặc user liên quan bị xóa.
- App bị gỡ khỏi workspace và các token thuộc installation bị thu hồi.
- Một token riêng lẻ bị revoke qua `auth.revoke`.

Hành động phù hợp:

1. Xác định token bị ảnh hưởng là bot token hay user token.
2. Tra installation theo app ID, workspace ID và user/bot ID.
3. Đánh dấu credential cụ thể là `REVOKED` và ngừng dùng nó.
4. Nếu installation vẫn tồn tại và token rotation đang bật, kiểm tra token khác/refresh token còn hợp lệ hay không.
5. Nếu authorization không thể khôi phục bằng refresh, yêu cầu user/admin cài đặt hoặc authorize lại.

Không tự tạo token mới bằng cách ghép chuỗi, sao chép token của installation khác hoặc dùng token cache cũ. OAuth là nguồn cấp quyền chính thức; backend phải cập nhật installation từ response OAuth mới.

## 6. `account_inactive`: bot token thuộc account/workspace không còn hoạt động

Slack mô tả `account_inactive` là trường hợp authentication token dùng bot token nhưng user hoặc workspace đã bị xóa. Đây không đơn giản là lỗi mạng hoặc token bị hết hạn.

Ví dụ, một khách hàng xóa workspace đã cài bot. Database của ứng dụng vẫn còn installation record và worker tiếp tục chọn token cũ. Slack trả `account_inactive`. Retry message nhiều lần không thể làm workspace hoạt động trở lại.

Ứng dụng nên:

- Chặn credential bị lỗi ngay và đưa installation sang trạng thái `NEEDS_REVIEW`.
- Xác minh bot user/workspace còn hoạt động hay app đã bị gỡ; chỉ sau khi xác nhận mới đánh dấu installation `INACTIVE` hoặc `REMOVED`.
- Ngừng dispatch các delivery mới qua credential bị lỗi trong lúc xác minh.
- Giữ lại audit record và lịch sử delivery theo chính sách lưu trữ.
- Nếu khách hàng tạo workspace mới, xử lý như một installation mới qua OAuth.
- Không tự gán workspace mới vào installation cũ dựa trên domain hoặc tên công ty.

Nếu `account_inactive` xuất hiện bất ngờ trong khi workspace được cho là đang hoạt động, kiểm tra app ID, bot user ID, workspace ID và token source trước khi đóng installation. Có thể ứng dụng đang dùng nhầm token của một tenant khác.

## 7. Phân biệt `token_expired` và token bị thu hồi

Đây là khác biệt quan trọng khi app bật token rotation:

| Trạng thái | Có thể refresh? | Cách xử lý |
|---|---|---|
| Access token hết hạn (`token_expired`) | Có, nếu refresh token còn hợp lệ | Gọi `oauth.v2.access` với `grant_type=refresh_token` |
| Access token bị revoke | Không mặc định | Kiểm tra refresh token và installation; reauthorize nếu authorization đã mất |
| Refresh token đã dùng hoặc bị revoke | Không thể dùng lại token cũ | Dùng refresh token mới nhất nếu đã lưu; nếu không còn token hợp lệ thì OAuth lại |
| Installation bị uninstall | Không | Cài đặt lại app qua OAuth theo quyền admin/user |
| `invalid_auth` chưa rõ nguyên nhân | Chưa quyết định | Kiểm tra secret, loại token, IP, installation và `auth.test` |
| `account_inactive` | Không khôi phục bằng refresh | Xác minh user/workspace và lifecycle của installation |

Với app không bật token rotation, Slack OAuth access token thường không có thời hạn tự hết hạn. Vì vậy, không tự suy luận mọi lỗi xác thực là do access token hết hạn. Với app bật rotation, access token có thời hạn 12 giờ và cần được refresh trước khi hết hạn. <https://docs.slack.dev/authentication/using-token-rotation/>

## 8. Token rotation: refresh access token đúng cách

Khi token rotation được bật, `oauth.v2.access` nhận `grant_type=refresh_token` cùng `client_id`, `client_secret` và refresh token hiện hành. Response thành công cung cấp access token mới, `expires_in` và refresh token mới.

Luồng refresh:

```text
Access token sắp hết hạn
          |
          v
Acquire lock theo credential ID
          |
          v
Đọc refresh token mới nhất
          |
          v
POST oauth.v2.access
grant_type=refresh_token
          |
          v
Slack trả access + refresh token mới
          |
          v
Persist cả hai token trong một transaction
          |
          v
Release lock / phát credential version mới
```

Refresh token của Slack được thiết kế để dùng một lần. Sau khi sử dụng, refresh token cũ bị thu hồi sau một khoảng grace period. Vì vậy:

- Không chạy hai refresh đồng thời cho cùng credential.
- Không retry cùng refresh token cũ sau khi request refresh có thể đã thành công nhưng response bị mất.
- Persist refresh token mới cùng access token mới trước khi cho worker khác đọc credential.
- Dùng lock hoặc optimistic version để tránh process cũ ghi đè token mới.
- Tính thời hạn theo `expires_in`, không hard-code giả định ngoài response.
- Lưu refresh token như một secret có quyền lực cao, không ghi log.

Nếu refresh request timeout sau khi gửi body, kết quả có thể không rõ: Slack có thể đã dùng refresh token cũ và phát token mới. Không lặp lại mù với refresh token cũ. Cần thiết kế quy trình reconciliation/reauthorization phù hợp và ghi trạng thái `REFRESH_UNKNOWN` nếu không thể xác định token mới.

Ví dụ request dạng form:

```http
POST https://slack.com/api/oauth.v2.access
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID&client_secret=YOUR_CLIENT_SECRET&grant_type=refresh_token&refresh_token=CURRENT_REFRESH_TOKEN
```

Trong ứng dụng thực tế, dùng HTTP client hoặc SDK OAuth để encode form đúng chuẩn; không nối credential trực tiếp vào URL hoặc log request body.

## 9. `auth.revoke` và `apps.uninstall` không có cùng tác dụng

Hai method này là thao tác quản trị credential, không phải công cụ health check.

| Method | Phạm vi | Tác động |
|---|---|---|
| `auth.revoke` | Một access token | Thu hồi token được chỉ định; với bot token, bot user bị deactivate và mất channel memberships |
| `apps.uninstall` | Một app installation trong workspace | Gỡ app và thu hồi tất cả token gắn với installation đó |
| `admin.apps.uninstall` | Một hoặc nhiều workspace hoặc toàn Enterprise org | Quản trị viên gỡ app theo phạm vi chỉ định; thao tác không thể undo bằng API |

Với token rotation, `auth.revoke` có thể thu hồi một token mà không nhất thiết gỡ installation; các token khác và event delivery có thể vẫn còn theo trạng thái installation. Không có token rotation, revoke token cuối cùng thường khiến authorization cần được cấp lại. `apps.uninstall` thu hồi toàn bộ token của installation. <https://docs.slack.dev/reference/methods/auth.revoke/> <https://docs.slack.dev/reference/methods/apps.uninstall/>

Không gọi `auth.revoke` để kiểm tra token. Dùng `auth.test`. Không gọi `apps.uninstall` để “reset” một request gửi lỗi; chỉ thực hiện uninstall khi người dùng hoặc quản trị viên thực sự muốn gỡ app.

## 10. Nhận sự kiện `tokens_revoked` và `app_uninstalled`

Slack Events API có hai app lifecycle event hữu ích:

- `tokens_revoked`: một hoặc nhiều API token của app bị revoke.
- `app_uninstalled`: app đã được gỡ hoàn toàn khỏi workspace.

Payload `tokens_revoked` chứa `team_id`, `api_app_id` và danh sách user IDs trong hai nhóm `oauth` và `bot`. Các phần tử là user ID, không phải chuỗi token. Vì vậy, installation store cần lưu quan hệ giữa token credential, workspace, token kind và user/bot ID để xử lý sự kiện.

Ví dụ payload rút gọn:

```json
{
  "team_id": "T12345678",
  "api_app_id": "A12345678",
  "event": {
    "type": "tokens_revoked",
    "tokens": {
      "oauth": ["U_USER_01"],
      "bot": ["U_BOT_01"]
    }
  },
  "type": "event_callback",
  "event_id": "Ev12345678"
}
```

Khi nhận event:

1. Xác minh nguồn event theo transport đang dùng: request signature nếu nhận HTTP Events API, hoặc envelope/connection hợp lệ nếu dùng Socket Mode.
2. Dedupe bằng `event_id`.
3. Tìm credential theo `api_app_id`, `team_id`, token kind và user/bot ID.
4. Đánh dấu đúng credential bị revoke, không xóa nhầm token khác của installation.
5. Nếu event là `app_uninstalled`, đánh dấu installation inactive và dừng delivery mới.
6. Giữ audit record, cập nhật credential cache và phát cảnh báo vận hành.

Slack không bảo đảm thứ tự `tokens_revoked` và `app_uninstalled`; có thể nhận `tokens_revoked` sau `app_uninstalled`. Handler phải idempotent và không được chuyển installation đã `UNINSTALLED` trở lại `ACTIVE` chỉ vì một event đến muộn. <https://docs.slack.dev/reference/events/tokens_revoked/> <https://docs.slack.dev/reference/events/app_uninstalled/>

## 11. Mô hình trạng thái credential trong ứng dụng

Nên tách trạng thái credential khỏi trạng thái delivery. Một lỗi token không có nghĩa toàn bộ notification event bị xóa; nó có nghĩa sender chưa có credential hợp lệ để tiếp tục gửi qua installation đó.

Ví dụ trạng thái:

| Credential state | Ý nghĩa | Sender behavior |
|---|---|---|
| `ACTIVE` | Token đã được xác thực và chưa hết hạn | Cho phép gửi nếu scope/route hợp lệ |
| `EXPIRING` | Access token sắp hết hạn | Refresh trước khi gửi hoặc theo lịch |
| `REFRESHING` | Một tiến trình đang refresh | Chờ/đọc credential version mới, không refresh song song |
| `REFRESH_UNKNOWN` | Refresh request đã gửi nhưng chưa rõ kết quả | Dừng refresh trùng; reconciliation hoặc reauthorization |
| `REAUTH_REQUIRED` | Không còn credential có thể refresh | Tạm dừng gửi và yêu cầu OAuth lại |
| `REVOKED` | Token cụ thể đã bị thu hồi | Không dùng token đó nữa |
| `INACTIVE` | User/workspace hoặc installation không còn hoạt động | Dừng delivery tới installation |
| `AUTH_DIAGNOSTIC_REQUIRED` | Slack trả `invalid_auth`, nguyên nhân chưa được xác định | Tạm dừng token này và kiểm tra secret, IP, token kind, `auth.test` |
| `CONFIG_ERROR` | Token sai loại, secret thiếu hoặc identity mismatch | Dừng và sửa cấu hình/mapping |

Một schema tham khảo:

```sql
CREATE TABLE slack_credential (
    id                      UUID PRIMARY KEY,
    installation_id         UUID NOT NULL,
    token_kind              VARCHAR(16) NOT NULL,
    subject_user_id         VARCHAR(32),
    access_token_ciphertext TEXT NOT NULL,
    refresh_token_ciphertext TEXT,
    expires_at               TIMESTAMPTZ,
    status                   VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    version                  BIGINT NOT NULL DEFAULT 0,
    last_auth_test_at        TIMESTAMPTZ,
    last_error_code          VARCHAR(64),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_slack_token_kind
        CHECK (token_kind IN ('BOT', 'USER', 'APP_LEVEL'))
);
```

Schema chỉ minh họa; token phải được mã hóa bằng KMS/secret manager và không được lưu plaintext trong database. `subject_user_id` giúp map `tokens_revoked` event tới đúng user token hoặc bot identity. Với org-level installation, khóa installation cần hỗ trợ enterprise context; không giả định workspace ID luôn có giá trị.

## 12. Phân loại lỗi trong Java trước khi quyết định retry

Không nên để mỗi sender tự diễn giải error string. Tạo một classifier tập trung để chuyển Slack error thành hành động của domain.

```java
public enum CredentialFailure {
    MISSING_CREDENTIAL,
    INVALID_OR_MISCONFIGURED,
    REVOKED,
    ACCOUNT_INACTIVE,
    EXPIRED,
    TOKEN_TYPE_MISMATCH,
    MISSING_SCOPE,
    UNKNOWN
}

public final class SlackCredentialErrorClassifier {
    private SlackCredentialErrorClassifier() {}

    public static CredentialFailure classify(String error) {
        if (error == null) return CredentialFailure.UNKNOWN;

        return switch (error) {
            case "not_authed" -> CredentialFailure.MISSING_CREDENTIAL;
            case "invalid_auth" -> CredentialFailure.INVALID_OR_MISCONFIGURED;
            case "token_revoked" -> CredentialFailure.REVOKED;
            case "account_inactive" -> CredentialFailure.ACCOUNT_INACTIVE;
            case "token_expired" -> CredentialFailure.EXPIRED;
            case "not_allowed_token_type" -> CredentialFailure.TOKEN_TYPE_MISMATCH;
            case "missing_scope" -> CredentialFailure.MISSING_SCOPE;
            default -> CredentialFailure.UNKNOWN;
        };
    }
}
```

`EXPIRED` chỉ dẫn đến refresh khi credential record xác nhận app đang bật token rotation và có refresh token hiện hành. Nếu app không bật rotation, cần điều tra loại credential và installation thay vì giả định refresh token tồn tại. Không dựa riêng vào error string để quyết định gọi OAuth refresh.

## 13. Spring service xử lý credential failure

Service có thể chuyển lỗi thành trạng thái credential và quyết định sender có được tiếp tục không. Không retry message khi token đang `REVOKED`, `INACTIVE` hoặc `CONFIG_ERROR`.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SlackCredentialFailureService {
    private final SlackCredentialRepository credentials;
    private final InstallationRepository installations;

    public SlackCredentialFailureService(
            SlackCredentialRepository credentials,
            InstallationRepository installations) {
        this.credentials = credentials;
        this.installations = installations;
    }

    @Transactional
    public void recordFailure(
            String credentialId,
            String errorCode,
            CredentialFailure failure) {

        SlackCredential credential = credentials.findByIdForUpdate(credentialId)
                .orElseThrow();
        credential.recordError(errorCode);

        switch (failure) {
            case REVOKED -> credential.markRevoked();
            case ACCOUNT_INACTIVE -> {
                credential.markInactive();
                installations.markNeedsReview(credential.installationId());
            }
            case EXPIRED -> credential.markExpired();
            case INVALID_OR_MISCONFIGURED -> credential.markAuthDiagnosticRequired();
            case TOKEN_TYPE_MISMATCH, MISSING_CREDENTIAL ->
                    credential.markConfigurationError();
            case MISSING_SCOPE -> credential.markPermissionError();
            case UNKNOWN -> credential.markNeedsInvestigation();
        }
    }
}
```

Đây là code domain minh họa; tên repository/entity cần khớp dự án. `invalid_auth` được ghi `AUTH_DIAGNOSTIC_REQUIRED` để kiểm tra `auth.test`, IP allowlist và installation mapping trước khi kết luận là cấu hình sai. Với `account_inactive`, credential bị chặn ngay; installation được đưa sang `NEEDS_REVIEW` để xác minh bot user/workspace và app lifecycle trước khi đánh dấu inactive vĩnh viễn. Một user token bị revoke không nhất thiết có nghĩa bot installation đã bị gỡ.

## 14. Không để credential lỗi làm mất notification

Khi sender không thể gửi do credential lỗi, notification delivery nên được giữ lại theo policy. Có thể sử dụng trạng thái delivery:

| Delivery state | Ý nghĩa |
|---|---|
| `PENDING` | Chưa gửi |
| `SENDING` | Đang được worker xử lý |
| `RETRY` | Lỗi tạm thời có thể retry theo lịch |
| `BLOCKED_CREDENTIAL` | Chờ token được khôi phục hoặc reauthorize |
| `SENT` | Slack xác nhận gửi thành công |
| `DEAD` | Lỗi vĩnh viễn hoặc hết retry budget |

Ví dụ, khi một installation trả `invalid_auth`, delivery chuyển sang `BLOCKED_CREDENTIAL`, credential chuyển sang `AUTH_DIAGNOSTIC_REQUIRED`, còn các installation khác vẫn tiếp tục gửi. Sau khi OAuth hoàn tất và credential mới được xác minh, worker có thể đưa delivery còn hạn trở lại `PENDING`/`RETRY` theo thứ tự và budget. Không replay mọi message cũ vô thời hạn; áp dụng TTL, mức độ ưu tiên và chính sách dedupe để tránh một đợt thông báo dồn dập sau khi kết nối phục hồi.

Với cảnh báo khẩn cấp, có thể cần fallback channel hoặc phương thức liên lạc khác. Fallback phải được cấu hình rõ, kiểm tra recipient và audit; không tự gửi cùng payload nhạy cảm tới một channel ngẫu nhiên khi token lỗi.

## 15. Kiểm tra token đúng installation trong hệ thống multi-workspace

Trong ứng dụng nhiều workspace, lỗi thường xuất hiện khi token được lấy từ cache theo app ID hoặc tenant slug thay vì installation key chính xác.

Trước khi gửi:

1. Resolve recipient thành workspace/enterprise context đã xác minh.
2. Chọn installation có `app_id` và workspace/enterprise ID khớp.
3. Chọn đúng token kind cho method.
4. Kiểm tra credential status là `ACTIVE` và token chưa hết hạn.
5. Nếu dùng token rotation, kiểm tra thời điểm refresh và lấy credential version mới nhất.
6. Đảm bảo scope cần thiết đã được cấp.
7. Sau `auth.test`, đối chiếu `team_id`, `enterprise_id` và bot/user identity với installation record.

Không dùng token của workspace A để gửi vào channel ID của workspace B. Slack có thể trả lỗi auth, access hoặc channel tùy method; nhưng dù request có được chấp nhận, việc chọn sai tenant vẫn là lỗi bảo mật của ứng dụng.

## 16. Bảo vệ token và xử lý sự cố rò rỉ

Token Slack là bearer credential. Bất kỳ ai có token có thể gọi các method trong phạm vi scopes và quyền của token. Cần bảo vệ access token, refresh token, app-level token, Incoming Webhook URL và OAuth client secret.

Quy tắc vận hành:

- Lưu token trong secret manager hoặc database mã hóa; phân quyền đọc theo service/installation.
- Truyền token qua `Authorization: Bearer ...` khi gọi Web API.
- Không ghi token hoặc toàn bộ Authorization header vào log, trace, exception hay crash dump.
- Redact webhook URL và refresh token trong error report.
- Không đưa token vào Block Kit value, `private_metadata`, URL hoặc notification text.
- Giới hạn ai có thể xem installation record và thực hiện reauthorization.
- Audit thao tác refresh, revoke, OAuth callback và thay đổi credential state.

Nếu token bị lộ:

1. Xác định token kind, installation và scopes bị ảnh hưởng.
2. Dừng sử dụng token trong ứng dụng và xóa khỏi secret cache.
3. Thu hồi đúng token hoặc gỡ installation theo quy trình được phê duyệt; hiểu rõ phạm vi tác động trước khi dùng `auth.revoke` hoặc `apps.uninstall`.
4. Cấp credential mới qua OAuth/rotation theo trạng thái installation.
5. Cập nhật secret store, invalidate cache và xác minh bằng `auth.test`.
6. Kiểm tra log, CI artifacts, crash dump và nơi token có thể đã bị sao chép; xóa hoặc hạn chế truy cập theo quy trình incident response.

Không chỉ xóa token khỏi file cấu hình rồi cho rằng credential cũ đã bị vô hiệu hóa. Nếu token đã lộ, phải xử lý việc revoke/rotate ở Slack và cập nhật mọi bản sao trong hệ thống.

## 17. Kiểm thử lỗi credential

Test nên bao phủ cả error classifier, auth probe, installation mapping, token rotation và delivery state.

| Tình huống | Kết quả mong đợi |
|---|---|
| Token thiếu/blank | `not_authed` hoặc local configuration error; không gửi request lặp |
| Token bị cắt hoặc sai secret | `invalid_auth`; mở diagnostic, không auto uninstall |
| Token hợp lệ nhưng IP bị chặn | `invalid_auth`; kiểm tra egress/allowlist |
| `auth.test` trả `ok:true` và đúng team/bot | Credential hợp lệ |
| `auth.test` trả `ok:true` nhưng team ID khác | Installation mismatch; chặn gửi |
| `auth.test` trả `invalid_auth` | Credential không được xác thực; điều tra secret/revoke/IP |
| `token_revoked` cho user token | Đánh dấu user authorization bị revoke |
| `account_inactive` cho bot token | Chặn credential và đưa installation sang `NEEDS_REVIEW` để xác minh |
| `token_expired` với refresh token còn hợp lệ | Refresh một lần và lưu cặp token mới |
| Refresh token cũ được dùng lần hai | Không lặp vô hạn; dùng token mới nhất hoặc yêu cầu OAuth lại |
| Refresh timeout sau khi gửi | `REFRESH_UNKNOWN`; không replay mù refresh token cũ |
| Incoming Webhook trả `invalid_token` | Chặn URL credential đó và cấp lại webhook nếu installation còn hợp lệ |
| Incoming Webhook trả `no_active_hooks` hoặc `no_service` | Dừng retry URL cũ; kiểm tra webhook configuration/installation |
| `missing_scope` | Permission error; không đánh dấu token invalid |
| `tokens_revoked` event trùng | Idempotent; credential không bị xử lý nhiều lần |
| `app_uninstalled` đến trước `tokens_revoked` | Installation vẫn inactive sau event đến muộn |
| Một workspace token lỗi | Delivery của workspace khác vẫn hoạt động |
| Token bị lộ trong log test | Test thất bại vì secret không được redact |

Unit test có thể mock `MethodsClient.authTest` và response lỗi. Integration test nên dùng database thật để kiểm tra cập nhật credential version, refresh lock và transaction. Không gọi `auth.revoke` hoặc `apps.uninstall` trên workspace production để kiểm thử.

## 18. Ví dụ JUnit cho error classifier

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class SlackCredentialErrorClassifierTest {
    @ParameterizedTest
    @CsvSource({
        "not_authed, MISSING_CREDENTIAL",
        "invalid_auth, INVALID_OR_MISCONFIGURED",
        "token_revoked, REVOKED",
        "account_inactive, ACCOUNT_INACTIVE",
        "token_expired, EXPIRED",
        "not_allowed_token_type, TOKEN_TYPE_MISMATCH",
        "missing_scope, MISSING_SCOPE"
    })
    void mapsSlackErrorsToCredentialActions(
            String error, CredentialFailure expected) {
        assertEquals(expected,
                SlackCredentialErrorClassifier.classify(error));
    }
}
```

Thêm test riêng xác minh `invalid_auth` không gọi refresh hoặc uninstall tự động. Test cho `token_expired` cần xác minh refresh chỉ được gọi khi token rotation đang bật và refresh token hiện hành tồn tại.

## 19. Runbook ngắn khi notification sender nhận lỗi xác thực

```text
Slack API response
       |
       v
Đọc HTTP status + body.error
       |
       +---- token_expired ----> Rotation bật và có refresh token?
       |                           | yes -> refresh một lần, persist token mới
       |                           | no  -> reauthorization / investigate
       |
       +---- token_revoked ----> Mark credential revoked; kiểm tra OAuth lại
       |
       +---- account_inactive -> Block credential; verify bot account/workspace lifecycle
       |
       +---- invalid_auth -----> auth.test + secret + token type + IP + tenant
       |
       +---- not_authed -------> Kiểm tra Authorization header/config injection
       |
       +---- missing_scope ---> Kiểm tra scope và quy trình cài lại app
       |
       v
Update credential state + delivery state
       |
       v
Alert operator / request reauthorization
```

Runbook phải lưu `app_id`, installation ID, workspace/enterprise ID, token kind, method, error code, request correlation ID và thời điểm. Không ghi token, refresh token hoặc header Authorization.

## 20. Những sai lầm thường gặp

**Coi mọi `invalid_auth` là token bị revoke.** Lỗi có thể do secret sai, token type, workspace mismatch hoặc IP allowlist. Chẩn đoán trước khi reauthorize.

**Coi `token_revoked` giống `token_expired`.** Token đã revoke không tự hồi phục bằng retry. Phân biệt refreshable expiry với authorization đã bị thu hồi.

**Bỏ qua `account_inactive`.** Bot token thuộc account/workspace bị xóa không thể dùng lại chỉ bằng cách refresh.

**Chỉ kiểm tra HTTP status.** Web API có thể trả HTTP 200 với `ok:false`; luôn đọc trường `error`.

**Không kiểm tra identity sau `auth.test`.** Token hợp lệ nhưng thuộc workspace khác vẫn có thể gửi sai tenant.

**Refresh token cũ nhiều lần.** Refresh token rotation là one-time; lưu token mới và ngăn refresh đồng thời.

**Dùng `auth.revoke` để test.** Method này thay đổi trạng thái credential thật. Dùng `auth.test` cho chẩn đoán.

**Gỡ app khi một user token lỗi.** `apps.uninstall` thu hồi toàn bộ token của installation; xác định phạm vi trước khi thao tác.

**Xóa installation record ngay khi nhận event đầu tiên.** Giữ audit record và xử lý event idempotent; `tokens_revoked` và `app_uninstalled` có thể đến không theo thứ tự.

**Retry delivery vô hạn khi credential bị lỗi.** Đưa delivery sang `BLOCKED_CREDENTIAL`, giới hạn tuổi và chỉ resume sau khi credential được xác minh.

## Tài liệu tham khảo

- [Slack: `auth.test`](https://docs.slack.dev/reference/methods/auth.test/)
- [Slack: `auth.revoke`](https://docs.slack.dev/reference/methods/auth.revoke/)
- [Slack: `apps.uninstall`](https://docs.slack.dev/reference/methods/apps.uninstall/)
- [Slack: `tokens_revoked` event](https://docs.slack.dev/reference/events/tokens_revoked/)
- [Slack: `app_uninstalled` event](https://docs.slack.dev/reference/events/app_uninstalled/)
- [Slack: Sending messages using Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack Java SDK: Incoming Webhooks](https://docs.slack.dev/tools/java-slack-sdk/guides/incoming-webhooks/)
- [Slack: Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
- [Slack Java SDK: App distribution and installation store](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)

## Kết luận

`invalid_auth` yêu cầu chẩn đoán credential và môi trường; `token_revoked` cho biết authorization đã bị thu hồi; `account_inactive` cho biết bot token gắn với user hoặc workspace không còn hoạt động. `token_expired` chỉ nên dẫn tới refresh khi app đang dùng token rotation và còn refresh token hợp lệ. Dùng `auth.test` để xác minh token cùng installation identity, theo dõi `tokens_revoked` và `app_uninstalled` để đồng bộ trạng thái, đồng thời giữ delivery ở trạng thái chờ khi credential cần khôi phục. Phân loại đúng lỗi giúp sender dừng retry vô ích, tránh gỡ app ngoài ý muốn và tiếp tục gửi an toàn sau khi quyền được cấp lại.
