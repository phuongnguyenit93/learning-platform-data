# Dùng assertion của JUnit hoặc thư viện như AssertJ theo nhu cầu

Assertion là câu lệnh xác nhận kết quả thực tế có đáp ứng điều mà test mong đợi hay không. Trong Test-Driven Development (TDD), assertion chính là điểm kiểm tra làm cho bước **Red** có ý nghĩa: test phải thất bại vì hành vi chưa đúng, rồi chuyển sang xanh khi mã sản phẩm đáp ứng yêu cầu. Assertion rõ ràng giúp người đọc hiểu hợp đồng của chức năng và nhanh chóng tìm ra nguyên nhân khi có lỗi.

Với Java, JUnit 5 đã cung cấp sẵn nhiều assertion qua `org.junit.jupiter.api.Assertions`. Thư viện AssertJ bổ sung cách viết dạng fluent, cho phép nối các điều kiện và diễn đạt rõ hơn khi kiểm tra chuỗi, collection hoặc đối tượng. Có thể dùng JUnit cho phần lớn test đơn giản, thêm AssertJ khi biểu thức kiểm tra trở nên dài hoặc khó đọc. Điều quan trọng là chọn cách kiểm tra làm nổi bật hành vi cần bảo vệ.

## 1. Assertion nằm ở đâu trong một unit test?

Một test thường có ba phần **Arrange–Act–Assert**:

1. **Arrange — chuẩn bị:** tạo dữ liệu, đối tượng cần kiểm tra và các phụ thuộc giả lập cần thiết.
2. **Act — thực hiện:** gọi hành động công khai mà test muốn xác nhận.
3. **Assert — xác nhận:** so sánh kết quả thực tế với kết quả mong đợi.

Ví dụ, một dịch vụ tạo đơn hàng trả về mã đơn, trạng thái, danh sách mặt hàng và tổng tiền. Test nên xác nhận những điều kiện có ý nghĩa với người sử dụng dịch vụ, chẳng hạn đơn hàng được tạo với trạng thái phù hợp và chứa đúng các mặt hàng đã yêu cầu.

```java
Order order = orderService.placeOrder(cart);

assertNotNull(order);
assertEquals(OrderStatus.PAID, order.status());
assertEquals("ORD-42", order.id());
```

Trong ví dụ này, `Order` có thể là một record với các accessor `status()` và `id()`. Test không cần biết dịch vụ đã gọi bao nhiêu phương thức private hoặc lưu dữ liệu qua những bước nội bộ nào. Assertion tập trung vào kết quả quan sát được qua giao diện công khai.

Một assertion tốt có ba đặc điểm: kiểm tra một điều có ý nghĩa, thất bại khi hành vi sai và tạo thông báo giúp xác định điều kiện không đạt. Tránh gom nhiều điều kiện không liên quan vào một biểu thức boolean dài vì thông báo lỗi thường chỉ cho biết toàn bộ biểu thức sai.

## 2. Dùng assertion có sẵn trong JUnit 5

JUnit phù hợp khi cần các phép kiểm tra phổ biến, không muốn thêm thư viện và muốn giữ test ngắn. Các phương thức thường dùng gồm:

| Assertion | Công dụng | Ví dụ |
|---|---|---|
| `assertEquals(expected, actual)` | So sánh hai giá trị theo `equals`. | `assertEquals(3, result.size())` |
| `assertNotEquals(unexpected, actual)` | Xác nhận giá trị khác điều không mong muốn. | `assertNotEquals(Status.CANCELLED, order.status())` |
| `assertTrue(condition)` / `assertFalse(condition)` | Kiểm tra điều kiện đúng hoặc sai. | `assertTrue(account.isActive())` |
| `assertNull(value)` / `assertNotNull(value)` | Kiểm tra giá trị null. | `assertNotNull(order)` |
| `assertSame(expected, actual)` / `assertNotSame(...)` | Kiểm tra hai biến có cùng tham chiếu hay không. | `assertSame(cached, repository.find(id))` |
| `assertArrayEquals(expected, actual)` | So sánh nội dung mảng. | `assertArrayEquals(new int[]{1, 2}, result)` |
| `assertIterableEquals(expected, actual)` | So sánh phần tử của hai iterable theo thứ tự. | `assertIterableEquals(expectedIds, actualIds)` |
| `assertThrows(Type.class, executable)` | Xác nhận hành động ném ngoại lệ thuộc kiểu mong đợi. | `assertThrows(IllegalArgumentException.class, action)` |
| `assertDoesNotThrow(executable)` | Xác nhận hành động không ném ngoại lệ. | `assertDoesNotThrow(() -> service.refresh())` |

