# Kiểm chứng trường hợp chỉ cần một phần dữ liệu sau khi gom nhóm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **Data Clumps (cụm dữ liệu)** thường dẫn tới kỹ thuật **Introduce Parameter Object / Extract Value Object**, nhưng **gom nhóm không phải đích đến cuối cùng**.
- Nhận diện tình huống một phương thức nhận **cả đối tượng lớn** trong khi chỉ thực sự cần **một tập trường nhỏ**, và giải thích rủi ro về coupling, xác thực và khả năng bảo trì.
- Phân biệt **dùng một phần của đối tượng là hợp lý** với **nhóm dữ liệu thiếu gắn kết hoặc chữ ký hàm quá rộng**.
- Kiểm chứng nghi vấn qua **ý nghĩa nghiệp vụ, caller, ma trận trường được dùng, test, lịch sử thay đổi và chỉ số**.
- Quyết định khi nào nên **giữ nguyên đối tượng, truyền một value object nhỏ hơn, tách đối tượng con, tạo projection hoặc chuyển hành vi về nơi sở hữu**, thay vì tiếp tục chia nhỏ máy móc.

## 1. Data Clumps là gì, và điều gì xảy ra sau khi gom nhóm?

**Data Clumps** là code smell khi một nhóm dữ liệu thường xuyên xuất hiện cùng nhau ở nhiều vị trí: danh sách tham số, trường của các lớp, cấu trúc trao đổi dữ liệu hoặc giá trị trả về.

Ví dụ, các phương thức khác nhau liên tục truyền sáu trường của một lần giao hàng:

```java
createShipment(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
);

printShippingLabel(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
);
```

Ở đây, các trường gợi ý một khái niệm miền: **thông tin giao hàng**. Lặp đi lặp lại sáu tham số khiến caller dễ đảo vị trí các chuỗi, quy tắc xác thực có thể bị rải rác và chữ ký của nhiều phương thức phải đổi đồng thời khi thêm một trường.

Một cải thiện có thể là tạo đối tượng tổng hợp:

```java
record DeliveryDetails(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
) {}
```

Sau đó:

```java
createShipment(DeliveryDetails details);
printShippingLabel(DeliveryDetails details);
```

Chữ ký ngắn hơn, dữ liệu có tên chung và việc truyền nhầm thứ tự giảm đi ở các caller dùng đối tượng. Tuy nhiên, người thiết kế cần tiếp tục hỏi:

> **Mỗi nơi nhận `DeliveryDetails` có thực sự cần cùng một khái niệm, hay chỉ cần vài trường của nó?**

Một phương thức tính phí có thể chỉ cần `provinceCode` và `districtCode`. Nếu vẫn buộc caller tạo đầy đủ tên, điện thoại và ghi chú để tính phí, việc gom nhóm có thể đã **chuyển gánh nặng từ danh sách tham số dài sang phụ thuộc vào đối tượng quá rộng**.

Điều đó **không chứng minh** `DeliveryDetails` là một đối tượng sai. Có thể đối tượng phù hợp với quy trình giao hàng tổng thể, nhưng **không phù hợp với mọi phương thức con**.

## 2. “Chỉ cần một phần dữ liệu” là một tín hiệu, chưa phải kết luận

Trong mã, ta có thể thấy:

```java
long calculateShippingFee(DeliveryDetails details) {
    String province = details.provinceCode();
    String district = details.districtCode();

    // Tính phí theo vùng giao hàng.
    // ...
    return 0L; // Mã minh họa.
}
```

Phương thức đọc **2 trong 6 trường**. Điều này gợi ra hai cách giải thích khác nhau.

**Giải thích A — chữ ký quá rộng:** quy tắc tính phí chỉ phụ thuộc vùng giao hàng; yêu cầu đối tượng có cả tên và số điện thoại khiến hàm biết nhiều hơn mức cần thiết. Có thể nên truyền một kiểu nhỏ như `ShippingRegion`.

**Giải thích B — vẫn là trừu tượng hợp lý:** `DeliveryDetails` là đầu vào chính của một use case hoàn chỉnh; phương thức đang thực hiện một bước nhỏ nhưng cố ý nhận toàn bộ giá trị vì hợp đồng nghiệp vụ hoặc một bất biến cần được bảo đảm ở nơi khác. Việc chỉ đọc hai trường trong hiện trạng không đủ để bác bỏ thiết kế.

Cần xem **trách nhiệm thực sự, tính gắn kết của dữ liệu, nơi gọi hàm và điều kiện hợp lệ**, không chỉ đếm số getter.

### Các câu hỏi quyết định

1. Hai trường được sử dụng có hình thành **một khái niệm độc lập, có tên và bất biến riêng** không?
2. Phương thức có cần biết thông tin còn lại để **đúng nghiệp vụ**, dù không truy cập trực tiếp không?
3. Caller có phải **tự tạo dữ liệu thừa hoặc giả** chỉ để gọi hàm không?
4. Nếu thay đổi tên hoặc số điện thoại, logic tính phí có cần thay đổi hoặc test lại không?
5. Nếu tách kiểu nhỏ hơn, có bị **nhân đôi thông tin**, mất bất biến hoặc phát sinh nhiều thao tác chuyển đổi khó hiểu không?

Câu trả lời phụ thuộc ngữ cảnh của hệ thống.

## 3. Ma trận sử dụng trường: nhìn rõ trách nhiệm của từng consumer

Sau khi có đối tượng tổng hợp, nên tìm tất cả nơi nhận đối tượng đó và xem **trường nào thực sự được dùng để đưa ra quyết định**.

Ví dụ giả định:

