# `chat:write.public` và phạm vi gửi đến channel công khai chưa tham gia

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo bằng Incoming Webhooks hoặc Slack Web API thông qua Slack SDK. Khi dùng Web API, bot thường cần tham gia channel trước khi gửi tin. Scope `chat:write.public` là ngoại lệ có chủ đích: nó cho phép ứng dụng gửi tin đến channel công khai trong workspace đã cài app mà bot chưa tham gia.

Scope này hữu ích khi hệ thống cần gửi cảnh báo tới một số channel công khai do quản trị viên cấu hình mà không phải mời bot vào từng channel. Tuy nhiên, đây là quyền mở rộng khả năng gửi của bot trên các channel công khai trong workspace. Chỉ cấp khi có nhu cầu rõ ràng, kết hợp với danh sách đích gửi được kiểm soát trong ứng dụng.

## `chat:write` và `chat:write.public` khác nhau thế nào?

Hai scope có quan hệ bổ sung:

| Scope | Khả năng chính | Khi nào cần |
| --- | --- | --- |
| `chat:write` | Cho phép bot gửi tin nhắn bằng các phương thức chat được hỗ trợ, trong phạm vi conversation mà bot có quyền tham gia | Quyền cơ bản cho luồng gửi tin bằng bot token |
| `chat:write.public` | Mở rộng khả năng gửi tin tới channel công khai trong workspace mà bot chưa tham gia | Khi cần gửi tới channel công khai mà không mời bot vào channel |

Khi cần gửi đến channel công khai chưa tham gia, hãy cấp cả `chat:write` và `chat:write.public` trong phần **Bot Token Scopes** của Slack app. `chat:write.public` không thay thế quyền gửi cơ bản `chat:write`.

Có thể chọn cách cấp quyền theo tình huống:

| Tình huống | Cách xử lý |
| --- | --- |
| Channel công khai, bot đã tham gia | Thông thường chỉ cần `chat:write` |
| Channel công khai, bot chưa tham gia | Cần `chat:write` và `chat:write.public` |
| Channel riêng tư | Mời bot vào channel và cấp `chat:write`; `chat:write.public` không mở quyền gửi vào channel riêng tư |
| Tin nhắn trực tiếp (DM) | Mở hoặc sử dụng conversation DM theo API phù hợp; `chat:write.public` không phải quyền thay thế quy trình mở DM |

Điều kiện quan trọng là channel công khai phải thuộc workspace tương ứng với installation và bot token đang dùng. Scope không biến một token của workspace này thành quyền gửi ở workspace khác.

## Scope này không cấp những quyền nào?

`chat:write.public` chỉ mở rộng khả năng gửi tin vào channel công khai chưa tham gia. Nó không tự động:

- Thêm bot vào channel hoặc làm bot trở thành thành viên của channel.
- Cho phép gửi vào channel riêng tư mà bot chưa được mời.
- Cấp quyền đọc danh sách channel, lịch sử tin nhắn hoặc thông tin thành viên. Những thao tác đó cần scope đọc riêng, phù hợp với API và loại conversation.
- Cho phép gửi DM chỉ bằng cách truyền `user_id` vào tham số `channel`.
- Bỏ qua chính sách quản trị workspace, giới hạn tốc độ hoặc các điều kiện khác của Slack API.

Nếu nghiệp vụ cần bot hiện diện trong channel, cần nhận event từ channel, đọc lịch sử hoặc thực hiện các thao tác phụ thuộc tư cách thành viên, hãy mời bot vào channel và cấp đúng scope bổ sung. Không dùng `chat:write.public` như một cách thay thế tổng quát cho quyền truy cập conversation.

## Cấu hình scope trong Slack app

Để cấp quyền cho bot:

1. Mở cấu hình Slack app do nhóm quản lý và vào **OAuth & Permissions**.
2. Trong **Bot Token Scopes**, thêm `chat:write` nếu app chưa có, sau đó thêm `chat:write.public`.
3. Cài đặt lại app vào workspace để người có quyền quản trị chấp thuận scope mới. Với app được cài ở nhiều workspace, thực hiện quy trình phê duyệt/cài đặt cho từng installation theo chính sách của tổ chức.
4. Cập nhật secret store bằng credential do quy trình OAuth trả về nếu token hoặc thông tin cài đặt thay đổi.
5. Kiểm tra lại quyền của installation và thử gửi đến một channel công khai thử nghiệm mà bot chưa tham gia.

