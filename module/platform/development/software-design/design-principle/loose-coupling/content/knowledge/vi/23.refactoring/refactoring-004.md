# Thu hẹp giao diện và chia nhóm nhu cầu bên sử dụng

## Mục tiêu bài học

Một interface lớn có thể bắt đầu từ ý định tái sử dụng: gom nhiều thao tác liên quan vào một nơi để mọi thành phần cùng gọi. Nhưng khi nhiều consumer chỉ cần những phần khác nhau, interface đó buộc chúng phụ thuộc vào các method, kiểu dữ liệu và thay đổi mà chúng không sử dụng. Một thay đổi dành cho một nhóm consumer có thể làm các nhóm khác phải biên dịch lại, sửa mock hoặc triển khai những method không có ý nghĩa với họ.

Nguyên tắc Interface Segregation (ISP) khuyến khích thiết kế các interface nhỏ, có tính gắn kết cao và phục vụ nhóm nhu cầu cụ thể của bên sử dụng. Thu hẹp giao diện giúp consumer phụ thuộc đúng vào hành vi cần thiết, đồng thời cho phép implementation cung cấp nhiều capability qua composition.

Trong thiết kế liên kết lỏng (Loose Coupling), việc chia nhóm nhu cầu cần dựa trên trách nhiệm và lý do thay đổi, không phải chỉ đếm số method. Sau bài học, bạn có thể:

- Nhận diện fat interface và dấu hiệu consumer bị buộc phụ thuộc vào method không dùng.
- Phân biệt interface theo vai trò/capability với interface được tách riêng tùy tiện cho từng class.
- Nhóm method theo mục đích, dữ liệu và lý do thay đổi của consumer.
- Refactor một interface lớn thành các contract nhỏ và ghép capability bằng composition.
- Áp dụng ISP với Java, constructor injection và Spring.
- Lập kế hoạch chuyển đổi tương thích và kiểm thử từng nhóm consumer.

## 1. Vì sao interface lớn tạo coupling?

Interface là hợp đồng mà consumer và implementation cùng dựa vào. Nếu hợp đồng chứa nhiều thao tác cho nhiều nhóm consumer, mỗi consumer có thể bị ràng buộc với toàn bộ bề mặt của nó.

Ví dụ một thiết bị văn phòng:

```java
public interface OfficeMachine {
    void print(Document document);
    void scan(Document document);
    void fax(Document document);
}
```

Một máy in cơ bản chỉ in được, nhưng nếu buộc phải triển khai `OfficeMachine`, nó có thể phải ném `UnsupportedOperationException` cho `scan()` và `fax()`, hoặc để hai method không làm gì. Consumer chỉ muốn in cũng phải phụ thuộc vào hợp đồng chứa scan và fax.

```java
public final class BasicPrinter implements OfficeMachine {
    @Override
    public void print(Document document) {
        // In tài liệu.
    }

    @Override
    public void scan(Document document) {
        throw new UnsupportedOperationException("Scanning is unavailable");
    }

    @Override
    public void fax(Document document) {
        throw new UnsupportedOperationException("Fax is unavailable");
    }
}
```

Thiết kế này có dấu hiệu interface không phản ánh capability thực tế của implementation. Nó cũng khiến consumer phải biết một API rộng hơn nhu cầu của mình.

### 1.1. Các loại coupling do fat interface

- **Compile-time coupling:** consumer bị ảnh hưởng khi method hoặc kiểu dữ liệu không liên quan trong interface thay đổi.
- **Implementation coupling:** class phải triển khai method không hỗ trợ hoặc không có ý nghĩa.
- **Test coupling:** mock/fake cần cung cấp nhiều hành vi dù test chỉ dùng một phần.
- **Semantic coupling:** một interface gom các trách nhiệm có lý do thay đổi khác nhau.
- **Release coupling:** nhiều nhóm consumer phải phối hợp nâng version dù hợp đồng họ dùng không đổi.

### 1.2. Dấu hiệu interface quá rộng

