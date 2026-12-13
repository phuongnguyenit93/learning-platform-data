# Top-level text, nội dung cho trình đọc màn hình và bản xem trước thông báo

Khi gửi một message có Block Kit bằng Slack Web API, ứng dụng Java/Spring có thể cung cấp cả `blocks` và trường `text` ở cấp cao nhất (top-level text). Hai phần này phục vụ những cách đọc khác nhau: `blocks` tạo bố cục trực quan và tương tác trong Slack, còn `text` cung cấp nội dung dự phòng cho notification preview và khả năng tiếp cận.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, top-level text nên tóm tắt đầy đủ thông tin mà người nhận cần biết ngay cả khi họ chỉ nhìn thấy bản xem trước hoặc dùng trình đọc màn hình. Đừng coi `text` là một tiêu đề trang trí; đây là một phần quan trọng của hợp đồng nội dung message.

## 1. Phân biệt `text` và `blocks`

Một request `chat.postMessage` có thể chứa trường `text`, trường `blocks` hoặc cả hai. Mỗi trường có vai trò riêng:

| Thành phần | Vai trò | Người dùng thường thấy ở đâu |
| --- | --- | --- |
| Top-level `text` | Nội dung văn bản dự phòng, notification text và nội dung mặc định cho trình đọc màn hình | Notification preview, thông báo đẩy và các ngữ cảnh cần văn bản thuần |
| `blocks` | Bố cục phong phú như header, section, context, fields, image, button và thành phần tương tác | Nội dung message trong giao diện Slack |
| Text object bên trong block | Văn bản của từng thành phần, có thể dùng `plain_text` hoặc `mrkdwn` tùy loại block | Nội dung trực quan trong block; có thể được dùng để tạo fallback nếu top-level `text` bị bỏ qua |

Ví dụ, một cảnh báo có thể dùng Block Kit để hiển thị header màu sắc, thông tin dịch vụ, severity và nút mở dashboard. Top-level `text` có thể tóm tắt: “CRITICAL: payment-api production không kết nối được database. Nhóm Payments cần xử lý ngay. Incident INC-4821.” Người nhận có thể hiểu mức độ và nội dung chính từ notification preview mà không cần mở message.

Nếu chỉ gửi `blocks` mà không gửi `text`, Slack có thể cố gắng tạo văn bản dự phòng bằng cách tổng hợp nội dung từ các block được hỗ trợ. Kết quả tự tạo không phải lúc nào cũng diễn đạt đúng thứ tự, ngữ cảnh hoặc mức độ quan trọng mà ứng dụng mong muốn. Với cảnh báo quan trọng, nên chủ động cung cấp top-level `text`.

## 2. Top-level text được dùng cho notification preview

Khi message có Block Kit, Slack có thể sử dụng top-level `text` làm nội dung notification. Đây là phần người nhận có thể nhìn thấy trên thiết bị hoặc trong danh sách thông báo trước khi mở channel. Nội dung preview có thể bị giao diện cắt ngắn tùy client và thiết bị, vì vậy phần mở đầu cần truyền tải thông tin quan trọng nhất.

Một top-level text tốt cho cảnh báo nên trả lời nhanh:

- **Điều gì đã xảy ra?** Ví dụ: payment-api mất kết nối database.
- **Ở đâu?** Ví dụ: môi trường production.
- **Mức độ nào?** Ví dụ: `CRITICAL`.
- **Ai cần chú ý hoặc hành động?** Ví dụ: nhóm trực Payments.
- **Mã tham chiếu nào để tra cứu?** Ví dụ: `INC-4821`.

Không nên dùng những chuỗi quá chung chung như “Có thông báo mới”, “Xem chi tiết” hoặc “Alert” làm top-level text cho mọi loại sự kiện. Chúng không giúp người nhận quyết định có cần mở Slack ngay hay không.

Ví dụ nội dung phù hợp:

```text
CRITICAL: payment-api ở production mất kết nối database. Nhóm Payments cần xử lý ngay. Incident INC-4821.
```

