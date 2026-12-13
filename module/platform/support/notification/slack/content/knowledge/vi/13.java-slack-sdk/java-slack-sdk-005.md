# ChatPostMessageRequest và builder của các payload API

Khi dùng Java Slack SDK, mỗi lần gọi Web API có thể được mô tả bằng một request model có kiểu dữ liệu rõ ràng. Với thao tác gửi message, model quan trọng là **ChatPostMessageRequest**. Builder giúp tạo request theo từng trường, dễ đọc, dễ kiểm tra và dễ tái sử dụng trong ứng dụng Java/Spring.

Thay vì ghép JSON bằng chuỗi hoặc truyền nhiều tham số rời rạc, hãy tạo một request hoàn chỉnh, kiểm tra các giá trị bắt buộc rồi chuyển request cho **MethodsClient.chatPostMessage**. Cách này giúp phần nghiệp vụ tập trung vào nội dung và định tuyến; lớp tích hợp chịu trách nhiệm chuyển request thành HTTP và xử lý response từ Slack.

## 1. Request model và response model

Một lời gọi Web API thường có hai đối tượng:

- **Request model** mô tả điều ứng dụng muốn Slack thực hiện.
- **Response model** chứa kết quả Slack trả về, gồm trạng thái thành công, mã lỗi và dữ liệu của message đã tạo.

Với **chat.postMessage**, Java Slack SDK cung cấp:

- **ChatPostMessageRequest**: request gửi tới Slack.
- **ChatPostMessageResponse**: response từ Slack.
- **MethodsClient**: client thực hiện lời gọi Web API bằng token đã cấu hình.

~~~mermaid
flowchart LR
    A["Sự kiện nghiệp vụ"] --> B["Tạo ChatPostMessageRequest"]
    B --> C["Validate request"]
    C --> D["MethodsClient.chatPostMessage"]
    D --> E["Slack Web API"]
    E --> F["ChatPostMessageResponse"]
    F --> G{"isOk()"}
    G -->|true| H["Lưu channel và ts"]
    G -->|false| I["Phân loại error"]
~~~

Request model không tự gửi message. Nó chỉ giữ dữ liệu cần thiết cho lời gọi API. Việc gửi thực tế xảy ra khi gọi **MethodsClient**. Tương tự, việc tạo request thành công không có nghĩa Slack đã chấp nhận message; phải kiểm tra response.

## 2. Các trường thường dùng của ChatPostMessageRequest

Không phải ứng dụng nào cũng cần đặt tất cả trường. Hãy chỉ đưa vào payload những gì phục vụ mục đích thông báo.

| Trường trong request | Ý nghĩa | Khi nên dùng |
|---|---|---|
| **channel** | Channel ID hoặc conversation ID nhận message | Luôn xác định đích gửi |
| **text** | Nội dung văn bản chính hoặc nội dung dự phòng cho blocks | Nên có để notification và screen reader có ngữ cảnh |
| **blocks** | Danh sách Block Kit layout blocks | Khi cần bố cục có cấu trúc |
| **threadTs** | Timestamp của message gốc | Khi reply trong một thread đã tồn tại |
| **replyBroadcast** | Cho phép reply trong thread xuất hiện thêm ở channel | Chỉ bật khi người theo dõi channel cần thấy reply |
| **unfurlLinks** | Bật/tắt preview cho liên kết | Tắt khi preview gây nhiễu hoặc lộ nội dung không cần thiết |
| **unfurlMedia** | Bật/tắt preview cho media | Tắt khi muốn message gọn |
| **mrkdwn** | Điều khiển việc diễn giải cú pháp mrkdwn trong text | Khi cần kiểm soát cách Slack định dạng text |
| **username**, **iconEmoji**, **iconUrl** | Tùy chỉnh cách hiển thị message | Chỉ khi app có quyền tùy chỉnh phù hợp |

Tên thuộc tính trong Java thường dùng camelCase, ví dụ **threadTs**, **replyBroadcast**, **unfurlLinks**. Khi xem JSON gửi qua HTTP, các trường tương ứng được chuyển sang dạng tên API của Slack như **thread_ts**, **reply_broadcast** và **unfurl_links**.

**channel** nên là ID lấy từ cấu hình định tuyến đã được kiểm soát. Không nhận channel tùy ý từ request công khai. **threadTs** phải là timestamp của message cha trong đúng channel; không dùng timestamp của reply trước đó.