JUnit đặt giá trị mong đợi trước và giá trị thực tế sau trong `assertEquals(expected, actual)`. Giữ đúng thứ tự này giúp thông báo khi thất bại dễ đọc và nhất quán giữa các test.

### So sánh kết quả và điều kiện

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AccountServiceTest {

    @Test
    void activatesAccountAfterEmailConfirmation() {
        AccountService service = new AccountService();

        Account account = service.confirmEmail("user@example.com");

        assertNotNull(account);
        assertEquals("user@example.com", account.email());
        assertTrue(account.isActive());
        assertFalse(account.isLocked());
    }
}
```

Các assertion trên kiểm tra những kết quả độc lập: đối tượng được trả về, email được gắn đúng và trạng thái tài khoản phù hợp. Nếu một trong các điều kiện sai, JUnit chỉ rõ assertion tương ứng.

### Gom các kiểm tra liên quan bằng `assertAll`

Thông thường, JUnit dừng test tại assertion đầu tiên thất bại. Khi muốn kiểm tra nhiều thuộc tính độc lập của cùng một kết quả và nhận tất cả lỗi trong một lần chạy, dùng `assertAll`:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

assertAll("account after confirmation",
    () -> assertEquals("user@example.com", account.email()),
    () -> assertEquals(AccountStatus.ACTIVE, account.status()),
    () -> assertFalse(account.isLocked())
);
```

Các lambda được chạy và JUnit tổng hợp những lỗi phát sinh. Hãy xác nhận đối tượng khác null trước khi truy cập thuộc tính trong `assertAll`; nếu không, một lỗi null có thể tạo thêm lỗi phụ và làm báo cáo khó hiểu. Chỉ gom những kiểm tra có liên quan vào cùng một nhóm.

### Kiểm tra ngoại lệ

Khi đầu vào không hợp lệ, test nên xác nhận loại ngoại lệ mà hợp đồng công khai quy định. `assertThrows` trả về chính đối tượng ngoại lệ để có thể kiểm tra thêm thông điệp hoặc thuộc tính:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsAnEmptyCart() {
    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> orderService.placeOrder(List.of())
    );

    assertEquals("Cart must contain at least one item", error.getMessage());
}
```

Test này xác nhận cả loại lỗi lẫn thông điệp đã cam kết. Chỉ kiểm tra thông điệp khi nội dung đó là một phần hữu ích của hợp đồng; nếu thông điệp chỉ phục vụ ghi log hoặc có thể thay đổi theo ngôn ngữ, kiểm tra loại ngoại lệ và mã lỗi ổn định thường phù hợp hơn.

## 3. Khi nào nên dùng AssertJ?

AssertJ là thư viện assertion cho Java với API dạng fluent. Thay vì truyền một điều kiện boolean hoặc nhiều đối số cho một phương thức, ta bắt đầu bằng giá trị thực tế qua `assertThat(...)`, rồi nối các điều kiện mô tả điều cần xác nhận.

AssertJ hữu ích khi test thường xuyên kiểm tra:

- Chuỗi có chứa, bắt đầu bằng hoặc khớp mẫu nào đó.
- Collection có phần tử nào, có đúng thứ tự hay có đúng tập phần tử hay không.
- Thuộc tính của đối tượng hoặc cấu trúc dữ liệu lồng nhau.
- Ngoại lệ có đúng kiểu và thông điệp hay không.
- Nhiều điều kiện cần được gom lại để báo tất cả lỗi trong một lượt.

### Thêm AssertJ vào dự án

Nếu dự án dùng Gradle và đã có JUnit Jupiter, thêm AssertJ vào cấu hình test. Ví dụ dưới đây giả định dự án quản lý phiên bản thư viện tập trung bằng version catalog hoặc cơ chế dependency management:

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.assertj:assertj-core")
}
```

Nếu dự án chưa quản lý phiên bản tập trung, hãy khai báo phiên bản AssertJ đã được nhóm phê duyệt theo quy ước build của dự án. Không cần thêm AssertJ chỉ để thay một `assertEquals` đơn giản; hãy cân nhắc khi API fluent làm test dễ hiểu hơn.

