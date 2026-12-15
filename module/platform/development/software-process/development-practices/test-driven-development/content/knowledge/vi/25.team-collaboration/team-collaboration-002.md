# Rà soát mã kiểm thử như một phần của rà soát thiết kế

Trong Test-Driven Development (TDD), mã kiểm thử được viết và thay đổi liên tục cùng mã sản phẩm. Vì vậy, khi review một pull request, nhóm không chỉ xem phần triển khai có đúng hay không; cần đọc cả test để hiểu hợp đồng đang được bảo vệ, cách thiết kế được sử dụng và mức độ an toàn khi thay đổi về sau.

Một test tốt là một ví dụ thực thi được về cách hệ thống nên hoạt động. Tên test, dữ liệu chuẩn bị, hành động và assertion cùng kể một câu chuyện: điều kiện nào đang được xét, thành phần nào chịu trách nhiệm và kết quả nào được cam kết. Nếu test khó đọc, kiểm tra chi tiết nội bộ hoặc cần quá nhiều mock để chạy, đó có thể là dấu hiệu thiết kế sản phẩm cũng đang có vấn đề.

Rà soát mã kiểm thử vì thế là một phần của rà soát thiết kế. Reviewer dùng test để đánh giá API, ranh giới phụ thuộc, trách nhiệm của lớp, tính ổn định của hành vi và khả năng chẩn đoán lỗi. Đồng thời, review test giúp phát hiện trường hợp quan trọng bị bỏ sót trước khi thay đổi được tích hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao mã kiểm thử cần được review cùng mã sản phẩm.
- Đọc test theo cấu trúc điều kiện, hành động và kết quả mong đợi.
- Đánh giá tên test, dữ liệu, fixture, assertion và test double.
- Nhận diện test đang khóa vào chi tiết triển khai hoặc che giấu lỗi.
- Dùng test để phát hiện vấn đề về API, trách nhiệm và ranh giới phụ thuộc.
- Đưa ra nhận xét review cụ thể, có bằng chứng và giúp tác giả cải thiện thiết kế.
- Phân biệt vấn đề phải sửa trước khi merge với đề xuất cải thiện có thể làm sau.
- Xây dựng thói quen review test trong chu trình Red–Green–Refactor.

## 1. Vì sao phải review mã kiểm thử?

Test là mã nguồn được duy trì lâu dài. Nó có thể trở thành tài liệu quan trọng nhất về hành vi của hệ thống, đặc biệt khi tài liệu nghiệp vụ không đầy đủ. Nếu test yếu hoặc sai, nhóm có thể tự tin sai về mức độ an toàn của thay đổi.

Review test giúp trả lời những câu hỏi mà review phần triển khai không phải lúc nào cũng phát hiện:

- Test có thể thất bại nếu hành vi bị sai thật không?
- Test có đang xác nhận điều người dùng hoặc caller cần không?
- Dữ liệu chuẩn bị có thể hiện đúng điều kiện của tình huống không?
- Assertion có phân biệt được kết quả đúng và kết quả sai không?
- Test có phụ thuộc vào thứ tự chạy, thời gian thật, mạng hoặc trạng thái dùng chung không?
- Mock có đang mô tả hợp đồng của collaborator hay đang tái tạo toàn bộ cấu trúc nội bộ?
- Test có đủ rõ để người khác chẩn đoán khi CI thất bại không?

### Test cũng thể hiện thiết kế sản phẩm

Một test thường là caller của API đang được kiểm tra. Nếu để viết một test đơn giản mà phải khởi tạo nhiều đối tượng không liên quan, cấu hình biến toàn cục hoặc mock sâu qua nhiều tầng, API có thể đang khó sử dụng hoặc trách nhiệm chưa được phân chia hợp lý.

Ví dụ:

- Constructor có mười tham số bắt buộc có thể cho thấy một lớp đang làm quá nhiều việc.
- Test phải sửa private field bằng reflection có thể cho thấy ranh giới công khai chưa phù hợp.
- Test phải mock nhiều helper nội bộ có thể cho thấy test đang phụ thuộc cấu trúc triển khai.
- Test cần khởi động cả hệ thống chỉ để kiểm tra một phép tính thuần có thể cho thấy logic nghiệp vụ bị trộn với I/O.

Không phải mọi fixture lớn đều chứng minh thiết kế kém. Một workflow phức tạp có thể cần nhiều thành phần. Nhưng chi phí và độ phức tạp của test là tín hiệu hữu ích để đặt câu hỏi về thiết kế.

