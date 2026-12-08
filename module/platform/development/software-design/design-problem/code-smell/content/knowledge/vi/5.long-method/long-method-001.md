# Nhận diện hàm quá dài (Long Function / Long Method) theo trách nhiệm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Long Function / Long Method** là gì và vì sao **số dòng chỉ là tín hiệu ban đầu**, không phải định nghĩa chính xác của smell.
- Phân biệt **một trách nhiệm** với **một bước xử lý**, nhận ra các lý do thay đổi khác nhau bị trộn trong cùng hàm.
- Đọc mã để tìm dấu hiệu: nhiều mức trừu tượng, nhánh điều kiện, trạng thái trung gian, phụ thuộc bên ngoài và tác dụng phụ.
- Kiểm chứng nghi vấn bằng **ngữ cảnh nghiệp vụ, test, lịch sử thay đổi và chỉ số**, tránh kết luận hoặc refactor máy móc.
- Biết khi nào nên cân nhắc **Extract Method**, **Extract Class**, **Move Method**, tách chính sách hoặc giữ nguyên hàm.

## 1. Long Function / Long Method là gì?

**Long Function** (hàm quá dài) và **Long Method** (phương thức quá dài) thường chỉ cùng một loại code smell: một đơn vị xử lý chứa quá nhiều chi tiết khiến người đọc khó hiểu mục đích, khó dự đoán tác động của thay đổi hoặc khó kiểm thử riêng các quy tắc quan trọng.

- **Function** thường là hàm độc lập hoặc một hàm được truyền như giá trị.
- **Method** là hàm thuộc về một đối tượng hoặc lớp.
- Trong bài này, từ **hàm** dùng chung cho cả hai trường hợp.

Một phương thức có 100 dòng có thể là **một thuật toán rõ ràng**. Một phương thức chỉ 15 dòng cũng có thể đang vừa xác thực quyền, tính giá, sửa trạng thái lưu trữ và gửi thông báo. Vì vậy, câu hỏi quan trọng hơn “hàm dài bao nhiêu dòng?” là:

> **Hàm này chịu trách nhiệm cho quyết định hoặc kết quả gì, và có bao nhiêu lý do độc lập khiến nó phải thay đổi?**

Khi nhiều phần trong cùng hàm thuộc về các quyết định nghiệp vụ hoặc kỹ thuật có vòng đời khác nhau, các thay đổi dễ tác động lẫn nhau. Đây là trọng tâm để nhận diện Long Method **theo trách nhiệm**.

### Phân biệt độ dài và trách nhiệm

| Đặc điểm | Điều quan sát được | Có đủ kết luận là Long Method đáng refactor? |
| --- | --- | --- |
| Hàm có 150 dòng | Kích thước lớn | **Chưa đủ**; cần xem thuật toán và trách nhiệm |
| Hàm có 8 khối nghiệp vụ | Nhiều nhóm bước | **Chưa đủ**; có thể là một quy trình điều phối thống nhất |
| Hàm xử lý cả định giá, thanh toán và email | Nhiều loại quyết định, phụ thuộc và tác dụng phụ | **Đáng nghi ngờ** nếu các quy tắc bị cài đặt trực tiếp trong cùng hàm |
| Hàm 20 dòng nhưng thay đổi vì chính sách thuế, quyền truy cập và định dạng báo cáo | Nhiều lý do thay đổi độc lập | Có thể **vi phạm ranh giới trách nhiệm dù không dài** |
| Hàm dài nhưng chỉ thực hiện một thuật toán phân tích cú pháp theo từng bước | Cùng mục tiêu, cùng lý do thay đổi | Có thể giữ nguyên nếu vẫn dễ hiểu và dễ test |

**Smell là giả thuyết về rủi ro bảo trì, không phải bug đã được chứng minh.** Muốn khẳng định rủi ro có ý nghĩa, cần đọc ngữ cảnh và quan sát việc thay đổi thực tế.

## 2. “Một trách nhiệm” thực sự nghĩa là gì?

Trong thực hành thiết kế phần mềm, một trách nhiệm không nhất thiết là một dòng lệnh, một bước xử lý hay một thao tác. Hãy xem đó là **một vai trò hoặc một lý do thay đổi có thể giải thích được** trong hệ thống.

Ví dụ, một luồng đặt hàng gồm:

1. Xác thực đơn hàng.
2. Tính giá và phí vận chuyển.
3. Thu tiền.
4. Lưu kết quả giao dịch.
5. Thông báo cho khách.

Một **phương thức điều phối** gọi năm bước trên có thể có **một trách nhiệm hợp lý**: điều phối quy trình đặt hàng. Nhưng nếu chính phương thức ấy cài đặt tất cả quy tắc kiểm tra địa chỉ, chiết khấu, phí vận chuyển, cơ chế thanh toán, SQL và mẫu email, nó có nhiều loại kiến thức và lý do thay đổi hơn trách nhiệm điều phối.

