# Nhận diện thời gian, số ngẫu nhiên và môi trường như nguồn bất định

Một kiểm thử đáng tin cậy cần cho cùng một đầu vào và cùng điều kiện được kiểm soát thì tạo ra cùng kết quả. Tuy nhiên, mã ứng dụng thường đọc thời gian hiện tại, tạo số ngẫu nhiên hoặc dựa vào cấu hình của máy đang chạy. Những giá trị này có thể thay đổi giữa hai lần chạy, giữa máy phát triển và CI, hoặc ngay trong lúc một kiểm thử đang thực hiện. Nếu chúng ảnh hưởng trực tiếp đến kết quả mà không được kiểm soát, kiểm thử có thể chập chờn và khó tái hiện lỗi.

Trong Test-Driven Development (TDD), cần nhận diện các nguồn bất định sớm và đưa chúng qua những ranh giới có thể kiểm soát. Thời gian có thể được cung cấp bằng `Clock`, nguồn ngẫu nhiên có thể được tiêm qua một abstraction hoặc seed xác định, còn cấu hình môi trường nên được đọc ở adapter rồi truyền vào ứng dụng dưới dạng giá trị rõ ràng. Mục tiêu là kiểm thử có thể lặp lại mà hành vi production vẫn sử dụng thời gian, randomness và cấu hình thực tế.

Các ví dụ Java dùng API hiện đại, gồm `record` (Java 16 trở lên), `Files.readString`/`Files.writeString` (Java 11 trở lên) và `RandomGenerator` (Java 17 trở lên ở phần tổng hợp). Với dự án dùng JDK cũ hơn, thay các API này bằng lớp thông thường, API I/O tương thích hoặc `Random` theo phiên bản đang hỗ trợ.

## 1. Tính xác định và nguồn bất định

Một phép kiểm thử có tính xác định (deterministic) khi cùng điều kiện đầu vào và cùng trạng thái phụ thuộc được kiểm soát sẽ cho cùng kết quả. Một kiểm thử mất tính xác định khi kết quả bị chi phối bởi yếu tố thay đổi ngoài ý muốn hoặc không được khai báo trong dữ liệu chuẩn bị.

Ví dụ, kiểm thử hàm `calculateTotal(items)` thường có thể xác định nếu hàm chỉ tính từ danh sách đầu vào. Nhưng nếu hàm còn tự đọc thời gian hệ thống để áp dụng khuyến mãi, gọi `new Random()` để chọn ưu đãi, hoặc đọc một biến môi trường để đổi thuế suất, kết quả có thể khác giữa các lần chạy.

Ba nhóm nguồn bất định thường gặp:

| Nguồn | Giá trị có thể thay đổi | Ví dụ ảnh hưởng đến kiểm thử |
|---|---|---|
| Thời gian | Ngày, giờ, múi giờ, thời điểm hết hạn | Kiểm thử coupon hết hạn đạt hôm nay nhưng thất bại ngày mai. |
| Số ngẫu nhiên | Seed, thứ tự sinh, UUID, token, lựa chọn ngẫu nhiên | Kiểm thử chọn phần tử khác nhau ở mỗi lần chạy. |
| Môi trường | Biến môi trường, system property, locale, charset, thư mục, dịch vụ ngoài | Kết quả định dạng ngày hoặc cấu hình endpoint khác trên CI. |

Ngoài ba nhóm chính, lịch thực thi thread, thứ tự xử lý message, thời điểm phản hồi mạng và trạng thái tài nguyên dùng chung cũng có thể gây bất định. Khi điều tra flaky test, hãy tìm mọi nguồn bên ngoài đầu vào tường minh của ca kiểm thử.

## 2. Nhận diện thời gian như nguồn bất định

### 2.1. Các cách đọc thời gian ngầm

Trong Java, những lời gọi sau lấy giá trị từ đồng hồ hoặc cấu hình hệ thống tại thời điểm chạy:

