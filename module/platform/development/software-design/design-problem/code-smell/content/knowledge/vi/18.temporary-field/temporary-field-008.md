# Tránh đưa mọi biến trung gian vào trường của lớp để thuận tiện truyền dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **Temporary Field (trường tạm thời)** là dấu hiệu thiết kế khi một field chỉ có ý nghĩa trong một phần nhỏ vòng đời đối tượng hoặc chỉ để nối dữ liệu giữa các bước tính.
- Phân biệt **biến cục bộ, tham số, kết quả trả về, value object, trường trạng thái nghiệp vụ** và **trường lưu kết quả tạm** theo vòng đời và chủ sở hữu.
- Nhận ra rủi ro của cách “đưa các biến trung gian thành field cho dễ gọi helper”: **phụ thuộc ngầm, trạng thái không hợp lệ, dữ liệu cũ, tái nhập (reentrancy) và cạnh tranh giữa các request**.
- Biết cách dùng **Extract Method với tham số vừa đủ, Introduce Parameter Object, Split Variable, Replace Temp with Query, Extract Class / Method Object** đúng ngữ cảnh.
- Kiểm chứng cải thiện bằng **test hành vi, caller, ma trận đọc/ghi field, lịch sử thay đổi và chỉ số**, không xóa field hay tạo wrapper một cách máy móc.
- Chọn **điểm dừng**: dữ liệu trung gian nằm trong phạm vi nhỏ đủ để hiểu, những trạng thái cần tồn tại lâu vẫn có owner và hợp đồng rõ ràng.

## 1. Temporary Field là gì?

Một **field** là dữ liệu lưu trong một đối tượng (hoặc lớp nếu là `static`). Một **biến cục bộ** chỉ tồn tại trong phạm vi thực thi của hàm hoặc khối tương ứng.

Ví dụ một phép tính:

```java
long discountVnd = subtotalVnd / 10L;
long discountedSubtotalVnd = subtotalVnd - discountVnd;
long payableVnd = discountedSubtotalVnd + shippingFeeVnd;
```

Ba giá trị trên có **ý nghĩa trung gian của một lần tính**. Việc dùng biến cục bộ thường rất tự nhiên.

**Temporary Field** trở thành code smell đáng điều tra khi người thiết kế lưu những giá trị chỉ cần trong một phép tính hoặc một giai đoạn ngắn vào **field sống lâu hơn phép tính**:

```java
final class QuoteCalculator {
    private long discountVnd;
    private long discountedSubtotalVnd;
    private long shippingFeeVnd;
    private long payableVnd;

    // Các field chỉ được gán khi tính một báo giá.
}
```

Một object có thể tồn tại suốt vòng đời ứng dụng, nhưng `discountVnd` chỉ có ý nghĩa cho **một yêu cầu báo giá**. Trước lần báo giá đầu tiên, các field có giá trị mặc định `0`; giữa hai bước tính, chúng có thể chỉ được cập nhật **một phần**; sau khi tính xong, chúng có thể giữ **kết quả của yêu cầu trước**.

Câu hỏi không phải “Có field nào được dùng ít lần?” mà là:

> **Dữ liệu này là trạng thái thật của đối tượng, hay chỉ là kết quả tạm của một thao tác mà ta đã nâng phạm vi lên quá rộng?**

### Một phân biệt quan trọng

Không phải mọi field được dùng trong vài phương thức đều là smell:

- `Order.status` biểu thị **trạng thái vòng đời của đơn hàng** có danh tính và chuyển trạng thái hợp lệ.
- `Parser.cursor` có thể biểu thị **vị trí đang đọc trong một phiên parse có vòng đời rõ**.
- `ShoppingCart.lines` có thể biểu thị **nội dung giỏ đang chỉnh sửa** mà giỏ hàng sở hữu.
- `QuoteCalculator.discountVnd` chỉ để một helper khác đọc kết quả của phép tính hiện tại, dù không có lý do cần lưu sau khi trả kết quả.

Ba trường hợp đầu có thể cần thiết; trường hợp cuối đáng xem xét.

## 2. Vì sao người phát triển thường tạo Temporary Field?

Một lý do phổ biến là **muốn chia Long Method thành nhiều phương thức nhưng ngại truyền dữ liệu qua tham số**.

Trước khi tách:

```java
Quote quote(QuoteRequest request) {
    long discountVnd = calculateDiscount(request);
    long discountedSubtotalVnd = request.subtotalVnd() - discountVnd;
    long shippingFeeVnd =
        calculateShippingFee(discountedSubtotalVnd, request.zone());
    long payableVnd = discountedSubtotalVnd + shippingFeeVnd;

    return new Quote(discountVnd, shippingFeeVnd, payableVnd);
}
```

Một refactoring thiếu cân nhắc có thể biến các biến cục bộ thành field để helper “tự đọc”:

```java
private QuoteRequest request;
private long discountVnd;
private long discountedSubtotalVnd;
private long shippingFeeVnd;

void calculateDiscount() {
    discountVnd = /* đọc request */;
}

void calculateShippingFee() {
    shippingFeeVnd = /* đọc discountedSubtotalVnd và request */;
}
```

Nhìn bề ngoài, từng helper không có tham số, trông “gọn”. Nhưng để hiểu `calculateShippingFee()`, người đọc phải biết rằng **caller đã gán `request` và chạy `calculateDiscount()` trước**.

Thiết kế đã đổi **sự phụ thuộc dữ liệu hiển thị trên chữ ký** thành **phụ thuộc ngầm vào thứ tự thao tác và trạng thái của object**.

### Dấu hiệu “một field chỉ tồn tại để chuyển dữ liệu”

- Field được gán trong bước A và đọc trong bước B, nhưng không có ý nghĩa sau khi tác vụ hoàn tất.
- Một getter chỉ dùng được sau khi gọi `prepare()` hoặc `calculate()`.
- Một field mang tên `temp`, `currentValue`, `workingTotal`, `result` nhưng **không có hợp đồng vòng đời**.
- Phương thức phải đặt lại nhiều field về `null` hoặc `0` trước khi chạy.
- Nhiều helper không có tham số chỉ vì cùng truy cập một tập field mutable.
- Test phải gọi theo đúng một thứ tự phương thức để tránh `NullPointerException` hoặc đọc dữ liệu cũ.

Các dấu hiệu này là **điểm khởi đầu**, không phải bằng chứng rằng mọi field nên chuyển thành local. Cần đọc ngữ nghĩa và chủ sở hữu trước.

## 3. Phạm vi biến càng rộng, nghĩa vụ càng lớn

Cùng một giá trị có thể được lưu ở nhiều phạm vi. Mỗi lần mở rộng phạm vi, nhiều đoạn mã hoặc nhiều thời điểm có thể quan sát nó hơn.

| Vị trí lưu | Vòng đời thường gặp | Ai có thể đọc/ghi? | Câu hỏi kiểm chứng |
| --- | --- | --- | --- |
| **Biến cục bộ** trong một hàm | Một lần gọi, một khối | Phần mã trong scope | Có cần tồn tại ngoài phép tính không? |
| **Tham số và kết quả trả về** | Qua ranh giới một lời gọi | Caller/callee theo hợp đồng | Có truyền đúng dữ liệu cần thiết không? |
| **Value object bất biến** | Trong một quy trình hoặc lâu hơn | Có thể chia sẻ để đọc | Các trường có cùng ý nghĩa và bất biến không? |
| **Field instance** | Vòng đời đối tượng | Các method và alias đến object | Field là trạng thái thật hay scratch data? |
| **Field trong object dùng chung** | Qua nhiều request | Các luồng có cùng tham chiếu | Có reentrancy hoặc race condition không? |
| **`static` mutable field** | Vòng đời classloader/process | Nhiều đối tượng và test | Ai là owner, ai được ghi và khi nào? |
| **Database/shared service** | Xuyên tiến trình/giao dịch | Nhiều worker hoặc hệ thống | Cần transaction, version, idempotency ra sao? |

