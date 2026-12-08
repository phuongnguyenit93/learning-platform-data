# Lựa chọn đối tượng giá trị, enum hoặc kiểu khác theo nhu cầu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Primitive Obsession** (*ám ảnh kiểu nguyên thủy*) là gì và vì sao việc dùng `String`, `int`, `long` hoặc `boolean` không tự động là một code smell.
- Phân biệt khi nào nên giữ **primitive**, sử dụng **enum**, tạo **value object** (*đối tượng giá trị*), kiểu định danh riêng hoặc mô hình nhiều trạng thái bằng các kiểu khác.
- Dùng **bất biến nghiệp vụ, ngữ nghĩa dữ liệu, phạm vi thay đổi, test và lịch sử lỗi** làm căn cứ thiết kế.
- Nhận diện tác động của lựa chọn kiểu dữ liệu tới **Long Parameter List, Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**.
- Chọn cách refactoring nhỏ nhất có ích, kiểm chứng việc chuyển đổi và xác định điểm dừng để tránh trừu tượng hóa máy móc.

## 1. Primitive Obsession không có nghĩa phải bỏ hết kiểu nguyên thủy

**Primitive Obsession** là dấu hiệu thiết kế khi hệ thống liên tục dùng các kiểu dữ liệu tổng quát để đại diện cho những khái niệm nghiệp vụ **có ý nghĩa và quy tắc riêng**, khiến trách nhiệm xác thực, biến đổi hoặc ra quyết định bị phân tán.

Ví dụ:

```java
void charge(
    String orderId,
    String currency,
    long amount,
    String paymentStatus
);
```

Mã có vẻ đơn giản, nhưng một người đọc cần đoán:

- `orderId` có bắt buộc theo định dạng UUID không? Có thể truyền nhầm mã khách hàng không?
- `currency` chấp nhận `"VND"`, `"USD"` hay một chuỗi bất kỳ?
- `amount` là **đồng**, **xu**, **cent**, hay đơn vị nhỏ nhất của tiền tệ?
- `paymentStatus` có những giá trị hợp lệ nào? Nếu thêm trạng thái mới thì sao?
- Những điều kiện ấy được kiểm tra ở đâu, hay mỗi nơi tự kiểm tra?

Nếu mọi caller tự nhớ các quy tắc này, một thay đổi nhỏ như bổ sung tiền tệ hoặc trạng thái có thể buộc sửa ở nhiều nơi. Đó là dấu hiệu vấn đề về **nguồn sở hữu kiến thức**, không đơn thuần là việc mã có nhiều biến kiểu `String`.

### Khi nào dùng primitive hoàn toàn hợp lý?

```java
int retryCount = 0;
boolean hasNextPage = page.hasNext();
long totalItems = items.size();
String temporaryMessage = "Đã lưu";
```

Các biến trên có phạm vi cục bộ, ý nghĩa dễ hiểu và không cần giữ một bất biến phức tạp qua nhiều lớp. Biến chúng thành `RetryCountObject`, `HasNextPageValue` hoặc `TemporaryMessageValue` chỉ để loại primitive có thể làm mã khó dùng hơn.

**Câu hỏi quan trọng:** “Kiểu tổng quát này có đang buộc nhiều nơi tự bảo vệ cùng một quy tắc nghiệp vụ không?”

## 2. Đừng chọn kiểu trước khi xác định nhu cầu

Cùng một chuỗi `"PAID"` có thể đóng nhiều vai trò:

- Dữ liệu thô nhận từ HTTP hoặc CSV: cần **đọc và kiểm tra**.
- Trạng thái đơn hàng bên trong ứng dụng: thuộc **một tập trạng thái hợp lệ**.
- Một trạng thái có dữ liệu kèm theo như mã giao dịch: có thể cần **một cấu trúc riêng**.
- Một giá trị hệ thống ngoài tự do mở rộng: có thể cần **mô hình chấp nhận giá trị chưa biết**.

Vì vậy, bắt đầu bằng việc ghi rõ:

1. **Ý nghĩa:** dữ liệu diễn đạt điều gì trong miền nghiệp vụ?
2. **Bất biến:** những giá trị nào hợp lệ, những tổ hợp nào bị cấm?
3. **Hành vi:** quy tắc nào luôn đi kèm giá trị?
4. **Danh tính:** cần nhận diện một thực thể qua thời gian, hay hai giá trị giống nhau là tương đương?
5. **Vòng đời:** bộ giá trị có ổn định và thuộc quyền kiểm soát của ứng dụng không?
6. **Ranh giới:** dữ liệu đi qua API, database, message queue và hệ thống khác như thế nào?
7. **Chi phí:** tạo kiểu mới giúp giảm lỗi thật hay chỉ tạo thêm chuyển đổi?

Hai dữ liệu có cùng kiểu máy tính chưa chắc có cùng ý nghĩa nghiệp vụ. Ví dụ, `OrderId` và `CustomerId` đều có thể dùng `UUID` nhưng **không được hoán đổi cho nhau**.

## 3. Bảng quyết định nhanh