Nội dung preview cần ngắn gọn và đặt thông tin quan trọng lên đầu. URL dashboard, stack trace dài và dữ liệu chẩn đoán chi tiết có thể nằm trong blocks hoặc hệ thống quan sát, được liên kết bằng nút mở dashboard/runbook.

## 3. Top-level text và trình đọc màn hình

Khả năng tiếp cận là lý do quan trọng để thiết kế top-level text. Khi message có blocks và có top-level `text`, trình đọc màn hình trong Slack mặc định đọc trường `text` ở cấp cao nhất thay vì đọc nội dung của các block. Nếu không cung cấp top-level `text`, Slack sẽ cố gắng tạo một bản văn bản gần đúng từ nội dung các block được hỗ trợ.

Điều đó có nghĩa là một message nhìn rất rõ trên màn hình vẫn có thể khó hiểu với người dùng trình đọc màn hình nếu top-level text thiếu nội dung thiết yếu. Ví dụ, nếu blocks chỉ chứa “Database connection lost” và một button “Open dashboard”, nhưng `text` chỉ là “New alert”, người dùng phụ thuộc vào trình đọc màn hình sẽ không nhận được mức độ nghiêm trọng, môi trường hoặc mã incident.

Hãy xem top-level text như một bản tóm tắt có ý nghĩa độc lập. Nó không cần lặp lại toàn bộ cách trình bày của blocks, nhưng phải giữ lại nội dung nghiệp vụ quan trọng:

- Tên dịch vụ và môi trường.
- Mức độ nghiêm trọng hoặc trạng thái.
- Mô tả ngắn về sự kiện.
- Hành động hoặc nhóm cần chú ý nếu có.
- Mã sự cố hoặc mốc thời gian quan trọng khi phù hợp.

Nếu nội dung trực quan chứa thông tin mà người dùng cần để đưa ra quyết định, hãy đưa thông tin đó vào top-level text hoặc bảo đảm nó có trong phần văn bản dự phòng được Slack hỗ trợ. Đừng giả định trình đọc màn hình sẽ đọc từng button, field hoặc image giống cách người dùng nhìn thấy bố cục.

## 4. Thiết kế nội dung tương đương giữa blocks và fallback

Top-level text không cần là bản sao từng ký tự của blocks. Nó cần truyền đạt cùng ý nghĩa cốt lõi theo cách tuần tự, dễ đọc. Blocks có thể tổ chức thông tin thành nhiều cột hoặc thành phần; top-level text nên sắp xếp thông tin theo thứ tự ưu tiên.

| Nội dung trong blocks | Nội dung nên có trong top-level text |
| --- | --- |
| Header “Payment API incident” | Tên dịch vụ và loại sự cố |
| Badge hoặc text `CRITICAL` | Mức độ nghiêm trọng bằng từ ngữ rõ ràng |
| Field `Environment: prod` | Môi trường phát sinh |
| Field `Error rate: 82%` | Chỉ số quan trọng nếu nó ảnh hưởng quyết định |
| Button “Open dashboard” | Có thể nêu “Dashboard: …” nếu link cần thiết để hành động; button không tự được đọc thay cho fallback |
| Context chứa `INC-4821` và thời điểm | Mã incident và thời điểm quan trọng |

Ví dụ blocks có thể trình bày trực quan:

```text
Header: Payment API incident
Section: Database connection lost
Fields: Severity = CRITICAL | Environment = prod
Context: Incident INC-4821
Button: Open dashboard
```

Top-level text tương đương:

```text
CRITICAL: payment-api production mất kết nối database. Incident INC-4821. Nhóm Payments cần kiểm tra ngay.
```

Người xem trực quan nhận được bố cục và nút hành động; người dùng notification preview hoặc trình đọc màn hình vẫn nhận được ý nghĩa cốt lõi. Nếu một nút là cách duy nhất để thực hiện hành động, hãy mô tả mục đích của nút bằng văn bản, ví dụ “Mở dashboard để kiểm tra”; đừng chỉ dựa vào màu sắc hoặc vị trí của nút.

## 5. Gửi top-level text cùng Block Kit bằng Slack Java SDK

