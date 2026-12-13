# Phân biệt Block Kit với legacy attachments và file đính kèm

Khi gửi thông báo Slack từ ứng dụng Java/Spring, có ba khái niệm dễ bị nhầm lẫn: Block Kit, legacy message attachments và file được chia sẻ trong conversation. Block Kit là hệ thống thành phần giao diện có cấu trúc để trình bày message; legacy attachments là định dạng message cũ vẫn có thể gặp trong ứng dụng hiện hữu; còn file đính kèm là tài liệu hoặc hình ảnh được tải lên Slack và chia sẻ như một file. Chọn đúng khái niệm giúp thông báo dễ đọc, dễ bảo trì và không nhầm dữ liệu hiển thị với nội dung file.

Bài học này thuộc chương **Block Kit** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là hiểu khác biệt giữa ba cách biểu diễn hoặc chia sẻ nội dung, chọn cách phù hợp và thiết kế message dễ đọc trên các client Slack.

Sau bài học, bạn có thể:

- Giải thích Block Kit dùng blocks để cấu trúc nội dung message.
- Nhận diện legacy attachments trong payload cũ và hiểu lý do nên ưu tiên Block Kit cho giao diện mới.
- Phân biệt message attachment với file được tải lên và chia sẻ trong Slack.
- Gửi message có Block Kit bằng Web API và Slack Java SDK.
- Chọn cách chuyển đổi từ legacy attachments mà vẫn giữ nội dung dự phòng và khả năng đọc.

## 1. Ba khái niệm, ba mục đích

Một thông báo sự cố có thể gồm tiêu đề, trạng thái, các trường dịch vụ và thời điểm, nút xác nhận, cùng một file log. Những phần này không nhất thiết thuộc cùng một cơ chế.

| Khái niệm | Bản chất | Dùng cho |
|---|---|---|
| Block Kit | Mảng block có cấu trúc như `section`, `header`, `context`, `actions` | Bố cục message và thành phần tương tác |
| Legacy message attachments | Trường `attachments` theo định dạng message cũ, gồm text, fields, màu, title và actions kiểu cũ | Duy trì hoặc đọc các tích hợp Slack đã tồn tại |
| File đính kèm | File object được tải lên hoặc chia sẻ trong conversation | Chia sẻ log, ảnh, báo cáo, tài liệu hoặc tệp kết quả |

Block Kit và legacy attachments đều liên quan đến cách một message được trình bày. File đính kèm là nội dung file riêng, có tên, loại file, quyền truy cập và vòng đời của file. Một message có thể giới thiệu một file bằng text hoặc Block Kit, nhưng việc tạo bố cục không đồng nghĩa file đã được tải lên Slack.

Ví dụ với cảnh báo `payment-api`:

- Dùng Block Kit để hiển thị tiêu đề “Dịch vụ đang suy giảm”, mức độ nghiêm trọng, thời điểm và nút “Mở sự cố”.
- Legacy attachments có thể là cách một bot cũ hiển thị cùng nội dung bằng `color`, `pretext`, `fields` và `fallback`.
- File đính kèm có thể là báo cáo chẩn đoán hoặc log đã được làm sạch để nhóm vận hành tải xuống.

Không nên đưa log dài vào một trường text chỉ để giả lập file đính kèm. Hãy cân nhắc kích thước, độ nhạy cảm, thời hạn lưu và ai có quyền truy cập file trước khi chia sẻ.

## 2. Block Kit là gì?

Block Kit là hệ thống xây dựng giao diện Slack bằng các block và thành phần con. Với message, ứng dụng thường truyền mảng `blocks` cùng `text` dự phòng trong request `chat.postMessage`. Mỗi block đảm nhiệm một vai trò: tiêu đề, đoạn văn, nhóm trường, hình ảnh, ngữ cảnh, đường phân cách hoặc vùng hành động.

Một số block thường gặp:

| Block | Công dụng |
|---|---|
| `header` | Tiêu đề ngắn, nổi bật |
| `section` | Đoạn nội dung hoặc nhóm fields; có thể có accessory |
| `divider` | Đường phân cách giữa các phần |
| `context` | Chú thích hoặc thông tin phụ như nguồn và thời điểm |
| `actions` | Nhóm nút hoặc thành phần tương tác |
| `image` | Hiển thị hình ảnh từ URL hợp lệ kèm mô tả thay thế |

