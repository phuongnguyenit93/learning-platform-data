# Truyền phụ thuộc tường minh theo nhu cầu sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **Global Data (dữ liệu toàn cục)** trở thành code smell khi thành phần nghiệp vụ đọc hoặc sửa trạng thái chia sẻ mà **chữ ký và cấu trúc phụ thuộc không thể hiện**.
- Phân biệt **hằng số bất biến**, **cấu hình dùng chung**, **dịch vụ có vòng đời do framework quản lý** và **trạng thái mutable toàn cục**, tránh kết luận mọi dữ liệu dùng chung đều sai.
- Chọn cách truyền phụ thuộc phù hợp: **constructor injection**, **method parameter**, **factory/composition root**, **value object**, hoặc **interface/port** chỉ khi có giá trị thực.
- Xác định **đúng consumer cần phụ thuộc**, không thay global bằng một đối tượng `AppContext` hoặc danh sách tham số quá dài truyền xuyên mọi tầng.
- Kiểm chứng bằng **caller, test, lịch sử thay đổi, chỉ số, cấu hình runtime và phạm vi đồng thời**, sau đó refactor từng bước mà vẫn bảo toàn hành vi.

## 1. Global Data là gì?

**Global Data** là dữ liệu hoặc trạng thái có thể được truy cập từ nhiều nơi mà không cần được truyền tường minh qua API thông thường. Trong Java, các biểu hiện thường gặp là:

- Field `static` có thể thay đổi.
- Một singleton chứa cấu hình hoặc trạng thái mà nhiều lớp gọi trực tiếp.
- Service locator hoặc registry toàn cục.
- Cache, bản đồ cấu hình hay trạng thái request được lưu ở vị trí chia sẻ.
- `System.getProperty(...)`, biến môi trường, thời gian hệ thống hoặc cấu hình được đọc trực tiếp ở nhiều nơi.

Không phải tất cả đều xấu. Một hằng số:

```java
public static final int MAX_ITEMS_PER_PAGE = 100;
```

có thể hoàn toàn phù hợp **nếu giá trị thật sự là quy ước cố định, không phụ thuộc môi trường và có một nơi sở hữu rõ**.

Vấn đề đáng điều tra là:

> **Một hàm trông như chỉ phụ thuộc tham số, nhưng hành vi thực tế còn phụ thuộc vào dữ liệu có thể đổi ở nơi khác mà caller không nhìn thấy.**

Ví dụ:

```java
long shippingFeeVnd(long subtotalVnd) {
    return subtotalVnd >= GlobalSettings.freeShippingThresholdVnd
        ? 0L
        : GlobalSettings.standardFeeVnd;
}
```

Nhìn chữ ký, người đọc chỉ thấy `subtotalVnd`. Nhưng kết quả còn phụ thuộc hai trường toàn cục. Nếu test khác thay chúng hoặc một yêu cầu mới cập nhật cấu hình trong lúc hệ thống chạy, cùng một đầu vào có thể cho kết quả khác.

**Code smell là giả thuyết về coupling và khả năng bảo trì, không mặc định là bug.** Cần hiểu nguồn dữ liệu, vòng đời và quyền thay đổi trước khi refactor.

## 2. Vì sao phụ thuộc ngầm làm thay đổi khó hơn?

Một phụ thuộc **tường minh** xuất hiện ở constructor, tham số hàm hoặc hợp đồng của một đối tượng được truyền vào:

```java
QuoteService(ShippingFeePolicy policy);
PriceQuote quote(long eligibleSubtotalVnd);
```

Người đọc có thể thấy `QuoteService` cần một chính sách tính phí, và lúc tạo đối tượng phải cung cấp chính sách đó.

Một phụ thuộc **ngầm** có thể được lấy trực tiếp từ nơi dùng:

```java
final class QuoteService {
    PriceQuote quote(long eligibleSubtotalVnd) {
        long fee = GlobalSettings.feeFor(eligibleSubtotalVnd);
        // ...
        throw new UnsupportedOperationException("Minh họa");
    }
}
```

Điều này thường gây ra bốn vấn đề:

1. **Khó xác định phạm vi ảnh hưởng.** Một lần đổi cấu hình có thể tác động nhiều thành phần không khai báo phụ thuộc.
2. **Khó tạo test độc lập.** Test phải sửa dữ liệu chung, rồi khôi phục đúng trạng thái cho test khác.
3. **Khó kiểm soát vòng đời.** Cấu hình theo request, tenant hoặc thời điểm có thể bị trộn với trạng thái tồn tại suốt tiến trình.
4. **Khó xác định owner.** Nhiều lớp đọc/ghi cùng biến mà không biết nơi nào chịu trách nhiệm bảo vệ bất biến.

Tuy nhiên, **làm lộ mọi chi tiết bằng cách thêm mười tham số vào mọi hàm cũng không phải giải pháp**. Mục tiêu là **phụ thuộc tường minh tại ranh giới nơi nó thực sự cần**, với mô hình đủ gọn và đúng ngữ nghĩa.

## 3. Ba loại dữ liệu thường bị gọi chung là “global”

Trước khi sửa, cần phân loại dữ liệu.

| Loại | Ví dụ | Rủi ro chính | Hướng suy nghĩ |
| --- | --- | --- | --- |
| **Hằng số bất biến thực sự** | Một mã định danh giao thức cố định | Nhầm hằng số nghiệp vụ có thể thay đổi thành quy ước vĩnh viễn | Có thể giữ `static final` nếu hợp đồng rõ |
| **Cấu hình theo lần khởi động** | Ngưỡng phí, timeout, endpoint được đọc khi service khởi động | Các thành phần đọc cấu hình không nhất quán hoặc khó test | Parse một lần ở composition root, truyền giá trị có kiểu |
| **Trạng thái mutable dùng chung lúc chạy** | Feature flag, tỷ giá, trạng thái phiên, cache, bộ đếm | Race condition, thay đổi ngoài ý muốn, đọc giá trị khác phiên bản | Xác định owner, vòng đời, snapshot/version và cách cập nhật |
| **Dữ liệu theo request/tenant** | Locale, người dùng hiện tại, vùng giao hàng | Rò dữ liệu giữa request hoặc sử dụng ngữ cảnh sai | Truyền theo lời gọi hoặc request context ở đúng ranh giới |
| **Nguồn sự thật liên tiến trình** | Số dư, tồn kho, trạng thái đơn trong database | Lost update, đọc cũ, ghi cạnh tranh | Authoritative owner, transaction và hợp đồng đồng bộ |
| **Phụ thuộc tới hệ thống ngoài** | Clock, HTTP client, payment gateway | Test phụ thuộc thời gian/network, coupling vào SDK | Inject interface hoặc đối tượng chuẩn khi có giá trị |

Một trường có `static final` **không bảo đảm nội dung bất biến**. Ví dụ:

```java
static final List<String> ENABLED_MARKETS = new ArrayList<>();
```

Tham chiếu không được gán lại, nhưng nội dung `ArrayList` vẫn mutable. Nếu caller có thể `add` hoặc `clear`, đó là trạng thái chia sẻ cần kiểm soát.

