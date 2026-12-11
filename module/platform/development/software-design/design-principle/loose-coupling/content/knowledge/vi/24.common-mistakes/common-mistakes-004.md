# Dùng service locator để che giấu phụ thuộc bắt buộc

## Mục tiêu

Một lớp chỉ có thể thực hiện trách nhiệm của nó khi nhận được những cộng tác viên cần thiết. Ví dụ, use case đặt hàng cần repository để lưu đơn và cổng thanh toán để xác nhận giao dịch. Nếu các dependency này được khai báo trong constructor, người đọc có thể thấy ngay điều kiện để lớp hoạt động.

Service Locator làm mờ thông tin đó. Thay vì nhận dependency một cách tường minh, lớp truy cập một registry hoặc container dùng chung rồi tự tìm dịch vụ khi cần. Constructor có thể trông như không có tham số, nhưng phương thức bên trong vẫn cần database, clock, payment gateway hoặc một service khác để hoàn thành công việc.

Cách làm này che giấu phụ thuộc bắt buộc, khiến việc tạo đối tượng, kiểm thử, thay thế implementation và hiểu vòng đời trở nên khó hơn. Nó cũng tạo liên kết với cơ chế tra cứu toàn cục hoặc framework container. Một lớp có vẻ độc lập trên chữ ký nhưng thực tế phụ thuộc vào môi trường đã được cấu hình đúng.

Trong thiết kế liên kết lỏng, phụ thuộc cần được thể hiện qua hợp đồng rõ ràng và được cung cấp ở ranh giới tạo đối tượng. Bài học này giúp nhận diện service locator, phân biệt nó với dependency injection, lựa chọn cách truyền dependency phù hợp và chuyển đổi code hiện có an toàn.

Sau bài học, bạn có thể:

- Giải thích service locator và cách nó che giấu phụ thuộc bắt buộc.
- Nhận diện việc truy cập container, registry tĩnh hoặc global context từ logic ứng dụng.
- Phân biệt dependency injection với service locator.
- Hiểu tác động đến khả năng kiểm thử, vòng đời, concurrency và thay thế implementation.
- Dùng constructor injection cho dependency bắt buộc và factory/provider cho việc tạo đối tượng có chủ đích.
- Giữ việc tra cứu bean trong composition root hoặc adapter phù hợp.
- Chuyển dần code đang dùng service locator sang dependency tường minh.
- Đánh giá các ngoại lệ mà registry động có thể là lựa chọn hợp lý.

## 1. Service Locator là gì?

Service Locator là một đối tượng hoặc cơ chế trung tâm cung cấp khả năng tìm implementation theo tên, kiểu hoặc khóa. Consumer yêu cầu locator trả về dependency tại thời điểm chạy.

Ví dụ đơn giản:

~~~java
public final class ServiceLocator {
    private static final Map<Class<?>, Object> services = new HashMap<>();

    public static <T> T get(Class<T> type) {
        return type.cast(services.get(type));
    }
}
~~~

Một lớp sử dụng locator:

~~~java
public final class PlaceOrderService {
    public OrderResult execute(PlaceOrderCommand command) {
        OrderRepository orders =
            ServiceLocator.get(OrderRepository.class);

        PaymentPort payments =
            ServiceLocator.get(PaymentPort.class);

        // Execute the use case
        return null;
    }
}
~~~

Nhìn vào constructor, không thể biết PlaceOrderService cần OrderRepository và PaymentPort. Phụ thuộc chỉ lộ ra khi đọc sâu vào implementation hoặc khi chạy đúng nhánh code.

Một biến thể phổ biến là inject Spring ApplicationContext rồi gọi getBean:

~~~java
@Component
final class PlaceOrderService {
    private final ApplicationContext context;

    PlaceOrderService(ApplicationContext context) {
        this.context = context;
    }

    OrderResult execute(PlaceOrderCommand command) {
        OrderRepository orders =
            context.getBean(OrderRepository.class);
        // ...
        return null;
    }
}
~~~

