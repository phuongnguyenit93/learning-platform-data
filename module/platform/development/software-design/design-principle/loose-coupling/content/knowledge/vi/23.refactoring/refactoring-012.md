# Kiểm chứng lợi ích bằng một thay đổi thực tế sau tái cấu trúc

Tái cấu trúc theo hướng liên kết lỏng chỉ có giá trị khi nó giúp một thay đổi cụ thể trở nên dễ thực hiện và ít gây ảnh hưởng dây chuyền hơn. Vì vậy, sau khi tách phụ thuộc và làm rõ hợp đồng cộng tác, hãy chọn một thay đổi triển khai có thật, thực hiện nó, rồi kiểm tra phạm vi mã nguồn và hành vi bị tác động.

Trong thiết kế thành phần liên kết lỏng, mục tiêu là giảm phụ thuộc trực tiếp giữa các thành phần để hệ thống dễ bảo trì khi cách triển khai thay đổi. Encapsulation giữ chi tiết bên trong adapter; Dependency Inversion giúp thành phần nghiệp vụ phụ thuộc vào hợp đồng; dependency injection đưa cách triển khai cụ thể vào từ bên ngoài. Bài học này trình bày cách thu thập bằng chứng cho lợi ích đó.

## 1. Xác định điều cần kiểm chứng

Một lần thay đổi thực tế nên có phạm vi rõ ràng. Ta cần phân biệt:

- **Hành vi nghiệp vụ cần giữ nguyên:** đơn hàng được xác nhận theo cùng quy tắc và khách hàng nhận cùng nội dung thông báo.
- **Chi tiết triển khai cần thay đổi:** hệ thống chuyển từ nhà cung cấp gửi email qua SMTP sang một dịch vụ thông báo có HTTP API.
- **Bằng chứng cần thu thập:** các kiểm thử nghiệp vụ có còn giữ nguyên và chạy đạt không; những file nào phải sửa; chi tiết của nhà cung cấp có lan vào thành phần nghiệp vụ không; kiểm thử tích hợp có xác nhận được kết nối mới không.

Nếu đồng thời thay đổi cả quy tắc nghiệp vụ, giao diện người dùng và nhà cung cấp, ta sẽ khó xác định lợi ích đến từ đâu. Hãy chọn một thay đổi có chủ đích để kết quả dễ diễn giải.

## 2. Tình huống trước tái cấu trúc

Giả sử ứng dụng bán hàng có dịch vụ xác nhận đơn. Sau khi xác nhận, dịch vụ gửi email cho khách hàng. Ban đầu, lớp nghiệp vụ gọi trực tiếp một client SMTP:

```java
final class OrderService {
    private final SmtpClient smtpClient;

    OrderService(SmtpClient smtpClient) {
        this.smtpClient = smtpClient;
    }

    void confirm(Order order) {
        order.confirm();
        String subject = "Xác nhận đơn hàng " + order.id();
        String body = "Đơn hàng của bạn đã được xác nhận.";
        smtpClient.send(order.customerEmail(), subject, body);
    }
}
```

Lớp OrderService vừa điều phối quy tắc xác nhận đơn, vừa biết loại client và cách gửi qua SMTP. Khi nhà cung cấp thay đổi, lớp này có thể phải biết thêm cấu trúc yêu cầu HTTP, cách xác thực hoặc cách ánh xạ lỗi của API. Kiểm thử nghiệp vụ cũng dễ bị kéo theo chi tiết kết nối email.

Điểm cần kiểm chứng không phải là việc lớp có dùng constructor injection hay không. Dù client được truyền qua constructor, phụ thuộc vẫn chặt nếu kiểu phụ thuộc là một triển khai cụ thể và hợp đồng nghiệp vụ bị trộn với giao thức gửi tin.

## 3. Tạo ranh giới cộng tác trước khi thay đổi

Tách hành động gửi thông báo thành một hợp đồng có ý nghĩa trong miền nghiệp vụ. Hợp đồng chỉ mô tả điều OrderService cần: gửi thông tin xác nhận đơn. Nó không đề cập SMTP, HTTP hay tên nhà cung cấp.

```java
record OrderConfirmation(String orderId, String recipient, String message) {}

interface OrderConfirmationSender {
    void send(OrderConfirmation confirmation);
}

final class OrderService {
    private final OrderConfirmationSender sender;

    OrderService(OrderConfirmationSender sender) {
        this.sender = sender;
    }

    void confirm(Order order) {
        order.confirm();
        var confirmation = new OrderConfirmation(
            order.id(),
            order.customerEmail(),
            "Đơn hàng của bạn đã được xác nhận."
        );
        sender.send(confirmation);
    }
}
```