## 2. Đọc test theo một câu chuyện rõ ràng

Một test đơn vị thường có ba phần:

1. **Arrange:** tạo dữ liệu, đối tượng và điều kiện cần thiết.
2. **Act:** gọi hành vi đang kiểm tra.
3. **Assert:** xác nhận kết quả hoặc tác động quan sát được.

Tên gọi Arrange–Act–Assert (AAA) không bắt buộc phải có ba comment. Điều quan trọng là người đọc dễ nhận ra test đang chuẩn bị gì, thực hiện hành động nào và kỳ vọng điều gì.

Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CartTest {
    @Test
    void calculatesTotalFromAllLines() {
        Cart cart = new Cart();
        cart.add(new CartLine("BOOK-1", 2, 5000));
        cart.add(new CartLine("PEN-2", 3, 1000));

        long total = cart.totalInCents();

        assertEquals(13000, total);
    }
}
```

Người review có thể nhanh chóng nhận ra điều kiện gồm hai dòng hàng, hành động là tính tổng và kết quả mong đợi là 13.000 xu. Nếu phép tính sai, assertion sẽ phát hiện.

### Một test nên tập trung vào một hành vi

Một test có thể có nhiều assertion nếu chúng cùng mô tả một kết quả. Ví dụ, sau khi hủy đơn, có thể kiểm tra trạng thái mới và lý do hủy. Nhưng nếu một test vừa tạo tài khoản, đăng nhập, đổi mật khẩu, xóa tài khoản và kiểm tra email, khi thất bại sẽ khó biết hành vi nào sai.

Hãy review xem test có một mục tiêu rõ hay đang gom nhiều kịch bản độc lập. Tách test không phải là quy tắc máy móc: nhiều assertion liên quan trong một scenario thường tốt hơn việc chia nhỏ đến mức fixture bị lặp và ý nghĩa tổng thể bị mất.

## 3. Tên test cần mô tả hành vi và điều kiện

Tên test tốt giúp người đọc hiểu quy tắc ngay trong báo cáo CI. Tránh tên quá chung như `test1`, `works`, `shouldPass` hoặc tên chỉ lặp lại phương thức được gọi.

Một số mẫu tên hữu ích:

- `returnsEmptyWhenCustomerHasNoOrders`
- `rejectsCancellationWhenOrderIsShipped`
- `appliesMemberDiscountToEligibleSubtotal`
- `doesNotSendReceiptWhenPersistenceFails`

Tên không cần dài nếu điều kiện và kết quả đã rõ. Mục tiêu là phân biệt các hành vi, không phải tạo một câu văn thật dài.

### Review tên test bằng câu hỏi

- Tên có cho biết điều kiện quan trọng không?
- Tên có nói kết quả quan sát được không?
- Nếu test thất bại trên CI, người đọc có đoán được khu vực cần điều tra không?
- Tên có mô tả hành vi hay chỉ mô tả chi tiết kỹ thuật?

Ví dụ `callsRepositorySaveOnce` có thể phù hợp nếu số lần lưu là một phần của hợp đồng. Nếu điều quan trọng là đơn đã được lưu ở trạng thái `CANCELLED`, tên `savesCancelledOrderAfterSuccessfulCancellation` thường diễn đạt mục tiêu tốt hơn.

## 4. Assertion phải đủ mạnh và đúng trọng tâm

Assertion là điều kiện khiến test phân biệt kết quả đúng với kết quả sai. Một test có thể chạy qua nhiều dòng code nhưng vẫn không bảo vệ được hành vi nếu assertion quá yếu.

### Assertion quá yếu

```java
@Test
void createsOrder() {
    Order order = service.createOrder(command);

    assertNotNull(order);
}
```

Test chỉ xác nhận có một đối tượng được trả về. Nó không xác nhận mã đơn, dòng hàng, tổng tiền hoặc trạng thái. Một implementation tạo một đơn rỗng vẫn có thể làm test xanh.

### Assertion có ý nghĩa nghiệp vụ

```java
@Test
void createsPendingOrderWithRequestedLines() {
    Order order = service.createOrder(command);

    assertEquals(OrderStatus.PENDING, order.status());
    assertEquals(command.lines(), order.lines());
    assertEquals(13000, order.totalInCents());
}
```

Các assertion xác nhận kết quả mà caller quan tâm. Người review nên kiểm tra expected value được tính độc lập từ yêu cầu, không sao chép cùng biểu thức hoặc cùng lỗi với implementation.

### Tránh assertion tautology

Assertion tautology luôn đúng hoặc so sánh giá trị với chính nó:

```java
assertEquals(order.totalInCents(), order.totalInCents());
```

Nó không cung cấp bằng chứng. Tương tự, test không nên tính expected bằng cách gọi lại cùng phương thức đang kiểm thử. Expected cần đến từ dữ liệu ví dụ hoặc một quy tắc độc lập.

### Kiểm tra lỗi theo hợp đồng

Nếu một thao tác phải ném ngoại lệ, hãy xác nhận đúng kiểu lỗi và thông tin công khai cần thiết:

```java
OrderCannotBeCancelledException exception = assertThrows(
        OrderCannotBeCancelledException.class,
        () -> service.cancel(shippedOrder.id()));