- Nhiều implementation có method ném `UnsupportedOperationException` hoặc trả kết quả giả.
- Consumer thường chỉ gọi một hoặc hai method trong interface lớn.
- Thay đổi một method khiến nhiều consumer không liên quan phải sửa hoặc biên dịch lại.
- Các method thuộc các capability hoặc nhóm người dùng khác nhau.
- Mock của interface phải cấu hình nhiều hành vi không liên quan đến test.
- Tên interface mang tính tổng quát như `Manager`, `Service`, `Helper` nhưng chứa nhiều nhóm thao tác khác nhau.

Một interface có nhiều method chưa chắc đã sai. Nếu tất cả method cùng phục vụ một vai trò gắn kết và consumer thực sự cần chúng như một đơn vị, việc giữ chung có thể hợp lý.

## 2. Interface Segregation Principle

ISP là một trong các nguyên tắc SOLID. Ý chính: một client không nên bị buộc phụ thuộc vào những phương thức mà nó không sử dụng.

Ở đây, *client* là thành phần sử dụng interface, không nhất thiết là người dùng cuối hay một ứng dụng HTTP client. Interface nên được thiết kế từ nhu cầu của client và vai trò cộng tác mà nó cần.

### 2.1. Từ interface tổng hợp sang các role interface

Thay `OfficeMachine` bằng các capability riêng:

```java
public interface Printer {
    void print(Document document);
}

public interface Scanner {
    ScannedDocument scan(Document document);
}

public interface Fax {
    void sendFax(FaxNumber destination, Document document);
}
```

Implementation chỉ triển khai capability mà nó hỗ trợ:

```java
public final class BasicPrinter implements Printer {
    @Override
    public void print(Document document) {
        // In tài liệu.
    }
}

public final class MultiFunctionMachine implements Printer, Scanner, Fax {
    @Override
    public void print(Document document) {
        // In tài liệu.
    }

    @Override
    public ScannedDocument scan(Document document) {
        // Quét tài liệu.
        return new ScannedDocument(document.name());
    }

    @Override
    public void sendFax(FaxNumber destination, Document document) {
        // Gửi fax.
    }
}
```

Consumer in chỉ cần `Printer`; consumer quét chỉ cần `Scanner`. Máy đa chức năng có thể triển khai cả ba interface mà không buộc mọi implementation khác phải làm như vậy.

### 2.2. Sơ đồ phụ thuộc trước và sau

```mermaid
flowchart TD
    subgraph Before[Interface tổng hợp]
        C1[Print Client] --> O[OfficeMachine]
        C2[Scan Client] --> O
        C3[Fax Client] --> O
        B -.implements.-> O
        M -.implements.-> O
    end
```

Sau khi tách:

```mermaid
flowchart TD
    PC[Print Client] --> P[Printer]
    SC[Scan Client] --> S[Scanner]
    FC[Fax Client] --> F[Fax]
    BP[Basic Printer] --> P
    MM[Multi-function Machine] --> P
    MM --> S
    MM --> F
```

Mỗi client chỉ nhìn thấy hợp đồng cần thiết. Một implementation có thể cung cấp nhiều capability bằng cách triển khai nhiều interface nhỏ.

## 3. Chia interface theo nhóm nhu cầu bên sử dụng

Không nên tách method theo cách cơ học, mỗi method một interface. Cần tìm các nhóm thao tác mà một consumer hoặc nhóm consumer thực sự sử dụng cùng nhau.

Ví dụ một hệ thống khách hàng có các nhóm nhu cầu:

- Billing cần tên pháp lý, thông tin thuế và địa chỉ hóa đơn.
- Shipping cần người nhận, địa chỉ giao và hướng dẫn giao hàng.
- Support cần trạng thái tài khoản và cấp độ hỗ trợ.
- Marketing cần phân khúc và tùy chọn nhận thông tin.

Một interface `CustomerService` có thể gom tất cả thao tác:

```java
public interface CustomerService {
    CustomerProfile findProfile(CustomerId id);
    BillingDetails getBillingDetails(CustomerId id);
    ShippingDetails getShippingDetails(CustomerId id);
    SupportProfile getSupportProfile(CustomerId id);
    MarketingPreferences getMarketingPreferences(CustomerId id);
    void updateBillingDetails(CustomerId id, BillingDetails details);
    void updateShippingDetails(CustomerId id, ShippingDetails details);
    void updateMarketingPreferences(CustomerId id, MarketingPreferences preferences);
}
```

