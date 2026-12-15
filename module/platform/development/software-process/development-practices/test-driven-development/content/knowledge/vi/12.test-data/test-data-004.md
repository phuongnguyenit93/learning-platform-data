# Dùng dữ liệu minh họa có ý nghĩa nghiệp vụ

Dữ liệu kiểm thử không chỉ là những con số hoặc chuỗi được đưa vào một phương thức. Một bộ dữ liệu tốt thể hiện được tình huống mà người dùng hoặc hệ thống thực sự gặp, giữ các mối quan hệ hợp lý giữa những giá trị và giúp người đọc hiểu vì sao kết quả mong đợi là đúng. Dữ liệu như vậy làm cho kiểm thử dễ đọc, dễ rà soát và có khả năng phát hiện lỗi nghiệp vụ.

Trong Test-Driven Development (TDD), ví dụ kiểm thử là cách diễn đạt hành vi trước khi triển khai. Nếu dữ liệu chỉ gồm các giá trị tùy ý như `1`, `2`, `foo` hoặc `bar`, người đọc khó biết ví dụ đang đại diện cho trường hợp nào. Dùng dữ liệu có ý nghĩa nghiệp vụ giúp nhóm kết nối yêu cầu với kiểm thử, nhận ra những giả định chưa rõ và chọn được trường hợp có giá trị trong chu trình Red–Green–Refactor.

Bài học thuộc phần **Dữ liệu kiểm thử** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Nội dung tập trung vào cách tạo dữ liệu minh họa, giữ dữ liệu nhất quán, chọn giá trị đại diện và giá trị biên, tổ chức fixture trong JUnit 5, cùng những nguyên tắc an toàn và dễ bảo trì.

## Dữ liệu kiểm thử có ý nghĩa nghiệp vụ là gì?

Dữ liệu có ý nghĩa nghiệp vụ (business-meaningful test data) là dữ liệu được đặt tên và lựa chọn dựa trên các khái niệm, quy tắc và tình huống của miền ứng dụng. Người đọc có thể nhìn vào dữ liệu và hiểu nó đại diện cho khách hàng, đơn hàng, sản phẩm, khoản thanh toán, thời hạn hoặc trạng thái nào.

Ví dụ, kiểm thử chính sách vận chuyển có thể dùng:

```java
long subtotal = 500_000L;
long expectedShippingFee = 0L;
```

Hai giá trị này đã có ý nghĩa hơn `a = 500000` và `b = 0`, nhưng vẫn có thể làm rõ thêm đơn vị và vai trò:

```java
long eligibleGoodsSubtotalVnd = 500_000L;
long expectedShippingFeeVnd = 0L;
```

Khi dữ liệu gồm nhiều đối tượng, hãy chọn các giá trị có mối quan hệ hợp lý. Một đơn hàng có số lượng sản phẩm dương, giá sản phẩm phù hợp, tổng tiền khớp với số lượng và đơn giá; một khoản thanh toán phải liên quan đến đơn hàng đang được kiểm tra; thời hạn phải có quan hệ rõ ràng với thời điểm hiện tại trong ví dụ.

Dữ liệu nghiệp vụ tốt không nhất thiết phải giống dữ liệu sản xuất. Nó cần phản ánh đúng quy tắc và ngữ cảnh cần kiểm tra, đồng thời được tạo an toàn, có thể lặp lại và không chứa thông tin cá nhân thật.

## Vì sao dữ liệu có ý nghĩa giúp kiểm thử tốt hơn?

**Dễ hiểu ý định.** Tên như `eligibleGoodsSubtotalVnd` cho biết con số dùng để xét ngưỡng miễn phí vận chuyển. Người xem không phải lần theo mã để đoán `value1` hoặc `amount` đại diện cho điều gì.

**Phát hiện giả định sai.** Khi dữ liệu mô tả một đơn hàng cụ thể, nhóm dễ nhận ra tổng tiền, mã giảm giá, khu vực giao hàng hoặc trạng thái không nhất quán. Một bộ dữ liệu tùy ý có thể che giấu những mối quan hệ này.

