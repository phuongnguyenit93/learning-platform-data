# Giữ nguyên yêu cầu đúng thay vì nới assertion để tránh thất bại

Trong Test-Driven Development (TDD), bước **Red** chỉ có ý nghĩa khi kiểm thử thất bại vì hành vi cần xây dựng chưa được đáp ứng. Kết quả mong đợi trong kiểm thử phải xuất phát từ yêu cầu đã được xác nhận. Khi kết quả thực tế không khớp, hãy điều tra nguyên nhân và sửa mã hoặc làm rõ yêu cầu; đừng đổi expected thành giá trị hiện tại, nới điều kiện assertion hay bỏ qua ca kiểm thử chỉ để nhận màu xanh.

Một kiểm thử tốt là cách diễn đạt có thể chạy được của một quy tắc nghiệp vụ. Nếu làm yếu assertion để nó luôn đạt, nhóm đã đánh mất khả năng phát hiện lỗi mà kiểm thử được tạo ra để ngăn chặn. Bài này trình bày cách giữ nguyên yêu cầu trong bước Red, cách phân biệt một thất bại có ý nghĩa với lỗi cấu hình và cách dùng JUnit Jupiter để bảo vệ kết quả mong đợi.

## 1. Vai trò của assertion trong TDD

Assertion so sánh điều kiểm thử quan sát được với điều yêu cầu quy định. Ví dụ, nếu chính sách nói đơn hàng đủ điều kiện được giảm 10%, assertion cần xác nhận chính xác số tiền giảm theo quy tắc đó. Nó không chỉ xác nhận rằng phương thức đã chạy, trả về một số hay không ném lỗi.

Trong chu trình Red–Green–Refactor:

1. **Red:** Viết kiểm thử biểu đạt một hành vi chưa được đáp ứng, chạy kiểm thử và quan sát thất bại đúng tại điều kiện cần kiểm tra.
2. **Green:** Thay đổi mã sản phẩm ở mức tối thiểu để đáp ứng yêu cầu và làm kiểm thử đạt.
3. **Refactor:** Cải thiện cấu trúc khi bộ kiểm thử vẫn bảo vệ hành vi đã xác nhận.

Expected phải được xác định độc lập với actual. Nếu lấy kết quả của chương trình làm kết quả mong đợi, kiểm thử sẽ lặp lại chính hành vi đang cần kiểm tra. Đây là lý do không nên viết assertion bằng cách nhìn thấy kết quả rồi sửa expected cho khớp.

## 2. Xác định expected từ nguồn yêu cầu

Trước khi viết assertion, hãy xác định nguồn nào mô tả hành vi cần bảo vệ. Tùy dự án, nguồn đó có thể là tiêu chí chấp nhận, quy tắc nghiệp vụ đã được thống nhất, hợp đồng API, tài liệu sản phẩm, quyết định thiết kế hoặc ví dụ được người phụ trách xác nhận.

Một expected đáng tin cậy cần trả lời được:

- **Điều kiện đầu vào:** Dữ liệu và trạng thái nào đang được xét?
- **Quy tắc:** Điều kiện hoặc công thức nào phải áp dụng?
- **Kết quả:** Giá trị, trạng thái, ngoại lệ hoặc tác động nào được mong đợi?
- **Ranh giới:** Điều gì xảy ra ngay dưới, đúng tại và ngay trên ngưỡng?
- **Phạm vi:** Quy tắc áp dụng cho mọi trường hợp hay chỉ một loại người dùng, đơn hàng hoặc trạng thái?

Ví dụ, yêu cầu “đơn hàng từ 1.000.000 đồng được giảm 10%” còn cần làm rõ giảm trên giá trị nào, có giới hạn mức giảm hay không, cách làm tròn ra sao và có áp dụng trước hay sau thuế. Nếu các chi tiết đó ảnh hưởng kết quả, hãy xác nhận chúng trước khi cố định expected. Không tự chọn một cách tính chỉ vì cách đó làm kiểm thử dễ đạt.

Với ví dụ xuyên suốt trong bài, giả sử quy tắc đã được xác nhận rõ như sau:

- Đơn hàng có tổng tiền nhỏ hơn 1.000.000 đồng không được giảm.
- Đơn hàng có tổng tiền từ 1.000.000 đồng trở lên được giảm 10% trên tổng tiền.
- Số tiền được biểu diễn bằng đơn vị tiền nguyên nhỏ nhất; các ví dụ dùng giá trị chia hết cho 10 nên không phát sinh quy tắc làm tròn.
- Tổng tiền âm là dữ liệu không hợp lệ.

