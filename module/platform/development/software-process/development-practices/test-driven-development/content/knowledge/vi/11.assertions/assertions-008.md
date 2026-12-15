# Phát hiện assertion yếu, điều kiện quá rộng và kiểm thử luôn xanh

Trong chương **Assertion** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, assertion là phần xác nhận kết quả thực tế có đáp ứng hành vi đã mô tả hay không. Một kiểm thử có thể được phát hiện và chạy thành công nhưng vẫn bảo vệ rất ít nếu assertion chỉ kiểm tra điều kiện quá dễ thỏa mãn. Tệ hơn, kiểm thử có thể luôn xanh vì không thực sự thực thi hành vi cần kiểm tra, bỏ qua lỗi hoặc không chạy đến assertion.

Trong Test-Driven Development (TDD), một kiểm thử tốt cần làm được hai việc: thành công khi hệ thống đáp ứng hợp đồng và thất bại khi hành vi quan trọng bị làm sai. Vì vậy, cần xem xét assertion dựa trên điều nó chứng minh, không chỉ dựa vào việc JUnit hiển thị màu xanh.

## Assertion phải xác nhận hợp đồng quan sát được

Một assertion tốt xuất phát từ yêu cầu nghiệp vụ. Nó xác định kết quả mong đợi đủ chính xác để phân biệt hành vi đúng với hành vi sai có thể xảy ra.

Giả sử quy tắc đã được thống nhất: đơn hàng từ 100.000 đồng trở lên được giảm 10%; đơn hàng thấp hơn không được giảm. Với đơn hàng 100.000 đồng, kết quả mong đợi là 10.000 đồng.

Một kiểm thử xác nhận chính xác kết quả:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    @Test
    void calculatesTenPercentDiscountAtThreshold() {
        DiscountCalculator calculator = new DiscountCalculator();

        int discount = calculator.discountFor(100_000);

        assertEquals(10_000, discount);
    }
}
~~~

Assertion so sánh giá trị mong đợi với giá trị thực tế. Nếu phương thức trả về 0, 1.000 hoặc 100.000, kiểm thử đều thất bại. Nó xác nhận trực tiếp quy tắc về mức giảm.

Một assertion yếu hơn có thể là:

~~~java
assertTrue(discount > 0);
~~~

Kiểm thử này vẫn xanh nếu phương thức chỉ trả về 1 đồng. Nó chứng minh có một khoản giảm dương, nhưng không chứng minh khoản giảm bằng 10% giá trị đơn hàng. Khi yêu cầu đã xác định một giá trị cụ thể, hãy kiểm tra đúng giá trị đó.

## Nhận diện assertion yếu

Assertion yếu thường kiểm tra một điều kiện đúng trong nhiều tình huống, kể cả khi hành vi quan trọng bị sai. Những mẫu dưới đây thường tạo cảm giác có kiểm thử nhưng không bảo vệ đủ hợp đồng.

### Chỉ kiểm tra khác null

Ví dụ:

~~~java
Order order = orderService.createOrder(request);

assertNotNull(order);
~~~

Kiểm thử chỉ chứng minh phương thức trả về một tham chiếu khác null. Nó vẫn xanh nếu mã đơn hàng sai, tổng tiền sai, trạng thái sai hoặc thiếu dòng sản phẩm.

Nếu hợp đồng yêu cầu đơn hàng được tạo với một số thuộc tính cụ thể, hãy xác nhận những thuộc tính đó:

~~~java
assertNotNull(order);
assertEquals("ORDER-100", order.id());
assertEquals(OrderStatus.CREATED, order.status());
assertEquals(2, order.lines().size());
assertEquals(150_000, order.total());
~~~

Không cần kiểm tra mọi trường nội bộ. Chọn những thuộc tính thể hiện hành vi mà caller cần dựa vào. Nếu mã định danh được sinh tự động và không có giá trị cố định trong yêu cầu, có thể kiểm tra định dạng hoặc tính duy nhất theo hợp đồng thay vì đoán một giá trị cụ thể.

### Kiểm tra điều kiện quá rộng

Ví dụ:

~~~java
assertTrue(result.contains("paid"));
~~~

