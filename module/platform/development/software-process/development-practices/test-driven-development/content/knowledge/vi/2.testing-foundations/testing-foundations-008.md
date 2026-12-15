# Phân biệt lỗi trong chương trình, trong kiểm thử và trong môi trường

Trong Test-Driven Development (TDD), một kiểm thử thất bại là tín hiệu để điều tra. Nó chưa tự động chứng minh rằng mã sản phẩm có lỗi. Nguyên nhân có thể nằm trong chương trình đang được kiểm tra, trong chính bài kiểm thử hoặc trong môi trường chạy kiểm thử. Phân biệt đúng ba nhóm này giúp nhóm sửa đúng chỗ, giữ được ý nghĩa của bộ kiểm thử và duy trì phản hồi nhanh trong chu trình Red–Green–Refactor.

Điểm quan trọng là xác định **nguyên nhân gốc** của kết quả thất bại. Một thông báo `expected ... but was ...` có thể xuất phát từ logic sản phẩm sai, nhưng cũng có thể do giá trị kỳ vọng trong test sai hoặc do dữ liệu đầu vào được chuẩn bị không đúng. Một lỗi kết nối có thể là hạ tầng kiểm thử chưa sẵn sàng, nhưng nếu hành vi cần kiểm tra chính là khả năng xử lý mất kết nối thì đó lại là một tình huống của chương trình cần được xác nhận. Hãy luôn đối chiếu bằng chứng với hợp đồng hành vi mà kiểm thử đang bảo vệ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận biết dấu hiệu của lỗi trong mã sản phẩm, lỗi trong mã kiểm thử và lỗi môi trường.
- Đọc kết quả JUnit, thông báo assertion và stack trace để tìm nơi thất bại bắt đầu.
- Kiểm tra lại dữ liệu, kỳ vọng và test double trước khi kết luận chương trình sai.
- Phân biệt một lần chạy đỏ có ý nghĩa trong TDD với lỗi biên dịch, cấu hình hoặc khởi tạo kiểm thử.
- Điều tra kiểm thử chập chờn và xác nhận bản sửa bằng cách chạy lại đúng phạm vi cần thiết.

## 1. Ba nhóm nguyên nhân thường gặp

Một bộ kiểm thử kiểm tra hợp đồng giữa đầu vào, điều kiện và kết quả. Kết quả chạy phụ thuộc vào ba phần: mã sản phẩm thực hiện hành vi, mã kiểm thử thiết lập tình huống và xác nhận kết quả, cùng môi trường cung cấp công cụ và tài nguyên để chạy. Vì vậy, hãy phân loại theo nơi chứa nguyên nhân gốc:

| Nhóm | Nguyên nhân gốc | Ví dụ điển hình | Hướng điều tra |
|---|---|---|---|
| Lỗi chương trình (code under test) | Mã sản phẩm không thực hiện đúng hợp đồng | Dùng `>` thay vì `>=` ở ngưỡng miễn phí giao hàng | Đối chiếu yêu cầu, dữ liệu thực tế và nhánh xử lý trong mã sản phẩm |
| Lỗi kiểm thử (test defect) | Bài kiểm thử thiết lập sai tình huống hoặc xác nhận sai kết quả | Dùng phép so sánh không phù hợp với `BigDecimal`, dữ liệu dùng chung bị thay đổi | Kiểm tra arrange, expected value, assertion, fixture và test double |
| Lỗi môi trường (environment/setup) | Công cụ hoặc tài nguyên bên ngoài không đáp ứng điều kiện chạy | Cơ sở dữ liệu kiểm thử chưa khởi động, thiếu biến môi trường, sai phiên bản JDK | Kiểm tra cấu hình, phiên bản, dịch vụ và quyền truy cập |

Ba nhóm này có thể tương tác. Môi trường khác nhau có thể làm lộ một lỗi đồng bộ trong chương trình; test double không đúng hợp đồng có thể che giấu lỗi sản phẩm; một kiểm thử dựa vào múi giờ mặc định có thể sai trên máy khác. Đừng kết luận chỉ dựa vào tên loại exception hoặc việc lỗi chỉ xuất hiện trên CI. Hãy tìm bằng chứng cho thấy thành phần nào đã vi phạm điều kiện.

