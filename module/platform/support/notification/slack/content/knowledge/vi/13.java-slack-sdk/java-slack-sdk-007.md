# Builder của Block Kit thay vì ghép JSON bằng chuỗi

Khi tạo message Block Kit trong ứng dụng Java/Spring, không nên ghép JSON bằng cách nối các chuỗi. Cách đó dễ hỏng khi nội dung chứa dấu nháy, dấu xuống dòng hoặc ký tự đặc biệt; đồng thời khiến cấu trúc block, element và composition object khó kiểm tra. Java Slack SDK cung cấp các model và builder có kiểu dữ liệu để dựng payload theo cấu trúc rõ ràng, sau đó SDK serialize request khi gọi Slack Web API.

Với `SUPPORT_NOTIFICATION_SLACK`, cách làm phù hợp là tách phần dựng giao diện thành một factory hoặc template builder, truyền dữ liệu nghiệp vụ đã được kiểm tra vào, rồi gửi kết quả bằng `MethodsClient`. Builder giúp tránh lỗi cú pháp JSON và hỗ trợ IDE/compiler kiểm tra kiểu đối tượng. Tuy nhiên, nó không thay thế validation theo schema Slack, kiểm tra giới hạn nội dung, xử lý Slack mrkdwn hoặc kiểm tra OAuth scopes và quyền của conversation.

## 1. Vì sao không nên ghép JSON bằng chuỗi?

Một cách làm dễ gặp là tạo payload bằng phép nối chuỗi:

```java
String payload = "{\"type\":\"section\",\"text\":{"
    + "\"type\":\"mrkdwn\",\"text\":\"" + summary + "\"}}";
```

Nếu `summary` chứa dấu nháy kép, dấu gạch chéo ngược hoặc newline, JSON có thể không còn hợp lệ. Ví dụ nội dung `Payment API returned "timeout"` có thể làm vỡ chuỗi JSON nếu không escape đúng. Khi payload có nhiều block lồng nhau, việc nối chuỗi còn khiến dấu ngoặc, dấu phẩy và trường lồng khó theo dõi.

Các vấn đề chính của cách ghép chuỗi:

- **Lỗi cú pháp:** thiếu dấu ngoặc, dấu phẩy hoặc escape sai khi dữ liệu động có ký tự đặc biệt.
- **Khó bảo trì:** đổi thứ tự block hoặc thêm element buộc phải chỉnh nhiều đoạn chuỗi.
- **Khó kiểm tra kiểu:** compiler không biết chuỗi đang mô tả `section`, `button` hay `option`.
- **Khó tái sử dụng:** mỗi loại cảnh báo dễ tạo ra một biến thể JSON riêng, thiếu nhất quán.
- **Rủi ro định dạng:** nội dung động có thể vô tình tạo mention hoặc cú pháp mrkdwn ngoài dự kiến.

Nếu cần lưu payload JSON bên ngoài, hãy dùng serializer như Jackson để tạo JSON từ object hoặc parse template có cấu trúc. Không nối dữ liệu không tin cậy trực tiếp vào JSON.

## 2. Builder của Java Slack SDK hoạt động như thế nào?

Java Slack SDK mô hình hóa Block Kit thành các lớp Java. Một số lớp thường dùng:

| Thành phần Block Kit | Model trong SDK thường dùng |
|---|---|
| Danh sách block | `List<LayoutBlock>` |
| Section block | `SectionBlock` |
| Header block | `HeaderBlock` |
| Divider block | `DividerBlock` |
| Actions block | `ActionsBlock` |
| Text dạng Markdown | `MarkdownTextObject` |
| Text nguyên dạng | `PlainTextObject` |
| Button element | `ButtonElement` |
| Select element | Model element tương ứng, ví dụ `StaticSelectElement` |

Mỗi model có builder để khai báo các trường cần thiết. Builder trả về object có kiểu cụ thể; sau đó có thể ghép các object vào block cha hoặc danh sách `LayoutBlock`.

