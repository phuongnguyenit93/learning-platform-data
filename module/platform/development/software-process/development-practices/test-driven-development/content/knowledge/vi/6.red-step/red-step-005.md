# Xác nhận kiểm thử thất bại vì đúng hành vi đang thiếu

Trong Test-Driven Development (TDD), bước **Red** bắt đầu bằng một kiểm thử mô tả hành vi mong muốn rồi chạy kiểm thử đó trước khi cài đặt hành vi. Mục tiêu không phải chỉ nhìn thấy một dấu hiệu thất bại. Ta cần xác nhận test đã được biên dịch, được chạy, đi qua đúng đường xử lý và thất bại tại phép kiểm tra phản ánh chính xác điều sản phẩm chưa làm được.

Một test đỏ có ý nghĩa cho biết ba điều: yêu cầu đã được diễn đạt thành một kỳ vọng có thể quan sát; dữ liệu kiểm thử thực sự kích hoạt hành vi cần kiểm tra; và mã hiện tại chưa đáp ứng kỳ vọng đó. Nếu test thất bại vì sai import, không tìm thấy lớp, thiếu cấu hình, timeout hoặc lỗi ở bước chuẩn bị dữ liệu, ta chưa có bằng chứng rằng hành vi đang thiếu. Cần xử lý nguyên nhân phụ trước rồi chạy lại để xác nhận Red đúng mục tiêu.

## 1. Red là một bằng chứng về hành vi

Giả sử yêu cầu nghiệp vụ quy định: đơn hàng có tổng tiền từ 500.000 đồng trở lên được miễn phí vận chuyển. Một test tốt phải tạo đơn hàng đúng tại ngưỡng và xác nhận phí bằng 0. Nếu mã hiện tại vẫn tính phí tiêu chuẩn, test sẽ thất bại tại assertion với giá trị thực tế và mong đợi cụ thể.

Trong chu trình Red–Green–Refactor, bước Red giúp kiểm tra chất lượng của chính test trước khi ta dựa vào nó để hướng dẫn việc viết mã. Nếu không quan sát bước này, có thể test không kiểm tra điều ta nghĩ nó đang kiểm tra. Ví dụ, test có thể dùng dữ liệu không bao giờ đi vào nhánh miễn phí, assertion có thể luôn đúng, hoặc test có thể không được JUnit phát hiện.

Một lần chạy Red đạt yêu cầu có các dấu hiệu sau:

- Test được biên dịch và JUnit xác nhận đã thực thi test mới.
- Test thất bại tại assertion hoặc kỳ vọng hành vi cụ thể.
- Thông báo lỗi cho biết giá trị thực tế khác giá trị mong đợi, hoặc hành vi mong đợi đã không xảy ra.
- Dữ liệu chuẩn bị đã đưa chương trình đến đúng điều kiện đang kiểm tra.
- Các test nền liên quan vẫn chạy bình thường, giúp khoanh vùng lỗi vào hành vi mới.

Red không phải mục tiêu cuối cùng. Đây là bước xác nhận rằng test có khả năng phát hiện khoảng cách giữa hành vi hiện tại và hành vi mong muốn.

## 2. Ví dụ: xác nhận miễn phí vận chuyển tại ngưỡng

Giả sử lớp tính phí đã tồn tại nhưng hiện luôn trả về phí tiêu chuẩn:

```java
final class ShippingFeeCalculator {
    long calculate(long subtotal) {
        return 30_000L;
    }
}
```

Yêu cầu mới quy định đơn hàng có tổng tiền từ 500.000 đồng được miễn phí vận chuyển. Ta viết test mô tả chính xác điều kiện tại ngưỡng:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void waivesShippingAtFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        long fee = calculator.calculate(500_000L);

        assertEquals(0L, fee);
    }
}
```

Khi chạy test, kết quả mong đợi là `0`, nhưng mã hiện tại trả về `30_000`. JUnit báo assertion thất bại. Đây là Red có ý nghĩa: test chạy được, gọi đúng phương thức, dùng đầu vào đúng tại ngưỡng và chỉ ra kết quả chưa đáp ứng quy tắc miễn phí.

Thông báo thất bại minh họa có thể tương tự:

```text
expected: <0>
 but was: <30000>
