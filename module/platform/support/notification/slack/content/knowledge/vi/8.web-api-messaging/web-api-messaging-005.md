# Lưu channel và ts từ phản hồi thành công

Khi gửi message bằng Slack Web API, backend nên lưu lại hai giá trị Slack trả về sau khi chấp nhận message: channel và ts. channel xác định nơi message được tạo; ts là timestamp định danh message trong channel đó. Kết hợp hai giá trị này, ứng dụng có thể tham chiếu message về sau để mở thread, cập nhật hoặc xóa message, lấy permalink và đối soát trạng thái gửi.

Trong module SUPPORT_NOTIFICATION_SLACK, cách gửi phổ biến là gọi chat.postMessage bằng bot token thông qua Slack Java SDK. Việc lưu response phải gắn với installation/workspace phù hợp và chỉ diễn ra khi Slack xác nhận thao tác thành công. Không tự tạo ts bằng đồng hồ của ứng dụng hoặc chỉ lưu tên channel do người dùng nhập.

## 1. Vì sao cần lưu channel và ts?

Khi gọi chat.postMessage, Slack trả về response chứa thông tin message vừa được tạo. Hai trường cần quan tâm là:

- channel: ID của channel nơi Slack đã đăng message.
- ts: timestamp của message vừa được tạo, thường có dạng chuỗi như 1712345678.000200.

Cặp giá trị này là định danh để các thao tác Web API tiếp theo tham chiếu đúng message. Ví dụ:

| Nhu cầu tiếp theo | Dữ liệu cần |
|---|---|
| Cập nhật message bằng chat.update | channel và ts |
| Xóa message bằng chat.delete | channel và ts |
| Lấy liên kết tới message bằng chat.getPermalink | channel và ts |
| Trả lời trong thread | channel và timestamp gốc dùng làm thread_ts |
| Đối soát message đã gửi | Workspace/installation, channel, ts và mã sự kiện nội bộ |

Tên channel như #ops-alerts có thể đổi hoặc không duy nhất giữa các workspace. Nên dùng channel ID trong request và lưu channel ID Slack trả về. Tương tự, timestamp của message chỉ có ý nghĩa trong ngữ cảnh channel/workspace; không nên lưu ts đơn lẻ như một khóa toàn cục.

## 2. Đọc response từ chat.postMessage

Ví dụ tối giản với Slack Java SDK:

~~~java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message));

if (!response.isOk()) {
    throw new SlackMessageException(
            "Slack rejected chat.postMessage: " + response.getError());
}

String actualChannelId = response.getChannel();
String messageTs = response.getTs();

if (actualChannelId == null || actualChannelId.isBlank()
        || messageTs == null || messageTs.isBlank()) {
    throw new SlackMessageException(
            "Slack accepted the request but returned no message identifier");
}

// Persist actualChannelId and messageTs after validating the response.
~~~

Các điểm cần chú ý:

1. Kiểm tra response.isOk() trước khi đọc và lưu định danh message.
2. Dùng response.getChannel() và response.getTs() từ response thành công.
3. Không lưu channelId đầu vào như thể đó là bằng chứng message đã được tạo. Giá trị trả về của Slack là dữ liệu xác nhận message thực tế.
4. Không tạo bản ghi gửi thành công nếu response có ok=false hoặc thiếu định danh cần thiết.
5. Giữ nguyên ts dưới dạng chuỗi. Không chuyển nó sang double, float hoặc kiểu thời gian làm tròn mất phần thập phân.

chat.postMessage có thể trả lỗi nghiệp vụ trong response dù request đã tới Slack. Vì vậy, chỉ kiểm tra HTTP status 200 là chưa đủ; phải kiểm tra trường thành công của response SDK. Khi SDK ném exception do lỗi HTTP, mạng hoặc rate limit, xử lý theo loại lỗi tương ứng và không giả định đã có message mới.

Bot token cần có scope gửi message phù hợp, thường là chat:write, và bot phải có quyền truy cập channel đích. Lưu channel và ts không thay thế việc kiểm tra scope hoặc membership.

## 3. Lưu timestamp dưới dạng chuỗi

Slack timestamp thường được biểu diễn dưới dạng chuỗi có phần giây và phần thập phân, ví dụ 1712345678.000200. Phần thập phân có ý nghĩa trong định danh message. Nếu chuyển sang kiểu số dấu phẩy động, ứng dụng có thể làm tròn hoặc thay đổi biểu diễn khiến API không nhận đúng message.