### Ba câu hỏi xác định ranh giới

**(1) Ai hoặc điều gì khiến đoạn mã phải thay đổi?**

- Nhân viên kinh doanh đổi ngưỡng miễn phí vận chuyển.
- Đội thanh toán thay cổng thu tiền.
- Đội vận hành thay mẫu email.
- Đội cơ sở dữ liệu chuyển từ lưu trực tiếp sang lưu qua một adapter.

Nếu cùng một hàm liên tục phải sửa theo các yêu cầu độc lập này, đó là bằng chứng đáng xem xét.

**(2) Mỗi khối đang trả lời câu hỏi nào?**

- “Đơn có đủ điều kiện không?” là một quyết định xác thực nghiệp vụ.
- “Số tiền phải trả là bao nhiêu?” là một quyết định định giá.
- “Cần gọi dịch vụ thu tiền thế nào?” là tương tác với hệ thống thanh toán.
- “Gửi thông báo ra sao?” thuộc trách nhiệm truyền thông.

Các khối có thể cùng phục vụ một use case nhưng không nhất thiết phải nằm **cùng một hàm triển khai chi tiết**.

**(3) Có thể hiểu, kiểm thử hoặc thay đổi một khối mà không phải biết mọi khối còn lại không?**

Nếu test chính sách giảm giá luôn phải dựng kết nối cơ sở dữ liệu, giả lập email và cổng thanh toán, khả năng cao ranh giới giữa tính toán thuần và tác dụng phụ chưa rõ.

**Lưu ý:** “Một trách nhiệm” không phải quy tắc đếm bước. Một hàm điều phối có thể gọi nhiều thành phần nhưng vẫn chỉ có một lý do thay đổi: **thứ tự và điều kiện của quy trình**.

## 3. Những tín hiệu từ mã nguồn

Để chẩn đoán Long Method theo trách nhiệm, tìm các tín hiệu **đồng thời**, thay vì nhìn riêng một chỉ số.

### 3.1. Trộn nhiều mức trừu tượng

Một hàm có thể mở đầu bằng ý định cấp nghiệp vụ (“xử lý đơn”) rồi chuyển sang chi tiết thấp (“đọc trường JSON”, “nối chuỗi SQL”, “định dạng HTML”), sau đó trở lại câu hỏi cấp nghiệp vụ (“khách VIP có được miễn phí không?”).

Người đọc buộc phải chuyển liên tục giữa **mục đích** và **cơ chế**. Đây là dấu hiệu khối logic có thể có tên riêng hoặc thuộc thành phần khác.

### 3.2. Các nhánh thay đổi vì những quy tắc khác nhau

Một nhóm `if/else` kiểm tra mã khuyến mãi, nhóm khác chọn cổng thanh toán, nhóm khác chọn mẫu email. Đừng chỉ đếm số nhánh; hãy xác định **ai sở hữu từng quyết định** và chúng có liên quan về lý do thay đổi hay không.

### 3.3. Nhiều biến trung gian phải giữ trong đầu

Hàm có các biến như `subtotal`, `discount`, `eligibleTotal`, `shippingFee`, `paymentStatus`, `savedOrder`, `notificationResult`; một số biến được cập nhật lại ở nhiều đoạn xa nhau.

Đặc biệt đáng chú ý:

- Biến thay đổi ý nghĩa trong suốt hàm.
- Một nhánh ở đầu đặt cờ ảnh hưởng hành vi rất xa ở cuối.
- Việc sửa đoạn này phải nhớ bất biến đang được các đoạn khác dựa vào.
- Biến cục bộ dài ngày thực chất biểu diễn một đối tượng nghiệp vụ có trách nhiệm riêng.

### 3.4. Trộn tính toán với tác dụng phụ

**Tính toán thuần** trả kết quả từ đầu vào thường dễ kiểm thử và suy luận hơn logic đồng thời đọc/ghi cơ sở dữ liệu, gọi HTTP, gửi email, thay đổi trạng thái toàn cục.

Hàm cần tác dụng phụ không nhất thiết xấu. Vấn đề xuất hiện khi các tác dụng phụ làm mờ quy tắc, thứ tự thực hiện và cách xử lý lỗi.

### 3.5. Một hàm khó đặt tên chính xác

Nếu tên `processEverything()`, `handleData()` hoặc `doWork()` là cách duy nhất để bao quát mọi việc trong thân hàm, có thể hàm đang ôm nhiều mục tiêu. Tuy nhiên, tên `processOrder()` cũng có thể hợp lệ đối với **một hàm điều phối**, nếu các phần chi tiết đã nằm ở những thành phần có trách nhiệm rõ.

### 3.6. Một thay đổi nhỏ đụng nhiều vùng trong cùng hàm

Hãy xem commit hoặc pull request thực tế: nếu mỗi lần chỉnh chính sách giá, lập trình viên phải sửa một nhánh ở đầu hàm, một nhánh giữa hàm và định dạng thông báo cuối hàm, đây là tín hiệu đáng tin hơn việc hàm đơn thuần vượt ngưỡng 50 dòng.

