# Giữ kiểm thử như ví dụ sử dụng có thể đọc và bảo trì

Trong Test-Driven Development (TDD), kiểm thử được viết trước để mô tả hành vi mong đợi, dẫn dắt phần mã tối thiểu và bảo vệ hành vi khi refactor. Vì vậy, một bộ kiểm thử tốt còn đóng vai trò như tài liệu sử dụng có thể chạy được: người đọc nhìn vào tên kiểm thử, dữ liệu đầu vào và kết quả mong đợi là hiểu thành phần được dùng như thế nào.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, kỹ năng viết kiểm thử JUnit dễ đọc và dễ bảo trì giúp nhóm nhận phản hồi nhanh, hiểu rõ hợp đồng của mã và thay đổi thiết kế an toàn. Kiểm thử cần đủ cụ thể để phát hiện lỗi, đồng thời đủ tập trung để không trở thành gánh nặng mỗi khi cấu trúc bên trong thay đổi.

## Kiểm thử như một ví dụ sử dụng

Mã sản phẩm cho biết hệ thống được cài đặt ra sao. Kiểm thử tốt cho biết một thành phần được mong đợi sử dụng như thế nào. Ví dụ, tên `calculatesDiscountForEligibleMember` cùng đầu vào và kết quả cụ thể diễn đạt rõ một quy tắc hơn tên chung chung như `testCalculate`.

Một kiểm thử có giá trị thường trả lời được ba câu hỏi:

- **Ngữ cảnh nào đang được chuẩn bị?** Dữ liệu và trạng thái nào có liên quan đến hành vi?
- **Hành động nào đang được thực hiện?** Người dùng hoặc thành phần gọi đang yêu cầu điều gì?
- **Kết quả nào phải quan sát được?** Giá trị trả về, trạng thái được lưu hoặc tương tác ở ranh giới nào chứng minh hành vi đúng?

Khi kiểm thử trả lời được các câu hỏi này, nó giúp người mới hiểu API, giúp người review kiểm tra yêu cầu và giúp người bảo trì biết thay đổi nào có thể phá vỡ hợp đồng. Kiểm thử không cần mô tả từng dòng mã hay giải thích những điều đã hiển nhiên từ tên biến.

## Tổ chức một kiểm thử với Arrange–Act–Assert

Một cấu trúc phổ biến là **Arrange–Act–Assert (AAA)**:

1. **Arrange – chuẩn bị:** tạo đối tượng, dữ liệu và phụ thuộc cần thiết.
2. **Act – thực hiện:** gọi hành động đang được kiểm thử.
3. **Assert – xác nhận:** kiểm tra kết quả hoặc hiệu ứng có ý nghĩa.

