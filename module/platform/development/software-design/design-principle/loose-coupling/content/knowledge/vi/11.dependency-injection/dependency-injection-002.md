# Tiêm phụ thuộc qua constructor, phương thức và tham số

Dependency Injection (DI) là cách cung cấp dependency từ bên ngoài cho một thành phần thay vì để thành phần tự tìm hoặc tự tạo mọi đối tượng cần dùng. Cách cung cấp dependency ảnh hưởng đến độ rõ ràng của hợp đồng, khả năng kiểm thử, vòng đời đối tượng và mức độ an toàn của trạng thái.

Ba hình thức thường gặp là tiêm qua constructor, tiêm qua phương thức thiết lập hoặc phương thức cấu hình, và truyền dependency qua tham số của thao tác. Mỗi hình thức phù hợp với một loại nhu cầu khác nhau. Chọn đúng hình thức giúp thể hiện dependency bắt buộc, dependency tùy chọn và dữ liệu chỉ cần cho một lần xử lý; chọn sai có thể tạo đối tượng chưa hoàn chỉnh, làm dependency thay đổi ngoài ý muốn hoặc khiến chữ ký phương thức trở nên khó sử dụng.

Trong thiết kế liên kết lỏng, DI thường được kết hợp với abstraction để chính sách nghiệp vụ phụ thuộc vào hợp đồng ổn định. DI quyết định **implementation được cung cấp như thế nào**; Dependency Inversion quyết định **các module nên phụ thuộc vào abstraction nào**. Chỉ truyền một lớp cụ thể từ bên ngoài chưa đủ để đảo ngược chiều phụ thuộc.

Sau bài học, người học có thể giải thích và triển khai DI qua constructor, phương thức và tham số; phân biệt dependency bắt buộc với tùy chọn hoặc theo từng thao tác; chọn cách tiêm phù hợp; và kiểm thử thành phần mà không cần khởi tạo hạ tầng thật.

## 1. Vì sao cần tiêm dependency?

Giả sử một use case tạo đơn hàng cần lưu đơn và gửi thông báo. Nếu service tự tạo các lớp triển khai cụ thể:

```java
class PlaceOrderService {
    private final SqlOrderRepository orders = new SqlOrderRepository();
    private final SmtpEmailSender emailSender = new SmtpEmailSender();

    void place(Order order) {
        orders.save(order);
        emailSender.sendOrderConfirmation(order);
    }
}
```

`PlaceOrderService` tự quyết định dùng SQL repository và SMTP. Muốn kiểm thử quy tắc đặt hàng, người phát triển phải khởi tạo hoặc thay thế các phụ thuộc đó bằng cách can thiệp vào service. Nếu đổi database hoặc dịch vụ gửi email, mã nguồn của service cũng có thể phải thay đổi.

Có thể tách hợp đồng và cung cấp implementation từ bên ngoài:

```java
interface OrderRepository {
    void save(Order order);
}

interface OrderNotifier {
    void sendConfirmation(Order order);
}

class PlaceOrderService {
    private final OrderRepository orders;
    private final OrderNotifier notifier;

    PlaceOrderService(OrderRepository orders, OrderNotifier notifier) {
        this.orders = orders;
        this.notifier = notifier;
    }

    void place(Order order) {
        orders.save(order);
        notifier.sendConfirmation(order);
    }
}
```

Service chỉ biết những hợp đồng nó cần. Composition root hoặc DI container chọn `SqlOrderRepository`, `SmtpOrderNotifier` hay implementation khác và cung cấp chúng khi tạo service. Trong kiểm thử, có thể truyền fake hoặc mock mà không cần database hay SMTP thật.

## 2. Tiêm qua constructor (Constructor Injection)

Constructor injection cung cấp dependency thông qua tham số của constructor. Đây thường là lựa chọn mặc định cho dependency bắt buộc, tức là thành phần không thể thực hiện đúng trách nhiệm nếu thiếu dependency đó.

```java
interface PaymentPort {
    PaymentResult charge(PaymentRequest request);
}

class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    PaymentResult checkout(PaymentRequest request) {
        return payments.charge(request);
    }
}
```

