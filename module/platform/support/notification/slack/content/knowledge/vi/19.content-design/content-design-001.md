# Tiêu đề, tóm tắt, mức độ nghiêm trọng và hành động tiếp theo

## 1. Mục tiêu của một thông báo Slack tốt

Một thông báo Slack có ích phải giúp người nhận hiểu nhanh điều gì đã xảy ra, mức độ ảnh hưởng ra sao và họ cần làm gì tiếp theo. Người đọc thường xem message giữa nhiều cuộc trao đổi khác, có thể đang dùng điện thoại hoặc chỉ lướt qua channel. Nếu tiêu đề mơ hồ, phần tóm tắt dài dòng, severity không nhất quán hoặc không có hành động rõ ràng, người nhận sẽ phải tự điều tra trước khi biết thông báo có liên quan tới mình hay không.

Với hệ thống Java/Spring gửi cảnh báo vận hành, kết quả tác vụ và cập nhật nghiệp vụ, nội dung cần được thiết kế theo quyết định mà người nhận phải đưa ra. Một cảnh báo lỗi production cần cho biết dịch vụ nào bị ảnh hưởng và ai cần tiếp nhận. Một tác vụ thành công có thể chỉ cần trạng thái, số liệu chính và liên kết kết quả. Một yêu cầu nghiệp vụ cần nêu người phụ trách, hạn xử lý và hành động đang chờ.

Trong module `SUPPORT_NOTIFICATION_SLACK`, Incoming Webhooks, Slack Web API, Slack SDK và Block Kit là các phương thức chuyển tải nội dung. Chúng không quyết định message có rõ ràng hay không. Ứng dụng cần chuẩn hóa tiêu đề, tóm tắt, severity và hành động tiếp theo trước khi renderer chuyển chúng thành `text` hoặc `blocks`.

## 2. Bốn câu hỏi mà message phải trả lời

Trước khi thiết kế bố cục, hãy xác định bốn câu hỏi:

1. **Điều gì đã xảy ra?** Một tiêu đề ngắn gọi tên sự kiện, đối tượng và trạng thái.
2. **Tại sao người nhận cần quan tâm?** Phần tóm tắt cho biết ảnh hưởng, phạm vi hoặc kết quả đáng chú ý.
3. **Mức độ khẩn cấp là gì?** Severity phản ánh tác động và thời gian cần phản ứng, không phản ánh cảm xúc của người tạo message.
4. **Ai cần làm gì tiếp theo và khi nào?** Hành động phải có động từ cụ thể, người chịu trách nhiệm và thời hạn nếu có.

Một message không nhất thiết phải có nhiều block. Nếu sự kiện chỉ mang tính thông tin, tiêu đề và một câu tóm tắt có thể đủ. Nếu cần điều tra, hãy bổ sung trường dữ liệu và liên kết tới dashboard, runbook hoặc hồ sơ nguồn.

## 3. Viết tiêu đề cụ thể và có thể quét nhanh

Tiêu đề là phần người nhận thường đọc đầu tiên. Nó cần phân biệt sự kiện này với các message khác trong cùng channel. Một tiêu đề tốt thường kết hợp:

- Loại sự kiện hoặc đối tượng: tác vụ xuất báo cáo, payment service, yêu cầu hỗ trợ.
- Trạng thái: thất bại, hoàn tất, đang chờ, đã khôi phục.
- Mã định danh ngắn khi cần: `EXP-8241`, `INC-2058`.

Ví dụ:

| Tiêu đề mơ hồ | Tiêu đề cụ thể hơn |
| --- | --- |
| Có lỗi xảy ra | `report-service` không xuất được báo cáo `EXP-8241` |
| Job failed | Tác vụ đồng bộ khách hàng thất bại ở production |
| Cảnh báo hệ thống | Tỷ lệ lỗi thanh toán vượt ngưỡng trong 10 phút |
| Hoàn tất | Báo cáo doanh thu tháng 11 đã sẵn sàng |
| Cần xử lý | Yêu cầu `CS-2048` còn 30 phút trước hạn SLA |