Ví dụ một `section` có nội dung Markdown và button accessory:

```java
SectionBlock summaryBlock = SectionBlock.builder()
    .blockId("incident_summary")
    .text(MarkdownTextObject.builder()
        .text("*Payment API đang gián đoạn*\nMột số giao dịch bị timeout.")
        .build())
    .accessory(ButtonElement.builder()
        .actionId("ack_incident")
        .text(PlainTextObject.builder()
            .text("Nhận xử lý")
            .build())
        .value("INC-1042")
        .style("primary")
        .build())
    .build();
```

Trong đoạn mã này:

- `SectionBlock` là block bố cục.
- `MarkdownTextObject` mô tả nội dung text của section.
- `ButtonElement` là element được đặt ở `accessory`.
- `PlainTextObject` là nhãn của button.
- `blockId` và `actionId` là định danh phục vụ xử lý tương tác.

Các lớp model giúp thể hiện đúng quan hệ lồng nhau ngay trong mã Java. IDE có thể gợi ý method, compiler phát hiện nhiều lỗi sai kiểu trước khi chạy và code review dễ nhận ra thành phần nào thuộc block nào.

## 3. Dựng một message cảnh báo bằng builder

Ví dụ sau tạo message có header, phần tóm tắt, divider, button và context. Mỗi block được tạo riêng rồi ghép theo thứ tự mong muốn bằng `Blocks.asBlocks`.

```java
import com.slack.api.model.block.Blocks;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.model.block.HeaderBlock;
import com.slack.api.model.block.SectionBlock;
import com.slack.api.model.block.DividerBlock;
import com.slack.api.model.block.ActionsBlock;
import com.slack.api.model.block.ContextBlock;
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;
import com.slack.api.model.block.element.ButtonElement;
import java.util.List;

public class IncidentBlockFactory {

    public List<LayoutBlock> create(IncidentData incident) {
        HeaderBlock header = HeaderBlock.builder()
            .text(PlainTextObject.builder()
                .text("Sự cố " + incident.severity() + ": " + incident.serviceName())
                .build())
            .build();

        SectionBlock summary = SectionBlock.builder()
            .blockId("incident_summary")
            .text(MarkdownTextObject.builder()
                .text("*Trạng thái:* " + incident.status()
                    + "\n*Ảnh hưởng:* " + incident.summary())
                .build())
            .fields(List.of(
                MarkdownTextObject.builder()
                    .text("*Môi trường*\n" + incident.environment())
                    .build(),
                MarkdownTextObject.builder()
                    .text("*Mã sự cố*\n" + incident.incidentId())
                    .build()
            ))
            .build();

        ActionsBlock actions = ActionsBlock.builder()
            .blockId("incident_actions")
            .elements(List.of(
                ButtonElement.builder()
                    .actionId("ack_incident")
                    .text(PlainTextObject.builder()
                        .text("Nhận xử lý")
                        .build())
                    .value(incident.incidentId())
                    .style("primary")
                    .build()
            ))
            .build();

        ContextBlock context = ContextBlock.builder()
            .elements(List.of(
                MarkdownTextObject.builder()
                    .text("Nguồn: monitoring · Event: `" + incident.eventId() + "`")
                    .build()
            ))
            .build();

        return Blocks.asBlocks(
            header,
            summary,
            DividerBlock.builder().build(),
            actions,
            context
        );
    }

    public record IncidentData(
        String incidentId,
        String serviceName,
        String severity,
        String status,
        String summary,
        String environment,
        String eventId
    ) {}
}
```

Đoạn mã minh họa cách ghép model; các trường và builder method cụ thể cần khớp phiên bản Slack SDK mà dự án đang dùng. Trong production, kiểm tra dữ liệu đầu vào trước khi dựng block, đặc biệt là độ dài text, giá trị null và nội dung lấy từ log hoặc người dùng. Nếu không cần một trường, bỏ block/element tương ứng thay vì truyền giá trị null vào danh sách.

