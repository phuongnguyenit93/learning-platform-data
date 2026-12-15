# Tổ chức ca kiểm thử theo Chuẩn bị–Thực hiện–Kiểm tra (AAA)

Trong Test-Driven Development (TDD), mỗi kiểm thử mô tả một hành vi mà phần mềm cần cung cấp. Cách tổ chức kiểm thử ảnh hưởng đến việc người đọc hiểu yêu cầu, xác định nguyên nhân khi test thất bại và thay đổi mã an toàn. Một cấu trúc phổ biến, dễ áp dụng với JUnit 5 là **Arrange–Act–Assert (AAA)**, hay **Chuẩn bị–Thực hiện–Kiểm tra**.

AAA chia một ca kiểm thử thành ba phần có mục đích rõ ràng: chuẩn bị điều kiện ban đầu, thực hiện hành động đang kiểm tra và xác nhận kết quả quan sát được. Cấu trúc này phù hợp với nhịp Red–Green–Refactor: test mới diễn đạt hành vi ở bước Red, mã tối thiểu đáp ứng test ở bước Green, rồi người phát triển có thể cải thiện cách tổ chức test và mã ở bước Refactor.

## 1. Ba phần của AAA

~~~text
+---------------------------+
| Arrange / Chuẩn bị        |
| Dữ liệu, trạng thái,      |
| đối tượng và phụ thuộc    |
+-------------+-------------+
              |
              v
+---------------------------+
| Act / Thực hiện           |
| Gọi hành vi cần kiểm tra  |
+-------------+-------------+
              |
              v
+---------------------------+
| Assert / Kiểm tra         |
| Đối chiếu kết quả thực tế |
| với kết quả mong đợi      |
+---------------------------+
~~~

- **Arrange (Chuẩn bị):** tạo dữ liệu đầu vào, trạng thái ban đầu, đối tượng cần kiểm tra và các phụ thuộc cần thiết.
- **Act (Thực hiện):** gọi hành vi công khai mà test đang xác nhận. Thông thường đây là một hành động nghiệp vụ chính.
- **Assert (Kiểm tra):** so sánh kết quả thực tế với kết quả mong đợi, kiểm tra trạng thái sau hành động hoặc tác động quan trọng theo hợp đồng.

Ví dụ đơn giản: chuẩn bị giá gốc 1.000 và mức giảm 10%, gọi hàm tính giá sau giảm, rồi xác nhận kết quả là 900. Người đọc có thể theo dõi test theo đúng trình tự của hành vi.

## 2. Arrange: chuẩn bị đúng điều kiện cần thiết

Arrange tạo bối cảnh để hành vi có thể được kiểm tra. Phần này thường gồm:

- Đầu vào của test, như chuỗi, số tiền, đơn hàng hoặc danh sách phần tử.
- Trạng thái ban đầu, như tài khoản đang hoạt động hoặc đơn hàng đang chờ thanh toán.
- Đối tượng cần kiểm tra (System Under Test – SUT).
- Phụ thuộc được thay thế hoặc cấu hình, như repository giả, stub cổng thanh toán hoặc đồng hồ cố định.

### Chỉ chuẩn bị những gì test cần

Fixture càng lớn thì người đọc càng khó biết điều kiện nào ảnh hưởng đến kết quả. Hãy tạo lượng dữ liệu tối thiểu để thể hiện tình huống. Nếu test kiểm tra phép tính giảm giá, thường chỉ cần giá gốc và tỷ lệ giảm; không cần tạo cả khách hàng, kho hàng và cổng thanh toán.

Ví dụ:

~~~java
@Test
void appliesTenPercentDiscount() {
    // Arrange
    PriceCalculator calculator = new PriceCalculator();
    int originalPrice = 1000;
    int discountPercent = 10;

    // Act
    int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);

    // Assert
    assertEquals(900, finalPrice);
}
~~~

Dữ liệu quan trọng được đặt ngay trong test nên người đọc biết vì sao kết quả mong đợi là 900.

### Dùng factory hoặc builder khi fixture lặp lại

Nếu nhiều test cần cùng một đối tượng hợp lệ có nhiều thuộc tính, có thể dùng factory hoặc test data builder. Tên helper nên mô tả tình huống, ví dụ OrderSamples.validOrder() hoặc OrderSamples.expiredOrder().

Tránh helper chung chung như createData(true, false, 3). Các cờ boolean không cho biết ý nghĩa dữ liệu và làm Arrange khó đọc. Nếu một thuộc tính là trọng tâm của test, hãy giữ giá trị đó ngay trong phương thức kiểm thử thay vì giấu nó trong helper.

### Chuẩn bị phụ thuộc có chủ đích

