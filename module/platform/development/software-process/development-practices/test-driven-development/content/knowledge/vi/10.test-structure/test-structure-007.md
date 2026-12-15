# Thiết kế helper kiểm thử ngắn và giữ điều kiện quan trọng dễ nhìn thấy

Một bài kiểm thử tốt cho người đọc biết ba điều: tình huống đang được kiểm tra, hành động được thực hiện và kết quả mong đợi. Helper kiểm thử giúp giảm phần chuẩn bị lặp lại, nhưng nếu helper che giấu dữ liệu quyết định kết quả hoặc giấu luôn các assertion, người đọc sẽ phải mở nhiều nơi mới hiểu được bài test. Vì vậy, hãy thiết kế helper đủ ngắn để giảm nhiễu và giữ các điều kiện nghiệp vụ quan trọng ngay trong phương thức kiểm thử.

Trong Test-Driven Development (TDD), kiểm thử là một phần của vòng phản hồi Red–Green–Refactor và cũng là tài liệu sống về hành vi của hệ thống. Cấu trúc kiểm thử rõ ràng giúp nhận ra yêu cầu nào đang được xác minh, trường hợp biên nào còn thiếu và thay đổi nào làm hành vi khác đi. Một helper hữu ích làm cho ý định ấy dễ đọc hơn.

## 1. Bài kiểm thử cần kể được một câu chuyện ngắn

Phần lớn kiểm thử đơn vị có thể tổ chức theo ba bước Arrange – Act – Assert:

1. **Arrange – Chuẩn bị:** tạo dữ liệu và các phụ thuộc cần thiết cho tình huống.
2. **Act – Thực hiện:** gọi hành vi đang được kiểm tra, thường chỉ một hành động chính.
3. **Assert – Xác nhận:** kiểm tra kết quả hoặc tác động quan sát được.

Ví dụ, một kiểm thử chính sách vận chuyển nên giúp người đọc nhận ra đơn hàng có tổng tiền bằng ngưỡng tối thiểu và được giao trong nước. Khi đọc tên kiểm thử, dữ liệu đầu vào và assertion, người đọc có thể hiểu vì sao kết quả mong đợi là miễn phí vận chuyển.

Helper nên làm phần Arrange ngắn hơn mà vẫn để lộ dữ kiện quyết định. Phần Act và Assert thường nên ở ngay trong test method, vì đây là trọng tâm của tình huống.

## 2. Khi nào nên tạo helper?

Tạo helper khi có một phần chuẩn bị lặp lại, dài hoặc ít quan trọng đối với hành vi đang kiểm tra. Ví dụ:

- Tạo đối tượng miền có nhiều trường bắt buộc, trong đó phần lớn có giá trị mặc định giống nhau giữa các test.
- Chuẩn bị một người dùng đã xác thực, một đơn hàng đã thanh toán hoặc một bản ghi có trạng thái nền ổn định.
- Tạo dữ liệu mẫu có cấu trúc phức tạp như danh sách dòng đơn hàng, địa chỉ hoặc phản hồi từ một phụ thuộc giả.
- Dọn tài nguyên hoặc mở rộng một thao tác thiết lập có quy tắc rõ ràng, chẳng hạn đăng ký rồi hủy đăng ký listener.

Trước khi trích xuất, hãy tự hỏi: phần này có lặp lại thật không, có làm người đọc khó nhận ra tình huống không, và tên helper có thể mô tả chính xác điều nó tạo ra không? Nếu một đoạn chỉ xuất hiện một lần và đã ngắn, giữ nó ngay trong test method thường dễ hiểu hơn.

Một helper tốt thường có phạm vi nhỏ, một trách nhiệm và tên theo ngôn ngữ miền. `anOrderWith(...)`, `aPaidMember()` hoặc `givenInventory(...)` truyền đạt ý định rõ hơn các tên chung chung như `setup()`, `prepareData()` hay `createObject()`.

## 3. Giữ điều kiện quyết định ở nơi dễ nhìn thấy

