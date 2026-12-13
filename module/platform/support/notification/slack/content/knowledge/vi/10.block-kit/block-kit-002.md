# Section, header, context, divider và image block

Trong module `SUPPORT_NOTIFICATION_SLACK`, Block Kit giúp ứng dụng Java/Spring trình bày cảnh báo Slack theo cấu trúc dễ quét: tiêu đề nêu trạng thái, section chứa nội dung chính, context hiển thị metadata, divider phân tách nhóm thông tin và image block minh họa bằng hình ảnh. Các block này có thể được gửi trong payload của Incoming Webhooks hoặc Slack Web API.

Mỗi block có một vai trò riêng. Chọn block theo cách người nhận cần đọc thông tin, giữ thứ tự từ nội dung quan trọng đến chi tiết bổ trợ và tránh biến cảnh báo thành một bảng điều khiển quá dài. Block Kit định dạng phần hiển thị; cơ chế gửi, channel đích và quyền truy cập vẫn do Incoming Webhook hoặc Web API quyết định.

## Cấu trúc một message dùng Block Kit

Payload message thường có trường `blocks` là một mảng. Mỗi phần tử là một block có `type` và các thuộc tính tương ứng với loại block. Có thể bổ sung `text` ở cấp message để làm nội dung dự phòng cho thông báo và các bề mặt không hiển thị đầy đủ blocks.

Ví dụ JSON kết hợp năm loại nội dung:

```json
{
  "text": "Triển khai payment-api lên production hoàn tất.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Triển khai hoàn tất"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Dịch vụ:* `payment-api`\n*Trạng thái:* :large_green_circle: Healthy"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Môi trường: `production`"
        },
        {
          "type": "mrkdwn",
          "text": "Build: `a1b2c3`"
        }
      ]
    },
    {
      "type": "divider"
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.com/ops/deployment.png",
      "alt_text": "Biểu đồ trạng thái triển khai"
    }
  ]
}
```

Trong ví dụ, `text` cấp message là bản tóm tắt ngắn; `blocks` cung cấp nội dung có cấu trúc. Mảng `blocks` giữ thứ tự hiển thị, vì vậy hãy đặt trạng thái và nội dung quan trọng lên trước metadata và hình minh họa.

## Section block: nội dung chính

`section` là block linh hoạt để trình bày đoạn văn, nhãn và giá trị, hoặc một nhóm trường thông tin. Trường `text` nhận text object kiểu `mrkdwn` hoặc `plain_text`. Khi muốn hiển thị nhiều cặp thông tin cạnh nhau, có thể dùng `fields` thay vì tạo nhiều section ngắn.

Ví dụ section có nội dung định dạng:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Dịch vụ:* `payment-api`\n*Trạng thái:* :large_green_circle: Healthy\n*Thời gian:* 42 giây"
  }
}
```

Ví dụ section dùng fields:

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
      "text": "*Phiên bản*\n`2026.12.13`"
    },
    {
      "type": "mrkdwn",
      "text": "*Khu vực*\n`ap-southeast-1`"
    },
    {
      "type": "mrkdwn",
      "text": "*Kết quả*\n:large_green_circle: Thành công"
    }
  ]
}
```

Fields được Slack bố trí thành các cột tùy bề mặt hiển thị và kích thước màn hình. Không nên dựa vào một bố cục pixel cố định. Dùng nhãn ngắn, giá trị dễ đọc và nhóm các trường có liên quan với nhau.

Một số giới hạn thường cần kiểm tra khi tạo section là tối đa 3.000 ký tự cho text object, tối đa 10 phần tử trong `fields` và tối đa 2.000 ký tự cho mỗi field. Hãy xác nhận giới hạn theo loại message và phiên bản API đang sử dụng trước khi nhận payload dài từ hệ thống khác.

## Header block: tiêu đề ngắn, nổi bật