`CheckoutService` không thể được tạo hợp lệ nếu không có `PaymentPort`. Trường `final` giúp dependency không bị thay đổi sau khi đối tượng được tạo. Khi constructor hoàn tất, đối tượng đã có đủ dependency bắt buộc để hoạt động.

### 2.1. Ưu điểm

- **Thể hiện dependency rõ ràng:** người đọc nhìn vào constructor biết đối tượng cần những gì.
- **Bảo đảm trạng thái khởi tạo hợp lệ:** không có khoảng thời gian đối tượng tồn tại nhưng thiếu dependency bắt buộc.
- **Hỗ trợ tính bất biến:** có thể lưu dependency trong trường `final` và không thay thế tùy tiện.
- **Dễ kiểm thử:** test có thể truyền fake hoặc mock trực tiếp.
- **Phát hiện phụ thuộc quá nhiều:** constructor có quá nhiều tham số là tín hiệu lớp có thể đang đảm nhận nhiều trách nhiệm hoặc cần gom một nhóm dependency có ý nghĩa.

### 2.2. Khi nào phù hợp?

Dùng constructor injection cho repository, gateway, clock, policy hoặc port mà mọi thao tác chính của đối tượng đều cần. Nếu thiếu dependency, việc tạo đối tượng nên thất bại sớm với lỗi rõ ràng thay vì để lỗi xuất hiện muộn khi một phương thức được gọi.

### 2.3. Hạn chế cần chú ý

Nếu một lớp có rất nhiều dependency bắt buộc, constructor sẽ dài. Không nên giải quyết bằng cách chuyển tất cả sang setter để constructor ngắn hơn. Hãy xem lại trách nhiệm của lớp, tách use case hoặc gom những dependency thực sự tạo thành một abstraction có ý nghĩa.

Constructor injection cũng không tự tạo liên kết lỏng nếu tham số là lớp triển khai cụ thể. Ví dụ `CheckoutService(SqlPaymentClient client)` vẫn gắn service với `SqlPaymentClient` dù đối tượng được truyền từ bên ngoài. Hợp đồng nên là `PaymentPort` nếu đó là abstraction phù hợp với nghiệp vụ.

## 3. Tiêm qua phương thức thiết lập (Setter/Method Injection)

Method injection cung cấp dependency sau khi đối tượng đã được tạo, thông qua một phương thức thiết lập hoặc cấu hình. Một dạng phổ biến là setter injection:

```java
interface AuditLogger {
    void record(String action, String actorId);
}

class ReportService {
    private AuditLogger auditLogger;

    public void setAuditLogger(AuditLogger auditLogger) {
        this.auditLogger = auditLogger;
    }

    void exportReport(String actorId) {
        // Xuất báo cáo...
        if (auditLogger != null) {
            auditLogger.record("REPORT_EXPORTED", actorId);
        }
    }
}
```

Ở đây, `AuditLogger` là dependency tùy chọn: báo cáo vẫn có thể được xuất khi không cấu hình audit logger. Nếu audit là yêu cầu bắt buộc của nghiệp vụ hoặc tuân thủ, thiết kế này không phù hợp vì service có thể hoạt động trong trạng thái thiếu audit.

### 3.1. Ưu điểm

- Có thể cấu hình dependency sau khi tạo đối tượng.
- Phù hợp với dependency tùy chọn hoặc một cấu hình có thể thay đổi theo vòng đời được xác định rõ.
- Có thể hữu ích khi framework hoặc API hiện có yêu cầu đối tượng được tạo trước rồi mới cấu hình.

### 3.2. Rủi ro

- **Đối tượng chưa hoàn chỉnh:** giữa lúc constructor kết thúc và setter được gọi, đối tượng có thể thiếu dependency.
- **Thay đổi sau khởi tạo:** dependency có thể bị thay thế khi đối tượng đang được sử dụng, gây khó dự đoán.
- **Kiểm tra null lặp lại:** mỗi thao tác phải xử lý trường hợp dependency chưa được thiết lập.
- **Khó kiểm thử thứ tự khởi tạo:** test có thể quên gọi setter và vô tình kiểm tra một trạng thái không đại diện cho production.

