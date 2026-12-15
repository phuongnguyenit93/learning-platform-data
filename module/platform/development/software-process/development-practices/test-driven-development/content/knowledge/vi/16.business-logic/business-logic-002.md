# Dùng TDD với giá trị miền và quy tắc bất biến

Logic nghiệp vụ thường được diễn đạt bằng những khái niệm như tiền, số lượng, đơn hàng, thời hạn, trạng thái và điều kiện đủ tư cách. Nếu mã chỉ dùng các kiểu nguyên thủy như `long`, `int` hoặc `String`, ý nghĩa của từng giá trị dễ bị nhầm lẫn và quy tắc có thể bị rải rác ở nhiều nơi. Test-Driven Development (TDD) giúp nhóm khám phá và bảo vệ các quy tắc này bằng ví dụ nhỏ, còn giá trị miền (domain value) và quy tắc bất biến (invariant) giúp đặt hành vi vào đúng nơi trong mô hình.

Giá trị miền biểu diễn một khái niệm nghiệp vụ có ý nghĩa, thường được so sánh theo giá trị thay vì danh tính. Ví dụ, hai giá trị tiền cùng loại và cùng số tiền được xem là bằng nhau. Quy tắc bất biến là điều kiện phải luôn đúng đối với một đối tượng hoặc một ranh giới nghiệp vụ hợp lệ. Ví dụ, số lượng trên một dòng đơn hàng phải lớn hơn không; tổng tiền không được âm; đơn hàng đã thanh toán không thể quay lại trạng thái chờ thanh toán nếu nghiệp vụ không cho phép.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, thực hành TDD với giá trị miền và invariant giúp nhóm chuyển yêu cầu thành hành vi có thể kiểm chứng. Bắt đầu từ một ví dụ thất bại, viết mã tối thiểu để giữ quy tắc, rồi refactor để mô hình thể hiện đúng ngôn ngữ nghiệp vụ.

## Giá trị miền giúp diễn đạt ý nghĩa nghiệp vụ

Giá trị miền là đối tượng biểu diễn một khái niệm mà nghiệp vụ quan tâm. Nó thường có các đặc điểm:

- Có ý nghĩa riêng trong miền, chẳng hạn `MoneyVnd`, `EmailAddress`, `Quantity` hoặc `DateRange`.
- Được xác định bởi các thuộc tính giá trị, không cần định danh riêng như một entity.
- Có thể kiểm tra tính hợp lệ khi tạo hoặc khi thực hiện phép toán.
- Thường bất biến: sau khi tạo, giá trị không bị sửa tại chỗ; phép toán tạo ra một giá trị mới.
- Có thể đóng gói các phép toán và quy tắc hợp lệ của chính khái niệm đó.

So sánh hai cách biểu diễn:

```java
long amount = 500_000L;
String currency = "VND";
```

và:

```java
MoneyVnd eligibleSubtotal = new MoneyVnd(500_000L);
```

Ở cách thứ hai, kiểu `MoneyVnd` nói rõ đơn vị và có thể bảo vệ điều kiện số tiền không âm. Mã gọi không phải tự nhớ mọi nơi rằng `500_000L` là tiền VND, không phải số lượng sản phẩm hoặc số giây.

Giá trị miền không nhất thiết phải là một lớp lớn. Với một khái niệm đơn giản, một `record` trong Java có thể đủ. Mục tiêu là làm rõ ý nghĩa và giữ quy tắc gần với dữ liệu mà quy tắc đó chi phối.

## Quy tắc bất biến là gì?

Invariant là điều kiện phải đúng trong mọi trạng thái hợp lệ của đối tượng hoặc aggregate. Nó khác với một điều kiện chỉ cần đúng tại một thời điểm hoặc một quy tắc của một use case riêng.

Ví dụ trong hệ thống bán hàng:

| Khái niệm | Invariant có thể áp dụng | Nơi phù hợp để bảo vệ |
|---|---|---|
| Tiền VND | Số tiền không âm | Giá trị miền `MoneyVnd` |
| Dòng đơn hàng | Mã sản phẩm có nội dung, đơn giá hợp lệ, số lượng lớn hơn 0 | `OrderLine` |
| Đơn hàng | Đơn hàng được tạo phải có ít nhất một dòng hàng | Aggregate `Order` nếu đó là quy tắc của miền |
| Tổng tiền | Tổng bằng tổng thành tiền của các dòng | `Order` hoặc phép tính miền tương ứng |
| Thanh toán | Số tiền thu không vượt số tiền phải thanh toán | Quy trình thanh toán hoặc aggregate sở hữu trạng thái thanh toán |
| Chuyển trạng thái | Chỉ các chuyển trạng thái được phép mới xảy ra | Đối tượng hoặc aggregate quản lý vòng đời |

Một invariant nên được bảo vệ tại ranh giới nơi trạng thái được tạo hoặc thay đổi. Nếu chỉ kiểm tra ở giao diện người dùng, một API khác hoặc một tác vụ nền có thể bỏ qua quy tắc. Nếu cùng một điều kiện được sao chép ở nhiều dịch vụ, các nơi có thể dần xử lý khác nhau.

Không nên biến mọi điều kiện thành invariant. Một quy tắc như “khách hàng mới được giảm 10% trong chiến dịch tháng này” có thể là chính sách của một use case hoặc domain service, không phải điều kiện luôn đúng của mọi khách hàng. Xác định phạm vi và thời gian hiệu lực trước khi quyết định đặt quy tắc vào value object, entity, aggregate hay service.

## Bắt đầu TDD từ một invariant cụ thể

Giả sử nghiệp vụ quy định số lượng trên một dòng đơn hàng phải là số nguyên dương. Hãy viết một ví dụ cụ thể trước khi triển khai:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderLineTest {
    @Test
    void rejectsZeroQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("COFFEE-250G", new MoneyVnd(180_000L), 0)
        );
    }
}
```

Kiểm thử mô tả một hành vi quan sát được: không thể tạo dòng đơn hàng có số lượng bằng không. Nếu lớp chưa tồn tại, tạo chữ ký tối thiểu để kiểm thử biên dịch và chạy. Xác nhận trạng thái Red là assertion thất bại đúng vì hành vi chưa được triển khai, không phải vì cấu hình hoặc môi trường.

Ở bước Green, triển khai vừa đủ để bảo vệ quy tắc. Sau đó bổ sung ví dụ cho số lượng âm và số lượng hợp lệ nếu chúng thuộc phạm vi yêu cầu. Mỗi ví dụ nên trả lời một câu hỏi rõ ràng; không cần viết trước mọi tình huống của toàn bộ đơn hàng.

## Ví dụ giá trị miền: MoneyVnd

Giả sử hệ thống đang xử lý một ứng dụng chỉ dùng tiền VND và quy ước lưu tiền theo đơn vị đồng nguyên. Có thể bắt đầu bằng giá trị miền bất biến:

```java
public record MoneyVnd(long amount) {
    public MoneyVnd {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }

    public MoneyVnd plus(MoneyVnd other) {
        return new MoneyVnd(Math.addExact(amount, other.amount));
    }

    public MoneyVnd times(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }
        return new MoneyVnd(Math.multiplyExact(amount, quantity));
    }
}
```

Constructor kiểm tra invariant số tiền không âm. Các phép toán trả về giá trị mới, giữ đối tượng bất biến. `Math.addExact` và `Math.multiplyExact` làm tràn số được phát hiện thay vì âm thầm tạo kết quả sai. Ví dụ này dùng `long` theo đơn vị đồng nguyên; hệ thống đa tiền tệ hoặc cần phần lẻ nên dùng mô hình tiền tệ thể hiện rõ currency và quy tắc scale/rounding, chẳng hạn `BigDecimal` kết hợp mã tiền tệ.

Các kiểm thử JUnit 5 có thể được viết trước:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MoneyVndTest {
    @Test
    void acceptsZeroAmount() {
        assertEquals(0L, new MoneyVnd(0L).amount());
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new MoneyVnd(-1L)
        );
    }

    @Test
    void addsTwoAmounts() {
        MoneyVnd total = new MoneyVnd(120_000L).plus(new MoneyVnd(80_000L));

        assertEquals(new MoneyVnd(200_000L), total);
    }

    @Test
    void rejectsOverflowWhenAddingAmounts() {
        assertThrows(
            ArithmeticException.class,
            () -> new MoneyVnd(Long.MAX_VALUE).plus(new MoneyVnd(1L))
        );
    }
}
```

