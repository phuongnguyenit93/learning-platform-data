# Giữ API phục vụ nghiệp vụ thay vì mở chi tiết chỉ để kiểm thử

Trong Test-Driven Development (TDD), kiểm thử cần xác nhận hành vi mà phần mềm cam kết cung cấp. Vì vậy, hãy ưu tiên gọi **API có ý nghĩa nghiệp vụ** của thành phần thay vì mở các phương thức, trường dữ liệu hoặc trạng thái nội bộ chỉ để kiểm thử có thể truy cập chúng.

Một API phục vụ nghiệp vụ diễn đạt điều người dùng hoặc thành phần gọi muốn thực hiện, chẳng hạn `quoteFor`, `placeOrder`, `authorizePayment` hoặc `registerAccount`. Kiểm thử qua API này có thể xác nhận đầu vào, kết quả, lỗi và tác dụng phụ mà bên gọi thực sự phụ thuộc. Cách kiểm thử đó cho phép đổi tên phương thức private, tách lớp hoặc thay thuật toán mà không phải sửa hàng loạt kiểm thử chỉ vì cấu trúc nội bộ đã thay đổi.

Ngược lại, nếu đổi một phương thức private thành `public`, thêm getter chỉ để đọc biến nội bộ hoặc tạo `calculateForTest()` để kiểm thử gọi trực tiếp, ta đang làm rộng bề mặt sử dụng của mã vì nhu cầu của bộ kiểm thử. Điều này dễ biến chi tiết triển khai thành hợp đồng ngoài ý muốn, làm mã khó bảo trì và khiến kiểm thử gắn chặt với cấu trúc hiện tại.

## API nghiệp vụ là gì?

API trong bài này không chỉ có nghĩa là endpoint HTTP hoặc phương thức Java mang từ khóa `public`. Đó là ranh giới mà một thành phần cung cấp cho người sử dụng nó. Tùy kiến trúc, ranh giới đó có thể là:

- Một use case hoặc application service, ví dụ `placeOrder(command)`.
- Một phương thức trên đối tượng miền, ví dụ `order.cancel(reason)`.
- Một cổng (port) mà thành phần khác gọi, ví dụ `PaymentGateway.authorize(request)`.
- Một endpoint HTTP, thông điệp hoặc hợp đồng sự kiện.
- Một interface nội bộ của module được các package khác trong module sử dụng.

API tốt dùng ngôn ngữ của nghiệp vụ, thể hiện mục đích và giới hạn trách nhiệm. Nó không yêu cầu người gọi biết ứng dụng lưu cache thế nào, dùng thuật toán nào, có bao nhiêu bước private hoặc tên biến tạm là gì.

| API phục vụ nghiệp vụ | Chi tiết triển khai |
|---|---|
| `quoteFor(request)` | `calculateBaseRate()`, `applyThresholdBranch()` |
| `placeOrder(command)` | `validateLineAtIndex(2)`, `setInternalFlag(true)` |
| `authorizePayment(request)` | `buildGatewayPayloadV3()` |
| `order.cancel(reason)` | `changeStatusField()` |
| Kết quả và lỗi theo hợp đồng | Biến cache, thứ tự gọi helper, cấu trúc map nội bộ |

Một phương thức có thể mang từ khóa `public` nhưng vẫn là API nội bộ của một module chưa export package đó. Ngược lại, một hàm package-private có thể là điểm truy cập phù hợp cho kiểm thử trong cùng package. Hãy xác định ranh giới theo người sử dụng và hợp đồng thực tế, không chỉ dựa vào modifier của Java.

## Vì sao không nên mở chi tiết chỉ để kiểm thử?

**Tăng bề mặt hợp đồng.** Khi một helper nội bộ trở thành public, những lớp khác có thể bắt đầu gọi nó. Sau đó, đổi tên hoặc thay cách tính có thể phá vỡ người dùng mới dù ban đầu phương thức chỉ tồn tại để giúp một test gọi được.

