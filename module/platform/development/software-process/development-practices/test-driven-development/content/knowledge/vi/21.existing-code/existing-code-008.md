# Từng bước rút logic ra khỏi mã khó kiểm thử

Mã nguồn cũ thường gom nhiều trách nhiệm vào một lớp: đọc dữ liệu, lấy thời gian hệ thống, tính toán nghiệp vụ, ghi cơ sở dữ liệu và gửi thông báo. Khi các phụ thuộc được tạo trực tiếp bên trong phương thức hoặc gọi qua biến `static`, một quy tắc nhỏ cũng khó kiểm thử độc lập. Muốn thay đổi an toàn, trước hết cần hiểu hành vi hiện tại, sau đó tạo điểm tách phụ thuộc và rút từng phần logic ra trong những bước nhỏ.

Trong Test-Driven Development (TDD), không phải lúc nào cũng có thể bắt đầu bằng một unit test sạch. Với mã khó kiểm thử, hãy dùng **characterization test** để ghi lại hành vi đang tồn tại qua giao diện công khai, tạo **seam** để điều khiển phụ thuộc, rồi trích xuất các phép tính và quy tắc thuần. Sau mỗi bước, chạy lại bộ kiểm thử để xác nhận hành vi được giữ nguyên. Khi cấu trúc đã dễ kiểm soát, tiếp tục phát triển theo Red–Green–Refactor.

Các ví dụ Java dùng JUnit Jupiter và Java 17 trở lên để tận dụng `record`. Nếu dự án dùng JDK cũ hơn, thay record bằng lớp bất biến có constructor và accessor tương đương.

## 1. Vì sao mã cũ khó kiểm thử?

Một lớp có thể khó kiểm thử vì nó vừa quyết định nghiệp vụ vừa trực tiếp điều khiển hạ tầng. Các dấu hiệu thường gặp:

- Phương thức dài vừa truy vấn database, tính toán, ghi dữ liệu và gửi email.
- Gọi `LocalDate.now()`, `System.currentTimeMillis()`, `new Random()` hoặc `UUID.randomUUID()` bên trong logic.
- Tự tạo `new HttpClient()`, `new File(...)`, DAO hoặc SDK thay vì nhận phụ thuộc từ bên ngoài.
- Gọi phương thức `static` truy cập singleton, registry hoặc trạng thái toàn cục.
- Đọc biến môi trường, system property, locale hoặc timezone mặc định ngay trong quy tắc nghiệp vụ.
- Chỉ có thể chạy hành vi thông qua một ứng dụng lớn hoặc môi trường production-like nặng nề.
- Nhiều test dùng chung database, file, cache hoặc trạng thái mutable nên kết quả phụ thuộc thứ tự chạy.

Ví dụ một service lập hóa đơn có thể thực hiện tất cả trong cùng phương thức:

```java
public Invoice issue(String customerId, List<InvoiceLineInput> lines) {
    Customer customer = LegacyDatabase.findCustomer(customerId);
    LocalDate today = LocalDate.now();

    long subtotal = calculateSubtotal(lines);
    long discount = 0L;
    if (customer.isVip() && today.isBefore(LocalDate.of(2026, 12, 31))) {
        discount = subtotal / 10;
    }

    Invoice invoice = new Invoice(customerId, subtotal, discount);
    LegacyDatabase.save(invoice);
    LegacyMailer.send(customer.email(), "Invoice " + invoice.id());
    return invoice;
}
```

Đoạn mã minh họa có ít nhất bốn nguồn khó kiểm soát: database tĩnh, thời gian thực, gửi email và phép tính nghiệp vụ nằm giữa các side effect. Test gọi phương thức có thể phải chuẩn bị database và chặn email thật; kết quả giảm giá lại thay đổi theo ngày chạy.

Không nên vội viết lại toàn bộ service. Một thay đổi lớn cùng lúc vừa di chuyển logic vừa đổi hành vi sẽ khó xác định nguyên nhân khi test thất bại. Hãy tạo một lộ trình chuyển đổi có kiểm chứng.

## 2. Bắt đầu bằng characterization test

**Characterization test** ghi lại điều chương trình hiện tại thực sự làm trong một tình huống cụ thể. Mục tiêu đầu tiên là hiểu và bảo vệ hành vi quan sát được trước khi thay đổi cấu trúc.

Một characterization test tốt thường:

- Gọi qua giao diện công khai mà bên sử dụng đang gọi.
- Chuẩn bị dữ liệu đầu vào có ý nghĩa và trạng thái ban đầu xác định.
- Kiểm tra kết quả trả về và các side effect quan trọng.
- Ghi nhận trường hợp biên, lỗi và thứ tự tác động nếu chúng thuộc hợp đồng.
- Có thể chạy lặp lại với dữ liệu và môi trường được kiểm soát.

Ví dụ, với service lập hóa đơn, hãy tạo khách hàng VIP, ngày nằm trong chương trình ưu đãi, các dòng hàng có tổng tiền xác định; sau đó kiểm tra tổng tiền, mức giảm, bản ghi đã lưu và thông điệp đã được yêu cầu gửi. Test đầu tiên có thể là integration test dùng database kiểm thử và mail server giả lập. Không cần biến nó thành unit test ngay lập tức.

```java
@Test
void recordsCurrentVipInvoiceBehavior() {
    // Fixture dùng database kiểm thử và mail sink được kiểm soát.
    testDatabase.insertCustomer("C-1", true, "learner@example.test");

    Invoice invoice = legacyInvoiceService.issue(
        "C-1",
        List.of(new InvoiceLineInput(10_000L, 1))
    );

    assertEquals(9_000L, invoice.totalCents());
    assertEquals(1, testDatabase.invoicesFor("C-1").size());
    assertEquals(1, mailSink.messages().size());
}
```

Đây là phác thảo: `testDatabase` và `mailSink` đại diện cho fixture kiểm thử của dự án. Với mã cũ gọi database tĩnh, có thể cần một database riêng cho test hoặc một adapter hiện có để chuẩn bị dữ liệu. Nếu email đang đi thẳng ra nhà cung cấp, hãy dùng sandbox hoặc một mail sink cục bộ trước khi chạy test.

Vì đoạn mã cũ gọi `LocalDate.now()` trực tiếp, test ngày ưu đãi chỉ lặp lại ổn định nếu môi trường có thể kiểm soát ngày chạy. Nếu chưa có cơ chế đó, hãy tạo một seam thời gian nhỏ trước khi cố định expected; không dựa vào ngày thực tế của máy phát triển hoặc CI.

### Characterization test không đồng nghĩa với xác nhận yêu cầu đúng

Test ghi lại hành vi hiện tại có thể vô tình ghi nhận cả lỗi cũ. Ví dụ, nếu chương trình hiện giảm giá sai ở đúng ngày cuối cùng, characterization test có thể ghi lại kết quả sai đó. Hãy phân biệt rõ:

- **Hành vi đang tồn tại:** điều mã hiện tại thực hiện.
- **Hành vi mong muốn:** điều yêu cầu nghiệp vụ đã xác nhận quy định.

Trong giai đoạn tách cấu trúc, giữ hành vi hiện tại để tránh thay đổi ngoài ý muốn. Nếu phát hiện bug, ghi nhận nó thành thay đổi có chủ đích với test thể hiện hành vi mong muốn; thực hiện riêng hoặc đánh dấu rõ trong cùng kế hoạch. Không âm thầm biến một bug thành hợp đồng mới chỉ vì test characterization đang xanh.

### Bao phủ các nhánh có rủi ro

Không cần lập tức kiểm thử mọi dòng mã. Bắt đầu từ những hành vi có ảnh hưởng lớn:

- Nhánh chính thành công.
- Nhánh không đủ điều kiện hoặc dữ liệu không hợp lệ.
- Giá trị ngay dưới, đúng tại và ngay trên ngưỡng.
- Lỗi khi đọc hoặc ghi dữ liệu.
- Side effect được yêu cầu hoặc bị cấm.
- Trường hợp thời gian, retry hoặc trạng thái có thể thay đổi kết quả.

Nếu mã cũ có quá nhiều nhánh để kiểm thử một lần, chọn một luồng nhỏ có giá trị và tạo characterization test cho luồng đó trước.

## 3. Tìm seam để điều khiển phụ thuộc

**Seam** là vị trí trong thiết kế nơi có thể thay đổi cách thực hiện một hành vi mà không phải viết lại phần gọi nó. Tạo seam giúp kiểm thử thay thế database, clock, email hoặc nguồn dữ liệu bằng fake/stub.

Các seam thường dùng:

| Nguồn phụ thuộc | Seam có thể tạo | Cách điều khiển trong test |
|---|---|---|
| Database hoặc DAO static | Repository interface hoặc wrapper | Fake repository trong bộ nhớ hoặc database test riêng |
| Email/SMS/HTTP | Gateway interface | Recording fake hoặc HTTP server giả lập |
| Thời gian hệ thống | `Clock` hoặc `TimeProvider` | `Clock.fixed(...)` |
| Random/UUID | `RandomGenerator`, `IdGenerator` | Seed cố định hoặc fake trả giá trị đã định trước |
| File và thư mục | Truyền `Path` hoặc `FileStore` | JUnit `@TempDir` |
| Cấu hình môi trường | Settings object bất biến | Tạo cấu hình trực tiếp trong test |
| Singleton hoặc static registry | Constructor injection hoặc adapter | Instance riêng theo test |

Không nhất thiết phải tạo interface cho mọi hàm. Nếu chỉ cần thay một giá trị thời gian, tiêm `Clock` là đủ. Nếu cần thay một hệ thống bên ngoài, port mô tả đúng khả năng mà ứng dụng sử dụng thường hữu ích hơn một interface tổng quát không rõ trách nhiệm.

### Bọc static call trước khi thay toàn bộ kiến trúc

Nếu mã cũ gọi `LegacyDatabase` trực tiếp ở nhiều nơi, có thể tạo một adapter nhỏ bao quanh nó:

```java
public interface CustomerReader {
    Optional<Customer> findById(String customerId);
}

public final class LegacyCustomerReader implements CustomerReader {
    @Override
    public Optional<Customer> findById(String customerId) {
        return Optional.ofNullable(
            LegacyDatabase.findCustomer(customerId)
        );
    }
}
```

Sau đó truyền `CustomerReader` vào lớp cần kiểm thử. Adapter vẫn dùng static API cũ, nhưng logic nghiệp vụ không còn gọi trực tiếp API đó. Đây là một bước trung gian an toàn để chuyển dần hệ thống.

## 4. Rút một phép tính thuần ra khỏi phương thức lớn

Một trong những bước có giá trị cao là tìm đoạn logic chỉ phụ thuộc vào dữ liệu đầu vào và trả về kết quả, không cần database, network hoặc thời gian hệ thống tự đọc. Đoạn logic đó có thể trở thành hàm thuần (pure function) hoặc một policy nhỏ.

Trong ví dụ hóa đơn, phép tính giảm giá chỉ cần biết khách hàng có phải VIP hay không, tổng tiền và ngày áp dụng. Hãy truyền các giá trị đó vào thay vì để phép tính tự đọc database hoặc clock.

```java
import java.time.LocalDate;

public final class DiscountPolicy {
    private static final LocalDate PROMOTION_END = LocalDate.of(2026, 12, 31);

    public long discountCents(
        boolean vipCustomer,
        long subtotalCents,
        LocalDate today
    ) {
        if (vipCustomer && today.isBefore(PROMOTION_END)) {
            return subtotalCents / 10;
        }
        return 0L;
    }
}
```

Điều kiện `isBefore` giữ đúng ngữ nghĩa của đoạn mã cũ: ngày 30/12 còn ưu đãi, ngày 31/12 không còn. Khi trích xuất, đừng tự đổi điều kiện sang `!today.isAfter(...)` vì đó là thay đổi hành vi tại ngày biên. Nếu nghiệp vụ muốn bao gồm ngày 31/12, hãy thay đổi sau bằng một yêu cầu riêng và test tương ứng.

Kiểm thử policy mới bằng đầu vào xác định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesVipDiscountBeforePromotionEnd() {
        assertEquals(
            1_000L,
            policy.discountCents(
                true, 10_000L, LocalDate.of(2026, 12, 30)
            )
        );
    }

    @Test
    void doesNotApplyDiscountOnPromotionEndDate() {
        assertEquals(
            0L,
            policy.discountCents(
                true, 10_000L, LocalDate.of(2026, 12, 31)
            )
        );
    }

    @Test
    void doesNotApplyDiscountToNonVipCustomer() {
        assertEquals(
            0L,
            policy.discountCents(
                false, 10_000L, LocalDate.of(2026, 12, 30)
            )
        );
    }
}
```

Các test này nhanh và không cần fixture database hay thời gian thực. Sau khi thêm chúng, quay lại characterization test của service cũ. Kết quả cuối phải giữ nguyên cho các ví dụ đã ghi nhận.

## 5. Thay phụ thuộc ẩn bằng constructor injection

Sau khi rút phép tính, hãy đưa những phụ thuộc bên ngoài ra constructor. Một thiết kế chuyển tiếp có thể như sau:

```java
public interface InvoiceRepository {
    void save(Invoice invoice);
}