Tránh đưa toàn bộ stack trace, payload hoặc câu giải thích dài vào tiêu đề. Không dùng tiêu đề chỉ có severity như `[ERROR]` vì nó không cho biết lỗi ở đâu. Severity có thể là tiền tố, nhưng phải đi cùng sự kiện cụ thể.

Một quy ước dễ quét là:

```text
[SEVERITY] Đối tượng + sự kiện + trạng thái
```

Ví dụ: `[ERROR] payment-service không xử lý được giao dịch`. Hãy giữ thứ tự nhất quán trong cùng module để người nhận nhanh chóng nhận ra loại message.

## 4. Tóm tắt: nêu sự thật và tác động

Phần tóm tắt trả lời “điều gì đã xảy ra và ảnh hưởng ra sao?”. Nên viết từ dữ liệu quan sát được, tránh phỏng đoán nguyên nhân khi chưa có bằng chứng.

Một tóm tắt hữu ích thường có:

- **Sự kiện:** hành động hoặc trạng thái đã xảy ra.
- **Đối tượng:** dịch vụ, tác vụ, hồ sơ hoặc nhóm dữ liệu liên quan.
- **Phạm vi:** số lượng bản ghi, số yêu cầu, tenant hoặc khu vực bị ảnh hưởng nếu được phép chia sẻ.
- **Tác động:** người dùng hoặc quy trình nào đang bị ảnh hưởng.
- **Thời điểm:** thời gian xảy ra hoặc khoảng thời gian đo lường, kèm múi giờ khi cần.

Ví dụ chưa tốt:

```text
Tác vụ xử lý bị lỗi. Vui lòng kiểm tra.
```

Ví dụ tốt hơn:

```text
Tác vụ EXP-8241 dừng sau khi xử lý 8.200/10.000 bản ghi. 1.800 bản ghi còn lại chưa được xuất; báo cáo chưa sẵn sàng cho nhóm tài chính.
```

Tóm tắt không nên khẳng định nguyên nhân nếu hệ thống chỉ ghi nhận triệu chứng. Viết “kết nối tới database bị timeout” khi log xác nhận timeout; không viết “database quá tải” nếu chưa có số liệu chứng minh. Phân biệt rõ dữ kiện, giả thuyết và hướng điều tra.

## 5. Xây dựng hệ thống severity nhất quán

Severity cho biết mức độ ảnh hưởng và mức độ ưu tiên phản ứng. Nó không nên được chọn tùy cảm giác của từng service hoặc từng developer. Hãy định nghĩa tiêu chí chung và áp dụng xuyên suốt các loại thông báo.

Một thang tham khảo:

| Severity | Khi nào dùng | Kỳ vọng phản ứng |
| --- | --- | --- |
| `INFO` | Sự kiện bình thường, kết quả thành công hoặc cập nhật không cần can thiệp. | Đọc khi phù hợp; không cần đánh thức người trực. |
| `NOTICE` | Thay đổi đáng chú ý hoặc sự kiện cần theo dõi nhưng chưa ảnh hưởng nghiêm trọng. | Nhóm liên quan xem trong quy trình làm việc thông thường. |
| `WARNING` | Có dấu hiệu bất thường, rủi ro tăng hoặc cần hành động trước khi thành sự cố. | Người phụ trách kiểm tra trong thời hạn đã định. |
| `ERROR` | Một chức năng hoặc tác vụ đã thất bại, cần điều tra hoặc khôi phục. | Nhóm sở hữu dịch vụ tiếp nhận và xử lý theo SLA. |
| `CRITICAL` | Sự cố nghiêm trọng đang ảnh hưởng lớn, có nguy cơ mất dữ liệu hoặc gián đoạn dịch vụ diện rộng. | Kích hoạt quy trình incident/on-call đã định nghĩa. |