**Kiểm thử dễ hỏng khi refactor.** Nếu test gọi `calculateDiscountBeforeTax()` trực tiếp, việc gộp phương thức này vào `quoteFor()` có thể làm test hỏng dù kết quả nghiệp vụ vẫn đúng. Bộ kiểm thử khi đó đang bảo vệ cấu trúc thay vì bảo vệ hành vi.

**Khuyến khích thiết kế ngược từ test.** Getter và setter chỉ để thiết lập hoặc đọc trạng thái nội bộ có thể làm lộ dữ liệu mà đối tượng cần tự bảo vệ. Một test có thể bắt đầu phụ thuộc vào trạng thái trung gian vốn không phải điều bên gọi cần biết.

**Tạo nhiều đường gọi không được hỗ trợ.** Nếu có cả `placeOrder()` và `placeOrderForTest()`, hai đường gọi có thể xử lý validation, transaction hoặc phụ thuộc khác nhau. Mã sản phẩm phải duy trì những đường gọi không có ý nghĩa nghiệp vụ.

**Che khuất vấn đề thiết kế thật.** Khi một lớp khó kiểm thử qua API của nó, nguyên nhân có thể là lớp đang làm quá nhiều việc, tự tạo phụ thuộc, trộn logic nghiệp vụ với I/O hoặc thiếu một ranh giới có ý nghĩa. Mở tất cả phương thức private không giải quyết được các vấn đề đó.

## Ví dụ: kiểm thử báo giá giao hàng qua API nghiệp vụ

Giả sử cửa hàng có quy tắc: đơn hàng có subtotal từ 500.000 đồng trở lên được miễn phí giao hàng. Với đơn hàng dưới ngưỡng, phí lấy từ nhà cung cấp mức phí theo khu vực. Kết quả báo giá gồm phí và thời gian dự kiến.

API mà phần checkout cần dùng là `quoteFor(request)`. Bên gọi không cần biết dịch vụ dùng helper nào để xác định ngưỡng miễn phí.

```java
record ShippingRequest(int subtotal, String zone) {}

record ShippingRate(int fee, int estimatedDays) {}

record ShippingQuote(int fee, int estimatedDays) {}

interface ShippingRateProvider {
    ShippingRate rateFor(String zone);
}

final class ShippingQuoteService {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;

    private final ShippingRateProvider rateProvider;

    ShippingQuoteService(ShippingRateProvider rateProvider) {
        this.rateProvider = rateProvider;
    }

    ShippingQuote quoteFor(ShippingRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Request is required");
        }
        if (request.subtotal() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        ShippingRate rate = rateProvider.rateFor(request.zone());
        int fee = qualifiesForFreeShipping(request.subtotal())
                ? 0
                : rate.fee();

        return new ShippingQuote(fee, rate.estimatedDays());
    }

    private boolean qualifiesForFreeShipping(int subtotal) {
        return subtotal >= FREE_SHIPPING_THRESHOLD;
    }
}
```

