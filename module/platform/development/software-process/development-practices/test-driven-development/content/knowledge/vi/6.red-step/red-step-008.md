# Giảm phạm vi ca kiểm thử khi chưa xác định được bước triển khai tiếp theo

Trong Test-Driven Development (TDD), đôi khi một kiểm thử mới thất bại nhưng kết quả chưa cho biết nên thay đổi phần mã nào. Ca kiểm thử có thể đang mô tả nhiều quy tắc cùng lúc, tạo dữ liệu quá phức tạp hoặc gọi qua nhiều thành phần. Khi đó, bước tiếp theo của **Red** là giảm phạm vi ca kiểm thử để tìm ra hành vi nhỏ nhất đang chưa được đáp ứng.

Giảm phạm vi nghĩa là giữ lại điều kiện cần thiết để tái hiện vấn đề, đồng thời loại bỏ những dữ liệu, thao tác và phụ thuộc không liên quan đến hành vi đang điều tra. Khi kiểm thử trở nên nhỏ và cụ thể, ta có thể thấy rõ đầu vào nào gây thất bại, kết quả nào được mong đợi và quy tắc nào cần triển khai trước.

Mục tiêu không phải làm cho kiểm thử chuyển sang xanh bằng cách bỏ assertion hoặc hạ thấp yêu cầu. Mục tiêu là làm cho tín hiệu thất bại dễ hiểu hơn mà vẫn giữ nguyên ý nghĩa của oracle. Nếu chưa biết kết quả mong đợi vì quy tắc nghiệp vụ còn mơ hồ, cần làm rõ quy tắc trước khi viết thêm mã.

## Khi nào cần giảm phạm vi?

Một ca kiểm thử thường cần được thu nhỏ khi có một hoặc nhiều dấu hiệu sau:

- Tên kiểm thử chứa nhiều hành vi, ví dụ vừa tính giá, kiểm tra tồn kho, thu tiền và gửi thông báo.
- Một phương thức kiểm thử có nhiều bước Arrange, nhiều lời gọi Act hoặc nhiều assertion kiểm tra các kết quả không liên quan.
- Khi thất bại, chỉ biết tổng kết quả sai nhưng không xác định được quy tắc nào gây ra sai lệch.
- Dữ liệu chuẩn bị có nhiều trường hoặc nhiều bản ghi, trong khi chỉ một phần nhỏ có liên quan đến lỗi.
- Kiểm thử gọi nhiều dịch vụ, cơ sở dữ liệu, đồng hồ hệ thống hoặc tài nguyên bên ngoài.
- Một kiểm thử tham số thất bại ở một bộ dữ liệu nhưng báo cáo chưa chỉ rõ trường hợp nào.
- Kiểm thử chỉ thất bại khi chạy cùng nhiều kiểm thử khác hoặc khi chạy song song.
- Người viết kiểm thử chưa biết nên tạo lớp, phương thức hay nhánh điều kiện nào để làm nó đạt.

Một kiểm thử lớn không nhất thiết là sai. Kiểm thử tích hợp và kiểm thử đầu cuối thường bao phủ nhiều thành phần vì đó là mục tiêu của chúng. Tuy nhiên, khi đang tìm bước triển khai tiếp theo trong TDD, một kiểm thử nhỏ ở cấp phù hợp thường giúp phản hồi nhanh và khoanh vùng nguyên nhân tốt hơn.

## Phân biệt giảm phạm vi kiểm thử với giảm yêu cầu

Trước khi chỉnh sửa, hãy xác định phần nào là điều kiện cần để chứng minh hành vi và phần nào chỉ làm ca kiểm thử phức tạp thêm.

