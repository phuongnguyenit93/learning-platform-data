# Chọn dữ liệu nhỏ nhất làm nổi bật quy tắc đang xét

Trong Test-Driven Development (TDD), một test tốt cần làm rõ hành vi mong đợi và cho phản hồi nhanh khi hành vi đó bị thay đổi. Dữ liệu kiểm thử có vai trò quyết định: nếu dữ liệu chứa quá nhiều chi tiết, người đọc khó nhận ra điều kiện nào đang được kiểm tra; nếu dữ liệu không chạm đúng điều kiện hoặc ranh giới, test có thể xanh dù quy tắc đã sai.

**Dữ liệu nhỏ nhất có ý nghĩa** là tập dữ liệu chỉ chứa những thông tin cần thiết để kích hoạt quy tắc đang xét và quan sát kết quả của nó. “Nhỏ nhất” không có nghĩa là luôn dùng một bản ghi hoặc một giá trị đơn giản. Nó có nghĩa là loại bỏ các chi tiết không liên quan, trong khi vẫn giữ đủ điều kiện để test đại diện cho hành vi thật.

Bài học này hướng dẫn cách đi từ một quy tắc nghiệp vụ đến bộ dữ liệu gọn, chọn giá trị đại diện và giá trị biên, dùng fixture và test double đúng mức, cũng như giữ dữ liệu ổn định để test dễ đọc và chạy lặp lại.

## 1. Vì sao cần chọn dữ liệu tối thiểu?

Hãy tưởng tượng một test tạo cả khách hàng, địa chỉ, danh sách sản phẩm, hóa đơn, khuyến mãi, lịch sử thanh toán và nhiều cấu hình hệ thống chỉ để kiểm tra phép trừ tồn kho. Khi test thất bại, người đọc phải lần qua nhiều đối tượng mới hiểu điều kiện quan trọng.

Nếu quy tắc chỉ phụ thuộc vào mã sản phẩm, tồn kho hiện tại và số lượng cần giữ chỗ, test nên thể hiện rõ ba dữ kiện đó. Các thông tin khác chỉ cần có khi chúng ảnh hưởng đến hành vi.

Chọn dữ liệu gọn giúp:

- **Làm rõ mục đích:** người đọc nhìn thấy ngay điều kiện kích hoạt quy tắc.
- **Khoanh vùng lỗi:** ít phụ thuộc hơn giúp biết thành phần nào có thể gây sai lệch.
- **Giảm chi phí chuẩn bị:** test tạo dữ liệu nhanh hơn và ít phải bảo trì fixture.
- **Giảm tính ngẫu nhiên:** ít trạng thái và phụ thuộc bên ngoài hơn giúp kết quả ổn định.
- **Tăng khả năng tái sử dụng:** dữ liệu mẫu đơn giản dễ điều chỉnh cho các trường hợp khác.
- **Tránh che khuất quy tắc:** các giá trị không liên quan không làm người đọc phân tán chú ý.

Dữ liệu quá ít cũng có thể gây hiểu nhầm. Ví dụ, nếu quy tắc yêu cầu đơn hàng có ít nhất một sản phẩm đang hoạt động, một đối tượng sản phẩm thiếu trạng thái hoạt động sẽ không tạo được kịch bản hợp lệ. Hãy giữ mọi dữ kiện cần thiết để test thực sự đi qua hành vi muốn kiểm tra.

## 2. Bắt đầu từ quy tắc, không bắt đầu từ fixture

Trước khi tạo dữ liệu, viết quy tắc dưới dạng một câu:

> Khi số lượng cần giữ chỗ là số nguyên dương và không vượt quá tồn kho hiện có, hệ thống chấp nhận yêu cầu và giảm tồn kho đúng bằng số lượng đã giữ chỗ.

Từ câu này, xác định:

| Thành phần | Dữ kiện cần có |
|---|---|
| Điều kiện đầu vào | Số lượng cần giữ chỗ lớn hơn 0 |
| Trạng thái ban đầu | Tồn kho của sản phẩm |
| Hành động | Gửi yêu cầu giữ chỗ cho mã sản phẩm |
| Kết quả | Yêu cầu được chấp nhận và tồn kho giảm đúng số lượng |
| Dữ kiện không liên quan | Tên người mua, địa chỉ giao hàng, hình ảnh sản phẩm, lịch sử mua hàng |

