# Nhận diện bình luận phải giải thích mã khó hiểu (Comments)

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một số **comment (bình luận trong mã)** là tín hiệu code smell: chúng đang cố bù cho tên gọi, cấu trúc hoặc trách nhiệm chưa rõ.
- Phân biệt bình luận **kể lại mã đang làm gì** với bình luận **làm rõ lý do, ràng buộc và quyết định thiết kế** cần giữ.
- Nhận diện các dấu hiệu như điều kiện dài kèm chú giải, comment chia khối của **Long Method**, comment bị lỗi thời, comment mâu thuẫn mã và mã cũ bị comment-out.
- Kiểm chứng bằng **ngữ cảnh nghiệp vụ, caller, test, lịch sử thay đổi và chỉ số** trước khi chọn các kỹ thuật **Rename, Extract Method, Introduce Explaining Variable, Move Method, Extract Class** hoặc giữ nguyên comment.
- Refactor để mã dễ hiểu mà vẫn bảo toàn hành vi, đồng thời không làm mất thông tin lịch sử hoặc điều kiện nghiệp vụ quan trọng.

## 1. Vì sao comment cũng có thể là code smell?

Comment là phần văn bản dành cho người đọc, thường không được chương trình thực thi. Comment có ích khi cung cấp **ngữ cảnh mà mã không thể hoặc không nên tự nói hết**. Tuy nhiên, đôi khi một đoạn comment dài chỉ để giải thích *mã có nghĩa gì* vì bản thân mã khó hiểu:

```java
// Nếu cờ là true thì lấy danh sách đang hoạt động,
// lọc theo thời hạn, rồi bỏ phần tử đã xử lý...
List<Item> result = doWork(items, true, 1);
```

Ở đây comment đang “dịch” một API thiếu ngữ nghĩa: `doWork`, `true` và `1` chưa cho người đọc biết ý định. Mỗi khi cách triển khai đổi mà comment không được sửa, chúng có thể trở thành **hai nguồn sự thật mâu thuẫn**.

Dạng code smell này thường được gọi là **Comments** hoặc **bình luận che giấu vấn đề**. Smell nằm ở **cấu trúc mã cần lời thuyết minh để được hiểu**, chứ không nằm ở việc có comment.

> **Câu hỏi trung tâm:** Nếu xóa comment này, mã còn cho thấy *ý định và trách nhiệm* không? Nếu chưa, nên làm rõ mã bằng tên gọi, kiểu dữ liệu và ranh giới hàm hay giữ comment vì nó chứa thông tin không thể hiện được trong mã?

Không nên xóa comment chỉ vì công cụ phân tích tĩnh gắn cảnh báo. Một comment giải thích **vì sao phải làm khác cách thông thường** có thể chính là phần quan trọng nhất để người sau không vô tình tạo bug.

## 2. Phân biệt comment “che mã khó hiểu” và comment “giữ tri thức cần thiết”

Hai loại comment có thể nhìn giống nhau về độ dài nhưng khác mục đích.

| Loại bình luận | Ví dụ mục đích | Nhận định ban đầu |
| --- | --- | --- |
| **Lặp lại thao tác hiển nhiên** | “Tăng biến đếm lên một” ngay trước `count++` | Ít thông tin mới; có thể bỏ nếu mã đã rõ |
| **Dịch tên và điều kiện khó hiểu** | “Cờ 1 nghĩa là chế độ gửi nhanh” trước `send(message, 1)` | Nghi vấn tên API, magic number hoặc flag argument |
| **Đánh dấu nhiều bước trong một hàm** | “Bước 1 kiểm tra”, “Bước 2 tính giá”, “Bước 3 lưu DB” trong hàm dài | Có thể là gợi ý chia theo trách nhiệm; cần đọc thân hàm |
| **Giải thích một quyết định khác thường** | “Để tương thích đơn cũ, hóa đơn dùng phí đã chốt” | **Nên giữ** nếu đây là ràng buộc có thật và khó suy ra từ mã |
| **Ghi hợp đồng hoặc giới hạn của API** | Cảnh báo đơn vị, ngoại lệ, tính bất biến, side effect | Có thể cần ở ranh giới công khai |
| **Giải thích workaround có căn cứ** | “Đối tác X trả trùng callback; xử lý idempotent theo mã giao dịch” | Có ích nếu có bối cảnh, giới hạn và tham chiếu đáng tin |
| **Comment lỗi thời, mâu thuẫn với mã** | “Đơn từ 500.000đ miễn phí” nhưng biểu thức đã dùng 700.000đ | Nguy cơ gây hiểu sai; xác minh trước khi cập nhật |
| **Comment-out code** | Hàng chục dòng mã cũ được giữ dưới dạng bình luận | Thường làm rối và khiến người đọc không biết mã nào còn hiệu lực |

**Điều cần nhớ:** comment giúp người đọc hiểu **tại sao**, còn tên và cấu trúc mã nên giúp hiểu **làm gì và ở đâu**. Đây là một định hướng thực hành, không phải quy tắc tuyệt đối: thuật toán khó, công thức khoa học hoặc ràng buộc giao thức đôi khi cần comment giải thích cả *cách thức*.

## 3. Những dấu hiệu bình luận đang che vấn đề

### 3.1. Comment cần thiết chỉ để giải nghĩa một điều kiện

```java
// Khách còn hoạt động, có chi tiêu lịch sử đạt ngưỡng,
// thuộc hạng GOLD hoặc PLATINUM thì được giảm 5%.
if (c.active() && c.spent() >= 1_000_000L
        && (c.tier() == Tier.GOLD || c.tier() == Tier.PLATINUM)) {
    // ...
}
```

