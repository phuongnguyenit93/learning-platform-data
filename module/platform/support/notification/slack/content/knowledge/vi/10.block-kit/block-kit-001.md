# Block, element, composition object và thứ tự hiển thị

Block Kit là hệ thống thành phần giao diện của Slack để trình bày message và các view tương tác. Một payload Block Kit không phải một chuỗi văn bản duy nhất: nó là danh sách các block; mỗi block có thể chứa element và composition object theo cấu trúc mà Slack quy định. Hiểu đúng ba lớp này giúp ứng dụng Java/Spring tạo cảnh báo dễ đọc, đặt nút thao tác đúng vị trí và xử lý tương tác mà không nhầm cấu trúc hiển thị với quyền gửi.

Trong `SUPPORT_NOTIFICATION_SLACK`, ứng dụng có thể gửi Block Kit qua Slack Web API `chat.postMessage` bằng Slack SDK hoặc qua Incoming Webhooks khi webhook và payload hỗ trợ. Block Kit quyết định nội dung và bố cục message. Token, OAuth scopes, installation, channel ID và thread timestamp vẫn được quản lý riêng theo cơ chế gửi.

## 1. Mô hình ba lớp

Một message Block Kit thường có mảng `blocks` ở cấp cao nhất. Mỗi phần tử trong mảng là một block. Block có thể chứa element hoặc composition object tùy loại block.

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| Block | Thành phần bố cục cấp cao, xếp thành các hàng trong message hoặc view | `section`, `header`, `divider`, `context`, `actions`, `image`, `input` |
| Element | Thành phần điều khiển hoặc nội dung được đặt bên trong một số block | `button`, `static_select`, `datepicker`, `checkboxes`, `plain_text_input` |
| Composition object | Đối tượng dữ liệu nhỏ dùng để mô tả văn bản, lựa chọn hoặc cấu hình hành vi | text object, `option`, `option_group`, `confirm`, `dispatch_action_config` |

Ví dụ, một block `section` chứa text object và có thể có một button làm `accessory`. Button là element; nhãn của button lại là text composition object. Cả section và button đều nằm trong cấu trúc block, nhưng chúng không cùng cấp và không thể thay thế nhau.

```mermaid
flowchart TD
    A[Message payload] --> B[blocks array]
    B --> C[Block: section]
    B --> D[Block: divider]
    B --> E[Block: actions]
    C --> F[Composition: text object]
    C --> G[Element: button accessory]
    E --> H[Element: select]
    H --> I[Composition: option objects]
```

## 2. Block: đơn vị bố cục cấp cao

Block xác định một phần của giao diện và thường có trường `type`. Một số block có `block_id` để nhận diện block trong payload tương tác. Các block thường gặp khi gửi cảnh báo gồm:

| Block | Công dụng | Trường hoặc nội dung thường dùng |
|---|---|---|
| `header` | Tiêu đề ngắn, nổi bật | `text` là plain-text object |
| `section` | Nội dung chính, có thể kết hợp fields và accessory | `text`, `fields`, `accessory` |
| `divider` | Đường phân cách giữa các phần | Thường chỉ cần `type` và `block_id` tùy chọn |
| `context` | Metadata hoặc ghi chú phụ với kiểu chữ nhỏ | `elements` chứa text hoặc image elements phù hợp |
| `image` | Hiển thị một ảnh | `image_url`, `alt_text`, có thể có `title` |
| `actions` | Gom các điều khiển tương tác thành một hàng | `elements` như button hoặc select |
| `input` | Trường nhập dữ liệu trong view tương tác, thường là modal | `label`, `element`, `optional`, `dispatch_action` |

Slack còn có các block dành cho nội dung và bề mặt cụ thể khác, ví dụ `rich_text`, `file`, `video` hoặc `table`. Không phải block nào cũng phù hợp với mọi bề mặt hoặc mọi use case. Khi thiết kế message cảnh báo, nên ưu tiên những block đơn giản được hỗ trợ rộng rãi và kiểm tra tài liệu block tương ứng nếu dùng tính năng chuyên biệt.

### `section`: phần nội dung linh hoạt

`section` phù hợp để trình bày mô tả sự cố, trạng thái, thông tin người nhận hoặc một nhóm trường. Nó có thể chứa `text` dạng plain text/Markdown, `fields` để trình bày các giá trị ngắn theo cột và một `accessory` như button, image hoặc select được hỗ trợ.