## 3. Thêm Java Slack SDK vào dự án

Với Maven, thêm Slack API client vào **pom.xml** và pin phiên bản đã được nhóm kiểm thử:

~~~xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>YOUR_PINNED_SLACK_SDK_VERSION</version>
</dependency>
~~~

Không dùng phiên bản động trong production. Quản lý phiên bản ở một nơi, ví dụ Maven property hoặc dependency management, để các module dùng cùng một bộ thư viện đã được xác minh.

Tạo **MethodsClient** từ bot token được nạp qua cấu hình bảo mật:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
~~~

**SlackProperties** là cấu hình của ứng dụng được bind bằng **@ConfigurationProperties**. Token phải đến từ secret manager hoặc biến môi trường, không được ghi trong **application.yml** đã commit. Nếu gửi thông báo có thể bị tắt theo profile, chỉ tạo client hoặc kích hoạt sender khi cấu hình tương ứng đã bật và credential hợp lệ.

Với hệ thống nhiều workspace, một **MethodsClient** gắn cố định với một token không đủ cho mọi tenant. Chọn credential theo installation/workspace đã xác minh trước khi tạo lời gọi API.

## 4. Tạo request bằng ChatPostMessageRequest.builder()

Cách trực tiếp là tạo request model bằng builder, sau đó truyền request cho client:

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.io.IOException;

public class SlackMessageSender {
    private final MethodsClient methods;

    public SlackMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String channelId, String text)
            throws IOException, SlackApiException {
        ChatPostMessageRequest request = ChatPostMessageRequest.builder()
            .channel(channelId)
            .text(text)
            .unfurlLinks(false)
            .unfurlMedia(false)
            .build();

        ChatPostMessageResponse response = methods.chatPostMessage(request);

        if (!response.isOk()) {
            throw new SlackDeliveryException(
                "Slack rejected message: " + response.getError()
            );
        }

        return response.getTs();
    }
}
~~~

Ví dụ giả định **SlackDeliveryException** là exception runtime nội bộ do ứng dụng định nghĩa. Request builder tạo một đối tượng request; **MethodsClient** mới thực hiện HTTP call.

Các trường không được đặt sẽ dùng giá trị mặc định hoặc không xuất hiện trong payload tùy model. Đừng dựa vào mặc định cho những lựa chọn ảnh hưởng đến người nhận như channel, thread hoặc việc broadcast reply. Đặt chúng tường minh khi nghiệp vụ cần hành vi cụ thể.

## 5. Dùng lambda builder của MethodsClient

Java Slack SDK cũng hỗ trợ cách tạo request trực tiếp bằng lambda:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Dịch vụ thanh toán đang gặp lỗi.")
        .unfurlLinks(false)
        .unfurlMedia(false)
);
~~~

Cách này gọn khi request chỉ được dùng một lần. Dùng **ChatPostMessageRequest.builder()** khi muốn:

- Tách bước xây dựng payload khỏi bước gửi.
- Truyền request qua nhiều lớp hoặc lưu lại để kiểm tra.
- Viết unit test cho nội dung request mà không gọi Slack.
- Chọn các trường theo cấu hình hoặc loại sự kiện.

Dùng lambda builder khi:

- Request đơn giản và chỉ dùng tại một điểm.
- Không cần chia sẻ đối tượng request giữa các thành phần.
- Muốn giữ lời gọi API ngắn và dễ đọc.

Hai cách đều tạo request cho cùng một API. Chọn một quy ước nhất quán trong dự án để người bảo trì dễ nhận ra cách tạo payload.

## 6. Xây dựng Block Kit bằng model builder

Khi cần message có tiêu đề, mô tả, trạng thái và phần ngữ cảnh, tạo các **LayoutBlock** bằng builder của Slack Java SDK rồi gắn danh sách đó vào trường **blocks**.

Ví dụ:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.divider;
import static com.slack.api.model.block.Blocks.header;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

List<LayoutBlock> blocks = asBlocks(
    header(h -> h.text(plainText("Payment API cần được kiểm tra"))),
    section(s -> s.text(markdownText(
        "*Mức độ:* Cao\n*Trạng thái:* Đang điều tra\n*Tác động:* 18% giao dịch thất bại."
    ))),
    divider(),
    section(s -> s.text(plainText(
        "Mã sự cố: INC-4821. Kiểm tra dashboard thanh toán."
    )))
);
~~~

