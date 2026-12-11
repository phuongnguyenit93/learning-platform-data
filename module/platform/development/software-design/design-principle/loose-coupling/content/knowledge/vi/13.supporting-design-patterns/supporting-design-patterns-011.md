# Đánh giá liên kết được giảm và chi phí mới của từng mẫu thiết kế

Các mẫu thiết kế thường được giới thiệu như cách giảm liên kết giữa các thành phần. Tuy nhiên, một mẫu thiết kế hiếm khi loại bỏ hoàn toàn phụ thuộc. Nó thường **chuyển phụ thuộc sang một hợp đồng, đối tượng trung gian, cơ chế cấu hình hoặc quy trình phối hợp khác**. Nhờ đó, một loại thay đổi trở nên ít ảnh hưởng hơn, nhưng hệ thống cũng có thêm cấu trúc và chi phí cần quản lý.

Ví dụ, Adapter giúp mã nghiệp vụ không phụ thuộc trực tiếp vào SDK của nhà cung cấp, nhưng tạo thêm lớp chuyển đổi cần kiểm thử. Observer giảm việc publisher gọi trực tiếp từng subscriber, nhưng làm luồng xử lý phân tán và khó theo dõi hơn. Strategy giúp thay thuật toán mà không sửa lớp sử dụng, nhưng cần quản lý lựa chọn và vòng đời strategy.

Trong module thiết kế phần mềm về liên kết lỏng, mục tiêu là giảm tác động dây chuyền khi chi tiết triển khai thay đổi trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Vì vậy, đánh giá một mẫu cần nhìn cả **loại liên kết được giảm** lẫn **chi phí mới được đưa vào**. Sau bài học, người học có thể so sánh các mẫu hỗ trợ liên kết lỏng, nhận diện trade-off, chọn mẫu theo nguồn thay đổi thực tế và tránh thêm abstraction không tạo ra lợi ích tương xứng.

## 1. Mẫu thiết kế chuyển đổi phụ thuộc như thế nào?

Một thành phần có thể phụ thuộc vào thành phần khác theo nhiều cách:

- **Liên kết lúc biên dịch:** mã nguồn biết tên lớp, interface, kiểu dữ liệu hoặc package cụ thể.
- **Liên kết dữ liệu:** hai bên cùng phụ thuộc vào cấu trúc entity, schema hoặc định dạng message.
- **Liên kết thời gian chạy:** thành phần biết cách gọi, thứ tự gọi, trạng thái hoặc giao thức của thành phần khác.
- **Liên kết thời gian và thứ tự:** bên gọi phải biết khi nào thành phần kia sẵn sàng, sự kiện đến trước hay sau, hoặc phải chờ phản hồi.
- **Liên kết triển khai:** nhiều thành phần phải dùng cùng phiên bản, cấu hình hoặc phát hành cùng nhau.
- **Liên kết trách nhiệm:** nhiều nơi cùng sở hữu một quy tắc hoặc trạng thái nên thay đổi phải phối hợp nhiều bên.

Một mẫu có thể giảm một loại liên kết nhưng làm tăng loại khác. Chẳng hạn, Observer giảm liên kết trực tiếp giữa publisher và subscriber ở mức mã nguồn, nhưng tăng liên kết về schema sự kiện, thứ tự xử lý và khả năng giao nhận. Facade giảm số subsystem mà client cần biết, nhưng có thể tập trung nhiều trách nhiệm vào một lớp điều phối.

Do đó, không nên đánh giá mẫu chỉ bằng số lượng interface hoặc số lớp. Cần hỏi: thay đổi nào sẽ ít lan truyền hơn, ai phải biết hợp đồng mới, và việc vận hành/kiểm thử trở nên khó hơn ở đâu?

## 2. Adapter: tách consumer khỏi API của nhà cung cấp

Adapter chuyển đổi một interface mà hệ thống cần sang interface mà một thư viện hoặc dịch vụ bên ngoài cung cấp. Nó hữu ích khi mã nghiệp vụ đang phụ thuộc vào kiểu dữ liệu, exception hoặc quy ước của một nhà cung cấp.

### Trước khi dùng Adapter

