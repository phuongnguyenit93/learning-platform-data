# Thêm app vào channel đích và kiểm tra tư cách thành viên

Cài đặt Slack app vào workspace mới chỉ tạo và cấp danh tính bot trong workspace đó. Để bot gửi cảnh báo tới một channel cụ thể bằng bot token, ứng dụng thường còn phải được thêm vào channel đích và có scope phù hợp. Hai bước này có phạm vi khác nhau: cài app cấp quyền cho ứng dụng trong workspace, còn thêm app vào channel xác định nơi bot được tham gia và tương tác.

Trong hệ thống thông báo Slack cho Java/Spring, cần xác nhận đúng workspace, đúng channel ID, bot đã có mặt trong channel và token đang được ứng dụng sử dụng thuộc đúng workspace. Nếu thiếu một trong các điều kiện này, `chat.postMessage` có thể trả lỗi dù token vẫn hợp lệ.

```mermaid
flowchart TD
    A[Slack app da duoc cai vao workspace] --> B[Xac dinh workspace va channel dich]
    B --> C{Channel cong khai hay rieng tu?}
    C -->|Cong khai| D[Them bot vao channel]
    C -->|Rieng tu| E[Thanh vien co quyen moi bot]
    D --> F[Kiem tra bot trong danh sach thanh vien]
    E --> F
    F --> G[Kiem tra channel ID va bot token]
    G --> H[Gui tin nhan thu nghiem]
    H --> I{Slack chap nhan?}
    I -->|Co| J[Luu channel ID va ket qua]
    I -->|Khong| K[Phan loai loi quyen hoac cau hinh]
```

## 1. Phân biệt cài app vào workspace và thêm app vào channel

Một Slack app có thể được cài vào workspace nhưng bot user của app chưa tham gia bất kỳ channel nào. Khi đó, token có thể được cấp đúng và `auth.test` có thể xác nhận token hợp lệ, nhưng bot vẫn không thể gửi vào một channel riêng tư mà nó chưa được mời.

| Công việc | Phạm vi | Kết quả |
|---|---|---|
| Cài đặt Slack app | Workspace | App được cài, bot token được cấp theo OAuth scope đã duyệt |
| Thêm app vào channel | Một channel cụ thể | Bot xuất hiện trong channel và có thể tương tác theo quyền được cấp |
| Cấu hình channel ID | Ứng dụng Java/Spring | Router gửi đúng conversation trong đúng workspace |
| Kiểm tra gửi thử | Tích hợp end-to-end | Xác nhận token, scope, channel mapping và membership hoạt động cùng nhau |

Không nên kết luận app đã sẵn sàng chỉ vì trang OAuth hiển thị trạng thái đã cài đặt. Cần xác minh thêm channel đích và quyền của bot trong channel đó.

## 2. Chuẩn bị đúng workspace và channel đích

Trước khi mời bot, xác định workspace chứa channel cần nhận thông báo. Một tổ chức có thể có nhiều workspace hoặc nhiều môi trường như development, staging và production. Bot token được cấp cho một lần cài đặt app trong workspace cụ thể; channel ID của workspace khác không thể được sử dụng thay thế.

Nên ghi lại các thông tin sau trong cấu hình triển khai hoặc tài liệu vận hành:

- Workspace đích và môi trường tương ứng.
- Tên channel để con người nhận biết.
- Channel ID dùng trong API.
- Loại channel: công khai hay riêng tư.
- Nhóm chịu trách nhiệm quản lý channel và phê duyệt việc thêm app.
- Recipient key nội bộ mà ứng dụng dùng để định tuyến, ví dụ `support-on-call`.

Channel ID là giá trị ứng dụng nên dùng khi gọi Web API. Tên `#support-alerts` hữu ích cho người vận hành nhưng có thể thay đổi. Có thể mở chi tiết channel trong Slack để sao chép liên kết hoặc xem thông tin channel; khi lấy ID từ URL, hãy xác nhận nó thuộc đúng workspace trước khi đưa vào cấu hình.

Ví dụ cấu hình theo môi trường:

```yaml
app:
  slack:
    workspace-key: production
    channels:
      support-on-call: ${SLACK_CHANNEL_SUPPORT_ON_CALL}
      payments-on-call: ${SLACK_CHANNEL_PAYMENTS_ON_CALL}
```

Các biến môi trường phải chứa channel ID thực của workspace production. Không lấy ID của channel thử nghiệm rồi dùng lại trong production chỉ vì hai channel có cùng tên.

