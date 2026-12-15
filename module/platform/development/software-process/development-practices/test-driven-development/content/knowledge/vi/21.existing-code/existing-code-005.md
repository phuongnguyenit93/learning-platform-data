# Tạo điểm tách phụ thuộc (seam) bằng thay đổi có kiểm soát

Khi làm việc với mã nguồn có sẵn, một chức năng có thể gọi trực tiếp cơ sở dữ liệu, đọc đồng hồ hệ thống, tạo HTTP client hoặc khởi tạo dịch vụ bên ngoài ngay bên trong phương thức. Những phụ thuộc bị gắn chặt như vậy khiến test khó điều khiển dữ liệu, khó tái tạo lỗi và khó kiểm tra hành vi mà không chạy toàn bộ hệ thống. Thay đổi lớn để “làm sạch” tất cả cùng lúc lại có thể gây hồi quy vì nhóm chưa hiểu hết hành vi cũ.

Một cách tiếp cận an toàn là tạo **điểm tách phụ thuộc (seam)**: một vị trí trong cấu trúc chương trình cho phép thay đổi hành vi được sử dụng mà không cần sửa chính đoạn mã đang gọi hành vi đó. Ta tạo seam bằng một thay đổi nhỏ, giữ cách ứng dụng chạy bình thường, rồi dùng test double để kiểm tra hành vi qua điểm tách mới. Sau khi có phản hồi đáng tin cậy, nhóm mới tiếp tục mở rộng hoặc cải thiện thiết kế.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chương **Mã nguồn có sẵn**. Mô-đun hướng dẫn thực hành Test-Driven Development theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn.

## 1. Seam là gì và giải quyết vấn đề nào?

Trong kỹ thuật làm việc với mã cũ, seam là một điểm mà tại đó có thể thay thế hành vi của chương trình mà không phải chỉnh sửa trực tiếp đoạn mã cần được kiểm tra. Một **enabling point** (điểm cho phép lựa chọn) là nơi quyết định dùng implementation nào tại seam đó.

Ví dụ, một dịch vụ tạo đơn gọi trực tiếp `new PaymentClient()` bên trong phương thức. Mỗi lần test chạy, nó đều tạo client thật và có thể gửi request ra ngoài. Nếu dịch vụ nhận một `PaymentPort` từ constructor, test có thể truyền stub hoặc fake, còn ứng dụng production truyền adapter thanh toán thật. Interface và constructor là seam; nơi cấu hình ứng dụng chọn adapter thật hoặc fake là enabling point.

Seam hữu ích khi cần:

- Thay dịch vụ bên ngoài bằng stub, fake hoặc mock để test không phụ thuộc mạng.
- Cố định đồng hồ hoặc bộ sinh ID để kiểm tra thời gian và dữ liệu xác định.
- Thay repository thật bằng repository trong bộ nhớ để kiểm tra quy tắc nghiệp vụ.
- Cô lập một phần mã cũ mà chưa thể viết lại hoặc thay đổi kiến trúc toàn hệ thống.
- Chuyển dần từ implementation cũ sang implementation mới trong khi vẫn giữ cùng hợp đồng sử dụng.

Seam không phải mục tiêu tự thân. Không cần tạo interface cho mọi lớp hoặc bọc mọi lời gọi. Hãy tạo điểm tách ở nơi phụ thuộc đang cản trở việc kiểm tra hành vi hoặc khiến thay đổi có rủi ro cao.

## 2. Nhận diện phụ thuộc đang bị gắn chặt

Trước khi sửa mã, hãy tìm những thứ mà phương thức đang tự tạo, tự truy cập hoặc lấy từ môi trường. Các dấu hiệu thường gặp gồm:

| Dấu hiệu trong mã | Vì sao khó kiểm thử | Seam có thể tạo |
|---|---|---|
| `new HttpClient()` hoặc `new PaymentClient()` trong phương thức | Test không thể thay phản hồi dịch vụ ngoài | Truyền interface/adapter qua constructor |
| `DriverManager.getConnection(...)` hoặc gọi database trực tiếp | Test cần database và dữ liệu thật | Tách repository hoặc gateway |
| `System.currentTimeMillis()` hoặc `LocalDate.now()` | Test phụ thuộc thời điểm chạy | Truyền `Clock` hoặc nguồn thời gian |
| `UUID.randomUUID()` hoặc `new Random()` | Kết quả thay đổi giữa các lần chạy | Truyền bộ sinh ID hoặc nguồn ngẫu nhiên |
| Đọc file theo đường dẫn cố định | Test phụ thuộc file và môi trường máy | Truyền `Path`, interface đọc file hoặc nội dung đầu vào |
| Gọi phương thức static có tác dụng phụ | Khó thay thế trong test | Bọc lời gọi trong adapter đối tượng |
| Singleton toàn cục giữ trạng thái | Test ảnh hưởng lẫn nhau | Đưa trạng thái và vòng đời vào composition root |

Không phải mọi `new` đều là vấn đề. Tạo value object, collection hoặc đối tượng thuần túy có chi phí thấp thường không cần seam. Cần chú ý khi đối tượng tạo ra thực hiện I/O, giữ trạng thái dùng chung, phụ thuộc thời gian/môi trường hoặc giao tiếp với một hệ thống khác.

## 3. Ví dụ: dịch vụ cũ tự tạo phụ thuộc thanh toán

Giả sử hệ thống hiện tại có một dịch vụ đặt hàng như sau:

```java
final class LegacyOrderService {
    Order placeOrder(OrderDraft draft) {
        InventoryClient inventory = new InventoryClient();
        if (!inventory.hasStock(draft.sku(), draft.quantity())) {
            throw new InsufficientStockException(draft.sku());
        }

        PaymentClient payment = new PaymentClient();
        PaymentResult result = payment.charge(draft.totalInVnd());
        if (!result.approved()) {
            throw new PaymentDeclinedException();
        }

        Order order = Order.from(draft);
        order.markPaid();
        new JdbcOrderRepository().save(order);
        return order;
    }
}
```

Phương thức này tự tạo ba phụ thuộc có tác dụng phụ: kiểm tra tồn kho, thu tiền và ghi database. Test muốn kiểm tra “tồn kho không đủ thì không gửi yêu cầu thanh toán” phải gọi hoặc thay thế được các client và repository. Nhưng vì chúng được tạo trực tiếp bên trong phương thức, test không có điểm để cung cấp phản hồi có kiểm soát.

Viết lại toàn bộ dịch vụ hoặc thay framework ngay lập tức có thể làm phạm vi thay đổi quá lớn. Thay vào đó, hãy tìm seam nhỏ nhất cho những phụ thuộc cần kiểm soát trước tiên.

## 4. Tạo seam bằng interface và constructor injection

Một thay đổi có kiểm soát là định nghĩa các hợp đồng nhỏ cho phụ thuộc và cho phép constructor nhận implementation. Constructor mặc định vẫn có thể cấu hình adapter production để những nơi gọi cũ tiếp tục hoạt động trong giai đoạn chuyển đổi.

```java
import java.util.Objects;

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PaymentPort {
    PaymentResult charge(long amountInVnd);
}

interface OrderStore {
    void save(Order order);
}

final class OrderService {
    private final InventoryPort inventory;
    private final PaymentPort payment;
    private final OrderStore orders;

    // Composition root cũ vẫn có thể dùng constructor mặc định.
    OrderService() {
        this(new InventoryClientAdapter(),
             new PaymentClientAdapter(),
             new JdbcOrderStore());
    }

    // Seam cho test và cho cấu hình dependency injection.
    OrderService(InventoryPort inventory,
                 PaymentPort payment,
                 OrderStore orders) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payment = Objects.requireNonNull(payment);
        this.orders = Objects.requireNonNull(orders);
    }

    Order placeOrder(OrderDraft draft) {
        if (!inventory.hasStock(draft.sku(), draft.quantity())) {
            throw new InsufficientStockException(draft.sku());
        }

        PaymentResult result = payment.charge(draft.totalInVnd());
        if (!result.approved()) {
            throw new PaymentDeclinedException();
        }

        Order order = Order.from(draft);
        order.markPaid();
        orders.save(order);
        return order;
    }
}
```

Các lớp `InventoryClientAdapter`, `PaymentClientAdapter` và `JdbcOrderStore` là adapter production triển khai các interface tương ứng. Chúng có thể tiếp tục gọi những API cũ; việc tạo seam không bắt buộc phải thay đổi cách giao tiếp với hệ thống bên ngoài ngay lập tức.

