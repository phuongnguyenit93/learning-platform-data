# Quyền OAuth không thay thế tư cách thành viên hoặc chính sách quản trị

## Ba lớp quyền cần được kiểm tra riêng

Khi một ứng dụng Java/Spring gửi thông báo tới Slack, có OAuth scope phù hợp là điều kiện cần nhưng chưa đủ. Scope cho biết token được phép gọi những nhóm API nào. Slack vẫn kiểm tra app đã được cài vào workspace hay chưa, bot có quyền truy cập conversation đích hay không và quản trị viên có cho phép thao tác đó hay không.

Hãy phân biệt ba lớp:

1. **Quyền OAuth của token:** token có scope cần thiết cho API method, ví dụ `chat:write` để đăng thông điệp bằng bot token.
2. **Quyền truy cập conversation:** bot hoặc người dùng đại diện bởi token có thể truy cập channel, DM hoặc conversation đích hay không. Với bot token, tư cách thành viên của bot thường là yếu tố quan trọng.
3. **Chính sách workspace hoặc tổ chức:** quản trị viên có cho phép cài app, dùng tính năng, truy cập channel hoặc thực hiện thao tác đó hay không.

Ba lớp này độc lập. Thêm scope không tự động mời bot vào channel, không làm app được cài vào workspace và không vô hiệu hóa chính sách của Slack admin.

```mermaid
flowchart TD
    A[Ứng dụng Java/Spring gửi yêu cầu] --> B{Token hợp lệ và có scope?}
    B -->|Không| C[Lỗi xác thực hoặc missing_scope]
    B -->|Có| D{Bot hoặc người dùng có quyền truy cập đích?}
    D -->|Không| E[Lỗi channel hoặc membership]
    D -->|Có| F{Workspace cho phép thao tác?}
    F -->|Không| G[Lỗi do chính sách quản trị]
    F -->|Có| H[Slack chấp nhận thao tác]
```

Ví dụ, bot có `chat:write` nhưng chưa được mời vào `#support-private`. Token có quyền đăng thông điệp theo API, song bot vẫn không phải thành viên của channel riêng tư đó. Slack có thể từ chối yêu cầu. Tương tự, bot đã tham gia channel và có scope đúng vẫn có thể bị chặn nếu workspace không cho phép app hoặc loại nội dung đó.

## OAuth scope cấp quyền gọi API, không cấp quyền thành viên

OAuth scope mô tả thao tác API mà token được phép yêu cầu. Với thông báo Slack, scope thường gặp là `chat:write` cho bot token khi gọi `chat.postMessage`. Scope này cho phép bot đăng thông điệp trong phạm vi mà bot có quyền truy cập; nó không tự thêm bot vào tất cả public hoặc private channel.

Channel ID cũng chỉ là định danh đích. Biết ID của `#support-oncall` không có nghĩa bot có thể đọc hoặc đăng vào channel đó. Quyền truy cập được Slack kiểm tra theo token, thành viên conversation và chính sách workspace.

### Public channel và `chat:write.public`

Thông thường, bot cần tham gia channel trước khi đăng thông điệp bằng `chat:write`. Nếu có yêu cầu gửi tới public channel mà không muốn thêm bot làm thành viên, Slack cung cấp scope bổ sung `chat:write.public` cho bot token. Scope này cho phép bot đăng vào public channel mà bot chưa tham gia, trong phạm vi Slack hỗ trợ.

`chat:write.public` có phạm vi cụ thể:

- Chỉ áp dụng cho public channel; không cấp quyền đăng vào private channel mà bot chưa tham gia.
- Không biến bot thành thành viên channel và không tự cấp quyền đọc lịch sử hoặc nội dung channel.
- Không vượt qua chính sách quản trị hoặc các hạn chế app của workspace.
- Không nên được thêm chỉ để tránh quy trình mời bot nếu việc mời bot là lựa chọn phù hợp và được chấp thuận.

Với private channel, cách thông thường là yêu cầu thành viên có quyền mời Slack app/bot vào channel. Sau khi bot tham gia, `chat:write` có thể được dùng để đăng thông điệp nếu các điều kiện khác cũng hợp lệ.

### User token cũng bị giới hạn bởi quyền của người dùng

Slack có bot token và user token. Bot token đại diện cho bot của app; user token đại diện cho một người dùng đã ủy quyền. User token không phải cách để bỏ qua chính sách workspace. Các thao tác vẫn chịu scope được cấp, quyền truy cập của người dùng và chính sách quản trị. Nếu người dùng không thể truy cập private channel, ứng dụng không nên kỳ vọng user token sẽ mở rộng quyền của họ.