## 4. Ví dụ: một hàm đặt hàng chứa nhiều quyết định

Xét mã Java rút gọn sau. Đây là **minh họa cách tổ chức trách nhiệm**; các kiểu `OrderDraft`, `PaymentGateway`, `OrderRepository`, `EmailSender` và phương thức phụ trợ giả định đã tồn tại trong ứng dụng.

```java
class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;
    private final EmailSender emailSender;

    Receipt placeOrder(OrderDraft draft) {
        // A. Kiểm tra dữ liệu đơn hàng.
        if (draft.items().isEmpty()) {
            throw new IllegalArgumentException("Empty order");
        }
        if (draft.customerEmail() == null
                || draft.customerEmail().isBlank()) {
            throw new IllegalArgumentException("Missing email");
        }

        // B. Tổng tiền, giảm giá, phí vận chuyển.
        long subtotal = 0L;
        for (OrderItem item : draft.items()) {
            if (item.quantity() <= 0 || item.unitPriceVnd() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
            subtotal += item.unitPriceVnd() * item.quantity();
        }

        long discount = draft.hasPromotionCode()
                ? subtotal / 10
                : 0L;
        long eligibleTotal = subtotal - discount;
        long shipping = eligibleTotal >= 500_000L
                ? 0L : 30_000L;
        long payable = eligibleTotal + shipping;

        // C. Gọi hệ thống thanh toán.
        PaymentResult payment =
                paymentGateway.charge(draft.paymentToken(), payable);
        if (!payment.approved()) {
            throw new PaymentDeclinedException();
        }

        // D. Ghi nhận kết quả giao dịch.
        OrderRecord saved = orderRepository.save(
                draft, payable, payment.transactionId());

        // E. Thông báo cho khách.
        emailSender.sendConfirmation(
                draft.customerEmail(), saved.orderNumber(), payable);

        return new Receipt(saved.orderNumber(), payable);
    }
}
```

Phương thức này có thể chạy đúng với các ví dụ thông thường. Chỉ ra một “con số dòng quá lớn” vẫn chưa giải thích chính xác **rủi ro**. Hãy tách các loại trách nhiệm đang cùng hiện diện.

| Khối | Việc đang làm | Lý do thay đổi độc lập có thể xảy ra |
| --- | --- | --- |
| A — Kiểm tra đơn | Quy định đơn hợp lệ | Quy tắc dữ liệu khách hàng/đơn hàng đổi |
| B — Định giá | Tính giảm giá và phí vận chuyển | Khuyến mãi hoặc ngưỡng phí đổi |
| C — Thanh toán | Gọi cổng thanh toán, xử lý từ chối | API nhà cung cấp, xử lý lỗi/thanh toán đổi |
| D — Lưu đơn | Ghi dữ liệu giao dịch | Schema hoặc mô hình lưu trữ đổi |
| E — Thông báo | Gửi email xác nhận | Mẫu và kênh thông báo đổi |
| Toàn bộ phương thức | Điều phối thứ tự nghiệp vụ | Quy trình đặt hàng thay đổi |

Ở ví dụ này, **điều phối** có thể là một trách nhiệm phù hợp của `CheckoutService`; nhưng **chi tiết quy tắc giá, xác thực và định dạng thông báo** có thể nên thuộc các thành phần khác.

### Vấn đề cụ thể có thể phát sinh

- Thay ngưỡng miễn phí vận chuyển buộc sửa trong phương thức xử lý cả thanh toán và email.
- Để unit test số tiền tại đúng ngưỡng 500.000đ, test qua `placeOrder()` phải giả lập cổng thanh toán, repository và email.
- Việc email lỗi sau khi đã thu tiền và lưu đơn cần một quyết định nghiệp vụ riêng về retry hoặc trạng thái thông báo. Đây là **rủi ro quy trình**, không được tự ý thay đổi khi chỉ refactor để tách hàm.
- Công thức có thể được sao chép ở màn hình báo giá hoặc tạo hóa đơn, dẫn tới **Duplicate Code** và có nguy cơ **Shotgun Surgery** sau này.

**Phạm vi ví dụ:** số nguyên VND và công thức đơn giản chỉ để làm rõ trách nhiệm; thực tế cần xét tràn số, chính sách làm tròn, điều kiện áp dụng giảm giá và thời điểm chốt giá.

## 5. Đọc cùng hàm dưới góc nhìn trách nhiệm

Thay vì bắt đầu bằng “chia hàm thành năm phần vì có năm comment”, hãy làm một **bản đồ trách nhiệm**.

