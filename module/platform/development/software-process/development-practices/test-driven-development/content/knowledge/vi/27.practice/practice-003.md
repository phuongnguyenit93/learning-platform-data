# Phát triển giá trị miền và máy trạng thái bằng chuỗi ví dụ

Khi mô hình hóa nghiệp vụ, có những quy tắc nằm trong chính giá trị dữ liệu và những quy tắc phụ thuộc vào trạng thái hiện tại của một đối tượng. Ví dụ, số tiền phải có đơn vị tiền tệ và độ chính xác phù hợp; một đơn hàng chỉ được giao sau khi đã thanh toán. Nếu chỉ kiểm tra từng phương thức riêng lẻ, ta có thể bỏ sót lỗi khi nhiều hành động được thực hiện nối tiếp nhau.

Bài thực hành này thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Mô-đun hướng dẫn thực hành Test-Driven Development theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn. Trong chương **Thực hành**, ta sẽ phát triển một giá trị miền `Money` bất biến và một máy trạng thái đơn hàng bằng các ví dụ nhỏ, sau đó kiểm tra cả chuỗi sự kiện hợp lệ lẫn chuỗi sự kiện bị từ chối.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Chuyển quy tắc nghiệp vụ thành ví dụ đầu vào, hành động và kết quả mong đợi.
- Thiết kế value object có tính bất biến, kiểm tra tính hợp lệ và định nghĩa equality theo giá trị.
- Bảo vệ quy tắc đơn vị tiền tệ và độ chính xác khi thực hiện phép toán.
- Mô hình hóa vòng đời đơn hàng bằng các trạng thái và chuyển trạng thái hợp lệ.
- Kiểm tra chuỗi sự kiện thay vì chỉ gọi từng phương thức độc lập.
- Dùng JUnit 5 để phát triển từng hành vi qua Red–Green–Refactor.

## 2. Bài toán và hợp đồng miền

Ta xây dựng hai thành phần:

- `Money`: value object biểu diễn một số tiền không âm cùng loại tiền tệ. Hai giá trị được xem là bằng nhau nếu có cùng số tiền sau chuẩn hóa theo độ chính xác của tiền tệ và cùng currency.
- `Order`: entity giữ trạng thái vòng đời đơn hàng và tổng tiền cần thanh toán. Các hành động `place`, `markPaid`, `ship`, `deliver` và `cancel` chỉ được phép ở những trạng thái đã quy định.

Quy tắc `Money` trong bài tập:

1. Số tiền không được âm.
2. Currency phải là mã tiền tệ ISO 4217 được Java nhận diện, ví dụ `USD`, `EUR` hoặc `VND`.
3. Số chữ số thập phân được chuẩn hóa theo `Currency.getDefaultFractionDigits()`. Nếu phần lẻ không thể biểu diễn chính xác ở độ chính xác đó, tạo giá trị phải thất bại; không âm thầm làm tròn.
4. Cộng hoặc trừ chỉ được thực hiện giữa hai giá trị cùng currency.
5. Phép trừ tạo ra số âm phải bị từ chối vì `Money` trong bài này chỉ biểu diễn số tiền không âm.
6. Giá trị là bất biến: sau khi tạo, amount và currency không thay đổi.

Quy tắc vòng đời đơn hàng:

| Trạng thái hiện tại | Sự kiện | Trạng thái tiếp theo | Điều kiện |
|---|---|---|---|
| `DRAFT` | `place` | `PLACED` | Không có điều kiện bổ sung |
| `DRAFT` | `cancel` | `CANCELLED` | Hủy trước khi đặt |
| `PLACED` | `markPaid(amount)` | `PAID` | Số tiền nhận được bằng tổng tiền đơn và cùng currency |
| `PLACED` | `cancel` | `CANCELLED` | Hủy trước khi thanh toán |
| `PAID` | `ship` | `SHIPPED` | Đơn đã thanh toán |
| `SHIPPED` | `deliver` | `DELIVERED` | Đơn đã được giao cho vận chuyển |

