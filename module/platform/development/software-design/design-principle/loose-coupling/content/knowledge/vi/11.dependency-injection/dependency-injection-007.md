# Kiểm tra hợp lệ của phụ thuộc khi khởi tạo

Dependency injection (DI) giúp một thành phần nhận các collaborator cần thiết từ bên ngoài thay vì tự tìm hoặc tự tạo chúng. Tuy nhiên, việc truyền một object vào constructor chưa bảo đảm object đó có thể được sử dụng an toàn. Phụ thuộc có thể bị `null`, thiếu cấu hình, không tương thích với yêu cầu của thành phần, có vòng đời không phù hợp hoặc chưa được lắp ghép đúng trong ứng dụng.

Nếu một phụ thuộc không hợp lệ chỉ được phát hiện sau khi một yêu cầu nghiệp vụ chạy, lỗi thường xuất hiện ở nơi xa điểm cấu hình và khó xác định nguyên nhân. Kiểm tra hợp lệ ngay khi khởi tạo giúp phát hiện lỗi sớm, làm rõ hợp đồng constructor và ngăn một object được tạo trong trạng thái không thể hoạt động đúng.

Trong thiết kế liên kết lỏng, kiểm tra hợp lệ cần được đặt đúng nơi: constructor bảo vệ điều kiện của chính object; composition root xác minh việc lắp ghép các implementation; cấu hình được kiểm tra tại biên tiếp nhận; readiness của hệ thống bên ngoài được đánh giá bằng cơ chế vận hành riêng. Sau bài học này, bạn có thể:

- Xác định phụ thuộc bắt buộc, tùy chọn và các điều kiện hợp lệ của chúng.
- Kiểm tra null, cấu hình và bất biến ngay tại thời điểm khởi tạo.
- Phân biệt kiểm tra object với kiểm tra khả năng sẵn sàng của dịch vụ bên ngoài.
- Nhận diện lỗi vòng đời và cấu hình DI container.
- Thiết kế kiểm thử để xác nhận object không được tạo khi phụ thuộc không hợp lệ.

## 1. Vì sao cần kiểm tra phụ thuộc khi khởi tạo?

Giả sử `CheckoutService` cần một cổng thanh toán và một chính sách thuế:

```java
final class CheckoutService {
    private final PaymentGateway payments;
    private final TaxPolicy taxPolicy;

    CheckoutService(PaymentGateway payments, TaxPolicy taxPolicy) {
        this.payments = payments;
        this.taxPolicy = taxPolicy;
    }

    Receipt checkout(Order order) {
        Money tax = taxPolicy.calculate(order);
        return payments.charge(order.total().add(tax));
    }
}
```

Constructor nhận đủ hai tham số nhưng không kiểm tra chúng. Nếu composition root truyền `null` cho `payments`, object vẫn được tạo thành công. Lỗi chỉ xuất hiện sau đó khi người dùng thanh toán và chương trình gọi `payments.charge(...)`. Stack trace khi ấy trỏ đến luồng checkout, trong khi nguyên nhân thực tế nằm ở cấu hình khởi tạo.

Một constructor nên bảo đảm rằng khi nó trả về thành công, object đã đáp ứng các điều kiện cần thiết để thực hiện trách nhiệm của mình. Nếu điều kiện không được đáp ứng, hãy từ chối khởi tạo ngay với lỗi rõ ràng.

```java
final class CheckoutService {
    private final PaymentGateway payments;
    private final TaxPolicy taxPolicy;

    CheckoutService(PaymentGateway payments, TaxPolicy taxPolicy) {
        this.payments = Objects.requireNonNull(payments, "payments");
        this.taxPolicy = Objects.requireNonNull(taxPolicy, "taxPolicy");
    }
}
```

Đây là kiểm tra tối thiểu cho hai phụ thuộc bắt buộc. Nó không chứng minh cổng thanh toán bên ngoài đang hoạt động, nhưng bảo đảm object không được tạo với tham chiếu `null` ở các vị trí cần thiết.

## 2. Phân loại phụ thuộc trước khi kiểm tra