| Có thể thu nhỏ | Cần giữ nguyên |
|---|---|
| Số lượng bản ghi, dòng hàng hoặc đối tượng không ảnh hưởng đến quy tắc đang kiểm tra. | Đầu vào làm phát sinh hành vi hoặc nhánh đang cần xác nhận. |
| Các bước thiết lập không liên quan, chẳng hạn gửi email trong kiểm thử tính phí. | Điều kiện nghiệp vụ như giá trị ngưỡng, trạng thái tài khoản hoặc quyền truy cập. |
| Phụ thuộc thật có thể thay bằng stub/fake khi mục tiêu là kiểm tra quyết định của lớp đang xét. | Hợp đồng đầu vào, kết quả mong đợi và ý nghĩa của lỗi. |
| Assertion kiểm tra chi tiết ngoài mục tiêu của ca kiểm thử hiện tại có thể tách sang ca khác. | Assertion chứng minh hành vi cốt lõi đang được mô tả. |
| Dữ liệu có thể thay bằng giá trị nhỏ, rõ và dễ tính. | Quan hệ giữa dữ liệu và kết quả theo oracle đã xác nhận. |

Không bỏ qua trường hợp biên chỉ vì nó làm kiểm thử khó đọc. Nếu lỗi chỉ xuất hiện tại đúng ngưỡng, giá trị ngưỡng là phần thiết yếu của ca kiểm thử. Nếu hành vi cần kiểm tra là “không gửi yêu cầu thanh toán khi hàng hết”, tương tác không gọi cổng thanh toán là một phần của hợp đồng cần giữ lại.

## Quy trình giảm phạm vi trong bước Red

Khi kiểm thử thất bại và chưa rõ bước tiếp theo, hãy thực hiện tuần tự:

1. **Đọc lại tên kiểm thử và oracle.** Viết thành một câu: với điều kiện nào, thành phần nào phải tạo ra kết quả gì? Nếu không thể viết rõ câu này, yêu cầu có thể chưa đủ cụ thể.
2. **Xác nhận lỗi có thể tái hiện.** Chạy riêng kiểm thử thất bại. Ghi lại đầu vào, expected, actual và thông báo lỗi. Phân biệt assertion thất bại với lỗi biên dịch, thiết lập hoặc môi trường.
3. **Tách các hành vi độc lập.** Nếu một ca kiểm thử kiểm tra nhiều quy tắc, tạo một ca riêng cho từng quy tắc có kết quả độc lập.
4. **Thu nhỏ dữ liệu.** Giảm số lượng đối tượng, trường và bước chuẩn bị; giữ lại dữ liệu tối thiểu vẫn tái hiện được lỗi.
5. **Cô lập phụ thuộc.** Nếu mục tiêu là quyết định của một lớp, thay dịch vụ ngoài bằng stub hoặc fake để điều khiển kết quả.
6. **Giữ một hành vi và assertion trọng tâm.** Đảm bảo tên kiểm thử, đầu vào và assertion cùng mô tả một quy tắc.
7. **Chạy lại và kiểm tra tín hiệu Red.** Kiểm thử phải vẫn thất bại vì hành vi chưa được triển khai hoặc đang sai. Nếu nó chuyển sang xanh, kiểm tra xem thao tác thu nhỏ có vô tình bỏ mất điều kiện gây lỗi hay không.
8. **Chọn bước triển khai nhỏ nhất.** Khi đã xác định được quy tắc, sửa lượng mã vừa đủ để làm kiểm thử đạt, rồi chạy lại các kiểm thử liên quan.

```mermaid
flowchart TD
    A[Kiểm thử thất bại, chưa rõ bước sửa] --> B[Đọc expected, actual và oracle]
    B --> C{Thất bại đúng do assertion?}
    C -->|Không| D[Sửa discovery, setup hoặc môi trường]
    D --> B
    C -->|Có| E[Tách hành vi và thu nhỏ dữ liệu]
    E --> F[Cô lập phụ thuộc không liên quan]
    F --> G[Chạy lại ca kiểm thử nhỏ]
    G --> H{Vẫn tái hiện đúng lỗi?}
    H -->|Không| I[Khôi phục điều kiện thiết yếu]
    I --> E
    H -->|Có| J[Xác định quy tắc nhỏ cần triển khai]
    J --> K[Viết mã tối thiểu để Green]
    K --> L[Refactor và chạy kiểm thử liên quan]
```

## Ví dụ: thu nhỏ kiểm thử tính tổng đơn hàng

