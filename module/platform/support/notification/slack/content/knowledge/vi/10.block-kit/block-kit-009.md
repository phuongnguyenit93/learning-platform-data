# Alt text, tính dễ đọc và không dùng màu làm tín hiệu duy nhất

Một message Block Kit có thể trông rõ ràng với người nhìn thấy toàn bộ giao diện nhưng vẫn khó hiểu với người dùng screen reader, người dùng chế độ tương phản cao hoặc người đọc trên màn hình nhỏ. Để thông báo Slack thực sự hữu ích, ứng dụng Java/Spring cần cung cấp văn bản thay thế cho hình ảnh, nội dung dự phòng có đủ ý nghĩa, nhãn hành động rõ ràng và cách biểu đạt trạng thái không phụ thuộc riêng vào màu sắc.

Trong hệ thống thông báo Slack, mục tiêu là để người nhận hiểu được sự kiện, mức độ nghiêm trọng và hành động cần làm dù họ không nhìn thấy màu, icon hoặc bố cục trực quan của message. Block Kit nên tổ chức thông tin để dễ quét bằng mắt, đồng thời có nội dung văn bản tương đương cho công nghệ hỗ trợ.

## 1. Khả năng tiếp cận là một phần của thiết kế thông báo

Một cảnh báo thường có nhiều dấu hiệu trực quan: màu đỏ cho lỗi nghiêm trọng, biểu tượng cảnh báo, tiêu đề lớn, biểu đồ và nút mở sự cố. Những dấu hiệu đó có thể giúp quét nhanh, nhưng không phải người dùng nào cũng nhận được cùng thông tin từ hình ảnh và màu sắc.

Các trường hợp cần tính đến:

- Người dùng screen reader cần thông tin có thể đọc thành lời và có thứ tự hợp lý.
- Người dùng không phân biệt được một số màu vẫn cần biết trạng thái và mức độ.
- Người dùng phóng to giao diện hoặc đọc trên màn hình nhỏ cần tiêu đề, đoạn văn và nút ngắn gọn.
- Người dùng chỉ nghe nội dung thông báo cần hiểu sự kiện mà không phải mở từng block.
- Người dùng thao tác bằng bàn phím cần nhãn điều khiển rõ ràng và không phụ thuộc vào vị trí trực quan.

Khả năng tiếp cận không phải một phần trang trí thêm vào cuối. Hãy xác định thông tin quan trọng trước, sau đó chọn block, icon, màu và cách trình bày phù hợp.

## 2. Trường text cấp message là nội dung dự phòng quan trọng

Khi gửi message có **blocks**, Slack có thể dùng trường **text** cấp cao nhất làm nội dung thông báo và nội dung mà screen reader ưu tiên đọc thay cho việc đi qua từng block. Vì vậy, không nên chỉ đặt thông tin quan trọng trong các block trực quan rồi để trường **text** trống hoặc ghi một câu chung chung.

Trường **text** nên tóm tắt đủ các ý mà người nhận cần biết:

1. Hệ thống hoặc dịch vụ phát sinh sự kiện.
2. Mức độ nghiêm trọng và trạng thái hiện tại.
3. Tác động chính hoặc triệu chứng.
4. Mã sự kiện để truy vết.
5. Hành động tiếp theo hoặc liên kết có nhãn rõ ràng.

Ví dụ, trường **text** như “Có cảnh báo mới” không cung cấp đủ ngữ cảnh. Người nghe không biết dịch vụ nào gặp lỗi, mức độ ra sao hay cần làm gì.

~~~json
{
  "text": "[Nghiêm trọng] Payment API: 18% giao dịch thất bại trong 5 phút gần nhất. Sự cố INC-4821 đang được điều tra. Mở hồ sơ sự cố để xem chi tiết.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment API cần được xử lý"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Mức độ:* Nghiêm trọng\n*Trạng thái:* Đang điều tra\n*Tác động:* 18% giao dịch thất bại trong 5 phút gần nhất.\n*Mã sự cố:* INC-4821"
      }
    }
  ]
}
~~~

Phần **text** là một bản tóm tắt có thể hiểu độc lập; các block bổ sung bố cục và chi tiết cho người đọc giao diện trực quan. Đừng giả định Slack sẽ luôn chuyển toàn bộ nội dung phức tạp của blocks thành một bản đọc thay thế đầy đủ.

## 3. Viết alt text cho image block

