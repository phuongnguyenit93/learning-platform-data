# Xác định quy tắc bất biến và các chuyển trạng thái

Trước khi viết kiểm thử theo Test-Driven Development (TDD), cần hiểu đối tượng đang được kiểm tra phải luôn tuân theo quy tắc nào và hành vi của nó thay đổi ra sao khi nhận một yêu cầu. **Quy tắc bất biến (invariant)** mô tả điều phải luôn đúng trong mọi trạng thái hợp lệ. **Chuyển trạng thái (state transition)** mô tả cách một đối tượng đi từ trạng thái hiện tại sang trạng thái tiếp theo khi một lệnh hợp lệ được thực hiện.

Phân tích hai yếu tố này giúp biến yêu cầu nghiệp vụ thành các ca kiểm thử có thể quan sát được. Thay vì chỉ kiểm tra một phương thức trả về giá trị nào đó, nhóm có thể xác nhận rằng dữ liệu luôn hợp lệ, lệnh chỉ được chấp nhận trong điều kiện phù hợp và hệ thống không đi vào một trạng thái bị cấm. Đây là nền tảng để thực hành Red–Green–Refactor, dùng JUnit, kiểm tra trường hợp biên và kiểm soát phụ thuộc một cách có chủ đích.

## 1. Vì sao cần phân tích hành vi trước khi viết kiểm thử?

Một yêu cầu thường được mô tả bằng câu chữ như “đơn hàng đã thanh toán mới được giao” hoặc “số dư tài khoản không được âm”. Nếu viết kiểm thử ngay mà chưa làm rõ ý nghĩa, lập trình viên có thể bỏ sót trường hợp biên, cho phép một thao tác ở sai thời điểm hoặc kiểm tra chi tiết triển khai thay vì quy tắc nghiệp vụ.

Phân tích hành vi trả lời ba câu hỏi:

1. **Điều gì luôn phải đúng?** Đây là các bất biến của miền nghiệp vụ.
2. **Đối tượng có thể ở những trạng thái nào?** Đây là tập trạng thái hợp lệ và ý nghĩa của từng trạng thái.
3. **Điều kiện nào cho phép chuyển từ trạng thái này sang trạng thái khác?** Đây là các lệnh, điều kiện bảo vệ và kết quả của chuyển trạng thái.

Ví dụ, với đơn hàng, “tổng tiền không âm” là bất biến; `DRAFT`, `CONFIRMED`, `PAID` và `SHIPPED` là các trạng thái; lệnh `pay` chỉ được chấp nhận khi đơn hàng đã xác nhận và số tiền thanh toán đúng bằng tổng tiền. Khi những quy tắc này rõ ràng, ta có thể viết kiểm thử trước khi quyết định cấu trúc lớp hoặc cách lưu dữ liệu.

## 2. Quy tắc bất biến là gì?

Một **bất biến** là điều kiện phải đúng đối với mọi trạng thái hợp lệ trong phạm vi mà quy tắc áp dụng. Bất biến có thể liên quan đến một đối tượng riêng lẻ hoặc quan hệ giữa nhiều đối tượng.

Ví dụ:

- Mỗi dòng hàng phải có số lượng lớn hơn 0.
- Đơn giá không được âm.
- Tổng tiền đơn hàng bằng tổng thành tiền của các dòng hàng.
- Tài khoản đang hoạt động không được có số dư âm nếu nghiệp vụ không cho phép thấu chi.
- Một đơn hàng ở trạng thái `SHIPPED` phải từng được thanh toán thành công.
- Một lượt đặt chỗ không thể đồng thời được xem là vừa `CONFIRMED` vừa `CANCELLED` nếu mô hình chỉ cho phép một trạng thái hiện tại.

Bất biến giúp xác định ranh giới giữa dữ liệu hợp lệ và dữ liệu không hợp lệ. Khi một thao tác thành công, bất biến phải tiếp tục đúng sau thao tác đó. Khi thao tác bị từ chối, trạng thái hợp lệ trước đó thường phải được giữ nguyên, trừ khi nghiệp vụ quy định rõ rằng việc từ chối cũng tạo ra một thay đổi được ghi nhận, chẳng hạn tăng bộ đếm số lần đăng nhập sai.

