# Đánh giá nhu cầu tái cấu trúc khi bộ kiểm thử đang xanh

Trong Test-Driven Development (TDD), sau khi kiểm thử mới và các kiểm thử liên quan đều đạt, nhóm có thể chuyển sang bước Refactor. Đây là lúc đánh giá xem cấu trúc mã hiện tại có gây khó khăn cho việc hiểu, kiểm tra hoặc thay đổi hay không. Nếu có, hãy cải thiện cấu trúc trong những bước nhỏ và chạy lại kiểm thử để xác nhận hành vi vẫn giữ nguyên.

Bộ kiểm thử xanh là điều kiện quan trọng để tái cấu trúc an toàn, nhưng không tự động có nghĩa là mọi phần mã đều cần được sửa. Tái cấu trúc có giá trị khi một thay đổi cấu trúc giải quyết được vấn đề cụ thể: giảm lặp logic, làm rõ quy tắc nghiệp vụ, giảm phụ thuộc, thu hẹp trách nhiệm hoặc giúp thay đổi tiếp theo ít tốn công hơn. Nếu mã đang dễ hiểu, ổn định và không cản trở công việc, có thể dừng sau bước Green.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của Refactor trong chu trình Red–Green–Refactor.
- Phân biệt tái cấu trúc với thay đổi hành vi, sửa lỗi và viết lại hệ thống.
- Nhận diện các dấu hiệu cho thấy cấu trúc mã đang làm tăng chi phí thay đổi.
- Đánh giá lợi ích, phạm vi và rủi ro trước khi quyết định tái cấu trúc.
- Kiểm tra mức độ bảo vệ của bộ test và bổ sung kiểm thử đặc trưng khi cần.
- Thực hiện một thay đổi cấu trúc nhỏ, xác nhận lại hành vi và biết khi nào nên dừng.

## 1. Refactor là gì và vì sao cần đánh giá trước?

**Tái cấu trúc (refactoring)** là thay đổi cách tổ chức bên trong của mã mà không làm thay đổi hành vi quan sát được của phần mềm. Ví dụ, ta có thể đổi tên một phương thức cho rõ nghĩa, tách một đoạn tính toán thành hàm riêng, gom logic trùng lặp hoặc chuyển trách nhiệm đến lớp phù hợp hơn. Người sử dụng thành phần vẫn nhận cùng kết quả với cùng đầu vào và điều kiện.

Trong TDD, Refactor là bước thứ ba:

1. **Red:** viết kiểm thử cho một hành vi mới và xác nhận nó thất bại vì hành vi chưa được đáp ứng.
2. **Green:** triển khai tối thiểu để kiểm thử mới đạt, đồng thời giữ các kiểm thử trước đó đạt.
3. **Refactor:** cải thiện cấu trúc khi có lý do, chạy lại kiểm thử để xác nhận hành vi không đổi.

Không phải vòng TDD nào cũng cần một thay đổi cấu trúc. Đôi khi mã vừa viết đã đủ rõ, không trùng lặp và nằm đúng nơi chịu trách nhiệm. Khi đó, việc không refactor cũng là một quyết định hợp lý. Mục tiêu là giữ thiết kế dễ hiểu và dễ thay đổi, chứ không phải luôn tạo ra một diff ở bước thứ ba.

### Phân biệt các loại thay đổi

| Loại công việc | Mục tiêu | Ví dụ | Cách xác nhận |
|---|---|---|---|
| Refactor | Giữ hành vi, cải thiện cấu trúc | Tách phép tính thuế dùng chung thành phương thức có tên rõ | Các kiểm thử hành vi trước và sau cho cùng kết quả |
| Thay đổi hành vi | Làm phần mềm thực hiện điều mới hoặc khác đi | Đổi ngưỡng miễn phí giao hàng từ 500.000 lên 600.000 đồng | Thêm hoặc cập nhật test theo yêu cầu mới |
| Sửa lỗi | Khôi phục hành vi đúng đang bị vi phạm | Sửa toán tử `>` thành `>=` theo chính sách | Test tái hiện lỗi đỏ trước, xanh sau bản sửa |
| Viết lại (rewrite) | Thay thế một phần lớn hoặc toàn bộ cách triển khai | Xây lại dịch vụ tính giá bằng kiến trúc khác | Kiểm thử đặc trưng và xác nhận tương đương ở phạm vi rộng |

