# Phân biệt tái sử dụng mã với chia sẻ cùng một quy tắc nghiệp vụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **tái sử dụng mã** (code reuse) với **chia sẻ một quy tắc nghiệp vụ** (shared business rule) khi thiết kế phần mềm.
- Giải thích vì sao **hai đoạn mã giống nhau chưa chắc phải gộp**, và **hai đoạn mã khác nhau vẫn có thể đang sao chép cùng một quyết định nghiệp vụ**.
- Nhận diện các rủi ro liên quan đến **Duplicate Code**, **Shotgun Surgery**, **Feature Envy**, **Long Method** và **Large Class** khi phân chia trách nhiệm.
- Kiểm chứng việc chia sẻ bằng **ngữ cảnh nghiệp vụ, test, lịch sử thay đổi và chỉ số**, thay vì áp dụng refactoring máy móc.
- Chọn nơi sở hữu quy tắc, thiết kế ranh giới sử dụng và bảo vệ hành vi khi quy tắc thay đổi theo thời gian.

## 1. Hai loại “dùng chung” thường bị đánh đồng

Khi xem xét **Duplicate Code**, phản xạ phổ biến là tìm các dòng giống nhau rồi trích thành một hàm. Cách làm ấy đôi khi đúng, nhưng điều cần phân biệt trước tiên là:

- **Tái sử dụng mã (code reuse):** nhiều nơi dùng lại cùng một cách triển khai, hàm tiện ích, thuật toán hoặc thành phần kỹ thuật để giảm mã lặp.
- **Chia sẻ cùng một quy tắc nghiệp vụ:** nhiều luồng cùng tuân theo **một quyết định nghiệp vụ**, do một chủ thể có trách nhiệm xác định và thay đổi. Hệ thống cần có một nguồn đáng tin cậy để biết quy tắc đang có hiệu lực và kết quả của nó.

Hai khái niệm có liên quan nhưng **không đồng nhất**. Một hàm dùng chung có thể phục vụ nhiều chính sách độc lập; ngược lại, một chính sách duy nhất có thể bị cài đặt ở nhiều nơi với hình thức rất khác nhau.

Ví dụ:

- Hai bộ phận tính giảm giá cùng dùng phép nhân 10% ở thời điểm hiện tại, nhưng mỗi bộ phận sở hữu **chính sách riêng**: việc dùng chung công thức số học không chứng minh nên gộp hai chính sách.
- Checkout viết điều kiện `subtotal >= 500_000`, còn email đọc một cấu hình rồi suy ra “miễn phí từ 500.000đ”: cú pháp khác nhau, nhưng nếu cùng quyết định phí vận chuyển cho một đơn hàng thì chúng có thể đang **nhân đôi cùng kiến thức nghiệp vụ**.