Từ đó, expected có thể được tính trước:

| Tổng tiền đầu vào | Điều kiện | Mức giảm mong đợi |
|---:|---|---:|
| 999.999 | Dưới ngưỡng | 0 |
| 1.000.000 | Đúng ngưỡng | 100.000 |
| 1.100.000 | Trên ngưỡng | 110.000 |

Các con số trong bảng đến từ quy tắc đã xác nhận, không lấy từ kết quả chạy chương trình.

## 3. Một thất bại Red có ý nghĩa trông như thế nào?

Giả sử ta đang xây dựng `DiscountPolicy`. Trước tiên, viết kiểm thử Jupiter:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyTest {
    @ParameterizedTest
    @CsvSource({
        "999999, 0",
        "1000000, 100000",
        "1100000, 110000"
    })
    void calculatesDiscountFromConfirmedPolicy(
        long orderTotal,
        long expectedDiscount
    ) {
        var policy = new DiscountPolicy();

        assertEquals(expectedDiscount, policy.discountFor(orderTotal));
    }
}
```

Để tạo điểm bắt đầu, giả sử phương thức sản phẩm chưa được triển khai:

```java
public final class DiscountPolicy {
    public long discountFor(long orderTotal) {
        return 0L;
    }
}
```

Khi chạy kiểm thử, trường hợp 999.999 đồng đạt vì expected là 0. Hai trường hợp đủ điều kiện thất bại: expected lần lượt là 100.000 và 110.000 nhưng actual đều bằng 0. Đây là một tín hiệu Red đúng mục đích: bộ kiểm thử đã được khám phá và thực thi, nhưng hành vi giảm giá chưa tồn tại.

Một Red có ý nghĩa thường có các đặc điểm sau:

- Dự án biên dịch thành công và test engine đã thực sự chạy ca kiểm thử.
- Ca kiểm thử mới thất bại tại assertion mô tả hành vi đang phát triển.
- Thông báo lỗi cho thấy expected và actual khác nhau theo cách phù hợp với thiếu sót đã biết.
- Các kiểm thử nền trước đó vẫn đạt, hoặc những thất bại cũ đã được nhận diện riêng.
- Khi xem lại yêu cầu và dữ liệu, expected vẫn đúng.

Lỗi biên dịch, thiếu dependency, không tìm thấy test engine, không kết nối được môi trường kiểm thử hoặc lỗi khởi tạo fixture không phải là Red có ý nghĩa về hành vi. Hãy sửa những vấn đề này trước để biết kiểm thử có thất bại vì đúng lý do hay không.

## 4. Những cách nới assertion làm mất giá trị kiểm thử

Khi kiểm thử thất bại, có một số thay đổi trông như giúp tiến triển nhanh nhưng thực tế làm giảm khả năng bảo vệ yêu cầu.

### Đổi expected thành actual hiện tại

Giả sử kiểm thử yêu cầu mức giảm 100.000 đồng nhưng chương trình trả về 0. Đổi assertion thành:

```java
assertEquals(0L, policy.discountFor(1_000_000L));
```

chỉ làm cho kiểm thử chấp nhận hành vi sai so với quy tắc đã thống nhất. Expected đúng vẫn là 100.000 đồng. Cần sửa phần tính giảm giá để đáp ứng yêu cầu.

### Thay kiểm tra chính xác bằng một điều kiện quá rộng

Ví dụ:

```java
long actual = policy.discountFor(1_000_000L);
assertTrue(actual >= 0L);
```

Điều kiện này vẫn đạt nếu chương trình trả về 0, 1 hoặc một số tiền sai rất lớn. Nó không xác nhận quy tắc giảm 10%. Dùng assertion đúng với hợp đồng: `assertEquals(100_000L, actual)`.

### Dùng khoảng sai số không có căn cứ

Với phép tính dấu phẩy động, JUnit cho phép dùng delta để so sánh gần đúng. Nhưng nếu nghiệp vụ yêu cầu một số tiền cụ thể, tự ý đặt delta rộng để che sai lệch là không hợp lệ. Chỉ dùng khoảng dung sai khi yêu cầu thực sự định nghĩa độ chính xác cho phép, ví dụ phép đo vật lý hoặc thuật toán số. Với tiền tệ, ưu tiên kiểu dữ liệu và quy tắc làm tròn đã được xác nhận, thường là số nguyên theo đơn vị nhỏ nhất hoặc `BigDecimal` với scale và rounding mode rõ ràng.

### Chỉ kiểm tra một phần kết quả

Nếu yêu cầu nói đơn hàng chuyển sang `PAID` và lưu đúng số tiền, chỉ kiểm tra trạng thái khác null hoặc chỉ kiểm tra rằng không có ngoại lệ là chưa đủ. Hãy xác nhận cả các phần quan trọng của hợp đồng:

```java
assertEquals(OrderStatus.PAID, order.status());
assertEquals(100_000L, order.paidAmount());
```

Không cần assert mọi chi tiết nội bộ. Chọn những kết quả mà người gọi hoặc nghiệp vụ thực sự quan sát và phụ thuộc vào.

### Bỏ qua hoặc xóa ca kiểm thử đang thất bại

Đánh dấu `@Disabled`, xóa test, bỏ assertion hoặc thêm điều kiện để ca kiểm thử không chạy có thể làm báo cáo xanh nhưng không giải quyết được lỗi. Chỉ tạm vô hiệu hóa kiểm thử khi có lý do kỹ thuật rõ ràng, có người chịu trách nhiệm và có kế hoạch khôi phục; không dùng cách này để che một yêu cầu chưa được đáp ứng.

### Bắt ngoại lệ quá rộng

Nếu yêu cầu là từ chối dữ liệu âm bằng `IllegalArgumentException`, kiểm thử `assertThrows(Exception.class, ...)` có thể chấp nhận cả những lỗi không liên quan như `NullPointerException`. Hãy kiểm tra loại ngoại lệ cụ thể và kiểm tra thông điệp khi thông điệp là một phần của hợp đồng.

## 5. Dùng assertion phù hợp với hành vi

JUnit Jupiter có nhiều assertion. Chọn loại phản ánh chính xác yêu cầu:

| Assertion | Dùng khi | Tránh dùng thay cho |
|---|---|---|
| `assertEquals(expected, actual)` | Giá trị hoặc trạng thái phải khớp chính xác | Kiểm tra giá trị số cụ thể bằng điều kiện rộng như `assertTrue(actual >= 0)` |
| `assertTrue(condition)` / `assertFalse(condition)` | Yêu cầu thực sự là một mệnh đề đúng/sai | Xác nhận một kết quả số hoặc trạng thái cụ thể |
| `assertNull(value)` / `assertNotNull(value)` | Nullability là một phần của hợp đồng | Kiểm tra nội dung của một giá trị khác null |
| `assertThrows(ExpectedType.class, executable)` | Lệnh phải ném một loại ngoại lệ cụ thể | Bắt `Exception` chung để chấp nhận mọi lỗi |
| `assertAll(...)` | Có nhiều điều kiện độc lập cần báo cáo trong cùng một ca | Gom những hành vi không liên quan vào một kiểm thử khó chẩn đoán |

Ví dụ kiểm tra đầu vào âm:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyInvalidInputTest {
    @Test
    void rejectsNegativeOrderTotal() {
        var policy = new DiscountPolicy();

        assertThrows(
            IllegalArgumentException.class,
            () -> policy.discountFor(-1L)
        );
    }
}
```