public interface NotificationGateway {
    void sendInvoiceIssued(String email, String invoiceId);
}

public interface CustomerReader {
    Optional<Customer> findById(String customerId);
}
```

Trong ví dụ tiếp theo, các kiểu dữ liệu của ứng dụng được rút gọn như sau:

```java
public record Customer(String id, boolean isVip, String email) {}

public record IssueInvoiceCommand(
    String invoiceId,
    String customerId,
    long subtotalCents
) {}

public record Invoice(
    String id,
    String customerId,
    long subtotalCents,
    long discountCents
) {
    public long totalCents() {
        return Math.subtractExact(subtotalCents, discountCents);
    }
}

public final class CustomerNotFoundException extends RuntimeException {
    public CustomerNotFoundException(String customerId) {
        super("Customer not found: " + customerId);
    }
}
```

Lớp ứng dụng nhận các hợp đồng này qua constructor:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class IssueInvoiceHandler {
    private final CustomerReader customers;
    private final InvoiceRepository invoices;
    private final NotificationGateway notifications;
    private final DiscountPolicy discounts;
    private final Clock clock;

    public IssueInvoiceHandler(
        CustomerReader customers,
        InvoiceRepository invoices,
        NotificationGateway notifications,
        DiscountPolicy discounts,
        Clock clock
    ) {
        this.customers = Objects.requireNonNull(customers);
        this.invoices = Objects.requireNonNull(invoices);
        this.notifications = Objects.requireNonNull(notifications);
        this.discounts = Objects.requireNonNull(discounts);
        this.clock = Objects.requireNonNull(clock);
    }

    public Invoice issue(IssueInvoiceCommand command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(() -> new CustomerNotFoundException(command.customerId()));

        LocalDate today = LocalDate.now(clock);
        long discount = discounts.discountCents(
            customer.isVip(), command.subtotalCents(), today
        );

        Invoice invoice = new Invoice(
            command.invoiceId(),
            customer.id(),
            command.subtotalCents(),
            discount
        );

        invoices.save(invoice);
        notifications.sendInvoiceIssued(customer.email(), invoice.id());
        return invoice;
    }
}
```

Các kiểu `Customer`, `Invoice`, `IssueInvoiceCommand` và `CustomerNotFoundException` là mô hình minh họa của ứng dụng. Điều quan trọng là handler không còn tự tạo database client, đọc ngày thực tế hoặc gọi mail SDK. Những phụ thuộc đó được cung cấp từ bên ngoài.

Thứ tự `save` rồi gửi thông báo trong ví dụ phản ánh hành vi đã chọn để minh họa. Khi chuyển đổi mã cũ, phải giữ đúng thứ tự quan sát được nếu nó là một phần của hợp đồng. Nếu lưu thành công nhưng gửi email thất bại, hệ thống có thể cần outbox hoặc cơ chế retry; đừng tự thêm thay đổi transaction trong bước chỉ nhằm tách cấu trúc.

## 6. Dùng fake để kiểm thử luồng đã tách

Khi phụ thuộc đã được tiêm, có thể tạo fake nhỏ cho mỗi test. Fake repository giữ hóa đơn trong bộ nhớ; fake notification ghi lại yêu cầu gửi:

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryInvoiceRepository implements InvoiceRepository {
    private final List<Invoice> saved = new ArrayList<>();

    @Override
    public void save(Invoice invoice) {
        saved.add(invoice);
    }

    List<Invoice> savedInvoices() {
        return List.copyOf(saved);
    }
}

record SentNotification(String email, String invoiceId) {}

final class RecordingNotificationGateway implements NotificationGateway {
    private final List<SentNotification> sent = new ArrayList<>();

    @Override
    public void sendInvoiceIssued(String email, String invoiceId) {
        sent.add(new SentNotification(email, invoiceId));
    }

    List<SentNotification> sentMessages() {
        return List.copyOf(sent);
    }
}
```

Một fake customer reader có thể cung cấp dữ liệu cố định:

```java
import java.util.Arrays;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

final class FixedCustomerReader implements CustomerReader {
    private final Map<String, Customer> customers;

