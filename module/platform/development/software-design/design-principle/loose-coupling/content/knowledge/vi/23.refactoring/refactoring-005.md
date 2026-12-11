# Thay đối tượng dữ liệu quá lớn bằng hợp đồng vừa đủ

Một thành phần thường chỉ cần một phần nhỏ dữ liệu để hoàn thành công việc. Tuy nhiên, trong nhiều hệ thống, caller truyền cả domain entity, object graph hoặc DTO lớn cho consumer dù consumer chỉ dùng vài trường. Ví dụ, dịch vụ gửi email nhận toàn bộ Order gồm danh sách mặt hàng, thông tin thanh toán, địa chỉ giao hàng, lịch sử trạng thái và tham chiếu đến khách hàng, trong khi nó chỉ cần tên người nhận, địa chỉ email, mã đơn và tổng tiền.

Cách truyền dữ liệu rộng như vậy tạo ra phụ thuộc không cần thiết. Consumer có thể truy cập những chi tiết vốn thuộc quyền sở hữu của module khác; thay đổi cấu trúc entity có thể buộc consumer sửa theo; dữ liệu nhạy cảm có thể đi qua những ranh giới không cần biết đến nó; và test phải dựng nhiều trạng thái không liên quan chỉ để gọi một phương thức.

**Hợp đồng vừa đủ** (*just-enough contract*) chỉ công bố dữ liệu và hành vi cần thiết cho một tương tác cụ thể. Nó đủ để consumer thực hiện trách nhiệm của mình, đồng thời giới hạn những chi tiết mà consumer được phép phụ thuộc. Mục tiêu không phải tạo object nhỏ nhất bằng mọi giá, mà là giữ hợp đồng rõ nghĩa, ổn định và phù hợp với ranh giới sở hữu.

Bài học này trình bày cách nhận diện đối tượng dữ liệu quá lớn, xác định nhu cầu thực tế của consumer, thiết kế request/response chuyên biệt, lựa chọn giữa truyền dữ liệu và truyền định danh, rồi refactor an toàn mà không làm thay đổi hành vi đã cam kết.

## 1. Nhận diện đối tượng dữ liệu quá lớn

Một đối tượng có thể quá lớn so với hợp đồng khi nó chứa nhiều thông tin hơn consumer cần hoặc cho phép consumer phụ thuộc vào cấu trúc nội bộ của provider.

Ví dụ:

~~~java
public class Order {
    private OrderId id;
    private Customer customer;
    private Address shippingAddress;
    private List<OrderLine> lines;
    private Payment payment;
    private List<OrderStatusChange> history;
    private PricingBreakdown pricing;
    private InternalRiskAssessment riskAssessment;

    // getters, domain behavior...
}
~~~

Dịch vụ thông báo nhận cả đối tượng này:

~~~java
interface EmailNotificationService {
    void sendOrderConfirmation(Order order);
}
~~~

Nhưng implementation chỉ đọc:

~~~java
void sendOrderConfirmation(Order order) {
    String recipient = order.getCustomer().getEmail();
    String name = order.getCustomer().getDisplayName();
    String orderNumber = order.getId().value();
    Money total = order.getPricing().total();
    // Render và gửi email.
}
~~~

Hợp đồng đang cho phép notification service truy cập cả payment, risk assessment, order history và danh sách dòng hàng dù không cần chúng. Consumer có thể dần sử dụng thêm các trường đó, khiến ranh giới ngày càng rộng.

Các dấu hiệu thường gặp:

- Phương thức nhận một entity lớn nhưng chỉ đọc một vài thuộc tính.
- Consumer phải import nhiều kiểu thuộc module sở hữu dữ liệu.
- Test cần dựng một object graph phức tạp dù hành vi kiểm tra rất nhỏ.
- Một thay đổi không liên quan trong entity làm nhiều consumer phải biên dịch hoặc kiểm thử lại.
- API trả về toàn bộ record trong khi caller chỉ cần một summary.
- Payload chứa thông tin nhạy cảm hoặc nội bộ không cần thiết.
- Consumer dựa vào lazy-loaded relation, khiến một lời gọi tưởng đơn giản lại phát sinh nhiều truy vấn.
- Một DTO tổng quát được dùng cho nhiều use case có nhu cầu dữ liệu khác nhau.

