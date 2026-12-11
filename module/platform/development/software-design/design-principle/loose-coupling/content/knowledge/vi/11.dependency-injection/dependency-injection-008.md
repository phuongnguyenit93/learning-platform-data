# Tránh container hoặc context toàn cục trong logic nghiệp vụ

Dependency Injection (DI) giúp một thành phần nhận các phụ thuộc cần thiết từ bên ngoài. Trong ứng dụng dùng framework, một DI container hoặc application context có thể tạo đối tượng, quản lý vòng đời và kết nối implementation. Những công cụ này hữu ích tại điểm khởi tạo ứng dụng, nhưng nếu logic nghiệp vụ tự truy cập container hoặc một context toàn cục để lấy dịch vụ, phụ thuộc sẽ bị ẩn và ranh giới cộng tác trở nên khó kiểm soát.

Ví dụ, một use case gọi `ApplicationContextProvider.getBean(PaymentPort.class)` bên trong phương thức xử lý. Nhìn vào constructor, người đọc không biết use case cần thanh toán. Khi chạy, hành vi của nó còn phụ thuộc vào một container được cấu hình ở nơi khác. Unit test phải dựng hoặc giả lập context toàn cục, và nhiều test có thể ảnh hưởng lẫn nhau nếu cùng thay đổi trạng thái dùng chung.

Thiết kế liên kết lỏng nên làm cho phụ thuộc được thể hiện rõ tại ranh giới của thành phần. Hãy để container tạo và tiêm dependency ở Composition Root; logic nghiệp vụ nhận đúng các abstraction cần dùng qua constructor hoặc một hợp đồng rõ ràng. Nhờ vậy, thành phần dễ hiểu, kiểm thử và thay thế hơn.

## 1. Phân biệt DI container với việc tự tìm dependency

DI container là công cụ quản lý việc tạo và kết nối các đối tượng. Ví dụ, container có thể biết rằng `PaymentPort` được triển khai bởi `AcmePaymentAdapter`, và cần tạo `PaymentClient` trước khi tạo adapter đó.

Đây là cấu hình hợp lý ở điểm khởi tạo:

```java
@Configuration
class ApplicationConfiguration {
    @Bean
    PaymentPort paymentPort(PaymentClient client) {
        return new AcmePaymentAdapter(client);
    }

    @Bean
    PlaceOrderService placeOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        return new PlaceOrderService(orders, payments);
    }
}
```

Container phân giải dependency và truyền chúng vào constructor của các đối tượng. Bản thân `PlaceOrderService` không cần biết container tồn tại.

Một cách sử dụng khác là để lớp nghiệp vụ tự truy vấn container:

```java
class PlaceOrderService {
    PlaceOrderResult place(PlaceOrderCommand command) {
        PaymentPort payments =
                ApplicationContextProvider.getBean(PaymentPort.class);

        // Xử lý đặt hàng và thanh toán
        // ...
    }
}
```

Đây là **Service Locator**: thành phần chủ động yêu cầu một dependency từ một registry hoặc container khi cần. Khi registry được truy cập qua biến static hoặc context toàn cục, nó trở thành một service locator toàn cục.

Sự khác biệt cốt lõi:

| Cách tổ chức | Ai chọn và cung cấp dependency? | Phụ thuộc có hiển thị không? |
|---|---|---|
| Constructor Injection | Điểm khởi tạo hoặc DI container | Có, qua tham số constructor |
| Setter/Method Injection | Thành phần lắp ghép gọi setter hoặc phương thức cấu hình | Có, nhưng có thể chưa đầy đủ trước khi cấu hình |
| Service Locator | Thành phần tự truy vấn registry khi chạy | Thường bị ẩn trong thân phương thức |
| Global Context | Bất kỳ thành phần nào cũng có thể truy cập context dùng chung | Khó biết ai cần gì và khi nào |

DI container vẫn có thể được dùng rộng rãi. Điều cần tránh là làm cho mã nghiệp vụ phụ thuộc trực tiếp vào container như một kho dịch vụ toàn cục.

## 2. Vì sao container hoặc context toàn cục làm tăng liên kết?

Một context toàn cục thường cung cấp cách truy cập tới nhiều đối tượng, cấu hình hoặc tài nguyên thông qua một điểm dùng chung. Điều này có vẻ tiện lợi vì bất kỳ lớp nào cũng có thể lấy dependency mà không cần thay đổi constructor. Tuy nhiên, sự tiện lợi đó tạo ra các phụ thuộc khó nhìn thấy.

### Phụ thuộc bị ẩn