Billing consumer chỉ cần `getBillingDetails()` và `updateBillingDetails()`, nhưng phụ thuộc vào shipping, support và marketing operations. Khi nhóm marketing thay đổi hợp đồng, billing có thể phải biên dịch lại hoặc cập nhật mock dù không sử dụng tính năng đó.

### 3.1. Tách theo vai trò

```java
public interface BillingCustomerReader {
    BillingDetails getBillingDetails(CustomerId id);
}

public interface BillingCustomerWriter {
    void updateBillingDetails(CustomerId id, BillingDetails details);
}

public interface ShippingCustomerReader {
    ShippingDetails getShippingDetails(CustomerId id);
}

public interface ShippingCustomerWriter {
    void updateShippingDetails(CustomerId id, ShippingDetails details);
}

public interface SupportCustomerReader {
    SupportProfile getSupportProfile(CustomerId id);
}

public interface MarketingPreferences {
    MarketingPreferencesView getPreferences(CustomerId id);
    void updatePreferences(CustomerId id, MarketingPreferencesCommand command);
}
```

Consumer billing nhận đúng contract billing:

```java
public final class BillingService {
    private final BillingCustomerReader customers;

    public BillingService(BillingCustomerReader customers) {
        this.customers = customers;
    }

    public InvoiceDraft prepareInvoice(CustomerId customerId) {
        BillingDetails details = customers.getBillingDetails(customerId);
        return InvoiceDraft.from(details);
    }
}
```

Ở đây interface được nhóm theo nhu cầu và trách nhiệm của bên sử dụng. Billing không biết các thao tác marketing hoặc shipping.

### 3.2. Chia interface theo capability hay theo consumer?

Hai cách thường gặp có thể kết hợp:

- **Capability interface:** mô tả một khả năng có ý nghĩa, ví dụ `Printer`, `RefundablePayment` hoặc `AddressValidator`.
- **Consumer-oriented interface:** mô tả tập thao tác mà một nhóm consumer cần, ví dụ `BillingCustomerReader` hoặc `OrderFulfillmentPort`.

Một capability có thể được nhiều consumer dùng. Một consumer có thể cần nhiều capability. Hãy nhóm khi các method cùng tạo nên một vai trò ổn định, không cần ép mọi consumer dùng một interface tổng hợp.

### 3.3. Không nhất thiết tạo interface riêng cho từng consumer

Nếu hai consumer có cùng nhu cầu, cùng semantics và cùng lý do thay đổi, họ có thể dùng chung một interface nhỏ. Việc tạo `BillingReaderForInvoice`, `BillingReaderForRefund` và `BillingReaderForReport` dù tất cả chỉ cần cùng một hợp đồng đọc ổn định có thể làm tăng số type mà không giảm coupling.

Hãy tách khi nhu cầu, quyền truy cập, semantics hoặc nhịp thay đổi khác nhau. Giữ chung khi chúng thực sự cùng vai trò.

## 4. Interface nhỏ cần có cohesion

Một interface nhỏ không tự động là interface tốt. Nếu method không liên quan bị chia thành các interface một method chỉ để làm con số method thấp, consumer phải inject quá nhiều dependency và việc cộng tác trở nên khó hiểu.

Ví dụ không nên tách máy móc:

```java
public interface OrderIdReader {
    OrderId getOrderId();
}

public interface OrderTotalReader {
    Money getTotal();
}

public interface OrderStatusReader {
    OrderStatus getStatus();
}
```

Nếu một consumer cần cả ba thông tin như một snapshot nhất quán của đơn hàng, các interface đơn lẻ có thể làm API vụn vặt. Một contract `OrderSummaryReader` có thể hợp lý hơn:

```java
public interface OrderSummaryReader {
    OrderSummary getSummary(OrderId orderId);
}
```

Một interface nên nhóm những thao tác có cùng mục đích, cùng consumer role hoặc cùng invariant. Kích thước là hệ quả của cohesion, không phải mục tiêu độc lập.

## 5. Tránh ép implementation hỗ trợ hành vi không có

Một lý do thực tế để áp dụng ISP là loại bỏ method giả hoặc exception chỉ để thỏa mãn một interface quá rộng.

### 5.1. Không dùng no-op để che capability thiếu

