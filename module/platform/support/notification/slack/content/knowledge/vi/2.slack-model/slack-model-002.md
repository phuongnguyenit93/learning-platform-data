# Channel công khai, channel riêng tư và hội thoại trực tiếp

Trong hệ thống thông báo Slack cho ứng dụng Java/Spring, chọn đúng nơi nhận cũng quan trọng như tạo đúng nội dung thông báo. Một cảnh báo vận hành có thể cần xuất hiện ở channel chung để cả nhóm cùng xử lý; một sự cố bảo mật cần được gửi vào channel riêng tư có giới hạn thành viên; còn một nhắc việc có người phụ trách cụ thể có thể phù hợp với tin nhắn trực tiếp (DM).

Bài học này thuộc chương **Mô hình Slack** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo bằng Incoming Webhooks, Web API, Slack SDK và Block Kit, bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là hiểu ba loại đích nhận phổ biến, các điều kiện truy cập của chúng và cách chọn API phù hợp trong ứng dụng Java/Spring.

Sau bài học, bạn có thể:

- Phân biệt channel công khai, channel riêng tư và hội thoại trực tiếp trong Slack.
- Giải thích vì sao bot có thể gửi được vào channel này nhưng bị từ chối ở channel khác.
- Lựa chọn Incoming Webhook hoặc Web API dựa trên yêu cầu định tuyến.
- Lưu và sử dụng đúng conversation ID, user ID và `thread_ts`.
- Thiết kế xử lý lỗi quyền, rate limit và kiểm thử cho từng loại đích nhận.

## 1. Slack tổ chức nơi nhận dưới dạng conversation

Trong giao diện Slack, người dùng nhìn thấy channel có tên như `#support-alerts`, cuộc trò chuyện với một người và nhóm DM. Ở tầng API, các nơi trao đổi này được biểu diễn bằng các conversation. Những phương thức như `chat.postMessage` nhận ID của conversation làm đích gửi; chúng không cần biết ứng dụng đang hiển thị tên channel hay tên người nhận.

Các loại conversation thường gặp:

| Loại | Ý nghĩa | Quyền truy cập |
|---|---|---|
| Public channel | Channel công khai trong workspace, thường có tên bắt đầu bằng `#` | Thành viên workspace có thể tìm thấy và tham gia, tùy chính sách workspace |
| Private channel | Channel dành cho nhóm thành viên được mời | Chỉ thành viên được phép xem nội dung và tham gia trao đổi |
| Direct message (IM) | Cuộc trò chuyện trực tiếp giữa bot và một người dùng, hoặc giữa người dùng với nhau | Những người tham gia cuộc trò chuyện |
| Group direct message (MPIM) | Cuộc trò chuyện trực tiếp với nhiều người | Những người tham gia nhóm DM |

Slack dùng nhóm API `conversations.*` để làm việc với các loại conversation. Ví dụ, `conversations.list` có thể liệt kê các loại `public_channel`, `private_channel`, `im` và `mpim` nếu token có đủ quyền tương ứng. `conversations.info` lấy thông tin một conversation; `conversations.open` mở hoặc tìm conversation trực tiếp với người dùng.

Hãy phân biệt ba loại định danh sau:

- `channel_id` hoặc `conversation_id`: xác định nơi nhận thông báo. Với API gửi tin, trường `channel` của `chat.postMessage` nhận ID này, kể cả khi đích là DM.
- `user_id`: xác định một người dùng trong workspace. Khi mở DM, ứng dụng truyền user ID vào `conversations.open`; sau đó dùng conversation ID mà Slack trả về để gửi tin.
- `thread_ts`: timestamp của tin nhắn gốc trong conversation, dùng để gửi câu trả lời vào thread của tin đó.

Không dùng tên hiển thị như `#support-alerts` làm khóa lưu trữ lâu dài. Tên channel có thể thay đổi; ứng dụng nên lưu conversation ID trong cấu hình hoặc kho dữ liệu của mình. ID là giá trị opaque: không viết logic nghiệp vụ dựa trên tiền tố của ID để đoán channel là công khai, riêng tư hay DM.

## 2. Channel công khai

Channel công khai phù hợp với thông báo mà nhiều thành viên trong workspace cần tìm thấy, theo dõi và cùng xử lý. Ví dụ:

- `#support-alerts`: cảnh báo lỗi dịch vụ cần đội hỗ trợ theo dõi.
- `#deployments`: thông báo triển khai và kết quả phát hành.
- `#incident-updates`: cập nhật sự cố mà nhiều nhóm có trách nhiệm phối hợp.

Thành viên workspace thường có thể tìm thấy và tham gia channel công khai, nhưng chính sách quản trị của workspace vẫn có thể giới hạn một số thao tác. Bot cũng cần có quyền phù hợp. Với Web API, ứng dụng thường dùng bot token có scope `chat:write` và bảo đảm bot đã tham gia channel. Nếu cần gửi vào channel công khai mà bot chưa tham gia, scope bổ sung `chat:write.public` có thể cho phép đăng tin mà không cần bot tham gia trước. Scope này chỉ áp dụng cho channel công khai; nó không cấp quyền vào channel riêng tư.

Nếu bot cần tham gia channel công khai, có thể dùng `conversations.join` với conversation ID và scope phù hợp. Một lựa chọn khác là mời bot vào channel bằng giao diện Slack. Sau khi tham gia, ứng dụng nên lưu ID của channel đã được xác nhận thay vì tra cứu lại theo tên trong mỗi lần gửi.

Không nên gửi mọi sự kiện vào một channel công khai. Chỉ đưa vào đó các thông tin mà nhóm người đọc rộng có quyền xem và có khả năng hành động. Log chi tiết, dữ liệu khách hàng, token, thông tin xác thực hoặc nội dung sự cố bị giới hạn truy cập không nên xuất hiện trong channel chung.

## 3. Channel riêng tư

Channel riêng tư dành cho một nhóm thành viên được mời. Người không thuộc channel không thể tự tìm thấy hoặc đọc nội dung của channel như với channel công khai. Đây là lựa chọn phù hợp cho các luồng như:

- Cảnh báo bảo mật chỉ dành cho nhóm ứng phó sự cố.
- Thông tin vận hành nội bộ cần giới hạn người xem.
- Trao đổi xử lý sự cố có dữ liệu nhạy cảm ở mức được chính sách nội bộ cho phép.

Bot phải được mời vào channel riêng tư trước khi có thể gửi tin ở đó. Scope `chat:write.public` không bỏ qua yêu cầu thành viên và không cấp quyền truy cập channel riêng tư. Nếu bot không phải thành viên, Slack có thể trả lỗi `not_in_channel` hoặc cho biết conversation không khả dụng với token hiện tại.

Quy trình cấu hình nên có bước xác nhận quyền truy cập:

1. Quản trị viên hoặc thành viên có quyền mời ứng dụng bot vào channel riêng tư.
2. Lấy conversation ID của channel từ cấu hình đã được xác nhận hoặc từ API với scope đọc phù hợp.
3. Gửi một thông báo kiểm thử không chứa dữ liệu nhạy cảm.
4. Chỉ bật tuyến thông báo chính thức sau khi xác nhận bot gửi được và channel có đúng nhóm thành viên.

Khi thành viên bị xóa khỏi channel hoặc channel bị lưu trữ, quyền gửi có thể thay đổi. Vì vậy, lỗi quyền cần được ghi nhận và chuyển thành trạng thái cấu hình cần xử lý; không tự động chuyển cảnh báo sang channel công khai. Chuyển sang một đích rộng hơn có thể làm lộ thông tin cho người không được phép xem.

Channel riêng tư giúp giới hạn người tham gia, nhưng không thay thế chính sách phân loại dữ liệu của tổ chức. Ứng dụng vẫn phải loại bỏ token, mật khẩu và bí mật khỏi nội dung tin nhắn, đồng thời tuân thủ quy định lưu trữ và truy cập dữ liệu của workspace.

## 4. Hội thoại trực tiếp (DM)

DM là cuộc trò chuyện trực tiếp với một người dùng. Trong Slack API, DM một-một thường được biểu diễn bằng conversation loại `im`. Một nhóm DM nhiều người thường được biểu diễn bằng `mpim`. Chúng khác channel riêng tư ở cách hình thành và sử dụng: DM thường phục vụ trao đổi trực tiếp hoặc nhóm nhỏ theo ngữ cảnh, còn private channel là không gian cộng tác có tên và thành viên được quản lý.