## 3. Kiểm tra app đã được cài vào workspace

Người có quyền quản lý Slack app cần xác nhận app đã được cài vào workspace đích. Tùy chính sách của tổ chức, người tạo app, workspace admin hoặc người được cấp quyền quản lý ứng dụng có thể thực hiện bước này.

Quy trình tổng quát:

1. Mở trang quản lý Slack app của tổ chức và chọn đúng app.
2. Kiểm tra app được cài vào đúng workspace.
3. Mở phần OAuth & Permissions và xác nhận bot token đã được cấp.
4. Kiểm tra Bot Token Scopes có các quyền cần thiết, thường gồm `chat:write` cho luồng gửi tin nhắn.
5. Nếu vừa thêm hoặc thay đổi scope, thực hiện quy trình cài đặt lại app để cấp token với quyền mới.
6. Lưu bot token vào secret manager hoặc kho bí mật của môi trường triển khai.

Không chia sẻ bot token trong ticket, chat, file cấu hình commit vào Git hoặc ảnh chụp màn hình. Khi cần xác minh token, hãy kiểm tra qua ứng dụng hoặc công cụ quản trị có che giá trị bí mật.

Một kiểm tra cơ bản qua Slack Web API là `auth.test`. Method này giúp xác nhận token có thể xác thực và trả về thông tin workspace/user tương ứng. Nó không chứng minh bot đã tham gia channel đích; cần kiểm tra membership riêng ở các bước sau.

## 4. Thêm bot vào channel công khai

Sau khi app được cài vào workspace, mở channel công khai cần nhận thông báo. Có thể thêm bot bằng giao diện Slack:

1. Mở channel đích.
2. Chọn tên channel để mở phần chi tiết.
3. Mở mục tích hợp hoặc tab **Integrations**.
4. Chọn **Add apps**.
5. Tìm Slack app theo tên hiển thị của bot.
6. Chọn **Add** và xác nhận.
7. Mở danh sách thành viên của channel và kiểm tra bot xuất hiện.

Tùy phiên bản giao diện Slack và chính sách workspace, nhãn hoặc vị trí menu có thể khác nhau. Một cách khác là dùng lệnh `/invite @TenBot` trong channel nếu người thực hiện có quyền mời thành viên và workspace cho phép thao tác đó.

Với channel công khai, một số ứng dụng có thể dùng Web API `conversations.join` để bot tự tham gia channel khi đã có scope `channels:join`. Đây là lựa chọn tự động hóa khi phù hợp với chính sách tổ chức. Với quy trình cài đặt ban đầu, mời bot bằng giao diện thường dễ kiểm soát hơn vì người vận hành nhìn thấy channel đích và có thể xác nhận ngay kết quả.

Sau khi thêm, ghi lại channel ID đã xác nhận vào cấu hình ứng dụng. Không chỉ lưu tên channel vì router cần ID chính xác để gọi `chat.postMessage`.

## 5. Thêm bot vào channel riêng tư

Channel riêng tư chỉ hiển thị với thành viên được mời. Việc cài Slack app vào workspace không tự động đưa bot vào mọi channel riêng tư. Một thành viên có quyền mời ứng dụng hoặc người quản lý channel cần thêm bot theo quy trình của workspace.

Các bước thực hiện tương tự channel công khai:

1. Thành viên có quyền truy cập mở đúng channel riêng tư.
2. Mở chi tiết channel và mục **Integrations**.
3. Chọn **Add apps**, tìm app cần thêm và xác nhận.
4. Kiểm tra bot xuất hiện trong danh sách thành viên hoặc phần tích hợp của channel.
5. Gửi thử một thông điệp không nhạy cảm để xác nhận bot có thể đăng.

Nếu không thấy app trong danh sách, cần kiểm tra app đã được cài vào đúng workspace chưa và chính sách workspace có cho phép app đó tham gia channel riêng tư không. Không thể dùng `channels:join` để tự tham gia channel riêng tư theo cách dành cho channel công khai. Bot cần được mời bởi người có quyền phù hợp.

Không gửi dữ liệu riêng tư hoặc thông tin khách hàng thật trong lần thử đầu tiên. Hãy dùng nội dung thử nghiệm đã được phê duyệt và một channel có chủ sở hữu rõ ràng.

## 6. Phân biệt membership với quyền gửi `chat:write.public`

