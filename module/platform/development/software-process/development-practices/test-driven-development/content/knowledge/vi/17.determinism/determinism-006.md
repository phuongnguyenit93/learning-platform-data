# Tách trạng thái toàn cục và dữ liệu dùng chung có thể thay đổi

Một kiểm thử TDD đáng tin cậy cần cho cùng kết quả khi chạy riêng, chạy cùng các test khác hoặc chạy lại theo thứ tự khác. Điều đó khó đạt được nếu hành vi của mã phụ thuộc vào trạng thái toàn cục hoặc dữ liệu có thể thay đổi được nhiều thành phần cùng truy cập. Một test có thể làm thay đổi dữ liệu mà test kế tiếp vô tình sử dụng; kết quả là bộ kiểm thử lúc xanh, lúc đỏ dù mã sản xuất không đổi.

Trạng thái toàn cục thường xuất hiện dưới dạng biến static, singleton, cache dùng chung, cấu hình hệ thống hoặc truy cập trực tiếp vào đồng hồ và bộ sinh số ngẫu nhiên. Dữ liệu dùng chung có thể thay đổi lại xuất hiện trong fixture dùng chung, collection được chia sẻ, cơ sở dữ liệu kiểm thử hoặc đối tượng được nhiều dịch vụ giữ tham chiếu. Hai vấn đề này thường đi cùng nhau: trạng thái được chia sẻ rộng khiến thay đổi ở một nơi ảnh hưởng đến nơi khác mà không thể hiện rõ qua tham số hay hợp đồng.

Bài này hướng dẫn nhận diện trạng thái ẩn, tách dữ liệu có thể thay đổi khỏi phạm vi toàn cục, đưa phụ thuộc vào qua constructor hoặc tham số, cô lập dữ liệu trong từng test và xác minh tính xác định khi chạy song song. Mục tiêu là làm cho dữ liệu và tác động của một hành vi trở nên rõ ràng để TDD có thể cung cấp phản hồi ổn định.

## 1. Phân biệt trạng thái toàn cục và dữ liệu dùng chung

**Trạng thái toàn cục (global state)** là dữ liệu có thể được truy cập từ nhiều nơi mà không cần truyền rõ ràng qua tham số hoặc đối tượng sở hữu. Ví dụ thường gặp:

- Biến static có thể thay đổi.
- Singleton chứa dữ liệu đang hoạt động.
- Registry hoặc service locator toàn ứng dụng.
- Cache tĩnh có thao tác thêm, sửa, xóa.
- System properties hoặc environment variables được đọc trực tiếp.
- Đồng hồ hệ thống, timezone hoặc locale mặc định.
- Bộ sinh số ngẫu nhiên được chia sẻ.

**Dữ liệu dùng chung có thể thay đổi (shared mutable data)** là một đối tượng hoặc nguồn dữ liệu có nhiều bên cùng giữ quyền đọc/ghi. Nó có thể là biến toàn cục, nhưng cũng có thể chỉ là một collection được truyền vào nhiều lớp, một fixture dùng chung trong test hoặc một bản ghi cơ sở dữ liệu mà nhiều test cùng sửa.

Hai khái niệm có liên quan nhưng không hoàn toàn giống nhau:

| Trường hợp | Toàn cục? | Dùng chung? | Rủi ro chính |
|---|---|---|---|
| Hằng số static bất biến | Có phạm vi truy cập rộng | Có thể được đọc chung | Thường thấp nếu thực sự bất biến |
| Map static có thể sửa | Có | Có | Test hoặc thành phần khác thay đổi dữ liệu |
| Object được truyền cho hai service | Không nhất thiết | Có | Hai bên thay đổi trạng thái của nhau |
| Fixture mới tạo trong mỗi test | Không | Không | Thường dễ kiểm soát |
| Cơ sở dữ liệu kiểm thử dùng chung | Có phạm vi hạ tầng | Có | Test ghi đè hoặc đọc dữ liệu của nhau |
| Clock hệ thống được gọi trực tiếp | Phụ thuộc môi trường toàn cục | Không nhất thiết là object chia sẻ | Kết quả phụ thuộc thời điểm chạy |