DM phù hợp khi một thông báo có người nhận rõ ràng, chẳng hạn:

- Nhắc người trực ca về cảnh báo cần xác nhận.
- Báo cho người phụ trách biết một tác vụ đã thất bại.
- Gửi kết quả riêng cho người đã đăng ký nhận loại thông báo đó.

Với bot token và scope phù hợp, ứng dụng có thể gọi `conversations.open` với user ID để mở hoặc lấy DM conversation, rồi gọi `chat.postMessage` với conversation ID được trả về. Scope `chat:write` dùng để gửi tin; thao tác mở DM có thể cần scope `im:write`. Hãy kiểm tra danh sách scope theo đúng phương thức và loại token ứng dụng đang sử dụng. Nếu thêm scope sau khi cài đặt ứng dụng, cần cài đặt lại ứng dụng vào workspace để token được cấp các quyền mới.

Không truyền user ID trực tiếp vào trường `channel` của `chat.postMessage` khi mục tiêu là gửi DM. Hãy mở conversation trước và sử dụng ID conversation trả về. Cách này cũng giúp ứng dụng xử lý rõ trường hợp không mở được DM hoặc người dùng không còn khả dụng.

DM không phải lựa chọn mặc định cho mọi cảnh báo. Gửi quá nhiều tin riêng lẻ gây nhiễu, khó chia sẻ ngữ cảnh và khiến đội ngũ mất khả năng quan sát chung. Chỉ gửi DM khi có người nhận chịu trách nhiệm cụ thể hoặc người dùng đã chọn nhận thông báo cá nhân; các sự kiện cần phối hợp thường nên đi vào channel phù hợp.

## 5. Chọn đích nhận và định tuyến thông báo

Một ứng dụng thông báo nên chuyển sự kiện nghiệp vụ thành một đích nhận đã được cấu hình. Ví dụ, ứng dụng có thể ánh xạ loại sự kiện sang conversation ID:

| Sự kiện | Đích nhận đề xuất | Lý do |
|---|---|---|
| Dịch vụ có lỗi nhưng vẫn hoạt động | Channel hỗ trợ công khai | Nhóm vận hành cần cùng theo dõi |
| Phát hiện sự cố bảo mật | Channel bảo mật riêng tư | Giới hạn người xem theo vai trò |
| Tác vụ của một nhân viên cần xác nhận | DM của người phụ trách | Người nhận và hành động đã rõ |
| Cập nhật tiến độ cho một sự cố đang xử lý | Thread của thông báo gốc | Giữ các cập nhật cùng ngữ cảnh, giảm tin rời rạc |

Có thể quản lý tuyến gửi bằng cấu hình Spring:

```yaml
slack:
  destinations:
    support-alerts: ${SLACK_CHANNEL_SUPPORT_ALERTS}
    security-incidents: ${SLACK_CHANNEL_SECURITY_INCIDENTS}
```

Trong đó, giá trị biến môi trường là conversation ID đã được xác nhận. Tên khóa `support-alerts` và `security-incidents` là định danh nghiệp vụ nội bộ của ứng dụng, không phải tên channel được gửi trực tiếp lên Slack. Khi khởi động hoặc khi quản trị viên thay đổi cấu hình, ứng dụng có thể kiểm tra các ID này và ghi nhận trạng thái tuyến gửi.

Trước khi gửi, bộ định tuyến nên xác định:

1. Loại sự kiện và mức độ ưu tiên.
2. Nhóm người cần nhận thông báo.
3. Conversation ID tương ứng và loại conversation dự kiến.
4. Bot đã có quyền gửi tới đích đó hay chưa.
5. Tin mới cần tạo một thông báo gốc hay trả lời vào thread hiện có.

Nếu cấu hình chứa ID của channel riêng tư nhưng bot chưa được mời vào đó, bộ định tuyến nên báo lỗi cấu hình hoặc quyền truy cập. Không tự suy ra một channel khác để gửi thay thế.

## 6. Chọn Incoming Webhook hay Web API

Incoming Webhook và Web API đều có thể gửi nội dung Slack, nhưng cách chọn đích nhận khác nhau.

