# Luyện vòng TDD đầu tiên với quy tắc tính toán hoặc chuyển đổi đơn giản

Test-Driven Development (TDD) trở nên dễ hiểu nhất khi được thực hành trên một quy tắc nhỏ, có đầu vào và kết quả mong đợi rõ ràng. Thay vì viết toàn bộ chức năng rồi mới kiểm tra, ta bắt đầu bằng một test mô tả hành vi, chạy test để thấy nó thất bại, viết phần mã tối thiểu để test đạt, sau đó cải thiện cấu trúc mà vẫn giữ nguyên kết quả. Đó là chu trình **Red–Green–Refactor**.

Bài thực hành này thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Mô-đun hướng dẫn thực hành TDD với JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn. Trong chương **Thực hành**, ta sẽ luyện một vòng TDD đầu tiên bằng bài toán chuyển đổi nhiệt độ từ độ C sang độ F. Bài toán đủ nhỏ để tập trung vào quy trình, nhưng vẫn có thể kiểm tra nhiều giá trị đại diện và giá trị biên.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Chuyển một quy tắc đơn giản thành test có expected result rõ ràng.
- Chạy test trước khi cài đặt hành vi và nhận biết một lần thất bại có ý nghĩa.
- Viết mã tối thiểu để chuyển test từ đỏ sang xanh.
- Bổ sung trường hợp kiểm tra mà không làm test phụ thuộc vào nhau.
- Refactor tên và cấu trúc test khi toàn bộ hành vi vẫn được bảo vệ.
- Giải thích vì sao expected result phải được xác định độc lập với mã sản phẩm.

## 2. Bài toán và yêu cầu

Ta cần tạo một lớp `TemperatureConverter` có phương thức `celsiusToFahrenheit` để chuyển nhiệt độ từ độ Celsius (°C) sang độ Fahrenheit (°F).

Quy tắc đã xác định:

\[
F = C \times \frac{9}{5} + 32
\]

Trong đó `C` là nhiệt độ Celsius đầu vào và `F` là nhiệt độ Fahrenheit trả về. Phương thức nhận một giá trị `double` và trả về `double`. Bài tập này xét các giá trị Celsius hữu hạn; chưa đặt thêm quy tắc làm tròn hoặc xử lý dữ liệu không hữu hạn như `NaN` và vô cực.

Các ví dụ tham chiếu được tính độc lập từ công thức:

| Đầu vào Celsius | Phép tính | Kết quả Fahrenheit mong đợi |
|---:|---|---:|
| 0 | (0 \times 9/5 + 32) | 32 |
| 100 | (100 \times 9/5 + 32) | 212 |
| -40 | (-40 \times 9/5 + 32) | -40 |
| 25 | (25 \times 9/5 + 32) | 77 |

Các giá trị này đủ để bắt đầu. `0` là một điểm tham chiếu dễ kiểm tra, `100` là điểm sôi của nước ở điều kiện áp suất tiêu chuẩn, `-40` là điểm hai thang nhiệt gặp nhau, còn `25` kiểm tra một giá trị thông thường khác. Expected được ghi thành hằng số trong test; không gọi phương thức đang kiểm thử để tự tạo kết quả mong đợi.

## 3. Chuẩn bị dự án

Ví dụ sử dụng Java 17 trở lên và JUnit 5. Với Maven, cấu trúc thư mục tối thiểu như sau:

```text
temperature-converter/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/temperature/
    │           └── TemperatureConverter.java
    └── test/
        └── java/
            └── com/example/temperature/
                └── TemperatureConverterTest.java
```

Trong `pom.xml`, cần có JUnit Jupiter ở phạm vi test và một phiên bản Maven Surefire hỗ trợ JUnit 5. Ví dụ phần cấu hình phụ thuộc và plugin:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
    </plugins>
</build>
```

Nếu dự án đã cấu hình JUnit 5, không cần thêm dependency lần nữa. Với Gradle, dependency tương ứng thường được khai báo bằng `testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")` và tác vụ `test` cần dùng JUnit Platform.

Chạy test bằng `mvn test`. Trong ví dụ này, các lệnh được chạy từ thư mục gốc của dự án.

## 4. Red – viết test trước

Bắt đầu bằng một test duy nhất cho trường hợp `0°C` phải chuyển thành `32°F`. Tạo file `TemperatureConverterTest.java` trong `src/test/java/com/example/temperature/`:

```java
package com.example.temperature;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TemperatureConverterTest {
    private final TemperatureConverter converter = new TemperatureConverter();

    @Test
    void convertsZeroCelsiusTo32Fahrenheit() {
        double actual = converter.celsiusToFahrenheit(0.0);

        assertEquals(32.0, actual, 0.0001);
    }
}
```

Test mô tả rõ ba yếu tố:

- **Arrange:** tạo `TemperatureConverter`.
- **Act:** gọi `celsiusToFahrenheit(0.0)`.
- **Assert:** kết quả phải bằng `32.0`, với sai số cho phép `0.0001`.

Chạy:

```bash
mvn test
```

Ở lần chạy đầu, test có thể chưa biên dịch vì lớp hoặc phương thức chưa tồn tại. Đây là dấu hiệu API cần được tạo. Hãy thêm bộ khung tối thiểu để dự án biên dịch, ví dụ phương thức tạm thời trả về `0.0`, rồi chạy lại. Lúc này test phải thất bại ở assertion: expected là `32.0`, actual là `0.0`.

Điều cần quan sát là test thất bại vì hành vi chuyển đổi chưa được cài đặt. Nếu lỗi do import sai, package không khớp, JUnit chưa cấu hình hoặc test không được khám phá, đó chưa phải tín hiệu Red có ý nghĩa. Sửa vấn đề cấu hình hoặc biên dịch trước khi tiếp tục.

## 5. Green – viết phần mã tối thiểu

Tạo `TemperatureConverter.java` trong `src/main/java/com/example/temperature/`. Sau khi test đỏ vì assertion, thay phần thân tạm thời bằng công thức đã cho:

```java
package com.example.temperature;

public class TemperatureConverter {
    public double celsiusToFahrenheit(double celsius) {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

Chạy lại:

```bash
mvn test
```

Test đầu tiên phải chuyển sang xanh. Phép tính dùng `9.0` và `5.0` để biểu thức được tính bằng số thực. Nếu viết `celsius * 9 / 5 + 32` với kiểu số nguyên ở mọi toán hạng trung gian trong một bài toán tương tự, phép chia nguyên có thể làm mất phần thập phân. Ở đây tham số là `double`, nhưng viết hằng số rõ ràng vẫn giúp người đọc hiểu ý định tính toán số thực.

Ở bước Green, chưa cần tạo framework chuyển đổi tổng quát, enum đơn vị, cấu hình vùng hoặc lớp factory. Một phương thức nhỏ đã đáp ứng hành vi hiện tại. Những tính năng mới chỉ được thêm khi có yêu cầu và test riêng.

## 6. Mở rộng bằng các test mới

Sau khi trường hợp đầu tiên đạt, bổ sung một trường hợp tại một thời điểm. Trước mỗi thay đổi mã, hãy viết test mô tả dữ liệu và kết quả mới, chạy để xác nhận test thất bại đúng như dự kiến, rồi mới cập nhật implementation nếu cần.

### Trường hợp 100°C

Thêm phương thức test sau vào `TemperatureConverterTest`:

```java
@Test
void converts100CelsiusTo212Fahrenheit() {
    double actual = converter.celsiusToFahrenheit(100.0);

    assertEquals(212.0, actual, 0.0001);
}
```

Chạy test. Nếu công thức hiện tại đã tổng quát và test đạt, không cần thay đổi mã sản phẩm. TDD không yêu cầu phải tạo một thay đổi production cho mọi test mới; mục đích là để test xác nhận quy tắc và chỉ thêm mã khi hành vi chưa được hỗ trợ.

### Trường hợp -40°C

Thêm phương thức test sau vào `TemperatureConverterTest`:

```java
@Test
void convertsMinus40CelsiusToMinus40Fahrenheit() {
    double actual = converter.celsiusToFahrenheit(-40.0);

    assertEquals(-40.0, actual, 0.0001);
}
```

Trường hợp này giúp phát hiện lỗi quên cộng 32 hoặc đặt sai dấu trong công thức. Nếu test thất bại, đọc actual và expected trước khi sửa mã; không thay expected theo kết quả hiện tại.

### Trường hợp 25°C

Thêm phương thức test sau vào `TemperatureConverterTest`:

```java
@Test
void converts25CelsiusTo77Fahrenheit() {
    double actual = converter.celsiusToFahrenheit(25.0);

    assertEquals(77.0, actual, 0.0001);
}
```

Đây là một giá trị thông thường khác, tránh để bộ test chỉ chứa những ví dụ đặc biệt như 0, 100 và -40.

Sau các bước trên, toàn bộ test cần đạt cùng lúc. Chạy `mvn test` sau mỗi lần thêm trường hợp để nhận phản hồi nhanh và phát hiện hồi quy ngay khi xuất hiện.

## 7. Refactor – cải thiện cấu trúc khi test đã xanh

Khi các test đang đạt, ta có thể cải thiện cách tổ chức test mà không đổi hành vi. Bốn test riêng hiện cùng kiểm tra một quy tắc chuyển đổi, chỉ khác dữ liệu đầu vào và expected. JUnit 5 có `@ParameterizedTest` và `@CsvSource` để biểu diễn các bộ dữ liệu đó gọn hơn.

Thay phần test bằng:

```java
package com.example.temperature;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TemperatureConverterTest {
    private final TemperatureConverter converter = new TemperatureConverter();

    @ParameterizedTest(name = "{0}°C được chuyển thành {1}°F")
    @CsvSource({
        "0.0, 32.0",
        "100.0, 212.0",
        "-40.0, -40.0",
        "25.0, 77.0"
    })
    void convertsCelsiusToFahrenheit(double celsius, double expectedFahrenheit) {
        double actual = converter.celsiusToFahrenheit(celsius);

        assertEquals(expectedFahrenheit, actual, 0.0001);
    }
}
```

Chạy lại toàn bộ test. Nếu test vẫn đạt, việc refactor đã giữ nguyên hành vi. Báo cáo tham số hóa hiển thị từng bộ dữ liệu, nên vẫn biết chính xác đầu vào nào thất bại.

Refactor không có nghĩa phải thay đổi mã cho khác đi. Nếu implementation đã đơn giản và dễ hiểu, có thể giữ nguyên. Ta chỉ nên trích xuất hằng số, đổi tên hoặc tách phương thức khi thay đổi đó làm mã rõ hơn mà không tạo độ phức tạp không cần thiết.

## 8. Toàn bộ mã sau vòng TDD đầu tiên

Sau các bước trên, hai file chính có thể có nội dung như sau.

`src/main/java/com/example/temperature/TemperatureConverter.java`:

```java
package com.example.temperature;