`Blocks.asBlocks` tạo danh sách block theo đúng thứ tự truyền vào. Nếu muốn đưa actions lên trước context, chỉ cần đổi thứ tự đối số. Thứ tự block là một phần của trải nghiệm đọc, nên cần được kiểm thử như một yêu cầu giao diện.

## 4. Gửi danh sách block bằng Slack SDK

Sau khi tạo `List<LayoutBlock>`, truyền danh sách vào request `chat.postMessage`. SDK chịu trách nhiệm serialize model thành JSON và gửi request tới Slack.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.model.block.LayoutBlock;
import java.util.List;

public class SlackIncidentSender {
    private final MethodsClient methods;
    private final IncidentBlockFactory blockFactory;

    public SlackIncidentSender(
        MethodsClient methods,
        IncidentBlockFactory blockFactory
    ) {
        this.methods = methods;
        this.blockFactory = blockFactory;
    }

    public String send(String channelId, IncidentBlockFactory.IncidentData incident)
        throws Exception {
        List<LayoutBlock> blocks = blockFactory.create(incident);

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text("Cảnh báo " + incident.incidentId()
                + ": " + incident.serviceName() + " đang gặp sự cố.")
            .blocks(blocks)
        );

        if (!response.isOk() || response.getTs() == null) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }

        return response.getTs();
    }
}
```

`text` ở cấp message là fallback hữu ích cho notification preview và các client không hiển thị đầy đủ blocks. Khi gửi thành công, lưu `channel` và `ts` từ response nếu cần cập nhật message hoặc mở thread sau này. `MethodsClient` phải được tạo bằng token của đúng installation; token cần scope `chat:write` và bot phải có quyền truy cập conversation.

Nếu gửi cùng payload bằng Incoming Webhook, có thể dùng model để serialize payload theo cấu trúc mà webhook chấp nhận. Tuy nhiên, webhook URL vẫn là credential riêng và response chuẩn của Incoming Webhook không cung cấp timestamp message như response `chat.postMessage`.

## 5. Builder giúp gì và không giải quyết điều gì?

| Khía cạnh | Builder hỗ trợ | Vẫn cần xử lý riêng |
|---|---|---|
| Cấu trúc JSON | SDK serialize object, giảm lỗi dấu ngoặc/escape JSON | Kiểm tra payload sau serialize nếu có template hoặc custom serializer |
| Kiểu dữ liệu | Compiler/IDE hỗ trợ chọn đúng model và method | Một số ràng buộc chỉ được Slack kiểm tra lúc runtime |
| Quan hệ lồng nhau | Thể hiện block chứa element hoặc composition object | Xác minh element được phép ở đúng vị trí và bề mặt |
| Tái sử dụng | Tạo factory/template dùng lại cho nhiều loại cảnh báo | Quản lý phiên bản template và tương thích listener |
| Dữ liệu động | Đưa giá trị vào model thay vì ghép JSON thủ công | Kiểm tra null, độ dài, dữ liệu không tin cậy và Slack mrkdwn |
| Tính hợp lệ | Giảm một số lỗi hình dạng payload | Slack API vẫn có thể trả `invalid_blocks`, `invalid_arguments` hoặc `ok=false` |
| Quyền gửi | Không giải quyết | Token, scopes, installation, channel membership và quyền tài nguyên |

Builder không tự escape cú pháp Slack mrkdwn. Serializer JSON chỉ bảo đảm giá trị Java được biểu diễn thành JSON hợp lệ. Ví dụ chuỗi `*critical*` vẫn được Slack hiểu là định dạng Markdown nếu đưa vào `MarkdownTextObject`. Nếu dữ liệu không tin cậy được đưa vào mrkdwn, nó có thể tạo định dạng, link hoặc mention ngoài ý muốn.

Với dữ liệu chỉ cần hiển thị nguyên dạng, ưu tiên `PlainTextObject`. Khi cần mrkdwn, escape ký tự đặc biệt theo quy tắc Slack hoặc dựng phần định dạng cố định trong code và đưa dữ liệu không tin cậy vào vùng plain text thích hợp. Không dùng escape JSON để thay cho escape mrkdwn; đây là hai lớp khác nhau.

## 6. Tách factory, dữ liệu và sender trong Spring

Một thiết kế dễ bảo trì tách ba trách nhiệm:

- **DTO dữ liệu:** mang thông tin nghiệp vụ như incident ID, severity, service name và summary.
- **Block factory:** chuyển DTO thành `List<LayoutBlock>`, không giữ token hoặc gọi Slack API.
- **Sender:** chọn installation/token và conversation, gọi `chat.postMessage`, kiểm tra response và lưu message reference.

Ví dụ cấu trúc package:

```text
notification/
  slack/
    blockkit/
      IncidentData.java
      IncidentBlockFactory.java
    client/
      SlackMessageSender.java
    routing/
      SlackDestinationResolver.java