| Lựa chọn | Thường phù hợp khi | Ưu điểm | Rủi ro nếu lạm dụng |
| --- | --- | --- | --- |
| **Primitive**: `int`, `long`, `String`, `boolean` | Giá trị đơn giản, cục bộ, ít quy tắc, ngữ nghĩa rõ tại nơi sử dụng | Ít mã phụ trợ, dễ tích hợp thư viện | Caller phải tự nhớ đơn vị, tập giá trị, định dạng, bất biến |
| **Enum** | Tập lựa chọn **hữu hạn, có tên, tương đối ổn định** trong cùng một phiên bản ứng dụng | Khó truyền sai chuỗi, `switch` rõ nghĩa, có thể gắn thông tin | Dễ biến thành enum khổng lồ; khó xử lý giá trị mới từ hệ thống ngoài |
| **Value object** | Giá trị có bất biến, đơn vị, phép toán hoặc hành vi cần dùng nhất quán | Đóng gói kiểm tra, tạo API mang ngữ nghĩa; so sánh theo giá trị | Thêm kiểu/adapter và chi phí chuyển đổi; bất biến sai có thể cản nghiệp vụ |
| **Kiểu định danh chuyên biệt** | Nhiều ID cùng dạng máy tính nhưng thuộc thực thể khác nhau | Chặn truyền nhầm `OrderId` và `CustomerId` | Có thêm lớp bọc, chuyển đổi ở DB/API |
| **Record / parameter object** | Nhiều trường luôn đi cùng nhau tạo một khái niệm hoặc yêu cầu dữ liệu | Ít tham số rời, đặt tên nhóm dữ liệu | Có thể chỉ che giấu một danh sách tham số kém thiết kế |
| **Sealed hierarchy / algebraic data type** | Các trạng thái **có dữ liệu khác nhau**, cần biểu diễn tổ hợp hợp lệ | Giảm `null` và tổ hợp trạng thái vô nghĩa | Phức tạp hơn enum; cần xử lý thay đổi trạng thái và phiên bản |
| **Strategy / polymorphism** | Các biến thể **hành vi** phát triển độc lập, cùng một hợp đồng | Cô lập thuật toán hoặc chính sách | Tạo nhiều lớp không cần thiết khi chỉ có một lựa chọn đơn giản |
| **Entity / aggregate** | Đối tượng có **danh tính, vòng đời, thay đổi trạng thái** cần được quản lý | Bao bọc hành vi và bất biến xuyên thời gian | Không thích hợp để bọc mọi giá trị nhỏ |

Đây là **khung chọn giải pháp**. Không có quy tắc “cứ gặp hai `String` thì tạo value object” hoặc “tất cả status phải thành enum”.

## 4. Khi nên giữ primitive

Giữ kiểu nguyên thủy là quyết định có cơ sở khi:

- Dữ liệu chỉ sống trong một hàm ngắn và không vượt qua ranh giới trách nhiệm.
- Tên biến và ngữ cảnh đã làm rõ đơn vị; không có nhiều nơi cần xác thực cùng một điều kiện.
- Giá trị được truyền qua API kỹ thuật có hợp đồng riêng, chẳng hạn bộ đếm vòng lặp hoặc offset trang.
- Một abstraction mới không giúp chặn lỗi, giảm lặp logic hoặc dễ hiểu hơn.
- Một kiểu domain đã bao bọc dữ liệu ở ranh giới; bên trong thuật toán vẫn có thể dùng primitive cho phép toán.

Ví dụ:

```java
int countEligibleItems(List<Item> items) {
    int count = 0;

    for (Item item : items) {
        if (item.isEligible()) {
            count++;
        }
    }

    return count;
}
```

Ở đây `int count` là biến tạm có ngữ nghĩa rõ. Tạo `EligibleItemCounter` chỉ vì thấy `int` có thể làm tăng số thành phần mà không cải thiện rủi ro.

Ngược lại, một tham số công khai như `transfer(long amount)` dễ gây hiểu nhầm nếu các hệ thống liên kết dùng nhiều tiền tệ và đơn vị. **Cùng là `long`, nhưng trách nhiệm tại ranh giới khác nhau dẫn đến lựa chọn khác nhau.**

## 5. Khi nên dùng enum

**Enum** hữu ích khi ứng dụng sở hữu một tập lựa chọn có tên và có thể xác định trước.

Ví dụ, phương thức giao hàng có đúng ba tùy chọn theo hợp đồng hiện tại:

```java
enum ShippingMethod {
    STANDARD,
    EXPRESS,
    PICKUP
}

Quote quote(Order order, ShippingMethod method) {
    // Tính báo giá theo phương thức đã được chọn.
    // ...
    throw new UnsupportedOperationException("Minh họa");
}
```

So với `quote(order, "EXPRESS")`, enum giúp trình biên dịch ngăn một số chuỗi sai như `"EXRPESS"`. Danh sách các lựa chọn đọc được ngay tại định nghĩa.

### Enum hợp với trạng thái đơn giản

```java
enum PaymentStatus {
    PENDING,
    AUTHORIZED,
    CAPTURED,
    FAILED
}
```

Enum bảo đảm giá trị nội bộ thuộc tập đã khai báo, **nhưng không tự thực thi quy tắc chuyển trạng thái**. Ví dụ `FAILED → CAPTURED` có hợp lệ hay không cần căn cứ quy trình nghiệp vụ, không thể kết luận chỉ bằng enum.

Một nơi sở hữu chuyển trạng thái có thể bảo vệ bất biến:

```java
final class Payment {
    private PaymentStatus status = PaymentStatus.PENDING;

    void markAuthorized() {
        if (status != PaymentStatus.PENDING) {
            throw new IllegalStateException("Cannot authorize from " + status);
        }
        status = PaymentStatus.AUTHORIZED;
    }

    PaymentStatus status() {
        return status;
    }
}
```

Đây là một chuyển trạng thái **minh họa**, không phải trạng thái thanh toán chuẩn chung. Hệ thống thực có thể có retry, partial capture, refund và webhook bất đồng bộ.

