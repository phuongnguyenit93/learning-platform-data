# Chu trình Đỏ–Xanh–Tái cấu trúc và vai trò của danh sách kiểm thử

Trong chương **Tổng quan** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, Test-Driven Development (TDD) được thực hành theo chu trình Red–Green–Refactor: mô tả hành vi bằng một kiểm thử thất bại, viết lượng mã vừa đủ để kiểm thử thành công, rồi cải thiện thiết kế. Phạm vi học tập còn bao gồm JUnit, test double, kiểm thử trường hợp biên và cách xử lý phụ thuộc để nhận phản hồi nhanh, giúp thay đổi mã an toàn. Bài học này giải thích nhịp lặp đó và cách dùng danh sách kiểm thử để dẫn dắt công việc.

## TDD bắt đầu từ hành vi có thể quan sát

Trong TDD, một kiểm thử mô tả điều người dùng hoặc thành phần gọi mong đợi từ hệ thống. Kiểm thử nên thể hiện đầu vào, hành động và kết quả có ý nghĩa; nó không nên phụ thuộc vào chi tiết cài đặt như tên biến cục bộ hay cách một phương thức được chia thành các hàm riêng.

Viết kiểm thử trước buộc nhóm phát triển làm rõ yêu cầu bằng ví dụ cụ thể. Nếu chưa diễn đạt được kết quả mong đợi cho một đầu vào, có thể yêu cầu vẫn còn mơ hồ. Khi kiểm thử chạy nhanh và ổn định, mỗi thay đổi nhỏ đều có phản hồi rõ ràng.

TDD thường được mô tả bằng ba bước nối tiếp:

1. **Red (Đỏ):** viết một kiểm thử cho hành vi kế tiếp và chạy nó. Kiểm thử phải thất bại vì hành vi chưa được cài đặt hoặc kết quả chưa đúng.
2. **Green (Xanh):** sửa mã bằng cách đơn giản nhất để kiểm thử mới và toàn bộ kiểm thử hiện có đều thành công.
3. **Refactor (Tái cấu trúc):** khi các kiểm thử đang xanh, cải thiện cấu trúc mã mà không thay đổi hành vi quan sát được; sau đó chạy lại kiểm thử.

Sau bước tái cấu trúc, chu trình quay lại Đỏ với ví dụ tiếp theo. Mỗi vòng nên nhỏ đến mức người phát triển hiểu rõ kiểm thử nào đang thúc đẩy thay đổi và vì sao mã mới làm nó thành công.

## Thực hiện một vòng Red–Green–Refactor

Giả sử một cửa hàng có quy tắc tính phí giao hàng:

- Đơn hàng có giá trị dưới 500.000 đồng chịu phí giao hàng tiêu chuẩn 30.000 đồng.
- Đơn hàng từ 500.000 đồng trở lên được miễn phí giao hàng tiêu chuẩn.
- Giao hàng nhanh cộng thêm 20.000 đồng, kể cả khi đơn hàng được miễn phí tiêu chuẩn.
- Giá trị đơn hàng âm là dữ liệu không hợp lệ và phải bị từ chối.

Ta có thể dùng JUnit 5 để phát triển từng hành vi.

### 1. Red: mô tả ví dụ đầu tiên

Bắt đầu với trường hợp đơn hàng thấp hơn ngưỡng miễn phí:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(30_000, calculator.calculate(499_999, false));
    }
}
~~~

Để mã có thể biên dịch trong ví dụ, giả sử lớp ban đầu có phương thức trả về **0**:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        return 0;
    }
}
~~~

Chạy kiểm thử sẽ nhận được kết quả thất bại vì giá trị thực tế là **0**, trong khi kết quả mong đợi là **30.000**. Đây là trạng thái Đỏ có ích: kiểm thử đã chạy, và thất bại đúng tại hành vi đang cần bổ sung.

