# Quan hệ giữa TDD, kiểm thử tự động và phòng ngừa lỗi hồi quy

Test-Driven Development (TDD), kiểm thử tự động và kiểm thử hồi quy là ba khái niệm có liên hệ chặt chẽ, nhưng chúng trả lời những câu hỏi khác nhau trong quá trình phát triển phần mềm:

- **Kiểm thử tự động** trả lời câu hỏi: làm thế nào để kiểm tra hành vi của chương trình một cách lặp lại, nhanh và nhất quán?
- **TDD** trả lời câu hỏi: khi nào viết kiểm thử và dùng kết quả kiểm thử để dẫn dắt việc thiết kế, triển khai mã ra sao?
- **Kiểm thử hồi quy** trả lời câu hỏi: sau khi thay đổi phần mềm, làm thế nào phát hiện những hành vi đã đúng trước đây nhưng nay bị hỏng?

Kiểm thử tự động cung cấp phương tiện thực thi và xác nhận kết quả. TDD tổ chức việc sử dụng phương tiện đó thành chu trình phát triển Red–Green–Refactor. Khi được duy trì và chạy thường xuyên, các kiểm thử đã viết trở thành một phần của lưới bảo vệ hồi quy. TDD vì vậy hỗ trợ phòng ngừa lỗi hồi quy, nhưng không tự động bảo đảm phần mềm không còn lỗi: lưới bảo vệ chỉ phát hiện được những hành vi mà kiểm thử mô tả và xác nhận đủ tốt.

## 1. Phân biệt ba khái niệm

### Kiểm thử tự động là cách thực thi kiểm tra

Một kiểm thử tự động là đoạn mã có thể chạy để thiết lập điều kiện, gọi phần mềm và so sánh kết quả thực tế với kết quả mong đợi. Thay vì để người kiểm thử lặp lại từng thao tác bằng tay, công cụ chạy các bước đó và báo kết quả nhất quán.

Ví dụ, một kiểm thử có thể xác nhận rằng hàm tính giảm giá nhận đầu vào `1000` và tỷ lệ `10` thì trả về `900`. Khi quy tắc thay đổi hoặc mã được sửa, cùng kiểm thử đó có thể chạy lại trong vài giây.

Kiểm thử tự động có thể được viết trước, trong hoặc sau khi triển khai mã. Chỉ riêng việc có kiểm thử tự động chưa có nghĩa nhóm đang thực hành TDD.

### TDD là phương pháp phát triển dựa trên kiểm thử

Trong TDD, lập trình viên viết một kiểm thử thể hiện hành vi mong muốn trước khi viết phần mã sản phẩm đáp ứng hành vi đó. Chu trình cơ bản gồm ba bước:

1. **Red:** viết một kiểm thử mới và chạy nó. Kiểm thử phải thất bại vì hành vi chưa được triển khai hoặc chưa đúng.
2. **Green:** viết lượng mã sản phẩm tối thiểu để kiểm thử chuyển sang thành công.
3. **Refactor:** cải thiện cấu trúc và cách diễn đạt của mã khi toàn bộ kiểm thử vẫn xanh.

Chu trình này diễn ra với những thay đổi nhỏ. Mỗi kiểm thử mới làm rõ thêm một quy tắc; mỗi lần chạy kiểm thử cung cấp phản hồi về việc triển khai có đáp ứng quy tắc đó hay không.

### Kiểm thử hồi quy là mục tiêu bảo vệ hành vi đã có

Lỗi hồi quy xuất hiện khi một thay đổi làm hỏng chức năng từng hoạt động đúng. Chẳng hạn, nhóm tối ưu cách tính giá đơn hàng và vô tình khiến đơn hàng có mức giảm giá bằng 0 bị tính sai.

Kiểm thử hồi quy là những kiểm thử được chạy lại sau thay đổi để phát hiện loại lỗi này. Chúng có thể là kiểm thử đơn vị, tích hợp, giao diện hoặc một kịch bản kiểm thử tự động khác. Một kiểm thử được viết bằng TDD thường tiếp tục có giá trị hồi quy sau khi chức năng hoàn thành.

