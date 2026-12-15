# Viết ca kiểm thử đầu tiên bằng JUnit Jupiter

JUnit Jupiter là bộ API kiểm thử dành cho Java, thường được dùng để viết và chạy các kiểm thử tự động trong dự án. Khi thực hành Test-Driven Development (TDD), lập trình viên dùng Jupiter để mô tả hành vi mong đợi, chạy kiểm thử và quan sát kết quả **Red**, viết lượng mã vừa đủ để đạt **Green**, rồi **Refactor** trong khi vẫn giữ các kiểm thử thành công.

Bài này hướng dẫn tạo một ca kiểm thử đầu tiên, đọc cấu trúc kiểm thử, chạy bằng Maven hoặc Gradle, mở rộng kiểm tra trường hợp biên và cô lập phụ thuộc. Ví dụ dùng quy tắc tính phí vận chuyển để làm rõ cách viết kiểm thử theo hành vi.

## 1. JUnit Jupiter nằm ở đâu trong JUnit 5?

JUnit 5 là thế hệ kiến trúc kiểm thử gồm ba phần phối hợp:

- **JUnit Platform:** Nền tảng khởi chạy và khám phá các bộ kiểm thử từ IDE, Maven, Gradle hoặc công cụ khác.
- **JUnit Jupiter:** Mô hình lập trình và API để viết kiểm thử theo phong cách JUnit 5, bao gồm annotation, assertion và extension.
- **JUnit Vintage:** Engine hỗ trợ chạy các kiểm thử JUnit 3 và JUnit 4 trên JUnit Platform trong giai đoạn chuyển đổi.

Khi nói “viết kiểm thử bằng JUnit Jupiter”, ta đang nói đến API và mô hình lập trình của Jupiter. Engine Jupiter chịu trách nhiệm khám phá và chạy các kiểm thử đó trên Platform. Với dự án Java mới, thông thường chỉ cần cấu hình Jupiter và bật JUnit Platform cho bộ chạy kiểm thử.

## 2. Thêm JUnit Jupiter vào dự án

Trước tiên, xác định dự án đang dùng Maven hay Gradle và phiên bản Java mà dự án hỗ trợ. Hãy ưu tiên phiên bản JUnit đã được quản lý tập trung bởi BOM, version catalog hoặc cấu hình chung của nhóm để tránh trộn các phiên bản API và engine.

### Maven

Thêm dependency `junit-jupiter` với phạm vi `test` vào `pom.xml`. Giá trị `junit.version` cần được khai báo trong `properties` hoặc được quản lý bằng BOM của dự án.

```xml
<properties>
    <junit.version>VERSION_MANAGED_BY_PROJECT</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Maven cần một phiên bản Maven Surefire Plugin hỗ trợ JUnit Platform để khám phá và chạy Jupiter tests. Nếu dự án đã có cấu hình plugin hoặc parent POM quản lý plugin, hãy dùng cấu hình đó thay vì thêm một phiên bản xung đột.

### Gradle Kotlin DSL

Trong `build.gradle.kts`, khai báo dependency kiểm thử và yêu cầu task `test` sử dụng JUnit Platform:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:VERSION_MANAGED_BY_PROJECT")
}

tasks.test {
    useJUnitPlatform()
}
```

Thay `VERSION_MANAGED_BY_PROJECT` bằng phiên bản do dự án quản lý. Nếu dự án dùng Groovy DSL, cú pháp dependency sẽ khác đôi chút nhưng vẫn cần bật `useJUnitPlatform()` cho task kiểm thử.

Thông thường, mã sản phẩm nằm trong `src/main/java`, còn mã kiểm thử nằm trong `src/test/java`. Giữ package của lớp kiểm thử giống package của lớp được kiểm tra giúp việc tìm lớp và truy cập API dễ dàng hơn. Một lớp kiểm thử thường có tên kết thúc bằng `Test`, ví dụ `ShippingFeeCalculatorTest`.

## 3. Cấu trúc của một ca kiểm thử Jupiter

Một ca kiểm thử cơ bản gồm ba phần theo mẫu **Arrange – Act – Assert**:

1. **Arrange (chuẩn bị):** Tạo đối tượng và dữ liệu đầu vào cần thiết.
2. **Act (thực thi):** Gọi hành vi cần kiểm tra.
3. **Assert (xác nhận):** So sánh kết quả thực tế với kết quả mong đợi.

Ví dụ nhỏ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        // Arrange
        var calculator = new Calculator();

        // Act
        var result = calculator.add(2, 3);

        // Assert
        assertEquals(5, result);
    }
}
```

`@Test` đánh dấu phương thức là một ca kiểm thử Jupiter. `assertEquals(expected, actual)` xác nhận giá trị thực tế bằng giá trị mong đợi. Khi kết quả không khớp, JUnit báo kiểm thử thất bại và hiển thị hai giá trị để lập trình viên điều tra.

Một số quy ước giúp kiểm thử dễ đọc:

- Đặt tên theo hành vi và điều kiện, ví dụ `returnsFreeShippingWhenOrderMeetsThreshold`.
- Mỗi kiểm thử tập trung vào một hành vi có thể hiểu độc lập.
- Dùng dữ liệu đầu vào rõ ràng và kết quả mong đợi cụ thể.
- Không phụ thuộc vào thứ tự chạy hoặc trạng thái còn sót lại từ kiểm thử khác.
- Kiểm thử hành vi quan sát được qua API công khai, tránh khóa chặt kiểm thử vào chi tiết triển khai nội bộ.

## 4. Viết ca kiểm thử đầu tiên theo Red–Green–Refactor

Giả sử yêu cầu nghiệp vụ là: đơn hàng có tổng tiền dưới 500.000 đồng chịu phí vận chuyển 30.000 đồng; từ 500.000 đồng trở lên được miễn phí vận chuyển. Tổng tiền âm là dữ liệu không hợp lệ.

Ta sẽ phát triển `ShippingFeeCalculator` bằng TDD. Quy tắc cần kiểm tra được mô tả độc lập với cách triển khai: đầu vào là tổng tiền đơn hàng, đầu ra là phí vận chuyển.

### Bước 1: Red — viết kiểm thử trước

Tạo `ShippingFeeCalculatorTest.java` trong `src/test/java`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        var calculator = new ShippingFeeCalculator();

        assertEquals(30_000L, calculator.calculate(499_999L));
    }
}
```

Kiểm thử nêu rõ hành vi: khi tổng tiền là 499.999 đồng, phí vận chuyển phải là 30.000 đồng. Nếu lớp sản phẩm chưa tồn tại, hãy tạo một khung tối thiểu để dự án biên dịch, ví dụ:

```java
public class ShippingFeeCalculator {
    public long calculate(long orderTotal) {
        return 0L;
    }
}
```

Chạy kiểm thử. Nó biên dịch nhưng thất bại ở assertion vì kết quả thực tế là `0`, trong khi mong đợi là `30000`. Đây là tín hiệu Red hữu ích: kiểm thử đã chạy và chứng minh hành vi cần thiết chưa được triển khai. Nếu kiểm thử chỉ thất bại do thiếu import, sai cấu hình hoặc lỗi biên dịch, hãy sửa vấn đề môi trường trước; lỗi biên dịch không thay thế cho phản hồi hành vi mà ta muốn quan sát.

### Bước 2: Green — viết mã tối thiểu để kiểm thử đạt

Thay phần thân tạm thời bằng cách triển khai quy tắc:

```java
public final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_SHIPPING_FEE = 30_000L;

    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }

        return orderTotal >= FREE_SHIPPING_THRESHOLD
            ? 0L
            : STANDARD_SHIPPING_FEE;
    }
}
```

Chạy lại `ShippingFeeCalculatorTest`. Kết quả mong đợi là kiểm thử chuyển sang thành công: phí vận chuyển cho đơn hàng 499.999 đồng bằng 30.000 đồng. Mã hiện tại đáp ứng quy tắc đã được kiểm thử mà chưa cần thêm cấu trúc phức tạp.

### Bước 3: Mở rộng kiểm thử trường hợp biên