Vì `MoneyVnd` là record, phép so sánh bằng kiểm tra theo giá trị. Kiểm thử xác nhận hợp đồng công khai của giá trị miền, không cần truy cập trường riêng hoặc biết cách lớp lưu dữ liệu bên trong.

## Kết hợp các giá trị miền trong OrderLine

Một dòng đơn hàng kết hợp mã sản phẩm, đơn giá và số lượng. Các thuộc tính có quan hệ với nhau: thành tiền bằng đơn giá nhân số lượng. Có thể biểu diễn bằng record:

```java
import java.util.Objects;

public record OrderLine(String productId, MoneyVnd unitPrice, int quantity) {
    public OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("productId must not be blank");
        }
        Objects.requireNonNull(unitPrice, "unitPrice is required");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }

    public MoneyVnd lineTotal() {
        return unitPrice.times(quantity);
    }
}
```

Các kiểm thử nên tập trung vào quy tắc và hành vi:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderLineTest {
    @Test
    void calculatesLineTotalFromUnitPriceAndQuantity() {
        OrderLine line = new OrderLine(
            "COFFEE-250G", new MoneyVnd(180_000L), 2
        );

        assertEquals(new MoneyVnd(360_000L), line.lineTotal());
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("COFFEE-250G", new MoneyVnd(180_000L), 0)
        );
    }

    @Test
    void rejectsBlankProductId() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(" ", new MoneyVnd(180_000L), 1)
        );
    }
}
```

Nếu một quy tắc về mã sản phẩm phức tạp hơn việc không rỗng, có thể tạo `ProductId` làm value object riêng. Chỉ nên thêm kiểu mới khi nó mang ý nghĩa hoặc quy tắc cần bảo vệ, không phải chỉ để bọc mọi chuỗi một cách máy móc.

## Aggregate bảo vệ invariant ở cấp nhiều đối tượng

Một invariant đôi khi liên quan đến nhiều thành phần. Ví dụ, đơn hàng phải có ít nhất một dòng hàng và tổng tiền là tổng thành tiền của các dòng. Khi nhiều đối tượng cần thay đổi cùng nhau để giữ trạng thái hợp lệ, có thể dùng aggregate root để kiểm soát các thay đổi.

```java
import java.util.List;
import java.util.Objects;

public final class Order {
    private final List<OrderLine> lines;

    public Order(List<OrderLine> lines) {
        Objects.requireNonNull(lines, "lines are required");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("order must contain at least one line");
        }
        this.lines = List.copyOf(lines);
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public MoneyVnd subtotal() {
        return lines.stream()
            .map(OrderLine::lineTotal)
            .reduce(new MoneyVnd(0L), MoneyVnd::plus);
    }
}
```

`List.copyOf` tạo danh sách không thể bị sửa từ bên ngoài và từ chối phần tử `null`. Constructor bảo vệ invariant đơn hàng phải có ít nhất một dòng. Tổng tiền được tính từ các dòng hàng, vì vậy không có một trường `subtotal` có thể lệch với dữ liệu chi tiết.

Các kiểm thử:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderTest {
    @Test
    void rejectsAnOrderWithoutLines() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Order(List.of())
        );
    }

    @Test
    void calculatesSubtotalFromAllLines() {
        Order order = new Order(List.of(
            new OrderLine("COFFEE-250G", new MoneyVnd(180_000L), 2),
            new OrderLine("FILTER-01", new MoneyVnd(140_000L), 1)
        ));

        assertEquals(new MoneyVnd(500_000L), order.subtotal());
    }
}
```