Nếu dùng setter injection, hãy xác định rõ dependency có thật sự tùy chọn hay không. Với dependency bắt buộc nhưng buộc phải thiết lập sau khi tạo, nên cân nhắc factory hoặc builder để chỉ trả về đối tượng sau khi cấu hình đầy đủ.

### 3.3. Phương thức cấu hình nhiều dependency

Một phương thức cấu hình có thể nhận một nhóm thiết lập liên quan:

```java
record ReportOptions(boolean includeDetails, String locale) {}

class ReportFormatter {
    private ReportOptions options;

    void configure(ReportOptions options) {
        this.options = options;
    }
}
```

`ReportOptions` ở đây là cấu hình, không nhất thiết là service dependency. Phân biệt dữ liệu cấu hình với dependency có hành vi giúp chữ ký rõ ràng hơn. Nếu cấu hình bắt buộc, cần bảo đảm `configure` được gọi trước khi formatter được sử dụng hoặc chuyển cấu hình thành tham số constructor.

## 4. Truyền dependency qua tham số phương thức (Parameter Injection)

Parameter injection cung cấp đối tượng cần dùng ngay tại lời gọi phương thức. Dependency chỉ cần cho một thao tác cụ thể có thể được truyền qua tham số thay vì lưu thành trường của đối tượng.

Ví dụ, một service tạo báo cáo chỉ cần `Clock` để xác định thời điểm cho một lần tạo báo cáo:

```java
import java.time.Clock;
import java.time.Instant;

class ReportService {
    Report create(ReportRequest request, Clock clock) {
        Instant generatedAt = Instant.now(clock);
        // Tạo báo cáo với thời điểm được cung cấp.
        return new Report(request.id(), generatedAt);
    }
}
```

Ở ví dụ này, `Clock` được truyền vào thao tác. Test có thể cung cấp `Clock.fixed(...)` để kết quả thời gian ổn định. Nếu `Clock` là dependency cần cho mọi thao tác của `ReportService`, constructor injection có thể diễn đạt tốt hơn. Nếu chỉ một thao tác cần nó, parameter injection tránh lưu một trường mà các phương thức khác không sử dụng.

### 4.1. Dùng cho dữ liệu và ngữ cảnh của một lần xử lý

Tham số phương thức đặc biệt phù hợp với dữ liệu thay đổi theo lần gọi:

- `RequestContext` chứa request ID, actor hoặc tenant đã được xác minh.
- `CancellationToken` hoặc deadline cho một tác vụ.
- `Locale` hoặc định dạng cần cho một lần xuất dữ liệu.
- `Clock` hoặc nguồn thời gian thay thế để kiểm thử.
- Một policy được chọn theo từng thao tác nếu việc lựa chọn đó thực sự thuộc caller.

```java
record RequestContext(String requestId, String actorId, String tenantId) {}

class OrderApplicationService {
    OrderResult place(
        RequestContext context,
        PlaceOrderCommand command
    ) {
        // Dùng context của lần gọi hiện tại.
        return createOrder(context.tenantId(), command);
    }

    private OrderResult createOrder(
        String tenantId,
        PlaceOrderCommand command
    ) {
        // Xử lý đơn hàng...
        return new OrderResult("created");
    }
}
```

Truyền context tường minh giúp tránh lưu `currentUser`, `currentTenant` hoặc `currentRequest` trong singleton mutable. Tuy nhiên, context phải được xác thực tại ranh giới tin cậy; việc truyền một `tenantId` không tự chứng minh caller được phép truy cập tenant đó.

### 4.2. Không biến tham số thành service locator

Tránh truyền một container tổng quát như `ApplicationContext`, `ServiceProvider` hoặc `Map<String, Object>` vào mọi phương thức rồi để phương thức tự tìm dependency:

```java
void checkout(ServiceProvider services) {
    PaymentPort payments = services.get(PaymentPort.class);
    OrderRepository orders = services.get(OrderRepository.class);
    // ...
}
```

Cách này che giấu dependency thật khỏi chữ ký và khiến phương thức phụ thuộc vào một cơ chế tra cứu tổng quát. Consumer không biết trước thao tác cần những gì; lỗi thiếu dependency chỉ xuất hiện lúc chạy. Hãy truyền đúng dependency hoặc dùng constructor injection cho dependency thuộc vòng đời của đối tượng.

