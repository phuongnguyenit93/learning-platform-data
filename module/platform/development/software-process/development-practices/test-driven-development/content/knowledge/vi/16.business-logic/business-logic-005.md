# Phân tích quy tắc chồng lấn và thứ tự ưu tiên

Trong phần mềm nghiệp vụ, một đầu vào có thể đồng thời thỏa mãn nhiều quy tắc. Một khách hàng vừa là thành viên, vừa có mã khuyến mãi; một giao dịch vừa đạt ngưỡng miễn phí, vừa thuộc nhóm cần kiểm tra bổ sung; một yêu cầu vừa có quyền theo vai trò, vừa bị giới hạn bởi trạng thái tài khoản. Nếu hệ thống không xác định rõ quy tắc nào thắng hoặc các quy tắc được kết hợp theo thứ tự nào, kết quả có thể phụ thuộc vào thứ tự dữ liệu, cách viết điều kiện hoặc chi tiết triển khai.

**Quy tắc chồng lấn** xảy ra khi nhiều điều kiện cùng đúng cho một tình huống. **Thứ tự ưu tiên** xác định cách giải quyết khi các quy tắc cạnh tranh hoặc tác động lên cùng một kết quả. Trong Test-Driven Development (TDD), cần làm rõ hai điều này trước khi triển khai: xác định kết quả mong đợi từ chính sách nghiệp vụ, viết kiểm thử cho trường hợp chỉ một quy tắc khớp, nhiều quy tắc cùng khớp, trường hợp hòa ưu tiên và các ranh giới. Sau đó mới viết mã tối thiểu để kiểm thử đạt rồi refactor.

## Vì sao quy tắc chồng lấn dễ gây lỗi?

Một điều kiện đơn lẻ thường dễ hiểu. Vấn đề xuất hiện khi nhiều điều kiện cùng tác động lên một kết quả và đặc tả không nói rõ quan hệ giữa chúng.

Ví dụ, cửa hàng có ba chương trình:

- Thành viên được giảm 10% cho đơn hàng từ 100.000 đồng.
- Chương trình cuối tuần giảm 20% cho đơn hàng từ 150.000 đồng.
- Mã `WELCOME` giảm 30.000 đồng cho khách hàng mới.

Một khách hàng mới là thành viên đặt hàng vào cuối tuần với subtotal 200.000 đồng có thể thỏa cả ba quy tắc. Hệ thống cần biết:

- Chỉ chọn một chương trình hay cho phép cộng dồn?
- Nếu chỉ chọn một, chương trình nào có ưu tiên cao nhất?
- Nếu hai chương trình có cùng mức ưu tiên thì xử lý ra sao?
- Ngưỡng được tính trước hay sau giảm giá?
- Giảm theo phần trăm được tính trên subtotal ban đầu hay số tiền còn lại sau giảm trước đó?
- Mã khuyến mãi có được kết hợp với miễn phí giao hàng không?

Nếu không có câu trả lời, hai lập trình viên có thể viết hai thuật toán đều hợp lý theo cách hiểu riêng nhưng tạo kết quả khác nhau. TDD không tự quyết định chính sách thay cho nghiệp vụ; nó giúp biến chính sách đã thống nhất thành các ví dụ có thể kiểm chứng.

## Phân biệt các kiểu quan hệ giữa quy tắc

Trước khi nói về ưu tiên, hãy phân loại quan hệ giữa các quy tắc. Không phải mọi trường hợp cùng khớp đều cần loại bỏ một quy tắc.