Nếu đang kiểm tra riêng quy tắc giữ chỗ, các dữ kiện không liên quan không cần xuất hiện trong test. Nếu sau đó kiểm tra toàn bộ quy trình đặt hàng, địa chỉ hoặc thông tin thanh toán có thể trở thành dữ kiện cần thiết cho hành vi mới.

Một cách kiểm tra hữu ích là hỏi: **Nếu tôi bỏ trường dữ liệu này, test còn kiểm tra được đúng quy tắc không?** Nếu câu trả lời là có, trường đó có thể không cần thiết trong test hiện tại.

## 3. Ví dụ: dữ liệu nhỏ cho quy tắc giữ chỗ tồn kho

Giả sử hệ thống có quy tắc:

- Số lượng yêu cầu phải lớn hơn 0.
- Yêu cầu được chấp nhận khi tồn kho hiện tại lớn hơn hoặc bằng số lượng yêu cầu.
- Sau khi chấp nhận, tồn kho giảm đúng số lượng được giữ chỗ.
- Nếu tồn kho không đủ, hệ thống từ chối và giữ nguyên tồn kho.

Với hành vi thành công cơ bản, chỉ cần một sản phẩm và hai số lượng:

| Dữ kiện | Giá trị | Vì sao cần |
|---|---:|---|
| Mã sản phẩm | **P-1** | Xác định sản phẩm cần giữ chỗ |
| Tồn kho ban đầu | 5 | Tạo trạng thái ban đầu |
| Số lượng yêu cầu | 2 | Kích hoạt quy tắc giữ chỗ |
| Tồn kho mong đợi | 3 | Xác minh kết quả |

Không cần tạo nhiều sản phẩm hoặc khách hàng nếu hành vi đang kiểm tra chỉ liên quan đến tồn kho của một sản phẩm.

Một ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class StockReservationServiceTest {
    @Test
    void reducesStockByReservedQuantity() {
        InMemoryInventoryRepository inventory =
            new InMemoryInventoryRepository(
                new Product("P-1", 5)
            );
        StockReservationService service =
            new StockReservationService(inventory);

        service.reserve("P-1", 2);

        Product updated = inventory.findBySku("P-1").orElseThrow();
        assertEquals(3, updated.availableQuantity());
    }
}
~~~

Product, InMemoryInventoryRepository và StockReservationService là các thành phần minh họa; constructor và kiểu trả về cần khớp với mô hình của dự án. Test chỉ tạo một sản phẩm, thực hiện một yêu cầu và kiểm tra một kết quả có ý nghĩa.

Test này cho biết phép giữ chỗ đã giảm tồn kho đúng lượng. Khi quy tắc được mở rộng, ta sẽ thêm các dữ liệu khác để kiểm tra ranh giới và trường hợp lỗi.

## 4. Chọn dữ liệu đại diện cho từng nhóm đầu vào

Một quy tắc thường có nhiều đầu vào, nhưng không cần thử mọi giá trị có thể. Hãy chia miền đầu vào thành các nhóm có hành vi tương đương (equivalence partitions), sau đó chọn một hoặc vài giá trị đại diện cho mỗi nhóm.

Với số lượng cần giữ chỗ:

| Nhóm đầu vào | Ví dụ | Kết quả mong đợi |
|---|---:|---|
| Số lượng âm | -1 | Từ chối |
| Số lượng bằng 0 | 0 | Từ chối |
| Số lượng dương, nhỏ hơn tồn kho | 2 khi tồn kho là 5 | Chấp nhận |
| Số lượng đúng bằng tồn kho | 5 khi tồn kho là 5 | Chấp nhận, tồn kho còn 0 |
| Số lượng lớn hơn tồn kho | 6 khi tồn kho là 5 | Từ chối |

Các nhóm này thể hiện những kết quả khác nhau. Chọn một giá trị đại diện trong mỗi nhóm giúp test bao phủ quy tắc mà không cần tạo hàng trăm bản ghi.

### Chọn một biến thay đổi mỗi lần

Khi muốn kiểm tra tác động của một điều kiện, giữ các dữ kiện còn lại ổn định và chỉ thay đổi đầu vào liên quan. Ví dụ, để kiểm tra số lượng yêu cầu:

- Giữ tồn kho ban đầu là 5.
- Giữ mã sản phẩm là **P-1**.
- Thay đổi số lượng yêu cầu lần lượt thành 4, 5 và 6.

Khi kết quả đổi từ chấp nhận sang từ chối, ta có thể liên hệ rõ thay đổi đó với ranh giới tồn kho.

Nếu đồng thời thay tồn kho, mã sản phẩm, trạng thái hoạt động và số lượng yêu cầu trong cùng một test, sẽ khó biết yếu tố nào làm kết quả khác đi.

### Khi nào cần kết hợp nhiều điều kiện?

Một số quy tắc có nhiều điều kiện bắt buộc cùng đúng. Ví dụ, chỉ được giữ chỗ nếu sản phẩm đang hoạt động và tồn kho đủ. Khi kiểm tra điều kiện trạng thái, hãy giữ tồn kho đủ để cô lập ảnh hưởng của trạng thái:

| Trạng thái sản phẩm | Tồn kho | Số lượng yêu cầu | Kết quả |
|---|---:|---:|---|
| Đang hoạt động | 5 | 2 | Chấp nhận |
| Ngừng hoạt động | 5 | 2 | Từ chối |

Sau đó, kiểm tra riêng điều kiện tồn kho với sản phẩm đang hoạt động. Việc thay đổi một điều kiện chính mỗi lần giúp test dễ giải thích hơn.

## 5. Đặt dữ liệu tại ranh giới

Nhiều lỗi xuất hiện ở điểm chuyển giữa hai nhóm đầu vào. Vì vậy, ngoài một giá trị đại diện, hãy chọn giá trị ngay trước, tại và ngay sau ranh giới khi chúng tạo ra kết quả khác nhau.

Với tồn kho bằng 5:

- Yêu cầu 4: còn tồn kho sau khi giữ chỗ.
- Yêu cầu 5: vừa đủ, tồn kho sau giữ chỗ bằng 0.
- Yêu cầu 6: không đủ, yêu cầu phải bị từ chối.

Có thể viết test tham số hóa:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class StockReservationBoundaryTest {
    @ParameterizedTest
    @CsvSource({
        "4, 1",
        "5, 0"
    })
    void acceptsRequestWhenQuantityDoesNotExceedStock(
        int requested,
        int expectedRemaining
    ) {
        InMemoryInventoryRepository inventory =
            new InMemoryInventoryRepository(
                new Product("P-1", 5)
            );
        StockReservationService service =
            new StockReservationService(inventory);

        service.reserve("P-1", requested);

        assertEquals(
            expectedRemaining,
            inventory.findBySku("P-1").orElseThrow().availableQuantity()
        );
    }
}
~~~

Trường hợp vượt ngưỡng cần kiểm tra cả lỗi và việc tồn kho không thay đổi:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsRequestAboveAvailableStockWithoutChangingStock() {
    InMemoryInventoryRepository inventory =
        new InMemoryInventoryRepository(
            new Product("P-1", 5)
        );
    StockReservationService service =
        new StockReservationService(inventory);

    assertThrows(
        InsufficientStockException.class,
        () -> service.reserve("P-1", 6)
    );

    assertEquals(
        5,
        inventory.findBySku("P-1").orElseThrow().availableQuantity()
    );
}
~~~

Hai test sử dụng cùng một dữ kiện nền để người đọc dễ so sánh. Chúng kiểm tra hai hành vi khác nhau: chấp nhận yêu cầu trong giới hạn và từ chối yêu cầu vượt tồn kho.

## 6. Dùng dữ liệu tối thiểu với JUnit 5

JUnit 5 cung cấp một số cách tổ chức dữ liệu phù hợp:

| Cách viết | Phù hợp khi |
|---|---|
| Giá trị trực tiếp trong test | Một kịch bản đơn giản, ít dữ kiện |
| @ParameterizedTest và @CsvSource | Nhiều đầu vào cùng kiểm tra một quy tắc |
| @MethodSource | Dữ liệu phức tạp, nhiều trường hoặc cần tạo đối tượng |
| Fixture hoặc factory test | Nhiều test cần cùng một trạng thái mặc định |
| Test data builder | Đối tượng có nhiều trường nhưng test chỉ cần thay đổi một vài trường |

Ví dụ với @MethodSource, khi mỗi trường hợp cần một đối tượng sản phẩm:

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.Arguments;