```mermaid
flowchart TD
    A["CheckoutService.placeOrder()"] --> B["Kiểm tra đơn"]
    A --> C["Ra quyết định giá"]
    A --> D["Thu tiền"]
    A --> E["Ghi kết quả giao dịch"]
    A --> F["Gửi xác nhận"]
    B -. "Thay đổi điều kiện hợp lệ" .-> G["Lý do thay đổi"]
    C -. "Thay đổi chính sách giá" .-> G
    D -. "Thay đổi cổng thanh toán" .-> G
    E -. "Thay đổi lưu trữ" .-> G
    F -. "Thay đổi thông báo" .-> G
```

Với từng vùng logic, hãy viết một dòng:

> **Vùng này trả lời câu hỏi gì? Ai có thể yêu cầu nó thay đổi? Nó dùng dữ liệu nào, trả kết quả gì và có tác dụng phụ nào?**

Ví dụ:

- Định giá trả lời “đơn phải trả bao nhiêu?”, dùng danh sách hàng và chính sách, trả một bảng số tiền.
- Thanh toán trả lời “có thu được số tiền đã xác nhận không?”, dùng số tiền và mã thanh toán, giao tiếp nhà cung cấp ngoài.
- Thông báo trả lời “khách cần nhận thông tin gì?”, dùng dữ liệu giao dịch đã chốt, có tác dụng phụ gửi thông điệp.

Mục tiêu là tìm **ranh giới ổn định** theo những lý do thay đổi, chứ không tạo ra thật nhiều phương thức để mỗi phương thức chỉ có vài dòng.

## 6. Một hàm dài vẫn có thể hợp lý

Không phải cứ nhiều dòng là smell cần xử lý.

### Trường hợp A: một thuật toán nhất quán

Ví dụ thuật toán quét token của ngôn ngữ lập trình: qua từng ký tự, giữ trạng thái lexer, xử lý chuỗi, escape, số và comment. Hàm có thể dài vì số trường hợp cú pháp nhiều, nhưng tất cả phục vụ **một trách nhiệm: tạo token đúng theo ngữ pháp**.

Nên xem xét:

- Các nhánh có thuộc cùng một đặc tả thuật toán không?
- Có bảng chuyển trạng thái hoặc cách tổ chức nào giúp dễ hiểu hơn không?
- Tách nhỏ có làm luồng trạng thái khó theo dõi hoặc tăng số tham số không?
- Test theo nhóm cú pháp và trường hợp biên đã đầy đủ chưa?

Nếu hàm dài nhưng rõ ràng, test tốt và ít bị sửa sai, **giữ nguyên có thể hợp lý**.

### Trường hợp B: hàm điều phối nhiều bước

```java
Receipt placeOrder(OrderDraft draft) {
    ValidatedOrder order = validator.validate(draft);
    PriceBreakdown price = pricing.calculate(order);
    PaymentResult payment = payments.charge(order, price);
    OrderRecord saved = orderStore.record(order, price, payment);
    notifications.sendConfirmation(saved);
    return receiptFactory.from(saved);
}
```

Đây là ví dụ **phác họa luồng điều phối**. Tuy có năm lời gọi, phương thức có một trách nhiệm đọc được: **thực hiện quy trình đặt hàng**.

Đoạn trên **không phải bản thay thế tự động** cho ví dụ ở mục 4: khi triển khai thật phải giữ nguyên các điều kiện lỗi, thứ tự tác dụng phụ, dữ liệu thanh toán và kết quả trả về. Tên hàm rõ không đủ để bảo đảm thiết kế tốt; phải xem các thành phần được gọi đang thật sự sở hữu trách nhiệm gì.

### Trường hợp C: mã sinh tự động

Mã do compiler, schema generator hoặc công cụ tạo client sinh ra có thể dài theo mẫu. Thay đổi trực tiếp vào mã sinh thường không bền vững; cần điều chỉnh nguồn sinh hoặc cấu hình. Con số LOC của mã sinh không nên được đánh giá giống mã nghiệp vụ do người viết.

## 7. Một hàm ngắn vẫn có thể chứa nhiều trách nhiệm

Xét phương thức ngắn:

```java
void updateCustomer(Customer customer) {
    security.checkPermission(customer);
    repository.update(customer);
    mailingList.sync(customer);
    auditLog.append(customer);
}
```

Bốn lời gọi không tự động là smell. Nếu hàm có nhiệm vụ điều phối **use case cập nhật khách hàng**, đây có thể là thiết kế đúng. Nhưng nếu nó tự quyết định quy tắc phân quyền, ánh xạ schema, nội dung thư và kiểm toán bằng các hàm phụ trợ bị trộn trách nhiệm, vấn đề vẫn tồn tại dù thân hàm ngắn.

Vì thế, có hai sai lầm đối xứng:

1. **Đo dòng để kết luận hàm dài là xấu.**
2. **Trích hàm cho ngắn rồi kết luận trách nhiệm đã rõ.**

Một hệ thống có thể “đẹp” về LOC nhưng vẫn khó bảo trì nếu các chính sách không có nơi sở hữu, phụ thuộc sai chiều hoặc một thay đổi đơn lẻ phải sửa nhiều hàm.

