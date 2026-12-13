# Giới hạn số block, độ dài text và loại phần tử theo surface

Block Kit cho phép tạo thông điệp Slack có cấu trúc bằng các block như `header`, `section`, `context`, `actions` và các phần tử tương tác như button hoặc select. Mỗi surface của Slack có giới hạn riêng: message được gửi vào channel, modal hiển thị trong giao diện tương tác và Home tab của ứng dụng. Một payload hợp lệ về JSON vẫn có thể bị Slack từ chối nếu vượt số block, độ dài text, số phần tử lồng nhau hoặc dùng loại block không được hỗ trợ trên surface đó.

Trong ứng dụng Java/Spring, nên xem việc dựng Block Kit là một bước có kiểm soát schema. Formatter tạo nội dung; bước validation kiểm tra giới hạn theo surface; sau đó adapter mới serialize và gửi tới Slack. Việc này giúp phát hiện payload sai trước khi cảnh báo tới channel vận hành, tránh retry một payload chắc chắn sẽ bị từ chối.

```mermaid
flowchart TD
    A[Du lieu nghiep vu] --> B[Chon surface]
    B --> C[Tao blocks va elements]
    C --> D[Kiem tra loai block duoc ho tro]
    D --> E[Kiem tra so luong va do dai]
    E --> F{Payload hop le?}
    F -->|Co| G[Serialize JSON UTF-8]
    F -->|Khong| H[Tra validation error]
    G --> I[Slack API hoac Incoming Webhook]
    I --> J[Doc response va ghi nhan ket qua]
```

## 1. Ba surface chính của Block Kit

Block Kit được dùng ở ba nơi phổ biến:

| Surface | Cách hiển thị | API thường dùng | Giới hạn tổng số block |
|---|---|---|---:|
| Message | Thông điệp trong channel hoặc DM | `chat.postMessage`, `chat.update`, Incoming Webhooks | 50 |
| Modal | Hộp thoại tương tác mở trên giao diện Slack | `views.open`, `views.push`, `views.update` | 100 |
| Home tab | Trang chủ của Slack app trong workspace | `views.publish` | 100 |

Giới hạn trên áp dụng cho mảng `blocks` của từng surface. Không cộng block giữa nhiều message hoặc nhiều view. Một message có 50 block vẫn không thể dùng quy tắc 100 block của modal. Tương tự, một modal có 100 block không có nghĩa có thể gửi 100 block vào channel.

Với hệ thống thông báo, message thường là surface chính. Modal và Home tab phù hợp khi ứng dụng cần cho người dùng xem thông tin hoặc nhập lựa chọn trong giao diện Slack. Không nên tạo modal chỉ để hiển thị một cảnh báo đơn giản; một message ngắn trong channel thường dễ theo dõi và ít thao tác hơn.

## 2. Loại block cần chọn theo surface

Các block thông dụng có mức hỗ trợ khác nhau. Bảng sau tập trung vào những block thường gặp trong quy trình thông báo và tương tác; đây không phải danh sách đầy đủ mọi block hoặc mọi biến thể API.

| Block | Message | Modal | Home tab | Công dụng |
|---|:---:|:---:|:---:|---|
| `section` | Có | Có | Có | Nội dung chính, text và fields |
| `header` | Có | Có | Có | Tiêu đề ngắn |
| `context` | Có | Có | Có | Metadata hoặc ghi chú phụ |
| `divider` | Có | Có | Có | Tách nhóm nội dung |
| `image` | Có | Có | Có | Hình ảnh kèm mô tả thay thế |
| `actions` | Có | Có | Có | Nhóm phần tử tương tác |
| `input` | Không | Có | Không | Trường nhập liệu trong modal |

Một số block chuyên biệt, chẳng hạn block hiển thị file hoặc video, có yêu cầu và phạm vi hỗ trợ riêng. Nếu dùng block ngoài nhóm phổ biến ở trên, cần kiểm tra Block Kit reference của đúng loại block và đúng surface trước khi triển khai. Không suy luận rằng block hiển thị được trong message thì cũng dùng được trong modal hoặc Home tab.