assertEquals(shippedOrder.id(), exception.orderId());
```

Không nên dùng `Exception.class` chỉ để test đạt. Cũng không nên so sánh toàn bộ thông điệp nếu câu chữ không phải một phần của API công khai.

### Kiểm tra side effect khi cần

Nếu thao tác thất bại thì không được gửi email hoặc thu tiền, test nên xác nhận tác động đó không xảy ra. Nhưng không cần kiểm tra mọi lời gọi nội bộ. Hãy review xem assertion bảo vệ một quy tắc có ý nghĩa hay chỉ khóa cách code đang chạy.

## 5. Dữ liệu test phải rõ và có mục đích

Dữ liệu test là một phần của đặc tả. Giá trị được chọn cần làm rõ điều kiện và ranh giới đang kiểm tra.

### Chọn dữ liệu phân biệt được các nhánh

Giả sử phí giao hàng miễn phí khi tổng đơn từ 1.000.000 xu trở lên. Một test ở mức 1.500.000 không đủ để xác nhận ranh giới. Nên có ví dụ ngay dưới ngưỡng và đúng tại ngưỡng:

```java
@Test
void chargesShippingBelowFreeShippingThreshold() {
    assertEquals(25000, policy.shippingFee(999999));
}

@Test
void waivesShippingAtFreeShippingThreshold() {
    assertEquals(0, policy.shippingFee(1000000));
}
```

Người review cần hỏi liệu dữ liệu có thực sự phân biệt hai nhánh, có bao gồm biên quan trọng và có phản ánh đơn vị đúng hay không.

### Tránh số ma thuật khó hiểu

Giá trị như `999999`, `25000` hoặc `3` có thể rõ trong một test nhỏ, nhưng nếu nhiều test dùng cùng một quy tắc, hằng số có tên giúp giảm nhầm lẫn:

```java
private static final long FREE_SHIPPING_THRESHOLD = 1_000_000;
private static final long STANDARD_SHIPPING_FEE = 25_000;
```

Không cần tạo hằng số cho mọi con số. Hãy dùng tên khi nó giải thích ý nghĩa nghiệp vụ hoặc tránh lặp dữ liệu quan trọng.

### Fixture phải dễ hiểu

Fixture là dữ liệu và đối tượng dùng để chuẩn bị test. Một factory như `anEligibleMember()` có thể làm test rõ hơn `customer("A", true, 0, null, "VN")`, miễn là factory không che giấu điều kiện quan trọng.

Khi review factory, hãy kiểm tra:

- Giá trị mặc định có hợp lý không?
- Có trường nào bị đặt giá trị ngầm làm thay đổi kết quả không?
- Có thể ghi đè những thuộc tính cần thiết cho trường hợp đang kiểm tra không?
- Factory có tạo một trạng thái không hợp lệ mà production không thể có không?
- Test có phụ thuộc vào thứ tự gọi factory hoặc trạng thái dùng chung không?

## 6. Fixture và setup không nên che khuất mục tiêu

`@BeforeEach` có thể giảm lặp, nhưng setup quá lớn làm người đọc phải mở nhiều helper để hiểu test.

Ví dụ setup chung:

```java
class CheckoutServiceTest {
    private InMemoryOrderRepository repository;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new CheckoutService(repository);
    }
}
```

Đây là setup ngắn, dễ hiểu. Nhưng nếu `setUp()` tạo mười khách hàng, nhiều sản phẩm, nhiều khoản thanh toán và một số trạng thái mặc định mà chỉ vài test cần, reviewer nên đề nghị đưa fixture gần test sử dụng nó hoặc tạo factory có tên mô tả.

### Test độc lập

Mỗi test nên chạy độc lập, bất kể thứ tự. Dấu hiệu cần chú ý:

- Test phụ thuộc dữ liệu do test trước tạo.
- Có biến `static` mutable dùng chung.
- Test phải chạy theo thứ tự hoặc chỉ đạt khi chạy cả class.
- Một test cleanup trạng thái mà test khác cần.
- Test dùng chung một mock hoặc fake có lịch sử tương tác tích lũy.

Ưu tiên tạo trạng thái riêng trong mỗi test và cleanup tài nguyên rõ ràng. Nếu chia sẻ container hoặc database để tăng tốc, vẫn cần cô lập dữ liệu giữa các test.

## 7. Review việc dùng mock, stub, fake và spy

Test double giúp điều khiển phụ thuộc, nhưng mỗi loại có mục đích khác nhau. Người review nên kiểm tra test double được đặt ở ranh giới hợp lý và không làm test phụ thuộc quá sâu vào triển khai.

| Loại | Câu hỏi review |
|---|---|
| Stub | Giá trị trả về có đưa test vào đúng nhánh cần kiểm tra không? |
| Fake | Hành vi giả có đủ gần hợp đồng thật để kết quả có ý nghĩa không? |
| Mock | Tương tác được xác nhận có thuộc hợp đồng hoặc tạo tác động quan sát được không? |
| Spy | Lời gọi thật có side effect nào? Vì sao cần giữ một phần hành vi thật? |

### Mock ở ranh giới, không mock mọi đối tượng

Mock thường hữu ích cho HTTP client, cổng thanh toán, email gateway hoặc publisher. Đối tượng miền và value object thuần thường nên được tạo thật.

Nếu test có nhiều mock, hãy hỏi:

- SUT có đang điều phối quá nhiều collaborator không?
- Test có đang xác nhận thứ tự gọi không thuộc hợp đồng không?
- Có thể dùng fake hoặc một integration test nhỏ để diễn đạt hành vi rõ hơn không?
- Interface có phản ánh nhu cầu của bên gọi hay chỉ tồn tại để framework mock được?

### Không xác nhận chi tiết nội bộ tùy tiện

Ví dụ:

```java
verify(order).calculateTax();
verify(order).calculateDiscount();
verify(order).rebuildSummary();
```

Nếu đây là các helper nội bộ và người dùng chỉ quan tâm tổng tiền cuối cùng, test đang khóa cấu trúc triển khai. Một refactor gộp hoặc tách các bước sẽ làm test thất bại dù hành vi giữ nguyên.

Thay vào đó, hãy xác nhận kết quả:

```java
assertEquals(expectedTotal, order.totalInCents());
```

Kiểm tra tương tác chỉ khi tương tác đó là hợp đồng, ví dụ không gửi email trước khi lưu biên nhận.

## 8. Test cần chứng minh có thể thất bại

Một test xanh không tự động chứng minh nó có giá trị. Reviewer nên tự hỏi: nếu implementation sai theo cách phổ biến, test có đỏ không?

Ví dụ test tính phí giao hàng có thể bỏ sót:

- Dùng `>` thay vì `>=` ở ngưỡng.
- Luôn trả phí tiêu chuẩn.
- Bỏ qua vùng xa.
- Tính sai đơn vị tiền.

Một test tốt chọn đầu vào có thể phát hiện các lỗi đó. Có thể dùng mutation testing để đánh giá thêm: công cụ cố ý thay đổi toán tử hoặc giá trị trong mã sản phẩm rồi kiểm tra suite có phát hiện không. Mutation testing là một tín hiệu về sức mạnh của test, không phải mục tiêu đạt một tỷ lệ phần trăm bằng mọi giá.

### Coverage không thay thế chất lượng assertion

Code coverage cho biết dòng hoặc nhánh nào đã được thực thi. Nó không chứng minh kết quả được kiểm tra. Một test có thể đi qua 100% dòng nhưng không assertion, hoặc assertion quá yếu.

Khi review, đừng chỉ hỏi “đã có test chưa?” hoặc “coverage tăng bao nhiêu?”. Hãy hỏi test có phát hiện được lỗi hợp lý trong hành vi đang thay đổi không.

## 9. Test nên bảo vệ hợp đồng, không đóng băng triển khai

Một test có thể quá nhạy với cách triển khai. Khi refactor, test đó thất bại dù hành vi công khai không đổi. Điều này làm nhóm ngại cải thiện thiết kế.

### Ví dụ test giòn

```java
@Test
void usesExpectedInternalCallSequence() {
    service.process(command);

    InOrder order = inOrder(validator, calculator, formatter);
    order.verify(validator).validate(command);
    order.verify(calculator).calculate(command);
    order.verify(formatter).format(any());
}
```

Nếu hợp đồng không yêu cầu thứ tự này, test đang ràng buộc chi tiết. Có thể một implementation mới gộp validation vào command handler hoặc dùng một calculator khác mà kết quả vẫn đúng.

### Test theo hành vi quan sát được

```java
@Test
void returnsFormattedSummaryForValidCommand() {
    String summary = service.process(command);

    assertEquals("Order ORD-12: 130.00", summary);
}
```

Nếu định dạng chuỗi là một phần của API, assertion này phù hợp. Nếu chuỗi chỉ là chi tiết hiển thị và format có thể thay đổi theo locale, có thể kiểm tra dữ liệu có cấu trúc ở tầng dịch vụ và dành test riêng cho formatter.

Reviewer cần hiểu ranh giới hợp đồng trước khi yêu cầu đổi assertion. Không phải mọi kiểm tra tương tác đều sai; thứ tự gửi tiền trước khi đánh dấu đơn đã thanh toán có thể là quy tắc quan trọng.

## 10. Đánh giá khả năng đọc và chẩn đoán khi test thất bại

Khi CI báo một test đỏ, người phát triển cần nhanh chóng hiểu:

- Test nào thất bại?
- Điều kiện đầu vào là gì?
- Kết quả mong đợi và thực tế khác nhau ở đâu?
- Đây là lỗi sản phẩm, lỗi fixture hay lỗi môi trường?

### Assertion message hữu ích

Với vòng lặp hoặc dữ liệu tham số, thông điệp có thể bổ sung ngữ cảnh:

```java
assertEquals(
        expected,
        actual,
        () -> "unexpected total for quantity=" + quantity);