```

Thông báo này cho ta biết sự khác biệt cần giải quyết. Ta chưa cần biết mã sẽ dùng `if`, một chiến lược tính phí hay cấu hình chính sách nào. Test chỉ xác nhận hợp đồng bên ngoài: tại ngưỡng, phí vận chuyển bằng 0.

Nếu test không biên dịch vì `ShippingFeeCalculator` hoặc `calculate` chưa tồn tại, hãy tạo khai báo tối thiểu để test có thể chạy. Lỗi biên dịch giúp phát hiện API còn thiếu, nhưng chưa chứng minh hành vi nghiệp vụ thất bại. Trong ví dụ này, lớp đã có sẵn nên ta nhận được bằng chứng trực tiếp từ assertion.

## 3. Phân biệt thất bại đúng mục tiêu và thất bại giả

Không phải mọi kết quả màu đỏ đều là Red hợp lệ. Hãy đọc nguyên nhân thất bại trước khi chuyển sang Green.

| Kết quả khi chạy test | Có phải Red đúng mục tiêu? | Cách xử lý |
|---|---|---|
| Assertion báo mong đợi `0`, thực tế `30000` | Có, nếu đầu vào và yêu cầu đúng | Ghi nhận hành vi thiếu rồi triển khai mã tối thiểu. |
| Test không biên dịch do sai import hoặc thiếu dependency | Chưa | Sửa cấu hình hoặc cú pháp rồi chạy lại. |
| JUnit báo không tìm thấy test hoặc không có test nào chạy | Không | Kiểm tra tên lớp, annotation, source set và lệnh chạy. |
| `NullPointerException` xảy ra trong phần Arrange | Chưa | Sửa dữ liệu chuẩn bị hoặc fixture để test đến được hành động cần kiểm tra. |
| Kết nối cơ sở dữ liệu thất bại khi test chỉ cần kiểm tra quy tắc đơn giản | Chưa | Cô lập phụ thuộc hoặc chọn tầng test phù hợp. |
| Test timeout vì dùng mạng hoặc chờ không xác định | Chưa | Kiểm soát phụ thuộc thời gian và làm test có kết quả lặp lại. |
| Assertion thất bại ở một hành vi cũ không liên quan | Không đủ bằng chứng cho hành vi mới | Xác định trạng thái nền và tìm nguyên nhân của test cũ. |

Điểm cần xác nhận là test đã đi đến đúng hành động và thất bại vì kết quả của hành động chưa đạt yêu cầu. Nếu có lỗi xảy ra trước assertion, ta chưa biết hành vi cần kiểm tra thực sự cho kết quả gì.

## 4. Quy trình xác nhận Red từng bước

Khi thêm một test mới, thực hiện theo trình tự sau:

1. **Chọn một hành vi nhỏ.** Mô tả điều kiện và kết quả mong đợi bằng ngôn ngữ nghiệp vụ. Tránh kiểm tra nhiều quy tắc mới trong cùng một test.
2. **Tạo dữ liệu kích hoạt đúng hành vi.** Chọn đầu vào đi vào nhánh cần kiểm tra, kể cả giá trị biên nếu quy tắc có ngưỡng.
3. **Gọi API công khai.** Thực hiện hành động như một caller thực tế. Không gọi private method chỉ để ép test thất bại.
4. **Viết assertion cụ thể.** Xác nhận kết quả quan sát được, trạng thái hoặc lỗi thuộc hợp đồng.
5. **Chạy đúng test mới.** Kiểm tra JUnit đã phát hiện và thực thi test, không chỉ trả về trạng thái build thành công.
6. **Đọc nguyên nhân thất bại.** Xác nhận test đỏ ở assertion dự kiến và dữ liệu đầu vào là dữ liệu đã định.
7. **Kiểm tra các test nền liên quan.** Đảm bảo lỗi mới không chỉ là hậu quả của môi trường hoặc một thay đổi chưa được kiểm soát.
8. **Ghi nhận Red rồi mới chuyển Green.** Khi đã hiểu rõ khoảng cách hành vi, viết lượng mã tối thiểu để test chuyển xanh.

```mermaid
flowchart TD
    A[Chọn hành vi và kết quả mong đợi] --> B[Chuẩn bị dữ liệu đúng điều kiện]
    B --> C[Viết test qua API công khai]
    C --> D[Chạy test mới]
    D --> E{Test có được thực thi?}
    E -->|Không| F[Sửa cấu hình, cú pháp hoặc cách phát hiện test]
    F --> D
    E -->|Có| G{Thất bại tại kỳ vọng hành vi?}
    G -->|Không, lỗi phụ| H[Sửa setup hoặc cô lập phụ thuộc]
    H --> D
    G -->|Không, test xanh| I[Kiểm tra yêu cầu và độ nhạy của test]
    I --> D
    G -->|Có| J[Red được xác nhận]
    J --> K[Chuyển sang Green]
