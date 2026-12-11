# Truyền dữ liệu cần thiết thay vì toàn bộ đối tượng nghiệp vụ

Một thành phần thường chỉ cần một vài thông tin để hoàn thành công việc. Tuy nhiên, API của nó đôi khi nhận cả một đối tượng nghiệp vụ lớn, chứa nhiều trường và quan hệ mà thành phần không sử dụng. Ví dụ, dịch vụ gửi email chỉ cần địa chỉ và tên hiển thị của người nhận, nhưng lại nhận toàn bộ `Customer` với thông tin tài khoản, quyền, địa chỉ thanh toán, lịch sử mua hàng và các dữ liệu khác.

Truyền cả đối tượng lớn làm bên nhận phụ thuộc vào mô hình nghiệp vụ rộng hơn nhu cầu của nó. Khi mô hình đó thay đổi vì một chức năng khác, các thành phần chỉ dùng một vài trường cũng có thể phải sửa hoặc biên dịch lại. Nó còn có thể làm lộ dữ liệu không cần thiết, kéo theo quan hệ lưu trữ và khiến kiểm thử phải dựng nhiều trạng thái không liên quan.

Trong thiết kế liên kết lỏng, dữ liệu đi qua ranh giới nên phản ánh đúng nhu cầu cộng tác. Có thể truyền các giá trị cần thiết hoặc một DTO/value object nhỏ, có tên và ý nghĩa rõ ràng. Sau bài học này, bạn có thể:

- Nhận diện khi API nhận toàn bộ đối tượng nghiệp vụ dù chỉ dùng một phần.
- Xác định tập dữ liệu tối thiểu mà bên nhận thực sự cần.
- Chọn giữa tham số riêng, DTO, value object hoặc đối tượng nghiệp vụ theo trách nhiệm.
- Đặt việc ánh xạ dữ liệu tại ranh giới phù hợp và giữ quyền sở hữu dữ liệu rõ ràng.
- Kiểm thử hợp đồng để thay đổi mô hình nguồn không lan sang bên nhận không liên quan.

## 1. Một thành phần chỉ cần vài trường nhưng nhận cả đối tượng lớn

Giả sử ứng dụng thương mại điện tử gửi email xác nhận đơn hàng. Dịch vụ email cần địa chỉ nhận, tên hiển thị, mã đơn và tổng tiền để tạo nội dung. Nhưng API hiện tại nhận cả `Order`:

```java
class OrderEmailService {
    void sendConfirmation(Order order) {
        String email = order.getCustomer().getEmail();
        String name = order.getCustomer().getDisplayName();
        String orderNumber = order.getNumber();
        Money total = order.getTotal();

        // Tạo và gửi email.
    }
}
```

`Order` có thể chứa dòng hàng, chiết khấu, phương thức thanh toán, trạng thái giao hàng, lịch sử thay đổi và quan hệ tới nhiều entity khác. `OrderEmailService` chỉ cần một số dữ liệu, nhưng chữ ký phương thức khiến nó phụ thuộc vào toàn bộ kiểu `Order`, `Customer` và các phương thức truy cập liên quan.

```mermaid
flowchart LR
    Order[Order lớn] --> Email[OrderEmailService]
    Order --> Billing[BillingService]
    Order --> Reporting[ReportingService]
    Order --> Fulfillment[FulfillmentService]
```

Khi một module thêm trường hoặc thay quan hệ trong `Order`, các thành phần đang nhận `Order` có thể phải cập nhật, dù nhu cầu dữ liệu của chúng không thay đổi. Đây là một dạng stamp coupling: cả cấu trúc tổng hợp được chuyển qua ranh giới trong khi bên nhận chỉ sử dụng một phần.

## 2. Xác định dữ liệu tối thiểu theo nhiệm vụ

Trước khi thay chữ ký phương thức, hãy bắt đầu từ nhiệm vụ của bên nhận. Với email xác nhận đơn hàng, có thể lập bảng:

| Dữ liệu trong `Order` | Dịch vụ email có cần không? | Lý do |
|---|---|---|
| Địa chỉ email người nhận | Có | Xác định nơi gửi |
| Tên hiển thị | Có | Cá nhân hóa lời chào |
| Mã đơn hàng | Có | Hiển thị mã tham chiếu |
| Tổng tiền và loại tiền | Có | Hiển thị số tiền xác nhận |
| Danh sách dòng hàng | Chỉ khi nội dung email cần liệt kê mặt hàng | Phụ thuộc mẫu email đã thống nhất |
| Token thanh toán | Không | Không phục vụ việc gửi email và có thể nhạy cảm |
| Quyền quản trị của khách hàng | Không | Không liên quan đến nhiệm vụ |
| Lịch sử trạng thái nội bộ | Không | Không cần để dựng thông báo xác nhận |
| Entity giao hàng và quan hệ ORM | Không | Là chi tiết của nghiệp vụ khác/lưu trữ |

Kết quả phân tích là hợp đồng dữ liệu cần thiết cho email, không phải bản sao của toàn bộ `Order`. Nếu sau này email cần thêm danh sách mặt hàng, chỉ bổ sung dữ liệu thực sự cần cho mẫu email và xác định rõ ai cung cấp dữ liệu đó.

## 3. Truyền các giá trị cần thiết

Nếu thao tác cần một hoặc hai giá trị đơn giản, truyền trực tiếp thường làm hợp đồng dễ hiểu:

```java
// Trước: nhận cả đối tượng nghiệp vụ.
void sendWelcomeEmail(Customer customer);

// Sau: chỉ nhận thông tin cần cho lời chào.
void sendWelcomeEmail(String email, String displayName);
```

Lúc này, việc thêm trường `loyaltyTier`, `billingAddress` hoặc `accountStatus` vào `Customer` không ảnh hưởng đến chữ ký của dịch vụ gửi email.

Tuy nhiên, truyền quá nhiều tham số rời rạc cũng có thể làm API khó đọc và dễ truyền nhầm thứ tự. Nếu các giá trị thường đi cùng nhau và biểu diễn một khái niệm rõ ràng, hãy nhóm chúng thành một kiểu nhỏ thay vì tạo một danh sách tham số dài.

## 4. Dùng DTO hoặc value object theo nhu cầu của bên nhận

Một DTO nhỏ có thể mô tả đúng dữ liệu mà dịch vụ email cần:

```java
record OrderConfirmationEmail(
    String recipientEmail,
    String recipientName,
    String orderNumber,
    Money total
) {}

interface OrderConfirmationSender {
    void send(OrderConfirmationEmail email);
}
```

Caller ánh xạ từ mô hình nghiệp vụ sang hợp đồng nhỏ tại ranh giới:

```java
final class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderConfirmationSender sender;

    ConfirmOrderService(
        OrderRepository orders,
        OrderConfirmationSender sender
    ) {
        this.orders = orders;
        this.sender = sender;
    }

    void confirm(OrderId id) {
        Order order = orders.getRequired(id);
        order.confirm();
        orders.save(order);

        Customer customer = order.customer();
        sender.send(new OrderConfirmationEmail(
            customer.email(),
            customer.displayName(),
            order.number(),
            order.total()
        ));
    }
}
```

`OrderConfirmationSender` chỉ nhận dữ liệu phục vụ việc gửi xác nhận. Nó không cần import `Order`, `Customer` hoặc entity ORM. Nếu mô hình đơn hàng đổi cách lưu địa chỉ email hoặc tổ chức dòng hàng, việc ánh xạ có thể được cập nhật ở nơi tạo DTO mà không lan sang dịch vụ gửi email.

```mermaid
flowchart LR
    Order[Order / Customer] --> Mapper[Ánh xạ theo use case]
    Mapper --> DTO[OrderConfirmationEmail]
    DTO --> Sender[OrderConfirmationSender]
    Sender --> Provider[Email provider]
```