```

Không cần thêm message cho mọi assertion đơn giản. Hãy dùng khi dữ liệu hoặc kịch bản không thể suy ra dễ dàng từ tên test.

### Tránh bắt và bỏ qua exception

Test không nên nuốt lỗi rồi tiếp tục:

```java
try {
    service.process(command);
} catch (RuntimeException ignored) {
    // test tiếp tục và có thể vẫn xanh
}
```

Nếu ngoại lệ là kết quả mong đợi, dùng `assertThrows` với kiểu cụ thể. Nếu không, để test thất bại tự nhiên hoặc xác nhận kết quả theo hợp đồng.

### Tránh phụ thuộc vào môi trường thật không cần thiết

Unit test không nên phụ thuộc vào mạng công cộng, đồng hồ thật, timezone máy phát triển hoặc dữ liệu database dùng chung nếu mục tiêu là kiểm tra logic thuần. Test tích hợp có thể dùng hạ tầng thật, nhưng cần cấu hình rõ, dữ liệu cô lập và thông báo lỗi hữu ích.

## 11. Review test tham số hóa và kiểm thử thuộc tính

Parameterized test hữu ích khi nhiều dữ liệu cùng kiểm tra một quy tắc. Reviewer cần xem bộ dữ liệu có bao phủ các phân vùng và ranh giới quan trọng không.

```java
@ParameterizedTest
@CsvSource({
        "0, 0",
        "1, 25000",
        "999999, 25000",
        "1000000, 0"
})
void calculatesShippingFeeAtRelevantBoundaries(long total, long expectedFee) {
    assertEquals(expectedFee, policy.shippingFee(total));
}
```

Người review nên xác nhận:

- Mỗi hàng dữ liệu có ý nghĩa rõ.
- Các ranh giới quan trọng được bao phủ.
- Expected value được tính độc lập.
- Test thất bại cho đúng trường hợp thay vì chỉ báo một lỗi chung khó hiểu.

Với property-based testing, hãy review property trước generator. Một property sai có thể tạo hàng nghìn trường hợp nhưng vẫn kiểm tra sai điều cần bảo vệ. Generator cần sinh dữ liệu trong miền hợp lệ và có chiến lược cho biên; seed/counterexample cần được ghi lại để tái lập lỗi.

## 12. Review test tích hợp và test hợp đồng

Test tích hợp có chi phí và rủi ro môi trường cao hơn unit test. Reviewer cần kiểm tra phạm vi của test và mức độ phụ thuộc thật.

Các câu hỏi quan trọng:

- Thành phần nào đang chạy thật và thành phần nào được thay thế?
- Test có kiểm tra đúng ranh giới bị thay đổi không?
- Database hoặc broker có cùng loại với production khi điều đó quan trọng không?
- Dữ liệu test có được tạo riêng và dọn dẹp không?
- Test có thể chạy song song không?
- Timeout và điều kiện chờ có giới hạn không?
- Lỗi môi trường có được phân biệt với lỗi sản phẩm không?
- Test có thể chạy trong CI mà không cần bí mật production hoặc thao tác thủ công không?

Contract test cần kiểm tra những request/response mà consumer thực sự phụ thuộc. Tránh khóa những trường không quan trọng hoặc bỏ qua trường bắt buộc. Test tích hợp không cần xác minh mọi chi tiết của provider; nó cần bảo vệ hợp đồng của ranh giới.

## 13. Đọc test để đánh giá thiết kế API

Test là một client của API. Nếu API tốt, test thường có thể diễn đạt hành vi với ít bước chuẩn bị và ít kiến thức về nội bộ.

### Dấu hiệu API khó dùng

- Phải gọi nhiều setter theo đúng thứ tự để tạo một đối tượng hợp lệ.
- Có nhiều trạng thái tạm thời mà caller có thể vô tình sử dụng.
- Một phương thức cần nhiều tham số không liên quan.
- Caller phải biết cách tạo collaborator cụ thể.
- API trả `null` hoặc mã số không có ý nghĩa thay vì kiểu kết quả rõ.
- Test phải truy cập private field hoặc dùng reflection để thiết lập điều kiện.

### Câu hỏi thiết kế từ test

- Có thể tạo đối tượng hợp lệ ngay qua constructor hoặc factory không?
- Có thể truyền phụ thuộc bắt buộc một cách rõ ràng không?
- Tên phương thức có diễn đạt ý định nghiệp vụ không?
- Có thể thay thế phụ thuộc bên ngoài mà không thay đổi logic miền không?
- Kết quả có đủ thông tin để caller xử lý mà không cần đọc trạng thái nội bộ không?

Không nên thay API chỉ để làm một test ngắn hơn. Một số workflow thực sự phức tạp. Nhưng nếu nhiều test lặp lại cùng một chuỗi thiết lập dễ sai, có thể cần factory hoặc abstraction phù hợp.

## 14. Đưa nhận xét review cụ thể và có thể hành động

Một nhận xét tốt nêu vị trí, vấn đề, ảnh hưởng và đề xuất. Tránh câu chung chung như “test này chưa tốt” hoặc “viết lại cho clean”.

### Ví dụ nhận xét hữu ích

**Về assertion yếu:**

> Test hiện chỉ kiểm tra kết quả khác null. Nếu service trả một đơn rỗng, test vẫn đạt. Có thể kiểm tra trạng thái, các dòng hàng và tổng tiền mà caller cần nhận không?

**Về mock nội bộ:**

> Các verify này khóa thứ tự gọi ba helper nội bộ. Hợp đồng hiện tại có yêu cầu thứ tự đó không? Nếu chỉ cần bảo đảm tổng tiền đúng, assertion trên kết quả cuối có thể cho phép refactor dễ hơn.

**Về dữ liệu biên:**

> Test đang kiểm tra tổng cao hơn ngưỡng khá nhiều. Quy tắc dùng `>=`, nên thêm trường hợp đúng tại ngưỡng sẽ bảo vệ khác biệt giữa `>` và `>=`.

**Về tính độc lập:**

> Test này đọc dữ liệu do test trước tạo. Khi chạy riêng hoặc chạy song song, kết quả có thể khác. Có thể tạo fixture riêng trong test này để nó độc lập không?

### Phân biệt blocker và đề xuất

Không phải mọi ý kiến đều cần chặn merge. Có thể phân loại:

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| Blocker | Test không kiểm tra hành vi mới; test có thể xanh khi implementation sai; test làm lộ dữ liệu nhạy cảm | Cần sửa trước khi merge |
| Quan trọng | Thiếu trường hợp lỗi có rủi ro cao; test phụ thuộc thứ tự hoặc môi trường không ổn định | Thường cần giải quyết trước khi merge hoặc thống nhất biện pháp rõ |
| Cải thiện | Tên test chưa rõ, fixture có thể gọn hơn, assertion message có thể hữu ích hơn | Có thể sửa trong PR hoặc tạo follow-up tùy mức ảnh hưởng |

Hãy dùng mức độ phù hợp với quy ước nhóm. Mục tiêu của review là nâng chất lượng và chia sẻ hiểu biết, không biến mọi sở thích định dạng thành blocker.

## 15. Review test trong chu trình Red–Green–Refactor

TDD làm test xuất hiện trước hoặc cùng lúc với mã sản phẩm, vì vậy review có thể xem xét cả quá trình khám phá hành vi.

### Red: test mô tả đúng điều cần thay đổi

Reviewer kiểm tra test mới có phản ánh yêu cầu, điều kiện và kết quả rõ ràng không. Nếu test đỏ vì lỗi compile hoặc fixture, chưa có bằng chứng về hành vi cần bổ sung.

### Green: triển khai đủ để test đạt

Reviewer kiểm tra implementation có đáp ứng hợp đồng mà không tạo thêm hành vi không được yêu cầu. Test cần đủ mạnh để phát hiện các cách triển khai sai thường gặp.

### Refactor: test bảo vệ hành vi nhưng cho phép đổi cấu trúc

Reviewer xem test có bị phụ thuộc vào helper, thứ tự nội bộ hoặc tên lớp cụ thể không. Nếu refactor làm test thất bại trong khi kết quả quan sát được không đổi, cần xem lại ranh giới assertion.

Một PR tốt có thể cho thấy chuỗi nhỏ: test mới thất bại trước, implementation làm test xanh, sau đó refactor vẫn giữ toàn bộ test liên quan xanh. Không nhất thiết phải lưu ảnh chụp mọi bước, nhưng lịch sử commit rõ ràng có thể giúp review khi thay đổi phức tạp.

## 16. Một ví dụ review từ test giòn sang test theo hành vi

Giả sử dịch vụ hủy đơn cần từ chối đơn đã giao. Test hiện tại:

Đoạn test cũ giả định fixture của lớp đã cung cấp `service`, `validator`, `repository` và `orderId`.

```java
@Test
void callsValidatorBeforeRepository() {
    service.cancel(orderId);

    InOrder order = inOrder(validator, repository);
    order.verify(validator).validate(orderId);
    order.verify(repository).findById(orderId);
}
```

Test có thể đang kiểm tra thứ tự gọi, nhưng không thể hiện kết quả hủy đơn. Nó cũng không cho thấy trạng thái `SHIPPED` phải được từ chối. Reviewer nên hỏi liệu thứ tự gọi có phải hợp đồng hay không và đề nghị một test nêu hành vi.

Ví dụ test theo hành vi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {
    @Mock
    OrderRepository repository;

    @Test
    void rejectsCancellationAndKeepsShippedOrderUnchanged() {
        OrderId orderId = new OrderId("ORD-42");
        Order order = new Order(orderId, OrderStatus.SHIPPED);
        when(repository.findById(orderId)).thenReturn(Optional.of(order));
        CancelOrderService service = new CancelOrderService(repository);

        assertThrows(
                OrderCannotBeCancelledException.class,
                () -> service.cancel(orderId));

        assertEquals(OrderStatus.SHIPPED, order.status());
        verify(repository, never()).save(org.mockito.ArgumentMatchers.any());
    }
}
```