```

Không cần lưu ảnh màn hình cho mọi lần chạy. Điều quan trọng là có thể đọc báo cáo test và giải thích rõ vì sao nó thất bại. Với thay đổi phức tạp, ghi lại tên test, đầu vào, kết quả mong đợi và thông báo assertion giúp review dễ dàng hơn.

## 5. Viết assertion có khả năng phát hiện hành vi thiếu

Assertion phải đủ cụ thể để phân biệt hành vi đúng và sai. Một test chỉ gọi phương thức mà không kiểm tra kết quả có thể xanh dù chức năng chưa làm gì.

Ví dụ, test sau không có assertion:

```java
@Test
void calculatesShippingFee() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    calculator.calculate(500_000L);
}
```

Test có thể xanh ngay cả khi phương thức luôn trả `30_000`, trả `0` hoặc không thực hiện quy tắc nào khác. JUnit chỉ biết test kết thúc mà không ném lỗi. Hãy thêm kỳ vọng có ý nghĩa:

```java
assertEquals(0L, calculator.calculate(500_000L));
```

Tương tự, tránh assertion quá rộng:

```java
assertTrue(calculator.calculate(500_000L) >= 0L);
```

Điều kiện này chấp nhận cả phí `30_000`, nên không phát hiện được lỗi miễn phí chưa được triển khai. Assertion nên so sánh với giá trị cụ thể hoặc biểu đạt quy tắc đủ chính xác.

Khi kiểm tra danh sách, hãy xác nhận đúng phần tử và thứ tự nếu thứ tự thuộc hợp đồng. Khi kiểm tra trạng thái, hãy xác nhận trạng thái cần có thay vì chỉ kiểm tra đối tượng khác null. Khi kiểm tra ngoại lệ, hãy xác nhận đúng loại ngoại lệ và chỉ kiểm tra thông điệp nếu nó là một phần của hợp đồng.

## 6. Chọn dữ liệu khiến test đi vào đúng nhánh

Test có thể thất bại vì đầu vào không kích hoạt quy tắc mà người viết định kiểm tra. Với quy tắc miễn phí vận chuyển từ 500.000 đồng, các giá trị đại diện nên gồm ngay dưới ngưỡng, đúng ngưỡng và ngay trên ngưỡng:

| Tổng tiền | Kỳ vọng | Mục đích |
|---:|---:|---|
| 499.999 | 30.000 | Xác nhận đơn hàng dưới ngưỡng vẫn chịu phí. |
| 500.000 | 0 | Xác nhận ngưỡng được tính là đủ điều kiện. |
| 500.001 | 0 | Xác nhận giá trị trên ngưỡng được miễn phí. |

Nếu test dùng `499_999L` nhưng lại kỳ vọng miễn phí, nó đang kiểm tra một quy tắc khác với yêu cầu “từ 500.000 trở lên”. Nếu test dùng một giá trị lớn nhưng không kiểm tra ranh giới, nó có thể bỏ sót lỗi dùng `>` thay cho `>=`.

Khi chưa chắc test có đi đúng nhánh, xem lại điều kiện đầu vào, fixture, cấu hình và trạng thái ban đầu. Có thể dùng parameterized test sau khi đã xác định các trường hợp thuộc cùng một quy tắc:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ParameterizedTest
@CsvSource({
    "499999, 30000",
    "500000, 0",
    "500001, 0"
})
void calculatesFeeAtAndAroundThreshold(long subtotal, long expectedFee) {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(expectedFee, calculator.calculate(subtotal));
}
```

Trong giai đoạn Red, có thể chỉ thêm một trường hợp trọng tâm trước. Sau khi hành vi đó được cài đặt và test xanh, bổ sung các giá trị biên tiếp theo để mở rộng độ bao phủ của quy tắc.

## 7. Xác nhận test ngoại lệ thất bại đúng cách

Với hành vi yêu cầu từ chối đầu vào, Red có thể là việc ngoại lệ mong đợi chưa được ném. Ví dụ, số lượng giữ hàng phải lớn hơn 0:

```java
@Test
void rejectsZeroReservationQuantity() {
    InventoryService service = new InventoryService(new InMemoryInventory());

    assertThrows(
        IllegalArgumentException.class,
        () -> service.reserve("SKU-01", 0)
    );
}
```

Nếu phương thức hiện tại chấp nhận số lượng 0 hoặc không ném ngoại lệ, JUnit báo rằng không có ngoại lệ được ném. Đây là Red có ý nghĩa nếu hợp đồng thực sự quy định số lượng 0 phải bị từ chối và phần chuẩn bị test đã thành công.

Đảm bảo lambda trong `assertThrows` chỉ chứa hành động cần kiểm tra. Nếu đặt cả bước tạo dữ liệu, gọi dịch vụ và assertion khác vào cùng lambda, một ngoại lệ phát sinh sớm từ bước chuẩn bị có thể khiến test xanh sai lý do. Ví dụ:

```java
// Tách phần chuẩn bị khỏi hành động được kỳ vọng ném lỗi.
InMemoryInventory inventory = new InMemoryInventory();
InventoryService service = new InventoryService(inventory);

assertThrows(
    IllegalArgumentException.class,
    () -> service.reserve("SKU-01", 0)
);
```

JUnit `assertThrows` chấp nhận cả ngoại lệ thuộc lớp con của kiểu mong đợi. Nếu hợp đồng yêu cầu chính xác một kiểu ngoại lệ, hãy cân nhắc `assertThrowsExactly` ở phiên bản JUnit hỗ trợ. Chọn mức kiểm tra phù hợp với cam kết của API, tránh ràng buộc kiểu ngoại lệ cụ thể khi người gọi chỉ cần biết nhóm lỗi.

## 8. Kiểm tra test được JUnit phát hiện và thực thi

Một lệnh build có thể thành công dù test mới chưa chạy. Nguyên nhân thường gặp là lớp test nằm sai source set, thiếu annotation `@Test`, tên lớp không phù hợp quy ước discovery hoặc bộ lọc trong lệnh chạy không khớp.

Với Gradle, có thể chạy riêng một lớp test:

```bash
./gradlew test --tests "com.example.ShippingFeeCalculatorTest"
```

Hoặc lọc theo tên test:

```bash
./gradlew test --tests "com.example.ShippingFeeCalculatorTest.waivesShippingAtFreeShippingThreshold"
```

Trên Windows, dùng `gradlew.bat` nếu chạy từ Command Prompt hoặc PowerShell. Nếu dự án dùng Maven, lệnh tương ứng thường là:

```bash
mvn -Dtest=ShippingFeeCalculatorTest#waivesShippingAtFreeShippingThreshold test
```

Sau khi chạy, kiểm tra báo cáo có tên test và số lượng test được thực thi. Nếu báo cáo ghi `0 tests`, đó không phải Red. Hãy sửa cách phát hiện test và chạy lại. Khi có test mới, chạy riêng để đọc lỗi nhanh; sau đó chạy nhóm test liên quan để xác nhận hành vi cũ vẫn ổn định.

## 9. Xử lý khi test mới xanh ngay

Nếu test vừa viết đã xanh trước khi thay đổi mã sản phẩm, đừng cố sửa test để tạo một thất bại giả. Có một số khả năng cần điều tra:

1. **Hành vi đã được hỗ trợ:** mã hiện tại có thể đã đáp ứng yêu cầu. Xem lại lịch sử hoặc cách triển khai trước khi quyết định có cần thay đổi gì không.
2. **Đầu vào không kích hoạt nhánh:** dữ liệu test có thể không đại diện cho trường hợp đang muốn kiểm tra.
3. **Assertion chưa đủ chặt:** test có thể chỉ xác nhận giá trị khác null hoặc điều kiện quá rộng.
4. **Test không gọi mã cần kiểm tra:** đối tượng giả, mock hoặc fixture có thể trả sẵn kết quả mong đợi.
5. **Test không được thực thi như dự định:** lệnh chạy hoặc bộ lọc có thể đang chạy một lớp test khác.
6. **Yêu cầu đã được hiểu sai:** kết quả hiện tại có thể đúng với quy tắc thực tế, còn test đang kỳ vọng sai.