### Message

Message dùng cho thông báo tới channel hoặc DM. Payload thường có `text` cấp cao nhất và có thể có `blocks`. `text` là nội dung dự phòng có ý nghĩa khi block không được hiển thị đầy đủ hoặc được đọc bởi công nghệ hỗ trợ. Với Incoming Webhook, URL đã gắn với channel cấu hình; với `chat.postMessage`, ứng dụng truyền channel ID.

Message hỗ trợ các block trình bày như `section`, `header`, `context`, `divider`, `image` và `actions`. Các phần tử tương tác trong message cần Slack app được cấu hình Interactivity và endpoint xử lý tương tác nếu ứng dụng muốn nhận callback. Nút có `url` chỉ điều hướng người dùng; nó không tự gửi action payload về backend.

### Modal

Modal là view có tiêu đề, nội dung block và có thể có nút submit/close. `input` block được thiết kế cho modal để thu thập dữ liệu. Mỗi input block cần một label và một element phù hợp, ví dụ `plain_text_input`, select hoặc datepicker. Khi gửi view qua `views.open` hoặc `views.push`, phải cung cấp trigger ID hợp lệ theo luồng tương tác Slack.

Modal có các trường cấp view như `title`, `submit`, `close`, `callback_id` và `private_metadata`. Các trường này có giới hạn riêng, không tính vào số block. Ví dụ, text của title, submit và close ngắn hơn nhiều so với nội dung section; không dùng giới hạn 3.000 ký tự của section cho các trường này.

### Home tab

Home tab là giao diện cố định của Slack app cho từng người dùng. Ứng dụng xuất bản view bằng `views.publish`; nội dung có thể gồm block trình bày và phần tử tương tác được hỗ trợ. Home tab phù hợp để hiển thị trạng thái đăng ký, danh sách dịch vụ theo dõi hoặc các lựa chọn cá nhân.

Home tab không phải message trong channel. Không dựa vào `text` fallback cấp message khi thiết kế Home tab; hãy xây dựng view theo schema của Home tab. Khi cập nhật, cần xử lý đúng user ID và trạng thái view theo Slack API.

## 3. Giới hạn số lượng và độ dài thường gặp

Các giới hạn quan trọng cho những block và element thường dùng:

| Thành phần | Giới hạn thường gặp |
|---|---:|
| Blocks trong message | Tối đa 50 |
| Blocks trong modal | Tối đa 100 |
| Blocks trong Home tab | Tối đa 100 |
| `section.text` | Tối đa 3.000 ký tự |
| `section.fields` | Tối đa 10 phần tử |
| Mỗi field trong section | Tối đa 2.000 ký tự |
| `header.text` | Tối đa 150 ký tự |
| `context.elements` | Tối đa 10 phần tử |
| `actions.elements` | Tối đa 25 phần tử |
| Button text | Tối đa 75 ký tự |
| `block_id` | Tối đa 255 ký tự |
| `action_id` | Tối đa 255 ký tự |
| Image `alt_text` | Tối đa 2.000 ký tự |

Đây là các giới hạn phổ biến cần kiểm tra khi tạo payload; một số element có thêm giới hạn riêng cho placeholder, option, value, URL hoặc confirmation dialog. Giới hạn có thể được Slack cập nhật và có thể khác giữa field có tên giống nhau ở các loại block khác nhau. Trước khi phát hành, đối chiếu Block Kit reference của từng object đang dùng.

Với message API, trường `text` cấp cao nhất có giới hạn riêng (hiện thường được tài liệu Slack nêu tối đa 40.000 ký tự). Không dùng con số này cho `section.text`, `header.text` hoặc button label. Mỗi field phải tuân theo giới hạn riêng của nó.