Với hệ thống cảnh báo tự động, bot token thường là lựa chọn phù hợp hơn vì nó đại diện cho ứng dụng thay vì một nhân viên cụ thể. Chỉ dùng user token khi có nhu cầu nghiệp vụ rõ ràng phải thực hiện thao tác thay mặt người dùng và tổ chức đã phê duyệt cách sử dụng đó.

## Tư cách thành viên và quyền truy cập từng loại conversation

Quyền truy cập khác nhau theo loại đích. Cần kiểm tra loại conversation và token đang sử dụng trước khi triển khai định tuyến.

| Đích gửi | Điều cần kiểm tra | Ghi chú |
|---|---|---|
| Public channel | Bot đã tham gia chưa; có `chat:write` hay cần `chat:write.public` | `chat:write.public` có thể cho phép đăng mà không tham gia public channel, nhưng không cấp quyền đọc |
| Private channel | Bot có được mời vào channel không | `chat:write.public` không áp dụng để bỏ qua membership của private channel |
| DM một người dùng | App có thể mở hoặc sử dụng DM theo scope và chính sách hiện hành không | `im:write` có thể cần khi mở DM; `chat:write` dùng để đăng thông điệp |
| Group DM | Bot/token có quyền truy cập conversation đó không | Không suy luận quyền từ việc một người dùng có mặt trong cuộc trò chuyện |
| Slack Connect | App và workspace có cho phép thao tác với conversation liên tổ chức không | Chính sách của workspace và tổ chức bên ngoài có thể ảnh hưởng |
| Incoming Webhook | Webhook URL còn hợp lệ và được cấu hình cho đúng channel không | URL gắn với đích được chọn; không dùng payload để tùy ý đổi sang channel khác |

Đối với Web API, bot có thể được mời vào channel bởi thành viên có quyền phù hợp. Nếu app cần tự tham gia public channel, có thể xem xét API và scope dành cho việc tham gia public channel theo tài liệu Slack hiện hành; việc này không cho phép bot tự gia nhập private channel. Trong nhiều hệ thống thông báo, cấu hình đích rõ ràng và quy trình mời bot do quản trị viên thực hiện sẽ dễ kiểm soát hơn.

Incoming Webhooks có cách xác định đích khác Web API. Webhook URL được tạo và gắn với channel trong quá trình cấu hình/cài đặt. Ứng dụng dùng URL đó để gửi tới đích đã gắn; không nên giả định rằng URL cho phép đổi channel tùy ý hoặc bỏ qua chính sách workspace. Vì URL có thể được dùng để đăng thông điệp, cần bảo vệ nó như một secret.

## Chính sách quản trị có thể giới hạn app và thao tác

Quản trị viên workspace hoặc tổ chức có thể kiểm soát app nào được cài, ai được phê duyệt app, những scope nào được chấp thuận và app được phép hoạt động ở đâu. Một số workspace còn áp dụng quy tắc riêng cho channel, Slack Connect, ứng dụng tùy chỉnh, nội dung hoặc quyền đăng thông điệp.

Ví dụ về các hạn chế có thể gặp:

- Workspace yêu cầu Slack admin phê duyệt ứng dụng mới hoặc thay đổi scope trước khi cài đặt.
- App tùy chỉnh hoặc tích hợp bên thứ ba bị giới hạn theo allowlist.
- Bot không được phép tham gia một số channel hoặc channel có dữ liệu nhạy cảm.
- Chính sách tổ chức hạn chế kết nối Slack Connect hoặc tương tác với người dùng bên ngoài.
- App bị thu hồi, gỡ cài đặt hoặc mất quyền sau khi quản trị viên thay đổi cấu hình.

Các chính sách này có thể thay đổi theo gói Slack, cấu hình workspace và quản trị cấp tổ chức. Ứng dụng không nên giả định rằng quyền đã được cấp hôm nay sẽ luôn còn hiệu lực. Khi app bị từ chối hoặc quyền thay đổi, cần có đường xử lý vận hành để liên hệ Slack admin.

### Scope đã được duyệt vẫn có thể không đủ

Giả sử Slack app yêu cầu `chat:write` và được admin cài thành công. Bot có thể gửi tới `#support-queue` sau khi được mời vào channel. Tuy nhiên, nếu admin thu hồi app, chặn app trong workspace hoặc giới hạn channel nhận thông báo, cùng token và scope đó không còn đảm bảo yêu cầu được chấp nhận.

Tương tự, `chat:write.public` không phải quyền quản trị toàn cục. Nó không thể cho phép app đăng vào private channel trái với membership, không thể tự cài app vào workspace và không thể ghi đè quy tắc quản trị. Nếu chính sách không cho phép thao tác, cần xin phê duyệt hoặc chọn đích đã được chấp thuận; không nên thử token khác để né hạn chế.