`qualifiesForFreeShipping` là chi tiết triển khai. Nó vẫn private vì người gọi dịch vụ chỉ cần yêu cầu báo giá. Trong ví dụ, dịch vụ và các kiểu request/result/provider cùng thuộc một package nên API nghiệp vụ có thể là package-private. Nếu thành phần cần được dùng từ package hoặc module khác, hãy đưa các kiểu ở ranh giới thành những kiểu public/exported riêng theo hợp đồng thực tế. Ta có thể kiểm thử quy tắc thông qua kết quả của `quoteFor`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class ShippingQuoteServiceTest {
    @Test
    void waivesShippingFeeAtMinimumSubtotal() {
        ShippingQuoteService service = new ShippingQuoteService(
                zone -> new ShippingRate(30_000, 2)
        );

        ShippingQuote quote = service.quoteFor(
                new ShippingRequest(500_000, "CITY")
        );

        assertEquals(new ShippingQuote(0, 2), quote);
    }

    @Test
    void chargesProviderRateBelowMinimumSubtotal() {
        ShippingQuoteService service = new ShippingQuoteService(
                zone -> new ShippingRate(30_000, 2)
        );

        ShippingQuote quote = service.quoteFor(
                new ShippingRequest(499_999, "CITY")
        );

        assertEquals(new ShippingQuote(30_000, 2), quote);
    }

    @Test
    void rejectsNegativeSubtotalBeforeRequestingRate() {
        AtomicInteger calls = new AtomicInteger();
        ShippingQuoteService service = new ShippingQuoteService(zone -> {
            calls.incrementAndGet();
            return new ShippingRate(30_000, 2);
        });

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quoteFor(new ShippingRequest(-1, "CITY"))
        );
        assertEquals(0, calls.get());
    }
}
```

Các kiểm thử mô tả điều mà bên checkout cần biết: báo giá tại ngưỡng, báo giá dưới ngưỡng và hành vi với đầu vào không hợp lệ. Stub `ShippingRateProvider` làm cho phản hồi từ phụ thuộc ổn định, không cần gọi dịch vụ giao hàng thật. Kiểm thử không cần biết tên hoặc cách triển khai của `qualifiesForFreeShipping`.

Ví dụ giả định Java 17 và JUnit 5, dùng `record` để giá trị kết quả có phép so sánh bằng phù hợp. Trong dự án thực tế, các lớp và record có thể nằm ở file riêng; đoạn mã được gom lại để tập trung vào ranh giới API.

## Tạo test seam qua phụ thuộc có ý nghĩa

Một *test seam* là điểm mà tại đó kiểm thử có thể thay thế hoặc điều khiển một phần phụ thuộc để quan sát hành vi một cách tái lập. Cách tạo seam tốt thường là dùng ranh giới đã có ý nghĩa trong thiết kế, chẳng hạn cổng truy cập dữ liệu, cổng thanh toán, nguồn thời gian hoặc bộ phát thông báo.

Ví dụ trên dùng `ShippingRateProvider`. Dịch vụ báo giá cần một mức phí theo khu vực; nó không cần biết mức phí đến từ HTTP, cơ sở dữ liệu hay bảng cấu hình trong bộ nhớ. Interface này vừa diễn tả nhu cầu của nghiệp vụ, vừa cho phép test cung cấp stub.

Các cách tạo seam thường gặp:

| Cách làm | Khi phù hợp | Điều cần tránh |
|---|---|---|
| Constructor injection | Thành phần cần một phụ thuộc trong suốt vòng đời. | Tạo interface cho mọi lớp dù không có ranh giới hoặc nhu cầu thay thế rõ ràng. |
| Tham số phương thức | Một giá trị thay đổi theo từng lần gọi, ví dụ thời điểm hoặc chính sách. | Truyền quá nhiều tham số kỹ thuật làm API khó dùng. |
| Port/interface | Có ranh giới giữa nghiệp vụ và hạ tầng như repository hoặc gateway. | Đặt interface chỉ để mock một helper private. |
| Clock hoặc nguồn thời gian | Hành vi phụ thuộc ngày giờ, hạn dùng hoặc thời điểm. | Gọi trực tiếp đồng hồ hệ thống trong logic cần kiểm thử xác định. |
| Fake/stub trong test | Cần điều khiển dữ liệu và lỗi của phụ thuộc. | Mô phỏng quá nhiều chi tiết nội bộ không thuộc hợp đồng. |

Không cần thêm interface nếu một hàm thuần có thể nhận dữ liệu qua tham số và trả kết quả trực tiếp. Cũng không cần tiêm phụ thuộc cho mọi đối tượng giá trị. Chỉ tạo seam ở nơi nó làm rõ trách nhiệm, kiểm soát tác dụng phụ hoặc tách nghiệp vụ khỏi hạ tầng.

## Khi một quy tắc nội bộ đủ lớn để trở thành đối tượng miền

Không phải mọi logic đều nên nằm trong một lớp dịch vụ lớn. Nếu một quy tắc có ý nghĩa nghiệp vụ riêng, nhiều trường hợp biên hoặc được nhiều use case sử dụng, có thể tách nó thành một đối tượng miền có API nhỏ và rõ nghĩa.

Ví dụ, nếu chính sách miễn phí giao hàng có nhiều điều kiện theo loại khách hàng, khu vực, trọng lượng và thời gian chiến dịch, nó có thể trở thành `FreeShippingPolicy`. Đây là một khái niệm nghiệp vụ, không phải một lớp được tạo chỉ để test truy cập private method.

```java
final class FreeShippingPolicy {
    private final int minimumSubtotal;