Kích thước theo số trường chỉ là dấu hiệu ban đầu. Một object có nhiều trường vẫn có thể là hợp đồng phù hợp nếu các trường cùng thuộc một khái niệm và consumer thực sự cần chúng. Ngược lại, một object chỉ có ba trường cũng có thể tạo liên kết chặt nếu chúng làm lộ kiểu nội bộ hoặc semantics của provider.

## 2. Phân biệt domain entity, DTO và hợp đồng cộng tác

Không nên coi mọi object dữ liệu đều có cùng mục đích.

| Kiểu dữ liệu | Mục đích | Ai sở hữu semantics? |
|---|---|---|
| Domain entity / aggregate | Bảo vệ định danh, trạng thái và quy tắc nghiệp vụ | Domain sở hữu entity |
| Value object | Biểu diễn giá trị và quy tắc bất biến | Domain sở hữu giá trị |
| DTO / projection | Truyền hoặc trình bày dữ liệu cho một nhu cầu đọc cụ thể | Consumer/API contract sở hữu hình dạng phù hợp |
| Command | Diễn đạt yêu cầu thực hiện hành động | Use case nhận command |
| Event | Thông báo một sự kiện đã xảy ra | Bên phát sở hữu ý nghĩa sự kiện và schema công bố |
| Persistence model | Ánh xạ dữ liệu lưu trữ | Adapter/hạ tầng sở hữu |

Domain entity thường có nhiều hành vi và quan hệ vì nó phải bảo vệ invariant. Điều đó không có nghĩa mọi consumer đều nên nhận entity này. Khi entity đi qua ranh giới module, consumer có thể phụ thuộc vào các chi tiết mà provider cần quyền thay đổi.

DTO không tự động là hợp đồng tốt. Một OrderDto chứa 60 trường và được dùng cho màn hình, email, export và API đối tác vẫn là một hợp đồng quá rộng nếu các consumer chỉ cần các phần khác nhau. Nên đặt tên và cấu trúc theo mục đích: OrderSummary, OrderConfirmationData, OrderExportRow hoặc OrderDetailsResponse.

Một hợp đồng vừa đủ mô tả đúng điều consumer cần biết, không biến domain entity thành cấu trúc chia sẻ cho mọi nơi.

## 3. Bắt đầu bằng việc hỏi consumer thực sự cần gì

Trước khi tách DTO, hãy khảo sát từng consumer:

1. Consumer thực hiện trách nhiệm nào?
2. Những trường nào thực sự được đọc?
3. Trường nào cần để ra quyết định, trường nào chỉ dùng để hiển thị?
4. Có hành vi nào consumer cần yêu cầu provider thực hiện thay vì đọc dữ liệu?
5. Consumer cần snapshot tại thời điểm phát sinh hay dữ liệu mới nhất?
6. Có dữ liệu nhạy cảm hoặc nội bộ nào không cần đi qua ranh giới?
7. Những trường nào là một phần của cam kết lâu dài và những trường nào chỉ là chi tiết triển khai?

Ví dụ, notification service có thể cần:

- Mã đơn để hiển thị và tra cứu.
- Tên người nhận để cá nhân hóa nội dung.
- Email đích để gửi.
- Tổng tiền và currency để hiển thị.
- Thời điểm xác nhận để ghi trên thông báo.

Nó có thể không cần:

- Toàn bộ aggregate Order.
- Entity Payment hoặc Customer.
- Chi tiết tính điểm rủi ro.
- Lịch sử chuyển trạng thái nội bộ.
- Tham chiếu đến repository hoặc lazy relation.

Kết quả khảo sát nên được ghi thành hợp đồng có tên rõ, không chỉ tạo một danh sách field tạm thời trong implementation.

## 4. Tạo DTO chuyên biệt theo mục đích

Thay vì truyền Order, tạo một kiểu bất biến chỉ chứa dữ liệu cần cho xác nhận đơn hàng:

~~~java
public record OrderConfirmationData(
        String orderNumber,
        String recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {
}
~~~

Hợp đồng của notification service trở nên rõ ràng:

~~~java
interface OrderConfirmationSender {
    void send(OrderConfirmationData data);
}
~~~

Application service chuyển dữ liệu từ domain sang contract:

~~~java
final class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderConfirmationSender notifications;
    private final Clock clock;

    ConfirmOrderService(
            OrderRepository orders,
            OrderConfirmationSender notifications,
            Clock clock) {
        this.orders = orders;
        this.notifications = notifications;
        this.clock = clock;
    }

    void confirm(OrderId id) {
        Order order = orders.get(id);
        Instant confirmedAt = Instant.now(clock);

        order.confirm(confirmedAt);
        orders.save(order);

        OrderConfirmationData data =
                new OrderConfirmationData(
                        order.number(),
                        order.customerName(),
                        order.customerEmail(),
                        order.total(),
                        confirmedAt);

        notifications.send(data);
    }
}
~~~

Notification service chỉ biết OrderConfirmationData. Nó không cần import Order, Payment, Customer hoặc repository. Nếu cấu trúc aggregate thay đổi, mapping ở application boundary được cập nhật trong khi hợp đồng thông báo có thể giữ nguyên.

DTO chuyên biệt cũng làm rõ mục đích của dữ liệu. Khi đọc chữ ký send(OrderConfirmationData data), người bảo trì hiểu ngay phương thức cần thông tin gì.

## 5. Hợp đồng vừa đủ phải giữ ngữ nghĩa, không chỉ giảm số trường

Một DTO nhỏ nhưng mơ hồ vẫn là hợp đồng yếu.

Ví dụ:

~~~java
record NotificationData(
        String a,
        String b,
        long amount,
        String status) {}
~~~

Consumer không biết a là order number hay customer ID, amount tính theo cent hay đơn vị tiền, status thuộc vòng đời nào.

Hãy dùng tên và kiểu có ý nghĩa:

~~~java
record OrderConfirmationData(
        OrderNumber orderNumber,
        RecipientName recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {}
~~~

Các kiểu như Money, OrderNumber và EmailAddress có thể là value object dùng chung nếu chúng có semantics ổn định và được sở hữu đúng phạm vi. Nếu việc chia sẻ kiểu khiến module phụ thuộc vào một thư viện domain quá rộng, có thể dùng kiểu contract riêng và chuyển đổi tại biên.

Hợp đồng nên làm rõ:

- Đơn vị đo và currency.
- Time zone hoặc ý nghĩa của timestamp.
- Trường bắt buộc và trường tùy chọn.
- Quy tắc null/empty.
- Định danh thuộc hệ thống nào.
- Trạng thái và giá trị enum được phép.
- Snapshot tại thời điểm nào.
- Cách xử lý khi dữ liệu không đầy đủ.

Không nên giảm số trường bằng cách gộp nhiều khái niệm khác nhau vào một chuỗi hoặc map không kiểu. Hợp đồng vừa đủ cần ít phụ thuộc nhưng vẫn tự mô tả.

## 6. Chọn giữa truyền dữ liệu và truyền định danh

Khi consumer cần thông tin của một entity, có hai cách phổ biến:

- Truyền snapshot dữ liệu cần thiết.
- Truyền định danh rồi để consumer truy vấn qua một hợp đồng đọc.

Ví dụ truyền snapshot:

~~~java
record OrderShippedEvent(
        OrderId orderId,
        CustomerId customerId,
        String recipientEmail,
        Instant shippedAt) {}
~~~

Consumer có ngay thông tin cần tại thời điểm sự kiện xảy ra. Cách này hữu ích khi event phải tự chứa dữ liệu đủ để consumer xử lý, hoặc khi dữ liệu cần phản ánh trạng thái tại thời điểm phát.

Ví dụ truyền định danh:

~~~java
record OrderShippedEvent(OrderId orderId) {}

interface OrderReadPort {
    OrderShippingDetails findShippingDetails(OrderId orderId);
}
~~~

Consumer lấy dữ liệu mới nhất khi xử lý. Cách này giảm kích thước message và tránh sao chép nhiều trường, nhưng tạo thêm một tương tác và phụ thuộc vào availability của read port. Dữ liệu có thể đã thay đổi kể từ lúc event được phát.

| Tiêu chí | Truyền snapshot | Truyền định danh |
|---|---|---|
| Dữ liệu phản ánh | Trạng thái tại thời điểm tạo snapshot | Trạng thái lúc consumer truy vấn |
| Kích thước message | Lớn hơn | Nhỏ hơn |
| Số lần gọi | Có thể xử lý ngay | Cần truy vấn thêm |
| Phụ thuộc runtime | Ít phụ thuộc vào read service sau khi nhận | Phụ thuộc vào read service |
| Tính nhất quán | Có thể giữ dữ liệu lịch sử của sự kiện | Có thể thấy dữ liệu mới hơn |
| Rủi ro | Sao chép dữ liệu, lộ trường không cần thiết | N+1, dữ liệu thay đổi, service không sẵn sàng |

Không có lựa chọn đúng cho mọi tình huống. Với event lịch sử, snapshot thường quan trọng vì consumer cần biết điều gì đúng tại thời điểm phát. Với màn hình tra cứu trạng thái hiện tại, định danh và query có thể phù hợp hơn.

Tránh truyền chỉ một ID rồi buộc consumer gọi ngược provider nhiều lần để lấy từng trường. Nếu cần dữ liệu, cung cấp một query contract vừa đủ trả về một projection phù hợp.

## 7. Tránh hợp đồng quá mỏng gây giao tiếp rườm rà

Thu nhỏ object không có nghĩa là chia mọi field thành một API riêng. Nếu consumer cần gọi năm phương thức để dựng một thông điệp, ranh giới có thể trở nên chatty:

~~~java
String name = customerReader.findName(customerId);
String email = customerReader.findEmail(customerId);
String address = customerReader.findAddress(customerId);
Money total = orderReader.findTotal(orderId);
Instant confirmedAt = orderReader.findConfirmedAt(orderId);
~~~

Cách này có thể tạo nhiều lần gọi, nhiều cơ hội lỗi và nguy cơ các giá trị đến từ những thời điểm khác nhau. Qua mạng, chi phí latency càng rõ.

Một projection có mục đích thường tốt hơn:

~~~java
record OrderNotificationView(
        String recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {}

interface OrderNotificationQuery {
    OrderNotificationView getForConfirmation(OrderId orderId);
}
~~~

Hợp đồng vừa đủ là cân bằng giữa hai cực:

- Quá rộng: consumer nhận cả mô hình nội bộ và có thể phụ thuộc vào nhiều chi tiết.
- Quá mỏng: consumer phải gọi nhiều lần hoặc tự ghép dữ liệu từ các nguồn không đồng nhất.

Hãy thiết kế theo một use case có ý nghĩa và số lần tương tác hợp lý.

## 8. Không truyền object có khả năng sửa trạng thái của provider

Một hợp đồng dữ liệu không nên cho consumer quyền thay đổi aggregate thuộc module khác.

Ví dụ truyền Order có setter công khai:

~~~java
void notifyCustomer(Order order) {
    order.setStatus(OrderStatus.CANCELLED);
}
~~~

Consumer có thể vô tình hoặc cố ý sửa trạng thái của entity mà không đi qua quy tắc của module sở hữu. Điều này phá vỡ encapsulation và khiến invariant khó bảo vệ.

Dùng DTO bất biến hoặc projection chỉ đọc:

~~~java
public record OrderSummary(
        OrderNumber number,
        OrderStatus status,
        Money total) {}
~~~

Nếu consumer muốn yêu cầu thay đổi, hãy dùng command qua port:

~~~java
record CancelOrderCommand(
        OrderId orderId,
        CancellationReason reason) {}

interface OrderCancellation {
    CancellationResult cancel(CancelOrderCommand command);
}
~~~

Dữ liệu để đọc và yêu cầu thay đổi là hai hợp đồng khác nhau. Query trả về projection; command diễn đạt ý định và để module sở hữu thực thi quy tắc.

Không nên biến DTO thành một object có hàng loạt setter hoặc callback để consumer sửa dữ liệu gốc. Một hợp đồng đọc nên bất biến; một yêu cầu thay đổi nên đi qua hành vi có tên và kết quả rõ ràng.

## 9. Giới hạn dữ liệu theo quyền sở hữu và bảo mật

Đối tượng quá lớn thường làm tăng phạm vi dữ liệu được truyền qua hệ thống. Consumer có thể nhận thông tin không cần thiết như số điện thoại, địa chỉ, dữ liệu thanh toán, ghi chú nội bộ hoặc đánh giá rủi ro.

Hợp đồng vừa đủ hỗ trợ nguyên tắc tối thiểu hóa dữ liệu:

- Chỉ truyền trường cần cho mục đích đã xác định.
- Không gửi bí mật hoặc dữ liệu cá nhân nếu consumer không có lý do và quyền truy cập.
- Không dùng entity ORM có thể kéo theo relation nhạy cảm.
- Không ghi toàn bộ DTO vào log nếu có trường cá nhân hoặc bí mật.
- Xác định thời hạn lưu dữ liệu snapshot và nơi consumer được phép lưu.
- Kiểm soát quyền truy cập ở API hoặc message boundary, không dựa vào việc consumer "không đọc" một trường.

Ví dụ, dịch vụ analytics có thể chỉ cần phân khúc khách hàng, khu vực và tổng tiền theo nhóm. Nó có thể không cần email hoặc địa chỉ đầy đủ. Tạo OrderAnalyticsFact riêng giúp giảm rủi ro dữ liệu và ngăn analytics phụ thuộc vào entity đơn hàng.

Không nên coi việc tạo DTO mới là biện pháp bảo mật duy nhất. Cần xác thực caller, phân quyền, mã hóa khi truyền/lưu và quản lý log theo chính sách hệ thống.

## 10. Tránh DTO tổng quát dùng cho nhiều use case

Một kiểu OrderDto thường bắt đầu nhỏ rồi tăng trường khi từng consumer yêu cầu thêm dữ liệu:

~~~java
record OrderDto(
        String id,
        String customerName,
        String email,
        String phone,
        Address address,
        List<OrderLineDto> lines,
        PaymentDto payment,
        RiskDto risk,
        List<StatusDto> history,
        InvoiceDto invoice) {}
~~~

Sau một thời gian, mọi API đều trả object này, dù màn hình danh sách chỉ cần mã, trạng thái và tổng tiền; email chỉ cần người nhận và thông tin xác nhận; export cần một tập trường khác.

Có thể tách theo mục đích:

~~~java
record OrderListItem(
        OrderNumber number,
        OrderStatus status,
        Money total) {}

record OrderConfirmationData(
        OrderNumber number,
        RecipientName recipient,
        EmailAddress email,
        Money total,
        Instant confirmedAt) {}

record OrderExportRow(
        OrderNumber number,
        CustomerReference customer,
        Money subtotal,
        Money tax,
        Money total,
        Instant createdAt) {}
~~~

Các kiểu này có thể có dữ liệu trùng lặp có chủ đích. Trùng lặp một số trường nhỏ trong contract không nhất thiết là thiết kế xấu. Nó có thể giúp mỗi consumer có một hợp đồng ổn định và độc lập với mô hình nội bộ.

Tuy nhiên, không nên tạo hàng chục DTO gần giống nhau nếu chúng cùng biểu diễn một khái niệm ổn định và cùng có một owner. Hãy dùng tên theo mục đích, đánh giá vòng đời và tần suất thay đổi của từng contract, rồi chia khi nhu cầu consumer thực sự khác nhau.

## 11. Giữ ranh giới giữa persistence model và API model

Một lỗi phổ biến là trả trực tiếp entity ORM từ repository hoặc controller:

~~~java
@GetMapping("/{id}")
Order getOrder(@PathVariable String id) {
    return orderRepository.findById(new OrderId(id));
}
~~~

Điều này có thể làm lộ:

- Trường nội bộ và quan hệ lazy.
- Cấu trúc bảng và annotation persistence.
- Chi tiết vòng đời entity.
- Dữ liệu không dành cho caller.
- Những thay đổi database không nên trở thành API change.

Tạo response model phù hợp với use case:

~~~java
record OrderDetailsResponse(
        String orderNumber,
        String status,
        List<OrderLineResponse> lines,
        MoneyResponse total) {}

@GetMapping("/{id}")
OrderDetailsResponse getOrder(@PathVariable String id) {
    Order order = orderQueries.getDetails(new OrderId(id));
    return orderResponseMapper.toResponse(order);
}
~~~

Controller hoặc application adapter chịu trách nhiệm mapping. API contract có thể được version và thay đổi theo quy trình công bố, trong khi entity và schema database có thể refactor độc lập.

Không nên để controller tự truy cập từng field sâu trong entity graph. Tạo query projection hoặc mapper có trách nhiệm rõ giúp giới hạn việc phụ thuộc vào cấu trúc bên trong.

## 12. Thiết kế hợp đồng cho event và message

Event được nhiều consumer sử dụng cần đặc biệt cẩn trọng vì producer không biết tất cả consumer hoặc lịch nâng cấp của họ.

Một event quá rộng:

~~~json
{
  "eventType": "OrderUpdated",
  "order": {
    "id": "ORD-1001",
    "customer": {
      "name": "An",
      "email": "an@example.test",
      "phone": "..."
    },
    "payment": {},
    "risk": {},
    "history": [],
    "lines": []
  }
}
~~~

Nếu consumer chỉ cần biết đơn hàng đã giao, event chuyên biệt sẽ rõ hơn:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderShipped",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T10:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "shipmentId": "SHP-501",
    "shippedAt": "2026-12-11T09:58:00Z"
  }
}
~~~