Trong một số trường hợp, Slack cho phép bot có scope `chat:write.public` đăng vào channel công khai mà bot chưa tham gia. Điều đó không có nghĩa bot đã trở thành thành viên của channel. Quyền gửi tin và trạng thái membership là hai khái niệm khác nhau.

Đối với hệ thống cảnh báo cần quản lý rõ người nhận, nên ưu tiên mời bot vào các channel được phép và giữ channel ID trong allowlist cấu hình. Chỉ cân nhắc `chat:write.public` khi có yêu cầu vận hành cụ thể và đã đánh giá phạm vi quyền rộng hơn. Scope này không thay thế việc mời bot vào channel riêng tư.

Khi kiểm tra một tích hợp, hãy xác định điều cần chứng minh:

- Nếu cần chứng minh bot là thành viên, kiểm tra danh sách thành viên hoặc trường membership mà Slack API cung cấp.
- Nếu chỉ cần chứng minh bot có thể gửi tới channel công khai, kiểm tra request gửi thực tế và response.
- Nếu cần gửi vào channel riêng tư, xác nhận bot đã được mời và có quyền truy cập channel.

Không dùng một lần gửi thành công tới channel công khai để kết luận bot đã tham gia mọi channel trong workspace.

## 7. Xác minh membership qua giao diện Slack

Đây là cách kiểm tra trực tiếp và thường dễ thực hiện nhất trong bước cấu hình ban đầu.

1. Mở channel đích.
2. Mở danh sách thành viên hoặc chi tiết channel.
3. Tìm tên bot hoặc tên app đã cài.
4. Xác nhận bot thuộc đúng channel và đúng workspace.
5. Nếu không thấy bot, nhờ channel owner hoặc admin thêm app rồi kiểm tra lại.

Với channel riêng tư, người kiểm tra phải có quyền xem channel. Việc không nhìn thấy channel trong giao diện của một tài khoản không chứng minh channel không tồn tại; có thể tài khoản đó không phải thành viên.

Sau khi xác nhận membership, nên thực hiện gửi thử qua chính cấu hình ứng dụng đang chạy. Điều này kiểm tra đồng thời secret, workspace, channel ID, scope và mã gửi. Nếu chỉ kiểm tra bằng một bot token khác trên máy cá nhân, kết quả không xác nhận được cấu hình production.

## 8. Xác minh qua Slack Web API

Với bot token và scope đọc conversation phù hợp, ứng dụng có thể dùng `conversations.info` để lấy thông tin channel. Response có thể chứa trường `is_member` cho biết token hiện tại có đại diện cho thành viên trong conversation hay không.

Các scope đọc cần thiết phụ thuộc loại conversation. Với channel công khai, thường cần `channels:read`; với channel riêng tư, thường cần `groups:read`. Chỉ thêm scope đọc nếu ứng dụng thực sự cần kiểm tra bằng API. Nếu chỉ kiểm tra thủ công trong Slack, không cần cấp thêm quyền đọc channel cho service gửi thông báo.

Ví dụ với Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.conversations.ConversationsInfoResponse;

public class SlackMembershipChecker {
    private final MethodsClient methods;

    public SlackMembershipChecker(MethodsClient methods) {
        this.methods = methods;
    }

    public MembershipResult check(String channelId) throws Exception {
        ConversationsInfoResponse response = methods.conversationsInfo(request ->
            request.channel(channelId)
        );

        if (!response.isOk()) {
            return new MembershipResult(false, null, response.getError());
        }

        Boolean isMember = response.getChannel().isMember();
        return new MembershipResult(
            true,
            Boolean.TRUE.equals(isMember),
            null
        );
    }