Điều kiện này cũng đúng với chuỗi "unpaid" vì nó chứa phần "paid". Assertion đã kiểm tra một dấu vết văn bản quá rộng, không xác nhận trạng thái thực sự.

Nếu kết quả có trạng thái kiểu enum, hãy kiểm tra giá trị đó:

~~~java
assertEquals(PaymentStatus.PAID, result.status());
~~~

Nếu hợp đồng yêu cầu một thông điệp chính xác, hãy so sánh toàn bộ thông điệp. Nếu chỉ yêu cầu thông điệp có một phần nội dung ổn định, kiểm tra phần đó nhưng phải chọn chuỗi đủ đặc trưng để không khớp nhầm trường hợp sai.

### Chỉ kiểm tra một phần danh sách

Ví dụ:

~~~java
assertTrue(actualItems.contains(expectedItem));
~~~

Assertion này vẫn xanh nếu danh sách chứa thêm phần tử không được phép, chứa phần tử trùng hoặc có thứ tự sai. Nếu hợp đồng yêu cầu toàn bộ danh sách phải đúng, hãy so sánh toàn bộ:

~~~java
assertEquals(expectedItems, actualItems);
~~~

Hoặc dùng assertion phù hợp với kiểu dữ liệu và quy tắc thứ tự. Với tập hợp không có thứ tự, so sánh theo ngữ nghĩa tập hợp; với danh sách có thứ tự, phải xác nhận cả nội dung lẫn thứ tự.

### Dùng khoảng sai số quá rộng

Với số thực, JUnit hỗ trợ delta:

~~~java
assertEquals(expected, actual, delta);
~~~

Delta cần phản ánh độ chính xác được quy định. Nếu mức giảm mong đợi là 10.000 và delta được đặt thành 10.000, kết quả 0 có thể vẫn được chấp nhận. Khoảng quá rộng làm mất ý nghĩa của assertion.

Với tiền tệ, ưu tiên biểu diễn bằng kiểu chính xác như BigDecimal hoặc đơn vị tiền nhỏ nhất dưới dạng số nguyên theo quy tắc của hệ thống. Nếu phải dùng số thực, chọn delta theo yêu cầu đo lường thực tế và giải thích được vì sao dung sai đó phù hợp.

## Điều kiện quá rộng trong kiểm thử

Điều kiện quá rộng không chỉ nằm trong assertion. Nó còn có thể xuất hiện trong nhánh điều khiển, bộ lọc, matcher hoặc cách chọn ngoại lệ. Khi kiểm thử chỉ xác nhận một điều kiện chung, nhiều lỗi cụ thể có thể lọt qua.

### Dùng điều kiện tồn tại thay vì kiểm tra chính xác

Ví dụ:

~~~java
assertTrue(results.size() > 0);
~~~

Điều kiện này cho phép trả về một kết quả, mười kết quả hoặc hàng trăm kết quả. Nếu yêu cầu là chỉ trả về hai sản phẩm phù hợp, hãy xác nhận số lượng và nội dung:

~~~java
assertEquals(2, results.size());
assertEquals(
    List.of("Notebook", "Pen"),
    results.stream().map(Product::name).toList()
);
~~~

Nếu thứ tự không phải một phần của hợp đồng, hãy chuẩn hóa hoặc so sánh theo tập hợp, nhưng vẫn xác nhận chính xác các phần tử được phép.

### Đặt assertion trong nhánh có thể không chạy

Ví dụ:

~~~java
@Test
void returnsExpectedStatus() {
    Response response = client.call();

    if (response != null) {
        assertEquals(200, response.statusCode());
    }
}
~~~

Nếu response là null, kiểm thử vẫn kết thúc mà không chạy assertion. Đây là một kiểm thử có thể xanh dù điều kiện quan trọng chưa được kiểm tra.

Hãy xác nhận tiền điều kiện một cách rõ ràng rồi mới kiểm tra kết quả:

~~~java
@Test
void returnsExpectedStatus() {
    Response response = client.call();

    assertNotNull(response);
    assertEquals(200, response.statusCode());
}
~~~

Nếu null là kết quả hợp lệ theo hợp đồng, cần viết một kiểm thử riêng mô tả trường hợp đó. Không dùng nhánh điều kiện để vô tình bỏ qua assertion.