| Quan hệ | Ý nghĩa | Cách xử lý thường gặp |
|---|---|---|
| Loại trừ nhau | Không thể đồng thời áp dụng theo chính sách. | Chọn quy tắc thắng theo độ ưu tiên hoặc độ cụ thể. |
| Cộng dồn | Nhiều quy tắc được phép cùng tác động. | Áp dụng tất cả theo thứ tự được quy định, có giới hạn tổng. |
| Bổ sung | Một quy tắc xác định điều kiện, quy tắc khác xác định cách tính. | Kết hợp các phần theo vai trò đã phân chia. |
| Ghi đè | Một quy tắc đặc biệt thay thế kết quả chung. | Quy tắc ngoại lệ hoặc cụ thể hơn thắng quy tắc mặc định. |
| Phủ quyết | Một điều kiện cấm kết quả dù quy tắc khác cho phép. | Kiểm tra điều kiện phủ quyết trước khi áp dụng. |
| Không liên quan | Các quy tắc tác động lên các kết quả khác nhau. | Đánh giá độc lập, không tạo ưu tiên giả. |

Ví dụ, giảm giá sản phẩm và miễn phí giao hàng có thể là hai ưu đãi cộng dồn vì chúng tác động lên hai khoản khác nhau. Hai mã giảm giá cùng giảm subtotal có thể loại trừ nhau nếu chính sách chỉ cho dùng một mã. Quy tắc “tài khoản bị khóa không được đặt hàng” có thể là điều kiện phủ quyết, kể cả khi khách hàng có chương trình thành viên ưu đãi.

Đừng dùng một con số `priority` để giải quyết mọi loại quan hệ. Trước tiên phải biết quy tắc đang cạnh tranh, cộng dồn, bổ sung hay phủ quyết. Sau đó mới chọn mô hình phù hợp.

## Xác định chính sách ưu tiên một cách tường minh

Một chính sách ưu tiên tốt cần trả lời ít nhất bốn câu hỏi:

1. **Phạm vi cạnh tranh:** Những quy tắc nào được so sánh với nhau? Có thể phân theo nhóm như giảm giá subtotal, phí giao hàng, phân quyền hoặc giới hạn giao dịch.
2. **Tiêu chí thắng:** Quy tắc thắng vì mức ưu tiên cấu hình, độ cụ thể, vai trò, thời điểm, giá trị lớn nhất hay một tiêu chí nghiệp vụ khác?
3. **Trường hợp hòa:** Hai quy tắc ngang ưu tiên thì từ chối cấu hình, chọn theo quy tắc phụ đã công bố hay cho phép cả hai?
4. **Thứ tự áp dụng:** Nếu được cộng dồn, phép tính nào diễn ra trước và cách làm tròn ở từng bước ra sao?

Không nên mặc định “quy tắc được khai báo trước thắng” hoặc “quy tắc đầu tiên trong danh sách thắng” nếu thứ tự đó không được đặc tả như một phần chính sách. Thứ tự phần tử trong `List`, thứ tự truy vấn SQL hoặc thứ tự trả về từ một dịch vụ có thể thay đổi và không nên vô tình quyết định kết quả nghiệp vụ.

### Một số chiến lược ưu tiên phổ biến

| Chiến lược | Quy tắc lựa chọn | Ví dụ phù hợp |
|---|---|---|
| Ưu tiên cấu hình | Giá trị priority cao hơn thắng. | Chương trình khuyến mãi do nghiệp vụ quản lý. |
| Cụ thể hơn thắng | Điều kiện hẹp, áp dụng cho trường hợp chuyên biệt, ghi đè điều kiện chung. | Giá giao hàng riêng cho một khu vực so với giá mặc định toàn quốc. |
| Phủ quyết thắng | Điều kiện cấm luôn chặn hành động được cho phép bởi quy tắc khác. | Tài khoản bị khóa không thể giao dịch dù có quyền theo vai trò. |
| Mức quyền cao nhất hoặc thấp nhất | Chọn quyền theo chính sách an toàn đã xác định. | Hợp nhất quyền từ nhiều nhóm hoặc chính sách truy cập. |
| Kết quả bảo thủ hơn | Chọn giới hạn nghiêm ngặt hơn khi rủi ro cần được kiểm soát. | Hạn mức giao dịch lấy mức thấp nhất trong các giới hạn áp dụng. |
| Kết hợp theo thứ tự | Áp dụng từng quy tắc theo pipeline xác định. | Thuế, chiết khấu hoặc các bước biến đổi giá. |