Không phải mọi tham số constructor đều có cùng yêu cầu. Trước khi viết validation, hãy xác định vai trò của từng phụ thuộc.

| Loại phụ thuộc | Ý nghĩa | Cách thể hiện phù hợp |
|---|---|---|
| Bắt buộc (required) | Thành phần không thể thực hiện trách nhiệm nếu thiếu | Constructor parameter không nullable; kiểm tra null khi khởi tạo |
| Tùy chọn (optional) | Chức năng có thể hoạt động khi phụ thuộc không có | `Optional<T>`, kiểu cấu hình tùy chọn hoặc một implementation mặc định có chủ đích |
| Có điều kiện | Chỉ bắt buộc khi một tính năng hoặc chế độ được bật | Kiểm tra điều kiện cấu hình và phụ thuộc tương ứng cùng nhau |
| Có thể thay thế | Nhiều implementation đều đáp ứng cùng hợp đồng | Inject abstraction; kiểm thử contract cho từng implementation |
| Tài nguyên có vòng đời | Cần mở, sử dụng và đóng theo phạm vi xác định | Quản lý lifecycle tại container hoặc factory sở hữu tài nguyên |

Ví dụ, `PaymentGateway` là bắt buộc đối với checkout. Một `MetricsReporter` có thể tùy chọn nếu ứng dụng vẫn hoạt động khi không thu thập metric. Nếu cấu hình bật tính năng thanh toán qua nhà cung cấp thứ hai, adapter và credential tương ứng trở thành bắt buộc trong chế độ đó.

Không nên biểu diễn một phụ thuộc bắt buộc bằng `null` rồi hy vọng caller nhớ kiểm tra ở mọi nơi. Kiểu dữ liệu và chữ ký constructor nên thể hiện yêu cầu càng rõ càng tốt.

## 3. Kiểm tra tham chiếu null và điều kiện cơ bản

Với phụ thuộc bắt buộc, kiểm tra null ngay trong constructor:

```java
final class OrderService {
    private final OrderRepository orders;
    private final Clock clock;

    OrderService(OrderRepository orders, Clock clock) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.clock = Objects.requireNonNull(clock, "clock");
    }
}
```

`Objects.requireNonNull` phát hiện lỗi ngay tại nơi object được tạo và cho biết tham số nào bị thiếu. Việc này hữu ích hơn để `NullPointerException` xuất hiện muộn trong một phương thức nghiệp vụ.

Nếu ngôn ngữ hỗ trợ kiểu nullable/non-null, hãy khai báo đúng ý định trong chữ ký. Ví dụ, Kotlin có thể dùng `Repository` cho phụ thuộc không nullable và `Repository?` cho phụ thuộc có thể null. Dù có kiểm tra tĩnh, vẫn cần bảo vệ các biên nhận dữ liệu từ Java, reflection, framework hoặc hệ thống bên ngoài.

Không cần lặp lại cùng một null check ở mọi phương thức nếu constructor đã bảo đảm trường `final` không null và object không thể bị thay thế sau đó. Hãy kiểm tra tại điểm dữ liệu đi vào và bảo vệ invariant ở nơi sở hữu nó.

## 4. Kiểm tra cấu hình và giá trị phụ thuộc

Một object phụ thuộc có thể không null nhưng vẫn không hợp lệ. Ví dụ, client thanh toán có thể được khởi tạo với URL rỗng, timeout âm hoặc mã vùng không được hỗ trợ. Những điều kiện này thường nên được kiểm tra trong constructor của cấu hình hoặc factory tạo client.

```java
record PaymentClientConfig(URI endpoint, Duration timeout, String merchantId) {
    PaymentClientConfig {
        Objects.requireNonNull(endpoint, "endpoint");
        Objects.requireNonNull(timeout, "timeout");
        Objects.requireNonNull(merchantId, "merchantId");

        if (!endpoint.isAbsolute()) {
            throw new IllegalArgumentException("endpoint phải là URI tuyệt đối");
        }
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout phải lớn hơn 0");
        }
        if (merchantId.isBlank()) {
            throw new IllegalArgumentException("merchantId không được để trống");
        }
    }
}
```

Client nhận cấu hình đã được xác thực:

```java
final class HttpPaymentGateway implements PaymentGateway {
    private final PaymentClientConfig config;

    HttpPaymentGateway(PaymentClientConfig config) {
        this.config = Objects.requireNonNull(config, "config");
    }
}
```

Tách kiểm tra vào kiểu cấu hình giúp mọi nơi tạo `PaymentClientConfig` đều dùng cùng quy tắc. Constructor của gateway vẫn kiểm tra rằng cấu hình bắt buộc được cung cấp. Không nên rải cùng một bộ validation ở nhiều service vì các bản sao có thể dần khác nhau.

Với dữ liệu nhạy cảm như credential, hãy kiểm tra sự hiện diện và định dạng cần thiết mà không ghi giá trị bí mật vào exception hoặc log. Thông báo lỗi nên chỉ ra tên cấu hình hoặc nguồn cấu hình bị thiếu, không tiết lộ token hay mật khẩu.

## 5. Kiểm tra tính tương thích của hợp đồng

Một phụ thuộc không chỉ cần tồn tại; nó cần đáp ứng khả năng mà thành phần yêu cầu. Nếu một service cần `PaymentGateway`, implementation được inject phải thực hiện đúng ngữ nghĩa của hợp đồng đó.

Trong ngôn ngữ có hệ thống kiểu tĩnh, kiểu tham số constructor giúp kiểm tra một phần tính tương thích khi biên dịch. Tuy nhiên, kiểu đúng không bảo đảm ngữ nghĩa đúng. Một implementation có thể triển khai interface nhưng trả kết quả sai, bỏ qua lỗi hoặc vi phạm cam kết về tính nguyên tử.

Hãy dùng contract test để xác minh các implementation đáp ứng cùng hợp đồng:

- Trạng thái thành công được ánh xạ đúng.
- Lỗi nghiệp vụ được biểu diễn theo cam kết.
- Dữ liệu đầu vào được chuyển đổi chính xác.
- Tác dụng phụ và tính nhất quán đáp ứng yêu cầu.

Không nên kiểm tra loại class cụ thể trong constructor như `if (!(gateway instanceof VendorPaymentGateway))`. Cách này kéo chi tiết implementation vào module sử dụng và làm mất khả năng thay thế. Nếu một capability thật sự là điều kiện, hãy thể hiện nó trong interface hoặc một kiểu hợp đồng riêng.

## 6. Kiểm tra phụ thuộc tùy chọn một cách tường minh

Một số tính năng có thể hoạt động khi không có collaborator. Hãy biểu diễn điều đó rõ ràng thay vì truyền null rồi kiểm tra rải rác.

```java
final class OrderService {
    private final OrderRepository orders;
    private final Optional<MetricsReporter> metrics;

    OrderService(
        OrderRepository orders,
        Optional<MetricsReporter> metrics
    ) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.metrics = Objects.requireNonNull(metrics, "metrics");
    }

    void save(Order order) {
        orders.save(order);
        metrics.ifPresent(reporter -> reporter.record("order.saved"));
    }
}
```

Ở đây repository là bắt buộc; reporter là tùy chọn. Bản thân `Optional` không được null: caller phải truyền `Optional.empty()` nếu không có implementation. Điều đó giúp phân biệt rõ “không có reporter” với “quên cung cấp tham số”.

Nếu logic không có reporter khiến phương thức phải có nhiều nhánh hoặc làm mờ hành vi chính, có thể cung cấp một implementation rỗng có chủ đích như `NoOpMetricsReporter`. Chọn `Optional` hay no-op dựa trên ý nghĩa miền và độ đơn giản của caller; không dùng no-op để che giấu một phụ thuộc bắt buộc bị thiếu.

## 7. Kiểm tra phụ thuộc có điều kiện theo cấu hình

Một dependency có thể bắt buộc trong một chế độ nhưng không cần trong chế độ khác. Ví dụ, khi bật tính năng gửi SMS, hệ thống cần `SmsGateway` và cấu hình sender ID hợp lệ.

