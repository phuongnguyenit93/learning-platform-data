# Text object `plain_text` hoặc `mrkdwn` theo từng vị trí

## 1. Text object trong Block Kit

Block Kit dùng **text object** để mô tả một đoạn văn bản trong nhiều thành phần giao diện. Text object có trường `type` xác định cách Slack diễn giải nội dung và trường `text` chứa chuỗi cần hiển thị.

Hai loại thường gặp là:

- `plain_text`: hiển thị văn bản thuần. Slack không áp dụng cú pháp định dạng mrkdwn như in đậm, liên kết có nhãn hoặc mention đặc biệt.
- `mrkdwn`: diễn giải chuỗi theo cú pháp mrkdwn của Slack, cho phép định dạng và một số cú pháp liên kết, mention.

Việc chọn loại nào phụ thuộc **schema của vị trí đang đặt text object**. Không phải mọi vị trí trong Block Kit đều chấp nhận cả hai loại. Có thành phần chỉ cho phép `plain_text`; có vị trí hỗ trợ `plain_text` hoặc `mrkdwn`.

Ví dụ cấu trúc cơ bản:

```json
{
  "type": "plain_text",
  "text": "Thông báo đã được tiếp nhận"
}
```

Và một text object có định dạng:

```json
{
  "type": "mrkdwn",
  "text": "*Cảnh báo:* tỷ lệ lỗi đã vượt ngưỡng"
}
```

Đây là hai đối tượng khác nhau. Không thể chỉ thêm dấu `*` vào chuỗi `plain_text` rồi mong Slack tự in đậm; cũng không nên đổi mọi trường thành `mrkdwn` khi schema yêu cầu văn bản thuần.

## 2. Phân biệt `plain_text` và `mrkdwn`

| Đặc điểm | `plain_text` | `mrkdwn` |
|---|---|---|
| Mục đích | Hiển thị nguyên văn | Hiển thị văn bản có định dạng theo cú pháp Slack |
| In đậm, in nghiêng, gạch ngang | Không diễn giải cú pháp | Hỗ trợ các cú pháp Slack như `*đậm*`, `_nghiêng_`, `~gạch ngang~` |
| Liên kết có nhãn | Không diễn giải `<URL|nhãn>` | Hỗ trợ `<URL|nhãn>` |
| Mention đặc biệt | Không diễn giải cú pháp mention | Có thể dùng cú pháp như `<@U...>`, `<!here>` khi phù hợp |
| Phù hợp với | Nhãn, tiêu đề, nội dung người dùng nhập cần hiển thị nguyên văn | Mô tả, cảnh báo và đoạn văn cần nhấn mạnh hoặc chứa liên kết |
| Giới hạn | Bị ràng buộc bởi schema từng element | Bị ràng buộc bởi schema từng element và cú pháp mrkdwn của Slack |

`mrkdwn` là định dạng riêng của Slack, không phải toàn bộ Markdown của GitHub. Không mặc định mọi cú pháp Markdown đều hoạt động: ví dụ liên kết theo dạng `[nhãn](URL)` không phải cú pháp liên kết có nhãn chuẩn của Slack; hãy dùng `<URL|nhãn>`.

## 3. Chọn loại text object theo vị trí

Trước khi tạo payload, hãy xem tài liệu schema của Block Kit element đang dùng. Bảng sau tóm tắt các vị trí phổ biến:

| Block Kit element / vị trí | Loại text được dùng | Ghi chú |
|---|---|---|
| `section.text` | `plain_text` hoặc `mrkdwn` | Dùng mrkdwn nếu đoạn mô tả cần định dạng hoặc liên kết |
| `section.fields[]` | `plain_text` hoặc `mrkdwn` | Mỗi field là một text object riêng |
| `context.elements[]` dạng text | `plain_text` hoặc `mrkdwn` | Có thể kết hợp text object và image element theo schema |
| `header.text` | `plain_text` | Header là tiêu đề ngắn, không dùng cú pháp mrkdwn |
| `button.text` | `plain_text` | Nhãn button phải là văn bản thuần |
| `option.text` của select menu | `plain_text` | Nhãn lựa chọn không diễn giải mrkdwn |
| `confirm.title` | `plain_text` | Tiêu đề hộp xác nhận |
| `confirm.text` | `mrkdwn` | Nội dung hộp xác nhận hỗ trợ định dạng Slack |
| `confirm.confirm` và `confirm.deny` | `plain_text` | Nhãn hai nút xác nhận và hủy |
| `input.label` | `plain_text` | Nhãn trường nhập liệu |
| `input.hint` | `plain_text` | Gợi ý ngắn cho trường nhập liệu |

Đây là các vị trí thường gặp, không phải toàn bộ schema Block Kit. Các element khác như date picker, overflow menu, image hoặc rich text có quy tắc riêng. Khi thêm một element mới, kiểm tra schema của chính element đó thay vì suy luận từ element bên cạnh.

Một lỗi thường gặp là dùng `mrkdwn` cho `header.text` hoặc `button.text`. Payload có thể bị Slack từ chối do không đúng schema. Ngược lại, dùng `plain_text` cho `section.text` khi cần link hoặc in đậm sẽ khiến cú pháp được hiển thị như ký tự thông thường.

## 4. Dùng `plain_text` cho tiêu đề và nhãn giao diện

Tiêu đề và nhãn tương tác thường cần ngắn, rõ và không phụ thuộc vào cú pháp định dạng. Ví dụ `header`:

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Cảnh báo thanh toán"
  }
}
```

Ví dụ button:

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Mở dashboard"
      },
      "url": "https://monitoring.example.com/d/billing",
      "action_id": "open_billing_dashboard"
    }
  ]
}
```

Slack hiển thị nhãn `Mở dashboard` dưới dạng văn bản của button. Trường `url` quy định đích mở; nhãn không chứa URL hoặc cú pháp liên kết. Tách nhãn khỏi đích giúp người đọc hiểu hành động và giúp ứng dụng kiểm tra URL riêng.

Một text object `plain_text` có thể hỗ trợ trường `emoji` để điều khiển việc diễn giải emoji theo schema. Nếu không cần cấu hình riêng, có thể bỏ trường này. Đừng thêm `verbatim` vào `plain_text`; đây là tùy chọn liên quan đến text object `mrkdwn`.

## 5. Dùng `mrkdwn` cho nội dung cần định dạng