### Khi enum chưa phải lựa chọn tốt

- **Danh mục mở:** đối tác có thể gửi loại trạng thái mới mà hệ thống chưa được triển khai.
- **Giá trị cấu hình bởi người dùng:** danh sách tên chiến dịch, vùng, nhãn tùy chỉnh thường không phải tập enum cố định.
- **Mỗi trạng thái đòi hỏi dữ liệu khác nhau:** ví dụ `Paid(transactionId)` và `Failed(reason)`, xem mục kiểu đa hình.
- **Nhiều chính sách thay đổi độc lập:** một enum có `switch` khổng lồ ở khắp ứng dụng có thể vẫn dẫn tới **Shotgun Surgery** khi thêm lựa chọn.

**Lưu ý về tích hợp:** không nên mặc định dùng `PaymentStatus.valueOf(raw)` cho dữ liệu ngoài. Giá trị mới hoặc cách viết khác từ bên ngoài có thể gây ngoại lệ ngoài dự kiến. Hãy định nghĩa cách parse, đối phó trạng thái chưa biết và cách lưu giá trị gốc theo hợp đồng tích hợp.

## 6. Khi nên dùng value object

**Value object (VO)** là đối tượng đại diện cho **một giá trị có ngữ nghĩa và quy tắc**, thường có các tính chất:

1. **Không có danh tính độc lập:** hai VO chứa giá trị tương đương được xem là tương đương theo mô hình.
2. **Bất biến:** khi tạo xong, giá trị hợp lệ không thay đổi; thao tác tạo ra VO mới.
3. **Tự bảo vệ điều kiện hợp lệ:** logic kiểm tra quan trọng không phải lặp ở nhiều caller.
4. **Hành vi gắn với giá trị:** ví dụ cộng tiền cùng đơn vị, kiểm tra miền giá trị, so sánh hoặc chuẩn hóa theo quy tắc được xác nhận.

Một VO thường giải quyết Primitive Obsession tốt khi dữ liệu xuất hiện ở **nhiều nơi cùng sử dụng một bất biến**.

### 6.1. Ví dụ: giá trị tiền có đơn vị rõ

Giả sử hệ thống lưu tiền ở **đơn vị nhỏ nhất** của từng đồng tiền. Mã nền tảng `long amount` không nói rõ đây là VND hay cent USD; phép cộng nhầm đơn vị có thể không bị trình biên dịch phát hiện.

Ta có thể mô hình hóa tiền bằng Java 17:

```java
import java.util.Objects;

enum CurrencyCode {
    VND,
    USD
}

record Money(CurrencyCode currency, long minorUnits) {
    Money {
        Objects.requireNonNull(currency, "currency");
    }

    Money plus(Money other) {
        Objects.requireNonNull(other, "other");

        if (currency != other.currency) {
            throw new IllegalArgumentException(
                "Cannot add different currencies"
            );
        }

        return new Money(
            currency,
            Math.addExact(minorUnits, other.minorUnits)
        );
    }
}
```

Cách dùng:

```java
Money shipping = new Money(CurrencyCode.VND, 30_000L);
Money product = new Money(CurrencyCode.VND, 500_000L);
Money total = product.plus(shipping); // VND, 530000 đơn vị nhỏ nhất

Money usd = new Money(CurrencyCode.USD, 1_500L); // 1500 cent = 15 USD
// product.plus(usd) sẽ ném IllegalArgumentException.
```

**Bất biến đã được đưa vào kiểu dữ liệu:** không thể cộng trực tiếp tiền thuộc hai tiền tệ khác nhau thông qua `plus()` mà không có bước chuyển đổi tỷ giá có chủ đích.

Đồng thời, `Money` này **chưa phải thư viện tiền tệ hoàn chỉnh**. Cần xác nhận:

- Một đồng tiền có bao nhiêu chữ số thập phân và đơn vị nhỏ nhất theo hợp đồng.
- Đọc/ghi giá trị từ API nào; có trả số tiền ở đơn vị lớn dưới dạng chuỗi thập phân không?
- Cách làm tròn khi chiết khấu, thuế, quy đổi.
- Dùng `long` có tràn khi tính tổng hoặc nhân hay không.
- Hệ thống có chấp nhận số âm (hoàn tiền, điều chỉnh) không?

Ví dụ **không cấm số âm** vì tiền âm có thể có nghĩa trong hoàn trả hoặc kế toán. Nếu nghiệp vụ yêu cầu “phí vận chuyển không âm”, có thể tạo **một kiểu hoặc bất biến chuyên biệt cho phí**, thay vì buộc mọi giá trị tiền đều không âm.

### 6.2. Kiểm tra tính đúng của ví dụ