```

Với Spring, có thể khai báo factory và sender là bean `@Component` hoặc `@Service`. Token nên được lấy qua installation registry/secret provider; không truyền token vào factory vì factory chỉ có nhiệm vụ dựng nội dung. Cách tách này giúp unit test block không cần mạng và test sender có thể mock `MethodsClient`.

## 7. Xử lý dữ liệu động an toàn

Builder loại bỏ việc ghép JSON thủ công, nhưng không biến dữ liệu động thành dữ liệu đáng tin cậy. Trước khi đưa vào Block Kit:

1. Chuẩn hóa null và giá trị thiếu; không tạo `PlainTextObject` với nội dung null.
2. Giới hạn độ dài từng trường theo schema của block/element.
3. Escape hoặc dùng plain text cho dữ liệu log, exception và nội dung do người dùng cung cấp.
4. Chỉ tạo mention Slack từ user ID đã xác thực và cú pháp mention có chủ đích.
5. Kiểm tra URL runbook/dashboard theo allowlist nếu URL đến từ dữ liệu động.
6. Không đưa token, webhook URL, cookie hoặc dữ liệu khách hàng nhạy cảm vào text hay `value` của button.

Ví dụ escape cơ bản cho văn bản đưa vào mrkdwn:

```java
public final class SlackMrkdwn {
    private SlackMrkdwn() {}