Không phải mọi dữ liệu dùng chung đều xấu. Cấu hình bất biến, bảng mã cố định hoặc đối tượng giá trị không thể sửa có thể được chia sẻ an toàn. Vấn đề nằm ở việc nhiều bên cùng thay đổi một trạng thái mà không có quyền sở hữu và quy tắc đồng bộ rõ ràng.

## 2. Vì sao trạng thái ẩn làm test mất tính xác định?

Một test có thể chỉ nhìn thấy một lời gọi phương thức nhưng kết quả lại phụ thuộc vào dữ liệu được thay đổi trước đó ở nơi khác.

Ví dụ, một registry khuyến mãi dùng biến static:

~~~java
public final class PromotionRegistry {

    public static final Map<String, Integer> DISCOUNTS =
        new HashMap<>();

    private PromotionRegistry() {
    }
}
~~~

Test thứ nhất thêm mã giảm giá vào registry:

~~~java
@Test
void registersPromotion() {
    PromotionRegistry.DISCOUNTS.put("SAVE10", 10);

    assertEquals(
        10,
        PromotionRegistry.DISCOUNTS.get("SAVE10")
    );
}
~~~

Test thứ hai giả định registry đang rỗng:

~~~java
@Test
void unknownPromotionIsNotAvailable() {
    assertFalse(
        PromotionRegistry.DISCOUNTS.containsKey("SAVE10")
    );
}
~~~

Nếu test thứ nhất chạy trước, test thứ hai thất bại. Nếu chạy riêng, test thứ hai có thể đạt. Thứ tự thực thi đã trở thành một đầu vào ẩn của test.

Các dấu hiệu thường gặp:

- Test chỉ đạt khi chạy một mình hoặc chỉ khi chạy cả suite.
- Chạy lại nhiều lần cho kết quả khác nhau.
- Thay đổi thứ tự test làm xuất hiện lỗi.
- Test song song thất bại nhưng chạy tuần tự lại đạt.
- Một test phải gọi hàm reset hoặc xóa cache của lớp khác.
- Test phụ thuộc vào giờ hệ thống, timezone, locale hoặc dữ liệu môi trường.
- Một test tạo dữ liệu nhưng không dọn dẹp sau khi chạy.

Đây là các biểu hiện của test pollution: một test làm thay đổi môi trường mà test khác sử dụng. Cách xử lý bền vững là làm rõ quyền sở hữu và phạm vi sống của trạng thái, thay vì chỉ điều chỉnh thứ tự chạy.

## 3. Bắt đầu bằng cách xác định ai sở hữu dữ liệu

Trước khi refactor, hãy lập danh sách dữ liệu có thể thay đổi và trả lời:

1. Thành phần nào tạo dữ liệu?
2. Thành phần nào được phép thay đổi dữ liệu?
3. Ai cần đọc dữ liệu đó?
4. Dữ liệu tồn tại trong bao lâu: một lời gọi, một use case, một request, một phiên làm việc hay toàn ứng dụng?
5. Khi test kết thúc, trạng thái nào cần được khôi phục hoặc loại bỏ?
6. Có nhiều test hoặc request cùng thay đổi dữ liệu đó không?
7. Việc chia sẻ có phải là yêu cầu nghiệp vụ hay chỉ là tiện lợi trong cách cài đặt?

Một quy tắc hữu ích là đặt dữ liệu có thể thay đổi trong phạm vi nhỏ nhất đáp ứng nhu cầu. Dữ liệu của một test nên thuộc về test đó. Trạng thái của một request nên thuộc về request. Trạng thái của một đơn hàng nên thuộc về aggregate hoặc repository có trách nhiệm lưu nó. Chỉ dùng phạm vi toàn ứng dụng khi dữ liệu thực sự đại diện cho tài nguyên chung và có quy tắc truy cập rõ ràng.