Điều kiện có thể chính xác, nhưng tên `c` và `spent()` thiếu ngữ cảnh. Nếu điều kiện này là một **quy tắc được tái sử dụng hoặc thay đổi độc lập**, tên hàm như `qualifiesForLoyaltyDiscount` sẽ giúp người đọc nhận ra ý định ngay tại nơi gọi.

**Đừng vội kết luận:** một điều kiện dài nhưng duy nhất, dễ nhìn và ít thay đổi có thể không cần lớp/hàm riêng. Cần xét trách nhiệm, tần suất thay đổi và test.

### 3.2. Comment dùng làm tiêu đề cho các phần không liên quan của Long Method

```java
void checkout(Order order) {
    // Kiểm tra quyền và dữ liệu.
    // ... nhiều nhánh ...

    // Tính giảm giá và phí giao hàng.
    // ... nhiều nhánh ...

    // Thu tiền và lưu dữ liệu.
    // ... nhiều tác dụng phụ ...

    // Gửi email.
    // ... gọi nhà cung cấp ...
}
```

Các comment làm cho một hàm dài trông có tổ chức, nhưng có thể đang **che các lý do thay đổi độc lập**. Một hàm điều phối rõ ràng có thể giữ thứ tự bước; còn chi tiết xác thực, định giá, thanh toán và thông báo nên được đánh giá xem có nơi sở hữu phù hợp chưa.

### 3.3. Comment giải thích biến hoặc tham số khó hiểu

```java
// true = có gửi xác nhận; false = chỉ lưu.
saveOrder(order, true);

// 2 = chế độ hoàn tiền một phần.
refund(payment, 2);
```

Ý định khó đọc tại caller. Có thể cân nhắc **phương thức có tên rõ**, enum hoặc một kiểu miền thích hợp, tùy các lựa chọn có phải hành vi độc lập hay chỉ là giá trị dữ liệu.

### 3.4. Bình luận “đừng đụng vào” nhưng không có lý do

```java
// ĐỪNG SỬA ĐOẠN NÀY!!!
if (legacyFlag) {
    // ...
}
```

Comment này biểu thị **bất định hoặc sợ thay đổi**. Điều tra xem có ràng buộc tương thích, hợp đồng đối tác, lỗi lịch sử hoặc test còn thiếu không. Nếu có, ghi đúng **nguyên nhân, phạm vi ảnh hưởng và cách kiểm chứng**, thay vì giữ một cảnh báo mơ hồ.

### 3.5. Comment đã lỗi thời hoặc trái với hành vi hiện tại

```java
// Miễn phí vận chuyển khi đơn từ 500.000 VND.
return totalVnd >= 700_000L ? 0L : 30_000L;
```

Đây là **mâu thuẫn cần xác minh**, không phải tín hiệu để sửa con số theo comment ngay lập tức. Quy tắc đã có thể đổi thành 700.000đ trong một yêu cầu mới, còn comment bị quên cập nhật. Cũng có thể mã sai và comment còn đúng. Cần đối chiếu đặc tả, test và lịch sử.

### 3.6. Comment-out code và TODO không có ngữ cảnh

```java
// paymentGateway.charge(order); // Đã tắt từ trước?
// oldBillingClient.send(...);    // Có còn dùng không?

// TODO: sửa logic này sau.
```

Mã bị comment-out làm người đọc khó phân biệt **đường chạy thật** với phương án cũ. Lịch sử Git thường phù hợp hơn để lưu các phiên bản đã bỏ. Với TODO, một ghi chú hữu ích cần nêu **vấn đề còn lại, tác động và điều kiện xử lý**; nếu có issue hợp lệ, liên kết tới issue.

Không được tự xóa đoạn “tạm tắt” nếu thực chất nó mô tả một biện pháp vận hành cần giữ. Hãy kiểm tra nguyên nhân và caller trước.

## 4. Ví dụ xuyên suốt: điều kiện ưu đãi bị comment giải thích

Giả sử một ứng dụng thương mại điện tử có chính sách minh họa:

- Khách hàng phải **đang hoạt động**.
- Tổng chi tiêu lịch sử phải **từ 1.000.000đ trở lên**.
- Hạng hội viên là **GOLD hoặc PLATINUM**.
- Khi đủ điều kiện, giá trị đơn hàng được giảm **5%**, làm tròn xuống đơn vị VND.

Các giá trị chỉ phục vụ bài học. Quy tắc thực tế có thể khác về cách tính chi tiêu, thời điểm chốt trạng thái, phạm vi giảm giá và làm tròn.

### 4.1. Trước refactoring: comment dịch logic

```java
final class LoyaltyPricing {
    // Trả số tiền phải trả sau ưu đãi khách thân thiết.
    static long amountToPay(Customer c, long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        // Khách đang hoạt động, đã chi ít nhất 1 triệu,
        // và là GOLD hoặc PLATINUM thì nhận giảm 5%.
        if (c.active() && c.lifetimeSpendVnd() >= 1_000_000L
                && (c.tier() == Tier.GOLD
                    || c.tier() == Tier.PLATINUM)) {
            // Tính giảm giá theo phần trăm.
            long discountVnd =
                Math.multiplyExact(subtotalVnd, 5L) / 100L;
            return subtotalVnd - discountVnd;
        }

        // Nếu không đủ điều kiện thì giữ giá gốc.
        return subtotalVnd;
    }
}
```

Phần khó hiểu không chỉ là dòng dài. Hàm đang **đồng thời quyết định tư cách hưởng ưu đãi và thực hiện phép tính giá**. Comment cố gắng đặt tên cho điều kiện nhưng tên `c`, các con số cố định và biểu thức dài buộc caller phải đọc chi tiết để biết tiêu chí.

### 4.2. Đề xuất sau refactoring: đặt tên cho quyết định