Không phải mọi dữ liệu đều có mức độ quan trọng như nhau. Có thể chia dữ liệu kiểm thử thành hai nhóm:

- **Dữ liệu nền:** mã định danh giả, thời điểm cố định, ghi chú hoặc trường bắt buộc không ảnh hưởng đến quy tắc đang kiểm tra. Có thể đặt các giá trị này trong helper với mặc định ổn định.
- **Điều kiện quyết định:** ngưỡng số tiền, vai trò người dùng, trạng thái, quyền truy cập, loại khách hàng hoặc dữ liệu biên làm thay đổi kết quả. Hãy thể hiện chúng trực tiếp trong test method hoặc truyền bằng tham số có tên và giá trị dễ hiểu.

Ví dụ, helper `anEligibleOrder()` có thể tự đặt tổng tiền đúng ngưỡng, địa chỉ trong nước và trạng thái đã thanh toán. Khi test gọi helper này, người đọc không biết điều kiện nào làm đơn hàng đủ điều kiện. Tên helper cũng có thể khiến người viết vô tình giả định kết quả thay vì mô tả đầu vào.

Một cách rõ hơn là truyền các điều kiện quan trọng vào helper:

```java
Order order = anOrderWith(500_000, Destination.DOMESTIC);
assertTrue(policy.hasFreeShipping(order));
```

Giá trị `500_000` và `Destination.DOMESTIC` xuất hiện ngay trong test, nên người đọc thấy được ranh giới nghiệp vụ. Helper có thể tự điền mã đơn hàng, khách hàng, thời điểm tạo và các trường nền khác.

Tránh dùng tham số boolean không có ý nghĩa tự giải thích như `createOrder(true, false, true)`. Java không hỗ trợ named arguments; hãy dùng enum, kiểu dữ liệu nhỏ hoặc builder có phương thức mang tên rõ ràng để thể hiện lựa chọn quan trọng.

## 4. Ví dụ JUnit 5: helper rút gọn dữ liệu nền

Giả sử cửa hàng miễn phí vận chuyển khi đơn hàng có tổng tiền từ 500.000 đồng trở lên và điểm đến ở trong nước. Hai điều kiện này quyết định kết quả, nên cần xuất hiện rõ trong các bài kiểm thử.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;

import org.junit.jupiter.api.Test;

enum Destination {
    DOMESTIC,
    INTERNATIONAL
}

enum OrderStatus {
    PAID
}

record Order(
        String id,
        String customerId,
        long subtotal,
        Destination destination,
        OrderStatus status,
        Instant createdAt) {}

final class ShippingPolicy {
    boolean hasFreeShipping(Order order) {
        return order.subtotal() >= 500_000
                && order.destination() == Destination.DOMESTIC;
    }
}

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @Test
    void grantsFreeShippingAtTheMinimumForDomesticOrders() {
        Order order = anOrderWith(500_000, Destination.DOMESTIC);

        assertTrue(policy.hasFreeShipping(order));
    }

    @Test
    void doesNotGrantFreeShippingOneUnitBelowTheMinimum() {
        Order order = anOrderWith(499_999, Destination.DOMESTIC);

        assertFalse(policy.hasFreeShipping(order));
    }

    @Test
    void doesNotGrantFreeShippingForInternationalOrders() {
        Order order = anOrderWith(500_000, Destination.INTERNATIONAL);

        assertFalse(policy.hasFreeShipping(order));
    }

    private static Order anOrderWith(
            long subtotal,
            Destination destination) {
        return new Order(
                "order-1",
                "customer-1",
                subtotal,
                destination,
                OrderStatus.PAID,
                Instant.parse("2026-12-15T00:00:00Z"));
    }
}
```

Helper `anOrderWith` gom các trường nền như mã đơn, mã khách hàng, trạng thái và thời điểm tạo. Hai điều kiện nghiệp vụ quan trọng là tổng tiền và điểm đến vẫn nằm trong lời gọi helper ở từng test. Assertion cũng ở ngay trong test method, nên người đọc thấy rõ hành vi được mong đợi.

Ví dụ này minh họa cấu trúc, không phụ thuộc vào một thư viện tạo dữ liệu cụ thể. Trong dự án thực tế, có thể dùng constructor, factory hoặc builder hiện có của mô hình miền. Hãy chọn cách ít mã nhất mà vẫn cho thấy các điều kiện quan trọng.

## 5. Dùng builder khi có nhiều trường có ý nghĩa

Factory method với tham số rõ ràng phù hợp khi chỉ có một vài điều kiện cần thay đổi. Nếu đối tượng có nhiều thuộc tính độc lập và nhiều test cần chọn các tổ hợp khác nhau, test data builder có thể giúp dễ đọc hơn:

```java
Order order = anOrder()
        .withSubtotal(500_000)
        .shippedTo(Destination.DOMESTIC)
        .withStatus(OrderStatus.PAID)
        .build();