Đơn vị ký tự của API không đồng nghĩa số emoji hoặc số glyph người đọc nhìn thấy. Trong Java, `String.length()` đếm UTF-16 code unit. Khi cắt văn bản tiếng Việt có dấu hoặc emoji kết hợp, không cắt giữa surrogate pair hay grapheme cluster. Hãy rút gọn theo ranh giới an toàn và vẫn tuân thủ giới hạn API.

## 4. Giới hạn riêng của các block phổ biến

### Section block

`section` có thể chứa `text`, `fields` và một accessory. `text` có thể dài tối đa 3.000 ký tự. Nếu dùng `fields`, mảng có tối đa 10 phần tử và mỗi field tối đa 2.000 ký tự. Mỗi field là một text object; không đưa object block khác vào `fields`.

Ví dụ hợp lệ về cấu trúc:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Thanh toán thất bại*\nGiao dịch PAY-1042 cần được kiểm tra."
  },
  "fields": [
    { "type": "mrkdwn", "text": "*Payment*\nPAY-1042" },
    { "type": "mrkdwn", "text": "*Environment*\nproduction" }
  ]
}
```

Không nhồi toàn bộ stack trace vào section. Giữ phần text ngắn, dùng fields cho dữ liệu có cấu trúc và liên kết tới trang chi tiết nếu cần thêm ngữ cảnh.

### Header block

`header.text` dùng text object kiểu `plain_text` và có giới hạn 150 ký tự. Header nên là tiêu đề ngắn như “Thanh toán thất bại” hoặc “Triển khai hoàn tất”. Không đặt cả mô tả dài, mã log hoặc hướng dẫn xử lý vào header.

### Context block

`context.elements` có tối đa 10 phần tử. Các phần tử context thường là text object hoặc image element theo schema được hỗ trợ. Dùng context cho service, môi trường, thời điểm hoặc mã tương quan ngắn. Nếu cần hiển thị nhiều thông tin chính, hãy chuyển sang section thay vì thêm hàng loạt context element.

### Actions block

`actions.elements` có tối đa 25 phần tử. Mỗi phần tử phải là loại interactive element được actions block hỗ trợ. Không thể đặt tùy ý một block `section` hoặc `input` vào mảng elements.

Một actions block với nhiều button hoặc select có thể nhanh chóng trở nên khó sử dụng trên màn hình nhỏ. Chỉ đưa vào những hành động thực sự cần thiết. Nếu có nhiều lựa chọn hoặc quy trình nhập dữ liệu, cân nhắc mở modal thay vì nhồi mọi điều khiển vào một message.

### Image block

Image block cần URL ảnh hợp lệ và `alt_text` mô tả ý nghĩa của ảnh. `alt_text` có giới hạn 2.000 ký tự. Không dùng ảnh thay cho thông tin quan trọng nếu người dùng không thể tải ảnh hoặc dùng screen reader. Hãy giữ mô tả chính ở text/section và cung cấp alternative text có ích.

## 5. Giới hạn của interactive element

Block có thể chứa element, nhưng mỗi element cũng có schema và giới hạn riêng. Một số giá trị thường cần kiểm tra:

| Element/field | Giới hạn thường gặp | Ghi chú |
|---|---:|---|
| Button `text` | 75 ký tự | Nhãn ngắn, dùng plain text |
| Button `value` | 2.000 ký tự | Dữ liệu ứng dụng gửi lại khi tương tác |
| Button `action_id` | 255 ký tự | Định danh handler; nên ổn định và duy nhất trong ngữ cảnh block |
| Button `url` | 3.000 ký tự | Chỉ dùng URL hợp lệ và đã được kiểm soát |
| Select `placeholder` | 150 ký tự | Hướng dẫn ngắn cho người dùng |
| Option `text` | 75 ký tự | Nhãn lựa chọn |
| Option `value` | 150 ký tự | Giá trị nội bộ được gửi về ứng dụng |
| Overflow options | Tối đa 5 | Giữ menu ngắn và dễ chọn |
| Select options | Thường tối đa 100 | Kiểm tra riêng với loại select và option group |

Các giới hạn trên là mốc phổ biến, không thay thế schema của từng element. Ví dụ multi-select, external select, conversation select và user select có các thuộc tính khác nhau. `initial_option`, `initial_options`, `max_selected_items`, `min_query_length` hoặc `response_url` cũng có điều kiện riêng tùy element.

Không dùng `value` để chứa toàn bộ object nghiệp vụ hoặc dữ liệu nhạy cảm. Gửi một mã tham chiếu ngắn, sau đó backend tra dữ liệu từ nguồn tin cậy. Không đặt secret, token hoặc thông tin cá nhân nhạy cảm trong `action_id`, `value`, `block_id` hay URL.

## 6. Block ID và Action ID

`block_id` và `action_id` giúp ứng dụng nhận diện block hoặc element khi Slack gửi interaction payload. Chúng không phải channel ID, user ID hay khóa bảo mật.

- `block_id` tối đa 255 ký tự. Nên duy nhất trong một message/view và thay đổi khi tạo phiên bản block mới trong quá trình cập nhật nếu luồng xử lý cần phân biệt phiên bản.
- `action_id` tối đa 255 ký tự. Dùng tên có ý nghĩa như `acknowledge_incident` hoặc `open_ticket` thay vì chuỗi ngẫu nhiên khó truy vết.
- Tránh đưa ID người dùng hoặc dữ liệu động không cần thiết vào `action_id`; payload tương tác đã có các trường context để xác định người dùng và view.
- Backend phải xác minh request tương tác theo cơ chế ký của Slack và kiểm tra quyền nghiệp vụ. Không tin `value` hoặc metadata chỉ vì chúng được gửi từ client Slack.

Ví dụ:

```json
{
  "type": "actions",
  "block_id": "incident_actions_v1",
  "elements": [
    {
      "type": "button",
      "action_id": "acknowledge_incident",
      "text": {
        "type": "plain_text",
        "text": "Đã nhận xử lý"
      },
      "value": "INC-2081"
    }
  ]
}
```

Button trên cần Interactivity được bật trong Slack app và backend có handler cho `acknowledge_incident`. Nếu button chỉ mở URL, không cần callback để thực hiện điều hướng; nhưng URL vẫn phải được tạo từ route hợp lệ và không chứa dữ liệu nhạy cảm.

## 7. Giới hạn riêng của Modal và Home tab

Modal và Home tab đều dùng view có `blocks`, nhưng có các trường cấp view riêng.

| Trường view | Modal | Home tab | Ghi chú |
|---|:---:|:---:|---|
| `type` | `modal` | `home` | Phải khớp surface |
| `title` | Có | Không | Tiêu đề modal có giới hạn ngắn (24 ký tự) |
| `submit` | Có thể có | Không | Nhãn nút submit có giới hạn 24 ký tự |
| `close` | Có thể có | Không | Nhãn nút close có giới hạn 24 ký tự |
| `blocks` | Có | Có | Tối đa 100 block |
| `callback_id` | Có thể có | Có thể có | Dùng nhận diện view trong ứng dụng |

Modal có thể cần `private_metadata` để giữ mã tham chiếu cho luồng xử lý. Giới hạn của metadata và callback ID được quy định riêng; không dùng chúng làm nơi lưu dữ liệu lớn. Home tab được publish theo user và cần xử lý trạng thái cập nhật phù hợp. Cả hai surface cần tuân thủ loại block và element được hỗ trợ tại view.

Ví dụ modal có input:

```json
{
  "type": "modal",
  "title": {
    "type": "plain_text",
    "text": "Cập nhật ticket"
  },
  "submit": {
    "type": "plain_text",
    "text": "Lưu"
  },
  "close": {
    "type": "plain_text",
    "text": "Hủy"
  },
  "blocks": [
    {
      "type": "input",
      "block_id": "ticket_note",
      "label": {
        "type": "plain_text",
        "text": "Ghi chú xử lý"
      },
      "element": {
        "type": "plain_text_input",
        "action_id": "note_value",
        "multiline": true
      }
    }
  ]
}
```

`input` block phù hợp với modal để thu thập dữ liệu. Không đưa block này vào message payload của `chat.postMessage` hoặc Incoming Webhook. Nếu cần tương tác trong message, dùng element được hỗ trợ trong `actions` hoặc accessory của `section`, rồi mở modal khi cần nhập dữ liệu dài.

## 8. Chọn element phù hợp trong từng block

Một số element thường dùng và ngữ cảnh phù hợp:

| Element | Vị trí thường dùng | Mục đích |
|---|---|---|
| `button` | `actions`, `section.accessory` | Một hành động rõ ràng hoặc mở URL |
| `static_select` | `actions`, `section.accessory`, `input` trong modal | Chọn từ danh sách nhỏ đã biết |
| `external_select` | Vị trí select được hỗ trợ | Tìm lựa chọn động qua options endpoint |
| `users_select` | Vị trí select được hỗ trợ | Chọn user Slack |
| `conversations_select` | Vị trí select được hỗ trợ | Chọn conversation |
| `checkboxes` | Vị trí interactive được hỗ trợ | Chọn nhiều giá trị độc lập |
| `radio_buttons` | Vị trí interactive được hỗ trợ | Chọn một giá trị trong nhóm nhỏ |
| `datepicker` | Vị trí interactive được hỗ trợ | Chọn ngày |
| `plain_text_input` | Input block trong modal | Nhập văn bản |

Không phải element nào cũng hợp lệ ở mọi vị trí. Ví dụ, `plain_text_input` dùng trong input block của modal; không thể đặt tùy ý trong actions block của message. Một element có thể hợp lệ trong `section.accessory` nhưng không hợp lệ trong `context.elements`. Kiểm tra danh sách phần tử con được cho phép của block cha trong Block Kit reference.

## 9. Kiểm tra payload trước khi gửi

Nên kiểm tra payload theo từng bước:

1. Xác định surface: message, modal hay Home tab.
2. Kiểm tra số block tối đa của surface.
3. Với mỗi block, xác nhận `type` và các field bắt buộc.
4. Kiểm tra số phần tử lồng nhau, chẳng hạn `section.fields`, `context.elements` và `actions.elements`.
5. Kiểm tra độ dài text, label, placeholder, value, URL và ID theo element tương ứng.
6. Kiểm tra element có được phép ở vị trí đó hay không.
7. Kiểm tra JSON serialize được và không chứa dữ liệu nhạy cảm.
8. Gửi thử tới workspace/channel thử nghiệm và đọc response của Slack.

Không chỉ kiểm tra tổng số ký tự của toàn payload. Một payload có thể ngắn nhưng sai vì có 11 section fields; payload khác có thể có ít block nhưng `header.text` vượt giới hạn 150 ký tự. Validation cần hiểu cấu trúc block lồng nhau.

## 10. Ví dụ kiểm tra giới hạn bằng Java

Có thể xây dựng validator theo surface và các giới hạn cần dùng. Ví dụ sau minh họa kiểm tra số block, section text, fields, header và actions. Đây không phải validator đầy đủ cho toàn bộ Block Kit; mỗi element bổ sung cần có quy tắc tương ứng.

```java
import java.util.List;
import java.util.Map;

