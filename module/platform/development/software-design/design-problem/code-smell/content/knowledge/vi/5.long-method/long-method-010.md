# Lựa chọn điểm dừng khi hàm đã dễ đọc và dễ thay đổi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao xử lý **Long Function / Long Method** không đồng nghĩa với làm mọi hàm ngắn nhất có thể.
- Xác định một hàm đã **đủ dễ đọc, có trách nhiệm rõ ràng, dễ kiểm thử và dễ thay đổi** để dừng refactoring.
- Nhận biết chi phí của việc tách hàm quá mức: gián tiếp hóa luồng xử lý, chuyển biến qua nhiều lớp, trừu tượng hóa sai và tăng phụ thuộc.
- Kiểm chứng điểm dừng bằng **ngữ cảnh nghiệp vụ, test, lịch sử thay đổi và chỉ số** mà không áp dụng ngưỡng số dòng máy móc.
- Viết kết luận kỹ thuật có thể kiểm tra lại: **dừng, tiếp tục cải thiện hay theo dõi**, cùng lý do và rủi ro còn lại.

## 1. Điểm dừng là một quyết định thiết kế

Một phương thức dài có thể đáng điều tra nếu người đọc khó tìm ý định, phải giữ quá nhiều trạng thái trong đầu, hoặc mỗi yêu cầu nhỏ làm thay đổi nhiều khối trách nhiệm khác nhau. Khi bắt đầu refactor, người phát triển thường dùng **Extract Method** để tách các bước, **Move Method** để đưa hành vi về nơi sở hữu phù hợp, hoặc **Extract Class** khi một lớp tích tụ nhiều lý do thay đổi.

Tuy nhiên, có một câu hỏi ít được chú ý:

> **Khi nào nên dừng, dù hàm vẫn chưa phải hàm ngắn nhất?**

Câu trả lời là: **dừng khi vấn đề bảo trì quan trọng đã được giải quyết ở mức chấp nhận được, hành vi được bảo vệ, và việc chia nhỏ thêm không mang lại lợi ích rõ ràng so với chi phí.**

Độ dài là *tín hiệu ban đầu*; **khả năng hiểu và thay đổi an toàn** mới là mục tiêu. Một hàm 40 dòng với một thuật toán nhất quán có thể tốt hơn một mạng lưới 12 phương thức, mỗi phương thức 3 dòng nhưng khiến người đọc phải nhảy qua nhiều file.

### Refactoring “đủ” không có nghĩa là hoàn hảo

Trong thực tế luôn có đánh đổi:

- Việc đặt tên và tách một khối nghiệp vụ có thể làm **ý định dễ nhận ra**.
- Việc tách một biểu thức đơn giản thành ba lớp có thể làm **ý định khó nhìn thấy**.
- Việc cô lập tính toán khỏi tác dụng phụ có thể làm **test dễ viết**.
- Việc tạo quá nhiều abstraction có thể khiến **một thay đổi nhỏ phải sửa nhiều nơi**.
- Việc đổi cấu trúc lớn hơn cần test và review nhiều hơn; lợi ích bổ sung phải xứng với rủi ro.

Không cần xóa hết cảnh báo phân tích tĩnh để coi một lần cải thiện là thành công.

## 2. Xác định “đủ tốt” theo trách nhiệm thay vì số dòng

Có thể sử dụng bốn tiêu chí kiểm tra điểm dừng. Chúng là **câu hỏi chẩn đoán**, không phải điều kiện đếm cứng.

| Tiêu chí | Dấu hiệu có thể dừng | Dấu hiệu cần điều tra tiếp |
| --- | --- | --- |
| **Ý định rõ ràng** | Người đọc xác định được mục đích hàm và các bước chính mà không phải giải mã nhiều chi tiết không liên quan | Tên hàm quá chung; các khối trộn cấp nghiệp vụ với chi tiết SQL/HTTP/định dạng; trạng thái bị thay đổi xa nhau |
| **Trách nhiệm gắn kết** | Các bước cùng phục vụ một lý do thay đổi hoặc một thuật toán/quy trình thống nhất | Các chính sách độc lập, tích hợp bên ngoài và trình bày nằm lẫn trong một hàm |
| **Thay đổi có phạm vi rõ** | Sửa một quy tắc có nơi sở hữu xác định; ảnh hưởng và caller dễ tìm | Một yêu cầu nhỏ buộc sửa nhiều phần trong cùng hàm hay nhiều nơi sao chép quy tắc |
| **Hành vi được bảo vệ** | Test có ý nghĩa cho biên quan trọng và tương tác nhạy cảm; refactor không làm sai hợp đồng | Test chỉ kiểm tra happy path; thiếu bảo vệ tác dụng phụ, dữ liệu đã chốt hoặc nhánh lỗi |

Điểm dừng nên dựa thêm vào **ngữ cảnh**: luồng có thường thay đổi không, việc tách thêm có đáng chi phí không, và phần mã hiện tại có gây lỗi hoặc làm chậm nhóm hay không.