Block Kit có thể dùng trong message, modal và App Home. Mỗi bề mặt có tập block và quy tắc riêng; không giả định mọi block hoặc element dùng được ở mọi nơi. Khi xây dựng message, kiểm tra schema của đúng block và đúng bề mặt Slack mà ứng dụng đang dùng.

Ví dụ payload Block Kit:

```json
{
  "channel": "C0123456789",
  "text": "Cảnh báo: payment-api đang suy giảm.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Dịch vụ đang suy giảm"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*payment-api* đang có tỷ lệ lỗi cao. Nhóm vận hành cần kiểm tra ngay."
      }
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Mức độ*\nHigh"},
        {"type": "mrkdwn", "text": "*Trạng thái*\nInvestigating"},
        {"type": "mrkdwn", "text": "*Bắt đầu*\n10:42 UTC"},
        {"type": "mrkdwn", "text": "*Mã sự cố*\nINC-2026-0042"}
      ]
    },
    {"type": "divider"},
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Nguồn: Monitoring · Cập nhật tự động"}
      ]
    }
  ]
}
```

Ở đây, `text` ở cấp message là nội dung dự phòng có ý nghĩa. Nó hữu ích cho notification preview, client không hiển thị đầy đủ blocks và khả năng hỗ trợ tiếp cận. Không nên để `text` rỗng hoặc chỉ ghi “Notification” nếu người đọc cần biết bản chất cảnh báo.

## 3. Legacy message attachments là gì?

Trước khi Block Kit trở thành cách phổ biến để xây dựng giao diện message, Slack sử dụng message attachments. Một attachment thường có các trường như `fallback`, `color`, `pretext`, `author_name`, `title`, `title_link`, `text`, `fields`, `image_url`, `thumb_url`, `footer` và `ts`. Những trường này tạo kiểu trình bày cũ, chẳng hạn thanh màu bên trái, tiêu đề liên kết và danh sách field.

Ví dụ payload legacy attachment:

```json
{
  "channel": "C0123456789",
  "text": "Cảnh báo từ monitoring",
  "attachments": [
    {
      "fallback": "payment-api có tỷ lệ lỗi cao; mã sự cố INC-2026-0042",
      "color": "danger",
      "pretext": "Cần chú ý",
      "title": "payment-api đang suy giảm",
      "title_link": "https://status.example.com/incidents/INC-2026-0042",
      "text": "Nhóm vận hành đang điều tra nguyên nhân.",
      "fields": [
        {"title": "Mức độ", "value": "High", "short": true},
        {"title": "Trạng thái", "value": "Investigating", "short": true}
      ],
      "footer": "Monitoring"
    }
  ]
}
```

Legacy attachments vẫn có thể xuất hiện trong message cũ và một số tích hợp hiện hữu. Chúng không phải file được tải lên Slack. Tên `attachments` trong payload chỉ nói về một cấu trúc message; nó không có nghĩa Slack đã nhận một PDF, ảnh hoặc log file.

Với giao diện mới, nên ưu tiên Block Kit vì các block có schema rõ ràng, bố cục linh hoạt hơn và có thể kết hợp các interactive elements hiện đại. Khi bảo trì ứng dụng cũ, vẫn cần hiểu legacy attachments để đọc payload, xử lý message hoặc chuyển đổi dần. Không xóa trường `attachments` khỏi hệ thống mà chưa kiểm tra các consumer và message template đang dùng nó.

## 4. So sánh Block Kit và legacy attachments

| Tiêu chí | Block Kit | Legacy attachments |
|---|---|---|
| Cấu trúc | Mảng block và element có kiểu rõ ràng | Object attachment với các trường cũ |
| Bố cục | Linh hoạt, có nhiều loại block | Tập trường trình bày truyền thống |
| Tương tác | Button, select, date picker và element được hỗ trợ theo bề mặt | Có thể gặp action theo mô hình tương tác cũ |
| Khả năng bảo trì | Hợp với giao diện mới và schema hiện đại | Chủ yếu cần cho tương thích hoặc hệ thống cũ |
| File thực | Không tự tải file lên | Không tự tải file lên |
| Dự phòng cho client | Cần cung cấp `text` phù hợp ở cấp message | Thường có `fallback` trong attachment và vẫn cần xử lý text phù hợp |

Block Kit không phải một cách đổi tên cho legacy attachments. Cấu trúc JSON, tên trường và cách xử lý tương tác khác nhau. Ví dụ, màu thanh bên trái `color` của attachment không có nghĩa tương đương một block riêng trong Block Kit. Khi chuyển đổi, hãy thể hiện mức độ nghiêm trọng bằng tiêu đề, nội dung, icon hoặc context theo thiết kế mới, thay vì cố sao chép từng thuộc tính cũ.