Nếu kiểm thử thất bại vì thiếu import, lỗi cú pháp hoặc môi trường JUnit chưa được cấu hình, đó chưa phải bằng chứng rằng yêu cầu nghiệp vụ đã được kiểm tra. Trước khi tiếp tục, hãy sửa lỗi chạy kiểm thử và xác nhận nguyên nhân thất bại.

### 2. Green: viết mã vừa đủ

Thay phần thân phương thức bằng cách đơn giản nhất để đáp ứng ví dụ hiện tại:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        return 30_000;
    }
}
~~~

Chạy lại kiểm thử. Kết quả chuyển sang Xanh vì hành vi đang được kiểm tra đã đúng. Ở thời điểm này, mã chưa xử lý ngưỡng miễn phí hoặc giao hàng nhanh. Điều đó chấp nhận được: ta chỉ đang giải quyết một ví dụ đã chọn.

### 3. Red rồi Green cho trường hợp biên

Thêm kiểm thử cho đúng ngưỡng 500.000 đồng:

~~~java
@Test
void waivesStandardFeeAtThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(0, calculator.calculate(500_000, false));
}
~~~

Với phần cài đặt đang trả về cố định **30_000**, kiểm thử mới thất bại. Sửa mã để phản ánh quy tắc ngưỡng:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        return subtotal >= 500_000 ? 0 : 30_000;
    }
}
~~~

Chạy toàn bộ kiểm thử. Cả trường hợp dưới ngưỡng lẫn tại ngưỡng phải cùng xanh. Dấu bằng trong điều kiện rất quan trọng: **>=** thể hiện đơn hàng đúng 500.000 đồng đã đủ điều kiện miễn phí.

### 4. Red rồi Green cho giao hàng nhanh

Tiếp theo, mô tả phụ phí giao hàng nhanh:

~~~java
@Test
void addsExpressSurchargeToStandardFee() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(50_000, calculator.calculate(100_000, true));
}
~~~

Kiểm thử này thất bại khi mã chỉ tính phí tiêu chuẩn. Bổ sung phụ phí:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        int baseFee = subtotal >= 500_000 ? 0 : 30_000;
        return baseFee + (express ? 20_000 : 0);
    }
}
~~~

Một ví dụ bổ sung xác nhận giao hàng nhanh vẫn thu phụ phí khi phí tiêu chuẩn được miễn:

~~~java
@Test
void keepsExpressSurchargeWhenStandardShippingIsFree() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(20_000, calculator.calculate(500_000, true));
}
~~~

Ví dụ này giúp tránh một cách hiểu sai thường gặp: miễn phí tiêu chuẩn không đồng nghĩa với miễn mọi loại phụ phí.

### 5. Red rồi Green cho dữ liệu không hợp lệ

Quy tắc cuối cùng yêu cầu từ chối giá trị đơn hàng âm:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertThrows(
        IllegalArgumentException.class,
        () -> calculator.calculate(-1, false)
    );
}
~~~

Kiểm thử sẽ thất bại nếu phương thức vẫn trả về một khoản phí. Thêm kiểm tra đầu vào trước khi tính toán:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        int baseFee = subtotal >= 500_000 ? 0 : 30_000;
        return baseFee + (express ? 20_000 : 0);
    }
}
~~~

## Danh sách kiểm thử định hướng chu trình như thế nào?

Danh sách kiểm thử (test list) là nơi ghi lại các hành vi và tình huống cần kiểm tra. Nó biến yêu cầu rộng thành những ví dụ nhỏ có thể thực hiện lần lượt. Danh sách này được cập nhật trong quá trình tìm hiểu yêu cầu; nó không phải kế hoạch bất biến được viết một lần ở đầu dự án.

Với ví dụ tính phí giao hàng, danh sách ban đầu có thể như sau:

| Hành vi cần kiểm tra | Đầu vào tiêu biểu | Kết quả mong đợi |
|---|---:|---:|
| Đơn hàng bằng 0 | 0, giao thường | 30.000 đồng |
| Đơn hàng dưới ngưỡng | 499.999, giao thường | 30.000 đồng |
| Đơn hàng đúng ngưỡng | 500.000, giao thường | 0 đồng |
| Giao nhanh dưới ngưỡng | 100.000, giao nhanh | 50.000 đồng |
| Giao nhanh tại ngưỡng | 500.000, giao nhanh | 20.000 đồng |
| Giá trị đơn hàng âm | -1, giao thường | Ném IllegalArgumentException |