Một lớp có thể chỉ có constructor rỗng nhưng bên trong cần repository, clock, gateway và publisher. Người đọc không thể xác định đầy đủ yêu cầu cộng tác bằng cách xem chữ ký constructor.

### Khó kiểm thử độc lập

Test phải khởi tạo context thật, cấu hình bean, thay thế bean hoặc đặt trạng thái static trước khi gọi phương thức. Các test có thể phụ thuộc thứ tự chạy hoặc làm rò rỉ trạng thái sang nhau.

### Khó thay implementation

Nếu use case gọi trực tiếp container và yêu cầu một lớp cụ thể, việc đổi implementation hoặc chạy fake trong test cần thay đổi cách truy vấn toàn cục. Abstraction có thể tồn tại nhưng không còn giúp ích vì logic nghiệp vụ vẫn biết cơ chế tìm đối tượng.

### Vòng đời không rõ ràng

Một context có thể chứa singleton, request-scoped bean, prototype hoặc tài nguyên cần đóng. Nếu thành phần tự lấy object từ context, nó có thể giữ nhầm một dependency có vòng đời ngắn trong một object sống lâu hơn.

### Khó theo dõi trong môi trường đồng thời

Trạng thái static có thể bị chia sẻ giữa nhiều request, thread hoặc test. Nếu context cho phép thay đổi cấu hình hay registry khi ứng dụng đang chạy, hành vi có thể phụ thuộc vào thời điểm truy cập.

### Vi phạm ranh giới kiến trúc

Mã nghiệp vụ bắt đầu biết framework, annotation, API của container hoặc cơ chế tra cứu bean. Khi thay framework hoặc chạy use case ở một tiến trình khác, phần nghiệp vụ cũng phải thay đổi.

Vì vậy, một dependency được lấy từ context toàn cục vẫn là dependency. Việc không khai báo nó trong constructor không làm nó biến mất; chỉ khiến nó khó phát hiện hơn.

## 3. Constructor Injection làm rõ hợp đồng cộng tác

Một use case nên khai báo những dịch vụ mà nó cần trong constructor:

```java
class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments,
            Clock clock) {
        this.orders = orders;
        this.payments = payments;
        this.clock = clock;
    }

    PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(command, clock.instant());
        orders.save(order);

        ChargeResult result = payments.charge(
                new ChargeRequest(
                        order.id(),
                        order.total(),
                        command.idempotencyKey()));

        return order.applyPaymentResult(result);
    }
}
```

Từ constructor có thể biết dịch vụ cần repository, cổng thanh toán và clock. Mỗi phụ thuộc là một phần của hợp đồng cộng tác.

Một số lợi ích:

- **Minh bạch:** người đọc biết thành phần cần gì để hoạt động.
- **Bất biến sau khởi tạo:** các trường `final` được gán khi tạo đối tượng và không bị thay thế tùy tiện.
- **Kiểm thử dễ:** test truyền fake hoặc stub trực tiếp.
- **Thay implementation dễ:** use case chỉ biết abstraction, còn Composition Root quyết định adapter cụ thể.
- **Phát hiện thiết kế quá tải:** constructor có quá nhiều dependency thường cho thấy thành phần đang đảm nhiệm nhiều trách nhiệm hoặc có ranh giới chưa rõ.

Không nên giải quyết constructor quá dài bằng cách truyền một context tổng quát chứa hàng chục service. Làm như vậy chỉ chuyển danh sách dependency bị ẩn từ container toàn cục sang một object có tên khác. Hãy xem xét tách trách nhiệm hoặc gom một nhóm cộng tác thực sự có cùng ý nghĩa nghiệp vụ thành một abstraction nhỏ.

## 4. So sánh cách viết phụ thuộc ẩn và phụ thuộc tường minh

Giả sử dịch vụ lập hóa đơn cần lấy dữ liệu đơn hàng, tính thời điểm phát hành và gửi hóa đơn.

Cách dùng global context:

```java
class InvoiceService {
    void issue(OrderId orderId) {
        OrderRepository orders =
                AppContext.get(OrderRepository.class);

        InvoiceSender sender =
                AppContext.get(InvoiceSender.class);

        Clock clock = AppContext.get(Clock.class);

        Order order = orders.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        Invoice invoice = Invoice.from(order, clock.instant());
        sender.send(invoice);
    }
}
```

Cách này không cho biết dependency qua API của lớp. Nếu một test chỉ muốn kiểm tra cách lập hóa đơn, nó vẫn phải cấu hình `AppContext` và đăng ký các implementation.

Cách tiêm qua constructor:

```java
class InvoiceService {
    private final OrderRepository orders;
    private final InvoiceSender sender;
    private final Clock clock;

    InvoiceService(
            OrderRepository orders,
            InvoiceSender sender,
            Clock clock) {
        this.orders = orders;
        this.sender = sender;
        this.clock = clock;
    }

    void issue(OrderId orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        Invoice invoice = Invoice.from(order, clock.instant());
        sender.send(invoice);
    }
}
```

Cả hai cách đều có thể lấy được cùng implementation khi chạy thật. Nhưng cách thứ hai thể hiện rõ ràng hợp đồng của `InvoiceService`, cho phép tạo đối tượng trong test hoặc một ứng dụng khác mà không cần context toàn cục.

## 5. Dùng container tại Composition Root, không dùng nó như API nghiệp vụ

Composition Root là nơi hợp lý để framework hoặc DI container được sử dụng. Nó biết cấu hình môi trường, implementation cụ thể, vòng đời đối tượng và cách tạo các adapter.

Ví dụ, trong ứng dụng Spring, cấu hình có thể lắp ghép:

```java
@Configuration
class BillingConfiguration {
    @Bean
    InvoiceService invoiceService(
            OrderRepository orders,
            InvoiceSender sender,
            Clock clock) {
        return new InvoiceService(orders, sender, clock);
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Lớp nghiệp vụ không cần import `ApplicationContext`, `BeanFactory` hoặc annotation để lấy dependency. Framework gọi cấu hình, tạo bean và truyền dependency vào constructor.

Một quy tắc thực hành hữu ích là giữ các API truy vấn container trong tầng bootstrap hoặc cấu hình. Nếu một lớp nghiệp vụ có dòng như `context.getBean(...)`, `container.resolve(...)` hoặc `GlobalServices.current()`, hãy xem đó là dấu hiệu cần rà soát.

Đôi khi framework yêu cầu một factory hoặc callback để tạo đối tượng động. Khi đó, có thể tiêm một abstraction hẹp như `PaymentClientFactory` hoặc `ReportGeneratorFactory` thay vì toàn bộ container:

```java
interface ReportGeneratorFactory {
    ReportGenerator forFormat(ReportFormat format);
}

class ReportService {
    private final ReportGeneratorFactory generators;

    ReportService(ReportGeneratorFactory generators) {
        this.generators = generators;
    }

    void generate(ReportRequest request) {
        ReportGenerator generator =
                generators.forFormat(request.format());

        generator.generate(request);
    }
}
```

Factory thể hiện rõ loại đối tượng cần tạo và lựa chọn hợp lệ. Nó có thể được triển khai bằng DI container ở tầng ngoài, nhưng phần nghiệp vụ chỉ biết factory theo hợp đồng. Nếu số lựa chọn hữu hạn và có thể tiêm trực tiếp, hãy ưu tiên cách đơn giản hơn.

## 6. Context toàn cục khác với dữ liệu ngữ cảnh được truyền tường minh

Không phải mọi object có tên `Context` đều là vấn đề. Một số nghiệp vụ thực sự cần thông tin gắn với một lần thực thi, chẳng hạn:

- Mã tenant hoặc tổ chức đang xử lý.
- Người dùng hiện tại và quyền đã xác thực.
- Ngôn ngữ hoặc múi giờ áp dụng cho yêu cầu.
- Correlation ID để liên kết log và trace.
- Thời hạn xử lý hoặc thông tin truy vết của một workflow.

Những dữ liệu này khác với container chứa mọi service của ứng dụng. Chúng là dữ liệu đầu vào của một thao tác và nên được mô hình hóa thành một kiểu hẹp, bất biến, có ý nghĩa.

Ví dụ:

```java
record RequestContext(
        TenantId tenantId,
        UserId actorId,
        Locale locale,
        String correlationId) {
}