Nên lưu ts trong database bằng kiểu chuỗi như VARCHAR(32). Không dùng float hoặc double. Nếu hệ thống dùng kiểu decimal, phải bảo đảm giữ chính xác toàn bộ chữ số và vẫn chuyển lại đúng chuỗi khi gọi Slack; trong phần lớn ứng dụng, chuỗi là lựa chọn đơn giản và an toàn.

Ví dụ schema rút gọn:

~~~sql
CREATE TABLE slack_message (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    message_ts VARCHAR(32) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    message_kind VARCHAR(30) NOT NULL,
    thread_root_ts VARCHAR(32),
    send_status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, channel_id, message_ts),
    UNIQUE (workspace_id, event_id)
);
~~~

Cú pháp identity có thể cần điều chỉnh theo hệ quản trị cơ sở dữ liệu. Điểm quan trọng là:

- workspace_id phân biệt các installation/workspace.
- channel_id và message_ts cùng định danh message Slack.
- event_id là mã sự kiện nội bộ để ứng dụng chống enqueue cùng một sự kiện nhiều lần.
- thread_root_ts lưu timestamp của message gốc nếu bản ghi là một reply.
- send_status thể hiện trạng thái gửi ở phía ứng dụng.

Nếu một sự kiện nghiệp vụ có thể tạo nhiều message, thay unique constraint trên event_id bằng một khóa phù hợp hơn, chẳng hạn (workspace_id, event_id, destination_key). Ràng buộc phải phản ánh đúng quy tắc nghiệp vụ; không dùng một khóa duy nhất khiến các thông báo hợp lệ bị loại nhầm.

## 4. Lưu message sau khi Slack xác nhận thành công

Có thể tách trách nhiệm thành ba phần: sender gọi Slack, repository lưu định danh và service điều phối trạng thái. Ví dụ sau minh họa luồng đồng bộ đơn giản:

~~~java
@Service
public class SlackMessageService {
    private final MethodsClient methods;
    private final SlackMessageRepository repository;

    public SlackMessageService(
            MethodsClient methods,
            SlackMessageRepository repository) {
        this.methods = methods;
        this.repository = repository;
    }

    public SlackMessageRecord send(
            String workspaceId,
            String eventId,
            String channelId,
            String text) throws SlackApiException, IOException {

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text));

        if (!response.isOk()) {
            throw new SlackMessageException(response.getError());
        }

        String actualChannelId = response.getChannel();
        String messageTs = response.getTs();

        if (actualChannelId == null || actualChannelId.isBlank()
                || messageTs == null || messageTs.isBlank()) {
            throw new SlackMessageException("Missing channel or ts in Slack response");
        }

        SlackMessageRecord record = new SlackMessageRecord(
                workspaceId,
                eventId,
                actualChannelId,
                messageTs,
                null,
                "SENT");

        return repository.save(record);
    }
}
~~~

SlackMessageRecord và SlackMessageRepository là kiểu dữ liệu nội bộ minh họa. Trong ứng dụng thực tế, cần bổ sung validation, xử lý exception của SDK và transaction cho thao tác lưu. Không ghi bot token hoặc toàn bộ request/response chứa dữ liệu nhạy cảm vào log.

Ví dụ này dễ hiểu nhưng có một giới hạn phân tán: Slack có thể đã tạo message thành công, sau đó database gặp lỗi khi lưu record. Khi đó message tồn tại trên Slack nhưng ứng dụng chưa có channel/ts để tham chiếu. Nếu gọi lại một cách mù quáng, backend có thể tạo message trùng.

Với luồng production, nên lưu ý trạng thái gửi và khả năng đối soát thay vì giả định một transaction database có thể bao trùm cả Slack và database.

## 5. Dùng outbox để theo dõi trạng thái gửi

Với hệ thống thông báo có queue hoặc nhiều worker, có thể tạo bản ghi outbox trong cùng transaction với sự kiện nghiệp vụ. Worker đọc outbox, gửi message tới Slack rồi lưu response.

Luồng tổng quát:

~~~mermaid
sequenceDiagram
    participant Biz as Nghiệp vụ
    participant DB as Database
    participant Worker as Slack worker
    participant Slack
    Biz->>DB: Ghi nghiệp vụ và outbox PENDING
    Worker->>DB: Nhận outbox event
    Worker->>Slack: chat.postMessage
    alt Slack trả ok=true cùng channel và ts
        Slack-->>Worker: channel, ts
        Worker->>DB: Lưu channel, ts và trạng thái SENT
    else Slack trả lỗi rõ ràng
        Slack-->>Worker: error
        Worker->>DB: Lưu mã lỗi và trạng thái FAILED/RETRY
    else Timeout hoặc mất response
        Slack-->>Worker: Response không xác định
        Worker->>DB: Đánh dấu UNKNOWN để đối soát
    end
~~~

Một tập trạng thái nội bộ có thể là:

| Trạng thái | Ý nghĩa |
|---|---|
| PENDING | Sự kiện đã được ghi nhận, đang chờ gửi |
| SENDING | Worker đang thực hiện lời gọi Slack |
| SENT | Slack trả thành công và channel/ts đã được lưu |
| RETRY | Lỗi tạm thời, đủ điều kiện thử lại theo chính sách |
| FAILED | Lỗi không thể tự khắc phục như payload sai hoặc thiếu quyền |
| UNKNOWN | Request có thể đã được Slack xử lý nhưng backend không nhận được kết quả chắc chắn |

Các trạng thái trên do ứng dụng định nghĩa, không phải trạng thái Slack trả về. Cập nhật outbox và message record trong database nên dùng transaction. Không giữ transaction database mở trong lúc chờ HTTP response lâu; worker có thể đánh dấu SENDING trước, gọi Slack ngoài transaction, rồi mở transaction khác để lưu kết quả.

Ngay cả với outbox, không thể mặc định đạt exactly-once giữa database và Slack. Nếu Slack đã đăng message nhưng worker chết trước khi lưu ts, lần xử lý lại có thể tạo message thứ hai. Hãy thiết kế đối soát cho trạng thái UNKNOWN, giới hạn retry và gắn mã sự kiện nội bộ vào message khi phù hợp. Không khẳng định Slack đã cung cấp idempotency key cho chat.postMessage nếu API đang dùng không hỗ trợ cơ chế đó.

## 6. Dùng channel và ts để trả lời trong thread

Khi gửi message gốc, response trả về channel và ts. Với message mới ở cấp channel, timestamp trả về chính là timestamp gốc để dùng làm thread_ts khi gửi reply.

Ví dụ gửi message gốc và lưu record:

~~~java
ChatPostMessageResponse parentResponse = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text("Incident INC-4821: database connection failed"));

if (!parentResponse.isOk()) {
    throw new SlackMessageException(parentResponse.getError());
}

String parentChannel = parentResponse.getChannel();
String parentTs = parentResponse.getTs();

repository.saveParent(
        workspaceId,
        eventId,
        parentChannel,
        parentTs);
~~~

Sau đó, khi có cập nhật sự cố, dùng lại channel ID và timestamp gốc:

~~~java
ChatPostMessageResponse replyResponse = methods.chatPostMessage(request -> request
        .channel(parentChannel)
        .threadTs(parentTs)
        .text("Database connection restored; monitoring continues."));

if (!replyResponse.isOk()) {
    throw new SlackMessageException(replyResponse.getError());
}

String replyChannel = replyResponse.getChannel();
String replyTs = replyResponse.getTs();

repository.saveReply(
        workspaceId,
        updateEventId,
        replyChannel,
        replyTs,
        parentTs);
~~~

Có hai timestamp khác nhau cần phân biệt:

- parentTs là timestamp message gốc của thread, được truyền vào thread_ts.
- replyTs là timestamp của reply vừa tạo, được Slack trả về trong response của lời gọi gửi reply.

Nếu sau này cần thêm reply vào cùng thread, tiếp tục dùng parentTs làm thread_ts, không dùng timestamp của reply trước đó trừ khi sản phẩm chủ ý tạo một thread mới bắt đầu từ message đó. Với reply lồng trong một thread thông thường, các reply cùng tham chiếu message gốc.

Nên lưu cả thread_root_ts và message_ts trong record reply. Nếu chỉ lưu timestamp reply, backend có thể không biết thread gốc cần dùng cho lần cập nhật tiếp theo.

## 7. Cập nhật hoặc xóa message đã lưu