Danh sách này hỗ trợ TDD theo một số cách:

- **Ghi nhớ phạm vi hành vi:** các quy tắc đã biết được lưu lại để không bị bỏ sót khi tập trung vào một thay đổi nhỏ.
- **Chọn bước tiếp theo:** người phát triển lấy một ví dụ có giá trị, thường bắt đầu bằng luồng cơ bản rồi mở rộng đến ranh giới, dữ liệu không hợp lệ và nhánh nghiệp vụ khác.
- **Theo dõi tiến độ:** có thể đánh dấu mục đang làm, đã có kiểm thử và đã được xác nhận. Một mục chỉ nên được xem là hoàn tất khi kiểm thử thực sự chạy và xác nhận đúng kết quả.
- **Phản ánh điều vừa học được:** nếu trao đổi với người dùng làm xuất hiện quy tắc mới, hãy thêm ví dụ tương ứng vào danh sách thay vì dựa vào trí nhớ.
- **Hỗ trợ quyết định phạm vi:** danh sách cho thấy hành vi nào đã có kiểm thử và câu hỏi nào còn chưa rõ. Nó giúp nhóm thảo luận rủi ro mà không đồng nhất số lượng kiểm thử với chất lượng.

Danh sách kiểm thử không cần liệt kê mọi tổ hợp đầu vào có thể có. Hãy chọn các ví dụ có khả năng phân biệt những cách cài đặt đúng và sai. Trong ví dụ trên, hai giá trị 499.999 và 500.000 kiểm tra hai phía của ranh giới; trường hợp giao nhanh tại ngưỡng kiểm tra sự kết hợp của hai quy tắc. Khi có nhiều giá trị cùng tuân theo một quy tắc, JUnit hỗ trợ **@ParameterizedTest** để giảm lặp:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StandardShippingFeeTest {
    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0"
    })
    void calculatesStandardFeeAtBoundaries(int subtotal, int expectedFee) {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(expectedFee, calculator.calculate(subtotal, false));
    }
}
~~~

Kiểm thử tham số phù hợp khi nhiều ví dụ xác minh cùng một quy tắc. Nếu mỗi ví dụ có ý nghĩa nghiệp vụ khác nhau hoặc cần thông điệp giải thích riêng, các phương thức kiểm thử riêng có thể dễ đọc hơn.

## Refactor khi bộ kiểm thử đang xanh

Khi các ví dụ đã thành công, hãy xem lại cấu trúc mã. Trong ví dụ này, các con số và điều kiện có thể được đặt tên để người đọc hiểu ý nghĩa nghiệp vụ:

~~~java
final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int STANDARD_FEE = 30_000;
    private static final int EXPRESS_SURCHARGE = 20_000;

    int calculate(int subtotal, boolean express) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        int baseFee = subtotal >= FREE_SHIPPING_THRESHOLD ? 0 : STANDARD_FEE;
        return baseFee + (express ? EXPRESS_SURCHARGE : 0);
    }
}
~~~

Việc đặt tên hằng số làm rõ ý nghĩa của các con số và giúp thay đổi chính sách dễ hơn. Hành vi vẫn phải giữ nguyên: chạy lại toàn bộ kiểm thử sau khi tái cấu trúc để xác nhận điều đó.

Một số thay đổi thường phù hợp với bước này:

- Đặt tên biến, phương thức và hằng số theo khái niệm nghiệp vụ.
- Tách một đoạn xử lý có trách nhiệm rõ ràng thành phương thức riêng.
- Loại bỏ mã lặp hoặc nhánh điều kiện không cần thiết.
- Đơn giản hóa cấu trúc để việc thêm quy tắc tiếp theo ít rủi ro hơn.