- `Instant.now()` và `LocalDate.now()` đọc thời gian hiện tại.
- `System.currentTimeMillis()` đọc thời gian hệ thống; `System.nanoTime()` cung cấp bộ đếm đơn điệu để đo khoảng thời gian, không phải thời gian lịch.
- `ZoneId.systemDefault()` lấy múi giờ mặc định của máy.
- `LocalDateTime.now()` dùng đồng hồ và múi giờ mặc định.

Nếu logic nghiệp vụ gọi trực tiếp các API này, kiểm thử khó quyết định chính xác “bây giờ” là thời điểm nào. Một kiểm thử cho hạn thanh toán có thể đạt lúc chạy ban đầu, nhưng khi qua ngày mới hoặc qua ranh giới múi giờ sẽ có kết quả khác.

Ví dụ có rủi ro:

```java
import java.time.LocalDate;

final class Coupon {
    private final LocalDate expiresOn;

    Coupon(LocalDate expiresOn) {
        this.expiresOn = expiresOn;
    }

    boolean isExpired() {
        return LocalDate.now().isAfter(expiresOn);
    }
}
```

Test của `isExpired()` phải dựa vào ngày thực tế. Nó có thể đổi kết quả khi ngày chạy thay đổi, và khó kiểm tra chính xác ngày hết hạn.

### 2.2. Tiêm `Clock` để kiểm soát thời gian

`java.time.Clock` là abstraction tiêu chuẩn để cung cấp thời gian hiện tại. Hãy truyền clock vào thành phần cần biết thời gian thay vì gọi `now()` trực tiếp:

```java
import java.time.Clock;
import java.time.LocalDate;

final class Coupon {
    private final LocalDate expiresOn;
    private final Clock clock;

    Coupon(LocalDate expiresOn, Clock clock) {
        this.expiresOn = expiresOn;
        this.clock = clock;
    }

    boolean isExpired() {
        return LocalDate.now(clock).isAfter(expiresOn);
    }
}
```

Trong production, có thể truyền `Clock.systemUTC()` hoặc một clock được cấu hình theo múi giờ nghiệp vụ. Trong kiểm thử, dùng `Clock.fixed()` để cố định thời điểm:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CouponTest {
    private static final Instant NOW = Instant.parse("2026-06-15T10:00:00Z");

    @Test
    void isNotExpiredOnItsExpiryDate() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        Coupon coupon = new Coupon(LocalDate.of(2026, 6, 15), clock);

        assertFalse(coupon.isExpired());
    }

    @Test
    void isExpiredAfterItsExpiryDate() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        Coupon coupon = new Coupon(LocalDate.of(2026, 6, 14), clock);

        assertTrue(coupon.isExpired());
    }
}
```

Hai test luôn dùng cùng thời điểm `NOW`, bất kể chạy ngày nào. Expected được tính từ quy tắc đã định nghĩa: coupon chỉ hết hạn khi ngày hiện tại sau ngày hết hạn. Nếu chính sách quy định hết hạn ngay đầu ngày ghi trên coupon, hãy sửa điều kiện và các ví dụ theo yêu cầu đó.

### 2.3. Kiểm tra ranh giới thời gian

Thời gian thường có các ranh giới dễ gây lỗi:

- Ngay trước, đúng tại và ngay sau thời điểm hết hạn.
- Nửa đêm khi ngày lịch thay đổi.
- Cuối tháng, cuối năm và năm nhuận.
- Chuyển đổi giữa UTC và múi giờ địa phương.
- Giờ mùa hè (DST) tại các vùng có áp dụng.
- Timestamp có độ chính xác giây, mili giây hoặc nano giây khác nhau.

Hãy viết test cho các mốc cụ thể thay vì dùng `Thread.sleep()` để chờ thời gian trôi qua. `sleep` làm test chậm, phụ thuộc lịch thực thi và có thể vẫn không rơi đúng vào thời điểm cần kiểm tra.

Nếu cần thời gian tiến triển, có thể dùng `Clock.offset()` để tạo clock lệch từ một clock gốc cố định, hoặc định nghĩa một clock giả có thể điều khiển trong test. Với nghiệp vụ ngày lịch, truyền `ZoneId` rõ ràng và kiểm tra quy tắc theo múi giờ đã được xác nhận.

Ví dụ, không nên giả định máy CI dùng cùng múi giờ với máy phát triển:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = LocalDate.now(clock.withZone(businessZone));
```