**Incoming Webhook** gắn với một conversation được chọn khi cấu hình webhook cho ứng dụng. URL webhook là bí mật và đại diện cho quyền gửi tới đích đó. Mỗi lần gọi webhook, ứng dụng gửi payload tới URL đã cấu hình; không dùng cùng một URL như một API tổng quát để tùy ý chọn channel cho từng sự kiện. Nếu hệ thống có nhiều đích cố định, có thể cấu hình webhook riêng cho từng đích và quản lý từng URL như một secret riêng.

Webhook phù hợp với luồng đơn giản, có đích nhận cố định. Payload có thể chứa `text`, `blocks` và `thread_ts` khi cần trả lời vào thread của conversation đã gắn với webhook. Ví dụ cấu trúc payload:

```json
{
  "text": "Dịch vụ payment-api vừa phát sinh lỗi.",
  "thread_ts": "1732100000.000100",
  "blocks": []
}
```

**Web API** phù hợp khi ứng dụng phải định tuyến động tới nhiều channel, channel riêng tư hoặc DM. Với `chat.postMessage`, ứng dụng truyền conversation ID vào trường `channel`. Muốn gửi DM, ứng dụng mở DM bằng `conversations.open` trước. Muốn gửi vào private channel, bot phải là thành viên của channel đó. Với channel công khai, có thể dùng `chat:write.public` nếu thiết kế yêu cầu bot đăng tin mà không tham gia channel.

Web API cũng phù hợp khi ứng dụng cần kết hợp các thao tác quản lý conversation, kiểm tra thông tin channel hoặc làm việc với thread. Dù dùng cách nào, Block Kit chỉ quyết định cách trình bày nội dung; nó không cấp quyền truy cập và không thay đổi đích nhận.

## 7. Gửi tin bằng Slack Java SDK trong Spring

Ứng dụng Java có thể dùng Slack Java SDK để gọi Web API. Khai báo dependency `slack-api-client` với phiên bản SDK được dự án quản lý:

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>${slack-sdk.version}</version>
</dependency>
```

Lưu bot token trong biến môi trường hoặc secret manager. Không ghi token trực tiếp vào source code, file cấu hình được commit hoặc log.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Tạo `MethodsClient` dùng chung thông qua Spring bean:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackConfiguration {
    @Bean
    MethodsClient slackMethods(
            @Value("${slack.bot-token}") String botToken) {
        return Slack.getInstance().methods(botToken);
    }
}
```

Service dưới đây gửi tin vào conversation đã được bộ định tuyến chọn. Tham số `parentTs` có thể để trống nếu cần tạo tin nhắn mới; nếu có giá trị, tin nhắn sẽ trả lời trong thread của tin gốc thuộc cùng conversation.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public String postMessage(
            String conversationId,
            String text,
            String parentTs) throws IOException, SlackApiException {

        ChatPostMessageRequest.Builder request =
                ChatPostMessageRequest.builder()
                        .channel(conversationId)
                        .text(text);

        if (parentTs != null && !parentTs.isBlank()) {
            request.threadTs(parentTs);
        }

        ChatPostMessageResponse response =
                methods.chatPostMessage(request.build());

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }

        return response.getTs();
    }
}
```

Ứng dụng nên lấy `conversationId` từ cấu hình hoặc kết quả `conversations.open`, không nhận một tên channel tùy ý từ nội dung sự kiện rồi gửi thẳng. Giá trị `ts` của phản hồi gửi thành công có thể được lưu để các cập nhật tiếp theo trả lời đúng thread. Khi dùng Block Kit, hãy cung cấp nội dung `text` dự phòng có ý nghĩa để người đọc vẫn hiểu thông báo khi client hoặc công cụ hỗ trợ không trình bày đầy đủ blocks.

## 8. Thread giữ các cập nhật trong cùng ngữ cảnh

Thread là chuỗi trả lời gắn với một tin nhắn gốc bên trong conversation. Nó không phải một loại channel mới và không thay đổi quyền thành viên của channel.

Khi gửi thông báo đầu tiên, Slack trả về timestamp `ts`. Lưu timestamp này cùng conversation ID và mã sự kiện nội bộ. Khi có cập nhật cho cùng sự cố, gửi tin mới với:

- `channel`: đúng conversation ID của thông báo gốc.
- `thread_ts`: timestamp `ts` của tin nhắn gốc.

`thread_ts` phải thuộc chính conversation được truyền trong `channel`. Không lấy timestamp của tin ở channel này để trả lời trong channel khác. Với Incoming Webhook, trường `thread_ts` cũng phải trỏ tới tin nhắn trong conversation mà webhook được gắn với.

Ví dụ, một cảnh báo sự cố có thể tạo tin gốc trong `#incident-updates`; các lần cập nhật trạng thái, người xử lý và thời điểm khôi phục được gửi thành các câu trả lời trong thread đó. Cách làm này giúp người đọc theo dõi toàn bộ tiến trình tại một nơi và hạn chế việc channel bị lấp đầy bởi nhiều tin rời rạc.