**Thu hẹp scope** giúp giảm số người có thể phụ thuộc vào giá trị. Nhưng không phải vì thế phải đưa tất cả về local: một trạng thái có danh tính, thời gian sống và bất biến riêng vẫn cần owner phù hợp.

### Hai câu hỏi phân tích

1. **Có nên tồn tại sau khi phương thức trả về không?** Nếu không, local hoặc object tính toán ngắn hạn thường đáng cân nhắc.
2. **Có được phép có hai phép tính đồng thời trên cùng một instance không?** Nếu có, field trung gian theo lần gọi đặc biệt rủi ro.

## 4. Ví dụ xuyên suốt: các bước tính báo giá bị chuyển thành field

Giả sử hệ thống có quy tắc *minh họa*:

- Khách hàng thành viên được giảm **10%** trên tổng tiền hàng.
- Tiền giảm được tính bằng **chia nguyên cho 10**, làm tròn xuống đơn vị VND.
- Phí vận chuyển được quyết định theo **tổng tiền sau giảm**.
- Tổng sau giảm từ **500.000đ trở lên** được miễn phí vận chuyển.
- Nếu chưa miễn phí: vùng **LOCAL** chịu **20.000đ**, vùng **OTHER** chịu **35.000đ**.
- Tổng tiền đầu vào không âm; không tính thuế hay phí phát sinh khác.

Các con số phục vụ bài học, không đại diện chính sách chung. Trong hệ thống thật cần xác nhận quy tắc giảm giá, thời điểm chốt tiền, định nghĩa vùng và cách tính thuế.

### 4.1. Định nghĩa đầu vào và kết quả

Các kiểu sau giúp ví dụ rõ ngữ nghĩa (Java 17):

```java
import java.util.Objects;

enum DeliveryZone {
    LOCAL,
    OTHER
}

record QuoteRequest(
    long subtotalVnd,
    boolean loyaltyMember,
    DeliveryZone zone
) {
    QuoteRequest {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(zone, "zone");
    }
}

record QuoteResult(
    long subtotalVnd,
    long discountVnd,
    long shippingFeeVnd,
    long payableVnd
) {}
```

Ở đây `loyaltyMember` là **dữ liệu về tư cách hội viên**, không phải một cờ yêu cầu hàm chạy hai hành động độc lập. Nếu hội viên có nhiều hạng và quy tắc, mô hình có thể cần thay đổi.

### 4.2. Thiết kế trước: field trung gian của `QuoteCalculator`

```java
final class QuoteCalculator {
    private QuoteRequest currentRequest;
    private long discountVnd;
    private long discountedSubtotalVnd;
    private long shippingFeeVnd;
    private long payableVnd;

    QuoteResult quote(QuoteRequest request) {
        currentRequest = request;

        calculateDiscount();
        calculateDiscountedSubtotal();
        calculateShippingFee();
        calculatePayable();

        return new QuoteResult(
            currentRequest.subtotalVnd(),
            discountVnd,
            shippingFeeVnd,
            payableVnd
        );
    }

    private void calculateDiscount() {
        discountVnd = currentRequest.loyaltyMember()
            ? currentRequest.subtotalVnd() / 10L
            : 0L;
    }

    private void calculateDiscountedSubtotal() {
        discountedSubtotalVnd =
            currentRequest.subtotalVnd() - discountVnd;
    }

    private void calculateShippingFee() {
        if (discountedSubtotalVnd >= 500_000L) {
            shippingFeeVnd = 0L;
        } else {
            shippingFeeVnd = currentRequest.zone() == DeliveryZone.LOCAL
                ? 20_000L
                : 35_000L;
        }
    }

    private void calculatePayable() {
        payableVnd = Math.addExact(
            discountedSubtotalVnd,
            shippingFeeVnd
        );
    }
}
```

**Tại sao chưa tốt?**

1. `currentRequest`, `discountVnd`, `discountedSubtotalVnd`, `shippingFeeVnd` và `payableVnd` chỉ cần trong **một lần gọi `quote()`**, nhưng được giữ trong object.
2. `calculateShippingFee()` không ghi tham số; để hiểu kết quả phải biết nó dùng **`discountedSubtotalVnd` của lần tính đang diễn ra**.
3. Các helper có **thứ tự gọi bắt buộc**. Gọi `calculateShippingFee()` trước `calculateDiscountedSubtotal()` có thể sử dụng giá trị cũ.
4. Nếu có ngoại lệ giữa chừng, object có thể giữ **một phần field của yêu cầu mới và một phần của yêu cầu cũ**.
5. Nếu cùng một instance được nhiều request sử dụng đồng thời hoặc tái nhập, dữ liệu của các lời gọi có thể xen kẽ.

Cần lưu ý: mã trên có thể cho kết quả **đúng khi một lần gọi chạy trọn vẹn và đơn luồng**. Code smell không đồng nghĩa nhất thiết đã có bug; rủi ro xuất hiện khi scope và cách tái sử dụng object rộng hơn giả định.

### 4.3. Ma trận “field được ai gán và ai đọc?”

| Field | Được gán ở đâu | Được đọc ở đâu | Có cần sau khi `quote()` trả về? |
| --- | --- | --- | --- |
| `currentRequest` | Đầu `quote()` | Mọi helper, lúc trả kết quả | Không |
| `discountVnd` | `calculateDiscount()` | `calculateDiscountedSubtotal()`, kết quả | Không |
| `discountedSubtotalVnd` | `calculateDiscountedSubtotal()` | `calculateShippingFee()`, `calculatePayable()` | Không |
| `shippingFeeVnd` | `calculateShippingFee()` | `calculatePayable()`, kết quả | Không |
| `payableVnd` | `calculatePayable()` | Lúc trả kết quả | Không |

Trong ví dụ này, ma trận là **bằng chứng trực tiếp từ mã** cho thấy các field có thể chỉ là “scratch state” của phép tính.

Trong repository thực, cần tìm thêm getter, reflection, framework wiring hoặc caller khác trước khi gỡ field. Đừng tự khẳng định một field không được dùng ở nơi nào khác nếu chưa kiểm chứng.

## 5. Reentrancy và concurrency: khi scratch field bị dùng chung

Hãy xem hai lời gọi dùng **cùng một instance** `QuoteCalculator`:

- Request A tính báo giá **100.000đ**, không phải hội viên, vùng LOCAL.
- Request B tính báo giá **600.000đ**, là hội viên, vùng OTHER.

Nếu chạy xen kẽ:

1. A gán `currentRequest = A`.
2. A tính `discountVnd = 0`.
3. B gán `currentRequest = B`.
4. B tính `discountVnd = 60.000` và `discountedSubtotalVnd = 540.000`.
5. A tiếp tục gọi `calculateDiscountedSubtotal()` nhưng đang đọc `currentRequest = B` và `discountVnd = 60.000`.

Lúc này A **không còn dữ liệu độc lập của mình**. Kết quả có thể bị trộn; cách xen kẽ cụ thể quyết định biểu hiện.

Đây là ví dụ **interleaving hợp lệ về mặt ý tưởng** khi các thao tác trên cùng object không được đồng bộ, không phải phép đo đã xảy ra trong production.

```mermaid
sequenceDiagram
    participant A as Request A
    participant Q as QuoteCalculator dùng chung
    participant B as Request B
    A->>Q: quote(A) gán currentRequest=A
    A->>Q: tính discount theo A
    B->>Q: quote(B) gán currentRequest=B
    B->>Q: cập nhật discount và subtotal theo B
    A->>Q: tiếp tục tính theo field hiện tại
    Note over A,Q: A có thể đọc dữ liệu B và tạo kết quả sai
```