```java
public final class ReadOnlyRepository implements CustomerRepository {
    @Override
    public Customer find(CustomerId id) {
        // Đọc dữ liệu.
        return load(id);
    }

    @Override
    public void save(Customer customer) {
        // Không làm gì.
    }
}
```

Nếu implementation chỉ đọc, `save()` no-op có thể khiến caller tưởng dữ liệu đã được lưu. Nếu ném exception thì caller phải xử lý một method mà contract bắt buộc nhưng implementation không hỗ trợ.

### 5.2. Tách read và write capability

```java
public interface CustomerReader {
    Optional<Customer> find(CustomerId id);
}

public interface CustomerWriter {
    void save(Customer customer);
}
```

Read-only adapter chỉ triển khai `CustomerReader`. Adapter có khả năng ghi triển khai `CustomerWriter`. Consumer chỉ đọc không bị phụ thuộc vào thao tác ghi.

Việc tách read/write có thể phù hợp với CQRS hoặc các adapter khác nhau, nhưng không nên áp dụng chỉ vì có hai method. Nếu mọi consumer luôn cần đọc và ghi như một đơn vị và cùng semantics, một repository interface nhỏ có thể vẫn hợp lý.

## 6. Kết hợp nhiều interface bằng composition

Một use case có thể cần nhiều capability. Thay vì tạo một interface lớn cho mọi consumer, inject các interface nhỏ mà use case thật sự cần.

```java
public final class OrderFulfillmentService {
    private final OrderReader orders;
    private final InventoryReservation inventory;
    private final ShipmentCreator shipments;

    public OrderFulfillmentService(
            OrderReader orders,
            InventoryReservation inventory,
            ShipmentCreator shipments) {
        this.orders = orders;
        this.inventory = inventory;
        this.shipments = shipments;
    }

    public Shipment fulfill(OrderId orderId) {
        Order order = orders.getRequired(orderId);
        inventory.reserve(order.items());
        return shipments.createFor(order);
    }
}
```

Mỗi dependency thể hiện một capability. Service điều phối chúng trong use case. Implementation có thể nằm trong adapter riêng hoặc một class triển khai nhiều interface.

### 6.1. Một implementation có thể triển khai nhiều role interface

```java
public final class JpaCustomerAdapter
        implements BillingCustomerReader,
                   ShippingCustomerReader,
                   CustomerWriter {

    // Một implementation có thể dùng chung persistence nội bộ.
}
```

Không cần tạo một class vật lý cho mỗi interface nếu chúng cùng một adapter và cùng vòng đời. ISP nói về hợp đồng mà consumer nhìn thấy, không bắt buộc số class implementation bằng số interface.

### 6.2. Composition không có nghĩa consumer tự ghép tùy ý

Composition nên được quyết định ở nơi có trách nhiệm điều phối, chẳng hạn application service hoặc composition root. Nếu mọi consumer phải tự tìm nhiều adapter rồi ghép chúng, hệ thống có thể chỉ chuyển độ phức tạp từ interface sang consumer.

## 7. Constructor injection và Spring

Dependency Injection giúp consumer nhận đúng interface cần dùng. Spring có thể đăng ký một implementation triển khai một hoặc nhiều role interface và inject vào constructor.

### 7.1. Đăng ký implementation

```java
@Repository
public class JpaCustomerAdapter
        implements BillingCustomerReader,
                   ShippingCustomerReader,
                   CustomerWriter {

    @Override
    public BillingDetails getBillingDetails(CustomerId id) {
        // Đọc projection billing.
        return loadBillingDetails(id);
    }

    @Override
    public ShippingDetails getShippingDetails(CustomerId id) {
        // Đọc projection shipping.
        return loadShippingDetails(id);
    }

    @Override
    public void save(Customer customer) {
        // Lưu customer.
    }
}
```

Consumer billing chỉ yêu cầu `BillingCustomerReader`:

```java
@Service
public class BillingService {
    private final BillingCustomerReader customers;

    public BillingService(BillingCustomerReader customers) {
        this.customers = customers;
    }
}
```

Spring tìm bean có thể gán cho interface đó. `BillingService` không cần biết adapter còn triển khai shipping hoặc writer capability.