## Phân biệt các lỗi khi gửi Slack

Không nên xử lý mọi phản hồi thất bại bằng cách thêm scope hoặc retry. Hãy phân loại nguyên nhân để biết cần sửa token, membership, cấu hình đích hay chính sách.

| Dấu hiệu hoặc lỗi thường gặp | Lớp quyền có thể liên quan | Hành động phù hợp |
|---|---|---|
| `missing_scope` | OAuth scope | Kiểm tra API method và token type; xin scope tối thiểu, sau đó authorize/cài đặt lại theo quy trình |
| `not_in_channel` | Membership của bot | Xác minh channel ID và yêu cầu người có quyền mời bot vào channel; không retry liên tục |
| `channel_not_found` | Đích hoặc quyền truy cập | Kiểm tra channel ID, workspace của token và việc bot có quyền nhìn thấy conversation; không mặc định rằng channel đã bị xóa |
| `restricted_action` hoặc lỗi bị từ chối do chính sách | Chính sách workspace/tổ chức | Ghi nhận mã lỗi an toàn và chuyển Slack admin xác minh; không tự mở rộng scope để thử lại |
| `invalid_auth` hoặc `token_revoked` | Credential hoặc cài đặt app | Kiểm tra secret, workspace và trạng thái cài đặt; thực hiện quy trình cấp lại token nếu được phê duyệt |
| HTTP 429 | Rate limit | Tôn trọng `Retry-After`, đưa yêu cầu vào hàng đợi và retry có giới hạn |

Slack API có thể trả lỗi nghiệp vụ trong response dù HTTP request đã tới máy chủ. Khi dùng Slack SDK, kiểm tra cả trạng thái response và trường error; không chỉ dựa vào HTTP status. Khi ghi log, lưu API method, loại đích, mã lỗi và correlation ID phù hợp; tuyệt đối không ghi token hoặc webhook URL.

Lỗi `missing_scope`, `not_in_channel`, `restricted_action` và `invalid_auth` thường cần thay đổi quyền hoặc cấu hình, không phải lỗi tạm thời. Retry tự động với tốc độ cao sẽ tạo log nhiễu và không giải quyết nguyên nhân. Chỉ retry lỗi tạm thời theo chính sách; với HTTP 429, tôn trọng thời gian Slack yêu cầu chờ.

## Thiết kế bộ gửi Java/Spring theo các lớp quyền

Nên để phần điều phối kiểm tra cấu hình và chọn đích, còn gateway chịu trách nhiệm gọi Slack. Khi gateway nhận lỗi, nó trả về kết quả có cấu trúc để service phân biệt lỗi quyền, membership, chính sách và rate limit.

Ví dụ xử lý phản hồi từ Slack SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    String error = response.getError();

    switch (error) {
        case "missing_scope" -> throw new SlackConfigurationException(
            "Slack app is missing a required OAuth scope"
        );
        case "not_in_channel" -> throw new SlackDestinationAccessException(
            "Bot is not a member of the target channel"
        );
        case "restricted_action" -> throw new SlackPolicyException(
            "The workspace policy rejected this operation"
        );
        default -> throw new SlackDeliveryException(error);
    }
}
```

Đây là ví dụ minh họa phân loại lỗi, không phải bộ xử lý đầy đủ cho mọi Slack API method. Trong ứng dụng thực tế, cần xác minh các mã lỗi mà method đang dùng có thể trả về, tránh đưa nội dung nhạy cảm vào exception và ánh xạ chúng sang trạng thái vận hành có thể theo dõi.

Có thể cấu hình channel ID theo môi trường:

```yaml
notifications:
  slack:
    destinations:
      support: ${SLACK_SUPPORT_CHANNEL_ID}
      oncall: ${SLACK_ONCALL_CHANNEL_ID}
    bot-token: ${SLACK_BOT_TOKEN}