```java
class CheckoutService {
    private final VendorPayClient client;

    CheckoutService(VendorPayClient client) {
        this.client = client;
    }

    PaymentResult checkout(String orderId, long amount) {
        VendorPayResponse response = client.charge(
            new VendorPayRequest(orderId, amount, "VND")
        );
        if (response.code().equals("00")) {
            return PaymentResult.approved(response.reference());
        }
        return PaymentResult.rejected(response.message());
    }
}
```

`CheckoutService` biết `VendorPayClient`, request, response và mã trạng thái riêng. Khi đổi nhà cung cấp, logic checkout có thể phải sửa.

### Sau khi đặt Adapter ở ranh giới

```java
interface PaymentPort {
    PaymentResult charge(PaymentRequest request);
}

record PaymentRequest(String orderId, long amountInVnd) {}

class VendorPayAdapter implements PaymentPort {
    private final VendorPayClient client;

    VendorPayAdapter(VendorPayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        VendorPayResponse response = client.charge(
            new VendorPayRequest(
                request.orderId(), request.amountInVnd(), "VND"
            )
        );
        return response.code().equals("00")
            ? PaymentResult.approved(response.reference())
            : PaymentResult.rejected(response.message());
    }
}

class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    PaymentResult checkout(String orderId, long amount) {
        return payments.charge(new PaymentRequest(orderId, amount));
    }
}
```

### Đánh giá trade-off

| Khía cạnh | Tác động |
|---|---|
| Liên kết được giảm | Checkout không phụ thuộc SDK, kiểu request/response và mã trạng thái riêng của nhà cung cấp. |
| Chi phí mới | Có thêm interface, adapter và bước chuyển đổi dữ liệu/lỗi. |
| Chi phí kiểm thử | Cần kiểm thử adapter mapping và contract của `PaymentPort`. |
| Rủi ro thiết kế | Adapter có thể biến thành lớp chuyển tiếp không cần thiết hoặc làm mất thông tin lỗi quan trọng. |

Adapter phù hợp khi API ngoài có khả năng thay đổi, có nhiều nhà cung cấp hoặc kiểu ngoài không nên lan vào nghiệp vụ. Nếu chỉ bọc một hàm ổn định mà không có ranh giới thay đổi thực tế, adapter có thể chỉ thêm indirection.

## 3. Facade: giảm số subsystem client phải biết

Facade cung cấp một điểm vào đơn giản cho một nhóm chức năng phức tạp. Client gọi một hợp đồng ở mức cao thay vì tự điều phối nhiều subsystem.

Ví dụ, quy trình đặt chỗ cần kiểm tra khách hàng, giữ chỗ, thu tiền và gửi xác nhận. Nếu controller gọi trực tiếp từng service, nó phải biết thứ tự và cách phối hợp:

```java
class BookingController {
    private final CustomerService customers;
    private final RoomInventory inventory;
    private final PaymentService payments;
    private final EmailService email;

    void book(BookingRequest request) {
        // Controller tự biết thứ tự và phối hợp nhiều subsystem.
        Customer customer = customers.get(request.customerId());
        Reservation reservation = inventory.reserve(request.roomId());
        payments.charge(customer, reservation.price());
        email.sendConfirmation(customer, reservation);
    }
}
```

Một `BookingFacade` có thể cung cấp thao tác ở mức use case:

```java
class BookingFacade {
    private final CustomerService customers;
    private final RoomInventory inventory;
    private final PaymentService payments;
    private final EmailService email;

    BookingFacade(
        CustomerService customers,
        RoomInventory inventory,
        PaymentService payments,
        EmailService email
    ) {
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.email = email;
    }

    BookingResult book(BookingRequest request) {
        Customer customer = customers.get(request.customerId());
        Reservation reservation = inventory.reserve(request.roomId());
        payments.charge(customer, reservation.price());
        email.sendConfirmation(customer, reservation);
        return new BookingResult(reservation.id());
    }
}
```

### Đánh giá trade-off