### Bất biến khác gì với kiểm tra đầu vào?

Kiểm tra đầu vào thường xác nhận một giá trị tại một điểm cụ thể, chẳng hạn số lượng người dùng nhập phải lớn hơn 0. Bất biến diễn đạt quy tắc tổng quát mà hệ thống phải duy trì trong suốt vòng đời đối tượng. Kiểm tra đầu vào có thể là một cách bảo vệ bất biến, nhưng không phải bất kỳ điều kiện kiểm tra nào cũng là bất biến.

Ví dụ, “mã khuyến mãi phải tồn tại khi người dùng nhập mã” là điều kiện của một thao tác áp dụng mã. “Tổng tiền sau giảm giá không được âm” có thể là bất biến của đơn hàng sau khi áp dụng mọi chính sách giá.

Một số quy tắc chỉ áp dụng trong một phạm vi trạng thái. Chẳng hạn, “đơn hàng đã thanh toán phải có khoản thanh toán tương ứng với tổng tiền” áp dụng cho trạng thái `PAID` và các trạng thái sau đó. Hãy ghi rõ phạm vi trong mô tả thay vì gọi một điều kiện có giới hạn là đúng với mọi trạng thái.

### Phân loại quy tắc để không bỏ sót

| Nhóm quy tắc | Câu hỏi cần đặt ra | Ví dụ |
|---|---|---|
| Bất biến dữ liệu | Giá trị hoặc quan hệ nào luôn phải hợp lệ? | Số lượng dòng hàng lớn hơn 0; tổng tiền không âm. |
| Bất biến theo trạng thái | Trạng thái nào đòi hỏi dữ liệu hoặc điều kiện đi kèm? | `SHIPPED` chỉ có thể xuất hiện sau khi thanh toán thành công. |
| Tiền điều kiện (precondition) | Điều gì phải đúng trước khi chấp nhận lệnh? | Chỉ xác nhận đơn hàng `DRAFT` có ít nhất một dòng hàng. |
| Hậu điều kiện (postcondition) | Điều gì phải đúng sau khi lệnh thành công? | Sau `pay`, trạng thái là `PAID` và khoản thanh toán bằng tổng tiền. |
| Quy tắc từ chối | Khi nào lệnh không hợp lệ và điều gì phải được giữ nguyên? | Không giao đơn hàng chưa thanh toán; trạng thái vẫn là `CONFIRMED`. |

Tiền điều kiện và hậu điều kiện mô tả một thao tác cụ thể. Bất biến mô tả điều phải được duy trì qua mọi thao tác hợp lệ trong phạm vi của nó. Một tiền điều kiện có thể giúp bảo vệ bất biến, còn hậu điều kiện có thể xác nhận rằng thao tác đã giữ được bất biến.

## 3. Trạng thái và chuyển trạng thái

**Trạng thái** mô tả tình trạng hiện tại của một đối tượng tại một thời điểm. Trạng thái cần đủ rõ để xác định những hành vi nào được phép tiếp theo. **Chuyển trạng thái** là sự thay đổi trạng thái do một lệnh hoặc sự kiện gây ra.

Có thể mô tả một chuyển trạng thái bằng cấu trúc:

`Trạng thái hiện tại + Lệnh + Điều kiện bảo vệ -> Trạng thái mới + Kết quả`

Trong đó:

- **Trạng thái hiện tại:** Tình trạng của đối tượng trước thao tác.
- **Lệnh (command):** Yêu cầu thay đổi do người dùng hoặc thành phần khác gửi đến.
- **Điều kiện bảo vệ (guard):** Quy tắc phải được thỏa mãn để lệnh được chấp nhận.
- **Trạng thái mới:** Tình trạng sau khi thao tác thành công.
- **Kết quả:** Dữ liệu trả về hoặc sự kiện nghiệp vụ được ghi nhận.

Ví dụ, lệnh `ship` chỉ được chấp nhận khi đơn hàng đang ở trạng thái `PAID`. Nếu trạng thái hiện tại là `CONFIRMED`, lệnh bị từ chối và đơn hàng vẫn ở trạng thái `CONFIRMED`.

