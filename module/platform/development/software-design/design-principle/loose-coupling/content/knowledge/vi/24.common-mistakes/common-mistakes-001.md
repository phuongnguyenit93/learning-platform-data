# Thêm interface cho mọi lớp mà không có mục tiêu cách ly rõ ràng

Interface là công cụ quan trọng để định nghĩa hợp đồng cộng tác và tách bên sử dụng khỏi implementation. Tuy nhiên, tạo một interface cho mọi class theo thói quen có thể làm codebase phức tạp hơn mà không giảm coupling thực tế. Một interface chỉ có một implementation, được đặt cạnh class và chuyển tiếp nguyên xi mọi method, đôi khi chỉ thêm một tầng phải đọc, đặt tên, cấu hình và kiểm thử.

Trong thiết kế liên kết lỏng, mục tiêu không phải tối đa hóa số interface. Mục tiêu là xác định nơi cần một hợp đồng ổn định để bảo vệ consumer khỏi chi tiết có khả năng thay đổi, tạo seam kiểm thử hoặc cho phép nhiều implementation thay thế nhau. Nếu không có mục tiêu cách ly cụ thể, một abstraction mới có thể trở thành indirection hình thức: dependency vẫn giữ nguyên về ngữ nghĩa, nhưng người đọc phải đi qua nhiều file hơn để hiểu luồng xử lý.

Bài học này giúp nhận diện interface proliferation và chọn đúng nơi cần abstraction. Ta sẽ xem xét volatility, ownership, consumer, khả năng thay thế, testability và chi phí vận hành; sau đó so sánh ví dụ Java có interface hình thức với thiết kế có port mang ý nghĩa. Một interface duy nhất vẫn có thể có giá trị nếu nó bảo vệ boundary quan trọng; ngược lại, nhiều implementation không tự động chứng minh rằng abstraction được đặt đúng.

Sau bài học này, bạn có thể:

- Nhận diện interface chỉ sao chép chữ ký của một class mà không tạo boundary có ý nghĩa.
- Phân biệt abstraction hữu ích với indirection không cần thiết.
- Đánh giá interface dựa trên consumer, lý do thay đổi, volatility và quyền sở hữu hợp đồng.
- Chọn constructor injection, port, strategy, adapter hoặc class trực tiếp theo nhu cầu thực tế.
- Refactor interface dư thừa mà vẫn giữ khả năng kiểm thử và thay thế cần thiết.
- Đặt tiêu chí để biết khi nào một abstraction mới tạo ra lợi ích đáng kể.

## 1. Interface giải quyết vấn đề gì?

Interface mô tả một tập hành vi mà bên sử dụng có thể dựa vào mà không cần biết class nào thực hiện. Nó hữu ích khi một boundary cần ổn định trong khi implementation có thể thay đổi độc lập.

Ví dụ, use case cần gửi thông báo nhưng không cần biết thông báo được gửi qua email, SMS hay một nhà cung cấp khác:

```java
public interface NotificationGateway {
    void send(Notification notification);
}
```

Các adapter có thể triển khai hợp đồng:

```java
final class EmailNotificationAdapter implements NotificationGateway {
    @Override
    public void send(Notification notification) {
        // Chuyển Notification sang request của email provider.
    }
}

final class SmsNotificationAdapter implements NotificationGateway {
    @Override
    public void send(Notification notification) {
        // Chuyển Notification sang request của SMS provider.
    }
}
```

Use case phụ thuộc vào capability `NotificationGateway`; chi tiết provider được giữ trong adapter. Đây là một seam có mục tiêu: đổi provider hoặc dùng fake trong test mà không sửa logic nghiệp vụ.

Interface có thể có giá trị ngay cả khi hiện tại chỉ có một implementation. Điều quan trọng là có boundary thực sự cần bảo vệ, chẳng hạn application port tách khỏi infrastructure adapter, public API của thư viện hoặc một contract cần được kiểm thử độc lập. Số lượng implementation không phải tiêu chí duy nhất.

## 2. Interface proliferation là gì?

Interface proliferation xảy ra khi dự án tạo quá nhiều interface mà không có nhu cầu cách ly tương ứng. Một pattern thường gặp:

```java
public interface CustomerNameFormatter {
    String format(Customer customer);
}

public class CustomerNameFormatterImpl implements CustomerNameFormatter {
    @Override
    public String format(Customer customer) {
        return customer.firstName() + " " + customer.lastName();
    }
}
```

Nếu chỉ có một implementation, không có consumer độc lập nào cần hợp đồng này, không có khả năng thay thế hoặc kiểm thử riêng, interface có thể chỉ lặp lại chữ ký của class.