Một số test JUnit 5 làm rõ hợp đồng:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class MoneyTest {
    @Test
    void addsAmountsInSameCurrency() {
        Money a = new Money(CurrencyCode.VND, 500_000L);
        Money b = new Money(CurrencyCode.VND, 30_000L);

        assertEquals(
            new Money(CurrencyCode.VND, 530_000L),
            a.plus(b)
        );
    }

    @Test
    void rejectsAdditionAcrossCurrencies() {
        Money vnd = new Money(CurrencyCode.VND, 1_000L);
        Money usd = new Money(CurrencyCode.USD, 1_000L);

        assertThrows(
            IllegalArgumentException.class,
            () -> vnd.plus(usd)
        );
    }

    @Test
    void rejectsOverflow() {
        Money max = new Money(CurrencyCode.VND, Long.MAX_VALUE);
        Money one = new Money(CurrencyCode.VND, 1L);

        assertThrows(
            ArithmeticException.class,
            () -> max.plus(one)
        );
    }
}
```

Test **không tự chứng minh** hệ thống đã xử lý đủ mọi quy tắc tài chính; nó chỉ kiểm tra những bất biến mà kiểu đang cam kết.

### 6.3. Value object không phải một “getter class” trống

Nếu chỉ tạo:

```java
record Amount(long value) {}
```

mà không biết `value` là đơn vị gì, thuộc phạm vi nào hoặc có quy tắc nào, ta có thể chỉ vừa bọc một primitive bằng thêm một lớp. VO hữu ích hơn khi **tên kiểu và hợp đồng** làm rõ điều trước đây phải nhớ bằng quy ước.

Tuy nhiên, ngay cả wrapper rất nhỏ cũng có thể có ích **nhờ an toàn kiểu**, ví dụ ngăn hai ID bị hoán đổi. Giá trị của một kiểu mới không nhất thiết nằm ở số dòng logic bên trong nó.

## 7. Kiểu định danh riêng: cùng cách biểu diễn, khác ý nghĩa

Giả sử cả `OrderId` và `CustomerId` đều là UUID. Một hàm nhận hai chuỗi hoặc hai UUID cùng kiểu có thể bị gọi sai thứ tự mà vẫn biên dịch:

```java
void linkOrderToCustomer(UUID orderId, UUID customerId);

// Một người có thể vô tình đảo hai tham số:
linkOrderToCustomer(customerUuid, orderUuid);
```

Có thể tạo kiểu nhận diện riêng:

```java
import java.util.Objects;
import java.util.UUID;

record OrderId(UUID value) {
    OrderId {
        Objects.requireNonNull(value, "order id");
    }
}

record CustomerId(UUID value) {
    CustomerId {
        Objects.requireNonNull(value, "customer id");
    }
}

void linkOrderToCustomer(OrderId orderId, CustomerId customerId) {
    // Logic liên kết theo ID đã được phân biệt bằng kiểu.
}
```

Giờ truyền `CustomerId` vào vị trí `OrderId` là **lỗi kiểu khi biên dịch**. Cách này đặc biệt đáng cân nhắc khi nhiều ID có chung biểu diễn, đi xuyên các service/repository hoặc thường bị nhầm.

**Giới hạn:** tạo ID wrapper không kiểm tra ID có tồn tại trong cơ sở dữ liệu hay người gọi có quyền truy cập. Đó là **quy tắc có ngữ cảnh**, cần kiểm tra ở tầng phù hợp.

## 8. Khi enum chưa đủ: mô hình hóa trạng thái bằng kiểu mang dữ liệu

Một trạng thái thanh toán đôi khi cần **dữ liệu khác nhau cho từng trường hợp**:

- Chờ xử lý: chưa có mã giao dịch.
- Thành công: cần mã giao dịch để đối soát.
- Thất bại: cần lý do hoặc mã lỗi.

Nếu dùng một enum kèm nhiều trường có thể null:

```java
record PaymentResult(
    PaymentStatus status,
    String transactionId,
    String failureReason
) {}
```

thì chương trình có thể biểu diễn một kết quả vô lý như `status=CAPTURED` nhưng không có `transactionId`, đồng thời lại có `failureReason`.

Với Java 17, có thể dùng sealed interface và record:

```java
import java.util.Objects;

sealed interface PaymentOutcome
    permits PaymentPending, PaymentCaptured, PaymentFailed {}

record PaymentPending() implements PaymentOutcome {}

record PaymentCaptured(String transactionId)
    implements PaymentOutcome {
    PaymentCaptured {
        Objects.requireNonNull(transactionId, "transactionId");
        if (transactionId.isBlank()) {
            throw new IllegalArgumentException("Blank transaction id");
        }
    }
}