Một thay đổi có thể bao gồm cả refactor và thay đổi hành vi, nhưng nên tách chúng thành các bước hoặc thay đổi riêng khi có thể. Nếu vừa đổi cấu trúc vừa thay quy tắc nghiệp vụ trong một diff lớn, khi test thất bại sẽ khó xác định nguyên nhân.

## 2. Bộ kiểm thử xanh cho ta bằng chứng gì?

Khi bộ kiểm thử liên quan xanh, ta có bằng chứng rằng mã hiện tại đáp ứng những hành vi mà các test đó kiểm tra trong môi trường đã chạy. Đây là hàng rào giúp phát hiện hồi quy trong lúc thay đổi cấu trúc.

Tuy nhiên, test xanh không chứng minh mọi hành vi đều đúng. Một bộ test có thể bỏ sót trường hợp biên, không kiểm tra một nhánh lỗi hoặc chỉ xác nhận chi tiết nội bộ. Trước khi refactor, hãy xem test có đủ bảo vệ phần mã định thay đổi không.

Hãy tự hỏi:

- Những hành vi công khai nào của thành phần sẽ bị ảnh hưởng bởi thay đổi cấu trúc?
- Test có kiểm tra kết quả trả về, trạng thái và tác động quan trọng không?
- Các giá trị biên, dữ liệu không hợp lệ và nhánh điều kiện có được bao phủ không?
- Có phụ thuộc bên ngoài hoặc hành vi thời gian nào cần được kiểm soát không?
- Test có phụ thuộc vào tên phương thức, thứ tự gọi helper hoặc trường private không?

Nếu thiếu bằng chứng, hãy bổ sung **kiểm thử đặc trưng (characterization test)** hoặc kiểm thử hành vi trước khi thay đổi cấu trúc. Kiểm thử đặc trưng ghi lại cách phần mềm hiện tại hoạt động tại ranh giới quan sát được, đặc biệt hữu ích với mã cũ có tài liệu chưa đầy đủ. Nếu hành vi hiện tại có vẻ sai, xác minh yêu cầu trước khi ghi nó thành kỳ vọng; test không nên biến một lỗi đã biết thành hợp đồng mới.

### Ví dụ về mức bảo vệ chưa đủ

Giả sử một test chỉ xác nhận tổng tiền của một đơn hàng thông thường. Mã đang chuẩn bị được tách thành nhiều phương thức và thay đổi cách tính thuế. Trước khi refactor, hãy cân nhắc thêm ví dụ cho:

- Đơn hàng có tổng tiền bằng 0.
- Đơn hàng ở sát ngưỡng áp dụng thuế hoặc giảm giá.
- Khách hàng thuộc nhóm được giảm giá.
- Dữ liệu đầu vào không hợp lệ.
- Kết quả làm tròn theo quy định tiền tệ.

Chỉ thêm những trường hợp có trong hợp đồng hoặc có rủi ro thực tế. Khi các test đặc trưng đã xanh, chúng giúp nhận ra thay đổi cấu trúc có vô tình làm khác kết quả hay không.

## 3. Dấu hiệu cho thấy nên xem xét tái cấu trúc

Một dấu hiệu riêng lẻ không bắt buộc phải refactor. Hãy xem nó có gây ra khó khăn lặp lại, lỗi hoặc chi phí thay đổi thực tế hay không.

