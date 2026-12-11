# Chọn phương án đơn giản hơn khi chưa có hai chiều thay đổi đáng kể

Bridge giải quyết một vấn đề cụ thể: abstraction và implementation có hai chiều biến thể cần phát triển độc lập. Nếu hệ thống hiện chỉ có một chiều thay đổi đáng kể, hoặc các tổ hợp chỉ tồn tại trên lý thuyết, việc tạo hai hệ phân cấp và một lớp kết nối có thể làm thiết kế khó hiểu hơn lợi ích mà nó mang lại.

Hãy bắt đầu từ yêu cầu đang có. Nếu một lớp thực hiện một nhiệm vụ ổn định, một interface đơn giản đã đủ thay thế backend, hoặc một thuật toán có thể được truyền vào khi cần, hãy dùng cấu trúc đó. Chỉ chuyển sang Bridge khi có bằng chứng rằng hai trục thay đổi độc lập và việc ghép chúng đang tạo ra chi phí bảo trì thực tế.

## 1. Bridge có chi phí cấu trúc

Bridge thường bổ sung một số thành phần:

- Abstraction giữ tham chiếu tới implementor.
- Một hoặc nhiều refined abstraction mở rộng hành vi nghiệp vụ.
- Interface hoặc lớp trừu tượng implementor.
- Một hoặc nhiều concrete implementor.
- Cơ chế tạo và ghép hai phía, thường ở constructor, factory hoặc composition root.

Các thành phần này tạo ra một ranh giới hữu ích khi hai chiều thật sự cần độc lập. Nhưng mỗi ranh giới cũng cần tên gọi, hợp đồng, tài liệu, kiểm thử và cách debug. Người đọc phải lần theo lời gọi qua abstraction rồi sang implementor; người bảo trì phải hiểu phần nào thuộc mỗi phía.

Nếu ứng dụng chỉ có một loại báo cáo và một định dạng PDF cố định, tạo Report, PdfRenderer và các lớp cơ sở chỉ để thể hiện Bridge sẽ thêm gián tiếp mà không giải quyết vấn đề nào đang tồn tại. Một lớp ReportExporter đơn giản có thể dễ đọc và dễ sửa hơn.

## 2. Xác định xem có thật sự tồn tại hai trục thay đổi

Trước khi chọn Bridge, hãy ghi tên hai chiều ứng viên và các yêu cầu thay đổi cụ thể. Ví dụ:

| Câu hỏi | Dấu hiệu có hai trục độc lập |
|---|---|
| Phía abstraction có những biến thể nào? | Có nhiều loại nghiệp vụ với dữ liệu hoặc quy tắc riêng |
| Phía implementation có những biến thể nào? | Có nhiều backend hoặc cách thực hiện với hành vi kỹ thuật khác nhau |
| Có cần ghép các biến thể theo nhiều cách không? | Mỗi loại abstraction có thể dùng nhiều implementor phù hợp |
| Hai phía có thể thay đổi riêng không? | Thêm loại nghiệp vụ không cần sửa backend; thêm backend không cần sửa quy tắc nghiệp vụ |
| Có chi phí thực tế do ghép cứng không? | Nhiều lớp kết hợp, mã lặp, nhánh điều kiện hoặc thay đổi lan rộng |

Không tính một trục là độc lập chỉ vì có thể tưởng tượng ra một biến thể trong tương lai. Cần có ít nhất một yêu cầu, roadmap hoặc áp lực bảo trì có căn cứ. Nếu hiện tại chỉ có một loại abstraction nhưng nhiều backend, có thể chỉ cần một interface dependency. Nếu chỉ có một backend nhưng nhiều loại abstraction, có thể chỉ cần một lớp cơ sở hoặc một interface nghiệp vụ.

## 3. Ví dụ: một định dạng xuất duy nhất

