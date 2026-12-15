# Tham số hóa các ví dụ và giữ từng trường hợp dễ nhận diện

Trong Test-Driven Development (TDD), một quy tắc thường cần được kiểm tra với nhiều đầu vào: dưới ngưỡng, đúng ngưỡng, trên ngưỡng, dữ liệu rỗng hoặc không hợp lệ. Viết một test riêng cho từng bộ dữ liệu giúp mỗi trường hợp có tên độc lập, nhưng có thể tạo nhiều đoạn Arrange–Act–Assert gần như giống nhau. Ngược lại, gom mọi dữ liệu vào một vòng lặp trong một test duy nhất có thể làm báo cáo khó chỉ ra trường hợp nào thất bại.

JUnit Jupiter cung cấp **parameterized test** để chạy cùng một hành vi với nhiều bộ dữ liệu, đồng thời báo cáo từng lần chạy riêng. Khi tham số hóa đúng cách, nhóm giảm mã lặp mà vẫn nhận ra được bối cảnh, đầu vào và kết quả mong đợi của từng trường hợp.

Bài này trình bày cách chọn dữ liệu kiểm thử, dùng các nguồn tham số của JUnit, đặt tên từng lần chạy, giữ expected độc lập và quyết định khi nào nên tham số hóa hoặc tách thành test riêng.

## 1. Vì sao cần tham số hóa dữ liệu?

Giả sử chính sách giao hàng quy định đơn hàng từ 500.000 đồng được miễn phí vận chuyển; đơn hàng thấp hơn phải trả 30.000 đồng. Một danh sách ví dụ có thể gồm:

| Nhãn trường hợp | Tổng tiền hàng | Phí mong đợi | Ý nghĩa |
|---|---:|---:|---|
| Ngay dưới ngưỡng | 499.999 | 30.000 | Vẫn phải trả phí |
| Đúng ngưỡng | 500.000 | 0 | Bắt đầu được miễn phí |
| Ngay trên ngưỡng | 500.001 | 0 | Tiếp tục được miễn phí |
| Đơn hàng lớn hơn | 800.000 | 0 | Quy tắc áp dụng cho giá trị cao hơn |

Cả bốn ví dụ đều kiểm tra cùng một quy tắc: phí giao hàng được tính theo tổng tiền. Chúng chỉ khác dữ liệu đầu vào và kết quả mong đợi. Đây là ứng viên phù hợp cho parameterized test.

Tham số hóa đem lại một số lợi ích:

- **Giảm lặp:** phần tạo đối tượng, gọi hành vi và assertion chỉ cần viết một lần.
- **Bao phủ nhiều ví dụ:** dễ bổ sung giá trị biên và các lớp dữ liệu tương đương.
- **Giữ một hợp đồng thống nhất:** tất cả bộ dữ liệu được kiểm tra bằng cùng cách diễn giải.
- **Báo cáo từng lần chạy:** khi đặt tên có nhãn, có thể biết bộ dữ liệu nào thất bại.
- **Dễ mở rộng:** thêm một hàng dữ liệu thường đơn giản hơn sao chép một phương thức test.

Tham số hóa không phải mục tiêu tự thân. Nếu các trường hợp có hành vi khác nhau, assertion khác nhau hoặc cách chuẩn bị khác nhau đáng kể, tách thành test riêng thường dễ đọc và chẩn đoán hơn.

## 2. Khi nào nên dùng một parameterized test?

Hãy tham số hóa khi các bộ dữ liệu cùng kiểm tra **một quy tắc và một loại kết quả**. Chẳng hạn:

- Nhiều mức tổng tiền cùng xác minh quy tắc miễn phí vận chuyển.
- Nhiều số lượng cùng xác minh phép tính tổng dòng hàng.
- Nhiều trạng thái cùng xác minh một chuyển đổi hợp lệ.
- Nhiều chuỗi đầu vào cùng xác minh quy tắc chuẩn hóa.
- Nhiều giá trị biên cùng xác minh một điều kiện so sánh.

Nên tách thành test riêng khi:

- Một trường hợp kiểm tra kết quả số, trường hợp khác kiểm tra ngoại lệ.
- Các trường hợp có tiền điều kiện hoặc hành động khác nhau.
- Một trường hợp có nhiều hậu điều kiện riêng cần được giải thích.
- Các bộ dữ liệu đại diện cho những quy tắc nghiệp vụ khác nhau.
- Một test tham số hóa có quá nhiều tham số, khiến mỗi dòng dữ liệu khó hiểu.
- Việc đặt tên từng lần chạy vẫn không làm rõ được ý nghĩa của các trường hợp.