### Dùng matcher quá rộng

Với thư viện matcher, một kiểm tra như "có chứa chuỗi này" hoặc "lớn hơn 0" có thể phù hợp nếu đó chính là hợp đồng. Nhưng nếu yêu cầu xác định trạng thái hoặc giá trị chính xác, matcher rộng sẽ cho phép kết quả sai lọt qua.

Hãy đọc matcher như một câu tiếng Việt: “kiểm thử này chỉ yêu cầu điều gì đúng?” Nếu câu trả lời rộng hơn yêu cầu nghiệp vụ, cần siết điều kiện.

## Kiểm tra ngoại lệ đúng loại và đúng nguyên nhân

Một kiểm thử xác nhận ngoại lệ cũng có thể yếu. Ví dụ:

~~~java
assertThrows(RuntimeException.class, () -> service.reserve(10));
~~~

RuntimeException là lớp cha rộng. Kiểm thử vẫn xanh nếu phương thức ném NullPointerException do lỗi lập trình thay vì ngoại lệ nghiệp vụ báo không đủ hàng.

Nếu hợp đồng quy định thiếu hàng phải ném InsufficientStockException, hãy kiểm tra đúng loại:

~~~java
InsufficientStockException error = assertThrows(
    InsufficientStockException.class,
    () -> service.reserve(10)
);

assertEquals("Not enough stock", error.getMessage());
~~~

Chỉ kiểm tra thông điệp nếu nội dung đó là một phần của hợp đồng ổn định. Nếu thông điệp có thể thay đổi theo ngôn ngữ hoặc thiết kế, hãy kiểm tra mã lỗi hoặc dữ liệu có cấu trúc.

Cũng cần kiểm tra trạng thái sau khi thao tác thất bại. Việc ném đúng ngoại lệ chưa chứng minh đối tượng không bị thay đổi một phần:

~~~java
int availableBefore = stock.available();

assertThrows(
    InsufficientStockException.class,
    () -> stock.reserve(10)
);

assertEquals(availableBefore, stock.available());
~~~

Ví dụ này xác nhận thao tác bị từ chối không làm thay đổi số lượng còn lại.

## Dấu hiệu của kiểm thử luôn xanh

Một kiểm thử luôn xanh (always-green test) là kiểm thử không phát hiện được lỗi trong hành vi mà nó được cho là đang bảo vệ. Nó có thể xanh vì assertion quá yếu, không chạy, bị bỏ qua hoặc không gọi đúng mã cần kiểm tra.

### Không có assertion có ý nghĩa

Ví dụ:

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    calculator.discountFor(100_000);
}
~~~

Phương thức được gọi nhưng không có kết quả nào được xác nhận. Kiểm thử chỉ phát hiện một số lỗi thực thi như ngoại lệ không mong đợi. Nó không xác nhận mức giảm đúng.

Hãy lưu kết quả và so sánh với mong đợi:

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(10_000, calculator.discountFor(100_000));
}
~~~

### Nuốt ngoại lệ

Một anti-pattern nguy hiểm là bắt mọi ngoại lệ rồi bỏ qua:

~~~java
@Test
void createsOrder() {
    try {
        orderService.createOrder(request);
    } catch (Exception ignored) {
        // Không kiểm tra lỗi.
    }
}
~~~

Nếu phương thức thất bại, kiểm thử vẫn kết thúc bình thường và có thể được báo xanh. Hãy để ngoại lệ không mong đợi truyền ra ngoài để JUnit đánh dấu kiểm thử thất bại. Nếu ngoại lệ là kết quả được mong đợi, dùng assertThrows với đúng loại ngoại lệ.

### Gọi assertion trong điều kiện không thể đạt

Ví dụ:

~~~java
@Test
void checksOrderTotal() {
    Order order = orderService.createOrder(request);

    if (order.total() < 0) {
        assertEquals(150_000, order.total());
    }
}
~~~

Nếu tổng tiền bình thường không âm, nhánh assertion không chạy. Kiểm thử không xác nhận tổng tiền theo yêu cầu. Hãy kiểm tra trực tiếp giá trị:

~~~java
assertEquals(150_000, order.total());
~~~

### Đánh dấu bỏ qua hoặc dùng assumption không phù hợp

JUnit có các cơ chế như Disabled và Assumptions. Chúng hữu ích khi một kiểm thử thực sự không áp dụng trong môi trường cụ thể hoặc cần điều kiện tiên quyết. Tuy nhiên, kiểm thử bị disabled không chạy; kiểm thử bị assumption abort cũng không xác nhận hành vi.

Ví dụ:

~~~java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

@Disabled("Temporarily disabled")
@Test
void verifiesPayment() {
    // Kiểm thử chưa được thực thi.
}
~~~

Đừng xem một ca bị bỏ qua là bằng chứng kiểm thử thành công. Theo dõi số lượng passed, failed, skipped và aborted trong báo cáo. Nếu một kiểm thử thường xuyên bị bỏ qua, cần xác định điều kiện môi trường và cách khôi phục việc chạy nó.

Assumption nên được dùng cho điều kiện môi trường thực sự nằm ngoài phạm vi kiểm thử, chẳng hạn chỉ chạy kiểm thử tích hợp khi có endpoint thử nghiệm. Không dùng assumption để bỏ qua những đầu vào khiến mã hiện tại thất bại.

### Không gọi đúng đối tượng cần kiểm tra

Một kiểm thử có thể khởi tạo một mock hoặc fake rồi chỉ xác nhận chính dữ liệu mà nó vừa cấu hình, thay vì gọi mã sản phẩm. Khi đó, assertion có thể xanh nhưng hành vi thật chưa được thực thi.

Hãy lần theo đường đi của dữ liệu: đầu vào có được truyền vào đối tượng sản phẩm không? Phương thức cần kiểm tra có được gọi không? Kết quả assertion có đến từ đối tượng đó hay chỉ từ fixture đã tạo sẵn?

## Kiểm tra tương tác mock một cách cụ thể

Mock hữu ích khi tương tác với một phụ thuộc là một phần của hợp đồng. Nhưng xác nhận tương tác quá rộng có thể để lọt lỗi.

Ví dụ:

~~~java
verify(paymentGateway).charge(any());
~~~

Kiểm thử chỉ xác nhận có một lời gọi charge với bất kỳ đối số nào. Nó vẫn xanh nếu số tiền, mã đơn hàng hoặc loại tiền sai.

Nếu các giá trị là một phần của hợp đồng, hãy kiểm tra chúng:

~~~java
verify(paymentGateway).charge(
    eq(new Money(150_000, Currency.VND)),
    eq("ORDER-100")
);
~~~

Cú pháp matcher cụ thể tùy thư viện mock. Điều quan trọng là assertion xác nhận những dữ liệu mà hệ thống phải gửi đi, không chỉ xác nhận có một tương tác bất kỳ.

Không nên xác minh mọi lời gọi nội bộ. Nếu một chi tiết tương tác không ảnh hưởng đến hợp đồng quan sát được, kiểm tra nó có thể khiến test dễ vỡ khi refactor. Chỉ xác nhận tương tác có ý nghĩa nghiệp vụ hoặc cần thiết để chứng minh tác dụng phụ đã xảy ra đúng cách.

## Dùng JUnit 5 để làm assertion rõ và có thông tin

### So sánh giá trị với expected và actual

Trong JUnit, viết giá trị mong đợi trước và giá trị thực tế sau:

~~~java
assertEquals(expectedTotal, actualTotal);
~~~

Tên biến và thứ tự rõ ràng giúp thông báo thất bại dễ đọc. Với dữ liệu phức tạp, tạo expected object hoặc expected collection riêng thay vì viết biểu thức dài khó kiểm tra.

### Dùng assertAll cho nhiều thuộc tính cùng một hành vi

Khi một kết quả có nhiều thuộc tính cần xác nhận, assertAll giúp chạy tất cả assertion trong nhóm và báo các lỗi cùng lúc:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

assertAll(
    "created order",
    () -> assertEquals("ORDER-100", order.id()),
    () -> assertEquals(OrderStatus.CREATED, order.status()),
    () -> assertEquals(2, order.lines().size()),
    () -> assertEquals(150_000, order.total())
);
~~~