| Khái niệm | Vai trò chính | Thời điểm sử dụng |
|---|---|---|
| Kiểm thử tự động | Thực thi và xác nhận hành vi bằng chương trình | Trong phát triển, kiểm tra mã và quy trình tích hợp liên tục |
| TDD | Dùng kiểm thử để dẫn dắt từng bước phát triển | Trước và trong khi triển khai một hành vi |
| Kiểm thử hồi quy | Phát hiện hành vi cũ bị hỏng sau thay đổi | Sau sửa lỗi, tái cấu trúc, nâng cấp hoặc bổ sung chức năng |

## 2. TDD tạo ra lưới bảo vệ hồi quy như thế nào?

Mối liên hệ hình thành qua việc tích lũy kiểm thử có ý nghĩa:

1. Một yêu cầu được chuyển thành ví dụ cụ thể về đầu vào và kết quả mong đợi.
2. Lập trình viên viết kiểm thử cho ví dụ đó trước khi triển khai.
3. Sau khi mã chuyển sang trạng thái Green, kiểm thử được giữ lại trong bộ kiểm thử của dự án.
4. Khi mã liên quan thay đổi, bộ kiểm thử chạy lại và cảnh báo nếu kết quả khác với hành vi đã xác nhận.

Theo cách này, kiểm thử không chỉ giúp hoàn thành chức năng hiện tại mà còn lưu lại một phần hiểu biết của nhóm về hệ thống. Người phát triển sau này có thể thay đổi cách cài đặt mà vẫn nhận được phản hồi nếu vô tình phá vỡ hành vi đã được kiểm thử.

Ví dụ, nếu quy tắc giảm giá quy định tỷ lệ 0% không làm thay đổi giá, kiểm thử cho trường hợp này sẽ ghi lại quy tắc. Vài tháng sau, khi một lập trình viên thay thế thuật toán tính giá, kiểm thử tiếp tục xác nhận rằng giá trị đầu vào với tỷ lệ 0% vẫn được xử lý đúng.

Điều này có tác dụng rõ nhất khi kiểm thử tập trung vào **hành vi quan sát được**. Nếu kiểm thử chỉ xác nhận một phương thức nội bộ đã được gọi hoặc sao chép chính xác cấu trúc hiện tại của mã, nó có thể thất bại sau một lần tái cấu trúc dù chức năng vẫn đúng. Ngược lại, một kiểm thử có khẳng định rõ ràng về kết quả nghiệp vụ thường bảo vệ được hành vi qua nhiều cách triển khai khác nhau.

## 3. Ví dụ TDD với JUnit 5

Giả sử hệ thống cần một `DiscountCalculator` để tính số điểm còn lại sau khi áp dụng tỷ lệ giảm giá. Quy tắc trong ví dụ là:

- Số điểm đầu vào phải không âm.
- Tỷ lệ giảm giá nằm trong khoảng từ 0 đến 100.
- Kết quả bằng số điểm ban đầu trừ phần giảm giá.

Ví dụ dùng số nguyên để tập trung vào chu trình TDD; hệ thống tính tiền thực tế cần quy định rõ đơn vị lưu trữ và cách làm tròn.

### Red: viết kiểm thử trước

Tạo kiểm thử JUnit 5 cho hành vi cơ bản:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void appliesPercentageDiscount() {
        assertEquals(900, calculator.apply(1000, 10));
    }
}
```

Nếu lớp `DiscountCalculator` chưa tồn tại, dự án chưa biên dịch được. Có thể tạo một lớp khung với kết quả tạm thời để quan sát kiểm thử thất bại ở mức hành vi:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        return amount;
    }
}
```

Khi chạy kiểm thử, kết quả thực tế là `1000` trong khi kết quả mong đợi là `900`. Đây là trạng thái Red: kiểm thử đã chỉ ra khoảng cách giữa hành vi hiện tại và yêu cầu.

### Green: viết mã tối thiểu để kiểm thử thành công