Không có một chiến lược đúng cho mọi lĩnh vực. Chẳng hạn, với quyền truy cập, “quyền cho phép cao nhất thắng” có thể tạo lỗ hổng nếu một chính sách từ chối bị bỏ qua. Với hạn mức an toàn, chọn giới hạn thấp nhất thường hợp lý hơn. Tiêu chí phải đến từ nghiệp vụ và mô hình rủi ro.

## Ví dụ: chọn một chương trình giảm giá khi nhiều quy tắc cùng khớp

Giả sử cửa hàng thống nhất chính sách sau:

- `MEMBER10`: thành viên được giảm 10% khi subtotal từ 100.000 đồng.
- `WEEKEND20`: mọi khách hàng được giảm 20% vào cuối tuần khi subtotal từ 150.000 đồng, tối đa 50.000 đồng.
- Chỉ một chương trình giảm subtotal được áp dụng cho mỗi đơn hàng.
- Chương trình có `priority` lớn hơn thắng.
- Nếu hai chương trình khớp có cùng `priority` cao nhất, cấu hình bị xem là mơ hồ và phải báo lỗi; không chọn ngẫu nhiên theo thứ tự danh sách.
- Mức giảm không được âm hoặc vượt subtotal.

Với thành viên đặt hàng cuối tuần có subtotal 200.000 đồng, cả `MEMBER10` và `WEEKEND20` đều khớp. `WEEKEND20` có ưu tiên cao hơn nên thắng và giảm 40.000 đồng. Mức giảm thành viên không được cộng thêm.

### Bảng quyết định

| Khách hàng | Cuối tuần | Subtotal | Quy tắc khớp | Kết quả |
|---|---|---:|---|---|
| Thành viên | Không | 120.000 | `MEMBER10` | Giảm 12.000 |
| Khách mới | Có | 200.000 | `WEEKEND20` | Giảm 40.000 |
| Thành viên | Có | 200.000 | Cả hai | `WEEKEND20` thắng, giảm 40.000 |
| Thành viên | Có | 99.999 | Không có | Không giảm |
| Khách mới | Không | 200.000 | Không có | Không giảm |

Bảng quyết định giúp nhìn thấy các miền đầu vào và kết quả. Nó cũng chỉ ra những trường hợp cần kiểm thử riêng: chỉ một quy tắc khớp, hai quy tắc chồng lấn, không có quy tắc nào khớp và ranh giới subtotal.

## Mô hình hóa quy tắc và bộ chọn bằng Java

Ví dụ sau dùng Java 17 và JUnit 5. Mỗi quy tắc có mã định danh, mức ưu tiên, điều kiện áp dụng và cách tính mức giảm. `PromotionResolver` chịu trách nhiệm tìm các quy tắc khớp, chọn quy tắc ưu tiên cao nhất và phát hiện trường hợp hòa.

```java
import java.util.List;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.function.ToIntFunction;

record OrderContext(int subtotal, String customerType, boolean weekend) {
    OrderContext {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (customerType == null || customerType.isBlank()) {
            throw new IllegalArgumentException("Customer type is required");
        }
    }
}

record PromotionRule(
        String id,
        int priority,
        Predicate<OrderContext> condition,
        ToIntFunction<OrderContext> discount
) {
    boolean matches(OrderContext context) {
        return condition.test(context);
    }

    int discountFor(OrderContext context) {
        return discount.applyAsInt(context);
    }
}

record AppliedPromotion(String ruleId, int discountAmount) {}

final class PromotionResolver {
    Optional<AppliedPromotion> resolve(
            OrderContext context,
            List<PromotionRule> rules
    ) {
        List<PromotionRule> matching = rules.stream()
                .filter(rule -> rule.matches(context))
                .toList();

        if (matching.isEmpty()) {
            return Optional.empty();
        }

        int highestPriority = matching.stream()
                .mapToInt(PromotionRule::priority)
                .max()
                .orElseThrow();

        List<PromotionRule> highest = matching.stream()
                .filter(rule -> rule.priority() == highestPriority)
                .toList();

        if (highest.size() > 1) {
            throw new IllegalStateException(
                    "Ambiguous promotion priority: " + highestPriority
            );
        }

        PromotionRule winner = highest.get(0);
        int amount = winner.discountFor(context);
        if (amount < 0 || amount > context.subtotal()) {
            throw new IllegalStateException(
                    "Invalid discount from rule: " + winner.id()
            );
        }

        return Optional.of(new AppliedPromotion(winner.id(), amount));
    }
}
```