Image block của Block Kit có trường **alt_text** để mô tả hình ảnh bằng văn bản. Alt text nên truyền đạt thông tin mà người dùng cần từ hình ảnh, thay vì chỉ nói chung chung rằng có một hình ảnh.

Ví dụ không hữu ích:

- “Ảnh”
- “Biểu đồ”
- “Screenshot”
- “Hình bên dưới”

Ví dụ hữu ích:

- “Biểu đồ cho thấy tỷ lệ lỗi tăng từ 1% lên 18% trong 5 phút; ngưỡng cảnh báo là 5%.”
- “Ảnh chụp dashboard hiển thị payment-api đang ở trạng thái degraded.”
- “Sơ đồ luồng xử lý cho thấy hàng đợi thanh toán bị ùn tại bước xác nhận.”

Một alt text tốt thường:

- Ngắn gọn, mô tả nội dung hoặc ý nghĩa của ảnh.
- Nêu xu hướng, trạng thái hoặc kết quả quan trọng nếu ảnh là biểu đồ.
- Không lặp lại toàn bộ tiêu đề và đoạn văn ngay trước ảnh.
- Không thêm thông tin không có trong ảnh.
- Tránh mô tả màu sắc như cách duy nhất để nhận biết dữ liệu.

Ví dụ image block:

~~~json
{
  "type": "image",
  "image_url": "https://assets.example.com/alerts/payment-error-rate.png",
  "alt_text": "Tỷ lệ giao dịch lỗi tăng từ 1% lên 18% trong 5 phút, vượt ngưỡng cảnh báo 5%.",
  "title": {
    "type": "plain_text",
    "text": "Tỷ lệ lỗi thanh toán"
  }
}
~~~

URL ảnh là ví dụ minh họa. Trong ứng dụng thật, dùng URL mà Slack có thể truy cập và không chứa token hoặc thông tin bí mật. Alt text cần được tạo cùng dữ liệu biểu đồ để nội dung mô tả khớp với hình được gửi.

### Alt text không thay thế dữ liệu quan trọng

Nếu biểu đồ có nhiều điểm dữ liệu hoặc cần người nhận so sánh chính xác, một câu alt text có thể không đủ. Hãy bổ sung tóm tắt hoặc một bảng dữ liệu ngắn trong message, hoặc liên kết tới dashboard có quyền truy cập phù hợp.

Ví dụ, thay vì chỉ nói “Biểu đồ có xu hướng tăng”, hãy ghi “Tỷ lệ lỗi tăng từ 1% lên 18%; ngưỡng cảnh báo là 5%”. Nếu người nhận cần xem các giá trị theo từng phút, cung cấp bảng hoặc liên kết tới dữ liệu đầy đủ.

### Hình ảnh trang trí

Nếu hình ảnh không mang thêm thông tin, đừng dùng nó để truyền đạt trạng thái hoặc hướng dẫn. Image block vẫn cần trường alt text theo cấu trúc Slack; hãy mô tả ngắn vai trò trang trí hoặc nhận diện của ảnh, và bảo đảm mọi thông tin nghiệp vụ quan trọng đã có trong text.

## 4. Dùng plain_text và mrkdwn có chủ đích

Block Kit hỗ trợ các đối tượng văn bản như **plain_text** và **mrkdwn**. Chọn loại phù hợp với nội dung:

| Kiểu | Nên dùng khi | Lưu ý |
|---|---|---|
| **plain_text** | Tiêu đề, nhãn, tên trạng thái hoặc nội dung không cần định dạng | Dễ dự đoán cách hiển thị; không dựa vào cú pháp Markdown |
| **mrkdwn** | Cần in đậm, liên kết có nhãn hoặc cấu trúc văn bản ngắn | Kiểm soát ký tự định dạng và dữ liệu đầu vào |

Ưu tiên **plain_text** cho header, nhãn và nội dung do người dùng nhập nếu không cần định dạng. Dùng **mrkdwn** cho phần mô tả khi cần nhấn mạnh hoặc tạo liên kết. Không nối dữ liệu không tin cậy vào cú pháp mrkdwn mà chưa xử lý; ký tự như dấu sao, dấu gạch dưới, dấu ngoặc nhọn hoặc dấu nháy ngược có thể làm thay đổi cách hiển thị.