DTO mô tả dữ liệu truyền qua ranh giới. Value object thường biểu diễn một khái niệm có quy tắc và ngữ nghĩa riêng, chẳng hạn `EmailAddress`, `Money`, `OrderId` hoặc `PostalAddress`. Có thể dùng value object bên trong DTO để giữ ý nghĩa và xác thực dữ liệu, thay vì biến mọi thứ thành chuỗi hoặc số nguyên không phân biệt.

## 5. Chọn hình dạng dữ liệu theo hợp đồng

Không có một hình dạng duy nhất phù hợp cho mọi API. Hãy chọn theo số lượng, ý nghĩa và vòng đời của dữ liệu:

| Hình dạng | Khi phù hợp | Ví dụ |
|---|---|---|
| Tham số riêng | Một vài giá trị đơn giản, độc lập | `send(email, subject)` |
| DTO nhỏ | Một nhóm dữ liệu đi cùng nhau qua ranh giới | `OrderConfirmationEmail` |
| Value object | Một khái niệm có quy tắc hoặc ý nghĩa riêng | `Money`, `EmailAddress` |
| Đối tượng nghiệp vụ/aggregate | Bên nhận thực sự cần cộng tác với hành vi và quy tắc của đối tượng | `Order.confirm()` trong module sở hữu đơn hàng |
| Projection/query model | Bên nhận cần một tập dữ liệu đọc được tổng hợp từ nhiều nguồn | `CustomerOrderSummary` cho báo cáo |

Không nên loại bỏ đối tượng nghiệp vụ khỏi mọi API. Nếu bên nhận cần thực hiện hành vi thuộc quyền sở hữu của aggregate, truyền một tham chiếu hoặc gọi một thao tác có ý nghĩa qua hợp đồng có thể là lựa chọn đúng. Vấn đề là truyền cả object lớn khi bên nhận chỉ cần một số trường và không cần quyền truy cập vào toàn bộ hành vi/trạng thái đó.

## 6. Tránh dùng entity lưu trữ làm DTO liên module

Entity ORM thường mang theo quan hệ, trạng thái persistence, lazy loading, khóa ngoại và quy tắc vòng đời. Nếu dùng entity làm request hoặc response cho một module khác, bên nhận có thể vô tình phụ thuộc vào chi tiết lưu trữ.

Ví dụ, `Order` có thể chứa quan hệ lazy tới `Customer`, `Payment` và `OrderLine`. Dịch vụ gửi email đọc `order.customer().email()` có thể kích hoạt truy vấn bổ sung. Khi session persistence đã đóng, thao tác còn có thể lỗi. Nếu entity có quan hệ hai chiều, serialize toàn bộ đối tượng có thể tạo vòng tham chiếu hoặc lộ trường không nên công bố.

Tại ranh giới, hãy chuyển entity sang DTO phù hợp. DTO nên phản ánh use case hoặc API cụ thể, không nhất thiết sao chép toàn bộ entity. Điều này giúp bên nhận có dữ liệu đầy đủ để làm việc mà không cần biết schema lưu trữ.

## 7. Ai chịu trách nhiệm tạo và xác thực DTO?

Việc thu hẹp dữ liệu cần đi cùng quyền sở hữu rõ ràng. Module tạo DTO cần bảo đảm các giá trị được lấy đúng nguồn và đáp ứng ý nghĩa của hợp đồng. Bên nhận vẫn phải kiểm tra các điều kiện thuộc trách nhiệm của nó.

Ví dụ với `OrderConfirmationEmail`:

- `ConfirmOrderService` hoặc một mapper thuộc use case chịu trách nhiệm lấy thông tin từ `Order` và `Customer`.
- `EmailAddress` có thể xác thực cấu trúc địa chỉ ở thời điểm tạo value object.
- `OrderConfirmationSender` có thể kiểm tra các trường bắt buộc theo hợp đồng và xử lý lỗi từ nhà cung cấp.
- Module sở hữu đơn hàng chịu trách nhiệm về tính đúng đắn của mã đơn và tổng tiền.