Test mới bảo vệ ba điều: lỗi miền được ném, trạng thái đơn không đổi và repository không lưu một thay đổi sai. Nếu thứ tự giữa các helper không phải hợp đồng, test không cần xác nhận chúng.

Ví dụ dùng các kiểu miền đã có trong ứng dụng; phần quan trọng của review là test thể hiện quy tắc hủy đơn bằng kết quả quan sát được. Nếu `Order` là immutable hoặc service trả kiểu kết quả thay vì ném ngoại lệ, test cần theo đúng API thực tế của dự án.

## 17. Checklist review mã kiểm thử

Khi review một PR có thêm hoặc sửa test, có thể dùng checklist sau:

### Hành vi và phạm vi

- [ ] Test mô tả một hành vi hoặc scenario rõ ràng.
- [ ] Điều kiện và kết quả mong đợi phù hợp với yêu cầu nghiệp vụ.
- [ ] Trường hợp biên và nhánh lỗi có rủi ro đã được xem xét.
- [ ] Expected value được tính độc lập với implementation.

### Khả năng đọc

- [ ] Tên test mô tả điều kiện và kết quả.
- [ ] Arrange–Act–Assert dễ nhận ra.
- [ ] Fixture không che giấu dữ liệu quan trọng.
- [ ] Assertion đủ mạnh và thông báo lỗi có ích khi cần.
- [ ] Test không gom nhiều hành vi độc lập vào một scenario khó chẩn đoán.

