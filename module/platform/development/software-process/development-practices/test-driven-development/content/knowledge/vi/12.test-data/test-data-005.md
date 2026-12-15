# Xây bộ dựng dữ liệu kiểm thử mà không che mất điều kiện quan trọng

Dữ liệu kiểm thử quyết định test đang kiểm tra hành vi nào. Nếu dữ liệu quá dài, lặp lại ở nhiều test hoặc được tạo qua những helper có mặc định khó thấy, người đọc sẽ mất thời gian tìm điều kiện thực sự làm test đạt hoặc thất bại. Test data builder giúp tạo object và nhóm object phức tạp bằng một cách viết ngắn, có thể tùy chỉnh. Tuy nhiên, builder chỉ hữu ích khi nó làm rõ ý định của test; một builder với quá nhiều giá trị ẩn có thể che mất chính quy tắc cần bảo vệ.

Trong Test-Driven Development (TDD), hãy thiết kế dữ liệu từ góc nhìn hành vi: điều kiện nào cần có, dữ liệu nào làm hành vi đổi nhánh và kết quả nào được mong đợi? Dữ liệu mặc định nên tạo ra một đối tượng hợp lệ, dễ hiểu. Những thuộc tính ảnh hưởng trực tiếp đến test cần được nêu rõ ngay tại nơi gọi builder hoặc trong một hàm tạo kịch bản có tên cụ thể.

Bài học này tập trung vào Java và JUnit 5, nhưng các nguyên tắc áp dụng cho mọi ngôn ngữ: dữ liệu phải xác định, độc lập giữa các test, dễ đọc và thể hiện được điều kiện nghiệp vụ quan trọng.

## 1. Vì sao cần bộ dựng dữ liệu kiểm thử?

Một test đơn giản có thể tự tạo dữ liệu ngay tại chỗ:

```java
Order order = new Order(
    "order-100",
    "customer-42",
    List.of(new OrderLine("BOOK", 2, new BigDecimal("100000"))),
    OrderStatus.CONFIRMED,
    true
);
```

Khi object có nhiều trường hoặc nhiều object lồng nhau, cách tạo trực tiếp có thể khiến phần chuẩn bị dài hơn phần hành động và assertion. Nếu nhiều test cùng cần một đơn hàng hợp lệ, dữ liệu lặp lại cũng làm việc cập nhật trở nên tốn công.

Một test data builder cho phép diễn đạt điều kiện chính và giữ các giá trị nền ở một nơi:

```java
Order order = OrderTestData.anOrder()
    .withStatus(OrderStatus.CONFIRMED)
    .build();
```

Builder hữu ích khi:

- Đối tượng có nhiều trường nhưng mỗi test chỉ cần thay đổi một vài trường.
- Một use case cần dựng nhiều object liên quan như khách hàng, đơn hàng, dòng hàng và thanh toán.
- Dữ liệu hợp lệ có nhiều quy tắc khởi tạo và cần một điểm tạo thống nhất.
- Test lặp lại cùng một cấu trúc dữ liệu ở nhiều kịch bản.
- Người đọc cần nhìn thấy nhanh điều kiện khác biệt giữa các test.

Nếu dữ liệu chỉ có một hoặc hai giá trị đơn giản, tạo trực tiếp thường rõ hơn. Không cần tạo builder cho mọi class chỉ vì dự án có một mẫu builder.

## 2. Phân biệt dữ liệu nền và điều kiện cần kiểm tra

Trước khi tạo builder, hãy phân loại trường dữ liệu:

| Loại dữ liệu | Cách xử lý phù hợp | Ví dụ |
|---|---|---|
| Trường bắt buộc để object hợp lệ | Cung cấp giá trị mặc định hợp lệ, dễ nhận biết. | Mã đơn, mã khách hàng, danh sách dòng hàng không rỗng. |
| Trường không liên quan đến test hiện tại | Có thể dùng mặc định đơn giản, ổn định. | Ghi chú nội bộ không ảnh hưởng phép tính. |
| Điều kiện quyết định nhánh nghiệp vụ | Nêu rõ trong test hoặc dùng hàm tạo kịch bản có tên rõ nghĩa. | Trạng thái thanh toán, tổng tiền đúng tại ngưỡng miễn phí. |
| Dữ liệu biên hoặc không hợp lệ | Tạo tường minh trong test. | Số lượng bằng 0, mã rỗng, ngày hết hạn đã qua. |
| Giá trị thay đổi theo môi trường | Truyền vào hoặc cố định trong fixture. | Thời điểm hiện tại, UUID, tỷ giá. |