Không nên gửi cả một bộ Block Kit và một attachment có nội dung trùng lặp chỉ để giữ hai giao diện. Nếu cần giai đoạn chuyển tiếp, hãy xác định client và consumer nào còn phụ thuộc vào attachment, thử nghiệm cách Slack hiển thị khi hai trường cùng xuất hiện và đặt thời điểm kết thúc tương thích. Với message mới, giữ một nguồn bố cục chính giúp tránh nội dung lặp hoặc khó đọc.

## 5. File đính kèm khác message attachments như thế nào?

File đính kèm là một đối tượng file thực trong Slack, ví dụ:

- Báo cáo sự cố dạng PDF.
- Ảnh chụp màn hình dashboard.
- File log đã loại bỏ thông tin nhạy cảm.
- Bản xuất CSV của số liệu vận hành.
- Tài liệu hướng dẫn xử lý sự cố.

File được tải lên bằng luồng Slack Files API hiện hành, sau đó có thể được chia sẻ vào conversation phù hợp. Trong Slack Java SDK, chọn phương thức upload phiên bản SDK đang hỗ trợ, chẳng hạn luồng `filesUploadV2`; với quy trình HTTP trực tiếp, dùng các bước upload file external theo tài liệu Slack hiện hành. Không dùng endpoint upload cũ hoặc tên phương thức cũ mà chưa xác nhận tình trạng hỗ trợ trong phiên bản API đang triển khai.

Luồng tổng quát:

1. Kiểm tra file có thuộc loại được phép chia sẻ, kích thước phù hợp và không chứa secret hoặc dữ liệu cá nhân không cần thiết.
2. Gọi Files API để tải file lên Slack.
3. Hoàn tất bước upload và chỉ định conversation được phép nhận file.
4. Kiểm tra phản hồi, lưu file ID hoặc permalink cần thiết theo chính sách ứng dụng.
5. Đăng message bằng Block Kit hoặc text để giải thích file là gì và vì sao người đọc cần xem.

Message có thể nói “Báo cáo chẩn đoán cho INC-2026-0042 đã được đính kèm” và cung cấp liên kết phù hợp. Block Kit có thể tạo phần giới thiệu và nút mở hệ thống nội bộ; file vẫn là một tài nguyên riêng được chia sẻ qua Files API.

Quyền xem file chịu ảnh hưởng bởi conversation mà file được chia sẻ và chính sách Slack. Không giả định rằng ai nhìn thấy message đều có thể tải mọi file từ một URL công khai. Tránh tự tạo public link cho log hoặc báo cáo nhạy cảm; ưu tiên chia sẻ trong conversation có đúng thành viên và kiểm tra quyền truy cập.

## 6. Gửi Block Kit bằng Slack Java SDK

Slack Java SDK cung cấp các builder để tạo block có kiểu thay vì tự ghép JSON. Cách này giúp code thể hiện rõ vai trò từng phần và giảm lỗi tên trường. Ví dụ dưới đây tạo message cảnh báo gồm header, section, fields, divider và context.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.model.block.LayoutBlock;
import java.io.IOException;
import java.util.List;
import org.springframework.stereotype.Service;

import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.context;
import static com.slack.api.model.block.Blocks.divider;
import static com.slack.api.model.block.Blocks.header;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.composition.BlockCompositions.asSectionFields;
import static com.slack.api.model.block.composition.BlockCompositions.asContextElements;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

@Service
public class SlackAlertPublisher {
    private final MethodsClient methods;

    public SlackAlertPublisher(MethodsClient methods) {
        this.methods = methods;
    }