## 2. Nhận biết lỗi trong chương trình

Lỗi chương trình xảy ra khi kiểm thử được chuẩn bị đúng, kỳ vọng phản ánh đúng yêu cầu, môi trường đáp ứng điều kiện chạy, nhưng mã sản phẩm vẫn trả về kết quả sai hoặc tạo ra tác động sai.

Giả sử yêu cầu tính phí giao hàng quy định:

- Tổng tiền hàng dưới 500.000 đồng: phí là 30.000 đồng.
- Tổng tiền hàng từ 500.000 đồng trở lên: được miễn phí giao hàng.

Kiểm thử JUnit 5 cho giá trị đúng tại ngưỡng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void waivesFeeAtFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal actual = calculator.calculate(new BigDecimal("500000"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }
}
```

Giả sử mã sản phẩm đang dùng điều kiện:

```java
if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) > 0) {
    return BigDecimal.ZERO;
}
return STANDARD_FEE;
```

Kết quả tại đúng 500.000 đồng là 30.000 đồng. Khi yêu cầu đã xác định rõ điều kiện “từ ... trở lên”, kiểm thử trên có dữ liệu và kỳ vọng phù hợp; lỗi nằm trong toán tử so sánh của chương trình. Sửa mã thành `>=` rồi chạy lại kiểm thử để xác nhận.

Những dấu hiệu thường gặp khác của lỗi chương trình gồm:

- Kết quả sai ở một giá trị biên, dù các trường hợp thông thường đều đạt.
- Trạng thái đối tượng chuyển sai sau một thao tác hợp lệ.
- Một tác động bên ngoài bị bỏ qua hoặc gửi sai dữ liệu.
- Chương trình không xử lý đầu vào không hợp lệ theo hợp đồng.
- Một lỗi chỉ xuất hiện khi có nhiều yêu cầu đồng thời, khi chạy lâu hoặc khi phụ thuộc trả về một tình huống cụ thể.

Khi nghi ngờ lỗi chương trình, hãy lần theo dữ liệu từ đầu vào đến kết quả: giá trị nào được nhận, điều kiện nào được thực hiện, nhánh nào được chọn và kết quả nào được trả về. Dùng debugger hoặc log có mục tiêu nếu cần, nhưng giữ nguyên đầu vào gây lỗi để có thể tái hiện. Một bản sửa tốt làm cho hành vi đúng theo hợp đồng và được kiểm thử bảo vệ.

## 3. Nhận biết lỗi trong chính bài kiểm thử

Kiểm thử cũng là mã và có thể chứa lỗi. Nó có thể chuẩn bị dữ liệu sai, hiểu nhầm yêu cầu, dùng assertion không phù hợp, cấu hình mock sai hoặc phụ thuộc vào thứ tự chạy. Trong trường hợp này, chương trình có thể đang làm đúng nhưng kiểm thử vẫn thất bại.

### Kỳ vọng hoặc assertion không phù hợp

`BigDecimal.equals` so sánh cả giá trị và scale. Nếu hợp đồng chỉ quan tâm số tiền, `0`, `0.0` và `0.00` có cùng giá trị số nhưng không bằng nhau theo `equals`:

```java
BigDecimal expected = BigDecimal.ZERO;
BigDecimal actual = new BigDecimal("0.00");