Các assertion trong nhóm cần cùng mô tả một kết quả có ý nghĩa. Không gom những kiểm tra không liên quan chỉ để giảm số phương thức kiểm thử.

### Dùng kiểm thử tham số cho các ví dụ cùng quy tắc

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountBoundaryTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "99999, 0",
        "100000, 10000",
        "150000, 15000"
    })
    void appliesDiscountRule(
        int subtotal,
        int expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(subtotal)
        );
    }
}
~~~

Mỗi hàng dữ liệu cần có kết quả mong đợi độc lập từ yêu cầu. Không tạo expected bằng cách gọi lại chính phương thức đang kiểm tra hoặc sao chép cùng một công thức triển khai, vì khi đó lỗi trong công thức có thể xuất hiện ở cả expected lẫn actual.

## Kiểm tra độ nhạy của bộ kiểm thử

Một bộ kiểm thử tốt cần thất bại khi hành vi quan trọng bị làm sai. Ngoài việc chạy kiểm thử trên mã hiện tại, có thể chủ động xem xét các thay đổi sai có khả năng xảy ra.

Với ví dụ giảm giá 10%, các thay đổi sai có thể gồm:

- Trả về 0 cho mọi đơn hàng.
- Tính 1% thay vì 10%.
- Áp dụng giảm giá cho đơn hàng thấp hơn ngưỡng.
- Chỉ giảm khi giá trị lớn hơn 100.000 thay vì lớn hơn hoặc bằng.
- Tính giảm giá trên một giá trị khác với subtotal.

Hãy tự hỏi từng thay đổi như vậy có làm ít nhất một kiểm thử thất bại không. Nếu tất cả vẫn xanh, bộ kiểm thử có thể thiếu ví dụ hoặc assertion chưa đủ chặt.

### Dùng mutation testing như một phép kiểm tra bổ sung

Mutation testing tạo ra các biến thể nhỏ có chủ đích trong mã, chẳng hạn thay toán tử lớn hơn hoặc bằng thành lớn hơn, đổi phép chia 10 thành chia 100 hoặc thay giá trị trả về. Một bộ kiểm thử nhạy cần phát hiện và làm thất bại các biến thể làm thay đổi hành vi được bảo vệ.

Mutation testing không thay thế việc đọc yêu cầu và thiết kế ca kiểm thử. Một mutant có thể tương đương về hành vi trong miền đầu vào hợp lệ, hoặc nằm ngoài phạm vi hợp đồng. Cần xem xét từng mutant còn sống để quyết định có cần bổ sung kiểm thử hay không.

Không nên tối ưu chỉ số mutation score bằng cách thêm assertion kiểm tra chi tiết triển khai. Mục tiêu là phát hiện thay đổi sai có ý nghĩa nghiệp vụ.

## Cách điều tra một kiểm thử luôn xanh đáng ngờ

Khi một kiểm thử vẫn xanh dù bạn nghi ngờ hành vi đang sai, hãy kiểm tra lần lượt:

1. **Xác nhận kiểm thử có được chạy:** xem báo cáo số lượng test, trạng thái skipped hoặc aborted và bộ lọc chạy.
2. **Xác nhận đúng mã được gọi:** kiểm tra đối tượng, phương thức, dependency injection và test double.
3. **Đọc assertion như một yêu cầu:** xác định chính xác điều kiện mà assertion cho phép.
4. **Tạo ví dụ sai có chủ đích:** chọn một kết quả sai nhưng có thể vẫn thỏa assertion hiện tại.
5. **Siết assertion:** so sánh giá trị, trạng thái, danh sách hoặc ngoại lệ đúng với hợp đồng.
6. **Kiểm tra trạng thái sau lỗi:** xác nhận thao tác bị từ chối không tạo tác dụng phụ ngoài ý muốn.
7. **Chạy lại các kiểm thử liên quan:** bảo đảm assertion mới không làm sai các hành vi đã xác nhận.