```

Các phương thức builder nên dùng tên diễn đạt ý nghĩa miền, không chỉ lặp lại tên setter chung chung. Mặc định của builder cần hợp lệ và ổn định. Nếu một giá trị mặc định ảnh hưởng đến kết quả của test, hãy ghi đè nó ngay trong test để điều kiện không bị ẩn.

Không cần tạo một builder tổng quát cho mọi kiểu dữ liệu. Nếu chỉ một hoặc hai test cần đối tượng phức tạp, một factory method nhỏ thường đủ. Nếu builder có hàng chục phương thức, nhiều trạng thái trung gian hoặc logic điều kiện phức tạp, nó có thể đang trở thành một ngôn ngữ riêng khó học hơn chính mô hình cần kiểm thử.

## 6. Giữ assertion dễ đọc và có ý nghĩa

Với một hoặc hai assertion đơn giản, đặt chúng trực tiếp trong test method:

```java
assertEquals(500_000, order.subtotal());
assertTrue(policy.hasFreeShipping(order));
```

Không cần tạo helper như `verifyResult(order)` chỉ để bọc một assertion dễ hiểu. Helper kiểu này buộc người đọc chuyển sang nơi khác để biết điều gì thực sự được kiểm tra.

Có thể trích xuất assertion khi một bất biến miền phức tạp được xác minh lặp lại ở nhiều nơi. Khi đó, tên helper phải nói rõ điều kiện được xác nhận, ví dụ `assertOrderIsReadyForDispatch(order)`. Helper nên giữ các assertion có liên quan với nhau và cung cấp thông báo lỗi hữu ích. Tránh tên mơ hồ như `check()`, `verify()` hoặc `assertValid()` nếu không nói rõ hợp lệ theo quy tắc nào.

JUnit 5 có `assertAll` để nhóm nhiều kiểm tra độc lập trên cùng một đối tượng:

```java
import static org.junit.jupiter.api.Assertions.assertAll;

assertAll(
        () -> assertEquals(OrderStatus.PAID, order.status()),
        () -> assertEquals(500_000, order.subtotal()),
        () -> assertEquals(Destination.DOMESTIC, order.destination()));