record PaymentFailed(String reason)
    implements PaymentOutcome {
    PaymentFailed {
        Objects.requireNonNull(reason, "reason");
        if (reason.isBlank()) {
            throw new IllegalArgumentException("Blank failure reason");
        }
    }
}
```

Bằng cách này, kiểu `PaymentCaptured` **luôn đi kèm mã giao dịch không rỗng**, còn `PaymentFailed` luôn đi kèm lý do. Người tiêu thụ có thể xử lý từng biến thể tương ứng với dữ liệu sẵn có.

Điều này chỉ phù hợp khi các trường hợp và dữ liệu kèm theo là **khác biệt có ý nghĩa nghiệp vụ**. Nếu chỉ cần ba nhãn trạng thái đơn giản, enum có thể đủ, dễ lưu trữ và dễ hiểu hơn.

**Phân biệt quan trọng:** mô hình kết quả `PaymentOutcome` là **dữ liệu kết quả của một lần xử lý**; nó không tự thay thế cho entity `Payment` có danh tính, lịch sử và logic chuyển trạng thái.

## 9. Khi cần entity hoặc strategy thay vì value object

Primitive Obsession đôi khi che giấu một khái niệm không nên được giải quyết chỉ bằng record hoặc enum.

### 9.1. Entity cho đối tượng có danh tính và vòng đời

Một đơn hàng có thể đổi địa chỉ giao, trạng thái, dòng hàng hoặc lịch sử hoàn tiền nhưng vẫn là **cùng đơn hàng**. Vì vậy `Order` thường là **entity** có `OrderId`, thay vì xem toàn bộ đơn hàng là một VO chỉ so sánh từng trường.

Một `OrderId` là VO; đơn hàng mà nó nhận diện có **danh tính và vòng đời**. Việc gộp mọi thứ vào VO chỉ để “bỏ primitive” có thể phá vỡ mô hình miền.

### 9.2. Strategy cho hành vi thực sự thay đổi độc lập

Nếu các kiểu vận chuyển không chỉ khác một nhãn mà có các thuật toán tính phí, điều kiện áp dụng và đối tác riêng thường xuyên thay đổi, một enum với hàng chục nhánh `switch` có thể gây **Long Method** và **Shotgun Surgery**.

Có thể cân nhắc hợp đồng chính sách:

```java
interface ShippingFeePolicy {
    Money calculate(Shipment shipment);
}
```

Mỗi chiến lược phải có **lý do thay đổi riêng có thật**. Nếu chỉ có ba lựa chọn đơn giản với một bảng phí ổn định, thêm nhiều lớp Strategy có thể là quá mức.

### 9.3. Parameter object cho nhóm dữ liệu có cùng ý nghĩa

Ví dụ lời gọi:

```java
registerCustomer(name, street, city, district, postalCode, country);
```

có thể được cải thiện bằng `PostalAddress` nếu các trường **đi cùng nhau** và có quy tắc xác thực/hiển thị chung. Nhưng nếu nhét mọi tùy chọn của ứng dụng vào một `RequestOptions` khổng lồ, ta chỉ che giấu **Long Parameter List** mà chưa cải thiện trách nhiệm.

## 10. So sánh trực tiếp: cùng bài toán, nhiều thiết kế

Giả sử tính phí vận chuyển theo phương thức giao hàng và tổng giá trị đơn. Có nhiều cấp độ thiết kế:

### A. Primitive là đủ nếu phạm vi nhỏ và cố định

```java
long standardFeeVnd(long eligibleSubtotalVnd) {
    return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
}
```

Phù hợp trong một ví dụ cục bộ hoặc phạm vi được kiểm soát rõ. Nhưng nếu hàm được dùng công khai qua nhiều ngữ cảnh, cần xác định đơn vị, ngưỡng và điều kiện hợp lệ.

### B. Enum giúp định danh một lựa chọn

```java
enum DeliveryMode {
    STANDARD,
    EXPRESS
}
```

Giúp caller không phải truyền `"standard"` hay `"express"` tùy ý. Nhưng enum **không tự quyết định mức phí**, vì phí còn phụ thuộc vùng, thời điểm, tổng tiền và quy tắc hiện hành.

### C. Value object giúp bảo vệ giá trị và đơn vị

```java
record EligibleSubtotal(Money value) {
    EligibleSubtotal {
        if (value == null || value.minorUnits() < 0) {
            throw new IllegalArgumentException("Invalid subtotal");
        }
    }
}
```

Tên kiểu cho thấy **tổng tiền đủ điều kiện**, đồng thời cấm âm theo giả định nghiệp vụ. Đừng vội dùng kiểu này nếu `EligibleSubtotal` là kết quả tính toán có nhiều quy tắc phụ thuộc đơn và cần một service xác định; VO chỉ giữ bất biến của **giá trị**, không quyết định mọi thứ.

### D. Policy khi một quyết định có nơi sở hữu riêng

```java
interface DeliveryFeePolicy {
    Money calculate(
        EligibleSubtotal subtotal,
        DeliveryMode mode
    );
}
```

Hợp đồng trên hợp lý khi **tính phí giao hàng** là một trách nhiệm cần kiểm thử, cấu hình và thay đổi độc lập. Nó có thể trả về `Money` thay cho `long` để tránh nhầm đơn vị.

**Kết luận từ ví dụ:** không phải bốn cách trên cạnh tranh để chọn “cái tốt nhất”. Chúng giải quyết **những câu hỏi khác nhau**: biểu diễn giá trị, lựa chọn hợp lệ, bất biến và nơi ra quyết định.

## 11. Ranh giới giữa dữ liệu ngoài và mô hình miền

Dữ liệu từ HTTP, database, queue hoặc file có thể bắt đầu là primitive. Điều này bình thường; vấn đề là **để dữ liệu chưa được kiểm chứng chảy xuyên qua mọi tầng**.

Ví dụ luồng nạp đơn hàng:

```mermaid
flowchart TD
    A["HTTP / JSON: orderId, currency, amount, status"] --> B["Parse và kiểm tra dữ liệu đầu vào"]
    B --> C["OrderId, Money, PaymentOutcome / enum phù hợp"]
    C --> D["Domain logic: bất biến và chính sách"]
    D --> E["Kết quả nghiệp vụ có kiểu rõ"]
    E --> F["Mapper: JSON / DB / Event"]
