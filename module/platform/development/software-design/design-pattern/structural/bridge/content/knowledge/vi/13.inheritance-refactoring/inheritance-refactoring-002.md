# Lập danh sách lớp tổ hợp và tìm mã triển khai bị lặp

Trước khi refactor một hệ thống kế thừa sang Bridge, hãy kiểm kê các lớp hiện có và xác định hai chiều biến thể đang bị gộp vào cùng một hệ phân cấp. Mục tiêu của bước này là nhìn thấy đầy đủ các tổ hợp, hiểu lớp nào đại diện cho biến thể nghiệp vụ nào, và tìm phần mã thực thi bị lặp giữa những lớp chỉ khác nhau ở một chiều.

Đừng bắt đầu bằng việc đổi tên lớp hoặc tạo interface ngay. Nếu chưa biết hai trục thay đổi nằm ở đâu, ta có thể tách nhầm trách nhiệm, giữ nguyên sự phụ thuộc chéo hoặc tạo ra một abstraction quá tổng quát. Một danh sách lớp có cấu trúc và một bảng so sánh hành vi sẽ cung cấp bằng chứng cụ thể để quyết định có nên dùng Bridge hay không.

## 1. Tìm hai trục biến thể trong tên lớp và yêu cầu thay đổi

Hãy bắt đầu từ các lớp cụ thể đang tồn tại. Tên lớp thường chứa nhiều hơn một thuộc tính biến thể. Ví dụ trong hệ thống thông báo:

- `EmailUrgentNotification`
- `SmsUrgentNotification`
- `PushUrgentNotification`
- `EmailReminderNotification`
- `SmsReminderNotification`
- `PushReminderNotification`
- `EmailDigestNotification`
- `SmsDigestNotification`
- `PushDigestNotification`

Những tên này có thể được phân tích thành hai trục:

1. **Loại thông báo:** thông báo khẩn, nhắc việc, bản tổng hợp.
2. **Kênh gửi:** email, SMS, push notification.

Nếu loại thông báo có thể thay đổi mà không phải đổi kênh gửi, và kênh gửi có thể thay đổi mà không phải đổi quy tắc của từng loại thông báo, đây là hai chiều ứng viên cho Bridge.

Hãy xác minh bằng yêu cầu thực tế, không chỉ dựa vào tên. Hỏi nhóm nghiệp vụ xem loại thông báo nào được bổ sung độc lập; hỏi nhóm tích hợp xem kênh nào có thể thay thế hoặc thêm mới riêng. Hai trục phải phản ánh những lý do thay đổi thực sự khác nhau.

## 2. Lập ma trận các lớp tổ hợp

Đặt một trục ở hàng và trục còn lại ở cột. Mỗi ô là một tổ hợp đang tồn tại hoặc một tổ hợp có khả năng được yêu cầu:

| Loại thông báo / Kênh gửi | Email | SMS | Push |
|---|---|---|---|
| Khẩn | `EmailUrgentNotification` | `SmsUrgentNotification` | `PushUrgentNotification` |
| Nhắc việc | `EmailReminderNotification` | `SmsReminderNotification` | `PushReminderNotification` |
| Tổng hợp | `EmailDigestNotification` | `SmsDigestNotification` | `PushDigestNotification` |

Ma trận giúp phát hiện ba điều:

- Những tổ hợp nào đã được cài đặt thành lớp riêng.
- Những ô nào đang thiếu nhưng có thể trở thành yêu cầu mới.
- Việc thêm một giá trị ở một trục có buộc phải tạo thêm lớp ở trục kia không.

Với (m) loại abstraction và (n) implementation, số tổ hợp tối đa là:

\[
N = m \times n
\]

Trong ví dụ có ba loại thông báo và ba kênh gửi, có thể xuất hiện chín lớp kết hợp. Nếu thêm một loại thông báo, cần xem xét thêm tối đa ba lớp; nếu thêm một kênh, cũng cần xem xét thêm tối đa ba lớp. Khi hai trục tiếp tục tăng, số lớp kết hợp tăng theo tích của chúng.

Không phải mọi ô đều bắt buộc phải tồn tại. Một số loại thông báo có thể không phù hợp với SMS hoặc một kênh có giới hạn kỹ thuật. Hãy đánh dấu rõ ô nào hợp lệ, không hợp lệ và chưa được hỗ trợ. Không dùng công thức tích số để khẳng định có vấn đề nếu miền nghiệp vụ chỉ cho phép một vài tổ hợp cố định.

## 3. Ghi rõ lý do tồn tại của từng lớp

Sau khi lập ma trận, tạo danh sách lớp với các cột giúp phân loại trách nhiệm:

| Lớp hiện tại | Biến thể nghiệp vụ | Biến thể thực thi | Lý do lớp tồn tại |
|---|---|---|---|
| `EmailUrgentNotification` | Khẩn | Email | Nội dung khẩn và cách gửi email |
| `SmsUrgentNotification` | Khẩn | SMS | Nội dung khẩn và cách gửi SMS |
| `PushUrgentNotification` | Khẩn | Push | Nội dung khẩn và cách gửi push |
| `EmailReminderNotification` | Nhắc việc | Email | Quy tắc nhắc việc và cách gửi email |
| `SmsReminderNotification` | Nhắc việc | SMS | Quy tắc nhắc việc và cách gửi SMS |
| `PushReminderNotification` | Nhắc việc | Push | Quy tắc nhắc việc và cách gửi push |

Nếu một lớp chứa cả quy tắc của loại thông báo và chi tiết của kênh gửi, ghi nhận cả hai. Nếu một lớp chỉ chuyển tiếp tới lớp khác mà không thêm dữ liệu hay hành vi, đánh dấu là lớp trung gian hoặc lớp không có trách nhiệm riêng. Thông tin này giúp xác định lớp nào có thể trở thành refined abstraction và lớp nào có thể trở thành concrete implementor.

Một câu hỏi hữu ích cho từng lớp là: “Nếu chỉ thay kênh gửi, phần nào của lớp vẫn giữ nguyên?” Phần giữ nguyên có thể thuộc abstraction. Câu hỏi ngược lại là: “Nếu chỉ thay loại thông báo, phần nào của lớp vẫn giữ nguyên?” Phần đó có thể thuộc implementation. Câu trả lời cần dựa trên mã và quy tắc nghiệp vụ, không chỉ dựa trên trực giác.

## 4. Tìm mã triển khai bị lặp giữa các tổ hợp

Mở các lớp cùng hàng và so sánh chúng. Ví dụ, ba lớp thông báo khẩn có thể chứa logic tương tự:

```java
final class EmailUrgentNotification {
    void deliver(String recipient, String message) {
        String subject = "KHẨN CẤP";
        String body = "[URGENT] " + message;
        // Tạo email client, kết nối SMTP và gửi email.
        System.out.println("Email tới " + recipient + ": " + subject + body);
    }
}

final class SmsUrgentNotification {
    void deliver(String recipient, String message) {
        String body = "[URGENT] " + message;
        // Tạo SMS client, kết nối gateway và gửi SMS.
        System.out.println("SMS tới " + recipient + ": " + body);
    }
}

final class PushUrgentNotification {
    void deliver(String recipient, String message) {
        String title = "KHẨN CẤP";
        String body = "[URGENT] " + message;
        // Tạo push client, kết nối dịch vụ và gửi push notification.
        System.out.println("Push tới " + recipient + ": " + title + body);
    }
}
```

Các lớp này cùng chứa quy tắc đánh dấu thông báo khẩn, nhưng mỗi lớp còn phải tự thực hiện việc kết nối và gửi qua một kênh. Khi so sánh mã, hãy phân biệt:

- **Mã nghiệp vụ bị lặp:** tiền tố `[URGENT]`, tiêu đề, chính sách ưu tiên, cách xác định nội dung và người nhận. Đây có thể là trách nhiệm của abstraction hoặc một đối tượng nghiệp vụ dùng chung.
- **Mã thực thi đặc thù:** tạo email client, gọi SMS gateway, tạo push request, xử lý phản hồi riêng của nhà cung cấp. Đây là ứng viên cho các concrete implementor.
- **Mã điều phối bị lặp:** kiểm tra dữ liệu chung, ghi log nghiệp vụ, tạo idempotency key hoặc xử lý trạng thái gửi. Cần xác định chủ sở hữu theo ý nghĩa của thao tác trước khi tách.

Mã giống nhau về hình thức chưa chắc thuộc cùng một trách nhiệm. Ví dụ, ba lớp đều có `try/catch`, nhưng một lớp bắt lỗi SMTP, lớp khác bắt lỗi gateway SMS. Không nên gom chúng vào một phương thức chung chỉ vì cú pháp giống nhau. Ngược lại, nếu ba lớp đều sao chép quy tắc chuẩn hóa địa chỉ người nhận, đó có thể là mã dùng chung độc lập với kênh.

## 5. So sánh theo hàng và theo cột

Một cách có hệ thống để tìm duplication là thực hiện hai lượt so sánh:

**So sánh theo hàng — giữ nguyên loại abstraction, đổi implementation.**

Ví dụ, so sánh `EmailUrgentNotification`, `SmsUrgentNotification` và `PushUrgentNotification`. Phần nào giống nhau vì cả ba đều là thông báo khẩn? Phần nào thay đổi vì cách gửi khác nhau? Những đoạn mã chỉ khác nhau ở API của kênh có thể chuyển sang implementor.