    public record MembershipResult(
        boolean checkSucceeded,
        Boolean isMember,
        String errorCode
    ) {}
}
```

Đây là ví dụ minh họa; cần đối chiếu tên kiểu response và getter với phiên bản Slack Java SDK đang dùng. `checkSucceeded` cho biết API có trả được kết quả kiểm tra hay không, còn `isMember` là kết quả membership. Không gộp hai giá trị này thành một boolean vì API có thể thất bại do thiếu scope, sai workspace hoặc channel không thể truy cập.

Với channel riêng tư mà bot chưa được mời, Slack có thể không tiết lộ thông tin channel và trả lỗi như `channel_not_found`. Mã lỗi này không đủ để kết luận channel không tồn tại: có thể channel ID sai, token thuộc workspace khác hoặc bot chưa có quyền truy cập. Hãy nhờ một thành viên có quyền xác nhận channel và mời bot nếu cần.

Nếu cần liệt kê thành viên bằng `conversations.members`, ứng dụng phải có scope đọc phù hợp, xử lý pagination và so sánh user ID của bot với danh sách trả về. Không tải toàn bộ danh sách thành viên mỗi lần gửi thông báo; đây là tác vụ kiểm tra cấu hình, không phải bước bắt buộc trên đường gửi từng tin.

## 9. Kiểm tra bot identity và channel mapping

Khi vận hành nhiều workspace, cần xác nhận bot token và channel ID thuộc cùng workspace. Có thể dùng `auth.test` để xác định workspace và bot user của token, sau đó đối chiếu với workspace chứa channel đích. Không nên chỉ dựa vào tên hiển thị vì app có thể được cài ở nhiều workspace với tên tương tự.

Một bản ghi cấu hình tích hợp có thể gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `workspace_key` | `production` | Chọn bộ secret và channel mapping |
| `bot_user_id` | `U0123456789` | Nhận diện bot sau khi xác minh token |
| `recipient_key` | `support-on-call` | Khóa logic trong ứng dụng |
| `channel_id` | `C0123456789` | Conversation đích trong Slack |
| `channel_type` | `private` | Ghi nhận loại channel và quy trình quyền |
| `membership_verified_at` | thời điểm kiểm tra | Theo dõi lần xác minh gần nhất |

Không lưu bot token trong bản ghi cấu hình này. Chỉ lưu tham chiếu tới secret hoặc tên cấu hình bí mật. Nếu app được gỡ và cài lại, token có thể thay đổi; quy trình triển khai cần cập nhật secret và kiểm tra lại kết nối trước khi bật gửi.

Channel mapping nên có allowlist rõ ràng. Nếu một `recipientKey` chưa được cấu hình, service cần trả lỗi cấu hình và giữ sự kiện để xử lý sau. Không tự động gửi sang channel mặc định vì có thể chuyển cảnh báo hỗ trợ hoặc dữ liệu nhạy cảm sang sai nhóm.

## 10. Gửi thông điệp thử nghiệm sau khi mời bot

Sau khi xác nhận app đã được cài và bot xuất hiện trong channel, hãy gửi một thông điệp thử nghiệm có thể nhận diện, chẳng hạn:

```text
[SLACK-INTEGRATION-TEST] Bot đã được thêm vào channel support-on-call.
```

Nên gửi thử bằng cùng `MethodsClient`, secret và channel mapping mà ứng dụng sẽ dùng. Response thành công từ `chat.postMessage` thường có `ok: true`, `channel` và `ts`. Ghi nhận các giá trị không nhạy cảm này để đối chiếu log và xác nhận thông điệp xuất hiện đúng nơi.

Nếu gửi thử thất bại, phân loại lỗi trước khi thay đổi cấu hình:

| Kết quả | Điều cần kiểm tra |
|---|---|
| `not_in_channel` | Bot chưa tham gia channel hoặc token không có quyền cần thiết |
| `channel_not_found` | Sai channel ID, sai workspace hoặc bot không thể truy cập channel riêng tư |
| `missing_scope` | Thiếu OAuth scope cho method đang gọi |
| `invalid_auth` | Token sai, hết hiệu lực hoặc thuộc app/workspace khác |
| HTTP 429 | Đang vượt rate limit; tôn trọng `Retry-After` |
| HTTP 5xx hoặc timeout | Kiểm tra kết nối và xử lý retry có giới hạn |
| `ok: false` | Đọc trường `error`; HTTP status thành công chưa đủ để đánh dấu gửi thành công |

Không gửi lặp lại liên tục để “thử xem có được không”. Một thông điệp thử nghiệm duy nhất, có event ID và kết quả ghi nhận, giúp kiểm tra rõ hơn và tránh làm channel bị nhiễu.

## 11. Xử lý lỗi membership trong ứng dụng Java/Spring

Khi `chat.postMessage` thất bại, lớp sender nên chuyển mã lỗi Slack thành trạng thái nội bộ có ý nghĩa. Ví dụ:

- `NOT_CONFIGURED`: recipient key không tồn tại trong allowlist.
- `AUTH_FAILED`: token không hợp lệ hoặc không thể xác thực.
- `MISSING_SCOPE`: app thiếu OAuth scope.
- `CHANNEL_ACCESS_DENIED`: bot chưa được mời hoặc không có quyền truy cập channel.
- `RATE_LIMITED`: Slack yêu cầu chờ trước khi gửi tiếp.
- `TRANSIENT_FAILURE`: lỗi mạng hoặc lỗi máy chủ có thể tạm thời.

Không retry vô hạn `CHANNEL_ACCESS_DENIED`, `MISSING_SCOPE` hoặc `AUTH_FAILED`. Đánh dấu thông báo cần sửa cấu hình, ghi lại recipient key, channel ID đã che theo chính sách log và mã lỗi, rồi chuyển cho người quản lý tích hợp xử lý. Sau khi bot được mời hoặc scope được cập nhật, có thể phát lại những sự kiện đang chờ theo quy trình kiểm soát.

Nếu hệ thống có nhiều worker, nên có bước kiểm tra cấu hình khi khởi động hoặc một tác vụ health check định kỳ với tần suất hợp lý. Không cần gọi `conversations.info` trước mỗi `chat.postMessage`; điều đó tăng số request và không loại bỏ được khả năng quyền thay đổi ngay sau lần kiểm tra. Hãy kiểm tra membership khi onboarding, khi thay đổi channel mapping hoặc khi xuất hiện lỗi quyền.

## 12. Checklist bàn giao channel cho môi trường chạy

Trước khi bật thông báo tự động, người triển khai và channel owner nên xác nhận:

- App được cài vào đúng workspace và bot token thuộc workspace đó.
- OAuth scopes đủ cho method gửi đang dùng, không cấp dư quyền.
- Bot đã được thêm vào đúng channel đích; với channel riêng tư, có xác nhận từ thành viên có quyền.
- Channel ID đã được xác minh và ánh xạ đúng với recipient key.
- Secret được lưu trong kho bí mật, có phân quyền đọc và không xuất hiện trong log.
- Gửi thử bằng cấu hình ứng dụng cho kết quả `ok: true` và thông điệp xuất hiện đúng channel.
- Kết quả gửi, channel và timestamp được ghi nhận để truy vết.
- Có người chịu trách nhiệm khi app bị gỡ, bot bị xóa khỏi channel hoặc quyền workspace thay đổi.

Khi channel owner thay đổi quyền, channel bị archive, app được gỡ khỏi workspace hoặc bot bị xóa khỏi channel, tích hợp có thể ngừng gửi. Cần có cách phát hiện lỗi quyền và quy trình khôi phục membership. Channel mapping nên được quản lý cùng cấu hình triển khai để các thay đổi có thể được xem xét và kiểm soát.

## 13. Ví dụ hoàn chỉnh: thêm bot vào channel hỗ trợ

Giả sử ứng dụng Java/Spring gửi cảnh báo khi ticket được nâng mức ưu tiên. Slack app đã được cài vào workspace production với scope `chat:write`. Channel owner mở `#support-on-call`, vào phần chi tiết channel, chọn **Integrations → Add apps**, tìm bot và thêm vào channel. Sau đó owner kiểm tra danh sách thành viên và xác nhận bot xuất hiện.