| Dấu hiệu trong mã | Vấn đề có thể gặp | Hướng refactor có thể xem xét |
|---|---|---|
| Logic giống nhau xuất hiện ở nhiều nơi | Sửa một quy tắc phải tìm và sửa nhiều bản sao | Extract Method, Pull Up Method hoặc tách thành thành phần dùng chung |
| Phương thức quá dài, làm nhiều việc | Khó nắm luồng xử lý và khó kiểm thử từng quy tắc | Extract Method, Decompose Conditional |
| Điều kiện lồng nhau phức tạp | Khó thấy các nhánh và trường hợp biên | Guard Clause, Decompose Conditional, thay điều kiện bằng phương thức có tên |
| Một lớp có quá nhiều trách nhiệm | Thay đổi nhỏ có thể ảnh hưởng nhiều chức năng | Extract Class, tách trách nhiệm theo miền |
| Một thay đổi phải sửa nhiều lớp không liên quan | Phụ thuộc lan rộng, khó định vị nơi sở hữu quy tắc | Move Method, tách ranh giới hoặc làm rõ mô hình miền |
| Tên biến hoặc phương thức không thể hiện ý nghĩa | Người đọc phải lần theo nhiều dòng mới hiểu | Rename Variable, Rename Method, Introduce Explaining Variable |
| Test khó thiết lập vì phụ thuộc bị ẩn | Logic khó cô lập và phản hồi chậm | Introduce Parameter, Inject Dependency, tách phần thuần khỏi I/O |
| Có nhánh hoặc mã không còn được dùng | Tăng nhiễu và gây hiểu nhầm về hành vi còn hỗ trợ | Remove Dead Code sau khi xác nhận không còn người dùng |

### Mùi mã không phải kết luận tự động

Các dấu hiệu như phương thức dài, nhiều tham số hoặc số dòng lớn chỉ là gợi ý để xem xét. Một phương thức dài nhưng biểu đạt tuần tự một quy trình nghiệp vụ rõ ràng có thể dễ hiểu hơn nhiều phương thức nhỏ bị chia vụn. Một lớp lớn có thể hợp lý nếu nó đại diện cho một khái niệm miền có trách nhiệm thống nhất.

Hãy đánh giá theo tác động: người đọc có khó hiểu quy tắc không, thay đổi có thường xuyên gây lỗi không, một yêu cầu có buộc sửa nhiều nơi không, test có khó viết hoặc chạy không? Nếu không có vấn đề cụ thể, không cần refactor chỉ để làm cho mã giống một khuôn mẫu.

## 4. Đánh giá lợi ích và chi phí

Trước khi bắt đầu, hãy nêu rõ vấn đề muốn giải quyết và lợi ích kỳ vọng. Một quyết định tốt xem xét cả giá trị dài hạn lẫn chi phí và rủi ro trước mắt.

### Các câu hỏi đánh giá

**Chi phí thay đổi hiện tại:**

- Quy tắc này có thường xuyên được chỉnh sửa không?
- Mỗi lần sửa có phải cập nhật nhiều vị trí không?
- Lập trình viên mới có mất nhiều thời gian để hiểu mã không?
- Lỗi hồi quy có thường xuất hiện ở vùng này không?

**Lợi ích dự kiến:**

- Tên gọi hoặc cấu trúc mới có làm quy tắc dễ hiểu hơn không?
- Logic trùng lặp có được loại bỏ mà không tạo phụ thuộc không cần thiết không?
- Thay đổi tiếp theo có thể được thực hiện tại một vị trí rõ ràng hơn không?
- Test có thể chạy nhanh hoặc cô lập phụ thuộc tốt hơn không?

**Chi phí và rủi ro:**

- Thay đổi có chạm đến nhiều lớp, API hoặc dữ liệu lưu trữ không?
- Bộ test có đủ bảo vệ các ranh giới bị ảnh hưởng không?
- Có cần di chuyển dữ liệu, thay đổi cấu hình hoặc phối hợp nhiều nhóm không?
- Thời gian kiểm tra và review có tương xứng với lợi ích không?