Việc thêm scope vào cấu hình app không có nghĩa mọi installation đang chạy lập tức nhận quyền mới. Nếu quên cài đặt lại hoặc người quản trị chưa chấp thuận, lời gọi API có thể vẫn bị từ chối do thiếu scope. Không ghi token ra log để kiểm tra quyền; hãy dùng cấu hình app, dữ liệu OAuth và các header scope mà Slack trả về khi phù hợp.

## Gửi đến channel công khai bằng Java/Spring

Khi dùng Slack Web API, tham số `channel` của `chat.postMessage` phải là channel ID. Không truyền tên hiển thị như `#alerts` làm định danh. Ứng dụng nên lấy channel ID từ cấu hình đã xác minh hoặc quy trình quản trị route.

Ví dụ rút gọn với Slack Java SDK:

```java
public final class SlackAlertSender {
    private final MethodsClient methods;

    public SlackAlertSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String sendToPublicChannel(String channelId, String message)
            throws SlackApiException, IOException {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(message));

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack rejected message: " + response.getError());
        }

        return response.getTs();
    }
}
```

Đoạn mã không tự kiểm tra channel có công khai hay bot đã tham gia hay chưa. Slack xác thực token, scope, channel và quyền truy cập khi xử lý request. Ứng dụng cần bắt các ngoại lệ mạng/API ở tầng gửi, phân loại lỗi để quyết định retry, ghi nhận trạng thái và không đưa token vào log.

Nếu cần trả lời trong thread, có thể truyền timestamp của tin nhắn gốc bằng `threadTs(...)` trong request `chat.postMessage`. Timestamp phải thuộc đúng conversation được chọn. `chat:write.public` không thay thế timestamp và không làm một thread thuộc channel khác trở thành đích hợp lệ.

## Lựa chọn giữa cấp scope và mời bot vào channel

Có hai cách phổ biến để gửi tin vào channel công khai:

**Mời bot vào channel:** dùng `chat:write`, sau đó mời bot tham gia các channel cần gửi. Cách này phù hợp khi bot cần hiện diện trong một tập channel xác định, cần nhận event hoặc cần thực hiện nghiệp vụ khác dựa trên tư cách thành viên. Danh sách channel bot tham gia cũng thể hiện rõ phạm vi vận hành.

**Cấp thêm `chat:write.public`:** giữ bot ngoài channel nhưng cho phép gửi tới channel công khai trong workspace. Cách này phù hợp với dịch vụ thông báo một chiều cần gửi tới nhiều channel công khai mà không cần bot tham gia từng channel. Vì quyền có phạm vi rộng, ứng dụng cần kiểm soát channel ID được phép nhận cảnh báo.

Không nên cấp `chat:write.public` chỉ để khắc phục lỗi `not_in_channel` mà chưa xác định channel có thực sự công khai hay không. Với channel riêng tư, cách xử lý đúng là mời bot vào channel và xác nhận các scope cần thiết.

## Quản lý đích gửi để tránh lạm dụng quyền

Scope `chat:write.public` làm tăng số channel công khai mà bot có thể gửi đến. Vì vậy, route resolver trong ứng dụng nên giới hạn đích gửi theo cấu hình do quản trị viên kiểm soát. Không lấy channel ID tùy ý từ request bên ngoài hoặc từ dữ liệu người dùng rồi gửi trực tiếp.

Một cấu hình route có thể liên kết tenant, workspace, mức độ cảnh báo và channel ID:

```yaml
notification:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    routes:
      production-critical:
        team-id: ${SLACK_TEAM_ID}
        channel-id: ${SLACK_PRODUCTION_ALERTS_CHANNEL_ID}
```

Đây là ví dụ cấu trúc cấu hình; token và ID thực tế phải được cung cấp qua môi trường triển khai hoặc secret/config store phù hợp. Với nhiều workspace, mỗi route cần được liên kết với đúng installation và bot token. Không dùng một channel ID cố định cho mọi tenant nếu workspace khác nhau.

Nên ghi nhận route đã chọn, loại cảnh báo, kết quả API và correlation ID để hỗ trợ kiểm tra. Log không được chứa bot token, webhook URL hoặc nội dung nhạy cảm. Nếu có yêu cầu giới hạn thông báo, áp dụng bộ lọc, gom nhóm hoặc cooldown trước khi gọi Slack để tránh biến quyền gửi rộng thành nguồn gây nhiễu.

## Xử lý lỗi khi gửi đến channel chưa tham gia