Một mặc định chỉ an toàn khi người đọc hiểu nó là gì và nó không vô tình quyết định kết quả của test. Ví dụ, nếu test kiểm tra xử lý đơn hàng chưa thanh toán, builder không nên âm thầm tạo một đơn đã thanh toán rồi khiến test phải sửa trạng thái ở nơi khác mà không thể hiện rõ ý định.

Hãy nhớ rằng dữ liệu mặc định không phải là chính sách nghiệp vụ. Nó chỉ là giá trị nền để giảm phần chuẩn bị. Quy tắc như “đơn hàng phải có ít nhất một dòng” hoặc “chỉ đơn đã thanh toán mới được giao” cần được kiểm tra bằng test riêng, không nên bị ẩn trong builder.

## 3. Ví dụ builder cho đơn hàng

Giả sử ứng dụng có các kiểu dữ liệu sau:

```java
import java.math.BigDecimal;
import java.util.List;

record OrderLine(String sku, int quantity, BigDecimal unitPrice) {}

enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}

record Order(
    String id,
    String customerId,
    List<OrderLine> lines,
    OrderStatus status,
    boolean paid
) {
    Order {
        lines = List.copyOf(lines);
    }
}
```

`Order` sao chép danh sách dòng hàng để trạng thái của object không bị thay đổi khi caller sửa danh sách ban đầu. Trong dự án thực tế, constructor hoặc factory của miền có thể còn xác thực mã, số lượng và giá. Builder kiểm thử cần tuân theo hợp đồng tạo object của ứng dụng.

Một builder nhỏ có thể được viết như sau:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

final class OrderTestData {
    private OrderTestData() {}

    static OrderBuilder anOrder() {
        return new OrderBuilder();
    }

    static final class OrderBuilder {
        private String id = "order-100";
        private String customerId = "customer-42";
        private List<OrderLine> lines = new ArrayList<>(List.of(
            new OrderLine("BOOK", 1, new BigDecimal("100000"))
        ));
        private OrderStatus status = OrderStatus.CONFIRMED;
        private boolean paid = true;

        OrderBuilder withId(String id) {
            this.id = id;
            return this;
        }

        OrderBuilder forCustomer(String customerId) {
            this.customerId = customerId;
            return this;
        }

        OrderBuilder withLines(List<OrderLine> lines) {
            this.lines = new ArrayList<>(lines);
            return this;
        }

        OrderBuilder withLine(OrderLine line) {
            this.lines.add(line);
            return this;
        }

        OrderBuilder withStatus(OrderStatus status) {
            this.status = status;
            return this;
        }

        OrderBuilder unpaid() {
            this.paid = false;
            return this;
        }

        OrderBuilder paid() {
            this.paid = true;
            return this;
        }

        Order build() {
            return new Order(id, customerId, lines, status, paid);
        }
    }
}
```

Builder này có một đơn hàng nền hợp lệ với mã, khách hàng, một dòng hàng, trạng thái xác nhận và trạng thái đã thanh toán. Mỗi lời gọi `anOrder()` tạo builder mới cùng danh sách mới, nên thay đổi ở một test không rò sang test khác.

Giá trị mặc định được khai báo ngay trong builder. Đây là điểm quan trọng: người đọc có thể mở một nơi duy nhất để xem một đơn hàng nền có những đặc điểm nào. Với test mà trạng thái thanh toán quyết định kết quả, hãy gọi `.unpaid()` hoặc `.paid()` tại chỗ để điều kiện được nhìn thấy.

## 4. Viết test sao cho builder không che ý định

Ví dụ test tính tổng tiền cần thể hiện số lượng và đơn giá đang được kiểm tra:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderPricingTest {

    @Test
    void calculatesSubtotalFromAllOrderLines() {
        Order order = OrderTestData.anOrder()
            .withLines(List.of(
                new OrderLine("BOOK", 2, new BigDecimal("100000")),
                new OrderLine("PEN", 3, new BigDecimal("10000"))
            ))
            .build();

        BigDecimal subtotal = new OrderPricing().subtotal(order.lines());

        assertEquals(new BigDecimal("230000"), subtotal);
    }
}
```