```

Tại ranh giới:

1. **Parse cú pháp:** chuỗi UUID hợp lệ không, trường bắt buộc có mặt không?
2. **Xác nhận ý nghĩa:** số tiền dùng đơn vị nào, tiền tệ được hỗ trợ không, trạng thái có hợp lệ trong ngữ cảnh không?
3. **Xây dựng mô hình miền:** tạo enum, VO, entity hoặc kết quả có kiểu rõ.
4. **Xuất dữ liệu:** ánh xạ mô hình về API/DB theo hợp đồng của hệ thống ngoài.

Tránh việc mỗi controller, repository, email template và service tự diễn giải cùng một chuỗi trạng thái theo cách khác nhau.

### Cần thiết kế cho dữ liệu chưa biết

Ví dụ một đối tác gửi trạng thái mới `"REVIEW_REQUIRED"` mà phiên bản ứng dụng hiện tại chưa biết. Nếu parse ngay thành enum bằng `valueOf()` và thất bại, hệ thống cần biết **có được từ chối, giữ nguyên dữ liệu gốc, đưa vào hàng đợi hay báo lỗi rõ ràng**.

Không có lựa chọn chung cho mọi tích hợp. Hãy xác định yêu cầu tương thích, khả năng mở rộng và hậu quả của việc “đoán” trạng thái. Không nên chuyển trạng thái lạ thành `FAILED` hoặc `PENDING` nếu điều đó làm sai sự thật nghiệp vụ.

## 12. Bằng chứng nào cho thấy primitive thực sự đang gây hại?

Đừng tạo value object chỉ theo sở thích. Hãy có **giả thuyết kiểm chứng được**:

> “Nhiều nơi nhận `String status` và tự so sánh các giá trị trạng thái. Khi thêm trạng thái mới, nhóm phải sửa nhiều nhánh; có lỗi do viết sai chuỗi. Tôi sẽ xem caller, test các giá trị hợp lệ và lịch sử thay đổi trước khi chọn enum hoặc mô hình trạng thái khác.”

### 12.1. Đọc mã

- Tìm **magic strings/numbers** như `"PAID"`, `"VND"`, `500_000L` và nơi chúng được dùng để ra quyết định.
- Xác định các phương thức nhận nhiều tham số cùng kiểu, có thể bị đảo vị trí: `String customerId, String orderId`.
- Đọc caller để xem **bất biến nào phải được ghi nhớ** trước mỗi lời gọi.
- Tìm các nhánh kiểm tra cùng điều kiện ở nhiều lớp; đó có thể là **Duplicate Code ở mức quy tắc**.
- Xem phương thức có thường lấy dữ liệu thô từ một đối tượng khác để xử lý thay quy tắc của nó không (**Feature Envy**).
- Tìm nơi có tham số dạng `boolean isX` điều khiển những hành vi khác nhau, có thể liên quan đến **Long Parameter List**.

### 12.2. Đọc test

Các câu hỏi hữu ích:

- Khi truyền **ID sai loại** thì trình biên dịch hoặc test phát hiện ở đâu?
- Khi gửi **trạng thái lạ**, hệ thống xử lý có theo hợp đồng không?
- Khi tính tiền **khác đơn vị**, phép toán có từ chối hoặc quy đổi minh bạch không?
- Các trường hợp **null, rỗng, âm, quá lớn, tràn số** được xử lý ở đâu?
- Khi refactor, các giá trị được serialize/deserialize và đọc lại từ database có còn nhất quán không?

Test thành công cho vài đầu vào **không chứng minh** mô hình kiểu mới là đủ: còn ranh giới hệ thống, backward compatibility và lỗi thao tác trên dữ liệu lịch sử.

### 12.3. Đọc lịch sử thay đổi

Với các commit hoặc PR gần đây, xem:

- Một yêu cầu mới có buộc sửa **nhiều chuỗi/hằng số tương tự** không?
- Có bug do đảo tham số, nhầm đơn vị, sai định dạng hay thiếu nhánh trạng thái không?
- Khi thêm một loại trạng thái, các nơi nào thực sự cần thay đổi do **cùng quyết định nghiệp vụ**?
- Có hai chính sách chỉ **trùng số** nhưng thay đổi độc lập không? Nếu có, việc gộp chung một hằng số sẽ tạo phụ thuộc giả.

Một commit có nhiều file thay đổi không tự động là **Shotgun Surgery**. Cần xem **vì sao** các file đổi, không chỉ đếm chúng.

### 12.4. Dùng chỉ số có điều kiện

| Tín hiệu/chỉ số | Có thể hỗ trợ điều tra | Chưa đủ để kết luận |
| --- | --- | --- |
| Số lần lặp magic string/number | Quy tắc có thể bị rải rác | Các giá trị trùng nhau có thể thuộc chính sách độc lập |
| Nhiều tham số cùng kiểu | Nguy cơ truyền sai vị trí, thiếu ngữ nghĩa | Các tham số có thể rõ và ổn định trong phạm vi cục bộ |
| Số chỗ phải kiểm tra cùng bất biến | Logic xác thực có thể nên nằm ở kiểu/biên chung | Các biên có thể có điều kiện kiểm tra khác nhau có chủ đích |
| Số `switch` theo chuỗi trạng thái | Có thể cần enum hoặc nơi sở hữu hành vi | Không phải mọi `switch` đều sai; có thể là mapping cần thiết |
| Co-change và lỗi hồi quy | Thấy chi phí thay đổi thực tế | Chịu ảnh hưởng cách commit, lịch sử và quy trình nhóm |
| Số lớp/value object mới | Mức mở rộng mô hình | **Không phải chỉ số chất lượng**; nhiều lớp hơn chưa chắc tốt hơn |

## 13. Những đánh đổi cần kiểm tra trước khi chọn kiểu

### 13.1. Tính bất biến có đúng phạm vi không?

Một value object phải bảo vệ **bất biến chắc chắn thuộc về giá trị**. Ví dụ `Money.plus()` không nên cộng khác tiền tệ một cách ngầm định.

Nhưng điều kiện “khách hàng không được đặt đơn âm tiền” có thể thuộc **hợp đồng đặt hàng**, không phải mọi giá trị `Money`: hoàn tiền và điều chỉnh kế toán đôi khi cần số âm. Đặt bất biến quá rộng sẽ buộc hệ thống né kiểu và tạo đường tắt nguy hiểm.

### 13.2. Kiểu có phản ánh một khái niệm thực không?

Tên `StringWrapper` hoặc `DataObject` hiếm khi giúp hiểu miền. Tên `OrderId`, `Money`, `EmailAddress` hoặc `ShippingFee` có giá trị khi chúng thực sự đại diện những khái niệm ổn định.

Tuy nhiên, không cần tạo `EligibleSubtotalV2`, `ValidMoneyHolder` và `SafePriceBox` nếu cùng một hợp đồng có thể được diễn đạt bởi một kiểu rõ.

### 13.3. Chi phí tương thích, serialization và ORM

Từ `String` sang enum hoặc VO có thể ảnh hưởng:

- JSON API: hình dạng request/response.
- DB column và migration: mã trạng thái, kiểu tiền, cách lưu đơn vị.
- Message/event đã phát hành: consumer cũ có đọc được không?
- ORM/serializer: có cần converter hoặc adapter?
- Code ngoài module: có caller đang dùng signature cũ không?
- Cấu hình và test fixture: có dữ liệu không hợp lệ theo bất biến mới không?

Với Java, có thể giữ kiểu miền mạnh trong core nhưng chuyển đổi sang primitive trong **DTO/adapter**. Điều này không làm mất lợi ích của VO nếu quá trình chuyển đổi được tập trung và kiểm tra.

### 13.4. Phức tạp và hiệu năng

Nhiều đối tượng nhỏ có thể làm tăng cấp phát bộ nhớ hoặc chi phí ánh xạ tại các luồng dữ liệu lớn. Ngược lại, lỗi nhầm đơn vị hoặc cập nhật chính sách nhiều nơi có thể có chi phí lớn hơn nhiều.

**Không đoán hiệu năng theo số lớp.** Với đường xử lý nhạy hiệu năng, cần đo thực tế trước/sau trong điều kiện đại diện; giữ primitive trong vòng lặp cục bộ không mâu thuẫn với việc có VO tại ranh giới nghiệp vụ.

## 14. Quy trình refactoring theo nhu cầu

Một quy trình thực dụng để cải thiện Primitive Obsession:

1. **Chọn một trường hợp có rủi ro cụ thể.** Ví dụ tiền tệ bị nhầm đơn vị, trạng thái thanh toán bị so sánh bằng chuỗi ở nhiều nơi, hoặc ID bị đảo.
2. **Ghi ý nghĩa và bất biến.** Thu thập yêu cầu nghiệp vụ, nơi ra quyết định và các giá trị cần tương thích.
3. **Phân loại nhu cầu.** Cần tập nhãn hữu hạn (enum), giá trị có bất biến/hành vi (VO), danh tính (typed ID/entity), dữ liệu khác theo trạng thái (sealed type), hay biến thể thuật toán (strategy)?
4. **Bảo vệ hợp đồng.** Test bất biến, tình huống biên, mapping dữ liệu ngoài, trạng thái chưa biết và tương tác quan trọng.
5. **Đổi từ ranh giới phù hợp.** Thêm kiểu và adapter nhỏ; chuyển dần các caller có liên quan, tránh sửa quá rộng cùng lúc.
6. **Xóa logic trùng được thay thế.** Khi quy tắc đã có nơi sở hữu, loại kiểm tra/công thức cũ có cùng ý nghĩa nếu test bảo vệ và không có caller phụ thuộc.
7. **Đọc lại tác động.** API có rõ hơn không? Một thay đổi chính sách còn phải sửa nhiều nơi không? Có tạo thêm wrapper khó hiểu không?
8. **Dừng khi lợi ích đã đạt.** Nếu phần còn lại chỉ là các biến cục bộ đơn giản, không cần “bọc hết primitive”.

```mermaid
flowchart TD
    A["Gặp primitive được dùng nhiều nơi"] --> B{"Có bất biến hoặc ngữ nghĩa nghiệp vụ cần bảo vệ?"}
    B -->|Không| C["Giữ primitive, đặt tên rõ"]
    B -->|Có| D{"Có danh sách giá trị hữu hạn và ổn định?"}
    D -->|Có| E["Cân nhắc enum"]
    D -->|Không| F{"Giá trị có quy tắc hoặc đơn vị riêng?"}
    F -->|Có| G["Cân nhắc value object / typed ID"]
    F -->|Không| H{"Các trạng thái có dữ liệu khác nhau?"}
    H -->|Có| I["Cân nhắc sealed hierarchy"]
    H -->|Không| J["Xem entity, policy, strategy hoặc giữ primitive"]
    E --> K["Kiểm chứng bằng test, caller, lịch sử, tích hợp"]
    G --> K
    I --> K
    J --> K
    C --> K
    K --> L["Đánh giá lợi ích, chi phí và điểm dừng"]