Event chuyên biệt có tên thể hiện sự kiện đã xảy ra và dữ liệu đủ cho consumer phản ứng. Nếu consumer cần địa chỉ giao hàng tại thời điểm gửi, hãy xác định rõ có đưa snapshot vào event hay dùng một query được bảo đảm về lịch sử. Đừng thêm toàn bộ aggregate vào event chỉ để một consumer lấy được một trường.

Với event contract, cần xác định:

- Trường bắt buộc và tùy chọn.
- Định danh event và aggregate.
- Thời điểm xảy ra và version.
- Semantics của enum và đơn vị.
- Chính sách tương thích schema.
- Khả năng xử lý message trùng và sai thứ tự.
- Dữ liệu cá nhân nào được phép công bố.

## 13. Refactor từng bước từ object lớn sang contract vừa đủ

Không nên thay đổi mọi consumer trong một lần nếu hợp đồng đã được sử dụng rộng. Có thể tiến hành theo các bước:

### Bước 1: Đo và tìm consumer

Tìm nơi object lớn được truyền qua ranh giới. Ghi nhận consumer nào dùng trường nào, trường nào chỉ xuất hiện vì object có sẵn.

### Bước 2: Xác định hợp đồng mục tiêu

Đặt tên theo use case, xác định dữ liệu bắt buộc, semantics và owner. Tránh thiết kế DTO dựa trên danh sách field ngẫu nhiên.

