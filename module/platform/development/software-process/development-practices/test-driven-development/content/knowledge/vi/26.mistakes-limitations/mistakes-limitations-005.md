# Kiểm thử từng hàm riêng tư thay vì hành vi qua ranh giới phù hợp

Một sai lầm thường gặp khi viết unit test là tìm cách gọi trực tiếp mọi phương thức `private`. Người viết test có thể dùng reflection, đổi mức truy cập thành `public` chỉ để kiểm thử, hoặc tạo một test phụ thuộc vào thứ tự gọi các helper nội bộ. Cách làm này thường khiến kiểm thử gắn chặt với cấu trúc hiện tại của lớp. Khi refactor một phương thức, đổi tên helper hoặc gộp hai bước xử lý, nhiều test có thể thất bại dù hành vi mà người dùng quan sát vẫn đúng.

Trong Test-Driven Development (TDD), mục tiêu là bảo vệ **hành vi có ý nghĩa qua một ranh giới phù hợp**. Với một lớp, ranh giới thường là API công khai của nó; với một ca sử dụng, đó có thể là input port hoặc phương thức handler; với adapter, đó có thể là hợp đồng giao tiếp với database hoặc dịch vụ ngoài. Các phương thức riêng tư được kiểm tra gián tiếp khi test thực hiện hành vi công khai cần chúng. Nếu logic riêng tư quá phức tạp để kiểm tra rõ ràng, đó có thể là dấu hiệu nên trích xuất một khái niệm có trách nhiệm riêng, thay vì mở quyền truy cập chỉ để test.

## 1. Vì sao không nên kiểm thử trực tiếp từng phương thức private?

Phương thức `private` là chi tiết triển khai bên trong một lớp. Nó không phải một phần của hợp đồng mà bên gọi được phép sử dụng. Một lớp có thể thay đổi các phương thức private mà không làm thay đổi cách bên ngoài sử dụng lớp.

Kiểm thử trực tiếp private method thường gây ra các vấn đề sau:

- **Kiểm thử phụ thuộc cấu trúc nội bộ:** Đổi tên, tách hoặc gộp helper có thể làm test thất bại dù kết quả vẫn đúng.
- **Lặp lại cách triển khai:** Test có thể xác nhận một helper được gọi, nhưng không chứng minh hành vi công khai tạo ra kết quả đúng.
- **Khuyến khích mở rộng API không cần thiết:** Đổi `private` thành `public` hoặc `protected` chỉ để test làm lộ chi tiết nội bộ cho các lớp khác.
- **Tăng chi phí refactor:** Một thay đổi nội bộ cần cập nhật nhiều test không liên quan đến hợp đồng thực tế.
- **Che khuất vấn đề thiết kế:** Một private method quá lớn có thể đang đảm nhận một trách nhiệm độc lập cần được tách ra thành policy hoặc collaborator.

Ví dụ, nếu `OrderService.placeOrder()` gọi `validateAddress()`, `calculateTotal()` và `reserveInventory()`, người sử dụng service quan tâm đơn hàng được tạo đúng, tổng tiền đúng và tồn kho được giữ đúng theo hợp đồng. Họ thường không quan tâm helper nội bộ có tên gì hoặc được gọi theo số lần nào.

## 2. Kiểm thử qua hành vi công khai

Hãy bắt đầu từ hành vi mà bên gọi có thể quan sát. Chuẩn bị đầu vào, gọi phương thức công khai và kiểm tra kết quả, trạng thái hoặc tương tác có ý nghĩa.

Ví dụ, một chính sách phí vận chuyển có quy tắc:

- Tổng đơn hàng dưới 500.000 đồng chịu phí 30.000 đồng.
- Tổng đơn hàng từ 500.000 đồng trở lên được miễn phí.
- Tổng đơn hàng âm không hợp lệ.

Triển khai có thể dùng các helper private:

```java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long orderTotal) {
        validateOrderTotal(orderTotal);

        if (qualifiesForFreeShipping(orderTotal)) {
            return 0L;
        }
        return STANDARD_FEE;
    }

    private void validateOrderTotal(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
    }

    private boolean qualifiesForFreeShipping(long orderTotal) {
        return orderTotal >= FREE_SHIPPING_THRESHOLD;
    }
}
```