Test cho thấy rõ hai dòng hàng tạo nên tổng tiền 230.000 đồng. Builder chỉ cung cấp mã đơn và khách hàng nền; điều kiện ảnh hưởng đến phép tính được viết ngay trong test. Người đọc không cần đi tìm một helper khác để biết số lượng hoặc giá đơn vị.

Nếu nhiều test cần cùng một kịch bản, có thể tạo một hàm có tên mô tả điều kiện:

```java
static Order anOrderAtFreeShippingThreshold() {
    return anOrder()
        .withLines(List.of(
            new OrderLine("BOOK", 1, new BigDecimal("500000"))
        ))
        .build();
}
```

Test dùng hàm này phải vẫn làm rõ kết quả mong đợi:

```java
@Test
void waivesShippingAtTheThreshold() {
    Order order = OrderTestData.anOrderAtFreeShippingThreshold();

    Quote quote = new QuoteCalculator().calculate(order.lines());

    assertEquals(BigDecimal.ZERO, quote.shippingFee());
}
```

Tên `anOrderAtFreeShippingThreshold` nói rõ điều kiện quan trọng. Nếu helper chỉ tên `defaultOrder()` hoặc `sampleOrder()`, người đọc không biết nó đang đặt tổng tiền ở đâu so với ngưỡng.

## 5. Mặc định tốt và mặc định nguy hiểm

Mặc định tốt giảm nhiễu nhưng không làm test hiểu sai. Mặc định nguy hiểm quyết định kết quả một cách âm thầm hoặc khiến test trông như đang kiểm tra một điều kiện khác.

| Mặc định | Đánh giá | Lý do |
|---|---|---|
| Mã đơn ổn định `order-100` | Thường phù hợp | Dễ đọc, không thay đổi giữa các lần chạy. |
| Khách hàng nền `customer-42` | Phù hợp nếu quyền hoặc loại khách hàng không phải trọng tâm | Dữ liệu định danh không ngẫu nhiên và dễ nhận biết. |
| Trạng thái luôn `PAID` | Nguy hiểm trong test về thanh toán | Có thể khiến test đi qua nhánh đã thanh toán mà không thể hiện điều kiện. |
| Tổng tiền mặc định đúng ngưỡng miễn phí | Nguy hiểm trong test phí vận chuyển | Có thể làm test xanh hoặc đỏ vì giá trị ẩn. |
| Thời gian lấy bằng `Instant.now()` | Không ổn định | Test có thể đổi kết quả theo thời điểm chạy. |
| ID tạo bằng UUID ngẫu nhiên | Thường không cần thiết | Khó đọc báo cáo và so sánh kết quả chính xác. |
| Danh sách rỗng nhưng object vẫn được gọi là đơn hợp lệ | Có thể gây hiểu nhầm | Vi phạm giả định nghiệp vụ mà test không thể hiện. |

Một cách an toàn là đặt mặc định trung tính cho các trường không liên quan và dùng phương thức có tên cho những trạng thái nghiệp vụ quan trọng. Ví dụ, `.unpaid()` rõ hơn `.withPaid(false)` khi trạng thái thanh toán là điều kiện chính. Với giá trị số, `.withSubtotal(...)` có thể tiện, nhưng chỉ nên dùng nếu builder thực sự biết cách phân bổ tổng tiền thành các dòng hàng mà không làm ẩn quy tắc cần kiểm tra.

## 6. Không dùng builder để che dữ liệu biên hoặc dữ liệu sai

Builder thường được thiết kế để tạo object hợp lệ. Điều đó hữu ích cho phần lớn test, nhưng có thể không phù hợp khi cần kiểm tra validation.

Nếu test cần xác nhận số lượng bằng 0 bị từ chối, hãy để dữ liệu sai xuất hiện ngay tại test:

```java
@Test
void rejectsZeroQuantity() {
    OrderLine invalidLine = new OrderLine(
        "BOOK",
        0,
        new BigDecimal("100000")
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new OrderValidator().validate(invalidLine)
    );
}
```

