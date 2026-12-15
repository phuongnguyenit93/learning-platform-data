# Tránh dữ liệu dùng chung có thể thay đổi và phụ thuộc thứ tự chạy

Một bộ kiểm thử đáng tin cậy cần cho cùng một kết quả khi chạy riêng từng ca, chạy cả lớp hoặc chạy toàn bộ suite. Nếu nhiều kiểm thử cùng sửa một đối tượng dữ liệu, dùng chung trạng thái toàn cục hoặc dựa vào kết quả do kiểm thử khác tạo ra, kết quả có thể thay đổi theo thứ tự chạy. Những kiểm thử như vậy thường được gọi là **order-dependent tests** và có thể tạo ra lỗi chập chờn (flaky tests).

Trong Test-Driven Development (TDD), phản hồi nhanh chỉ có ích khi kết quả kiểm thử ổn định. Dữ liệu dùng chung có thể thay đổi làm một ca kiểm thử xanh khi chạy sau ca khác nhưng đỏ khi chạy độc lập. Bài này giải thích nguồn gốc của trạng thái dùng chung, cách tạo fixture độc lập bằng JUnit Jupiter, cách quản lý tài nguyên bên ngoài và cách phát hiện sự phụ thuộc thứ tự.

## 1. Trạng thái dùng chung có thể thay đổi là gì?

Trạng thái dùng chung (shared mutable state) là dữ liệu mà nhiều kiểm thử có thể đọc hoặc thay đổi. Một đối tượng được xem là dùng chung khi nhiều ca kiểm thử cùng tham chiếu đến nó, trực tiếp hoặc thông qua một singleton, cache, biến `static`, cơ sở dữ liệu hay tài nguyên hệ thống.

Ví dụ thường gặp:

- Danh sách, bản đồ hoặc đối tượng nghiệp vụ được khai báo `static` và bị sửa trong từng test.
- Một fixture được tạo ở `@BeforeAll` rồi nhiều test cùng cập nhật.
- Một lớp kiểm thử dùng `@TestInstance(PER_CLASS)` và lưu dữ liệu thay đổi trong field của instance.
- Cache, singleton hoặc biến toàn cục giữ kết quả của lần chạy trước.
- Nhiều test cùng dùng một bản ghi cơ sở dữ liệu, file, thư mục, cổng mạng hoặc tài khoản thử nghiệm.
- Các test thay đổi system property, default locale, timezone, clock hoặc trạng thái giả lập của dịch vụ mà không khôi phục.

Từ khóa `final` chỉ ngăn gán lại biến tham chiếu; nó không làm đối tượng mà biến tham chiếu đến trở nên bất biến. Ví dụ, `static final List<String>` vẫn có thể bị `add`, `remove` hoặc `clear` nếu danh sách đó có thể thay đổi.

## 2. Vì sao phụ thuộc thứ tự chạy gây lỗi?

Một kiểm thử nên tự chuẩn bị trạng thái đầu vào, thực hiện hành vi cần xác minh và kiểm tra kết quả. Nếu nó dựa vào dữ liệu do một test khác tạo ra, kết quả không còn độc lập.

Giả sử có hai kiểm thử cùng dùng một danh sách tĩnh:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class CartTest {
    private static final List<String> cartItems = new ArrayList<>();

    @Test
    void startsWithAnEmptyCart() {
        assertTrue(cartItems.isEmpty());
    }

    @Test
    void addsAnItemToTheCart() {
        cartItems.add("SKU-1");

        assertEquals(1, cartItems.size());
    }
}
```

Nếu `addsAnItemToTheCart` chạy trước, danh sách không còn rỗng khi `startsWithAnEmptyCart` chạy. Test thứ hai có thể thất bại dù bản thân logic kiểm tra giỏ hàng không sai. Nếu chỉ chạy riêng `startsWithAnEmptyCart` trong một tiến trình mới, nó lại đạt. Kết quả phụ thuộc lịch sử chạy của suite.

Không nên giải quyết bằng cách yêu cầu `startsWithAnEmptyCart` chạy trước hoặc `addsAnItemToTheCart` chạy sau. Cách đó giữ nguyên nguyên nhân và khiến bộ kiểm thử mong manh khi thêm, xóa hoặc chạy song song các ca khác.

## 3. Hiểu vòng đời test instance trong JUnit Jupiter

JUnit Jupiter mặc định dùng vòng đời `PER_METHOD`: tạo một instance mới của lớp kiểm thử cho mỗi phương thức test. Vì vậy, field instance thường được tách biệt giữa các ca kiểm thử.

```java
class CartTest {
    private List<String> cartItems;