Nếu một kiểm thử đang Đỏ, trước hết hãy đưa hành vi trở lại trạng thái đúng. Tái cấu trúc khi bộ kiểm thử chưa xanh khiến ta khó biết lỗi đến từ hành vi mới hay từ thay đổi cấu trúc.

## Khi mã cần làm việc với phụ thuộc bên ngoài

Một lớp có thể phụ thuộc vào cơ sở dữ liệu, dịch vụ HTTP, đồng hồ hệ thống hoặc hệ thống thanh toán. Những phụ thuộc này làm kiểm thử chậm hoặc không ổn định nếu mỗi lần chạy đều cần truy cập hệ thống thật.

Có thể đưa phụ thuộc qua constructor hoặc một giao diện để kiểm thử chủ động cung cấp test double. Ví dụ, một dịch vụ cần tra phí theo khu vực có thể nhận một giao diện **RateProvider**; trong kiểm thử đơn vị, một stub trả về mức phí cố định để kết quả có thể dự đoán. Một fake có thể cung cấp triển khai nhẹ trong bộ nhớ. Mock có thể xác nhận một tương tác quan trọng khi chính tương tác đó là một phần của hợp đồng.

Chọn test double theo mục đích:

- **Stub:** trả về dữ liệu đã định trước để kiểm tra kết quả của mã đang xét.
- **Fake:** triển khai đơn giản nhưng có hoạt động thực, chẳng hạn kho dữ liệu trong bộ nhớ.
- **Mock:** ghi nhận hoặc xác minh lời gọi khi cần bảo đảm một tương tác cụ thể.

Không nên mock mọi đối tượng theo thói quen. Nếu kiểm thử chỉ xác minh chuỗi lời gọi nội bộ mà không xác nhận hành vi có ý nghĩa, nó dễ vỡ khi cấu trúc mã thay đổi. Hãy giữ kiểm thử đơn vị nhanh và xác định; dùng kiểm thử tích hợp phù hợp để xác nhận phần kết nối với cơ sở dữ liệu, HTTP hoặc hệ thống thật.

## Thói quen giúp vòng lặp có phản hồi đáng tin cậy

- Viết một kiểm thử nhỏ cho một hành vi trước khi sửa mã.
- Chạy kiểm thử và đọc nguyên nhân thất bại; bảo đảm nó thất bại vì kết quả chưa đúng.
- Chỉ thêm lượng mã cần thiết để làm kiểm thử xanh.
- Chạy cả bộ kiểm thử liên quan sau mỗi thay đổi.
- Chỉ tái cấu trúc khi bộ kiểm thử đang xanh, rồi chạy lại để xác nhận hành vi.
- Ưu tiên kiểm thử độc lập, dễ đọc, có dữ liệu rõ ràng và không phụ thuộc thứ tự chạy.
- Bổ sung trường hợp biên khi danh sách kiểm thử hoặc quá trình tìm hiểu yêu cầu phát hiện rủi ro mới.

Một số dấu hiệu cho thấy TDD đang bị thực hiện hình thức là kiểm thử được viết nhưng không chạy trước khi sửa mã, kiểm thử luôn xanh ngay từ đầu mà không chứng minh được hành vi còn thiếu, hoặc mã được thêm quá nhiều trước khi có phản hồi. Cũng cần xem lại khi kiểm thử phụ thuộc vào thời gian, mạng hay trạng thái dùng chung khiến kết quả lúc thành công lúc thất bại.

TDD không bảo đảm mọi lỗi đều được phát hiện và cũng không đồng nghĩa với việc phải kiểm thử mọi tổ hợp đầu vào. Giá trị của nó đến từ phản hồi ngắn, có thể lặp lại: mỗi ví dụ làm rõ một quy tắc, mỗi thay đổi được kiểm tra ngay, và mỗi lần tái cấu trúc đều có bộ kiểm thử bảo vệ hành vi đã xác nhận. Danh sách kiểm thử giữ cho các ví dụ tiếp theo luôn hiện diện trong tầm nhìn, giúp nhóm tiến từng bước có chủ đích.
