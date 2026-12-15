# Giữ phạm vi thay đổi nhỏ thay vì viết lại toàn bộ để dễ kiểm thử

Khi làm việc với mã nguồn cũ, một trong những trở ngại lớn nhất của Test-Driven Development (TDD) là hệ thống chưa được thiết kế để kiểm thử dễ dàng. Một lớp có thể vừa đọc dữ liệu, vừa tính toán, vừa gọi API bên ngoài; phụ thuộc có thể bị tạo trực tiếp trong phương thức; quy tắc nghiệp vụ có thể nằm lẫn với SQL hoặc giao diện người dùng. Trước tình trạng đó, viết lại toàn bộ đôi khi có vẻ là cách nhanh nhất để có một thiết kế “sạch” và dễ test.

Nhưng một lần viết lại lớn thường thay đổi nhiều hành vi cùng lúc. Nhóm phải khám phá lại những quy tắc đã tích lũy qua nhiều năm, xử lý các trường hợp biên chưa được tài liệu hóa và duy trì tương thích với dữ liệu, tích hợp cùng người dùng hiện tại. Trong thời gian thay thế, hệ thống có thể phải duy trì hai phiên bản và chịu rủi ro chuyển đổi.

Một cách an toàn hơn là giữ phạm vi thay đổi nhỏ: hiểu một luồng cụ thể, bảo vệ hành vi hiện tại bằng kiểm thử phù hợp, tạo một điểm tách nhỏ ở nơi cần thay đổi, rồi cải thiện thiết kế từng bước. TDD có thể bắt đầu ngay trong một phần nhỏ của hệ thống cũ. Không cần đợi toàn bộ kiến trúc được làm mới mới có thể viết test.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao viết lại toàn bộ mã cũ thường làm tăng rủi ro và phạm vi kiểm thử.
- Chọn một lát cắt thay đổi nhỏ có thể hoàn thành và xác minh độc lập.
- Dùng characterization test để ghi nhận hành vi hiện tại trước khi refactor.
- Phân biệt hành vi cần giữ với lỗi cần sửa, tránh biến bug thành hợp đồng lâu dài.
- Tạo seam để thay thế một phụ thuộc khó kiểm soát mà không thiết kế lại toàn hệ thống.
- Tách một quy tắc thuần khỏi I/O và kiểm thử nó bằng JUnit.
- Dùng refactor nhỏ, adapter và constructor overload để duy trì tương thích.
- Xác định khi nào cần mở rộng thay đổi và khi nào một phần mã nên được thay thế riêng.
- Tổ chức Red–Green–Refactor theo từng bước có thể review và rollback.

## 1. Vì sao rewrite toàn bộ là lựa chọn rủi ro?

Mã nguồn cũ thường chứa nhiều hành vi mà tài liệu không mô tả đầy đủ. Có thể tồn tại quy tắc về cách làm tròn tiền, thứ tự xử lý, giá trị mặc định, dữ liệu lịch sử, quyền truy cập hoặc cách hệ thống bên ngoài phản ứng. Một thiết kế mới có thể trông đơn giản hơn nhưng vô tình thay đổi một trong những hành vi đó.

### Rủi ro của một lần thay thế lớn

- **Mất hành vi ngầm:** một nhánh ít dùng hoặc một định dạng dữ liệu cũ không được nhận ra trong quá trình thiết kế lại.
- **Khó phân biệt nguyên nhân lỗi:** khi nhiều lớp, luồng và cấu trúc dữ liệu đổi cùng lúc, test thất bại không chỉ ra chính xác thay đổi nào gây ra vấn đề.
- **Phạm vi review quá rộng:** người review khó xác minh từng quyết định và bỏ sót thay đổi ngoài ý muốn.
- **Chậm nhận phản hồi:** phải hoàn thành nhiều phần trước khi có thể chạy một luồng có ý nghĩa.
- **Tăng chi phí chuyển đổi:** có thể phải đồng bộ dữ liệu, duy trì hai hệ thống hoặc chuyển traffic giữa hai phiên bản.
- **Trì hoãn giá trị:** người dùng phải chờ đến khi phần viết lại đủ hoàn chỉnh mới nhận được cải thiện.

Rewrite vẫn có thể là lựa chọn hợp lý khi một thành phần đã hết vòng đời, không còn đáp ứng yêu cầu nền tảng hoặc chi phí duy trì cao hơn thay thế. Tuy nhiên, quyết định đó nên dựa trên ranh giới và kế hoạch chuyển đổi rõ ràng. Khó kiểm thử tự nó chưa phải lý do đủ để viết lại mọi thứ.

### Thay đổi nhỏ tạo ra bằng chứng rõ hơn

Một thay đổi nhỏ thường có:

- Một hành vi người dùng hoặc một quy tắc cần thay đổi.
- Một vùng mã hẹp chịu trách nhiệm cho hành vi đó.
- Một hoặc vài kiểm thử thể hiện kết quả mong đợi.
- Một bước triển khai có thể review độc lập.
- Một cách kiểm tra rằng các luồng liên quan không bị ảnh hưởng.

Khi từng bước đều có bằng chứng, nhóm có thể tiếp tục mở rộng thay đổi mà vẫn hiểu điều gì đã được xác minh.

## 2. Bắt đầu bằng việc hiểu luồng đang có

Trước khi sửa mã, hãy lần theo một hành vi từ đầu vào đến tác động cuối cùng. Không cần đọc toàn bộ repository cùng lúc. Chọn một luồng cụ thể, chẳng hạn tính phí hóa đơn, đặt hàng, gia hạn thuê bao hoặc nhập dữ liệu.

Với luồng đó, tìm hiểu:

1. Đầu vào đến từ đâu và được xác thực ở đâu?
2. Quy tắc nghiệp vụ nào quyết định kết quả?
3. Thành phần nào đọc hoặc ghi dữ liệu?
4. Có lời gọi mạng, thời gian hệ thống, file hoặc trạng thái toàn cục nào không?
5. Kết quả nào người dùng hoặc hệ thống khác có thể quan sát?
6. Những trường hợp nào đang được xử lý đặc biệt?

### Lập bản đồ một luồng nhỏ

Ví dụ, luồng phát hành hóa đơn có thể đi qua:

```mermaid
flowchart LR
    Request[Invoice request]
    Service[LegacyInvoiceService]
    Customer[Customer database]
    Pricing[Tax and discount rules]
    Store[Invoice database]
    Mail[Email provider]
    Result[Invoice response]
    Request --> Service
    Service --> Customer
    Service --> Pricing
    Service --> Store
    Service --> Mail
    Service --> Result
```

Sơ đồ cho thấy service có nhiều trách nhiệm và nhiều phụ thuộc. Nhưng không cần tách tất cả trong một lần. Nếu thay đổi hiện tại chỉ liên quan đến cách tính tổng tiền, hãy bắt đầu ở vùng pricing. Nếu thay đổi liên quan đến gửi email, hãy tập trung vào ranh giới email.

### Tìm đúng nơi thay đổi

Hãy tìm điểm mà yêu cầu mới thực sự tác động. Không nên nhân tiện đổi cấu trúc mọi lớp xung quanh nếu điều đó không giúp hoàn thành hành vi. Refactor chỉ nên mở rộng phạm vi khi nó làm thay đổi hiện tại an toàn hơn hoặc giúp tạo test cho quy tắc đang cần sửa.

## 3. Ghi nhận hành vi hiện tại bằng characterization test

**Characterization test** là kiểm thử dùng để ghi lại cách hệ thống đang hoạt động. Nó đặc biệt hữu ích khi mã cũ chưa có đặc tả đáng tin cậy. Thay vì đoán hệ thống phải làm gì, ta đưa vào các ví dụ đại diện, quan sát kết quả hiện tại và ghi nhận những hành vi cần bảo toàn.

Ví dụ, một hàm tính phí vận chuyển có thể có các quy tắc đã tồn tại nhưng chưa được ghi rõ:

- Đơn đạt ngưỡng miễn phí vận chuyển.
- Đơn ở vùng xa có mức phí riêng.
- Đơn dưới ngưỡng dùng phí tiêu chuẩn.
- Giá trị đầu vào bằng 0 hoặc danh sách hàng rỗng được xử lý theo cách nhất định.

Trước khi đổi cấu trúc hàm, hãy viết test cho các trường hợp này.

### Ví dụ với JUnit 5

Giả sử mã cũ:

```java
import java.math.BigDecimal;

public class LegacyShippingCalculator {
    public BigDecimal fee(BigDecimal orderTotal, String region) {
        if (orderTotal.compareTo(new BigDecimal("1000000")) >= 0) {
            return BigDecimal.ZERO;
        }
        if ("REMOTE".equals(region)) {
            return new BigDecimal("50000");
        }
        return new BigDecimal("25000");
    }
}
```