    FreeShippingPolicy(int minimumSubtotal) {
        if (minimumSubtotal < 0) {
            throw new IllegalArgumentException("Threshold must not be negative");
        }
        this.minimumSubtotal = minimumSubtotal;
    }

    boolean appliesTo(int subtotal) {
        return subtotal >= minimumSubtotal;
    }
}
```

Lớp này có trách nhiệm và ngôn ngữ nghiệp vụ rõ ràng. Có thể kiểm thử trực tiếp `appliesTo` vì đây là API của chính đối tượng chính sách:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class FreeShippingPolicyTest {
    private final FreeShippingPolicy policy = new FreeShippingPolicy(500_000);

    @Test
    void doesNotApplyBelowThreshold() {
        assertFalse(policy.appliesTo(499_999));
    }

    @Test
    void appliesAtThreshold() {
        assertTrue(policy.appliesTo(500_000));
    }
}
```

Nếu chính sách chỉ được dùng trong package nghiệp vụ, lớp và phương thức có thể để package-private như ví dụ. Test đặt trong cùng package có thể gọi API package-private mà không cần export nó thành API công khai cho toàn ứng dụng. Nếu chính sách là một phần của hợp đồng module hoặc được nhiều module sử dụng, hãy thiết kế visibility theo ranh giới thực tế.

Tiêu chí tách lớp nên là trách nhiệm và khái niệm miền, không phải “phương thức này khó test nên cần public”. Một đối tượng mới nên có tên diễn đạt được ý nghĩa, có dữ liệu hoặc quy tắc thuộc về nó và có lý do tồn tại ngoài việc làm hài lòng test runner.

## Kiểm thử hành vi quan sát được thay vì trạng thái nội bộ

Một kiểm thử tốt thường xác nhận một hoặc nhiều điều sau:

- Giá trị trả về hoặc kết quả nghiệp vụ.
- Trạng thái đối tượng mà bên gọi được phép quan sát qua API.
- Dữ liệu được lưu hoặc thay đổi tại ranh giới repository.
- Sự kiện hoặc yêu cầu được gửi đến cổng bên ngoài khi đó là một phần hợp đồng.
- Ngoại lệ hoặc lỗi được phân loại đúng.
- Một thao tác không xảy ra khi điều kiện nghiệp vụ không cho phép.

Ví dụ, với chức năng đặt hàng, có thể kiểm tra rằng đơn hàng được tạo ở trạng thái đã xác nhận sau khi thanh toán thành công. Không cần đọc trực tiếp một biến private `internalStatus` nếu API trả về `OrderStatus` đã là thông tin mà thành phần gọi cần biết.

Tuy nhiên, không phải mọi tương tác đều phải bỏ qua. Nếu hợp đồng yêu cầu “không gửi yêu cầu thu tiền khi đơn hàng chưa hợp lệ”, việc xác nhận cổng thanh toán không được gọi là một kiểm tra hợp lệ vì lời gọi đó có ý nghĩa nghiệp vụ và có thể tạo tác dụng phụ. Hãy xác minh tương tác tại ranh giới bên ngoài, không xác minh thứ tự gọi các helper private chỉ vì cấu trúc hiện tại được viết như vậy.