record UpdateProfileCommand(
        UserId targetUser,
        String displayName,
        RequestContext context) {
}
```

Nếu nhiều thao tác cần cùng một tập dữ liệu request, một context tường minh có thể hữu ích. Tuy nhiên, đừng đưa repository, payment gateway, mail sender hoặc các service khác vào `RequestContext`. Làm như vậy sẽ biến nó thành service locator trá hình.

Cũng cần cẩn trọng với `ThreadLocal` hoặc context được lưu ngầm theo thread. Cơ chế này có thể hữu ích để tích hợp logging hoặc tracing, nhưng không nên là cách duy nhất để truyền dữ liệu nghiệp vụ quan trọng. Thread pool có thể tái sử dụng thread; tác vụ bất đồng bộ có thể chạy ở thread khác; dữ liệu context có thể bị thiếu hoặc rò rỉ nếu không được xóa đúng lúc.

Nếu framework cung cấp request context, adapter ở biên có thể đọc nó và chuyển thông tin cần thiết thành command hoặc context tường minh trước khi gọi use case.

## 7. Vì sao static global và singleton toàn cục cần được cân nhắc?

Một singleton do container quản lý không tự động là anti-pattern. Singleton scope có thể phù hợp cho một service không giữ trạng thái theo request, chẳng hạn serializer bất biến hoặc client thread-safe được tái sử dụng.

Vấn đề nằm ở **cách truy cập** và **trạng thái**:

- Một singleton được tiêm qua constructor vẫn là dependency hiển thị và có thể thay thế.
- Một singleton được truy cập qua static global khiến mọi lớp có thể lấy nó mà không khai báo nhu cầu.
- Một singleton mutable dùng chung có thể tạo race condition nếu nhiều request thay đổi trạng thái đồng thời.
- Một singleton giữ dependency có vòng đời ngắn có thể gây lỗi vòng đời hoặc giữ tham chiếu quá lâu.

Bảng sau giúp phân biệt:

| Trường hợp | Đánh giá |
|---|---|
| Service không trạng thái, thread-safe, được container tạo và tiêm | Thường phù hợp |
| Hằng số bất biến hoặc hàm thuần không có phụ thuộc runtime | Thường phù hợp |
| Singleton mutable truy cập qua biến static từ nhiều nơi | Rủi ro cao |
| Global context cho phép mọi lớp lấy mọi bean | Tạo phụ thuộc ẩn |
| Request-scoped dependency được giữ trong singleton qua tham chiếu không an toàn | Có thể gây lỗi vòng đời và dữ liệu giữa request |

Không cần cấm static một cách máy móc. Hãy đánh giá xem đối tượng có trạng thái thay đổi, phụ thuộc runtime, tài nguyên cần quản lý hoặc nhu cầu thay thế trong test hay không. Nếu có, hãy cân nhắc đưa nó thành dependency tường minh.

## 8. Kiểm thử khi không có context toàn cục

Khi dependency được tiêm trực tiếp, test có thể tạo đối tượng với fake implementation mà không khởi động framework:

```java
class FakeInvoiceSender implements InvoiceSender {
    private Invoice sentInvoice;

    @Override
    public void send(Invoice invoice) {
        this.sentInvoice = invoice;
    }

    Invoice sentInvoice() {
        return sentInvoice;
    }
}

@Test
void issueUsesInjectedSenderAndClock() {
    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    FakeInvoiceSender sender = new FakeInvoiceSender();

    Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC);

    orders.save(sampleOrder());

    InvoiceService service =
            new InvoiceService(orders, sender, fixedClock);

    service.issue(sampleOrder().id());

    assertNotNull(sender.sentInvoice());
    assertEquals(
            Instant.parse("2026-01-15T10:00:00Z"),
            sender.sentInvoice().issuedAt());
}
```

Test kiểm soát được repository, sender và thời gian. Nó không cần khởi động DI container, thay bean trong application context hoặc dọn một biến static sau khi chạy.

Có thể bổ sung các loại kiểm thử:

- **Unit test:** kiểm tra logic nghiệp vụ bằng fake hoặc stub.
- **Composition test:** kiểm tra cấu hình tạo đúng đồ thị dependency cho môi trường.
- **Integration test:** kiểm tra adapter thật giao tiếp đúng với database hoặc dịch vụ ngoài.
- **Architecture test:** kiểm tra package nghiệp vụ không phụ thuộc vào package framework hoặc container nếu kiến trúc yêu cầu.

Một ứng dụng vẫn cần integration test cho cấu hình DI. Nhưng không cần biến mọi unit test thành test khởi động toàn bộ context.

## 9. Khi cần tạo dependency theo từng lần gọi

Một số dependency không thể tạo một lần khi khởi động vì cần dữ liệu của từng request, chẳng hạn tạo một bộ xử lý theo định dạng file hoặc một phiên giao dịch riêng. Điều đó không có nghĩa là logic nghiệp vụ cần truy cập container toàn cục.

Hãy tiêm factory hoặc provider hẹp:

```java
interface ExportSessionFactory {
    ExportSession open(ExportFormat format);
}

class ExportService {
    private final ExportSessionFactory sessions;

    ExportService(ExportSessionFactory sessions) {
        this.sessions = sessions;
    }

