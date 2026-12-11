# Chấp nhận phụ thuộc trực tiếp vào thành phần nhỏ và ổn định khi phù hợp

**Chương:** Đánh đổi thiết kế  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Khi học về liên kết lỏng, một phản ứng thường gặp là tạo interface cho mọi class và đưa mọi dependency qua một abstraction. Cách làm này có thể hữu ích khi cần thay implementation, kiểm soát một ranh giới biến động hoặc kiểm thử một tác dụng phụ. Nhưng nếu áp dụng máy móc, hệ thống sẽ có nhiều interface chỉ có một implementation, nhiều lớp chuyển tiếp không tạo thêm ngữ nghĩa và nhiều điểm điều hướng khiến luồng code khó đọc.

Không phải mọi phụ thuộc trực tiếp đều là coupling nguy hiểm. Một class có thể phụ thuộc trực tiếp vào `UUID`, `BigDecimal`, `LocalDate`, một value object nhỏ hoặc một utility thuần túy, ổn định mà không làm giảm đáng kể khả năng bảo trì. Thậm chí, phụ thuộc trực tiếp vào một class cụ thể có thể là lựa chọn tốt khi class đó nhỏ, có trách nhiệm rõ, ít biến động, cùng quyền sở hữu và không cần thay thế trong runtime hoặc test.

Điều cần đánh giá là **chi phí và rủi ro của phụ thuộc**, không phải chỉ việc có hay không có interface. Một dependency trực tiếp vào SDK thanh toán biến động có thể tạo tác động dây chuyền; một dependency trực tiếp vào `Money` bất biến có thể giúp hợp đồng rõ ràng hơn. Bài học này trình bày tiêu chí nhận biết thành phần nhỏ và ổn định, khi nào chấp nhận phụ thuộc trực tiếp, khi nào cần port/adapter hoặc dependency injection, và cách tránh cả hai cực đoan: trói chặt vào implementation biến động và trừu tượng hóa mọi thứ.

## 1. Phụ thuộc trực tiếp không tự động là thiết kế xấu

Một phụ thuộc trực tiếp xuất hiện khi code tham chiếu và sử dụng một kiểu cụ thể thay vì một abstraction do caller sở hữu. Ví dụ:

```java
public final class InvoiceService {
    private final MoneyFormatter formatter;

    public InvoiceService(MoneyFormatter formatter) {
        this.formatter = formatter;
    }
}
```

`InvoiceService` biết `MoneyFormatter` cụ thể. Điều đó có thể hoàn toàn hợp lý nếu `MoneyFormatter` là class nhỏ, thuần túy, được module này sở hữu, có contract đơn giản và không có nhu cầu thay implementation. Việc tạo thêm `MoneyFormattingPort`, `DefaultMoneyFormatterAdapter` và một interface chỉ để inject duy nhất một class có thể tăng số thành phần mà không giảm rủi ro thực tế.

Ngược lại:

```java
public final class PaymentService {
    private final VendorPaymentClient client;

    public PaymentService(VendorPaymentClient client) {
        this.client = client;
    }
}
```

Nếu `VendorPaymentClient` thuộc SDK của nhà cung cấp, thường xuyên thay đổi và mang theo request/response/exception riêng, phụ thuộc trực tiếp có thể làm application layer bị gắn với provider. Khi cần đổi SDK, test hoặc cách xử lý lỗi, nhiều lớp có thể phải sửa. Ở đây, port do ứng dụng sở hữu và adapter cụ thể thường có giá trị rõ ràng.

Sự khác biệt không nằm ở cú pháp `new` hay `interface`; nó nằm ở tính ổn định, phạm vi thay đổi, quyền sở hữu, ngữ nghĩa và khả năng thay thế của dependency.

## 2. Thế nào là một thành phần nhỏ và ổn định?

“Nhỏ” và “ổn định” là đặc tính cần đánh giá theo trách nhiệm và bối cảnh, không phải số dòng code tuyệt đối.

### 2.1. Thành phần nhỏ

Một thành phần thường được xem là nhỏ khi:

- có một trách nhiệm dễ mô tả;
- public API hẹp, ít phương thức và ít kiểu phụ thuộc;
- không điều phối nhiều subsystem hoặc workflow;
- không sở hữu nhiều trạng thái thay đổi;
- có thể hiểu và kiểm thử mà không cần khởi tạo cả ứng dụng;
- không kéo theo một graph dependency lớn.

Ví dụ, `MoneyFormatter` chỉ chuyển `Money` thành chuỗi theo một locale; `EmailAddress` xác thực và chuẩn hóa một giá trị; `PageWindow` biểu diễn trang và kích thước; một hàm tính phí thuần túy có thể là thành phần nhỏ.

Một class chỉ có 20 dòng vẫn có thể không nhỏ về mặt coupling nếu nó khởi tạo SDK, đọc global configuration, gọi database và điều phối nhiều service. Ngược lại, một class dài hơn nhưng chứa thuật toán thuần túy, không có dependency ngoài và có contract rõ có thể dễ thay đổi.

### 2.2. Thành phần ổn định

Một dependency có thể được xem là ổn định tương đối khi:

- contract và semantics thay đổi hiếm;
- thay đổi thường tương thích ngược hoặc có lộ trình migration rõ;
- thuộc quyền sở hữu của cùng nhóm/module hoặc có owner đáng tin cậy;
- không phụ thuộc mạnh vào một provider hoặc framework biến động;
- không đưa ra quyết định nghiệp vụ ngoài phạm vi caller kiểm soát;
- không tạo tác dụng phụ bất ngờ hoặc phụ thuộc môi trường ẩn.

Ổn định không có nghĩa là “không bao giờ thay đổi”. Nó có nghĩa là xác suất và tác động của thay đổi có thể chấp nhận được so với lợi ích của việc thêm một abstraction.

### 2.3. API hẹp và ngữ nghĩa rõ

Một class có ít method nhưng mỗi method có semantics phức tạp, phụ thuộc vào trạng thái toàn cục hoặc thực hiện I/O không rõ ràng thì chưa chắc ổn định. Hãy xem cả contract, error behavior, lifecycle, concurrency và resource ownership.

Ví dụ, `Currency` từ Java biểu diễn mã tiền tệ và metadata chuẩn của runtime. Một `PaymentProviderStatus` từ SDK có thể thay đổi theo phiên bản provider và có ngữ nghĩa riêng. Cả hai đều là kiểu nhỏ trong chữ ký, nhưng rủi ro phụ thuộc khác nhau.

## 3. Các ví dụ thường phù hợp với phụ thuộc trực tiếp

Một số nhóm dependency thường có thể được sử dụng trực tiếp mà không cần tạo port riêng.

### 3.1. Kiểu nền tảng và value object ổn định

Các kiểu như `UUID`, `String`, `Instant`, `LocalDate`, `BigDecimal`, `Currency`, `URI` hoặc collection interfaces là một phần của nền tảng Java. Chúng có contract quen thuộc và được sử dụng rộng rãi.

```java
public record InvoiceId(UUID value) {
    public InvoiceId {
        Objects.requireNonNull(value, "value");
    }
}

public record InvoicePeriod(LocalDate from, LocalDate to) {
    public InvoicePeriod {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");
        if (to.isBefore(from)) {
            throw new IllegalArgumentException("to must not be before from");
        }
    }
}
```

Không cần tạo `UuidPort`, `LocalDateProvider` hoặc `BigDecimalAdapter` chỉ để tránh phụ thuộc trực tiếp vào các kiểu nền tảng này. Hãy tạo abstraction khi có một nhu cầu thực tế khác, chẳng hạn cần cấp ID theo chiến lược có thể thay đổi hoặc cần kiểm soát thời gian trong test.

### 3.2. Value object thuần túy do module sở hữu