### 7.2. Khi có nhiều implementation

Nếu nhiều bean cùng triển khai một interface, cần xác định implementation bằng `@Qualifier`, `@Primary` hoặc một resolver có trách nhiệm rõ. Đừng mở rộng interface chỉ để phân biệt implementation.

```java
public BillingService(
        @Qualifier("primaryCustomerReader") BillingCustomerReader customers) {
    this.customers = customers;
}
```

Qualifier giải quyết lựa chọn bean trong composition. Nó không thay thế thiết kế contract và không nên trở thành cách consumer truy cập toàn bộ application context.

## 8. Thu hẹp interface và encapsulation

Một interface nhỏ có thể giúp che giấu implementation tốt hơn vì consumer chỉ nhìn thấy các thao tác được công bố. Tuy nhiên, cần kiểm soát cả kiểu dữ liệu trong chữ ký.

Ví dụ `BillingCustomerReader` không nên trả về một JPA entity chứa lazy relationship, persistence annotation và toàn bộ trạng thái của customer nếu consumer chỉ cần thông tin hóa đơn.

```java
public record BillingDetails(
    String legalName,
    TaxIdentifier taxIdentifier,
    PostalAddress billingAddress
) {}

public interface BillingCustomerReader {
    BillingDetails getBillingDetails(CustomerId id);
}
```

Contract trả dữ liệu đúng nhu cầu billing. Adapter chịu trách nhiệm chuyển entity/database model thành `BillingDetails`.

### 8.1. Không để kiểu implementation lọt qua interface

Tránh chữ ký như:

```java
public interface CustomerReader {
    JpaCustomerEntity find(CustomerId id);
}
```

Consumer lúc này vẫn phụ thuộc vào persistence implementation dù interface có tên abstraction. Hãy trả domain value, DTO hoặc contract type được thiết kế cho bên sử dụng.

### 8.2. Phân biệt DTO theo consumer với duplicate domain model

Không nên sao chép toàn bộ domain entity thành nhiều DTO nếu semantics giống nhau. Nhưng một projection theo consumer là hợp lý khi nhóm field, quyền truy cập, vòng đời hoặc lý do thay đổi khác nhau.

Hãy hỏi:

- Consumer thực sự cần thông tin nào?
- Các field có cùng ngữ nghĩa và cùng owner không?
- Thay đổi một field có nên ảnh hưởng tất cả consumer không?
- Dữ liệu trả về có làm lộ trạng thái nội bộ hoặc quan hệ persistence không?

## 9. Refactor một interface lớn theo từng bước

Không cần viết lại mọi implementation cùng lúc. Có thể thu hẹp contract theo một lộ trình có kiểm soát.

### Bước 1: Liệt kê consumer và method thực sự được dùng

Tìm nơi inject interface, nơi gọi method và các implementation. Phân loại consumer theo capability hoặc use case. Đừng chỉ dựa vào tên class.

### Bước 2: Nhóm nhu cầu có cohesion

Tạo nhóm theo mục đích và lý do thay đổi. Ví dụ billing reader, shipping reader và customer writer. Kiểm tra xem các method trong mỗi nhóm có luôn cần đi cùng nhau không.

### Bước 3: Tạo interface nhỏ

Đặt tên theo vai trò hoặc nghiệp vụ. Giữ method signature tối thiểu và tránh lộ kiểu implementation.

### Bước 4: Cho implementation triển khai các capability phù hợp

Một adapter có thể triển khai nhiều interface. Implementation không cần tạo class riêng nếu các capability dùng chung dữ liệu và lifecycle.

### Bước 5: Chuyển consumer sang dependency hẹp

Thay constructor parameter từ interface tổng hợp sang role interface mà consumer thật sự cần. Giữ behavior của use case không đổi.

### Bước 6: Cập nhật test và fake

Mock/fake chỉ cần triển khai contract mới. Xóa các method giả hoặc stub không liên quan. Thêm contract test cho implementation.

### Bước 7: Xử lý tương thích ngược

Nếu interface cũ là public API được nhiều module hoặc client bên ngoài sử dụng, không xóa ngay. Có thể giữ facade/adapter trong giai đoạn chuyển tiếp và đánh dấu deprecation theo versioning policy.