**Tập trung vào quy tắc nghiệp vụ.** Ví dụ có thể nói rõ một đơn hàng đạt ngưỡng, một sản phẩm bị loại trừ hoặc một khách hàng chưa xác minh. Điều này giúp assertion phản ánh hành vi mà người dùng quan tâm.

**Hỗ trợ trao đổi và code review.** Người làm sản phẩm, lập trình viên và người kiểm thử có thể đọc cùng một tình huống và thảo luận xem kết quả mong đợi có đúng chính sách hay không.

**Giảm chi phí bảo trì.** Dữ liệu có tên rõ ràng, được tổ chức hợp lý giúp người bảo trì hiểu vì sao một giá trị được chọn và sửa nó khi quy tắc thay đổi.

## Chọn dữ liệu từ một tình huống nghiệp vụ cụ thể

Hãy bắt đầu bằng hành vi cần kiểm tra, sau đó mô tả bối cảnh và chọn dữ liệu đủ để thể hiện hành vi đó. Ví dụ, một cửa hàng áp dụng chính sách vận chuyển:

- Đơn hàng có tổng tiền hàng đủ điều kiện dưới 500.000 đồng chịu phí tiêu chuẩn 30.000 đồng.
- Đơn hàng có tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên được miễn phí vận chuyển.
- Sản phẩm bị loại trừ khỏi chương trình không được tính vào tổng tiền xét ngưỡng.

Đây là chính sách minh họa cho bài học; dự án thực tế cần dùng quy tắc đã được người phụ trách nghiệp vụ xác nhận. Từ chính sách đó, nhóm có thể xây dựng các tình huống:

| Tình huống | Dữ liệu minh họa | Kết quả mong đợi |
|---|---|---|
| Đơn hàng dưới ngưỡng | Hai gói cà phê 180.000 đồng và một phụ kiện 139.999 đồng, đều đủ điều kiện | Phí tiêu chuẩn 30.000 đồng |
| Đúng ngưỡng | Hai gói cà phê 180.000 đồng và một phụ kiện 140.000 đồng, đều đủ điều kiện | Miễn phí vận chuyển |
| Trên ngưỡng | Hai gói cà phê 180.000 đồng và một phụ kiện 141.000 đồng, đều đủ điều kiện | Miễn phí vận chuyển |
| Có sản phẩm bị loại trừ | Hàng đủ điều kiện 360.000 đồng và thẻ quà tặng 200.000 đồng không đủ điều kiện | Phí tiêu chuẩn 30.000 đồng nếu chính sách loại thẻ quà tặng khỏi ngưỡng |

Những ví dụ này cho biết con số đến từ sản phẩm nào và vì sao kết quả phải như vậy. Trường hợp thẻ quà tặng cũng thể hiện một quy tắc riêng: tổng giá trị giỏ hàng có thể vượt ngưỡng nhưng tổng tiền đủ điều kiện vẫn thấp hơn ngưỡng.

Khi yêu cầu chưa làm rõ cách tính tổng tiền, cách xử lý sản phẩm bị loại trừ hoặc thời điểm áp dụng giảm giá, hãy ghi câu hỏi và xác nhận trước khi cố định kết quả mong đợi. Dữ liệu cụ thể giúp đặt câu hỏi, nhưng không tự thay thế quyết định nghiệp vụ.

## Giữ dữ liệu nhất quán và có quan hệ hợp lý

Một bộ dữ liệu có ý nghĩa cần thỏa mãn các quan hệ giữa những trường liên quan. Nếu đơn hàng có hai sản phẩm, tổng tiền phải tương ứng với số lượng và đơn giá; nếu trạng thái là `PAID`, phải có dữ liệu thanh toán phù hợp; nếu ngày giao hàng trước ngày đặt hàng thì cần có lý do hoặc đó là tình huống dữ liệu không hợp lệ đang được kiểm tra.

Ví dụ về các quan hệ cần chú ý:

| Đối tượng | Quan hệ cần nhất quán | Ví dụ dữ liệu |
|---|---|---|
| Đơn hàng | Tổng tiền hàng khớp số lượng nhân đơn giá | 2 sản phẩm × 180.000 đồng = 360.000 đồng |
| Thanh toán | Số tiền thanh toán liên quan đến tổng tiền phải trả | Đơn 500.000 đồng, đã thanh toán 500.000 đồng |
| Tồn kho | Số lượng có sẵn không âm và đủ để đáp ứng đơn hợp lệ | Tồn kho 8 chiếc, đặt mua 3 chiếc |
| Thời hạn | Thời điểm tạo và hết hạn có thứ tự hợp lý | Tạo lúc 09:00, hết hạn lúc 10:00 cùng ngày |
| Tài khoản | Trạng thái và thuộc tính phù hợp với quy tắc | Tài khoản chưa xác minh không được thực hiện hành động yêu cầu xác minh |

Không phải mọi bộ dữ liệu đều cần chứa toàn bộ trường của một đối tượng. Chỉ tạo dữ liệu cần thiết cho hành vi đang kiểm tra. Dữ liệu quá lớn làm người đọc khó tìm ra yếu tố có ảnh hưởng đến kết quả và khiến kiểm thử dễ bị phụ thuộc vào các thuộc tính không liên quan.

Khi cố ý tạo dữ liệu không nhất quán để kiểm tra xác thực, hãy làm rõ đó là tình huống lỗi. Ví dụ, một kiểm thử xác nhận hệ thống từ chối đơn hàng có số lượng bằng `0` nên dùng tên thể hiện rõ dữ liệu không hợp lệ. Không nên để dữ liệu sai ngẫu nhiên xuất hiện trong kiểm thử vốn nhằm xác minh luồng thành công.

## Dùng tên có ý nghĩa thay cho giá trị khó hiểu

Tên biến, hằng số và phương thức tạo dữ liệu nên diễn đạt vai trò của dữ liệu trong tình huống. So sánh:

```java
long a = 499_999L;
long b = 30_000L;
assertEquals(b, policy.feeFor(a));
```

Với:

```java
long eligibleGoodsSubtotalBelowThresholdVnd = 499_999L;
long standardShippingFeeVnd = 30_000L;

assertEquals(
    standardShippingFeeVnd,
    policy.feeFor(eligibleGoodsSubtotalBelowThresholdVnd)
);
```

Phiên bản thứ hai giúp người đọc hiểu ngay dữ liệu đại diện cho điều gì. Hãy đưa đơn vị vào tên khi nó ngăn nhầm lẫn, chẳng hạn `amountVnd`, `durationSeconds` hoặc `createdAtUtc`. Không cần lặp lại đơn vị nếu kiểu dữ liệu hoặc đối tượng miền đã thể hiện rõ điều đó.

Tên cũng nên thể hiện vai trò kỳ vọng: `expectedFee`, `actualFee`, `eligibleSubtotal`, `ineligibleGiftCard`. Tránh các tên chung như `data`, `value`, `obj`, `test1` hoặc `sample` khi chúng không giúp hiểu tình huống.

## Tạo dữ liệu với JUnit 5

JUnit 5 hỗ trợ nhiều cách tổ chức dữ liệu. Với một ví dụ nhỏ, có thể khai báo trực tiếp trong phương thức kiểm thử. Khi cùng một quy tắc cần nhiều giá trị, dùng kiểm thử tham số hóa. Khi dữ liệu gồm nhiều đối tượng hoặc cần tạo theo cấu trúc, dùng phương thức factory, builder hoặc fixture.

### Dữ liệu trực tiếp trong kiểm thử

Đối với một tình huống đơn giản, đặt dữ liệu ngay cạnh hành động và assertion:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeWhenEligibleGoodsSubtotalIsBelowThreshold() {
        List<CartLine> cart = List.of(
            new CartLine("COFFEE-250G", 2, 180_000L, true),
            new CartLine("FILTER-01", 1, 139_999L, true)
        );

        long actualFee = policy.feeFor(cart);

        assertEquals(30_000L, actualFee);
    }
}
```

Trong ví dụ này, mỗi `CartLine` gồm mã sản phẩm, số lượng, đơn giá theo VND và trạng thái đủ điều kiện miễn phí. Hai gói cà phê có giá 180.000 đồng mỗi gói, cộng phụ kiện 139.999 đồng tạo thành tổng tiền đủ điều kiện 499.999 đồng. Người đọc có thể kiểm tra phép tính và hiểu vì sao phí tiêu chuẩn được áp dụng.

Đoạn mã giả định `CartLine` và `ShippingFeePolicy` là các kiểu miền của ví dụ. Trong dự án thật, hãy sử dụng kiểu và factory hiện có của dự án thay vì tạo thêm lớp chỉ để phục vụ một kiểm thử đơn giản.

### Dùng kiểm thử tham số hóa cho cùng một quy tắc

Khi nhiều giá trị đầu vào cùng kiểm tra một quy tắc, `@ParameterizedTest` và `@CsvSource` giúp biểu diễn các ví dụ gọn gàng:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeThresholdTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest(name = "subtotal={0} VND, fee={1} VND")
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void appliesFreeShippingThreshold(long eligibleSubtotalVnd,
                                      long expectedFeeVnd) {
        long actualFeeVnd = policy.feeForEligibleSubtotal(eligibleSubtotalVnd);

        assertEquals(expectedFeeVnd, actualFeeVnd);
    }
}
```