Một module có thể công bố `Money`, `EmailAddress`, `PostalCode` hoặc `Quantity` như các value object bất biến. Các thành phần cùng module có thể phụ thuộc trực tiếp vào chúng vì đây là ngôn ngữ chung được module kiểm soát.

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("currency mismatch");
        }
    }
}
```

`Money` có semantics rõ, không phụ thuộc framework và bảo vệ invariant của chính nó. Các service có thể dùng trực tiếp thay vì truyền `BigDecimal` và `Currency` rời rạc ở khắp nơi. Đây là một loại phụ thuộc giúp tăng tính nhất quán của hợp đồng.

### 3.3. Utility thuần túy và stateless

Một formatter hoặc converter thuần túy có thể là class cụ thể:

```java
public final class InvoiceNumberFormatter {
    public String format(long sequence) {
        if (sequence <= 0) {
            throw new IllegalArgumentException("sequence must be positive");
        }
        return "INV-%08d".formatted(sequence);
    }
}
```

Class này không đọc database, không gọi network, không dùng global state và cho cùng đầu vào cùng đầu ra. Nếu định dạng là quy tắc nội bộ ổn định, inject trực tiếp `InvoiceNumberFormatter` hoặc tạo nó ở composition point đều có thể hợp lý.

Nếu format thay đổi theo quốc gia, tenant hoặc hợp đồng khách hàng, dependency có thể trở thành policy cần cấu hình hoặc strategy. Khi có nhiều biến thể thực sự, lúc đó interface hoặc factory có giá trị hơn.

### 3.4. Thành phần thư viện nhỏ với contract ổn định

Một thư viện nhỏ, được duy trì tốt, có API hẹp và ít thay đổi có thể được dùng trực tiếp. Tuy nhiên, hãy phân biệt thư viện nền tảng tổng quát với SDK gắn vào một nhà cung cấp. Số lượng class ít không đủ để kết luận thư viện ổn định.

Trước khi phụ thuộc trực tiếp, xem release history, compatibility policy, license, ownership, transitive dependencies và mức độ sử dụng kiểu thư viện trong public API của module.

## 4. Ví dụ: dùng class cụ thể khi không cần interface

Giả sử một use case cần chuẩn hóa mã tham chiếu nội bộ. Thuật toán đơn giản, deterministic, không I/O và do chính module sở hữu.

```java
public final class ReferenceCodeNormalizer {
    public String normalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("reference is required");
        }

        return raw.strip()
            .toUpperCase(Locale.ROOT)
            .replaceAll("[^A-Z0-9-]", "");
    }
}

public final class RegisterOrderService {
    private final OrderRepository orders;
    private final ReferenceCodeNormalizer normalizer;

    public RegisterOrderService(
        OrderRepository orders,
        ReferenceCodeNormalizer normalizer
    ) {
        this.orders = orders;
        this.normalizer = normalizer;
    }

    public OrderId register(RegisterOrderCommand command) {
        var reference = normalizer.normalize(command.reference());
        var order = Order.register(reference, command.lines());
        orders.save(order);
        return order.id();
    }
}
```

`RegisterOrderService` phụ thuộc trực tiếp vào `ReferenceCodeNormalizer`. Nếu chưa có yêu cầu nhiều thuật toán, không cần tạo `ReferenceCodeNormalizationPort` và một adapter mặc định chỉ chuyển tiếp lời gọi.

Constructor injection vẫn hữu ích vì nó làm dependency nhìn thấy được và cho phép test dùng instance cụ thể hoặc subclass/test seam nếu thiết kế cho phép. Nhưng injection không đồng nghĩa mọi dependency đều phải là interface. Một concrete class `final` có thể được inject trực tiếp khi đó là lựa chọn có chủ đích.

### 4.1. Kiểm thử trực tiếp thành phần thuần túy

```java
class ReferenceCodeNormalizerTest {
    private final ReferenceCodeNormalizer normalizer =
        new ReferenceCodeNormalizer();

    @Test
    void trimsAndNormalizesReference() {
        assertThat(normalizer.normalize("  ab-123 "))
            .isEqualTo("AB-123");
    }