```

Sơ đồ là **gợi ý suy nghĩ**, không phải thuật toán tự động chọn kiểu. Có trường hợp vừa cần enum cho nhãn, vừa cần VO cho giá trị và một entity quản lý vòng đời.

## 15. Các sai lầm thường gặp

1. **“Primitive Obsession nghĩa là tuyệt đối không dùng `String`/`int`.”** Primitive vẫn phù hợp cho dữ liệu đơn giản, biến cục bộ và ranh giới kỹ thuật.
2. **“Enum luôn tốt hơn chuỗi.”** Với danh mục mở từ đối tác, enum đóng có thể làm hỏng tích hợp khi có giá trị mới.
3. **“Value object chỉ là wrapper.”** Giá trị của VO nằm ở ngữ nghĩa, bất biến, equality và hành vi cần nhất quán.
4. **“Bọc `Money` xong là an toàn tiền tệ.”** Phải xác nhận đơn vị nhỏ nhất, làm tròn, tràn số, quy đổi và giao dịch âm.
5. **“Thêm enum là có luôn state machine.”** Quy tắc chuyển trạng thái và quyền thực hiện cần nơi bảo vệ phù hợp.
6. **“Gộp mọi trường vào một parameter object.”** Nếu trường thuộc nhiều trách nhiệm, đối tượng lớn chỉ che giấu Long Parameter List.
7. **“Mỗi trạng thái cần một class Strategy.”** Strategy là cho **hành vi thay đổi**, không phải cho mọi nhãn dữ liệu.
8. **“Mọi bản sao cùng giá trị đều là một quy tắc.”** Hai chính sách độc lập có thể tình cờ có cùng hằng số hôm nay.
9. **“Có kiểu mới thì có thể bỏ test tích hợp.”** Serialization, DB, API và quy trình nghiệp vụ vẫn có rủi ro.
10. **“Càng nhiều kiểu riêng càng sạch.”** Kiểu mới chỉ đáng thêm nếu tên, hợp đồng hoặc khả năng ngăn lỗi mang lại giá trị rõ.

## 16. Bài tập vận dụng

### Tình huống A: trạng thái giao hàng

Một API nội bộ truyền `String shipmentStatus` với các giá trị `"CREATED"`, `"IN_TRANSIT"`, `"DELIVERED"`. Nhóm nhiều lần viết sai tên và quên xử lý trạng thái mới.

Hãy trả lời:

1. Trường hợp này có phù hợp với enum không? Điều kiện nào cần xác nhận?
2. Nếu trạng thái do đối tác ngoài gửi và có thể thêm giá trị bất kỳ, cần làm gì khi parse trạng thái chưa biết?
3. Ai sở hữu quy tắc chuyển từ `CREATED` sang `IN_TRANSIT` và `DELIVERED`?
4. Test nào giúp kiểm tra dữ liệu API/DB và các nhánh có trạng thái mới?

### Tình huống B: hai giá trị long

Một hàm `charge(long amount, long accountId)` thường bị gọi nhầm `accountId` vào vị trí `amount`. Tiền có lúc được gửi bằng VND, có lúc bằng cent.

Hãy trả lời:

1. Nên cân nhắc `Money` và `AccountId` hay chỉ cần đổi tên tham số?
2. Bất biến nào thuộc `Money`, bất biến nào thuộc giao dịch?
3. Có phải mọi phép tính nội bộ đều cần dùng object, hay có thể giữ primitive bên trong thuật toán?
4. Test nào chứng minh không thể cộng nhầm tiền tệ và không âm thầm tràn số?

### Tình huống C: kết quả thanh toán

Hệ thống lưu `status`, `transactionId` và `errorReason`. Nhiều bản ghi có `status="SUCCESS"` nhưng không có `transactionId`; một số bản ghi thất bại lại có cả hai trường thông tin.

Hãy trả lời:

1. Enum + các trường nullable có đủ bảo đảm bất biến không?
2. Khi nào nên chọn sealed type có dữ liệu kèm từng trạng thái?
3. Khi nào dữ liệu này là **kết quả xử lý một lần**, khi nào là **thực thể thanh toán** có danh tính và lịch sử?
4. Làm sao chuyển dữ liệu lịch sử không hợp lệ mà không làm mất bằng chứng hoặc tự ý đoán nghĩa?

### Bài tập tổng hợp: đánh giá thay đổi

Trước khi sửa một đoạn mã chứa `String orderId`, `String status`, `long amount` và `boolean vip`, hãy lập bảng:

| Trường | Ý nghĩa cần xác nhận | Kiểu cân nhắc | Bằng chứng phải có |
| --- | --- | --- | --- |
| `orderId` | Định danh đơn hàng; có thể trùng dạng với ID khác | `OrderId` | Caller, lỗi đảo ID, hợp đồng API |
| `status` | Danh mục đóng hay mở; có dữ liệu riêng theo trạng thái? | Enum hoặc sealed type | Quy tắc chuyển trạng thái, dữ liệu đối tác |
| `amount` | Đơn vị và tiền tệ; âm/tràn/làm tròn | `Money` hoặc kiểu giá trị phù hợp | Test tính toán, dữ liệu lịch sử |
| `vip` | Trạng thái Boolean hay chính sách hội viên có nhiều cấp? | Giữ Boolean, enum hoặc một domain type | Bối cảnh nghiệp vụ và khả năng thay đổi |

Sau đó chọn **một thay đổi nhỏ đáng làm nhất**, nêu bằng chứng ủng hộ, phản chứng và cách test. Không cần chuyển đổi cả bốn trường nếu chỉ một trường đang gây rủi ro bảo trì đáng kể.

## Ghi nhớ

**Primitive Obsession cần được giải quyết bằng mô hình phù hợp với nhu cầu, không bằng số lượng wrapper.** Giữ primitive cho giá trị đơn giản; chọn enum cho tập lựa chọn có tên và ổn định; chọn value object cho ngữ nghĩa, bất biến và phép toán cần dùng nhất quán; dùng kiểu định danh, sealed type, entity hoặc strategy khi chúng thực sự biểu diễn khác biệt quan trọng. Hãy kiểm chứng bằng ngữ cảnh, test, lịch sử và chỉ số, rồi refactor đủ để giảm lỗi và làm rõ trách nhiệm.