Nếu việc xác định người đủ điều kiện là một quy tắc có ý nghĩa và có thể được kiểm thử riêng, có thể viết:

```java
import java.util.Objects;

enum Tier { BASIC, GOLD, PLATINUM }

record Customer(
    boolean active,
    long lifetimeSpendVnd,
    Tier tier
) {}

final class LoyaltyPricing {
    private static final long MIN_LIFETIME_SPEND_VND = 1_000_000L;
    private static final long DISCOUNT_PERCENT = 5L;

    static long amountToPay(Customer customer, long subtotalVnd) {
        Objects.requireNonNull(customer, "customer");

        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (!qualifiesForLoyaltyDiscount(customer)) {
            return subtotalVnd;
        }

        long discountVnd =
            Math.multiplyExact(subtotalVnd, DISCOUNT_PERCENT) / 100L;
        return subtotalVnd - discountVnd;
    }

    static boolean qualifiesForLoyaltyDiscount(Customer customer) {
        boolean preferredTier =
            customer.tier() == Tier.GOLD
            || customer.tier() == Tier.PLATINUM;

        return customer.active()
            && customer.lifetimeSpendVnd() >= MIN_LIFETIME_SPEND_VND
            && preferredTier;
    }
}
```

Ở phiên bản sau:

- `amountToPay` bộc lộ ý định: **nếu không đủ điều kiện thì giữ nguyên giá, nếu đủ thì áp dụng giảm**.
- `qualifiesForLoyaltyDiscount` đặt tên cho một quyết định có ý nghĩa.
- `preferredTier` giải thích một **nhóm điều kiện** thay cho comment dịch từng toán tử.
- Hai giá trị `MIN_LIFETIME_SPEND_VND` và `DISCOUNT_PERCENT` có tên, làm rõ vai trò của chúng.

Nhưng vẫn phải đặt câu hỏi **ai sở hữu chính sách đủ điều kiện**. Nếu nhiều luồng khác cũng cần quy tắc này, một `LoyaltyEligibilityPolicy` độc lập có thể hợp lý. Nếu chỉ có một hàm đơn giản, chưa chắc cần tách thành nhiều lớp.

**Giới hạn của ví dụ:** `Math.multiplyExact` có thể ném ngoại lệ khi tổng tiền rất lớn; cách xử lý tràn và làm tròn phải được xác nhận theo hợp đồng tiền tệ. Mã chỉ cho thấy cách đặt tên và tách trách nhiệm, không phải một mô hình ưu đãi hoàn chỉnh.

### 4.3. Vì sao không nên xóa tất cả comment?

Giả sử chính sách có một ngoại lệ theo hợp đồng: **đơn đã thanh toán phải giữ mức ưu đãi được xác nhận lúc đặt hàng**, dù hạng hội viên thay đổi sau đó.

Một comment giải thích lý do có thể rất cần thiết gần nơi chốt kết quả:

```java
// Với hóa đơn đã phát hành, hiển thị số tiền giảm đã chốt trên đơn.
// Không tính lại theo hạng hội viên hiện tại, vì kết quả lịch sử
// phải khớp chứng từ giao dịch tại thời điểm xác nhận.
Invoice invoice = invoiceFactory.fromSettledOrder(settledOrder);
```

Tên `fromSettledOrder` diễn đạt hành động, còn comment giữ **quy tắc về tính nhất quán thời gian**. Nếu quy tắc này đã có văn bản nghiệp vụ hoặc quyết định kiến trúc, nên trỏ tới nguồn đáng tin cậy trong dự án.

Đây là **comment có giá trị**, không phải smell chỉ vì nó dài.

## 5. Kiểm chứng bằng test: tên rõ có thật sự giữ đúng hành vi?

Khi tách điều kiện sang hàm có tên, cần xác minh **biểu thức logic không đổi**. Sửa dấu ngoặc hoặc thay `&&` bằng `||` có thể thay đổi hoàn toàn những người đủ điều kiện.

### 5.1. Bảng quyết định theo giả định của ví dụ

| Hoạt động? | Chi tiêu lịch sử | Hạng | Đủ điều kiện? | Số tiền sau giảm nếu subtotal 200.000đ |
| --- | ---: | --- | --- | ---: |
| Có | 1.000.000đ | GOLD | Có | 190.000đ |
| Có | 1.000.000đ | PLATINUM | Có | 190.000đ |
| Có | 999.999đ | GOLD | Không | 200.000đ |
| Không | 2.000.000đ | PLATINUM | Không | 200.000đ |
| Có | 2.000.000đ | BASIC | Không | 200.000đ |

Bảng thể hiện **đặc tả minh họa**: cả ba điều kiện (active, ngưỡng chi tiêu, hạng phù hợp) đều bắt buộc, trong đó hạng có hai lựa chọn.