Không nên chuyển mọi biến thành tham số hoặc tạo interface cho mọi lớp. Hãy làm lộ những phụ thuộc có thể thay đổi hành vi, thời gian, dữ liệu hoặc tác động bên ngoài.

## 4. Chia sẻ dữ liệu bất biến, cô lập dữ liệu có thể thay đổi

Nếu nhiều thành phần chỉ cần đọc cùng một tập dữ liệu, hãy cân nhắc chia sẻ một biểu diễn bất biến. Ví dụ, danh sách mã tiền tệ hoặc bảng cấu hình đã được xác thực có thể được tạo một lần rồi cung cấp dưới dạng bản sao không thể sửa.

Java hỗ trợ một số lựa chọn:

~~~java
List<String> supportedRegions =
    List.of("NORTH", "CENTRAL", "SOUTH");
~~~

Với map:

~~~java
Map<String, Integer> defaultDiscounts =
    Map.of(
        "SAVE5", 5,
        "SAVE10", 10
    );
~~~

Nếu cần tạo một snapshot từ map có thể thay đổi:

~~~java
Map<String, Integer> snapshot =
    Map.copyOf(source);
~~~

Bản sao bất biến giúp bên nhận không thể sửa cấu trúc thông qua tham chiếu đó. Tuy nhiên, cần lưu ý rằng đây là bản sao nông (shallow copy): nếu giá trị bên trong vẫn là object có thể thay đổi, object đó vẫn có thể bị sửa qua một tham chiếu khác. Hãy dùng kiểu giá trị bất biến hoặc tạo bản sao sâu khi hợp đồng yêu cầu.

Không nên chia sẻ một mutable HashMap rồi chỉ hy vọng các bên sẽ không sửa nó. Nếu dữ liệu cần thay đổi theo thời gian, hãy đưa việc thay đổi qua một thành phần sở hữu có API rõ ràng.

## 5. Thay biến static có thể thay đổi bằng dependency injection

Một cách tách trạng thái toàn cục là đưa nguồn dữ liệu vào đối tượng qua constructor. Thành phần sử dụng không tự tìm một registry toàn cục mà nhận một interface thể hiện điều nó cần.

Ví dụ, thay vì đọc PromotionRegistry.DISCOUNTS trực tiếp, định nghĩa cổng truy vấn khuyến mãi:

~~~java
import java.util.Optional;

public interface PromotionCatalog {
    Optional<Promotion> findByCode(String code);
}

public record Promotion(String code, int percentOff) {
}
~~~

Dịch vụ checkout nhận catalog qua constructor:

~~~java
import java.math.BigDecimal;
import java.util.Optional;

public final class CheckoutService {

    private final PromotionCatalog promotions;

    public CheckoutService(PromotionCatalog promotions) {
        this.promotions = promotions;
    }

    public BigDecimal total(
        BigDecimal subtotal,
        String promotionCode
    ) {
        if (promotionCode == null || promotionCode.isBlank()) {
            return subtotal;
        }

        Optional<Promotion> promotion =
            promotions.findByCode(promotionCode);

        if (promotion.isEmpty()) {
            return subtotal;
        }

        int percentOff = promotion.get().percentOff();
        BigDecimal multiplier =
            BigDecimal.valueOf(100 - percentOff);

        return subtotal
            .multiply(multiplier)
            .divide(BigDecimal.valueOf(100));
    }
}
~~~

Implementation production có thể đọc catalog từ cơ sở dữ liệu hoặc một nguồn cấu hình. Unit test có thể dùng fake trong bộ nhớ. Dịch vụ không cần biết dữ liệu đến từ đâu và không phụ thuộc một registry tĩnh.

Ví dụ fake nhỏ:

~~~java
import java.util.Map;
import java.util.Optional;

final class InMemoryPromotionCatalog implements PromotionCatalog {

    private final Map<String, Promotion> promotions;

    InMemoryPromotionCatalog(Map<String, Promotion> promotions) {
        this.promotions = Map.copyOf(promotions);
    }