Ta có thể ghi nhận hành vi hiện tại:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class LegacyShippingCalculatorTest {
    private final LegacyShippingCalculator calculator =
            new LegacyShippingCalculator();

    @Test
    void waivesFeeAtTheFreeShippingThreshold() {
        assertEquals(
                new BigDecimal("0"),
                calculator.fee(new BigDecimal("1000000"), "STANDARD"));
    }

    @Test
    void chargesRemoteRegionRateBelowTheThreshold() {
        assertEquals(
                new BigDecimal("50000"),
                calculator.fee(new BigDecimal("999999"), "REMOTE"));
    }

    @Test
    void chargesStandardRateBelowTheThreshold() {
        assertEquals(
                new BigDecimal("25000"),
                calculator.fee(new BigDecimal("999999"), "STANDARD"));
    }
}
```

Các test này ghi lại những nhánh đang có. Sau đó, nếu ta tách hàm, đổi tên biến hoặc chuyển quy tắc sang một lớp khác, test vẫn xác nhận kết quả không đổi.

### Characterization test không có nghĩa là đóng băng mọi bug

Điều quan trọng là phân biệt:

- **Hành vi cần tương thích:** người dùng hoặc hệ thống khác đang phụ thuộc vào kết quả đó.
- **Hành vi không mong muốn:** lỗi đã được xác nhận và cần sửa.
- **Hành vi chưa rõ:** chưa biết là quy tắc hay bug; cần hỏi chủ sản phẩm hoặc tìm bằng chứng trước khi quyết định.

Nếu phát hiện một bug, không nên viết characterization test để khẳng định bug là kết quả đúng mãi mãi. Thay vào đó, viết test thể hiện kết quả mong muốn và để test thất bại trước khi sửa. Có thể giữ test cho những hành vi lân cận cần bảo toàn.

Ví dụ, nếu ngưỡng miễn phí vận chuyển phải là “lớn hơn 1.000.000” thay vì “lớn hơn hoặc bằng”, hãy xác nhận quy tắc với người phụ trách nghiệp vụ rồi viết test cho đúng ranh giới. Không để kết quả hiện tại tự động trở thành đặc tả.

## 4. Tìm một seam thay vì tái cấu trúc toàn hệ thống

Một **seam** là điểm trong chương trình nơi có thể thay đổi hành vi mà không cần sửa toàn bộ phần còn lại. Trong mã cũ, seam có thể là một phương thức có thể override, một interface, một tham số được tiêm vào, một adapter hoặc một ranh giới module.

Seam giúp test thay thế phụ thuộc khó kiểm soát bằng fake hoặc stub. Ta chỉ cần tạo seam ở nơi test đang bị chặn.

### Ví dụ phụ thuộc tĩnh khó kiểm thử

Giả sử một dịch vụ cũ trực tiếp gọi một lớp tĩnh để lấy tỷ lệ thuế:

```java
import java.math.BigDecimal;

public class LegacyInvoiceService {
    public BigDecimal totalFor(BigDecimal subtotal, String region) {
        BigDecimal taxRate = TaxTable.lookup(region);
        return subtotal.add(subtotal.multiply(taxRate));
    }
}
```

`TaxTable.lookup` có thể đọc file cấu hình hoặc database thật. Test cho `LegacyInvoiceService` khi đó phụ thuộc môi trường. Nếu thay đổi hiện tại chỉ liên quan đến cách tính tổng, không cần thay toàn bộ service. Ta có thể tạo một seam nhỏ quanh việc lấy tỷ lệ thuế.

### Bước 1: Định nghĩa hợp đồng nhỏ

```java
import java.math.BigDecimal;

@FunctionalInterface
public interface TaxRateProvider {
    BigDecimal rateFor(String region);
}
```

### Bước 2: Giữ constructor cũ để tương thích

```java
import java.math.BigDecimal;

public class LegacyInvoiceService {
    private final TaxRateProvider taxRateProvider;

    public LegacyInvoiceService() {
        this(TaxTable::lookup);
    }

    LegacyInvoiceService(TaxRateProvider taxRateProvider) {
        this.taxRateProvider = taxRateProvider;
    }

    public BigDecimal totalFor(BigDecimal subtotal, String region) {
        BigDecimal taxRate = taxRateProvider.rateFor(region);
        return subtotal.add(subtotal.multiply(taxRate));
    }
}
```

Constructor không tham số vẫn tạo service theo cách cũ. Constructor mới cung cấp một seam cho test. Nếu lớp được khởi tạo trực tiếp ở nhiều nơi, thay đổi này có thể được đưa vào từng bước mà chưa cần chuyển toàn bộ caller sang dependency injection framework.

### Bước 3: Test quy tắc với provider xác định

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class LegacyInvoiceServiceTest {
    @Test
    void calculatesTotalUsingProvidedTaxRate() {
        TaxRateProvider provider = region -> new BigDecimal("0.10");
        LegacyInvoiceService service = new LegacyInvoiceService(provider);

        BigDecimal total = service.totalFor(
                new BigDecimal("100.00"), "VN");

        assertEquals(new BigDecimal("110.0000"), total);
    }
}
```

Test điều khiển tỷ lệ thuế và xác nhận phép tính. Nó không cần database, file cấu hình hoặc dịch vụ ngoài. Constructor mặc định vẫn giữ hành vi tích hợp cũ cho những nơi chưa được chuyển đổi.

Seam này chỉ giải quyết phụ thuộc thuế. Nếu service còn gửi email và lưu database, không cần thay các phụ thuộc đó trong cùng thay đổi trừ khi chúng cản trở test cho hành vi đang sửa.

## 5. Tách quy tắc thuần khỏi I/O từng bước