### 5.2. Unit test JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LoyaltyPricingTest {
    @Test
    void appliesDiscountAtMinimumSpendForGoldCustomer() {
        Customer customer = new Customer(true, 1_000_000L, Tier.GOLD);

        assertTrue(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
        assertEquals(190_000L,
            LoyaltyPricing.amountToPay(customer, 200_000L));
    }

    @Test
    void rejectsCustomerJustBelowSpendThreshold() {
        Customer customer = new Customer(true, 999_999L, Tier.GOLD);

        assertFalse(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
        assertEquals(200_000L,
            LoyaltyPricing.amountToPay(customer, 200_000L));
    }

    @Test
    void inactivePlatinumCustomerIsNotEligible() {
        Customer customer = new Customer(false, 2_000_000L, Tier.PLATINUM);

        assertFalse(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
    }

    @Test
    void activeBasicCustomerIsNotEligible() {
        Customer customer = new Customer(true, 2_000_000L, Tier.BASIC);

        assertFalse(LoyaltyPricing.qualifiesForLoyaltyDiscount(customer));
    }

    @Test
    void rejectsNegativeSubtotal() {
        Customer customer = new Customer(true, 2_000_000L, Tier.GOLD);

        assertThrows(IllegalArgumentException.class,
            () -> LoyaltyPricing.amountToPay(customer, -1L));
    }
}
```

Test cho thấy sự chính xác của điều kiện **theo ví dụ đã mô tả**. Nó chưa bao phủ mọi quy tắc tiền tệ, dữ liệu null, đồng thời hay lịch sử giao dịch. Trong dự án thực, test cần phản ánh đặc tả được xác nhận, không chỉ lặp lại cách viết hiện tại của mã.

### 5.3. Khi comment mâu thuẫn mã

Giả sử comment viết “ưu đãi cho mọi khách hạng GOLD”, nhưng code còn yêu cầu chi tiêu lịch sử ít nhất một triệu đồng.

Đừng chọn comment hoặc code làm “sự thật” theo cảm giác. Cần:

1. Tìm quyết định nghiệp vụ hiện hành và thời điểm hiệu lực.
2. Xem test trước đó có khẳng định điều kiện chi tiêu không.
3. Đọc commit/PR đã thêm điều kiện hoặc sửa comment.
4. Làm rõ đây là **comment lỗi thời** hay **bug của logic**.
5. Cập nhật code, test và comment cho khớp **sau khi biết đặc tả đúng**.

Nếu chỉ đổi comment trong khi logic sai, vấn đề nghiệp vụ còn nguyên. Nếu sửa logic cho khớp một comment cũ, ta có thể tạo ra bug mới.

## 6. Những comment cần giữ vì không thể thay bằng tên hàm

Một codebase dễ đọc thường có ít **comment kể lại thao tác**, nhưng không nhất thiết có ít comment nói chung.

### 6.1. Giải thích *tại sao* có một hành vi bất thường

```java
// Phía đối tác có thể gửi lại cùng mã sự kiện khi retry.
// Chỉ cập nhật trạng thái lần đầu để tránh cộng số dư hai lần.
if (processedEventIds.add(event.id())) {
    balanceLedger.apply(event);
}
```

Comment này mô tả **hợp đồng tích hợp và hệ quả**. Tuy nhiên, ví dụ chỉ minh họa ý tưởng idempotency trong một tiến trình: một `Set` trong bộ nhớ không đủ bảo đảm idempotency xuyên nhiều instance, restart hoặc giao dịch đồng thời. Hệ thống thực cần cơ chế có tính bền vững và đồng bộ phù hợp.

Nếu có tài liệu đối tác hoặc ca sự cố đáng tin, comment nên trỏ tới nguồn đó thay vì biến thành lời khẳng định không kiểm chứng.

### 6.2. Cảnh báo đánh đổi kỹ thuật hoặc giới hạn thuật toán

Ví dụ một hàm dùng bộ nhớ bổ sung để giảm thời gian chạy, hoặc chủ ý sắp xếp dữ liệu trước khi so sánh vì API ngoài không bảo đảm thứ tự. Comment có thể giải thích **lựa chọn và hậu quả nếu bỏ bước ấy**.

Tên hàm `sortBeforeMatching` cho biết hành động, nhưng không luôn diễn đạt lý do “để kết quả xác định được giữa các lần chạy”.

### 6.3. Hợp đồng công khai, đơn vị, ngoại lệ và tác dụng phụ

```java
/**
 * Trả về phí vận chuyển đã chốt tại thời điểm xác nhận đơn.
 *
 * @return Số tiền theo đơn vị VND, không tính lại theo chính sách hiện tại.
 * @throws IllegalStateException nếu đơn chưa được xác nhận.
 */
long settledShippingFeeVnd() {
    // ...
}
```

Javadoc hữu ích khi người dùng API cần biết **điều kiện gọi, đơn vị, trường hợp lỗi và tính ổn định của kết quả**. Nếu Javadoc chỉ viết “trả về phí vận chuyển” trong khi tên phương thức đã rõ, nó ít giá trị hơn.

### 6.4. Quyết định nghiệp vụ, pháp lý hoặc tương thích lịch sử

Các ngoại lệ về thời điểm tính thuế, chính sách hoàn tiền, cách làm tròn, phiên bản file, dữ liệu cũ hoặc giao thức bên ngoài có thể cần chú thích giải thích nguồn gốc.

Nhưng comment không thay thế tài liệu chính thức. Khi phù hợp, hãy liên kết **mã yêu cầu, quyết định kiến trúc, issue hoặc test** thực sự tồn tại; không tạo liên kết giả chỉ để comment trông đáng tin.

### 6.5. Thuật toán khó cần chứng minh hoặc dẫn nguồn

Mã tối ưu bit-level, tính toán số học, giao thức đồng thời hoặc biến đổi thuật toán có thể cần lời giải thích **bất biến, điều kiện hội tụ, xử lý số và cơ sở toán học**. Ép một thuật toán như vậy thành nhiều hàm nhỏ chỉ để bỏ comment có thể khiến mạch lập luận khó theo dõi hơn.

**Tiêu chí giữ comment:** nó mang thông tin **không thể được mã diễn đạt rõ bằng một thay đổi cấu trúc hợp lý**, và thông tin ấy vẫn được xác nhận là đúng.

## 7. Comment có thể là dấu hiệu của các smell khác

Comment che mã khó hiểu thường **đi kèm**, nhưng không đồng nhất với các code smell về trách nhiệm khác.

| Smell có liên quan | Biểu hiện comment thường gặp | Câu hỏi cần kiểm chứng |
| --- | --- | --- |
| **Long Method** | Nhiều comment “Bước 1, 2, 3” chia một hàm thành các khối logic | Các khối là một thuật toán thống nhất hay nhiều trách nhiệm có thể tách? |
| **Large Class** | Comment đánh dấu “Phần email”, “Phần thanh toán”, “Phần báo cáo” trong cùng lớp | Lớp có thay đổi vì nhiều lý do độc lập không? |
| **Duplicate Code** | Cùng một comment và công thức nghiệp vụ được sao chép ở nhiều file | Các nơi có thực sự chia sẻ cùng quy tắc nghiệp vụ không? |
| **Feature Envy** | Comment diễn giải hàng loạt getter của đối tượng khác trước khi tính toán | Hành vi có thuộc đối tượng hoặc policy khác không? |
| **Shotgun Surgery** | Comment “nhớ cập nhật ở file X, Y, Z khi thay quy tắc” | Một quyết định có bị cài đặt rải rác, gây bỏ sót khi thay đổi? |
| **Long Parameter List / Flag Argument** | Comment giải mã `true`, `false`, `1`, `2` của API | Có thể làm rõ ý định bằng phương thức, enum hoặc value object không? |

Ví dụ:

```java
// Khi thay đổi ngưỡng phí, cũng phải sửa trong
// EmailFormatter và InvoiceRenderer.
if (subtotalVnd >= 500_000L) {
    // ...
}
```

Comment này là bằng chứng đáng điều tra về **Shotgun Surgery** hoặc **Duplicate Code ở mức quy tắc**. Nếu đây thật sự là một chính sách chung, nên tìm cách có **nguồn chịu trách nhiệm duy nhất** và test liên quan. Tuy nhiên, thay đổi giao diện, API và test ở nhiều tầng là điều bình thường; không phải mọi comment liệt kê nhiều file đều chứng minh smell.

## 8. Chọn kỹ thuật refactoring theo nguyên nhân

Mục tiêu là làm **ý định rõ hơn và trách nhiệm dễ thay đổi hơn**, không phải xóa mọi dấu `//`.

| Nguyên nhân đã kiểm chứng | Hướng xử lý phù hợp | Điều cần tránh |
| --- | --- | --- |
| Tên hàm, tên biến hoặc tham số mơ hồ | **Rename Method / Rename Variable / Rename Parameter** | Đổi tên chỉ cho đẹp nhưng vẫn che quyết định quan trọng |
| Điều kiện dài mô tả một quy tắc rõ nghĩa | **Extract Method** hoặc **Introduce Explaining Variable** | Trích nhiều helper chỉ trả về một biểu thức không có ý nghĩa riêng |
| Magic number, chuỗi biểu diễn lựa chọn hoặc đơn vị | Hằng số có tên, **enum/value object** khi hợp đồng thực sự cần | Gom hai giá trị trùng nhau nhưng thuộc hai chính sách độc lập |
| Một hàm có comment chia nhiều bước khác trách nhiệm | **Extract Method**, đôi khi **Extract Class** hoặc tách policy | Tách theo số dòng mà bỏ qua thứ tự tác dụng phụ và bất biến |
| Hành vi thuộc về dữ liệu hoặc lớp khác | **Move Method** hoặc một policy đúng nơi sở hữu | Chuyển vào entity/DTO máy móc, phá ranh giới kiến trúc |
| Cùng quy tắc nghiệp vụ bị diễn giải bằng comment ở nhiều nơi | Tập trung quyết định và tạo test nhất quán | Gộp các quy tắc độc lập chỉ vì comment giống nhau |
| Comment giải thích ràng buộc hợp đồng xác thực | **Giữ hoặc viết lại comment**, bổ sung liên kết tới nguồn thật | Xóa tri thức nghiệp vụ chỉ vì không muốn có comment |
| Mã cũ bị comment-out mà không còn chạy | Xác nhận rồi bỏ mã chết, sử dụng lịch sử phiên bản | Xóa đường khôi phục đang cần trong vận hành nếu chưa hiểu lý do |

### 8.1. Rename trước khi tạo abstraction mới

Nếu `x` thực ra là `eligibleSubtotalVnd`, đổi tên có thể giải quyết ngay nhu cầu comment “x là tổng tiền sau khuyến mãi dùng tính phí”.

Việc thêm một lớp `OrderPricingEligibilityContext` chỉ để chứa `x` đôi khi làm người đọc cần nhiều bước hơn mới hiểu.

### 8.2. Extract Method cho một khái niệm thực

Một hàm như `qualifiesForLoyaltyDiscount` có thể tốt nếu:

- Điều kiện là **quy tắc có tên trong miền nghiệp vụ**.
- Các caller hoặc test có nhu cầu hiểu và kiểm chứng riêng.
- Quy tắc có thể thay đổi độc lập với cách tính phần trăm.
- Chữ ký mới có đầu vào và đầu ra rõ, ít phụ thuộc trạng thái ẩn.

Ngược lại, tạo `isActive()` chỉ để bọc `customer.active()` ở một nơi chưa chắc giúp ích. Điểm dừng là khi người đọc đã hiểu mà không cần lật qua nhiều lớp phụ trợ.

### 8.3. Dùng comment để giải thích ràng buộc còn lại

Sau khi refactor, vẫn có thể giữ comment:

```java
// Báo cáo lịch sử dùng giá đã chốt trên đơn,
// không tính lại từ chương trình ưu đãi hiện tại.
return settledOrder.discountVnd();
```

Nếu thông tin này **ngắn, chính xác, có liên quan và không hiển nhiên**, comment là một phần của thiết kế dễ bảo trì.

## 9. Kiểm chứng bằng mã nguồn, test, lịch sử và chỉ số

Một nghi vấn có ích cần cụ thể hơn “code nhiều comment, cần dọn”. Ví dụ:

> “Phương thức `amountToPay` có comment giải thích điều kiện dài để xác định khách đủ ưu đãi. Khi chính sách hội viên đổi, nhiều caller có thể phải nhớ cùng biểu thức. Tôi sẽ đọc nơi gọi, test biên và lịch sử thay đổi để xác định có nên đặt tên và gom quy tắc này không.”

### 9.1. Bằng chứng từ mã nguồn

Khảo sát đúng đoạn mã và **caller**:

1. Comment giải thích **điều kiện nào, biến nào hoặc tác dụng phụ nào**?
2. Nếu che comment, vẫn thấy ý định qua tên hàm/kiểu/bố cục không?
3. Comment chứa **yêu cầu nghiệp vụ** hay chỉ diễn đạt lại phép toán?
4. Có bản sao của điều kiện và comment ở các lớp khác không?
5. Hàm hoặc lớp có nhiều nhóm logic thay đổi độc lập không?
6. Có mã bị comment-out hoặc TODO không nêu điều kiện hoàn tất không?
7. Có điều kiện xử lý lỗi, bảo mật, thứ tự thao tác hoặc tương thích lịch sử sẽ bị mất nếu refactor không?

### 9.2. Bằng chứng từ test

Test giúp phân biệt **một giải thích đúng** với **một lời kể lại hành vi chưa được kiểm chứng**.

| Mối nghi ngờ | Test hoặc kiểm chứng đáng cân nhắc |
| --- | --- |
| Comment mô tả điều kiện ưu đãi | Test dưới/đúng/trên ngưỡng, hạng hội viên và trạng thái hoạt động |
| Comment mô tả phí vận chuyển | Test biên ngưỡng, vùng, giảm giá và điều kiện áp dụng |
| Comment về thứ tự thanh toán/lưu/gửi | Integration test kiểm tra thứ tự, lỗi và tác dụng phụ |
| Comment về dữ liệu lịch sử | Test xác nhận giao dịch cũ không bị tính lại ngoài quy định |
| Comment về xử lý idempotent | Test retry/đồng thời theo mô hình thực tế, không chỉ một lần gọi |
| Comment về fallback hoặc tương thích | Test phiên bản dữ liệu cũ, trường hợp chưa biết và điều kiện thất bại |

**Test xanh không chứng minh comment đúng** nếu test chỉ tái hiện triển khai cũ. Cần đối chiếu **đặc tả nghiệp vụ**; khi đặc tả chưa rõ, có thể bổ sung characterization test để bảo vệ hành vi đang có trong lúc điều tra, nhưng không gọi đó là bằng chứng yêu cầu đã đúng.

### 9.3. Bằng chứng từ lịch sử thay đổi

Lịch sử commit/PR có thể trả lời:

- Comment ra đời khi nào và vì **vấn đề gì**?
- Code được thay đổi nhiều lần nhưng comment ít được cập nhật?
- Đã từng có bug do người sửa hiểu sai điều kiện hoặc bỏ qua ràng buộc được comment đề cập?
- Nhiều phương thức khác nhau có cùng thay đổi vì một chính sách không?
- Comment chứa mã issue hoặc đường dẫn tài liệu còn tồn tại và còn đúng không?

Đừng coi ngày tạo comment là ngày của yêu cầu nghiệp vụ. Lịch sử có thể bị ảnh hưởng bởi squash commit, copy file hoặc thay đổi định dạng. **Đọc nội dung diff và quyết định đi kèm** trước khi kết luận.

### 9.4. Chỉ số giúp chọn nơi xem, không được tự phán quyết

| Chỉ số hoặc tín hiệu | Gợi ý điều gì? | Giới hạn |
| --- | --- | --- |
| Số dòng comment / code | Vùng mã cần đọc, có thể nhiều phần giải thích | Tài liệu API hoặc thuật toán khó có thể cần nhiều comment hợp lý |
| Số comment “TODO”, “FIXME”, “HACK” | Các giả thuyết nợ kỹ thuật đang được ghi nhận | Không chứng minh bug hay cần sửa ngay |
| Độ phức tạp điều kiện, mức lồng nhánh | Comment có thể đang bù cho biểu thức khó đọc | Thuật toán hợp lệ cũng có thể phức tạp |
| Độ dài phương thức/lớp | Nhiều comment chia vùng có thể phản ánh Long Method/Large Class | LOC không đo số trách nhiệm |
| Số nơi lặp điều kiện và comment | Có thể có cùng quy tắc bị sao chép | Hai đoạn giống nhau có thể thuộc chính sách độc lập |
| Số lần comment và code bị lệch | Nơi người đọc dễ hiểu sai sau khi thay đổi | Cần kiểm chứng đâu mới là đặc tả đúng |
| Bug hồi quy ở khu vực có comment mơ hồ | Có thể chứng minh tác động bảo trì thực tế | Không tự quy nguyên nhân cho comment |

Một công cụ không thể biết comment “để tương thích hợp đồng” có thực sự phản ánh một hợp đồng còn hiệu lực hay không. **Chỉ số để ưu tiên đọc; quyết định dựa trên ngữ cảnh.**

## 10. Quy trình xử lý comment đáng nghi

Áp dụng lần lượt:

1. **Khoanh đúng dấu hiệu.** Ghi đoạn comment đang giải thích điều kiện, biến, mode hay quy trình nào.
2. **Hiểu hợp đồng thật.** Xác định đầu vào, đầu ra, ngoại lệ, tác dụng phụ, quyết định nghiệp vụ và trường hợp biên.
3. **Xác minh comment.** Đối chiếu test, yêu cầu, caller, lịch sử và tài liệu; phân biệt thông tin đúng, sai hoặc chưa rõ.
4. **Phân loại.** Comment đang kể *cái gì/cách làm*, giữ *lý do*, hay đã lỗi thời?
5. **Chọn cải thiện nhỏ nhất.** Rename, biến giải thích, Extract Method, Move Method, Extract Class, tách policy, viết lại comment hoặc giữ nguyên.
6. **Bảo vệ hành vi.** Test các quy tắc và đường lỗi quan trọng trước/sau; khi cần, test thêm tính nhất quán ở ranh giới.
7. **Cập nhật comment cùng mã.** Xóa phần lặp hoặc sai; giữ thông tin về lý do và giới hạn đã được xác nhận.
8. **Dừng khi mã dễ hiểu và trách nhiệm rõ.** Nếu tách thêm tạo nhiều helper hoặc xóa comment làm mất thông tin quan trọng, không cần tiếp tục.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Gặp comment giải thích một đoạn mã"] --> B{"Thông tin trong comment còn đúng?"}
    B -->|"Chưa rõ"| C["Kiểm chứng yêu cầu, test, lịch sử"]
    C --> B
    B -->|"Sai hoặc lỗi thời"| D["Xác nhận đặc tả; sửa code/comment/test cho khớp"]
    B -->|"Đúng"| E{"Comment chỉ kể lại điều mã đang làm?"}
    E -->|"Có"| F{"Tên và cấu trúc mã đã nói rõ ý định?"}
    F -->|"Chưa"| G["Rename / Extract Method / làm rõ trách nhiệm"]
    F -->|"Rồi"| H["Cân nhắc bỏ comment dư"]
    E -->|"Không"| I{"Comment chứa lý do hoặc ràng buộc cần biết?"}
    I -->|"Có"| J["Giữ và viết rõ nguồn, phạm vi, điều kiện"]
    I -->|"Không"| K["Đánh giá lại ích lợi của comment"]
    G --> L["Chạy test và xem lại khả năng đọc"]
    H --> L
    J --> L
    K --> L
    D --> L
```

Sơ đồ là một **công cụ đặt câu hỏi**. Nếu xác thực nghiệp vụ chưa xong, chưa nên tự đổi logic chỉ vì code có vẻ khó đọc.

## 11. Khi không nên sửa comment hoặc refactor quá tay

Một số trường hợp quyết định hợp lý là **giữ nguyên** hoặc cải thiện rất nhỏ.

**Thuật toán có chứng minh:** Một comment giải thích bất biến vòng lặp, điều kiện hội tụ hoặc đánh đổi bộ nhớ/thời gian có thể có giá trị hơn việc trích nhiều hàm nhỏ.

**Hợp đồng nhạy cảm:** Comment về đơn vị tiền, khả năng retry, dữ liệu đã chốt, quyền truy cập hoặc quy định xử lý lỗi có thể ngăn người đọc tự ý “đơn giản hóa” và làm đổi hành vi.

**Mã đã rõ:** Nếu comment chỉ là chú giải ngắn giúp định hướng cấu trúc nhưng không gây mâu thuẫn hoặc chi phí lớn, việc xóa bằng mọi giá không đem lại lợi ích đáng kể. Tuy nhiên, vẫn nên cân nhắc độ dài và độ chính xác.

**Thông tin chưa đủ:** Khi không thể xác minh tại sao tồn tại workaround, hãy ghi rõ thiếu bằng chứng và lên kế hoạch tìm nguồn chính thức thay vì tự xóa.

**Phạm vi thay đổi hẹp:** Một bản sửa bug khẩn cấp có thể chỉ cần sửa comment sai kèm test, còn tách cả lớp không nằm trong phạm vi an toàn của lần thay đổi đó.

Điểm dừng của refactoring không phải “đạt 0 comment”. Điểm dừng là **mã biểu đạt được ý định và trách nhiệm, các ràng buộc quan trọng được ghi rõ, hành vi được bảo vệ và không còn lý do đủ mạnh để chia nhỏ tiếp**.

## 12. Những sai lầm phổ biến

1. **“Comment nhiều là code xấu.”** Comment có thể là tài liệu API, giải thích thuật toán hoặc ràng buộc nghiệp vụ có giá trị.
2. **“Chỉ cần xóa comment là hết smell.”** Nếu tên khó hiểu, điều kiện dài và trách nhiệm chồng chéo vẫn tồn tại, vấn đề chưa được giải quyết.
3. **“Đổi tên là đủ cho mọi tình huống.”** Trách nhiệm bị phân tán có thể cần Move Method, Extract Class hoặc policy có nơi sở hữu rõ.
4. **“Comment luôn đúng vì được viết trước.”** Comment có thể lỗi thời, sai hoặc mô tả một chính sách hết hiệu lực.
5. **“Code luôn đúng vì test đang xanh.”** Test có thể thiếu trường hợp biên hoặc chỉ ghi nhận hành vi cũ.
6. **“Tách mỗi điều kiện thành nhiều phương thức nhỏ.”** Có thể làm mất mạch logic và tăng chi phí điều hướng.
7. **“Tất cả TODO đều là nợ kỹ thuật phải sửa ngay.”** Cần xác định rủi ro, tác động và điều kiện ưu tiên.
8. **“Thấy comment nhắc nhiều file là chắc chắn Shotgun Surgery.”** Một thay đổi API, schema, UI và test có thể hợp lý; hãy xem cùng quy tắc có bị cài đặt lặp không.
9. **“Có Git rồi thì mọi comment về lịch sử đều thừa.”** Git lưu bản sửa; comment cần thiết có thể giải thích **lý do hiện tại** của một quyết định mà diff không nói hết.
10. **“Có thể trộn refactoring với sửa nghiệp vụ.”** Đổi cấu trúc để dễ đọc khác với đổi điều kiện ưu đãi, ngưỡng phí hoặc cách xử lý lỗi; nên kiểm chứng từng mục tiêu riêng.

## 13. Bài tập vận dụng

### Tình huống A — Comment giải nghĩa biểu thức

```java
// Khách đạt chuẩn mua chịu nếu không bị khóa, đã xác thực
// và giới hạn tín dụng đủ lớn.
if (!c.locked() && c.verified()
        && c.creditLimitVnd() >= order.totalVnd()) {
    approveCreditPurchase(order);
}
```

Hãy trả lời:

1. Comment đang giải thích *mã làm gì* hay *vì sao phải làm vậy*?
2. Có nên đặt tên `eligibleForCreditPurchase` hoặc `canPurchaseOnCredit` không? Vì sao?
3. Hành vi nên nằm ở `Customer`, `CreditPolicy` hay lớp điều phối? Cần biết thêm thông tin gì?
4. Test nào bảo vệ trường hợp giới hạn tín dụng **bằng đúng** tổng đơn hàng, khách bị khóa và chưa xác thực?

**Gợi ý:** tên hàm có thể giúp dễ hiểu hơn, nhưng nơi sở hữu cần dựa vào ngữ cảnh: điều kiện mua chịu có thể là chính sách thay đổi độc lập hoặc cần dữ liệu giao dịch bổ sung.

### Tình huống B — Comment mâu thuẫn với mã

```java
// Miễn phí giao hàng cho đơn từ 500.000đ.
return subtotalVnd >= 700_000L ? 0L : 30_000L;
```

Nêu quy trình xác minh **con số nào đúng**. Bạn sẽ xem loại tài liệu, test và commit nào? Nếu phát hiện comment lỗi thời, sửa ở đâu? Nếu phát hiện code sai, làm sao tách việc sửa lỗi nghiệp vụ khỏi dọn code?

**Gợi ý:** không chỉnh hằng số chỉ vì tin một comment. Xác định đặc tả và thời điểm hiệu lực trước.

### Tình huống C — Comment không nên xóa

```java
// Dùng số tiền đã chốt tại thời điểm đặt hàng.
// Không tính lại khi xuất hóa đơn vì chính sách vận chuyển
// có thể đã thay đổi sau giao dịch.
return order.settledShippingFeeVnd();
```

Comment có lặp lại tên phương thức không? Nó mang **thông tin ràng buộc thời gian** nào? Có cần gắn tài liệu chính sách hoặc test xác nhận hóa đơn lịch sử giữ nguyên tiền không?

**Gợi ý:** ngay cả khi tên `settledShippingFeeVnd` đã rõ, comment về **lý do không tính lại** vẫn có thể có ích.

### Tình huống D — Comment chia khu vực trong một lớp

Một lớp `OrderManager` có nhiều comment tiêu đề: “Xác thực”, “Tính giá”, “Gửi email”, “Thống kê”, “Hoàn tiền”. Mỗi phần đã có hơn mười phương thức và được các nhóm khác nhau thường xuyên chỉnh sửa.

Hãy phân tích:

1. Đây là tín hiệu nào của **Large Class** và **Long Method** nếu có?
2. Làm sao dùng lịch sử để xem các phần có **lý do thay đổi độc lập**?
3. Khi nào nên Extract Class, khi nào chỉ đổi tên phương thức hoặc giữ một lớp điều phối?
4. Bạn cần loại test nào để tránh làm sai thứ tự thanh toán, lưu dữ liệu hoặc gửi thông báo?

### Bài tập tổng hợp: lập một hồ sơ chẩn đoán

Chọn một comment trong đoạn mã bạn đang học. Ghi:

| Nội dung | Ghi nhận cần có |
| --- | --- |
| Đoạn mã/comment | Vị trí, nội dung tóm tắt, phạm vi caller |
| Tín hiệu nghi ngờ | Comment đang dịch biểu thức, ghi lý do hay đã lỗi thời? |
| Bằng chứng từ mã | Tên biến, mức lồng, trách nhiệm, tác dụng phụ |
| Bằng chứng từ test | Hành vi biên và bất biến đã/ chưa được bảo vệ |
| Bằng chứng từ lịch sử | Commit/PR liên quan hoặc ghi rõ chưa kiểm tra |
| Bằng chứng phản bác | Comment chứa ràng buộc quan trọng nào cần giữ? |
| Lựa chọn | Rename, Extract, Move, giữ/viết lại comment hoặc chưa thay đổi |
| Điều kiện dừng | Mã rõ hơn, lý do được bảo toàn, test có ý nghĩa đạt |

Một kết luận **“giữ comment vì nó giải thích hợp đồng và được test bảo vệ”** hoàn toàn hợp lý nếu bạn có bằng chứng. Mục tiêu là cải thiện khả năng bảo trì, không phải giảm tối đa số lượng chú thích.

## Ghi nhớ

**Comment là dấu hiệu cần điều tra khi nó phải giải mã một đoạn code khó hiểu thay cho tên gọi và cấu trúc rõ ràng.** Hãy phân biệt lời kể lại thao tác với tri thức giải thích *vì sao*; đọc caller, kiểm chứng test, đặc tả và lịch sử trước khi sửa. Chọn **Rename, Extract Method, Move Method, Extract Class hoặc chính sách có nơi sở hữu phù hợp** nếu chúng thực sự cải thiện trách nhiệm và khả năng thay đổi. Giữ những comment bảo vệ kiến thức nghiệp vụ, hợp đồng và đánh đổi kỹ thuật cần thiết; đừng dọn mã máy móc.