Constructor mặc định giữ khả năng tạo dịch vụ theo cách cũ trong giai đoạn chuyển tiếp. Ở hệ thống đã có composition root hoặc dependency injection framework, có thể cấu hình adapter thật ở nơi khởi tạo ứng dụng và bỏ constructor mặc định sau khi mọi caller đã được chuyển đổi. Constructor nhận phụ thuộc nên có phạm vi truy cập phù hợp với cấu trúc dự án; ví dụ để package-private nếu chỉ test trong cùng package cần dùng.

Điểm quan trọng là phần logic đặt hàng giờ phụ thuộc vào hợp đồng `InventoryPort`, `PaymentPort` và `OrderStore`, không phụ thuộc trực tiếp vào cách tạo client hoặc cách lưu dữ liệu. Test có thể điều khiển từng phản hồi qua constructor.

## 5. Dùng test double tại seam mới

Sau khi có seam, ta có thể viết test tập trung vào hành vi của `OrderService`. Ví dụ, dùng stub cho tồn kho, spy đơn giản cho cổng thanh toán và fake cho nơi lưu đơn:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingPaymentPort implements PaymentPort {
    private int chargeCalls;

    @Override
    public PaymentResult charge(long amountInVnd) {
        chargeCalls++;
        return PaymentResult.approvedResult();
    }

    int chargeCalls() {
        return chargeCalls;
    }
}

final class InMemoryOrderStore implements OrderStore {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}
```

Test kiểm tra tồn kho không đủ:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void doesNotChargeOrSaveOrder_whenInventoryIsInsufficient() {
    InventoryPort noStock = (sku, quantity) -> false;
    RecordingPaymentPort payment = new RecordingPaymentPort();
    InMemoryOrderStore orders = new InMemoryOrderStore();
    OrderService service = new OrderService(noStock, payment, orders);

    assertThrows(InsufficientStockException.class,
            () -> service.placeOrder(validDraft()));

    assertEquals(0, payment.chargeCalls());
    assertTrue(orders.savedOrders().isEmpty());
}
```

Test không gọi kho hàng, cổng thanh toán hoặc database thật. Nó xác nhận hợp đồng quan trọng: khi không đủ tồn kho, dịch vụ ném lỗi phù hợp và không phát sinh thanh toán hay lưu đơn.

Test khác có thể kiểm tra thanh toán thành công:

```java
@Test
void savesPaidOrder_whenInventoryAndPaymentAreApproved() {
    InventoryPort availableStock = (sku, quantity) -> true;
    RecordingPaymentPort payment = new RecordingPaymentPort();
    InMemoryOrderStore orders = new InMemoryOrderStore();
    OrderService service = new OrderService(availableStock, payment, orders);

    Order result = service.placeOrder(validDraft());

    assertEquals(OrderStatus.PAID, result.status());
    assertEquals(1, payment.chargeCalls());
    assertEquals(1, orders.savedOrders().size());
}
```

Các test này kiểm tra hành vi qua API công khai của dịch vụ và quan sát các tương tác có ý nghĩa ở ranh giới. Nếu chỉ cần xác nhận trạng thái đơn, có thể dùng assertion trên kết quả; chỉ thêm bộ đếm hoặc mock verification khi việc không gọi hoặc gọi đúng một lần là một phần của hợp đồng.

## 6. Tạo seam cho đồng hồ và dữ liệu thời gian

Thời gian hệ thống là một phụ thuộc thường bị ẩn. Mã cũ có thể gọi `LocalDate.now()` hoặc `Instant.now()` ở nhiều nơi. Test chạy vào ngày khác nhau có thể cho kết quả khác nhau, đặc biệt với hạn dùng, thời gian khóa tài khoản hoặc thời hạn token.

Trong Java, `java.time.Clock` là một seam có sẵn:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

final class PasswordResetService {
    private final Clock clock;

    PasswordResetService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    Instant expiresAt() {
        return Instant.now(clock).plus(Duration.ofMinutes(15));
    }
}
```

Test truyền đồng hồ cố định:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void setsResetExpiryFifteenMinutesAfterCurrentTime() {
    Instant now = Instant.parse("2026-04-10T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    PasswordResetService service = new PasswordResetService(clock);

    assertEquals(now.plus(Duration.ofMinutes(15)), service.expiresAt());
}
```