**Một trách nhiệm** không có nghĩa là một lời gọi. Hàm điều phối quy trình thanh toán có thể gọi kiểm tra đầu vào, tính giá, thu tiền, ghi đơn và gửi thông báo. Nếu nó **chỉ điều phối** các trách nhiệm đã được đóng gói đúng chỗ, luồng có thể rất dễ đọc dù có nhiều bước.

## 3. Ví dụ: từ hàm ôm nhiều việc đến một điểm dừng hợp lý

Giả sử hệ thống bán hàng cần tính tổng tiền hàng, giảm giá, phí vận chuyển và sau đó thu tiền. Bối cảnh minh họa:

- Dữ liệu hàng hóa đã được xác thực ở đầu luồng; mỗi mặt hàng có số lượng dương, đơn giá VND không âm.
- Nếu có khuyến mãi đơn giản, giảm 10% tổng tiền hàng, làm tròn xuống đơn vị VND.
- Miễn phí vận chuyển nếu **tổng sau giảm giá từ 500.000đ trở lên**; còn lại 30.000đ.
- Các giá trị minh họa dùng kiểu `long`, có kiểm soát tràn số trong tính toán quan trọng.

Đây là **giả định để học**, không phải chính sách mặc định cho mọi dự án. Quy tắc thật phải được xác nhận với bên nghiệp vụ.

### 3.1. Trước khi cải thiện: nhiều trách nhiệm nằm trong một phương thức

Đoạn Java sau rút gọn các phụ thuộc để tập trung vào cấu trúc:

```java
Receipt checkout(OrderDraft draft) {
    if (draft.items().isEmpty()) {
        throw new IllegalArgumentException("Empty order");
    }

    long subtotalVnd = 0L;
    for (OrderItem item : draft.items()) {
        if (item.quantity() <= 0 || item.unitPriceVnd() < 0) {
            throw new IllegalArgumentException("Invalid item");
        }
        subtotalVnd = Math.addExact(
            subtotalVnd,
            Math.multiplyExact(item.unitPriceVnd(), item.quantity())
        );
    }

    long discountVnd = draft.hasPromotion()
        ? subtotalVnd / 10
        : 0L;
    long eligibleVnd = subtotalVnd - discountVnd;
    long shippingVnd = eligibleVnd >= 500_000L ? 0L : 30_000L;
    long payableVnd = Math.addExact(eligibleVnd, shippingVnd);

    PaymentResult payment =
        gateway.charge(draft.paymentToken(), payableVnd);
    if (!payment.approved()) {
        throw new PaymentDeclinedException();
    }

    StoredOrder saved = orders.save(draft, payableVnd, payment.id());
    notifications.sendConfirmation(saved);
    return new Receipt(saved.id(), payableVnd);
}
```

Những phần có thể thay đổi độc lập gồm **xác thực mặt hàng**, **chính sách giá**, **giao tiếp thanh toán**, **lưu giao dịch** và **gửi thông báo**. Không cần đo LOC để thấy rằng test quy tắc phí vận chuyển sẽ phải đi qua các phụ thuộc ngoài nghiệp vụ định giá.

Điều đáng sửa là **ranh giới trách nhiệm**, chứ không phải số ký tự trong `checkout()`.

### 3.2. Sau khi cải thiện: giữ hàm điều phối đọc được

Một tổ chức hợp lý có thể là:

```java
Receipt checkout(OrderDraft draft) {
    ValidatedOrder order = validator.validate(draft);
    Quote quote = pricing.quote(order, draft.hasPromotion());

    PaymentResult payment =
        gateway.charge(draft.paymentToken(), quote.payableVnd());
    if (!payment.approved()) {
        throw new PaymentDeclinedException();
    }

    StoredOrder saved = orders.save(order, quote, payment.id());
    notifications.sendConfirmation(saved);
    return new Receipt(saved.id(), quote.payableVnd());
}
```

Hàm này vẫn chứa đầy đủ các bước chính, nhưng mỗi lời gọi diễn đạt một mục đích rõ. Ta có thể đọc từ trên xuống: **xác thực → báo giá → thu tiền → lưu đơn → xác nhận → trả kết quả**.

Đây là **minh họa cấu trúc đích**, không phải bản vá có thể áp dụng nguyên xi mà bảo đảm giữ nguyên hành vi. Khi triển khai thật, phải kiểm tra thứ tự kiểm tra đầu vào, kết quả thanh toán, ngoại lệ, transaction, lỗi gửi thông báo và dữ liệu được chốt.

Nếu test cho thấy các hợp đồng ấy được giữ nguyên, **có thể dừng tại đây**. Tách thêm một phương thức `saveOrderAndNotify()` chỉ bao hai lời gọi có thể hữu ích nếu cụm bước có **ý nghĩa và lý do thay đổi riêng**, nhưng việc tạo nó chỉ để giảm thêm vài dòng thường chưa đủ lý do.

### 3.3. Chưa cần chia nhỏ mọi phép tính

Phần `pricing.quote()` cũng có thể khá dài mà vẫn có tính gắn kết, ví dụ:

```java
Quote quote(ValidatedOrder order, boolean hasPromotion) {
    long subtotalVnd = 0L;
    for (OrderItem item : order.items()) {
        long lineVnd = Math.multiplyExact(
            item.unitPriceVnd(), item.quantity()
        );
        subtotalVnd = Math.addExact(subtotalVnd, lineVnd);
    }

    long discountVnd = hasPromotion ? subtotalVnd / 10 : 0L;
    long eligibleVnd = subtotalVnd - discountVnd;
    long shippingVnd =
        eligibleVnd >= 500_000L ? 0L : 30_000L;
    long payableVnd = Math.addExact(eligibleVnd, shippingVnd);

    return new Quote(
        subtotalVnd, discountVnd, shippingVnd, payableVnd
    );
}
```

Tất cả các bước đang phục vụ một kết quả: **bảng phân rã giá của đơn hàng**. Các biến có nghĩa rõ, thứ tự phép tính có thể theo dõi và phương thức có đầu vào/đầu ra đủ để test riêng.

Có cần tiếp tục trích `calculateDiscount()` và `calculateShipping()` không? **Tùy ngữ cảnh.** Nếu giảm giá và phí vận chuyển có chủ sở hữu, phiên bản, điều kiện và nhịp thay đổi khác nhau, việc đưa chúng vào các **policy riêng** có thể giải quyết một vấn đề thật. Nếu đây là một bài toán đơn giản, ổn định và cùng một chính sách minh họa, tách mọi biểu thức một dòng có thể chỉ tạo thêm điểm phải đọc.

Điểm dừng được xác định bằng **lý do thay đổi và chi phí hiểu mã**, không bằng yêu cầu rằng mỗi hàm phải dưới một con số dòng nào đó.

## 4. Khi tách tiếp làm mã khó hiểu hơn

Tưởng tượng một người tiếp tục chia hàm báo giá thành chuỗi phương thức như sau:

```java
Quote quote(ValidatedOrder order, boolean hasPromotion) {
    long a = stepOne(order);
    long b = stepTwo(a, hasPromotion);
    long c = stepThree(a, b);
    long d = stepFour(c);
    long e = stepFive(c, d);
    return stepSix(a, b, d, e);
}
```

Tên `stepOne`...`stepSix` không nói lên nghiệp vụ, khiến người đọc phải mở từng hàm mới biết phép tính nào diễn ra. Việc tách thành nhiều phương thức **không tự động cải thiện thiết kế**.

Ngay cả tên có vẻ hợp lý cũng chưa đủ nếu các hàm mới:

- Phải nhận nhiều biến trung gian chỉ để chuyển tiếp.
- Có thể bị gọi theo thứ tự sai nhưng không có hợp đồng rõ.
- Ẩn thay đổi trạng thái ở nơi khó tìm.
- Bị đặt xa nhau trong nhiều lớp khiến luồng đơn giản thành nhiều lượt truy cập file.
- Tạo lớp chung với nhiều cờ như `forInvoice`, `forCheckout`, `legacyMode`.
- Chuyển một thuật toán gắn kết thành các mảnh phụ thuộc mạnh vào nhau.

Ví dụ cấu trúc bên dưới cũng có thể bị chia quá mức:

```java
private long getFreeShippingThreshold() {
    return 500_000L;
}

private boolean greaterThanOrEqual(long left, long right) {
    return left >= right;
}

private long zeroFee() {
    return 0L;
}
```

Các phương thức nhỏ trên có thể không làm rõ **quy tắc vận chuyển** hơn một biểu thức có tên biến cụ thể. Chúng còn có thể che khuất điều kiện quan trọng “từ ngưỡng trở lên”. Nếu ngưỡng là cấu hình thật, nên mô hình hóa **chính sách** thay vì thêm nhiều wrapper không có ý nghĩa.

### Tên tốt phải cho thấy ý định và ranh giới

So sánh:

- `extractPartTwo()`: tên không cung cấp thông tin.
- `applyDiscount()`: có ý nghĩa nhưng cần biết đầu vào và loại giảm giá.
- `calculateEligibleSubtotal()`: nói rõ kết quả là tổng **đủ điều kiện** để xét phí.
- `ShippingPolicy.feeFor(eligibleSubtotal)`: thể hiện nơi sở hữu quy tắc nếu chính sách đó độc lập.

Nhưng không nên tự ý thêm lớp `ShippingPolicy` nếu hệ thống chưa có nhu cầu cấu hình, kiểm thử hay biến thể riêng; mỗi abstraction đều phải gánh chi phí duy trì.

## 5. Bộ tiêu chí dừng refactoring Long Method

Một cách thực dụng là dùng **sáu câu hỏi** sau như điểm kiểm tra. Không cần mọi câu đều có đáp án hoàn hảo, nhưng **rủi ro quan trọng phải được hiểu và xử lý**.

### 5.1. Có thể kể lại luồng bằng ngôn ngữ nghiệp vụ?

Người đọc mới có thể nói trong vài câu hàm nhận gì, tạo ra gì, quyết định gì và tác dụng phụ gì mà không phải giải mã các khối điều kiện không liên quan không?

**Có thể dừng khi:** tên hàm và các bước chính tương ứng với từ ngữ của miền nghiệp vụ; luồng thực thi chính dễ theo dõi.

**Chưa nên dừng khi:** người đọc phải mở nhiều helper vô nghĩa chỉ để hiểu một phép tính, hoặc hàm vẫn trộn nhiều tầng trừu tượng.

