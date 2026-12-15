# Dùng kiểm thử tham số hóa để biểu diễn nhiều ví dụ cùng một quy tắc

Kiểm thử tham số hóa (parameterized test) cho phép một phương thức kiểm thử được chạy nhiều lần với các bộ dữ liệu đầu vào khác nhau. Thay vì viết nhiều phương thức gần như giống nhau, ta mô tả một quy tắc bằng một kiểm thử và cung cấp các ví dụ thể hiện những trường hợp cần xác minh.

Trong thực hành Test-Driven Development (TDD), cách này giúp biến tiêu chí chấp nhận thành một tập ví dụ cụ thể ngay từ bước Red. Mỗi bộ dữ liệu là một lần chạy độc lập của kiểm thử, vì vậy khi một ví dụ thất bại, báo cáo có thể chỉ ra đầu vào gây lỗi. Với JUnit 5, annotation `@ParameterizedTest` kết hợp với các nguồn dữ liệu như `@ValueSource`, `@CsvSource` và `@MethodSource` giúp biểu diễn từ quy tắc đơn giản đến các tình huống có dữ liệu phức tạp.

## Khi nào nên dùng kiểm thử tham số hóa?

Hãy dùng kiểm thử tham số hóa khi nhiều ví dụ cùng kiểm tra một hành vi, cùng cách gọi và cùng loại kết quả. Ví dụ, một chính sách vận chuyển miễn phí có quy tắc: đơn hàng dưới 500.000 đồng chịu phí 30.000 đồng; đơn hàng từ 500.000 đồng trở lên được miễn phí. Một phương thức kiểm thử có thể nhận nhiều giá trị đơn hàng và phí vận chuyển mong đợi.

| Đơn hàng | Phí vận chuyển mong đợi | Ý nghĩa |
|---:|---:|---|
| 0 đồng | 30.000 đồng | Giá trị nhỏ nhất hợp lệ |
| 1 đồng | 30.000 đồng | Dưới ngưỡng |
| 499.999 đồng | 30.000 đồng | Ngay dưới ngưỡng |
| 500.000 đồng | 0 đồng | Đúng tại ngưỡng |
| 500.001 đồng | 0 đồng | Ngay trên ngưỡng |

Những ví dụ này đều kiểm tra cùng một quy tắc tính phí. Chúng đặc biệt hữu ích ở vùng biên, nơi lỗi thường xuất hiện do nhầm lẫn giữa toán tử `>` và `>=`.

Kiểm thử tham số hóa phù hợp khi:

- Một quy tắc cần được kiểm tra với nhiều giá trị đại diện hoặc giá trị biên.
- Nhiều đầu vào phải cho ra các kết quả tương ứng theo cùng một hợp đồng.
- Cùng một hành vi cần được kiểm tra với nhiều trạng thái hoặc loại dữ liệu.
- Nhóm muốn bổ sung ví dụ mới mà không sao chép toàn bộ phương thức kiểm thử.

Nếu mỗi trường hợp cần một cách chuẩn bị, hành động hoặc xác minh khác nhau, hãy cân nhắc tách thành các kiểm thử riêng. Không nên gom các hành vi không liên quan vào một phương thức chỉ để giảm số lượng kiểm thử.

## Chuẩn bị JUnit 5

JUnit 5 cung cấp `@ParameterizedTest` trong module `junit-jupiter-params`. Nếu dự án đang dùng dependency tổng hợp `junit-jupiter`, module tham số hóa đã được bao gồm. Ví dụ với Gradle:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:${junitVersion}")
}

tasks.test {
    useJUnitPlatform()
}
```

Nếu dự án khai báo riêng các module JUnit, hãy thêm `junit-jupiter-params` vào cấu hình kiểm thử bên cạnh API và engine. Ví dụ dependency Maven:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter-params</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
```

Phiên bản JUnit phải thống nhất với các module JUnit khác trong dự án. Khi đã cấu hình xong, các kiểm thử tham số hóa được chạy cùng bộ kiểm thử JUnit thông thường qua Gradle, Maven hoặc IDE.

## Bắt đầu với `@ValueSource`