## 5. Phân biệt ba hình thức

| Hình thức | Thời điểm cung cấp | Phù hợp với | Rủi ro chính |
|---|---|---|---|
| Constructor injection | Khi tạo đối tượng | Dependency bắt buộc trong suốt vòng đời đối tượng | Constructor dài nếu lớp có quá nhiều trách nhiệm |
| Setter/method injection | Sau khi tạo đối tượng, qua phương thức cấu hình | Dependency tùy chọn hoặc cấu hình theo vòng đời được kiểm soát | Đối tượng có thể ở trạng thái chưa hoàn chỉnh hoặc bị thay dependency |
| Parameter injection | Mỗi lần gọi phương thức | Dependency/ngữ cảnh chỉ cần cho một thao tác | Chữ ký phương thức có thể dài nếu truyền quá nhiều tham số |

Không có một hình thức phù hợp cho mọi trường hợp. Hãy chọn dựa trên vòng đời và tính bắt buộc của dependency, không chỉ dựa trên sở thích cú pháp hoặc framework đang dùng.

## 6. Kết hợp các hình thức trong cùng một ứng dụng

Một lớp có thể dùng constructor injection cho dependency cốt lõi và parameter injection cho dữ liệu theo từng lần gọi:

```java
interface InvoiceRepository {
    void save(Invoice invoice);
}

interface TaxPolicy {
    Money calculateTax(InvoiceDraft draft, TaxRegion region);
}

class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxPolicy taxPolicy;

    InvoiceService(InvoiceRepository invoices, TaxPolicy taxPolicy) {
        this.invoices = invoices;
        this.taxPolicy = taxPolicy;
    }

    Invoice issue(InvoiceDraft draft, TaxRegion region) {
        Money tax = taxPolicy.calculateTax(draft, region);
        Invoice invoice = Invoice.from(draft, tax);
        invoices.save(invoice);
        return invoice;
    }
}
```

`InvoiceRepository` và `TaxPolicy` là dependency bắt buộc của service nên được cung cấp qua constructor. `TaxRegion` thay đổi theo hóa đơn cụ thể nên được truyền qua tham số phương thức. Không cần giữ `TaxRegion` trong trường của service vì nó không phải trạng thái cố định của service.

Nếu một dependency chỉ cần trong một nhánh xử lý hiếm gặp, có thể truyền nó vào phương thức chuyên biệt hoặc tách nhánh đó thành một thành phần riêng. Tránh tạo một service có nhiều setter tùy chọn chỉ để hỗ trợ các nhánh chức năng không liên quan.

## 7. Vòng đời dependency và phạm vi sử dụng

Hình thức tiêm cần phù hợp với vòng đời của dependency và đối tượng nhận dependency.

- **Singleton:** thường được tạo một lần và dùng chung. Các dependency lưu trong trường nên an toàn khi dùng đồng thời; không lưu dữ liệu riêng của request vào trường mutable.
- **Request-scoped:** chỉ tồn tại trong một request. Không để singleton giữ trực tiếp một instance request-scoped sau khi request kết thúc; dùng provider/proxy của framework hoặc truyền dữ liệu theo tham số.
- **Session-scoped:** sống qua nhiều request của cùng session. Cần chính sách hết hạn và xử lý cập nhật đồng thời.
- **Transient/prototype:** được tạo mới theo yêu cầu. Cần làm rõ ai chịu trách nhiệm giải phóng tài nguyên nếu đối tượng mở file, socket hoặc tài nguyên cần đóng.

Constructor injection làm dependency gắn với vòng đời đối tượng nhận nó. Parameter injection có thể phù hợp hơn khi dependency chỉ hợp lệ hoặc chỉ cần trong một thao tác. Setter injection cần quy tắc rõ về thời điểm cấu hình và thời điểm được phép thay đổi.

## 8. Tiêm dependency qua framework và composition root

Trong ứng dụng dùng DI container, framework thường tạo và kết nối implementation dựa trên cấu hình hoặc annotation. Ví dụ minh họa với constructor injection:

```java
@Service
class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }
}

@Component
class VendorPaymentAdapter implements PaymentPort {
    // Implementation gọi SDK của nhà cung cấp.
}
```