Một số dấu hiệu:

- Mỗi class đều có một interface cùng tên với hậu tố `Impl` dù không có boundary rõ.
- Interface và implementation luôn thay đổi cùng nhau trong cùng một PR.
- Interface chỉ có một consumer nằm ngay cạnh implementation và không có nhu cầu thay thế.
- Không có khác biệt ngữ nghĩa giữa contract và class cụ thể.
- Mỗi lần đọc một lời gọi phải mở thêm file interface rồi mới tới implementation.
- Cấu hình dependency injection chỉ để ánh xạ một interface sang một class duy nhất mà không có lợi ích về ownership hoặc test.
- Unit test mock interface theo từng method nội bộ nhưng không kiểm tra hợp đồng có ý nghĩa.

Những dấu hiệu này là lý do để xem xét, không phải luật cứng. Một interface với một implementation vẫn có thể bảo vệ một boundary quan trọng; nhiều implementation cũng có thể chia sẻ một interface quá rộng hoặc sai semantics.

## 3. Indirection không đồng nghĩa với loose coupling

Indirection là thêm một lớp trung gian giữa caller và implementation. Nó có thể giúp thay thế implementation, nhưng bản thân số tầng trung gian không đo được mức coupling.

```mermaid
flowchart LR
    Caller[Caller] --> Interface[Interface]
    Interface --> Impl[Implementation]
```

Nếu interface chỉ phản chiếu toàn bộ method của implementation và caller vẫn phụ thuộc vào các kiểu dữ liệu, semantics hoặc lifecycle riêng của class cụ thể, coupling vẫn còn. Người đọc chỉ phải đi qua thêm một file.

Một abstraction có ích khi nó làm ít nhất một việc có thể giải thích:

- Giữ consumer khỏi biết implementation cụ thể hoặc vendor type.
- Định nghĩa capability theo ngôn ngữ của consumer/domain.
- Giới hạn public surface và che giấu chi tiết thay đổi thường xuyên.
- Cho phép nhiều implementation thực sự có thể thay thế theo cùng contract.
- Tạo seam để kiểm thử hành vi của consumer độc lập với hạ tầng.
- Xác định ownership của hợp đồng ở phía phù hợp.

Nếu không thể nêu được lợi ích nào, hãy cân nhắc dùng class trực tiếp cho tới khi xuất hiện nhu cầu thật.

## 4. Ví dụ: interface hình thức cho class đơn giản

Giả sử một lớp chuyển đổi trạng thái đơn hàng sang nhãn hiển thị:

```java
public interface OrderLabelFormatter {
    String format(OrderStatus status);
}

public final class DefaultOrderLabelFormatter implements OrderLabelFormatter {
    @Override
    public String format(OrderStatus status) {
        return switch (status) {
            case DRAFT -> "Bản nháp";
            case CONFIRMED -> "Đã xác nhận";
            case CANCELLED -> "Đã hủy";
        };
    }
}
```

Nếu ứng dụng chỉ có một cách định dạng, formatter không phải boundary giữa nghiệp vụ và hạ tầng, không có plugin hoặc locale strategy, và không có consumer độc lập cần hợp đồng này, có thể dùng class trực tiếp:

```java
public final class OrderLabelFormatter {
    public String format(OrderStatus status) {
        return switch (status) {
            case DRAFT -> "Bản nháp";
            case CONFIRMED -> "Đã xác nhận";
            case CANCELLED -> "Đã hủy";
        };
    }
}
```

Caller vẫn có thể inject class qua constructor. Dependency injection không bắt buộc phải đi qua interface:

```java
final class OrderViewService {
    private final OrderLabelFormatter formatter;

    OrderViewService(OrderLabelFormatter formatter) {
        this.formatter = formatter;
    }
}
```

Nếu sau này cần định dạng theo locale hoặc theo kênh, có thể tạo abstraction khi contract và các biến thể đã rõ. Không cần tạo trước một interface chỉ để dự đoán mọi khả năng tương lai.

## 5. Khi nào interface một implementation vẫn có giá trị?

Đếm implementation là cách đánh giá quá đơn giản. Một interface chỉ có một implementation vẫn có thể đúng nếu nó đặt ở một boundary có lý do độc lập.

Ví dụ, application sở hữu port:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

Hiện tại chỉ có `JpaOrderRepository`, nhưng interface bảo vệ application khỏi ORM và database. Unit test có thể dùng fake repository; adapter có thể được thay bằng implementation khác; hợp đồng thuộc về phía use case cần khả năng lưu/đọc order.