    @Override
    public Optional<Promotion> findByCode(String code) {
        return Optional.ofNullable(promotions.get(code));
    }
}
~~~

Fake giữ snapshot bất biến của dữ liệu ban đầu. Mỗi test có thể tạo catalog riêng mà không ảnh hưởng test khác.

## 6. Tạo dữ liệu riêng cho từng test

Một nguyên tắc quan trọng của unit test là mỗi test tự tạo trạng thái mà nó cần. Không dựa vào test khác để khởi tạo dữ liệu.

~~~java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutServiceTest {

    @Test
    void appliesPromotionFromItsOwnCatalog() {
        PromotionCatalog catalog =
            new InMemoryPromotionCatalog(
                Map.of("SAVE10", new Promotion("SAVE10", 10))
            );

        CheckoutService service = new CheckoutService(catalog);

        BigDecimal actual = service.total(
            new BigDecimal("100.00"),
            "SAVE10"
        );

        assertEquals(
            0,
            actual.compareTo(new BigDecimal("90.00"))
        );
    }

    @Test
    void returnsSubtotalWhenPromotionDoesNotExist() {
        PromotionCatalog catalog =
            new InMemoryPromotionCatalog(Map.of());

        CheckoutService service = new CheckoutService(catalog);

        BigDecimal actual = service.total(
            new BigDecimal("100.00"),
            "UNKNOWN"
        );

        assertEquals(
            0,
            actual.compareTo(new BigDecimal("100.00"))
        );
    }
}
~~~

Mỗi test tạo catalog và dịch vụ mới. Không có trạng thái khuyến mãi được giữ lại sau khi test kết thúc. Nếu test chạy song song, chúng vẫn sử dụng dữ liệu riêng.

JUnit tạo instance test mới cho mỗi phương thức theo lifecycle mặc định là PER_METHOD. Dù vậy, biến static, singleton hoặc nguồn dữ liệu bên ngoài vẫn có thể được chia sẻ. Lifecycle mặc định không tự động cô lập mọi trạng thái của ứng dụng.

## 7. Đưa thời gian vào như một phụ thuộc có thể kiểm soát

Gọi trực tiếp Instant.now(), LocalDate.now() hoặc System.currentTimeMillis() khiến kết quả phụ thuộc thời điểm chạy. Test cho khuyến mãi hết hạn, hạn thanh toán hoặc thời gian khóa tài khoản có thể thay đổi theo đồng hồ thật.

Thay vì đọc giờ hệ thống trong logic nghiệp vụ, hãy nhận java.time.Clock:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class PromotionExpiryPolicy {

    private final Clock clock;

    public PromotionExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isActive(Instant expiresAt) {
        return clock.instant().isBefore(expiresAt);
    }
}
~~~

Test dùng đồng hồ cố định:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void promotionIsInactiveAtItsExpiryInstant() {
    Instant expiry = Instant.parse("2026-12-31T00:00:00Z");
    Clock fixedClock = Clock.fixed(
        expiry,
        ZoneOffset.UTC
    );

    PromotionExpiryPolicy policy =
        new PromotionExpiryPolicy(fixedClock);

    assertFalse(policy.isActive(expiry));
}
~~~

Test không còn phụ thuộc ngày giờ máy đang chạy. Có thể tạo Clock.fixed cho một thời điểm cụ thể hoặc Clock.offset để kiểm tra thời gian tiến lên có kiểm soát. Cũng cần xác định rõ quy tắc biên: hết hạn tại đúng thời điểm hay chỉ sau thời điểm đó.

Timezone và locale mặc định cũng là trạng thái môi trường. Nếu nghiệp vụ cần timezone hoặc locale cụ thể, truyền chúng rõ ràng thay vì dựa vào cấu hình máy chạy CI.

## 8. Kiểm soát số ngẫu nhiên và định danh sinh tự động

Số ngẫu nhiên, UUID hoặc mã giao dịch có thể làm test khó tái lập nếu test không kiểm soát nguồn sinh. Có thể đưa một Supplier hoặc generator vào đối tượng:

~~~java
import java.util.UUID;
import java.util.function.Supplier;

public final class ReferenceGenerator {

    private final Supplier<UUID> uuidSupplier;

    public ReferenceGenerator(Supplier<UUID> uuidSupplier) {
        this.uuidSupplier = uuidSupplier;
    }

    public String nextReference() {
        return uuidSupplier.get().toString();
    }
}
~~~

Test cung cấp giá trị cố định:

~~~java
@Test
void usesProvidedReference() {
    UUID expectedId =
        UUID.fromString("123e4567-e89b-12d3-a456-426614174000");

    ReferenceGenerator generator =
        new ReferenceGenerator(() -> expectedId);

    assertEquals(expectedId.toString(), generator.nextReference());
}
~~~

Với thuật toán cần số ngẫu nhiên, có thể truyền RandomGenerator hoặc một abstraction tương tự. Seed cố định giúp tái lập chuỗi số, nhưng mỗi test vẫn nên tạo generator riêng. Nếu nhiều test dùng chung một generator, số lần gọi ở test trước sẽ làm thay đổi chuỗi giá trị của test sau.

Không nên bỏ qua kiểm thử tính ngẫu nhiên chỉ vì dùng seed cố định. Unit test xác minh cách mã xử lý một chuỗi đầu vào đã biết; kiểm thử chất lượng phân phối hoặc tính an toàn mật mã cần cách đánh giá chuyên biệt.

## 9. Tránh fixture mutable được chia sẻ giữa các test

Một fixture dùng chung có thể làm test phụ thuộc vào nhau:

~~~java
class SharedFixtureTest {

    private static final List<String> ITEMS =
        new ArrayList<>();

    @BeforeEach
    void addItem() {
        ITEMS.add("SKU-1");
    }

    @Test
    void hasOneItem() {
        assertEquals(1, ITEMS.size());
    }
}
~~~

Sau lần chạy đầu tiên, danh sách không trở về rỗng. Test sau có thể nhìn thấy nhiều phần tử hơn dự kiến. Cách sửa tốt hơn là tạo fixture mới cho mỗi test:

~~~java
class IsolatedFixtureTest {

    private List<String> items;

    @BeforeEach
    void setUp() {
        items = new ArrayList<>();
        items.add("SKU-1");
    }

    @Test
    void hasOneItem() {
        assertEquals(1, items.size());
    }
}
~~~

Nếu fixture lớn, hãy dùng factory tạo một object graph mới cho mỗi test. Factory nên nhận các giá trị quan trọng làm tham số và có tên thể hiện bối cảnh, chẳng hạn anOrderWithTwoLines(). Tránh factory trả về một singleton mutable dùng lại giữa các test.

Có thể chia sẻ builder hoặc dữ liệu mẫu bất biến. Chia sẻ cách tạo dữ liệu thường an toàn hơn chia sẻ chính đối tượng có thể thay đổi.

## 10. Đừng dùng reset toàn cục làm giải pháp mặc định

Một cách chữa nhanh cho trạng thái static là xóa dữ liệu trong @BeforeEach hoặc @AfterEach:

~~~java
@BeforeEach
void resetRegistry() {
    PromotionRegistry.DISCOUNTS.clear();
}
~~~

Cách này có thể hữu ích như biện pháp chuyển tiếp khi chưa thể refactor mã cũ. Nhưng nó có giới hạn:

- Test vẫn phụ thuộc vào registry toàn cục.
- Một test chạy song song có thể sửa registry trong lúc test khác đang reset.
- Nếu test thất bại trước cleanup, trạng thái có thể còn sót lại.
- Test phải biết chi tiết nội bộ của lớp khác để dọn dữ liệu.
- Một nguồn trạng thái mới có thể được thêm vào mà không có reset tương ứng.

Nếu chưa thể loại bỏ global state, hãy tạo một điểm reset rõ ràng chỉ dành cho test, đảm bảo cleanup bằng finally hoặc lifecycle hook, và tắt chạy song song cho nhóm test dùng chung tài nguyên khi cần. Đây là biện pháp giảm rủi ro, không thay thế việc xác định lại quyền sở hữu trạng thái.