Ví dụ dưới đây tạo cảnh báo có header, section, context và button. Trường `.text(...)` cung cấp fallback riêng, còn `.blocks(...)` định nghĩa bố cục trực quan.

```java
String fallbackText = "CRITICAL: payment-api production mất kết nối database. "
    + "Nhóm Payments cần kiểm tra ngay. Incident INC-4821.";

List<LayoutBlock> blocks = List.of(
    HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text("Payment API incident")
            .build())
        .build(),
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*:rotating_light: Database connection lost*")
            .build())
        .fields(List.of(
            MarkdownTextObject.builder().text("*Severity*\nCRITICAL").build(),
            MarkdownTextObject.builder().text("*Environment*\nprod").build()
        ))
        .build(),
    ContextBlock.builder()
        .elements(List.of(
            MarkdownTextObject.builder().text("Incident `INC-4821`").build()
        ))
        .build(),
    ActionsBlock.builder()
        .elements(List.of(
            ButtonElement.builder()
                .text(PlainTextObject.builder().text("Open dashboard").build())
                .url("https://monitoring.example.com/incidents/INC-4821")
                .actionId("open_incident_dashboard")
                .build()
        ))
        .build()
);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallbackText)
    .blocks(blocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Các builder minh họa theo Slack Java SDK; kiểu block và tên phương thức có thể khác giữa các phiên bản. Hãy đồng bộ dependency của dự án với API thực tế. `fallbackText` cần được tạo từ dữ liệu sự kiện đã chuẩn hóa, không lấy trực tiếp chuỗi chưa kiểm tra từ request bên ngoài.

## 6. Tránh fallback quá ngắn hoặc quá dài

Fallback quá ngắn khiến người nhận không hiểu sự kiện; fallback quá dài lại khó đọc trong notification preview và trình đọc màn hình. Chọn mức chi tiết theo loại thông báo.

| Cách viết | Đánh giá | Vì sao |
| --- | --- | --- |
| `New alert` | Không đủ | Không nêu dịch vụ, môi trường hay mức độ |
| `CRITICAL: payment-api prod database connection lost. INC-4821.` | Tốt | Nêu mức độ, dịch vụ, môi trường, sự cố và mã tham chiếu |
| Toàn bộ stack trace vài nghìn ký tự | Không phù hợp | Khó đọc, preview bị cắt và gây quá tải cho trình đọc màn hình |
| `payment-api failed; see details` | Thiếu ngữ cảnh | Không nói mức độ, môi trường hoặc nơi xem chi tiết |

Một mẫu có thể tái sử dụng:

```java
String fallbackText = "%s: %s (%s) - %s. Incident %s."
    .formatted(
        event.severity(),
        event.service(),
        event.environment(),
        event.summary(),
        event.incidentId()
    );