## 4. Ví dụ xuyên suốt: báo giá phụ thuộc cấu hình toàn cục

Giả sử hệ thống đang có quy tắc minh họa:

- Phí giao hàng tiêu chuẩn là **30.000đ**.
- Đơn có tổng tiền **đủ điều kiện từ 500.000đ** được miễn phí giao hàng.
- Tổng tiền đầu vào biểu diễn theo VND, không âm.
- Chưa xét giảm giá, thuế hoặc khu vực giao hàng.
- Giá trị báo giá gồm tổng trước phí, phí và tổng phải trả.

Đây là **đặc tả dùng trong bài**, không phải chính sách mặc định của hệ thống thực. Dự án thật cần xác định ngưỡng áp dụng trước/sau giảm giá, thời điểm chốt giá và cách làm tròn.

### 4.1. Trước: cấu hình có thể bị sửa ở bất kỳ nơi nào

```java
final class GlobalShippingSettings {
    static volatile long freeShippingFromVnd = 500_000L;
    static volatile long standardFeeVnd = 30_000L;

    private GlobalShippingSettings() {}
}

record PriceQuote(
    long eligibleSubtotalVnd,
    long shippingFeeVnd,
    long payableVnd
) {}

final class QuoteService {
    PriceQuote quote(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long fee = eligibleSubtotalVnd
                >= GlobalShippingSettings.freeShippingFromVnd
            ? 0L
            : GlobalShippingSettings.standardFeeVnd;

        return new PriceQuote(
            eligibleSubtotalVnd,
            fee,
            Math.addExact(eligibleSubtotalVnd, fee)
        );
    }
}
```

Phương thức `quote()` nhận một tham số, nhưng **không phải hàm thuần theo đầu vào đó**: kết quả có thể thay đổi vì một nơi khác ghi vào `GlobalShippingSettings`.

Ví dụ một test hoặc một tác vụ vận hành thực hiện:

```java
GlobalShippingSettings.freeShippingFromVnd = 700_000L;
```

thì cùng một lời gọi `quote(600_000L)` sẽ có phí khác trước. Nếu nơi thay đổi không được ghi nhận rõ, đây là dạng **coupling theo thời gian** (*temporal coupling*): phải biết **lúc nào dữ liệu toàn cục đã được đổi** để dự đoán kết quả.

#### Có `volatile` rồi vẫn có vấn đề

`volatile` giúp các thao tác đọc/ghi **từng field** có bảo đảm visibility trong mô hình bộ nhớ Java, nhưng không biến **cặp giá trị liên quan** thành một cấu hình được cập nhật nguyên tử.

Giả sử một luồng cập nhật:

```java
GlobalShippingSettings.freeShippingFromVnd = 700_000L;
GlobalShippingSettings.standardFeeVnd = 35_000L;
```

Luồng khác có thể đọc **ngưỡng mới nhưng phí cũ**, tùy thời điểm xen kẽ. Nếu chính sách yêu cầu cả hai giá trị thuộc cùng một phiên bản, việc đặt hai field riêng biệt là không đủ.

Hơn nữa, `volatile` **không giải quyết** trách nhiệm: ai được sửa, khi nào được sửa, và có nên cho các báo giá trong cùng giao dịch dùng các phiên bản khác nhau không?

### 4.2. Cấu trúc trước cho thấy phụ thuộc ẩn

```mermaid
flowchart TD
    A["CheckoutController"] --> B["QuoteService.quote(subtotal)"]
    B -. "đọc ngầm" .-> C["GlobalShippingSettings"]
    D["Test A"] -->|"ghi ngưỡng"| C
    E["Admin task"] -->|"ghi phí"| C
    F["Another service"] -. "đọc ngầm" .-> C
```

Các mũi tên nét đứt là **phụ thuộc không xuất hiện trên chữ ký hoặc constructor của `QuoteService`**. Hình này chỉ minh họa một tình huống; trong hệ thống thật, cần tìm caller và writer thực tế trước khi kết luận.

## 5. Sau: một đối tượng cấu hình có kiểu và chủ sở hữu rõ

Nếu ngưỡng và phí là cấu hình **cố định cho vòng đời của một `QuoteService`**, ta có thể gom chúng thành một giá trị bất biến:

```java
record ShippingRules(
    long freeShippingFromVnd,
    long standardFeeVnd
) {
    ShippingRules {
        if (freeShippingFromVnd < 0 || standardFeeVnd < 0) {
            throw new IllegalArgumentException("Negative shipping rules");
        }
    }
}
```

Đây là một **value object** chứa các tham số của **một chính sách phí giao hàng**, không phải một túi `AppContext` chứa mọi dữ liệu của ứng dụng.

Hành vi tính phí thuộc một thành phần chuyên trách:

```java
import java.util.Objects;

final class ShippingFeePolicy {
    private final ShippingRules rules;

    ShippingFeePolicy(ShippingRules rules) {
        this.rules = Objects.requireNonNull(rules, "rules");
    }

    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return eligibleSubtotalVnd >= rules.freeShippingFromVnd()
            ? 0L
            : rules.standardFeeVnd();
    }
}
```

Và `QuoteService` nhận đúng policy cần dùng:

```java
import java.util.Objects;

final class QuoteService {
    private final ShippingFeePolicy shippingFeePolicy;

    QuoteService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy =
            Objects.requireNonNull(shippingFeePolicy, "shippingFeePolicy");
    }

    PriceQuote quote(long eligibleSubtotalVnd) {
        long fee = shippingFeePolicy.feeVnd(eligibleSubtotalVnd);
        return new PriceQuote(
            eligibleSubtotalVnd,
            fee,
            Math.addExact(eligibleSubtotalVnd, fee)
        );
    }
}
```

Ở ví dụ này:

- `QuoteService` không biết tên biến môi trường, file cấu hình hay phương thức nạp cấu hình.
- `ShippingFeePolicy` sở hữu quyết định tính phí, không tự tra cứu dữ liệu từ nơi toàn cục.
- `ShippingRules` bảo vệ điều kiện hợp lệ cơ bản của **cặp giá trị cùng chính sách**.
- Test có thể tạo **hai cấu hình khác nhau** mà không phải đổi field `static` dùng chung.
- Một `QuoteService` đã tạo có **phiên bản rule cố định** vì `ShippingRules` là record có các thành phần primitive bất biến.

Điều này làm **ranh giới phụ thuộc rõ hơn**. Chưa thể kết luận toàn bộ ứng dụng an toàn đồng thời hay phù hợp với cập nhật cấu hình nóng; những vấn đề ấy cần thiết kế riêng.

### 5.1. Khởi tạo ở composition root

**Composition root** là nơi lắp ráp các phụ thuộc, thường gần thời điểm khởi động ứng dụng hoặc tạo use case. Ví dụ thuần Java:

```java
ShippingRules rules = new ShippingRules(500_000L, 30_000L);
ShippingFeePolicy policy = new ShippingFeePolicy(rules);
QuoteService quoteService = new QuoteService(policy);

PriceQuote quote = quoteService.quote(499_999L);
// shippingFeeVnd = 30_000L; payableVnd = 529_999L
```

