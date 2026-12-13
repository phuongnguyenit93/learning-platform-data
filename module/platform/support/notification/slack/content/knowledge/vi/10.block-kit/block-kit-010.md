# Block Kit Builder, validation và kiểm tra nhiều kiểu màn hình

Block Kit Builder là công cụ trực quan của Slack để tạo và xem trước message hoặc view dùng Block Kit. Người phát triển có thể thêm block, chỉnh text và element, quan sát preview, rồi lấy JSON để đưa vào ứng dụng. Công cụ giúp rút ngắn vòng thiết kế giao diện, nhưng payload vẫn cần được kiểm tra trong đúng bề mặt sử dụng và trong luồng gửi thật của ứng dụng Java/Spring.

Với `SUPPORT_NOTIFICATION_SLACK`, quy trình tốt là thiết kế payload trong Builder, kiểm tra JSON và cấu trúc block, đưa payload vào mã nguồn hoặc mẫu message có quản lý phiên bản, rồi gửi tới workspace thử nghiệm để kiểm tra desktop, mobile và hành vi tương tác. Builder không cấp OAuth scopes, không xác minh token, không đảm bảo bot có quyền truy cập channel và cũng không thay thế kiểm thử response từ Slack Web API hoặc Incoming Webhook.

## 1. Block Kit Builder dùng để làm gì?

Block Kit Builder là môi trường thiết kế và xem trước payload Block Kit. Thay vì viết toàn bộ JSON ngay từ đầu, người phát triển có thể chọn loại block, thêm element, chỉnh composition object và quan sát kết quả hiển thị trong preview. Công cụ cũng cho phép xem hoặc sao chép JSON tương ứng để tích hợp vào ứng dụng.

Builder đặc biệt hữu ích trong các việc sau:

- Phác thảo thứ tự `header`, `section`, `divider`, `context` và `actions` cho một cảnh báo.
- Thử nhiều cách trình bày fields, accessory, button, select và text object.
- Phát hiện sớm lỗi cấu trúc hoặc cách lồng ghép không hợp lệ trong payload.
- Tạo mẫu JSON ban đầu để chuyển sang model/builder của Slack SDK for Java.
- So sánh các cách trình bày trước khi nhóm phát triển chốt một mẫu message dùng chung.

Builder là công cụ hỗ trợ thiết kế. Preview không đại diện cho mọi phiên bản Slack client, kích thước màn hình, trạng thái quyền hoặc dữ liệu thực tế. Một payload nhìn đúng trong Builder vẫn có thể thất bại khi gửi vì thiếu scope, sai channel ID, block không được hỗ trợ trên bề mặt đích hoặc nội dung vượt giới hạn.

## 2. Quy trình thiết kế từ Builder tới ứng dụng

Nên đi theo một quy trình có thể lặp lại để thiết kế và kiểm tra message:

1. **Xác định bề mặt:** message trong channel/DM, modal hay Home tab. Mỗi bề mặt hỗ trợ tập block và hành vi riêng.
2. **Xác định mục tiêu:** người nhận cần hiểu thông tin nào trước và cần thực hiện hành động gì.
3. **Tạo bố cục:** thêm block theo thứ tự đọc; dùng element và composition object ở vị trí hợp lệ.
4. **Kiểm tra preview:** đọc nội dung, độ dài, cách phân cấp và vị trí hành động.
5. **Xem JSON:** kiểm tra `type`, trường bắt buộc, `block_id`, `action_id`, `value` và cấu trúc lồng nhau.
6. **Đưa vào mã nguồn:** chuyển JSON sang model Block Kit của Slack SDK hoặc lưu thành template có phiên bản.
7. **Kiểm tra payload thực tế:** validate JSON, gửi tới workspace thử nghiệm và xử lý response.
8. **Kiểm tra nhiều màn hình:** mở message trên desktop và mobile, kiểm tra cả trạng thái nội dung dài và tương tác.
9. **Chốt phiên bản:** lưu template, dữ liệu mẫu và kết quả kiểm thử để lần sửa sau có thể so sánh.