    public static String escapeText(String value) {
        if (value == null) return "";
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

Đây là escape cơ bản cho ký tự đặc biệt trong Slack mrkdwn, không phải bộ xử lý hoàn chỉnh cho link, mention hoặc mọi cú pháp đặc thù. Nếu muốn tạo link hoặc mention, hãy dựng chúng từ dữ liệu đã xác thực theo đúng cú pháp Slack thay vì nối chuỗi tùy ý.

## 8. Kiểm thử payload được tạo bằng builder

Unit test nên kiểm tra cả cấu trúc model và nội dung. Ví dụ dùng Jackson để serialize danh sách block rồi kiểm tra JSON tree:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.slack.api.model.block.LayoutBlock;
import org.junit.jupiter.api.Test;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class IncidentBlockFactoryTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void createsBlocksInExpectedOrder() throws Exception {
        var factory = new IncidentBlockFactory();
        var incident = new IncidentBlockFactory.IncidentData(
            "INC-1042", "payment-api", "P1", "Investigating",
            "Timeout khi xử lý giao dịch", "production", "evt-9021"
        );

        List<LayoutBlock> blocks = factory.create(incident);
        JsonNode json = mapper.valueToTree(blocks);

        assertEquals("header", json.get(0).get("type").asText());
        assertEquals("section", json.get(1).get("type").asText());
        assertEquals("divider", json.get(2).get("type").asText());
        assertEquals("actions", json.get(3).get("type").asText());
        assertEquals("context", json.get(4).get("type").asText());
        assertEquals("ack_incident",
            json.get(3).get("elements").get(0).get("action_id").asText());
    }
}
```

Test này kiểm tra thứ tự block và `action_id` sau serialize. Tùy phiên bản SDK và Jackson configuration, có thể cần dùng ObjectMapper tương thích với model Slack SDK hoặc kiểm tra getter của model thay vì giả định mọi thuộc tính được serialize giống nhau. Ngoài unit test, gửi payload tới workspace thử nghiệm để Slack xác nhận schema và kiểm tra giao diện thật.

Các ca kiểm thử quan trọng:

- Nội dung có dấu nháy, newline, tiếng Việt và emoji vẫn serialize hợp lệ.
- Dữ liệu null hoặc quá dài được xử lý trước khi tạo object.
- Thứ tự block và element đúng với thiết kế.
- `block_id`, `action_id` và `value` khớp listener.
- Payload có fallback text và không chứa secret.
- Slack API response được kiểm tra bằng `isOk()`, không chỉ HTTP status.
- Token, scopes, channel và installation hợp lệ trong integration test.
- Button thực sự phát sinh interaction và backend xác minh user trước khi thực hiện hành động.

## 9. Khi nào nên dùng JSON template?

Builder trong Java phù hợp khi cấu trúc message được định nghĩa cùng mã nguồn và cần kiểm tra kiểu ở compile time. JSON template có thể phù hợp khi nội dung do nhóm vận hành hoặc đội sản phẩm quản lý độc lập với release backend, nhưng vẫn phải parse bằng serializer và validate schema trước khi gửi.

| Tiêu chí | Java SDK builder | JSON template |
|---|---|---|
| Thay đổi cấu trúc | Cần sửa mã và triển khai ứng dụng | Có thể cập nhật template theo quy trình riêng |
| Kiểm tra kiểu | Hỗ trợ tốt qua model Java | Cần schema validation hoặc test riêng |
| Dữ liệu động | Gắn vào object qua method rõ ràng | Bind qua template engine/JSON tree có kiểm soát |
| Tái sử dụng | Factory và method Java | File template có version |
| Phù hợp | Layout ổn định, logic gắn với nghiệp vụ | Nhiều mẫu nội dung cần quản lý độc lập |

Ngay cả khi dùng JSON template, không nối chuỗi trực tiếp để thay placeholder. Parse template thành JSON tree, cập nhật node đúng vị trí bằng Jackson, sau đó serialize lại. Kiểm tra version template và action ID tương thích với listener đang chạy.

## 10. Checklist trước khi phát hành

1. Dùng model/builder của Slack SDK thay vì nối chuỗi JSON.
2. Chọn đúng block, element và composition object cho bề mặt đích.
3. Tạo factory riêng để giữ thứ tự block và tái sử dụng layout.
4. Kiểm tra dữ liệu null, độ dài và nội dung động trước khi dựng object.
5. Phân biệt JSON serialization với escape Slack mrkdwn.
6. Dùng plain text cho dữ liệu không cần định dạng; chỉ tạo mention/link có chủ đích.
7. Giữ `block_id`, `action_id` ổn định và khớp listener.
8. Có fallback text cho message chứa blocks.
9. Kiểm tra JSON/model trong unit test và gửi thử qua Slack API.
10. Kiểm tra `response.isOk()`, lưu `channel`/`ts` khi cần và phân loại lỗi.
11. Chọn token theo installation, xác nhận `chat:write` và quyền conversation.
12. Không đưa token, webhook URL hoặc dữ liệu nhạy cảm vào payload.

Java Slack SDK builder giúp biểu diễn Block Kit thành object có kiểu, dễ đọc và dễ kiểm thử. Hãy dùng builder để tạo block, element và composition object; dùng factory để quản lý bố cục; dùng sender để xử lý token, đích gửi và response. Cách tách này giảm lỗi JSON do nối chuỗi, đồng thời giữ validation, bảo mật và quyền Slack ở đúng lớp trách nhiệm.