Ví dụ, giả sử cửa hàng giảm 10% cho thành viên đủ điều kiện khi giá trị đơn hàng đạt ít nhất 500.000 đồng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    @Test
    void appliesMemberDiscountAtMinimumEligibleSubtotal() {
        // Arrange
        var calculator = new DiscountCalculator();
        int subtotal = 500_000;
        boolean member = true;

        // Act
        int discount = calculator.discountFor(subtotal, member);

        // Assert
        assertEquals(50_000, discount);
    }
}
```

Các đoạn AAA không nhất thiết phải có chú thích nếu cấu trúc đã rõ. Điều quan trọng là người đọc nhận ra dữ liệu nào tạo nên ngữ cảnh, lời gọi nào là hành động chính và assertion nào mô tả kết quả. Với kiểm thử ngắn, tách dòng và đặt tên biến rõ ràng thường đủ.

Nếu phần Arrange dài hơn phần Act và Assert rất nhiều, hãy xem xét nguyên nhân. Có thể đối tượng cần quá nhiều phụ thuộc, dữ liệu thử nghiệm quá phức tạp hoặc fixture đang che giấu một cấu trúc khó hiểu. Có thể dùng factory hoặc builder dành riêng cho kiểm thử, nhưng phải giữ cho các thuộc tính quan trọng của tình huống vẫn nhìn thấy được.

## Đặt tên kiểm thử theo hành vi

Tên kiểm thử là phần đầu tiên người đọc nhìn thấy khi một test thất bại. Tên nên mô tả hành vi và điều kiện quan trọng, tránh mô tả cách triển khai hoặc dùng tên quá rộng.

| Tên kém rõ | Tên mô tả hành vi tốt hơn | Lý do |
| --- | --- | --- |
| `testDiscount()` | `appliesMemberDiscountAtMinimumEligibleSubtotal()` | Nêu rõ loại khách hàng và điều kiện biên |
| `testEmpty()` | `rejectsEmptyCart()` | Nêu hành vi được mong đợi |
| `testSave()` | `storesOrderAfterSuccessfulValidation()` | Nêu kết quả và điều kiện |
| `testException()` | `rejectsNegativeQuantity()` | Nêu đầu vào gây lỗi |

Có nhiều quy ước đặt tên hợp lệ. Một số nhóm dùng dạng `should...when...`, một số dùng `given...when...then...`, số khác dùng câu mô tả tự nhiên với `@DisplayName`. Hãy chọn một quy ước thống nhất trong dự án và giữ tên ngắn nhưng có thông tin. Không cần lặp lại tên lớp trong từng phương thức kiểm thử nếu tên lớp đã cung cấp ngữ cảnh.

Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.DisplayName;

class CartTest {
    @Test
    @DisplayName("Giỏ hàng mới được tạo ở trạng thái rỗng")
    void startsEmpty() {
        var cart = new Cart();

        assertTrue(cart.isEmpty());
    }
}
```

Tên phương thức vẫn có thể dùng tiếng Anh theo quy ước mã nguồn, trong khi `@DisplayName` cung cấp câu mô tả thân thiện với nhóm. Điều quan trọng là tên không hứa một hành vi mà phần assertion không thực sự kiểm tra.

## Mỗi kiểm thử nên tập trung vào một hành vi

Một kiểm thử nên có một lý do chính để thất bại. Nếu một phương thức kiểm thử kiểm tra tính giá, gửi email, lưu cơ sở dữ liệu và định dạng báo cáo, khi nó thất bại sẽ khó biết hợp đồng nào bị vi phạm. Chia tình huống thành các kiểm thử tập trung giúp báo cáo lỗi chỉ ra vấn đề nhanh hơn.

“Một hành vi” không nhất thiết tương đương một assertion. Một hành vi có thể có nhiều kết quả cần xác nhận. Ví dụ, khi đặt đơn thành công, kiểm thử có thể xác nhận đơn được lưu với tổng tiền đúng và biên nhận được yêu cầu gửi. Các assertion này cùng mô tả một ca sử dụng. Ngược lại, không nên gom thêm các trường hợp không liên quan chỉ vì chúng dùng chung một đối tượng.