Container tìm implementation phù hợp của `PaymentPort` và cung cấp cho `CheckoutService`. Nếu có nhiều implementation, cần cấu hình lựa chọn rõ ràng bằng qualifier, profile hoặc composition root. Không nên để logic nghiệp vụ tự truy vấn container.

Với ứng dụng nhỏ, có thể lắp ráp dependency thủ công tại composition root:

```java
PaymentPort paymentPort = new VendorPaymentAdapter(vendorClient);
CheckoutService checkout = new CheckoutService(paymentPort);
```

Điểm lắp ráp biết các lớp cụ thể; phần nghiệp vụ chỉ biết abstraction. Đây là nơi phù hợp để cấu hình môi trường và lựa chọn implementation.

## 9. Xử lý dependency tùy chọn

Trước khi dùng setter injection, hãy xác định dependency có thật sự tùy chọn không.

- Nếu thao tác nghiệp vụ vẫn đúng khi thiếu dependency, có thể dùng setter hoặc một abstraction có implementation mặc định phù hợp.
- Nếu dependency là bắt buộc để bảo đảm audit, phân quyền, transaction hoặc tính đúng đắn, hãy dùng constructor injection và thất bại sớm nếu không cung cấp được.
- Nếu chỉ một phương thức cần dependency, truyền qua tham số hoặc tách phương thức thành một collaborator riêng.

Không dùng `null` như một cách biểu diễn tùy chọn nếu nó khiến mọi caller phải đoán hành vi. Có thể dùng một implementation no-op khi ngữ nghĩa phù hợp và được tài liệu hóa, hoặc biểu diễn rõ tính tùy chọn trong API.

## 10. Tránh vòng phụ thuộc và constructor quá lớn

Nếu `OrderService` cần `CustomerService`, còn `CustomerService` lại cần `OrderService`, hai đối tượng có vòng phụ thuộc. DI container có thể báo lỗi tạo bean hoặc buộc cấu hình phức tạp. Đây thường là dấu hiệu ranh giới trách nhiệm chưa rõ.

Hãy xem xét:

1. Tách quy tắc chung thành một domain service hoặc policy có trách nhiệm rõ ràng.
2. Dùng event hoặc callback khi một bên chỉ cần thông báo kết quả, không cần gọi ngược trực tiếp.
3. Chuyển một use case điều phối sang application service thứ ba nếu nó thực sự điều phối hai năng lực.
4. Xem lại abstraction để mỗi module chỉ phụ thuộc vào phần hợp đồng cần dùng.

Constructor có quá nhiều dependency cũng là tín hiệu cần xem lại cohesion. Không nên tạo một `ServiceDependencies` chứa mọi service của ứng dụng chỉ để giảm số tham số; cách đó chỉ che giấu dependency thay vì giải quyết nó.

## 11. Kiểm thử các hình thức tiêm dependency

DI giúp thay implementation để kiểm thử từng thành phần ở ranh giới.

### 11.1. Kiểm thử constructor injection

Tạo service với fake dependency và xác minh hành vi:

```java
class FakePaymentPort implements PaymentPort {
    private PaymentRequest received;

    @Override
    public PaymentResult charge(PaymentRequest request) {
        received = request;
        return PaymentResult.approved("test-payment");
    }

    PaymentRequest receivedRequest() {
        return received;
    }
}
```

Test có thể tạo `CheckoutService` với fake và kiểm tra request được gửi đúng. Không cần khởi tạo client của nhà cung cấp.

### 11.2. Kiểm thử setter injection

Kiểm tra cả hai trường hợp đã cấu hình và chưa cấu hình nếu dependency thực sự tùy chọn. Nếu thiếu dependency bắt buộc làm thao tác âm thầm bỏ qua công việc, test nên phát hiện điều đó và thiết kế cần được xem lại.

### 11.3. Kiểm thử parameter injection

Truyền `Clock.fixed(...)`, context hoặc policy giả lập vào phương thức để kết quả có thể tái lập. Xác minh dữ liệu của một lần gọi không bị giữ lại và ảnh hưởng đến lần gọi tiếp theo.

### 11.4. Kiểm thử wiring và adapter