**So sánh theo cột — giữ nguyên implementation, đổi abstraction.**

Ví dụ, so sánh `EmailUrgentNotification`, `EmailReminderNotification` và `EmailDigestNotification`. Phần nào lặp lại vì đều dùng email? Phần nào khác nhau do nội dung và chính sách thông báo? Mã kết nối SMTP, cấu hình client hoặc xử lý phản hồi email có thể thuộc `EmailChannel`.

Bảng kiểm kê hành vi có thể giúp ghi lại kết quả:

| Hành vi hoặc dữ liệu | Theo hàng | Theo cột | Ứng viên trách nhiệm |
|---|---|---|---|
| Tiêu đề và nội dung khẩn | Giống nhau ở các kênh | Khác loại thông báo | Abstraction khẩn |
| Lịch và nội dung nhắc việc | Giống nhau ở các kênh | Khác loại thông báo | Abstraction nhắc việc |
| Cấu hình SMTP và gửi email | Khác theo kênh | Giống nhau ở các loại thông báo | Email implementor |
| Gọi SMS gateway | Khác theo kênh | Giống nhau ở các loại thông báo | SMS implementor |
| Gọi push provider | Khác theo kênh | Giống nhau ở các loại thông báo | Push implementor |

Nếu một đoạn mã xuất hiện ở cả hai chiều hoặc phụ thuộc vào cả hai, đừng vội đặt nó vào một phía. Có thể đó là một dịch vụ cộng tác riêng, một quy tắc điều phối của abstraction hoặc một phần dữ liệu cần được truyền qua hợp đồng implementor.

## 6. Dùng dấu hiệu cụ thể để đánh giá mức độ lặp

Không cần một công cụ đo độ trùng lặp phức tạp để bắt đầu. Có thể tìm kiếm bằng tên phương thức, chuỗi log, lời gọi API và các khối mã có cấu trúc giống nhau. Một số dấu hiệu thường gặp:

- Nhiều lớp có cùng thuật toán nhưng khác tên lớp hoặc một vài hằng số.
- Một phương thức được sao chép rồi chỉ thay API của nhà cung cấp.
- Cùng một sửa lỗi phải áp dụng vào nhiều lớp kết hợp.
- Thêm một kênh mới buộc sao chép quy tắc nội dung của mọi loại thông báo.
- Thêm một loại thông báo mới buộc sao chép logic kết nối và gửi của từng kênh.
- Các lớp có nhiều điều kiện kiểm tra kiểu khác nhau để chọn nhánh thực thi.

Hãy ghi lại số vị trí lặp, số lớp phải sửa khi thêm một biến thể và những lỗi từng xuất hiện do cập nhật thiếu một tổ hợp. Các con số này là bằng chứng cho chi phí bảo trì. Không nên chỉ đếm số dòng giống nhau: một đoạn mã dài có thể là thuật toán chung thật sự, còn một đoạn ngắn có thể chứa quy tắc nghiệp vụ rất khác nhau.

## 7. Nhận diện khi lớp tổ hợp chưa phải vấn đề

Một ma trận có nhiều ô không tự động có nghĩa là cần Bridge. Hãy xem xét các trường hợp:

| Quan sát | Diễn giải |
|---|---|
| Hai trục có thể thay đổi độc lập và mỗi lần thêm biến thể phải sửa nhiều lớp ở trục kia | Dấu hiệu mạnh để cân nhắc Bridge |
| Các lớp tổ hợp có mã thực thi hoặc quy tắc bị lặp đáng kể | Có chi phí bảo trì thực tế cần xử lý |
| Một số tổ hợp không hợp lệ theo nghiệp vụ và luôn cố định | Có thể giữ mô hình đơn giản với các lớp hoặc factory hiện tại |
| Chỉ có một trục biến thể, trục kia không có khả năng thay đổi | Kế thừa hoặc interface đơn giản có thể đủ |
| Các lớp chỉ khác cấu hình nhỏ, không có hành vi riêng | Có thể dùng tham số hoặc cấu hình thay vì tạo thêm hệ phân cấp |
| Các tổ hợp rất ít, ổn định và dễ hiểu | Chi phí Bridge có thể cao hơn lợi ích |

Hãy xem cả tần suất thay đổi. Nếu kênh gửi hiếm khi thay đổi và luôn đi cùng một loại thông báo, nhưng sản phẩm thường bổ sung loại thông báo mới, có thể chỉ cần tách phần gửi thành một interface đơn giản. Bridge có giá trị rõ hơn khi cả hai phía đều có nhiều biến thể và lý do phát triển riêng.

## 8. Từ danh sách lớp tới bản đồ trách nhiệm dự kiến

Sau khi so sánh ma trận, hãy thử viết một bản đồ trách nhiệm dự kiến mà chưa cần sửa mã:

| Thành phần dự kiến | Nội dung cần chứa |
|---|---|
| `Notification` (Abstraction) | Giữ kênh gửi qua interface; điều phối thao tác gửi và các quy tắc chung |
| `UrgentNotification`, `ReminderNotification`, `DigestNotification` (Refined Abstraction) | Dữ liệu, tiêu đề, nội dung và chính sách riêng của từng loại thông báo |
| `MessageChannel` (Implementor) | Hợp đồng gửi dữ liệu đã được abstraction chuẩn bị |
| `EmailChannel`, `SmsChannel`, `PushChannel` (Concrete Implementor) | Kết nối, chuyển đổi request và gọi API riêng của từng kênh |

Đây mới là bản đồ giả thuyết. Trước khi refactor, kiểm tra xem các thao tác của `MessageChannel` có thể dùng chung cho mọi loại thông báo hay không. Ví dụ, hợp đồng `send(recipient, subject, body)` có thể đủ cho email và push nhưng SMS có thể không có tiêu đề. Có thể dùng một `MessageRequest` trung lập với trường tùy chọn được định nghĩa rõ, hoặc tách capability nếu các kênh thực sự có khả năng khác nhau. Không nên ép các implementor nhận dữ liệu không thể sử dụng.

Một hợp đồng tốt phải diễn đạt được nhu cầu của abstraction và có ý nghĩa với mọi concrete implementor. Nếu mỗi kênh phải kiểm tra loại thông báo rồi bỏ qua phần lớn dữ liệu, có thể abstraction đang truyền sai mức khái quát hoặc hai trục chưa được phân tách đúng.

## 9. Mẫu ghi nhận kiểm kê trước refactor

Khi làm trên một hệ thống thật, hãy lưu kết quả kiểm kê bằng bảng ngắn sau. Mỗi dòng đại diện cho một lớp hiện tại:

| Tên lớp | Trục abstraction | Trục implementation | Hành vi riêng | Mã lặp / lớp liên quan | Quyết định tiếp theo |
|---|---|---|---|---|---|
| `EmailUrgentNotification` | Khẩn | Email | Tiêu đề khẩn | Gửi email lặp với các lớp email khác | Xem xét tách `UrgentNotification` và `EmailChannel` |
| `SmsUrgentNotification` | Khẩn | SMS | Định dạng SMS | Quy tắc khẩn lặp với các lớp khẩn khác | Xem xét tách `UrgentNotification` và `SmsChannel` |
| `EmailReminderNotification` | Nhắc việc | Email | Lịch nhắc | Gửi email lặp với lớp email khác | Xem xét dùng chung `EmailChannel` |

Ở cột “Quyết định tiếp theo”, hãy ghi rõ cần kiểm tra hợp đồng nào hoặc cần xác minh quy tắc nghiệp vụ nào. Tránh ghi chung chung “refactor sang Bridge” khi chưa xác định được phần trách nhiệm sẽ chuyển đi đâu.

## 10. Quy trình kiểm kê thực tế

Có thể thực hiện theo trình tự sau:

1. Tìm các lớp cụ thể trong cùng hệ phân cấp và ghi lại tên, lớp cha, interface mà chúng hiện thực.
2. Tách các thành tố lặp lại trong tên lớp thành những chiều biến thể ứng viên.
3. Xác minh từng chiều bằng yêu cầu thay đổi và người chịu trách nhiệm phát triển.
4. Vẽ ma trận tổ hợp; đánh dấu ô tồn tại, ô hợp lệ nhưng chưa có và ô không hợp lệ.
5. So sánh mã theo hàng để tìm phần khác nhau do implementation.
6. So sánh mã theo cột để tìm phần khác nhau do abstraction.
7. Ghi lại hành vi, dữ liệu, lời gọi API và lỗi thường bị sao chép; phân biệt mã giống cú pháp với mã cùng trách nhiệm.
8. Đánh giá chi phí thay đổi và quyết định liệu Bridge có giải quyết một vấn đề đang tồn tại hay không.
9. Phác thảo abstraction, refined abstraction, implementor và concrete implementor trước khi bắt đầu chỉnh sửa mã.

Kết quả của bước kiểm kê là một ma trận lớp tổ hợp, một danh sách các điểm lặp và một bản đồ trách nhiệm dự kiến. Khi những tài liệu này cho thấy hai chiều thay đổi độc lập và mã của chúng đang bị gộp hoặc sao chép qua nhiều lớp, ta có cơ sở rõ ràng để refactor sang Bridge. Nếu chưa tìm thấy hai trục độc lập hoặc chi phí lặp còn thấp, hãy giữ thiết kế hiện tại và đánh giá lại khi yêu cầu thay đổi.