### Viết lại cùng một kiểm tra bằng AssertJ

Ví dụ sau giả định `Order` là record có các accessor `id()`, `status()`, `lines()` và `total()`, còn `OrderLine` có accessor `sku()`:

```java
import static org.assertj.core.api.Assertions.assertThat;

@Test
void createsAnOrderWithExpectedContents() {
    Order order = orderService.placeOrder(cart);

    assertThat(order)
        .isNotNull()
        .extracting(Order::status)
        .isEqualTo(OrderStatus.PAID);

    assertThat(order.id()).isEqualTo("ORD-42");
    assertThat(order.lines())
        .extracting(OrderLine::sku)
        .containsExactly("SKU-01", "SKU-02");
}
```

Các biểu thức đọc gần với mô tả nghiệp vụ: đơn hàng khác null, trạng thái là `PAID`, mã đơn đúng và danh sách SKU có đúng phần tử theo đúng thứ tự. Nếu thứ tự không quan trọng, dùng `containsExactlyInAnyOrder(...)`. Nếu chỉ cần xác nhận một số phần tử có mặt, dùng `contains(...)`.

Một số phương thức AssertJ hay gặp:

| Phương thức | Ý nghĩa |
|---|---|
| `isEqualTo(value)` / `isNotEqualTo(value)` | So sánh giá trị mong đợi và thực tế. |
| `isNull()` / `isNotNull()` | Kiểm tra null. |
| `isTrue()` / `isFalse()` | Kiểm tra boolean. |
| `startsWith(...)`, `contains(...)`, `endsWith(...)` | Kiểm tra nội dung chuỗi. |
| `contains(...)`, `containsExactly(...)` | Kiểm tra phần tử của collection. |
| `containsExactlyInAnyOrder(...)` | Kiểm tra đủ phần tử mà không yêu cầu thứ tự. |
| `doesNotContain(...)`, `isEmpty()` | Xác nhận phần tử không tồn tại hoặc collection rỗng. |
| `hasSize(n)` | Kiểm tra số lượng phần tử. |
| `extracting(...)` | Lấy thuộc tính để tiếp tục kiểm tra. |
| `as("mô tả")` | Thêm ngữ cảnh cho thông báo thất bại. |

### Kiểm tra số và `BigDecimal`

Với kiểu số nguyên, `isEqualTo` thường đủ dùng. Với `BigDecimal`, cần để ý rằng `equals` phân biệt scale: `new BigDecimal("10.0")` không bằng `new BigDecimal("10.00")` theo `equals`, dù hai giá trị có cùng giá trị số học.

Nếu quy tắc nghiệp vụ chỉ quan tâm giá trị số, AssertJ cung cấp `isEqualByComparingTo`:

```java
import java.math.BigDecimal;

import static org.assertj.core.api.Assertions.assertThat;

BigDecimal total = invoice.total();

assertThat(total).isEqualByComparingTo(new BigDecimal("125000.00"));
```

Nếu scale là một phần của hợp đồng dữ liệu, hãy kiểm tra chính xác scale và giá trị bằng phép so sánh phù hợp. Không nên dùng phép so sánh bỏ qua scale khi hệ thống phải giữ quy ước số chữ số thập phân cụ thể.

## 4. Kiểm tra collection và đối tượng có cấu trúc

Collection thường cần nhiều hơn một phép so sánh bằng. Chọn assertion theo ý nghĩa của thứ tự và tập phần tử:

```java
List<String> actualSkus = order.lines().stream()
    .map(OrderLine::sku)
    .toList();

assertThat(actualSkus).contains("SKU-01");
assertThat(actualSkus).containsExactly("SKU-01", "SKU-02");
assertThat(actualSkus).containsExactlyInAnyOrder("SKU-02", "SKU-01");
assertThat(actualSkus).doesNotContain("SKU-99");
```

Các ví dụ trên là những lựa chọn thay thế tùy theo điều test cần xác nhận; trong một test cụ thể, chỉ giữ assertion phù hợp. `containsExactly` xác nhận cả số lượng, phần tử và thứ tự. `containsExactlyInAnyOrder` xác nhận đủ phần tử nhưng không ràng buộc thứ tự. `contains` chỉ yêu cầu các phần tử nêu ra xuất hiện.