Unit test với fake không xác minh container đã cấu hình đúng implementation. Cần một số kiểm thử wiring hoặc integration test để xác nhận:

- Container cung cấp đúng implementation theo profile/qualifier.
- Adapter ánh xạ request, response và lỗi theo hợp đồng.
- Scope và vòng đời dependency đúng với đối tượng nhận.
- Không có vòng phụ thuộc hoặc dependency bắt buộc bị thiếu.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Dùng setter cho dependency bắt buộc | Đối tượng có thể được gọi trước khi cấu hình | Dùng constructor injection |
| Truyền lớp cụ thể qua constructor | Consumer vẫn phụ thuộc implementation | Phụ thuộc vào abstraction phù hợp |
| Truyền cả container vào phương thức | Dependency bị ẩn và tra cứu lúc chạy | Truyền đúng tham số hoặc inject qua constructor |
| Dùng parameter injection cho dependency mọi thao tác đều cần | Chữ ký lặp lại và caller phải truyền liên tục | Dùng constructor injection |
| Giữ request data trong singleton | Rò dữ liệu giữa request đồng thời | Truyền context theo tham số hoặc dùng scope đúng |
| Tạo nhiều setter để tránh constructor dài | Trạng thái khởi tạo khó kiểm soát | Xem lại trách nhiệm và cohesion của lớp |
| Dùng DI để che vòng phụ thuộc | Wiring phức tạp và khó hiểu | Tách trách nhiệm hoặc thay đổi hợp đồng cộng tác |

## 13. Quy trình chọn hình thức tiêm

Khi một thành phần cần dependency, hãy tự hỏi theo thứ tự:

1. **Dependency có bắt buộc để đối tượng hoạt động hợp lệ không?** Nếu có, ưu tiên constructor injection.
2. **Dependency có tùy chọn và đối tượng vẫn đúng khi thiếu không?** Nếu có, setter/method injection có thể phù hợp; mô tả rõ hành vi khi thiếu.
3. **Dependency chỉ cần cho một thao tác hoặc thay đổi theo từng lần gọi không?** Nếu có, truyền qua tham số phương thức.
4. **Dependency có vòng đời ngắn hơn đối tượng nhận không?** Nếu có, tránh giữ trực tiếp nó trong trường dài hạn; dùng provider/proxy hoặc truyền tường minh.
5. **Consumer có phụ thuộc vào lớp cụ thể không?** Nếu có, xác định abstraction theo nhu cầu của consumer và để implementation ở phía adapter.
6. **Có thể kiểm thử độc lập không?** Nếu không, xem lại ranh giới, cách khởi tạo và những dependency đang bị ẩn.

## 14. Checklist tự đánh giá

- Dependency bắt buộc có được cung cấp qua constructor không?
- Setter chỉ được dùng cho dependency thật sự tùy chọn hoặc cấu hình có vòng đời rõ ràng không?
- Dependency chỉ cần cho một lần xử lý có được truyền qua tham số không?
- Chữ ký phương thức có thể hiện rõ dữ liệu/ngữ cảnh mà thao tác cần không?
- Thành phần nghiệp vụ phụ thuộc vào abstraction thay vì lớp triển khai cụ thể không?
- Có tránh truyền DI container hoặc service locator vào logic nghiệp vụ không?
- Vòng đời dependency có tương thích với vòng đời đối tượng nhận không?
- Test có thể thay implementation bằng fake mà không cần hạ tầng thật không?
- Wiring test có xác minh cấu hình implementation, scope và qualifier không?

## Kết luận

Constructor injection phù hợp với dependency bắt buộc và giúp đối tượng được tạo ở trạng thái hợp lệ. Setter hoặc method injection phù hợp với dependency tùy chọn hay cấu hình sau khi tạo, nhưng cần kiểm soát trạng thái chưa hoàn chỉnh và việc thay thế dependency. Parameter injection phù hợp với dữ liệu, context hoặc collaborator chỉ cần cho một lần gọi. Chọn hình thức theo tính bắt buộc và vòng đời, kết hợp abstraction theo Dependency Inversion và lắp ráp implementation qua Dependency Injection, giúp hợp đồng cộng tác rõ ràng, dễ kiểm thử và ít phụ thuộc vào chi tiết triển khai.