Giả sử ứng dụng cần xuất hóa đơn thành một định dạng văn bản cố định. Chưa có yêu cầu xuất HTML, CSV hoặc định dạng khác; cũng chưa có loại tài liệu thứ hai. Một triển khai trực tiếp có thể đủ:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

final class Invoice {
    private final String number;
    private final String customer;
    private final long total;

    Invoice(String number, String customer, long total) {
        this.number = number;
        this.customer = customer;
        this.total = total;
    }

    String number() {
        return number;
    }

    String customer() {
        return customer;
    }

    long total() {
        return total;
    }
}

final class InvoiceExporter {
    public void export(Invoice invoice, Path destination) throws IOException {
        String content = "Invoice: " + invoice.number()
                + "\nCustomer: " + invoice.customer()
                + "\nTotal: " + invoice.total();

        // Ghi biểu diễn văn bản của hóa đơn vào đích đã chọn.
        Files.writeString(destination, content);
    }
}
~~~

Lớp InvoiceExporter có một trách nhiệm dễ hiểu: xuất một hóa đơn theo định dạng hiện được yêu cầu. Không cần tạo một hệ phân cấp Report, một interface Renderer và một concrete renderer duy nhất chỉ để có thể gọi là Bridge.

Nếu sau này xuất hiện yêu cầu lưu hóa đơn ở một nơi khác, có thể tách thao tác lưu trữ thành interface nhỏ. Nếu có thêm loại báo cáo và nhiều định dạng độc lập, lúc đó mới đánh giá lại cấu trúc. Thiết kế hiện tại không cần mang trước mọi điểm mở rộng chưa có bằng chứng.

## 4. Khi chỉ có một chiều thay đổi, chọn cấu trúc tương ứng

Một chiều thay đổi có thể được xử lý bằng các cấu trúc đơn giản hơn:

| Tình huống hiện tại | Phương án đơn giản có thể đủ | Khi nào cần xem xét Bridge |
|---|---|---|
| Một loại nghiệp vụ, một backend cố định | Một lớp cụ thể | Khi xuất hiện thêm loại abstraction độc lập và nhiều backend |
| Một loại nghiệp vụ, nhiều thuật toán hoặc backend thay thế | Interface và composition; có thể dùng Strategy nếu lựa chọn thuật toán là trọng tâm | Khi phía abstraction cũng hình thành nhiều biến thể cần phát triển riêng |
| Nhiều loại nghiệp vụ, một cách thực hiện cố định | Một abstraction chung, kế thừa hoặc các lớp nghiệp vụ độc lập | Khi cách thực hiện cũng có nhiều biến thể độc lập |
| Nhiều loại nghiệp vụ, nhiều cách thực hiện và cần ghép linh hoạt | Bridge | Đây là trường hợp Bridge có lợi ích rõ |
| Nhiều lớp chỉ khác một vài giá trị cấu hình | Tham số, enum hoặc cấu hình | Khi khác biệt trở thành hành vi độc lập cần thay thế |

Interface và composition không tự động đồng nghĩa với Bridge. Chúng là công cụ thiết kế tổng quát. Bridge có cấu trúc rõ hơn khi có cả abstraction hierarchy và implementor hierarchy, hai phía được nối qua composition.

## 5. Một backend có thể thay thế: interface nhỏ là đủ

Giả sử ứng dụng có một loại thông báo duy nhất, nhưng cần gửi qua email hoặc SMS. Nếu phần nghiệp vụ chỉ có một kiểu thông báo và không cần các refined abstraction, có thể định nghĩa một interface cho khả năng gửi:

~~~java
interface MessageSender {
    void send(String recipient, String message);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("Send email to " + recipient + ": " + message);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("Send SMS to " + recipient + ": " + message);
    }
}

final class NotificationService {
    private final MessageSender sender;