    FixedCustomerReader(Customer... initialCustomers) {
        this.customers = Arrays.stream(initialCustomers)
            .collect(Collectors.toUnmodifiableMap(Customer::id, customer -> customer));
    }

    @Override
    public Optional<Customer> findById(String customerId) {
        return Optional.ofNullable(customers.get(customerId));
    }
}
```

Trong test, tạo các fake mới và clock cố định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class IssueInvoiceHandlerTest {
    @Test
    void calculatesSavesAndNotifiesForVipCustomer() {
        var customer = new Customer("C-1", true, "learner@example.test");
        var customers = new FixedCustomerReader(customer);
        var invoices = new InMemoryInvoiceRepository();
        var notifications = new RecordingNotificationGateway();
        var clock = Clock.fixed(
            Instant.parse("2026-12-30T10:00:00Z"), ZoneOffset.UTC
        );
        var handler = new IssueInvoiceHandler(
            customers, invoices, notifications, new DiscountPolicy(), clock
        );

        Invoice result = handler.issue(
            new IssueInvoiceCommand("INV-1", "C-1", 10_000L)
        );

        assertEquals(1_000L, result.discountCents());
        assertEquals(1, invoices.savedInvoices().size());
        assertEquals(result, invoices.savedInvoices().get(0));
        assertEquals(
            List.of(new SentNotification("learner@example.test", "INV-1")),
            notifications.sentMessages()
        );
    }
}
```

Đoạn test giả định các record `Customer`, `Invoice` và `IssueInvoiceCommand` có accessor như được sử dụng. Nó xác nhận kết quả, trạng thái lưu trong fake và thông điệp được ghi nhận. Vì fake được tạo trong từng test, dữ liệu không rò rỉ giữa các ca.

## 7. Rút logic từng phần, không di chuyển tất cả cùng lúc

Một lộ trình thực tế thường gồm nhiều bước nhỏ:

1. **Ghi nhận hành vi:** Tạo characterization test cho một luồng có giá trị.
2. **Tạo seam:** Bọc một static call hoặc phụ thuộc khó thay thế bằng interface/adapter nhỏ.
3. **Kiểm soát thời gian và randomness:** Tiêm `Clock`, ID generator hoặc nguồn random khi chúng ảnh hưởng kết quả.
4. **Rút phép tính thuần:** Di chuyển công thức hoặc quyết định nghiệp vụ sang hàm/policy nhận đủ đầu vào.
5. **Viết unit test cho phần vừa rút:** Bao phủ nhánh chính và các giá trị biên đã xác nhận.
6. **Chạy lại characterization tests:** Xác nhận luồng công khai vẫn giữ hành vi cũ.
7. **Tách điều phối:** Khi đã có các phụ thuộc rõ ràng, chuyển phần workflow sang handler/use case.
8. **Thay adapter dần:** Dùng implementation thật trong production và fake trong unit test.
9. **Bổ sung integration tests:** Kiểm tra phần mapping, query, transaction và giao tiếp thật.

Mỗi lần chỉ nên thay đổi một ranh giới hoặc một nhóm logic liên quan. Nếu test thất bại, có thể xác định bước gần nhất gây ra khác biệt.

## 8. Làm việc với mã không có test hoặc rất khó dựng fixture

Đôi khi không thể chạy characterization test ngay vì lớp phụ thuộc quá nhiều vào hệ thống bên ngoài. Có thể tiến hành theo cách thận trọng:

- Tìm một điểm gọi công khai nhỏ hơn hoặc một luồng ít phụ thuộc hơn để bắt đầu.
- Chạy một kiểm thử tích hợp trên database test hoặc sandbox có dữ liệu được tạo riêng.
- Bọc static call hoặc constructor tại vị trí gần nhất để tạo seam.
- Nếu chưa thể thay phụ thuộc, dùng một test harness tạm thời để gọi qua public API và ghi nhận kết quả.
- Ghi lại đầu vào, đầu ra, side effect và môi trường cần thiết để tái hiện.
- Sau khi có seam, thêm unit tests cho logic được rút ra và giữ lại một số integration tests bảo vệ adapter.

Không cần tạo một bộ test hoàn hảo trước khi sửa bất cứ dòng nào. Nhưng trước khi di chuyển logic có rủi ro, cần có ít nhất một cách quan sát hành vi hiện tại để biết mình có làm thay đổi nó hay không.