Các hành động không có trong bảng đều không hợp lệ và phải ném `IllegalStateException`. Nếu số tiền thanh toán khác tổng đơn hoặc sai currency, `markPaid` ném `IllegalArgumentException` và đơn vẫn ở `PLACED`. `DELIVERED` và `CANCELLED` là trạng thái kết thúc trong mô hình đơn giản này.

Bài tập không mô hình hóa hoàn tiền, giao hàng thất bại, giao một phần, thanh toán nhiều lần, nhiều loại tiền trong cùng một đơn hoặc lịch sử sự kiện bền vững. Những quy tắc đó cần mô hình và ví dụ riêng khi có yêu cầu.

## 3. Chuẩn bị Java và JUnit 5

Ví dụ dùng Java 17, Maven và JUnit 5. Cấu trúc thư mục:

```text
domain-tdd/
├── pom.xml
└── src/
    ├── main/java/com/example/orders/
    │   ├── Money.java
    │   ├── Order.java
    │   └── OrderStatus.java
    └── test/java/com/example/orders/
        ├── MoneyTest.java
        └── OrderTest.java
```

Phần cấu hình cần thiết trong `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
    </plugins>
</build>
```

Các phiên bản được ghim để minh họa một cấu hình có thể tái lập. Nếu dự án đã có dependency management, hãy dùng các phiên bản tương thích với cấu hình hiện tại. Chạy test bằng `mvn test` từ thư mục gốc.

## 4. Red–Green đầu tiên: hai số tiền cùng giá trị phải bằng nhau

Bắt đầu với hành vi cốt lõi của value object. `12.5 USD` và `12.50 USD` là cùng một giá trị tiền vì USD có hai chữ số thập phân. Test đầu tiên:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyTest {
    @Test
    void considersAmountsEqual_whenCurrencyAndValueAreEqual() {
        Money first = Money.of("12.5", "USD");
        Money second = Money.of("12.50", "USD");

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }
}
```

Expected được xác định từ quy tắc miền: cả hai biểu diễn có cùng giá trị số và cùng currency. Chạy `mvn test`. Lần đầu có thể gặp lỗi biên dịch vì `Money` chưa tồn tại; tạo khung lớp và factory để test biên dịch, sau đó chạy lại để quan sát assertion thất bại nếu equality chưa được cài đặt.

Trong bước Green, triển khai `Money` dưới dạng Java record. Record cung cấp equality và hash code theo các component; constructor chuẩn hóa amount về đúng scale của currency để hai cách viết tương đương trở thành cùng một biểu diễn.

```java
package com.example.orders;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException("Unsupported currency precision");
        }

        try {
            amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException exception) {
            throw new IllegalArgumentException(
                    "Amount exceeds the precision allowed by its currency", exception);
        }

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Money amount must not be negative");
        }
    }

    public static Money of(String amount, String currencyCode) {
        return new Money(
                new BigDecimal(amount),
                Currency.getInstance(currencyCode));
    }
}
```

`RoundingMode.UNNECESSARY` yêu cầu phép đổi scale phải chính xác. Với USD, `12.5` được chuẩn hóa thành `12.50`; `12.345` bị từ chối vì cần làm tròn mới biểu diễn được bằng hai chữ số thập phân. Với VND, currency thường có scale bằng 0. Cách này giúp quy tắc precision rõ ràng thay vì âm thầm thay đổi giá trị người dùng cung cấp.

Chạy lại test và xác nhận nó xanh. Đây là vòng TDD đầu tiên: test diễn tả equality theo giá trị, implementation chuẩn hóa biểu diễn, rồi test xác nhận hành vi.

## 5. Mở rộng value object bằng các ví dụ số học

Khi equality đã được bảo vệ, bổ sung phép cộng. Hai số tiền chỉ cộng được khi currency giống nhau. Thêm test vào `MoneyTest`:

```java
@Test
void addsAmounts_whenCurrenciesMatch() {
    Money first = Money.of("10.25", "USD");
    Money second = Money.of("2.50", "USD");

    assertEquals(Money.of("12.75", "USD"), first.add(second));
}

