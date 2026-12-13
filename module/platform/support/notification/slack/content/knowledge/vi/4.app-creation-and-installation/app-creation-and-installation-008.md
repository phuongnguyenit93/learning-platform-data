# Cài đặt lại hoặc cấp lại quyền khi thay đổi scopes

Trong hệ thống `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring gọi Slack Incoming Webhooks, Slack Web API và Slack SDK để gửi cảnh báo tới channel hoặc thread. Mỗi cách tích hợp cần những quyền OAuth phù hợp. Khi thêm, bớt hoặc thay đổi scopes, cấu hình trong trang quản lý ứng dụng mới chỉ mô tả quyền ứng dụng muốn có; workspace đã cài đặt ứng dụng vẫn cần cấp lại quyền để thay đổi đó có hiệu lực.

Quy trình cài đặt lại (reinstall) thực hiện việc xin chấp thuận các quyền mới cho một workspace. Sau khi hoàn tất, backend cần cập nhật thông tin cài đặt và credential được Slack trả về, kiểm tra lại các thao tác API cần dùng rồi mới đưa thay đổi vào vận hành.

## 1. Scope là gì và vì sao phải cài đặt lại?

OAuth scope là tên quyền mà ứng dụng yêu cầu Slack cấp. Scope xác định loại hành động hoặc dữ liệu mà token được phép truy cập. Ví dụ, bot token có scope `chat:write` để đăng thông điệp bằng bot; scope `incoming-webhook` phục vụ việc cấp cấu hình Incoming Webhook.

Có hai nhóm scope chính cần phân biệt trong trang **OAuth & Permissions**:

| Nhóm scope | Token tương ứng | Cách sử dụng |
| --- | --- | --- |
| Bot Token Scopes | Bot token, thường bắt đầu bằng `xoxb-` | Backend thực hiện hành động dưới danh tính bot của ứng dụng, ví dụ đăng thông điệp vào channel |
| User Token Scopes | User token, thường bắt đầu bằng `xoxp-` | Hành động dưới danh tính người dùng đã cấp quyền, khi nghiệp vụ thực sự cần quyền của người dùng |

Hai nhóm scope không thể thay thế lẫn nhau. Nếu backend đang gọi API bằng bot token, thêm một scope vào phần User Token Scopes không tự cấp quyền đó cho bot. Hãy xác định token nào đang được sử dụng trong từng luồng trước khi thay đổi cấu hình.

Slack yêu cầu ứng dụng được cài đặt hoặc cấp quyền lại trong workspace để áp dụng thay đổi về scopes. Nếu chỉ sửa danh sách scope trên trang cấu hình mà không hoàn tất bước cài đặt lại, token hiện có có thể vẫn thiếu quyền mới. Kết quả thường là API trả lỗi như `missing_scope` khi backend gọi phương thức cần quyền đó.

## 2. Xác định scope cần thay đổi

Trước khi cài đặt lại, lập danh sách thao tác nghiệp vụ và ánh xạ tới token, scope tương ứng. Một số ví dụ thường gặp:

| Nhu cầu | Scope thường dùng | Ghi chú |
| --- | --- | --- |
| Đăng thông điệp bằng bot qua `chat.postMessage` | `chat:write` (Bot Token Scope) | Bot phải có quyền truy cập channel đích |
| Đăng vào public channel mà bot chưa tham gia | `chat:write.public` (Bot Token Scope) cùng quyền đăng phù hợp | Chỉ áp dụng cho public channel; không cấp quyền truy cập private channel |
| Cấp Incoming Webhook | `incoming-webhook` | Quy trình cài đặt cho phép chọn channel gắn với webhook |
| Đăng phản hồi ephemeral bằng bot | `chat:write` (Bot Token Scope) | Người dùng đích phải thuộc channel và đáp ứng điều kiện của API |

Danh sách scope cụ thể phụ thuộc API, loại token và cấu hình ứng dụng. Đối chiếu tài liệu của phương thức Slack đang gọi trước khi thêm quyền. Không thêm scope rộng chỉ để xử lý một lỗi chưa được xác định.

Ví dụ, nếu `chat.postMessage` trả `missing_scope`, hãy kiểm tra request được ký bằng bot token hay user token, xác định scope cần thiết cho phương thức, rồi thêm scope vào đúng nhóm. Nếu API trả `not_in_channel`, nguyên nhân có thể là bot chưa tham gia channel; thêm scope không nhất thiết giải quyết được lỗi này. Với private channel, bot cần được mời vào channel bởi thành viên có quyền phù hợp.

## 3. Quy trình cài đặt lại ứng dụng trong Slack

Thực hiện trên workspace thử nghiệm trước, sau đó áp dụng cho từng workspace production theo quy trình quản trị của tổ chức.

### Bước 1: Mở cấu hình ứng dụng

1. Đăng nhập Slack bằng tài khoản có quyền quản lý hoặc cài đặt ứng dụng trong workspace.
2. Mở trang quản lý ứng dụng tại Slack API và chọn đúng ứng dụng của hệ thống thông báo.
3. Vào **OAuth & Permissions** để xem các Bot Token Scopes và User Token Scopes hiện có.
4. Đối chiếu danh sách scope với thao tác backend thực hiện và ghi lại thay đổi cần áp dụng.

Nếu workspace thuộc tổ chức có chính sách phê duyệt ứng dụng, người dùng thông thường có thể không được phép tự cài đặt lại. Khi đó cần gửi yêu cầu qua quy trình quản trị ứng dụng nội bộ để quản trị viên xem xét và phê duyệt.

### Bước 2: Cập nhật scopes

1. Thêm scope mới vào đúng nhóm token sẽ sử dụng.
2. Xóa scope không còn cần thiết nếu việc thu hẹp quyền nằm trong phạm vi thay đổi.
3. Kiểm tra lại toàn bộ danh sách để tránh cấp quyền trùng hoặc quá rộng.
4. Lưu cấu hình và ghi lại lý do nghiệp vụ của từng scope.

Nếu bật Incoming Webhooks hoặc thay đổi cấu hình webhook, kiểm tra mục **Incoming Webhooks** trong cấu hình ứng dụng. Với quy trình OAuth, scope `incoming-webhook` cho phép yêu cầu cấp webhook và người cài đặt chọn channel đích. Sau khi cấp, lưu URL webhook và channel đi kèm vào kho bí mật cùng metadata của workspace.

### Bước 3: Cài đặt lại vào workspace

1. Trên trang **OAuth & Permissions**, chọn **Reinstall to Workspace** hoặc nút cài đặt/cấp quyền lại tương ứng mà Slack hiển thị.
2. Slack mở trang xin quyền. Đọc danh sách quyền ứng dụng yêu cầu và xác nhận bằng tài khoản có quyền cài đặt.
3. Nếu quy trình yêu cầu chọn channel cho Incoming Webhook, chọn đúng channel vận hành.
4. Chờ Slack hoàn tất và chuyển hướng về ứng dụng hoặc trang xác nhận.

Tên nút có thể thay đổi theo trạng thái cài đặt và giao diện Slack. Điều quan trọng là hoàn tất luồng OAuth cấp quyền cho workspace; chỉ nhấn lưu cấu hình scope chưa đủ.

### Bước 4: Cập nhật thông tin cài đặt trong backend

Với OAuth v2, Slack chuyển người dùng về Redirect URL đã đăng ký kèm authorization code và `state`. Backend cần xác minh `state` khớp phiên cài đặt đã khởi tạo, sau đó đổi code lấy thông tin cài đặt qua `oauth.v2.access`. Phản hồi có thể chứa bot `access_token`, danh sách `scope`, thông tin `team` và dữ liệu `incoming_webhook` nếu ứng dụng yêu cầu quyền webhook.

Khi xử lý kết quả OAuth:

- Xác minh trường `ok` của response trước khi cập nhật cài đặt.
- Liên kết token và scope với đúng workspace/team ID; không lưu một bot token dùng chung cho mọi workspace nếu ứng dụng hỗ trợ nhiều workspace.
- Cập nhật bot token trong secret manager nếu Slack trả về giá trị mới. Đồng thời lưu metadata scope thực tế đã cấp để vận hành và kiểm tra.
- Nếu response có `incoming_webhook`, lưu URL, channel ID và tên channel tương ứng như một credential riêng.
- Chỉ ghi trạng thái cài đặt thành công sau khi token và metadata đã được lưu an toàn.

Không giả định token cũ luôn còn hiệu lực hoặc luôn được giữ nguyên sau khi cài đặt lại. Hãy xem response OAuth mới là dữ liệu có thẩm quyền cho lần cài đặt đó và cập nhật kho bí mật theo kết quả thực tế. Nếu hệ thống có nhiều workspace, cần thực hiện lại quy trình cho từng installation cần thay đổi scope.

## 4. Xử lý OAuth callback trong ứng dụng Java/Spring

Callback là phần backend hoàn tất việc cấp quyền. Một luồng triển khai điển hình gồm:

1. Tạo URL OAuth với `client_id`, redirect URL, scope cần thiết và `state` ngẫu nhiên, khó đoán.
2. Lưu `state` gắn với phiên cài đặt và thời hạn ngắn; không dùng một giá trị cố định cho mọi yêu cầu.
3. Nhận `code` và `state` tại Redirect URL. So sánh state với giá trị đã lưu, kiểm tra hết hạn và từ chối callback không hợp lệ.
4. Gọi `oauth.v2.access` từ backend bằng client ID, client secret, code và redirect URL tương ứng.
5. Kiểm tra response, lưu token và metadata theo team ID, sau đó chuyển người quản trị tới trang xác nhận.

Ví dụ dưới đây minh họa phần trao đổi code bằng Spring `WebClient`. DTO và cách lưu secret cần được điều chỉnh theo kiến trúc ứng dụng:

```java
MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("client_id", slackClientId);
form.add("client_secret", slackClientSecret);
form.add("code", authorizationCode);
form.add("redirect_uri", slackRedirectUri);