Không gọi reset toàn cục giữa lúc test khác đang sử dụng cùng dữ liệu. Việc reset cần được bảo vệ bằng cùng một cơ chế đồng bộ hoặc một phạm vi chạy tuần tự được kiểm soát.

## 11. Dữ liệu cơ sở dữ liệu kiểm thử cũng cần được cô lập

Một cơ sở dữ liệu kiểm thử dùng chung là dạng shared mutable state. Test A có thể tạo đơn hàng với mã cố định; test B cũng dùng mã đó và gặp xung đột hoặc đọc nhầm bản ghi.

Một số chiến lược cô lập:

- Tạo dữ liệu riêng với định danh duy nhất cho mỗi test.
- Dùng transaction rollback khi toàn bộ thao tác có thể nằm trong cùng transaction kiểm thử.
- Tạo schema hoặc database riêng cho mỗi worker hoặc nhóm test.
- Xóa dữ liệu theo phạm vi rõ ràng trước/sau test nếu transaction rollback không phù hợp.
- Không dựa vào bản ghi do một test khác tạo.
- Cô lập hàng đợi, bucket hoặc thư mục file dùng chung theo test run.

Rollback không phải lúc nào cũng đủ. Nếu ứng dụng mở transaction riêng, phát thông điệp ra broker hoặc gọi dịch vụ ngoài, rollback transaction test có thể không hoàn tác các tác động đó. Cần dùng test container, fake adapter hoặc môi trường tích hợp riêng để kiểm soát ranh giới.

Với test song song, dùng một database chung không có cơ chế phân vùng dữ liệu sẽ dễ tạo lỗi cạnh tranh. Có thể dùng namespace theo test run hoặc tạo resource riêng để tránh hai test cùng thay đổi một bản ghi.

## 12. Chia sẻ cache và singleton có chủ đích

Cache và singleton có thể cần tồn tại lâu trong ứng dụng. Vấn đề không phải là cấm chúng, mà là xác định:

- Ai sở hữu vòng đời?
- Dữ liệu nào được phép thay đổi?
- Cache có thể bị xóa hoặc làm mới khi nào?
- Các thao tác đọc/ghi có an toàn khi đồng thời không?
- Test có thể thay implementation hoặc khởi tạo scope riêng không?

Thay vì gọi một singleton toàn cục trực tiếp từ mọi lớp, hãy tạo instance ở composition root rồi truyền nó đến các thành phần cần sử dụng. Phạm vi chia sẻ khi đó được quyết định ở nơi khởi tạo ứng dụng.

Một cache có thể được bọc sau interface:

~~~java
public interface CustomerCache {
    Optional<Customer> find(String customerId);
    void put(Customer customer);
}
~~~

Test có thể dùng cache trong bộ nhớ mới cho mỗi test. Production có thể dùng cache phân tán. Service phụ thuộc vào hợp đồng thay vì cách lưu trữ.

Thread-safe không đồng nghĩa với deterministic. ConcurrentHashMap có thể bảo vệ cấu trúc khỏi hỏng khi nhiều thread cùng truy cập, nhưng test vẫn có thể cho kết quả khác nhau nếu các thread thay đổi dữ liệu theo thứ tự không xác định. Cần kiểm soát dữ liệu và đồng bộ theo hợp đồng, không chỉ chọn collection thread-safe.

## 13. Chạy test song song mà không tạo phụ thuộc thứ tự

Chạy song song giúp giảm thời gian CI nhưng làm lộ trạng thái dùng chung. Trước khi bật parallel execution, hãy kiểm tra:

- Mỗi test tạo dữ liệu mutable riêng.
- Không có biến static mutable được nhiều test thay đổi.
- Các test dùng chung database có namespace hoặc transaction isolation phù hợp.
- Không có file tạm, cổng mạng hoặc tên queue cố định bị tranh chấp.
- Clock và random generator được cấp riêng theo test.
- Không có test phụ thuộc thứ tự hoặc dữ liệu do test khác tạo.