```

Trong thực tế, cần giới hạn độ dài của từng trường, loại bỏ ký tự điều khiển và bảo đảm `summary` không chứa token, mật khẩu hoặc dữ liệu cá nhân. Đặt severity và service ở đầu câu để chúng vẫn có ích nếu notification preview bị cắt phần cuối.

## 7. Khi nào nên bỏ qua top-level text?

Slack có thể tự tạo fallback từ blocks nếu request không cung cấp `text`. Cách này có thể hữu ích với message đơn giản, nơi các block đã có thứ tự văn bản rõ ràng và không chứa nhiều thành phần tương tác. Tuy nhiên, fallback tự tạo có thể không thể hiện đúng mức độ quan trọng hoặc quan hệ giữa các trường.

Chỉ cân nhắc bỏ qua top-level `text` khi:

- Nội dung blocks đơn giản và các text object đã diễn đạt đầy đủ ý nghĩa.
- Đã kiểm tra bản fallback Slack tạo ra trong client thực tế.
- Không có thông tin quan trọng chỉ được truyền bằng hình ảnh, màu sắc hoặc vị trí.
- Notification preview vẫn rõ và không làm mất thông tin cần hành động.

Với cảnh báo production, incident hoặc thông báo có yêu cầu phản ứng, nên gửi top-level text tường minh. Việc này giúp kiểm soát nội dung dự phòng và giảm phụ thuộc vào cách Slack tự tổng hợp blocks.

## 8. Kết hợp image alt text và nội dung thay thế

Top-level text là fallback tổng thể của message; `alt_text` là mô tả thay thế cho một hình ảnh cụ thể trong Block Kit. Hai cơ chế phục vụ phạm vi khác nhau. Nếu block chứa ảnh biểu đồ hoặc sơ đồ có ý nghĩa, hãy cung cấp alt text mô tả nội dung quan trọng của ảnh.

Ví dụ, một image block có thể có `alt_text` như “Biểu đồ tỷ lệ lỗi payment-api tăng từ 2% lên 82% trong 10 phút”. Top-level text vẫn cần nêu sự cố và severity để notification preview có ý nghĩa. Không dùng alt text để thay thế toàn bộ fallback của message.

Nếu ảnh chỉ mang tính trang trí, hãy cân nhắc không đưa thông tin thiết yếu vào ảnh. Người nhận cần có thể hiểu cảnh báo ngay cả khi hình ảnh không hiển thị hoặc trình đọc màn hình không truyền tải bố cục trực quan.

## 9. Kiểm thử notification preview và khả năng tiếp cận

Kiểm thử phải xem xét cả payload gửi đi lẫn cách message được đọc ở các ngữ cảnh khác nhau. Một số trường hợp nên có:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Message có `blocks` và top-level `text` | Notification preview sử dụng nội dung fallback có ý nghĩa |
| Message có `blocks` nhưng không có `text` | Slack tạo fallback từ các block được hỗ trợ; nội dung không bị thiếu ý chính |
| Screen reader đọc message có top-level `text` | Nội dung text cung cấp đủ severity, dịch vụ, môi trường và sự kiện |
| Screen reader đọc message không có top-level `text` | Bản tổng hợp từ blocks có thể hiểu được và không bỏ sót nội dung thiết yếu |
| Block có image | Có alt text mô tả thông tin quan trọng |
| Block có button | Mục đích hành động được diễn đạt rõ, không phụ thuộc màu sắc hoặc vị trí |
| Preview bị cắt ngắn | Thông tin ưu tiên như severity và service nằm ở đầu câu |
| Nội dung có dữ liệu nhạy cảm | Fallback, blocks và notification preview đều không để lộ bí mật |

Trong kiểm thử đơn vị, xác nhận request builder luôn gắn `text` theo policy của loại thông báo. Trong kiểm thử tích hợp, gửi message tới workspace thử nghiệm, kiểm tra preview trên desktop/mobile và dùng công cụ trình đọc màn hình để đánh giá nội dung thực tế. Kiểm thử accessibility không chỉ dừng ở việc payload có trường `text`; cần xác minh nội dung đó thực sự đủ nghĩa.

## 10. Nguyên tắc áp dụng

- Dùng `blocks` để trình bày message phong phú và `text` cấp cao nhất làm nội dung dự phòng.
- Với cảnh báo quan trọng, chủ động cung cấp top-level text thay vì phụ thuộc fallback Slack tự tạo.
- Viết fallback ngắn gọn, độc lập, nêu severity, dịch vụ, môi trường và sự kiện.
- Đặt thông tin quan trọng ở đầu câu vì notification preview có thể bị cắt ngắn.
- Khi có top-level text, thiết kế nó như nội dung chính cho trình đọc màn hình; đừng giả định screen reader sẽ đọc toàn bộ blocks.
- Dùng `alt_text` cho hình ảnh có thông tin; mô tả rõ mục đích của button bằng văn bản.
- Không để fallback, block text, alt text hoặc preview chứa token và dữ liệu nhạy cảm.
- Kiểm thử trên Slack desktop/mobile và với trình đọc màn hình.

Khi top-level text truyền tải đúng ý nghĩa của message, Block Kit có thể tạo trải nghiệm trực quan phong phú mà vẫn giữ notification preview rõ ràng và nội dung dễ tiếp cận. Điều này giúp mọi người nhận biết đúng cảnh báo, kể cả khi họ chưa mở channel hoặc sử dụng công nghệ hỗ trợ.