class StockReservationMethodSourceTest {
    static Stream<Arguments> reservationCases() {
        return Stream.of(
            Arguments.of(new Product("P-1", 5), 2, true),
            Arguments.of(new Product("P-1", 5), 5, true),
            Arguments.of(new Product("P-1", 5), 6, false)
        );
    }

    @ParameterizedTest
    @MethodSource("reservationCases")
    void reportsWhetherReservationCanBeAccepted(
        Product product,
        int requested,
        boolean expectedAccepted
    ) {
        InMemoryInventoryRepository inventory =
            new InMemoryInventoryRepository(product);
        StockReservationService service =
            new StockReservationService(inventory);

        if (expectedAccepted) {
            assertDoesNotThrow(() -> service.reserve(product.sku(), requested));
        } else {
            assertThrows(
                InsufficientStockException.class,
                () -> service.reserve(product.sku(), requested)
            );
        }
    }
}
~~~

Ví dụ này truyền vào từng trường hợp một sản phẩm, số lượng yêu cầu và kết quả chấp nhận mong đợi. Phần thân test tạo repository và service riêng cho từng lần chạy, sau đó xác minh yêu cầu được chấp nhận hoặc bị từ chối. Nếu dữ liệu chỉ gồm hai số nguyên và kết quả, @CsvSource thường ngắn và dễ đọc hơn.

Không cần dùng @MethodSource hoặc builder chỉ vì chúng có sẵn. Hãy chọn cách ít cấu trúc nhất mà vẫn thể hiện được ý nghĩa của dữ liệu.

## 7. Dùng fixture và builder mà không che khuất dữ liệu quan trọng

Fixture là dữ liệu hoặc trạng thái được chuẩn bị để nhiều test sử dụng. Fixture giúp giảm lặp lại, nhưng nếu giấu quá nhiều giá trị mặc định, người đọc có thể không biết test đang dựa vào điều kiện nào.

Ví dụ, một hàm trợ giúp rõ ràng:

~~~java
private Product productWithStock(int availableQuantity) {
    return new Product("P-1", availableQuantity);
}
~~~

Khi đọc productWithStock(5), người đọc biết ngay mã sản phẩm và số lượng tồn kho. Nếu trạng thái hoạt động cũng ảnh hưởng đến hành vi, hãy làm nó rõ ràng trong tên hoặc tham số:

~~~java
private Product activeProductWithStock(int availableQuantity) {
    return new Product("P-1", true, availableQuantity);
}
~~~

Một builder có thể hữu ích với đối tượng nhiều trường:

~~~java
Product product = aProduct()
    .withSku("P-1")
    .withAvailableQuantity(5)
    .active()
    .build();
~~~

Test nên nêu rõ các trường ảnh hưởng đến kết quả. Những trường không liên quan có thể nhận giá trị mặc định hợp lệ trong builder, nhưng tên builder và mặc định phải dễ tìm hiểu.

Tránh:

- Một hàm createDefaultData() tạo hàng chục đối tượng mà test không dùng đến.
- Một builder có giá trị mặc định ẩn làm sản phẩm tự động hoạt động hoặc có tồn kho đặc biệt mà người đọc không biết.
- Một fixture dùng chung bị nhiều test sửa đổi, khiến kết quả phụ thuộc thứ tự chạy.
- Một hàm trợ giúp có quá nhiều tham số vị trí khiến người đọc không biết từng số có nghĩa gì.

Nếu một test cần trạng thái khác thường, hãy ghi rõ khác biệt đó tại nơi gọi fixture.

## 8. Dùng test double để cô lập dữ liệu và phụ thuộc

Test double giúp kiểm soát dữ liệu đến từ phụ thuộc bên ngoài. Với kiểm thử đơn vị, một fake repository trong bộ nhớ có thể đủ để cung cấp một sản phẩm và lưu kết quả sau khi giữ chỗ.

~~~java
InMemoryInventoryRepository inventory =
    new InMemoryInventoryRepository(
        new Product("P-1", 5)
    );
~~~

Đây là fake nếu repository thực sự hỗ trợ đọc và ghi trong bộ nhớ. Nếu chỉ cần trả về một sản phẩm đã định trước mà không lưu thay đổi, có thể dùng stub. Khi mục tiêu là xác minh yêu cầu lưu kho được gửi đi, mock có thể phù hợp nếu tương tác đó là một phần của hợp đồng cần bảo vệ.

