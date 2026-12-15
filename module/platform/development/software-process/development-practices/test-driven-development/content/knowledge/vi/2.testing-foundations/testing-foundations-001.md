# Hành vi quan sát được và đơn vị hành vi cần kiểm thử

Trong **Test-Driven Development (TDD)**, một bài kiểm thử mô tả điều người dùng hoặc thành phần gọi có thể quan sát được khi hệ thống nhận một đầu vào hay thực hiện một thao tác. Ta viết ví dụ kiểm thử trước, quan sát nó thất bại, triển khai phần mã tối thiểu để kiểm thử thành công, rồi cải thiện thiết kế bằng cách giữ nguyên các hành vi đã được xác nhận. Cách làm này thuộc phạm vi thực hành phát triển phần mềm theo TDD: dùng phản hồi nhanh từ kiểm thử, JUnit, test double và các trường hợp biên để thay đổi mã an toàn.

Bước đầu tiên là xác định đúng **hành vi cần bảo vệ**. Nếu kiểm thử nhắm vào chi tiết cài đặt thay vì kết quả có ý nghĩa, nó có thể thất bại sau một lần tái cấu trúc dù phần mềm vẫn làm đúng việc. Ngược lại, một kiểm thử mô tả rõ hợp đồng hành vi sẽ giúp phát hiện khi thay đổi làm sai quy tắc mà hệ thống phải tuân theo.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt hành vi quan sát được với chi tiết cài đặt bên trong.
- Chuyển một yêu cầu nghiệp vụ thành các ví dụ có đầu vào và kết quả mong đợi.
- Chọn đơn vị hành vi phù hợp để kiểm thử, thay vì mặc định mỗi phương thức hoặc mỗi lớp là một đơn vị.
- Xác định các trường hợp thường, trường hợp biên và điều kiện lỗi cần có trong bộ kiểm thử.
- Dùng JUnit và test double để kiểm tra hành vi của thành phần có phụ thuộc bên ngoài.

## 1. Hành vi quan sát được là gì?

Hành vi quan sát được là kết quả có ý nghĩa mà một bên sử dụng thành phần có thể nhận biết qua ranh giới của thành phần đó. Ranh giới có thể là lời gọi một phương thức công khai, một API, một thông điệp gửi đi hoặc một thao tác của người dùng. Tùy hợp đồng của hệ thống, bằng chứng về hành vi có thể là:

| Dạng kết quả | Điều kiểm thử có thể quan sát | Ví dụ |
|---|---|---|
| Giá trị trả về | Giá trị hoặc cấu trúc dữ liệu được trả cho bên gọi | Phí giao hàng là 30.000 đồng |
| Trạng thái | Trạng thái có thể đọc được sau thao tác | Đơn hàng chuyển từ `PENDING` sang `PAID` |
| Tác động hoặc cộng tác | Tác động bên ngoài có ý nghĩa theo hợp đồng | Hệ thống gửi yêu cầu thanh toán với đúng số tiền |
| Kết quả lỗi | Loại lỗi hoặc phản hồi lỗi được quy định | Từ chối tổng tiền âm bằng ngoại lệ hợp lệ |

Không phải mọi lời gọi nội bộ đều là hành vi quan sát được. Tên biến, phương thức `private`, thứ tự gọi các hàm trợ giúp, cấu trúc vòng lặp hay việc dùng `HashMap` thay cho `TreeMap` thường là chi tiết cài đặt. Nếu thay đổi những chi tiết đó mà bên sử dụng vẫn nhận cùng kết quả theo hợp đồng, các kiểm thử hành vi không nên phải thay đổi.

Một tương tác nội bộ chỉ đáng kiểm tra khi nó tạo ra tác động có ý nghĩa bên ngoài. Chẳng hạn, gửi yêu cầu thu tiền đến cổng thanh toán là một phần của hợp đồng checkout; gọi một phương thức trợ giúp tên `calculateSubtotal()` thường không phải. Sự khác biệt này giúp tránh các kiểm thử chỉ xác nhận rằng một phương thức nội bộ đã được gọi.

## 2. Chuyển yêu cầu thành ví dụ kiểm thử