### 5.2. Các lý do thay đổi đã có nơi sở hữu?

Một thay đổi ngưỡng phí vận chuyển có tìm đến đúng nơi định giá không? Thay cổng thanh toán có đụng chính sách giảm giá không?

**Có thể dừng khi:** mỗi quy tắc quan trọng có một nơi sở hữu rõ; hàm điều phối chỉ thay đổi khi **quy trình** thay đổi.

**Chưa nên dừng khi:** một hàm vẫn chịu trách nhiệm trực tiếp cho nhiều chính sách độc lập, hoặc các quy tắc bị sao chép giữa checkout, hóa đơn và email.

### 5.3. Dữ liệu trung gian đã đủ rõ?

Tên như `subtotalVnd`, `discountVnd`, `eligibleVnd` và `payableVnd` cho biết giá trị nào đang được dùng, theo đơn vị nào và ở bước nào.

**Có thể dừng khi:** biến có vòng đời gọn, không bị tái sử dụng cho nhiều nghĩa, ít trạng thái ẩn.

**Chưa nên dừng khi:** một biến `total` liên tục đổi từ tổng trước giảm thành sau giảm rồi thành tiền đã thu, khiến lỗi dễ lọt qua review.

### 5.4. Test đã bảo vệ hành vi quan trọng?

Refactoring làm rõ cấu trúc nhưng có thể vô tình đổi thứ tự tương tác, ngoại lệ, giá trị tiền, cách làm tròn hoặc các tác dụng phụ.

**Có thể dừng khi:** có test biên cho quy tắc và test tích hợp cho luồng có rủi ro; các kiểm tra thích hợp đều đạt.

**Chưa nên dừng khi:** chưa biết đặc tả thật, test chỉ xác nhận trường hợp thành công, hoặc chưa hiểu hậu quả khi thanh toán thành công mà lưu đơn/thông báo thất bại.

### 5.5. Một thay đổi điển hình đã dễ làm hơn?

Thử mô phỏng một yêu cầu thực tế: “nâng ngưỡng miễn phí từ 500.000đ lên 700.000đ” hoặc “thêm phương thức thanh toán mới”.

**Có thể dừng khi:** xác định được đúng khu vực thay đổi, phạm vi test và ảnh hưởng với ít tìm kiếm, ít sửa chéo.

**Chưa nên dừng khi:** một chính sách phải sửa ở nhiều chỗ vì cùng công thức bị phân tán, dù mỗi hàm đều ngắn.

### 5.6. Tách thêm có lợi ích cụ thể vượt chi phí?

Đề xuất refactoring tiếp nên trả lời được: “Nó giúp giải quyết vấn đề nào mà cấu trúc hiện tại vẫn còn?” Nếu lợi ích chỉ là “giảm từ 18 dòng còn 12 dòng”, thường **chưa đủ**.

**Có thể dừng khi:** phần tách tiếp chỉ tạo thêm lời gọi, lớp trung gian, tham số, chi phí điều hướng hoặc rủi ro giữ sai hành vi.

**Chưa nên dừng khi:** xuất hiện trách nhiệm mới, biến thể chính sách, test khó viết hoặc lỗi hồi quy cụ thể cho thấy ranh giới hiện tại vẫn chưa phù hợp.

## 6. Sơ đồ ra quyết định: dừng hay tiếp tục?

```mermaid
flowchart TD
    A["Một lần refactor Long Method đã hoàn thành"] --> B{"Hành vi được kiểm chứng và test phù hợp đã đạt?"}
    B -->|Không| C["Khôi phục sự rõ ràng của hợp đồng và xử lý lỗi/test"]
    B -->|Có| D{"Người đọc hiểu luồng và nơi sở hữu trách nhiệm?"}
    D -->|Không| E["Cải thiện tên, cấu trúc hoặc tách trách nhiệm còn mờ"]
    D -->|Có| F{"Một thay đổi điển hình còn phải sửa lan rộng không?"}
    F -->|Có| G["Điều tra Duplicate Code / Shotgun Surgery / coupling"]
    F -->|Không| H{"Tách thêm có lợi ích quan sát được vượt chi phí?"}
    H -->|Có| I["Thực hiện một thay đổi nhỏ, rồi kiểm chứng lại"]
    H -->|Không| J["DỪNG: ghi quyết định và rủi ro còn lại"]
    C --> A
    E --> A
    G --> A
    I --> A
```

Sơ đồ giúp **đặt câu hỏi có thứ tự**. Nó không thay thế đánh giá tác động thực tế. Chẳng hạn, một hàm tính toán dài nhưng là thuật toán ổn định, đã có test tốt, không cần bị tách chỉ vì công cụ đưa cảnh báo độ dài.

## 7. Kiểm chứng điểm dừng bằng test

### 7.1. Test hành vi của phần được tách

Giả sử phương thức `quote()` ở mục 3 là một hàm thuần và hệ thống đã thống nhất chính sách minh họa, có thể kiểm thử các trường hợp biên:

| Tình huống | Tổng hàng | Giảm giá | Phí vận chuyển | Tiền phải trả |
| --- | ---: | ---: | ---: | ---: |
| Dưới ngưỡng, không khuyến mãi | 499.999đ | 0đ | 30.000đ | 529.999đ |
| Đúng ngưỡng, không khuyến mãi | 500.000đ | 0đ | 0đ | 500.000đ |
| Khuyến mãi làm giảm xuống dưới ngưỡng | 500.000đ | 50.000đ | 30.000đ | 480.000đ |
| Khuyến mãi nhưng vẫn trên ngưỡng | 600.000đ | 60.000đ | 0đ | 540.000đ |

Một test minh họa bằng JUnit 5, giả sử lớp `Pricing` có phương thức `quoteSubtotal(long subtotalVnd, boolean hasPromotion)` dùng **cùng công thức** và trả `Quote`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PricingTest {
    private final Pricing pricing = new Pricing();

    @Test
    void waivesShippingExactlyAtThreshold() {
        Quote quote = pricing.quoteSubtotal(500_000L, false);
        assertEquals(0L, quote.shippingVnd());
        assertEquals(500_000L, quote.payableVnd());
    }

    @Test
    void promotionCanChangeShippingEligibility() {
        Quote quote = pricing.quoteSubtotal(500_000L, true);
        assertEquals(50_000L, quote.discountVnd());
        assertEquals(30_000L, quote.shippingVnd());
        assertEquals(480_000L, quote.payableVnd());
    }
}
```

Ví dụ này mô tả **hợp đồng test**, không phải mã test chạy độc lập: các kiểu `Pricing` và `Quote` cần triển khai trong dự án; `quoteSubtotal()` là biến thể chỉ nhận tổng hàng để thuận tiện minh họa. Khi tích hợp thực tế, tránh nhân đôi công thức giữa `quote()` và `quoteSubtotal()`; có thể để chúng gọi chung một nơi sở hữu quy tắc hoặc chọn một API duy nhất.

**Không nên dùng test xanh để suy ra “thiết kế hoàn hảo”**. Unit test chứng minh một số đầu vào/đầu ra; còn chất lượng ranh giới trách nhiệm cần thêm thông tin từ caller, khả năng đọc và lịch sử thay đổi.

### 7.2. Test tác dụng phụ và thứ tự tương tác

Khi refactor phương thức đặt hàng, các điểm quan trọng có thể gồm:

- Nếu thanh toán bị từ chối, có lưu đơn hoặc gửi email không? Hành vi mong đợi cần được xác nhận.
- Nếu lưu đơn thất bại sau khi thu tiền, hệ thống có cơ chế đối soát hoặc hoàn tiền nào?
- Nếu thông báo thất bại, đơn hàng có giữ nguyên kết quả thanh toán/lưu trữ không?
- Giá trị trên hóa đơn, email và bản ghi đơn có cùng **số tiền đã chốt** không?
- Retry có thể thu tiền hai lần không? Có hợp đồng idempotency hoặc cơ chế chống lặp?

Không được **tự ý thay đổi thứ tự các tác dụng phụ** chỉ vì đoạn mã sau refactor trông gọn hơn. Các trường hợp này có thể yêu cầu integration test, test hợp đồng với dịch vụ ngoài hoặc test ở mức luồng nghiệp vụ.

### 7.3. Phân biệt bảo vệ hành vi với đánh giá cấu trúc

Hai loại kiểm tra trả lời hai câu hỏi khác nhau:

- **Kiểm thử hành vi:** “Hệ thống còn làm đúng theo đặc tả không?”
- **Đánh giá thiết kế:** “Người phát triển còn phải giữ bao nhiêu kiến thức trong đầu, sửa ở bao nhiêu nơi, và hàm có đúng trách nhiệm không?”

Để quyết định dừng, thường cần **cả hai**: chỉ test không đo được khả năng bảo trì, còn chỉ mã dễ đọc không chứng minh không gây hồi quy.

## 8. Chỉ số nào hữu ích khi xét điểm dừng?

Các chỉ số có thể giúp đo **xu hướng trước và sau**, nhưng không có ngưỡng phổ quát cho mọi ngôn ngữ và nhóm.

| Chỉ số/bằng chứng | Dùng để nhận xét | Giới hạn khi chọn điểm dừng |
| --- | --- | --- |
| **LOC của hàm** | Có giảm lượng mã phải đọc trong một nơi không? | Cắt hàm thành wrapper có thể giảm LOC nhưng tăng độ khó theo dõi |
| **Cyclomatic / cognitive complexity** | Số nhánh, mức lồng và gánh nặng luồng điều khiển có giảm? | Thuật toán hợp lệ vẫn có thể phức tạp |
| **Số biến sống đồng thời** | Người đọc có phải theo dõi nhiều trạng thái trung gian? | Một phép tính rõ nghĩa có thể cần nhiều biến tên tốt |
| **Số tầng lời gọi khi đọc một luồng** | Cần mở bao nhiêu nơi để hiểu một tác vụ? | Không nên tối ưu “ít lời gọi” bằng cách gộp mọi thứ trở lại |
| **Số phụ thuộc/coupling** | Hàm có còn biết chi tiết các hệ thống không liên quan? | Hàm điều phối có thể hợp lệ khi gọi nhiều service |
| **Số file/vị trí phải sửa cho một yêu cầu** | Quy tắc có được đặt ở nguồn sở hữu rõ không? | Thay đổi API, schema, giao diện và test hợp lệ vẫn có thể chạm nhiều file |
| **Lỗi hồi quy / phản hồi review / thời gian hiểu mã** | Có bằng chứng thực tế về khả năng bảo trì? | Dữ liệu ít, phụ thuộc kinh nghiệm nhóm và bối cảnh |

**Không nên đặt mục tiêu “hàm dưới 20 dòng”, “complexity bằng 1” hoặc “không còn cảnh báo” như điều kiện đủ.** Chỉ số tốt là chỉ số giúp phát hiện chi phí thay đổi mà nhóm thực sự quan tâm.

### Ví dụ bảng so sánh một lần refactor

Các giá trị dưới đây là **tình huống giả định**, không phải kết quả đo trong một repository:

| Tiêu chí | Trước | Sau |
| --- | --- | --- |
| Nơi cài đặt quy tắc tính phí | Nằm trong `checkout()` | Nằm ở thành phần định giá |
| Kiểm thử riêng ngưỡng miễn phí | Cần mock payment, repository, email | Có thể test hàm tính tiền độc lập |
| Luồng đặt hàng nhìn từ hàm cấp cao | Chi tiết điều kiện và I/O đan xen | Các bước đặt tên theo nghiệp vụ |
| Số dòng của `checkout()` | 40+ | Khoảng 10–15 |
| Nguy cơ còn lại | Không rõ ranh giới trách nhiệm | Vẫn phải kiểm tra lỗi thanh toán/lưu/thông báo |

Dù LOC giảm mạnh, **lý do để dừng** là trách nhiệm rõ hơn và test có mục đích hơn. Nếu điểm còn lại là cơ chế phục hồi giao dịch, đây có thể là **một hạng mục thiết kế nghiệp vụ riêng** thay vì bắt buộc kéo dài lần refactor Long Method.

## 9. Dùng lịch sử thay đổi để biết còn vấn đề hay không

Sau khi một hàm đã được tổ chức lại, lịch sử commit và pull request có thể cung cấp thêm bằng chứng về chi phí bảo trì:

1. Xem vài thay đổi gần đây liên quan cùng luồng: đội ngũ sửa **quy tắc ở đâu**?
2. Phân loại các lần sửa theo lý do: chính sách giá, tích hợp thanh toán, lưu trữ, email hay trình tự use case.
3. Tìm các thay đổi phải sửa nhiều nơi vì **cùng một quyết định**; phân biệt với cập nhật nhiều tầng hợp lệ.
4. Đọc báo cáo bug hoặc bình luận review: người khác có bỏ sót điều kiện, sửa nhầm hoặc gặp khó khăn vì phải nhảy qua quá nhiều helper không?
5. Nếu lịch sử còn ngắn, **ghi nhận chưa đủ dữ liệu**; không suy luận rằng thiết kế đã ổn định.

Dữ liệu có thể **ủng hộ quyết định dừng** khi thay đổi chính sách chỉ đụng đúng chủ sở hữu và các caller không tự sao chép logic. Dữ liệu cũng có thể cho thấy nên tiếp tục nếu nhiều PR liên tiếp phải chạm cùng một hàm vì các trách nhiệm không liên quan.

Không nên hiểu số file đổi trong commit là thước đo trực tiếp của Shotgun Surgery. Cần xem lý do và nội dung diff, vì test, schema và API thường phải được cập nhật cùng nhau.

## 10. Khi nào nên tiếp tục dù hàm đã ngắn?

Hàm ngắn không bảo đảm rủi ro đã biến mất. Hãy xem các tình huống sau:

### 10.1. Quy tắc vẫn nằm sai nơi sở hữu — Feature Envy

```java
boolean customerCanReceiveDiscount(Customer customer) {
    return customer.getTier().equals("GOLD")
        && customer.getPoints() >= 1000
        && !customer.isSuspended();
}
```

Đoạn mã ngắn nhưng nếu quy tắc đủ điều kiện giảm giá là hành vi thuộc domain của khách hàng và đang bị sao chép ra nhiều service, có thể cần cân nhắc **Move Method** hoặc một policy có quyền sở hữu rõ hơn. Tuy nhiên, nếu `Customer` chỉ là DTO và việc di chuyển làm sai ranh giới kiến trúc, không được áp dụng máy móc.

### 10.2. Một hàm nhỏ bị gọi ở nhiều nơi với chính sách bị nhân bản

Nếu checkout, email và hóa đơn mỗi nơi có một hàm `shippingFee()` ngắn tự dùng ngưỡng riêng, ta vẫn có thể gặp **Duplicate Code** hoặc **Shotgun Surgery**. Chia hàm nhỏ đã giảm LOC nhưng chưa giải quyết **một quy tắc bị quyết định ở nhiều nơi**.

### 10.3. Hàm điều phối đang che giấu một lớp quá lớn — Large Class

Sau khi tách một phương thức dài, tất cả các helper cùng nằm trong `OrderManager` với đủ logic tồn kho, giá, thanh toán, báo cáo và thông báo. Hàm chính có thể ngắn nhưng lớp vẫn có quá nhiều lý do thay đổi.

Lúc này cần điều tra trách nhiệm của **lớp** chứ không tiếp tục cắt ngắn hàm điều phối.

### 10.4. Một nhánh ngắn vẫn khó kiểm chứng

Hàm tính quyền truy cập chỉ 6 dòng nhưng chứa điều kiện phức tạp hoặc phụ thuộc trạng thái bên ngoài. Có thể cần đặt tên các khái niệm, tách policy hoặc bổ sung test biên ngay cả khi LOC thấp.

**Điểm dừng là nơi kết thúc một vấn đề thiết kế đã xác định**, không phải lời khẳng định rằng mọi phần mềm xung quanh đều đã tối ưu.

## 11. Khi nào nên giữ nguyên một hàm còn dài?

Có những trường hợp **giữ nguyên là quyết định có cơ sở**:

### 11.1. Thuật toán gắn kết

Một phương thức phân tích cú pháp hoặc mã hóa có nhiều nhánh vì đặc tả thuật toán. Nếu các nhánh cùng phục vụ một đầu ra, biến trạng thái được đặt tên rõ, test theo từng trường hợp đầy đủ và tách nhỏ khiến người đọc mất mạch thuật toán, không cần chia chỉ để có thêm phương thức.

### 11.2. Quy trình tuyến tính dễ kiểm tra

Một hàm mô tả chuỗi các bước của một kịch bản nghiệp vụ với tên lời gọi rõ và không cài đặt quá nhiều chi tiết có thể dài hơn trung bình. Nếu người đọc thấy đầu vào, thứ tự và kết quả ngay trên một màn hình, việc thêm một tầng trung gian có thể kém hữu ích.

### 11.3. Mã sinh tự động hoặc tích hợp theo hợp đồng cố định

Code do công cụ sinh hoặc một adapter theo chuẩn bên ngoài đôi khi có cấu trúc dài, ít linh hoạt. Thay trực tiếp có thể làm mất khả năng tái sinh hoặc đồng bộ. Cần xử lý từ **nguồn sinh** hoặc hợp đồng hệ thống, không chạy Extract Method tùy ý.

### 11.4. Rủi ro thay đổi vượt lợi ích dự kiến

Một hàm ít được sửa, đang ổn định và có nhiều tương tác nhạy cảm có thể không đáng tái cấu trúc lớn ngay nếu **không có mục tiêu bảo trì cụ thể**. Nếu cần thay đổi trong tương lai, có thể chuẩn bị test và hồ sơ rủi ro để xử lý trong phạm vi thích hợp.

Điều này không có nghĩa bỏ qua nợ kỹ thuật. Hãy ghi nhận: **vì sao giữ nguyên, giả thuyết rủi ro nào còn tồn tại, điều kiện nào sẽ khiến nhóm xem lại**.

## 12. Checklist quyết định dừng cho pull request

Một người review có thể hỏi nhanh các vấn đề sau trước khi chấp nhận điểm dừng:

| Câu hỏi kiểm tra | Bằng chứng thực tế mong đợi |
| --- | --- |
| Người đọc có thấy **ý định và luồng chính**? | Tên hàm, cấu trúc gọi và cách đặt tên dữ liệu rõ |
| Hàm có giữ **một trách nhiệm có thể giải thích**? | Những khối khác lý do thay đổi đã có nơi sở hữu; vai trò điều phối rõ |
| Có ít **trạng thái ngầm và chuyển mức trừu tượng** hơn? | Biến trung gian rõ, không chuyển dữ liệu vòng vèo qua nhiều helper |
| Thay đổi nghiệp vụ đi **đúng nơi**? | Quy tắc được quản lý tập trung hoặc tách độc lập đúng bối cảnh |
| Test cần thiết đã **bảo vệ hợp đồng**? | Test biên và các tình huống lỗi/tác dụng phụ quan trọng qua được |
| Có tạo **abstraction phụ thuộc không cần thiết** không? | Tên và API có ý nghĩa, không có nhiều wrapper một dòng chỉ để giảm LOC |
| Việc tách tiếp có **lợi ích cụ thể** không? | Nếu không nêu được rủi ro nào giảm hoặc khả năng nào tăng, có thể dừng |

**Không cần mọi dòng trong bảng đều hoàn hảo.** Nếu còn một hạn chế chưa xử lý, hãy xác định tác động và quyết định rõ: nó thuộc phạm vi refactoring hiện tại, là một hạng mục theo dõi, hay là thay đổi hành vi cần thảo luận riêng?

## 13. Mẫu ghi quyết định kỹ thuật

Khi nhóm không thống nhất nên tiếp tục hay dừng, một bản ghi ngắn giúp chuyển cuộc trao đổi từ sở thích cá nhân sang **bằng chứng và rủi ro**:

```text
Đối tượng:
  CheckoutService.checkout()