@Test
void rejectsAddition_whenCurrenciesDiffer() {
    Money dollars = Money.of("10.00", "USD");
    Money euros = Money.of("2.00", "EUR");

    assertThrows(IllegalArgumentException.class, () -> dollars.add(euros));
}
```

Test đầu xác nhận phép cộng tạo ra một giá trị mới đúng. Test thứ hai xác nhận không thể cộng USD với EUR chỉ vì cả hai có cùng con số. Thêm import `assertThrows` ở đầu file nếu chưa có.

Các test cho giá trị âm và precision cũng dùng `assertThrows`; giữ import static này một lần ở đầu `MoneyTest.java`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
```

Triển khai hai phương thức:

```java
public Money add(Money other) {
    requireSameCurrency(other);
    return new Money(amount.add(other.amount), currency);
}

public Money subtract(Money other) {
    requireSameCurrency(other);
    return new Money(amount.subtract(other.amount), currency);
}

private void requireSameCurrency(Money other) {
    Objects.requireNonNull(other, "other");
    if (!currency.equals(other.currency)) {
        throw new IllegalArgumentException("Currencies must match");
    }
}
```

Constructor của `Money` đã bảo đảm amount không âm. Do đó, nếu phép trừ tạo kết quả âm, constructor từ chối kết quả đó. Có thể làm thông báo lỗi chuyên biệt hơn bằng cách kiểm tra trước phép trừ; điều quan trọng là hợp đồng phải rõ và test bảo vệ nó.

Thêm test cho các trường hợp biên:

```java
@Test
void rejectsNegativeAmount() {
    assertThrows(IllegalArgumentException.class,
            () -> Money.of("-0.01", "USD"));
}

@Test
void rejectsPrecisionBeyondCurrencyScale() {
    assertThrows(IllegalArgumentException.class,
            () -> Money.of("1.234", "USD"));
}

@Test
void rejectsSubtractionThatWouldCreateNegativeMoney() {
    Money smaller = Money.of("3.00", "USD");
    Money larger = Money.of("5.00", "USD");

    assertThrows(IllegalArgumentException.class, () -> smaller.subtract(larger));
}
```

Những test này thể hiện rõ miền giá trị của `Money`. Không thêm quy tắc tự động làm tròn phần dư hoặc đổi currency; nếu nghiệp vụ cần quy đổi ngoại tệ, đó là một dịch vụ riêng có tỷ giá, thời điểm hiệu lực và quy tắc làm tròn được xác định.

## 6. Refactor value object và hiểu equality theo giá trị

Sau khi test xanh, xem lại `Money`:

- `Money` bất biến vì record và `BigDecimal`, `Currency` đều là các đối tượng bất biến.
- Equality và hash code dựa trên amount đã chuẩn hóa cùng currency.
- Factory `of` nhận chuỗi để tránh đưa sai số nhị phân của `double` vào `BigDecimal`.
- Phép cộng/trừ tạo giá trị mới, không thay đổi đối tượng ban đầu.
- Currency mismatch được phát hiện ngay tại phép toán.

Có thể bổ sung test xác nhận hai currency khác nhau không bằng nhau:

```java
@Test
void considersDifferentCurrenciesUnequal_evenWhenAmountsMatch() {
    assertNotEquals(Money.of("10.00", "USD"), Money.of("10.00", "EUR"));
}
```

Không nên dùng `double` làm component của value object tiền. `BigDecimal.equals` có xét scale, nhưng constructor đã chuẩn hóa scale theo currency nên các giá trị có cùng ý nghĩa được biểu diễn nhất quán. Nếu thiết kế khác không chuẩn hóa scale, cần quyết định equality theo `compareTo` hay theo biểu diễn và kiểm tra cả `hashCode` tương ứng.