`assertThrows` trong Jupiter chấp nhận ngoại lệ thuộc kiểu mong đợi hoặc kiểu con. Nếu dự án cần xác nhận chính xác lớp ngoại lệ, có thể dùng `assertThrowsExactly` ở phiên bản JUnit Jupiter hỗ trợ API này. Không kiểm tra thông điệp lỗi nếu thông điệp chỉ là chi tiết nội bộ và chưa được cam kết ổn định.

## 6. Khi nào được phép thay đổi expected?

Không phải expected đã viết ra thì vĩnh viễn không được thay đổi. Kiểm thử phải phản ánh yêu cầu đúng. Nếu yêu cầu được làm rõ hoặc thay đổi qua quyết định có thẩm quyền, expected cũng cần được cập nhật. Điểm quan trọng là thay đổi phải đến từ thông tin nghiệp vụ mới, không phải từ mong muốn làm cho test đang đỏ chuyển sang xanh.

Ví dụ, ban đầu nhóm hiểu giảm giá áp dụng từ 1.000.000 đồng. Sau khi người phụ trách sản phẩm xác nhận chính sách thực tế là “trên 1.000.000 đồng”, điều kiện ở đúng ngưỡng phải thay đổi. Khi đó:

1. Ghi lại quyết định hoặc cập nhật tiêu chí chấp nhận.
2. Xác định rõ trường hợp nào bị ảnh hưởng, đặc biệt là giá trị biên.
3. Cập nhật expected và tên ca kiểm thử cho đúng chính sách mới.
4. Chạy lại các kiểm thử liên quan để xác nhận hành vi mới.