Múi giờ phải đến từ chính sách nghiệp vụ hoặc cấu hình tường minh, không lấy mặc định hệ điều hành nếu nó có thể làm thay đổi ý nghĩa ngày giờ.

## 3. Nhận diện số ngẫu nhiên như nguồn bất định

### 3.1. Các cách tạo dữ liệu ngẫu nhiên

Ứng dụng có thể dùng randomness cho nhiều mục đích:

- Chọn một phần tử ngẫu nhiên từ danh sách.
- Tạo dữ liệu thử, mã tham chiếu hoặc UUID.
- Phân phối thử nghiệm A/B hoặc chọn biến thể.
- Sinh backoff ngẫu nhiên cho retry.
- Tạo token bảo mật hoặc nonce.

Các API như `new Random()`, `Math.random()`, `UUID.randomUUID()` và `SecureRandom` không nên bị gọi ngầm bên trong logic mà kiểm thử cần xác nhận một kết quả cụ thể. Mỗi lần chạy có thể sinh giá trị khác nhau. Với `SecureRandom`, tính khó dự đoán là yêu cầu bảo mật; không được làm yếu nó trong production chỉ để test dễ hơn.

Ví dụ, logic tự tạo nguồn random:

```java
import java.util.List;
import java.util.Random;

final class PrizePicker {
    String pick(List<String> prizes) {
        return prizes.get(new Random().nextInt(prizes.size()));
    }
}
```

Test khó xác nhận phần tử cụ thể vì mỗi lần gọi có thể chọn phần tử khác.

### 3.2. Tiêm nguồn ngẫu nhiên có seed xác định

Nếu thuật toán thực sự cần randomness giả lập, truyền nguồn random vào từ bên ngoài. Có thể dùng `java.util.Random` với seed cố định trong test:

```java
import java.util.List;
import java.util.Random;

final class PrizePicker {
    private final Random random;

    PrizePicker(Random random) {
        this.random = random;
    }

    String pick(List<String> prizes) {
        if (prizes.isEmpty()) {
            throw new IllegalArgumentException("Prize list cannot be empty");
        }
        return prizes.get(random.nextInt(prizes.size()));
    }
}
```

Trong kiểm thử, cung cấp một seed cố định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class PrizePickerTest {
    @Test
    void choosesTheSamePrizeForTheSameSeedAndInput() {
        PrizePicker picker = new PrizePicker(new Random(12345L));

        String result = picker.pick(List.of("BOOK", "MUG", "VOUCHER"));

        assertEquals("VOUCHER", result);
    }
}
```

Giá trị expected trong ví dụ cần được xác nhận với phiên bản Java và thuật toán random được dự án sử dụng; nếu muốn tránh phụ thuộc vào chi tiết chuỗi số giả ngẫu nhiên, hãy dùng một fake cung cấp giá trị đã định trước. Một seed cố định làm cho chuỗi sinh số có thể lặp lại trong cùng thuật toán và môi trường tương thích, nhưng test vẫn phụ thuộc vào số lần gọi và thứ tự tiêu thụ giá trị random.

### 3.3. Dùng fake khi muốn kiểm tra nhánh cụ thể

Nếu mục tiêu không phải kiểm tra thuật toán random mà là kiểm tra cách ứng dụng phản ứng với kết quả, hãy tạo abstraction nhỏ hoặc truyền hàm cung cấp giá trị. Fake cho phép test chọn chính xác đầu ra:

```java
import java.util.List;
import java.util.function.IntUnaryOperator;

final class PrizePicker {
    private final IntUnaryOperator nextIndex;

    PrizePicker(IntUnaryOperator nextIndex) {
        this.nextIndex = nextIndex;
    }