## Khi nào nên xác minh tương tác?

Kiểm tra tương tác có ích khi chính tương tác là một phần của hợp đồng. Ví dụ:

- Một giao dịch chỉ được capture đúng một lần.
- Không gửi email xác nhận khi đơn hàng chưa được chấp nhận.
- Khi đầu vào không hợp lệ, không gọi dịch vụ ngoài.
- Sự kiện `OrderPlaced` phải được phát sau khi đơn hàng được lưu thành công.
- Khi retry, yêu cầu phải dùng cùng idempotency key.

Ngược lại, việc xác minh một lớp gọi `validate()` trước `calculate()` hoặc gọi ba helper private theo thứ tự cố định thường kiểm tra cách triển khai. Nếu có thể thay đổi thứ tự nội bộ mà kết quả và hợp đồng vẫn đúng, test không nên khóa chặt thứ tự đó.

Với Mockito, ví dụ sau kiểm tra một tương tác có ý nghĩa:

```java
verify(paymentGateway, never()).capture(any());
```

Điều này phù hợp khi hợp đồng nghiệp vụ quy định đơn hàng không hợp lệ không được thu tiền. Không nên dùng `verify` để kiểm tra mọi lời gọi nội bộ, vì test sẽ trở nên mong manh khi tái cấu trúc.

## Những cách mở API chỉ để kiểm thử nên tránh

### Đổi private thành public

```java
public boolean isEligibleForFreeShipping(int subtotal) {
    return subtotal >= 500_000;
}
```

Nếu phương thức chỉ là một bước tính toán riêng trong `ShippingQuoteService`, mở nó thành public khiến người dùng bên ngoài có thể phụ thuộc vào một chi tiết không được thiết kế như hợp đồng. Hãy kiểm thử qua `quoteFor`, hoặc tách `FreeShippingPolicy` nếu đó là một khái niệm miền độc lập.

### Thêm getter cho trạng thái không thuộc hợp đồng

```java
public Map<String, ShippingRate> getInternalRateCache() {
    return rateCache;
}
```

Getter này làm lộ cách cache được tổ chức. Test có thể bắt đầu phụ thuộc vào số phần tử hoặc cấu trúc map, dù bên gọi chỉ cần một báo giá. Nếu cần kiểm tra cache, xác định hành vi có ý nghĩa như thời gian sống, làm mới hoặc không truy vấn lặp lại; kiểm thử thông qua API và một spy ở ranh giới provider khi tương tác đó thuộc mục tiêu.

### Tạo phương thức chỉ dành cho test

```java
public int calculateDiscountForTest(int subtotal) {
    return privateDiscountCalculation(subtotal);
}
```

Phương thức này không diễn đạt nghiệp vụ và không nên trở thành một phần API sản phẩm. Nếu phép tính có ý nghĩa riêng, tạo một policy có tên nghiệp vụ; nếu không, giữ helper private và kiểm tra kết quả qua use case.

### Dùng reflection để gọi private method

Reflection có thể truy cập phương thức private nhưng thường tạo kiểm thử gắn chặt với tên, chữ ký và cấu trúc nội bộ. Đổi tên helper có thể làm test hỏng dù hành vi không đổi. Chỉ dùng reflection trong các trường hợp công cụ chuyên biệt hoặc kiểm tra ràng buộc kỹ thuật thực sự không thể quan sát qua API; đây không nên là cách mặc định cho unit test nghiệp vụ.

## Quy trình TDD khi kiểm thử khó qua API hiện tại

Khi viết test mà thấy cần mở một chi tiết nội bộ, hãy dừng lại và đánh giá thiết kế theo các bước:

1. **Mô tả hành vi của người gọi.** Viết test bằng ngôn ngữ nghiệp vụ: ai yêu cầu gì, với dữ liệu nào và cần nhận kết quả nào?
2. **Xác định API hiện tại.** Tìm use case, domain method hoặc contract mà thành phần khác thực sự sử dụng.
3. **Xem test đang cần biết điều gì.** Nếu test cần tên helper, biến private hoặc thứ tự gọi nội bộ, có thể nó đang kiểm tra sai ranh giới.
4. **Xác định nguyên nhân khó kiểm thử.** Lớp có quá nhiều trách nhiệm? Tự tạo kết nối? Đọc đồng hồ? Gọi dịch vụ trực tiếp? Hay quy tắc nghiệp vụ chưa có tên riêng?
5. **Tạo seam ở ranh giới có ý nghĩa.** Tiêm một repository, gateway, clock hoặc nguồn dữ liệu khi đó là phụ thuộc thực của use case.
6. **Tách khái niệm miền nếu có lý do.** Nếu một quy tắc phức tạp và độc lập, tạo policy hoặc value object có API diễn đạt đúng quy tắc.
7. **Viết kiểm thử qua API đó.** Xác nhận Red bằng lỗi assertion liên quan, không phải lỗi setup hoặc discovery.
8. **Triển khai tối thiểu và refactor.** Giữ chi tiết không thuộc hợp đồng ở private hoặc package-private; chạy lại kiểm thử sau mỗi thay đổi.
9. **Rà soát bề mặt API.** Xóa các phương thức, getter hoặc setter chỉ được tạo để phục vụ test nếu chúng đã được thêm trong quá trình thiết kế và không có người dùng nghiệp vụ thực sự.

```mermaid
flowchart TD
    A[Viết test cho hành vi] --> B{Test cần truy cập chi tiết nội bộ?}
    B -->|Không| C[Chạy test qua API nghiệp vụ]
    B -->|Có| D[Phân tích nguyên nhân khó test]
    D --> E{Có phụ thuộc bên ngoài?}
    E -->|Có| F[Tạo port và inject phụ thuộc]
    E -->|Không| G{Quy tắc có ý nghĩa miền riêng?}
    G -->|Có| H[Tách policy hoặc value object]
    G -->|Không| I[Giữ helper private, test qua use case]
    F --> C
    H --> C
    I --> C
    C --> J[Red rồi Green]
    J --> K[Refactor và rà soát API]
```

## Thiết kế API dễ kiểm thử mà vẫn dễ sử dụng

Một API tốt thường có các đặc điểm sau:

**Diễn đạt mục đích.** Tên phương thức và kiểu dữ liệu cho biết người gọi muốn làm gì. `quoteFor(request)` rõ mục đích hơn `calculate(int, boolean, String)` nếu các tham số không thể hiện được ý nghĩa.

**Nhận dữ liệu cần thiết một cách tường minh.** Đưa phụ thuộc vào constructor hoặc tham số giúp kiểm thử điều khiển được hành vi. Tránh truy cập service locator hoặc tạo client HTTP bên trong phương thức nghiệp vụ.

**Trả kết quả có ý nghĩa.** Dùng kiểu kết quả thể hiện dữ liệu và trạng thái cần thiết. Tránh buộc test đọc trường private hoặc phân tích log để suy ra kết quả.

**Phân loại lỗi theo hợp đồng.** Không biến timeout thành not-found hoặc dùng `null` cho nhiều tình huống. Kiểu lỗi rõ giúp test kiểm tra được quyết định nghiệp vụ.

**Giữ trách nhiệm gọn.** Nếu API cần quá nhiều tham số hoặc test cần chuẩn bị quá nhiều đối tượng không liên quan, có thể thành phần đang làm quá nhiều việc. Tách use case hoặc đối tượng miền theo trách nhiệm thực tế.

**Ổn định ở ranh giới, linh hoạt bên trong.** Người gọi dựa vào hợp đồng của API; nhóm phát triển có thể thay đổi helper, collection, thuật toán và cấu trúc nội bộ miễn là hợp đồng được giữ.