```java
record NotificationConfig(boolean smsEnabled, String senderId) {
    NotificationConfig {
        if (smsEnabled && (senderId == null || senderId.isBlank())) {
            throw new IllegalArgumentException(
                "senderId là bắt buộc khi bật SMS"
            );
        }
    }
}
```

Composition root nên kiểm tra cấu hình và lắp ghép đúng các dependency tương ứng:

```java
NotificationService createNotificationService(
    NotificationConfig config,
    EmailGateway email,
    SmsGateway sms
) {
    Objects.requireNonNull(email, "email");
    if (config.smsEnabled()) {
        Objects.requireNonNull(sms, "sms khi smsEnabled=true");
    }
    return new NotificationService(config, email, sms);
}
```

Trong ứng dụng lớn, có thể tách hai cấu hình hoặc hai implementation theo chế độ để tránh truyền một loạt phụ thuộc nullable. Dù chọn cách nào, điều kiện “bật tính năng thì phải có dependency” cần được kiểm tra trước khi nhận traffic.

## 8. Kiểm tra tại constructor hay tại composition root?

Hai vị trí có trách nhiệm khác nhau và bổ sung cho nhau.

| Vị trí | Nên kiểm tra | Không nên gánh |
|---|---|---|
| Constructor của object | Phụ thuộc bắt buộc có mặt; tham số và cấu hình cục bộ hợp lệ; invariant của object | Tự tìm implementation hoặc kiểm tra toàn bộ hệ thống |
| Factory tạo object | Quy tắc tạo phức tạp; chọn implementation; phối hợp nhiều tham số/cấu hình | Lặp lại mọi kiểm tra nội bộ đã có chủ sở hữu rõ |
| Composition root / DI container | Binding đã đăng ký; graph có thể khởi tạo; scope/lifetime tương thích; cấu hình bắt buộc có mặt | Chứa quy tắc nghiệp vụ của từng object |
| Biên nhận cấu hình | Parse và xác thực giá trị môi trường, file hoặc secret reference | Đưa secret nguyên văn vào log |
| Health/readiness check | Khả năng kết nối và phục vụ của dependency bên ngoài theo chính sách vận hành | Chạy I/O mạng trong constructor của mọi object |

Constructor nên giữ đơn giản, dễ dự đoán và không có tác dụng phụ khó kiểm soát. Composition root biết toàn bộ đồ thị phụ thuộc nên phù hợp để kiểm tra việc lắp ghép tổng thể. Mỗi object vẫn tự bảo vệ các điều kiện cục bộ của mình vì nó có thể được tạo ở nhiều nơi khác nhau.

## 9. Fail fast nhưng không thực hiện I/O trong constructor

Fail fast nghĩa là phát hiện cấu hình hoặc điều kiện không hợp lệ càng gần điểm khởi tạo càng tốt. Điều đó không có nghĩa constructor phải gọi mạng, mở kết nối thật hoặc thực hiện giao dịch để chứng minh mọi dịch vụ bên ngoài đang hoạt động.

Ví dụ, constructor của `HttpPaymentGateway` có thể kiểm tra endpoint, timeout và credential reference có cấu trúc hợp lệ. Nhưng gọi endpoint thanh toán trong constructor có thể:

- Làm khởi động ứng dụng phụ thuộc vào mạng hoặc trạng thái tạm thời của nhà cung cấp.
- Gây timeout và retry khó kiểm soát.
- Tạo tác dụng phụ hoặc request kiểm tra không mong muốn.
- Làm unit test phải truy cập mạng.
- Khiến object khởi tạo lại nhiều lần tạo ra nhiều kết nối hoặc yêu cầu ngoài ý muốn.

Việc kiểm tra kết nối nên nằm trong health check, readiness probe hoặc bước khởi động có chủ đích. Có thể kiểm tra dịch vụ bên ngoài trước khi nhận traffic nếu yêu cầu vận hành cần điều đó, nhưng phải có timeout, chính sách lỗi và khả năng quan sát riêng.

Phân biệt:

- **Object hợp lệ:** các tham số và invariant cục bộ đúng; object có thể thực hiện vai trò theo hợp đồng.
- **Dependency đã cấu hình:** implementation và cấu hình đã được lắp ghép đúng.
- **Dependency sẵn sàng:** hệ thống bên ngoài hiện có thể phục vụ request.