Trong production, cấu hình `Clock.systemUTC()` hoặc clock phù hợp với quy tắc múi giờ của ứng dụng. Test có thể kiểm tra đúng mốc thời gian mà không cần chờ đồng hồ thật. Khi tạo seam cho thời gian, hãy làm rõ quy tắc đang dùng instant, local date hay múi giờ nghiệp vụ; không chuyển đổi múi giờ tùy tiện chỉ để test dễ viết.

Nếu mã cũ có nhiều lời gọi thời gian rải rác, có thể bắt đầu bằng một wrapper nhỏ hoặc truyền `Clock` vào thành phần đang thay đổi. Tránh thay tất cả lời gọi toàn hệ thống trong cùng một commit nếu chưa có test bao phủ.

## 7. Các loại seam thường gặp

Có nhiều cách tạo seam. Chọn cách ít xâm lấn nhất nhưng vẫn tạo được điểm điều khiển rõ ràng.

| Loại seam | Cách hoạt động | Ví dụ phù hợp |
|---|---|---|
| Object seam | Thay implementation qua đa hình hoặc interface | `PaymentPort` nhận adapter thật hoặc stub |
| Constructor seam | Cung cấp phụ thuộc khi tạo đối tượng | Constructor nhận repository hoặc `Clock` |
| Parameter seam | Truyền giá trị/chiến lược vào phương thức | Truyền ngày hiện tại hoặc policy vào phép tính |
| Factory seam | Thay nơi tạo đối tượng | Truyền `PaymentClientFactory` thay cho `new` trực tiếp |
| Wrapper/adapter seam | Bao một API static hoặc thư viện khó thay thế | Bọc `LegacyMailer.send(...)` sau `NotificationPort` |
| Link/build seam | Chọn implementation ở cấu hình liên kết hoặc build | Chọn adapter theo profile hoặc module triển khai |

### Object seam

Đối tượng gọi một interface thay vì lớp cụ thể. Đây thường là lựa chọn rõ ràng trong Java khi phụ thuộc có hợp đồng ổn định và cần thay thế trong test.

### Parameter seam

Nếu hành vi chỉ phụ thuộc vào một giá trị biến đổi, truyền giá trị đó vào có thể đủ. Ví dụ, thay vì gọi `LocalDate.now()` bên trong `isExpired()`, phương thức có thể nhận ngày tham chiếu. Cách này đơn giản nhưng không nên làm API production trở nên khó dùng; một overload hoặc service nhận `Clock` có thể phù hợp hơn.

### Factory seam

Nếu cần kiểm soát việc tạo một đối tượng phức tạp, truyền một factory có thể giúp test cung cấp implementation thay thế. Tuy nhiên, nếu chỉ có một phụ thuộc và constructor injection đã đủ, factory có thể là lớp trừu tượng không cần thiết.

### Wrapper seam cho API static

Khi không thể thay đổi thư viện cũ hoặc phương thức static, tạo adapter đối tượng mỏng để bao lời gọi. Test thay adapter; mã production adapter tiếp tục gọi API static. Điều này giúp cô lập ranh giới mà không phải viết lại thư viện.

## 8. Thay đổi có kiểm soát trong mã nguồn có sẵn

Tạo seam nên là một chuỗi thay đổi nhỏ, mỗi bước đều có thể kiểm tra. Một quy trình thực tế:

1. **Chọn một hành vi có rủi ro rõ:** ví dụ xử lý timeout thanh toán hoặc tính hạn token.
2. **Đọc caller và phụ thuộc:** xác định ai gọi phương thức, đối tượng nào được tạo và tác dụng phụ nào xảy ra.
3. **Ghi nhận hành vi hiện tại:** thêm characterization test cho kết quả đang được hệ thống sử dụng, kể cả hành vi chưa đẹp nhưng cần được hiểu trước khi thay đổi.
4. **Tìm seam hẹp nhất:** chọn một phụ thuộc đang cản trở test; không trừu tượng hóa toàn bộ hệ thống.
5. **Tạo điểm thay thế:** thêm interface, constructor parameter, factory hoặc wrapper và giữ đường cấu hình production hiện tại.
6. **Chạy test hiện có:** xác nhận thay đổi cấu trúc chưa làm đổi hành vi.
7. **Viết test qua seam:** cung cấp stub/fake để tạo thành công, từ chối, timeout hoặc trường hợp biên.
8. **Thực hiện thay đổi nhỏ:** chỉ thay logic cần thiết cho test hiện tại; chạy test mới và test hồi quy.
9. **Chuyển caller từng bước:** khi đã sẵn sàng, chuyển nơi khởi tạo sang composition root hoặc DI container.
10. **Loại bỏ đường chuyển tiếp:** chỉ xóa constructor cũ hoặc adapter tạm khi không còn caller phụ thuộc và test xác nhận hành vi.