| Test double | Dữ liệu cung cấp | Lưu ý |
|---|---|---|
| Dummy | Một đối tượng không được sử dụng | Chỉ để đáp ứng tham số |
| Stub | Phản hồi cố định | Giúp kiểm soát một tình huống |
| Fake | Dữ liệu và hành vi đơn giản có thể chạy | Có thể giữ trạng thái trong bộ nhớ |
| Mock | Dữ liệu hoặc tương tác được ghi nhận | Chỉ xác minh lời gọi có ý nghĩa |
| Spy | Đối tượng thật có theo dõi tương tác | Tránh theo dõi chi tiết không thuộc hợp đồng |

Không nên dùng mock thay cho chính quy tắc đang kiểm tra. Nếu test cần chứng minh tồn kho giảm từ 5 xuống 3, một mock chỉ xác minh phương thức save được gọi không chứng minh trạng thái mới là đúng. Fake repository có thể giúp kiểm tra kết quả đã lưu.

## 9. Dữ liệu cho kiểm thử tích hợp

Ở mức tích hợp, test cần dữ liệu đủ để đi qua ranh giới thật đang được kiểm tra. Ví dụ, khi xác minh repository với cơ sở dữ liệu, cần tạo bản ghi và quan hệ khóa ngoại tối thiểu mà schema yêu cầu.

Hãy giữ dữ liệu tập trung:

- Chỉ tạo bản ghi cha và con cần thiết cho truy vấn.
- Dùng mã định danh riêng cho mỗi test hoặc mỗi lần chạy.
- Không dựa vào dữ liệu còn lại từ lần chạy trước.
- Khởi tạo và dọn dữ liệu rõ ràng.
- Nếu test phụ thuộc vào loại cơ sở dữ liệu hoặc ràng buộc cụ thể, dùng môi trường phù hợp để xác minh.

Ví dụ, để kiểm tra truy vấn tìm sản phẩm theo SKU, có thể chỉ cần một sản phẩm phù hợp và một sản phẩm khác làm đối chứng nếu truy vấn cần chứng minh không trả nhầm bản ghi. Không cần nạp toàn bộ danh mục hàng hóa.

Đừng làm dữ liệu test quá giống dữ liệu sản xuất chỉ để tạo cảm giác thực tế. Hãy dùng dữ liệu tổng hợp, không chứa thông tin cá nhân hoặc bí mật thật. Mục tiêu là kiểm tra quy tắc và cấu trúc dữ liệu, không sao chép hồ sơ người dùng.

## 10. Giữ dữ liệu ổn định và độc lập

Dữ liệu kiểm thử cần cho cùng kết quả khi chạy lại với cùng mã và môi trường. Các giá trị thời gian, số ngẫu nhiên, mã định danh và thứ tự dữ liệu có thể làm test khó lặp lại nếu không kiểm soát.

Một số nguyên tắc:

- Dùng ngày giờ cố định hoặc clock có thể thay thế khi quy tắc phụ thuộc thời gian.
- Dùng mã định danh rõ ràng hoặc seed cố định khi dữ liệu ngẫu nhiên là cần thiết.
- Sắp xếp dữ liệu rõ ràng nếu thứ tự ảnh hưởng kết quả.
- Mỗi test tự tạo dữ liệu hoặc nhận fixture bất biến.
- Không để test này thay đổi đối tượng dùng chung của test khác.
- Dọn dữ liệu và tài nguyên sau khi test hoàn thành.

Ví dụ, nếu kiểm tra sản phẩm hết hạn, đừng dùng đồng hồ hệ thống mà không kiểm soát:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-05-10T10:00:00Z"),
    ZoneOffset.UTC
);
~~~

Test có thể xác định chính xác thời điểm kiểm tra và so sánh với ngày hết hạn. Nhờ vậy, test không tự đổi kết quả khi chạy vào ngày khác.

## 11. Những sai lầm thường gặp khi chọn dữ liệu

**Tạo quá nhiều dữ liệu không liên quan.** Một test kiểm tra phép tính nhưng lại tạo cả hệ thống tài khoản và lịch sử giao dịch sẽ khó hiểu. Giữ lại dữ kiện thật sự ảnh hưởng đến kết quả.