Nếu một tài nguyên buộc phải dùng chung, có thể đánh dấu test cần khóa tài nguyên. JUnit Jupiter cung cấp @ResourceLock để mô tả test truy cập chung một resource và cần phối hợp khi chạy song song. Dùng khóa ở đúng phạm vi, vì khóa quá rộng có thể làm mất lợi ích chạy song song.

Ví dụ:

~~~java
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock("legacy-promotion-registry")
class LegacyPromotionRegistryTest {
    // Các test truy cập registry toàn cục cũ.
}
~~~

Resource lock chỉ điều phối các test tuân thủ cùng tên khóa trong JUnit. Nó không tự khóa ứng dụng ngoài test runner hoặc tiến trình khác. Nếu có nhiều tiến trình dùng chung tài nguyên, cần cơ chế cô lập ở tầng hệ thống.

## 14. TDD để phát hiện và loại bỏ trạng thái ẩn

Có thể dùng TDD để xử lý dần một phụ thuộc toàn cục:

1. Viết test mô tả hành vi mong đợi với dữ liệu riêng.
2. Chạy test riêng và cả suite để quan sát khác biệt.
3. Nếu test phụ thuộc dữ liệu toàn cục, xác định nguồn trạng thái và các bên đang truy cập.
4. Tạo abstraction nhỏ thể hiện phụ thuộc, ví dụ PromotionCatalog hoặc Clock.
5. Đưa phụ thuộc vào qua constructor hoặc tham số.
6. Tạo fake riêng cho mỗi test.
7. Chạy lại test mục tiêu và suite để xác nhận không còn phụ thuộc thứ tự.
8. Refactor các bên gọi còn lại để loại bỏ đường truy cập global cũ.
9. Bổ sung integration test cho implementation thật của repository hoặc cache nếu cần.

~~~mermaid
flowchart TD
    A["Viết test với dữ liệu riêng"] --> B["Chạy riêng và chạy cả suite"]
    B --> C{"Kết quả có phụ thuộc thứ tự?"}
    C -- "Không" --> D["Giữ test độc lập"]
    C -- "Có" --> E["Tìm trạng thái global hoặc dữ liệu dùng chung"]
    E --> F["Đưa phụ thuộc vào qua interface/constructor"]
    F --> G["Tạo fake hoặc fixture riêng cho test"]
    G --> H["Chạy lại test và suite"]
    H --> I{"Kết quả ổn định?"}
    I -- "Có" --> J["Refactor các đường truy cập global còn lại"]
    I -- "Không" --> E
    J --> K["Kiểm tra tích hợp và chạy song song"]
~~~

Không cần thực hiện một đợt refactor lớn cho toàn hệ thống. Hãy thay một đường truy cập global tại một thời điểm, giữ test xanh và tiếp tục sang thành phần kế tiếp.

## 15. Kiểm tra tính xác định bằng nhiều cách chạy

Một test đạt một lần chưa đủ chứng minh nó độc lập. Có thể kiểm tra bằng một số cách:

- Chạy test riêng.
- Chạy toàn bộ lớp test.
- Chạy toàn bộ suite.
- Chạy suite theo thứ tự ngẫu nhiên nếu build tool hỗ trợ.
- Chạy lặp nhiều lần để phát hiện lỗi không ổn định.
- Chạy với parallel execution khi dự án có cấu hình đó.
- Chạy trong môi trường CI sạch thay vì dựa vào trạng thái máy phát triển.

Nếu một test chỉ đỏ khi chạy cùng test khác, hãy giữ lại thứ tự hoặc seed gây lỗi để tái tạo. Tìm test trước đó đã để lại dữ liệu, resource chưa đóng hoặc cấu hình chưa khôi phục. Đừng chỉ sắp xếp lại test để lỗi biến mất.

