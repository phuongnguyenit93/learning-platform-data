# `missing_scope`, `no_permission` và quyền bị hạn chế

## 1. Vì sao cần phân biệt các lỗi quyền?

Khi ứng dụng Java/Spring gửi thông báo qua Slack Web API, một request có thể bị từ chối dù token vẫn hợp lệ. Nguyên nhân có thể là token chưa được cấp OAuth scope cần thiết, bot không có quyền truy cập channel, ứng dụng dùng sai loại token, hoặc workspace áp dụng chính sách hạn chế thao tác. Các nguyên nhân này cần cách khắc phục khác nhau.

Nếu mọi lỗi đều được xử lý bằng cách thêm scope, ứng dụng có thể xin quyền quá rộng mà vẫn không giải quyết được vấn đề. Ví dụ, thêm `chat:write` không tự đưa bot vào private channel; cài đặt lại app không thể bỏ qua chính sách chỉ admin được phép thực hiện; đổi bot token sang user token cũng không phải cách sửa chung cho mọi lỗi.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi cảnh báo, kết quả tác vụ và cập nhật nghiệp vụ. Muốn gửi đúng người nhận, adapter cần phân biệt lỗi OAuth, quyền tài nguyên, token type và chính sách workspace trước khi quyết định retry hoặc yêu cầu quản trị viên can thiệp.

## 2. Bốn lớp quyền cần kiểm tra

Có thể chia việc cấp quyền thành bốn lớp:

1. **OAuth scope:** token được cấp quyền gọi nhóm phương thức hoặc thao tác nào?
2. **Loại credential và installation:** request đang dùng bot token, user token hay Incoming Webhook URL; credential thuộc app và workspace nào?
3. **Quyền trên tài nguyên:** bot hoặc người dùng có thể truy cập channel, conversation, file hay đối tượng cụ thể không?
4. **Chính sách workspace/organization:** admin, cấu hình bảo mật hoặc chính sách tổ chức có cho phép hành động đó không?

```mermaid
flowchart TD
    A[Slack API request denied] --> B{Credential valid?}
    B -->|No| C[Fix token, installation or secret]
    B -->|Yes| D{Correct token type?}
    D -->|No| E[Use supported credential type]
    D -->|Yes| F{Required scope granted?}
    F -->|No| G[Request minimum scope and re-authorize]
    F -->|Yes| H{Resource accessible?}
    H -->|No| I[Check membership and resource permissions]
    H -->|Yes| J{Workspace policy allows action?}
    J -->|No| K[Request admin/policy review]
    J -->|Yes| L[Inspect method-specific error and request]
```

Các lớp có liên quan nhưng không thay thế nhau. Một token có scope `chat:write` vẫn có thể không gửi được vào channel mà bot không truy cập. Một bot đã tham gia channel vẫn không gọi được phương thức yêu cầu scope khác. Một token và scope hợp lệ vẫn có thể bị chính sách workspace từ chối.

## 3. `missing_scope`: token chưa được cấp scope cần thiết

`missing_scope` cho biết request cần một OAuth scope mà token hiện tại không có. Với Slack Web API, trường hợp này thường xuất hiện trong JSON response có `ok: false` và `error: "missing_scope"`; HTTP status có thể vẫn là `200 OK`. Vì vậy, chỉ kiểm tra HTTP status là chưa đủ.