**Dùng một ví dụ duy nhất cho mọi nhánh.** Một dữ liệu thông thường không thể chứng minh các ranh giới và trường hợp không hợp lệ. Hãy chọn đại diện cho từng nhóm hành vi.

**Thay đổi nhiều yếu tố cùng lúc.** Khi một test thất bại, khó xác định nguyên nhân. Cô lập từng điều kiện hoặc đặt tên rõ cho tổ hợp điều kiện đang kiểm tra.

**Dữ liệu mặc định che giấu quy tắc.** Builder tự tạo sản phẩm đang hoạt động hoặc tồn kho lớn có thể khiến test không thể hiện điều kiện quan trọng. Làm rõ giá trị có ảnh hưởng.

**Tính expected bằng cùng thuật toán với production.** Nếu cả hai dùng cùng công thức, lỗi có thể xuất hiện ở cả hai phía và test vẫn xanh. Dùng kết quả mong đợi độc lập, dễ kiểm tra bằng tay.

**Dùng dữ liệu ngẫu nhiên không có kiểm soát.** Khi test thất bại, không thể tái tạo đầu vào sẽ làm việc điều tra khó khăn. Cố định seed hoặc ghi lại dữ liệu sinh ra.

**Dùng dữ liệu sản xuất.** Dữ liệu thật có thể chứa thông tin nhạy cảm, khó tái tạo và có trạng thái không ổn định. Ưu tiên dữ liệu tổng hợp phù hợp với quy tắc.

**Dùng một fixture mutable cho nhiều test.** Một test thay đổi trạng thái có thể làm test khác thất bại tùy thứ tự. Tạo bản sao hoặc fixture mới cho từng test.

## 12. Quy trình chọn dữ liệu trước khi viết test

Khi nhận một hành vi mới, hãy làm theo các bước:

1. Viết quy tắc cần kiểm tra bằng một câu có điều kiện và kết quả rõ ràng.
2. Liệt kê các đầu vào thực sự ảnh hưởng đến quy tắc.
3. Bỏ các trường và đối tượng không ảnh hưởng đến hành vi đang xét.
4. Chia miền đầu vào thành các nhóm có kết quả tương đương.
5. Chọn một giá trị đại diện cho mỗi nhóm quan trọng.
6. Thêm các giá trị sát ranh giới và trường hợp không hợp lệ.
7. Giữ các dữ kiện khác ổn định để cô lập nguyên nhân.
8. Chọn cách tạo dữ liệu đơn giản nhất: giá trị trực tiếp, CSV, MethodSource hoặc fixture.
9. Chạy test trong chu trình Red–Green–Refactor và kiểm tra kết quả mong đợi độc lập.
10. Sau khi test xanh, refactor fixture nếu nó làm test dễ đọc hơn mà không che giấu điều kiện quan trọng.

## 13. Danh sách tự kiểm tra

- [ ] Dữ liệu được chọn xuất phát từ một quy tắc cụ thể.
- [ ] Mỗi trường dữ liệu đều cần thiết để kích hoạt hoặc quan sát hành vi.
- [ ] Các nhóm đầu vào quan trọng có giá trị đại diện.
- [ ] Các điểm biên và trường hợp không hợp lệ được xem xét.
- [ ] Mỗi test chỉ thay đổi các yếu tố cần thiết cho kịch bản.
- [ ] Dữ liệu expected độc lập với logic sản phẩm.
- [ ] Fixture và builder không che giấu điều kiện quan trọng.
- [ ] Test double được chọn đúng mục đích.
- [ ] Dữ liệu ổn định, độc lập và có thể tái tạo.
- [ ] Không sử dụng thông tin cá nhân hoặc dữ liệu sản xuất nhạy cảm.

Chọn dữ liệu nhỏ nhất làm nổi bật quy tắc đang xét giúp test nói rõ điều gì cần được bảo vệ. Bắt đầu từ yêu cầu, giữ lại đúng những dữ kiện có ảnh hưởng, chọn đại diện cho từng nhóm và kiểm tra các điểm biên. Kết hợp dữ liệu rõ ràng với fixture đơn giản, phụ thuộc được kiểm soát và kết quả mong đợi độc lập sẽ giúp vòng phản hồi TDD nhanh hơn, test dễ chẩn đoán hơn và thay đổi mã an toàn hơn.