### Ma trận quyết định đơn giản

| Lợi ích kỳ vọng | Rủi ro và phạm vi | Quyết định phù hợp |
|---|---|---|
| Cao | Thấp, khu trú | Nên thực hiện từng bước nhỏ |
| Cao | Cao, ảnh hưởng rộng | Bổ sung test đặc trưng, chia nhỏ phạm vi và lên kế hoạch rõ |
| Thấp | Thấp | Có thể để nguyên và ghi nhận nếu cần |
| Thấp | Cao | Thường nên hoãn; chưa có lý do đủ mạnh |

Ví dụ, trích xuất một phép tính trùng lặp trong cùng lớp thường có phạm vi nhỏ và dễ kiểm chứng. Thay đổi toàn bộ kiến trúc để giải quyết một tên biến chưa rõ có thể tạo rủi ro lớn hơn lợi ích. Hãy chọn quy mô refactor tương xứng với vấn đề.

## 5. Ví dụ: nhận diện và loại bỏ logic trùng lặp

Giả sử hệ thống tính tổng đơn hàng cho khách thành viên và khách thông thường. Cả hai đều tính thuế theo cùng một tỷ lệ và đều phải từ chối tổng tiền âm. Khách thành viên được giảm giá thêm.

### Trước refactor

```java
import java.math.BigDecimal;

public class OrderTotalCalculator {
    public BigDecimal totalForMember(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        BigDecimal tax = subtotal.multiply(new BigDecimal("0.08"));
        BigDecimal discount = subtotal.multiply(new BigDecimal("0.05"));
        return subtotal.add(tax).subtract(discount);
    }

    public BigDecimal totalForGuest(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        BigDecimal tax = subtotal.multiply(new BigDecimal("0.08"));
        return subtotal.add(tax);
    }
}
```

Hai phương thức lặp lại cách kiểm tra đầu vào và cách tính thuế. Nếu thuế suất thay đổi, nhóm phải tìm và sửa nhiều nơi. Đây là dấu hiệu có thể refactor vì cùng một quy tắc được biểu diễn lặp lại.

### Kiểm thử bảo vệ hành vi hiện tại

Trước khi thay đổi cấu trúc, cần có test xác nhận kết quả của cả hai loại khách và đầu vào âm:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {
    private final OrderTotalCalculator calculator = new OrderTotalCalculator();

    @Test
    void calculatesMemberTotalWithTaxAndDiscount() {
        BigDecimal total = calculator.totalForMember(new BigDecimal("10000"));

        assertEquals(0, total.compareTo(new BigDecimal("10300")));
    }

    @Test
    void calculatesGuestTotalWithTax() {
        BigDecimal total = calculator.totalForGuest(new BigDecimal("10000"));

        assertEquals(0, total.compareTo(new BigDecimal("10800")));
    }

    @Test
    void rejectsNegativeSubtotalForMember() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.totalForMember(new BigDecimal("-1")));
    }

    @Test
    void rejectsNegativeSubtotalForGuest() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.totalForGuest(new BigDecimal("-1")));
    }
}
```

Các test so sánh giá trị số bằng `compareTo`, tránh phụ thuộc scale của `BigDecimal`. Chạy chúng với phiên bản ban đầu để xác nhận bộ test phản ánh hành vi đang có. Nếu kết quả khác yêu cầu, cần giải quyết khác biệt đó trước khi dùng test làm hàng rào cho refactor.

### Sau refactor

Ta có thể đưa phần kiểm tra đầu vào và phép tính thuế dùng chung vào các phương thức riêng:

```java
import java.math.BigDecimal;

public class OrderTotalCalculator {
    private static final BigDecimal TAX_RATE = new BigDecimal("0.08");
    private static final BigDecimal MEMBER_DISCOUNT_RATE = new BigDecimal("0.05");