`@ValueSource` cung cấp một danh sách giá trị cho kiểm thử chỉ có một tham số. Ví dụ sau kiểm tra các số âm đều bị từ chối:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class QuantityValidatorTest {
    private final QuantityValidator validator = new QuantityValidator();

    @ParameterizedTest(name = "từ chối số lượng âm: {0}")
    @ValueSource(longs = {-1L, -5L, -100L})
    void rejectsNegativeQuantity(long quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> validator.validate(quantity)
        );
    }
}
```

JUnit gọi `rejectsNegativeQuantity` một lần cho mỗi giá trị trong nguồn. `longs` phù hợp với tham số kiểu `long`; các thuộc tính tương tự gồm `ints`, `strings`, `booleans`, `doubles` và một số kiểu nguyên thủy hoặc kiểu đặc biệt khác được JUnit hỗ trợ. Tên hiển thị có thể dùng `{0}` để chèn giá trị tham số vào báo cáo.

`@ValueSource` phù hợp khi mỗi lần chạy chỉ cần một giá trị. Nếu cần so sánh đầu vào với kết quả mong đợi hoặc truyền nhiều tham số, hãy dùng nguồn dữ liệu khác.

## Dùng `@CsvSource` cho bảng đầu vào và kết quả

`@CsvSource` truyền nhiều cột dữ liệu vào phương thức kiểm thử. Mỗi dòng là một lần chạy; các cột được chuyển đổi sang kiểu tham số tương ứng khi có bộ chuyển đổi được hỗ trợ.

Trước tiên, viết lớp chính sách vận chuyển theo quy tắc đã thống nhất:

```java
public final class ShippingFeePolicy {
    public long feeFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        return subtotal >= 500_000L ? 0L : 30_000L;
    }
}
```

Kiểm thử tham số hóa biểu diễn nhiều ví dụ của cùng quy tắc:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest(name = "đơn hàng {0} đồng có phí vận chuyển {1} đồng")
    @CsvSource({
        "0, 30000",
        "1, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesFeeAtAndAroundFreeShippingThreshold(
        long subtotal,
        long expectedFee
    ) {
        assertEquals(expectedFee, policy.feeFor(subtotal));
    }
}
```

Mỗi dòng dữ liệu cung cấp `subtotal` và `expectedFee`. JUnit chuyển các giá trị văn bản thành `long` trước khi gọi phương thức. Khi kiểm thử thất bại, tên lần chạy hiển thị giá trị đầu vào và kết quả mong đợi, giúp tìm trường hợp gây lỗi nhanh hơn.

Với TDD, có thể bắt đầu bằng hai hoặc ba dòng thể hiện hành vi chưa được hỗ trợ, chạy để xác nhận kiểm thử đỏ, rồi triển khai đủ để các dòng đó chuyển xanh. Sau đó bổ sung các giá trị ngay dưới, tại và ngay trên ngưỡng. Việc thêm ví dụ làm rõ hợp đồng trước khi refactor giúp tránh vô tình đổi cách xử lý ranh giới.

Một số lưu ý về CSV:

- Mỗi dòng phải có số cột phù hợp với số tham số của phương thức.
- Thứ tự cột quyết định thứ tự tham số; nên đặt đầu vào trước và kết quả mong đợi sau.
- Có thể dùng `delimiter` hoặc `delimiterString` khi dữ liệu cần dấu phân cách khác dấu phẩy.
- Với chuỗi có dấu phẩy hoặc dấu nháy, dùng cú pháp trích dẫn CSV thích hợp.
- Một trường CSV không có nội dung có thể được chuyển thành `null` đối với kiểu tham chiếu; chuỗi rỗng được trích dẫn có cách biểu diễn riêng. Hãy kiểm tra rõ ý nghĩa dữ liệu rỗng trong trường hợp kiểm thử.

## Dùng `@MethodSource` cho dữ liệu phức tạp

Khi dữ liệu cần tạo đối tượng, dùng `BigDecimal`, danh sách, ngày giờ hoặc cần tên mô tả riêng cho từng tình huống, `@MethodSource` cho phép cung cấp dữ liệu từ một phương thức factory. Phương thức nguồn thường trả về `Stream<Arguments>`.