### Tại sao `private` và `volatile` không chữa nguyên nhân?

- `private` chỉ giới hạn truy cập theo **ngôn ngữ Java**; hai lời gọi của cùng object vẫn chia sẻ field.
- `volatile` có thể giúp visibility cho một field nhưng **không biến toàn bộ chuỗi bước của một báo giá thành một thao tác nguyên tử**.
- `synchronized quote(...)` có thể ngăn hai lời gọi đồng thời vào method trên cùng instance, nhưng vẫn giữ **phụ thuộc ngầm vào state và thứ tự helper**, cũng như không nhất thiết phù hợp với môi trường async/reentrant.
- Tạo instance mới cho mỗi request có thể làm giảm chia sẻ, nhưng nếu bản thân field không cần tồn tại ngoài lần gọi thì **đưa về local** thường diễn đạt thiết kế rõ hơn và ít phụ thuộc vòng đời.

**Không mặc định mọi object tính toán đều được dùng chung.** Cần xem **DI scope, object pool, singleton, nhiều thread, callback và cách gọi** trong hệ thống thực.

## 6. Refactoring đúng mức: trả dữ liệu thay vì ghi field tạm

Nếu mỗi lần báo giá là một phép tính độc lập, ta có thể giữ các biến trung gian trong **lần gọi `quote()`**. Helper nhận đúng dữ liệu cần tính rồi **trả kết quả**.

### 6.1. Thiết kế sau: stateless calculator

```java
import java.util.Objects;

final class QuoteCalculator {
    QuoteResult quote(QuoteRequest request) {
        Objects.requireNonNull(request, "request");

        long discountVnd = discountFor(
            request.subtotalVnd(),
            request.loyaltyMember()
        );

        long discountedSubtotalVnd =
            request.subtotalVnd() - discountVnd;

        long shippingFeeVnd = shippingFeeFor(
            discountedSubtotalVnd,
            request.zone()
        );

        long payableVnd = Math.addExact(
            discountedSubtotalVnd,
            shippingFeeVnd
        );

        return new QuoteResult(
            request.subtotalVnd(),
            discountVnd,
            shippingFeeVnd,
            payableVnd
        );
    }

    private long discountFor(
            long subtotalVnd,
            boolean loyaltyMember
    ) {
        return loyaltyMember ? subtotalVnd / 10L : 0L;
    }

    private long shippingFeeFor(
            long discountedSubtotalVnd,
            DeliveryZone zone
    ) {
        if (discountedSubtotalVnd >= 500_000L) {
            return 0L;
        }
        return zone == DeliveryZone.LOCAL
            ? 20_000L
            : 35_000L;
    }
}
```

Trong ví dụ, `QuoteRequest` là record có constructor kiểm tra `subtotalVnd` và `zone`. `quote()` cũng kiểm tra đối tượng request không null trước khi truy cập.

**Điều đã thay đổi ở thiết kế:**

- Không còn một field nào giữ giá trị tạm cho toàn bộ calculator.
- Các biến trung gian chỉ sống trong một lần gọi.
- `discountFor()` và `shippingFeeFor()` có **đầu vào/đầu ra rõ**, không phụ thuộc thứ tự gán field ẩn.
- Kết quả được đóng gói thành `QuoteResult` cho caller đọc.
- Một instance không chứa **mutable working state** nên có thể được dùng đồng thời cho các phép tính này, với giả định các thành phần mà nó dùng vẫn an toàn.

**Điều không nên tự đổi:** tỷ lệ giảm 10%, ngưỡng 500.000đ, phí 20.000đ/35.000đ, cách làm tròn xuống và điều kiện đầu vào đều giữ theo đặc tả. Nếu muốn sửa chính sách, đó là **thay đổi hành vi riêng**.

### 6.2. Biểu diễn dòng dữ liệu rõ hơn

```mermaid
flowchart TD
    A["QuoteRequest"] --> B["discountFor(subtotal, member)"]
    A --> C["QuoteCalculator.quote()"]
    B --> D["discountVnd: local"]
    D --> E["discountedSubtotalVnd: local"]
    E --> F["shippingFeeFor(discountedSubtotal, zone)"]
    F --> G["shippingFeeVnd: local"]
    D --> H["Tổng hợp kết quả"]
    G --> H
    H --> I["QuoteResult: trả về caller"]
```

Sơ đồ không khẳng định tất cả bước phải là phương thức riêng. Nếu một biểu thức rất nhỏ và việc tách thêm khiến người đọc phải mở nhiều file, có thể giữ local cùng phép tính trong một hàm rõ ràng.

## 7. Kiểm chứng bằng test: đúng hành vi và không phụ thuộc lời gọi trước

Mục tiêu test là **bảo vệ quyết định nghiệp vụ** và kiểm chứng rằng một báo giá không phụ thuộc vào việc trước đó service đã tính báo giá khác.

### 7.1. Bảng trường hợp biên

| Đầu vào | Giảm giá | Tổng sau giảm | Phí vận chuyển | Tổng phải trả |
| --- | ---: | ---: | ---: | ---: |
| 100.000đ, không là thành viên, LOCAL | 0đ | 100.000đ | 20.000đ | 120.000đ |
| 100.000đ, không là thành viên, OTHER | 0đ | 100.000đ | 35.000đ | 135.000đ |
| 500.000đ, không là thành viên, LOCAL | 0đ | 500.000đ | 0đ | 500.000đ |
| 500.000đ, là thành viên, LOCAL | 50.000đ | 450.000đ | 20.000đ | 470.000đ |
| 600.000đ, là thành viên, OTHER | 60.000đ | 540.000đ | 0đ | 540.000đ |
| 0đ, không là thành viên, OTHER | 0đ | 0đ | 35.000đ | 35.000đ |

**Vì sao 500.000đ có thể không được miễn phí nếu là thành viên?** Trong **đặc tả minh họa**, ngưỡng áp dụng cho **tổng sau giảm**, không phải tổng ban đầu. Đây là giả định nghiệp vụ cần làm rõ trước khi refactor; hai cách tính có thể tạo hành vi khác nhau.