Đây là taxonomy tham khảo; tổ chức có thể dùng bốn mức hoặc tên khác, nhưng phải công bố tiêu chí và hành động tương ứng. Không nên tạo quá nhiều mức gần giống nhau khiến người gửi không biết chọn mức nào.

Severity phải phản ánh tác động, không phản ánh mức độ khó chịu của lỗi. Một exception trong tác vụ thử nghiệm không tự động là `CRITICAL`; một lỗi thanh toán ảnh hưởng nhiều người dùng có thể cần mức cao dù log chỉ có một dòng.

## 6. Phân biệt severity, priority và trạng thái

Ba khái niệm này thường bị trộn lẫn:

- **Severity:** mức độ nghiêm trọng của tác động.
- **Priority:** thứ tự công việc cần được xử lý so với các công việc khác, có thể phụ thuộc thời hạn và nguồn lực.
- **Status:** trạng thái hiện tại của sự kiện hoặc công việc, ví dụ `OPEN`, `INVESTIGATING`, `MITIGATED`, `RESOLVED`.

Ví dụ một cảnh báo có severity `WARNING`, priority cao vì sắp tới hạn SLA và status `OPEN`. Một sự cố `CRITICAL` có thể đã chuyển sang `MITIGATED` nhưng vẫn cần theo dõi. Không thay severity thành `SUCCESS` khi sự cố được khôi phục; hãy giữ mức tác động lịch sử và cập nhật status.

Nên hiển thị các trường riêng nếu chúng có ý nghĩa với người nhận:

```text
Severity: ERROR
Status: INVESTIGATING
Priority: P1
```

Không dùng màu sắc hoặc emoji làm tín hiệu duy nhất. Hãy ghi severity bằng chữ để message vẫn rõ trong client, theme hoặc công nghệ hỗ trợ truy cập khác nhau.

## 7. Gắn severity với tiêu chí có thể đo lường

Để giảm bất đồng, định nghĩa tiêu chí dựa trên tác động và phạm vi. Ví dụ:

| Tiêu chí | Câu hỏi đánh giá |
| --- | --- |
| Phạm vi người dùng | Bao nhiêu người dùng hoặc khách hàng bị ảnh hưởng? |
| Mức độ chức năng | Một chức năng phụ bị lỗi hay luồng nghiệp vụ cốt lõi bị dừng? |
| Dữ liệu | Có nguy cơ mất, sai lệch hoặc lộ dữ liệu không? |
| Khả năng phục hồi | Có workaround an toàn hay hệ thống tự phục hồi được không? |
| Thời gian | Ảnh hưởng đang diễn ra hay chỉ là lỗi thoáng qua đã tự khôi phục? |
| Nghĩa vụ | Có vi phạm SLA, deadline hoặc yêu cầu pháp lý/hợp đồng không? |

Ví dụ chính sách:

- `WARNING`: tỷ lệ lỗi tăng nhưng còn dưới ngưỡng gây gián đoạn; có workaround và chưa có xác nhận ảnh hưởng rộng.
- `ERROR`: một tác vụ quan trọng thất bại và cần người phụ trách xử lý trước khi quy trình tiếp theo bị ảnh hưởng.
- `CRITICAL`: dịch vụ cốt lõi ngừng hoạt động, dữ liệu có nguy cơ bị mất hoặc ảnh hưởng lớn đang diễn ra.

Các ngưỡng số cụ thể nên được xác định theo SLO, SLA và đặc điểm sản phẩm. Không sao chép một ngưỡng phần trăm chung cho mọi dịch vụ.

## 8. Viết hành động tiếp theo bằng động từ cụ thể

Phần hành động cần cho người nhận biết phải làm gì. Những câu như “Vui lòng kiểm tra”, “Cần chú ý” hoặc “Theo dõi thêm” thường không đủ rõ nếu không nói kiểm tra gì, ở đâu và ai chịu trách nhiệm.