## 8. Chẩn đoán với ngữ cảnh, test và lịch sử thay đổi

### 8.1. Xác định bằng chứng trong mã

Hãy đọc **cả thân hàm lẫn caller**. Những câu hỏi nên hỏi:

1. Những biến nào chỉ phục vụ cùng một quy tắc? Có thể gom thành đầu vào/đầu ra rõ nghĩa không?
2. Các nhánh `if/else` có dựa trên **cùng một chính sách**, hay nhiều chính sách độc lập?
3. Có nhiều phương thức thuộc các lớp ngoài bị truy cập chỉ để xử lý một quy tắc của chúng không (**Feature Envy**)?
4. Các đoạn nào trả giá trị, đoạn nào có tác dụng phụ? Có thể kiểm tra từng đoạn độc lập không?
5. Khi một thao tác bên ngoài thất bại, hàm phải duy trì bất biến nào (tiền, tồn kho, trạng thái đơn)?
6. Một trách nhiệm đã có chủ sở hữu khác chưa? Tách thêm có tạo **Duplicate Code** hoặc vi phạm ranh giới kiến trúc không?

Từ kết quả đó, hãy hình thành **giả thuyết có thể kiểm chứng**, ví dụ:

> Hàm `placeOrder()` đang cài đặt chính sách phí vận chuyển trực tiếp trong luồng thanh toán. Khi đổi ngưỡng phí, nhóm phải sửa hàm giao dịch và dựng nhiều phụ thuộc để test. Tôi sẽ xác nhận điều kiện phí, đọc các nơi gọi và kiểm tra test biên trước khi đề xuất tách chính sách.

### 8.2. Test giúp kiểm chứng điều gì?

Test có hai vai trò:

- **Bảo vệ hành vi** trước và sau việc tổ chức lại cấu trúc.
- **Cho thấy mức độ cô lập trách nhiệm**: test cho một phép tính có cần khởi động cả luồng thanh toán hoặc gửi thư không?

Nếu có thể tách phần định giá thành một hàm thuần với đầu vào, đầu ra rõ, việc kiểm tra các điều kiện biên thường dễ hơn. Tuy nhiên, test có thể **thiếu assertion** hoặc chỉ xác nhận hành vi hiện tại mà chưa chắc đúng theo yêu cầu.

Ví dụ về chính sách minh họa:

- Dùng VND không có phần thập phân.
- Giảm giá 10% của tổng tiền hàng nếu đơn có mã ưu đãi; làm tròn xuống VND.
- Phí vận chuyển 30.000đ nếu **tổng sau giảm** dưới 500.000đ; miễn phí nếu từ 500.000đ.
- Chỉ xét tổng tiền hàng không âm.

Một hàm tính toán thuần để minh họa cách tạo test riêng:

```java
final class CheckoutPricing {
    static long payableVnd(long subtotalVnd, boolean hasPromotion) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        long discountVnd = hasPromotion ? subtotalVnd / 10 : 0L;
        long eligibleVnd = subtotalVnd - discountVnd;
        long shippingVnd = eligibleVnd >= 500_000L ? 0L : 30_000L;
        return Math.addExact(eligibleVnd, shippingVnd);
    }
}
```