Không cần biến mọi API thành một lớp trừu tượng phức tạp. Với một hàm thuần nhỏ, một phương thức rõ tên và tham số đơn giản có thể là thiết kế tốt nhất. Mục tiêu là làm cho API phù hợp với công việc nghiệp vụ và cung cấp đủ điểm quan sát cho kiểm thử.

## Những sai lầm thường gặp

- **Mở phương thức private thành public để test gọi trực tiếp:** làm lộ chi tiết nội bộ và tạo hợp đồng ngoài ý muốn. Kiểm thử qua API nghiệp vụ hoặc tách khái niệm miền có trách nhiệm riêng.
- **Thêm getter/setter cho mọi trường:** làm đối tượng mất khả năng bảo vệ bất biến. Chỉ cung cấp dữ liệu mà bên gọi thực sự cần.
- **Tạo interface chỉ để mock helper:** tăng độ phức tạp mà không tạo ranh giới kiến trúc có ý nghĩa. Chỉ trừu tượng hóa phụ thuộc hoặc khái niệm có lý do rõ.
- **Dùng reflection làm cách kiểm thử mặc định:** gắn test vào tên và cấu trúc private. Ưu tiên hành vi quan sát được.
- **Kiểm tra thứ tự gọi helper:** khóa chặt cách triển khai. Chỉ xác minh thứ tự khi nó là một phần của hợp đồng tác dụng phụ.
- **Chỉ kiểm thử qua API đầu cuối rất lớn:** có thể làm phản hồi chậm và khó định vị lỗi. Bổ sung API nhỏ ở cấp use case hoặc policy có ý nghĩa.
- **Tách lớp chỉ để mỗi lớp có một test riêng:** làm phân mảnh thiết kế. Tách theo trách nhiệm và khái niệm miền, không theo số lượng test.
- **Không kiểm tra ranh giới hạ tầng:** unit test với stub không chứng minh adapter thật hoạt động. Bổ sung integration test cho repository, gateway hoặc serialization khi cần.
- **Cho rằng API phải public trong Java:** modifier không tự định nghĩa hợp đồng. Chọn public, protected, package-private hoặc module export theo phạm vi người dùng thực tế.

## Checklist xem xét API và kiểm thử

- [ ] Tên API diễn đạt một hành động hoặc quy tắc nghiệp vụ mà bên gọi hiểu được.
- [ ] Kiểm thử xác nhận kết quả, lỗi hoặc tác dụng phụ có ý nghĩa với bên gọi.
- [ ] Test không cần đọc biến private, gọi helper private hoặc phụ thuộc vào thứ tự xử lý nội bộ.
- [ ] Phụ thuộc ngoài được điều khiển qua ranh giới có ý nghĩa và có thể thay bằng stub/fake khi kiểm thử đơn vị.
- [ ] Quy tắc phức tạp được tách thành đối tượng miền chỉ khi nó có trách nhiệm độc lập.
- [ ] Visibility của lớp và phương thức phản ánh phạm vi sử dụng thật, không được mở rộng chỉ để test truy cập.
- [ ] Tương tác chỉ được xác minh khi nó là một phần của hợp đồng nghiệp vụ.
- [ ] Có kiểm thử tích hợp cho những ranh giới mà test double không thể xác nhận.
- [ ] Có thể đổi tên hoặc tổ chức lại helper nội bộ mà không phải sửa các kiểm thử hành vi.

Giữ API phục vụ nghiệp vụ giúp TDD tạo ra thiết kế mà bên gọi có thể hiểu và tin cậy. Kiểm thử qua ranh giới có ý nghĩa, điều khiển phụ thuộc bằng test seam phù hợp và tách quy tắc miền khi cần sẽ giữ được tính đóng gói của mã. Nhờ đó, nhóm có thể refactor chi tiết bên trong tự do hơn trong khi bộ kiểm thử tiếp tục bảo vệ hành vi mà phần mềm đã cam kết.