Một cách hiệu quả để làm mã cũ dễ kiểm thử là tách phần tính toán thuần khỏi thao tác vào/ra (I/O). Hàm thuần nhận đầu vào, trả kết quả và không đọc thời gian hệ thống, biến toàn cục, file, mạng hoặc database.

### Trước khi tách

```java
public BigDecimal invoiceTotal(Invoice invoice) {
    BigDecimal subtotal = invoice.lines().stream()
            .map(line -> line.unitPrice().multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

    BigDecimal taxRate = TaxTable.lookup(invoice.region());
    BigDecimal tax = subtotal.multiply(taxRate);

    LegacyInvoiceDatabase.save(invoice.id(), subtotal, tax);
    return subtotal.add(tax);
}
```

Phương thức vừa tính tiền, vừa truy cập bảng thuế, vừa lưu dữ liệu. Khi test, các tác động này bị trộn lẫn.

### Sau khi tách phép tính

```java
import java.math.BigDecimal;

public final class InvoiceTotals {
    public BigDecimal calculate(BigDecimal subtotal, BigDecimal taxRate) {
        BigDecimal tax = subtotal.multiply(taxRate);
        return subtotal.add(tax);
    }
}
```

Test quy tắc:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class InvoiceTotalsTest {
    private final InvoiceTotals totals = new InvoiceTotals();

    @Test
    void addsTaxToSubtotal() {
        assertEquals(
                new BigDecimal("110.0000"),
                totals.calculate(
                        new BigDecimal("100.00"),
                        new BigDecimal("0.10")));
    }
}
```

Sau đó, service cũ chỉ điều phối các bước:

Đây là phần thân phương thức minh họa; `invoiceTotals` là một instance `InvoiceTotals` được cung cấp cho service và `subtotalOf` là helper hiện có để cộng các dòng hàng.

```java
public BigDecimal invoiceTotal(Invoice invoice) {
    BigDecimal subtotal = subtotalOf(invoice.lines());
    BigDecimal taxRate = TaxTable.lookup(invoice.region());
    BigDecimal total = invoiceTotals.calculate(subtotal, taxRate);

    LegacyInvoiceDatabase.save(invoice.id(), subtotal, total.subtract(subtotal));
    return total;
}
```

Đây là một bước refactor nhỏ: phép tính được tách và có test riêng, còn cách đọc tỷ lệ thuế và lưu dữ liệu vẫn giữ nguyên. Nếu yêu cầu tiếp theo liên quan đến database, có thể tạo seam cho database ở một thay đổi riêng.

### Lưu ý về tiền và làm tròn

Ví dụ trên chỉ minh họa việc tách quy tắc. Hệ thống thực tế cần xác định scale, currency, rounding mode và thời điểm làm tròn. `BigDecimal.equals` phân biệt scale, vì vậy test phải dùng giá trị có scale phù hợp hoặc so sánh theo quy tắc tiền tệ đã thống nhất. Đừng vô tình thay đổi cách làm tròn khi tách hàm.

## 6. Dùng characterization test trước khi thay đổi cấu trúc

Khi một phương thức lớn khó hiểu, hãy ghi nhận một số hành vi quan trọng trước khi di chuyển code. Chọn test đại diện cho:

- Đường đi phổ biến nhất.
- Các nhánh điều kiện quan trọng.
- Ranh giới đầu vào và trường hợp biên.
- Các lỗi hoặc ngoại lệ có ý nghĩa.
- Tác động quan sát được như dữ liệu lưu, thông điệp gửi hoặc trạng thái trả về.

Không nhất thiết phải kiểm thử mọi dòng trước khi bắt đầu refactor. Hãy ưu tiên vùng sắp thay đổi và các hành vi có thể bị ảnh hưởng. Khi thiếu test ở một khu vực rủi ro cao, có thể thêm test trước khi sửa khu vực đó.

### Một số dạng characterization test

| Dạng | Điều ghi nhận |
|---|---|
| Golden master / approval test | Đầu ra hiện tại của một luồng lớn hoặc tài liệu phức tạp |
| Test ví dụ cụ thể | Kết quả cho các đầu vào đại diện |
| Integration test | Tương tác với database, file hoặc API thử nghiệm |
| Contract test | Hợp đồng mà caller hoặc hệ thống ngoài đang sử dụng |
| Snapshot có chọn lọc | Cấu trúc đầu ra cần tương thích, với phần không ổn định được loại bỏ |

Golden master hữu ích khi đầu ra quá lớn để mô tả từng assertion, nhưng cần xem xét kỹ khác biệt trước khi cập nhật snapshot. Không tự động chấp nhận snapshot mới nếu chưa hiểu vì sao đầu ra thay đổi.

### Tránh test quá gắn với triển khai

Một characterization test tốt quan sát hành vi có ý nghĩa, chẳng hạn tổng hóa đơn, trạng thái đơn hoặc dữ liệu gửi sang provider. Tránh khóa tên biến cục bộ, số lần gọi helper riêng tư hoặc thứ tự các phương thức nội bộ nếu chúng không thuộc hợp đồng. Nếu test thất bại chỉ vì ta đổi cách chia hàm mà kết quả không đổi, test đó đang cản trở refactor.

## 7. Thực hiện một thay đổi theo các lát cắt nhỏ

Một lát cắt thay đổi nên đủ nhỏ để kiểm thử, review và hoàn thành trong một vòng làm việc. Ví dụ, yêu cầu “thêm giảm giá cho khách hàng thành viên” có thể được chia thành:

1. Ghi nhận cách tính hóa đơn hiện tại.
2. Xác định quy tắc giảm giá và các trường hợp biên với nghiệp vụ.
3. Tách phần tính tổng ra khỏi thao tác lưu hóa đơn.
4. Thêm test cho chính sách giảm giá mới.
5. Triển khai quy tắc mới trong một policy nhỏ.
6. Kết nối policy vào luồng hiện tại.
7. Chạy test tích hợp xác nhận hóa đơn được lưu với tổng mới.

Không cần thay hệ thống database, email, controller hoặc toàn bộ mô hình hóa đơn để thêm một quy tắc giảm giá.

### Ví dụ tách policy thay vì viết lại service

Mô hình miền tối giản dùng trong ví dụ:

```java
record Customer(String id, boolean member) {
    static Customer member(String id) {
        return new Customer(id, true);
    }

