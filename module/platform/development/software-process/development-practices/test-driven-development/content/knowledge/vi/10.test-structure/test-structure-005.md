# Đặt tên và nhóm kiểm thử theo hành vi thay vì tên hàm nội bộ

Một bộ kiểm thử TDD có giá trị khi người đọc hiểu được hệ thống cần làm gì và vì sao một trường hợp được kiểm tra. Tên test và cách nhóm test nên thể hiện hành vi quan sát được, quy tắc nghiệp vụ và bối cảnh của tình huống. Nếu tên test chỉ lặp lại tên phương thức hoặc mô tả từng bước triển khai, bộ test sẽ khó đọc và dễ bị buộc phải sửa mỗi khi cấu trúc mã thay đổi.

Ví dụ, calculateTotal_shouldCallSumItems mô tả cách cài đặt hoặc tên hàm hiện tại. Tên total_is_zero_when_cart_is_empty nói rõ kết quả mà người sử dụng giỏ hàng mong đợi. Nếu sau này phương thức calculateTotal được đổi tên, tách lớp hoặc chuyển sang một đối tượng khác, test mô tả hành vi vẫn còn phù hợp.

Bài học này tập trung vào cách đặt tên, tổ chức lớp kiểm thử, nhóm tình huống bằng JUnit và giữ cho bộ test đóng vai trò tài liệu sống của hành vi.

## 1. Tên test nên trả lời câu hỏi nào?

Một tên test tốt giúp người đọc nhanh chóng trả lời ba câu hỏi:

1. **Bối cảnh nào đang được kiểm tra?** Ví dụ: giỏ hàng rỗng, đơn hàng đạt ngưỡng miễn phí vận chuyển, tài khoản chưa xác thực.
2. **Hành vi hoặc kết quả nào được mong đợi?** Ví dụ: tổng tiền bằng 0, phí giao hàng bằng 0, yêu cầu bị từ chối.
3. **Điều kiện nào làm cho kết quả đó xảy ra?** Ví dụ: không có mặt hàng, tổng tiền từ một ngưỡng nhất định, người dùng không có quyền.

Không phải tên nào cũng cần chứa đủ cả ba phần theo một mẫu cố định. Hãy viết đủ thông tin để phân biệt tình huống với các test khác và giữ tên ngắn, rõ nghĩa.

Một số mẫu đặt tên có thể dùng nhất quán trong dự án:

| Mẫu tên | Ví dụ | Khi phù hợp |
|---|---|---|
| [kết quả] when [điều kiện] | total_is_zero_when_cart_is_empty | Khi muốn nêu kết quả và bối cảnh |
| [hành vi] given [bối cảnh] | applies_discount_given_eligible_order | Khi bối cảnh quyết định quy tắc |
| should_[kết quả]_when_[điều kiện] | should_reject_when_stock_is_insufficient | Khi nhóm dùng quy ước should |
| Tên nghiệp vụ tự nhiên | customer_cannot_checkout_with_empty_cart | Khi tên có thể đọc như một câu mô tả yêu cầu |

Hãy chọn một quy ước chung cho dự án. Không cần ép mọi tên vào một công thức nếu điều đó làm câu khó đọc. Với Java, tên phương thức test thường dùng chữ thường và dấu gạch dưới hoặc camelCase; annotation DisplayName có thể cung cấp câu tiếng Việt dễ đọc trong báo cáo JUnit.

## 2. Phân biệt tên mô tả hành vi với tên mô tả triển khai

So sánh các cặp tên sau:

| Tên gắn với triển khai | Tên mô tả hành vi |
|---|---|
| testCalculateTotal | total_is_zero_when_cart_is_empty |
| calculateTotal_callsSumItems | total_equals_sum_of_item_amounts |
| testSetStatus | order_is_confirmed_after_payment_is_accepted |
| validateQuantity_throwsException | rejects_reservation_when_quantity_is_not_positive |
| testGetShippingFee | shipping_is_free_when_order_reaches_threshold |
| saveOrder_callsRepositorySave | confirmed_order_can_be_retrieved |

Tên bên trái thường chứa tên hàm, lớp hoặc lời gọi nội bộ. Nó có thể trở nên sai lệch khi code được refactor dù hành vi không đổi. Tên bên phải thể hiện kết quả hoặc quy tắc mà hệ thống phải giữ.

Điều này không có nghĩa cấm nhắc đến phương thức hoặc thành phần trong tên test. Khi một API công khai là chủ đề cần kiểm tra, có thể dùng tên API để định vị. Nhưng tên vẫn nên nói rõ điều gì được bảo đảm. Chẳng hạn reserve_returns_rejected_when_stock_is_insufficient nêu cả thao tác công khai lẫn kết quả nghiệp vụ; tên reserve_callsInventoryRepository chỉ nói đến một chi tiết tương tác.