Sửa phần triển khai để tính phần giảm giá và từ chối dữ liệu ngoài quy tắc:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid discount input");
        }

        return amount - amount * percent / 100;
    }
}
```

Chạy lại kiểm thử. Khi kết quả là `900`, kiểm thử chuyển sang Green. Ở bước này, mục tiêu là đáp ứng yêu cầu đã được kiểm thử với giải pháp đơn giản, dễ hiểu.

### Bổ sung kiểm thử biên

Một kiểm thử cơ bản chưa xác nhận hết quy tắc. Hãy bổ sung các trường hợp ở ranh giới và trường hợp không hợp lệ:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountCalculatorBoundaryTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 10, 0",
        "1000, 0, 1000",
        "1000, 100, 0"
    })
    void handlesBoundaryValues(int amount, int percent, int expected) {
        assertEquals(expected, calculator.apply(amount, percent));
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(IllegalArgumentException.class,
            () -> calculator.apply(-1, 10));
    }

    @Test
    void rejectsPercentageAboveOneHundred() {
        assertThrows(IllegalArgumentException.class,
            () -> calculator.apply(1000, 101));
    }
}
```

`@ParameterizedTest` và `@CsvSource` giúp chạy cùng một quy tắc kiểm tra với nhiều bộ dữ liệu. `assertThrows` xác nhận chương trình phản hồi đúng với đầu vào không hợp lệ. Khi các kiểm thử mới được thêm vào, chúng cũng trở thành những kiểm tra hồi quy cho các quy tắc biên.

### Refactor: cải thiện cấu trúc khi kiểm thử vẫn xanh

Khi có đủ kiểm thử, lập trình viên có thể đổi tên biến cho rõ nghĩa, tách bước xác thực thành phương thức riêng hoặc loại bỏ lặp mã. Sau mỗi thay đổi, chạy lại toàn bộ kiểm thử liên quan. Nếu kết quả vẫn xanh, nhóm có bằng chứng rằng cấu trúc đã thay đổi nhưng những hành vi được kiểm thử vẫn được giữ nguyên.

Không cần tạo một lớp hoặc phương thức mới chỉ để hoàn thành bước Refactor. Chỉ refactor khi có lợi ích rõ ràng như giảm lặp, làm rõ trách nhiệm hoặc đơn giản hóa luồng xử lý. Không thay đổi hành vi nghiệp vụ trong bước này.

## 4. Kiểm thử trường hợp biên giúp giảm khoảng trống hồi quy

Lỗi thường xuất hiện ở những đầu vào ít gặp hoặc ở ranh giới giữa hai quy tắc. Vì vậy, ngoài trường hợp thành công phổ biến, cần xác định những nhóm dữ liệu có thể làm thay đổi hành vi:

- **Giá trị nhỏ nhất và lớn nhất:** 0, 1, giới hạn cho phép, ngay dưới và ngay trên giới hạn.
- **Dữ liệu rỗng hoặc thiếu:** chuỗi rỗng, danh sách rỗng, giá trị `null` nếu API cho phép nhận.
- **Dữ liệu không hợp lệ:** số âm, định dạng sai, tỷ lệ vượt giới hạn hoặc trạng thái không được phép.
- **Trường hợp đặc biệt của miền nghiệp vụ:** làm tròn, trùng lặp, thứ tự phần tử, múi giờ, ngày chuyển tháng hoặc năm nhuận.
- **Lỗi phụ thuộc và trạng thái:** dịch vụ bên ngoài từ chối, hết thời gian chờ, mất kết nối hoặc thao tác được gọi lặp lại.

Không nên thêm dữ liệu một cách tùy tiện. Mỗi trường hợp nên đại diện cho một quy tắc hoặc một rủi ro có thể giải thích được. Với một hàm nhận tỷ lệ phần trăm, chẳng hạn, các giá trị 0 và 100 kiểm tra hai đầu mút hợp lệ; -1 và 101 kiểm tra ngay bên ngoài miền hợp lệ.

## 5. Xử lý phụ thuộc bằng test double

Một thành phần thường gọi đến cơ sở dữ liệu, dịch vụ thanh toán, đồng hồ hệ thống hoặc API bên ngoài. Nếu kiểm thử đơn vị luôn kết nối đến các hệ thống thật, bộ kiểm thử có thể chậm, khó chạy lặp lại và dễ thất bại do mạng hoặc dữ liệu môi trường.

**Test double** là đối tượng thay thế phụ thuộc thật trong môi trường kiểm thử. Một số dạng thường gặp:

- **Stub:** trả về dữ liệu đã định trước để kiểm tra cách thành phần phản ứng với một kết quả cụ thể.
- **Fake:** có triển khai đơn giản nhưng hoạt động được, ví dụ kho dữ liệu lưu trong bộ nhớ thay cho cơ sở dữ liệu thật.
- **Mock:** cho phép xác nhận một tương tác có xảy ra hay không, chẳng hạn cổng thanh toán chỉ được gọi khi đơn hàng hợp lệ.

Ví dụ, dịch vụ thanh toán có thể phụ thuộc vào một giao diện:

```java
interface PaymentGateway {
    boolean charge(String orderId, int amount);
}

class CheckoutService {
    private final PaymentGateway paymentGateway;

    CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    boolean checkout(String orderId, int amount) {
        if (amount <= 0) {
            return false;
        }
        return paymentGateway.charge(orderId, amount);
    }
}
```

Trong kiểm thử, có thể truyền một stub đơn giản để mô phỏng thanh toán thành công:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

PaymentGateway approvedGateway = (orderId, amount) -> true;
CheckoutService service = new CheckoutService(approvedGateway);

assertTrue(service.checkout("ORDER-1", 500));
```

Việc truyền phụ thuộc từ bên ngoài vào giúp kiểm thử thay thế dịch vụ thật bằng test double. Kiểm thử đơn vị vì thế có thể tập trung vào quyết định của `CheckoutService` mà không cần gửi yêu cầu thanh toán thật. Một kiểm thử tích hợp riêng vẫn cần xác nhận bộ chuyển đổi hoặc cấu hình kết nối với cổng thanh toán hoạt động đúng.

Test double cần được dùng có chủ đích. Nếu mock mọi lời gọi nội bộ, kiểm thử có thể gắn chặt với cách viết mã và dễ hỏng khi refactor. Ưu tiên xác nhận kết quả hoặc tác động có ý nghĩa với người dùng; chỉ xác nhận tương tác khi tương tác đó là một phần quan trọng của hợp đồng, ví dụ không được thu tiền khi đơn hàng không hợp lệ.

## 6. Kết hợp các mức kiểm thử để bảo vệ hệ thống

Một bộ kiểm thử hồi quy đáng tin cậy thường gồm nhiều mức, vì mỗi mức phát hiện một nhóm vấn đề khác nhau:

- **Kiểm thử đơn vị:** chạy nhanh, tập trung vào một hàm hoặc một thành phần. TDD thường bắt đầu ở mức này vì phản hồi nhanh và giúp làm rõ quy tắc nhỏ.
- **Kiểm thử tích hợp:** xác nhận nhiều thành phần phối hợp đúng, chẳng hạn dịch vụ với cơ sở dữ liệu hoặc bộ chuyển đổi với API. Chúng phát hiện lỗi cấu hình, ánh xạ dữ liệu và hợp đồng tích hợp mà stub đơn vị không thể xác nhận.
- **Kiểm thử đầu cuối:** xác nhận một luồng nghiệp vụ hoàn chỉnh qua các lớp của ứng dụng. Chúng có giá trị với các hành trình quan trọng nhưng thường chậm và tốn công bảo trì hơn.

Không phải mọi hành vi đều cần kiểm thử ở tất cả các mức. Hãy chọn mức thấp nhất có thể xác nhận đáng tin cậy quy tắc đang quan tâm, rồi bổ sung kiểm thử tích hợp hoặc đầu cuối cho rủi ro nằm ở ranh giới giữa các thành phần.

Trong quy trình tích hợp liên tục (CI), hệ thống có thể tự chạy bộ kiểm thử khi tạo pull request hoặc đẩy commit. Một luồng thường gặp là chạy kiểm thử đơn vị trước, tiếp đến kiểm thử tích hợp, rồi chạy nhóm kiểm thử đầu cuối phù hợp. Khi có kiểm thử thất bại, nhóm cần xem kết quả, xác định thay đổi gây lỗi và sửa trước khi hợp nhất mã.

## 7. Dùng TDD để xử lý lỗi hồi quy đã được phát hiện

Khi người dùng hoặc hệ thống giám sát báo lỗi, có thể áp dụng chu trình tương tự TDD:

1. Tái hiện lỗi bằng một ví dụ nhỏ, có đầu vào và kết quả mong đợi rõ ràng.
2. Viết kiểm thử tự động thể hiện lỗi đó.
3. Chạy kiểm thử và xác nhận nó thất bại trên phiên bản đang có lỗi.
4. Sửa mã để kiểm thử chuyển sang thành công.
5. Chạy lại bộ kiểm thử liên quan để tìm tác động ngoài dự kiến.
6. Giữ kiểm thử mới trong kho mã để lỗi tương tự được phát hiện nếu tái xuất hiện.

Bước xác nhận kiểm thử thất bại trước khi sửa rất quan trọng: nó cho thấy kiểm thử thực sự tái hiện vấn đề, thay vì chỉ chạy thành công mà không kiểm tra đúng nguyên nhân. Sau khi sửa, kiểm thử đó trở thành một kiểm thử hồi quy lâu dài.

## 8. Những giới hạn cần quản lý

TDD và kiểm thử tự động nâng cao khả năng phát hiện lỗi, nhưng hiệu quả phụ thuộc vào chất lượng kiểm thử và cách nhóm vận hành chúng:

- **Thiếu kiểm thử cho hành vi quan trọng:** bộ kiểm thử xanh không chứng minh mọi yêu cầu đều đúng. Hãy rà soát quy tắc nghiệp vụ, trường hợp biên và luồng lỗi.
- **Khẳng định quá yếu:** kiểm thử chỉ kiểm tra kết quả không rỗng có thể bỏ sót giá trị sai. Hãy xác nhận chính xác điều người dùng hoặc thành phần phụ thuộc cần nhận được.
- **Kiểm thử phụ thuộc môi trường:** dữ liệu dùng chung, thời gian thực, mạng và thứ tự chạy có thể tạo ra lỗi chập chờn. Cô lập dữ liệu và kiểm soát phụ thuộc để kết quả ổn định.
- **Mock quá mức:** kiểm thử có thể kiểm tra cấu trúc nội bộ thay vì hành vi. Giữ mock ở ranh giới phụ thuộc và ưu tiên kiểm thử qua giao diện công khai.
- **Bộ kiểm thử quá chậm:** nếu phản hồi mất quá lâu, lập trình viên có xu hướng chạy ít hơn. Giữ kiểm thử đơn vị nhanh và chọn lọc các kiểm thử tích hợp, đầu cuối cần chạy ở từng giai đoạn.
- **Coi độ bao phủ là chất lượng:** tỷ lệ dòng mã được thực thi không cho biết các khẳng định có đúng hoặc đủ mạnh hay không. Dùng độ bao phủ như tín hiệu để tìm vùng chưa được kiểm tra, không phải bằng chứng duy nhất về chất lượng.

## 9. Quy trình thực hành đề xuất

Với mỗi thay đổi, nhóm có thể áp dụng trình tự sau:

1. Làm rõ hành vi cần có bằng ví dụ thành công, biên và lỗi.
2. Chọn mức kiểm thử phù hợp; bắt đầu với kiểm thử đơn vị khi quy tắc có thể cô lập.
3. Viết kiểm thử JUnit mô tả hành vi và chạy để quan sát trạng thái Red.
4. Viết mã tối thiểu để đạt Green, sau đó refactor khi có lý do rõ ràng.
5. Dùng test double để cô lập phụ thuộc bên ngoài trong kiểm thử đơn vị; bổ sung kiểm thử tích hợp cho ranh giới thật.
6. Chạy lại kiểm thử liên quan và bộ kiểm thử hồi quy trong CI.
7. Khi phát hiện lỗi, giữ lại một kiểm thử tái hiện lỗi trước khi sửa để bảo vệ hành vi về sau.

Khi nhóm duy trì quy trình này, kiểm thử tự động trở thành phản hồi thường xuyên, TDD giúp tạo ra kiểm thử ngay trong lúc phát triển, còn bộ kiểm thử hồi quy tích lũy bằng chứng rằng các hành vi đã xác nhận vẫn hoạt động sau những lần thay đổi. Sự kết hợp đó giúp lập trình viên refactor và mở rộng phần mềm với mức độ tự tin cao hơn, đồng thời rút ngắn thời gian tìm nguyên nhân khi một thay đổi gây lỗi.