    boolean isMember() {
        return member;
    }
}
```

```java
import java.math.BigDecimal;

@FunctionalInterface
public interface DiscountPolicy {
    BigDecimal discountFor(Customer customer, BigDecimal subtotal);
}
```

Trong ví dụ, `Customer` là mô hình miền đã có và cung cấp `isMember()`:

```java
import java.math.BigDecimal;

public final class MemberDiscountPolicy implements DiscountPolicy {
    @Override
    public BigDecimal discountFor(Customer customer, BigDecimal subtotal) {
        if (!customer.isMember()) {
            return BigDecimal.ZERO;
        }
        return subtotal.multiply(new BigDecimal("0.05"));
    }
}
```

Policy mới có thể được kiểm thử độc lập:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class MemberDiscountPolicyTest {
    @Test
    void givesFivePercentDiscountToMembers() {
        DiscountPolicy policy = new MemberDiscountPolicy();
        Customer member = Customer.member("CUS-9");

        BigDecimal discount = policy.discountFor(
                member, new BigDecimal("200.00"));

        assertEquals(new BigDecimal("10.0000"), discount);
    }
}
```

Sau đó, service hiện tại có thể nhận policy qua constructor mới trong khi constructor cũ dùng policy mặc định. Đây là một bước chuyển đổi có thể kiểm soát. Không cần thay đổi cách lưu invoice hoặc gửi email nếu chúng không liên quan đến chính sách giảm giá.

## 8. Dùng adapter để cô lập phụ thuộc cũ

Nhiều hệ thống cũ gọi trực tiếp thư viện hoặc API của bên thứ ba. Thay vì để quy tắc nghiệp vụ phụ thuộc vào kiểu cụ thể của thư viện, hãy đặt một adapter mỏng tại ranh giới.

Ví dụ, nếu code cũ gọi một static mailer:

```java
LegacyMailer.send(customer.email(), subject, body);
```

Ta có thể tạo hợp đồng:

```java
public interface EmailSender {
    void send(String recipient, String subject, String body);
}
```

Adapter production gọi static mailer hiện có:

```java
public final class LegacyEmailSender implements EmailSender {
    @Override
    public void send(String recipient, String subject, String body) {
        LegacyMailer.send(recipient, subject, body);
    }
}
```

Test dùng fake:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingEmailSender implements EmailSender {
    private final List<String> recipients = new ArrayList<>();

    @Override
    public void send(String recipient, String subject, String body) {
        recipients.add(recipient);
    }

    List<String> recipients() {
        return List.copyOf(recipients);
    }
}
```

Service có thể nhận `EmailSender` qua constructor. Cách làm này tạo điểm thay thế cho một phụ thuộc mà không cần thay thư viện email hoặc cấu hình hạ tầng. Khi cần, adapter thật có thể được kiểm thử riêng bằng integration test.

### Không tạo abstraction chỉ để có thêm interface

Một interface hữu ích khi nó thể hiện ranh giới có thể thay thế, giúp điều khiển phụ thuộc hoặc mô tả hợp đồng mà nhiều implementation cùng tuân theo. Nếu chỉ có một phép tính thuần nhỏ và không có lý do thay thế, thêm nhiều lớp trung gian có thể làm code khó theo dõi hơn.

## 9. Giữ tương thích trong khi chuyển đổi

Trong hệ thống đang chạy, một lớp có thể được khởi tạo ở nhiều module. Đổi constructor hoặc chữ ký public có thể làm nhiều caller phải sửa cùng lúc. Có thể chuyển đổi dần bằng các cách:

- Giữ constructor cũ và ủy quyền sang constructor mới nhận dependency.
- Giữ method public hiện tại, chuyển phần thực hiện sang một collaborator mới.
- Tạo adapter tương thích giữa API cũ và API mới.
- Chuyển từng caller sang interface mới theo các thay đổi nhỏ.
- Xóa đường cũ chỉ sau khi đã xác minh không còn caller và đã có kế hoạch phát hành phù hợp.

### Constructor overload để chuyển dần

```java
import java.time.Clock;