### Bước 3: Tạo mapper tại biên

Chuyển từ entity hoặc persistence model sang contract. Mapping phải nằm ở application boundary hoặc adapter có trách nhiệm rõ, không rải rác trong nhiều consumer.

### Bước 4: Giữ API cũ trong giai đoạn chuyển tiếp nếu cần

Thêm phương thức mới hoặc adapter tương thích. Nếu contract cũ đã công khai, hãy deprecate theo lộ trình và cung cấp hướng dẫn.

### Bước 5: Chuyển từng consumer

Mỗi consumer chỉ nhận hợp đồng vừa đủ. Chạy test và kiểm tra xem consumer còn truy cập kiểu nội bộ nào không.

### Bước 6: Xác nhận semantics

Đảm bảo dữ liệu, đơn vị, timestamp, quyền truy cập và hành vi không thay đổi ngoài ý muốn. Nếu snapshot được tạo tại thời điểm khác trước, cần đánh giá ảnh hưởng.

### Bước 7: Loại bỏ đường truyền dữ liệu rộng

Chỉ xóa phương thức cũ sau khi đã xác nhận consumer không còn sử dụng và đáp ứng chính sách tương thích.

### Bước 8: Theo dõi sau refactor

Quan sát số module phụ thuộc vào domain entity, kích thước payload, số lần gọi, truy vấn phát sinh và số consumer cần thay đổi khi contract cập nhật.