Ví dụ, một bộ kiểm tra ngày hết hạn cần xác minh thời điểm trước hạn, đúng tại hạn và sau hạn:

```java
import java.time.Instant;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ExpirationPolicyTest {
    private final ExpirationPolicy policy = new ExpirationPolicy();

    static Stream<Arguments> expirationExamples() {
        Instant deadline = Instant.parse("2026-01-01T00:00:00Z");

        return Stream.of(
            Arguments.of(
                "trước hạn",
                deadline.minusSeconds(1),
                deadline,
                false
            ),
            Arguments.of(
                "đúng tại hạn",
                deadline,
                deadline,
                true
            ),
            Arguments.of(
                "sau hạn",
                deadline.plusSeconds(1),
                deadline,
                true
            )
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("expirationExamples")
    void determinesWhetherAnInstantIsExpired(
        String description,
        Instant now,
        Instant deadline,
        boolean expected
    ) {
        assertEquals(expected, policy.isExpired(now, deadline));
    }
}
```

Ví dụ giả định `ExpirationPolicy.isExpired(now, deadline)` trả về `true` khi `now` bằng hoặc sau `deadline`. Mỗi `Arguments.of(...)` tạo một bộ tham số, trong đó trường đầu tiên dùng làm tên hiển thị và các trường tiếp theo được truyền vào phương thức kiểm thử. Việc đặt thời điểm cố định làm cho kết quả lặp lại được, không phụ thuộc đồng hồ thật.

Với `@MethodSource`, phương thức factory trong cùng lớp thường phải là `static`. Có thể dùng phương thức không tĩnh khi lớp kiểm thử được cấu hình với vòng đời `PER_CLASS`. Nếu nguồn nằm trong lớp khác, chỉ rõ tên lớp và phương thức theo cú pháp JUnit. Nguồn có thể trả về `Stream<Arguments>`, collection hoặc kiểu dữ liệu được JUnit hỗ trợ.

## Các nguồn dữ liệu hữu ích khác

JUnit cung cấp một số annotation nguồn để giảm phần mã chuẩn bị dữ liệu:

| Annotation | Khi dùng | Ví dụ |
|---|---|---|
| `@EnumSource` | Chạy kiểm thử với một hoặc nhiều hằng enum | Các trạng thái đơn hàng |
| `@NullSource` | Kiểm tra đầu vào `null` cho tham số kiểu tham chiếu | Tên người dùng bị thiếu |
| `@EmptySource` | Kiểm tra giá trị rỗng của kiểu được hỗ trợ | Chuỗi hoặc danh sách rỗng |
| `@NullAndEmptySource` | Kết hợp trường hợp `null` và rỗng | Bộ lọc không có từ khóa |
| `@CsvFileSource` | Đọc bảng dữ liệu từ file CSV trên classpath | Nhiều bộ quy tắc được quản lý riêng |
| `@ArgumentsSource` | Dùng provider tùy chỉnh để sinh bộ tham số | Bộ dữ liệu được tạo theo quy tắc riêng |

Ví dụ với enum:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import static org.junit.jupiter.api.Assertions.assertFalse;

class OrderStatusTest {
    @ParameterizedTest
    @EnumSource(value = OrderStatus.class, names = {"CANCELLED", "REJECTED"})
    void terminalFailureStatusesCannotBePaid(OrderStatus status) {
        assertFalse(status.canBePaid());
    }
}
```

Ví dụ với chuỗi rỗng và `null`:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class SearchQueryTest {
    @ParameterizedTest
    @NullAndEmptySource
    void treatsMissingQueryAsBlank(String query) {
        assertTrue(SearchQuery.isBlank(query));
    }
}
```

`@EmptySource` hỗ trợ một số kiểu như `String`, mảng, collection và map; `@NullSource` chỉ dùng được với kiểu tham chiếu. Nếu cần kiểm tra cả chuỗi chỉ chứa khoảng trắng, thêm các ví dụ đó bằng `@ValueSource(strings = {" ", "   "})` hoặc dùng `@MethodSource` để đặt tên từng trường hợp.

## Chuyển đổi tham số và tên lần chạy