public class BlockKitValidator {
    public void validateMessage(List<Map<String, Object>> blocks) {
        if (blocks == null) {
            return;
        }
        if (blocks.size() > 50) {
            throw new IllegalArgumentException("Message chỉ được có tối đa 50 blocks");
        }

        for (Map<String, Object> block : blocks) {
            String type = (String) block.get("type");
            switch (type == null ? "" : type) {
                case "header" -> validateHeader(block);
                case "section" -> validateSection(block);
                case "context" -> validateListSize(block, "elements", 10);
                case "actions" -> validateListSize(block, "elements", 25);
                default -> { }
            }
        }
    }

    private void validateHeader(Map<String, Object> block) {
        Map<String, Object> text = (Map<String, Object>) block.get("text");
        String value = text == null ? null : (String) text.get("text");
        if (value == null || value.length() > 150) {
            throw new IllegalArgumentException("header.text phải có tối đa 150 ký tự");
        }
    }

    private void validateSection(Map<String, Object> block) {
        Map<String, Object> text = (Map<String, Object>) block.get("text");
        if (text != null) {
            String value = (String) text.get("text");
            if (value != null && value.length() > 3000) {
                throw new IllegalArgumentException("section.text vượt 3000 ký tự");
            }
        }

        Object rawFields = block.get("fields");
        if (rawFields instanceof List<?> fields) {
            if (fields.size() > 10) {
                throw new IllegalArgumentException("section.fields tối đa 10 phần tử");
            }
            for (Object rawField : fields) {
                if (rawField instanceof Map<?, ?> field) {
                    Object rawText = field.get("text");
                    if (rawText instanceof String value && value.length() > 2000) {
                        throw new IllegalArgumentException("Mỗi section field tối đa 2000 ký tự");
                    }
                }
            }
        }
    }