```mermaid
flowchart TD
    A[Chọn bề mặt và mục tiêu] --> B[Thiết kế trong Block Kit Builder]
    B --> C[Kiểm tra preview và JSON]
    C --> D{Payload hợp lệ?}
    D -- Không --> B
    D -- Có --> E[Đưa vào template / Java Slack SDK]
    E --> F[Gửi tới workspace thử nghiệm]
    F --> G[Kiểm tra response và interaction]
    G --> H[Kiểm tra desktop và mobile]
    H --> I{Đạt yêu cầu?}
    I -- Không --> B
    I -- Có --> J[Quản lý phiên bản và phát hành]
```

## 3. Thiết kế message mẫu trong Block Kit Builder

Ví dụ một cảnh báo vận hành cần trình bày tiêu đề, mô tả, mức độ, môi trường, hướng xử lý và nút nhận xử lý. Có thể bắt đầu bằng cấu trúc:

| Thứ tự | Thành phần | Mục đích |
|---|---|---|
| 1 | `header` | Nêu dịch vụ và mức độ sự cố |
| 2 | `section` | Mô tả sự cố và tác động |
| 3 | `section.fields` | Hiển thị mức độ, môi trường hoặc mã incident |
| 4 | `divider` | Tách phần mô tả khỏi hướng xử lý |
| 5 | `section` | Đưa ra hướng dẫn hoặc liên kết runbook |
| 6 | `actions` | Đặt nút nhận xử lý hoặc thao tác phù hợp |
| 7 | `context` | Hiển thị nguồn và mã tương quan |

Payload mẫu có thể được dán vào Builder để xem trước:

```json
{
  "text": "P1: payment-api đang gián đoạn. Incident INC-1042 cần người nhận xử lý.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Sự cố P1: payment-api",
        "emoji": true
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Thanh toán đang gián đoạn*\nMột số giao dịch không thể hoàn tất. Nhóm vận hành cần kiểm tra ngay."
      }
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Mức độ*\nP1"},
        {"type": "mrkdwn", "text": "*Môi trường*\nProduction"},
        {"type": "mrkdwn", "text": "*Incident*\nINC-1042"},
        {"type": "mrkdwn", "text": "*Trạng thái*\nĐang điều tra"}
      ]
    },
    {"type": "divider"},
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Kiểm tra dashboard và log của `payment-api`. Ghi nhận cập nhật trong thread của cảnh báo này."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_controls",
      "elements": [
        {
          "type": "button",
          "action_id": "ack_incident",
          "text": {"type": "plain_text", "text": "Nhận xử lý"},
          "value": "INC-1042",
          "style": "primary",
          "confirm": {
            "title": {"type": "plain_text", "text": "Nhận xử lý sự cố?"},
            "text": {"type": "mrkdwn", "text": "Bạn sẽ được ghi nhận là người phụ trách `INC-1042`."},
            "confirm": {"type": "plain_text", "text": "Xác nhận"},
            "deny": {"type": "plain_text", "text": "Hủy"}
          }
        },
        {
          "type": "button",
          "action_id": "open_runbook",
          "text": {"type": "plain_text", "text": "Mở runbook"},
          "url": "https://example.com/runbooks/payment-api"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Nguồn: monitoring · Event: `evt-9021`"}
      ]
    }
  ]
}
```

Trong Builder, hãy thử thay đổi thứ tự fields, nội dung mô tả và vị trí actions để đánh giá người trực có tìm thấy thông tin quan trọng nhanh hay không. Giữ fallback `text` ở cấp message để notification preview và các bề mặt không hiển thị đầy đủ blocks vẫn có thông tin cốt lõi.

## 4. Kiểm tra JSON và cấu trúc Block Kit

Preview là bước đầu. Trước khi tích hợp, hãy kiểm tra JSON theo từng lớp.

### JSON hợp lệ

JSON phải parse được. Các lỗi thường gặp gồm dấu phẩy thừa, dấu ngoặc thiếu, dấu nháy không đúng hoặc escape newline sai. Khi tạo JSON từ Java, dùng Jackson hoặc serializer tương đương; không nối chuỗi thủ công để tạo JSON vì dễ lỗi khi nội dung chứa dấu nháy, dấu xuống dòng hoặc ký tự Unicode.

### Schema hợp lệ

Kiểm tra mỗi block có `type` hợp lệ và các trường bắt buộc tương ứng. Ví dụ:

- `header` cần `text` là plain-text object.
- `section` cần ít nhất nội dung phù hợp như `text`, `fields` hoặc accessory theo schema.
- `actions` chứa `elements` với các element được hỗ trợ.
- `button` cần nhãn `text` phù hợp và nên có `action_id` nếu xử lý tương tác.
- `static_select` cần placeholder phù hợp và danh sách option hợp lệ.
- `input` chỉ dùng ở bề mặt hỗ trợ, thường trong modal.

Không lấy một ví dụ JSON hợp lệ ở message rồi chuyển nguyên xi sang modal hoặc Home tab mà không kiểm tra lại. Bề mặt khác nhau có tập block và quy tắc khác nhau.

### Thứ tự và định danh

Mảng `blocks` quyết định thứ tự tổng thể. Mảng `elements` trong `actions` quyết định thứ tự điều khiển. `block_id` nhận diện block; `action_id` nhận diện element tương tác; `value` mang dữ liệu tham chiếu về backend. Các giá trị này phải nhất quán với listener đã đăng ký trong ứng dụng.

Tránh tạo `action_id` từ dữ liệu động của người dùng. Dùng ID ổn định theo loại thao tác, chẳng hạn `ack_incident`, còn mã incident đặt trong `value`. Backend phải tra cứu lại incident và kiểm tra quyền của người thao tác; không xem `value` là bằng chứng ủy quyền.

## 5. Validation trong Builder và validation lúc chạy

Có nhiều tầng validation. Mỗi tầng bắt được một nhóm lỗi khác nhau:

| Tầng | Kiểm tra | Ví dụ lỗi còn có thể xảy ra |
|---|---|---|
| Block Kit Builder | Cấu trúc và preview khi thiết kế | Payload hợp lệ nhưng không phù hợp dữ liệu runtime |
| JSON parser | Cú pháp JSON | Dấu nháy, dấu phẩy hoặc escape sai |
| Schema/model validation | Kiểu block, trường bắt buộc, kiểu lồng nhau | Đặt element vào vị trí không hỗ trợ |
| Slack API validation | Slack chấp nhận payload và method | `invalid_blocks`, `invalid_arguments`, giới hạn nội dung |
| Authorization | Token, scopes và quyền conversation | `missing_scope`, `not_in_channel`, `channel_not_found` |
| Interaction handling | Action ID, user, team, message và quy tắc nghiệp vụ | Button hiện nhưng listener chưa xử lý hoặc user không có quyền |
| Client rendering | Cách hiển thị trên thiết bị và bề mặt thật | Text dài bị xuống dòng, accessory khó thao tác |

Slack Web API có thể trả HTTP 200 nhưng response JSON chứa `ok: false`. Vì vậy, khi gửi bằng `chat.postMessage`, kiểm tra `response.isOk()` trong Slack SDK hoặc trường `ok` của JSON. Với Incoming Webhook, kiểm tra HTTP status và response body theo hợp đồng webhook. Một preview đẹp không chứng minh request gửi thành công.

## 6. Kiểm tra nhiều kiểu màn hình và bề mặt

Block Kit do Slack render nên ứng dụng không điều khiển layout bằng CSS hoặc tọa độ pixel. Slack có thể thay đổi cách trình bày theo client, kích thước cửa sổ và bề mặt. Vì vậy, kiểm thử phải tập trung vào khả năng đọc, thứ tự thông tin và khả năng thao tác.

### Desktop

Trên desktop, không gian ngang thường rộng hơn. Fields có thể hiển thị theo nhiều cột, accessory nằm cạnh section và nhiều button trong actions có thể dễ quan sát. Dù vậy, tránh đưa toàn bộ thông tin vào một section dài hoặc quá nhiều cột khiến người đọc phải quét ngang.

Kiểm tra:

- Tiêu đề và mức độ sự cố có dễ nhận ra khi lướt channel không.
- Các fields có được nhóm theo cặp hợp lý và không tạo cột quá dài không.
- Nút chính có nhãn rõ ràng, không bị nhầm với liên kết phụ không.
- Các đường dẫn mở runbook hoặc dashboard có đúng môi trường và quyền truy cập không.
- Message vẫn dễ đọc khi channel có nhiều thông báo liên tiếp.

### Mobile

Trên mobile, chiều ngang hạn chế khiến text xuống dòng và fields có thể xếp lại. Button và select cần nhãn ngắn, dễ chạm. Một message quá dài sẽ buộc người nhận cuộn nhiều trước khi tìm thấy hành động.