`section.text` phù hợp với mô tả có nhiều ngữ cảnh, liên kết hoặc đoạn nhấn mạnh. Ví dụ:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*billing-api* đang chạy trên `production`. Tỷ lệ lỗi hiện tại là *8.4%*. <https://monitoring.example.com/d/billing|Mở dashboard> để điều tra."
  }
}
```

Trong ví dụ:

- `*billing-api*` làm nổi bật tên dịch vụ.
- `` `production` `` hiển thị môi trường như đoạn mã ngắn.
- `*8.4%*` nhấn mạnh giá trị cần chú ý.
- `<URL|Mở dashboard>` tạo liên kết có nhãn.

Một section có thể sử dụng `fields` để trình bày các thông tin ngắn theo cột:

```json
{
  "type": "section",
  "fields": [
    {
      "type": "mrkdwn",
      "text": "*Môi trường*\nproduction"
    },
    {
      "type": "mrkdwn",
      "text": "*Mức độ*\nSEV-2"
    },
    {
      "type": "plain_text",
      "text": "Khu vực: ap-southeast-1"
    },
    {
      "type": "plain_text",
      "text": "Số dịch vụ ảnh hưởng: 2"
    }
  ]
}
```

Mỗi field có thể chọn loại text phù hợp với nội dung của chính nó. Dùng mrkdwn khi cần nhãn in đậm hoặc định dạng; dùng plain text khi chỉ cần giá trị nguyên văn. Không thêm định dạng chỉ để trang trí vì quá nhiều nhấn mạnh sẽ làm cảnh báo khó quét nhanh.

## 6. `context` có thể kết hợp văn bản và hình ảnh

`context` thường hiển thị thông tin bổ trợ như nguồn sự kiện, môi trường hoặc thời điểm. Các phần tử văn bản trong context có thể dùng `plain_text` hoặc `mrkdwn` theo schema; context cũng có thể chứa image element.

Ví dụ:

```json
{
  "type": "context",
  "elements": [
    {
      "type": "mrkdwn",
      "text": "Nguồn: *Support Notification*"
    },
    {
      "type": "plain_text",
      "text": "Phát hiện lúc 10:15 UTC"
    },
    {
      "type": "image",
      "image_url": "https://assets.example.com/icons/monitoring.png",
      "alt_text": "Monitoring"
    }
  ]
}
```

Trong context, `alt_text` của image là chuỗi văn bản mô tả ảnh, không phải text object. Đừng bọc nó trong `{ "type": "mrkdwn", ... }`. Cần cung cấp mô tả có ý nghĩa để hỗ trợ người dùng sử dụng trình đọc màn hình.

## 7. Hộp xác nhận có nhiều loại văn bản khác nhau

Một confirm object cho button có thể kết hợp các loại text object theo từng vị trí. Đây là ví dụ dễ thấy vì cùng một đối tượng chứa cả tiêu đề, nội dung và hai nhãn nút:

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Đóng incident"
  },
  "action_id": "close_incident",
  "confirm": {
    "title": {
      "type": "plain_text",
      "text": "Xác nhận đóng incident?"
    },
    "text": {
      "type": "mrkdwn",
      "text": "Incident sẽ được đánh dấu *đã xử lý*. Bạn đã xác nhận dịch vụ hoạt động bình thường chưa?"
    },
    "confirm": {
      "type": "plain_text",
      "text": "Đóng incident"
    },
    "deny": {
      "type": "plain_text",
      "text": "Tiếp tục theo dõi"
    }
  }
}
```

Button label, confirm title và hai nút xác nhận/hủy dùng `plain_text`; phần giải thích `confirm.text` dùng `mrkdwn`. Không đổi tất cả thành một loại chỉ vì chúng cùng nằm trong một object cha.

## 8. `plain_text` và dữ liệu do người dùng cung cấp

Nếu một chuỗi đến từ người dùng, ticket, tên khách hàng hoặc thông điệp lỗi, hãy quyết định rõ liệu chuỗi đó có được phép chứa định dạng hay không.

Ví dụ, tên dịch vụ do hệ thống quản lý là `billing-api`. Nếu hiển thị như một giá trị nguyên văn, dùng `plain_text` là phù hợp. Nếu đưa tên vào đoạn `mrkdwn` có định dạng, phải xử lý ký tự đặc biệt để dữ liệu không vô tình trở thành cú pháp định dạng hoặc liên kết.

Ví dụ nội dung người dùng nhập:

```text
Payment <gateway> returned & timeout
```

Nếu cần chèn chuỗi này vào `mrkdwn`, escape các ký tự đặc biệt theo cú pháp Slack:

```text
Payment &lt;gateway&gt; returned &amp; timeout
```

Với Java, có thể dùng hàm nhỏ để escape văn bản động trước khi ghép vào mẫu mrkdwn:

```java
public static String escapeSlackMrkdwn(String value) {
    if (value == null) {
        return "";
    }

    return value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Hàm phải thay `&` trước để không escape lại các dấu `&` vừa được tạo ra. Escape này dành cho nội dung văn bản chèn vào mrkdwn; nó không thay thế JSON serialization. Khi tạo request, vẫn dùng Jackson hoặc Slack SDK để serialize chuỗi đúng định dạng JSON.

Nếu không cần định dạng, cách đơn giản hơn là đưa dữ liệu vào vị trí hỗ trợ `plain_text`. Tuy nhiên, không được thay đổi loại text của một vị trí chỉ để né xử lý escape nếu schema bắt buộc `mrkdwn`.

## 9. `verbatim` trong mrkdwn

Text object `mrkdwn` có thể hỗ trợ trường `verbatim`. Khi đặt `true`, Slack hạn chế việc tự động chuyển một số chuỗi thành URL, user mention hoặc channel mention. Trường này hữu ích khi nội dung chứa văn bản giống tên người dùng hoặc tên channel nhưng cần giữ cách hiển thị gần với chuỗi đã cung cấp.

Ví dụ:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "Mẫu log chứa chuỗi #payments và user@example.com.",
    "verbatim": true
  }
}
```

`verbatim` không biến mrkdwn thành plain text và không phải cơ chế làm sạch dữ liệu. Cú pháp định dạng tường minh vẫn cần được xử lý đúng; không dùng `verbatim` để thay thế escaping, xác thực URL hoặc kiểm soát dữ liệu nhạy cảm.

## 10. Text object ở cấp message và fallback

Khi gửi message có `blocks` bằng `chat.postMessage`, trường `text` ở cấp message là chuỗi văn bản thông thường, không phải một text object có trường `type`. Trường này có thể được dùng làm nội dung thông báo dự phòng hoặc văn bản hỗ trợ khả năng tiếp cận khi message có blocks.

Ví dụ:

```json
{
  "channel": "C012ABCDEF",
  "text": "Cảnh báo SEV-2: billing-api có tỷ lệ lỗi tăng trên production. Mở dashboard để xem chi tiết.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API alert"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Tỷ lệ lỗi tăng trên *production*. <https://monitoring.example.com/d/billing|Mở dashboard>."
      }
    }
  ]
}
```

Trong ví dụ, `text` cấp message tóm tắt sự kiện; header dùng plain text; section dùng mrkdwn để nhấn mạnh môi trường và tạo link. Nội dung fallback nên truyền đạt ý chính, không chỉ ghi chung chung như `Notification`.

## 11. Dùng Slack Java SDK để tạo text object

Slack Java SDK cung cấp các kiểu composition object để tạo payload Block Kit. Tên lớp thường dùng gồm `PlainTextObject` và `MarkdownTextObject`. Ví dụ:

```java
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;

PlainTextObject title = PlainTextObject.builder()
    .text("Cảnh báo thanh toán")
    .build();

MarkdownTextObject detail = MarkdownTextObject.builder()
    .text("*billing-api* đang có tỷ lệ lỗi tăng. <https://monitoring.example.com/d/billing|Mở dashboard>.")
    .build();
```

Sau đó đặt object vào element tương ứng theo kiểu mà builder yêu cầu. Ví dụ, header nhận plain text object, còn section text có thể nhận plain text hoặc markdown text object. Kiểu Java của SDK giúp phát hiện một số trường hợp truyền sai loại ngay khi biên dịch, nhưng không thay thế việc kiểm tra schema và giới hạn Block Kit.

Khi dùng SDK, hãy ưu tiên builder và model chính thức thay vì tự tạo JSON bằng nối chuỗi. Nếu ứng dụng tự xây DTO hoặc `Map`, cần kiểm tra payload đầu ra vì compiler không thể bảo đảm mọi key và loại object tuân thủ schema Slack.

## 12. Ví dụ một thông báo vận hành hoàn chỉnh

Giả sử `billing-api` phát hiện tỷ lệ giao dịch thất bại tăng trên production. Message có thể dùng header để nêu tên cảnh báo, section mrkdwn cho mô tả, fields cho các thuộc tính, context cho thời điểm và button cho hành động chính.