Trong ứng dụng thật, cấu hình có thể đến từ environment, file, secret manager hay dịch vụ cấu hình. Điểm quan trọng là **đọc và xác thực tại ranh giới thích hợp**, rồi truyền giá trị đã được kiểm chứng cho nơi dùng.

**Không nhất thiết tự viết một DI framework** để làm điều này. Constructor bình thường có thể đủ. Framework DI hữu ích khi ứng dụng có vòng đời, scopes và nhiều phụ thuộc cần quản lý, nhưng nó không thay thế việc xác định đúng hợp đồng.

### 5.2. Sơ đồ sau khi chuyển sang phụ thuộc tường minh

```mermaid
flowchart TD
    A["Composition root: đọc và xác thực cấu hình"] --> B["ShippingRules: giá trị bất biến"]
    B --> C["ShippingFeePolicy"]
    C --> D["QuoteService"]
    D --> E["PriceQuote"]
    F["Controller / use case"] -->|"subtotal"| D
```

Chỉ thành phần nào **thật sự dùng policy** mới cần nhận policy. Controller không cần tự nhận `ShippingRules` nếu nó chỉ yêu cầu `QuoteService.quote()`.

## 6. Test chứng minh điều gì đã được cải thiện?

Hãy bảo vệ **quy tắc nghiệp vụ** trước khi đổi cấu trúc và thêm test cho **sự cô lập giữa các đối tượng**.

### 6.1. Test JUnit 5 cho chính sách phí

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy =
        new ShippingFeePolicy(new ShippingRules(500_000L, 30_000L));

    @Test
    void chargesBelowThreshold() {
        assertEquals(30_000L, policy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeExactlyAtThreshold() {
        assertEquals(0L, policy.feeVnd(500_000L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeVnd(-1L)
        );
    }

    @Test
    void rejectsInvalidConfiguration() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingRules(-1L, 30_000L)
        );
    }
}
```

Các test kiểm chứng **đầu vào biên** và bất biến của cấu hình theo giả định trong bài. Chúng chưa bảo vệ mọi trường hợp như tràn số khi tính giá cuối cùng, nội dung đơn, thuế hoặc thanh toán.

### 6.2. Hai instance dùng hai cấu hình mà không gây nhiễu lẫn nhau

Một lợi ích quan trọng của dependency injection là test có thể dựng những môi trường độc lập:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class QuoteServiceTest {
    @Test
    void twoServicesUseTheirOwnShippingRules() {
        QuoteService regionA = new QuoteService(
            new ShippingFeePolicy(new ShippingRules(500_000L, 30_000L))
        );

        QuoteService regionB = new QuoteService(
            new ShippingFeePolicy(new ShippingRules(700_000L, 35_000L))
        );

        PriceQuote quoteA = regionA.quote(600_000L);
        PriceQuote quoteB = regionB.quote(600_000L);

        assertEquals(0L, quoteA.shippingFeeVnd());
        assertEquals(35_000L, quoteB.shippingFeeVnd());
        assertEquals(600_000L, quoteA.payableVnd());
        assertEquals(635_000L, quoteB.payableVnd());
    }
}
```

Đây là **minh họa cấu hình riêng cho các đối tượng**, không khẳng định hệ thống thật có chính sách vùng A/B.

Không test nào phải lưu giá trị toàn cục cũ rồi khôi phục trong `finally` hoặc `@AfterEach`. Hai service cùng tồn tại mà không sửa state dùng chung.

### 6.3. Test bảo vệ cấu trúc không đồng nghĩa test bảo vệ toàn hệ thống

Trước khi chuyển một ứng dụng thật từ global sang injected dependency, còn cần kiểm chứng:

- Tất cả consumer quan trọng nhận đúng phiên bản cấu hình.
- DI registration, application startup và môi trường triển khai hoạt động.
- Đơn/hóa đơn đã chốt dùng **số tiền đã xác nhận**, không tự tính lại theo policy mới.
- Nếu cấu hình được nạp động, cơ chế cập nhật vẫn theo hợp đồng.
- Luồng lỗi và thao tác transaction có giữ thứ tự và kết quả mong đợi không.

**Test xanh chỉ cho những trường hợp đã được kiểm tra**. Nó không chứng minh thiết kế phù hợp với mọi môi trường hoặc xử lý đồng thời.

## 7. Khi nào dùng constructor injection, khi nào truyền tham số?

Truyền phụ thuộc tường minh **không có nghĩa cứ thấy dữ liệu là đưa vào constructor**. Cần xét **vòng đời và trách nhiệm**.

### 7.1. Constructor injection: phụ thuộc ổn định theo vòng đời đối tượng

Thường phù hợp với **dịch vụ hoặc policy** mà một đối tượng luôn cần để thực hiện trách nhiệm:

```java
final class OrderQuoteService {
    private final ShippingFeePolicy shippingFeePolicy;

    OrderQuoteService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = shippingFeePolicy;
    }

    PriceQuote quote(long subtotalVnd) {
        // Dùng shippingFeePolicy để tạo báo giá.
        // ...
        throw new UnsupportedOperationException("Ví dụ cấu trúc");
    }
}
```

Lợi ích:

- Đối tượng không thể được tạo một cách hợp lệ khi thiếu phụ thuộc bắt buộc.
- Test thay được policy bằng cấu hình kiểm soát.
- Cấu trúc constructor cho biết thành phần đang phụ thuộc vào ai.
- Một lần cấu hình có thể áp dụng ổn định trong vòng đời object.

**Nhưng:** constructor không nên nhận hàng chục service nếu đối tượng chỉ làm một việc nhỏ; đó có thể là **Large Class** hoặc trách nhiệm ôm quá rộng, không phải lý do tạo một `AppContext` chung để che chúng.

### 7.2. Method parameter: giá trị thay đổi theo lời gọi

Một giá trị như `Locale`, `ZoneId`, `ShippingRegion` hoặc user-specific `DiscountCode` có thể thay đổi với từng request. Nếu thuật toán cần giá trị ấy cho **mỗi lần gọi**, truyền tham số có thể diễn đạt hợp đồng rõ nhất:

```java
String formatAmount(Money amount, java.util.Locale locale);
long quoteShipping(ShippingRegion region, long eligibleSubtotalVnd);
```

Không nhất thiết phải lưu `locale` trong một singleton hay field mutable để nhiều request thay đổi qua lại.

#### Phân biệt giá trị và dịch vụ

- `Locale locale` thường là **đầu vào của lời gọi**, thay đổi theo người dùng.
- `ShippingFeePolicy policy` thường là **phụ thuộc ổn định** của một thành phần tính giá.
- `PaymentGateway gateway` có thể là **dịch vụ I/O** được inject vào application service.
- `RequestId requestId` có thể là **giá trị theo request** cho tracing, nhưng không nên buộc mọi hàm tính thuần nhận nó nếu không dùng.

### 7.3. Factory hoặc composition root: nơi quyết định implementation