// Assertion này thất bại vì scale khác nhau.
assertEquals(expected, actual);
```

Trong ví dụ này, nếu quy ước của hệ thống chỉ yêu cầu giá trị tiền bằng 0, assertion nên so sánh theo giá trị số:

```java
assertEquals(0, actual.compareTo(BigDecimal.ZERO));
```

Nếu hợp đồng quy định scale cụ thể, chẳng hạn mọi khoản tiền phải có đúng hai chữ số thập phân, thì scale là một phần của hành vi và kiểm thử ban đầu có thể đúng. Hãy xác định yêu cầu trước khi thay assertion; đừng tự động nới lỏng phép so sánh để làm kiểm thử xanh.

Các lỗi kiểm thử khác có thể xuất hiện khi:

- Giá trị kỳ vọng được tính sai hoặc được sao chép từ chính cách triển khai đang kiểm tra, khiến kiểm thử không có một chuẩn độc lập.
- Dữ liệu chuẩn bị không đáp ứng điều kiện của tình huống, ví dụ kiểm thử “đã đăng nhập” nhưng quên tạo phiên đăng nhập.
- Assertion kiểm tra nhầm đối tượng hoặc đọc trạng thái trước khi thao tác hoàn tất.
- Mock hoặc stub trả về dữ liệu không phù hợp với hợp đồng của phụ thuộc.
- Kiểm thử kiểm tra chi tiết nội bộ dễ thay đổi thay vì kết quả có ý nghĩa đối với bên gọi.
- Fixture dùng chung bị một kiểm thử thay đổi, làm kiểm thử khác phụ thuộc vào thứ tự chạy.

### Kiểm tra lại cấu trúc Arrange–Act–Assert

Khi một kiểm thử thất bại, đọc lần lượt ba phần:

1. **Arrange:** đối tượng, đầu vào, trạng thái ban đầu và test double có đúng với tình huống cần kiểm tra không?
2. **Act:** kiểm thử có gọi đúng thao tác và đúng đối tượng không? Có thao tác bất đồng bộ nào chưa hoàn tất không?
3. **Assert:** kết quả kỳ vọng có bắt nguồn từ yêu cầu không? Assertion có so sánh đúng loại dữ liệu và đúng thời điểm không?

Ví dụ, nếu kiểm thử một đơn hàng đã thanh toán nhưng fake repository chưa lưu bản cập nhật, trước hết cần xác minh dịch vụ đã được gọi với repository đúng và fake có mô phỏng hành vi lưu theo hợp đồng. Chỉ đổi assertion để chấp nhận trạng thái cũ sẽ che mất vấn đề trong chính kiểm thử hoặc trong chương trình.

## 4. Nhận biết lỗi môi trường

Lỗi môi trường xảy ra khi bài kiểm thử không thể chạy trong điều kiện cần thiết vì công cụ, cấu hình hoặc tài nguyên bên ngoài không sẵn sàng hay không tương thích. Thường gặp nhất là:

- JDK hoặc phiên bản runtime khác với yêu cầu của dự án.
- Phiên bản JUnit, plugin build hoặc thư viện không tương thích.
- Thiếu biến môi trường, file cấu hình, chứng thư hoặc quyền truy cập.
- Cơ sở dữ liệu, dịch vụ giả lập, container hoặc cổng mạng chưa sẵn sàng.
- Dữ liệu kiểm thử bên ngoài chưa được tạo hoặc đã ở trạng thái không mong đợi.
- Locale, múi giờ, đồng hồ hệ thống hoặc hệ điều hành khác với giả định của môi trường chạy.

Ví dụ, một bài kiểm thử tích hợp mở kết nối cơ sở dữ liệu trong `@BeforeEach`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import org.junit.jupiter.api.BeforeEach;

class OrderRepositoryIntegrationTest {
    private Connection connection;

    @BeforeEach
    void connectToTestDatabase() throws SQLException {
        String url = System.getenv("TEST_DB_URL");
        connection = DriverManager.getConnection(url);
    }
}
```

Nếu `TEST_DB_URL` chưa được cấu hình hoặc cơ sở dữ liệu kiểm thử chưa chạy, lỗi xảy ra trong bước chuẩn bị. Các assertion của bài kiểm thử chưa được thực hiện. Hãy kiểm tra cấu hình và dịch vụ theo hướng dẫn của dự án, rồi chạy lại. Kết quả này chưa chứng minh rằng logic lưu đơn hàng sai.

Tuy nhiên, không nên gắn nhãn “môi trường” cho mọi lỗi chỉ xuất hiện trên máy CI. Nếu mã sản phẩm dùng múi giờ mặc định của máy trong khi yêu cầu quy định thời điểm theo UTC, môi trường khác nhau đang phơi bày một lỗi thiết kế hoặc triển khai. Nếu một kiểm thử phụ thuộc vào thứ tự chạy vì chia sẻ trạng thái tĩnh, đó có thể là lỗi trong kiểm thử hoặc trong mã sản phẩm. Cần xác định điều kiện nào thuộc hợp đồng và điều kiện nào chỉ là yêu cầu vận hành của bộ kiểm thử.