- **Giảm:** client không cần biết các subsystem, thứ tự gọi và chi tiết phối hợp.
- **Tăng:** facade cần hiểu quy trình, giữ nhiều dependency và có thể trở thành điểm tập trung thay đổi.
- **Rủi ro:** facade phình to thành “god object”, gom những use case không liên quan hoặc che giấu lỗi điều phối.
- **Kiểm soát:** giữ facade theo một ranh giới use case hoặc năng lực; đẩy quy tắc sở hữu dữ liệu về domain/service tương ứng; kiểm thử luồng phối hợp và các trường hợp thất bại giữa chừng.

Facade phù hợp khi nhiều client đang lặp lại cùng một trình tự phối hợp. Nếu chỉ có một client và trình tự rất đơn giản, facade có thể không tạo lợi ích đáng kể.

## 4. Strategy: tách thuật toán có thể thay thế

Strategy đóng gói các thuật toán hoặc chính sách có cùng mục đích sau một interface chung. Thành phần sử dụng phụ thuộc vào hợp đồng strategy thay vì các nhánh điều kiện chứa nhiều chi tiết thuật toán.

Ví dụ, cách tính phí giao hàng thay đổi theo phương thức vận chuyển:

```java
interface ShippingCostPolicy {
    Money calculate(Shipment shipment);
}

class StandardShipping implements ShippingCostPolicy {
    public Money calculate(Shipment shipment) {
        return shipment.distance().multiply(1000);
    }
}

class ExpressShipping implements ShippingCostPolicy {
    public Money calculate(Shipment shipment) {
        return shipment.distance().multiply(2500);
    }
}

class ShippingService {
    private final ShippingCostPolicy policy;

    ShippingService(ShippingCostPolicy policy) {
        this.policy = policy;
    }

    Money quote(Shipment shipment) {
        return policy.calculate(shipment);
    }
}
```

### Đánh giá trade-off

| Giảm | Chi phí mới |
|---|---|
| Giảm phụ thuộc vào thuật toán cụ thể và tránh sửa một lớp lớn mỗi khi thêm chính sách. | Thêm interface, implementation và nơi chọn strategy. |
| Cho phép kiểm thử từng thuật toán độc lập. | Cần bảo đảm các strategy tuân thủ cùng hợp đồng và có hành vi nhất quán ở biên. |
| Có thể thay policy qua DI hoặc cấu hình. | Cấu hình lựa chọn có thể phức tạp khi số strategy tăng hoặc điều kiện chọn bị phân tán. |

Strategy phù hợp khi có nhiều biến thể thực sự, thuật toán thay đổi độc lập hoặc cần thay policy theo cấu hình. Nếu chỉ có một thuật toán ổn định và không có khả năng biến thể, tạo interface và nhiều lớp rỗng có thể là overengineering.

## 5. Observer / Publish-Subscribe: giảm phụ thuộc gọi trực tiếp

Observer cho phép một publisher thông báo sự kiện cho các subscriber mà không cần gọi trực tiếp từng subscriber cụ thể. Trong hệ thống phân tán, publish-subscribe thường được triển khai bằng message broker hoặc event bus.

Ví dụ, sau khi đơn hàng được xác nhận, nhiều thành phần cần phản ứng: gửi email, cập nhật phân tích và tích điểm. Nếu `OrderService` gọi trực tiếp tất cả service đó, nó biết chi tiết của từng consumer:

```java
class OrderService {
    private final EmailService email;
    private final LoyaltyService loyalty;
    private final AnalyticsService analytics;

    void confirm(Order order) {
        // Lưu và xác nhận đơn...
        email.sendOrderConfirmed(order);
        loyalty.addPoints(order.customerId(), order.total());
        analytics.recordOrder(order);
    }
}
```

Với event, publisher công bố điều đã xảy ra:

```java
record OrderConfirmed(
    String orderId,
    String customerId,
    long totalInVnd
) {}

class OrderService {
    private final OrderRepository orders;
    private final EventPublisher events;

    void confirm(Order order) {
        orders.save(order.confirm());
        events.publish(new OrderConfirmed(
            order.id(), order.customerId(), order.totalInVnd()
        ));
    }
}
```

Các subscriber đăng ký nhận `OrderConfirmed` và xử lý phần việc của mình.

### Đánh giá trade-off