Test này giả định `OrderLine` có thể được tạo trước rồi được validator kiểm tra. Nếu constructor tự xác thực và ném ngoại lệ ngay khi tạo, hãy đặt việc tạo object trong `assertThrows` để kiểm tra đúng nơi phát sinh lỗi. Không nên thêm một phương thức `.withInvalidQuantity()` vào builder chung nếu nó làm builder mất vai trò tạo dữ liệu hợp lệ và khiến các test khác vô tình nhận dữ liệu sai.

Đối với dữ liệu biên, tên test và dữ liệu nên thể hiện điều kiện:

```java
@Test
void rejectsOrderWithoutLines() {
    OrderRequest request = new OrderRequest(
        "customer-42",
        List.of()
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> orderService.placeOrder(request)
    );
}
```

Nếu request có nhiều trường và cần builder, hãy dùng `.withLines(List.of())` ngay trong test để sự rỗng được nhìn thấy. Không nên đặt danh sách rỗng làm mặc định của một builder có tên `aValidOrder()`.

## 7. Dùng hàm tạo kịch bản có tên khi điều kiện lặp lại

Một số kịch bản nghiệp vụ xuất hiện trong nhiều test. Có thể gom chúng thành các factory có tên rõ ràng, đôi khi được gọi là **Object Mother**:

```java
final class OrderScenarios {
    private OrderScenarios() {}

    static Order aPaidOrder() {
        return OrderTestData.anOrder()
            .withStatus(OrderStatus.CONFIRMED)
            .paid()
            .build();
    }

    static Order anUnpaidOrder() {
        return OrderTestData.anOrder()
            .withStatus(OrderStatus.CONFIRMED)
            .unpaid()
            .build();
    }

    static Order aCancelledOrder() {
        return OrderTestData.anOrder()
            .withStatus(OrderStatus.CANCELLED)
            .unpaid()
            .build();
    }
}
```

Test có thể sử dụng kịch bản:

```java
@Test
void doesNotShipAnUnpaidOrder() {
    Order order = OrderScenarios.anUnpaidOrder();

    ShippingDecision decision = shippingPolicy.decide(order);

    assertEquals(ShippingDecision.HOLD, decision);
}
```

Object Mother phù hợp khi kịch bản có ý nghĩa ổn định và được dùng ở nhiều nơi. Nếu mỗi test cần một biến thể nhỏ khác nhau, builder linh hoạt hơn. Nếu chỉ một test dùng một dữ liệu, viết trực tiếp thường dễ hiểu nhất.

Không nên để Object Mother trở thành một thư viện chứa hàng trăm factory với tên chung chung. Khi số kịch bản tăng, nhóm có thể chia theo miền như `OrderScenarios`, `CustomerScenarios` hoặc `PaymentScenarios`. Mỗi hàm nên có một ý nghĩa rõ và không thay đổi hành vi bất ngờ theo cấu hình môi trường.

## 8. Chọn giữa inline data, helper, builder và Object Mother

Không có một kỹ thuật tạo dữ liệu phù hợp cho mọi test. Chọn theo độ phức tạp và mức độ lặp lại:

| Cách tạo dữ liệu | Khi nên dùng | Ví dụ |
|---|---|---|
| Inline data | Dữ liệu ít, dễ hiểu và chỉ dùng một lần. | `new OrderLine("BOOK", 1, new BigDecimal("100"))`. |
| Hàm helper nhỏ | Một vài bước chuẩn bị lặp lại nhưng không cần nhiều tùy chọn. | `aLineWithPrice("BOOK", "100")`. |
| Test data builder | Object nhiều trường, cần biến đổi từng thuộc tính theo test. | `anOrder().unpaid().withLines(...).build()`. |
| Object Mother / scenario factory | Một kịch bản nghiệp vụ được tái sử dụng ở nhiều test. | `anUnpaidOrder()` hoặc `anExpiredCoupon()`. |
| Parameterized test | Nhiều bộ dữ liệu cùng kiểm tra một quy tắc. | `@CsvSource` cho các giá trị quanh ngưỡng. |