Giả sử một luồng checkout có nhiều quy tắc: tính tổng các dòng hàng, áp dụng giảm giá thành viên, kiểm tra mã khuyến mãi, tính phí giao hàng, tính thuế và gọi cổng thanh toán. Một kiểm thử đầu cuối có thể tạo nhiều sản phẩm, tài khoản thành viên, mã giảm giá và dịch vụ giả lập, sau đó kiểm tra tổng tiền cuối cùng.

Nếu tổng tiền sai, có nhiều khả năng: giá dòng hàng sai, giảm giá sai, phí giao hàng sai, thuế sai hoặc một quy tắc được áp dụng sai thứ tự. Kết quả thất bại chưa chỉ ra bước triển khai tiếp theo.

### Ca kiểm thử quá rộng

Ví dụ dưới đây minh họa một kiểm thử có nhiều trách nhiệm:

```java
@Test
void completesCheckoutForMemberUsingPromotion() {
    Cart cart = cartWithThreeProducts();
    Customer member = activeMember();
    Promotion promotion = validPromotion("SAVE10");

    CheckoutResult result = checkoutService.checkout(
            member,
            cart,
            promotion.code()
    );

    assertEquals(270_000, result.subtotal());
    assertEquals(27_000, result.discount());
    assertEquals(30_000, result.shippingFee());
    assertEquals(273_000, result.total());
    assertEquals(PaymentStatus.AUTHORIZED, result.paymentStatus());
    verify(notificationGateway).sendReceipt(member.email(), result);
}
```

Khi `total` sai, cần lần theo nhiều phép tính và tương tác. Nếu mục tiêu hiện tại là xác nhận ngưỡng tối thiểu để áp dụng giảm giá, các sản phẩm, phí giao hàng, thanh toán và email đều làm ca kiểm thử rộng hơn mức cần thiết.

### Xác định một quy tắc nhỏ

Giả sử yêu cầu đã được xác nhận: đơn hàng có subtotal từ 200.000 đồng trở lên được giảm 10%; đơn hàng thấp hơn ngưỡng không được giảm. Ta tách quy tắc này thành một chính sách độc lập và kiểm thử đúng tại ngưỡng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesTenPercentAtMinimumSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }
}
```

Giả sử mã hiện tại đang dùng điều kiện sai:

```java
final class DiscountPolicy {
    int discountFor(int subtotal) {
        if (subtotal <= 200_000) {
            return 0;
        }
        return subtotal / 10;
    }
}
```

Kiểm thử sẽ báo `expected: 20000 but was: 0`. Tín hiệu này chỉ ra chính xác điều kiện so sánh tại ngưỡng. Bước Green nhỏ nhất là đổi `subtotal <= 200_000` thành `subtotal < 200_000`:

```java
final class DiscountPolicy {
    int discountFor(int subtotal) {
        if (subtotal < 200_000) {
            return 0;
        }
        return subtotal / 10;
    }
}
```

Sau khi kiểm thử mục tiêu đạt, bổ sung hoặc chạy các trường hợp sát ngưỡng để bảo vệ cả hai phía:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
            "199999, 0",
            "200000, 20000",
            "200001, 20000"
    })
    void calculatesDiscountAtAndAroundMinimum(
            int subtotal,
            int expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
```

Ví dụ này cho thấy việc thu nhỏ không làm mất yêu cầu ban đầu. Ta chỉ tách một quy tắc tính giảm giá ra khỏi luồng checkout nhiều thành phần, giải quyết nó bằng vòng Red–Green–Refactor nhỏ, rồi có thể quay lại kiểm thử tích hợp để xác nhận các phần phối hợp đúng.

## Thu nhỏ dữ liệu mà vẫn giữ được lỗi

Một ca kiểm thử đôi khi thất bại với một tập dữ liệu lớn. Thay vì đọc toàn bộ dữ liệu, hãy tìm phần tối thiểu vẫn làm lỗi xuất hiện.

Ví dụ, một hàm lọc đơn hàng sai khi xử lý danh sách hàng nghìn phần tử. Có thể giảm dần:

- Từ hàng nghìn đơn hàng xuống vài chục đơn hàng.
- Từ vài chục xuống hai hoặc ba đơn hàng có liên quan.
- Bỏ các trường không ảnh hưởng đến điều kiện lọc.
- Thay ngày giờ, mã và số tiền bằng các giá trị nhỏ, dễ kiểm tra.
- Giữ lại thứ tự, giá trị biên hoặc quan hệ trùng lặp nếu đó là nguyên nhân.

Sau mỗi lần thu nhỏ, chạy lại kiểm thử. Nếu lỗi biến mất, điều kiện vừa bỏ có thể là một phần của nguyên nhân; khôi phục nó và thử loại bỏ một phần khác. Với dữ liệu rất lớn, có thể chia tập thành các phần và lần lượt loại bỏ phần không cần thiết, tương tự kỹ thuật *delta debugging*. Không cần công cụ đặc biệt cho ca nhỏ; nguyên tắc là thay đổi một nhóm dữ liệu tại một thời điểm và kiểm tra xem lỗi còn hay không.

Ví dụ, nếu lỗi chỉ xuất hiện khi có hai đơn hàng cùng mã khách hàng, không được thu nhỏ dữ liệu thành một đơn hàng rồi kết luận đã tìm ra hành vi. Quan hệ giữa hai bản ghi là điều kiện thiết yếu cần giữ lại. Ca kiểm thử tối thiểu có thể chỉ gồm đúng hai bản ghi đó.

## Tách một ca kiểm thử thành các hành vi nhỏ

Một phương thức kiểm thử có thể kiểm tra nhiều kết quả độc lập. Khi một assertion thất bại, các assertion còn lại có thể làm nhiễu việc đọc kết quả hoặc che khuất bước tiếp theo. Hãy cân nhắc tách theo hành vi:

```java
@Test
void calculatesOrderSummary() {
    OrderSummary summary = service.summarize(sampleOrder());

    assertEquals(3, summary.itemCount());
    assertEquals(150_000, summary.subtotal());
    assertEquals(30_000, summary.shippingFee());
    assertEquals(180_000, summary.total());
}
```

Nếu các kết quả đại diện cho những quy tắc có thể thay đổi độc lập, có thể tách:

```java
@Test
void countsOrderItems() {
    assertEquals(3, service.summarize(sampleOrder()).itemCount());
}

@Test
void calculatesOrderSubtotal() {
    assertEquals(150_000, service.summarize(sampleOrder()).subtotal());
}

@Test
void calculatesShippingFeeForOrder() {
    assertEquals(30_000, service.summarize(sampleOrder()).shippingFee());
}
```

Nếu việc gọi `summarize` ba lần tạo ra cùng một trạng thái và không tốn kém, cách viết này dễ hiểu. Nếu setup quá đắt hoặc kết quả phụ thuộc vào cùng một thao tác, có thể dùng fixture chung bất biến hoặc một assertion nhóm với `assertAll`. Không tách máy móc mỗi assertion thành một test nếu chúng thực sự mô tả cùng một hợp đồng và việc lặp setup làm kiểm thử khó bảo trì hơn.

## Cô lập phụ thuộc để làm rõ bước triển khai

Nếu một kiểm thử gọi cơ sở dữ liệu, API, đồng hồ hệ thống hoặc hệ thống thanh toán, kết quả có thể bị chi phối bởi nhiều thành phần. Khi mục tiêu là logic của lớp đang kiểm tra, truyền phụ thuộc qua constructor hoặc tham số và dùng test double để kiểm soát phản hồi.

Ví dụ, một dịch vụ đặt hàng cần kiểm tra tồn kho trước khi tạo đơn:

```java
interface StockGateway {
    boolean hasStock(String sku);
}

final class OrderService {
    private final StockGateway stock;

    OrderService(StockGateway stock) {
        this.stock = stock;
    }

    void place(String sku) {
        if (!stock.hasStock(sku)) {
            throw new IllegalStateException("Out of stock");
        }
        // Tiếp tục tạo đơn hàng.
    }
}
```

Nếu mục tiêu là xác nhận hành vi hết hàng, dùng stub đơn giản:

```java
@Test
void rejectsOrderWhenStockIsUnavailable() {
    OrderService service = new OrderService(sku -> false);

    assertThrows(
            IllegalStateException.class,
            () -> service.place("SKU-1")
    );
}
```