Lớp này đã được Spring inject một dependency, nhưng dependency được inject lại là container. Nó vẫn tự tìm những cộng tác viên thực sự cần cho use case. Vì vậy, đây vẫn là Service Locator ở tầng ứng dụng.

## 2. Vì sao service locator che giấu phụ thuộc bắt buộc?

Một dependency là bắt buộc nếu lớp không thể hoàn thành trách nhiệm chính khi thiếu nó. Ví dụ, use case đặt hàng không thể lưu đơn nếu không có repository, và không thể xác nhận thanh toán nếu quy trình yêu cầu thanh toán.

Khi dùng constructor injection, điều kiện đó xuất hiện ngay trên chữ ký:

~~~java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }
}
~~~

Người tạo đối tượng phải cung cấp cả hai dependency. Nếu thiếu, lỗi xuất hiện ngay tại composition root hoặc lúc tạo instance.

Với service locator, constructor không phản ánh yêu cầu:

~~~java
public final class PlaceOrderService {
    public PlaceOrderService() {}

    public OrderResult execute(PlaceOrderCommand command) {
        PaymentPort payments =
            GlobalServices.get(PaymentPort.class);
        // ...
        return null;
    }
}
~~~

Đối tượng có thể được tạo thành công dù môi trường chưa đăng ký PaymentPort. Lỗi chỉ xuất hiện khi execute chạy đến dòng tra cứu. Điều này làm tăng thời gian giữa nguyên nhân và nơi phát hiện lỗi.

Có ba loại phụ thuộc cần phân biệt:

- **Bắt buộc:** luôn cần để lớp thực hiện trách nhiệm. Thường nên nhận qua constructor.
- **Tùy chọn thực sự:** tính năng có thể hoạt động đúng khi dependency không hiện diện. Nên biểu diễn rõ bằng Optional, strategy hoặc cấu hình.
- **Được tạo theo yêu cầu:** đối tượng chỉ cần tạo khi một nhánh nghiệp vụ xảy ra. Có thể dùng factory hoặc provider có kiểu.

Không nên dùng locator để biến dependency bắt buộc thành thứ có vẻ tùy chọn. Nếu thiếu service làm use case không thể hoạt động, hãy thể hiện yêu cầu đó ngay khi tạo đối tượng.

## 3. Service locator khác dependency injection như thế nào?

Hai cách đều có thể sử dụng container hoặc registry, nhưng quyền tìm dependency nằm ở vị trí khác nhau.

| Tiêu chí | Dependency injection | Service locator |
|---|---|---|
| Ai tìm implementation? | Composition root/container | Consumer |
| Dependency xuất hiện ở đâu? | Constructor, field hoặc method parameter | Trong thân phương thức qua lời gọi tra cứu |
| Có thể thấy yêu cầu khi đọc API lớp? | Thường có với constructor injection | Thường không |
| Thiếu dependency được phát hiện khi nào? | Lúc tạo object hoặc wiring | Khi code tra cứu hoặc sử dụng |
| Unit test | Truyền fake trực tiếp | Phải thiết lập registry/global state hoặc mock locator |
| Thay implementation | Composition root thay binding | Có thể cần sửa key, registry hoặc consumer |
| Phụ thuộc framework | Có thể giới hạn ở composition root | Dễ lan vào application/domain |

Dependency injection không nhất thiết đòi hỏi framework. Một factory thuần Java có thể tạo object và truyền dependency vào constructor. Spring, Guice hoặc container khác chỉ tự động hóa việc wiring.

Ví dụ wiring thủ công:

~~~java
OrderRepository orders = new JpaOrderRepository(entityManager);
PaymentPort payments = new HttpPaymentAdapter(httpClient);

PlaceOrderService placeOrder =
    new PlaceOrderService(orders, payments);
~~~

PlaceOrderService không biết ai tạo các implementation. Nó chỉ biết các hợp đồng mà nó cần.

Với service locator, consumer biết cả cách tìm dependency:

~~~java
PlaceOrderService placeOrder = new PlaceOrderService();
ServiceRegistry.register(OrderRepository.class, orders);
ServiceRegistry.register(PaymentPort.class, payments);
~~~

Consumer phải dựa vào registry và thời điểm đăng ký. Đó là một loại coupling bổ sung.

## 4. Phụ thuộc ẩn làm tăng temporal coupling

Temporal coupling xảy ra khi một thao tác chỉ hoạt động nếu một thao tác khác đã được thực hiện trước đó.

Service locator thường yêu cầu:

1. Khởi tạo registry.
2. Đăng ký implementation.
3. Cấu hình các key.
4. Tạo consumer.
5. Gọi consumer sau khi mọi đăng ký đã hoàn tất.

Nếu thứ tự sai, đối tượng có thể được tạo thành công nhưng thất bại khi chạy.

~~~mermaid
flowchart TD
    A[Initialize registry] --> B[Register repositories and gateways]
    B --> C[Create application service]
    C --> D[Invoke use case]
    B -. missing or late registration .-> E[Lookup failure at runtime]
    C -. consumer can exist before registry is ready .-> E
~~~

Constructor injection giảm loại phụ thuộc thứ tự này. Để tạo một instance hợp lệ, caller phải cung cấp đủ dependency. Không thể tạo object ở trạng thái thiếu cộng tác viên bắt buộc rồi hy vọng registry được cấu hình sau.

Temporal coupling vẫn có thể tồn tại ở hệ thống dependency injection nếu cấu hình lifecycle sai, nhưng nó tập trung ở composition root và thường được phát hiện khi khởi tạo context.

## 5. Tác động đến kiểm thử

Service locator làm test phụ thuộc vào trạng thái dùng chung. Test phải đăng ký dependency trước khi gọi code và dọn registry sau đó.

~~~java
@Test
void placesOrder() {
    GlobalServices.clear();
    GlobalServices.register(
        OrderRepository.class,
        new InMemoryOrderRepository()
    );
    GlobalServices.register(
        PaymentPort.class,
        StubPaymentPort.authorized()
    );

    PlaceOrderService service = new PlaceOrderService();

    service.execute(sampleCommand());
}
~~~

Các rủi ro:

- Test có thể quên đăng ký một service và chỉ thất bại khi chạy một nhánh cụ thể.
- Registry tĩnh làm test phụ thuộc thứ tự thực thi.
- Test chạy song song có thể ghi đè binding của nhau.
- Một test có thể để lại state ảnh hưởng test tiếp theo.
- Muốn thay dependency phải hiểu key và cơ chế đăng ký.
- Test đơn vị vô tình phải khởi động container hoặc cấu hình môi trường lớn.

Với constructor injection, test chỉ cần truyền fake:

~~~java
@Test
void placesOrderWhenPaymentIsAuthorized() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    StubPaymentPort payments = StubPaymentPort.authorized();

    PlaceOrderService service =
        new PlaceOrderService(orders, payments);

    OrderResult result = service.execute(sampleCommand());

    assertTrue(result.accepted());
    assertEquals(1, orders.savedCount());
}
~~~

Test mô tả rõ cộng tác viên nào được sử dụng. Mỗi test có state riêng và có thể chạy song song nếu fake được thiết kế độc lập.

## 6. Tác động đến vòng đời và quản lý tài nguyên

Container thường quản lý vòng đời bean: tạo, inject, khởi tạo, đóng và giải phóng tài nguyên. Khi application service tự tra cứu container, nó có thể vô tình giữ tham chiếu đến đối tượng có scope hoặc lifecycle không phù hợp.

Ví dụ:

- Lưu một request-scoped object vào singleton service.
- Giữ connection hoặc session lâu hơn thời gian cho phép.
- Tra cứu prototype bean nhưng không quản lý việc đóng tài nguyên.
- Dùng một instance mutable dùng chung giữa nhiều request.
- Lấy bean trong background task sau khi application context đã shutdown.