Nếu kiểm thử không chạy vì cấu hình, sửa discovery hoặc bộ lọc. Nếu kiểm thử bị bỏ qua, xem lại điều kiện disabled hoặc assumption. Nếu nó chạy nhưng assertion quá rộng, thay bằng điều kiện chính xác hơn. Nếu mock đang thay thế chính đối tượng cần kiểm tra, điều chỉnh cấu trúc test để thực thi mã sản phẩm thật.

## Phân biệt assertion chặt với assertion dễ vỡ

Assertion cần đủ chặt để phát hiện hành vi sai, nhưng không nên ràng buộc những chi tiết nội bộ không thuộc hợp đồng.

Ví dụ, nếu yêu cầu chỉ quy định kết quả cuối cùng là đơn hàng có trạng thái CREATED, kiểm thử không nên bắt buộc một phương thức nội bộ cụ thể được gọi đúng hai lần. Refactor có thể thay đổi số lần gọi mà không làm thay đổi hành vi.

Ngược lại, nếu hệ thống phải gửi đúng một yêu cầu thanh toán với số tiền và mã đơn hàng cụ thể, đó là tương tác có ý nghĩa và cần được xác nhận.

Hãy kiểm tra những gì caller hoặc hệ thống bên ngoài có thể quan sát và dựa vào. Đừng dùng assertion quá rộng đến mức chấp nhận hành vi sai; cũng đừng kiểm tra chi tiết triển khai đến mức mọi refactor đều làm test thất bại.

## Những lỗi thường gặp

- **Chỉ dùng assertNotNull:** đối tượng tồn tại nhưng dữ liệu bên trong có thể sai.
- **Dùng điều kiện lớn hơn 0 thay cho giá trị chính xác:** nhiều kết quả sai vẫn được chấp nhận.
- **Kiểm tra contains khi cần so sánh toàn bộ:** phần tử thừa hoặc sai thứ tự có thể lọt qua.
- **Bắt RuntimeException quá rộng:** lỗi lập trình không mong đợi có thể bị coi là kết quả hợp lệ.
- **Nuốt ngoại lệ:** kiểm thử kết thúc bình thường dù hành động thất bại.
- **Đặt assertion trong nhánh không chắc chạy:** test có thể không xác nhận điều gì.
- **Dùng assumption để bỏ qua lỗi sản phẩm:** ca bị abort không cung cấp bằng chứng hành vi.
- **Chỉ verify any():** tương tác xảy ra nhưng đối số có thể sai.
- **Không kiểm tra số test thực sự chạy:** build xanh có thể đi kèm không có test nào được phát hiện.
- **Không thử xem test có thất bại khi mã sai:** assertion yếu có thể tồn tại lâu mà không bị nhận ra.

## Danh sách rà soát assertion trước khi hoàn tất

- Assertion bắt nguồn từ yêu cầu hoặc hợp đồng đã xác nhận.
- Giá trị mong đợi đủ cụ thể để phân biệt kết quả đúng và sai.
- Điều kiện không rộng hơn mức cần thiết.
- Assertion chắc chắn được thực thi trong mọi lần chạy có liên quan.
- Không có ngoại lệ bị bắt rồi bỏ qua.
- Ngoại lệ được kiểm tra đúng loại và đúng điều kiện gây ra.
- Các kiểm thử bị disabled, skipped hoặc aborted được nhìn thấy trong báo cáo.
- Mock xác nhận đúng đối số khi tương tác là một phần của hợp đồng.
- Trạng thái sau thao tác thất bại được xác nhận khi có invariant liên quan.
- Có thể nêu một thay đổi sai có ý nghĩa mà kiểm thử sẽ phát hiện.
- Bộ chạy đã thực thi số lượng kiểm thử như mong đợi.

Một kiểm thử xanh chỉ có giá trị khi nó đã chạy và assertion thực sự phân biệt được hành vi đúng với hành vi sai. Hãy viết assertion từ hợp đồng, siết điều kiện quá rộng, kiểm tra đúng ngoại lệ và tương tác, đồng thời xác nhận các ca không bị bỏ qua. Trong TDD, một bộ kiểm thử nhạy sẽ tạo phản hồi đáng tin cậy ở bước Red, hỗ trợ triển khai tối thiểu ở bước Green và bảo vệ hành vi trong suốt quá trình Refactor.