Ví dụ:

```json
{
  "type": "section",
  "block_id": "incident_summary",
  "text": {
    "type": "mrkdwn",
    "text": "*Thanh toán lỗi*\nDịch vụ `payment-api` trả về lỗi khi xử lý giao dịch."
  },
  "fields": [
    {"type": "mrkdwn", "text": "*Mức độ*\nP1"},
    {"type": "mrkdwn", "text": "*Môi trường*\nProduction"}
  ],
  "accessory": {
    "type": "button",
    "action_id": "open_incident",
    "text": {"type": "plain_text", "text": "Mở sự cố"},
    "value": "INC-1042"
  }
}
```

Trong ví dụ này, section là block; button là element được đặt ở vị trí accessory; hai text object trong `text` và `fields` là composition object. `action_id` giúp backend nhận diện loại thao tác khi Slack gửi interactive payload.

### `actions`: nhóm điều khiển

`actions` dùng để đặt một hoặc nhiều element tương tác thành một nhóm, chẳng hạn button “Nhận xử lý”, select chọn mức độ hoặc menu thao tác. Thứ tự phần tử trong `elements` cũng có ý nghĩa hiển thị. Mỗi element tương tác nên có `action_id` phù hợp để listener phân biệt hành động.

### `input`: trường nhập trong view

`input` thường được dùng trong modal để yêu cầu người dùng nhập dữ liệu hoặc chọn giá trị. Bên trong block có element như `plain_text_input`, `static_select`, `datepicker` hoặc các điều khiển được hỗ trợ. Không đưa `input` vào message thông thường nếu bề mặt đó không hỗ trợ block này; hãy dùng modal hoặc view phù hợp.

## 3. Element: điều khiển nằm bên trong block

Element là thành phần cụ thể mà người dùng có thể nhấn, chọn hoặc nhập. Element không phải block cấp cao. Vị trí hợp lệ phụ thuộc loại element và loại block: ví dụ button có thể là `accessory` trong `section` hoặc một phần tử của `actions`; `plain_text_input` thường nằm trong `input` block của modal.

| Element | Tác dụng | Vị trí thường gặp |
|---|---|---|
| `button` | Kích hoạt một hành động | `section.accessory`, `actions.elements` |
| `static_select` | Chọn một option được cung cấp sẵn | `section.accessory`, `actions.elements`, `input.element` |
| `external_select` | Tìm lựa chọn từ nguồn dữ liệu bên ngoài qua options request | Vị trí select được hỗ trợ |
| `multi_static_select` | Chọn nhiều option tĩnh | `actions` hoặc `input` theo hỗ trợ |
| `users_select`, `conversations_select` | Chọn user hoặc conversation Slack | Các vị trí element được hỗ trợ |
| `datepicker`, `timepicker` | Chọn ngày hoặc giờ | Accessory, actions hoặc input tùy loại |
| `checkboxes`, `radio_buttons` | Chọn nhiều hoặc một lựa chọn | `actions` hoặc `input` |
| `overflow` | Hiển thị menu thao tác gọn | `section.accessory` hoặc vị trí được hỗ trợ |
| `plain_text_input` | Nhập văn bản | Thường là element của `input` block trong modal |

Không thể đặt tùy ý mọi element vào mọi block. Ví dụ, `plain_text_input` không phải một block độc lập; nó là element được đặt trong `input` block của view. Khi chọn element, kiểm tra đúng vị trí mà Slack cho phép và giới hạn của từng loại.

### Nhận diện element tương tác

Một element tương tác thường có `action_id`, một chuỗi do ứng dụng định nghĩa để nhận diện thao tác. Button có thể có `value` để gửi mã nghiệp vụ như `INC-1042`; select có thể trả về option được chọn. `action_id` và `value` không phải bí mật, không phải OAuth scope và không tự xác thực người dùng.

Ví dụ button:

```json
{
  "type": "button",
  "action_id": "ack_incident",
  "text": {
    "type": "plain_text",
    "text": "Nhận xử lý"
  },
  "value": "INC-1042",
  "style": "primary"
}
```

Backend cần xác minh request Slack (ví dụ signing secret trong HTTP mode), kiểm tra user có quyền thực hiện nghiệp vụ và xác thực `value` với dữ liệu nội bộ. Không tin `value` chỉ vì nó xuất hiện trong payload từ button.

## 4. Composition object: dữ liệu được lồng trong block hoặc element