    public String publish(String channelId, String incidentId)
            throws IOException, SlackApiException {

        List<LayoutBlock> blocks = asBlocks(
                header(h -> h.text(plainText("Dịch vụ đang suy giảm"))),
                section(s -> s.text(markdownText(
                        "*payment-api* đang có tỷ lệ lỗi cao. Nhóm vận hành cần kiểm tra."))),
                section(s -> s.fields(asSectionFields(
                        markdownText("*Mức độ*\nHigh"),
                        markdownText("*Trạng thái*\nInvestigating"),
                        markdownText("*Mã sự cố*\n" + incidentId),
                        markdownText("*Nguồn*\nMonitoring")))),
                divider(),
                context(c -> c.elements(asContextElements(
                        markdownText("Cập nhật tự động từ hệ thống hỗ trợ"))))
        );

        ChatPostMessageResponse response = methods.chatPostMessage(
                ChatPostMessageRequest.builder()
                        .channel(channelId)
                        .text("Cảnh báo: payment-api đang suy giảm. Mã sự cố " + incidentId)
                        .blocks(blocks)
                        .build());

        if (response == null || !response.isOk() || response.getTs() == null) {
            String error = response == null ? "empty_response" : response.getError();
            throw new IllegalStateException(
                    "Slack rejected alert: " + error);
        }

        return response.getTs();
    }
}
```

Đây là ví dụ về cách tổ chức builder; tên helper hoặc overload cụ thể có thể khác theo phiên bản Slack Java SDK mà dự án đang dùng. Kiểm tra Javadoc của phiên bản dependency đã khóa trước khi sao chép code. Điểm quan trọng là request chứa `text` dự phòng và `blocks` có cấu trúc; `channelId` phải là conversation ID đã được cấu hình và bot có quyền gửi vào đó.

Nếu dùng Block Kit Builder trên trang tài liệu Slack để phác thảo giao diện, hãy chuyển JSON đã kiểm tra vào test fixture hoặc template của ứng dụng. Không lưu một payload tùy ý do người dùng nhập rồi gửi trực tiếp mà không validate schema và đích nhận.

## 7. Thêm nút tương tác trong Block Kit

Block Kit có thể chứa button hoặc các element tương tác khác. Ví dụ, một cảnh báo có thể có nút “Mở sự cố” hoặc “Xác nhận đã nhận”. Nút không tự thực hiện hành động nghiệp vụ chỉ vì message được đăng; ứng dụng phải bật interactivity và xử lý payload tương tác tại endpoint đã cấu hình.

Ví dụ block actions:

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Xác nhận đã nhận"
      },
      "action_id": "acknowledge_incident",
      "value": "INC-2026-0042",
      "style": "primary"
    },
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Mở sự cố"
      },
      "url": "https://status.example.com/incidents/INC-2026-0042",
      "action_id": "open_incident"
    }
  ]
}
```

Khi người dùng nhấn nút có `action_id`, Slack gửi interaction payload tới Request URL của ứng dụng. Backend cần xác minh chữ ký request bằng Signing Secret, kiểm tra user, team, message và mã sự cố; sau đó thực hiện hành động có thẩm quyền. Không tin `value` là bằng chứng người dùng được phép xác nhận bất kỳ sự cố nào. Kiểm tra quyền ở hệ thống nghiệp vụ trước khi cập nhật trạng thái.

Slack yêu cầu ứng dụng phản hồi interaction nhanh; hãy acknowledge request trong thời hạn Slack quy định (thông thường khoảng ba giây), rồi xử lý tác vụ dài qua queue hoặc background worker. Nếu cần cập nhật message sau khi người dùng nhấn nút, lưu `channel` và `message ts` từ context phù hợp và dùng Web API với quyền tương ứng. Một nút không tự biến message thành một workflow có trạng thái nếu backend không quản lý trạng thái đó.

## 8. Nội dung dự phòng và khả năng tiếp cận

Block Kit trình bày đẹp trên Slack client, nhưng ứng dụng vẫn nên cung cấp `text` ở cấp message có nội dung rõ ràng. Slack có thể dùng text này cho notification preview hoặc bề mặt không hiển thị đầy đủ blocks. Người dùng dùng screen reader cũng cần thông tin có thể hiểu mà không phải suy ra từ màu sắc hoặc bố cục.

Thực hành tốt:

- Viết `text` ngắn gọn nhưng nêu sự kiện, dịch vụ và hành động cần làm.
- Dùng header cho tiêu đề, section cho giải thích, fields cho các cặp nhãn/giá trị.
- Không chỉ dùng màu `danger` hoặc `warning` để biểu thị mức độ; viết rõ “High”, “Warning” hoặc “Đã khôi phục”.
- Cung cấp `alt_text` có ý nghĩa cho image block.
- Giữ nội dung nút ngắn, diễn đạt hành động và tránh hai nút có nhãn gần giống nhưng ý nghĩa khác nhau.
- Không lạm dụng emoji, fields hoặc nhiều section khiến người đọc phải cuộn quá nhiều.
- Kiểm tra message trên desktop, mobile và các chế độ hỗ trợ tiếp cận.

