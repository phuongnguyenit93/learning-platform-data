# Cô lập múi giờ, ngôn ngữ và cấu hình môi trường

Một bài kiểm thử có tính xác định (deterministic) phải cho cùng kết quả khi chạy lại với cùng đầu vào và cùng điều kiện được kiểm soát. Tuy nhiên, mã ứng dụng thường vô tình đọc các giá trị mặc định từ máy đang chạy: múi giờ hệ điều hành, ngôn ngữ JVM, thời điểm hiện tại, charset mặc định hoặc biến môi trường. Vì vậy, cùng một test có thể xanh trên máy của lập trình viên nhưng đỏ trên CI, hoặc cho kết quả khác khi chạy ở một quốc gia khác.

Để kiểm thử ổn định, hãy làm rõ những giá trị môi trường mà hành vi phụ thuộc vào, đưa chúng thành đầu vào tường minh và truyền vào thành phần qua constructor hoặc tham số. Với thời gian, dùng `Clock` và `ZoneId`; với định dạng ngôn ngữ, dùng `Locale` cụ thể; với cấu hình, dùng một đối tượng cấu hình bất biến được tạo ở ranh giới khởi động ứng dụng. Trong TDD, các phụ thuộc này được đưa vào test ngay từ đầu để mỗi tình huống có thể tái hiện chính xác.

## 1. Những giá trị mặc định khiến test thiếu tính xác định

Một số nguồn không ổn định thường xuất hiện trong ứng dụng Java:

| Nguồn | Cách đọc dễ gây phụ thuộc ẩn | Vì sao kết quả có thể đổi |
|---|---|---|
| Múi giờ máy | `ZoneId.systemDefault()` hoặc `LocalDate.now()` không truyền clock | Ngày và giờ địa phương thay đổi theo máy, container hoặc cấu hình JVM |
| Thời điểm hiện tại | `Instant.now()` hoặc `LocalDateTime.now()` gọi trực tiếp | Test chạy ở thời điểm khác nhau, đặc biệt gần nửa đêm hoặc lúc hết hạn |
| Ngôn ngữ mặc định | `Locale.getDefault()` hoặc `String.toLowerCase()` không truyền locale | Cách viết số, ngày, tiền tệ và chuyển chữ hoa/thường có thể khác |
| Charset mặc định | `Charset.defaultCharset()` hoặc API đọc file không chỉ định charset | Byte có thể được giải mã khác nhau giữa hệ điều hành hoặc runtime |
| Biến môi trường | Đọc trực tiếp `System.getenv()` ở nhiều lớp | Máy local, CI, container và môi trường triển khai có giá trị khác nhau |
| System properties | Đọc trực tiếp `System.getProperty()` ở bất kỳ đâu | Test khác có thể thay đổi property toàn cục; cấu hình JVM có thể khác |
| Dữ liệu bên ngoài | Gọi API, đọc cấu hình từ dịch vụ hoặc cơ sở dữ liệu thật | Phản hồi, dữ liệu và trạng thái dịch vụ thay đổi theo thời gian |

Ví dụ, một test kiểm tra “đơn hàng hết hạn vào hôm nay” có thể dùng `LocalDate.now()`. Khi chạy ở máy có múi giờ khác, thời điểm hiện tại có thể thuộc ngày khác. Test không còn kiểm tra riêng quy tắc hết hạn; nó đồng thời kiểm tra múi giờ và thời điểm chạy của máy.

## 2. Cô lập thời gian bằng `Clock`

`java.time.Clock` cho phép thành phần nhận nguồn thời gian từ bên ngoài. Khi chạy ứng dụng, có thể dùng `Clock.systemUTC()` hoặc `Clock.system(zone)` theo quy tắc của hệ thống. Trong test, dùng `Clock.fixed(...)` để đóng băng thời điểm.

Ví dụ, một đơn hàng hết hạn khi thời điểm hiện tại bằng hoặc sau thời điểm hết hạn:

```java
import java.time.Clock;
import java.time.Instant;

final class OrderExpiryPolicy {
    private final Clock clock;

    OrderExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Test cố định thời điểm để kiểm tra cả trước, đúng tại và sau ranh giới:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

class OrderExpiryPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-12-15T10:00:00Z");

    private final OrderExpiryPolicy policy = new OrderExpiryPolicy(
            Clock.fixed(NOW, ZoneOffset.UTC));

    @Test
    void isNotExpiredOneSecondBeforeDeadline() {
        assertFalse(policy.isExpired(NOW.plusSeconds(1)));
    }

    @Test
    void isExpiredExactlyAtDeadline() {
        assertTrue(policy.isExpired(NOW));
    }

    @Test
    void isExpiredAfterDeadline() {
        assertTrue(policy.isExpired(NOW.minusSeconds(1)));
    }
}
```