Dependency injection làm scope và vòng đời dễ thấy hơn trong wiring. Nếu cần dependency theo từng request hoặc từng tác vụ, hãy dùng abstraction rõ như provider/factory có contract về scope, hoặc truyền context của thao tác vào method.

Không nên giữ một dependency chỉ vì locator có thể trả về nó. Cần xác định ai sở hữu lifecycle và ai chịu trách nhiệm đóng tài nguyên.

## 7. Tác động đến Dependency Inversion và ranh giới module

Service locator thường làm application phụ thuộc vào một API hạ tầng để lấy dependency. Nếu domain hoặc use case gọi Spring ApplicationContext, module nghiệp vụ đã biết framework container.

Hướng phụ thuộc có thể trở thành:

~~~mermaid
flowchart TD
    D[Domain or application logic] --> C[Framework container API]
    C --> I[Infrastructure implementations]
~~~

Trong khi hướng mong muốn là application định nghĩa hợp đồng và adapter cung cấp implementation:

~~~mermaid
flowchart TD
    A[Application use case] --> P[Application-owned port]
    I[Infrastructure adapter] --> P
    R[Composition root] -. creates and wires .-> A
    R -. creates and wires .-> I
~~~

Dependency Inversion không chỉ là thay class cụ thể bằng interface. Nó còn yêu cầu policy cấp cao không bị buộc vào chi tiết hạ tầng. Nếu use case phải gọi ApplicationContext để lấy interface, nó vẫn phụ thuộc vào cơ chế hạ tầng.

Đặt container ở composition root. Application nhận các port qua constructor và không cần biết container nào đã tạo implementation.

## 8. Lựa chọn thay thế: constructor injection cho dependency bắt buộc

Constructor injection là lựa chọn mặc định khi một lớp luôn cần cộng tác viên để thực hiện trách nhiệm.

~~~java
public final class RefundService {
    private final PaymentPort payments;
    private final RefundRepository refunds;
    private final Clock clock;

    public RefundService(
        PaymentPort payments,
        RefundRepository refunds,
        Clock clock
    ) {
        this.payments = Objects.requireNonNull(payments);
        this.refunds = Objects.requireNonNull(refunds);
        this.clock = Objects.requireNonNull(clock);
    }
}
~~~

Ưu điểm:

- Dependency được công bố ngay trên API khởi tạo.
- Object không thể được tạo thiếu dependency bắt buộc.
- Field có thể là final và bất biến sau khi tạo.
- Unit test có thể thay implementation bằng fake.
- Caller quyết định implementation ở composition root.
- Việc review thay đổi dễ nhận ra khi một dependency mới được thêm.

Nếu constructor có quá nhiều tham số, đừng chuyển sang service locator để che danh sách. Hãy xem lớp có quá nhiều trách nhiệm hay không, có thể tách use case, gom dữ liệu cấu hình liên quan hoặc tạo parameter object có ý nghĩa hay không.

## 9. Lựa chọn thay thế: factory khi cần tạo đối tượng theo dữ liệu runtime

Một số dependency chỉ có thể được chọn khi đã biết dữ liệu của request, loại tài liệu hoặc định dạng đầu vào. Khi đó, factory tường minh có thể phù hợp hơn locator tổng quát.

Ví dụ, hệ thống xuất báo cáo theo định dạng:

~~~java
public interface ReportExporter {
    ExportedReport export(ReportData data);
}

public interface ReportExporterFactory {
    ReportExporter forFormat(ReportFormat format);
}
~~~

Use case nhận factory qua constructor:

~~~java
public final class ExportReportService {
    private final ReportExporterFactory exporters;

    public ExportReportService(ReportExporterFactory exporters) {
        this.exporters = exporters;
    }

    public ExportedReport execute(
        ReportFormat format,
        ReportData data
    ) {
        return exporters.forFormat(format).export(data);
    }
}
~~~

Factory làm rõ rằng use case cần khả năng chọn exporter theo ReportFormat. Implementation của factory có thể dùng map nội bộ, nhưng chi tiết registry được giới hạn ở adapter hoặc composition root.