Với DTO hoặc object lồng nhau, có thể kiểm tra từng thuộc tính bằng `extracting`:

```java
assertThat(order)
    .extracting(Order::id, Order::status)
    .containsExactly("ORD-42", OrderStatus.PAID);
```

Hoặc dùng `usingRecursiveComparison()` khi cần so sánh cấu trúc thuộc tính lồng nhau:

```java
assertThat(actualAddress)
    .usingRecursiveComparison()
    .isEqualTo(expectedAddress);
```

So sánh đệ quy hữu ích cho DTO có nhiều trường, nhưng có thể làm test quá nhạy với những thuộc tính không thuộc hành vi đang kiểm tra. Nếu chỉ một vài trường có ý nghĩa, kiểm tra trực tiếp những trường đó sẽ làm ý định test rõ hơn.

## 5. Kiểm tra ngoại lệ với AssertJ

AssertJ cung cấp `assertThatThrownBy` để diễn đạt kiểm tra lỗi theo dạng fluent:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void rejectsAnEmptyCart() {
    assertThatThrownBy(() -> orderService.placeOrder(List.of()))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessage("Cart must contain at least one item");
}
```

Nếu muốn kiểm tra một kiểu ngoại lệ cụ thể, có thể dùng `assertThatExceptionOfType`:

```java
import static org.assertj.core.api.Assertions.assertThatExceptionOfType;

assertThatExceptionOfType(IllegalArgumentException.class)
    .isThrownBy(() -> orderService.placeOrder(List.of()))
    .withMessage("Cart must contain at least one item");
```

Chọn một cách viết cho mỗi test để giữ ý định nhất quán. Không cần xác nhận toàn bộ stack trace hoặc thông tin nội bộ của ngoại lệ; tập trung vào loại lỗi, mã lỗi hay thông điệp có ý nghĩa với hợp đồng.

## 6. Gom nhiều assertion với SoftAssertions

Mặc định, một assertion thất bại sẽ làm phần còn lại của test không chạy. Khi kiểm tra một đối tượng có nhiều thuộc tính độc lập, AssertJ có `SoftAssertions` để thu thập lỗi và báo cùng lúc:

```java
import static org.assertj.core.api.SoftAssertions.assertSoftly;