Ví dụ response minh họa:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "incoming-webhook"
}
```

Các trường `needed` và `provided` có thể xuất hiện để hỗ trợ chẩn đoán, nhưng không nên giả định chúng luôn có mặt hoặc luôn chứa đầy đủ mọi scope. Mã lỗi `missing_scope` cùng tài liệu của phương thức đang gọi là căn cứ chính để điều tra.

Ví dụ, bot token dùng `chat.postMessage` thường cần bot scope `chat:write`. Nếu token chỉ được cấp quyền `incoming-webhook`, quyền webhook không tự động cho phép gọi `chat.postMessage`. Tương tự, upload file bằng Files API cần scope ghi file phù hợp như `files:write`; quyền gửi message không tự cấp quyền upload.

### 3.1. Scope được khai báo và scope đã cấp là hai trạng thái khác nhau

Thêm scope trong cấu hình Slack app chỉ cập nhật những quyền ứng dụng yêu cầu. Workspace phải chấp thuận scope đó trong quá trình OAuth installation hoặc re-authorization thì token mới được cấp quyền tương ứng.

Vì vậy, khi gặp `missing_scope`:

1. Xác định chính xác API method và loại token đang gọi.
2. Đọc tài liệu method để tìm scope cần thiết cho token type đó.
3. Kiểm tra scope trong Slack app configuration, đúng phần bot token scopes hoặc user token scopes.
4. Nếu scope chưa được khai báo, thêm scope tối thiểu cần thiết.
5. Hoàn tất quy trình cài đặt lại hoặc OAuth re-authorization theo chính sách workspace để grant được cập nhật.
6. Nạp token mới hoặc credential đã được cập nhật vào secret manager, sau đó xác minh lại.

Không chỉ sửa manifest rồi giả định token hiện tại đã có quyền mới. Token được cấp trước đó có thể vẫn giữ grant cũ cho tới khi workspace chấp thuận lại.

## 4. Phân biệt bot token scopes và user token scopes

Slack app có thể yêu cầu bot token scopes và user token scopes. Hai nhóm này đại diện cho hai ngữ cảnh ủy quyền khác nhau:

- **Bot token:** hành động dưới danh nghĩa bot của ứng dụng. Đây thường là lựa chọn phù hợp cho thông báo tự động từ backend Java/Spring.
- **User token:** hành động dưới danh nghĩa người dùng đã ủy quyền. Chỉ dùng khi chức năng thật sự cần ngữ cảnh người dùng và đã đánh giá quyền, vòng đời token cùng yêu cầu bảo mật.

Không thể thay thế tùy ý scope của nhóm này bằng scope của nhóm kia. Khi API method yêu cầu một loại token hoặc scope cụ thể, token sai loại có thể dẫn tới lỗi như `not_allowed_token_type` hoặc lỗi xác thực/quyền tương ứng.

Ví dụ các scope thường gặp trong hệ thống thông báo:

| Nhu cầu | Scope hoặc credential thường liên quan | Ghi chú |
| --- | --- | --- |
| Đăng message bằng bot qua Web API | Bot scope `chat:write` | Bot vẫn cần quyền truy cập channel đích. |
| Đăng message bằng Incoming Webhook | OAuth grant `incoming-webhook` và webhook URL | URL gắn với channel được chọn khi cài đặt. |
| Đăng vào public channel khi bot không tham gia | Bot scope `chat:write.public` | Chỉ dùng khi cần; private channel vẫn cần quyền truy cập phù hợp. |
| Upload file | Scope ghi file phù hợp, thường là `files:write` | Quyền này tách biệt với quyền đăng message. |
| Đọc lịch sử conversation | Scope đọc history phù hợp với loại conversation | Cần cả quyền truy cập tài nguyên; scope cụ thể phụ thuộc loại channel. |

Các ví dụ trên không phải danh sách đầy đủ. Luôn tra cứu trang tài liệu của method đang gọi vì yêu cầu scope có thể khác theo loại token, loại conversation và mô hình cài đặt.

## 5. `no_permission`: request bị từ chối vì quyền truy cập

`no_permission` là tín hiệu Slack từ chối thao tác do quyền truy cập hoặc điều kiện cho phép hành động không đáp ứng. Không nên tự động coi nó là đồng nghĩa với `missing_scope`.

Một số nguyên nhân có thể nằm ngoài OAuth scope:

- Người dùng hoặc bot không có quyền truy cập đối tượng đang thao tác.
- Tài nguyên thuộc workspace khác với credential.
- Channel, file hoặc conversation bị giới hạn theo membership hoặc chính sách.
- Hành động yêu cầu quyền quản trị hoặc vai trò đặc biệt.
- Workspace hoặc organization áp dụng chính sách ngăn thao tác đó.
- Token type hoặc installation context không phù hợp với phương thức.

Ý nghĩa chính xác của `no_permission` phụ thuộc method và ngữ cảnh. Hãy xem tài liệu lỗi của phương thức cụ thể, response body, loại token, workspace ID và tài nguyên đích. Không suy ra rằng cứ thêm một scope là có thể sửa được.

Nếu method trả `no_permission` trong khi scope cần thiết đã được cấp, kiểm tra tiếp quyền tài nguyên và chính sách workspace. Với channel, xác minh bot đã tham gia và channel có cho phép bot gửi. Với thao tác quản trị, xác minh người thực hiện có vai trò phù hợp hoặc admin có cần phê duyệt.

## 6. Phân biệt `missing_scope`, `no_permission` và lỗi channel

Một số lỗi khác giúp khoanh vùng nguyên nhân:

| Mã lỗi hoặc tín hiệu | Thường chỉ ra điều gì? | Hướng kiểm tra |
| --- | --- | --- |
| `missing_scope` | Token chưa được cấp scope cần thiết cho method. | Kiểm tra scope được yêu cầu và OAuth grant thực tế. |
| `no_permission` | Hành động bị từ chối do quyền hoặc chính sách trong ngữ cảnh cụ thể. | Kiểm tra tài nguyên, vai trò, workspace policy và method docs. |
| `not_in_channel` | Bot không phải thành viên channel cần thao tác. | Mời bot vào channel hoặc đánh giá cách gửi phù hợp. |
| `channel_not_found` | Channel ID không tồn tại, không thuộc workspace hoặc không thể truy cập trong ngữ cảnh hiện tại. | Kiểm tra team ID, channel ID, loại channel và membership. |
| `not_allowed_token_type` | Phương thức không chấp nhận loại token đang dùng. | Dùng credential type được method hỗ trợ. |
| `invalid_auth` | Token sai, bị thu hồi hoặc không được chấp nhận. | Kiểm tra secret, installation và trạng thái token. |
| `restricted_action` | Một hạn chế hoặc chính sách ngăn hành động. | Kiểm tra cài đặt workspace/organization và yêu cầu admin. |

Tên lỗi và response cụ thể có thể thay đổi theo method hoặc điều kiện Slack. Bảng này dùng để định hướng điều tra, không thay thế tài liệu của API method. Đặc biệt, `channel_not_found` không nhất thiết chứng minh channel đã bị xóa; Slack có thể không tiết lộ tài nguyên mà token không được phép truy cập.

## 7. Quyền truy cập channel và conversation

OAuth scope cho phép gọi nhóm thao tác, nhưng quyền trên từng conversation được kiểm tra riêng. Với bot gửi message:

- Public channel: bot thường cần được mời vào channel để tham gia cuộc hội thoại. Scope `chat:write.public` có thể cho phép bot đăng vào public channel mà không tham gia, nếu workspace và app grant cho phép.
- Private channel: bot phải được thêm vào channel; scope rộng không tự cấp quyền vào private channel.
- DM hoặc group conversation: cần kiểm tra loại conversation, thành viên và phương thức API được hỗ trợ.
- Slack Connect: channel có thành viên từ tổ chức bên ngoài; cần xem xét chính sách chia sẻ dữ liệu và quyền ứng dụng.

Nếu gặp `not_in_channel`, hãy xác minh bot có được mời vào đúng channel hay không. Không thêm `chat:write.public` như phản xạ đầu tiên; mời bot vào channel cụ thể thường là cách rõ ràng và dễ kiểm soát hơn. Chỉ dùng scope public posting khi có yêu cầu sản phẩm rõ ràng và đã được phê duyệt.

Nếu gặp `channel_not_found`, kiểm tra channel ID có thuộc đúng `team_id` của token hay không. Trong hệ thống nhiều tenant, destination phải được ánh xạ theo tenant và installation, không dùng channel ID của workspace khác.

## 8. Quyền bị hạn chế bởi admin hoặc chính sách workspace

Workspace admin có thể giới hạn ai được cài app, scope nào được chấp thuận, bot nào được tham gia channel hoặc hành động nào được phép thực hiện. Slack Enterprise Grid còn có thể áp dụng chính sách cấp organization hoặc workspace riêng.

Một số tín hiệu lỗi có thể liên quan tới hạn chế chính sách, ví dụ `restricted_action`, `restricted_action_read_only`, `admin_only` hoặc `ekm_access_denied`. Ý nghĩa cụ thể phụ thuộc method và cấu hình tổ chức; không phải mọi workspace đều trả cùng một mã cho cùng tình huống.

Khi nghi ngờ bị giới hạn bởi admin:

1. Kiểm tra ứng dụng có được phép cài đặt trong workspace hay không.
2. Xác định thay đổi scope hoặc hành động có cần admin phê duyệt không.
3. Kiểm tra workspace có chế độ read-only, hạn chế app hoặc chính sách bảo vệ dữ liệu không.
4. Xác minh bot có được phép tham gia channel hoặc sử dụng tính năng tương ứng không.
5. Cung cấp cho admin tên app, workspace ID, API method, mã lỗi và scope cần thiết tối thiểu.

Không cố vượt chính sách bằng cách dùng một user token khác, đổi bot identity hoặc gửi qua webhook khác khi chưa được tổ chức cho phép. Cần giải quyết ở đúng cấp quản trị.

## 9. Incoming Webhooks có mô hình quyền riêng

Incoming Webhook URL không phải bot token và không gọi `auth.test`. Quyền gửi webhook được cấp trong quy trình OAuth/cài đặt thông qua grant `incoming-webhook`, sau đó Slack tạo URL gắn với channel đã chọn.

Một số điểm cần nhớ:

- Scope `chat:write` không tự tạo webhook URL.
- Grant `incoming-webhook` không tự cấp quyền gọi mọi Slack Web API method.
- Webhook URL chỉ gửi tới đích đã gắn; không thể đổi channel tùy ý bằng trường `channel` trong payload.
- Nếu workspace yêu cầu admin phê duyệt app, việc bật Incoming Webhooks không bỏ qua bước phê duyệt.
- Nếu webhook bị thu hồi hoặc URL sai, cần kiểm tra trạng thái cài đặt và secret runtime.

Khi webhook POST thất bại, kiểm tra HTTP status và response body theo hợp đồng Incoming Webhooks. Không phân loại mọi lỗi webhook thành `missing_scope`, vì webhook request không dùng bot token để gọi Web API. Nếu cần thao tác quản lý message, thread hoặc upload file, dùng Web API với scope phù hợp.

## 10. Kiểm tra scope và danh tính token trong Java/Spring

`auth.test` giúp xác minh token được Slack chấp nhận và nhận diện workspace/user/bot tương ứng. Nó không phải phép kiểm tra đầy đủ cho mọi scope, membership hoặc policy. Vì vậy, dùng nó để xác nhận danh tính credential, sau đó kiểm tra grant và quyền tài nguyên riêng.

Ví dụ gọi `auth.test` bằng Slack SDK:

```java
AuthTestResponse identity = slack.methods(botToken)
    .authTest(request -> request);