Các adapter hiện thực hợp đồng và đóng gói chi tiết của từng nhà cung cấp:

```java
final class SmtpOrderConfirmationSender implements OrderConfirmationSender {
    private final SmtpClient smtpClient;

    SmtpOrderConfirmationSender(SmtpClient smtpClient) {
        this.smtpClient = smtpClient;
    }

    @Override
    public void send(OrderConfirmation confirmation) {
        smtpClient.send(
            confirmation.recipient(),
            "Xác nhận đơn hàng " + confirmation.orderId(),
            confirmation.message()
        );
    }
}

final class ApiOrderConfirmationSender implements OrderConfirmationSender {
    private final NotificationApi api;

    ApiOrderConfirmationSender(NotificationApi api) {
        this.api = api;
    }

    @Override
    public void send(OrderConfirmation confirmation) {
        api.createMessage(
            confirmation.recipient(),
            "Xác nhận đơn hàng " + confirmation.orderId(),
            confirmation.message()
        );
    }
}
```

OrderService phụ thuộc vào OrderConfirmationSender. Hai adapter phụ thuộc vào các client cụ thể và cùng thực hiện hợp đồng đó. Thành phần khởi tạo ứng dụng quyết định adapter nào được đưa vào:

```java
OrderConfirmationSender sender =
    new ApiOrderConfirmationSender(notificationApi);
OrderService orderService = new OrderService(sender);
```

Đây là Dependency Inversion ở ranh giới gửi thông báo: chính sách nghiệp vụ không phụ thuộc vào chi tiết của nhà cung cấp. Constructor injection là cách đưa triển khai đã chọn vào dịch vụ. Encapsulation đặt việc chuyển đổi dữ liệu và gọi giao thức bên trong adapter.

```mermaid
classDiagram
    class OrderService {
        -OrderConfirmationSender sender
        +confirm(Order)
    }
    class OrderConfirmationSender {
        <<interface>>
        +send(OrderConfirmation)
    }
    class SmtpOrderConfirmationSender
    class ApiOrderConfirmationSender
    OrderService --> OrderConfirmationSender
    SmtpOrderConfirmationSender ..|> OrderConfirmationSender
    ApiOrderConfirmationSender ..|> OrderConfirmationSender
```

Hợp đồng cần đủ rõ để các adapter có thể thay thế nhau trong cùng ngữ cảnh. Ví dụ, cần thống nhất nội dung người nhận và thông điệp, điều gì được xem là gửi thành công, cách biểu diễn lỗi, giới hạn thời gian chờ và chính sách thử lại. Nếu API mới có thể tạo thông báo trùng khi thử lại, cần xác định cơ chế chống trùng hoặc khóa idempotency ở ranh giới phù hợp. Không nên để mỗi adapter tự diễn giải các quy tắc này theo một cách khác nhau.

## 4. Thực hiện thay đổi thật: chuyển từ SMTP sang HTTP API

Sau khi có ranh giới, thay đổi yêu cầu vận hành có thể được thực hiện bằng cách chọn ApiOrderConfirmationSender trong cấu hình khởi tạo ứng dụng. Nếu hệ thống không còn dùng SMTP, adapter SMTP có thể được gỡ bỏ trong cùng thay đổi triển khai. OrderService vẫn nhận OrderConfirmationSender và không cần thêm nhánh điều kiện kiểm tra nhà cung cấp.

Khi xem xét diff, kết quả mong đợi là:

- Thành phần nghiệp vụ giữ nguyên quy tắc xác nhận đơn và cách tạo thông tin xác nhận.
- Adapter mới chứa phần ánh xạ sang yêu cầu của HTTP API, xử lý xác thực và chuyển đổi lỗi.
- Cấu hình khởi tạo chọn adapter mới.
- Kiểm thử nghiệp vụ của OrderService tiếp tục dùng cùng hợp đồng và không phải thay đổi chỉ vì nhà cung cấp mới.

Nếu phải thêm điều kiện kiểu “nếu dùng SMTP thì…” vào OrderService, hoặc đưa kiểu dữ liệu riêng của HTTP API vào lớp này, ranh giới chưa được giữ đúng. Hãy kiểm tra xem hợp đồng có bị thiết kế sai hoặc adapter có đang để lộ chi tiết triển khai hay không.

