# Sinh dữ liệu, thu nhỏ đầu vào lỗi và lưu ví dụ hồi quy

Một test tốt cần dữ liệu đủ đa dạng để làm lộ lỗi, nhưng cũng phải dễ tái lập khi lỗi xuất hiện. Nếu mọi test chỉ dùng một vài fixture cố định, nhiều trường hợp biên có thể bị bỏ sót. Nếu dùng dữ liệu ngẫu nhiên mà không lưu seed và đầu vào gây lỗi, nhóm có thể không tái hiện được failure. Nếu đầu vào lỗi quá lớn hoặc có nhiều trường không liên quan, việc tìm nguyên nhân sẽ mất thời gian.

Trong Test-Driven Development (TDD), sinh dữ liệu, thu nhỏ đầu vào lỗi và lưu ví dụ hồi quy bổ sung cho nhau:

- **Sinh dữ liệu (test data generation):** tạo nhiều đầu vào có cấu trúc và phân bố được kiểm soát để kiểm tra các quy tắc.
- **Thu nhỏ đầu vào (shrinking):** tìm một đầu vào nhỏ hơn nhưng vẫn làm lộ cùng lỗi, giúp hiểu nguyên nhân.
- **Lưu ví dụ hồi quy (regression example):** giữ lại đầu vào tối thiểu và hành vi mong đợi để lỗi không quay lại.

Bài này hướng dẫn kết hợp fixture có chủ đích, generator xác định, property-based testing, kiểm thử tổ hợp, shrinking và delta debugging. Các ví dụ dùng Java, JUnit Jupiter và jqwik. Có thể áp dụng cùng nguyên tắc với framework property-based của ngôn ngữ khác.

## 1. Vì sao cần sinh dữ liệu có chủ đích?

Một unit test thông thường thường dùng vài đầu vào cụ thể:

~~~java
@Test
void calculatesOrderTotal() {
    Order order = new Order();
    order.addLine("SKU-1", 2, new BigDecimal("10.00"));

    assertEquals(
        new BigDecimal("20.00"),
        order.total()
    );
}
~~~

Test này dễ đọc và hữu ích, nhưng chỉ kiểm tra một trường hợp. Nó chưa trả lời:

- Nếu số lượng là 1 hoặc rất lớn thì sao?
- Nếu đơn hàng có nhiều dòng thì sao?
- Nếu giá bằng 0 hoặc có phần thập phân ở biên thì sao?
- Nếu danh sách rỗng thì sao?
- Nếu các dòng có giá trị rất khác nhau thì sao?
- Nếu tổng tiền gần giới hạn kiểu dữ liệu thì sao?

Sinh dữ liệu có chủ đích giúp mở rộng phạm vi đầu vào mà không phải viết thủ công hàng trăm test giống nhau. Tuy nhiên, mục tiêu không phải tạo thật nhiều dữ liệu ngẫu nhiên. Mỗi generator cần phản ánh cấu trúc, bất biến và miền giá trị của bài toán.

Một chiến lược hữu ích kết hợp ba nhóm:

1. **Ví dụ cố định:** các trường hợp quan trọng, biên và lỗi đã biết.
2. **Dữ liệu sinh theo quy tắc:** nhiều đầu vào hợp lệ hoặc không hợp lệ có kiểm soát.
3. **Dữ liệu ngẫu nhiên có thể tái lập:** khám phá các tổ hợp ít hiển nhiên và giữ được seed khi failure xuất hiện.

## 2. Phân biệt fixture, factory, builder và generator

Các kỹ thuật tạo dữ liệu kiểm thử có mục đích khác nhau:

| Kỹ thuật | Mục đích | Khi phù hợp |
|---|---|---|
| Fixture cố định | Một ví dụ rõ ràng với giá trị cụ thể | Test nghiệp vụ quan trọng, regression test |
| Test data factory | Tạo object với giá trị mặc định hợp lệ | Nhiều test cần cùng cấu trúc dữ liệu |
| Builder | Cho phép thay đổi một số thuộc tính theo ý định | Object có nhiều field hoặc quan hệ |
| Generator | Tạo nhiều giá trị theo miền hoặc quy tắc | Property-based, boundary và combinatorial testing |
| Random generator | Khám phá nhiều tổ hợp đầu vào | Fuzzing hoặc property test có seed |
| Corpus | Lưu các đầu vào đã phát hiện lỗi | Regression, parser và protocol testing |

Factory và builder không nên che giấu dữ liệu quan trọng. Ví dụ, nếu test đang kiểm tra giới hạn số lượng, hãy để quantity hiển thị ngay trong test thay vì nhận một giá trị mặc định khó tìm trong helper.

Ví dụ builder đơn giản:

~~~java
final class OrderBuilder {

    private String customerId = "customer-1";
    private final List<OrderLine> lines = new ArrayList<>();

    OrderBuilder withCustomer(String customerId) {
        this.customerId = customerId;
        return this;
    }

    OrderBuilder withLine(String sku, int quantity, BigDecimal price) {
        lines.add(new OrderLine(sku, quantity, price));
        return this;
    }

    Order build() {
        Order order = new Order(customerId);
        lines.forEach(order::addLine);
        return order;
    }
}
~~~

Sử dụng:

~~~java
Order order = new OrderBuilder()
    .withCustomer("customer-42")
    .withLine("SKU-A", 2, new BigDecimal("12.50"))
    .build();
~~~