Nếu một luồng quá khó kiểm thử do phụ thuộc không thể khởi tạo, đừng cố mock private method hoặc sửa visibility chỉ để test. Hãy tìm ranh giới có ý nghĩa: một dependency được tạo, một thao tác I/O, một phép tính độc lập hoặc một hợp đồng giữa hai module.

## 9. Giữ nguyên hành vi trong khi refactor

Refactor là thay đổi cấu trúc mà không thay đổi hành vi quan sát được. Khi tách logic khỏi mã khó kiểm thử, cần chú ý các chi tiết thường bị thay đổi ngoài ý muốn:

- Thứ tự truy vấn, lưu và gửi side effect.
- Quy tắc làm tròn, kiểu số và overflow.
- Điều kiện biên như `<` so với `<=`, ngày bắt đầu và ngày kết thúc.
- Cách xử lý `null`, collection rỗng và dữ liệu thiếu.
- Loại exception, thời điểm ném và cách ánh xạ lỗi.
- Transaction boundary, commit/rollback và retry.
- Thứ tự phần tử trong kết quả.
- Cách chuẩn hóa timezone, locale, encoding và chuỗi.

Không tự ý “làm sạch” những hành vi này trong lúc chỉ di chuyển mã. Nếu thấy hành vi có vẻ sai, ghi lại bằng test riêng và xác nhận yêu cầu trước khi thay đổi.

### So sánh kết quả cũ và mới

Trong một số trường hợp, có thể chạy logic cũ và logic mới với cùng bộ dữ liệu trong test để so sánh kết quả. Cách này hữu ích khi thuật toán có nhiều nhánh hoặc dữ liệu thực tế đa dạng. Tuy nhiên:

- Chỉ chạy cả hai nếu việc thực thi không tạo side effect trùng lặp.
- Dùng bản sao dữ liệu hoặc đầu vào thuần; không gửi hai email hay ghi hai giao dịch thật.
- Ghi nhận khác biệt có chủ đích và khác biệt ngoài ý muốn.
- Không dùng so sánh kết quả làm lý do giữ nguyên bug đã được xác nhận cần sửa.

Đối với kết quả phức tạp, snapshot/golden master có thể giúp bắt đầu, nhưng cần giữ fixture nhỏ, dễ hiểu và review được. Snapshot quá lớn hoặc chứa timestamp/ID ngẫu nhiên có thể làm kiểm thử nhiễu và che mất khác biệt quan trọng.

## 10. Xử lý database và side effect khi tách logic

Khi phương thức cũ vừa ghi database vừa gửi thông báo, cần xác định rõ thứ tự và ngữ nghĩa lỗi. Ví dụ:

| Tình huống | Câu hỏi cần xác định |
|---|---|
| Ghi database thất bại | Có được phép gửi thông báo không? Thông thường phải xác định trước, không gửi nếu dữ liệu chưa được chấp nhận. |
| Ghi database thành công, gửi email thất bại | Hóa đơn vẫn tồn tại không? Có retry, outbox hoặc trạng thái gửi riêng không? |
| Gửi email thành công nhưng response timeout | Làm sao tránh gửi trùng khi retry? |
| Hai yêu cầu đồng thời | Có thể tạo hai hóa đơn hoặc cập nhật ghi đè không? |
| Rollback transaction | Side effect ngoài database có được hoàn tác không? |

Fake repository có thể kiểm tra luồng điều phối và trạng thái trong bộ nhớ, nhưng không chứng minh transaction database thật hoạt động đúng. Giữ integration test cho transaction, constraint, locking và mapping. Với side effect bất đồng bộ hoặc cần độ tin cậy cao, cân nhắc outbox và idempotency theo yêu cầu hệ thống.

## 11. Những cách tách logic dễ gây hại