    private void validateListSize(Map<String, Object> block, String key, int max) {
        Object value = block.get(key);
        if (value instanceof List<?> list && list.size() > max) {
            throw new IllegalArgumentException(key + " vượt giới hạn " + max);
        }
    }
}
```

Validator minh họa dùng `String.length()` như phép kiểm tra sơ bộ. Nếu ứng dụng xử lý emoji hoặc chuỗi kết hợp, cần bổ sung quy tắc cắt và kiểm tra theo Unicode; đồng thời xác minh cách Slack áp dụng giới hạn cho field cụ thể. Trong Java thực tế, có thể dùng DTO có kiểu và Bean Validation thay vì ép kiểu từ `Map`. Cần xử lý block type không xác định, field null, accessory và giới hạn element lồng nhau trước khi dùng trong production.

Với modal hoặc Home tab, thay giới hạn 50 bằng 100 và kiểm tra thêm schema view. Không dùng cùng một validator message cho mọi surface mà không truyền loại surface rõ ràng.

## 11. Xử lý lỗi validation và response Slack

Nếu payload vượt giới hạn hoặc dùng block/element không hợp lệ, Slack có thể trả lỗi như `invalid_blocks`, `invalid_arguments` hoặc lỗi cụ thể hơn tùy method. Không retry cùng payload mà không sửa nội dung; lần gửi tiếp theo sẽ bị từ chối giống lần trước.

Khi nhận lỗi:

- Ghi nhận method, surface và mã lỗi.
- Liên kết lỗi với event ID nội bộ và phiên bản formatter.
- Không log token, webhook URL hoặc dữ liệu nhạy cảm trong payload.
- Nếu Slack response có thông tin chẩn đoán, giữ phần cần thiết và giới hạn độ dài.
- Sửa formatter/validator rồi mới phát lại sự kiện theo quy trình kiểm soát.

Nếu request có `ok: true` nhưng metadata chứa warning, không tự retry. Warning cần được ghi nhận và đánh giá riêng. Nếu `ok: false`, đọc `error` và chẩn đoán tương ứng. Với HTTP 429, tôn trọng `Retry-After`; đây là lỗi rate limit, khác với lỗi schema của Block Kit.

## 12. Kiểm thử theo surface

Một bộ test tốt cần bao phủ cả giới hạn số lượng và tương thích surface.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Message có 50 block | Qua kiểm tra số lượng |
| Message có 51 block | Validator từ chối trước khi gửi |
| Modal có 100 block | Qua kiểm tra số lượng nếu từng block hợp lệ |
| Modal có 101 block | Validator từ chối |
| Home tab có 101 block | Validator từ chối |
| Section có 11 fields | Validator từ chối |
| Một field dài hơn 2.000 ký tự | Validator từ chối hoặc formatter rút gọn an toàn |
| Header dài hơn 150 ký tự | Validator từ chối |
| Actions có 26 elements | Validator từ chối |
| Context có 11 elements | Validator từ chối |
| Input block trong message | Validator từ chối do sai surface |
| Button label dài hơn 75 ký tự | Validator từ chối hoặc formatter rút gọn |
| Element sai vị trí trong block cha | Validator từ chối |
| HTTP 200 nhưng `ok: false` | Không đánh dấu thao tác thành công |

Unit test cho validator không cần Slack thật. Integration test nên gửi payload đại diện tới workspace thử nghiệm, mở modal hoặc publish Home tab bằng app thử nghiệm, rồi xác nhận response Slack và cách hiển thị. Không dùng channel production để thử payload sai hoặc vượt giới hạn.

## 13. Thiết kế payload để không chạm giới hạn

Đối với thông báo vận hành, ưu tiên một message ngắn có tiêu đề, các trường quan trọng, mô tả ngắn và một hành động chính. Nếu có nhiều hơn 10 thuộc tính, chọn những thuộc tính quan trọng nhất để hiển thị; đưa dữ liệu còn lại sang trang chi tiết. Nếu có nhiều hơn 25 hành động, gom thành một menu hoặc modal thay vì thêm button liên tục.

Khi nội dung dài, chia thành nhiều phần có quan hệ rõ ràng hoặc lưu chi tiết trong hệ thống nội bộ và đặt liên kết. Đừng chia một cảnh báo thành nhiều message không có mã tương quan, vì người nhận sẽ khó biết chúng thuộc cùng một sự kiện. Nếu dùng nhiều message, gắn cùng event ID hoặc incident key trong nội dung để người trực có thể tìm và nhóm chúng.

Với modal, chỉ yêu cầu thông tin cần thiết để hoàn tất một thao tác. Với Home tab, phân trang hoặc tải theo nhu cầu ở tầng ứng dụng nếu danh sách lớn; không tạo hàng trăm block chỉ để hiển thị mọi bản ghi. Các giới hạn của Slack nên được xem là ranh giới thiết kế giao diện, không chỉ là lỗi cần bắt sau khi gửi.

## 14. Ví dụ tổng hợp: cảnh báo và thao tác xử lý

Giả sử hệ thống thanh toán cần gửi cảnh báo tới channel trực. Message có `header` “Thanh toán thất bại”, một `section` với mã giao dịch và môi trường, một section ngắn mô tả nguyên nhân, `context` chứa service và thời điểm, cùng `actions` có nút “Mở giao dịch” và “Nhận xử lý”. Payload nằm dưới giới hạn 50 block, section fields không vượt 10 và button text không vượt 75 ký tự.

Nút “Mở giao dịch” có thể dùng URL tới trang nội bộ đã xác thực. Nút “Nhận xử lý” cần Interactivity được bật; backend xác minh request từ Slack, kiểm tra quyền người dùng và cập nhật incident. Nếu thao tác cần nhập ghi chú, backend mở modal với một input block và nút submit. Modal được kiểm tra riêng theo giới hạn 100 block, title, submit, close và schema input.

Nếu đội vận hành muốn có trang tổng quan các cảnh báo đang theo dõi, ứng dụng có thể publish Home tab cho từng user. Home tab dùng tối đa 100 block và chỉ dùng loại block/element được hỗ trợ trên surface này. Nội dung không nên phụ thuộc fallback text của message.

Với cách thiết kế này, mỗi surface có cấu trúc và giới hạn riêng được kiểm tra trước khi gửi. Java/Spring có thể phát hiện payload vượt giới hạn hoặc sai loại phần tử tại formatter, cung cấp lỗi rõ ràng cho người phát triển và giữ cho thông báo Slack dễ đọc, dễ thao tác trên các thiết bị khác nhau.