Các giá trị 499.999, 500.000 và 500.001 đồng lần lượt đại diện cho ngay dưới, đúng tại và ngay trên ngưỡng. Tên tham số và tên lần chạy giúp người đọc hiểu đơn vị và ý nghĩa của từng dòng. Nếu cần kiểm tra mối quan hệ giữa nhiều sản phẩm, mã giảm giá và trạng thái đủ điều kiện, một `@MethodSource` trả về các đối tượng hoặc `Arguments` có thể dễ đọc hơn một bảng CSV nhiều cột.

### Dùng phương thức factory hoặc builder

Khi một đối tượng cần nhiều trường, hãy tạo factory có tên theo tình huống hoặc builder để người đọc chỉ phải khai báo những thuộc tính quan trọng. Ví dụ minh họa:

```java
private static Cart aCartWithEligibleSubtotal(long subtotalVnd) {
    return Cart.builder()
        .addEligibleLine("COFFEE-250G", 2, 180_000L)
        .addEligibleLine("FILTER-01", 1, subtotalVnd - 360_000L)
        .build();
}
```

Tên `aCartWithEligibleSubtotal` cho biết mục đích của dữ liệu. Tuy nhiên, factory chỉ hợp lý nếu có thể tạo ra giỏ hàng hợp lệ cho các giá trị được truyền vào. Nếu giá trị nhỏ hơn 360.000 đồng, ví dụ này sẽ tạo đơn giá âm; cần giới hạn miền đầu vào, chọn cách chia sản phẩm khác hoặc dùng builder tổng quát hơn. Factory tạo dữ liệu không được âm thầm tạo ra một đối tượng sai hợp đồng.

Builder hữu ích khi đối tượng có nhiều thuộc tính tùy chọn hoặc nhiều mối quan hệ. Hãy giữ builder nhỏ và dùng ngôn ngữ miền, ví dụ `withVerifiedCustomer`, `addEligibleItem` hoặc `withPaidStatus`. Tránh builder khổng lồ có hàng chục phương thức không liên quan đến tình huống.

## Chọn giá trị đại diện và giá trị biên

Dữ liệu có ý nghĩa không có nghĩa là chỉ chọn các giá trị trông đẹp hoặc phổ biến. Bộ dữ liệu cần phản ánh các nhóm đầu vào và ranh giới có thể làm thay đổi quyết định.

Với ngưỡng miễn phí vận chuyển 500.000 đồng, các giá trị tiêu biểu gồm:

| Vai trò | Giá trị | Lý do chọn |
|---|---:|---|
| Thấp hơn ngưỡng | 499.999 đồng | Kiểm tra điều kiện ngay dưới ranh giới |
| Đúng ngưỡng | 500.000 đồng | Kiểm tra quy tắc có bao gồm giá trị bằng ngưỡng |
| Cao hơn ngưỡng | 500.001 đồng | Kiểm tra nhánh miễn phí sau ngưỡng |
| Giỏ không có hàng đủ điều kiện | 0 đồng đủ điều kiện | Kiểm tra cách xử lý khi không có giá trị được tính |

Giá trị `0` chỉ nên được dùng khi đó là trạng thái hợp lệ hoặc là trường hợp lỗi được quy định. Nếu giỏ hàng rỗng không được phép đưa vào tính phí, hãy kiểm tra hành vi từ chối giỏ hàng rỗng thay vì giả định hệ thống phải thu phí tiêu chuẩn.