| Consumer / hành động | Tên người nhận | Điện thoại | Đường/phố | Tỉnh | Quận/huyện | Ghi chú |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Tạo phiếu giao hàng | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| In nhãn giao hàng | ✓ | ✓ | ✓ | ✓ | ✓ |  |
| Tính phí vận chuyển |  |  |  | ✓ | ✓ |  |
| Gửi thông báo giao hàng | ✓ | ✓ |  |  |  |  |
| Lập kế hoạch tuyến giao |  |  | ✓ | ✓ | ✓ |  |

Ma trận là **dữ liệu minh họa**, không phải kết quả đã đo từ một repository. Dấu ✓ chỉ mô tả trường consumer cần để thực hiện trách nhiệm đã nêu, không phải mọi trường được đọc bởi công cụ hoặc logger.

Các nhóm tự nhiên có thể xuất hiện:

- **RecipientContact:** tên và điện thoại của người nhận.
- **ShippingRegion:** tỉnh và quận/huyện dùng để xác định vùng giao hàng.
- **DeliveryAddress:** địa chỉ chi tiết, trong đó có vùng giao hàng.
- **DeliveryDetails:** đối tượng hợp thành phục vụ use case tạo đơn giao hàng.

Một hệ thống có thể giữ `DeliveryDetails` **ở ranh giới của use case**, đồng thời cho hàm tính phí nhận `ShippingRegion`. Đây là cách sử dụng **các mức trừu tượng khác nhau**; không cần chọn một trong hai kiểu cho toàn bộ codebase.

### Phân biệt trường “được đọc” và trường “cần thiết”

Một phương thức có thể đọc `details.recipientPhone()` chỉ để ghi log, không phải để tính phí. Nếu dựa duy nhất vào số getter, ta có thể kết luận nhầm rằng điện thoại là dữ liệu đầu vào bắt buộc của thuật toán.

Ngược lại, một phương thức không đọc trực tiếp tên người nhận nhưng có thể phụ thuộc vào việc `DeliveryDetails` đã được **kiểm chứng tính hợp lệ ở bước trước**. Cần xác nhận xem tính hợp lệ đó có thực sự là điều kiện cho tính phí hay chỉ là điều kiện hoàn tất đơn hàng.

Vì vậy, ma trận cần được diễn giải cùng **hợp đồng nghiệp vụ và luồng dữ liệu**.

## 4. Ví dụ xuyên suốt: tính phí chỉ cần vùng giao hàng

Giả sử chính sách minh họa:

- Đơn có **tổng tiền đủ điều kiện từ 500.000đ** được miễn phí vận chuyển.
- Nếu chưa đạt ngưỡng, giao trong vùng **P1/D1** có phí **20.000đ**.
- Các vùng khác có phí **35.000đ**.
- `P1` và `D1` là **mã giả định của bài học**, không phản ánh địa danh hay biểu phí thực tế.

Phần quyết định mức phí chỉ cần **vùng giao hàng** và **tổng tiền đủ điều kiện**. Tên, số điện thoại và ghi chú vẫn quan trọng với quy trình giao hàng, nhưng không tham gia quyết định này.

### 4.1. Sau bước gom nhóm ban đầu: hàm tính phí nhận toàn bộ dữ liệu

```java
record DeliveryDetails(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
) {}

final class ShippingFeePolicy {
    long feeVnd(DeliveryDetails details, long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd >= 500_000L) {
            return 0L;
        }

        boolean local = details.provinceCode().equals("P1")
            && details.districtCode().equals("D1");

        return local ? 20_000L : 35_000L;
    }
}
```

Phương thức có thể **cho kết quả đúng** với những test đơn giản, nhưng chữ ký của nó gợi ý một phạm vi phụ thuộc lớn hơn nhu cầu thực tế.

Ví dụ caller chỉ biết vùng giao hàng từ mã bưu chính hoặc bộ chọn khu vực vẫn phải xây dựng một `DeliveryDetails` với các trường không liên quan. Nếu nhóm sử dụng `null` hoặc chuỗi giả để lấp chỗ trống, đối tượng tổng hợp đã trở thành một **rào cản không cần thiết** và có thể làm yếu khả năng kiểm chứng dữ liệu.

**Không nên sửa bằng cách bỏ hết xác thực của `DeliveryDetails`.** Cần xem liệu hàm tính phí có nên nhận một hợp đồng đầu vào **hẹp hơn** hay không.

### 4.2. Phân tích nguồn sở hữu dữ liệu

Ta có thể phân chia:

```mermaid
flowchart TD
    A["DeliveryDetails: thông tin giao hàng"] --> B["RecipientContact: người nhận"]
    A --> C["DeliveryAddress: địa chỉ"]
    A --> D["DeliveryNote: ghi chú nếu cần"]
    C --> E["ShippingRegion: tỉnh + quận/huyện"]
    E --> F["ShippingFeePolicy: tính phí"]
    B --> G["Thông báo / liên hệ"]
    C --> H["Tạo nhãn / lập tuyến"]
```

Sơ đồ là một **mô hình tham khảo**. Trong hệ thống thật, mã vùng có thể được định nghĩa bằng mã bưu chính, tuyến vận tải, đối tác giao hàng hoặc chính sách vùng phức tạp hơn. Đừng đồng nhất tỉnh/quận với một `ShippingRegion` nếu nghiệp vụ không sử dụng chúng như một khái niệm thống nhất.

### 4.3. Tạo kiểu nhỏ theo một khái niệm có thật

Một `ShippingRegion` có thể bao bọc hai mã khu vực và bất biến cơ bản:

```java
import java.util.Objects;

record ShippingRegion(String provinceCode, String districtCode) {
    ShippingRegion {
        Objects.requireNonNull(provinceCode, "provinceCode");
        Objects.requireNonNull(districtCode, "districtCode");

        if (provinceCode.isBlank() || districtCode.isBlank()) {
            throw new IllegalArgumentException("Region codes must not be blank");
        }
    }
}
```