- **Giảm:** publisher không cần biết số lượng, loại hoặc lớp cụ thể của subscriber; có thể thêm consumer mới mà không sửa publisher.
- **Tăng:** phụ thuộc vào schema event, broker, cơ chế subscription, chính sách retry và vận hành message.
- **Rủi ro:** xử lý bất đồng bộ khiến kết quả đến trễ, sai thứ tự, trùng lặp hoặc thất bại một phần; luồng nghiệp vụ khó theo dõi hơn.
- **Kiểm soát:** thiết kế event theo ý nghĩa nghiệp vụ, dùng idempotent consumer, theo dõi correlation ID, xử lý dead-letter và xác định rõ bảo đảm giao nhận.

Observer phù hợp khi nhiều bên cần phản ứng độc lập với một sự kiện và publisher không cần chờ mọi consumer hoàn thành. Nếu một use case cần kết quả đồng bộ để quyết định thành công hay thất bại, gọi trực tiếp qua một hợp đồng rõ ràng có thể phù hợp hơn.

## 6. Decorator: mở rộng hành vi mà không sửa lớp lõi

Decorator bọc một đối tượng cùng interface để bổ sung hành vi trước hoặc sau khi chuyển tiếp lời gọi. Nó giúp kết hợp các tính năng như logging, caching, retry hoặc đo thời gian mà không nhồi tất cả vào implementation cốt lõi.

Ví dụ, thêm logging cho một cổng tra cứu giá:

```java
interface PriceCatalog {
    Money priceOf(String sku);
}

class DatabasePriceCatalog implements PriceCatalog {
    public Money priceOf(String sku) {
        // Đọc giá từ kho dữ liệu.
        return loadPrice(sku);
    }

    private Money loadPrice(String sku) {
        return Money.zero();
    }
}

class LoggingPriceCatalog implements PriceCatalog {
    private final PriceCatalog next;

    LoggingPriceCatalog(PriceCatalog next) {
        this.next = next;
    }

    public Money priceOf(String sku) {
        long started = System.nanoTime();
        try {
            return next.priceOf(sku);
        } finally {
            logDuration(sku, System.nanoTime() - started);
        }
    }

    private void logDuration(String sku, long elapsedNanos) {
        // Ghi metric/log...
    }
}
```

### Đánh giá trade-off

- **Giảm:** tránh sửa lớp lõi cho mỗi hành vi phụ; các tính năng có thể được kết hợp độc lập.
- **Tăng:** thêm lớp bọc và indirection; thứ tự bọc có thể làm thay đổi hành vi.
- **Rủi ro:** nhiều decorator lồng nhau làm stack trace và cấu hình khó đọc; retry/caching đặt sai thứ tự có thể tạo kết quả sai.
- **Kiểm soát:** đặt tên rõ, giới hạn số lớp bọc, kiểm thử thứ tự thực thi và xác định decorator nào chịu trách nhiệm về lỗi hoặc tài nguyên.

Decorator phù hợp khi hành vi bổ sung cần kết hợp theo cấu hình hoặc áp dụng cho nhiều implementation. Nếu chỉ có một hành vi đơn giản, một phương thức riêng có thể dễ hiểu hơn.

## 7. Repository: tách nghiệp vụ khỏi cách lưu trữ

Repository cung cấp hợp đồng truy cập dữ liệu theo ngôn ngữ miền, giúp logic nghiệp vụ không phụ thuộc trực tiếp vào ORM hoặc câu lệnh SQL.

```java
interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
    void save(Customer customer);
}

class CustomerApplicationService {
    private final CustomerRepository customers;

    CustomerApplicationService(CustomerRepository customers) {
        this.customers = customers;
    }

    Customer load(CustomerId id) {
        return customers.findById(id)
            .orElseThrow(CustomerNotFoundException::new);
    }
}
```

### Đánh giá trade-off

- **Giảm:** nghiệp vụ không phụ thuộc vào ORM, SQL, entity mapping hoặc chi tiết kết nối.
- **Tăng:** cần interface, implementation, mapping và có thể thêm abstraction khó biểu đạt truy vấn phức tạp.
- **Rủi ro:** repository generic kiểu `save/findAll` có thể không phản ánh ngôn ngữ nghiệp vụ; một repository dùng chung cho nhiều aggregate có thể làm mờ quyền sở hữu.
- **Kiểm soát:** thiết kế phương thức theo nhu cầu của use case/aggregate, tránh trả entity ORM qua ranh giới và kiểm thử adapter lưu trữ riêng.