### 7.2. Unit test JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class QuoteCalculatorTest {
    private final QuoteCalculator calculator = new QuoteCalculator();

    @Test
    void appliesLoyaltyDiscountBeforeFreeShippingThreshold() {
        QuoteResult actual = calculator.quote(
            new QuoteRequest(500_000L, true, DeliveryZone.LOCAL)
        );

        assertEquals(50_000L, actual.discountVnd());
        assertEquals(20_000L, actual.shippingFeeVnd());
        assertEquals(470_000L, actual.payableVnd());
    }

    @Test
    void waivesShippingExactlyAtThresholdWithoutDiscount() {
        QuoteResult actual = calculator.quote(
            new QuoteRequest(500_000L, false, DeliveryZone.OTHER)
        );

        assertEquals(0L, actual.discountVnd());
        assertEquals(0L, actual.shippingFeeVnd());
        assertEquals(500_000L, actual.payableVnd());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new QuoteRequest(-1L, false, DeliveryZone.LOCAL)
        );
    }

    @Test
    void oneCallDoesNotDependOnPreviousQuote() {
        QuoteRequest first =
            new QuoteRequest(100_000L, false, DeliveryZone.LOCAL);
        QuoteRequest second =
            new QuoteRequest(600_000L, true, DeliveryZone.OTHER);

        QuoteResult before = calculator.quote(first);
        calculator.quote(second);
        QuoteResult after = calculator.quote(first);

        assertEquals(before, after);
        assertEquals(120_000L, after.payableVnd());
    }
}
```

Test cuối thể hiện **khả năng độc lập với lời gọi trước** ở các trường hợp được chọn. Nó có thể phát hiện field không được reset trong một số tình huống, nhưng **không chứng minh một implementation có field luôn bị race hay một implementation bất kỳ là thread-safe**.

### 7.3. Kiểm tra concurrency đúng mức

Khi `QuoteCalculator` được dùng như singleton hoặc service chia sẻ, có thể thử các lời gọi song song với đầu vào khác nhau và đối chiếu kết quả. Nhưng:

- Một stress test chạy nhiều lần mà luôn xanh **không chứng minh không có race**.
- Một test có `Thread.sleep()` thường phụ thuộc lịch trình hệ điều hành, khó lặp lại lỗi một cách xác định.
- Có thể dùng barrier/hook trong môi trường test để tạo thứ tự xen kẽ có kiểm soát, nhưng không nên đưa hook vào production chỉ để “chứng minh” một smell.
- Quan trọng nhất là xem **field mutable nào bị chia sẻ** và **hợp đồng thread safety** của cả dependency đang dùng.

Trong phiên bản sau, calculator không giữ trạng thái của lần gọi, vì vậy rủi ro **ghi đè working state giữa hai lời gọi** đã được loại bỏ về mặt cấu trúc. Điều đó không tự bảo đảm toàn bộ service và database bên ngoài an toàn đồng thời.

## 8. Extract Method không đồng nghĩa tạo helper không tham số

Một lỗi phổ biến khi xử lý **Long Method** là tách các đoạn mã dài thành nhiều helper nhưng biến tất cả đầu vào thành field.

### Trước: phụ thuộc dữ liệu bị che

```java
private long subtotalAfterDiscountVnd;
private long shippingFeeVnd;

private void calculateShipping() {
    shippingFeeVnd = subtotalAfterDiscountVnd >= 500_000L
        ? 0L
        : 30_000L;
}
```

Muốn gọi đúng `calculateShipping()`, caller phải biết trường `subtotalAfterDiscountVnd` đã được gán. Chữ ký hàm không nói điều đó.

### Sau: helper nêu rõ dữ liệu cần thiết

```java
private long calculateShippingFee(long subtotalAfterDiscountVnd) {
    return subtotalAfterDiscountVnd >= 500_000L
        ? 0L
        : 30_000L;
}
```

Giờ đầu ra là một giá trị, không có tác dụng phụ ghi vào field. Người đọc có thể hiểu helper mà không cần biết toàn bộ trạng thái bên trong object.

### Chọn tên theo ý nghĩa nghiệp vụ

Một phương thức như `calculateStep2()` vẫn không cho biết vai trò. Tên `shippingFeeFor(...)` hoặc `discountFor(...)` giúp người đọc hiểu quyết định đang được tách.

Ngược lại, không nên trích một dòng quá hiển nhiên thành lớp `SimpleCalculationHelper` chỉ để “code sạch”. Hãy tách khi **đặt được tên có ích, giảm độ phức tạp hoặc tạo nơi kiểm chứng/chỉnh sửa quy tắc rõ ràng**.

## 9. Khi nhiều biến trung gian phải đi cùng nhau

Không phải lúc nào truyền ba hoặc bốn giá trị cũng là sai. Nhưng nếu nhiều giá trị tạo thành **một khái niệm có nghĩa**, ta có thể cân nhắc kiểu dữ liệu nhỏ.

### 9.1. Trả về một record khi kết quả có cấu trúc

Ví dụ một bước tính giảm giá cần trả cả **số giảm** và **tổng sau giảm**:

```java
record DiscountBreakdown(
    long discountVnd,
    long discountedSubtotalVnd
) {}

private DiscountBreakdown applyLoyaltyDiscount(
        long subtotalVnd,
        boolean loyaltyMember
) {
    long discountVnd = loyaltyMember ? subtotalVnd / 10L : 0L;
    return new DiscountBreakdown(
        discountVnd,
        subtotalVnd - discountVnd
    );
}
```

Một record như vậy có thể hữu ích nếu:

- Hai giá trị luôn được tiêu thụ cùng nhau vì **một bước tính rõ nghĩa**.
- Tên nhóm diễn đạt được một kết quả nghiệp vụ.
- Tránh dùng “output parameter” hoặc ghi vào field tạm chỉ để trả hai giá trị.
- Test và caller dễ đọc hơn.

Tuy nhiên, nếu hai giá trị chỉ dùng ở **một hàm ngắn và dễ hiểu**, thêm `DiscountBreakdown` có thể không đem lại lợi ích đủ lớn. Có thể giữ hai biến cục bộ.

### 9.2. Không tạo `CalculationContext` khổng lồ

Một phương án dễ đi lệch là tạo:

```java
final class PricingContext {
    long subtotalVnd;
    long discountVnd;
    long shippingFeeVnd;
    long taxVnd;
    long payableVnd;
    boolean isVip;
    boolean isPreview;
    // Mọi bước ghi và đọc tùy ý.
}
```

Nếu đây chỉ là túi dữ liệu mutable đi xuyên nhiều service, ta đã **chuyển field tạm từ lớp này sang lớp khác** chứ chưa giải quyết việc xác định owner và vòng đời.

Hãy phân biệt:

- **Value object**: chứa dữ liệu có nghĩa, bất biến và hợp đồng rõ.
- **Request DTO**: mô tả đầu vào của một use case; không nhất thiết chứa mọi dữ liệu trung gian.
- **Local calculation result**: biểu diễn một kết quả của một bước, thường bất biến.
- **Mutable context**: có thể hợp lý trong một thuật toán phức tạp có owner và vòng đời ngắn, nhưng phải kiểm soát quyền ghi.

Một object “context” không có bất biến và có thể bị mọi nơi ghi **không tự tốt hơn các field tạm ban đầu**.

## 10. Khi nào dùng Method Object / Extract Class?

Có những phương thức quá dài, nhiều biến trung gian có quan hệ thực sự phức tạp. Truyền mười tham số cho từng helper có thể làm API khó đọc; lúc ấy một **Method Object** (đối tượng cho một lần thực thi) hoặc **Extract Class** có trách nhiệm riêng đáng cân nhắc.

### 10.1. Ý tưởng Method Object: một instance cho một phép tính

Khác với `QuoteCalculator` sống lâu và giữ field cho nhiều request, một method object có thể được tạo **riêng cho một phép tính** và không chia sẻ với lời gọi khác:

```java
final class QuoteComputation {
    private final QuoteRequest request;

    QuoteComputation(QuoteRequest request) {
        this.request = java.util.Objects.requireNonNull(request);
    }