Giá trị mặc định trong builder cần hợp lệ và dễ nhận biết. Nếu test cần kiểm tra khách hàng không tồn tại, hãy chỉ rõ dữ liệu đó trong test thay vì để factory tự chọn một ID đặc biệt.

## 3. Xác định miền dữ liệu trước khi viết generator

Trước khi sinh dữ liệu, hãy xác định miền đầu vào:

- Kiểu dữ liệu và giới hạn biểu diễn.
- Giá trị bắt buộc, giá trị tùy chọn và giá trị null.
- Bất biến giữa các trường.
- Quan hệ giữa các đối tượng.
- Các điều kiện biên.
- Những tổ hợp không hợp lệ.
- Những giá trị cần được chuẩn hóa trước khi xử lý.

Ví dụ cho một dòng đơn hàng:

| Thuộc tính | Miền hợp lệ | Trường hợp cần kiểm tra |
|---|---|---|
| SKU | Chuỗi không rỗng, tối đa 50 ký tự | Rỗng, khoảng trắng, đúng 50, dài 51 |
| Quantity | Số nguyên từ 1 đến 10.000 | 0, -1, 1, 10.000, 10.001 |
| Unit price | BigDecimal không âm, scale tối đa 2 | 0, 0.01, nhiều chữ số thập phân, giá rất lớn |
| Customer ID | Mã khách hàng hợp lệ | Null, rỗng, không tồn tại |
| Lines | Danh sách theo quy tắc đơn hàng | Rỗng, một dòng, nhiều dòng, trùng SKU |

Generator hợp lệ nên tạo dữ liệu thỏa bất biến. Generator không hợp lệ nên tạo dữ liệu vi phạm có chủ đích. Tránh một generator chung tạo mọi giá trị rồi lọc phần lớn bằng điều kiện filter, vì nó có thể sinh rất ít dữ liệu hữu ích và khiến shrinking khó tìm đầu vào nhỏ hơn.

## 4. Tạo dữ liệu biên trước khi dùng ngẫu nhiên

Giá trị biên thường có xác suất làm lộ lỗi cao hơn dữ liệu ngẫu nhiên phân bố đều. Với giới hạn 1..100, các giá trị nên có gồm:

- 0: ngay dưới miền hợp lệ.
- 1: biên hợp lệ thấp nhất.
- 2: sát biên thấp.
- 99: sát biên cao.
- 100: biên hợp lệ cao nhất.
- 101: ngay trên miền hợp lệ.

Với chuỗi có giới hạn 50 ký tự, hãy kiểm tra 0, 1, 49, 50 và 51 ký tự. Với thời gian, kiểm tra ngay trước, đúng tại và ngay sau deadline. Với số tiền, kiểm tra giá trị 0, giá trị nhỏ nhất theo đơn vị tiền và giá trị gần precision tối đa.

JUnit @ValueSource phù hợp với tập giá trị biên nhỏ, rõ:

~~~java
@ParameterizedTest
@ValueSource(ints = {0, -1, -100})
void rejectsNonPositiveQuantity(int quantity) {
    assertThrows(
        IllegalArgumentException.class,
        () -> new OrderLine("SKU-1", quantity, new BigDecimal("1.00"))
    );
}
~~~

Property-based testing không thay thế các ví dụ biên có tên. Giữ những trường hợp biên quan trọng thành test tường minh để người đọc biết chính sách đang được bảo vệ.

## 5. Dùng JUnit parameterized test khi tập dữ liệu đã biết

Nếu tập trường hợp hữu hạn và có ý nghĩa rõ, @CsvSource, @MethodSource hoặc @EnumSource thường đơn giản hơn một property framework.

~~~java
@ParameterizedTest(name = "quantity={0}, expected={1}")
@CsvSource({
    "1, true",
    "2, true",
    "10000, true",
    "0, false",
    "-1, false",
    "10001, false"
})
void validatesQuantity(int quantity, boolean expected) {
    assertEquals(expected, QuantityRules.isValid(quantity));
}
~~~

Dùng @MethodSource khi mỗi trường hợp có object phức tạp hoặc nhiều field:

~~~java
static Stream<Arguments> invalidOrderLines() {
    return Stream.of(
        Arguments.of("", 1, new BigDecimal("1.00")),
        Arguments.of("SKU-1", 0, new BigDecimal("1.00")),
        Arguments.of("SKU-1", 1, new BigDecimal("-0.01"))
    );
}

@ParameterizedTest
@MethodSource("invalidOrderLines")
void rejectsInvalidOrderLine(
    String sku,
    int quantity,
    BigDecimal price
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> new OrderLine(sku, quantity, price)
    );
}
~~~

Tập dữ liệu tường minh có ưu điểm là dễ review và không phụ thuộc seed. Khi không gian đầu vào lớn hoặc có nhiều thuộc tính kết hợp, property-based testing phù hợp hơn.

## 6. Property-based testing kiểm tra quy tắc thay vì một ví dụ

Property-based testing mô tả một thuộc tính phải đúng với nhiều đầu vào. Thay vì nói “với số lượng 2 và giá 10 thì tổng là 20”, test diễn đạt một quy tắc tổng quát như:

- Tổng đơn hàng không âm nếu mọi dòng có giá không âm.
- Thêm một dòng có giá trị dương không làm tổng giảm.
- Sắp xếp lại các dòng không làm thay đổi tổng.
- Tổng của danh sách rỗng bằng 0.
- Mã hóa rồi giải mã một giá trị hợp lệ phải thu lại giá trị tương đương.