Kiểm tra:

- Nội dung quan trọng xuất hiện ở phần đầu, không bị đẩy xuống dưới nhiều block phụ.
- Tiêu đề, tên dịch vụ và mức độ không bị cắt theo cách gây hiểu nhầm.
- Button có nhãn ngắn và không phụ thuộc vào vị trí cố định cạnh section.
- Các fields vẫn hiểu được khi chuyển thành bố cục hẹp.
- URL và nội dung dài không làm message khó đọc.
- Người dùng có thể mở modal hoặc thao tác select mà không mất ngữ cảnh cần thiết.

### Message, modal và Home tab

Đừng coi ba bề mặt này là một kiểu preview có thể hoán đổi:

| Bề mặt | Mục đích | Điểm cần kiểm tra |
|---|---|---|
| Message | Thông báo trong channel hoặc DM | Fallback text, thứ tự block, actions, khả năng đọc khi channel đông |
| Modal | Thu thập thông tin hoặc xác nhận một thao tác | Input block, label, hint, validation, submit/cancel và lỗi nhập liệu |
| Home tab | Màn hình ứng dụng cá nhân hóa cho người dùng | Cấu trúc điều hướng, nội dung theo user, trạng thái tải và cập nhật view |

Một `input` block phù hợp với modal nhưng không nên mặc định đưa vào message. Một action trên message có thể mở modal; sau khi người dùng submit, backend cần xác nhận request đúng hạn và xử lý dữ liệu theo quy tắc nghiệp vụ.

## 7. Quản lý dữ liệu động và template trong Java/Spring

Không nên sửa JSON bằng cách nối chuỗi theo từng sự kiện. Hãy giữ template ổn định, rồi điền dữ liệu động đã được kiểm tra. Với Slack SDK for Java, dùng model/builder để tạo block; nếu lưu JSON template, dùng Jackson để parse và bind dữ liệu theo cấu trúc có kiểm soát.

Một template có thể nhận dữ liệu như `incidentId`, `serviceName`, `severity`, `environment` và `runbookUrl`. Trước khi tạo payload, kiểm tra các trường bắt buộc, giới hạn độ dài và URL được phép. Dữ liệu từ log, exception hoặc người dùng cần được làm sạch/escape trước khi đưa vào `mrkdwn` để tránh định dạng ngoài ý muốn hoặc mention không mong muốn.

Ví dụ tạo text an toàn ở mức cơ bản:

```java
public record IncidentViewData(
    String incidentId,
    String serviceName,
    String severity,
    String environment,
    String summary
) {}

public String toSlackMrkdwn(IncidentViewData data) {
    String safeService = escapeSlackMrkdwn(data.serviceName());
    String safeSummary = escapeSlackMrkdwn(data.summary());

    return "*" + safeService + "*\n"
        + "Mức độ: " + escapeSlackMrkdwn(data.severity()) + "\n"
        + "Môi trường: " + escapeSlackMrkdwn(data.environment()) + "\n"
        + safeSummary;
}

private String escapeSlackMrkdwn(String value) {
    if (value == null) return "";
    return value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Đây là ví dụ escape cơ bản cho các ký tự đặc biệt của Slack mrkdwn; không phải bộ lọc đầy đủ cho mọi loại nội dung. Với mention, link hoặc cú pháp Slack cần thiết, hãy tạo chúng từ dữ liệu đã xác thực theo định dạng có chủ đích thay vì nối trực tiếp dữ liệu không tin cậy.

Mỗi template nên có tên và phiên bản, ví dụ `incident-alert-v2`. Lưu mẫu JSON hoặc hàm dựng block cùng test fixture. Khi thay đổi layout, so sánh preview và kết quả trên thiết bị thật trước khi phát hành để tránh một chỉnh sửa nhỏ làm mất button hoặc thay đổi `action_id` mà listener chưa được cập nhật.

## 8. Kiểm tra tương tác và luồng phản hồi

Builder có thể giúp thiết kế button/select nhưng không triển khai backend listener. Để một button hoạt động, Slack app phải bật interactivity và có endpoint hoặc Socket Mode được cấu hình. Backend cần nhận payload, xác minh nguồn request và trả acknowledgement theo thời hạn của Slack.

Với HTTP mode, kiểm tra signing secret trên raw request trước khi parse payload. Với Bolt for Java, đăng ký listener theo `action_id`; với handler tự xây dựng, định tuyến payload theo `type`, `action_id` và context. Sau đó kiểm tra user, workspace, message và quyền nghiệp vụ. Không thực hiện tác vụ dài trước acknowledgement; hãy xác nhận sớm rồi chuyển công việc sang queue/executor nếu cần.

Ví dụ ánh xạ action:

| `action_id` | Hành động backend | Kiểm tra bắt buộc |
|---|---|---|
| `ack_incident` | Gán người phụ trách incident | Incident còn mở; user thuộc nhóm được phép nhận xử lý |
| `open_runbook` | Mở liên kết hướng dẫn | URL đã được cấu hình và thuộc nguồn đáng tin cậy |
| `select_severity` | Cập nhật mức độ sự cố | Giá trị nằm trong tập mức độ cho phép; user có quyền cập nhật |

Button hiển thị đúng không có nghĩa hành động đã thành công. Cần phản hồi bằng update message, reply trong thread hoặc thông báo phù hợp sau khi nghiệp vụ được xác nhận. Dùng idempotency key hoặc kiểm tra trạng thái để tránh thao tác lặp khi người dùng nhấn nhiều lần.

## 9. Kiểm thử tự động và thủ công

Nên kết hợp unit test cho cấu trúc payload với integration test trên Slack workspace thử nghiệm.

| Loại kiểm thử | Nội dung |
|---|---|
| Unit test template | Dữ liệu mẫu tạo đúng block, element, text object và thứ tự |
| JSON parse test | Payload serialize/parse được, không lỗi escape hoặc Unicode |
| Schema test | Block và element dùng đúng trường, đúng vị trí và đúng bề mặt |
| Boundary test | Text dài, thiếu dữ liệu tùy chọn, danh sách fields/options lớn và payload gần giới hạn |
| API integration | Token, scope, channel, method và response `ok` đúng |
| Interaction integration | Button/select gọi đúng listener, acknowledgement đúng hạn và quyền được kiểm tra |
| Desktop/mobile review | Nội dung dễ đọc, actions dễ thao tác và không phụ thuộc bố cục cố định |
| Regression test | Thay đổi template không làm mất `action_id`, `block_id` hoặc fallback text |

Các tình huống nên thử thủ công gồm tên dịch vụ dài, summary nhiều dòng, URL dài, channel có nhiều message, màn hình hẹp, người dùng không có quyền nhận xử lý và message đã được cập nhật bởi người khác. Dùng dữ liệu giả lập hoặc đã ẩn thông tin nhạy cảm; không đưa token, webhook URL hoặc dữ liệu khách hàng thật vào Builder.

## 10. Checklist trước khi phát hành template

1. Đã chọn đúng bề mặt: message, modal hay Home tab.
2. Đã xem preview và kiểm tra JSON trong Block Kit Builder.
3. JSON parse được và cấu trúc block/element/composition object hợp lệ.
4. Mảng `blocks` và `elements` giữ đúng thứ tự đọc và thao tác.
5. `block_id`, `action_id` và `value` khớp với listener và quy tắc nghiệp vụ.
6. Nội dung động được kiểm tra độ dài và escape trước khi đưa vào `mrkdwn`.
7. Fallback text chứa thông tin cốt lõi.
8. Template đã được gửi thử bằng installation và token đúng workspace.
9. Response Web API hoặc webhook được kiểm tra theo đúng hợp đồng; lỗi không bị coi nhầm là thành công.
10. Button/select đã được kiểm tra với backend listener, xác thực request và quyền người dùng.
11. Message đã được xem trên desktop và mobile với dữ liệu ngắn lẫn dài.
12. Template có phiên bản và test fixture để phát hiện regression.

Block Kit Builder giúp thiết kế nhanh và quan sát cấu trúc trước khi tích hợp. Chất lượng cuối cùng vẫn phụ thuộc vào validation theo schema, quyền gửi, listener tương tác và kiểm tra trên Slack client thật. Khi giữ các bước này trong quy trình phát triển, nhóm Java/Spring có thể tạo cảnh báo rõ ràng, dễ thao tác và nhất quán trên nhiều kiểu màn hình.