### Bảng chuyển trạng thái

Bảng chuyển trạng thái liệt kê các lệnh có thể thực hiện trong từng trạng thái. Bảng này hữu ích để phát hiện nhánh chưa được mô tả và để lập kế hoạch kiểm thử.

| Trạng thái hiện tại | Lệnh | Điều kiện | Trạng thái sau thành công |
|---|---|---|---|
| `DRAFT` | `confirm` | Có ít nhất một dòng hàng hợp lệ | `CONFIRMED` |
| `DRAFT` | `cancel` | Đơn hàng chưa được xác nhận | `CANCELLED` |
| `CONFIRMED` | `pay` | Số tiền thanh toán bằng tổng tiền đơn hàng | `PAID` |
| `CONFIRMED` | `cancel` | Chưa thanh toán | `CANCELLED` |
| `PAID` | `ship` | Thanh toán đã được ghi nhận | `SHIPPED` |
| `SHIPPED` | — | Không có chuyển trạng thái trong mô hình ví dụ | `SHIPPED` |
| `CANCELLED` | — | Trạng thái kết thúc; không thể tiếp tục xử lý đơn | `CANCELLED` |

Lệnh không có trong bảng là lệnh không hợp lệ theo mô hình này. Chẳng hạn, không thể thanh toán đơn hàng đang `DRAFT`, giao đơn hàng `CONFIRMED` chưa thanh toán hoặc hủy đơn hàng đã `PAID`. Một hệ thống thực tế có thể có thêm hoàn tiền, giao một phần hoặc mở lại đơn hàng; khi đó cần bổ sung trạng thái và quy tắc tương ứng theo nghiệp vụ đã được xác nhận.

### Sơ đồ trạng thái của đơn hàng ví dụ

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm / có dòng hàng
    DRAFT --> CANCELLED: cancel
    CONFIRMED --> PAID: pay / đúng tổng tiền
    CONFIRMED --> CANCELLED: cancel / chưa thanh toán
    PAID --> SHIPPED: ship