Các hàm tĩnh **asBlocks**, **header**, **section**, **divider**, **markdownText** và **plainText** giúp code Java gần với cấu trúc Block Kit JSON. Có thể dùng static import như ví dụ hoặc gọi đầy đủ tên lớp để dễ tra cứu khi nhóm chưa quen DSL.

Sau đó gắn blocks vào request:

~~~java
ChatPostMessageRequest request = ChatPostMessageRequest.builder()
    .channel(channelId)
    .text("[Cao] Payment API: 18% giao dịch thất bại. Sự cố INC-4821 đang được điều tra.")
    .blocks(blocks)
    .build();
~~~

Khi message có blocks, vẫn nên cung cấp **text** cấp cao nhất có ý nghĩa. Nội dung này làm bản tóm tắt dự phòng cho notification và công nghệ hỗ trợ. Không để thông tin mức độ hoặc hành động chỉ xuất hiện trong hình ảnh, màu sắc hay bố cục trực quan.

## 7. Xây dựng request cho thread reply

Để gửi reply, thêm **threadTs** với timestamp của message gốc:

~~~java
ChatPostMessageRequest replyRequest = ChatPostMessageRequest.builder()
    .channel(channelId)
    .threadTs(rootMessageTs)
    .text("Đã xác định nguyên nhân và đang triển khai bản sửa.")
    .replyBroadcast(false)
    .build();

ChatPostMessageResponse replyResponse = methods.chatPostMessage(replyRequest);
~~~

Chỉ bật **replyBroadcast(true)** khi muốn reply đồng thời hiển thị trong channel. Nếu không, giữ reply trong thread để tránh làm loãng channel. Timestamp phải được lấy từ response của message gốc hoặc một event Slack đã xác thực; không tự tạo timestamp và không dùng timestamp của reply trước làm thread gốc.

Nếu gửi message gốc bằng **chat.postMessage**, lưu **response.getTs()** cùng **channelId**, workspace ID và event ID. Các lần cập nhật tiếp theo tra cứu bản ghi đó để xây dựng request reply.

## 8. Xây dựng payload từ DTO nội bộ

Không nên để controller hoặc lớp nghiệp vụ phụ thuộc trực tiếp vào Slack request model. Tạo DTO nội bộ biểu diễn thông báo của ứng dụng, sau đó chuyển DTO thành **ChatPostMessageRequest** ở adapter Slack.

Ví dụ DTO:

~~~java
public record SlackNotification(
    String eventId,
    String destinationKey,
    String title,
    String summary,
    String severity,
    String threadTs
) {}
~~~

Adapter chuyển đổi:

~~~java
public ChatPostMessageRequest toRequest(
        SlackNotification notification,
        String channelId) {

    String text = "[" + notification.severity() + "] "
        + notification.title() + ": " + notification.summary();

    var builder = ChatPostMessageRequest.builder()
        .channel(channelId)
        .text(text)
        .unfurlLinks(false)
        .unfurlMedia(false);

    if (notification.threadTs() != null
            && !notification.threadTs().isBlank()) {
        builder.threadTs(notification.threadTs());
        builder.replyBroadcast(false);
    }

    return builder.build();
}
~~~

Sử dụng **var** để tránh phụ thuộc vào tên lớp builder lồng bên trong được sinh từ model. Điểm quan trọng là lớp adapter chịu trách nhiệm ánh xạ DTO và chỉ thêm **threadTs** sau khi đã xác minh thread thuộc đúng channel/workspace.

**destinationKey** là khóa nội bộ, ví dụ **payment-alerts**; router ánh xạ nó sang channel ID đã allowlist. Không dùng trực tiếp **destinationKey** làm channel ID.

## 9. Tách builder theo loại thông báo

Khi có nhiều loại sự kiện, không nên lặp lại logic tạo payload ở nhiều service. Có thể tách các hàm tạo request theo mẫu thông báo:

~~~java
public ChatPostMessageRequest buildPaymentAlert(
        String channelId,
        String summary,
        String eventId) {

    return ChatPostMessageRequest.builder()
        .channel(channelId)
        .text("[Cao] Payment API: " + summary + " Sự kiện: " + eventId)
        .unfurlLinks(false)
        .unfurlMedia(false)
        .build();
}