    NotificationService(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    public void notify(String recipient, String message) {
        sender.send(recipient, message);
    }
}
~~~

Ở đây chỉ có một abstraction là NotificationService. Interface MessageSender giúp thay thế cách gửi và kiểm thử dễ dàng. Nếu loại thông báo chưa có các biến thể độc lập, thêm UrgentNotification, ReminderNotification, DigestNotification cùng một cây lớp riêng có thể là quá sớm.

Nếu sau này xuất hiện nhiều loại thông báo có quy tắc khác nhau, đồng thời email, SMS, push và các kênh khác cũng cần phát triển độc lập, có thể nâng cấu trúc thành Bridge: các refined abstraction giữ quy tắc nội dung, còn MessageSender trở thành implementor được ghép qua composition.

## 6. Đừng tạo Bridge chỉ để tránh một lần sửa interface

Một lý do thường được nêu để thêm abstraction là muốn tránh sửa interface khi có thêm chức năng. Nhưng mỗi interface cần đại diện cho một hợp đồng có ý nghĩa, không phải chỉ là lớp bọc cho một lớp cụ thể.

Ví dụ, nếu ứng dụng chỉ có PdfExporter và chưa có nhu cầu thay thế hoặc kiểm thử qua hợp đồng, việc tạo:

~~~java
interface Exporter {
    void export(Invoice invoice);
}

final class PdfExporter implements Exporter {
    // ...
}
~~~

có thể hữu ích nếu interface là ranh giới kiến trúc, được inject hoặc được dùng bởi nhiều thành phần. Nếu chỉ có một caller và một implementation ổn định, nó cũng có thể là một lớp trừu tượng chưa cần thiết. Quyết định phụ thuộc vào ranh giới module, kiểm thử và kế hoạch thay đổi thực tế.

Tương tự, không cần tạo hai hệ phân cấp Bridge nếu chỉ có một phía cần thay thế. Một interface duy nhất thường thể hiện đúng mức độ biến thể hiện tại.

## 7. Đánh đổi giữa số lớp và độ phức tạp vận hành

Khi hai trục thật sự phát triển, Bridge có thể giảm số lớp kết hợp. Nếu có m loại abstraction và n implementor, kế thừa kết hợp có thể tạo tới \(m \times n\) lớp. Bridge thường cần khoảng m refined abstraction và n concrete implementor, cùng các lớp/hợp đồng cơ sở.

Tuy nhiên, số lớp không phải toàn bộ chi phí. Bridge còn yêu cầu:

- Thiết kế hợp đồng implementor đủ ổn định và có ý nghĩa với mọi implementation.
- Quyết định nơi tạo, cấu hình và ghép các đối tượng.
- Kiểm thử các abstraction, implementor và những cặp quan trọng.
- Xử lý các tổ hợp không tương thích nếu không phải mọi cặp đều hợp lệ.
- Theo dõi lỗi qua nhiều lớp ủy quyền.
- Quản lý vòng đời backend nếu implementor giữ tài nguyên.

Vì vậy, không nên kết luận Bridge luôn đơn giản hơn chỉ vì số lớp giảm từ tích xuống tổng. Lợi ích xuất hiện khi chi phí thay đổi độc lập lớn hơn chi phí duy trì ranh giới mới.

| Khía cạnh | Thiết kế đơn giản | Bridge |
|---|---|---|
| Số thành phần | Ít lớp và ít hợp đồng | Nhiều thành phần có vai trò rõ |
| Đọc luồng gọi | Thường trực tiếp | Có thêm bước ủy quyền |
| Thêm một biến thể | Có thể sửa lớp hiện tại hoặc thêm lớp | Thường chỉ mở rộng một phía |
| Ghép các biến thể | Có thể bị khóa trong lớp cụ thể | Có thể chọn implementor qua composition |
| Kiểm thử | Ít tầng hơn | Cần kiểm tra từng phía và các cặp cần thiết |
| Chi phí bảo trì | Thấp khi yêu cầu ổn định | Hợp lý khi hai trục thay đổi độc lập |

## 8. Hiệu năng: đo chi phí thực thay vì phỏng đoán

Bridge thêm một lời gọi phương thức qua tham chiếu implementor. Trong hầu hết ứng dụng, chi phí này rất nhỏ so với công việc thực tế như tạo PDF, gọi mạng, ghi cơ sở dữ liệu hoặc truy cập hệ thống tệp. Không nên từ chối Bridge chỉ vì lo ngại một lần dispatch gián tiếp mà chưa đo.

Ngược lại, cũng không nên thêm nhiều tầng ủy quyền trong một vòng lặp nóng chỉ vì muốn trừu tượng hóa mọi thao tác. Nếu abstraction và implementor được gọi hàng triệu lần trong một đường xử lý nhạy cảm với độ trễ, hãy benchmark luồng thực tế trước và sau thay đổi. Dùng dữ liệu đại diện, JVM đã warm-up, nhiều lần chạy và đo cả throughput lẫn latency. Tránh suy ra hiệu năng từ một microbenchmark không phản ánh cách ứng dụng chạy.

Trong các hệ thống backend, chi phí lớn thường đến từ I/O, cấp phát dữ liệu, serialization hoặc đồng bộ hóa. Hãy đo đúng nút thắt trước khi tối ưu cấu trúc.

## 9. Dấu hiệu Bridge đang được áp dụng quá sớm

Hãy xem lại thiết kế nếu có một hoặc nhiều dấu hiệu:

- Một phía chỉ có đúng một biến thể và không có kế hoạch thay đổi đáng tin cậy.
- Interface implementor chỉ được hiện thực bởi một lớp và không tạo ra ranh giới kiểm thử hoặc module hữu ích.
- Các refined abstraction không có hành vi riêng; chúng chỉ chuyển tiếp lời gọi.
- Các concrete implementor gần như giống hệt nhau, chỉ khác một hằng số hoặc cấu hình.
- Client phải tạo nhiều factory và cấu hình phức tạp cho một thao tác đơn giản.
- Hợp đồng implementor có nhiều phương thức không được một số implementation sử dụng.
- Nhóm phát triển phải giải thích cấu trúc Bridge nhiều hơn thời gian tiết kiệm được nhờ nó.
- Không có yêu cầu nào cần ghép các biến thể theo nhiều cách.

Một dấu hiệu riêng cần chú ý là các lớp con chỉ khác tên nhưng không khác dữ liệu, hành vi hay quy tắc. Khi đó, tham số hoặc cấu hình có thể diễn đạt sự khác biệt rõ hơn hệ phân cấp.

## 10. Dấu hiệu đã đến lúc tiến hóa sang Bridge

Thiết kế đơn giản không có nghĩa phải giữ nguyên mã khi yêu cầu đã thay đổi. Hãy đánh giá Bridge khi:

1. Một chiều abstraction bắt đầu có nhiều biến thể với dữ liệu hoặc quy tắc riêng.
2. Một chiều implementation cũng có nhiều backend cần thay thế hoặc mở rộng.
3. Các lớp hiện tại đang kết hợp cả hai chiều, ví dụ InvoicePdf, InvoiceHtml, AuditPdf và AuditHtml.
4. Thêm một loại nghiệp vụ buộc sao chép mã backend; thêm một backend buộc sao chép quy tắc nghiệp vụ.
5. Có nhu cầu tạo những tổ hợp mới mà không tạo lớp con cho từng cặp.
6. Hai phía có thể được mô tả bằng hợp đồng ổn định và có ý nghĩa.

Một quy tắc thực tế là dùng lịch sử thay đổi để kiểm chứng. Nếu vài lần phát hành gần đây, các thay đổi ở loại nghiệp vụ và backend luôn phải sửa cùng một nhóm lớp, đó là bằng chứng của ghép cứng. Nếu chúng luôn thay đổi riêng và không gây chi phí đáng kể, chưa cần thêm Bridge.

## 11. Lộ trình chuyển từ thiết kế đơn giản sang Bridge

Khi đã có bằng chứng, hãy refactor từng bước:

1. Liệt kê các lớp hiện tại và tách tên thành trục abstraction cùng implementation.
2. So sánh các lớp để xác định quy tắc nghiệp vụ và mã backend đang bị trộn.
3. Chọn một hợp đồng implementor thể hiện đúng thao tác nền tảng mà abstraction cần.
4. Trích xuất backend đầu tiên thành concrete implementor và giữ nguyên hành vi.
5. Đổi abstraction để nhận implementor qua constructor hoặc cơ chế injection phù hợp.
6. Tách các biến thể nghiệp vụ thành refined abstraction nếu chúng có dữ liệu hoặc hành vi riêng.
7. Ghép các đối tượng tại composition root hoặc factory.
8. Kiểm thử các tổ hợp hợp lệ, các trường hợp lỗi và các quy tắc nghiệp vụ trước/sau refactor.
9. Chỉ xóa lớp kết hợp cũ sau khi caller đã chuyển sang cấu trúc mới.

Không cần tạo toàn bộ các concrete implementor tương lai ngay trong lần refactor đầu. Hãy tách một backend đang có, xác minh hợp đồng và chuyển dần những lớp cần thiết. Bridge nên phản ánh các biến thể đã có hoặc được yêu cầu rõ ràng.

## 12. Bảng quyết định nhanh

| Câu hỏi | Nếu câu trả lời là “Có” | Nếu câu trả lời là “Không” |
|---|---|---|
| Có nhiều biến thể abstraction với hành vi riêng? | Giữ chỗ cho một abstraction hierarchy có ý nghĩa | Không tạo refined abstraction chỉ để có lớp con |
| Có nhiều implementor cần thay thế độc lập? | Xác định interface implementor | Có thể dùng implementation trực tiếp |
| Hai chiều có lý do thay đổi riêng? | Đánh giá Bridge | Chọn cấu trúc đơn giản theo trục đang biến đổi |
| Có nhiều lớp kết hợp hoặc mã lặp thực tế? | Tính lợi ích refactor | Chưa cần tách hai hệ phân cấp |
| Mọi tổ hợp có hợp lệ và có ý nghĩa? | Có thể ghép linh hoạt qua composition | Mô hình hóa capability hoặc giới hạn tổ hợp trước |
| Chi phí ranh giới mới có được bù bằng khả năng thay đổi? | Áp dụng Bridge có kiểm soát | Giữ thiết kế hiện tại |

## 13. Checklist trước khi chọn Bridge

- Có ít nhất hai chiều biến thể được yêu cầu hoặc có bằng chứng thay đổi độc lập.
- Mỗi phía có trách nhiệm và dữ liệu riêng, không chỉ là một tên lớp khác.
- Có những tổ hợp cần ghép linh hoạt giữa hai phía.
- Hợp đồng implementor có thể được định nghĩa mà không chứa chi tiết concrete của abstraction.
- Việc tách giúp loại bỏ mã lặp hoặc giảm thay đổi lan rộng có thể quan sát.
- Nhóm hiểu nơi tạo, cấu hình và quản lý vòng đời implementor.
- Chi phí kiểm thử và debug của cấu trúc mới chấp nhận được.
- Một interface đơn giản, Strategy hoặc một lớp trực tiếp không giải quyết vấn đề hiện tại tốt hơn.

Bridge là một lựa chọn để quản lý hai chiều thay đổi độc lập, không phải mục tiêu cần đạt trong mọi thiết kế. Khi yêu cầu còn đơn giản, hãy ưu tiên một lớp trực tiếp, một interface nhỏ hoặc một cấu trúc kế thừa vừa đủ. Khi hai trục biến thể xuất hiện rõ, thay đổi riêng và việc ghép cứng gây chi phí thật, hãy tách chúng bằng Bridge. Chọn đúng thời điểm giúp giữ mã dễ đọc hôm nay và vẫn có đường tiến hóa rõ ràng cho ngày mai.