Framework sẽ tạo nhiều đầu vào để tìm phản ví dụ. Khi phát hiện failure, framework có thể thử thu nhỏ đầu vào để tạo ví dụ dễ hiểu hơn.

Một thư viện Java phổ biến là jqwik, tích hợp với JUnit Platform. Ví dụ dependency Maven (phiên bản cần được quản lý theo chuẩn dự án):

~~~xml
<dependency>
    <groupId>net.jqwik</groupId>
    <artifactId>jqwik</artifactId>
    <scope>test</scope>
</dependency>
~~~

Nếu dự án dùng Maven BOM hoặc dependency management, hãy khai báo phiên bản tại nơi quản lý tập trung. Cần bảo đảm Surefire/Failsafe và JUnit Platform được cấu hình tương thích với phiên bản jqwik của dự án.

Ví dụ property test:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Arbitraries;

class QuantityProperties {

    @Property(tries = 500)
    void positiveQuantityIsAccepted(
        @ForAll("positiveQuantities") int quantity
    ) {
        assertTrue(QuantityRules.isValid(quantity));
    }

    @Provide
    Arbitrary<Integer> positiveQuantities() {
        return Arbitraries.integers().between(1, 10_000);
    }
}
~~~

Generator ở đây chỉ tạo miền hợp lệ. Property kiểm tra rằng mọi giá trị trong miền đó được quy tắc chấp nhận.

## 7. Tạo generator hợp lệ có cấu trúc

Khi object có nhiều thuộc tính, hãy tạo generator cho từng phần rồi kết hợp chúng. Ví dụ record dữ liệu đơn hàng:

~~~java
record OrderData(
    String customerId,
    List<LineData> lines
) {}

record LineData(
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}
~~~

Generator cho một dòng hàng:

~~~java
@Provide
Arbitrary<LineData> validLines() {
    Arbitrary<String> skus =
        Arbitraries.strings()
            .withCharRange('A', 'Z')
            .numeric()
            .ofMinLength(4)
            .ofMaxLength(12);

    Arbitrary<Integer> quantities =
        Arbitraries.integers().between(1, 10_000);

    Arbitrary<BigDecimal> prices =
        Arbitraries.longs()
            .between(0, 100_000_000)
            .map(cents -> BigDecimal.valueOf(cents, 2));

    return Combinators.combine(skus, quantities, prices)
        .as(LineData::new);
}
~~~

Generator đơn hàng kết hợp customer ID và danh sách dòng:

~~~java
@Provide
Arbitrary<OrderData> validOrders() {
    Arbitrary<String> customerIds =
        Arbitraries.strings()
            .withCharRange('a', 'z')
            .numeric()
            .ofMinLength(5)
            .ofMaxLength(12);

    Arbitrary<List<LineData>> lines =
        validLines().list()
            .ofMinSize(1)
            .ofMaxSize(20);

    return Combinators.combine(customerIds, lines)
        .as(OrderData::new);
}
~~~

Các generator con nên được kiểm tra riêng nếu có logic phức tạp. Nếu SKU phải duy nhất trong một đơn hàng, generator danh sách hiện tại chưa bảo đảm điều đó. Hãy dùng cấu trúc tạo danh sách không trùng hoặc chuẩn hóa sau khi sinh, thay vì giả định xác suất trùng là thấp.

Không để generator âm thầm tạo object không hợp lệ nếu property đang kiểm tra hành vi trên dữ liệu hợp lệ. Với dữ liệu không hợp lệ, tạo generator riêng và đặt tên thể hiện điều kiện vi phạm.

## 8. Viết property có ý nghĩa nghiệp vụ

Một property tốt có ba phần:

1. **Tiền điều kiện:** miền dữ liệu mà quy tắc áp dụng.
2. **Hành động:** gọi hành vi production cần kiểm tra.
3. **Thuộc tính:** điều phải luôn đúng sau hành động.

Ví dụ, nếu thứ tự các dòng hàng không ảnh hưởng tổng tiền:

~~~java
@Property(tries = 300)
void orderTotalDoesNotDependOnLineOrder(
    @ForAll("validLineLists") List<LineData> lines
) {
    Order first = orderFrom(lines);

    List<LineData> reversed = new ArrayList<>(lines);
    Collections.reverse(reversed);
    Order second = orderFrom(reversed);

    assertEquals(first.total(), second.total());
}
~~~

Property khác: tổng đơn hàng không âm:

~~~java
@Property(tries = 300)
void totalIsNeverNegativeForNonNegativePrices(
    @ForAll("validOrders") OrderData data
) {
    Order order = orderFrom(data);

    assertTrue(order.total().signum() >= 0);
}
~~~

Đừng viết property chỉ lặp lại implementation. Ví dụ, nếu implementation tính tổng bằng sum, test cũng tính expected bằng chính helper sum của production thì hai bên có thể cùng sai. Expected hoặc invariant cần được xác định độc lập.

Một property nên đủ tổng quát để phát hiện nhiều lỗi nhưng không mơ hồ. Nếu một thuộc tính có nhiều điều kiện, chia thành các property nhỏ để failure dễ chẩn đoán.

## 9. Chọn phân bố dữ liệu, không chỉ chọn khoảng min/max

Generator có thể tạo giá trị trong một khoảng nhưng vẫn bỏ sót cấu trúc quan trọng. Ví dụ, random integer đều từ 1 đến 1.000.000 ít khi chọn đúng 1, 2, 999.999 hoặc 1.000.000. Một số generator có thể ưu tiên giá trị nhỏ để tăng khả năng thu nhỏ; dù vậy, nhóm vẫn nên kiểm tra phân bố và đưa biên vào rõ ràng.