Các kỹ thuật có thể kết hợp. Object Mother có thể gọi builder bên dưới để tạo kịch bản mặc định. Parameterized test có thể nhận dữ liệu trực tiếp thay vì tạo builder mới cho mỗi hàng dữ liệu. Điều quan trọng là đường đi từ tên test đến điều kiện đầu vào vẫn ngắn và dễ theo dõi.

## 9. Tránh builder quá tổng quát hoặc có quá nhiều tùy chọn

Một builder có hàng chục phương thức như `withTaxMode`, `withShippingStrategy`, `withCacheState`, `withInternalFlag`, `withLegacyVersion` có thể trở thành một API riêng cần được bảo trì. Nếu các tùy chọn không thuộc cùng một khái niệm hoặc hiếm khi được dùng, hãy tách builder hoặc dùng dữ liệu trực tiếp.

Các dấu hiệu builder đã quá phức tạp:

- Có nhiều phương thức chỉ phục vụ một test duy nhất.
- Một phương thức thay đổi nhiều trường cùng lúc nhưng tên không nói rõ tất cả thay đổi.
- Builder cho phép những tổ hợp trạng thái không hợp lệ mà không ai hiểu ý nghĩa.
- Giá trị mặc định thay đổi theo môi trường hoặc thời điểm.
- `build()` thực hiện I/O, gọi API hoặc truy cập cơ sở dữ liệu.
- Test phải đọc toàn bộ builder để hiểu một dòng tạo dữ liệu.

Builder nên là công cụ tạo dữ liệu thuần. Nó không nên truy cập database, gọi dịch vụ hoặc tạo trạng thái toàn cục. Nếu test cần dữ liệu đã được lưu vào repository, hãy tạo object bằng builder rồi lưu qua fixture hoặc fake repository ở phần Arrange.

Một builder cũng không cần mô phỏng toàn bộ constructor sản phẩm. Chỉ cung cấp những tùy chọn có ích cho test. Nếu một thuộc tính không bao giờ thay đổi trong test, có thể giữ mặc định mà không cần thêm setter riêng.

## 10. Giữ dữ liệu kiểm thử xác định và độc lập

Test cần cho kết quả giống nhau khi chạy riêng, chạy theo nhóm hoặc chạy song song. Dữ liệu dùng chung có thể khiến test phụ thuộc thứ tự hoặc ảnh hưởng lẫn nhau.

### Không dùng object mutable dùng chung giữa test

Không nên tạo một đơn hàng static rồi sửa trạng thái trong từng test:

```java
// Tránh: nhiều test cùng sửa một object.
static Order sharedOrder = ...;
```

Một test có thể đặt trạng thái `CANCELLED`, test khác lại kỳ vọng `CONFIRMED`. Nếu chạy song song hoặc theo thứ tự khác, kết quả sẽ không ổn định. Hãy tạo object mới trong mỗi test hoặc dùng factory trả về bản sao mới.

### Không phụ thuộc thời gian thực