Ví dụ, “đơn hàng dưới ngưỡng phải trả phí” và “tổng tiền âm phải bị từ chối” không nhất thiết thuộc cùng một parameterized test. Trường hợp đầu xác minh giá trị trả về; trường hợp sau có thể xác minh ngoại lệ và trạng thái. Hai hành vi nên được mô tả riêng để báo cáo cho biết chính xác quy tắc nào sai.

## 3. Dùng @ValueSource cho một tham số đơn giản

Khi test chỉ cần một tham số cùng kiểu, @ValueSource là lựa chọn ngắn gọn. Ví dụ, một hàm phân loại số lượng hợp lệ khi giá trị lớn hơn 0:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class QuantityValidationTest {

    @ParameterizedTest(name = "số lượng {0} là số dương hợp lệ")
    @ValueSource(ints = {1, 2, 5, 100})
    void acceptsPositiveQuantity(int quantity) {
        assertTrue(
            quantity > 0,
            "Dữ liệu của ca này phải là số lượng dương"
        );
    }
}
~~~

Trong ví dụ thực tế, assertion nên gọi hành vi của lớp sản xuất cần kiểm tra, ví dụ validator hoặc dịch vụ đặt hàng. Đoạn trên chỉ minh họa cách truyền nhiều giá trị vào cùng một phương thức test; nó không thay thế kiểm thử implementation bằng cách tự khẳng định điều kiện trên tham số.

@ValueSource hỗ trợ các kiểu nguyên thủy và một số kiểu đơn giản như String, Class hoặc enum theo các thuộc tính tương ứng của annotation. Khi cần nhiều tham số, expected result hoặc nhãn mô tả, hãy chọn nguồn dữ liệu phù hợp hơn.

## 4. Dùng @CsvSource khi mỗi trường hợp có đầu vào và expected

@CsvSource phù hợp khi một quy tắc cần nhiều cột dữ liệu, ví dụ đầu vào và kết quả mong đợi. Với chính sách giao hàng:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyTest {

    @ParameterizedTest(
        name = "[{index}] {0}: tổng tiền {1}, phí mong đợi {2}"
    )
    @CsvSource({
        "'ngay dưới ngưỡng', 499999, 30000",
        "'đúng ngưỡng', 500000, 0",
        "'ngay trên ngưỡng', 500001, 0",
        "'đơn hàng lớn', 800000, 0"
    })
    void calculatesShippingFee(
        String caseName,
        long subtotal,
        long expectedFee
    ) {
        ShippingPolicy policy = new ShippingPolicy();

        long actualFee = policy.shippingFee(subtotal);

        assertEquals(
            expectedFee,
            actualFee,
            () -> "Sai phí giao hàng ở trường hợp: " + caseName
        );
    }
}
~~~

Mỗi dòng dữ liệu chứa ba giá trị: nhãn trường hợp, tổng tiền và phí mong đợi. Nhãn được đưa vào tên lần chạy và message assertion. Nếu ca “đúng ngưỡng” thất bại, báo cáo chỉ rõ chính trường hợp đó thay vì chỉ ghi một phương thức test chung.

Khi dùng CSV, cần giữ thứ tự cột nhất quán với tham số phương thức. Nên chọn tên tham số có ý nghĩa như subtotal và expectedFee; tránh các tên chung chung như value1 hoặc input2.

Các chuỗi có dấu phẩy hoặc dấu nháy cần được đặt trong dấu nháy theo cú pháp CSV. Với dữ liệu phức tạp, nhiều trường tùy chọn hoặc đối tượng lồng nhau, @MethodSource thường dễ bảo trì hơn một dòng CSV dài.

## 5. Đặt tên từng lần chạy để giữ trường hợp dễ nhận diện

Một parameterized test có một tên phương thức nhưng tạo ra nhiều lần thực thi. Nếu không tùy chỉnh tên, báo cáo có thể chỉ hiển thị chỉ số hoặc cách biểu diễn tham số chưa đủ ý nghĩa.

Thuộc tính name của @ParameterizedTest hỗ trợ các placeholder thường dùng:

| Placeholder | Ý nghĩa |
|---|---|
| {index} | Số thứ tự lần chạy |
| {0} | Tham số đầu tiên |
| {1} | Tham số thứ hai |
| {2} | Tham số thứ ba |
| {arguments} | Danh sách các tham số của lần chạy |

Ví dụ:

~~~java
@ParameterizedTest(
    name = "[{index}] đơn hàng {0} đồng có phí {1} đồng"
)
@CsvSource({
    "499999, 30000",
    "500000, 0",
    "700000, 0"
})
void shippingFeeFollowsThreshold(long subtotal, long expectedFee) {
    // ...
}
~~~

Tên báo cáo có thể hiển thị dạng:

~~~text
[1] đơn hàng 499999 đồng có phí 30000 đồng
[2] đơn hàng 500000 đồng có phí 0 đồng
[3] đơn hàng 700000 đồng có phí 0 đồng
~~~

Với bộ dữ liệu có cùng giá trị nhưng khác ý nghĩa, chỉ hiển thị số có thể chưa đủ. Hãy thêm nhãn mô tả như “ngay dưới ngưỡng”, “đúng ngưỡng” hoặc “số lượng tối đa”. Tên từng lần chạy nên trả lời được câu hỏi “bộ dữ liệu nào thất bại và tại sao nó quan trọng?”.

Tránh đưa quá nhiều dữ liệu vào tên. Chỉ cần nhãn, giá trị biên hoặc thông tin phân biệt trường hợp. Expected và actual đã có thể được assertion hiển thị.

## 6. Dùng @MethodSource cho dữ liệu phức tạp

Khi dữ liệu gồm nhiều trường, đối tượng, collection hoặc giá trị khó biểu diễn trong CSV, dùng @MethodSource để cung cấp Stream, Collection, Iterable hoặc nguồn tham số phù hợp.