Các cách tạo phân bố:

- Chọn một trong các lớp giá trị: biên thấp, giá trị thường, biên cao.
- Sinh danh sách có độ dài từ 0 đến giới hạn.
- Sinh chuỗi chứa ký tự ASCII, Unicode, dấu cách và ký tự đặc biệt theo nhóm.
- Sinh ngày trước, đúng và sau mốc.
- Sinh số thập phân với scale khác nhau.
- Sinh trạng thái từ enum và kết hợp với lệnh.
- Sinh object hợp lệ trước, sau đó biến đổi đúng một thuộc tính để tạo object không hợp lệ.

Ví dụ generator ưu tiên giá trị biên và giá trị thường:

~~~java
@Provide
Arbitrary<Integer> quantitiesWithBoundaries() {
    Arbitrary<Integer> boundaries =
        Arbitraries.of(1, 2, 9_999, 10_000);

    Arbitrary<Integer> ordinary =
        Arbitraries.integers().between(1, 10_000);

    return Arbitraries.oneOf(boundaries, ordinary);
}
~~~

Cách này giúp các giá trị biên xuất hiện thường xuyên hơn trong các lần thử. Tuy nhiên, vẫn cần test riêng có tên cho từng quy tắc biên quan trọng.

## 10. Tạo dữ liệu không hợp lệ bằng cách vi phạm một quy tắc

Khi kiểm tra validation, đừng tạo dữ liệu lỗi một cách tùy tiện. Nếu một object có 10 thuộc tính, generator tạo cả 10 thuộc tính sai sẽ khó xác định validation nào đang được kiểm tra.

Một cách tốt là:

1. Tạo object hợp lệ.
2. Chọn một thuộc tính cần kiểm tra.
3. Thay đổi đúng thuộc tính đó để vi phạm quy tắc.
4. Giữ các thuộc tính khác hợp lệ.
5. Xác minh lỗi hoặc kết quả từ chối cụ thể.

Ví dụ:

~~~java
@Property
void rejectsQuantityZero(
    @ForAll("validSkus") String sku,
    @ForAll("validPrices") BigDecimal price
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> new OrderLine(sku, 0, price)
    );
}
~~~

Với nhiều quy tắc, tạo một provider cho mỗi lớp lỗi:

- SKU null hoặc rỗng.
- Quantity bằng 0 hoặc âm.
- Price âm.
- Price vượt scale.
- Customer không tồn tại.
- Danh sách dòng hàng rỗng nếu không được phép.

Điều này giúp test xác định được lỗi thuộc quy tắc nào và tránh assertion bị thỏa mãn bởi một lỗi validation khác xảy ra trước.

## 11. Shrinking là gì?

Khi property-based test tìm thấy đầu vào làm property thất bại, framework thường thử tạo các đầu vào nhỏ hơn nhưng vẫn giữ failure. Quá trình đó gọi là **shrinking**.

Ví dụ, một lỗi tổng tiền chỉ xuất hiện với đơn hàng có 18 dòng, một SKU dài, số lượng lớn và nhiều giá trị thập phân. Sau shrinking, framework có thể tìm được một trường hợp ngắn hơn như:

- Chỉ còn 2 dòng hàng.
- Số lượng giảm còn 1 và 2.
- SKU được rút gọn.
- Giá trị tiền nhỏ hơn.
- Một số field trở về giá trị mặc định.

Đầu vào nhỏ giúp người phát triển nhận ra nguyên nhân, chẳng hạn lỗi chỉ xuất hiện khi tổng có phần lẻ hoặc khi hai dòng có cùng SKU.

Shrinking không đơn giản là xóa dữ liệu tùy ý. Đầu vào thu nhỏ vẫn phải thỏa điều kiện tạo test. Nếu property chỉ áp dụng cho đơn hàng có ít nhất một dòng, shrinker không nên biến nó thành danh sách rỗng rồi khiến test thất bại vì tiền điều kiện không còn đúng.

## 12. Shrinking diễn ra như thế nào?

Một shrinker thường tạo các ứng viên đơn giản hơn theo nhiều chiều:

- Giảm số lượng phần tử trong collection.
- Giảm giá trị số về gần 0 hoặc gần biên.
- Rút ngắn chuỗi.
- Loại bỏ field tùy chọn.
- Đơn giản hóa cấu trúc lồng nhau.
- Giảm số bước trong một chuỗi thao tác.
- Thay giá trị phức tạp bằng giá trị nhỏ hơn.

Framework chạy property trên ứng viên. Nếu ứng viên vẫn làm thất bại cùng property, shrinker tiếp tục thu nhỏ từ ứng viên đó. Nếu không còn thất bại, framework giữ đầu vào trước đó và thử hướng thu nhỏ khác.

Kết quả thường là một counterexample nhỏ hơn, không nhất thiết là nhỏ nhất tuyệt đối trong mọi biểu diễn có thể. Shrinking là quá trình tìm kiếm theo chiến lược của framework, không phải chứng minh toán học rằng đã tìm ra đầu vào tối giản duy nhất.

Với jqwik, nhiều kiểu dữ liệu có shrinker mặc định. Khi dùng generator tùy chỉnh, hãy thiết kế nó để framework có thể tạo ra giá trị đơn giản hơn mà vẫn hợp lệ. Nếu generator dùng nhiều filter, việc shrinking có thể kém hiệu quả hoặc mất nhiều lần thử.