Một ví dụ khác là public API của một thư viện được nhiều ứng dụng tiêu thụ. Dù chỉ có một implementation, interface có thể là contract ổn định qua nhiều phiên bản và nhiều consumer.

Vì vậy, hãy hỏi “interface này bảo vệ ai khỏi điều gì?” thay vì chỉ hỏi “có bao nhiêu implementation?”. Nếu câu trả lời là “application không phải biết JPA”, “consumer không phải biết SDK vendor” hoặc “plugin tuân theo capability này”, abstraction có mục tiêu.

## 6. Đánh giá theo consumer và quyền sở hữu

Abstraction nên được thiết kế từ nhu cầu của bên sử dụng. Một interface có ích khi mô tả đúng capability mà consumer cần, không phải khi nó chỉ sao chép class provider.

Hãy xác định:

- Ai gọi interface này?
- Consumer cần hoàn thành nhiệm vụ gì?
- Consumer có cần toàn bộ method của implementation hay chỉ một phần nhỏ?
- Ai sở hữu semantics và có quyền thay đổi contract?
- Implementation có thể thay đổi độc lập với consumer không?
- Consumer có cần chạy mà không có framework hoặc hạ tầng thật không?

Ví dụ, `VendorCustomerClient` có nhiều method như `fetchRawCustomer`, `refreshToken`, `getVendorStatus` và `downloadAuditPayload`. Use case chỉ cần lấy thông tin khách hàng. Nếu application phụ thuộc trực tiếp vào interface phản chiếu SDK, abstraction chưa giảm coupling. Một port nhỏ hơn có thể là:

```java
public interface CustomerDirectory {
    Optional<CustomerProfile> findProfile(CustomerId id);
}
```

Adapter vendor chuyển đổi dữ liệu và lỗi sang contract của application. Consumer không cần biết token, raw payload hoặc trạng thái nội bộ của vendor.

## 7. Interface nên diễn đạt capability, không phải tên class

Một interface hữu ích thể hiện điều caller muốn làm. Tên `IOrderService`, `OrderServiceInterface` hoặc `OrderServiceContract` thường chỉ lặp lại tên implementation mà không nói rõ capability.

Tên có ý nghĩa hơn có thể là:

- `OrderRepository`: capability lưu và truy vấn order.
- `PaymentAuthorizer`: capability xác thực khoản thanh toán.
- `ShippingQuoteProvider`: capability lấy báo giá vận chuyển.
- `Clock`: capability cung cấp thời gian hiện tại.
- `NotificationGateway`: capability gửi thông báo.

Không cần ép mọi interface theo một hậu tố. Tên nên phản ánh vai trò trong ngôn ngữ của consumer. Một interface tên tốt giúp người đọc hiểu vì sao boundary tồn tại mà không phải mở implementation.

## 8. Abstraction quá rộng vẫn tạo coupling

Tạo interface không bảo đảm contract nhỏ hoặc ổn định. Ví dụ:

```java
public interface CustomerService {
    Customer loadEntity(String id);
    void saveEntity(Customer customer);
    void sendWelcomeEmail(Customer customer);
    void exportRawVendorData(String id);
    void rebuildSearchIndex(String id);
    void refreshVendorToken();
}
```

Interface gom nhiều capability và lý do thay đổi. Consumer chỉ cần đọc profile nhưng vẫn nhìn thấy API email, search, vendor token và export. Khi thêm một method hoặc thay đổi semantics, nhiều consumer có thể bị ảnh hưởng.

Hãy chia theo nhu cầu thực sự của caller:

```java
public interface CustomerReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}

public interface CustomerWriter {
    void updateContactDetails(CustomerId id, ContactDetails details);
}

public interface WelcomeNotifier {
    void sendWelcome(CustomerId id);
}
```

Không nên tách nhỏ máy móc mỗi method thành một interface. Chỉ chia khi các nhóm consumer, quyền sở hữu hoặc lý do thay đổi khác nhau. Nếu các method luôn được dùng và thay đổi cùng nhau, một contract gọn có thể phù hợp hơn.

## 9. Interface hình thức làm tăng chi phí ở đâu?

Mỗi abstraction có chi phí vòng đời:

- Một file/type mới cần đặt tên, tài liệu và owner.
- Người đọc phải lần theo interface tới implementation.
- Dependency injection cần mapping hoặc qualifier nếu có nhiều candidate.
- Refactor có thể phải cập nhật interface và class dù semantics không đổi.
- Test có thể mock thêm một abstraction không có contract độc lập.
- Package API lớn hơn và có thể tạo thêm điểm phụ thuộc.
- Người mới phải học thêm cấu trúc mà không nhận được lợi ích tương ứng.