```json
{
  "channel": "C012ABCDEF",
  "text": "SEV-2: billing-api có tỷ lệ lỗi tăng trên production. Mở dashboard thanh toán để điều tra.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API: tỷ lệ lỗi tăng"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*SEV-2* — hệ thống phát hiện tỷ lệ giao dịch thất bại tăng trên production."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Dịch vụ: billing-api"
        },
        {
          "type": "plain_text",
          "text": "Môi trường: production"
        },
        {
          "type": "mrkdwn",
          "text": "*Tỷ lệ lỗi*\n8.4%"
        },
        {
          "type": "mrkdwn",
          "text": "*Thời gian*\n10:15 UTC"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Incident: inc-7f21"
        },
        {
          "type": "mrkdwn",
          "text": "Nguồn: *Support Notification*"
        }
      ]
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Mở dashboard"
          },
          "url": "https://monitoring.example.com/d/billing",
          "action_id": "open_billing_dashboard"
        }
      ]
    }
  ]
}
```

Ví dụ minh họa cách chọn text object theo vị trí. Các URL, ID và số liệu là dữ liệu giả định; khi triển khai cần thay bằng dữ liệu đã xác minh, kiểm tra audience của channel và đảm bảo liên kết không chứa secret.

## 13. Lỗi thường gặp khi chọn text object

- **Dùng `mrkdwn` trong `header.text`:** header yêu cầu `plain_text`; payload có thể bị Slack từ chối.
- **Dùng `mrkdwn` trong `button.text`:** nhãn button phải là `plain_text`; định dạng mrkdwn không được áp dụng tại vị trí này.
- **Dùng `plain_text` cho section cần link:** Slack hiển thị cú pháp `<URL|label>` như văn bản thay vì tạo liên kết.
- **Cho rằng `mrkdwn` là Markdown đầy đủ:** cú pháp của Slack có khác biệt; dùng đúng cú pháp Slack.
- **Nhầm `text` cấp message với text object:** trường cấp message là chuỗi; `section.text` hoặc `header.text` mới là text object.
- **Đặt `verbatim` trong plain text:** thuộc tính này dành cho text object mrkdwn.
- **Chèn dữ liệu không tin cậy vào mrkdwn:** ký tự đặc biệt có thể làm thay đổi cách diễn giải; escape dữ liệu động hoặc dùng vị trí plain text được hỗ trợ.
- **Dùng escape Slack thay cho JSON serialization:** escape mrkdwn và serialize JSON là hai bước khác nhau.
- **Đưa nhãn button hoặc tiêu đề vào một chuỗi mrkdwn:** mỗi vị trí có schema riêng; tạo object đúng loại.
- **Không kiểm tra fallback text:** message có blocks vẫn cần nội dung cấp message có ý nghĩa cho trường hợp thông báo dự phòng và khả năng tiếp cận.

## 14. Quy trình chọn loại text object

Khi tạo một Block Kit message, có thể áp dụng quy trình sau:

1. Xác định element và vị trí cần điền, chẳng hạn `header.text`, `section.text`, `button.text` hoặc `confirm.text`.
2. Kiểm tra schema của đúng vị trí để biết nó yêu cầu `plain_text`, `mrkdwn` hay cho phép cả hai.
3. Chọn `plain_text` cho tiêu đề, nhãn và giá trị cần hiển thị nguyên văn; chọn `mrkdwn` cho nội dung cần định dạng, liên kết hoặc cú pháp mention.
4. Nếu chèn dữ liệu động vào mrkdwn, escape ký tự đặc biệt và kiểm tra URL/mention theo chính sách.
5. Serialize payload bằng Jackson hoặc SDK; không ghép JSON bằng nối chuỗi.
6. Kiểm tra payload bằng công cụ kiểm tra Block Kit và gửi thử vào channel phát triển.
7. Xác nhận message hiển thị đúng trên client Slack, bao gồm fallback text và cách đọc bằng công nghệ hỗ trợ.

Với hệ thống thông báo Java/Spring, việc chọn đúng text object giúp message vừa dễ đọc vừa tuân thủ schema. Dùng `plain_text` ở vị trí dành cho nhãn và tiêu đề, dùng `mrkdwn` ở vị trí hỗ trợ nội dung có định dạng, và luôn xử lý dữ liệu động trước khi đưa vào message.