Kiểm thử chỉ gọi `feeFor`, là API mà bên sử dụng cần:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        assertEquals(30_000L, policy.feeFor(499_999L));
    }

    @Test
    void waivesFeeAtFreeShippingThreshold() {
        assertEquals(0L, policy.feeFor(500_000L));
    }

    @Test
    void waivesFeeAboveFreeShippingThreshold() {
        assertEquals(0L, policy.feeFor(500_001L));
    }

    @Test
    void rejectsNegativeOrderTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeFor(-1L)
        );
    }
}
```

Các test này gián tiếp thực thi cả hai helper private. Chúng bảo vệ quy tắc nghiệp vụ qua một API ổn định, đồng thời cho phép triển khai thay `qualifiesForFreeShipping` bằng một biểu thức khác, đổi tên `validateOrderTotal` hoặc gộp logic mà không phải sửa test nếu hành vi không đổi.

## 3. Ranh giới phù hợp không đồng nghĩa với chỉ kiểm thử end-to-end

“Kiểm thử qua hành vi công khai” không có nghĩa là mọi test phải đi qua giao diện người dùng hoặc toàn bộ hệ thống. Hãy chọn ranh giới gần nhất thể hiện đầy đủ hợp đồng đang kiểm tra.

| Phạm vi hành vi | Ranh giới phù hợp | Ví dụ kiểm thử |
|---|---|---|
| Quy tắc của một value object hoặc policy | API công khai của domain object/policy | `feeFor(total)` trả phí đúng. |
| Một ca sử dụng điều phối nhiều phụ thuộc | Input port hoặc handler của application | `placeOrder(command)` lưu đơn và yêu cầu giữ hàng. |
| Một adapter database | Repository contract hoặc API adapter | Lưu rồi đọc lại dữ liệu với database kiểm thử. |
| Một HTTP controller | Endpoint và hợp đồng request/response | Gửi request và kiểm tra status/body. |
| Một thành phần tích hợp message broker | Port hoặc adapter contract | Publish đúng message và xử lý ack/error. |

Một private method có thể được thực thi khi test một ranh giới gần hơn. Ví dụ, test `ShippingFeePolicy` không cần tạo ứng dụng web; test `PlaceOrderHandler` không cần gọi qua trình duyệt; test repository adapter cần kiểm tra persistence thật ở integration test. Chọn cấp độ nhỏ nhất nhưng vẫn quan sát được hành vi cần bảo vệ.

## 4. Phân biệt kiểm tra hành vi với kiểm tra chi tiết triển khai

Một assertion tốt thường diễn đạt kết quả có ý nghĩa:

- Phí vận chuyển bằng 0 khi đơn hàng đủ ngưỡng.
- Đơn hàng bị từ chối khi không có dòng hàng.
- Repository chứa trạng thái mới sau khi use case thành công.
- Gateway nhận đúng yêu cầu thanh toán.
- Không gửi thông báo khi thao tác lưu thất bại.

Các assertion dễ gắn với triển khai hơn gồm:

- `validateOrderTotal()` được gọi đúng một lần.
- `qualifiesForFreeShipping()` được gọi trước `calculateFee()`.
- Một private helper có tên cụ thể được gọi.
- Lớp phải có đúng ba phương thức private.
- Test dùng reflection để gọi helper và kiểm tra giá trị trung gian không thuộc hợp đồng.

Không phải mọi xác minh tương tác đều sai. Nếu một lời gọi qua ranh giới là yêu cầu, ví dụ không được phát sự kiện trước khi lưu đơn, hãy xác minh tương tác đó. Điều cần tránh là khóa test vào lời gọi helper nội bộ mà người sử dụng không quan sát được.

## 5. Ví dụ: kiểm thử ca sử dụng thay vì private helper

Giả sử `PlaceOrderHandler` điều phối kiểm tra đơn hàng, lưu repository và yêu cầu inventory giữ hàng. Một cách kiểm thử hợp lý là gọi `handle()` rồi kiểm tra kết quả và side effect có ý nghĩa.

```java
public final class PlaceOrderHandler {
    private final OrderRepository orders;
    private final InventoryPort inventory;