Repository có ích khi persistence là chi tiết cần cô lập. Không cần tạo repository giả cho mọi collection trong ứng dụng nếu abstraction không che giấu một quyết định lưu trữ có khả năng thay đổi.

## 8. Dependency Injection: tách nơi lắp ráp khỏi nơi sử dụng

Dependency Injection cung cấp dependency từ bên ngoài, thường qua constructor, thay vì để lớp tự tạo implementation. Nó giúp chuyển việc lựa chọn và lắp ráp đối tượng về composition root.

```java
class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxPolicy taxPolicy;

    InvoiceService(InvoiceRepository invoices, TaxPolicy taxPolicy) {
        this.invoices = invoices;
        this.taxPolicy = taxPolicy;
    }
}
```

### Đánh giá trade-off

- **Giảm:** service không tự khởi tạo implementation; có thể thay fake, adapter hoặc implementation theo môi trường.
- **Tăng:** cần composition root, cấu hình container, scope và wiring; lỗi cấu hình có thể chỉ xuất hiện khi khởi động.
- **Rủi ro:** lạm dụng service locator hoặc inject container tổng quát làm dependency bị ẩn; truyền lớp cụ thể qua constructor vẫn giữ liên kết với implementation.
- **Kiểm soát:** inject abstraction có ý nghĩa, giữ dependency bắt buộc ở constructor, kiểm thử wiring và không để logic nghiệp vụ tự truy vấn container.

DI là cơ chế cung cấp dependency, không tự bảo đảm Dependency Inversion. Abstraction vẫn cần được thiết kế đúng theo nhu cầu của consumer.

## 9. So sánh các mẫu theo loại liên kết và chi phí mới

Bảng sau tổng hợp mục đích chính và những chi phí thường xuất hiện. Tác động thực tế còn phụ thuộc cách triển khai và quy mô hệ thống.

| Mẫu | Liên kết được giảm | Chi phí/độ phức tạp mới | Khi đáng dùng |
|---|---|---|---|
| Adapter | Client khỏi API và kiểu riêng của nhà cung cấp | Mapping, chuyển đổi lỗi, adapter test | Có ranh giới vendor/legacy hoặc khả năng đổi implementation |
| Facade | Client khỏi nhiều subsystem và thứ tự phối hợp | Điểm điều phối, nguy cơ facade phình to | Nhiều client lặp lại cùng use case phối hợp |
| Strategy | Client khỏi thuật toán cụ thể và nhánh điều kiện | Nhiều strategy, lựa chọn và cấu hình | Có biến thể thuật toán thực sự hoặc thay đổi độc lập |
| Observer / Pub-Sub | Publisher khỏi subscriber cụ thể | Event schema, ordering, retry, eventual consistency, tracing | Nhiều consumer phản ứng độc lập với sự kiện |
| Decorator | Lớp lõi khỏi hành vi bổ sung xuyên suốt | Lớp bọc, thứ tự, indirection và debugging | Cần kết hợp logging/cache/retry hoặc tính năng bổ sung |
| Repository | Nghiệp vụ khỏi ORM, SQL và storage | Interface, mapping, abstraction truy vấn | Persistence là chi tiết cần cô lập |
| Dependency Injection | Lớp sử dụng khỏi việc tự tạo implementation | Composition root, wiring, scope và cấu hình | Cần thay implementation, test độc lập hoặc quản lý vòng đời |

Không nên dùng bảng như danh sách phải triển khai đầy đủ. Mỗi mẫu giải quyết một vấn đề cụ thể; nhiều mẫu có thể kết hợp nhưng cũng có thể tạo nhiều tầng indirection nếu không có lý do.

## 10. Mẫu thiết kế có thể chuyển phụ thuộc sang đâu?

Khi một mẫu được thêm vào, hãy xác định phụ thuộc mới xuất hiện ở đâu:

| Câu hỏi | Ví dụ |
|---|---|
| Ai sở hữu abstraction? | Module nghiệp vụ định nghĩa `PaymentPort` theo nhu cầu của nó. |
| Ai chuyển đổi dữ liệu? | `VendorPayAdapter` ánh xạ request/response của nhà cung cấp. |
| Ai chọn implementation? | Composition root hoặc cấu hình DI chọn adapter. |
| Ai chịu trách nhiệm vận hành? | Publisher/subscriber phải có retry, metric và dead-letter policy. |
| Ai duy trì hợp đồng? | Consumer và provider cần contract test, versioning và quy trình deprecation. |
| Ai điều phối quy trình? | Facade/application service có thể trở thành nơi tập trung logic nếu không giới hạn trách nhiệm. |

Một mẫu tốt làm rõ quyền sở hữu và hướng thay đổi. Một mẫu kém chỉ chuyển mã nguồn từ lớp này sang lớp khác nhưng vẫn để nhiều thành phần phụ thuộc cùng một chi tiết.

## 11. Đánh giá chi phí trước khi chọn mẫu

Có thể đánh giá mỗi lựa chọn theo các chiều sau:

1. **Mức thay đổi được cô lập:** khi implementation thay đổi, có bao nhiêu consumer phải sửa?
2. **Số hợp đồng mới:** có thêm interface, event schema, DTO hoặc giao thức nào cần duy trì?
3. **Chi phí runtime:** có thêm lời gọi mạng, message broker, serialization, cache hoặc indirection không?
4. **Chi phí kiểm thử:** cần unit test, contract test, integration test hoặc test vận hành nào?
5. **Khả năng quan sát:** trace, log và metric có đủ để theo dõi luồng qua các lớp trung gian không?
6. **Chi phí vận hành:** ai xử lý retry, timeout, versioning, dead-letter hoặc cấu hình sai?
7. **Khả năng đảo ngược:** nếu mẫu không còn phù hợp, có thể loại bỏ mà không phải thay đổi quá nhiều consumer không?

Không nhất thiết phải tính điểm số chính xác. Có thể ghi nhận lợi ích và chi phí định tính, sau đó so sánh với tần suất thay đổi, mức độ quan trọng và phạm vi ảnh hưởng của thành phần.

## 12. Ví dụ lựa chọn mẫu theo tình huống

### Tình huống A: nhà cung cấp thanh toán có thể thay đổi

`CheckoutService` đang import SDK và kiểu response của vendor. Adapter là lựa chọn phù hợp vì nó cô lập kiểu ngoài và chuyển đổi kết quả sang hợp đồng nghiệp vụ. Chi phí cần chấp nhận là adapter mapping, contract test và quản lý cấu hình provider.

### Tình huống B: có ba cách tính phí giao hàng

Một lớp đang chứa nhiều nhánh `if/else` theo loại vận chuyển. Strategy phù hợp nếu mỗi cách tính có quy tắc riêng và có thể thay đổi độc lập. Chi phí là thêm implementation và cơ chế chọn policy; nếu chỉ có hai nhánh nhỏ, ổn định, một hàm đơn giản có thể dễ bảo trì hơn.

### Tình huống C: nhiều bộ phận cần biết đơn hàng đã xác nhận

Email, phân tích và tích điểm cần phản ứng độc lập. Event/Observer giảm phụ thuộc gọi trực tiếp. Chi phí là xử lý bất đồng bộ, event versioning, retry và idempotency. Nếu quy trình cần xác nhận tất cả kết quả đồng bộ trước khi trả về, event có thể không phù hợp làm cơ chế duy nhất.

### Tình huống D: nhiều client lặp lại cùng một quy trình

Các controller đều gọi kiểm tra khách hàng, giữ tài nguyên và xác nhận thanh toán theo cùng thứ tự. Facade hoặc application service có thể gom điều phối vào một use case. Chi phí là duy trì điểm điều phối và bảo đảm nó không ôm luôn mọi quy tắc của subsystem.

## 13. Những dấu hiệu lạm dụng mẫu thiết kế