Các test JUnit 5 sau diễn đạt **hành vi mong đợi của ví dụ**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CheckoutPricingTest {
    @Test
    void chargesShippingJustBelowThreshold() {
        assertEquals(529_999L, CheckoutPricing.payableVnd(499_999L, false));
    }

    @Test
    void waivesShippingExactlyAtThreshold() {
        assertEquals(500_000L, CheckoutPricing.payableVnd(500_000L, false));
    }

    @Test
    void promotionCanMoveOrderBelowThreshold() {
        // 500_000 - 10% = 450_000; thêm 30_000 phí vận chuyển.
        assertEquals(480_000L, CheckoutPricing.payableVnd(500_000L, true));
    }

    @Test
    void promotionStillQualifiesForFreeShipping() {
        // 600_000 - 10% = 540_000, đạt ngưỡng miễn phí.
        assertEquals(540_000L, CheckoutPricing.payableVnd(600_000L, true));
    }
}
```

**Cảnh báo về phạm vi:** code là ví dụ cho bài học, không phải chính sách thực của dự án. Một hệ thống thực có thể áp dụng ngưỡng trước giảm giá, có nhiều loại hàng, nhiều mức thuế/phí, hoặc lưu số tiền đã chốt. Phải **xác nhận hợp đồng nghiệp vụ** rồi mới viết expected value.

Một test chỉ kiểm tra kết quả của hàm tính chưa bảo vệ luồng đặt hàng hoàn chỉnh. Với ví dụ này, vẫn cần **integration test** cho giá trị đã thu/lưu/xác nhận và các trường hợp lỗi liên quan thanh toán, lưu đơn, thông báo.

### 8.3. Dùng lịch sử để tìm các lý do thay đổi

Lịch sử Git có thể hỗ trợ câu hỏi: **trong các thay đổi gần đây, một hàm bị sửa vì những loại yêu cầu nào?**

Giả sử lịch sử cho thấy (minh họa, không phải dữ liệu từ repository đang làm việc):

| Lần sửa | Nội dung | Vùng mã bị ảnh hưởng |
| --- | --- | --- |
| A | Đổi ngưỡng phí vận chuyển | Nhánh tính giá trong `placeOrder()` |
| B | Thay API cổng thanh toán | Nhánh tương tác thanh toán trong cùng hàm |
| C | Thêm yêu cầu xác thực địa chỉ | Nhánh validation trong cùng hàm |
| D | Thay cấu trúc email | Nhánh thông báo trong cùng hàm |

Bốn yêu cầu không liên quan cùng tác động vào một thân hàm là bằng chứng **hỗ trợ** giả thuyết rằng các chi tiết độc lập đang dồn vào một nơi.

Tuy vậy, cần xem **nội dung diff và lý do commit**:

- Một phương thức điều phối chỉ thay đổi lời gọi hoặc thứ tự bước do use case thay đổi là điều có thể hợp lý.
- Commit định dạng lại toàn file không nói rằng nhiều trách nhiệm phải cùng thay đổi.
- Dự án có lịch sử ngắn hoặc thường squash commit có thể không cho đủ dữ liệu.
- Một hàm ít thay đổi không có nghĩa chắc chắn tốt; có thể chỉ vì khu vực chưa phát triển thêm.

Vì thế, lịch sử là **bằng chứng bổ sung**, không phải công cụ tuyên án.

### 8.4. Chỉ số hữu ích nhưng không thay thế đánh giá trách nhiệm

| Chỉ số | Có thể chỉ ra | Giới hạn |
| --- | --- | --- |
| **LOC (số dòng)** | Hàm cần đọc nhiều thông tin | Không phân biệt một thuật toán và nhiều trách nhiệm |
| **Cyclomatic complexity** | Có nhiều nhánh quyết định và đường thực thi độc lập | Độ phức tạp thuật toán cần thiết vẫn có thể cao |
| **Cognitive complexity** | Mức khó theo dõi do lồng nhánh, điều kiện và luồng điều khiển | Không biết ranh giới nghiệp vụ hoặc chủ sở hữu quy tắc |
| **Số tham số, biến tạm, biến bị gán lại** | Mức ngữ cảnh người đọc phải giữ | Nhiều biến có thể hợp lý cho tính toán rõ ràng |
| **Fan-out/phụ thuộc bên ngoài** | Hàm tương tác với nhiều thành phần | Hàm điều phối hợp lệ cũng có thể có nhiều phụ thuộc |
| **Độ bao phủ test** | Một phần phạm vi mã được test thực thi | Không bảo đảm assertion đủ hay hành vi đúng |
| **Tần suất chỉnh sửa và loại yêu cầu** | Những khu vực thường bị tác động | File hay sửa có thể chỉ vì phát triển tích cực |

**Không có ngưỡng phổ quát** như “hàm trên 30 dòng phải tách” hoặc “quá 5 nhánh là sai”. Có thể dùng ngưỡng nội bộ để **xếp thứ tự điều tra**, nhưng quyết định cần dựa trên mức rủi ro, tính rõ ràng, đặc tính nghiệp vụ và mức tự tin khi thay đổi.

## 9. Chọn kỹ thuật refactoring theo nguyên nhân

Một kỹ thuật chỉ hữu ích khi giải quyết **nguyên nhân khiến hàm khó hiểu hoặc khó thay đổi**.

| Tình huống đã kiểm chứng | Hướng xử lý cần cân nhắc | Dấu hiệu thành công |
| --- | --- | --- |
| Nhiều bước có ý nghĩa nhưng bị diễn đạt ở mức quá chi tiết | **Extract Method** để đặt tên rõ cho từng bước | Hàm cấp cao nói về ý định, bước nhỏ có hợp đồng dễ hiểu |
| Một vùng tính toán thuần bị trộn với I/O | Tách phép tính thành **hàm thuần** hoặc policy thích hợp | Test quy tắc không cần giả lập thanh toán, DB, email |
| Phương thức truy cập nhiều dữ liệu của đối tượng khác để xử lý quy tắc thuộc đối tượng đó | **Move Method** hoặc tạo hành vi ở nơi sở hữu dữ liệu | Ranh giới đóng gói rõ, ít phụ thuộc không cần thiết |
| Nhiều trách nhiệm trong cùng một lớp cùng với nhiều hàm dài | **Extract Class** theo lý do thay đổi | Các nhóm phương thức có vai trò và dữ liệu rõ ràng |
| Nhiều nhánh áp dụng các biến thể chính sách độc lập | Tách **policy/strategy** khi biến thể thực sự có vòng đời riêng | Thêm biến thể mới ít sửa logic không liên quan |
| Hàm dài vì thuật toán thống nhất và dễ kiểm thử | **Có thể giữ nguyên** hoặc cải thiện tên/chú thích hữu ích | Không làm luồng thuật toán khó theo dõi hơn |

**Extract Method** không tự động giải quyết **Large Class** nếu mọi trách nhiệm vẫn nằm trong cùng một lớp. Tương tự, chuyển tất cả đoạn mã vào một `UtilityService` có thể làm ranh giới trách nhiệm mờ hơn.

### Refactor với mục tiêu giữ nguyên hành vi

Thực hiện theo trình tự có thể kiểm soát:

1. **Xác nhận đặc tả hiện tại:** đầu vào, đầu ra, lỗi, thứ tự tương tác và tác dụng phụ.
2. **Tạo test bảo vệ:** test unit cho quy tắc, integration test cho luồng có phụ thuộc ngoài.
3. **Chọn ranh giới nhỏ nhất có ý nghĩa:** chẳng hạn chỉ tách định giá trước khi nghĩ tới tái cấu trúc cả hệ thống.
4. **Di chuyển logic và dữ liệu liên quan cùng nhau:** tránh truyền mười biến tạm từ hàm cũ sang hàm mới nếu chúng tạo thành một khái niệm nghiệp vụ.
5. **Chạy test sau thay đổi:** kiểm tra cả trường hợp thành công lẫn thất bại, dữ liệu chốt và thứ tự tác dụng phụ.
6. **Đọc lại kết quả:** người khác có tìm được nơi quản lý chính sách? Có tạo thêm phụ thuộc hoặc lớp chung vô nghĩa không?

**Refactoring** giữ hành vi quan sát được theo hợp đồng đã xác nhận. Nếu đồng thời đổi ngưỡng miễn phí từ 500.000đ sang 700.000đ, đó là **thay đổi nghiệp vụ** và cần expected value mới; nên xác minh riêng để tránh nhầm lỗi cấu trúc với lỗi chính sách.

### Cẩn trọng với giao dịch và tác dụng phụ

Không được coi việc tách `placeOrder()` thành nhiều lời gọi là đủ để an toàn. Luồng thật có thể chứa các bất biến như:

- Không gửi xác nhận thanh toán khi giao dịch chưa được chấp thuận.
- Không tự động thu tiền hai lần khi retry.
- Thông tin trong email phải khớp với số tiền và trạng thái đã lưu.
- Nếu lưu đơn thất bại sau khi thu tiền, cần quy trình khôi phục/đối soát phù hợp.
- Nếu gửi email thất bại, cần chính sách xử lý mà không vô tình đổi trạng thái đơn.

**Thay đồng bộ bằng bất đồng bộ, đổi thứ tự tương tác hoặc sửa cơ chế transaction** có thể thay đổi hành vi nghiệp vụ và vận hành. Những việc đó cần quyết định riêng, test riêng; không nên lén thực hiện như một bước “làm ngắn hàm”.

## 10. Quy trình chẩn đoán Long Method theo trách nhiệm

Có thể thực hành theo sáu bước:

1. **Đánh dấu vùng chức năng.** Đọc hàm và chia thành các vùng dựa trên quyết định, dữ liệu và tác dụng phụ đang xử lý.
2. **Gán lý do thay đổi cho từng vùng.** Nêu loại yêu cầu hoặc bên liên quan có thể khiến vùng đó thay đổi.
3. **Tìm ranh giới phụ thuộc.** Xác định vùng nào là tính toán thuần, vùng nào truy cập hệ thống ngoài và các bất biến giữa chúng.
4. **Kiểm chứng bằng caller, test và lịch sử.** Xem hàm được dùng thế nào, test có bảo vệ trường hợp biên không, các thay đổi trước đây có thực sự va vào vùng không liên quan không.
5. **Chọn hành động nhỏ nhất có ích.** Giữ nguyên, đổi tên/giải thích, Extract Method, Move Method, Extract Class hoặc tách policy tùy nguyên nhân.
6. **Đánh giá sau thay đổi.** Có ít lý do độc lập phải sửa chung một hàm hơn không? Test và đọc hiểu có tốt hơn không? Có làm sai hành vi hoặc tạo phụ thuộc mới không?

### Mẫu ghi nhận ngắn

```text
Nghi vấn:
  Long Method ở CheckoutService.placeOrder()