Khi có hai nhà cung cấp hoặc hai bộ cấu hình, **tầng lắp ráp** nên chọn implementation phù hợp và chuyển cho consumer.

Đừng để mỗi hàm thực hiện:

```java
PaymentGateway gateway =
    GlobalServiceLocator.get(PaymentGateway.class);
```

Nếu policy nghiệp vụ phải gọi service locator ở giữa quá trình tính toán, cấu trúc phụ thuộc vẫn bị **ẩn** dù không dùng `static GlobalConfig`.

**Dependency injection có giá trị vì dependency rõ và có thể thay thế**, không vì tên framework. Một service locator toàn cục chuyển việc tìm phụ thuộc sang một API khác nhưng thường giữ rủi ro phụ thuộc ngầm.

### 7.4. Bảng chọn hình thức truyền

| Nhu cầu | Hình thức cân nhắc | Lý do |
| --- | --- | --- |
| Policy cố định trong suốt đời đối tượng | Constructor injection | Rõ phụ thuộc bắt buộc, dễ dựng test |
| Dữ liệu khác nhau theo mỗi request/lời gọi | Tham số hàm hoặc request value object | Không làm lẫn ngữ cảnh giữa request |
| Đọc cấu hình kỹ thuật từ môi trường | Composition root / configuration adapter | Tập trung parse, validation và default |
| Chọn một trong vài gateway ở startup | Factory/DI registration | Consumer chỉ biết hợp đồng cần dùng |
| Cấu hình cập nhật trong khi chạy | Provider/snapshot có hợp đồng rõ | Cần định nghĩa version, tính nhất quán và thời điểm đọc |
| Trạng thái giao dịch đã chốt | Domain aggregate/record lưu có owner | Không phụ thuộc vào giá trị global hiện tại |
| Hằng số toán học hoặc giao thức không đổi | Hằng số có tên | Không cần inject thứ đã cố định |
| Trạng thái tạm một phép tính | Biến cục bộ | Giảm shared state không cần thiết |

## 8. Không thay global bằng một `AppContext` khổng lồ

Một cách “sửa” thường thấy là bọc tất cả biến toàn cục vào một class rồi truyền class đó đến mọi hàm:

```java
record AppContext(
    ShippingRules shippingRules,
    PaymentGateway paymentGateway,
    EmailSender emailSender,
    java.time.Clock clock,
    UserSession userSession,
    DatabaseConnection connection
) {}

long shippingFee(AppContext context, long subtotalVnd) {
    ShippingRules rules = context.shippingRules();
    return subtotalVnd >= rules.freeShippingFromVnd()
        ? 0L
        : rules.standardFeeVnd();
}
```

Trong ví dụ này, phép tính phí **không cần** payment gateway, email, phiên người dùng hay database. Một `AppContext` như vậy làm chữ ký trông ngắn nhưng **che giấu phụ thuộc** và có thể làm dữ liệu nhạy cảm đi qua những nơi không cần biết.

Đây là tình huống có thể liên quan **Long Parameter List trá hình**, **Data Clumps không có ranh giới gắn kết** hoặc **Large Class**.

### Đặt câu hỏi “consumer thực sự cần gì?”

| Consumer | Phụ thuộc thực sự | Dữ liệu không cần truyền |
| --- | --- | --- |
| `ShippingFeePolicy` | `ShippingRules` | Email, user session, database |
| `QuoteService` | `ShippingFeePolicy` | Cấu hình file thô, mailer, gateway |
| `CheckoutService` | Pricing + payment + order repository theo use case | Tùy policy, không cần toàn bộ config của ứng dụng |
| `NotificationService` | Sender + dữ liệu đã chốt của thông báo | Không cần tự tính lại phí theo policy global |
| `InvoicePresenter` | Invoice đã lưu + locale định dạng | Không cần payment gateway hoặc config giá hiện tại |
| Application startup | Nguồn cấu hình, registry và factory cần thiết | Không nên rò toàn bộ vào domain |

Cách hiểu đúng là **truyền dependency theo nhu cầu của thành phần, không truyền “mọi thứ có thể cần”**.

### Khi nào một context object vẫn hợp lý?

Một context mang **dữ liệu gắn kết cho một yêu cầu** có thể hữu ích, ví dụ:

```java
record ShippingQuoteRequest(
    ShippingRegion region,
    long eligibleSubtotalVnd
) {}
```

Hai trường cùng biểu diễn đầu vào của một phép tính báo giá. Điều này khác với một service locator hoặc một `AppContext` chứa những thành phần không liên quan.

Không có quy tắc “context object luôn xấu”. Hãy xem **ý nghĩa, bất biến, vòng đời và nơi sử dụng** của nó.

## 9. Đồng hồ và thời gian: một phụ thuộc ngầm dễ bị bỏ sót

Ngay cả khi không có field `static` do ứng dụng tự định nghĩa, việc đọc thời gian hệ thống trong logic nghiệp vụ vẫn tạo phụ thuộc ngầm.

Ví dụ:

```java
boolean promotionIsActive(java.time.Instant endExclusive) {
    return java.time.Instant.now().isBefore(endExclusive);
}
```

Kết quả phụ thuộc **thời điểm chạy**. Test gần ranh giới thời gian có thể thất bại không ổn định.