- Tạo interface nhưng chỉ có một implementation ổn định và không có nhu cầu kiểm thử/thay thế độc lập.
- Adapter chỉ chuyển tiếp lời gọi mà không cô lập kiểu hoặc quy tắc bên ngoài.
- Facade trở thành nơi chứa mọi logic nghiệp vụ và phụ thuộc của ứng dụng.
- Observer được dùng cho thao tác cần kết quả đồng bộ, khiến lỗi bị trì hoãn và khó phản hồi cho caller.
- Strategy chỉ thay một hằng số nhưng lại kéo theo nhiều lớp và cấu hình.
- Decorator lồng quá sâu khiến thứ tự hành vi khó dự đoán.
- Repository generic làm lộ truy vấn kỹ thuật hoặc buộc mọi aggregate dùng chung một abstraction không phù hợp.
- DI container bị truyền khắp ứng dụng và trở thành service locator.

Mẫu thiết kế là công cụ để biểu đạt một cấu trúc cộng tác. Nếu mẫu làm tăng số khái niệm mà không giảm được loại phụ thuộc đang gây vấn đề, hãy xem xét giải pháp đơn giản hơn.

## 14. Quy trình chọn và đánh giá mẫu

Khi gặp một vấn đề liên kết chặt, hãy làm theo trình tự:

1. **Mô tả thay đổi gây đau đớn.** Ví dụ: đổi vendor khiến nhiều service sửa, hoặc thêm subscriber phải sửa publisher.
2. **Xác định loại liên kết.** Compile-time, data, runtime, temporal, deployment hay ownership?
3. **Xác định ranh giới mong muốn.** Thành phần nào nên biết hợp đồng nào và ai sở hữu hợp đồng đó?
4. **Chọn mẫu phù hợp.** Adapter cho interface không tương thích; Strategy cho thuật toán thay thế; Observer cho thông báo nhiều consumer; Facade cho phối hợp subsystem; Decorator cho hành vi bổ sung; Repository cho persistence; DI cho lắp ráp dependency.
5. **Liệt kê chi phí mới.** Mapping, abstraction, event delivery, cấu hình, vòng đời, debugging hoặc vận hành.
6. **Định nghĩa kiểm thử.** Kiểm thử consumer qua abstraction, provider/adapter theo contract và integration test cho runtime behavior.
7. **Đo tác động sau thay đổi.** Kiểm tra số consumer phải sửa, độ phức tạp wiring, thời gian xử lý và khả năng quan sát.
8. **Đơn giản hóa nếu lợi ích không đủ.** Loại bỏ tầng trung gian không tạo ra ranh giới có ý nghĩa.

## 15. Checklist tự đánh giá

- Vấn đề hiện tại thuộc loại liên kết nào?
- Mẫu được chọn giảm phụ thuộc cụ thể nào và cho consumer nào?
- Hợp đồng mới do thành phần nào sở hữu và ai phải duy trì?
- Mẫu có thêm lớp, cấu hình, giao tiếp mạng hoặc chi phí vận hành không?
- Có nguy cơ tạo facade quá lớn, abstraction dư thừa hoặc event flow khó theo dõi không?
- Kiểu dữ liệu và lỗi của implementation đã được giữ phía sau adapter chưa?
- Đã có contract test, integration test và quan sát runtime phù hợp chưa?
- Có giải pháp đơn giản hơn đạt cùng mục tiêu không?
- Khi thay đổi implementation, phạm vi sửa đổi thực tế có giảm như kỳ vọng không?

## Kết luận

Mỗi mẫu thiết kế giảm một loại liên kết bằng cách tạo hoặc làm rõ một ranh giới, nhưng cũng đưa vào chi phí mới như abstraction, mapping, cấu hình, indirection, phối hợp bất đồng bộ hoặc vận hành. Adapter cô lập API ngoài; Facade gom điều phối; Strategy tách thuật toán; Observer giảm gọi trực tiếp; Decorator bổ sung hành vi; Repository cô lập persistence; Dependency Injection tách lắp ráp khỏi sử dụng. Chọn mẫu dựa trên thay đổi cần cô lập, xác định nơi phụ thuộc được chuyển đến và đánh giá chi phí kiểm thử, runtime, bảo trì. Một thiết kế tốt giảm được tác động dây chuyền mà vẫn giữ cấu trúc đủ đơn giản để nhóm hiểu và vận hành.