Trong mô hình này, số `priority` lớn hơn nghĩa là ưu tiên cao hơn. Quy tắc hòa ở mức cao nhất gây lỗi cấu hình thay vì phụ thuộc thứ tự danh sách. `Optional.empty()` biểu diễn không có chương trình phù hợp. Resolver chỉ chọn một quy tắc, đúng với chính sách “mỗi đơn chỉ dùng một chương trình giảm subtotal”.

Ví dụ tạo hai quy tắc:

```java
PromotionRule member10 = new PromotionRule(
        "MEMBER10",
        10,
        context -> context.customerType().equals("MEMBER")
                && context.subtotal() >= 100_000,
        context -> context.subtotal() / 10
);

PromotionRule weekend20 = new PromotionRule(
        "WEEKEND20",
        20,
        context -> context.weekend() && context.subtotal() >= 150_000,
        context -> Math.min(context.subtotal() / 5, 50_000)
);
```

Với subtotal `200_000`, cả hai điều kiện đều đúng cho thành viên vào cuối tuần. Resolver chọn `WEEKEND20` vì priority `20` lớn hơn `10`; số giảm là `40_000`.

## Viết kiểm thử cho trường hợp chồng lấn bằng JUnit 5

Kiểm thử cần xác nhận không chỉ số tiền giảm mà cả quy tắc thắng. Nếu chỉ kiểm tra tổng sau giảm, hai chương trình khác nhau có thể tình cờ tạo cùng kết quả và che giấu việc chọn sai.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class PromotionResolverTest {
    private final PromotionResolver resolver = new PromotionResolver();

    private final PromotionRule member10 = new PromotionRule(
            "MEMBER10",
            10,
            context -> context.customerType().equals("MEMBER")
                    && context.subtotal() >= 100_000,
            context -> context.subtotal() / 10
    );

    private final PromotionRule weekend20 = new PromotionRule(
            "WEEKEND20",
            20,
            context -> context.weekend() && context.subtotal() >= 150_000,
            context -> Math.min(context.subtotal() / 5, 50_000)
    );

    @Test
    void selectsHigherPriorityWhenBothRulesMatch() {
        OrderContext context = new OrderContext(200_000, "MEMBER", true);

        assertEquals(
                Optional.of(new AppliedPromotion("WEEKEND20", 40_000)),
                resolver.resolve(context, List.of(member10, weekend20))
        );
    }

    @Test
    void selectsMemberRuleWhenWeekendRuleDoesNotMatch() {
        OrderContext context = new OrderContext(120_000, "MEMBER", false);

        assertEquals(
                Optional.of(new AppliedPromotion("MEMBER10", 12_000)),
                resolver.resolve(context, List.of(member10, weekend20))
        );
    }

    @Test
    void returnsEmptyWhenNoRuleMatches() {
        OrderContext context = new OrderContext(90_000, "GUEST", false);

        assertEquals(
                Optional.empty(),
                resolver.resolve(context, List.of(member10, weekend20))
        );
    }

    @Test
    void rejectsTwoMatchingRulesWithSameHighestPriority() {
        PromotionRule anotherPriority20 = new PromotionRule(
                "NEW_CUSTOMER20",
                20,
                context -> context.customerType().equals("MEMBER"),
                context -> 10_000
        );
        OrderContext context = new OrderContext(200_000, "MEMBER", true);

        assertThrows(
                IllegalStateException.class,
                () -> resolver.resolve(
                        context,
                        List.of(member10, weekend20, anotherPriority20)
                )
        );
    }

    @Test
    void resultDoesNotDependOnInputListOrder() {
        OrderContext context = new OrderContext(200_000, "MEMBER", true);
        Optional<AppliedPromotion> expected = Optional.of(
                new AppliedPromotion("WEEKEND20", 40_000)
        );

        assertEquals(expected, resolver.resolve(context, List.of(member10, weekend20)));
        assertEquals(expected, resolver.resolve(context, List.of(weekend20, member10)));
    }
}
```

Các kiểm thử trên bảo vệ năm hành vi khác nhau: chọn quy tắc ưu tiên cao nhất, chọn quy tắc duy nhất khớp, không có quy tắc khớp, phát hiện hòa ưu tiên và không phụ thuộc thứ tự đầu vào. Kiểm thử cuối rất quan trọng: nó ngăn một thay đổi vô tình biến thứ tự danh sách thành chính sách nghiệp vụ.

## Kiểm thử ranh giới và điều kiện chồng lấn

Với mỗi quy tắc, hãy xác định miền đầu vào làm điều kiện chuyển từ sai sang đúng. Nếu điều kiện là `subtotal >= 150_000`, cần ít nhất kiểm thử ngay dưới ngưỡng, đúng ngưỡng và ngay trên ngưỡng.

| Điều kiện | Đầu vào | Kỳ vọng |
|---|---:|---|
| `subtotal >= 150_000` | `149_999` | Không khớp |
| `subtotal >= 150_000` | `150_000` | Khớp |
| `subtotal >= 150_000` | `150_001` | Khớp |

Sau khi kiểm tra từng điều kiện độc lập, kiểm tra phần giao của chúng. Với hai quy tắc A và B, tối thiểu cần xem xét:

| A khớp | B khớp | Mục tiêu kiểm thử |
|---|---|---|
| Không | Không | Kết quả mặc định hoặc không áp dụng quy tắc. |
| Có | Không | A được áp dụng. |
| Không | Có | B được áp dụng. |
| Có | Có | Chính sách chồng lấn được thực thi đúng. |

Với nhiều điều kiện, không nhất thiết phải kiểm tra toàn bộ tổ hợp nếu số lượng lớn. Hãy dùng bảng quyết định, phân nhóm tương đương, pairwise testing và đánh giá rủi ro để chọn tổ hợp có ý nghĩa. Các tổ hợp có khả năng gây xung đột hoặc ảnh hưởng tài chính, quyền truy cập và dữ liệu cần được ưu tiên.

### Kiểm tra điều kiện phủ quyết

Một số chính sách không nên tham gia cuộc đua priority thông thường. Ví dụ, tài khoản bị khóa không được đặt hàng dù khách hàng là thành viên hoặc có mã ưu đãi. Hãy biểu diễn đây là điều kiện phủ quyết rõ ràng:

```java
if (account.isLocked()) {
    throw new AccountLockedException(account.id());
}