Composition object không tạo thêm một hàng bố cục. Nó mô tả nội dung hoặc cấu hình cho một block/element. Những loại thường gặp gồm:

| Composition object | Công dụng | Ví dụ trường |
|---|---|---|
| Text object | Mô tả văn bản plain text hoặc Markdown | `type`, `text`, đôi khi `emoji` hoặc `verbatim` |
| Option object | Một lựa chọn trong select, checkbox hoặc radio | `text`, `value`, `description`, `url` tùy loại |
| Option group | Gom các option thành nhóm | `label`, `options` |
| Confirm object | Yêu cầu người dùng xác nhận trước một hành động | `title`, `text`, `confirm`, `deny` |
| Dispatch action config | Quy định thời điểm gửi action khi người dùng tương tác với input | `trigger_actions_on` |
| Filter object | Giới hạn loại conversation có thể chọn | `include`, `exclude_external_shared_channels`, `exclude_bot_users` tùy schema |

### Text object: `plain_text` và `mrkdwn`

Text object thường có `type` là `plain_text` hoặc `mrkdwn`:

- `plain_text` hiển thị văn bản nguyên dạng. Dùng cho nhãn button, tiêu đề hoặc nội dung không cần định dạng Markdown.
- `mrkdwn` cho phép dùng cú pháp định dạng của Slack như `*đậm*`, `_nghiêng_`, dấu xuống dòng và cách tham chiếu Slack phù hợp.

Không giả định Markdown thông thường của GitHub được Slack hỗ trợ đầy đủ. Các liên kết, mention user/channel và định dạng đặc thù nên theo cú pháp Slack. Dữ liệu người dùng hoặc log không tin cậy cần được escape hoặc chuyển sang plain text phù hợp để tránh định dạng ngoài ý muốn.

### Option và option group

Option object thường có `text` là plain-text object và `value` là chuỗi mà backend nhận lại khi người dùng chọn. `value` nên là mã nghiệp vụ ngắn, không phải token hay dữ liệu nhạy cảm. Option group chỉ gom các option để danh sách dài dễ tìm hơn; nó không phải block độc lập.

Ví dụ select:

```json
{
  "type": "static_select",
  "action_id": "select_severity",
  "placeholder": {
    "type": "plain_text",
    "text": "Chọn mức độ"
  },
  "options": [
    {
      "text": {"type": "plain_text", "text": "P1 - Nghiêm trọng"},
      "value": "P1"
    },
    {
      "text": {"type": "plain_text", "text": "P2 - Cao"},
      "value": "P2"
    }
  ]
}
```

## 5. Thứ tự hiển thị được quyết định bởi mảng `blocks`

Slack hiển thị các block theo thứ tự trong mảng `blocks` của payload. Block đầu tiên nằm trước, block tiếp theo nằm sau. Không có thuộc tính CSS `order` hoặc tọa độ tùy ý để di chuyển block tới vị trí bất kỳ. Nếu muốn đổi bố cục, hãy sắp xếp lại các phần tử của mảng trước khi gửi hoặc cập nhật message/view.

Ví dụ message cảnh báo có thứ tự:

1. `header`: tiêu đề sự cố.
2. `section`: mô tả, mức độ và dịch vụ bị ảnh hưởng.
3. `divider`: phân cách phần nội dung.
4. `section`: hướng dẫn hoặc thông tin điều tra.
5. `actions`: button nhận xử lý và menu thao tác.
6. `context`: mã sự kiện, thời gian cập nhật hoặc nguồn cảnh báo.

```json
{
  "text": "P1: payment-api đang lỗi. Mở sự cố INC-1042 để xử lý.",
  "blocks": [
    {
      "type": "header",
      "text": {"type": "plain_text", "text": "Sự cố P1: payment-api"}
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Trạng thái:* Đang gián đoạn\n*Ảnh hưởng:* Giao dịch thanh toán thất bại"
      }
    },
    {"type": "divider"},
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Kiểm tra dashboard và log của `payment-api`. Cập nhật tiến độ trong thread này."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_actions",
      "elements": [
        {
          "type": "button",
          "action_id": "ack_incident",
          "text": {"type": "plain_text", "text": "Nhận xử lý"},
          "value": "INC-1042",
          "style": "primary"
        },
        {
          "type": "button",
          "action_id": "open_runbook",
          "text": {"type": "plain_text", "text": "Runbook"},
          "url": "https://example.com/runbooks/payment-api"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Event `evt-9021` · Nguồn: monitoring"}
      ]
    }
  ]
}
```