Factory cần định nghĩa rõ hành vi khi format không được hỗ trợ: trả lỗi kiểu hóa, kết quả từ chối hoặc một fallback có ngữ nghĩa đã thống nhất. Không nên trả null hoặc chọn implementation mặc định im lặng.

## 10. Lựa chọn thay thế: Provider hoặc Lazy khi cần trì hoãn

Có trường hợp dependency hợp lệ nhưng chỉ cần tạo hoặc lấy khi một nhánh cụ thể chạy. Có thể dùng Provider, Supplier hoặc abstraction Lazy có kiểu rõ.

~~~java
public final class ArchiveService {
    private final Supplier<ArchiveWriter> writers;

    public ArchiveService(Supplier<ArchiveWriter> writers) {
        this.writers = writers;
    }

    public void archive(ArchiveCommand command) {
        ArchiveWriter writer = writers.get();
        writer.write(command);
    }
}
~~~

Đây vẫn là dependency tường minh: constructor nói rõ lớp cần khả năng cung cấp ArchiveWriter. Khác với locator tổng quát, caller không thể yêu cầu tùy ý một service bất kỳ bằng tên hoặc class.

Chỉ dùng provider khi trì hoãn có lý do, ví dụ:

- Khởi tạo tốn kém và nhánh sử dụng hiếm.
- Cần một instance mới cho mỗi tác vụ.
- Dependency có scope theo request hoặc transaction.
- Vòng đời được quản lý bởi framework nhưng cần truy cập có kiểm soát.

Không nên bọc mọi dependency trong Supplier để tránh khai báo constructor. Nếu object luôn cần service đó, inject trực tiếp đơn giản và rõ hơn.

## 11. Lựa chọn thay thế: parameter object có ý nghĩa

Khi một constructor có nhiều tham số cấu hình liên quan, có thể gom chúng thành một value object:

~~~java
public record RetryPolicy(
    int maxAttempts,
    Duration initialDelay,
    Duration maxDelay
) {
    public RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
    }
}
~~~

Sau đó:

~~~java
public final class PaymentRetryService {
    private final PaymentPort payments;
    private final RetryPolicy policy;

    public PaymentRetryService(
        PaymentPort payments,
        RetryPolicy policy
    ) {
        this.payments = payments;
        this.policy = policy;
    }
}
~~~

Parameter object nên nhóm dữ liệu có cùng ý nghĩa và quy tắc. Không tạo một ServiceContext hoặc ApplicationDependencies khổng lồ chứa hàng chục service để làm constructor ngắn lại. Đó chỉ là service locator được đổi tên nếu consumer có thể truy cập mọi dependency từ một túi đối tượng chung.

## 12. Service locator có khi nào hợp lý?

Không phải mọi tra cứu đều sai. Có những ranh giới mà lựa chọn động là một phần của trách nhiệm:

- Composition root cần lấy bean để wiring ứng dụng.
- Plugin host phải khám phá plugin theo metadata.
- Framework callback cần dispatch handler theo loại message.
- Một adapter tích hợp legacy phải chuyển đổi từ khóa bên ngoài sang implementation nội bộ.
- Hệ thống hỗ trợ extension do người dùng cài đặt với registry có kiểm soát.

Điểm quyết định là phạm vi và hợp đồng. Nếu dynamic lookup là chức năng cốt lõi, hãy đặt nó sau một interface chuyên biệt như HandlerRegistry hoặc PluginCatalog. Đừng đưa container tổng quát vào domain/application.

Một registry hợp lệ nên có:

- Tập khóa hoặc loại handler được định nghĩa.
- Quy tắc xử lý khóa không tồn tại.
- Validation lúc khởi động nếu có thể.
- Quyền sở hữu và lifecycle rõ.
- Hành vi xác định khi có nhiều implementation.
- Test cho đăng ký, khám phá và dispatch.
- Giới hạn để consumer không thể truy cập mọi bean trong ứng dụng.

Ở composition root, gọi container để lấy bean và kết nối object là bình thường. Vấn đề là để business object tự tra cứu dependency bắt buộc trong mỗi lần thực thi.