    @Test
    void rejectsBlankReference() {
        assertThatThrownBy(() -> normalizer.normalize("  "))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

Không cần mock một formatter thuần túy chỉ để test service. Có thể dùng implementation thật vì nó deterministic, nhanh và không gây tác dụng phụ. Test của use case tập trung vào hành vi đặt đơn; test của normalizer tập trung vào quy tắc chuẩn hóa.

## 5. Khi nào phụ thuộc trực tiếp bắt đầu trở thành rủi ro?

Phụ thuộc trực tiếp cần được xem xét kỹ hơn khi một hoặc nhiều dấu hiệu sau xuất hiện:

- dependency là SDK/framework/provider-specific và thay đổi theo release riêng;
- caller phải hiểu exception, enum, builder hoặc lifecycle của dependency;
- dependency thực hiện network, database, filesystem hoặc tác dụng phụ khác;
- dependency có global state, singleton ẩn hoặc đọc environment trực tiếp;
- nhiều implementation cần được chọn theo tenant, môi trường hoặc runtime;
- test phải kết nối hạ tầng thật chỉ để kiểm tra một use case;
- thay dependency khiến nhiều module hoặc consumer phải sửa;
- module cấp cao phụ thuộc vào package implementation thay vì hợp đồng do nó sở hữu;
- dependency có nhiều consumer nhưng không có compatibility policy hoặc owner rõ.

Trong các trường hợp này, port/adapter, facade, dependency injection hoặc module boundary có thể giảm phạm vi thay đổi. Tuy nhiên, phải chọn kỹ thuật theo nguyên nhân. Một interface không tự động làm dependency ổn định nếu chữ ký vẫn công bố kiểu SDK.

## 6. Phân biệt dependency ổn định với dependency có tác dụng phụ

Một thư viện có API ổn định vẫn có thể tạo rủi ro kiểm thử hoặc runtime nếu nó truy cập môi trường bên ngoài. Ổn định về API không đồng nghĩa deterministic hay không có side effect.

| Dependency | API có thể ổn định? | Có tác dụng phụ/môi trường? | Cân nhắc |
|---|---|---|---|
| `LocalDate` | Có | Không | Dùng trực tiếp |
| `BigDecimal` | Có | Không | Dùng trực tiếp cho số học thập phân |
| `InvoiceNumberFormatter` thuần túy | Có nếu contract do module kiểm soát | Không | Concrete dependency thường phù hợp |
| `Clock.systemUTC()` | API ổn định | Đọc thời gian hiện tại | Inject `Clock` để kiểm soát thời gian |
| `UUID.randomUUID()` | API ổn định | Tạo giá trị ngẫu nhiên | Dùng trực tiếp nếu không cần kiểm soát; inject generator khi test/replay cần deterministic |
| `Files`/`Path` | API ổn định | I/O filesystem | Giữ ở adapter khi filesystem là boundary cần thay thế/test |
| `HttpClient` | API tương đối ổn định | Network và timeout | Cô lập nếu application không nên biết HTTP |
| SDK thanh toán | Có thể thay đổi theo provider | Network, trạng thái và lỗi ngoài | Thường đặt sau payment port/adapter |

Ví dụ, không cần bọc `LocalDate` chỉ để tránh dependency. Nhưng nếu một use case gọi `LocalDate.now()` trực tiếp, thời gian hiện tại là một input ẩn. Dùng `Clock` giúp test cố định thời gian và làm rõ dependency thời gian.

```java
public final class SubscriptionExpiryPolicy {
    private final Clock clock;

    public SubscriptionExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean hasExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
```

Ở đây `Clock` là abstraction chuẩn của Java, không cần tạo một `TimeProvider` riêng trừ khi ứng dụng cần semantics đặc biệt hơn. Một abstraction có sẵn, ổn định có thể đủ đáp ứng nhu cầu.

## 7. Dependency Injection không bắt buộc phải dùng interface cho mọi dependency

Dependency injection là cách cung cấp collaborator cho object thay vì để object tự tìm hoặc tự tạo mọi dependency. Nó làm dependency tường minh và hỗ trợ kiểm soát vòng đời. Nó không quy định mọi collaborator phải là interface.

Ví dụ Spring có thể inject concrete class nhỏ:

```java
@Component
public final class InvoiceNumberFormatter {
    public String format(long sequence) {
        return "INV-%08d".formatted(sequence);
    }
}

@Service
public class InvoiceService {
    private final InvoiceNumberFormatter formatter;
    private final InvoiceRepository invoices;

    public InvoiceService(
        InvoiceNumberFormatter formatter,
        InvoiceRepository invoices
    ) {
        this.formatter = formatter;
        this.invoices = invoices;
    }
}
```

`InvoiceNumberFormatter` có thể được inject trực tiếp vì nó là implementation nhỏ, stateless và ổn định. `InvoiceRepository` vẫn có thể là port vì persistence là boundary có lý do thay thế và cần che chi tiết database.

### 7.1. Đặt interface ở nơi có nhu cầu thay thế

Không nên tạo interface chỉ để Spring có thể inject. Spring có thể inject class cụ thể. Hãy tạo interface khi:

- caller cần một contract độc lập với implementation;
- có nhiều implementation hợp lệ;
- muốn đặt hướng phụ thuộc về phía module cần capability;
- dependency là boundary ngoài cần fake/adapter;
- caller cần kiểm soát hành vi hoặc policy thay đổi.

Nếu chỉ có một implementation và không có nhu cầu thay thế, class cụ thể có thể là hợp đồng đủ tốt. Khi nhu cầu xuất hiện, có thể trích interface theo consumer cần thay vì dự đoán quá sớm.

### 7.2. Tránh service locator và khởi tạo dependency ẩn

Chấp nhận concrete dependency không có nghĩa là để class tự tìm bean qua `ApplicationContext`, đọc singleton hoặc khởi tạo SDK bên trong constructor. Những cách đó làm dependency khó quan sát và khó kiểm soát.

Constructor injection có thể dùng với concrete class ổn định hoặc interface; điều quan trọng là dependency được công khai và vòng đời được quản lý ở composition root.

## 8. Đánh giá chi phí của abstraction

Một abstraction hữu ích tạo ranh giới có ý nghĩa. Một abstraction không cần thiết tạo chi phí điều hướng và bảo trì.

### 8.1. Chi phí trực tiếp

- thêm interface và implementation;
- thêm mapper hoặc adapter chỉ chuyển tiếp;
- thêm file, package và cấu hình DI;
- cần giữ contract và implementation đồng bộ;
- người đọc phải lần qua nhiều lớp để hiểu một thao tác đơn giản.

### 8.2. Chi phí gián tiếp

- interface có thể trở thành điểm mở rộng không có consumer;
- generic abstraction quá sớm có thể làm mất ngữ nghĩa domain;
- test có thể mock một interface không có hành vi rõ;
- nhiều lớp adapter tạo ra nhiều nơi phải cập nhật khi contract đổi;
- abstraction sai có thể khó xóa vì nhiều module đã phụ thuộc vào nó.

### 8.3. Lợi ích cần cân nhắc

Abstraction đáng giá khi nó:

- cô lập một dependency có tốc độ thay đổi cao;
- cho phép thay provider hoặc implementation;
- xác định contract lỗi và semantics thuộc ứng dụng;
- cho phép test use case mà không cần hạ tầng;
- giảm số consumer phải phối hợp khi implementation thay đổi;
- tạo module boundary hoặc ownership rõ.

Hãy so sánh lợi ích này với chi phí tạo và duy trì abstraction. Nếu không có rủi ro hoặc khả năng thay đổi cụ thể nào được giảm, interface có thể chưa cần thiết.

## 9. So sánh ba cách thiết kế

Giả sử `OrderService` cần chuẩn hóa mã đơn trước khi lưu.

### 9.1. Phụ thuộc trực tiếp vào class nhỏ

```java
public final class OrderService {
    private final OrderRepository orders;
    private final OrderCodeNormalizer normalizer;

    public OrderService(
        OrderRepository orders,
        OrderCodeNormalizer normalizer
    ) {
        this.orders = orders;
        this.normalizer = normalizer;
    }
}
```

Phù hợp khi normalizer là logic thuần túy, nhỏ, ổn định và được module sở hữu. Luồng dễ đọc, ít lớp trung gian.

### 9.2. Tạo interface không có nhu cầu thực tế

```java
public interface OrderCodeNormalizerPort {
    String normalize(String value);
}

public final class DefaultOrderCodeNormalizer
        implements OrderCodeNormalizerPort {
    public String normalize(String value) {
        // cùng một thuật toán cố định
    }
}
```

Nếu chỉ có một implementation, không có biến thể, không có boundary ngoài và không cần thay thế trong test, interface này có thể chỉ thêm indirection. Nó không sai về mặt cú pháp, nhưng lợi ích phải được chứng minh.

### 9.3. Tạo port khi dependency có biến thể hoặc boundary thực

Giả sử mã đơn được cấp từ dịch vụ numbering bên ngoài, có nhiều implementation theo tenant và có thể timeout:

```java
public interface OrderNumberGenerator {
    GeneratedOrderNumber next(OrderNumberRequest request);
}
```

Port này có ý nghĩa vì nó diễn đạt capability của ứng dụng và che giấu provider, retry, error mapping cùng idempotency. Các adapter khác nhau có thể triển khai contract; use case không cần biết implementation.

### 9.4. Bảng so sánh

| Tiêu chí | Concrete class nhỏ | Interface không có nhu cầu thay thế | Port cho boundary biến động |
|---|---|---|---|
| Số lớp | Ít | Nhiều hơn | Nhiều hơn có chủ đích |
| Hướng phụ thuộc | Tới class cụ thể | Tới interface cùng module | Tới contract thuộc caller/module |
| Thay implementation | Cần sửa caller nếu thay type | Có thể thay implementation | Thay adapter sau contract |
| Test | Dùng class thật nếu deterministic | Có thể mock nhưng chưa chắc có giá trị | Fake port để test use case |
| Giá trị chính | Đơn giản và rõ | Có thể chỉ tạo indirection | Cô lập volatility và semantics ngoài |
| Khi phù hợp | Logic nhỏ, ổn định, cùng ownership | Chỉ khi có lý do mở rộng cụ thể | SDK, I/O, provider hoặc capability cần thay thế |

## 10. Không nhầm “ổn định” với “được dùng rộng rãi”

Một class được nhiều module sử dụng không tự động là ổn định. Fan-in cao có thể khiến nó trở thành một hợp đồng quan trọng; nếu class thay đổi không có compatibility policy, phạm vi ảnh hưởng sẽ lớn.

Hãy đánh giá:

- API có được tài liệu hóa không;
- có owner chịu trách nhiệm tương thích không;
- có semantic versioning hoặc chính sách deprecation không;
- có contract tests hoặc API compatibility checks không;
- có nhiều implementation/version cùng tồn tại không;
- thay đổi có yêu cầu consumer release đồng thời không.

Một class nhỏ nhưng được chia sẻ qua nhiều module có thể cần trở thành API module được quản lý. Khi đó, phụ thuộc trực tiếp vẫn có thể chấp nhận nếu API của nó là hợp đồng ổn định và owner cam kết duy trì. Nếu không có những điều kiện này, việc nhiều nơi import class chỉ làm coupling lan rộng.

## 11. Những trường hợp nên giữ phụ thuộc trực tiếp

Phụ thuộc trực tiếp thường hợp lý khi phần lớn điều kiện sau đúng:

1. **Trách nhiệm nhỏ và rõ:** class làm một việc dễ mô tả.
2. **Contract ổn định:** semantics ít biến động và thay đổi có thể kiểm soát.
3. **Ownership rõ:** module sở hữu dependency hoặc dependency là nền tảng phổ biến.
4. **Không có nhu cầu thay thế:** không có nhiều provider/strategy hợp lệ và test có thể dùng implementation thật.
5. **Ít tác dụng phụ:** không cần quản lý network, database, transaction hoặc resource ngoài.
6. **API hẹp:** ít kiểu phụ thuộc, không làm lộ framework hoặc SDK không cần thiết.
7. **Không làm sai hướng phụ thuộc:** không tạo vòng package hoặc khiến domain phụ thuộc vào infrastructure.
8. **Chi phí abstraction lớn hơn lợi ích:** thêm interface/adapter không giảm rủi ro đáng kể.

Một vài điều kiện không đúng không tự động cấm phụ thuộc trực tiếp. Hãy đánh giá tổng thể và ghi rõ lý do nếu đây là quyết định có ảnh hưởng lớn.

## 12. Những trường hợp nên tạo abstraction hoặc adapter

Nên cân nhắc port/adapter khi:

- dependency thuộc hệ thống bên ngoài hoặc provider có thể thay;
- API và error semantics thay đổi theo phiên bản thư viện;
- caller cần hợp đồng nghiệp vụ ổn định hơn API kỹ thuật;
- có nhiều implementation theo tenant, môi trường hoặc chính sách;
- cần kiểm soát timeout, retry, idempotency hoặc resource lifecycle;
- use case cần được test độc lập với I/O;
- nhiều module đang import cùng kiểu triển khai;
- cần đảo hướng phụ thuộc để application/domain không biết infrastructure.

Ví dụ, application layer nên dùng `PaymentGateway` với `PaymentRequest` và `PaymentOutcome` do ứng dụng sở hữu. `StripePaymentAdapter` hoặc adapter của provider khác chứa SDK type và mapping. Đây là abstraction có giá trị vì nó giới hạn thay đổi provider vào boundary.

Không nên chỉ đổi tên SDK interface thành `PaymentClient` rồi giữ nguyên `VendorPaymentRequest` và `VendorPaymentException` trong chữ ký. Khi đó, dependency vẫn bị lộ.

## 13. Cách đánh giá tính ổn định bằng bằng chứng

Không nên kết luận một dependency ổn định chỉ từ cảm nhận. Có thể xem:

| Bằng chứng | Điều cần kiểm tra |
|---|---|
| Lịch sử thay đổi | API/semantics thay đổi bao nhiêu lần và mức độ breaking |
| Release policy | Có semantic versioning, LTS hoặc compatibility guarantee không |
| Ownership | Ai review và chịu trách nhiệm khi contract đổi |
| Consumer graph | Bao nhiêu module phụ thuộc trực tiếp và mức độ quan trọng của chúng |
| Test suite | Có unit/contract/API compatibility tests không |
| Migration history | Lần nâng cấp trước cần sửa bao nhiêu consumer |
| Runtime behavior | Có side effects, global state, timing hoặc resource lifecycle không |
| Roadmap | Có kế hoạch thay provider hoặc ngừng hỗ trợ không |

Nếu dependency là class nội bộ mới tạo, lịch sử chưa đủ dài, hãy đánh giá dựa trên ownership, API surface, trách nhiệm và kiến trúc. Không cần chờ nhiều năm để có thể dùng trực tiếp một value object đơn giản; nhưng không nên coi một SDK mới là ổn định chỉ vì hiện tại code compile được.

## 14. Kiểm thử phụ thuộc trực tiếp mà không tạo abstraction thừa

Một lý do thường được đưa ra để tạo interface là “dễ mock trong test”. Tuy nhiên, không phải dependency nào cũng cần mock.

### 14.1. Dùng implementation thật cho logic thuần túy

Formatter, normalizer, value object và calculator thuần túy thường nhanh, deterministic và dễ kiểm thử trực tiếp. Dùng implementation thật giúp test kiểm tra hành vi thật thay vì một mock được lập trình trả kết quả mong đợi.

### 14.2. Fake hoặc mock ở ranh giới I/O

Repository, HTTP client, payment gateway, message publisher và filesystem là các boundary có thể cần thay thế. Dùng fake/stub để kiểm soát dữ liệu và lỗi, hoặc integration test khi semantics của hạ tầng là điều cần xác minh.

### 14.3. Tạo seam khi dependency ổn định nhưng có input ẩn

`Clock` là ví dụ tốt: API rất ổn định, nhưng thời gian hiện tại là input biến đổi. Inject `Clock` giúp kiểm soát thời điểm mà không phải tạo abstraction riêng. Tương tự, có thể inject `Supplier<UUID>` nếu cần tái lập giá trị ID trong test, dù `UUID` bản thân là kiểu ổn định.

### 14.4. Không mock để tránh đọc code

Nếu test phải mock một class thuần túy vì không hiểu cách nó hoạt động, có thể cần làm rõ contract hoặc tách trách nhiệm. Mock quá nhiều làm test xác nhận tương tác giữa các mock thay vì kết quả mà caller quan sát.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo interface cho mọi class | Nhiều indirection và file không cần thiết | Chỉ trừu tượng hóa boundary có lý do |
| Cho rằng mọi concrete dependency đều vi phạm DIP | Hiểu sai mục tiêu của dependency inversion | Xem hướng phụ thuộc, ownership và volatility |
| Dùng trực tiếp SDK vì class API nhỏ | Provider type lan vào application/domain | Đánh giá semantics, error và release volatility |
| Coi thư viện phổ biến là ổn định tuyệt đối | Bỏ qua compatibility và ownership | Kiểm tra release policy và migration history |
| Mock mọi collaborator | Test brittle và không kiểm tra hành vi thật | Dùng real object cho logic thuần, fake tại I/O boundary |
| Dùng static/global helper cho input biến động | Test khó tái lập, phụ thuộc môi trường ẩn | Inject `Clock`, generator hoặc policy cần thiết |
| Tạo facade một method chỉ chuyển tiếp | Thêm lớp nhưng không che giấu dependency | Cho facade contract có ý nghĩa hoặc bỏ nó |
| Không có interface nên khởi tạo dependency bên trong service | Dependency ẩn và khó kiểm soát lifecycle | Dùng constructor injection ngay cả với concrete class |
| Giữ concrete class public dù chỉ dùng nội bộ | Consumer có thể phụ thuộc ngoài ý muốn | Giới hạn package visibility hoặc module export |

## 16. Quy trình quyết định có nên phụ thuộc trực tiếp

Khi thêm một dependency mới, hãy đi qua các bước:

1. **Xác định mục đích:** caller cần capability nào và vì sao?
2. **Xác định owner:** dependency thuộc module hiện tại, nền tảng hay provider bên ngoài?
3. **Đánh giá phạm vi:** class có trách nhiệm nhỏ, API hẹp và ít dependency không?
4. **Đánh giá ổn định:** contract, semantics và release policy có thay đổi thường xuyên không?
5. **Kiểm tra tác dụng phụ:** có I/O, global state, clock, random, transaction hoặc resource lifecycle không?
6. **Xem nhu cầu thay thế:** có nhiều implementation, strategy hoặc provider hợp lệ không?
7. **Đánh giá test:** có thể dùng implementation thật; hay cần fake tại boundary?
8. **Xem hướng phụ thuộc:** direct reference có tạo cycle hoặc làm domain/application biết infrastructure không?
9. **So sánh chi phí:** abstraction sẽ giảm rủi ro nào và tạo thêm bao nhiêu indirection?
10. **Chọn cách đơn giản đủ dùng:** dùng concrete class nếu ổn định; dùng port/adapter nếu có boundary biến động hoặc semantics cần bảo vệ.
11. **Ghi quyết định khi cần:** nêu lý do và điều kiện khiến nhóm sẽ xem xét lại lựa chọn.

Một quyết định ngắn có thể ghi như sau:

```text
Dependency: InvoiceNumberFormatter
Choice: Direct concrete dependency
Reason:
  - Pure, stateless formatter owned by the invoice module.
  - Narrow API and no provider/framework types.
  - No alternative implementation or runtime selection requirement.
Verification:
  - Unit tests cover formatting and invalid input.
Revisit if:
  - Formatting becomes tenant-specific or contract-specific.
  - Multiple numbering policies must be selected at runtime.
```

## 17. Kết luận

Phụ thuộc trực tiếp vào một thành phần nhỏ và ổn định có thể là lựa chọn thiết kế tốt. Nó giữ luồng code đơn giản, tránh interface và adapter không cần thiết, đồng thời cho phép module dùng trực tiếp các kiểu nền tảng, value object và utility thuần túy có contract rõ.

Hãy tạo abstraction khi nó bảo vệ một boundary thực sự: dependency biến động, có tác dụng phụ, cần thay thế, có nhiều consumer hoặc mang semantics bên ngoài mà application không nên biết. Dependency Injection có thể inject concrete class; Dependency Inversion tập trung vào hướng phụ thuộc và quyền sở hữu hợp đồng, không phải yêu cầu tạo interface cho mọi class. Chọn mức gián tiếp vừa đủ để giảm rủi ro thay đổi mà không làm hệ thống phức tạp hơn lợi ích nó mang lại.