Yêu cầu nghiệp vụ thường được diễn đạt bằng ngôn ngữ tự nhiên: “Đơn hàng đạt ngưỡng thì được miễn phí giao hàng”. Để kiểm thử được, hãy làm rõ điều kiện và kết quả:

1. Xác định dữ liệu đầu vào có ảnh hưởng đến quy tắc.
2. Xác định kết quả mà bên gọi có quyền kỳ vọng.
3. Làm rõ toán tử ở ranh giới, chẳng hạn “lớn hơn” hay “lớn hơn hoặc bằng”.
4. Xác định dữ liệu không hợp lệ và cách hệ thống phản hồi.
5. Chọn ví dụ đủ phân biệt cách triển khai đúng với những cách triển khai sai có khả năng xảy ra.

Xét quy tắc tính phí giao hàng sau:

- Tổng tiền hàng dưới 500.000 đồng: phí giao hàng là 30.000 đồng.
- Tổng tiền hàng từ 500.000 đồng trở lên: phí giao hàng bằng 0 đồng.
- Tổng tiền hàng âm: thao tác bị từ chối bằng `IllegalArgumentException`.

Các ví dụ quan trọng có thể được lập thành bảng:

| Tổng tiền hàng | Kết quả mong đợi | Lý do cần kiểm thử |
|---:|---:|---|
| 499.999 đồng | 30.000 đồng | Xác nhận trường hợp ngay dưới ngưỡng |
| 500.000 đồng | 0 đồng | Xác nhận chính xác tại ngưỡng |
| 500.001 đồng | 0 đồng | Xác nhận trường hợp ngay trên ngưỡng |
| -1 đồng | Báo lỗi đầu vào | Xác nhận quy tắc từ chối dữ liệu không hợp lệ |

Ba giá trị quanh ngưỡng giúp phát hiện lỗi thường gặp như dùng `>` thay cho `>=`. Chỉ kiểm tra một đơn hàng có tổng tiền rất lớn có thể bỏ sót lỗi tại đúng 500.000 đồng. Đây là lý do các trường hợp biên thường đem lại nhiều giá trị hơn việc tạo thật nhiều ví dụ ngẫu nhiên.

## 3. Đơn vị hành vi cần kiểm thử

Đơn vị hành vi là một quy tắc, kết quả hoặc chuyển trạng thái có ý nghĩa mà ta muốn xác nhận độc lập bằng ví dụ. Đơn vị này **không nhất thiết trùng với một phương thức hoặc một lớp**:

- Một phương thức có thể thực hiện nhiều quy tắc khác nhau, ví dụ áp dụng mã giảm giá, tính thuế và tính phí vận chuyển. Mỗi quy tắc có thể cần ví dụ riêng.
- Một quy tắc có thể đi qua nhiều lớp. Ví dụ “thanh toán thành công thì đơn hàng được đánh dấu đã thanh toán” có thể liên quan đến dịch vụ checkout, cổng thanh toán và kho lưu đơn hàng.
- Một lớp có thể chứa nhiều hành vi độc lập, nhưng cũng có thể chỉ phối hợp các thành phần khác để hoàn thành một hành vi lớn hơn.

Hãy chọn đơn vị sao cho một kiểm thử có thể trả lời một câu hỏi cụ thể: “Với điều kiện này, hệ thống phải làm gì?”. Nếu kiểm thử thất bại, tên kiểm thử và phần xác nhận nên giúp người đọc hiểu quy tắc nào đang bị vi phạm.

### Chọn phạm vi kiểm thử theo ranh giới

| Phạm vi | Đơn vị hành vi phù hợp | Cách kiểm tra thường dùng |
|---|---|---|
| Hàm hoặc đối tượng thuần | Một phép tính hoặc quy tắc không cần dịch vụ bên ngoài | Gọi trực tiếp và xác nhận giá trị trả về |
| Đối tượng có trạng thái | Một thao tác làm thay đổi trạng thái theo điều kiện | Tạo trạng thái ban đầu, thực hiện thao tác, đọc trạng thái sau đó |
| Dịch vụ phối hợp | Một kết quả nghiệp vụ đi qua một hoặc nhiều phụ thuộc | Dùng fake hoặc stub cho phụ thuộc và xác nhận kết quả/tác động có ý nghĩa |
| Tích hợp | Hợp đồng giữa các thành phần hoặc với hệ thống bên ngoài | Kiểm tra qua ranh giới thật, chẳng hạn API, cơ sở dữ liệu hoặc bộ chuyển đổi |