Trong block `actions`, các element được sắp theo thứ tự trong `elements`. Trong `context`, các element cũng được trình bày theo thứ tự của danh sách. `section.fields` được bố trí theo dạng cột do Slack quản lý; `accessory` nằm cạnh phần nội dung section theo layout của Slack. Vì vậy, thứ tự mảng quyết định thứ tự tổng thể, còn vị trí bên trong một block tuân theo schema và quy tắc hiển thị của block đó.

Trên màn hình nhỏ hoặc các bề mặt khác nhau, Slack có thể điều chỉnh cách trình bày để phù hợp không gian. Không nên phụ thuộc vào một vị trí pixel cụ thể. Đặt thông tin quan trọng trước, dùng header và divider để phân cấp, và giữ hành động chính ở vị trí dễ tìm.

## 6. `block_id` và `action_id` trong tương tác

`block_id` định danh một block trong message hoặc view; `action_id` định danh element tương tác để ứng dụng biết listener nào cần xử lý. Hai trường phục vụ hai cấp khác nhau.

| Trường | Gắn với | Mục đích |
|---|---|---|
| `block_id` | Block | Nhận diện vùng giao diện hoặc block phát sinh tương tác |
| `action_id` | Element tương tác | Phân loại hành động như `ack_incident` hoặc `select_severity` |
| `value` | Element tương tác | Gửi mã tham chiếu hoặc giá trị nghiệp vụ về backend |

Nên đặt ID rõ nghĩa và duy nhất trong ngữ cảnh message/view tương ứng. Khi cập nhật message hoặc view có tương tác, tạo ID phù hợp cho phiên bản layout mới theo quy tắc của Slack để tránh payload cũ bị hiểu nhầm. Không dùng `block_id` hoặc `action_id` để thay cho kiểm tra quyền; backend phải xác thực user, workspace, message và trạng thái nghiệp vụ trước khi thực hiện hành động.

Khi Slack gửi interaction payload, backend có thể nhận thông tin về user, team, container, message/view và action đã kích hoạt. Hãy dùng các trường này để đối chiếu installation và ngữ cảnh, sau đó gọi logic nghiệp vụ. Trong HTTP mode, xác minh chữ ký bằng signing secret trước khi parse và xử lý payload; trong Socket Mode, xử lý envelope theo cơ chế kết nối đã cấu hình.

## 7. Gửi Block Kit bằng Java Slack SDK

Slack SDK for Java cung cấp model và builder cho block, element và composition object. Ví dụ sau tạo một section có button accessory, divider và context block:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.model.block.Blocks;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.model.block.SectionBlock;
import com.slack.api.model.block.DividerBlock;
import com.slack.api.model.block.ContextBlock;
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;
import com.slack.api.model.block.element.ButtonElement;
import java.util.List;

public class IncidentBlockPublisher {
    private final MethodsClient methods;

    public IncidentBlockPublisher(MethodsClient methods) {
        this.methods = methods;
    }