    public PlaceOrderHandler(OrderRepository orders, InventoryPort inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    public OrderResult handle(PlaceOrderCommand command) {
        validateCommand(command);

        Order order = Order.create(command.orderId(), command.lines());
        if (!inventory.reserve(order.lines())) {
            throw new InventoryUnavailableException();
        }

        orders.save(order);
        return new OrderResult(order.id(), order.total());
    }

    private void validateCommand(PlaceOrderCommand command) {
        if (command == null || command.lines() == null || command.lines().isEmpty()) {
            throw new IllegalArgumentException("At least one order line is required");
        }
    }
}
```

Test có thể xác minh hành vi hợp lệ và trường hợp bị từ chối:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderHandlerTest {
    @Mock
    OrderRepository orders;

    @Mock
    InventoryPort inventory;

    @InjectMocks
    PlaceOrderHandler handler;

    @Test
    void reservesInventoryAndSavesAValidOrder() {
        var line = new OrderLine("SKU-1", 20_000L, 2);
        var command = new PlaceOrderCommand("ORDER-1", List.of(line));
        when(inventory.reserve(List.of(line))).thenReturn(true);

        OrderResult result = handler.handle(command);

        assertEquals("ORDER-1", result.orderId());
        assertEquals(40_000L, result.total());
        verify(orders).save(org.mockito.ArgumentMatchers.any(Order.class));
    }

    @Test
    void rejectsAnEmptyOrderBeforeCallingExternalDependencies() {
        var command = new PlaceOrderCommand("ORDER-2", List.of());

        assertThrows(IllegalArgumentException.class, () -> handler.handle(command));

        verify(inventory, never()).reserve(org.mockito.ArgumentMatchers.anyList());
        verify(orders, never()).save(org.mockito.ArgumentMatchers.any(Order.class));
    }
}
```

Các kiểu `OrderRepository`, `InventoryPort`, `PlaceOrderCommand`, `OrderLine`, `Order`, `OrderResult` và exception là hợp đồng miền/ứng dụng minh họa. Ví dụ dùng Mockito để xác minh tương tác ở các port bên ngoài; nó không cần gọi trực tiếp `validateCommand`. Test thứ hai chứng minh dữ liệu rỗng bị từ chối trước khi thực hiện side effect.

Nếu `validateCommand` thay đổi thành nhiều helper, hoặc được thay bằng một validator khác, các test vẫn giữ nguyên miễn là hành vi của `handle` không đổi.

## 6. Khi private method quá phức tạp, hãy xem xét trích xuất khái niệm

Một private method dài với nhiều nhánh, nhiều dữ liệu đầu vào hoặc quy tắc riêng có thể cho thấy lớp đang chứa nhiều hơn một trách nhiệm. Thay vì đổi phương thức thành `public` để test, hãy hỏi:

- Logic này có tên nghiệp vụ hoặc khái niệm riêng không?
- Nó có thể được diễn đạt bằng một API nhỏ, có ý nghĩa độc lập không?
- Nó có phụ thuộc riêng hoặc lý do thay đổi khác với lớp hiện tại không?
- Nó có thể được tái sử dụng hoặc kiểm thử độc lập mà không làm lộ chi tiết không cần thiết?

Nếu câu trả lời cho thấy một khái niệm độc lập, hãy trích xuất thành policy, value object, domain service hoặc collaborator. Khi đó test trực tiếp API công khai của thành phần mới là hợp lý, vì thành phần đó có trách nhiệm thực sự chứ không chỉ tồn tại để phơi bày một helper.

### Trước khi trích xuất

```java
public final class InvoiceService {
    public Invoice issue(InvoiceInput input) {
        long subtotal = calculateSubtotal(input.lines());
        long discount = calculateDiscount(input.customerType(), subtotal);
        return new Invoice(subtotal, discount);
    }

    private long calculateSubtotal(List<InvoiceLine> lines) {
        // Nhiều quy tắc tính tổng và kiểm tra giá trị.
        return lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();
    }

    private long calculateDiscount(CustomerType type, long subtotal) {
        // Nhiều nhánh chính sách theo nhóm khách hàng.
        return type == CustomerType.GOLD ? subtotal / 10 : 0L;
    }
}
```

Nếu phép tính tổng và chính sách chiết khấu có quy tắc, trường hợp biên và lý do thay đổi riêng, có thể tách chúng:

```java
public final class InvoiceSubtotal {
    public long calculate(List<InvoiceLine> lines) {
        return lines.stream()
            .mapToLong(line -> Math.multiplyExact(line.unitPrice(), line.quantity()))
            .reduce(0L, Math::addExact);
    }
}
```

```java
public final class DiscountPolicy {
    public long discountFor(CustomerType type, long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal cannot be negative");
        }
        return type == CustomerType.GOLD ? subtotal / 10 : 0L;
    }
}
```

`InvoiceService` có thể phụ thuộc vào hai collaborator này. Bây giờ `InvoiceSubtotal` và `DiscountPolicy` có API công khai diễn đạt hai khái niệm có ý nghĩa; test trực tiếp chúng là hợp lý. Test của `InvoiceService` vẫn tập trung vào việc tạo hóa đơn với các kết quả phù hợp.

Việc trích xuất phải dựa trên trách nhiệm và quy tắc thực tế. Không cần tạo một lớp cho mỗi helper ngắn hoặc cho mỗi nhánh `if`. Nếu logic đơn giản, ổn định và chỉ có ý nghĩa trong một lớp, giữ nó private là lựa chọn tốt.

## 7. Không dùng reflection để gọi private method như giải pháp mặc định

Java reflection có thể truy cập phương thức private bằng `getDeclaredMethod()` và `setAccessible(true)` trong một số môi trường. Nhưng việc này thường là dấu hiệu test đang vượt qua ranh giới thiết kế.

Ví dụ không nên dùng thường xuyên:

```java
Method method = SomeService.class.getDeclaredMethod("calculateInternal", Input.class);
method.setAccessible(true);
Object result = method.invoke(service, input);
```

Các vấn đề:

- Đổi tên hoặc thay tham số của private method làm test hỏng dù API công khai không đổi.
- Test cần biết chi tiết implementation và có thể phụ thuộc vào module access/security restrictions.
- Reflection làm lỗi gọi phương thức khó đọc hơn, thường bọc exception trong `InvocationTargetException`.
- Nó khuyến khích giữ một thiết kế khó kiểm thử thay vì tìm ranh giới có ý nghĩa.

Reflection vẫn có thể có vai trò trong một số công cụ framework, kiểm tra metadata hoặc tình huống đặc biệt không có ranh giới thay thế. Nhưng với unit test thông thường, hãy ưu tiên API công khai, use case hoặc collaborator được trích xuất.

## 8. Khi nào nên kiểm thử riêng một thành phần được trích xuất?

Sau khi trích xuất, test riêng thành phần mới nếu nó có hợp đồng và hành vi độc lập. Một số dấu hiệu:

- Có quy tắc nghiệp vụ riêng cần nhiều ví dụ hoặc trường hợp biên.
- Có thể được gọi từ nhiều use case hoặc nhiều adapter.
- Có lý do thay đổi riêng, không phụ thuộc cách lớp ban đầu điều phối.
- Tên và API của nó giúp người đọc hiểu một khái niệm trong miền.
- Có thể kiểm tra bằng đầu vào/đầu ra rõ ràng mà không cần dựng toàn bộ lớp cha.

Không nên trích xuất chỉ để tăng khả năng truy cập của một helper. Một lớp `PrivateMethodTestHelper` hoặc `InternalCalculatorPublicForTest` thường không phải là mô hình miền tốt.

## 9. Lựa chọn state verification và interaction verification

Khi test qua ranh giới, hãy chọn cách xác minh phù hợp:

- **State verification:** kiểm tra kết quả trả về, trạng thái entity, dữ liệu lưu hoặc giá trị sau thao tác.
- **Interaction verification:** kiểm tra lời gọi qua port, đối số, số lần gọi hoặc việc không gọi khi hợp đồng yêu cầu.

Ví dụ, test `DiscountPolicy` nên kiểm tra số tiền giảm. Test `PlaceOrderHandler` có thể kiểm tra đơn được lưu và inventory được yêu cầu giữ hàng. Không cần xác minh private helper `calculateDiscount` đã được gọi.

Đừng mock mọi đối tượng. Dùng object thật cho value object và policy thuần; dùng fake repository nếu cần quan sát trạng thái lưu; dùng mock cho side effect hoặc cổng ngoài khi tương tác là một phần của hợp đồng.

## 10. Bảo vệ trường hợp biên mà không kiểm thử private method

Một lý do thường được đưa ra để test private method là “phương thức này có nhiều nhánh”. Số nhánh không tự quyết định ranh giới kiểm thử. Hãy tạo đầu vào qua API công khai để đi qua các nhánh có ảnh hưởng đến hành vi.

Ví dụ với `ShippingFeePolicy`, test dưới ngưỡng, đúng ngưỡng, trên ngưỡng và tổng tiền âm đã bao phủ các kết quả quan trọng. Nếu có một helper riêng kiểm tra ngưỡng, không cần gọi nó trực tiếp; các ví dụ công khai đã xác nhận hành vi của nó trong ngữ cảnh thực.

Nếu một nhánh private không thể được kích hoạt qua bất kỳ hành vi công khai nào, hãy xem xét:

- Nhánh đó có thực sự cần tồn tại không?
- Có trạng thái hoặc dữ liệu hợp lệ nào khiến nó xảy ra không?
- Lớp có đang thiếu một API hoặc use case cần thiết không?
- Logic đó có thuộc một collaborator khác nên được tách ra không?
- Đây có phải mã chết hoặc một nhánh không thể đạt tới?

Không tạo một đường gọi riêng chỉ dành cho test để thực thi mã mà ứng dụng không thể sử dụng hợp lệ.

## 11. TDD khi làm việc với private logic

Có thể áp dụng Red–Green–Refactor theo các bước:

1. **Red:** Viết test qua API công khai cho hành vi cần có. Nếu API chưa tồn tại, xác định ranh giới phù hợp trước khi tạo nó.
2. **Green:** Triển khai đơn giản, có thể dùng private helper để tổ chức nội bộ.
3. **Refactor:** Nếu helper trở nên phức tạp, đánh giá xem có khái niệm độc lập cần trích xuất hay không.
4. **Test thành phần mới:** Nếu đã trích xuất một policy/collaborator có hợp đồng riêng, viết test trực tiếp qua API của nó.
5. **Chạy lại test bên ngoài:** Bảo đảm hành vi của lớp hoặc use case ban đầu không đổi.
6. **Loại bỏ test implementation-coupled:** Không giữ các test reflection hoặc kiểm tra lời gọi helper nếu chúng không bảo vệ hợp đồng.

TDD không yêu cầu mọi private method phải có test riêng. Nó yêu cầu các hành vi quan trọng phải có ví dụ kiểm thử đủ mạnh ở những ranh giới phù hợp.

## 12. Kiểm thử mã cũ đang có private method phức tạp

Nếu một lớp cũ có private method lớn và chưa có test, đừng bắt đầu bằng reflection. Hãy:

1. Tìm public method hoặc use case thực tế gọi private method đó.
2. Chuẩn bị fixture có thể tái hiện hành vi qua đường gọi thật.
3. Viết characterization test cho kết quả và side effect hiện tại.
4. Tạo seam cho phụ thuộc ẩn như database, clock, random hoặc gateway.
5. Trích xuất logic thuần hoặc collaborator theo từng bước nhỏ.
6. Viết unit test trực tiếp cho thành phần mới nếu nó có hợp đồng độc lập.
7. Chạy lại characterization tests để xác nhận hành vi lớp cũ được giữ nguyên.

Nếu public method hiện tại cần một môi trường quá nặng, có thể bắt đầu bằng integration test với database test hoặc fake service. Sau khi có seam, tiếp tục thu hẹp phạm vi test. Không cần buộc tất cả hành vi vào một unit test thuần ngay từ đầu.

## 13. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng reflection để gọi private method trong mọi test | Test phụ thuộc tên và chữ ký nội bộ | Kiểm thử qua API công khai hoặc use case. |
| Đổi private thành public chỉ để test | Làm lộ chi tiết không thuộc hợp đồng | Giữ encapsulation; trích xuất khái niệm nếu cần API riêng. |
| Xác minh helper được gọi đúng thứ tự | Refactor nội bộ làm test thất bại | Kiểm tra kết quả và side effect có ý nghĩa. |
| Một private method quá lớn nhưng vẫn giữ trong lớp | Lớp có nhiều trách nhiệm và khó hiểu | Trích xuất policy/collaborator có trách nhiệm độc lập. |
| Tạo lớp mới cho mọi helper | Quá nhiều abstraction và điều hướng phức tạp | Chỉ trích xuất khi có khái niệm hoặc lý do thay đổi riêng. |
| Chỉ kiểm tra happy path qua API công khai | Bỏ sót nhánh lỗi và giá trị biên | Tạo ví dụ cho ngưỡng, dữ liệu sai và side effect bị cấm. |
| Chỉ kiểm tra private method mà không test use case | Không chứng minh các phần phối hợp đúng | Giữ test ở ranh giới use case và integration khi cần. |

## 14. Checklist chọn ranh giới kiểm thử

- [ ] Test thể hiện hành vi mà bên gọi hoặc hệ thống khác có thể quan sát.
- [ ] Ranh giới được chọn là API lớp, domain policy, use case hoặc adapter contract phù hợp.
- [ ] Expected và assertion dựa trên hợp đồng, không dựa vào helper nội bộ.
- [ ] Các trường hợp biên có thể được kích hoạt qua đường gọi hợp lệ.
- [ ] Side effect quan trọng được kiểm tra ở port/gateway, không phải ở private helper.
- [ ] Không dùng reflection hoặc đổi visibility chỉ để test nếu có ranh giới phù hợp hơn.
- [ ] Nếu logic private quá phức tạp, đã đánh giá khả năng trích xuất một khái niệm độc lập.
- [ ] Thành phần được trích xuất có tên và API thể hiện trách nhiệm thực sự.
- [ ] Test vẫn đạt khi đổi tên, tách hoặc gộp private helper mà không đổi hành vi.
- [ ] Có test tích hợp cho thuộc tính chỉ hạ tầng thật mới chứng minh được.

## 15. Bài tập thực hành

Một lớp `SubscriptionService` có phương thức công khai `renew(subscriptionId)` và các private method `isEligible`, `calculateRenewalDate`, `calculateFee` và `sendConfirmation`. Các helper đang có nhiều nhánh và service gọi trực tiếp static DAO, thời gian hệ thống và mail client.

Hãy thực hiện:

1. Xác định hành vi mà người gọi quan sát được khi gia hạn thành công và khi thuê bao không đủ điều kiện.
2. Viết characterization tests qua `renew`, kiểm tra ngày gia hạn, phí và thông báo được yêu cầu gửi.
3. Tạo seam cho DAO, `Clock` và mail gateway để fixture có thể kiểm soát.
4. Xác định helper nào chỉ là chi tiết tổ chức code và helper nào có thể đại diện cho policy độc lập.
5. Nếu `calculateRenewalDate` có quy tắc lịch phức tạp, trích xuất `RenewalDatePolicy` với API có ý nghĩa và test trực tiếp policy đó.
6. Giữ `isEligible` private nếu nó chỉ là điều kiện nhỏ thuộc `SubscriptionService`; không tạo interface chỉ để test.
7. Thay đổi tên hoặc gộp một private helper, sau đó chạy lại test để xác nhận chúng không phụ thuộc cấu trúc nội bộ.
8. Giải thích test nào là unit test của policy, test nào kiểm tra use case và test nào cần adapter/integration test.

Mục tiêu là bảo vệ hành vi qua ranh giới phù hợp, đồng thời giữ encapsulation và chỉ trích xuất logic khi có lý do thiết kế rõ ràng.

## Kết luận

Private method là chi tiết triển khai và thường nên được kiểm tra gián tiếp qua API công khai, domain policy, use case hoặc adapter contract. Cách này giúp test bảo vệ hành vi có ý nghĩa và cho phép refactor tên gọi, cấu trúc helper mà không tạo lỗi giả. Nếu một private method trở nên quá phức tạp, hãy đánh giá việc trích xuất một khái niệm có trách nhiệm và API độc lập; khi đó kiểm thử trực tiếp thành phần mới là hợp lý. Trong TDD, hãy chọn ranh giới theo hợp đồng cần bảo vệ, không theo khả năng truy cập của một phương thức.