## 13. Không nhầm optional dependency với dependency bị giấu

Nếu một dependency thực sự tùy chọn, hãy biểu diễn tính tùy chọn trên hợp đồng:

~~~java
public final class OrderNotificationService {
    private final Optional<NotificationPort> notifications;

    public OrderNotificationService(
        Optional<NotificationPort> notifications
    ) {
        this.notifications = notifications;
    }

    public void notifyPlaced(Order order) {
        notifications.ifPresent(port -> port.orderPlaced(order));
    }
}
~~~

Điều này chỉ đúng nếu nghiệp vụ cho phép đặt hàng mà không gửi notification. Nếu thông báo là điều kiện bắt buộc của use case, dùng Optional sẽ che giấu một lỗi cấu hình và có thể làm mất thông báo.

Một lựa chọn khác là inject Null Object có hành vi xác định, nhưng chỉ khi no-op là semantics được chấp nhận. Không dùng Null Object để làm cho hệ thống có vẻ hoạt động trong khi một dependency thiết yếu bị thiếu.

Phân loại theo nghiệp vụ:

- Nếu thiếu dependency làm thao tác không thể hoàn tất đúng, đó là bắt buộc.
- Nếu thiếu dependency làm giảm một chức năng phụ trợ nhưng kết quả chính vẫn đúng, có thể là tùy chọn.
- Nếu dependency chỉ được chọn theo dữ liệu runtime, factory/strategy có thể phù hợp.
- Nếu dependency chưa sẵn sàng, đó là trạng thái lỗi hoặc readiness cần xử lý, không phải tự động biến thành optional.

## 14. Chuyển đổi code hiện có khỏi service locator

Không cần thay toàn bộ hệ thống trong một lần. Có thể refactor theo từng lớp:

1. **Tìm điểm tra cứu:** tìm ApplicationContext.getBean, static registry, global service map và helper locator.
2. **Liệt kê dependency thật:** xác định mỗi lớp tra cứu những service nào và ở nhánh nào.
3. **Phân loại dependency:** bắt buộc, tùy chọn hay cần factory theo dữ liệu runtime.
4. **Định nghĩa hợp đồng nhỏ:** dùng port do application sở hữu, không expose API container.
5. **Thêm constructor parameter:** chuyển dependency bắt buộc thành field final.
6. **Sửa composition root:** đăng ký implementation và truyền vào constructor.
7. **Thêm test trực tiếp:** tạo class bằng fake và kiểm tra hành vi không cần global registry.
8. **Xử lý dependency động:** dùng factory/provider chuyên biệt nếu cần.
9. **Xóa lookup cũ:** loại bỏ static registry và test setup không còn dùng.
10. **Kiểm tra scope/lifecycle:** xác nhận singleton, request scope và tài nguyên được quản lý đúng.
11. **Thêm architecture rule:** ngăn domain/application import container API nếu đó là ranh giới dự án.

Ví dụ trước và sau:

~~~java
// Before: hidden dependencies
final class CancelOrderService {
    void cancel(OrderId id) {
        OrderRepository orders =
            GlobalLocator.get(OrderRepository.class);
        RefundPort refunds =
            GlobalLocator.get(RefundPort.class);

        Order order = orders.getRequired(id);
        refunds.refund(order.paymentId());
        order.cancel();
        orders.save(order);
    }
}
~~~

~~~java
// After: explicit dependencies
final class CancelOrderService {
    private final OrderRepository orders;
    private final RefundPort refunds;

    CancelOrderService(
        OrderRepository orders,
        RefundPort refunds
    ) {
        this.orders = orders;
        this.refunds = refunds;
    }

    void cancel(OrderId id) {
        Order order = orders.getRequired(id);
        refunds.refund(order.paymentId());
        order.cancel();
        orders.save(order);
    }
}
~~~

Ví dụ chỉ minh họa wiring. Trong hệ thống thật, cần xác định transaction boundary và xử lý trường hợp refund thành công nhưng lưu trạng thái đơn thất bại. Refactor khỏi locator không tự giải quyết tính nguyên tử của nghiệp vụ.