Chi phí nhỏ khi interface bảo vệ boundary quan trọng. Nhưng khi áp dụng cho hàng trăm class thuần nội bộ, tổng chi phí tìm kiếm, wiring và bảo trì có thể đáng kể.

Một interface hình thức còn có thể tạo cảm giác rằng implementation đã thay thế được, trong khi thực tế consumer vẫn phụ thuộc vào semantics riêng, kiểu trả về cụ thể hoặc thứ tự gọi method của implementation.

## 10. Đánh giá volatility trước khi tạo abstraction

Volatility là khả năng một chi tiết thay đổi theo thời gian. Một abstraction thường đáng cân nhắc khi nó che giấu một phần có khả năng biến động cao so với consumer.

Ví dụ:

| Chi tiết | Khả năng thay đổi | Abstraction có thể hữu ích khi |
|---|---|---|
| Quy tắc nghiệp vụ nội bộ ổn định | Thấp | Consumer cùng owner và thay đổi cùng nhau; class trực tiếp có thể đủ |
| Payment provider SDK | Cao hơn | Nhiều provider hoặc SDK có thể thay; adapter/port giúp cách ly |
| Clock hệ thống | Có thể cần điều khiển trong test | Logic phụ thuộc thời gian cần `Clock` hoặc time source |
| DTO nội bộ chỉ dùng trong một class | Thấp | Không có consumer độc lập; interface thường không cần |
| Public API của thư viện | Cần ổn định qua release | Interface/contract có thể bảo vệ consumer |
| Chính sách lựa chọn strategy | Có thể mở rộng theo nghiệp vụ | Interface strategy có thể mô hình hóa biến thể thực sự |

Không phải mọi thứ có thể thay đổi đều cần interface. Nếu thay đổi hiếm, có phạm vi nhỏ và chi phí sửa thấp, abstraction có thể không đáng giá. Nếu thay đổi thường xuyên, ảnh hưởng nhiều consumer hoặc cần rollout độc lập, seam có thể đem lại lợi ích lớn.

## 11. Đừng nhầm Dependency Injection với interface bắt buộc

Dependency Injection là cách cung cấp dependency từ bên ngoài object. Interface là một cách định nghĩa hợp đồng; hai khái niệm liên quan nhưng không đồng nhất.

Có thể inject class cụ thể:

```java
final class InvoiceNumberGenerator {
    String nextNumber() {
        // Quy tắc tạo số hóa đơn nội bộ.
        return "INV-" + UUID.randomUUID();
    }
}

final class IssueInvoice {
    private final InvoiceNumberGenerator numbers;

    IssueInvoice(InvoiceNumberGenerator numbers) {
        this.numbers = numbers;
    }
}
```

Nếu generator là một implementation ổn định, không có nhu cầu thay thế độc lập và không cần mô phỏng khác semantics, constructor injection class trực tiếp vẫn rõ ràng và dễ test. Test có thể dùng generator thật nếu nó thuần và xác định, hoặc inject một `Clock`/ID source nếu phần tạo ID cần điều khiển.

Khi cần biến thể thật sự, có thể chuyển sang interface. Không nên tạo interface chỉ vì framework DI có thể bind interface với implementation; Spring, Guice hoặc container khác đều có thể inject class cụ thể.

## 12. Đừng dùng interface chỉ để mock mọi dependency

Một lập luận thường gặp là “cần interface để mock trong unit test”. Nhưng mockability không phải mục tiêu kiến trúc duy nhất. Nhiều class thuần Java có thể được tạo trực tiếp, hoặc test có thể kiểm tra hành vi qua một collaborator nhỏ mà không cần thêm interface vào mọi class.

Hãy xem dependency có thực sự là boundary không:

- Nếu nó truy cập database, mạng, filesystem hoặc thời gian bên ngoài, một port có thể giúp cách ly.
- Nếu nó là value object hoặc helper thuần, class trực tiếp thường đủ.
- Nếu nó chứa quy tắc nghiệp vụ cùng use case và thay đổi cùng nhau, mock có thể làm test bỏ qua logic cần kiểm tra.
- Nếu cần mô phỏng một giá trị, có thể dùng fixture/fake đơn giản thay vì tạo interface tổng quát.