    @BeforeEach
    void setUp() {
        cartItems = new ArrayList<>();
    }

    @Test
    void startsWithAnEmptyCart() {
        assertTrue(cartItems.isEmpty());
    }

    @Test
    void addsAnItemToTheCart() {
        cartItems.add("SKU-1");

        assertEquals(1, cartItems.size());
    }
}
```

Với mặc định `PER_METHOD`, mỗi test có instance riêng; `@BeforeEach` chạy trước từng phương thức để tạo dữ liệu mới. Đây là mẫu phù hợp cho fixture cần thay đổi trong mỗi ca.

Tuy nhiên, vòng đời `PER_METHOD` không tự cô lập mọi thứ. Biến `static`, singleton, cơ sở dữ liệu, file và các tài nguyên bên ngoài vẫn có thể được chia sẻ giữa các test instance.

### Cẩn thận với `PER_CLASS`

Khi dùng `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, JUnit tái sử dụng một instance cho tất cả phương thức test trong lớp. Các field instance vì thế cũng được chia sẻ:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedCartTest {
    private final List<String> cartItems = new ArrayList<>();

    @Test
    void addsFirstItem() {
        cartItems.add("SKU-1");
    }

    @Test
    void expectsAnEmptyCart() {
        assertTrue(cartItems.isEmpty());
    }
}
```

Hai phương thức có thể ảnh hưởng lẫn nhau. Nếu thật sự cần `PER_CLASS`, hãy đặt lại trạng thái thay đổi trong `@BeforeEach` hoặc tạo fixture riêng cho từng test. Đừng dựa vào thứ tự phương thức để làm sạch dữ liệu.

## 4. Tạo dữ liệu mới cho từng ca kiểm thử

Nguyên tắc dễ áp dụng nhất là **mỗi test tự sở hữu dữ liệu có thể thay đổi của nó**. Có thể dùng constructor, factory hoặc builder để tạo đối tượng mới.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CartServiceTest {
    private Cart cart;
    private CartService service;

    @BeforeEach
    void setUp() {
        cart = new Cart(new ArrayList<>());
        service = new CartService();
    }

    @Test
    void addsAnItem() {
        service.add(cart, "SKU-1");

        assertEquals(List.of("SKU-1"), cart.items());
    }

    @Test
    void doesNotAddAnItemWhenTheCartIsNotEligible() {
        cart = new Cart(new ArrayList<>(List.of("BLOCKED")));

        service.add(cart, "SKU-1");

        assertEquals(List.of("BLOCKED"), cart.items());
    }
}
```

Mỗi test có giỏ hàng riêng. Nếu test cần một trạng thái ban đầu khác, hãy tạo trạng thái đó ngay trong test hoặc dùng factory nhận tham số. Điều này giúp người đọc thấy dữ liệu nào là tiền điều kiện của hành vi đang kiểm tra.

### Dùng factory thay vì chia sẻ một fixture mutable

Factory có thể giảm mã chuẩn bị lặp lại nhưng vẫn trả về đối tượng mới:

```java
private Order newUnpaidOrder() {
    return new Order(
        "ORDER-TEST",
        new ArrayList<>(List.of(new OrderLine("SKU-1", 2)))
    );
}

@Test
void confirmsAnUnpaidOrder() {
    Order order = newUnpaidOrder();
    order.confirm();

    assertEquals(OrderStatus.CONFIRMED, order.status());
}
```

Nếu `newUnpaidOrder()` được gọi nhiều lần, mỗi lần cần tạo một `Order` và collection mới. Không trả về cùng một đối tượng tĩnh đã được các test trước sửa đổi.

### Chia sẻ dữ liệu bất biến khi phù hợp

Không phải dữ liệu dùng chung nào cũng nguy hiểm. Hằng số bất biến có thể được chia sẻ an toàn nếu các đối tượng bên trong thật sự không thể thay đổi:

```java
private static final List<String> DEFAULT_ROLES =
    List.of("READER", "EDITOR");
```

`List.of` tạo danh sách không thể sửa đổi. Nếu test cần một danh sách mutable, hãy tạo bản sao mới:

```java
List<String> rolesForThisTest = new ArrayList<>(DEFAULT_ROLES);
```

Lưu ý rằng một collection không thể sửa đổi chưa chắc làm các phần tử bên trong bất biến. Nếu danh sách chứa các đối tượng mutable, nhiều test vẫn có thể thay đổi cùng một phần tử. Hãy chia sẻ value object bất biến hoặc tạo bản sao sâu phù hợp với cấu trúc dữ liệu.

## 5. Dùng `@BeforeEach` và `@AfterEach` đúng mục đích