    void export(ExportRequest request) {
        try (ExportSession session =
                     sessions.open(request.format())) {
            session.write(request.data());
        }
    }
}
```

Factory làm rõ đối tượng nào được tạo và ai chịu trách nhiệm đóng nó. Adapter hoặc factory implementation có thể dùng container để tạo session nếu cần, nhưng chi tiết đó nằm ngoài logic nghiệp vụ.

Nếu chỉ có một implementation cố định, tiêm trực tiếp object thường đơn giản hơn factory. Chỉ dùng factory/provider khi nhu cầu tạo theo từng lần gọi hoặc lựa chọn động là một phần thực sự của hợp đồng.

## 10. Những sai lầm thường gặp

- **Gọi `getBean` hoặc `resolve` trong use case:** phụ thuộc không xuất hiện trong constructor và logic bị gắn với framework.
- **Tạo một `ApplicationContextProvider` static:** biến container thành service locator toàn cục.
- **Truyền toàn bộ container vào một service:** service có thể lấy bất kỳ dependency nào, làm hợp đồng không giới hạn.
- **Tạo `ApplicationContext` tổng quát cho request:** trộn dữ liệu request với dịch vụ hạ tầng.
- **Dùng `ThreadLocal` làm nguồn duy nhất cho dữ liệu nghiệp vụ:** khó theo dõi qua thread pool và xử lý bất đồng bộ.
- **Dùng singleton mutable không an toàn:** trạng thái giữa các request có thể ảnh hưởng lẫn nhau.
- **Dùng factory chỉ để che container:** factory vẫn phơi bày mọi bean thay vì một khả năng tạo cụ thể.
- **Khởi động container cho mọi unit test:** test chậm và kiểm tra nhiều wiring không liên quan đến hành vi cần xác minh.
- **Cấm mọi singleton hoặc static:** loại bỏ cả những trường hợp bất biến, thuần hoặc thread-safe mà không có lợi ích thiết kế.

## 11. Quy trình loại bỏ phụ thuộc vào context toàn cục

Khi gặp một lớp nghiệp vụ truy cập container, hãy thực hiện:

1. **Tìm dependency thực sự:** liệt kê các service mà phương thức đang lấy từ context.
2. **Xác định trách nhiệm:** mỗi dependency phục vụ quyết định nghiệp vụ hoặc thao tác kỹ thuật nào?
3. **Thiết kế abstraction phù hợp:** dùng port hoặc interface theo nhu cầu của thành phần, không sao chép API của framework.
4. **Đưa dependency vào constructor:** lưu trong trường `final` nếu vòng đời đối tượng cho phép.
5. **Lắp ghép tại Composition Root:** để DI container chọn implementation và tạo object graph.
6. **Nếu cần tạo động, tiêm factory hẹp:** chỉ công khai khả năng tạo đối tượng cần thiết.
7. **Chuyển dữ liệu request tường minh:** truyền tenant, actor, locale hoặc correlation ID qua command/context phù hợp.
8. **Viết test độc lập:** dùng fake để xác minh hành vi mà không cần global context.
9. **Rà soát vòng đời và đồng thời:** kiểm tra scope, ThreadLocal, mutable singleton và tài nguyên cần đóng.

## 12. Checklist

- [ ] Constructor thể hiện đầy đủ các dependency cần thiết của logic nghiệp vụ.
- [ ] Use case không gọi API của DI container hoặc application context.
- [ ] Không có service locator toàn cục được dùng để tìm service từ phần lõi.
- [ ] Container chỉ được sử dụng tại Composition Root hoặc tầng tích hợp được kiểm soát.
- [ ] Các abstraction phản ánh nhu cầu của ứng dụng thay vì sao chép framework.
- [ ] Request context chỉ chứa dữ liệu ngữ cảnh cần thiết, không chứa toàn bộ service.
- [ ] Dữ liệu quan trọng không chỉ được truyền ngầm qua ThreadLocal hoặc static state.
- [ ] Singleton dùng chung là bất biến hoặc an toàn với truy cập đồng thời.
- [ ] Factory/provider chỉ được tiêm khi thực sự cần tạo dependency động.
- [ ] Unit test có thể chạy với fake mà không khởi động toàn bộ container.
- [ ] Composition và integration test kiểm tra cấu hình cùng vòng đời ở phạm vi phù hợp.

Tránh container hoặc context toàn cục trong logic nghiệp vụ giúp phụ thuộc được công khai, có thể thay thế và kiểm thử độc lập. DI container vẫn là công cụ hữu ích để tạo và kết nối đối tượng tại điểm khởi tạo; phần lõi chỉ cần nhận các hợp đồng mà nó thực sự sử dụng. Kết hợp constructor injection, Composition Root và context dữ liệu tường minh sẽ giảm phụ thuộc ẩn, giữ ranh giới cộng tác rõ ràng và hạn chế tác động dây chuyền khi thay đổi implementation.