    String pick(List<String> prizes) {
        if (prizes.isEmpty()) {
            throw new IllegalArgumentException("Prize list cannot be empty");
        }
        int index = nextIndex.applyAsInt(prizes.size());
        if (index < 0 || index >= prizes.size()) {
            throw new IllegalStateException("Random source returned an invalid index");
        }
        return prizes.get(index);
    }
}
```

Test có thể ép chọn phần tử đầu hoặc cuối:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class PrizePickerFakeTest {
    @Test
    void returnsThePrizeAtTheProvidedIndex() {
        PrizePicker picker = new PrizePicker(bound -> bound - 1);

        assertEquals("VOUCHER", picker.pick(List.of("BOOK", "MUG", "VOUCHER")));
    }
}
```

Fake này giúp kiểm tra nhánh mà không phụ thuộc chuỗi số random. Trong production, có thể truyền lambda dùng `ThreadLocalRandom.current().nextInt(bound)` hoặc một adapter tương ứng. Nếu dùng `SecureRandom` cho token, tạo port riêng như `TokenGenerator` và dùng fake trong unit test; không thay nguồn bảo mật bằng `Random` trong ứng dụng thật.

### 3.4. Ghi seed khi kiểm thử sinh dữ liệu ngẫu nhiên

Property-based testing hoặc fuzz testing có thể sinh nhiều đầu vào ngẫu nhiên để tìm trường hợp lỗi. Khi một trường hợp thất bại, cần ghi lại seed và dữ liệu đã sinh để tái hiện. Nếu framework hỗ trợ replay seed, dùng đúng seed đó trong lần chạy tiếp theo.

Randomness có ích để khám phá không gian đầu vào, nhưng không nên khiến kết quả kiểm thử không thể giải thích. Giữ một bộ ví dụ hồi quy tường minh cho lỗi đã tìm được, kể cả khi lỗi ban đầu được phát hiện bằng sinh dữ liệu.

## 4. Nhận diện môi trường như nguồn bất định

“Môi trường” gồm mọi cấu hình và tài nguyên bên ngoài có thể khác giữa máy cá nhân, máy CI, container và production.

### 4.1. Biến môi trường và system properties

Các lời gọi như `System.getenv("PAYMENT_URL")` và `System.getProperty("feature.enabled")` đọc trạng thái của tiến trình. Nếu mã nghiệp vụ đọc trực tiếp các giá trị này, test phải phụ thuộc cấu hình của máy chạy.

Thay vì đọc biến môi trường ở sâu trong domain hoặc use case, hãy đọc nó tại composition root hoặc configuration adapter, xác thực rồi truyền cấu hình vào thành phần cần dùng:

```java
record PaymentSettings(String endpoint, boolean enabled) {
    PaymentSettings {
        if (endpoint == null || endpoint.isBlank()) {
            throw new IllegalArgumentException("Payment endpoint is required");
        }
    }
}

final class PaymentService {
    private final PaymentSettings settings;

    PaymentService(PaymentSettings settings) {
        this.settings = settings;
    }

    boolean isEnabled() {
        return settings.enabled();
    }
}
```

Trong test, tạo `PaymentSettings` trực tiếp với giá trị xác định. Một kiểm thử cấu hình riêng có thể xác nhận adapter ánh xạ đúng biến môi trường sang đối tượng cấu hình. Nhờ đó, unit test không cần sửa biến môi trường của tiến trình.

### 4.2. Locale, timezone và charset mặc định

Định dạng số, tiền tệ, ngày và chữ có thể thay đổi theo locale, timezone hoặc charset mặc định:

- Dấu thập phân có thể là dấu chấm hoặc dấu phẩy.
- Ngày có thể được hiển thị theo thứ tự ngày/tháng/năm hoặc tháng/ngày/năm.
- Tên múi giờ mặc định có thể khác nhau giữa các máy.
- Charset mặc định có thể ảnh hưởng việc đọc/ghi file nếu không chỉ định encoding.

Hãy truyền `Locale`, `ZoneId` và `Charset` rõ ràng khi chúng ảnh hưởng hợp đồng. Ví dụ:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