Không nên đẩy logic nghiệp vụ vào mapper. Mapper chuyển đổi biểu diễn dữ liệu và có thể từ chối dữ liệu không phù hợp với cấu trúc đích; quyết định như “đơn hàng đã đủ điều kiện xác nhận chưa” thuộc về module sở hữu quy tắc đó.

## 8. Tránh tạo DTO dùng chung quá rộng

Một cách sửa dễ mắc lỗi là tạo `CommonContext` hoặc `CustomerData` chứa hàng chục trường tùy chọn rồi dùng cho mọi dịch vụ. Dù tên gọi đã đổi, cấu trúc vẫn quá rộng và các bên tiếp tục phụ thuộc vào schema chung.

Ví dụ, dịch vụ email cần `recipientEmail` và `recipientName`, trong khi báo cáo cần `customerId`, `displayName` và `completedOrderCount`. Hai nhu cầu này có thể có DTO riêng:

```java
record EmailRecipient(String email, String displayName) {}

record CustomerOrderSummary(
    CustomerId customerId,
    String displayName,
    int completedOrderCount
) {}
```

Các DTO riêng có thể có trường trùng nhau, nhưng chúng đại diện cho hợp đồng của hai use case khác nhau. Nếu ý nghĩa hoặc vòng đời của dữ liệu thay đổi riêng, mỗi hợp đồng có thể được điều chỉnh độc lập.

Đừng tạo DTO riêng cho mọi lời gọi nếu không có lợi ích. Nếu nhiều caller cùng sử dụng một khái niệm nhỏ, ổn định và có cùng ngữ nghĩa, chia sẻ value object hoặc DTO đó có thể hợp lý. Quyết định dựa trên quyền sở hữu và lý do thay đổi, không chỉ dựa trên số trường.

## 9. Dữ liệu tối thiểu giúp giảm rủi ro bảo mật

Truyền toàn bộ đối tượng có thể khiến dữ liệu nhạy cảm đi tới những thành phần không cần sử dụng nó. Ví dụ, một đối tượng `Customer` có thể chứa thông tin định danh, trạng thái xác minh, dữ liệu thanh toán hoặc thông tin riêng tư. Nếu chỉ gửi email và tên hiển thị, các trường khác không phải đi qua ranh giới dịch vụ.

Giảm dữ liệu truyền qua ranh giới hỗ trợ nguyên tắc tối thiểu hóa dữ liệu:

- Giảm số thành phần có thể nhìn thấy dữ liệu không liên quan.
- Giảm nguy cơ ghi nhầm trường nhạy cảm vào log hoặc thông điệp.
- Giảm payload và chi phí serialize/deserialize.
- Làm rõ dữ liệu nào thực sự cần cho một mục đích cụ thể.

DTO nhỏ không tự thay thế phân quyền, mã hóa, kiểm soát truy cập hoặc chính sách lưu giữ dữ liệu. Nếu một trường nhạy cảm vẫn nằm trong DTO, cần kiểm soát quyền truy cập và log như bình thường.

## 10. Dữ liệu truyền qua ranh giới phải có ý nghĩa và tính nhất quán

Thu hẹp dữ liệu không được làm mất thông tin cần thiết hoặc tạo ra một snapshot không nhất quán. Ví dụ, `OrderConfirmationEmail` lấy tổng tiền trước khi đơn hàng được xác nhận, nhưng mã đơn sau khi xác nhận. Nếu dữ liệu đến từ các thời điểm khác nhau, email có thể hiển thị thông tin không đồng bộ.

Hãy xác định:

- DTO được tạo tại thời điểm nào trong quy trình?
- Các trường có phải thuộc cùng một phiên bản trạng thái nghiệp vụ không?
- Ai đảm bảo tổng tiền, loại tiền và mã đơn nhất quán với nhau?
- Nếu dữ liệu được gửi bất đồng bộ, thông điệp có chứa snapshot cần thiết hay chỉ chứa ID để consumer truy vấn lại?
- Nếu consumer truy vấn lại, trạng thái có thể đã thay đổi; hợp đồng có chấp nhận điều đó không?