Quan sát:
  Cùng phương thức cài đặt validation, pricing, payment, persistence, email.

Giả thuyết:
  Các quyết định thay đổi độc lập gây khó test và tăng nguy cơ sửa nhầm.

Bằng chứng từ mã:
  Chỉ rõ khối, caller, đầu vào/đầu ra và tác dụng phụ.

Bằng chứng từ test:
  Cần mock ba phụ thuộc để kiểm tra riêng chính sách phí.
  Test đúng ngưỡng phí chưa được xác nhận (nếu thực tế chưa có).

Bằng chứng từ lịch sử:
  Liệt kê commit/PR cho từng loại thay đổi; chưa kiểm tra thì ghi rõ.

Bằng chứng phản bác:
  Một phần thân hàm có thể là điều phối use case hợp lệ.

Mức độ ưu tiên:
  Dựa trên tần suất thay đổi, tác động, lỗi hồi quy và mức bảo vệ test.

Bước tiếp theo:
  Xác nhận quy tắc giá; bảo vệ test; tách phần tính giá nếu phù hợp.
```

Hồ sơ nên có **bằng chứng phản bác** và phạm vi chưa biết. Điều này giúp nhóm không “cố chứng minh” mọi hàm dài đều cần chỉnh sửa.

## 11. Những sai lầm phổ biến

1. **Tách mỗi vài dòng thành một hàm.** Khi tên hàm mơ hồ và phải nhảy qua nhiều file để hiểu một phép tính, độ khó đọc có thể tăng.
2. **Đếm số dòng thay cho đếm lý do thay đổi.** Một thuật toán dài và một hàm ôm nhiều quy tắc có rủi ro khác nhau.
3. **Di chuyển mã nhưng giữ nguyên việc chia sẻ dữ liệu ngầm.** Hàm nhỏ hơn vẫn khó hiểu nếu phụ thuộc vào cờ hoặc trạng thái ngoài tầm nhìn.
4. **Đặt mọi phần được trích vào lớp tiện ích chung.** Dễ hình thành `Large Class` và đánh mất nơi sở hữu quy tắc.
5. **Nhầm điều phối với nhiều trách nhiệm.** Một hàm use case gọi các thành phần khác có thể là thiết kế đúng.
6. **Thay đổi nghiệp vụ khi định refactor.** Khi chỉnh chính sách giá và trích hàm cùng lúc, lỗi test sẽ khó quy về nguyên nhân.
7. **Chỉ kiểm tra happy path.** Hàm có thanh toán, lưu trữ hoặc gửi thông báo cần test cả những ranh giới lỗi và tác dụng phụ.
8. **Tin rằng coverage cao nghĩa là đã an toàn.** Coverage không chứng minh assertion đầy đủ hoặc hành vi đúng theo đặc tả.
9. **Kết luận chỉ từ công cụ phân tích tĩnh.** Chỉ số hữu ích để chọn nơi đọc, nhưng cần ngữ cảnh và bằng chứng thay đổi.

## 12. Bài tập thực hành

Với ba mô tả sau, hãy **không kết luận chỉ từ độ dài**:

| Hàm | Đặc điểm quan sát được | Cần điều tra thêm điều gì? |
| --- | --- | --- |
| `tokenize()` | 180 dòng, xử lý trạng thái lexer, có unit test theo cú pháp | Đây là một thuật toán rõ ràng hay nhiều trách nhiệm bị trộn? |
| `confirmOrder()` | 28 dòng, gọi validate, price, charge, save, notify | Đây là một hàm điều phối ổn định hay cài đặt ngầm quy tắc trong các lời gọi? |
| `generateInvoice()` | 70 dòng, tính thuế, truy vấn DB, tạo PDF, gửi email | Các lý do thay đổi có độc lập không? Có test kiểm tra tiền mà không cần PDF và email không? |

Trả lời lần lượt:

1. Bạn sẽ phân chia vùng logic và đặt **tên trách nhiệm** như thế nào?
2. Khi quy tắc thuế hoặc ngưỡng phí vận chuyển đổi, phần nào phải sửa?
3. Có tác dụng phụ hay dữ liệu đã chốt nào cần bảo toàn?
4. Test biên và test tích hợp nào là cần thiết trước khi tách?
5. Nếu chỉ được thực hiện **một thay đổi nhỏ**, bạn sẽ chọn vùng nào, kỹ thuật nào và dựa trên bằng chứng gì?
6. Trường hợp nào bạn quyết định **giữ nguyên hàm**? Hãy nêu lý do cụ thể.

Gợi ý: `tokenize()` có thể dài nhưng thống nhất một trách nhiệm; `confirmOrder()` có thể ngắn mà vẫn là điều phối hợp lý; `generateInvoice()` có dấu hiệu nhiều lý do thay đổi nhưng cần đọc mã, đặc tả và test trước khi quyết định. Không có đáp án chỉ dựa trên số dòng.

## Ghi nhớ

**Long Function / Long Method cần được nhận diện theo trách nhiệm, không theo một ngưỡng độ dài cứng.** Hãy xác định các quyết định nghiệp vụ, lý do thay đổi, mức trừu tượng và tác dụng phụ trong thân hàm; sau đó đối chiếu caller, test, lịch sử và chỉ số để xác nhận rủi ro. Chỉ chọn **Extract Method, Extract Class, Move Method hoặc tách chính sách** khi chúng giúp thiết kế dễ hiểu, dễ thay đổi và bảo toàn hành vi tốt hơn.