```

Sơ đồ thể hiện các đường chuyển trạng thái được cho phép. Những đường không xuất hiện là các trường hợp cần được kiểm thử từ chối. Với hệ thống có nhiều trạng thái hoặc điều kiện phức tạp, có thể chia sơ đồ theo từng nhóm nghiệp vụ để tránh khó đọc.

## 4. Ví dụ phân tích: vòng đời của một đơn hàng

Giả sử hệ thống bán hàng có yêu cầu sau:

1. Đơn hàng mới được tạo ở trạng thái `DRAFT`.
2. Mỗi dòng hàng có đơn giá không âm và số lượng lớn hơn 0.
3. Chỉ xác nhận đơn hàng có ít nhất một dòng hàng.
4. Chỉ thanh toán đơn hàng đã xác nhận; khoản thanh toán phải bằng tổng tiền.
5. Chỉ giao đơn hàng đã thanh toán.
6. Đơn hàng chỉ được hủy trước khi thanh toán.

Từ yêu cầu đó, ta rút ra các bất biến:

| Mã | Bất biến | Phạm vi |
|---|---|---|
| I1 | Đơn giá của mỗi dòng hàng không âm. | Mọi đơn hàng |
| I2 | Số lượng của mỗi dòng hàng lớn hơn 0. | Mọi dòng hàng |
| I3 | Tổng tiền bằng tổng `đơn giá × số lượng` của các dòng hàng và không âm. | Mọi đơn hàng có dữ liệu hợp lệ |
| I4 | Nếu trạng thái là `PAID` hoặc `SHIPPED`, khoản thanh toán đã ghi nhận phải bằng tổng tiền. | Trạng thái đã thanh toán |
| I5 | Trạng thái `SHIPPED` chỉ xuất hiện sau `PAID`. | Mọi đơn hàng |
| I6 | Trạng thái `CANCELLED` không thể quay lại luồng xác nhận, thanh toán hoặc giao hàng. | Đơn hàng đã hủy |

Tiếp theo, xác định các lệnh và điều kiện:

- `confirm`: trạng thái hiện tại phải là `DRAFT`, danh sách dòng hàng không rỗng.
- `pay(amount)`: trạng thái hiện tại phải là `CONFIRMED`, `amount` phải bằng tổng tiền.
- `ship`: trạng thái hiện tại phải là `PAID`.
- `cancel`: trạng thái hiện tại phải là `DRAFT` hoặc `CONFIRMED`.

Việc phân tích này cũng làm lộ ra câu hỏi cần xác nhận với người phụ trách nghiệp vụ: đơn hàng tổng tiền bằng 0 có được thanh toán với số tiền 0 không? Đơn hàng đã hủy có được tạo lại từ dữ liệu cũ không? Trong bài ví dụ, ta giả định thanh toán đúng tổng tiền, kể cả tổng tiền bằng 0; đơn hàng đã hủy là trạng thái kết thúc. Nếu chính sách thực tế khác, phải sửa mô hình trước khi viết kiểm thử.

## 5. Chuyển quy tắc thành kiểm thử bằng JUnit Jupiter

Trong TDD, mỗi quy tắc nên được chuyển thành một ví dụ kiểm thử có thể quan sát. Bắt đầu từ một hành vi nhỏ, chạy kiểm thử để thấy Red, triển khai vừa đủ để đạt Green rồi Refactor. Với mô hình trạng thái, mỗi ca thường có ba phần:

- **Given:** Tạo đối tượng ở trạng thái ban đầu và chuẩn bị dữ liệu.
- **When:** Gửi lệnh cần kiểm tra.
- **Then:** Xác nhận trạng thái, dữ liệu và kết quả sau lệnh.

Given–When–Then là cách diễn đạt kịch bản; nó tương thích với Arrange–Act–Assert trong cấu trúc kiểm thử.

### Mô hình Java tối giản

Ví dụ sau dùng số nguyên `long` để biểu diễn đơn vị tiền nhỏ nhất, tránh sai số dấu phẩy động trong phép tính tiền. Mẫu dùng `record` nên cần Java 16 trở lên; nếu dự án dùng phiên bản cũ hơn, có thể thay `OrderLine` bằng một lớp thông thường có constructor và getter tương đương. Các lớp được rút gọn để tập trung vào bất biến và chuyển trạng thái.

```java
import java.util.List;