Mục tiêu ban đầu:
  Tách logic giá khỏi quá trình thanh toán để dễ hiểu và test.

Thay đổi đã thực hiện:
  CheckoutService điều phối validate → quote → charge → save → notify.
  Pricing tính giá và trả Quote được đặt tên rõ.

Bằng chứng đã có:
  Test giá dưới/đúng/trên ngưỡng theo đặc tả: PASS.
  Test luồng thanh toán và lưu kết quả quan trọng: PASS.
  Người review đọc luồng chính không cần mở chi tiết giá.

Điểm chưa giải quyết:
  Cơ chế retry khi gửi thông báo thất bại cần phân tích riêng.
  Lịch sử thay đổi của khu vực mới chưa đủ dài để đo xu hướng.

Đề xuất:
  DỪNG refactor Long Method ở phạm vi này.
  Theo dõi lỗi/phản hồi review về tính nhất quán khi thay đổi chính sách.

Lý do:
  Trách nhiệm và test đã rõ hơn; tách thêm không có lợi ích được chứng minh.
  Xử lý retry có thể thay đổi hành vi và cần yêu cầu/test riêng.

Điều kiện xem lại:
  Có thay đổi chính sách làm sửa lan rộng, test khó thêm,
  hoặc lỗi hồi quy chỉ ra ranh giới hiện tại chưa phù hợp.