Test so sánh hai currency khác nhau cần thêm import static sau vào `MoneyTest.java`:

```java
import static org.junit.jupiter.api.Assertions.assertNotEquals;
```

Toàn bộ `Money.java` sau khi hoàn thành các vòng TDD có thể được ghép lại như sau:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException("Unsupported currency precision");
        }

        try {
            amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException exception) {
            throw new IllegalArgumentException(
                    "Amount exceeds the precision allowed by its currency", exception);
        }

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Money amount must not be negative");
        }
    }

    public static Money of(String amount, String currencyCode) {
        return new Money(new BigDecimal(amount), Currency.getInstance(currencyCode));
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currencies must match");
        }
    }
}
```

## 7. Red: mô tả trạng thái ban đầu của đơn hàng

Chuyển sang entity `Order`. Khác với value object, entity có identity và trạng thái thay đổi theo thời gian. Một đơn mới phải bắt đầu ở `DRAFT`.

Tạo enum `OrderStatus.java`:

```java
package com.example.orders;

public enum OrderStatus {
    DRAFT,
    PLACED,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

Test đầu tiên cho trạng thái ban đầu:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderTest {
    @Test
    void startsInDraftState() {
        Order order = new Order(Money.of("25.00", "USD"));

        assertEquals(OrderStatus.DRAFT, order.status());
    }
}
```

Chạy test để thấy thiếu `Order` hoặc trạng thái chưa đúng. Tạo constructor nhận tổng tiền và trạng thái ban đầu `DRAFT`. Không cần database, đồng hồ hoặc test double vì hành vi hiện tại chỉ là logic miền thuần túy.

## 8. Thêm chuyển trạng thái đầu tiên: DRAFT sang PLACED

Test tiếp theo mô tả một sự kiện đặt hàng hợp lệ:

```java
@Test
void movesToPlaced_whenDraftOrderIsPlaced() {
    Order order = new Order(Money.of("25.00", "USD"));

    order.place();

    assertEquals(OrderStatus.PLACED, order.status());
}
```

Implementation tối thiểu:

```java
public void place() {
    requireStatus(OrderStatus.DRAFT, "place");
    status = OrderStatus.PLACED;
}
```

Phương thức `requireStatus` sẽ được thêm khi có test cho chuyển trạng thái sai. Trong vòng đầu tiên, có thể viết điều kiện trực tiếp; sau đó refactor phần kiểm tra dùng chung.

## 9. Xây dựng chuỗi sự kiện hợp lệ

Máy trạng thái được hiểu rõ hơn qua một chuỗi sự kiện hoàn chỉnh. Với đơn hàng đã đặt, thanh toán đủ số tiền, giao cho vận chuyển và xác nhận đã giao, trạng thái phải tiến triển theo đúng thứ tự:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PLACED: place
    DRAFT --> CANCELLED: cancel
    PLACED --> PAID: markPaid(total)
    PLACED --> CANCELLED: cancel
    PAID --> SHIPPED: ship
    SHIPPED --> DELIVERED: deliver
    DELIVERED --> [*]
    CANCELLED --> [*]
```

Viết test chuỗi sự kiện trước khi hoàn thiện toàn bộ implementation:

```java
@Test
void completesOrderThroughValidEventSequence() {
    Money total = Money.of("125.00", "USD");
    Order order = new Order(total);

    order.place();
    assertEquals(OrderStatus.PLACED, order.status());

    order.markPaid(Money.of("125.00", "USD"));
    assertEquals(OrderStatus.PAID, order.status());

    order.ship();
    assertEquals(OrderStatus.SHIPPED, order.status());

    order.deliver();
    assertEquals(OrderStatus.DELIVERED, order.status());
}
```

Test này xác nhận cả thứ tự lẫn trạng thái sau mỗi sự kiện. Nếu chỉ kiểm tra trạng thái cuối, một implementation có thể nhảy thẳng từ `DRAFT` sang `DELIVERED` mà test vẫn xanh. Assertion ở các điểm trung gian làm rõ chuỗi chuyển trạng thái được yêu cầu.

## 10. Kiểm tra điều kiện thanh toán

Đơn chỉ chuyển từ `PLACED` sang `PAID` khi số tiền thanh toán bằng tổng đơn. Viết test cho thanh toán chính xác:

```java
@Test
void becomesPaid_whenExactOrderTotalIsReceived() {
    Money total = Money.of("125.00", "USD");
    Order order = new Order(total);
    order.place();

    order.markPaid(Money.of("125.00", "USD"));

    assertEquals(OrderStatus.PAID, order.status());
}
```

Thêm test cho số tiền thiếu hoặc khác currency:

```java
@Test
void rejectsPaymentWithDifferentAmount_andKeepsOrderPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));
    order.place();

    assertThrows(IllegalArgumentException.class,
            () -> order.markPaid(Money.of("124.99", "USD")));

    assertEquals(OrderStatus.PLACED, order.status());
}

@Test
void rejectsPaymentInDifferentCurrency_andKeepsOrderPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));
    order.place();

    assertThrows(IllegalArgumentException.class,
            () -> order.markPaid(Money.of("125.00", "EUR")));

    assertEquals(OrderStatus.PLACED, order.status());
}
```

Các test xác nhận một thuộc tính quan trọng của state machine: nếu một sự kiện bị từ chối, trạng thái không được thay đổi một phần. Kiểm tra trạng thái sau ngoại lệ giúp phát hiện implementation cập nhật `PAID` trước khi xác thực số tiền.

## 11. Từ chối sự kiện sai thứ tự

Một đơn không thể giao cho vận chuyển trước khi thanh toán. Viết test cho chuỗi sai:

```java
@Test
void rejectsShippingBeforePayment_andKeepsOrderPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));
    order.place();

    assertThrows(IllegalStateException.class, order::ship);

    assertEquals(OrderStatus.PLACED, order.status());
}
```

Test khác kiểm tra không thể thanh toán trước khi đặt:

```java
@Test
void rejectsPaymentBeforeOrderIsPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));

    assertThrows(IllegalStateException.class,
            () -> order.markPaid(Money.of("125.00", "USD")));

    assertEquals(OrderStatus.DRAFT, order.status());
}
```

Các hành động `ship` và `deliver` cần kiểm tra trạng thái trước khi cập nhật. Không nên dùng một setter công khai `setStatus` vì nó cho phép caller bỏ qua các quy tắc chuyển trạng thái. Entity nên cung cấp các hành động miền có tên theo sự kiện và tự bảo vệ bất biến của mình.

## 12. Hủy đơn và trạng thái kết thúc

Theo hợp đồng bài tập, đơn có thể hủy khi còn `DRAFT` hoặc `PLACED`. Sau khi thanh toán, thao tác hủy không còn hợp lệ trong mô hình này; quy trình hoàn tiền nằm ngoài phạm vi.

Test cho hủy trước khi đặt:

```java
@Test
void canCancelDraftOrder() {
    Order order = new Order(Money.of("25.00", "USD"));

    order.cancel();

    assertEquals(OrderStatus.CANCELLED, order.status());
}
```

Test cho hủy sau khi đặt nhưng trước thanh toán:

```java
@Test
void canCancelPlacedOrderBeforePayment() {
    Order order = new Order(Money.of("25.00", "USD"));
    order.place();

    order.cancel();

    assertEquals(OrderStatus.CANCELLED, order.status());
}
```

Test xác nhận đơn đã thanh toán không thể hủy bằng thao tác này:

```java
@Test
void rejectsCancellationAfterPayment() {
    Order order = new Order(Money.of("25.00", "USD"));
    order.place();
    order.markPaid(Money.of("25.00", "USD"));

    assertThrows(IllegalStateException.class, order::cancel);

    assertEquals(OrderStatus.PAID, order.status());
}
```

`CANCELLED` và `DELIVERED` là trạng thái kết thúc. Các sự kiện khác sau khi vào hai trạng thái này đều bị từ chối. Có thể thêm test riêng cho `cancel` lần hai hoặc `ship` sau khi đã hủy để bảo đảm không có đường chuyển tiếp ngoài bảng.

## 13. Hoàn thiện implementation của Order

Sau khi các test dẫn dắt từng hành vi, implementation có thể được gom lại như sau. `Order.java`:

```java
package com.example.orders;

import java.util.Objects;

public final class Order {
    private final Money total;
    private OrderStatus status;

    public Order(Money total) {
        this.total = Objects.requireNonNull(total, "total");
        this.status = OrderStatus.DRAFT;
    }

    public Money total() {
        return total;
    }

    public OrderStatus status() {
        return status;
    }

    public void place() {
        requireStatus(OrderStatus.DRAFT, "place");
        status = OrderStatus.PLACED;
    }

    public void markPaid(Money paidAmount) {
        requireStatus(OrderStatus.PLACED, "markPaid");
        Objects.requireNonNull(paidAmount, "paidAmount");
        if (!total.equals(paidAmount)) {
            throw new IllegalArgumentException(
                    "Paid amount must equal the order total");
        }
        status = OrderStatus.PAID;
    }

    public void ship() {
        requireStatus(OrderStatus.PAID, "ship");
        status = OrderStatus.SHIPPED;
    }

    public void deliver() {
        requireStatus(OrderStatus.SHIPPED, "deliver");
        status = OrderStatus.DELIVERED;
    }

    public void cancel() {
        if (status != OrderStatus.DRAFT && status != OrderStatus.PLACED) {
            throw new IllegalStateException(
                    "Cannot cancel an order in state " + status);
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected, String action) {
        if (status != expected) {
            throw new IllegalStateException(
                    "Cannot " + action + " an order in state " + status);
        }
    }
}
```

`OrderStatus.java` đã được định nghĩa ở phần trước. `Money.java` là value object đã phát triển trong các vòng TDD đầu. Tất cả thay đổi trạng thái được thực hiện sau khi kiểm tra điều kiện, vì vậy một sự kiện không hợp lệ không làm entity rơi vào trạng thái dở dang.

## 14. Kiểm thử chuỗi sự kiện bằng bảng ví dụ

Khi máy trạng thái có nhiều trạng thái, hãy lập bảng chuỗi sự kiện trước khi thêm test. Bảng giúp nhìn ra cả đường đi hợp lệ lẫn sự kiện phải bị từ chối.

| Chuỗi sự kiện | Kết quả mong đợi | Lý do |
|---|---|---|
| Tạo đơn | `DRAFT` | Trạng thái ban đầu |
| `place` | `PLACED` | Chỉ draft mới được đặt |
| `place → markPaid(total)` | `PAID` | Đã đặt và thanh toán đủ |
| `place → markPaid(total) → ship` | `SHIPPED` | Chỉ đơn đã thanh toán mới được ship |
| `place → markPaid(total) → ship → deliver` | `DELIVERED` | Hoàn tất chuỗi hợp lệ |
| `cancel` khi draft | `CANCELLED` | Được hủy trước khi đặt |
| `place → cancel` | `CANCELLED` | Được hủy trước khi thanh toán |
| `ship` khi draft | Ngoại lệ, vẫn `DRAFT` | Sai thứ tự sự kiện |
| `place → ship` | Ngoại lệ, vẫn `PLACED` | Chưa thanh toán |
| `place → markPaid(sai số tiền)` | Ngoại lệ, vẫn `PLACED` | Vi phạm điều kiện thanh toán |
| `place → markPaid(total) → cancel` | Ngoại lệ, vẫn `PAID` | Hủy sau thanh toán nằm ngoài hợp đồng |

Có thể dùng một test tham số hóa nếu nhiều chuỗi có cùng cấu trúc, nhưng không nên nhồi tất cả sự kiện vào một chuỗi duy nhất. Test riêng với tên rõ thường dễ chẩn đoán hơn khi một chuyển trạng thái bị lỗi.

## 15. Tổ chức test để phản ánh mô hình miền

Tách test theo khái niệm giúp người đọc định vị hành vi:

- `MoneyTest`: equality, hash code, precision, currency, cộng, trừ và miền giá trị.
- `OrderTest`: trạng thái ban đầu, chuyển trạng thái hợp lệ, chuyển trạng thái bị từ chối và điều kiện thanh toán.
- Nếu sau này có một policy quyết định khả năng hủy hoặc giao hàng, tạo test riêng cho policy đó thay vì làm `OrderTest` chứa mọi quy tắc hệ thống.

Các test nên tự tạo fixture của mình. Có thể dùng factory nhỏ như `anOrderWithTotal(...)` nếu việc tạo đơn lặp lại nhiều lần, nhưng helper không nên tự gọi `place()` hoặc `markPaid()` mà không thể hiện rõ trạng thái ban đầu. Trạng thái quan trọng cần được nhìn thấy ngay trong test.

Với JUnit 5, `@BeforeEach` có thể tạo fixture dùng chung cho từng test, nhưng tránh đặt chuỗi nghiệp vụ dài trong `setUp`. Người đọc cần biết test bắt đầu ở trạng thái nào và sự kiện nào được thực hiện trong chính phương thức test.

## 16. Những lỗi thường gặp khi phát triển value object và state machine

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng `double` cho tiền | Sai số biểu diễn có thể ảnh hưởng equality và phép tính | Dùng `BigDecimal` hoặc số nguyên đơn vị nhỏ nhất |
| Không đưa currency vào equality | USD và EUR có thể bị xem là cùng giá trị | Equality phải xét cả amount và currency |
| Âm thầm làm tròn khi tạo Money | Dữ liệu đầu vào bị thay đổi ngoài ý muốn | Từ chối precision vượt quy tắc hoặc quy định rounding rõ ràng |
| Cho phép sửa amount sau khi tạo | Value object mất tính bất biến | Dùng record hoặc lớp immutable |
| Cung cấp setter trạng thái công khai | Caller có thể bỏ qua transition hợp lệ | Dùng phương thức hành động miền và kiểm tra trạng thái trước khi đổi |
| Chỉ test trạng thái cuối | Có thể bỏ sót chuyển trạng thái trung gian sai | Assertion sau từng sự kiện trong chuỗi |
| Cập nhật trạng thái trước khi xác thực | Ngoại lệ xảy ra nhưng entity đã đổi trạng thái | Kiểm tra mọi điều kiện trước khi gán trạng thái mới |
| Cho phép sự kiện lặp không chủ đích | Một sự kiện có thể thực hiện nhiều lần trái hợp đồng | Xác định rõ idempotency hoặc từ chối transition lặp |
| Dùng test phụ thuộc thứ tự | Test riêng lẻ thất bại hoặc chạy song song không ổn định | Tạo entity mới trong từng test |

## 17. Quy trình Red–Green–Refactor cho chuỗi ví dụ

Áp dụng trình tự sau cho từng quy tắc:

1. **Chọn một ví dụ nhỏ:** ví dụ hai số tiền cùng currency phải cộng được, hoặc đơn ở `PLACED` phải chuyển sang `PAID` khi nhận đúng số tiền.
2. **Ghi expected độc lập:** xác định kết quả từ hợp đồng miền, không gọi implementation để tạo expected.
3. **Red:** viết test và chạy để xác nhận test thất bại vì hành vi chưa có hoặc đang sai.
4. **Green:** triển khai phần tối thiểu để test đạt; tránh thêm các trạng thái hoặc quy tắc chưa được yêu cầu.
5. **Refactor:** chuẩn hóa tên, gom logic kiểm tra trạng thái hoặc đơn giản hóa fixture trong khi test vẫn xanh.
6. **Thêm ví dụ phân biệt:** giá trị biên, currency khác, sự kiện sai thứ tự hoặc chuỗi kết thúc.
7. **Chạy hồi quy:** chạy toàn bộ test `MoneyTest` và `OrderTest` sau thay đổi để bảo vệ các hành vi đã có.

Với máy trạng thái, mỗi test mới nên trả lời được một câu hỏi: trạng thái nào đang có, sự kiện nào được gửi, điều kiện nào phải thỏa và trạng thái nào xuất hiện sau đó? Cấu trúc này giúp test đọc như một ví dụ nghiệp vụ.

## 18. Bài tập mở rộng

Khi đã hoàn thành mô hình cơ bản, tiếp tục bằng những yêu cầu sau. Mỗi yêu cầu cần có ví dụ và expected trước khi sửa mã:

1. Thêm trạng thái `REFUNDED` và quy tắc hoàn tiền chỉ áp dụng cho đơn `PAID` hoặc `SHIPPED`. Làm rõ liệu đơn đã giao có được hoàn hay không.
2. Thêm sự kiện `failDelivery` để chuyển `SHIPPED` sang `DELIVERY_FAILED`, rồi xác định có được giao lại hay hủy không.
3. Thêm `Money.multiply(quantity)` hoặc `Money.applyRate(rate)` với quy tắc làm tròn được xác nhận.
4. Thêm so sánh hai `Money` cùng currency; từ chối so sánh khác currency.
5. Viết test cho sự kiện lặp như `place` hai lần hoặc `deliver` hai lần và xác định hợp đồng là từ chối hay idempotent.
6. Biểu diễn chuỗi sự kiện bằng một bảng dữ liệu để chạy nhiều kịch bản hợp lệ và không hợp lệ qua `@MethodSource`.

Không tự chọn chính sách nghiệp vụ cho các trường hợp mở rộng. Ví dụ, chính sách hoàn tiền có thể phụ thuộc nhà cung cấp thanh toán, trạng thái giao hàng hoặc thời hạn; cần yêu cầu rõ trước khi viết test.

## 19. Checklist hoàn thành bài thực hành

- [ ] `Money` là value object bất biến và equality xét amount cùng currency.
- [ ] Amount được chuẩn hóa theo precision của currency và không bị làm tròn ngầm.
- [ ] Cộng/trừ khác currency bị từ chối.
- [ ] Giá trị âm và phép trừ tạo kết quả âm bị từ chối theo hợp đồng bài tập.
- [ ] Đơn hàng bắt đầu ở `DRAFT`.
- [ ] Chuỗi `place → markPaid → ship → deliver` tạo đúng trạng thái sau mỗi sự kiện.
- [ ] Thanh toán sai số tiền hoặc sai currency không làm đổi trạng thái.
- [ ] Sự kiện sai thứ tự bị từ chối và giữ nguyên trạng thái trước đó.
- [ ] Hủy đơn chỉ được phép ở `DRAFT` hoặc `PLACED`.
- [ ] Test độc lập, expected rõ ràng và chạy bằng JUnit 5.
- [ ] Đã refactor sau khi test xanh và chạy lại bộ test hồi quy.

## 20. Kết luận

Phát triển value object và state machine bằng chuỗi ví dụ giúp chuyển quy tắc miền thành những hành vi có thể kiểm chứng. `Money` bảo vệ ý nghĩa của số tiền, currency và precision; `Order` bảo vệ thứ tự sự kiện trong vòng đời đơn hàng. Khi bắt đầu bằng các ví dụ nhỏ, kiểm tra cả trạng thái trung gian và giữ nguyên trạng thái sau sự kiện bị từ chối, TDD giúp phát hiện lỗi miền sớm và tạo một mô hình dễ hiểu. Lặp lại Red–Green–Refactor cho từng quy tắc giúp thiết kế phát triển từ yêu cầu thực tế thay vì thêm cấu trúc phỏng đoán.