Tránh dùng biểu tượng hoặc chữ viết tắt làm nội dung duy nhất. Ví dụ, chỉ hiển thị “⚠️” không nói rõ điều gì xảy ra. Viết “Mức độ: Nghiêm trọng” rồi có thể thêm biểu tượng để người nhìn quét nhanh hơn.

## 5. Không dùng màu làm tín hiệu duy nhất

Màu sắc có thể hỗ trợ phân nhóm nhưng không nên là cách duy nhất để truyền đạt trạng thái, mức độ hoặc kết quả. Người dùng có thể không phân biệt được màu, dùng chế độ đơn sắc, dùng theme khác hoặc nghe nội dung qua screen reader.

Không nên thiết kế như sau:

- Một thanh đỏ có nghĩa “thất bại”, thanh xanh có nghĩa “thành công”, nhưng không có chữ trạng thái.
- Một biểu đồ chỉ phân biệt các chuỗi dữ liệu bằng màu mà không có nhãn hoặc giá trị.
- Một nút màu đỏ được kỳ vọng là người dùng tự hiểu “xóa” hoặc “dừng”.
- Một icon màu vàng biểu thị “đang chờ” nhưng không có mô tả.

Hãy kết hợp màu với ít nhất một dấu hiệu khác:

| Trạng thái | Nhãn văn bản | Có thể dùng thêm |
|---|---|---|
| Nghiêm trọng | **Mức độ: Nghiêm trọng** | Biểu tượng cảnh báo |
| Cảnh báo | **Mức độ: Cảnh báo** | Biểu tượng chú ý |
| Đang xử lý | **Trạng thái: Đang xử lý** | Biểu tượng tiến trình |
| Thành công | **Trạng thái: Đã hoàn tất** | Biểu tượng dấu kiểm |
| Thất bại | **Trạng thái: Thất bại** | Biểu tượng lỗi |

Nếu dùng màu trong attachment hoặc biểu đồ, hãy giữ nhãn trạng thái bằng chữ và thêm chú giải. Đừng yêu cầu người đọc ghi nhớ rằng “đỏ luôn là lỗi” nếu không có nội dung giải thích bên cạnh.

## 6. Ví dụ cảnh báo có nhiều tín hiệu tương đương

Một cảnh báo có thể dùng màu hoặc icon để hỗ trợ thị giác, nhưng nội dung chính vẫn cần tự giải thích:

~~~json
{
  "text": "[Nghiêm trọng] payment-api đang có tỷ lệ lỗi 18%, vượt ngưỡng 5%. Trạng thái: Đang điều tra. Sự cố INC-4821. Mở hồ sơ sự cố để xem chi tiết.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment API: tỷ lệ lỗi tăng"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Mức độ:* Nghiêm trọng\n*Trạng thái:* Đang điều tra\n*Tỷ lệ lỗi:* 18%\n*Ngưỡng cảnh báo:* 5%\n*Mã sự cố:* INC-4821"
      }
    },
    {
      "type": "image",
      "image_url": "https://assets.example.com/alerts/payment-error-rate.png",
      "alt_text": "Tỷ lệ lỗi payment-api tăng lên 18%, cao hơn ngưỡng cảnh báo 5%."
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Mở sự cố INC-4821"
          },
          "url": "https://status.example.com/incidents/INC-4821",
          "accessibility_label": "Mở hồ sơ sự cố INC-4821 trong hệ thống quản lý sự cố"
        }
      ]
    }
  ]
}
~~~

Trong ví dụ, text cấp message nêu mức độ, tác động, trạng thái và mã sự cố. Section lặp lại thông tin theo bố cục dễ quét. Alt text diễn đạt xu hướng của biểu đồ. Nhãn button mô tả hành động và sự cố cụ thể. Nếu bỏ màu hoặc icon, message vẫn giữ nguyên ý nghĩa.

URL trong ví dụ là địa chỉ minh họa. Hãy tạo liên kết theo hệ thống nội bộ và kiểm tra người nhận có quyền mở trang đích.

## 7. Viết nhãn button rõ ràng

Button cần có nhãn thể hiện hành động cụ thể. Những nhãn như **Xem**, **Mở**, **OK** hoặc **Click here** thường thiếu ngữ cảnh nếu xuất hiện riêng lẻ trong danh sách điều khiển.

Ưu tiên:

- “Mở sự cố INC-4821”
- “Xem dashboard thanh toán”
- “Mở yêu cầu hỗ trợ SUP-204”
- “Xác nhận đã tiếp nhận cảnh báo”