```

Chỉ nhóm các điều kiện cùng mô tả một kết quả hoặc một trạng thái. Nếu các assertion kiểm tra nhiều hành vi không liên quan, tách thành các test riêng sẽ giúp lỗi dễ định vị hơn.

## 7. Những kiểu helper làm giảm chất lượng kiểm thử

| Kiểu helper | Vấn đề | Cách cải thiện |
|---|---|---|
| Helper quá tổng quát như `createObject(a, b, c, d)` | Người đọc phải nhớ ý nghĩa từng tham số và kiểu đối tượng được tạo | Đổi sang tên theo miền và kiểu tham số có ý nghĩa |
| Helper không tham số như `eligibleOrder()` | Các điều kiện quyết định bị giấu trong phần thân helper | Truyền điều kiện quan trọng vào test hoặc builder |
| Helper chứa cả Arrange, Act và Assert | Test method không còn cho thấy hành vi chính | Giữ hành động và kỳ vọng ở test; chỉ trích xuất phần chuẩn bị lặp lại |
| Chuỗi helper gọi lồng nhau nhiều tầng | Muốn hiểu dữ liệu phải lần theo nhiều file hoặc phương thức | Giữ một tầng factory/builder ngắn và dễ mở ra xem |
| Assertion helper kiểm tra quá nhiều thứ | Tên gọi không thể hiện hết các kỳ vọng, lỗi khó định vị | Chia assertion theo một bất biến có ý nghĩa hoặc đặt assertion ngay trong test |
| Helper sao chép logic của mã sản phẩm | Kiểm thử có thể lặp lại cùng một lỗi với phần triển khai | Tạo dữ liệu đầu vào độc lập và xác nhận kết quả theo yêu cầu |
| Fixture dùng chung có thể bị thay đổi | Test phụ thuộc thứ tự chạy và gây lỗi chập chờn | Tạo fixture mới cho mỗi test, tránh chia sẻ trạng thái có thể biến đổi |

Đặc biệt, không nên đưa điều kiện nghiệp vụ vào helper chỉ để test method ngắn hơn. Một test ba dòng nhưng phải mở bốn helper để hiểu dữ liệu thường khó đọc hơn một test sáu dòng với đầu vào được viết rõ.

## 8. Tổ chức setup và trạng thái trong JUnit

`@BeforeEach` hữu ích khi nhiều test trong cùng lớp cần một thiết lập nền giống nhau, chẳng hạn tạo service với các phụ thuộc ổn định. Tuy nhiên, nếu mỗi test cần trạng thái khác nhau, hãy tạo trạng thái đó trong test method hoặc qua factory có tham số. Đừng để `@BeforeEach` âm thầm tạo một tình huống đặc biệt mà tên test không thể hiện.

Một số nguyên tắc thực hành:

- Dùng đối tượng mới cho mỗi test nếu đối tượng có trạng thái có thể thay đổi.
- Truyền thời gian cố định, dữ liệu ngẫu nhiên xác định hoặc test double vào phụ thuộc để kiểm thử có thể chạy lặp lại.
- Dùng `@AfterEach` hoặc `try-with-resources` khi cần giải phóng tài nguyên; tên helper dọn dẹp nên nói rõ tài nguyên nào được đóng.
- Với kiểm thử tham số hóa, đặt tên tham số và nguồn dữ liệu sao cho mỗi hàng thể hiện một trường hợp nghiệp vụ dễ nhận biết.
- Tránh đưa dữ liệu quan trọng vào biến static dùng chung hoặc cấu hình môi trường không hiển thị trong test.

## 9. Danh sách tự rà soát

Trước khi hoàn tất một test method, hãy xem lại:

1. Tên test có nêu tình huống và kết quả mong đợi không?
2. Người đọc có nhận ra ngay dữ liệu nào làm thay đổi kết quả không?
3. Helper có loại bỏ phần chuẩn bị lặp lại mà vẫn giữ điều kiện quan trọng hiển thị không?
4. Tên helper có diễn đạt hành vi miền và các tham số có ý nghĩa rõ ràng không?
5. Hành động được kiểm tra và assertion có nằm ở nơi dễ nhìn thấy không?
6. Có thể hiểu test mà không phải lần theo nhiều tầng helper không?
7. Test có độc lập, xác định và chạy được riêng không?

Trong TDD, hãy để mỗi test mới mô tả một hành vi cụ thể trước khi triển khai hành vi đó. Khi refactor cấu trúc test, giữ nguyên điều kiện và kỳ vọng, rồi chạy lại kiểm thử. Helper tốt làm cho phần lặp lại biến mất khỏi tầm nhìn, đồng thời làm cho lý do test thành công hoặc thất bại trở nên rõ ràng hơn.