Hãy dùng cấu trúc:

```text
Hành động: [động từ] [đối tượng] tại [liên kết/hệ thống]
Người phụ trách: [nhóm hoặc vai trò]
Thời hạn: [thời điểm hoặc SLA]
```

Ví dụ:

| Cách viết chung chung | Hành động rõ ràng |
| --- | --- |
| Kiểm tra lỗi | Mở dashboard `report-service`, kiểm tra nhóm lỗi `EXPORT_TIMEOUT` và xác định các bản ghi chưa xử lý. |
| Theo dõi hệ thống | Nhóm on-call kiểm tra tỷ lệ lỗi thanh toán trong 10 phút tiếp theo. |
| Xử lý yêu cầu | Nhóm Customer Operations nhận hồ sơ `CS-2048` và cập nhật người phụ trách trước 16:00 UTC. |
| Chạy lại job | Sau khi xác minh dữ liệu đầu vào, khởi chạy lại `EXP-8241` theo runbook xuất báo cáo. |

Không đề xuất hành động phá hủy như xóa dữ liệu hoặc chạy lại tác vụ có thể tạo giao dịch trùng nếu chưa có điều kiện xác minh. Với hành động rủi ro, nêu rõ bước kiểm tra trước và dẫn tới runbook đã được phê duyệt.

## 9. Chỉ rõ người chịu trách nhiệm và thời hạn

Một message gửi vào channel chưa chắc đã có người nhận trách nhiệm. Nếu cần hành động, hãy nêu vai trò hoặc nhóm chịu trách nhiệm. Có thể mention user hoặc user group đã được xác minh, nhưng không cần mention mọi thành viên trong channel.

Ví dụ:

```text
Người phụ trách: nhóm platform-oncall
Hạn phản hồi: trong 15 phút
Hành động: xác minh health check và kiểm tra runbook DB connection.
```

Thời hạn nên có mốc cụ thể hoặc khoảng thời gian rõ ràng. Nếu dùng thời gian tương đối như “trong 15 phút”, hệ thống nên tính từ thời điểm phát sinh hoặc thời điểm gửi và có quy ước rõ. Với các đội làm việc ở nhiều múi giờ, hiển thị UTC hoặc múi giờ được thống nhất.

Mention `<!channel>` hoặc `<!here>` chỉ dành cho trường hợp thực sự cần huy động rộng. Nếu một nhóm cụ thể chịu trách nhiệm, mention group ID của nhóm đó hoặc ghi tên nhóm theo quy ước. Nếu không cần phản hồi, đừng tạo hành động giả chỉ để message trông có vẻ khẩn cấp.

## 10. Thiết kế thứ tự thông tin trong message

Người đọc thường quét từ trên xuống. Hãy đặt thông tin quan trọng nhất trước và chi tiết hỗ trợ sau.

Một bố cục khuyến nghị:

1. **Tiêu đề:** sự kiện và trạng thái.
2. **Tóm tắt:** điều gì xảy ra, tác động và phạm vi.
3. **Severity/status:** mức độ và trạng thái hiện tại.
4. **Thông tin chính:** service, environment, mã tác vụ, thời gian, số liệu.
5. **Hành động:** việc cần làm, người phụ trách, thời hạn.
6. **Liên kết:** dashboard, runbook hoặc hồ sơ nguồn.
7. **Dấu vết:** event ID, correlation ID hoặc mã tham chiếu.

Không nhất thiết phải hiển thị tất cả trường trong mọi message. Với `INFO`, có thể bỏ phần người phụ trách và thời hạn. Với `CRITICAL`, hành động và người trực cần xuất hiện sớm. Với kết quả thành công, số liệu và liên kết tải kết quả có thể quan trọng hơn severity.

## 11. Mẫu nội dung cảnh báo vận hành