| Biểu hiện | Khả năng nguyên nhân | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `missing_scope` | Installation chưa được cấp `chat:write` hoặc `chat:write.public` phù hợp | Kiểm tra Bot Token Scopes và hoàn tất cài đặt lại app để chấp thuận quyền mới |
| `not_in_channel` | Bot chưa tham gia channel và scope mở rộng chưa được cấp/áp dụng, hoặc đích gửi không phù hợp | Xác minh channel là công khai trong đúng workspace; nếu là channel riêng tư, mời bot vào channel |
| `channel_not_found` | Channel ID sai, thuộc workspace khác hoặc không khả dụng với installation | Lấy lại channel ID từ cấu hình Slack đúng workspace; không thay bằng tên channel |
| `invalid_auth` hoặc `token_revoked` | Token sai, bị thu hồi hoặc không còn hợp lệ | Kiểm tra installation và secret store; thực hiện OAuth/cài đặt lại theo quy trình |
| HTTP `429` | Slack áp dụng rate limit cho phương thức hoặc workspace | Tôn trọng header `Retry-After`, retry có giới hạn và backoff phù hợp |
| Lỗi quyền dù scope đã khai báo | App chưa được cài đặt lại, người quản trị chưa chấp thuận hoặc đang dùng nhầm token/installation | Đối chiếu workspace, token đang dùng và scope được cấp thực tế |

Không retry vô hạn với lỗi scope, channel hoặc quyền. Đây là lỗi cấu hình cần được xử lý trước khi gửi lại. Với HTTP `429`, hãy đợi đúng khoảng thời gian trong `Retry-After`; với lỗi tạm thời khác, dùng retry có giới hạn và backoff có jitter. Sau timeout, cân nhắc khả năng Slack đã nhận tin nhưng ứng dụng chưa nhận được phản hồi để tránh gửi trùng.

## Kiểm thử quyền `chat:write.public`

Trước khi bật route production, kiểm thử trong workspace thử nghiệm bằng channel công khai mà bot chưa tham gia. Kiểm tra tối thiểu các trường hợp sau:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Có `chat:write` và bot đã tham gia channel công khai | Gửi thành công |
| Có `chat:write` và `chat:write.public`, bot chưa tham gia channel công khai cùng workspace | Gửi thành công |
| Chỉ có `chat:write`, bot chưa tham gia channel công khai | API từ chối do thiếu quyền tham gia phù hợp |
| Có `chat:write.public` nhưng channel là riêng tư và bot chưa tham gia | Không gửi được; phải mời bot vào channel |
| Token thuộc workspace khác với channel ID | API từ chối hoặc không tìm thấy channel trong ngữ cảnh đó |
| Thiếu `chat:write` dù đã thêm `chat:write.public` | Không đáp ứng quyền gửi cơ bản |
| Slack trả HTTP `429` | Client chờ theo `Retry-After` và chỉ retry trong giới hạn |
| Route nhận channel ID ngoài allowlist | Ứng dụng từ chối trước khi gọi Slack |

Kiểm thử cả quy trình cài đặt lại app sau khi thêm scope. Nếu chỉ kiểm thử bằng token cũ đã có quyền từ trước, bài kiểm thử không chứng minh luồng cấp quyền mới hoạt động đúng. Trong log kiểm thử, chỉ lưu mã lỗi, route đã che thông tin nhạy cảm và correlation ID.

## Nguyên tắc áp dụng

- Mặc định chỉ cấp `chat:write` và mời bot vào các channel mà ứng dụng thực sự cần tham gia.
- Chỉ thêm `chat:write.public` khi yêu cầu gửi đến channel công khai chưa tham gia là có thật.
- Cấp scope trong Bot Token Scopes và cài đặt lại app để từng installation được chấp thuận quyền.
- Dùng channel ID cùng workspace/installation context; không định tuyến bằng tên channel.
- Duy trì allowlist route, kiểm soát tần suất và audit các lần gửi vì bot có thể gửi tới nhiều channel công khai.
- Xử lý `missing_scope`, `not_in_channel`, `channel_not_found` và HTTP `429` theo từng nguyên nhân; không retry mù quáng.

`chat:write.public` giải quyết một nhu cầu hẹp nhưng hữu ích: gửi tin đến channel công khai trong workspace mà bot chưa tham gia. Khi hiểu rõ phạm vi của scope, cấp đúng quyền cho installation và giới hạn route ở tầng ứng dụng, hệ thống Java/Spring có thể gửi cảnh báo đến đúng channel mà vẫn kiểm soát được quyền và mức độ nhiễu.