## 5. Kiểm thử để chứng minh hành vi được giữ nguyên

Kiểm thử cần xác nhận cả hai mặt: thành phần nghiệp vụ vẫn làm đúng việc và adapter mới giao tiếp đúng với hệ thống bên ngoài.

**Kiểm thử đơn vị cho nghiệp vụ:** dùng một đối tượng giả ghi nhận lời gọi thay cho nhà cung cấp thật. Ví dụ:

```java
final class RecordingSender implements OrderConfirmationSender {
    final List<OrderConfirmation> sent = new ArrayList<>();

    @Override
    public void send(OrderConfirmation confirmation) {
        sent.add(confirmation);
    }
}

// Trong kiểm thử:
var sender = new RecordingSender();
var service = new OrderService(sender);

service.confirm(order);

assertEquals(1, sender.sent.size());
assertEquals(order.id(), sender.sent.get(0).orderId());
assertEquals(order.customerEmail(), sender.sent.get(0).recipient());
```

Kiểm thử này xác nhận OrderService tạo và gửi đúng thông tin theo hợp đồng mà không cần khởi tạo SMTP hay HTTP client. Sau khi thay adapter, giữ nguyên kiểm thử này và chạy lại. Nếu kiểm thử phải sửa vì tên lớp hoặc cấu trúc riêng của nhà cung cấp, cần xem lại mức độ phụ thuộc trong kiểm thử.

**Kiểm thử hợp đồng cho adapter:** chạy cùng bộ trường hợp kiểm thử trên từng adapter hoặc trên một bộ kiểm thử dùng chung. Xác nhận adapter truyền đúng người nhận và nội dung, ánh xạ phản hồi thành công đúng quy ước, và xử lý lỗi theo hợp đồng. Với adapter HTTP, có thể dùng HTTP server giả để kiểm tra đường dẫn, phương thức, payload, xác thực và phản hồi mà không gọi dịch vụ thật.

**Kiểm thử tích hợp:** chạy với môi trường thử nghiệm của nhà cung cấp mới. Kiểm tra cấu hình thông tin xác thực, timeout, giới hạn tốc độ, lỗi tạm thời, thử lại và khả năng chống gửi trùng. Cuối cùng, thực hiện một luồng xác nhận đơn đầu cuối và quan sát kết quả gửi thông báo. Kiểm thử đơn vị đạt không thay thế được bước này vì nó không chứng minh kết nối ngoài hệ thống hoạt động.

## 6. So sánh bằng chứng trước và sau

Ghi nhận kết quả từ diff và báo cáo kiểm thử, thay vì chỉ dựa vào cảm giác rằng thiết kế mới “có vẻ linh hoạt hơn”.

| Tiêu chí | Trước khi tách ranh giới | Sau khi tách ranh giới và đổi nhà cung cấp |
|---|---|---|
| Phụ thuộc của OrderService | Kiểu SmtpClient cụ thể | Hợp đồng OrderConfirmationSender |
| Nơi chứa giao thức gửi | Lẫn trong dịch vụ nghiệp vụ | Trong adapter tương ứng |
| Nơi quyết định triển khai | Bị ràng buộc vào kiểu SmtpClient trong OrderService | Ở cấu hình khởi tạo, bằng adapter phù hợp |
| Khi đổi nhà cung cấp | Có nguy cơ sửa nghiệp vụ và kiểm thử nghiệp vụ | Chủ yếu thêm/thay adapter và cấu hình |
| Kiểm thử nghiệp vụ | Có thể cần client giả theo chi tiết SMTP | Dùng RecordingSender theo hợp đồng |
| Kiểm chứng hệ thống ngoài | Gắn với client SMTP | Kiểm thử tích hợp riêng cho HTTP API |

Có thể ghi lại các số liệu sau trong một lần thay đổi:

| Số liệu | Cách thu thập | Ý nghĩa |
|---|---|---|
| Số file nghiệp vụ phải sửa | Xem danh sách file thay đổi trong diff | Cho biết thay đổi triển khai có lan vào nghiệp vụ không |
| Số kiểm thử nghiệp vụ phải sửa | So sánh diff của thư mục kiểm thử | Cho biết kiểm thử có phụ thuộc vào adapter cụ thể không |
| Số nhánh điều kiện theo nhà cung cấp trong nghiệp vụ | Tìm các tham chiếu hoặc điều kiện liên quan đến adapter trong lớp nghiệp vụ | Cho biết chi tiết triển khai có rò qua ranh giới không |
| Kết quả kiểm thử hợp đồng và tích hợp | Báo cáo chạy kiểm thử và log môi trường thử nghiệm | Xác nhận adapter tuân thủ hợp đồng và kết nối mới hoạt động |
| Lỗi sau triển khai | Theo dõi tỷ lệ lỗi gửi, độ trễ và thông báo trùng | Kiểm tra chất lượng vận hành thực tế |

Không đặt trước một con số cải thiện khi chưa có dữ liệu. Hãy lưu lại phạm vi thay đổi và kết quả kiểm thử của lần chuyển đổi cụ thể, rồi so sánh với lần thay đổi tương tự trước khi tái cấu trúc nếu có dữ liệu. Nếu không có baseline cũ, diff hiện tại và bộ kiểm thử được giữ nguyên vẫn cung cấp bằng chứng hữu ích, nhưng không đủ để kết luận rằng mọi thay đổi trong tương lai đều sẽ rẻ hơn.

## 7. Diễn giải kết quả và nhận biết giới hạn

Có bằng chứng tốt về liên kết lỏng khi thay đổi nhà cung cấp được hoàn tất mà quy tắc nghiệp vụ và kiểm thử đơn vị của OrderService vẫn ổn định; chi tiết mới nằm trong adapter; cấu hình chọn triển khai ở một điểm rõ ràng; kiểm thử hợp đồng và tích hợp xác nhận adapter mới đáp ứng yêu cầu. Điều đó cho thấy thay đổi ở một thành phần ít lan sang thành phần cộng tác với nó.

Nếu yêu cầu mới thay đổi chính sách nghiệp vụ, chẳng hạn chỉ gửi thông báo cho một loại đơn hàng hoặc thay đổi thời điểm xác nhận, OrderService có thể cần sửa. Đó là thay đổi đúng phạm vi nghiệp vụ, không phải bằng chứng rằng liên kết lỏng thất bại. Mục tiêu là cô lập thay đổi triển khai, không đóng băng mã nguồn trước mọi thay đổi.

Một interface không tự động tạo ra thiết kế tốt. Nếu hợp đồng quá chung chung, chứa nhiều phương thức không liên quan hoặc để lộ kiểu dữ liệu riêng của nhà cung cấp, các thành phần vẫn có thể bị ràng buộc ngầm. Ngược lại, tạo interface cho mọi lớp ổn định có thể làm tăng số lượng thành phần và chi phí bảo trì mà không đem lại lợi ích tương xứng. Chỉ tạo ranh giới ở nơi có lý do thay đổi độc lập hoặc nơi cần kiểm thử cộng tác rõ ràng.

## 8. Quy trình kiểm chứng có thể áp dụng

1. Ghi lại hành vi nghiệp vụ cần giữ nguyên và chọn một thay đổi triển khai cụ thể.
2. Chạy bộ kiểm thử hiện tại để có baseline về hành vi.
3. Tách hợp đồng nghiệp vụ, đưa phụ thuộc cụ thể vào adapter và cấu hình dependency injection.
4. Thực hiện thay đổi thật, chẳng hạn thay adapter SMTP bằng adapter HTTP API.
5. Xem diff để xác định file nghiệp vụ, adapter, cấu hình và kiểm thử nào đã thay đổi.
6. Chạy lại kiểm thử nghiệp vụ không sửa đổi, kiểm thử hợp đồng và kiểm thử tích hợp.
7. Thử luồng đầu cuối trong môi trường phù hợp, theo dõi lỗi và độ trễ.
8. Ghi nhận bằng chứng, giới hạn và phần việc vẫn cần sửa nếu một hợp đồng nghiệp vụ thực sự thay đổi.

Khi báo cáo kết quả, hãy nêu rõ thay đổi đã thực hiện, hành vi nào được giữ nguyên, những thành phần nào phải sửa và các kiểm thử nào đã chạy đạt. Cách đánh giá này biến lợi ích của tái cấu trúc thành kết quả có thể xem lại: một thay đổi triển khai đã được cô lập đến đâu, hợp đồng cộng tác có đủ rõ không và hệ thống có tiếp tục đáp ứng yêu cầu hay không.