Test lặp lại có thể giúp phát hiện flaky behavior nhưng không thay thế việc tìm nguyên nhân. Một test đỏ ngẫu nhiên có thể đến từ race condition, timeout, mạng hoặc đồng hồ; cần phân biệt những nguyên nhân này với dữ liệu dùng chung.

## 16. Những sai lầm thường gặp

**Chuyển mọi biến thành static để tiện truy cập.** Việc này làm tăng phạm vi chia sẻ và tạo phụ thuộc ẩn. Hãy giữ trạng thái trong đối tượng sở hữu và truyền phụ thuộc rõ ràng.

**Dùng một fixture mutable cho cả lớp test.** Test có thể sửa dữ liệu mà test sau dùng lại. Tạo fixture mới cho mỗi test; chỉ chia sẻ dữ liệu bất biến.

**Chỉ thêm reset mà không thay đổi quyền sở hữu.** Reset giảm một số lỗi nhưng không ngăn test song song tranh chấp hoặc một đường truy cập mới bỏ qua cleanup. Hãy xem reset là giải pháp tạm thời.

**Cho rằng collection thread-safe là đủ.** Cấu trúc dữ liệu an toàn đồng thời vẫn có thể cho kết quả phụ thuộc thứ tự. Cần xác định quy tắc đồng bộ và dữ liệu riêng.

**Đọc giờ hệ thống trực tiếp trong domain.** Test phụ thuộc thời điểm chạy và dễ lỗi ở ranh giới thời gian. Tiêm Clock và kiểm soát timezone.

**Dùng random không có seed hoặc không kiểm soát.** Lỗi khó tái lập. Tạo generator riêng cho test và ghi lại seed khi cần chẩn đoán.

**Dùng chung database mà không phân vùng dữ liệu.** Test có thể đọc hoặc xóa bản ghi của nhau. Dùng transaction, schema, database hoặc định danh riêng.

**Chỉ chạy test tuần tự.** Bộ test có thể che giấu tranh chấp. Khi CI chạy song song, hãy xác minh các tài nguyên chung được cô lập hoặc khóa đúng phạm vi.

## 17. Checklist tách trạng thái toàn cục và dữ liệu dùng chung

Trước khi hoàn thành một thay đổi TDD, hãy kiểm tra:

- [ ] Các biến static có thể thay đổi đã được nhận diện.
- [ ] Mỗi trạng thái mutable có một thành phần sở hữu rõ ràng.
- [ ] Phụ thuộc có ảnh hưởng đến hành vi được truyền qua constructor hoặc tham số.
- [ ] Dữ liệu chỉ đọc được chia sẻ dưới dạng bất biến hoặc snapshot.
- [ ] Fixture mutable được tạo mới cho từng test.
- [ ] Không có test cần dữ liệu do test khác tạo.
- [ ] Đồng hồ, timezone, locale và nguồn random được kiểm soát khi ảnh hưởng kết quả.
- [ ] Cache và singleton có vòng đời cùng quy tắc thay đổi rõ ràng.
- [ ] Dữ liệu cơ sở dữ liệu và resource bên ngoài được phân vùng hoặc dọn dẹp có kiểm soát.
- [ ] Reset global state chỉ là biện pháp chuyển tiếp và có bảo vệ phù hợp.
- [ ] Test riêng, test suite và chạy song song cho kết quả ổn định.
- [ ] Thread safety và tính xác định được đánh giá như hai yêu cầu riêng.

Tách trạng thái toàn cục và dữ liệu dùng chung có thể thay đổi giúp làm rõ ai sở hữu dữ liệu, ai được phép sửa và một test cần những đầu vào nào. Hãy chia sẻ dữ liệu bất biến, tạo trạng thái mới trong phạm vi nhỏ, tiêm các phụ thuộc như Clock hoặc repository, và kiểm tra test theo nhiều thứ tự chạy. Khi hành vi không còn phụ thuộc vào trạng thái ẩn, Red–Green–Refactor sẽ cung cấp phản hồi đáng tin cậy hơn và việc chạy test song song cũng an toàn hơn.