Việc thay đổi expected có căn cứ như vậy là bảo trì kiểm thử theo yêu cầu đã sửa. Nếu không có quyết định mới, giữ nguyên expected ban đầu và sửa mã để đáp ứng nó.

## 7. Phân tích thất bại trước khi sửa

Khi một ca kiểm thử thất bại, hãy điều tra theo trình tự:

1. **Đọc thông báo assertion:** Xác định phương thức, đầu vào, expected và actual. Kiểm tra xem lỗi có xảy ra đúng tại assertion dự kiến không.
2. **Đối chiếu nguồn yêu cầu:** Tính lại expected độc lập bằng ví dụ, công thức hoặc tiêu chí chấp nhận. Nếu có điểm mơ hồ, hỏi người phụ trách thay vì đoán.
3. **Kiểm tra dữ liệu chuẩn bị:** Xác nhận fixture, mock, stub, fake và trạng thái ban đầu đúng với tình huống đang mô tả.
4. **Khoanh vùng mã sản phẩm:** Theo stack trace và luồng gọi để tìm quy tắc bị thiếu hoặc triển khai sai.
5. **Chọn thay đổi nhỏ nhất:** Sửa mã để đáp ứng yêu cầu; không thay assertion chỉ vì actual khác expected.
6. **Chạy lại:** Xác nhận ca vừa sửa đạt, sau đó chạy nhóm kiểm thử liên quan để phát hiện hồi quy.

Nếu kiểm thử thất bại do môi trường hoặc dữ liệu bên ngoài, hãy khôi phục điều kiện chạy ổn định trước khi kết luận mã sản phẩm sai. Nếu kiểm thử cũ đã đỏ trước khi thêm hành vi mới, ghi nhận và xử lý baseline đó riêng để không nhầm nó với Red vừa tạo.

## 8. Ví dụ Green mà không nới assertion

Sau khi kiểm thử ở phần 3 thất bại đúng dự kiến, triển khai quy tắc tối thiểu:

```java
public final class DiscountPolicy {
    private static final long MINIMUM_ORDER_TOTAL = 1_000_000L;

    public long discountFor(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }

        if (orderTotal < MINIMUM_ORDER_TOTAL) {
            return 0L;
        }

        return orderTotal / 10;
    }
}
```

Chạy lại `DiscountPolicyTest`. Các trường hợp dưới ngưỡng, đúng ngưỡng và trên ngưỡng phải đạt với expected ban đầu. Bổ sung kiểm thử cho tổng tiền âm để xác nhận đầu vào không hợp lệ bị từ chối. Sau đó có thể Refactor tên, cấu trúc hoặc cách biểu diễn chính sách mà không làm thay đổi kết quả đã được yêu cầu.

Điều quan trọng trong bước Green là sửa phần triển khai để đạt assertion có căn cứ. Nếu phải thay expected, hãy dừng lại và xác nhận xem yêu cầu có thực sự thay đổi hay không.

## 9. Bảo vệ trường hợp biên mà không làm yếu kiểm thử

Nhiều lỗi xuất hiện ở ranh giới của quy tắc. Với một ngưỡng, hãy kiểm tra ít nhất:

- Giá trị ngay dưới ngưỡng.
- Giá trị đúng bằng ngưỡng.
- Giá trị ngay trên ngưỡng.
- Giá trị nhỏ nhất hoặc lớn nhất có ý nghĩa trong miền dữ liệu.
- Giá trị không hợp lệ như số âm, null hoặc dữ liệu vượt giới hạn nếu kiểu dữ liệu cho phép.