Nếu Block Kit chứa một hình ảnh biểu đồ, hãy nêu kết luận quan trọng bằng text. Hình ảnh không nên là nơi duy nhất chứa thông tin cần hành động.

## 9. Chuyển legacy attachments sang Block Kit

Khi hiện đại hóa bot cũ, không cần chuyển mọi message trong một lần. Trước hết, tìm các template đang tạo trường `attachments` và xác định nội dung người dùng thực sự cần.

Một cách ánh xạ thường gặp:

| Legacy attachment | Block Kit gợi ý |
|---|---|
| `pretext` | Một `section` hoặc `context` đặt trước nội dung chính |
| `title` và `title_link` | `header` cho tiêu đề; dùng link trong `section` khi cần liên kết |
| `text` | `section` với `mrkdwn` hoặc `plain_text` phù hợp |
| `fields` | `section.fields` với từng cặp nhãn/giá trị |
| `color` | Thể hiện mức độ bằng từ ngữ, icon và cấu trúc; không sao chép màu như logic duy nhất |
| `footer` | `context` |
| `image_url` hoặc `thumb_url` | `image` block hoặc accessory phù hợp với bố cục |
| Legacy `actions` | `actions` block với button hoặc element tương ứng |
| `fallback` | `text` dự phòng ở cấp message với nội dung đầy đủ |

Quy trình chuyển đổi:

1. Ghi lại tất cả trường legacy đang dùng và xác định trường nào thực sự có ý nghĩa với người nhận.
2. Thiết kế Block Kit tương ứng, có `text` dự phòng.
3. Kiểm tra link, image URL, button action và giới hạn của từng block.
4. Chạy thử trong workspace phát triển và so sánh khả năng đọc trên các client.
5. Nếu cần tương thích consumer cũ, xác định cách xử lý payload trong giai đoạn chuyển tiếp; tránh hiển thị cùng nội dung hai lần.
6. Chuyển dần template, theo dõi lỗi và loại bỏ code legacy khi không còn consumer phụ thuộc.

Không chuyển `fallback` thành một block hiển thị giống hệt rồi đồng thời giữ nguyên attachment cũ trong cùng message mà chưa thử nghiệm. Cần kiểm tra cách Slack render khi payload chứa cả `blocks` và `attachments`, cũng như cách các consumer đọc message. Với message mới, dùng Block Kit làm nguồn bố cục chính.

## 10. Chia sẻ file cùng một message Block Kit

Nếu cảnh báo cần kèm file log hoặc báo cáo, hãy tách hai thao tác:

1. Upload và chia sẻ file bằng Files API tới conversation được phép.
2. Đăng message Block Kit giải thích nội dung file, mã sự cố và hành động tiếp theo.

Ví dụ nội dung message:

```text
Báo cáo chẩn đoán cho INC-2026-0042 đã được chia sẻ trong channel.
File đã loại bỏ token, thông tin xác thực và dữ liệu khách hàng.
Chỉ tải xuống nếu bạn có quyền xử lý sự cố này.
```

Không giả định rằng một URL trong `image_url`, `title_link` hoặc `ref_url` sẽ upload file. Các trường link chỉ tham chiếu tới tài nguyên có sẵn; chúng không tạo file object trong Slack. Nếu file cần được lưu trong Slack, sử dụng Files API và quản lý quyền chia sẻ riêng.

Trước khi upload, kiểm tra file có chứa secret, email, thông tin khách hàng hoặc dữ liệu vận hành nhạy cảm không. Nếu cần chia sẻ log, hãy lọc hoặc che dữ liệu trước khi tải lên. Đặt chính sách lưu giữ và xóa file theo yêu cầu tổ chức; message Block Kit không thay thế quản lý vòng đời file.

## 11. Giới hạn payload và kiểm thử Block Kit

Block Kit có giới hạn số lượng block, độ dài text và số element theo từng block. Các giới hạn có thể khác nhau giữa message, modal, Home tab và loại block. Trước khi triển khai, kiểm tra giới hạn hiện hành trong tài liệu Slack cho từng loại block thay vì dùng một con số chung cho mọi bề mặt.

Ứng dụng nên validate payload trước khi gọi Slack:

- `blocks` là mảng hợp lệ và mỗi block có `type` cùng các trường bắt buộc.
- `action_id` duy nhất trong phạm vi cần xử lý để backend định tuyến đúng thao tác.
- `text` hoặc `plain_text` có nội dung, không vượt giới hạn của element.
- URL dùng HTTPS và thuộc nguồn đáng tin cậy khi nghiệp vụ yêu cầu.
- `alt_text` có ý nghĩa cho hình ảnh.
- Nội dung động được escape hoặc mã hóa đúng cách trước khi đưa vào `mrkdwn`.
- Không đưa token, webhook URL hoặc dữ liệu nhạy cảm vào blocks, attachment hay file.

Các trường hợp nên kiểm thử:

1. Message Block Kit có `text` dự phòng và hiển thị đúng trên Slack desktop/mobile.
2. Header, section, fields, context và divider xuất hiện theo thứ tự mong muốn.
3. Message có dữ liệu động rỗng hoặc quá dài được xử lý trước khi gửi.
4. Legacy attachment cũ vẫn được đọc đúng trong các consumer cần tương thích.
5. Message mới không vô tình lặp nội dung khi có cả `blocks` và `attachments`.
6. Button gửi đúng `action_id`, value và message context; backend xác minh chữ ký và quyền người dùng.
7. File upload thành công trước khi message thông báo file được đăng.
8. File nhạy cảm bị từ chối hoặc được làm sạch trước khi upload.
9. Payload vượt giới hạn bị phát hiện ở unit test thay vì chỉ thất bại trong production.
10. Log không chứa token, webhook URL hoặc nội dung file nhạy cảm.

Sử dụng Slack Block Kit Builder để thử bố cục, nhưng vẫn cần integration test với app thật vì quyền, interactivity, file sharing và hiển thị phụ thuộc cấu hình workspace. Kiểm thử gửi message trên channel sandbox, không dùng channel production để thử nút gây thay đổi dữ liệu hoặc upload file thử nghiệm.

## 12. Ví dụ chọn cách biểu diễn cho hệ thống hỗ trợ

Giả sử ứng dụng hỗ trợ có ba nhu cầu:

- Cảnh báo `SERVICE_DEGRADED` cần tiêu đề, mức độ, trạng thái và nút mở sự cố: dùng Block Kit.
- Một bot cũ đang gửi báo cáo bằng `attachments` với `color`, `fields` và `fallback`: tiếp tục đọc được payload cũ trong giai đoạn chuyển đổi, sau đó chuyển template sang Block Kit.
- Sự cố cần cung cấp file chẩn đoán: upload file bằng Files API, chia sẻ trong channel phù hợp và đăng Block Kit message để mô tả file.

Với cảnh báo mới, dịch vụ Spring tạo `blocks` từ dữ liệu nghiệp vụ đã được xác thực, đặt `text` dự phòng rõ ràng và gửi qua `chat.postMessage`. Khi người trực nhấn “Xác nhận đã nhận”, endpoint interactivity xác minh request, kiểm tra người dùng có quyền nhận sự cố và cập nhật hệ thống nguồn. Nếu cần cập nhật message, ứng dụng dùng Web API và lưu `channel` cùng `ts`. File log được upload riêng và chỉ chia sẻ cho conversation có đúng thành viên.

Thiết kế này giữ ranh giới rõ ràng: Block Kit định dạng nội dung message; legacy attachments được duy trì để tương thích; Files API quản lý file thực; backend vẫn chịu trách nhiệm xác thực, phân quyền và xử lý hành động. Nhờ đó, thông báo dễ đọc mà không nhầm một bố cục message với một tài liệu được chia sẻ.

## Tài liệu tham khảo

- [Slack: Block Kit](https://docs.slack.dev/block-kit/)
- [Slack: Block Kit blocks](https://docs.slack.dev/reference/block-kit/blocks/)
- [Slack: Message attachments](https://docs.slack.dev/messaging/attachments/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Files API](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: Interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)

## Kết luận

Block Kit là cách xây dựng bố cục message hiện đại bằng các block có cấu trúc và element tương tác. Legacy attachments là định dạng message cũ vẫn cần hiểu khi bảo trì tích hợp hiện hữu; chúng không phải file. File đính kèm là tài nguyên được tải lên và chia sẻ bằng Files API, có quyền truy cập và vòng đời riêng. Hãy ưu tiên Block Kit cho message mới, cung cấp `text` dự phòng, chuyển đổi legacy attachments có kiểm soát và upload file qua luồng Files API. Khi tách rõ ba khái niệm này, ứng dụng Java/Spring có thể gửi thông báo dễ đọc, dễ bảo trì và chia sẻ tài liệu đúng phạm vi.