## 13. Đọc counterexample và lưu seed

Khi property test thất bại, hãy lưu:

- Seed hoặc thông tin replay do framework cung cấp.
- Counterexample sau shrinking.
- Tên property và phiên bản test.
- Phiên bản mã hoặc commit.
- Môi trường, JDK và cấu hình liên quan.
- Thông báo assertion và stack trace cần thiết.

Seed giúp tái lập chuỗi sinh dữ liệu của framework. Counterexample thu nhỏ giúp người đọc hiểu đầu vào gây lỗi. Hai thứ phục vụ hai mục đích khác nhau: seed tái hiện quá trình sinh; counterexample là dữ liệu cụ thể đã làm lộ lỗi.

Không nên chỉ lưu seed rồi xóa log. Phiên bản framework hoặc thuật toán generator có thể thay đổi, khiến cùng seed không còn sinh đúng chuỗi đầu vào cũ. Khi lỗi quan trọng, hãy lưu cả đầu vào cụ thể.

## 14. Thu nhỏ thủ công bằng delta debugging

Không phải lỗi nào cũng xuất hiện trong property-based framework. Có thể lỗi đến từ một file JSON lớn, một payload HTTP, một tập dữ liệu hoặc một chuỗi sự kiện. Khi đó, có thể dùng **delta debugging** để giảm đầu vào mà vẫn giữ điều kiện thất bại.

Ví dụ, một file chứa 200 bản ghi làm parser crash. Có thể:

1. Chia file thành hai phần.
2. Chạy lại test với từng phần.
3. Giữ phần vẫn làm lỗi.
4. Tiếp tục chia phần đó.
5. Khi không thể chia đơn giản hơn, thử bỏ từng record hoặc nhóm record.
6. Rút ngắn field hoặc thay giá trị phức tạp bằng giá trị đơn giản.
7. Xác minh đầu vào cuối vẫn làm tái hiện đúng lỗi.

Một thuật toán thường được nhắc đến là ddmin: chia đầu vào thành các phần, thử loại từng phần và lặp lại cho đến khi không còn phần nào có thể bỏ mà vẫn giữ failure. Nó tìm một tập con tối giản theo chiến lược và tính chất của đầu vào, không đảm bảo tìm được tối ưu toàn cục với mọi cấu trúc.

### Ví dụ thu nhỏ danh sách thao tác

Giả sử một chuỗi 12 thao tác làm đơn hàng rơi vào trạng thái không hợp lệ. Có thể biểu diễn đầu vào như List<Command> và thử loại từng đoạn:

~~~java
List<Command> commands = loadFailingSequence();

while (true) {
    boolean reduced = false;

    for (int index = 0; index < commands.size(); index++) {
        List<Command> candidate = new ArrayList<>(commands);
        candidate.remove(index);

        if (stillReproducesFailure(candidate)) {
            commands = candidate;
            reduced = true;
            break;
        }
    }

    if (!reduced) {
        break;
    }
}
~~~

Đây là minh họa đơn giản kiểu greedy, chưa phải triển khai đầy đủ thuật toán ddmin. Với đầu vào lớn, nên thử loại cả nhóm phần tử thay vì từng phần tử để giảm số lần chạy. Mỗi lần thử phải dùng môi trường sạch và điều kiện xác định; nếu failure không ổn định, shrinker có thể loại nhầm phần cần thiết.

## 15. Thu nhỏ chuỗi thao tác cần giữ quan hệ phụ thuộc

Với dữ liệu dạng sequence, không phải thao tác nào cũng có thể xóa độc lập. Ví dụ:

1. Tạo đơn hàng.
2. Thêm dòng hàng.
3. Gửi đơn hàng.
4. Thanh toán.
5. Giao hàng.

Nếu xóa thao tác tạo đơn hàng, các lệnh sau không còn hợp lệ. Shrinker cần bảo toàn điều kiện tiền đề hoặc cho phép chuỗi rút gọn trở thành một test hợp lệ khác.

Một chiến lược tốt:

- Xác định các thao tác khởi tạo bắt buộc.
- Nhóm các thao tác có phụ thuộc.
- Thử loại cả đoạn trước, sau đó thu nhỏ từng thao tác.
- Sau mỗi lần giảm, kiểm tra tiền điều kiện của scenario.
- Giữ failure có cùng ý nghĩa, không chỉ bất kỳ exception nào.

Đặc biệt, đừng coi một NullPointerException mới phát sinh do shrinker tạo chuỗi vô nghĩa là tái hiện cùng bug. Predicate stillReproducesFailure nên kiểm tra đúng loại failure hoặc invariant đã vi phạm.

## 16. Lưu ví dụ hồi quy sau khi thu nhỏ

Sau khi tìm được counterexample nhỏ, hãy biến nó thành một test hồi quy tường minh. Test này không nên phụ thuộc vào việc generator tình cờ sinh lại cùng dữ liệu.

Ví dụ, property test phát hiện rằng hai dòng cùng SKU làm tổng số lượng bị tính sai. Sau khi shrink, counterexample là hai dòng SKU-A với số lượng 1 và 2. Lưu một test cụ thể:

~~~java
@Test
void sumsQuantitiesForRepeatedSku() {
    Order order = new Order("customer-1");
    order.addLine("SKU-A", 1, new BigDecimal("5.00"));
    order.addLine("SKU-A", 2, new BigDecimal("5.00"));

    assertEquals(3, order.quantityFor("SKU-A"));
}
~~~

Regression test cần:

- Dùng đúng đầu vào tối thiểu đã tái hiện lỗi.
- Có tên mô tả quy tắc hoặc bug.
- Kiểm tra expected độc lập.
- Không dựa vào seed ngẫu nhiên.
- Chạy nhanh và ổn định.
- Giữ lại trong suite sau khi property test tiếp tục chạy.

Property test tiếp tục khám phá nhiều trường hợp; regression test bảo vệ ví dụ đã biết. Hai loại bổ sung cho nhau.

## 17. Tổ chức regression corpus cho parser và dữ liệu phức tạp

Với parser, serializer, protocol hoặc thuật toán xử lý file, counterexample có thể là JSON, XML, byte sequence hoặc một file nhỏ. Có thể lưu chúng trong thư mục test resources:

~~~text
src/test/resources/regression/
  parser/
    issue-184-minimal.json
    issue-219-invalid-escape.json
  protocol/
    issue-231-out-of-order.bin
  pricing/
    issue-247-rounding-boundary.json
~~~

Mỗi file cần có test đọc vào và xác minh hành vi. Có thể thêm một manifest ngắn gồm:

- Mã issue hoặc mô tả lỗi.
- Hành vi mong đợi.
- Phiên bản đã phát hiện.
- Nguồn tạo dữ liệu: property test, fuzzing hoặc production reproduction đã ẩn danh.
- Giới hạn hoặc giả định cần giữ.

Không lưu token, thông tin cá nhân, dữ liệu khách hàng hoặc bí mật production vào corpus. Nếu cần giữ cấu trúc thật, hãy ẩn danh và kiểm tra rằng dữ liệu không thể nhận diện cá nhân.

Đừng biến corpus thành kho chứa mọi đầu vào ngẫu nhiên. Chỉ giữ các counterexample có giá trị hồi quy, các mẫu biên quan trọng và dữ liệu cần thiết để bảo vệ parser/protocol.

## 18. Dùng seed có thể tái lập nhưng không phụ thuộc duy nhất vào seed

Randomized test cần ghi lại seed khi failure xảy ra. Với jqwik, framework cung cấp thông tin seed trong báo cáo và hỗ trợ replay theo cơ chế của phiên bản đang dùng. Hãy theo dõi output test runner và tài liệu phiên bản jqwik trong dự án để biết cú pháp replay chính xác.

Các nguyên tắc:

- Mỗi property test nên có seed hoặc khả năng replay được ghi nhận.
- Khi CI failure, giữ nguyên log chứa seed và counterexample.
- Không thay seed ngay lập tức chỉ để làm test xanh.
- Sau khi sửa lỗi, thêm regression example cụ thể.
- Có thể chạy nhiều seed trong pipeline nightly hoặc job khám phá riêng.
- Không dùng generator toàn cục có trạng thái chia sẻ giữa test.

Seed cố định cho mỗi lần chạy giúp tái lập, nhưng nếu chỉ dùng một seed mãi mãi thì không khám phá thêm không gian đầu vào. Có thể dùng seed ổn định cho pull request và nhiều seed khác cho job định kỳ; mọi failure phải lưu được đầu vào và seed.

## 19. Kiểm thử tổ hợp khi nhiều thuộc tính tương tác

Một object có nhiều thuộc tính có thể có số tổ hợp rất lớn. Ví dụ:

- 5 trạng thái đơn hàng.
- 4 loại khách hàng.
- 3 phương thức thanh toán.
- 4 mức tồn kho.
- 3 loại khuyến mãi.

Toàn bộ tích Descartes có 5 × 4 × 3 × 4 × 3 = 720 trường hợp. Nếu mỗi trường hợp chạy integration test, suite có thể quá chậm.

Pairwise testing chọn một tập trường hợp sao cho mỗi cặp giá trị giữa hai thuộc tính xuất hiện ít nhất một lần. Nó không bảo đảm phát hiện mọi lỗi tương tác ba hoặc nhiều chiều, nhưng có thể giảm đáng kể số trường hợp khi rủi ro chính nằm ở tương tác từng cặp.

Chiến lược:

1. Xác định các thuộc tính có thể ảnh hưởng lẫn nhau.
2. Loại tổ hợp bất khả thi theo nghiệp vụ.
3. Chọn pairwise hoặc combinatorial generator.
4. Bổ sung test tường minh cho tổ hợp rủi ro cao.
5. Dùng property test cho invariant tổng quát.

Không dùng pairwise như bảo đảm toàn diện. Với tính toán tài chính, phân quyền hoặc giao dịch quan trọng, cần kiểm tra sâu các tổ hợp có rủi ro nghiệp vụ cao.

## 20. Sinh dữ liệu theo mô hình trạng thái

Với đối tượng có vòng đời, generator cần tạo trạng thái và chuỗi lệnh hợp lệ. Ví dụ, một đơn hàng có thể đi từ DRAFT sang SUBMITTED rồi PAID. Sinh lệnh tùy ý có thể tạo nhiều exception không liên quan và không kiểm tra được invariant mong muốn.

Có thể tạo command sequence theo model:

- Chọn trạng thái ban đầu.
- Chỉ chọn lệnh hợp lệ từ trạng thái đó.
- Áp dụng lệnh lên model tham chiếu đơn giản.
- Áp dụng cùng lệnh lên implementation.
- So sánh trạng thái và sự kiện quan sát được.

Đây là dạng model-based testing. Generator cần biết các chuyển tiếp hợp lệ, nhưng model tham chiếu nên độc lập và đơn giản hơn implementation.