Ca kiểm thử này không cần khởi động kho dữ liệu thật, tạo sản phẩm hay gọi API. Nó tập trung vào quyết định của `OrderService`. Sau đó, một kiểm thử tích hợp riêng có thể xác nhận adapter `StockGateway` truy vấn dịch vụ kho hàng đúng cách.

Không cô lập phụ thuộc nếu chính hành vi cần kiểm tra nằm ở ranh giới đó. Nếu đang kiểm tra repository chuyển kết quả truy vấn thành `Optional.empty()` hoặc chuyển lỗi kết nối thành ngoại lệ ứng dụng, cần kiểm thử adapter với công nghệ thật hoặc môi trường tích hợp thích hợp.

## Xử lý kiểm thử tham số khi chỉ một trường hợp thất bại

Kiểm thử tham số giúp chạy một quy tắc với nhiều đầu vào. Khi một hàng dữ liệu thất bại, hãy dùng thông tin đầu vào trong báo cáo để tái hiện chính hàng đó. Sau khi tìm ra nguyên nhân, vẫn giữ hàng dữ liệu trong bộ kiểm thử tham số nếu nó đại diện cho một ranh giới hoặc nhóm tương đương cần bảo vệ.

Ví dụ:

```java
@ParameterizedTest
@CsvSource({
        "199999, 0",
        "200000, 20000",
        "200001, 20000",
        "500000, 50000"
})
void calculatesDiscount(int subtotal, int expected) {
    assertEquals(expected, policy.discountFor(subtotal));
}
```

Nếu chỉ hàng `200000` thất bại, có thể chạy riêng trường hợp đó bằng một phương thức test tạm thời hoặc dùng bộ lọc dữ liệu của thư viện kiểm thử. Khi đã hiểu lỗi, đưa trường hợp về bộ dữ liệu chung và đặt tên phương thức đủ rõ. Không xóa hàng thất bại chỉ để báo cáo tổng thể chuyển sang xanh.

Với JUnit 5, có thể thêm thông điệp assertion chứa đầu vào để báo cáo dễ đọc:

```java
assertEquals(
        expected,
        policy.discountFor(subtotal),
        "Sai kết quả tại subtotal=" + subtotal
);
```

## Chọn đúng mức kiểm thử

Giảm phạm vi cũng là chọn đúng cấp kiểm thử cho câu hỏi cần trả lời:

| Cấp kiểm thử | Dùng khi | Cách thu nhỏ phù hợp |
|---|---|---|
| Unit test | Cần xác nhận một quy tắc hoặc quyết định của một thành phần. | Dùng dữ liệu tối thiểu và stub/fake cho phụ thuộc. |
| Integration test | Cần xác nhận hai hay nhiều thành phần phối hợp tại ranh giới. | Giữ đúng adapter và dịch vụ cần kiểm tra; loại các thành phần không liên quan. |
| Acceptance/end-to-end | Cần xác nhận luồng nghiệp vụ hoàn chỉnh từ góc nhìn người dùng. | Giảm số bước và dữ liệu của kịch bản nhưng giữ các ranh giới thực thuộc mục tiêu. |

Không phải lúc nào cũng nên chuyển một kiểm thử đầu cuối thành unit test. Nếu lỗi liên quan đến serialization, cấu hình kết nối hoặc giao dịch cơ sở dữ liệu, một unit test với mock không thể chứng minh ranh giới thật hoạt động. Có thể tạo một unit test nhỏ để làm rõ logic và giữ thêm một integration test để bảo vệ hợp đồng tích hợp.

## Khi đã thu nhỏ mà vẫn chưa biết kết quả đúng

Có lúc ca kiểm thử đã nhỏ nhưng vẫn không rõ nên mong đợi kết quả nào. Đây có thể là vấn đề của yêu cầu chứ không phải kích thước kiểm thử.