| Cách làm | Vấn đề | Cách tốt hơn |
|---|---|---|
| Viết lại toàn bộ lớp trước khi có test | Khó biết khác biệt do đâu | Tạo characterization test và thay đổi theo bước nhỏ. |
| Chỉ test private method | Kiểm thử gắn với cấu trúc nội bộ, không bảo vệ hợp đồng | Test qua public behavior; trích xuất logic có ý nghĩa thành hàm/lớp riêng. |
| Mock mọi thứ | Test phản ánh cách triển khai và khó bảo trì | Dùng đối tượng miền thật, fake cho port và mock cho tương tác quan trọng. |
| Tạo interface cho mọi lớp | Tăng độ phức tạp mà không tạo seam hữu ích | Tách phụ thuộc biến động hoặc side effect thực sự. |
| Sửa bug cùng lúc với refactor mà không tách rõ | Không biết test đỏ vì thay cấu trúc hay đổi yêu cầu | Ghi nhận hành vi, tạo test cho bug và thực hiện thay đổi có chủ đích. |
| Thay `LocalDate.now()` bằng ngày cố định trong production | Làm sai hành vi chạy thật | Tiêm `Clock`; production dùng clock hệ thống, test dùng clock cố định. |
| Fake mô phỏng database quá đơn giản nhưng coi như bằng chứng tích hợp | Bỏ sót SQL, transaction và constraint | Chạy integration tests với database tương thích. |
| Chuyển thứ tự side effect trong lúc tách | Có thể thay đổi dữ liệu hoặc gửi thông báo sai thời điểm | Ghi nhận thứ tự hiện tại và kiểm thử hợp đồng. |

## 12. Checklist trước khi rút logic

- [ ] Đã xác định một luồng công khai cụ thể để bắt đầu.
- [ ] Đã có characterization test hoặc một cách đáng tin cậy để quan sát hành vi hiện tại.
- [ ] Expected phản ánh hành vi đang tồn tại; các bug đã biết được ghi nhận riêng.
- [ ] Đã liệt kê phụ thuộc ẩn: database, clock, random, file, mạng, cấu hình và singleton.
- [ ] Đã chọn seam nhỏ nhất phù hợp cho từng phụ thuộc cần kiểm soát.
- [ ] Phép tính hoặc quyết định được rút ra nhận đầu vào tường minh và không tự tạo side effect.
- [ ] Unit test mới kiểm tra nhánh chính và trường hợp biên.
- [ ] Characterization tests vẫn đạt sau mỗi lần di chuyển logic.
- [ ] Thứ tự side effect, exception, transaction và quy tắc làm tròn được giữ nguyên.
- [ ] Adapter thật có integration tests cho các thuộc tính fake không mô phỏng được.

## 13. Bài tập thực hành

Một lớp `LegacySubscriptionService` có phương thức `renew(subscriptionId)` thực hiện tất cả các việc sau:

- Đọc subscription từ static DAO.
- Gọi `LocalDate.now()` để kiểm tra ngày hết hạn.
- Tính phí gia hạn theo loại gói.
- Ghi ngày hết hạn mới vào database.
- Gửi email xác nhận qua static mail client.

Hãy thực hiện theo từng bước:

1. Viết characterization test cho gói BASIC và PREMIUM, gồm trường hợp còn hạn và đã hết hạn. Xác nhận ngày biên theo hành vi hiện tại.
2. Liệt kê các phụ thuộc ẩn và side effect; xác định kết quả nào cần quan sát.
3. Tạo `SubscriptionReader`, `SubscriptionRepository`, `NotificationGateway` và seam thời gian bằng `Clock` hoặc abstraction tương đương.
4. Rút phép tính phí và quy tắc ngày hết hạn thành `RenewalPolicy` nhận dữ liệu tường minh.
5. Viết unit tests cho policy bằng ngày cố định và expected rõ ràng.
6. Tạo fake repository và recording notification gateway để kiểm thử use case mà không gọi database hoặc email thật.
7. Giữ integration test xác nhận adapter database cập nhật đúng và adapter email ánh xạ đúng request.
8. Tạo một test cho trường hợp lưu thất bại để xác nhận chính sách gửi thông báo được thực hiện đúng.

Khi hoàn thành, giải thích từng bước đã tạo seam nào, logic nào được rút ra và characterization test nào chứng minh hành vi cũ vẫn được giữ nguyên.

## Kết luận

Để rút logic ra khỏi mã khó kiểm thử, hãy bắt đầu bằng việc quan sát hành vi hiện tại qua characterization tests. Tiếp theo, tạo seam cho database, thời gian, random và dịch vụ ngoài; rút các phép tính thuần ra với đầu vào tường minh; rồi chuyển điều phối sang use case nhận phụ thuộc qua constructor. Mỗi bước cần giữ kiểm thử hồi quy chạy được và phân biệt rõ refactor với thay đổi yêu cầu. Fake giúp kiểm tra luồng ứng dụng nhanh, còn integration tests tiếp tục bảo vệ các chi tiết mà fake không thể mô phỏng. Cách chuyển đổi từng bước giúp đưa mã cũ vào chu trình Red–Green–Refactor mà vẫn kiểm soát được rủi ro.