// Chỉ sau khi qua điều kiện phủ quyết mới xét ưu đãi.
```

Kiểm thử cần chứng minh tài khoản bị khóa vẫn bị từ chối khi mọi điều kiện ưu đãi đều đúng, và không có tác dụng phụ thanh toán. Không nên hy vọng một priority cao nào đó sẽ tình cờ chặn được hành vi nếu chính sách bảo mật yêu cầu phủ quyết tuyệt đối.

## Phân biệt chọn một quy tắc với cộng dồn nhiều quy tắc

Ví dụ resolver ở trên chọn đúng một quy tắc. Nếu nghiệp vụ cho phép cộng dồn, thiết kế phải thể hiện rõ những quy tắc nào có thể kết hợp, giới hạn tổng và thứ tự tính.

Giả sử chính sách cho phép giảm 10% trên subtotal rồi trừ thêm 5.000 đồng, nhưng tổng mức giảm không vượt 40.000 đồng. Khi đó, thứ tự phép tính ảnh hưởng kết quả:

- Tính 10% trên subtotal ban đầu rồi trừ 5.000 đồng.
- Trừ 5.000 đồng trước rồi tính 10% trên số còn lại.

Với subtotal 200.000 đồng, cách thứ nhất giảm `25.000`; cách thứ hai giảm `24.500`. Cả hai đều có thể hợp lý về mặt toán học, nhưng chỉ một cách đúng với chính sách. Đặc tả phải nói rõ cơ sở tính và cách làm tròn.

Một pipeline cộng dồn có thể định nghĩa các bước với thứ tự tường minh:

```java
int afterPercentage = subtotal - percentageDiscount(subtotal);
int afterFixed = Math.max(0, afterPercentage - fixedDiscount);
int totalDiscount = Math.min(subtotal - afterFixed, MAX_TOTAL_DISCOUNT);
```

Không nên dùng `priority` để ngầm diễn đạt cả “chọn người thắng” và “thứ tự áp dụng”. Nếu tất cả quy tắc cộng dồn, priority có thể chỉ quyết định thứ tự; nếu chúng loại trừ nhau, priority quyết định quy tắc được chọn. Hai ý nghĩa này cần tên gọi và kiểm thử riêng.

Với phép tính tiền, hãy xác định đơn vị nhỏ nhất, kiểu dữ liệu và rounding mode. Nếu dùng `BigDecimal`, chọn rõ `RoundingMode` và scale; nếu dùng số nguyên theo đơn vị nhỏ nhất, bảo đảm phép chia và tỷ lệ có quy tắc làm tròn nhất quán. Các test cần có ví dụ mà hai thứ tự hoặc hai cách làm tròn tạo kết quả khác nhau.

## Thứ tự ưu tiên trong các miền nghiệp vụ khác

Nguyên tắc chồng lấn và precedence xuất hiện ở nhiều nơi:

| Miền | Quy tắc có thể chồng lấn | Câu hỏi về ưu tiên |
|---|---|---|
| Giá và khuyến mãi | Giá mặc định, giá theo khách hàng, giá theo khu vực, chương trình thời vụ. | Giá chuyên biệt có ghi đè giá mặc định không? Ưu đãi có cộng dồn không? |
| Phân quyền | Quyền từ vai trò, nhóm, quyền trực tiếp và chính sách từ chối. | Deny có thắng allow không? Quyền được hợp nhất theo mức nào? |
| Thuế và phí | Thuế theo khu vực, loại sản phẩm, miễn giảm và phí đặc biệt. | Xác định địa bàn nào, miễn giảm nào và cơ sở tính trước/sau phí. |
| Quy trình phê duyệt | Ngưỡng tiền, loại giao dịch, phòng ban và mức rủi ro. | Một hay nhiều cấp phê duyệt? Điều kiện nào bắt buộc thêm người duyệt? |
| Hạn mức | Hạn mức tài khoản, ngày, giao dịch và sản phẩm. | Lấy mức thấp nhất, mức chuyên biệt hay tổng hạn mức còn lại? |
| Xác thực dữ liệu | Quy tắc định dạng, ràng buộc miền và kiểm tra phụ thuộc. | Lỗi nào được báo trước? Có tiếp tục thu thập lỗi hay dừng ngay? |
| Điều phối yêu cầu | Cache, dữ liệu chính, fallback và circuit breaker. | Nguồn nào có thẩm quyền? Khi nào được dùng dữ liệu cũ? |

Ví dụ trong phân quyền thường cần chính sách “deny overrides” nếu một quy tắc từ chối phải thắng mọi quy tắc cho phép. Trong hạn mức, kết quả có thể là mức thấp nhất giữa hạn mức tài khoản và hạn mức giao dịch. Trong thuế, thứ tự áp dụng miễn giảm và tính thuế cần theo luật và chính sách cụ thể. Không nên sao chép cách chọn ưu tiên của chương trình khuyến mãi sang những miền này.

## Cách làm rõ quy tắc khi đặc tả chưa nói về chồng lấn

Nếu hai quy tắc cùng khớp nhưng tài liệu không xác định kết quả, đây là khoảng trống nghiệp vụ. Không nên tự suy ra từ thứ tự `if`, thứ tự dòng trong cấu hình hoặc kết quả hiện tại của hệ thống.

Hãy ghi lại một ví dụ cụ thể:

> Khách hàng là thành viên, đặt hàng vào cuối tuần, subtotal 200.000 đồng. `MEMBER10` và `WEEKEND20` đều khớp. Chỉ áp dụng chương trình có priority cao hơn hay cộng dồn hai mức giảm?

Sau đó yêu cầu chủ sở hữu nghiệp vụ xác nhận:

- Kết quả mong đợi và lý do.
- Quy tắc nào được ưu tiên, có ngoại lệ hay không.
- Trường hợp hòa priority được xử lý thế nào.
- Quy tắc có thể cộng dồn hay loại trừ.
- Cơ sở tính và cách làm tròn.
- Phạm vi áp dụng, ngày hiệu lực và múi giờ nếu có.

Khi quyết định được xác nhận, chuyển ví dụ thành test case và liên kết với mã quy tắc. Nếu vẫn chưa có quyết định, ghi trạng thái cần làm rõ và không triển khai một kết quả phỏng đoán như thể đó là chính sách.

## Quy trình TDD cho quy tắc chồng lấn

1. **Liệt kê các quy tắc liên quan.** Ghi ID, điều kiện khớp, kết quả, phạm vi và nguồn yêu cầu.
2. **Xác định quan hệ.** Đánh dấu loại trừ, cộng dồn, bổ sung, ghi đè, phủ quyết hay độc lập.
3. **Làm rõ precedence.** Xác định tiêu chí thắng, cách giải quyết hòa và thứ tự áp dụng nếu có nhiều bước.
4. **Tạo bảng quyết định.** Bao gồm trường hợp không khớp, từng quy tắc khớp riêng, nhiều quy tắc cùng khớp và ranh giới.
5. **Viết kiểm thử trước.** Mỗi test xác nhận kết quả quan sát được và quy tắc thắng; expected lấy từ chính sách đã duyệt.
6. **Chạy Red.** Xác nhận test thất bại vì hành vi còn thiếu hoặc sai. Lỗi biên dịch và cấu hình không phải Red của quy tắc nghiệp vụ.
7. **Triển khai tối thiểu.** Mã hóa quan hệ và ưu tiên tường minh; không dựa vào thứ tự tình cờ của danh sách.
8. **Chạy Green và refactor.** Giữ nguyên kết quả mong đợi, tách điều kiện và bộ chọn khi trách nhiệm khác nhau.
9. **Kiểm tra tổ hợp và tính ổn định.** Đảo thứ tự đầu vào, thử tie, ranh giới và tổ hợp rủi ro cao.
10. **Rà soát khi chính sách đổi.** Cập nhật quyết định, test và dữ liệu cấu hình cùng nhau; kiểm tra ảnh hưởng đến các quy tắc đang chồng lấn.

```mermaid
flowchart TD
    A[Liệt kê các quy tắc] --> B[Phân loại quan hệ giữa chúng]
    B --> C{Đặc tả đã xác định cách xử lý chồng lấn?}
    C -->|Chưa| D[Làm rõ với chủ sở hữu nghiệp vụ]
    D --> E[Chốt oracle và precedence]
    C -->|Rồi| E
    E --> F[Lập bảng quyết định và test case]
    F --> G[Viết test và xác nhận Red]
    G --> H[Triển khai bộ chọn hoặc pipeline]
    H --> I[Green, Refactor và chạy test liên quan]
    I --> J[Kiểm tra tie, biên và thứ tự đầu vào]