Ví dụ, chính sách ghi “mã giảm giá có hiệu lực đến ngày 30/06” chưa xác định mã còn hiệu lực trong toàn bộ ngày 30/06 hay hết hiệu lực ngay khi bắt đầu ngày đó. Không nên tự chọn expected dựa trên cách triển khai hiện tại. Ghi lại câu hỏi, làm rõ múi giờ và thời điểm kết thúc với chủ sở hữu quy tắc, sau đó mới hoàn thiện oracle.

Các dấu hiệu cần làm rõ yêu cầu:

- Hai cách hiểu đều hợp lý nhưng tạo kết quả khác nhau.
- Đặc tả, ví dụ và hành vi hiện tại mâu thuẫn nhau.
- Không rõ đơn vị, độ chính xác, thời điểm áp dụng hoặc thứ tự ưu tiên quy tắc.
- Không xác định được điều gì phải xảy ra khi phụ thuộc không sẵn sàng.
- Kiểm thử chỉ đạt khi thay đổi expected tùy ý.

Trong thời gian chờ làm rõ, có thể viết kiểm thử cho phần hợp đồng đã rõ và đánh dấu phần còn lại cần quyết định. Không để một assertion phỏng đoán trở thành quy tắc ngầm của hệ thống.

## Những cách thu nhỏ làm mất giá trị kiểm thử

- **Xóa assertion đang thất bại:** kiểm thử có thể xanh nhưng hành vi cần bảo vệ đã biến mất. Giữ assertion cốt lõi và điều tra nguyên nhân.
- **Đổi expected theo actual:** chỉ cập nhật khi oracle hoặc yêu cầu đã thay đổi và được xác nhận.
- **Bỏ giá trị biên:** lỗi thường nằm ở dấu so sánh hoặc thời điểm chuyển trạng thái. Giữ giá trị làm kích hoạt ranh giới.
- **Thay phụ thuộc thật trong kiểm thử tích hợp:** có thể loại bỏ chính ranh giới đang cần xác nhận. Dùng test double ở cấp unit, giữ integration test riêng.
- **Thu nhỏ dữ liệu đến mức không còn tái hiện:** thay đổi từng phần và chạy lại sau mỗi bước; khôi phục điều kiện thiết yếu khi lỗi biến mất.
- **Gộp nhiều hành vi trở lại một test:** làm cho báo cáo khó chẩn đoán. Giữ các hành vi độc lập thành ca riêng khi điều đó cải thiện khả năng đọc.
- **Tạo test chỉ để ép mã hiện tại đạt:** kiểm thử phải bắt nguồn từ hành vi mong đợi, không phải từ kết quả ngẫu nhiên của implementation.
- **Nhầm lỗi setup với Red:** lỗi biên dịch, discovery hoặc kết nối không chứng minh hành vi sản phẩm đang thiếu. Sửa điều kiện chạy trước khi đánh giá assertion.

## Checklist trước khi chuyển từ Red sang Green

- [ ] Tôi có thể mô tả ca kiểm thử bằng một hành vi và kết quả mong đợi rõ ràng.
- [ ] Oracle đến từ yêu cầu, quy tắc nghiệp vụ hoặc nguồn đã được xác nhận.
- [ ] Tôi đã chạy riêng kiểm thử và xác nhận nó thất bại vì assertion liên quan.
- [ ] Dữ liệu đầu vào đã được giảm đến mức tối thiểu vẫn tái hiện lỗi.
- [ ] Những phụ thuộc không thuộc mục tiêu đã được cô lập phù hợp.
- [ ] Tôi biết điều kiện hoặc nhánh nhỏ nào cần thay đổi để kiểm thử đạt.
- [ ] Tôi không bỏ assertion hoặc trường hợp biên chỉ để làm kiểm thử xanh.
- [ ] Những hành vi độc lập đã được tách thành kiểm thử riêng hoặc có lý do rõ để nhóm chung.

Khi chưa xác định được bước triển khai tiếp theo, hãy quay lại ca kiểm thử và làm rõ từng phần: oracle, đầu vào, hành vi, phụ thuộc và assertion. Một ca kiểm thử nhỏ nhưng vẫn tái hiện đúng lỗi sẽ chỉ ra quy tắc cần triển khai, giúp bước Green có phạm vi vừa đủ và tạo nền tảng để refactor an toàn.