Nhóm triển khai lấy channel ID của channel này, lưu vào secret/config theo môi trường dưới khóa `SLACK_CHANNEL_SUPPORT_ON_CALL` và ánh xạ recipient key `support-on-call` tới giá trị đó. Ứng dụng dùng bot token từ secret manager để gọi `chat.postMessage`. Khi Slack trả `ok: true`, service lưu `channel` và `ts` cùng event ID. Những cập nhật tiếp theo của ticket có thể dùng timestamp gốc làm `thread_ts` để gom trao đổi vào một thread.

Nếu gửi thất bại với `not_in_channel`, channel owner kiểm tra lại danh sách thành viên và thêm bot nếu bị xóa. Nếu nhận `missing_scope`, người quản trị app cập nhật scope và cài lại app theo quy trình. Nếu nhận `channel_not_found`, nhóm triển khai đối chiếu workspace, channel ID và quyền truy cập channel riêng tư. Sau khi sửa, gửi một thông điệp kiểm tra có kiểm soát rồi mới cho phép worker xử lý hàng đợi thông báo.

Quy trình này giúp mỗi cảnh báo đến đúng nhóm chịu trách nhiệm, đồng thời cung cấp bằng chứng rõ ràng rằng app đã được cài, bot đã tham gia channel và cấu hình Java/Spring đang dùng đúng workspace cùng người nhận.