public class TemperatureConverter {
    public double celsiusToFahrenheit(double celsius) {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

`src/test/java/com/example/temperature/TemperatureConverterTest.java`:

```java
package com.example.temperature;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TemperatureConverterTest {
    private final TemperatureConverter converter = new TemperatureConverter();

    @ParameterizedTest(name = "{0}°C được chuyển thành {1}°F")
    @CsvSource({
        "0.0, 32.0",
        "100.0, 212.0",
        "-40.0, -40.0",
        "25.0, 77.0"
    })
    void convertsCelsiusToFahrenheit(double celsius, double expectedFahrenheit) {
        double actual = converter.celsiusToFahrenheit(celsius);

        assertEquals(expectedFahrenheit, actual, 0.0001);
    }
}
```

Các giá trị expected trong `@CsvSource` là ví dụ tham chiếu độc lập. Không viết một helper như `expected = converter.celsiusToFahrenheit(celsius)` vì khi đó test sẽ so sánh hàm với chính nó và không phát hiện được lỗi công thức.

## 9. Cách đọc kết quả khi test thất bại

Khi một test đỏ, hãy kiểm tra theo thứ tự:

1. **Tên test và dữ liệu:** tình huống nào đang được chạy?
2. **Expected và actual:** test mong đợi gì, mã trả về gì?
3. **Dòng assertion:** sai lệch xuất hiện ở phép kiểm tra nào?
4. **Phần chuẩn bị:** đối tượng và dữ liệu đầu vào có đúng không?
5. **Implementation:** công thức, kiểu dữ liệu hoặc thứ tự phép tính có sai không?

Một số lỗi có thể gặp trong bài này:

| Lỗi trong implementation | Biểu hiện có thể thấy | Cách kiểm tra |
|---|---|---|
| Quên cộng 32 | `0°C` cho ra `0°F` | Kiểm tra phần bù giữa hai thang nhiệt |
| Dùng nhầm công thức ngược | Kết quả không khớp ở 0, 100 hoặc 25 | Xác nhận chiều chuyển đổi là Celsius sang Fahrenheit |
| Dùng sai hệ số | Kết quả lệch theo độ lớn đầu vào | Đối chiếu hệ số `9/5` |
| Đổi dấu hoặc đặt sai ngoặc | Giá trị âm, đặc biệt -40, không đúng | Kiểm tra thứ tự nhân, chia và cộng |
| Expected được tính bằng chính SUT | Test có thể xanh dù công thức sai | Ghi expected độc lập từ ví dụ đã xác nhận |
| Sai package hoặc JUnit chưa được cấu hình | Test không biên dịch hoặc không được phát hiện | Kiểm tra cấu trúc source set, import và build |

Không sửa test để khớp với actual khi chưa xem lại yêu cầu. Nếu kết quả khác expected, trước tiên hãy xác minh công thức và dữ liệu tham chiếu. Test xanh chỉ có ý nghĩa khi expected đúng.

## 10. Thực hành mở rộng: chuyển đổi ngược

Khi đã hoàn thành vòng đầu tiên, hãy tự thực hiện một vòng TDD mới cho phương thức `fahrenheitToCelsius`. Công thức được xác định độc lập:

\[
C = (F - 32) \times \frac{5}{9}
\]

Các ví dụ tham chiếu:

| Đầu vào Fahrenheit | Kết quả Celsius mong đợi |
|---:|---:|
| 32 | 0 |
| 212 | 100 |
| -40 | -40 |
| 77 | 25 |

Hãy tự viết test đầu tiên cho `32°F` trước. Chạy test để thấy nó đỏ vì phương thức chưa có, triển khai phần tối thiểu, rồi bổ sung các giá trị còn lại. Chỉ sau khi các test đạt mới xem xét refactor chung.

Một phương thức test tham số hóa hoàn chỉnh có thể có dạng sau khi đặt bên trong `TemperatureConverterTest` (lớp cần có `converter` như ví dụ ở bài chính):

```java
@ParameterizedTest(name = "{0}°F được chuyển thành {1}°C")
@CsvSource({
    "32.0, 0.0",
    "212.0, 100.0",
    "-40.0, -40.0",
    "77.0, 25.0"
})
void convertsFahrenheitToCelsius(double fahrenheit, double expectedCelsius) {
    double actual = converter.fahrenheitToCelsius(fahrenheit);

    assertEquals(expectedCelsius, actual, 0.0001);
}
```

Hãy tự hoàn thành vòng Red–Green trước khi xem phần gợi ý test này. Sau đó triển khai công thức và chạy cả test chuyển đổi xuôi lẫn chuyển đổi ngược để kiểm tra hồi quy.

## 11. Bài tập tự đánh giá

Sau khi hoàn thành bài chính, trả lời các câu hỏi sau:

1. Vì sao test đầu tiên nên kiểm tra một ví dụ cụ thể như `0°C` thay vì viết ngay một bộ test lớn?
2. Trong lần chạy đầu, lỗi biên dịch do lớp chưa tồn tại khác gì lỗi assertion do kết quả sai?
3. Vì sao expected `32.0` cần được ghi trực tiếp hoặc lấy từ nguồn độc lập?
4. Nếu test `100°C` đạt ngay sau khi thêm mà không phải sửa mã sản phẩm, điều đó có trái với TDD không? Vì sao?
5. Vì sao `@ParameterizedTest` phù hợp khi nhiều dữ liệu cùng kiểm tra một quy tắc?
6. Nếu muốn làm tròn kết quả đến một chữ số thập phân, yêu cầu nào cần được làm rõ trước khi viết test?
7. Nếu thêm kiểm tra `NaN` hoặc vô cực, cần xác định hợp đồng đầu vào và kết quả ra sao?

Gợi ý tự đánh giá:

- Mỗi test nên có một mục tiêu dễ hiểu và tạo phản hồi nhanh.
- Lỗi biên dịch cho biết API hoặc cấu hình chưa sẵn sàng; lỗi assertion sau khi test biên dịch cho biết hành vi chưa đạt expected.
- Expected phải độc lập với implementation để phát hiện lỗi trong chính công thức.
- Test mới có thể đạt ngay nếu mã hiện tại đã đáp ứng hành vi; TDD không yêu cầu phải sửa production cho mỗi test.
- Test tham số hóa giảm lặp mà vẫn hiển thị từng bộ dữ liệu trong báo cáo.
- Quy tắc làm tròn và miền đầu vào phải được xác nhận trước khi biến thành tiêu chí kiểm thử.

## 12. Checklist hoàn thành vòng TDD đầu tiên

- [ ] Đã mô tả một quy tắc đơn giản và xác định đầu vào, đầu ra.
- [ ] Expected result đến từ công thức hoặc ví dụ tham chiếu độc lập.
- [ ] Đã viết test đầu tiên trước phần cài đặt hành vi.
- [ ] Đã chạy test và quan sát thất bại có ý nghĩa.
- [ ] Đã viết mã tối thiểu để test đạt.
- [ ] Đã bổ sung các trường hợp đại diện và giá trị biên.
- [ ] Test có thể chạy độc lập, không phụ thuộc thứ tự hoặc trạng thái dùng chung.
- [ ] Đã refactor khi có ích và chạy lại toàn bộ test.
- [ ] Không thêm quy tắc làm tròn hoặc xử lý dữ liệu ngoài phạm vi khi chưa có yêu cầu.
- [ ] Có thể giải thích Red, Green và Refactor đã diễn ra ở những bước nào.

## 13. Kết luận thực hành

Vòng TDD đầu tiên không cần một hệ thống phức tạp. Chỉ cần một quy tắc rõ, một test có expected độc lập và một implementation nhỏ là đã có thể trải nghiệm đầy đủ Red–Green–Refactor. Khi test đỏ đúng lý do, bước Green có mục tiêu cụ thể; khi test xanh, bước Refactor có thể cải thiện cấu trúc mà vẫn bảo vệ hành vi. Lặp lại cách làm này với các trường hợp biên, phụ thuộc và test double sẽ giúp người học xây dựng thói quen nhận phản hồi nhanh và thay đổi mã an toàn.