`@BeforeEach` chuẩn bị trạng thái mới trước mỗi test; `@AfterEach` dọn dẹp tài nguyên mà test đã tạo. Có thể dùng chúng để tạo thư mục, mở tài nguyên hoặc khôi phục trạng thái toàn cục.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ExportServiceTest {
    private Path outputDirectory;

    @BeforeEach
    void createOutputDirectory() throws Exception {
        outputDirectory = Files.createTempDirectory("export-test-");
    }

    @AfterEach
    void removeOutputDirectory() throws Exception {
        if (outputDirectory != null) {
            try (var paths = Files.walk(outputDirectory)) {
                for (Path path : paths.sorted(java.util.Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }

    @Test
    void writesAnExportFile() throws Exception {
        Path file = outputDirectory.resolve("report.csv");
        Files.writeString(file, "id,name\n1,Ada\n");

        assertTrue(Files.exists(file));
    }
}
```

Ví dụ minh họa việc tạo và xóa thư mục riêng cho mỗi test. Trong JUnit Jupiter, `@TempDir` thường là lựa chọn ngắn gọn hơn cho thư mục tạm và tự quản lý vòng đời:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportServiceTempDirTest {
    @Test
    void writesAnExportFile(@TempDir Path directory) throws Exception {
        Path file = directory.resolve("report.csv");
        Files.writeString(file, "id,name\n1,Ada\n");

        assertTrue(Files.exists(file));
    }
}
```

Ưu tiên cơ chế quản lý tài nguyên của framework khi có sẵn. Nếu phải tự dọn dẹp, bảo đảm cleanup chạy cả khi assertion hoặc thao tác chuẩn bị thất bại; dùng `try/finally` hoặc extension phù hợp cho tài nguyên cần đóng chắc chắn.

## 6. Cô lập dữ liệu trong cơ sở dữ liệu và dịch vụ bên ngoài

Field instance mới không tạo ra cơ sở dữ liệu mới. Nếu nhiều test dùng chung database hoặc cùng một tài khoản thử nghiệm, một test có thể để lại bản ghi khiến test khác thất bại.

Một số cách cô lập thường dùng:

- **Dữ liệu định danh riêng:** Mỗi test tạo ID hoặc khóa duy nhất để không ghi đè bản ghi của test khác.
- **Schema hoặc database riêng:** Tạo vùng dữ liệu riêng cho một test, một lớp hoặc một worker kiểm thử.
- **Transaction rollback:** Chạy test trong transaction và rollback sau test khi framework và thao tác được kiểm tra hỗ trợ cơ chế đó.
- **Làm sạch có kiểm soát:** Xóa dữ liệu test trước hoặc sau mỗi ca theo khóa riêng, tránh xóa nhầm dữ liệu của test khác.
- **Fake hoặc stub:** Với kiểm thử đơn vị, thay dịch vụ ngoài phạm vi bằng test double; dành kiểm thử tích hợp riêng cho kết nối thật.

Ví dụ, dùng ID duy nhất giúp hai test không tranh chấp cùng một mã đơn hàng:

```java
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderRepositoryTest {
    @Test
    void savesAnOrderWithItsOwnIdentifier() {
        String orderId = "test-" + UUID.randomUUID();
        Order order = new Order(orderId, /* dữ liệu riêng của test */);

        repository.save(order);

        assertTrue(repository.findById(orderId).isPresent());
    }
}
```

Transaction rollback hữu ích nhưng không phải giải pháp cho mọi tác động. Gửi message ra broker, gọi dịch vụ từ xa, ghi file ngoài transaction hoặc chạy tác vụ ở thread khác có thể không được rollback cùng database. Với các tác động đó, cần fake/stub, namespace tài nguyên riêng hoặc cơ chế dọn dẹp riêng.

Không nên dùng một tài khoản hoặc bản ghi chung mà mỗi test thay đổi mật khẩu, trạng thái hoặc số dư. Nếu bắt buộc phải dùng tài nguyên chung do giới hạn môi trường, hãy xác định rõ quyền sở hữu, khôi phục trạng thái và tránh chạy song song các test đang tranh chấp tài nguyên đó.

## 7. Tránh trạng thái toàn cục và phụ thuộc môi trường

Một số trạng thái không nằm trong fixture nhưng vẫn ảnh hưởng kết quả kiểm thử:

| Trạng thái | Rủi ro | Cách kiểm soát |
|---|---|---|
| `System.setProperty` | Test khác đọc thấy giá trị đã đổi | Lưu giá trị cũ, khôi phục trong `finally`; dùng khóa tài nguyên nếu test chạy song song. |
| Default locale/timezone | Định dạng ngày, số thay đổi theo máy hoặc test trước | Truyền `Locale`/`ZoneId` tường minh; nếu thay đổi mặc định thì khôi phục sau test. |
| Đồng hồ hệ thống | Test phụ thuộc thời điểm thực và có thể qua nửa đêm hoặc hết hạn | Tiêm `Clock` và dùng `Clock.fixed` trong test. |
| Random | Kết quả khác nhau giữa các lần chạy | Truyền seed cố định hoặc nguồn random có thể kiểm soát. |
| Cache/static singleton | Dữ liệu cũ còn tồn tại giữa các test | Cô lập instance, cung cấp cơ chế reset hoặc chạy kiểm thử qua ranh giới phù hợp. |
| Biến môi trường | Khó thay đổi và có thể khác giữa máy phát triển/CI | Đọc cấu hình qua abstraction có thể truyền vào; không dựa vào môi trường ngầm nếu không cần. |
| Cổng mạng hoặc file cố định | Hai test ghi cùng tài nguyên | Dùng cổng động, thư mục riêng và tên tài nguyên duy nhất. |

Ví dụ, thay vì gọi `LocalDate.now()` trực tiếp trong quy tắc hết hạn, có thể truyền `Clock`:

```java
import java.time.Clock;
import java.time.LocalDate;

final class ExpirationPolicy {
    private final Clock clock;

    ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(LocalDate expiryDate) {
        return expiryDate.isBefore(LocalDate.now(clock));
    }
}
```

Trong test, dùng thời điểm cố định để kết quả không phụ thuộc ngày chạy:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    @Test
    void marksYesterdayAsExpired() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-04-10T10:00:00Z"),
            ZoneOffset.UTC
        );
        var policy = new ExpirationPolicy(clock);

        assertTrue(policy.isExpired(LocalDate.of(2026, 4, 9)));
    }
}
```

Đồng hồ cố định loại bỏ phụ thuộc vào thời gian thực. Có thể viết thêm test cho ngày hiện tại và ngày tương lai để xác nhận ranh giới theo đúng quy tắc nghiệp vụ.

## 8. Chạy song song và tài nguyên dùng chung

Chạy test song song có thể giảm thời gian suite, nhưng làm lộ rõ tranh chấp nếu nhiều test cùng sửa một tài nguyên. Một test có thể xóa bản ghi khi test khác đang đọc; hai test có thể ghi cùng file hoặc thay đổi cùng system property.

Ưu tiên theo thứ tự:

1. Tạo dữ liệu và tài nguyên riêng cho từng test.
2. Dùng tài nguyên bất biến hoặc chỉ đọc khi có thể.
3. Nếu một tài nguyên thật sự phải dùng chung, đồng bộ hóa quyền truy cập hoặc dùng cơ chế khóa tài nguyên của JUnit Jupiter như `@ResourceLock`.
4. Chỉ tuần tự hóa các test liên quan khi không thể cô lập tài nguyên; ghi rõ lý do và phạm vi khóa.

`@ResourceLock` có thể giúp phối hợp những test cùng khai báo sử dụng một tài nguyên chung, chẳng hạn system properties. Mọi test truy cập tài nguyên đó cần tuân theo cùng quy ước khóa. Khóa không thay thế việc dọn dẹp và không tự bảo vệ các tiến trình kiểm thử khác bên ngoài phạm vi JUnit đang chạy.

Đừng bật chạy tuần tự toàn bộ suite chỉ để che một test phụ thuộc thứ tự. Cách đó có thể giảm triệu chứng nhưng làm thời gian chạy dài và giữ nguyên lỗi thiết kế fixture.

## 9. Phát hiện kiểm thử phụ thuộc thứ tự

Một test có thể đạt khi chạy riêng nhưng thất bại khi chạy cùng suite. Để tìm nguyên nhân:

1. Chạy riêng test đang thất bại.
2. Chạy cả lớp nhiều lần và quan sát liệu kết quả có thay đổi không.
3. Chạy suite theo thứ tự khác hoặc bật chế độ thứ tự ngẫu nhiên nếu công cụ build và cấu hình dự án hỗ trợ.
4. Chạy các test có khả năng chia sẻ cùng fixture, database, cache hoặc system property trước/sau test lỗi.
5. Kiểm tra biến `static`, singleton, `PER_CLASS`, dữ liệu test được tạo trong `@BeforeAll` và cleanup trong `@AfterEach`.
6. Chạy các test liên quan song song để phát hiện tranh chấp tài nguyên nếu dự án hỗ trợ parallel execution.

Khi đã tìm ra phụ thuộc, hãy sửa quyền sở hữu dữ liệu hoặc vòng đời tài nguyên. Không nên chỉ thêm `@TestMethodOrder` hoặc đánh số test để ép một thứ tự cố định. Thứ tự chỉ nên được kiểm tra khi chính thứ tự là hành vi sản phẩm, không phải khi test cần một test khác chuẩn bị dữ liệu.

## 10. Những mẫu thiết kế kiểm thử nên ưu tiên

| Mẫu | Cách áp dụng | Lợi ích |
|---|---|---|
| Arrange riêng trong từng test | Tạo đối tượng và dữ liệu mới trong test hoặc `@BeforeEach` | Mỗi test có trạng thái đầu vào rõ ràng. |
| Factory trả về instance mới | `newOrder()`, `newCustomer()` tạo đối tượng mới mỗi lần | Giảm lặp mà không chia sẻ trạng thái mutable. |
| Fixture bất biến | Dùng record/value object và collection không thể sửa đổi | Có thể chia sẻ dữ liệu chuẩn an toàn hơn. |
| Test double | Dùng stub, fake hoặc mock cho phụ thuộc ngoài phạm vi | Kiểm soát phản hồi và tránh gọi dịch vụ thật trong unit test. |
| Tài nguyên tạm | Dùng `@TempDir`, cổng động, ID duy nhất | Tránh xung đột file, mạng và dữ liệu. |
| Cleanup có bảo đảm | `@AfterEach`, `try/finally` hoặc JUnit extension | Trả tài nguyên về trạng thái xác định sau test. |
| Clock và random có thể tiêm | Truyền `Clock` hoặc seed/nguồn random | Kết quả lặp lại được và dễ kiểm tra biên. |

## 11. Checklist trước khi hoàn tất một test

- [ ] Test tự tạo dữ liệu mutable mà nó cần.
- [ ] Không sửa một fixture tĩnh hoặc fixture dùng chung mà test khác có thể đọc.
- [ ] Nếu chia sẻ hằng số, đối tượng và phần tử bên trong thực sự bất biến hoặc được sao chép phù hợp.
- [ ] Test không dựa vào dữ liệu do một test khác tạo ra.
- [ ] Tài nguyên bên ngoài có ID, schema, file hoặc namespace riêng khi cần.
- [ ] Cleanup được thực hiện kể cả khi test thất bại.
- [ ] Thời gian, random, locale và cấu hình môi trường được kiểm soát khi ảnh hưởng kết quả.
- [ ] Test có thể chạy riêng, chạy trong suite và chạy theo thứ tự khác mà vẫn cho kết quả nhất quán.
- [ ] Nếu phải khóa tài nguyên dùng chung, mọi test truy cập tài nguyên đó đều tuân thủ cùng cơ chế.

## 12. Bài tập thực hành

Một lớp `ShoppingCartTest` có hai ca: một ca thêm sản phẩm vào giỏ, ca còn lại xác nhận giỏ mới rỗng. Hiện cả hai đang dùng một danh sách `static final`.

Hãy thực hiện:

1. Chạy hai test riêng và chạy cả lớp để quan sát sự khác biệt khi danh sách được giữ lại giữa các ca.
2. Chuyển fixture mutable thành field được khởi tạo mới trong `@BeforeEach`.
3. Viết một factory `newCartWithItems(...)` trả về giỏ hàng mới cho từng lần gọi.
4. Tạo một hằng số bất biến chứa các SKU mặc định và tạo bản sao mutable khi test cần thay đổi danh sách.
5. Bổ sung một test lưu đơn hàng vào database dùng chung; chọn cách cô lập bằng ID duy nhất, transaction rollback hoặc schema riêng và giải thích giới hạn của cách chọn.
6. Nếu test thay đổi system property hoặc clock, bảo đảm trạng thái được kiểm soát và khôi phục sau mỗi ca.
7. Chạy suite theo thứ tự khác hoặc song song nếu môi trường hỗ trợ. Xác nhận từng test vẫn độc lập.

Khi hoàn thành, hãy giải thích dữ liệu nào được chia sẻ an toàn, dữ liệu nào phải tạo mới và vì sao kết quả kiểm thử không còn phụ thuộc vào thứ tự chạy.

## Kết luận

Tránh trạng thái mutable dùng chung bằng cách để mỗi test sở hữu dữ liệu và tài nguyên của nó, tạo fixture mới trong `@BeforeEach` hoặc factory, chia sẻ dữ liệu bất biến và kiểm soát các phụ thuộc bên ngoài như database, file, clock và system properties. Một test độc lập phải tự chuẩn bị trạng thái, kiểm tra hành vi và dọn dẹp phần tài nguyên nó sở hữu. Khi không còn phụ thuộc thứ tự chạy, bộ kiểm thử TDD trở nên ổn định, có thể chạy riêng hoặc song song và cung cấp phản hồi đáng tin cậy cho Red–Green–Refactor.