Một property có thể kiểm tra rằng sau mọi chuỗi lệnh hợp lệ, đơn hàng không thể vừa CANCELLED vừa PAID, hoặc số lượng không âm. Với chuỗi không hợp lệ, test kiểm tra lệnh bị từ chối và trạng thái giữ nguyên theo hợp đồng.

## 21. Tránh generator làm test chậm hoặc khó chẩn đoán

Generator tốt không nhất thiết tạo object phức tạp nhất. Một số vấn đề thường gặp:

- Dùng filter quá nhiều khiến framework phải loại bỏ nhiều mẫu.
- Sinh danh sách quá lớn làm mỗi lần thử tốn thời gian.
- Generator phụ thuộc random toàn cục hoặc trạng thái test khác.
- Dữ liệu không có tên/nhãn nên khó hiểu counterexample.
- Shrinking tạo ra đầu vào vi phạm tiền điều kiện.
- Tạo object qua reflection hoặc bỏ qua constructor/invariant.
- Tất cả thuộc tính thay đổi cùng lúc nên không biết field nào gây lỗi.

Cải thiện bằng cách:

- Tạo generator hợp lệ trực tiếp từ từng miền giá trị.
- Giới hạn kích thước dữ liệu phù hợp.
- Sinh từng thuộc tính có chủ đích rồi kết hợp.
- Dùng record hoặc data class để counterexample dễ đọc.
- Chia generator hợp lệ và không hợp lệ.
- Định nghĩa tiền điều kiện rõ.
- Tạo generator riêng cho cấu trúc quan trọng.
- Giữ một số ví dụ cố định cho các biên và bug đã biết.

Nếu generator có logic đáng kể, hãy viết test cho chính generator: mọi giá trị sinh ra phải thỏa bất biến dự kiến.

## 22. Đánh giá chất lượng generator

Generator cũng cần được kiểm tra. Một generator có thể vô tình chỉ tạo một giá trị, bỏ qua biên hoặc tạo dữ liệu mất cân bằng.

Hãy đánh giá:

- Có tạo đủ các lớp giá trị quan trọng không?
- Tỷ lệ dữ liệu rỗng, nhỏ, lớn và gần biên có hợp lý không?
- Các trạng thái và enum có xuất hiện không?
- Các quan hệ như unique ID hoặc foreign key có được giữ không?
- Shrinking có giảm kích thước mà không phá tiền điều kiện không?
- Counterexample có dễ đọc và có thể lưu thành fixture không?
- Thời gian mỗi lần thử có nằm trong ngân sách test không?

Có thể dùng thống kê hoặc label trong framework để xem phân bố. Nếu 500 lần thử nhưng 95% đều có danh sách chỉ một phần tử, generator chưa khám phá tốt trường hợp nhiều phần tử. Điều chỉnh phân bố hoặc tạo property riêng cho danh sách dài.

Không nên đánh giá generator chỉ bằng số lần thử. Chất lượng còn phụ thuộc miền dữ liệu, phân bố và khả năng thu nhỏ.

## 23. Tích hợp property test và regression test trong CI

Một cách tổ chức pipeline:

| Giai đoạn | Loại test | Mục tiêu |
|---|---|---|
| Local/PR | Unit và regression examples | Phản hồi nhanh, bảo vệ bug đã biết |
| PR | Property test với số lần thử vừa phải và seed có thể replay | Khám phá đầu vào bổ sung |
| Main branch | Property test rộng hơn | Tăng độ bao phủ đầu vào |
| Nightly | Nhiều seed, fuzzing hoặc combinatorial test | Khám phá lỗi hiếm |
| Release | Regression corpus và integration test trọng yếu | Bảo vệ các trường hợp đã phát hiện |

Không phải dự án nào cũng cần nhiều pipeline. Chọn số lần thử theo thời gian chạy và mức rủi ro. Nếu property test chạy lâu, có thể chạy một tập nhỏ ổn định trên PR và tập rộng theo lịch, nhưng failure từ job định kỳ vẫn cần được xử lý như lỗi thực.

Mỗi failure cần lưu log, seed, counterexample, commit và môi trường. Nếu chỉ gửi thông báo “property failed” mà không có dữ liệu replay, nhóm sẽ mất nhiều thời gian tìm lại.

## 24. Quy trình TDD từ dữ liệu sinh đến regression example

Một vòng làm việc thực tế:

1. **Xác định invariant hoặc hành vi.** Viết rõ điều gì phải đúng với mọi đầu vào trong miền.
2. **Tạo ví dụ cố định và biên.** Bảo vệ các trường hợp có ý nghĩa nghiệp vụ.
3. **Thiết kế generator hợp lệ.** Tạo dữ liệu thỏa cấu trúc và bất biến.
4. **Viết property test.** Chạy nhiều đầu vào và quan sát Red nếu implementation sai.
5. **Ghi lại seed và counterexample.** Không bỏ qua dữ liệu cụ thể gây lỗi.
6. **Thu nhỏ đầu vào.** Dùng shrinker hoặc delta debugging để loại phần không cần thiết.
7. **Xác minh lỗi tối thiểu.** Chạy lại counterexample và bảo đảm vẫn là cùng failure.
8. **Viết regression test tường minh.** Lưu input nhỏ và expected độc lập.
9. **Sửa implementation theo Red–Green.** Chạy test hồi quy và property test.
10. **Refactor generator/test.** Giữ dữ liệu rõ, ổn định và có thể replay.
11. **Lưu corpus có chọn lọc.** Giữ counterexample hữu ích, không lưu toàn bộ dữ liệu ngẫu nhiên.
12. **Theo dõi CI.** Bảo đảm failure tương lai có đủ thông tin tái lập.