Tránh viết một kiểm thử lớn có nhiều nhánh điều kiện bên trong. Nếu cần xác nhận các quy tắc khác nhau, tách thành các kiểm thử có tên riêng. Khi dùng `assertAll`, nhóm các assertion có liên quan để JUnit báo cáo tất cả lỗi trong cùng một tình huống:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrderSummaryTest {
    @Test
    void exposesExpectedSummaryForCompletedOrder() {
        var summary = new OrderSummary("ORD-42", 290_000, "COMPLETED");

        assertAll(
                () -> assertEquals("ORD-42", summary.orderNumber()),
                () -> assertEquals(290_000, summary.total()),
                () -> assertEquals("COMPLETED", summary.status())
        );
    }
}
```

Chỉ nhóm các assertion khi chúng thuộc cùng một hợp đồng. `assertAll` không phải cách để biến nhiều kịch bản độc lập thành một kiểm thử khó đọc.

## Chọn dữ liệu kiểm thử có ý nghĩa

Dữ liệu kiểm thử là một phần của câu chuyện. Các giá trị như `1`, `2` hoặc `100` có thể hợp lệ nhưng không tự giải thích vì sao chúng được chọn. Dùng dữ liệu đại diện cho miền nghiệp vụ, đặt tên cho các giá trị có ý nghĩa và làm nổi bật trường hợp biên.

Ví dụ, với chính sách giảm giá ở ngưỡng 500.000 đồng, các trường hợp quan trọng gồm:

- `499_999`: ngay dưới ngưỡng, không được giảm.
- `500_000`: đúng ngưỡng, được giảm.
- `500_001`: ngay trên ngưỡng, được giảm.
- Khách không phải thành viên: không được giảm dù đạt ngưỡng.
- Giá trị âm: bị từ chối nếu hợp đồng quy định tổng tiền không thể âm.

JUnit 5 hỗ trợ kiểm thử tham số hóa để diễn đạt nhiều dữ liệu cùng kiểm tra một quy tắc. Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountCalculatorBoundaryTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest(name = "subtotal {0} produces discount {1}")
    @CsvSource({
            "499999, 0",
            "500000, 50000",
            "500001, 50000"
    })
    void appliesDiscountAtAndAboveMinimumSubtotal(int subtotal, int expected) {
        assertEquals(expected, calculator.discountFor(subtotal, true));
    }
}
```

Kiểm thử tham số hóa phù hợp khi các dữ liệu là những ví dụ của cùng một quy tắc và có cùng cách xác nhận. Nếu mỗi trường hợp có ý nghĩa hoặc hành vi khác nhau, hãy tạo các phương thức kiểm thử riêng với tên cụ thể. Tránh một bảng dữ liệu quá dài khiến người đọc không hiểu từng hàng đại diện cho điều gì.

Đối với dữ liệu phức tạp, có thể dùng phương thức tạo đối tượng thử nghiệm hoặc builder. Tuy nhiên, các thuộc tính quyết định hành vi cần xuất hiện rõ trong kiểm thử. Ví dụ `anOrder().withStatus(PAID).withTotal(500_000).build()` có thể dễ đọc hơn constructor nhiều tham số, nhưng nếu builder tự điền các giá trị mặc định quan trọng, người đọc có thể bỏ sót điều kiện thực sự đang được kiểm tra.

## Dùng fixture và helper mà không che khuất ý định

**Test fixture** là dữ liệu và đối tượng được chuẩn bị để phục vụ kiểm thử. Fixture có thể được tạo trong từng phương thức, bằng phương thức trợ giúp hoặc bằng vòng đời của JUnit như `@BeforeEach`. Chọn cách đơn giản nhất giúp người đọc thấy rõ ngữ cảnh của tình huống.

Ví dụ, một phương thức trợ giúp có thể giảm lặp khi nhiều kiểm thử cần cùng một đối tượng hợp lệ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrderTest {
    private Order aValidOrder() {
        return new Order("ORD-42", "buyer@example.test", 290_000);
    }

    @Test
    void exposesItsNumber() {
        var order = aValidOrder();

        assertEquals("ORD-42", order.number());
    }
}
```

Helper nên có tên nói rõ dữ liệu mà nó tạo ra, ví dụ `aValidOrder()` hoặc `anOrderWithExpiredPayment()`. Tránh tên chung chung như `setup()` hoặc `createData()` khi chúng không nói được trạng thái tạo ra.

JUnit 5 cung cấp `@BeforeEach` để chạy phần chuẩn bị trước mỗi kiểm thử. Dùng nó cho fixture chung thực sự cần thiết:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private DiscountCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new DiscountCalculator();
    }

    @Test
    void givesNoDiscountToNonMember() {
        assertEquals(0, calculator.discountFor(600_000, false));
    }
}
```