public ChatPostMessageRequest buildSupportUpdate(
        String channelId,
        String summary,
        String requestId,
        String threadTs) {

    return ChatPostMessageRequest.builder()
        .channel(channelId)
        .threadTs(threadTs)
        .text("Cập nhật yêu cầu hỗ trợ " + requestId + ": " + summary)
        .replyBroadcast(false)
        .build();
}
~~~

Mỗi builder nên làm một việc dễ hiểu. Không tạo một builder khổng lồ với hàng chục cờ boolean nếu các loại message có yêu cầu khác nhau. Tách profile theo loại sự kiện, rồi dùng các helper chung cho channel, text fallback, thread và unfurl khi phù hợp.

## 10. Kiểm tra dữ liệu trước khi build request

Builder giúp tạo object thuận tiện nhưng không thay thế validation. Trước khi build hoặc gửi, kiểm tra:

- Channel ID tồn tại trong cấu hình và thuộc đúng workspace.
- Text không null hoặc chỉ chứa khoảng trắng.
- Nếu có blocks, text dự phòng vẫn có ý nghĩa.
- Nếu có **threadTs**, timestamp không rỗng và thuộc đúng channel.
- Số lượng block và độ dài từng trường nằm trong giới hạn Slack.
- URL, mention và mrkdwn được tạo từ dữ liệu đã kiểm soát.
- Profile username/icon chỉ được thêm khi có scope tương ứng.

Ví dụ kiểm tra tối thiểu:

~~~java
private void validate(
        String channelId,
        String text,
        String threadTs) {

    if (channelId == null || channelId.isBlank()) {
        throw new IllegalArgumentException("Slack channel ID is required");
    }
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Slack text is required");
    }
    if (threadTs != null && threadTs.isBlank()) {
        throw new IllegalArgumentException("Thread timestamp must not be blank");
    }
}
~~~

Nếu ứng dụng hỗ trợ message chỉ có blocks, quy tắc validation có thể cho phép text rỗng theo khả năng API, nhưng cần kiểm tra cách message được đọc bằng screen reader và notification. Với cảnh báo vận hành, text fallback rõ ràng thường là lựa chọn an toàn hơn.

## 11. Gửi request và kiểm tra response

Sau khi có request, gọi **MethodsClient.chatPostMessage** và kiểm tra **isOk()**. Slack Web API có thể trả HTTP 200 nhưng body chứa **ok: false**, vì vậy chỉ kiểm tra HTTP status là chưa đủ.

~~~java
public ChatPostMessageResponse send(ChatPostMessageRequest request)
        throws IOException, SlackApiException {

    ChatPostMessageResponse response = methods.chatPostMessage(request);

    if (!response.isOk()) {
        throw new SlackDeliveryException(
            "Slack API error: " + response.getError()
        );
    }

    if (response.getTs() == null || response.getTs().isBlank()) {
        throw new SlackDeliveryException(
            "Slack accepted the request without returning a message timestamp"
        );
    }

    return response;
}
~~~

Khi thành công, lưu **channel** và **ts** nếu các cập nhật sau cần reply vào thread. Không lưu token hoặc toàn bộ payload nhạy cảm trong log. Với lỗi, ghi event ID, destination key, mã lỗi đã làm sạch và số lần thử để có thể truy vết.

## 12. Phân biệt lỗi API với exception truyền tải

Hai nhóm lỗi cần được xử lý riêng:

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| API response báo lỗi | **ok: false**, **missing_scope**, **channel_not_found**, **not_in_channel** | Phân loại theo trường **error**; sửa scope, channel hoặc payload |
| Lỗi truyền tải | Timeout, DNS, kết nối bị ngắt, HTTP 5xx | Retry có giới hạn với backoff và jitter |
| Rate limit | HTTP 429 hoặc lỗi **ratelimited** | Tôn trọng **Retry-After** |
| Request không hợp lệ | Thiếu channel, block sai cấu trúc, text quá dài | Sửa request; không retry nguyên payload |

**IOException** hoặc **SlackApiException** có thể xuất hiện khi gọi API. Không gom mọi exception thành lỗi tạm thời. Nếu response đã báo thiếu scope hoặc channel không tồn tại, retry không sửa được cấu hình.

Khi timeout sau khi gửi, Slack có thể đã nhận message dù ứng dụng không nhận response. Nếu gửi lại ngay, có thể tạo message trùng. Gắn event ID ổn định, lưu trạng thái gửi và có quy trình đối soát trước khi retry trường hợp chưa xác định.