    QuoteResult compute() {
        long discountVnd = request.loyaltyMember()
            ? request.subtotalVnd() / 10L
            : 0L;

        long discountedSubtotalVnd =
            request.subtotalVnd() - discountVnd;

        long shippingFeeVnd =
            discountedSubtotalVnd >= 500_000L
                ? 0L
                : (request.zone() == DeliveryZone.LOCAL
                    ? 20_000L
                    : 35_000L);

        return new QuoteResult(
            request.subtotalVnd(),
            discountVnd,
            shippingFeeVnd,
            Math.addExact(discountedSubtotalVnd, shippingFeeVnd)
        );
    }
}
```

Đối tượng này giữ **đầu vào bất biến** và biến trung gian vẫn nằm trong `compute()`. Nó chỉ là ví dụ minh họa cách cô lập một lần tính, **không phải đề xuất tạo class mới cho phép tính đơn giản này**.

Method Object có thể đáng dùng nếu:

- Thuật toán thực sự dài, nhiều bước phải phối hợp, và một class chuyên biệt làm rõ trách nhiệm.
- Nhiều helper cần tiếp cận một số dữ liệu chung **có vòng đời đúng một phép tính**.
- Object không được chia sẻ hoặc tái sử dụng không an toàn.
- Có test và hợp đồng cho chu trình tạo → tính → trả kết quả.
- Chi phí thêm class thấp hơn lợi ích về trách nhiệm và khả năng đọc.

**Lưu ý:** Method Object có field tạm cũng có thể trở thành một thiết kế khó bảo trì nếu cho phép gọi `compute()` nhiều lần, expose state không hợp lệ hoặc giữ instance trong singleton. Tên “method object” không miễn trừ các quy tắc về ownership.

### 10.2. Extract Class cho trách nhiệm có vòng đời riêng

Một class `ShippingFeePolicy` sở hữu **quy tắc tính phí** là khác với class chỉ chứa `temp1, temp2`. Nó có trách nhiệm và lý do thay đổi rõ.

Nếu các bước giảm giá, phí giao hàng và thuế có chính sách độc lập, có thể tách các policy tương ứng. Nhưng đừng tạo một lớp cho mỗi dòng tính toán chỉ để không phải truyền local variable.

### 10.3. Không gộp các quy tắc độc lập chỉ vì dùng chung một con số

Hai chính sách có thể cùng dùng tỷ lệ 10% hôm nay nhưng do hai nhóm nghiệp vụ khác nhau sở hữu. Việc đưa chúng vào một helper chung mà không kiểm tra **lý do thay đổi** có thể sinh coupling và **Shotgun Surgery** khi một chính sách đổi.

Ngược lại, những bước thật sự là **cùng một quy tắc** không nên được sao chép chỉ vì ta bỏ một Method Object cũ.

## 11. Trạng thái nào nên là field thực sự?

Một field là phù hợp khi **nó thuộc trạng thái có vòng đời và trách nhiệm rõ**.

| Trường hợp | Vì sao field có thể hợp lý? | Điều phải bảo vệ |
| --- | --- | --- |
| `ShoppingCart.lines` | Giỏ hàng sở hữu các dòng đang chỉnh sửa | Chỉ sửa qua hành động hợp lệ, không lộ collection mutable |
| `Order.status` | Đơn hàng có vòng đời và chuyển trạng thái | Không gán trạng thái bất kỳ từ caller |
| `Parser.cursor` | Phiên parse theo dõi vị trí đọc qua nhiều bước | Vòng đời một phiên parse, không dùng chung sai cách |
| `Builder.items` | Builder gom dữ liệu trước khi hoàn tất cấu hình | Quy tắc trước/sau build, không chia sẻ tùy tiện |
| Cache theo khóa/version | Kết quả tính tốn lại tốn kém và cache có owner | Invalidation, thread safety, giới hạn dung lượng |
| Session/transaction state | Trạng thái cần duy trì qua một chuỗi hành động | Phạm vi, cleanup, rollback, quyền truy cập |
| `QuoteCalculator.discountVnd` theo một lần gọi | Thường **không cần** nằm ngoài lời gọi | Cân nhắc local hoặc kết quả bất biến |

Chú ý: một parser có state hợp lệ **không tự thread-safe**. Nếu framework giữ parser dùng chung cho nhiều request, vẫn phải kiểm tra cách sử dụng; thường một parser instance cho một phiên parse là thiết kế dễ hiểu hơn.

### Cache không phải nơi chứa dữ liệu tạm thiếu owner

Một field `cachedSubtotalVnd` có thể cần thiết khi tính tổng quá đắt, nhưng nó phải có **quy tắc cập nhật/vô hiệu hóa**; không nên trở thành nơi “gán kết quả lần trước để lần sau có thể dùng”.

Cache là một thiết kế có **hợp đồng về tính nhất quán và vòng đời**. Dùng từ “cache” để đặt tên một temporary field chưa đủ chứng minh nó đúng.

## 12. Replace Temp with Query: dùng có điều kiện

Một kỹ thuật refactoring khác là thay biến tạm bằng một phép truy vấn thuần có tên:

```java
long subtotalAfterDiscountVnd() {
    return subtotalVnd - discountVnd;
}
```

Tuy nhiên, khi dùng trên một object có field `subtotalVnd` và `discountVnd`, phương thức này vẫn có thể phụ thuộc state ẩn. **Replace Temp with Query không tự giải quyết Temporary Field** nếu câu query chỉ bọc hai field mutable khó theo dõi.

Phiên bản thuần với tham số:

```java
long subtotalAfterDiscountVnd(
        long subtotalVnd,
        long discountVnd
) {
    return subtotalVnd - discountVnd;
}
```

Có thể dễ suy luận hơn khi phép tính xuất hiện ở nhiều nơi cùng ý nghĩa. Nhưng trong một hàm ngắn, phép trừ trực tiếp và hai biến cục bộ có thể rõ hơn việc tạo helper chỉ một dòng.

### Rủi ro khi tính lại

Không tự thay mọi local bằng query nếu query:

- Đắt về CPU hoặc gây truy vấn I/O.
- Có side effect, phụ thuộc thời gian, random hoặc trạng thái ngoài.
- Có thể trả giá trị khác giữa các lần gọi.
- Tham gia tính toán cần **một snapshot nhất quán**.

Trong các trường hợp ấy, giữ **một local đã tính một lần** hoặc một snapshot bất biến có thể đúng hơn.

Ví dụ:

```java
long rateAtQuoteTime = exchangeRateProvider.currentRate();
// Dùng cùng rateAtQuoteTime cho toàn bộ phép tính theo hợp đồng.
```

Thay local bằng nhiều lần gọi `currentRate()` có thể thay đổi hành vi nếu tỷ giá cập nhật giữa chừng.

**Mục tiêu là giảm trạng thái không cần thiết, không phải giảm mọi biến trung gian.**

## 13. Khi đồng thời hóa không phải lý do duy nhất

Nhiều người chỉ xem Temporary Field là vấn đề nếu service được chia sẻ bởi nhiều thread. Thực tế, **ngay cả ở một luồng**, field tạm có thể gây khó hiểu.

### 13.1. Partial initialization

```java
void calculate(boolean includeShipping) {
    discountVnd = calculateDiscount();
    if (includeShipping) {
        shippingFeeVnd = calculateShipping();
    }
    payableVnd = subtotalVnd - discountVnd + shippingFeeVnd;
}
```

Nếu không reset `shippingFeeVnd` khi `includeShipping=false`, một lần gọi mới có thể dùng **phí cũ**. Đổi field thành local rõ ràng với đường gán đầy đủ có thể loại lỗi.

### 13.2. Phụ thuộc thứ tự

Một helper `calculatePayable()` đọc `discountedSubtotalVnd` và `shippingFeeVnd` nhưng không thể tự diễn đạt điều kiện rằng hai giá trị đã được cập nhật. Khi người khác gọi sai thứ tự, compiler không báo lỗi.

Thay bằng:

```java
long payableVnd = Math.addExact(
    discountedSubtotalVnd,
    shippingFeeVnd
);
```

có thể làm điều kiện dữ liệu hiển thị ngay trong cùng scope. Nếu dùng helper, truyền rõ các giá trị.

### 13.3. Sai lớp chịu trách nhiệm

Một `OrderController` có thể chứa field tạm `currentDiscount` chỉ để tiện gửi qua `PaymentService`. Nếu quy tắc giảm giá thuộc chính sách pricing, controller đang có lý do thay đổi không đúng chỗ.

Giải pháp có thể là đặt một `PricingResult` làm dữ liệu trả về của chính sách, rồi truyền kết quả đã xác nhận tới thanh toán — không chỉ chuyển field từ controller sang payment service.

### 13.4. Giữ dữ liệu nhạy cảm quá lâu

Một field chứa token, mật khẩu tạm hoặc thông tin thanh toán có thể tồn tại lâu hơn nhu cầu thực tế và được giữ trong heap, log hoặc dump. Scope hẹp hơn **có thể** giảm bề mặt tiếp xúc, nhưng không đồng nghĩa Java sẽ xóa sạch dữ liệu nhạy cảm ngay khi ra khỏi scope.

Đừng tuyên bố local variable là biện pháp bảo mật hoàn chỉnh. Cần tuân thủ hợp đồng bảo vệ dữ liệu và quy trình quản lý bí mật phù hợp.

## 14. Phân biệt “truyền dữ liệu” và “truyền phụ thuộc”

Một biến trung gian như `discountVnd` là **dữ liệu của phép tính**. Một `ShippingFeePolicy` là **phụ thuộc mà thành phần sử dụng để quyết định quy tắc**. Hai thứ này không nhất thiết nên được truyền theo cùng một cách.

Ví dụ:

```java
final class QuoteService {
    private final ShippingFeePolicy shippingFeePolicy;