Khi ca đầu tiên đã đạt, bổ sung các trường hợp ngay dưới ngưỡng, đúng ngưỡng và ngay trên ngưỡng. JUnit Jupiter hỗ trợ kiểm thử tham số bằng `@ParameterizedTest` và `@CsvSource`, giúp chạy cùng một hành vi với nhiều bộ dữ liệu:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesShippingFeeAtAndAroundThreshold(
        long orderTotal,
        long expectedFee
    ) {
        assertEquals(expectedFee, calculator.calculate(orderTotal));
    }

    @Test
    void rejectsNegativeOrderTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(-1L)
        );
    }
}
```

`@CsvSource` cung cấp từng cặp tổng tiền và phí mong đợi. JUnit chạy phương thức tham số hóa một lần cho mỗi dòng dữ liệu. Ca kiểm thử âm xác nhận hợp đồng lỗi: đầu vào âm phải ném `IllegalArgumentException`. Các kiểm thử này bao phủ giá trị bằng ngưỡng và hai phía của ngưỡng, đồng thời kiểm tra dữ liệu không hợp lệ.

Nếu thêm một ca mới và nó thất bại, hãy xác định xem lỗi nằm ở quy tắc sản phẩm hay ở cách viết kiểm thử. Chỉnh sửa mã để đáp ứng yêu cầu, chạy lại toàn bộ kiểm thử liên quan rồi mới tiếp tục. Không thay đổi kết quả mong đợi chỉ để làm cho một triển khai sai trở thành màu xanh.

### Bước 4: Refactor — cải thiện thiết kế

Khi các kiểm thử đã đạt, xem lại tên hằng số, tên phương thức và cấu trúc điều kiện. Ví dụ, tách ngưỡng và phí thành hằng số có tên giúp ý nghĩa nghiệp vụ rõ hơn. Nếu sau này có nhiều chính sách vận chuyển, có thể cân nhắc đưa chính sách vào một đối tượng riêng hoặc truyền cấu hình qua constructor.

Sau mỗi thay đổi cấu trúc, chạy lại các kiểm thử. Refactor chỉ hoàn tất khi hành vi quan sát được vẫn giữ nguyên. Không nên thêm abstraction chỉ để làm ví dụ phức tạp hơn; hãy để nhu cầu thực tế và độ khó bảo trì dẫn dắt thay đổi thiết kế.

## 5. Các annotation và assertion thường dùng

JUnit Jupiter cung cấp các annotation để tổ chức kiểm thử và các assertion để xác nhận kết quả.

| Annotation | Công dụng |
|---|---|
| `@Test` | Đánh dấu một phương thức kiểm thử thông thường. |
| `@DisplayName` | Đặt tên hiển thị dễ đọc cho lớp hoặc phương thức kiểm thử. |
| `@BeforeEach` | Chạy phương thức chuẩn bị trước mỗi ca kiểm thử. |
| `@AfterEach` | Chạy phương thức dọn dẹp sau mỗi ca kiểm thử. |
| `@BeforeAll` | Chạy một lần trước tất cả ca kiểm thử trong lớp; mặc định phương thức thường cần là `static`. |
| `@AfterAll` | Chạy một lần sau tất cả ca kiểm thử trong lớp; mặc định phương thức thường cần là `static`. |
| `@Nested` | Nhóm các kiểm thử liên quan trong lớp lồng nhau. |
| `@ParameterizedTest` | Chạy cùng một phương thức kiểm thử với nhiều bộ tham số. |
| `@Disabled` | Tạm bỏ qua một kiểm thử; cần ghi rõ lý do và xử lý để tránh bỏ quên. |

Các assertion cơ bản:

| Assertion | Khi sử dụng |
|---|---|
| `assertEquals(expected, actual)` | Kết quả thực tế phải bằng giá trị mong đợi. |
| `assertTrue(condition)` / `assertFalse(condition)` | Điều kiện phải đúng hoặc sai. |
| `assertNull(value)` / `assertNotNull(value)` | Kiểm tra giá trị null hoặc khác null. |
| `assertThrows(Exception.class, executable)` | Xác nhận hành vi ném loại ngoại lệ mong đợi. |
| `assertAll(...)` | Gom nhiều assertion để JUnit báo cáo tất cả lỗi trong nhóm. |

Ví dụ xác nhận ngoại lệ nên kiểm tra đúng loại lỗi và, khi thông điệp là một phần của hợp đồng, có thể kiểm tra cả thông điệp:

```java
var exception = assertThrows(
    IllegalArgumentException.class,
    () -> calculator.calculate(-1L)
);