`header` dành cho tiêu đề ngắn của message hoặc một nhóm nội dung. Text object của header phải là `plain_text`, không dùng `mrkdwn`. Điều này phù hợp với tên dịch vụ, kết quả triển khai hoặc mức độ cảnh báo.

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Cảnh báo: độ trễ tăng cao",
    "emoji": true
  }
}
```

Header có giới hạn 150 ký tự. Không đưa toàn bộ stack trace, URL dài hoặc nội dung do người dùng nhập vào header. Đặt chi tiết trong section hoặc một block phù hợp khác.

## Context block: metadata và ghi chú phụ

`context` hiển thị thông tin bổ trợ với kiểu chữ nhỏ hơn nội dung section. Có thể kết hợp các phần tử text `mrkdwn`, `plain_text` và image element. Đây là nơi phù hợp cho môi trường, build ID, thời điểm, người trực hoặc mã tương quan.

```json
{
  "type": "context",
  "elements": [
    {
      "type": "mrkdwn",
      "text": "Môi trường: `production`"
    },
    {
      "type": "mrkdwn",
      "text": "Build: `a1b2c3`"
    },
    {
      "type": "plain_text",
      "text": "Khu vực: Singapore"
    }
  ]
}
```

Context hỗ trợ tối đa 10 phần tử. Giữ metadata ngắn và hữu ích; không dùng context để đưa nội dung chính hoặc đoạn log dài vào message. Nếu có nhiều metadata, chọn thông tin giúp người nhận quyết định hành động tiếp theo.

## Divider block: phân tách nhóm nội dung

`divider` tạo một đường phân cách ngang giữa các nhóm block. Block này không có text hay dữ liệu tùy chỉnh:

```json
{
  "type": "divider"
}
```

Đặt divider khi message có các nhóm thông tin rõ ràng, ví dụ phần kết quả và phần hành động tiếp theo. Không cần đặt divider giữa mọi section; quá nhiều đường phân cách làm message rời rạc và dài hơn.

## Image block: minh họa bằng hình ảnh

`image` block hiển thị một hình ảnh trong message. Trường `image_url` chứa URL ảnh mà Slack có thể truy cập; `alt_text` mô tả ảnh cho người dùng dùng công nghệ hỗ trợ hoặc khi ảnh không hiển thị.

```json
{
  "type": "image",
  "image_url": "https://cdn.example.com/ops/latency-chart.png",
  "alt_text": "Biểu đồ độ trễ API trong 30 phút gần nhất"
}
```

URL cần truy cập được từ hạ tầng Slack. Một URL localhost, URL chỉ có thể truy cập trong mạng nội bộ hoặc URL ký có thời hạn quá ngắn có thể khiến ảnh không tải được. Không nhúng token, mật khẩu hoặc dữ liệu bí mật vào query string của URL. Nếu ảnh cần xác thực hoặc không thể công khai, cân nhắc tải file lên Slack theo API file phù hợp và dùng loại block/đối tượng file được hỗ trợ.

`alt_text` là nội dung cần thiết cho khả năng tiếp cận; mô tả ngắn gọn ý nghĩa của ảnh thay vì chỉ ghi "image" hoặc tên file. Chỉ thêm image block khi ảnh thực sự giúp hiểu cảnh báo, chẳng hạn biểu đồ xu hướng hoặc ảnh chụp trạng thái đã được làm sạch dữ liệu nhạy cảm.

## Ghép các block bằng Slack Java SDK

Slack Java SDK cung cấp builder và helper để tạo layout block có kiểu dữ liệu. Ví dụ sau dùng static imports của SDK để tạo một message có header, section, context, divider và image:

```java
import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.*;
import static com.slack.api.model.block.element.BlockElements.*;

import com.slack.api.Slack;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.webhook.WebhookPayload;
import com.slack.api.webhook.WebhookResponse;
import java.io.IOException;
import java.util.List;