Ý nghĩa: một vùng dùng để định giá giao hàng được xác định bằng **cặp mã**, không phải hai chuỗi tùy ý rải trong nhiều hàm. Đây là **value object** nếu cặp mã có ý nghĩa ổn định và so sánh theo giá trị.

Nó không tự kiểm tra được rằng mã quận thực sự thuộc tỉnh: điều kiện đó có thể cần dữ liệu tra cứu từ dịch vụ khu vực hoặc danh mục phiên bản. Không nên tuyên bố bất biến đã đủ chỉ vì cả hai chuỗi đều không rỗng.

### 4.4. Giữ đối tượng tổng hợp cho nơi thực sự cần cả thông tin

Có thể tổ chức bằng những kiểu rõ trách nhiệm:

```java
import java.util.Objects;

record RecipientContact(String name, String phone) {
    RecipientContact {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(phone, "phone");
        if (name.isBlank() || phone.isBlank()) {
            throw new IllegalArgumentException("Recipient contact is incomplete");
        }
    }
}

record DeliveryAddress(String street, ShippingRegion region) {
    DeliveryAddress {
        Objects.requireNonNull(street, "street");
        Objects.requireNonNull(region, "region");
        if (street.isBlank()) {
            throw new IllegalArgumentException("Street must not be blank");
        }
    }
}

record DeliveryDetails(
    RecipientContact recipient,
    DeliveryAddress address,
    String note
) {
    DeliveryDetails {
        Objects.requireNonNull(recipient, "recipient");
        Objects.requireNonNull(address, "address");
        Objects.requireNonNull(note, "note");
    }
}
```

Cấu trúc này giữ **toàn bộ dữ liệu giao hàng ở ranh giới use case**, đồng thời cung cấp các khái niệm nhỏ hơn cho đúng nơi cần dùng. Không cần tạo một record cho `note` nếu ghi chú đơn giản chưa có bất biến hay vòng đời riêng.

**Đánh đổi:** việc thêm kiểu chỉ đáng làm nếu tên và bất biến đó thực sự giúp caller hiểu đúng. Nếu thực tế chỉ có một vùng mã đơn giản và không tồn tại khái niệm “tỉnh + quận”, việc thêm `ShippingRegion` có thể tạo abstraction giả. Hãy xác nhận bằng dữ liệu và các tình huống sử dụng.

### 4.5. Thu hẹp chữ ký của hàm tính phí

Phương thức tính phí có thể nhận đúng các khái niệm cần thiết:

```java
import java.util.Objects;

final class ShippingFeePolicy {
    long feeVnd(ShippingRegion region, long eligibleSubtotalVnd) {
        Objects.requireNonNull(region, "region");

        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (eligibleSubtotalVnd >= 500_000L) {
            return 0L;
        }

        boolean local = region.provinceCode().equals("P1")
            && region.districtCode().equals("D1");

        return local ? 20_000L : 35_000L;
    }
}
```

Trong use case tạo đơn, caller lấy vùng từ đối tượng đã được kiểm chứng:

```java
long shippingFee = policy.feeVnd(
    details.address().region(),
    eligibleSubtotalVnd
);
```

Một use case **chỉ báo giá theo vùng** có thể tạo `ShippingRegion` trực tiếp mà không cần tạo tên và số điện thoại giả. Một use case **giao hàng thật** vẫn nhận `DeliveryDetails` để bảo vệ các thông tin cần cho giao nhận.

Cấu trúc này giảm **phụ thuộc không cần thiết**: thuật toán tính phí không cần biết dữ liệu người nhận, nhãn in hoặc ghi chú.

### 4.6. Hành vi sau refactor phải được kiểm chứng

Việc thu hẹp chữ ký là refactoring nếu **giữ nguyên quy tắc và kết quả quan sát được** đối với đầu vào hợp lệ. Trong ví dụ này, chính sách `P1/D1` và ngưỡng 500.000đ không đổi.

Khi mã thật có kiểm tra quyền, địa chỉ, giao dịch hoặc nguồn tính `eligibleSubtotalVnd`, cần bảo đảm các kiểm tra bắt buộc vẫn diễn ra **ở đúng ranh giới**. Không được vô tình cho phép đặt hàng với địa chỉ thiếu thông tin chỉ vì riêng hàm tính phí đã chấp nhận vùng.

## 5. Test giúp chứng minh lợi ích của chữ ký hẹp hơn

Một lợi ích có thể kiểm chứng là **khả năng test chính sách độc lập**: test tính phí không cần dựng đối tượng chứa tên, điện thoại và ghi chú.