## 9. Xử lý lỗi quyền và lỗi gửi

Khi Slack từ chối gửi tin, hãy phân biệt lỗi cấu hình, lỗi quyền và lỗi tạm thời. Một số lỗi thường gặp:

| Lỗi hoặc trạng thái | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `not_in_channel` | Bot chưa tham gia channel | Với channel công khai, cho bot tham gia; với channel riêng tư, mời bot vào channel rồi thử lại |
| `channel_not_found` | Conversation ID sai, không còn tồn tại hoặc token không có quyền nhìn thấy | Kiểm tra workspace, ID và quyền truy cập; không tự chuyển sang đích khác |
| `missing_scope` | Token thiếu scope cần cho phương thức đang gọi | Bổ sung scope tối thiểu, cài đặt lại ứng dụng và cấp token mới nếu cần |
| `invalid_auth` | Token không hợp lệ, hết hiệu lực hoặc cấu hình sai | Kiểm tra secret và quy trình cấp token; không ghi token vào log |
| `is_archived` | Channel đã được lưu trữ | Cập nhật cấu hình sang conversation hợp lệ sau khi được người quản trị xác nhận |
| HTTP `429` | Slack đang giới hạn tốc độ gọi API | Tôn trọng header `Retry-After` trước khi gửi lại |
| HTTP `5xx` hoặc lỗi mạng | Dịch vụ hoặc đường truyền gặp sự cố tạm thời | Retry có giới hạn với backoff và jitter |

Với Incoming Webhook, cần kiểm tra cả mã HTTP và phần thân phản hồi. Phản hồi webhook có thể là văn bản ngắn thay vì JSON; không giả định mọi lỗi đều có cấu trúc JSON giống Web API. Nếu webhook trả lỗi do URL, channel hoặc quyền, hãy sửa cấu hình trước khi gửi lại.

Không retry vô hạn các lỗi xác thực, thiếu scope, sai ID hoặc thiếu thành viên. Những lỗi này cần hành động sửa cấu hình hoặc quyền. Đặc biệt, không ghi bot token hay toàn bộ Incoming Webhook URL vào log, exception message hoặc dữ liệu theo dõi có thể được nhiều người truy cập.

## 10. Rate limit, retry và chống gửi trùng

Slack áp dụng giới hạn tốc độ theo phương thức và ngữ cảnh gửi. Khi Web API trả HTTP `429`, ứng dụng cần đọc `Retry-After` và chờ ít nhất khoảng thời gian được chỉ định trước khi thử lại. Không cố định một khoảng chờ tùy ý rồi bỏ qua header của Slack.

Với lỗi tạm thời như `5xx` hoặc lỗi kết nối, có thể dùng exponential backoff kèm jitter và giới hạn số lần thử. Một hàng đợi theo workspace hoặc theo conversation giúp điều tiết lưu lượng và tránh dồn quá nhiều thông báo vào cùng một channel. Khi vượt số lần thử, lưu thông báo vào hàng chờ lỗi để vận hành có thể xem xét và phát lại có kiểm soát.

Timeout cần được xử lý cẩn thận: request có thể đã tới Slack và tin nhắn có thể đã được đăng, nhưng ứng dụng không nhận được phản hồi. Nếu gửi lại ngay, người dùng có thể nhìn thấy hai tin giống nhau. Hãy gắn một `event_id` duy nhất cho sự kiện trong hệ thống của bạn, lưu trạng thái gửi trong outbox và lưu `ts` khi nhận được phản hồi thành công. Với kết quả timeout chưa xác định, áp dụng quy trình đối soát hoặc retry có kiểm soát; không giả định Slack cung cấp cơ chế idempotency chung cho mọi lần gọi `chat.postMessage`.