### Bước 8: Loại bỏ hợp đồng cũ khi consumer đã chuyển

Sau khi kiểm tra usage và release migration, xóa interface cũ hoặc thu hẹp vai trò của nó. Tránh duy trì hai API lâu dài nếu chúng có semantics không rõ ràng.

## 10. Ví dụ migration: từ OrderOperations sang các role interface

### 10.1. Trước refactor

```java
public interface OrderOperations {
    Order get(OrderId id);
    void save(Order order);
    void cancel(OrderId id, CancellationReason reason);
    Invoice createInvoice(OrderId id);
    Shipment createShipment(OrderId id);
    List<Order> findOverdue(Instant before);
}
```

Các consumer có nhu cầu khác nhau:

- `OrderQueryController` chỉ đọc đơn hàng.
- `OrderCommandService` cập nhật và hủy đơn.
- `BillingService` tạo hóa đơn.
- `ShippingService` tạo shipment.
- `OverdueOrderJob` tìm đơn quá hạn.

Một thay đổi trong billing method có thể tác động compile-time đến consumer chỉ đọc đơn hàng.

### 10.2. Sau refactor

```java
public interface OrderReader {
    Order get(OrderId id);
}

public interface OrderWriter {
    void save(Order order);
}

public interface OrderCancellation {
    void cancel(OrderId id, CancellationReason reason);
}

public interface InvoiceCreator {
    Invoice createInvoice(OrderId id);
}

public interface ShipmentCreator {
    Shipment createShipment(OrderId id);
}

public interface OverdueOrderQuery {
    List<Order> findOverdue(Instant before);
}
```

Consumer chỉ nhận phần cần thiết:

```java
public final class OrderQueryController {
    private final OrderReader orders;

    public OrderQueryController(OrderReader orders) {
        this.orders = orders;
    }
}

public final class BillingService {
    private final InvoiceCreator invoices;

    public BillingService(InvoiceCreator invoices) {
        this.invoices = invoices;
    }
}
```

Các interface có tên theo vai trò. Nếu `OrderReader` và `OverdueOrderQuery` có cùng ownership và semantics đọc ổn định, nhóm có thể quyết định gộp chúng thành `OrderQueries`. Không có quy tắc rằng mọi method phải đứng riêng.

## 11. Tương thích API và quản lý thay đổi

Thu hẹp interface có thể là thay đổi breaking nếu consumer bên ngoài đang triển khai hoặc gọi interface cũ. Cần xác định phạm vi sử dụng trước khi sửa.

### 11.1. Thêm interface mới trước

Có thể tạo role interface mới và cho implementation hiện tại triển khai cả interface cũ lẫn mới. Sau đó chuyển consumer nội bộ từng bước.

```java
public interface OrderReader {
    Order get(OrderId id);
}

@Deprecated
public interface OrderOperations extends OrderReader {
    void save(Order order);
    void cancel(OrderId id, CancellationReason reason);
    Invoice createInvoice(OrderId id);
    Shipment createShipment(OrderId id);
    List<Order> findOverdue(Instant before);
}
```

Đây chỉ là ví dụ chuyển tiếp. Trong thực tế, interface cũ có thể kế thừa nhiều role interface mới hoặc một adapter có thể bao bọc implementation. Chọn cách sao cho không vô tình buộc consumer mới phụ thuộc lại toàn bộ API cũ.

### 11.2. Tránh giữ facade quá lâu

Facade chuyển tiếp có thể hữu ích cho một hoặc hai release. Nhưng nếu mọi consumer mới vẫn inject interface cũ, quá trình phân tách sẽ không hoàn tất. Hãy có kế hoạch migration, usage check và thời điểm loại bỏ.

### 11.3. Semantic compatibility quan trọng hơn compile compatibility

Hai interface có cùng chữ ký method nhưng khác semantics không phải hợp đồng tương thích. Ví dụ, `save()` trước đây commit ngay nhưng sau refactor chỉ enqueue một command; caller có thể hiểu sai kết quả.

Khi chia interface, giữ rõ semantics về transaction, lỗi, ordering, authorization và consistency. Thu hẹp số method không được làm thay đổi ý nghĩa cộng tác ngoài ý muốn.

## 12. Kiểm thử interface đã được thu hẹp