Test nên kiểm tra hợp đồng và kết quả có ý nghĩa. Nếu mock một class chỉ để xác minh từng method nội bộ được gọi theo thứ tự, có thể test đang gắn chặt vào implementation.

## 13. Ví dụ: class thuần có thể kiểm thử trực tiếp

Giả sử `ShippingCostCalculator` là một class thuần, không gọi mạng hoặc database:

```java
public final class ShippingCostCalculator {
    public Money calculate(Weight weight, Distance distance) {
        return weight.multiply(100).add(distance.multiply(20));
    }
}
```

Không cần tạo `ShippingCostCalculator` interface chỉ để test. Có thể test trực tiếp quy tắc:

```java
@Test
void calculatesShippingCostFromWeightAndDistance() {
    ShippingCostCalculator calculator = new ShippingCostCalculator();

    Money cost = calculator.calculate(Weight.kg(2), Distance.km(5));

    assertEquals(Money.of(300), cost);
}
```

Nếu sau này có hai chính sách tính phí theo loại dịch vụ, có thể tạo một abstraction như `ShippingPricingPolicy` với contract biểu diễn sự khác nhau. Interface mới khi đó mô hình hóa một biến thể nghiệp vụ, không chỉ sao chép tên class hiện tại.

## 14. Ví dụ: interface có mục tiêu cách ly rõ ràng

Ngược lại, `PaymentGateway` là boundary hợp lý vì ứng dụng cần tách khỏi nhà cung cấp và cần kiểm thử lỗi thanh toán mà không tạo giao dịch thật.

```java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

Application service phụ thuộc vào port:

```java
final class PayForOrder {
    private final PaymentGateway payments;

    PayForOrder(PaymentGateway payments) {
        this.payments = payments;
    }

    PaymentResult execute(Order order) {
        return payments.charge(PaymentRequest.from(order));
    }
}
```

Adapter triển khai hợp đồng bằng SDK của nhà cung cấp. Unit test dùng fake/stub để mô phỏng accepted, declined, timeout và outcome unknown. Interface có mục tiêu rõ: application không biết SDK, test không gọi hệ thống ngoài và implementation có thể thay thế trong cấu hình.

## 15. Interface và Strategy: cần có biến thể thực sự

Strategy pattern dùng interface để biểu diễn một họ thuật toán hoặc chính sách có thể thay thế:

```java
public interface DiscountPolicy {
    Money discountFor(Cart cart);
}
```

Các implementation có thể là `SeasonalDiscountPolicy`, `LoyaltyDiscountPolicy` hoặc `NoDiscountPolicy`. Consumer chọn policy theo cấu hình hoặc ngữ cảnh nghiệp vụ.

Strategy có giá trị khi:

- Các thuật toán là biến thể của cùng một capability.
- Consumer có lý do chọn hoặc thay policy.
- Các implementation tuân thủ cùng contract và semantics.
- Có thể thêm strategy mà không sửa logic điều phối chính.

Nếu chỉ có một công thức cố định và không có nhu cầu thay đổi độc lập, interface strategy có thể là quá sớm. Khi xuất hiện biến thể thực tế, refactor từ class trực tiếp sang Strategy thường vẫn thực hiện được nếu ranh giới được giữ gọn.

## 16. Interface không tự động tạo khả năng thay thế

Hai implementation cùng `implements` một interface chưa chắc có thể thay thế an toàn. Chúng cần tuân thủ cùng hợp đồng về tiền điều kiện, hậu điều kiện, invariant và lỗi.

Ví dụ:

```java
public interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
}
```

Một implementation trả `Optional.empty()` khi không tìm thấy; implementation khác ném exception. Một implementation trả snapshot bất biến; implementation khác trả entity mutable được quản lý bởi persistence context. Nếu những khác biệt này không được quy định, consumer vẫn phải biết implementation cụ thể.

Khi tạo interface, hãy định nghĩa semantics và contract test. Nếu không có cam kết chung, interface có thể chỉ gom các class có chữ ký giống nhau nhưng hành vi không tương thích.

## 17. Chi phí của interface và abstraction theo tầng

Một số codebase tạo nhiều tầng:

```text
OrderService
  -> OrderServiceInterface
      -> OrderServiceImpl
          -> OrderRepositoryInterface
              -> OrderRepositoryImpl