Tránh đặt tên theo số thứ tự như test1, test2, caseA, hoặc tên chung chung như worksCorrectly. Khi test thất bại, những tên này không giúp xác định hành vi bị ảnh hưởng.

## 3. Dùng Given–When–Then để tìm tên rõ ràng

Cách suy nghĩ Given–When–Then giúp chuyển một yêu cầu thành tên test:

- **Given:** bối cảnh hoặc trạng thái ban đầu.
- **When:** hành động hoặc sự kiện.
- **Then:** kết quả quan sát được.

Ví dụ yêu cầu: “Khi giỏ hàng rỗng, tổng tiền phải bằng 0.”

- Given: giỏ hàng chưa có mặt hàng.
- When: người gọi yêu cầu tổng tiền.
- Then: hệ thống trả về 0.

Có thể đặt tên total_is_zero_when_cart_is_empty. Tên này nêu kết quả và điều kiện, còn phần thân test thể hiện cách chuẩn bị và hành động.

Với yêu cầu “Khi đơn hàng đạt 500.000 đồng, khách hàng được miễn phí giao hàng”, tên shipping_is_free_when_order_reaches_threshold nói rõ quy tắc. Nếu cần làm rõ giá trị biên, tên có thể là shipping_is_free_when_order_equals_free_shipping_threshold.

Given–When–Then là cách tổ chức suy nghĩ và diễn đạt hành vi. Không bắt buộc phải có ba biến hoặc ba khối riêng trong mọi test. Điều quan trọng là người đọc nhìn ra trạng thái ban đầu, hành động và kết quả mong đợi.

## 4. Ví dụ JUnit: đặt tên theo hành vi của giỏ hàng

Giả sử lớp Cart cho phép thêm mặt hàng và tính tổng tiền. Các hành vi cần bảo vệ:

- Giỏ hàng mới có tổng tiền bằng 0.
- Thêm một mặt hàng thì tổng tiền bằng đơn giá nhân số lượng.
- Thêm nhiều mặt hàng thì tổng tiền bằng tổng các dòng hàng.

Có thể nhóm test bằng @Nested và dùng @DisplayName để báo cáo hiển thị theo ngôn ngữ nghiệp vụ:

~~~java
package com.example;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

@DisplayName("Giỏ hàng")
class CartBehaviorTest {

    @Nested
    @DisplayName("Khi giỏ hàng rỗng")
    class EmptyCart {

        @Test
        @DisplayName("tổng tiền bằng 0")
        void totalIsZeroWhenCartIsEmpty() {
            Cart cart = new Cart();

            assertEquals(
                new BigDecimal("0"),
                cart.total()
            );
        }
    }

    @Nested
    @DisplayName("Khi giỏ hàng có mặt hàng")
    class CartWithItems {

        @Test
        @DisplayName("tổng tiền bằng đơn giá nhân số lượng")
        void totalEqualsUnitPriceTimesQuantity() {
            Cart cart = new Cart();
            cart.addItem(new BigDecimal("120000"), 2);

            assertEquals(
                new BigDecimal("240000"),
                cart.total()
            );
        }

        @Test
        @DisplayName("tổng tiền bằng tổng giá trị các mặt hàng")
        void totalEqualsSumOfItemAmounts() {
            Cart cart = new Cart();
            cart.addItem(new BigDecimal("120000"), 2);
            cart.addItem(new BigDecimal("80000"), 1);

            assertEquals(
                new BigDecimal("320000"),
                cart.total()
            );
        }
    }
}
~~~

Cấu trúc trên có một nhóm theo bối cảnh nghiệp vụ: giỏ rỗng và giỏ có mặt hàng. Tên lớp test là CartBehaviorTest, không phải CalculateTotalMethodTest; tên phương thức test nói về kết quả. Nếu implementation đổi từ phép cộng tích lũy sang tính toán từ danh sách dòng hàng, các tên này vẫn đúng.

Trong dự án thực tế, hãy bảo đảm Cart có hợp đồng về scale của BigDecimal nhất quán. BigDecimal.equals xét cả giá trị và scale, vì vậy new BigDecimal("0") khác new BigDecimal("0.00") theo equals. Nếu hợp đồng chỉ quan tâm giá trị số, có thể dùng compareTo hoặc assertion chuyên biệt để tránh test phụ thuộc cách biểu diễn thập phân.

## 5. Nhóm test theo bối cảnh và hành vi