Một cảnh báo vận hành nên giúp on-call quyết định có cần điều tra ngay không và bắt đầu từ đâu.

```text
[CRITICAL] payment-service không xử lý được giao dịch

Tóm tắt: Tỷ lệ giao dịch thất bại đạt 38% trong 5 phút gần nhất. Luồng thanh toán mới đang bị ảnh hưởng tại production.

Severity: CRITICAL
Status: OPEN
Service: payment-service
Environment: production
Bắt đầu: 09:15 UTC
Phạm vi: payment API

Hành động: Nhóm platform-oncall kiểm tra dashboard payment và runbook xử lý lỗi gateway ngay.
Thời hạn phản hồi: theo quy trình incident P1.
Dashboard: https://internal.example/observability/payment
Runbook: https://internal.example/runbooks/payment-failure
Correlation ID: corr-72ab19
```

Nếu nguyên nhân chưa được xác nhận, chỉ mô tả triệu chứng và tác động. Khi có thêm bằng chứng, cập nhật message hoặc thread bằng kết quả điều tra. Không đưa stack trace đầy đủ hoặc token vào Slack.

## 12. Mẫu nội dung kết quả tác vụ

Thông báo kết quả tác vụ thường không cần broadcast mention. Người nhận cần biết tác vụ nào, kết quả gì, số liệu chính và nơi lấy đầu ra.

```text
[SUCCESS] Báo cáo doanh thu tháng 11 đã sẵn sàng

Tóm tắt: Tác vụ EXP-8241 đã xử lý 10.000/10.000 bản ghi trong 42 giây; không có bản ghi lỗi.

Status: COMPLETED
Môi trường: production
Thời điểm hoàn tất: 09:42 UTC

Hành động: Mở trang kết quả để xem và tải báo cáo.
Kết quả: https://internal.example/exports/EXP-8241
Event ID: evt-91d8f0
```

Nếu tác vụ thất bại, nêu số bản ghi đã xử lý và số còn lại, mã lỗi an toàn, khả năng chạy lại và điều kiện trước khi retry. Không viết “chạy lại ngay” nếu tác vụ không idempotent hoặc có nguy cơ tạo dữ liệu trùng.

## 13. Mẫu nội dung cập nhật nghiệp vụ

Thông báo nghiệp vụ cần nêu đối tượng, thay đổi, tác động tới quy trình và người đang cần hành động.

```text
[ACTION REQUIRED] Yêu cầu hỗ trợ CS-2048 sắp vượt hạn SLA

Tóm tắt: Yêu cầu chưa có người xử lý và còn 30 phút trước hạn phản hồi cam kết.

Severity: WARNING
Status: UNASSIGNED
Nhóm phụ trách: Customer Operations
Hạn SLA: 16:00 UTC

Hành động: Nhận hồ sơ CS-2048, chỉ định người phụ trách và cập nhật kế hoạch phản hồi.
Hồ sơ: https://internal.example/support/CS-2048
```

Chỉ đưa thông tin khách hàng hoặc nội dung hồ sơ vào channel đã được phê duyệt. Nếu channel có thành viên ngoài tổ chức, dùng bản tóm tắt đã giảm dữ liệu hoặc chuyển người nhận tới hệ thống nghiệp vụ có kiểm soát truy cập.

## 14. Chuyển nội dung thành Block Kit

Block Kit giúp tách tiêu đề, trường dữ liệu và hành động. Dù dùng blocks, trường `text` cấp message vẫn nên chứa bản tóm tắt độc lập, đủ nghĩa khi không hiển thị bố cục trực quan.