Khi đã có channel và ts, ứng dụng có thể gọi các phương thức quản lý message:

~~~java
ChatUpdateResponse updateResponse = methods.chatUpdate(request -> request
        .channel(record.channelId())
        .ts(record.messageTs())
        .text("Incident INC-4821 has been resolved"));

if (!updateResponse.isOk()) {
    throw new SlackMessageException(updateResponse.getError());
}
~~~

Tương tự, xóa message dùng đúng cặp định danh:

~~~java
ChatDeleteResponse deleteResponse = methods.chatDelete(request -> request
        .channel(record.channelId())
        .ts(record.messageTs()));

if (!deleteResponse.isOk()) {
    throw new SlackMessageException(deleteResponse.getError());
}
~~~

Tên lớp response và cách import có thể khác theo phiên bản Slack Java SDK. Các ví dụ minh họa cách truyền channel và ts; cần kiểm tra API của phiên bản dependency trong dự án. Bot token phải có scope phù hợp và Slack có thể giới hạn việc sửa/xóa theo người gửi, channel và chính sách hiện hành.

Nếu muốn tạo permalink, gọi chat.getPermalink với channel và message_ts tương ứng. Lưu permalink như dữ liệu tiện ích nếu sản phẩm cần hiển thị liên kết trong giao diện, nhưng vẫn giữ cặp channel/ts làm định danh message gốc.

## 8. Chọn đúng record trong hệ thống nhiều workspace

Nếu ứng dụng gửi thông báo cho nhiều workspace, không thể tìm message chỉ bằng channel_id và ts nếu dữ liệu được quản lý tập trung mà không có ngữ cảnh installation. Hãy lưu workspace_id hoặc định danh enterprise tương ứng cùng message.

Một truy vấn tra cứu nên dùng đủ khóa:

~~~sql
SELECT workspace_id, channel_id, message_ts, thread_root_ts, send_status
FROM slack_message
WHERE workspace_id = :workspaceId
  AND channel_id = :channelId
  AND message_ts = :messageTs;
~~~

Khi xử lý event từ một workspace, xác định installation đã xác thực trước rồi mới tra record trong workspace đó. Không cho client bên ngoài tùy ý gửi workspace_id, channel_id và ts để backend thao tác bằng token của một workspace khác. Kiểm tra quyền truy cập record và installation ở tầng service.

Nếu channel được lưu theo cấu hình định tuyến, có thể lưu thêm destination_key như OPS hoặc RELEASE. Đây là khóa nội bộ giúp hiểu vì sao message được gửi tới channel đó; không thay thế channel ID Slack trả về.

## 9. Xử lý lỗi trước khi lưu channel và ts

Chỉ lưu response thành công. Phân loại các tình huống thường gặp:

| Tình huống | Có lưu channel/ts thành công? | Hướng xử lý |
|---|---|---|
| response.isOk() và có đủ channel, ts | Có | Lưu record trạng thái SENT |
| response.isOk() là false | Không | Lưu mã lỗi, phân loại lỗi và quyết định retry |
| SDK ném lỗi xác thực hoặc thiếu scope | Không | Kiểm tra token, scope và installation |
| HTTP 429 hoặc rate limit exception | Không | Tôn trọng Retry-After, lên lịch gửi lại |
| Timeout sau khi POST | Chưa rõ | Đánh dấu UNKNOWN, đối soát trước khi gửi lại |
| Response thành công nhưng thiếu định danh | Không đánh dấu SENT | Ghi nhận bất thường và điều tra response/SDK |

Khi retry lỗi tạm thời, dùng backoff có giới hạn và jitter. Khi Slack trả HTTP 429, tôn trọng Retry-After. Không retry lỗi payload, thiếu scope hoặc bot không có quyền channel mà chưa sửa nguyên nhân.

Nếu response thành công nhưng database lưu thất bại, cần có log vận hành chứa mã sự kiện và thông tin chẩn đoán đã làm sạch để đối soát. Không ghi token, webhook URL hoặc toàn bộ message nhạy cảm. Trường hợp không có ts để tra cứu, không tự dựng timestamp từ thời gian hiện tại.

## 10. Kiểm thử việc lưu channel và ts