if (!identity.isOk()) {
    throw new SlackAuthenticationException(identity.getError());
}

if (!expectedTeamId.equals(identity.getTeamId())) {
    throw new SlackWorkspaceMismatchException();
}
```

Sau đó, adapter gọi method nghiệp vụ và kiểm tra response API:

```java
ChatPostMessageResponse response = slack.methods(botToken)
    .chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(message.text())
        .blocks(message.blocks())
    );

if (!response.isOk()) {
    SlackFailure failure = slackErrorMapper.map(
        "chat.postMessage",
        response.getError()
    );
    deliveryTracker.recordRejected(notificationId, failure);
}
```

Đây là ví dụ cấu trúc; `SlackAuthenticationException`, `SlackWorkspaceMismatchException`, `SlackFailure` và `slackErrorMapper` là thành phần nội bộ. Không giả định response của mọi method có cùng các trường phụ trợ. Nếu response cung cấp `needed`/`provided` hoặc header `x-oauth-scopes`/`x-accepted-oauth-scopes`, có thể ghi nhận để chẩn đoán theo chính sách log, nhưng không ghi token hoặc payload nhạy cảm.

Không gọi `auth.test` trước mọi message. Xác minh khi khởi động, sau khi xoay vòng credential hoặc theo chu kỳ vận hành phù hợp. Request gửi thực tế vẫn phải xử lý lỗi vì scope, membership hoặc policy có thể thay đổi sau lần xác minh gần nhất.

## 11. Bộ phân loại lỗi quyền trong adapter

Adapter nên chuyển mã lỗi Slack thành nhóm nguyên nhân nội bộ thay vì để application service xử lý chuỗi lỗi rải rác.

Ví dụ nhóm lỗi:

| Nhóm nội bộ | Ví dụ mã lỗi/tín hiệu | Hành động |
| --- | --- | --- |
| `AUTHENTICATION` | `invalid_auth`, `not_authed` | Kiểm tra token, secret và installation. |
| `MISSING_SCOPE` | `missing_scope` | Yêu cầu scope tối thiểu, re-authorize và cập nhật credential. |
| `TOKEN_TYPE_MISMATCH` | `not_allowed_token_type` | Chọn token type mà method hỗ trợ. |
| `RESOURCE_ACCESS` | `not_in_channel`, `channel_not_found`, một số trường hợp `no_permission` | Kiểm tra channel, membership và workspace. |
| `ADMIN_POLICY` | `restricted_action`, `admin_only`, các lỗi policy tương ứng | Chuyển admin review; không retry tự động. |
| `RATE_LIMITED` | HTTP 429 và `Retry-After` | Lên lịch retry sau thời gian Slack chỉ định. |
| `INVALID_REQUEST` | Lỗi payload hoặc tham số | Sửa renderer/request; không retry nguyên payload. |
| `UNKNOWN` | Mã lỗi chưa nhận diện | Lưu mã gốc, giới hạn retry và yêu cầu điều tra. |

`no_permission` có thể cần phân tích thêm theo API method; không phải lúc nào cũng đủ dữ liệu để phân biệt `RESOURCE_ACCESS` với `ADMIN_POLICY`. Khi chưa chắc, giữ nhóm `UNKNOWN` hoặc `PERMISSION_DENIED` chung và ghi lại ngữ cảnh an toàn để điều tra, thay vì tự động thêm scope.

## 12. Quy trình chẩn đoán từng bước

Khi Slack từ chối request, hãy điều tra theo trình tự:

1. **Xác nhận credential:** bot token/user token/webhook URL có đúng loại và thuộc đúng môi trường không?
2. **Xác nhận workspace:** `team_id` hoặc metadata installation có khớp workspace dự kiến không?
3. **Xác nhận API method:** method nào được gọi và loại token nào được hỗ trợ?
4. **Đọc response đầy đủ:** HTTP status, `ok`, `error`, `needed`, `provided` nếu có và các header liên quan.
5. **Đối chiếu OAuth grant:** scope cần thiết đã được khai báo và workspace đã chấp thuận chưa?
6. **Kiểm tra tài nguyên:** channel ID đúng không, bot đã tham gia chưa, tài nguyên còn tồn tại và có được phép truy cập không?
7. **Kiểm tra policy:** admin approval, app restrictions, read-only mode, Enterprise policy hoặc EKM có liên quan không?
8. **Chọn hành động:** sửa cấu hình, yêu cầu admin, đổi credential đúng loại, hoặc retry chỉ khi lỗi được xác định là tạm thời.

Không thay đổi nhiều scope cùng lúc khi chưa xác định nguyên nhân. Mỗi thay đổi nên có mục đích rõ ràng và được kiểm thử trên workspace/channel staging.

## 13. Ví dụ ma trận xử lý lỗi gửi

| Tình huống | Phân loại | Hành động phù hợp |
| --- | --- | --- |
| Bot gọi `chat.postMessage`, Slack trả `missing_scope` và scope cần thiết là `chat:write` | Thiếu scope | Thêm bot scope tối thiểu, xin workspace/admin chấp thuận lại và cập nhật token. |
| Bot có `chat:write` nhưng trả `not_in_channel` | Quyền channel | Mời bot vào channel đích; không thêm scope đọc không liên quan. |
| Token xác thực thành công nhưng `team_id` khác workspace của destination | Sai installation/context | Dừng gửi, nạp credential đúng tenant/workspace. |
| Method chỉ chấp nhận user token nhưng ứng dụng dùng bot token | Sai token type | Kiểm tra yêu cầu method và thiết kế lại luồng ủy quyền nếu thực sự cần user context. |
| Workspace từ chối thao tác do policy hoặc admin-only | Hạn chế quản trị | Gửi yêu cầu phê duyệt với scope và mục đích tối thiểu. |
| Webhook URL bị thu hồi | Credential webhook | Tạo/cấp lại webhook theo quy trình cài đặt và cập nhật secret. |
| Slack trả HTTP 429 | Rate limit | Chờ theo `Retry-After`; không xem là lỗi quyền. |
| Response `no_permission` nhưng chưa rõ phạm vi | Từ chối quyền chưa phân loại | Đọc method docs, kiểm tra resource và policy; không thêm scope theo phỏng đoán. |

## 14. Bảo mật khi xử lý và ghi log lỗi quyền

Log cần đủ thông tin để chẩn đoán nhưng không làm lộ credential hoặc dữ liệu của tenant. Có thể ghi:

- `notificationId`, `attemptId`, `tenantId` và `installationId`.
- Workspace ID và destination ID đã được kiểm soát.
- API method, HTTP status, Slack error code và thời điểm.
- Nhóm lỗi nội bộ và hành động tiếp theo.
- `needed`/`provided` scope nếu response cung cấp và chính sách log cho phép.

Không ghi:

- Bot token, user token hoặc Incoming Webhook URL.
- Header `Authorization` hoặc request URL chứa secret.
- Toàn bộ payload có dữ liệu khách hàng hoặc thông tin cá nhân không cần thiết.
- Nội dung file, session cookie hoặc thông tin đăng nhập.

Không đưa token vào exception message. Nếu cần phân biệt secret nào được sử dụng, ghi một credential reference nội bộ hoặc fingerprint không thể đảo ngược theo chính sách bảo mật, không ghi giá trị secret.

## 15. Kiểm thử lỗi scope và quyền bị hạn chế

Unit test nên kiểm tra bộ phân loại lỗi và quyết định xử lý:

- `missing_scope` được phân loại là `MISSING_SCOPE`, không retry liên tục.
- `no_permission` chưa rõ nguyên nhân được giữ ở nhóm từ chối quyền cần điều tra, không tự thêm scope.
- `not_in_channel` kích hoạt hướng dẫn kiểm tra membership.
- `not_allowed_token_type` được phân biệt với `invalid_auth`.
- HTTP 429 có `Retry-After` được đưa vào lịch retry, không bị phân loại thành lỗi quyền.
- `ok: false` được phát hiện dù HTTP status là 200.
- Workspace mismatch làm dừng gửi trước khi gọi transport.
- Log không chứa token, webhook URL hoặc nội dung nhạy cảm.

Integration test nên dùng Slack app và workspace thử nghiệm. Tạo các tình huống thiếu scope, bot chưa được mời vào channel, credential thuộc workspace khác và webhook bị cấu hình sai. Không thu hồi token production hoặc thay đổi policy production chỉ để kiểm thử.

## 16. Checklist xử lý lỗi quyền trước production

- [ ] Xác định rõ bot token, user token hay Incoming Webhook URL đang được dùng.
- [ ] Xác minh credential thuộc đúng Slack app, workspace và tenant.
- [ ] Đối chiếu API method với token type và OAuth scope yêu cầu.
- [ ] Phân biệt scope được khai báo với scope thực tế đã được workspace chấp thuận.
- [ ] Sau khi thêm scope, hoàn tất re-install/re-authorization theo chính sách và cập nhật secret.
- [ ] Kiểm tra bot membership và quyền của channel/conversation.
- [ ] Xác minh các giới hạn admin, workspace và Enterprise policy.
- [ ] Không coi `no_permission` là `missing_scope` khi chưa có bằng chứng.
- [ ] Phân loại riêng 429, lỗi xác thực, lỗi payload và kết quả chưa xác định.
- [ ] Log mã lỗi và ngữ cảnh an toàn, không ghi token hoặc webhook URL.
- [ ] Kiểm thử trên workspace/channel staging trước khi triển khai.

## 17. Nguyên tắc cần ghi nhớ

`missing_scope` cho biết token thiếu OAuth scope cần thiết; cần xác định đúng bot/user scope, khai báo quyền tối thiểu và hoàn tất quy trình cấp quyền lại để token nhận grant mới. `no_permission` là tín hiệu từ chối quyền trong ngữ cảnh cụ thể, có thể liên quan tới tài nguyên, vai trò hoặc chính sách workspace; không tự động sửa bằng cách thêm scope.

Luôn kiểm tra credential type, workspace identity, scope, channel membership và chính sách admin theo từng lớp. `chat:write`, `incoming-webhook`, `files:write` và các scope đọc dữ liệu phục vụ những khả năng khác nhau; không thay thế lẫn nhau. Phân loại lỗi trong Slack adapter, dừng retry với lỗi quyền cần can thiệp, yêu cầu admin khi policy chặn thao tác và giữ secret ngoài log. Cách xử lý theo nguyên nhân giúp ứng dụng Java/Spring duy trì quyền tối thiểu, khắc phục lỗi đúng chỗ và tiếp tục gửi thông báo tới đúng người nhận.