~~~mermaid
flowchart TD
    A["Xác định invariant"] --> B["Tạo ví dụ cố định và biên"]
    B --> C["Thiết kế generator có cấu trúc"]
    C --> D["Chạy property test"]
    D --> E{"Có counterexample?"}
    E -- "Không" --> F["Mở rộng phân bố hoặc số lần thử"]
    F --> D
    E -- "Có" --> G["Lưu seed và đầu vào lỗi"]
    G --> H["Shrinking hoặc delta debugging"]
    H --> I["Xác minh failure tối thiểu"]
    I --> J["Lưu regression test/corpus"]
    J --> K["Sửa mã: Green"]
    K --> L["Refactor và chạy lại suite"]
~~~

## 25. Những sai lầm thường gặp

**Chỉ dùng dữ liệu ngẫu nhiên.** Biên quan trọng có thể hiếm khi xuất hiện. Giữ test cố định cho các giá trị biên và quy tắc nghiệp vụ.

**Không lưu seed hoặc counterexample.** Failure khó tái lập. Lưu cả seed lẫn dữ liệu thu nhỏ.

**Chỉ lưu seed.** Generator hoặc phiên bản framework thay đổi có thể làm seed không tái tạo đúng đầu vào. Lưu counterexample cụ thể cho bug quan trọng.

**Generator tạo dữ liệu không hợp lệ ngoài ý muốn.** Property thất bại vì tiền điều kiện sai. Tách generator hợp lệ và không hợp lệ, kiểm tra invariant của generator.

**Dùng filter quá nhiều.** Nhiều mẫu bị loại và shrinking kém hiệu quả. Sinh trực tiếp từ miền mong muốn hoặc biến đổi dữ liệu hợp lệ có kiểm soát.

**Tin rằng shrinker luôn tìm được đầu vào tối thiểu tuyệt đối.** Shrinking là tìm kiếm theo chiến lược. Xác minh counterexample và có thể tiếp tục thu nhỏ thủ công.

**Giữ mọi counterexample trong corpus.** Corpus phình to và chậm. Chỉ lưu đầu vào đại diện cho bug, biên quan trọng hoặc regression có giá trị.

**Shrinking làm mất nguyên nhân.** Đầu vào nhỏ hơn nhưng failure khác. Kiểm tra đúng predicate hoặc invariant bị vi phạm.

**Dùng pairwise cho mọi rủi ro.** Tương tác ba chiều hoặc nhiều hơn có thể bị bỏ sót. Bổ sung test cho tổ hợp rủi ro cao.

**Property test lặp lại implementation.** Hai bên cùng dùng logic sai. Xác định invariant hoặc oracle độc lập.

**Không kiểm tra generator.** Generator có thể bỏ qua lớp dữ liệu quan trọng. Theo dõi phân bố và kiểm tra bất biến sinh ra.

**Dùng dữ liệu production chưa ẩn danh.** Corpus có thể lưu thông tin nhạy cảm. Tạo dữ liệu tổng hợp hoặc ẩn danh trước khi commit.

## 26. Checklist sinh dữ liệu, shrinking và regression

Trước khi hoàn thành một thay đổi, hãy kiểm tra:

- [ ] Miền dữ liệu và bất biến đã được xác định.
- [ ] Ví dụ cố định bảo vệ các trường hợp nghiệp vụ quan trọng.
- [ ] Các giá trị biên có test tường minh.
- [ ] Generator hợp lệ tạo dữ liệu đúng cấu trúc.
- [ ] Generator không hợp lệ vi phạm từng quy tắc có chủ đích.
- [ ] Test data factory/builder không che giấu đầu vào quan trọng.
- [ ] Property diễn đạt invariant độc lập với implementation.
- [ ] Phân bố generator bao phủ giá trị nhỏ, lớn, rỗng và gần biên.
- [ ] Seed và counterexample được lưu khi property thất bại.
- [ ] Shrinking giữ nguyên tiền điều kiện và cùng loại failure.
- [ ] Delta debugging được dùng khi đầu vào lớn hoặc không có shrinker phù hợp.
- [ ] Counterexample tối thiểu được xác minh bằng cách chạy lại.
- [ ] Bug quan trọng có regression test tường minh hoặc corpus entry.
- [ ] Pairwise/combinatorial test chỉ được dùng trong phạm vi phù hợp.
- [ ] Dữ liệu lưu trong corpus không chứa thông tin nhạy cảm.
- [ ] CI lưu đủ seed, input, commit và môi trường để replay.
- [ ] Generator được kiểm tra về phân bố và khả năng thu nhỏ.

Sinh dữ liệu giúp khám phá những đầu vào mà test viết tay dễ bỏ sót; shrinking biến failure phức tạp thành ví dụ dễ hiểu; regression example giữ lại bài học sau khi lỗi được sửa. Hãy kết hợp dữ liệu cố định, generator có cấu trúc và property-based testing. Khi failure xuất hiện, lưu seed cùng counterexample, thu nhỏ nhưng vẫn giữ đúng điều kiện lỗi, rồi biến kết quả thành test hồi quy có tên và expected rõ ràng. Nhờ vậy, mỗi lỗi được phát hiện không chỉ giúp sửa implementation hiện tại mà còn mở rộng khả năng bảo vệ của bộ kiểm thử trong các vòng Red–Green–Refactor tiếp theo.