Với dữ liệu ngày giờ, chọn thời điểm ngay trước, đúng tại và ngay sau hạn. Với số lượng, cân nhắc giá trị nhỏ nhất hợp lệ, bằng không, âm và giới hạn tối đa. Với văn bản, cân nhắc chuỗi rỗng, khoảng trắng, ký tự Unicode, độ dài biên và định dạng không hợp lệ. Mỗi giá trị nên đại diện cho một điều kiện có ý nghĩa, không chỉ tăng số lượng dữ liệu.

## Giữ dữ liệu kiểm thử ổn định và lặp lại được

Kiểm thử nên cho cùng kết quả khi chạy lại trong cùng điều kiện. Dữ liệu phụ thuộc vào thời gian hiện tại, số ngẫu nhiên, thứ tự thực thi hoặc trạng thái dùng chung có thể làm kết quả chập chờn.

Một số thực hành hữu ích:

- **Dùng thời gian cố định:** truyền `Clock` hoặc nguồn thời gian vào thành phần để kiểm thử chính xác tại thời điểm cụ thể.
- **Kiểm soát số ngẫu nhiên:** truyền bộ sinh số có seed cố định hoặc cung cấp giá trị thay thế có thể dự đoán.
- **Tạo dữ liệu riêng cho từng kiểm thử:** tránh để một kiểm thử sửa đối tượng dùng chung khiến kiểm thử khác phụ thuộc thứ tự chạy.
- **Khởi tạo trạng thái rõ ràng:** mỗi kiểm thử nên tự tạo dữ liệu cần thiết và dọn dẹp tài nguyên nếu có.
- **Tránh phụ thuộc môi trường:** không dùng tài khoản, dịch vụ hoặc dữ liệu sản xuất trong kiểm thử đơn vị.