    public BigDecimal totalForMember(BigDecimal subtotal) {
        validateSubtotal(subtotal);

        BigDecimal tax = calculateTax(subtotal);
        BigDecimal discount = subtotal.multiply(MEMBER_DISCOUNT_RATE);
        return subtotal.add(tax).subtract(discount);
    }

    public BigDecimal totalForGuest(BigDecimal subtotal) {
        validateSubtotal(subtotal);

        return subtotal.add(calculateTax(subtotal));
    }

    private static void validateSubtotal(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
    }

    private static BigDecimal calculateTax(BigDecimal subtotal) {
        return subtotal.multiply(TAX_RATE);
    }
}
```

Các test cũ tiếp tục chạy mà không cần đổi kỳ vọng. Hành vi quan sát được vẫn là: khách thành viên có thuế và giảm giá, khách thông thường có thuế, cả hai từ chối tổng tiền âm. Cấu trúc mới đặt tên rõ cho thuế suất, mức giảm và phép tính dùng chung. Khi chính sách thuế thay đổi, nhóm có một nơi thể hiện quy tắc tính thuế.

Ví dụ này chưa xử lý làm tròn tiền vì hợp đồng minh họa chưa quy định cách làm tròn. Nếu sản phẩm thực tế có quy tắc scale hoặc làm tròn, cần bổ sung test đặc trưng cho quy tắc đó trước khi thay đổi cách tính.

## 6. Những phép refactor thường dùng

| Phép refactor | Khi nào hữu ích | Tác động chính |
|---|---|---|
| Rename Method / Variable | Tên hiện tại che giấu ý nghĩa | Làm rõ ý định, ít ảnh hưởng cấu trúc |
| Extract Method | Một đoạn mã có mục đích riêng hoặc tên có thể mô tả | Tách một phần xử lý thành phương thức có tên |
| Inline Method | Phương thức trung gian không thêm ý nghĩa | Loại bỏ lớp gián tiếp không cần thiết |
| Extract Class | Một lớp chứa nhiều nhóm trách nhiệm độc lập | Tách dữ liệu và hành vi theo trách nhiệm |
| Move Method | Phương thức dùng dữ liệu của lớp khác nhiều hơn lớp hiện tại | Đặt hành vi gần dữ liệu và trách nhiệm phù hợp |
| Replace Conditional with Polymorphism | Nhiều nhánh theo loại đối tượng liên tục tăng | Đưa hành vi riêng vào các kiểu phù hợp |
| Introduce Parameter Object | Nhiều tham số luôn đi cùng nhau | Gom nhóm dữ liệu có ý nghĩa thành kiểu riêng |
| Encapsulate Collection | Bên ngoài có thể thay đổi collection nội bộ tùy tiện | Kiểm soát cách truy cập và cập nhật dữ liệu |
| Remove Dead Code | Mã không còn đường sử dụng và đã được xác nhận | Giảm phần mã gây nhiễu |

Không cần học thuộc tên kỹ thuật để quyết định refactor. Hãy bắt đầu từ vấn đề và chọn phép biến đổi nhỏ nhất có thể giải quyết nó. Mỗi bước nên có kết quả dễ xem xét và có thể kiểm chứng bằng test.

## 7. Quy trình đánh giá và thực hiện refactor an toàn

### Bước 1: Xác nhận trạng thái xanh

Chạy test liên quan và ghi nhận lệnh, phạm vi cùng kết quả. Nếu test đang đỏ vì một lỗi chưa xử lý, trước hết cần xác định nguyên nhân. Không dùng một trạng thái test không rõ ràng làm điểm xuất phát cho thay đổi cấu trúc.

### Bước 2: Chỉ ra vấn đề cụ thể

Mô tả điều gì đang gây khó: quy tắc bị lặp ở ba nơi, phương thức trộn xác thực với I/O, tên không thể hiện nghiệp vụ hoặc một thay đổi thường buộc sửa nhiều lớp. Tránh mô tả mục tiêu chung chung như “làm code sạch hơn” mà không chỉ ra vấn đề.

### Bước 3: Đánh giá mức bảo vệ của test

Xác định các hành vi quan sát được có thể bị ảnh hưởng. Nếu thiếu test, thêm kiểm thử đặc trưng hoặc test biên cần thiết và chạy chúng trên mã hiện tại. Dùng test để ghi lại kết quả trước khi thay đổi.

### Bước 4: Chọn một phép biến đổi nhỏ

Chọn một thay đổi có phạm vi hẹp, chẳng hạn đổi tên, trích xuất phương thức hoặc di chuyển một trách nhiệm. Tránh kết hợp nhiều mục tiêu không liên quan trong cùng một bước.

### Bước 5: Chạy lại test ngay sau thay đổi

Chạy test gần với phần vừa sửa trước, rồi chạy toàn bộ test liên quan. Nếu một test thất bại, dừng các phép biến đổi tiếp theo và tìm nguyên nhân khi diff còn nhỏ.

### Bước 6: Xem lại cấu trúc mới

Hỏi xem vấn đề ban đầu đã giảm chưa. Nếu phương thức mới chỉ chuyển sự phức tạp sang nơi khác, hoặc tạo thêm lớp mà không làm rõ trách nhiệm, hãy xem lại thay đổi. Không cần tiếp tục refactor chỉ vì đã bắt đầu.

### Bước 7: Dừng khi lợi ích đã đạt

Kết thúc khi mã dễ hiểu hơn hoặc dễ thay đổi hơn theo mục tiêu đã nêu, các test liên quan vẫn xanh và không còn bước nhỏ có lợi rõ ràng trong phạm vi hiện tại. Ghi nhận các vấn đề khác thành mục riêng nếu chúng chưa cần giải quyết ngay.

## 8. Điều tra khi test thất bại trong lúc refactor

Về nguyên tắc, refactor giữ nguyên hành vi. Nếu test thất bại sau một phép biến đổi, hãy coi đó là tín hiệu cần điều tra:

1. Xác định test nào thất bại và kết quả thực tế khác kỳ vọng ở đâu.
2. Kiểm tra thay đổi vừa thực hiện có vô tình đổi điều kiện, thứ tự hoặc dữ liệu không.
3. Xem test có phụ thuộc vào chi tiết cài đặt đã thay đổi hay không.
4. Xác minh test có còn phản ánh hợp đồng quan sát được không.
5. Sửa mã để khôi phục hành vi hoặc cập nhật test chỉ khi hợp đồng đã được xác nhận là thay đổi.

Ví dụ, nếu đổi tên phương thức hoặc tách hàm làm test thất bại vì test gọi trực tiếp một phương thức private, test đó có thể đang phụ thuộc vào chi tiết cài đặt. Hãy xem lại ranh giới kiểm thử. Ngược lại, nếu tổng tiền thực tế đổi từ 10.300 thành 10.800, có thể logic giảm giá đã bị mất; cần khôi phục hành vi.

Không nên đổi expected value để làm test xanh khi chưa xác minh yêu cầu. Việc đó có thể biến một hồi quy thành kết quả được chấp nhận.

## 9. Khi nào chưa nên refactor?

Có những tình huống mà việc tái cấu trúc nên được hoãn hoặc thu hẹp:

- **Chưa có test đủ tin cậy:** thêm test đặc trưng trước hoặc chọn một thay đổi nhỏ hơn.
- **Chưa hiểu hành vi hiện tại:** tìm người nắm nghiệp vụ, đọc hợp đồng và quan sát hệ thống trước khi thay đổi.
- **Mã ổn định và ít thay đổi:** lợi ích dự kiến có thể thấp hơn chi phí tạo diff và review.
- **Thay đổi quá rộng so với vấn đề:** tách thành các bước nhỏ hoặc lập kế hoạch riêng.
- **Đang có thay đổi hành vi đồng thời:** tách refactor ra để có thể xác định nguyên nhân khi test thất bại.
- **Không có lợi ích cụ thể:** ghi nhận mùi mã nếu cần và chờ khi có thay đổi thực tế làm vấn đề trở nên đáng giải quyết.

Hoãn refactor không có nghĩa là bỏ qua chất lượng. Hãy ghi lại rủi ro hoặc chi phí đang tồn tại và xem xét lại khi vùng mã đó được thay đổi thường xuyên hơn hoặc khi có test bảo vệ phù hợp.

## 10. Những sai lầm thường gặp

- **Refactor chỉ vì test xanh:** trạng thái xanh là cơ hội để xem xét, không phải yêu cầu phải thay đổi cấu trúc. Hãy nêu vấn đề cụ thể trước.
- **Nhầm refactor với thêm tính năng:** thêm nhánh nghiệp vụ mới làm thay đổi hành vi. Hãy tạo test mới và thực hiện trong vòng TDD riêng.
- **Thay đổi quá nhiều thứ cùng lúc:** khó tìm nguyên nhân khi test thất bại. Chia thành phép biến đổi nhỏ.
- **Tin rằng test xanh chứng minh toàn bộ hệ thống đúng:** test chỉ cung cấp bằng chứng cho những hành vi nó kiểm tra. Đánh giá độ bao phủ liên quan trước khi thay đổi.
- **Tối ưu hóa khi chưa đo:** có thể làm mã phức tạp hơn mà không giải quyết vấn đề. Đo hiệu năng khi hiệu năng là lý do refactor.
- **Tạo abstraction quá sớm:** một lớp hoặc interface mới có thể làm luồng xử lý khó theo dõi hơn nếu chưa có nhu cầu biến thiên.
- **Sửa assertion để phù hợp với mã mới:** chỉ làm vậy khi yêu cầu hoặc test đã được xác nhận sai, không phải để che hồi quy.
- **Không chạy lại test sau mỗi bước:** lỗi tích tụ khiến việc xác định phép biến đổi gây ra lỗi khó hơn.
- **Không dừng đúng lúc:** tiếp tục chỉnh sửa dù lợi ích đã đạt làm tăng phạm vi và rủi ro không cần thiết.

## 11. Checklist trước khi quyết định tái cấu trúc

Trước khi bắt đầu, hãy tự hỏi:

- [ ] Bộ kiểm thử liên quan đang xanh và lệnh chạy đã được ghi nhận.
- [ ] Tôi có thể mô tả vấn đề cấu trúc cụ thể đang muốn giải quyết.
- [ ] Vấn đề này làm tăng chi phí đọc, sửa, kiểm thử hoặc mở rộng như thế nào?
- [ ] Phần hành vi bị ảnh hưởng đã có test đủ tin cậy chưa?
- [ ] Nếu thiếu test, tôi đã thêm kiểm thử đặc trưng cần thiết chưa?
- [ ] Lợi ích kỳ vọng tương xứng với phạm vi và rủi ro thay đổi chưa?
- [ ] Tôi đã chọn một phép biến đổi nhỏ, có thể review và kiểm chứng chưa?
- [ ] Test sẽ được chạy lại sau từng thay đổi chưa?
- [ ] Tôi có thể dừng khi vấn đề đã được giải quyết mà không mở rộng phạm vi không?

Khi bộ kiểm thử đang xanh, hãy dùng thời điểm đó để đánh giá cấu trúc mã dựa trên chi phí thay đổi thực tế. Nếu một vấn đề cụ thể đáng giải quyết, hãy chọn phép refactor nhỏ nhất có ích, giữ nguyên hành vi và chạy lại kiểm thử sau từng bước. Nếu chưa có lợi ích rõ ràng, kết thúc vòng TDD ở trạng thái xanh và tiếp tục với hành vi tiếp theo khi cần. Đó là cách Refactor hỗ trợ thiết kế tiến hóa mà vẫn giữ nhịp phản hồi an toàn của TDD.