    QuoteService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = shippingFeePolicy;
    }

    QuoteResult quote(QuoteRequest request) {
        // Các biến discount/total/shippingFee là local theo lời gọi.
        // ShippingFeePolicy là phụ thuộc ổn định của service.
        throw new UnsupportedOperationException("Minh họa cấu trúc");
    }
}
```

**Constructor injection** phù hợp khi policy là dependency cần thiết của service trong suốt vòng đời. Nhưng giá trị `subtotalVnd` hoặc `discountVnd` thay đổi cho từng yêu cầu, nên **không đặt vào field của singleton chỉ để các helper đọc**.

Một số lựa chọn thực dụng:

| Nhu cầu | Cách truyền nên cân nhắc |
| --- | --- |
| Một bước cần một hoặc hai giá trị tạm | **Tham số hàm + return value** |
| Nhiều giá trị tạo cùng một kết quả có tên | **Record/value object trả về** |
| Một use case có các đầu vào gắn kết | **Request/parameter object** |
| Policy/dependency ổn định trong service | **Constructor injection** |
| Ngữ cảnh thay đổi theo request/tenant | **Method argument hoặc request-scope object** |
| Thuật toán lớn với state chỉ cho một lần xử lý | **Method Object** giới hạn vòng đời |
| State nghiệp vụ có danh tính và transition | **Entity/aggregate** có owner |
| State chia sẻ thật giữa worker/process | **Owner + transaction/snapshot/version** phù hợp |

Tránh hai cực đoan:

- **Tất cả thành field:** tạo phụ thuộc ngầm và scope quá rộng.
- **Tất cả thành tham số của mọi hàm:** dẫn tới **Long Parameter List** và chuyển dữ liệu không liên quan qua nhiều tầng.

Hãy cho **mỗi thành phần nhận đúng thứ nó cần**, và tạo kiểu nhóm dữ liệu chỉ khi có một khái niệm thực.

## 15. Bằng chứng từ mã nguồn, test, lịch sử và chỉ số

Một chẩn đoán có ích cần một giả thuyết có thể kiểm chứng:

> “`QuoteCalculator` lưu năm giá trị chỉ dùng trong một lần `quote()` dưới dạng field. Các helper phụ thuộc vào thứ tự gán, còn instance có thể được DI quản lý và dùng chung. Tôi sẽ đọc nơi tạo instance, mọi nơi đọc/ghi field, test các đường lỗi và trạng thái giữa hai lời gọi trước khi đổi sang local và helper nhận tham số.”

### 15.1. Đọc mã và caller

Điều tra:

1. Field được **khởi tạo lúc tạo object** hay chỉ khi một phương thức được gọi?
2. Có các giai đoạn mà field `null` hoặc giữ kết quả cũ không?
3. Có bao nhiêu phương thức gán/đọc field, và thứ tự cần thiết là gì?
4. Tên field có gắn với **một nghiệp vụ đang tồn tại qua thời gian**, hay chỉ là bước tính?
5. Object được tạo **mỗi request, mỗi task, mỗi transaction**, hay singleton/shared?
6. Có đường lỗi, callback hoặc recursion cho phép gọi lại trước khi lần đầu kết thúc không?
7. Field có được đọc bởi framework, reflection, serialization hoặc API bên ngoài không?
8. Nếu chuyển về local, cần truyền qua bao nhiêu helper và có tạo API quá rộng không?

Không chỉ tìm `private long`: temporary field có thể là `String`, `List`, `Map`, DTO, trạng thái `boolean`, object reference hoặc chính một `QuoteRequest` được giữ ở field.

### 15.2. Ma trận field để nhận ra vòng đời thật

Ghi cho từng field:

| Field nghi vấn | Lúc có giá trị hợp lệ | Method ghi | Method đọc | Owner và phạm vi đề xuất |
| --- | --- | --- | --- | --- |
| `currentRequest` | Đầu mỗi `quote()` | `quote()` | Helper và return | Tham số `quote()` |
| `discountVnd` | Sau bước giảm giá | `calculateDiscount()` | Các bước sau | Local hoặc kết quả trả về |
| `discountedSubtotalVnd` | Sau bước tính tổng | Helper tính tổng | Helper phí và tổng cuối | Local |
| `shippingFeeVnd` | Sau bước phí | Helper tính phí | Helper tổng, return | Local |
| `payableVnd` | Sau bước tổng cuối | Helper tổng | Return | Local |
| `ShoppingCart.lines` | Trong vòng đời cart | Hành động của cart | Cart và snapshot | Field của cart nếu có bất biến |

Bảng giúp phân biệt **phạm vi tính toán** với **trạng thái cần sống qua nhiều lời gọi**.

### 15.3. Test trước và sau

Bộ test nên xem xét:

- Quy tắc nghiệp vụ với đầu vào biên.
- Hai lời gọi liên tiếp với yêu cầu khác nhau.
- Một lỗi ở giữa phép tính rồi một yêu cầu mới được xử lý.
- Hành vi ở các nhánh không tính một số giá trị tạm.
- Việc tái sử dụng cùng một instance theo đúng DI scope thực tế.
- Khi có khả năng chia sẻ giữa thread: test phù hợp cộng với kiểm tra cấu trúc shared state.

Đặc biệt, **test hồi quy của hành vi cũ** không nên bị xóa chỉ vì thuật toán trở thành hàm thuần. Nếu refactoring vô tình làm thay đổi cách tính phí hoặc cách làm tròn, cần phát hiện riêng.

### 15.4. Lịch sử thay đổi

Có thể đọc commit/PR và bug:

- Temporary field được thêm khi nào? Có phải sau một lần Extract Method?
- Các lần sửa trước có quên reset field, làm sai kết quả của lần gọi sau không?
- Có bug không ổn định khi chạy nhiều request hoặc test song song không?
- Một thay đổi công thức có bắt sửa nhiều helper vì chúng chia sẻ state không?
- Field có được giữ vì một hợp đồng framework hoặc hiệu năng đã được đo không?

**Không suy đoán chỉ từ tên field.** Một field như `currentPosition` có thể hoàn toàn đúng đối với parser, nhưng đáng nghi trong một stateless calculator.

### 15.5. Chỉ số giúp ưu tiên, không phán quyết máy móc

| Chỉ số/tín hiệu | Gợi ý | Giới hạn |
| --- | --- | --- |
| Số field chỉ được dùng trong một method workflow | Có thể là scratch state | Một parser/session cũng có workflow theo giai đoạn hợp lệ |
| Số phương thức đọc field trước khi chắc chắn được gán | Phụ thuộc thứ tự và rủi ro uninitialized state | Cần đọc code path thực, không chỉ số lượng getter |
| Số nơi ghi một field | Có thể thiếu owner rõ | Một entity có nhiều transition hợp lệ |
| Số helper không tham số nhưng đọc nhiều field | Phụ thuộc đầu vào ẩn | Method của entity có thể tự nhiên dùng field |
| DI scope và số luồng dùng instance | Nguy cơ race/reentrancy | Scope đơn luồng có thể tránh race nhưng không tự sửa coupling |
| Test phụ thuộc thứ tự/reset | Rủi ro dữ liệu cũ | Test fixture có thể cố tình dùng lifecycle có giai đoạn |
| Cyclomatic/cognitive complexity, LOC | Vùng code khó đọc cần xem xét | Không chứng minh temporary field là nguyên nhân |
| Bug/co-change liên quan trạng thái | Có thể có chi phí bảo trì thật | Phụ thuộc số mẫu, lý do commit và phạm vi điều tra |

Không có ngưỡng “field chỉ dùng ở hai helper là phải xóa” hoặc “từ ba biến trung gian phải tạo Method Object”. **Bằng chứng nằm ở vòng đời, trách nhiệm và hành vi có thể kiểm chứng.**

## 16. Liên hệ với những code smell khác

Temporary Field thường xuất hiện khi một nhóm đang xử lý smell khác mà **chọn refactoring chưa phù hợp**.

| Code smell | Quan hệ cần lưu ý |
| --- | --- |
| **Long Method** | Tách hàm dài bằng cách đưa toàn bộ biến thành field có thể tạo Temporary Field và phụ thuộc thứ tự |
| **Large Class** | Nhiều workflow lưu working fields trong cùng class làm class tăng trách nhiệm và trạng thái khó hiểu |
| **Duplicate Code** | Xóa field không được phép làm nhân bản cùng công thức nghiệp vụ ở nhiều caller |
| **Feature Envy** | Helper có thể thao tác dữ liệu của đối tượng khác thay vì giao quyết định cho đúng owner |
| **Shotgun Surgery** | Một quy tắc bị triển khai qua nhiều helper phụ thuộc state có thể khó đổi đồng bộ |
| **Mutable Data** | Field trung gian mutable sống lâu có thể gây state bẩn, alias, race và tác dụng phụ ẩn |
| **Global Data** | `static` scratch field là trường hợp scope còn rộng hơn; nhiều request có thể can thiệp |
| **Long Parameter List** | Tránh field tạm bằng cách truyền mọi thứ qua mọi helper cũng có thể gây chữ ký quá rộng |
| **Data Clumps** | Một nhóm đầu vào thật sự đi cùng nhau có thể thành value object; đừng gom mọi scratch variable vô nghĩa |
| **Lazy Class / Premature Generalization** | Quá nhiều helper/DTO một dòng tạo thêm độ phức tạp dù không cần field |
| **Comments masking problems** | Comment “phải gọi bước A trước B” có thể đang che phụ thuộc trạng thái chưa rõ |

Một dấu hiệu không tự chứng minh toàn bộ các smell khác. Hãy xác định **lý do thay đổi và rủi ro thực** rồi chọn phạm vi refactoring.

## 17. Quy trình refactoring an toàn

Có thể dùng tám bước:

1. **Khoanh đúng phép tính hoặc workflow.** Nêu đầu vào, đầu ra, tác dụng phụ, chính sách và thời điểm dữ liệu hợp lệ.
2. **Lập ma trận đọc/ghi field.** Xác định giá trị chỉ có ý nghĩa trong một lần gọi và field là trạng thái thật cần giữ.
3. **Đọc caller và vòng đời object.** Instance được dùng riêng hay chia sẻ; có reflection, serialization hoặc framework contract không?
4. **Bảo vệ hành vi.** Test biên, thứ tự gọi, lỗi, kết quả giữa hai lần gọi, tích hợp và concurrency nếu liên quan.
5. **Đưa biến tạm về local.** Helper nhận đúng tham số và trả kết quả; không cho kết quả tạm thoát khỏi scope khi không cần.
6. **Tạo kiểu nhỏ chỉ khi có khái niệm rõ.** Record kết quả, value object, policy hoặc Method Object có vòng đời một phép tính nếu giúp đọc hơn.
7. **Chuyển caller và xác minh.** Đọc lại mã, test và hợp đồng; không trộn đổi cấu trúc với đổi quy tắc nghiệp vụ.
8. **Đánh giá điểm dừng.** Data flow rõ, helper không phụ thuộc state ẩn, owner hợp lý và không tạo overengineering.

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A["Gặp field chỉ được gán trong một số method"] --> B{"Có ý nghĩa trạng thái ngoài một lần gọi?"}
    B -->|"Có"| C["Giữ field nếu owner, bất biến và vòng đời rõ"]
    B -->|"Không"| D{"Helper đang đọc field để lấy dữ liệu trung gian?"}
    D -->|"Có"| E["Thử local + tham số/return"]
    D -->|"Không"| F["Điều tra thêm cách dùng và hợp đồng"]
    E --> G{"Quá nhiều dữ liệu phải đi cùng nhau?"}
    G -->|"Không"| H["Dùng local và helper có tên rõ"]
    G -->|"Có, một khái niệm thật"| I["Cân nhắc record/value object"]
    G -->|"Có, thuật toán phức tạp"| J["Cân nhắc Method Object một lần dùng"]
    H --> K["Test hành vi, state isolation, runtime"]
    I --> K
    J --> K
    C --> K
    F --> K
    K --> L{"Dễ hiểu hơn và hành vi đúng?"}
    L -->|"Có"| M["Dừng, ghi rủi ro còn lại"]
    L -->|"Không"| N["Xem lại nguyên nhân, đừng refactor máy móc"]
```