Các test luôn dùng cùng một thời điểm, không phụ thuộc lúc chạy. Trường hợp đúng tại deadline làm rõ hợp đồng `>=`; nếu yêu cầu quy định chỉ hết hạn sau deadline, hãy đổi điều kiện và test tương ứng.

Không nên gọi `Instant.now()` bên trong logic nghiệp vụ nếu có thể truyền `Clock`. Nếu một hàm chỉ cần biết thời điểm hiện tại một lần, hãy lấy `Instant` từ clock ở ranh giới rồi truyền giá trị đó vào các bước tiếp theo. Điều này cũng giúp các bước trong cùng một nghiệp vụ dùng chung một mốc thời gian.

## 3. Phân biệt thời điểm tuyệt đối và thời gian địa phương

`Instant` biểu diễn một thời điểm trên dòng thời gian toàn cầu. `LocalDate`, `LocalTime` và `LocalDateTime` biểu diễn ngày/giờ địa phương nhưng không tự mang múi giờ. `ZoneId` cung cấp quy tắc chuyển đổi giữa thời điểm tuyệt đối và thời gian địa phương.

Hãy chọn kiểu theo ý nghĩa nghiệp vụ:

- Dùng `Instant` cho thời điểm sự kiện, thời điểm tạo bản ghi, dấu thời gian giao dịch hoặc thời điểm hết hạn được lưu trên toàn hệ thống.
- Dùng `LocalDate` cho ngày nghiệp vụ như ngày sinh, ngày nghỉ hoặc ngày kế toán khi không cần biểu diễn một thời điểm trong ngày.
- Dùng `LocalDateTime` khi người dùng nhập giờ địa phương chưa gắn với múi giờ, ví dụ “cuộc hẹn lúc 9 giờ sáng”. Khi cần chuyển thành một thời điểm cụ thể, phải xác định `ZoneId` và xử lý giờ không tồn tại hoặc bị lặp do chuyển đổi giờ mùa hè.
- Dùng `ZonedDateTime` khi cần giữ cả ngày giờ địa phương và quy tắc múi giờ cho một lịch hẹn hoặc lịch chạy.

Đừng lưu một `LocalDateTime` rồi giả định mọi máy sẽ hiểu nó cùng một thời điểm. Với các sự kiện tuyệt đối, lưu `Instant`; khi hiển thị, chuyển đổi sang `ZoneId` của người dùng hoặc nghiệp vụ.

### Kiểm tra chuyển đổi theo múi giờ

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

final class BusinessDateService {
    private final ZoneId businessZone;

    BusinessDateService(ZoneId businessZone) {
        this.businessZone = businessZone;
    }