Điểm mấu chốt của nguyên tắc **DRY (Don't Repeat Yourself)** trong thiết kế là tránh nhiều nguồn độc lập phải được cập nhật để diễn đạt **cùng một thông tin hoặc quyết định**. DRY không có nghĩa “mọi chuỗi ký tự giống nhau đều phải được trừu tượng hóa”.

### Bảng so sánh

| Khía cạnh | Tái sử dụng mã | Chia sẻ một quy tắc nghiệp vụ |
| --- | --- | --- |
| Câu hỏi trung tâm | “Có thể dùng lại cách thực hiện này không?” | “Ai có quyền quyết định kết quả nghiệp vụ này?” |
| Đơn vị chia sẻ | Hàm, thuật toán, thư viện, thành phần kỹ thuật | Chính sách, điều kiện hợp lệ, công thức nghiệp vụ, quyết định có phiên bản |
| Động cơ | Giảm trùng lặp triển khai, công sức và sai sót kỹ thuật | Bảo đảm nhất quán, dễ thay đổi một chính sách và kiểm soát trách nhiệm |
| Dấu hiệu cần xem | Mã có chung cấu trúc, tham số, thuật toán | Các nơi có **cùng lý do thay đổi**, chủ sở hữu, phạm vi và thời điểm hiệu lực |
| Rủi ro khi chia sẻ sai | Trừu tượng cồng kềnh, phụ thuộc quá mức | Hai chính sách độc lập bị ép thay đổi cùng nhau |
| Ví dụ | Dùng lại hàm làm tròn số tiền | Cùng áp dụng một quy tắc “đơn đủ điều kiện từ 500.000đ được miễn phí vận chuyển” |

Có thể cùng lúc **chia sẻ cách tính** nhưng **giữ riêng chính sách**. Ngược lại, để nhiều luồng nhất quán theo một chính sách, có khi cần chia sẻ **kết quả đã chốt hoặc một dịch vụ ra quyết định**, chứ không đơn giản chia sẻ một hàm.

## 2. Bốn trường hợp phải phân biệt trước khi refactor

Đánh giá hai chiều: **mã có giống nhau không?** và **ý nghĩa nghiệp vụ có thực sự giống nhau không?**

| Hình thức mã | Quy tắc nghiệp vụ | Cách diễn giải | Hành động nên cân nhắc |
| --- | --- | --- | --- |
| Giống nhau | Cùng một quy tắc | Có thể có bản sao của một nguồn sự thật | Tập trung quy tắc sau khi kiểm chứng phạm vi và thời điểm |
| Khác nhau | Cùng một quy tắc | Một quyết định bị diễn đạt ở nhiều nơi | Chuẩn hóa cách ra quyết định hoặc chia sẻ kết quả |
| Giống nhau | Hai quy tắc độc lập | Chỉ trùng công thức tại thời điểm hiện tại | Giữ riêng chính sách; chỉ tái sử dụng tiện ích kỹ thuật nếu hữu ích |
| Khác nhau | Hai quy tắc độc lập | Có thể là thiết kế hoàn toàn hợp lý | Không gộp chỉ vì muốn giảm số hàm/lớp |

Không thể kết luận chỉ từ sự giống nhau của các dòng lệnh. **Thay đổi tương lai** thường là phép thử rõ nhất: “Nếu một chính sách đổi, chính sách kia có bắt buộc đổi theo không?”

## 3. Mã giống nhau nhưng chính sách độc lập: đừng gộp quá sớm

Một hệ thống thương mại điện tử hiện có hai chương trình:

- **Khuyến mãi bằng mã coupon:** bộ phận marketing quy định mức giảm hiện tại là 10%.
- **Ưu đãi khách hàng thân thiết:** bộ phận chăm sóc khách hàng cũng đang quy định mức giảm 10%.

Hai lớp có thể có mã giống nhau:

```java
final class CouponDiscountPolicy {
    long discountVnd(long eligibleAmountVnd) {
        return eligibleAmountVnd / 10; // Giảm 10%, làm tròn xuống đơn vị VND.
    }
}

final class LoyaltyDiscountPolicy {
    long discountVnd(long eligibleAmountVnd) {
        return eligibleAmountVnd / 10; // Hiện tại cũng giảm 10%.
    }
}
```

Nhìn bề mặt, công cụ phát hiện mã trùng có thể cảnh báo **Duplicate Code**. Tuy nhiên, hãy hỏi:

- Ai phê duyệt thay đổi của mỗi chương trình?
- Coupon có thể đổi thành 15% mà ưu đãi thân thiết vẫn giữ 10% không?
- Hai chính sách có khác nhau về điều kiện áp dụng, giới hạn số tiền, thời hạn, cách làm tròn hoặc khả năng cộng dồn không?
- Một thay đổi ở coupon có cần chạy lại toàn bộ test của ưu đãi thân thiết không?

Nếu **chính sách có thể tiến hóa độc lập**, ép cả hai dùng một “chính sách giảm giá chung” sẽ tạo **phụ thuộc nghiệp vụ giả**.

### Ví dụ trừu tượng hóa sai

```java
final class CommonDiscountPolicy {
    static long discountVnd(long eligibleAmountVnd) {
        return eligibleAmountVnd / 10;
    }
}

// Coupon và Loyalty cùng gọi CommonDiscountPolicy.discountVnd(...).
```

Hôm nay đoạn mã có vẻ gọn hơn. Ngày mai marketing nâng coupon lên 15% trong khi chương trình thân thiết vẫn 10%. Nếu sửa `CommonDiscountPolicy`, cả hai chương trình sẽ đổi ngoài ý muốn. Nếu thêm nhiều tham số kiểu `programType` và nhiều nhánh `if`, lớp “chung” có thể tiếp tục phình to thành **Long Method** hoặc **Large Class**.

**Hướng hợp lý:** mỗi chính sách tự sở hữu tỷ lệ, điều kiện hợp lệ và lý do thay đổi. Nếu thật sự có một phép toán kỹ thuật dùng chung (chẳng hạn làm tròn tiền theo một quy ước đã được thống nhất), có thể trích riêng **cơ chế tính toán** mà không gộp **quyết định về tỷ lệ**.

Ví dụ minh họa:

```java
final class PercentageMath {
    // Ví dụ: phần trăm nguyên, số tiền không âm, làm tròn xuống đơn vị VND.
    static long percentOf(long amountVnd, long percent) {
        if (amountVnd < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid percentage input");
        }
        return Math.multiplyExact(amountVnd, percent) / 100;
    }
}

final class CouponPolicy {
    long discountVnd(long amountVnd) {
        return PercentageMath.percentOf(amountVnd, 10);
    }
}

final class LoyaltyPolicy {
    long discountVnd(long amountVnd) {
        return PercentageMath.percentOf(amountVnd, 10);
    }
}
```

Ở đây, `PercentageMath` chỉ chia sẻ **phép toán và quy tắc làm tròn được giả định chung**; `CouponPolicy` và `LoyaltyPolicy` vẫn tự quyết định phần trăm của mình. Nếu cách làm tròn khác nhau giữa hai chương trình, ngay cả phép toán ấy cũng cần được xem lại trước khi dùng chung.

> **Bài học:** Trùng mã là tín hiệu để điều tra. Nếu *lý do thay đổi* khác nhau, việc giữ hai phần mã tách biệt có thể là quyết định thiết kế tốt hơn.

## 4. Mã khác nhau nhưng cùng quy tắc: nguy cơ nhân bản kiến thức

Xét một cửa hàng có chính sách:

> Đơn hàng có tổng giá trị đủ điều kiện **từ 500.000đ trở lên** được miễn phí vận chuyển; các đơn hợp lệ còn lại chịu phí cố định **30.000đ**.

Giả sử hai nơi cài đặt quy tắc với cấu trúc khác nhau:

```java
// Trong CheckoutCalculator:
long fee = eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;

// Trong phần tạo email xác nhận:
long fee = shippingConfig.standardFeeVnd();
if (eligibleSubtotalVnd >= shippingConfig.freeThresholdVnd()) {
    fee = 0L;
}
```

Công cụ phát hiện clone theo cú pháp có thể **không xem đây là cùng một đoạn mã**. Tuy vậy, nếu email và checkout phải dùng cùng quy tắc cho cùng một lần đặt hàng, hệ thống đang có **hai nơi diễn đạt một quyết định**.

Khi ngưỡng miễn phí đổi thành 700.000đ, người phát triển có nguy cơ chỉ cập nhật một nơi. Đây là điểm giao giữa:

- **Duplicate Code** ở mức *kiến thức nghiệp vụ*, dù cú pháp có thể khác.
- **Shotgun Surgery** nếu mỗi thay đổi một chính sách buộc phải sửa nhiều lớp và nơi khác nhau.
- **Feature Envy** nếu một lớp giao diện phải tự truy cập nhiều dữ liệu nội bộ của đơn hàng để tính quyết định thuộc trách nhiệm domain.
- **Long Method** hoặc **Large Class** nếu logic chính sách bị nhét chung vào một hàm/lớp điều phối nhiều nghiệp vụ.

Cách nhận diện đúng không dừng ở việc tìm chuỗi `500_000`. Cần xem **ý nghĩa của tổng tiền**, **điều kiện đủ tiêu chuẩn**, **chính sách có hiệu lực tại thời điểm nào**, và **nơi nào được phép đưa ra quyết định**.

### Một nơi sở hữu việc tính phí

Có thể tách chính sách thành thành phần chuyên trách:

```java
final class ShippingPolicy {
    private final long freeFromVnd;
    private final long standardFeeVnd;

    ShippingPolicy(long freeFromVnd, long standardFeeVnd) {
        if (freeFromVnd < 0 || standardFeeVnd < 0) {
            throw new IllegalArgumentException("Policy values must be non-negative");
        }
        this.freeFromVnd = freeFromVnd;
        this.standardFeeVnd = standardFeeVnd;
    }

    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        return eligibleSubtotalVnd >= freeFromVnd ? 0L : standardFeeVnd;
    }
}
```

Thành phần trên nhận **dữ liệu đầu vào đã được xác định ý nghĩa** (`eligibleSubtotalVnd`), có một nhiệm vụ rõ ràng: tính phí theo chính sách đã truyền vào.

Sử dụng trong luồng báo giá:

```java
ShippingPolicy policy = new ShippingPolicy(500_000L, 30_000L);
long shippingFeeVnd = policy.feeVnd(600_000L);
// shippingFeeVnd == 0L
```

Khi chủ sở hữu nghiệp vụ đổi chính sách, nơi cấu hình/khởi tạo có thể thay đổi giá trị có hiệu lực. Những nơi khác lấy kết quả từ **nguồn chịu trách nhiệm** thay vì tự tái hiện điều kiện.

**Lưu ý:** việc dùng chung cùng một lớp không tự đảm bảo đúng nếu mỗi luồng lại khởi tạo với cấu hình khác nhau. Cần biết **ai quản lý phiên bản cấu hình** và cách các luồng thống nhất thời điểm hiệu lực.

## 5. Chia sẻ quy tắc không có nghĩa luôn tính lại

Quy tắc doanh nghiệp thường **thay đổi theo thời gian**, trong khi những giao dịch cũ cần giữ nguyên số tiền đã xác nhận.

Giả sử:

- Ngày 01/06, ngưỡng miễn phí là 500.000đ.
- Một khách đặt đơn 600.000đ; phí vận chuyển đã chốt là 0đ.
- Ngày 01/07, chính sách mới nâng ngưỡng lên 700.000đ.
- Ngày 03/07, khách tải lại hóa đơn của đơn đặt ngày 01/06.

**Hóa đơn lịch sử không nên tự nhiên xuất hiện phí 30.000đ** chỉ vì tính lại bằng chính sách hiện tại, trừ khi hợp đồng hoặc quy định nghiệp vụ thật sự yêu cầu tính lại.

Vì vậy, một luồng thiết kế phù hợp có thể là:

```mermaid
flowchart TD
    A["Đơn hàng mới"] --> B["Chính sách vận chuyển đang có hiệu lực"]
    B --> C["Tính và chốt phí"]
    C --> D["Lưu snapshot số tiền / phiên bản chính sách"]
    D --> E["Hóa đơn"]
    D --> F["Email xác nhận"]
    D --> G["Báo cáo giao dịch lịch sử"]
```

**Một nguồn sự thật** có thể gồm hai khía cạnh:

1. **Nguồn quyết định chính sách cho giao dịch mới:** thành phần/đơn vị sở hữu quy tắc hiện hành.
2. **Nguồn sự thật của giao dịch đã chốt:** số tiền hoặc snapshot đã lưu tại thời điểm giao dịch, kèm phiên bản/chứng cứ chính sách nếu nghiệp vụ cần truy vết.

Đây là khác biệt giữa **chia sẻ hàm tính** và **chia sẻ quyết định đã được đưa ra**. Nếu chỉ trích một hàm rồi để mọi nơi gọi lại khi hiển thị lịch sử, ta vẫn có thể tạo bug nghiệp vụ dù đã “xóa mã trùng”.

### Quyết định về thời gian cần được nói rõ

Với mỗi quy tắc, xác nhận:

- Quy tắc có hiệu lực khi **báo giá, tạo đơn, xác nhận thanh toán hay xuất hóa đơn**?
- Có cần lưu **phiên bản chính sách**, phí đã chốt, căn cứ tính và cách làm tròn không?
- Khi đổi chính sách, giao dịch đang xử lý giữa chừng dùng phiên bản cũ hay mới?
- Có trường hợp hoàn tiền, hủy đơn hoặc điều chỉnh hóa đơn cần tính lại không?

Nếu chưa rõ các câu hỏi đó, việc “gom về một service dùng chung” có thể che giấu lỗi về tính nhất quán thời gian.

## 6. Năm câu hỏi kiểm chứng liệu hai nơi có cùng quy tắc

Hãy phỏng vấn người sở hữu nghiệp vụ và kiểm tra tài liệu, code, test hoặc lịch sử thay đổi bằng một ma trận.

| Câu hỏi | Nếu câu trả lời là “có” | Nếu câu trả lời là “không” |
| --- | --- | --- |
| **1. Cùng ý nghĩa?** Hai nơi có đưa ra cùng quyết định trên cùng khái niệm đầu vào? | Có cơ sở để so sánh kết quả | Dừng việc gộp quy tắc; xác định khác biệt |
| **2. Cùng chủ sở hữu?** Có một người/nhóm chịu trách nhiệm quy định cả hai? | Dễ xác định nguồn chính thức | Có thể là hai chính sách độc lập |
| **3. Cùng lý do thay đổi?** Khi yêu cầu thay đổi, cả hai bắt buộc thay đổi theo? | Dấu hiệu mạnh nên tập trung kiến thức | Tránh ràng buộc vòng đời của hai chính sách |
| **4. Cùng phạm vi và ngoại lệ?** Điều kiện đầu vào, áp dụng, làm tròn, vùng, kênh có tương thích? | Có thể dùng cùng chính sách với đầu vào được định nghĩa rõ | Phải mô hình hóa sự khác biệt hoặc giữ riêng |
| **5. Cùng thời điểm hiệu lực?** Cả hai cần dùng chính sách của cùng thời điểm/phiên bản? | Có thể dùng chung kết quả hoặc nguồn quyết định | Cần snapshot, phiên bản hoặc hành vi lịch sử riêng |

Không có tiêu chí riêng lẻ nào là “lá phiếu tự động”. Ví dụ, **cùng chủ sở hữu** không đủ nếu hai chương trình có hợp đồng và thời điểm hiệu lực khác nhau. Ngược lại, có khi nhiều kênh thuộc các nhóm phát triển khác nhau nhưng vẫn phải tuân theo một quy tắc do bộ phận nghiệp vụ chung ban hành.

### Câu hỏi phản chứng quan trọng

Hãy thử đặt một yêu cầu giả định rất cụ thể:

> “Nếu quy tắc A thay đổi vào tuần sau, quy tắc B *có bắt buộc* thay đổi không? Có tình huống hợp lệ nào khiến A và B có kết quả khác nhau không?”

Nếu **được phép khác nhau**, trừu tượng chung cần được xem xét lại. Nếu **không được phép khác nhau** với cùng đầu vào và thời điểm, việc có nhiều bản tính độc lập là rủi ro nhất quán.

## 7. Thu thập bằng chứng trước khi quyết định

Khi nghi ngờ mã có smell, hãy xây dựng giả thuyết như:

> “Checkout và email đang tự tính cùng chính sách phí. Nếu ngưỡng đổi, có thể phải sửa nhiều nơi và có nguy cơ hiển thị lệch. Tôi sẽ đối chiếu caller, test biên và các lần đổi chính sách gần đây.”

### 7.1. Quan sát mã và luồng gọi

Tìm các phép tính, hằng số, cấu hình và tên hàm liên quan. Đọc cả **caller** và những nơi dùng **kết quả**. Cần quan sát:

- Có bao nhiêu nơi **ra quyết định**, không chỉ bao nhiêu nơi gọi một API?
- Các nơi có xử lý cùng nghĩa của biến `total` hoặc `eligibleSubtotal` không?
- Luồng nào tính lại, luồng nào lấy dữ liệu đã chốt?
- Quy tắc nằm trong domain hay trong lớp trình bày/gửi email?
- Việc tập trung quy tắc có làm phụ thuộc tầng thấp vào tầng cao không?

Một công cụ clone detection có thể phát hiện các đoạn mã giống nhau. Nhưng số đoạn trùng chỉ **gợi ý vị trí cần đọc**, không chứng minh chúng thuộc cùng chính sách.

### 7.2. Viết và đọc test theo hợp đồng nghiệp vụ

Với chính sách phí vận chuyển ví dụ ở trên, cần test ngưỡng và tính ổn định của các luồng dùng kết quả:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    private final ShippingPolicy policy =
        new ShippingPolicy(500_000L, 30_000L);

    @Test
    void chargesFeeBelowThreshold() {
        assertEquals(30_000L, policy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0L, policy.feeVnd(500_000L));
    }

    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0L, policy.feeVnd(500_001L));
    }

    @Test
    void changingThresholdChangesOnlyNewQuotes() {
        ShippingPolicy newPolicy = new ShippingPolicy(700_000L, 30_000L);
        assertEquals(30_000L, newPolicy.feeVnd(600_000L));
        // Phí của đơn đã chốt phải kiểm chứng riêng qua dữ liệu/snapshot lưu.
    }
}
```

Đây là ví dụ JUnit 5; việc dùng số nguyên VND và làm tròn được giả định đơn giản hóa. Trong hệ thống thực tế, test phải đối chiếu định nghĩa tổng tiền đủ điều kiện, giảm giá, địa bàn, loại dịch vụ, thời điểm chốt và hợp đồng dữ liệu.

**Test chỉ chứng minh điều đã được assert.** Hai nơi cùng trả về 0đ không đủ chứng minh cả hai đúng nghiệp vụ; chúng có thể cùng sai nếu đặc tả đúng là 30.000đ. Ngoài unit test cho chính sách, cần có integration test bảo vệ rằng hóa đơn/email đọc cùng **phí đã chốt** của giao dịch.

Với hai chương trình giảm giá **độc lập**, test cũng cần thể hiện khả năng tiến hóa độc lập: mức coupon đổi không bắt buộc làm mức loyalty đổi. Đó là một phần của hợp đồng thiết kế.

### 7.3. Kiểm tra lịch sử thay đổi

Bằng chứng đáng tin là các lần cùng một **yêu cầu nghiệp vụ** buộc nhóm sửa nhiều bản cài đặt và đôi khi bỏ sót một nơi. Ví dụ, tìm các commit đổi ngưỡng phí vận chuyển rồi đối chiếu:

- File nào thay **công thức**, file nào chỉ thay **test, API, giao diện hoặc dữ liệu**?
- Hai chính sách từng có thay đổi **độc lập** không?
- Có PR sửa lỗi vì checkout và hóa đơn dùng cấu hình khác nhau không?
- Những lần một file thay đổi có buộc file khác thay đổi **do cùng quyết định** không?

Các cặp file thường cùng xuất hiện trong commit (**co-change**) không tự chứng minh Shotgun Surgery. Thay schema/API và test đi kèm là bình thường. Hãy xem **lý do cùng thay đổi**, không chỉ đếm số file.

### 7.4. Dùng chỉ số với giới hạn rõ ràng

| Bằng chứng/chỉ số | Có ích cho điều gì? | Giới hạn |
| --- | --- | --- |
| Số đoạn trùng, tỷ lệ lặp | Tìm nơi có thể đang chia sẻ thuật toán hoặc quy tắc | Trùng cú pháp chưa chắc trùng ý nghĩa |
| Số nơi tính một chính sách | Ước lượng nguy cơ lệch quyết định | Phải xác nhận thật sự cùng quy tắc |
| Co-change qua commit/PR | Xem thay đổi có hay lan qua nhiều nơi | Nhiều tầng cần cùng cập nhật vẫn có thể hợp lý |
| Số lần bug do cấu hình/chính sách lệch | Đánh giá tác động thực tế | Thiếu bug được ghi nhận không chứng minh không có rủi ro |
| LOC, độ phức tạp, coupling | Tìm Long Method/Large Class hoặc quan hệ phụ thuộc khó kiểm soát | Không có ngưỡng phổ quát; cần đọc trách nhiệm |
| Test coverage | Nhìn sơ bộ mức code được thực thi | Không chứng minh assertion đúng hoặc quy tắc đúng |

Không nên đưa ra quy tắc kiểu “hai lần trùng là phải trích hàm” hay “một thay đổi chạm năm file là Shotgun Surgery”. Hãy sử dụng chỉ số để **đặt câu hỏi**, rồi xác minh bằng code, test và bối cảnh.

## 8. Chọn cách refactoring theo nguyên nhân

| Kết quả điều tra | Hướng thiết kế phù hợp | Điều cần tránh |
| --- | --- | --- |
| Một **thuật toán kỹ thuật** thực sự dùng chung | Extract Method, module tiện ích hoặc thư viện nhỏ với hợp đồng rõ | Đặt cả quyết định nghiệp vụ vào helper khó kiểm soát |
| Một **quy tắc nghiệp vụ** đang được tính ở nhiều nơi | Extract Class/Move Method vào policy/domain service có chủ sở hữu; các nơi dùng chung nguồn quyết định | Để mỗi caller khởi tạo policy bằng cấu hình tùy ý |
| Nhiều kênh cần **kết quả của cùng giao dịch** | Tính/chốt một lần; lưu và truyền snapshot hoặc giá trị đã xác nhận | Tính lại theo chính sách mới khi xem giao dịch cũ |
| Hai **chính sách độc lập** có công thức giống nhau | Giữ hai policy riêng; nếu cần, chỉ dùng lại phép toán thuần kỹ thuật | Tạo `CommonBusinessPolicy` buộc hai chính sách đổi theo nhau |
| Một lớp “dùng chung” có vô số tham số, cờ và nhánh | Xem lại ranh giới trách nhiệm; tách policy hoặc strategy theo quy tắc thật | Giữ một “god class” chỉ để đạt mục tiêu ít code trùng |
| Một rule thuộc nhiều dịch vụ/ứng dụng triển khai riêng | Xác định chủ sở hữu, hợp đồng/phiên bản và cách phân phối quyết định | Cho rằng shared library luôn đủ để đồng bộ lúc chạy |

**Extract Method** cải thiện cấu trúc một đoạn mã, nhưng **không tự giải quyết** vấn đề nhiều nơi sở hữu cùng quyết định. Ngược lại, **Move Method/Extract Class** chỉ đúng khi lớp nhận mới thật sự là nơi phù hợp chịu trách nhiệm. Phân tích **Feature Envy** rất hữu ích trong quyết định này.

### Chia sẻ giữa các ứng dụng hoặc dịch vụ

Nếu checkout, billing và notification là các dịch vụ triển khai độc lập, “một nguồn quy tắc” không đồng nghĩa bắt buộc mọi dịch vụ cùng liên kết một thư viện. Có nhiều mô hình:

- **Gọi dịch vụ chính sách** khi cần quyết định mới, có định nghĩa rõ thời điểm áp dụng và xử lý lỗi.
- **Nhận kết quả nghiệp vụ đã chốt qua event/API**, rồi lưu để dùng trong hóa đơn, email, báo cáo.
- **Phân phối bản chính sách có phiên bản** khi cần tính tại nhiều điểm, kèm cách đồng bộ và kiểm tra tương thích.

Lựa chọn phụ thuộc độ trễ, khả năng hoạt động khi mất kết nối, yêu cầu truy vết và tính nhất quán. Dù chọn cách nào, phải biết **ai được phép đổi chính sách** và **các nơi dùng quyết định theo phiên bản nào**.

## 9. Quy trình thực hành an toàn

Khi nghi ngờ một đoạn mã trùng đang làm giảm khả năng bảo trì:

1. **Đặt tên quyết định nghiệp vụ.** Ví dụ: “phí vận chuyển cho đơn mới”, “mức giảm coupon”, thay vì “đoạn `if` giống nhau”.
2. **Xác nhận chủ sở hữu, lý do thay đổi và thời điểm hiệu lực.** Phân biệt quy tắc độc lập với nhiều bản thể hiện của một quy tắc.
3. **Liệt kê các nơi tạo và tiêu thụ kết quả.** Đọc caller, dữ liệu, cấu hình và xem có bản sao không.
4. **Tạo bằng chứng kiểm thử.** Xác nhận hợp đồng, viết test biên, test các trường hợp khác biệt và giao dịch lịch sử nếu liên quan.
5. **Đối chiếu các thay đổi thực tế.** Xem commit/PR để biết các bản sao thường cùng phải sửa hay thay đổi độc lập.
6. **Chọn ranh giới refactoring tối thiểu.** Có thể trích tiện ích kỹ thuật, tạo policy riêng, chuyển phương thức hoặc lưu một kết quả đã chốt.
7. **Thay đổi từng bước và chạy test.** Giữ hành vi theo đặc tả trong giai đoạn refactor; khi đổi quy tắc nghiệp vụ, kiểm chứng thay đổi hành vi riêng.
8. **Đánh giá kết quả.** Với một yêu cầu chính sách mới, còn bao nhiêu nơi phải tự sửa cùng quyết định? Hai chính sách độc lập có còn được phép thay đổi độc lập?

Một ghi chú quyết định ngắn sẽ hữu ích cho người bảo trì sau này:

```text
Quy tắc: Miễn phí vận chuyển cho đơn đủ điều kiện.
Chủ sở hữu: Bộ phận vận hành/chính sách vận chuyển.
Thời điểm áp dụng: Khi chốt tổng tiền đơn hàng.
Nguồn tính: ShippingPolicy và cấu hình có phiên bản.
Dữ liệu lịch sử: Lưu phí đã chốt trên đơn hàng.
Nơi dùng: Checkout lấy quyết định; hóa đơn/email đọc dữ liệu đã chốt.
Test: Dưới/đúng/trên ngưỡng; thay chính sách không đổi đơn cũ.
Quyết định: Tập trung quy tắc; không tính lại trong email.
```

Những trường trên là **mẫu minh họa**, cần thay bằng dữ liệu thực tế đã xác minh của hệ thống.

## 10. Các ngộ nhận cần tránh

1. **“DRY nghĩa là không được có hai dòng giống nhau.”** Có thể giữ trùng vài dòng khi hai trách nhiệm độc lập, hoặc khi trừu tượng hóa sẽ làm mã khó hiểu hơn.
2. **“Dùng chung một hàm là có một nguồn sự thật.”** Nếu các caller truyền ngưỡng khác nhau hoặc tính lại tại thời điểm khác nhau, kết quả vẫn có thể không nhất quán.
3. **“Hai chính sách cùng ra 10% thì phải gộp.”** Chúng chỉ nên gộp nếu thực sự chịu cùng một quyết định nghiệp vụ và vòng đời thay đổi.
4. **“Code clone detection không báo thì không trùng kiến thức.”** Cùng một quy tắc có thể được biểu diễn bằng câu điều kiện, cấu hình, biểu thức SQL hoặc service call khác nhau.
5. **“Càng nhiều shared abstraction, hệ thống càng dễ bảo trì.”** Một tiện ích chung quá lớn có thể tăng coupling, cờ điều khiển và số lý do phải sửa.
6. **“Tạo policy dùng chung thì mọi màn hình cứ gọi lại.”** Giao dịch cũ thường cần kết quả đã chốt, không phải quyết định mới theo cấu hình hiện tại.
7. **“Test xanh là đủ để khẳng định hai luồng cùng đúng.”** Test có thể thiếu trường hợp biên hoặc chỉ kiểm tra các luồng đồng ý với nhau; cần đối chiếu yêu cầu nghiệp vụ.
8. **“Chạm nhiều file là có smell.”** Cập nhật API, schema, UI và test ở các tầng khác nhau có thể hợp lý; cần kiểm tra nơi nào tự sao chép cùng một quyết định.

## 11. Bài tập áp dụng

Một nền tảng có ba nơi liên quan tới tỷ lệ 5%:

- `CouponPromotion`: ưu đãi giảm 5% cho một chiến dịch marketing.
- `LoyaltyReward`: mức thưởng 5% cho khách hàng thân thiết.
- `RefundCalculator`: phí xử lý hoàn tiền 5% theo hợp đồng đối tác.

Hôm nay cả ba đều tính `amount * 5 / 100`.

**Hãy trả lời:**

1. Chỉ dựa vào công thức, có đủ bằng chứng để tạo một `CommonFivePercentPolicy` không? Vì sao?
2. Nếu marketing đổi coupon thành 7% vào ngày mai, hai quy tắc còn lại có buộc đổi theo không?
3. Có nên dùng chung một hàm **tính phần trăm và làm tròn** không? Bạn cần kiểm tra điều kiện nào trước?
4. Nếu `RefundCalculator` cần cách làm tròn khác, bạn sẽ tổ chức code thế nào để tránh phụ thuộc giả?
5. Nếu một người đề xuất gộp hết ba lớp để “loại Duplicate Code”, bạn sẽ yêu cầu bằng chứng nào từ ngữ cảnh, test và lịch sử commit?

**Gợi ý:** có thể dùng chung một phép toán nhỏ nếu các quy ước số học thực sự thống nhất, nhưng vẫn giữ **ba chính sách và ba nguồn thay đổi riêng**. Khi một quy tắc nghiệp vụ thực sự được nhiều nơi sử dụng, hãy tập trung **quyết định đó** và bảo vệ cách kết quả được tiêu thụ theo thời điểm.

## Ghi nhớ

**Tái sử dụng mã là quyết định về cách thực hiện; chia sẻ quy tắc nghiệp vụ là quyết định về quyền sở hữu kiến thức và tính nhất quán khi thay đổi.** Khi gặp Duplicate Code hoặc Shotgun Surgery, đừng chỉ nhìn độ giống nhau của cú pháp. Hãy hỏi **cùng ý nghĩa không, cùng người quyết định không, cùng lý do thay đổi không, cùng điều kiện và thời điểm hiệu lực không**. Dùng ngữ cảnh, test và lịch sử thay đổi để kiểm chứng rồi mới chọn kỹ thuật refactoring phù hợp.