assertEquals("Order total cannot be negative", exception.getMessage());
```

Chỉ kiểm tra thông điệp khi nó ổn định và có ý nghĩa đối với người gọi. Nếu thông điệp chỉ là chi tiết nội bộ, kiểm tra loại ngoại lệ thường ít ràng buộc hơn.

## 6. Chạy kiểm thử và đọc kết quả

Có thể chạy một lớp kiểm thử từ IDE bằng cách chọn biểu tượng chạy cạnh lớp hoặc phương thức. Trong terminal, dùng lệnh tương ứng với công cụ build của dự án.

Với Maven Wrapper trên Windows:

```powershell
.\mvnw.cmd -Dtest=ShippingFeeCalculatorTest test
```

Với Gradle Wrapper trên Windows:

```powershell
.\gradlew.bat test --tests "*ShippingFeeCalculatorTest"
```

Thực tế, kiểm thử chạy từ thư mục gốc của dự án và dùng đúng wrapper đã được commit trong repository. Nếu dự án không có wrapper, dùng lệnh Maven hoặc Gradle đã được nhóm cài đặt và quản lý.

Kết quả thường cho biết số kiểm thử đã chạy, số thành công, số thất bại và số bị bỏ qua. Khi kiểm thử thất bại:

1. Đọc tên phương thức kiểm thử và thông báo assertion để biết hành vi nào không đạt.
2. Đối chiếu expected với actual; kiểm tra dữ liệu đầu vào và điều kiện biên.
3. Đọc stack trace tại dòng kiểm thử và vị trí mã sản phẩm được gọi.
4. Sửa nguyên nhân, chạy lại ca vừa lỗi rồi chạy toàn bộ nhóm kiểm thử liên quan.

Một số lỗi cấu hình thường gặp:

- **Không tìm thấy kiểm thử:** Kiểm tra file nằm trong source set kiểm thử, tên lớp theo quy ước build tool và phương thức có `@Test` đúng package `org.junit.jupiter.api`.
- **Không nhận ra annotation Jupiter:** Kiểm tra dependency `junit-jupiter`, engine và việc bật JUnit Platform.
- **Không tìm thấy `@ParameterizedTest`:** Kiểm tra dependency có module Jupiter Params; artifact tổng hợp `junit-jupiter` thường đã bao gồm module này.
- **Lỗi do nhiều phiên bản JUnit:** Kiểm tra dependency tree, BOM và plugin để bảo đảm API, engine và Platform tương thích.
- **Kiểm thử chạy riêng nhưng thất bại khi chạy cả lớp:** Kiểm tra trạng thái dùng chung, dữ liệu không được dọn dẹp hoặc sự phụ thuộc vào thứ tự chạy.

## 7. Kiểm thử phụ thuộc bằng test double

Một kiểm thử đơn vị nên tập trung vào hành vi của đối tượng đang kiểm tra. Nếu đối tượng phụ thuộc vào cơ sở dữ liệu, mạng hoặc một dịch vụ khác, hãy cân nhắc thay thế phụ thuộc đó bằng **test double** để kiểm soát dữ liệu và tránh biến kiểm thử đơn vị thành kiểm thử tích hợp ngoài ý muốn.

Ba loại test double thường gặp:

- **Stub:** Trả về dữ liệu đã định trước để tạo tình huống kiểm thử, ví dụ luôn báo một mã hàng còn tồn kho.
- **Fake:** Có triển khai đơn giản nhưng hoạt động được, ví dụ repository lưu dữ liệu trong bộ nhớ thay cho cơ sở dữ liệu thật.
- **Mock:** Ghi nhận lời gọi để xác minh tương tác khi chính tương tác đó là một phần của hợp đồng cần kiểm tra.

Nên thiết kế phụ thuộc qua interface hoặc constructor injection để có thể truyền triển khai thật trong ứng dụng và test double trong kiểm thử. Ví dụ, `OrderService` có thể nhận một `InventoryGateway` qua constructor; kiểm thử truyền vào một fake nhỏ do test tạo ra. Cách này giúp kiểm soát kết quả tồn kho mà không cần gọi dịch vụ bên ngoài.

Không cần mock mọi phụ thuộc. Nếu một đối tượng là đơn giản và ổn định, dùng trực tiếp có thể làm kiểm thử dễ đọc hơn. Lạm dụng mock hoặc xác minh quá nhiều lời gọi nội bộ khiến kiểm thử dễ hỏng khi tái cấu trúc dù hành vi bên ngoài không đổi. Khi mục tiêu là xác minh cách các thành phần thật giao tiếp, hãy viết kiểm thử tích hợp ở môi trường phù hợp.

## 8. Nguyên tắc để kiểm thử hữu ích và ổn định

- **Kiểm thử theo hành vi:** Tên và assertion thể hiện điều người gọi quan sát được, không mô tả từng dòng mã nội bộ.
- **Giữ kiểm thử độc lập:** Mỗi ca tự chuẩn bị dữ liệu, không phụ thuộc thứ tự hoặc trạng thái từ ca khác.
- **Ưu tiên tốc độ:** Kiểm thử đơn vị không nên gọi mạng hay dịch vụ thật; giữ kiểm thử nhỏ để chạy thường xuyên trong chu trình TDD.
- **Dữ liệu có chủ đích:** Chọn giá trị đại diện, giá trị sát ngưỡng và dữ liệu không hợp lệ theo quy tắc nghiệp vụ.
- **Không che giấu lỗi:** Tránh bắt ngoại lệ chung rồi bỏ qua, assertion quá rộng hoặc đánh dấu `@Disabled` mà không có lý do theo dõi.
- **Tách cấp độ rõ ràng:** Dùng Jupiter cho nhiều loại kiểm thử được; cấp độ được quyết định bởi phạm vi và phụ thuộc thực sự được kiểm tra, không phải bởi annotation `@Test`.
- **Chạy lại sau refactor:** Mỗi thay đổi cấu trúc cần được bảo vệ bởi bộ kiểm thử liên quan trước khi hoàn tất.

## 9. Bài tập thực hành

Hãy tạo một lớp `DiscountCalculator` với quy tắc: đơn hàng từ 1.000.000 đồng được giảm 10%; đơn hàng dưới ngưỡng không được giảm; tổng tiền âm không hợp lệ.

Thực hiện theo thứ tự:

1. Viết một kiểm thử Jupiter xác nhận đơn hàng 1.000.000 đồng được giảm 100.000 đồng. Chạy và quan sát Red.
2. Viết mã tối thiểu để kiểm thử đạt Green.
3. Bổ sung kiểm thử cho 999.999 đồng, 1.000.001 đồng và tổng tiền âm. Có thể dùng `@ParameterizedTest` cho các giá trị hợp lệ.
4. Refactor tên hằng số và cấu trúc tính toán nếu cần; chạy lại toàn bộ kiểm thử.
5. Viết thêm một ca kiểm thử cho tình huống đầu vào bằng 0 và giải thích kết quả mong đợi theo quy tắc đã cho.

Khi hoàn thành, hãy tự trả lời: kiểm thử nào được viết trước mã, kiểm thử nào bảo vệ trường hợp biên, và có phụ thuộc nào cần test double hay không? Nêu rõ lý do dựa trên phạm vi kiểm thử.

## Kết luận

JUnit Jupiter cung cấp `@Test`, assertion, kiểm thử tham số và các công cụ tổ chức ca kiểm thử để biến hành vi mong đợi thành phản hồi tự động. Khi kết hợp với TDD, hãy bắt đầu từ một kiểm thử nhỏ, quan sát Red có ý nghĩa, viết mã tối thiểu để đạt Green rồi Refactor và chạy lại kiểm thử. Bổ sung dữ liệu biên, xử lý phụ thuộc bằng test double khi cần và giữ các kiểm thử đơn vị nhanh, độc lập để thay đổi mã an toàn hơn.