Ba điều này liên quan nhưng không đồng nghĩa. Một client có thể được tạo hợp lệ dù máy chủ bên ngoài tạm thời không truy cập được.

## 10. Kiểm tra vòng đời và scope của dependency

DI container thường quản lý vòng đời object như singleton, scoped hoặc transient. Một cấu hình sai có thể khiến object giữ tham chiếu tới dependency có vòng đời ngắn hơn.

Ví dụ, một service singleton giữ một repository scoped theo request. Nếu container cho phép cấu hình này mà không cảnh báo, singleton có thể giữ một instance scoped quá lâu hoặc sử dụng trạng thái không còn hợp lệ sau request.

Các điều cần xác minh:

- Dependency có sống đủ lâu so với object đang giữ nó không?
- Một object singleton có giữ dữ liệu theo request hoặc người dùng không?
- Tài nguyên như connection, stream hoặc transaction có được đóng đúng thời điểm không?
- Có thể tạo nhiều instance của dependency mà không chia sẻ trạng thái ngoài ý muốn không?
- Việc dispose/shutdown có theo đúng thứ tự sở hữu không?

Hãy dùng kiểm tra scope của DI container nếu framework hỗ trợ. Nếu tự lắp ghép, composition root và factory cần quy định rõ ai tạo, ai giữ và ai đóng từng tài nguyên.

## 11. Vòng phụ thuộc là dấu hiệu cần xem lại thiết kế

Giả sử `OrderService` cần `NotificationService`, còn `NotificationService` lại cần `OrderService`:

```mermaid
flowchart LR
    Order[OrderService] --> Notification[NotificationService]
    Notification --> Order
```

Container có thể không khởi tạo được graph này, hoặc phải dùng lazy proxy/service locator để né vòng. Tuy nhiên, cách né không tự giải quyết vấn đề về trách nhiệm. Có thể hai service đang biết quá nhiều về nhau hoặc một quy trình điều phối cần được đặt ở thành phần thứ ba.

Ví dụ, `ConfirmOrderUseCase` có thể điều phối: gọi `OrderService` xác nhận, sau đó phát `OrderConfirmed` event; `NotificationHandler` nhận event và gửi thông báo. Khi đó, `OrderService` không cần biết `NotificationService`.

```mermaid
flowchart TD
    UseCase[ConfirmOrderUseCase] --> Order[OrderService]
    UseCase --> Event[OrderConfirmed event]
    Event --> Handler[NotificationHandler]
    Handler --> Gateway[NotificationGateway]
```

Không phải mọi vòng tham chiếu kiểu đều là vòng phụ thuộc runtime, nhưng vòng trong dependency graph thường đáng để xem xét. Tách trách nhiệm hoặc dùng sự kiện có thể làm rõ quyền sở hữu hơn là thêm một cơ chế tra cứu phụ thuộc ẩn.

## 12. Kiểm thử tính hợp lệ của phụ thuộc

Kiểm thử nên xác minh lỗi được phát hiện tại đúng ranh giới và object hợp lệ có thể sử dụng theo hợp đồng.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Constructor unit test | Phụ thuộc bắt buộc null bị từ chối ngay | Tạo `CheckoutService(null, taxPolicy)` ném lỗi chỉ rõ `payments` |
| Configuration test | Giá trị cấu hình không hợp lệ bị từ chối | Timeout bằng 0 hoặc endpoint tương đối |
| Factory/composition test | Các binding cần thiết được lắp ghép | Khởi tạo application context thành công với cấu hình hợp lệ |
| DI scope test | Không có lifetime mismatch | Container phát hiện singleton giữ dependency scoped |
| Contract test | Implementation đáp ứng ngữ nghĩa hợp đồng | Fake và adapter thật cùng xử lý trạng thái/lỗi đúng |
| Readiness test | Kiểm tra khả năng phục vụ bên ngoài theo chính sách | Health check báo trạng thái khi payment provider không truy cập được |

Ví dụ unit test constructor:

```java
@Test
void constructorRejectsMissingPaymentGateway() {
    assertThrows(
        NullPointerException.class,
        () -> new CheckoutService(null, new StandardTaxPolicy())
    );
}

@Test
void constructorAcceptsRequiredDependencies() {
    CheckoutService service = new CheckoutService(
        new FakePaymentGateway(),
        new StandardTaxPolicy()
    );

    assertNotNull(service);
}
```

Không cần viết test cho mọi dòng `requireNonNull` nếu dự án đã có convention hoặc static analysis phù hợp, nhưng các điều kiện quan trọng của object và cấu hình nên được xác minh. Với DI container, một integration test khởi tạo application context có thể phát hiện binding thiếu hoặc vòng phụ thuộc.

## 13. Tránh kiểm tra trùng lặp và phòng thủ quá mức

Kiểm tra hợp lệ cần đặt đúng nơi sở hữu, tránh kiểm tra cùng một điều kiện ở mọi tầng mà không có lý do.

- Xác thực định dạng cấu hình tại biên đọc cấu hình; constructor nhận kiểu cấu hình đã hợp lệ nhưng vẫn kiểm tra tham chiếu bắt buộc.
- Bảo vệ invariant của object tại constructor và các phương thức làm thay đổi trạng thái.
- Kiểm tra quyền truy cập tại ranh giới bảo mật; không giả định object đã được tạo đồng nghĩa caller được phép dùng nó.
- Kiểm tra ngữ nghĩa implementation bằng contract test thay vì dùng `instanceof` trong module nghiệp vụ.
- Không kiểm tra mạng trong constructor nếu health/readiness là nơi phù hợp hơn.

Nếu một giá trị có thể thay đổi sau khi khởi tạo, constructor validation không đủ. Ví dụ, token có thể hết hạn hoặc credential có thể bị thu hồi. Khi đó cần cơ chế refresh, kiểm tra lúc sử dụng hoặc health check theo yêu cầu. Đừng coi validation một lần lúc startup là bảo đảm vĩnh viễn.

## 14. Quy trình kiểm tra phụ thuộc khi khởi tạo

Khi tạo một service hoặc cấu hình DI mới, hãy thực hiện theo các bước:

1. **Liệt kê phụ thuộc.** Xác định collaborator nào cần thiết để object thực hiện trách nhiệm.
2. **Phân loại required/optional/conditional.** Thể hiện rõ qua chữ ký và cấu hình.
3. **Xác thực tham số cục bộ.** Kiểm tra null, giá trị biên, định dạng và invariant ngay khi khởi tạo.
4. **Xác thực cấu hình.** Parse và kiểm tra URL, timeout, mode, credential reference và các tùy chọn bắt buộc tại biên cấu hình.
5. **Kiểm tra graph lắp ghép.** Xác minh binding, implementation, scope và vòng đời tại composition root hoặc container.
6. **Tách readiness khỏi construction.** Dùng health/readiness check cho kết nối mạng và trạng thái hệ thống bên ngoài.
7. **Kiểm thử lỗi và trường hợp hợp lệ.** Xác minh lỗi xuất hiện sớm, có thông điệp hữu ích và object hợp lệ hoạt động đúng.
8. **Kiểm tra lại quyền sở hữu.** Nếu cần nhiều service biết hoặc tạo lẫn nhau, xem xét lại ranh giới và vòng phụ thuộc.

## Ghi nhớ

DI chỉ cung cấp phụ thuộc; nó không tự bảo đảm phụ thuộc hợp lệ. Constructor nên kiểm tra những điều kiện cục bộ cần thiết để object không được tạo trong trạng thái sai, composition root hoặc container kiểm tra graph, binding và lifecycle, còn health/readiness check đánh giá khả năng phục vụ của hệ thống bên ngoài. Phân loại phụ thuộc bắt buộc, tùy chọn và có điều kiện; công bố lỗi rõ ràng; tránh kiểm tra implementation cụ thể hoặc gọi mạng trong constructor. Kiểm tra đúng nơi giúp phát hiện lỗi gần điểm cấu hình, giữ invariant và làm cho việc thay thế implementation an toàn hơn.