Khi test kiểm tra một service phụ thuộc vào repository hoặc dịch vụ bên ngoài, Arrange cần thiết lập phản hồi của phụ thuộc. Ví dụ, một stub cổng thanh toán có thể trả về kết quả chấp thuận để kiểm tra nhánh thành công. Mỗi test nên có cấu hình độc lập để kết quả không bị ảnh hưởng bởi test trước.

Không thay mọi phụ thuộc bằng mock theo thói quen. Dùng fake khi cần một triển khai đơn giản có thể hoạt động, stub khi chỉ cần một kết quả định trước và mock khi cần xác nhận một tương tác thuộc hợp đồng.

### Chọn vị trí setup

- Dùng dữ liệu trực tiếp trong test khi nó ngắn và giúp làm rõ tình huống.
- Dùng JUnit @BeforeEach cho đối tượng hoặc fixture cơ bản được nhiều test trong lớp dùng chung.
- Dùng factory/builder cho dữ liệu lặp lại có ý nghĩa nghiệp vụ.
- Chỉ dùng @BeforeAll cho tài nguyên dùng chung thực sự cần phạm vi lớp và có thể chia sẻ an toàn.

Nếu @BeforeEach tạo quá nhiều trạng thái, mỗi test sẽ khó nhận ra điều kiện riêng. Có thể giữ setup chung ở mức tối thiểu và bổ sung dữ liệu đặc thù trong từng test.

## 3. Act: thực hiện hành vi cần kiểm tra

Act là phần gọi hành vi đang được kiểm tra. Nên có một hành động nghiệp vụ chính để khi test thất bại, người đọc biết thao tác nào gây ra vấn đề.

Ví dụ:

~~~java
int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);
~~~

Không nên đưa nhiều kịch bản độc lập vào cùng phần Act:

~~~java
service.createOrder(order);
service.pay(order.id());
service.cancel(order.id());
service.refund(order.id());
~~~

Đoạn trên thực hiện nhiều hành vi khác nhau. Nếu assertion cuối cùng thất bại, khó xác định bước nào sai. Hãy tách thành các test riêng như tạo đơn hàng, thanh toán đơn hàng, hủy đơn hàng và hoàn tiền.

Một hành động có thể gọi nhiều phương thức nội bộ nếu chúng cùng tạo thành một thao tác công khai có ý nghĩa. Điều quan trọng là test kiểm tra một hành vi ở ranh giới phù hợp, không phải đếm số dòng trong Act.

### Lưu kết quả từ Act

Với phương thức trả về giá trị, gán kết quả vào biến có tên rõ ràng rồi kiểm tra ở Assert:

~~~java
OrderResult result = orderService.submit(order);
assertEquals(OrderStatus.SUBMITTED, result.status());
~~~

Cách này giúp tách hành động khỏi khẳng định. Với hành động không trả về giá trị, chẳng hạn cập nhật trạng thái hoặc phát sự kiện, Assert có thể truy vấn trạng thái công khai hoặc xác nhận tác động qua một test double.

## 4. Assert: xác nhận kết quả có ý nghĩa

Assert là phần so sánh điều xảy ra với điều yêu cầu. Assertion cần đủ cụ thể để phát hiện kết quả sai và đủ ổn định để không gắn với chi tiết triển khai không liên quan.

JUnit 5 cung cấp nhiều assertion thường dùng:

| Mục đích | Assertion | Ý nghĩa |
|---|---|---|
| So sánh giá trị | assertEquals(expected, actual) | Kết quả bằng giá trị mong đợi |
| Kiểm tra điều kiện | assertTrue(condition) / assertFalse(condition) | Điều kiện đúng hoặc sai |
| Kiểm tra null | assertNull(actual) / assertNotNull(actual) | Kết quả có hoặc không có giá trị |
| Kiểm tra ngoại lệ | assertThrows(Type.class, executable) | Hành động ném đúng loại ngoại lệ |
| Kiểm tra nhiều thuộc tính | assertAll(...) | Chạy nhiều khẳng định độc lập trên cùng kết quả |
| So sánh collection | assertIterableEquals(expected, actual) | Nội dung và thứ tự phần tử tương ứng |

Ví dụ kiểm tra lỗi đầu vào:

~~~java
@Test
void rejectsNegativePrice() {
    // Arrange
    PriceCalculator calculator = new PriceCalculator();
    int invalidPrice = -1;

    // Act + Assert
    assertThrows(IllegalArgumentException.class,
        () -> calculator.applyDiscount(invalidPrice, 10));
}
~~~

Trong test kiểm tra ngoại lệ, hành động được đặt bên trong assertThrows vì chính việc thực hiện hành động là điều cần xác nhận. Đây vẫn là cấu trúc AAA: chuẩn bị dữ liệu, thực hiện trong assertion và kiểm tra loại ngoại lệ.