Không nên đưa mọi dữ liệu vào `@BeforeEach` nếu mỗi kiểm thử cần một ngữ cảnh khác nhau. Khi đọc một kiểm thử, người đọc không nên phải mở nhiều helper hoặc lớp cha để tìm giá trị quyết định kết quả. Chuẩn bị riêng trong phương thức thường tốt hơn khi nó làm rõ điều kiện của kịch bản.

Một quy tắc thực tế là chỉ trừu tượng hóa phần lặp khi abstraction làm ý định rõ hơn. Lặp một dòng tạo đối tượng thường ít gây hại hơn một helper tổng quát có nhiều tham số và nhiều nhánh ẩn.

## Kiểm tra hành vi thay vì chi tiết triển khai

Kiểm thử bền vững tập trung vào hợp đồng mà người gọi có thể quan sát: giá trị trả về, trạng thái công khai hoặc tương tác với hệ thống bên ngoài có ý nghĩa. Tránh phụ thuộc vào phương thức private, tên biến, số lần gọi một hàm nội bộ hoặc thứ tự thực thi không thuộc hợp đồng.

Ví dụ, nếu mục tiêu là xác nhận một đơn hàng được lưu, hãy kiểm tra dữ liệu qua repository fake hoặc truy vấn trạng thái được cung cấp. Không cần kiểm tra `PlaceOrderService` đã gọi một phương thức trợ giúp tên `buildOrder()` hay chưa. Nếu sau này nhóm đổi tên hoặc gộp phương thức đó, hành vi bên ngoài vẫn giữ nguyên và kiểm thử không nên thất bại.

Mock hữu ích khi tương tác là một phần hợp đồng, chẳng hạn một cổng thanh toán phải nhận yêu cầu thu tiền với đúng mã đơn và số tiền. Mock trở nên có hại khi xác minh mọi lời gọi nội bộ chỉ để phản chiếu cấu trúc hiện tại. Hãy cân nhắc theo thứ tự:

- Dùng đối tượng thật nếu nó nhẹ, xác định và không cần hạ tầng.
- Dùng fake hoặc stub nếu cần cung cấp dữ liệu thay thế hoặc mô phỏng một phụ thuộc.
- Dùng mock để xác minh một tương tác ở ranh giới có ý nghĩa.
- Dùng integration test khi cần xác nhận adapter hoạt động với cơ sở dữ liệu, mạng hoặc framework thật.

Tên test double nên diễn đạt vai trò trong kịch bản, chẳng hạn `InMemoryOrderRepository` hoặc `RecordingPaymentGateway`. Tên `Mock1` hoặc `FakeService` không giúp người đọc hiểu đối tượng thay thế hành vi nào.

## Cô lập kiểm thử và tránh trạng thái dùng chung

Mỗi kiểm thử cần có thể chạy độc lập và cho kết quả giống nhau khi chạy riêng, chạy cả lớp hoặc chạy theo thứ tự khác. Nếu một kiểm thử phụ thuộc vào dữ liệu do kiểm thử trước tạo ra, bộ kiểm thử sẽ chập chờn và khó điều tra.

Để giữ tính độc lập:

- Tạo trạng thái mới cho mỗi kiểm thử bằng `@BeforeEach` hoặc fixture cục bộ.
- Không dựa vào thứ tự thực thi kiểm thử.
- Không dùng chung đối tượng mutable hoặc dữ liệu tĩnh có thể bị thay đổi giữa các test.
- Thay thời gian, số ngẫu nhiên, mạng và hệ thống tệp bằng phụ thuộc có thể kiểm soát khi kiểm thử unit.
- Dọn dẹp tài nguyên được tạo ra, đặc biệt khi dùng cơ sở dữ liệu, tệp hoặc container kiểm thử.
- Không gọi dịch vụ thật bên ngoài trong unit test; kiểm tra tích hợp ở mức phù hợp với môi trường kiểm thử.