Cách nhóm tốt giúp người đọc tìm được câu trả lời cho một câu hỏi nghiệp vụ. Một số cách nhóm thường hữu ích:

### Theo tính năng hoặc năng lực nghiệp vụ

Ví dụ, một hệ thống bán hàng có thể có các nhóm:

- CartBehaviorTest: thêm mặt hàng, tổng tiền, giỏ rỗng.
- CheckoutBehaviorTest: xác nhận đơn, từ chối thanh toán, kiểm tra giỏ.
- ShippingPolicyTest: phí giao hàng theo ngưỡng và khu vực.
- InventoryReservationTest: giữ hàng, thiếu hàng, giải phóng giữ chỗ.

Cách nhóm này phản ánh năng lực của sản phẩm và giúp người đọc biết nên tìm test ở đâu.

### Theo trạng thái hoặc bối cảnh

Trong một lớp test có thể dùng @Nested để phân chia các tình huống:

- Khi giỏ hàng rỗng.
- Khi giỏ hàng có mặt hàng.
- Khi đơn hàng đủ điều kiện giảm giá.
- Khi kho không đủ số lượng.
- Khi người dùng chưa được xác thực.

Nhóm theo bối cảnh đặc biệt hữu ích khi một hành vi có nhiều nhánh và dữ liệu chuẩn bị khác nhau.

### Theo ranh giới kiểm thử

Với dự án có nhiều tầng test, có thể phân biệt bằng tên lớp hoặc package:

- OrderPricingTest cho quy tắc đơn vị.
- OrderRepositoryIntegrationTest cho hành vi với cơ sở dữ liệu.
- OrderApiContractTest cho hợp đồng API.

Tên ở đây chỉ rõ tầng hoặc ranh giới đang được xác minh. Phần mô tả từng test vẫn cần nêu hành vi, ví dụ confirmed_order_is_available_after_transaction_commits.

## 6. Khi nào nên dùng @Nested?

@Nested trong JUnit Jupiter cho phép nhóm các test liên quan trong một lớp bên trong. Dùng nó khi nhóm giúp giảm lặp lại bối cảnh và làm cấu trúc dễ đọc hơn.

Ví dụ, một dịch vụ đặt chỗ có thể nhóm:

~~~java
@DisplayName("Giữ hàng")
class InventoryReservationTest {

    @Nested
    @DisplayName("Khi kho còn đủ hàng")
    class WhenStockIsAvailable {
        // Các test về giữ hàng thành công.
    }

    @Nested
    @DisplayName("Khi kho không đủ hàng")
    class WhenStockIsInsufficient {
        // Các test về từ chối và giữ nguyên tồn kho.
    }

    @Nested
    @DisplayName("Khi số lượng yêu cầu không hợp lệ")
    class WhenQuantityIsInvalid {
        // Các test về đầu vào bằng 0 hoặc âm.
    }
}
~~~

Không cần tạo một lớp lồng cho mỗi phương thức production. Nếu mỗi @Nested chỉ có một test và tên nhóm chỉ lặp lại tên hàm, cấu trúc sẽ dài mà không giúp định hướng.

Một nhóm tốt thường có nhiều test cùng chia sẻ bối cảnh hoặc cùng trả lời một câu hỏi. Tên nhóm mô tả điều kiện nghiệp vụ; tên từng test mô tả kết quả khác nhau trong điều kiện đó.

## 7. Dùng parameterized test cho nhiều ví dụ của cùng một quy tắc

Khi nhiều đầu vào kiểm tra cùng một quy tắc và có cùng cách diễn giải, JUnit parameterized test giúp tránh lặp mã mà vẫn giữ từng ví dụ rõ ràng.

Ví dụ, phí giao hàng bằng 0 khi tổng tiền đơn hàng từ 500.000 đồng trở lên:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyBehaviorTest {

    @ParameterizedTest(
        name = "đơn hàng {0} đồng có phí giao hàng {1} đồng"
    )
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "700000, 0"
    })
    void shippingFeeFollowsOrderThreshold(
        long subtotal,
        long expectedFee
    ) {
        ShippingPolicy policy = new ShippingPolicy();

        assertEquals(expectedFee, policy.shippingFee(subtotal));
    }
}
~~~

Tên phương thức thể hiện quy tắc tổng quát shippingFeeFollowsOrderThreshold. Tên từng lần chạy hiển thị dữ liệu và kết quả cụ thể. Người đọc có thể thấy ba giá trị kiểm tra nhánh dưới ngưỡng, đúng ngưỡng và trên ngưỡng.