### Thiết kế và test double

- [ ] SUT chạy thật; collaborator chỉ được thay thế khi cần.
- [ ] Mock nằm ở ranh giới hợp lý và xác nhận tương tác thuộc hợp đồng.
- [ ] Không khóa helper, getter hoặc thứ tự nội bộ tùy tiện.
- [ ] Spy không vô tình gây I/O hoặc side effect ngoài dự kiến.
- [ ] Cách chuẩn bị test không cho thấy API hoặc trách nhiệm đang quá phức tạp.

### Tính ổn định

- [ ] Test độc lập và không phụ thuộc thứ tự chạy.
- [ ] Thời gian, ngẫu nhiên, mạng và dữ liệu dùng chung được kiểm soát.
- [ ] Tài nguyên được đóng và dữ liệu được cleanup.
- [ ] Test tích hợp có timeout và điều kiện chờ rõ ràng.
- [ ] Lỗi thất bại có thể được chẩn đoán từ tên test và thông tin assertion.

### Giá trị bảo vệ

- [ ] Test có thể đỏ nếu implementation sai theo cách hợp lý.
- [ ] Test kiểm tra hợp đồng thay vì chỉ tăng coverage.
- [ ] Các thay đổi refactor không cần thiết không làm test thất bại.
- [ ] Test mới và test liên quan được chạy trong phạm vi phù hợp.