## 5. Đọc kết quả chạy và stack trace

Khi JUnit hoặc công cụ build báo thất bại, đừng chỉ nhìn dòng tổng kết màu đỏ. Hãy xác định giai đoạn và vị trí đầu tiên có bằng chứng hữu ích:

| Dấu hiệu | Điều có thể suy ra | Việc cần kiểm tra tiếp |
|---|---|---|
| Lỗi biên dịch trước khi test chạy | Mã sản phẩm hoặc mã test không biên dịch, hoặc toolchain không tương thích | Đọc thông báo compiler, xác định file và dòng; kiểm tra phiên bản JDK nếu lỗi liên quan API/language level |
| Không tìm thấy test hoặc test không được discovery | Cấu hình runner, tên/annotation, dependency hoặc source set có vấn đề | Kiểm tra cấu hình JUnit, plugin và vị trí test source |
| Lỗi trong `@BeforeEach` hoặc `@BeforeAll` | Khởi tạo fixture hoặc tài nguyên thất bại trước thân test | Kiểm tra setup, biến môi trường, dữ liệu và dịch vụ phụ thuộc |
| `AssertionFailedError` tại dòng assert | Giá trị thực tế khác giá trị kỳ vọng | Xác minh yêu cầu, actual, expected và phép so sánh |
| Ngoại lệ phát sinh trong thân test hoặc mã sản phẩm | Một thao tác ném lỗi ngoài điều test dự kiến | Đọc loại ngoại lệ và frame đầu tiên thuộc mã dự án; kiểm tra xem ngoại lệ có được mong đợi không |
| Timeout hoặc chỉ thất bại khi chạy cả suite | Có thể có vấn đề đồng bộ, trạng thái dùng chung, tài nguyên hoặc thời gian chạy | Chạy riêng, chạy lặp lại và kiểm tra tác động giữa các test |

Tên trạng thái và cách trình bày có thể khác nhau giữa JUnit, Gradle, Maven và IDE. Một runner có thể nhóm assertion thất bại và ngoại lệ ngoài dự kiến theo cách hiển thị riêng. Vì vậy, hãy dùng stack trace và giai đoạn chạy để tìm nguyên nhân, thay vì chỉ dựa vào nhãn “failure” hoặc “error”.

Trong stack trace, tìm frame đầu tiên thuộc mã dự án và đọc các frame phía trên nó để hiểu đường gọi. Với lỗi assertion, dòng test thường chỉ ra nơi so sánh thất bại; hãy xem cả giá trị expected và actual. Với ngoại lệ, kiểm tra nó phát sinh từ setup, thân test hay mã sản phẩm. Frame đầu tiên không phải lúc nào cũng là nguyên nhân gốc, nhưng nó là điểm bắt đầu hữu ích để lần theo luồng thực thi.

## 6. Quy trình điều tra có hệ thống

Khi một kiểm thử thất bại, hãy thực hiện các bước sau theo thứ tự để tránh sửa nhầm thành phần:

### Bước 1: Ghi lại bằng chứng

Ghi tên kiểm thử, lệnh chạy, commit hoặc phiên bản mã, môi trường (JDK, hệ điều hành, profile build) và toàn bộ thông báo lỗi liên quan. Nếu lỗi xảy ra trên CI, lưu log của job và cấu hình chạy tương ứng. Đừng chỉ giữ ảnh chụp dòng tổng kết.

### Bước 2: Chạy riêng kiểm thử đang thất bại

Chạy đúng một test với cùng cấu hình cần thiết. Nếu test chạy riêng thành công nhưng thất bại khi chạy cả suite, hãy điều tra trạng thái dùng chung, thứ tự, dữ liệu, cổng mạng hoặc tài nguyên bị tranh chấp. Nếu nó vẫn thất bại, tiếp tục phân tích điều kiện ngay trong test đó.

### Bước 3: Xác định test đã đi đến đâu