Ví dụ payload:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] Tác vụ EXP-8241 thất bại trong production. Đã xử lý 8.200/10.000 bản ghi. Nhóm report-operations cần kiểm tra danh sách lỗi.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Tác vụ xuất báo cáo thất bại"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Severity*\nERROR" },
        { "type": "mrkdwn", "text": "*Status*\nOPEN" },
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Task*\nEXP-8241" },
        { "type": "mrkdwn", "text": "*Processed*\n8.200/10.000" },
        { "type": "mrkdwn", "text": "*Duration*\n42 giây" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Tác động:* Báo cáo chưa sẵn sàng. 1.800 bản ghi còn lại chưa được xuất."
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Hành động:* Nhóm report-operations kiểm tra danh sách lỗi trước khi quyết định chạy lại."
      },
      "accessory": {
        "type": "button",
        "text": {
          "type": "plain_text",
          "text": "Mở chi tiết"
        },
        "url": "https://internal.example/exports/EXP-8241",
        "action_id": "open_export_details"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Event: evt-91d8f0 | Correlation: corr-a18d2c"
        }
      ]
    }
  ]
}
```

Các ID và URL trong ví dụ là dữ liệu giả. Trong ứng dụng thực tế, channel phải được resolver chọn theo tenant và installation; URL phải được tạo từ hệ thống đáng tin cậy. Button chỉ mở trang chi tiết, còn quyền xem dữ liệu phải được kiểm tra ở trang đích.

## 15. Mô hình dữ liệu nội dung trung lập trong Java

Nên chuẩn hóa nội dung trước khi renderer chuyển thành Slack payload. Một mô hình application đơn giản có thể như sau:

```java
public record NotificationContent(
    String title,
    String summary,
    Severity severity,
    NotificationStatus status,
    List<ContentField> fields,
    NextAction nextAction,
    List<NotificationLink> links,
    Instant occurredAt,
    String eventId,
    String correlationId
) {}

public enum Severity {
    INFO, NOTICE, WARNING, ERROR, CRITICAL
}

public record ContentField(String label, String value) {}