## 14. Kiểm thử hợp đồng vừa đủ

Test cần chứng minh hai điều: consumer nhận đủ thông tin để làm việc và không cần phụ thuộc vào phần dữ liệu ngoài hợp đồng.

### Unit test cho mapper

~~~java
@Test
void mapsOnlyConfirmationFieldsFromOrder() {
    Order order = sampleOrderWithPaymentAndRiskData();

    OrderConfirmationData data =
            mapper.toConfirmationData(order, FIXED_TIME);

    assertEquals(order.number(), data.orderNumber());
    assertEquals(order.customerEmail(), data.recipientEmail());
    assertEquals(order.total(), data.total());
    assertEquals(FIXED_TIME, data.confirmedAt());
}
~~~

Test nên bao gồm trường hợp thiếu email, tên rỗng, tổng tiền nhiều currency hoặc trạng thái không cho phép xác nhận. Mapping không được tự đặt default làm thay đổi nghĩa nghiệp vụ.

### Contract test cho consumer

Tạo fixture đúng schema của OrderConfirmationData và xác minh consumer có thể xử lý mà không cần domain entity hoặc repository của provider. Nếu contract là API hoặc event, kiểm tra serialization, version và trường bắt buộc.

### Kiểm tra dữ liệu không bị lộ

Có thể kiểm tra JSON được serialize không chứa trường nội bộ như risk assessment, payment token hoặc thông tin cá nhân không liên quan. Đây là kiểm tra hữu ích bên cạnh review code và quyền truy cập.

### Kiểm tra số lần tương tác

Nếu thay object lớn bằng một chuỗi query, test tích hợp có thể phát hiện N+1 hoặc số lần gọi tăng bất thường. Hợp đồng nhỏ cần giữ hiệu quả giao tiếp hợp lý.

## 15. Đánh giá lợi ích và chi phí của hợp đồng vừa đủ

Sau refactor, có thể đánh giá bằng các dấu hiệu quan sát được:

| Khía cạnh | Trước | Sau kỳ vọng |
|---|---|---|
| Phụ thuộc kiểu | Consumer import entity và nhiều relation | Consumer phụ thuộc contract chuyên biệt |
| Phạm vi dữ liệu | Truyền toàn bộ object graph | Chỉ truyền dữ liệu cần |
| Test setup | Phải dựng nhiều entity liên quan | Tạo request/response nhỏ |
| Thay đổi nội bộ | Có thể ảnh hưởng nhiều consumer | Mapping hấp thụ thay đổi tại biên |
| Bảo mật | Dữ liệu không cần thiết đi qua ranh giới | Giảm trường được công bố |
| Hiệu năng | Có thể phát sinh lazy query hoặc payload lớn | Có thể giảm truy vấn/payload |
| Số lần tương tác | Có thể một lần với object rộng | Cần tránh tăng thành nhiều lần gọi |

Không phải lúc nào DTO nhỏ hơn cũng nhanh hơn. Mapping có thể tốn CPU, thêm một query có thể tăng latency, và nhiều DTO gần giống nhau làm tăng chi phí duy trì. Đánh giá cả chi phí vận hành và chi phí thay đổi, không chỉ số lượng field.

## 16. Những sai lầm thường gặp