Tránh `Thread.sleep()` để chờ một hành động xảy ra. Thời gian chờ làm kiểm thử chậm và phụ thuộc môi trường. Với logic thời gian, đưa `Clock` vào thành phần để có thể cấp một thời điểm cố định trong kiểm thử. Với xử lý bất đồng bộ, dùng cơ chế chờ có điều kiện và timeout rõ ràng ở kiểm thử tích hợp thay vì giả định thời gian hoàn tất.

## Chọn assertion rõ ràng

Assertion là bằng chứng cho thấy hành vi đạt mong đợi. Một kiểm thử có thể chạy hết mà không phát hiện lỗi nếu assertion kiểm tra sai giá trị, quá lỏng hoặc chỉ xác nhận một điều không có ý nghĩa.

Một số hướng dẫn:

- Dùng assertion cụ thể như `assertEquals`, `assertTrue`, `assertNull` hoặc `assertThrows` để thể hiện điều kiện cần kiểm tra.
- Đặt expected và actual theo đúng thứ tự API của JUnit, thường là `assertEquals(expected, actual)`.
- Khi kiểm tra ngoại lệ, xác nhận đúng loại ngoại lệ và nếu cần, kiểm tra thông tin quan trọng trong thông báo.
- Không chỉ kiểm tra đối tượng khác `null` nếu hợp đồng yêu cầu các trường cụ thể phải có giá trị.
- Không dùng một assertion rộng để che khuất khác biệt quan trọng, ví dụ so sánh chuỗi JSON thô khi thứ tự thuộc tính không có ý nghĩa.
- Thêm thông điệp assertion khi nó giúp giải thích một giá trị khó hiểu hoặc một trường hợp tham số hóa.

Ví dụ kiểm tra ngoại lệ trong JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class QuantityTest {
    @Test
    void rejectsZeroQuantity() {
        var exception = assertThrows(IllegalArgumentException.class,
                () -> new CartLine(100, 0));

        assertEquals("quantity must be positive", exception.getMessage());
    }
}
```

Chỉ kiểm tra thông báo ngoại lệ khi nội dung đó thuộc hợp đồng cần ổn định; nếu không, kiểm tra loại ngoại lệ có thể đủ và ít làm kiểm thử dễ vỡ hơn.

## Sắp xếp bộ kiểm thử theo hành vi và phạm vi

Thông thường, tên lớp kiểm thử tương ứng với thành phần hoặc khái niệm được kiểm tra, ví dụ `DiscountCalculatorTest` cho `DiscountCalculator`. Nhóm kiểm thử theo hành vi hoặc quy tắc nghiệp vụ thay vì sao chép cấu trúc từng phương thức private của lớp sản phẩm.

Với một lớp có nhiều nhóm hành vi, JUnit 5 `@Nested` có thể gom các tình huống liên quan:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Nested
    class EligibleMember {
        @Test
        void receivesDiscountAtThreshold() {
            assertEquals(50_000, calculator.discountFor(500_000, true));
        }
    }

    @Nested
    class NonMember {
        @Test
        void receivesNoDiscount() {
            assertEquals(0, calculator.discountFor(600_000, false));
        }
    }
}
```

`@Nested` hữu ích khi nhóm có ngữ cảnh chung rõ ràng. Không nên tạo nhiều tầng lồng nhau khiến đường dẫn tên test dài hoặc buộc người đọc phải mở nhiều lớp để hiểu một trường hợp. Với một vài kiểm thử đơn giản, một lớp phẳng dễ đọc hơn.

Phân biệt mục tiêu của các mức kiểm thử:

| Mức kiểm thử | Câu hỏi chính | Đặc điểm cấu trúc |
| --- | --- | --- |
| Unit test | Quy tắc hoặc thành phần nhỏ có hành xử đúng không? | Nhanh, độc lập, ít phụ thuộc bên ngoài |
| Integration test | Các thành phần hoặc adapter có phối hợp đúng qua ranh giới thật không? | Dùng hạ tầng kiểm thử được kiểm soát, có thiết lập và dọn dẹp rõ |
| End-to-end test | Luồng quan trọng của hệ thống có hoạt động từ đầu đến cuối không? | Bao phủ rộng, số lượng thường ít hơn, dữ liệu và môi trường cần quản lý chặt |