- Nếu build chưa biên dịch hoặc runner chưa tìm thấy test, kiểm tra mã nguồn test, dependency và cấu hình toolchain.
- Nếu `@BeforeEach` hoặc `@BeforeAll` thất bại, kiểm tra fixture và tài nguyên bên ngoài.
- Nếu assertion được thực hiện, so sánh actual với expected và đối chiếu expected với yêu cầu.
- Nếu một ngoại lệ xảy ra, xác định nó có phải kết quả được mong đợi hay là lỗi ngoài dự kiến.

### Bước 4: Xác minh chính bài kiểm thử

Đọc lại yêu cầu hoặc tiêu chí chấp nhận. Kiểm tra đầu vào, trạng thái ban đầu, phép tính expected, matcher và test double. Khi có thể, tính kết quả mong đợi độc lập với mã sản phẩm. Một test không thể làm chuẩn nếu nó sao chép cùng thuật toán đang được kiểm tra để tự tính expected.

### Bước 5: Xác minh môi trường

So sánh phiên bản JDK và dependency với cấu hình dự án. Kiểm tra biến môi trường, quyền truy cập, dịch vụ, cổng, file và dữ liệu cần thiết. Với lỗi chập chờn, ghi lại thời điểm, tần suất và điều kiện chạy. Không thay đổi cấu hình máy một cách tùy tiện trước khi ghi nhận trạng thái ban đầu.

### Bước 6: Sửa nguyên nhân gốc và chạy lại

Nếu test và môi trường đều hợp lệ, sửa mã sản phẩm. Nếu test sai, sửa phần setup hoặc assertion dựa trên hợp đồng. Nếu môi trường thiếu điều kiện, khôi phục đúng cấu hình kiểm thử. Sau đó chạy lại test đơn lẻ, các test liên quan và cuối cùng là bộ kiểm thử phù hợp của dự án.

Quy trình có thể biểu diễn ngắn gọn như sau:

```text
Test thất bại
    |
    v
Test có được biên dịch, discovery và khởi tạo không?
    | Không                         | Có
    v                               v
Kiểm tra mã test, runner,       Test đã thực hiện assertion
toolchain và môi trường         hoặc thao tác cần kiểm tra?
                                    |
                                    v
                         Xác minh expected và dữ liệu test
                                    |
                         +----------+----------+
                         |                     |
                    Test sai?              Test đúng?
                         |                     |
                         v                     v
                    Sửa test          Kiểm tra mã sản phẩm
                                              hoặc phụ thuộc
```

## 7. Xử lý kiểm thử chập chờn

Kiểm thử chập chờn (flaky test) là kiểm thử có cùng mã và đầu vào nhưng kết quả thay đổi giữa các lần chạy. Đây là mô tả triệu chứng, chưa phải một nhóm nguyên nhân riêng. Nguyên nhân gốc vẫn có thể thuộc chương trình, kiểm thử hoặc môi trường:

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Chỉ thất bại khi chạy cả suite | Test chia sẻ dữ liệu, trạng thái tĩnh hoặc thứ tự thực thi | Chạy riêng, đổi thứ tự, kiểm tra fixture và cleanup |
| Thỉnh thoảng timeout | Race condition, chờ không đúng, tải máy hoặc dịch vụ chậm | Kiểm tra đồng bộ, điều kiện chờ và log thời gian |
| Khác kết quả giữa các múi giờ | Mã hoặc test dựa vào timezone mặc định | Dùng thời gian cố định và timezone được chỉ định rõ |
| Khác kết quả theo dữ liệu bên ngoài | Test phụ thuộc API, mạng hoặc dữ liệu không ổn định | Dùng dữ liệu kiểm thử kiểm soát được; dành kiểm thử tích hợp riêng cho phụ thuộc thật |
| Lỗi khi chạy song song | Tên tài nguyên dùng chung, cổng hoặc file xung đột | Cô lập tài nguyên theo test và kiểm tra quyền chạy song song |

Không nên thêm thời gian chờ dài hoặc chạy lại nhiều lần chỉ để che một lỗi không ổn định. Nếu test cần chờ một sự kiện bất đồng bộ, hãy chờ theo điều kiện có giới hạn thời gian thay vì giả định một khoảng ngủ cố định. Nếu cần dữ liệu thời gian, truyền `Clock` hoặc một nguồn thời gian có thể điều khiển. Nếu dùng cơ sở dữ liệu, tạo dữ liệu riêng và dọn dẹp có kiểm soát.