Hãy kiểm tra từng khả năng bằng dữ liệu, báo cáo chạy và yêu cầu gốc. Nếu hành vi đã tồn tại, một test xanh vẫn có giá trị như tài liệu hồi quy; không cần tạo thay đổi sản phẩm chỉ để hoàn thành một chu trình Red.

## 10. Giữ các test nền ổn định

Một test mới có thể thất bại đúng assertion nhưng các test khác cũng đỏ do thay đổi chưa hoàn tất hoặc trạng thái dùng chung. Trước khi kết luận, hãy biết tình trạng nền của nhóm test liên quan.

Một số cách giữ bằng chứng Red đáng tin cậy:

- Dùng dữ liệu riêng cho mỗi test và khởi tạo lại fake hoặc fixture trong mỗi lần chạy.
- Không phụ thuộc thứ tự test hoặc dữ liệu còn lại từ test trước.
- Cố định thời gian bằng `Clock.fixed(...)` khi quy tắc liên quan đến ngày hoặc giờ.
- Mô phỏng phản hồi mạng, cơ sở dữ liệu và dịch vụ ngoài bằng test double trong unit test.
- Không dùng `Thread.sleep` để chờ một khoảng thời gian tùy ý; dùng cơ chế đồng bộ hoặc clock có thể điều khiển.
- Giữ assertion tập trung vào kết quả công khai và tránh kiểm tra chi tiết triển khai không thuộc hợp đồng.

Nếu test cũ vốn đã thất bại trên nhánh hiện tại, hãy ghi nhận trạng thái đó để không quy nhầm lỗi cho test mới. Nếu test mới làm hỏng một hành vi cũ, kiểm tra xem yêu cầu có mâu thuẫn hay thay đổi có chủ đích hay không trước khi tiếp tục.

## 11. Những sai lầm thường gặp ở bước Red

- **Chấp nhận bất kỳ lỗi nào là Red:** lỗi biên dịch, discovery hoặc môi trường không chứng minh hành vi còn thiếu.
- **Viết test quá lớn:** nhiều điều kiện cùng thất bại làm khó xác định khoảng cách hành vi cụ thể.
- **Dùng dữ liệu không đúng ranh giới:** test có thể không đi vào nhánh mà yêu cầu muốn bảo vệ.
- **Không có assertion:** test xanh dù chức năng chưa làm đúng điều gì.
- **Assertion quá rộng:** test chấp nhận cả kết quả sai nên không phát hiện lỗi.
- **Mock luôn kết quả mong đợi:** test chỉ xác nhận mock trả dữ liệu đã cấu hình, không kiểm tra thành phần thật.
- **Bỏ qua báo cáo test:** lệnh build thành công không có nghĩa test mới đã chạy.
- **Sửa mã sản phẩm trước khi xác nhận Red:** mất cơ hội chứng minh test có thể phát hiện hành vi đang thiếu.
- **Cố tình làm test thất bại bằng điều kiện không liên quan:** tạo tín hiệu đỏ nhưng không có giá trị bảo vệ yêu cầu.

## 12. Checklist xác nhận Red

Trước khi chuyển sang bước Green, hãy kiểm tra:

- [ ] Test mô tả một hành vi hoặc quy tắc cụ thể đã được xác định.
- [ ] Dữ liệu chuẩn bị kích hoạt đúng điều kiện cần kiểm tra.
- [ ] Test gọi API công khai và có assertion thể hiện kết quả mong đợi.
- [ ] Test được biên dịch, được JUnit phát hiện và thực thi.
- [ ] Test thất bại tại assertion hoặc kỳ vọng hành vi dự kiến.
- [ ] Thông báo lỗi cho thấy khoảng cách giữa kết quả thực tế và kết quả mong đợi.
- [ ] Không có lỗi setup, môi trường hoặc phụ thuộc xảy ra trước hành vi cần kiểm tra.
- [ ] Các test nền liên quan có trạng thái đã biết.
- [ ] Kết quả mong đợi dựa trên yêu cầu hoặc quyết định nghiệp vụ đã xác nhận.

Khi các điều kiện trên được đáp ứng, Red đã hoàn thành mục đích: chứng minh test có thể phát hiện hành vi đang thiếu. Từ đây, hãy viết lượng mã nhỏ nhất để đáp ứng kỳ vọng, chạy lại test cho đến khi xanh rồi mới cải thiện cấu trúc. Vòng phản hồi này giúp nhóm tin cậy hơn vào bộ test và thay đổi mã an toàn hơn qua từng bước TDD.