Tên, cấu trúc và fixture của từng mức nên phản ánh phạm vi đó. Đừng biến unit test thành integration test chỉ vì khởi tạo toàn bộ framework cho thuận tiện. Ngược lại, đừng giả lập mọi thứ trong integration test đến mức không còn kiểm tra được ranh giới tích hợp.

## Các kiểu cấu trúc làm kiểm thử khó bảo trì

### Kiểm thử quá dài và nhiều mục tiêu

Một test dài có thể đang kiểm tra cả một quy trình lớn hoặc chuẩn bị quá nhiều dữ liệu. Hãy tách theo hành vi quan sát được, dùng helper có tên rõ ràng và giữ hành động chính dễ nhận ra.

### Helper tổng quát có quá nhiều tham số

Helper như `createObject(a, b, c, flag1, flag2, mode)` buộc người đọc nhớ ý nghĩa vị trí từng tham số. Dùng builder với tên trường rõ ràng hoặc một số factory cụ thể theo kịch bản. Không tạo DSL kiểm thử riêng nếu nó khó hiểu hơn API sản phẩm.

### Assertion không gắn với tên test

Nếu tên nói “từ chối số lượng âm” nhưng assertion chỉ xác nhận đối tượng được tạo, kiểm thử không mô tả đúng hợp đồng. Hãy để tên, hành động và assertion cùng nói về một hành vi.

### Phụ thuộc vào thời gian hoặc môi trường

Kiểm thử dùng ngày hiện tại, dịch vụ mạng hoặc thư mục dùng chung có thể chạy khác nhau trên máy cá nhân và CI. Tiêm `Clock`, cung cấp dữ liệu xác định và dùng môi trường kiểm thử cô lập.

### Kiểm thử chi tiết nội bộ

Kiểm thử gọi phương thức private qua reflection hoặc xác minh thứ tự mọi lời gọi nội bộ thường làm refactor trở nên đắt đỏ. Kiểm tra qua API công khai hoặc hợp đồng ở ranh giới phù hợp.

### Dùng chung fixture quá rộng

Fixture toàn cục có nhiều thuộc tính và được mọi test sửa đổi khiến mỗi test phụ thuộc vào trạng thái khó thấy. Tạo fixture nhỏ theo kịch bản, bất biến khi có thể và chỉ chia sẻ phần thực sự ổn định.

## Refactor kiểm thử trong chu trình TDD

Kiểm thử cũng là mã và cần được refactor. Trong chu trình Red–Green–Refactor, sau khi kiểm thử xanh, hãy cải thiện cả mã sản phẩm lẫn mã kiểm thử khi điều đó làm cấu trúc rõ hơn. Có thể đổi tên test, gom dữ liệu lặp, tạo helper hoặc thay fixture mà không đổi ý nghĩa hành vi được xác nhận.

Một cách làm an toàn:

1. Viết một kiểm thử cho hành vi nhỏ và chạy để quan sát trạng thái Red.
2. Viết mã tối thiểu để kiểm thử chuyển sang Green.
3. Chạy toàn bộ kiểm thử liên quan để có đường cơ sở ổn định.
4. Refactor cấu trúc sản phẩm hoặc kiểm thử từng thay đổi nhỏ.
5. Chạy lại kiểm thử sau mỗi lần refactor; nếu lỗi xuất hiện, xác định liệu hợp đồng thay đổi ngoài ý muốn hay kiểm thử đang phụ thuộc chi tiết triển khai.