@Test
void reportsAllInvalidOrderFields() {
    Order order = orderService.placeOrder(cart);
    assertThat(order).isNotNull();

    assertSoftly(softly -> {
        softly.assertThat(order.id()).isNotBlank();
        softly.assertThat(order.status()).isEqualTo(OrderStatus.PAID);
        softly.assertThat(order.lines()).hasSize(2);
        softly.assertThat(order.total()).isPositive();
    });
}
```

Khối `assertSoftly` thu thập các assertion thất bại rồi báo cáo khi kết thúc. Giống `assertAll` của JUnit, hãy bảo đảm đối tượng và các giá trị cần truy cập đã được chuẩn bị an toàn trước khi thực hiện những kiểm tra phụ thuộc vào chúng. Soft assertions phù hợp khi các điều kiện độc lập; nếu một điều kiện là tiền đề cho điều kiện tiếp theo, hãy kiểm tra tiền đề trước bằng assertion thông thường.

## 7. Chọn JUnit hay AssertJ?

Hai công cụ có thể cùng tồn tại trong một dự án. Không có quy tắc bắt buộc mọi test phải dùng một thư viện duy nhất; hãy chọn API phù hợp với độ phức tạp của phép kiểm tra và giữ phong cách nhất quán trong cùng một nhóm test.

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| So sánh số, chuỗi hoặc boolean đơn giản | JUnit | Có sẵn, ngắn và không thêm phụ thuộc. |
| Xác nhận ngoại lệ cơ bản | JUnit `assertThrows` | Trả về ngoại lệ để kiểm tra thêm. |
| Kiểm tra collection theo thứ tự hoặc không theo thứ tự | AssertJ | API `containsExactly` và `containsExactlyInAnyOrder` diễn đạt rõ ý định. |
| Kiểm tra nhiều thuộc tính của object | AssertJ hoặc JUnit `assertAll` | Chọn cách tạo thông báo dễ hiểu và ít lặp hơn. |
| So sánh `BigDecimal` theo giá trị số học | AssertJ | `isEqualByComparingTo` diễn đạt trực tiếp cách so sánh. |
| Không muốn thêm thư viện test | JUnit | Các assertion phổ biến đã có sẵn. |

Một quy tắc thực tế là bắt đầu với JUnit. Khi test có nhiều phép kiểm tra collection, object hoặc ngoại lệ và cách viết trở nên khó đọc, cân nhắc AssertJ. Đừng chuyển thư viện chỉ vì một assertion đơn lẻ có cú pháp khác; lợi ích cần thể hiện ở sự rõ ràng của cả test.

## 8. Viết assertion giúp test bền vững

Assertion kiểm tra hành vi đã công bố, vì vậy cần tránh những kiểu kiểm tra khiến test phụ thuộc vào chi tiết triển khai:

- **Ưu tiên kết quả có ý nghĩa.** Kiểm tra đơn hàng được tạo đúng trạng thái, số tiền và mặt hàng thay vì xác minh mọi phương thức nội bộ đã được gọi.
- **Dùng assertion cụ thể.** `assertNotNull(value)` giải thích rõ điều kiện hơn `assertTrue(value != null)`; `containsExactly(...)` diễn đạt ý định rõ hơn so với so sánh một chuỗi mô tả collection.
- **Không kiểm tra quá mức.** Chỉ xác nhận các thuộc tính thuộc hành vi của test. Kiểm tra mọi field có thể khiến một thay đổi cấu trúc vô hại làm test hỏng.
- **Giữ thông báo hữu ích.** Dùng tên test mô tả hành vi; khi cần, thêm ngữ cảnh qua `as("mô tả")` của AssertJ hoặc thông điệp của JUnit.
- **Chú ý giá trị biên.** Với quy tắc ngưỡng, xác nhận giá trị ngay dưới, đúng tại và ngay trên ngưỡng. Assertion phải so sánh kết quả với từng giá trị mong đợi rõ ràng.
- **Kiểm soát dữ liệu và phụ thuộc.** Dùng stub hoặc fake để cung cấp phản hồi xác định; assertion khi đó tập trung vào hành vi của thành phần đang kiểm tra.
- **Tránh kiểm tra thời gian tuyệt đối thiếu kiểm soát.** Truyền `Clock` hoặc cố định thời điểm trong test để kết quả không thay đổi theo thời gian chạy.

Với số thực dấu phẩy động, không nên so sánh bằng tuyệt đối nếu phép tính có sai số làm tròn. JUnit hỗ trợ assertion có delta, ví dụ `assertEquals(expected, actual, 0.001)`. Với tiền tệ, ưu tiên kiểu biểu diễn và quy tắc làm tròn rõ ràng như `BigDecimal`, sau đó chọn phép so sánh phù hợp với scale của nghiệp vụ.

## 9. Một quy trình chọn và đọc assertion

Khi viết một test mới trong vòng TDD, có thể thực hiện theo các bước sau:

1. Viết tên test mô tả điều kiện và kết quả mong đợi.
2. Chọn giá trị thực tế cần kiểm tra: giá trị trả về, trạng thái, danh sách, ngoại lệ hoặc tương tác thuộc hợp đồng.
3. Dùng assertion JUnit đơn giản trước; chọn AssertJ nếu biểu thức fluent làm ý định rõ hơn.
4. Chạy test và đọc thông báo thất bại. Xác nhận test đỏ do kết quả sai như dự kiến, không phải do lỗi biên dịch hoặc môi trường.
5. Viết mã sản phẩm để test chuyển xanh, sau đó refactor và chạy lại test.
6. Nếu assertion khó viết, xem lại giao diện và ranh giới phụ thuộc. Có thể test đang phải truy cập quá nhiều trạng thái hoặc thành phần đang gánh nhiều trách nhiệm.

Assertion không làm test tốt chỉ nhờ số lượng. Một phép kiểm tra chính xác, gắn với hợp đồng và có thông báo rõ thường có giá trị hơn nhiều assertion trùng lặp. Dùng JUnit cho các xác nhận phổ biến và AssertJ khi biểu thức fluent giúp mô tả dữ liệu phong phú hơn; cả hai đều hỗ trợ mục tiêu của TDD là nhận phản hồi nhanh và giữ hành vi đúng khi thiết kế thay đổi.