Ví dụ JUnit 5 cho `ShippingFeePolicy` ở mục 4:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void appliesLocalFeeBelowThreshold() {
        ShippingRegion local = new ShippingRegion("P1", "D1");

        assertEquals(20_000L, policy.feeVnd(local, 499_999L));
    }

    @Test
    void appliesOtherRegionFeeBelowThreshold() {
        ShippingRegion other = new ShippingRegion("P2", "D9");

        assertEquals(35_000L, policy.feeVnd(other, 499_999L));
    }

    @Test
    void waivesFeeAtThresholdRegardlessOfRegion() {
        ShippingRegion other = new ShippingRegion("P2", "D9");

        assertEquals(0L, policy.feeVnd(other, 500_000L));
    }

    @Test
    void rejectsInvalidRegionData() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingRegion("", "D1")
        );
    }

    @Test
    void rejectsNegativeSubtotal() {
        ShippingRegion local = new ShippingRegion("P1", "D1");

        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeVnd(local, -1L)
        );
    }
}
```

Các test làm rõ những điều sau:

- Phí được quyết định bởi **vùng và tổng tiền** theo hợp đồng minh họa.
- Test **không phải xây dựng `RecipientContact`**, vì đó không phải đầu vào của quy tắc.
- Bất biến cơ bản của `ShippingRegion` và `eligibleSubtotalVnd` được kiểm tra.
- Trường hợp **đúng ngưỡng** được bảo vệ để tránh lỗi `>` thay vì `>=`.

Nhưng test unit **không đủ chứng minh toàn bộ quy trình giao hàng đúng**. Cần test ở ranh giới use case xác nhận tên, số điện thoại, địa chỉ và trường bắt buộc đã được kiểm tra; giá trị phí đã chốt được lưu và hiển thị nhất quán.

### Test đối chiếu trước và sau khi đổi API

Nếu chữ ký cũ đang được sử dụng, có thể dùng bộ dữ liệu đại diện để đối chiếu:

| Trường hợp | Đầu vào cũ | Đầu vào mới | Phí mong đợi |
| --- | --- | --- | ---: |
| Dưới ngưỡng, vùng P1/D1 | Toàn bộ `DeliveryDetails` hợp lệ | `ShippingRegion("P1","D1")` | 20.000đ |
| Dưới ngưỡng, vùng khác | Toàn bộ `DeliveryDetails` hợp lệ | `ShippingRegion("P2","D9")` | 35.000đ |
| Đúng ngưỡng | Toàn bộ `DeliveryDetails` hợp lệ | Vùng bất kỳ hợp lệ | 0đ |
| Trên ngưỡng | Toàn bộ `DeliveryDetails` hợp lệ | Vùng bất kỳ hợp lệ | 0đ |

**Lưu ý:** các tổ hợp mã vùng và số phí chỉ dùng cho bài học. Khi áp dụng thực tế, cần xác nhận đặc tả, cách làm tròn, thời điểm áp dụng và dữ liệu chốt.

Một kiểm chứng quan trọng khác là **thử thay đổi thông tin người nhận nhưng giữ nguyên vùng**. Nếu chính sách đã được xác nhận là độc lập với tên và điện thoại, phí phải giữ nguyên. Test này nêu rõ **sự độc lập về nghiệp vụ** mà ta muốn phản ánh trong API.

## 6. Không phải cứ dùng một phần trường là phải tách đối tượng

Có các trường hợp hoàn toàn hợp lý khi một phương thức chỉ đọc một phần của đối tượng có ý nghĩa thống nhất.

### 6.1. Đối tượng có bất biến chung

Ví dụ `DateRange(start, end)` bảo đảm `start <= end`. Phương thức `range.start()` chỉ dùng một trường nhưng điều đó không làm `DateRange` sai thiết kế.

```java
record DateRange(java.time.LocalDate start,
                 java.time.LocalDate end) {
    DateRange {
        if (start == null || end == null || end.isBefore(start)) {
            throw new IllegalArgumentException("Invalid date range");
        }
    }

    boolean startsOn(java.time.LocalDate date) {
        return start.equals(date);
    }
}
```

`startsOn()` chỉ đọc `start`, nhưng vẫn là hành vi hợp lý của **một khoảng ngày hợp lệ**. Không cần tách `start` khỏi `DateRange` chỉ để làm cho tỉ lệ trường sử dụng cao hơn.

### 6.2. Caller thực sự làm việc với toàn bộ một khái niệm

Một màn hình chi tiết đơn hàng có thể nhận `Order` để trình bày nhiều phần của đơn hàng; vài phần hiển thị chỉ cần một trường. Không phải mỗi thành phần nhỏ đều nhất thiết có một kiểu projection riêng.

Quan trọng là **quy mô phụ thuộc**, mức độ ổn định của giao diện, khả năng test và việc dữ liệu thừa có gây chi phí hoặc rủi ro có thể quan sát hay không.

### 6.3. Một phần dữ liệu được sử dụng có ý nghĩa theo toàn đối tượng

Một phương thức `isDomestic(PostalAddress address)` chỉ đọc `countryCode`, nhưng có thể hợp lý nếu ý nghĩa của câu hỏi thực sự là **“địa chỉ này có thuộc phạm vi nội địa?”**, và địa chỉ đã có bất biến riêng.

Tách mọi nơi thành `isDomestic(String countryCode)` có thể làm mất ngữ nghĩa hoặc dẫn tới chuỗi mã quốc gia không được kiểm chứng. Nếu hàm được dùng rộng bởi các nguồn không có địa chỉ, chữ ký `CountryCode` riêng cũng có thể hợp lý. Cần chọn theo **mục đích và caller**.

### 6.4. Loại dữ liệu tổng hợp là hợp đồng tích hợp ổn định

Một DTO nhận từ API có nhiều trường nhưng một handler chỉ đọc hai trường. Nếu dữ liệu được **deserialize một lần theo hợp đồng bên ngoài**, handler có thể không cần thay đổi ngay. Cần cân nhắc liệu ánh xạ sang một request model hẹp hơn có thực sự mang lại lợi ích.

**Kết luận từ các ví dụ:** số lượng trường được truy cập **không đo được tính gắn kết về mặt ngữ nghĩa**. Tách dữ liệu khi có **một ranh giới trách nhiệm ổn định**, không tách chỉ vì vài getter chưa được gọi.

## 7. Nhận diện đối tượng quá rộng bằng các dấu hiệu thực tế

Một đối tượng tổng hợp cần được xem xét lại khi **nhiều consumer độc lập thường chỉ dùng các nhóm trường khác nhau**.

### Dấu hiệu A: caller phải tạo giá trị giả

```java
DeliveryDetails fake = new DeliveryDetails(
    "N/A",      // Không liên quan tới phí
    "000000",   // Không liên quan tới phí
    "N/A",      // Không liên quan tới phí
    "P1",
    "D1",
    ""
);
long fee = policy.feeVnd(fake, 120_000L);
```

Đây là một mùi rõ hơn việc phương thức chỉ đọc hai trường: API đã buộc caller tạo **dữ liệu không có ý nghĩa** để đáp ứng chữ ký.

Cách giải quyết không nên là “cho mọi trường nullable để dễ tạo dữ liệu”. Hãy hỏi **phương thức này thật sự cần gì**, và nếu có khái niệm `ShippingRegion`, dùng nó làm hợp đồng đầu vào.

### Dấu hiệu B: test cho trách nhiệm nhỏ phải dựng đối tượng lớn

Nếu test một phép tính thuần phải có factory tạo tên, số điện thoại, địa chỉ và ghi chú, test trở nên dài và dễ vỡ khi **thông tin không liên quan thay đổi**.

Test data builder có thể giảm công xây dựng dữ liệu, nhưng không tự giải quyết việc hàm phụ thuộc vào kiểu quá rộng. Tuy vậy, builder là lựa chọn hợp lý khi test **use case hoàn chỉnh** thật sự cần toàn bộ dữ liệu.

### Dấu hiệu C: một thay đổi trường không liên quan gây sửa lan rộng

Nếu thêm quy tắc xác thực điện thoại làm hỏng test tính phí, nguyên nhân có thể là một đối tượng tổng hợp đang được dùng qua ranh giới không phù hợp. Hãy xem lỗi xảy ra vì **nghiệp vụ thực** hay chỉ do test/caller bắt buộc tạo contact không cần thiết.

### Dấu hiệu D: quá nhiều trường tùy chọn

Khi `DeliveryDetails` phục vụ nhiều mục đích, lớp có thể tích tụ các trường tùy chọn như `giftMessage`, `taxId`, `driverNote`, `campaignCode`. Một DTO nhiều trường tùy chọn đôi khi hợp lý ở ranh giới tích hợp, nhưng đưa nguyên nó vào mọi domain service có thể làm lu mờ bất biến.

### Dấu hiệu E: gửi dữ liệu nhạy cảm không cần thiết qua ranh giới

Một dịch vụ chỉ định giá theo vùng có thể không cần tên và số điện thoại của người nhận. Truyền toàn bộ đối tượng qua API, message hoặc logger có thể tăng **mức tiếp xúc dữ liệu không cần thiết** và chi phí serialization.

Cần kiểm tra **dòng dữ liệu thật**: việc cùng một tiến trình truyền một tham chiếu đối tượng chưa chắc phát sinh truyền tải hay lộ dữ liệu. Không suy diễn vấn đề bảo mật chỉ từ chữ ký.

## 8. Chọn mức gom nhóm phù hợp

Có nhiều hướng xử lý tùy bối cảnh. Mỗi hướng giải quyết một vấn đề khác nhau.

| Kết quả điều tra | Hướng cân nhắc | Điểm cần kiểm chứng |
| --- | --- | --- |
| Các trường liên tục đi cùng nhau và có bất biến/ý nghĩa rõ | **Introduce Parameter Object** hoặc **Extract Value Object** | Kiểu mới phản ánh một khái niệm có thật, không chỉ giấu tham số |
| Một hàm con chỉ cần tập con có ý nghĩa nghiệp vụ riêng | **Thu hẹp tham số** thành VO/kiểu nhỏ hơn như `ShippingRegion` | Đủ dữ liệu cho quyết định, không làm mất điều kiện bắt buộc |
| Nhiều nhóm trường có vòng đời và người sở hữu khác nhau | **Extract Class** hoặc chia thành các đối tượng hợp thành | Không phá bất biến cần bảo đảm trên toàn bộ |
| Một consumer chỉ cần vài cột để đọc, không cần domain object | **Projection / read model / DTO hẹp** | Phù hợp use case, tránh ánh xạ gây rối hoặc dữ liệu lệch |
| Phương thức sử dụng một phần trạng thái của đối tượng để xử lý quy tắc thuộc chính đối tượng | **Move Method** khi phù hợp | Tránh Feature Envy, nhưng vẫn tôn trọng ranh giới kiến trúc |
| Hàm điều phối thật sự xử lý toàn bộ nhóm dữ liệu | **Giữ nguyên đối tượng tổng hợp** | Chữ ký thể hiện đúng use case; không phát sinh phụ thuộc bất hợp lý |
| Một phương thức dùng đúng một trường đơn giản, không có bất biến nhóm | **Truyền giá trị trực tiếp** nếu rõ nghĩa | Đừng tạo value object một cách máy móc |

### Lựa chọn 1 — Truyền kiểu nhỏ ở ranh giới thuật toán

```java
long feeVnd(ShippingRegion region, long eligibleSubtotalVnd);
```

Ưu điểm: hợp đồng tính phí hẹp, rõ; caller không cần tạo contact giả.

### Lựa chọn 2 — Giữ đối tượng lớn ở ranh giới use case

```java
void createShipment(DeliveryDetails details);
```

Ưu điểm: toàn bộ yêu cầu giao nhận có thể được xác thực trước khi phát hành phiếu giao hàng. Bên trong, use case chuyển **đúng tập con** cho các thành phần tính phí, in nhãn hoặc liên lạc.

### Lựa chọn 3 — Tạo projection phục vụ cách đọc riêng

Một báo cáo chỉ cần mã vùng và phí dự kiến có thể dùng một DTO:

```java
record ShippingQuoteView(
    ShippingRegion region,
    long feeVnd
) {}
```

Đây là **mô hình kết quả đọc**; nó không tự thay thế cho `DeliveryDetails` trong use case tạo đơn hàng. Chỉ nên tạo projection nếu nó có giá trị rõ ở ranh giới truy vấn/API hoặc xử lý lượng dữ liệu lớn.

### Lựa chọn 4 — Chuyển hành vi tới nơi sở hữu dữ liệu

Nếu một hàm tính “địa chỉ có đầy đủ thông tin giao hàng không?” mà liên tục truy cập các trường của `DeliveryAddress`, hành vi có thể phù hợp hơn trong một phương thức `DeliveryAddress.isComplete()` hoặc một validator/policy chuyên trách.

Không nên chuyển mọi logic vào DTO hoặc entity chỉ vì một phương thức dùng nhiều getter. Với quy tắc cần truy vấn dịch vụ ngoài hoặc theo chính sách thay đổi, một service chuyên trách có thể vẫn hợp lý.

## 9. Khi gom nhóm quá mức tạo ra Data Clumps kiểu mới

Có vẻ nghịch lý: ban đầu ta gom các tham số lặp để xử lý Data Clumps; sau đó gom **mọi thứ** vào một đối tượng quá rộng, lại tạo một dạng phụ thuộc không cần thiết giữa các thành phần.

Ví dụ:

```java
record OrderContext(
    DeliveryDetails delivery,
    PaymentCard paymentCard,
    TaxProfile taxProfile,
    PromotionDetails promotion,
    UserSession session,
    AuditMetadata audit
) {}
```

Nếu mọi phương thức nhận `OrderContext` để rồi chỉ đọc một trường, đối tượng đã trở thành một **“túi dữ liệu chung”**. Hậu quả có thể gồm:

- Khó biết hàm thực sự cần dữ liệu nào.
- Test phải tạo nhiều thành phần không liên quan.
- Trường mới hoặc validation ở nơi khác gây tác động bất ngờ.
- Các lớp có thể truy cập thẳng sâu vào cấu trúc nội bộ.
- Khó giới hạn thông tin đi qua các tầng hoặc dịch vụ.

Giải pháp không nhất thiết là chia tất cả ra thành primitive. Hãy chọn **nhóm con có nghĩa** ở đúng ranh giới. Một `OrderContext` có thể vẫn phù hợp cho một **orchestrator** điều phối use case, nhưng không nên mặc định là tham số của mọi hàm thuần.

### Tránh cả hai cực đoan

- **Quá ít gom nhóm:** mọi nơi truyền `provinceCode, districtCode` rời rạc và tự xác thực cùng một bất biến.
- **Quá nhiều gom nhóm:** mọi nơi nhận `OrderContext` dù chỉ cần một vùng.
- **Ranh giới hợp lý:** use case có thể nhận một đối tượng tổng hợp; các quy tắc nhỏ nhận khái niệm hẹp phù hợp, chẳng hạn `ShippingRegion`.

## 10. Thu thập bằng chứng từ mã nguồn, test và lịch sử thay đổi

Trước khi refactor, hãy phát biểu giả thuyết:

> “`ShippingFeePolicy` nhận `DeliveryDetails` nhưng chỉ dùng `provinceCode` và `districtCode`. Caller của luồng báo giá phải tạo thông tin người nhận giả, khiến test phụ thuộc vào validation không liên quan. Tôi sẽ kiểm tra luồng nghiệp vụ, test và các lần sửa gần đây để quyết định có nên dùng `ShippingRegion`.”

### 10.1. Từ mã nguồn

Điều tra các thông tin:

1. **Caller:** ai tạo `DeliveryDetails`, ai chỉ có thông tin vùng, ai cần toàn bộ dữ liệu?
2. **Các trường được dùng:** trường nào thực sự quyết định hành vi, trường nào chỉ phục vụ log hoặc kiểm tra phụ trợ?
3. **Bất biến:** một tập con có thể hợp lệ độc lập không, hay cần thông tin ở phần còn lại để đúng nghiệp vụ?
4. **Trách nhiệm:** consumer là thuật toán tính phí, hàm điều phối, render giao diện hay API tích hợp?
5. **Tạo dữ liệu:** có `null`, chuỗi placeholder, factory hoặc builder dài chỉ để gọi một hàm nhỏ không?
6. **Ranh giới tầng:** có đang truyền dữ liệu người nhận qua dịch vụ vốn chỉ cần vùng không?

Một bảng ghi đơn giản là đủ:

| Hàm | Trường dùng | Trường cần vì hợp đồng | Nhận xét |
| --- | --- | --- | --- |
| `createShipment(details)` | Hầu hết | Người nhận + địa chỉ + ghi chú | Dùng đối tượng tổng hợp có thể hợp lý |
| `feeVnd(details, total)` | Tỉnh + quận | Vùng + tổng tiền | Cần đánh giá chữ ký hẹp hơn |
| `sendMessage(details)` | Tên + điện thoại | Liên hệ | Có thể nhận `RecipientContact` |
| `printLabel(details)` | Tên + điện thoại + địa chỉ | Giao nhận | Có thể giữ `DeliveryDetails` hoặc nhóm con |

### 10.2. Từ test

Test cần trả lời hai câu hỏi khác nhau:

**Hành vi đúng là gì?** Phí có phụ thuộc tên hoặc điện thoại không? Vùng nào áp dụng ngưỡng nào? Trường hợp dưới/đúng/trên ngưỡng thế nào?

**Ranh giới có phù hợp không?** Có thể unit test riêng `ShippingFeePolicy` mà không xây dựng dữ liệu người nhận? Một thay đổi trong validation điện thoại có khiến test tính phí hỏng dù nghiệp vụ phí không đổi?

Các test khác cũng cần giữ: xác thực thông tin giao hàng, trình tự tạo shipment, lưu và hiển thị phí đã chốt, xử lý lỗi khi dữ liệu vùng không hợp lệ.

**Coverage cao không chứng minh thiết kế tốt.** Test có thể thực thi đủ mọi dòng nhưng vẫn buộc tất cả trách nhiệm dính vào một đối tượng quá rộng.

### 10.3. Từ lịch sử thay đổi

Tìm các lần:

- Thay đổi quy tắc phí giao hàng nhưng phải sửa code xác thực người nhận.
- Thêm trường vào `DeliveryDetails` làm hỏng test hoặc constructor ở nhiều consumer không dùng trường đó.
- Thay đổi cấu trúc địa chỉ dẫn tới sửa đồng loạt các hàm chỉ cần một thông tin nhỏ.
- Một lỗi thực tế xảy ra vì dùng nhầm trường hoặc truyền dữ liệu giả.

**Không đồng nhất co-change với Shotgun Surgery.** Một thay đổi nghiệp vụ đúng có thể phải cập nhật model, API, UI và test. Cần đọc diff để hiểu **trường nào thực sự tạo phụ thuộc** và vì sao.

### 10.4. Chỉ số để ưu tiên, không tự động kết luận

| Chỉ số/tín hiệu | Có ích khi nào? | Hạn chế |
| --- | --- | --- |
| **Tỷ lệ trường được dùng** trong mỗi consumer | Gợi ý nơi nhận đối tượng quá rộng | 1/6 trường không tự động là smell; bất biến toàn đối tượng có thể quan trọng |
| **Số caller tạo trường giả** | Chỉ ra một API khó đáp ứng bằng dữ liệu thực | Test fixture có thể cố ý tạo dữ liệu tổng hợp hợp lệ |
| **Số cụm trường hay xuất hiện cùng nhau** | Tìm nhóm có ý nghĩa, cơ hội Extract Value Object | Cùng xuất hiện chưa chắc cùng trách nhiệm |
| **Số dependency/tầng xuyên qua** | Xem dữ liệu đang đi quá xa nhu cầu | Trong cùng tiến trình, truyền tham chiếu có thể rất rẻ |
| **Số test hỏng vì trường không liên quan** | Bằng chứng coupling làm tăng chi phí sửa | Cần xác định thực sự không liên quan theo đặc tả |
| **Co-change, bug liên quan trường dữ liệu** | Xem tác động lịch sử của quyết định thiết kế | Mẫu nhỏ và cách tổ chức commit có thể gây sai lệch |

Có thể ghi “consumer A đọc 2/6 trường” để **đặt câu hỏi**, nhưng **không dùng ngưỡng 30% hay 50% như quy tắc bắt buộc phải tách**.

## 11. Quy trình refactoring an toàn

Một cách tiến hành có thể kiểm chứng:

1. **Xác định nhóm dữ liệu đã gom:** ví dụ `DeliveryDetails` đang chứa những trường nào, bất biến gì và được tạo ở đâu.
2. **Lập bản đồ consumer:** mỗi nơi nhận nhóm sử dụng trường nào, cho quyết định nào và với tác dụng phụ gì.
3. **Xác nhận nhu cầu nghiệp vụ:** nhóm con có khái niệm ổn định không? Một số trường khác có là điều kiện bắt buộc không?
4. **Chọn ranh giới nhỏ:** giữ đối tượng tổng hợp ở use case; truyền `ShippingRegion` vào thuật toán phí hoặc một kiểu nhỏ tương tự nếu hợp lý.
5. **Thêm test trước khi đổi:** test hành vi cũ, trường hợp biên, xác thực, dữ liệu đã chốt và tương tác quan trọng.
6. **Đổi chữ ký và chuyển caller từng bước:** tránh kéo logic chính sách sang caller. Nếu API công khai cần tương thích, cân nhắc adapter tạm.
7. **Xóa đường thừa khi an toàn:** bỏ constructor giả, validation lặp hoặc hàm nhận đối tượng lớn không còn ai dùng.
8. **Kiểm chứng và đánh giá điểm dừng:** code có dễ hiểu hơn, test có ít dựng dữ liệu thừa, thay đổi có ít lan rộng, và có tạo ra quá nhiều kiểu nhỏ vô ích không?

### Tính tương thích khi chuyển API

Một cách chuyển tạm thời có thể là giữ overload cũ:

```java
final class ShippingFeePolicy {
    long feeVnd(ShippingRegion region, long eligibleSubtotalVnd) {
        // Logic tính phí dùng vùng và tổng tiền.
        // ...
        throw new UnsupportedOperationException("Minh họa chữ ký mới");
    }