### Kiểm tra kết quả thay vì chi tiết nội bộ

Nếu yêu cầu là giá sau giảm bằng 900, hãy kiểm tra giá trị 900. Không nên kiểm tra một phương thức private được gọi bao nhiêu lần hoặc biến nội bộ có giá trị gì, trừ khi tương tác đó là một phần của hợp đồng quan sát được.

Assertion quá yếu cũng làm giảm giá trị của test. Chỉ kiểm tra kết quả khác null có thể bỏ sót một đối tượng chứa trạng thái sai. Hãy xác nhận những thuộc tính mà người dùng hoặc thành phần gọi thực sự cần.

### Kiểm tra nhiều thuộc tính của cùng một kết quả

Khi một hành động trả về đối tượng có nhiều thuộc tính liên quan, assertAll giúp báo cáo tất cả sai khác trong một lần chạy:

~~~java
assertAll(
    () -> assertEquals(OrderStatus.SUBMITTED, result.status()),
    () -> assertEquals(120000, result.total()),
    () -> assertEquals("customer-10", result.customerId())
);
~~~

Các assertion này cùng mô tả kết quả của một lần gửi đơn hàng. Nếu mỗi khẳng định cần một hành động hoặc trạng thái ban đầu khác nhau, hãy tách chúng thành các test riêng.

## 5. Một lớp kiểm thử JUnit 5 hoàn chỉnh theo AAA

Ví dụ dưới đây nhóm các hành vi tính giá theo cùng một lớp. Mỗi test có phần Arrange, Act và Assert rõ ràng:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void appliesTenPercentDiscount() {
        // Arrange
        int originalPrice = 1000;
        int discountPercent = 10;

        // Act
        int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);

        // Assert
        assertEquals(900, finalPrice);
    }

    @Test
    void keepsPriceWhenDiscountIsZero() {
        // Arrange
        int originalPrice = 1000;
        int discountPercent = 0;

        // Act
        int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);

        // Assert
        assertEquals(1000, finalPrice);
    }

    @Test
    void rejectsDiscountAboveOneHundredPercent() {
        // Arrange
        int originalPrice = 1000;
        int invalidDiscount = 101;

        // Act + Assert
        assertThrows(IllegalArgumentException.class,
            () -> calculator.applyDiscount(originalPrice, invalidDiscount));
    }
}
~~~

PriceCalculator là thành phần minh họa. Ví dụ cho thấy mỗi test có một mục tiêu và dữ liệu riêng; trường hợp ngoại lệ dùng assertThrows để kết hợp phần thực hiện với kiểm tra lỗi.

## 6. AAA với kiểm thử tham số

Khi nhiều bộ dữ liệu xác nhận cùng một quy tắc, @ParameterizedTest giúp giữ cấu trúc Arrange–Act–Assert nhất quán mà không lặp nhiều phương thức gần giống nhau.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorParameterizedTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @ParameterizedTest
    @CsvSource({
        "1000, 0, 1000",
        "1000, 10, 900",
        "1000, 100, 0"
    })
    void calculatesFinalPrice(int originalPrice, int percent, int expectedPrice) {
        // Arrange: các tham số là dữ liệu của tình huống hiện tại.

        // Act
        int actualPrice = calculator.applyDiscount(originalPrice, percent);

        // Assert
        assertEquals(expectedPrice, actualPrice);
    }
}
~~~

Mỗi dòng dữ liệu tạo một lần thực thi test với cùng cấu trúc. Chỉ dùng parameterized test khi các trường hợp có cùng hành vi cần xác nhận. Nếu một trường hợp cần kiểm tra ngoại lệ hoặc tác động phụ khác, test riêng thường dễ đọc hơn.

## 7. Nhóm ngữ cảnh bằng @Nested nhưng vẫn giữ AAA trong từng test

@Nested của JUnit 5 giúp nhóm test theo bối cảnh, ví dụ đầu vào hợp lệ và đầu vào không hợp lệ. Mỗi phương thức bên trong vẫn tuân theo AAA:

~~~java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorContextTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Nested
    class WithValidInput {
        @Test
        void calculatesDiscountedPrice() {
            // Arrange
            int price = 1000;
            int percent = 10;

            // Act
            int result = calculator.applyDiscount(price, percent);

            // Assert
            assertEquals(900, result);
        }
    }

    @Nested
    class WithInvalidInput {
        @Test
        void rejectsNegativePrice() {
            // Arrange
            int price = -1;

            // Act + Assert
            assertThrows(IllegalArgumentException.class,
                () -> calculator.applyDiscount(price, 10));
        }
    }
}
~~~