Không phải mọi đường trong sơ đồ đều cần thực hiện. Với một biến local đơn giản, **giữ nguyên** thường là lựa chọn tốt nhất.

## 18. Những ngộ nhận cần tránh

1. **“Muốn Extract Method thì phải chuyển mọi biến thành field.”** Có thể truyền tham số và trả kết quả rõ ràng.
2. **“Helper không có tham số là clean code.”** Nếu helper đọc hàng loạt field tạm, phụ thuộc thật đã bị che.
3. **“Private field không thể bị race.”** Hai lời gọi trên cùng instance vẫn chia sẻ field đó.
4. **“Có `volatile` là tránh được dữ liệu trộn giữa các request.”** Visibility từng field không bảo vệ cả chuỗi tính toán.
5. **“Thêm `synchronized` là hết Temporary Field smell.”** Có thể tránh một số interleaving nhưng vẫn giữ coupling, vòng đời khó hiểu và tác dụng phụ ẩn.
6. **“Tạo object mới mỗi request luôn đủ tốt.”** Có thể an toàn hơn nhưng vẫn cần xem hợp đồng, chi phí và sự rõ ràng của thuật toán.
7. **“Cứ tạo `CalculationContext` là xong.”** Một túi mutable dùng chung có thể chỉ chuyển smell sang class khác.
8. **“Mọi field chỉ dùng một lần đều thừa.”** Field phục vụ framework, parser, builder hoặc state machine có thể hợp lý.
9. **“Thay local bằng query luôn tốt hơn.”** Query có thể đắt, có side effect hoặc trả giá trị khác nhau theo thời gian.
10. **“Record luôn bất biến sâu.”** Record bất biến theo thành phần tham chiếu; nếu chứa `List` mutable, nội dung vẫn có thể đổi.
11. **“Một test gọi A–B–A chứng minh thread-safe.”** Nó giúp kiểm tra trạng thái giữa các lời gọi, không bao phủ mọi lịch trình đồng thời.
12. **“Bỏ field là lý do để đổi công thức tiền.”** Tách refactoring khỏi yêu cầu nghiệp vụ và kiểm tra cách làm tròn.
13. **“Mọi biến nên thành tham số của mọi bước.”** Có thể tạo Long Parameter List và lan dữ liệu không liên quan.
14. **“Mỗi dòng tính toán cần một lớp.”** Cấu trúc nhỏ nhưng không có trách nhiệm thật có thể tăng chi phí đọc.
15. **“Field `cachedTotal` tự động là cache đúng.”** Cần chính sách làm mới, nhất quán, hiệu năng được đo và owner.
16. **“Càng ít field thì thiết kế càng tốt.”** Một entity phải lưu trạng thái thật; mục tiêu là đúng owner và phạm vi.