Ví dụ kiểm tra phí giao hàng theo khu vực:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RegionalShippingPolicyTest {

    static Stream<Arguments> shippingExamples() {
        return Stream.of(
            Arguments.of(
                "nội thành dưới ngưỡng",
                "INNER_CITY",
                300000L,
                20000L
            ),
            Arguments.of(
                "ngoại thành dưới ngưỡng",
                "SUBURB",
                300000L,
                35000L
            ),
            Arguments.of(
                "nội thành đạt ngưỡng",
                "INNER_CITY",
                500000L,
                0L
            )
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("shippingExamples")
    void calculatesFeeForRegion(
        String caseName,
        String region,
        long subtotal,
        long expectedFee
    ) {
        ShippingPolicy policy = new ShippingPolicy();

        long actualFee = policy.shippingFee(region, subtotal);

        assertEquals(
            expectedFee,
            actualFee,
            () -> "Sai chính sách giao hàng: " + caseName
        );
    }
}
~~~

Tên factory method shippingExamples cho biết đây là tập ví dụ của chính sách giao hàng. Mỗi Arguments.of chứa một nhãn và các giá trị tương ứng. Nhãn đầu tiên được dùng trong tên lần chạy để báo cáo dễ đọc.

Với JUnit Jupiter, method source nằm trong cùng lớp thường được khai báo static khi test dùng lifecycle mặc định. Nếu dùng @TestInstance với lifecycle phù hợp, có thể chọn phương thức instance theo quy tắc của JUnit. Để ví dụ dễ tái sử dụng và ít phụ thuộc cấu hình, factory static là lựa chọn phổ biến.

Nếu method source nằm ở lớp khác, có thể chỉ rõ tên lớp và phương thức trong @MethodSource. Cách này hữu ích khi dữ liệu được chia sẻ có chủ đích giữa nhiều test class, nhưng tránh tạo một kho dữ liệu chung quá lớn khiến nguồn gốc từng ví dụ khó hiểu.

## 7. Dùng @EnumSource khi quy tắc phụ thuộc enum

Nếu hành vi cần kiểm tra theo từng giá trị enum, @EnumSource giúp liệt kê rõ các trạng thái. Ví dụ, chỉ một số trạng thái đơn hàng được phép hủy:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderCancellationTest {

    @ParameterizedTest(name = "đơn hàng ở trạng thái {0} có thể hủy")
    @EnumSource(
        value = OrderStatus.class,
        names = {"PENDING", "CONFIRMED"}
    )
    void allowsCancellationForEligibleStatuses(OrderStatus status) {
        Order order = new Order(status);

        assertTrue(order.canBeCancelled());
    }
}
~~~

Có thể dùng các chế độ chọn hoặc loại trừ enum theo nhu cầu. Tuy nhiên, hãy cân nhắc việc liệt kê rõ các trạng thái được phép hay loại trừ. Nếu quy tắc là “chỉ PENDING và CONFIRMED được hủy”, danh sách cho phép thường giúp test thể hiện hợp đồng rõ ràng hơn. Khi enum có trạng thái mới, test sẽ buộc nhóm xem xét trạng thái đó thuộc quy tắc nào.

Nếu mỗi trạng thái có kết quả khác nhau, có thể dùng @MethodSource để ghép enum với expected result và nhãn mô tả.

## 8. Kiểm tra null, chuỗi rỗng và collection rỗng

JUnit Jupiter cung cấp một số nguồn dữ liệu chuyên biệt:

- @NullSource truyền giá trị null.
- @EmptySource truyền giá trị rỗng phù hợp với kiểu tham số được hỗ trợ, như String hoặc collection.
- @NullAndEmptySource kết hợp cả hai trường hợp.
- @ValueSource có thể bổ sung các giá trị cụ thể khác.

Ví dụ kiểm tra mã khuyến mãi bị từ chối khi null hoặc rỗng:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;

import static org.junit.jupiter.api.Assertions.assertFalse;

class PromotionCodeValidationTest {

    @ParameterizedTest(name = "từ chối mã khuyến mãi null hoặc rỗng")
    @NullAndEmptySource
    void rejectsMissingPromotionCode(String code) {
        PromotionCodeValidator validator = new PromotionCodeValidator();

        assertFalse(validator.isValid(code));
    }
}
~~~

Nếu cần kiểm tra cả chuỗi chỉ chứa khoảng trắng, có thể thêm @ValueSource(strings = {" ", "   "}) hoặc dùng @NullAndEmptySource kết hợp với @ValueSource bằng @NullAndEmptySource và @ValueSource trên cùng phương thức theo cấu hình JUnit phù hợp.

Cần phân biệt null, chuỗi rỗng và chuỗi chỉ có khoảng trắng. Chúng có thể là ba điều kiện khác nhau trong hợp đồng. Không gộp chúng chỉ vì đều trông giống “không có dữ liệu”; hãy xác nhận quy tắc nghiệp vụ trước.

## 9. Dùng Arguments và nhãn rõ ràng cho trường hợp có nhiều điều kiện

Với bộ dữ liệu phức tạp, một nhãn giải thích lý do tồn tại của mỗi ví dụ rất hữu ích. Ví dụ, khi kiểm tra giới hạn giữ hàng:

~~~java
static Stream<Arguments> reservationExamples() {
    return Stream.of(
        Arguments.of("một đơn vị", 8, 1, true, 7),
        Arguments.of("giữ hết tồn kho", 8, 8, true, 0),
        Arguments.of("vượt tồn kho một đơn vị", 8, 9, false, 8)
    );
}

@ParameterizedTest(name = "[{index}] {0}")
@MethodSource("reservationExamples")
void reservesOnlyAvailableQuantity(
    String caseName,
    int initialStock,
    int requestedQuantity,
    boolean expectedAccepted,
    int expectedAvailable
) {
    Stock stock = new Stock(initialStock);

    boolean accepted = stock.reserve(requestedQuantity);

    assertAll(
        caseName,
        () -> assertEquals(expectedAccepted, accepted),
        () -> assertEquals(expectedAvailable, stock.available())
    );
}
~~~

Ở đây các ví dụ cùng kiểm tra một hành vi giữ hàng và có cùng nhóm hậu điều kiện: kết quả chấp nhận và lượng hàng còn lại. Nhãn mô tả trường hợp biên giúp báo cáo dễ đọc.

Nếu một trường hợp cần kiểm tra ngoại lệ, không nên ép nó vào cùng test chỉ để dùng chung factory. Tạo test riêng cho đầu vào không hợp lệ để assertion và tên thể hiện chính xác loại kết quả khác biệt.

## 10. Giữ expected độc lập với logic đang kiểm tra

Một lỗi phổ biến khi tạo test data là tính expected bằng cùng công thức hoặc cùng hàm với implementation. Khi đó, nếu quy tắc trong production sai, dữ liệu expected có thể sai theo và test vẫn xanh.

Ví dụ không nên làm:

~~~java
long expectedFee = policy.shippingFee(subtotal);
assertEquals(expectedFee, policy.shippingFee(subtotal));
~~~

Expected phải đến từ yêu cầu, ví dụ đã được nghiệp vụ xác nhận hoặc kết quả tính độc lập. Với bảng phí đã biết, ghi rõ từng expected trong nguồn dữ liệu:

~~~java
@CsvSource({
    "'dưới ngưỡng', 499999, 30000",
    "'đúng ngưỡng', 500000, 0"
})
~~~

Đối với phép tính phức tạp, có thể tính expected bằng một cách độc lập hoặc dùng các ví dụ đã được kiểm chứng. Không nên gọi cùng phương thức production để tạo expected.

Cũng cần tránh dữ liệu đầu vào quá đơn giản đến mức không thể phân biệt implementation đúng và sai. Ví dụ, nếu kiểm tra phép nhân đơn giá với số lượng, chọn đơn giá 1 và số lượng 1 có thể không phát hiện một số lỗi như bỏ qua phép nhân. Dữ liệu như đơn giá 120.000 và số lượng 3 có khả năng phát hiện lỗi tốt hơn.

## 11. Chọn dữ liệu theo lớp tương đương và giá trị biên

Không cần chọn hàng trăm giá trị tùy ý. Hãy phân tích đầu vào thành các nhóm có hành vi tương tự, rồi chọn đại diện cho mỗi nhóm. Cách này thường được gọi là phân vùng tương đương.

Với ngưỡng miễn phí vận chuyển 500.000 đồng, có thể chia:

- Dưới 500.000: phải trả phí.
- Từ 500.000 trở lên: được miễn phí.
- Giá trị không hợp lệ: âm hoặc null nếu kiểu dữ liệu cho phép.

Sau đó chọn các giá trị biên:

| Vị trí | Giá trị ví dụ | Điều cần xác minh |
|---|---:|---|
| Ngay dưới ngưỡng | 499.999 | Không được miễn phí |
| Đúng ngưỡng | 500.000 | Được miễn phí |
| Ngay trên ngưỡng | 500.001 | Được miễn phí |
| Giá trị thấp nhất hợp lệ | 0 nếu nghiệp vụ cho phép | Quy tắc đơn hàng bằng 0 |
| Giá trị không hợp lệ | -1 | Từ chối hoặc xử lý theo hợp đồng |

Một parameterized test có thể chứa các ví dụ đại diện cho nhiều lớp tương đương, miễn là tất cả vẫn kiểm tra cùng một quy tắc. Nếu dữ liệu không hợp lệ dẫn đến ngoại lệ còn dữ liệu hợp lệ trả về phí, nên tách nhóm hành vi.

Không nên thêm dữ liệu chỉ để tăng số lần chạy. Mỗi trường hợp nên có lý do: kiểm tra một nhánh, một ranh giới, một lớp dữ liệu hoặc một lỗi từng xảy ra.

## 12. Tổ chức nguồn dữ liệu để dễ bảo trì

Khi số lượng ví dụ tăng, cần giữ nguồn dữ liệu có cấu trúc:

- Dùng tên factory method phản ánh quy tắc hoặc tính năng.
- Đặt nhãn cho các trường hợp quan trọng.
- Giữ dữ liệu gần test sử dụng nó nếu chỉ có một nơi dùng.
- Chia sẻ factory khi nhiều test thực sự dùng cùng hợp đồng dữ liệu.
- Tránh file CSV bên ngoài nếu việc đọc file làm test khó chạy hoặc khó tìm dữ liệu.
- Nếu dữ liệu nằm trong file, quản lý phiên bản, đường dẫn và lỗi đọc file rõ ràng.
- Không dùng dữ liệu production thật nếu dữ liệu giả có thể mô tả cùng hành vi.

Với dữ liệu lớn, có thể tạo builder hoặc factory chuyên biệt để dựng đối tượng. Tuy nhiên, helper cần làm lộ những thuộc tính quan trọng của trường hợp. Nếu một test phụ thuộc vào số lượng, trạng thái hoặc quyền, người đọc cần nhìn thấy các giá trị đó mà không phải lần theo nhiều lớp helper.

Ví dụ, tên helper **anOrderAtFreeShippingThreshold()** có thể hữu ích hơn **defaultOrder()**, vì nó mô tả bối cảnh nghiệp vụ. Nếu helper ẩn mất tổng tiền và các điều kiện khác, hãy truyền tham số hoặc tạo một builder có tên thuộc tính rõ ràng.

## 13. Tránh trạng thái dùng chung và dữ liệu không ổn định

Mỗi lần chạy parameterized test nên độc lập. Không dựa vào lần chạy trước để tạo trạng thái cho lần sau. Tránh dùng static mutable collection, bộ đếm toàn cục hoặc dữ liệu bên ngoài có thể thay đổi giữa các lần chạy.

Một số nguồn dữ liệu không ổn định cần được kiểm soát:

- Thời gian hiện tại: tiêm Clock hoặc nguồn thời gian cố định.
- Số ngẫu nhiên: dùng seed cố định nếu kiểm tra cần tính tái lập.
- ID sinh tự động: cung cấp generator giả hoặc giá trị đã biết.
- Dữ liệu cơ sở dữ liệu: tạo dữ liệu riêng và dọn dẹp theo test.
- Dịch vụ mạng: dùng stub/fake cho unit test, dành kiểm thử tích hợp cho môi trường được kiểm soát.

Nếu test thất bại ngẫu nhiên, nhãn và tham số cần đủ thông tin để tái tạo đúng lần chạy. Không nên dùng timestamp hoặc giá trị random không lưu lại trong message rồi kỳ vọng người khác tái hiện được lỗi.

## 14. Phân biệt parameterized test với vòng lặp trong một test

Có thể viết một vòng lặp để kiểm tra nhiều dữ liệu:

~~~java
@Test
void checksSeveralShippingExamples() {
    ShippingPolicy policy = new ShippingPolicy();

    long[][] examples = {
        {499999, 30000},
        {500000, 0},
        {700000, 0}
    };

    for (long[] example : examples) {
        assertEquals(example[1], policy.shippingFee(example[0]));
    }
}
~~~

Cách này có thể chạy, nhưng khi assertion thất bại, báo cáo thường chỉ trỏ đến cùng một phương thức và không tự tạo tên riêng cho từng bộ dữ liệu. Nếu không thêm message, khó biết hàng nào gây lỗi.

Parameterized test tạo một lần chạy riêng cho mỗi bộ dữ liệu. JUnit có thể hiển thị index, tham số hoặc nhãn trong báo cáo, và mỗi lần chạy có kết quả độc lập. Vì vậy, khi nhiều dữ liệu kiểm tra cùng một hợp đồng, parameterized test thường phù hợp hơn vòng lặp trong một test.

Vòng lặp vẫn có thể hợp lý khi các phần tử là một phần của cùng một cấu trúc đầu ra và assertion kiểm tra cả cấu trúc đó. Ví dụ, xác minh mọi phần tử trong một danh sách kết quả đều thỏa một thuộc tính chung có thể dùng vòng lặp hoặc stream assertion. Hãy chọn cấu trúc làm rõ nhất điều cần chứng minh.

## 15. Những lỗi thường gặp khi tham số hóa

**Tên lần chạy chỉ có số thứ tự.** Khi ca thứ 7 thất bại, người đọc phải mở nguồn dữ liệu để hiểu ý nghĩa. Hãy thêm nhãn hoặc hiển thị tham số quan trọng.

**CSV quá dài và khó đọc.** Nhiều cột, dấu phẩy và chuỗi có ký tự đặc biệt khiến dữ liệu khó kiểm tra. Chuyển sang @MethodSource với Arguments được trình bày theo dòng.

**Gom các hành vi khác nhau vào một test.** Một bộ dữ liệu kiểm tra kết quả trả về, bộ khác kiểm tra ngoại lệ, bộ khác kiểm tra tác động phụ. Tách theo hợp đồng để báo cáo dễ hiểu.

**Expected được tính bằng implementation.** Điều này có thể khiến lỗi cùng xuất hiện ở cả hai phía. Ghi expected độc lập theo yêu cầu hoặc ví dụ đã xác nhận.

**Dữ liệu không kiểm tra được giá trị biên.** Chỉ dùng giá trị ở xa ngưỡng có thể bỏ sót lỗi so sánh bằng hoặc lớn hơn. Thêm giá trị ngay dưới, đúng tại và ngay trên ngưỡng.

**Nguồn dữ liệu có trạng thái dùng chung.** Một lần chạy ảnh hưởng lần tiếp theo làm kết quả không ổn định. Mỗi invocation cần có dữ liệu riêng và setup xác định.

**Tham số không có ý nghĩa.** Tên value1, value2 hoặc cột không có chú thích khiến người đọc phải đoán. Đặt tên tham số và nhãn theo miền nghiệp vụ.

**Tham số hóa quá mức.** Nếu test chỉ có một ví dụ hoặc mỗi ví dụ cần logic riêng, một test thông thường có thể rõ hơn.

## 16. Quy trình tạo parameterized test trong TDD

Khi có nhiều ví dụ cho cùng một hành vi, hãy làm theo trình tự:

1. Viết quy tắc nghiệp vụ thành một câu có thể kiểm tra.
2. Chia đầu vào thành các lớp tương đương và xác định giá trị biên.
3. Chọn các ví dụ đại diện, ghi rõ expected độc lập.
4. Quyết định dùng ValueSource, CsvSource, MethodSource, EnumSource hoặc nguồn chuyên biệt.
5. Đặt nhãn và tên từng lần chạy để nhận diện trường hợp.
6. Viết một phần thân test theo Arrange–Act–Assert.
7. Chạy từng invocation và xác nhận test được phát hiện, báo cáo đúng dữ liệu.
8. Nếu một trường hợp đỏ, sửa implementation theo quy tắc hoặc sửa test nếu dữ liệu/expected sai theo yêu cầu.
9. Thêm hoặc tách test khi xuất hiện hành vi khác với hợp đồng ban đầu.

~~~mermaid
flowchart TD
    A["Một quy tắc cần nhiều ví dụ"] --> B["Phân vùng dữ liệu và tìm giá trị biên"]
    B --> C["Xác định expected độc lập"]
    C --> D{"Các ví dụ cùng một hành vi?"}
    D -- "Có" --> E["Chọn nguồn tham số"]
    E --> F["Đặt nhãn cho từng invocation"]
    F --> G["Chạy parameterized test"]
    G --> H{"Trường hợp nào thất bại?"}
    H -- "Không có" --> I["Giữ test và tiếp tục"]
    H -- "Có" --> J["Chẩn đoán theo nhãn, input và actual"]
    J --> K["Sửa implementation hoặc dữ liệu test"]
    K --> G
    D -- "Không" --> L["Tách thành các test theo hành vi"]
~~~

## 17. Checklist rà soát dữ liệu tham số

Trước khi hoàn thành một parameterized test, hãy kiểm tra:

- [ ] Tất cả bộ dữ liệu cùng xác minh một quy tắc hoặc hợp đồng.
- [ ] Mỗi bộ dữ liệu có input và expected rõ ràng.
- [ ] Expected được xác định độc lập với implementation.
- [ ] Các lớp tương đương và giá trị biên quan trọng đã được xem xét.
- [ ] Tên từng invocation có nhãn hoặc tham số đủ để nhận diện.
- [ ] Thứ tự cột CSV khớp với thứ tự tham số phương thức.
- [ ] Nguồn dữ liệu phù hợp độ phức tạp của đối tượng.
- [ ] Trường hợp ngoại lệ hoặc hành vi khác biệt được tách riêng khi cần.
- [ ] Mỗi invocation có setup độc lập, không dựa vào trạng thái lần chạy trước.
- [ ] Dữ liệu không phụ thuộc thời gian, random hoặc hệ thống bên ngoài ngoài kiểm soát.
- [ ] Báo cáo JUnit cho biết chính xác bộ dữ liệu nào thất bại.
- [ ] Số lượng ví dụ có lý do kiểm thử, không chỉ nhằm tăng số test.

Tham số hóa giúp bộ kiểm thử bao phủ nhiều ví dụ mà vẫn giữ một cách diễn đạt thống nhất cho hành vi. Khi mỗi invocation có nhãn, expected độc lập và dữ liệu được chọn có chủ đích, báo cáo thất bại sẽ chỉ ra chính xác trường hợp cần điều tra. Hãy dùng parameterized test cho các ví dụ cùng hợp đồng, tách riêng những hành vi khác nhau và để dữ liệu kiểm thử làm rõ quy tắc mà TDD đang dẫn dắt.