Không phải dự án nào cũng cần đủ mười bước hoặc cần thêm một test riêng cho từng bước. Hãy điều chỉnh theo rủi ro và mức độ hiểu biết về mã. Với mã ít được kiểm tra và có nhiều tác dụng phụ, characterization test trước khi tách seam thường giúp giảm nguy cơ.

## 9. Characterization test trước khi thay đổi

Characterization test (test ghi nhận hành vi hiện tại) giúp mô tả điều mã cũ đang làm, nhất là khi tài liệu yêu cầu không đầy đủ. Mục tiêu ban đầu là ghi lại hành vi quan sát được để người phát triển hiểu tác động của việc tách seam.

Ví dụ, một hàm cũ tính hạn dùng bằng cách cộng 30 ngày theo ngày địa phương. Trước khi thay cách xử lý thời gian, hãy viết test thể hiện kết quả mà caller hiện đang dựa vào. Sau khi đưa `Clock` vào, test đó cần tiếp tục đạt nếu mục tiêu chỉ là thay điểm cung cấp thời gian.

Characterization test không tự chứng minh hành vi cũ là đúng nghiệp vụ. Nếu phát hiện hành vi cũ sai, hãy tách hai công việc:

- Thay đổi đầu tiên tạo seam và giữ hành vi hiện tại để giảm rủi ro cấu trúc.
- Thay đổi tiếp theo sửa hành vi theo yêu cầu đã xác nhận bằng test mới.

Việc tách này giúp reviewer biết thay đổi nào chỉ tạo khả năng kiểm soát, thay đổi nào thực sự đổi quy tắc.

## 10. Bảo toàn hành vi production trong giai đoạn chuyển đổi

Khi thêm constructor hoặc interface, cần giữ đường chạy production hoạt động như trước. Một số cách thường dùng:

- Giữ constructor cũ và cho nó gọi constructor mới với adapter production.
- Dùng factory mặc định để tạo implementation hiện hành.
- Cấu hình adapter thật tại composition root, nơi ứng dụng tập trung tạo object graph.
- Giữ nguyên thứ tự tác dụng phụ cho đến khi có test và quyết định rõ ràng cho phép thay đổi.
- Không thay timeout, retry, transaction hoặc cách xử lý lỗi trong cùng thay đổi chỉ vì đã chạm vào phụ thuộc đó.

Ví dụ constructor tương thích chỉ nên tồn tại trong thời gian chuyển tiếp. Sau khi caller được cập nhật sang constructor injection, có thể bỏ constructor mặc định để buộc nơi cấu hình cung cấp phụ thuộc tường minh. Thời điểm loại bỏ phụ thuộc vào phạm vi ứng dụng và quy trình triển khai.

Hãy cẩn thận với hai constructor có thể tạo cấu hình không nhất quán. Nếu một phụ thuộc là bắt buộc, kiểm tra `null` ở constructor và không cung cấp setter công khai tùy tiện để thay đổi giữa vòng đời đối tượng.

## 11. Những cách tạo seam có thể gây rủi ro

Không phải thay đổi nào tạo được điểm thay thế cũng là thay đổi tốt. Một số cách có thể làm tăng rủi ro:

| Cách làm | Rủi ro | Cách an toàn hơn |
|---|---|---|
| Thay toàn bộ kiến trúc để test một nhánh nhỏ | Phạm vi lớn, khó biết nguyên nhân hồi quy | Tách một phụ thuộc tại một thời điểm |
| Tạo interface cho mọi lớp | Nhiều abstraction không có giá trị | Chỉ tạo seam ở ranh giới có tác dụng phụ hoặc cần thay thế |
| Dùng service locator toàn cục | Phụ thuộc bị ẩn và test có thể ảnh hưởng lẫn nhau | Truyền phụ thuộc tường minh qua constructor |
| Thêm setter để thay mọi dependency | Object có thể rơi vào trạng thái chưa cấu hình | Dùng constructor cho phụ thuộc bắt buộc |
| Mock sâu các phương thức nội bộ | Test khóa chặt implementation | Kiểm tra hành vi qua API và ranh giới công khai |
| Sửa logic nghiệp vụ cùng lúc với tách seam | Khó tách lỗi cấu trúc và lỗi hành vi | Giữ hành vi trước, đổi quy tắc trong bước riêng |
| Dùng fake không tương thích adapter thật | Unit test xanh nhưng production sai | Chia sẻ contract test và có integration test |
| Bỏ constructor hoặc API cũ quá sớm | Caller chưa chuyển đổi bị lỗi | Chuyển caller có kiểm soát rồi mới xóa đường cũ |

## 12. TDD sau khi seam đã được tạo

Khi seam đã tồn tại, test có thể kiểm tra hành vi với phụ thuộc được điều khiển. Tiếp tục chu trình Red–Green–Refactor:

1. **Red:** viết test cho một quy tắc đã xác nhận, dùng stub/fake tại seam để tạo điều kiện cần thiết. Chạy test và xác nhận nó thất bại vì hành vi chưa được hỗ trợ.
2. **Green:** triển khai phần mã tối thiểu để test đạt. Không thay expected chỉ để test xanh.
3. **Refactor:** cải thiện cấu trúc SUT, adapter hoặc test double mà vẫn giữ hành vi được xác nhận.
4. **Kiểm tra tích hợp:** chạy test với adapter thật ở tầng phù hợp để xác nhận seam và implementation production tuân theo cùng hợp đồng.

Ví dụ, stub `PaymentPort` trả về từ chối để kiểm tra đơn không chuyển sang `PAID`. Sau khi test đạt, refactor có thể đổi cách lưu kết quả hoặc tách adapter mà không thay expected. Integration test riêng xác nhận adapter thanh toán gửi đúng request và diễn giải response từ nhà cung cấp.

Test double kiểm soát phản hồi nhưng không xác nhận nhà cung cấp thật hoạt động đúng. Vì vậy, seam tạo điều kiện cho unit test, còn contract test và integration test kiểm tra các ranh giới thật.

## 13. Checklist trước khi hoàn thành một thay đổi tạo seam

- [ ] Đã xác định phụ thuộc cụ thể đang cản trở việc kiểm thử hoặc thay đổi an toàn.
- [ ] Đã đọc caller và hiểu tác dụng phụ liên quan.
- [ ] Có characterization test hoặc bằng chứng phù hợp về hành vi hiện tại khi rủi ro yêu cầu.
- [ ] Seam mới đủ hẹp và có tên phản ánh hợp đồng thực tế.
- [ ] Implementation production hiện tại vẫn được cung cấp qua đường cấu hình rõ ràng.
- [ ] Test có thể truyền stub, fake hoặc mock mà không gọi dịch vụ thật.
- [ ] Test kiểm tra hành vi quan sát được, không phụ thuộc chi tiết nội bộ không thuộc hợp đồng.
- [ ] Thay đổi cấu trúc không vô tình đổi timeout, retry, thứ tự tác dụng phụ hoặc quy tắc nghiệp vụ.
- [ ] Test mới và test hồi quy liên quan đều đạt.
- [ ] Có kiểm thử tích hợp hoặc contract test phù hợp cho adapter thật.
- [ ] Đường chuyển tiếp chỉ bị loại bỏ sau khi caller đã được chuyển đổi và có bằng chứng an toàn.

Tạo seam bằng thay đổi có kiểm soát giúp đưa một phần mã cũ vào phạm vi kiểm thử mà không phải viết lại toàn bộ hệ thống. Khi phụ thuộc được cung cấp qua một điểm thay thế rõ ràng, JUnit có thể dùng test double để kiểm tra hành vi xác định, còn adapter production vẫn giữ kết nối với hệ thống thật. Kết hợp characterization test, thay đổi nhỏ và Red–Green–Refactor giúp nhóm hiểu hành vi trước khi sửa, phát hiện hồi quy sớm và từng bước cải thiện thiết kế với rủi ro thấp hơn.