record OrderLine(long unitPrice, int quantity) {
    OrderLine {
        if (unitPrice < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    long subtotal() {
        return Math.multiplyExact(unitPrice, quantity);
    }
}

enum OrderStatus {
    DRAFT, CONFIRMED, PAID, SHIPPED, CANCELLED
}

final class Order {
    private final List<OrderLine> lines;
    private OrderStatus status = OrderStatus.DRAFT;
    private Long paidAmount;

    Order(List<OrderLine> lines) {
        this.lines = List.copyOf(lines);
    }

    OrderStatus status() {
        return status;
    }

    Long paidAmount() {
        return paidAmount;
    }

    long total() {
        long result = 0L;
        for (OrderLine line : lines) {
            result = Math.addExact(result, line.subtotal());
        }
        return result;
    }

    void confirm() {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    void pay(long amount) {
        requireStatus(OrderStatus.CONFIRMED);
        if (amount != total()) {
            throw new IllegalArgumentException("Payment must equal order total");
        }
        paidAmount = amount;
        status = OrderStatus.PAID;
    }

    void ship() {
        requireStatus(OrderStatus.PAID);
        status = OrderStatus.SHIPPED;
    }

    void cancel() {
        if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("Order cannot be cancelled in this state");
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new IllegalStateException(
                "Expected " + expected + " but was " + status
            );
        }
    }
}
```

`OrderLine` bảo vệ bất biến về đơn giá và số lượng ngay khi tạo dòng hàng. `Order` giữ danh sách bất biến bằng `List.copyOf`, tính tổng từ các dòng hàng và kiểm soát chuyển trạng thái qua các phương thức nghiệp vụ. `paidAmount` chỉ được gán khi thanh toán hợp lệ; vì vậy các trạng thái `PAID` và `SHIPPED` có khoản thanh toán tương ứng.

Trong hệ thống thực tế, có thể cần thêm mã đơn hàng, khách hàng, địa chỉ giao hàng, giao dịch thanh toán và cơ chế lưu trữ. Những chi tiết đó không làm thay đổi cách phân tích: hãy xác định quy tắc miền nghiệp vụ trước, sau đó quyết định phụ thuộc nào cần được kiểm thử riêng.

### Kiểm thử bất biến dữ liệu

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderLineTest {
    @Test
    void rejectsNegativeUnitPrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(-1L, 1)
        );
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(10_000L, 0)
        );
    }

    @Test
    void calculatesSubtotalFromPriceAndQuantity() {
        var line = new OrderLine(12_500L, 3);

        assertEquals(37_500L, line.subtotal());
    }
}
```

Các kiểm thử này xác nhận quy tắc tại ranh giới tạo dữ liệu và phép tính thành tiền. Có thể bổ sung trường hợp giá bằng 0, số lượng âm và phép nhân vượt giới hạn kiểu số. `Math.multiplyExact` sẽ ném `ArithmeticException` khi phép nhân bị tràn; nếu nghiệp vụ yêu cầu cách xử lý khác, hãy xác định rõ hợp đồng đó và viết kiểm thử tương ứng.

### Kiểm thử chuyển trạng thái hợp lệ

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTransitionTest {
    @Test
    void movesFromDraftToConfirmedPaidAndShipped() {
        var order = new Order(List.of(new OrderLine(10_000L, 2)));

        assertEquals(OrderStatus.DRAFT, order.status());

        order.confirm();
        assertEquals(OrderStatus.CONFIRMED, order.status());

        order.pay(20_000L);
        assertEquals(OrderStatus.PAID, order.status());
        assertEquals(20_000L, order.paidAmount());

        order.ship();
        assertEquals(OrderStatus.SHIPPED, order.status());
    }
}
```

Ca kiểm thử mô tả cả một đường đi hợp lệ. Khi kiểm thử thất bại, assertion cho biết trạng thái hoặc khoản thanh toán nào không khớp với mô hình đã thống nhất. Trong thực tế, nên giữ thêm các kiểm thử nhỏ cho từng chuyển trạng thái để khoanh vùng nguyên nhân nhanh hơn.

### Kiểm thử lệnh bị từ chối và trạng thái được giữ nguyên

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class InvalidOrderTransitionTest {
    @Test
    void cannotConfirmAnEmptyOrder() {
        var order = new Order(List.of());

        assertThrows(IllegalStateException.class, order::confirm);
        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void cannotPayBeforeConfirmation() {
        var order = new Order(List.of(new OrderLine(10_000L, 1)));

        assertThrows(IllegalStateException.class, () -> order.pay(10_000L));
        assertEquals(OrderStatus.DRAFT, order.status());
        assertNull(order.paidAmount());
    }

    @Test
    void rejectsPaymentThatDoesNotEqualTheTotal() {
        var order = new Order(List.of(new OrderLine(10_000L, 2)));
        order.confirm();

        assertThrows(IllegalArgumentException.class, () -> order.pay(19_999L));
        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertNull(order.paidAmount());
    }

    @Test
    void cannotShipBeforePayment() {
        var order = new Order(List.of(new OrderLine(10_000L, 1)));
        order.confirm();

        assertThrows(IllegalStateException.class, order::ship);
        assertEquals(OrderStatus.CONFIRMED, order.status());
    }

    @Test
    void cannotCancelAfterPayment() {
        var order = new Order(List.of(new OrderLine(10_000L, 1)));
        order.confirm();
        order.pay(10_000L);

        assertThrows(IllegalStateException.class, order::cancel);
        assertEquals(OrderStatus.PAID, order.status());
    }
}
```

Những ca này kiểm tra các đường đi không hợp lệ. Ngoài việc xác nhận ngoại lệ, chúng còn xác nhận trạng thái và dữ liệu không bị thay đổi khi lệnh thất bại. Điều đó bảo vệ bất biến trước những thao tác bị từ chối.

## 6. Lập ma trận kiểm thử từ bất biến và chuyển trạng thái

Khi số trạng thái và lệnh tăng lên, chỉ viết một vài ví dụ theo cảm tính dễ bỏ sót nhánh. Hãy lập ma trận để theo dõi quy tắc nào đã được bảo vệ.

| Quy tắc | Ca kiểm thử thành công | Ca kiểm thử thất bại hoặc biên |
|---|---|---|
| I1: đơn giá không âm | Tạo dòng hàng với đơn giá 0 và giá dương | Tạo dòng hàng với đơn giá âm |
| I2: số lượng lớn hơn 0 | Tạo dòng hàng với số lượng 1 và nhiều hơn 1 | Số lượng 0 hoặc âm |
| I3: tổng tiền đúng | Một dòng hàng và nhiều dòng hàng | Phép tính vượt giới hạn số; danh sách rỗng theo chính sách xác nhận |
| `DRAFT -> CONFIRMED` | Xác nhận đơn hàng có dòng hàng | Xác nhận đơn hàng rỗng; xác nhận lần thứ hai |
| `CONFIRMED -> PAID` | Thanh toán đúng tổng tiền | Thanh toán sai số tiền; thanh toán khi chưa xác nhận |
| `PAID -> SHIPPED` | Giao hàng sau khi thanh toán | Giao hàng khi `DRAFT` hoặc `CONFIRMED` |
| `DRAFT/CONFIRMED -> CANCELLED` | Hủy trước thanh toán | Hủy sau thanh toán hoặc sau khi giao |
| Trạng thái kết thúc | Đơn hàng đã giao giữ trạng thái `SHIPPED` | Thử thanh toán, giao hoặc hủy lại đơn hàng đã kết thúc |

Một ma trận tốt bao gồm:

1. Mỗi bất biến quan trọng có ít nhất một kiểm thử xác nhận và các trường hợp biên liên quan.
2. Mỗi chuyển trạng thái được phép có kiểm thử thành công.
3. Mỗi điều kiện bảo vệ có kiểm thử cho trường hợp không thỏa mãn.
4. Mỗi trạng thái kết thúc có kiểm thử xác nhận không thể thực hiện lệnh trái quy tắc.
5. Sau một lệnh bị từ chối, kiểm thử xác nhận trạng thái và dữ liệu vẫn đúng theo chính sách.

Không nhất thiết phải kiểm tra mọi tổ hợp trạng thái × lệnh nếu nhiều tổ hợp không có ý nghĩa. Hãy ưu tiên các đường đi hợp lệ, các đường đi bị cấm theo nghiệp vụ và các điểm có rủi ro cao. Khi có nhiều điều kiện kết hợp, kiểm thử tham số hoặc sinh chuỗi lệnh có thể giúp mở rộng độ bao phủ.

## 7. Dùng kiểm thử tham số và kiểm thử chuỗi hành vi

Với quy tắc có nhiều giá trị biên, JUnit Jupiter `@ParameterizedTest` giúp kiểm tra cùng một hành vi trên nhiều dữ liệu. Ví dụ kiểm tra số lượng hợp lệ và không hợp lệ:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class OrderLineQuantityTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantity(int quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(1_000L, quantity)
        );
    }
}
```

Một ca kiểm thử riêng lẻ xác nhận một chuyển trạng thái. Một **kiểm thử chuỗi hành vi** thực hiện nhiều lệnh liên tiếp để xác nhận rằng bất biến vẫn đúng sau toàn bộ chuỗi. Ví dụ: tạo đơn hàng, xác nhận, thanh toán rồi giao; hoặc tạo đơn hàng, hủy rồi thử thanh toán. Các chuỗi này có ích khi lỗi chỉ xuất hiện sau nhiều thao tác.

Khi hệ thống có nhiều tổ hợp lệnh, có thể dùng kiểm thử dựa trên mô hình (model-based testing) hoặc kiểm thử thuộc tính (property-based testing). Ý tưởng là định nghĩa mô hình trạng thái đơn giản làm chuẩn, sinh chuỗi lệnh, thực thi trên mô hình và đối tượng thật rồi so sánh kết quả. Đây là cách mở rộng khi ma trận thủ công không còn đủ; không cần đưa công cụ sinh dữ liệu vào một bài toán nhỏ nếu các ca tường minh đã bao phủ rủi ro.

## 8. Xử lý phụ thuộc khi kiểm thử chuyển trạng thái

Không phải mọi chuyển trạng thái đều chỉ thay đổi dữ liệu trong bộ nhớ. Ví dụ, thanh toán có thể gọi cổng thanh toán, giao hàng có thể gọi dịch vụ vận chuyển và một số quy tắc phụ thuộc thời gian hết hạn. Khi kiểm thử, cần xác định phụ thuộc nào thuộc phạm vi cần xác minh.

- Dùng **stub** để trả về kết quả đã định trước, chẳng hạn cổng thanh toán báo giao dịch thành công hoặc bị từ chối.
- Dùng **fake** cho một repository đơn giản nếu mục tiêu là kiểm tra quy tắc trạng thái mà không cần cơ sở dữ liệu thật.
- Dùng **mock** khi cần xác minh một tương tác có ý nghĩa nghiệp vụ, chẳng hạn không được gửi yêu cầu giao hàng khi thanh toán thất bại.
- Dùng **clock giả (fake clock)** khi quy tắc phụ thuộc thời hạn, ví dụ đơn hàng chưa thanh toán sẽ hết hạn sau một khoảng thời gian. Nhờ vậy, kiểm thử không phải chờ thời gian thực.

Nếu mục tiêu là xác minh tích hợp với cơ sở dữ liệu, cổng thanh toán hoặc dịch vụ vận chuyển thật, hãy viết kiểm thử tích hợp ở môi trường kiểm thử phù hợp. Một kiểm thử dùng mock cho cổng thanh toán chỉ xác nhận cách đối tượng phản ứng với kết quả giả lập; nó không chứng minh giao tiếp mạng với cổng thanh toán thật hoạt động đúng.

## 9. Những lỗi phân tích thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Gọi mọi điều kiện là bất biến | Phạm vi quy tắc không rõ, khó xác định khi nào phải kiểm tra | Phân biệt bất biến, tiền điều kiện, hậu điều kiện và quy tắc riêng của một thao tác. |
| Chỉ liệt kê trạng thái thành công | Bỏ sót lệnh bị cấm và đường đi bất hợp lệ | Lập bảng chuyển trạng thái có cả điều kiện bảo vệ và trường hợp từ chối. |
| Chỉ kiểm tra trạng thái cuối | Không phát hiện dữ liệu bị thay đổi sai trong lúc thao tác | Kiểm tra cả dữ liệu liên quan và trạng thái sau thao tác; kiểm tra trạng thái không đổi khi lệnh bị từ chối. |
| Mô hình hóa trạng thái bằng nhiều boolean độc lập | Có thể tạo tổ hợp mâu thuẫn, chẳng hạn vừa `paid=true` vừa `cancelled=true` | Dùng enum hoặc mô hình trạng thái rõ ràng khi các trạng thái loại trừ lẫn nhau. |
| Đưa chi tiết triển khai vào tên quy tắc | Kiểm thử dễ hỏng khi tái cấu trúc | Viết quy tắc theo hành vi và kết quả quan sát được. |
| Giả định chính sách chưa được xác nhận | Kiểm thử bảo vệ một hành vi không đúng nghiệp vụ | Ghi rõ giả định và xác nhận với người phụ trách yêu cầu trước khi khóa hành vi bằng kiểm thử. |
| Dùng mock cho mọi phụ thuộc | Kiểm thử phụ thuộc chặt vào lời gọi nội bộ và ít xác nhận hành vi thật | Chỉ thay thế phụ thuộc khi cần kiểm soát ranh giới; chọn kiểm thử tích hợp khi cần xác minh kết nối thật. |

Một dấu hiệu của mô hình tốt là người đọc có thể giải thích trạng thái hiện tại, lệnh nào được phép và vì sao một lệnh khác bị từ chối mà không cần đọc mã triển khai.

## 10. Quy trình áp dụng vào TDD

Khi nhận một yêu cầu mới, có thể thực hiện theo trình tự sau:

1. **Thu thập ví dụ nghiệp vụ:** Ghi lại một trường hợp thành công, một trường hợp thất bại và các giá trị biên. Làm rõ thuật ngữ và giả định còn mơ hồ.
2. **Liệt kê dữ liệu và trạng thái:** Xác định thuộc tính quan trọng, các trạng thái hợp lệ và trạng thái kết thúc.
3. **Viết bất biến:** Diễn đạt bằng câu có thể kiểm chứng, nêu rõ phạm vi áp dụng.
4. **Lập bảng chuyển trạng thái:** Với mỗi lệnh, xác định trạng thái hiện tại, điều kiện bảo vệ, trạng thái mới và kết quả khi bị từ chối.
5. **Chọn ca kiểm thử nhỏ đầu tiên:** Bắt đầu từ một bất biến hoặc chuyển trạng thái có giá trị cao, viết kiểm thử và quan sát Red.
6. **Triển khai vừa đủ:** Viết mã để kiểm thử đạt Green, sau đó thêm các ca khác theo ma trận.
7. **Refactor và chạy lại:** Cải thiện thiết kế trong khi bảo đảm các bất biến và chuyển trạng thái đã xác định vẫn đúng.

Không cần thiết kế một máy trạng thái phức tạp trước khi có bằng chứng rằng miền nghiệp vụ cần nó. Với đối tượng chỉ có một vài trạng thái, enum và các phương thức nghiệp vụ có thể đủ rõ. Khi số trạng thái, điều kiện hoặc quy trình tăng lên, bảng và sơ đồ trạng thái giúp phát hiện sự phức tạp trước khi nó lan vào mã.

## 11. Bài tập thực hành

Hãy mô hình hóa một tài khoản ngân hàng với các quy tắc sau:

- Tài khoản mới ở trạng thái `OPEN` và có số dư ban đầu không âm.
- Chỉ tài khoản `OPEN` mới được nạp hoặc rút tiền.
- Số tiền nạp và rút phải lớn hơn 0.
- Không được rút nhiều hơn số dư hiện tại.
- Tài khoản `FROZEN` không được nạp hoặc rút tiền.
- Tài khoản `CLOSED` không thể quay lại `OPEN`.

Thực hiện các bước:

1. Viết các bất biến về số dư và số tiền giao dịch.
2. Xác định các trạng thái `OPEN`, `FROZEN`, `CLOSED` và lập bảng lệnh được phép ở mỗi trạng thái.
3. Viết kiểm thử cho nạp tiền thành công, rút tiền thành công, rút vượt số dư, giao dịch trên tài khoản bị đóng băng và giao dịch trên tài khoản đã đóng.
4. Với mỗi lệnh bị từ chối, xác nhận số dư và trạng thái không đổi.
5. Viết kiểm thử chuỗi: nạp tiền, đóng băng tài khoản, thử rút tiền, rồi mở lại tài khoản nếu nghiệp vụ cho phép. Nếu đề bài chưa quy định mở lại, hãy ghi nhận đây là câu hỏi cần xác nhận thay vì tự thêm chuyển trạng thái.

Sau khi hoàn thành, hãy giải thích bất biến nào phải đúng sau mọi thao tác thành công và chuyển trạng thái nào bị cấm. Có thể dùng JUnit Jupiter để viết từng ca kiểm thử và `@ParameterizedTest` để kiểm tra nhiều giá trị giao dịch.

## Kết luận

Quy tắc bất biến xác định điều phải luôn đúng trong phạm vi nghiệp vụ; chuyển trạng thái xác định lệnh nào được phép thay đổi tình trạng hiện tại và trong điều kiện nào. Khi làm rõ hai yếu tố này trước khi viết mã, nhóm có thể tạo kiểm thử TDD bám sát hành vi, bảo vệ dữ liệu hợp lệ, kiểm tra cả đường đi thành công lẫn bị từ chối và duy trì phản hồi nhanh khi thiết kế thay đổi.