Với chính sách giảm giá, bảng kiểm thử tham số có thể biểu diễn các giá trị biên rõ ràng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "999999, 0",
        "1000000, 100000",
        "1000010, 100001"
    })
    void appliesDiscountAtTheConfirmedThreshold(
        long orderTotal,
        long expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(orderTotal));
    }
}
```

Ví dụ trên giả định kết quả được tính bằng phép chia nguyên và chính sách làm tròn đã được xác định phù hợp cho các giá trị sử dụng. Nếu quy tắc làm tròn chưa rõ, không tự thêm tolerance hoặc sửa expected; hãy làm rõ chính sách trước khi đưa trường hợp lẻ vào bộ kiểm thử.

## 10. Các dấu hiệu của kiểm thử bị làm yếu

| Dấu hiệu | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Expected được sửa cho khớp actual mà không có quyết định yêu cầu mới | Hành vi sai trở thành chuẩn được kiểm thử chấp nhận | Khôi phục expected từ yêu cầu đã xác nhận; điều tra mã sản phẩm. |
| Assertion chỉ kiểm tra “không lỗi” hoặc “khác null” | Không xác nhận kết quả nghiệp vụ cụ thể | Kiểm tra giá trị, trạng thái hoặc ngoại lệ đúng theo hợp đồng. |
| Dùng delta hoặc khoảng giá trị tùy ý | Sai lệch có thể lọt qua | Chỉ dùng dung sai được yêu cầu quy định; với tiền tệ xác định rõ scale và rounding. |
| Xóa test hoặc đánh dấu `@Disabled` để build xanh | Mất lớp bảo vệ cho hành vi quan trọng | Khôi phục test và sửa nguyên nhân; chỉ vô hiệu hóa có lý do và theo dõi. |
| Bắt ngoại lệ tổng quát | Lỗi không liên quan cũng có thể làm test đạt | Kiểm tra loại ngoại lệ cụ thể theo hợp đồng. |
| Thay dữ liệu đầu vào để tránh nhánh lỗi | Trường hợp rủi ro không còn được kiểm tra | Giữ dữ liệu đại diện và bổ sung trường hợp biên. |
| Assertion phụ thuộc vào chi tiết nội bộ | Refactor làm test hỏng dù hành vi vẫn đúng | Xác nhận kết quả quan sát được qua giao diện công khai. |

## 11. Checklist cho bước Red

Trước khi chuyển sang Green, hãy tự kiểm tra:

- [ ] Yêu cầu và expected có nguồn rõ ràng, đã được xác nhận.
- [ ] Tên kiểm thử mô tả hành vi và điều kiện cụ thể.
- [ ] Dữ liệu đầu vào thể hiện đúng tình huống cần kiểm tra.
- [ ] Assertion kiểm tra đúng giá trị, trạng thái hoặc ngoại lệ của hợp đồng.
- [ ] Kiểm thử đã biên dịch và chạy qua test engine.
- [ ] Thất bại xảy ra tại assertion dự kiến vì hành vi chưa được đáp ứng.
- [ ] Không sửa expected, nới assertion, bỏ test hoặc thay dữ liệu chỉ để có màu xanh.
- [ ] Các lỗi baseline hoặc lỗi môi trường được phân biệt rõ với thất bại mới.

Khi các điều kiện này đạt, Red cung cấp một mục tiêu triển khai cụ thể. Nếu một điều kiện chưa đạt, hãy làm rõ yêu cầu hoặc sửa cấu hình và fixture trước khi tiếp tục.

## 12. Bài tập thực hành

Một hệ thống có quy tắc: khách hàng hạng `GOLD` được giảm 15% khi đơn hàng từ 500.000 đồng; khách hàng hạng `STANDARD` không được giảm. Tổng tiền âm không hợp lệ. Giả sử chính sách không giới hạn mức giảm và dùng các giá trị chia hết cho 20 để không phát sinh làm tròn.

Hãy thực hiện:

1. Viết bảng expected cho khách hàng `GOLD` ở mức 499.999, 500.000 và 500.020 đồng; viết thêm một trường hợp `STANDARD` có tổng tiền lớn hơn ngưỡng.
2. Viết kiểm thử tham số bằng JUnit Jupiter để bảo vệ các kết quả đó.
3. Tạo một triển khai ban đầu luôn trả về 0, chạy kiểm thử và ghi nhận chính xác những trường hợp thất bại.
4. Thử viết lại expected thành actual hoặc thay `assertEquals` bằng `assertTrue(discount >= 0)`. Giải thích vì sao cách làm này không còn bảo vệ chính sách.
5. Khôi phục expected đúng, triển khai quy tắc để các ca đạt và bổ sung kiểm thử từ chối tổng tiền âm.

Kết quả cần có là một bộ kiểm thử mà mỗi expected đều truy ngược được về quy tắc nghiệp vụ, và một lần Red có thể giải thích được bằng hành vi còn thiếu.

## Kết luận

Trong bước Red, giữ expected đúng là điều kiện để kiểm thử trở thành tiêu chuẩn đáng tin cậy cho hành vi cần xây dựng. Khi assertion thất bại, hãy xác minh yêu cầu, dữ liệu và nguyên nhân trong mã; chỉ thay đổi expected khi có quyết định nghiệp vụ mới. Bằng cách giữ assertion chính xác, kiểm tra trường hợp biên và phân biệt lỗi hành vi với lỗi môi trường, nhóm có thể bước sang Green với mục tiêu rõ ràng và duy trì giá trị của bộ kiểm thử trong các lần Refactor tiếp theo.