JUnit tự chuyển đổi nhiều kiểu dữ liệu phổ biến từ giá trị nguồn sang kiểu tham số, chẳng hạn chuỗi CSV thành số nguyên, boolean, enum hoặc một số kiểu ngày giờ. Khi cần quy tắc chuyển đổi riêng, có thể dùng `@ConvertWith` cùng một `ArgumentConverter` tùy chỉnh. Chỉ nên thêm converter khi việc chuyển đổi là một phần rõ ràng của dữ liệu kiểm thử và có thể tái sử dụng; nếu không, `@MethodSource` thường dễ đọc hơn.

Tên hiển thị giúp báo cáo kiểm thử cho biết bộ dữ liệu nào đang chạy. Ví dụ:

```java
@ParameterizedTest(name = "{index}: subtotal={0}, expectedFee={1}")
@CsvSource({"0, 30000", "500000, 0"})
void calculatesShippingFee(long subtotal, long expectedFee) {
    // assertion
}
```

Các placeholder thường dùng gồm `{index}` cho số thứ tự lần chạy, `{0}`, `{1}` cho giá trị tham số và `{displayName}` cho tên hiển thị của phương thức. Hãy chọn tên ngắn, có ý nghĩa với người đọc báo cáo. Nếu dùng `@MethodSource`, có thể đưa mô tả vào một tham số riêng và sử dụng nó trong mẫu tên.

## Thiết kế bộ dữ liệu tốt

Chất lượng kiểm thử tham số hóa phụ thuộc vào việc chọn ví dụ. Một danh sách dài các giá trị tùy ý không đảm bảo quy tắc đã được kiểm tra đầy đủ. Hãy bắt đầu từ điều kiện nghiệp vụ, phân nhóm đầu vào và chọn đại diện cho mỗi nhóm.

Với một ngưỡng số, thường nên cân nhắc:

1. Giá trị hợp lệ nhỏ nhất.
2. Một giá trị thông thường ở phía dưới ngưỡng.
3. Giá trị ngay dưới ngưỡng.
4. Giá trị đúng tại ngưỡng.
5. Giá trị ngay trên ngưỡng.
6. Giá trị lớn nhất được hỗ trợ nếu có giới hạn trên.
7. Giá trị không hợp lệ, ví dụ số âm hoặc giá trị vượt miền cho phép.

Không phải quy tắc nào cũng cần đủ bảy trường hợp. Chọn tập ví dụ theo rủi ro và ý nghĩa của từng nhánh. Với dữ liệu văn bản, có thể xem xét chuỗi rỗng, chỉ có khoảng trắng, ký tự Unicode, độ dài tối thiểu và tối đa, cũng như ký tự không hợp lệ. Với ngày giờ, xem xét thời điểm ngay trước, đúng tại và ngay sau mốc, múi giờ và thay đổi ngày.

Kỳ vọng trong dữ liệu kiểm thử nên được xác định độc lập với mã triển khai. Ví dụ, không gọi lại cùng hàm tính phí để tạo `expectedFee`, vì khi thuật toán sai, cả kết quả thực tế và kỳ vọng có thể cùng sai theo một cách. Ghi trực tiếp kết quả mong đợi hoặc xây dựng dữ liệu từ một bảng quy tắc đã được xác nhận.

Mỗi phương thức tham số hóa nên kiểm tra một hành vi hoặc một quy tắc. Nếu một bộ dữ liệu cần nhiều kiểu xác minh khác nhau, chia thành nhiều phương thức với tên cụ thể. Tránh đưa logic điều kiện phức tạp vào chính phương thức kiểm thử; việc đọc bảng dữ liệu nên đơn giản hơn việc đọc nhiều kiểm thử sao chép.

## Đưa kiểm thử tham số hóa vào chu trình TDD

Một cách thực hành có thể áp dụng cho từng quy tắc:

1. **Làm rõ quy tắc:** trao đổi tiêu chí chấp nhận và thống nhất hành vi tại các ranh giới.
2. **Chọn ví dụ:** lập bảng đầu vào và kết quả mong đợi, bao gồm trường hợp thông thường và trường hợp biên có ý nghĩa.
3. **Viết kiểm thử tham số hóa:** dùng `@ValueSource` cho một tham số, `@CsvSource` cho các cặp đầu vào-kết quả hoặc `@MethodSource` cho dữ liệu phức tạp.
4. **Chạy Red:** xác nhận kiểm thử được phát hiện và thất bại vì hành vi chưa được triển khai, không phải do cấu hình hoặc lỗi môi trường.
5. **Triển khai Green:** viết mã tối thiểu để các ví dụ đạt; khi có ví dụ thất bại, dùng dữ liệu và tên lần chạy để xác định trường hợp bị sai.
6. **Refactor:** cải thiện mã và bộ dữ liệu khi kiểm thử xanh, sau đó chạy lại các kiểm thử liên quan.
7. **Mở rộng có chủ đích:** thêm ví dụ khi có quy tắc mới, lỗi hồi quy hoặc rủi ro mới được phát hiện.

Trong code review, người xem nên kiểm tra liệu các ví dụ có phản ánh tiêu chí chấp nhận, các ngưỡng có được biểu diễn đúng, kết quả mong đợi có độc lập với mã sản xuất và tên lần chạy có giúp nhận biết lỗi hay không. Kiểm thử tham số hóa cũng phải chạy ổn định, độc lập với thứ tự và không chia sẻ trạng thái có thể làm sai lệch kết quả giữa các lần chạy.

## Những lỗi thường gặp

- **Gom nhiều quy tắc vào một phương thức:** khi một lần chạy thất bại, không rõ quy tắc nào bị vi phạm. Tách thành phương thức theo hành vi.
- **Chọn dữ liệu chỉ ở giữa miền:** kiểm thử có thể đạt nhưng vẫn bỏ sót lỗi tại ngưỡng. Bổ sung giá trị ngay dưới, đúng tại và ngay trên ranh giới.
- **Tạo kết quả mong đợi bằng chính mã đang kiểm tra:** điều này có thể che giấu lỗi vì hai phía dùng chung một thuật toán sai. Xác định kỳ vọng độc lập.
- **Dùng nguồn dữ liệu khó đọc:** một `@MethodSource` quá dài hoặc nhiều cột không có ý nghĩa làm người xem khó hiểu. Đặt tên mô tả hoặc tách bộ dữ liệu.
- **Nhầm số lần chạy với số phương thức:** một phương thức tham số hóa tạo nhiều lần chạy trong báo cáo; điều đó là chủ đích và không có nghĩa kiểm thử bị lặp ngoài ý muốn.
- **Dùng test double không phù hợp:** nếu một ví dụ cần phụ thuộc có thể kiểm soát, truyền stub hoặc fake ổn định; không để kiểm thử đơn vị phụ thuộc mạng hoặc đồng hồ thật.
- **Bỏ qua trường hợp lỗi:** kiểm thử kết quả bình thường nhưng không xác minh dữ liệu không hợp lệ hoặc ngoại lệ được quy định.

Nếu bảng dữ liệu trở nên quá lớn, hãy xem xét `@CsvFileSource` hoặc một phương thức nguồn có cấu trúc. File CSV nên được đặt trong tài nguyên kiểm thử và có tên cột hoặc tài liệu mô tả quy tắc để người bảo trì hiểu nguồn gốc dữ liệu. Không nên chuyển toàn bộ logic kiểm thử sang file ngoài vì khi đó hành vi mong đợi khó được xem xét cùng mã.

## Tổng kết

Kiểm thử tham số hóa giúp một phương thức kiểm thử diễn đạt nhiều ví dụ của cùng một quy tắc. Với JUnit 5, `@ValueSource` phù hợp cho danh sách một tham số, `@CsvSource` cho bảng đầu vào và kết quả, còn `@MethodSource` hỗ trợ dữ liệu phức tạp hoặc cần mô tả rõ ràng. Khi chọn ví dụ theo phân vùng và ranh giới, đặt kỳ vọng độc lập với mã triển khai và dùng tên lần chạy dễ hiểu, kiểm thử tham số hóa trở thành công cụ hữu ích trong Red–Green–Refactor: phản hồi nhanh, chỉ ra đầu vào gây lỗi và giúp nhóm mở rộng hành vi một cách an toàn.