Block Kit button hỗ trợ **accessibility_label** để cung cấp nhãn cho công nghệ hỗ trợ. Dùng trường này khi nhãn trực quan quá ngắn hoặc cần thêm ngữ cảnh. Nhãn hỗ trợ nên nhất quán với hành động thực tế của button, không hứa một kết quả mà thao tác không thực hiện.

Không dùng màu button làm hướng dẫn duy nhất. Nếu button thực hiện hành động phá hủy hoặc có tác động lớn, ghi rõ hành động trong nhãn và cung cấp bước xác nhận phù hợp ở quy trình nghiệp vụ.

## 8. Sắp xếp nội dung theo thứ tự dễ hiểu

Một message dễ đọc nên có thứ tự thông tin ổn định:

1. Tiêu đề mô tả sự kiện.
2. Mức độ và trạng thái bằng chữ.
3. Dịch vụ, môi trường, thời điểm và tác động.
4. Mã sự kiện hoặc correlation ID.
5. Hành động tiếp theo và liên kết.
6. Hình ảnh hoặc chi tiết bổ sung nếu thực sự cần.

Không đặt dữ liệu quan trọng chỉ trong hình ảnh ở cuối message. Không lặp lại cùng một đoạn văn ở quá nhiều block khiến screen reader đọc dài và người dùng phải nghe nội dung trùng lặp. Trường text cấp message cần là bản tóm tắt đủ nghĩa; các block nên bổ sung bố cục hoặc chi tiết cần thiết.

Giữ heading ngắn, dùng nhãn nhất quán và tránh viết hoa toàn bộ đoạn dài. Nếu message có nhiều nhóm thông tin, dùng section và context hợp lý thay vì gom mọi thứ vào một khối mrkdwn duy nhất.

## 9. Bảng và biểu đồ cần có cách đọc thay thế

Khi gửi kết quả có nhiều giá trị, đừng chỉ gửi ảnh chụp dashboard hoặc biểu đồ. Hãy bổ sung câu tóm tắt có số liệu và đơn vị.

Ví dụ:

~~~text
Tỷ lệ lỗi thanh toán trong 5 phút:
- 10:40: 1%
- 10:41: 3%
- 10:42: 8%
- 10:43: 18%
Ngưỡng cảnh báo: 5%
Kết luận: tỷ lệ lỗi vượt ngưỡng từ 10:42 và tiếp tục tăng.
~~~

Nếu có nhiều chuỗi dữ liệu, đặt tên chuỗi và đơn vị trong phần mô tả. Không chỉ nói “đường màu đỏ” hoặc “cột màu xanh”. Khi dùng hình ảnh biểu đồ, alt text tóm tắt kết quả quan trọng và message cung cấp liên kết tới dữ liệu chi tiết.

Với bảng dài, cân nhắc tóm tắt các hàng quan trọng và liên kết tới báo cáo đầy đủ. Nếu dùng fields trong Block Kit, mỗi field nên có nhãn và giá trị rõ ràng, tránh dựa vào vị trí trái/phải hoặc màu để người đọc hiểu quan hệ.

## 10. Thiết kế nội dung tiếng Việt dễ đọc

Với thông báo tiếng Việt, ưu tiên câu ngắn, chủ ngữ rõ và thuật ngữ nhất quán. Một số quy tắc hữu ích:

- Dùng “Mức độ”, “Trạng thái”, “Dịch vụ”, “Môi trường” làm nhãn nhất quán.
- Viết “Đang xử lý” thay cho chỉ dùng icon quay.
- Viết “Đã hoàn tất” thay cho chỉ dùng dấu kiểm.
- Viết đơn vị cùng giá trị, ví dụ “18% trong 5 phút”.
- Giải thích chữ viết tắt ở lần xuất hiện đầu nếu người nhận không quen.
- Đặt mã sự cố ở vị trí dễ tìm và giữ nguyên mã để đối chiếu.
- Tránh câu dài chứa nhiều mệnh đề hoặc viết tắt nội bộ không phổ biến.

Nếu người nhận gồm nhiều nhóm hoặc nhiều vai trò, đừng giả định họ biết tên viết tắt của mọi dịch vụ. Thêm một mô tả ngắn khi cần, ví dụ “payment-api (dịch vụ xử lý thanh toán)”.

## 11. Kiểm tra khả năng tiếp cận trước khi phát hành

Kiểm thử message bằng cả cách nhìn và cách nghe:

1. Đọc riêng trường text cấp message: người nhận có hiểu sự kiện và hành động cần làm không?
2. Kiểm tra alt text của mỗi image block: nó có mô tả thông tin thực sự quan trọng trong ảnh không?
3. Đọc các button như một danh sách độc lập: mỗi nhãn có nêu hành động và đối tượng rõ ràng không?
4. Tạm bỏ màu và icon: mức độ, trạng thái và kết quả có còn hiểu được không?
5. Kiểm tra message ở màn hình nhỏ: tiêu đề và đoạn văn có dễ quét không?
6. Dùng screen reader trong Slack client để xác nhận nội dung được đọc theo thứ tự và không mất ý chính.
7. Kiểm tra liên kết: nhãn có mô tả đích đến và người nhận có quyền truy cập không?
8. Kiểm tra nội dung tiếng Việt, dấu câu, emoji và tên riêng không bị đọc hoặc hiển thị khó hiểu.
9. Kiểm tra dữ liệu đầu vào không làm hỏng cú pháp mrkdwn.
10. Xác nhận thông tin quan trọng không chỉ xuất hiện trong ảnh, màu, icon hoặc vị trí của block.

Không chỉ kiểm thử JSON hợp lệ. Một payload hợp lệ về cấu trúc vẫn có thể khó hiểu với người dùng screen reader hoặc người không phân biệt được màu.

## 12. Lỗi thiết kế thường gặp

| Thiết kế chưa tốt | Vấn đề | Cách cải thiện |
|---|---|---|
| Text cấp message chỉ ghi “Có cảnh báo mới” | Thiếu ngữ cảnh cho notification và screen reader | Tóm tắt dịch vụ, mức độ, tác động và mã sự kiện |
| Image block không có mô tả hữu ích | Người không xem được ảnh mất thông tin | Viết alt text mô tả kết quả hoặc ý nghĩa |
| Chỉ dùng màu đỏ/xanh để báo lỗi/thành công | Không truyền đạt được trạng thái nếu thiếu nhận biết màu | Thêm nhãn trạng thái bằng chữ |
| Button chỉ ghi “Xem” | Không rõ sẽ mở nội dung nào | Dùng nhãn như “Mở sự cố INC-4821” |
| Biểu đồ chỉ có đường màu | Khó phân biệt chuỗi dữ liệu | Thêm tên chuỗi, đơn vị, giá trị và tóm tắt |
| Mọi nội dung đều đặt trong một block mrkdwn dài | Khó quét và khó đọc theo thứ tự | Chia thành header, section và context |
| Alt text lặp lại nguyên tiêu đề mà không mô tả ảnh | Không bổ sung thông tin | Mô tả xu hướng hoặc chi tiết chỉ có trong ảnh |
| Dùng username/icon để biểu thị mức độ duy nhất | Người dùng không có cách đọc thay thế | Viết mức độ bằng chữ trong message |

## 13. Checklist Block Kit dễ tiếp cận

- [ ] Trường text cấp message tóm tắt đầy đủ sự kiện, mức độ, tác động và hành động.
- [ ] Mỗi image block có alt text mô tả đúng nội dung hoặc ý nghĩa của ảnh.
- [ ] Nội dung quan trọng không chỉ nằm trong hình ảnh.
- [ ] Trạng thái và mức độ luôn có nhãn văn bản, không chỉ dựa vào màu hoặc emoji.
- [ ] Button có nhãn mô tả hành động và đối tượng cụ thể.
- [ ] Dùng accessibility_label khi cần thêm ngữ cảnh cho screen reader.
- [ ] Ưu tiên plain_text cho tiêu đề và nhãn; dùng mrkdwn có kiểm soát.
- [ ] Biểu đồ có tên chuỗi, đơn vị và phần tóm tắt số liệu.
- [ ] Thứ tự block ổn định và không lặp nội dung không cần thiết.
- [ ] Đã thử đọc bằng screen reader và xem ở màn hình nhỏ.

Block Kit tốt giúp người nhìn nhanh chóng nhận ra thông tin, đồng thời vẫn truyền đạt đầy đủ ý nghĩa qua văn bản và công nghệ hỗ trợ. Hãy viết nội dung cốt lõi bằng chữ trước, dùng alt text cho hình ảnh, đặt nhãn rõ cho điều khiển và chỉ dùng màu như một tín hiệu bổ trợ.