JsonNode oauthResult = webClient.post()
    .uri("https://slack.com/api/oauth.v2.access")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(form))
    .retrieve()
    .bodyToMono(JsonNode.class)
    .block();

if (oauthResult == null || !oauthResult.path("ok").asBoolean(false)) {
    throw new IllegalStateException("Slack OAuth installation failed");
}

String teamId = oauthResult.path("team").path("id").asText();
String botToken = oauthResult.path("access_token").asText();
String grantedScopes = oauthResult.path("scope").asText();

secretStore.put("slack/" + teamId + "/bot-token", botToken);
installationRepository.updateScopes(teamId, grantedScopes);
```

Đoạn code là khung minh họa: cần bổ sung xử lý lỗi mạng, timeout, kiểm tra trường bắt buộc, giao dịch cập nhật metadata và cơ chế lưu secret an toàn. Không ghi `client_secret`, authorization code hoặc access token vào log. Trong ứng dụng reactive, tránh gọi `.block()` trên event loop; chuyển phần xử lý thành chuỗi reactive hoặc thực hiện trong worker phù hợp.

`state` chống CSRF trong luồng cài đặt. Redirect URL phải khớp cấu hình của Slack. Nếu ứng dụng dùng PKCE theo cấu hình OAuth hỗ trợ, backend cần giữ và gửi `code_verifier` tương ứng khi đổi code.

## 5. Đồng bộ token và triển khai thay đổi an toàn

Sau khi Slack cấp quyền, ứng dụng cần bảo đảm các instance đang chạy sử dụng đúng credential mới. Một số thực hành nên áp dụng:

- Lưu token theo `team_id` hoặc khóa installation tương ứng, cùng bot user ID, danh sách scope, thời điểm cài đặt và trạng thái hoạt động.
- Đặt token trong secret manager; cơ sở dữ liệu nghiệp vụ chỉ lưu tham chiếu secret và metadata không nhạy cảm.
- Cập nhật secret theo cách nguyên tử hoặc có phiên bản để các instance không đọc một giá trị đang ghi dở.
- Nếu token được cache trong bộ nhớ, phát tín hiệu reload hoặc khởi động lại thành phần cần thiết sau khi cập nhật secret.
- Không xóa credential cũ trước khi xác minh credential mới đã được lưu và ứng dụng có thể sử dụng. Có quy trình rollback nếu việc cài đặt hoặc cập nhật secret thất bại.
- Với nhiều workspace, theo dõi kết quả riêng cho từng installation; không đánh dấu toàn bộ hệ thống đã nâng quyền chỉ vì một workspace cài đặt thành công.

Khi thu hẹp scopes, hãy kiểm tra các luồng cũ không còn gọi API cần quyền đã bỏ. Sau khi cấp quyền lại, quyền thực tế phải khớp nhu cầu tối thiểu của ứng dụng. Nếu tổ chức yêu cầu phê duyệt, trạng thái chờ duyệt cần được biểu diễn riêng, không xem là đã cài đặt thành công.

## 6. Kiểm tra quyền sau khi cài đặt lại

Không kết thúc quy trình ngay khi Slack chuyển hướng về ứng dụng. Thực hiện kiểm tra bằng đúng token và workspace sẽ chạy production.

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Đối chiếu team ID và bot user ID | Token được liên kết đúng workspace và bot |
| Đọc danh sách scope từ kết quả OAuth | Có các scope cần thiết cho các luồng backend |
| Gọi `auth.test` bằng bot token | Token hợp lệ và nhận diện đúng workspace/bot |
| Gửi thông điệp thử bằng `chat.postMessage` tới channel thử nghiệm | API trả thành công; lưu được `channel` và `ts` |
| Gửi vào channel mà bot chưa tham gia | Ứng dụng xử lý `not_in_channel` hoặc quyền tương ứng; mời bot vào channel nếu đó là đích hợp lệ |
| Gửi qua Incoming Webhook | URL hợp lệ, thông điệp tới đúng channel đã chọn |
| Gửi thông điệp ephemeral nếu có sử dụng | API thành công với user là thành viên của channel |
| Kiểm tra log và secret store | Không lộ token, client secret hoặc webhook URL |

`auth.test` xác nhận token có thể xác thực và trả thông tin danh tính; nó không tự chứng minh mọi scope cần thiết đều được cấp. Hãy kiểm thử từng API mà ứng dụng thực sự sử dụng. Với workspace production, có thể kiểm tra trước bằng một thông điệp thử được đánh dấu rõ ràng và channel dành riêng cho kiểm thử.

## 7. Các lỗi thường gặp khi cấp lại quyền

| Lỗi hoặc triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `missing_scope` | Thiếu scope hoặc thêm vào sai nhóm token | Xác định token trong request, thêm scope đúng nhóm và cài đặt lại workspace |
| `not_in_channel` | Bot chưa tham gia channel đích | Mời bot vào channel; kiểm tra quyền channel và quy tắc định tuyến |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ, bị thu hồi hoặc backend vẫn dùng credential cũ | Kiểm tra installation, cập nhật secret từ OAuth response và reload token |
| OAuth callback báo state không hợp lệ | State sai, hết hạn hoặc không gắn với phiên cài đặt | Từ chối callback; khởi tạo lại luồng OAuth với state mới |
| OAuth trả lỗi quyền truy cập hoặc yêu cầu phê duyệt | Chính sách workspace/organization giới hạn việc cài app | Chuyển yêu cầu tới quản trị viên và chờ phê duyệt |
| Webhook không gửi được sau cài đặt lại | URL cũ không còn đúng, cấu hình webhook chưa được cấp hoặc channel đã thay đổi | Kiểm tra `incoming_webhook` trong kết quả cài đặt, cập nhật secret và channel mapping |
| Một workspace hoạt động, workspace khác báo thiếu quyền | Chỉ một installation đã được cấp scope mới | Cài đặt lại từng workspace cần thay đổi và lưu credential riêng theo team ID |

Không retry vô hạn các lỗi cấu hình như thiếu scope hoặc token bị thu hồi. Ghi nhận mã lỗi, team ID, phương thức API và event ID để truy vết; loại bỏ token và dữ liệu nhạy cảm khỏi log.

## 8. Checklist trước khi đưa thay đổi vào vận hành

- [ ] Đã xác định API, loại token và scope tối thiểu cần thiết.
- [ ] Scope được thêm hoặc xóa trong đúng nhóm Bot Token Scopes/User Token Scopes.
- [ ] Workspace đã hoàn tất bước Reinstall và phê duyệt của quản trị viên nếu cần.
- [ ] OAuth callback đã xác minh `state` và kiểm tra response `ok`.
- [ ] Token, webhook URL và metadata được lưu an toàn theo đúng workspace.
- [ ] Các instance backend đã nạp credential mới.
- [ ] Các API cần thiết đã được kiểm thử bằng đúng token và channel.
- [ ] Log không chứa client secret, access token, authorization code hoặc webhook URL.
- [ ] Từng workspace trong danh sách triển khai đã có trạng thái cài đặt riêng và được xác minh.

Khi scopes thay đổi, cài đặt lại ứng dụng là bước cấp quyền cho workspace để cấu hình mới có hiệu lực. Backend Java/Spring phải xác minh OAuth callback, đồng bộ token và metadata theo workspace, sau đó kiểm thử các API thực tế. Quy trình này giúp hệ thống Slack nhận đúng quyền cần thiết mà vẫn kiểm soát được credential và phạm vi truy cập.