Nên tách lớp gọi Slack khỏi lớp lưu dữ liệu để kiểm thử response mapping mà không cần workspace thật. Mock MethodsClient hoặc bọc Slack SDK bằng interface nội bộ để có thể trả về các tình huống khác nhau.

Các ca kiểm thử quan trọng:

- Khi response ok=true, repository nhận đúng channel và ts từ response.
- Khi ok=false, không tạo record SENT và không lưu ts giả.
- Khi response thiếu channel hoặc ts, ứng dụng không đánh dấu gửi thành công.
- Timestamp được lưu nguyên vẹn dưới dạng chuỗi, bao gồm phần thập phân.
- Message ở cấp channel lưu thread_root_ts bằng ts của message gốc.
- Reply lưu message_ts của reply và giữ thread_root_ts của message cha.
- Lần reply tiếp theo sử dụng thread_root_ts làm thread_ts.
- Khóa duy nhất ngăn cùng event tạo record trùng trong ứng dụng.
- Workspace ID được lưu và dùng khi tra record ở hệ thống đa workspace.
- Lỗi database sau khi Slack trả thành công được ghi nhận để đối soát, không bị hiểu nhầm là Slack chắc chắn chưa đăng message.
- Lỗi 429, timeout, lỗi xác thực và thiếu scope được phân loại đúng.

Ví dụ unit test cho mapping response có thể kiểm tra bằng mock repository và một adapter Slack nội bộ. Không nên để test phụ thuộc vào token thật hoặc gửi message vào channel production.

## 11. Quan sát và bảo vệ dữ liệu message

Log nên chứa mã sự kiện nội bộ, workspace ID, channel ID nếu chính sách cho phép, message timestamp, trạng thái gửi và thời gian xử lý. Channel ID và timestamp thường không phải secret như access token, nhưng vẫn là dữ liệu vận hành cần được bảo vệ theo chính sách của hệ thống.

Không ghi bot token, OAuth refresh token, client secret hoặc Signing Secret vào log. Cũng cần cân nhắc nội dung message vì cảnh báo có thể chứa thông tin khách hàng hoặc dữ liệu nội bộ. Có thể ghi mã sự kiện thay cho toàn bộ body và chỉ lưu nội dung message khi có yêu cầu nghiệp vụ rõ ràng.

Theo dõi các chỉ số:

- Số lời gọi chat.postMessage thành công và thất bại.
- Số record SENT, RETRY, FAILED và UNKNOWN.
- Độ trễ từ lúc phát sinh event đến lúc Slack chấp nhận message.
- Số message không có record định danh sau khi gửi.
- Số lần gửi trùng được phát hiện trong đối soát.
- Tỷ lệ lỗi theo workspace, destination và mã lỗi Slack.

Một record SENT có nghĩa Slack đã chấp nhận request và ứng dụng đã lưu định danh message. Nó không chứng minh người nhận đã đọc hoặc xử lý thông báo.

## 12. Checklist trước khi đưa vào sử dụng

- [ ] Chỉ lưu channel và ts sau khi response.isOk() là true.
- [ ] Lấy channel và ts từ response Slack, không tự tạo hoặc chỉ dùng giá trị request.
- [ ] Lưu ts dưới dạng chuỗi để giữ nguyên độ chính xác.
- [ ] Định danh record bằng workspace, channel và message timestamp.
- [ ] Lưu event_id nội bộ để hỗ trợ chống enqueue trùng và đối soát.
- [ ] Với reply, lưu cả timestamp reply và timestamp gốc của thread.
- [ ] Dùng thread_root_ts làm thread_ts cho các reply tiếp theo.
- [ ] Không đánh dấu SENT khi response lỗi hoặc thiếu định danh.
- [ ] Có xử lý timeout/UNKNOWN và lỗi database sau khi Slack đã nhận message.
- [ ] Có retry giới hạn, backoff và xử lý Retry-After.
- [ ] Có kiểm thử response mapping, persistence, thread và nhiều workspace.
- [ ] Không ghi token hoặc payload nhạy cảm vào log.

Lưu đúng channel và ts giúp backend quản lý message Slack xuyên suốt vòng đời của một thông báo. Khi kết hợp response validation, lưu trữ bền vững, khóa workspace rõ ràng và xử lý trạng thái chưa xác định, ứng dụng Java/Spring có thể tiếp tục cập nhật hoặc trả lời đúng thread mà không phải đoán message nào đã được tạo.