public record NextAction(
    String instruction,
    String owner,
    Instant dueAt
) {}
```

Mô hình này không chứa `channel`, `blocks`, `mrkdwn`, Slack user ID hoặc token. `owner` nên là nhóm/vai trò logic hoặc khóa người nhận đã được ứng dụng quản lý; adapter mới chuyển nó thành mention nếu chính sách cho phép.

Trước khi render, validate các trường bắt buộc theo loại message. Ví dụ `CRITICAL` cần có tác động, người/nhóm tiếp nhận và hành động; `INFO` có thể chỉ cần title, summary và link. Không bắt mọi notification phải có cùng số trường nếu điều đó làm message dài và khó đọc.

## 16. Render tiêu đề, severity và hành động trong Spring

Renderer nên nhận mô hình đã validate và tạo cả fallback text lẫn blocks. Ví dụ phác thảo:

```java
public SlackMessage render(NotificationContent content) {
    String fallback = "[" + content.severity() + "] "
        + content.title() + ". " + content.summary();

    List<LayoutBlock> blocks = new ArrayList<>();
    blocks.add(HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.title())
            .build())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.summary())
            .build())
        .fields(List.of(
            MarkdownTextObject.builder()
                .text("*Severity*\n" + content.severity())
                .build(),
            MarkdownTextObject.builder()
                .text("*Status*\n" + content.status())
                .build()
        ))
        .build());

    if (content.nextAction() != null) {
        blocks.add(SectionBlock.builder()
            .text(PlainTextObject.builder()
                .text("Hành động: " + content.nextAction().instruction())
                .build())
            .build());
    }

    return new SlackMessage(fallback, blocks);
}
```

Đây là ví dụ kiến trúc; builder và kiểu block phải khớp phiên bản Slack SDK của dự án. Renderer thực tế cần escape dữ liệu không đáng tin cậy nếu dùng `mrkdwn`, kiểm tra giới hạn độ dài, loại bỏ trường rỗng và bảo đảm fallback có đủ nội dung quan trọng.

Không đưa logic định tuyến channel hoặc đọc secret vào renderer. Renderer chỉ trình bày nội dung; destination resolver và transport adapter chịu trách nhiệm chọn nơi gửi và gọi Slack.

## 17. Tránh các kiểu message gây nhiễu

Một thông báo rõ ràng vẫn có thể gây nhiễu nếu gửi sai tần suất hoặc dùng severity không phù hợp. Các lỗi thiết kế thường gặp:

- **Mọi exception đều là `CRITICAL`:** người nhận mất khả năng phân biệt sự cố nghiêm trọng.
- **Tiêu đề chỉ ghi “Error” hoặc “Alert”:** không cho biết service hay tác vụ liên quan.
- **Không có tác động:** người nhận không biết sự kiện ảnh hưởng người dùng hoặc quy trình nào.
- **Không có người phụ trách:** channel nhận được message nhưng không ai chịu trách nhiệm.
- **Mention toàn channel cho thông tin thường:** tạo notification không cần thiết.
- **Gửi mỗi heartbeat thành một message:** channel nhanh chóng bị ngập.
- **Lặp lại cùng cảnh báo không có thay đổi:** người nhận khó nhận ra sự kiện mới.
- **Đưa log hoặc stack trace dài vào message:** che khuất hành động cần làm và có thể lộ dữ liệu.
- **Dùng màu/emoji thay cho chữ:** người đọc hoặc công nghệ hỗ trợ có thể không nhận ra severity.

Hãy gộp cảnh báo lặp theo incident key, cập nhật message hoặc thread khi trạng thái thay đổi, và chỉ phát message mới khi có sự kiện đáng chú ý. Severity và mention phải dựa trên chính sách, không dựa trên việc muốn message nổi bật hơn.

## 18. Giữ nội dung nhất quán khi cập nhật trạng thái

Nếu ứng dụng dùng `chat.update`, message ban đầu có thể thay đổi từ `OPEN` sang `INVESTIGATING`, `MITIGATED` rồi `RESOLVED`. Khi cập nhật, hãy giữ tiêu đề nhận diện sự kiện và thay đổi status, tóm tắt cùng hành động cho phù hợp.

Ví dụ:

| Trạng thái | Nội dung hành động |
| --- | --- |
| `OPEN` | Nhóm on-call xác minh dashboard và bắt đầu điều tra. |
| `INVESTIGATING` | Đang kiểm tra lỗi gateway; chưa xác nhận nguyên nhân. |
| `MITIGATED` | Đã chuyển lưu lượng sang vùng dự phòng; tiếp tục theo dõi tỷ lệ lỗi. |
| `RESOLVED` | Tỷ lệ lỗi trở về ngưỡng bình thường; hoàn tất theo dõi sau sự cố. |

Không thay lịch sử severity để làm sự cố có vẻ nhẹ hơn sau khi khôi phục. Có thể hiển thị `Severity: CRITICAL` và `Status: RESOLVED` cùng lúc. Nếu cần lưu diễn biến chi tiết, đăng reply trong thread thay vì ghi đè mọi mốc bằng `chat.update`.

## 19. Kiểm tra chất lượng nội dung trước khi gửi

Một validator nội dung có thể kiểm tra các điều kiện sau trước khi gọi Slack:

- Tiêu đề nêu rõ đối tượng và trạng thái, không chỉ là mã lỗi.
- Tóm tắt chứa dữ kiện đã xác nhận và tác động chính.
- Severity thuộc taxonomy hợp lệ và có tiêu chí tương ứng.
- Status phản ánh trạng thái hiện tại, không bị dùng thay severity.
- Hành động có động từ cụ thể; nếu cần, có owner và due time.
- Liên kết thuộc domain được phép và dẫn tới trang có xác thực.
- Nội dung không chứa token, webhook URL, stack trace đầy đủ hoặc dữ liệu không được phép chia sẻ.
- Mention chỉ dùng người/nhóm có trách nhiệm và được xác minh.
- Fallback `text` đủ nghĩa ngay cả khi blocks không hiển thị.
- Message không lặp lại cảnh báo đang mở nếu chưa có thay đổi đáng kể.

Không phải điều kiện nào cũng bắt buộc với mọi loại thông báo. Có thể định nghĩa schema riêng cho `OPERATIONAL_ALERT`, `JOB_RESULT` và `BUSINESS_UPDATE` để validate theo mục đích.

## 20. Kiểm thử nội dung và chính sách severity

Unit test nên xác minh cả nội dung lẫn quyết định phân loại:

- Sự kiện có tác động diện rộng được phân loại theo tiêu chí severity đã định nghĩa.
- Lỗi thử nghiệm hoặc lỗi đã tự phục hồi không bị nâng lên `CRITICAL` chỉ vì có exception.
- Tiêu đề chứa đối tượng và trạng thái cần thiết.
- Tóm tắt không khẳng định nguyên nhân chưa được xác nhận.
- Hành động nêu đúng nhóm phụ trách và thời hạn.
- `INFO` không tạo mention không cần thiết.
- `CRITICAL` có hành động và quy trình tiếp nhận phù hợp.
- Fallback text truyền đạt đủ sự kiện, severity và bước tiếp theo.
- Nội dung không vượt giới hạn Slack và không chứa secret.
- Cập nhật status giữ nguyên severity và định danh sự kiện.

Integration test nên dùng channel thử nghiệm để xem message thực tế trên desktop và mobile. Thu thập phản hồi từ người nhận về khả năng quét nhanh, mức độ rõ của hành động và tần suất cảnh báo; điều chỉnh taxonomy và template theo quy trình vận hành thay vì chỉ dựa vào cảm nhận của người viết.

## 21. Checklist trước khi đưa template vào production

- [ ] Tiêu đề gọi tên sự kiện, đối tượng và trạng thái.
- [ ] Tóm tắt nêu dữ kiện, phạm vi và tác động đã xác nhận.
- [ ] Severity có tiêu chí thống nhất và không bị nhầm với priority/status.
- [ ] Hành động tiếp theo dùng động từ cụ thể, có owner và deadline khi cần.
- [ ] Người nhận được chọn theo trách nhiệm; mention không rộng hơn cần thiết.
- [ ] Link trỏ tới dashboard, runbook hoặc hồ sơ có kiểm soát truy cập.
- [ ] Fallback text dễ hiểu khi không hiển thị Block Kit.
- [ ] Nội dung không chứa secret, dữ liệu cá nhân dư thừa hoặc log dài.
- [ ] Template phân biệt cảnh báo vận hành, kết quả tác vụ và cập nhật nghiệp vụ.
- [ ] Có quy tắc gộp cảnh báo, chống lặp và cập nhật trạng thái.
- [ ] Unit test kiểm tra severity, title, summary, next action và dữ liệu nhạy cảm.
- [ ] Integration test xác minh bố cục và khả năng đọc trên Slack client thực tế.

## 22. Nguyên tắc cần ghi nhớ

Một message Slack tốt bắt đầu bằng tiêu đề cụ thể, tiếp theo là tóm tắt dựa trên dữ kiện, severity theo tiêu chí tác động và hành động tiếp theo có người chịu trách nhiệm. Hãy phân biệt severity với priority và status; dùng mức nghiêm trọng nhất quán; nêu rõ tác động thay vì chỉ báo lỗi; và viết hành động bằng động từ để người nhận biết phải làm gì.

Trong Java/Spring, chuẩn hóa nội dung thành mô hình trung lập trước khi render thành `text` hoặc Block Kit. Fallback phải đủ nghĩa, link phải an toàn, mention phải đúng người và message cần được gộp hoặc cập nhật khi trạng thái thay đổi. Khi người nhận có thể hiểu sự kiện, đánh giá mức độ và bắt đầu hành động chỉ sau một lần quét, thông báo đã làm đúng nhiệm vụ mà không biến channel thành luồng log.