Nếu chức năng thực sự cần thời gian hiện tại, có thể truyền `Clock` vào thành phần dùng nó:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class PromotionWindow {
    private final Clock clock;

    PromotionWindow(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    boolean isActive(Instant endExclusive) {
        Objects.requireNonNull(endExclusive, "endExclusive");
        return clock.instant().isBefore(endExclusive);
    }
}
```

Test dùng clock cố định:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PromotionWindowTest {
    @Test
    void usesExplicitClockAtBoundary() {
        Instant now = Instant.parse("2026-03-01T00:00:00Z");
        Clock fixed = Clock.fixed(now, ZoneOffset.UTC);
        PromotionWindow window = new PromotionWindow(fixed);

        assertTrue(
            window.isActive(Instant.parse("2026-03-01T00:00:01Z"))
        );

        assertFalse(
            window.isActive(Instant.parse("2026-03-01T00:00:00Z"))
        );
    }
}
```

**Điểm quan trọng:** chỉ `PromotionWindow` cần `Clock` trong ví dụ, không phải tất cả phương thức tính giá. Tương tự, việc đọc thời gian một lần ở đầu use case rồi truyền `Instant now` cho các phép tính thuần cũng có thể tốt nếu cần **một thời điểm nhất quán trong toàn luồng**.

Không nên inject `Clock` vào mọi entity chỉ để tránh `Instant.now()` ở một nơi.

## 10. Khi cấu hình thay đổi trong lúc chạy

Bài học trước sử dụng `ShippingRules` bất biến **trong vòng đời object**. Nhưng có hệ thống cho phép cập nhật mức phí tại runtime theo tenant hoặc phiên bản chính sách.

Nếu cần cập nhật, hãy trả lời trước:

1. **Ai được thay đổi?** Quản trị cấu hình, dịch vụ pricing hay một workflow phê duyệt?
2. **Cặp giá trị nào phải nhất quán?** Ngưỡng và phí có phải thuộc cùng một phiên bản?
3. **Khi nào đọc phiên bản mới?** Mỗi lần báo giá, mỗi request hay mỗi đợt triển khai?
4. **Phí được chốt khi nào?** Khi xem báo giá, xác nhận đơn hay ghi giao dịch?
5. **Dữ liệu lịch sử được xử lý ra sao?** Có tự tính lại khi chính sách đổi không?
6. **Hệ thống có nhiều instance không?** Cập nhật một JVM có đủ không?

### 10.1. Một provider có hợp đồng rõ có thể phù hợp

Thay vì hai field global `volatile`, có thể biểu diễn cấu hình dưới dạng một snapshot:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class ShippingRulesProvider {
    private final AtomicReference<ShippingRules> current;

    ShippingRulesProvider(ShippingRules initial) {
        current = new AtomicReference<>(
            Objects.requireNonNull(initial, "initial")
        );
    }

    ShippingRules snapshot() {
        return current.get();
    }

    void replace(ShippingRules next) {
        current.set(Objects.requireNonNull(next, "next"));
    }
}
```

Nếu use case cần **một snapshot nhất quán** cho mỗi lần báo giá, tầng điều phối có thể lấy:

```java
ShippingRules rulesForThisQuote = provider.snapshot();
ShippingFeePolicy policy = new ShippingFeePolicy(rulesForThisQuote);
long fee = policy.feeVnd(eligibleSubtotalVnd);
```

Ở đây `AtomicReference` cho phép **thay một tham chiếu tới cả record bất biến** thay vì cập nhật từng trường rời rạc. Tuy nhiên:

- Không chứng minh policy được cập nhật đồng bộ giữa **nhiều JVM**.
- Không định nghĩa ai được phép gọi `replace()`.
- Không bảo đảm cùng một yêu cầu luôn dùng một phiên bản nếu nó tự gọi `snapshot()` nhiều lần ở các thời điểm khác nhau.
- Không tự bảo vệ những nơi đã lưu phí giao dịch hoặc dữ liệu lịch sử.
- Không thay thế kiểm soát phiên bản, audit và quy trình phê duyệt cấu hình.

Trong hệ thống có nhiều policy thật, có thể cần **versioned snapshot hoặc effective date**. Đừng thêm chúng chỉ vì “có thể cần một ngày nào đó”.

### 10.2. Đặt provider đúng nơi dùng, không truyền tràn lan

Nếu chỉ application service chịu trách nhiệm chọn policy hiện hành, hãy cho **application service** nhận provider, lấy snapshot và chuyển **giá trị đã cố định cho use case** xuống hàm tính.

Đừng bắt một phép tính thuần gọi provider toàn cục mỗi khi đọc một thông số. Như vậy vừa tái tạo coupling, vừa có nguy cơ thấy các phiên bản khác nhau trong cùng phép tính.

## 11. Test song song và phạm vi tác động

Một global mutable field thường làm test có **thứ tự chạy ảnh hưởng kết quả**:

```java
@Test
void testWithDiscountedThreshold() {
    GlobalShippingSettings.freeShippingFromVnd = 700_000L;
    // Nếu không khôi phục, test khác có thể bị ảnh hưởng.
}
```

Một số nhóm khắc phục bằng cách sao lưu giá trị rồi khôi phục sau mỗi test. Điều đó giảm rủi ro nhưng vẫn có thể gặp vấn đề khi **test chạy song song** hoặc một tác vụ khác dùng cùng biến.

Khi dependencies tường minh, mỗi test có thể dựng object riêng:

```java
ShippingRules firstRules = new ShippingRules(500_000L, 30_000L);
ShippingRules secondRules = new ShippingRules(700_000L, 35_000L);
```

Điều này giúp loại một lớp **shared mutable state trong memory** giữa các test. Tuy nhiên, nếu test vẫn dùng database, file, network hoặc static cache dùng chung, cần quản lý những phụ thuộc đó riêng; không suy ra “đã inject là không còn race condition”.

### Mốc kiểm tra có ý nghĩa

- Test A và B dùng cấu hình khác nhau có chạy độc lập mà không sửa global?
- Kết quả có bị ảnh hưởng bởi thứ tự thực thi test?
- Một instance của service được nhiều thread dùng có giữ trạng thái mutable ngoài dự kiến?
- Snapshot theo request có được sử dụng nhất quán?
- Với hệ thống liên tiến trình, cập nhật cấu hình và dữ liệu giao dịch có hợp đồng đồng bộ phù hợp?

**Không dùng các test này để kết luận hệ thống phân tán an toàn** khi chưa kiểm tra database, transaction, version và cơ chế thực tế.

## 12. Đừng nhầm dependency injection với “mọi thứ là interface”

Một cải thiện khác dễ bị lạm dụng là tạo interface cho mỗi giá trị và class:

```java
interface IShippingThresholdProvider {
    long getThreshold();
}

interface IShippingFeeProvider {
    long getFee();
}
```

Nếu chỉ có một cặp giá trị bất biến và không có nhu cầu thay thế độc lập, điều này có thể tạo **Premature Generalization** hoặc **Lazy Class**: nhiều tầng, ít ý nghĩa mới.

Một `ShippingRules` record và `ShippingFeePolicy` có thể đủ. Ngược lại, interface cho `PaymentGateway` có thể rất có giá trị nếu nó **cô lập SDK thanh toán khỏi domain** ngay cả khi chỉ có một nhà cung cấp.

Hãy đánh giá **hợp đồng, vòng đời và nơi ra quyết định** trước khi tạo interface.

### Hướng phụ thuộc cũng quan trọng

Nếu domain service nhận một SDK HTTP cụ thể, thay vì nhận một port có hợp đồng nghiệp vụ, dependency tuy tường minh nhưng vẫn có thể **sai tầng**. Có thể cần một interface nhỏ phản ánh nhu cầu của domain.

Nếu một tính toán thuần chỉ cần giá trị `ShippingRules`, việc truyền cả `IConfigurationServerClient` lại tạo coupling với hạ tầng mà phép tính không cần.

**Explicit dependency không đồng nghĩa nhiều dependency.** Đích đến là **dependency ít nhất có ý nghĩa đủ để thực hiện trách nhiệm**.

## 13. Khi không nên xóa global hoặc singleton

Global Data là **tín hiệu điều tra**, không phải lệnh refactor mọi thứ.

### 13.1. Hằng số thực sự bất biến

Những hằng số toán học hoặc mã giao thức được định nghĩa bởi hợp đồng có thể phù hợp dưới dạng hằng số dùng chung. Nếu chúng không có khả năng đổi theo môi trường hay chính sách, truyền qua constructor chỉ làm code rườm rà hơn.

### 13.2. Logger và cơ chế quan sát

Logger được tạo theo lớp hoặc framework có thể là cách dùng chung hợp lý. Không cần bắt mọi phép tính nhận logger chỉ để làm rõ một phụ thuộc kỹ thuật không ảnh hưởng kết quả nghiệp vụ.

Nhưng nếu logger được cấu hình với **dữ liệu nhạy cảm theo request** hoặc một trace context đang bị lưu sai scope, vẫn phải kiểm tra ranh giới và vòng đời.

### 13.3. DI-managed singleton có state hợp lý

Một singleton **stateless** hoặc lưu cấu hình bất biến, dùng chung vì hiệu quả, có thể phù hợp. Điều cần kiểm tra là:

- Nó có mutable state thuộc request/tenant không?
- Nó có thread-safe theo hợp đồng không?
- Người dùng của nó có khai báo phụ thuộc qua constructor không?
- Nó có thực sự là nơi sở hữu quyết định hoặc chỉ là service locator toàn cục?

**Singleton không đồng nghĩa Global Data smell** nếu quyền truy cập, state và vòng đời được quản lý rõ. Ngược lại, một singleton được inject nhưng chứa cấu hình mutable không kiểm soát vẫn có thể có smell.

### 13.4. Dữ liệu có một owner dùng chung ở hạ tầng

Cache hoặc connection pool có thể được quản lý tập trung theo yêu cầu hiệu năng và tài nguyên. Điều này không tự động sai, miễn là owner, chính sách nhất quán, cách làm mới và giới hạn truy cập rõ ràng.

Không nên copy toàn bộ cache cho từng consumer chỉ để “tránh global”; chi phí vận hành có thể tăng mà rủi ro không giảm.

## 14. Liên hệ với các code smell khác

Việc truyền dependency tường minh không chỉ liên quan Global Data mà còn giúp kiểm chứng ranh giới trách nhiệm.

| Smell | Quan hệ thường gặp |
| --- | --- |
| **Long Method** | Một hàm vừa đọc cấu hình global, tính giá, thanh toán và gửi email; tách trách nhiệm có thể làm rõ dependency của từng bước |
| **Large Class** | Constructor đòi hàng chục service có thể bộc lộ lớp ôm nhiều lý do thay đổi |
| **Duplicate Code** | Mỗi nơi tự đọc và diễn giải cùng ngưỡng phí; chuyển sang policy có owner có thể tập trung quy tắc |
| **Feature Envy** | Một service truy cập sâu vào trạng thái của đối tượng khác để thực hiện quy tắc thuộc owner đó |
| **Shotgun Surgery** | Đổi một chính sách global buộc sửa nhiều caller/giả định; cần phân biệt sửa lan rộng với cập nhật các tầng hợp lệ |
| **Long Parameter List** | Truyền tất cả dependency vào mọi hàm có thể tạo danh sách dài; cần chọn đúng nơi nhận |
| **Data Clumps** | Một bộ tham số luôn đi cùng nhau có thể trở thành value object thật sự, như `ShippingRules` |
| **Mutable Data** | Shared state có nhiều writer làm rủi ro tăng; chủ sở hữu và snapshot nhất quán có thể quan trọng hơn cú pháp truyền |
| **Lazy Class / Middle Man** | Thêm nhiều lớp forwarding để “inject dependency” có thể chỉ che giấu lời gọi |
| **Premature Generalization** | Tạo interface/provider cho mọi hằng số có thể làm thiết kế phức tạp hơn giá trị thực |

**Một dấu hiệu không chứng minh tất cả smell khác.** Ví dụ có nhiều constructor parameter chưa đủ kết luận Large Class; cần xem trách nhiệm và lý do thay đổi độc lập.

## 15. Cách thu thập bằng chứng trước khi sửa

Hãy viết một giả thuyết có thể bị bác bỏ:

> “`QuoteService` đọc hai giá trị mutable từ `GlobalShippingSettings` nên kết quả không chỉ phụ thuộc vào input; test có thể ảnh hưởng lẫn nhau và việc thay chính sách khó xác định consumer. Tôi sẽ tìm tất cả reader/writer, test trạng thái biên, kiểm tra vòng đời cấu hình và chuyển dependency vào đúng policy nếu có bằng chứng.”

### 15.1. Bản đồ reader/writer

| Dữ liệu | Ai đọc? | Ai ghi? | Thời điểm ghi | Owner đề xuất |
| --- | --- | --- | --- | --- |
| Ngưỡng miễn phí | Quote/pricing | Config loader? Admin task? | Startup hay runtime? | Pricing configuration owner |
| Phí tiêu chuẩn | Quote/pricing | Config loader? Admin task? | Startup hay runtime? | Cùng phiên bản chính sách phí |
| Locale theo request | Presenter/UI | Request handler | Mỗi request | Request input, không phải global |
| Thời gian hiện tại | Promotion eligibility | Nguồn thời gian hệ thống | Theo thời điểm thực thi | Clock/instant truyền đúng nơi |
| Phí đã chốt trên đơn | Invoice/email/report | Checkout confirmation | Khi xác nhận đơn | Order/transaction record |
| Tồn kho khả dụng | Checkout, vận hành | Inventory owner | Nhiều lệnh cạnh tranh | Inventory service + DB transaction |

Dấu hỏi trong bảng mang nghĩa **chưa có bằng chứng từ hệ thống thực**. Không nên tự ghi owner hay thời điểm ghi như một sự thật trước khi điều tra.

### 15.2. Đọc caller và nguồn cấu hình

Tìm các yếu tố:

1. Nơi định nghĩa, đọc và ghi field `static` hoặc singleton state.
2. Nơi gọi `System.getProperty`, `System.getenv` hoặc config client trực tiếp.
3. Nơi lấy service từ registry hoặc service locator toàn cục.
4. Các phương thức phụ thuộc thời gian hệ thống, random generator hoặc locale mặc định.
5. Các đoạn khởi tạo DI, profile/tenant/config override và điểm nạp động.
6. Đường đi từ input đến **quyết định nghiệp vụ** và nơi dữ liệu được chốt.
7. Cấu hình có bị đổi giữa lúc cùng request đang tính hay không.

Nếu chỉ tìm `static`, bạn có thể bỏ sót singleton mutable, ThreadLocal, framework registry hoặc môi trường. Ngược lại, **không được coi mọi `static final` là rủi ro**.

### 15.3. Test theo giả thuyết

Một bộ kiểm chứng có ý nghĩa có thể gồm:

- Hai instance khác cấu hình cho kết quả khác nhau **mà không ảnh hưởng nhau**.
- Dữ liệu sai bị từ chối **tại ranh giới cấu hình**.
- Các kết quả dưới/đúng/trên ngưỡng không thay đổi khi refactor.
- Time-dependent logic dùng clock/instant cố định ở test.
- Cấu hình startup, DI wiring và artifact triển khai phù hợp.
- Nếu có hot reload, một request dùng một policy snapshot nhất quán.
- Các luồng hóa đơn và email đọc số tiền đã chốt, không tính lại theo cấu hình mới.

Đối với nhiều worker hoặc service, có thể cần test/tài liệu về phiên bản cấu hình và transaction, không chỉ test class cục bộ.

### 15.4. Lịch sử thay đổi

Đọc commit/PR và bug liên quan:

- Có test bị ảnh hưởng bởi thứ tự chạy hoặc vì một test quên reset global?
- Một lần đổi ngưỡng có phải sửa nhiều công thức hoặc nhiều nơi đọc config?
- Có sự cố vì production và staging dùng nguồn cấu hình khác nhau?
- Có bug vì một request đọc ngưỡng mới và mức phí cũ?
- Global được tạo để phục vụ ranh giới nào? Ranh giới đó còn cần thiết không?

**Không mặc định** rằng một commit thay nhiều file là Shotgun Surgery. Khi đổi chính sách thật, API, UI, DB và test có thể phải cùng thay đổi vì lý do hợp lệ.

### 15.5. Chỉ số để định vị, không để phán quyết

| Tín hiệu/chỉ số | Gợi ý | Giới hạn |
| --- | --- | --- |
| Số reader của một global | Phạm vi ảnh hưởng tiềm năng | Dùng chung một hằng số bất biến có thể hợp lý |
| Số writer và thời điểm ghi | Rủi ro race/side effect ẩn | Một owner có thể có nhiều thao tác ghi hợp lệ |
| Số test phụ thuộc việc reset state | Dấu hiệu coupling giữa test | Test có thể chia sẻ DB/file chứ không chỉ global |
| Số config key đọc trực tiếp trong domain | Phụ thuộc hạ tầng rải rác | Một boundary adapter đọc config là hợp lý |
| Số constructor dependency | Cơ hội đánh giá trách nhiệm của lớp | Nhiều dependency có thể hợp lệ cho orchestrator |
| Số field không dùng của context | Dấu hiệu truyền quá rộng | Một context có hợp đồng riêng vẫn có thể cần đủ dữ liệu |
| Lỗi hồi quy và co-change | Tác động bảo trì quan sát được | Phụ thuộc phạm vi đo và cách tổ chức commit |
| Độ phức tạp và LOC | Gợi ý nơi cần đọc kỹ hơn | Không đo trực tiếp sự rõ ràng của phụ thuộc |

Không có ngưỡng phổ quát như “hơn hai consumer là phải inject” hoặc “một setter static là không chấp nhận được”. Cần đối chiếu phạm vi, bất biến và cách vận hành.

## 16. Refactor từng bước thay vì đổi toàn bộ một lần

Một lộ trình nhỏ và có thể kiểm chứng:

1. **Chọn một quyết định nghiệp vụ** đang đọc global, ví dụ ngưỡng miễn phí vận chuyển.
2. **Định nghĩa hợp đồng hiện tại**: giá trị, đơn vị, nguồn cấu hình, điều kiện lỗi và thời điểm có hiệu lực.
3. **Thêm test bảo vệ**: kết quả biên và khả năng cô lập, test tích hợp nếu cấu hình được framework nạp.
4. **Tạo giá trị có tên** như `ShippingRules`, không copy toàn bộ global state vào một context chung.
5. **Đưa logic về nơi sở hữu** như `ShippingFeePolicy` và inject dependency ở constructor nếu ổn định.
6. **Lắp ráp ở composition root**, để business logic không tự đọc environment hoặc service locator.
7. **Chuyển caller từng bước**; có thể dùng adapter tạm khi API cần tương thích, nhưng tránh hai nguồn sự thật lâu dài.
8. **Kiểm chứng runtime và test**: kết quả, lỗi, DI, cấu hình, dữ liệu chốt và độ độc lập giữa test.
9. **Loại đường global cũ khi đã an toàn**, ghi rõ ranh giới đã được xác minh.
10. **Đánh giá lại**: dependency đã rõ hơn chưa? Có phát sinh Long Parameter List, AppContext hoặc wrapper thừa không?

### Khi API cũ cần giữ tạm

Một wrapper có thể tồn tại để chuyển đổi caller, nhưng cần xác định nó có còn đọc **global cũ** hay đã gọi **owner mới**. Nếu cả hai chạy song song mà không có quy tắc nguồn sự thật, nguy cơ kết quả lệch rất cao.

Khi có consumer ngoài hoặc cấu hình nạp động, kiểm tra phản chiếu, DI, public API và các phiên bản đang hỗ trợ trước khi bỏ đường cũ. Xóa global nội bộ đôi khi là refactoring; xóa API công khai đang có người dùng là **thay đổi hợp đồng**.

### Tách việc đổi cấu trúc khỏi đổi chính sách

Trong ví dụ, chuyển từ global sang `ShippingRules` mà **không đổi 500.000đ/30.000đ** là một mục tiêu refactor.

Nếu đồng thời thay ngưỡng lên 700.000đ, đó là **thay đổi nghiệp vụ**, có expected value và thời điểm hiệu lực riêng. Nên xác minh riêng để dễ chẩn đoán lỗi hồi quy.

## 17. Sơ đồ quyết định theo vòng đời và nhu cầu

```mermaid
flowchart TD
    A["Phát hiện dữ liệu toàn cục hoặc phụ thuộc ngầm"] --> B{"Giá trị thật sự bất biến và có hợp đồng cố định?"}
    B -->|"Có"| C["Có thể giữ hằng số hoặc immutable shared value"]
    B -->|"Không / chưa rõ"| D["Xác định owner, reader, writer và thời điểm dùng"]
    D --> E{"Giá trị ổn định suốt vòng đời consumer?"}
    E -->|"Có"| F["Constructor injection từ composition root"]
    E -->|"Không, theo lời gọi"| G["Method parameter / request value object"]
    E -->|"Cập nhật runtime"| H["Provider có version/snapshot và owner rõ"]
    F --> I["Kiểm chứng test, caller, runtime và lịch sử"]
    G --> I
    H --> I
    C --> I
    I --> J{"Phụ thuộc đã vừa đủ, hành vi được bảo vệ?"}
    J -->|"Chưa"| K["Xem lại ranh giới, tránh AppContext / coupling"]
    J -->|"Rồi"| L["Dừng và ghi rủi ro còn lại"]
```

Sơ đồ là khung suy luận. Một trường hợp có thể kết hợp nhiều cách: service nhận policy ở constructor, method nhận dữ liệu request, còn composition root đọc config từ môi trường.

## 18. Những sai lầm phổ biến

1. **“Mọi `static` đều là Global Data smell.”** Hằng số bất biến hoặc tiện ích thuần có thể hợp lý.
2. **“Đặt `static final` là bất biến hoàn toàn.”** Một collection mutable vẫn có thể đổi nội dung.
3. **“Có `volatile` là đủ giải quyết cấu hình toàn cục.”** Visibility từng field không bảo đảm snapshot nhiều field nguyên tử hoặc owner rõ.
4. **“Chuyển tất cả global thành `AppContext` là xong.”** Chỉ che phụ thuộc, có thể phát tán dữ liệu và tăng coupling.
5. **“Mọi hàm phải nhận đủ mọi dependency qua tham số.”** Có thể tạo Long Parameter List và làm luồng chính khó đọc.
6. **“Constructor injection luôn đúng với dữ liệu theo request.”** Một singleton giữ `UserSession` mutable dễ làm lẫn ngữ cảnh giữa người dùng.
7. **“Dùng DI framework là hết state toàn cục.”** Singleton mutable vẫn có thể là nguồn race, dù được inject.
8. **“Cứ có một dependency thì tạo interface.”** Có thể gây Premature Generalization; cần xem hợp đồng và ranh giới.
9. **“Inject được service nghĩa là phù hợp tầng.”** Domain vẫn có thể phụ thuộc SDK ngoài không cần thiết.
10. **“Có test unit xanh là cấu hình production đúng.”** Còn DI, environment, tenant, artifact và cập nhật runtime cần kiểm tra.
11. **“Cứ đọc cấu hình lại ở mọi bước là luôn cập nhật.”** Một giao dịch có thể dùng nhiều phiên bản policy không nhất quán.
12. **“Dữ liệu snapshot bất biến đồng nghĩa transaction nguyên tử.”** Đây là hai bảo đảm khác nhau.
13. **“Đổi cách truy cập cấu hình tiện thể đổi ngưỡng phí.”** Refactor và thay đổi nghiệp vụ cần được xác minh riêng.
14. **“Một service có nhiều field private thì không có shared-state risk.”** Phạm vi instance, alias và cách dùng đồng thời mới là vấn đề.
15. **“Ít file thay đổi nghĩa là refactor thành công.”** Cần xem khả năng đọc, nơi sở hữu, test và rủi ro còn lại.

## 19. Bài tập thực hành

### Tình huống A — Ngưỡng miễn phí ở biến static

Một ứng dụng có:

```java
final class Settings {
    static long freeShippingFromVnd = 500_000L;
}
```

Ba service khác nhau đọc field này, và các test thay giá trị rồi reset.

**Câu hỏi:**

1. Field có thể thay đổi lúc runtime hay chỉ ở startup?
2. Ai là owner của chính sách phí, ai là consumer?
3. Nếu chuyển sang `ShippingRules` và `ShippingFeePolicy`, service nào cần policy?
4. Test nào chứng minh hai cấu hình khác nhau không gây ảnh hưởng lẫn nhau?
5. Khi nào vẫn có thể giữ một hằng số bất biến thay vì inject?

### Tình huống B — Locale theo request

Một web app dùng:

```java
GlobalSettings.currentLocale = request.locale();
String text = invoiceFormatter.format(invoice);
```

Nhiều request được xử lý đồng thời.

**Câu hỏi:**

1. Vì sao locale dùng chung toàn tiến trình có thể gây lỗi?
2. Nên truyền `Locale` theo lời gọi hay giữ trong field theo request?
3. Có cần truyền locale vào repository tính phí hay chỉ cho formatter?
4. Những test nào phát hiện nội dung hóa đơn bị định dạng bằng locale của request khác?

### Tình huống C — Đồng hồ hệ thống trong khuyến mãi

Một `PromotionService` gọi `Instant.now()` ở nhiều bước khác nhau của một giao dịch.

**Câu hỏi:**

1. Việc đọc thời gian nhiều lần gây bất nhất thế nào ở ranh giới hết hạn?
2. Nên inject `Clock` hay truyền một `Instant now` đã được chọn?
3. Thành phần nào chịu trách nhiệm chọn thời điểm áp dụng ưu đãi?
4. Test clock cố định nào bảo vệ ngay trước, đúng và sau thời điểm hết hạn?

### Tình huống D — Hot reload cấu hình khi có nhiều server

Một admin đổi đồng thời ngưỡng miễn phí và phí tiêu chuẩn. Ứng dụng chạy trên nhiều instance, mỗi instance hiện giữ hai field `volatile`.

**Câu hỏi:**

1. Vì sao hai field `volatile` không bảo đảm một cặp cấu hình nhất quán?
2. `AtomicReference<ShippingRules>` có thể giải quyết phần nào trong một JVM?
3. Nếu chính sách được chốt cho một đơn, hệ thống phải lưu gì để giữ lịch sử?
4. Khi nhiều instance nhận config khác thời điểm, owner và cơ chế version/distribution cần được xác định thế nào?
5. Test nào có thể kiểm chứng trên nhiều instance thay vì chỉ trong một object?

### Tình huống E — Service locator che giấu dependency

Một `CheckoutService` không có constructor parameter, nhưng bên trong gọi:

```java
PaymentGateway gateway =
    GlobalServiceLocator.get(PaymentGateway.class);
```

**Câu hỏi:**

1. Phụ thuộc thật của service là gì?
2. Đổi sang constructor injection có lợi ích test và đọc mã nào?
3. Nên đưa `PaymentGateway` interface về tầng nào để tránh domain phụ thuộc SDK cụ thể?
4. Khi nào một registry có thể vẫn hợp lệ, ví dụ composition root hoặc plugin loader?

### Bài tập tổng hợp: ghi hồ sơ quyết định

Chọn một global hoặc một dependency ẩn trong dự án giả định. Lập bảng:

| Nội dung | Cần ghi nhận |
| --- | --- |
| Dữ liệu/phụ thuộc | Tên, đơn vị, nguồn và lý do tồn tại |
| Phạm vi | Local, request, singleton, process, tenant, database |
| Reader và writer | Ai đọc/ghi, trong điều kiện nào |
| Bất biến/vòng đời | Giá trị phải nhất quán trong khoảng thời gian nào |
| Owner | Component chịu trách nhiệm quyết định/cập nhật |
| Hợp đồng cần giữ | Kết quả, lỗi, side effect, public API, dữ liệu lịch sử |
| Dependency tối thiểu | Consumer thực sự cần policy, value, clock hoặc gateway nào |
| Hình thức truyền | Constructor, method parameter, composition root, provider |
| Test cần có | Test biên, cô lập test, runtime/DI, concurrency nếu liên quan |
| Bằng chứng phản bác | Khi nào global hiện tại là lựa chọn có căn cứ |
| Điểm dừng | Phụ thuộc rõ, hành vi đúng, không tạo context khổng lồ |

Sau đó kết luận **GIỮ / TRUYỀN TƯỜNG MINH / THAY ĐỔI OWNER / CHƯA ĐỦ BẰNG CHỨNG**. Nêu lý do cụ thể thay vì áp dụng quy tắc “mọi static phải xóa”.

## Ghi nhớ

**Truyền phụ thuộc tường minh theo nhu cầu sử dụng là cách giảm coupling do Global Data mà không thay bằng một cấu trúc dư thừa khác.** Hãy phân biệt hằng số bất biến, cấu hình theo startup, dữ liệu request và trạng thái mutable runtime; xác định owner và vòng đời của từng loại. Cho mỗi consumer nhận **đúng giá trị hoặc dịch vụ nó cần** qua constructor, tham số hoặc ranh giới lắp ráp phù hợp. Kiểm chứng bằng caller, test, lịch sử và phạm vi vận hành; giữ nguyên hành vi, dữ liệu đã chốt và các boundary có giá trị. Mục tiêu không phải xóa mọi singleton, mà là làm **trách nhiệm và phụ thuộc đủ rõ để hiểu, kiểm thử và thay đổi an toàn**.