```

Channel ID cho biết đích mà ứng dụng dự định gửi. Việc cấu hình ID không thay thế bước mời bot vào channel và không đảm bảo admin cho phép app hoạt động ở đó. Bot token phải được lưu trong secret manager hoặc cơ chế tương đương, không commit vào repository.

## Quy trình xác minh quyền trước khi phát hành

Trước khi bật thông báo ở môi trường thật, nhóm phát triển và Slack admin nên xác minh theo từng workspace và từng đích:

1. **Xác định token:** bot token hay user token, được cấp cho workspace nào và do app nào sở hữu.
2. **Đối chiếu scope:** API method cần scope nào; scope đã được cấp cho lần cài đặt hiện tại chưa.
3. **Xác minh cài đặt app:** app đã được cài và phê duyệt; không bị thu hồi hoặc nằm ngoài allowlist.
4. **Xác minh membership:** bot có mặt trong từng private/public channel cần gửi hay không; nếu không tham gia public channel, có lý do và quyền `chat:write.public` phù hợp hay không.
5. **Xác minh chính sách đích:** channel có được phép nhận loại cảnh báo đó không; Slack Connect hoặc người dùng bên ngoài có làm thay đổi yêu cầu không.
6. **Thử gửi trong workspace kiểm thử:** kiểm tra thành công, thiếu scope, bot chưa tham gia channel, channel không hợp lệ và thao tác bị admin từ chối.
7. **Chuẩn bị vận hành:** xác định người liên hệ admin, cách xử lý token bị thu hồi và cách thay đổi channel khi chính sách cập nhật.

### Ma trận kiểm thử gợi ý

| Kịch bản | Kết quả mong đợi |
|---|---|
| Bot có `chat:write`, đã tham gia public channel | Gửi được nếu workspace cho phép app và thao tác |
| Bot có `chat:write`, chưa tham gia public channel | Bị từ chối do membership; mời bot hoặc đánh giá `chat:write.public` nếu thật sự cần |
| Bot có `chat:write.public`, chưa tham gia public channel | Có thể đăng nếu scope được cấp và workspace không chặn thao tác |
| Bot có `chat:write.public`, chưa tham gia private channel | Không được coi scope này là cách vượt qua membership private channel |
| Bot đã tham gia channel nhưng app bị admin thu hồi/chặn | Gửi thất bại; chuyển xử lý cho quản trị viên |
| Channel ID thuộc workspace khác với token | Không gửi được; kiểm tra cấu hình workspace và đích |
| Admin thay đổi scope hoặc thu hồi token | Phát hiện lỗi quyền/xác thực và yêu cầu quy trình cài đặt, cấp quyền lại |
| Slack trả HTTP 429 | Chờ theo `Retry-After`, retry có giới hạn và không tạo vòng lặp |

Khi có nhiều môi trường hoặc workspace, lặp lại kiểm tra cho từng nơi. Bot được mời vào channel staging không đồng nghĩa đã được mời vào channel production. Một app được phê duyệt trong workspace này cũng không mặc nhiên được phép ở workspace khác.

## Tình huống thực tế: cảnh báo ticket vào channel riêng tư

Một hệ thống hỗ trợ khách hàng cần gửi cảnh báo ticket mức khẩn cấp vào `#support-oncall`, là private channel. Nhóm phát triển đã cấu hình bot token và scope `chat:write`, nhưng API trả `not_in_channel`.

Cách xử lý đúng:

1. Xác nhận token thuộc đúng workspace và `channelId` là ID của `#support-oncall`.
2. Nhờ Slack admin hoặc thành viên có quyền mời bot vào private channel theo chính sách tổ chức.
3. Sau khi bot tham gia, thử gửi lại bằng `chat:write` trong workspace thử nghiệm hoặc theo quy trình triển khai.
4. Nếu app bị chính sách chặn, dừng gửi và yêu cầu admin phê duyệt; không thêm `chat:write.public` vì scope đó không cấp quyền vào private channel.
5. Ghi nhận kết quả và cảnh báo vận hành nếu đích chưa sẵn sàng, để sự kiện quan trọng không bị mất âm thầm.

Trong trường hợp này, scope OAuth đã đúng ngay từ đầu. Vấn đề nằm ở membership của bot. Việc nhận diện đúng lớp quyền giúp xử lý nhanh và tránh cấp thêm quyền không liên quan.

## Nguyên tắc cần nhớ

- OAuth scope cho phép token gọi một nhóm API; nó không tự cấp membership hoặc quyền truy cập mọi conversation.
- `chat:write.public` có thể cho bot đăng vào public channel mà không tham gia, nhưng không áp dụng để bỏ qua membership của private channel và không cấp quyền đọc.
- User token vẫn chịu quyền của người dùng đã ủy quyền và chính sách workspace.
- Slack admin có thể phê duyệt, giới hạn hoặc thu hồi app và thao tác; scope không ghi đè các chính sách này.
- Incoming Webhook gắn với channel đã cấu hình; URL là secret và không phải cơ chế định tuyến tùy ý.
- Phân loại lỗi theo scope, membership, đích, chính sách và rate limit; chỉ retry lỗi tạm thời phù hợp.

Một hệ thống thông báo đáng tin cậy phải xác minh đủ token, conversation và chính sách workspace trước khi gửi. Khi một yêu cầu bị từ chối, hãy sửa đúng lớp quyền gây ra lỗi thay vì tự động mở rộng scope hoặc thử một danh tính khác.