```

Không phải cấu trúc nhiều tầng luôn sai. Nhưng mỗi tầng cần có vai trò: application contract, use case implementation, persistence port và adapter có thể là các boundary khác nhau. Nếu `OrderServiceInterface` chỉ lặp lại mọi method của `OrderServiceImpl` và không có consumer độc lập, nó có thể không tạo giá trị.

Hãy đánh giá từng abstraction:

- Có ai ngoài implementation sử dụng contract không?
- Contract có ổn định hơn implementation không?
- Nó có che giấu framework/vendor hoặc chi tiết lưu trữ không?
- Nó có tạo khả năng test hoặc thay thế cần thiết không?
- Có thể loại bỏ một tầng mà không làm mất boundary quan trọng không?

Đừng gộp tất cả abstraction chỉ để giảm file. Port và adapter có thể cần thiết dù tên method gần giống nhau vì chúng thuộc hai phía khác nhau và thực hiện chuyển đổi semantics.

## 18. Đánh giá bằng thay đổi thực tế

Một cách tốt để biết interface có ích là thử mô phỏng một thay đổi có khả năng xảy ra:

- Thay implementation database nhưng giữ use case.
- Thêm nhà cung cấp payment.
- Thay cách tạo ID hoặc nguồn thời gian trong test.
- Chuyển từ email provider này sang provider khác.
- Đổi một thuật toán có nhiều policy.

Quan sát xem thay đổi cần sửa những package nào. Nếu chỉ adapter thay đổi và consumer vẫn hoạt động qua contract, interface đang bảo vệ boundary. Nếu interface, implementation và mọi consumer luôn sửa cùng nhau, abstraction có thể không tách được lý do thay đổi.

Không nên tạo hai implementation giả chỉ để chứng minh rằng interface có thể có nhiều implementation. Hãy dùng thay đổi có ý nghĩa hoặc test thực tế để đánh giá lợi ích.

## 19. Cách quyết định có nên tạo interface

Trước khi tạo interface, trả lời các câu hỏi:

1. **Consumer:** ai cần sử dụng capability này?
2. **Boundary:** consumer cần được cách ly khỏi chi tiết nào?
3. **Volatility:** implementation hoặc provider có khả năng thay đổi độc lập không?
4. **Ownership:** ai nên sở hữu hợp đồng và có quyền tiến hóa nó?
5. **Substitution:** có nhiều implementation hoặc test double hợp lệ có thể thay thế không?
6. **Semantics:** có thể định nghĩa hành vi chung, lỗi và invariant không?
7. **Cost:** lợi ích có lớn hơn chi phí thêm type, wiring và indirection không?

Nếu chưa có câu trả lời rõ, có thể giữ class trực tiếp và quan sát nhu cầu. Khi một seam thật sự xuất hiện, tạo interface lúc đó với hiểu biết tốt hơn về consumer và contract.

## 20. Ma trận quyết định thực tế

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Class thuần, ổn định, một consumer nội bộ | Class trực tiếp | Không có boundary cần bảo vệ |
| Adapter database hoặc HTTP | Port/interface ở phía consumer | Cách ly hạ tầng và tạo seam test |
| Nhiều thuật toán cùng capability | Strategy interface | Consumer có thể chọn policy thay thế |
| Public contract của thư viện | Interface hoặc API contract phù hợp | Nhiều consumer cần ổn định qua version |
| Helper nhỏ chỉ gom vài phép tính | Class hoặc function trực tiếp | Interface thường chỉ thêm indirection |
| Nguồn thời gian cần điều khiển trong test | `Clock` hoặc time abstraction | Có nhu cầu test deterministic cụ thể |
| Một class có nhiều lý do thay đổi | Chia trách nhiệm trước, rồi xác định port nếu cần | Interface đơn lẻ không sửa được SRP |
| Nhiều implementation nhưng semantics khác nhau | Tách contract hoặc làm rõ semantics | Không thể thay thế an toàn chỉ vì chung chữ ký |

Ma trận là gợi ý. Quyết định cuối cùng cần dựa trên kiến trúc, ownership và cách hệ thống thực sự thay đổi.

## 21. Refactor từ interface hình thức về class trực tiếp

Nếu một interface không còn mang lại lợi ích, có thể loại bỏ nó theo các bước:

1. Xác định mọi consumer và implementation đang dùng interface.
2. Kiểm tra interface có phải public contract hoặc boundary của module khác không.
3. Xác nhận không có implementation thay thế được sử dụng hoặc được cam kết hỗ trợ.
4. Đưa dependency của consumer về class cụ thể qua constructor.
5. Xóa mapping DI không còn cần thiết.
6. Chuyển test từ mock interface sang class thật hoặc test double phù hợp.
7. Chạy unit/integration tests và kiểm tra API công khai của module.
8. Xóa interface khi không còn consumer hoặc compatibility requirement.

Không xóa interface công khai đang được consumer bên ngoài sử dụng chỉ vì hiện tại repository có một implementation. Trong trường hợp đó, cần xem xét versioning, deprecation và migration.

## 22. Refactor từ class trực tiếp sang interface khi seam đã rõ

Ngược lại, nếu một class bắt đầu tạo coupling, có thể tạo port:

1. Xác định dependency cụ thể đang làm consumer biết chi tiết nào.
2. Viết contract theo capability consumer cần, không sao chép toàn bộ API implementation.
3. Đưa kiểu vendor/framework ra khỏi chữ ký contract nếu không thuộc ngôn ngữ của consumer.
4. Cho implementation hiện tại triển khai contract và đặt nó ở adapter phù hợp.
5. Inject contract vào consumer qua constructor.
6. Tạo fake/stub có semantics đại diện cho unit test.
7. Viết contract/integration test để bảo vệ mapping và hành vi thật.
8. Thêm architecture rule nếu cần ngăn consumer import implementation trực tiếp.

Refactor nên có ví dụ thay đổi cụ thể làm bằng chứng. Không cần tạo abstraction cho mọi class “phòng khi” một ngày nào đó có implementation thứ hai.

## 23. Những dấu hiệu abstraction đang quá mức

Hãy xem xét lại nếu:

- Interface và implementation luôn thay đổi cùng nhau.
- Interface chỉ đổi tên class và sao chép toàn bộ chữ ký.
- Mọi interface đều có đúng một `Impl` nhưng không có boundary hoặc consumer độc lập.
- Một method được bọc qua nhiều interface mà semantics không thay đổi.
- Developer phải tìm qua nhiều file chỉ để hiểu một phép tính đơn giản.
- DI configuration phức tạp hơn logic mà nó đang lắp ghép.
- Interface được tạo chỉ vì guideline nội bộ yêu cầu “mỗi class phải có interface”.
- Không thể mô tả interface bảo vệ consumer khỏi volatility nào.
- Các implementation không thể thay thế nhau vì contract không định nghĩa behavior.

Khi gặp dấu hiệu, không nên xóa hàng loạt. Đánh giá từng boundary và giữ lại những abstraction có giá trị rõ ràng.

## 24. Những dấu hiệu đang thiếu abstraction

Ngược lại, có thể cần tạo interface/port nếu:

- Use case phụ thuộc trực tiếp vào SDK, database driver hoặc framework adapter.
- Consumer cần nhiều implementation theo môi trường hoặc policy.
- Test phải gọi mạng/database thật dù đang kiểm tra logic caller.
- Thay provider buộc sửa nhiều module nghiệp vụ.
- Public API làm lộ class nội bộ hoặc kiểu vendor.
- Consumer cần một capability nhỏ nhưng implementation cung cấp API quá rộng.
- Dependency cần được thay thế bằng fake/stub có semantics rõ.

Không nên giải quyết bằng một interface tổng quát cho toàn bộ dependency. Tạo abstraction nhỏ theo capability và quyền sở hữu phù hợp.

## 25. Ví dụ tổng hợp: định dạng hóa đơn

Một module có `InvoicePdfFormatter` chỉ dùng để chuyển invoice thành PDF. Ban đầu chỉ có một cách render và class không gọi hạ tầng ngoài. Tạo `InvoicePdfFormatter` interface cùng `DefaultInvoicePdfFormatter` implementation có thể là indirection chưa cần thiết.

Sau đó, sản phẩm cần hai engine: một engine tạo PDF có font nhúng và một engine tối ưu dung lượng. Lúc này, một strategy contract có ý nghĩa:

```java
public interface InvoiceRenderer {
    RenderedInvoice render(Invoice invoice, RenderOptions options);
}
```

```java
final class EmbeddedFontRenderer implements InvoiceRenderer {
    @Override
    public RenderedInvoice render(Invoice invoice, RenderOptions options) {
        // Render với font nhúng.
        return ...;
    }
}