Nếu test liên quan đến ngày hết hạn, không gọi `Instant.now()` trực tiếp trong builder. Truyền thời điểm cụ thể hoặc inject `Clock.fixed(...)`:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-03-10T09:00:00Z"),
    ZoneOffset.UTC
);
```

Điều kiện thời gian khi đó rõ ràng và có thể lặp lại. Nếu test cần ngày trước hoặc sau một mốc, hãy tạo các thời điểm tương ứng từ mốc cố định thay vì dùng thời gian máy.

### Tránh ID và dữ liệu ngẫu nhiên không cần thiết

Mã như `order-100` hoặc `customer-42` thường dễ đọc hơn UUID ngẫu nhiên trong unit test. Nếu hành vi cần kiểm tra tính duy nhất của ID, hãy inject nguồn ID giả có thể điều khiển và viết test riêng cho quy tắc đó.

### Tạo bản sao collection

Builder có thể giữ danh sách mutable nội bộ để thêm dòng hàng, nhưng khi `build()` cần tạo object mới với bản sao độc lập. Ví dụ `Order` ở trên dùng `List.copyOf`. Điều này tránh việc test thay đổi danh sách sau khi tạo đơn và vô tình làm thay đổi dữ liệu của đơn.

## 11. Giữ điều kiện nghiệp vụ hiển thị trong test

Một builder nên rút gọn phần nhiễu, không rút gọn mất điều kiện quan trọng. Hãy xem hai test sau:

```java
@Test
void calculatesShippingForOrder() {
    Order order = OrderTestData.anOrderAtFreeShippingThreshold();

    assertEquals(BigDecimal.ZERO,
        new QuoteCalculator().calculate(order.lines()).shippingFee());
}
```

Test trên ngắn, nhưng người đọc cần mở factory để biết ngưỡng được biểu diễn thế nào. Nếu ngưỡng là điều kiện quan trọng của test, có thể thể hiện trực tiếp:

```java
@Test
void waivesShippingWhenSubtotalIsExactly500000() {
    Order order = OrderTestData.anOrder()
        .withLines(List.of(
            new OrderLine("BOOK", 1, new BigDecimal("500000"))
        ))
        .build();

    Quote quote = new QuoteCalculator().calculate(order.lines());

    assertEquals(BigDecimal.ZERO, quote.shippingFee());
}
```

Phiên bản thứ hai dài hơn một chút nhưng điều kiện biên hiện ngay trong test. Nếu nhiều test cần đúng kịch bản này, factory có tên cụ thể vẫn có thể phù hợp; khi đó nên cân nhắc đặt tên test và factory đủ rõ, đồng thời giữ tài liệu builder dễ truy cập.

Một nguyên tắc hữu ích: **ẩn dữ liệu nền, phơi bày điều kiện làm thay đổi kết quả**. Mã định danh hoặc ghi chú không liên quan có thể được ẩn. Trạng thái thanh toán, số lượng, ngưỡng giá, ngày hết hạn hoặc vai trò người dùng thường cần được nêu rõ nếu chúng quyết định nhánh đang kiểm tra.

## 12. Dùng builder cho object graph mà không dựng cả thế giới

Một test use case có thể cần khách hàng, giỏ hàng, đơn hàng, thanh toán và địa chỉ giao hàng. Nếu mỗi test tự dựng toàn bộ object graph, phần Arrange sẽ dài và dễ trùng lặp.

Hãy chỉ dựng những cộng tác viên cần thiết cho hành vi đang kiểm tra. Ví dụ, test tính phí vận chuyển không cần khởi tạo cổng thanh toán, repository hoặc thông tin đăng nhập. Test điều phối checkout có thể cần một giỏ hàng cùng stub thanh toán và fake repository, nhưng không cần dựng toàn bộ dữ liệu hồ sơ khách hàng nếu không liên quan.

Có thể chia test data builder theo aggregate hoặc khái niệm miền:

- `CustomerTestData` tạo khách hàng hợp lệ và các kịch bản quyền.
- `CartTestData` tạo giỏ hàng có dòng hàng xác định.
- `OrderTestData` tạo đơn hàng với trạng thái rõ ràng.
- `PaymentTestData` tạo biên nhận hoặc kết quả thanh toán thành công/từ chối.

Đừng tạo một `ApplicationTestDataBuilder` duy nhất chứa mọi loại dữ liệu và mọi phụ thuộc. Khi builder tạo ra cả object graph lớn, thay đổi nhỏ ở một domain có thể làm nhiều test không liên quan bị ảnh hưởng.

## 13. Builder và dữ liệu kiểm thử tham số

Khi nhiều giá trị kiểm tra cùng một quy tắc, `@ParameterizedTest` thường gọn hơn nhiều test riêng. Nếu mỗi bộ dữ liệu chỉ gồm vài giá trị, dùng `@CsvSource` trực tiếp:

```java
@ParameterizedTest
@CsvSource({
    "499999, 30000",
    "500000, 0",
    "500001, 0"
})
void calculatesShippingAtAndAroundThreshold(
        String subtotalText, String expectedFeeText) {
    List<OrderLine> lines = List.of(
        new OrderLine("BOOK", 1, new BigDecimal(subtotalText))
    );

    Quote quote = new QuoteCalculator().calculate(lines);

    assertEquals(0,
        new BigDecimal(expectedFeeText).compareTo(quote.shippingFee()));
}
```

Nếu mỗi trường hợp cần nhiều thuộc tính hoặc object lồng nhau, có thể dùng `@MethodSource` trả về các đối tượng test case có tên trường rõ ràng. Không nên nhét một JSON dài hoặc một chuỗi CSV khó đọc chỉ để tránh builder.

Ví dụ với một record mô tả kịch bản:

```java
record ShippingCase(
    String name,
    List<OrderLine> lines,
    BigDecimal expectedFee
) {}
```

`@MethodSource` có thể trả về các `ShippingCase` như `belowThreshold`, `atThreshold` và `aboveThreshold`. Tên trường hợp giúp báo cáo test dễ hiểu hơn, đặc biệt khi dữ liệu phức tạp.

## 14. Khi builder cần xác thực dữ liệu

Builder có thể bảo vệ các giả định của chính nó, nhưng không nên thay thế validation của sản phẩm. Có hai trách nhiệm khác nhau:

- **Validation của miền:** bảo đảm dữ liệu đầu vào thực tế tuân thủ hợp đồng khi ứng dụng chạy.
- **Validation của test builder:** giúp người viết test tránh vô tình tạo fixture sai cấu trúc hoặc thiếu trường nền.

Ví dụ, `build()` có thể kiểm tra builder đã có ID và khách hàng. Nhưng nếu test cần xác nhận hệ thống từ chối mã khách hàng rỗng, builder phải cho phép tạo request sai theo cách tường minh hoặc test trực tiếp constructor/validator. Không nên để builder âm thầm sửa dữ liệu sai thành dữ liệu hợp lệ, vì như vậy test không còn kiểm tra điều kiện ban đầu.

Tránh các hành vi như:

- Nếu số lượng bằng 0 thì tự đổi thành 1.
- Nếu tổng tiền âm thì tự đổi thành 0.
- Nếu thiếu ngày hết hạn thì tự dùng ngày mai.
- Nếu trạng thái null thì tự chuyển thành `CONFIRMED` mà không báo cho người viết test.

Những sửa chữa tự động này che mất lỗi trong phần Arrange. Nếu builder cần một giá trị mặc định, hãy khai báo nó rõ; nếu test truyền giá trị sai, hãy giữ nguyên hoặc báo lỗi theo mục tiêu test.

## 15. Tổ chức vị trí và phạm vi sử dụng builder

Giữ test data builder gần nhóm test sử dụng nó và tuân theo quy ước source set của dự án. Một số nguyên tắc:

- Builder chỉ dùng trong một lớp test có thể là private helper bên trong lớp đó.
- Builder được nhiều test trong cùng package sử dụng có thể đặt trong `src/test/java` cùng package hoặc thư mục fixture của test.
- Không đưa test builder vào mã production chỉ để tái sử dụng trong test.
- Tránh phụ thuộc chéo giữa fixture của các module test khác nhau nếu nó làm việc chạy test riêng trở nên khó khăn.
- Đặt tên có hậu tố `TestData`, `Mother`, `Fixture` hoặc `Builder` nhất quán với quy ước dự án.
- Giữ helper và builder nhỏ; loại bỏ phương thức không còn được sử dụng khi dọn dẹp test.

Nếu một fixture dùng chung cho unit test và integration test, hãy cân nhắc xem nó có kéo theo thư viện hoặc cấu hình hạ tầng không cần thiết hay không. Dữ liệu tạo object miền nên nhẹ và độc lập; dữ liệu khởi tạo database có thể thuộc một lớp fixture tích hợp riêng.

## 16. Những lỗi thường gặp khi xây test data builder

- **Giấu giá trị quyết định nhánh:** builder tự đặt tổng tiền ở ngưỡng hoặc trạng thái đã thanh toán khiến test không nói rõ điều kiện.
- **Dùng tên chung chung:** `defaultObject()` hoặc `sample()` không cho biết kịch bản đang được tạo.
- **Dùng trạng thái mutable dùng chung:** test sửa cùng một object khiến kết quả phụ thuộc thứ tự chạy.
- **Dùng dữ liệu ngẫu nhiên hoặc thời gian thật:** test khó tái hiện và khó đọc báo cáo.
- **Tạo builder cho object quá đơn giản:** thêm lớp và API mà không giảm độ phức tạp.
- **Builder thực hiện I/O:** dữ liệu test phụ thuộc database, mạng hoặc dịch vụ ngoài.
- **Builder tự sửa dữ liệu sai:** validation không được kiểm tra vì fixture đã âm thầm thay đổi đầu vào.
- **Một builder quản lý quá nhiều aggregate:** thay đổi ở một miền làm ảnh hưởng nhiều test không liên quan.
- **Dùng Object Mother cho mọi biến thể:** danh sách factory tăng nhanh và khó tìm; builder phù hợp hơn khi cần nhiều tổ hợp.
- **Không kiểm tra dữ liệu mặc định:** một thay đổi default có thể làm nhiều test thay đổi hành vi mà không thể hiện rõ trong diff của từng test.

## 17. Quy trình thiết kế builder theo TDD

Khi cần tạo bộ dựng dữ liệu mới, hãy làm theo từng bước:

1. **Viết test trước:** thể hiện hành vi và dữ liệu thực sự cần có.
2. **Bắt đầu với dữ liệu trực tiếp:** xác định phần chuẩn bị nào đang lặp hoặc làm test khó đọc.
3. **Rút phần nền thành helper:** chỉ gom những giá trị lặp lại và không phải điều kiện chính.
4. **Tạo builder khi có nhiều biến thể:** cung cấp các phương thức có tên thể hiện thuộc tính cần thay đổi.
5. **Đặt mặc định hợp lệ và tường minh:** ghi rõ giá trị nền ở một nơi, tránh dùng mặc định quyết định nhánh mà test đang kiểm tra.
6. **Tạo factory kịch bản khi có lặp lại thực sự:** đặt tên theo ngữ nghĩa như `anUnpaidOrder()` thay vì `sampleOrder()`.
7. **Kiểm tra tính độc lập:** mỗi lần gọi factory trả về object và collection mới; không chia sẻ trạng thái mutable.
8. **Đọc lại test như người review:** người đọc có thể nhận ra dữ liệu nào làm hành vi đạt hoặc thất bại mà không phải lần theo nhiều lớp helper không?

```mermaid
flowchart TD
    A[Viết test với dữ liệu trực tiếp] --> B{Phần chuẩn bị có lặp hoặc quá dài?}
    B -->|Không| C[Giữ dữ liệu inline]
    B -->|Có| D{Có nhiều thuộc tính cần tùy chỉnh?}
    D -->|Không| E[Tạo helper nhỏ có tên rõ]
    D -->|Có| F[Tạo test data builder]
    F --> G{Kịch bản dùng lại có ý nghĩa?}
    G -->|Có| H[Tạo scenario factory / Object Mother]
    G -->|Không| I[Dùng builder tại test]
    E --> J[Kiểm tra dữ liệu và tính độc lập]
    H --> J
    I --> J
    C --> J