    public String publish(String channelId, String incidentId) throws Exception {
        List<LayoutBlock> blocks = Blocks.asBlocks(
            SectionBlock.builder()
                .blockId("incident_summary")
                .text(MarkdownTextObject.builder()
                    .text("*Thanh toán lỗi*\nDịch vụ `payment-api` đang gián đoạn.")
                    .build())
                .accessory(ButtonElement.builder()
                    .actionId("ack_incident")
                    .text(PlainTextObject.builder().text("Nhận xử lý").build())
                    .value(incidentId)
                    .style("primary")
                    .build())
                .build(),
            DividerBlock.builder().build(),
            ContextBlock.builder()
                .elements(List.of(MarkdownTextObject.builder()
                    .text("Nguồn: monitoring").build()))
                .build()
        );

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text("Cảnh báo thanh toán: " + incidentId)
            .blocks(blocks)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack message failed: " + response.getError()
            );
        }
        return response.getTs();
    }
}
```

Ví dụ giả định `MethodsClient` đã được tạo bằng bot token của đúng installation và có scope `chat:write`, đồng thời bot có quyền truy cập channel. Các tên builder và overload có thể thay đổi theo phiên bản Slack SDK đang dùng; hãy đối chiếu dependency thực tế khi tích hợp. Nếu dùng Incoming Webhook, có thể gửi cùng cấu trúc Block Kit qua webhook client nhưng response webhook chuẩn không trả về `ts` của message.

Trường `text` ở cấp message là nội dung fallback hữu ích cho notification preview và khả năng truy cập, đặc biệt khi message có blocks. Không nên chỉ dựa vào button hoặc hình ảnh để truyền thông tin quan trọng; nội dung chính phải được thể hiện bằng văn bản phù hợp.

## 8. Giới hạn và quy tắc thiết kế

Block Kit có giới hạn theo block type và bề mặt hiển thị. Message thông thường hỗ trợ tối đa 50 blocks; modal và Home tab hỗ trợ tối đa 100 blocks theo giới hạn phổ biến của Slack. Từng block còn có giới hạn riêng, chẳng hạn độ dài text, số fields hoặc số elements. Kiểm tra tài liệu block cụ thể khi payload tiến gần giới hạn và xử lý lỗi validation từ Slack.

Một số nguyên tắc thiết kế:

- Chỉ dùng block và element được hỗ trợ trên bề mặt đích: message, modal hoặc Home tab.
- Đặt nội dung quan trọng lên đầu; không buộc người nhận phải đọc nhiều block phụ mới hiểu cảnh báo.
- Dùng `header`, `section`, `divider` và `context` để phân cấp; không lạm dụng block chỉ để trang trí.
- Dùng `plain_text` cho nhãn và nội dung không cần định dạng; dùng `mrkdwn` khi cần nhấn mạnh hoặc liên kết theo cú pháp Slack.
- Với button và select, đặt `action_id` có ý nghĩa, `value` ngắn và không chứa bí mật.
- Giữ fallback text ở cấp message khi phù hợp; không để thông tin quan trọng chỉ nằm trong hình hoặc control.
- Tôn trọng giới hạn số lượng option, element, text length và số block của từng loại.
- Xem payload từ người dùng là dữ liệu không tin cậy; escape nội dung Markdown và xác thực giá trị action ở backend.
- Kiểm tra message preview trên desktop và mobile; Slack điều chỉnh layout theo bề mặt và kích thước hiển thị.

## 9. Kiểm thử cấu trúc và thứ tự hiển thị

Nên kiểm thử cả JSON/model trước khi gửi và hành vi tương tác sau khi Slack nhận message:

1. **Schema:** mọi block có `type` hợp lệ và chứa đúng trường bắt buộc.
2. **Lồng ghép:** element nằm trong vị trí được phép; composition object có đúng schema.
3. **Thứ tự:** mảng `blocks` giữ đúng thứ tự tiêu đề, nội dung, phân cách, hành động và metadata.
4. **Element order:** các button/select trong `actions.elements` xuất hiện theo thứ tự mong muốn.
5. **ID:** `block_id` và `action_id` không trùng ngoài ý muốn; listener ánh xạ đúng action.
6. **Fallback:** message có text fallback phù hợp và thông tin chính vẫn đọc được khi không thao tác được button.
7. **Giới hạn:** số block, độ dài text, fields và options nằm trong giới hạn của từng block/bề mặt.
8. **Quyền:** token có scope `chat:write`, bot truy cập được conversation và installation khớp workspace.
9. **Interaction:** button/select trả payload đúng; backend xác minh request và kiểm tra quyền người dùng trước khi xử lý.
10. **Responsive:** kiểm tra trên desktop/mobile để bảo đảm thứ tự nội dung vẫn dễ hiểu khi layout thay đổi.

Nếu Slack trả `invalid_blocks` hoặc lỗi tham số, ghi lại mã lỗi, destination key và correlation ID; tránh log token hoặc dữ liệu nhạy cảm. Có thể kiểm tra JSON bằng unit test trước, sau đó gửi tới workspace thử nghiệm để xác nhận Slack render đúng. Không coi HTTP 200 là đủ nếu Web API response có `ok: false`.

Khi thiết kế Block Kit, hãy giữ ranh giới rõ: block tạo bố cục, element tạo điều khiển và composition object mô tả dữ liệu bên trong. Mảng `blocks` quyết định thứ tự tổng thể; schema của từng block quyết định vị trí element và nội dung con. Cấu trúc này giúp cảnh báo Slack dễ đọc, có hành động phù hợp và vẫn tuân thủ cơ chế định tuyến, token và quyền của ứng dụng Java/Spring.