Sau refactor, cần xác nhận consumer chỉ phụ thuộc đúng role và implementation giữ semantics của từng contract.

### 12.1. Unit test consumer bằng fake nhỏ

```java
class BillingServiceTest {
    @Test
    void preparesInvoiceFromBillingDetails() {
        BillingCustomerReader reader = id -> new BillingDetails(
            "Example Company",
            new TaxIdentifier("TAX-001"),
            sampleAddress()
        );

        BillingService service = new BillingService(reader);

        InvoiceDraft draft = service.prepareInvoice(new CustomerId("C-10"));

        assertEquals("Example Company", draft.legalName());
    }
}
```

Fake chỉ triển khai đúng contract mà `BillingService` cần. Test không phải tạo một object lớn có method marketing, shipping hoặc support.

### 12.2. Contract test cho nhiều implementation

Nếu nhiều adapter triển khai `OrderReader`, có thể dùng chung contract test để xác nhận:

- trả đúng order khi tồn tại;
- biểu diễn not-found nhất quán;
- không làm lộ entity persistence;
- xử lý lỗi hạ tầng theo semantics đã định;
- tuân thủ quy tắc authorization nếu đó là trách nhiệm của port.

### 12.3. Architecture test

Có thể bổ sung rule kiểm tra consumer không còn phụ thuộc interface tổng hợp hoặc implementation cụ thể. Ví dụ, module billing chỉ được phụ thuộc `BillingCustomerReader` và contract type liên quan, không import `JpaCustomerAdapter`.

### 12.4. Kiểm thử tương thích

Nếu giữ interface cũ trong giai đoạn migration, test cả facade/adapter chuyển tiếp và role interface mới. Khi xóa API cũ, chạy compile test cho tất cả consumer đã đăng ký sử dụng thư viện.

## 13. Khi nào không nên thu hẹp thêm?

ISP không yêu cầu interface càng nhỏ càng tốt. Việc chia quá mức có thể tạo ra nhiều abstraction không có ý nghĩa, tăng số dependency của consumer và khiến các thay đổi đơn giản phải đi qua nhiều type.

Giữ interface chung khi:

- các method cùng mô tả một capability hoặc vai trò ổn định;
- phần lớn consumer cần các method như một nhóm;
- method có cùng lifecycle, consistency hoặc authorization boundary;
- các method có cùng lý do thay đổi;
- việc tách sẽ buộc consumer ghép nhiều object mà không giảm dependency thực tế.

Ví dụ `Transaction` có thể cung cấp `commit()` và `rollback()` như một cặp thao tác có semantics gắn chặt. Tách mỗi method thành một dependency độc lập có thể làm mất ngữ cảnh và khó bảo vệ invariant.

### 13.1. Cẩn thận với interface một method

Functional interface một method rất hữu ích khi mô tả một hành vi có thể thay thế. Nhưng không nên biến mọi getter hoặc thao tác đơn lẻ thành interface chỉ để đạt một con số method thấp. Một type mới cần tạo ra ranh giới hoặc khả năng thay thế có ý nghĩa.

### 13.2. Nhóm theo nhu cầu ổn định, không theo màn hình tạm thời

Nếu mỗi màn hình UI có một interface riêng dù chúng cùng dùng một capability nghiệp vụ, backend có thể bị ràng buộc vào layout frontend. Hãy nhóm theo use case/capability và contract ổn định; tạo projection riêng khi semantics hoặc quyền truy cập thực sự khác nhau.

## 14. Những lỗi thường gặp