Nội dung cảnh báo cũng cần được gom nhóm và giới hạn tần suất. Ví dụ, thay vì gửi một tin cho từng lần health check thất bại, ứng dụng có thể gửi một cảnh báo khi trạng thái chuyển từ khỏe sang lỗi, sau đó cập nhật trong thread và gửi tin khôi phục khi dịch vụ hoạt động trở lại.

## 11. Kiểm thử định tuyến và quyền truy cập

Kiểm thử cần bao phủ cả quyết định chọn đích và kết quả gửi. Một số trường hợp nên có:

1. Sự kiện hỗ trợ được ánh xạ tới đúng ID của channel công khai.
2. Sự kiện bảo mật được ánh xạ tới channel riêng tư đã cấu hình; bot chưa được mời phải tạo lỗi quyền rõ ràng.
3. Thông báo cá nhân mở DM bằng user ID, sau đó gửi bằng conversation ID do Slack trả về.
4. Cập nhật sự cố sử dụng đúng `thread_ts` và conversation ID của tin gốc.
5. Lỗi `missing_scope`, `not_in_channel` và `channel_not_found` không kích hoạt retry vô hạn hoặc gửi sang channel khác.
6. HTTP `429` tuân thủ `Retry-After`; lỗi tạm thời áp dụng backoff có giới hạn.
7. Timeout không làm mất dấu trạng thái sự kiện và không tạo vòng gửi lặp vô hạn.
8. Log và exception không chứa bot token hoặc webhook URL.

Ở unit test, có thể giả lập `MethodsClient` để xác minh bộ định tuyến truyền đúng conversation ID, nội dung và `thread_ts`. Ở integration test, dùng một Slack workspace thử nghiệm với bot và các đích riêng cho public channel, private channel và DM. Xác nhận bot đã được mời vào private channel trước khi kiểm tra gửi thành công. Không chạy kiểm thử gửi tin vào channel sản xuất nếu chưa có cấu hình và phê duyệt phù hợp.

## 12. Ví dụ chọn đích trong một hệ thống hỗ trợ

Giả sử ứng dụng hỗ trợ có ba loại sự kiện:

- `SERVICE_DEGRADED`: dịch vụ suy giảm, gửi vào channel công khai `support-alerts` để nhóm hỗ trợ cùng theo dõi.
- `SECURITY_EVENT`: phát hiện bất thường bảo mật, gửi vào channel riêng tư `security-incidents` mà bot đã được mời.
- `ACTION_REQUIRED`: một nhân viên cần xác nhận tác vụ, mở DM với user ID của người phụ trách rồi gửi thông báo.

Khi một sự cố được tạo, ứng dụng gửi một tin gốc tới conversation đã chọn và lưu `conversation_id`, `ts` cùng `event_id`. Các cập nhật sau đó sử dụng `conversation_id` và `thread_ts` đã lưu để nối tiếp trong thread. Nếu người phụ trách thay đổi, ứng dụng cập nhật tuyến DM theo dữ liệu phân công mới; không suy ra người nhận từ tên hiển thị trong Slack.

Thiết kế này tách ba trách nhiệm: nghiệp vụ quyết định ai cần nhận, bộ định tuyến chọn conversation đã cấu hình, còn Slack client thực hiện gửi và xử lý phản hồi. Nhờ vậy, việc đổi channel hoặc thay người phụ trách không buộc phần tạo nội dung cảnh báo phải biết chi tiết về quyền truy cập Slack.

## Kết luận

Channel công khai phục vụ phối hợp rộng trong workspace; channel riêng tư giới hạn người tham gia; DM gửi thông tin trực tiếp tới một người hoặc một nhóm nhỏ. Cả ba đều được Slack API xử lý như conversation, nhưng điều kiện truy cập và cách mở conversation khác nhau. Hãy lưu conversation ID, cấp scope tối thiểu, xác nhận bot là thành viên ở nơi cần thiết và chọn Incoming Webhook cho đích cố định hoặc Web API cho định tuyến động. Khi kết hợp thread, rate limit, retry có kiểm soát và kiểm thử quyền, hệ thống Java/Spring có thể gửi cảnh báo đúng người nhận mà vẫn giữ được ngữ cảnh và giảm nhiễu.