Parameterized test phù hợp khi các ví dụ có cùng hợp đồng. Nếu trường hợp đầu vào không hợp lệ cần kiểm tra ngoại lệ, còn trường hợp hợp lệ kiểm tra kết quả số, nên tách thành các test có tên khác nhau để thể hiện hai hành vi khác nhau.

## 8. Cấu trúc lớp test nên theo miền hành vi

Không nên tạo một lớp kiểm thử cho mỗi phương thức nội bộ. Ví dụ, nếu Cart có các phương thức addItem, removeItem, total và clear, một cấu trúc máy móc có thể là:

~~~text
CartAddItemTest
CartRemoveItemTest
CartTotalTest
CartClearTest
~~~

Cấu trúc này có thể hữu ích khi từng năng lực đủ lớn, nhưng nếu chỉ tách theo tên phương thức thì người đọc phải biết implementation mới tìm được test.

Một cấu trúc theo hành vi có thể là:

~~~text
cart/
  CartBehaviorTest
  CartRemovalBehaviorTest
  CartLifecycleTest
~~~

Hoặc một lớp CartBehaviorTest với các nhóm @Nested nếu số lượng test còn nhỏ. Hãy để kích thước và sự liên quan của các hành vi quyết định cách chia file. Không cần gom hàng trăm test vào một lớp chỉ để giữ một tên duy nhất.

Một lớp test thường nên có một chủ đề rõ, ví dụ một aggregate, một use case hoặc một hợp đồng API. Nếu test bắt đầu bao phủ nhiều năng lực không liên quan, hãy tách theo chủ đề để giảm tải nhận thức.

## 9. Giữ phần thân test dễ đọc

Tên tốt không thể bù cho phần thân test khó hiểu. Mỗi test nên làm rõ:

- Trạng thái ban đầu và dữ liệu quan trọng.
- Hành động chính được thực hiện.
- Kết quả hoặc trạng thái cần xác minh.

Có thể tổ chức theo Arrange–Act–Assert:

~~~java
@Test
void orderIsConfirmedWhenPaymentIsAccepted() {
    // Arrange
    Order order = Order.pending();
    PaymentResult payment = PaymentResult.accepted();

    // Act
    order.confirm(payment);

    // Assert
    assertEquals(OrderStatus.CONFIRMED, order.status());
}
~~~

Các chú thích Arrange, Act, Assert có thể hữu ích khi test dài hoặc có nhiều dữ liệu. Với test đơn giản, không cần thêm chú thích nếu cấu trúc đã rõ.

Tránh helper quá tổng quát như setupEverything() hoặc doAction(), vì người đọc phải mở nhiều lớp mã mới biết test đang làm gì. Helper nên có tên mang ý nghĩa nghiệp vụ, chẳng hạn anOrderEligibleForFreeShipping() hoặc aCartWithTwoItems(), và không che khuất dữ liệu quan trọng.

Nếu một test có nhiều hành động độc lập, hãy cân nhắc tách thành nhiều test. Nhiều assertion vẫn phù hợp khi chúng cùng xác minh một hợp đồng, ví dụ giữ hàng thành công phải trả về accepted, giảm tồn kho và tạo lượt giữ tương ứng.

## 10. Đặt tên theo hành vi ở các tầng kiểm thử khác nhau

Tên test nên phản ánh điều người dùng hoặc bên gọi có thể quan sát, bất kể test ở tầng nào.

| Tầng test | Tên chưa rõ | Tên hướng hành vi |
|---|---|---|
| Unit | testCalculateDiscount | discount_is_applied_when_order_is_eligible |
| Unit | testReserve | reservation_is_rejected_when_stock_is_insufficient |
| Integration | testSaveOrder | confirmed_order_is_retrievable_after_commit |
| API | testPostCheckout | checkout_returns_conflict_when_inventory_is_unavailable |
| Contract | testEventPayload | order_confirmed_event_contains_order_identifier |

Với test tích hợp, tên có thể nhắc đến transaction hoặc API nếu đó là ranh giới đang được xác minh. Tuy vậy, hãy gắn chúng với kết quả có ý nghĩa. transaction_rolls_back_when_order_persistence_fails rõ hơn testRollback.

## 11. Những kiểu đặt tên và nhóm test nên tránh

**Tên chỉ lặp lại tên phương thức.** testGetTotal không nói tổng tiền cần có giá trị nào trong bối cảnh nào. Hãy nêu kết quả và điều kiện.

**Tên mô tả chi tiết triển khai.** callsRepositorySaveOnce có thể thất bại sau một refactor dù bên gọi vẫn nhận được kết quả đúng. Chỉ kiểm tra tương tác khi số lần gọi là một phần của hợp đồng.