    LocalDate businessDateAt(Instant instant) {
        return instant.atZone(businessZone).toLocalDate();
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

import org.junit.jupiter.api.Test;

class BusinessDateServiceTest {
    @Test
    void calculatesDateInTheConfiguredBusinessZone() {
        BusinessDateService service =
                new BusinessDateService(ZoneId.of("Asia/Ho_Chi_Minh"));
        Instant instant = Instant.parse("2026-12-14T18:00:00Z");

        LocalDate date = service.businessDateAt(instant);

        assertEquals(LocalDate.of(2026, 12, 15), date);
    }
}
```

Thời điểm `18:00 UTC` tương ứng ngày kế tiếp tại `Asia/Ho_Chi_Minh`. Test truyền múi giờ nghiệp vụ rõ ràng, vì vậy không phụ thuộc múi giờ mặc định của JVM.

## 4. Kiểm soát múi giờ mùa hè và các ranh giới lịch

Một số khu vực áp dụng giờ mùa hè (Daylight Saving Time, DST). Khi đồng hồ chuyển sang giờ mùa hè, một khoảng giờ địa phương có thể không tồn tại; khi quay lại giờ chuẩn, một khoảng giờ có thể xuất hiện hai lần. Những tình huống này khiến việc cộng trừ giờ bằng `LocalDateTime` dễ tạo kết quả không như mong muốn.

Khi nghiệp vụ liên quan đến lịch hẹn hoặc thời gian chạy, cần quyết định rõ:

- Nếu người dùng chọn giờ không tồn tại, hệ thống từ chối, tự chuyển sang thời điểm hợp lệ tiếp theo hay áp dụng quy tắc khác?
- Nếu người dùng chọn giờ xuất hiện hai lần, hệ thống chọn offset sớm hơn hay muộn hơn?
- Lịch chạy hàng ngày có theo giờ địa phương hay theo một thời điểm UTC cố định?
- Ngày bắt đầu và ngày kết thúc có bao gồm cả hai đầu mút không?

Hãy viết test bằng `ZoneId` có quy tắc DST thực tế, với các ngày cụ thể quanh thời điểm chuyển đổi. Không tự cộng một giờ để giả lập mọi trường hợp; quy tắc múi giờ có thể thay đổi theo khu vực và thời điểm lịch sử.

## 5. Cô lập ngôn ngữ bằng `Locale`

`Locale` ảnh hưởng đến cách định dạng ngày, số, tiền tệ và một số phép chuyển đổi văn bản. Đừng dựa vào `Locale.getDefault()` trong logic cần kết quả xác định. Hãy truyền locale theo ngữ cảnh sử dụng.

Ví dụ, cùng một số tiền có thể được hiển thị theo quy ước khác nhau ở Việt Nam và Hoa Kỳ. Dịch vụ định dạng nên nhận `Locale` rõ ràng:

```java
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

final class MoneyFormatter {
    String format(long amountInDong, Locale locale) {
        NumberFormat formatter = NumberFormat.getCurrencyInstance(locale);
        formatter.setCurrency(Currency.getInstance("VND"));
        return formatter.format(amountInDong);
    }
}
```

Test có thể kiểm tra rằng locale được truyền vào và định dạng không phụ thuộc cấu hình mặc định của máy:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Locale;

import org.junit.jupiter.api.Test;

class MoneyFormatterTest {
    private final MoneyFormatter formatter = new MoneyFormatter();

    @Test
    void formatsVietnameseDongWithVietnameseLocale() {
        String result = formatter.format(125_000, Locale.forLanguageTag("vi-VN"));

        assertEquals("125.000\u00a0₫", result);
    }
}
```

Định dạng tiền tệ cụ thể có thể phụ thuộc phiên bản JDK và dữ liệu locale/CLDR đi kèm runtime. Nếu test cần so sánh chính xác chuỗi hiển thị, hãy cố định phiên bản JDK trong môi trường CI và kiểm tra ký tự khoảng trắng đặc biệt. Nếu mục tiêu là logic tiền tệ, hãy test số tiền và mã tiền tệ ở dạng dữ liệu; để adapter trình bày chịu trách nhiệm định dạng theo locale.

### Dùng locale trung lập cho dữ liệu máy

Không phải mọi văn bản đều cần locale của người dùng. Với mã định danh, khóa cấu hình, tên enum hoặc giao thức chỉ định dạng chữ thường theo quy tắc kỹ thuật, dùng `Locale.ROOT`:

```java
String normalizedCode = input.trim().toLowerCase(Locale.ROOT);
```

Nếu dùng `toLowerCase()` không truyền locale, kết quả có thể khác trong môi trường có quy tắc chữ hoa/thường đặc biệt, ví dụ locale Thổ Nhĩ Kỳ. Ngược lại, nội dung hiển thị cho người dùng cần locale phù hợp với người nhận.

## 6. Cô lập định dạng ngày và charset

Định dạng ngày cũng cần `Locale` và `ZoneId` rõ ràng. `DateTimeFormatter` có thể được tạo với locale cụ thể và múi giờ cụ thể:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

final class DateLabelFormatter {
    String format(Instant instant, Locale locale, ZoneId zone) {
        DateTimeFormatter formatter = DateTimeFormatter
                .ofPattern("dd MMMM uuuu HH:mm", locale)
                .withZone(zone);
        return formatter.format(instant);
    }
}
```

Test truyền cả hai tham số, không lấy mặc định từ máy:

```java
String label = formatter.format(
        Instant.parse("2026-12-15T03:00:00Z"),
        Locale.forLanguageTag("vi-VN"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

Với file và luồng byte, chỉ định charset tường minh. Ví dụ dùng `StandardCharsets.UTF_8` khi đọc/ghi văn bản, thay vì dựa vào charset mặc định:

```java
String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);
```

Như vậy test không phụ thuộc cấu hình encoding của hệ điều hành. Khi xử lý dữ liệu đầu vào không hợp lệ, cũng nên xác định rõ có từ chối byte không hợp lệ hay thay thế ký tự, thay vì để hành vi ngầm quyết định kết quả.

## 7. Đưa cấu hình môi trường vào ứng dụng qua một đối tượng rõ ràng

Biến môi trường và system properties là đầu vào ở ranh giới khởi động ứng dụng. Không nên để nhiều lớp nghiệp vụ tự gọi `System.getenv()` hoặc `System.getProperty()`. Hãy đọc chúng một lần ở composition root, kiểm tra giá trị và tạo đối tượng cấu hình bất biến.

```java
import java.time.ZoneId;
import java.util.Locale;
import java.util.Map;

record AppConfig(
        ZoneId businessZone,
        Locale locale,
        long memberShippingThreshold) {

    static AppConfig from(Map<String, String> values) {
        String zoneText = values.getOrDefault("BUSINESS_TIME_ZONE", "UTC");
        String localeText = values.getOrDefault("APP_LOCALE", "vi-VN");
        String thresholdText = values.getOrDefault(
                "MEMBER_SHIPPING_THRESHOLD", "300000");

        ZoneId zone = ZoneId.of(zoneText);
        Locale locale = Locale.forLanguageTag(localeText);
        long threshold = Long.parseLong(thresholdText);

        if (locale.getLanguage().isBlank()) {
            throw new IllegalArgumentException("APP_LOCALE is invalid");
        }
        if (threshold < 0) {
            throw new IllegalArgumentException(
                    "MEMBER_SHIPPING_THRESHOLD must not be negative");
        }

        return new AppConfig(zone, locale, threshold);
    }
}
```

Ứng dụng thực tế có thể tạo map từ environment variables hoặc một nguồn cấu hình khác. Test của `AppConfig.from` truyền map trực tiếp, nên không cần thay đổi môi trường của tiến trình:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.ZoneId;
import java.util.Locale;
import java.util.Map;

import org.junit.jupiter.api.Test;

class AppConfigTest {
    @Test
    void parsesExplicitEnvironmentValues() {
        AppConfig config = AppConfig.from(Map.of(
                "BUSINESS_TIME_ZONE", "Asia/Ho_Chi_Minh",
                "APP_LOCALE", "vi-VN",
                "MEMBER_SHIPPING_THRESHOLD", "350000"));

        assertEquals(ZoneId.of("Asia/Ho_Chi_Minh"), config.businessZone());
        assertEquals(Locale.forLanguageTag("vi-VN"), config.locale());
        assertEquals(350_000L, config.memberShippingThreshold());
    }

    @Test
    void rejectsNegativeThreshold() {
        assertThrows(IllegalArgumentException.class, () ->
                AppConfig.from(Map.of(
                        "MEMBER_SHIPPING_THRESHOLD", "-1")));
    }
}
```

Ví dụ dùng giá trị mặc định rõ ràng cho những khóa không có mặt. Trong hệ thống thật, cần quyết định khóa nào bắt buộc, khóa nào có default và default đó có an toàn cho môi trường triển khai hay không. Cũng cần kiểm tra chuỗi rỗng, sai định dạng và locale không được hỗ trợ theo hợp đồng cấu hình.

## 8. Không thay đổi trạng thái toàn cục trong từng test

Các API như `Locale.setDefault(...)`, `TimeZone.setDefault(...)` hoặc `System.setProperty(...)` thay đổi trạng thái dùng chung trong JVM. Nếu một test đổi giá trị và quên khôi phục, test khác có thể nhận kết quả khác. Khi test chạy song song, việc khôi phục bằng `finally` vẫn không ngăn được test khác đọc giá trị giữa lúc đang bị thay đổi.

Ưu tiên truyền `Clock`, `ZoneId`, `Locale` và `AppConfig` vào đối tượng cần dùng. Nếu bắt buộc phải kiểm tra hành vi thực sự phụ thuộc default của JVM, hãy cô lập test đó trong một tiến trình riêng hoặc đảm bảo test không chạy song song, lưu giá trị cũ và khôi phục trong `finally`. Đây nên là kiểm thử ranh giới hẹp, không phải cách thiết kế cho toàn bộ logic nghiệp vụ.

Tương tự, không nên sửa biến môi trường của máy phát triển để làm một unit test chạy được. Hãy bọc việc đọc environment trong một lớp cấu hình, truyền map giả vào test và dành việc xác nhận cấu hình triển khai cho integration test hoặc kiểm thử khởi động ứng dụng.

## 9. Lập ma trận kiểm thử cho môi trường

Khi hành vi thực sự phụ thuộc vào múi giờ, locale hoặc cấu hình, hãy chọn một số tổ hợp đại diện theo yêu cầu. Không cần chạy mọi tổ hợp có thể; hãy bao phủ các khác biệt làm thay đổi kết quả.

| Yếu tố | Trường hợp nên kiểm tra | Mục tiêu |
|---|---|---|
| Múi giờ | UTC và múi giờ nghiệp vụ | Xác nhận chuyển ngày đúng |
| Múi giờ | Thời điểm sát nửa đêm địa phương | Phát hiện lỗi lệch ngày |
| Múi giờ | Thời điểm chuyển DST nếu khu vực áp dụng | Xác nhận xử lý giờ thiếu/lặp |
| Locale | `vi-VN` và một locale khác có quy tắc định dạng khác | Xác nhận hiển thị theo locale đã chọn |
| Locale | Locale trung lập `Locale.ROOT` cho mã máy | Xác nhận chuẩn hóa không phụ thuộc người dùng |
| Charset | UTF-8 với văn bản có dấu | Phát hiện lỗi mã hóa/giải mã |
| Cấu hình | Thiếu khóa có default | Xác nhận default đúng |
| Cấu hình | Giá trị sai định dạng hoặc ngoài miền | Xác nhận từ chối cấu hình không hợp lệ |
| Cấu hình | Hai cấu hình hợp lệ khác nhau | Xác nhận hành vi thay đổi theo đầu vào được truyền |

Đặt tên test theo yếu tố đang kiểm tra, chẳng hạn `calculatesBusinessDateInConfiguredZone` hoặc `rejectsInvalidShippingThreshold`. Một test không nên đồng thời phụ thuộc vào thời gian hiện tại, locale mặc định và biến môi trường thật nếu mục tiêu chỉ là kiểm tra một quy tắc nhỏ.

## 10. Những yếu tố cần ổn định trong CI

Dependency injection làm unit test độc lập hơn, nhưng pipeline vẫn cần môi trường có thể tái hiện cho kiểm thử tích hợp và kiểm thử đầu cuối. Hãy:

- Chỉ định JDK/runtime được hỗ trợ và dùng cùng phiên bản trong môi trường phát triển, CI và triển khai khi test so sánh đầu ra phụ thuộc dữ liệu locale.
- Dùng múi giờ IANA như `UTC` hoặc `Asia/Ho_Chi_Minh` thay vì tên viết tắt mơ hồ như `CST`.
- Cố định dữ liệu thời gian và dữ liệu mẫu; không dùng API thật hoặc dữ liệu đang thay đổi cho unit test.
- Khai báo charset của file, request và response theo hợp đồng, thường là UTF-8.
- Đưa cấu hình bắt buộc vào pipeline một cách tường minh; không dựa vào giá trị tình cờ có trên máy developer.
- Giữ test độc lập, tạo đối tượng cấu hình riêng cho mỗi test và tránh thay đổi global state để hỗ trợ chạy song song.
- Khi test phụ thuộc quy tắc múi giờ hoặc locale của runtime, ghi nhận phiên bản runtime và dữ liệu nền có liên quan để có thể điều tra khác biệt.

## 11. Kết nối với Red–Green–Refactor

Khi viết một test mới, hãy xác định những yếu tố môi trường có thể làm kết quả thay đổi. Nếu hành vi phụ thuộc thời gian, truyền `Clock`; nếu phụ thuộc ngày địa phương, truyền `ZoneId`; nếu phụ thuộc định dạng hiển thị, truyền `Locale`; nếu phụ thuộc ngưỡng hoặc cờ triển khai, truyền đối tượng cấu hình.

1. **Red:** viết test với thời điểm, múi giờ, locale và cấu hình cụ thể. Xác nhận test thất bại vì hành vi chưa được triển khai hoặc kết quả chưa đúng.
2. **Green:** thêm các phụ thuộc tường minh và triển khai logic tối thiểu để test thành công.
3. **Refactor:** loại bỏ các lần đọc default ẩn, gom việc nạp cấu hình về ranh giới khởi động và giữ các đối tượng cấu hình bất biến. Chạy lại test để xác nhận hành vi không đổi.

Cô lập múi giờ, ngôn ngữ và cấu hình môi trường giúp test phản ánh chính xác quy tắc đang kiểm tra. Khi các giá trị này trở thành đầu vào rõ ràng, cùng một kịch bản có thể chạy ổn định trên máy cá nhân, CI và môi trường triển khai mà không phải thay đổi trạng thái toàn cục của tiến trình.