public final class DeploymentWebhookSender {
    public void send(String webhookUrl) throws IOException {
        List<LayoutBlock> blocks = asBlocks(
            header(h -> h.text(plainText("Triển khai hoàn tất"))),
            section(s -> s.text(markdownText(
                "*Dịch vụ:* `payment-api`\n*Trạng thái:* :large_green_circle: Healthy"))),
            context(c -> c.elements(asElements(
                markdownText("Môi trường: `production`"),
                markdownText("Build: `a1b2c3`")
            ))),
            divider(),
            image(i -> i
                .imageUrl("https://cdn.example.com/ops/deployment.png")
                .altText("Biểu đồ trạng thái triển khai"))
        );

        WebhookPayload payload = WebhookPayload.builder()
            .text("Triển khai payment-api lên production hoàn tất.")
            .blocks(blocks)
            .build();

        WebhookResponse response = Slack.getInstance().send(webhookUrl, payload);
        if (response.getCode() != 200 || !"ok".equalsIgnoreCase(response.getBody().trim())) {
            throw new IllegalStateException(
                "Slack rejected webhook request: HTTP " + response.getCode());
        }
    }
}
```

Đây là ví dụ cho Incoming Webhook; URL phải được lấy từ secret provider và không được ghi vào log. Các helper và builder có thể khác đôi chút theo phiên bản Slack Java SDK, vì vậy cần dùng đúng dependency version của dự án. Với Web API, có thể tái sử dụng cùng `List<LayoutBlock>` trong request `chat.postMessage`, đồng thời truyền channel ID và bot token theo installation tương ứng.

Khi tạo block từ dữ liệu động, escape các giá trị không tin cậy trước khi đưa vào `mrkdwn`. Dùng `plain_text` cho nội dung tùy ý không cần định dạng. JSON serialization do SDK thực hiện khi gửi; không nối chuỗi JSON thủ công.

## Chọn block theo mục đích

| Nhu cầu hiển thị | Block nên dùng | Lưu ý |
| --- | --- | --- |
| Tiêu đề trạng thái hoặc tên cảnh báo | `header` | `plain_text`, ngắn gọn |
| Nội dung chính, diễn giải hoặc các cặp nhãn/giá trị | `section` | Chọn `mrkdwn` khi cần định dạng, `plain_text` khi cần văn bản nguyên văn |
| Môi trường, build ID, timestamp, mã tương quan | `context` | Metadata ngắn, không phải nội dung chính |
| Tách phần kết quả và hành động tiếp theo | `divider` | Chỉ dùng khi có nhóm nội dung rõ ràng |
| Biểu đồ hoặc ảnh minh họa hữu ích | `image` | URL Slack truy cập được và có `alt_text` |

Một cảnh báo vận hành thường có cấu trúc dễ đọc: header cho trạng thái, section cho dịch vụ và nguyên nhân, context cho môi trường và build, divider trước phần hướng xử lý, rồi section hoặc image cho thông tin bổ sung. Không cần dùng đủ mọi block trong mỗi message.

## Giới hạn, khả năng tiếp cận và kiểm thử

Ngoài giới hạn riêng của từng block, một message Slack có giới hạn tổng số block. Hãy giữ payload ngắn, chia nhỏ nội dung dài hoặc đưa chi tiết vào runbook. Kiểm tra schema trước khi gửi để tránh response lỗi do text object sai loại, thiếu trường bắt buộc hoặc vượt giới hạn.

Với khả năng tiếp cận:

- Cung cấp `text` cấp message làm bản tóm tắt hoặc nội dung dự phòng phù hợp.
- Dùng `plain_text` cho tiêu đề và dữ liệu cần đọc nguyên văn.
- Viết `alt_text` có ý nghĩa cho mọi image block.
- Không chỉ dùng màu hoặc emoji để truyền đạt trạng thái; thêm từ ngữ như "Thất bại", "Đang chạy" hoặc "Thành công".
- Giữ thứ tự block hợp lý để người dùng đọc bằng trình đọc màn hình cũng hiểu được luồng thông tin.

Các trường hợp kiểm thử nên có:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Header dùng `plain_text` hợp lệ | Slack hiển thị tiêu đề đúng |
| Header dùng `mrkdwn` | Payload bị từ chối hoặc validation phát hiện sai schema trước khi gửi |
| Section chứa ký tự `&`, `<`, `>` từ dữ liệu người dùng | Nội dung được escape hoặc dùng `plain_text`, không tạo mention ngoài ý muốn |
| Section có nhiều fields | Các cặp thông tin hiển thị dễ đọc trên desktop và mobile |
| Context vượt giới hạn phần tử | Validation chặn hoặc ứng dụng rút gọn trước khi gửi |
| Divider nằm giữa các nhóm | Nội dung được phân tách hợp lý |
| Image URL không truy cập được | Ảnh không hiển thị; cảnh báo vẫn có text và alt text phù hợp |
| Image thiếu `alt_text` | Validation chặn payload trước khi gửi |
| Message có cả `text` và `blocks` | Bản tóm tắt cấp message vẫn có ý nghĩa |

Nên kiểm tra payload JSON được tạo ra trước khi gửi và có một số kiểm thử tích hợp trong workspace thử nghiệm. Với lỗi từ Slack, lưu mã lỗi và correlation ID; không ghi webhook URL, bot token hoặc dữ liệu nhạy cảm trong block vào log.

## Nguyên tắc thiết kế

- Dùng `header` cho tiêu đề ngắn, `section` cho nội dung chính, `context` cho metadata, `divider` để phân nhóm và `image` cho minh họa.
- Đặt block theo thứ tự ưu tiên thông tin; không thêm block chỉ để trang trí.
- Chọn `plain_text` cho dữ liệu tùy ý và escape dữ liệu động khi dùng `mrkdwn`.
- Cung cấp `text` cấp message và `alt_text` cho hình ảnh để hỗ trợ khả năng tiếp cận.
- Kiểm tra giới hạn và schema block trước khi gửi.
- Dùng URL ảnh mà Slack có thể truy cập; không để lộ secret trong URL.
- Tái sử dụng danh sách `LayoutBlock` giữa Incoming Webhook và Web API khi phù hợp, nhưng giữ cơ chế xác thực và định tuyến riêng cho từng cách gửi.

Kết hợp section, header, context, divider và image đúng mục đích giúp cảnh báo Slack có cấu trúc, dễ đọc và dễ hành động. Trong ứng dụng Java/Spring, hãy tạo block bằng kiểu dữ liệu của Slack SDK, kiểm tra dữ liệu động theo ngữ cảnh hiển thị và giữ nội dung quan trọng dễ tiếp cận trên mọi bề mặt Slack.