// ReportRepository và Report là các kiểu đã có trong ứng dụng.
public class LegacyReportService {
    private final ReportRepository repository;
    private final Clock clock;

    public LegacyReportService() {
        this(new JdbcReportRepository(), Clock.systemUTC());
    }

    LegacyReportService(ReportRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public Report createReport() {
        return new Report(clock.instant(), repository.loadRows());
    }
}
```

Caller cũ vẫn dùng constructor mặc định. Test có thể truyền repository giả và clock cố định. Sau này, khi hệ thống đã có composition root hoặc dependency injection, có thể chuyển cách khởi tạo mà không cần làm tất cả trong cùng một PR.

Nếu constructor cũ không thể duy trì lâu dài, cần tìm và chuyển caller có kế hoạch, có kiểm thử và có thời điểm xóa rõ ràng. Không để hai đường khởi tạo tồn tại vô thời hạn mà không hiểu khác biệt.

## 10. Dùng test double đúng nơi để giữ phạm vi nhỏ

Test double giúp thay thế một phụ thuộc bên ngoài hoặc cộng tác viên mà test không cần khởi chạy thật. Trong mã cũ, chúng đặc biệt hữu ích khi một thành phần truy cập trực tiếp database, mạng, thời gian hoặc hệ thống tệp.

| Test double | Dùng khi | Ví dụ |
|---|---|---|
| Stub | Cần điều khiển phản hồi | Tax provider trả tỷ lệ 10% |
| Fake | Cần một implementation đơn giản có trạng thái | Repository lưu bản ghi trong bộ nhớ |
| Mock | Cần xác nhận một tương tác thuộc hợp đồng | Email sender chỉ được gọi sau khi lưu thành công |
| Spy | Cần quan sát một đối tượng thật trong trường hợp đặc biệt | Theo dõi lời gọi đến một adapter cũ |

Không cần mock mọi đối tượng. Hãy dùng đối tượng miền thật khi chúng thuần và dễ tạo. Thay thế những phụ thuộc có I/O hoặc trạng thái khó kiểm soát. Nếu test phải mock quá sâu vào cấu trúc nội bộ, đó có thể là dấu hiệu cần tạo một seam rõ hơn.

### Một fake repository nhỏ

Giả sử hợp đồng repository hiện có như sau:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

interface CustomerRepository {
    Optional<Customer> findById(String id);
    void save(Customer customer);
}

final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, Customer> customers = new HashMap<>();

    @Override
    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(customers.get(id));
    }

    @Override
    public void save(Customer customer) {
        customers.put(customer.id(), customer);
    }
}
```

Fake này giúp test dịch vụ nhanh. Nó không chứng minh SQL, transaction hoặc constraint của database thật. Repository adapter vẫn cần test tích hợp riêng ở ranh giới lưu trữ.

## 11. Một quy trình Red–Green–Refactor phù hợp với mã cũ

Trong codebase chưa có test, chu trình TDD có thể bắt đầu bằng characterization test và sau đó tập trung vào phần đang thay đổi.

### Red

- Viết test thể hiện hành vi cần thay đổi hoặc quy tắc cần bảo vệ.
- Chạy test và xác nhận thất bại vì hành vi chưa được đáp ứng.
- Nếu chưa thể gọi code do phụ thuộc cứng, tạo seam nhỏ để test có thể quan sát hành vi.
- Không coi lỗi setup, môi trường hoặc compile là tín hiệu Red nghiệp vụ.

### Green

- Viết phần triển khai tối thiểu cho test mới.
- Giữ các API cũ hoạt động nếu chưa có kế hoạch thay đổi caller.
- Chạy test mới và các test liên quan.
- Tránh tiện tay thay đổi các nhánh không liên quan.

### Refactor

- Tách một trách nhiệm, đổi tên hoặc làm rõ dependency.
- Giữ kết quả quan sát được như trước trừ khi test mô tả một thay đổi nghiệp vụ có chủ ý.
- Chạy lại test sau mỗi bước nhỏ.
- Nếu refactor làm test khó hơn, xem lại seam và ranh giới thay vì tăng số lượng mock.

```mermaid
flowchart TD
    A[Chọn một hành vi trong mã cũ] --> B[Khảo sát luồng và phụ thuộc]
    B --> C[Viết characterization hoặc behavior test]
    C --> D[Chạy test và xác nhận tín hiệu]
    D --> E{Test có thể cô lập hành vi?}
    E -- Chưa --> F[Tạo một seam nhỏ]
    F --> C
    E -- Rồi --> G[Triển khai thay đổi tối thiểu]
    G --> H[Chạy test mới và test liên quan]
    H --> I[Refactor một bước nhỏ]
    I --> J[Chạy lại test]
    J --> K{Hành vi đã ổn định?}
    K -- Chưa --> G
    K -- Rồi --> L[Review và phát hành lát cắt]
```

Sơ đồ cho thấy việc tạo seam là một bước hỗ trợ để kiểm thử một hành vi cụ thể. Nó không phải lời mời tái cấu trúc toàn bộ hệ thống trước khi bắt đầu.

## 12. Chọn phạm vi thay đổi và kiểm soát rủi ro

Một thay đổi có thể được chia theo các tiêu chí sau:

| Tiêu chí | Phạm vi nhỏ phù hợp |
|---|---|
| Hành vi | Một quy tắc hoặc một nhánh nghiệp vụ |
| Dữ liệu | Một loại bản ghi hoặc một aggregate |
| Tích hợp | Một adapter hoặc một provider |
| API | Một endpoint hoặc một method tương thích |
| Refactor | Một trách nhiệm hoặc một seam |
| Kiểm thử | Một nhóm test bảo vệ hành vi bị ảnh hưởng |

### Khi thay đổi chạm nhiều tầng

Một tính năng có thể cần UI, service, database và API ngoài. Không nhất thiết phải làm toàn bộ cùng lúc. Chọn một đường dọc nhỏ có giá trị, bảo vệ đầu vào/đầu ra, rồi triển khai phần tiếp theo. Nếu cần thay schema, có thể dùng migration tương thích theo giai đoạn để code cũ và mới cùng hoạt động trong thời gian chuyển đổi.

### Khi cần thay thế một thành phần lớn

Nếu một thành phần quá khó sửa, hãy tạo ranh giới rõ và thay thế bên trong ranh giới đó. Có thể triển khai implementation mới song song, so sánh kết quả trên dữ liệu thử nghiệm hoặc chuyển traffic theo từng nhóm. Hãy xác định cách rollback và cách xử lý dữ liệu được tạo bởi từng phiên bản.

Mẫu strangler có thể hữu ích khi dần thay một hệ thống lớn: request mới được định tuyến sang thành phần mới theo từng phạm vi, trong khi phần cũ tiếp tục phục vụ những luồng chưa chuyển đổi. Nhưng cần kiểm soát nguồn dữ liệu chuẩn, đồng bộ trạng thái và ranh giới rollback. Đây là một chiến lược thay thế có kế hoạch, không phải lý do để viết lại tất cả trước khi có test.

## 13. Review một thay đổi nhỏ trong mã cũ

Một pull request tốt giúp reviewer hiểu:

- Hành vi nào đang được sửa hoặc bổ sung?
- Test nào mô tả hành vi đó?
- Test characterization nào bảo vệ hành vi cũ?
- Seam nào được tạo và vì sao cần nó?
- Phần nào đã được refactor và phần nào vẫn giữ nguyên?
- Test nào đã chạy, ở mức unit hay integration?
- Có thay đổi tương thích API, schema hoặc dữ liệu không?
- Nếu có lỗi khi triển khai, có thể rollback hoặc tắt tính năng bằng cách nào?

Giữ diff tập trung giúp reviewer đánh giá chính xác hơn. Nếu một thay đổi cần refactor lớn để test được, hãy chia refactor thành các bước có thể kiểm tra độc lập khi có thể.

### Không che giấu thay đổi hành vi trong refactor

Refactor theo nghĩa chặt chẽ là thay đổi cấu trúc mà không thay đổi hành vi quan sát được. Nếu vừa refactor vừa đổi quy tắc, hãy tách test và mô tả rõ phần nào là thay đổi nghiệp vụ. Điều này giúp khi test thất bại, ta biết đang xác minh cấu trúc hay yêu cầu mới.

## 14. Khi nào rewrite có thể hợp lý?

Không phải lúc nào cũng nên giữ mã cũ. Có trường hợp thay thế một thành phần riêng biệt là lựa chọn hợp lý:

- Thành phần phụ thuộc vào runtime hoặc nền tảng đã không còn được hỗ trợ.
- Có lỗ hổng bảo mật hoặc lỗi thiết kế nền tảng không thể khắc phục an toàn bằng thay đổi nhỏ.
- Mô hình dữ liệu hoặc giao thức đã thay đổi căn bản.
- Chi phí duy trì và rủi ro sửa mã hiện tại đã được đo lường và vượt chi phí thay thế.
- Có ranh giới rõ, dữ liệu có thể chuyển đổi và kế hoạch chuyển traffic/rollback khả thi.

Ngay cả khi rewrite được chọn, TDD vẫn có thể giảm rủi ro:

1. Ghi nhận hợp đồng đầu vào/đầu ra của thành phần cũ.
2. Tạo test tương thích cho những hành vi phải giữ.
3. Xác định cách chuyển đổi dữ liệu và trạng thái.
4. Viết implementation mới theo lát cắt nhỏ.
5. So sánh kết quả cũ và mới trên dữ liệu đại diện khi phù hợp.
6. Chuyển từng caller hoặc từng nhóm traffic.
7. Theo dõi lỗi và có phương án rollback.
8. Chỉ gỡ thành phần cũ khi đã xác nhận không còn phụ thuộc.

Như vậy, quyết định rewrite vẫn được thực hiện qua các bước có bằng chứng thay vì một lần thay thế không kiểm soát.

## 15. Những sai lầm thường gặp

- **Viết lại vì mã cũ khó test:** phạm vi thay đổi tăng trước khi có bằng chứng về hành vi. Tạo một seam nhỏ tại nơi test đang bị chặn.
- **Refactor trước khi hiểu quy tắc:** thay đổi code theo cảm nhận và làm mất hành vi ngầm. Khảo sát luồng và viết characterization test trước.
- **Đóng băng bug thành đặc tả:** test mới xác nhận một kết quả sai chỉ vì hệ thống đang làm như vậy. Phân biệt hành vi cần giữ và lỗi đã xác nhận.
- **Tạo interface cho mọi lớp:** tăng độ phức tạp nhưng không tạo ranh giới hữu ích. Chỉ tạo abstraction khi cần thay thế hoặc kiểm soát collaborator.
- **Mock mọi thứ:** test bị gắn với chi tiết nội bộ. Dùng đối tượng miền thật và thay thế phụ thuộc có I/O.
- **Đổi API public trên diện rộng:** nhiều caller phải sửa cùng lúc. Giữ adapter hoặc constructor tương thích trong giai đoạn chuyển đổi.
- **Gộp refactor và tính năng lớn:** khó xác định nguyên nhân khi test thất bại. Tách thay đổi cấu trúc và thay đổi hành vi khi có thể.
- **Chỉ chạy unit test:** không phát hiện lỗi SQL, cấu hình hoặc giao thức. Thêm integration test ở ranh giới bị ảnh hưởng.
- **Dùng golden master mà không review diff:** snapshot mới có thể vô tình chấp nhận regression. Kiểm tra các khác biệt có ý nghĩa trước khi cập nhật.
- **Không có phương án rollback:** thay đổi nhỏ vẫn có thể ảnh hưởng dữ liệu hoặc caller. Xác định cách khôi phục trước khi thay đổi ranh giới quan trọng.

## 16. Checklist giữ thay đổi nhỏ và có thể kiểm thử

Trước khi bắt đầu sửa một vùng mã cũ, hãy kiểm tra:

- [ ] Một hành vi hoặc quy tắc cụ thể đã được chọn.
- [ ] Luồng đầu vào, quy tắc, phụ thuộc và tác động đã được lần theo.
- [ ] Các hành vi hiện tại cần giữ đã được ghi nhận bằng test phù hợp.
- [ ] Bug đã biết được phân biệt với hành vi tương thích cần bảo vệ.
- [ ] Phạm vi thay đổi nhỏ đủ để review và xác minh độc lập.
- [ ] Seam chỉ được tạo ở phụ thuộc đang cản trở kiểm thử.
- [ ] Quy tắc thuần được tách khỏi I/O khi việc tách giúp test rõ hơn.
- [ ] API cũ hoặc caller hiện tại được duy trì tương thích khi cần.
- [ ] Test mới thất bại vì hành vi mong muốn chưa được đáp ứng.
- [ ] Triển khai chỉ thay đổi phần cần thiết cho test.
- [ ] Refactor được thực hiện từng bước và test chạy lại sau mỗi bước.
- [ ] Integration test được bổ sung cho ranh giới lưu trữ hoặc giao tiếp bị ảnh hưởng.
- [ ] Diff và mô tả PR nêu rõ hành vi, test và rủi ro chuyển đổi.
- [ ] Có cách rollback hoặc tắt thay đổi nếu triển khai gặp sự cố.

Giữ phạm vi thay đổi nhỏ giúp nhóm hiểu rõ điều gì đang được thay đổi và có bằng chứng cho từng bước. Trong mã nguồn cũ, hãy bắt đầu bằng một hành vi cụ thể, ghi nhận những gì cần bảo toàn, tạo seam vừa đủ để kiểm thử và cải thiện thiết kế theo từng lát cắt. TDD khi đó trở thành cách làm việc ngay trong hệ thống hiện tại: giảm rủi ro, giữ tương thích và tạo điều kiện để thay thế những phần thực sự cần thay thế khi đã có hiểu biết và kế hoạch rõ ràng.