final class CompactPdfRenderer implements InvoiceRenderer {
    @Override
    public RenderedInvoice render(Invoice invoice, RenderOptions options) {
        // Render tối ưu dung lượng.
        return ...;
    }
}
```

Consumer chọn renderer theo yêu cầu đã được định nghĩa. Contract cần quy định page size, font, metadata, lỗi và chất lượng output. Hai implementation cần cùng tuân thủ semantics chung; nếu engine có capability khác biệt, có thể cần option/capability riêng thay vì giả định chúng hoàn toàn tương đương.

Ví dụ này cho thấy abstraction có thể được thêm khi nhu cầu xuất hiện. Không cần dự đoán mọi engine từ đầu; cũng không nên trì hoãn khi nhiều biến thể thực sự đã làm consumer phụ thuộc vào implementation cụ thể.

## 26. Đánh giá chất lượng interface bằng contract test

Nếu interface được tạo để nhiều implementation thay thế, contract test nên kiểm tra các quy tắc mà mọi implementation phải giữ:

- Tiền điều kiện đầu vào.
- Kết quả/hậu điều kiện.
- Invariant và trạng thái sau thao tác.
- Lỗi và cách biểu diễn absence.
- Idempotency, ordering hoặc consistency nếu được cam kết.
- Quy tắc tài nguyên/lifecycle nếu caller phụ thuộc.

Ví dụ, hai `InvoiceRenderer` phải trả output có metadata và tổng tiền đúng; chúng có thể khác kích thước file hoặc thời gian xử lý nếu đó là điểm khác biệt được công bố. Contract test không nên buộc hai implementation có cùng chi tiết nội bộ hoặc cùng hiệu năng nếu contract không cam kết.

Nếu không thể viết một contract chung có ý nghĩa, có thể hai class không thuộc cùng một abstraction. Đừng ép chúng vào một interface chỉ vì tên method tương tự.

## 27. Trade-off: abstraction sớm và abstraction muộn

| Cách tiếp cận | Lợi ích | Rủi ro |
|---|---|---|
| Tạo interface quá sớm | Có sẵn seam nếu biến thể xuất hiện | Dự đoán sai contract, thêm indirection và chi phí bảo trì |
| Chờ đến khi có nhu cầu | Contract dựa trên consumer và thay đổi thật | Có thể cần refactor nhiều caller nếu dependency đã lan rộng |
| Tạo interface ở boundary có volatility rõ | Cách ly thay đổi và testability | Cần duy trì contract và adapter |
| Không tạo interface dù dependency đã lan rộng | Ít file và ít wiring ban đầu | Consumer phụ thuộc implementation, thay đổi lan rộng |

Không có quy tắc “luôn interface trước” hoặc “chỉ tạo interface khi có hai implementation”. Chọn thời điểm dựa trên chi phí thay đổi, số consumer, ownership và khả năng thay thế cần thiết.

## 28. Quy trình quyết định và rà soát interface

Trước khi thêm hoặc giữ một interface, hãy thực hiện:

1. **Nêu mục tiêu cách ly.** Chi tiết nào cần được che khỏi consumer?
2. **Xác định consumer và owner.** Ai dùng contract, ai chịu trách nhiệm tiến hóa nó?
3. **Xác định volatility.** Implementation, vendor hoặc policy có lý do thay đổi độc lập không?
4. **Thu hẹp capability.** Consumer thực sự cần method và kiểu dữ liệu nào?
5. **Kiểm tra semantics.** Có thể mô tả hành vi chung và các implementation thay thế an toàn không?
6. **So sánh chi phí.** Indirection, wiring, file và test tăng thêm có đáng với lợi ích không?
7. **Chọn cơ chế phù hợp.** Class trực tiếp, port, strategy, adapter, factory hoặc registry.
8. **Kiểm thử boundary.** Dùng fake/stub và contract test nếu đó là mục tiêu.
9. **Bảo vệ hướng phụ thuộc.** Thêm architecture rule nếu consumer không được import implementation.
10. **Rà soát khi bối cảnh đổi.** Khi số consumer, implementation hoặc volatility thay đổi, đánh giá contract lại.

## Ghi nhớ

Thêm interface cho mọi class không tự động làm hệ thống liên kết lỏng. Interface có giá trị khi bảo vệ một consumer khỏi chi tiết biến động, định nghĩa capability do owner phù hợp quản lý, cho phép implementation thay thế theo contract hoặc tạo seam kiểm thử có ý nghĩa. Với class thuần, ổn định và không có boundary độc lập, inject class trực tiếp thường đơn giản và rõ hơn. Đánh giá theo consumer, volatility, semantics, ownership và chi phí thay đổi; không chỉ đếm số implementation. Tránh interface phản chiếu toàn bộ class, abstraction quá rộng và mock khóa chi tiết nội bộ. Khi cần cách ly, tạo port/strategy/adapter hẹp, kiểm tra contract và giữ implementation cụ thể sau boundary. Khi interface không còn bảo vệ điều gì, cân nhắc loại bỏ có kiểm soát. Thiết kế tốt chọn đúng nơi cần hợp đồng, không tối đa hóa số lượng hợp đồng.