final class PriceFormatter {
    String format(BigDecimal amount, Locale locale) {
        NumberFormat format = NumberFormat.getCurrencyInstance(locale);
        return format.format(amount);
    }
}
```

Test chỉ định locale cụ thể:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class PriceFormatterTest {
    @Test
    void formatsPriceUsingTheRequestedLocale() {
        PriceFormatter formatter = new PriceFormatter();

        String result = formatter.format(
            new BigDecimal("1234.50"), Locale.US
        );

        assertEquals("$1,234.50", result);
    }
}
```

Nếu cần định dạng theo quy ước Việt Nam, truyền `Locale.forLanguageTag("vi-VN")` và xác nhận expected theo phiên bản JDK/CLDR được dự án hỗ trợ. Không dùng `Locale.getDefault()` trong test nếu hợp đồng yêu cầu một định dạng ổn định.

Khi đọc/ghi file, chỉ định charset:

```java
Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);
```

Điều này tránh kết quả phụ thuộc charset mặc định của máy.

### 4.3. Hệ điều hành, đường dẫn và thư mục làm việc

Đường dẫn cố định như `C:\\temp\\report.csv`, giả định dấu phân cách hoặc giả định thư mục làm việc có thể khiến test chỉ chạy trên một máy. Dùng `Path`, `Files.createTempDirectory` hoặc JUnit `@TempDir` để tạo tài nguyên tạm; không dựa vào một thư mục toàn cục dùng chung.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @Test
    void createsReportInTheProvidedDirectory(@TempDir Path directory)
        throws Exception {
        Path report = directory.resolve("report.csv");
        Files.writeString(report, "id,total\n1,100\n");

        assertTrue(Files.exists(report));
    }
}
```

`@TempDir` cung cấp thư mục riêng cho test và JUnit quản lý việc dọn dẹp. Với kiểm thử phụ thuộc quyền truy cập file hoặc hành vi hệ thống cụ thể, hãy xác định môi trường CI cần hỗ trợ và tránh giả định quyền administrator.

### 4.4. Dịch vụ ngoài và mạng

Kết quả HTTP, database, DNS, broker hoặc dịch vụ thanh toán có thể thay đổi do dữ liệu, trạng thái dịch vụ, timeout và mạng. Unit test không nên gọi dịch vụ production. Hãy dùng stub/fake/mock cho logic nội bộ và dành integration/contract test cho adapter với môi trường kiểm thử phù hợp.

Nếu integration test gọi sandbox, kiểm soát endpoint, credential, dữ liệu và cleanup. Không để một test phụ thuộc vào dữ liệu mà người khác có thể thay đổi trong cùng sandbox. Ghi nhận rõ test cần mạng hoặc service nào để CI có thể cấu hình đúng.

## 5. Đưa nguồn bất định qua ranh giới có thể kiểm soát

Một mẫu thiết kế hữu ích là giữ API của logic nghiệp vụ tường minh: đầu vào chứa những giá trị mà logic cần, phụ thuộc biến đổi được truyền vào qua constructor hoặc tham số. Phần đọc môi trường, đồng hồ hệ thống và nguồn random nằm ở rìa ứng dụng.

| Nguồn | Tránh | Nên dùng |
|---|---|---|
| Thời gian | Gọi `LocalDate.now()` sâu trong domain | Tiêm `Clock` hoặc truyền thời điểm vào phương thức |
| Ngẫu nhiên | Tạo `new Random()` trong từng lời gọi | Tiêm `Random`, `RandomGenerator` hoặc abstraction/fake phù hợp |
| ID ngẫu nhiên | Gọi `UUID.randomUUID()` trực tiếp trong quy tắc cần test | Tiêm `IdGenerator` hoặc `Supplier<UUID>` |
| Cấu hình | Đọc `System.getenv()` ở mọi service | Đọc một lần ở composition root, tạo settings bất biến |
| Locale/timezone | Dùng giá trị mặc định của máy | Truyền `Locale` và `ZoneId` theo hợp đồng |
| File | Dùng đường dẫn cố định | Truyền `Path`, dùng `@TempDir` |
| Dịch vụ ngoài | Gọi HTTP thật trong unit test | Port và test double; integration test riêng cho adapter |

Không cần tạo abstraction cho mọi giá trị. Nếu một hàm thuần nhận `LocalDate` làm tham số và trả kết quả, truyền ngày cụ thể có thể đơn giản hơn tiêm `Clock`. Chỉ tiêm nguồn khi thành phần thực sự cần tự lấy giá trị đó hoặc khi việc điều khiển nguồn mang lại lợi ích rõ ràng.

## 6. TDD với thời gian, random và cấu hình

Có thể đưa các nguồn bất định vào vòng Red–Green–Refactor theo quy trình sau:

1. **Viết yêu cầu có ví dụ cụ thể:** Chọn thời điểm, seed, locale hoặc cấu hình mà ca kiểm thử cần.
2. **Xác định nguồn ngầm:** Tìm `now()`, `Random`, UUID, `System.getenv`, default locale/timezone và đường dẫn cố định.
3. **Tách ranh giới:** Truyền `Clock`, nguồn random, ID generator hoặc settings qua constructor/tham số.
4. **Red:** Viết test với dữ liệu xác định và quan sát thất bại vì hành vi cần xây dựng chưa đúng.
5. **Green:** Triển khai vừa đủ để đáp ứng expected đã xác nhận.
6. **Refactor:** Giữ logic nghiệp vụ thuần, chuyển truy cập hệ thống ra adapter và làm rõ cấu hình.
7. **Kiểm tra integration:** Xác nhận adapter lấy thời gian, cấu hình hoặc giao tiếp với dịch vụ thật đúng cách trong môi trường được kiểm soát.

Ví dụ với một chính sách ưu đãi chỉ có hiệu lực trong một khoảng thời gian, test nên truyền clock cố định và kiểm tra cả đầu khoảng, cuối khoảng, ngay trước và ngay sau. Không thay expected để khớp với thời điểm máy đang chạy.

## 7. Phân biệt test không xác định với lỗi thực sự không ổn định

Không phải mọi test thất bại không lặp lại đều do randomness. Có thể phân loại nguyên nhân để điều tra:

| Dấu hiệu | Nguồn có thể liên quan | Cách điều tra |
|---|---|---|
| Đạt hôm nay, thất bại ngày mai | Thời gian, ngày hết hạn, lịch chạy | Cố định `Clock`; kiểm tra mốc biên. |
| Kết quả khác mỗi lần chạy | Random, UUID, dữ liệu sinh | Ghi seed; tiêm fake hoặc replay dữ liệu. |
| Chỉ thất bại trên CI | Locale, timezone, charset, biến môi trường, OS | In cấu hình liên quan; truyền cấu hình tường minh. |
| Chỉ thất bại khi chạy song song | Trạng thái dùng chung, file, port, database | Tạo namespace riêng; kiểm soát tài nguyên. |
| Thất bại khi mạng chậm | Timeout, retry, dịch vụ ngoài | Stub ở unit test; kiểm soát timeout và sandbox ở integration test. |

Khi phát hiện một lỗi do đầu vào ngẫu nhiên, lưu lại dữ liệu và seed để tái hiện. Khi phát hiện do thời gian, lưu instant và zone. Khi do môi trường, ghi lại cấu hình không nhạy cảm như locale, timezone, charset và phiên bản runtime. Không ghi credential, token hoặc bí mật vào log kiểm thử.

## 8. Những cách xử lý sai thường gặp

| Cách làm | Vấn đề | Cách tốt hơn |
|---|---|---|
| Dùng `Thread.sleep()` để chờ đến thời điểm mong muốn | Chậm và phụ thuộc lịch thực thi | Dùng `Clock.fixed`, `Clock.offset` hoặc clock giả điều khiển được. |
| Gọi `LocalDate.now()` trong logic cần kiểm thử | Test thay đổi theo ngày thực tế | Tiêm `Clock` hoặc truyền ngày vào. |
| Đặt seed cố định toàn cục cho mọi test | Các test có thể tiêu thụ chuỗi random theo thứ tự khác nhau | Tạo nguồn random riêng cho từng test; chỉ dùng seed chung khi có chủ đích. |
| Dùng `Random` thay `SecureRandom` trong production | Làm suy yếu yêu cầu bảo mật | Tiêm port token/nonce; fake port trong unit test, giữ nguồn bảo mật thật ở production. |
| Sửa biến môi trường toàn tiến trình trong từng test | Test khác có thể nhìn thấy thay đổi; chạy song song dễ xung đột | Truyền settings trực tiếp; kiểm thử adapter cấu hình riêng. |
| Dựa vào locale/timezone mặc định | Kết quả khác giữa máy phát triển và CI | Truyền `Locale`, `ZoneId` rõ ràng. |
| Dùng endpoint hoặc file cố định | Va chạm tài nguyên và phụ thuộc môi trường | Dùng endpoint sandbox, cổng động, thư mục tạm và ID riêng. |
| Bỏ qua test chập chờn | Lỗi thật có thể bị che giấu | Tìm nguồn bất định, ghi dữ liệu tái hiện và sửa nguyên nhân. |

## 9. Checklist tạo kiểm thử có tính xác định

- [ ] Thời điểm hiện tại được cố định hoặc truyền vào rõ ràng.
- [ ] Múi giờ và quy tắc ngày lịch được xác định theo nghiệp vụ.
- [ ] Nguồn random được tiêm hoặc seed và dữ liệu sinh được ghi lại để replay.
- [ ] UUID, token hoặc ID được sinh qua ranh giới có thể thay thế nếu test cần kiểm soát.
- [ ] Locale, charset và cấu hình môi trường không phụ thuộc mặc định của máy.
- [ ] File, thư mục, database record và endpoint test có phạm vi riêng hoặc cleanup rõ ràng.
- [ ] Unit test không gọi dịch vụ production hoặc dựa vào mạng thật.
- [ ] Test có thể chạy riêng và lặp lại với cùng kết quả.
- [ ] Khi test thất bại do dữ liệu sinh, thời gian hoặc môi trường, thông tin cần thiết để tái hiện được lưu lại mà không làm lộ bí mật.

## 10. Bài tập thực hành

Một `PromotionService` áp dụng mã ưu đãi nếu mã chưa hết hạn và người dùng được chọn ngẫu nhiên vào nhóm thử nghiệm. Dịch vụ cũng đọc biến môi trường để bật hoặc tắt chương trình.

Hãy thực hiện:

1. Viết kiểm thử cho mã ưu đãi còn hạn, đúng ngày hết hạn và đã hết hạn. Dùng `Clock.fixed` để xác định thời điểm.
2. Viết kiểm thử cho người dùng được chọn và không được chọn vào nhóm. Tiêm nguồn random hoặc fake để ép từng kết quả.
3. Tạo đối tượng cấu hình bất biến chứa cờ bật/tắt; viết test cho service bằng cách truyền cấu hình trực tiếp.
4. Đề xuất một kiểm thử riêng cho adapter đọc biến môi trường và ánh xạ sang cấu hình.
5. Chạy các test với locale và timezone khác nhau; xác nhận logic nghiệp vụ không thay đổi khi các giá trị đó không thuộc hợp đồng.
6. Ghi lại seed hoặc instant khi một test sinh dữ liệu thất bại và chứng minh có thể tái hiện bằng cùng dữ liệu.

Sau khi hoàn thành, chỉ ra nguồn bất định nào đã được đưa qua ranh giới, test nào là unit test xác định và test nào cần môi trường tích hợp.

## Kết luận

Thời gian, randomness và cấu hình môi trường là những nguồn đầu vào có thể thay đổi kết quả kiểm thử dù dữ liệu nghiệp vụ không đổi. Hãy nhận diện các lời gọi ngầm, đưa chúng qua ranh giới có thể điều khiển và cung cấp thời điểm, seed, locale, timezone hoặc settings tường minh trong test. Dùng adapter để kết nối với môi trường thật, fake/stub cho unit test và lưu đủ dữ liệu để tái hiện lỗi. Khi những nguồn bất định được kiểm soát, kiểm thử TDD sẽ lặp lại được và cung cấp phản hồi đáng tin cậy cho Red–Green–Refactor.