## 18. Thói quen cộng tác khi review test

Để review test trở thành một phần tự nhiên của công việc, nhóm có thể thống nhất một số thói quen:

- Tác giả mô tả hành vi mới và các trường hợp đã kiểm tra trong PR.
- Reviewer đọc test trước hoặc song song với implementation để hiểu hợp đồng.
- Khi test khó đọc, cùng xem liệu fixture, API hoặc trách nhiệm có thể đơn giản hơn không.
- Khi có ý kiến khác nhau về expected behavior, hỏi lại yêu cầu hoặc chủ nghiệp vụ thay vì tranh luận dựa trên implementation hiện tại.
- Ưu tiên nhận xét cụ thể kèm ví dụ và ảnh hưởng.
- Không yêu cầu mock hoặc assertion theo sở thích nếu chúng không tăng bằng chứng.
- Sau khi merge, theo dõi test chập chờn và sửa nguyên nhân thay vì retry CI đến khi xanh.

Review test cũng là cơ hội chia sẻ kiến thức miền. Một test rõ ràng có thể giúp thành viên mới hiểu vì sao đơn đã giao không thể hủy, tại sao khoản thanh toán cần idempotency hoặc vì sao một trường dữ liệu phải duy nhất.

## 19. Những sai lầm thường gặp khi review test