## 15. Kiểm thử và bảo vệ ranh giới sau refactor

Sau khi thay locator bằng injection, cần kiểm tra các thuộc tính sau:

**Unit test**

- Có thể tạo service bằng constructor với fake dependency.
- Không cần static registry hoặc Spring context.
- Thiếu dependency bắt buộc không thể tạo object hợp lệ.
- Mỗi test có thể thiết lập hành vi riêng mà không ảnh hưởng test khác.

**Composition test**

- Container tạo được các bean bắt buộc.
- Không có binding trùng hoặc thiếu.
- Scope và lifecycle phù hợp.
- Cấu hình chọn implementation hợp lệ.

**Architecture test**

- Domain/application không phụ thuộc container API.
- Chỉ composition root hoặc adapter được phép truy cập registry.
- Không có helper static toàn cục được import vào use case.

**Integration test**

- Adapter thực sự được inject.
- Transaction, connection và resource lifecycle hoạt động đúng.
- Dynamic registry hoặc plugin catalog dispatch đúng handler.

Một tiêu chí hữu ích là có thể đọc constructor của một application service và hiểu phần lớn cộng tác viên cần thiết mà không phải mở thân phương thức. Điều đó không có nghĩa mọi dependency gián tiếp đều phải liệt kê, nhưng các dependency bắt buộc nên hiện rõ.

## 16. Những sai lầm thường gặp

**Đưa ApplicationContext vào mọi service.** Consumer vẫn tự tìm dependency và bị gắn với framework. Giữ container ở composition root.

**Dùng static registry để tránh constructor dài.** Dependency ẩn và global state làm test khó cô lập. Phân loại trách nhiệm và inject những gì thực sự cần.

**Đăng ký dependency sau khi tạo consumer.** Tạo temporal coupling và lỗi chỉ xuất hiện khi chạy. Wiring phải hoàn tất trước khi ứng dụng nhận request.

**Dùng Optional cho dependency bắt buộc.** Hệ thống có thể bỏ qua chức năng cốt lõi khi cấu hình thiếu. Biểu diễn optional chỉ khi nghiệp vụ cho phép.

**Dùng một context object chứa mọi service.** Nó trở thành locator trá hình. Dùng constructor parameters hoặc parameter object có ý nghĩa và phạm vi hẹp.

**Dùng factory cho mọi dependency.** Nếu service luôn cần một cộng tác viên, factory chỉ thêm lớp gián tiếp. Chỉ trì hoãn hoặc chọn implementation khi có lý do cụ thể.

**Để domain tự tìm repository hoặc clock.** Domain bị gắn với cơ chế hạ tầng. Truyền dữ liệu hoặc dependency qua constructor/method phù hợp.

**Chỉ xóa locator mà không kiểm tra lifecycle.** Dependency có thể được inject nhưng sai scope hoặc bị giữ quá lâu. Kiểm thử vòng đời và ownership.

**Giữ registry động không có hợp đồng.** Key không hợp lệ, handler trùng hoặc fallback không rõ có thể tạo lỗi runtime. Định nghĩa tập khóa, validation và hành vi lỗi.

## Kết luận

Service locator che giấu phụ thuộc bắt buộc bằng cách để consumer tự tìm service trong registry hoặc container. Điều đó làm constructor không còn phản ánh điều kiện để lớp hoạt động, tăng temporal coupling, global state và chi phí kiểm thử. Với dependency bắt buộc, hãy dùng constructor injection và để composition root chọn implementation. Với lựa chọn theo dữ liệu runtime hoặc khởi tạo trì hoãn, dùng factory/provider có kiểu và hợp đồng hẹp. Chỉ giữ registry ở ranh giới thực sự cần khám phá động, có validation và lifecycle rõ. Khi dependency hiện ra trong hợp đồng của lớp, việc tạo, kiểm thử và thay đổi implementation trở nên dễ kiểm soát hơn.