    @Deprecated
    long feeVnd(DeliveryDetails details, long eligibleSubtotalVnd) {
        return feeVnd(details.address().region(), eligibleSubtotalVnd);
    }
}
```

Đoạn trên **chỉ minh họa cách chuyển lời gọi**, không phải một bản cài đặt hoàn chỉnh dùng đồng thời với `ShippingFeePolicy` ở mục 4. Khi thực hiện thật, overload cũ phải gọi **implementation đang hoạt động**, không ném lỗi.

Overload này chỉ bảo toàn hành vi nếu trước đây `feeVnd(DeliveryDetails, ...)` cũng chỉ dùng vùng và tổng tiền, đồng thời **không phụ thuộc vào những bất biến bị loại khỏi chữ ký**. Nếu phương thức cũ còn kiểm tra đủ dữ liệu giao hàng, việc bỏ kiểm tra là thay đổi hợp đồng cần xử lý riêng.

## 12. Những sai lầm cần tránh

1. **“Chỉ đọc 2/6 trường nghĩa là `DeliveryDetails` sai.”** Phải phân biệt toàn đối tượng ở use case với tham số hẹp của một quy tắc.
2. **“Cứ dùng một phần dữ liệu là tách record mới.”** Có thể tạo nhiều kiểu yếu, phá sự gắn kết và làm caller phải chuyển đổi liên tục.
3. **“Gom hết về một context sẽ hết Data Clumps.”** Có thể che giấu một đối tượng khổng lồ với nhiều trách nhiệm và làm chữ ký thiếu chính xác.
4. **“Chỉ cần rút tham số thành hai `String` là xong.”** Nếu tỉnh và quận thuộc một khái niệm có bất biến, `ShippingRegion` có thể rõ hơn.
5. **“Muốn test gọn thì cho tất cả trường nullable.”** Điều đó có thể phá bất biến cần thiết cho quy trình giao hàng thật.
6. **“Hàm tính phí có thể tự kiểm tra cả thông tin người nhận.”** Cần xác nhận trách nhiệm; thường nên kiểm tra thông tin giao hàng ở ranh giới hoàn tất đơn, không bắt thuật toán phí phụ thuộc dữ liệu không liên quan.
7. **“Data Clumps chỉ là vấn đề chữ ký dài.”** Cốt lõi là các giá trị có ý nghĩa cùng nhau nhưng thiếu nơi sở hữu hợp lý, và các consumer có thể phụ thuộc sai mức trừu tượng.
8. **“Sửa được cấu trúc thì chắc chắn hành vi không đổi.”** Có thể mất validation, đổi thứ tự lỗi hoặc làm sai dữ liệu lưu; test phải bảo vệ hợp đồng.
9. **“Có nhiều lớp/value object hơn tức là thiết kế tốt hơn.”** Chỉ thêm kiểu khi chúng có ý nghĩa, bất biến hoặc lợi ích kiểm chứng được.
10. **“Công cụ thấy ít getter thì tự động refactor.”** Công cụ không biết đủ ngữ cảnh nghiệp vụ, cấu trúc tích hợp và lý do thay đổi.

## 13. Bài tập vận dụng

### Tình huống A — Đối tượng lịch hẹn

Một nhóm đã gom `startTime`, `endTime`, `timezone` và `meetingTitle` vào `MeetingDetails`. Hàm `durationMinutes(MeetingDetails details)` chỉ dùng hai thời điểm.

Hãy trả lời:

1. `startTime` và `endTime` có tạo thành một `TimeRange` với bất biến riêng không?
2. `timezone` có cần cho việc tính khoảng thời gian thật, hay hai giá trị đã có offset/instant đủ để tính?
3. Nếu chỉ có `TimeRange`, test có dễ hơn không? Có mất kiểm tra hợp lệ cần thiết không?
4. Với một use case tạo lịch hẹn, có lý do nào để tiếp tục nhận toàn bộ `MeetingDetails`?

**Gợi ý:** phải xác nhận kiểu thời gian và quy tắc múi giờ trước khi tách. Dùng `LocalDateTime` không kèm múi giờ có thể gây sai lệch khi chuyển giờ mùa hè; không thể bỏ `timezone` chỉ vì hiện tại code chưa đọc nó.

### Tình huống B — Địa chỉ cho nhiều mục đích

Một `PostalAddress` gồm tên người nhận, số nhà, đường, mã bưu chính và quốc gia. Hàm tính thuế chỉ dùng quốc gia; hàm in nhãn dùng hầu hết các trường.

Hãy trả lời:

1. Đối tượng `PostalAddress` có sai thiết kế chỉ vì hàm tính thuế đọc một trường không?
2. Nếu thuế thực sự chỉ phụ thuộc quốc gia, nên truyền `CountryCode` hay cả địa chỉ?
3. Có trường hợp thuế phụ thuộc địa chỉ chi tiết, vùng pháp lý hoặc nơi giao hàng khiến việc thu hẹp quá sớm trở nên sai không?
4. Làm sao ghi lại giả định để lần đổi chính sách thuế sau không phải suy đoán?

**Gợi ý:** lựa chọn tốt phải dựa trên chính sách thuế và ranh giới nghiệp vụ **đã xác nhận**, không thể suy ra từ số getter hiện tại.

### Tình huống C — Cụm dữ liệu thanh toán

Một `PaymentRequest` chứa `amount`, `currency`, `paymentMethod`, `customerEmail`, `orderId` và `fraudContext`. Hàm tính phí xử lý chỉ cần `amount`, `currency`, `paymentMethod`.

Hãy trả lời:

1. Ba trường này có nên tạo thành `PaymentPricingInput` hoặc các value object như `Money` không?
2. Có bất biến nào giữa tiền tệ và số tiền cần được bảo vệ?
3. Có lý do nghiệp vụ nào khiến `fraudContext` phải được kiểm tra **trước khi thực sự thanh toán** nhưng không cần cho hàm báo giá phí?
4. Làm sao bảo đảm việc thu hẹp đầu vào của hàm tính phí không dẫn đến việc bỏ qua kiểm tra gian lận tại use case thanh toán?

### Bài tập tổng hợp: đề xuất một refactoring có bằng chứng

Chọn một đối tượng vừa được gom từ nhiều tham số trong dự án giả định. Lập bảng:

| Consumer | Trường thực sự dùng | Dữ liệu bắt buộc theo nghiệp vụ | Hợp đồng đề xuất |
| --- | --- | --- | --- |
| Consumer A | ... | ... | Giữ đối tượng / kiểu con |
| Consumer B | ... | ... | Giữ đối tượng / kiểu con |
| Consumer C | ... | ... | Giữ đối tượng / kiểu con |

Sau đó viết một nhận định khoảng 5–8 câu: **giả thuyết smell**, bằng chứng trong code, test cần có, bằng chứng phản bác, loại refactoring chọn, rủi ro tương thích và điều kiện dừng. Nếu không có vấn đề đáng kể, kết luận **giữ nguyên nhóm dữ liệu** cũng là đáp án đúng khi có lý do rõ ràng.

## Ghi nhớ

**Sau khi gom Data Clumps, hãy kiểm tra consumer cần toàn bộ khái niệm hay chỉ một phần có ý nghĩa riêng.** Đối tượng tổng hợp có thể hợp lý ở ranh giới use case, nhưng thuật toán nhỏ nên nhận **đầu vào vừa đủ và đúng ngữ nghĩa**. Dùng ma trận trường, test, caller, lịch sử và chỉ số để kiểm chứng; tách thành phần khi giảm phụ thuộc và tăng khả năng thay đổi, đồng thời giữ bất biến nghiệp vụ. Đừng tách chỉ vì một phương thức chưa đọc hết các trường.