- **Truyền toàn bộ domain entity cho mọi consumer:** làm lộ cấu trúc và mở rộng phụ thuộc.
- **Dùng một DTO tổng quát cho mọi use case:** mỗi consumer bị gắn với những trường không liên quan.
- **Tách DTO chỉ theo số lượng field:** không xét semantics và mục đích sử dụng.
- **Thu nhỏ contract đến mức consumer phải gọi nhiều lần:** tạo chatty interface và tăng latency.
- **Chỉ truyền ID cho event lịch sử:** consumer truy vấn dữ liệu đã thay đổi và không thể tái tạo trạng thái lúc phát.
- **Truyền snapshot quá nhiều trường:** payload lớn và có thể lộ dữ liệu cá nhân.
- **Dùng map hoặc chuỗi không kiểu:** giảm rõ ràng về tên, đơn vị và nullability.
- **Để consumer sửa entity của provider:** phá invariant và quyền sở hữu.
- **Mapping rải rác:** nhiều consumer diễn giải cùng dữ liệu theo cách khác nhau.
- **Trả entity ORM qua API:** persistence model trở thành public contract.
- **Tạo quá nhiều DTO trùng lặp:** hợp đồng phân mảnh dù consumer có cùng nhu cầu.
- **Không quản lý version:** consumer cũ có thể lỗi khi schema thay đổi.

## 17. Quy trình thiết kế hợp đồng vừa đủ

Khi một thành phần đang nhận object quá lớn, hãy dùng quy trình sau:

1. **Xác định ranh giới:** ai gửi, ai nhận và module nào sở hữu dữ liệu gốc?
2. **Liệt kê nhu cầu consumer:** trường nào cần để đọc, quyết định hoặc thực hiện hành động?
3. **Phân biệt dữ liệu và hành vi:** consumer cần snapshot, query hay command?
4. **Chọn hình thức contract:** record/DTO, value object, command, event hoặc query projection.
5. **Giữ ngữ nghĩa:** đặt tên, đơn vị, timestamp, nullability, enum và invariant rõ ràng.
6. **Giảm quyền truy cập:** không truyền entity mutable hoặc trường nhạy cảm không cần thiết.
7. **Đặt mapping tại biên:** provider sở hữu entity; contract sở hữu dữ liệu công bố.
8. **Cân bằng số lần gọi:** tránh cả object quá rộng lẫn API quá chatty.
9. **Kiểm thử:** mapper, contract, serialization, dữ liệu nhạy cảm và số lần tương tác.
10. **Di chuyển có kiểm soát:** giữ adapter/deprecation khi cần, chuyển consumer rồi loại bỏ đường cũ.
11. **Đo kết quả:** theo dõi phụ thuộc kiểu, payload, truy vấn, latency và chi phí thay đổi.

## 18. Checklist

- [ ] Consumer chỉ nhận dữ liệu cần cho use case của nó.
- [ ] Hợp đồng có tên theo mục đích thay vì DTO tổng quát.
- [ ] Domain entity và persistence model không bị dùng làm API chia sẻ mặc định.
- [ ] Request/response là bất biến khi phù hợp.
- [ ] Tên trường, kiểu, đơn vị, timestamp và nullability có semantics rõ.
- [ ] Dữ liệu nhạy cảm hoặc nội bộ không cần thiết được loại khỏi contract.
- [ ] Consumer không thể sửa trạng thái aggregate thuộc module khác.
- [ ] Đã chọn đúng giữa snapshot và identifier/query theo yêu cầu nhất quán.
- [ ] Không tạo chuỗi gọi nhỏ lẻ gây chatty interface hoặc N+1.
- [ ] Mapping được đặt tại ranh giới sở hữu phù hợp.
- [ ] API/event schema có chính sách tương thích và version.
- [ ] Có test mapper, contract, serialization và dữ liệu không được phép lộ.
- [ ] Consumer đã được chuyển trước khi loại bỏ hợp đồng rộng cũ.
- [ ] Lợi ích về coupling, payload, latency và chi phí bảo trì đã được đánh giá.

Thay đối tượng dữ liệu quá lớn bằng hợp đồng vừa đủ giúp mỗi thành phần chỉ phụ thuộc vào thông tin và hành vi cần cho trách nhiệm của nó. DTO chuyên biệt, query projection, command và event có ngữ nghĩa rõ tạo ranh giới dễ kiểm thử và dễ tiến hóa. Khi chọn đúng giữa snapshot và định danh, bảo vệ dữ liệu nhạy cảm, đặt mapping tại biên và chuyển consumer theo từng bước, hệ thống giảm phụ thuộc vào cấu trúc nội bộ mà vẫn duy trì giao tiếp đầy đủ và hiệu quả.