Khi test thất bại ngẫu nhiên, hãy chạy lặp lại với cùng đầu vào và lưu lại điều kiện mỗi lần chạy. Nếu có thể tái hiện chỉ bằng cách chạy test sau một test khác, kiểm tra rò rỉ trạng thái. Nếu lỗi biến mất khi chạy riêng, điều đó là manh mối về tương tác giữa các test, không phải lý do để bỏ qua lỗi.

## 8. Giữ vòng Red–Green–Refactor có ý nghĩa

Trong TDD, bước Red có mục tiêu chứng minh rằng một hành vi chưa được triển khai hoặc đang sai. Một lần chạy đỏ chỉ có ý nghĩa khi:

- Mã kiểm thử biên dịch và runner thực sự thực thi đúng test.
- Fixture và môi trường cần thiết đã sẵn sàng.
- Test thất bại vì kết quả quan sát được không đáp ứng hành vi đang mô tả.
- Kỳ vọng được suy ra từ yêu cầu, ví dụ hoặc tiêu chí chấp nhận.

Nếu test đỏ vì thiếu dependency, sai cấu hình JDK hoặc lỗi trong `@BeforeEach`, đó chưa phải bằng chứng rằng hành vi nghiệp vụ đang thiếu. Hãy khắc phục điều kiện chạy trước khi tiếp tục vòng TDD. Nếu test đỏ vì assertion sai, hãy sửa test dựa trên yêu cầu trước khi dùng nó để dẫn dắt triển khai.

Ở bước Green, triển khai phần mã tối thiểu để test đạt. Ở bước Refactor, cải thiện cấu trúc và chạy lại bộ kiểm thử để bảo vệ hành vi. Nếu một lần tái cấu trúc làm test thất bại, điều tra theo cùng quy trình: test có còn đúng không, môi trường có thay đổi không, hay mã vừa sửa đã làm đổi hành vi? Không xóa hoặc nới lỏng kiểm thử chỉ vì nó gây trở ngại cho việc tái cấu trúc.

Một bản sửa được xác nhận khi kiểm thử thất bại trước đó đạt vì nguyên nhân gốc đã được xử lý, các kiểm thử liên quan tiếp tục đạt và kết quả có thể tái hiện trong môi trường dự án. Nếu chưa xác định được nguyên nhân, ghi lại điều chưa rõ và bằng chứng đã thu thập; đừng đánh dấu vấn đề là đã giải quyết chỉ vì một lần chạy tình cờ thành công.

## 9. Checklist khi một kiểm thử thất bại

Trước khi sửa, hãy tự kiểm tra:

- [ ] Tôi đã lưu tên test, lệnh chạy, log và thông tin môi trường chưa?
- [ ] Test có biên dịch, được discovery và chạy đến phần cần kiểm tra không?
- [ ] Setup và dữ liệu đầu vào có đúng với tình huống không?
- [ ] Expected có được xác nhận từ yêu cầu và tính độc lập với mã sản phẩm không?
- [ ] Assertion có so sánh đúng giá trị, kiểu dữ liệu và trạng thái không?
- [ ] Stub, fake hoặc mock có mô phỏng đúng hợp đồng phụ thuộc không?
- [ ] JDK, dependency, biến môi trường và dịch vụ kiểm thử có sẵn sàng không?
- [ ] Test có thất bại riêng lẻ, hay chỉ khi chạy cùng các test khác hoặc chạy song song?
- [ ] Tôi đã sửa nguyên nhân gốc và chạy lại test liên quan chưa?

Thói quen phân loại bằng chứng trước khi sửa giúp nhóm tránh hai sai lầm phổ biến: thay đổi mã sản phẩm để chiều theo một kiểm thử sai, hoặc thay đổi kiểm thử để che một lỗi sản phẩm thật. Khi biết rõ thất bại thuộc chương trình, bài kiểm thử hay môi trường, phản hồi từ JUnit trở nên đáng tin cậy hơn và chu trình Red–Green–Refactor có thể dẫn dắt thay đổi mã an toàn.