Không phải mọi danh sách đều cần được quản lý bởi aggregate. Hãy xác định ranh giới nhất quán theo nghiệp vụ. Nếu hai đối tượng có thể được cập nhật độc lập và không cần bảo đảm invariant trong cùng một giao dịch, việc gom chúng vào một aggregate lớn có thể làm tăng liên kết và giảm khả năng mở rộng.

## TDD cho quy tắc nghiệp vụ trên giá trị miền

Sau khi có `MoneyVnd` và `Order`, có thể viết kiểm thử cho chính sách vận chuyển. Quy tắc ví dụ: tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên được miễn phí; dưới ngưỡng chịu phí 30.000 đồng.

Kiểm thử tham số hóa thể hiện các giá trị quanh ranh giới:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void appliesFreeShippingThreshold(long subtotal, long expectedFee) {
        MoneyVnd fee = policy.feeFor(new MoneyVnd(subtotal));

        assertEquals(new MoneyVnd(expectedFee), fee);
    }
}
```

Triển khai minh họa:

```java
public final class ShippingPolicy {
    public MoneyVnd feeFor(MoneyVnd eligibleSubtotal) {
        if (eligibleSubtotal.amount() >= 500_000L) {
            return new MoneyVnd(0L);
        }
        return new MoneyVnd(30_000L);
    }
}
```

Ví dụ cho thấy value object làm rõ kiểu dữ liệu và đơn vị, còn kiểm thử tham số hóa bảo vệ quy tắc ngưỡng. Trong một dự án thật, cần xác định chính xác tổng tiền nào đủ điều kiện, cách xử lý mã giảm giá, thuế và sản phẩm bị loại trừ trước khi cố định các ví dụ.

## Phân biệt invariant, validation và quy tắc use case

Ba khái niệm này thường liên quan nhưng không nên đồng nhất:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Invariant | Điều kiện luôn phải đúng với trạng thái hợp lệ của đối tượng hoặc aggregate | Số lượng dòng đơn hàng lớn hơn 0 |
| Validation đầu vào | Kiểm tra dữ liệu gửi vào có đúng định dạng hoặc đủ trường | Mã bưu chính có cấu trúc hợp lệ |
| Quy tắc use case | Quyết định trong một luồng nghiệp vụ cụ thể | Chỉ cho phép hủy đơn trước khi giao |

Một số validation có thể trở thành invariant nếu đối tượng không bao giờ được phép tồn tại với dữ liệu đó. Một số điều kiện chỉ thuộc biên giao tiếp, ví dụ kiểm tra định dạng JSON trước khi chuyển thành đối tượng miền. Quy tắc use case thường được kiểm tra qua hành vi của dịch vụ ứng dụng hoặc domain service.

Hãy đặt kiểm tra ở nơi có đủ ngữ cảnh và có thể bảo vệ quy tắc một cách nhất quán. Tránh đưa mọi validation vào controller, nhưng cũng tránh biến một quy tắc phụ thuộc vào thời điểm hoặc quyền người dùng thành invariant vĩnh viễn của value object.

## Kiểm thử trường hợp biên và trạng thái bất hợp lệ

Invariant thường được thử thách ở ranh giới. Với mỗi quy tắc, hãy xác định các giá trị ngay dưới, đúng tại và ngay trên giới hạn; đồng thời xem xét dữ liệu thiếu hoặc sai.

| Quy tắc | Ví dụ hợp lệ | Ví dụ biên hoặc không hợp lệ |
|---|---|---|
| Số tiền không âm | 0 đồng, 1 đồng | -1 đồng |
| Số lượng dòng hàng dương | 1, 2 | 0, -1 |
| Đơn hàng có ít nhất một dòng | Một dòng hợp lệ | Danh sách rỗng |
| Ngưỡng miễn phí 500.000 đồng | 500.000, 500.001 | 499.999 |
| Phép cộng tiền không tràn | Tổng trong miền `long` | `Long.MAX_VALUE + 1` |
| Chuyển trạng thái | PENDING sang PAID khi thanh toán được chấp thuận | PENDING sang trạng thái không được phép |

Với giá trị không hợp lệ, xác định hợp đồng quy định từ chối bằng ngoại lệ, kết quả lỗi hoặc kiểu kết quả biểu diễn thất bại. Đừng để kiểm thử chỉ xác nhận “có lỗi”; hãy xác nhận loại lỗi hoặc kết quả miền đủ cụ thể để phân biệt lỗi dự kiến với lỗi ngoài ý muốn.

Với phép toán số học, cân nhắc tràn số, làm tròn và độ chính xác. Với thời gian, dùng nguồn thời gian có thể kiểm soát thay vì gọi đồng hồ hệ thống trực tiếp trong logic. Với trạng thái, thử cả chuyển đổi được phép và chuyển đổi bị cấm.

## Tổ chức kiểm thử để bảo vệ mô hình mà không khóa thiết kế

Kiểm thử giá trị miền nên tập trung vào hành vi công khai và các invariant. Một số hướng dẫn:

- Kiểm tra kết quả phép toán và điều kiện hợp lệ, không kiểm tra trường riêng.
- Dùng tên kiểm thử diễn đạt quy tắc, ví dụ `rejectsNegativeAmount` hoặc `calculatesSubtotalFromAllLines`.
- Dùng dữ liệu có ý nghĩa nghiệp vụ và ghi rõ đơn vị.
- Tạo đối tượng mới cho từng kiểm thử để tránh chia sẻ trạng thái mutable.
- Dùng `assertThrows` cho hành vi từ chối và kiểm tra thông tin ngoại lệ nếu nó thuộc hợp đồng.
- Dùng kiểm thử tham số hóa khi nhiều ví dụ cùng bảo vệ một quy tắc.
- Tránh mock value object hoặc calculator thuần; thường có thể dùng trực tiếp.
- Chỉ dùng test double ở ranh giới phụ thuộc bên ngoài như repository, clock hoặc gateway.

Nếu kiểm thử thất bại mỗi khi đổi tên trường riêng hoặc thay cấu trúc lớp nhưng hành vi vẫn đúng, có thể kiểm thử đang phụ thuộc chi tiết triển khai. Hãy điều chỉnh để kiểm tra hợp đồng của miền qua các phương thức công khai.

## Nhịp Red–Green–Refactor khi mô hình hóa miền

Một quy trình có thể áp dụng:

1. **Chọn một quy tắc miền nhỏ:** ví dụ số lượng dòng đơn hàng phải lớn hơn 0.
2. **Viết ví dụ cụ thể:** tạo một kiểm thử với dữ liệu và kết quả mong đợi rõ ràng.
3. **Red:** chạy kiểm thử và xác nhận nó thất bại vì invariant chưa được bảo vệ.
4. **Green:** thêm validation hoặc hành vi tối thiểu để giữ invariant.
5. **Mở rộng bằng ví dụ tiếp theo:** thử giá trị hợp lệ, giá trị biên hoặc một quy tắc liên quan.
6. **Refactor:** đặt quy tắc vào value object hoặc aggregate phù hợp, loại bỏ logic trùng lặp và giữ API rõ nghĩa.
7. **Chạy lại bộ kiểm thử:** bảo đảm các thay đổi cấu trúc không làm đổi hành vi đã xác nhận.

Không cần tạo toàn bộ mô hình miền trước khi có kiểm thử. Hãy để ví dụ dẫn dắt cấu trúc và chỉ tạo value object hoặc aggregate khi chúng thể hiện một khái niệm hoặc ranh giới nhất quán có thật trong nghiệp vụ.

## Những lỗi thường gặp

- **Primitive obsession:** dùng các số và chuỗi không có ngữ nghĩa khiến giá trị dễ bị truyền nhầm. Tạo value object khi khái niệm có quy tắc hoặc cần phân biệt rõ.
- **Đặt invariant ở sai nơi:** controller kiểm tra một điều kiện nhưng đường gọi khác bỏ qua. Bảo vệ quy tắc tại đối tượng hoặc aggregate sở hữu trạng thái.
- **Biến mọi validation thành invariant:** điều kiện chỉ đúng trong một use case bị áp dụng cho mọi tình huống. Xác định phạm vi và vòng đời của quy tắc.
- **Aggregate quá lớn:** gom nhiều đối tượng không cần nhất quán cùng nhau làm tăng liên kết. Chỉ gom những phần cần bảo đảm invariant trong cùng ranh giới.
- **Kiểm thử getter thay vì hành vi:** kiểm tra từng trường đơn giản không chứng minh quy tắc nghiệp vụ. Xác nhận phép toán, chuyển trạng thái và kết quả có ý nghĩa.
- **Dùng mock cho đối tượng miền đơn giản:** mock có thể làm mất logic cần kiểm tra. Ưu tiên đối tượng thật cho value object và calculator thuần.
- **Bỏ qua giá trị biên:** chỉ thử giá trị thông thường nên dễ sai điều kiện ngưỡng. Bổ sung ví dụ ngay dưới, đúng tại và ngay trên ranh giới.
- **Dùng số thực cho tiền mà không có quy tắc chính xác:** có thể tạo sai số và kết quả làm tròn khó dự đoán. Chọn kiểu tiền tệ và quy tắc scale phù hợp miền.
- **Không xử lý tràn số:** phép tính lớn tạo kết quả sai âm thầm. Xác định giới hạn hoặc dùng phép toán phát hiện overflow.
- **Đưa quy tắc vào quá nhiều nơi:** nhiều lớp tự tính tổng hoặc tự xác nhận cùng một invariant. Tập trung trách nhiệm vào mô hình sở hữu quy tắc.

## Checklist rà soát giá trị miền và invariant

- [ ] Giá trị có tên thể hiện khái niệm nghiệp vụ và đơn vị rõ ràng.
- [ ] Điều kiện hợp lệ được kiểm tra tại nơi tạo hoặc thay đổi giá trị.
- [ ] Giá trị miền bất biến nếu miền không cần thay đổi tại chỗ.
- [ ] Các phép toán bảo vệ điều kiện hợp lệ và xử lý overflow/rounding phù hợp.
- [ ] Invariant được đặt tại đối tượng hoặc aggregate sở hữu trạng thái.
- [ ] Quy tắc use case được phân biệt với invariant luôn đúng.
- [ ] Kiểm thử có ví dụ thông thường, giá trị biên và dữ liệu không hợp lệ phù hợp.
- [ ] Assertion xác nhận hành vi công khai, không khóa vào chi tiết triển khai.
- [ ] Test double chỉ được dùng cho phụ thuộc cần cô lập; đối tượng miền thuần được dùng thật.
- [ ] Mô hình không bị chia nhỏ hoặc gom lớn hơn mức cần thiết của nghiệp vụ.

## Kết luận

Giá trị miền giúp mã thể hiện các khái niệm như tiền, số lượng và định danh bằng kiểu có ý nghĩa; invariant bảo vệ điều kiện phải luôn đúng của đối tượng hoặc aggregate. Dùng TDD để bắt đầu từ một ví dụ cụ thể, xác nhận hành vi thất bại, triển khai tối thiểu và refactor để quy tắc nằm đúng nơi. Khi kiểm thử tập trung vào giá trị biên, trạng thái hợp lệ và không hợp lệ cùng kết quả quan sát được, mô hình miền trở nên rõ ràng hơn và các thay đổi tiếp theo an toàn hơn.