Tên lớp lồng nhau bổ sung bối cảnh chung, còn dữ liệu cụ thể vẫn nằm trong từng test. Không cần tạo nhiều cấp lồng nhau nếu chúng không làm rõ điều kiện.

## 8. Những lỗi tổ chức AAA thường gặp

| Vấn đề | Vì sao gây khó khăn | Cách cải thiện |
|---|---|---|
| Arrange tạo quá nhiều dữ liệu | Khó biết dữ liệu nào ảnh hưởng đến kết quả | Chỉ tạo fixture tối thiểu |
| Setup ẩn trong helper chung chung | Điều kiện test không còn nhìn thấy | Dùng factory có tên theo tình huống hoặc đưa dữ liệu về test |
| Act có nhiều hành động độc lập | Khó xác định bước gây lỗi | Tách theo hành vi cần kiểm tra |
| Assert chỉ kiểm tra kết quả quá chung | Có thể bỏ sót trạng thái sai | Kiểm tra giá trị và tác động thuộc hợp đồng |
| Assertion kiểm tra chi tiết nội bộ | Test dễ hỏng khi refactor | Kiểm tra hành vi quan sát được |
| Một test chứa nhiều kịch bản | Lỗi ở một phần làm che khuất phần khác | Tách test hoặc dùng parameterized test khi cùng quy tắc |
| Dùng trạng thái chung giữa các test | Kết quả phụ thuộc thứ tự chạy | Mỗi test tự chuẩn bị dữ liệu và dọn tài nguyên của mình |

### Không ép mọi test phải có ba khối tách biệt bằng hình thức

AAA là cách tổ chức tư duy, không phải yêu cầu phải có ba vùng mã dài bằng nhau hoặc ba chú thích trong mọi phương thức. Test ngắn có thể viết trực tiếp:

~~~java
@Test
void returnsZeroForFullDiscount() {
    assertEquals(0, calculator.applyDiscount(1000, 100));
}
~~~

Ở đây Arrange là các giá trị đầu vào, Act là lời gọi hàm trong assertion và Assert là phép so sánh. Nếu việc tách biến hoặc thêm chú thích không làm test rõ hơn, có thể giữ cách viết ngắn.

## 9. Duy trì AAA trong chu trình Red–Green–Refactor

AAA giúp từng vòng TDD có cấu trúc ổn định:

1. **Red:** viết test với Arrange thể hiện điều kiện, Act gọi API mong muốn và Assert xác nhận hành vi chưa được đáp ứng. Chạy test để chắc chắn nó thất bại vì đúng lý do.
2. **Green:** triển khai lượng mã tối thiểu để assertion thành công. Chạy test mới và các test liên quan.
3. **Refactor:** cải thiện mã sản phẩm hoặc cấu trúc test. Giữ nguyên ý nghĩa của Arrange, Act và Assert; chạy lại test để xác nhận hành vi được bảo toàn.

Nếu một test trở nên khó viết vì phần Arrange quá phức tạp, đó có thể là dấu hiệu fixture hoặc API đang khó sử dụng. Nếu Act cần gọi nhiều thao tác không liên quan, có thể thành phần đang gánh quá nhiều trách nhiệm. Nếu Assert phải kiểm tra nhiều chi tiết nội bộ, hãy xem lại ranh giới hành vi cần xác nhận.

## 10. Checklist trước khi hoàn thành một ca kiểm thử

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Arrange có thể hiện rõ điều kiện ban đầu không? | Dữ liệu tối thiểu và có ý nghĩa |
| Phụ thuộc có được chuẩn bị ổn định không? | Stub, fake hoặc mock được dùng đúng mục đích |
| Act có tập trung vào một hành vi không? | Một thao tác nghiệp vụ chính, dễ nhận ra |
| Assert có kiểm tra đúng hợp đồng không? | Expected cụ thể, không phụ thuộc chi tiết nội bộ |
| Tên test có nói rõ tình huống không? | Người đọc hiểu điều kiện và kết quả mong đợi |
| Test có thể chạy độc lập không? | Không cần test khác tạo dữ liệu trước |
| Test có thể đọc nhanh không? | Không có setup ẩn hoặc nhiều hành động không liên quan |

Một ca kiểm thử AAA tốt giúp người đọc đi từ điều kiện ban đầu đến hành động rồi đến kết quả mà không phải suy luận qua nhiều lớp mã. Hãy dùng Arrange để làm rõ bối cảnh, Act để xác định hành vi và Assert để ghi lại hợp đồng có thể kiểm chứng. Khi cấu trúc này được duy trì qua các vòng Red–Green–Refactor, bộ kiểm thử trở thành tài liệu sống về hành vi của phần mềm và cung cấp phản hồi đáng tin cậy cho mỗi thay đổi.