```

## 18. Checklist review dữ liệu kiểm thử

Trước khi hoàn tất test hoặc builder, hãy kiểm tra:

- [ ] Tên test có mô tả hành vi và điều kiện chính không?
- [ ] Dữ liệu quyết định nhánh nghiệp vụ có hiện rõ trong test hoặc tên kịch bản không?
- [ ] Mặc định của builder có hợp lệ, ổn định và được khai báo dễ tìm không?
- [ ] Giá trị mặc định có vô tình làm test xanh hoặc đỏ mà người đọc không nhận ra không?
- [ ] Dữ liệu biên và dữ liệu không hợp lệ có được tạo tường minh không?
- [ ] Mỗi lần gọi builder có tạo object và collection mới không?
- [ ] Builder có tránh thời gian thực, UUID ngẫu nhiên và I/O không cần thiết không?
- [ ] Builder chỉ có những tùy chọn thực sự cần cho test không?
- [ ] Factory kịch bản có tên theo nghiệp vụ và được tái sử dụng có ý nghĩa không?
- [ ] Test có thể được hiểu mà không phải lần theo nhiều lớp helper không?

Bộ dựng dữ liệu tốt làm phần Arrange ngắn hơn mà vẫn giữ nguyên thông tin cần thiết để hiểu test. Hãy dùng mặc định cho dữ liệu nền, nêu tường minh các điều kiện ảnh hưởng đến hành vi và tạo factory có tên khi một kịch bản thực sự được tái sử dụng. Khi dữ liệu xác định, độc lập và dễ đọc, test sẽ trở thành ví dụ đáng tin cậy về cách hệ thống phải hoạt động và hỗ trợ vòng Red–Green–Refactor an toàn hơn.