## 19. Bài tập vận dụng

### Tình huống A — Extract Method thành bốn helper

```java
final class FeeCalculator {
    private long subtotal;
    private long discount;
    private long shipping;

    long calculate(long input, boolean member) {
        subtotal = input;
        calculateDiscount(member);
        calculateShipping();
        return subtotal - discount + shipping;
    }

    private void calculateDiscount(boolean member) {
        discount = member ? subtotal / 10L : 0L;
    }

    private void calculateShipping() {
        shipping = subtotal - discount >= 500_000L
            ? 0L : 30_000L;
    }
}
```

Câu hỏi:

1. Field nào chỉ phục vụ một lần gọi?
2. Nếu hai request dùng cùng calculator, dữ liệu nào có thể xen kẽ?
3. Bạn sẽ đổi chữ ký `calculateDiscount` và `calculateShipping` thế nào?
4. Những test nào bảo vệ đúng ngưỡng và thứ tự áp dụng giảm giá?
5. Nếu code được gọi chỉ một lần trên object mới, smell còn đáng sửa không? Vì sao?

**Gợi ý:** hãy biến helper thành các hàm nhận **đúng dữ liệu cần thiết** và trả về giá trị, rồi xem có cần lớp chính nữa không.

### Tình huống B — Parser có field `cursor`

```java
final class CsvParser {
    private int cursor;
    private String input;

    void begin(String raw) {
        input = raw;
        cursor = 0;
    }

    String nextToken() {
        // Đọc từ cursor và cập nhật vị trí.
        return "...";
    }
}
```

Câu hỏi:

1. `cursor` có phải Temporary Field chỉ vì không được dùng ngoài phiên parse?
2. Vòng đời parser có được mô tả rõ không?
3. Nếu cùng parser được chia sẻ giữa hai luồng hoặc hai lần parse lồng nhau, rủi ro gì xảy ra?
4. Khi nào nên giữ state machine, khi nào nên dùng `parse(String)` trả kết quả để tránh trạng thái giữa các lời gọi?

**Gợi ý:** một field chỉ tồn tại trong **một phiên có hợp đồng rõ** có thể là thiết kế hợp lý; vấn đề là quyền sở hữu và phạm vi thực tế.

### Tình huống C — Field tạm bị quên reset

```java
void price(boolean includeTax) {
    discountedTotalVnd = subtotalVnd - discountVnd;
    if (includeTax) {
        taxVnd = computeTax(discountedTotalVnd);
    }
    payableVnd = discountedTotalVnd + taxVnd;
}
```

Câu hỏi:

1. Điều gì xảy ra nếu lần trước `includeTax=true`, lần sau `false`?
2. Cách sửa tối thiểu trong một hàm là gì?
3. Có nên chuyển `taxVnd` về local với giá trị được gán trên mọi đường đi?
4. Có hợp đồng nào cần giữ thuế đã chốt cho hóa đơn lịch sử không?
5. Phân biệt refactoring với việc sửa bug tính thuế ra sao?

**Gợi ý:** local theo lời gọi và gán đầy đủ giúp giảm phụ thuộc vào lần thực thi trước; nhưng đổi hành vi ở trường hợp trước đó bị lỗi phải được mô tả và kiểm chứng riêng.

### Tình huống D — Method Object có vòng đời riêng

Một bộ xử lý tài liệu có hơn mười bước, nhiều dữ liệu trung gian, nhưng mỗi tài liệu được xử lý bởi một instance `DocumentComputation` tạo mới và hủy sau khi trả kết quả.

Câu hỏi:

1. Có bằng chứng nào cho thấy đây là một **Method Object hợp lệ**, không phải một class chứa field tạm vô nghĩa?
2. Những bất biến nào phải đúng giữa các bước?
3. Nếu phát hiện instance có thể được gọi lại hoặc chạy song song, cần thay đổi điều gì?
4. Khi nào nên tạo các kết quả bất biến nhỏ thay cho field mutable?
5. Nếu chia nhỏ hơn làm khó đọc thuật toán, đâu là điểm dừng?

### Tình huống E — Cache tổng tiền

Một giỏ hàng có nhiều dòng và chi phí tính tổng đáng kể. Nhóm muốn cache `subtotalVnd` thành field.

Câu hỏi:

1. Ai có quyền sửa các dòng hàng?
2. Cache được làm mới hoặc vô hiệu hóa ở đâu?
3. Nếu caller nhận mutable list rồi tự thay đổi, cache còn đáng tin không?
4. Có cần kiểm tra hiệu năng trước khi cache không?
5. Phân biệt **derived cache có hợp đồng** và **temporary field dùng để truyền dữ liệu** như thế nào?

### Bài tập tổng hợp: lập hồ sơ điều tra một field

Hãy chọn một field đang được dùng để truyền giá trị giữa hai helper và lập bảng:

| Câu hỏi | Nội dung cần ghi |
| --- | --- |
| Field nghi vấn | Tên, kiểu, nơi định nghĩa |
| Vòng đời | Khi nào gán lần đầu, khi nào hết ý nghĩa |
| Reader/writer | Phương thức nào đọc và ghi, điều kiện gì |
| Chủ sở hữu | Trạng thái thật của object hay dữ liệu tạm một lần xử lý |
| Caller và DI scope | Instance dùng riêng hay chia sẻ qua request/thread |
| Bất biến | Những giá trị nào phải nhất quán với nhau |
| Test cần có | Biên, hai lời gọi liên tiếp, đường lỗi, concurrency nếu có |
| Phản chứng | Vì sao field có thể là parser/session/cache hợp lệ |
| Đề xuất | Local + return, parameter object, Method Object hoặc giữ field |
| Chi phí | Tăng tham số/helper/lớp? Ảnh hưởng hiệu năng/hợp đồng? |
| Điểm dừng | Data flow rõ, hành vi đúng, owner hợp lý |

Viết kết luận **GIỮ FIELD / ĐƯA VỀ LOCAL / TÁCH OBJECT CÓ VÒNG ĐỜI / CẦN THÊM BẰNG CHỨNG**, kèm hai hoặc ba lý do cụ thể.

Một kết luận **giữ field** hoàn toàn hợp lý nếu field là trạng thái hợp lệ, có owner rõ và không gây phụ thuộc ngầm không cần thiết.

## Ghi nhớ

**Không đưa mọi biến trung gian vào field chỉ để các helper dễ truy cập.** Biến tạm của một phép tính nên ở phạm vi nhỏ hợp lý, còn helper nên nhận **đúng đầu vào và trả về đúng kết quả**. Chỉ dùng field khi dữ liệu thật sự thuộc trạng thái của đối tượng hoặc một phiên xử lý có vòng đời, quyền sở hữu và bất biến rõ. Khi cần nhóm dữ liệu, ưu tiên khái niệm có tên và hợp đồng thay vì `CalculationContext` mutable chung. Hãy kiểm chứng bằng caller, test, lịch sử, chỉ số và điều kiện đồng thời; refactor để **dễ đọc, dễ thay đổi và tránh trạng thái ẩn**, không để tối thiểu hóa số field bằng mọi giá.