- **Tách mỗi method thành một interface:** làm API vụn vặt và tăng số dependency phải ghép.
- **Tách theo class implementation:** interface trở thành tên khác của class thay vì hợp đồng cho consumer.
- **Giữ một interface tổng hợp vì tiện wiring:** consumer tiếp tục phụ thuộc vào method không dùng.
- **Dùng default method để che capability không hỗ trợ:** implementation có thể nhận hành vi mặc định sai semantics.
- **Ném `UnsupportedOperationException` cho method bắt buộc:** cho thấy interface không phản ánh khả năng thật của implementation.
- **Trả về entity hoặc kiểu vendor:** consumer vẫn bị gắn với chi tiết persistence/provider dù interface đã nhỏ.
- **Tạo DTO riêng cho mọi consumer:** sao chép cùng một khái niệm và làm các invariant lệch nhau.
- **Tách theo tên team hoặc màn hình:** ranh giới thay đổi theo tổ chức/UI thay vì capability và lý do nghiệp vụ.
- **Không xem xét lifecycle và consistency:** chia các method cần một transaction thành nhiều dependency độc lập.
- **Inject nhiều interface nhưng không có điều phối rõ:** consumer phải tự ghép một workflow vốn nên thuộc application service.
- **Giữ facade cũ vô thời hạn:** consumer mới vẫn dùng hợp đồng rộng và migration không kết thúc.
- **Chỉ kiểm thử compile:** không xác nhận semantics của role interface và adapter.

## 15. Quy trình đánh giá và thu hẹp giao diện

1. **Liệt kê consumer:** tìm tất cả thành phần sử dụng interface và ghi nhận method thực tế từng consumer gọi.
2. **Nhóm consumer theo vai trò:** phân loại theo capability, use case, quyền truy cập và lý do thay đổi.
3. **Xác định method không liên quan:** tìm method mà consumer không cần hoặc implementation không thể hỗ trợ có ý nghĩa.
4. **Kiểm tra cohesion:** xác định method nào cần cùng consistency, lifecycle, authorization hoặc transaction.
5. **Thiết kế role interface:** đặt tên theo nhu cầu/capability, dùng kiểu dữ liệu phù hợp và giữ semantics rõ.
6. **Tách contract dữ liệu:** không để entity persistence hoặc vendor type lọt qua boundary nếu consumer không cần.
7. **Cho implementation cung cấp capability:** dùng implements nhiều interface hoặc adapter composition tùy trách nhiệm.
8. **Chuyển consumer qua constructor injection:** mỗi consumer nhận đúng role interface.
9. **Kiểm thử và quan sát:** unit test, contract test, architecture test và kiểm tra dependency graph.
10. **Quản lý migration:** giữ facade có thời hạn nếu API công khai cần tương thích, sau đó loại bỏ khi consumer đã chuyển.
11. **Đánh giá lại sau thay đổi:** xác nhận số dependency không cần thiết và phạm vi thay đổi lan truyền đã giảm.

## 16. Checklist tự đánh giá

- [ ] Interface có nhiều nhóm method phục vụ các consumer khác nhau không?
- [ ] Consumer có phụ thuộc vào method mà nó không dùng không?
- [ ] Có implementation nào phải no-op hoặc ném unsupported exception không?
- [ ] Các method đã được nhóm theo capability, use case và lý do thay đổi chưa?
- [ ] Interface nhỏ có cohesion và semantics rõ không?
- [ ] Có tránh tạo một interface cho mỗi method hoặc mỗi implementation không?
- [ ] Contract có tránh để lộ entity persistence, SDK vendor hoặc trạng thái nội bộ không?
- [ ] Implementation có thể triển khai nhiều capability mà không làm consumer phụ thuộc vào tất cả không?
- [ ] Consumer nhận dependency hẹp qua constructor/method injection không?
- [ ] Spring wiring có lựa chọn bean rõ khi có nhiều implementation không?
- [ ] Transaction, authorization, consistency và lifecycle có được giữ nguyên khi tách không?
- [ ] Có kế hoạch tương thích ngược và thời hạn loại bỏ interface cũ không?
- [ ] Test bao phủ từng role interface, consumer và adapter chưa?

## 17. Kết luận

Thu hẹp giao diện giúp consumer chỉ phụ thuộc vào những hành vi cần thiết và giúp implementation thể hiện đúng capability mà nó hỗ trợ. Hãy bắt đầu từ nhu cầu của bên sử dụng, nhóm các method có cùng vai trò và lý do thay đổi, rồi tạo các contract nhỏ có cohesion. Một implementation có thể triển khai nhiều interface; consumer chỉ nhận phần cần qua dependency injection. Tránh chia vụn interface theo từng method hoặc tạo contract riêng cho mọi class. Mục tiêu của ISP là giảm coupling không cần thiết mà vẫn giữ được các nhóm hành vi có ý nghĩa, semantics rõ và khả năng cộng tác ổn định.