- **Chỉ review mã sản phẩm:** bỏ qua test yếu hoặc sai. Đọc test như một phần của hợp đồng.
- **Đánh giá chất lượng bằng coverage:** bỏ qua assertion và dữ liệu. Hỏi test có thể phát hiện lỗi gì.
- **Yêu cầu mock mọi collaborator:** tạo test giòn và phức tạp. Mock ở ranh giới có ý nghĩa.
- **Bắt test theo một phong cách duy nhất:** biến sở thích thành quy tắc cứng. Đánh giá khả năng đọc và bằng chứng thực tế.
- **Bỏ qua dữ liệu biên:** test chỉ kiểm tra trường hợp phổ biến. Xác định các ngưỡng và trạng thái chuyển tiếp.
- **Chấp nhận assertion quá yếu:** test xanh nhưng không bảo vệ kết quả. Kiểm tra giá trị và tác động nghiệp vụ.
- **Không xem tính độc lập:** test chỉ chạy xanh theo thứ tự. Chạy riêng và chạy suite để phát hiện trạng thái dùng chung.
- **Khóa cấu trúc nội bộ:** refactor làm test thất bại vô ích. Kiểm tra hợp đồng quan sát được.
- **Gửi nhận xét mơ hồ hoặc mang tính cá nhân:** tác giả không biết phải sửa gì. Nêu vị trí, rủi ro và hướng cải thiện.
- **Chặn merge vì mọi tiểu tiết:** review chậm và mất trọng tâm. Phân biệt blocker với cải thiện có thể làm sau.

Rà soát mã kiểm thử giúp nhóm đánh giá không chỉ việc test có chạy hay không, mà còn việc nó có bảo vệ đúng hành vi và phản ánh một thiết kế dễ thay đổi hay không. Hãy đọc tên, dữ liệu, hành động, assertion và test double như một câu chuyện về hợp đồng của hệ thống. Khi reviewer đặt câu hỏi cụ thể về bằng chứng và ranh giới, test trở thành tài liệu sống, công cụ phát hiện lỗi và một phần quan trọng của quyết định thiết kế trong mỗi vòng Red–Green–Refactor.