Với sự kiện `OrderConfirmed`, một event payload có thể chứa `orderId`, `customerEmail`, `orderNumber` và `confirmedTotal` nếu consumer cần snapshot của thời điểm xác nhận. Nếu chỉ gửi `orderId`, consumer phải biết cách truy vấn và chấp nhận rằng dữ liệu đọc được có thể là trạng thái mới hơn. Lựa chọn phải theo ngữ nghĩa sự kiện và yêu cầu nhất quán.

## 11. Dấu hiệu một API đang nhận quá nhiều dữ liệu

Khi rà soát chữ ký phương thức hoặc endpoint, hãy chú ý:

- Bên nhận chỉ đọc một vài trường từ object lớn.
- Bên nhận truy cập sâu qua nhiều quan hệ như `order.customer.profile.email`.
- Unit test phải tạo một entity với nhiều trường không liên quan chỉ để gọi một phương thức.
- Bên nhận import entity hoặc kiểu ORM thuộc module khác.
- Thay đổi trường không sử dụng làm kiểm thử hoặc biên dịch của bên nhận thất bại.
- Dữ liệu nhạy cảm được truyền qua module không có nhu cầu xử lý.
- DTO có nhiều trường tùy chọn vì được dùng chung cho các use case rất khác nhau.
- Bên nhận tự chọn hoặc lọc một tập dữ liệu lớn trong khi module sở hữu dữ liệu có thể cung cấp đúng kết quả cần thiết.

Đây là dấu hiệu để điều tra, không phải quy tắc cứng. Một thành phần có thể cần cả aggregate nếu nó sở hữu một thao tác nghiệp vụ trên aggregate đó. Hãy hỏi bên nhận có cần dữ liệu, hành vi hay quyền sở hữu trạng thái để thực hiện trách nhiệm của mình.

## 12. Quy trình thu hẹp dữ liệu qua ranh giới

Khi phát hiện một API nhận cả đối tượng lớn, có thể cải thiện theo các bước:

1. **Xác định nhiệm vụ của bên nhận.** Viết rõ thao tác và kết quả mà nó chịu trách nhiệm.
2. **Liệt kê trường thực sự được dùng.** Theo dõi mọi trường và quan hệ được đọc trong luồng xử lý.
3. **Loại bỏ dữ liệu không cần thiết.** Kiểm tra xem trường nào chỉ có mặt vì object nguồn chứa chúng.
4. **Chọn hình dạng hợp đồng.** Dùng tham số riêng cho ít giá trị độc lập; dùng DTO hoặc value object cho nhóm dữ liệu có ý nghĩa chung.
5. **Đặt mapping ở ranh giới.** Chuyển từ entity/mô hình nội bộ sang DTO tại use case, adapter hoặc query service phù hợp.
6. **Xác định quyền sở hữu và xác thực.** Làm rõ module nào chịu trách nhiệm về nguồn dữ liệu, quy tắc nghiệp vụ và điều kiện của hợp đồng.
7. **Kiểm tra tính nhất quán và bảo mật.** Bảo đảm snapshot phản ánh đúng thời điểm, không truyền trường nhạy cảm không cần thiết.
8. **Di chuyển caller và kiểm thử.** Cập nhật từng bên sử dụng, xác minh hành vi rồi loại bỏ API cũ khi không còn caller.

Không cần tạo thêm lớp ánh xạ nếu việc chuyển đổi quá đơn giản và không tạo ranh giới hữu ích. Có thể đặt constructor hoặc factory nhỏ tại use case. Điều quan trọng là logic chuyển đổi có nơi sở hữu rõ và không bị sao chép ở nhiều caller.

## 13. Kiểm thử hợp đồng dữ liệu

Sau khi thay API nhận entity bằng DTO nhỏ, hãy kiểm thử cả việc tạo dữ liệu và hành vi của bên nhận:

| Loại kiểm thử | Nội dung xác minh | Ví dụ |
|---|---|---|
| Unit test mapper/factory | Chỉ trường cần thiết được ánh xạ đúng | `Order` tạo ra email DTO với đúng người nhận, mã đơn và tổng tiền |
| Unit test bên nhận | Bên nhận xử lý đúng hợp đồng nhỏ | Sender nhận đúng subject/body và xử lý lỗi gửi |
| Contract test | Payload hoặc kiểu dữ liệu tuân thủ hợp đồng | Event `OrderConfirmed` có các trường bắt buộc và ý nghĩa đã định |
| Integration test | Ánh xạ, serialize và tích hợp hoạt động cùng nhau | DTO được chuyển thành payload đúng khi gửi qua message broker |
| Security test | Dữ liệu không cần thiết không bị lộ | Token thanh toán không xuất hiện trong email DTO hoặc log |

Một lợi ích quan trọng là unit test của sender không cần dựng cả `Order` và `Customer`. Nó chỉ cần tạo `OrderConfirmationEmail` với các giá trị liên quan. Nếu `Order` thêm trường nội bộ, test của sender vẫn không phải thay đổi.

Tránh kiểm thử bằng cách xác minh mapper gọi đúng getter nội bộ theo thứ tự cố định. Hãy kiểm tra giá trị đầu ra và hành vi có thể quan sát. Cách đó cho phép thay đổi cách biểu diễn entity mà vẫn giữ kiểm thử ổn định.

## 14. Ví dụ tổng hợp: báo cáo số đơn hoàn tất

Giả sử báo cáo khách hàng chỉ cần mã khách hàng, tên hiển thị và số đơn đã hoàn tất. Thiết kế hiện tại truyền toàn bộ `Customer` cùng danh sách `Order` cho `ReportService`. Báo cáo tự duyệt danh sách và đếm trạng thái.

Một hợp đồng đọc chuyên biệt có thể là:

```java
record CustomerOrderSummary(
    CustomerId customerId,
    String displayName,
    int completedOrderCount
) {}

interface CustomerReportQuery {
    CustomerOrderSummary getOrderSummary(CustomerId customerId);
}
```

Query service sở hữu việc tổng hợp dữ liệu từ nguồn phù hợp. `ReportService` chỉ nhận `CustomerOrderSummary` và định dạng báo cáo. Nếu schema `Order` thay đổi hoặc dữ liệu được chuyển sang kho phân tích, bên báo cáo vẫn làm việc với hợp đồng ổn định nếu ý nghĩa của các trường không đổi.

```mermaid
flowchart LR
    CustomerStore[(Customer data)] --> Query[CustomerReportQuery implementation]
    OrderStore[(Order data)] --> Query
    Query --> Summary[CustomerOrderSummary]
    Summary --> Report[ReportService]
```

Ví dụ này cũng cho thấy dữ liệu tối thiểu không nhất thiết phải được lấy từ một object duy nhất. Một projection có thể tổng hợp thông tin từ nhiều nguồn và trả đúng tập dữ liệu mà use case cần, giúp bên nhận không phụ thuộc vào các entity nguồn.

## Ghi nhớ

Hãy truyền dữ liệu theo nhu cầu thực tế của bên nhận. Một thành phần chỉ cần vài trường không nên mặc nhiên nhận toàn bộ đối tượng nghiệp vụ lớn, vì điều đó mở rộng phụ thuộc vào schema, quan hệ và dữ liệu không liên quan. Dùng tham số riêng cho ít giá trị độc lập, DTO hoặc value object cho nhóm dữ liệu có ý nghĩa, và aggregate khi bên nhận thực sự cần hành vi thuộc quyền sở hữu của nó. Đặt mapping, xác thực và quyền sở hữu rõ ràng; giữ snapshot nhất quán và giới hạn dữ liệu nhạy cảm. Kiểm thử hợp đồng giúp thay đổi mô hình nguồn mà không buộc các bên nhận không liên quan phải thay đổi.