```

## Những lỗi thiết kế và kiểm thử thường gặp

- **Dựa vào thứ tự khai báo:** quy tắc đầu tiên trong list thắng dù không có chính sách. Dùng precedence rõ ràng hoặc mô hình pipeline được đặc tả.
- **Dùng `if/else` lồng nhau mà không có bảng quyết định:** điều kiện chồng lấn bị che khuất. Viết các trường hợp cùng khớp thành test riêng.
- **Không định nghĩa trường hợp hòa:** hai quy tắc cùng ưu tiên có thể tạo kết quả không xác định. Từ chối cấu hình hoặc quy định tiêu chí phụ.
- **Nhầm ưu tiên với cộng dồn:** chọn một quy tắc thắng khác với áp dụng nhiều quy tắc theo thứ tự. Ghi rõ chiến lược.
- **Chỉ test từng quy tắc riêng:** mọi test đơn lẻ đều đạt nhưng khi nhiều điều kiện cùng đúng hệ thống chọn sai. Bổ sung test cho phần giao của các điều kiện.
- **Chỉ kiểm tra tổng cuối:** hai quy tắc khác nhau có thể tình cờ tạo cùng tổng. Kiểm tra ID hoặc kết quả quy tắc được chọn khi đó là một phần của hợp đồng.
- **Không kiểm tra ranh giới:** lỗi `<`/`<=`, thời điểm hết hạn hoặc giới hạn mức giảm dễ bị bỏ sót. Kiểm tra ngay dưới, đúng và ngay trên ngưỡng.
- **Expected được tính bằng cùng logic:** test lặp lại lỗi trong implementation. Lấy expected từ chính sách độc lập đã xác nhận.
- **Không kiểm tra thứ tự đầu vào:** kết quả thay đổi khi list hoặc thứ tự truy vấn thay đổi. Kiểm tra tính bất biến với thứ tự khi thứ tự không thuộc chính sách.
- **Coi mọi điều kiện là priority thông thường:** quy tắc phủ quyết như tài khoản bị khóa cần được mô hình hóa riêng.
- **Không xem xét làm tròn và cơ sở tính:** các phép cộng dồn có thể sai dù từng tỷ lệ riêng đúng. Đặc tả thứ tự, đơn vị và rounding.

## Checklist review quy tắc chồng lấn

- [ ] Mỗi quy tắc có ID, điều kiện, phạm vi và nguồn yêu cầu rõ ràng.
- [ ] Quan hệ giữa các quy tắc được xác định: loại trừ, cộng dồn, bổ sung, ghi đè, phủ quyết hoặc độc lập.
- [ ] Tiêu chí ưu tiên và ý nghĩa giá trị priority được ghi rõ.
- [ ] Trường hợp hai quy tắc cùng ưu tiên có cách xử lý xác định.
- [ ] Thứ tự áp dụng được đặc tả khi các quy tắc cộng dồn hoặc biến đổi cùng dữ liệu.
- [ ] Cơ sở tính, đơn vị và cách làm tròn đã được xác định.
- [ ] Có test cho từng quy tắc riêng, không có quy tắc khớp và trường hợp chồng lấn.
- [ ] Có test ngay dưới, tại và ngay trên các ngưỡng quan trọng.
- [ ] Có test xác nhận kết quả không phụ thuộc thứ tự đầu vào nếu thứ tự không phải chính sách.
- [ ] Có test cho điều kiện phủ quyết và các tác dụng phụ bị cấm.
- [ ] Expected đến từ chính sách đã xác nhận, không được tạo bằng cách gọi lại implementation.
- [ ] Thay đổi cấu hình hoặc chính sách được xem xét cùng các test liên quan.

Phân tích quy tắc chồng lấn giúp biến các điều kiện nghiệp vụ rời rạc thành một chính sách có thể dự đoán. Khi nhóm xác định rõ quan hệ giữa quy tắc, tiêu chí ưu tiên, cách xử lý hòa và thứ tự áp dụng, TDD có thể bảo vệ cả trường hợp thông thường lẫn những tổ hợp dễ gây sai lệch. Bộ kiểm thử khi đó xác nhận không chỉ từng quy tắc riêng mà còn cách chúng phối hợp trong những tình huống thực tế.