Ví dụ với thời gian, thay vì gọi `Instant.now()` trực tiếp trong logic cần kiểm tra, có thể truyền `Clock`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T09:00:00Z"),
    ZoneOffset.UTC
);
```

Mốc thời gian cố định làm cho tình huống dễ hiểu và có thể tái hiện. Tên biến `fixedClock` cùng thời điểm UTC giúp người đọc biết chính xác điều kiện của kiểm thử.

## Bảo vệ dữ liệu cá nhân và bí mật

Dữ liệu có ý nghĩa nghiệp vụ không đồng nghĩa với việc sao chép dữ liệu thật. Tránh đưa thông tin cá nhân, dữ liệu khách hàng, số thẻ, thông tin xác thực, token hoặc bí mật từ môi trường sản xuất vào mã nguồn và bộ kiểm thử.

Hãy ưu tiên dữ liệu tổng hợp (synthetic data) được tạo cho mục đích kiểm thử. Nếu một hoạt động kiểm thử tích hợp thật sự cần bộ dữ liệu từ hệ thống khác, hãy dùng quy trình được phê duyệt để ẩn danh hoặc giả danh hóa, loại bỏ trường nhạy cảm và giới hạn quyền truy cập. Việc thay tên nhưng giữ nguyên số điện thoại, địa chỉ, mã định danh hoặc các thuộc tính có thể liên kết vẫn có thể để lộ danh tính.

Các nguyên tắc cơ bản:

- Không ghi mật khẩu, API key, access token hoặc thông tin xác thực thật vào fixture.
- Không dùng email, số điện thoại hoặc địa chỉ của người thật; dùng giá trị dành riêng cho kiểm thử theo quy ước của dự án.
- Không sao chép nguyên bộ dữ liệu sản xuất vào repository.
- Chỉ lưu những trường cần thiết để tái hiện tình huống.
- Nếu phải dùng dữ liệu đã biến đổi, kiểm tra rằng dữ liệu không còn khả năng nhận diện cá nhân theo chính sách áp dụng.

Dữ liệu tổng hợp vẫn có thể phản ánh cấu trúc và phân bố nghiệp vụ cần thiết mà không mang theo thông tin của khách hàng thật.

## Phân biệt dữ liệu kiểm thử với test double

Dữ liệu kiểm thử và test double thường được dùng cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Dữ liệu kiểm thử | Đầu vào và kỳ vọng dùng để xác minh hành vi | Đơn hàng 500.000 đồng, phí mong đợi 0 đồng |
| Stub | Cung cấp câu trả lời định trước từ phụ thuộc | Dịch vụ tra cứu trả về khu vực giao hàng được hỗ trợ |
| Fake | Thay phụ thuộc bằng triển khai đơn giản có thể hoạt động | Repository lưu đơn hàng trong bộ nhớ |
| Mock | Cho phép xác minh tương tác được mong đợi | Cổng thanh toán được gọi với đúng mã đơn hàng |

Một kiểm thử có thể dùng dữ liệu đơn hàng tổng hợp cùng một fake repository. Dữ liệu mô tả tình huống nghiệp vụ; fake repository thay thế cơ sở dữ liệu thật. Không nên coi việc tạo dữ liệu mẫu là đã cô lập được phụ thuộc, hoặc coi fake là dữ liệu đầu vào.

## Tổ chức fixture để dễ bảo trì

Fixture là dữ liệu và trạng thái chuẩn bị cho một kiểm thử. Cách tổ chức phụ thuộc vào độ phức tạp và mức độ tái sử dụng:

- **Dữ liệu cục bộ trong phương thức:** phù hợp với kiểm thử nhỏ, giúp nhìn thấy ngay đầu vào và kết quả.
- **Hằng số có tên:** phù hợp với ngưỡng, mức phí hoặc trạng thái được dùng lặp lại và có ý nghĩa chung.
- **Factory hoặc builder:** phù hợp với đối tượng miền có nhiều trường hoặc quan hệ.
- **`@MethodSource`:** phù hợp với bộ dữ liệu phức tạp cần tạo theo từng ví dụ hoặc cần mô tả riêng.
- **Tệp dữ liệu kiểm thử:** phù hợp khi bộ dữ liệu lớn, có cấu trúc hoặc được quản lý riêng, nhưng cần ghi rõ nguồn và ý nghĩa.

Không nên tạo một lớp `TestData` khổng lồ chứa mọi đối tượng cho toàn bộ bộ kiểm thử. Khi fixture dùng chung thay đổi, nhiều kiểm thử không liên quan có thể bị ảnh hưởng. Ưu tiên tạo dữ liệu gần nơi sử dụng và chỉ trích xuất khi có sự lặp lại thực sự.

Nếu dùng JUnit `@BeforeEach`, chỉ đưa vào đó phần khởi tạo chung cần thiết cho mọi kiểm thử trong lớp. Dữ liệu riêng của từng tình huống nên được đặt trong chính phương thức kiểm thử hoặc factory có tên rõ. Tránh chia sẻ đối tượng mutable giữa các kiểm thử.

## Những sai lầm thường gặp

- **Dùng giá trị vô nghĩa:** `x = 1`, `y = 2` không cho biết tình huống. Hãy đặt tên và chọn giá trị theo quy tắc nghiệp vụ.
- **Dữ liệu không nhất quán:** tổng tiền không khớp số lượng và đơn giá, hoặc trạng thái không phù hợp với dữ kiện khác. Hãy kiểm tra quan hệ giữa các trường.
- **Dùng quá nhiều dữ liệu:** fixture lớn che khuất yếu tố ảnh hưởng đến kết quả. Chỉ chuẩn bị dữ liệu cần thiết cho hành vi.
- **Dùng dữ liệu sản xuất không an toàn:** thông tin cá nhân hoặc bí mật có thể bị lưu vào repository. Hãy dùng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo chính sách.
- **Kỳ vọng được tính bằng chính logic sản phẩm:** cùng một lỗi có thể xuất hiện ở cả kết quả thực tế và kết quả mong đợi. Hãy ghi rõ kỳ vọng độc lập.
- **Dữ liệu phụ thuộc thời gian thật:** kiểm thử thay đổi theo thời điểm chạy. Hãy dùng đồng hồ cố định hoặc nguồn thời gian có thể thay thế.
- **Dùng fixture mutable chung:** một kiểm thử làm thay đổi dữ liệu của kiểm thử khác. Hãy tạo đối tượng mới cho từng lần chạy.
- **Chỉ kiểm tra giá trị thông thường:** bỏ sót ngưỡng và trường hợp không hợp lệ. Hãy chọn ví dụ đại diện cho các phân vùng và ranh giới.
- **Factory tạo ra đối tượng sai hợp đồng:** giá trị đầu vào của factory có thể dẫn đến đơn giá âm hoặc trạng thái không hợp lệ ngoài ý muốn. Hãy kiểm tra miền giá trị và đặt tên rõ cho những trường hợp lỗi có chủ đích.
- **Nhầm dữ liệu với test double:** dữ liệu mẫu không thay thế phụ thuộc ngoài. Hãy xác định riêng đầu vào và các cộng tác viên cần cô lập.

## Quy trình tạo dữ liệu cho một vòng TDD

Có thể áp dụng trình tự sau cho từng hành vi:

1. **Xác định quy tắc:** viết rõ điều kiện và kết quả cần bảo vệ.
2. **Chọn tình huống:** xác định bối cảnh nghiệp vụ, dữ liệu đầu vào và hành động.
3. **Tạo dữ liệu có ý nghĩa:** dùng tên, đơn vị và mối quan hệ nhất quán; chỉ đưa vào các trường cần thiết.
4. **Xác định kỳ vọng độc lập:** ghi rõ giá trị, trạng thái hoặc lỗi mong đợi theo quy tắc đã xác nhận.
5. **Viết kiểm thử và chạy Red:** bảo đảm kiểm thử thất bại vì hành vi chưa được triển khai.
6. **Triển khai Green:** viết mã đủ dùng để đáp ứng ví dụ.
7. **Refactor và mở rộng:** cải thiện cấu trúc, sau đó bổ sung dữ liệu cho giá trị biên, nhánh khác hoặc rủi ro mới.
8. **Kiểm tra tính ổn định:** chạy lại độc lập, bảo đảm dữ liệu không phụ thuộc thứ tự hoặc môi trường.

Trong code review, người xem có thể hỏi: dữ liệu có phản ánh tình huống thật không, các giá trị có nhất quán không, vì sao chọn giá trị này, có cần thêm trường hợp biên không, dữ liệu có chứa thông tin nhạy cảm không và fixture có làm kiểm thử phụ thuộc vào nhau không.

## Checklist rà soát dữ liệu kiểm thử

- [ ] Mỗi giá trị có tên hoặc ngữ cảnh đủ rõ để người đọc hiểu ý nghĩa.
- [ ] Đơn vị đo và tiền tệ được thể hiện rõ khi cần.
- [ ] Các trường liên quan nhất quán với nhau.
- [ ] Dữ liệu chỉ chứa những thuộc tính cần cho hành vi đang kiểm tra.
- [ ] Có ví dụ đại diện và giá trị biên phù hợp với quy tắc.
- [ ] Kết quả mong đợi được xác định độc lập với logic đang kiểm tra.
- [ ] Dữ liệu được tạo tổng hợp hoặc xử lý an toàn, không chứa bí mật hay thông tin cá nhân thật.
- [ ] Thời gian, số ngẫu nhiên và trạng thái phụ thuộc được kiểm soát.
- [ ] Mỗi kiểm thử có dữ liệu riêng hoặc fixture bất biến, không chia sẻ trạng thái mutable ngoài ý muốn.
- [ ] Test double được dùng riêng để thay phụ thuộc, không nhầm với dữ liệu đầu vào.

## Kết luận

Dữ liệu kiểm thử có ý nghĩa nghiệp vụ giúp tình huống dễ đọc, nhất quán và gắn trực tiếp với quy tắc mà phần mềm phải thực hiện. Hãy chọn dữ liệu từ bối cảnh cụ thể, đặt tên có ý nghĩa, giữ quan hệ giữa các trường hợp lý, bao phủ giá trị đại diện và giá trị biên, đồng thời bảo đảm dữ liệu ổn định và an toàn. Khi dữ liệu và kết quả mong đợi được xác định rõ ngay từ bước Red, kiểm thử JUnit trở thành ví dụ đáng tin cậy để dẫn dắt triển khai ở Green và bảo vệ hành vi trong các lần refactor tiếp theo.