Khi refactor kiểm thử, không xóa assertion chỉ vì nó gây khó khăn cho thay đổi. Trước tiên hãy xác định assertion đó bảo vệ hợp đồng nào. Nếu hợp đồng vẫn quan trọng, viết lại kiểm thử ở mức hành vi phù hợp. Nếu assertion chỉ kiểm tra một chi tiết nội bộ không còn cần thiết, có thể loại bỏ sau khi xác nhận những hành vi quan trọng vẫn được bảo vệ ở nơi khác.

## Quy trình review chất lượng kiểm thử

Khi review một thay đổi có thêm hoặc sửa kiểm thử, có thể dùng các câu hỏi sau:

- Tên test có nêu rõ hành vi và điều kiện quan trọng không?
- Dữ liệu chuẩn bị có làm rõ tình huống hay ẩn đi điều kiện quyết định kết quả?
- Người đọc có nhận ra Arrange, Act và Assert không?
- Assertion có kiểm tra đúng kết quả hoặc tương tác thuộc hợp đồng không?
- Kiểm thử có bao phủ trường hợp biên và trường hợp lỗi liên quan không?
- Test có thể chạy độc lập, xác định và không phụ thuộc thứ tự không?
- Test double có thay thế đúng ranh giới và có tên diễn đạt đúng vai trò không?
- Việc đổi cấu trúc nội bộ mà giữ hành vi có làm kiểm thử thất bại không? Nếu có, sự phụ thuộc đó có thực sự thuộc hợp đồng không?
- Thời gian chạy và thiết lập môi trường có phù hợp với mức kiểm thử không?

Không cần đạt mọi tiêu chí bằng cách thêm thật nhiều test. Mục tiêu là một tập kiểm thử vừa đủ, dễ hiểu và có khả năng phát hiện những thay đổi làm sai hành vi. Coverage có thể cho biết phần mã nào chưa được thực thi, nhưng không cho biết assertion có tốt hay ví dụ có diễn đạt đúng yêu cầu hay không.

## Lộ trình thực hành

Người học có thể phát triển kỹ năng tổ chức kiểm thử qua các bài tập tăng dần:

| Giai đoạn | Bài tập | Kết quả cần đạt |
| --- | --- | --- |
| 1. Viết test đơn giản | Viết test cho hàm tính phí hoặc chuyển đổi đơn vị bằng AAA | Tên test rõ; đầu vào và expected dễ hiểu |
| 2. Diễn đạt trường hợp biên | Thêm giá trị ngay dưới, tại và ngay trên ngưỡng; dùng `@ParameterizedTest` khi phù hợp | Mỗi dữ liệu đại diện cho một quy tắc được giải thích rõ |
| 3. Tổ chức fixture | Tạo helper hoặc builder cho đối tượng phức tạp | Helper có tên theo ngữ cảnh; điều kiện quan trọng vẫn hiển thị |
| 4. Kiểm thử phụ thuộc | Dùng fake repository hoặc mock ở ranh giới bên ngoài | Test tập trung vào hành vi và không gọi dịch vụ thật |
| 5. Tổ chức test suite | Nhóm theo hành vi, dùng `@Nested` nếu giúp đọc rõ hơn | Tìm được test liên quan từ tên lớp và tên phương thức |
| 6. Bảo trì và review | Refactor test, chạy độc lập và cả suite, xem xét lỗi chập chờn | Test vẫn ổn định, dễ hiểu và bảo vệ hợp đồng sau thay đổi |

Một kiểm thử tốt là ví dụ ngắn, chính xác và có thể chạy được về cách sử dụng thành phần. Khi người đọc có thể hiểu điều kiện, hành động và kết quả mà không phải lần theo nhiều lớp helper, bộ kiểm thử sẽ hỗ trợ cả phát triển hằng ngày lẫn bảo trì lâu dài. Trong TDD, chất lượng đó giúp mỗi vòng Red–Green–Refactor đưa ra phản hồi đáng tin cậy và giữ cho thiết kế có thể thay đổi.