Với quy tắc tính phí giao hàng ở trên, `ShippingFeeCalculator` có thể được kiểm thử trực tiếp vì phép tính không cần mạng, cơ sở dữ liệu hay đồng hồ hệ thống. Nếu kiểm thử quy trình checkout, ta có thể cần một cổng thanh toán giả và một kho đơn hàng chạy trong bộ nhớ để kiểm tra kết quả phối hợp.

Đặt kiểm thử ở phạm vi nhỏ nhất vẫn xác nhận được hành vi cần quan tâm. Kiểm thử đơn vị thường chạy nhanh và chỉ ra lỗi gần nơi phát sinh. Kiểm thử tích hợp xác nhận những hợp đồng mà test double không thể chứng minh, ví dụ câu lệnh truy vấn có tương thích với cơ sở dữ liệu thật hay không. Một bộ kiểm thử cân bằng thường có nhiều kiểm thử nhanh cho quy tắc và một số kiểm thử tích hợp cho các ranh giới quan trọng.

## 4. Dùng TDD để đặc tả một đơn vị hành vi

Ví dụ dưới đây dùng Java và JUnit 5. Ta bắt đầu với hành vi “tính phí tiêu chuẩn khi tổng tiền hàng thấp hơn ngưỡng miễn phí”.

### Red — viết ví dụ thất bại trước

Tạo kiểm thử mô tả kết quả mong đợi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal actual = calculator.calculate(new BigDecimal("499999"));

        assertEquals(0, actual.compareTo(new BigDecimal("30000")));
    }
}
```

Nếu lớp chưa tồn tại, trước hết cần tạo khung lớp và phương thức để mã kiểm thử biên dịch được. Có thể tạm trả về `BigDecimal.ZERO`:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    public BigDecimal calculate(BigDecimal subtotal) {
        return BigDecimal.ZERO;
    }
}
```

Chạy kiểm thử bằng JUnit. Kiểm thử phải thất bại vì kết quả thực tế là 0 đồng trong khi ví dụ yêu cầu 30.000 đồng. Một kiểm thử đỏ có ý nghĩa khi nó chạy được và thất bại vì hành vi chưa được triển khai; lỗi biên dịch do viết sai tên lớp hoặc thiếu import không thay thế cho phản hồi đó.

### Green — viết phần mã tối thiểu

Triển khai quy tắc để ví dụ vừa viết thành công:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    private static final BigDecimal FREE_SHIPPING_THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_FEE =
            new BigDecimal("30000");

    public BigDecimal calculate(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
            return BigDecimal.ZERO;
        }

        return STANDARD_FEE;
    }
}
```

Ở đây `compareTo` được dùng để so sánh giá trị `BigDecimal`, vì `equals` còn xét cả scale. Ví dụ `new BigDecimal("0.0").equals(new BigDecimal("0"))` là `false`, dù hai giá trị có cùng số lượng. Việc kiểm tra kết quả bằng `compareTo` giúp kiểm thử tập trung vào số tiền.

Tiếp theo, thêm ví dụ tại ngưỡng, phía trên ngưỡng và với tổng tiền âm:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorBoundaryTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    void waivesFeeAtFreeShippingThreshold() {
        BigDecimal actual = calculator.calculate(new BigDecimal("500000"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }

    @Test
    void waivesFeeAboveFreeShippingThreshold() {
        BigDecimal actual = calculator.calculate(new BigDecimal("500001"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(new BigDecimal("-1")));
    }
}
```

Các kiểm thử này xác nhận ba phần của hợp đồng: ngưỡng được áp dụng đúng, giá trị trên ngưỡng được miễn phí và đầu vào âm bị từ chối. Nếu đổi điều kiện `>=` thành `>`, kiểm thử tại đúng 500.000 đồng sẽ thất bại. Nếu bỏ kiểm tra số âm, kiểm thử lỗi sẽ thất bại.

### Refactor — cải thiện thiết kế khi hành vi đã được bảo vệ

Khi toàn bộ kiểm thử đang xanh, có thể cải thiện mã mà không thay đổi kết quả theo hợp đồng. Ví dụ:

- Đặt tên hằng số để giải thích ý nghĩa của các ngưỡng và mức phí.
- Tách phần xác thực đầu vào nếu quy tắc này được dùng ở nhiều nơi.
- Đưa ngưỡng và mức phí thành cấu hình nếu chúng thay đổi theo khu vực hoặc chính sách.
- Loại bỏ nhánh hoặc biến trung gian không cần thiết.

Sau mỗi thay đổi, chạy lại kiểm thử liên quan và bộ kiểm thử phù hợp của dự án. Nếu một lần tái cấu trúc làm kiểm thử hành vi thất bại, hãy kiểm tra xem hành vi đã vô tình đổi hay chính kiểm thử đang phụ thuộc vào chi tiết cài đặt. Chỉ sửa kiểm thử khi hợp đồng hành vi thực sự thay đổi hoặc ví dụ ban đầu mô tả sai yêu cầu.

## 5. Kiểm thử trạng thái và tác động của phụ thuộc

Không phải hành vi nào cũng được thể hiện bằng giá trị trả về. Với đối tượng có trạng thái, hãy xác nhận trạng thái quan sát được sau thao tác. Ví dụ, khi một đơn hàng được thanh toán thành công, trạng thái đọc từ kho đơn hàng phải là `PAID`; khi thanh toán bị từ chối, đơn hàng vẫn phải ở trạng thái chưa thanh toán theo quy tắc nghiệp vụ.

Khi hành vi phụ thuộc vào dịch vụ bên ngoài, hãy xác định rõ ranh giới cộng tác. Một test double thay thế phụ thuộc trong kiểm thử để tạo điều kiện có thể kiểm soát. Các dạng thường gặp gồm:

| Test double | Vai trò | Khi nên dùng |
|---|---|---|
| Stub | Trả về dữ liệu đã định trước | Khi cần mô phỏng cổng thanh toán chấp nhận hoặc từ chối giao dịch |
| Fake | Cung cấp triển khai đơn giản nhưng hoạt động được | Khi cần kho đơn hàng trong bộ nhớ để đọc lại trạng thái sau thao tác |
| Mock | Ghi nhận và xác nhận tương tác được kỳ vọng | Khi việc gửi một yêu cầu bên ngoài là một phần quan trọng của hợp đồng |

Ví dụ, kiểm thử checkout có thể cấu hình stub của `PaymentGateway` trả về kết quả thành công, sau đó dùng fake `OrderRepository` để xác nhận đơn hàng chuyển sang `PAID`. Khi gateway từ chối, kiểm thử xác nhận đơn hàng không bị đánh dấu đã thanh toán. Nếu cần xác nhận yêu cầu thu tiền được gửi với đúng mã đơn hàng và số tiền, một mock có thể kiểm tra đúng tương tác đó.

Chỉ xác nhận tương tác khi nó có ý nghĩa đối với bên ngoài. Kiểm tra rằng một hàm trợ giúp được gọi đúng một lần thường làm kiểm thử phụ thuộc vào cách tổ chức mã. Kiểm tra rằng cổng thanh toán nhận đúng số tiền là hữu ích vì gửi sai số tiền có thể gây hậu quả nghiệp vụ. Dùng quá nhiều mock cũng khiến kiểm thử phải thay đổi mỗi khi cấu trúc lớp thay đổi, dù hành vi không đổi.

Các phụ thuộc như thời gian hiện tại, số ngẫu nhiên, mạng và hệ thống tệp cũng có thể làm kiểm thử khó lặp lại. Khi chúng ảnh hưởng đến hành vi, hãy đưa chúng qua một ranh giới có thể thay thế. Ví dụ, truyền `Clock` vào dịch vụ để kiểm thử thời hạn hết hạn với một thời điểm cố định, thay vì phụ thuộc vào đồng hồ thật của máy chạy kiểm thử.

## 6. Chọn trường hợp thường, biên và lỗi

Với mỗi đơn vị hành vi, hãy nghĩ theo các nhóm sau:

- **Trường hợp thường:** dữ liệu hợp lệ, phổ biến và đi qua quy tắc chính.
- **Trường hợp biên:** giá trị ngay dưới, tại và ngay trên ngưỡng; danh sách rỗng hoặc chỉ có một phần tử; giới hạn tối đa hoặc tối thiểu.
- **Trường hợp không hợp lệ:** thiếu dữ liệu bắt buộc, giá trị ngoài miền cho phép hoặc trạng thái không thể thực hiện thao tác.
- **Trường hợp phụ thuộc thất bại:** timeout, từ chối, mất kết nối hoặc phản hồi không hợp lệ, nếu thành phần có trách nhiệm xử lý các tình huống đó.

Không cần tạo kiểm thử cho mọi tổ hợp đầu vào. Hãy phân nhóm các đầu vào có cùng quy tắc xử lý, sau đó chọn ví dụ đại diện và tập trung vào nơi có rủi ro sai sót cao. Với một ngưỡng số, ba điểm sát ngưỡng thường có giá trị rõ rệt. Với một quy trình nhiều trạng thái, kiểm thử các chuyển trạng thái hợp lệ và những chuyển trạng thái phải bị từ chối.

## 7. Viết kiểm thử dễ hiểu và bền vững

Một kiểm thử tốt giúp người đọc hiểu bối cảnh, hành động và kết quả mong đợi. Cấu trúc Arrange–Act–Assert là cách đơn giản để làm rõ ba phần này:

1. **Arrange:** chuẩn bị đối tượng, dữ liệu và test double cần thiết.
2. **Act:** thực hiện một thao tác đại diện cho hành vi đang kiểm tra.
3. **Assert:** xác nhận kết quả quan sát được.

Tên kiểm thử nên mô tả điều kiện và kết quả, chẳng hạn `waivesFeeAtFreeShippingThreshold`. Tránh tên chung như `testCalculate` hoặc `testCase2`, vì chúng không cho biết quy tắc nào bị vi phạm khi kiểm thử thất bại.

Một số dấu hiệu cho thấy kiểm thử cần được xem lại:

- Kiểm thử đọc hoặc sửa trực tiếp trường `private` chỉ để xác nhận trạng thái nội bộ.
- Kiểm thử xác nhận quá nhiều lời gọi trợ giúp hoặc thứ tự gọi không thuộc hợp đồng.
- Một kiểm thử kiểm tra nhiều quy tắc không liên quan, khiến thông báo lỗi khó định vị.
- Kiểm thử phụ thuộc mạng, thời gian thật hoặc dữ liệu dùng chung nên kết quả lúc đạt lúc không.
- Kiểm thử chỉ xác nhận rằng mã đã chạy mà không kiểm tra kết quả có ý nghĩa.

Không cần ép mọi kiểm thử chỉ có một câu lệnh assertion. Một hành vi có thể cần vài xác nhận liên quan để mô tả đầy đủ kết quả, nhưng mỗi kiểm thử nên có một mục đích rõ ràng và một lý do thất bại dễ hiểu.

## 8. Quy trình thực hành trước khi viết mã

Trước khi bắt đầu vòng Red–Green–Refactor cho một yêu cầu, hãy tự trả lời:

- Ai hoặc thành phần nào quan sát kết quả của hành vi này?
- Đầu vào và điều kiện trước là gì?
- Kết quả đúng được thể hiện qua giá trị trả về, trạng thái, tác động hay lỗi nào?
- Quy tắc nào cần ví dụ riêng? Đơn vị hành vi nhỏ nhất có ý nghĩa là gì?
- Giá trị biên nào có thể làm lộ lỗi so sánh hoặc xử lý giới hạn?
- Có phụ thuộc bên ngoài nào cần stub, fake, mock hoặc một kiểm thử tích hợp?
- Nếu thay đổi cấu trúc nội bộ mà giữ nguyên hợp đồng, kiểm thử có tiếp tục xanh không?

Khi câu trả lời đủ rõ, hãy viết một ví dụ cụ thể và chạy nó. Đọc kỹ lý do thất bại, triển khai phần tối thiểu, rồi chạy lại. Khi đã xanh, tái cấu trúc từng bước nhỏ và tiếp tục dùng bộ kiểm thử làm phản hồi. Một chuỗi kiểm thử tập trung vào hành vi quan sát được sẽ trở thành tài liệu sống cho hợp đồng của hệ thống, đồng thời giúp nhóm phát hiện hồi quy sớm khi phát triển theo TDD.