**Tên chung chung.** works, validCase, testSuccess không giúp hiểu test đang bảo vệ quy tắc nào.

**Nhóm test theo cấu trúc lớp nội bộ.** CartHelperTest, CartPrivateMethodTest thường gắn test với chi tiết triển khai. Ưu tiên tên theo năng lực nghiệp vụ hoặc hợp đồng.

**Một lớp test quá lớn.** Khi một lớp chứa giỏ hàng, thanh toán, vận chuyển và kho, các nhóm không còn liên quan trực tiếp. Hãy tách theo tính năng hoặc use case.

**Một lớp test cho mọi phương thức.** Tách file chỉ vì production có thêm phương thức mới khiến cấu trúc test chạy theo implementation. Hãy nhóm theo hành vi và mức độ liên quan.

**Dùng thứ tự thực thi để tạo bối cảnh.** Test phải độc lập. Không nên đặt tên test1CreatesCart, test2AddsItem rồi dựa vào thứ tự để chia sẻ trạng thái. Mỗi test cần tự chuẩn bị dữ liệu của mình.

**Helper che mất Given–When–Then.** Nếu người đọc không nhận ra dữ liệu, hành động và kết quả, hãy làm test cụ thể hơn hoặc đổi tên helper.

## 12. Quy trình đặt tên và nhóm test trong TDD

Khi bổ sung một test mới, có thể làm theo trình tự:

1. Đọc yêu cầu và viết hành vi dưới dạng một câu đơn giản.
2. Xác định bối cảnh, hành động và kết quả quan sát được.
3. Chọn tên thể hiện kết quả và điều kiện, tránh bắt đầu từ tên phương thức nội bộ.
4. Tìm lớp hoặc nhóm hiện có cùng chủ đề nghiệp vụ để đặt test.
5. Dùng @Nested khi nhiều tình huống chia sẻ bối cảnh và nhóm giúp đọc dễ hơn.
6. Dùng parameterized test khi nhiều bộ dữ liệu kiểm tra cùng một quy tắc.
7. Viết phần thân theo Arrange–Act–Assert và giữ dữ liệu quan trọng hiển thị.
8. Chạy test để xác nhận nó được phát hiện và có thể thất bại vì đúng lý do.
9. Khi refactor production, kiểm tra tên và nhóm test vẫn đúng với hành vi mà chúng mô tả.

~~~mermaid
flowchart TD
    A["Yêu cầu hoặc quy tắc nghiệp vụ"] --> B["Viết câu mô tả hành vi"]
    B --> C["Xác định bối cảnh và kết quả"]
    C --> D["Đặt tên test theo hành vi"]
    D --> E["Chọn lớp và nhóm phù hợp"]
    E --> F["Viết Arrange - Act - Assert"]
    F --> G["Chạy và xác nhận test"]
    G --> H{"Tên và nhóm còn đúng sau refactor?"}
    H -- "Có" --> I["Giữ test như tài liệu sống"]
    H -- "Không" --> D
~~~

## 13. Checklist rà soát tên và cấu trúc kiểm thử

Trước khi hoàn thành một test, hãy kiểm tra:

- [ ] Tên test nêu được kết quả hoặc hành vi mong đợi.
- [ ] Điều kiện hoặc bối cảnh quan trọng có thể nhận ra từ tên hoặc nhóm.
- [ ] Tên không chỉ lặp lại tên phương thức production.
- [ ] Tên không phụ thuộc vào lớp private, thuật toán hoặc cấu trúc dữ liệu nội bộ.
- [ ] Lớp test có một chủ đề nghiệp vụ rõ ràng.
- [ ] Nhóm @Nested tạo thêm ngữ cảnh hữu ích, không chỉ làm cấu trúc dài hơn.
- [ ] Parameterized test chỉ gom các ví dụ của cùng một quy tắc.
- [ ] Phần thân test thể hiện được Arrange–Act–Assert.
- [ ] Helper có tên nghiệp vụ và không che khuất dữ liệu quan trọng.
- [ ] Test độc lập và không dựa vào thứ tự chạy.
- [ ] Báo cáo JUnit hiển thị tên dễ hiểu khi test thất bại.

Một bộ kiểm thử có tên rõ và nhóm hợp lý giúp lập trình viên hiểu hệ thống qua các ví dụ có thể chạy được. Khi test mô tả hành vi thay vì lặp lại cấu trúc nội bộ, nhóm có thể đổi tên, di chuyển hoặc tái cấu trúc mã với ít sửa đổi không cần thiết hơn. Điều đó giữ cho bộ test vừa là công cụ phản hồi của TDD, vừa là tài liệu đáng tin cậy về những điều hệ thống cam kết thực hiện.