```

Bản ghi là **ví dụ minh họa**, không khẳng định các test đã chạy trong dự án thực tế. Khi dùng trong pull request thật, hãy thay các dòng `PASS` bằng kết quả xác minh có thật và nêu test nào đã chạy.

## 14. Bài tập vận dụng

### Tình huống A: hàm vẫn 60 dòng nhưng một trách nhiệm

`parseExpression()` gồm 60 dòng, xử lý quy tắc ưu tiên toán tử với các nhánh rõ tên, có test đủ nhóm biểu thức và các trường hợp lỗi cú pháp. Việc trích thêm 10 helper khiến trạng thái parser phải đi qua nhiều tham số.

**Câu hỏi:** Có cần giảm xuống dưới 30 dòng không? Bằng chứng nào có thể khiến bạn đổi quyết định?

**Gợi ý:** nếu thuật toán thống nhất, luồng dễ hiểu và test bảo vệ tốt, có thể dừng. Nếu nhóm thường mắc lỗi ở các nhánh khó đọc, cân nhắc trích một bước có ý nghĩa hoặc cấu trúc lại trạng thái parser.

### Tình huống B: hàm 12 dòng nhưng chính sách phí bị sao chép

`checkoutFee()`, `invoiceFee()` và `emailFee()` đều rất ngắn, nhưng mỗi nơi quyết định ngưỡng miễn phí vận chuyển. Mỗi lần đổi chính sách phải sửa cả ba.

**Câu hỏi:** Việc các hàm ngắn có chứng minh nên dừng? Bạn sẽ kiểm tra nguồn sự thật, thời điểm chốt phí và lịch sử thay đổi như thế nào?

**Gợi ý:** cần điều tra Duplicate Code/Shotgun Surgery. Có thể tập trung quy tắc tính cho **đơn mới**, đồng thời để các nơi xem **đơn đã chốt** dùng giá trị giao dịch đã lưu.

### Tình huống C: một luồng đã gọn nhưng thông báo lỗi sau thanh toán

`placeOrder()` đã được tổ chức như các bước rõ tên. Test đơn giản đều qua. Một báo cáo mới nói có trường hợp thanh toán đã thu tiền nhưng gửi xác nhận thất bại.

**Câu hỏi:** Có nên tiếp tục Extract Method để giải quyết? Vấn đề này thuộc refactoring Long Method hay thuộc thiết kế quy trình/khả năng phục hồi?

**Gợi ý:** cần điều tra hợp đồng xử lý lỗi, tính idempotent và cơ chế retry, bảo đảm thông tin giao dịch nhất quán. Chỉ tách thêm hàm không đủ giải quyết. Có thể kết thúc hạng mục Long Method nhưng mở một thay đổi thiết kế riêng với test phù hợp.

### Tự đánh giá điểm dừng

Với một hàm bạn quen thuộc, hãy viết ngắn:

1. Một câu nêu **trách nhiệm chính** của hàm.
2. Hai lý do thay đổi từng gặp, và chúng có độc lập không.
3. Một test bảo vệ hành vi biên hoặc tác dụng phụ quan trọng.
4. Một yêu cầu mới giả định và **những nơi cần chỉnh sửa**.
5. Lợi ích cụ thể của một lần tách tiếp, cùng chi phí đọc hiểu/phụ thuộc mới.
6. Kết luận **DỪNG / TIẾP TỤC / THEO DÕI** với bằng chứng ủng hộ và bằng chứng phản bác.

## Ghi nhớ

**Điểm dừng của refactoring Long Method không được quyết định bằng số dòng.** Hãy dừng khi ý định của hàm rõ, trách nhiệm và nơi sở hữu quy tắc hợp lý, thay đổi đi đến đúng chỗ, hành vi quan trọng được test bảo vệ và việc tách thêm không còn mang lại lợi ích đáng kể. Khi có nghi vấn, dùng mã nguồn, lịch sử thay đổi, test và chỉ số để kiểm chứng; chọn cải thiện vì rủi ro thực tế thay vì vì hàm “chưa đủ ngắn”.