## 13. Kiểm thử builder mà không gọi Slack thật

Tách phần tạo request khỏi phần gọi API để có thể unit test nội dung. Có thể kiểm tra các thuộc tính của **ChatPostMessageRequest** trực tiếp:

~~~java
@Test
void buildsThreadReplyRequest() {
    ChatPostMessageRequest request = ChatPostMessageRequest.builder()
        .channel("C0123456789")
        .threadTs("1712345678.000100")
        .text("Đã nhận sự cố.")
        .replyBroadcast(false)
        .build();

    assertEquals("C0123456789", request.getChannel());
    assertEquals("1712345678.000100", request.getThreadTs());
    assertEquals("Đã nhận sự cố.", request.getText());
}
~~~

Unit test này kiểm tra ánh xạ request, không chứng minh Slack đã nhận message. Tên getter cụ thể cần đối chiếu với model của phiên bản SDK mà dự án đã pin.

Các kiểm thử nên có:

1. Request cơ bản có đúng channel và text.
2. Request có blocks đồng thời có text fallback.
3. Request reply dùng timestamp gốc.
4. **replyBroadcast** chỉ bật khi chính sách yêu cầu.
5. URL preview bị tắt cho message có liên kết nhạy cảm.
6. Channel không nằm trong allowlist bị từ chối trước khi gọi client.
7. Payload quá dài hoặc block vượt giới hạn bị phát hiện trước khi gửi.
8. Response **ok: false** được chuyển thành lỗi nội bộ có phân loại.
9. HTTP 429 tuân theo **Retry-After**.
10. Timeout không khiến ứng dụng gửi trùng vô hạn.

Đối với kiểm thử tích hợp, dùng workspace sandbox và channel thử nghiệm. Không chạy test gửi message vào channel production trong pipeline build thông thường.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Ghép JSON bằng nối chuỗi | Sai escape với dấu nháy, Unicode hoặc dữ liệu đầu vào | Dùng request model và serializer của SDK |
| Builder nhận channel từ request công khai | Có thể gửi sang channel ngoài dự kiến | Dùng destination key và allowlist |
| Dùng **threadTs** mà không xác minh channel | Reply nhầm hoặc Slack từ chối | Lưu cặp workspace/channel/root timestamp |
| Có blocks nhưng không có text fallback | Notification hoặc screen reader thiếu ngữ cảnh | Thêm text tóm tắt độc lập |
| Không kiểm tra **isOk()** | Bỏ sót lỗi API dù HTTP 200 | Kiểm tra response model |
| Lặp builder ở nhiều service | Format và chính sách gửi không nhất quán | Tạo adapter hoặc factory cho payload |
| Retry mọi exception | Gửi lặp và tăng tải khi lỗi cấu hình | Phân loại lỗi trước khi retry |
| Log cả request chứa secret hoặc dữ liệu nhạy cảm | Lộ token và nội dung message | Log metadata đã làm sạch |

## 15. Checklist sử dụng ChatPostMessageRequest

- [ ] Đã pin phiên bản Slack Java SDK trong dependency management.
- [ ] **MethodsClient** được tạo từ token an toàn và đúng workspace.
- [ ] Request dùng **ChatPostMessageRequest** hoặc lambda builder nhất quán.
- [ ] Channel được chọn từ destination key đã allowlist.
- [ ] Text có ngữ cảnh rõ ràng; blocks có nội dung dự phòng phù hợp.
- [ ] **threadTs** là timestamp gốc thuộc đúng channel khi gửi reply.
- [ ] Các tùy chọn unfurl, broadcast và mrkdwn được đặt theo nhu cầu.
- [ ] Builder không nhận dữ liệu điều khiển tùy ý từ request bên ngoài.
- [ ] Response được kiểm tra bằng **isOk()** và lỗi được phân loại.
- [ ] Unit test xác nhận payload mà không cần gọi Slack thật.
- [ ] Log không chứa token hoặc nội dung nhạy cảm.

**ChatPostMessageRequest** và builder giúp biểu diễn payload Slack bằng Java có cấu trúc, dễ kiểm tra và dễ kiểm thử. Hãy tách DTO nghiệp vụ khỏi request model, dùng builder tại adapter tích hợp, xác thực channel/thread trước khi gửi và luôn kiểm tra response để biết Slack thực sự chấp nhận message hay chưa.
